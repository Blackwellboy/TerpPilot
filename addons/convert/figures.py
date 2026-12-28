"""Numbers as they are said and written: "250", "2,000", "two and a half", "1 1/2", "three quarters of a", "minus forty". Exact, or nothing."""
import re
from fractions import Fraction as F

ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SCALE = dict(thousand=10**3, million=10**6, billion=10**9, trillion=10**12)
PART = {w + s: n for w, n in dict(half=2, third=3, quarter=4, fourth=4, fifth=5, sixth=6, eighth=8, tenth=10, sixteenth=16).items() for s in ("", "s")} | {"halves": 2}
DIGITS = re.compile(r"(?:[0-9]{1,15}(?:\.[0-9]{1,12})?|\.[0-9]{1,12})")
SLASH = re.compile(r"([0-9]{1,4})/([0-9]{1,4})")
MOST = 10**15                   # more than this is no question about a kitchen or a road


def below(words):
    """Up to 999, and "twelve hundred", and "three fifty" as an oven has it."""
    if "hundred" in words:
        at = words.index("hundred")
        front, rest = words[:at], words[at + 1:]
        n = 1 if front == ["a"] else ONES.get(front[0]) if len(front) == 1 else None
        rest = rest[1:] if rest[:1] == ["and"] and len(rest) > 1 else rest
        more = None if "hundred" in rest else below(rest) if rest else 0
        return 100 * n + more if n and more is not None and more < 100 else None
    if len(words) == 1:
        return ONES.get(words[0], TENS.get(words[0]))
    if len(words) == 2 and words[0] in TENS and 0 < ONES.get(words[1], 0) < 10:
        return TENS[words[0]] + ONES[words[1]]
    if len(words) == 3 and words[1] in ("oh", "o"):              # "one oh one" is 101
        words = [words[0], "hundred", words[2]] if 0 < ONES.get(words[2], 0) < 10 else []
        return below(words) if words else None
    if len(words) in (2, 3) and 0 < ONES.get(words[0], 0) < 10 and words[1] in TENS and (rest := below(words[1:])) is not None:
        return 100 * ONES[words[0]] + rest
    return None


def whole(words):
    """"Two thousand five hundred and twelve"."""
    total, last = 0, 10**15
    while words:
        at = next((i for i, w in enumerate(words) if w in SCALE), None)
        if at is None:
            words = words[1:] if total and words[0] == "and" else words
            n = below(words)
            return total + n if n is not None and n < last else None
        n = 1 if words[:at] == ["a"] else below(words[:at])
        if not n or SCALE[words[at]] >= last:
            return None
        last = SCALE[words[at]]
        total, words = total + n * last, words[at + 1:]
    return total


def cardinal(words):
    """Without a fraction in words: digits with a scale behind them, or words with a point in them."""
    if not words:
        return None
    if DIGITS.fullmatch(words[0]):
        n = F(words[0])
        for w in words[1:]:
            if w not in SCALE and w != "hundred":
                return None
            n *= SCALE.get(w, 100)
        return n if len(words) < 3 else None
    if "point" in words:
        at = words.index("point")
        front, rest = whole(words[:at]) if at else 0, ["zero" if w in ("oh", "o") else w for w in words[at + 1:]]
        if front is None or not 0 < len(rest) < 13 or any(ONES.get(w, 10) > 9 for w in rest):
            return None
        return front + F(int("".join(str(ONES[w]) for w in rest)), 10 ** len(rest))
    return F(1) if words in (["a"], ["an"]) else None if (n := whole(words)) is None else F(n)


def fraction(words):
    """"Half a", "a quarter of a", "three quarters", "1/2"."""
    words = words[:-1] if words[-1:] in (["a"], ["an"]) and len(words) > 1 else words
    words = words[:-1] if words[-1:] == ["of"] else words
    if len(words) == 1 and (m := SLASH.fullmatch(words[0])):
        return F(int(m[1]), int(m[2])) if int(m[2]) else None
    if words and words[-1] in PART:
        n = cardinal(words[:-1]) if len(words) > 1 else F(1)
        return n / PART[words[-1]] if n and n.denominator == 1 and n < 100 else None
    return None


def number(words):
    """All of the words as one number, or None. Nothing is left over and nothing is guessed."""
    if not 0 < len(words) < 16:
        return None
    if words[0] in ("minus", "negative"):
        n = number(words[1:]) if words[1:2] not in (["minus"], ["negative"]) else None
        return None if n is None else -n
    if len(words) > 1 and words[0] in ("a", "an") and DIGITS.fullmatch(words[1]):       # "a 5k", "a 9 inch tin"
        words = words[1:]
    n = cardinal(words)
    if n is None:
        n = fraction(words)
    if n is None and len(words) == 2 and words[0].isdigit() and SLASH.fullmatch(words[1]):          # 1 1/2
        more = fraction(words[1:])
        n = F(words[0]) + more if DIGITS.fullmatch(words[0]) and more is not None and more < 1 else None
    if n is None and "and" in words:            # two and a half
        at = len(words) - 1 - words[::-1].index("and")
        front, more = cardinal(words[:at]), fraction(words[at + 1:])
        n = front + more if front is not None and front.denominator == 1 and more is not None and more < 1 else None
    return n if n is not None and n <= MOST else None


# ---- the way back: how a number is told -----------------------------------------
def rounded(n, places):
    """Half goes up, as people do it, and not to the even neighbour as Python does."""
    return F((abs(n) * 10**places + F(1, 2)) // 1, 10**places) * (-1 if n < 0 else 1)


def digits(n, places):
    """With commas, and without the zeros behind: 1,234.5"""
    whole, rest = divmod(int(abs(n) * 10**places), 10**places)
    tail = f"{rest:0{places}d}".rstrip("0") if places else ""
    return ("minus " if n < 0 else "") + f"{whole:,}" + (f".{tail}" if tail else "")


def given(n):
    """What the user said comes back as they said it, never rounded: 2.5, 1/3, 1 and 1/3. The voice reads 1/3 as "one third", and has no words for 1/7."""
    for places in range(13):
        if (n * 10**places).denominator == 1:
            return digits(n, places)
    whole, rest = divmod(abs(n), 1)
    return ("minus " if n < 0 else "") + (f"{int(whole):,} and " if whole else "") + f"{rest.numerator}{'/' if rest.denominator == 3 else ' over '}{rest.denominator}"


def told(n, places=None, exact=False):
    """A result as one would say it: about three figures, all of a whole number, and no row of zeros."""
    size = abs(n)
    if places is None and n and n.denominator == 1 and (exact or size < 10**9):
        return digits(n, 0)
    if places is None and size >= 10**6 or size >= 10**15:
        for word, scale in reversed(SCALE.items()):
            if scale <= size < 1000 * scale:
                return f"{told(n / scale)} {word}" if size < F("999.95") * scale else told(rounded(n / scale, 0) * scale)
        return power(n)
    if places is None:
        if 0 < size < F(1, 10000):
            return power(n)
        places = 0 if size >= 1000 else 1 if size >= 10 else 2 if size >= 1 or not n else 3
        while size and size < F(1, 10) and size * 10**(places - 2) < 1:
            places += 1
    return digits(rounded(n, places), places)


def power(n):
    """Too large or too small to be said in full."""
    size, up = abs(n), 0
    while size >= 10:
        size, up = size / 10, up + 1
    while size < 1:
        size, up = size * 10, up - 1
    return f"{'minus ' * (n < 0)}{digits(rounded(size, 2), 2)} times 10 to the {'minus ' * (up < 0)}{abs(up)}"
