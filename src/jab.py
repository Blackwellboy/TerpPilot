"""Asks one Java program through Java's own bridge for screen readers, the Java Access Bridge. java.py starts this as a program of its own, one for each Java program,
because every question waits for the answer, and one that hangs must not hang anything else.

    python -I -S jab.py windowsaccessbridge-64.dll PID        a question on each line of the input, an answer on each line of the output, all of it JSON

It needs nothing but Python itself. The functions are those of AccessBridgeCalls.h, which comes with every JDK.
"""
import ctypes as c
import html
import json
import math
import os
import queue
import re
import sys
import threading
import time
from ctypes import wintypes as w

u, k = c.WinDLL("user32"), c.WinDLL("kernel32")
V, A, P = c.c_long, c.c_longlong, c.c_void_p
Say = lambda n: c.c_wchar * n


def shape(*fields):
    return type("Shape", (c.Structure,), dict(_fields_=[(name, kind) for names, kind in fields for name in names.split()]))


Info = shape(("name about", Say(1024)), ("role role_en states states_en", Say(256)), ("index kids x y wide high has acts selects texts more", c.c_int))
One = shape(("name", Say(256)))
Can, Do = shape(("n", c.c_int), ("all", One * 256)), shape(("n", c.c_int), ("all", One * 32))
Text, Marked = shape(("size caret at", c.c_int)), shape(("start end", c.c_int), ("text", Say(1024)))
Table = shape(("caption summary", A), ("rows cols", c.c_int), ("ac table", A))
Key = shape(("letter", c.c_wchar), ("held", c.c_int))
Keys = shape(("n", c.c_int), ("all", Key * 50))
FUNCTIONS = dict(getAccessibleContextFromHWND=[w.HWND, P, P], getAccessibleContextInfo=[V, A, P], getAccessibleChildFromContext=[V, A, c.c_int], getAccessibleParentFromContext=[V, A], releaseJavaObject=[V, A],
                 getAccessibleActions=[V, A, P], doAccessibleActions=[V, A, P, P], getAccessibleTextInfo=[V, A, P, c.c_int, c.c_int], getAccessibleTextRange=[V, A, c.c_int, c.c_int, P, c.c_short],
                 getAccessibleTextSelectionInfo=[V, A, P], setTextContents=[V, A, c.c_wchar_p], setCaretPosition=[V, A, c.c_int], getCurrentAccessibleValueFromContext=[V, A, P, c.c_short],
                 getMinimumAccessibleValueFromContext=[V, A, P, c.c_short], getMaximumAccessibleValueFromContext=[V, A, P, c.c_short], getAccessibleTableInfo=[V, A, P], getAccessibleKeyBindings=[V, A, P],
                 clearAccessibleSelectionFromContext=[V, A], addAccessibleSelectionFromContext=[V, A, c.c_int], isAccessibleChildSelectedFromContext=[V, A, c.c_int], isJavaWindow=[w.HWND])
ROLES = {"push button": "Button", "toggle button": "Button", "check box": "CheckBox", "radio button": "RadioButton", "combo box": "ComboBox", "text": "Edit", "password text": "Edit", "slider": "Slider",
         "spinbox": "Spinner", "page tab": "TabItem", "hyperlink": "Hyperlink", "progress bar": "ProgressBar", "menu": "MenuItem", "menu item": "MenuItem", "check box menu item": "MenuItem", "radio button menu item": "MenuItem"}
FIELDS, ROWS = ("Edit", "ComboBox", "Slider", "Spinner", "ProgressBar"), ("ListItem", "DataItem", "TreeItem")
LONG, ALL, MORE, MOST = 1000, 150, 5, 2          # letters that can be written at once; so many cells are read in any case, else those in view and a few more on both sides; seconds for one reading of a window
KEYS = {"enter": "insert-break", "return": "insert-break", "backspace": "delete-previous", "delete": "delete-next", "del": "delete-next", "home": "caret-begin-line", "end": "caret-end-line", "left": "caret-backward",
        "right": "caret-forward", "up": "caret-up", "down": "caret-down", "ctrl+a": "select-all", "ctrl+c": "copy-to-clipboard", "ctrl+x": "cut-to-clipboard", "ctrl+v": "paste-from-clipboard", "ctrl+home": "caret-begin", "ctrl+end": "caret-end"}
HELD = {"\t": "tab", " ": "space", "\b": "backspace", "\x7f": "delete", "\x9b": "insert", "!": "pageup", '"': "pagedown", "#": "end", "$": "home", "%": "left", "&": "up", "'": "right", "(": "down", "\xe0": "up", "\xe1": "down",
        "\xe2": "left", "\xe3": "right", "\n": "enter", "\x1b": "escape", "\u0209": "plus"}         # keys that are no letter come as Java's own numbers for them
flat = lambda x: " ".join(str(x).split()).casefold()
coded = lambda x: x.encode("utf-16-le", "surrogatepass")         # Java counts an emoji as two letters, Python as one. So places and lengths are counted in this


def plain(x):
    """What is seen of a name. In "<html><b>S</b>ave &amp; go<br>on" that is "Save & go on": only what begins a new line parts words. A long one can be cut off in the middle of a tag."""
    if re.match(r"(?i)\s*<html", x):
        x = re.sub(r"(?is)<(style|head)\b.*?</\1>|<!--.*?-->|</?(?:html|body|br|hr|p|div|center|h[1-6]|ul|ol|li|dl|dt|dd|table|tr|td|th|pre|blockquote)\b[^<>]*>", " ", x)
        x = html.unescape(re.sub(r"<[^<>]*>|</?\w[^<>]*$", "", x))
    return " ".join(x.split())


class Gone(ValueError):
    pass


class Thing:
    """One accessible object, with what was read of it."""
    within = ""                                 # the title of the frame it stands in

    def __init__(self, bridge, ac, held=True):
        self.b, self.ac, i = bridge, ac, Info()
        if held and ac:
            bridge.held.append(ac)              # Java keeps it alive until it is given back
        if not ac or not bridge.d.getAccessibleContextInfo(bridge.vm, ac, c.byref(i)):
            raise Gone("that is not there any more")
        bridge.alive()
        self.name, self.about, self.kind, self.states, self.kids, self.index = plain(i.name), plain(i.about), i.role_en, set(i.states_en.split(",")), i.kids, i.index
        if self.kind == "text" and re.fullmatch(r"[a-z]+/[\w.+-]+", self.about):         # "text/html" is what is in it, not what it is for
            self.about = ""
        self.at = bridge.seen(i.x, i.y, i.x + i.wide, i.y + i.high)

    def child(self, n):
        return Thing(self.b, self.b.d.getAccessibleChildFromContext(self.b.vm, self.ac, n))

    def children(self, most=2000):
        for n in range(min(self.kids, most)):
            try:
                yield self.child(n)
            except Gone:
                pass

    def again(self):
        return Thing(self.b, self.ac, False)

    def actions(self):
        can = Can()
        self.b.d.getAccessibleActions(self.b.vm, self.ac, c.byref(can))
        return [can.all[i].name for i in range(can.n)]

    def do(self, name):
        what, bad = Do(), c.c_int(-1)
        what.n, what.all[0].name = 1, name
        if not self.b.d.doAccessibleActions(self.b.vm, self.ac, c.byref(what), c.byref(bad)):
            raise ValueError(f"the program did not take {name!r}")

    def press(self):
        """In a German Java it is not called click."""
        acts = self.actions() or ["click"]
        self.do("click" if "click" in acts else acts[0])

    def raw(self, most, sure=False):
        """What is written in it, as Java counts it, and where the cursor stands."""
        t, out, at = Text(), b"", 0
        if not self.b.d.getAccessibleTextInfo(self.b.vm, self.ac, c.byref(t), 0, 0) or t.size < 0:
            if sure:
                raise ValueError("the field could not be read, so nothing was typed")
            return b"", 0
        while at < min(t.size, most):
            part, end = c.create_unicode_buffer(2001), min(t.size, most, at + 2000)
            # A short answer leaves zeros in the buffer. Writing it back would cut off the rest of the field.
            if not self.b.d.getAccessibleTextRange(self.b.vm, self.ac, at, end - 1, part, len(part)) or not part.value or sure and len(coded(part.value)) != 2 * (end - at):
                if sure:
                    raise ValueError("the field could not be read, so nothing was typed")
                break
            out, at = out + bytes(part)[:2 * (end - at)], end
        return out, t.caret

    def text(self, most=4000):
        return self.raw(most)[0].decode("utf-16-le", "replace")

    def number(self, which="Current"):
        b = c.create_unicode_buffer(256)
        getattr(self.b.d, f"get{which}AccessibleValueFromContext")(self.b.vm, self.ac, b, 255)
        return b.value


class Bridge:
    def __init__(self, dll):
        self.d, self.vm, self.held, self.old, self.things, self.n, self.box, self.far, self.asked = c.CDLL(dll), 0, [], [], {}, int(10 * time.time()), None, ("", None, 0), k.CreateEventW(None, False, False, None)
        for name, args in FUNCTIONS.items():
            getattr(self.d, name).argtypes = args
        self.d.getAccessibleChildFromContext.restype = self.d.getAccessibleParentFromContext.restype = A
        self.asking, self.told, self.fit, self.big = None, 0, None, 1
        self.d.Windows_run()

    def alive(self):
        """A big window takes a while. Whoever asked hears that Java goes on answering, so that only one that does not is given up."""
        if self.asking and time.perf_counter() - self.told > .3:
            self.told = time.perf_counter()
            print(json.dumps(dict(n=self.asking, busy=True)), flush=True)

    def pump(self, wait):
        """Both sides talk by window messages, so somebody has to look for them. Ends early when a question comes."""
        m, end = w.MSG(), time.perf_counter() + wait
        while True:
            while u.PeekMessageW(c.byref(m), None, 0, 0, 1):
                u.TranslateMessage(c.byref(m))
                u.DispatchMessageW(c.byref(m))
            left = end - time.perf_counter()
            if left <= 0 or u.MsgWaitForMultipleObjects(1, c.byref(w.HANDLE(self.asked)), False, max(1, int(1000 * left)), 0x1CFF) == 0:
                return

    def until(self, test, wait=.4):
        end = time.perf_counter() + wait
        while not test():
            if time.perf_counter() > end:
                return False
            self.pump(.01)
        return True

    def root(self, hwnd):
        vm, ac = V(), A()
        if not self.until(lambda: self.d.isJavaWindow(hwnd), .8) or not self.d.getAccessibleContextFromHWND(hwnd, c.byref(vm), c.byref(ac)):       # they greet each other first
            raise ValueError("Java's bridge says nothing about this window")
        self.vm, self.fit = vm.value, None
        top, r = Thing(self, ac.value), w.RECT()
        (x0, y0, x1, y1), self.big = top.at, 1
        if u.GetWindowRect(w.HWND(hwnd), c.byref(r)) and x1 > x0 and (k := (r.right - r.left) / (x1 - x0)) > 1.04 and abs((y1 - y0) * k - (r.bottom - r.top)) < 4:
            self.fit, self.big = (k, x0, y0, r.left, r.top), k
            top.at = self.seen(*top.at)
        self.big = max(self.big, u.GetDpiForWindow(w.HWND(hwnd)) / 96)
        return top

    def seen(self, *at):
        """Where that is on the screen. The bridge of Java 8, 11 and the first ones of 17 does not know of display scaling: at 150 % it calls a window 800 wide that is 1200. So its own frame is held against the real one."""
        if not self.fit:
            return at
        k, x, y, left, top = self.fit
        return tuple(round(b + (v - a) * k) for v, a, b in zip(at, (x, y, x, y), (left, top, left, top)))

    def free(self, some):
        for ac in some:
            if not self.box or ac != self.box.ac:
                self.d.releaseJavaObject(self.vm, ac)

    # ---- reading ---------------------------------------------------------------
    def read(self, windows):
        """All that shows, as the driver writes it down: rows with numbers, and a tree of lines."""
        self.old, self.held = self.held, []             # what was read before this is given back afterwards
        self.n, self.things, self.rows, self.lines, self.labels = self.n + 1, {}, [], [], []
        self.end = time.perf_counter() + MOST
        for self.hwnd in windows:
            top = self.root(self.hwnd)
            self.lines.append(f"- Window {json.dumps(top.name, ensure_ascii=False)}")
            self.walk(top, 1, None, top.at)
        for row in self.rows:
            x = self.things[row["element_index"]]
            if not x.name and row["role"] in FIELDS:            # what stands beside it says more than its tool tip
                row["label"] = x.label = self.beside(row) or x.label
        same = {}
        for row in self.rows:
            if row["role"] in (*FIELDS, "CheckBox", "RadioButton") and row["label"]:
                same.setdefault((row["role"], row["label"]), []).append(row)
        for rows in same.values():              # a street under "Billing" and one under "Shipping"
            if len({self.things[r["element_index"]].within for r in rows}) > 1:
                for row in rows:
                    x = self.things[row["element_index"]]
                    row["label"] = x.label = f"{x.within}: {x.label}" if x.within else x.label
        return dict(snapshot_id=f"java{self.n}", elements=self.rows, tree_markdown="\n".join(self.lines))

    def beside(self, row):
        """The words that belong to a field without a name: before it, or right above it. In a form the short ones stand further away, below each other with one that is long enough to reach the fields.
        A label can be as wide as the window, but its words begin at its left edge."""
        f, near, big = row["frame"], [], self.big
        mine = [(text, at) for text, at, hwnd in self.labels if hwnd == row["window"]]
        columns = [x0 for _, (x0, _, x1, _) in mine if -2 <= f["x"] - x1 < 60 * big]
        for text, (x0, y0, x1, y1) in mine:
            if y0 < f["y"] + f["h"] and y1 > f["y"] and (-2 <= (gap := f["x"] - x1) < 60 * big or gap > 0 and any(abs(x0 - x) < 3 for x in columns)):
                near.append((gap, text))
            elif f["x"] - 30 * big < x0 < f["x"] + f["w"] / 2 and x1 > f["x"] and -2 <= f["y"] - y1 < 24 * big:
                near.append((60 * big + f["y"] - y1, text))
        return min(near)[1].rstrip(" :") if near else ""

    def write_down(self, deep, text):
        self.lines.append(f"{'  ' * deep}- Text {json.dumps(text, ensure_ascii=False)}")

    def add(self, x, role, deep, up, label=None, **more):
        n, x0, y0, x1, y1 = len(self.rows) + 1, *x.at
        x.hwnd = self.hwnd
        x.role, x.label, self.things[n] = role, x.name or x.about if label is None else label, x
        selected = bool(x.states & {"selected", "checked", "pressed"}) or (False if role in ("CheckBox", "RadioButton") else None)
        if role == "CheckBox" and "indeterminate" in x.states:
            selected = None
        self.rows.append(dict(dict(element_index=n, element_token=f"java{self.n}:{n}", role=role, label=x.label, value=None, frame=dict(x=x0, y=y0, w=x1 - x0, h=y1 - y0), parent_index=up, depth=deep,
                                   enabled="enabled" in x.states, selected=selected, window=self.hwnd), **more))
        self.lines.append(f"{'  ' * deep}- [{n}] {role} {json.dumps(x.label, ensure_ascii=False)}")
        return n

    def walk(self, top, deep, up, clip):
        """clip: the frame that the part slides in, so what of it is in view."""
        for x in top.children():
            if time.perf_counter() > self.end:
                if self.end:
                    self.write_down(0, "this window is too big to be read in time, so what comes after this is not listed")
                self.end = 0
                return
            role, x.within = ROLES.get(x.kind), top.within
            if "showing" not in x.states or x.kind in ("scroll bar", "separator"):
                continue
            if x.kind == "label":
                if x.name:
                    self.write_down(deep, x.name)
                    self.labels.append((x.name, x.at, self.hwnd))
            elif x.kind in ("list", "table"):
                self.rows_of(x, deep + 1, self.add(x, x.kind.title(), deep, up), clip)
            elif x.kind == "tree":
                self.tree(x, deep + 1, self.add(x, "Tree", deep, up), x)
            elif role == "Edit":
                if x.kind == "password text":
                    self.add(x, role, deep, up, value="", is_password=True)
                elif "editable" in x.states:
                    self.add(x, role, deep, up, value=x.text())
                elif said := x.text():
                    self.write_down(deep, " ".join(said.split()))
            elif role == "ComboBox":
                rows = self.choices(x)
                self.add(x, role, deep, up, options=[r.name for r in rows], value=(x.kids > 1 and next((y.text() for y in x.children(4) if y.kind == "text"), "")) or next((r.name for r in rows if "selected" in r.states), ""))       # one that can be written in has a field, and that is what counts
            elif role in FIELDS:
                self.add(x, role, deep, up, value=x.number() or x.kind == "spinbox" and self.stands(x) or "", **dict(range=[x.number("Minimum"), x.number("Maximum")]) if role == "Slider" else {})
            elif role:
                n = self.add(x, role, deep, up)
                x.of = top
                if x.kids and x.kind != "menu":
                    self.walk(x, deep + 1, n, clip)
            else:
                own = x.kind in ("internal frame", "dialog")
                if x.kind == "panel" and x.name:
                    self.write_down(deep, x.name)
                    x.within = x.name
                if own:
                    self.lines.append(f"{'  ' * deep}- Window {json.dumps(x.name, ensure_ascii=False)}")
                self.walk(x, deep + own, up, x.at if x.kind == "viewport" else clip)

    def stands(self, x, deep=2):
        """What a counter shows that goes through days or words: the text of the field in it."""
        return next((said for y in x.children(4) if (said := y.text() if y.kind == "text" else deep and self.stands(y, deep - 1))), "")

    def choices(self, x):
        """What a drop-down offers. The list hangs in a menu that is not open."""
        for _ in range(6):
            if x is None or x.kind == "list":
                break
            x = next((y for y in x.children(6) if y.kind in ("popup menu", "scroll pane", "viewport", "list", "panel")), None)
        return list(x.children(300)) if x else []

    def size(self, x):
        """How many rows and columns."""
        t = Table()
        if x.kind == "list":
            return x.kids, 1
        if not self.d.getAccessibleTableInfo(self.vm, x.ac, c.byref(t)):
            raise Gone("the table is not there any more")
        self.held += [v for v in (t.caption, t.summary, t.ac, t.table) if v]
        return t.rows, max(1, t.cols)

    def line(self, x, n, cols):
        """One row of a list or a table: its cells, and what stands in them."""
        cells = []
        for i in range(min(cols, 30)):
            try:
                cells.append(x.child(n * cols + i))
            except Gone:
                pass
        def ticked(y):         # a column of boxes to tick has no words
            if y.kind != "check box":
                return ""
            return "mixed" if "indeterminate" in y.states else "checked" if "checked" in y.states else "not checked"
        return cells, ", ".join(said for y in cells if (said := (y.name or ticked(y) or y.about)[:400]))

    def rows_of(self, x, deep, up, clip):
        """A list or a table: all of a short one, else what is in view and a few rows around that."""
        count, cols = self.size(x)
        tall, first, last = max(1, (x.at[3] - x.at[1]) / max(1, count)), 0, count
        if count * cols > ALL:
            first, last = max(0, int((clip[1] - x.at[1]) // tall) - MORE), min(count, int((clip[3] - x.at[1]) // tall) + 1 + MORE)
            last = max(first, min(last, first + 6 * ALL // cols))
        for n in range(first, last):
            cells, said = self.line(x, n, cols)
            if cells:
                y = cells[0]
                y.of, y.place, y.cols, y.at = x, n, cols, (x.at[0], round(x.at[1] + n * tall), x.at[2], round(x.at[1] + (n + 1) * tall))
                self.add(y, "DataItem" if x.kind == "table" else "ListItem", deep, up, said, enabled="enabled" in x.states, selected=bool(self.d.isAccessibleChildSelectedFromContext(self.vm, x.ac, n * cols) if x.kind == "table" else "selected" in y.states) or None)        # the cells of a table never say it themselves
        if last - first < count:
            self.write_down(deep, f"{count - last + first} more rows of this {x.kind} are not listed. scroll to the words of the one you need goes there")

    def tree(self, x, deep, up, top):
        for n, y in enumerate(x.children()):
            if len(self.rows) > 500:
                return self.write_down(deep, f"{x.kids - n} more here are not listed")
            y.of, y.place, y.top = x, n, top
            i = self.add(y, "TreeItem", deep, up, **{"open": "expanded" in y.states} if y.kids else {})
            if y.kids and "expanded" in y.states:
                self.tree(y, deep + 1, i, top)

    def menus(self, hwnd, only=None):
        """Every entry of the menu bar: [path, is it switched on, its keys]. No menu has to be open for that. only: the path of the one that is wanted."""
        out, self.entries = [], []

        def into(x, path, depth):
            for y in x.children(200):
                if y.kind == "separator" or not y.name:
                    continue
                here = path + [re.sub(r"(?:\.{3}|\u2026)$", "", y.name).strip()]
                if only and flat(here[-1]) != flat(only[len(path)] if len(path) < len(only) else ""):
                    continue
                if y.kind == "menu" and depth:
                    into(y, here, depth - 1)
                else:
                    out.append([here, "enabled" in y.states, "" if only else self.keys(y)])
                    self.entries.append(y)

        def bar(x, depth):
            for y in x.children(12):
                if y.kind == "menu bar":
                    into(y, [], 5)
                elif depth and y.kind in ("root pane", "layered pane", "panel"):
                    bar(y, depth - 1)
        bar(self.root(hwnd), 3)
        return out

    def keys(self, x):
        """ctrl+shift+s, or nothing. alt with a letter and nothing else is only the underlined one."""
        all_ = Keys()
        if not self.d.getAccessibleKeyBindings(self.vm, x.ac, c.byref(all_)):
            return ""
        for one in all_.all[:max(0, min(all_.n, 50))]:
            held = [name for bit, name in ((2, "ctrl"), (8, "alt"), (1, "shift")) if one.held & bit]
            if one.held & 4:                    # the Windows key, and there is no name for that here
                continue
            if one.held & 256:
                return "+".join(held + [f"f{ord(one.letter)}"])
            last = HELD.get(one.letter) if one.held & 512 or one.letter in "\n\x1b\u0209" else one.letter.casefold() if re.fullmatch(r"[A-Z0-9,./;=()\[\]\\-]", one.letter) else chr(ord(one.letter) + 96) if "\x01" <= one.letter <= "\x1a" else ""       # "a" is no letter but the 1 of the number pad
            if last and (one.held & 512 and held or "ctrl" in held):
                return "+".join(held + [last])
        return ""

    # ---- doing -----------------------------------------------------------------
    def of(self, token, hwnd=None):
        """The thing with that number, if it is still what it was."""
        at, _, n = str(token).partition(":")
        x = self.things.get(int(n or 0)) if at == f"java{self.n}" else None
        if not x:
            raise ValueError("that control is not in the last reading of the window")
        if hwnd is not None and hwnd != x.hwnd:
            raise ValueError("that control is in another window")
        now, row = x.again(), x.role in ROWS
        said, was = (self.line(x.of, x.place, x.cols)[1], x.label) if x.role in ("DataItem", "ListItem") else (now.name or now.about, x.name or x.about)
        if now.kind != x.kind or said != was:
            raise ValueError(f"that control now says {said!r}")
        if x.role == "TreeItem":             # a live node may now belong to a different branch
            there = x.of.child(x.index)
            if now.index != x.index or there.kind != x.kind or (there.name or there.about) != was:
                raise ValueError("that branch of the tree has changed")
        states = (x.top if x.role == "TreeItem" else x.of).again().states if row else now.states    # a row can be out of view, but its list must still be there
        if "enabled" not in states:
            raise ValueError(f"{x.label!r} is disabled")
        if "showing" not in states:
            raise ValueError(f"{x.label!r} does not show any more")
        x.states = now.states
        return x

    def use(self, x):
        """The field that is written in from now on. The one before it is given back, unless that is still to come with all the others."""
        was, self.box = self.box, x
        if was and was.ac not in (x.ac, *self.held, *self.old):
            self.free([was.ac])

    def click(self, token, hwnd=None):
        x = self.of(token, hwnd)
        if x.role == "Edit":
            self.use(x)
        elif x.role in ROWS:
            self.pick(x)
        elif x.kind == "menu":
            raise ValueError("that is a menu: use menu with its name and the entry")
        elif x.actions():
            x.press()
        elif x.role == "TabItem":
            self.d.addAccessibleSelectionFromContext(self.vm, x.of.ac, x.index)
        else:
            raise ValueError(f"{x.label or x.role!r} cannot be pressed through Java's bridge")

    def pick(self, x):
        """Choose a row. That is no press: what a double click opens stays closed."""
        at = x.index if x.role == "TreeItem" else x.place * x.cols
        self.d.clearAccessibleSelectionFromContext(self.vm, x.top.ac if x.role == "TreeItem" else x.of.ac)
        self.d.addAccessibleSelectionFromContext(self.vm, x.of.ac, at)
        if not self.until(lambda: "selected" in x.again().states or self.d.isAccessibleChildSelectedFromContext(self.vm, x.of.ac, at)):
            raise ValueError(f"{x.label!r} was not selected")

    def set(self, token, value, hwnd=None):
        x = self.of(token, hwnd)
        if x.role == "Edit":
            self.use(x)
            self.write(x, value)
        elif x.role == "ComboBox":
            rows = self.choices(x)
            n = one(value, [r.name for r in rows])
            self.d.addAccessibleSelectionFromContext(self.vm, x.ac, n)
            if not self.until(lambda: "selected" in rows[n].again().states):
                raise ValueError(f"{rows[n].name!r} was not chosen. Look what stands there now")
        elif x.role == "TreeItem":
            want = {"open": True, "opened": True, "expanded": True, "closed": False, "close": False, "collapsed": False}.get(flat(value))
            if want is None:
                raise ValueError('an item of a tree can be set to "open" or "closed"')
            if not x.kids:
                raise ValueError(f"there is nothing to open under {x.label!r}")
            if ("expanded" in x.states) != want:
                x.do("toggleexpand")
            if not self.until(lambda: ("expanded" in x.again().states) == want):
                raise ValueError(f"{x.label!r} did not {'open' if want else 'close'}")
        elif x.role in ("Slider", "Spinner"):
            self.turn(x, value)
        else:
            raise ValueError(f"{x.label or x.role!r} takes no value")

    def write(self, x, value):
        value = value.replace("\r\n", "\n")
        if x.kind == "password text":
            raise ValueError("passwords are typed by the user himself")
        if "editable" not in x.states:
            raise ValueError("that can only be read")
        if (long := len(coded(value)) // 2) > LONG:
            raise ValueError(f"Java's bridge takes at most {LONG} letters for one field, and this is {long}. Nothing was changed")
        if "\n" in value and "single line" in x.states:
            raise ValueError("that field has only one line, and enter cannot be pressed in it from the background")
        self.d.setTextContents(self.vm, x.ac, value)
        if not self.until(lambda: x.raw(LONG + 1)[0] == coded(value)):
            raise ValueError(f"the field now says {x.text()[:200]!r}")

    def turn(self, x, value):
        """A slider or a counter goes there step by step, as with its arrows."""
        m, (low, high) = re.fullmatch(r"\s*(-?\d+(?:[.,]\d+)*)\s*(%?)\D*", value), (x.number("Minimum"), x.number("Maximum"))       # no other digits behind it: "1 000" is not 1
        far = amount(m[1]) if m else None
        if far is None:
            raise ValueError(f"{value!r} is not a number")
        real = lambda v: float(v) if re.fullmatch(r"-?\d+(?:\.\d+)?(?:E-?\d+)?", v) else None          # Java writes 1.0E7, and what is left of 0.3 after three steps of 0.1 as 2.7E-17
        there = lambda v: v is not None and math.isclose(v, far, rel_tol=1e-12, abs_tol=1e-9)       # three steps of 0.1 are 0.30000000000000004
        least, most = real(low), real(high)
        if m[2] and x.role == "Slider" and None not in (least, most):
            far = round(least + far / 100 * (most - least))
        if least is not None and far < least or most is not None and far > most:
            raise ValueError(f"this goes from {low} to {high}")
        acts, end = {a.casefold(): a for a in x.actions()}, time.perf_counter() + 3
        now = real(x.number())
        while not there(now):
            if now is None or "increment" not in acts or "decrement" not in acts:
                raise ValueError("this one cannot be moved through Java's bridge")
            x.do(acts["increment" if far > now else "decrement"])
            was, now = now, real(x.number())
            if now == was or now is not None and not there(now) and (was - far) * (now - far) < 0 or time.perf_counter() > end:       # stuck, or stepped over it
                raise ValueError(f"it stands at {x.number()} and does not go to {value} exactly")

    def cursor(self, hwnd):
        """The field that was used last. Java itself has no cursor anywhere while the window is not in front."""
        try:
            x = self.box
            if x and hwnd in (None, x.hwnd) and "showing" in (now := x.again()).states:
                if "enabled" not in now.states:
                    raise ValueError(f"{x.label!r} is disabled")
                if now.kind == x.kind and (now.name or now.about) == (x.name or x.about):
                    if now.kind == "password text":
                        raise ValueError("passwords are typed by the user himself")
                    x.states = now.states
                    return x
        except Gone:
            pass
        raise ValueError("the cursor is in no box here. Use set with the number of the box, or click into it first")

    def type(self, text, hwnd=None):
        x, part, text = self.cursor(hwnd), Marked(), text.replace("\r\n", "\n")
        if not self.d.getAccessibleTextSelectionInfo(self.vm, x.ac, c.byref(part)):
            raise ValueError("what was marked could not be read, so nothing was typed")
        old, caret = x.raw((max(part.start, part.end) if part.text else 0) + LONG + 1, sure=True)    # enough past the selection to know if the result would be too long
        a, b = sorted((part.start, part.end)) if part.text else (caret, caret)
        if not 0 <= a <= b <= len(old) // 2 or part.text and not old[2 * a:2 * b].startswith(coded(part.text)):
            raise ValueError("the text or the cursor changed. Nothing was changed")
        self.cursor(hwnd)                       # reading a long selection can take a while
        self.write(x, (old[:2 * a] + coded(text) + old[2 * b:]).decode("utf-16-le", "surrogatepass"))
        self.d.setCaretPosition(self.vm, x.ac, a + len(coded(text)) // 2)

    def key(self, keys, hwnd=None):
        x, name = self.cursor(hwnd), KEYS[keys]
        if name == "insert-break" and "single line" in x.states:        # Java gives that one only to the field that has the keyboard, and does nothing without a word
            raise ValueError("enter cannot be pressed in this field from the background. Press the button for it")
        if name not in x.actions():
            raise ValueError(f"nothing happens there with {keys}")
        self.cursor(hwnd)
        x.do(name)

    def press(self, hwnd, path):
        """An entry of the menu bar, chosen without opening it. Read anew, so that it is the one that has these words now."""
        said = self.menus(hwnd, path)
        hits = [n for n, (p, _, _) in enumerate(said) if [*map(flat, p)] == [*map(flat, path)]]
        if len(hits) != 1:
            raise ValueError(f"{len(hits)} entries fit {' > '.join(path)!r}" if hits else f"{' > '.join(path)!r} is not in the menu now")
        if not said[hits[0]][1]:
            raise ValueError(f"{path[-1]!r} is greyed out right now")
        self.entries[hits[0]].press()

    # ---- what is out of view ------------------------------------------------------
    def find(self, query):
        """The first row with these words in the long lists and tables of the last reading: its number, and that of the list. The wheel goes there, see java.py.
        After 2.5 seconds it says that there is nothing yet, and goes on there when it is asked for the same again."""
        want, end = flat(query), time.perf_counter() + 2.5
        long = [(n, x) for n, x in self.things.items() if x.role in ("List", "Table")]
        which = lambda at: (at, self.rows[long[at][0] - 1]["window"], long[at][1].kind, self.size(long[at][1])[0])      # two tables can have as many rows, so it also counts which one it is
        (said, spot, row), self.far = self.far, ("", None, 0)
        begin, row = (spot[0], row) if said == want and spot[0] < len(long) and which(spot[0]) == spot else (0, 0)
        for at, (n, x) in enumerate(long[begin:], begin):
            (count, cols), mark = self.size(x), len(self.held)
            for i in range(row if at == begin else 0, count):
                if want in flat(self.line(x, i, cols)[1]):
                    return [n, i, count]
                if i % 100 == 99 or i == count - 1:
                    self.free(self.held[mark:])
                    del self.held[mark:]
                    if time.perf_counter() > end:
                        self.far = want, which(at), i + 1
                        return None
        return None

    def slides(self, n=None):
        """Where part n is now, and the frame it slides in. Without a number: the largest part that has something to scroll."""
        out = []
        for i, x in self.things.items() if n is None else [(n, self.things[n])]:
            if n is not None or x.role in ("List", "Table", "Tree", "Edit"):
                now = up = x.again()
                while up.kind not in ("viewport", "root pane") and (ac := self.d.getAccessibleParentFromContext(self.vm, up.ac)):
                    up = Thing(self, ac)
                a, b = now.at, up.at
                if up.kind == "viewport" and a[3] - a[1] > b[3] - b[1] + 2:
                    out.append(((b[2] - b[0]) * (b[3] - b[1]), i, a, b))
        return max(out)[1:] if out else None


def amount(said):
    """1,000 and 1.000.000 and 1.000,5 have marks between the thousands, 3,5 and 0.125 have none. Nothing for what is neither, like 1.2.3. One point alone is never such a mark: 1.500 is one and a half, as Java writes it."""
    for mark, point in ",.", ".,":
        if re.fullmatch(rf"-?[1-9]\d{{0,2}}(?:[{mark}]\d{{3}})+(?:[{point}]\d+)?", said) and (mark == "," or said.count(".") > 1 or "," in said):
            return float(said.replace(mark, "").replace(point, "."))
    return float(said.replace(",", ".")) if len(re.findall("[.,]", said)) < 2 else None


def one(want, names):
    want, have = flat(want), [flat(n) for n in names]
    for fits in (lambda n: n == want, lambda n: n.startswith(want), lambda n: want in n):
        hits = [i for i, n in enumerate(have) if want and n and fits(n)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise ValueError(f"{len(hits)} entries fit {want!r}: " + ", ".join(names[i] for i in hits[:12]))
    raise ValueError(f"{want!r} is not here. There is: " + ", ".join(n for n in names if n)[:900])


def main():
    for s in (sys.stdin, sys.stdout):
        s.reconfigure(encoding="utf-8")
    u.GetWindowRect.argtypes = [w.HWND, c.c_void_p]
    if not (dpi := getattr(u, "SetProcessDpiAwarenessContext", None)) or not dpi(w.HANDLE(-4)):         # else Windows tells this program smaller numbers than are on the screen
        u.SetProcessDPIAware()
    k.CreateEventW.restype, k.OpenProcess.restype, k.SetEvent.argtypes, k.WaitForSingleObject.argtypes = w.HANDLE, w.HANDLE, [w.HANDLE], [w.HANDLE, w.DWORD]
    asked, b = queue.Queue(), Bridge(sys.argv[1])

    def listen():
        for line in sys.stdin:
            asked.put(json.loads(line))
            k.SetEvent(b.asked)
        os._exit(0)                             # whoever asked is gone

    def watch():
        k.WaitForSingleObject(k.OpenProcess(0x100000, False, int(sys.argv[2])), 0xFFFFFFFF)
        os._exit(0)                             # and so is the program
    for f in (listen, watch):
        threading.Thread(target=f, daemon=True).start()
    while True:
        try:
            q = asked.get_nowait()
        except queue.Empty:
            b.pump(3600)
            continue
        try:
            b.asking, b.told = q["n"], time.perf_counter()
            out = dict(back=getattr(b, q["do"])(*q["with"]))
        except Exception as e:
            out = dict(why=str(e) if isinstance(e, ValueError) and str(e) else f"Java's bridge failed: {e!r}"[:300])
        b.asking = None
        print(json.dumps(dict(out, n=q["n"])), flush=True)
        old, b.old = b.old, []
        b.free(old)


if __name__ == "__main__":
    main()
