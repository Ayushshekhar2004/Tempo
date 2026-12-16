import unittest
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.test_client import TestClient
from backend.main import create_app


class ProfileTest(unittest.TestCase):
    def test_profile(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "data" / "test.sqlite3"
            url = "/api/profile"
            with TestClient(create_app(db)) as client:
                self.assertIsNone(client.get(url).json())
                self.assertEqual(client.put(url, json={"username": " pawn_1 "}).json(),
                                 {"username": "pawn_1"})
                self.assertEqual(client.put(url, json={"username": "rook"}).status_code, 200)
                for invalid in [" ", "../", "a" * 65]:
                    self.assertEqual(client.put(url, json={"username": invalid}).status_code, 422)
            with TestClient(create_app(db)) as client:
                self.assertEqual(client.get(url).json(), {"username": "rook"})


class ArchiveTest(unittest.TestCase):
    def test_partial_sync_and_resume(self):
        from unittest.mock import patch
        import httpx

        def reply(data, status=200):
            return httpx.Response(status, json=data, request=httpx.Request("GET", "https://api.chess.com"))

        index = reply({"archives": ["https://api.chess.com/pub/player/rook/games/2024/01",
                                    "https://api.chess.com/pub/player/rook/games/2024/02"]})
        def game(i):
            return {"url": f"https://www.chess.com/game/live/{i}", "end_time": i,
                    "white": {"username": "bishop", "result": "win"},
                    "black": {"username": "Rook", "result": "resigned"}, "pgn": "1.e4 1-0"}

        recent = reply({"games": [game(i) for i in range(1, 21)]})
        older = reply({"games": [game(0)]})
        with TemporaryDirectory() as root, TestClient(create_app(Path(root) / "test.db")) as client:
            self.assertEqual(client.post("/api/sync").status_code, 409)
            client.put("/api/profile", json={"username": "rook"})
            with patch("httpx.Client.stream", side_effect=[
                    nullcontext(r) for r in
                    [index, recent, reply({}, 429), index, recent, older, index, recent]]):
                self.assertEqual(client.post("/api/sync").status_code, 429)
                self.assertEqual(client.post("/api/sync").json()["added"], 1)
                self.assertEqual(client.post("/api/sync").json()["added"], 0)
            data = client.get("/api/games?page=2").json()
            self.assertEqual(data["counts"], {"Loss": 21})
            self.assertEqual(data["games"][0]["ended"], 0)
            params = {"url": data["games"][0]["url"]}
            self.assertEqual(client.get("/api/replay", params=params).json()["pgn"], "1.e4 1-0")
            client.put("/api/profile", json={"username": "other"})
            self.assertEqual(client.get("/api/replay", params=params).status_code, 404)
            self.assertEqual(client.get("/api/games").json()["total"], 0)
