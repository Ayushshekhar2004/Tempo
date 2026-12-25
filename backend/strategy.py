"""Strategic observations from a move, board history and cached principal variations."""
import chess

from . import pawn_ending
from .structure import name, note, passed
from .tactics import continuation, engine_move, VALUE, attacks, defenders

CENTER = tuple(chess.scan_forward(chess.BB_CENTER))


def balance(board, side):
    return sum(VALUE[k] * (len(board.pieces(k, side)) - len(board.pieces(k, not side)))
               for k in range(1, 6))


def ending(board):
    return sum(VALUE[k] * board.pieces_mask(k, c).bit_count()
               for k in range(2, 6) for c in chess.COLORS) <= 20


def lone_pawn(board):
    return board.occupied.bit_count() == 3 and board.pawns.bit_count() == 1


def preserving_move(board, expected):
    """Suggest only a move whose resulting position is also solved."""
    for candidate in board.legal_moves:
        trial = board.copy(stack=False)
        trial.push(candidate)
        if trial.is_insufficient_material() or trial.is_stalemate():
            result = None
        elif lone_pawn(trial):
            result = pawn_ending.outcome(trial)
        elif candidate.promotion in (chess.QUEEN, chess.ROOK) and not any(trial.generate_legal_captures()):
            result = board.turn
        else:
            continue
        if result == expected:
            return board.san(candidate)


def simple_ending(board, move, after):
    side = board.turn
    if after.is_stalemate():
        yield note("Stalemate", side, "The opponent has no legal move and is not in check. The game is drawn.")
        return
    if after.is_insufficient_material():
        yield note("Insufficient material", side, "Neither side can give checkmate with the remaining pieces. The game is drawn.")
        return
    if not lone_pawn(after):
        return
    winner = pawn_ending.outcome(after)
    previous = pawn_ending.outcome(board) if lone_pawn(board) else winner
    color = chess.COLOR_NAMES[side].title()
    san = board.san(move)
    if winner != previous:
        if winner is None:
            kind = "Win becomes draw" if previous == side else "Draw recovered"
            text = f"{san} changes a theoretical win for {chess.COLOR_NAMES[previous].title()} into a draw with best play."
        else:
            kind = "Draw becomes loss" if winner != side else "Winning pawn ending"
            text = f"After {san}, {chess.COLOR_NAMES[winner].title()} can force a win in a previously drawn pawn ending."
        alternative = preserving_move(board, previous)
        if alternative:
            text += f" Instead, {alternative} preserves the {'draw' if previous is None else 'win'}."
        yield note(kind, side, text)
    elif not lone_pawn(board):
        result = "a draw" if winner is None else f"a win for {chess.COLOR_NAMES[winner].title()}"
        yield note("Pawn ending", side, f"The resulting king-and-pawn ending is {result} with best play.")
    alternate = pawn_ending.outcome(after, side) if not after.is_check() else winner
    if (winner == side and alternate is None) or (winner is None and alternate == (not side)):
        result = "can draw" if winner is None else "can win"
        yield note("Zugzwang", side, f"{color} {result} because the opponent must move. If {color} moved first in this position, the result would be worse.")
    elif previous == winner and lone_pawn(board):
        result = "a theoretical draw" if winner is None else f"a theoretical win for {chess.COLOR_NAMES[winner].title()}"
        yield note("Pawn ending", side, f"After {san}, the position remains {result} with best play.")


def wrong_bishop(board):
    if board.occupied.bit_count() != 4 or not board.pawns or not board.bishops:
        return None
    pawn = chess.lsb(board.pawns)
    side = board.color_at(pawn)
    if not board.pieces_mask(chess.BISHOP, side) or chess.square_file(pawn) not in (0, 7):
        return None
    corner = chess.square(chess.square_file(pawn), 7 if side else 0)
    if bool(chess.BB_LIGHT_SQUARES & board.bishops) != bool(chess.BB_LIGHT_SQUARES & chess.BB_SQUARES[corner]):
        return side, corner, board.king(not side) == corner


def race(board):
    """An unobstructed sprint estimate, never a prediction of the outcome."""
    if board.occupied != (board.pawns | board.kings):
        return None
    times = []
    for side in chess.COLORS:
        own = board.pieces_mask(chess.PAWN, side)
        enemy = board.pieces_mask(chess.PAWN, not side)
        runners = []
        for s in chess.scan_forward(own):
            if not passed(s, side, own, enemy):
                continue
            count = 7-chess.square_rank(s) if side else chess.square_rank(s)
            step = 8 if side else -8
            if any(board.piece_at(s+step*i) for i in range(1, count+1)):
                continue
            runners.append((count - int(count == 6), s))
        if not runners:
            return None
        times.append(min(runners))
    return times


def endgame_notes(board, move, after):
    side = board.turn
    src, dst = move.from_square, move.to_square
    king = after.king(side)
    other = after.king(not side)
    if king is None or other is None:
        return
    if dst == king and not board.is_castling(move):
        if (chess.square_distance(king, other) == 2 and chess.between(king, other)
                and not chess.between(king, other) & after.occupied and not after.is_check()):
            diagonal = chess.square_file(king) != chess.square_file(other) and chess.square_rank(king) != chess.square_rank(other)
            yield note("Diagonal opposition" if diagonal else "Opposition", side,
                       f"The kings face each other on {name(king)} and {name(other)} with one empty square between them. The opponent moves next.")
        if min(chess.square_distance(dst, c) for c in CENTER) < min(chess.square_distance(src, c) for c in CENTER):
            yield note("King activation", side, f"The king moves from {name(src)} to {name(dst)}, closer to the center.")
        if lone_pawn(after) and len(board.move_stack) >= 4:
            moves = board.move_stack[-4:] + [move]
            if (moves[0].from_square == dst and moves[0].to_square == moves[2].from_square
                    and moves[2].to_square == src and moves[1].from_square == moves[3].to_square
                    and moves[1].to_square == moves[3].from_square):
                original = board.copy(stack=4)
                for _ in range(4):
                    original.pop()
                if original.board_fen() == after.board_fen():
                    yield note("Triangulation", side, f"The king took three moves via {name(moves[0].to_square)} and {name(src)} to return to {name(dst)}. The same pieces are back on the same squares with the turn reversed.")
    bishop = wrong_bishop(after)
    if bishop and bishop != wrong_bishop(board):
        owner, corner, held = bishop
        result = " The defending king holds that corner for a theoretical draw." if held else ""
        yield note("Wrong-colored bishop", owner, f"The bishop cannot control the rook pawn’s promotion square on {name(corner)}.{result}")
    if after.pawns != board.pawns:
        runners = race(after)
        if runners:
            (w, ws), (b, bs) = runners
            turn = chess.COLOR_NAMES[after.turn].title()
            yield note("Promotion race", side, f"{turn} moves next. Without interference, White’s {name(ws)} pawn needs {w} {'push' if w == 1 else 'pushes'} and Black’s {name(bs)} pawn needs {b}. Check for king moves and promotion checks.")
    for owner in chess.COLORS:
        own, enemy = after.pieces_mask(chess.PAWN, owner), after.pieces_mask(chess.PAWN, not owner)
        for pawn in chess.scan_forward(own):
            if not passed(pawn, owner, own, enemy):
                continue
            step = 8 if owner else -8
            if dst == pawn+step and owner != side:
                yield note("Blockade", side, f"The {chess.piece_name(after.piece_type_at(dst))} on {name(dst)} blocks the passed pawn on {name(pawn)} from advancing straight ahead.")
            for rook in chess.scan_forward(after.rooks & chess.BB_FILES[chess.square_file(pawn)]):
                if (pawn-rook)*step <= 0 or chess.between(pawn, rook) & after.occupied:
                    continue
                if dst != rook and dst != pawn and not chess.between(pawn, rook) & chess.BB_SQUARES[src]:
                    continue
                action = "supports" if after.color_at(rook) == owner else "pressures"
                if attacks(after, rook) & chess.BB_SQUARES[pawn]:
                    yield note("Rook behind a passer", after.color_at(rook), f"The rook on {name(rook)} {action} the passed pawn on {name(pawn)} from behind.")


def plan_notes(board, move, after, before, score):
    side = board.turn
    src, dst = move.from_square, move.to_square
    color = chess.COLOR_NAMES[side].title()
    if board.fullmove_number > 10 and not after.is_check():
        # A second attacked, unsupported pawn on the other wing stretches the defense.
        exposed = [s for s in chess.scan_forward(after.pieces_mask(chess.PAWN, not side))
                   if defenders(after, side, s) and not defenders(after, not side, s)]
        newly = [s for s in exposed if not defenders(board, side, s) or defenders(board, not side, s)]
        pair = next(((a, b) for a in newly for b in exposed
                     if abs(chess.square_file(a)-chess.square_file(b)) >= 4), None)
        if pair:
            a, b = pair
            yield note("Two weaknesses", side, f"{color} now attacks undefended pawns on {name(a)} and {name(b)}. The opponent must weigh threats on opposite wings.")
    if board.is_capture(move) and not board.is_en_passant(move):
        captured = board.piece_type_at(dst)
        reply = engine_move(after, score)
        if (captured != chess.PAWN and reply and reply.to_square == dst and after.is_capture(reply)
                and not move.promotion and not reply.promotion):
            trial = after.copy(stack=False)
            trial.push(reply)
            first, second = board.piece_type_at(src), captured
            trade = f"{chess.piece_name(first)} for a {chess.piece_name(second)}"
            delta = VALUE[second] - VALUE[first]
            text = f"After Stockfish’s {after.san(reply)}, {color} trades a {trade}."
            if not ending(after) and ending(trial):
                text += " This line reaches an endgame."
            if delta:
                text += f" That changes the material balance by {delta:+d} for {color}."
                kind = "Material trade"
            else:
                lead = balance(trial, side)
                kind = "Simplifying ahead" if lead > 0 else "Simplifying behind" if lead < 0 else "Equal trade"
                if lead:
                    text += f" With fewer pieces left, {color} is still {abs(lead)} material {'point' if abs(lead)==1 else 'points'} {'ahead' if lead>0 else 'behind'}."
            if lone_pawn(trial):
                winner = pawn_ending.outcome(trial)
                result = "a theoretical draw" if winner is None else f"a theoretical win for {chess.COLOR_NAMES[winner].title()}"
                text += f" The resulting pawn ending is {result}."
            elif trial.is_insufficient_material() or trial.is_stalemate():
                text += " This line ends in a draw."
            yield note(kind, side, text)
    if not ending(board) and ending(after):
        yield note("Endgame transition", side, f"After {board.san(move)}, fewer pieces remain to threaten the kings. Compare king activity and look for passed pawns.")
    if not board.is_capture(move) and not board.is_castling(move):
        for s in chess.scan_forward(after.pieces_mask(chess.PAWN, not side)):
            if chess.square_rank(s) != (1 if side else 6):
                continue
            target = s + (-8 if side else 8)
            if dst == target:
                yield note("Blocking promotion", side, f"The {chess.piece_name(after.piece_type_at(dst))} occupies {name(dst)}, blocking the pawn on {name(s)} from promoting straight ahead.")
            elif (attacks(after, dst) & chess.BB_SQUARES[target] and not board.is_attacked_by(side, target)
                  and not after.piece_at(target)):
                yield note("Guarding promotion", side, f"The {chess.piece_name(after.piece_type_at(dst))} now covers {name(target)}, the promotion square of the pawn on {name(s)}.")

    if (board.is_capture(move) and not board.is_en_passant(move)
            and board.piece_type_at(dst) in (chess.QUEEN, chess.ROOK)
            and not after.pieces_mask(board.piece_type_at(dst), not side)
            and balance(after, side) > 0 and not after.is_checkmate()):
        captured = chess.piece_name(board.piece_type_at(dst))
        yield note("Reducing counterplay", side, f"{color} removes the opponent’s last {captured}. Check what threats the remaining pieces can still create.")

    if not ending(after) and not board.is_castling(move):
        kind = board.piece_type_at(src)
        if kind in (chess.BISHOP, chess.KNIGHT, chess.ROOK) and not board.is_capture(move):
            def mobility(b, s):
                return (attacks(b, s) & ~b.occupied_co[side]).bit_count()
            old, new = mobility(board, src), mobility(after, dst)
            peers = (board.bishops | board.knights | board.rooks) & board.occupied_co[side]
            if (old <= 2 and new >= old+3 and board.fullmove_number > 10
                    and all(mobility(board, s) >= old for s in chess.scan_forward(peers))):
                yield note("Piece activation", side, f"The {chess.piece_name(kind)} was among {color}’s least mobile pieces. From {name(dst)} it reaches {new} squares instead of {old}.")
        if after.is_check() and len(board.move_stack) >= 2:
            prev = board.copy(stack=1)
            prev.pop()
            if prev.is_check():
                yield note("Keeping the initiative", side, f"{board.san(move)} gives a second consecutive check, so the opponent must respond to the king threat again.")

    if after.is_check() and board.is_check():
        yield note("Countercheck", side, f"{board.san(move)} answers the check and gives check in return. The opponent must deal with it immediately.")
    if after.is_check() and not after.is_checkmate():
        replies = list(after.legal_moves)
        if len(replies) == 1:
            yield note("Forcing move", side, f"{board.san(move)} leaves just one legal reply, {after.san(replies[0])}.")
    if (not board.is_capture(move) and board.fullmove_number > 10 and not after.is_check()
            and balance(after, side) <= -2 and score.get("white") is not None):
        share = score["white"] if side else 100 - score["white"]
        if share >= 45 and before.get("white") is not None:
            yield note("Material compensation", side, f"{color} is down {-balance(after, side)} material points, but Stockfish still evaluates the position as roughly equal or better for {color}.")
    if board.is_capture(move) and not after.is_check():
        line = continuation(after, score)
        if len(line) >= 2 and balance(after, side) > 0 and after.gives_check(line[0]):
            yield note("Counterplay", side, f"{color} has a material lead, but the opponent can gain time with check. Stockfish shows {after.variation_san(line[:2])}.")


def strategy_notes(board, move, before, score):
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return []
    notes = list(simple_ending(board, move, after))
    if after.is_insufficient_material() or after.is_stalemate():
        return notes
    if ending(after):
        notes.extend(endgame_notes(board, move, after))
    notes.extend(plan_notes(board, move, after, before, score))
    if lone_pawn(board):
        notes.sort(key=lambda item: item["kind"] == "Pawn ending")
    return notes
