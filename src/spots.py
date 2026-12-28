"""Where on the screen is what he means? "The button at the bottom left", "the field under Email", "the icon next to the search box".

A brain that sees no picture gets the controls without their places, so it cannot know. For a request with such words, and for no other, this works out from the places
which of the controls told lie there, and gives their numbers in one line. It only tells and never picks: where several fit, all of them are named.
"""
import re

import words
from knobs import in_view

KINDS = dict(button={"Button", "SplitButton"}, icon={"Button", "SplitButton", "Image", "Hyperlink", "Icon"}, link={"Hyperlink"}, tab={"TabItem"}, menu={"MenuItem", "ComboBox"}, field={"Edit", "ComboBox", "Spinner", "Document"}, tick={"CheckBox", "RadioButton"},
             slider={"Slider"}, picture={"Image"})
SAID = dict(button="button", buttons="button", key="button", icon="icon", icons="icon", symbol="icon", x="icon", tool="icon", link="link", links="link", tab="tab", menu="menu", dropdown="menu", field="field", input="field", textbox="field", box="box",
            checkbox="tick", tickbox="tick", slider="slider", picture="picture", image="picture", photo="picture")
WAY = dict(top="top", upper="top", topmost="top", bottom="bottom", lower="bottom", left="left", leftmost="left", right="right", rightmost="right")
UP, SIDE = "top|upper|topmost|bottom|lower", "left|right|leftmost|rightmost"
THING = "|".join(SAID)
CORNER = re.compile(rf"\b(?:(?:at|in|on) the (?:very |far )?(?:(?P<a>{UP}) (?:(?:on |in |to )?(?:the )?(?P<b>{SIDE}))?|(?P<c>{SIDE}|{UP}))(?: hand)?(?: (?:corner|side|edge))?(?! (?:of|from)\b)(?! \w+ of\b)|"
                    rf"(?:the|that|this) (?:very |far )?(?:(?P<d>{UP}) (?P<e>{SIDE})|(?P<f>{UP}|{SIDE}))(?: hand)?(?: corner)? (?P<k>{THING})\b)")
BESIDE = re.compile(r"\b(?:(?:just |right |directly )?(?:(?:to|on) (?:the )?(?:far )?)?(?P<side>left|right)(?: hand)?(?: side)? of|(?:just |right |directly )?(?P<rel>next to|beside|below|underneath|beneath|under|above|over)) (?P<what>.+)")
END = r"\b(?:and|then|please|with|to|so|if|because|in the|on the|at the|which|that)\b"
ENDS = re.compile(END + ".*")
LITTLE = {"the", "a", "an", "my", "this", "that", "one", "of", "called", "named", "says", "text", "word", "label", "heading", "title", "option", "entry"}
MOVES = re.compile(r"\b(?:scroll|snap|align|turn|rotate|drag|move|resize|swipe|put|flip|dock)\b")        # there the place is where something goes to, not where it is
DOES = {"click", "press", "hit", "tap", "push", "open", "choose", "pick", "select", "tick", "untick", "check", "uncheck", "type", "write", "enter", "fill", "change", "set", "use", "play", "can", "could", "you", "please", "just", "now", "then", "go", "on", "in", "into", "to", "for", "me", "it", "and"}
PLAIN = {*LITTLE, *SAID, *DOES, "thing", "item", "control", "small", "little", "big", "sign", "file", "folder", "row", "line", "page", "song", "track", "video", "message", "mail", "email", "person", "account", "tile", "card"}
MOST = 6                    # numbers in one line: with more than that it says nothing that helps


def spot(row):
    """Its place as (left, top, right, bottom), whichever way it was read."""
    if row.get("at") and len(row["at"]) == 4:
        return tuple(row["at"])
    f = row.get("frame")
    return (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f and f["w"] > 0 and f["h"] > 0 else None


def flat(text):
    return " ".join(words.clean(str(text or "")))


def spoken(goal, names):
    """His words, without the names of controls that have a left or a top in them: "Align left" is no place. Such a name alone, "Left", is one only where he says "the left button"."""
    said = f" {flat(goal)} "
    for name in sorted({n for n in names if WAY.keys() & set(n.split())}, key=len, reverse=True):
        said = said.replace(f" {name} ", " \u00b7 ") if " " in name else re.sub(rf"(?<= the ){name}(?= button )", "\u00b7", said)
    return said.strip()


def fits(role, kind):
    return kind is None or role in (KINDS["field"] | KINDS["tick"] if kind == "box" else KINDS[kind])


def wanted(before):
    """What he calls the thing itself, from the words in front of the place: (its name, what kind it is)."""
    said = re.split(r"\b(?:and|then|in|into|on|click|press|hit|tap|push|open|choose|tick|untick)\b", before)[-1].split()
    return " ".join(w for w in said if w not in PLAIN), next((SAID[w] for w in reversed(said) if w in SAID), None)


def pool(rows, name, kind):
    """What can be meant: those of that name, if any are called that, else those of that kind. What was read from a picture is often only text, though it is a button."""
    here = [r for r in rows if r[3] != "Text" or r[4]]
    if name:
        called = [r for r in here if f" {name} " in f" {r[1]} "]
        if called:
            return called
    return [r for r in here if fits(r[3], kind)] or [r for r in here if r[4] and r[3] == "Text" and kind in (None, "button", "link", "tab", "menu")]


def corner(rows, up, side):
    """Those that lie in that part of the window: nearest to its edge first."""
    if not rows:
        return []
    every = rows[0][5]
    wide, high = max(1, every[2] - every[0]), max(1, every[3] - every[1])

    def off(r):
        x0, y0, x1, y1 = r[2]
        x = {"left": x0 - every[0], "right": every[2] - x1}.get(side, 0) / wide
        y = {"top": y0 - every[1], "bottom": every[3] - y1}.get(up, 0) / high
        return x, y
    there = sorted((r for r in rows if max(off(r)) < .34), key=lambda r: sum(off(r)))
    if not there:
        return []
    best = sum(off(there[0]))
    there = [r for r in there if sum(off(r)) <= best + .12]
    return there[:4] if up and side else there         # a whole toolbar can begin in a corner, and then its first few are meant


def upto(what, names, goal):
    """A quoted anchor has an explicit end. Otherwise prefer the longest complete label before the next instruction."""
    candidates = sorted((n for n in names if n in what and ENDS.search(n)), key=len, reverse=True)
    end = rf"(?= {END}| now$|$)"
    for q in re.finditer(r'["“]([^"”]+)["”]', goal):
        tail = flat(goal[q.start():])
        if tail and (what == tail or what.endswith(" " + tail)) and all(w in LITTLE or w in SAID for w in what.removesuffix(tail).split()):
            candidates, end = [flat(q[1])], r"(?= |$)"
            break
    for name in candidates:
        if name and (m := re.match(rf"(?P<before>(?:(?:{'|'.join(LITTLE)}|{THING}) )*?){re.escape(name)}(?: (?P<after>{THING}|label|option|entry))?{end}", what)):
            # A word *in* a name, like Link in "Link to file", says nothing about the kind of control.
            kind = SAID.get(m["after"]) or next((SAID[w] for w in reversed(m["before"].split()) if w in SAID), None)
            return m[0], name, kind
    return ENDS.sub("", what).strip(), "", None


def beside(rows, all_, way, what, called="", kind=None):
    """Those that lie on that side of what he names, the nearest on each side it can be."""
    if called:
        by = [r for r in all_ if r[1] == called and fits(r[3], kind)]
    else:
        said = what.split()
        kind = next((SAID[w] for w in reversed(said) if w in SAID), None)
        name = " ".join(w for w in said if w not in LITTLE)
        bare = " ".join(w for w in name.split() if w not in SAID)
        by = [r for r in all_ if name and r[1] == name] or [r for r in all_ if bare and r[1] == bare and fits(r[3], kind)] or [r for r in all_ if bare and f" {bare} " in f" {r[1]} " and fits(r[3], kind)] or \
             [r for r in all_ if bare and f" {bare} " in f" {r[1]} "]
    if not by or len(by) > 3:                    # which of them does he mean?
        return []
    out = []
    for b in by:
        a = b[2]
        tall, near = max(8, a[3] - a[1]), {}
        for r in rows:
            c = r[2]
            if r[0] == b[0]:
                continue
            if way == "next" and a[0] <= c[0] and c[2] <= a[2] and a[1] <= c[1] and c[3] <= a[3]:        # the cross on a tab, the eye in a password box
                near.setdefault("inside", []).append((0, r))
                continue
            level, stands = min(a[3], c[3]) - max(a[1], c[1]) > .4 * min(a[3] - a[1], c[3] - c[1]), min(a[2], c[2]) - max(a[0], c[0]) > 0
            for side, ok, gap in (("left", level, a[0] - c[2]), ("right", level, c[0] - a[2]), ("above", stands, a[1] - c[3]), ("below", stands, c[1] - a[3])):
                if ok and gap > -.3 * tall and (way == side or way == "next" and gap < (.35 * (b[5][2] - b[5][0]) if side in ("left", "right") else 2 * tall)):
                    near.setdefault(side, []).append((max(0, gap), r))
        if near.keys() & {"inside", "left", "right"} and way == "next":
            near = {k: x for k, x in near.items() if k not in ("above", "below")}
            close = min(g for x in near.values() for g, _ in x)
            near = {k: x for k, x in near.items() if min(g for g, _ in x) <= 3 * max(close, tall)}         # one far away on the other side is not next to it
        for some in near.values():
            least = min(g for g, _ in some)
            out += [r for g, r in sorted(some, key=lambda x: x[0]) if g <= least + .5 * tall]
    return list({r[0]: r for r in out}.values())


def hint(goal, window, view):
    """One line for the brain, or nothing: which of the controls lie where he says. view: the window as it is told, because what is not told there cannot be meant by a number."""
    if not re.search(rf"(?i)\b(?:{UP}|{SIDE}|next to|beside|below|under|underneath|beneath|above|over)\b", goal or ""):
        return ""
    rows = {**{r["id"]: r for r in getattr(window, "body", None) or () if "id" in r}, **(getattr(window, "painted", None) or {})} if getattr(window, "body", None) else window.rows
    told = {int(n) for n in re.findall(r'(?m)^(?:\{"id":|\[)(\d+)\b', view)}
    all_ = [(i, flat(r.get("label")), at, r["role"], bool(r.get("seen"))) for i, r in rows.items() if (at := spot(r)) and r["role"] not in ("Window", "Pane", "Group", "TitleBar", "ScrollBar", "Thumb") and (r.get("at") or in_view(r, rows))]
    if len(all_) < 2:
        return ""
    every = tuple(f(r[2][k] for r in all_) for k, f in enumerate((min, min, max, max)))
    all_ = [(*r, every) for r in all_]
    can = [r for r in all_ if r[0] in told or r[3] == "Icon"]
    said, dark = spoken(goal, {r[1] for r in all_}), lambda some: [r for r in some if r[3] == "Icon"]
    if m := BESIDE.search(said):
        way = m["side"] or dict.fromkeys(("below", "underneath", "beneath", "under"), "below").get(m["rel"]) or dict.fromkeys(("above", "over"), "above").get(m["rel"], "next")
        what, called, anchor_kind = upto(m["what"], {r[1] for r in all_}, goal)
        name, kind = wanted(said[:m.start()])
        found, words_ = beside(pool(can, name, kind), all_, way, what, called, anchor_kind), said[m.start():m.start("what")] + what
    elif (m := CORNER.search(said)) and not MOVES.search(said[:m.start()]):
        up, side = (WAY.get(next((m[k] for k in ks if m[k] in WAY and WAY[m[k]] in some), None)) for ks, some in (("acdf", ("top", "bottom")), ("bcef", ("left", "right"))))
        name, kind = wanted(said[:m.start()])
        found, words_ = corner(pool(can, name, kind or SAID.get(m["k"])), up, side), m[0]
    else:
        return ""
    unseen, found = dark(found), [r for r in found if r[3] != "Icon"]
    if not found or len(found) > MOST:
        return ""
    return f'\nBy their places, "{words_.strip()}" can be: {", ".join(str(r[0]) for r in found)}' + (", or an icon that is not listed" if unseen else "") + "."
