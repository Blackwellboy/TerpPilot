"""Read a board's numbered SAN for advice. No position guesses or move execution."""
from collections.abc import Mapping, Set
import re


# Coordinate pairs such as e2e4 are not SAN. Translating them would require
# knowing the board. Ignore quality annotations, but keep check and mate.
SAN = r"(?:O-O(?:-O)?|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|(?:[a-h]x)?[a-h](?:[2-7]|[18]=[QRBN]))[+#]?"
CELL = re.compile(rf"({SAN})[!?]{{0,2}}")
PAIR = re.compile(rf"([1-9][0-9]{{0,2}})\.(\.\.)? ?{CELL.pattern}(?: {CELL.pattern})?(?= |$)")
INDEX = re.compile(r"([1-9][0-9]{0,2})(\.\.\.|\.)?")
NUMBERED = re.compile(r"\d+(?: *\.| +(?=[a-hKQRBNO]))")
COUNTER = re.compile(r"move ([0-9]{1,4})(?:[.:!]|$)", re.I)
COORDINATES = re.compile(r"[a-h][1-8][- ]?[a-h][1-8][qrbn]?(?: |…|\.|$)", re.I | re.ASCII)
FINISHED = re.compile(
    r"(?:(?:final )?score:? )?(?:1 *[-–—−] *0|0 *[-–—−] *1|(?:½|1/2) *[-–—−] *(?:½|1/2))\b"
    r"|(?:game (?:over|drawn)|checkmate|stalemate|drawn? by|it(?:'s| is) a draw|(?:white|black|you) (?:won|lost))\b"
    r"|drawn?[.!]?$", re.I)
CLIPPED = re.compile(r"(?:\d+ *)?…|\.\.\.|(?:[KQRBN][a-h1-8]?x?|[a-h]x[a-h]?|0-0(?:-0)?)(?:…|\.\.\.)?$")


def _group(text):
    """An entire label may hold several turns. No gaps, prefixes or comments."""
    start = first = 0
    moves = []
    while start < len(text):
        pair = PAIR.match(text, start)
        if not pair or (pair[2] and pair[4]):
            return None
        ply = 2 * int(pair[1]) - int(not pair[2])
        if not moves:
            first = ply
        elif ply != first + len(moves):
            return None
        moves.append(pair[3])
        if pair[4]:
            moves.append(pair[4])
        start = pair.end() + 1
    return first, moves


def history(lines):
    """Return a complete score starting at move one, or None if it is unclear.

    The caller selects the live panel and checks whether play can continue.
    Reject explicit results. A final # is preserved as part of the SAN.
    Only numbered notation and adjacent move cells contribute to the result.
    """
    if isinstance(lines, (str, bytes, Mapping, Set)):
        return None
    try:
        lines = iter(lines)
    except TypeError:
        return None
    cells = []
    size = 0
    ended = False
    for raw in lines:
        if len(cells) >= 1024 or not isinstance(raw, str) or len(raw) > 8192:
            return None
        size += len(raw)
        if size > 32768:
            return None
        text = " ".join(raw.split())
        if FINISHED.match(text) or CLIPPED.match(text):
            return None
        # A PGN * leaves the result open, but no move can follow it.
        if ended and (INDEX.fullmatch(text) or NUMBERED.match(text) or CELL.match(text)):
            return None
        if text == "*" or text.endswith(" *") and (NUMBERED.match(text) or CELL.fullmatch(text[:-2])):
            text, ended = text[:-1].rstrip(), True
        cells.append(text)

    moves, section, lengths = {}, set(), set()
    minimum = i = 0
    previous, split = 0, False
    while i < len(cells):
        text = cells[i]
        i += 1
        if index := INDEX.fullmatch(text):
            # Never infer the last move from a third square, or the start
            # of a game from a single rank label next to a square.
            first = 2 * int(index[1]) - int(index[2] != "...")
            if split and first == 1:
                # Another capture of the table must stand on its own.
                lengths.add(len(section))
                section.clear()
                previous = 0
            if (split or not index[2]) and first != previous + 1:
                return None
            group = []
            while i < len(cells) and (move := CELL.fullmatch(cells[i])):
                group.append(move[1])
                if len(group) > (1 if index[2] == "..." else 2):
                    return None
                i += 1
            if not group:
                return None
            if not index[2] and not previous:
                following = INDEX.fullmatch(cells[i]) if i < len(cells) else None
                if len(group) != 2 or not following or following[1] != "2":
                    return None
            split = True
        elif NUMBERED.match(text):
            parsed = _group(text)
            if not parsed:
                return None
            first, group = parsed
            split = False
        else:
            if CELL.match(text) or COORDINATES.match(text) or re.fullmatch(r"[a-h][1-8]", text):
                return None
            if counter := COUNTER.match(text):
                minimum = max(minimum, 2 * int(counter[1]) - 2)
            # A separate list may confirm the same position but cannot
            # supply moves missing from the first game.
            if section and (text or split):
                lengths.add(len(section))
                section.clear()
            previous, split = 0, False
            continue
        for ply, move in enumerate(group, first):
            if ply > 512 or moves.setdefault(ply, move) != move:
                return None
            section.add(ply)
            previous = ply

    if section:
        lengths.add(len(section))
    covered = max(moves, default=0)
    if not covered or lengths != {covered} or covered < minimum:
        return None
    if any(move.endswith("#") and ply != covered for ply, move in moves.items()):
        return None
    return " ".join(f"{(ply + 1) // 2}.{moves[ply]}" + (" " + moves[ply + 1] if ply < covered else "")
                    for ply in range(1, covered + 1, 2))


def answer(reply, streamed):
    """One unambiguous suggestion, never a step to dispatch."""
    import json

    def unique(pairs):
        if len(pairs) != 2:
            raise ValueError
        return dict(pairs)

    if not isinstance(reply, dict):
        return None
    raw = [s for s in (streamed, reply.get("text"), reply.get("final")) if s]
    if not raw or any(not isinstance(s, str) or len(s) > 256 or s.strip() != raw[0].strip() for s in raw):
        return None
    try:
        item = json.loads(raw[0], object_pairs_hook=unique)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(item, dict) or set(item) != {"do", "say"} or item["do"] != "answer":
        return None
    move = item["say"]
    if not isinstance(move, str) or not re.fullmatch(r"[a-h][1-8][a-h][1-8][qrbn]?", move) or move[:2] == move[2:4]:
        return None
    if len(move) == 5 and move[1] + move[3] not in ("78", "21"):
        return None
    return move
