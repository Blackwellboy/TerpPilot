"""Small tools made with Tk, Python's own windows. Windows is told nothing about what is in them, so sight.py reads their picture; this presses and types there.

Tk believes no message that a button was pressed. It looks up whether the button is down, and which window is at that place. So its own thread, and nobody else's,
is shown the button as held for the moment of the press. Letters it takes only while it believes to have the keyboard, and that it is told, too.
The mouse, the keyboard and the window in front stay as they are.
"""
import ctypes as c
import time
from ctypes import wintypes as w

import chords
import knobs
import native
from gaming import owner
from native import u

KIND = "TkTopLevel"
NOWHERE = "the program did not answer, so nobody knows whether that arrived. Look before you do it again"
FAR = {33, 34, 35, 36, 37, 38, 39, 40, 45, 46}          # the arrows and their neighbours say so in the message
u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], w.HWND
u.GetWindow.argtypes, u.GetWindow.restype = [w.HWND, w.UINT], w.HWND
u.SetWindowPos.argtypes = [w.HWND, w.HWND, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT]


looks = {}              # the thread of a window: when Tk will look where the mouse really is


def awake(hwnd):
    """A quarter of a second after it was told of a mouse Tk looks where that is, finds it somewhere else, and forgets a press that is just going on. It can be late with that, and then
    the press itself wakes it up. So that moment is waited for, and Tk is woken with nothing before it is pressed."""
    them, now = u.GetWindowThreadProcessId(hwnd, None), time.perf_counter()
    due = looks.get(them, 0)
    if now < due - .02:
        return                              # long enough before it
    if now < due + 2:
        time.sleep(max(0, due - now) + .002)
        for _ in range(3):
            tell(hwnd, 0)
            time.sleep(.004)
    for t in [t for t, at in looks.items() if at < now - 60]:
        del looks[t]
    looks[them] = time.perf_counter() + .25


def boxes(hwnd):
    """Where the fields and other parts of such a window are, on the screen. Each is a window of its own, but which of them is a field Windows does not know."""
    parts = [r for h, _, r in native.parts(hwnd) if native.kind(h) == "TkChild"] if native.kind(hwnd) == KIND else []
    within = lambda a, b: a != b and a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]
    return [r for r in parts if not any(within(o, r) for o in parts)]


def tell(hwnd, message, a=0, b=0):
    if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, 800, c.byref(c.c_size_t())):
        raise ValueError(NOWHERE)
    u.PostMessageW(hwnd, 0, 0, 0)               # Tk notes down what it was told and may sleep on it until something is in its mail


def on_top(hwnd, at):
    """Is this window what one would touch at that place?"""
    return u.GetAncestor(u.WindowFromPoint(w.POINT(*at)), 2) == hwnd


class bared:
    """Tk takes a press only where nothing lies over it. So a covered window comes up over what covers it, for these few milliseconds and without the keyboard, and goes back to where it was."""

    def __init__(self, hwnd, at):
        self.hwnd, self.at, self.above = hwnd, at, []

    def under(self, h):
        """Not moved, not resized, not activated."""
        return u.SetWindowPos(self.hwnd, h, 0, 0, 0, 0, 0x213)

    def __enter__(self):
        if on_top(self.hwnd, self.at):
            return
        over, h = u.GetAncestor(u.WindowFromPoint(w.POINT(*self.at)), 2), self.hwnd
        while h := u.GetWindow(h, 3):
            if u.GetWindow(h, 4) != self.hwnd:              # its own small windows move along
                self.above.append(h)
        if over in self.above and not u.GetWindowLongW(w.HWND(over), -20) & 8:             # a window that stays on top stays there
            self.under(u.GetWindow(over, 3))
        if not on_top(self.hwnd, self.at):
            self.__exit__()
            raise ValueError("another window lies over that place, and this program takes a press only where nothing covers it. That window has to be moved or closed first")
        time.sleep(.02)

    def __exit__(self, *_):
        if self.above:
            time.sleep(.03)                     # Tk looks again who is at that place, a moment after the press
        any(u.IsWindow(w.HWND(h)) and self.under(h) for h in self.above)        # under the nearest one that is still there


def press(hwnd, x, y, *, menu=None):
    """x, y: a place on the screen."""
    part = knobs.under(hwnd, x, y)
    p = w.POINT(x, y)
    u.ScreenToClient(part, c.byref(p))
    spot = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF          # for a program that ignores display scaling Windows changes the numbers itself
    end = time.perf_counter() + 2
    while u.GetForegroundWindow() == hwnd and any(u.GetAsyncKeyState(k) & 0x8000 for k in (1, 2, 16, 17, 18)):      # he is just pulling something in this very window, and what is held there would be forgotten
        if time.perf_counter() > end:
            raise ValueError("he holds a key or a mouse button down in that window right now, so nothing was pressed")
        time.sleep(.02)
    awake(hwnd)
    if menu:
        menu.bind(hwnd, part, x, y)
    if native.kind(part).upper() == "BUTTON":
        with bared(hwnd, (x, y)):
            if menu:
                menu.before_press()
            return held(hwnd, part, spot)
    before = set(knobs.tops(owner(hwnd)))
    def push():
        with bared(hwnd, (x, y)):
            if menu:
                menu.before_press()
            held(hwnd, part, spot)
    with listening(hwnd):                       # so that the cursor really goes into a field that is pressed
        if menu:
            return menu.open(before, push)
        push()
        opened(hwnd, before)


def held(hwnd, part, spot):
    me, them = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None)
    was, now = (c.c_ubyte * 256)(), (c.c_ubyte * 256)()
    if not u.AttachThreadInput(me, them, True):
        raise ValueError("that window does not take presses right now")
    try:
        if not u.GetKeyboardState(was):
            raise ValueError("I could not read the keyboard state, so nothing was pressed")
        c.memmove(now, was, 256)
        for k in (1, 2, 4, *chords.MODS):       # ctrl that he holds for something else would make another press of it
            now[k] = 0
        try:
            for message, down in ((0x200, 0), (0x201, 1), (0x202, 0)):
                now[1] = 0x80 * down
                changed = u.SetKeyboardState(now)
                if changed or message == 0x202:
                    try:
                        tell(part, message, down, spot)
                    except ValueError:
                        if down:                # a timeout can mean it was delivered
                            now[1] = 0
                            u.SetKeyboardState(now)
                            tell(part, 0x202, 0, spot)
                        raise
                if not changed:
                    raise ValueError(NOWHERE)
        finally:
            if not u.SetKeyboardState(was):
                raise ValueError("I could not restore the keyboard state after that press")
    finally:
        if not u.AttachThreadInput(me, them, False):
            raise ValueError("I could not detach from that window's keyboard")


def opened(hwnd, before, *, menus=True):
    """A menu or a list that this press opened is a window of its own without any words Windows knows. It is closed again, and that is said."""
    for _ in range(5):
        tell(hwnd, 0)                           # answered only when Tk is through with what it had to do
        time.sleep(.005)
    thread = u.GetWindowThreadProcessId(hwnd, None)
    for h in set(knobs.tops(owner(hwnd))) - before:
        if not thread or u.GetWindowThreadProcessId(h, None) != thread:
            continue
        menu = native.kind(h) == knobs.POPUP
        if menu and menus or native.kind(h) == KIND and not u.GetWindowLongW(w.HWND(h), -16) & 0xC00000:          # without a title bar
            if menu:
                u.PostMessageW(w.HWND(h), 0x100, knobs.ESCAPE, 1)
            else:
                key(h, knobs.ESCAPE)
            time.sleep(.05)
            with listening(hwnd):               # Tk gives the keyboard back to where it was before the menu, and does that only now
                tell(hwnd, 0)
            if not knobs.until(lambda: not u.IsWindowVisible(w.HWND(h)), .4):
                raise ValueError("that opens a menu or a list, and it is still open. Only he can close it")
            raise ValueError("that opens a menu or a list, and in this program I cannot choose from one in the background, so I closed it again. Only he can choose there")


class listening:
    """The window is told that it has the keyboard, unless it does, and that it is gone again afterwards. The real keyboard stays where he types."""

    def __init__(self, hwnd):
        self.to = None if chords.focus(hwnd) else u.GetWindow(hwnd, 5)          # its inside, a window as well

    def __enter__(self):
        if self.to:
            tell(self.to, 7)

    def __exit__(self, *_):
        if self.to:
            u.SendMessageTimeoutW(self.to, 8, 0, 0, 2, 800, c.byref(c.c_size_t()))


def strike(hwnd, code):
    how = 1 | u.MapVirtualKeyW(code, 0) << 16 | (1 << 24) * (code in FAR)
    tell(hwnd, 0x100, code, how)
    tell(hwnd, 0x101, code, c.c_long(how | 3 << 30).value)


def key(hwnd, code):
    with listening(hwnd):
        strike(hwnd, code)


def write(hwnd, text):
    units = text.replace("\r\n", "\n").encode("utf-16-le")
    with listening(hwnd):
        for i in range(0, len(units), 2):
            n = int.from_bytes(units[i:i + 2], "little")
            strike(hwnd, {10: 13, 13: 13, 9: 9}[n]) if n in (9, 10, 13) else tell(hwnd, 0x102, n, 1)


def hands(call, tool, args):
    """click at a place, type_text and press_key for such a window, in the driver's own form of answer. The rest is the driver's."""
    start, why, hwnd = time.perf_counter(), "", args.get("window_id") or args["target"]["window_id"]
    code = chords.CODES.get(str(args.get("key")).casefold())
    if not (tool == "click" and "x" in args or tool == "type_text" or tool == "press_key" and code and args.get("delivery_mode") != "foreground"):
        return call(tool, **args)
    try:
        if not u.IsWindowEnabled(hwnd):
            raise ValueError("a dialog of this program is open and has to be answered first")
        if tool == "click":
            box = w.RECT()
            c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(box), c.sizeof(box))
            press(hwnd, box.left + round(args["x"]), box.top + round(args["y"]))
        elif tool == "type_text":
            write(hwnd, args["text"])
        else:
            key(hwnd, code)
    except ValueError as e:
        why = str(e)
    return dict(ok=not why, text=why, data={}, image=None, ms=round(1000 * (time.perf_counter() - start), 1))
