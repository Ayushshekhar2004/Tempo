# What Tempo stores

The local workspace holds the active profile, game archives including opponent names, reviews, generated puzzles, attempts, settings and saved move explanations. The SQLite database and exported backups are unencrypted. Keep them private. Tempo has no analytics service.

- Sync sends the requested public username to Chess.com and downloads completed games. Tempo never needs a Chess.com password.
- Installing Stockfish contacts GitHub and its download infrastructure. Tempo checks the pinned SHA-256 digest before installing the engine.
- Optional coaching sends position details, statistics and your questions to local Ollama. Setup can download the private runtime from GitHub and model files through Ollama’s registry. It sends the selected model name without game data. Ollama is separate software with its own settings and logs.
- A fresh token protects the API on each launch. Open the window through Tempo or its launcher. A copied server address alone will not authorize access. Do not share launch links. This does not protect against malware running under your account.
- On macOS and Linux, the application restricts its data directory and database to the owner. Windows uses the permissions inherited from your user profile. Use a trusted computer and keep it bound to loopback. Avoid publishing logs, screenshots with names, backups or the data directory.

## Remove data

Settings can clear saved AI explanations across all profiles. To reset everything, quit Tempo and back up anything you want to keep. Remove the data subfolder from the applicable workspace.

| Edition | Workspace |
| --- | --- |
| Public Mac app | ~/Library/Application Support/Tempo |
| Public Windows app | %LOCALAPPDATA%/Tempo |
| Public Ubuntu app | $XDG_DATA_HOME/tempo-chess or ~/.local/share/tempo-chess |
| Source or portable kit | Project folder |
| Custom location | TEMPO_HOME overrides the above |

Removing the app alone can leave data behind. Remove backups separately. Downloaded engines are in engines/. To remove Tempo’s private AI files, quit Tempo and remove only engines/ollama and models from the applicable workspace. Manage externally installed models through Ollama.
