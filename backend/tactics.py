"""Tactical observations from legal positions and cached engine variations."""
import chess

VALUE = (0, 1, 3, 3, 5, 9, 100)
SLIDERS = (chess.BISHOP, chess.ROOK, chess.QUEEN)
ERRORS = ("Inaccuracy", "Mistake", "Blunder")
name = chess.square_name


def describe(board, square):
    return f"{chess.piece_name(board.piece_type_at(square))} on {name(square)}"


def attacks(board, square):
    color = board.color_at(square)
    return board.attacks_mask(square) & board.pin_mask(color, square)


def defenders(board, side, square):
    return {s for s in board.attackers(side, square) if attacks(board, s) & chess.BB_SQUARES[square]}


def valuable(board, square):
    return VALUE[board.piece_type_at(square)]


def targets(board, square):
    mask = attacks(board, square) & board.occupied_co[not board.color_at(square)] & ~board.pawns
    return sorted(chess.scan_forward(mask), key=lambda s: valuable(board, s), reverse=True)


def behind(board, source, front):
    """First occupied square beyond front on the ray from source."""
    df = chess.square_file(front) - chess.square_file(source)
    dr = chess.square_rank(front) - chess.square_rank(source)
    f, r = chess.square_file(front), chess.square_rank(front)
    while True:
        f += (df > 0) - (df < 0)
        r += (dr > 0) - (dr < 0)
        if not (0 <= f < 8 and 0 <= r < 8):
            return None
        sq = chess.square(f, r)
        if board.piece_at(sq):
            return sq


def alignment(board, source, front):
    rear = behind(board, source, front)
    if rear is None or board.color_at(rear) != board.color_at(front):
        return
    a, b, c = (describe(board, s) for s in (source, front, rear))
    if board.piece_type_at(rear) == chess.KING:
        yield "Absolute pin", f"The {a} pins the {b} to the {c}. It cannot move off the line."
    elif valuable(board, rear) > valuable(board, front):
        yield "Relative pin", f"The {b} shields the more valuable {c} from the {a}."
    elif valuable(board, front) == valuable(board, rear):
        yield "X-ray", f"The {a} lines up with the {c} through the {b}. The front piece blocks the attack for now."
    elif valuable(board, front) > valuable(board, rear) >= 3:
        yield "Skewer", f"The {a} attacks the {b}. Moving it off the line would expose the {c}."


def back_rank(board):
    king = board.king(board.turn)
    home = 0 if board.turn else 7
    if king is None or chess.square_rank(king) != home:
        return False
    screen = chess.BB_KING_ATTACKS[king] & ~chess.BB_RANKS[home]
    return (screen & board.occupied_co[board.turn] == screen and
            any(chess.square_rank(s) == home and board.piece_type_at(s) in (chess.ROOK, chess.QUEEN)
                for s in board.checkers()))


def safe_exit(board, victim):
    # Only consider direct escapes. Blocking the attack or counterattacking may also work.
    for escape in board.generate_legal_moves(from_mask=chess.BB_SQUARES[victim]):
        trial = board.copy(stack=False)
        trial.push(escape)
        if not trial.is_attacked_by(trial.turn, escape.to_square):
            return True
    return False


def immediate(board, move, after):
    """Yield motifs actually created by this move, strongest evidence first."""
    side, src, dst = board.turn, move.from_square, move.to_square
    unit = describe(after, dst)
    if after.is_checkmate():
        if back_rank(after):
            yield "Back-rank mate", f"The {unit} delivers mate along the back rank. The king’s own pieces block its escape."
        else:
            yield "Checkmate", "The king is in check and no legal reply can save it."
        return
    if after.is_stalemate():
        return
    checkers = list(after.checkers())
    if len(checkers) > 1:
        a, b = (describe(after, s) for s in checkers[:2])
        yield "Double check", f"The {a} and the {b} both give check. Only a king move can answer it."
    elif checkers and dst not in checkers and not board.is_castling(move):
        yield "Discovered check", f"Moving off {name(src)} uncovers check from the {describe(after, checkers[0])}."

    if (board.is_capture(move) and not board.is_en_passant(move) and valuable(board, dst) >= 3
            and not any(after.generate_legal_captures(to_mask=chess.BB_SQUARES[dst]))):
        yield "Unanswered capture", f"The {describe(board, dst)} is captured. There is no legal immediate recapture on {name(dst)}."

    if board.is_castling(move):
        return
    victims = targets(after, dst)
    if len(victims) >= 2 and after.piece_type_at(dst) != chess.KING:
        a, b = (describe(after, s) for s in victims[:2])
        kind = "Knight fork" if after.piece_type_at(dst) == chess.KNIGHT else "Fork"
        yield kind, f"The {unit} attacks both the {a} and the {b}."

    if after.piece_type_at(dst) in SLIDERS:
        for victim in victims:
            yield from alignment(after, dst, victim)

    # A stationary slider must acquire a new target through the vacated square.
    vacated = board.occupied & ~after.occupied
    sliders = (after.bishops | after.rooks | after.queens) & after.occupied_co[side]
    for s in chess.scan_forward(sliders & ~chess.BB_SQUARES[dst]):
        if board.piece_at(s) != after.piece_at(s):
            continue
        for v in targets(after, s):
            if not chess.between(s, v) & vacated or board.piece_at(v) != after.piece_at(v):
                continue
            if after.piece_type_at(v) != chess.KING:
                yield "Discovered attack", f"The move opens a line from the {describe(after, s)} to the {describe(after, v)}."
            yield from alignment(after, s, v)

    for v in victims:
        if after.piece_type_at(v) == chess.KING or board.is_attacked_by(side, v):
            continue
        if not defenders(after, not side, v):
            yield "Undefended target", f"The {unit} attacks the undefended {describe(after, v)}."
        if (valuable(after, v) >= 5 and not checkers and valuable(after, v) > valuable(after, dst)
                and not safe_exit(after, v)):
            yield "Restricted escape", f"The attacked {describe(after, v)} has no direct move to an unattacked square. Check for blocks or counterplay."


def engine_move(board, position):
    arrow = position.get("arrow")
    if arrow:
        try:
            move = chess.Move.from_uci(arrow)
        except ValueError:
            return None
        if board.is_legal(move):
            return move
    return None


def continuation(board, position):
    """Replay up to five saved SAN plies, rejecting partial or inconsistent lines."""
    trial = board.copy(stack=False)
    moves = []
    try:
        for token in position.get("line", "").split()[:10]:
            san = token.rsplit(".", 1)[-1]
            if san:
                move = trial.parse_san(san)
                if not move:
                    return []
                trial.push(move)
                moves.append(move)
                if len(moves) == 5:
                    break
    except ValueError:
        return []
    return moves if moves and moves[0] == engine_move(board, position) else []


def sequence(board, moves):
    """Only describe combinations that appear in the saved continuation."""
    if len(moves) < 3:
        return
    first, reply, third = moves[:3]
    trial = board.copy(stack=False)
    trial.push(first)
    trial.push(reply)
    target = third.to_square
    if not trial.is_capture(third) or trial.is_en_passant(third):
        return
    line = board.variation_san(moves[:3])
    victim = describe(trial, target)
    if (board.piece_at(target) == trial.piece_at(target) and valuable(trial, target) >= 3
            and not defenders(trial, not trial.turn, target)):
        guards = defenders(board, not board.turn, target)
        if guards == {first.to_square} and board.is_capture(first):
            yield "Removing the defender", f"In {line}, capturing the {describe(board, first.to_square)} removes the only defender of the {victim}."
        elif guards == {reply.from_square} and reply.to_square == first.to_square:
            guard = describe(board, reply.from_square)
            if (board.is_capture(first) and first.to_square in targets(board, first.from_square)
                    and guards == defenders(board, not board.turn, first.to_square)):
                yield "Overloaded defender", f"In {line}, the {guard} has two pieces to guard. Recapturing leaves the {victim} undefended."
            else:
                yield "Deflection", f"In {line}, the {guard} moves away to capture, leaving the {victim} undefended."
    if (not reply.promotion and reply.to_square == first.to_square == target and trial.piece_type_at(target) != chess.PAWN
            and valuable(trial, target) > valuable(board, first.from_square)
            and not board.is_capture(first)):
        unit = chess.piece_name(trial.piece_type_at(target))
        yield "Decoy", f"In {line}, the {unit} is drawn from {name(reply.from_square)} to {name(target)} and then captured."


def intermezzo(board, move, after, position):
    if not board.move_stack or not after.is_check():
        return
    prev = board.peek()
    if prev.to_square == move.to_square or prev.to_square == move.from_square:
        return
    earlier = board.copy(stack=1)
    earlier.pop()
    if not earlier.is_capture(prev) or not any(board.generate_legal_captures(to_mask=chess.BB_SQUARES[prev.to_square])):
        return
    moves = continuation(after, position)
    if len(moves) >= 2 and moves[0].from_square != prev.to_square and moves[1].to_square == prev.to_square:
        yield "Zwischenzug", (f"Instead of recapturing on {name(prev.to_square)} immediately, "
                               f"the move gives check first. Stockfish shows {after.variation_san(moves[:2])}.")


def analyze_tactics(board, move, before, after_score, severity, label=None):
    """Separate actual play from hypothetical alternatives and replies."""
    after = board.copy(stack=False)
    after.push(move)
    findings = []

    def add(source, motifs, prefix=""):
        for kind, text in motifs:
            if not any(item["kind"] == kind and item["source"] == source for item in findings):
                findings.append(dict(kind=kind, source=source, text=prefix + text))

    if severity in ERRORS:
        for source, start, score in (("Reply", after, after_score), ("Alternative", board, before)):
            candidate = engine_move(start, score)
            if not candidate or (source == "Alternative" and candidate == move):
                continue
            trial = start.copy(stack=False)
            trial.push(candidate)
            prefix = f"{'The opponent could play' if source == 'Reply' else 'Stockfish suggests'} {start.san(candidate)}. "
            add(source, sequence(start, continuation(start, score)), prefix)
            add(source, immediate(start, candidate, trial), prefix)
            if score.get("mate") and (score["mate"] > 0) == start.turn and not trial.is_checkmate():
                add(source, [("Forced mate", f"Stockfish sees mate in {abs(score['mate'])} for {chess.COLOR_NAMES[start.turn].title()}.")], prefix)

    if label == "Brilliant":
        unit = describe(after, move.to_square)
        add("Played", [("Sacrifice", f"Stockfish’s line gives up the {unit} for a playable position. The line is {after_score['line']}.")])
    if (severity == "Best" and before.get("mate") and (before["mate"] > 0) == board.turn
            and not after.is_checkmate()):
        add("Played", [("Forced mate", f"Stockfish sees mate in {abs(before['mate'])} starting with {board.san(move)}. Its line begins {before['line']}.")])
    add("Played", intermezzo(board, move, after, after_score))
    if (board.is_capture(move) or after.is_check() or severity == "Best") and after_score.get("arrow"):
        add("Played", sequence(board, [move] + continuation(after, after_score)))
    add("Played", immediate(board, move, after))

    # Show a concrete punishment or missed win before incidental attacks.
    order = ("Back-rank mate", "Checkmate", "Forced mate", "Double check", "Zwischenzug",
             "Overloaded defender", "Removing the defender", "Deflection", "Decoy", "Sacrifice",
             "Discovered check", "Knight fork", "Fork", "Unanswered capture", "Absolute pin",
             "Skewer", "Discovered attack", "Restricted escape", "Relative pin", "X-ray", "Undefended target")
    def priority(item):
        rank = order.index(item["kind"])
        if severity in ERRORS and item["source"] == "Played":
            rank += 4
        return rank

    findings.sort(key=priority)
    return findings
