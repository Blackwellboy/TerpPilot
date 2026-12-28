"""Port numbers the way people say them: "three thousand", "eighty eighty", "five one seven three", "fifty four thirty two", "3 thousand"."""
import re

UNITS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine".split())} | dict(oh=0, o=0, nought=0)
TEENS = {w: n for n, w in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)} | dict(fourty=40)
ALIKE = {"to": "two", "too": "two", "for": "four", "won": "one", "ate": "eight"}      # only in the middle of a row of digits, see port


def small(tokens):
    """0 to 99: "five", "seventeen", "eighty", "eighty eight", "27"."""
    if len(tokens) == 1:
        t = tokens[0]
        return int(t) if re.fullmatch(r"[0-9]{1,2}", t) else next((d[t] for d in (UNITS, TEENS, TENS) if t in d), None)
    if len(tokens) == 2 and tokens[0] in TENS and digit(tokens[1]):
        return TENS[tokens[0]] + digit(tokens[1])
    return None


def digit(t):
    """1 to 9, or nothing."""
    return UNITS.get(t) or (int(t) if re.fullmatch(r"[1-9]", t) else 0)


def hundreds(tokens, most):
    """ "four hundred and forty three", and also "fifty four hundred thirty two" when most allows it."""
    if "hundred" not in tokens:
        return int(tokens[0]) if len(tokens) == 1 and re.fullmatch(r"[1-9][0-9]{2}", tokens[0]) else small(tokens)
    at = tokens.index("hundred")
    many, rest = small(tokens[:at]), tokens[at + 1:]
    rest = rest[1:] if rest[:1] == ["and"] and len(rest) > 1 else rest
    left = small(rest) if rest else 0
    return many * 100 + left if many and many < most and left is not None else None


def row(tokens):
    """Said piece by piece: each piece is written behind the one before it."""
    out, n = "", 0
    while n < len(tokens):
        t = tokens[n]
        if t in ("double", "triple") and n + 1 < len(tokens) and tokens[n + 1] in UNITS:
            out, n = out + str(UNITS[tokens[n + 1]]) * (2 if t == "double" else 3), n + 2
        elif t in TENS and n + 1 < len(tokens) and digit(tokens[n + 1]):
            out, n = out + str(small(tokens[n:n + 2])), n + 2
        elif re.fullmatch(r"[0-9]+", t):
            out, n = out + t, n + 1
        elif (v := small([t])) is not None:
            out, n = out + str(v), n + 1
        else:
            return None
    return int(out) if out and out[0] != "0" and len(out) < 6 else None


def port(said):
    """The number that was said, or None when it is none that a port can have. Never a guess."""
    if isinstance(said, bool) or said is None:
        return None
    if isinstance(said, (int, float)):
        return int(said) if 0 < said < 65536 and said == int(said) else None
    if isinstance(said, (list, tuple)) and len(said) != 1:
        return None                             # two ports are not one long number
    text = str(said)[:80].casefold().strip(" .,!?")
    if "." in text or text.startswith("-"):
        return None                             # neither 30.5 nor -5
    if re.search(r"(?:\b[2-9]0|ty)[ -]+[1-9][0-9]{2}\b", text):
        return None                             # "fifty 173": was it 50173, or "fifty one, seventy three"? Both sound the same
    tokens = re.findall(r"[a-z]+|[0-9]+", text)
    while tokens[:1] and tokens[0] in ("port", "number", "localhost"):
        tokens = tokens[1:]
    if not tokens or len(tokens) > 9 or len(tokens) > 1 and any(re.fullmatch("[0-9]{4,}", t) for t in tokens):       # "3000 1" may be 3001 or two numbers, but not 30001
        return None
    if sum(t in ALIKE for t in tokens) == 1 and tokens[0] not in ALIKE and len(tokens) in (4, 5) and all(t in UNITS or t in ALIKE or re.fullmatch("[0-9]", t) for t in tokens):
        tokens = [ALIKE.get(t, t) for t in tokens]          # "five one for three"
    if "thousand" in tokens:
        at = tokens.index("thousand")
        rest = tokens[at + 1:]
        while len(rest) > 1 and rest[0] in ("and", "oh", "o", "zero"):      # "three thousand and one", "three thousand oh one"
            rest = rest[1:]
        many, left = 1 if tokens[:at] == ["a"] else small(tokens[:at]), hundreds(rest, 10) if rest else 0
        n = many * 1000 + left if many and left is not None else None
    else:
        n = hundreds(tokens, 100) if "hundred" in tokens else row(tokens)
    return n if n and n < 65536 else None
