# Tempo for Lenovo · Windows x64

## First launch

1. Install Python 3.12 x64 with the Windows Python launcher. Check that `py -3.12 --version` works in Command Prompt. Install the Microsoft Edge WebView2 Runtime if your PC lacks it.
2. Extract **Tempo-Lenovo.zip** into a writable location such as Documents. Open the extracted **Tempo-Lenovo** folder. Keep the whole folder together.
3. To carry your history over, copy **Tempo-private.tempo** next to **Setup Windows.cmd** before first launch. Keep the backup private. It is an unencrypted SQLite database. Omit it for a fresh profile.
4. Double-click **Setup Windows.cmd**. Allow time for the Python packages, Stockfish download and local executable build. The setup checks the official Windows x64 Stockfish 19 archive against its SHA-256 digest. It only imports a backup if the destination database is absent.
5. Open **Tempo/Tempo.exe**. Create a shortcut to it if desired. The data stays in the parent folder under **data/tempo.sqlite3**. Check the profile and game count against the Mac. There is no automatic cross-device sync.

The ZIP includes the compiled frontend. For a GitHub checkout install Node.js 24 with npm as well. The setup script builds the missing frontend. If you change the UI later, run `npm.cmd --prefix frontend ci` and `npm.cmd --prefix frontend run build` before rebuilding. Rename an earlier Tempo executable folder before rerunning setup. Keep data and engines in place.

## Local AI

Install Ollama for Windows and run it on its default loopback port 11434. In Command Prompt run `ollama pull qwen3:4b-instruct`. Then open Insights and ask a question. While it is answering, use `ollama ps` to check whether Ollama uses the RTX GPU. The app can still use Stockfish without Qwen. Never copy the Mac executables or the models/runtime folder.

## Troubleshooting

- If Stockfish setup fails, download the Windows x64 version of Stockfish 19 from [the official release](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19). Extract the engine to **engines/stockfish.exe**. Relaunch Tempo.
- If the desktop window fails, check **data/desktop.log** and **data/desktop-check.json**. From the extracted folder run `.venv\Scripts\python.exe run.py` to open the browser version.
- Setup preserves existing data. To restore a backup after first launch, close Tempo and move the entire current data folder to a safe location first. Run `py -3.12 desktop/transfer.py restore Tempo-private.tempo`. This restores a snapshot and does not merge two databases.

## Export a newer snapshot from the Mac

Close Tempo, open Terminal in the chess-coach folder, and run the following with an unused filename.

```sh
.venv/bin/python desktop/transfer.py backup ../Tempo-private-new.tempo
```

Copy it privately and name it **Tempo-private.tempo** on Windows. The snapshot includes all local profiles, games, reviews, puzzles, attempts and cached explanations. It excludes models, app binaries and temporary chats.

## Mac rebuild

Keep **Tempo.app** in the chess-coach folder beside **run.py**, data, models and engines. Moving it alone changes the workspace to Library/Application Support/Tempo. To rebuild from source with Python and Node installed, run **Build Mac.command**. It creates an ad-hoc signed local build. The package is not Apple-notarized. If Tempo.app is already present, the rebuild is left in **.build/release**. Quit Tempo before replacing the old app.
