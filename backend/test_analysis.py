import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import chess
from backend.test_client import TestClient

from backend.analysis import advantage, executable, grade, position
from backend.main import create_app


class ReviewTests(unittest.TestCase):
    def test_grades(self):
        move = chess.Move.from_uci("e2e4")
        start = {"white": 50, "arrow": "d2d4"}
        for white in (True, False):
            for loss, expected in [(0, "Good"), (5, "Inaccuracy"), (10, "Mistake"), (20, "Blunder")]:
                end = {"white": 50 - loss if white else 50 + loss}
                self.assertEqual(grade(start, end, move, white)["label"], expected)
        start["arrow"] = "e2e4"
        self.assertEqual(grade(start, {"white": 10}, move, True)["accuracy"], 100)

    def test_terminal(self):
        board = chess.Board()
        for san in ["f3", "e5", "g4", "Qh4#"]:
            board.push_san(san)
        self.assertEqual(position(None, board)["white"], 0)
        self.assertEqual(position(None, board.mirror())["white"], 100)
        self.assertEqual(advantage(chess.engine.Cp(0)), 50)

    @unittest.skipUnless(executable(), "Local Stockfish required")
    def test_live_review(self):
        url = "https://www.chess.com/game/live/1"
        params = {"url": url}
        game = {"url": url, "rules": "chess", "end_time": 1,
                "white": {"username": "rook", "result": "checkmated"},
                "black": {"username": "bishop", "result": "win"},
                "pgn": "1. f3 e5 2. g4 Qh4# 0-1"}
        with TemporaryDirectory() as root:
            path = Path(root) / "test.db"
            with TestClient(create_app(path)) as c:
                c.put("/api/profile", json={"username": "rook"})
                with patch("backend.archive.fetch", side_effect=[
                        ["https://api.chess.com/pub/player/rook/games/2024/01"], [game]]):
                    c.post("/api/sync").raise_for_status()
                c.post("/api/review", params=params).raise_for_status()
                report = c.get("/api/review", params=params).json()["report"]
                self.assertEqual(report["positions"][3]["best"], "Qh4#")
                self.assertEqual(report["grades"][2]["label"], "Blunder")
                self.assertEqual(report["positions"][-1]["white"], 0)
                self.assertEqual(len(report["positions"]), 5)
            with TestClient(create_app(path)) as c, patch("backend.analysis.analyse") as run:
                self.assertEqual(c.post("/api/review", params=params).json()["report"], report)
                run.assert_not_called()
                c.put("/api/profile", json={"username": "other"})
                self.assertEqual(c.get("/api/review", params=params).status_code, 404)
