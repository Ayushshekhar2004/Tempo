"""Package an x86-64 Ubuntu desktop build for the system software installer."""
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
work = root / ".build"
bundle = work / "release/Tempo"
if platform.system() != "Linux" or platform.machine() != "x86_64":
    raise SystemExit("Build on Ubuntu 24.04 x86-64.")
if not (bundle / "_internal/PUBLIC_BUILD").is_file():
    raise SystemExit("Build with --public first.")

with tempfile.TemporaryDirectory() as temp:
    stage = Path(temp) / "pkg"
    app = stage / "opt/tempo-chess"
    shutil.copytree(bundle, app, symlinks=True)
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "webkit2gtk-4.1"], text=True)
    subprocess.run(["cc", "-O2", str(root/"desktop/linux.c"), "-o", str(app/"tempo-window"),
                    *flags.split()], check=True)
    desktop = stage / "usr/share/applications/tempo-chess.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text("""[Desktop Entry]
Type=Application
Name=Tempo Chess
Comment=Review completed chess games and train tactics locally
Exec=/opt/tempo-chess/Tempo
Icon=tempo-chess
Terminal=false
Categories=Game;BoardGame;
""")
    icon = stage / "usr/share/icons/hicolor/scalable/apps/tempo-chess.svg"
    icon.parent.mkdir(parents=True)
    shutil.copyfile(root / "frontend/public/tempo.svg", icon)
    control = stage / "DEBIAN/control"
    control.parent.mkdir(mode=0o755)
    control.write_text("""Package: tempo-chess
Version: 0.10.0~beta1
Architecture: amd64
Maintainer: Tempo contributors <174605679+Ayushshekhar2004@users.noreply.github.com>
Depends: libc6 (>= 2.39), libwebkit2gtk-4.1-0 (>= 2.40), libgtk-3-0t64
Section: games
Priority: optional
Description: Local chess game review and tactics training
""")
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(stage),
                    str(work / "Tempo-Linux-amd64.deb")], check=True)
