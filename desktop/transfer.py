"""Portable SQLite snapshots. Never replace existing data."""
import argparse
import os
from pathlib import Path
import sqlite3
import tempfile
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "tempo.sqlite3"
TABLES = ("profile", "games", "reviews", "puzzles", "puzzle_attempts")


def copy_database(source: Path, target: Path):
    if target.exists():
        raise FileExistsError(f"Existing file left untouched: {target}")
    source = source.resolve(strict=True)
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        temp = Path(folder) / "snapshot.db"
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(temp)) as out:
            src.backup(out)
            out.execute("PRAGMA trusted_schema=OFF")
            if out.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Invalid SQLite snapshot.")
            tables = {row[0] for row in out.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not set(TABLES).issubset(tables):
                raise ValueError("This file does not contain a complete Tempo database.")
            counts = {table: out.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}
        temp.chmod(0o600)
        if os.name == "nt":
            temp.rename(target)
        else:
            os.link(temp, target)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    pair = (DATABASE, args.file) if args.action == "backup" else (args.file, DATABASE)
    print(copy_database(*pair))
