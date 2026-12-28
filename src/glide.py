"""The real mouse pointer: where a move leads on several monitors, and a glide that goes on until he says stop. pointer.py knows the words for it.

Nothing here presses anything, but for the one real click that pointer.py asks for after it has weighed what lies there. It is a file of its own because
app.py has to stop a glide at once and loads nothing heavy for that.
"""
import ctypes as c
import math
import threading
import time
from ctypes import wintypes as w

import native
from pc import Trouble

PACE, FASTER, SLOWEST, FASTEST = 160, 1.6, 25, 1600         # points a second, and how much "faster" is
TICK, LONGEST, WAITS = .01, 60, 5           # seconds: between two steps of a glide, for all of one, and at the edge for "down" or "other way"
HAND = 4                # pixels off its way: then a hand is on the mouse
now = None              # what glides at the moment. Only ever one


# ---- where on the monitors ------------------------------------------------------
def screen_at(screens, x, y):
    """The monitor this point is on, or the nearest one."""
    far = lambda s: math.hypot(max(s["x"] - x, 0, x - s["x"] - s["w"] + 1), max(s["y"] - y, 0, y - s["y"] - s["h"] + 1))
    return min(screens, key=far)


def along(screens, x, y, by, axis):
    """From here straight on over all monitors that join each other, as far as they go. axis: 0 sideways, 1 up and down."""
    (p, q), (a, b), (n, m) = (((x, y), ("x", "y"), ("w", "h")), ((y, x), ("y", "x"), ("h", "w")))[axis]
    spans = sorted((s[a], s[a] + s[n]) for s in screens if s[b] <= q < s[b] + s[m])
    low, high = next(((l, h) for l, h in spans if l <= p < h), (p, p + 1))
    for _ in spans:                             # one monitor after the other, on both sides
        low, high = min([l for l, h in spans if l <= low <= h] + [low]), max([h for l, h in spans if l <= high <= h] + [high])
    return min(max(p + by, low), high - 1)


def travel(screens, x, y, dx, dy):
    """Where that leads. It ends at the edge, slides along it, and goes over to the next monitor only where there is one."""
    s = screen_at(screens, x, y)
    x, y = min(max(x, s["x"]), s["x"] + s["w"] - 1), min(max(y, s["y"]), s["y"] + s["h"] - 1)
    x = along(screens, x, y, dx, 0) if dx else x
    return x, along(screens, x, y, dy, 1) if dy else y


def spot_in(box, at, x, y, inset):
    """A part of a box as a point. Never quite on its edge: some corners of the screen do something, and those of a window are for its size. None: as it is."""
    l, t, r, b = box
    put = lambda v, low, high, old: min(max(old, low), high - 1) if v is None else min(max(low + v * (high - low), low + inset), high - 1 - inset)
    return put(at[0], l, r, x), put(at[1], t, b, y)


def screen_named(screens, which, x, y):
    """"the other screen", "the left screen", "screen 2". Raises if there is none."""
    here, row = screen_at(screens, x, y), sorted(screens, key=lambda s: (s["x"], s["y"]))
    if len(screens) < 2 and which not in ("main", 1):
        raise Trouble("there is only one screen")
    if isinstance(which, int):
        if which > len(screens):
            raise Trouble(f"there are only {len(screens)} screens")
        return screens[which - 1]
    if which == "main":
        return next((s for s in screens if s.get("main")), screens[0])
    if which in ("left", "right"):
        return row[0] if which == "left" else row[-1]
    return screens[(screens.index(here) + 1) % len(screens)]


def whereabouts(screens, x, y):
    """"at the top left of the right screen"."""
    s = screen_at(screens, x, y)
    third = lambda v, names: names[min(2, max(0, int(3 * v)))]
    v, h = third((y - s["y"]) / s["h"], ("top", "", "bottom")), third((x - s["x"]) / s["w"], ("left", "", "right"))
    row = sorted(screens, key=lambda z: (z["x"], z["y"]))
    name = "the screen" if len(row) < 2 else f"the {('left', 'right')[row.index(s)]} screen" if len(row) == 2 and row[0]["x"] != row[1]["x"] else f"the {('upper', 'lower')[row.index(s)]} screen" if len(row) == 2 else f"screen {screens.index(s) + 1}"
    return f"at the {' '.join(filter(None, (v, h)))} of {name}" if v or h else f"in the middle of {name}"


# ---- the mouse itself -------------------------------------------------------------
class Mouse:
    """Everything about the real pointer that needs Windows is in these lines."""

    def __init__(self):
        self.u = u = c.WinDLL("user32", use_last_error=True)
        for f, args, back in ((u.GetCursorPos, [c.POINTER(w.POINT)], w.BOOL), (u.SetCursorPos, [c.c_int, c.c_int], w.BOOL), (u.WindowFromPoint, [w.POINT], w.HWND), (u.GetAncestor, [w.HWND, w.UINT], w.HWND), (u.GetWindow, [w.HWND, w.UINT], w.HWND),
                              (u.MenuItemFromPoint, [w.HWND, w.HMENU, w.POINT], c.c_int), (u.GetMenuStringW, [w.HMENU, w.UINT, w.LPWSTR, c.c_int, w.UINT], c.c_int)):
            f.argtypes, f.restype = args, back

    def where(self):
        p = w.POINT()
        if not self.u.GetCursorPos(c.byref(p)):          # the lock screen, or a question of Windows itself
            raise Trouble("Windows does not let me at the mouse right now")
        return p.x, p.y

    def put(self, x, y):
        """There, and where it really is then. On the way to a monitor with another scaling Windows can land beside it the first time."""
        want = round(x), round(y)
        for _ in range(2):
            if not self.u.SetCursorPos(*want):
                raise Trouble("Windows does not let me move the mouse right now")
            if (at := self.where()) == want:
                break
        return at

    def over(self, x, y):
        """The whole window at this point, and the one it belongs to if it is a menu or a bubble."""
        top = self.u.GetAncestor(self.u.WindowFromPoint(w.POINT(round(x), round(y))), 2)
        return top, top and self.u.GetWindow(top, 4)

    def entry(self, x, y):
        """The words of the entry of a classic menu that is open at this point. "" for one without words, None where there is no such menu."""
        top = self.over(x, y)[0]
        if not top or native.kind(top) != "#32768":
            return None
        menu, name = w.HMENU(native.send(top, 0x1E1)), c.create_unicode_buffer(300)         # 0x1E1: which menu the window shows
        n = self.u.MenuItemFromPoint(None, menu, w.POINT(round(x), round(y)))
        if n < 0 or not self.u.GetMenuStringW(menu, n, name, 300, 0x400):
            return ""
        return " ".join(name.value.split("\t")[0].replace("&", "").split())

    def click(self, button="left"):
        """Pressed for real, where it stands: for a menu that is open, and for the right button in a normal window, whose menu comes up at the mouse. Only after everything was weighed."""
        from strokes import Layer
        Layer.button(button, True)
        try:
            time.sleep(.03)
        finally:
            Layer.button(button, False)


class Glide:
    """The mouse goes on by itself: until he says stop, until a hand moves it, or until it has stood at the edge for a while."""

    def __init__(self, mouse, screens, way, over=lambda why: None):
        global now
        let_go()
        self.mouse, self.screens, self.way, self.over = mouse, screens, way, over
        self.pace, self.end, self.why, self.at = PACE, threading.Event(), "", mouse.where()
        self.thread, now = threading.Thread(target=self.run, daemon=True), self
        self.thread.start()

    def change(self, how):
        self.pace = max(SLOWEST, min(FASTEST, self.pace * FASTER if how == "faster" else self.pace / FASTER))

    def run(self):
        try:
            self.glide()
        except Trouble as e:
            self.why = str(e)
        finally:
            self.end.set()
        if self.why:
            self.over(self.why)

    def glide(self):
        x, y = last = self.at
        begun = then = moved = time.perf_counter()
        off = [0, 0]
        while not self.end.wait(TICK):
            t = time.perf_counter()
            seen = self.mouse.where()
            off = [off[0] + seen[0] - last[0], off[1] + seen[1] - last[1]]       # a slow hand is a pixel at a time
            if math.hypot(*off) > HAND:
                self.why = "You moved the mouse, so it is yours"
                return
            if seen != last:
                x, y = x + seen[0] - last[0], y + seen[1] - last[1]
            if t - begun > LONGEST:
                self.why = "The mouse stopped, it was going for a minute"
                return
            far = self.pace * screen_at(self.screens, x, y)["scale"] * min(t - then, .05) / math.hypot(*self.way)
            then = t
            to = travel(self.screens, x, y, far * self.way[0], far * self.way[1])
            if math.dist(to, (x, y)) > 1e-6:
                moved = t
            elif t - moved > WAITS:
                self.why = "The mouse is at the edge of the screen"
                return
            if self.end.is_set():
                return
            x, y = to
            if (round(x), round(y)) != seen:
                last = self.mouse.put(x, y)
                if math.dist(last, (x, y)) > 2:         # a program holds it in, or Windows put it somewhere else: from there, then
                    x, y = last
            else:
                last = seen
            self.at = last


def on():
    return bool(now and not now.end.is_set())


def moving():
    """May the mouse still be put somewhere? For a moment longer than on(): the last step can be under way when it is stopped."""
    return bool(now and now.thread.is_alive())


def let_go():
    """The mouse stands still at once. Says whether it was moving."""
    it = now
    if not on():
        return False
    it.end.set()
    if it.thread is not threading.current_thread():
        it.thread.join(.2)
    return True
