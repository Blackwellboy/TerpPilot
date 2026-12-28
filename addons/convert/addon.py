"""Converts units by arithmetic instead of asking a model: "how many ounces is 250 grams", "350 F in Celsius", "5 foot 11 in centimetres".

quick() takes a sentence only when every word of it is understood, and hands on the words as they were said. serve() reads them again with the same code, so what the
planner writes goes the same way. Where a word has more than one meaning (gallon, cup, ton, ounce) the answer says which it took, and what the others give.
"""
import re

from .figures import given, number, rounded, told
from .units import ALONE, CALENDAR, PARTS, UNITS, at, fits

LONG = 160                      # letters: nobody asks for a conversion in more
SIGNS = {"½": " 1/2 ", "¼": " 1/4 ", "¾": " 3/4 ", "⅓": " 1/3 ", "⅔": " 2/3 ", "⅛": " 1/8 ", "⅜": " 3/8 ", "⅝": " 5/8 ", "⅞": " 7/8 ", "²": "2", "³": "3", "’": "'", "′": "'", "‘": "'", "″": '"', "”": '"', "“": '"',
         "°": " degrees ", "º": " degrees ", "℃": " degrees c ", "℉": " degrees f ", "µ": "u", "μ": "u", "−": "-", "\u00a0": " ", "\u202f": " "}
BITS = dict(k="kilo", m="mega", g="giga", t="tera")
MONEY = re.compile(r"[$£€¥]|\b(?:dollars?|euros?|usd|eur|gbp|yen|rupees?|pesos?|francs?|bitcoins?|sterling|bucks|quid|cents?)\b")
LEAD = re.compile(r"^(?:(?:hey|hi|ok|okay|so|and|um|uh|er|now|well|oh|please|quick question|terp ?pilot|terp|(?:can|could|would|will) you(?: please)?|(?:please )?tell me|do you know|i(?:'d like| want| need) to know|also|just|quickly) )+")
TRAIL = re.compile(r"(?: (?:please|thanks|thank you|terp ?pilot|terp|for me|roughly|approximately|exactly|again))+$")
WHAT = re.compile(r"(?:what(?:'s| is| are|s)|how (?:much|far|long|tall|high|deep|wide|big|heavy|hot|cold|warm|fast) (?:is|are)) ")
EVERY = re.compile(r"(?:are there in|is there in|there are in|are in|is in|make up|goes? into|go in|equals?|makes?|is|are|in|to) ")
HARD = {"length", "weight", "temperature", "data"}          # two of these are never the same question in disguise. "How many hours is 200 miles" is one
ANSWERS = {"weight": "how heavy something is", "length": "how long something is", "temperature": "how warm it is", "area": "how large a surface is", "volume": "how much space something takes",
           "speed": "how fast something is", "time": "how long something lasts", "data": "how large a file is", "data rate": "how fast data comes", "pressure": "pressure", "energy": "energy", "power": "power",
           "fuel use": "how much a car uses"}


class Unsure(RuntimeError):
    """What was not understood, in a sentence for the user."""


def words(text):
    """The words in one way of writing: "5'11\\"" is 5 foot 11 inches, "100km/h" is 100 km per h. What is no part of a conversion stays, and then nothing fits."""
    text = re.sub(r"\b([KMGTkmgt])B(?:ps|/s)\b", lambda m: f" {BITS[m[1].lower()]}bytes per second ", text)       # here the capital letter is all there is
    text = re.sub(r"(?<![A-Za-z])([KMGTkmgt])(?:b|bit)(?:ps|/s)\b", lambda m: f" {BITS[m[1].lower()]}bits per second ", text)
    text = re.sub(r"(?<![A-Za-z])([KMGT])b\b", r"\1?b", text)      # Mb is a megabit to one and a megabyte to the next
    text = "".join(SIGNS.get(c, c) for c in text).casefold()
    text = re.sub(r"\bu\.? ?([sk])\.(?=\s|$)|\bu\.([sk])\b", lambda m: "u" + (m[1] or m[2]), text)
    text = re.sub(r"([0-9])\s*'\s*([0-9.]+)\s*(?:\"|''|(?=\s|$))", r"\1 foot \2 inches ", text)
    text = re.sub(r"([0-9])\s*(?:\"|'')", r"\1 inches ", re.sub(r"([0-9])\s*'(?!')(?=\s|$|[?.!])", r"\1 foot ", text))
    text = re.sub(r"(?<![0-9,.])([0-9]{1,3}(?:,[0-9]{3})+)(?![0-9]|,[0-9])", lambda m: m[1].replace(",", ""), text)
    text = re.sub(r"(?<=[a-z]),(?=\s|$)|(?<=[0-9]),(?= [a-z])|(?<=[a-z])\.(?=\s|$)|[.?!]+\s*$", " ", text)
    text = re.sub(r"(^|\s)-(?=[0-9.])", r"\1minus ", text)
    text = re.sub(r"(?<![0-9.])(?:([0-9]+) )?\bpoint (?=[0-9]+(?![0-9.]| [0-9]))", r"\1.", text)       # "98 point 6"
    text = re.sub(r"(?<=[0-9])-?(?=[a-z])|(?<=[a-z])-(?=[a-z])", " ", text)
    text = re.sub(r"\b(mm|cm|km|m|ft|in|yd|mi)\^?([23])(?![0-9a-z])", lambda m: f"{'square' if m[2] == '2' else 'cubic'} {m[1]}", text)
    return re.sub(r"(?<=[a-z]) ?/ ?(?=[a-z0-9])", " per ", text).split()


def quantity(tokens, bare=False):
    """"5 foot 11": [(number, what the unit can mean), ...]. bare: may "gallon" be one gallon? None when a word is left over."""
    out, i, start = [], 0, 0
    while i < len(tokens):
        found = at(tokens, i)
        if not found:
            i += 1
            continue
        said = tokens[start:i]
        said = said[1:] if out and said[:1] == ["and"] else said
        n = number(said) if said else 1 if bare and not out else None
        if n is None or len(out) > 2 or out and n < 0:
            return None
        out.append((n, found[1]))
        i = start = i + found[0]
        if tokens[i:i + 1] == ["and"] and (more := number(tokens[i + 1:])) is not None and 0 < more < 1:        # "a mile and a half"
            return out[:-1] + [(n + more, found[1])]
    rest = tokens[start:]
    if rest and len(out) == 1 and out[0][0] >= 0 and (key := out[0][1][0].get("")) in ("ft", "st"):         # "5 foot 11", "12 stone 6"
        small = PARTS[key]
        n = number(rest)
        ok = n is not None and 0 <= n < UNITS[key].factor / UNITS[small].factor and rest[0] not in ("a", "an")
        return out + [(n, [{"": small}])] if ok else None
    return out if out and not rest else None


def wanted(tokens):
    """The unit wanted, or two that go together: "feet and inches". None when a word is left over."""
    found = at(tokens)
    if found and found[0] == len(tokens):
        return [found[1]]
    if found and tokens[found[0]:found[0] + 1] == ["and"] and (small := at(tokens, found[0] + 1)) and found[0] + 1 + small[0] == len(tokens):
        if any(PARTS.get(k) == s for a in found[1] for k in a.values() for b in small[1] for s in b.values()):
            return [found[1], small[1]]
    return None


def asked(tokens):
    """(how many of what, in what), as two lists of words, or None. Every word has to have its place."""
    if tokens[:2] == ["how", "many"]:
        for i in range(len(tokens) - 1, 2, -1):
            m = wanted(tokens[2:i]) and EVERY.match(" ".join(tokens[i:]))
            if m and quantity(rest := " ".join(tokens[i:])[m.end():].split(), True):
                return rest, tokens[2:i]
        return None
    said = " ".join(tokens)
    order = said.startswith("convert ")
    said = said[8:] if order else WHAT.sub("", said, count=1)
    tokens = said.split()
    for i in range(1, len(tokens) - 1):
        if tokens[i] in ("in", "to", "into", "as", "is", "equals"):
            to = tokens[i + 1:]
            if tokens[i] in ("is", "equals"):
                if to[:2] != ["how", "many"]:
                    continue
                to = to[2:]
            if wanted(to) and quantity(tokens[:i]):
                return tokens[:i], to
    return None


def dims(means):
    return [UNITS[next(iter(m.values()))].dim for m in means]


def name(key, n):
    return UNITS[key].one if n == "1" else UNITS[key].many


def has(n, key):
    """What was said, with its unit. A third is of one cup, not of "cups"."""
    return f"{given(n)} {UNITS[key].one if 0 < n <= 1 else UNITS[key].many}"


def listed(some, last=" and "):
    return ", ".join(some[:-1]) + last + some[-1] if len(some) > 1 else some[0]


def split(n, key, small):
    """5.91 feet as 5 feet 10.9 inches, rounded once and before it is taken apart, so there is never a 12 in it."""
    every = UNITS[key].factor / UNITS[small].factor
    big, rest = divmod(rounded(abs(n) * every, 1), every)
    out = [f"{told(x)} {name(k, told(x))}" for x, k in ((big, key), (rest, small)) if x] or [f"0 {name(key, '0')}"]
    return "minus " * (n < 0) + " ".join(out), bool(big and rest)


def convert(what, to):
    """The whole answer as a sentence. what, to: words."""
    given_, want = quantity(what, True), wanted(to)
    if not given_ or not want:
        lost = " ".join(what if not given_ else to)
        raise Unsure(f"I do not understand \"{lost[:60]}\" as {'an amount with a unit' if not given_ else 'a unit'}")
    if to in (["degrees"], ["degree"]) and what[-1] == to[0] or "K" in [k for m in want[0] for k in m.values()] and {"degrees", "degree"} & {what[-1]}:
        raise Unsure("Are those degrees Fahrenheit or Celsius?")
    rows = fits([m for _, m in given_] + [want[0]])
    if not rows:
        return never(given_[0][1], want[0], len(given_))
    amounts = [n for n, _ in given_]
    first = UNITS[rows[0][0]]
    if len(amounts) > 1 and (first.dim in ("temperature", "fuel use") or any(UNITS[a].factor <= UNITS[b].factor for a, b in zip(rows[0], rows[0][1:-1]))):
        raise Unsure(f"I do not understand \"{' '.join(what)[:60]}\" as one amount")
    out = []                                    # one row for each meaning: what there is, the exact result, the unit
    for *have, key in rows:
        base = 0
        for n, k in zip(amounts, have):
            if n <= 0 and first.dim == "fuel use":
                return "A car that uses nothing, or less than that, has no other number for it."
            if n < 0 and first.dim not in ("temperature", "length", "time", "energy", "power"):
                raise Unsure(f"{ANSWERS[first.dim].capitalize()} cannot be less than nothing")
            base += UNITS[k].base(n)
        if first.dim == "temperature" and base < 0:
            return f"Nothing is that cold: absolute zero is {told(UNITS[have[0]].of(0), 2)} {UNITS[have[0]].many}."
        out.append((" ".join(has(n, k) for n, k in zip(amounts, have)), UNITS[key].of(base), key))
    return answer(out, rows, amounts, want)


def result(n, key, fine=False):
    """(the number, with its unit). fine: a temperature to two places, because kelvin and Celsius lie 273.15 apart."""
    dim = UNITS[key].dim
    n = told(n, 1 + fine if dim == "temperature" else None, dim == "data")
    n = "0" if n == "minus 0" else n
    return n, f"{n} {name(key, n)}"


def answer(out, rows, amounts, want):
    have, n, key = out[0]
    if len(want) == 2:
        small = next(k for m in want[1] for k in m.values() if k == PARTS.get(key))
        return " ".join(f"{have} is {split(n, key, small)[0]}." for have, n, key in out)
    if len(out) == 1:
        said = f"{have}{' by weight' * (rows[0][0] == 'oz' and len(amounts) == 1)} is {result(n, key, 'K' in rows[0])[1]}"
        if key in ALONE and n.denominator != 1 and 1 <= abs(n) < (10 if key == "ft" else 1000) and not CALENDAR & set(rows[0]):
            both, whole = split(n, key, PARTS[key])
            if whole:                           # never "11 stone, or 11 stone 0.3 pounds"
                said = f"{said}, or {both}" if "." in result(n, key)[0] else f"{have} is {both}"
        return said + "." + calendar(rows[0], amounts)
    if UNITS[key].dim == "data":                # MB as the maker of the disk has it, and as Windows writes it
        some = [result(n, key) for _, n, key in out]
        return f"{have} is {some[0][1]}" + (f", or {some[1][0]} the way Windows counts." if some[0][0] != some[1][0] else ".")
    kinds = [k.split()[0] if k.split()[0] in ("US", "imperial", "metric") else "" for k in (UNITS[r[0]].many for r in rows)]
    if all(kinds) and len({n for _, n, _ in out}) == 1 and rows[0][0] != rows[1][0] and rows[0][-1] != rows[1][-1]:
        bare = lambda text: re.sub(r"\b(?:US|imperial|metric) ", "", text)
        return f"{bare(have)} is {bare(result(n, key)[1])}, {listed(kinds)} alike."
    if len({have for have, *_ in out}) == 1:
        return f"{have} is {listed([result(n, k)[1] for _, n, k in out], ' or ')}."
    same = len({k for *_, k in out}) == 1       # then the unit is said once
    return " ".join([f"{have} is {result(n, key)[1]}."] + [f"{h} is {result(m, k)[0 if same else 1]}." for h, m, k in out[1:]])


def calendar(keys, amounts):
    """Years and months are not all equally long: say what was taken for one."""
    if not CALENDAR & set(keys) or not set(keys) - CALENDAR:
        return ""
    if "month" in keys:
        return " That is for months of average length."
    return " A leap year has one more." if keys == ("year", "day") and amounts == [1] else " A year is counted as 365 days."


def never(a, b, many):
    """Kilos to miles."""
    x, y = dims(a)[0], dims(b)[0]
    one, two = (UNITS[next(iter(m[0].values()))].many for m in (a, b))
    one, two = (re.sub(r"^(?:US|food) ", "", w) for w in (one, two))
    if {x, y} == {"weight", "volume"}:
        return f"That depends on what is measured: {one} say {ANSWERS[x]}, {two} {ANSWERS[y]}."
    return f"That cannot be converted: {one} say {ANSWERS[x]}, {two} {ANSWERS[y]}."


class Addon:
    DO, WHOLE = {"convert"}, True               # WHOLE: "2.5" and "-40" lose their marks otherwise
    PROMPT = """
    You can convert units exactly, whenever an amount in one unit is wanted in another. Do not work it out yourself:
    {"do":"convert","what":"5 ft 11 in","to":"cm"}      what: the amount with its unit, "350 F" or "2 1/2 cups". to: one unit, or "feet and inches". The answer is told to the user by itself.
    It knows length, weight, volume, temperature, speed, area, fuel use (mpg, "l/100km"), data, pressure, energy, power and time.
    Write "US", "imperial" or "metric" before gallon, cup, pint, fluid ounce, ton or mpg only when the user said which. Without it the answer gives them all.
    Not for money, for files, or for cups of something in grams: that depends on what it is.
    """

    def __init__(self, host):
        self.host = host

    def serve(self, step, window):
        what, to = str(step.get("what") or "").strip(), str(step.get("to") or "").strip()
        if not what or not to:
            raise Unsure("I need an amount with its unit, and the unit you want")
        if len(what) > LONG or len(to) > LONG:
            raise Unsure("That is too long for one conversion")
        if MONEY.search(f"{what} {to}".casefold()):
            raise Unsure("I convert units, not money: rates change all day")
        return convert(words(what), words(to))

    def quick(self, text, window):
        if len(text) > LONG or not re.search(r"(?i)\b(?:how many|in|to|into|as)\b", text):
            return None
        tokens = TRAIL.sub("", LEAD.sub("", " ".join(words(text)), count=1)).split()
        parts = asked(tokens)
        if not parts:
            return None
        what, to = parts
        amount, want = quantity(what, True), wanted(to)
        rows = fits([m for _, m in amount] + [want[0]])
        if not rows:
            a, b = dims(amount[0][1])[0], dims(want[0])[0]
            if min(len(what[-1]), len(to[-1])) < 2 or "degrees" in to or tokens[0] != "convert" and not {a, b} <= HARD:
                return None                     # "how many hours is 200 miles" is a fair question, only not one for this
        try:
            convert(what, to)
        except Unsure:
            return None
        step, last = dict(do="convert", what=" ".join(what), to=" ".join(to)), amount[-1]
        ends = last if tokens[:2] == ["how", "many"] else (99, want[-1])           # what was said last may go on: "5 foot" with "11", "a mile" with "and a half", "in feet" with "and inches"
        return dict(step, more=True) if next(iter(ends[1][0].values())) in PARTS or ends[0] < 13 or not rows else step

    def way_back(self, step):
        """It only looks, so "undo that" is about what was done before it."""
        return {}

    def told(self, step):
        return f"Converted {step.get('what', '')} to {step.get('to', '')}"
