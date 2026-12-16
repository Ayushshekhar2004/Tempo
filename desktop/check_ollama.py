"""CI integration check for a clean, private runtime without downloading weights."""
import asyncio
import os
from pathlib import Path
import tempfile

import httpx


async def check():
    with tempfile.TemporaryDirectory() as folder:
        folder = str(Path(folder).resolve())
        os.environ["TEMPO_HOME"] = folder
        from backend.ai_setup import install, wait_for_server
        from backend.coach import Ollama
        runtime = Ollama()
        try:
            def progress(message, *_):
                nonlocal stage
                stage = message
            stage = "Initializing"
            await install(runtime, progress)
            stage = "Validating runtime path"
            assert runtime.local and runtime.binary.is_relative_to(Path(folder).resolve())
            stage = "Starting private runtime"
            runtime.start()
            async with httpx.AsyncClient(base_url="http://" + runtime.host, trust_env=False) as client:
                assert await wait_for_server(client, runtime) == set()
                print("Private Ollama started with an empty library.")
        except Exception as exc:
            reason = type(exc).__name__
            if isinstance(exc, httpx.HTTPStatusError):
                reason += " HTTP " + str(exc.response.status_code)
            elif not isinstance(exc, httpx.HTTPError):
                reason += " " + str(exc).splitlines()[0][:180] if str(exc) else ""
            print(f"::error::{stage} failed ({reason})")
            raise
        finally:
            runtime.close()


if __name__ == "__main__":
    asyncio.run(check())
