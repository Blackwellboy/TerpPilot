"""The words under his mouse, as they are: "copy the text under my mouse", "copy what I'm pointing at", "read what's under the mouse": also where nothing can be selected, as in a picture, a message box or a window that paints itself.

pointat.py knows where the mouse was, and asks Windows for the words of what is there. Where Windows has none, the picture of that window is read, and
the line or the paragraph next to the pointer is taken. Never anything of a private window, of a password box, or what is shown as dots.
"""
import math
import re
from types import SimpleNamespace as Bag

import comtypes
import numpy as np

import gaming
import native
import page
import privacy
import sight
from native import u, w
from pc import Trouble

REACH = 26                              # so far beside the words, at 100 %, still means them
UNIT = r"text|words|word|line|sentence|paragraph|error message|error|message|heading|headline|title|number|writing"
MOUSE = r"(?:my|the) (?:mouse pointer|mouse cursor|mouse|pointer|cursor)"
SPOT = rf"(?:(?:(?:that|which) is |that's )?(?:right |directly )?(?:under|underneath|beneath) {MOUSE}|(?:that )?(?:i'm|i am) (?:pointing (?:at|to)|hovering (?:over|on)))"
WHAT = rf"(?:(?:the )?(?P<unit>{UNIT})|what|whatever|what's|what is|everything) {SPOT}(?: (?:right )?now)?"
ASKS = {act: re.compile(rule) for act, rule in dict(copy=rf"(?:copy|grab) {WHAT}(?: for me)?", read=rf"read (?:me |out |out loud )?{WHAT}(?: (?:out loud|out|aloud|to me|for me))*").items()}
CARET = re.compile(r"\b(?:word|line|sentence|paragraph) .*(?<!mouse )\bcursor\b")       # in a text this is as often the place where he writes
LOCKED = re.compile(r"(?i)\b(?:pass ?words?|pass ?code|pass ?phrase|pin|cvc|cvv|security code|kennwort|passwort|contraseña|mot de passe|senha|wachtwoord)\b")
DOTS = re.compile(r"[•●∙·*○◦.\s]{3,}|(\S)(?:\s?\1){3,}")         # what text recognition makes of a hidden password: dots, or the same letter again and again


def asks(said):
    """What these words, without a "please", want of the place under his mouse: (copy or read, which part), or nothing."""
    text = " ".join(said)
    if CARET.search(text):
        return None
    return next(((act, m["unit"] or "") for act, rule in ASKS.items() if (m := rule.fullmatch(text))), None)


def far(box, x, y):
    return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))


def goes_on(a, b):
    """Is b the next line of the same paragraph? As high, close below, and beginning, ending or centred at the same place."""
    high = max(a[3] - a[1], b[3] - b[1])
    return min(a[3] - a[1], b[3] - b[1]) > .6 * high and -.3 * high < b[1] - a[3] < .8 * high and min(abs(a[0] - b[0]), abs(a[0] + a[2] - b[0] - b[2]) / 2) < 1.2 * high


def nearest(lines, x, y, unit="", size=1.0, within=None):
    """The words at this place of a picture. lines: as text recognition gives them, of (text, x, y, w, h). unit: only this word or this line; otherwise the paragraph.
    within: the box of the picture he points at, what is written beside it is not meant. Nothing: no words are near enough."""
    lines = [[t for t in line if not within or within[0] <= t[1] + t[3] / 2 <= within[2] and within[1] <= t[2] + t[4] / 2 <= within[3]] for line in lines]
    lines = [line for line in lines if line]
    some = sorted(sight.pieces(lines), key=lambda p: (p[1][1], p[1][0]))
    if not some:
        return ""
    order = sorted((far(box, x, y), n) for n, (_, box) in enumerate(some))
    away, n = order[0]
    if away > REACH * size and not within:
        return ""
    above = lambda k: [i for i, (_, b) in enumerate(some) if i != k and goes_on(b, some[k][1])]
    below = lambda k: [i for i, (_, b) in enumerate(some) if i != k and goes_on(some[k][1], b)]
    part = {n}
    for way in (above, below):
        k = n
        while len(on := [i for i in way(k) if i not in part]) == 1:         # two that fit are two columns: there the paragraph ends
            k = on[0]
            part.add(k)
    rival = next((d for d, k in order[1:] if k not in part or unit == "line"), None)
    if away > 0 and rival is not None and rival <= 1.15 * away + 1:
        raise Trouble("two texts are as near to the mouse there. Point right at one of them")
    text, box = some[n]
    high = box[3] - box[1]
    for said, b in some:                        # "Password" before or above it: what stands in such a box is not copied, also where it is shown
        if b != box and LOCKED.search(said) and len(said.split()) < 5 and len(text.split()) == 1 and \
                (min(b[3], box[3]) - max(b[1], box[1]) > .5 * high and 0 <= box[0] - b[2] < 12 * high or 0 <= box[1] - b[3] < 2 * high and abs(b[0] - box[0]) < 2 * high):
            raise Trouble("that looks like a password box, so I do not read it")
    if any(DOTS.fullmatch(some[k][0].strip()) for k in ([n] if unit in ("word", "line") else part)):
        raise Trouble("what is there is hidden, so I left it alone")
    if unit == "word":
        inner = sorted((far((t[1], t[2], t[1] + t[3], t[2] + t[4]), x, y), t[0]) for line in lines for t in line)
        return inner[0][1]
    return text if unit == "line" else "\n".join(some[k][0] for k in sorted(part))


def hidden(top):
    """Where the password boxes of a window are. If nobody can tell, nothing of it is read."""
    try:
        a = page.client()
        found = a.ElementFromHandle(top).FindAll(4, a.CreatePropertyCondition(page.PASSWORD, True))
        return [(r.left, r.top, r.right, r.bottom) for i in range(found.Length) for r in [found.GetElement(i).CurrentBoundingRectangle]]
    except (comtypes.COMError, ValueError, OSError) as e:
        raise Trouble("I cannot tell whether there is a password in that window, so I do not read its picture") from e


def pictured(top, x, y, eyes, unit="", within=None, locked=()):
    """The same from the picture of a window. x, y, within and locked are places on the screen."""
    if any(far(b, x, y) < 3 for b in locked):
        raise Trouble("that is a password box, so I do not read it")
    if not eyes:
        raise Trouble("I cannot read pictures on this PC, so I do not know what is written there")
    try:
        image, corner, k, size = sight.capture(Bag(at=dict(window_id=top), tap=True))        # tap: always by our own means, a press is not wanted
        if min(image.shape[:2]) < 8 or image[::8, ::8].min() == image[::8, ::8].max():
            raise OSError("empty")
        lines = sight.lines_in(np.ascontiguousarray(image), eyes, size)
    except (OSError, ImportError, RuntimeError) as e:
        raise Trouble("I cannot read the picture of that window right now") from e
    into = lambda b: tuple((v - corner[i % 2]) / k for i, v in enumerate(b))
    shut = [into(b) for b in locked]
    lines = [[t for t in line if not any(far(b, t[1] + t[3] / 2, t[2] + t[4] / 2) == 0 for b in shut)] for line in lines]
    return nearest(lines, *into((x, y)), unit, size, within and into(within))


def closed(top):
    """Why nothing in this window is read, or nothing. A page is asked for its address, because the site can be the private thing."""
    return gaming.closed(top, page.address(top) or None if page.modern(top) else None)


def words(P, x, y, unit):
    """What is written at this place of the screen, and the file or folder if it is one: (text, thing). P: the Pointat that asks."""
    under = P.under(x, y)
    top = under.top or u.GetAncestor(w.HWND(u.WindowFromPoint(w.POINT(x, y)) or 0), 2)
    if not top:
        raise Trouble("there is nothing under your mouse")
    if shut := closed(top):
        raise Trouble(shut)
    if not P.allowed(top):
        raise Trouble("that is my own window")
    from pointat import DESK, FOLDERS, ROWS, SPACE, above       # it begins with this file
    leaf, kind = under.leaf, native.kind(top)
    if leaf and any(a.secret for a in above(leaf, 4)):
        raise Trouble("that is a password box, so I do not read it")
    if leaf and not unit and kind in FOLDERS | DESK:
        it = None if kind in DESK else P.win(top, None)
        some = P.desk(leaf, "copy") if kind in DESK else P.fits(leaf, it, x, y, "copy", "") if it else []
        if len(some) == 1 and some[0].role == "File":
            some[0].top, some[0].point = top, (x, y)
            return "", some[0]
    plain = bool(leaf) and leaf.role in SPACE
    if kind == "#32770" and (plain and not unit or unit in ("message", "error", "error message")) and (it := P.win(top, None)):         # a message box: all that it says, without its buttons. One with a field is a form
        rows = P.rows(it)
        said = [r["label"].strip() for r in rows if r["role"] == "Text" and (r.get("label") or "").strip()]
        if said and not any(r["role"] in ("Edit", "ComboBox") for r in rows):
            return "\n".join(said), None
    if leaf and not plain and leaf.role != "Image":
        one = P.thing(leaf, None)
        one.top, one.point = top, (x, y)
        got = P.text(one, unit if unit in ("word", "line") else "").strip()
        if DOTS.fullmatch(got) and len(got) > 3:
            raise Trouble("what is there is hidden, so I left it alone")
        if got and not (unit == "word" and " " in got or unit == "line" and "\n" in got):
            return got, None
    got = pictured(top, x, y, P.host.desktop.eyes, unit, leaf.at if leaf and leaf.role == "Image" else None, hidden(top))
    if shut := closed(top):                     # it can have gone to another page meanwhile
        raise Trouble(shut)
    if not got.strip():
        raise Trouble("I see no words under your mouse")
    return got, None


def brief(text, most=50):
    """What was copied, in a few words. A key or a card number is not said."""
    said = " ".join(text.split())
    if privacy.secret(text):
        return "it"
    return f'"{said}"' if len(said) <= most else f'"{said[:most].rsplit(" ", 1)[0]} ...", {len(said.split())} words'
