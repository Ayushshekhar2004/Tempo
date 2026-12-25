import unittest
import chess

from .visuals import visual


def diagram(fen, san):
    board = chess.Board(fen)
    move = board.parse_san(san)
    trial = board.copy(stack=False)
    trial.push(move)
    return visual(board, move, trial)


class DiagramTests(unittest.TestCase):
    def test_fork(self):
        view = diagram("3k3r/8/8/4N3/8/8/8/6K1 w - - 0 1", "Nf7+")
        self.assertIn("Check", view["caption"])
        self.assertEqual({a["end"] for a in view["arrows"]}, {"d8", "h8"})
        view = diagram("3q3r/8/8/4N3/8/8/8/5K1k w - - 0 1", "Nf7")
        self.assertEqual({a["end"] for a in view["arrows"]}, {"d8", "h8"})

    def test_discovery(self):
        view = diagram("4k3/8/8/8/8/8/4B3/4R1K1 w - - 0 1", "Bb5+")
        self.assertEqual({a["start"] for a in view["arrows"]}, {"e1", "b5"})
        self.assertEqual({a["end"] for a in view["arrows"]}, {"e8"})

    def test_pin_and_control(self):
        view = diagram("4k3/8/4n3/8/8/8/8/R5K1 w - - 0 1", "Re1")
        self.assertIn(dict(square="e8", role="focus"), view["squares"])
        self.assertEqual(view["arrows"], [dict(start="e1", end="e6", role="attack")])
        view = diagram(chess.STARTING_FEN, "Nf3")
        self.assertEqual({a["end"] for a in view["arrows"]}, {"d4", "e5"})

    def test_changed_defenders(self):
        fen = "r1bq1rk1/ppp2pbp/1n1p1np1/3P4/2B5/2N2N1P/PPP2PP1/R1BQ1RK1 w - - 3 10"
        view = diagram(fen, "Be2")
        self.assertIn(dict(square="d5", role="focus"), view["squares"])
        self.assertFalse(view["arrows"])
        view = diagram(fen, "Bb3")
        self.assertEqual(view["arrows"], [dict(start="b3", end="d5", role="support")])

    def test_special_moves(self):
        view = diagram("4k3/8/8/8/8/8/8/4K2R w K - 0 1", "O-O")
        self.assertEqual({s["square"] for s in view["squares"]}, {"f1", "g1"})
        view = diagram("6k1/P7/8/8/8/8/8/6K1 w - - 0 1", "a8=Q+")
        self.assertEqual(view["arrows"][0]["start"], "a8")
