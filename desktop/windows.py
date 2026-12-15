"""Prepare a local Windows build and optional dependencies."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

from transfer import ROOT, DATABASE, copy_database

URL = ("https://github.com/official-stockfish/Stockfish/releases/download/"
       "sf_19/stockfish-windows-x86-64-universal.zip")
DIGEST = "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"


def stockfish():
    folder = ROOT / "engines"
    folder.mkdir(exist_ok=True)
    target = folder / "stockfish.exe"
    if target.exists():
        return
    print("Downloading Stockfish 19 for Windows x64...")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        source = Path(temp) / "engine.zip"
        urlretrieve(URL, source)
        with source.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != DIGEST:
                raise RuntimeError("Stockfish checksum failed.")
        with ZipFile(source) as archive:
            files = [p for p in archive.namelist() if p.lower().endswith(".exe")
                     and Path(p).name.lower().startswith("stockfish")]
            if len(files) != 1:
                raise RuntimeError("Unexpected Stockfish archive.")
            with archive.open(files[0]) as src, (Path(temp)/"stockfish.exe").open("wb") as out:
                shutil.copyfileobj(src, out)
        (Path(temp)/"stockfish.exe").rename(target)


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Run on Windows x64.")
    backup = ROOT / "Tempo-private.tempo"
    if backup.exists() and not DATABASE.exists():
        print("Restoring your local snapshot", copy_database(backup, DATABASE))
    elif DATABASE.exists():
        print("Keeping the existing Tempo database.")
    try:
        stockfish()
    except Exception as exc:
        print("Stockfish setup failed.", exc, "Follow MIGRATION.md to retry.")
    subprocess.run([sys.executable, "desktop/build.py"], cwd=ROOT, check=True)
    dest = ROOT / "Tempo"
    if dest.exists():
        raise SystemExit("Keep your existing Tempo folder or rename it before rebuilding.")
    shutil.copytree(ROOT / ".build/release/Tempo", dest)
    subprocess.run([str(dest/"Tempo.exe"), "--check"], check=True)
    print("Ready. Double-click Tempo\\Tempo.exe.")
