# Third-party software

Tempo's application code uses GPL-3.0-or-later. See LICENSE. The text and assets of each dependency retain their respective licenses.

- [python-chess](https://github.com/niklasf/python-chess) 1.11.2, GPL-3.0-or-later, provides move checking, PGN support and UCI communication. The release source kit includes its matching source archive.
- [Lichess opening data](https://github.com/lichess-org/chess-openings) is distributed under CC0. The original TSV files are under backend/openings.
- React, React DOM, react-chessboard, chess.js, lucide-react and their runtime dependencies supply the interface. The desktop build generates a software inventory and gathers available license texts from installed packages. See THIRD-PARTY.txt in the application resources.
- Python, FastAPI, SQLAlchemy, Uvicorn, httpx, pywebview and their dependencies provide the local application runtime. PyInstaller is used under its bootloader exception.
- Stockfish is downloaded separately from the [official Stockfish 19 release](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19) at the user's request. Its GPL license accompanies the downloaded engine. [Stockfish source](https://github.com/official-stockfish/Stockfish/tree/sf_19).
- [Ollama](https://github.com/ollama/ollama/releases/tag/v0.40.22) and [Qwen3](https://ollama.com/library/qwen3) are optional downloads from their respective providers. No model weights are in the desktop package.

Tempo is independent of Chess.com, Lichess, Stockfish, Ollama and Qwen. It uses only completed games from Chess.com's public archives. Its grading and accuracy formulas are independent estimates.
