import unittest

import chess

from .classification import decorate
from .insights import patterns, TIPS
from .tactics import analyze_tactics, continuation, engine_move


def score(board, san=None, line="", mate=None):
    return dict(arrow=board.parse_san(san).uci() if san else None, line=line,
                white=50, mate=mate)


def played(fen, san, response=None, line=""):
    board = chess.Board(fen)
    assert board.is_valid(), fen
    move = board.parse_san(san)
    trial = board.copy()
    trial.push(move)
    result = analyze_tactics(board, move, {}, score(trial, response, line), "Best")
    assert board.fen() == fen
    return {item["kind"]: item["text"] for item in result}


class TacticalTests(unittest.TestCase):
    def test_knight_and_pawn_forks(self):
        fork = played("4k2r/8/8/4N3/8/8/8/6K1 w - - 0 1", "Nf7")
        self.assertNotIn("Knight fork", fork)
        fork = played("3k3r/8/8/4N3/8/8/8/6K1 w - - 0 1", "Nf7+")
        self.assertIn("rook on h8", fork["Knight fork"])
        pawn = played("6k1/8/8/8/3r1b2/8/4P3/6K1 w - - 0 1", "e3")
        self.assertIn("bishop on f4", pawn["Fork"])

    def test_pinned_piece_cannot_fork(self):
        fen = "4r1k1/8/8/3r1b2/8/8/4P3/4K3 w - - 0 1"
        self.assertNotIn("Fork", played(fen, "e4"))

    def test_alignment(self):
        for top, middle, expected in [
            ("4k3", "4n3", "Absolute pin"),
            ("4q2k", "4n3", "Relative pin"),
            ("4r2k", "4q3", "Skewer"),
            ("4r2k", "4r3", "X-ray"),
        ]:
            with self.subTest(expected):
                self.assertIn(expected, played(f"{top}/8/{middle}/8/8/8/8/R5K1 w - - 0 1", "Re1"))
        self.assertNotIn("Absolute pin", played("4k3/4p3/4n3/8/8/8/8/R5K1 w - - 0 1", "Re1"))

    def test_uncovering_lines(self):
        fen = "4k3/8/8/8/8/8/4B3/4R1K1 w - - 0 1"
        self.assertIn("Double check", played(fen, "Bb5+"))
        self.assertIn("Discovered check", played(fen, "Bd3+"))
        self.assertIn("Discovered attack", played(fen.replace("4k3", "4q2k"), "Bd3"))

    def test_back_rank(self):
        fen = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"
        self.assertIn("Back-rank mate", played(fen, "Ra8#"))
        self.assertNotIn("Back-rank mate", played(fen.replace("5ppp", "5pp1"), "Ra8+"))

    def test_replies_are_hypothetical(self):
        board = chess.Board("3k3r/p7/8/4N3/8/8/8/6K1 b - - 0 1")
        move = board.parse_san("a6")
        after = board.copy()
        after.push(move)
        a, b = score(board, "Rh7"), score(after, "Nf7+")
        result = analyze_tactics(board, move, a, b, "Mistake")
        self.assertEqual(result[0]["source"], "Reply")
        self.assertIn("could play Nf7+", result[0]["text"])
        self.assertEqual(analyze_tactics(board, move, a, b, "Good"), [])
        tags = list(patterns(board, move, a, b, None))
        self.assertIn("Allowed a knight fork", tags)
        self.assertTrue(all(k in TIPS for k in tags))

    def test_alternative_and_grades(self):
        fen = "3k3r/8/8/4N3/8/8/8/6K1 w - - 0 1"
        board = chess.Board(fen)
        report = dict(grades=[dict(label="Mistake", accuracy=43, loss=16)],
                      positions=[score(board, "Nf7+"), score(board)])
        pgn = f'[SetUp "1"]\n[FEN "{fen}"]\n\n1. Kf2 *'
        mark = decorate(pgn, report)["grades"][0]
        self.assertEqual(mark["tactics"][0]["source"], "Alternative")
        self.assertEqual(mark["accuracy"], 43)
        self.assertNotIn("tactics", report["grades"][0])
        self.assertIn("Missed a fork", list(patterns(board, board.parse_san("Kf2"), *report["positions"], None)))

    def test_invalid_lines_and_mismatched_arrows(self):
        b = chess.Board()
        for line in ("1. e4 e6 2. Qa8", "1. d4", "1. e4 --"):
            self.assertFalse(continuation(b, score(b, "e4", line)))
        self.assertIsNone(engine_move(b, {"arrow": "a1a8"}))
        self.assertIsNone(engine_move(b, {"arrow": "bad"}))

    def test_second_guard_prevents_removal(self):
        fen = "4k3/3qr3/8/8/8/8/8/3RR1K1 w - - 0 1"
        # The king also guards d7, so its queen is not left undefended.
        self.assertNotIn("Removing the defender", played(fen, "Rxe7+", "Kxe7", "1...Kxe7 2. Rxd7+"))

    def test_removal_and_overload(self):
        fen = "7k/1p6/2r1q3/8/8/8/8/2R1R1K1 w - - 0 1"
        self.assertIn("Removing the defender", played(fen, "Rxc6", "bxc6", "1...bxc6 2. Rxe6"))
        self.assertNotIn("Removing the defender", played(fen, "Rxc6", "bxc6", "1...bxc6"))
        fen = "7k/8/2n1r3/8/4n3/8/8/2R1R2K w - - 0 1"
        self.assertIn("Overloaded defender", played(fen, "Rxc6", "Rxc6", "1...Rxc6 2. Rxe4"))

    def test_decoy_and_deflection(self):
        fen = "7k/8/4r3/8/1N2n3/8/8/2R1R2K w - - 0 1"
        self.assertIn("Deflection", played(fen, "Nc6", "Rxc6", "1...Rxc6 2. Rxe4"))
        self.assertIn("Decoy", played(fen, "Nc6", "Rxc6", "1...Rxc6 2. Rxc6"))

    def test_zwischenzug(self):
        board = chess.Board("4k3/8/8/8/2B1p3/3P4/8/3R2K1 b - - 0 1")
        board.push_san("exd3")
        move = board.parse_san("Bb5+")
        trial = board.copy()
        trial.push(move)
        result = analyze_tactics(board, move, {}, score(trial, "Kf8", "2...Kf8 3. Rxd3"), "Best")
        self.assertIn("Zwischenzug", {t["kind"] for t in result})

    def test_capture_and_escape(self):
        self.assertIn("Unanswered capture", played("7k/8/8/3n4/8/8/8/3R2K1 w - - 0 1", "Rxd5"))
        self.assertNotIn("Unanswered capture", played("7k/8/4p3/3n4/8/8/8/3R2K1 w - - 0 1", "Rxd5"))
        self.assertNotIn("Restricted escape", played("7k/8/8/4r3/8/8/3P4/6K1 w - - 0 1", "d4"))

    def test_mating_side(self):
        b = chess.Board()
        m = b.parse_san("Nf3")
        before = score(b, "Nf3", "1. Nf3", mate=3)
        result = analyze_tactics(b, m, before, {}, "Best")
        self.assertEqual(result[0]["kind"], "Forced mate")
        before["mate"] = -3
        self.assertFalse(analyze_tactics(b, m, before, {}, "Best"))
