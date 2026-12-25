"""Observable changes from one legal move, independent of Stockfish's score."""
import chess

from .insights import phase

CENTER = chess.BB_CENTER
MINORS = (chess.BISHOP, chess.KNIGHT)
name = chess.square_name


def squares(mask):
    items = [name(s) for s in chess.scan_forward(mask)]
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else items[0]


def linked(board, side):
    rooks = board.rooks & board.occupied_co[side]
    return any(board.attacks_mask(s) & board.pin_mask(side, s) & rooks for s in chess.scan_forward(rooks))


def reach(board, sq):
    """Geometric reach, excluding friendly blockers and directions barred by a pin."""
    side = board.color_at(sq)
    return board.attacks_mask(sq) & ~board.occupied_co[side] & board.pin_mask(side, sq)


def repositioning(board, move, after, piece, best):
    """Check whether an attacked piece moved out of one specific attack."""
    side = board.turn
    src, dst = move.from_square, move.to_square
    for attacker in chess.scan_forward(board.attackers_mask(not side, src)):
        if attacker == dst or not (reach(board, attacker) & chess.BB_SQUARES[src]):
            continue
        if after.piece_at(attacker) != board.piece_at(attacker) or after.attacks_mask(attacker) & chess.BB_SQUARES[dst]:
            continue
        enemy = chess.piece_name(board.piece_type_at(attacker))
        notes = [f"The {piece} moves from {name(src)} to {name(dst)}, out of reach of the {enemy} on {name(attacker)}."]
        defended = board.attacks_mask(src) & board.pin_mask(side, src) & after.occupied_co[side] & ~after.kings
        retained = after.attacks_mask(dst) & after.pin_mask(side, dst)
        for s in chess.scan_forward(defended & ~retained):
            if not after.is_attacked_by(not side, s):
                continue
            target = f"the {chess.piece_name(after.piece_type_at(s))} on {name(s)}"
            note = f"The {piece} no longer defends {target}."
            if best and best.from_square == src and board.is_legal(best):
                alt = board.copy(stack=False)
                alt.push(best)
                cover = alt.attacks_mask(best.to_square) & alt.pin_mask(side, best.to_square)
                if (cover & chess.BB_SQUARES[s] and alt.piece_at(attacker) == board.piece_at(attacker)
                        and not alt.attacks_mask(attacker) & chess.BB_SQUARES[best.to_square]):
                    note = f"{board.san(move)} stops defending {target}. {board.san(best)} avoids the same attack and keeps that defense."
            notes.append(note)
            return notes
        for s in chess.scan_forward(defended & retained):
            if after.is_attacked_by(not side, s):
                target = chess.piece_name(after.piece_type_at(s))
                notes.append(f"It still defends the {target} on {name(s)}.")
                break
        return notes
    return []


def observations(board, move, standard=True, best=None):
    """Return at most two salient facts. No claim that a feature caused the grade."""
    after = board.copy(stack=False)
    after.push(move)
    side = board.turn
    src, dst = move.from_square, move.to_square
    kind = board.piece_type_at(src)
    piece = chess.piece_name(kind)
    home = 0 if side else 7
    rank = chess.BB_RANKS[home]
    back = 8 * home
    file = chess.square_file(dst)
    relative = chess.square_rank(dst) if side else 7 - chess.square_rank(dst)
    early = standard and phase(board) == "Early"
    notes = []
    if after.is_checkmate():
        return ["Checkmate. The king is in check and there is no legal reply."]
    if after.is_stalemate():
        return ["Stalemate. The opponent has no legal move and is not in check."]
    if move.promotion:
        return [f"The pawn promotes to a {chess.piece_name(move.promotion)} on {name(dst)}."]

    if board.is_castling(move):
        rook = back + (5 if board.is_kingside_castling(move) else 3)
        notes.append(f"Castling moves the king to {name(dst)} and brings the rook to {name(rook)}.")
    elif board.has_castling_rights(side) and not after.has_castling_rights(side):
        notes.append(f"Moving the {piece} gives up the last remaining castling right.")
    if kind != chess.KING:
        notes.extend(repositioning(board, move, after, piece, best))
    if early and kind in (*MINORS, chess.QUEEN):
        # A piece returning to its starting square is not fresh development.
        departed = {m.from_square for m in board.move_stack}
        waiting = [s for s in chess.scan_forward(
            rank & board.occupied_co[side] & (board.knights | board.bishops))
            if s not in departed and s != src]
        if kind in MINORS and src not in departed and chess.BB_SQUARES[src] & rank:
            if not chess.BB_SQUARES[dst] & rank:
                notes.append(f"The {piece} develops from {name(src)} to {name(dst)}.")
        elif waiting and not board.is_capture(move) and not board.is_check() and not after.is_check():
            if not board.is_attacked_by(not side, src):
                action = "comes out early" if kind == chess.QUEEN and src not in departed else "moves again"
                other = chess.piece_name(board.piece_type_at(waiting[0]))
                notes.append(f"The {piece} {action} while the {other} on {name(waiting[0])} is still undeveloped.")

    for kingside, mask in ((True, 0x60), (False, 0x0e)):
        path = mask << back
        rights = after.has_kingside_castling_rights if kingside else after.has_queenside_castling_rights
        if rights(side) and board.occupied & path and not after.occupied & path:
            wing = "kingside" if kingside else "queenside"
            notes.append(f"This clears the path for {wing} castling.")
    if linked(after, side) and not linked(board, side):
        notes.append("The rooks are now connected along an unobstructed line.")
    if kind == chess.PAWN and chess.BB_SQUARES[dst] & CENTER:
        notes.append(f"The pawn occupies {name(dst)} in the center.")
    if kind == chess.ROOK:
        lane = chess.BB_FILES[file]
        if not (lane & after.pawns & after.occupied_co[side]) and (
                chess.square_file(src) != file or board.pawns & lane != after.pawns & lane):
            status = "semi-open" if lane & after.pawns else "open"
            notes.append(f"The rook takes the {status} {chess.FILE_NAMES[file]}-file.")
        if relative == 6 and chess.square_rank(src) != chess.square_rank(dst):
            notes.append(f"The rook reaches the opponent’s second rank on {name(dst)}.")

    if board.piece_type_at(dst) == chess.BISHOP:
        bishops = board.pieces_mask(chess.BISHOP, not side)
        if bishops & chess.BB_LIGHT_SQUARES and bishops & chess.BB_DARK_SQUARES:
            remaining = after.pieces_mask(chess.BISHOP, not side)
            if not (remaining & chess.BB_LIGHT_SQUARES and remaining & chess.BB_DARK_SQUARES):
                notes.append("This capture takes away the opponent’s bishop pair.")

    old, new = reach(board, src), reach(after, dst)
    before_cover = board.attacks_mask(src) & board.pin_mask(side, src)
    after_cover = after.attacks_mask(dst) & after.pin_mask(side, dst)
    if kind != chess.KING:
        # Prioritize the loss of a defender over generic mobility counts.
        for s in chess.scan_forward(before_cover & after.occupied_co[side] & ~after.kings & ~after.pawns):
            if s != dst and not after.is_attacked_by(side, s):
                other = chess.piece_name(after.piece_type_at(s))
                notes.append(f"The {other} on {name(s)} loses its last defender.")
                break
    if kind == chess.KNIGHT and 3 <= relative <= 5 and 1 <= file <= 6:
        support = any(after.pin_mask(side, s) & chess.BB_SQUARES[dst]
                      for s in chess.scan_forward(after.attackers_mask(side, dst) & after.pawns))
        # Only call it an outpost when no adjacent pawn can advance to challenge it.
        adjacent = chess.BB_FILES[file-1] | chess.BB_FILES[file+1]
        ahead = sum(chess.BB_RANKS[r if side else 7-r] for r in range(relative+1, 8))
        if support and not (adjacent & ahead & after.pieces_mask(chess.PAWN, not side)):
            notes.append(f"On {name(dst)} the knight has a pawn-supported outpost. No enemy pawn on an adjacent file can chase it away.")

    if kind == chess.BISHOP:
        for diagonal in (chess.BB_DIAG_ATTACKS[chess.A1][0] | chess.BB_A1,
                         chess.BB_DIAG_ATTACKS[chess.H1][0] | chess.BB_H1):
            if diagonal & chess.BB_SQUARES[dst] and (new & diagonal).bit_count() >= 4 and not diagonal & chess.BB_SQUARES[src]:
                endpoints = squares(diagonal & (chess.BB_RANK_1 | chess.BB_RANK_8))
                notes.append(f"The bishop now covers part of the long diagonal between {endpoints}.")
    if kind != chess.KING:
        gained = new & CENTER & ~before_cover
        lost = sum(chess.BB_SQUARES[s] for s in chess.scan_forward(before_cover & CENTER & ~after_cover & ~after.occupied)
                   if s != dst and not after.is_attacked_by(side, s))
        if lost:
            notes.append(f"After this move, no friendly piece covers {squares(lost)}.")
        if gained:
            notes.append(f"From {name(dst)} the {piece} controls {squares(gained)}.")
        defended = after_cover & ~before_cover & after.occupied_co[side] & ~after.kings
        for s in chess.scan_forward(defended):
            if after.is_attacked_by(not side, s):
                other = chess.piece_name(after.piece_type_at(s))
                notes.append(f"The {piece} now helps defend the attacked {other} on {name(s)}.")
                break
    if kind == chess.PAWN:
        # Look for a newly exposed entry square that a knight can actually use.
        for s in chess.scan_forward(before_cover & ~after.occupied & ~after_cover):
            if after.is_attacked_by(side, s):
                continue
            knights = after.attackers_mask(not side, s) & after.knights
            if any(after.is_legal(chess.Move(n, s)) for n in chess.scan_forward(knights)):
                color = "light" if chess.BB_LIGHT_SQUARES & chess.BB_SQUARES[s] else "dark"
                notes.insert(0, f"The pawn leaves the {color} square {name(s)} unguarded. An enemy knight can move there.")
                break
        for s in chess.scan_forward(after.pieces_mask(chess.BISHOP, side)):
            extra = reach(after, s) & ~reach(board, s)
            if extra & chess.BB_SQUARES[src]:
                notes.append(f"The bishop on {name(s)} now has an open route through {name(src)}.")
            if (reach(board, s) & chess.BB_SQUARES[dst]
                    and (reach(board, s) & ~reach(after, s)).bit_count() >= 2):
                notes.append(f"The pawn on {name(dst)} cuts off part of the bishop’s diagonal from {name(s)}.")

    if kind in MINORS or kind == chess.ROOK:
        change = new.bit_count() - old.bit_count()
        if abs(change) >= 2:
            notes.append(f"From {name(dst)} the {piece} reaches {abs(change)} {'more' if change > 0 else 'fewer'} squares than from {name(src)}.")
    if kind == chess.PAWN:
        for s in chess.scan_forward(after.pieces_mask(chess.KNIGHT, not side)):
            restricted = new & ~before_cover & reach(after, s) & ~after.occupied
            if restricted:
                notes.append(f"The pawn now guards {squares(restricted)}, a route for the knight on {name(s)}.")
                break
        if not notes and relative in (4, 5) and not board.is_capture(move) and new:
            notes.append(f"The advanced pawn claims space by covering {squares(new)}.")
    if board.is_en_passant(move):
        notes.insert(0, f"The pawn moves to {name(dst)} and captures en passant.")
    elif not notes and board.is_capture(move):
        notes.append(f"The {piece} captures a {chess.piece_name(board.piece_type_at(dst))} on {name(dst)}.")
    if not notes and after.is_check():
        notes.append("This gives check, so the opponent must answer it immediately.")
    return notes[:2]
