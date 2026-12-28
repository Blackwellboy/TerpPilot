"""Changing text by voice: "select the last sentence", "replace Tuesday with Thursday", "all caps that", "put the cursor after hello". No model is asked for any of it.

It works on the box that has the cursor, in a call and in the middle of dictation. There only a phrase said by itself counts, and only when the words it names really stand in the text.

  readings()    what his words can mean, as steps. "Replace a with b with c" has two
  plan()        what such a step means in this text, with this cursor and this marking. Both know nothing of Windows
  Place         the box as Windows tells it: reads it, marks in it, writes over what is marked, looks whether it is there, and can put it back
  spoken()      a phrase said while he dictates
"""
import re
import time
from types import SimpleNamespace as Plan

import dictate
import native
import pilot
import spelling
import tongue
import undo
import words
from pc import Trouble

FAR, NEAR = 20_000, 4_000       # letters: a text up to FAR is read whole, of a longer one NEAR on each side of the cursor
AFTER = 30                      # seconds in which "the second one" is about what he has just selected


class Miss(Trouble):
    """That is not there. The message says what."""


# ---- his words -----------------------------------------------------------------
LEAD = re.compile(r"^(?:(?:please|okay|ok|now|and|then|just|no|actually|wait|hey|terp ?pilot|terp|can you|could you|would you)\b[,.]? +)+", re.I)
TAIL = re.compile(r"(?:[, ]+(?:please|for me|right now|thanks|thank you))+$", re.I)
COUNT = {w: int(n) for w, n in words.DIGITS.items() if 0 < int(n) < 21} | dict(a=1, couple=2, few=3)
ORDER = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)} | {f"{n}{'st' if n == 1 else 'nd' if n == 2 else 'rd' if n == 3 else 'th'}": n for n in range(1, 11)}
SIGNS = {"comma": ",", "full stop": ".", "period": ".", "dot": ".", "question mark": "?", "exclamation mark": "!", "exclamation point": "!", "semicolon": ";", "colon": ":", "dash": "-", "hyphen": "-", "apostrophe": "'"}
BREAKS = {"new line": "\n", "line break": "\n", "newline": "\n", "new paragraph": "\n\n", "paragraph break": "\n\n", "blank line": "\n\n"}
CLOSE = set(",.;:!?")
N, ORD = r"\d{1,2}|(?:a )?couple(?: of)?|(?:a )?few|" + "|".join(w for w in COUNT if len(w) > 2 and w not in ("couple", "few")), "|".join(ORDER)
ONE = r"(word|sentence|paragraph|line|character|letter)"
SIGN = "|".join(SIGNS)
LAST = re.compile(rf"(?:the |my )?(last|previous|next|first)(?: ({N}))? {ONE}s?", re.I)
THIS = re.compile(rf"(?:(?:the|this|that)(?: (?:current|whole|entire))? |(?:current|whole) )?{ONE}", re.I)
NTH = re.compile(rf"(?:the )?({ORD}) {ONE}", re.I)
SAID = re.compile(rf"(?:the )?(?:({ORD}|last|next|previous) )?(?:words?|phrase|name|number) (.+)", re.I)
MARK = re.compile(rf"(?:the |a )?(?:({ORD}|last|next|previous) )?({SIGN})", re.I)
SOME = re.compile(rf"(?:the )?({ORD}|last|next|previous) (.+)", re.I)
THAT = re.compile(r"that|this|it|(?:the |this |that )?(?:selection|(?:selected|marked|highlighted) (?:text|words?|part))|(?:that|this) (?:text|part|bit)", re.I)
ALL = re.compile(r"everything|all(?: of (?:it|the text)| the text)?|the (?:whole|entire) (?:text|thing|message|document)", re.I)
EDGE = re.compile(r"(?:the )?(?:very )?(start|beginning|front|top|end|bottom)(?: of (?:the |this |that |my )?(?:(line|sentence|paragraph|word)|text|box|field|document|message|e-?mail|note))?", re.I)
QUOTED = re.compile(r"[\"\u201c](.+)[\"\u201d]")
CASES = {"cap": "cap", "capitalize": "cap", "capitalise": "cap", "all caps": "upper", "uppercase": "upper", "upper case": "upper", "lowercase": "lower", "lower case": "lower"}
LOOKS = {"bold": "b", "italicize": "i", "italicise": "i", "italic": "i", "italics": "i", "underline": "u", "underlined": "u"}
UNSELECT = re.compile(r"(?:un|de) ?-?select(?: (?:that|it|this|everything|all|the text))?|select nothing|clear (?:the |my )?selection", re.I)
SELECT, DELETE = re.compile(r"(?:select|mark|highlight) (.+)", re.I), re.compile(r"(?:delete|remove|erase|take out) (.+)", re.I)
REPLACE, CHANGE = re.compile(r"replace (.+)", re.I), re.compile(r"change (.+)", re.I)
CASE = re.compile(rf"({'|'.join(CASES)}) (.+)", re.I)
MAKE = re.compile(r"(?:make|put) (.+?) (?:in(?:to)? )?(all caps|upper ?case|capital letters|capitals|lower ?case|small letters|bold|italics?|underlined)", re.I)
LOOK = re.compile(r"(bold|italici[sz]e|underline) (.+)", re.I)
GO = re.compile(r"(?:(?:go|jump|move|skip)(?: (?:the|my) cursor)? to|(?:put|place|set) (?:the |my )?cursor (?:at|to)) (.+)", re.I)
BESIDE = re.compile(r"(?:(?:put|place|set|move) (?:the |my )?cursor|(?:go|jump|move) to)(?: (?:right|just|directly))? (before|after|behind|in front of) (.+)", re.I)
STEP = re.compile(rf"(?:(?:move|go|jump|skip)(?: (?:the |my )?cursor)?(?: to the)?) (left|right|back|backwards?|forwards?|ahead)(?: by)? ({N}|a|an) {ONE}s?", re.I)
NUDGE = re.compile(r"move (?:the |my )?cursor (left|right|back|forward)", re.I)
INSERT = re.compile(r"(insert|add|put|type|write) (.+)", re.I)
NEW = re.compile(r"(?:(?:insert|add|start) )?(?:a )?(new line|new paragraph|line break)", re.I)
ONES = re.compile(rf"(?:(?:no|select|take|i mean|i meant) )*the ({ORD}|next|last|previous|other) one", re.I)
UNIT = dict(letter="character")
BACKWARD = {"left", "back", "backward", "backwards"}
ASKS = re.compile(r"^(?:(?:please|okay|ok|now|and|then|just|no|actually|wait|hey)\b[,.]? +)*(?:can|could|would) you\b", re.I)
TALK = re.compile(r"(?:(?:the|this|that)(?: (?:current|whole|entire))? )?(?:letter|character)|(?:the )?(?:(?:last|next|previous) )?(?:words?|phrase|name|number) (?:of|from|in|on|at|for|that|which|to|and|with) .+", re.I)          # "take out the letter", "highlight the name of the company"


def number(text):
    text = re.sub(r"^a (?=couple|few)|(?<=couple) of$", "", (text or "1").casefold())
    return int(text) if text.isdigit() else COUNT.get(text, 1)


def which(text):
    text = (text or "").casefold()
    return ORDER.get(text, text) or None


TELLS = re.compile(r"(?:that|which|who|where|because|about|of|in) \w", re.I)          # "the word that fits best", "the last word of the title": these tell which one it is, and stand nowhere themselves


def targets(t):
    """What he can mean by "the last three words", "the word invoice", "from hello to goodbye": [(target, how plain it is)]. 2: it can only be about text. 1: named by nothing but the words themselves."""
    t = t.strip(" ,")
    unit = lambda m: UNIT.get(m.casefold(), m.casefold())
    if THAT.fullmatch(t):
        return [(["that"], 2 if re.search("select|mark|highlight", t, re.I) else 1)]
    if ALL.fullmatch(t):
        return [(["all"], 1)]
    if m := LAST.fullmatch(t):
        return [(["unit", unit(m[3]), dict(previous="last").get(m[1].casefold(), m[1].casefold()), number(m[2])], 2)]
    if m := NTH.fullmatch(t):
        return [(["unit", unit(m[2]), ORDER[m[1].casefold()], 1], 2)]
    if m := THIS.fullmatch(t):
        return [(["unit", unit(m[1]), "this", 1], 2)]
    if m := MARK.fullmatch(t):
        return [(["words", SIGNS[m[2].casefold()], which(m[1])], 2)]
    if re.match("from ", t, re.I):
        return [(["span", t[5:m.start()].strip(" ,"), t[m.end():].strip(" ,")], 2) for m in re.finditer(r",? (?:up )?(?:to|through|until|till) ", t) if m.start() > 5 and t[m.end():].strip()]
    if m := QUOTED.fullmatch(t):
        return [(["words", m[1], None], 2)]
    out = [(["words", m[2].strip("\"\u201c\u201d"), which(m[1])], 2)] if (m := SAID.fullmatch(t)) and not TELLS.match(m[2]) else []
    if len(t.split()) < 9 and not re.match(r"(?:my|your|this|that|these|those) ", t, re.I):
        out += [(["words", t, None], 1)]
        out += [(["words", m[2], which(m[1])], 1)] if (m := SOME.fullmatch(t)) else [(["words", t[4:], None], 1)] if t[:4].casefold() == "the " else []
    return out


def heard(text):
    """What is to stand there: a sign by its name, "nothing", or his words without the full stop that the listener puts behind every phrase."""
    text = text.strip(" ,\"\u201c\u201d")
    name = re.sub(r"^(?:an?|the) ", "", text.casefold())
    return SIGNS.get(name) or BREAKS.get(name) or ("" if name == "nothing" else text)


def cuts(text, *joints):
    """Every way to take "a with b with c" apart at one of these words."""
    return [(text[:m.start()].strip(" ,"), text[m.end():].strip(" ,"), m[1].casefold()) for m in re.finditer(rf",? ({'|'.join(joints)}) ", text, re.I) if m.start() and text[m.end():].strip(" ,")]


def aims(t, dictating):
    """targets(), and while he dictates only those that an ordinary sentence would hardly name: "replace the battery with a new one" stands in many a manual."""
    if dictating and TALK.fullmatch(t.strip(" ,")):
        return []
    return [x for x in targets(t) if not dictating or x[1] > 1 or x[0][0] != "words" or not re.match(r"(?:the|an?|all|any|every|each|some|on) ", t.strip(" ,"), re.I)]


def readings(said, dictating=False):
    """All that his words can mean, the likeliest first. sure: it can only be about text, so it is answered here also when there is none. While he dictates less counts: "delete invoice" may be a line of his list."""
    if len(str(said or "")) > 600:              # a long dictation, or a listener that repeats itself
        return []
    t = TAIL.sub("", LEAD.sub("", " ".join(str(said or "").replace("\u2019", "'").split())).rstrip(" .!?,"))
    out = []

    def add(act, sure, open_=False, **more):
        out.append(dict(do="retouch", act=act, **more) | (dict(sure=True) if sure else {}) | (dict(open=True) if open_ else {}))
    if not 0 < len(t.split()) < 40 or re.search(r"[.!?;] ", t) or dictating and ASKS.match(str(said)):          # "Could you delete the last line?" is a question to whom he writes to
        return []
    if m := UNSELECT.fullmatch(t):
        add("unselect", not re.search(r" (?:all|everything|it|that|this)$", t))
    elif m := NEW.fullmatch(t):
        dictating or add("line", False, to=heard(m[1]))        # there it is written by dictate.py
    elif m := STEP.fullmatch(t):
        add("step", True, by=number(m[2]) * (-1 if m[1].casefold() in BACKWARD else 1), unit=UNIT.get(m[3].casefold(), m[3].casefold()))
    elif m := NUDGE.fullmatch(t):
        add("step", True, by=-1 if m[1].casefold() in BACKWARD else 1, unit="character")
    elif m := BESIDE.fullmatch(t):
        for what, plain in aims(m[2], dictating):
            (not dictating or "cursor" in t.casefold()) and add("beside", plain > 1 and "cursor" in t.casefold(), True, what=what, side="after" if m[1].casefold() in ("after", "behind") else "before")
    elif m := GO.fullmatch(t):
        if e := EDGE.fullmatch(m[1]):
            if e[2] or " of " in e[0] or e[1].casefold() not in ("top", "bottom", "front") or "cursor" in t.casefold():
                add("edge", bool(e[2]) or "cursor" in t.casefold(), not e[2], what="end" if e[1].casefold() in ("end", "bottom") else "start", unit=(e[2] or "").casefold())
    elif m := MAKE.fullmatch(t):
        how, last = m[2].casefold(), m[2].casefold().split()[0]
        for what, plain in aims(m[1], dictating):
            if last in LOOKS:
                add("look", plain > 1, plain < 2, what=what, key=LOOKS[last])
            else:
                add("case", plain > 1, plain < 2, what=what, how="lower" if last in ("lower", "lowercase", "small") else "upper")
    elif m := CASE.fullmatch(t):
        for what, plain in aims(m[2], dictating):
            how = CASES[m[1].casefold()]
            if plain > 1 or how == "cap" or what[0] != "words" or not dictating:       # "all caps urgent" is a word he dictates
                add("case", plain > 1, what[0] == "words", what=what, how=how)
    elif m := LOOK.fullmatch(t):
        for what, plain in aims(m[2], dictating):
            if plain > 1 or not dictating or what[0] == "that":
                add("look", plain > 1, what[0] == "words", what=what, key=LOOKS[m[1].casefold()])
    elif m := REPLACE.fullmatch(t):
        for a, b, _ in reversed(cuts(m[1], "with", "by")):          # the longest that stands there: "tea with milk"
            for what, plain in aims(a, dictating):
                add("replace", plain > 1, True, what=what, to=heard(b))
    elif m := CHANGE.fullmatch(t):
        for a, b, _ in reversed(cuts(m[1], "to", "into")):
            for what, plain in aims(a, dictating):
                if plain > 1 or not dictating and what[0] == "words" and not re.match(r"(?:the|my) ", a, re.I):
                    add("replace", plain > 1, True, what=what, to=heard(b))
    elif m := SELECT.fullmatch(t):
        for what, plain in aims(m[1], dictating):
            if dictating and re.match("(?:mark|highlight) (?:the|this|that) ", t, re.I) and what[2:3] == ["this"]:         # "Mark the word."
                continue
            if plain > 1 or what[0] == "all" and re.match("select ", t, re.I) and not dictating:
                what[0] == "that" or add("select", plain > 1, what[0] in ("words", "span", "unit"), what=what)          # "the last word" may go on: "of the title"
    elif m := DELETE.fullmatch(t):
        for what, plain in aims(m[1], dictating):
            if plain > 1 or what[0] == "that":
                add("delete", plain > 1, what[0] in ("words", "span", "unit"), what=what)
    elif m := INSERT.fullmatch(t):
        for a, b, side in reversed(cuts(m[2], "before", "after", "behind", "in front of")):
            a = re.sub(r"^the words? ", "", a, flags=re.I)
            sign = heard(a) in SIGNS.values() or heard(a) in BREAKS.values()
            for what, plain in aims(b, dictating):
                if (plain > 1 or sign or m[1].casefold() == "insert") and heard(a) and what[0] not in ("all", "that") and "cursor" not in b.casefold():
                    add("insert", plain > 1 and m[1].casefold() == "insert", True, what=what, to=heard(a), side="after" if side in ("after", "behind") else "before")
    return out


# ---- what is meant in this text ---------------------------------------------------
class State:
    """A text, and the marked part of it; the cursor stands at its end. line: where the line with the cursor begins and ends on the screen. hard: each line is a paragraph, as in Word."""

    def __init__(self, text, a=None, b=None, line=None, hard=False, many=True, cut=(False, False)):
        self.text, self.a, self.line, self.hard, self.many, self.cut = text, len(text) if a is None else a, line, hard, many, cut
        self.b = self.a if b is None else b


WORD = re.compile(r"[$\u20ac\u00a3#@]?[^\W_]+(?:(?:['\u2019./:@&_-]|(?<=\d),(?=\d))[^\W_]+)*%?")
TOKEN = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")
STOPS = re.compile(r"[.!?\u2026]+[\"'\u201d\u2019)\]]*(?=\s)")
SHORT = re.compile(r"(?:^|[\s(])(?:mr|mrs|ms|dr|prof|st|vs|no|e\.g|i\.e|etc|approx|[a-z])\.$", re.I)
OWNS = set("it he she that what there here who where how let one".split())          # "it's" is no "it" of somebody


def spans(text, unit, hard=False):
    """Where the words, sentences, lines or paragraphs of a text are, without the blanks around them."""
    if unit == "character":
        return [(i, i + 1) for i in range(len(text))]
    if unit == "word":
        return [m.span() for m in WORD.finditer(text)]
    if unit == "paragraph" and not hard and re.search(r"\n[ \t]*\n", text):
        return [m.span() for m in re.finditer(r"\S(?:.*?\S)??(?=\s*(?:\n[ \t]*\n|\Z))", text, re.S)]
    lines = [m.span() for m in re.finditer(r"[^\s](?:[^\n]*[^\s])?", text)]
    if unit != "sentence":
        return lines
    out = []
    for a, b in lines:
        for m in STOPS.finditer(text, a, b):
            next_ = text[m.end():b].lstrip()[:1]
            if m.end() < b and not next_.islower() and not SHORT.search(text[a:m.end()]):
                out.append((a, m.end()))
                a = b - len(text[m.end():b].lstrip())
        out.append((a, b))
    return out


def places(said, text):
    """Where these words stand: whole words, in any case, with numbers as words or digits, and "email" for "e-mail"."""
    if not TOKEN.search(said):
        return [m.span() for m in re.finditer(re.escape(said), text)] if said else []
    flat = lambda w: words.DIGITS.get(w, w)
    plain = lambda w: w.casefold().replace("\u2019", "'")
    keys = {"".join(flat(plain(w)) for w in TOKEN.findall(said)), "".join(words.numbers(said))} - {""}
    found, out, most = [(m.start(), m.end(), plain(m[0])) for m in TOKEN.finditer(text)], [], max(map(len, keys))
    for i, (start, _, _) in enumerate(found):
        had = ""
        for j in range(i, len(found)):
            _, end, word = found[j]
            if j > i and "\n" in text[found[j - 1][1]:found[j][0]] or len(had) >= most:
                break
            if had + flat(word) in keys:
                out.append((start, end))
                break
            if word.endswith("'s") and word[:-2] not in OWNS and had + flat(word[:-2]) in keys:
                out.append((start, end - 2))
                break
            had += flat(word)
    return out


def chosen(found, st, pick=None):
    """Of several the nearest before the cursor, else the first behind it. pick: "the second", "the next". Gives its number, too."""
    if not found:
        return None
    before, behind = [i for i, x in enumerate(found) if x[1] <= st.b], [i for i, x in enumerate(found) if x[0] >= st.b]
    if isinstance(pick, int):
        return pick - 1 if pick <= len(found) else None
    if pick == "last":
        return len(found) - 1
    if pick in ("previous", "other"):
        return max((i for i, x in enumerate(found) if x[1] <= st.a), default=None)
    if pick == "next":
        return behind[0] if behind else None
    return before[-1] if before else next(i for i, x in enumerate(found) if x[1] > st.b)


def inside(st, unit):
    """The word, sentence or line in which the cursor is, or the one just before it."""
    at = st.a
    if unit == "line" and st.line:
        a, b = st.line
        row = st.text[a:b]                      # one that only goes on in the next line ends with its last word: behind the blank the cursor would stand in the next one
        return a, a + len(row[:-1] if row.endswith("\n") else row if b >= len(st.text) else row.rstrip())
    if unit == "line":
        a = st.text.rfind("\n", 0, at) + 1
        return a, (st.text + "\n").index("\n", at)
    found = spans(st.text, unit, st.hard)
    here = next((x for x in reversed(found) if x[0] <= at <= x[1]), None) or next((x for x in reversed(found) if x[0] < at), None) or (found[0] if found else None)
    if not here:
        raise Miss("There is no text here")
    return here


def said_so(text, most=60):
    return f'"{undo.short(text, most)}"'


def meant(what, st):
    """(from, to, which of how many) for a target."""
    kind, text = what[0], st.text
    if kind == "all":
        return 0, len(text), ""
    if kind == "that":
        if st.a < st.b:
            return st.a, st.b, ""
        return *meant(["unit", "word", "last", 1], st)[:2], ""
    if kind == "unit":
        _, unit, pick, n = what
        if pick == "this":
            a, b = inside(st, unit)
            if a == b:
                raise Miss(f"That {unit} is empty")
            return a, b, ""
        found = spans(text, unit, st.hard)
        if isinstance(pick, int):
            if pick > len(found):
                raise Miss(f"There {'is' if len(found) == 1 else 'are'} only {len(found)} {unit}{'s' * (len(found) != 1)} here")
            return *found[pick - 1], ""
        near = found if pick == "first" else [x for x in found if x[0] < st.b] if pick == "last" else [x for x in found if x[0] >= st.b]
        if len(near) < n:
            where = dict(first="here", last="before the cursor", next="after the cursor")[pick]
            raise Miss(f"There is no {unit} {where}" if not near else f"There {'is' if len(near) == 1 else 'are'} only {len(near)} {unit}{'s' * (len(near) != 1)} {where}")
        near = near[-n:] if pick == "last" else near[:n]
        return near[0][0], near[-1][1], ""
    if kind == "span":
        return between(what[1], what[2], st)
    found = places(what[1], text)
    i = chosen(found, st, what[2])
    if i is None:
        raise Miss(f"There {'is' if len(found) == 1 else 'are'} only {len(found)} of {said_so(what[1])} here" if found and isinstance(what[2], int) else f"There is no {'other ' * bool(found)}{said_so(what[1])} {'there' if found else 'in this text'}")
    return *found[i], f", number {i + 1} of {len(found)}" if len(found) > 1 else ""


def between(x, y, st):
    """"From hello to goodbye", "from here to the end of the line"."""
    text, here = st.text, lambda t: re.fullmatch(r"(?:right )?here|the cursor", t, re.I)
    bare = lambda t: re.sub(r"^the (?:words? |phrase )?", "", t, flags=re.I)
    def ends(t):
        if here(t):
            return [(st.a, st.b)]
        if m := EDGE.fullmatch(t):
            a, b = inside(st, m[2].casefold()) if m[2] else (0, len(text))
            return [(b, b) if m[1].casefold() in ("end", "bottom") else (a, a)]
        found = places(t, text) or places(bare(t), text)
        if not found:
            raise Miss(f"There is no {said_so(t)} in this text")
        return found
    a, b, pairs = ends(x), ends(y), []
    for to in b:
        if start := [f for f in a if f[0] <= to[0] and f[1] <= to[1] and f != to]:
            pairs.append((start[-1][0], to[1]))
    i = chosen(pairs, st)
    if i is None or pairs[i][0] == pairs[i][1]:
        raise Miss(f"There is no {said_so(y)} after {said_so(x)}")
    return *pairs[i], f", number {i + 1} of {len(pairs)}" if len(pairs) > 1 else ""


def opens(text, a):
    """Does a sentence begin here?"""
    head = text[:a].rstrip(" \t\"'\u201c\u2018([")
    return not head or head[-1] in ".!?\u2026\n" and not SHORT.search(head) or bool(re.search(r"(?:^|\n)\s*[-*\u2022]$", head))


def fitted(new, old, st, a, b, said=False):
    """The new words as they go into the place of the old ones: with a capital where they begin a sentence, in capitals among capitals. said: a phrase of its own, which the listener writes like a sentence."""
    import rewrite
    if said and old.rstrip()[-1:] not in tuple(".!?"):
        new = re.sub(r"(?<!\.)\.$", "", new)
    first, begins = TOKEN.search(new), opens(st.text, a)
    if not first:
        return new
    beside = [x for x in (*TOKEN.findall(st.text[max(0, a - 40):a])[-1:], *TOKEN.findall(st.text[b:b + 40])[:1]) if len(x) > 1]
    if old.isupper() and beside and all(x.isupper() for x in beside):
        return new.upper()
    i, word = first.start(), first[0]
    if begins and word.islower() and (not old or old[:1].isupper()):
        return new[:i] + new[i].upper() + new[i + 1:]
    if said and not begins and not old[:1].isupper() and word.istitle() and word.casefold() in rewrite.OPENS and not re.match(r"i\b", word, re.I):
        return new[:i] + new[i].lower() + new[i + 1:]
    return new


def without(st, a, b, whole=False):
    """What goes with the words, so that no double space and no empty line stays. whole: they are lines."""
    text = st.text
    if whole and (not a or text[a - 1] == "\n") and (b == len(text) or text[b:].lstrip(" \t")[:1] in ("", "\n")):
        blank = re.match(r"[ \t]*\n+(?=.)", text[b:], re.S)
        return (a, b + blank.end()) if blank else (len(text[:a].rstrip("\n")), b) if not text[b:].strip() else (a, b)
    if not TOKEN.search(text[a:b]):
        return a, b
    before, behind = text[a - 1:a] if a else "", text[b:b + 1]
    if behind == " " and before in ("", "\n"):
        return a, b + 1
    if before == " " and (not behind or behind in " \n.,;:!?)]\"'\u201d\u2019"):
        return a - 1, b
    return a, b


def cased(text, how, sentence):
    if how == "upper":
        return text.upper()
    if how == "lower":
        return text.lower()
    return re.sub(r"(?<![^\W_])(?<![^\W_]['\u2019])[^\W\d_]", lambda m: m[0].upper(), text, count=1 if sentence else 0)


def inserted(step, st, a, b):
    """(from, to, what then stands there) for "insert X before Y"."""
    import rewrite
    new, text, after = step["to"], st.text, step["side"] == "after"
    if "\n" in new:
        return (b, b + (text[b:b + 1] == " "), new) if after else (a - (text[a - 1:a] == " "), a, new)
    if new in CLOSE:
        at = b if after else len(text[:a].rstrip(" "))
        return at, at, new
    if after:
        if new == "'":
            return b, b, new
        new = fitted(new, "x", st, b, b) if not opens(text, b) else new
        return b, b, " " + new
    if new in ("'",):
        return a, a, new
    first = TOKEN.match(text, a)
    if first and opens(text, a) and TOKEN.search(new):         # "Send it" becomes "Please send it", and a name stays one
        small = first[0].casefold() in rewrite.OPENS and first[0].istitle() and not re.match(r"i\b", first[0], re.I)
        return a, a + 1, fitted(new, "", st, a, a) + " " + (text[a].lower() if small else text[a])
    return a, a, fitted(new, "x", st, a, a) + " "


def beside(st, i):
    """Where the cursor is, in words."""
    word = next((st.text[a:b] for a, b in spans(st.text, "word") if a >= i and "\n" not in st.text[i:a]), None)
    was = next((st.text[a:b] for a, b in reversed(spans(st.text, "word")) if b <= i and "\n" not in st.text[b:i]), None)
    return "The cursor is " + (f"before {said_so(word)}" if word else f"after {said_so(was)}" if was else "in an empty line")


def plan(step, st, home=None, keep=False):
    """What such a step does in this text. a, b: what is marked, new: what is written over it, or nothing if it is only marked. then: what is marked afterwards, where one number is the cursor.
    home: where the cursor was before he had something selected. keep: what was marked stays marked."""
    act, text, caret, marked = step["act"], st.text, home if st.a < st.b and home is not None else st.b, st.a < st.b
    if act == "unselect":
        if not marked:
            raise Miss("Nothing is selected")
        return Plan(a=caret, b=caret, new=None, said="Nothing is selected now", far="")
    if act == "step":
        i = moved(st, step["by"], step["unit"])
        return Plan(a=i, b=i, new=None, said=beside(st, i), far="")
    if act == "edge":
        unit, end = step.get("unit"), step["what"] == "end"
        i = inside(st, unit)[end] if unit else len(text) * end
        if i == st.a == st.b and not st.cut[end]:
            raise Miss(f"The cursor is at the {step['what']} already")
        return Plan(a=i, b=i, new=None, said=f"The cursor is at the {step['what']}{f' of the {unit}' if unit else ''}", far="" if unit else step["what"])
    if act == "line":
        if not st.many:
            raise Miss("That box has only one line")
        return changed(st, st.a, st.b, step["to"], None, "New paragraph" if len(step["to"]) > 1 else "New line")
    what = step["what"]
    if what[0] == "that" and not marked and act in ("delete", "replace"):
        raise Miss("Nothing is selected")
    a, b, more = meant(what, st)
    old = text[a:b]
    if act == "select":
        return Plan(a=a, b=b, new=None, said=f"Selected {said_so(old) if what[0] != 'all' else 'everything'}{more}", far="all" if what[0] == "all" else "")
    if act == "beside":
        i = b if step["side"] == "after" else a
        return Plan(a=i, b=i, new=None, said=f"The cursor is {step['side']} {said_so(old)}{more}", far="")
    if act == "look":
        return Plan(a=a, b=b, new=None, said=said_so(old) + more, far="", key=step["key"])
    stays = keep and marked and (a, b) == (st.a, st.b)
    if act == "delete" or act == "replace" and not step["to"]:
        x, y = without(st, a, b, what[0] == "unit" and what[1] in ("line", "paragraph"))
        return changed(st, x, y, "", caret, f"Deleted {said_so(old)}{more}")
    if act == "case":
        new = cased(old, step["how"], what[0] == "unit" and what[1] not in ("word", "character"))
        return changed(st, a, b, new, caret, "It is written like that already" if new == old else f"Now it says {said_so(new)}{more}", stays)
    if act == "insert":
        x, y, new = inserted(step, st, a, b)
        if "\n" in new and not st.many:
            raise Miss("That box has only one line")
        name = dict(zip(SIGNS.values(), SIGNS)).get(step["to"]) or ("new paragraph" if step["to"] == "\n\n" else "new line" if step["to"] == "\n" else "")
        return changed(st, x, y, new, caret, f"Put {'a ' + name if name else said_so(step['to'])} {step['side']} {said_so(old)}{more}")
    if act != "replace":
        raise Miss("I do not know how to do that")
    if "\n" in step["to"] and not st.many:
        raise Miss("That box has only one line")
    new = fitted(step["to"], old, st, a, b, step.get("said"))
    if new in CLOSE and old not in CLOSE and text[a - 1:a] == " ":
        a -= 1
    return changed(st, a, b, new, caret, f"Replaced {said_so(old, 30)} with {said_so(new, 30) if new.strip() else 'a new line'}{more}", stays)


def changed(st, a, b, new, caret, said, stays=False):
    """The cursor goes back to where it was, as far as that is still there."""
    grown = len(new) - (b - a)
    i = a + len(new) if caret is None or a < caret < b else caret + grown * (caret >= b)
    return Plan(a=a, b=b, new=new, said=said, far="", then=(a, a + len(new)) if stays else (i, i))


def moved(st, by, unit):
    text, at = st.text, st.a if by < 0 else st.b
    if unit == "character":
        i = min(max(at + by, 0), len(text))
    else:
        found = spans(text, unit, st.hard)
        stops = [x[0] for x in found if x[0] < at] if by < 0 else [x[1] if unit == "word" else x[0] for x in found if (x[1] if unit == "word" else x[0]) > at]
        i = (stops[by] if len(stops) >= -by else 0) if by < 0 else stops[by - 1] if len(stops) >= by else len(text)
    if i == at and st.a == st.b:
        raise Miss(f"The cursor is at the {'start' if by < 0 else 'end'} already")
    return i


def found_again(text, left, mine, right, near=0):
    """Where a change still stands as it was left: between the same words. Nothing if that is nowhere or not clear."""
    whole, hits, i = left + mine + right, [], -1
    if not whole:
        return None if text.strip() else 0
    while (i := text.find(whole, i + 1)) >= 0:
        hits.append(i + len(left))
    hits = [i for i in hits if (len(left) > 11 or i == len(left)) or mine.strip() or len(hits) == 1]
    return min(hits, key=lambda i: abs(i - near)) if hits else None


# ---- in the box ---------------------------------------------------------------------
squeezed = lambda text: "".join(text.split())
BLIND = "That box does not let me read its text"
WEIGHT = dict(b=40007, i=40014, u=40030)        # what a program says of its letters: how fat they are, whether they lean, which line is under them
STYLES = dict(b="bold", i="italic", u="underlined")


class Place:
    """The box with the cursor. Raises dictate.NoBox where nothing is to be typed: a password, a terminal, a game, a private window."""
    home = None             # where the cursor was before something was selected here: (window, length of the text, what was selected, the cursor)

    def __init__(self, session, host=None):
        import rewrite
        self.s, self.host = session, host or session
        self.box = box = dictate.Box(session)
        if not box.page and box.el is None:         # a program that draws its boxes itself, and still tells Windows what is in them
            box.el = rewrite.Marked.focus()
            box.reads = box.before(1) is not None
        self.mark_ = rewrite.Marked.__new__(rewrite.Marked)         # it knows how to write over what is marked
        self.mark_.s, self.mark_.box, self.mark_.window, self.mark_.held = session, box, box.window, ""

    def pattern(self):
        import page
        return self.box.el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)

    def read(self, lines=False):
        """The text and what is marked in it, as it is now."""
        import rewrite
        tidy = rewrite.tidy
        if self.box.password():
            raise dictate.Private("Not into a password box")
        if not self.box.el:
            raise Trouble(BLIND)
        try:
            words_ = self.pattern()
            parts, doc = words_.GetSelection(), words_.DocumentRange
            if parts.Length > 1:
                raise Trouble("Several parts are selected there")
            spot = parts.GetElement(0)
            left, right, long = spot.Clone(), spot.Clone(), len(doc.GetText(FAR + 1)) > FAR
            left.MoveEndpointByRange(1, spot, 0)
            right.MoveEndpointByRange(0, spot, 1)
            for part, end, way in ((left, 0, -1), (right, 1, 1)):
                if long:
                    part.MoveEndpointByUnit(end, 0, way * NEAR)
                if not long or way * part.CompareEndpoints(end, doc, end) > 0:
                    part.MoveEndpointByRange(end, doc, end)
            head, mid, tail = (tidy(x.GetText(-1)) for x in (left, spot, right))
            self.doc, self.spot, self.base = doc, spot, left.Clone()
            self.base.MoveEndpointByRange(1, left, 0)
            cut = left.CompareEndpoints(0, doc, 0) > 0, right.CompareEndpoints(1, doc, 1) < 0
            box, line = self.box, None
            if lines:
                row = spot.Clone()
                row.MoveEndpointByRange(1, spot, 0)
                row.ExpandToEnclosingUnit(3)
                at, size = self.index(row, 0), len(tidy(row.GetText(-1)))
                line = (at, at + size) if at <= len(head) <= at + size and size else None
            hard = bool(box.hwnd) and "_WWG" in native.kind(box.hwnd).upper()
            self.state = State(head + mid + tail, len(head), len(head) + len(mid), line, hard, bool(box.many and (box.page or box.hwnd)), cut)
            return self.state
        except (Trouble, dictate.NoBox):
            raise
        except Exception as e:                      # a box that has no text for anybody, or one that closed
            raise Trouble(BLIND) from e

    def index(self, part, end):
        """Which letter of the text this end of a part is."""
        import rewrite
        to = self.base.Clone()
        to.MoveEndpointByRange(1, part, end)
        return len(rewrite.tidy(to.GetText(-1)))

    def part(self, a, b):
        """These letters, for Windows. A new line is one step in some boxes and two in others, so it looks where it got to and goes on from there."""
        import rewrite
        st, out = self.state, self.spot.Clone()
        for end, want in ((0, a), (1, b)):
            for _ in range(12):
                off = want - self.index(out, end)
                if not off or not out.MoveEndpointByUnit(end, 0, off):
                    break
            to = self.base.Clone()
            to.MoveEndpointByRange(1, out, end)
            if "\ud7ff" < to.GetText(-1)[-1:] < "\udc00":           # in the middle of an emoji
                out.MoveEndpointByUnit(end, 0, 1)
            elif to.GetText(-1).endswith("\r"):       # in the middle of a line break that has two signs
                wide = out.Clone()
                wide.MoveEndpointByUnit(end, 0, 1)
                to.MoveEndpointByRange(1, wide, end)
                if to.GetText(-1).endswith("\r\n"):
                    out.MoveEndpointByRange(end, wide, end)
        if rewrite.tidy(out.GetText(-1)) != st.text[a:b] or a == b and st.text[min(a, i := self.index(out, 0)):max(a, i)].strip():
            raise Trouble("I could not find that place in the box")
        return out

    def mark(self, a, b, far=""):
        """Mark these letters, or put the cursor there, and see that it is so. far: the start, the end or all of a text that was not read whole."""
        want = self.state.text[a:b]
        head = squeezed(self.state.text[:a])[-60:]
        try:
            if far:
                part = self.doc.Clone()
                far == "all" or part.MoveEndpointByRange(int(far == "start"), self.doc, int(far != "start"))
            else:
                part = self.part(a, b)
            self.ready()
            part.Select()
        except (Trouble, dictate.NoBox):
            raise
        except Exception as e:
            raise Trouble("That box does not let me select in it") from e

        def there():
            now = self.read()
            if far == "all":
                return now.a < now.b or not now.text
            if far:
                return now.a == now.b and not (now.text[now.b:] if far == "end" else now.text[:now.a]).strip()
            return now.text[now.a:now.b] == want and squeezed(now.text[:now.a])[-60:] == head
        time.sleep((.2 if a < b else .08) if self.box.page else .03)         # some editors notice only a moment later
        if not undo.until(there, .6):
            raise Trouble("That box did not let me select it")

    # ---- a step ------------------------------------------------------------
    def id(self):
        return self.box.window.at["window_id"]

    def was(self, st):
        """Where the cursor was before this was selected, if it was selected here."""
        h = Place.home
        return h[3] if h and h[:3] == (self.id(), len(st.text), (st.a, st.b)) else None

    def do(self, step, keep=True, ask=None, own=False):
        """Do it. ask: how he is asked, where that is needed. own: it is a request of its own, to take back by itself. Gives what came of it."""
        st = self.read(needs_line(step))
        p = plan(step, st, self.was(st), keep)
        if p.new is None and hasattr(p, "key"):
            return self.look(st, p, ask, own)
        if p.new is None:
            home = self.was(st) if st.a < st.b and self.was(st) is not None else st.b
            self.mark(p.a, p.b, p.far if any(st.cut) else "")
            now = self.state
            Place.home = (self.id(), len(now.text), (now.a, now.b), home) if step["act"] == "select" and not any(now.cut) else None
            return p.said
        if p.new == st.text[p.a:p.b]:
            return p.said
        if any(st.cut) and step.get("what") == ["all"]:
            raise Trouble("That is too much text to put back later, so I left it")
        return self.write(st, p, ask, own)

    def write(self, st, p, ask, own):
        old, box = st.text[p.a:p.b], self.box
        if self.mark_.fixed():
            raise Trouble("That text can only be read")
        if p.new.strip():
            self.allowed(dict(do="type", text=p.new.replace("\n", " ")), ask)
        self.mark(p.a, p.b)
        self.mark_.held = old
        if old and self.mark_.linked(self.spot):
            raise Trouble("There is a link or a picture in it, so I left it")
        self.ready()
        try:
            self.put(p.new, bool(old))
        finally:                            # perhaps half of it stands there: the way back is kept all the same
            ok = self.shows(st.text[:p.a] + p.new, st.text[p.b:])
            self.keep(st.text[:p.a][-40:], old, p.new, st.text[p.b:][:40], p.a, own)
        if not ok:
            return "I changed it, but the box shows something else. Say undo that, or look at it"
        try:
            self.put_cursor(p.then, p.a + len(p.new))
        except Trouble:                     # the text is right, only the cursor stands behind what is new
            pass
        Place.home = None
        return p.said

    def put_cursor(self, then, end):
        """The cursor stands behind what is new. Of a long text another piece can have been read by now, so the places are counted from there."""
        off = self.state.a - end
        if not 0 <= then[0] + off <= then[1] + off <= len(self.state.text):
            raise Trouble("That is too far away")
        self.mark(then[0] + off, then[1] + off)

    def ready(self):
        """Right before a letter goes: is the cursor still there, and has he not said stop?"""
        if self.box.password():
            raise dictate.Private("Not into a password box")
        if not self.box.here(self.s):
            raise Trouble("Another window came up, so I left it")
        if self.host is self.s:
            self.host.terppilot.check()

    def allowed(self, step, ask):
        what = self.host.terppilot.risk(step, self.box.window)
        if what and not (ask and ask(what)):
            raise PermissionError(what)

    def put(self, new, marked):
        box = self.box
        # mark() has just read back this selection. Use its range, even for
        # undo or a pure insertion; the cursor at the start of the command is stale.
        if marked:
            self.mark_.region = self.spot
            self.mark_.held = self.state.text[self.state.a:self.state.b]
            if not self.mark_.held:
                raise Trouble("It is not marked any more")
            return self.mark_.put(new)
        if new:
            return box.put(new, (self.spot, "")) if box.page else box.put(new)

    def shows(self, left, right):
        """Do these words stand before and behind the cursor?"""
        left, right = squeezed(left)[-80:], squeezed(right)[:80]

        def there():
            now = self.read()
            head, tail = squeezed(now.text[:now.a]), squeezed(now.text[now.b:])
            return now.a == now.b and head.endswith(left) and tail.startswith(right) and (len(left) > 79 or any(now.cut) or head == left) and (len(right) > 79 or any(now.cut) or tail == right)
        try:
            return undo.until(there, 1.5 + len(left) / 400)
        except Trouble:                     # it closed, or is still busy
            return False

    def look(self, st, p, ask, own):
        """Bold and the like, where the program has it: by its own shortcut, and never where that key does something else."""
        box, name = self.box, STYLES[p.key]
        app = str(getattr(box.window, "app", "") or "").casefold()
        kind = native.kind(box.hwnd).upper() if box.hwnd else ""
        if box.page and (p.key == "u" or "firefox" in app or "chrom" not in app and app not in ("msedge.exe", "brave.exe", "opera.exe", "vivaldi.exe") and getattr(box.window, "tabs", None)) or not box.page and not re.search("RICHEDIT|_WWG", kind):
            raise Trouble(f"I cannot make text {name} in this box")
        self.mark(p.a, p.b)
        had = self.says(p.key)
        if had and (p.key != "b" or had >= 600):
            return f"{p.said} is {name} already"
        self.press(p.key, ask)
        text, a, b = st.text, p.a, p.b
        if had is not None and not undo.until(lambda: self.says(p.key) != had, .8):
            now = self.read().text              # some chats write asterisks around it
            if any(st.cut) or now == text or not (now.startswith(text[:a]) and now.endswith(text[b:])):
                raise Trouble(f"This box does not make text {name}")
            self.keep(text[:a][-40:], text[a:b], now[a:len(now) - len(text[b:])], text[b:][:40], a, own)
            return f"{p.said} is {name} now"

        def back():
            place = self.again()
            now = place.read()
            i = found_again(now.text, text[:a][-40:], text[a:b], text[b:][:40], a)
            if i is None:
                raise undo.Left("The text is different since, so I left it.")
            place.mark(i, i + b - a)
            if had is not None and place.says(p.key) == had:
                raise undo.Gone("It is as it was already.")
            place.press(p.key, None)
        self.note(f"the look of {said_so(text[a:b], 30)}", back, own)
        return f"{p.said} is {name} now" if had is not None else f"Pressed Ctrl+{p.key.upper()} for {p.said}"

    def says(self, key):
        """What the program says about the marked letters. Nothing if it does not say, or if they are not all the same."""
        try:
            self.read()
            now = self.spot.GetAttributeValue(WEIGHT[key])
            return int(now) if isinstance(now, (bool, int, float)) else None
        except Exception:
            return None

    def press(self, key, ask):
        import chords
        step, window, L = dict(do="key", keys="ctrl+" + key), self.box.window, self.host.terppilot
        self.ready()
        if self.host is self.s and not L.past.busy:
            count = L.past.count
            L.act(step, window)
            for d in [d for d in L.past.done if d.n > count]:       # it is noted with a way back, see look()
                L.past.drop(d)
            return
        self.allowed(step, ask)
        if self.box.page:
            window.chord(step["keys"])
        elif more := chords.press(window, step["keys"]):
            raise Trouble(str(more))

    # ---- and back ------------------------------------------------------------
    def again(self):
        """The same box, for putting something back in it."""
        import page
        first = undo.Held("Click into that box first, then say undo that once more.")
        try:
            now = Place(self.s, self.host)
            same = now.id() == self.id() and (now.box.hwnd == self.box.hwnd if self.box.hwnd else bool(page.client().CompareElements(now.box.el, self.box.el)))
        except Exception as e:
            raise first from e
        if not same or not now.box.here(self.s):
            raise first
        return now

    def note(self, said, back, own):
        """For "undo that", in a call and with the key for dictation. own: later than whatever he asked for last."""
        past = undo.past(self.host)
        self.deed = past and past.add("text", said, back, do="rewrite", **(dict(job=past.job + 1 - 1 / (past.count + 2)) if own else {}))

    def keep(self, left, old, new, right, at, own):
        def back():
            place = self.again()
            now = place.read()
            i, was = (found_again(now.text, left, x, right, at) for x in (new, old))
            if i is None and new.strip() and len(left) > 11 and now.text.count(left + new) == 1:       # he wrote on right behind it
                i = now.text.index(left + new) + len(left)
            if was is not None and (i is None or i == was and old.startswith(new)):
                raise undo.Gone("It is as it was already.")
            if i is None:
                raise undo.Left("The text is different since, so I left it.")
            then = changed(now, i, i + len(new), old, now.b, "").then
            place.mark(i, i + len(new))
            place.ready()
            place.put(old, bool(new))
            if not place.shows(now.text[:i] + old, now.text[i + len(new):]):
                raise undo.Left("The box does not show the old text.")
            try:
                place.put_cursor(then, i + len(old))
            except Trouble:
                pass
        self.note("your old text", back, own)


def needs_line(step):
    return step.get("unit") == "line" or (step.get("what") or [None])[:3] == ["unit", "line", "this"] or step.get("what", [""])[0] == "span" and "line" in " ".join(step["what"]).casefold()


def first(steps, st):
    """The first reading that has a meaning in this text, and else why not."""
    why = None
    for step in steps:
        try:
            plan(step, st)
            return step, None
        except Miss as e:
            why = why or e
    return None, why


# ---- the add-on -----------------------------------------------------------------------
class Amend:
    DO, PROMPT = {"retouch"}, ""          # said in fixed ways, and none of them needs a model
    WHOLE = True                        # what is written is written as he said it

    def __init__(self, host):
        self.host, self.outcome, self.last = host, "", None         # last: when, which window and what he selected, for "the second one"

    def quick(self, text, window):
        if window is None or len(text) > 600:
            return None
        steps = readings(text)
        if not steps and (m := ONES.fullmatch(TAIL.sub("", LEAD.sub("", text.strip())).rstrip(" .!?,"))) and self.last and time.time() - self.last[0] < AFTER and self.last[1] == window.at["window_id"]:
            step = self.last[2]
            steps = [dict(step, what=[*step["what"][:2], which(m[1])])]
        if not steps:
            return None
        sure = next((s for s in steps if s.get("sure")), None)
        if getattr(window, "hasty", False):             # nothing is read for it. "Replace Tuesday with Thursday" may go on, "delete the last word" too, "unselect" not
            return dict(sure, more=True) if sure and sure.get("open") else sure
        if re.match(r"https?://docs\.google\.com/", getattr(window, "url", "") or ""):          # there the text is a picture: gdocs.py knows it
            return None
        try:
            st = Place(self.host).read(any(map(needs_line, steps)))
        except dictate.NoPlace:                         # he only reads this page, so the brain has to know what is meant
            return None
        except dictate.NoBox:
            return sure
        except Trouble:                                 # the brain may know another way in such a box
            return None
        if not st.text.strip() and not sure:
            return None
        step, _ = first(steps, st)
        return step or sure

    def serve(self, step, window):
        self.outcome = ""
        try:
            place = Place(self.host)
            if window is not None and place.id() != window.at["window_id"]:
                raise Trouble("Another window came up")
            said = place.do({k: v for k, v in step.items() if k not in ("sure", "open")}, True, self.host.approve)
        except dictate.NoBox as e:
            raise Trouble(str(e))
        except PermissionError as e:
            raise pilot.No(str(e))
        what = step.get("what") or [""]
        self.last = (time.time(), place.id(), step) if step["act"] in ("select", "beside") and what[0] == "words" else None
        self.outcome = said + "."

    def told(self, step):
        return "Done"

    def stop(self):
        pass

    def close(self):
        pass


# ---- while he dictates --------------------------------------------------------------------
def renew(d, now=None):
    """The text in the box is no longer what he dictated, so what he says next begins anew, where the cursor is. now: the text as it is."""
    d.count += len(d.text.split())
    d.earlier.append(d.text)                    # for "paste what I said"
    d.box, d.text, d.old, d.raw, d.cur, d.kept, d.waits = None, "", "", "", [], "", ""
    d.literal_end = 0


def spoken(d, text):
    """A phrase said by itself. True: it was about the text, and is done or he was told why not. Else it is something to type."""
    said = tongue.en(text)
    plain, steps = " ".join(words.clean(said)), readings(said, True)
    back = undo.asked(plain)
    whole = re.search(r" last (?:sentence|line)$", plain)            # "delete the last sentence", said twice, takes two of them
    if d.amend and not whole and not d.held() and d.text == d.amend[0] and not d.raw and not d.picked and (back and "n" not in back and back.get("what", "text") == "text" or words.SCRATCH.match(plain)):
        d.show(d.text, True)
        return undone(d)
    if d.picked and words.SCRATCH.match(plain) and not whole:
        steps = [dict(do="retouch", act="unselect" if re.search(r"\b(?:undo|forget)\b", plain) else "delete", what=["that"])]
    if not steps and not d.picked or d.held():
        return False
    try:
        d.show(d.text, True)                    # the first words of the order may stand there already: he saw them while he spoke
        if d.wrong:
            return False
        place = Place(d.s, d.s.host)
        if not place.box.reads:
            return bool(steps) and unread(d, steps)
        st = place.read(any(map(needs_line, steps)))
        step, why = first(steps, st)
        if not step and d.picked:
            if st.a == st.b:                    # he clicked somewhere else meanwhile
                d.picked = False
                return False
            if why and any(s.get("sure") for s in steps):          # "replace the word chair with stool", and there is no chair: an order, and nothing to write over what is selected
                d.tell(str(why), "Say what should stand there")
                return True
            to = dictate.written(text, d.own, d.ordinary)
            if not to.strip(" .,"):             # "Um." It stays selected
                return True
            step = dict(do="retouch", act="replace", what=["that"], to=to, said=True)
        if not step:
            return False
    except dictate.Private as e:
        d.refuse(str(e))
        return True
    except Exception as e:                      # then it is typed, as before
        if not isinstance(e, (dictate.NoBox, Trouble)):
            d.s.log("note", text=f"retouch: {dictate.slip(e)}")
        d.picked = False
        return False
    try:
        told = place.do(step, False, None, True)
    except PermissionError:
        told = "That needs your yes, so say it without dictating"
    except dictate.Private as e:
        d.refuse(str(e))
        return True
    except Exception as e:
        if not isinstance(e, (Trouble, dictate.NoBox)):
            d.s.log("note", text=f"retouch: {dictate.slip(e)}")
        told = str(e) if isinstance(e, (Trouble, dictate.NoBox)) else "That did not work. Look at the text"
    now = getattr(place, "state", None)
    renew(d, now)
    d.picked = bool(now) and now.a < now.b and step["act"] in ("select", "look")
    deed = getattr(place, "deed", None)
    d.amend = ("", deed) if deed else None
    d.tell(told, "Say what should stand there" if d.picked else None)
    return True


def undone(d):
    """"Undo that" right after such a change."""
    (_, deed), d.amend = d.amend, None
    past = undo.past(d.s.host)
    if callable(deed):                          # a box that cannot be read: what he dictated is written as it was
        deed()
        return True
    try:
        deed.back()
        told = "Your old text is back"
    except undo.Held as e:
        d.amend = "", deed
        d.tell(str(e))
        return True
    except (undo.Left, undo.Gone) as e:
        told = str(e).rstrip(".") or "It is as it was already"
    except Exception as e:
        d.s.log("note", text=f"retouch: {dictate.slip(e)}")
        told = "I could not put it back"
    past and past.drop(deed)
    try:                                        # the cursor may stand in the middle of a sentence
        now = Place(d.s, d.s.host).read()
    except Exception:
        now = None
    renew(d, now)
    d.tell(told)
    return True


def unread(d, steps):
    """A box that does not tell what is in it. What he dictated there is known, so that can be changed; nothing can be selected."""
    if not d.box or not d.text or d.box.whole != d.text:
        return False
    st = State(spelling.real(d.text))
    step, _ = first(steps, st)
    p = step and plan(step, st)
    if not p:
        return False
    if p.new is None:
        d.tell(BLIND)
        return True

    def become(text, told):
        d.text = d.old = text
        d.raw, d.cur = "", []
        d.show(text, True, True)
        if d.text == text and not d.wrong:
            d.tell(told)
    was, now = d.text, st.text[:p.a] + p.new + st.text[p.b:]
    now = spelling.again(now, was) or now
    become(now, p.said)
    d.amend = (now, lambda: become(was, "Your old text is back")) if d.text == now else None
    return True
