"""Build a non-relocating macOS test installer from the public application."""
from pathlib import Path
import plistlib
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
bundle = root / ".build/release/Tempo.app"
if not (bundle / "Contents/Resources/PUBLIC_BUILD").exists():
    raise SystemExit("Run desktop/build.py --public first.")
with tempfile.TemporaryDirectory() as temp:
    stage = Path(temp)/"root"
    stage.mkdir()
    subprocess.run(["ditto", str(bundle), str(stage/"Tempo.app")], check=True)
    manifest = Path(temp)/"components.plist"
    subprocess.run(["pkgbuild", "--analyze", "--root", str(stage), str(manifest)], check=True)
    items = plistlib.loads(manifest.read_bytes())
    for item in items:
        item["BundleIsRelocatable"] = False
    manifest.write_bytes(plistlib.dumps(items))
    subprocess.run(["pkgbuild", "--root", str(stage), "--component-plist", str(manifest),
                    "--identifier", "local.tempo.chess.beta", "--version", "0.9.0",
                    "--install-location", "/Applications",
                    str(root/".build/Tempo-macOS-arm64-beta.pkg")], check=True)
