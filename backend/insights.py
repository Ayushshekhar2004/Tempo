"""Summarize the profile player's decisions in completed Stockfish reviews."""
import io
from collections import defaultdict
from statistics import mean

import chess
import chess.pgn

TIPS = {
    "Allowed forced mate": "Before moving, list every check your opponent could play. Check escape squares and defenders.",
    "Missed forced mate": "Start with forcing checks. Calculate the strongest defense before choosing a quieter move.",
    "Undefended piece available": "After choosing a move, check which of your pieces will be undefended. Look for captures that win a piece.",
    "Allowed a knight fork": "Check whether an opposing knight can attack two rooks, queens or kings on its next move.",
    "Missed a capture": "List checks and captures before playing. Calculate the recapture and compare material afterward.",
    "Errors under 30 seconds": "Practice with an increment and reserve time for the last ten moves. Check threats before each quick reply.",
    "Early errors": "Replay the first ten moves and check development, king safety and immediate threats.",
    "Middle-game errors": "At each turning point, name your opponent’s threat and compare two candidate moves.",
    "Endgame errors": "Replay the reduced-material positions. Calculate pawn races and king activity before exchanging.",
}
PHASES = ["Early", "Middle-game", "Endgame"]


def phase(board):
    material = sum(value * len(board.pieces(piece, color))
                   for piece, value in [(2, 3), (3, 3), (4, 5), (5, 9)]
                   for color in chess.COLORS)
    if material <= 20:
        return "Endgame"
    return "Early" if board.fullmove_number <= 10 else "Middle-game"


def patterns(board, move, before, after, seconds):
    white = board.turn
    if before["mate"] is not None and (before["white"] == 100) == white and after["mate"] is None:
        yield "Missed forced mate"
    if after["mate"] is not None and (after["white"] == 100) != white:
        yield "Allowed forced mate"
    if seconds is not None and seconds < 30:
        yield "Errors under 30 seconds"
    if before["arrow"] and board.is_capture(chess.Move.from_uci(before["arrow"])) and not board.is_capture(move):
        yield "Missed a capture"
    if not after["arrow"]:
        return
    reply = chess.Move.from_uci(after["arrow"])
    trial = board.copy(stack=False)
    trial.push(move)
    victim = trial.piece_type_at(reply.to_square)
    if victim in (2, 3, 4, 5) and not trial.is_attacked_by(white, reply.to_square):
        yield "Undefended piece available"
    if trial.piece_type_at(reply.from_square) == chess.KNIGHT:
        trial.push(reply)
        targets = [sq for sq in trial.attacks(reply.to_square)
                   if trial.color_at(sq) == white and trial.piece_type_at(sq) in (4, 5, 6)]
        if len(targets) >= 2:
            yield "Allowed a knight fork"


def summarize(owner, rows):
    events = defaultdict(list)
    segments = {name: dict(name=name, moves=0, errors=0) for name in PHASES}
    accuracies = {"white": [], "black": []}
    blunders = 0
    for game, report in rows:
        data = game.payload
        side = "white" if data["white"]["username"].lower() == owner else "black"
        opponent = data["black" if side == "white" else "white"]
        accuracy = report["accuracy"][side]
        if accuracy is not None:
            accuracies[side].append(accuracy)
        parsed = chess.pgn.read_game(io.StringIO(data["pgn"]))
        board = parsed.board()
        clock = None
        for i, node in enumerate(parsed.mainline()):
            move = node.move
            if board.turn == (side == "white"):
                segment = segments[phase(board)]
                segment["moves"] += 1
                grade = report["grades"][i]
                if grade["label"] in ("Blunder", "Mistake"):
                    segment["errors"] += 1
                    blunders += grade["label"] == "Blunder"
                    before, after = report["positions"][i:i + 2]
                    example = dict(game=dict(url=game.url, side=side, result=game.result,
                                             rules="chess", mode=data.get("time_class", "chess"),
                                             ended=game.ended, ply=i + 1), opponent=opponent["username"],
                                   san=str(board.fullmove_number) + (". " if board.turn else "... ") + board.san(move),
                                   best=before["best"], loss=grade["loss"], label=grade["label"])
                    tags = list(patterns(board, move, before, after, clock))
                    tags.append(segment["name"] + " errors")
                    for tag in tags:
                        events[tag].append(example)
                clock = node.clock()
            board.push(move)

    findings = []
    for title, hits in events.items():
        distinct = len({e["game"]["url"] for e in hits})
        if distinct < 2:
            continue
        examples = {}
        for hit in sorted(hits, key=lambda h: -h["loss"]):
            examples.setdefault(hit["game"]["url"], hit)
        findings.append(dict(title=title, tip=TIPS[title], games=distinct, count=len(hits),
                             examples=list(examples.values())[:3]))
    findings.sort(key=lambda f: (f["title"].split()[0] in PHASES, -f["games"], -f["count"]))
    scores = accuracies["white"] + accuracies["black"]
    return dict(reviewed=len(rows), accuracy=round(mean(scores), 1) if scores else None,
                blunders=blunders, phases=list(segments.values()), findings=findings,
                sides={k: dict(count=len(v), accuracy=round(mean(v), 1) if v else None)
                       for k, v in accuracies.items()})
