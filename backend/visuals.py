"""Board annotations for the exact position after a move, independent of AI text."""
import chess

from .tactics import attacks, behind, describe, targets, SLIDERS


def visual(board, move, after):
    side, src, dst = board.turn, move.from_square, move.to_square
    name = chess.square_name
    unit = describe(after, dst)
    arrows = []
    squares = []

    def arrow(start, end, role):
        arrows.append(dict(start=name(start), end=name(end), role=role))
        squares.append(dict(square=name(end), role=role))

    def show(caption):
        return dict(caption=caption, arrows=arrows, squares=squares)

    if after.is_check():
        king = after.king(after.turn)
        for checker in after.checkers():
            arrow(checker, king, "attack")
        label = "Checkmate" if after.is_checkmate() else "Double check" if len(arrows) > 1 else "Check"
        if label == "Check" and dst in after.checkers():
            other = next((v for v in targets(after, dst) if v != king), None)
            if other is not None:
                arrow(dst, other, "attack")
                return show(f"Check on {name(king)}. The {unit} also attacks {name(other)}.")
        return show(f"{label} on {name(king)}.")
    if after.is_stalemate():
        squares.append(dict(square=name(after.king(after.turn)), role="focus"))
        return show("Stalemate. No legal move remains.")
    if board.is_castling(move):
        rook = chess.square(5 if board.is_kingside_castling(move) else 3, chess.square_rank(dst))
        squares.extend(dict(square=name(s), role="support") for s in (rook, dst))
        return show(f"Castling puts the king on {name(dst)} and the rook on {name(rook)}.")

    victims = targets(after, dst)
    if len(victims) >= 2 and after.piece_type_at(dst) != chess.KING:
        for v in victims[:2]:
            arrow(dst, v, "attack")
        return show(f"The {unit} attacks both {name(victims[0])} and {name(victims[1])}.")
    if after.piece_type_at(dst) in SLIDERS:
        for v in victims:
            rear = behind(after, dst, v)
            if rear is not None and after.color_at(rear) == after.turn and after.piece_type_at(rear) != chess.PAWN:
                arrow(dst, v, "attack")
                squares.append(dict(square=name(rear), role="focus"))
                return show(f"The {describe(after, v)} stands between the {unit} and the {describe(after, rear)}.")

    # A discovered attack comes from a stationary piece, not the piece that moved.
    sliders = (after.rooks | after.bishops | after.queens) & after.occupied_co[side]
    for s in chess.scan_forward(sliders & ~chess.BB_SQUARES[dst]):
        for v in targets(after, s):
            if chess.between(s, v) & (board.occupied & ~after.occupied):
                arrow(s, v, "attack")
                return show(f"The move opens the line from {name(s)} to {name(v)}.")

    previous, current = attacks(board, src), attacks(after, dst)
    friendly = after.occupied_co[side] & ~after.kings & ~chess.BB_SQUARES[dst]
    for s in chess.scan_forward((previous ^ current) & friendly):
        if not after.is_attacked_by(after.turn, s):
            continue
        if current & chess.BB_SQUARES[s]:
            arrow(dst, s, "support")
            return show(f"The {unit} now defends {name(s)}.")
        squares.append(dict(square=name(s), role="focus"))
        return show(f"The {unit} no longer defends {name(s)}.")

    if board.is_attacked_by(after.turn, src):
        for s in chess.scan_forward(previous & current & friendly):
            if after.is_attacked_by(after.turn, s):
                arrow(dst, s, "support")
                return show(f"The {unit} still defends {name(s)}.")

    if victims:
        arrow(dst, victims[0], "attack")
        return show(f"The {unit} attacks the {describe(after, victims[0])}.")
    if after.piece_type_at(dst) == chess.PAWN:
        king = after.king(side)
        if (king is not None and chess.BB_KING_ATTACKS[king] & chess.BB_SQUARES[src]
                and chess.square_rank(king) == (0 if side else 7)
                and chess.square_file(king) not in (3, 4)):
            squares.append(dict(square=name(src), role="focus"))
            return show(f"The pawn has left {name(src)} beside the king on {name(king)}.")
        for s in chess.scan_forward(after.attackers_mask(side, dst) & after.pawns):
            if attacks(after, s) & chess.BB_SQUARES[dst]:
                arrow(s, dst, "support")
                return show(f"The pawn on {name(s)} supports {name(dst)}.")
    central = current & chess.BB_CENTER & ~previous & ~after.occupied_co[side]
    if central and after.piece_type_at(dst) != chess.KING:
        for s in chess.scan_forward(central):
            arrow(dst, s, "control")
        return show(f"The {unit} controls " + " and ".join(a["end"] for a in arrows) + ".")
    arrow(src, dst, "played")
    return show(f"Played path from {name(src)} to {name(dst)}.")
