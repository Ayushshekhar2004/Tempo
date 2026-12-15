"""Create a Windows source kit containing only an explicit set of public files."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    ".gitignore", "LICENSE", "THIRD_PARTY.md", "docs/proxy-tools-LICENSE.txt", "Setup Windows.cmd", "README.md", "MIGRATION.md", "run.py",
    "desktop_app.py", "backend/*.py", "backend/requirements.txt", "backend/openings/*.tsv",
    "desktop/*.py", "desktop/requirements.txt", "desktop/*.ico", "desktop/*.icns",
    "frontend/*.json", "frontend/*.ts", "frontend/index.html", "frontend/verify.mjs",
    "frontend/public/*.svg", "frontend/src/*.ts", "frontend/src/*.tsx", "frontend/src/*.css",
    "frontend/dist/index.html", "frontend/dist/tempo.svg", "frontend/dist/assets/*.css",
    "frontend/dist/assets/*.js",
]

if __name__ == "__main__":
    with zipfile.ZipFile(ROOT.parent / "Tempo-Lenovo.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for pattern in PATTERNS:
            files = sorted(ROOT.glob(pattern))
            if not files:
                raise FileNotFoundError(pattern)
            for path in files:
                if path.is_symlink():
                    raise ValueError(path)
                bundle.write(path, Path("Tempo-Lenovo") / path.relative_to(ROOT))
