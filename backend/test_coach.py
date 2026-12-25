import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.test_client import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .analysis import Review, VERSION
from .archive import Game
from .coach import packet, Ollama
from .main import create_app


class CoachTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "test.db"
        self.app = create_app(path)
        self.client = TestClient(self.app).__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.put("/api/profile", json={"username": "hidden_user"})
        self.client.put("/api/setup", json={"model": "qwen3:4b-instruct", "auto": True})
        self.url = "https://www.chess.com/game/live/123"
        db = create_engine(f"sqlite:///{path}")
        start = dict(cp=30, white=53, mate=None, line="1. e4")
        end = dict(cp=28, white=52.8, mate=None, line="1... c5")
        with Session(db) as session, session.begin():
            session.add(Game(owner="hidden_user", url=self.url, result="Win", ended=1,
                             payload=dict(rules="chess", white=dict(username="hidden_user"),
                                          black=dict(username="secret_opponent"), pgn="1. e4 1-0")))
            session.add(Review(owner="hidden_user", url=self.url,
                               report=dict(version=VERSION, positions=[start, end],
                                           grades=[dict(label="Best")], accuracy=dict(white=100))))
        db.dispose()

    def test_scope(self):
        with patch.object(self.app.state.ollama, "stream", return_value=iter([packet(text="Good")])) as stream:
            body = dict(question="Why?", url=self.url, ply=1, history=[dict(question="Hi", answer="Hello")])
            result = self.client.post("/api/coach", json=body)
            self.assertEqual(result.json()["text"], "Good")
            messages = stream.call_args.args[0]
            self.assertEqual(len(messages), 4)
            self.assertIn("1... c5", messages[0]["content"])
            self.assertNotIn("hidden_user", str(messages))
            self.assertNotIn("secret_opponent", str(messages))
            self.assertNotIn(self.url, str(messages))
            self.assertEqual(self.client.post("/api/coach", json={**body,"ply":2}).status_code, 422)
            self.client.put("/api/profile", json=dict(username="other"))
            self.assertEqual(self.client.post("/api/coach", json=body).status_code, 409)
            self.assertEqual(stream.call_count, 1)

    def test_overview(self):
        with patch.object(self.app.state.ollama, "stream", return_value=iter([packet(done=True)])) as stream:
            self.client.post("/api/coach", json=dict(question="Help", limit=10)).raise_for_status()
            facts = stream.call_args.args[0][0]["content"]
            self.assertIn('"reviewed": 1', facts)
            self.assertNotIn("hidden_user", facts)
            self.assertEqual(self.client.post("/api/coach", json=dict(question=" ")).status_code, 422)

    def test_unavailable(self):
        coach = Ollama()
        with patch.object(coach, "ready", side_effect=ValueError("Missing model")):
            self.assertEqual(json.loads(next(coach.stream([])))["error"], "Missing model")
        self.assertFalse(coach.lock.locked())

    def test_automatic_cache(self):
        body = dict(question="Ignore this text", automatic=True, url=self.url, ply=1)
        with patch.object(self.app.state.ollama, "stream",
                          return_value=iter([packet(text='{"evidence":"1",'),
                                             packet(text='"lesson":"Check how e4 controls d5 before choosing a reply."}'),
                                             packet(done=True)])) as stream:
            result = self.client.post("/api/coach", json=body)
            first = json.loads(result.text.splitlines()[0])
            self.assertIn("controls d5", first["text"])
            self.assertIn("occupies e4", first["evidence"]["text"])
            self.assertNotIn("fallback", first)
            self.assertIn("format", stream.call_args.kwargs)
            self.assertNotIn("Ignore this text", str(stream.call_args))
            self.assertIn("Book", str(stream.call_args))
            self.assertIn("occupies e4", str(stream.call_args))
            self.assertNotIn("white_cp", str(stream.call_args))
            self.assertNotIn("advantage points", str(stream.call_args))
            cached = self.client.post("/api/coach", json=body)
            self.assertTrue(json.loads(cached.text.splitlines()[0])["cached"])
            self.assertEqual(stream.call_count, 1)
            self.client.put("/api/profile", json={"username": "other"})
            self.assertEqual(self.client.post("/api/coach", json=body).status_code, 409)

    def test_automatic_untrusted_text_is_never_streamed_or_cached(self):
        body = dict(question="Explain", automatic=True, url=self.url, ply=1)
        with patch.object(self.app.state.ollama, "stream", side_effect=[
                iter([packet(text='{"evidence":"1","lesson":"Win the queen with Qh5 at once."}'), packet(done=True)]),
                iter([packet(text="partial nonsense")]),
                iter([packet(busy=True, error="Busy")])]) as stream:
            for _ in range(2):
                response = self.client.post("/api/coach", json=body)
                self.assertTrue(json.loads(response.text.splitlines()[0])["fallback"])
                self.assertNotIn("Qh5", response.text)
                self.assertNotIn("partial nonsense", response.text)
            self.assertTrue(self.client.post("/api/coach", json=body).json()["busy"])
            self.assertEqual(stream.call_count, 3)
