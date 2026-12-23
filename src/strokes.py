"""Dragging, and drawing inside the app he is in.

In browsers and modern apps the pointer is a second one, made of messages posted to that window: his own mouse, the window
in front and the keyboard are left alone. Excalidraw gets whole drawings, with its own tools or as real shapes in one paste.
What a page hands to Windows to be carried (cards, links, pictures) goes on in carry.py from there, and so do files.
Apps that ignore posted messages can have his real mouse, only when he says so, and he gets it back the moment he moves it.
Presses that are more than a click go the same way, in normal windows too: double, middle, several rows, held down. What stays down is let go in held.py.
"""
import ctypes as c
import json
import math
import os
import re
import threading
import time
from functools import cached_property

import numpy as np

import page as pages                                                     # before comtypes: it sets how that starts
import comtypes
import carry
import diagram
import effects
import gaming
import held
import knobs
import overlay
import reflex
import system
import words
from brain import Refused
from pilot import HIS, RIGHT, RISKY_KEYS, RISKY_LINK, Stop, called, in_view, risky, runs, secret, whole
from native import k, kind, popups, stretch, u, untouched, w
from pc import Trouble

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

# Keys that make sense held down, as they are said. A letter alone could be any word, so it needs "key", "down" or a time.
KEYS = {"space": "space", "spacebar": "space", "space bar": "space", "shift": "shift", "control": "ctrl", "ctrl": "ctrl"} | {x: y for y in ("left", "right", "up", "down") for x in (f"{y} arrow", f"arrow {y}")}
FOR = r"for (?P<n>half a|an?|[\w.]+(?: \w+)?) (?:seconds?|secs?)"
HOLD_KEY = re.compile(rf"(?:press and |push and )?(?:hold|keep)(?P<down> (?:down|pressing|holding))? (?:the )?(?:letter )?(?P<key>{'|'.join(KEYS)}|[a-z0-9])(?P<said> (?:key|bar|button|arrow))?(?P<after> (?:down|pressed))?(?: (?:{FOR}|(?P<open>(?:until|till) i (?:say|tell you|yell|shout)(?: (?:to|you to|it))?(?: (?:stop|enough|let go|release(?: it)?))?)))?")
HOLD_ON = re.compile(rf"(?:(?:press|click|push|tap) and hold|hold(?: down)?|keep pressing|long[ -](?P<long>press|click))(?: on)? (?:the )?(?P<what>.+?)(?: button)?(?: (?:down )?{FOR})?")
MANY = re.compile(r"(?P<act>double|middle)[ -]?click (?:on )?(?:the )?(?P<what>.+?)(?: (?:button|link|row|file))?")
LET_GO = re.compile(r"(?:(?:okay|ok|now|and|you can) )*(?:let (?:it |the .+ )?go(?: (?:of|off) .+)?|release(?: .+)?|stop (?:holding|pressing)(?: .+)?)")
HOLDS = re.compile(r"\W*(?:(?:press|click|tap|push|touch) (?:and|&) hold|(?:long[ -])?press|hold)(?: (?:down|here|this|(?:the |this )?button))*(?: for [\w.]+ \w+)?(?:\W+(?:to|for))?\W+", re.I)      # "Hold to delete": what counts is what comes after

AWAY = re.compile(r"(?:(?:take|clear|wipe) (?:%s) (?:away|off|out|down)(?: again)?|(?:remove|delete|erase|undo|clear|get rid of|take (?:away|off|down)) (?:%s))(?: (?:again|from (?:the|my) board|off (?:the|my) board))?" % ((r"(?:the |that |this |your )?(?:last |latest |whole |new )?(?:one|diagram|drawing|chart|graph|sketch|funnel|flow ?chart|time ?line|mind ?map|road ?map|visual|comparison|tree)(?: (?:that )?you (?:just )?(?:drew|made|did))?",) * 2), re.I)


IN_PAINT = re.compile(r"\b(?:in|on|into|onto|inside|with|using)(?: of)? (?:the |my )?(?:ms |microsoft )?paint\b(?! ?brush)", re.I)
ABOUT = re.compile(r"\btree (?:of|about|for|showing|that shows|that explains|explaining|to show|to explain|comparing)\b", re.I)


def asked(text, window=None):
    """What a whole diagram is wanted of, when the sentence says so itself. In Excalidraw it goes onto his board, everywhere else over the screen."""
    m = DRAW.fullmatch(text.strip())
    if not m or LEAN.search(m["what"]) or len(text) > 220 or "excalidraw" in (getattr(window, "url", "") or "") or IN_PAINT.search(text):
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
        self.hwnd, self.show, self.going, self.shown, self.stuck, self.trip = hwnd, show, going, 0, False, None
        self.letters = False                    # a browser makes the letter of a posted key itself, and of a sent one it does not
        self.queued = False                     # a normal window: its lists look for the release among what is still waiting, so there nothing may overtake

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
        """Posted, unless keys are to be held with it, or he holds one that must not count: then the window is told so for that moment only. A trip has told it already."""
        if self.trip or not hold and not self.stuck and not any(u.GetAsyncKeyState(m) & 0x8000 for m in MODS[:3]):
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
                        u.PostMessageW(self.hwnd, *m) if self.queued else u.SendMessageTimeoutW(self.hwnd, *m, 2, 800, c.byref(out))
                        if self.letters and not self.queued and m[0] == 0x100 and m[1] in (13, 32, 8, 27, 9):
                            u.SendMessageTimeoutW(self.hwnd, 0x102, m[1], m[2], 2, 800, c.byref(out))
                    for _ in range(3 * self.queued):
                        time.sleep(.01)         # what is asked overtakes what is posted, so not just once
                        u.SendMessageTimeoutW(self.hwnd, 0, 0, 0, 2, 800, c.byref(out))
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

    def press(self, x, y, button="left", times=1, hold=(), after=0):
        """after: that many presses there came before, so that the next one can be the second half of a double click."""
        down, up, flag = BUTTONS[button]
        held, at = sum(HOLD[h][1] for h in hold), self.spot(x, y)
        self.move(x, y, hold=hold)
        time.sleep(.01)
        for n in range(after, after + times):
            double = down + 2 if n % 2 else down
            try:
                self.send([(double, flag | held, at)], hold)
                time.sleep(.01)
                self.send([(up, held, at)], hold)
            except BaseException:               # nothing stays held down
                u.PostMessageW(self.hwnd, up, 0, at)
                raise
            time.sleep(.01)
        self.show(round(x), round(y), False)

    def stroke(self, points, ms=260, button="left", hold=(), ease=EASE, rest=.012, trip=None):
        """Press, along the points, release. Whatever happens on the way, the button does not stay down.
        When the app begins to carry something through Windows, `trip` takes over from there, and what became of it is given back."""
        down, up, flag = BUTTONS[button]
        held, steps = sum(HOLD[h][1] for h in hold if h != "space"), max(3, round(ms / 8))
        space, hold = "space" in hold, tuple(h for h in hold if h != "space")
        far = [0.0]
        for a, b in zip(points, points[1:]):
            far.append(far[-1] + math.dist(a, b))
        xs, ys, where = [p[0] for p in points], [p[1] for p in points], [far[-1] * ease(n / steps) for n in range(1, steps + 1)]
        path = list(zip(np.interp(where, far, xs), np.interp(where, far, ys))) if far[-1] else [points[-1]] * 2
        scan, self.trip = u.MapVirtualKeyW(32, 0), trip
        if space:
            self.send([(0x100, 32, 1 | scan << 16)])
            time.sleep(.03)
        self.move(*points[0], hold=hold)
        time.sleep(rest / 2)
        at, mine = points[0], True
        self.send([(down, flag | held, self.spot(*at))], hold)
        try:
            time.sleep(rest)
            due = time.perf_counter()
            for n, at in enumerate(path):
                self.going()
                self.move(*at, flag, hold)
                if trip and trip.on():
                    at, mine = path[-1], False
                    return trip.carry(path[n:], hold)
                due += ms / 1000 / steps
                time.sleep(max(0, due - time.perf_counter()))
            time.sleep(rest)
        finally:
            if mine:                            # else Windows has let go of it, and a second time would be a click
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
def robot(window):
    """Is this page about proving that he is human? "Press and hold" alone can be any button here, so what it is for has to say so."""
    return overlay.HUMAN.search(re.sub(r"(?i)(?:press|click)(?: and| &) hold", "", window.text or ""))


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


# ---- the add-on -------------------------------------------------------------
class Strokes:
    DO = {"drag", "sketch"}
    UNSEEN = True                       # what serve gives back can say that nothing came of it, so the brain reads that first
    OPEN = {"drag"}                     # other programs may use this one as well
    PROMPT = '''{"do":"drag","from":12,"to":15}  drag one thing onto another in this window. from, to and at: a control id, words on the page, or [x,y] in thousandths of the window. "edge":"before" or "after" drops it beside the target, to put a list in order. "by":[dx,dy] instead of "to" moves it that far. Only when needed: "hold":["shift"], "button":"middle"
{"do":"drag","file":1,"to":"Drop files here"}  drop a file on this window, or "to" an open folder. file: a found number, a list, "all", "selected", or a name in an open folder window
{"do":"drag","points":[[x,y],...]}  press, follow this line, release
{"do":"drag","select":"exact words"}  mark this text on the page
{"do":"drag","act":"double","at":5}  also right, middle, hover (shows what appears), hold: "seconds":2, or none until he says stop. "key":"space" instead of at: a key
{"do":"drag","act":"pick","rows":[3,5,9]}  picks just these. "hold":"shift": a range, "ctrl": adds or drops
{"do":"drag","act":"pan","way":"right"}  look further right, left, up or down on a canvas or map; "blank" goes to an empty part of the board. {"do":"drag","act":"zoom","way":"in"} in, out or fit. {"do":"drag","act":"undo"} or redo on a canvas
{"do":"sketch","diagram":"how DNS works, for a beginner"}  a finished diagram inside Excalidraw: anything with a topic. Say what it is about in his own words, with every fact, name and number he gave or that is on the screen and belongs in it: the designer sees neither the screen nor this talk. Never say how it should look unless he did
{"do":"sketch","change":"add a cache in front of the database"}  changes your last diagram: simpler, other colours
{"do":"sketch","scene":[...]}  only for a few plain shapes he describes one by one ("draw a red circle"). Same shapes as draw
{"do":"sketch","picture":"a cat"}  draws it on the page inside Paint, and opens Paint if it has to: anything he wants drawn in Paint, or while Paint is the current window. Never a tool of Paint for that
Sketch only when Excalidraw or Paint is the current window or he names it; otherwise draw.
Add "real":true only if he says to use his mouse. After drag and sketch end with done and no expect: they are read back for you.'''

    def __init__(self, host):
        self.host, self.halt, self.drew, self.did = host, False, "", ""
        self.mine = []                          # the last drawings: which window, what they are called on the board, and where they were put
        self.last = None                        # the last diagram: what was asked, its script and its title
        threading.Thread(target=self.warm, daemon=True).start()

    @cached_property
    def easel(self):
        from easel import Easel                 # which needs what is in here
        return Easel(self)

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
        mine, easel = step["do"] == "drag" and step.get("act") == "undo" and step.get("mine"), self.easel
        if window is None and not (mine and easel.pages) and not (step["do"] == "sketch" and easel.meant(window, self.host.goal)):       # Paint is opened for it
            raise Trouble("there is no window in front to do that in")
        if window is not None and (shut := gaming.closed(window.at["window_id"])):      # this hand and this eye do not go through the driver, which would have refused
            raise Trouble(shut)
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
                at = easel.drawn_in(window)
                if at is None and easel.pages and not any(window is not None and m[0] == window.at["window_id"] for m in self.mine):
                    at = len(easel.pages) - 1           # Paint was opened for it, and another window was current then
                return self.unsketch(window) if at is None else easel.unpaint(at)
            if act in ("undo", "redo"):
                return self.undo(window, act)
            if act == "let go":
                held.let_go()
                return
            held.let_go(window.at["window_id"])
            if act == "hold" and step.get("key"):
                return self.hold_key(window, step)
            if act == "pick":
                return self.pick(window, step)
            if act in ("double", "right", "hover", "middle", "hold"):
                return self.poke(window, act, step.get("at", step.get("id", step.get("from"))), step)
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

    def asked(self, window, start, end):
        """He is asked for these as for any other press. What he said yes to: the question, and what lay under the hand then. A list can have moved on under it."""
        what, held = asked = self.meant(window, start, end), self.held(window, start)
        if not what:
            return None
        L, title = self.host.terppilot, getattr(window, "title", "")          # what the card says about it. These may be the words of a page
        L.card = dict(what=what) if re.match("Dr(?:ag|op) ", what) else effects.card(what, {}, list(window.rows.values()), title, label=what.split(': "')[0])
        try:
            yes = self.ask(what, whole(held) if what.startswith("Drop that") else "")
        finally:
            L.card = {}
        if not yes:
            raise Trouble("he did not say yes, so nothing was moved or pressed")
        time.sleep(.1)                          # a browser tells a moment later what just changed on its page
        if (self.meant(window.read(), start, end), self.held(window, start)) != asked:
            raise Trouble("the window changed while he was asked, so nothing was moved or pressed")
        return asked

    def held(self, window, at):
        """What a drag that begins here takes along."""
        return next((r["label"] for r in self.under(window, at) if r.get("label")), "")

    def meant(self, window, start, end):
        """A drag that ends on the button it began on is a press, so is a double click, and what is dropped on the bin is deleted.
        One that only begins or ends on a button that has to be asked about is asked about too: a hand can slip, and a page can move.
        A link let go outside the page, on the tabs, is opened: one that would be asked about before a click is asked about here too."""
        box = lambda r: r.get("at") if len(r.get("at") or ()) == 4 else (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if (f := r.get("frame")) else None
        rows = [(box(r), i, r) for i, r in window.rows.items() if box(r)]
        over = lambda p: sorted((x for x in rows if x[0][0] <= p[0] <= x[0][2] and x[0][1] <= p[1] <= x[0][3]), key=lambda x: (x[0][2] - x[0][0]) * (x[0][3] - x[0][1]))
        a, b = over(start), over(end)               # everything that lies there, the smallest first: an icon, and the button it is in
        both = {i for _, i, _ in a} & {i for _, i, _ in b}
        source, target = self.under(window, start), self.under(window, end)
        link = next((r["label"] for r in source if r["role"] == "Hyperlink" and RISKY_LINK.search(r.get("label") or "")), None) if hasattr(window, "tap") else None
        if link and not target:
            return f"Drag the link {link[:80]} there"
        for r in [] if CANVAS.search(getattr(window, "url", "") or "") else target:
            name = r.get("label") or ""             # what it is dragged within does not count
            if not any(r is x for x in source) and (len(name.split()) <= 4 or re.search(r"\b(?:drag|drop)\b", name, re.I)) and (risky(name) or effects.ends(name)):
                return f"Drop that on {name}"
        for _, i, r in a + b:
            if (i in both or r["role"] not in ("Text", "ListItem") and called(r)) and (what := self.host.terppilot.risk(dict(do="click", id=i), window)):      # texts and entries are what is usually dragged
                return what if i in both else f"Drop that on {what}" if any(i == x for _, x, _ in b) else f"Drag {'the link ' * (r['role'] == 'Hyperlink')}{what} there"
            if i in both and r["role"] == "Slider" and effects.effect(r.get("label")):      # "Slide to pay"
                return r["label"]
            if i in both and (does := HOLDS.sub("", r.get("label") or "", count=1)) != (r.get("label") or "") and (risky(does) or effects.vague(does) == "yes"):       # "Hold to confirm"
                return r["label"]
        if b and effects.icon(b[0][2].get("label") or "") in ("delete", "send", "buy", "post"):
            return f"Drag {a[0][2].get('label') or 'this' if a else 'this'} to {b[0][2]['label']}"

    # ---- dragging
    def drag(self, step, window, asked=False):
        if kind(window.at["window_id"]) == "MSPaintApp":
            raise Trouble("Paint takes no strokes from here. Use sketch, with picture for a thing or with scene for plain shapes. No tool or colour has to be picked first")
        page = hasattr(window, "tap")
        if step.get("file") or kind(window.at["window_id"]) == "CabinetWClass":
            return self.files(step, window)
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
        if not asked:
            asked = self.asked(window, points[0], points[-1])
            if asked:
                return self.drag(step, window, asked)       # things can have moved while he was asked
        elif (self.meant(window, points[0], points[-1]), self.held(window, points[0])) != asked:
            raise Trouble("the window changed while he was asked, so nothing was moved or pressed")
        if step.get("real"):
            if not MINE.search(self.host.said or "") and not self.ask("Move your own mouse for this"):
                raise Trouble("I left your mouse alone")
            gaming.keys_free()                  # it may lie over the window this is meant for
            return Real().stroke(points, 400, step.get("button") or "left", self.going)
        if not page:
            if len(points) > 2 or step.get("hold"):
                raise Trouble("this window only takes that from a real mouse; say use my mouse")
            r = self.rect(window)
            (ax, ay), (bx, by) = points
            got = window.hands.call("drag", **window.at, from_x=ax - r.left, from_y=ay - r.top, to_x=bx - r.left, to_y=by - r.top, duration_ms=300)
            if not got["ok"]:
                raise Trouble("this window did not take the drag; it may need a real mouse")
            return None
        hold = tuple(str(h).casefold() for h in ([step["hold"]] if isinstance(step.get("hold"), str) else step.get("hold") or []))
        if set(hold) - set(HOLD) - {"space"}:
            raise Trouble("only shift, ctrl, alt and space can be held")
        far, button = sum(math.dist(p, q) for p, q in zip(points, points[1:])), step.get("button") or "left"
        same, trip = self.unchanged(window), None
        if len(points) == 2 and button == "left" and not CANVAS.search(window.url or ""):
            trip = carry.Trip(window.at["window_id"], self.going, self.show, held=[HOLD[h][0] for h in hold if h != "space"])
        try:
            if trip:
                trip.set()
            got = self.pen(window).stroke(points, max(200, min(500, far / 2)) if len(points) == 2 else max(200, min(2500, far)), button, hold, EASE if len(points) == 2 else EVEN, .03, trip)
        finally:
            if trip:
                trip.end()
        if trip and trip.began and not got:
            raise Trouble("it can be picked up, but that place does not take it, so it is back where it was")
        if same():
            raise Trouble("I dropped it there, but nothing on the page changed" if got else "I dragged it, but nothing on the page moved. Some pages only listen to a real mouse; if he says use my mouse, add real")

    def unchanged(self, window, focus=False, own=None):
        """Looks at the window now. Asked later, it says whether it still looks the same after most of a second. focus: the cursor in another control counts too.
        own: the control that is pressed. If only that one looks different, or the one that had the keyboard, it says "itself"."""
        page = hasattr(window, "tap")
        marks = lambda: [(r["id"], r["at"], r["label"], r["value"], r["selected"], focus and r["focused"]) for r in window.steady().body] if page else (window.read().text, [(r["role"], r.get("label"), r.get("value"), r.get("selected")) for r in window.rows.values()])
        before, look, boxes = marks(), picture(window.at["window_id"]), []
        fine = 4 if page else 1                 # many normal windows do not tell what a line of text says, so there one other digit has to be seen. A blinking cursor is narrow
        moved = lambda d: np.count_nonzero(d) > 12 and (page or np.ptp(np.nonzero(d)[1]) > 4)
        if own:
            (left, top), big, f = look[1], stretch(window.at["window_id"]), own.get("frame")
            boxes = [own.get("at") or (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"])] + [r["at"] for r in getattr(window, "body", ()) if r["focused"] and r["role"] == "Button"]
            i = carry.Input(c.sizeof(carry.Input))
            if not page and u.GetGUIThreadInfo(u.GetWindowThreadProcessId(window.at["window_id"], None), c.byref(i)) and i.focus and "BUTTON" in kind(i.focus).upper():
                boxes.append(knobs.rect(i.focus))

        def same():
            end, itself = time.perf_counter() + .8, False
            while time.perf_counter() < end:
                time.sleep(.04)
                if marks() != before:
                    return False
                now = picture(window.at["window_id"])[0]
                if now.shape != look[0].shape:
                    return False
                other = np.abs(now[::fine, ::fine].astype(np.int16) - look[0][::fine, ::fine]).max(2) > 24
                all_ = moved(other)
                for x0, y0, x1, y1 in boxes:
                    other[max(0, int((y0 - top) / big - 6) // fine):int((y1 - top) / big + 10) // fine, max(0, int((x0 - left) / big - 6) // fine):int((x1 - left) / big + 10) // fine] = False
                if moved(other):
                    return False
                itself = all_
            return "itself" if itself else True
        return same

    def under(self, window, at):
        """What lies at this point, the smallest first."""
        out = []
        for r in getattr(window, "body", None) or window.rows.values():
            f = r.get("frame")
            x0, y0, x1, y1 = r.get("at") or ((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else (0, 0, 0, 0))
            if x0 <= at[0] < x1 and y0 <= at[1] < y1:
                out.append(((x1 - x0) * (y1 - y0), r))
        return [r for _, r in sorted(out, key=lambda x: x[0])]

    def ask(self, what, item=""):
        """When another program wants it, the question says which one."""
        planner = self.host.terppilot
        return planner.approve(what, item) if planner.guest else self.host.approve(what, item)

    # ---- files
    def files(self, step, window):
        """Files dropped onto a page or an app, always with a yes, or moved from one folder window to another."""
        if self.host.terppilot.guest:
            raise Trouble("other programs may not drag files")
        here = kind(window.at["window_id"]) == "CabinetWClass"
        what, to = step.get("file") or step.get("from", step.get("id")), step.get("to")
        if to is None:
            raise Trouble("say where the file goes")
        if here:                                # its rows are files and folders
            what, to = [(window.rows.get(v) or {}).get("label") if isinstance(v, int) and not (own and step.get("file")) else v for own, v in ((True, what), (False, to))]
        paths, place = self.picked(what, window), None
        if not here:
            try:
                place, row = self.find(window, to)
            except Trouble:
                if not isinstance(to, str):
                    raise
        if not place:
            return self.filed(paths, str(to), here)
        names, url = ", ".join(os.path.basename(p) for p in paths), getattr(window, "url", "")
        on = next((r["label"] for r in [row or {}] + self.under(window, place) if r.get("label")), "")
        if not self.host.approve(f"Drop {names if len(paths) < 4 else f'{len(paths)} files'} on {on[:60] or 'the page'} in {getattr(window, 'title', '') or window.app}", names[:500]):
            raise Trouble("the user said no, so no file was dropped")
        place, same = self.find(window, to)[0], self.unchanged(window)      # it can have moved while he was asked
        if getattr(window, "url", "") != url:
            raise Trouble("another page is showing now, so no file was dropped")
        trip = carry.Trip(window.at["window_id"], self.going, self.show, paths)
        trip.set()
        if not trip.carry([(place[0], place[1] + n) for n in (12, 8, 4, 0)]):
            raise Trouble("that place does not take files")
        if same():
            raise Trouble("I dropped the file there, but nothing on the page changed")
        if getattr(window, "url", "") != url:
            raise Trouble("that place does not take files, so the browser opened it instead")

    def picked(self, what, window):
        """Which files: numbers of found ones, "all" of those, "selected" in a folder window, or a name that is seen in one."""
        if isinstance(what, (int, list)) or what == "all":
            found = self.host.system.found
            wanted = range(1, len(found) + 1) if what == "all" else what if isinstance(what, list) else [what]
            if not wanted or any(n not in range(1, len(found) + 1) for n in wanted):
                raise Trouble("there is no such file in what I found; use find first")
            gone = [found[n - 1] for n in wanted if not os.path.exists(found[n - 1])]
            if gone:
                raise Trouble(f"{os.path.basename(gone[0])} is not there any more")
            return [found[n - 1] for n in wanted]
        shown = carry.folders()
        shown.sort(key=lambda x: x[0] != window.at["window_id"])
        if what == "selected":
            hits = [x for x in shown if x[2]]
            hits = [x for x in hits if x[0] == window.at["window_id"]] or hits
            if len(hits) != 1:                  # tabs of one window count as well: which of them he sees, Windows does not say here
                raise Trouble("files are selected in more than one folder window or tab" if hits else "no file is selected in a folder window")
            return hits[0][2]
        want = str(what).strip().casefold()
        for own in (True, False):               # the window in front first
            hits = {os.path.join(p, n) for h, p, _ in shown if (h == window.at["window_id"]) == own for n in os.listdir(p) if want and want in (n.casefold(), os.path.splitext(n)[0].casefold())}
            if len(hits) == 1:
                return list(hits)
            if hits:
                raise Trouble(f"{what!r} is there more than once")
        raise Trouble(f"I do not see a file {what!r} in an open folder window")

    def filed(self, paths, to, here):
        """What dragging from one folder window to another does: moved on the same drive, copied to another one."""
        s, want = self.host.system, to.strip().casefold()
        beside = {d for p in paths if here and want and os.path.isdir(d := os.path.join(os.path.dirname(p), to.strip()))}
        near = beside or {p for _, p, _ in carry.folders() if want in (os.path.basename(p).casefold(), p.casefold())}
        if len(near) > 1:
            raise Trouble(f"there is more than one folder {to!r} open")
        if not near and not here:
            raise Trouble(f"I see no {to!r} on this window, and no folder of that name is open")
        folder = near.pop() if near else str(s.files.where(to)[0])
        if not os.path.isdir(folder):
            raise Trouble(f"there is no folder {to!r}")
        paths = [p for p in paths if os.path.normcase(os.path.dirname(p)) != os.path.normcase(folder)]
        if not paths:
            raise Trouble("it is in that folder already")
        move = os.path.splitdrive(paths[0])[0].casefold() == os.path.splitdrive(folder)[0].casefold()
        names = ", ".join(os.path.basename(p) for p in paths)
        what = f"{'Move' if move else 'Copy'} {names[:200]} to {os.path.basename(folder) or folder}"
        if here:
            s.allowed("move", what)
        elif not self.host.approve(what):       # he may have meant a place on the page
            raise Trouble("the user said no, so nothing was moved")
        for p in paths:
            self.going()
            s.carry(p, os.path.join(folder, os.path.basename(p)), move)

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
        self.asked(window, a, a)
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

    def aim(self, window, at, had=None):
        """Where a press on this arrives, the control, and who gets it: the browser, or in a normal window the part that lies there."""
        if at is None:
            raise Trouble('"at" is missing: which control')
        had = (had or window.rows.get(at)) if isinstance(at, int) else None
        page = hasattr(window, "tap")
        window.steady() if page else window.read()
        if had and page and at not in window.rows:
            raise Trouble("that control is gone")
        if had and not page:                    # there all numbers move when a line is added
            at = self.host.terppilot.still(dict(do="click", id=at), window, (had["role"], had.get("label")))["id"]
        spot, row = self.find(window, at)
        if had and called(row) != called(had):
            raise Trouble(f"that control now says {called(row)!r}")
        if row and row.get("enabled") is False:
            raise Trouble(f"{row.get('label')!r} is disabled")
        if page:
            if row and row.get("el"):
                spot = window.reach(row)
            return spot, row, (row or {}).get("win") or window.at["window_id"]
        if row and not in_view(row, {i: r.get("frame") for i, r in window.rows.items()}):
            el = knobs.element(window, row)
            p = knobs.pattern(el, 10017, knobs.uia()[1].IUIAutomationScrollItemPattern) if el else None
            if p:
                p.ScrollIntoView()
                time.sleep(.05)
                window.read()
                spot, row = self.find(window, at)
            if not in_view(row, {i: r.get("frame") for i, r in window.rows.items()}):
                raise Trouble(f"{row.get('label')!r} is out of view; scroll to it first")
        top = window.at["window_id"]
        for box in popups(top):                 # nothing under a message that waits for an answer can be pressed
            x0, y0, x1, y1 = knobs.rect(box)
            if not (x0 <= spot[0] < x1 and y0 <= spot[1] < y1):
                raise Trouble("a message in front of it waits for an answer first")
            top = box
        return spot, row, knobs.under(top, *spot)

    def gate(self, window, at, act, had=None):
        """aim, and his yes if that needs one. Gives where, on what, and a pen for it."""
        spot, row, hwnd = self.aim(window, at, had)
        there = [row] * bool(row) + self.under(window, spot)
        if act in ("right", "middle") and any(runs(window, r) for r in there or [None]):       # there both paste
            raise Trouble(RIGHT)
        if hasattr(window, "his") and any(window.his(r) for r in there) or act == "hold" and robot(window):         # "Press and hold to confirm that you are human"
            raise Trouble(HIS)
        asked, what = act != "hover" and self.asked(window, spot, spot), None
        if act == "double" and not asked and (what := self.opens(window, there)):
            if not self.ask(what, "A double click opens it"):
                raise Trouble("he did not say yes, so nothing was opened")
            asked = what
        if asked and (self.aim(window, at, row if isinstance(at, int) else None)[0] != spot or asked is what and self.opens(window, self.under(window, spot)) != what):
            raise Trouble("the window changed while he was asked, so nothing was moved or pressed")
        pen = self.pen(window)
        if hwnd != window.at["window_id"]:
            pen.hwnd = hwnd
            pen.look()
        pen.queued = not hasattr(window, "tap")
        return spot, row, pen

    def opens(self, window, rows):
        """A double click in a list of files opens one, and a program then runs: that is asked about, as when it is opened by its name, and so is a folder. A folder window can hide the ending, so the file itself counts there."""
        if hasattr(window, "tap"):
            return None                         # a page cannot start one
        names = [r["label"] for r in rows if r["role"] in ("ListItem", "DataItem", "Text") and r.get("label")]
        if kind(window.at["window_id"]) not in ("CabinetWClass", "Progman", "WorkerW"):
            return next((f"Run {x}" for x in names if os.path.splitext(x)[1] and system.starts(x)), None)
        for name in names[-1:]:                 # the whole entry, not one of its columns
            try:
                files = [os.path.join(p, n) for h, p, _ in carry.folders() if h == window.at["window_id"] for n in os.listdir(p) if name.casefold() in (n.casefold(), os.path.splitext(n)[0].casefold())]
            except OSError:
                files = []
            if any(map(system.starts, files)) or not files:     # none: the desktop, the Bin, "Uninstall a program". Nobody knows what happens there
                return f"{'Run' if any(map(os.path.isfile, files)) else 'Open'} {name}"

    def poke(self, window, act, at, step):
        if act in ("right", "hover"):
            self.background(window)
        (x, y), row, pen = self.gate(window, at, act)
        name = called(row)[:60] if row else "it"
        if act == "hover":
            for n in (14, 6, 0):
                pen.move(x - n, y - n)
                time.sleep(.015)
            time.sleep(.15)
            window.steady()
            return None
        if act == "right":
            pen.press(x, y, "right")
            time.sleep(.12)
            window.steady()
            return None
        tabs = lambda: [t["id"] for t in pages.tabs(window.at["window_id"])] if hasattr(window, "tap") else []
        page, open_, same = hasattr(window, "tap"), tabs(), self.unchanged(window, act == "double", row if act != "double" else None)
        if act == "middle" and row and row["role"] == "TabItem" and not row.get("web") and len(open_) < 2:
            raise Trouble("it is the only tab, so that would close the window")
        if act == "hold":
            seconds = self.seconds(step)
            pen.move(x, y)
            down, up, flag = BUTTONS["left"]
            self.show(round(x), round(y), True)
            try:
                going = self.keep(held.Held(window.at["window_id"], pen.hwnd, f"the mouse on {name}", pen.send, [(down, flag, pen.spot(x, y))], [(up, 0, pen.spot(x, y))], (), seconds, **self.watch(window)), name, same)
            finally:
                self.show(round(x), round(y), False)
            if going is not None:
                return going
        elif act == "double" and not page:      # the first click only selects or takes the keyboard. What counts is what the second one does
            pen.press(x, y)
            time.sleep(.05)
            same = self.unchanged(window)
            pen.press(x, y, after=1)
        else:
            pen.press(x, y, "middle" if act == "middle" else "left", 2 if act == "double" else 1)
            time.sleep(.12)
            if act == "middle" and page:        # on plain text it makes the page scroll with the mouse, and the next press would only end that. Any key does too
                pen.send([(0x100, 16, 1 | 42 << 16), (0x101, 16, 1 | 42 << 16 | 3 << 30)])
        if tabs() == open_ and (still := same()) and tabs() == open_:       # a new tab can take most of a second
            if still == "itself":               # a ring around it, or what it was pressed for
                return f"I {dict(middle='middle-clicked', hold='held')[act]} {name}. Only {name} itself looks different now, nothing else changed"
            raise Trouble(f"I {dict(double='double-clicked', middle='middle-clicked', hold='held')[act]} {name}, but nothing in the window changed")

    # ---- held down
    def seconds(self, step):
        """How long, or nothing for until he says stop. Another program has to say how long."""
        n = step.get("seconds")
        if n is None:
            if self.host.terppilot.guest:
                raise Trouble('say how long, with "seconds"')
            return None
        if not .1 <= float(n) <= held.LONGEST:
            raise Trouble("between a tenth of a second and ten minutes")
        return float(n)

    def watch(self, window):
        """What a held button or key ends with by itself: another tab, and then he hears why."""
        shown = lambda: next((t["id"] for t in pages.tabs(window.at["window_id"]) if t["selected"]), None) if hasattr(window, "tap") else None
        tab = shown()
        return dict(same=lambda: shown() == tab, over=lambda why: self.host.push(t="note", text=f"Let go, because {why}"))

    def keep(self, it, name, same):
        """Wait until the time is up; gives nothing then. For a long time, or until he says stop, it goes on by itself while he can ask for other things."""
        long = "until you say stop" if it.open else f"for {it.seconds:g} second{'s' * (it.seconds != 1)}"
        if it.open or it.seconds > 30:
            self.did = f"Holding {name} {long}"
            if self.halt:                       # said while it was just beginning
                held.let_go()
            still = same()
            self.going()
            if not it.end.is_set():
                return f"{it.what} is held down there now, but nothing in the window has changed so far" if still else ""
        while not it.end.wait(.05):
            if self.halt:
                held.let_go()
        it.thread.join(1)
        self.going()
        if it.wrong or it.why or it.cut:
            raise Trouble(str(it.wrong or (f"I had to let go early, because {it.why}" if it.why else "he said that it was enough, so I let go early. Do not hold it again")))
        self.did = f"Held {name} {long}"

    def hold_key(self, window, step):
        name = str(step["key"]).casefold().strip()
        name = KEYS.get(name, name)
        code = dict(CODES, shift=16, ctrl=17).get(name) or (ord(name.upper()) if len(name) == 1 and name.isascii() and name.isalnum() else None)
        if not code:
            raise Trouble(f"I can hold one key at a time, and {name!r} is not one of them")
        seconds, planner, page = self.seconds(step), self.host.terppilot, hasattr(window, "tap")

        def asks():
            window.read()
            at = window.cursor() if page else None
            if secret(at, window) or page and (at and window.his(at) or robot(window)):
                raise Trouble(HIS)
            what = planner.risk(dict(do="key", keys=name), window)
            return what or RISKY_KEYS.search(name) and f"Press {name}", at and (at["id"], at["label"])
        need = asks()
        if need[0]:
            if not self.ask(f"Hold {name} down {f'for {seconds:g} s' if seconds else 'until you say stop'}, which presses it again and again", need[0]):
                raise Trouble("he did not say yes, so nothing was pressed")
            if asks() != need:
                raise Trouble("the window changed while he was asked, so nothing was pressed")
        hwnd = window.at["window_id"]
        if not page:                            # to the part that has the keyboard, if the window knows of one
            if popups(hwnd):
                raise Trouble("a message in front of it waits for an answer first")
            i = carry.Input(c.sizeof(carry.Input))
            hwnd = u.GetGUIThreadInfo(u.GetWindowThreadProcessId(hwnd, None), c.byref(i)) and i.focus or hwnd
            if "EDIT" in kind(hwnd).upper() and u.GetWindowLongW(hwnd, -16) & 0x20:
                raise Trouble(HIS)              # a password box
        same, base = self.unchanged(window), 1 | u.MapVirtualKeyW(code, 0) << 16 | (1 << 24 if code in range(33, 41) or code == 46 else 0)
        pen = Pen(hwnd, self.show, self.going)
        pen.look()
        pen.queued, pen.letters = not page, page
        going = self.keep(held.Held(window.at["window_id"], hwnd, name, pen.send, [(0x100, code, base)], [(0x101, code, base | 3 << 30)],
                                    [(0x100, code, base | 1 << 30)], seconds, **self.watch(window)), name, same)
        if going is None and same():
            raise Trouble(f"{self.did}, but nothing in the window changed. Some programs only take keys while they are in front")
        return going

    # ---- several rows
    def pick(self, window, step):
        """The first with a plain click, the others with ctrl, as a hand does it. What is selected then is read back."""
        rows, hold = step.get("rows"), step.get("hold") or ""
        hold = str(hold[0] if isinstance(hold, list) else hold).casefold().replace("control", "ctrl")
        rows = rows if isinstance(rows, list) else [step.get("at")] if rows is None else [rows]
        if hold not in ("", "ctrl", "shift") or not rows or len(rows) > 60:
            raise Trouble("rows is a list of up to 60, and only ctrl or shift can be held")
        size = lambda r: (round((r["at"][2] - r["at"][0]) / 4), round((r["at"][3] - r["at"][1]) / 4)) if r.get("at") else r.get("parent_index")

        def marked():                           # in this list. Another one in the same window can have its own
            like = {(r["role"], size(r)) for r in window.rows.values() if r["role"] == role and called(r) in names}
            return [called(r) for r in window.rows.values() if r.get("selected") and (r["role"], size(r)) in like]
        known, want, role, before = [], [], None, None
        for at in rows:                         # what each is called, before the first press moves anything
            row = self.find(window, at)[1]
            if row is None:
                raise Trouble("rows are given by their numbers or their words")
            known.append((at, row))
        names, role = {called(r) for _, r in known}, known[0][1]["role"]
        for n, (at, one) in enumerate(known):
            self.going()
            (x, y), row, pen = self.gate(window, at, "pick", one)
            if before is None:
                before = marked()
            keys = (hold,) if hold == "ctrl" or hold and n else ("ctrl",) if n and not hold else ()
            end = time.perf_counter() + 2       # while he is typing in it, his letters would become shortcuts
            while keys and u.GetForegroundWindow() == window.at["window_id"] and untouched() < .4 and time.perf_counter() < end:
                self.going()
                time.sleep(.05)
            pen.press(x, y, hold=keys)
            want.append(called(row))
        end = time.perf_counter() + .8
        while True:
            window.steady() if hasattr(window, "tap") else window.read()
            got = marked()
            ok = sorted(got) == sorted(want) if not hold else {want[0], want[-1]} <= set(got) and len(got) >= len(want) if hold == "shift" else all((x in got) != (x in before) for x in want)
            if ok or time.perf_counter() > end:
                break
            time.sleep(.05)
        self.did = f"Selected {len(got)} row{'s' * (len(got) != 1)}" if got else "Selected nothing any more"
        if not ok:
            if not got and not before:
                return "The rows were pressed, but this window does not tell which ones are selected. Look"
            raise Trouble(f"now selected: {', '.join(got)[:200] or 'nothing'}. That is not what was wanted")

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
            if not self.easel.meant(window, self.host.goal) and self.host.goal:
                raise Trouble("he did not ask for this in Paint: use draw with the same picture or with shapes, it goes over the screen")
            step["in"] = "Paint"
            return self.easel.paint(window, str(step["picture"]))
        if step.get("diagram") or step.get("change"):
            return self.diagram(step, window)
        shapes = step.get("scene") or step.get("shapes") or step.get("items")
        if not shapes:
            raise Trouble("there is nothing to draw")
        if self.easel.meant(window, self.host.goal):
            step["in"] = "Paint"
            return self.easel.paint(window, shapes=shapes)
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
    def press_said(self, t, window):
        """"Hold space until I say stop", "double click the report": only when the key or the one control with exactly that name is certain."""
        if held.on() and (LET_GO.fullmatch(t) or words.is_enough(t)):
            return dict(do="drag", act="let go")
        if window is None:
            return None
        long = lambda m: .5 if m["n"] == "half a" else 1 if m["n"] in ("a", "an") else float(m["n"]) if re.fullmatch(r"\d+(?:\.\d+)?", m["n"]) else reflex.number(m["n"])
        if (m := HOLD_KEY.fullmatch(t)) and (len(m["key"]) > 1 or m["down"] or m["said"] or m["after"] or m["n"] or m["open"]):
            step = dict(do="drag", act="hold", key=KEYS.get(m["key"], m["key"]))
            if m["n"]:
                return dict(step, seconds=n) if (n := long(m)) else None
            return step if m["open"] else dict(step, more=True)         # he may go on: "for five seconds"
        m, n = HOLD_ON.fullmatch(t), None
        if m and (m["n"] or m["long"]):
            n = long(m) if m["n"] else 1
        elif not (m := MANY.fullmatch(t)):
            return None
        said = lambda x: " ".join(words.clean(x or ""))
        hits = [(i, r) for i, r in window.rows.items() if said(r.get("label")) == said(m["what"])]
        hits = [h for h in hits if h[1]["role"] != "Text"] or hits
        if len(hits) != 1 or "n" in m.groupdict() and not n:
            return None
        return dict(do="drag", act="hold", at=hits[0][0], seconds=n) if n else dict(do="drag", act=m["act"], at=hits[0][0])

    def quick(self, text, window):
        if step := self.press_said(text, window):
            return step
        if self.easel.drawn_in(window) is not None and (AWAY.fullmatch(text.strip()) or re.fullmatch(r"undo(?: (?:that|it|this))?", text.strip())):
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
        down = f"{held.now.what} is held down there right now. " + '{"do":"drag","act":"let go"} ends that. ' if held.on() else ""
        return down + f"Your last diagram in Excalidraw: {self.last['title']!r}. A sketch with change changes it; "+'{"do":"drag","act":"undo","mine":true} takes all of it away, which the Undo button of the page does not.' if self.last else down

    def told(self, step):
        if step.get("in") == "Paint":
            return f"Drew {str(step.get('picture') or 'it')[:80]} in Paint"
        if step["do"] == "sketch":
            return f"Drew {self.drew or 'it'} in Excalidraw"
        act = step.get("act")
        if act in ("hold", "pick"):
            return self.did
        if act == "pan":
            return "Moved to an empty part of the board" if step.get("way", "blank") == "blank" else f"Moved the board {step['way']}"
        if act:
            return dict(zoom=f"Zoomed {step.get('way', 'in')}", undo="Took that back", redo="Did that again", double="Double-clicked", right="Right-clicked", middle="Middle-clicked", **{"let go": "Let go"}, hover="Pointed at it").get(act, "Done")
        return f"Set the slider to {step['slide']}" if "slide" in step else "Selected the text" if step.get("select") else "Dropped the file there" if step.get("file") else "Dragged it"

    def busy(self):
        return held.on()

    def stop(self):
        self.halt = True
        held.let_go()

    close = stop


SHAPED = {"box", "note", "ellipse", "cloud", "diamond", "cylinder"}
