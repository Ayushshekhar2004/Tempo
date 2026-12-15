"""Start the local app using the built frontend."""
import socket
import threading
import webbrowser

import uvicorn
from backend.main import ROOT, app

if __name__ == "__main__":
    if not (ROOT / "frontend/dist/index.html").exists():
        raise SystemExit("Build the frontend first. See README.md.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        print(f"Tempo is starting at {url}. Press Ctrl+C to stop.")
        threading.Timer(1, webbrowser.open, args=[url]).start()
        server = uvicorn.Server(uvicorn.Config(app))
        app.state.shutting_down = lambda: server.should_exit
        server.run(sockets=[sock])
