"""Compare legal continuations from the same position without changing the review."""
import chess
import chess.engine

from .positional import observations
from .visuals import visual
from .strategy import balance
from .tactics import continuation, defenders, describe, engine_move, immediate

MAX_PLIES = 7


def consequence(steps, side, score):
    """One verifiable event, avoiding any inference beyond the displayed line."""
    last = steps[-1]
    if last["effect"].endswith("checkmate"):
        winner = side if len(steps) % 2 else not side
        return f"{chess.COLOR_NAMES[winner].title()} delivers mate with {last['san']}."
    for draw in ("stalemate", "insufficient material"):
        if last["effect"].endswith(draw):
            return f"{last['san']} draws by {draw}."
    if score.get("mate"):
        winner = "White" if score["mate"] > 0 else "Black"
        return f"Stockfish sees mate in {abs(score['mate'])} for {winner}."
    for i, step in enumerate(steps):
        if step["effect"] and step["effect"] != "check":
            who = side if i % 2 == 0 else not side
            return f"{chess.COLOR_NAMES[who].title()} {step['effect']} with {step['san']}."
    if len(steps) > 1:
        who = chess.COLOR_NAMES[not side].title()
        return f"{who} can reply with {steps[1]['san']}."
    return None


def line_details(board, moves, score, standard=True):
    """Calculate material relative to the mover, and replay only legal plies."""
    trial = board.copy(stack=False)
    side = board.turn
    start = balance(board, side)
    steps = []
    idea = None
    for i, m in enumerate(moves[:MAX_PLIES]):
        if not trial.is_legal(m):
            break
        san = trial.san(m)
        taken = None
        if trial.is_capture(m):
            taken = "pawn" if trial.is_en_passant(m) else chess.piece_name(trial.piece_type_at(m.to_square))
        trial.push(m)
        if not i:
            diagram = visual(board, m, trial)
            tactic = next(immediate(board, m, trial), None)
            if tactic:
                idea = tactic[1]
            else:
                ideas = observations(board, m, standard)
                idea = " ".join(ideas) or None
        effect = []
        if taken:
            effect.append(f"captures a {taken}")
        if m.promotion:
            effect.append(f"promotes to a {chess.piece_name(m.promotion)}")
        if trial.is_checkmate():
            effect.append("checkmate")
        elif trial.is_stalemate():
            effect.append("stalemate")
        elif trial.is_insufficient_material():
            effect.append("insufficient material")
        elif trial.is_check():
            effect.append("check")
        steps.append(dict(uci=m.uci(), san=san, material=balance(trial, side)-start,
                          effect=", ".join(effect)))
        if trial.is_game_over():
            break
    return dict(steps=steps, diagram=diagram, cp=score.get("cp"), mate=score.get("mate"),
                consequence=consequence(steps, side, score), idea=idea)


def contrast(board, played, best, steps):
    """Prefer differences in actual defenses over conjecture about engine intent."""
    side = board.turn
    actual, preferred = board.copy(stack=False), board.copy(stack=False)
    actual.push(played)
    preferred.push(best)
    if len(steps) > 1:
        reply = chess.Move.from_uci(steps[1]["uci"])
        played_san, best_san = board.san(played), board.san(best)
        if steps[1]["effect"].endswith("checkmate"):
            if not preferred.is_legal(reply) or not preferred.san(reply).endswith("#"):
                return f"{played_san} allows {actual.san(reply)}. {best_san} prevents that immediate mate."
        if actual.is_capture(reply) and not actual.is_en_passant(reply):
            target = reply.to_square
            piece = actual.piece_at(target)
            if piece and piece.piece_type != chess.PAWN:
                if preferred.piece_at(target) != piece or not preferred.is_legal(reply):
                    return (f"After {played_san}, {actual.san(reply)} captures the {describe(actual, target)}. "
                            f"{best_san} avoids that specific capture.")
    for target in chess.scan_forward(board.occupied_co[side] & ~board.kings):
        if board.piece_at(target) != actual.piece_at(target) or board.piece_at(target) != preferred.piece_at(target):
            continue
        if not actual.is_attacked_by(not side, target):
            continue
        a, b = (defenders(pos, side, target) for pos in (actual, preferred))
        if len(b) > len(a):
            unit = describe(board, target)
            return (f"{board.san(best)} leaves the {unit} with {len(b)} "
                    f"{'defender' if len(b) == 1 else 'defenders'} instead of {len(a)} after {board.san(played)}.")
    for target in chess.scan_forward(chess.BB_CENTER & ~actual.occupied & ~preferred.occupied):
        if not defenders(actual, side, target) and defenders(preferred, side, target):
            return (f"{board.san(best)} covers {chess.square_name(target)} in the center. "
                    f"After {board.san(played)}, no friendly piece covers it.")
    return None


def summarize(board, lines, played, best):
    color = chess.COLOR_NAMES[board.turn].title()
    result = dict(lines=lines, mover=color, contrast=None)
    if played == best:
        result["contrast"] = "The move played matches Stockfish’s first choice."
    else:
        result["contrast"] = contrast(board, played, best, lines[0]["steps"])
    return result


def cached_comparison(board, move, before, after, standard=True):
    """The pre-move score estimates best play. The post-move score evaluates the game move."""
    best = engine_move(board, before)
    if best is None:
        return None
    trial = board.copy(stack=False)
    trial.push(move)
    reply = continuation(trial, after)
    played = line_details(board, [move] + reply[:4], after, standard)
    lines = [played]
    if best != move:
        pv = continuation(board, before) or [best]
        lines.append(line_details(board, pv, before, standard))
    return summarize(board, lines, move, best)


def coach_evidence(comparison):
    if not comparison:
        return None
    def short(line):
        steps = line["steps"]
        return dict(variation=" ".join(s["san"] for s in steps), idea=line["idea"],
                    consequence=line["consequence"],
                    material_change_for_mover=steps[-1]["material"])
    lines = comparison["lines"]
    return dict(played_line=short(lines[0]), alternative=short(lines[1]) if len(lines)>1 else None,
                difference=comparison["contrast"])


def deeper_comparison(path, board, move, standard=True):
    """One bounded, single-thread MultiPV search, plus the played move if absent."""
    from .analysis import advantage

    def usable(info):
        return info.get("pv") and "score" in info and board.is_legal(info["pv"][0])

    with chess.engine.SimpleEngine.popen_uci(path, timeout=10) as engine:
        engine.configure({"Threads": 1, "Hash": 64})
        infos = engine.analyse(board, chess.engine.Limit(depth=17, time=3.0), multipv=3)
        ranked = [info for info in infos if usable(info)]
        if not ranked:
            raise ValueError("No principal variation.")
        by_move = {info["pv"][0]: info for info in ranked}
        if move not in by_move:
            extra = engine.analyse(board, chess.engine.Limit(depth=17, time=1.5), root_moves=[move])
            if not usable(extra) or extra["pv"][0] != move:
                raise ValueError("No played variation.")
            by_move[move] = extra
        lines = []
        for m in [move] + [candidate for candidate in by_move if candidate != move]:
            info = by_move[m]
            score = info["score"].white()
            line = line_details(board, info["pv"], dict(cp=score.score(), mate=score.mate(),
                                                       white=advantage(score)), standard)
            line["rank"] = next((i for i, entry in enumerate(ranked, 1) if entry["pv"][0] == m), None)
            line["depth"] = info.get("depth")
            lines.append(line)
        return summarize(board, lines, move, ranked[0]["pv"][0])
