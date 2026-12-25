import unittest

import chess

from .classification import decorate
from .positional import observations


def line(moves):
    board = chess.Board()
    *history, san = moves.split()
    for step in history:
        board.push_san(step)
    return " ".join(observations(board, board.parse_san(san)))


def position(fen, san):
    board = chess.Board(fen)
    return " ".join(observations(board, board.parse_san(san), standard=False))


class PositionalTests(unittest.TestCase):
    def test_development_and_path(self):
        self.assertIn("occupies e4", line("e4"))
        self.assertIn("controls d4 and e5", line("Nf3"))
        self.assertIn("develops from g8", line("e4 Nf6"))
        self.assertIn("kingside castling", line("e4 e5 Nf3 Nc6 Be2"))
        self.assertNotIn("castling", line("e4 e5 Be2"))
        self.assertIn("rook to f8", line("e4 e5 Nf3 Nc6 Bc4 Bc5 d3 Nf6 Nc3 O-O"))

    def test_clear_but_attacked(self):
        # f1 is attacked by a rook. Clearing it does not make castling legal.
        text = position("k4r2/8/8/8/8/8/8/4KB1R w K - 0 1", "Be2")
        self.assertIn("clears the path", text)
        self.assertNotIn("can castle", text)
        self.assertNotIn("develops", text)

    def test_tempo(self):
        self.assertIn("comes out early", line("e4 e5 Qh5"))
        self.assertIn("moves again", line("Nf3 Nf6 Ng1 Ng8 Nf3"))
        self.assertNotIn("moves again", line("e4 e5 Nf3 Nc6 Bb5 a6 Ba4"))

    def test_retreat_and_engine_alternative(self):
        board = chess.Board("r1bq1rk1/ppp2pbp/1n1p1np1/3P4/2B5/2N2N1P/PPP2PP1/R1BQ1RK1 w - - 3 10")
        move, best = board.parse_san("Be2"), board.parse_san("Bb3")
        before = board.fen()
        text = " ".join(observations(board, move, best=best))
        self.assertIn("knight on b6", text)
        self.assertIn("Bb3", text)
        self.assertIn("pawn on d5", text)
        self.assertNotIn("develops", text)
        self.assertIn("no longer defends", " ".join(observations(board, move)))
        self.assertIn("still defends", " ".join(observations(board, best)))
        self.assertEqual(board.fen(), before)

    def test_files_and_rooks(self):
        self.assertIn("open d-file", position("6k1/8/8/8/8/8/8/R5K1 w - - 0 18", "Rd1"))
        self.assertIn("semi-open d-file", position("6k1/3p4/8/8/8/8/8/R5K1 w - - 0 18", "Rd1"))
        self.assertIn("connected", position("6k1/8/8/8/8/8/6K1/R2B3R w - - 0 18", "Be2"))

    def test_outpost_and_challenger(self):
        self.assertIn("outpost", position("6k1/8/8/8/2P5/2N5/8/6K1 w - - 0 18", "Nd5"))
        self.assertNotIn("outpost", position("6k1/4p3/8/8/2P5/2N5/8/6K1 w - - 0 18", "Nd5"))

    def test_bishops(self):
        self.assertIn("long diagonal", position("6k1/8/8/8/8/8/8/5BK1 w - - 0 18", "Bg2"))
        self.assertIn("bishop pair", position("2b2bk1/8/8/8/8/8/8/2R3K1 w - - 0 18", "Rxc8"))
        self.assertIn("open route", line("g3"))

    def test_knight_entry_and_bishop_blocker(self):
        self.assertIn("square d3 unguarded", position("6k1/8/8/4n3/8/8/4P3/6K1 w - - 0 20", "e4"))
        self.assertNotIn("unguarded", position("6k1/8/8/4n3/8/8/2P1P1P1/6K1 w - - 0 20", "e4"))
        self.assertIn("cuts off", position("6k1/8/8/8/8/8/3P4/1B4K1 w - - 0 20", "d3"))

    def test_special_moves(self):
        self.assertIn("en passant", line("e4 a6 e5 d5 exd6"))
        self.assertIn("Checkmate", line("f3 e5 g4 Qh4#"))
        self.assertIn("promotes", position("6k1/P7/8/8/8/8/8/6K1 w - - 0 48", "a8=Q+"))

    def test_cached_grade(self):
        report = dict(positions=[dict(white=50, mate=None)]*2, grades=[dict(label="Good", loss=3)])
        result = decorate("1. Nf3 *", report)
        self.assertIn("develops", result["grades"][0]["ideas"][0])
        self.assertNotIn("ideas", report["grades"][0])
