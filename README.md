![Tempo — Turn your mistakes into practice](docs/tempo.svg)

# Tempo · Local chess coach

Find a recurring mistake, replay the exact position and train it again a few days later. Tempo imports completed Chess.com games by public username. Stockfish evaluates moves on your computer. Optional Qwen explanations run locally through Ollama.

## [Download the desktop beta](https://github.com/Ayushshekhar2004/Tempo/releases)

Choose the Windows x64 `.exe`, Apple silicon `.pkg` or Ubuntu 24.04 x64 `.deb` under **Assets**. No Python or Node.js installation is needed. The Windows and Mac installers lack publisher signatures and may be blocked by your operating system. See the [installation guide](docs/BETA.md) for requirements.

After installation, open Tempo and choose **Install Stockfish 19**. Leave AI off to get started. [Review your first game](#your-first-review).

For completed games only. Independent of Chess.com.

## Run from source

### Linux x86-64

For Kali or Debian with Node.js 24 and npm available, run as your regular user.

```sh
sudo apt install git python3-venv nodejs npm
git clone https://github.com/Ayushshekhar2004/Tempo.git
cd Tempo
bash start-linux.sh
```

The launcher checks your Node version, installs dependencies in the project and builds the browser UI. Run `bash start-linux.sh` again to reopen it. Stop with Ctrl+C. Data and downloaded models stay in `~/.local/share/tempo-8b-preview` by default, separate from the desktop beta.

For the experimental coach, choose **Qwen3 8B** in setup, select **Set up Qwen3** and save. Allow 15 GB free for installation. Use 4B if responses are slow. The 0.12.0-beta.1 installers only support 1.7B and 4B.

### macOS and Windows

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
python -m pip install --upgrade pip==26.3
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
5. In 0.12, click **Set up Qwen3** in settings to install optional local coaching, then save. Tempo defaults to private Ollama and requires explicit opt-in to use an external server. If needed, Tempo installs Ollama and downloads the model automatically after you click. The older 0.10 beta requires manual setup. See [local AI setup](docs/GUIDE.md#runtime).

## How it works

React and TypeScript render the board and review controls. A local FastAPI server stores games and progress in SQLite. python-chess validates moves and communicates with Stockfish over UCI. Tempo calculates its own grades and accuracy. The language model explains engine evidence and can be wrong. Verify lines on the board.

[Scoring and training guide](docs/GUIDE.md) · [Privacy and deletion](docs/PRIVACY.md) · [Portable workspace migration](MIGRATION.md) · [Build and test](docs/RELEASE.md)

Tempo is released under [GPL-3.0-or-later](LICENSE), without warranty. See [third-party notices](THIRD_PARTY.md).
