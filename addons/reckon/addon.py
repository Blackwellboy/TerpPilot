"""Sums, percentages, units and the time elsewhere, at once. It takes a sentence only when all of it is one of these; everything else is for the brain."""
import re
from fractions import Fraction as F
from math import isqrt

from . import clock

# ---- numbers as they are said -------------------------------------------------
ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SCALES = dict(thousand=10 ** 3, million=10 ** 6, billion=10 ** 9)
DIGITS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+")
MOST = 10 ** 15


def hundreds(w, i):
    """The number below a thousand (or "twelve hundred") that begins at word i, and where it ends. Or nothing."""
    def small(i):
        if w[i] in TENS:
            unit = ONES.get(w[i + 1], 0)
            return (TENS[w[i]] + unit, i + 2) if 0 < unit < 10 else (TENS[w[i]], i + 1)
        return (ONES[w[i]], i + 1) if w[i] in ONES else None
    if w[i] == "a" and w[i + 1] in ("hundred", *SCALES):
        got = 1, i + 1
    else:
        got = small(i)
    if got and w[got[1]] == "hundred" and 0 < got[0] < 20:
        n, i = 100 * got[0], got[1] + 1
        more = small(i + (w[i] == "and"))
        return (n + more[0], more[1]) if more and more[0] else (n, i)
    return got


def spoken(w, i):
    got = hundreds(w, i)
    if not got:
        return None
    (n, i), total, last = got, 0, MOST
    while w[i] in SCALES and SCALES[w[i]] < last:
        last, i = SCALES[w[i]], i + 1
        total, n = total + n * last, 0
        more = hundreds(w, i + (w[i] == "and"))
        if not more or more[0] >= last or not more[0]:
            break
        n, i = more
    n += total
    if w[i] == "point" and ONES.get(w[i + 1], 10) < 10:
        i, part = i + 1, ""
        while ONES.get(w[i], 10) < 10:
            part, i = part + str(ONES[w[i]]), i + 1
        n = F(f"{n}.{part}")
    return F(n), i


def figures(text):
    """The text with every number in figures: "two hundred and forty" is 240, "2.5 million" 2500000, "three and a half" 3.5."""
    w, out, i = text.split() + [""] * 4, [], 0
    while i < len(w) - 4:
        got = (F(w[i].replace(",", "")), i + 1) if DIGITS.fullmatch(w[i]) else spoken(w, i)
        if not got:
            out.append(w[i])
            i += 1
            continue
        (n, end), was = got, w[i]
        if w[end] in SCALES and (n.denominator != 1 or DIGITS.fullmatch(was)):
            n, end = n * SCALES[w[end]], end + 1
        if w[end:end + 2] == ["and", "a"] and w[end + 2] in ("half", "quarter"):
            n, end = n + (F(1, 2) if w[end + 2] == "half" else F(1, 4)), end + 3
        out.append(exact(n) or was)
        i = end
    return " ".join(out)


def exact(n):
    """It in figures, or nothing if they never end."""
    for places in range(13):
        if (n * 10 ** places).denominator == 1:
            whole = str(abs(n.numerator * 10 ** places // n.denominator)).zfill(places + 1)
            return "-" * (n < 0) + (whole[:-places] + "." + whole[-places:] if places else whole)
    return ""


# ---- how an answer is said ----------------------------------------------------
def nice(n, places=4, small=True):
    """The number to be said, and whether it was rounded. Small ones keep three figures that count."""
    if small and abs(n) < 1 and n and round(n, places) != n:
        while places < 12 and abs(n) * 10 ** places < 100:
            places += 1
    r = F((abs(n) * 10 ** places * 2 + 1) // 2, 10 ** places) * (-1 if n < 0 else 1)          # a half goes up, as with money. Python's own round goes to the even one
    whole, _, part = exact(abs(r)).partition(".")
    return "minus " * (r < 0) + f"{int(whole):,}" + ("." + part if part else ""), r != n


def paid(n, cash=""):
    """An amount: 12.80 dollars and not 12.8."""
    text, rough = nice(n, 2 if cash else 4, not cash or abs(n) < F(1, 200))          # 24 cents and not 24.5
    return (re.sub(r"\.(\d)$", r".\g<1>0", text) + " " + cash if cash else text), rough


def answer(what, n, unit="", places=4):
    if abs(n) >= MOST:
        return None
    text, rough = paid(n, unit) if unit in ("dollars", "euros", "pounds") and places == 4 else nice(n, places)
    return f"{what} is {'about ' * rough}{text}{' ' + unit if unit and places != 4 else ''}."


# ---- units ----------------------------------------------------------------------
UNITS = {}
for kind, size, one, many, short in (
        ("length", "0.001", "millimeter", "millimeters", "mm"), ("length", "0.01", "centimeter", "centimeters", "cm"), ("length", "1", "meter", "meters", "m"), ("length", "1000", "kilometer", "kilometers", "km|kilometre|k"),
        ("length", "0.0254", "inch", "inches", ""), ("length", "0.3048", "foot", "feet", "ft"), ("length", "0.9144", "yard", "yards", "yd"), ("length", "1609.344", "mile", "miles", ""), ("length", "1852", "nautical mile", "nautical miles", ""),
        ("weight", "0.001", "milligram", "milligrams", "mg"), ("weight", "1", "gram", "grams", "g"), ("weight", "1000", "kilogram", "kilograms", "kg|kilo|kilos|kgs"), ("weight", "1000000", "metric ton", "metric tons", "tonne|tonnes"),
        ("weight", "28.349523125", "ounce", "ounces", "oz"), ("weight", "453.59237", "pound", "pounds", "lb|lbs"), ("weight", "6350.29318", "stone", "stone", ""),
        ("volume", "0.001", "milliliter", "milliliters", "ml"), ("volume", "1", "liter", "liters", "l"), ("volume", "3.785411784", "US gallon", "US gallons", "gallon|gallons"), ("volume", "0.946352946", "US quart", "US quarts", "quart|quarts"),
        ("volume", "0.473176473", "US pint", "US pints", "pint|pints"), ("volume", "0.2365882365", "US cup", "US cups", "cup|cups"), ("volume", "0.0295735295625", "US fluid ounce", "US fluid ounces", "fluid ounce|fluid ounces|fl oz"),
        ("volume", "0.01478676478125", "US tablespoon", "US tablespoons", "tablespoon|tablespoons|tbsp"), ("volume", "0.00492892159375", "US teaspoon", "US teaspoons", "teaspoon|teaspoons|tsp"),
        ("speed", "3600", "mile per hour", "miles per hour", "mph|miles an hour"), ("speed", "3600", "kilometer per hour", "kilometers per hour", "kph|kmh|km/h|kilometers an hour"), ("speed", "1", "meter per second", "meters per second", "m/s"), ("speed", "3600", "knot", "knots", ""),
        ("area", "1", "square meter", "square meters", "sqm"), ("area", "1000000", "square kilometer", "square kilometers", ""), ("area", "0.09290304", "square foot", "square feet", "sq ft"), ("area", "2589988.110336", "square mile", "square miles", ""),
        ("area", "4046.8564224", "acre", "acres", ""), ("area", "10000", "hectare", "hectares", ""),
        ("time", "1", "second", "seconds", ""), ("time", "60", "minute", "minutes", ""), ("time", "3600", "hour", "hours", ""), ("time", "86400", "day", "days", ""), ("time", "604800", "week", "weeks", ""),
        ("heat", "1", "degree Celsius", "degrees Celsius", "celsius|centigrade|c"), ("heat", "1", "degree Fahrenheit", "degrees Fahrenheit", "fahrenheit|f"), ("heat", "1", "kelvin", "kelvin", "")):
    size = F(dict(mile="1609.344", kilometer="1000", knot="1852").get(one.split()[0], size)) / 3600 if size == "3600" and kind == "speed" else F(size)
    for name in (one, many, *filter(None, short.split("|"))):
        for x in {name, name.replace("meter", "metre").replace("liter", "litre")}:
            UNITS[x.casefold()] = kind, size, one, many
UNIT = "(?:" + "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True)) + ")"


def turned(n, a, b):
    (kind, size, one, many), (kind2, size2, one2, many2) = UNITS[a], UNITS[b]
    if kind != kind2 or many == many2:
        return None
    if kind == "heat":
        kelvin = lambda t, name: t if name == "kelvin" else t + F("273.15") if "Celsius" in name else (t + F("459.67")) * 5 / 9
        k = kelvin(n, many)
        if k < 0:
            return None                         # colder than there is
        out = k if many2 == "kelvin" else k - F("273.15") if "Celsius" in many2 else k * 9 / 5 - F("459.67")
    elif n < 0:
        return None
    else:
        out = n * size / size2
    text = answer(f"{nice(n)[0]} {one if n == 1 else many}", out, one2 if out == 1 else many2, 1 if kind == "heat" else 2)
    if text and many2 == "feet" and out.denominator != 1 and 1 < out < 9:         # nobody is 5.91 feet tall
        inches = round(out * 12)
        text = text[:-1] + f", or {inches // 12} feet {inches % 12}."
    return text


# ---- the sentences ----------------------------------------------------------------
N = r"(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
CASH = "(?: (dollars?|bucks|euros?|pounds?))?"
OPS = {"plus": "plus", "+": "plus", "minus": "minus", "-": "minus", "times": "times", "multiplied by": "times", "x": "times", "×": "times", "*": "times", "divided by": "divided by", "/": "divided by", "÷": "divided by"}
OP = "(" + "|".join(map(re.escape, sorted(OPS, key=len, reverse=True))) + ")"
POLITE = re.compile(r"(?:(?:hey|hi|okay|ok|so|um|uh|and|now|please|quickly|terppilot|terp pilot|terp|can you|could you|can you tell me|could you tell me|tell me|do you know) )+")
ASKS = re.compile(r"(?:what's|whats|what is|what are|how much is|how much are|calculate|compute|work out|convert) ")
TAIL = re.compile(r"(?: (?:equal to|equals|equal|please|thanks|thank you|right now|now))+$")
CHAIN = re.compile(rf"{N}(?: {OP} {N})+")
LINK = re.compile(rf" {OP} {N}")
OF = re.compile(rf"(?:an? )?{N} percent (of|off|tip on|tip for) (?:an? )?{N}{CASH}(?: bill)?")
MORE = re.compile(rf"{N}{CASH} (plus|minus) {N} percent")
SHARE = re.compile(rf"(?:(?P<a>{N}) is what (?:percent|percentage) of (?P<b>{N})|what (?:percent|percentage) of (?P<d>{N}) is (?P<c>{N})|what (?:percent|percentage) is (?P<e>{N}) of (?P<f>{N}))")
PART = re.compile(rf"(half|a third|a quarter|2 thirds|3 quarters) of {N}{CASH}")
PARTS = {"half": F(1, 2), "a third": F(1, 3), "a quarter": F(1, 4), "2 thirds": F(2, 3), "3 quarters": F(3, 4)}
POWER = re.compile(rf"{N} (?:(squared|cubed)|to the power of {N})")
ROOT = re.compile(rf"(?:the )?square root of {N}")
TURN = re.compile(rf"(?:{N}|an?) (?:degrees? (?=[cf]))?({UNIT}) (?:in|to|into) (?:degrees? )?({UNIT})")
MANY = re.compile(rf"how many ({UNIT}) (?:is|are|are there in|are in|is in|in) (?:{N}|an?) (?:degrees? (?=[cf]))?({UNIT})")
GOES_ON = {"feet", "stone", "pounds", "weeks", "days", "hours", "minutes"}          # "how many centimeters in 5 foot" may still get its "10"
TALL = re.compile(rf"{N} (?:foot|feet|ft) {N}(?: inch| inches)? (?:in|to|into) ({UNIT})")
PLACE = "(" + "|".join(sorted(clock.PLACES, key=len, reverse=True)) + ")"
HOUR = r"(noon|\d\d?(?:[: ]\d\d)? ?[ap]m|\d\d?:\d\d)"
MINE = "(?:my time|here|local time|for me|in my time|in local time)"
THERE = re.compile(rf"(?:what time is )?{HOUR}(?: in)? {PLACE}(?: time)? {MINE}|(?:if |when )?(?:it's|it is) {HOUR}(?: in)? {PLACE}(?: time)? what time is (?:it|that) {MINE}|what time is {HOUR} {PLACE} time")
HERE = re.compile(rf"(?:what time is )?{HOUR} {MINE} in {PLACE}(?: time)?|(?:if |when )?(?:it's|it is) {HOUR} {MINE} what time is (?:it|that) in {PLACE}")
NOW = re.compile(rf"(?:what time is it|what's the time|what is the time|the time|time|the current time|current time)(?: right now| now)? in {PLACE}")
num = lambda x: F(x.replace(",", ""))


def tidy(text):
    """In small letters, numbers in figures, no marks that only separate."""
    text = text.casefold().replace("’", "'").replace("−", "-")
    text = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", text)
    text = re.sub(r"([$€£])\s?(\d[\d,.]*\d|\d)", lambda m: f"{m[2]} {dict(zip('$€£', ('dollars', 'euros', 'pounds')))[m[1]]}", text)
    text = re.sub(r"(\d)'(\d\d?)(?:\"|'')?(?!\d)", r"\1 foot \2", text)
    text = re.sub(r"°\s?", " degrees ", text).replace("%", " percent ")
    text = re.sub(r"(?<=\d)\s*([+*×÷])\s*(?=\d)", r" \1 ", text)
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)
    text = re.sub(r"[,.](?!\d)|(?<!\d),|[?!;]|:(?!\d)", " ", text)
    text = re.sub(r"(?<!\S)(\d[\d,.]*)(km/h|km|cm|mm|kg|mg|ml|lbs?|oz|ft|mph|kph|kmh|[fc]|[ap]m)(?!\S)", r"\1 \2", text)
    return re.sub(r"(?<!\d )(?<!dollars )(?<!euros )(?<!pounds )(?<!bucks )(?<!\S)(?:minus|negative) (?=\d)", "-", figures(text))       # "minus five", but not in "ten minus five"


def oclock(x):
    """Hour, minute, and whether he counts to 24. Nothing for "3:30", which may be either."""
    if x == "noon":
        return 12, 0, False
    h, m, half = re.fullmatch(r"(\d+)(?:[: ](\d\d))? ?([ap]m)?", x).groups()
    h, m = int(h), int(m or 0)
    if m > 59 or (not 1 <= h <= 12 if half else not (h == 0 or 13 <= h <= 23)):
        return None
    return (h % 12 + 12 * (half == "pm") if half else h), m, not half


def chain(t, asked):
    first = re.match(N, t)[0]
    links = [(OPS[a], a, num(b)) for a, b in LINK.findall(t, len(first))]
    if not asked and any(a in "x-/" for _, a, _ in links):
        return None                             # "5 x 7" is a picture, "10 - 4" a score
    kinds, n = {o for o, _, _ in links}, num(first)
    if not (kinds <= {"plus", "minus"} or kinds == {"times"} or len(links) == 1):
        return None                             # what comes first in "2 plus 3 times 4" is not certain when it is only heard
    what = nice(n, 12)[0]
    for o, _, b in links:
        if o == "divided by" and not b:
            return "Nothing can be divided by zero."
        n = n + b if o == "plus" else n - b if o == "minus" else n * b if o == "times" else n / b
        what += f" {o} {nice(b, 12)[0]}"
    return answer(what, n)


def money(x):
    return {"d": "dollars", "b": "dollars", "e": "euros", "p": "pounds"}[x[0]] if x else ""


def read(text):
    """What is asked, worked out: (the answer, may more come). The answer to a question about the clock is only a function, because that one asks Windows. Or nothing."""
    if len(text) > 120 or re.search(r"(?i)\bone plus \d", text):         # that is a phone
        return None
    t = tidy(text)
    polite = POLITE.match(t)
    t = TAIL.sub("", t[polite.end():] if polite else t)
    if m := NOW.fullmatch(t):
        return (lambda: clock.current(m[1])) if m[1] not in clock.ZONES - {"utc", "gmt"} else None, False
    if not re.search(r"\d|noon|half|third|quarter|\ban? ", t):
        return None
    if m := SHARE.fullmatch(t):
        a, b = (num(m[x] or m[y] or m[z]) for x, y, z in ("ace", "bdf"))
        return (answer(nice(a)[0], 100 * a / b, f"percent of {nice(b)[0]}", 2) if b > 0 and a >= 0 else None), True
    if m := MANY.fullmatch(t):
        return turned(num(m[2] or "1"), m[3], m[1]) if "£" not in text else None, UNITS[m[3]][3] in GOES_ON
    core = ASKS.sub("", t, 1)
    asked = core != t
    for rule, home in (THERE, False), (HERE, True):
        if m := rule.fullmatch(core) or rule.fullmatch(t):
            hour, place = [x for x in m.groups() if x]
            at = oclock(hour)
            return (lambda: clock.turned(place, *at, home)) if at else None, False
    if (m := re.fullmatch(rf"{HOUR} {PLACE} time", core)) and asked and (at := oclock(m[1])):
        return (lambda: clock.turned(m[2], *at, False)), True          # "in Tokyo" may still come
    if m := CHAIN.fullmatch(core):
        return chain(core, asked), True
    if m := OF.fullmatch(core):
        p, how, b, cash = num(m[1]), m[2], num(m[3]), money(m[4])
        if p < 0 or how == "off" and p > 100:
            return None
        of = paid(b, cash)[0]
        if how.startswith("tip"):
            tip = answer(f"A {nice(p)[0]} percent tip on {of}", b * p / 100, cash)
            return tip and f"{tip[:-1]}, {paid(b + b * p / 100, cash)[0]} together.", True
        return answer(f"{nice(p)[0]} percent {how} {of}", b * p / 100 if how == "of" else b - b * p / 100, cash), True
    if m := MORE.fullmatch(core):
        n, cash, how, p = num(m[1]), money(m[2]), m[3], num(m[4])
        return answer(f"{paid(n, cash)[0]} {how} {nice(p)[0]} percent", n + n * p / 100 * (1 if how == "plus" else -1), cash) if p >= 0 else None, True
    if asked and (m := PART.fullmatch(core)):
        name = m[1].replace("2", "two").replace("3", "three")
        return answer(f"{name[0].upper() + name[1:]} of {paid(num(m[2]), money(m[3]))[0]}", num(m[2]) * PARTS[m[1]], money(m[3])), True
    if m := POWER.fullmatch(core):
        n, p = num(m[1]), dict(squared=F(2), cubed=F(3)).get(m[2]) or num(m[3])
        if p.denominator != 1 or not 0 <= p <= 50 or abs(n) ** int(p) >= MOST or not n and not p or n < 0 and p % 2 == 0:          # minus 3 squared: 9 to one, minus 9 to another
            return None
        return answer(f"{nice(n)[0]} {m[2] or f'to the power of {p}'}", n ** int(p)), True
    if m := ROOT.fullmatch(core):
        n = num(m[1])
        if n < 0:
            return None
        far = 10 ** 24
        root = F(isqrt(n.numerator * n.denominator * far), n.denominator * 10 ** 12)
        return answer(f"The square root of {nice(n)[0]}", root), True
    if (m := TALL.fullmatch(core)) and num(m[2]) < 12 and num(m[1]) >= 0 and num(m[2]) >= 0 and "." not in m[1]:
        out = turned(num(m[1]) * 12 + num(m[2]), "inch", m[3])
        return out and f"{m[1]} foot {m[2]}" + out[out.index(" is "):], False
    if (m := TURN.fullmatch(core)) and "£" not in text:            # that is money and no weight
        return turned(num(m[1] or "1"), m[2], m[3]), False
    return None


class Addon:
    DO, WHOLE = {"reckon"}, True                  # whole: without its marks "72.5" would be 72 and 5
    PROMPT = """
    Exact sums, units and clocks. Use it for any arithmetic the user asks about, one calculation a step, and only these forms:
    {"do":"reckon","ask":"18 percent of 240"}    also "240 plus 18 percent", "20 percent tip on 64 dollars", "30 is what percent of 120", "47 times 12", "square root of 144"
    {"do":"reckon","ask":"5 foot 10 in cm"}      also "72 fahrenheit in celsius", "3 miles in km"
    {"do":"reckon","ask":"3 pm in tokyo my time"}      also "3 pm my time in tokyo", "what time is it in tokyo"
    The answer is told to the user by itself. No exchange rates.
    """

    def __init__(self, host):
        self.host = host

    def quick(self, text, window):
        got = read(text)
        return dict(do="reckon", ask=text, **({"more": True} if got[1] else {})) if got and got[0] else None       # more: "18 percent of 2" may still become 240

    def serve(self, step, window):
        got = read(str(step.get("ask") or ""))
        if not got or not got[0]:
            raise RuntimeError("I cannot work that out for certain")
        return got[0]() if callable(got[0]) else got[0]

    def way_back(self, step):
        """It only looks, so "undo that" is about what was done before it."""
        return {}

    def told(self, step):
        return "Worked it out"
