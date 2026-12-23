"""Dragging, and drawing inside the app he is in.

In browsers and modern apps the pointer is a second one, made of messages posted to that window: his own mouse, the window
in front and the keyboard are left alone. Excalidraw gets whole drawings, with its own tools or as real shapes in one paste.
Apps that ignore posted messages can have his real mouse, only when he says so, and he gets it back the moment he moves it.
"""
import ctypes as c
import io
import json
import math
import queue
import re
import threading
import time

import numpy as np

import page as pages                                                     # before comtypes: it sets how that starts
import comtypes
import diagram
import native
import scene
from brain import Refused
from pilot import Stop
from native import k, u, w
from pc import Declined, Trouble

BUTTONS = dict(left=(0x201, 0x202, 1), right=(0x204, 0x205, 2), middle=(0x207, 0x208, 16))
HOLD = dict(shift=(16, 4), ctrl=(17, 8), control=(17, 8), alt=(18, 0))
MODS = (16, 17, 18, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)
CODES = dict(pages.KEYS, plus=0xBB, minus=0xBD, back=0xDB)              # back: the [ key, which sends things to the back
CANVAS = re.compile(r"excalidraw\.com|tldraw\.com|figma\.com/(?:board|design|file|slides)|miro\.com/app/board|diagrams\.net|draw\.io|photopea\.com", re.I)
MINE = re.compile(r"\b(?:use|take|grab|borrow|control|with) (?:over )?my (?:real |actual )?(?:mouse|cursor|pointer)\b", re.I)
# "Draw me a diagram of how DNS works": all that is needed is in the sentence itself. Anything that leans on the screen or on what was said before is for the planner.
DRAW = re.compile(r"(?:(?:ok(?:ay)?|yo|hey|now|alright|cool|so|and|then|please|terp|can you|could you|would you|will you|i want you to|i need you to|let's|go ahead and|just) )*(?:draw|make|create|sketch|give|do|build|design|show|put together|whip up)(?: me| us)? "
                  r"(?:a|an|another|one|some)(?: (?:new|quick|nice|simple|cool|clean|good|great|beautiful|crazy|sick|really|detailed|little|big|fire|insane|dope))* (?P<form>diagram|flow ?chart|chart|graph|mind ?map|time ?line|road ?map|tree|comparison|visual|infographic|funnel|pyramid)"
                  r"(?: (?:in|on|inside)(?: of)? (?:here|excalidraw|this board|the board|the canvas))? (?:of|about|for|on|showing|that shows|that explains|explaining|to show|to explain|with|comparing|(?=how |why |what |where |when ))? ?(?P<what>.+?)"
                  r"(?: (?:in|on) (?:here|excalidraw|this board|the board))?(?: (?:please|for me|real quick|bro|man))*", re.I)
LEAN = re.compile(r"\b(?:this|that(?! (?:shows|explains|goes|comes))|these|those|it|its|we|us|our|my|mine|i|here|above|below|earlier|before that|just|last|previous|same|screen|page|tab|article|video|conversation|then|after that|also|first)\b", re.I)

ABOUT = re.compile(r"\btree (?:of|about|for|showing|that shows|that explains|explaining|to show|to explain|comparing)\b", re.I)
AWAY = re.compile(r"(?:(?:take|clear|wipe) (?:%s) (?:away|off|out|down)(?: again)?|(?:remove|delete|erase|undo|clear|get rid of|take (?:away|off|down)) (?:%s))(?: (?:again|from (?:the|my) board|off (?:the|my) board))?" % ((r"(?:the |that |this |your )?(?:last |latest |whole |new )?(?:one|diagram|drawing|chart|graph|sketch|funnel|flow ?chart|time ?line|mind ?map|road ?map|visual|comparison|tree)(?: (?:that )?you (?:just )?(?:drew|made|did))?",) * 2), re.I)


def asked(text, window=None):
    """What a whole diagram is wanted of, when the sentence says so itself. In Excalidraw it goes onto his board, everywhere else over the screen."""
    m = DRAW.fullmatch(text.strip())
    if not m or LEAN.search(m["what"]) or len(text) > 220 or "excalidraw" in (getattr(window, "url", "") or "") or INTO.search(text):
        return None
    if m["form"].casefold() == "tree" and not ABOUT.search(text):         # a real one, with apples on it or on a hill
        return None
    return m["what"] + ("" if m["form"].casefold() in ("diagram", "visual", "graph") else f" (as a {m['form']})")


EASE = lambda t: t * t * (3 - 2 * t)
EVEN = lambda t: t

g = c.WinDLL("gdi32")
for f, args, back in ((u.GetWindowDC, [w.HWND], w.HDC), (u.ReleaseDC, [w.HWND, w.HDC], c.c_int), (u.PrintWindow, [w.HWND, w.HDC, w.UINT], w.BOOL), (g.CreateCompatibleDC, [w.HDC], w.HDC),
                      (g.CreateDIBSection, [w.HDC, c.c_void_p, w.UINT, c.POINTER(c.c_void_p), w.HANDLE, w.DWORD], w.HBITMAP), (g.SelectObject, [w.HDC, w.HGDIOBJ], w.HGDIOBJ),
                      (g.DeleteObject, [w.HGDIOBJ], w.BOOL), (g.DeleteDC, [w.HDC], w.BOOL), (u.OpenClipboard, [w.HWND], w.BOOL), (u.GetClipboardData, [w.UINT], w.HANDLE),
                      (u.SetClipboardData, [w.UINT, w.HANDLE], w.HANDLE), (u.GetClipboardFormatNameW, [w.UINT, w.LPWSTR, c.c_int], c.c_int), (k.GlobalAlloc, [w.UINT, c.c_size_t], w.HANDLE),
                      (k.GlobalLock, [w.HANDLE], c.c_void_p), (k.GlobalUnlock, [w.HANDLE], w.BOOL), (k.GlobalSize, [w.HANDLE], c.c_size_t), (g.CopyEnhMetaFileW, [w.HANDLE, w.LPCWSTR], w.HANDLE),
                      (k.GetCurrentThread, [], w.HANDLE), (k.SetThreadPriority, [w.HANDLE, c.c_int], w.BOOL)):
    f.argtypes, f.restype = args, back


class Pen:
    """A mouse and a keyboard for one window only, made of messages."""

    def __init__(self, hwnd, show=lambda x, y, down: None, going=lambda: None):
        self.hwnd, self.show, self.going, self.shown, self.stuck = hwnd, show, going, 0, False

    def look(self):
        """Does the window believe that ctrl, shift or alt is down? It can have missed him letting go."""
        them, me, was = u.GetWindowThreadProcessId(self.hwnd, None), k.GetCurrentThreadId(), (c.c_ubyte * 256)()
        if u.AttachThreadInput(me, them, True):
            u.GetKeyboardState(was)
            u.AttachThreadInput(me, them, False)
        self.stuck = any(was[m] & 0x80 for m in MODS)

    def spot(self, x, y):
        p = w.POINT(round(x), round(y))
        u.ScreenToClient(self.hwnd, c.byref(p))
        return (p.y & 0xFFFF) << 16 | p.x & 0xFFFF

    def send(self, messages, hold=()):
        """Posted, unless keys are to be held with it, or he holds one that must not count: then the window is told so for that moment only."""
        if not hold and not self.stuck and not any(u.GetAsyncKeyState(m) & 0x8000 for m in MODS[:3]):
            for m in messages:
                u.PostMessageW(self.hwnd, *m)
            return
        them, me, out = u.GetWindowThreadProcessId(self.hwnd, None), k.GetCurrentThreadId(), c.c_size_t()
        was = (c.c_ubyte * 256)()
        joined = u.AttachThreadInput(me, them, True)
        try:
            if joined:
                u.GetKeyboardState(was)
                now = (c.c_ubyte * 256)(*was)
                for m in MODS:
                    now[m] = 0
                for h in hold:
                    now[HOLD[h][0]] = 0x80
                u.SetKeyboardState(now)
                try:
                    for m in messages:
                        u.SendMessageTimeoutW(self.hwnd, *m, 2, 800, c.byref(out))
                finally:
                    u.SetKeyboardState(was)
                return
            raise Trouble("the window does not take shortcuts right now")
        finally:
            if joined:
                u.AttachThreadInput(me, them, False)

    def key(self, name, hold=()):
        """Only the key itself, without a letter: for shortcuts."""
        code = CODES.get(name) or ord(name.upper())
        scan, wide = u.MapVirtualKeyW(code, 0), 1 << 24 if code in range(33, 41) or code == 46 else 0
        down, up = (0x104, 0x105) if "alt" in hold and "ctrl" not in hold else (0x100, 0x101)
        self.send([(down, code, 1 | scan << 16 | wide), (up, code, 1 | scan << 16 | wide | 3 << 30)], hold)

    def move(self, x, y, keys=0, hold=(), show=True):
        self.send([(0x200, keys | sum(HOLD[h][1] for h in hold), self.spot(x, y))], hold)
        if show and time.perf_counter() - self.shown > .016:
            self.shown = time.perf_counter()
            self.show(round(x), round(y), bool(keys))

    def press(self, x, y, button="left", times=1, hold=()):
        down, up, flag = BUTTONS[button]
        held, at = sum(HOLD[h][1] for h in hold), self.spot(x, y)
        self.move(x, y, hold=hold)
        time.sleep(.01)
        for n in range(times):
            double = down + 2 if n % 2 else down
            self.send([(double, flag | held, at)], hold)
            time.sleep(.01)
            self.send([(up, held, at)], hold)
            time.sleep(.01)
        self.show(round(x), round(y), False)

    def stroke(self, points, ms=260, button="left", hold=(), ease=EASE, rest=.012):
        """Press, along the points, release. Whatever happens on the way, the button does not stay down."""
        down, up, flag = BUTTONS[button]
        held, steps = sum(HOLD[h][1] for h in hold if h != "space"), max(3, round(ms / 8))
        space, hold = "space" in hold, tuple(h for h in hold if h != "space")
        far = [0.0]
        for a, b in zip(points, points[1:]):
            far.append(far[-1] + math.dist(a, b))
        xs, ys, where = [p[0] for p in points], [p[1] for p in points], [far[-1] * ease(n / steps) for n in range(1, steps + 1)]
        path = list(zip(np.interp(where, far, xs), np.interp(where, far, ys))) if far[-1] else [points[-1]] * 2
        scan = u.MapVirtualKeyW(32, 0)
        if space:
            self.send([(0x100, 32, 1 | scan << 16)])
            time.sleep(.03)
        self.move(*points[0], hold=hold)
        time.sleep(rest / 2)
        at = points[0]
        self.send([(down, flag | held, self.spot(*at))], hold)
        try:
            time.sleep(rest)
            due = time.perf_counter()
            for at in path:
                self.going()
                self.move(*at, flag, hold)
                due += ms / 1000 / steps
                time.sleep(max(0, due - time.perf_counter()))
            time.sleep(rest)
        finally:
            self.send([(up, held, self.spot(*at))], hold)
            if space:
                self.send([(0x101, 32, 1 | scan << 16 | 3 << 30)])
            self.show(round(at[0]), round(at[1]), False)

    def wheel(self, turns, x, y, hold=(), sideways=False):
        at = (round(y) & 0xFFFF) << 16 | round(x) & 0xFFFF
        self.send([(0x20E if sideways else 0x20A, (round(turns * 120) & 0xFFFF) << 16 | sum(HOLD[h][1] for h in hold), at)], hold)


class Real:
    """His own mouse, for what ignores messages. The moment he moves it himself he has it back, and at the end it is where he left it."""

    def __init__(self, layer=None):
        self.do = layer or Layer()

    def stroke(self, points, ms=400, button="left", going=lambda: None):
        do, home, down = self.do, self.do.where(), False
        steps, far = max(4, round(ms / 8)), [0.0]
        for a, b in zip(points, points[1:]):
            far.append(far[-1] + math.dist(a, b))
        at = [far[-1] * EASE(n / steps) for n in range(steps + 1)]
        path = [(round(x), round(y)) for x, y in zip(np.interp(at, far, [p[0] for p in points]), np.interp(at, far, [p[1] for p in points]))]
        taken = lambda want: math.dist(do.where(), want) > 6
        try:
            do.move(*path[0])
            do.wait(.03)
            if taken(path[0]):
                home = None
                raise Trouble("you moved the mouse, so I left it to you")
            do.button(button, True)
            down = True
            for last, p in zip(path, path[1:]):
                going()
                if taken(last):
                    home = None                 # it is his again: not even back to where it was
                    raise Trouble("you moved the mouse, so I left it to you")
                do.move(*p)
                do.wait(ms / 1000 / steps)
        finally:
            if down:
                do.button(button, False)
            if home:
                do.move(*home)


class Layer:
    """Real pointer input. Everything that touches it is in these four lines."""
    where = staticmethod(lambda: (lambda p: (u.GetCursorPos(c.byref(p)), (p.x, p.y))[1])(w.POINT()))
    move = staticmethod(lambda x, y: u.SetCursorPos(x, y))
    button = staticmethod(lambda name, down: u.mouse_event(dict(left=(4, 2), right=(16, 8), middle=(64, 32))[name][down], 0, 0, 0, 0))
    wait = staticmethod(time.sleep)


class Clip:
    """The clipboard, borrowed for a moment and given back as it was. If he copies something meanwhile, his new copy stays."""
    LOST = {"FileContents", "Embed Source", "Embedded Object"}          # only its owner can hand these out, so they could not be given back
    owing = None                                                        # the last one, while an answer to it is still to come
    QUIET = {"ExcludeClipboardContentFromMonitorProcessing": b"\1", "CanIncludeInClipboardHistory": bytes(4), "CanUploadToCloudClipboard": bytes(4)}

    def open(self):
        for _ in range(100):
            if u.OpenClipboard(None):
                return
            time.sleep(.005)
        raise Trouble("another program is holding the clipboard")

    def __enter__(self):
        self.kept, number, name, last = [], 0, c.create_unicode_buffer(200), Clip.owing
        self.owed, self.done, Clip.owing = 0, threading.Event(), None   # owed: how often an app was asked to copy and has not done it yet
        if last:
            last.done.set()
            last.watcher.join(2)
            self.owed = last.owed
        self.open()
        try:
            while number := u.EnumClipboardFormats(number):
                called = name.value if number >= 0xC000 and u.GetClipboardFormatNameW(number, name, 200) else ""
                if called in self.LOST:
                    raise Trouble("the clipboard holds something I could not give back")
                if number in (2, 3, 9) or 0x80 <= number <= 0x8E or 0x200 <= number <= 0x3FF or called in ("DataObject", "Ole Private Data"):
                    continue                    # Windows makes these again out of the others
                h = u.GetClipboardData(number)
                if h and number == 14:
                    self.kept.append((14, g.CopyEnhMetaFileW(h, None)))
                elif h:
                    size, at = k.GlobalSize(h), k.GlobalLock(h)
                    if at:
                        self.kept.append((number, c.string_at(at, size)))
                        k.GlobalUnlock(h)
        finally:
            u.CloseClipboard()
        self.seen = u.GetClipboardSequenceNumber()
        return self

    def fill(self, things):
        self.open()
        try:
            u.EmptyClipboard()
            for number, data in things:
                if number == 14:
                    data = g.CopyEnhMetaFileW(data, None)
                elif isinstance(data, bytes):
                    h = k.GlobalAlloc(2, len(data) or 1)
                    c.memmove(k.GlobalLock(h), data, len(data))
                    k.GlobalUnlock(h)
                    data = h
                u.SetClipboardData(number, data)
        finally:
            u.CloseClipboard()
        self.seen = u.GetClipboardSequenceNumber()

    def put(self, text):
        self.fill([(13, (text + "\0").encode("utf-16-le"))] + [(u.RegisterClipboardFormatW(n), v) for n, v in self.QUIET.items()])

    def text(self):
        self.open()
        try:
            h = u.GetClipboardData(13)
            at = h and k.GlobalLock(h)
            value = c.wstring_at(at) if at else ""
            if at:
                k.GlobalUnlock(h)
            return value
        finally:
            u.CloseClipboard()

    def copied(self, press, wait=.5):
        """What the app copies when asked to, or None if it copied nothing."""
        if self.owed:                                                   # an old answer must not pass for the new one
            self.late(.1)
        was, end = u.GetClipboardSequenceNumber(), time.perf_counter() + wait
        self.owed += 1
        press()
        while u.GetClipboardSequenceNumber() == was:
            if time.perf_counter() > end:
                return None
            time.sleep(.002)
        self.owed -= 1
        value = self.text()
        if value.startswith('{"type":"excalidraw'):
            self.seen = u.GetClipboardSequenceNumber()
        return value

    def late(self, wait):
        """What was asked for and comes after all: off the clipboard again, and his own things back on it."""
        end = time.perf_counter() + wait
        while self.owed and time.perf_counter() < end:
            stop = self.done.wait(.01)
            if (now := u.GetClipboardSequenceNumber()) != self.seen:
                if not self.text().startswith('{"type":"excalidraw'):
                    self.owed = 0                                       # he copied something himself: that stays
                    return
                self.owed, self.seen = self.owed - 1, now
                self.fill(self.kept)
            if stop:
                return

    def __exit__(self, *_):
        if u.GetClipboardSequenceNumber() == self.seen:
            self.fill(self.kept)
        if self.owed:                                                   # a PC that is very busy: it may still come, long after we are done here
            Clip.owing, self.watcher = self, threading.Thread(target=self.late, args=(10,), daemon=True)
            self.watcher.start()


# ---- looking ----------------------------------------------------------------
def picture(hwnd):
    """The window as it looks, also behind other windows. Rows of blue, green, red."""
    r = w.RECT()
    u.GetWindowRect(hwnd, c.byref(r))
    wide, high = r.right - r.left, r.bottom - r.top
    head = (c.c_uint32 * 10)(40, wide, -high & 0xFFFFFFFF, 1 | 32 << 16)
    bits, dc = c.c_void_p(), u.GetWindowDC(hwnd)
    mine = g.CreateCompatibleDC(dc)
    sheet = g.CreateDIBSection(dc, head, 0, c.byref(bits), None, 0)
    old = g.SelectObject(mine, sheet)
    try:
        if not u.PrintWindow(hwnd, mine, 2):
            raise Trouble("I cannot see this window")
        return np.frombuffer(c.string_at(bits, wide * high * 4), np.uint8).reshape(high, wide, 4)[:, :, :3], (r.left, r.top)
    finally:
        g.SelectObject(mine, old), g.DeleteObject(sheet), g.DeleteDC(mine), u.ReleaseDC(hwnd, dc)


def paper(image):
    """The colour of the board itself: the one that is there most."""
    part = image[::8, ::8]
    flat = (part >> 3).reshape(-1, 3) @ np.array([1, 32, 1024])
    return part.reshape(-1, 3)[(flat == np.bincount(flat).argmax()).argmax()]


def empty(image, need, cell=20):
    """The roomiest rectangle in which nothing is drawn, at least `need` big, as (x, y, w, h). A faint grid of dots does not count."""
    high, wide = image.shape[0] // cell, image.shape[1] // cell
    part = image[:high * cell:2, :wide * cell:2]            # every other pixel will do
    flat = (part[::4, ::4] >> 3).reshape(-1, 3) @ np.array([1, 32, 1024])
    paper = np.bincount(flat).argmax()
    paper = part[::4, ::4].reshape(-1, 3)[(flat == paper).argmax()]
    busy = (np.maximum(part, paper) - np.minimum(part, paper) > 14).any(2).reshape(high, cell // 2, wide, cell // 2).mean((1, 3)) > .035
    best, up = None, np.zeros(wide, int)
    for y in range(high):
        up = np.where(busy[y], 0, up + 1)
        stack = []
        for x in range(wide + 1):
            h, first = (up[x] if x < wide else 0), x
            while stack and stack[-1][1] >= h:
                first, tall = stack.pop()
                a, b = (x - first) * cell, tall * cell
                if a >= need[0] and b >= need[1] and (best is None or min(a, 1.7 * b) * b > best[0]):
                    best = min(a, 1.7 * b) * b, (first * cell, (y + 1) * cell - b, a, b)
            stack.append((first, h))
    return best and best[1]


# ---- a drawing, as things a hand can draw -----------------------------------
TOOL = dict(box="r", note="r", ellipse="o", cloud="o", diamond="d")
SORT = dict(r="rectangle", o="ellipse", d="diamond")
FILL = dict(lime=("z", "#b2f2bb"), white=("q", "transparent"), amber=("c", "#ffec99"), red=("b", "#ffc9c9"), blue=("s", "#a5d8ff"), violet=("d", "#d0bfff"), grey=("e", "#e9ecef"))
INK = dict(lime="#2f9e44", white="#1e1e1e", amber="#f08c00", red="#e03131", blue="#1971c2", violet="#6741d9", grey="#868e96")


def plan(shapes, wide, high):
    """The scene laid out on a sheet this big, as shapes, links, pen lines and words, in the order they are drawn."""
    from scene import NODES, Scene, clean, box_of
    sheet, out = Scene(dict(screen=(0, 0, wide, high), window=(0, 0, wide, high))), []
    links, things = [], {}

    def thing(name, kind, text, tone, dash=False):
        things[name] = dict(k=kind, id=name, box=sheet.at[name], text=" ".join(str(text or "").split()), tone=tone or "white", dash=dash)
        out.append(things[name])
    for raw in shapes if isinstance(shapes, list) else [shapes]:
        s = clean(raw)
        flow = bool(s) and s["k"] == "flow"
        sheet.frames.update(screen=(0, 0, wide / 1.4, high / 1.3) if flow else (0, 0, wide, high))
        made = sheet.place([raw])
        if not s or not made or s["k"] in ("erase", "clear", "board"):
            continue
        parts, name = made[0]["parts"], made[0]["id"]
        if s["k"] in NODES:
            thing(name, s["k"], s.get("text"), s["tone"] or ("amber" if s["k"] == "note" else None), bool(s.get("dash")))
        elif flow:
            ids, own = [], []
            for n in s.get("nodes") or []:
                v = (n.get("id") or n.get("text"), n.get("text") or n.get("label"), n.get("tone")) if isinstance(n, dict) else tuple(n) if isinstance(n, (list, tuple)) else (n, n)
                ids.append(str(v[0]))
                thing(ids[-1], "box", v[1] if len(v) > 1 and v[1] else v[0], next((clean(dict(k="box", tone=t))["tone"] for t in v[2:3] if t), None) or (None if len(ids) > 1 else "lime"))
            for d in s.get("edges") or list(zip(ids, ids[1:])):
                v = (d.get("from"), d.get("to"), d.get("text") or d.get("label")) if isinstance(d, dict) else tuple(d)
                if len(v) > 1 and str(v[0]) in things and str(v[1]) in things and v[0] != v[1]:
                    own.append(dict(k="link", a=str(v[0]), b=str(v[1]), text=str((v[2] if len(v) > 2 else "") or ""), head=True))
            loosen([things[i] for i in ids], own, things, wide, high)
            links += own
        elif s["k"] in ("arrow", "line") and str(s.get("from")) in things and str(s.get("to")) in things:
            links.append(dict(k="link", a=str(s["from"]), b=str(s["to"]), text=str(s.get("text") or ""), head=s["k"] == "arrow", tone=s["tone"], dash=bool(s.get("dash"))))
        else:
            for p in parts:
                if p["k"] == "ink":
                    out += [dict(k="pen", points=list(zip(line[::2], line[1::2])), tone=p["c"], thin=p.get("w", 3) < 2, faint=p.get("a", 1) < .5) for line in p["p"] if len(line) > 3]
                elif p["k"] == "fill":
                    out += [dict(k="area", points=list(zip(line[::2], line[1::2])), tone=p["c"]) for line in p["p"]]
                elif p["k"] == "text":
                    out.append(dict(k="text", box=box_of(p), text=p["v"], size=p["s"], tone=p["c"]))
    pairs = {(x["a"], x["b"]) for x in links}
    for x in links:
        x["points"] = route(things[x["a"]]["box"], things[x["b"]]["box"], [t["box"] for n, t in things.items() if n not in (x["a"], x["b"])], (x["b"], x["a"]) in pairs)
        x["tone"] = x.get("tone") or "white"
    for t in things.values():               # a frame around other things has to be drawn first
        t["holds"] = any(o is not t and t["box"][0] < o["box"][0] and t["box"][1] < o["box"][1] and t["box"][2] > o["box"][2] and t["box"][3] > o["box"][3] for o in things.values())
    out.sort(key=lambda i: 0 if i["k"] == "area" or i.get("holds") else 1)
    return out + links


def loosen(nodes, links, things, wide, high):
    """Hand lettering is wider than what the layout was made for: bigger boxes, and between them room for the words on the arrows."""
    mid = {t["id"]: ((t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2) for t in nodes}
    half = {t["id"]: ((t["box"][2] - t["box"][0]) * .62 + 14, (t["box"][3] - t["box"][1]) * .5 + 8) for t in nodes}
    grow = []
    for i, limit in ((0, wide), (1, high)):
        room = lambda x: (11.5 * len(x["text"]) + 62 if x["text"] else 60) if i == 0 else 78 if x["text"] else 50
        far = [(abs(mid[x["a"]][i] - mid[x["b"]][i]), half[x["a"]][i] + half[x["b"]][i] + room(x)) for x in links if abs(mid[x["a"]][1 - i] - mid[x["b"]][1 - i]) < 1 or i == 0]
        want = max([1.15] + [need / d for d, need in far if d > 40])
        spread = max(m[i] for m in mid.values()) - min(m[i] for m in mid.values())
        grow.append(max(1, min(want, (limit - 2 * max(h[i] for h in half.values())) / spread if spread else 1)))
    for t in nodes:
        (x, y), (a, b) = mid[t["id"]], half[t["id"]]
        x, y = x * grow[0], y * grow[1]
        t["box"] = (x - a, y - b, x + a, y + b)


def route(a, b, others, both):
    """From side to side, and around whatever stands in between."""
    gap, mid = 6, lambda box, i: (box[i] + box[i + 2]) / 2
    i = 0 if max(b[0] - a[2], a[0] - b[2]) >= max(b[1] - a[3], a[1] - b[3]) else 1          # which way they lie apart: beside or below each other
    j, ahead = 1 - i, mid(b, i) > mid(a, i)

    def free(p, q):
        return not any(o[0] - 10 < p[0] + (q[0] - p[0]) * n / 30 < o[2] + 10 and o[1] - 10 < p[1] + (q[1] - p[1]) * n / 30 < o[3] + 10 for o in others for n in range(31))
    shift = (.2 if ahead else -.2) * min(a[j + 2] - a[j], b[j + 2] - b[j]) if both else 0
    p, q = [0, 0], [0, 0]
    p[i], q[i] = (a[i + 2] + gap, b[i] - gap) if ahead else (a[i] - gap, b[i + 2] + gap)
    p[j], q[j] = mid(a, j) + shift, mid(b, j) + shift
    if free(p, q):
        return [tuple(p), tuple(q)]
    p[i], q[i] = mid(a, i), mid(b, i)
    for deep in range(50, 420, 15):             # below, else above; as flat as it can be
        for side, way in ((j + 2, 1), (j, -1)):
            p[j], q[j], m = a[side] + way * gap, b[side] + way * gap, [0, 0]
            m[i], m[j] = (p[i] + q[i]) / 2, (max if way > 0 else min)(a[side], b[side]) + way * deep
            if free(p, m) and free(m, q):
                return [tuple(p), tuple(m), tuple(q)]
    return [tuple(p), tuple(q)]


def edges(items):
    """The rectangle all of it fits in."""
    pts = [p for i in items for p in (i.get("points") or [i["box"][:2], i["box"][2:]])]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def real(items, dx=0, dy=0):
    """The same as Excalidraw's own shapes. It works out the text and ties the arrows itself."""
    out = []
    for n, i in enumerate(items):
        tone, solid = i["tone"], dict(fillStyle="solid", strokeWidth=2, roughness=1)
        if i["k"] in ("link", "pen", "area"):
            x, y = i["points"][0]
            s = dict(solid, x=x + dx, y=y + dy, points=[[round(p - x, 1), round(q - y, 1)] for p, q in i["points"]], strokeColor=INK[tone])
            s["width"], s["height"] = (max(p[a] for p in s["points"]) - min(p[a] for p in s["points"]) for a in (0, 1))
            if i["k"] == "link":
                s.update(type="arrow", roundness=dict(type=2), endArrowhead="arrow" if i["head"] else None, start=dict(id=i["a"]), end=dict(id=i["b"]), strokeStyle="dashed" if i.get("dash") else "solid")
                s.update(label=dict(text=i["text"])) if i["text"] else None
            elif i["k"] == "pen":
                s.update(type="freedraw", id=f"p{n}", pressures=[], simulatePressure=True, backgroundColor="transparent", angle=0, opacity=40 if i.get("faint") else 100, strokeWidth=.5 if i.get("thin") else 1, groupIds=[],
                         strokeStyle="solid", seed=n + 1, version=1, versionNonce=n, isDeleted=False, boundElements=None, link=None, locked=False, frameId=None, roundness=None, lastCommittedPoint=None, updated=1)
            else:
                s.update(type="line", points=s["points"] + [[0, 0]], strokeColor="transparent", backgroundColor=FILL[tone][1])
            out.append(s)
            continue
        x0, y0, x1, y1 = i["box"]
        if i["k"] == "text":
            out.append(dict(type="text", x=x0 + dx, y=y0 + dy, text=i["text"], fontSize=round(i["size"]), strokeColor=INK[tone]))
            continue
        s = dict(solid, type=SORT[TOOL.get(i["k"], "r")], id=i["id"], x=x0 + dx, y=y0 + dy, width=x1 - x0, height=y1 - y0, backgroundColor=FILL[tone][1], strokeColor=INK["white"], strokeStyle="dashed" if i.get("dash") else "solid")
        if i["k"] in ("box", "diamond"):
            s["roundness"] = dict(type=3 if i["k"] == "box" else 2)
        if i["text"]:
            s["label"] = dict(text=i["text"], **(dict(verticalAlign="top") if i.get("holds") else {}))
        out.append(s)
        if i["k"] == "cylinder":
            lid = min(26, (y1 - y0) * .3)
            s["groupIds"] = [i["id"] + "g"]
            out.append(dict(solid, type="ellipse", x=x0 + dx, y=y0 + dy - lid / 2, width=x1 - x0, height=lid, backgroundColor=FILL[tone][1], strokeColor=INK["white"], groupIds=s["groupIds"]))
    return out


class Excalidraw:
    """The tools of excalidraw.com, used the way a very quick hand uses them, and its own copies to see what came of it."""

    def __init__(self, page, pen):
        self.page, self.pen, self.gap, self.tone = page, pen, .02, None
        page.read()
        rows = {r["label"]: r for r in page.body if r["role"] in ("Button", "RadioButton")}
        tool = rows.get("Rectangle") or rows.get("Selection")
        if not tool or not page.doc:
            raise Trouble("Excalidraw is not ready, or something is open in front of its canvas")
        b, zoom = page.doc.CurrentBoundingRectangle, next((m[1] for m in (re.match(r"(?:Reset )?[Zz]oom: ?(\d+)%", x) for x in rows) if m), "100")
        self.css = (tool["at"][3] - tool["at"][1]) / 38                     # screen pixels in one of the page's own
        self.unit = self.css * int(zoom) / 100                              # and in one of the drawing's
        side = 232 if (b.right - b.left) / self.css > 900 else 16           # the panel with the colours comes up there
        self.area = (b.left + side * self.css, b.top + 92 * self.css, b.right - 24 * self.css, b.bottom - 74 * self.css)
        if page.cursor() and page.cursor()["role"] == "Edit":               # he was writing on the board: that is kept
            pen.key("escape")
            time.sleep(.05)

    def rest(self, much=1.0):
        self.pen.going()
        time.sleep(self.gap * much)

    def held(self, clip, wait=1.2):
        """What is marked. With nothing marked the board gives no answer at all."""
        try:
            return json.loads(clip.copied(lambda: self.pen.key("c", ("ctrl",)), wait))["elements"]
        except (TypeError, ValueError, KeyError):
            return []

    def copy(self, clip):
        """Everything on the board."""
        def press():
            self.pen.key("a", ("ctrl",))
            self.pen.key("c", ("ctrl",))
        t = time.perf_counter()
        for wait in (.5, 1.2, 3):
            text = clip.copied(press, wait)
            if text is not None:
                break
            x0, _, x1, y1 = self.area                                       # the page only listens once its canvas was touched
            self.pen.key("escape")
            self.pen.press(x1 - 4 * self.css, y1 - 4 * self.css)
        try:
            found = json.loads(text)["elements"]
        except (TypeError, ValueError, KeyError):
            raise Trouble("Excalidraw did not say what is on the board")
        self.gap = max(.016, min(.07, .6 * (time.perf_counter() - t)))      # a busy PC needs longer pauses
        return found

    def tool(self, key):
        self.pen.key(key)
        self.rest()

    def pick(self, tone):
        """The fill for the next shapes, from the little palette and its own letters."""
        if tone != self.tone:
            self.pen.key("g")
            self.rest(2.5)
            self.pen.key(FILL[tone][0])
            self.rest()
            self.pen.key("escape")
            self.rest()
            self.tone = tone

    def label(self, text):
        self.pen.key("enter")
        self.rest(1.5)
        self.page.chars(text)
        self.rest()
        self.pen.key("escape")
        self.rest(.6)

    def draw(self, items, at, clip):
        """One after the other, with its own tools. What they cannot do is pasted in its turn."""
        put = lambda p: (at[0] + p[0] * self.unit, at[1] + p[1] * self.unit)
        for i in items:
            self.pen.going()
            if i["k"] in TOOL and not i.get("dash") and not i.get("holds"):
                (x0, y0), (x1, y1) = put(i["box"][:2]), put(i["box"][2:])
                self.tool(TOOL[i["k"]])
                self.pick(i["tone"])
                self.pen.stroke([(x0, y0), (x1, y1)], 90)
                self.rest(.6)
                self.label(i["text"]) if i["text"] else None
            elif i["k"] == "link" and i["head"] and not i.get("dash"):
                self.tool("a")
                pts = [put(p) for p in i["points"]]
                self.pen.stroke([pts[0], pts[-1]], 90)
                self.rest(.6)
                if len(pts) > 2:                # around something: pulled aside by its middle
                    self.rest()
                    self.pen.stroke([((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2), pts[1]], 120)
                    self.rest()
                self.label(i["text"]) if i["text"] else None
            elif i["k"] == "pen" and i["tone"] == "white" and not i.get("thin"):
                self.tool("p")
                pts = [put(p) for p in i["points"]]
                far = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
                self.pen.stroke(pts, max(60, far / self.css / 9 * 8), ease=EVEN)
                self.rest(.3)
            else:
                x0, y0, x1, y1 = edges([i])
                self.paste([i], put(((x0 + x1) / 2, (y0 + y1) / 2)), clip)
                self.rest(1.5)

    def paste(self, items, middle, clip, first=True, ready=False):
        clip.put(json.dumps(dict(type="excalidraw/clipboard" if ready else "excalidraw-api/clipboard", elements=items if ready else real(items))))
        if first:
            self.tool("r")                      # with a tool in hand the welcome text is not in the way
        self.pen.move(*middle)
        self.rest(.6)
        self.pen.key("v", ("ctrl",))

    def tidy(self):
        self.pen.key("escape")
        if self.tone not in (None, "white"):
            self.tool("r")
            self.pick("white")
        self.pen.key("v")

    def roll(self, dx):
        """The board moves over, the way a hand pulls it with the wheel button."""
        x0, y0, x1, y1 = self.area
        far, y = min(abs(dx), x1 - x0 - 8), y1 - 6 * self.css
        a, b = (x1 - 4, x1 - 4 - far) if dx > 0 else (x0 + 4, x0 + 4 + far)
        self.pen.stroke([(a, y), (b, y)], 170, "middle")

    def scale(self, much):
        """As large as this, in the board's own steps of ten percent."""
        self.pen.key("0", ("ctrl",))
        self.unit = self.css
        self.zoom(much)
        time.sleep(.12)

    def zoom(self, much):
        """Nearer or further, around the middle of the window. Gives how much larger things are now."""
        was = round(10 * self.unit / self.css)
        now = max(4, min(16, math.floor(much * 10 + 1e-6)))
        for _ in range(abs(now - was)):
            self.pen.key("plus" if now > was else "minus", ("ctrl",))
        self.unit = self.css * now / 10
        return now / was

    def room(self, need):
        """The middle of an empty stretch at least this big, in screen pixels, or nothing."""
        image, (left, top) = picture(self.page.at["window_id"])
        if image[::8, ::8].min() == image[::8, ::8].max():               # not even the toolbar is on it: no picture, which is not the same as an empty board
            raise Trouble("Windows gives me no picture of the board right now, so I cannot see where there is room; bring it to the front")
        x0, y0, x1, y1 = (round(v) for v in self.area)
        found = empty(image[y0 - top:y1 - top, x0 - left:x1 - left], need)
        return found and (x0 + found[0] + found[2] / 2, y0 + found[1] + found[3] / 2, found[2], found[3])

    def places(self, box, known, clip):
        """Where a rectangle of the board is on the screen: two small boxes are put down, asked where they are, and taken away again."""
        a0, b0, a1, b1 = self.area
        spots, found = [(a0 + .1 * (a1 - a0), b0 + .1 * (b1 - b0)), (a1 - .1 * (a1 - a0), b1 - .1 * (b1 - b0))], []
        for spot in spots:
            self.paste([dict(k="box", id="probe", box=(0, 0, 40, 40), text="", tone="white")], spot, clip)
            end = time.perf_counter() + 3
            while True:                         # it is in hand as soon as it is there
                time.sleep(.1)
                probe = [e for e in self.held(clip, .35) if e["id"] not in known]
                if len(probe) == 1:
                    break
                if time.perf_counter() > end:
                    raise Trouble("I could not find my drawing on the board")
            for _ in range(5):
                self.pen.key("delete")
                self.rest(2)
                if not self.held(clip, .12):
                    break
            at = reach(probe)
            found.append(((at[0] + at[2]) / 2, (at[1] + at[3]) / 2))
        self.unit = (spots[1][0] - spots[0][0]) / (found[1][0] - found[0][0])       # the page only shows whole percents
        return [spots[0][k % 2] + (v - found[0][k % 2]) * self.unit for k, v in enumerate(box)]

    def blank(self, need, tries=14):
        """Look for room; if there is none, pull the board along until there is."""
        for n in range(tries):
            if spot := self.room(need):
                return spot
            self.pen.going()
            self.roll(self.area[2] - self.area[0])
            time.sleep(.05)
        raise Trouble("I found no empty part of the board")


def reach(elements):
    """The rectangle around all of these, in the board's own units."""
    xs, ys = [], []
    for e in elements:
        spots = e.get("points") or [[0, 0], [e["width"], e["height"]]]
        xs += [e["x"] + p[0] for p in spots]
        ys += [e["y"] + p[1] for p in spots]
    return min(xs), min(ys), max(xs), max(ys)


def same(a, b):
    return " ".join(str(a or "").split()).casefold() == " ".join(str(b or "").split()).casefold()


def missing(items, new):
    """What is not on the board the way it was meant: decided from the board's own copy of itself."""
    said, by, bad, left = {}, {e["id"]: e for e in new}, [], list(new)
    for e in new:
        if e["type"] == "text" and e.get("containerId"):
            said[e["containerId"]] = e.get("originalText") or e["text"]

    def take(kind, fits):
        hit = next((e for e in left if e["type"] == kind and fits(e)), None)
        left.remove(hit) if hit else None
        return hit
    names = {}
    for i in items:
        if i["k"] not in ("link", "pen", "area", "text"):
            hit = take(SORT[TOOL.get(i["k"], "r")], lambda e: same(said.get(e["id"]), i["text"]) and e["backgroundColor"] == FILL[i["tone"]][1])
            names[i["id"]] = hit and hit["id"]
            bad += [] if hit else [i["text"] or i["k"]]
    for i in items:
        if i["k"] == "link":
            tied = lambda e: [(e.get(x) or {}).get("elementId") for x in ("startBinding", "endBinding")] == [names.get(i["a"]), names.get(i["b"])]
            bad += [] if take("arrow", lambda e: tied(e) and same(said.get(e["id"]), i["text"])) else [f"the arrow {i['text'] or i['a'] + ' to ' + i['b']}"]
        elif i["k"] in ("pen", "area"):
            bad += [] if take(dict(pen="freedraw", area="line")[i["k"]], lambda e: True) else ["a line"]
        elif i["k"] == "text":
            bad += [] if take("text", lambda e: same(e.get("originalText") or e["text"], i["text"])) else [i["text"]]
    return bad


# ---- diagrams ---------------------------------------------------------------
class Draft:
    """A diagram being thought up, in a thread of its own. Its headline is known long before the rest."""

    def __init__(self, host, what, change="", script=""):
        ask = f"This is your diagram:\n{script}\n\nHe wants it changed: {change}\nKeep everything he did not mention. Answer with the whole new script." if change else "Asked for: " + what
        if said := "\n".join(getattr(host, "talk", list)())[-1800:]:            # "I spend 30k on staff. Draw me where the money goes": the numbers are in the talk
            ask += f"\n\nThe talk so far, the newest last. What he said in it that belongs in this diagram goes in, exactly as he said it; the rest is about other things:\n{said}"
        self.host, self.ask, self.text, self.title, self.picture, self.why = host, ask, "", None, None, ""
        self.titled, self.over = threading.Event(), threading.Event()
        threading.Thread(target=self.write, daemon=True).start()

    def write(self):
        for again in (False, True):
            try:
                self.text = ""
                self.host.brain("chart").ask(self.ask + ("\nOnly the script itself: a title line, then the things in it." if again else ""), self.feed)
                self.picture = diagram.make(self.text)
                if len(self.picture.parts) > 6:
                    break
                self.picture, self.why = None, "there was nothing in it"
            except Refused as e:                # not asked a second time
                self.why = str(e)
                break
            except Exception as e:              # cut off, or something in it that cannot be drawn
                self.why = repr(e)[:300]
            if self.why and "stopped" in self.why:
                break
        self.titled.set()
        self.over.set()

    def feed(self, more):
        self.text += more
        if not self.title and (m := re.search(r"^title:? +(.+)\n", self.text, re.M)):
            self.title = m[1].strip()
            self.titled.set()

    def stop(self):
        self.why = self.why or "stopped"
        getattr(self.host.brain("chart"), "drop", int)()


def around_all(elements):
    """The rectangle around finished elements, the way the board itself measures them."""
    xs, ys = [], []
    for e in elements:
        for a, b in e.get("points") or [(0, 0), (e["width"], e["height"])]:
            xs.append(e["x"] + a)
            ys.append(e["y"] + b)
    return min(xs), min(ys), max(xs), max(ys)


def wrong(elements, new):
    """What of a diagram is not on the board the way it was meant."""
    kinds = lambda es: {t: sum(e["type"] == t for e in es) for t in ("rectangle", "ellipse", "diamond", "line", "arrow", "text")}
    words = lambda es: sorted(" ".join(e["text"].split()) for e in es if e["type"] == "text")
    ties = lambda es: sum(bool(e.get(s)) for e in es if e["type"] == "arrow" for s in ("startBinding", "endBinding"))
    out = [f"{want - have} {t} missing" for t, want in kinds(elements).items() if (have := kinds(new)[t]) != want]
    out += ["the words"] if not out and words(elements) != words(new) else []
    return out + ([f"{ties(elements) - ties(new)} loose ends"] if not out and ties(new) < ties(elements) else [])


# ---- Paint ------------------------------------------------------------------
PAINT = "MSPaintApp"
INTO = re.compile(r"\b(?:in|on|into|onto|inside|with|using)(?: of)? (?:the |my )?(?:ms |microsoft )?paint\b(?! ?brush)", re.I)
OPENS = re.compile(r"\b(?:open|start|launch|run|pull up|bring up|get)(?: up)?(?: me)? (?:the |my )?(?:ms |microsoft )?paint\b(?! ?brush)", re.I)
OVER = re.compile(r"\b(?:on|over|across) (?:the|my) (?:screen|desktop)\b", re.I)
UNDO = 0xE12B                                                           # Edit, Undo, by Paint's own number


def sheet_of(image, box):
    """The white page inside this part of the window, as (x0, y0, x1, y1). What Paint shows around it is nearly white, but not quite."""
    a, b, x, y = (max(0, round(v)) for v in box)
    white = (image[b:y, a:x] > 252).all(2)
    if not white.any():
        raise Trouble("I do not see a white page in Paint")
    rows, columns = white.mean(1), white.mean(0)
    rows, columns = np.flatnonzero(rows > .5 * rows.max()), np.flatnonzero(columns > .5 * columns.max())
    return a + int(columns[0]), b + int(rows[0]), a + int(columns[-1]) + 1, b + int(rows[-1]) + 1


def painted(groups, size):
    """Shapes that scene.py has placed, as a PNG of this size that is clear wherever nothing is drawn. White ink is meant for a dark screen, so on paper it is black."""
    from PIL import Image, ImageDraw, ImageFont
    fine = 3                                    # drawn larger and made smaller again: smooth edges
    image = Image.new("RGBA", [fine * v for v in size], (255, 255, 255, 0))
    pen = ImageDraw.Draw(image)
    for p in (p for g_ in groups for p in g_["parts"]):
        if p["k"] == "text":
            pen.text((fine * p["x"], fine * p["y"]), p["v"], fill=p.get("col") or INK[p["c"]], font=ImageFont.truetype("segoeui.ttf", fine * p["s"]), anchor=dict(start="ls", middle="ms", end="rs")[p["at"]])
        if p["k"] not in ("ink", "fill"):
            continue
        for line in p["p"]:
            points = [(fine * a, fine * b) for a, b in zip(line[::2], line[1::2])]
            if p["k"] == "fill":
                if (p.get("col") or p["c"] != "white") and len(points) > 2:
                    pen.polygon(points, fill=p.get("col") or FILL[p["c"]][1])
                continue
            thick = max(2 * fine, round(fine * p["w"]))
            ink = p.get("col") or INK[p["c"]]
            pen.line(points, fill=ink, width=thick, joint="curve")
            for a, b in points if thick > 5 * fine else (points[0], points[-1]):       # a wide line would show cracks where it bends
                pen.ellipse((a - thick / 2, b - thick / 2, a + thick / 2, b + thick / 2), fill=ink)
    out = io.BytesIO()
    image.resize(size, Image.LANCZOS).save(out, "PNG")
    return out.getvalue()


# ---- the add-on -------------------------------------------------------------
class Strokes:
    DO = {"drag", "sketch"}
    OPEN = {"drag"}                     # other programs may use this one as well
    PROMPT = '''{"do":"drag","from":12,"to":15}               drag one thing onto another in this window. from, to and at: a control id, words on the page, or [x,y] in thousandths of the window. "edge":"before" or "after" drops it beside the target, to put a list in order. "by":[dx,dy] instead of "to" moves it that far. Only when needed: "hold":["shift"], "button":"middle"
{"do":"drag","id":7,"slide":70}               put a slider at 70 percent of its range
{"do":"drag","points":[[x,y],...]}            press, follow this line, release
{"do":"drag","select":"exact words"}          mark this text on the page
{"do":"drag","act":"double","at":5}           also the way to open a folder or file shown in File Explorer. Never click it and press enter. Also right (opens the right-click menu) and hover (shows what appears under the pointer)
{"do":"drag","act":"pan","way":"right"}       look further right, left, up or down on a canvas or map; "blank" goes to an empty part of the board. {"do":"drag","act":"zoom","way":"in"} in, out or fit. {"do":"drag","act":"undo"} or redo on a canvas
{"do":"sketch","diagram":"how DNS works, for a beginner"}    a finished diagram inside Excalidraw: anything with a topic. A designer who knows the craft picks the form, writes the title and draws it. Say what it is about in his own words, with every fact, name and number he gave or that is on the screen and belongs in it. It cannot see the screen or this talk. Never say how it should look unless he did
{"do":"sketch","change":"add a cache in front of the database"}    changes your last diagram: more, less, simpler, other words or colours
{"do":"sketch","picture":"a cat"}            draws it on the page inside Paint, and opens Paint if it has to. Anything he wants drawn in or on Paint, or drawn while Paint is the current window
{"do":"sketch","scene":[{"k":"ellipse","x":350,"y":350,"w":300,"h":300,"tone":"red"}]}    only for a few plain shapes he describes one by one ("draw a red circle"), in Excalidraw or Paint. Same shapes as draw. In Paint pick no tool and no colour first, and never drag: this alone draws it
Sketch is for when Excalidraw or Paint is the current window or he names it; otherwise draw. It finds an empty place itself and never covers what is there
Dragging never touches his own mouse. Add "real":true only if he says to use his mouse. After drag and sketch end with done and no expect: they are read back for you.'''

    def __init__(self, host):
        self.host, self.halt, self.drew = host, False, ""
        self.pages = []                         # the last drawings in Paint: the window, how many pastes, where its page is, and how it looked before and after
        self.mine = []                          # the last drawings: which window, what they are called on the board, and where they were put
        self.last = None                        # the last diagram: what was asked, its script and its title
        threading.Thread(target=self.warm, daemon=True).start()

    def warm(self):
        try:
            diagram.make("title Ready\nrow\n  card a user: One\n  card b: Two\na -> b: go")     # letters and icons are read from disk once, not on his time
            getattr(self.host.brain("chart"), "warm", int)()
        except Exception:                       # no model right now: the first diagram will say so
            pass

    # ---- small parts
    def going(self):
        if self.halt:
            raise Trouble("you said stop")

    def show(self, x, y, down):
        self.host.push(t="draw", k="cursor", x=x, y=y, down=down)

    def pen(self, window):
        p = Pen(window.at["window_id"], self.show, self.going)
        p.look()
        return p

    def find(self, window, v):
        """A control's number, words on the page, or a point: where that is on the screen, and the control if it is one."""
        if isinstance(v, (list, tuple)) and len(v) == 2:
            r = w.RECT()
            c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(window.at["window_id"]), 9, c.byref(r), 16)        # without its invisible border
            return (r.left + float(v[0]) * (r.right - r.left) / 1000, r.top + float(v[1]) * (r.bottom - r.top) / 1000), None
        rows = getattr(window, "body", None) or list(window.rows.values())
        row = window.rows.get(v) if isinstance(v, int) else None
        if isinstance(v, str):
            words = lambda r: " ".join((r.get("label") or "").split()).casefold()
            want = " ".join(v.split()).casefold()
            hits = [r for r in rows if words(r) == want] or [r for r in rows if want in words(r)]
            if len(hits) > 1 and len({words(r) for r in hits}) == 1 and [r for r in hits if r["role"] != "Text"]:
                hits = [r for r in hits if r["role"] != "Text"]
            if len(hits) != 1:
                raise Trouble(f"{v!r} is there more than once" if hits else f"I do not see {v!r} here")
            row = hits[0]
        if row is None:
            raise Trouble(f"there is no control {v!r} here")
        if row.get("el"):
            return window.point(row), row
        f = row.get("frame")
        if not f:
            raise Trouble(f"I cannot tell where {row.get('label')!r} is")
        return (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2), row

    def serve(self, step, window):
        mine = step["do"] == "drag" and step.get("act") == "undo" and step.get("mine")
        if window is None and not (mine and self.pages) and not (step["do"] == "sketch" and self.meant(window, self.host.goal)):       # Paint is opened for it
            raise Trouble("there is no window in front to do that in")
        self.halt, me = False, k.GetCurrentThread()
        k.SetThreadPriority(me, 2)              # a busy PC must not make the hand stutter
        try:
            if step["do"] == "sketch":
                return self.sketch(step, window)
            act = str(step.get("act") or "")
            if act == "pan":
                return self.pan(window, str(step.get("way") or "blank"))
            if act == "zoom":
                return self.zoom(window, str(step.get("way") or "in"))
            if mine:
                at = self.drawn_in(window)
                if at is None and self.pages and not any(window is not None and m[0] == window.at["window_id"] for m in self.mine):
                    at = len(self.pages) - 1            # Paint was opened for it, and another window was current then
                return self.unsketch(window) if at is None else self.unpaint(at)
            if act in ("undo", "redo"):
                return self.undo(window, act)
            if act in ("double", "right", "hover"):
                return self.poke(window, act, step.get("at", step.get("id", step.get("from"))))
            if "slide" in step:
                return self.slide(window, step.get("id", step.get("from")), float(step["slide"]))
            if step.get("select"):
                return self.select(window, str(step["select"]))
            return self.drag(step, window)
        except Stop as e:
            raise Trouble(str(e))
        except comtypes.COMError:
            raise Trouble("the window changed while I was doing that")
        finally:
            k.SetThreadPriority(me, 0)

    def background(self, window):
        if not hasattr(window, "tap"):
            raise Trouble("that works in browsers and modern apps, not in this window")

    # ---- dragging
    def drag(self, step, window):
        page = hasattr(window, "tap")
        if step.get("points"):
            points, row = [self.find(window, p)[0] for p in step["points"]], None
            if len(points) < 2:
                raise Trouble("a line needs at least two points")
        else:
            a, row = self.find(window, step.get("from", step.get("id")))
            if step.get("by"):
                b = tuple(p + float(d) * s / 1000 for p, d, s in zip(a, step["by"], (lambda r: (r.right - r.left, r.bottom - r.top))(self.rect(window))))
            else:
                b, target = self.find(window, step.get("to"))
                if step.get("edge") and target and target.get("at"):
                    x0, y0, x1, y1 = target["at"]
                    side = .12 if step["edge"] == "before" else .88
                    b = (b[0], y0 + side * (y1 - y0)) if abs(b[1] - a[1]) >= abs(b[0] - a[0]) else (x0 + side * (x1 - x0), b[1])
            points = [a, b]
        if step.get("real"):
            if not MINE.search(self.host.said or "") and not self.host.approve("Move your own mouse for this"):
                raise Declined("I left your mouse alone")
            return Real().stroke(points, 400, step.get("button") or "left", self.going)
        if native.kind(window.at["window_id"]) == PAINT:
            raise Trouble("Paint takes no strokes from here. Use sketch, with picture for a thing or with scene for plain shapes. No tool or colour has to be picked first")
        if not page:
            if len(points) > 2 or step.get("hold"):
                raise Trouble("this window only takes that from a real mouse; say use my mouse")
            r = self.rect(window)
            (ax, ay), (bx, by) = points
            got = window.hands.call("drag", **window.at, from_x=ax - r.left, from_y=ay - r.top, to_x=bx - r.left, to_y=by - r.top, duration_ms=300)
            if not got["ok"]:
                raise Trouble("this window did not take the drag; it may need a real mouse")
            return None
        x, y = points[0]                        # Windows itself would carry a link or picture, and drop it where his own pointer is
        if any(r["role"] in ("Hyperlink", "Image") and r["at"][0] <= x <= r["at"][2] and r["at"][1] <= y <= r["at"][3] for r in window.body) and not CANVAS.search(window.url or ""):
            raise Trouble("links and pictures can only be dragged with a real mouse; if he says use my mouse, add real")
        marks = lambda: [(r["id"], r["at"], r["label"], r["value"], r["selected"]) for r in window.steady().body]
        hold = tuple(str(h).casefold() for h in ([step["hold"]] if isinstance(step.get("hold"), str) else step.get("hold") or []))
        if set(hold) - set(HOLD) - {"space"}:
            raise Trouble("only shift, ctrl, alt and space can be held")
        before, look = marks(), picture(window.at["window_id"])[0]
        far = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
        self.pen(window).stroke(points, max(200, min(500, far / 2)) if len(points) == 2 else max(200, min(2500, far)), step.get("button") or "left", hold, EASE if len(points) == 2 else EVEN, .03)
        end = time.perf_counter() + .8
        while time.perf_counter() < end:
            time.sleep(.04)
            if marks() != before:
                return None
            now = picture(window.at["window_id"])[0]
            if now.shape != look.shape or np.count_nonzero(np.abs(now[::4, ::4].astype(np.int16) - look[::4, ::4]).max(2) > 24) > 12:
                return None
        raise Trouble("I dragged it, but nothing on the page moved. Some pages only listen to a real mouse; if he says use my mouse, add real")

    def rect(self, window):
        r = w.RECT()
        u.GetWindowRect(window.at["window_id"], c.byref(r))
        return r

    def slide(self, window, name, want):
        self.background(window)
        row = self.find(window, name)[1]
        try:
            q = row["el"].GetCurrentPattern(10003).QueryInterface(pages.U.IUIAutomationRangeValuePattern)
            low, high = q.CurrentMinimum, q.CurrentMaximum
        except (comtypes.COMError, ValueError, AttributeError, TypeError):
            raise Trouble("that is not a slider I can read")
        span, pen = (high - low) or 1, self.pen(window)
        goal, tick = low + max(0, min(100, want)) / 100 * span, max(q.CurrentSmallChange or 0, span / 100)
        r = row["el"].CurrentBoundingRectangle
        wide, high_ = r.right - r.left, r.bottom - r.top
        flat, whole = wide >= high_, max(wide, high_) > 3 * min(wide, high_)
        thumb = min(wide, high_)
        spot = lambda v: (r.left + thumb / 2 + v * (wide - thumb), r.top + high_ / 2) if flat else (r.left + wide / 2, r.bottom - thumb / 2 - v * (high_ - thumb))
        a = spot((q.CurrentValue - low) / span) if whole else window.point(row)
        b = spot((goal - low) / span) if whole else (a[0] + 40, a[1])
        for _ in range(4):
            was = q.CurrentValue
            if abs(was - goal) <= tick * .75:
                return None
            pen.stroke([a, b], max(160, min(350, math.dist(a, b))), rest=.02)
            end = time.perf_counter() + .2          # it says so a moment later
            while q.CurrentValue == was and time.perf_counter() < end:
                time.sleep(.02)
            time.sleep(.03)
            if q.CurrentValue == was:               # Chrome's own kind of slider moves but does not say so until it is also set
                try:
                    q.SetValue(goal - tick if goal > low else goal + tick)
                    q.SetValue(goal)
                    time.sleep(.12)
                except comtypes.COMError:
                    pass
            now = q.CurrentValue
            if abs(now - goal) <= tick * .75:
                return None
            if now == was:
                break
            per = (math.dist(a, b) * (1 if (b[0] - a[0] if flat else a[1] - b[1]) > 0 else -1)) / (now - was)       # how far the hand goes for one of its steps
            at = b if whole else window.point(row)
            a, b = at, (at[0] + (goal - now) * per, at[1]) if flat else (at[0], at[1] - (goal - now) * per)
        raise Trouble(f"the slider stands at {round(100 * (q.CurrentValue - low) / span)} percent, not {round(want)}")

    def select(self, window, words):
        """Marks text by dragging over it, and reads back what is marked."""
        self.background(window)
        window.steady()
        text = window.doc.GetCurrentPattern(10014).QueryInterface(pages.U.IUIAutomationTextPattern)
        found = text.DocumentRange.FindText(words, False, True)
        if not found:
            raise Trouble(f"I do not see {words[:60]!r} on this page")
        found.ScrollIntoView(True) if not found.GetBoundingRectangles() else None
        flat = found.GetBoundingRectangles()
        if not flat:
            raise Trouble("that text is not on the screen")
        flat = list(flat)
        first, last, marked = flat[:4], flat[-4:], text.GetSelection()
        if marked.Length and marked.GetElement(0).GetText(9):       # a press on marked text would start to carry it away
            found.Select()
        else:
            self.pen(window).stroke([(first[0] + 1, first[1] + first[3] / 2), (last[0] + last[2] - 1, last[1] + last[3] / 2)], 260, rest=.03)
        end, got = time.perf_counter() + .6, ""
        while time.perf_counter() < end:
            time.sleep(.03)
            marked = text.GetSelection()
            got = marked.GetElement(0).GetText(4000) if marked.Length else ""
            if same(got, words):
                return None
        found.Select()
        time.sleep(.1)
        marked = text.GetSelection()
        if marked.Length and same(marked.GetElement(0).GetText(4000), words):
            return None
        raise Trouble(f"what is marked is {got[:60]!r}")

    def poke(self, window, act, at):
        if act == "double" and native.kind(window.at["window_id"]) == "CabinetWClass":
            return self.host.system.enter(window, (self.find(window, at)[1] or {}).get("label") or "")
        self.background(window)
        (x, y), row = self.find(window, at)
        pen = self.pen(window)
        if act == "hover":
            for n in (14, 6, 0):
                pen.move(x - n, y - n)
                time.sleep(.015)
            time.sleep(.15)
            window.steady()
            return None
        pen.press(x, y, "right" if act == "right" else "left", 2 if act == "double" else 1)
        time.sleep(.12)
        window.steady()

    # ---- Paint
    @staticmethod
    def meant(window, goal):
        """Does this drawing belong in Paint? When he says so, or when Paint is what he is looking at and he does not want it on the screen."""
        return bool(INTO.search(goal or "") or not OVER.search(goal or "") and OPENS.search(goal or "") or window is not None and native.kind(window.at["window_id"]) == PAINT and not OVER.search(goal or ""))

    @staticmethod
    def even(shapes, wide, high):
        """Numbers run from 0 to 1000 both ways, but a page is not square. What was given as wide as it is high comes out so, in the same place: a circle is round."""
        out = []
        for s in shapes if isinstance(shapes, list) else [shapes]:
            if isinstance(s, dict) and not s.get("tone"):
                s = dict(s, tone="black")       # what a pen does on paper
            if isinstance(s, dict) and isinstance(s.get("w"), (int, float)) and s["w"] == s.get("h"):
                now = dict(w=s["w"] * min(1, high / wide), h=s["h"] * min(1, wide / high))
                s = dict(s, **now, **{at: s[at] + (s[side] - now[side]) / 2 for at, side in (("x", "w"), ("y", "h")) if isinstance(s.get(at), (int, float))})
            out.append(s)
        return out

    def paint(self, window, what="", shapes=None):
        """A real thing, or plain shapes, on the page in Paint, one step after the other while the model still writes it. Today's Paint ignores posted strokes,
        but it takes a paste in the background and keeps what is clear in it clear. So nothing on the page is covered, and his mouse stays his."""
        if window is None or native.kind(window.at["window_id"]) != PAINT:
            window = self.host.desktop.open("Paint")
        self.halt = False                       # draw may have come here on its own
        self.host.shown, h = time.time() + 20, window.at["window_id"]
        image, page, much = self.sheet(window)
        x0, y0, x1, y1 = page
        spot = next(filter(None, (empty(image[y0:y1, x0:x1], (part * (x1 - x0), part * (y1 - y0))) for part in (.3, .2, .12))), None)       # beside a big drawing, a small one
        if not spot:
            raise Trouble("there is no room left on this page in Paint, and I draw over nothing; he can clear it or open a new one")
        x, y, wide, high = ((v + n) / much for v, n in zip(spot, (12, 12, -24, -24)))          # in the picture's own pixels: he may have zoomed
        wide, x = (1.5 * high, x + (wide - 1.5 * high) / 2) if wide > 1.5 * high else (wide, x)
        units, size = (1000, 1000 if shapes else round(1000 * high / wide)), (math.ceil(x + wide), math.ceil(y + high))
        ink, coming = scene.Scene(dict(screen=(x, y, wide, high)), 1.0, dict(screen=units)), queue.Queue()
        if shapes:
            coming.put(self.even(shapes, wide, high))
            coming.put(None)
        else:
            ask = scene.PICTURE % dict(what=json.dumps(what, ensure_ascii=False), W=units[0], H=units[1])
            threading.Thread(target=self.write_picture, args=(ask, coming), daemon=True).start()
        first, drawn, waiting, over = image, 0, [], False
        paper = scene.sheet(size)               # what the page should look like by now
        try:
            while True:
                try:
                    more = coming.get(timeout=.04)
                except queue.Empty:
                    self.going()
                    continue
                if isinstance(more, Exception):
                    self.host.log("note", text=f"the picture ended early: {more!r}"[:200])
                    if not drawn and not waiting:
                        raise Trouble(str(more) if isinstance(more, Refused) else "I could not think of a way to draw that")
                self.going()
                over = more is None or isinstance(more, Exception)
                waiting += [] if over else [g_ for g_ in ink.place(more) if any(p["k"] in ("ink", "fill", "text") for p in g_["parts"])]
                if not over and not coming.empty():
                    continue                    # it writes faster than Paint pastes, so what is ready goes in together
                # Small things, such as eyes, wait for something bigger: too few pixels would change to see that the paste is there.
                if waiting:
                    png = painted(waiting, size)
                    then, new = scene.laid(paper, png)
                    enough = new * much * much > 120
                    if enough or over and new:
                        try:
                            image, there = self.lay(h, png, image, page), True
                        except Trouble:
                            if enough:
                                raise
                            now = self.still(h, page)       # undo goes by the count, so one that did not land must not be in it: his own last step would go instead
                            image, there = now, self.other(now, image, scene.place_of(paper, then, page, much)) > 0
                        drawn, waiting, paper = drawn + there, [], then
                if over:
                    break
        finally:
            if drawn:                           # also when he said stop: what is there can still be taken back
                self.let_go(window)
                self.pages = self.pages[-9:] + [(window, drawn, page, first, self.still(h, page))]
        if not drawn:
            raise Trouble("I could not make a drawing out of that")
        self.drew = ""

    @staticmethod
    def let_go(window):
        """Paint puts down what was pasted when another tool is picked. The one he had comes back; a small window shows only two of them."""
        tools = ("RadioButton", "Button")
        his = next((r["label"] for r in window.read().rows.values() if r["role"] in tools and r.get("selected") and r.get("label") and not r["label"].startswith("Color ")), "Brushes")
        for name in ("Select", "Brushes" if his == "Select" else his):
            tool = next((i for i, r in window.read().rows.items() if r["role"] in tools and r.get("label") == name), None)
            if tool is not None:
                window.hands.call("click", **window.at, element_token=f"{window.snapshot}:{tool}")
                time.sleep(.12)

    def still(self, h, page):
        """How the window looks once Paint's own sliders, which come up beside the page or over it, have stopped moving."""
        last, end, same = picture(h)[0], time.perf_counter() + 1.5, 0
        while same < 3 and time.perf_counter() < end:
            time.sleep(.06)
            now = picture(h)[0]
            last, same = now, 0 if self.other(now, last, page) else same + 1
        return last

    @staticmethod
    def other(a, b, page):
        """How many pixels of the page differ between these two looks at the window."""
        x0, y0, x1, y1 = page
        return np.count_nonzero(np.abs(a[y0:y1, x0:x1].astype(np.int16) - b[y0:y1, x0:x1]).max(2) > 60) if a.shape == b.shape else 1e9

    def unpaint(self, n):
        """Takes the last drawing off the page in Paint. Only if nothing was done there since: Paint takes its steps back in order, and his own come first."""
        window, steps, page, first, last = self.pages[n]
        h = window.at["window_id"]
        if not u.IsWindow(w.HWND(h)):
            self.pages.pop(n)
            raise Trouble("the Paint window I drew in is closed")
        if self.other(picture(h)[0], last, page) > 40:
            raise Trouble("the page in Paint has changed since I drew on it, so I left it alone; ctrl Z in Paint goes back step by step")
        for _ in range(steps):
            before = picture(h)[0]
            u.PostMessageW(w.HWND(h), 0x111, UNDO, 0)
            end = time.perf_counter() + 2
            while self.other(now := picture(h)[0], before, page) <= 40 and time.perf_counter() < end:
                time.sleep(.03)
            if self.other(now, first, page) <= 40:      # all of it is gone: what comes next is his own
                break
        self.pages.pop(n)
        if self.other(now, first, page) > 40:
            raise Trouble("Paint did not take all of my drawing back")

    def drawn_in(self, window):
        """Which of the drawings in Paint is the last one in this window, if there is one."""
        return next((n for n in range(len(self.pages) - 1, -1, -1) if window is not None and self.pages[n][0].at["window_id"] == window.at["window_id"]), None)

    @staticmethod
    def sheet(window):
        """How the window looks, where its page is in that, and how much it is enlarged. A Paint that has just started needs a moment."""
        end = time.perf_counter() + 5
        while True:
            try:
                window.read()
                views = [r["frame"] for r in window.rows.values() if r["role"] == "Pane" and r.get("frame") and "scroll" in (r.get("actions") or [])]
                if not views:
                    raise Trouble("I do not see the page in Paint")
                f = max(views, key=lambda f: f["w"] * f["h"])
                image, (left, top) = picture(window.at["window_id"])
                page = sheet_of(image, (f["x"] - left, f["y"] - top, f["x"] - left + f["w"], f["y"] - top + f["h"]))
                zoom = [m for r in window.rows.values() if r["role"] == "Slider" and r.get("label") == "Zoom" and (m := re.match(r"\d+", str(r.get("value") or "")))]
                return image, page, int(zoom[0][0]) / 100 if zoom else 1.0
            except (Trouble, Stop):
                if time.perf_counter() > end:
                    raise
                time.sleep(.15)

    def lay(self, h, png, before, page):
        """Pastes one picture into Paint and waits until it is there. His clipboard is only borrowed for that moment."""
        x0, y0, x1, y1 = page
        with Clip() as clip:
            clip.fill([(u.RegisterClipboardFormatW("PNG"), png)] + [(u.RegisterClipboardFormatW(n), v) for n, v in Clip.QUIET.items()])
            u.PostMessageW(w.HWND(h), 0x111, 0xE125, 0)             # Edit, Paste
            end = time.perf_counter() + 3
            while time.perf_counter() < end:
                time.sleep(.03)
                now = picture(h)[0]
                if now.shape != before.shape:
                    raise Trouble("Paint's window changed its size while I was drawing")
                if np.count_nonzero(np.abs(now[y0:y1, x0:x1].astype(np.int16) - before[y0:y1, x0:x1]).max(2) > 60) > 40:
                    return now
        raise Trouble("Paint did not take the drawing")

    def write_picture(self, ask, coming):
        """The model's lines as shapes, one step of the drawing at a time."""
        held, all_ = "", []

        def feed(more):
            nonlocal held
            if self.halt:
                raise InterruptedError("stopped")
            held += more
            while "\n" in held:
                line, held = held.split("\n", 1)
                if shapes := scene.drawn(line):
                    all_.extend(shapes)
                    coming.put(shapes)
        try:
            self.host.brain("art").ask(ask, feed)
            feed("\n")
            if scene.eyeless(all_):
                self.host.brain("art").ask(scene.EYES, feed)
                feed("\n")
            coming.put(None)
        except Exception as e:
            coming.put(e)

    # ---- canvases
    def canvas(self, window):
        self.background(window)
        if not window.doc or not CANVAS.search(window.url or ""):
            window.steady()
        if not window.doc:
            raise Trouble("there is no canvas here")
        b = window.doc.CurrentBoundingRectangle
        return b, ((b.left + b.right) / 2, (b.top + b.bottom) / 2), picture(window.at["window_id"])[0]

    def moved(self, window, before, wait=.7):
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            now = picture(window.at["window_id"])[0]
            if now.shape != before.shape or np.count_nonzero(np.abs(now[::4, ::4].astype(np.int16) - before[::4, ::4]).max(2) > 24) > 12:
                return True
            time.sleep(.03)
        return False

    def pan(self, window, way):
        b, (x, y), before = self.canvas(window)
        wide, high = b.right - b.left, b.bottom - b.top
        if way == "blank":
            if "excalidraw" not in (window.url or ""):
                return self.wander(window, b)
            Excalidraw(window, self.pen(window)).blank((.72 * wide, .6 * high))
            return None
        if way not in ("left", "right", "up", "down"):
            raise Trouble("left, right, up, down or blank")
        dx, dy = dict(left=(.3, 0), right=(-.3, 0), up=(0, .28), down=(0, -.28))[way]
        self.pen(window).stroke([(x - dx * wide, y - dy * high), (x + dx * wide, y + dy * high)], 260, "middle")
        if not self.moved(window, before):
            raise Trouble("the canvas did not move, or it is empty there")

    def wander(self, window, b):
        """An empty part of any other board: look, and pull it along until there is one."""
        wide, high, pen = b.right - b.left, b.bottom - b.top, self.pen(window)
        for _ in range(12):
            image, (left, top) = picture(window.at["window_id"])
            x0, y0 = b.left - left, b.top - top
            if empty(image[y0:y0 + high, x0:x0 + wide], (.6 * wide, .55 * high)):
                return None
            self.going()
            y = b.top + .8 * high
            pen.stroke([(b.left + .8 * wide, y), (b.left + .2 * wide, y)], 200, "middle")
            time.sleep(.08)
        raise Trouble("I found no empty part of the board")

    def zoom(self, window, way):
        _, (x, y), before = self.canvas(window)
        pen = self.pen(window)
        if way == "fit":
            if "excalidraw" not in window.url:
                raise Trouble("I can only fit the drawing to the window in Excalidraw")
            pen.key("1", ("shift",))
        elif way in ("in", "out"):
            pen.move(x, y)
            for _ in range(3):
                pen.wheel(1 if way == "in" else -1, x, y, ("ctrl",))
                time.sleep(.03)
        else:
            raise Trouble("in, out or fit")
        if not self.moved(window, before):
            raise Trouble("the canvas did not zoom")

    def undo(self, window, way):
        self.background(window)
        self.canvas(window)
        row = next((r for r in window.steady().body if r["role"] == "Button" and re.match(way + r"\b", r["label"], re.I)), None)
        if row and not row["enabled"]:
            raise Trouble(f"there is nothing to {way}")
        before = picture(window.at["window_id"])[0]
        window.click(row) if row else self.pen(window).key("z" if way == "undo" else "y", ("ctrl",))
        if not self.moved(window, before):
            raise Trouble(f"nothing changed when I pressed {way}")

    def sketch(self, step, window):
        """Draws in an empty part of the board, then has Excalidraw say what is there now."""
        if step.get("picture"):
            if not self.meant(window, self.host.goal) and self.host.goal:
                raise Trouble("he did not ask for this in Paint: use draw with the same picture or with shapes, it goes over the screen")
            return self.paint(window, str(step["picture"]))
        if step.get("diagram") or step.get("change"):
            return self.diagram(step, window)
        shapes = step.get("scene") or step.get("shapes") or step.get("items")
        if not shapes:
            raise Trouble("there is nothing to draw")
        if self.meant(window, self.host.goal):
            return self.paint(window, shapes=shapes)
        if native.kind(window.at["window_id"]) == PAINT:
            raise Trouble("he wants this on the screen, not in Paint: use draw")
        self.background(window)
        if "excalidraw" not in (window.url or window.steady().url):
            raise Trouble("I can only draw inside Excalidraw so far; I can draw on the screen instead")
        x = Excalidraw(window, self.pen(window))
        x0, y0, x1, y1 = x.area
        with Clip() as clip:
            before = x.copy(clip)
            if x.unit / x.css < .6 or x.unit / x.css > 1.3:         # far in or out, the words would come out huge or tiny
                x.pen.key("0", ("ctrl",))
                x.unit = x.css
                time.sleep(.12)
            many = sum(1 + len(s.get("nodes") or []) for s in shapes if isinstance(s, dict)) > 9
            wide, high = min((x1 - x0) / x.unit - 40, 1500 if many else 1150), min((y1 - y0) / x.unit - 40, 900 if many else 680)
            items = plan(shapes, wide, high)
            if not items:
                raise Trouble("I could not make a drawing out of that")
            left, top, right, bottom = edges(items)
            need = ((right - left + 40) * x.unit, (bottom - top + 40) * x.unit)
            spot = x.blank((min(need[0], x1 - x0 - 26), min(need[1], y1 - y0 - 26))) if before else ((x0 + x1) / 2, (y0 + y1) / 2)
            at = spot[0] - (left + right) / 2 * x.unit, spot[1] - (top + bottom) / 2 * x.unit
            hand = sum(0 if i["k"] in TOOL or i["k"] == "link" else 1 for i in items)
            pens = sum(math.dist(a, b) for i in items if i["k"] == "pen" for a, b in zip(i["points"], i["points"][1:]))
            way = step.get("way") or ("paste" if len(items) > 26 or hand > 8 or pens > 2600 else "live")
            old, problem = {e["id"]: e for e in before}, None
            new = lambda: [e for e in x.copy(clip) if e["id"] not in old]
            if way == "live":
                x.draw(items, at, clip)
                time.sleep(x.gap)
                got = new()
                problem = missing(items, got)
                if problem:                                         # a slow moment swallowed a key: put the whole thing there properly instead
                    self.host.log("note", text=f"sketch: redone in one piece, {problem[:4]}")
                    a, b, c_, d = edges(items)
                    self.clean(x, clip, (at[0] + a * x.unit - 30, at[1] + b * x.unit - 30, at[0] + c_ * x.unit + 30, at[1] + d * x.unit + 30), set(old))
            if way != "live" or problem:
                x.paste(items, spot[:2], clip)
                end = time.perf_counter() + 2.5
                while True:
                    time.sleep(.06)
                    problem = missing(items, new())
                    if not problem or time.perf_counter() > end:
                        break
            now = {e["id"]: e for e in x.copy(clip)}
            x.tidy()
        hurt = [e for i, e in old.items() if i not in now or any(now[i].get(f) != e.get(f) for f in ("x", "y", "width", "height", "text", "backgroundColor", "strokeColor"))]
        if hurt:
            raise Trouble(f"{len(hurt)} of the things that were there have changed; say undo that")
        if problem:
            raise Trouble("this did not come out right: " + ", ".join(problem[:4]))
        self.mine = self.mine[-9:] + [(window.at["window_id"], {i for i in now if i not in old}, [at[n % 2] + v * x.unit for n, v in enumerate((left, top, right, bottom))])]
        self.drew = f"{sum(i['k'] in SHAPED for i in items)} shapes and {sum(i['k'] == 'link' for i in items)} arrows" if any(i["k"] == "link" for i in items) else "the drawing"
        return None

    def wait(self, event, draft):
        try:
            while not event.wait(.04):
                self.going()
            self.going()
        except Exception:
            draft.stop()
            raise

    def diagram(self, step, window):
        """Thought up by the model that knows the craft, laid out by diagram.py, drawn piece by piece in a wide empty place."""
        self.background(window)
        if "excalidraw" not in (window.url or window.steady().url):
            raise Trouble("I can only draw a diagram like that inside Excalidraw so far; open it first")
        what, change = str(step.get("diagram") or ""), str(step.get("change") or "")
        if change and not self.last:
            raise Trouble("there is no diagram of mine to change")
        draft = Draft(self.host, what, change, self.last["script"] if change else "")
        self.host.shown = time.time() + 12
        x = Excalidraw(window, self.pen(window))
        x.pen.stuck = True                      # every message is waited for: a posted one can be overtaken by one that holds ctrl
        b = window.doc.CurrentBoundingRectangle
        mid, side = ((b.left + b.right) / 2, (b.top + b.bottom) / 2), x.area[0]
        x0, y0, x1, y1 = x.area = (b.left + 24 * x.css, *x.area[1:])            # the panel with the colours is only there while something is in hand
        x.pen.key("escape")
        x.pen.press(x1 - 4 * x.css, y1 - 4 * x.css)                             # the page only listens once its canvas was touched
        with Clip() as clip:
            before = x.copy(clip)
        if change:                              # the old one stays in sight until the new one is ready
            self.wait(draft.over, draft)
            if draft.picture and any(m[0] == window.at["window_id"] and m[1] & {e["id"] for e in before} for m in self.mine[-1:]):
                self.unsketch(window)
                with Clip() as clip:
                    before = x.copy(clip)
        x.pen.key("escape")                     # after asking for everything, everything is marked
        x.rest()
        x.scale(min((x1 - side) / 1640, (y1 - y0) / 930) / x.css)
        if before:
            x.blank((.95 * (x1 - x0), .93 * (y1 - y0)))
        image, (left, top) = picture(window.at["window_id"])
        dark = paper(image[round(y0) - top:round(y1) - top, round(x0) - left:round(x1) - left]).mean() < 110
        head = None                             # the headline as it stands there now: its elements and where their middle is
        old = {e["id"] for e in before}

        def drop():
            """The headline goes again, also when it was only on its way."""
            if head:
                a, b, c_, d = around_all(head[0])
                m = 16 * x.css
                self.gone(x, (head[1][0] - (c_ - a) / 2 * x.unit - m, head[1][1] - (d - b) / 2 * x.unit - m, head[1][0] + (c_ - a) / 2 * x.unit + m, head[1][1] + (d - b) / 2 * x.unit + m), old)
        self.wait(draft.titled, draft)
        try:
            if draft.title and not draft.over.is_set():
                es = diagram.excalidraw(diagram.make("title " + draft.title), "h", dark)
                a, b, c_, d = around_all(es)
                head = es, (max(mid[0], side + (c_ - a) / 2 * x.unit), y0 + 34 * x.css + (d - b) / 2 * x.unit)
                with Clip() as clip:
                    x.paste([dict(e, customData=dict(piece=0)) for e in es], head[1], clip, ready=True)
                    x.rest(2)
            self.wait(draft.over, draft)
        except (Trouble, Stop):
            draft.stop()
            drop()
            raise
        if not draft.picture:
            drop()
            self.host.log("note", text=f"diagram: {draft.why}")
            raise Trouble(f"{draft.why}, so there is no diagram of it" if "turned that one down" in draft.why else "I could not come up with a good diagram for that; say it in other words")
        elements = diagram.excalidraw(draft.picture, "d", dark)
        parts, box = diagram.steps(elements), around_all(elements)
        named = lambda es: [e["text"] for e in es if e["type"] == "text"]
        if head and named(head[0]) != named(parts[0]):          # it reads differently in its final width
            x.pen.key("delete")
            x.rest()
            head = None
        grown = x.zoom(min((x1 - side - 20 * x.css) / (box[2] - box[0]), (y1 - y0 - 24 * x.css) / (box[3] - box[1])) / x.css)
        if head and grown != 1:
            head = head[0], tuple(m + (p - m) * grown for p, m in zip(head[1], mid))
            time.sleep(.08)
        half = (box[2] - box[0]) / 2 * x.unit
        at = [max(mid[0], min(side + half, x1 - half)) - (box[0] + box[2]) / 2 * x.unit, (y0 + y1) / 2 - (box[1] + box[3]) / 2 * x.unit]     # clear of the panel while it is drawn
        where = lambda es: tuple(at[n] + (r[n] + r[n + 2]) / 2 * x.unit for r in (around_all(es),) for n in (0, 1))
        if head:                                # the board glides until the headline is where it belongs
            far = [round(q - p) for p, q in zip(head[1], where(parts[0]))]
            if max(map(abs, far)) > 3:
                self.glide(x, far)
            else:
                far = [0, 0]
            at = [a + p + f - q for a, p, f, q in zip(at, head[1], far, where(parts[0]))]
        band = lambda m=16 * x.css: (at[0] + box[0] * x.unit - m, at[1] + box[1] * x.unit - m, at[0] + box[2] * x.unit + m, at[1] + box[3] * x.unit + m)
        with Clip() as clip:
            try:
                problem = self.pieces(x, clip, parts, elements, where, bool(head), old)
            except (Trouble, Stop):             # half a diagram is of no use to him
                self.gone(x, band(), old, clip)
                raise
            if problem:                         # a slow moment swallowed something: all of ours away, and the whole thing in one go
                self.host.log("note", text=f"diagram: put there in one piece, {problem[:4]}")
                self.clean(x, clip, band(), old)
                x.paste(elements, where(elements), clip, ready=True)
                time.sleep(.3)
                problem = wrong(elements, [e for e in x.copy(clip) if e["id"] not in old])
            now = {e["id"]: e for e in x.copy(clip)}
            x.tidy()
        far = [round(mid[0] - at[0] - (box[0] + box[2]) / 2 * x.unit), 0]
        if abs(far[0]) > 8:                     # the panel is gone: into the middle
            self.glide(x, far)
            at[0] += far[0]
        old = {e["id"]: e for e in before}
        if hurt := [e for i, e in old.items() if i not in now or any(now[i].get(f) != e.get(f) for f in ("x", "y", "width", "height", "text", "backgroundColor", "strokeColor"))]:
            raise Trouble(f"{len(hurt)} of the things that were there have changed; say undo that")
        if problem:
            raise Trouble("this did not come out right: " + ", ".join(problem[:4]))
        self.mine = self.mine[-9:] + [(window.at["window_id"], {i for i in now if i not in old}, [at[n % 2] + v * x.unit for n, v in enumerate(box)])]
        self.drew = f"“{draft.title}”" if draft.title else "the diagram"
        self.last = dict(asked=what or self.last["asked"], script=draft.text.strip(), title=draft.title or "")

    def glide(self, x, far):
        """The view moves over, like a camera."""
        a, b, c_, d = x.area
        hold = ((a + c_) / 2 - far[0] / 2, (b + d) / 2 - far[1] / 2)
        x.pen.stroke([hold, (hold[0] + far[0], hold[1] + far[1])], 220, "middle")

    def gone(self, x, band, old, clip=None):
        """After "stop": nothing of it stays, although stop holds the hand still."""
        halt, self.halt = self.halt, False
        try:
            if clip:
                return self.clean(x, clip, band, old, sure=True)
            with Clip() as clip:
                self.clean(x, clip, band, old, sure=True)
        finally:
            self.halt = halt

    def clean(self, x, clip, band, old, sure=False):
        """What was just put into this part of the window goes, and nothing else. It is gone when the board says so; `sure`: also when something was still on its way."""
        clear = 0
        for look in range(8):
            x.pen.key("escape")
            x.rest(2)
            left = {e["id"] for e in x.copy(clip)} - old
            x.pen.key("escape")                 # asking for everything marks everything
            if not left:
                clear += 1
                if clear > sure:
                    return
                time.sleep(.3)
                continue
            clear = 0
            x.pen.key("v")
            x.rest(1 + look)
            if old:                             # a band around it takes only what is wholly inside
                x.pen.stroke([band[:2], band[2:]], 120)
                x.rest(1 + look)
                held = {e["id"] for e in x.held(clip, .35)}
                if held & old:
                    x.pen.key("escape")
                    raise Trouble("this did not come out right, and I left it as it is")
            else:
                x.pen.key("a", ("ctrl",))
            if not old or held:
                x.pen.key("delete")
        raise Trouble("some of it is still on the board; say undo that")

    def pieces(self, x, clip, parts, elements, where, headed, old):
        """One thing after the other, as if drawn. Arrows pasted by themselves would not hold on to their boxes, so at the end the
        whole diagram is slid in behind the pieces, and the pieces are taken away: nothing blinks."""
        bare = lambda e, n: dict(e, groupIds=e["groupIds"] + [f"piece{n}"], customData=dict(piece=n), boundElements=[], **(dict(startBinding=None, endBinding=None) if e["type"] == "arrow" else {}))
        due = time.perf_counter()
        for n, es in enumerate(parts):
            if n or not headed:
                x.paste([bare(e, n) for e in es], where(es), clip, first=not n, ready=True)
                due = max(due + .075, time.perf_counter() + x.gap)
                time.sleep(max(0, due - time.perf_counter()))
        time.sleep(.12)
        x.paste(elements, where(elements), clip, first=False, ready=True)
        end = time.perf_counter() + 4           # it is in hand once it is there
        while True:
            x.rest(3)
            there = [e for e in x.held(clip, .35) if not (e.get("customData") or {}).get("piece", -1) >= 0]
            if len(there) >= len(elements):
                break
            if time.perf_counter() > end:
                return ["the whole of it did not arrive"]
        x.pen.key("back", ("ctrl", "shift"))
        x.rest(2)
        piece = lambda e: (e.get("customData") or {}).get("piece")

        def grips(es, put):
            """Where a press gets hold of a piece: on its words, on the middle of its lines, on the edge of its boxes."""
            lines = [dict(e, points=list(max(zip(e["points"], e["points"][1:]), key=lambda s: math.dist(*s)))) for e in es if e.get("points")]
            return [put([e]) for e in [e for e in es if e["type"] == "text"] + lines + [dict(e, height=0) for e in es if e["type"] in ("rectangle", "ellipse")]]
        handles = {n: grips(es, where) for n, es in enumerate(parts)}
        left, last, went, single = set(handles), {}, [], False
        for look in range(8):                   # looked at again each time: a slow moment can swallow a press, or put a piece there twice
            time.sleep(.04 * look)
            hold, taken = (), set()
            for n in sorted(left):
                if spots := handles.get(n):
                    spot = tuple(map(round, spots[look % len(spots)]))
                    time.sleep(max(0, last.get(spot, 0) + .6 - time.perf_counter()))         # twice within half a second is a double click, and that opens the words for writing
                    x.pen.press(*spot, hold=hold)
                    last[spot] = time.perf_counter()
                    hold = () if single else ("shift",)
                    if single:                  # one by one, when all together got hold of something else as well
                        x.rest()
                        hand = {piece(e) for e in x.held(clip, .35)}
                        taken |= hand
                        if hand and None not in hand:
                            x.pen.key("delete")
                        x.pen.key("escape")
                        x.rest()
            if not single:
                x.rest(2)
                taken = {piece(e) for e in x.held(clip)}
                if taken and None not in taken:
                    x.pen.key("delete")
                x.pen.key("escape")
            went.append((sorted(left), sorted(taken, key=str)))
            single = None in taken or look > 1
            x.rest(2)
            new = [e for e in x.copy(clip) if e["id"] not in old]
            x.pen.key("escape")
            left = {piece(e) for e in new} - {None}
            if not left:
                return wrong(elements, new)
            if whole := [e for e in new if piece(e) is None]:           # where the rest of it really is: a piece can have lost its words
                r, m = around_all(whole), where(elements)
                there = lambda es: tuple(m[i] + ((q[i] + q[i + 2]) / 2 - (r[i] + r[i + 2]) / 2) * x.unit for q in (around_all(es),) for i in (0, 1))
                handles = {n: grips([e for e in new if piece(e) == n], there) for n in left}
        return [f"{sorted(left)} of {len(handles)} pieces still there: {[(e['type'], e.get('text')) for e in new if piece(e) in left][:5]}, asked for and got: {went[-4:]}"]

    def unsketch(self, window):
        """Takes his last drawing off the board, all of it, and leaves what others put there."""
        n = next((n for n in range(len(self.mine) - 1, -1, -1) if self.mine[n][0] == window.at["window_id"]), None)
        if n is None:
            raise Trouble("there is no drawing of mine on this board")
        self.background(window)
        if "excalidraw" not in (window.url or window.steady().url):
            raise Trouble("the board I drew on is not in front")
        x = Excalidraw(window, self.pen(window))
        with Clip() as clip:
            all_ = {e["id"]: e for e in x.copy(clip)}
            _, names, place = self.mine[n]
            ours, rest = {i for i in all_ if i in names}, {i: e for i, e in all_.items() if i not in names}
            if not ours:
                self.mine.pop(n)
                raise Trouble("that drawing is already gone")
            if rest:
                for look in (0, 1, 2):
                    if look:                    # the board was moved since: all of it into view, then two small boxes, put down and taken away again, tell where everything is
                        x.pen.key("escape")
                        x.pen.key("1", ("shift",))
                        time.sleep(.45)
                        x = Excalidraw(window, x.pen)
                        ours_at, b = reach([all_[i] for i in ours]), window.doc.CurrentBoundingRectangle
                        place = x.places(ours_at, all_, clip)
                        x.pen.stroke([((place[0] + place[2]) / 2, (place[1] + place[3]) / 2), ((b.left + b.right) / 2, (b.top + b.bottom) / 2)], 120, "middle")
                        x.scale(min(1, .8 * (x.area[2] - x.area[0]) / x.css / (ours_at[2] - ours_at[0]), .8 * (x.area[3] - x.area[1]) / x.css / (ours_at[3] - ours_at[1])))      # around the middle, as large as fits: far out, a press beside it would count as a press on it
                        time.sleep(.1)
                        place = x.places(ours_at, all_, clip)
                    x.pen.key("escape")
                    x.pen.key("v")
                    x.rest()
                    m = 14 * x.unit
                    x.pen.stroke([(place[0] - m, place[1] - m), (place[2] + m, place[3] + m)], 120)
                    x.rest()
                    held = {e["id"] for e in x.held(clip, .5)}
                    if held == ours:
                        break
                else:
                    x.tidy()
                    raise Trouble("I could not take my drawing away without touching the rest, so I left it")
            x.pen.key("delete")
            x.rest(3)
            left = {e["id"]: e for e in x.copy(clip)} if rest else {}
            x.tidy()
            self.mine.pop(n)
        if ours & set(left) or any(i not in left or any(left[i].get(f) != e.get(f) for f in ("x", "y", "width", "height", "text")) for i, e in rest.items()):
            raise Trouble("taking the drawing away did not go right; ctrl Z on the board brings it back")

    # ---- without a model
    def quick(self, text, window):
        if self.drawn_in(window) is not None and (AWAY.fullmatch(text.strip()) or re.fullmatch(r"undo(?: (?:that|it|this))?", text.strip())):
            return dict(do="drag", act="undo", mine=True)
        if not CANVAS.search(getattr(window, "url", "") or ""):
            return None
        if "excalidraw" in window.url and (what := asked(text)):
            return dict(do="sketch", diagram=what)
        t = re.sub(r"^(?:ok(?:ay)?|now|please|can you|could you|just) |(?: please| for me| a (?:little )?bit| a little)+$", "", text.strip())
        if re.fullmatch(r"(?:(?:move|go|scroll|pan|take me|get) (?:over )?to |find (?:me )?)(?:a|an|some|the) (?:blank|empty|clean|clear|free) (?:area|space|spot|part|place|section)(?: (?:on|of|in) .{2,20})?", t):
            return dict(do="drag", act="pan", way="blank")
        if any(m[0] == window.at["window_id"] for m in self.mine) and AWAY.fullmatch(t):
            return dict(do="drag", act="undo", mine=True)
        if m := re.fullmatch(r"zoom (?:it )?(in|out)", t):
            return dict(do="drag", act="zoom", way=m[1])
        if re.fullmatch(r"zoom to fit|fit (?:it|everything|the drawing) (?:on|to|in) (?:the )?(?:screen|window)|show (?:me )?(?:everything|the whole (?:board|drawing|thing))", t):
            return dict(do="drag", act="zoom", way="fit")
        if m := re.fullmatch(r"(undo|redo)(?: (?:that|it|this|the last (?:one|thing)))?", t):
            return dict(do="drag", act=m[1])
        if m := re.fullmatch(r"(?:pan|move the (?:canvas|board)) (?:to the )?(left|right|up|down)", t):
            return dict(do="drag", act="pan", way=m[1])

    def around(self):
        return f"Your last diagram in Excalidraw: {self.last['title']!r}. A sketch with change changes it; "+'{"do":"drag","act":"undo","mine":true} takes all of it away, which the Undo button of the page does not.' if self.last else ""

    def told(self, step):
        if step["do"] == "sketch":
            return f"Drew {str(step['picture'])[:80]} in Paint" if step.get("picture") else "Drew it in Paint" if not self.drew else f"Drew {self.drew} in Excalidraw"
        act = step.get("act")
        if act == "pan":
            return "Moved to an empty part of the board" if step.get("way", "blank") == "blank" else f"Moved the board {step['way']}"
        if act:
            return dict(zoom=f"Zoomed {step.get('way', 'in')}", undo="Took that back", redo="Did that again", double="Double-clicked", right="Right-clicked", hover="Pointed at it").get(act, "Done")
        return f"Set the slider to {step['slide']}" if "slide" in step else "Selected the text" if step.get("select") else "Dragged it"

    def stop(self):
        self.halt = True

    def close(self):
        self.halt = True


SHAPED = {"box", "note", "ellipse", "cloud", "diamond", "cylinder"}
