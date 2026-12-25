import unittest

import chess

from .classification import decorate
from .insights import patterns, TIPS
from .pawn_ending import outcome
from .strategy import strategy_notes, wrong_bishop


def notes(fen, san, reply=None, line=""):
    board = chess.Board(fen)
    assert board.is_valid(), fen
    move = board.parse_san(san)
    trial = board.copy()
    trial.push(move)
    score = dict(line=line, arrow=trial.parse_san(reply).uci() if reply else None)
    result = strategy_notes(board, move, {}, score)
    assert board.fen() == fen
    return {item["kind"]: item["text"] for item in result}


class Endings(unittest.TestCase):
    def test_opposition_and_tempo(self):
        fen = "8/4k3/8/5K2/4P3/8/8/8 w - - 0 1"
        report = notes(fen, "Ke5")
        self.assertIn("Zugzwang", report)
        self.assertIn("Opposition", report)
        self.assertIn("Win becomes draw", notes(fen, "e5"))

    def test_wrong_turn_is_not_zugzwang(self):
        fen = "4k3/8/3K4/4P3/8/8/8/8 w - - 0 1"
        report = notes(fen, "e6")
        self.assertIn("Ke6", report["Win becomes draw"])
        self.assertNotIn("Zugzwang", report)
        self.assertIn("Opposition", notes(fen, "Ke6"))

    def test_defensive_draw(self):
        fen = "4k3/8/3KP3/8/8/8/8/8 b - - 0 1"
        self.assertIn("Kd8", notes(fen, "Kf8")["Draw becomes loss"])
        self.assertIn("Zugzwang", notes(fen, "Kd8"))

    def test_color_and_file_symmetry(self):
        board = chess.Board("8/4k3/8/5K2/4P3/8/8/8 w - - 0 1")
        self.assertIs(outcome(board), chess.WHITE)
        self.assertIs(outcome(board.mirror()), chess.BLACK)
        self.assertIs(outcome(board.transform(chess.flip_horizontal)), chess.WHITE)
        self.assertIsNone(outcome(chess.Board("k7/P7/1K6/8/8/8/8/8 w - - 0 1")))

    def test_draws(self):
        self.assertIn("Stalemate", notes("k7/8/1K6/2Q5/8/8/8/8 w - - 0 1", "Qc7"))
        self.assertIn("Insufficient material", notes("7k/8/8/8/8/8/4b3/4K3 w - - 0 1", "Kxe2"))
        self.assertFalse(notes("k7/8/1K6/2Q5/8/8/8/8 w - - 0 1", "Qc8#"))

    def test_bishop_and_rook_pawn(self):
        fen = "1k6/8/P7/8/8/8/8/2B4K b - - 0 1"
        result = notes(fen, "Ka8")
        self.assertIn("theoretical draw", result["Wrong-colored bishop"])
        self.assertIsNone(wrong_bishop(chess.Board(fen.replace("2B4K","3B3K"))))
        self.assertIsNone(wrong_bishop(chess.Board(fen.replace("P7","1P6"))))

    def test_race(self):
        fen = "4k3/8/8/P7/7p/8/8/4K3 w - - 0 1"
        self.assertIn("2 pushes", notes(fen, "a6")["Promotion race"])
        self.assertNotIn("Promotion race", notes(fen.replace("4k3","k7"), "a6"))

    def test_passers(self):
        self.assertIn("supports", notes("6k1/8/8/P7/8/8/8/2R3K1 w - - 0 1", "Ra1")["Rook behind a passer"])
        self.assertIn("pressures", notes("6k1/8/8/P7/8/8/8/2r2BK1 b - - 0 1", "Ra1")["Rook behind a passer"])
        self.assertIn("Blockade", notes("6k1/8/2r5/P7/8/8/8/6K1 b - - 0 1", "Ra6"))

    def test_promotion_defense(self):
        fen = "6k1/8/8/8/8/8/p1R5/6K1 w - - 0 1"
        self.assertIn("Guarding promotion", notes(fen, "Rc1"))
        self.assertIn("Blocking promotion", notes(fen.replace("p1R5/6K1","p7/2R3K1"), "Ra1"))

    def test_triangulation(self):
        board = chess.Board("7k/8/8/8/8/1P6/8/K7 w - - 0 1")
        for m in ["Ka2", "Kh7", "Kb2", "Kh8"]:
            board.push_san(m)
        kinds = [x["kind"] for x in strategy_notes(board, board.parse_san("Ka1"), {}, {})]
        self.assertIn("Triangulation", kinds)


class Strategy(unittest.TestCase):
    def test_exchange_requires_engine_recapture(self):
        fen = "4k3/3r4/8/8/8/8/P7/3R2K1 w - - 0 1"
        self.assertIn("Simplifying ahead", notes(fen, "Rxd7", "Kxd7"))
        self.assertNotIn("Simplifying ahead", notes(fen, "Rxd7", "Kf8"))
        self.assertIn("Simplifying behind", notes(fen.replace("P7","p7"), "Rxd7", "Kxd7"))

    def test_two_weaknesses(self):
        fen = "4k3/p6p/8/8/8/8/5K2/R1R5 w - - 0 15"
        self.assertIn("Two weaknesses", notes(fen, "Rh1"))
        self.assertNotIn("Two weaknesses", notes(fen.replace("4k3", "k7"), "Rh1"))

    def test_exchange_with_drawn_result(self):
        fen = "4k3/3r4/8/8/8/8/8/3R2K1 w - - 0 1"
        self.assertIn("draw", notes(fen, "Rxd7", "Kxd7")["Equal trade"])

    def test_countercheck(self):
        fen = "4k3/8/8/8/8/8/4r3/3QK3 w - - 0 12"
        self.assertIn("Countercheck", notes(fen, "Qxe2+"))

    def test_missed_draw_in_insights(self):
        fen = "4k3/8/3KP3/8/8/8/8/8 b - - 0 1"
        board = chess.Board(fen)
        score = dict(mate=None, arrow=None, white=50)
        tags = list(patterns(board, board.parse_san("Kf8"), score, score, None))
        self.assertIn("Lost pawn ending draws", tags)
        self.assertTrue(all(t in TIPS for t in tags))

    def test_cached_game(self):
        pgn = '[SetUp "1"]\n[FEN "4k3/8/3K4/4P3/8/8/8/8 w - - 0 1"]\n\n1. e6 *'
        report = dict(grades=[dict(label="Mistake", loss=12)], positions=[dict(white=50, mate=None)]*2)
        grade = decorate(pgn, report)["grades"][0]
        self.assertEqual(grade["strategy"][0]["kind"], "Win becomes draw")
        self.assertNotIn("strategy", report["grades"][0])
