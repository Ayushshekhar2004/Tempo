import unittest

import chess

from .classification import decorate
from .insights import TIPS, patterns
from .structure import structure_notes, passed, islands


def notes(fen, san, side=chess.WHITE):
    board = chess.Board(fen)
    assert board.is_valid(), fen
    original = board.fen()
    facts = structure_notes(board, board.parse_san(san))
    assert original == board.fen()
    return {n["kind"]: n["text"] for n in facts if n["side"] == chess.COLOR_NAMES[side]}


class StructureTests(unittest.TestCase):
    def test_doubled_and_isolated(self):
        result = notes("6k1/8/8/8/8/2n5/1PP5/6K1 w - - 0 1", "bxc3")
        self.assertIn("c2, c3", result["Doubled pawns"])
        self.assertIn("Isolated pawn", result)

    def test_undoubling(self):
        result = notes("6k1/8/8/8/3p4/2P5/2P5/6K1 w - - 0 1", "cxd4")
        self.assertIn("Doubled pawns resolved", result)
        self.assertNotIn("Connected passers", result)
        pair = notes("6k1/8/8/8/2P5/8/3P4/6K1 w - - 0 1", "d4")
        self.assertIn("Connected passers", pair)

    def test_passed_direction_and_edges(self):
        self.assertFalse(passed(chess.A4, True, chess.BB_A4, chess.BB_B5))
        self.assertTrue(passed(chess.A4, True, chess.BB_A4, chess.BB_B3 | chess.BB_H5))
        self.assertFalse(passed(chess.H4, False, chess.BB_H4, chess.BB_G3))
        self.assertFalse(passed(chess.D4, True, chess.BB_D4 | chess.BB_D5, 0))

    def test_en_passant(self):
        fen = "6k1/8/8/3pP3/8/8/8/6K1 w - d6 0 12"
        result = notes(fen, "exd6")
        self.assertIn("Passed pawn advance", result)
        self.assertNotIn("Pawn tension", result)

    def test_promotion(self):
        self.assertNotIn("Passed pawn advance", notes("6k1/P7/8/8/8/8/8/6K1 w - - 0 1", "a8=Q+"))

    def test_chain_and_break(self):
        self.assertIn("Pawn chain", notes("6k1/8/8/8/8/8/3PP3/6K1 w - - 0 1", "e3"))
        self.assertIn("Pawn break", notes("6k1/8/4p3/3p4/8/8/2P5/6K1 w - - 0 1", "c4"))

    def test_backward_candidate(self):
        fen = "6k1/8/8/8/4p3/8/2PP4/6K1 w - - 0 1"
        self.assertIn("d3", notes(fen, "c4")["Backward pawn candidate"])
        self.assertNotIn("Backward pawn candidate", notes(fen.replace("2PP4", "2PPP3"), "c4"))

    def test_hanging_and_islands(self):
        self.assertEqual(islands(chess.BB_A2 | chess.BB_A3 | chess.BB_B3 | chess.BB_H2), 2)
        self.assertIn("Hanging pawns", notes("6k1/8/8/8/2P5/8/3P4/6K1 w - - 0 1", "d4"))

    def test_castling_and_rights(self):
        fen = "4k3/8/8/8/8/8/5PPP/R3K2R w KQ - 0 1"
        self.assertIn("f2, g2, h2", notes(fen, "O-O")["Castling shelter"])
        self.assertIn("either side", notes(fen, "Ke2")["Castling rights"])
        self.assertIn("queenside", notes(fen, "Ra2")["Castling rights"])

    def test_flight_and_cover(self):
        fen = "6k1/8/8/8/8/8/5PPP/5RK1 w - - 0 1"
        self.assertIn("Pawn shield", notes(fen, "h3"))
        self.assertIn("h2", notes(fen, "h3")["Escape square"])
        blocked = fen.replace("6k1/8/8/8/8", "6k1/8/8/8/5b2")
        self.assertNotIn("Escape square", notes(blocked, "h3"))
        self.assertNotIn("Pawn shield", notes(fen, "Ra1"))

    def test_black_and_enemy(self):
        fen = "5rk1/5ppp/8/8/8/8/8/6K1 b - - 0 1"
        self.assertIn("h7", notes(fen, "h6", False)["Escape square"])
        self.assertNotIn("Pawn shield", notes(fen, "h6", True))
        self.assertIn("Pawn shield", notes("6k1/6p1/8/8/8/8/6R1/6K1 w - - 0 1", "Rxg7+", False))

    def test_open_file(self):
        fen = "6k1/8/8/8/8/7p/6P1/6K1 w - - 0 1"
        self.assertIn("Open king file", notes(fen, "gxh3"))
        self.assertIn("Semi-open king file", notes(fen.replace("6k1/8", "6k1/6p1"), "gxh3"))

    def test_king_pressure_and_lost_flight(self):
        fen = "6k1/8/8/8/8/8/5PP1/4RK2 w - - 0 1"
        self.assertIn("King pressure", notes(fen, "Re8+", False))
        fen = "6k1/8/8/8/8/7R/5PP1/5RKN w - - 0 1"
        self.assertIn("No flight square", notes(fen, "Rh2"))

    def test_insight_side(self):
        b = chess.Board("6k1/8/8/8/8/2n5/1PP5/6K1 w - - 0 1")
        pos = dict(arrow=None, mate=None, white=50)
        tags = list(patterns(b, b.parse_san("bxc3"), pos, pos, None))
        self.assertIn("Doubled pawns after errors", tags)
        self.assertTrue(all(t in TIPS for t in tags))

    def test_cached_grades(self):
        report = dict(positions=[dict(white=50, mate=None)]*2, grades=[dict(label="Good", loss=3)])
        result = decorate("1. e3 *", report)
        self.assertEqual(result["grades"][0]["structure"][0]["kind"], "Pawn chain")
        self.assertNotIn("structure", report["grades"][0])
