import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from backend.test_client import TestClient
from .main import create_app
from .setup import recommended


class SetupTests(unittest.TestCase):
    def test_choices(self):
        self.assertEqual([recommended(n) for n in (0,4,6,8,16)],
                         ["off","off","qwen3:1.7b","qwen3:4b-instruct","qwen3:4b-instruct"])

    def test_optional_8b(self):
        with tempfile.TemporaryDirectory() as tmp:
            with TestClient(create_app(Path(tmp) / "test.db")) as c:
                c.put("/api/setup", json={"model": "qwen3:8b"}).raise_for_status()
                info = c.get("/api/setup").json()
                self.assertEqual(info["settings"]["model"], "qwen3:8b")
                self.assertEqual(info["modelBytes"]["qwen3:8b"], 5_200_000_000)

    def test_permissions_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "private.db"
            with TestClient(create_app(db)) as c:
                self.assertEqual(c.get("/api/setup", headers={"Host":"site.invalid"}).status_code,400)
                self.assertEqual(c.post("/api/setup/engine",headers={"Origin":"https://site.invalid"}).status_code,403)
                self.assertEqual(c.put("/api/setup",json={"model":"other"}).status_code,422)
                c.put("/api/setup",json={"model":"off","auto":True}).raise_for_status()
                self.assertEqual(c.post("/api/coach",json={"question":"Help"}).status_code,409)
                self.assertFalse(c.get("/api/setup").json()["settings"]["auto"])
                c.put("/api/setup",json={"model":"qwen3:1.7b"}).raise_for_status()
            with TestClient(create_app(db)) as c:
                self.assertEqual(c.get("/api/setup").json()["settings"]["model"],"qwen3:1.7b")
                self.assertEqual(c.post("/api/coach",json={"automatic":True,"question":"Explain","url":"demo","ply":1}).status_code,409)
                c.delete("/api/setup/explanations").raise_for_status()

    def test_linux_workspace(self):
        from . import paths
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            (base / "PUBLIC_BUILD").touch()
            with (patch.object(paths, "ROOT", base),
                  patch.object(paths.sys, "frozen", True, create=True),
                  patch.object(paths.sys, "platform", "linux"),
                  patch.dict(paths.os.environ, {"TEMPO_HOME": "", "XDG_DATA_HOME": str(base)})):
                self.assertEqual(paths.workspace(), base / "tempo-chess")
                paths.os.environ["XDG_DATA_HOME"] = "relative"
                self.assertEqual(paths.workspace(), Path.home() / ".local/share/tempo-chess")

    def test_linux_archive(self):
        import io
        import tarfile
        from .setup import unpack
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "stockfish.tar.gz"
            with tarfile.open(source, "w:gz") as archive:
                for name in ("stockfish-linux-x86-64-universal", "Copying.txt"):
                    member = tarfile.TarInfo("stockfish/" + name)
                    data = name.encode()
                    member.size = len(data)
                    archive.addfile(member, io.BytesIO(data))
            binary = unpack(source, folder, "linux")
            self.assertEqual(binary.read_bytes(), b"stockfish-linux-x86-64-universal")
            self.assertEqual((folder / "Copying.txt").read_bytes(), b"Copying.txt")
