"""Summarize the profile player's decisions in completed Stockfish reviews."""
import io
from collections import defaultdict
from statistics import mean

import chess
import chess.pgn

from .tactics import analyze_tactics
from .structure import structure_notes
from .strategy import strategy_notes, ending

STRUCTURE_PATTERNS = {
    "Doubled pawns": "Doubled pawns after errors",
    "Isolated pawn": "Isolated pawns after errors",
    "Pawn shield": "Pawn cover changed near the king",
    "No flight square": "King lost its last empty escape square",
    "Open king file": "King on a newly exposed file",
}

STRATEGY_PATTERNS = {
    "Simplifying ahead": "Trading while ahead",
    "Simplifying behind": "Trading while behind",
    "Counterplay": "Opponent checks after a capture",
    "Promotion race": "Pawn race decisions",
    "Stalemate": "Stalemate after an error",
    "Win becomes draw": "Lost pawn ending wins",
    "Draw becomes loss": "Lost pawn ending draws",
}

TIPS = {
    "Trading while ahead": "Before exchanging, check the resulting pawn structure and whether the opponent can force a draw.",
    "Trading while behind": "Compare keeping pieces for counterplay with defending the simplified position.",
    "Opponent checks after a capture": "Before taking material, calculate every check your opponent has in reply.",
    "Pawn race decisions": "Count pushes for both sides, then look for checks, captures and king interceptions.",
    "Stalemate after an error": "When the opponent has little material left, check for a legal reply before your move.",
    "Lost pawn ending wins": "Compare moving the king with pushing the pawn. Check who will have the opposition.",
    "Lost pawn ending draws": "Keep the king near the promotion square and check the opposition before stepping aside.",
    "Doubled pawns after errors": "Compare recaptures. Does the open file or extra central control compensate for doubled pawns?",
    "Isolated pawns after errors": "Check which pawn loses support after an exchange and which piece can defend it.",
    "Pawn cover changed near the king": "Before pushing a shield pawn, compare escape squares with possible checks.",
    "King lost its last empty escape square": "Check for back-rank threats and ways to give your king room.",
    "King on a newly exposed file": "Look for enemy rooks and queens that could use the open file.",
    "Opponent gained a passed pawn": "Check whether you can block the passer or stop the exchange that creates it.",
    "Allowed forced mate": "Before moving, list every check your opponent could play. Check escape squares and defenders.",
    "Missed forced mate": "Start with forcing checks. Calculate the strongest defense before choosing a quieter move.",
    "Undefended piece available": "After choosing a move, check which of your pieces will be undefended. Look for captures that win a piece.",
    "Missed a fork": "Check every forcing move for a second target before choosing a single attack.",
    "Allowed a fork": "Look for a square from which one opposing piece could attack two of your pieces.",
    "Allowed a pin": "Check whether your king or queen lines up with another piece on an enemy bishop, rook or queen’s line.",
    "Allowed a skewer": "Before moving, look behind your king and queen for a second exposed target.",
    "Allowed a discovered attack": "Look one piece behind each enemy blocker. What line opens when it moves?",
    "Allowed a knight fork": "Check whether an opposing knight can attack two rooks, queens or kings on its next move.",
    "Missed a capture": "List checks and captures before playing. Calculate the recapture and compare material afterward.",
    "Errors under 30 seconds": "Practice with an increment and reserve time for the last ten moves. Check threats before each quick reply.",
    "Early errors": "Replay the first ten moves and check development, king safety and immediate threats.",
    "Middle-game errors": "At each turning point, name your opponent’s threat and compare two candidate moves.",
    "Endgame errors": "Replay the reduced-material positions. Calculate pawn races and king activity before exchanging.",
}
PHASES = ["Early", "Middle-game", "Endgame"]


def phase(board):
    if ending(board):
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
    seen = set()
    findings = analyze_tactics(board, move, before, after, "Mistake")
    forks = {"Knight fork", "Fork"}
    played_fork = any(t["source"] == "Played" and t["kind"] in forks for t in findings)
    for item in findings:
        source, kind = item["source"], item["kind"]
        title = None
        if source == "Reply":
            title = {
                "Knight fork": "Allowed a knight fork", "Fork": "Allowed a fork",
                "Absolute pin": "Allowed a pin", "Relative pin": "Allowed a pin",
                "Skewer": "Allowed a skewer", "Discovered attack": "Allowed a discovered attack",
                "Discovered check": "Allowed a discovered attack", "Double check": "Allowed a discovered attack",
            }.get(kind)
            if kind == "Unanswered capture":
                trial = board.copy(stack=False)
                trial.push(move)
                victim = chess.Move.from_uci(after["arrow"]).to_square
                if not trial.is_attacked_by(white, victim):
                    title = "Undefended piece available"
        elif source == "Alternative" and kind in forks and not played_fork:
            title = "Missed a fork"
        if title and title not in seen:
            yield title
            seen.add(title)
    for item in strategy_notes(board, move, before, after):
        title = STRATEGY_PATTERNS.get(item["kind"])
        if title and title not in seen:
            yield title
            seen.add(title)
    for item in structure_notes(board, move):
        title = None
        if item["side"] == chess.COLOR_NAMES[white]:
            title = STRUCTURE_PATTERNS.get(item["kind"])
        elif item["kind"] == "Passed pawn":
            title = "Opponent gained a passed pawn"
        if title and title not in seen:
            yield title
            seen.add(title)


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
