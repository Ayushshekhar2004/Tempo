"""Decorate stored evaluations without changing the original accuracy or severity."""
import csv
import io
from functools import lru_cache
from pathlib import Path

import chess.pgn

from .comparison import cached_comparison
from .positional import observations
from .tactics import analyze_tactics
from .structure import structure_notes
from .strategy import strategy_notes


@lru_cache(maxsize=1)
def book():
    prefixes = {}
    for path in sorted(Path(__file__).with_name("openings").glob("*.tsv")):
        with path.open(encoding="utf8") as source:
            for row in csv.DictReader(source, delimiter="\t"):
                moves = tuple(m for m in row["pgn"].split() if not m.endswith("."))
                for length in range(1, len(moves)):
                    prefixes.setdefault(moves[:length], "")
                prefixes[moves] = row["eco"] + " · " + row["name"]
    return prefixes


def sacrificed(board, move, after):
    """The moved piece is taken in the principal line without immediate restitution."""
    if not after.get("arrow") or board.piece_type_at(move.from_square) in (1, 6):
        return False
    reply = chess.Move.from_uci(after["arrow"])
    if reply.to_square != move.to_square:
        return False
    def balance(b):
        return sum(value * (len(b.pieces(kind, board.turn)) - len(b.pieces(kind, not board.turn)))
                   for kind, value in enumerate([0, 1, 3, 3, 5, 9], 0) if kind)
    trial = board.copy(stack=False)
    trial.push(move)
    if not trial.is_legal(reply) or not trial.is_capture(reply):
        return False
    pv = chess.pgn.read_game(io.StringIO(
        '[SetUp "1"]\n[FEN "' + trial.fen() + '"]\n\n' + after["line"]))
    moves = list(pv.mainline_moves())
    if len(moves) < 2 or moves[0] != reply:
        return False
    for m in moves[:2]:
        trial.push(m)
    return balance(trial) <= balance(board) - 2


def classify(board, move, mark, before, after, opening, previous):
    base, loss = mark["label"], mark.get("loss", 0)
    def share(pos):
        return pos["white"] if board.turn else 100 - pos["white"]
    if "white" not in before or "white" not in after:
        return base, "Original engine grade."
    if base in ("Blunder", "Mistake", "Inaccuracy"):
        if before["mate"] is not None and share(before) == 100 and after["mate"] is None and share(after) < 80:
            return "Miss", "Stockfish saw a forced mate before this move and no longer sees a clear win."
        if share(before) >= 80 and 40 <= share(after) <= 60:
            return "Miss", "A large advantage fell to a roughly balanced position."
        return base, f"The mover lost {loss:g} points on Tempo’s 100-point advantage scale."
    if base == "Best" and share(after) >= 45 and sacrificed(board, move, after):
        return "Brilliant", "Stockfish prefers this sacrifice. Its line gives up material while keeping a playable position."
    if opening is not None:
        return "Book", ("Opening database · " + opening if opening else "This sequence follows a known opening line.")
    if base == "Best":
        if previous >= 10 and share(after) >= 45 and (board.is_capture(move) or board.gives_check(move)):
            return "Great", "Stockfish’s top check or capture capitalizes on the opponent’s previous error."
        return base, "Stockfish’s first choice in this position."
    if loss <= 2:
        return "Excellent", "Within two advantage points of Stockfish’s preferred move."
    return "Good", "A small evaluation drop of fewer than five advantage points."


def decorate(pgn, report, *, selected_ply=None):
    game = chess.pgn.read_game(io.StringIO(pgn))
    board = game.board()
    standard = board.fen() == chess.STARTING_FEN
    line = []
    marks = []
    previous = 0
    for i, move in enumerate(game.mainline_moves()):
        mark = report["grades"][i]
        line.append(board.san(move))
        opening = book().get(tuple(line)) if standard else None
        label, reason = classify(board, move, mark, report["positions"][i],
                                 report["positions"][i+1], opening, previous)
        arrow = report["positions"][i].get("arrow")
        best = chess.Move.from_uci(arrow) if arrow and arrow != move.uci() else None
        if selected_ply is not None and i + 1 != selected_ply:
            marks.append(mark)
            previous = mark.get("loss", 0)
            board.push(move)
            continue
        marks.append({**mark, "severity": mark["label"], "label": label, "reason": reason,
                      "comparison": cached_comparison(board, move, report["positions"][i],
                                                      report["positions"][i+1], standard),
                      "strategy": strategy_notes(board, move, report["positions"][i], report["positions"][i+1]),
                      "structure": structure_notes(board, move),
                      "ideas": observations(board, move, standard, best),
                      "tactics": analyze_tactics(board, move, report["positions"][i],
                                                 report["positions"][i+1], mark["label"], label)})
        previous = mark.get("loss", 0)
        board.push(move)
    return {**report, "grades": marks}
