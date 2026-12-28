"""Amounts in a line of a recipe: "1 1/2 cups", "2-3 cloves", "200g/7oz", "1 (14 oz) can". Exact fractions, and it says what it left as written.

It always counts from the line as the recipe has it, never from what was worked out before, so going from four to six and back to four gives the recipe again.
"""
import re
from fractions import Fraction as F

SIGNS = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8", "⅕": "1/5", "⅖": "2/5", "⅗": "3/5", "⅘": "4/5", "⅙": "1/6", "⅚": "5/6"}
WORDS = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
METRIC = {"g", "gr", "gram", "grams", "gramme", "grammes", "ml", "milliliter", "milliliters", "millilitre", "millilitres", "mg", "cl", "dl"}
LARGE = {"kg", "kilo", "kilos", "kilogram", "kilograms", "l", "liter", "liters", "litre", "litres"}
ONES = {"cup": "cups", "tablespoon": "tablespoons", "teaspoon": "teaspoons", "ounce": "ounces", "pound": "pounds", "pint": "pints", "quart": "quarts", "clove": "cloves", "slice": "slices", "stick": "sticks", "can": "cans", "tin": "tins",
        "jar": "jars", "packet": "packets", "package": "packages", "bunch": "bunches", "handful": "handfuls", "pinch": "pinches", "dash": "dashes", "sprig": "sprigs", "piece": "pieces", "stalk": "stalks", "head": "heads", "sheet": "sheets"}
SHORT = {"tbsp", "tbsps", "tbs", "tsp", "tsps", "oz", "lb", "lbs", "fl oz"}
THINGS = {x: x + "s" for x in "egg onion carrot lemon lime orange apple banana shallot leek courgette zucchini cucumber avocado pepper yolk".split()} | {"egg white": "egg whites", "potato": "potatoes", "tomato": "tomatoes", "egg yolk": "egg yolks"}
MEASURED = METRIC | LARGE | SHORT | {"cup", "cups", "tablespoon", "tablespoons", "teaspoon", "teaspoons", "ounce", "ounces", "pound", "pounds", "pint", "pints", "quart", "quarts"}
UNITS = MEASURED | set(ONES) | set(ONES.values())
CONTAINER = r"(?:cans?|tins?|jars?|packets?|packages?|packs?|bags?|box(?:es)?|bottles?|cartons?|tubs?|blocks?|containers?|sachets?|envelopes?)"

_N = r"(?:\d{1,4} \d{1,2}/\d{1,2}|\d{1,3}/\d{1,2}|\d{1,3}(?:,\d{3})+(?!\d)|\d{1,6}(?:[.,]\d{1,3})?)(?![\d/])"
_U = r"(?:fl\.? oz|" + "|".join(sorted(UNITS - {"fl oz"}, key=len, reverse=True)) + r")(?![a-z])\.?"
RANGE = rf"(?P<n>{_N})(?:(?P<sep> ?- ?| to | or )(?P<to>{_N}))?"
FRONT = re.compile(rf"(?i)(?P<pre>(?:(?:the |finely |freshly |grated |squeezed )*(?:juice|zest|rind)(?: and (?:juice|zest|rind))? of )?(?:(?:about|approximately|approx\.?|around|roughly|ca\.?|scant|heaped|heaping|generous) )?){RANGE}(?P<gap> ?-?)(?P<unit>{_U})?(?P<rest>.*)", re.S)
SAME = re.compile(rf"(?i)(?P<pre> ?(?:/|=) ?| ?\((?:about |approx\.? |around |or )?){RANGE}(?P<gap> ?)(?P<unit>{_U})(?P<end> ?\)?)")
PLUS = re.compile(rf"(?i)(?P<pre>(?: plus|,? \+|,? and| \+)(?: another| an extra| a further)? ){RANGE}(?P<gap> ?)(?P<unit>{_U})")
NO_AMOUNT = re.compile(r"(?i) ?(?:%|percent\b|-? ?(?:inch(?:es)?|cm|mm|centimet|millimet|degrees?|minutes?|mins?|hours?|days?)\b|[\"″”°]|in\.? (?:piece|knob|stick))")
EACH = re.compile(rf"(?i)(?: ?[x×] ?\d| ?\(?\d[\d.,/ ]*[ -]?(?:{_U})\)? ?(?:[a-z]+ ){{0,2}}(?:{CONTAINER}|sticks?)\b)")


def plain(line):
    """The line in one way of writing: "1½" and "1-1/2" are 1 1/2, and "two eggs" is 2 eggs."""
    line = re.sub("(\\d?)([" + "".join(SIGNS) + "])", lambda m: f"{m[1]} {SIGNS[m[2]]}".strip(), line.replace("⁄", "/"))
    line = re.sub(r"[‐‑‒–—−]", "-", " ".join(line.split()))
    line = re.sub(r"(?<![\d/])(\d{1,3})(?:-| and | & )(?=[1-9]/\d{1,2}(?!\d))", r"\1 ", line)
    line = re.sub(r"(?i)^(half|quarter|a half|a quarter) (?:of )?an? ", lambda m: ("1/2 " if "half" in m[1].casefold() else "1/4 "), line)
    line = re.sub(rf"(?i)^({'|'.join(WORDS)})(?= [a-z(])", lambda m: str(WORDS[m[1].casefold()]), line)
    return re.sub(rf"(?i)^an? (?=(?:{'|'.join([*ONES, *THINGS])})\b)", "1 ", line)


def begin(line):
    """The amount a line begins with, or None: n, sep, to, gap, unit, and the rest of the line with its space."""
    m = FRONT.fullmatch(line)
    m = m and m.groupdict()
    if m and not m["unit"]:
        m["rest"], m["gap"] = m["gap"] + m["rest"], ""
    if not m or NO_AMOUNT.match(m["rest"]) or not m["unit"] and re.match(r"-|[a-wyz]", m["rest"], re.I):
        return None
    return m


def value(text):
    """The number, or None: "1/0" is none."""
    try:
        if re.fullmatch(r"[1-9]\d{0,2}(?:,\d{3})+", text):
            return F(text.replace(",", ""))
        return sum(F(x) for x in text.replace(",", ".").split())
    except (ValueError, ZeroDivisionError):
        return None


def told(n, unit=""):
    """A number for the kitchen: grams as whole numbers, spoons and cups as fractions there are spoons for. "about" when it was rounded."""
    unit = unit.casefold()
    if unit in METRIC | LARGE:
        places = 2 if unit in LARGE else 0 if n >= 10 else 1 if n >= 1 else 2
        near = F(int(n * 10**places + F(1, 2)), 10**places)
        if not near:
            return f"less than {F(1, 10**places) * 1.0:g}"
        text = f"{float(near):.{places}f}"
        text = text.rstrip("0").rstrip(".") if places else text
    else:
        near = min((F(int(n * d + F(1, 2)), d) for d in (1, 2, 3, 4, 8)), key=lambda x: (abs(x - n), x.denominator))
        near = n if abs(near - n) * 10 > n else near        # 1/6 is not nearly 1/8
        whole, rest = divmod(near, 1)
        text = " ".join([str(whole)] * bool(whole) + [f"{rest.numerator}/{rest.denominator}"] * bool(rest))
    return "about " * (near != n) + text


def named(unit, n):
    """cup or cups, as the number wants it."""
    low = unit.casefold().rstrip(".")
    one = next((a for a, b in ONES.items() if low in (a, b)), None)
    return unit if not one else ONES[one] if n > 1 else one


def piece(m, by):
    """One amount of a match, times by. None when there is no number in it."""
    n, to = value(m["n"]), value(m["to"]) if m["to"] else None
    if not n or m["to"] and not to or n >= 1000 and "," in m["n"] and (m["unit"] or "").casefold() in LARGE:          # 1,500 kg is 1.5 kg to many
        return None
    unit = m["unit"] or ""
    text = told(n * by, unit)
    if to:
        text += (" or " if "or" in m["sep"] else " to ") + told(to * by, unit).removeprefix("about ")
    return text + (m["gap"] or "") + named(unit, (to or n) * by)


def scaled(line, by):
    """The line for by times as much, and what stayed as it was: "" nothing, "all" there is no amount that could be counted, "rest" other numbers stand in it as well."""
    if by == 1:
        return line, ""
    text = plain(line)
    m = begin(text)
    if not m:
        return line, "all" if re.search(r"\d", text) else ""
    front = piece(m, by)
    if front is None:
        return line, "all"
    rest, out = m["rest"], m["pre"] + (front.removeprefix("about ") if re.search(r"(?i)(?:about|approx|around|roughly|ca)", m["pre"]) else front)
    unit = (m["unit"] or "").casefold().rstrip(".")
    if unit in MEASURED or unit in ("stick", "sticks") and not re.match(r"(?i) ?\([^)]*\beach\b", rest):       # "1 cup (240 ml)", "200g/7oz" and "2 sticks (1 cup)" say the same twice
        while (same := SAME.match(rest)) and (more := piece(same, by)):
            out, rest = out + same["pre"] + more + same["end"], rest[same.end():]
    elif EACH.match(rest) or re.fullmatch(CONTAINER, m["unit"] or "", re.I) and not re.search(r"\d", re.sub(r"^ ?\([^)]*\)", "", rest)):                      # "2 (14 oz) cans", "2 x 400g tins": more of them, and each as large as before
        return out + rest, ""
    if not m["unit"]:
        noun = re.match(rf"(?i)((?: ?(?:large|medium|small|big|ripe|red|white|yellow|green|free-range))*) ({'|'.join(sorted([*THINGS, *THINGS.values()], key=len, reverse=True))})\b", rest)
        if noun and (value(m["to"] or m["n"]) or 0) * by > 1:
            rest = noun[1] + " " + THINGS.get(noun[2].casefold(), noun[2]) + rest[noun.end():]
    if more := PLUS.search(rest):               # "plus 1 tbsp for the top"
        if amount := piece(more, by):
            out, rest = out + rest[:more.start()] + more["pre"] + amount, rest[more.end():]
    return out + rest, "rest" if re.search(r"\d", rest) else ""
