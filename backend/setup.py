"""Device-aware setup and optional engine installation."""
import hashlib
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path
from threading import Lock
from typing import Literal

import chess.engine
import httpx
from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session, Mapped, mapped_column

from .archive import Base
from .paths import HOME
from .limits import MiB, SizeLimit, chunks

ASSETS = {
    "linux": ("stockfish-linux-x86-64-universal.tar.gz",
              "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f"),
    "darwin": ("stockfish-macos-universal.tar.gz",
               "a1f0e3bcc5a6927a11fe6fc8e54a779754645f3c2bae2cf13420fd1957adaa77"),
    "win32": ("stockfish-windows-x86-64-universal.zip",
              "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"),
}
RECOMMENDED_MODELS = ("qwen3:1.7b", "qwen3:4b-instruct")


class Preference(Base):
    __tablename__ = "preferences"
    id: Mapped[int] = mapped_column(primary_key=True)
    model: Mapped[str]
    auto: Mapped[bool]


class Options(BaseModel):
    model: Literal["off", "qwen3:1.7b", "qwen3:4b-instruct", "qwen3:8b"]
    auto: bool = False


def memory():
    try:
        if sys.platform == "win32":
            import ctypes
            stats = (ctypes.c_uint64 * 8)()
            stats[0] = ctypes.sizeof(stats)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stats)):
                return 0
            size = stats[1]
        else:
            size = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        return round(size / 2**30)
    except (OSError, ValueError, AttributeError):
        return 0


def recommended(gb):
    return RECOMMENDED_MODELS[1] if gb >= 8 else RECOMMENDED_MODELS[0] if gb >= 6 else "off"


def unpack(source, folder, system):
    if system in ("darwin", "linux"):
        with tarfile.open(source) as archive:
            with archive.extractfile("stockfish/" + ASSETS[system][0].removesuffix(".tar.gz")) as src:
                binary = src.read(256 * MiB + 1)
            license_text = archive.extractfile("stockfish/Copying.txt").read(MiB + 1)
    else:
        with zipfile.ZipFile(source) as archive:
            if sum(item.file_size for item in archive.infolist()) > 512 * MiB:
                raise SizeLimit("Engine archive is too large.")
            binary = archive.read(next(n for n in archive.namelist()
                if Path(n).name.lower().startswith("stockfish") and n.lower().endswith(".exe")))
            license_text = archive.read(next(n for n in archive.namelist() if n.lower().endswith("copying.txt")))
    if len(binary) > 256 * MiB or len(license_text) > MiB:
        raise SizeLimit("Engine files are too large.")
    target = folder / ("stockfish.exe" if system == "win32" else "stockfish")
    (folder / "Copying.txt").write_bytes(license_text)
    target.write_bytes(binary)
    target.chmod(0o755)
    return target


def install_engine():
    name, digest = ASSETS[sys.platform]
    dest = HOME / "engines"
    dest.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest).free < 640 * MiB:
        raise HTTPException(507, "Free at least 640 MB for Stockfish setup.")
    with tempfile.TemporaryDirectory(dir=dest) as folder:
        tmp = Path(folder)
        source = tmp / "archive"
        url = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/" + name
        with httpx.stream("GET", url, headers={"Accept-Encoding": "identity"}, timeout=90, follow_redirects=True) as response, source.open("wb") as out:
            response.raise_for_status()
            for block in chunks(response, 256 * MiB):
                out.write(block)
        with source.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Engine checksum mismatch")
        binary = unpack(source, tmp, sys.platform)
        with chess.engine.SimpleEngine.popen_uci(str(binary), timeout=10) as proc:
            proc.ping()
        shutil.copyfile(tmp / "Copying.txt", dest / "Stockfish-LICENSE.txt")
        os.replace(binary, dest / binary.name)


def register_setup(app, db):
    from .analysis import executable
    from .coach import MODEL, Explanation
    lock = Lock()
    gb = memory()
    runtime = app.state.ollama
    from . import ai_setup
    ai_setup.register_ai(app)
    legacy = runtime.local and not (HOME / "engines/ollama/.tempo-managed").exists()
    supported = sys.platform == "darwin" or (sys.platform in ("win32", "linux") and platform.machine().lower() in ("amd64","x86_64"))

    def preferences():
        with Session(db) as s:
            row = s.get(Preference, 1)
            if row:
                return Options(model=row.model, auto=row.auto)
        # Keep the pre-release workspace's locally installed model available.
        return Options(model=MODEL, auto=True) if legacy else Options(model="off")

    app.state.preferences = preferences

    @app.get("/api/setup")
    def setup():
        return dict(system="macOS" if sys.platform == "darwin" else platform.system(), arch=platform.machine(), ram=gb,
                    recommended=recommended(gb), engine=bool(executable()), supported=supported,
                    settings=preferences(), managed=runtime.local, external=runtime.external, aiSupported=ai_setup.supported(),
                    runtimeBytes=ai_setup.ARCHIVES.get(sys.platform, ("", 0))[1],
                    modelBytes=ai_setup.MODELS)

    @app.put("/api/setup")
    def save(options: Options):
        with Session(db) as s, s.begin():
            s.merge(Preference(id=1, model=options.model, auto=options.auto and options.model != "off"))
        return setup()

    @app.post("/api/setup/engine")
    def install():
        if not supported:
            raise HTTPException(400, "Install Stockfish manually for this platform.")
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "Another installation is running.")
        try:
            if not executable():
                install_engine()
            return setup()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502, "Could not install or verify Stockfish. Check your connection and retry.") from exc
        finally:
            lock.release()

    @app.delete("/api/setup/explanations")
    def clear():
        with Session(db) as s, s.begin():
            s.query(Explanation).delete()
        return {"ok": True}
