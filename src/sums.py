"""Questions with one certain answer, without a model: "what's 17 times 23", "how many ounces in a pound", "how many days until Easter", "what's the date in three weeks".

    answer(text, now)    the answer as one says it, or nothing

No token, no wait, and it works without the internet. It only speaks when it has understood every word and there is one right answer. "Add 5 percent to this cell" is for
the window in front, "20 pounds in euros" changes by the day, "what's 17 times..." is not over: all of that goes to the brain, as before. English only.
Numbers are fractions, so nothing is rounded before the end. Whatever is rounded then is said with "about". Nothing of what he says is ever run as code.
Clocks in other towns are left out: Windows has no list of time zones that Python could read, and the package with one is not here.
"""
import calendar
import datetime as dt
import re
import winreg
from fractions import Fraction as F
from math import isqrt

import reflex
import tongue
import when
from pilot import Unsure

LONG, MOST = 160, 10 ** 15              # letters of a question, and the largest number that is still said
IMPERIAL, US = ("-GB", "-IE"), "-US"

# ---- his words, with every number as digits --------------------------------------
SMALL = reflex.NUMBERS | reflex.TENS
SCALE = dict(hundred=100, thousand=1000, million=10 ** 6, billion=10 ** 9)
MONTHS = {x: n for n, name in enumerate(when.MONTHS, 1) for x in (name, name[:3])} | {"sept": 9}
FRONT = re.compile(r"^(?:(?:hey|hi|ok|okay|alright|so|and|um|uh|well|now|please|quick question|terp ?pilot|terp|(?:can|could|would) you(?: please)?(?= (?:tell|calculate|compute|convert|work))|(?:do you|you) know(?= (?:what|how|when))|tell me(?= (?:what|how|when|the)\b)|"
                   r"i (?:want|need) to know(?= (?:what|how|when)))\b,? ?)+")
BACK = re.compile(r"(?:,? (?:please|thanks|thank you|for me|real quick|quickly|terp ?pilot|terp))+$")
ASIDE = re.compile(r"\.\.|\u2026|[-\u2013\u2014,:/*+(=]\s*$|[\"\u201c\u201d]|[.?!;]\s+\S|\d\s*:\s*\d+\s*:")        # not over yet, somebody else's words, or more than one sentence
WORD = re.compile(r"\d{1,3}(?:,\d{3})+(?!,?\d)(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+|[a-z]+(?:'[a-z]+)?|\*\*|[-+*/^%()$\u20ac\u00a3,=]")
LIKELY = re.compile(r"\d|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundred|thousand|million|dozen|half|third|quarter|double|twice|how (?:many|long|much time)|today|tomorrow|yesterday|time|week|date|day|weekday|month|year|when|convert an?|an? (?:\w+ ){1,3}in)\b")


def digits(w):
    """The words, with "two hundred and five", "three point five" and "two and a half" as digits. The other thing it gives: was an "and" part of a number?"""
    out, i, joined = [], 0, False
    figure = lambda x: x[:1].isdigit() or x[:1] == "." and len(x) > 1
    while i < len(w):
        n, k = None, i
        if figure(w[i]) or w[i] in SMALL or w[i] == "a" and w[i + 1:i + 2] and w[i + 1] in {*SCALE, "dozen"}:
            if figure(w[i]) and not (w[i + 1:i + 2] and w[i + 1] in {*SCALE, "dozen"} or w[i + 1:i + 3] == ["and", "a"]):
                out.append(("0" if w[i].startswith(".") else "") + w[i].replace(",", ""))           # as he wrote it: "05" is minutes
                i += 1
                continue
            whole, now, last = 0, None, 10 ** 12
            while k < len(w):
                x = w[k]
                if now is None or now == 0 and whole and last > 99:
                    if figure(x):
                        now, k = F(x.replace(",", "")), k + 1
                    elif x in reflex.TENS and SMALL.get(" ".join(w[k + 1:k + 2]), 99) in range(1, 10):
                        now, k = F(SMALL[x] + SMALL[w[k + 1]]), k + 2
                    elif x in SMALL:
                        now, k = F(SMALL[x]), k + 1
                    elif x == "a" and now is None:
                        now, k = F(1), k + 1
                    else:
                        break
                    if now.denominator == 1 and w[k:k + 1] == ["point"]:
                        end = k + 1
                        while end < len(w) and (w[end].isdigit() or SMALL.get(w[end], 10) < 10):
                            end += 1
                        if end > k + 1:
                            tail = "".join(x if x.isdigit() else str(SMALL[x]) for x in w[k + 1:end])
                            now, k = now + F(int(tail), 10 ** len(tail)), end
                elif x == "hundred" and now and now < 100:
                    now, k = now * 100, k + 1
                    rest = k + (w[k:k + 1] == ["and"])
                    if w[rest:rest + 1] and w[rest] in SMALL and SMALL[w[rest]]:
                        joined, more = joined or rest > k, SMALL[w[rest]]
                        one = more > 19 and SMALL.get(" ".join(w[rest + 1:rest + 2]), 99) in range(1, 10)
                        now, k = now + more + (SMALL[w[rest + 1]] if one else 0), rest + 1 + one
                elif x in SCALE and x != "hundred" and now and SCALE[x] < last:
                    whole, now, last, k = whole + now * SCALE[x], F(0), SCALE[x], k + 1
                    if w[k:k + 1] == ["and"] and w[k + 1:k + 2] and w[k + 1] in SMALL:
                        joined, k = True, k + 1
                else:
                    break
            n = whole + (now or 0)
            if w[k:k + 1] == ["dozen"] and last > 10 ** 9:
                n, k = n * 12, k + 1
            if w[k:k + 3] in (["and", "a", "half"], ["and", "a", "quarter"]) and w[k + 3:k + 4] != ["of"] and not {*SCALE, "dozen"} & {*w[i:k]}:         # "two million and a half" is 2,500,000
                n, k = n + F(1, 2 if w[k + 2] == "half" else 4), k + 3
        if n is None:
            out.append(w[i])
            i += 1
        else:
            out.append(given(n).replace(",", ""))           # keep every place before doing the sum
            i = k
    return out, joined


def plain(n):
    """A fraction that ends, as digits."""
    s = f"{n.numerator * 10 ** 12 // n.denominator:013d}"
    return (s[:-12] + "." + s[-12:]).rstrip("0").rstrip(".") if n.denominator > 1 else str(n.numerator)


def words_of(text):
    """His sentence in one form: small letters, numbers as digits, no politeness. Nothing when it is not over, or has something in it that is not known here."""
    if len(text) > LONG or re.search(r"(?:\d|\b)[KMGT]b(?:it)?s?\b", text):          # "Gb" is a gigabit
        return None
    text = " ".join(text.casefold().replace("\u2019", "'").replace("\u2212", "-").split())
    for a, b in ((r"\b([ap])\.m\b\.?", r"\1m"), (r"(\d)([ap]m)\b", r"\1 \2"), (r"\bfl\.? oz\b\.?", "floz"), (r"\bsq\.? ", "square "), (r"\bkm/h\b", "kmh"), (r"\bm/s\b", "mps"), (r"\u00b0", " degrees "), (r"\u00d7", " * "), (r"\u00f7", " / "),
                 (r"\bo'clock\b", "oclock"), (r"\b(\d{1,2})'(\d{1,2})(?:''|\")?(?= )", r"\1 feet \2 inches"), (r"\bper cent\b", "percent"), (r"(?<=[a-z\d])-(?=[a-z])(?!negative(?:\b|\d))", " ")):
        text = re.sub(a, b, text)
    text = re.sub(r"\bdivided by (\d+/\d+)(?![\d/]|\.\d)", r"divided by (\1)", text)          # "10 divided by 1/2" is 20
    if re.search(r"(?:/|\^|\*\*|power of|divided by) +(?:-|minus |negative )?[\d.,]+/\d", text):
        return None                                 # "10 / 5/2", "2 to the power of 1/2": the fraction may belong together
    if ASIDE.search(text.rstrip("= ?") if re.search(r"\d\)? ?= ?\??$", text) else text):
        return None
    text = re.sub(r"[ ?!.=]+$", "", text)
    text = BACK.sub("", FRONT.sub("", text)).strip(" ,")
    if re.search(r"\d\s*x\s*\d", text) and not re.search(r"\d x \d", text):         # "4x4" is a car, "1920x1080" a screen
        return None
    if re.sub(WORD, "", re.sub(r"(?<=\d):(?=[0-5]\d\b)", " ", text)).strip():
        return None                                 # a letter or a sign that means nothing here
    if any(re.search(r",\d{3}(?!\d)", x) and not WORD.fullmatch(x) for x in re.findall(r"\d[\d,]*\d", text)):
        return None                                 # "1,250,2,500": which commas are inside a number?
    if re.search(r"\b(?:average|mean|sum|product|difference) (?:of|between) ", text):
        # Spaces or dots grouping thousands, or repeated decimal commas. Keep ordinary lists like "4,8 and 12".
        if re.search(r"\d \d{3}(?!\d)|\d\.\d+\.\d|\d\.\d{3},\d+(?![\d.])", text):
            return None
        if len(re.findall(r"(?<![\d.,])\d+,\d{1,2}(?!\d|,\d|\.\d)", text)) > 1:
            return None
    return text


def said(text):
    """What the rules below are compared with, and whether an "and" was inside a number."""
    if not LIKELY.search(text.casefold()) or (t := words_of(text)) is None:
        return None
    t = re.sub(r"\b((?:19|20)\d\d)-(0[1-9]|1[0-2])-(\d\d)\b", lambda m: f"{when.MONTHS[int(m[2]) - 1]} {int(m[3])} {m[1]}", t)
    t = re.sub(r"(?<=\d):(?=\d\d\b)", " ", t)
    t = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1 th", t)
    w = WORD.findall(t)
    if any(x in MONTHS for x in w):                 # "March twenty third". Anywhere else "second" is a unit and "third" a part
        ranks, out, i = when.UNITS, [], 0
        while i < len(w):
            two = " ".join(w[i:i + 2])
            n = two in ranks and 2 or w[i] in ranks and 1
            out += [str(ranks[" ".join(w[i:i + n])]), "th"] if n else [w[i]]
            i += n or 1
        w = out
    t = " ".join(w)
    t = re.sub(r"\b(?:a|an|1|one) hour and a half\b", "1.5 hours", re.sub(r"\bhalf an hour\b", "30 minutes", t))
    parts = [digits(p.split()) for p in t.split(" , ")]
    return " , ".join(" ".join(p[0]) for p in parts), any(p[1] for p in parts)


# ---- numbers, said --------------------------------------------------------------
def told(n, places=2):
    """(the number as one says it, was it rounded). Four places are said if that is all there is."""
    n = F(n)
    if (n * 10 ** 4).denominator == 1:
        exact, value = True, n
    else:
        size = abs(n)
        while places < 9 and size * 10 ** places < 100 and size < 1:        # 0.00123 and not 0.0
            places += 1
        value = F(round_half(n * 10 ** places), 10 ** places)
        exact = value == n
    whole, rest = divmod(abs(value), 1)
    tail = plain(rest)[1:] if rest else ""
    return ("minus " if value < 0 else "") + f"{int(whole):,}" + tail, not exact


def given(n):
    """A number of his own with all its places. "1 minus 1 is 0.00001" is another sum than his."""
    whole, rest = divmod(abs(n), 1)
    places = next(k for k in range(LONG) if (rest * 10 ** k) % 1 == 0)
    return "minus " * (n < 0) + f"{int(whole):,}" + (f".{int(rest * 10 ** places):0{places}}" if places else "")


def round_half(n):
    """2.5 is 3, as at school. Python makes it 2."""
    return -round_half(-n) if n < 0 else int(n + F(1, 2))


def about(n, places=2):
    text, off = told(n, places)
    return "about " * off + text


# ---- sums --------------------------------------------------------------------------
N = r"(?:-|minus |negative )?(?:\d+(?:\.\d+)?|\.\d+)"
P = r"(?:%|percent)"
ASK = r"(?:(?:what is|what's|whats|what are|what does|how much is|how much are|how much does|calculate|compute|work out|evaluate|solve) )?"
MADE = r"(?: (?:equal|equals|equal to|make|come to|give))?"
PARTS = dict(half=2, third=3, thirds=3, quarter=4, quarters=4, fourth=4, fourths=4, fifth=5, fifths=5, sixth=6, sixths=6, seventh=7, sevenths=7, eighth=8, eighths=8, ninth=9, ninths=9, tenth=10, tenths=10)
SIGNS = [(re.compile(rf"(?<![^ ]){a}(?![^ ])"), b) for a, b in ((r"divided by", "/"), (r"(?:multiplied by|times|x)", "*"), (r"plus", "+"), (r"(?:minus|negative)", "-"), (r"(?:raised )?to the power of", "^"), (r"\*\*", "^"),
                                                             (r"(?:raised )?to the (\d+) th(?: power)?", r"^ \1"), (r"squared", "^ 2"), (r"cubed", "^ 3"))]
SAYS = {"+": "plus", "-": "minus", "*": "times", "/": "divided by", "^": "to the power of"}


class Off(Exception):
    """A sum that has no single answer here."""


def num(text):
    text = text.strip()
    n = F(re.sub(r"^(?:-|minus|negative) ?", "", text))
    if n >= MOST:
        raise Off
    return -n if re.match(r"-|minus|negative", text) else n


def do(a, sign, b):
    if sign == "/" and b == 0:
        raise ZeroDivisionError
    if sign == "^":
        if b.denominator != 1 or not 0 <= b <= 60 or a == b == 0 or a and abs(a) != 1 and abs(b) * max(abs(a.numerator).bit_length(), a.denominator.bit_length()) > 400:
            raise Off
        n = a ** int(b)
    else:
        n = a + b if sign == "+" else a - b if sign == "-" else a * b if sign == "*" else a / b
    if abs(n) >= MOST:
        raise Off
    return n


def worked(tokens, spoken):
    """The value. Said aloud, "2 plus 3 times 4" is 14 for one and 20 for the other: then nothing."""
    at, deep = 0, 0

    def one():
        nonlocal at, deep
        x = tokens[at] if at < len(tokens) else ""
        at += 1
        if x == "-":
            if tokens[at:at + 1] in (["-"], ["("]) or tokens[at + 1:at + 2] == ["^"]:
                raise Off                           # "-5 squared" is 25 for one and -25 for the other
            return -one()
        if x == "(":
            deep += 1
            if deep > 20:
                raise Off
            n = line()
            if tokens[at:at + 1] != [")"]:
                raise Off
            at, deep = at + 1, deep - 1
            return n
        if not re.fullmatch(N, x):
            raise Off
        return num(x)

    def line():
        nonlocal at
        values, signs = [one()], []
        while at < len(tokens) and tokens[at] in SAYS:
            signs.append(tokens[at])
            at += 1
            values.append(one())
        if any(a == b == "^" for a, b in zip(signs, signs[1:])):
            raise Off
        row = values[0]
        if spoken:
            for s, v in zip(signs, values[1:]):
                row = do(row, s, v)
        for level in ("^", "*/", "+-"):
            i = 0
            while i < len(signs):
                if signs[i] in level:
                    values[i:i + 2] = [do(values[i], signs[i], values[i + 1])]
                    del signs[i]
                else:
                    i += 1
        if spoken and values[0] != row:
            raise Off
        return values[0]

    n = line()
    if at != len(tokens):
        raise Off
    return n


def shown(tokens):
    """The sum as it was understood, so that he hears a wrong number."""
    text = " ".join(SAYS.get(x) or given(num(x)) for x in tokens)
    return re.sub(r"to the power of 3(?= |$)", "cubed", re.sub(r"to the power of 2(?= |$)", "squared", text))


def root(n, k):
    """The root, exact if there is one, else to twelve places."""
    big = lambda x: isqrt(x) if k == 2 else cube(x)
    a, b = big(n.numerator), big(n.denominator)
    return F(a, b) if F(a, b) ** k == n else F(big(n.numerator * 10 ** (12 * k) // n.denominator), 10 ** 12)


def cube(n):
    low, high = 0, 1 << (n.bit_length() // 3 + 1)
    while low < high:
        mid = (low + high + 1) // 2
        low, high = (mid, high) if mid ** 3 <= n else (low, mid - 1)
    return low


MONEY = re.compile(r"([$\u20ac\u00a3]) (\d+(?:\.\d+)?)|(\d+(?:\.\d+)?) (dollars?|bucks|euros?)(?![^ ])")          # "pounds" is a weight as well
COINS = {"$": "$", "\u20ac": "\u20ac", "\u00a3": "\u00a3", "d": "$", "b": "$", "e": "\u20ac"}


def cash(coin, n):
    cents = round_half(n * 100)
    whole, rest = divmod(abs(cents), 100)
    return "about " * (n * 100 != cents) + "minus " * (cents < 0) + f"{coin}{whole:,}" + (f".{rest:02}" if rest else "")


def shares(t, coin):
    """Percent and parts of something. coin: the numbers without "%" are money."""
    say = (lambda n: cash(coin, n)) if coin else about
    put = lambda n: cash(coin, n) if coin and (n * 100).denominator == 1 else "minus " * (n < 0) + coin + given(abs(n))
    if m := re.fullmatch(rf"{ASK}({N}) {P} (?:of|times) ({N}){MADE}", t):
        a, b = num(m[1]), num(m[2])
        return f"{given(a)} percent of {put(b)} is {say(a * b / 100)}."
    if m := re.fullmatch(rf"{ASK}({N}) (\+|plus|-|minus) ({N}) {P}{MADE}", t) or re.fullmatch(rf"{ASK}({N}) (increased|decreased|reduced) by ({N}) {P}", t):
        a, p, up = num(m[1]), num(m[3]), m[2] in ("+", "plus", "increased")
        return f"{put(a)} {'plus' if up else 'minus'} {given(p)} percent is {say(a * (100 + p * (1 if up else -1)) / 100)}."
    if m := re.fullmatch(rf"{ASK}({N}) {P} off(?: of)? ({N})", t):
        p, a = num(m[1]), num(m[2])
        return f"{given(p)} percent off {put(a)} is {say(a * (100 - p) / 100)}."
    if m := re.fullmatch(rf"{ASK}(?:a |an |the )?({N}) {P} tip (?:on|for|of) ({N})", t):
        p, a = num(m[1]), num(m[2])
        return f"A {given(p)} percent tip on {put(a)} is {say(a * p / 100)}, so {say(a + a * p / 100)} in all."
    if m := (re.fullmatch(rf"{ASK}(?:what|which) (?:{P}|percentage) of (?P<of>{N}) is (?P<n>{N})", t) or re.fullmatch(rf"(?P<n>{N}) is what (?:{P}|percentage) of (?P<of>{N})", t)
             or re.fullmatch(rf"what (?:{P}|percentage) is (?P<n>{N}) (?:out )?of (?P<of>{N})", t)):
        n, of = num(m["n"]), num(m["of"])
        return f"{put(n)} is {about(do(n * 100, '/', of))} percent of {put(of)}."
    if m := re.fullmatch(rf"{ASK}(?:the )?(?:{P}|percentage) (change|increase|decrease) (?:from|between) ({N}) (?:to|and) ({N})", t):
        a, b = num(m[2]), num(m[3])
        if a <= 0 or b < 0 or a == b or m[1] == "increase" and b < a or m[1] == "decrease" and b > a:
            raise Off
        return f"From {put(a)} to {put(b)} is {about(abs(b - a) * 100 / a)} percent {'more' if b > a else 'less'}."
    if m := re.fullmatch(rf"{ASK}(?:(?P<n>\d+|a|one) )?(?P<part>{'|'.join(PARTS)}) of (?P<of>{N})", t) or re.fullmatch(rf"{ASK}(?P<n>\d+) / (?P<by>\d+) of (?P<of>{N})", t):
        d, of = m.groupdict(), num(m["of"])
        many, by = 1 if d["n"] in (None, "a") else int(d["n"]), PARTS.get(d.get("part")) or int(d["by"])
        if d.get("part") and (many > 1) != d["part"].endswith("s") or many > 1000:
            raise Off
        return f"{f'{many}/{by}' if d.get('by') else ('A ' if d['part'] != 'half' else '') * (many == 1) + (str(many) + ' ') * (many > 1) + d['part']} of {put(of)} is {say(do(of * many, '/', F(by)))}."
    if m := re.fullmatch(rf"{ASK}(double|twice|triple) ({N})", t):
        if m.start(1) == 0 and m[1] != "twice":
            return None                             # "double 45" can be an order for the window
        n, k = num(m[2]), 3 if m[1] == "triple" else 2
        return f"{m[1].capitalize()} {put(n)} is {say(n * k)}."
    return None


def listed(t, joined):
    """The average or the sum of numbers he counts up. "A hundred and five" could be two of them."""
    m = re.fullmatch(rf"{ASK}(?:the )?(average|mean|sum|product|difference) (?:of|between) ({N}(?:(?: ,)?(?: and)? {N})+)", t)
    if not m:
        return None
    if joined or re.search(r"\d minus ", m[2]):       # "the average of 10 minus 4" is no list
        raise Off
    ns = [num(x) for x in re.findall(r"(?:-|minus |negative )?[\d.]+", m[2])]
    what = m[1]
    if what in ("product", "difference") and len(ns) != 2 or len(ns) > 30:
        raise Off
    n = abs(ns[0] - ns[1]) if what == "difference" else do(ns[0], "*", ns[1]) if what == "product" else sum(ns) / (len(ns) if what in ("average", "mean") else 1)
    names = [given(x) for x in ns]
    return f"The {what} of {', '.join(names[:-1])} and {names[-1]} is {about(n)}."


def summed(t, joined):
    """Sums of all kinds, or nothing."""
    coin = ""
    if re.search(r"[$\u20ac\u00a3]|\b(?:dollars?|bucks|euros?)\b", t):
        found = [COINS[(m[1] or m[4])[0]] for m in MONEY.finditer(t)]
        first = re.match(f"{ASK}(?:{MONEY.pattern})", t)              # "100 divided by 3 dollars" is no money
        t = MONEY.sub(lambda m: m[2] or m[3], t)
        if len(set(found)) != 1 or re.search(r"[$\u20ac\u00a3]|\b(?:dollars?|bucks|euros?)\b", t):
            return None
        coin = found[0]
        got = shares(t, coin)
        if got and len(found) > 1:
            return None
        if got:
            return got
        m = re.fullmatch(rf"{ASK}({N}) (\+|plus|-|minus|\*|x|times|/|divided by) ({N})", t)
        if not m or len(found) != (2 if m[2] in ("+", "plus", "-", "minus") else 1):
            return None
        sign = {"plus": "+", "minus": "-", "times": "*", "x": "*", "divided by": "/"}.get(m[2], m[2])
        n = do(num(m[1]), sign, num(m[3]))
        if n < 0 or sign == "/" and not first:
            return None
        return cash(coin, n) + "."
    t = re.sub(rf"^({ASK})(?:the )?difference (?:of|between) (?={N} (?:minus|-) [\d.]+$)", r"\1", t)          # "the difference of 10 minus 3"
    if got := shares(t, "") or listed(t, joined):
        return got
    if m := re.fullmatch(rf"{ASK}(?:the )?(?:(square|cube) )root of ({N})", t):
        n, k = num(m[2]), 2 if m[1] == "square" else 3
        if n < 0:
            raise Off
        return f"The {m[1]} root of {given(n)} is {about(root(n, k))}."
    if m := re.fullmatch(rf"{ASK}(?:the )?remainder (?:of|when) (\d+) (?:/|divided by|is divided by) (\d+)", t) or re.fullmatch(rf"{ASK}(\d+) (?:mod|modulo) (\d+)", t):
        a, b = int(num(m[1])), int(num(m[2]))
        return f"{a:,} divided by {b:,} leaves {a % b:,}." if b else "You can't divide by zero."
    if m := re.fullmatch(rf"{ASK}(?:the )?(?:(\d+) factorial|factorial of (\d+))", t):
        n, out = int(num(m[1] or m[2])), 1
        if n > 17:
            raise Off
        for k in range(2, n + 1):
            out *= k
        return f"{n} factorial is {out:,}."
    if m := re.fullmatch(rf"(multiply|divide|subtract) ({N}) (by|from) ({N})", t):
        if (m[1] == "subtract") != (m[3] == "from"):
            return None
        a, b = (m[4], m[2]) if m[1] == "subtract" else (m[2], m[4])
        t = f"{a} {dict(multiply='*', divide='/', subtract='-')[m[1]]} {b}"
    rest = re.sub(rf"^{ASK}", "", t)
    if "%" in rest or "percent" in rest or not re.match(r"[-\d.(]|minus |negative ", rest):
        return None
    rest = re.sub(r"(?<=\d) (?:equal|equals|equal to|make|come to|is)$", "", rest)
    spoken = bool(re.search(r"[a-z]", rest))
    if re.search(r"\b(?:divided by|power of) (?:- |minus |negative )?[\d.]+ / ", rest):
        return None                                 # "divided by one/2" or "minus 1 / 2": grouping still unclear after normalization
    for rule, sign in SIGNS:
        rest = rule.sub(sign, rest)
    tokens = rest.split()
    if re.search("[a-z,=$]", rest) or not set(tokens) & set(SAYS) or len(tokens) > 40 or tokens[0] in "-" and len(tokens) == 2:
        return None
    n = worked(tokens, spoken)
    return f"{shown(tokens) if '(' not in tokens and len(tokens) < 12 else 'That'} is {about(n)}.".replace("That is", "That's")


# ---- units --------------------------------------------------------------------------
def lands():
    """How Windows is set: "-US", "-GB". A gallon there is another one than here."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
            return str(winreg.QueryValueEx(key, "LocaleName")[0])[-3:]
    except OSError:
        return ""


UNITS, NAMES = {}, {}                   # key: (what it measures, how much, one, several); each name he can say: key


def unit(kind, much, one, names, many=""):
    many = many or one + "s"
    UNITS[one] = (kind, F(much), one, many)
    NAMES.update({x: one for x in (one, many, *names.split("|")) if x})


INCH, LB, GAL, PINT = F("0.0254"), F("0.45359237"), F("3.785411784"), F("0.56826125")
for args in (("length", F(1, 1000), "millimeter", "mm|millimetre|millimetres"), ("length", F(1, 100), "centimeter", "cm|cms|centimetre|centimetres"), ("length", 1, "meter", "m|metre|metres"), ("length", 1000, "kilometer", "km|kms|kilometre|kilometres"),
             ("length", INCH, "inch", "in", "inches"), ("length", 12 * INCH, "foot", "ft", "feet"), ("length", 36 * INCH, "yard", "yd|yds"), ("length", 63360 * INCH, "mile", "mi"), ("length", 1852, "nautical mile", ""),
             ("weight", F(1, 10 ** 6), "milligram", "mg"), ("weight", F(1, 1000), "gram", "g|gramme|grammes"), ("weight", 1, "kilogram", "kg|kgs|kilo|kilos"), ("weight", 1000, "metric ton", "tonne|tonnes"),
             ("weight", LB / 16, "ounce", "oz"), ("weight", LB, "pound", "lb|lbs"), ("weight", 14 * LB, "stone", "stones", "stone"), ("weight", 2000 * LB, "US ton", "us ton|us tons|short ton|short tons"),
             ("volume", F(1, 1000), "milliliter", "ml|mls|millilitre|millilitres"), ("volume", F(1, 100), "centiliter", "cl|centilitre|centilitres"), ("volume", F(1, 10), "deciliter", "dl|decilitre|decilitres"), ("volume", 1, "liter", "l|litre|litres"),
             ("volume", 1000, "cubic meter", "cubic metre|cubic metres"),
             *((("volume", GAL / n, f"US {name}", f"us {name}|us {name}s")) for name, n in (("gallon", 1), ("quart", 4), ("pint", 8), ("cup", 16), ("fluid ounce", 128), ("tablespoon", 256), ("teaspoon", 768))),
             *((("volume", 8 * PINT / n, f"imperial {name}", f"uk {name}|uk {name}s|british {name}|british {name}s")) for name, n in (("gallon", 1), ("quart", 4), ("pint", 8), ("fluid ounce", 160))),
             ("speed", 1, "kilometer per hour", "kmh|kph|km per hour|kilometre per hour|kilometres per hour|kilometers an hour|kilometres an hour", "kilometers per hour"), ("speed", F("1.609344"), "mile per hour", "mph|miles an hour", "miles per hour"),
             ("speed", F("3.6"), "meter per second", "mps|metres per second|meters a second", "meters per second"), ("speed", F("1.852"), "knot", ""),
             ("area", F(1, 10 ** 4), "square centimeter", "square cm|square centimetres"), ("area", 1, "square meter", "square m|square metre|square metres"), ("area", 10 ** 6, "square kilometer", "square km|square kilometre|square kilometres"),
             ("area", INCH ** 2, "square inch", "square in", "square inches"), ("area", (12 * INCH) ** 2, "square foot", "square ft", "square feet"), ("area", (36 * INCH) ** 2, "square yard", ""), ("area", (63360 * INCH) ** 2, "square mile", "square mi"),
             ("area", 43560 * (12 * INCH) ** 2, "acre", ""), ("area", 10 ** 4, "hectare", "ha"),
             ("time", F(1, 1000), "millisecond", "ms"), ("time", 1, "second", "sec|secs"), ("time", 60, "minute", "min|mins"), ("time", 3600, "hour", "hr|hrs"), ("time", 86400, "day", ""), ("time", 7 * 86400, "week", ""),
             ("years", 1, "month", ""), ("years", 12, "year", ""), ("years", 120, "decade", ""), ("years", 1200, "century", "", "centuries"),
             ("data", F(1, 8), "bit", ""), ("data", 1, "byte", ""), *(("data", 1000 ** n, name + "byte", x) for n, (name, x) in enumerate((("kilo", "kb"), ("mega", "mb|meg|megs"), ("giga", "gb|gig|gigs"), ("tera", "tb"), ("peta", "pb")), 1)),
             *(("data", 1024 ** n, name + "byte", x) for n, (name, x) in enumerate((("kibi", "kib"), ("mebi", "mib"), ("gibi", "gib"), ("tebi", "tib")), 1))):
    unit(*args)
WET = {f"{name}{s}": name for name in ("gallon", "quart", "pint", "cup", "fluid ounce", "tablespoon", "teaspoon") for s in ("", "s")} | {"floz": "fluid ounce", "tbsp": "tablespoon", "tsp": "teaspoon", "gal": "gallon"}
HEAT = {x: "C" for x in ("c", "celsius", "degrees c", "degrees celsius", "centigrade", "degrees centigrade", "degree celsius")} | {x: "F" for x in ("f", "fahrenheit", "degrees f", "degrees fahrenheit", "degree fahrenheit")} | {x: "K" for x in ("kelvin", "kelvins")}
HOT = dict(C="Celsius", F="Fahrenheit", K="kelvin")
either = lambda names: "|".join(sorted(map(re.escape, names), key=len, reverse=True))
A_UNIT = either({*NAMES, *(x.casefold() for x in NAMES), *WET, "ton", "tons"})
TOO = r"(?:in|into|to|as)"
AMOUNT = rf"(?:(?P<n>{N}|an?|1) )?(?P<of>{A_UNIT})(?:(?: and)? (?P<n2>\d+(?:\.\d+)?)(?: (?P<of2>inches|inch|in|ounces|ounce|oz|minutes|minute|seconds|second))?)?"
INTO = re.compile(rf"(?:(?:what is|what's|whats|convert|how much is|how much are|how long is|how far is) )?{AMOUNT} (?:converted )?{TOO} (?P<to>{A_UNIT})")
MANY = re.compile(rf"how many (?P<to>{A_UNIT}) (?:(?:is|are|are in|are there in|is in|in|make|make up|equal) {AMOUNT}|(?:does|do) {AMOUNT.replace('P<', 'P<x')} (?:have|make|equal|contain))")
DEGREES = re.compile(rf"(?:(?:what is|what's|whats|convert|how (?:hot|cold|warm|much) is) )?(?P<n>(?:- )?{N}) (?P<of>{either(HEAT)}|degrees) {TOO} (?P<to>{either(HEAT)})")
IN_MONTH = re.compile(rf"how many days (?:are |are there |does )?(?:in )?(?P<mon>{either(MONTHS)})(?: have)?(?: (?P<y>(?:19|20)\d\d))?")


def meant(name, land, dry=False):
    """The unit he named. A gallon is the one of his country, and it is said which. dry: ounces are a weight unless something else in it is a volume."""
    if name in WET or name in ("ounce", "ounces", "oz") and not dry:
        name = WET.get(name, "fluid ounce")
        if land in IMPERIAL and name in ("cup", "tablespoon", "teaspoon"):
            raise Off                               # these differ from book to book there
        return ("imperial " if land in IMPERIAL else "US ") + name
    if name in ("ton", "tons"):
        if land != US:
            raise Off
        return "US ton"
    return NAMES.get(name) or next(NAMES[x] for x in NAMES if x.casefold() == name)


def an(name):
    return ("An " if name[0] in "aeio" and not name.startswith("one") or name.startswith("hour") else "A ") + name


def called(n, key, first=False):
    _, _, one, many = UNITS[key]
    return an(one) if first and n == 1 else f"{given(n)} {one if abs(n) == 1 else many}"


def spread(seconds, key):
    """200 minutes in hours: "3 hours and 20 minutes", as nobody says 3.33 hours."""
    names, left, out = ["week", "day", "hour", "minute", "second"], seconds, []
    for name in names[names.index(key):]:
        n, left = divmod(left, UNITS[name][1])
        if n:
            out.append(called(n, name))
    return None if left else " and ".join(filter(None, (", ".join(out[:-1]), out[-1]))) if len(out) < 4 else None


def converted(t, land):
    if m := DEGREES.fullmatch(t):
        to, of = HEAT[m["to"]], HEAT.get(m["of"])
        if of is None:
            of = dict(C="F", F="C").get(to)
        if of in (None, to):
            return None
        n = num(m["n"])
        c = n if of == "C" else (n - 32) * 5 / 9 if of == "F" else n - F("273.15")
        if c < F("-273.15"):
            return None
        out = c if to == "C" else c * 9 / 5 + 32 if to == "F" else c + F("273.15")
        shape = lambda text, k: text + (" kelvin" if k == "K" else f" degrees {HOT[k]}")
        exact = (out * 100).denominator == 1
        return f"{shape(given(n), of)} is {'' if exact else 'about '}{shape(told(out if exact else F(round_half(out * 10), 10))[0], to)}.".capitalize().replace("celsius", "Celsius").replace("fahrenheit", "Fahrenheit")
    if m := IN_MONTH.fullmatch(t):
        k = MONTHS[m["mon"]]
        if k == 2 and not m["y"]:
            return "February has 28 days, and 29 in a leap year."
        return f"{when.MONTHS[k - 1].capitalize()} {m['y'] or ''}".strip() + f" has {calendar.monthrange(int(m['y'] or 2001), k)[1]} days."
    if m := INTO.fullmatch(t) or MANY.fullmatch(t):
        d = {k.removeprefix("x"): v for k, v in m.groupdict().items() if v}
        many = "in" if m.re is INTO else "many"
        a, b = d["of"], d["to"]
        wet = any(x in WET or UNITS.get(NAMES.get(x, ""), " ")[0] == "volume" for x in (a, b))
        if a in ("ounce", "ounces", "oz") and b in ("ounce", "ounces", "oz"):
            return None
        a, b = meant(a, land, not wet), meant(b, land, not wet)
        kind, much, one, _ = UNITS[a]
        if "n" not in d and (many == "in" and d["of"] != "foot" or d["of"] not in (one, one.casefold(), *WET)) and not (many == "many" and d["of"] in ("ton",)):
            return None                             # "miles in km" without a number
        n = F(1) if d.get("n") in (None, "a", "an") else num(d["n"])
        if n < 0 or a == b and "n2" not in d:       # "2 pounds 8 ounces to pounds" is a question
            return None
        total, start = n * much, called(n, a, True)
        if "n2" in d:                               # "5 feet 11", "2 pounds 3 ounces"
            small = dict(foot="inch", pound="ounce", hour="minute", minute="second").get(a)
            if not small or "of2" not in d and a != "foot" or "of2" in d and NAMES[d["of2"]] != small or (extra := num(d["n2"])) * UNITS[small][1] >= much or n.denominator > 1:
                return None
            total, start = total + extra * UNITS[small][1], f"{called(n, a)} {called(extra, small)}"
        if kind != UNITS[b][0]:
            if a == "year" and n == 1 and b in ("day", "week", "hour", "minute", "second"):
                return "A year has 52 weeks and 1 day, or 2 days in a leap year." if b == "week" else f"A year has {called(F(365 * 86400) / UNITS[b][1], b)}, and {told(F(366 * 86400) / UNITS[b][1])[0]} in a leap year."
            return None                             # a month in days, cups in grams: that depends
        value = total / UNITS[b][1]
        if kind == "time" and a != b and value.denominator > 1 and value > 1 and (mixed := spread(total, b)) if b in ("week", "day", "hour", "minute") else None:
            return f"{start} is {mixed}."
        if value >= MOST or value and value < F(1, 10 ** 6):
            return None
        out = about(value, 0 if value >= 10000 else 2) + " " + (UNITS[b][2] if value == 1 else UNITS[b][3])
        if b == "foot" and value < 10 and value.denominator > 1 and a in ("centimeter", "meter", "millimeter"):
            inches = round_half(total / INCH)
            out += f", or {called(F(inches // 12), 'foot')} {called(F(inches % 12), 'inch')}" * bool(inches % 12 and inches > 12)
        both = f"{start} is {out}."
        if kind == "data" and (step := (big := lambda k: next((i for i, x in enumerate(("byte", "kilobyte", "megabyte", "gigabyte", "terabyte", "petabyte")) if x == k), None if k != "bit" else 0))(a)) is not None and (other := big(b)) is not None and step != other:
            windows = value * F(1024, 1000) ** (step - other)
            both += f" The way Windows counts, it is {about(windows)}."
        return both
    return None


# ---- days ----------------------------------------------------------------------------
YEAR = r"(?:(?:19|20)\d\d|(?:19|20) \d\d)"
FEASTS = {"christmas": (12, 25), "christmas day": (12, 25), "christmas eve": (12, 24), "new year's eve": (12, 31), "new years eve": (12, 31), "new year's day": (1, 1), "new years day": (1, 1), "new year's": (1, 1), "new year": (1, 1), "new years": (1, 1),
          "halloween": (10, 31), "valentine's day": (2, 14), "valentines day": (2, 14), "valentine's": (2, 14), "saint patrick's day": (3, 17), "st patrick's day": (3, 17)}
MOVING = {"easter": 0, "easter sunday": 0, "good friday": -2, "easter monday": 1, "thanksgiving": None, "black friday": None}
EAST = ("-GR", "-CY", "-BG", "-RO", "-MD", "-RS", "-ME", "-MK", "-RU", "-BY", "-UA", "-GE")            # Easter is mostly on another Sunday there
FEAST = rf"(?:{either({*FEASTS, *MOVING})})"
DATE = rf"(?:(?P<mon>{either(MONTHS)}) (?:the )?(?P<d>\d\d?)(?: th)?|(?:the )?(?P<d2>\d\d?)(?: th)?(?: of)? (?P<mon2>{either(MONTHS)})|(?P<feast>{FEAST}))(?:(?: ,(?= (?:19|20)))? (?:in |of )?(?P<y>{YEAR}|this year|next year|last year))?"
SPAN = r"(?P<n>\d+|an?|a couple of) (?P<unit>days?|weeks?|months?|years?)"
DAYS = [(name, re.compile(rule)) for name, rule in (
    ("until", rf"how (?:many (?P<in>days|weeks)|long|much time)(?: (?:is it|is there|are there|are left|left|do i have|do we have|is left))?(?: from (?:now|today))? (?:until|till|til|to|before) {DATE}"),
    ("since", rf"how (?:many (?P<in>days|weeks)|long)(?: (?:is it|has it been|is it been))?(?: (?:passed|gone by))? since {DATE}"),
    ("ago", rf"how (?:many days|long) ago (?:was|is) {DATE}"),
    ("weekday", rf"(?:what|which) (?:day(?: of the week)?|weekday)(?: (?P<how>is|was|will|does|did))? (?:it on |it be on |on )?{DATE}(?: (?:be|be on|fall on|fall|on|land on))?"),
    ("when", r"(?:when|what (?:date|day)) (?P<how>is|was|will) " + DATE.replace("(?P<mon>", "(?P<mon>(?!)", 1).replace("(?P<mon2>", "(?P<mon2>(?!)", 1) + "(?: be)?"),
    ("when", r"when's (?P<how>)" + DATE.replace("(?P<mon>", "(?P<mon>(?!)", 1).replace("(?P<mon2>", "(?P<mon2>(?!)", 1)),
    ("between", rf"how many (?P<in>days|weeks)(?: are)?(?: there)? (?:between|from) {DATE} (?:and|to|until|till) {DATE.replace('P<', 'P<x')}"),
    ("away", rf"(?:what (?:date|day)(?: of the week)?|what's the (?:date|day)|what is the (?:date|day)|what will the date)(?: (?:is it|is|will it be|will be|be|it will be))? (?:in {SPAN}|{SPAN.replace('P<', 'P<y')} from (?:now|today))"),
    ("away", rf"what (?:date|day)(?: of the week)? was(?: it)? (?P<ago>){SPAN} ago"),
    ("after", rf"(?:what (?:date|day) is|what is|what's|when is) (?P<n>\d+|an?) (?P<unit>days?|weeks?) (?P<way>after|before) {DATE}"),
    ("near", r"(?:what|which) (?:day|date)(?: of the week)? (?:is|was|will)(?: it)? (?P<near>today|tomorrow|yesterday|the day after tomorrow)(?: be)?|(?:what's|what is) (?P<near2>today|tomorrow|yesterday|the day after tomorrow)(?:'s)?(?: date)?"),
    ("near", r"(?:what|which) (?:day|date)(?: of the week)? is it(?: today)?|(?:what's|what is) the (?:date|day)(?: today)?|what is the date of today|what is today|what's today"),
    ("near", r"what (?:day|date) is it (?P<near>tomorrow)"),
    ("number", r"(?:what|which) (?:(?:iso |calendar )?week|week number|(?:calendar )?week of the year)(?: (?:is it|is this|are we in|is it now|is it today))?|(?:what's|what is) the (?:current )?(?:(?:iso|calendar) )?week(?: number)?"),
    ("left", r"how many (?P<in>days|weeks) (?:are )?(?:left|remaining|remain|are left|are there left) (?:in |of )(?:the |this )?(?P<of>year|month)"),
    ("leap", rf"(?:is|was|will) (?P<y>{YEAR}|this year|next year|it)(?: be)? a leap year|when(?: is|'s) the next leap year"),
    ("which", r"what (?P<of>month|year) is (?:it|this)(?: now)?"))]


def easter(y):
    """The Sunday the western churches keep, by the usual reckoning."""
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    x = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * x) // 451
    return dt.date(y, (h + x - 7 * m + 114) // 31, (h + x - 7 * m + 114) % 31 + 1)


def feast(name, y, land):
    if name in FEASTS:
        return dt.date(y, *FEASTS[name])
    if MOVING[name] is not None:
        if land in EAST:
            raise Off
        return easter(y) + dt.timedelta(MOVING[name])
    if name == "thanksgiving" and land != US:
        raise Off                                   # Canada has another one
    return dt.date(y, 11, 22 + (3 - dt.date(y, 11, 22).weekday()) % 7 + (name == "black friday"))


def date_of(d, today, land, past=False):
    """(the date, was the year said). Without one it is the next such day, or with past the last one."""
    name, said_ = d.get("feast"), " ".join((d.get("y") or "").split())
    k, day = MONTHS.get(d.get("mon") or d.get("mon2") or ""), int(d.get("d") or d.get("d2") or 0)
    make = lambda y: feast(name, y, land) if name else dt.date(y, k, day)
    if said_:
        return make(today.year + dict(this=0, next=1, last=-1)[said_.split()[0]] if "year" in said_ else int(said_.replace(" ", ""))), True
    for y in range(today.year, today.year + (-9 if past else 9), -1 if past else 1):
        try:
            if (x := make(y)) >= today if not past else (x := make(y)) <= today:
                return x, False
        except ValueError:
            continue                                # February 29
    raise Off


def dated(day, today, week=True):
    """"Friday, June 5", with the year if that is not this one."""
    return (f"{when.DAYS[day.weekday()].capitalize()}, " if week else "") + f"{when.MONTHS[day.month - 1].capitalize()} {day.day}" + (f", {day.year}" if day.year != today.year else "")


def many(n, what="day"):
    return f"{n:,} {what}{'s' * (n != 1)}"


def in_weeks(n):
    return many(n) if n < 7 else many(n // 7, "week") + (f" and {many(n % 7)}" if n % 7 else "")


def days(t, now, land):
    """Everything about dates, or nothing."""
    today = now.date()
    name, m = next(((name, m) for name, rule in DAYS if (m := rule.fullmatch(t))), (None, None))
    if not m:
        return None
    d = m.groupdict()
    count = lambda n: in_weeks(n) if d.get("in") == "weeks" else many(n)
    called_ = lambda day: d["feast"].title().replace("'S", "'s") + (f" {day.year}" if d.get("y") and name in ("until", "since", "ago") else "") if d.get("feast") else dated(day, today, False)
    if name == "until":
        day, _ = date_of(d, today, land)
        n = (day - today).days
        left = lasts(dt.datetime.combine(day, dt.time()).timestamp() - now.timestamp()) if n == 1 and not d["in"] else count(n)          # "how long until New Year", on its eve: hours
        return None if n < 0 else f"{called_(day)} is today." if not n else f"{left} until {dated(day, today) if not d['feast'] else called_(day)}."
    if name in ("since", "ago"):
        day, _ = date_of(d, today, land, True)
        n = (today - day).days
        return None if n < 0 else f"{called_(day)} is today." if not n else f"{count(n)} since {dated(day, today, False)}." if name == "since" else f"{called_(day)} was {many(n)} ago."
    if name in ("weekday", "when"):
        past = d["how"] in ("was", "did")
        day, _ = date_of(d, today, land, past)
        if d["how"] == "will" and day < today:
            return None
        verb = "was" if day < today else "is"
        if day == today:
            return f"{called_(day)} is today, {when.DAYS[day.weekday()].capitalize()}."
        year = f", {day.year}" if day.year != today.year else ""
        return f"{called_(day)} {verb} on {dated(day, today)}." if d.get("feast") else f"{when.MONTHS[day.month - 1].capitalize()} {day.day}{year} {verb} a {when.DAYS[day.weekday()].capitalize()}."
    if name == "between":
        two = {k[1:]: v for k, v in d.items() if k[0] == "x"}
        ys = [x.get("y") for x in (d, two)]
        if bool(ys[0]) != bool(ys[1]):
            if not ys[1]:
                return None
            d["y"] = ys[1]                          # "from March 3 to June 5 2027"
        if any(ys):
            n = (date_of(two, today, land)[0] - date_of(d, today, land)[0]).days
        else:                                       # no year: only if it is the same in every year
            if d.get("feast") in MOVING or two.get("feast") in MOVING:
                return None
            found = set()
            for y in (2027, 2028):
                a, b = (date_of(dict(x, y=str(y)), today, land)[0] for x in (d, two))
                found.add((b - a).days if b >= a else (date_of(dict(two, y=str(y + 1)), today, land)[0] - a).days)
            n = found.pop() if len(found) == 1 else -1
        return f"{count(n)}." if n >= 0 else None
    if name == "away":
        n, unit_ = next((d[k + "n"], d[k + "unit"]) for k in ("", "y") if d.get(k + "n"))
        n = 1 if n in ("a", "an") else 2 if "couple" in n else int(n)
        n = -n if "ago" in d else n
        if abs(n) > 40000:
            return None
        if unit_[0] in "my":
            k = today.year * 12 + today.month - 1 + n * (12 if unit_[0] == "y" else 1)
            day = dt.date(k // 12, k % 12 + 1, today.day)           # a month from January 31 is no day at all
        else:
            day = today + dt.timedelta(n * (7 if unit_[0] == "w" else 1))
        return f"{'That was' if n < 0 else 'That is'} {dated(day, today)}."
    if name == "after":
        n = (1 if d["n"][0] == "a" else int(d["n"])) * (7 if d["unit"][0] == "w" else 1)
        if n > 40000:
            return None
        past = d["way"] == "after" and date_of(d, today, land, True)[0] + dt.timedelta(n) >= today           # in April, 90 days after March 3 is this June
        return f"That is {dated(date_of(d, today, land, past)[0] + dt.timedelta(n if d['way'] == 'after' else -n), today)}."
    if name == "near":
        near = d.get("near") or d.get("near2") or "today"
        day = today + dt.timedelta({"today": 0, "tomorrow": 1, "yesterday": -1}.get(near, 2))
        return f"{near[0].upper() + near[1:]} {'was' if near == 'yesterday' else 'is'} {dated(day, today)}."
    if name == "number":
        return f"It's week {today.isocalendar()[1]}, counted the ISO way, with weeks that begin on Monday."
    if name == "left":
        last = dt.date(today.year, 12, 31) if d["of"] == "year" else dt.date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
        n = (last - today).days
        return f"{count(n)} after today." if n else f"None, today is the last day of the {d['of']}."
    if name == "leap":
        if "next leap" in t:
            y = next(y for y in range(today.year + 1, today.year + 9) if calendar.isleap(y))
            return f"The next leap year is {y}."
        y = today.year + (d["y"] == "next year") if d["y"] in ("it", "this year", "next year") else int(d["y"].replace(" ", ""))
        return f"{'Yes' if calendar.isleap(y) else 'No'}, {y} {'was' if y < today.year else 'is'} {'' if calendar.isleap(y) else 'not '}a leap year."
    return f"It's {when.MONTHS[today.month - 1].capitalize()} {today.year}." if d["of"] == "month" else f"It's {today.year}."


# ---- the clock -------------------------------------------------------------------------
LEFT = re.compile(r"how (?:long|much (?:time|longer)|many (?P<in>minutes|hours))(?: (?:is it|is there|are there|is left|are left|left|do i have|do we have))? (?:until|till|til|to|before) (?P<at>.+)")
RANGE = re.compile(r"how (?:long|much time|many (?P<in>minutes|hours))(?: (?:is it|is there|are there|is|are))? (?P<way>from|between) (?P<two>.+)")
LATER = re.compile(r"(?:what time|what's the time|what is the time)(?: (?:is it|will it be|it will be|will be))? (?:in )?(?P<n>\d+(?:\.\d+)?|an?) (?P<unit>minutes?|mins?|hours?)(?: and (?P<n2>\d+) minutes?)?(?P<from> from now)?")
EARLIER = re.compile(r"what time was it (?P<n>\d+(?:\.\d+)?|an?) (?P<unit>minutes?|mins?|hours?) ago")
NOW = re.compile(r"what time is it(?: now| right now)?|(?:what's|what is) the (?:current )?time(?: now| right now)?|what's the time")


def hands(text):
    """A time of day he named: (hour, minute, is it clear which half of the day). A bare "5" could be anything."""
    m = when.TIME.fullmatch(re.sub(r"(?<=\d) oh? (?=[1-9]\b)", " 0", text.replace("oclock", "o'clock")))          # "12 oh 5 pm"
    if not m or m["at"] or m["both"] or not (m["m"] or m["noon"] or m["oc"] or m["off"] or m["part"] or m["h2"]) or m["part"] not in (None, "am", "pm"):
        return None
    got = when.of_time(m)
    if not got:
        return None
    h, minute, part, sure = got
    if part in ("am", "pm"):
        if not 1 <= h <= 12:
            return None
        return h % 12 + 12 * (part == "pm"), minute, True
    return h, minute, sure


def lasts(seconds, unit_=None):
    n = round(seconds / 60)
    if unit_ == "minutes":
        return many(n, "minute")
    return " and ".join(x for x in (n >= 60 and many(n // 60, "hour"), n % 60 and many(n % 60, "minute")) if x) or "less than a minute"


def clocks(t, now):
    stamp = now.timestamp()
    if NOW.fullmatch(t):
        return f"It's {when.clock(stamp, False)}."
    if m := EARLIER.fullmatch(t) or LATER.fullmatch(t):
        d = m.groupdict()
        if m.re is LATER and not (" in " in t or d["from"]) or d.get("n2") and not d["unit"].startswith("h"):
            return None
        n = (F(1) if d["n"][0] == "a" else num(d["n"])) * (3600 if d["unit"][0] == "h" else 60) + 60 * int(d.get("n2") or 0)
        if n > 7 * 86400:
            return None
        return f"It was {when.clock(stamp - float(n), True, stamp)}." if m.re is EARLIER else f"It will be {when.clock(stamp + float(n), True, stamp)}."
    if m := LEFT.fullmatch(t):
        if not (got := hands(m["at"])):
            return None
        h, minute, sure = got
        ways = [h] if sure else [h % 12, h % 12 + 12]
        at = min(x for k in (0, 1) for hour in ways if (x := dt.datetime.combine(now.date() + dt.timedelta(k), dt.time(hour, minute)).timestamp()) > stamp)
        if (dt.datetime.fromtimestamp(at).hour, dt.datetime.fromtimestamp(at).minute) not in [(x, minute) for x in ways]:
            return None                         # 2:30 in the night the clocks go forward: there is none
        return f"{lasts(at - stamp, m['in'])} until {when.clock(at, False)}.".capitalize().replace(" am.", " AM.").replace(" pm.", " PM.")
    if m := RANGE.fullmatch(t):
        cuts = re.finditer(r" (?:to|until|till) " if m["way"] == "from" else " (?:and|to|until|till) ", m["two"])
        ways = [(a, b) for x in cuts if (a := hands(m["two"][:x.start()])) and (b := hands(m["two"][x.end():]))]            # "a quarter to noon to 1 pm": which "to" is it?
        if len(ways) != 1:
            return None
        a, b = ways[0]
        if a == b or a[2] != b[2] or not a[2] and (a[0] * 60 + a[1]) >= (b[0] * 60 + b[1]):
            return None                             # "from 11:30 to 2:15": which halves of the day?
        return f"{lasts(60 * (((b[0] - a[0]) * 60 + b[1] - a[1]) % 1440), m['in'])}.".capitalize()
    return None


# ---- all of it ---------------------------------------------------------------------------
def answer(text, now=None, land=None, bare=True):
    """What is said, or None: then it is for the brain. bare: may "17 times 23" stand there without a question around it?"""
    if tongue.code != "en" or not (got := said(str(text))):
        return None
    (t, joined), now = got, now or dt.datetime.now()
    t = re.sub(r"^what (?=[\d(-])(.+) is$", r"what is \1", t)            # "can you tell me what 17 times 23 is"
    if not (bare or re.match(r"(?:what|how|when|which|is|calculate|compute|convert)\b", t)):
        return None
    if re.fullmatch(r"(?:what is |what's |whats )?\d+(?:[-/]\d+)+", words_of(str(text)) or ""):
        return None                                 # 24/7, 9/11, a score, a phone number
    land = lands() if land is None else land
    try:
        back = clocks(t, now) or days(t, now, land) or converted(t, land) or summed(t, joined)
        return back and back[0].upper() + back[1:]
    except ZeroDivisionError:
        return "You can't divide by zero."
    except (Off, ValueError, OverflowError):        # a day that does not exist, a number too big to say
        return None


class Sums:
    DO = {"sums"}
    PROMPT = ""                         # the planner never has to know
    WHOLE = True                        # his words as they were written: "1.5", "20%", "17 * 23"

    def __init__(self, host):
        self.host = host

    def quick(self, text, window):
        his = getattr(getattr(self.host, "terppilot", None), "open", False) is True          # we asked him something: "12 plus 3" may be the answer to that
        calculator = re.search(r"(?i)calc|excel|soffice", str(getattr(window, "app", "") or ""))         # and there he may want it in the window
        if not (back := answer(text, bare=not his and not calculator)):
            return None
        plain = said(str(text))[0]              # without the "hey" and the "thanks", if that is still the same question
        return dict(do="sums", of=plain if answer(plain) == back else text, aloud=True)

    def serve(self, step, window):
        if len(tongue.parts(getattr(self.host.terppilot, "goal", "") or "")) > 1:
            raise Unsure("there is more to it than that")            # the brain does the whole of it, as before
        back = answer(step.get("of") or "")
        if not back:
            raise Unsure("that is not one sum")
        return back

    def told(self, step):
        return "Worked it out"

    def stop(self):
        pass

    def close(self):
        pass
