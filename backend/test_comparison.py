import unittest
from unittest.mock import patch
import chess
import chess.engine

from .comparison import cached_comparison, coach_evidence, deeper_comparison, line_details
from .classification import decorate


def position(arrow, line, cp=0):
    return dict(arrow=arrow, line=line, cp=cp, mate=None, white=50)


class ComparisonTests(unittest.TestCase):
    def test_defender_difference(self):
        board = chess.Board("r1bq1rk1/ppp2pbp/1n1p1np1/3P4/2B5/2N2N1P/PPP2PP1/R1BQ1RK1 w - - 3 10")
        before = position("c4b3", "10. Bb3 a5 11. a4 c6 12. Be3", 17)
        after = position("f8e8", "10...Re8 11. Bg5 h6 12. Be3 Bf5", -15)
        result = cached_comparison(board, board.parse_san("Be2"), before, after)
        self.assertIn("d5 with 3 defenders instead of 2", result["contrast"])
        self.assertEqual([x["cp"] for x in result["lines"]], [-15,17])
        self.assertEqual([len(x["steps"]) for x in result["lines"]], [5,5])
        self.assertEqual(coach_evidence(result)["played_line"]["variation"], "Be2 Re8 Bg5 h6 Be3")
        self.assertFalse(board.move_stack)

    def test_same_move_and_corrupt_line(self):
        b = chess.Board()
        pos = position("e2e4", "1. e4")
        bad = position("c7c5", "1...e5 2. Qz9")
        result = cached_comparison(b, b.parse_san("e4"), pos, bad)
        self.assertEqual(len(result["lines"]), 1)
        self.assertEqual(len(result["lines"][0]["steps"]), 1)
        self.assertIsNone(coach_evidence(result)["alternative"])
        self.assertIsNone(cached_comparison(b,b.parse_san("e4"),{},{}))

    def test_black_capture_and_recapture(self):
        b = chess.Board()
        for san in ("e4", "d5", "exd5"):
            b.push_san(san)
        line = line_details(b,[b.parse_san("Qxd5")],{})
        self.assertEqual(line["steps"][0]["material"],1)
        self.assertIn("Black captures a pawn",line["consequence"])
        b.pop()
        line = line_details(b,[b.parse_san("exd5"), chess.Move.from_uci("d8d5")],{})
        self.assertEqual([s["material"] for s in line["steps"]],[1,0])

    def test_special_moves(self):
        b = chess.Board("6k1/8/8/3pP3/8/8/8/6K1 w - d6 0 12")
        self.assertEqual(line_details(b,[b.parse_san("exd6")],{})["steps"][0]["material"],1)
        b = chess.Board("6k1/P7/8/8/8/8/8/6K1 w - - 0 1")
        step = line_details(b,[b.parse_san("a8=N")],{})["steps"][0]
        self.assertEqual(step["uci"],"a7a8n")
        self.assertEqual(step["material"],2)

    def test_outside_top_three(self):
        b = chess.Board()
        def info(san):
            return dict(pv=[b.parse_san(san)], depth=13,
                        score=chess.engine.PovScore(chess.engine.Cp(22),chess.WHITE))
        with patch("chess.engine.SimpleEngine.popen_uci") as launch:
            engine = launch.return_value.__enter__.return_value
            engine.analyse.side_effect = [[info(x) for x in ["e4","d4","Nf3"]], info("a3")]
            result = deeper_comparison("test", b, b.parse_san("a3"))
            self.assertEqual([l["rank"] for l in result["lines"]], [None,1,2,3])
            self.assertEqual(engine.analyse.call_args.kwargs["root_moves"],[b.parse_san("a3")])

    def test_selected_ply_matches_full_review(self):
        report = dict(positions=[position("e2e4","1. e4"),position("c7c5","1...c5"),position("g1f3","2. Nf3")],
                      grades=[dict(label="Best",loss=0),dict(label="Good",loss=3)])
        pgn = "1. e4 e5 *"
        full = decorate(pgn, report)
        self.assertEqual(decorate(pgn, report, selected_ply=2)["grades"][1], full["grades"][1])
        self.assertNotIn("comparison",report["grades"][1])
