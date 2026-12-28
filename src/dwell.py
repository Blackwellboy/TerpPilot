"""Clicking by resting the mouse, for somebody who moves the pointer with the head, the eyes or a trackball and cannot press a button: "click when I rest the mouse",
"rest for two seconds", "next one is a right click", "stop clicking by itself".

He aims himself, so it is his own click. Still a pointer comes to rest where nobody meant it to, so what sends, buys or deletes by its words is asked about first,
as are a drop on such a place, a double click that starts a program, and a "Yes" under such a question. And these hold:

    it is off until his own words switch it on, and off again after a restart, a stop, and the end of a call, when no words could stop it any more
    TerpPilot's own windows are never pressed. A question of its own is answered as ever, and while one is open, or a request runs, nothing is clicked at all: the pointer may be moved by the request
    what the ring began on is what gets the click. If the control there changes the rest starts over, and if another window comes up there the pointer has to leave first
    after a click, too, the pointer has to leave before there is a second one. A pointer that only lies there never clicks twice
    a game gets no click, and behind the lock screen or a full screen game it waits
"""
import ctypes as c
import math
import os
import re
import threading
import time
import types
from ctypes import wintypes as w

import effects
import gaming
import glide
import handover
import native
import page
import pc
import pilot
import privacy
import reflex
import strokes
from pc import Trouble
from privacy import Sure

HOLD, LEAST, MOST = 1.5, .5, 10         # seconds of rest before a click
SLACK, LEAVE = 10, 26                   # points: so far to each side a hand may tremble; so far off it has really left
EARLY, AWAY, LOOK, GAP = .1, .1, .1, 1  # seconds: before the ring begins; outside, so that one wrong reading of a tracker is no leaving; between two looks at what is there; without a look at the pointer nobody knows where it was
LONG = 120                              # seconds after which a drag that was never dropped is given up
PRESSED = {50000, 50002, 50005, 50011, 50013, 50019, 50031}         # button, check box, link, menu entry, radio button, tab, split button: whoever looks for the words on a thing goes up as far as one of these
HOLDERS = {50004, 50007, 50024, 50029, 50030, 50032, 50033}         # a box, an entry of a list, tree or table, a document, a window, a pane: what they are called is what is in them, and no word on a button
ENTRIES = {50007: "ListItem", 50024: "TreeItem", 50029: "DataItem"}
PLACES = {50008, 50023, 50028, 50030, 50032, 50033, 50036}          # a list, a tree, a table, a document, a window, a pane: what a thing lies in
DROPS = re.compile(r"\b(?:drag|drop)\b", re.I)
KINDS = dict(left="click", right="right click", double="double click", drag="drag")

# ---- his words ------------------------------------------------------------------
ONES = dict(a=1, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10)
NUM = r"(?:\d\d?|" + "|".join(ONES) + ")"
SPAN = rf"(?:half a second|(?:a|one|1) second and a half|{NUM}(?: point (?:\d|{'|'.join(ONES)}))?(?: and a half)? seconds?)"
MOUSE = r"(?:the |my )?(?:mouse|pointer|cursor)"
STILL = rf"(?:i (?:rest|stop|stop moving) {MOUSE}|i (?:hold|keep) {MOUSE} still|i rest(?= for )|i(?:'m| am) resting {MOUSE}|{MOUSE} (?:rests|stops|stops moving|stays still|is still|is resting|stands still))"
WHEN = r"(?:when|whenever|where|wherever|every time|as soon as)"
SELF = r"(?:by (?:itself|yourself)|on (?:its|your) own|automatically|for me)"
NAME = r"(?:the )?(?:dwell|rest|hover)(?:ing)?[ -]?(?:clicks?|clicking|clicker)"
ON = re.compile(rf"click(?: {SELF}| there)? {WHEN} {STILL}(?: (?:for|after) (?P<span>{SPAN}))?|start clicking (?:{SELF}|{WHEN} {STILL})|(?:turn|switch) on {NAME}|(?:turn|switch) {NAME} on|{NAME} on|(?:start|enable|use) {NAME}")
OFF = re.compile(rf"(?:stop|quit) clicking (?:{SELF}|{WHEN} (?:{STILL}|i rest))|(?:don't|do not) click (?:{SELF}|{WHEN} (?:{STILL}|i rest))|(?:turn|switch) off {NAME}|(?:turn|switch) {NAME} off|{NAME} off|(?:stop|end|disable) {NAME}")
BARE = re.compile(r"(?:stop|quit) clicking")                 # these, and all below but SET, mean this only while it is on
SET = re.compile(rf"(?:rest|dwell|(?:make|let) it rest|(?:make|set) the (?:rest|dwell(?: time)?|resting time))(?: (?:for|to|at))? (?P<span>{SPAN})|wait (?:for )?(?P<wait>{SPAN}) before (?:you click|clicking|each click)")
PACE = re.compile(r"(?:rest|dwell|click) (?:a (?:bit|little) )?(?P<way>longer|shorter|less|sooner|later|faster|slower)|wait (?:a (?:bit|little) )?(?P<wait>longer|less) before (?:you click|clicking)")
NEXT = re.compile(r"(?:(?:make|do) )?(?:the |my )?next (?:one|click|time)(?:'s| is| as| should be| will be)?(?: with)?(?: (?:a|an))? (?:(?P<kind>right|double|normal|left|ordinary|usual|single|plain)[ -]?click|(?P<drag>drag)(?: and drop)?)")
BACK = re.compile(r"(?:cancel|stop|end|forget)(?: the| that| this)? drag(?:ging)?|put it back")


def seconds(span):
    """"two", "1 point 5", "one and a half", "half a": as a number."""
    if not span:
        return None
    if span == "half a second":
        return .5
    first, *rest = span.split()
    n = ONES.get(first) or int(first)
    if "point" in rest:
        tenths = rest[rest.index("point") + 1]
        n += (ONES.get(tenths) or int(tenths)) / 10
    return n + .5 * ("half" in rest)


def lasts(n):
    return "half a second" if n == .5 else "one second" if n == 1 else f"{n:g} seconds"


# ---- when a rest is a click -------------------------------------------------------
class Rest:
    """Only sums: it is given the time, where the pointer is, and a way to look what lies there. It says when to click, and where the ring stands."""

    def __init__(self, hold=HOLD):
        self.hold, self.k = hold, 1.0                   # k: how much the monitor magnifies
        self.left, self.out, self.last = None, None, -1e9       # left: the spot that has to be left first; out: since when it is outside
        self.over()

    def over(self):
        """The next rest begins anew."""
        self.box, self.began, self.since, self.thing, self.next, self.spot = None, 0.0, None, None, 0.0, None

    def leave(self, at):
        """No click before the pointer has really left this spot."""
        self.left, self.out = at, None
        self.over()

    def feed(self, now, at, look):
        """True: click there now. look: what lies there, its window first, or None where nothing may be clicked."""
        gap, self.last = now - self.last, now
        if gap > GAP:
            self.over()
            self.out = None
        if self.left:
            if math.dist(at, self.left) <= LEAVE * self.k:
                self.out = None
                return False
            self.out = now if self.out is None else self.out
            if now - self.out < AWAY:
                return False
            self.left = self.out = None
        x, y = at
        b = self.box and (min(self.box[0], x), min(self.box[1], y), max(self.box[2], x), max(self.box[3], y))
        if not b or max(b[2] - b[0], b[3] - b[1]) > 2 * SLACK * self.k:         # all that it did since it came to rest has to fit into a small square, so a slow drift is no rest
            self.over()
            self.box, self.began = (x, y, x, y), now
            return False
        self.box = b
        if now - self.began < EARLY:
            return False
        due = self.since is not None and now - self.since >= self.hold
        if now < self.next and not due:
            return False
        self.next, thing = now + LOOK, look(at)
        if thing is None or self.thing and thing[0] != self.thing[0]:           # another window came up under it, or one of ours went away
            self.leave(at)
            return False
        if thing != self.thing:
            self.thing, self.since, self.spot = thing, now, at
            return False
        return due


# ---- the mouse itself ---------------------------------------------------------------
u = c.WinDLL("user32", use_last_error=True)             # of its own: other parts give the same functions other types


class Mouse(c.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Key(c.Structure):
    _fields_ = [("key", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Either(c.Union):
    _fields_ = [("mouse", Mouse), ("key", Key)]


class Event(c.Structure):                               # INPUT
    _fields_ = [("kind", w.DWORD), ("of", Either)]


class Threads(c.Structure):                             # GUITHREADINFO
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND), ("capture", w.HWND), ("menu", w.HWND), ("moving", w.HWND), ("caret", w.HWND), ("box", w.RECT)]


for f, args, back in ((u.SendInput, [w.UINT, c.POINTER(Event), c.c_int], w.UINT), (u.GetCursorPos, [c.POINTER(w.POINT)], w.BOOL), (u.WindowFromPoint, [w.POINT], w.HWND), (u.GetAncestor, [w.HWND, w.UINT], w.HWND),
                      (u.GetWindowThreadProcessId, [w.HWND, c.POINTER(w.DWORD)], w.DWORD), (u.GetGUIThreadInfo, [w.DWORD, c.POINTER(Threads)], w.BOOL), (u.GetAsyncKeyState, [c.c_int], w.SHORT), (u.GetSystemMetrics, [c.c_int], c.c_int),
                      (u.GetForegroundWindow, [], w.HWND)):
    f.argtypes, f.restype = args, back


class Hand:
    """Windows' side of it: where the pointer is, what lies under it, and the buttons."""
    MOVE, OFF = 1, 60                                   # the flag for a movement; points: so far off a button lets go of a press without being pressed

    def __init__(self, own=lambda: ()):
        self.own, self.asks, self.high, self.barred = own, {}, {}, False       # own: the programs that are us; asks: what is read of a control, with and without its name; high: which programs may do more than this one; barred: the last look was at one of those

    def where(self):
        p = w.POINT()
        return (p.x, p.y) if u.GetCursorPos(c.byref(p)) else None       # nothing on the lock screen and where Windows asks for a yes

    def window(self, at):
        """The window there, and the part of it that has a handle of its own. Our drawings let everything through, so they are not it."""
        h = u.WindowFromPoint(w.POINT(*at))
        return (u.GetAncestor(h, 2) or h, h) if h else None

    def look(self, at):
        """What lies there, so that it can be told from something else, or None for what is never clicked: our own windows, games, and programs with more rights, where Windows lets no click through."""
        there = self.window(at)
        if not there:
            return None
        pid = w.DWORD()
        u.GetWindowThreadProcessId(there[0], c.byref(pid))
        if pid.value in self.own() or pid.value == os.getpid():
            return None
        if pid.value not in self.high:
            self.high = dict(list(self.high.items())[-50:]) | {pid.value: handover.above(pid.value)}
        shut, self.barred = gaming.closed(there[0]), self.high[pid.value]
        if self.barred or shut == gaming.GAME:
            return None
        return there + self.control(at, not shut)

    def control(self, at, named=True):
        """Which control, where it is and what it says. In a private window only which and where. What stands in a box is never asked for."""
        try:
            a = page.client()
            if named not in self.asks:
                ask = a.CreateCacheRequest()
                for p in (page.RUNTIME, page.RECT, page.KIND) + (page.NAME,) * named:
                    ask.AddProperty(p)
                self.asks[named] = ask
            el = a.ElementFromPointBuildCache(w.POINT(*at), self.asks[named])
            if not el:
                return ()
            b = el.CachedBoundingRectangle
            return tuple(el.GetCachedPropertyValue(page.RUNTIME) or ()), el.CachedControlType, (b.left, b.top, b.right, b.bottom), (el.CachedName or "") if named else ""
        except (page.comtypes.COMError, OSError, ValueError):           # a program that describes nothing. Then its windows have to do
            return ()

    def says(self, at):
        """The words on what would be pressed there, from the inside out. Asked only right before a press, also in a private window: they are weighed and not kept."""
        try:
            a, out, kind = page.client(), [], 0
            el, up = a.ElementFromPoint(w.POINT(*at)), a.ControlViewWalker
            for _ in range(4):
                if not el or (kind := el.CurrentControlType) in HOLDERS:
                    break
                out.append(" ".join((el.CurrentName or "").split())[:300])
                if kind in PRESSED:
                    break
                el = up.GetParentElement(el)
            most = {50005: 3}.get(kind, 8 if kind in PRESSED else 4)         # more words than that are a headline or a sentence
            return [x for x in out if x and len(x.split()) <= most]
        except (page.comtypes.COMError, OSError, ValueError):
            return []

    def lies(self, at):
        """What lies there, from the inside out, as (role, name): the entry of a list too, and the part of the page or window it is in. None: it cannot be read."""
        try:
            a, out = page.client(), []
            el, up = a.ElementFromPoint(w.POINT(*at)), a.ControlViewWalker
            for n in range(6):
                if not el or (kind := el.CurrentControlType) in (50030, 50032):
                    break
                name = " ".join((el.CurrentName or "").split())
                if not n and not name:                  # "Drop to send" can be written in the middle, and he is beside the words
                    found = el.FindAll(4, a.CreatePropertyCondition(page.KIND, 50020))
                    out += [("Text", " ".join((found.GetElement(i).CurrentName or "").split())) for i in range(found.Length if found.Length <= 4 else 0)]
                out.append((ENTRIES.get(kind, "Text" if kind == 50020 else ""), name))
                if kind in ENTRIES or kind in PLACES:
                    break
                el = up.GetParentElement(el)
            top = (self.window(at) or (0,))[0]
            if native.kind(top) == "CabinetWClass":     # beside the entries of a folder window, what is dropped goes into that folder
                out.append(("", native.title(top) or ""))
            return [x for x in out if x[1]]
        except (page.comtypes.COMError, OSError, ValueError):
            return None

    def around(self, at, own):
        """What a window or a page says around a button that is only called "Yes": (the words, is it a dialog)."""
        near = ""
        try:
            a, top = page.client(), (self.window(at) or (0,))[0]
            text, el = a.CreatePropertyCondition(page.KIND, 50020), a.ElementFromPoint(w.POINT(*at))
            for _ in range(25):
                el = el and a.ControlViewWalker.GetParentElement(el)
                if not el or (kind := el.CurrentControlType) == 50030:
                    break
                main = kind == 50032 and el.CurrentNativeWindowHandle == top
                dialog = el.GetCurrentPropertyValue(30174) is True or "dialog" in f"{el.CurrentAriaRole or ''} {el.CurrentLocalizedControlType or ''}".casefold() \
                    or kind == 50032 and (not main or native.kind(top) == "#32770" or not any(el.FindFirst(4, a.CreatePropertyCondition(page.KIND, k)) for k in (50004, 50030, 50008, 50007, 50029, 50023, 50036)))
                if near and not dialog:
                    if main:
                        break
                    continue
                found = el.FindAll(4, text)
                said = [x for i in range(min(found.Length, 60)) for x in [(found.GetElement(i).CurrentName or "").strip()] if x and x != own]
                if dialog:
                    return "\n".join([el.CurrentName or ""] + said)[:2000], True
                near = "\n".join(said)[:1200] if len("".join(said)) > 11 else ""
        except (page.comtypes.COMError, OSError, ValueError, AttributeError):
            pass
        return near, False

    def put(self, at):
        """The pointer goes back to where he rested."""
        return bool(u.SetCursorPos(*map(round, at)))

    def held(self, ours=False):
        """Is a button down? ours: not counted is the one that is held for him."""
        return any(u.GetAsyncKeyState(k) & 0x8000 for k in (1, 2, 4) if not (ours and k == self.main()))

    def holds(self):
        """Is the one that is held for him still down?"""
        return bool(u.GetAsyncKeyState(self.main()) & 0x8000)

    @staticmethod
    def main():
        """The left button as Windows counts them. With a mouse for the left hand it is the other one that clicks."""
        return 2 if u.GetSystemMetrics(23) else 1

    def button(self, name, down):
        right = (name == "right") != (self.main() == 2)
        return Event(0, Either(mouse=Mouse(0, 0, 0, (8 if down else 16) if right else (2 if down else 4), 0, 0)))

    @staticmethod
    def send(events):
        """All at once, so that nothing of his comes in between. Were they all taken?"""
        return u.SendInput(len(events), (Event * len(events))(*events), c.sizeof(Event)) == len(events)

    @staticmethod
    def to(at):
        """The pointer goes there, as one event with what follows: a tracker that moves it all the time cannot come in between."""
        x, y, wide, high = (u.GetSystemMetrics(n) for n in (76, 77, 78, 79))       # all screens together
        return Event(0, Either(mouse=Mouse(*(((2 * round(p - q) + 1) * 65536) // (2 * max(size, 1)) for p, q, size in ((at[0], x, wide), (at[1], y, high))), 0, 0xC001, 0, 0)))

    def press(self, kind, at=None):
        """Right where the pointer is, or there."""
        name = "right" if kind == "right" else "left"
        return self.send(([self.to(at)] if at else []) + ([self.button(name, True)] if kind == "drag" else [self.button(name, d) for d in (True, False)] * (1 + (kind == "double"))))

    def drop(self, at=None):
        return self.send(([self.to(at)] if at else []) + [self.button("left", False)])

    def carries(self, hwnd):
        """Is something of this program being carried, or its window moved? Escape ends both."""
        i, thread = Threads(size=c.sizeof(Threads)), u.GetWindowThreadProcessId(hwnd, None)        # no thread: the window is gone, and 0 would mean the one in front
        return bool(thread and u.GetGUIThreadInfo(thread, c.byref(i)) and (i.flags & 2 or i.capture and native.kind(i.capture) == "CLIPBRDWNDCLASS"))

    def back(self, hwnd, near, k=1.0, began=None):
        """Let go without dropping anything. near: it is where it was picked up, and to let go there would be a click. So it goes off a little first.
        began: where that was. A page that does its own dragging takes any letting go for a drop, so it is taken back to there first."""
        carried = self.carries(hwnd)
        escape = [Event(1, Either(key=Key(27, 1, flags, 0, 0))) for flags in (0, 2)] if near or began or carried else []
        off = [Event(0, Either(mouse=Mouse(0, round(self.OFF * k), 0, self.MOVE, 0, 0)))] if near else [self.to((began[0], began[1] + self.OFF * k))] if began and not carried else []
        return self.send(off + escape + [self.button("left", False)])


# ---- the part of the app --------------------------------------------------------------
class Dwell:
    DO, PROMPT = {"dwell"}, ""                          # the planner has no step for this: only his own words switch it on
    WHOLE = True                                        # "1.5" is "1 5" once the signs are gone

    def __init__(self, host, hand=None):
        self.host, self.lock = host, threading.Lock()   # lock: around every press, so that none comes after a stop
        self.hand = hand or Hand(lambda: getattr(host.s, "own", ()))
        self.rest, self.on, self.kind = Rest(), None, "left"       # on: a mark of its own for each time it is on; kind: what the next one is
        self.drag, self.lost = None, False              # where something was picked up, in which window, when; lost: it is to be let go without dropping it
        self.ring, self.waits, self.warned, self.at = None, "", False, (0, 0)       # ring: what is on the glass; waits: why it waits; warned: he knows about windows with more rights
        self.called, self.moved = False, False          # called: it was switched on in a call, and goes with it; moved: somebody else has moved the pointer
        self.asking, self.since = False, 0.0            # asking: a press waits for his yes; since: when the request began that runs
        self.during, self.mine, self.looked, self.drawn = None, None, -1e9, []        # during: the request that runs; mine: the last one that was only about this; drawn: the monitors

    # ---- his words
    def quick(self, text, window):
        t = reflex.plain(re.sub(r"(\d)[.,](\d)", r"\1 point \2", text))
        if len(t) > 200:
            return None
        step = lambda act, **more: Sure(do="dwell", act=act, **more)
        if m := ON.fullmatch(t):
            return step("on", **({"for": seconds(m["span"])} if m["span"] else dict(more=True)))
        if OFF.fullmatch(t):
            return step("off")
        if m := SET.fullmatch(t):
            return step("set", **{"for": seconds(m["span"] or m["wait"])})
        if not self.on:
            return None
        if BARE.fullmatch(t):
            return step("off", more=True)
        if m := PACE.fullmatch(t):
            return step("pace", way=1 if (m["way"] or m["wait"]) in ("longer", "later", "slower") else -1)
        if m := NEXT.fullmatch(t):
            return step("next", kind="drag" if m["drag"] else m["kind"] if m["kind"] in KINDS else "left")
        return step("back") if self.drag and BACK.fullmatch(t) else None

    def serve(self, step, window):
        act = step.get("act")
        if not isinstance(step, Sure) or getattr(self.host.terppilot, "guest", None):
            raise Trouble("only the user himself switches on that a resting mouse clicks")
        self.mine = getattr(self.host.s, "active", None)
        if step.get("for"):
            self.rest.hold = min(MOST, max(LEAST, step["for"]))
            self.rest.over()
        if act == "on":
            return self.begin()
        if act == "off":
            was = self.on
            self.end()
            return "The resting mouse does not click any more." if was else "It is off already."
        if act == "next":
            self.kind = step["kind"]
            self.rest.over()
            return f"The next one is a {KINDS[self.kind]}." + (" Rest where it begins, then rest where it ends." if self.kind == "drag" else "")
        if act == "back":
            with self.lock:
                self.lost = True
                self.let_go()
            return "I let go of it."
        if act == "pace":
            self.rest.hold = min(MOST, max(LEAST, self.rest.hold + .5 * step["way"]))
            self.rest.over()
        return f"I click after {lasts(self.rest.hold)} of rest." + ("" if self.on else " It is off now. To switch it on, say: click when I rest the mouse.")

    def told(self, step):
        return "Done"

    def begin(self):
        said = f"I click when the mouse has rested for {lasts(self.rest.hold)}. To end it, say: stop clicking by itself."
        if self.on:
            return said
        self.waits, self.kind, self.called, self.moved, self.on = self.away(), "left", bool(getattr(self.host, "live", False)), False, object()
        threading.Thread(target=self.watch, args=(self.on,), daemon=True).start()
        return said + (f" It waits as long as {self.waits}." if self.waits else "")

    def end(self):
        """At once: the thread may be waiting for a window that hangs."""
        self.on = None
        with self.lock:                                 # nobody holds it for longer than a press
            self.lost, self.kind = True, "left"
            self.let_go()
        self.glass()

    # ---- as long as it is on
    def watch(self, me):
        try:
            page.client()                               # every thread has to say once that it wants to ask Windows about controls
        except Exception as e:                          # then the windows alone have to do
            self.host.log("dwell", trouble=repr(e)[:200])
        self.rest.leave(self.hand.where() or self.at)   # where it lies now it was not put for a click
        while self.on is me:
            time.sleep(.02)
            try:
                self.turn(me, time.perf_counter())
            except Exception as e:
                self.rest.over()
                self.host.log("dwell", trouble=repr(e)[:200])
        while self.on is None and self.drag:            # behind the lock screen nothing can be let go
            time.sleep(.3)
            with self.lock:
                self.let_go()

    def turn(self, me, now):
        """One look, fifty times a second."""
        if self.hung_up():
            return self.stop()
        at, s = self.hand.where(), self.host.s
        if now - self.looked > .3 or now < self.looked:
            self.looked, self.waits, self.drawn = now, self.away(), self.host.screens()
        if not at or self.waits:
            self.lost = self.lost or bool(self.drag)
            self.rest.leave(at or self.at)
        self.at = at = at or self.at
        if glide.moving():                              # his word moves the pointer, and he has not stopped it yet
            self.moved = True
        elif self.moved:
            self.moved = False
            self.rest.leave(at)
        self.rest.k = next((z["scale"] for z in self.drawn if z["x"] <= at[0] < z["x"] + z["w"] and z["y"] <= at[1] < z["y"] + z["h"]), 1.0)
        if self.drag and (self.lost or now - self.drag[2] > LONG):
            with self.lock:
                self.lost = True
                self.let_go()
            self.rest.leave(at)
        elif self.drag and now - self.drag[2] > .5 and not self.hand.holds():       # he pressed a button himself, and that ended it. A press of ours can take a moment to count
            self.drag = None
            self.rest.leave(at)
        elif self.hand.held(ours=bool(self.drag)):
            self.rest.leave(at)
        elif busy := self.asking or getattr(s, "active", None) or getattr(self.host, "waiting", False) or self.moved:         # the request may move the pointer, and a question is for him to answer
            if not self.during:
                self.since = now
            self.during = busy
            if self.drag and getattr(s, "active", None) not in (None, self.mine) and now - self.since > 1:         # nothing is carried about while something else works. It takes a moment to know that a request is only about this
                self.lost = True
            self.rest.over()
        elif self.during:
            if self.during != self.mine:
                self.rest.leave(at)
            self.during = self.mine = None
        elif not self.waits and self.rest.feed(now, at, self.hand.look):
            self.click(me, at, now)
        if self.hand.barred and not self.warned:
            self.warned = True
            self.host.push(t="note", text="That window has more rights than I have, so Windows lets me click nothing there")
        self.glass(now)

    def hung_up(self):
        """The call it was switched on in is over, also one that only broke off: nobody would hear him say stop."""
        return self.called and not self.host.live

    def away(self):
        """Why it waits, or nothing."""
        front = u.GetForegroundWindow()
        return "the PC is locked" if native.locked() else "a game fills the screen" if front and gaming.games.at(front) and pc.covers(front) else ""

    def click(self, me, at, now):
        """Once more, right before: is the pointer still there, and the same window under it? Then it is pressed."""
        thing, done = self.rest.thing, False
        kind = "drop" if self.drag else self.kind
        if what := self.risky(at, kind):
            self.asking, self.during, self.since = True, "a question", now       # afterwards, too, the pointer has to leave first
            self.rest.over()
            return threading.Thread(target=self.asked, args=(me, at, thing, kind, what, self.drag), daemon=True).start()
        with self.lock:
            if self.on is not me or self.moved or glide.moving() or self.hung_up():
                return
            here = self.hand.where()
            if not here or math.dist(here, at) > SLACK * self.rest.k or self.hand.window(here) != thing[:2]:
                return self.rest.over()
            if self.drag:
                done = self.hand.drop()
                self.drag = None if done else self.drag
            else:
                done = self.hand.press(self.kind)
                self.drag, self.lost = (here, thing[0], now) if done and self.kind == "drag" else None, False
                self.kind = "left" if done else self.kind
        self.rest.leave(here)
        if done and self.ring:
            self.draw(self.ring, done=True)
            self.ring = None

    def risky(self, at, kind):
        """What to ask him before this is done there, or nothing. The same is asked when he does it by number."""
        if kind == "right":                             # only brings up a menu
            return ""
        if kind == "drop":
            lies = self.hand.lies(at)
            if lies is None:
                return "Drop that where I cannot read what is there"
            hit = next((x for _, x in lies if (len(x.split()) <= 4 or DROPS.search(x)) and (pilot.risky(x) or effects.ends(x) or effects.icon(x) in ("delete", "send", "buy", "post"))), "")
            return hit and f'Drop that on "{hit[:80]}"'
        says = self.hand.says(at)
        if hit := next((x for x in says if pilot.risky(x)), ""):
            return f'Press "{hit[:80]}", where the mouse rested'
        if name := next((x for x in says if effects.vague(x)), ""):         # "Yes" says nothing, and the question above it does
            text, dialog = self.hand.around(at, name)
            if why := (effects.question(text, name, dialog) or (0, dialog and effects.ending(text, "")))[1]:
                return f'Press "{name[:80]}": {pilot.whole(text.strip() if dialog else why, 300)}'
        if kind == "double" and (there := self.hand.window(at)):            # in a list of files that starts a program
            if (lies := self.hand.lies(at)) is None:
                return "Open what the mouse rested on, which I cannot read"
            return strokes.Strokes.opens(types.SimpleNamespace(at=dict(window_id=there[0])), [dict(role=role, label=x) for role, x in lies]) or ""
        return ""

    def asked(self, me, at, thing, kind, what, drag=None):
        """Asks first. After a yes it presses only if the very same thing is still there."""
        try:
            private = gaming.closed(thing[0])
            hidden = "Drop that where the mouse rested, in a private window" if drag else "Press what the mouse rested on, in a private window"
            yes = self.host.approve(hidden if private else privacy.scrub(what), "")           # a dialog can quote a password, and the voice reads the question
            with self.lock:
                if self.drag is not drag:               # he let go of it himself meanwhile, or it took too long
                    return
                if not yes or self.on is not me or self.hung_up() or glide.moving():
                    self.lost = bool(drag)              # then it goes back to where it came from
                    return
                put = self.hand.put(at)
                if drag:
                    time.sleep(.15)                     # what it is held over has to notice that it is back
                if not put or self.hand.look(at) != thing or self.risky(at, kind) != what or math.dist(self.hand.where() or (-9999, -9999), at) > SLACK * self.rest.k:
                    self.lost = bool(drag)
                    return self.host.push(t="note", text="The window changed while I asked, so nothing was " + ("dropped" if drag else "pressed"))
                if drag:
                    self.drag = None if self.hand.drop(at) else drag
                    return
                done = self.hand.press(kind, at)
                self.drag, self.lost = (at, thing[0], time.perf_counter()) if done and kind == "drag" else None, False
                self.kind = "left" if done else self.kind
        except Exception as e:
            self.host.log("dwell", trouble=repr(e)[:200])
        finally:
            self.asking = False

    def let_go(self):
        """What is being dragged is not dropped where the pointer happens to be. Under the lock."""
        if not self.drag:
            self.lost = False
            return
        at, (began, hwnd, _) = self.hand.where(), self.drag
        if at and self.hand.back(hwnd, math.dist(at, began) <= LEAVE * self.rest.k, self.rest.k, began):
            self.drag, self.lost = None, False

    def settle(self):
        """For whoever else moves the pointer: where it stands now he did not put it, so nothing is clicked before it has left."""
        self.moved = True                               # only the thread that watches touches the rest itself

    # ---- on the glass
    def glass(self, now=0.0):
        """The ring stands where he rests, for as long as he does."""
        spot, z = self.rest.spot if self.on else None, None
        if spot:
            z = next((z for z in self.drawn if z["x"] <= spot[0] < z["x"] + z["w"] and z["y"] <= spot[1] < z["y"] + z["h"]), None)
        want = z and (z["id"], round(spot[0] - z["x"]), round(spot[1] - z["y"]), self.rest.since)
        if want == self.ring:
            return
        if self.ring and (not want or want[0] != self.ring[0]):
            self.draw(self.ring)
        self.ring = want
        if want:
            self.host.shell("show-overlay", screen=want[0])
            self.draw(want, max(1, round(1000 * (self.rest.hold - (now - self.rest.since)))))

    def draw(self, ring, ms=0, done=False):
        self.host.push(t="draw", op="dwell", screen=ring[0], x=ring[1], y=ring[2], ms=ms, done=done, tone="amber" if self.drag or self.kind != "left" else "lime")

    # ---- the end
    def stop(self):
        if self.on:
            self.end()
            self.host.push(t="note", text="The resting mouse does not click any more")

    def close(self):
        self.end()
