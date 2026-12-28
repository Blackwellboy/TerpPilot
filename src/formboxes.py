"""One box of a form, and how what is said into it is written: "sam dot lee at example dot com" is sam.lee@example.com where the box is called "Email".

What a box is called comes from the page, so it is only ever compared with the lists below. It can pick one of FORMS and nothing else: it causes no step, is never
typed, and never reaches a model. Even a wrong pick does little: an address, a number or a date is only rewritten when all that was said is one.

  form()     the label and the role of a box -> the way it is written, or "" for a box like any other
  put()      what was said, written that way
  remark()   in a code editor: does the cursor stand in a comment, where people write sentences?
"""
import datetime
from lazy import re
from decimal import Decimal

import tongue
import words

FORMS = dict(email="an e-mail address in one piece, in small letters", people="addresses or names, no full stop at the end", contact="an e-mail address, a phone number or a name, no full stop at the end", web="a web address in one piece",
             phone="a phone number in digits", user="a user name, no full stop at the end", number="a number in digits", amount="an amount in digits", date="a date, no full stop at the end", title="no full stop at the end",
             tags="no full stop at the end", file="a file name, no full stop at the end", name="no full stop at the end", line="no full stop at the end", commit="no full stop behind the first line")

# ---- what the box is called ----------------------------------------------------
_P = r"(?:(?:what is|what's|please|enter|type|add|provide|edit|new|your|the|a|an|their|my|our|this|work|home|office|business|personal|private|primary|secondary|main|contact|customer|client|guest|company|billing|shipping|delivery|invoice|login|account|confirm|repeat|recovery|backup|alternative|mobile|unit|total|minimum|maximum|min|max|sender's|recipient's|recipient|reply-to) )*"
_OF = r"(?: (?:of|for|on) .{1,60})?"
_MAIL, _PHONE, _USER = r"e-?mail(?: ?-?address(?:es)?| id)?", r"(?:(?:tele)?phone|mobile|cell|cell phone|mobile phone|tel|fax)(?: (?:number|no\.?|nr\.?))?", r"(?:user ?name|user id|login(?: name)?|screen name|handle)"
_COIN = {"$": r"\$|\b(?:usd|dollars?)\b", "\u20ac": r"\u20ac|\b(?:eur|euros?)\b", "\u00a3": r"\u00a3|\b(?:gbp|pounds?)\b"}
COMMIT = re.compile(r"(?:git )?commit message\b|message \([^)]*\bcommit\b|source control input\b")
TITLE = re.compile(r"(?:(?:add|enter|edit|new|the|a|an|your|mail|e-?mail|message|event|meeting|issue|task|post|page|document|card|pull request|pr|merge request|ticket|video|article|job|untitled) )*(?:subject|title|headline)(?: line)?(?: (?:of|for) .{1,60})?|issue summary|betreff|asunto|objet|assunto|oggetto")
TALK = re.compile(r"(?:message|reply|respond|comment|write|compose|draft|ask|describe|tell|explain|why|send|search|find|filter|notes?|body|description)\b")          # a box for sentences, whatever comes behind
CONTACT = re.compile(rf"{_P}(?:{_MAIL}|{_PHONE}|{_USER})(?:, (?:{_MAIL}|{_PHONE}|{_USER}))*(?:,? or |,? and |/| / ){_P}(?:{_MAIL}|{_PHONE}|{_USER})")
RULES = [(kind, re.compile(rule)) for kind, rule in dict(
    file=_P + r"(?:file ?name|name of the file)", people=r"(?:to|cc|bcc|recipients?|(?:to|cc|bcc) recipients)", email=_P + _MAIL + _OF + r"|e-mail-adresse|correo electr\u00f3nico|adresse e-?mail|indirizzo e-?mail|endere\u00e7o de e-?mail",
    web=rf"{_P}(?:(?:web ?site|web ?page|web|page|link|profile|portfolio|linkedin|github) ){{0,2}}(?:web ?site|web ?page|url|link|web address)(?: (?:url|address|link))?{_OF}", phone=rf"{_P}{_PHONE}{_OF}", user=_P + _USER,
    number=rf"{_P}(?:quantity|qty|age|percentage|percent|how many .{{1,60}}|number of (?!the\b|your\b).{{1,60}})", amount=rf"{_P}(?:amount|price|cost|total|budget|salary|fee|discount|tip|rate)(?: (?:due|paid|per \w+|in \w+))?{_OF}",
    date=rf"{_P}(?:(?:\w+ )?date|deadline|birthday|dob|date of birth)(?: of birth)?{_OF}", tags=_P + r"(?:tags?|keywords?|hashtags?|labels)", name=r"(?:[\w'\u2019-]+ ){0,5}(?:names?|nickname)(?: (?:of|on|for|as) .{1,60})?",
    line=_P + r"(?:street|city|town|country|state|county|region|post(?:al)? ?code|zip(?: code)?|company|organi[sz]ation|employer|job title|occupation|department|location|(?:street )?address(?: line \d)?|(?:order|reference|account|invoice|customer) number)").items()]
SHAPE = re.compile(r"\b(d{1,2}|m{1,2}|y{4})([/.-])(d{1,2}|m{1,2}|y{4})\2(d{1,2}|m{1,2}|y{4})\b")


def form(label, role=""):
    """How to write in the box that is called this. role: what kind of box it says it is; a Spinner takes a number and nothing else, a Document is a whole page."""
    low = " ".join(str(label or "")[:200].casefold().replace("\u2019", "'").split())
    if role == "Document":
        return ""
    if role == "Spinner":
        return "number" + next((" " + sign for sign, rule in _COIN.items() if re.search(rule, low)), " %" if re.search(r"%|\bpercent", low) else " ")
    if COMMIT.match(low):
        return "commit"
    name = re.sub(r"\([^)]*\)|\[[^\]]*\]|\*", " ", low)
    if CONTACT.fullmatch(" ".join(name.split()).strip(" :?.\u2026")):
        return "contact"
    name = " ".join(re.split(r"[,;:?\u2026]|\.(?:\s|$)| - ", name)[0].split())           # "Tags, separated by commas", "Email: we never share it"
    if not name or len(name) > 80 or "#" in name or "@" in name:
        return ""
    if TITLE.fullmatch(name):
        return "title"
    if TALK.match(name):
        return ""
    kind = next((kind for kind, rule in RULES if rule.fullmatch(name)), "")
    if kind in ("number", "amount"):
        sign = next((sign for sign, rule in _COIN.items() if re.search(rule, low)), "%" if "%" in low or "percent" in low else "")
        return f"number {sign}" if sign else kind
    m = SHAPE.search(low) if kind == "date" else None
    return f"date {m[0]}" if m and {m[1][0], m[3][0], m[4][0]} == set("dmy") else kind


# ---- what was said -----------------------------------------------------------------
IS = re.compile(r"^(?:(?:(?:my|our|the|his|her|their) )?(?:new |work |home |private )?(?:e-?mail(?: address)?|web ?site|web address|url|(?:(?:tele)?phone |mobile |cell )?number) is|it's|it is),? ", re.I)       # only taken off when an address or a number is all that follows
ASIDE = re.compile(r",? (?:and )?(?:it's )?(?:all )?(?:in )?(?:one word|lower ?case|small letters|no spaces)(?=[,.]|$)", re.I)
SIGNS = {"dot": ".", "period": ".", "underscore": "_", "dash": "-", "hyphen": "-", "plus": "+"}
NOT_LOCAL = set("me my to the is are was a an it send or and for please i you your his her their our from with at on in of that this write not call meet look see we he she they us be here there by email mail contact reach visit".split())
NOT_HOST = set("to is are at me it see look please on for go visit and or i open check find from with in of that".split())
EMAIL = re.compile(r"[\w%+-]+(?:\.[\w%+-]+)*@(?:[^\W_][\w-]*\.)+[^\W\d_]{2,24}")
WEB = re.compile(r"(https?://)?((?:[^\W_][\w-]*\.)+[^\W\d_]{2,24})(:\d+)?([/?#]\S*)?", re.I)


def signs(text, which=SIGNS):
    """"Sam dot lee" is sam.lee. Only between two words: Dot is a name as well."""
    return re.sub(rf"(?<=\w)\s+({'|'.join(which)})\s+(?=\w)", lambda m: which[m[1].casefold()], text, flags=re.I)


def joined(part, never, most=3):
    """Words that are one piece in an address, or nothing if they are a sentence."""
    pieces = [re.sub("-", "", p) if re.fullmatch(r"(?:[A-Z]-){2,}[A-Z]", p) else p for p in part.split()]           # spelled: S-A-M
    if not pieces or len(pieces) > 1 and not all(len(p) == 1 for p in pieces) and (len(pieces) > most or any(p.casefold() in never for p in pieces)):
        return ""
    if len(pieces) > 1 and all(p.casefold() in words.DIGITS or p.isdigit() for p in pieces[1:]):           # "anna twenty two" and "anna 22"
        pieces = pieces[:1] + words.numbers(" ".join(pieces[1:]))
    return "".join(pieces)


def email(text):
    """One e-mail address, or nothing if this is something else."""
    text = signs(ASIDE.sub("", IS.sub("", re.sub(r"[.!?]+$", "", text.strip()))))
    text = re.sub(r"[.,]\s+", " ", text)            # a breath in the middle of it
    text = re.sub(r"\s*@\s*", "@", text) if "@" in text else re.sub(r"\s+at(?: sign)?\s+", "@", text, flags=re.I)
    local, _, host = text.partition("@")
    if not local or not host or "@" in host:
        return ""
    whole = f"{joined(local, NOT_LOCAL)}@{joined(host, NOT_LOCAL)}".lower()
    return whole if EMAIL.fullmatch(whole) else ""


def emails(text):
    """One or several, or nothing."""
    if one := email(text):
        return one
    each = [email(x) for x in re.split(r"[,;]\s+(?:and\s+)?|\s+and\s+", text.strip())]
    return ", ".join(each) if len(each) > 1 and all(each) else ""


def web(text):
    """A web address, or nothing."""
    text = IS.sub("", re.sub(r"[.!?]+$", "", text.strip()))
    spoken = re.search(r"(?i)\w\s+dot\s+\w", text)
    text = re.sub(r"(?i)\s*\bcolon,?\s+(?:(?:forward )?slash (?:forward )?slash|double slash)\s+", "://", text)
    text = re.sub(r"(?i)(?<=\w)(?:\s+forward)?\s+slash(?:\s+(?=\w)|$)", "/", re.sub(r"(?i)\b(?:w w w|double-?u double-?u double-?u)\b", "www", text))
    text = signs(text, {k: v for k, v in SIGNS.items() if k not in ("period", "plus")})
    host, slash, path = re.match(r"((?:https?://)?[^/?#]*)([/?#]?)(.*)", text, re.S | re.I).groups()
    if " " in host:
        host = joined(host, NOT_HOST) if spoken else ""
    if not host or " " in path:
        return ""
    if spoken:                                      # the capital is the listener's: "slash Docs"
        path = re.sub(r"\b[A-Z][a-z]+\b", lambda m: m[0].lower(), path)
    m = WEB.fullmatch(host + slash + path)
    return (m[1] or "").lower() + m[2].lower() + (m[3] or "") + (m[4] or "") if m else ""


TENS = set("twenty thirty forty fourty fifty sixty seventy eighty ninety".split())


def phone(text):
    """A phone number in digits, in the groups in which it was said, or nothing."""
    text, more = IS.sub("", re.sub(r"[.!?]+$", "", text.strip())), ""
    if m := re.search(r"(?i),? (?:extension|ext\.?) ([\w ]+)$", text):
        more = "".join(words.numbers(m[1]))
        if not more.isdigit():
            return ""
        text, more = text[:m.start()], " ext. " + more
    if re.fullmatch(r"\+?[\d(][\d\s()./-]*\d", text):
        out = " ".join(text.split())
        out = re.sub(r"\s", "", out) if re.fullmatch(r"\+?\d(?: \d)+", out) else out
    else:
        chunks, plus = [], bool(re.match(r"(?i)plus ", text))
        for chunk in re.split(r"[,.;]\s+", re.sub(r"(?i)^plus ", "", text)):
            run, times, before = [], 1, ""                      # pieces, and whether the last one grows: digits that are said one by one stand together
            said = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", chunk.casefold()).split()
            for i, w in enumerate(said):
                if w in ("double", "triple"):
                    times = 2 if w == "double" else 3
                    continue
                if w == "hundred" and run and run[-1][0] in "123456789" and len(run[-1]) == 1:
                    run[-1] += "00"
                    continue
                if w == "hundred" and run and run[-1][-1] in "123456789" and run[-1].isdigit():
                    run[-1:] = [run[-1][:-1], run[-1][-1] + "00"]           # "one eight hundred"
                    continue
                d = "0" if w in ("oh", "o") else words.DIGITS.get(w) or w
                if not re.fullmatch(r"\+?\(?\d[\d()/-]*", d) or times > 1 and len(d) > 1:
                    return ""
                d, times = d * times, 1
                if w in TENS and run and run[-1].isdigit() and not run[-1].endswith("00") and words.DIGITS.get("".join(said[i + 1:i + 2]), "0") in tuple("123456789"):
                    run[-1] += d[0]                     # "five fifty five" is 555 and not 5505: the five of it comes next
                    before = w
                    continue
                grown = run and run[-1].isdigit() and not run[-1].endswith("00") or run and w in ("oh", "o", "zero", "0")
                tens = run and grown and len(run[-1]) == 2 and run[-1][1] == "0" and len(d) == 1 and d != "0" and words.DIGITS.get(before) == run[-1]
                if tens:                            # "twenty five"
                    run[-1] = run[-1][0] + d
                elif grown and w in words.DIGITS | {"oh": "0", "o": "0"} or grown and len(w) == 1 and len(before) == 1:
                    run[-1] += d
                else:
                    run.append(d)
                before = w
            if times > 1:
                return ""
            chunks += run
        out = ("+" if plus else "") + " ".join(chunks)
    return out + more if 5 <= sum(x.isdigit() for x in out) <= 15 else ""


SCALES = {"thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}


def number(text):
    """Digits for a number that was said, or nothing if it is not one single number: "nineteen ninety nine" is a year or a price, so it is neither here."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text.strip().casefold())
    if re.match(r"0\d", text):                      # a postcode or a code, and its zero is part of it
        return ""
    said = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text).split()
    minus = bool(said) and said[0] in ("minus", "negative")
    said = said[minus:]
    if said[:1] in (["a"], ["an"]) and said[1:2] and said[1] in {"hundred", *SCALES}:
        said[0] = "one"
    total, cur, last, seen = Decimal(0), None, 10 ** 12, ""
    for i, w in enumerate(said):
        if re.fullmatch(r"-?\d+(?:\.\d+)?", w):
            if cur is not None or seen:
                return ""
            cur = Decimal(w)
        elif w in words.DIGITS:
            n = int(words.DIGITS[w])
            if cur is not None and (seen == "digits" or n == 0 or (cur % 100 if n > 9 else cur % 10 or cur % 100 == 10)):
                return ""
            cur = (cur or 0) + n
        elif w == "hundred" and cur and cur < 100 and cur % 1 == 0:
            cur *= 100
        elif w in SCALES and cur and SCALES[w] < last:
            total, cur, last = total + cur * SCALES[w], None, SCALES[w]
        elif w == "and" and i + 1 < len(said) and said[i - 1] in {"hundred", *SCALES}:
            continue
        elif w == "point" and i and i + 1 < len(said) and seen != "digits" and all(re.fullmatch(r"\d", words.DIGITS.get(x, x)) for x in said[i + 1:]):
            return ("-" if minus else "") + str(total + (cur or 0)) + "." + "".join(words.DIGITS.get(x, x) for x in said[i + 1:])
        else:
            return ""
        seen = "digits" if w[0].isdigit() or w[0] == "-" else w
    if not said or seen == "and":
        return ""
    whole = format((total + (cur or 0)).normalize(), "f") if total else str(cur)
    return ("-" if minus else "") + whole


PRICE = re.compile(r"(?i)(.+?)[ -]((?:forty|ninety)[- ](?:five|nine))[.!]?$")


def price(text):
    """"Nineteen ninety-nine" in a box for a price is 19.99. Only with an ending that prices have: "twelve fifty" is as often 1,250."""
    m = PRICE.match(text.strip())
    whole, part = (number(m[1]), number(m[2])) if m else ("", "")
    return f"{whole}.{part}" if whole.isdigit() and int(whole) < 100 else ""


HOUSE = re.compile(rf"(?i)((?!one\b)(?:{'|'.join(words.DIGITS)})(?:[ -](?:{'|'.join(w for w, n in words.DIGITS.items() if 0 < int(n) < 10)}))?) (?!mile )(?=[A-Za-z']+ )(?![A-Za-z']+s )(?=[^\d]*?\b(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr|way|court|place|square|boulevard|blvd|close|terrace)\b(?! \d))")


def street(text):
    """"Twelve Oak Street, apartment 4" is number 12. "Seven Sisters Road" and "Eight Mile Road" are names."""
    m = HOUSE.match(text)
    n = number(m[1]) if m else ""
    return n and n + text[m.end(1):]


COIN = re.compile(r"(?i)(-?)([$\u20ac\u00a3])? ?(.+?)(?: ?(%|\u20ac)| (percent|dollars?|euros?|pounds?|usd|eur|gbp)(?: (?:and )?(.+?) cents?)?)?")


def amount(text, only=None, sheet=False):
    """A number in digits, or nothing. only: the sign that the box has already, so it is not written again; " " for a box that takes no sign at all. sheet: with the signs a sheet understands."""
    m = COIN.fullmatch(re.sub(r"[.!]+$", "", text.strip()))
    if sheet and re.fullmatch(r"\d[\d ,.]* ?pounds?[.!]?", text.strip(), re.I):          # a weight as well as money
        return ""
    if not m or not (n := number(m[3])) or m[2] and m[4] or m[1] and n[0] == "-":
        return ""
    if m[6]:
        cents = number(m[6])
        if not cents.isdigit() or int(cents) > 99 or "." in n:
            return ""
        n += f".{int(cents):02}"
    n, word = m[1] + n, (m[5] or "").casefold()
    unit = m[2] or m[4] or ("%" if word == "percent" else next((sign for sign, rule in _COIN.items() if word and re.search(rule, word)), ""))
    if not unit or only == unit or only == " ":
        return n
    if only and unit:                               # euros into a box for dollars: that is for them to sort out
        return ""
    if sheet:
        return n + "%" if unit == "%" else unit + n if n[0] != "-" else f"-{unit}{n[1:]}"
    return n + "%" if unit == "%" else re.sub(r"[.!]+$", "", text.strip()) if re.search(r"\d", text) else f"{n} {word}"          # "$1,200" stays as it was heard


MONTHS = "january february march april may june july august september october november december".split()
_M = "(" + "|".join(f"{m[:3]}(?:{m[3:]})?" if m[3:] else m for m in MONTHS) + r")\.?"
DATES = [re.compile(r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,? )?" + p, re.I) for p in (rf"(?P<m>{_M}) (?P<d>\d\d?)(?:st|nd|rd|th)?,? (?P<y>\d{{4}})", rf"(?:the )?(?P<d>\d\d?)(?:st|nd|rd|th)?(?: of)? (?P<m>{_M}),? (?P<y>\d{{4}})", r"(?P<y>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)")]


def date(text, shape):
    """A whole date, the way the box asks for it: DD/MM/YYYY. Nothing when the year was not said, or when it could be read in two ways."""
    m = next((m for rule in DATES if (m := rule.fullmatch(re.sub(r"[.!]+$", "", text.strip())))), None)
    if not m:
        return ""
    try:
        d = datetime.date(int(m["y"]), int(m["m"]) if m["m"].isdigit() else next(i for i, name in enumerate(MONTHS, 1) if name.startswith(m["m"][:3].casefold())), int(m["d"]))
    except ValueError:                              # February 30
        return ""
    return re.sub(r"y{4}|m+|d+", lambda x: str(dict(y=d.year, m=d.month, d=d.day)[x[0][0]]).zfill(len(x[0])), shape)


ENDINGS = "docx?|xlsx?|pptx?|pdf|txt|md|csv|json|xml|html?|css|js|ts|py|png|jpe?g|gif|svg|mp[34]|wav|zip|psd|rtf|odt|ods|toml|ya?ml|ini|log|bat|ps1|sql"
INNER = re.compile(r"(?<!\b[A-Z])(?<!\b[JSDM]r)(?<!\bMrs)(?<!\bMs)(?<!\bSt)(?<!\bNo)(?<!\bInc)(?<!\bLtd)[.!?](?=\s+\S)")


def put(text, kind, unstopped):
    """What was said, as it goes into a box of this kind. unstopped: takes the last full stop off."""
    kind, _, more = kind.partition(" ")
    if kind == "commit":
        first, line, rest = text.partition("\n")
        return (first if INNER.search(first) else unstopped(first)) + line + rest
    if tongue.code == "en":
        new = dict(email=emails, people=emails, web=web, phone=phone).get(kind, lambda t: "")(text)
        if kind == "contact":
            new = email(text) or phone(text)
        elif kind in ("number", "amount"):
            new = amount(text, more or (" " if text and kind == "number" and _ else None))
        elif kind == "date" and more:
            new = date(text, more)
        elif kind == "file" and "\n" not in text:
            new = signs(re.sub(rf"(?i)\s+dot\s+({ENDINGS})(?=\W*$)", lambda m: "." + m[1].lower(), unstopped(text)), {"underscore": "_", "hyphen": "-"})
        if kind == "user" or kind == "contact" and not new:
            new = email(text) or signs(unstopped(text), {k: SIGNS[k] for k in ("dot", "underscore", "hyphen", "dash")})
        elif kind == "line" and (spelled := re.sub(r"[.!]+$", "", text)) and re.fullmatch(r"\w(?:[ -]\w){2,}", spelled) and re.search(r"\d", spelled):       # a postcode or an order number, said one by one
            new = re.sub(r"[ -]", "", spelled)
        if kind == "amount" or kind == "number" and more in _COIN:
            new = new or price(text)
        elif kind == "line":
            new = new or street(unstopped(text))
        if new:
            return new
    elif kind in ("email", "people", "contact") and EMAIL.fullmatch(text.rstrip(".")):
        return text.rstrip(".").lower()
    if kind == "title" or len(text.split()) < 13 and not INNER.search(text):           # several sentences are no name and no address: that box is for something else
        return unstopped(text)
    return text


# ---- comments in code --------------------------------------------------------------
REMARK = re.compile(r"\s*(?://+!?|/\*+!?|\*(?= )|#+(?= |$)|--(?= |$)|<!--|;;+|\"\"\"|''')(.*)", re.S)
BEHIND = re.compile(r".*?[;{},]\s*//(.*)|.*?\S\s{2,}#(?: (.*)|$)", re.S)
PROSE = re.compile(r"[^\s/\\:*?\"<>|][^/\\:*?\"<>|]*\.(?:md|markdown|txt|rst|adoc)(?=$|[\s,)*\u2022\u25cf])", re.I)


def remark(before):
    """What stands in the comment so far, if the line before the cursor is one, or None. "a // b" divides in Python, and "https://" is in the middle of a text, so a comment behind code has to look like one."""
    line = str(before or "").split("\n")[-1]
    m = REMARK.fullmatch(line)
    if m:
        return m[1]
    m = BEHIND.fullmatch(line)
    code = line[:m.start(1) if m[1] is not None else m.start(2)] if m else ""
    return None if not m or any(code.count(q) % 2 for q in "\"'`") else m[1] or m[2] or ""


def prose(*names):
    """Is this a file for sentences? A code editor also opens notes.md and todo.txt."""
    return any(PROSE.search(re.split(r" [-\u2013\u2014] ", str(name or ""))[0][:200]) for name in names)
