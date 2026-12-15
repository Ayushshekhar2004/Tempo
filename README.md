![Tempo — Turn your mistakes into practice](docs/tempo.svg)

# Tempo · Local chess coach

Find a recurring mistake, replay the exact position and train it again a few days later. Tempo imports completed Chess.com games by public username. Stockfish evaluates moves on your computer. Optional Qwen explanations run locally through Ollama.

**0.9 beta** · Tested on Apple silicon. Windows x64 packaging is experimental. No mobile or hosted version. Use only after a game ends. Independent of Chess.com.

## Run from source

Use Python 3.12 and Node.js 24 with npm. From the extracted project folder, create and activate an environment.

**macOS**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
```

**Windows Command Prompt**

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
```

**Both platforms**

```sh
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python run.py
```

Tempo opens in your browser on a temporary loopback port. Stop the server with Ctrl+C. For native builds see [release instructions](docs/RELEASE.md).

## Your first review

1. Install Stockfish 19 in setup or skip it for game replay. If the download fails, supply a compatible Stockfish executable via the STOCKFISH_PATH environment variable and restart.
2. Enter your public username and sync games. No password is needed. Start with a single standard game. Select a move to review it and compare the suggested continuation.
3. Review several games and check **Insights** for patterns across games. Click an example to see what the engine found.
4. Open **Training** and choose **Generate**. Tempo checks candidate positions a second time. Some games produce no puzzles. Generation runs on demand and shares the engine with reviews.
5. For optional coaching, install [Ollama](https://ollama.com/download), start it locally and run `ollama pull qwen3:4b-instruct` or `ollama pull qwen3:1.7b`. Choose the matching model in settings. If memory is tight, leave AI off or disable automatic explanations.

## How it works

React and TypeScript render the board and review controls. A local FastAPI server stores games and progress in SQLite. python-chess validates moves and communicates with Stockfish over UCI. Tempo calculates its own grades and accuracy. The language model explains engine evidence and can be wrong. Verify lines on the board.

[Scoring and training guide](docs/GUIDE.md) · [Privacy and deletion](docs/PRIVACY.md) · [Portable workspace migration](MIGRATION.md) · [Build and test](docs/RELEASE.md)

Tempo is released under [GPL-3.0-or-later](LICENSE), without warranty. See [third-party notices](THIRD_PARTY.md).
