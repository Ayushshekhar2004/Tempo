import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import chess
from backend.test_client import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .analysis import Review, VERSION, executable
from .archive import Game
from .main import create_app
from .training import Puzzle, verify


class TrainingTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "training.db"
        client = TestClient(create_app(self.path))
        self.c = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        self.c.put("/api/profile", json={"username": "rook"})
        db = create_engine(f"sqlite:///{self.path}")
        with Session(db) as s, s.begin():
            s.add(Puzzle(owner="rook", position="start", theme="Early errors",
                         detail=dict(fen=chess.STARTING_FEN, game={"ply": 1}, opponent="king",
                                     answer="e2e4", loss=20)))
        db.dispose()
        self.url = "/api/training/1/answer"

    def test_private_and_assisted(self):
        self.assertEqual(self.c.post(self.url, json={"move":"e2e5"}).status_code, 422)
        plan = self.c.get("/api/training").json()
        self.assertEqual(plan["attempts"], 0)
        self.assertNotIn("answer", plan["puzzle"])
        self.assertEqual(len(plan["days"]), 7)
        self.c.post("/api/training/1/hint").raise_for_status()
        self.assertEqual(self.c.get("/api/training").json()["puzzle"]["hint"], "e2")
        result = self.c.post(self.url, json={"move":"e2e4"}).json()
        self.assertEqual(result["result"], "Assisted")
        self.assertEqual(result["due"], str(date.today()+timedelta(days=1)))
        self.assertEqual(self.c.post(self.url, json={"move":"e2e4"}).status_code, 409)
        self.c.put("/api/profile", json={"username":"other"})
        self.assertEqual(self.c.get("/api/training").json()["total"], 0)
        self.assertEqual(self.c.post(self.url, json={"move":"reveal"}).status_code, 404)

    def test_intervals(self):
        day = date.today()
        for move, interval in [("e2e4", 2), ("e2e4", 4), ("d2d4", 1), ("reveal", 1)]:
            with patch("backend.training.date", wraps=date) as clock:
                clock.today.return_value = day
                clock.max = date.max
                result = self.c.post(self.url, json={"move":move}).json()
                day += timedelta(days=interval)
                self.assertEqual(result["due"], str(day))
        self.assertEqual(self.c.get("/api/training").json()["correct"], 2)

    @unittest.skipUnless(executable(), "Stockfish required")
    def test_generation(self):
        db = create_engine(f"sqlite:///{self.path}")
        with Session(db) as s, s.begin():
            data = dict(white=dict(username="king"), black=dict(username="rook"),
                        pgn="1. f3 e5 2. g4 Nc6 *")
            s.add(Game(owner="rook", url="game", result="Loss", ended=1, payload=data))
            report = dict(version=VERSION, grades=[dict(label="Best")]*3+[dict(label="Blunder",loss=50)],
                          positions=[{}]*3+[dict(arrow="d8h4",best="Qh4#",white=0,mate=-1),
                                            dict(arrow=None,white=50,mate=None)])
            s.add(Review(owner="rook", url="game", report=report))
        db.dispose()
        self.c.post("/api/training/generate").raise_for_status()
        result = self.c.get("/api/training").json()
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["pending"], 0)
        self.assertEqual(self.c.post("/api/training/generate").json()["total"], 0)
