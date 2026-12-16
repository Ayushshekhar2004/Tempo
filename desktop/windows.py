"""Prepare a local Windows build and optional dependencies."""
import shutil
import subprocess
import sys

from transfer import ROOT, DATABASE, copy_database

def stockfish():
    sys.path.insert(0, str(ROOT))
    from backend.setup import install_engine
    if not (ROOT / "engines/stockfish.exe").exists():
        install_engine()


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
