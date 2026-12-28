"""Firefox and the browsers made from it: Zen, LibreWolf, Waterfox, Floorp.

They draw their own window and describe it to Windows themselves since Firefox 143, in another way than Chrome does. What is used here stands in Mozilla's source
(accessible/windows/uia/uiaRawElmProvider.cpp, accessible/xul/XULTabAccessible.cpp, browser/base/content/navigator-toolbox.inc.xhtml, widget/windows/nsWindow.cpp
and WinMouseScrollHandler.cpp in github.com/mozilla-firefox/firefox, read on 23 December 2026):
- every part tells the id it has in Firefox's own page, so the row of tabs and the stack of pages are found by name, in any language
- pages of tabs behind are all there, and say that they are off screen
- it has no pattern for scrolling. A turn of the wheel that is sent to it does scroll, and every part can be asked to come into view
- where the cursor was before anybody asked for the first time, it does not say by itself. See recall()
- each key goes to the page that had the cursor last, in whichever of its windows and tabs that is, and not to the window it was sent to. See wake()
For an older one Windows answers in its place, by the old interface, and calls that "Gecko" as well. That one, or one that does not describe itself like this, is worked
as any other program, through the driver. lab/gecko_test.py has the stand-in, and lab/lab_firefox.py lets the other tests of the lab run in a real one.
"""
import contextlib
import ctypes as c
import re
import threading
import time
from ctypes import wintypes as w

import native
import pc
import privacy
import reflex

KIND, FRAME, WHO = "MozillaWindowClass", 30024, 30107
PATIENCE = 1.5                                          # seconds one that has just started gets to say it
known = {}                                              # (window, process) -> does it describe itself; until when that is believed


def ours(hwnd, *, selecting=False):
    """Is this a window of Firefox that can be worked like a page?"""
    if native.kind(hwnd) != KIND:
        return False
    from page import client, comtypes, u                # here, because page.py needs this file
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    says, until = known.get((hwnd, pid.value), (None, 0))
    # Background looks keep their two-second negative cache. When choosing the
    # reader for a job, give a provider that has since woken up one fresh look.
    if time.monotonic() > until or selecting and says is False:
        end, says = time.monotonic() + PATIENCE * (says is None), False        # the first question wakes the part of it that answers, and that takes a moment
        fox = privacy.program(pid.value).casefold() in reflex.FOXES            # Thunderbird has windows of this kind, too
        while fox and not says:
            try:
                el = client().ElementFromHandle(hwnd)
                says = el.GetCurrentPropertyValue(FRAME) == "Gecko" and "MSAA Proxy" not in str(el.GetCurrentPropertyValue(WHO))
            except comtypes.COMError:
                pass
            if says or time.monotonic() >= end:
                break
            time.sleep(.05)
        if says or time.monotonic() > until:           # a quick miss must not prolong the old one
            known[hwnd, pid.value] = says, time.monotonic() + (3600 if says else 2)
    return says


def chosen(page, r, want, wait=1.2):
    """Does the drop-down say so by now?"""
    end = time.perf_counter() + wait
    while time.perf_counter() < end:
        if re.sub(r"\s+", " ", page.value_of(r)).strip().casefold() == " ".join(want.split()).casefold():
            return True
        time.sleep(.03)
    return False


# ---- behind other windows ------------------------------------------------------------
# Firefox gives each key to the page that had the cursor last. While he works in one of its windows, that is the page he sees, even for a letter that was sent to another window.
# While he works in another program it is the page he saw last, and a new tab gets nothing. It also goes on naming the box that had the cursor then. All of that is right only in the
# window that is active. So before it is worked in, a window that is behind is made the active one of Firefox's own. What he has in front stays in front and keeps his keys, and
# the order of the windows stays as it was. When nothing was done there for a while, it is told that it is not active any more, or his next click would not count as coming back to it.
IDLE = 15                                               # seconds. In between a list that has dropped down has to stay open
woken, door = {}, threading.RLock()                     # window -> when something was last done in it


class Input(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND), ("capture", w.HWND), ("menu", w.HWND), ("moving", w.HWND), ("caret", w.HWND), ("box", w.RECT)]


@contextlib.contextmanager
def raised(host, window, asked=True):
    """Around an address in a tab of its own. While he is in another window of the same Firefox, that one would get what is typed. So the window comes up for that long, and then the one he had comes
    back, unless he went somewhere else himself. Not over a game, not where others see his screen, and not for something he did not ask for (asked). Then that is said before a tab is opened."""
    hwnd, his, desk = window.at["window_id"], native.u.GetForegroundWindow(), host.desktop
    if not getattr(window, "fox", False) or not elsewhere(hwnd):
        yield
        return
    import gaming, habits, undo, veil                   # here, because page.py needs this file
    from pilot import Stop
    no = pc.Trouble("You are in another window of Firefox, and that one gets everything that is typed. Go to the one I need, or to another program, then ask me again")
    was, find = desk.front, lambda h: next((x for x in desk.windows() if x["window_id"] == h), None)
    if not asked or gaming.games.at(his) or veil.why(host) or not (x := find(hwnd)):
        raise no
    undo.until(lambda: not habits.by_hand(his, 400), 2)             # what he types at this moment would go into Firefox
    try:
        with contextlib.suppress(Stop):
            desk.front_of(x)
        if not undo.until(lambda: native.u.GetForegroundWindow() == hwnd, 1):
            raise no
        yield
    finally:
        if native.u.GetForegroundWindow() in (hwnd, his) and (x := find(his) or was != hwnd and find(was)):
            with contextlib.suppress(Stop):
                desk.front_of(x)
            desk.front = was                    # "this window" is still the one he worked in


def front():
    return native.u.GetForegroundWindow()


def owner(hwnd, x):
    """Does x belong to this window, as its menus and questions do?"""
    while x:
        if x == hwnd:
            return True
        x = native.u.GetWindow(w.HWND(x), 4)
    return False


def above(hwnd):
    """The window that lies over it, without what nobody sees. Nothing if that always stays on top: then no other one lies there."""
    x, u = hwnd, native.u
    while x := u.GetWindow(w.HWND(x), 3):
        if u.IsWindowVisible(w.HWND(x)) and not owner(hwnd, x):
            return None if u.GetWindowLongW(w.HWND(x), -20) & 8 else x


def elsewhere(hwnd):
    """Is he in another window of the same Firefox? That one has the keys then."""
    x, pid, its = front(), w.DWORD(), w.DWORD()
    if not x or x == hwnd:
        return False
    native.u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    native.u.GetWindowThreadProcessId(w.HWND(x), c.byref(its))
    return pid.value == its.value and not owner(hwnd, x)


def state(hwnd):
    i = Input(c.sizeof(Input))
    return i if native.u.GetGUIThreadInfo(native.u.GetWindowThreadProcessId(w.HWND(hwnd), None), c.byref(i)) else Input()


def active(hwnd):
    """Does this window take itself for the active one? Only then is it true what it says about the cursor."""
    return owner(hwnd, front()) or state(hwnd).active == hwnd


def answers(hwnd):
    """One that hangs would hold up whoever makes it the active one, and meanwhile nothing could be typed or stopped anywhere."""
    return bool(native.u.SendMessageTimeoutW(w.HWND(hwnd), 0, 0, 0, 2, 800, c.byref(c.c_size_t())))


def give(hwnd, to):
    """Windows makes `to` the active window among those of Firefox and of this thread. Between programs nothing changes: that would take another call."""
    if not answers(hwnd):
        return
    me, them, m = native.k.GetCurrentThreadId(), native.u.GetWindowThreadProcessId(w.HWND(hwnd), None), w.MSG()
    native.u.PeekMessageW(c.byref(m), None, 0, 0, 0)    # without a queue of its own a thread cannot be joined
    if native.u.AttachThreadInput(me, them, True):
        try:
            if not owner(hwnd, front()) and not elsewhere(hwnd):        # he can have come back to it just now, or gone to another window of this Firefox: that one would lose the keyboard
                native.u.SetActiveWindow(w.HWND(to))
        finally:
            native.u.AttachThreadInput(me, them, False)


def wake(hwnd):
    """Before a press or a key. No: he is in another window of the same Firefox, and what is typed would land there; or Windows did not make this one active. A press, and a text that is
    given to a box itself, do work then."""
    if owner(hwnd, front()):
        return True
    if elsewhere(hwnd):
        return False
    with door:
        if state(hwnd).active != hwnd:
            over = above(hwnd)
            give(hwnd, hwnd)
            if over and above(hwnd) != over and not owner(hwnd, front()):       # it rose above other windows of Firefox
                native.u.SetWindowPos(w.HWND(hwnd), w.HWND(over), 0, 0, 0, 0, 0x4213)       # no new place, size or activity, and no waiting for it
            end = time.monotonic() + .3
            time.sleep(.08)                             # it takes a moment until the page has heard of it and says where its cursor is
            while not active(hwnd) and time.monotonic() < end:
                time.sleep(.02)
            if not active(hwnd) or elsewhere(hwnd):     # it did not work, or he went to another window of it just now
                return False
        if not woken:
            threading.Thread(target=watch, daemon=True).start()
        woken[hwnd] = time.monotonic()
        light[1] = max(light[1], time.monotonic() + AWAKE)
    return True


def why(hwnd):
    """What he is told when wake() says no."""
    return ("he is in another window of Firefox, and that one gets everything that is typed. Nothing more was typed here" if elsewhere(hwnd) else
            "Firefox does not take keys behind other windows right now, so nothing more was typed here") + ". Bring this window to the front first"


told = set()                                            # processes that have said where their cursor is, or were made to


def recall(page):
    """Its pages only begin to note where the cursor is when somebody asks for the first time. So one that was already in a box by then, in a chat he had open for instance, is in no box for
    whoever asks, not even after a press on that very box: for the page nothing has changed. The page as a whole has it then, as when he really is in none. It is over as soon as he comes back to the
    window from somewhere else. So the first time Firefox is told that he left and is back. Nothing is taken from him: his keys go where they went. But a page hears of it, and one can close a menu then. So only if
    he is in a box and nothing says so: Windows knows that he is in one, because the line that blinks there is shown to it. Yes: it was told, so whoever asks has to look again."""
    hwnd, pid = page.at["window_id"], w.DWORD()
    native.u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    if not pid.value or pid.value in told or not page.doc or not active(hwnd) or not state(hwnd).caret:
        return False
    from page import comtypes                           # here, because page.py needs this file
    there = lambda: (e := page.has_it()) and e.CurrentControlType != 50030
    with door:
        if pid.value in told:
            return False
        try:
            if there():
                told.add(pid.value)
                return False
        except comtypes.COMError:                       # that page is just going: asked again later
            return False
        for message, way in ((0x6, 0), (0x8, 0), (0x6, 1), (0x7, 0)):               # not the active window, no keyboard; and both again
            if not active(hwnd):                        # he went to another window just now, and that one has it
                return False
            native.u.SendNotifyMessageW(w.HWND(hwnd), message, w.WPARAM(way), w.LPARAM(0))          # these wait for nothing, and none gets lost: it would stay in between
        told.add(pid.value)
        end = time.monotonic() + .4
        with contextlib.suppress(comtypes.COMError):
            while not there() and time.monotonic() < end:
                time.sleep(.01)
        return True


def rest(hwnd):
    """It is not the active window any more, as after he has gone to another program."""
    if owner(hwnd, front()) or state(hwnd).active != hwnd:
        return
    other = native.u.CreateWindowExW(0x08000080, "Static", None, 0x80000000, 0, 0, 0, 0, None, None, None, None)        # never shown
    try:
        give(hwnd, other)
    finally:
        native.u.DestroyWindow(w.HWND(other))


# While other windows cover all of its window, Firefox puts a page to sleep: it calls everything on it out of sight, and what changes there it says seconds later or not at all. native.lit() wakes it.
# That lasts until nothing was read or typed there for a while, and then it can sleep again.
AWAKE, light = 15, [False, 0]                           # seconds; is it on, and until when


def rouse(hwnd, doc, wait=1):
    """Is this page awake, or is it by now? doc: the one in front in that window."""
    if light[0]:
        light[1] = time.monotonic() + AWAKE
    if not doc.CurrentIsOffscreen:
        return True
    if native.u.IsIconic(w.HWND(hwnd)):
        return False
    with door:
        light[1] = time.monotonic() + AWAKE
        if not light[0]:
            light[0] = True
            threading.Thread(target=shine, daemon=True).start()
    end = time.monotonic() + wait
    while doc.CurrentIsOffscreen:
        if time.monotonic() > end:
            return False
        time.sleep(.015)
    time.sleep(.05)                                     # it says what has changed meanwhile the next time it draws
    return not doc.CurrentIsOffscreen                   # and he can have gone to another tab


def shine():
    try:
        with native.lit():
            while True:
                time.sleep(.2)
                with door:
                    if time.monotonic() > light[1]:
                        light[0] = False
                        return
    except BaseException:                               # otherwise it is another one's by now
        light[0] = False
        raise


def watch():
    while True:
        time.sleep(min(.5, IDLE / 4))
        with door:
            for hwnd, when in list(woken.items()):
                if time.monotonic() - when > IDLE and not state(hwnd).capture:          # nothing is being dragged
                    rest(hwnd)
                    del woken[hwnd]
            if not woken:
                return
