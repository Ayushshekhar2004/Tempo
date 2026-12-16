import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from . import analysis, coach
from .limits import SizeLimit, chunks
from .main import create_app


class SecurityTests(unittest.TestCase):
    def test_session_required_and_rotated(self):
        with TemporaryDirectory() as temp:
            db = Path(temp) / "tempo.db"
            app = create_app(db)
            auth = {"Authorization": "Bearer " + app.state.session_token}
            with TestClient(app) as c:
                for method, path in [("GET", "profile"), ("POST", "sync"), ("DELETE", "setup/explanations")]:
                    self.assertEqual(c.request(method, "/api/" + path).status_code, 401)
                self.assertEqual(c.get("/api/setup", headers=auth).status_code, 200)
                page = c.get("/")
                self.assertNotIn(app.state.session_token, page.text)
                self.assertIn("script-src 'self'", page.headers["Content-Security-Policy"])
                self.assertEqual(c.get("/openapi.json").status_code, 404)
            with TestClient(create_app(db)) as c:
                self.assertEqual(c.get("/api/profile", headers=auth).status_code, 401)

    @unittest.skipUnless(os.name == "posix", "POSIX mode bits")
    def test_existing_database_is_private(self):
        with TemporaryDirectory() as temp:
            home = Path(temp)
            db = home / "data/tempo.sqlite3"
            db.parent.mkdir()
            db.touch()
            db.chmod(0o644)
            with patch("backend.main.HOME", home), TestClient(create_app(db)):
                self.assertEqual(db.stat().st_mode & 0o777, 0o600)
                self.assertEqual(db.parent.stat().st_mode & 0o777, 0o700)

    def test_bounded_downloads(self):
        for headers in ({"Content-Length": "99"}, {}, {"content-encoding": "gzip"}):
            response = httpx.Response(200, headers=headers, stream=httpx.ByteStream(b"12345"))
            with self.assertRaises(SizeLimit):
                list(chunks(response, 4))
        self.assertEqual(b"".join(chunks(httpx.Response(200, content=b"abcd"), 4)), b"abcd")

    def test_external_programs_require_opt_in(self):
        with TemporaryDirectory() as temp, patch.object(analysis, "HOME", Path(temp)), \
                patch.object(coach, "HOME", Path(temp)), patch.dict(os.environ, {
                    "STOCKFISH_PATH": "relative", "TEMPO_EXTERNAL_OLLAMA": ""}):
            self.assertIsNone(analysis.executable())
            with self.assertRaises(ValueError):
                coach.Ollama().start()
