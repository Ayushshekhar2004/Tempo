"""Native desktop entry point with a loopback-only local server."""
import os
import json
import logging
import multiprocessing
import socket
import sys
import threading
import time
from urllib.request import build_opener, ProxyHandler, Request

import uvicorn
from backend.main import app, ROOT
from backend.paths import HOME


def run():
    from backend.analysis import executable
    from backend.classification import book

    if not (ROOT / "frontend/dist/index.html").is_file():
        raise RuntimeError("Rebuild the frontend before starting Tempo.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        config = uvicorn.Config(app, loop="asyncio", http="h11", ws="none",
                                proxy_headers=False, access_log=False, log_config=None, log_level="warning")
        server = uvicorn.Server(config)
        app.state.shutting_down = lambda: server.should_exit
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(300):
                if server.started or not thread.is_alive():
                    break
                time.sleep(0.05)
            if not server.started:
                raise RuntimeError("Local server failed to start.")
            if "--check" in sys.argv:
                opener = build_opener(ProxyHandler({}))
                def read(path):
                    headers = {"Authorization": "Bearer " + app.state.session_token}
                    with opener.open(Request(url + path, headers=headers), timeout=8) as response:
                        return response.read()
                import re
                page = read("/")
                assert b'id="root"' in page
                for path in re.findall(rb'(?:href|src)="(/[^"]+)"', page):
                    assert read(path.decode())
                assert len(book()) > 3000
                setup = json.loads(read("/api/setup"))
                assert setup["aiSupported"] and setup["runtimeBytes"] > 0
                assert {"qwen3:1.7b", "qwen3:4b-instruct"} <= setup["modelBytes"].keys()
                assert json.loads(read("/api/setup/ai"))["status"] == "idle"
                if sys.platform == "linux":
                    import zstandard
                    zstandard.ZstdDecompressor()
                has_profile = bool(json.loads(read("/api/profile")))
                report = dict(frontend=True, ai_setup=True, openings=len(book()), stockfish=bool(executable()),
                              profile=has_profile)
                if executable():
                    import chess.engine
                    with chess.engine.SimpleEngine.popen_uci(executable(), timeout=15) as proc:
                        proc.ping()
                if has_profile:
                    report["games"] = json.loads(read("/api/games"))["total"]
                    report["puzzles"] = json.loads(read("/api/training"))["total"]
                (HOME / "data/desktop-check.json").write_text(json.dumps(report))
            elif sys.platform == "linux":
                import subprocess
                from pathlib import Path
                env = os.environ.copy()
                # Keep the system WebKit runtime separate from frozen libraries.
                if "LD_LIBRARY_PATH_ORIG" in env:
                    env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
                else:
                    env.pop("LD_LIBRARY_PATH", None)
                command = [str(Path(sys.executable).with_name("tempo-window")), url]
                if "--test-window" in sys.argv:
                    command.append("--test-window")
                subprocess.run(command, env=env, check=True, input=app.state.session_token, text=True)
            else:
                import webview
                webview.create_window("Tempo", url + "/#tempo=" + app.state.session_token, width=1180, height=830,
                                      min_size=(820, 630), background_color="#F6F5ED")
                webview.start(private_mode=True)
        finally:
            server.should_exit = True
            thread.join(12)
            if thread.is_alive():
                app.state.ollama.close()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if os.name == "posix":
        os.umask(0o077)
    (HOME / "data").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=HOME / "data/desktop.log", level=logging.WARNING)
    try:
        run()
    except Exception:
        logging.exception("Tempo could not start")
        raise
