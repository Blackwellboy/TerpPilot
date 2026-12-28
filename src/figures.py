"""Numbers, dates, money and addresses as a person would type them. Some ears write "three thirty pm" and "sam dot lee at example dot com", letter by letter as it was said.

written() in dictate.py asks for it, before and after it puts right what was corrected. English only, rules only, no model. What decides:

  words     a count from zero to twelve in plain talk (two friends, five minutes, one of them), a number that begins a sentence, a vague one (a hundred, a million,
            two or three miles), half past six, ten to one, two thirds of them, three o'clock, sayings, and names: a number with a capital in the middle of a sentence
  figures   from thirteen up (25 chairs, 1,200, 105,000, 2 million, the 21st century), and any number beside a unit, a percent sign, a page or a room (5 kilometers, 20%, page 3)
  a form    of their own, also where a sentence begins: 3:30 PM, $25.50, December 25, 2026, the 5th of May, 555-1234, version 2.1.3, sam.lee@example.com, example.com/docs
  as heard  what has its figures already, and everything that can be read in two ways: "at one point five people left", "it costs nineteen ninety nine"

The words around a number stay as they were said: "to" becomes no dash and "kilometers" no "km". A number that is still growing only ever changes itself: 20, 25, $25, $25.50.
"""
from lazy import re

from words import DIGITS

SMALL = [w for w, n in DIGITS.items() if 0 < int(n) < 10]
ONE, TEEN, TEN = "(?:" + "|".join(SMALL) + ")", "(?:" + "|".join(w for w, n in DIGITS.items() if 9 < int(n) < 20) + ")", "(?:" + "|".join(w for w, n in DIGITS.items() if int(n) > 19) + ")"
SCALES = dict(thousand=1000, million=10 ** 6, billion=10 ** 9, trillion=10 ** 12)
SCALE = "(?:" + "|".join(SCALES) + ")"
TWO = rf"(?:{TEN}(?:[- ]{ONE}\b)?|{TEEN}|{ONE})"                                     # one to ninety-nine
ANY = rf"(?:{TEN}|{TEEN}|{ONE}|zero|hundred|{SCALE})"
# Any row of number words. Whether it is one number is for value() to say: "twenty five fifteen" is none, and stays.
CARD = rf"(?:(?:a(?= (?:hundred|{SCALE})\b)|{TEN}|{TEEN}|{ONE}|zero)\b(?:[- ](?:(?:(?<=hundred )|(?<=thousand )|(?<=llion ))and )?{ANY}\b){{0,24}})"
D = rf"(?:{ONE}|zero|oh)"
TAIL = rf"(?:{D}\b(?: {D}\b)*|{TWO}\b)"                                              # what follows "point": "one four" and "twenty five"
QTY = rf"(?:{CARD}(?: point {TAIL}| and (?:a|one) half\b| and (?:a|one) quarter\b| and three quarters\b)?(?: {SCALE}\b)?)"
FIRSTS = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split(), 1)}
TIETH = {w[:-1] + "ieth": int(n) for w, n in DIGITS.items() if int(n) > 19}
ORD = rf"(?:{TEN}[- ](?:{'|'.join(list(FIRSTS)[:9])})|{'|'.join([*TIETH, *sorted(FIRSTS, key=len, reverse=True)])})\b"
B, E = r"(?<![\w@./:$€£-])", r"(?![\w@/])"
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DAYS = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
YEAR = rf"(?:(?:sixteen|seventeen|eighteen|nineteen|twenty)[- ](?:oh[- ]{ONE}|{TEEN}|{TEN}(?:[- ]{ONE})?)\b|two thousand\b(?: (?:and )?{TWO}\b)?)"
CUES = r"(?:(?:oh|uh|wait|no|sorry|actually|well|or rather|i mean|i meant|make (?:that|it)|change (?:that|it) to)[,.]? )"
WRONG = rf"[,!\u2014]? (?={CUES}*(?:no|sorry|wait|i mean|i meant|make|change)\b){CUES}+"              # they put it right: "twenty dollars, no, thirty"
# Nothing that is counted comes next: "at nine thirty we" is a time, and "at nine thirty people" is not.
FREE = rf"(?=\s*(?:[.,;:!?)\"\u201d\u2014\n]|$)|\s+(?:and|or|to|until|till|from|through|on|in|at|by|for|if|because|so|but|when|before|after|with|please|instead|tomorrow|today|tonight|sharp|then|than|as|is|was|are|will|works?|we|i|he|she|they|you|it|this|that|next|every|{DAYS})\b)"

FREE_SUM = FREE.replace("and|or|", "and|or|per|each|a|an|", 1)
BEFORE = re.compile(rf"(?:\b(?:{ANY}|point|oh|double|triple)(?: (?:and|or|to|by|through))?[ -]|\d(?: [AP]M)? )$", re.I)
ENDS = re.compile(r" (?:and|or|to|through) ")          # "nineteen ninety to nineteen ninety five": this rule has just written the first one, so it may write the second
HEADING = re.compile(r"\b(?:heading (?:level )?(?:one|two|three)|(?:bullet|sub|next)[ -]?point|check ?box) $", re.I)         # that number is the size of the heading, and that point is no decimal one
BEHIND = re.compile(rf"[ -](?:(?:{ANY}|{ORD}|double|triple)\b|(?:oh|point) {ANY}\b|something|odd|ish\b|fold\b)", re.I)
POINT = re.compile(r"\b(?:at|from|to|this|that|any|every|than|only|not|by|on|the|up|make|made|makes)(?: about)? $", re.I)       # "at one point five people left"
START = re.compile(r"(?:^|[.!?]|\n|\n-)[\s\"'(\u201c]*$")


# ---- the values -----------------------------------------------------------------
def value(said):
    """"one hundred and five thousand" is 105000. Nothing when it is no one number: "one thousand two thousand", "twenty fifteen"."""
    total, part, last, was = 0, 0, 10 ** 15, ""
    words = [w for w in re.findall(r"[a-z]+", said.casefold()) if w != "and"]
    for w in words:
        if w == "a":
            part = 1
        elif w in DIGITS:
            n = int(DIGITS[w])
            if was in ("one", "teen") or was == "ten" and not 0 < n < 10 or not n and len(words) > 1:
                return None
            part, was = part + n, "ten" if n > 19 else "one" if n < 10 else "teen"
        elif w == "hundred":
            if not 0 < part < 100 or was == "hundred":
                return None
            part, was = part * 100, "hundred"
        elif w in SCALES:
            if SCALES[w] >= last or not part:
                return None
            total, part, last, was = total + part * SCALES[w], 0, SCALES[w], "scale"
        else:
            return None
    return total + part


def run(said):
    """Figures read out one after the other: "double five oh" is 550."""
    out, times = "", 1
    for w in re.findall(r"[a-z]+", said.casefold()):
        if w in ("double", "triple"):
            times = 2 if w == "double" else 3
        else:
            out, times = out + ("0" if w == "oh" else DIGITS[w]) * times, 1
    return out


def tail(said):
    """What stands behind the point. "Three point eleven" is 3.11, "three point one four" is 3.14."""
    ones = all(len(DIGITS.get(w, "0")) == 1 for w in re.findall(r"[a-z]+", said.casefold()))
    if ones:
        return run(said)
    n = value(said)                             # "nineteen ninety" is no single number: 19 and 90
    return str(n) if n is not None else "".join("0" if w.casefold() in ("oh", "zero") else str(value(w)) for w in re.findall(rf"\b(?:{TWO}|zero|oh)\b", said, re.I))


HALF = re.compile(r" (?:point (.+?)|and (?:(a|one) (half|quarter)|(three) quarters))(?: (thousand|million|billion|trillion))?$", re.I)


def amount(said):
    """A quantity in figures: 2.5 million, 3.5, 1,200. Nothing when it is none."""
    m = HALF.search(said)
    if m:
        n, part = value(said[:m.start()]), tail(m[1]) if m[1] else "75" if m[4] else dict(half="5", quarter="25")[m[3].casefold()]
        if n is None:
            return None
        scale = (m[5] or "").casefold()
        return f"{round(float(f'{n}.{part}') * 1000):,}" if scale == "thousand" else f"{n:,}.{part}" + (scale and " " + scale)
    n, words = value(said), said.casefold().split()
    if n is None:
        return None
    if words[-1] in ("million", "billion", "trillion") and not any(w in SCALES for w in words[:-1]):
        return f"{n // SCALES[words[-1]]:,} {words[-1]}"
    return f"{n:,}"


def nth(said):
    words = re.findall(r"[a-z]+", said.casefold())
    return sum(FIRSTS.get(w) or TIETH.get(w) or int(DIGITS[w]) for w in words)


def th(n):
    return f"{n}" + ("th" if 10 < n % 100 < 14 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def year(said):
    words = re.findall(r"[a-z]+", said.casefold())
    if words[0] == "two":
        return str(value(said))
    return DIGITS[words[0]] + f"{sum(int(DIGITS.get(w, 0)) for w in words[1:]):02}"


def starts(m):
    return bool(START.search(m.string[max(0, m.start() - 12):m.start()] if m.start() > 12 else m.string[:m.start()]))


def begins_with_a(said):
    return said[:2].casefold() == "a "


def name(m, g=0):
    """A capital in the middle of a sentence: Twenty One Pilots, Fifty Cent."""
    return m[g][0].isupper() and not starts(m) or bool(re.search(r"[ -][A-Z]", m[g]))


TIED = re.compile(rf"\b{ANY} {ANY}-(?!{ANY}\b)[a-z]", re.I)          # "fifty five-dollar bills" are fifty of them, and "twenty five-year plans" twenty
FEW = re.compile(rf"\b(?:{ONE}|{TEEN}), $", re.I)                   # "two, three hundred dollars" is a guess, and no row


def split_up(m):
    """Do these number words belong to two numbers? Then all of them stay as they were said."""
    text = m.string
    if (tied := TIED.search(text, m.start(), m.end() + 2)) and tied.start() < m.end():
        return True
    return bool(FEW.search(text[max(0, m.start() - 12):m.start()]) and re.match(rf"{ONE} (?:hundred|{SCALE})\b", m[0], re.I))


def swap(rule, make, text):
    """Like re.sub, but where make() says None the text stays, and what comes one word later gets its turn."""
    out, last, at = [], 0, 0
    while m := rule.search(text, at):
        new = None if make is not label and BEFORE.search(text[max(0, m.start() - 20):m.start()]) and not (last and ENDS.fullmatch(text, last, m.start())) and not HEADING.search(text[max(0, m.start() - 24):m.start()]) or re.match(r"one point\b", m[0], re.I) and POINT.search(text[max(0, m.start() - 20):m.start()]) else make(m)
        if new is not None and make is not label and split_up(m):
            new = None
        if new is None:
            at = re.compile(r"\w+|\W").match(text, m.start()).end()
            continue
        out += [text[last:m.start()], new]
        last = at = m.end()
    return "".join(out) + text[last:]


def rule(pattern):
    return re.compile(pattern, re.I)


# ---- addresses --------------------------------------------------------------------
SURE = "com|org|edu|gov|io|dev|app|ai|uk|de|fr|es|pt|nl|eu|ca|au|info|biz|tv|test|ch|pl|se|dk|co|gg|xyz|cloud|online"
RISKY = "net|it|me|us|no|be|in|at|to|so"                         # these are words too, so they need a sign that an address is meant: "put a dot in"
FILES = "py|js|ts|html|css|json|txt|md|pdf|docx|xlsx|pptx|csv|png|jpg|jpeg|svg|exe|zip|toml|yaml"
LINK = r"(?:dash|hyphen|underscore|dot|plus)"
HOST = rf"[a-z\d]+(?:-[a-z\d]+)*(?: (?:dash|hyphen) [a-z\d]+)*(?:(?: dot |\.)[a-z\d-]+(?: (?:dash|hyphen) [a-z\d-]+)*){{0,8}}?(?: dot |\.)(?:{SURE}|{RISKY})\b(?:(?: dot |\.)(?:uk|au|br|nz|jp)\b)?"
MAIL = rule(rf"(?<![\w@.])(?P<me>[a-z\d]+(?:[._+-][a-z\d]+)*(?: (?:dash|hyphen|underscore|dot|plus) [a-z\d]+){{0,8}}(?P<n>(?>(?: (?:{TWO}|zero|oh)\b){{1,24}}))?) (?P<at>at|at[- ]sign) (?P<host>{HOST})(?![\w@])")
MAIL_CUE = re.compile(r"\b(?:e-?mail(?: address)?|mail|address|write|cc|bcc|contact|reach|send(?: (?:it|this|that|them))?|forward(?: (?:it|this|that|them))?|invite|account|log ?in)(?: (?:is|was|to|at|as|with|address|me|him|her|us|them))*[:,]? $|\bto $", re.I)
NOBODY = re.compile(r"(?:me|us|him|her|it|them|you|this|that|these|those|here|there|is|are|was|were|be|look|looks|shop|meet|buy|bought|work|works|read|see|saw|find|found|visit|check|sign|up|in|out|on|log|order|watch|listen|start|apply|register|join|book|stay|go|live|stop|online|store|site|website|page|more|info|details|free|help|support team|people|and|or|not|now|today|one|sale|time|stuff|things|job|account|\w+(?:ing|ed|able|ly))$", re.I)
WEB = rule(rf"(?<![\w@.,-])(?P<pre>(?:https?(?: colon |:)(?:(?: ?(?:forward )?slash){{2}} |//))?(?:(?:www|w w w)(?: dot |\.))?)(?P<host>{HOST})(?P<path>(?: (?:forward )?slash(?: (?!(?:and|or|slash|forward)\b)[a-z\d]+(?: {LINK} [a-z\d]+)*)?|/[\w./-]*)*)(?![\w@])")
FILE = rule(rf"(?<![\w@.-])(?P<what>[a-z][\w-]*(?: (?:dash|hyphen|underscore) [a-z\d]+)*) dot (?P<end>{FILES})\b(?! dot\b)")
NOT_HOST = {"a", "an", "the", "this", "that", "each", "every", "one", "polka", "and", "or", "of", "with", "in", "no", "any", "some", "to", "for", "is", "early", "old", "red", "black", "blue", "green", "white", "little", "big", "small", "tiny", "first", "last", "single", "on", "at", "my", "use", "from", "another"}
NOT_HOST_AT = re.compile(rf"(?:{'|'.join(NOT_HOST)})(?: dot\b|\.)", re.I)            # "my dash shop dot com" is one
BUBBLE = re.compile(r" (?:bubble|boom|bust|era|crash|days|years|compan|start-?ups?|craze|millionaire)", re.I)


def signs(said):
    """An address as it is written: small letters, and signs for their names."""
    said = re.sub(rf"(?: (?:{TWO}|zero|oh)\b)+$", lambda m: tail(m[0]), said, flags=re.I) if not re.search(r" (?:dash|hyphen|underscore|dot|plus) \w+$", said, re.I) else said
    for word, sign in (("dash|hyphen", "-"), ("underscore", "_"), ("dot", "."), ("plus", "+"), ("(?:forward )?slash", "/")):
        said = re.sub(rf" ?\b(?:{word})\b ?", sign, said, flags=re.I)
    return re.sub(r"\s", "", said).lower()


SPELT = re.compile(r"(?<![\w-])(?:[a-z]-){2,}[a-z](?![\w-])", re.I)          # "J-O-H-N" was spelled out. "J dash O dash" was said


def spelt(said):
    return SPELT.sub(lambda m: m[0].replace("-", ""), said)


def mail(m):
    me, before = m["me"], m.string[:m.start()]
    if NOT_HOST_AT.match(m["host"]) or me.split()[0].casefold() in NOT_HOST:
        return None
    if not re.search(r"[a-z]", me, re.I) or re.fullmatch(rf"(?: ?{ANY}\b)+", me, re.I):
        return None
    if re.search(rf"(?: dot |\.)(?:{SURE})$", me, re.I) and not MAIL_CUE.search(before[-40:]):
        return None                                 # "example.com at example.org" are two places
    parts = bool(re.search(r"[._+\d]| (?:dash|hyphen|underscore|dot|plus) ", me) or m["n"])
    if m["at"].casefold() == "at" and not parts and (NOBODY.match(me) or not (MAIL_CUE.search(before[-40:]) or starts(m) and re.match(r"[.!?]?(?:\s|$)", m.string[m.end():]))):
        return None                                 # "we met Sam at example.com", "look at example.com"
    return signs(spelt(me)) + "@" + signs(spelt(m["host"]) if " dot " in m["host"].casefold() else m["host"])


def web(m):
    host, before = m["host"], m.string[:m.start()]
    last = re.search(r"[a-z]+$", host, re.I)[0].casefold()
    if " " not in m[0] and not m["path"] or NOT_HOST_AT.match(host) or re.match(r"[\d.-]+(?: dot|\.)", host) or BUBBLE.match(m.string[m.end():]):
        return None
    if re.search(rf"^(?:{RISKY})$", last) and not m["pre"] and (" dot " not in host.casefold() or "/" not in m["path"] and not re.search(r"slash", m["path"], re.I) and not re.search(r"\b(?:visit|website|site|url|link|domain)(?: is)?[:,]? $", before, re.I)):
        return None
    if " " not in m[0]:
        return None                                 # it is written well already
    pre = re.sub(r" ", "", re.sub(r"(?: ?(?:forward )?slash){2} ", "//", re.sub(r" colon ", ":", m["pre"], flags=re.I), flags=re.I))
    host = re.sub(r"(?i)^w-w-w(?=\.)", "www", spelt(host) if " dot " in host.casefold() else host)
    return re.sub(r"(?i)(?<=w)dot", ".", pre).lower() + signs(host) + (signs(m["path"]) if " " in m["path"] else m["path"])


def file(m):
    what = m["what"].split()
    return None if what[0].casefold() in NOT_HOST else re.sub(r" (?:dash|hyphen) ", "-", re.sub(r" underscore ", "_", m["what"], flags=re.I), flags=re.I) + "." + m["end"].lower()


# ---- read out figure by figure -------------------------------------------------------
ITEM = rf"(?:(?:double|triple) )?{D}\b"
RUN = rule(rf"{B}(?P<plus>plus )?(?P<free>(?:one )?(?:eight|nine) hundred,? (?={ITEM}(?:,?[ -]{ITEM}){{5}}))?(?P<run>{ITEM}(?:,?[ -]{ITEM}){{2,}}){E}")
RUN_CUE = re.compile(r"\b(?:code|pin|extension|number|phone|cell|mobile|password|id|zip|postcode|dial|call|digits)(?: (?:is|was|me|at|on|ends (?:in|with)))*[:,]? $", re.I)
WELL_KNOWN = {"nine one one": "911", "four oh four": "404", "one oh one": "101"}


def figures_read(m):
    said, text = m["run"], m.string
    if said.casefold() in WELL_KNOWN and not BEHIND.match(text, m.end()):
        return None if starts(m) or name(m) or m["plus"] else WELL_KNOWN[said.casefold()]
    n, cue = run(said), RUN_CUE.search(text[max(0, m.start() - 40):m.start()])
    if not cue and (was := re.search(rf"(?<![\w.,:$-])(\d{{3,}}|{D}(?: {D}){{2,}}){WRONG}$", before := text[max(0, m.start() - 80):m.start()], re.I)):
        cue = was[1].isdigit() or RUN_CUE.search(before[:was.start()])          # "the code is four two one, no, four two two"
    if "," in said and len(n) < 7 and not cue:
        return None                                 # "six four, six three" is a score, and "one oh one, two oh four" are two rooms
    count = "".join(str(int(n[0]) + i) for i in range(len(n)))[:len(n)]
    if len(n) < (3 if cue else 4) or said.count(",") > len(n) // 3 or not cue and (n == count or n[::-1] == "".join(str(int(n[-1]) + i) for i in range(len(n)))[:len(n)]):
        return None                                 # somebody counts, up or down
    if "," in said and not cue and n[:len(n) // 2] == n[len(n) // 2:]:
        return None                                 # "one two, one two, is this on?"
    if said[:2].casefold() == "oh" and len(n) < 6 and not cue or re.match(r" of\b", text[m.end():]) or name(m, "run") and not starts(m):
        return None
    if BEHIND.match(text, m.end()):                 # "five five five twelve thirty four": which figures are meant is not plain
        return None
    free = ("1-" if m["free"].casefold().startswith("one ") else "") + ("800-" if "eight" in m["free"].casefold() else "900-") if m["free"] else ""
    if m["plus"]:
        return "+" + n if len(n) > 7 else None
    if free:
        return free + f"{n[:3]}-{n[3:]}" if len(n) == 7 else None
    return f"{n[:3]}-{n[3:]}" if len(n) == 7 else f"{n[:3]}-{n[3:6]}-{n[6:]}" if len(n) == 10 and n[0] != "0" else f"1-{n[1:4]}-{n[4:7]}-{n[7:]}" if len(n) == 11 and n[0] == "1" else n


GROUP = rf"(?:{D}(?: {D}\b)+|{CARD})"
VERSION = rule(rf"{B}(?P<v>(?:version|release|python|ios|android) )?(?P<n>{GROUP}(?P<more>(?: (?:point|dot) {GROUP})+)){E}")


def version(m):
    """2.1.3, an address of a PC, and "version three dot two". One "point" alone is a decimal and has its own rule."""
    if len(re.findall(r" (?:point|dot) ", m["more"], re.I)) < 2 and not m["v"]:
        return None
    parts = re.split(r" (?:point|dot) ", m["n"], flags=re.I)
    return (m["v"] or "") + ".".join(run(p) if re.fullmatch(rf"{D}(?: {D})*", p, re.I) else str(value(p)) for p in parts)


# ---- dates and times -------------------------------------------------------------------
DATE = rule(rf"{B}(?P<month>{MONTHS})(?: the)? (?:(?P<nth>{ORD})|(?P<day>{TWO}\b)|(?P<was>[123]?\d(?=,? {YEAR})))(?:(?P<to> (?:to|through|and|until) (?:the )?)(?P<nth2>{ORD})(?! (?:of|time)\b))?(?:,? (?P<year>{YEAR}))?{E}")
DATE_CUE = re.compile(rf"(?:\b(?:on|by|until|till|before|after|since|due|{DAYS}),? )$", re.I)
OF = rule(rf"{B}(?P<nth>{ORD}) (?:of )?(?P<month>{MONTHS})\b(?:,? (?P<year>{YEAR}))?{E}")
SLASH = rule(rf"{B}(?P<a>{TWO}) slash (?P<b>{TWO})\b(?: slash (?:(?P<year>{YEAR})|(?P<c>{TWO})\b))?{E}")


def date(m):
    month, said, day, to, until, before, after = m["month"], m["nth"], m["day"], m["to"], m["nth2"], m.string[max(0, m.start() - 20):m.start()], m.string[m.end():]
    if re.match(r" be with\b", after, re.I):
        return None                                 # "May the fourth be with you"
    verb = month.casefold() in ("may", "march", "august") and (month[0].islower() or starts(m) and month.casefold() != "august")
    cue, n = DATE_CUE.search(before), nth(said) if said else value(day) if day else int(m["was"])
    if not 0 < n < 32 or until and not n < nth(until) < 32:
        return None
    if verb and re.search(r"\b(?:i|we|you|they|he|she|it|this|that|who|which|there|to) $", before, re.I) or verb and not cue and not m["year"] and (not said or n < 3 or re.match(r" (?:part|world|wheel|person)", after, re.I)):
        return None                                 # "it may second that", "we march five miles", "may third parties"
    if day and (not m["year"] and (not re.match(FREE, after, re.I) or re.search(r"\b(?:in|since|during|of|last|next|this|every|each) $", before, re.I)) or BEHIND.match(after)):
        return None                                 # "in June five people left"
    if said and re.match(r"-|[ -](?:time|place|half|quarter|class|hand|grade|floor|week|weekend|thing)\b", after, re.I) or name(m, "month") and (said or day or "x")[0].isupper() and re.match(r" [A-Z]", after):
        return None
    out = month.capitalize() + " " + str(n) + (re.sub(r" the $", " ", to, flags=re.I) + str(nth(until)) if until else "")
    return out + (", " + year(m["year"]) if m["year"] else "")


def of(m):
    n, before = nth(m["nth"]), m.string[max(0, m.start() - 12):m.start()]
    if n > 31 or re.search(rf"\b{ORD} (?:and|or|to) $", m.string[max(0, m.start() - 24):m.start()], re.I) or re.search(r"\ba $", before, re.I) or re.match(r"(?:\w+ )*?may$", m[0], re.I) and " of " not in m[0].casefold() or " of " not in m[0].casefold() and not re.search(r"\b(?:the|on|by|until) $", before, re.I):
        return None                                 # "a fifth of March", "the first may be"
    return th(n) + (" of " if " of " in m[0].casefold() else " ") + m["month"].capitalize() + (" " + year(m["year"]) if m["year"] else "")


HOUR = rf"(?:ten|eleven|twelve|{ONE})"
MINUTE = rf"(?:oh[- ]{ONE}|{TEEN}|(?:twenty|thirty|forty|fifty)(?:[- ]{ONE})?)\b"
AP = r"(?P<ap>[ap])(?:\.m(?P<dot>\.)?| ?m\b)(?! i\b)"
CLOCK = rule(rf"{B}(?:(?P<h0>{HOUR})(?: (?P<m0>{MINUTE}))?(?P<to> (?:to|until|till|and|or|through) ))?(?P<h>{HOUR})\b(?:[ :](?P<m>{MINUTE}))?,? {AP}(?!\w)")
TIME = rule(rf"(?<![\w-])(?P<cue>(?:at|by|until|till|before|after|around|since|from|\d:\d\d (?:to|and|or|until|till)) )(?P<h>{HOUR}) (?P<m>{MINUTE}){FREE}(?!{WRONG})")
SOON = rule(rf"{B}(?P<h>{HOUR}) (?P<m>{MINUTE})(?= (?:tomorrow|tonight|today|(?:on )?{DAYS}|in the (?:morning|afternoon|evening))\b)")
MINUTES_TO = re.compile(r"\b(?:five|ten|twenty|twenty[- ]five|quarter|half|minutes?) (?:to|past|after|before|of|till) $", re.I)


def clock(hour, minute):
    return f"{value(hour)}" + (f":{value(minute.replace('oh', '')):02}" if minute else "")


def at_clock(m):
    before, after = m.string[max(0, m.start() - 25):m.start()], m.string[m.end():]
    if m["h"].casefold() == "one" and not m["m"] and not m["h0"] and not m["dot"] and m["ap"] in "aA" and not re.search(r"\b(?:at|by|until|till|before|after|around|since|from|about|past|almost|nearly|to|is|was|it's) $", before, re.I):
        return None                                 # "I for one am glad"
    if m["h0"] and not m["m0"] and m["to"].strip().casefold() in ("to", "till") and m["h0"].casefold() in ("five", "ten") and not re.search(r"\b(?:from|open|between|hours are|works?) $", before, re.I):
        return None                                 # "ten to five pm" is before five
    if MINUTES_TO.search(before) or m["to"] and re.search(r"\band\b", m["to"], re.I) and not re.search(r"\b(?:between|at) $", before, re.I):
        return None
    dot = "." if m["dot"] and (not after.strip(" ") or re.match(rf"\s+(?!(?:{DAYS}|{MONTHS}|I|Eastern|Pacific|Central|UTC|GMT|[ECP][SD]?T)\b)[A-Z]|\n", after)) else ""       # it ends the sentence as well
    return (clock(m["h0"], m["m0"]) + m["to"].lower() if m["h0"] else "") + clock(m["h"], m["m"]) + f" {m['ap'].upper()}M" + dot


# "At three fifty" is also a price, a weight, blood sugar and an oven. It is a time where the sentence says so.
WHEN = re.compile(rf"\b(?:meet\w*|met|see (?:you|him|her|them)|call\w*|phone\w*|ring|rings|rang|start\w*|begin\w*|began|end(?:s|ed)?|finish\w*|over|open\w*|close[sd]?|closing|leav\w+|left|depart\w*|arriv\w+|land(?:s|ed|ing)?|board(?:s|ing)?|come|comes|came|coming|go|goes|went|going|get (?:up|there|here|home|back)|got (?:up|there|here|home|back)|be (?:there|here|home|back|ready|done)|am|"
                  rf"home|here|there|back|again|wake|woke|waking|alarm|remind\w*|reminder|sleep|bed|(?:lunch|dinner|breakfast|supper|brunch|coffee|drinks)|appointments?|meetings?|schedul\w+|booked|booking|reserv\w+|table|sessions?|interviews?|events?|party|concert|show|movie|film|game|match|kick ?off|church|mass|class|classes|school|lessons?|practice|training|train|bus|flight|plane|ferry|taxi|uber|cab|pick\w*|drop\w*|"
                  rf"doctor|dentist|vet|due|deadline|delivery|deliver\w*|webinar|stand-?up|shift|works?|working|ready|join\w*|happen\w*|time|clock|o'clock|early|late|earlier|later|sharp|today|tomorrow|tonight|yesterday|morning|afternoon|evening|noon|midnight|night|every day|daily|{DAYS}|{MONTHS}|\d\d?:\d\d|[ap]\.?m)\b", re.I)
NOT_WHEN = re.compile(r"\b(?:ovens?|thermostat|stove) $|\b(?:bak(?:e|es|ed|ing)|roast\w*|preheat\w*|weigh\w*|bench\w*|squat\w*|deadlift\w*|bids?|offers?|scores?|priced|valued)\b[^.!?\n]*$|"
                      r"\b(?:temperature|glucose|sugar|(?:blood )?pressure|cholesterol|pulse|heart rate|weight|speed|price|cost|cars?|trucks?|bus|train|i|he|she) (?:(?:is|was|are|were|'s|just|still|now|right|again|at least) )*(?:(?:doing|going|driving|sitting|sits|stands|standing|holding|steady|set|up|down|back) )+$|"
                      r"\b(?:temperature|glucose|sugar|(?:blood )?pressure|cholesterol|pulse|heart rate|weight|speed|price|cost) (?:(?:during|in|after|before|for) (?:(?:the|my|his|her|our|this) )?[^\s.!?]+ |(?!check|test|exam|appointment|screening|call|meeting|class|review|talk)[^\s.!?]+ ){0,5}?(?:is|was|are|were|be|came in|comes in) (?:(?:just|still|now|again|back|up|down) )*$", re.I)
MEASURED = re.compile(r" (?:degrees|fahrenheit|celsius|pounds|kilos?|miles an hour|mph|rpm|dollars|euros)\b", re.I)


def when(m):
    """Does the sentence around it speak of a time?"""
    text, a = m.string, max((m.string.rfind(c, 0, m.start()) for c in ".!?\n"), default=-1) + 1
    b = min((i for c in ".!?\n" if (i := text.find(c, m.end())) >= 0), default=len(text))
    around = text[a:m.start()] + " " + text[m.end():b]
    return bool(WHEN.search(around)) and not NOT_WHEN.search(text[a:m.start()]) and not MEASURED.match(text, m.end())


def at_time(m):
    said = f"{m['h']} {m['m']}".casefold()
    if said in ("seven eleven", "nine eleven") or m["cue"].casefold() == "from " and not re.search(r"(?:fifteen|thirty|forty[- ]five)$", said):
        return None
    if m["cue"].casefold() in ("at ", "by ", "around ", "from ") and not when(m):
        return None                                 # "his glucose is at one fifty"
    if m["cue"].casefold() in ("at ", "by ") and re.match(r" (?:for|than|or)\b", m.string[m.end():]):
        return None                                 # "at three fifty for two" may be a price
    if m["cue"].casefold() == "at " and re.search(r"\b(?:buy|bought|sell|sold|shares?|stocks?|profit|stop loss|limit|trading|trades|priced|futures)\b[^.!?\n]*$|\b(?:euro|dollar|pound|sterling|yen|bitcoin|gold|silver|oil|cover|target) $|\b(?:euro|dollar|pound|yen|bitcoin|gold|silver|oil) at .{0,30}\bstop $", m.string[max(0, m.start() - 60):m.start()], re.I):
        return None                                 # "sell half at one twenty" is a price
    return m["cue"] + clock(m["h"], m["m"])


# ---- money, percent, units ----------------------------------------------------------------
SIGN = dict(dollar="$", euro="\u20ac", pound="\u00a3")
RANGE = rf"(?:(?P<a>(?>{QTY}))(?P<to> (?:to|or|and|through) ))?(?P<n>{QTY})"
MONEY = rule(rf"{B}{RANGE}[- ](?P<of>dollar|euro|pound)(?P<s>s?)\b(?! (?:sign|symbol)\b)(?:(?P<and> and)? (?P<c>{TWO})\b(?P<cents>[ -](?:cents?|pence|p)\b)?(?(cents)|{FREE}))?(?!['\u2019]s)")
CENT = rule(rf"{B}{RANGE} (?P<unit>cents|pence|bucks|yen|rupees|francs|pesos|kron(?:or|er|a)|yuan|won|dirhams?)\b")
PERCENT = rule(rf"{B}(?P<minus>minus )?{RANGE} per ?cent\b")
LONG_UNITS = r"(?:(?:kilo|centi|milli)?met(?:er|re)s?|miles?|inch(?:es)?|feet|foot|yards?|acres?|(?:kilo|milli)?grams?|kilos?|pounds?|ounces?|tons?|tonnes?|(?:milli)?lit(?:er|re)s?|gallons?|degrees?|volts?|(?:kilo|mega)?watts?|kilowatt hours?|amps?|(?:kilo|mega|giga)?hertz|(?:kilo|mega|giga|tera)?bytes?|(?:mega|giga)bits?|gigs?|pixels?|calories|decibels?|knots|square (?:feet|met(?:er|re)s|miles|kilomet(?:er|re)s|inches))"
UNIT = rule(rf"{B}(?P<minus>minus )?{RANGE}(?P<gap>[- ])(?P<unit>{LONG_UNITS})\b(?:(?P<and> and)? (?P<more>{TWO})\b(?P<inch> inch(?:es)?\b)?(?(inch)|{FREE}))?")
PART = rule(rf"{B}(?:(?P<whole>{TWO}) and )?(?P<a>one|two|three|five|seven|a) (?P<b>half|halves|third|quarter|fourth|fifth|eighth|sixteenth)s?(?P<of> of an?)? (?P<unit>cups?|teaspoons?|tablespoons?|inch(?:es)?|miles?|pounds?|ounces?|liters?|litres?)\b")
PARTS = dict(half=2, halves=2, third=3, quarter=4, fourth=4, fifth=5, eighth=8, sixteenth=16)


def shared(a, n):
    """"Three to four hundred" means 300 to 400, and never 3 to 400. It stays as they said it."""
    last = n.casefold().split()[-1]
    if last == "thousand" and not re.search("thousand|illion", a, re.I) and (value(a) or 1000) < min(1000, (value(n) or 0) / 1000):          # "three hundred to four hundred thousand"
        return True
    return last in ("hundred", "thousand") and not HALF.search(n) and not re.search("hundred|thousand|illion", a, re.I) and (value(a) or 0) < (value(n) or 0) / (100 if last == "hundred" else 1000)


def both(m, front="", back="", each=False):
    """One quantity, or the two ends of a range in one style."""
    n, a = amount(m["n"]), m["a"] and amount(m["a"])
    if n is None or m["a"] and (a is None or shared(m["a"], m["n"])):
        return None
    if a and front and (size := re.search(r" (?:m|b|tr)illion$", n)) and not re.search("illion", a) and value_of(m["a"]) < 1000:          # "three to four million dollars": $3 alone would be three dollars
        if value_of(m["a"]) >= float(n[:size.start()].replace(",", "")):
            return None                                 # "five hundred to two million": thousands or millions, nobody knows
        a += size[0]
    return (front + a + back * each + m["to"].lower() if a else "") + front + n + back


def loose(m):
    """"One or two miles", "twenty and two dollars": no range, or a vague one."""
    if not m["a"]:
        return False
    word, before = m["to"].strip().casefold(), m.string[max(0, m.start() - 10):m.start()]
    if word == "and":
        return not re.search(r"\bbetween $", before, re.I)
    return word == "or" and (value_of(m["a"]) < 13 and value_of(m["n"]) < 13) or begins_with_a(m["a"])


def value_of(said):
    return 10 ** 9 if HALF.search(said) else value(said) or 0


def money(m):
    if loose(m) or begins_with_a(m["n"]) and re.search("illion", m["n"], re.I) or value_of(m["n"]) == 1 and re.search(r"\b(?:not|every|each|the|another) $", m.string[:m.start()], re.I):
        return None
    if re.match(r" bills\b", m.string[m.end():], re.I) and not m["a"] and value_of(m["n"]) not in (1, 2, 5, 10, 20, 50, 100):
        return None                                 # five bills of a hundred dollars, or bills of five hundred: it can be read in two ways
    sign, c = SIGN[m["of"].casefold()], m["c"]
    if m["of"].casefold() == "pound" and not (c and m["s"] and not m["a"] and (m["cents"] and "p" in m["cents"].casefold() or not m["and"] and value(c) > 9)):
        return None                                 # a weight as well: it stays "5 pounds"
    if c and not m["cents"] and (m["and"] or value(c) < 10 or not m["s"]) or c and (m["a"] or "." in (amount(m["n"]) or ".") or "illion" in m["n"]):
        return None if not re.match(r"\w", c) else (lambda out: out and out + m.string[m.end("s"):m.end()])(both(m, sign))
    out = both(m, sign)
    return out and out + (f".{value(c):02}" if c else "")


def cent(m):
    n = value_of(m["n"])
    if loose(m) or starts(m) or name(m) or begins_with_a(m["n"]) or n < 13 and m["unit"].casefold() in ("bucks", "won") or n == 2 and (re.search(r"\b(?:my|your|his|her|our|their) $", m.string[:m.start()], re.I) or re.match(r" worth\b", m.string[m.end():])):
        return None                                 # "my two cents"
    out = both(m)
    return out and out + " " + m["unit"]


def percent(m):
    if starts(m) or loose(m) or name(m):
        return None
    out = both(m, "", "%")
    if m["minus"]:
        if re.search(rf"(?:\d|{ANY}) $", m.string[:m.start()], re.I) or m["a"]:
            return None
        return out and "-" + out
    return out


WARM = re.compile(r" (?:celsius|fahrenheit|centigrade|outside|inside|below|above|warmer|colder|cooler|hotter|north|south|east|west|c\b|f\b)", re.I)


def unit(m):
    n, what, before, after = value_of(m["n"]), m["unit"].casefold(), m.string[:m.start()], m.string[m.end("unit"):]
    if starts(m) or loose(m) or name(m) or begins_with_a(m["n"]) or n == 1 and not m["a"] and not m["minus"]:
        return None
    if what.startswith("degree") and n < 13 and not m["minus"] and not WARM.match(after) or what in ("gig", "gigs") and n < 13 and not re.match(r" of\b", after):
        return None                                 # "she has two degrees"
    if what in ("feet", "yards") and n < 13 and (n == 2 or re.match(r" under\b", after)) or what in ("foot", "feet") and m["more"] and value(m["more"]) > 11 and not m["inch"]:
        return None
    if re.match(r"(?:mile|foot|inch|pound|yard|ton|gram|degree|kilo|meter|metre|liter|litre)$", what) and not re.match(r"[ -]\w", after) and not m["more"]:
        return None
    if m["minus"] and (m["a"] or re.search(rf"(?:\d|{ANY}) $", before, re.I)):
        return None
    out = both(m)
    if out is None:
        return None
    more = m.string[m.end("unit"):m.end()]
    if m["more"] and what in ("foot", "feet"):
        more = (m["and"] or "") + " " + str(value(m["more"])) + (m["inch"] or "")
    return ("-" if m["minus"] else "") + out + m["gap"] + m["unit"] + more


def part(m):
    n = value(m["a"])
    b = PARTS[m["b"].casefold()]
    if starts(m) or n >= b or m["a"].casefold() == "a" or b == 2 and not m["whole"] or not m["whole"] and not m["of"] and n == 1:
        return None                                 # "half a cup", "a quarter inch", "one third cup"
    what = m["unit"]
    return (f"{value(m['whole'])} " if m["whole"] else "") + f"{n}/{b} {what}"


# ---- the rest -----------------------------------------------------------------------------
LABEL = rule(rf"\b(?P<what>pages?|chapters?|rooms?|version|sections?|slides?|figures?|flight|route|gate|platform|apartment|suite|episode|season|building|terminal|exit|highway|extension|step|item|question|number|floor|level|grade|lesson) (?:(?P<run>{D}(?: {D}\b)+)|(?P<x>{ONE}) (?P<y>{TEEN}\b|{TEN}\b(?:[- ]{ONE}\b)?)|(?P<n>{CARD})(?:(?P<to> (?:to|and|through) )(?P<n2>{CARD}))?){E}")
DET = re.compile(r"\b(?:the|a|an|this|that|our|my|your|his|her|their|every|each|which|any|no|same|whole|last|next|first|second|third|other|new|big|enough|more|living|bed|dining|bath|waiting) $", re.I)
LABEL_FREE = re.compile(r"(?=\s*(?:[.,;:!?)\"\u201d\n]|$)|\s+(?:and|or|to|of|in|on|at|is|was|has|with|for|from|by|through|if|when|because|so|but|please|before|after|then|again|says|shows|starts|ends|opens|you|we|i|tomorrow|today)\b)", re.I)


def label(m):
    what, after = m["what"].casefold(), m.string[m.end():]
    if DET.search(m.string[max(0, m.start() - 12):m.start()]) or not LABEL_FREE.match(after):
        return None                                 # "the room two people share", "on page two people see"
    if (also := re.match(rf"(?:,|,? (?:and|or)) {what} {CARD}", after, re.I)) and not LABEL_FREE.match(after, also.end()):
        return None                                 # "on page one and page two people see it": both in one style
    if m["run"]:
        return m["what"] + " " + run(m["run"]) if len(m["run"].split()) > 2 else None
    if m["x"]:
        return m["what"] + " " + DIGITS[m["x"].casefold()] + str(value(m["y"])) if what in ("room", "flight", "route", "suite", "apartment", "extension", "highway", "building") else None
    n = value(m["n"])
    if n is None or n < 13 and what == "number" or n == 1 and (what in ("number", "level", "room", "floor", "question") or re.match(r" (?:of|has|is)\b", after)) or re.search(r"\bquestion one\b" if what == "question" else rf"\b{what} one (?:is|has|of)\b", m.string, re.I):
        return None                                 # "number two" is a rank or a point in a list, "to the question one has"
    if m["to"]:
        n2 = value(m["n2"])
        return None if n2 is None or n2 == 1 else f"{m['what']} {n}{m['to'].lower()}{n2}"
    return f"{m['what']} {n}"


SHORT = rule(rf"{B}twenty[- ]four seven\b(?! (?:{ANY}|people|of|times)\b)")
DECADE = rule(r"\b(?P<a>eighteen|nineteen|twenty) (?P<b>twent|thirt|fort|fift|sixt|sevent|eight|ninet)ies\b")
AGE = rule(rf"{B}{YEAR}{E}")
PRICE = re.compile(r"\b(?:costs?|paid|pay|(?:price|bid|offer) (?:is|was|of)|charged?|charges|worth|only|just|it's|sells? for|for (?=\Z))(?: (?:about|around|me|you|us))? ?$", re.I)
YEAR_CUE = re.compile(r"\b(?:in|since|from|till|year|spring|summer|autumn|fall|winter|early|late|mid|until|during|class of|back in|of|before|after|around|and)[ -]$", re.I)
NO_YEAR = re.compile(rf" (?:vision|hindsight|cricket|people|persons?|dollars?|euros?|pounds?|cents|percent|minutes|hours|days|times|{LONG_UNITS})\b", re.I)


SEES = re.compile(r"\b(?:eyesight|visual acuity|vision (?:is|was|has|got|went|improved|dropped|tested|from)|(?:left|right) eye)\b[^.!?\n]*$", re.I)          # "from twenty forty to twenty twenty" is no year there


BORN = re.compile(rf"\b(?:(?:birth ?year|(?<!this )(?<!last )(?<!next )(?<!every )(?<!each )(?<!per )(?<!a )year|year of \w+)(?: is| was|:)|born|founded|built|died|released|dated|vintage|{MONTHS}|\d\d?(?:st|nd|rd|th)?,?|\d{{4}}(?: (?:to|through|until|and|or)|,(?: and| or)?)) $", re.I)


def age(m):
    """A year on its own: 1999, 2026."""
    said, before, after = m[0].casefold(), m.string[:m.start()], m.string[m.end():]
    if starts(m) or name(m) or BEHIND.match(after) or NO_YEAR.match(after) or re.match(rf" slash\b|[- ]by[- ]{ANY}", after, re.I):
        return None
    cue = YEAR_CUE.search(before[-20:]) and not (said == "two thousand" and re.search(r"\bfrom $", before, re.I))          # "from two thousand to three thousand people"
    if said.startswith("two "):
        return year(said) if (cue and not re.search(r"\b(?:of|and|around|before|after) $", before[-10:], re.I) or len(said.split()) > 2 and re.search(r"\b(?:budget|costs|sales|results|plans?|goals?|calendar|forecast|report|numbers|targets?) for $", before[-20:], re.I)) and re.match(FREE, after, re.I) else None      # "in two thousand cases"
    first = said.split()[0].split("-")[0]
    if PRICE.search(before[-25:]) or first == "nineteen" and re.search(r"\b(?:for|at) $", before, re.I) or said in ("twenty twenty", "twenty-twenty") and re.search(r"\b(?:hindsight|vision|sight|foresight)\b", before[-30:], re.I):
        return None
    if first == "nineteen" and not (cue or BORN.search(before) or re.search(r"\b(?:the|your|this|that|a|an) $", before, re.I) and re.match(r" [a-z]", after) or re.match(r" (?:to|through|until) nineteen ", after, re.I) or re.search(r"\bnineteen [\w-]+(?: \w+)? (?:to|through|until) $", before, re.I)):
        return None                                 # "the shirt was nineteen ninety nine"
    if first == "twenty" and SEES.search(before):
        return None
    if first not in ("nineteen", "twenty") and not (cue and re.match(FREE, after, re.I)):
        return None
    return year(said)


DECIMAL = rule(rf"{B}(?P<minus>minus )?(?P<a>{CARD}) (?:point (?P<b>{TAIL})(?: (?P<s>{SCALE})\b)?|and (?:a|one) (?P<half>half|quarter) (?P<s2>million|billion|trillion)\b){E}")


def decimal(m):
    if starts(m) or name(m) or begins_with_a(m["a"]) or BEHIND.match(m.string[m.end():]):
        return None
    out = amount(m[0][len(m["minus"] or ""):])
    return out and ("-" if m["minus"] and not re.search(rf"(?:\d|{ANY}) $", m.string[:m.start()], re.I) else m["minus"] or "") + out


ORDINAL = rule(rf"{B}{ORD}(?![\w@/])")
SECONDS = re.compile(r"[ -](?:video|clip|timer|break|delay|pause|window|countdown|rule|limit|walk|ad|intro|song|head start|sprint|plank|hold|rest)\b", re.I)


def ordinal(m):
    n, before, after = nth(m[0]), m.string[:m.start()], m.string[m.end():]
    if n < 13 or starts(m) or name(m) or re.search(r"\b(?:a|one) $", before, re.I) and re.match(r" of\b", after):
        return None
    if " " in m[0] and re.match(r" (?:graders|[a-z]+ers|cousins|editions|prizes|graves|copies|houses|homes|dates|drafts|kisses|loves|impressions|names)\b", after) and not re.search(r"\bthe $", before, re.I):
        return None                                 # twenty of the first graders
    if re.search(r"[ -]second$", m[0], re.I):       # "the twenty second of June", and "a twenty second video"
        if SECONDS.match(after) or re.search(r"\ban? $", before, re.I):
            return f"{n - 2}{m[0][-7]}second"
        return th(n) if re.search(r"\b(?:the|on|by|my|your|his|her|their|our|until) $", before, re.I) else None
    return th(n)


JOIN = r"(?: to | or | and | by | through |, (?:and |or )?)"
PLAIN = rule(rf"{B}{CARD}(?:{JOIN}{CARD})*{E}")
PIECE = rule(rf"({JOIN})?({CARD})")
SAYING = re.compile(r"forty winks|twenty questions|fifteen minutes of fame|nineteen to the dozen|(?:a )?(?:hundred|thousand) and one\b", re.I)
HOURS = re.compile(r" (?:hundred )?hours\b", re.I)
ROUND = {100, 1000, 10 ** 6, 10 ** 9, 10 ** 12}


def plain(m):
    """What is left: counts. The two ends of a range and the numbers of a row are written in one way: "ten to fifteen", "ten, fifteen, twenty". "When I was twenty, two things" is no row."""
    text, row, before = m.string, [[]], m.string[max(0, m.start() - 24):m.start()]
    if starts(m) or re.search(r"\bdozen(?: and)? $", before, re.I):
        return None
    if m[0].casefold() == "two thousand" and re.search(r"\b1[5-9]\d\d (?:to|through|until|and|or) $", before) and re.match(FREE, text[m.end():], re.I):          # "from nineteen ninety to two thousand"
        return "2000"
    pieces = [(k[1] or "", k[2], value(k[2])) for k in PIECE.finditer(m[0])]
    for one in pieces:
        joint, had = one[0].casefold(), row[-1][-1][2] if row[-1] else None
        if row[-1] and not (None not in (had, one[2]) and (joint in (" to ", " by ", " through ") or min(had, one[2]) > 9 or joint == " or " and 1 not in (had, one[2]) or joint == " and " and re.search(r"\bbetween $", before, re.I))):
            row.append([])
        row[-1].append(one)
    out, at, was = "", m.start(), ""
    for group in row:
        end = at + sum(len(joint) + len(said) for joint, said, _ in group)
        year_or_not = group[0][1].casefold() == "two thousand" and at == m.start() and YEAR_CUE.search(before) and re.match(FREE, text[end:], re.I)          # "a crowd of two thousand", "the crisis of two thousand"
        clock_like = group[0][2] in (20, 25) and (len(group) == 2 and group[1][0].casefold() == " to " and (group[1][2] or 99) < 13 or len(group) == 1 and re.match(rf" (?:minutes )?(?:past|to|till|after) (?:{HOUR}|noon|midnight)\b", text[end:], re.I))
        # that one is "twenty past four" and "twenty to five"
        guess = group[0][0][:1] == "," and shared(was, group[0][1])          # "two, three hundred people"
        was = group[-1][1]
        stays = guess or year_or_not or clock_like or any(one[0] and one[0][0] != "," and one[0].casefold() != " by " and shared(had[1], one[1]) for had, one in zip(group, group[1:])) or any(n is None or said[0].isupper() or re.search(r"[ -][A-Z]", said) or begins_with_a(said) and n in ROUND or "hundred" in said.casefold() and HOURS.match(text, end) for _, said, n in group) or \
            max(n for *_, n in group) < 13 or SAYING.match(text, at + len(group[0][0])) or BEHIND.match(text, end)
        out, at = out + "".join(joint + (said if stays else amount(said)) for joint, said, _ in group), end
    return out


# "Twenty dollars, no, thirty": both are money. Without that the sign would be gone with the first one.
# "December twenty fifth, no, twenty sixth": the day of that date.
AGAIN = [(rule(rf"(?P<had>\b(?:{MONTHS}) \d\d?{WRONG})(?P<n>{ORD}){FREE}(?! of\b)"), lambda m: m["had"] + str(nth(m["n"]))),
         (rule(rf"(?P<had>(?P<sign>[$\u20ac\u00a3])\d[\d,]*(?:\.\d+)?(?: {SCALE})?{WRONG})(?P<n>{QTY})(?! (?:and|point)\Z){FREE_SUM}"), lambda m: (n := amount(m["n"])) and m["had"] + m["sign"] + n),
         (rule(rf"(?P<had>\d%{WRONG})(?P<n>{QTY}){FREE_SUM}"), lambda m: (n := amount(m["n"])) and m["had"] + n + "%"),
         (rule(rf"(?P<had>\d (?P<ap>[AP]M){WRONG})(?P<h>{HOUR})\b(?: (?P<m>{MINUTE}))?{FREE}"), lambda m: m["had"] + clock(m["h"], m["m"]) + " " + m["ap"].upper())]

RULES = [(FILE, file), (MAIL, mail), (WEB, web), (VERSION, version), (RUN, figures_read), (OF, of), (DATE, date), (SLASH, lambda m: None if name(m) else "/".join(str(value(m[x])) for x in "ab") + (f"/{year(m['year'])}" if m["year"] else f"/{value(m['c'])}" if m["c"] else "")),
         (CLOCK, at_clock), (TIME, at_time), (TIME, at_time), (SOON, lambda m: clock(m["h"], m["m"])), (MONEY, money), (CENT, cent), (PERCENT, percent), *AGAIN, (PART, part), (UNIT, unit), (LABEL, label),
         (SHORT, lambda m: None if starts(m) else "24/7"), (DECADE, lambda m: f"{DIGITS[m['a'].casefold()]}{'twent thirt fort fift sixt sevent eight ninet'.split().index(m['b'].casefold()) + 2}0s"), (AGE, age), (DECIMAL, decimal), (ORDINAL, ordinal), (PLAIN, plain)]
SOME = re.compile(rf"\b(?:{ANY}|{ORD}|dot|slash|double|triple|oh)\b|\b(?:eighteen|nineteen|twenty) \w+ies\b", re.I)
KEEP = 0xF000                   # a letter that no font and no sentence has. styles.py uses those from E000


def figures(text, names=()):
    """names: words of theirs and names of saved texts. A number in one of those stays: they said how it is written."""
    if not SOME.search(text):
        return text
    kept = []
    for x in names:
        if x and SOME.search(x):
            text = re.sub(rf"(?<!\w){re.escape(x)}(?!\w)", lambda m: kept.append(m[0]) or chr(KEEP + len(kept) - 1), text, flags=re.I)
    for pattern, make in RULES:
        text = swap(pattern, make, text)
    for n, x in enumerate(kept):
        text = text.replace(chr(KEEP + n), x)
    return text


def settled(text, correct, names=(), on=True):
    """Both together, until nothing changes any more. Figures come first: "twenty dollars, no, thirty" is one amount in place of another only once both are money. And again after a correction, for "June fifth, no, sixth".
    on: False when they want their numbers left as they were heard. What was corrected is still put right."""
    if not on:
        for _ in range(4):
            was, text = text, correct(text)
            if text == was:
                break
        return text
    text = figures(text, names)
    for _ in range(4):
        now = correct(text)
        if now == text:
            break
        text = figures(now, names)
    return text
