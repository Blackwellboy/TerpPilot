"""Changes to marked text that need no model: big and small letters, sorting and numbering lines, blank lines, emojis, quotes, counting.

They are done here, at once, and nothing leaves the PC. Each has one exact meaning. Where a text would need judgement, like which words in a line of capitals
are names, changed() gives None, and the order goes to the model like any other.
"""
from lazy import re
import unicodedata

THIS = r"(?:(?:all of |all )?(?:this|that|it|these|those|them|everything)(?: (?:text|part|bit|sentence|sentences|paragraph|paragraphs|line|lines|word|words|list|title))?|(?:the|my) (?:(?:whole|marked|selected|entire) )?(?:text|part|sentence|sentences|paragraph|paragraphs|line|lines|word|words|list|title|selection|thing))"
SET = rf"(?:(?:make|put|write|turn|change|convert|set|switch) {THIS} (?:all )?(?:(?:in|into|to) )?(?:all )?)?"
LINES = r"(?:the |these |those |my |all |all the |them |this |it )*(?:lines?|list|items|points|rows|entries|names|words)?"
OUT = r"(?:remove|delete|drop|cut|take out|get rid of|strip|strip out|lose|clear|clear out|kill|no|without)(?: (?:the|all|any|all the|all of the|these|those|every))*"
LINK = re.compile(r"(?:https?://|www\.)\S+|(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(?<!\w)[@#]\w[\w.-]*|\b[A-Za-z]:\\\S+|(?<![\w.])(?:[\w-]+\.)+(?:com|org|net|io|dev|app|edu|gov|info|co|uk|de|fr|eu|test|txt|pdf|docx?|xlsx?|pptx?|csv|json|html?|js|css|py|md|png|jpe?g|zip|exe|mp[34])\b(?:/\S*)?")
SMALL = set("a an the and but or nor for so yet as at by in of off on per to up via vs with from into onto over".split())
SHORT = set("usa uk eu usb pdf html css faq ceo cfo cto api url gps nasa fbi cia nato tv dj diy atm".split())          # nobody writes these as "Usa"
WORD = r"(?<![\w\u0300-\u036f])[^\W\d_](?:[^\W_]|[\u0300-\u036f])*(?:['\u2019][^\W\d_](?:[^\W\d_]|[\u0300-\u036f])*)*(?![\w\u0300-\u036f])"          # an accent can be a letter of its own
EMOJI = re.compile("(?:[0-9#*]\ufe0f?\u20e3|[\U0001f1e6-\U0001f1ff]{2}|[\U0001f000-\U0001faff\u2600-\u26ff\u2700-\u2712\u2716\u271d\u2721-\u27bf\u2b1b\u2b1c\u2b50\u2b55\u231a\u231b\u23e9-\u23f3\u23f8-\u23fa\u3030\u303d]"
                   "[\ufe0f\ufe0e\U0001f3fb-\U0001f3ff\U000e0020-\U000e007f]*(?:\u200d[\U0001f000-\U0001faff\u2600-\u27bf\u2b1b][\ufe0f\U0001f3fb-\U0001f3ff]*)*|[\xa9\xae\u2122\u203c\u2049\u2139\u2194-\u21aa\u2934\u2935\u2b05-\u2b07\u25aa-\u25fe]\ufe0f)")
POINT = re.compile(r"(\s*)(?:[-*\u2022\u2013\u2014\u00b7\u25aa\u25cf\u25e6]\s+|\d{1,3}[.)]\s+)?(.*)")
TICK = re.compile(r"\[[ xX]?\]\s+")


# ---- letters
def cased(text, how):
    """Links, addresses and @names keep their letters: a link in capitals leads somewhere else."""
    out, at = [], 0
    for m in LINK.finditer(text):
        out += [how(text[at:m.start()]), m[0]]
        at = m.end()
    return "".join(out + [how(text[at:])])


def shouted(text):
    letters = [x for x in LINK.sub("", text) if x.isalpha()]
    return len(letters) > 3 and sum(map(str.isupper, letters)) > .9 * len(letters)


def titled(text, every=False):
    """every: "capitalize every word". Else the small words in the middle stay small. A word with capitals inside, like iPhone or USB, stays as it is."""
    def line(m):
        words = list(re.finditer(WORD, m[0]))
        spots = {(w.start(), w.end()): n for n, w in enumerate(words)}
        links = [x.span() for x in LINK.finditer(m[0])]

        def one(w):
            word, n = w[0], spots[w.span()]
            if any(a <= w.start() < b for a, b in links) or re.search(r"[A-Z]", word[1:]):
                return word
            if word.casefold() in SHORT:
                return word.upper()
            if m[0][w.end():w.end() + 1] == "-" == m[0][max(0, w.start() - 1):w.start()] and word.casefold() in SMALL or word == "n" and m[0][max(0, w.start() - 1):w.start()] in ("'", "\u2019"):          # state-of-the-art, rock 'n' roll
                return word
            if k := re.match(r"(?i)[odl]['\u2019](?=\w{3})|mc(?=\w{4})", word):                       # O'Brien, McDonald
                return k[0].capitalize() + word[k.end()].upper() + word[k.end() + 1:]
            if not every and 0 < n < len(words) - 1 and word.casefold() in SMALL and not re.search(r"[.:!?\u2014-]\s*$", m[0][:w.start()]):
                return word.lower()
            return word[0].title() + word[1:]
        return re.sub(WORD, one, m[0])
    return re.sub(r"[^\n]+", line, cased(text, str.lower) if shouted(text) else text)


def sentenced(text):
    """A capital at the start of each sentence and in "I". Only when no capital has to go, because nobody can tell here which ones are names."""
    words = re.findall(r"(?<![.!?:]\s)(?<!^)(?<!\n)\b[^\W\d_]{2,}", LINK.sub("", text))
    if shouted(text) or len(words) > 2 and sum(w[0].isupper() for w in words) > .5 * len(words):
        return None
    links = [x.span() for x in LINK.finditer(text)]
    free = lambda at: not any(a <= at < b for a, b in links)
    text = re.sub(r"(?:^|(?<=\n)|(?<=[.!?] )|(?<=[.!?]\n))([\s\"'\u201c(\u2022*-]*)([^\W\d_])(?![A-Z])", lambda m: m[1] + (m[2].upper() if free(m.start(2)) and not re.search(r"\b(?:e\.g|i\.e|etc|vs|approx|mr|mrs|dr|no)\. $", text[:m.start()], re.I) and not re.search(r"\b(?:[^\W\d_]\.){2,} $", text[:m.start()]) else m[2]), text)
    return re.sub(r"(?<![\w.'\u2019/-])i(?=(?:['\u2019](?:m|ll|ve|d)\b)|[\s,;!?]|\.(?!\w)|$)", lambda m: "I" if free(m.start()) else "i", text)


# ---- lines
def rows(text):
    """The lines, if this is a list of short ones, each with its indent, its mark and what it says. Else nothing: running text and paragraphs need somebody who reads them."""
    lines = text.split("\n")
    full = [x for x in lines if x.strip()]
    if len(full) < 2 or any(len(x) > 160 or len(re.findall(r"[.!?](?=\s+[A-Z])", POINT.fullmatch(x)[2])) > 1 for x in full):
        return None
    return lines


def head(lines):
    """"We need:" above a list is no point of it."""
    return bool(lines[0].strip()) and lines[0].rstrip().endswith(":") and not POINT.fullmatch(lines[0])[2] == ""


def pointed(text, mark):
    lines, n, out = rows(text), 0, []
    if not lines:
        return None
    for i, x in enumerate(lines):
        if not x.strip() or not i and head(lines):
            out.append(x)
            continue
        n += 1
        indent, said = POINT.fullmatch(x).groups()
        out.append(f"{indent}{mark or f'{n}. '}{said}")
    if not mark and any(POINT.fullmatch(x)[1] for x in lines if x.strip()):       # points below points: how those are numbered is a matter of taste
        return None
    return "\n".join(out)


def numbered(text):
    """"Number the lines" is meant for any lines."""
    n = 0
    if "\n" not in text.strip():
        return None
    again = all(re.match(r"\d{1,3}[.)] ", x) for x in text.split("\n") if x.strip())          # they have numbers: new ones, and not a second one each

    def one(x):
        nonlocal n
        if not x.strip():
            return x
        n += 1
        return f"{n}. " + (POINT.fullmatch(x)[2] if again or re.match("[-*\u2022] ", x) else x)
    return "\n".join(map(one, text.split("\n")))


def ordered(text, back=False):
    """A to Z. A mark or a number in front of a line does not count, and the numbers stay where they are."""
    end = text[len(text.rstrip("\n")):]
    lines = rows(text[:len(text) - len(end)])
    if not lines or not all(x.strip() for x in lines):
        return None
    top, lines = (lines[:1], lines[1:]) if head(lines) else ([], lines)
    parts = [(x[:len(x) - len(POINT.fullmatch(x)[2])], POINT.fullmatch(x)[2]) for x in lines]
    if len({len(x) - len(x.lstrip()) for x in lines}) > 1:          # what is indented belongs to the line above it
        return None

    def plain(x):
        """Without accents, marks and boxes to tick. A number counts as one: "item 2" is before "item 10"."""
        said = "".join(c for c in unicodedata.normalize("NFD", TICK.sub("", x[1], count=1).casefold().translate(LIKE)) if not unicodedata.combining(c)).lstrip("\"'\u201c([")
        return [(0, int(y), "") if y.isdecimal() else (1, 0, y) for y in re.split(r"(\d+)", said) if y]
    done = sorted(parts, key=plain, reverse=back)
    if all(re.match(r"\s*\d", a) for a, _ in parts):
        done = [(a, b) for (a, _), (_, b) in zip(parts, done)]
    return "\n".join(top + [a + b for a, b in done]) + end


LIKE = str.maketrans({"\u0142": "l", "\xf8": "o", "\u0111": "d", "\xe6": "ae", "\u0153": "oe"})


def turned(text):
    """The last line first. Numbers in front stay where they are, and so does a line break at the end."""
    end = text[len(text.rstrip("\n")):]
    lines = text[:len(text) - len(end)].split("\n")
    if len(lines) < 2:
        return None
    marks = [re.match(r"\s*\d{1,3}[.)]\s+", x) for x in lines]
    if all(marks):
        return "\n".join(m[0] + x[n.end():] for m, x, n in zip(marks, lines[::-1], marks[::-1])) + end
    return "\n".join(lines[::-1]) + end


def joined(text):
    lines = [x.strip() for x in text.split("\n") if x.strip()]
    return re.sub(r"(?<=[^\W\d_]-)\n(?=[^\W\d_])", "", "\n".join(lines)).replace("\n", " ") if not any(re.match(r"(?:[-*\u2022]|\d{1,3}[.)])\s", x) for x in lines) else None          # points in one line are no sentence yet


def once(text):
    seen, out = set(), []
    for x in text.split("\n"):
        if not x.strip() or x.strip() not in seen:
            out.append(x)
        seen.add(x.strip())
    return "\n".join(out)


# ---- signs
def bare(text):
    """Without emojis, and without the space that stood before one."""
    text = re.sub(rf"(?:(?<=\S) (?={EMOJI.pattern}))?{EMOJI.pattern}(?:(?<=.)(?=\n|$))?", "\0", text)
    text = re.sub(r"(?m)^(?:[ \0]*\0[ \0]*)\n", "", text)                     # a line of nothing else goes as a whole
    text = re.sub(r"(?<=[^\W_])\0+(?=[^\W_])", " ", text)
    text = re.sub(r"(?m)^(?:\0+ ?)+", "", text)
    return re.sub(r"\0+", "", text)


def straight(text):
    return re.sub("[\u201c\u201d\u201e\u201f\u2033]", '"', re.sub("[\u2018\u2019\u201a\u201b\u2032]", "'", text))


def around(a, b):
    return lambda text: f"{a}{text}{b}"


def counted(text):
    """What the bar says: the count they asked about is the first."""
    n = lambda k, what: f"{k:,} {what}{'s' * (k != 1)}"
    words = len(re.findall(r"[^\W_][\w'\u2019.,:/@+-]*", text))
    lines, marks = [x for x in text.split("\n") if x.strip()], len(text)
    ends = len([x for x in re.split(r"(?<=[.!?\u2026])[\"'\u201d)]*(?:\s+|$)|\n+", text) if x.strip()])
    return {"word": n(words, "word"), "character": n(marks, "character"), "line": n(len(lines), "line"), "sentence": n(ends, "sentence")}


COUNT = re.compile(rf"(?:count|how many) (?:the |all the )?(?P<what>words?|characters|letters|lines|sentences)(?: (?:(?:are|is|there) )*(?:(?:in|of) )?(?:{THIS}|here|there|that))?(?: (?:have|has))?|(?P<w2>word|character|letter|line) count(?: (?:of|for) {THIS})?|what's the (?P<w3>word|character|letter|line) count(?: (?:of|for|here).*)?|how many words is {THIS}")
WAYS = [(re.compile(rule), way) for rule, way in (
    (rf"{SET}(?:(?:all )?caps|(?:all )?upper ?case(?: letters)?|(?:all )?capital letters|(?:all )?capitals|block letters)|uppercase {THIS}|(?:make|put|write) {THIS} (?:all )?(?:caps|big letters)", lambda t: cased(t, str.upper)),
    (rf"{SET}(?:all )?(?:lower ?case(?: letters)?|small letters)|lowercase {THIS}|no capitals|(?:{OUT}) capitals", lambda t: cased(t, str.lower)),
    (rf"{SET}(?:a )?title ?case|title ?case {THIS}", titled),
    (rf"capitali[sz]e (?:every|each|all|all the|the first letter of (?:every|each)) words?(?: (?:in|of) {THIS})?", lambda t: titled(t, True)),
    (rf"{SET}(?:normal )?sentence ?case|sentence ?case {THIS}", sentenced),
    (rf"(?:sort|order|arrange|alphabeti[sz]e)(?: {LINES})? ?(?:alphabetically|(?:in|into) alphabetical order|by (?:name|alphabet)|from a to z|a to z)|alphabeti[sz]e {LINES}|(?:put|get) {THIS} (?:in|into) alphabetical order|alphabetical order", ordered),
    (rf"(?:sort|order|arrange)(?: {LINES})? ?(?:(?:in )?reverse(?:d)? (?:alphabetically|alphabetical order)|from z to a|z to a|alphabetically backwards)", lambda t: ordered(t, True)),
    (rf"(?:(?:make|turn|put|change|convert|format) {THIS} (?:(?:in|into|to|as) )?)?(?:a |an )?(?:bullet(?:ed|ted)?(?: point)? list|bullets|bullet points|list with bullets)|(?:add|put) bullets(?: (?:to|in front of|before) (?:{THIS}|(?:the|every|each) lines?))?|bullet {THIS}", lambda t: pointed(t, "- ")),
    (rf"(?:(?:make|turn|put|change|convert|format) {THIS} (?:(?:in|into|to|as) )?)?(?:a |an )?(?:numbered list|list with numbers)", lambda t: pointed(t, "")),
    (r"(?:number|add numbers to|add line numbers to|put numbers (?:in front of|before|on)) (?:the|these|those|all|all the|my|every|each) (?:lines?|items|points|rows)|add line numbers", numbered),
    (rf"(?:{OUT} (?:blank|empty) lines|(?=.*\b(?:any|every) (?:blank|empty) line){OUT} (?:blank|empty) line)(?: (?:in|from|out of|of) {THIS}| between (?:(?:the|these|all|all the) )?(?:lines|paragraphs|items|points|sentences|them))?", lambda t: "\n".join(x for x in t.split("\n") if x.strip())),
    (rf"{OUT} (?:line ?breaks|new ?lines)|(?:join|merge) (?:the |these |those |all |all the )?lines(?: (?:together|into one(?: line)?))?|(?:make|put|join) {THIS} (?:all )?(?:(?:in|on|into|onto) )?(?:one|a single) line", joined),
    (rf"{OUT} (?:emojis?|emoticons|smileys)(?: (?:from|in|out of) {THIS})?", bare),
    (rf"(?:{SET}|use )?(?:straight|plain|dumb) quotes|(?:straighten|unsmart) (?:the |all |all the )?quotes|(?:{OUT}|replace) (?:the )?(?:curly|smart) quotes(?: with straight (?:ones|quotes))?", straight),
    (rf"{OUT} (?:double|extra|duplicate|repeated|multiple) spaces", lambda t: re.sub(r"(?<=\S)[ \t]{2,}(?=\S)", " ", re.sub(r"(?m)[ \t]+$", "", t))),
    (rf"{OUT} (?:duplicates?|duplicate lines|repeated lines|double lines)", once),
    (r"(?:reverse|flip) (?:the )?(?:lines|order of the lines|line order)", turned),
    (rf"(?:put|wrap) {THIS} in (?:double )?(?:quotes|quotation marks)|(?:put|add) (?:quotes|quotation marks) around {THIS}", around('"', '"')),
    (rf"(?:put|wrap) {THIS} in (?:round )?(?:brackets|parentheses)|(?:put|add) (?:brackets|parentheses) around {THIS}", around("(", ")")))]
FRONT = re.compile(r"^(?:(?:please|can you|could you|would you|okay|ok|now|hey|terp ?pilot|and|just) )+")
END = re.compile(r"(?: (?:please|now|for me|thanks|thank you))+$")


def bared(said):
    said = " ".join(re.sub(r"[^\w'\s]|_", " ", str(said or "").casefold().replace("\u2019", "'")).split())
    return END.sub("", FRONT.sub("", said + " ").strip())


def asked(said):
    """Is this one of these orders? They are never words to put there instead, whatever is marked."""
    said = bared(said)
    return bool(COUNT.fullmatch(said)) or any(rule.fullmatch(said) for rule, _ in WAYS)


def count(said, text):
    """What the bar says to "how many words is this", or nothing."""
    if not (m := COUNT.fullmatch(bared(said))):
        return None
    all_ = counted(text)
    what = (m["what"] or m["w2"] or m["w3"] or "word").rstrip("s").replace("letter", "character")
    first = all_.pop(what)
    return first, ", ".join(v for k, v in all_.items() if k != "line" or not v.startswith("1 "))


def changed(said, text):
    """The new text, or None if this order, or this text, is one for the model."""
    said = bared(said)
    new = next((way(text.replace("\r\n", "\n")) for rule, way in WAYS if rule.fullmatch(said)), None)
    return new if new is None or "\r\n" not in text else new.replace("\n", "\r\n")
