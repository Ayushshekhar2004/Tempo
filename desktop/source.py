"""Create a source kit from public files only. Run after building the desktop app."""
import hashlib
from pathlib import Path
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "chess-1.11.2.tar.gz"
URL = "https://files.pythonhosted.org/packages/93/09/7d04d7581ae3bb8b598017941781bceb7959dd1b13e3ebf7b6a2cd843bc9/" + SOURCE
DIGEST = "a8b43e5678fdb3000695bdaa573117ad683761e5ca38e591c4826eba6d25bb39"
PUBLIC = """
.github/workflows/check.yml .gitignore README.md LICENSE THIRD_PARTY.md MIGRATION.md
desktop_app.py run.py start-linux.sh backend/*.py backend/requirements.txt backend/openings/*.tsv
desktop/*.py desktop/linux.c desktop/windows.iss desktop/requirements.txt desktop/requirements-mac.lock
desktop/tempo.ico desktop/tempo.icns frontend/package.json frontend/package-lock.json
frontend/tsconfig.json frontend/vite.config.ts frontend/index.html frontend/verify.mjs
frontend/public/tempo.svg frontend/src/*.tsx frontend/src/*.ts frontend/src/*.css
docs/proxy-tools-LICENSE.txt docs/BETA.md docs/GUIDE.md docs/PRIVACY.md docs/RELEASE.md docs/tempo.svg
""".split() + ["Build Mac.command", "Setup Windows.cmd", "Start.command"]


def build(source):
    if source.exists():
        data = source.read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected python-chess source digest")
    dest = ROOT / ".build/Tempo-source.zip"
    files = {}
    for pattern in PUBLIC:
        matches = sorted(ROOT.glob(pattern))
        if not matches:
            raise FileNotFoundError(pattern)
        for path in matches:
            if path.resolve() != path or not path.is_file():
                raise ValueError(path)
            files[path.relative_to(ROOT)] = path
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in files.items():
            archive.write(path, Path("Tempo") / name)
        archive.write(ROOT / ".build/THIRD-PARTY.txt", "Tempo/THIRD-PARTY.txt")
        archive.writestr("Tempo/vendor/" + SOURCE, data)
    print(dest)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "vendor" / SOURCE)
