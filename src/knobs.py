"""Controls that do not do what they are told the first time.

In normal windows: menus and right-click menus, dates and times, number boxes, sliders, trees, lists longer than the window.
On pages: drop-downs, dates, sliders, trees, menus that open in steps, lists that load while scrolling.
Everything happens in the window itself, by messages and Windows' accessibility: no window comes to the front, the keyboard and the mouse stay where they are.
Each change is read back. What did not take raises a ValueError with the reason in plain words, and gives nothing if a control is not of a kind it knows.
"""
import contextlib
import ctypes as c
import datetime
import json
import re
import threading
import time
import unicodedata

from _ctypes import COMError                        # the window or the control went away meanwhile

import native
import words
from native import u, w

UP, DOWN, RIGHT, ENTER, ESCAPE = 38, 40, 39, 13, 27
MENUITEM, MENU, SPINNER, TREEITEM = 50011, 50009, 50016, 50024
OPEN = {"open": True, "opened": True, "expand": True, "expanded": True, "close": False, "closed": False, "collapse": False, "collapsed": False}
POPUP = "#32768"                                    # what Windows calls the window of its own menus
for f, args, back in ((u.GetMenu, [w.HWND], w.HMENU), (u.GetSubMenu, [w.HMENU, c.c_int], w.HMENU), (u.GetMenuItemCount, [w.HMENU], c.c_int), (u.GetMenuItemID, [w.HMENU, c.c_int], w.UINT),
                      (u.GetMenuState, [w.HMENU, w.UINT, w.UINT], w.UINT), (u.GetMenuStringW, [w.HMENU, w.UINT, w.LPWSTR, c.c_int, w.UINT], c.c_int), (u.GetParent, [w.HWND], w.HWND),
                      (u.PostMessageW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL), (u.ScreenToClient, [w.HWND, c.POINTER(w.POINT)], w.BOOL), (u.IsWindowVisible, [w.HWND], w.BOOL), (u.IsWindowEnabled, [w.HWND], w.BOOL)):
    f.argtypes, f.restype = args, back


def send(hwnd, message, a=0, b=0, wait=400):
    """Tell a control something and wait until it has done it."""
    out = c.c_size_t()
    if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, wait, c.byref(out)):
        raise ValueError("the window did not react")
    return out.value


SLOW = 3000                                         # what is changed makes a program work: it recalculates or draws anew before it answers. Given up earlier, it is done all the same and called a failure


def press(hwnd, code):
    send(hwnd, 0x100, code, 1, SLOW)
    send(hwnd, 0x101, code, 1 | 3 << 30, SLOW)


def text_of(hwnd):
    b = c.create_unicode_buffer(400)
    send(hwnd, 0xD, 400, c.addressof(b))
    return b.value


def flat(text):
    """A menu entry's or an option's words, without its shortcut, its underlined letter and its three dots."""
    return " ".join(re.sub(r"(?:\.{3}|\u2026)?(?: ?\t.*)?$", "", str(text or "").rstrip()).replace("&", "").split()).casefold()


# "Pin (Ctrl+Shift+P)", "Pin Ctrl+Shift+P": many programs that are made of a web page write the shortcut into the name. One key alone counts only if nobody would name a thing like that
MOD = r"(?:ctrl|control|strg|alt|altgr|option|shift|umschalt|skift|vaihto|maj|cmd|command|win|windows|super|meta)"
KEY = r"(?:\S|f\d{1,2}|enter|return|esc|escape|tab|space|spacebar|backspace|del|delete|ins|insert|home|end|pgup|pgdn|page ?(?:up|down)|(?:arrow ?)?(?:up|down|left|right)|plus|minus|entf|einfg|eingabe|leertaste|pos1|ende|suppr|entr\u00e9e)"
SHORTCUT = re.compile(rf"\s*(?:[(\[](?:(?:{MOD}\s?\+\s?)+{KEY}|f\d{{1,2}}|del|entf|suppr)[)\]]|\s(?:{MOD}\+)+{KEY})$")
# "\u4fdd\u5b58(S)": where the words have no letters, the one to press with Alt stands behind them
ALT = re.compile(r"(?<=\S)\s?[(\uff08][a-z][)\uff09]$")
unlettered = lambda name: ALT.sub("", name) if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", name) else name
bare = lambda name: name if re.search(r"(?:ctrl|control|strg)\s?\+\s?alt\s?\+\s?(?:del|entf|suppr)", name) else re.sub(r"(?:\.{3}|\u2026)$", "", unlettered(SHORTCUT.sub("", name)))       # "Send Ctrl+Alt+Del" sends just that


def one(want, names, what="here", loose=False):
    """Which of these names is meant. Loose also takes the only one that begins with the words, holds them or is one of what they are many of: right for a list of countries, never for a menu,
    where he is asked about the words that were given and not about the entry they happen to fit."""
    want, have = flat(want), [flat(n) for n in names]
    letter = lambda n: re.sub(r"(?<=[^\x00-\u052f])\s?\([a-z\d]\)$", "", n)       # in Japan, China and Korea the underlined letter stands behind the name: "\u524a\u9664(D)"
    for fits in (lambda n: n == want, lambda n: letter(bare(n)) == want, lambda n: n.startswith(want), lambda n: want in n, lambda n: words.stem(n) == words.stem(want) != [])[:5 if loose else 2]:
        hits = [i for i, n in enumerate(have) if want and n and fits(n)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise ValueError(f"{len(hits)} entries fit {want!r} {what}: " + ", ".join(names[i] for i in hits[:12]))
    if loose:                               # "Price: low to high" for "Price, low to high"
        only = lambda n: " ".join(re.sub(r"[,;:](?=\s|$)|\s[-\u2013\u2014](?=\s)", " ", n).split())        # only these: "A-" is not "A+", and "C" is not "C++"
        hits = [i for i, n in enumerate(have) if only(want) and only(n) == only(want)]
        if len(hits) == 1:
            return hits[0]
    raise ValueError(f"{want!r} is not {what}. There is: " + ", ".join(json.dumps(n, ensure_ascii=False) if "," in n else n for n in names if n)[:900])


def named(window, said, long=25):
    """What a long drop-down offers of the things he spoke of. The brain gets only the beginning of such a list, and then takes what comes closest in it."""
    out, spoken = [], " ".join(re.findall(r"\w+", said.casefold()))
    heard = {x for x in spoken.split() if len(x) > 3}
    for i, names in (getattr(window, "options", None) or {}).items():
        if len(names) > long:
            plain = [" ".join(re.findall(r"\w+", n.casefold())) for n in names]
            hits = [n for n, p in zip(names, plain) if p and (f" {p} " in f" {spoken} " or p in spoken and re.search(r"[^\x00-\u052f]", p))]        # some write without spaces
            hits = hits or [n for n, p in zip(names, plain) if heard & set(p.split())]
            if 0 < len(hits) < 9:
                out.append(f"\n{i} also offers " + ", ".join(json.dumps(n, ensure_ascii=False) for n in hits))
    return "".join(out)


def java(hwnd):
    """The part that knows Java programs, if this is one of them that can be read."""
    import java
    return java if java.ready(hwnd) else None


# ---- which window a control is ------------------------------------------------
def slider(hwnd):
    """Where it stands, and from where to where it goes. These can be below nothing, which comes back as a huge number."""
    return [c.c_int(send(hwnd, what)).value for what in (0x400, 0x401, 0x402)]


def children(hwnd):
    found = []
    u.EnumChildWindows(hwnd, native.PROC(lambda h, _: found.append(h) or True), 0)
    return found


def rect(hwnd):
    r = w.RECT()
    u.GetWindowRect(hwnd, c.byref(r))
    return r.left, r.top, r.right, r.bottom


def frame(row):
    f = row.get("frame") or {}
    return (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None


def near(a, b, by=4):
    return all(abs(p - q) <= by for p, q in zip(a, b))


def own(window, row, kind=""):
    """The control's own window, if it has one."""
    f = frame(row)
    return next((h for h in children(window.at["window_id"]) if f and kind in native.kind(h).casefold() and u.IsWindowVisible(h) and near(rect(h), f)), None)


def number_edit(window, row):
    """The edit inside a native number picker, not just text containing digits."""
    if row["role"] in ("Edit", "Spinner") and (h := own(window, row, "edit")):
        if uia()[0].ElementFromHandle(u.GetParent(h)).CurrentControlType == SPINNER:
            return h


def under(hwnd, x, y):
    """The innermost visible part of this window at a point, whatever lies over the window."""
    best, bounds, area = hwnd, None, None
    for h in children(hwnd):
        if not u.IsWindowVisible(h):
            continue
        box = left, top, right, bottom = rect(h)
        if not (left <= x < right and top <= y < bottom):
            continue
        size = (right - left) * (bottom - top)
        # A Tk canvas can fill its parent exactly. Deliver to that child,
        # preserving the original order for overlapping sibling windows.
        if area is None or size < area or (box == bounds and u.IsChild(w.HWND(best), w.HWND(h))):
            best, bounds, area = h, box, size
    return best


def tap(hwnd, x, y):
    p = w.POINT(round(x), round(y))
    u.ScreenToClient(hwnd, c.byref(p))
    at = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF
    for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
        u.PostMessageW(hwnd, message, keys, at)


def uia():
    import page                                     # it reads terppilot, and terppilot reads this
    return page.client(), page.U


def pattern(el, number, kind):
    p = el.GetCurrentPattern(number)
    return p.QueryInterface(kind) if p else None


def opener(el):
    return pattern(el, 10005, uia()[1].IUIAutomationExpandCollapsePattern)


def elements(root, kind, scope=4):
    found = root.FindAll(scope, uia()[0].CreatePropertyCondition(30003, kind))
    return [found.GetElement(i) for i in range(found.Length)]


def element(window, row):
    """The accessible object behind a row, looked for in the smallest part of the window that holds it."""
    a, f = uia()[0], frame(row)
    if not f:
        return None
    named = a.CreatePropertyCondition(30005, row.get("label") or "")
    top = window.at["window_id"]
    for h in dict.fromkeys((under(top, (f[0] + f[2]) / 2, (f[1] + f[3]) / 2), top)):
        found = a.ElementFromHandle(h).FindAll(7, named)
        for i in range(found.Length):
            b = found.GetElement(i).CurrentBoundingRectangle
            if near((b.left, b.top, b.right, b.bottom), f):
                return found.GetElement(i)
    return None


def mixed(el):
    """Is there more in this box of Firefox's than one piece of bare text, such as a link, a picture or a bold word? Given its text anew it would lose all that."""
    walk = uia()[0].RawViewWalker
    kid = walk.GetFirstChildElement(el)
    return bool(kid) and bool(kid.CurrentControlType not in (50020, 50004) or walk.GetNextSiblingElement(kid) or walk.GetFirstChildElement(kid))


def rich(window, row):
    """The same for a Firefox that is worked through the driver. No if nobody can tell."""
    try:
        el = native.kind(window.at["window_id"]) == "MozillaWindowClass" and element(window, row)
        return bool(el) and mixed(el)
    except COMError:
        return False


# ---- reading ------------------------------------------------------------------
def fix(window):
    """What the driver does not tell about a window: what a slider really stands at, and which parts of a tree are open."""
    sliders, trees = [], []
    for i, e in window.rows.items():
        (sliders if e["role"] == "Slider" else trees if e["role"] == "TreeItem" else []).append(e)
    if not sliders and not trees:
        return
    try:
        for e in sliders:
            if h := own(window, e, "trackbar"):
                at, *ends = slider(h)
                e["value"], e["range"] = str(at), ends
        if trees:
            a, U = uia()
            want = a.CreateCacheRequest()
            for p in (30001, 30005, 30070):
                want.AddProperty(p)
            for h in [h for h in children(window.at["window_id"]) if "treeview" in native.kind(h).casefold() and u.IsWindowVisible(h)]:
                found = a.ElementFromHandle(h).FindAllBuildCache(4, a.CreatePropertyCondition(30003, TREEITEM), want)
                there = {(n.CachedName, n.CachedBoundingRectangle.top): n for n in (found.GetElement(i) for i in range(found.Length))}
                for e in trees:
                    n = there.get((e.get("label"), (e.get("frame") or {}).get("y")))
                    if n and (state := n.GetCachedPropertyValue(30070)) in (0, 1):
                        e["open"], e["node"] = bool(state), n
    except (ValueError, COMError):                   # only an extra: without it the window is as readable as before
        pass


LINES = {"DataItem", "ListItem", "TreeItem"}
SLIDES = {"List", "Table", "DataGrid", "Tree"}       # these cut off what is scrolled out of them, and so does what says that it can scroll
DROPS = {"ComboBox", "Menu", "MenuBar", "MenuItem"}       # what opens from one of these lies over everything around it


def sized(e):
    return (f := e.get("frame")) and f["w"] > 0 and f["h"] > 0 and (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"])


def in_view(row, rows, sure=False):
    """Can this control be seen where it stands, or has it been scrolled out? A list can stand in a part that scrolls as well, so not only the nearest one counts. rows: the others, by number.
    sure: it is about to be pressed, so what stands in a part without a size counts as hidden."""
    a, up, done, clips = sized(row), rows.get(row.get("parent_index")), {id(row)}, False
    while a and up and id(up) not in done:
        done.add(id(up))
        # in a tree the box of a folder is often only its own line, with what is in it below. And a part without a size of its own hides nothing, as far as telling goes
        b = sized(up)
        if sure and up.get("frame") and not b and not clips:
            return False
        if b and (up["role"] in SLIDES or "scroll" in (up.get("actions") or []) or not clips) and not (up["role"] in LINES and (clips or row["role"] in LINES)):
            a, clips = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])), True
            if a[0] >= a[2] or a[1] >= a[3]:
                return False
        if up["role"] in DROPS:
            break
        up = rows.get(up.get("parent_index"))
    return bool(a)


ROW = "Row ", "Zeile ", "Fila ", "Ligne ", "Linha ", "Riga "


def line_no(e):
    """Windows Forms calls every cell of a table after its line."""
    text = e.get("label") or ""
    return any(x in text for x in ROW) and (m := re.search(rf"\b(?:{'|'.join(ROW)})(\d+)\b", text)) and m[1] or None         # it is asked of every control several times, and hardly any has such a name


def kept_rows(controls, most):
    """What of a window is kept: its first controls, all that can be seen, and the rows that are chosen. Gives them by number, and how many rows and how many other controls were left out."""
    every, keep, rows, others = {e["element_index"]: e for e in controls}, set(), 0, 0
    chosen = [i for i, e in every.items() if e.get("selected") and e["role"] in LINES][:20]         # after Ctrl+A it is all of them
    chosen, inside = set(chosen), {}
    for n, (i, e) in enumerate(every.items()):
        if n < most or i in chosen or e["role"] == "TabItem" or in_view(e, every):       # a tab can be pressed also where the row of them has no room for it
            while i in every and i not in keep:           # with all it stands in: whether it can be seen goes by that
                keep.add(i)
                i = every[i].get("parent_index")
    for i, e in every.items():
        own = e["role"] in LINES or bool(line_no(e))
        inside[i] = own or inside.get(e.get("parent_index"), False)
        if i not in keep:
            rows += own
            others += not inside[i] and bool(e.get("label")) and e["role"] not in ("Thumb", "ScrollBar")
    return {i: e for i, e in every.items() if i in keep}, rows, others


def crowd(window, most=100):
    """Which rows not to tell, which to tell first, how many are not told, and which can be seen where that is not the beginning. Parts of scroll bars and the numbers beside a table are nothing
    to anybody, and of a long table or list what he sees and the beginning are enough: every row costs reading time. What was looked for comes first, with the rest of its line."""
    skip, first, lines, groups, spans = set(), set(), set(), {}, []
    at = {i: no for i, e in window.rows.items() if (no := line_no(e))}       # once for each, because a big window has thousands of them
    for i, e in window.rows.items():
        if window.sought and window.sought in f"{e.get('label') or ''} {e.get('value') or ''}".casefold():
            first.add(i)
            lines.add(at.get(i))
    first |= {i for i, row in at.items() if row in lines}
    for i, e in window.rows.items():
        if e["role"] in ("Thumb", "ScrollBar") or e["role"] == "Header" and re.fullmatch(r"(?:Row|Zeile|Fila|Ligne|Linha|Riga) \d+|Top Left Header Cell", e.get("label") or ""):
            skip.add(i)
        elif i not in first and (i in at or e["role"] in LINES):
            up, done = e.get("parent_index"), {i}         # the list, and not the folder or the day that this one stands under
            while up not in done and (box := window.rows.get(up)) and (box["role"] in LINES | {"Group"} or line_no(box)):
                done.add(up)                    # a tree that is read while it changes can say that a part is inside of itself
                up = box.get("parent_index")
            groups.setdefault((up, "table" if i in at else e["role"]), []).append(i)
    left = set()
    for them in groups.values():
        if len(them) > most:
            seen = {i for i in them if in_view(window.rows[i], window.rows)}
            told = set(sorted(them, key=lambda i: i not in seen)[:most]) | {i for i in them if window.rows[i].get("selected")}
            left |= set(them) - told
            if seen and min(seen) != them[0]:
                spans.append(f"{min(seen)} to {max(seen)}")
    more = len(left)
    for i, e in window.rows.items():            # the cells of a row that is not told
        if e.get("parent_index") in left and i not in first and e["role"] not in LINES and i not in at:
            left.add(i)
    return skip | left, first, more + window.cut[0], spans


# ---- setting a value ------------------------------------------------------------
def digits(value):
    """A number as a program writes it, 1234.5, and what stood behind it. 3,5 is three and a half, 1,500 is fifteen hundred, and 1.234,5 and 1 234.5 are both over a thousand."""
    text = str(value).replace("\u2212", "-")
    if m := re.match(r"\s*-?\d{1,3}(?:[\s'\u2019]\d{3})+(?!\d)", text):
        text = re.sub(r"[\s'\u2019]", "", m[0]) + text[m.end():]
    m = re.fullmatch(r"\s*(-?[\d.,]*\d)[.,]*\s*(.*)", text)
    if not m:
        raise ValueError(f"{value!r} is not a number")
    said, marks = m[1], re.findall("[.,]", m[1])
    if len(set(marks)) == 2:                        # the last one is where the fraction begins
        said = said.replace("," if marks[-1] == "." else ".", "")
    elif re.fullmatch(r"-?[1-9]\d{0,2}(?:,\d{3}|(?:[.,]\d{3}){2,})", said):
        said = re.sub("[.,]", "", said)
    said = said.replace(",", ".")
    if said.count(".") > 1:
        raise ValueError(f"{value!r} is not a number")
    return said, m[2]


def number(value):
    said, after = digits(value)
    return float(said), bool(re.match(r"%|per ?cent\b", after, re.I))


EITHER = re.compile(r"\s*(-?[1-9]\d{0,2})[.,](\d{3})(?!\d|[.,]\d).*")        # one and a half with three places, or fifteen hundred: that depends on the PC


def holds(text, value):
    """Does a box that says this hold the number that was written into it?"""
    try:
        has, goal = ({number(x)[0]} | ({float(m[1] + m[2]), float(f"{m[1]}.{m[2]}")} if (m := EITHER.fullmatch(x)) and (x == text or "," not in x) else set()) for x in (text, value))
    except ValueError:                              # some step through words instead
        return False
    return bool(has & goal)


def spellings(value, had):
    """How to write a number into a box that said this before. Where a comma begins the fraction, 2.5 is taken for 25; and a box that shows no % takes none."""
    try:
        said, after = digits(value)
    except ValueError:
        return [value]
    if after.strip() not in ("", "%") or after and "%" in had or EITHER.fullmatch(value) and "," not in value:
        return [value]
    if "." not in said:
        return [said]
    mark = (m := re.search(r"\d([.,])\d{1,2}(?!\d)", had)) and m[1] or local(0xE)
    return [said.replace(".", x) for x in ((",", ".") if mark == "," else (".", ","))]


def thousandths(value, had):
    """1,250 for a box that says 0,500: it shows three places, so that is one and a quarter and not twelve hundred and fifty. Gives how it writes that number, or nothing if that is not so."""
    m, box = EITHER.fullmatch(value), re.search(rf"(?<![\d.,])0([.,])\d{{3}}(?!\d)|\d({re.escape(local(0xE) or '.')})\d{{3}}(?![\d.,])", had)
    mark = box and (box[1] or box[2])
    return f"{m[1]}{mark}{m[2]}" if m and mark and not digits(value)[1] and not ("," in value and mark == ".") else None


def put(window, row, value):
    """Set one of the controls that need more than being told. Says whether it was one."""
    if java(window.at["window_id"]):
        return False                                # set_value knows how, see java.py
    if row["role"] == "TreeItem":
        want = OPEN.get(value.strip().casefold())
        if want is None:
            raise ValueError('an item of a tree can be set to "open" or "closed"')
        p = opener(row["node"]) if row.get("node") else None
        if not p:
            raise ValueError(f"there is nothing to open under {row.get('label')!r}")
        (p.Expand if want else p.Collapse)()
        end = time.perf_counter() + 3
        while bool(p.CurrentExpandCollapseState) != want:
            if time.perf_counter() > end:
                raise ValueError(f"{row.get('label')!r} did not {'open' if want else 'close'}")
            time.sleep(.02)
        return True
    if row["role"] == "Slider" and (h := own(window, row, "trackbar")):
        _, low, high = slider(h)
        goal, share = number(value)
        goal = round(low + goal / 100 * (high - low) if share else goal)
        if not low <= goal <= high:
            raise ValueError(f"this slider goes from {low} to {high}")
        send(h, 0x405, 1, goal, SLOW)
        tall = u.GetWindowLongW(h, -16) & 2
        for what in (4 | (goal & 0xFFFF) << 16, 8):         # and tell the app, as a hand that lets go of it does
            send(u.GetParent(h), 0x115 if tall else 0x114, what, h, SLOW)
        if slider(h)[0] != goal:
            raise ValueError(f"the slider stands at {slider(h)[0]}")
        return True
    if row["role"] in ("ComboBox", "Edit", "Pane", "DatePicker", "DateTimePicker", "Custom") and (h := own(window, row, "datetimepick")):
        date(h, value)
        return True
    if h := number_edit(window, row):
        def write(text):
            r = window.hands.call("set_value", **window.at, element_token=f"{window.snapshot}:{row['element_index']}", value=text)
            if not r["ok"]:
                raise ValueError(r["text"][:240])
            send(h, 0x100, ENTER, 1, SLOW)          # sent to the box alone, so no button of the window hears it. Until then the app does not know the number
            says = text_of(h)
            return flat(says) == flat(text) or holds(says, goal), says
        had, goal = text_of(h), value
        first, *other = spellings(value, had)
        if exact := thousandths(value, had):
            first, other, goal = exact, [], exact.replace(",", ".") + "0"        # with four places nothing takes it for thousands
        took, says = write(first)
        if not took and other and (flat(says) == flat(had) or holds(says, re.sub("[.,]", "", first))):       # it was not read at all, or without its comma
            took, says = write(other[0])
            says = says if took else write(had)[1]  # a box for whole numbers: what came of that may be ten times as much
        if not took:
            raise ValueError(f"the box now says {says!r}")
        return True
    cell = window.rows.get(row.get("parent_index")) if row["role"] == "Edit" else None
    if cell and cell["role"] == "DataItem":         # the box that opens in the cell of a table. What is typed there is not kept before enter, but what the cell itself is given is
        return bool(window.hands.call("set_value", **window.at, element_token=f"{window.snapshot}:{cell['element_index']}", value=value)["ok"])
    return False


PARTS = ("y", "m", "d", "h", "mi", "s", "pm")


def local(what):
    b = c.create_unicode_buffer(100)
    c.windll.kernel32.GetLocaleInfoEx(None, what, b, 100)
    return b.value.casefold()


def months():
    if not hasattr(months, "names"):
        english = "january february march april may june july august september october november december".split()
        months.names = {n: i + 1 for i, n in enumerate(english)} | {n[:3]: i + 1 for i, n in enumerate(english)} | {"sept": 9}
        for i in range(12):
            for what in (0x38 + i, 0x44 + i, 0x10000038 + i):       # long, short, and the form it has inside a date
                months.names[local(what).strip(".")] = i + 1
        months.names.pop("", None)
        months.day_first = (lambda s: s.find("d") < s.find("m"))(local(0x1F))
        months.noon = {"am": 0, "pm": 1, "a": 0, "p": 1, local(0x28): 0, local(0x29): 1}
        months.noon.pop("", None)
        # "Tháng Mười Hai", "दिसंबर" and "μ.μ." are no single words to a pattern, so they are looked for as a whole. The longest first: the tenth month begins like the twelfth
        whole = {n: english[i - 1] for n, i in months.names.items()} | {n: ("am", "pm")[i] for n, i in months.noon.items()}
        months.odd = [(re.compile(rf"(?<!\w){re.escape(n)}(?!\w)", re.I), x) for n, x in sorted(whole.items(), key=lambda x: -len(x[0])) if not re.fullmatch(r"[^\W\d_]+|.*\d.*", n)]
    return months.names


def when(text, dot=False):
    """What a date or a time says, in parts. 3/4 is read the way this PC writes dates. dot: 14.30 is a time, as Finnish, Danish and Indonesian Windows write it."""
    names, out, spare = months(), {}, []
    for name, plain in months.odd:
        text = name.sub(f" {plain} ", text)
    if m := re.search(r"(?<![\d.])(\d{1,2})\.(\d{2})(?:\.(\d{2}))?(?![.\d])" if dot else r"(\d{1,2}):(\d{2})(?::(\d{2}))?", text):
        out.update({k: int(v) for k, v in zip(("h", "mi", "s"), m.groups()) if v})
        text = text[:m.start()] + " " + text[m.end():]
    before = None
    line = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b|(?<=\d)T(?=\s|$)", " ", text)
    if not line.isascii():
        for name in sorted((x for x in names if re.search(r"[.\u0970]", x) and not re.search(r"\d", x)), key=len, reverse=True):       # Thai "ม.ค." and Hindi "जन॰" are one word each
            line = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", lambda _: f" {next(iter(k for k, n in names.items() if n == names[name]))} ", line)
        line = "".join(x if x.isalpha() or x.isdecimal() or unicodedata.category(x)[0] == "M" else " " for x in line)         # their vowels are marks, and belong to the word
    for word in re.findall(r"\d+|[^\W\d_]+" if line.isascii() else r"\d+|[^\d\s]+", line):
        key = word.casefold()
        if word.isdigit():
            spare.append(word)
        elif key in names and "m" not in out:
            out["m"] = names[key]
        elif key in months.noon and ("h" in out or before and before.isdigit()):
            out["pm"] = months.noon[key]
            if "h" not in out:                      # "3 PM"
                out["h"] = int(spare.pop())
        before = word
    year_first = bool(spare) and len(spare[0]) == 4
    for n in [n for n in spare if len(n) == 4][:1]:
        out["y"] = int(n)
        spare.remove(n)
    spare = [int(n) for n in spare]
    if "m" not in out and len(spare) > 1:
        a, b = spare[:2]
        first = not year_first and (a > 12 or b <= 12 and (months.day_first or re.search(r"\d\.\d", text)))
        out["d"], out["m"] = (a, b) if first else (b, a)
        spare = spare[2:]
    elif "m" in out and spare:
        out["d"] = spare.pop(0)
    elif len(spare) == 1 and "y" in out:                # 2027-03, for a box that only holds a month
        out["m"] = spare.pop()
    if spare and "y" not in out and "m" in out:         # a number alone is no year
        out["y"] = spare[0]
    return out


ORDER = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split()
DAYS = {w: i + 1 for i, w in enumerate(ORDER)} | {f"{ten} {w}": n + i + 1 for ten, n in (("twenty", 20), ("thirty", 30)) for i, w in enumerate(ORDER[:9]) if n + i < 31} | {"thirtieth": 30}
SPELLED = re.compile(rf"(?i)\b(?:{'|'.join(sorted((d.replace(' ', '[ -]') for d in DAYS), key=len, reverse=True))})\b")
LOOSE = re.compile(r"(?i)\bat \d+\b(?!:| ?[ap]\b| ?[ap]\.?m\b)|\b\d+ ?o['\u2019 ]?clock\b|\b(?:half|quarter) (?:past|to)\b")       # a time that is not written out: its number would be taken for the day or the year


def century(year):
    """85 is 1985 and 35 is 2035: Windows draws the line at 50 as well, and nobody is born in 2085."""
    return year + (2000 if year < 50 else 1900) if year < 100 else year


def wish(value):
    """The date or the time he wants. Looked at before anything is touched: a wrong one must not leave half a date behind."""
    said = re.sub(r"(?i)\b(?:12(?::00)? ?)?(noon|midnight)\b", lambda m: "12:00" if m[1].lower() == "noon" else "0:00", SPELLED.sub(lambda m: str(DAYS[m[0].lower().replace("-", " ")]), value))
    want = when(said) if not LOOSE.search(said) else {}
    if "y" in want:
        want["y"] = century(want["y"])
    try:
        datetime.datetime(want.get("y", 2024), want.get("m", 1), want.get("d", 1), want.get("h", 0), want.get("mi", 0), want.get("s", 0))
    except ValueError:
        want = {}
    if not want:
        raise ValueError(f"{value!r} is not a date or a time I can read; write it like 2027-01-15 or 14:30")
    return want


def date(hwnd, value):
    """Windows' own box for a date or a time takes no text. Each of its fields goes up and down with the arrow keys, and what it shows tells which one that was."""
    want, have = wish(value), when(text_of(hwnd))
    dot = "h" in want and "h" not in have and local(0x1E) == "."
    have = when(text_of(hwnd), dot)
    if 1000 < have.get("y", 9999) < 1700:
        raise ValueError(f"this box counts the years in another calendar, it shows {text_of(hwnd)!r}")
    if have.get("y", 0) > 2400 and want.get("y", 9999) < 2400:        # Thai Windows counts from the Buddha: 2569 is 2026
        want["y"] += 543
    if not set(want) & set(have):
        raise ValueError(f"this box only holds something like {text_of(hwnd)!r}")
    if "h" in want:                                 # with or without am and pm, as the box has it
        hour = want["h"] % 12 + 12 * want["pm"] if "pm" in want else want["h"]
        want.update(dict(h=hour % 12 or 12, pm=int(hour >= 12)) if "pm" in have else dict(h=hour))
        want.setdefault("mi", 0)
        want.setdefault("s", 0)                     # half past two is not 14:30:47
    goal = {p: want.get(p, have[p]) for p in PARTS if p in have}
    if "y" in want and have.get("y", 9999) < 100:
        raise ValueError("this box does not show the full year, so I cannot check the century")
    now = lambda: when(text_of(hwnd), dot)
    for order in (PARTS, ("d", "m", "y", "h", "mi", "s", "pm")):       # the other way round when an earliest or a latest day stood in between
        for part in [p for p in order if p in goal]:
            for turn in range(2 * len(PARTS)):
                was = now()
                if was[part] == goal[part]:
                    break
                press(hwnd, UP)
                new = now()
                field = next((p for p in PARTS if new.get(p) != was.get(p)), None)
                if field == part:
                    for _ in range(min(300, abs(goal[part] - new[part]))):
                        press(hwnd, UP if goal[part] > new[part] else DOWN)
                    break
                if field:
                    press(hwnd, DOWN)
                elif turn == len(PARTS):                # nothing moves at all: it wants to be clicked first
                    r = rect(hwnd)
                    tap(hwnd, r[0] + .4 * (r[2] - r[0]), (r[1] + r[3]) / 2)
                    time.sleep(.05)
                press(hwnd, RIGHT)
        if now() == goal | {p: v for p, v in now().items() if p not in goal}:
            return
    raise ValueError(f"the box shows {text_of(hwnd)!r}; it may not allow that date")


# ---- menus ------------------------------------------------------------------------
def entries(menu):
    """What is in one of Windows' own menus: name, may it be used, the menu behind it, its number."""
    out = []
    for i in range(max(0, u.GetMenuItemCount(menu))):
        b, state = c.create_unicode_buffer(300), u.GetMenuState(menu, i, 0x400)
        u.GetMenuStringW(menu, i, b, 300, 0x400)
        deep = u.GetSubMenu(menu, i)
        out.append((b.value.partition("\t")[0], not state & 3, deep, u.GetMenuItemID(menu, i)))
    return out


def commands(hwnd, most=60):
    """All commands of a window's own menu bar, read without opening anything. A big one is told only as far as its first level."""
    bar, out = u.GetMenu(hwnd), []
    if j := java(hwnd):
        all_ = [e[0] for e in j.entries(hwnd)]
        return all_ if len(all_) <= most else [[x] for x in dict.fromkeys(p[0] for p in all_)][:most]

    def walk(menu, path, depth):
        for name, _, deep, _ in entries(menu):
            name = re.sub(r"(?:\.{3}|\u2026)$", "", name.replace("&", "")).strip()
            if name:
                out.append(path + [name])
                if deep and depth and len(out) < 2000:
                    del out[-1]
                    walk(deep, path + [name], depth - 1)
    if bar and u.IsWindow(hwnd):
        walk(bar, [], 5)
        if len(out) > most:
            out.clear()
            walk(bar, [], 1)
    return out[:most]


def ticks(hwnd, path):
    """The menu this command stands in, read without opening it: every name, and whether it carries a tick. Empty if this menu bar cannot be read like that."""
    menu, out = u.GetMenu(hwnd), {}
    try:
        send(hwnd, 0x116, menu) if menu else None       # apps set their ticks when a menu is about to open
        for name in path:
            out, there = {}, entries(menu) if menu else []
            i = one(name, [x[0] for x in there])
            out = {flat(x[0]): bool(u.GetMenuState(menu, n, 0x400) & 8) for n, x in enumerate(there) if x[0] and not x[2]}
            menu = there[i][2]
            send(hwnd, 0x117, menu, i) if menu else None
    except ValueError:                              # no such name, or the window does not react
        return {}
    return {} if menu else out


def ticked(menu, i):
    """Does this entry of an open menu have a check mark, or the dot of one that was chosen from several?"""
    if isinstance(menu, int):                       # one of Windows' own
        return (state := u.GetMenuState(menu, i, 0x400)) not in (-1, 0xFFFFFFFF) and state & 8 > 0
    try:
        p = pattern(menu, 10018, uia()[1].IUIAutomationLegacyIAccessiblePattern)
        return bool(p and p.CurrentState & 0x10)
    except COMError:
        return False


def bar(hwnd, path, window=None, check=lambda: None):
    """A command of the window's own menu bar, given to it directly: the menu never opens. Gives nothing if this bar does not work that way."""
    menu, info = u.GetMenu(hwnd), (w.DWORD * 10)(40, 0x10)
    if not menu or u.GetMenuItemCount(menu) < 1 or u.GetMenuInfo(w.HMENU(menu), info) and info[2] & 0x08000000:
        return None
    send(hwnd, 0x116, menu, 0, SLOW)                # apps bring their menus up to date when they are about to open
    for n, name in enumerate(path):
        there = entries(menu)
        if not any(x[0] for x in there):
            return None                             # it paints its own words
        i = one(name, [x[0] for x in there], f"in the menu {' > '.join(path[:n])}".rstrip() if n else "in the menu bar")
        _, usable, deep, number_ = there[i]
        if not usable:
            raise ValueError(f"{' > '.join(path[:n + 1])} is greyed out right now")
        if not deep:
            if n < len(path) - 1:
                raise ValueError(f"{name!r} has no menu behind it")
            check()
            if not u.PostMessageW(hwnd, 0x111, number_, 0):
                raise ValueError(f"{name!r} could not be picked in this menu")
            return []
        menu = deep
        send(hwnd, 0x117, menu, i, SLOW)
    if window:
        window.ticks = {re.sub(r"(?:\.{3}|\u2026)$", "", x[0].replace("&", "")) for k, x in enumerate(entries(menu)) if ticked(menu, k)}
    return [path + [re.sub(r"(?:\.{3}|\u2026)$", "", x[0].replace("&", ""))] for x in entries(menu) if x[0]]


def tops(pid):
    found = []

    def visit(h, _):
        q = w.DWORD()
        u.GetWindowThreadProcessId(h, c.byref(q))
        if q.value == pid and u.IsWindowVisible(h):
            found.append(h)
        return True
    u.EnumWindows(native.PROC(visit), 0)
    return found


def menu(window, path, row=None, check=lambda: None):
    """Choose from the menu bar, or from the menu that belongs to a control. Gives [] when it is done, the names when the path only led to another menu,
    and nothing when this has to be done the old way, with the window in front.
    In window.ticks: which entries of the menu that was opened have a check mark. In window.had: whether the one that was chosen had one before."""
    window.ticks, window.had = set(), None
    top = window.at["window_id"]
    if row and "element_index" not in row:
        raise ValueError("this window tells nothing about its controls, so there is no menu of one")
    if not u.IsWindowEnabled(top) and u.IsWindow(top):      # a command given to it directly would still be carried out, behind the dialog
        raise ValueError("a dialog of this program is open and has to be answered first")
    if j := java(top):
        if row:
            raise ValueError("the right-click menus of a Java program cannot be opened from the background")
        return j.menu(top, path)
    if row is None and (done := bar(top, path, window, check)) is not None:
        return done
    before, shown = tops(window.at["pid"]), []
    opened = None

    def state_of(pattern):
        with contextlib.suppress(COMError):
            return pattern.CurrentExpandCollapseState

    def late_popup():
        """Stop can arrive after a right click, before the menu is visible.
        Only dismiss a single new, native menu of this exact window."""
        from chords import Focus
        pid = w.DWORD()
        thread = u.GetWindowThreadProcessId(top, c.byref(pid))
        if not thread or pid.value != window.at["pid"]:
            return None
        candidates = [h for h in tops(pid.value) if h not in before and native.kind(h) == POPUP
                      and u.GetWindowThreadProcessId(h, None) == thread]
        if len(candidates) != 1:
            return None
        info = Focus(c.sizeof(Focus))
        if not u.GetGUIThreadInfo(thread, c.byref(info)) or not info.flags & 4:  # GUI_INMENUMODE
            return None
        if (info.menu or info.active) != top:
            return None
        h = candidates[0]
        if (u.GetWindowThreadProcessId(h, c.byref(pid)) == thread and pid.value == window.at["pid"]
                and native.kind(h) == POPUP and u.GetWindowThreadProcessId(top, None) == thread):
            return h

    def popped(wait=3):
        """The menu that just came up: its window, and what is in it. On a slow PC that takes a while, and one that came after nobody waited any more would stay open."""
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            try:
                check()
            except BaseException:
                if not shown:                   # leave() already owns the open menus
                    with contextlib.suppress(Exception):   # never mask Stop with a cleanup error
                        # A WinForms dropdown and its shadow have no owner HWND.
                        # Ask only the exact menu we expanded, never scan other windows on Stop.
                        if opened is not None and state_of(opened) == 1:
                            opened.Collapse()
                        elif late := until(late_popup, .25):
                            shown.append(late)
                raise
            for h in tops(window.at["pid"]):
                if h in before:
                    continue
                try:
                    if native.kind(h) == POPUP:
                        menu_handle = send(h, 0x1E1)
                        got = entries(menu_handle)
                    else:
                        menu_handle = None
                        got = [(e.CurrentName or "", bool(e.CurrentIsEnabled), e) for e in elements(uia()[0].ElementFromHandle(h), MENUITEM)]
                except (ValueError, COMError):      # a tip that went away again, or it is not drawn yet
                    continue
                if got:
                    before.append(h)
                    shown.append(h)
                    return h, menu_handle, got
            time.sleep(.015)
        return None, None, []

    def leave():
        # One Escape per menu. On a slow menu a queue of them can reach its owner.
        while shown:
            h = shown.pop()
            if u.IsWindowVisible(h):
                u.PostMessageW(h, 0x100, ESCAPE, 1)
                if not until(lambda: not u.IsWindowVisible(h), .4):
                    shown.clear()
                    return False
        return True
    f = frame(row) if row else None
    if row is None:
        items = [r for r in window.rows.values() if r["role"] == "MenuItem"]
        first = [r for r in items if flat(r.get("label")) == flat(path[0])]
        el = element(window, first[0]) if len(first) == 1 else None
        if not el or not (expand := opener(el)):
            return None
        if state_of(expand) == 0:               # don't close one that was already open
            opened = expand
        check()
        expand.Expand()
        left, said = path[1:], path[:1]
    else:
        if row["role"] in ("Button", "SplitButton") and "expand" in (row.get("actions") or []):       # the arrow is at its right end. Asking a split button to open can press it instead
            x, y = f[2] - 6, (f[1] + f[3]) / 2
            target = under(top, x, y)
            check()
            tap(target, x, y)
        else:
            check()
            r = window.hands.call("right_click", **window.at, element_token=f"{window.snapshot}:{row['element_index']}")
            if not r["ok"]:
                raise ValueError(r["text"][:240])
        left, said = list(path), []
    try:
        while True:
            h, m, got = popped(.8 if row is None and len(said) == 1 else 3)        # the first from a bar: there is another way for those
            if not got:
                if row is None and len(said) == 1:
                    return None
                raise ValueError(f"no menu came up for {(row or {}).get('label') or said[-1]!r}")
            if not left:
                window.ticks = {x[0] for k, x in enumerate(got) if ticked(m or x[2], k)}
                if not leave():
                    raise ValueError("the menu is still open")
                return [said + [x[0]] for x in got if x[0]]
            name = left.pop(0)
            i = one(name, [x[0] for x in got], "in this menu")
            said.append(got[i][0])
            if not got[i][1]:
                raise ValueError(f"{got[i][0]!r} is greyed out right now")
            check()
            deep = got[i][2] if m else opener(got[i][2])
            if left and not deep:                  # don't run a command while looking for its submenu
                raise ValueError(f"{said[-1]!r} has no menu behind it")
            if m:                                  # it listens to the keys its program gets, whichever window is in front
                if send(h, 0x1E1) != m:
                    raise ValueError("the menu changed before that could be chosen")
                had = ticked(m, i)
                check()
                send(h, 0x1E5, i)
                lit = lambda: next((k for k in range(len(got)) if (state := u.GetMenuState(m, k, 0x400)) not in (-1, 0xFFFFFFFF) and state & 0x80), None)
                for _ in got:                       # one key at a time, and seen: a second one still on its way would move on from the right entry just before the enter
                    if (at := lit()) == i:
                        break
                    check()
                    u.PostMessageW(h, 0x100, DOWN, 1)
                    if not until(lambda: lit() != at, 1.5):
                        break
                    check()
                check()
                if lit() != i:
                    raise ValueError(f"{got[i][0]!r} could not be picked in this menu")
                # Require the same handle, command IDs, names and availability.
                # Only one Enter or Right may be queued for this choice.
                if send(h, 0x1E1) != m or entries(m) != got or lit() != i:
                    raise ValueError("the menu changed before that could be chosen")
                if not u.PostMessageW(h, 0x100, RIGHT if deep else ENTER, 1):
                    raise ValueError("the menu did not take the key")
            else:
                el = got[i][2]
                had = None if deep else ticked(el, i)
                if el.CurrentName != got[i][0] or not el.CurrentIsEnabled:
                    raise ValueError(f"{got[i][0]!r} changed while the menu was open")
                check()
                if deep:
                    deep.Expand()
                elif not pointed(h, el, check):
                    check()
                    invoke(el)
            if not deep:
                window.had = had
                return []
    except BaseException:
        leave()
        raise


def pointed(menu, el, check=lambda: None):
    """Choose it in a WinForms menu the way the mouse does. Asked through accessibility, such a program hangs in the question until a dialog that this opens is closed again,
    and nobody can read or press anything in that dialog. Says whether this was such a menu."""
    if "WindowsForms" not in native.kind(menu):
        return False
    b, r, own = el.CurrentBoundingRectangle, w.RECT(), w.RECT()
    u.GetWindowRect(menu, c.byref(r))
    u.GetClientRect(menu, c.byref(own))
    if not (r.left <= b.left < b.right <= r.right and r.top <= b.top < b.bottom <= r.bottom and r.bottom - r.top - own.bottom < 9):       # further down in a long menu, or measured in other units: the press would hit another entry
        return False
    check()
    tap(menu, (b.left + b.right) / 2, (b.top + b.bottom) / 2)
    if not until(lambda: not u.IsWindowVisible(menu), 1.5):
        raise ValueError("the menu stayed open after that was chosen. Look whether it was done before you try it again")
    return True


def invoke(el):
    """Press it. If that opens a dialog, the app answers only when the dialog is closed again, so nobody waits for the answer."""
    bad = []

    def go():
        try:
            pattern(el, 10000, uia()[1].IUIAutomationInvokePattern).Invoke()
        except Exception as e:
            bad.append(e)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(.6)
    if bad:
        raise ValueError(f"it did not take the press ({bad[0]!r})"[:200])


# ---- going to something further down ----------------------------------------------------
def seek(window, words, check=lambda: None, wait=25):
    """Go on in this window until the words show. Lists tell what is in them before it can be seen; tables only when it can."""
    want = " ".join(words.split()).casefold()
    last, end = None, time.perf_counter() + wait
    while time.perf_counter() < end:
        check()
        r = window.hands.call("get_window_state", **window.at, include_screenshot=False, tree_format="elements", query=words, max_elements=60, timeout_ms=3000)
        window.snapshot = r["data"].get("snapshot_id", window.snapshot)
        hits = [e for e in r["data"].get("elements", []) if want in f"{e.get('label') or ''} {e.get('value') or ''}".casefold()]
        if hits:
            window.sought, window.most = want, 5000         # from now on it is read as far as that
            el = element(window, hits[0])
            p = pattern(el, 10017, uia()[1].IUIAutomationScrollItemPattern) if el else None
            if p:
                p.ScrollIntoView()
            return
        window.read()
        mark = [(e.get("label"), e.get("value")) for e in window.rows.values()]
        if mark == last:
            break
        last = mark
        spots = [i for i, e in window.rows.items() if "scroll" in (e.get("actions") or [])]
        window.hands.call("scroll", **window.at, direction="down", amount=1, by="page", **(dict(element_token=f"{window.snapshot}:{spots[0]}") if spots else {}))
        time.sleep(.05)
    if native.kind(window.at["window_id"]) == "MozillaWindowClass":       # it tells of the whole page at once, so that nothing new came is no sign of its end
        raise ValueError(f"{words!r} is not in what Firefox holds of this page right now. If it loads more further down, scroll down and look again")
    raise ValueError(f"I went down {'to the end' if time.perf_counter() < end else 'for a while'} and did not see {words!r}")


def scroller(window, id=None):
    """The part of the window that scrolls and can be asked to: the smallest one around this control, or else the largest. Nothing where the window does not tell,
    and nothing if the largest is only a small list at the side: some tables do not say that they scroll, and he may mean one of those."""
    f, size = frame(window.rows.get(id) or {}), lambda b: (b[2] - b[0]) * (b[3] - b[1])
    may = [(size(b), n, r) for n, r in enumerate(window.rows.values()) if (b := frame(r)) and "scroll" in (r.get("actions") or []) and
           (b[0] <= f[0] and b[1] <= f[1] and b[2] >= f[2] and b[3] >= f[3] if f else size(b) >= size(rect(window.at["window_id"])) / 3)]
    for *_, r in sorted(may, key=lambda x: x[:2], reverse=not f):       # the likeliest first, because looking one up takes a while in a long list
        try:
            el = element(window, r)
            p = el and pattern(el, 10004, uia()[1].IUIAutomationScrollPattern)
            if p and p.CurrentVerticallyScrollable:
                return p
        except COMError:
            continue
    return None


def scroll(part, way):
    """Most of one screen, or all the way, and it is seen to move."""
    was, seen = part.CurrentVerticalScrollPercent, part.CurrentVerticalViewSize
    page = 85 * seen / max(.5, 100 - seen)
    part.SetScrollPercent(-1, dict(top=0, bottom=100, up=max(0, was - page)).get(way, min(100, was + page)))
    over = was <= .1 if way in ("up", "top") else was >= 99.9        # not there yet: then a slow PC only shows it later
    if not until(lambda: part.CurrentVerticalScrollPercent != was, .6 if over else 2.5):
        raise ValueError("it does not scroll any further that way")


# ---- pages ------------------------------------------------------------------------------
def spot(r):
    """Where a tree item's own words are. Its box also holds everything that is open under it, so the middle of that is another item."""
    a, U = uia()
    text, inner = (r["el"].FindFirst(4, x) for x in (a.CreateAndCondition(a.CreatePropertyCondition(30003, 50020), a.CreatePropertyCondition(30005, r["label"])),
                                                     a.CreatePropertyCondition(30003, TREEITEM)))
    b = (text or r["el"]).CurrentBoundingRectangle
    if inner and not text:
        return b.left + min(40, (b.right - b.left) // 2), b.top + min(14, (b.bottom - b.top) // 2)
    return (b.left + b.right) // 2, (b.top + b.bottom) // 2


def until(test, wait):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end:
        time.sleep(.025)
    return ok


def page_put(page, r, value):
    """Set one of the controls of a page that need more than typing. Says whether it was one."""
    role = r["role"]
    if role == "TreeItem":
        return unfold(page, r, value)
    if role == "Slider":
        return turn(page, r, value)
    if role == "ComboBox":                          # what a search box suggests is a press that already goes there, so it is only typed into
        from pilot import SEARCHY
        return not SEARCHY.search(f"{r['label']} {r['hint']}") and choose(page, r, value)
    if role in ("Edit", "Spinner") and (fields := parts_of(page, r)):
        return fill(page, r, fields, value)
    return False


def unfold(page, r, value):
    want, p = OPEN.get(value.strip().casefold()), opener(r["el"])
    if want is None or not p or p.CurrentExpandCollapseState == 3:
        raise ValueError(f"there is nothing to open under {r['label']!r}" if want is not None else 'an item of a tree can be set to "open" or "closed"')
    right = lambda: bool(p.CurrentExpandCollapseState) == want
    x, y = page.point(r)
    b = r["el"].CurrentBoundingRectangle
    for way in (p.Expand if want else p.Collapse, lambda: page.tap(max(b.left + 6, x - 30), y) if x - 30 < b.left + 6 else page.tap(b.left + 6, y),
                lambda: (page.tap(x, y), time.sleep(.05), None if right() else page.key("right" if want else "left"))):
        if right():
            break
        way()
        until(right, .35)
    if not right():
        raise ValueError(f"{r['label']!r} did not {'open' if want else 'close'}")
    return True


def turn(page, r, value):
    """A slider, told in its own units or in percent. One that a page has drawn itself is pressed near the place and then moved with the arrow keys."""
    q = pattern(r["el"], 10003, uia()[1].IUIAutomationRangeValuePattern)
    low, high = (q.CurrentMinimum, q.CurrentMaximum) if q else (0, 0)
    if high <= low:
        return False
    goal, share = number(value)
    goal = low + goal / 100 * (high - low) if share else goal
    if not low <= goal <= high:
        raise ValueError(f"this slider goes from {low:g} to {high:g}")
    tick = max(0, q.CurrentSmallChange or 0)        # some say "not a number"
    there = lambda: abs(q.CurrentValue - goal) <= tick / 2 + 1e-9
    over = page.had_stop()
    def check():
        if not over and page.quit():
            raise ValueError("moving the slider was stopped")
    def stay():
        if not r["el"].CurrentHasKeyboardFocus:
            raise ValueError("the slider no longer has the keyboard")
        check()
    check()
    try:
        q.SetValue(goal)
    except COMError:
        pass
    if not until(there, .15):
        check()
        page.point(r)                               # brings it into view
        b, far = r["el"].CurrentBoundingRectangle, (goal - low) / (high - low)
        flat_ = b.right - b.left >= b.bottom - b.top
        if there():                                # the first request took effect while it came into view
            return True
        check()
        page.tap(round(b.left + far * (b.right - b.left - 1)) if flat_ else (b.left + b.right) // 2, (b.top + b.bottom) // 2 if flat_ else round(b.bottom - 1 - far * (b.bottom - b.top - 1)))
        time.sleep(.08)
        for _ in range(4):
            left, was = goal - q.CurrentValue, q.CurrentValue
            if abs(left) <= tick / 2 + 1e-9:
                break
            page.key("right" if left > 0 else "left", stay=stay)       # one press shows how far a press goes, then the rest at once
            until(lambda: q.CurrentValue != was, .25)
            step = abs(q.CurrentValue - was)
            if not step:
                break
            tick = tick or step                     # if the tap was nearer, one step back takes it there again
            for _ in range(min(400, round(abs(goal - q.CurrentValue) / step))):
                if there():
                    break
                page.key("right" if goal > q.CurrentValue else "left", stay=stay)
                time.sleep(.004)
            until(there, .3)
    if not there():
        raise ValueError(f"the slider stands at {q.CurrentValue:g}, not {goal:g}")
    return True


def inside(el, box):
    a = uia()[0]
    for _ in range(5):
        if not el or a.CompareElements(el, box):
            break
        el = a.RawViewWalker.GetParentElement(el)
    return bool(el) and bool(a.CompareElements(el, box))


def choose(page, r, value):
    """A drop-down: the browser's own, or one the page has made, with or without typing."""
    a, U = uia()
    typed = bool(r["el"].GetCurrentPattern(10014))
    said = lambda: flat(page.value_of(r)) == flat(value) and bool(flat(value))
    p = opener(r["el"])
    opened = lambda: bool(p) and p.CurrentExpandCollapseState == 1

    def shut():
        if opened():
            try:
                p.Collapse()
            except COMError:                        # it has closed by itself in the meantime, and Firefox calls that a mistake
                pass
            if not until(lambda: not opened(), .25):
                page.tap(*page.point(r))            # one that the page has made may only listen to a press
                until(lambda: not opened(), .4)
    if not typed:
        shut()                                      # an open one cannot be opened, and what is new in it could not be told
    had = {x["id"] for x in page.steady().body}
    parts = lambda text: {flat(x) for x in re.split("[,;]", text)} - {""}
    before = parts(page.value_of(r))
    if typed:                                       # typing narrows the list down, and what counts for the page is the entry that is picked
        page.set(dict(r, role="Edit"), value)
        if (new := getattr(page, "swapped", {}).get(r["id"])) in page.rows:        # the page put another box in its place
            r = page.rows[new]
            p = opener(r["el"])
    elif said():
        return True
    else:
        p.Expand() if p and not opened() else page.tap(*page.point(r))

    def options():
        kids = elements(r["el"], 50007) or ([] if typed or not opened() else page.dropped())
        return [(e.CurrentName or "", e) for e in kids] if kids else [(x["label"], x) for x in page.steady().body if x["id"] not in had and x["role"] in ("ListItem", "MenuItem", "TreeItem", "RadioButton")]
    got, end = [], time.perf_counter() + (.7 if typed else 1.2)
    while time.perf_counter() < end:                # a long list comes in pieces: it is there when two looks agree
        try:
            last, got = got, options()
        except COMError:                            # it is being drawn right now
            last, got = got, []
        if got and [g[0] for g in got] == [g[0] for g in last] and (not typed or any(flat(g[0]) == flat(value) for g in got) or all(flat(value) in flat(g[0]) for g in got)):        # typed: until the answer from its server is there, the list shows what it had before. One where every entry has these words in it is the answer
            break
        time.sleep(.025)
    names = {flat(g[0]) for g in got}
    if typed:
        got = [g for g in got if flat(g[0]) == flat(value)]
        if not got:
            return True                             # no such entry: what was typed stands there, and the page may take that too
        i = 0
    else:
        try:
            if not got:
                raise ValueError(f"the list of {r['label']!r} did not open")
            i = one(value, [g[0] for g in got], "one of the options", loose=True)
            from outside import FIRM
            from pilot import risky                # he was asked about the words that were given, so they must be all of it
            if flat(got[i][0]) != flat(value) and (risky(got[i][0]) or FIRM.search(got[i][0])):
                raise ValueError(f"write the whole name of the option: {got[i][0]!r}")
        except ValueError:
            with contextlib.suppress(Exception):    # which one was not there is what he should hear
                page.key("escape")
            until(lambda: not opened(), .2)
            shut()                                  # not every page listens to Escape
            raise
    name, hit = got[i]
    if isinstance(hit, dict) and inside(hit["el"], r["el"]):        # the browser's own list, which was a moment late. It lies in a window of its own: a press there would go through it to what is under it, "Save" for one
        hit = hit["el"]
    if not typed and isinstance(hit, dict) and hit.get("selected") and flat(name) in before and before <= names:
        page.key("escape")                          # one that takes several things has it already, and a press would take it out again
        until(lambda: not opened(), .2)
        shut()
        return True
    if isinstance(hit, dict):
        if hit["id"] not in page.steady().rows:     # the page has drawn its list anew
            hit = next((x for x in page.body if x["id"] not in had and x["label"] == name), hit)
        page.tap(*page.point(hit))
    else:
        pick = not page.fox and pattern(hit, 10010, U.IUIAutomationSelectionItemPattern)        # in Firefox that only marks it
        pick.Select() if pick else invoke(hit)
    done = lambda: flat(name) in (flat(page.value_of(r)), flat(r["el"].CurrentName)) or flat(name) in flat(r["el"].CurrentName)

    def among():
        """One that takes several things says "Red, Blue", or empties itself and puts what was chosen beside it as a small button."""
        now = page.value_of(r)
        if flat(now):
            return flat(now) not in names and flat(name) in parts(now) <= names | before        # "Paris, Texas" is one place, and another one than Paris
        body = page.steady().body
        lists = [x["at"] for x in body if x["role"] in ("ListItem", "MenuItem", "TreeItem", "RadioButton")]
        within = lambda a, b: a[0] >= b[0] - 3 and a[1] >= b[1] - 3 and a[2] <= b[2] + 3 and a[3] <= b[3] + 3
        return typed and any(x["id"] not in had and x["role"] in ("Text", "Button") and flat(x["label"]) == flat(name) and not any(within(x["at"], b) for b in lists) for x in body)
    if not until(lambda: done() or among(), 1):
        raise ValueError(f"{r['label']!r} shows {page.value_of(r)!r}, not {name!r}")
    if not isinstance(hit, dict):
        shut()
    return True


def parts_of(page, r, spins=None):
    """The fields of a date or time box, from left to right: what each one is, and its row. spins: the fields of the whole page, where somebody has them already."""
    y, row = (r["at"][1] + r["at"][3]) / 2, []
    for x in page.body if spins is None else spins:
        if x["role"] == "Spinner" and x["at"][1] <= y <= x["at"][3] and (r["role"] == "Spinner" or r["at"][0] <= x["at"][0] <= r["at"][2]):
            row.append(x)
    row.sort(key=lambda x: x["at"][0])
    groups = [[]]                                   # two boxes can stand side by side
    for x in row:
        if groups[-1] and x["at"][0] - groups[-1][-1]["at"][2] > 16 * native.zoom(page.at["window_id"]):
            groups.append([])
        groups[-1].append(x)
    row = next((g for g in groups if r["role"] == "Edit" or any(x["id"] == r["id"] for x in g)), [])
    out, tops_ = [(x["part"], x) for x in row if "part" in x], []
    for x in [] if out else row:
        q = pattern(x["el"], 10003, uia()[1].IUIAutomationRangeValuePattern)
        tops_.append(q.CurrentMaximum if q else 0)
    for n, (x, most) in enumerate(zip(row, tops_)):
        after = tops_[n + 1] if n + 1 < len(tops_) else 0
        kind = ("y" if most >= 1000 else "mi" if most == 59 and "mi" not in dict(out) else "s" if most == 59 else "h" if after == 59 and most in (11, 12, 23, 24) else
                "m" if most == 12 else "d" if 28 <= most <= 31 else "pm" if most <= 2 else "")
        out.append((kind, x))
    kinds = [k for k, _ in out]
    return out if len(out) > 1 and all(kinds) and len(set(kinds)) == len(kinds) else []


MORNING = re.compile(r"a|오전|上午|午前|ص|π|पूर्व", re.I)        # AM, where the clock has twelve hours


def field(page, x):
    """The number in one field of such a box, also where it is written as December or in another language: AM is 1 and PM is 2. None while it is empty."""
    if "part" in x:                                 # Firefox gives no numbers, only what stands there
        now = page.value_of(x)
        return (1 if MORNING.match(now) else 2) if x["part"] == "pm" and re.search(r"\w", now) else int(now) if now.isdecimal() else None
    q = page.value_of(x) != "0" and pattern(x["el"], 10003, uia()[1].IUIAutomationRangeValuePattern)       # a filled one shows 00
    return int(q.CurrentValue) if q else None


def says(page, r, spins=None):
    """What the browser's own box for a date or a time holds, or None if it is no such box. The box itself goes on saying what it held when the page came up; only its fields know."""
    if r["role"] != "Edit" or not (fields := parts_of(page, r, spins)):
        return None
    n = {k: field(page, x) for k, x in fields}
    if None in n.values():
        return ""
    if "pm" in n and "h" in n:
        n["h"] = n["h"] % 12 + 12 * (n["pm"] - 1)
    day = "-".join(f"{n[k]:0{size}d}" for k, size in (("y", 4), ("m", 2), ("d", 2)) if k in n)
    return "T".join(x for x in (day, ":".join(f"{n[k]:02d}" for k in ("h", "mi", "s") if k in n)) if x)


def into(page, x):
    """Press on one field of a date. In Firefox a press can be lost, and the digits would go into what he is writing."""
    if page.fox:
        if not page.aim(x, page.point(x)):
            raise ValueError(f"{x['label']!r} did not take the cursor")
        return
    page.tap(*page.point(x))
    time.sleep(.05)


def fill(page, r, fields, value):
    """Type a date or a time into the browser's own box, one field after the other. Nothing at all empties it."""
    if not value.strip():
        for _, x in [f for f in fields if f[1]["id"] == r["id"]] or fields:        # one field, or the whole box
            into(page, x)
            page.key("backspace")
            if not until(lambda: field(page, x) is None, .5):
                raise ValueError(f"{x['label']!r} cannot be emptied")
        return True
    mine = next((k for k, x in fields if x["id"] == r["id"]), None)
    if mine and re.fullmatch(r"\s*(?:\d+|[apAP]\.?[mM]\.?)\s*", value):        # only this one field
        want = {mine: when("1 " + value)["pm"] if mine == "pm" else century(int(value)) if mine == "y" else int(value)}
    else:
        want = wish(value)
        have = {k for k, _ in fields}
        if not set(want) & have:
            raise ValueError("this box holds a time" if "h" in have else "this box holds a date")
        if "h" in want and "h" in have:
            hour = want["h"] % 12 + 12 * want["pm"] if "pm" in want else want["h"]
            want.update(dict(h=hour % 12 or 12, pm=int(hour >= 12)) if "pm" in have else dict(h=hour))
            want.setdefault("mi", 0)
            want.setdefault("s", 0)                 # left empty, the whole box would count as empty
    for kind, x in fields:
        if kind not in want:
            continue
        goal = want[kind] + (kind == "pm")
        right = lambda: field(page, x) == goal
        if not right():
            into(page, x)
            page.key("up") if kind == "pm" else page.digits(f"{goal:0{4 if kind == 'y' else 2}d}")       # no letter means PM in every language, but there are only two
            if not until(right, .5) and not (kind == "pm" and (page.key("up"), until(right, .5))[1]):
                raise ValueError(f"{x['label']!r} shows {page.value_of(x)!r}, not {'PM' if goal == 2 else 'AM' if kind == 'pm' else goal}")
    return True


def clear_view(page, x, y):
    """A bubble that came up under the mouse can lie over the next button and take the press. Move away first, and it goes. Says whether there was one."""
    def over():
        return any(b.left <= x < b.right and b.top <= y < b.bottom for b in (e.CurrentBoundingRectangle for e in elements(page.doc, 50022)))
    if not page.doc or not over():
        return False
    b = page.doc.CurrentBoundingRectangle
    page.hover(b.right - 30, b.bottom - 8)
    return until(lambda: not over(), .4)


PICK = ("MenuItem", "ListItem", "Button", "Hyperlink", "RadioButton", "CheckBox")


def page_menu(page, path, r, check=lambda: None):
    """Open the menu of something on a page, a right-click menu or the one behind a button, and choose from it, one step into the next."""
    had, before = {x["id"] for x in page.steady().body}, tops(page.at["pid"])
    x, y = page.point(r)

    def popped(wait):
        last, end = None, time.perf_counter() + wait
        while time.perf_counter() < end:
            check()
            rows = [x for x in page.steady().body if x["id"] not in had and x["role"] in PICK and x["label"]]
            rows = [x for x in rows if x["role"] == "MenuItem"] or rows
            if rows and [x["id"] for x in rows] == last:
                had.update(last)
                return [(x["label"], x["enabled"], x) for x in rows]
            last = [x["id"] for x in rows]
            for h in [] if rows else tops(page.at["pid"]):         # the browser's own menu is a window of its own
                try:
                    if h not in before and (items := elements(uia()[0].ElementFromHandle(h), MENUITEM)):
                        got = [(re.sub(r" (?:(?:Ctrl|Strg|Alt|Shift|Umschalt(?:taste)?|Maj|May\u00fas|Maiusc)\s?\+\s?\S.*|F\d+)$", "", e.CurrentName or ""), bool(e.CurrentIsEnabled), e) for e in items]
                        before.append(h)
                        return got
                except COMError:                    # a tip that went away again
                    continue
            time.sleep(.025)
        return []
    button = opener(r["el"]) if r["role"] in ("Button", "SplitButton", "MenuItem", "Hyperlink") else None
    if button:
        page.tap(x, y)
    else:
        page.hover(x, y)
        p = w.POINT(x, y)
        u.ScreenToClient(page.at["window_id"], c.byref(p))
        for message, keys in ((0x204, 2), (0x205, 0)):
            u.PostMessageW(page.at["window_id"], message, keys, (p.y & 0xFFFF) << 16 | p.x & 0xFFFF)
            native.FED.pop(page.at["window_id"], None)
            time.sleep(.012)
    try:
        got = popped(1.2)
        if not got and button and not button.CurrentExpandCollapseState:
            page.tap(x, y)                          # a page that is busy can miss the first press; this one says it is still closed
            got = popped(1.2)
        for n, name in enumerate(path):
            if not got:
                raise ValueError(f"no menu came up for {(path[n - 1] if n else r['label'])!r}")
            label, usable, hit = got[one(name, [g[0] for g in got], "in this menu")]
            if not usable:
                raise ValueError(f"{label!r} is greyed out right now")
            check()
            if n == len(path) - 1:
                page.tap(*page.point(hit)) if isinstance(hit, dict) else invoke(hit)
            elif isinstance(hit, dict):
                page.hover(*page.point(hit))
                got = popped(.45)
                if not got:                         # this one opens with a press
                    page.tap(*page.point(hit))
                    got = popped(1)
            else:
                opener(hit).Expand()
                got = popped(1)
        return [] if path else [[g[0]] for g in got]
    except BaseException:                           # a stop, too
        with contextlib.suppress(Exception):
            page.key("escape")
        raise
