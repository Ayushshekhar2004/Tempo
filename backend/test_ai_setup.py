import asyncio
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
from backend.test_client import TestClient

from . import ai_setup
from .coach import Ollama
from .main import create_app


MODEL = "qwen3:1.7b"


class AiTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry_checks_range_and_checksum(self):
        requests = []
        def reply(request):
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(200, content=b"abc")
            self.assertEqual(request.headers["range"], "bytes=3-")
            return httpx.Response(206, content=b"def", headers={"content-range": "bytes 3-5/6"})

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/"test"
            client = httpx.AsyncClient(transport=httpx.MockTransport(reply))
            with patch.object(httpx, "AsyncClient", return_value=client), patch.object(asyncio, "sleep"):
                await ai_setup.download("https://example.com/test", target, 6,
                                        hashlib.sha256(b"abcdef").hexdigest(), lambda *_: None)
            self.assertEqual(target.read_bytes(), b"abcdef")
            client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"bad")))
            with patch.object(httpx, "AsyncClient", return_value=client), self.assertRaises(ai_setup.SetupError):
                await ai_setup.download("https://example.com/test", target, 3, "wrong", lambda *_: None)

    async def test_external_ollama_download_and_reuse(self):
        calls = []
        def answer(request):
            path = request.url.path
            calls.append(path)
            if path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": MODEL}] if "/api/pull" in calls else []})
            self.assertEqual(json.loads(request.content)["model"], MODEL)
            if path == "/api/pull":
                return httpx.Response(200, text='{"total":10,"completed":3}\n{"status":"success"}\n')
            self.assertEqual(path, "/api/show")
            return httpx.Response(200, json={"details": {"family": "qwen3"}})

        runtime = Ollama()
        runtime.local = False
        runtime.external = True
        setup = ai_setup.AISetup(runtime)
        real = httpx.AsyncClient
        def client(**kwargs):
            return real(**kwargs, transport=httpx.MockTransport(answer))
        with patch.object(httpx, "AsyncClient", side_effect=client):
            for _ in range(2):
                await setup.run(MODEL)
                self.assertEqual(setup.state["status"], "ready")
        self.assertEqual(calls.count("/api/pull"), 1)
        self.assertEqual(calls.count("/api/show"), 2)

    async def test_slow_start(self):
        runtime = Ollama()
        runtime.local = True
        with patch.object(ai_setup, "tags", side_effect=[httpx.ReadTimeout("slow"), {MODEL}]):
            self.assertEqual(await ai_setup.wait_for_server(None, runtime), {MODEL})

    async def test_only_damaged_partial_layers_are_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"blobs"
            folder.mkdir()
            name = "sha256-" + "a"*64
            for suffix in ["", "-partial", "-partial-1", "-partial-2"]:
                (folder / (name + suffix)).write_bytes(b"" if suffix.endswith("-1") else b"valid")
            other = folder / ("sha256-" + "b"*64 + "-partial-0")
            other.write_bytes(b"valid")
            ai_setup.quarantine_incomplete(folder)
            self.assertEqual(set(folder.iterdir()), {folder/name, other})
            self.assertEqual(len(list(Path(tmp).glob("interrupted-*/*"))), 3)

    async def test_interrupted_pull_retries(self):
        replies = iter(['{"error":"EOF"}', '{"status":"success"}'])
        def reply(request):
            return httpx.Response(200, text=next(replies))
        async with httpx.AsyncClient(base_url="http://localhost", transport=httpx.MockTransport(reply)) as client:
            with patch.object(asyncio, "sleep") as delay:
                await ai_setup.pull(client, MODEL, lambda *_: None)
                delay.assert_awaited_once()

    async def test_failed_pull(self):
        def failed(request):
            return httpx.Response(200, text='{"error":"registry unavailable"}\n')
        async with httpx.AsyncClient(base_url="http://localhost", transport=httpx.MockTransport(failed)) as client:
            with self.assertRaises(ai_setup.SetupError):
                await ai_setup.pull(client, MODEL, lambda *_: None)


class SetupAPI(unittest.TestCase):
    def test_restrict_cancel_and_restart(self):
        async def slow(model):
            await asyncio.Event().wait()
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(Path(tmp)/"test.db")
            app.state.ai_setup.prepare = slow
            with TestClient(app) as client:
                url = "/api/setup/ai"
                options = {"model": MODEL}
                before = client.get("/api/setup").json()["settings"]
                self.assertEqual(client.post(url, params={"model": "unknown"}).status_code, 422)
                self.assertEqual(client.post(url, params=options, headers={"Origin":"https://example.com"}).status_code, 403)
                for _ in range(2):
                    self.assertEqual(client.post(url, params=options).json()["status"], "running")
                    self.assertEqual(client.post(url, params=options).status_code, 409)
                    self.assertEqual(client.delete(url).json()["status"], "cancelled")
                    self.assertFalse(app.state.ollama.lock.locked())
                self.assertEqual(before, client.get("/api/setup").json()["settings"])
