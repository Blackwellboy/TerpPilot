"""How dictated words join what stands in the box, on both sides of the cursor. Rules only: nothing here touches a window.

  lead, trail   the space in front and behind, where one is needed
  begins        does a new sentence begin behind this line? Else the first word loses its capital
  inner         is this the middle of a sentence? Then the full stop at the end goes
  fold, odd     letters that a program shows in its own way, and emoji that are several letters but one backspace
  left          what one text has that the other does not have yet
"""
import difflib
from lazy import re

import styles

SHOWN = {ord(x): y for xs, y in (("\xa0\u2007\u2009\u202f", " "), ("\u201c\u201d\u201e\u201f", '"'), ("\u2018\u2019\u201a\u201b", "'"), ("\u2011\u2013", "-"), ("\u200b\u2060\ufeff", None)) for x in xs}
BITS = {ord(x): None for x in "\u200b\u2060\ufeff"}
_ONE = "[\u00a9\u00ae\u203c-\u3299\U0001f000-\U0001faff]\ufe0f?[\U0001f3fb-\U0001f3ff]?[\U000e0020-\U000e007f]*"
EMOJI = re.compile(f"[\U0001f1e6-\U0001f1ff]{{2}}|[0-9#*]\ufe0f?\u20e3|{_ONE}(?:\u200d{_ONE})*")
POINT = re.compile(r"\s*(?:(?:[-*+>\u2022\u2013]|\d{1,3}[.)]|[a-z][.)]|\[[ xX]?\]) *)+")        # "- ", "3. ", "a) ", "- [ ] "
ABOUT = {"e.g", "i.e", "vs", "cf", "approx", "incl", "a.k.a", "viz"}           # behind these the sentence goes on
DOTS = re.compile(r"(?<!\.)\.\.\.(?= )")
TITLES = {"mr", "mrs", "ms", "dr", "prof"}      # and behind these comes a name, and "Dr Will" is no "Dr will"


def fold(text):
    """The same letters whichever way a program shows them: Word turns quotes round, and pages have blanks of their own."""
    return (text or "").translate(SHOWN)


def odd(text):
    """Emoji at the end of it that are several letters and go with one backspace: how many letters. 1 for all others."""
    m = next((m for m in EMOJI.finditer(text, max(0, len(text) - 40)) if m.end() == len(text)), None) if text and ord(text[-1]) > 0x2000 else None
    return len(m[0]) if m else 1


def single(text, most):
    """How many letters at the end of it go one by one, up to an emoji that does not."""
    m = [m for m in EMOJI.finditer(text, max(0, len(text) - most - 40)) if len(m[0]) > 1]
    return min(most, len(text) - m[-1].end() if m else len(text))


def whole(text, at):
    """The same place, or the start of the emoji that it would cut in two."""
    return next((m.start() for m in EMOJI.finditer(text, max(0, at - 40), at + 40) if m.start() < at < m.end()), at)


def presses(text):
    """How many backspaces this text takes."""
    return len(EMOJI.sub("x", text))


def last_line(had):
    return re.split(r"[\n\x07\x0b\x0c]", had)[-1]           # the others are a line break and a table cell in Word


def opens(line):
    """Does it end with a quote that has only just begun?"""
    if line[-1:] == "\u201c":
        return "\u201e" not in line             # in German this one closes
    return line[-1:] in ("\u2018", "\u201e", "\u201a", "\u00ab") or line[-1:] in ('"', "'") and (len(line) == 1 or line[-2].isspace() or line[-2] in "([{")


def begins(line, cut=False):
    """Does a new sentence begin behind this line? cut: it is longer than what is known of it."""
    line = line.strip()
    if not line or opens(line) or not cut and POINT.fullmatch(line):
        return True
    bare = line.rstrip("\"'\u201d\u2019\u201c\u00bb)]*_") or line
    last = bare.split()[-1].lstrip("([{\"'\u201c\u2018").casefold()
    if bare.endswith(("\u2026", "..")):
        return False
    if bare[-1] == ".":
        return last[:-1] not in ABOUT
    if bare[-1] == ":":                         # "Note: The lamp" is a heading, "I want two things: the lamp" goes on
        return len(bare.split()) < 3
    return bare[-1] in "!?" or last in TITLES


def lead(had, text):
    """What goes between the letters before the cursor and what he says."""
    line, c, first = last_line(had), had[-1:], text[:1]
    if not line or c.isspace() or first in tuple(",.;:!?)]}%\u2026\u2122\u201d\u2019"):
        return ""
    if c == "/":                                # a sentence behind a link must not become a part of it, "docs" may
        return " " if re.match(r"\w+://|www\.", line.split()[-1]) and len(text.split()) > 1 else ""
    if c in "([{@#\\\u00bf\u00a1" or opens(line) or c in "$\u20ac\u00a3:" and first.isdigit():
        return ""
    return "" if c == "-" and line[-2:-1].isalnum() and not POINT.fullmatch(line) else " "


def trail(line, then, text):
    """What goes between what he says and the letters behind the cursor."""
    c = then[:1]
    if not c or c.isspace() or not text or text[-1].isspace() or text[-1] in "([{@#/\\-\u201c\u2018":
        return ""
    fresh = c == '"' and then[1:2].isalnum() and line.count('"') % 2 == 0 or c in "\u2013\u2014" and then[1:2].isspace()
    return " " if c.isalnum() or fresh or c in "([{\u201c\u201e\u00ab\u2018@#$\u20ac\u00a3\u00bf\u00a1&" or ord(c) > 0x2190 else ""


def inner(line, then, small, text, starts=()):
    """Does the sentence go on behind the cursor? In doubt it does not, and his full stop stays."""
    more = then.lstrip(" ")
    if not line.strip() or not more or more[0] in "\r\n\x07\x0b\x0c" or POINT.fullmatch(line):
        return False
    if then[0] in ".,;:!?" or more[0].islower():
        return True
    if not small:
        return False
    word = re.match(r"[\w'\u2019]+", more)
    return more[0] in ",;:)]}-\u2013\u2014([\u201d\u00bb" or more[0].isdigit() or bool(word) and more[0].isupper() and word[0].casefold() not in starts and len(text.split()) < 4       # "I met | Anna yesterday"


def unstopped(text, then):
    """Without the mark at the end that belongs to a sentence of its own, or stands there already."""
    if then[:1] in (".", "!", "?"):
        return re.sub(r"(?<![.\u2026])[.,;:]$", "", text)
    text = re.sub(r"[,;:]$", "", text) if then[:1] in (",", ";", ":") else text
    return styles.unstopped(text)


def steady(typed, text, near=12):
    """What to show while they still speak: the listener puts a comma in and takes it out again, and each time a page would lose and get back all that comes behind it. When only marks and capitals
    differ, and not just at the end, what stands there stays, and the new words follow. All of it is put right at the next rest. A changed word or line break is no such thing, and goes in at once."""
    same = next((i for i, (a, b) in enumerate(zip(typed, text)) if a != b), min(len(typed), len(text)))
    if len(typed) - same < near:
        return text
    a, b = list(re.finditer(r"\S+", typed)), list(re.finditer(r"\S+", text))
    if len(b) < len(a) or any(key(x[0]) != key(y[0]) or re.search(r"\d", x[0] + y[0]) and x[0].strip(".,") != y[0].strip(".,") for x, y in zip(a, b)):
        return text
    end = b[len(a) - 1].end()
    if re.findall(r"\n+", typed) != re.findall(r"\n+", text[:end]):
        return text
    one, two = a[-1][0], b[len(a) - 1][0]       # of the last word at least the mark behind it can still be had for nothing
    return typed + (two[len(one):] if two.startswith(one) and not typed[-1:].isspace() else "") + text[end + len(typed) - a[-1].end():]


def same_start(shown, text):
    """The part of this text whose words stand there. The last one may have been cut, so it only counts when a blank follows it."""
    end = 0
    for a, b in zip(re.finditer(r"\S+(?=\s)", shown), re.finditer(r"\S+", text)):
        if key(a[0]) != key(b[0]):
            break
        end = b.end()
    return text[:end]


def key(word):
    return re.sub(r"\W", "", word).casefold() or word


def left(had, text):
    """What of this text is not in the other one yet. By words, never from the middle of one, and in doubt a word too many: it can be deleted, and one that is lost is gone."""
    if text.startswith(had) and not (had[-1:].isalnum() and text[len(had):len(had) + 1].isalnum()):
        return text[len(had):].lstrip(" ")
    spans = [(m.start(), key(m[0])) for m in re.finditer(r"\S+", text)]
    a, b = [key(w) for w in had.split()], [w for _, w in spans]
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    at = i if i == len(a) else len(b)
    if i < min(len(a), len(b)):
        tag, i1, i2, j1, j2 = difflib.SequenceMatcher(None, a[i:], b[i:], False).get_opcodes()[-1]
        if tag == "insert" or tag == "replace" and j2 - j1 > i2 - i1:
            at = i + j1
    return text[spans[at][0]:] if at < len(spans) else ""


def standing(typed, now, stood, then=None):
    """The box does not show all that was typed. What does it show? How many letters of it from the start, when it takes no more; less than none, when the first one or two are missing;
    nothing, when it is another case: a word put right by the program, a cursor that stands elsewhere, an editor that never tells what is in it. stood: what was there before."""
    typed, now, stood = fold(typed), fold(now), fold(stood)
    if not stood and 0 < len(typed) - len(now) < 4 and typed.endswith(now) and "\n" not in typed[:3]:
        return -len(now)
    for k in range(len(typed) - 1, 0, -1):
        if now.endswith(((stood if k < 60 else "") + typed[max(0, k - 60):k])[-60:]) and (stood or len(now) == k):
            return None if then and fold(then).startswith(typed[k:][:5]) else k
    if stood.strip() and typed.strip() and now.endswith(stood[-60:]) and not (then and fold(then).startswith(typed[:5])):           # it was full before. One that never tells what is in it looks empty, so there it is not certain
        return 0
    return None
