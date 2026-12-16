"""Opt-in installation of a private Ollama runtime and local Qwen models."""
import asyncio
import hashlib
import json
import logging
import platform
import re
import shutil
import sys
import tarfile
import tempfile
import zipfile
from contextlib import ExitStack
from pathlib import Path

import httpx
from fastapi import HTTPException

from .paths import HOME

VERSION = "v0.40.22"
# Official release archives, compressed bytes and GitHub release SHA-256 digests.
ARCHIVES = {
    "darwin": ("ollama-darwin.tgz", 193525367,
               "52d17a0e4611b998c30aab437361a93503e0a9d0c9dc89e8f7eec21794aaa042"),
    "win32": ("ollama-windows-amd64.zip", 1770695005,
              "8c07d3b7cdc20d8d5a5e129b44f2001e1bd55a06623c448ddcfa91673103f0a8"),
    "linux": ("ollama-linux-amd64.tar.zst", 1681162041,
              "6145ff43ff5238ad5ff4ddec271f45ab87e6f068dd6be8c288b95417e78c4bc2"),
}
MODELS = {"qwen3:1.7b": 1_400_000_000, "qwen3:4b-instruct": 2_700_000_000, "qwen3:8b": 5_200_000_000}


class SetupError(Exception):
    pass


def supported():
    arch = platform.machine().lower()
    return (sys.platform == "darwin" and arch == "arm64") or (
        sys.platform in ("linux", "win32") and arch in ("amd64", "x86_64"))


def executable(system):
    return {"win32": "ollama.exe", "linux": "bin/ollama"}.get(system, "ollama")


def extract(source, folder, system):
    maximum = min(8 * 1024**3, shutil.disk_usage(folder).free - 128 * 1024**2)
    if system == "win32":
        with zipfile.ZipFile(source) as archive:
            if sum(i.file_size for i in archive.infolist()) > maximum:
                raise SetupError("Insufficient space or oversized runtime.")
            for item in archive.infolist():
                if not (folder / item.filename).resolve().is_relative_to(folder.resolve()):
                    raise SetupError("Invalid Ollama archive path.")
                archive.extract(item, folder)
    else:
        with ExitStack() as stack:
            stream = stack.enter_context(source.open("rb"))
            if system == "linux":
                import zstandard
                stream = stack.enter_context(zstandard.ZstdDecompressor().stream_reader(stream))
            archive = stack.enter_context(tarfile.open(fileobj=stream, mode="r|*"))
            def bounded(member, destination):
                nonlocal maximum
                maximum -= member.size
                if maximum < 0:
                    raise SetupError("Insufficient space or oversized runtime.")
                return tarfile.data_filter(member, destination)
            archive.extractall(folder, filter=bounded)
    binary = folder / executable(system)
    if not binary.is_file() or binary.is_symlink():
        raise SetupError("The downloaded Ollama runtime is incomplete.")
    binary.chmod(0o755)
    (folder / ".tempo-managed").write_text(VERSION)


async def download(url, source, size, expected, progress):
    digest = hashlib.sha256()
    progress("Downloading Ollama", 0, size)
    async with httpx.AsyncClient(follow_redirects=True, timeout=90) as client:
        with source.open("wb") as out:
            for attempt in range(3):
                offset = out.tell()
                headers = {"Accept-Encoding": "identity"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                try:
                    async with client.stream("GET", url, headers=headers) as response:
                        if response.status_code in (408, 429, 500, 502, 503, 504) and attempt < 2:
                            progress("Reconnecting to GitHub", out.tell(), size)
                            await asyncio.sleep(3 * (attempt + 1))
                            continue
                        response.raise_for_status()
                        if response.headers.get("content-encoding", "identity").lower() != "identity":
                            raise SetupError("Unexpected runtime compression.")
                        if response.status_code == 206:
                            if not response.headers.get("content-range", "").startswith(f"bytes {offset}-"):
                                raise SetupError("Invalid download range. Please retry.")
                        elif offset:
                            out.seek(0)
                            out.truncate()
                            digest = hashlib.sha256()
                        async for chunk in response.aiter_bytes(256 * 1024):
                            if out.tell() + len(chunk) > size:
                                raise SetupError("Unexpected Ollama download size.")
                            digest.update(chunk)
                            out.write(chunk)
                            progress("Downloading Ollama", out.tell(), size)
                    if out.tell() == size:
                        break
                except httpx.TransportError:
                    if attempt == 2:
                        raise
                progress("Reconnecting to GitHub", out.tell(), size)
                await asyncio.sleep(2)
    if digest.hexdigest() != expected:
        raise SetupError("Ollama verification failed. Retry the download.")


async def install(runtime, progress):
    if not supported():
        raise SetupError("Start an existing local Ollama server on this platform, then retry.")
    name, size, expected = ARCHIVES[sys.platform]
    dest = HOME / "engines" / "ollama"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise SetupError("An existing Ollama folder needs attention. It was left untouched.")
    url = f"https://github.com/ollama/ollama/releases/download/{VERSION}/{name}"
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        source, folder = Path(temp)/"archive", Path(temp)/"runtime"
        folder.mkdir()
        await download(url, source, size, expected, progress)
        progress("Installing verified Ollama")
        # Let the worker finish before cleaning up its temporary directory.
        worker = asyncio.create_task(asyncio.to_thread(extract, source, folder, sys.platform))
        try:
            await asyncio.shield(worker)
        except asyncio.CancelledError:
            await worker
            raise
        folder.rename(dest)
        runtime.configure()


async def tags(client):
    response = await client.get("/api/tags", timeout=4)
    response.raise_for_status()
    return {m["name"] for m in response.json()["models"]}


async def wait_for_server(client, runtime):
    deadline = asyncio.get_running_loop().time() + 60
    while True:
        try:
            return await tags(client)
        except (httpx.ConnectError, httpx.ReadTimeout):
            if not runtime.local or asyncio.get_running_loop().time() >= deadline:
                raise SetupError("Ollama could not start. Restart Tempo and retry.")
            if runtime.process and runtime.process.poll() is not None:
                raise SetupError("Ollama exited during startup.")
            await asyncio.sleep(.25)


def quarantine_incomplete(folder):
    """Set aside broken Ollama resume files, leaving completed layers intact."""
    if folder.is_symlink() or not folder.is_dir():
        return
    for part in folder.glob("sha256-*-partial-*"):
        if not re.fullmatch(r"sha256-[0-9a-f]{64}-partial-[0-9]+", part.name):
            continue
        if part.is_symlink() or not part.is_file() or part.stat().st_size:
            continue
        prefix = part.name.rsplit("-", 1)[0]
        quarantine = Path(tempfile.mkdtemp(dir=folder.parent, prefix="interrupted-"))
        for item in folder.glob(prefix + "*"):
            if (re.fullmatch(prefix + r"(?:-[0-9]+)?", item.name)
                    and item.is_file() and not item.is_symlink()):
                item.rename(quarantine / item.name)


async def pull(client, model, progress, private=False):
    for attempt in range(3):
        try:
            return await pull_once(client, model, progress)
        except httpx.TransportError as exc:
            if attempt == 2:
                raise SetupError("Model download was interrupted. Retry to resume.") from exc
            if private and str(exc) == "EOF":
                quarantine_incomplete(HOME / "models/blobs")
            progress("Reconnecting to the model registry")
            await asyncio.sleep(3 * (attempt + 1))


async def pull_once(client, model, progress):
    progress("Connecting to the model registry")
    async with client.stream("POST", "/api/pull", json={"model": model, "stream": True}) as reply:
        reply.raise_for_status()
        async for line in reply.aiter_lines():
            if not line:
                continue
            part = json.loads(line)
            if part.get("error"):
                reason = str(part["error"]).lower()
                if any(word in reason for word in ("eof", "timeout", "reset by peer", "broken pipe")):
                    raise httpx.ReadError("EOF" if reason.strip() == "eof" else "Interrupted model transfer")
                raise SetupError("Model download failed. Check your connection and free disk space.")
            if part.get("status") == "success":
                return
            if part.get("total"):
                progress("Downloading Qwen layer", part.get("completed", 0), part["total"])
            else:
                progress("Preparing Qwen")
    raise httpx.ReadError("Missing final model status")


class AISetup:
    def __init__(self, runtime):
        self.runtime = runtime
        self.task = None
        self.state = dict(status="idle", model=None)

    def progress(self, message, completed=0, total=0):
        self.state.update(message=message, completed=completed, total=total)

    async def prepare(self, model):
        runtime = self.runtime
        self.progress("Checking local Ollama")
        if not runtime.local and not runtime.external:
            if supported():
                required = MODELS[model] + (1_000_000_000 if sys.platform == "darwin" else 8_000_000_000)
                if shutil.disk_usage(HOME).free < required:
                    raise SetupError(f"Free at least {required / 1e9:.1f} GB and retry.")
            await install(runtime, self.progress)
        self.progress("Starting Ollama")
        runtime.start()
        async with httpx.AsyncClient(base_url="http://" + runtime.host, trust_env=False, timeout=120) as client:
            installed = await wait_for_server(client, runtime)
            if model not in installed:
                if runtime.local and shutil.disk_usage(HOME).free < MODELS[model]:
                    raise SetupError("Free some disk space for the selected model and retry.")
                await pull(client, model, self.progress, private=runtime.local)
            self.progress("Checking the installed model")
            if model not in await tags(client):
                raise SetupError("Ollama could not find the selected model. Please retry.")
            result = await client.post("/api/show", json={"model": model})
            result.raise_for_status()
            if not result.json().get("details"):
                raise SetupError("Ollama could not read the model. Please retry.")

    async def run(self, model):
        if not self.runtime.lock.acquire(blocking=False):
            self.state.update(status="error", message="Wait for the current coaching answer and retry.")
            return
        try:
            await self.prepare(model)
            self.state.update(status="ready", message="Qwen is ready for local coaching.")
        except asyncio.CancelledError:
            self.state.update(status="cancelled", message="Setup cancelled. You can retry later.")
        except SetupError as exc:
            self.state.update(status="error", message=str(exc))
        except Exception:
            logging.exception("Local coach setup failed")
            self.state.update(status="error", message="Setup failed. Check your connection and free space, then retry.")
        finally:
            self.runtime.lock.release()

    async def stop(self):
        if self.task and not self.task.done():
            if not self.task.cancelling():
                self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            if self.state["status"] == "running":
                self.state.update(status="cancelled", message="Setup cancelled.")


def register_ai(app):
    setup = app.state.ai_setup = AISetup(app.state.ollama)

    @app.get("/api/setup/ai")
    async def status():
        return setup.state

    @app.post("/api/setup/ai")
    async def start(model: str):
        if model not in MODELS:
            raise HTTPException(422, "Select a supported Qwen model.")
        if setup.task and not setup.task.done():
            raise HTTPException(409, "AI setup is already running.")
        setup.state = dict(status="running", model=model, message="Checking local Ollama")
        setup.task = asyncio.create_task(setup.run(model))
        return setup.state

    @app.delete("/api/setup/ai")
    async def cancel():
        await setup.stop()
        return setup.state
