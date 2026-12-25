"""Build small, move-specific evidence sets and screen automatic coaching tips."""
import json
import re

SYSTEM = """You are a chess coach reviewing one completed move. The player sees the evidence already.
Choose one evidence ID and write a single practical coaching sentence based ONLY on that item.
When defender counts differ, say "Compare ... and ... by counting the defenders of ...". Losing one defender need not leave a piece undefended.
For a possible mating reply, say "Before playing ..., look for the possible checkmate ...".
Use an imperative such as Compare, Check, Count or Look. Include a specific square or move from that item when available.
Only give a coaching instruction. No second sentence. No numbers or verdicts. Use at most 22 words.
Only the played move happened. Engine replies and alternatives are hypothetical.
Never invent a target, tactic, move or result. Do not give scores or claim a guaranteed gain.
Return JSON containing only evidence and lesson."""

OUTCOMES = {"Stalemate", "Insufficient material", "Win becomes draw", "Draw becomes loss",
            "Pawn ending", "Zugzwang", "Wrong-colored bishop"}
ERRORS = {"Blunder", "Mistake", "Miss", "Inaccuracy"}


def evidence_for(facts):
    """Keep alternatives separate and never promote a speculative continuation to a fact."""
    items = []
    def add(source, text):
        if text and not any(text == i["text"] for i in items):
            items.append(dict(source=source, text=text))

    comp = facts.get("comparison") or {}
    diff = comp.get("difference")
    strategy = facts.get("strategy", [])
    tactics = facts.get("tactics", [])
    for item in strategy:
        if item["kind"] in OUTCOMES:
            add(item["kind"], item["text"])
    if items:
        return items[:2]

    for item in tactics:
        if item["kind"] in ("Checkmate", "Back-rank mate", "Forced mate"):
            add(item["source"] + " · " + item["kind"], item["text"])
    if items:
        return items[:1]

    board = " ".join(facts.get("board_changes", []))
    if comp.get("alternative") and diff:
        add("Move comparison", " ".join(filter(None, [diff, board])))
    for item in tactics:
        if item["source"] == "Reply":
            add("Possible reply · " + item["kind"], item["text"])
    if facts["classification"] in ERRORS:
        for item in tactics:
            if item["source"] == "Alternative":
                add("Alternative · " + item["kind"], item["text"])
        played = comp.get("played_line") or {}
        if played.get("consequence"):
            add("Stockfish line after " + facts["played"],
                played["variation"] + " — " + played["consequence"])
    for item in tactics:
        if item["source"] == "Played":
            add("Played · " + item["kind"], item["text"])
    for item in strategy:
        add(item["kind"], item["text"])
    structure = facts.get("structure", [])
    if any(t["kind"] == "Pawn shield" for t in structure):
        add("King safety", " ".join(t["text"] for t in structure
            if t["kind"] in ("Pawn shield", "Escape square")))
    if not (comp.get("alternative") and diff):
        add("Board changes", board)
    for item in structure:
        if item["kind"] not in ("Pawn shield", "Escape square") or not any(i["source"] == "King safety" for i in items):
            add(item["kind"], item["text"])
    if not items:
        played = comp.get("played_line") or {}
        if played.get("consequence"):
            add("Stockfish line after " + facts["played"],
                played["variation"] + " — " + played["consequence"])
    return items[:3]


def prompt(facts, items):
    data = {k: facts[k] for k in ("mover", "player", "played", "phase", "classification")}
    data["evidence"] = {str(i): item for i, item in enumerate(items, 1)}
    schema = dict(type="object", additionalProperties=False, required=["evidence", "lesson"],
                  properties=dict(evidence=dict(type="string", enum=list(data["evidence"])),
                                  lesson=dict(type="string")))
    return [dict(role="system", content=SYSTEM),
            dict(role="user", content=json.dumps(data, ensure_ascii=False))], schema


# SAN and bare squares are checked separately. A square cited as a destination
# does not by itself authorize a new move to that square.
SQUARE = re.compile(r"[a-h][1-8]")
SAN = re.compile(r"(?<![A-Za-z0-9])(?:[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h]x[a-h][1-8]|[a-h][18]=[QRBN]|O-O(?:-O)?)[+#]?")
PIECES = re.compile(r"\b(pawn|rook|bishop|knight|queen|king)s?\b", re.I)
MOTIFS = re.compile(r"\b(fork|pin|skewer|sacrifice|promotion|promote|stalemate|zugzwang|opposition|castl|checkmate|mate|discovered|deflection|outpost|passed pawn|isolated pawn)\w*", re.I)
REJECT = re.compile(r"\b(?:cp|centipawns?|evaluation|accuracy|classification|grade|advantage points|blunder|inaccuracy|excellent|brilliant|guarantee\w*|forced|wins?|loses?|won|lost|always|never)\b|[{}<>*%]|https?://", re.I)


COUNTS = "zero one two three four five six seven eight nine ten".split()
COUNT_WORD = re.compile(r"\b(" + "|".join(COUNTS) + r")\b", re.I)


def supported_counts(lesson, text):
    """Only accept a numeric comparison tied to the exact move, square and ordered counts."""
    normalized = COUNT_WORD.sub(lambda m: str(COUNTS.index(m[0].lower())), lesson)
    if not re.search(r"\d", SQUARE.sub("", normalized)):
        return True
    match = re.match(r"(\S+) leaves the \w+ on ([a-h][1-8]) with (\d+) defenders? instead of (\d+) after (\S+)\.", text)
    if not match:
        return False
    best, square, more, less, played = match.groups()
    if re.findall(r"\d+", SQUARE.sub("", normalized)) != [more, less]:
        return False
    return bool(re.fullmatch(
        rf"Before playing {re.escape(played)}, check (?:if|whether) {re.escape(best)} "
        rf"(?:keeps|leaves) {more} defenders? on {square} instead of {less}[.?]?", normalized))


def checked(raw, items, played):
    """Reject malformed, unanchored or unsupported tips before display and caching."""
    try:
        obj = json.loads(raw)
    except (TypeError, ValueError, RecursionError):
        return None
    if not isinstance(obj, dict) or set(obj) != {"lesson", "evidence"}:
        return None
    key = obj["evidence"]
    if key not in [str(i) for i in range(1, len(items)+1)] or not isinstance(obj["lesson"], str):
        return None
    item = items[int(key)-1]
    lesson = " ".join(obj["lesson"].split())
    if not 5 <= len(lesson.split()) <= 32 or len(lesson) > 230 or REJECT.search(lesson):
        return None
    source = item["source"] + " " + item["text"] + " " + played
    if re.search(r"\b(undefended|unprotected|uncovered|defenseless|defenceless|hanging|exposed|unguarded)\b", lesson, re.I):
        if not re.search(r"\b(undefended|unprotected|unguarded)\b", item["text"], re.I):
            return None
    if not supported_counts(lesson, item["text"]):
        return None
    if re.search(r"\b(?:played|did|already|in check|is mated|was|won|lost|gave|captured)\b", lesson, re.I):
        return None
    if not re.match(r"^(?:Before|After|When|If|Check|Count|Compare|Look|Watch|Consider|Identify|Trace|Ask|Notice|Calculate|Try|Find|Inspect|Test|Review|Evaluate|Examine|See|Remember|Think|Study|Use|Avoid|Plan|Keep|Protect|Guard|Defend|Focus|Practice|Explore|Imagine|Weigh|Assess|Track|Verify|Choose|Spot)\b", lesson, re.I):
        return None
    if re.search(r"[.!?]\s+\w", lesson):
        return None
    if set(SQUARE.findall(lesson)) - set(SQUARE.findall(source)):
        return None
    if set(SAN.findall(lesson)) - set(SAN.findall(source)):
        return None
    # Bind any named piece to the right square when the source gives a location.
    for piece, square in re.findall(r"\b(king|queen|rook|bishop|knight|pawn) (?:on|at|from) ([a-h][1-8])", lesson.lower()):
        if not re.search(rf"\b{piece} (?:on|at|from|moves from|develops from) {square}\b", source.lower()):
            return None
    # A SAN initial identifies the moving piece. Checkmate is also mate.
    symbols = {"K": "king", "Q": "queen", "R": "rook", "B": "bishop", "N": "knight"}
    for move in SAN.findall(source):
        source += " " + symbols.get(move[0], "")
        if move.endswith("#"):
            source += " checkmate"
    if "checkmate" in source.lower():
        source += " mate"
    for pattern in (PIECES, MOTIFS):
        if set(pattern.findall(lesson.lower())) - set(pattern.findall(source.lower())):
            return None
    if SQUARE.search(item["text"]) and not set(SQUARE.findall(lesson)) & set(SQUARE.findall(item["text"])):
        return None
    if lesson.lower() in item["text"].lower():
        return None
    return dict(text=lesson, evidence=item)
