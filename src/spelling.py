"""Letter by letter, for names, codes and addresses that no listener writes right: "spell T E R P", "spell alpha bravo seven", "spell capital j o h n at sign
example dot com", and "spell mode" for everything until "done". And the other way round: "spell that" says what is marked, or the word at the cursor, letter by letter.

What is spelled stands in small letters, because listeners write single letters large or small as they like: large ones are said, "capital j" or "all caps".

  letters()     what was heard, as letters, digits and signs. Nothing at all when one word of it is not understood. No model
  spelled()     the same for "spell ...", where talk about spelling has to be told from spelling
  aloud()       a text as somebody spells it to somebody who cannot see it
  Speller       spelling in the middle of dictation. What was spelled is kept as signs that no rule for sentences knows, so none of them changes it: see marked()
  Spelling      the part for calls. It types the way dictation does: never into a password box, a game, a terminal or a window he wants left alone
"""
import re
import time
import unicodedata
from types import SimpleNamespace

import words

NATO = {w: w[0] for w in ("alpha alfa bravo charlie charley delta echo foxtrot golf hotel india juliet juliett juliette kilo lima mike november oscar papa quebec romeo sierra tango uniform "
                          "victor whiskey whisky xray yankee zulu").split()} | {"x ray": "x", "fox trot": "f"}
SOUNDS = {w: x for x, all_ in dict(a="ay eh", b="be bee", c="see sea cee si", d="dee", e="ee", f="eff ef", g="gee jee", h="aitch haitch", i="eye aye", j="jay", k="kay", l="el ell elle", m="em", n="en", o="oh owe", p="pee pea",
                                   q="cue queue", r="are ar", s="ess es", t="tee tea", u="you yew", v="vee", x="ex", y="why wye", z="zee zed", **{"1": "won", "2": "to too", "4": "for fore", "8": "ate", "0": "nought naught"}).items() for w in all_.split()}
PLAIN = {"to", "too", "for", "fore", "ate", "won"}          # "write the letter to B", "spell out A to Z": digits only for somebody who is spelling for certain
W = {"double u": "w", "double you": "w", "double ewe": "w", "double yew": "w"}
SIGNS = {name: sign for sign, names in {
    ".": "dot|period|point|full stop", ",": "comma", "@": "at sign|at symbol|at the rate", "-": "dash|hyphen|minus|minus sign", "_": "underscore|under score", "/": "slash|forward slash", "\\": "backslash|back slash",
    ":": "colon", ";": "semicolon|semi colon", "'": "apostrophe|single quote", '"': "quote|quote mark|quotation mark|double quote", "!": "exclamation mark|exclamation point|bang", "?": "question mark",
    "#": "hash|hash sign|hashtag|hash tag|pound sign|number sign", "$": "dollar|dollar sign", "%": "percent|percent sign", "&": "ampersand|and sign", "*": "asterisk|star", "+": "plus|plus sign", "=": "equals|equal sign|equals sign",
    "~": "tilde", "|": "pipe|vertical bar", "^": "caret", "`": "backtick|back tick", "(": "open paren|open parenthesis|open parentheses|left paren|left parenthesis", ")": "close paren|close parenthesis|close parentheses|right paren|right parenthesis",
    "[": "open bracket|open square bracket|left bracket|left square bracket", "]": "close bracket|close square bracket|right bracket|right square bracket", "{": "open brace|open curly bracket|left brace", "}": "close brace|close curly bracket|right brace",
    "<": "less than|less than sign", ">": "greater than|greater than sign", " ": "space|space bar|blank", "\u20ac": "euro sign", "\u00a3": "sterling sign"}.items() for name in names.split("|")}
ONCE = dict.fromkeys(("capital", "capital letter", "cap", "uppercase", "upper case", "uppercase letter", "upper case letter"), str.upper) | dict.fromkeys(("small", "small letter", "lowercase", "lower case", "lowercase letter", "lower case letter"), str.lower)
ALWAYS = (dict.fromkeys(("all caps", "in all caps", "all in caps", "in caps", "all capitals", "in capitals", "capitals", "all capital letters", "in capital letters", "capital letters", "all uppercase", "all upper case", "in uppercase", "in upper case", "caps on", "all caps on", "caps lock on"), str.upper)
          | dict.fromkeys(("caps off", "all caps off", "caps lock off", "no caps", "all lowercase", "all lower case", "in lowercase", "in lower case", "small letters", "in small letters", "all small letters"), str.lower))
NAMED = NATO | W | SIGNS | ONCE | ALWAYS
TIMES = dict(double=2, triple=3, treble=3)
SKIP = {"and", "then", "um", "uh", "uhm", "er", "erm", "letter", "letters", "number", "digit", "please", "next"}
THE = {"the letter", "the letters", "the number", "the digit", "followed by", "and then"}
LIKE = [(tuple(x.split()), sure) for x, sure in (("as in the word", True), ("as in", True), ("as an", True), ("as and", True), ("like in", True), ("is for", False), ("as", False), ("for", False), ("like", False), ("from", False))]      # sure: the word says which letter it is, whatever the letter was heard as
TOUCH = set(".@-_/:")           # a whole word can stand beside these: "dot com"
LONGEST = 200


# ---- from what was heard to letters ----------------------------------------------
def pieces(text):
    """What was heard, one by one: [(small, as heard, is it a sign that stands there)]. "T-E-R-P" and "T. E. R. P." are four letters, "gmail.com" is two words and a dot."""
    out = []
    wordy = lambda x: len(x) > 1 and x.isalpha() and not x.isupper()
    for raw in text.replace("\u2019", "'").replace("\u2018", "'").split():
        t = raw.strip(',;:!?"\u201c\u201d\u2026()[]')
        t = "." + t.strip(".") if re.fullmatch(r"\.\w{2,}\.?", t) else t.strip(".")
        for bit in re.split(r"([@_&#+=/\\*%$~|^<>\u20ac\u00a3])", re.sub(r"(?<=\d),(?=\d{3})", "", t)):
            if re.fullmatch(r"[^\w\s.,'-]|_", bit) and bit not in "\u2013\u2014":
                out.append((bit, bit, True))
                continue
            parts = re.split(r"([.,\u2013\u2014-])", bit)
            for i, x in enumerate(parts):
                if i % 2 == 0:
                    x = x.strip("'")
                    x and out.append((x.casefold(), x, False))
                    continue
                a, b = parts[i - 1], parts[i + 1]
                if f"{a} {b}".casefold() in NAMED:
                    continue
                if x == "." and b and (a.isdigit() and b.isdigit() or wordy(a) or wordy(b)) or x == "-" and a and b and (wordy(a) and wordy(b) and not {a.casefold(), b.casefold()} & {*NAMED, *SOUNDS, *words.DIGITS} or a.isdigit() and b.isdigit() and len(a + b) > 2):
                    out.append((x, x, True))
    return out


def number(items, i):
    """A number in words: (its digits, how many words)."""
    n = words.DIGITS.get(items[i][0])
    if n and len(n) == 2 and n[1] == "0" and n != "10" and i + 1 < len(items) and len(m := words.DIGITS.get(items[i + 1][0], "")) == 1 and m != "0":
        return n[0] + m, 2
    return n, 1


def units(items, loose):
    """[[what it is, what is written, how]]. what: letter, nato, weak (it sounds like a letter), digit, sign or word. how: its own large or small. None when a word is left over that has no place."""
    out, i, once, times, way, shout = [], 0, None, 1, None, not any(x[1].islower() for x in items) and sum(len(x[1]) > 1 and x[0] in NAMED for x in items) > 1
    word = lambda k: items[k][0] if k < len(items) and not items[k][2] else ""

    def add(kind, text, sure=False):
        nonlocal once, times
        out.append([kind if not (sure or once or times > 1 and kind != "sign") or kind in ("sign", "word", "digit") else "letter", text * times, once or way])
        once, times = None, 1

    def like(k, letter=""):
        """"... as in apple": (a, the place behind it)."""
        for says, sure in LIKE:
            if tuple(word(j) for j in range(k, k + len(says))) == says:
                at = k + len(says)
                two = f"{word(at)} {word(at + 1)}"
                w, size = (two, 2) if two in NATO else (word(at), 1)
                if (len(w) > 1 and w[0].isalpha() or w and w == letter) and (sure or w[0] == letter and (w in NATO or w not in NAMED | SOUNDS and w not in words.DIGITS)):
                    return w[0], at + size
        return None

    while i < len(items):
        w, was, sign = items[i]
        if sign:
            add("sign", w)
            i += 1
            continue
        plural = re.fullmatch(r"([a-z])'?s", w)
        if w in TIMES and f"{w} {word(i + 1)}" not in NAMED and i + 1 < len(items):
            if times > 1:                       # "double triple a" has no clear count
                return None, was
            times, i = TIMES[w], i + 1
            continue
        if w in ("two", "2", "three", "3") and re.fullmatch(r"[a-z]'?s", word(i + 1)) and items[i + 1][0] not in SOUNDS:
            times = 2 if w in ("two", "2") else 3
            add("letter", word(i + 1)[0])
            i += 2
            continue
        if plural and times > 1:
            add("letter", w[0])
            i += 1
            continue
        heard = w if len(w) == 1 and w.isalpha() else SOUNDS.get(w, "")
        if (heard or w in NATO or w == "and" or loose and w not in NAMED) and (got := like(i + 1, heard)):
            add("letter", got[0], True)
            i = got[1]
            continue
        size = next((n for n in (4, 3, 2, 1) if i + n <= len(items) and all(word(k) for k in range(i, i + n)) and " ".join(word(k) for k in range(i, i + n)) in NAMED), 0)
        name = " ".join(word(k) for k in range(i, i + size))
        if len(was) > 1 and was.isupper() and was.isalpha() and not shout and (size < 2 and (len(was) < 4 or not size)):      # "TERP": he said the letters, and the listener put them together
            for x in w[:-1]:
                add("letter", x, True)
            add("letter", w[-1], True)
            i += 1
        elif size:
            i += size
            if name in ALWAYS:
                if out and not any(word(k) for k in range(i, len(items))):         # "... in capitals" at the end is about all of it
                    for u in out:
                        u[2] = ALWAYS[name]
                way = ALWAYS[name]
            elif name in ONCE:
                once = ONCE[name]
            elif name in SIGNS:
                add("sign", SIGNS[name])
            else:
                add("nato" if name in NATO else "letter", NAMED[name])
        elif " ".join((w, word(i + 1))) in THE:
            i += 2
        elif len(w) == 1 and w.isalpha():
            add("weak" if w in "ai" else "letter", w)
            i += 1
        elif w.isdecimal():
            add("digit", w)
            i += 1
        elif number(items, i)[0]:
            n, more = number(items, i)
            add("digit", n)
            i += more
        elif w.isalnum() and re.search(r"\d", w) and not re.fullmatch(r"\d+(?:st|nd|rd|th|s|am|pm)", w):          # "MP3"
            for x in w:
                add("digit" if x.isdigit() else "letter", x)
            i += 1
        elif w in SOUNDS and (loose or w not in PLAIN):
            add("sound", SOUNDS[w])
            i += 1
        elif w in SKIP:
            i += 1
        elif w == "at" and out and not any(u[1] == "@" for u in out) and any(x[0] in ("dot", ".") for x in items[i + 1:]) and not any(x[0] == "@" or x[0] == "at" for x in items[i + 1:]):
            add("sign", "@")
            i += 1
        elif w.isalpha() and w not in words.SMALL and times == 1:
            add("word", w)
            i += 1
        else:
            return None, was
    if once or times > 1:                       # "capital" and nothing behind it
        return None, items[-1][1]
    for k, u in enumerate(out):
        if u[0] == "word" and not any(0 <= j < len(out) and out[j][0] == "sign" and out[j][1] in TOUCH for j in (k - 1, k + 1)):
            return None, u[1]
    return out, ""


def joined(found):
    """Written out. A whole word gets one large letter from "capital", and all of them from "all caps"."""
    return "".join(text[:1].upper() + text[1:] if kind == "word" and how is str.upper and len(text) > 1 and not all(h is str.upper for _, _, h in found) else how(text) if how else text for kind, text, how in found)


def letters(text, loose=True):
    """What he spelled, or None. loose: he is spelling for certain, so "see" is c and "why" is y. Otherwise it needs something that only spelling has."""
    items = pieces(text)
    for k in (1, 2):                            # "Smith, S M I T H"
        rest = units(items[k:], True)[0] if len(items) > k else None
        said = "".join(x[0] for x in items[:k])
        if rest and len(said) > 1 and len(rest) > 1 and all(u[0] in ("letter", "weak", "sound") for u in rest) and joined(rest).casefold() == said:
            return joined(rest)
    found = units(items, loose)[0]
    if not found or sum(len(u[1]) for u in found) > LONGEST:
        return None
    kinds, text = [u[0] for u in found], joined(found)
    if loose or "letter" in kinds or kinds.count("nato") > 1 or kinds.count("weak") > 1 and set(kinds) == {"weak"} or re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", text):
        return text
    return None


FRONT = r"\W*(?:(?:please|can you|could you|would you|will you|hey|ok|okay|now|just|then|and|so|also|terp|terppilot|um|uh|no|i said)\b\W*)*"
SPELL = re.compile(rf"{FRONT}(?:spell|spell out|(?:type|write|enter) the letters?)\b(?!-)(?:\W+(?:the (?:word|name|letters?)|as|out))?[\s,.:;\u2026\u2014-]+(?=\S)", re.I)
ALONE = re.compile(rf"{FRONT}spell(?: the letters)?\W*", re.I)
BEGINS = re.compile(r"\bspell\b(?!\W*(?:check|it|that|this|the|my|your|his|her|their|our)\b)", re.I)


def spelled(text):
    """"Spell T E R P": what is to be written, or None. "Spell it out for me" and "spell necessary" are none."""
    m = SPELL.match(text)
    if not m or not re.search(r"\w|[@#&$%+=*/]", text[m.end():]):
        return None
    if re.search("SPELL|LETTER", m[0]):         # a listener that writes everything large
        text = text.casefold()
    return letters(text[m.end():], False)


# ---- from letters to what is said ------------------------------------------------
SAID = {sign: re.sub(r"^(?:at the rate|bang)$", "", name) for name, sign in reversed(SIGNS.items())} | {"\n": "new line", "\t": "tab", '"': "quotation mark", "$": "dollar sign", "%": "percent sign", "=": "equals sign", "-": "dash", "+": "plus"}
MOST = 60                       # letters in one go. Nobody remembers more


def name(x):
    if x in SAID or x.isdigit():
        return SAID.get(x, x)
    if x.isalpha() and x.isascii():
        return x.upper()
    full = unicodedata.name(x, "an unknown sign").casefold()
    m = re.fullmatch(r"latin (?:small|capital) letter (.+)", full)
    return (m[1][0].upper() + m[1][1:] if re.match(r"\w(?: |$)", m[1]) else m[1]) if m else full


def aloud(text):
    """"John.7" is "capital J, O, H, N, dot, 7"."""
    text = " ".join(text.split(" ")).strip()
    part, large = text[:MOST], [x for x in text if x.isalpha() and x.upper() != x.lower()]
    caps = len(large) > 1 and all(x.isupper() for x in large)
    out = ", ".join(("capital " if x.isupper() and not caps else "") + name(x) for x in part)
    return ("All capitals: " if caps else "") + out + (f", and {len(text) - MOST} more" if len(text) > MOST else "")


# ---- inside dictation --------------------------------------------------------------
KEEP = 0xF0000                  # behind it every letter once more, as a sign that is no letter to any rule


def marked(text):
    return "".join(chr(KEEP + ord(x)) if ord(x) < 0xFFF0 else x for x in text)


def real(text):
    """With the spelled letters as letters again."""
    return re.sub("[\U000F0000-\U000FFFEF]", lambda m: chr(ord(m[0]) - KEEP), text or "")


def again(neat, text):
    """A tidied text, with what was spelled marked as before. None if some of it is missing there."""
    at = 0
    for run in re.findall("[\U000F0000-\U000FFFEF]+", text):
        m = re.compile(rf"(?<!\w){re.escape(real(run))}(?!\w)" if real(run).isalnum() else re.escape(real(run))).search(neat, at)
        if not m:
            return None
        neat, at = neat[:m.start()] + run + neat[m.end():], m.start() + len(run)
    return neat


MODE = re.compile(words.START + r"(?:" + words.SPELLING + r")$")
OFF = re.compile(r"(?:(?:please|okay|ok|now) )*(?:(?:stop|end|finish|leave|exit|quit|turn off) (?:the )?spell(?:ing)?(?: mode)?|spell(?:ing)? (?:mode )?off|normal mode|back to (?:normal|dictation|dictating))(?: please)?")
BACK = re.compile(r"(?:backspace|(?:delete|erase|remove|scratch) (?:the )?last (?:letter|character|digit|sign))(?: (twice|two times|three times))?")
SOFT = 6                        # seconds in which single letters still belong to what he just spelled
HANGS = re.compile(r"\b(?:is|are|at|to|called|named|from|for|with|the|of|and|or|my|code|number|address|e-?mail|name|username|word|letters?)\.$", re.I)
HINT = 'Letters only. Say "done" to end'


class Speller:
    """Spelling while he dictates: one phrase, "spell j o h n", or everything until "done"."""

    def __init__(self, d):
        self.d, self.on, self.whole, self.waits, self.last, self.done = d, False, False, False, -99.0, []         # whole: he began with it, so "done" ends all. waits: he said "spell" and took a breath. done: what was put in, one after the other

    def soft(self):
        return time.monotonic() - self.last < SOFT

    def hides(self, heard):
        """Is this no sentence to show while he is still speaking?"""
        return self.on or bool(BEGINS.search(heard or ""))

    def wants(self, heard):
        """Is what he just said worth a look on its own, even when it was long?"""
        return self.waits or self.soft() or self.hides(heard)

    def take(self, text):
        """Was that spelling, or an order about it? Then it is done."""
        d, said = self.d, " ".join(words.clean(text))
        merged = bool(re.fullmatch(r"[A-Z]{2,}[.!?]?", text.strip()))              # "DONE" are four letters, "Done." is the end
        if (self.on or self.soft()) and not merged and self.done and (words.SCRATCH.match(said) or (m := BACK.fullmatch(said))):
            return self.back(0 if words.SCRATCH.match(said) else {"twice": 2, "two times": 2, "three times": 3}.get(m[1], 1))
        if self.on:
            end = not merged and (OFF.fullmatch(said) or words.DONE.match(said))
            if end or not merged and re.fullmatch(r"(?:please )?stop(?: (?:it|now|that))?(?: please)?", said):
                self.on = False
                if self.whole and not d.key:
                    d.finish()
                elif not end:                       # "stop" ends all of it, as always
                    return False
                else:
                    d.tell("Dictating")
                return True
            got = letters(text) or spelled(text)
            if got:
                return self.put(got)
            if said and said not in ("um", "uh", "spell"):
                odd = units(pieces(text), True)[1]
                d.tell(f"\u201c{odd[:24]}\u201d is no letter" if odd else "I heard no letter", HINT)
            return True
        if MODE.match(said):
            d.settle()
            self.on, self.whole, self.waits = True, not d.old, False
            d.tell("Spelling", HINT)
            return True
        if self.waits:
            if got := letters(text, False) or letters(text):
                self.waits = False
                return self.put(got)
            self.word()
            return False
        if ALONE.fullmatch(text):
            d.settle()
            self.waits = True
            return True
        got = spelled(text)
        if got is None and self.soft() and d.old.endswith(tuple(self.done[-1:])) and self.done:          # "spell t e", a breath, "r p"
            found = units(pieces(text), False)[0]
            got = joined(found) if found and not {u[0] for u in found} & {"sound"} else None
        return got is not None and self.put(got)

    def word(self):
        """No letters came after "spell", so it was a word like any other."""
        if self.waits:
            self.waits, d = False, self.d
            d.old += (" " if d.old and not d.old.endswith("\n") else "") + "Spell"

    def put(self, got):
        """Behind what is there: after a sentence with a space, after spelled letters without one."""
        d = self.d
        d.settle()
        old, new = d.old, marked(got)
        if old and real(old[-1]) == old[-1]:        # words stand before it
            old = old[:-1] if HANGS.search(old) else old                     # "My name is." had its full stop only from the breath
            new = ("" if old[-1:].isspace() or got[0] in " .,;:!?@-_/)]}'%" else " ") + new
        d.text = d.old = old + new
        self.done, self.last = [*self.done[-50:], new], time.monotonic()
        self.shows()
        return True

    def back(self, n):
        """Takes back the last n letters, or all of what he spelled last."""
        d = self.d
        d.settle()
        if self.done and d.old.endswith(self.done[-1]):
            n = n or len(self.done[-1])
            while n and self.done and d.old.endswith(last := self.done[-1]):
                cut = min(n, len(last))
                d.old, n = d.old[:-cut].rstrip(" ") if cut == len(last) else d.old[:-cut], n - cut
                self.done[-1:] = [last[:-cut]] if cut < len(last) else []
            d.text = d.old
            d.show(d.text, True, True)
            self.last = time.monotonic()
            return True
        return bool(self.on)

    def shows(self):
        d = self.d
        d.show(d.text, True)
        if self.on and not d.wrong and not d.key:
            d.tell("Spelling: " + real("".join(self.done))[-20:].strip(), HINT)


# ---- in a call -----------------------------------------------------------------------
WORD = r"(?:(?:the )?(?:last|previous) word(?: (?:i|you) (?:typed|wrote|said))?|(?:the|this|that) word(?: (?:here|at the cursor))?)"
SAY = re.compile(rf"(?:spell|read)(?: me)? (?:(?P<word>{WORD})|that|this|it|(?:the |my )?(?:selection|(?:marked|selected|highlighted) (?:text|word|part|bit))|(?:what is|what's) (?:marked|selected|highlighted))(?P<by> (?:out loud |aloud )?(?:letter by letter|one letter at a time|by letters?)| (?:out loud|aloud))?")


class Spelling:
    DO, PROMPT = {"spell"}, ""      # said in a few fixed ways, and none of them needs a model
    WHOLE = True                    # large and small letters say what is what

    def __init__(self, host):
        self.host = host

    def quick(self, text, window=None):
        import reflex
        if (got := spelled(text)) is not None:
            return dict(do="spell", act="type", text=got, more=True)                 # there may be more letters to come
        m = SAY.fullmatch(reflex.plain(text))
        if m and (m[0].startswith("spell") or "letter" in (m["by"] or "")):
            return dict(do="spell", act="say", **(dict(what="word") if m["word"] else dict(more=True)))         # "spell that" may go on: "word", or "out for me"
        return None

    def serve(self, step, window):
        return self.say(step, window) if step.get("act") == "say" else self.type(str(step.get("text") or ""), window)

    def told(self, step):
        return f"Typed {str(step.get('text') or '')[:60]}" if step.get("act") != "say" else "Done"

    def box(self, window):
        import dictate
        call = SimpleNamespace(desktop=SimpleNamespace(current=lambda: window, front=None), hands=self.host.hands, terppilot=self.host.terppilot)
        return dictate.Box(call), call

    # ---- typing --------------------------------------------------------------
    def his(self, text):
        """Did he spell this himself? Then it needs no question."""
        import reflex
        return any(spelled(p) == text for said in (getattr(self.host, "order", ""), getattr(self.host, "said", "")) for p in [str(said or ""), *reflex.parts(str(said or ""))])

    def type(self, text, window):
        import dictate
        import styles
        import undo
        from pc import Trouble
        if not text or re.search(r"[\x00-\x1f\x7f]", text) or len(text) > LONGEST:         # those would be keys, not letters
            raise Trouble("there is nothing there that I can spell")
        if not self.his(text) and not self.host.approve(f"Type \u201c{text}\u201d here"):
            raise Trouble("it was not typed")
        try:
            box, call = self.box(window)
            if (what := styles.outward(self.host.terppilot, text, window, box.row)) and not self.host.approve(what):
                raise Trouble("it was not typed")
            box.show(text)                      # and not fit(): there is nothing to make nicer about it
        except dictate.NoBox as e:
            raise Trouble(str(e)[:1].lower() + str(e)[1:])

        def undone():
            if not box.here(call) or not box.show(""):
                raise undo.Left("The cursor is not behind those letters any more, so I left them.")
        undo.note(self.host, "text", "the letters you spelled", undone)
        if not (box.reads and box.owns(len(text))):
            return f"I typed {text}, but I cannot read that box to make sure it is there."

    # ---- saying --------------------------------------------------------------
    def say(self, step, window):
        """What is marked, or the word at the cursor. When there is neither, he means something else, and the planner sees to it."""
        import dictate
        import gaming
        import privacy
        from pc import Trouble
        from pilot import Unsure
        if window is None:
            raise Unsure("no window is open in front")
        if privacy.names.shut(window.at["window_id"], getattr(window, "url", "") or ""):
            raise Trouble("you want that one left alone")
        if shut := gaming.closed(window.at["window_id"]):
            raise Trouble(shut)
        box, text = None, ""
        try:
            box = self.box(window)[0]
        except dictate.NoBox as e:              # nowhere to type is no reason not to read. A password is
            if "password" in str(e):
                raise Trouble("that is a password box, so I do not read it")
        if step.get("what") != "word":
            system = self.host.addons.get("system")
            text = (system.selected(window) if system else "").strip()
        text = text or (self.word(box) if box else "")
        if not text:
            raise Unsure("nothing is marked, and there is no word at the cursor")
        if privacy.secret(text):
            raise Trouble("that looks like a password or a key, so I do not say it out loud")
        return aloud(text) + "."

    def word(self, box):
        """The word at the cursor, all of it, or the last one before it."""
        front, behind = box.before(80) or "", self.after(box)
        front = front if front[-1:].strip() else front.rstrip()
        m = re.search(r"\S+$", front)
        whole = (m[0] if m else "") + (re.match(r"\S*", behind)[0] if m and box.before(1).strip() else "")
        return whole.strip(",;:!?()[]\"\u201c\u201d").rstrip(".") or whole

    @staticmethod
    def after(box):
        """What stands right behind the cursor, or nothing."""
        import page
        try:
            its = box.el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
            r = its.GetSelection().GetElement(0).Clone()
            r.MoveEndpointByRange(0, r, 1)          # from its end on
            r.MoveEndpointByUnit(1, 0, 60)
            if r.CompareEndpoints(1, its.DocumentRange, 1) > 0:
                r.MoveEndpointByRange(1, its.DocumentRange, 1)
            text = r.GetText(-1)
            return text if isinstance(text, str) else ""
        except Exception:
            return ""

    def close(self):
        pass
