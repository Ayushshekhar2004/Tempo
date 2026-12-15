import unittest

import chess

from .classification import book, classify, decorate


class ClassificationTests(unittest.TestCase):
    def test_book_and_grades(self):
        self.assertIn(("e4", "e5", "Nf3"), book())
        self.assertGreater(len(book()), 3800)
        report = dict(positions=[dict(white=51, mate=None), dict(white=51, mate=None)],
                      grades=[dict(label="Best", loss=0, accuracy=100)])
        enriched = decorate("1. e4 *", report)
        self.assertEqual(enriched["grades"][0]["label"], "Book")
        self.assertEqual(report["grades"][0]["label"], "Best")
        self.assertEqual(enriched["grades"][0]["accuracy"], 100)

    def test_miss_both_sides(self):
        board = chess.Board()
        for white in (True, False):
            board.turn = white
            for score in (85, 100):
                before = dict(white=score if white else 100-score, mate=None if score == 85 else 3)
                label, _ = classify(board, next(iter(board.legal_moves)), dict(label="Blunder", loss=35),
                                    before, dict(white=50, mate=None), "Opening", 0)
                self.assertEqual(label, "Miss")

    def test_sacrifice_and_great(self):
        board = chess.Board()
        for move in ("e4", "e5", "Bc4", "Nc6"):
            board.push_san(move)
        move = board.parse_san("Bxf7+")
        after = dict(white=55, mate=None, arrow="e8f7", line="3...Kxf7 4. Nf3")
        def label(grade, loss):
            return classify(board, move, dict(label=grade, loss=loss),
                            dict(white=55, mate=None), after, None, 22)[0]
        self.assertEqual(label("Best", 0), "Brilliant")
        after.update(arrow="e8e7", line="3...Ke7")
        self.assertEqual(label("Best", 0), "Great")
        self.assertEqual(label("Good", 2), "Excellent")
        self.assertEqual(label("Good", 3), "Good")
        self.assertEqual(label("Mistake", 12), "Mistake")
