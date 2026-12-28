"""Which window did he go to himself, and which one just came up?

A click, alt+tab, the taskbar and the Start menu take him somewhere. A chat's popup, an installer or a question for a password comes by itself, often in the very moment he clicks or types,
and what he says then is not meant for it. Looked at a few times a second: where he pressed, and what was open before he did. Only the mouse buttons and the few keys that change windows
are asked about, never a letter.
"""
import ctypes as c
import time

import native

u, w = native.u, native.w
u.GetAncestor.argtypes, u.GetAncestor.restype = [w.HWND, w.UINT], w.HWND
u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], w.HWND
for f in (u.IsWindowVisible, u.IsIconic):
    f.argtypes = [w.HWND]
MOUSE, TAB, ENTER, ESC, ALT, WINS = {1, 2, 4, 5, 6}, 9, 13, 27, 18, {91, 92}
SEEN, LATE = .4, 1.5            # seconds: what was open for less than this before he pressed is nothing he can have meant; and how long a window may take to come up once he chose it
SHELL = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland", "TaskListThumbnailWnd", "Xaml_WindowedPopupClass",
         "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "TaskSwitcherWnd", "ForegroundStaging", "Windows.UI.Core.CoreWindow"}     # the taskbar, alt+tab, Start: from there he goes on to a window


def shell(hwnd):
    return bool(hwnd) and native.kind(hwnd) in SHELL


def bare(hwnd):
    """The taskbar, the Start menu and the bare desktop are no window to work in: when he clicked there, the one he worked in is still the one he means."""
    return shell(hwnd) or native.kind(hwnd) in ("Progman", "WorkerW")


def pointer():
    at = w.POINT()
    u.GetCursorPos(c.byref(at))
    return at


def pressed():
    """What was pressed since the last look, or still is."""
    return {k for k in (*MOUSE, TAB, ENTER, ESC, ALT, *WINS) if native.since(k, "went")}


class Went:
    def __init__(self):
        self.open, self.looked = {}, -9.0               # window -> since when it is there
        self.to, self.at, self.end = None, 0.0, 0.0     # the window he clicked, or "next" after alt+tab and the taskbar; when he pressed; and until when it may come up
        self.last = self.work = None                    # what was in front at the look before this one; and the last window that is no taskbar

    def there(self, hwnd):
        return self.open.get(hwnd, self.at) < self.at - SEEN

    def look(self):
        """The window in front right now, and whether he has just gone there with his own hand."""
        front, down, now = u.GetForegroundWindow(), pressed(), time.monotonic()
        if down & MOUSE:
            self.at, hit = now, u.GetAncestor(u.WindowFromPoint(pointer()), 2)
            self.to = None if not self.there(hit) else "next" if shell(hit) else hit
            self.end = now + LATE
        elif down & WINS or TAB in down and ALT in down or ESC in down and ALT in down or down & {ENTER, TAB} and shell(self.last):
            self.to, self.at, self.end = "next", now, now + LATE
        elif self.to == "next" and (shell(front) or ALT in down):          # he is still choosing
            self.end = now + LATE
        if now - self.looked > .1:
            every = []
            u.EnumWindows(native.PROC(lambda h, _: (u.IsWindowVisible(h) and every.append(h)) or True), 0)
            self.open, self.looked = {h: self.open.get(h, now if self.open else -9.0) for h in every}, now
        hand = bool(front) and now < self.end and (front == self.to or self.to == "next" and front != self.work and not shell(front) and self.there(front) and not u.IsIconic(self.work))
        if hand:
            self.to = None
        if front:
            self.last, self.work = front, self.work if shell(front) else front
        return front, hand
