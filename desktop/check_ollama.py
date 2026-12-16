"""CI integration check for a clean, private runtime without downloading weights."""
import asyncio
import os
from pathlib import Path
import tempfile

import httpx


async def check():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["TEMPO_HOME"] = folder
        from backend.ai_setup import install, tags
        from backend.coach import Ollama
        runtime = Ollama()
        try:
            await install(runtime, lambda *_: None)
            assert runtime.local and runtime.binary.is_relative_to(Path(folder).resolve())
            runtime.start()
            async with httpx.AsyncClient(base_url="http://" + runtime.host, trust_env=False) as client:
                for _ in range(80):
                    try:
                        assert await tags(client) == set()
                        print("Private Ollama started with an empty library.")
                        return
                    except httpx.ConnectError:
                        await asyncio.sleep(.25)
            raise RuntimeError("Private Ollama failed to respond")
        finally:
            runtime.close()


if __name__ == "__main__":
    asyncio.run(check())
