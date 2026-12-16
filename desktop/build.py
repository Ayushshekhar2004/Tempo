"""Build with the host OS and its own Python interpreter."""
from pathlib import Path
import os
import subprocess
import sys
from notices import notices

root = Path(__file__).resolve().parents[1]
mac = sys.platform == "darwin"
if sys.platform not in ("darwin", "win32", "linux"):
    raise SystemExit("Build on macOS, Windows or Linux.")
if not (root / "frontend/dist/index.html").is_file():
    raise SystemExit("Run npm --prefix frontend run build first.")
work = root / ".build"
work.mkdir(exist_ok=True)
os.environ["PYINSTALLER_CONFIG_DIR"] = str(work / "cache")
options = ["--name", "Tempo", "--windowed", "--onedir", "--noconfirm",
           "--add-data", str(root / "frontend/dist") + ":frontend/dist",
           "--add-data", str(root / "backend/openings") + ":backend/openings",
           "--hidden-import", "uvicorn.loops.asyncio",
           "--hidden-import", "uvicorn.protocols.http.h11_impl",
           "--hidden-import", "uvicorn.lifespan.on",
           "--workpath", str(work / "tmp"), "--specpath", str(work),
           "--distpath", str(work / "release")]
if sys.platform == "linux":
    options += ["--exclude-module", "webview"]
else:
    options += ["--icon", str(root / "desktop/tempo.") + ("icns" if mac else "ico")]
if "--public" in sys.argv:
    marker = work / "PUBLIC_BUILD"
    marker.write_text("0.11.0-beta.1")
    for asset in (marker, root / "LICENSE", notices(root, work)):
        options.extend(["--add-data", str(asset) + ":."])
if mac:
    options += ["--osx-bundle-identifier", "local.tempo.chess"]
subprocess.run([sys.executable, "-m", "PyInstaller", *options, str(root / "desktop_app.py")],
               check=True, cwd=root)
if mac:
    import plistlib
    bundle = work / "release" / "Tempo.app"
    plist = bundle / "Contents" / "Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(CFBundleShortVersionString="0.11.0", CFBundleVersion="11",
                NSAppTransportSecurity={"NSAllowsLocalNetworking": True})
    plist.write_bytes(plistlib.dumps(info))
    subprocess.run(["codesign", "--force", "--sign", "-", str(bundle)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(bundle)], check=True)

