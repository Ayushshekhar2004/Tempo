# Building Tempo 0.9 beta

Build on the target OS in a fresh environment. Follow the README through the frontend build. Install a compatible Stockfish executable and set STOCKFISH_PATH for integration tests. The Mac beta was built with Python 3.14.5 and the versions recorded in desktop/requirements-mac.lock. For that build, install the lock file in a clean environment in place of the requirements files.

```sh
python -m pip install -r desktop/requirements.txt
python -m unittest discover -v
python desktop/build.py --public
python desktop/source.py
```

The source script uses the vendored python-chess archive when present, otherwise it downloads the pinned source from PyPI and verifies its digest. Inspect .build/Tempo-source.zip before sharing.

- On Apple silicon run `python desktop/macos.py` for a local test package. The app uses an ad hoc signature. The installer is unsigned and macOS may block it.
- On Windows x64 install WebView2 and Inno Setup 6 and compile desktop/windows.iss. Test the installed app in a clean Windows account.
- The older portable scripts described in MIGRATION.md use different storage. Never distribute a personal workspace or transfer backup.

## Before publishing

1. Review the proposed GPL license, dependency notices and corresponding sources. Include the matching source zip beside each binary. Keep engines and models separate.
2. Review the Git file list for personal data and credentials. Use a clean checkout. Run the GitHub Actions matrix. Manual workflow runs produce test artifacts only.
3. Confirm first launch with no profile, sync a completed game, replay it, install Stockfish, review, generate puzzles, restart and check persistence. Test AI off and with a local model. Test uninstall and reinstall on each target.
4. For general binary distribution, sign the app and installer and notarize the Mac build. Sign and test Windows independently. Recompute checksums after signing. Until then prefer a source beta.
5. Tag the exact tested revision and list tested platforms, limitations, checksums and source download in the release. Keep screenshots free of account details.

Report bugs with OS, CPU, version, reproducible steps and a redacted error. Do not attach the local database.
