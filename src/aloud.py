"""What a text sounds like when a person reads it out: markup is dropped, and an address, a file name or an order number is said the way one says it.

    plain(text)     the text without markup, as it is shown
    pieces(text)    that in pieces that sound right on their own, so the first words come at once
    spoken(piece)   what the voice is given for it. Only the sound differs; what is shown and what counts as said stays the piece itself

whole: a question that waits for his yes. Nothing in it is shortened: where a link leads, which folder, the -rf behind the rm.
"""
import calendar
import ctypes
import re

MONTHS = "January February March April May June July August September October November December".split()
MONEY = {"$": "dollar", "€": "euro", "£": "pound"}
MANY = dict(k="thousand", m="million", b="billion", bn="billion", t="trillion")
SITES = "com|org|net|edu|gov|io|ai|dev|app|co|tv|gg|me|xyz|info|uk|de|fr|es|it|nl|eu|ca|au|ch|at|us|family|gl|ly|so|to|sh|be"
FILES = dict(txt="text", py="pie", json="jason", jpg="jay peg", jpeg="jay peg", toml="tommel", yaml="yammel", yml="yammel", zip="zip", exe="E X E", log="log", bat="bat", docx="doc X", doc="doc", wav="wave", gif="gif", bin="bin")
KINDS = "|".join([*FILES, *"pdf xlsx xls pptx csv md js ts tsx jsx html css png svg webp ico mp3 mp4 mov mkv ps1 cmd ini dll cpp rs lua sql db onnx gguf msi lnk".split()])
UNITS = dict(ms="millisecond", sec="second", secs="second", min="minute", mins="minute", hr="hour", hrs="hour", KB="kilobyte", MB="megabyte", GB="gigabyte", TB="terabyte", MHz="megahertz", GHz="gigahertz",
             kg="kilogram", km="kilometer", cm="centimeter", mm="millimeter", mph="mile per hour", fps="frame per second")
WORDS = {"e.g.": "for example", "i.e.": "that is", "vs.": "versus", "vs": "versus", "approx.": "about", "w/o": "without", "w/": "with", "&": "and", "≈": "about", "≥": "at least", "≤": "at most", "≠": "is not"}
MONTH_SHORT = re.compile(r"\b(?:[Jj]an|[Ff]eb|[Mm]ar|[Aa]pr|[Jj]un|[Jj]ul|[Aa]ug|[Ss]ept?|[Oo]ct|[Nn]ov|[Dd]ec)\.$")
SHORT = re.compile(rf"(?:\b(?:Dr|Mr|Mrs|Ms|Prof|St|Jr|Sr|No|Nr|vs|approx|e\.g|i\.e|Inc|Ltd)|\b[A-Z]|^\d{{1,2}})\.$|{MONTH_SHORT.pattern}")       # a full stop that ends no sentence
LETTERS = 20                                    # a second, said fast. He can have it faster still, see speed in the setup
NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
MEASURE = rf"[-+−]?{NUM}(?:/\d+)?\s?(?:(?:{'|'.join(UNITS)}|days?|°[CF])\b|%)"
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u25A0-\u25FF\uFE0F\u200D\u20E3]+")


# ---- markup ---------------------------------------------------------------
def plain(text):
    text = re.sub(r"```[^\n]*\n(.*?)(?:```|\Z)", lambda m: m[1] if m[1].count("\n") < 2 else "(some code)\n", text, flags=re.S)
    text = re.sub(r"!?\[([^\]\n]*)\]\((?:[^()\s]|\([^()\s]*\))+(?: \"[^\"\n]*\")?\)", r"\1", text)
    text = re.sub(r"(?i)</?(?:b|i|u|em|strong|code|p|br|span|sub|sup)\s*/?>", "", text)
    text = re.sub(r"`([^`\n]+)`", r"\1", text)
    text = re.sub(r"(?<![\w*])(\*{1,3})(?=\S)([^*\n]*[^\s*])\1(?![\w*])", r"\2", text)
    text = re.sub(r"(?<!\w)(__?)(?=[^\W_])([^_\n]* [^_\n]*[^\s_]|[^\W_]+(?!\1\w))\1(?!\w)", lambda m: m[0] if m[1] == "__" and " " not in m[2] else m[2], text)
    return text


def lines(text, whole=False):
    """[(what the line is, the text in it)]: a heading, a row of a list or a table, or just text."""
    if whole:
        return [("text", " ".join(text.split()))]
    out = []
    for line in plain(text).splitlines():
        # A leading > before a measurement is a threshold, not a quotation.
        line = re.sub(rf"^\s*(?:>(?!\s?{MEASURE})\s?)+", "", line).strip()
        if not line or re.fullmatch(r"[-*_=\s]{3,}|\|?[\s:|-]+\|[\s:|-]*", line):
            out.append(("", ""))
        elif m := re.match(r"#{1,6}\s+(.+?)\s*#*$", line):
            out.append(("head", m[1]))
        elif m := re.match(r"(?:[-*+•‣▪]|(\d{1,2})[.)])\s+(?:\[[ xX]\]\s+)?(.+)", line):
            out.append(("item", f"{m[1]}. {m[2]}" if m[1] else m[2]))
        elif line.startswith("|") and line.endswith("|") and len(line) > 2:
            out.append(("item", ", ".join(c.strip() for c in line[1:-1].split("|") if c.strip())))
        else:
            out.append(("text", line))
    return out


def pieces(text, most=170, least=0, whole=False):
    """Whole sentences. A short list is one of them, "milk, eggs and bread", as nobody reads out three bullets. A very long sentence is cut where one breathes.
    least: some voices sound odd with only a word or two, so those get company."""
    said, rows, before = [], [], ""

    def listed():
        if len(rows) > 1 and all(len(r.split()) < 5 and not re.search(r"[.!?:;,]", r) for r in rows) and len(rows) < 8:
            said.append(", ".join(rows[:-1]) + " and " + rows[-1] + ".")
        else:
            said.extend(rows)
        rows.clear()
    for kind, line in lines(text, whole):
        if kind == "item":
            rows.append(line)
        elif line or kind != before:            # an empty line between two rows does not end the list
            if line:
                listed()
            if kind == "text" and before == "text":
                said[-1] += " " + line
            elif line:
                said.append(line)
        before = kind
    listed()
    out = []
    for block in said:
        new = []
        for s in re.split(r"(?<=[.!?…])((?:[\"'”’)\]]+)?\s+)(?=[^a-z\s])|(?<=[。！？])", block):
            if not s or not s.strip():
                continue
            if re.fullmatch(r"[\"'”’)\]]+\s+", s):
                new[-1] += s.strip()
            elif new and SHORT.search(new[-1]) and (not MONTH_SHORT.search(new[-1]) or re.match(r"\d|['’]\d{2}\b|[-–—]\s*(?:[A-Z]|\d)", s)):
                new[-1] += " " + s
            else:
                new.append(s)
        if not new:
            continue
        new[-1:] = [new[-1] if block is said[-1] or re.search(r"[.!?…:;,。！？][\"'”’)\]]*$", new[-1]) else new[-1] + "."]
        for s in new:
            while len(s) > most and (cut := [m.end() for m in re.finditer(r"[,;:—–](?=\s)", s[:most]) if m.end() > 40]):
                out.append(s[:cut[-1]])
                s = s[cut[-1]:].strip()
            if out and least and (len(out[-1]) < least or len(s) < least) and len(out[-1]) + len(s) < most:
                out[-1] += " " + s
            else:
                out.append(s)
    return out


def opening(line, pace, least=0, quick=LETTERS, said=None):
    """A voice that is slow to make its sound says the beginning of a long sentence while it makes the rest: [beginning, rest], or [line] as it is.
    pace: the seconds it needs for a letter. quick: how many it says in a second. It is only cut where one breathes anyway, where that is worth it, and where the rest is there before the beginning is over.
    said: what the voice is given for a piece. That is what takes time: of a long folder or address only a few words are said."""
    said = said or spoken
    for m in re.finditer(r"(?<=[^\W\d])[,;:\u2014\u2013](?= [^\W\d])", line):       # not in "December 6, 2026"
        first, rest = line[:m.end()], line[m.end():].strip()
        if min(len(first), len(rest)) < max(25, least):
            continue
        one, two = said(first), said(rest)
        if pace * len(two) > .12 and 1.3 * pace * len(two) < len(one) / max(LETTERS, quick) and f"{one} {two}" == said(line):       # not the same: the comma is in the name of a folder, and either half would be read out wrong
            return [first, rest]
    return [line]


# ---- how it is said -------------------------------------------------------
def spaced(s):
    return " ".join(s)


def name(s):
    """getUserName, user_name, user-name: three words."""
    s = re.sub(r"[_\-]+", " ", s.strip("_-"))
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z][a-z])", " ", s)


def file(m):
    stem, kind = m[0].rsplit(".", 1)
    return f"{name(stem).replace('.', ' dot ')} dot {FILES.get(kind.lower()) or spaced(kind.upper())}"


def path(m):
    whole = m[0].rstrip(".,;:!?)\"'")
    parts = [p for p in re.split(r"[\\/]+", whole) if p and p not in (".", "..", "~")]
    if not parts:                               # "../../..": there is no name in it, only the way up
        return ", ".join("home" if p == "~" else p.replace(".", " dot ") for p in re.split(r"[\\/]+", m[0]) if p)
    last = re.sub(rf"(?i)^[\w.\- ()]+\.(?:{KINDS})$", file, parts[-1]) if re.search(rf"(?i)\.(?:{KINDS})$", parts[-1]) else name(parts[-1])
    return last.replace(":", " drive") + (f" in {name(parts[-2]).replace(':', ' drive')}" if len(parts) > 1 else "") + m[0][len(whole):]


def full_path(m):
    whole = m[0].rstrip(".,;:!?)\"'")
    parts = [p for p in re.split(r"[\\/]+", whole) if p]
    return ", ".join(re.sub(r"^([A-Za-z]):$", r"drive \1", "home" if p == "~" else p).replace(".", " dot ").replace("_", " underscore ") for p in parts).strip() + m[0][len(whole):]


def full_site(m):
    whole = m[0].rstrip(".,;:!?)\"'")
    at, _, rest = re.sub(r"(?i)^[a-z]+://", "", whole).partition("/")
    return " slash ".join([host(at).replace("@", " at "), *(p.replace("_", " underscore ") for p in rest.split("/") if p)]) + m[0][len(whole):]


def host(s):
    out = []
    for p in s.lower().removeprefix("www.").split("."):
        out.append(spaced(p.upper()) if p in ("io", "ai", "tv", "gg", "uk", "eu", "us", "xyz") else p.replace("-", " dash "))
    return " dot ".join(out)


def site(m):
    """The site, and at most two plain words behind it. Nobody reads out the rest of an address."""
    whole = m[0].rstrip(".,;:!?)\"'")
    at, _, rest = re.sub(r"(?i)^[a-z]+://", "", whole).partition("/")
    parts = [p for p in rest.split("/") if p]
    at = re.sub(r":(\d+)$", r" port \1", at)
    if len(parts) > 2 or any(not re.fullmatch(r"@?[A-Za-z][A-Za-z_-]{0,24}", p) for p in parts):
        return f"a page on {host(at)}" + m[0][len(whole):]
    return " slash ".join([host(at), *map(name, parts)]) + m[0][len(whole):]


def money(m):
    sign, whole, cents, many, after = m[1], m[2].replace(",", ""), m[3] or "", m[4], m[5] or ""
    unit = MONEY[sign]
    if many:
        return f"{m[2]}{cents} {MANY.get(many.lower(), many)} {unit}s{after}"
    if len(cents) != 3:                         # 0.0042 is no amount in cents
        single = whole == "1" and not cents or re.search(r"(?i)\ban? $", m.string[:m.start()]) and re.match(r" [a-z]", after)      # "a 5 dollar coupon"
        return f"{m[2]}{cents} {unit}{'' if single else 's'}{after}"
    n = int(cents[1:])
    small = f"{n} {'cent' if sign != '£' else 'penny' if n == 1 else 'pence'}{'s' if n != 1 and sign != '£' else ''}"
    big = f"{m[2]} {unit}{'s' if whole != '1' else ''}"
    return (small if whole == "0" and n else f"{big} and {small}" if n else big) + after


def clock(m):
    h, mins, half = int(m[1]), m[2], (m[3] or "").upper()
    if h > 12 and not half:
        h, half = h - 12, "P"
    told = "" if mins == "00" else f" {int(mins)}" if mins[0] != "0" else f" oh {mins[1]}"
    return (f"{h or 12}{told} {half} M" if half else f"{h or 'zero'}{told}" if told else "midnight" if not h else f"{h} o'clock") + ("." if m[0].endswith(".") and not re.match(r"\s*[a-z,;:.]", m.string[m.end():]) else "")


def day(y, m, d):
    if not (0 < m < 13 and 0 < d <= calendar.monthrange(int(y or 2000), m)[1]):  # allow Feb 29 without a year
        return ""
    return f"{MONTHS[m - 1]} {d}" + (f", {y}" if y else "")


def month_first():
    """1/2/2026 is January 2 on an American PC and February 1 on most others."""
    try:
        text = ctypes.create_unicode_buffer(80)
        if ctypes.windll.kernel32.GetLocaleInfoEx(None, 0x1F, text, 80) == 0:       # the short date, as he has it set
            return True
        fmt = re.sub(r"'[^']*'|d{3,}", "", text.value.lower())          # weekday tokens (ddd/dddd) and quoted text are not the day of month
        m, d = fmt.find("m"), fmt.find("d")
        return m < 0 or d < 0 or m < d
    except (AttributeError, OSError):
        return True


def slashed(m):
    a, b, y = int(m[1]), int(m[2]), m[3]
    if a > 12 or b <= 12 and not month_first():
        a, b = b, a
    return day(y and (y if len(y) == 4 else ("20" if y < "70" else "19") + y), a, b) or m[0]


def code(m):
    """A commit, a wallet, a key: the beginning is enough to tell them apart."""
    return spaced(m[0].removeprefix("0x")[:4].upper()) + ", and so on,"


def full_code(m):
    """Its end as well: of two that begin alike, one may be a trap."""
    s = m[0].removeprefix("0x").replace("-", "")
    return spaced(s[:4].upper()) + ", up to, " + spaced(s[-4:].upper()) + ","


def unit(m):
    word = UNITS[m[2]]
    if m[1] != "1" and not word.endswith("hertz"):
        first, _, rest = word.partition(" ")            # miles per hour
        word = first + "s" + (" " + rest if rest else "")
    return f"{m[1]} {word}"


def spoken(text, whole=False):
    """For an English voice."""
    text = " ".join(text.split())
    at, where, key = (full_site, full_path, full_code) if whole else (site, path, code)

    def sub(find, put, flags=0):
        nonlocal text
        text = re.sub(find, put, text, flags=flags)
    # addresses, files and code first, while they are still whole
    sub(r"(?i)\b(?:https?://|www\.)[^\s<>\"“”]+", at)
    if not whole:
        sub(r"\S{200,}", "something very long")
    sub(r"(?<![\w.])([\w.+-]+)@((?:[\w-]+\.)+[A-Za-z]{2,})\b", lambda m: "".join({".": " dot ", "_": " underscore ", "-": " dash ", "+": " plus "}.get(c, c) for c in m[1]) + " at " + host(m[2]))
    sub(r"(?i)(?<![\w.@/\\-])[a-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)*[^\\/:*?\"<>|\s]*", where)
    sub(rf"(?i)(?<![\w.@/\\-])(?:[a-z0-9][a-z0-9-]*\.)+(?:{SITES})(?::\d+)?(?:/[^\s<>\"“”]*)?(?![\w@]|\.\w)", at)
    sub(rf"(?i)(?<![\w/.~])(?:~|\.{{1,2}})?(?:/[\w.-]+){{2,}}/?|(?<![\w/.])(?:[\w.-]+/)+[\w.-]+\.(?:{KINDS})\b", where)
    sub(rf"(?i)(?<![\w.])[\w-]+(?:\.[\w-]+)*\.(?:{KINDS})\b", file)
    sub(r"(?i)\b0x[0-9a-f]{6,}\b|\b(?=[0-9a-f-]*\d[0-9a-f-]*[a-f][0-9a-f-]*\d|[0-9a-f-]*[a-f][0-9a-f-]*\d[0-9a-f-]*[a-f])[0-9a-f]{7,}(?:-[0-9a-f]{4,}){0,4}\b|\b(?=[A-Za-z]*\d)(?=\d*[A-Za-z])[A-Za-z0-9]{24,}\b", key)
    sub(r"\b([A-Za-z_]\w*)\(\)", r"\1")
    sub(r"(?<![\w-])--?(?=[A-Za-z][\w-]*)" if whole else r"(?<![\w-])--?(?=[A-Za-z][\w-]+)", "dash " if whole else "")
    sub(r"(?<!\w)_*[A-Za-z0-9]+(?:_+[A-Za-z0-9]+)+_*(?!\w)|(?<!\w)__\w+__(?!\w)|\b(?!mac[A-Z])[a-z]{2,}(?:[A-Z][a-z0-9]+)+\b", lambda m: name(m[0]))
    operand = r"[-+−]?[$€£]?\d[\d.,]*%?"
    sub(rf"(?<![\w.,/$€£-]){operand}(?: [-−–+*×x/÷] {operand})+(?= = [-+−]?[$€£]?\d)", lambda m: re.sub(r" ([-−–+*×x/÷]) ", lambda s: dict(zip("+*×x/÷", (" plus ", *[" times "] * 3, *[" divided by "] * 2))).get(s[1], " minus "), m[0]))        # a sum: "10 - 7 = 3" is not "10, 7 equals 3"
    # money, dates, times
    euro = r"(?:\d{1,3}(?:[. ]\d{3})+|\d+),\d\d"       # 1.234,56 € or 1 234,56 €: the last two digits are cents
    sub(rf"€ ?({euro})(?!\d)|(?<![\d.,])({euro}) ?€(?!\d)", lambda m: "€" + (m[1] or m[2]).translate(str.maketrans(". ,", ",,.")))
    sub(rf"({NUM})\s?([€£])(?!\d)", r"\2\1")
    sub(rf"([$€£])({NUM})(\s?[kKmMbB])?\s?[-–]\s?\1?(?={NUM})", r"\2\3 to \1")
    sub(r"(?<!\w)[-−](?=[$€£]\d)", "minus ")
    sub(r"([$€£])\s?(\d+(?:,\d{3})*)(\.\d+)?(?:(?!\s\w[-‑‐][^\W\d_])\s?([kKmMbBtT]|bn|thousand|million|billion|trillion)\b)?( \w)?", money)
    sub(r"\$(?=[A-Z]{2,12}\b)", "")
    sub(r"\b((?:19|20)\d\d)-(\d\d)-(\d\d)(?:T(?=\d\d:\d\d))?", lambda m: (day(m[1], int(m[2]), int(m[3])) or m[0]) + (" at " if m[0].endswith("T") else ""))
    sub(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4}|\d\d)(?![\d/])", slashed)
    sub(r"(?i)(?<=\b(?:on|by) )(\d{1,2})/(\d{1,2})()(?![\d/]|(?:\s+|[-‑])days?\b)", slashed)
    sub(r"(?<=\d)\s?[-–]\s?(?=\d{1,2}:\d\d)", " to ")
    sub(r"(?i)(?<![\d:.])([01]?\d|2[0-3]):([0-5]\d)(?!:?\d)(?:\s?([ap])\.?m\b\.?)?", clock)
    sub(r"(?i)(?<![\d:.])(1[0-2]|0?[1-9])()\s?([ap])\.?m\b\.?", lambda m: f"{int(m[1])} {m[3].upper()} M" + ("." if m[0].endswith(".") and not re.match(r"\s*[a-z,;:.]", m.string[m.end():]) else ""))
    # numbers
    sub(r"^(\d{1,2})\. (?=\S)", r"\1, ")
    sub(r"(?<=\d) ?> ?(?=\d)", " is more than ")
    sub(r"(?<=\d) ?< ?(?=\d)", " is less than ")
    sub(rf"(?<=:)(?=[<>] ?{MEASURE})", " ")
    sub(r"(?<![^\s(])([<>])\s?(?=[-+−]?\d)", lambda m: "less than " if m[1] == "<" else "more than ")
    sub(r"(?<!\w)(?:\+?1[ -])?\(?(\d{3})\)?[ -](\d{3})-(\d{4})\b", lambda m: ", ".join(map(spaced, m.groups())))
    sub(r"(?i)\b((?:order|invoice|ticket|account|tracking|reference|case|confirmation|booking|flight|code|pin|password|extension)(?: (?:number|no\.|id|is))?:?) ?#?(\d{4,})\b", lambda m: f"{m[1]} {spaced(m[2])}")
    sub(r"(?<![\w.,#])(?!\d+000\b)\d{7,}(?![\w.,]\d)\b", lambda m: ", ".join(spaced(m[0][i:i + 3]) for i in range(0, len(m[0]), 3)))
    sub(r"(?<!\w)#(?=\d)", "number ")
    sub(r"(?<!\w)#(?=[A-Za-z])", "hashtag ")
    sub(r"(?<![\w/])24/7(?![\w/])", "24 7")
    sub(r"(?<![\w/.,])(\d{1,3}) (?=(?:1/[234]|2/3|3/4)(?![\w/]|\.\d))", r"\1 and ")      # 1 1/2 cups: "one one half cups" is no amount
    sub(r"(?<![\w/.])([123])/([234])(?![\w/]|\.\d)", lambda m: {"1/2": "one half", "1/3": "one third", "2/3": "two thirds", "1/4": "one quarter", "3/4": "three quarters"}.get(m[0], f"{m[1]} out of {m[2]}"))
    sub(r"(?<![\w/.])(\d+)/(\d+)(?![\w/]|\.\d)", lambda m: f"{m[1]} out of {m[2]}" if int(m[1]) <= int(m[2]) else m[0])
    sub(r"(?<![\w.,-])(\d{1,4}(?:\.\d+)?)\s?[-–]\s?(\d{1,4}(?:\.\d+)?)(?![\d-])", lambda m: f"{m[1]} to {m[2]}" if float(m[1]) < float(m[2]) and (len(m[1]), len(m[2])) != (3, 4) else m[0])
    sub(r"(?i)\b(\d+)\s?h\s?(\d+)\s?m(?:in)?\b", lambda m: f"{m[1]} hour{'s' * (m[1] != '1')} and {m[2]} minute{'s' * (m[2] != '1')}")
    sub(rf"(?<![\w.])({NUM})\s?({'|'.join(UNITS)})\b", unit)
    sub(r"(?i)(\d)\s?[x×]\s?(?=\d)", r"\1 by ")
    sub(r"(?i)(?<![\w.])(\d+(?:\.\d+)?)[x×](?!\w)", lambda m: m[1] + (" time" if m[1] == "1" else " times"))
    sub(r"(?i)(?<!\w)[x×](?=\d+\b)", "times ")
    sub(r"\bv(?=\d)", "version ")
    sub(r"(?<![\w.])\d+(?:\.\d+){2,}(?![\w])", lambda m: m[0].replace(".", " point " if m[0].count(".") < 3 else " dot "))
    sub(r"°\s?([CF])\b", lambda m: " degrees " + dict(C="Celsius", F="Fahrenheit")[m[1]])
    sub(r"(\d)\s?%", r"\1 percent")
    sub(r"(?<![\w)])[-−](?=\d)", "minus ")
    sub(r"(?<!\w)\+(?=\d)", "plus ")
    sub(r"~(?=\s?\d)", "about ")
    # signs
    sub(r"(?i)(?<=[a-z0-9])\s?/\s?(?=(?:month|mo|year|yr|week|day|hour|hr|user|seat|person)\b)", " a ")
    sub(r"(?i)\ba mo\b", "a month")
    sub(r"(?i)\ba yr\b", "a year")
    sub(r"(?<!\S)(?:" + "|".join(map(re.escape, sorted(WORDS, key=len, reverse=True))) + r")(?=\s|\d|,|$)", lambda m: WORDS[m[0]])
    sub(r"\s*(?:[-=]>|→|⇒|➜|➔)\s*|(?<=[A-Za-z.…]) > (?=[A-Z])", ", then ")
    sub(r"\s*[—]\s*|\s+[–-]\s+", ", ")
    sub(r"(?<=\w) = (?=\w)", " equals ")
    sub(r"(?<=\w) \+ (?=\w)", " plus ")
    if whole:
        sub(r"\|", " pipe ")
        sub(r">+", " greater than ")
    return tidy(text)


def tidy(text):
    """The signs that no voice should say. Good for every language."""
    text = re.sub(r"[*_`~^|\\<>{}\[\]←↑↓↔•]+", " ", EMOJI.sub(" ", text))
    text = re.sub(r",(?:\s*,)+", ",", " ".join(text.split()))
    text = re.sub(r"\s+(?=[.,;:!?](?:\s|$))|,\s*(?=[.;:!?])", "", text).lstrip(" ,")
    return text if re.search(r"\w", text) else ""
