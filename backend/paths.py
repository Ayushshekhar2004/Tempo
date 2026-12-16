"""Separate packaged resources from the writable, portable workspace."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def workspace():
    if os.getenv("TEMPO_HOME"):
        return Path(os.environ["TEMPO_HOME"]).expanduser().resolve()
    if not getattr(sys, "frozen", False):
        return ROOT
    if (ROOT / "PUBLIC_BUILD").exists():
        if sys.platform == "darwin":
            return Path.home() / "Library/Application Support/Tempo"
        if sys.platform == "linux":
            base = Path(os.environ.get("XDG_DATA_HOME", ""))
            return (base if base.is_absolute() else Path.home() / ".local/share") / "tempo-chess"
        return Path(os.environ["LOCALAPPDATA"]) / "Tempo"
    binary = Path(sys.executable).resolve()
    if sys.platform == "darwin":
        parent = binary.parents[3]
        if (parent / "run.py").is_file() or (parent / "data/tempo.sqlite3").is_file():
            return parent
        return Path.home() / "Library/Application Support/Tempo"
    return binary.parents[1]


HOME = workspace()
