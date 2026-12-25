"""Solve K+P versus K using local retrograde analysis, ignoring claim counters."""
from functools import lru_cache

import chess

BITS = chess.BB_SQUARES
KING = chess.BB_KING_ATTACKS


def neighbors(mask):
    """Union of king moves from a set of squares."""
    horizontal = chess.shift_left(mask) | chess.shift_right(mask)
    row = horizontal | mask
    return horizontal | chess.shift_up(row) | chess.shift_down(row)


def promotion_wins(king, pawn):
    """Defender locations where promotion to queen or rook wins immediately or by K+R/Q vs K."""
    dest = pawn + 8
    if king == dest:
        return 0
    possible = chess.BB_ALL & ~(BITS[king] | KING[king] | BITS[dest] | BITS[pawn])
    if not KING[king] & BITS[dest]:
        possible &= ~KING[dest]  # immediate capture
    wins = 0
    for defender in chess.scan_forward(possible):
        board = chess.Board(None)
        board.set_piece_at(king, chess.Piece(chess.KING, chess.WHITE))
        board.set_piece_at(defender, chess.Piece(chess.KING, chess.BLACK))
        board.turn = chess.BLACK
        for piece in (chess.QUEEN, chess.ROOK):
            board.set_piece_at(dest, chess.Piece(piece, chess.WHITE))
            if not board.is_stalemate():
                wins |= BITS[defender]
                break
    return wins


@lru_cache(maxsize=24)
def solve(pawn):
    """For each attacking king, two masks of losing defender squares by side to move.

    Normalize to White pushing up the left four files. Solve more advanced
    ranks first. Repeatedly add forced wins until neither player can add any.
    Positions that can cycle outside this set are draws.
    """
    checks = chess.BB_PAWN_ATTACKS[chess.WHITE][pawn]
    strong, weak = [0] * 64, [0] * 64
    kings = [k for k in range(64) if k != pawn]
    push = solve(pawn + 8)[1] if pawn < 48 else None
    double = solve(pawn + 16)[1] if pawn < 16 else None
    legal = [chess.BB_ALL & ~(BITS[k] | KING[k] | BITS[pawn]) for k in range(64)]
    destinations = [tuple(chess.scan_forward(KING[k] & ~BITS[pawn])) for k in range(64)]
    escapes = [0] * 64
    for k in kings:
        if push is None:
            strong[k] = promotion_wins(k, pawn)
        elif k != pawn + 8:
            strong[k] = push[k]
            if double is not None and k != pawn + 16:
                strong[k] |= double[k] & ~BITS[pawn + 8]
        strong[k] &= legal[k] & ~checks
        # Include the pawn square as a drawing escape if the king can take it.
        escapes[k] = chess.BB_ALL & ~(KING[k] | BITS[k] | checks)
    while True:
        changed = False
        for k in kings:
            mobile = neighbors(escapes[k])
            losing = legal[k] & (mobile | checks) & ~neighbors(escapes[k] & ~strong[k])
            if losing != weak[k]:
                weak[k] = losing
                changed = True
        if not changed:
            return tuple(strong), tuple(weak)
        for k in kings:
            for dest in destinations[k]:
                strong[k] |= weak[dest] & legal[k] & ~checks


def outcome(board, turn=None):
    """Winning color, or None for a theoretical draw. Requires exactly KPK."""
    pawn = chess.lsb(board.pawns)
    side = board.color_at(pawn)
    king, defender = board.king(side), board.king(not side)
    flip = (0 if side else 56) ^ (7 if chess.square_file(pawn) >= 4 else 0)
    tables = solve(pawn ^ flip)
    attacker_moves = (board.turn if turn is None else turn) == side
    return side if tables[0 if attacker_moves else 1][king ^ flip] & BITS[defender ^ flip] else None
