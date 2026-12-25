# Building Tempo 0.13 beta

Build on the target OS in a fresh environment. Follow the README through the frontend build. Install a compatible Stockfish executable and set STOCKFISH_PATH for integration tests. The local Mac test package was built with Python 3.14.5 and the versions recorded in desktop/requirements-mac.lock. For that build, install the lock file in a clean environment in place of the requirements files.

```sh
python -m pip install -r desktop/requirements.txt
python -m unittest discover -v
python desktop/build.py --public
python desktop/source.py
```

The source script uses the vendored python-chess archive when present, otherwise it downloads the pinned source from PyPI and verifies its digest. Inspect .build/Tempo-source.zip before sharing.

- On Apple silicon run `python desktop/macos.py` for a local test package. The app uses an ad hoc signature. The installer is unsigned and macOS may block it.
- On Windows x64 install WebView2 and Inno Setup 6 and compile desktop/windows.iss. Test the installed app in a clean Windows account.
- On Ubuntu 24.04 amd64 install build-essential, pkg-config, libwebkit2gtk-4.1-dev and dpkg-dev. Run `python desktop/linux.py`. The .deb uses the system WebKitGTK runtime for the window. Run `/opt/tempo-chess/Tempo --check` after installation.
- The older portable scripts described in MIGRATION.md use different storage. Never distribute a personal workspace or transfer backup.

## Beta workflow

Branch builds test the frozen app from the expanded Mac package, install and uninstall on Windows and Ubuntu, and verify the setup page in WebKitGTK under Xvfb. Manual runs also produce private-workspace-free installer artifacts and corresponding source archives.

The tag v0.13.0-beta.1 enables publication in the upstream repository. Only after all three jobs pass does the release job gather installers, matching sources and checksums into a GitHub prerelease. Other tags do not publish. For future builds, update the version in packaging, the release condition, the settings footer and release notes together.

The release job uses Sigstore to sign and verify the Ubuntu package and SHA256SUMS before publishing. Windows and Mac installers lack publisher signatures. Before a stable release, sign Windows binaries and sign and notarize the Mac app and installer before producing checksums. Test normal installation, sync, review, upgrades and uninstall on physical computers.

Report bugs with OS, CPU, version, reproducible steps and a redacted error. Do not attach the local database.
