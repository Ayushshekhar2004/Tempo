"""Explain changes to pawn formations and the immediate safety of each king."""
import chess

name = chess.square_name
file_of = chess.square_file
rank_of = chess.square_rank
FILES = chess.BB_FILES
ADJACENT = [sum(FILES[j] for j in (i-1, i+1) if 0 <= j < 8) for i in range(8)]
AHEAD = {side: [sum(mask for i, mask in enumerate(chess.BB_RANKS)
                    if (i > r if side else i < r)) for r in range(8)] for side in chess.COLORS}


def locations(mask):
    return ", ".join(name(s) for s in chess.scan_forward(mask))


def note(kind, side, text):
    return dict(kind=kind, side=chess.COLOR_NAMES[side], text=text)


def passed(square, side, own, enemy):
    f = file_of(square)
    ahead = AHEAD[side][rank_of(square)]
    # Only the front pawn of a doubled pair has a clear pawn lane.
    return not (ahead & ((FILES[f] & own) | ((FILES[f] | ADJACENT[f]) & enemy)))


def backward(board, side, square, own):
    """Conservative candidate: all neighbors advanced and stop square pawn-controlled."""
    neighbors = own & ADJACENT[file_of(square)]
    if not neighbors or neighbors & ~AHEAD[side][rank_of(square)]:
        return False
    stop = square + (8 if side else -8)
    return (0 <= stop < 64 and not board.piece_at(stop)
            and bool(board.attackers_mask(not side, stop) & board.pawns))


def islands(pawns):
    occupied = sum(1 << f for f in range(8) if pawns & FILES[f])
    return (occupied & ~(occupied << 1)).bit_count()


def hanging(pawns, enemy):
    # Two isolated neighboring central pawns abreast, unblocked on semi-open files.
    for f in (2, 3, 4):
        pair = FILES[f] | FILES[f+1]
        if (enemy & pair or pawns & (FILES[f-1] | FILES[f+2])
                or (pawns & pair).bit_count() != 2):
            continue
        a, b = chess.scan_forward(pawns & pair)
        if rank_of(a) == rank_of(b) and 2 <= rank_of(a) <= 5:
            yield a, b


def pawn_changes(board, after, move, side):
    color = chess.COLOR_NAMES[side].title()
    old, own = (b.pieces_mask(chess.PAWN, side) for b in (board, after))
    foes, enemy = (b.pieces_mask(chess.PAWN, not side) for b in (board, after))
    if not own or (old == own and enemy == foes):
        return
    src, dst = move.from_square, move.to_square
    moving = side == board.turn and bool(own & chess.BB_SQUARES[dst])
    step = 8 if side else -8
    for sq in chess.scan_forward(own):
        origin = src if moving and sq == dst else sq
        f, prev = file_of(sq), file_of(origin)
        was_passed = passed(origin, side, old, foes)
        if passed(sq, side, own, enemy):
            if not was_passed:
                yield note("Passed pawn", side, f"{color}’s pawn on {name(sq)} has no enemy pawn ahead on its file or either adjacent file.")
            elif sq != origin:
                steps = (7 - rank_of(sq)) if side else rank_of(sq)
                yield note("Passed pawn advance", side, f"{color}’s passed pawn reaches {name(sq)}, {steps} {'rank' if steps == 1 else 'ranks'} from promotion.")
            for other in chess.scan_forward(own & ADJACENT[f]):
                if abs(rank_of(sq) - rank_of(other)) > 1 or not passed(other, side, own, enemy):
                    continue
                original_other = src if moving and other == dst else other
                if (not was_passed or not passed(original_other, side, old, foes)
                        or abs(rank_of(origin) - rank_of(original_other)) > 1
                        or abs(prev - file_of(original_other)) != 1):
                    yield note("Connected passers", side, f"{color} now has connected passed pawns on {name(sq)} and {name(other)}.")
        if own & ADJACENT[f] and not old & ADJACENT[prev]:
            yield note("Isolation resolved", side, f"{color}’s pawn on {name(sq)} now has a friendly pawn on a neighboring file.")
        if not own & ADJACENT[f] and old & ADJACENT[prev]:
            yield note("Isolated pawn", side, f"{color}’s pawn on {name(sq)} has no friendly pawn on either adjacent file to support it.")
        if backward(after, side, sq, own) and not backward(board, side, origin, old):
            yield note("Backward pawn candidate", side, f"{color}’s pawn on {name(sq)} trails its neighbors. An enemy pawn controls its next square, {name(sq+step)}.")

    if old != own:
        for f, lane in enumerate(FILES):
            count, previous = (own & lane).bit_count(), (old & lane).bit_count()
            if count > previous and count >= 2:
                yield note("Doubled pawns" if count == 2 else "Stacked pawns", side,
                           f"{color} has {count} pawns on the {chess.FILE_NAMES[f]}-file ({locations(own & lane)}). They cannot defend each other.")
            elif previous > 1 and count == 1:
                yield note("Doubled pawns resolved", side, f"{color} now has just one pawn on the {chess.FILE_NAMES[f]}-file, on {locations(own & lane)}.")
        if islands(old) != islands(own) and own.bit_count() > 1:
            yield note("Pawn islands", side, f"{color}’s pawn island count changed from {islands(old)} to {islands(own)}. Empty files separate pawn islands.")
    for a, b in set(hanging(own, enemy)) - set(hanging(old, foes)):
        yield note("Hanging pawns", side, f"{color}’s pawns on {name(a)} and {name(b)} stand side by side without pawn support on either flank.")
    if moving:
        contact = after.attacks_mask(dst) & enemy
        if contact and not after.is_pinned(side, dst) and not board.is_capture(move):
            chain = any(after.attackers_mask(not side, target) & enemy for target in chess.scan_forward(contact))
            kind = "Pawn break" if chain else "Pawn tension"
            yield note(kind, side, f"{color}’s pawn on {name(dst)} challenges the opposing pawn{'s' if contact.bit_count() > 1 else ''} on {locations(contact)}.")
        support = after.attackers_mask(side, dst) & own
        support = sum(chess.BB_SQUARES[s] for s in chess.scan_forward(support)
                      if after.pin_mask(side, s) & chess.BB_SQUARES[dst])
        if support:
            yield note("Pawn chain", side, f"{color}’s pawn on {name(dst)} has pawn support from {locations(support)}.")
    for wing, mask in (("queenside", chess.BB_FILE_A | chess.BB_FILE_B | chess.BB_FILE_C),
                       ("kingside", chess.BB_FILE_F | chess.BB_FILE_G | chess.BB_FILE_H)):
        ours, theirs = (own & mask).bit_count(), (enemy & mask).bit_count()
        if ours > theirs and (old & mask).bit_count() <= (foes & mask).bit_count():
            yield note("Pawn majority", side, f"{color} now has a {ours}–{theirs} pawn majority on the {wing}.")


def flights(board, side, king):
    # Removing the king reveals slider attacks through its original square.
    occupied = board.occupied & ~chess.BB_SQUARES[king]
    return sum(chess.BB_SQUARES[s] for s in chess.scan_forward(chess.BB_KING_ATTACKS[king] & ~board.occupied)
               if not board.attackers_mask(not side, s, occupied))


def pressure(board, side, king):
    attackers = {}
    for sq in chess.scan_forward(chess.BB_KING_ATTACKS[king]):
        for source in chess.scan_forward(board.attackers_mask(not side, sq) & ~board.pawns & ~board.kings):
            if board.pin_mask(not side, source) & chess.BB_SQUARES[sq]:
                attackers[source] = sq
    return attackers


def king_changes(board, after, move, side):
    king, old = after.king(side), board.king(side)
    if king is None or old is None:
        return
    color = chess.COLOR_NAMES[side].title()
    home = 0 if side else 7
    f = file_of(king)
    lane = FILES[f]
    wing = f <= 2 or f >= 5
    near_home = abs(rank_of(king) - home) <= 1
    shield = (lane | ADJACENT[f]) & chess.BB_RANKS[1 if side else 6]
    own = after.pieces_mask(chess.PAWN, side)
    castled = side == board.turn and board.is_castling(move)
    if castled:
        shelter = own & shield
        if shelter:
            yield note("Castling shelter", side, f"{color} castles to {name(king)} behind the pawns on {locations(shelter)}." if shelter.bit_count() > 1
                       else f"{color} castles to {name(king)} with just one pawn on the original shield squares, at {locations(shelter)}.")
        else:
            yield note("Castling shelter", side, f"{color} castles to {name(king)} without a pawn on any of the original shield squares.")
    if not castled:
        lost = [flank for rights, flank in ((chess.Board.has_kingside_castling_rights, "kingside"),
                                             (chess.Board.has_queenside_castling_rights, "queenside"))
                if rights(board, side) and not rights(after, side)]
        if lost:
            flank = "either side" if len(lost) == 2 else "the " + lost[0]
            yield note("Castling rights", side, f"{color} can no longer castle on {flank}.")

    if not near_home:
        return
    if wing and rank_of(king) == home and king == old:
        lost = shield & board.pieces_mask(chess.PAWN, side) & ~own
        if lost:
            text = f"{color}’s king on {name(king)} loses pawn cover on {locations(lost)}."
            if not shield & own:
                text += " None of the original shield squares still hold a friendly pawn."
            yield note("Pawn shield", side, text)
    if not after.pawns & lane and (board.pawns & lane or file_of(old) != f):
        yield note("Open king file", side, f"{color}’s king on {name(king)} is on the open {chess.FILE_NAMES[f]}-file. No pawns remain on that file.")
    elif (not own & lane and after.pawns & lane and (board.pieces_mask(chess.PAWN, side) & lane or file_of(old) != f)):
        yield note("Semi-open king file", side, f"{color} has no pawn on the {chess.FILE_NAMES[f]}-file in front of the king on {name(king)}. An enemy pawn remains on that file.")

    if king != old:
        return
    # Suppress ordinary opening development around an uncastled central king.
    if not wing and board.has_castling_rights(side):
        return
    if not after.is_check() and not board.is_check():
        previous, current = flights(board, side, king), flights(after, side, king)
        if previous and not current:
            yield note("No flight square", side, f"{color}’s king on {name(king)} has no safe empty square next to it. This alone is not mate.")
        opened = current & ~previous
        vacated = opened & board.pawns & board.occupied_co[side]
        if opened and (not previous or vacated):
            escape = name(chess.lsb(vacated or opened))
            yield note("Escape square", side, f"{color}’s king on {name(king)} gains a safe escape to {escape}.")
    now = pressure(after, side, king)
    if now:
        prev = pressure(board, side, king)
        if len(now) > len(prev):
            source = min(now.keys() - prev.keys())
            piece = chess.piece_name(after.piece_type_at(source))
            yield note("King pressure", side, f"The enemy {piece} on {name(source)} now covers {name(now[source])} next to {color}’s king on {name(king)}.")


def structure_notes(board, move):
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate() or after.is_stalemate():
        return []
    results = []
    for side in (board.turn, not board.turn):
        results.extend(king_changes(board, after, move, side))
        if board.pawns != after.pawns:
            results.extend(pawn_changes(board, after, move, side))
    priority = ("Connected passers", "Passed pawn", "Doubled pawns", "Stacked pawns",
                "Pawn shield", "Open king file", "Castling shelter", "Escape square",
                "No flight square", "Isolated pawn", "King pressure", "Hanging pawns")
    results.sort(key=lambda item: priority.index(item["kind"]) if item["kind"] in priority else len(priority))
    unique = {}
    for item in results:
        unique.setdefault((item["kind"], item["side"]), item)
    return list(unique.values())
