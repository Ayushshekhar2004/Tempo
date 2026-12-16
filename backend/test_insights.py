import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from backend.test_client import TestClient

from backend.analysis import analyse, executable
from backend.main import create_app


class RangeTest(unittest.TestCase):
    def test_range_survives_restart_per_profile(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "test.db"
            path = "/api/insights/range"
            with TestClient(create_app(db)) as c:
                c.put("/api/profile", json={"username": "Rook"})
                self.assertEqual(c.get(path).json(), 10)
                for limit in (25, 50, 10, 0):
                    c.post(path, params={"limit": limit}).raise_for_status()
                    self.assertEqual(c.get(path).json(), limit)
                self.assertEqual(c.post(path + "?limit=99").status_code, 422)
            with TestClient(create_app(db)) as c:
                self.assertEqual(c.get(path).json(), 0)
                c.put("/api/profile", json={"username": "bishop"})
                self.assertEqual(c.get(path).json(), 10)
                c.put("/api/profile", json={"username": "rook"})
                self.assertEqual(c.get(path).json(), 0)


@unittest.skipUnless(executable(), "Stockfish required")
class BatchTest(unittest.TestCase):
    def test_batch_stop_resume_and_insights(self):
        games = [dict(url=f"https://www.chess.com/game/live/{i}", rules="chess", end_time=i,
                      white=dict(username="rook", result="checkmated"),
                      black=dict(username="bishop", result="win"),
                      pgn="1. f3 e5 2. g4 Qh4# 0-1") for i in range(12)]
        with TemporaryDirectory() as root, TestClient(create_app(Path(root)/"test.db")) as c:
            c.put("/api/profile", json={"username": "rook"})
            with patch("backend.archive.fetch", side_effect=[
                    ["https://api.chess.com/pub/player/rook/games/2024/01"], games]):
                c.post("/api/sync").raise_for_status()
            c.put("/api/profile", json={"username": "bishop"})
            self.assertEqual(c.get("/api/insights").json()["total"], 0)
            c.put("/api/profile", json={"username": "rook"})
            report = analyse(executable(), games[0]["pgn"], lambda *_: None)
            started, release = Event(), Event()

            def hold(*args):
                started.set()
                release.wait(5)
                return report

            with patch("backend.analysis.analyse", side_effect=hold), ThreadPoolExecutor() as pool:
                pending = pool.submit(c.post, "/api/batch")
                self.assertTrue(started.wait(5))
                self.assertEqual(c.post("/api/batch").status_code, 409)
                self.assertTrue(c.post("/api/batch/stop").json()["stopping"])
                release.set()
                pending.result().raise_for_status()
            self.assertEqual(c.get("/api/batch").json()["done"], 1)
            self.assertFalse(c.get("/api/insights").json()["findings"])
            with patch("backend.analysis.analyse", return_value=report) as run:
                self.assertEqual(c.post("/api/batch").json()["total"], 9)
                self.assertEqual(c.post("/api/batch").json()["total"], 0)
                self.assertEqual(run.call_count, 9)
            data = c.get("/api/insights").json()
            self.assertEqual(data["reviewed"], 10)
            self.assertEqual(data["sides"]["black"]["count"], 0)
            self.assertEqual(data["phases"][0]["moves"], 20)
            mate = next(f for f in data["findings"] if f["title"] == "Allowed forced mate")
            self.assertEqual(mate["games"], 10)
            self.assertEqual(mate["examples"][0]["game"]["ply"], 3)
            self.assertEqual(c.get("/api/insights?limit=0").json()["total"], 12)
            c.put("/api/profile", json={"username": "bishop"})
            self.assertEqual(c.get("/api/insights").json()["reviewed"], 0)
