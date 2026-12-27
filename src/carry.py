"""Real drag and drop, the kind Windows carries: cards on a board, sortable lists, links and pictures, files onto a page or an app.

Here the app that is dragged from stops listening to the mouse and asks Windows where the pointer is, and Windows drops at his pointer.
So the carrying is done twice. A window nobody can see lies under his pointer for that moment and takes what the app thinks it is dragging
there. The same thing is then carried a second time, by this program and to the place that was meant. The app sees one normal drag and
drop with its own data. His mouse is never moved, and nothing can land in the window he happens to point at.

The second time Windows must believe that the pointer is somewhere else. It asks for that through a few functions of ole32.dll, and in
this program's own copy of it those answer with the place that is meant, for the one thread that is carrying and only while it is.
"""
import ctypes as c
import os
import threading
import time
from collections import deque
from ctypes import wintypes as w

import page as pages                                                     # noqa: F401  before comtypes: it sets how that starts
import comtypes
from comtypes import COMMETHOD, COMObject, GUID, HRESULT, IUnknown
from gecko import Input
from native import k, kind
from pc import Trouble

# Handles of its own: the types set here change nothing elsewhere.
u, ole, shell, reg = c.WinDLL("user32", use_last_error=True), c.OleDLL("ole32"), c.WinDLL("shell32"), c.WinDLL("advapi32")
COPY, MOVE, LINK = 1, 2, 4
DROP, CANCEL = 0x40100, 0x40101
KEYS = (1, 16, 17, 18, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)              # the left button, shift, ctrl and alt
WAY = dict(shift=4, ctrl=8, control=8, alt=32)
PROC = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
HEARD = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
u.SetWinEventHook.argtypes, u.SetWinEventHook.restype, u.UnhookWinEvent.argtypes = [w.DWORD, w.DWORD, w.HMODULE, HEARD, w.DWORD, w.DWORD, w.DWORD], w.HANDLE, [w.HANDLE]


class Msg(c.Structure):
    _fields_ = [("hwnd", w.HWND), ("message", w.UINT), ("wide", w.WPARAM), ("long", w.LPARAM), ("time", w.DWORD), ("x", c.c_long), ("y", c.c_long)]


class Class(c.Structure):
    _fields_ = [("style", w.UINT), ("proc", PROC), ("a", c.c_int), ("b", c.c_int), ("inst", w.HINSTANCE), ("icon", w.HICON), ("cursor", w.HANDLE), ("brush", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


for f, args, back in ((u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p], w.HWND), (u.DefWindowProcW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], c.c_ssize_t),
                      (u.PeekMessageW, [c.POINTER(Msg), w.HWND, w.UINT, w.UINT, w.UINT], w.BOOL), (u.DispatchMessageW, [c.POINTER(Msg)], c.c_ssize_t), (u.SetLayeredWindowAttributes, [w.HWND, w.DWORD, w.BYTE, w.DWORD], w.BOOL),
                      (u.SetWindowPos, [w.HWND, w.HWND, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT], w.BOOL), (u.DestroyWindow, [w.HWND], w.BOOL), (u.WindowFromPoint, [w.POINT], w.HWND), (u.GetCursorPos, [c.POINTER(w.POINT)], w.BOOL),
                      (u.PostMessageW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL), (u.GetGUIThreadInfo, [w.DWORD, c.POINTER(Input)], w.BOOL), (u.GetWindowThreadProcessId, [w.HWND, c.POINTER(w.DWORD)], w.DWORD),
                      (u.SendMessageTimeoutW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)], c.c_ssize_t), (k.GetCurrentThread, [], w.HANDLE), (k.SetThreadPriority, [w.HANDLE, c.c_int], w.BOOL),
                      (u.RealChildWindowFromPoint, [w.HWND, w.POINT], w.HWND), (u.ScreenToClient, [w.HWND, c.POINTER(w.POINT)], w.BOOL), (k.GetModuleHandleW, [w.LPCWSTR], c.c_void_p), (reg.RegOpenKeyExW, [c.c_void_p, w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p], c.c_long), (k.CreateEventExW, [c.c_void_p, w.LPCWSTR, w.DWORD, w.DWORD], w.HANDLE),
                      (k.VirtualProtect, [c.c_void_p, c.c_size_t, w.DWORD, c.POINTER(w.DWORD)], w.BOOL)):
    f.argtypes, f.restype = args, back


class Source(IUnknown):                         # IDropSource
    _iid_ = GUID("{00000121-0000-0000-C000-000000000046}")
    _methods_ = [COMMETHOD([], HRESULT, "QueryContinueDrag", (["in"], w.BOOL, "esc"), (["in"], w.DWORD, "keys")), COMMETHOD([], HRESULT, "GiveFeedback", (["in"], w.DWORD, "effect"))]


class Target(IUnknown):                         # IDropTarget
    _iid_ = GUID("{00000122-0000-0000-C000-000000000046}")
    _methods_ = [COMMETHOD([], HRESULT, "DragEnter", (["in"], c.c_void_p, "data"), (["in"], w.DWORD, "keys"), (["in"], c.c_longlong, "at"), (["in"], c.POINTER(w.DWORD), "effect")),
                 COMMETHOD([], HRESULT, "DragOver", (["in"], w.DWORD, "keys"), (["in"], c.c_longlong, "at"), (["in"], c.POINTER(w.DWORD), "effect")), COMMETHOD([], HRESULT, "DragLeave"),
                 COMMETHOD([], HRESULT, "Drop", (["in"], c.c_void_p, "data"), (["in"], w.DWORD, "keys"), (["in"], c.c_longlong, "at"), (["in"], c.POINTER(w.DWORD), "effect"))]


def carried(hwnd):
    """Is Windows carrying something for this window's app right now? Then a hidden window of OLE holds the mouse of that thread."""
    i, thread = Input(c.sizeof(Input)), u.GetWindowThreadProcessId(hwnd, None)      # no thread: the window is gone, and 0 would mean the one in front
    return bool(thread and u.GetGUIThreadInfo(thread, c.byref(i)) and i.capture and kind(i.capture) == "CLIPBRDWNDCLASS")


class Held:
    """For as long as this lasts the app believes that the left button is held, or the one with this number, or with 0 none, and of shift, ctrl and alt only `keys`. Browsers ask for that before they let anything be carried,
    and Windows puts it into every movement it makes up by itself. It takes a thread that does nothing else: the moment it lets go of the app, all is as before."""

    def __init__(self, hwnd, keys=(), button=1):
        self.hwnd, self.button, self.down, self.ready, self.end, self.rounds, self.puts = hwnd, button, {button, *keys} - {0}, threading.Event(), threading.Event(), 0, 0
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        self.ready.wait(1)

    def run(self):
        me, them, keys = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(self.hwnd, None), (c.c_ubyte * 256)()
        k.SetThreadPriority(k.GetCurrentThread(), 15)       # so that it is not late on a full PC: an app that finds the button up lets go at once
        joined = u.AttachThreadInput(me, them, True)
        k.SetThreadPriority(k.GetCurrentThread(), 15)                       # it sleeps nearly all the time, but on a busy PC it has to come round in time

        def put(down):
            u.GetKeyboardState(keys)
            if any((keys[x] & 0x80 > 0) != down(x) for x in {*KEYS, self.button}):
                for x in {*KEYS, self.button}:
                    keys[x] = 0x80 if down(x) else 0
                u.SetKeyboardState(keys)
                self.puts += 1
        try:
            end = time.perf_counter() + 15
            while time.perf_counter() < end:
                if joined:
                    put(lambda x: x in self.down)           # again and again: it is lost when another thread lets go of the app
                self.rounds += 1
                self.ready.set()
                if self.end.wait(.004):
                    break
        finally:
            if joined:
                put(lambda x: u.GetAsyncKeyState(x) & 0x8000 > 0)           # as his own hands have it
                u.AttachThreadInput(me, them, False)

    def let_go(self):
        """The button is no longer held. Firefox goes by this and not by the message: told of the release too early, it takes it for one more movement, and the page goes on dragging."""
        self.down = self.down - {self.button}
        time.sleep(.012)
        self.told()

    def told(self):
        """Wait until the app has been told what is held now, however busy the PC is."""
        was, end = self.rounds, time.perf_counter() + .3
        while self.rounds < was + 2 and time.perf_counter() < end:          # the first round may have begun before
            time.sleep(.004)

    def settle(self):
        """Before the first press: some milliseconds after joining an app, with one of the next messages it fetches, Windows puts its keys right once more. That must be over, or it falls on the press."""
        end = time.perf_counter() + .2
        while self.down and self.puts < 2 and time.perf_counter() < end:
            u.PostMessageW(self.hwnd, 0, 0, 0)
            time.sleep(.004)

    def read(self, times=3):
        """Wait until the app has been through what was posted to it, however busy the PC is: what is asked overtakes what is posted, so not just once."""
        for _ in range(times):
            time.sleep(.01)
            u.SendMessageTimeoutW(self.hwnd, 0, 0, 0, 2, 800, c.byref(c.c_size_t()))

    def stop(self):
        self.end.set()
        self.thread.join(1)


def slots():
    """Where this program's copy of ole32 keeps the addresses of the functions it asks: name or number -> place."""
    base = k.GetModuleHandleW("ole32.dll")
    at = lambda t, x: t.from_address(base + x).value
    head, out = at(c.c_uint32, 0x3C) + 24, {}
    d = at(c.c_uint32, head + 120)              # the import list of a 64 bit program
    while at(c.c_uint32, d + 12):
        names, place, user = at(c.c_uint32, d), at(c.c_uint32, d + 16), c.string_at(base + at(c.c_uint32, d + 12)).lower() == b"user32.dll"
        while v := at(c.c_uint64, names):
            if user or not v >> 63:
                out[v & 0xFFFF if v >> 63 else c.string_at(base + v + 2).decode()] = base + place
            names, place = names + 8, place + 8
        d += 20
    return out


class Elsewhere:
    """While this lasts, ole32 is told on this thread that the pointer is where `where()` says, over the window `hwnd`."""
    LOCK, KEEP = threading.Lock(), deque(maxlen=4)      # another thread can still be inside one of the answers when it is over: they stay for a while

    def __init__(self, hwnd, where, keys, second):
        self.hwnd, self.where, self.keys, self.second, self.tid = hwnd, where, keys, second, threading.get_ident()

    def __enter__(self):
        mine = lambda: threading.get_ident() == self.tid

        def peek(m, hwnd, low, high, how):
            if mine() and low == 0x200:         # the pointer: one move at a time, when it is due
                at = self.where() if high > 0x200 else None
                if at:
                    m[0] = Msg(self.hwnd, 0x200, self.keys, 0, k.GetTickCount(), *at)
                return bool(at)
            return u.PeekMessageW(m, hwnd, low, high, how)

        def over(p):
            return top(self.hwnd, p) if mine() else u.WindowFromPoint(p)

        def wait():
            return u.MsgWaitForMultipleObjects(0, None, False, 4, 0x4FF) >= 0 if mine() else u.WaitMessage()
        # Windows lets one thing be carried at a time, and counts that in two places: an event with a name, and a helper listed in the registry that OLE can do
        # without. The second time here belongs to the first, so for that one neither is asked. When he is carrying something himself, the first already fails.
        def event(safety, name, flags, rights):
            made = k.CreateEventExW(safety, None if mine() else name, flags, rights)
            if mine():
                c.set_last_error(0)             # the caller looks at this next: 0 is "there was none yet"
            return made

        def key(root, name, options, rights, out):
            return 2 if mine() and name == r"SOFTWARE\Microsoft\Ole\Extensions" else reg.RegOpenKeyExW(root, name, options, rights, out)
        want = dict(PeekMessageW=c.WINFUNCTYPE(w.BOOL, c.POINTER(Msg), w.HWND, w.UINT, w.UINT, w.UINT)(peek), WindowFromPoint=c.WINFUNCTYPE(w.HWND, w.POINT)(over), WaitMessage=c.WINFUNCTYPE(w.BOOL)(wait))
        if self.second:
            want.update(CreateEventExW=c.WINFUNCTYPE(w.HANDLE, c.c_void_p, w.LPCWSTR, w.DWORD, w.DWORD, use_last_error=True)(event), RegOpenKeyExW=c.WINFUNCTYPE(c.c_long, c.c_void_p, w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p)(key))
        self.LOCK.acquire()
        self.kept = []
        try:
            there = slots()
            if 2550 in there:                   # a function without a name that is asked before WindowFromPoint; nothing means: ask that
                old = c.WINFUNCTYPE(c.c_int, c.c_int, *[c.c_void_p] * 4)(c.c_uint64.from_address(there[2550]).value)
                want[2550] = c.WINFUNCTYPE(c.c_int, c.c_int, *[c.c_void_p] * 4)(lambda *a: 0 if mine() else old(*a))
            if set(want) - set(there):
                raise Trouble("this Windows carries things in a way I do not know")
            self.kept = [(there[n], c.c_uint64.from_address(there[n]).value) for n in want]
            self.KEEP.append(want)
            for n, f in want.items():
                self.put(there[n], c.cast(f, c.c_void_p).value)
        except BaseException:
            self.__exit__()
            raise
        return self

    @staticmethod
    def put(place, value):
        was = w.DWORD()
        if not k.VirtualProtect(place, 8, 4, c.byref(was)):
            raise Trouble("Windows did not let me carry that")
        c.c_uint64.from_address(place).value = value
        k.VirtualProtect(place, 8, was.value, c.byref(was))

    def __exit__(self, *_):
        for place, value in self.kept:
            self.put(place, value)
        self.LOCK.release()


def top(hwnd, p):
    """The innermost window at this point inside `hwnd`, whatever lies in front of it."""
    while True:
        q = w.POINT(p.x, p.y)
        u.ScreenToClient(hwnd, c.byref(q))
        x = u.RealChildWindowFromPoint(hwnd, q)
        if not x or x == hwnd or kind(x) == "MozillaCompositorWindowClass":     # what Firefox paints on. The mouse goes through it
            return hwnd
        hwnd = x


class Bring(COMObject):
    """The one who carries: says to Windows whether to go on, let go or give up."""
    _com_interfaces_ = [Source]

    def __init__(self, trip):
        super().__init__()
        self.trip = trip

    def QueryContinueDrag(self, this, esc, keys):
        return self.trip.next()

    def GiveFeedback(self, this, effect):
        self.trip.takes = effect & 7
        return 0                                # no pointer of Windows' own is shown for it


class Under(COMObject):
    """What lies under his pointer meanwhile and catches what the app lets go of."""
    _com_interfaces_ = [Target]

    def __init__(self, trip):
        super().__init__()
        self.trip = trip

    def DragEnter(self, this, data, keys, at, effect):
        if not carried(self.trip.hwnd):         # something he is dragging himself: not ours to take, and never to be dropped on that window
            effect[0] = 0
            return 0
        held = c.cast(data, c.POINTER(IUnknown))
        held.AddRef()                           # comtypes lets go of it when nobody here needs it any more
        self.trip.data, self.trip.may = held, effect[0]
        return self.DragOver(this, keys, at, effect)

    def DragOver(self, this, keys, at, effect):
        self.trip.follow()
        effect[0] = 0 if self.trip.data is None else self.trip.came or next((x for x in (COPY, MOVE, LINK) if effect[0] & x), 0)
        return 0

    def DragLeave(self, this):
        return 0

    def Drop(self, this, data, keys, at, effect):
        effect[0] = self.trip.came              # the app hears what became of it where it was meant to go
        self.trip.caught = self.trip.data is not None
        return 0


class Trip:
    """One carrying, on a thread of its own, because OLE wants one with a message loop. With `files` they are what is carried, else what the app itself begins to carry."""
    SIZE = 260                                  # of the window under his pointer: he cannot leave it between two looks

    def __init__(self, hwnd, going=lambda: None, show=lambda x, y, down: None, files=None, held=()):
        self.hwnd, self.going, self.show, self.files, self.held = hwnd, going, show, files, held
        self.data, self.may, self.came, self.takes, self.trouble, self.under, self.mid, self.told, self.saw = None, 0, 0, 0, None, None, None, 0, 0
        self.began = self.caught = self.dropped = self.free = self.left = self.given = False
        self.held_down = None                   # what makes the app believe that the button is held
        self.path, self.keys, self.ready, self.go, self.over = [], 1, threading.Event(), threading.Event(), threading.Event()
        threading.Thread(target=self.run, daemon=True).start()

    # ---- from the outside
    def set(self):
        """Is everything in place? Before that nothing may be moved."""
        if not self.ready.wait(3) or self.trouble:
            self.end()
            raise self.trouble or Trouble("Windows is too busy to carry anything right now")

    def on(self):
        """Has the app begun to carry? Asked while its pointer is being moved."""
        return self.data is not None or carried(self.hwnd)

    def lost(self):
        """Did the app begin to carry and break it off by itself, before anybody was shown anything? Now and then that happens within 3 ms. Nothing was let go then, and it can be picked up again."""
        return bool(self.saw and time.perf_counter() - self.saw > .04 and not self.on())

    def carry(self, path, hold=(), rest=.09, aim=None, patience=.7):
        """On along these places, 12 ms each, and let go at the last. Gives what was done with it there: 1 copied, 2 moved, 4 linked, None when it was not taken.
        aim: asked again and again once it is there. It gives a place to go on to, or None: let go now. patience: so long a place has to say that it takes it."""
        self.path, self.keys, self.rest, self.due, self.there = [(round(x), round(y)) for x, y in path], 1 | sum(WAY.get(h, 0) for h in hold), rest, 0.0, None
        self.free, self.patience, self.began = not aim, patience, True
        self.go.set()
        end = time.perf_counter() + 12
        try:
            while not self.over.wait(.008 if aim and not self.free else 12) and time.perf_counter() < end:
                if aim and not self.free and self.there and len(self.path) == 1:
                    to = aim(self.path[0], self)
                    if to is None:
                        self.free = True
                    elif (to := (round(to[0]), round(to[1]))) != self.path[0]:
                        self.path.append(to)
        except BaseException:                   # he said stop, or the page went away: it is given up, not dropped
            self.left = True
            self.over.wait(2)
            raise
        if not self.over.is_set():
            self.end()
            raise Trouble("the window did not answer while I was carrying that")
        if self.trouble:
            raise self.trouble
        return self.came if self.dropped else None

    def end(self):
        """Nothing is to be carried after all: take the window under his pointer away."""
        self.path = []
        self.go.set()
        self.over.wait(2)

    # ---- on the thread
    def run(self):
        ear = None

        def heard(hook, event, hwnd, *rest):    # another window of its thread takes the mouse: that of OLE, or one that is gone already
            if hwnd and hwnd != self.hwnd and (kind(hwnd) == "CLIPBRDWNDCLASS" or not u.IsWindow(hwnd)):
                self.saw = self.saw or time.perf_counter()
        call = HEARD(heard)
        try:
            ole.OleInitialize(None)
            try:
                if self.files is None:
                    ear = u.SetWinEventHook(8, 8, None, call, 0, u.GetWindowThreadProcessId(self.hwnd, None), 0)
                    self.lay()
                    self.held_down = Held(self.hwnd, self.held)
                self.ready.set()
                self.pump(self.waits, 10)
                if self.path:
                    self.bring()
                elif self.under and carried(self.hwnd):     # stopped just as the app began: without this it would let go over whatever he points at
                    self.release()
            finally:
                if ear:
                    u.UnhookWinEvent(ear)
                if self.held_down:
                    self.held_down.stop()
                if self.under:
                    ole.RevokeDragDrop(self.under)
                    u.DestroyWindow(self.under)
                self.data = None
                ole.OleUninitialize()
        except Trouble as e:
            self.trouble = e
        except (OSError, comtypes.COMError) as e:
            code = (getattr(e, "winerror", None) or getattr(e, "hresult", 0) or 0) & 0xFFFFFFFF
            self.trouble = Trouble("something else is being dragged right now" if code == 0x80040103 else f"Windows could not carry that ({code:#x})")
        finally:
            self.ready.set()
            self.over.set()

    def waits(self):
        """Until it goes on. An app that has begun to carry answers nobody before it has seen a first movement, and somebody may be asking it something just then."""
        if self.under:
            self.follow()                       # his own pointer goes on, and the first movement counts where that is
        if self.under and self.data is None and carried(self.hwnd):
            self.told = self.told or time.perf_counter()
            if time.perf_counter() - self.told > .06:           # normally the next movement of the hand is that one
                self.told += 9
                u.PostMessageW(self.hwnd, 0x200, 1, 0)
        return self.go.is_set()

    def pump(self, until, wait):
        m, end = Msg(), time.perf_counter() + wait
        while not until():
            if time.perf_counter() > end:
                return False
            u.MsgWaitForMultipleObjects(0, None, False, 3, 0x4FF)
            while u.PeekMessageW(c.byref(m), None, 0, 0, 1):
                u.DispatchMessageW(c.byref(m))
        return True

    def lay(self):
        """The window under his pointer: all but invisible, never active, in front of everything."""
        inst = k.GetModuleHandleW(None)
        LOOK.inst = inst
        u.RegisterClassW(c.byref(LOOK))         # the second time it only says that it is there
        self.under = u.CreateWindowExW(0x08080088, LOOK.name, "", 0x80000000, 0, 0, 1, 1, None, None, inst, None)
        u.SetLayeredWindowAttributes(self.under, 0, 1, 2)
        self.catch = Under(self)
        ole.RegisterDragDrop(self.under, self.catch.QueryInterface(Target))
        self.follow()

    def follow(self):
        p, half = w.POINT(), self.SIZE // 2
        u.GetCursorPos(c.byref(p))
        if self.mid is None or max(abs(p.x - self.mid[0]), abs(p.y - self.mid[1])) > half // 3:
            self.mid = (p.x, p.y)
            u.SetWindowPos(self.under, -1, p.x - half, p.y - half, self.SIZE, self.SIZE, 0x50)

    def safe(self):
        p = w.POINT()
        u.GetCursorPos(c.byref(p))
        return u.WindowFromPoint(p) == self.under

    def bring(self):
        if self.files:
            data, may = wrapped(self.files), COPY
        else:
            for _ in range(10):
                self.follow()
                u.PostMessageW(self.hwnd, 0x200, 1, 0)      # OLE begins with the first movement it sees
                if self.pump(lambda: self.data is not None, .15):
                    break
            else:
                self.release()
                raise Trouble("the page began to carry that, but did not say what")
            data, may = self.data, self.may
        effect, who, where, was = w.DWORD(), Bring(self), self.where, None
        try:
            if self.files and (path := self.path):
                target = top(self.hwnd, w.POINT(*path[-1]))
                if u.GetWindowLongW(w.HWND(target), -20) & 16:     # WS_EX_ACCEPTFILES: the old way uses the program's own scale
                    points = {}
                    for at in path:
                        p = w.POINT(*at)
                        if not u.PhysicalToLogicalPointForPerMonitorDPI(w.HWND(target), c.byref(p)):
                            raise Trouble("I could not find that place in the window")
                        points[at] = p.x, p.y
                    if points[path[-1]] != path[-1]:
                        where = lambda: points.get(self.where())   # what he sees stays in screen pixels
                        u.GetWindowDpiAwarenessContext.restype = u.SetThreadDpiAwarenessContext.restype = c.c_void_p
                        was = u.SetThreadDpiAwarenessContext(c.c_void_p(u.GetWindowDpiAwarenessContext(w.HWND(target))))
                        if not was or top(self.hwnd, w.POINT(*points[path[-1]])) != target:
                            raise Trouble("I could not find that place in the window")
            for again in (True, True, False):
                try:
                    with Elsewhere(self.hwnd, where, self.keys, not self.files):
                        got = ole.DoDragDrop(data, who.QueryInterface(Source), may, c.byref(effect))
                    break
                except OSError as e:            # now and then Windows gives up with "failed" before anything was let go
                    if not again or self.given or e.winerror & 0xFFFFFFFF != 0x80004005:
                        raise
                    self.takes, self.there = 0, None
            self.dropped = got & 0xFFFFFFFF == DROP
            self.came = effect.value & 7 if self.dropped else 0
        finally:
            if was:
                u.SetThreadDpiAwarenessContext(c.c_void_p(was))
            if not self.files:
                self.release()

    def release(self):
        """The app's own carrying ends: over our window if it was taken, else given up as with the escape key. On a full PC it can miss that, and would let go later over whatever he points at: so it is told again.
        But not while it answers nobody: then the first one still waits there, and the others would come to the page behind it, where escape closes what is open."""
        gone = lambda: not carried(self.hwnd)
        for again in range(4):
            self.follow()
            if not again or u.SendMessageTimeoutW(self.hwnd, 0, 0, 0, 2, 300, None) and not self.pump(gone, .3):         # asked overtakes posted, so a moment more
                taken = self.came and self.pump(self.safe, .3)
                u.PostMessageW(self.hwnd, *((0x202, 0, 0) if taken else (0x100, 27, 1)))
            if self.pump(gone, 1.5):
                break

    def where(self):
        """The next place of the pointer, when it is time for it."""
        now = time.perf_counter()
        if now < self.due or not self.path:
            return None
        self.due = now + .012
        if self.under:
            self.follow()
        at = self.path.pop(0) if len(self.path) > 1 else self.path[0]
        self.show(*at, True)
        return at

    def next(self):
        """Go on, let go or give up."""
        now = time.perf_counter()
        try:
            self.going()
            if self.caught:
                raise Trouble("you clicked while I was carrying that, so I left it")
        except Trouble as e:
            self.trouble = e
            return CANCEL
        if not self.path or self.left:
            return CANCEL
        if len(self.path) > 1:
            self.there = None
            return 0
        self.there = self.there or now
        if now - self.there < self.rest or not self.free:
            return 0
        self.given = bool(self.takes)
        return DROP if self.given else 0 if now - self.there < self.patience else CANCEL       # only a place that says it takes it gets it


LOOK = Class(proc=PROC(lambda h, m, a, b: 3 if m == 0x21 else 1 if m == 0x20 else u.DefWindowProcW(h, m, a, b)), name="TerpPilotCarry")       # a click does not make it active, and his pointer looks as it did


def wrapped(paths):
    """Files the way Explorer hands them over."""
    lists = (c.c_void_p * len(paths))()
    try:
        for n, p in enumerate(paths):
            lists[n] = shell.ILCreateFromPathW(os.path.normpath(p))
            if not lists[n]:
                raise Trouble(f"{os.path.basename(p)} is not there any more")
        items, data = c.POINTER(IUnknown)(), c.POINTER(IUnknown)()
        bind = GUID("{B8C0BD9F-ED24-455c-83E6-D5390C4FE8C4}")
        c.oledll.shell32.SHCreateShellItemArrayFromIDLists(len(paths), lists, c.byref(items))
        call = c.WINFUNCTYPE(HRESULT, c.c_void_p, c.c_void_p, c.POINTER(GUID), c.POINTER(GUID), c.c_void_p)
        raw = c.cast(items, c.c_void_p).value
        call(c.cast(c.c_void_p.from_address(raw).value + 24, c.POINTER(c.c_void_p))[0])(raw, None, c.byref(bind), c.byref(GUID("{0000010e-0000-0000-C000-000000000046}")), c.byref(data))
        return data
    finally:
        for x in lists:
            shell.ILFree(c.c_void_p(x))


shell.ILCreateFromPathW.restype, shell.ILCreateFromPathW.argtypes, shell.ILFree.argtypes = c.c_void_p, [w.LPCWSTR], [c.c_void_p]


def folders(quick=False):
    """The folder windows that are open, every tab: the window, the folder it shows, and the things picked out in it, by path.
    quick: without what is picked out, which takes a second for 1,500 things, and without a look at the folder, which can lie on a server that does not answer."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    out = []
    for x in win32com.client.Dispatch("Shell.Application").Windows():
        try:
            path = x.Document.Folder.Self.Path
            if quick:
                out.append((x.HWND, path, []))
            elif os.path.isdir(path):
                out.append((x.HWND, path, [i.Path for i in x.Document.SelectedItems()]))
        except Exception:                       # a tab that shows no folder, or one that is just closing
            pass
    return out


def seen():
    """As folders(), but of each window only the tab that is showing: what lies in a tab behind it he does not see."""
    def tabs(h):
        n, one = 0, None
        while one := pages.u.FindWindowExW(w.HWND(h), w.HWND(one) if one else None, "ShellTabWindowClass", None):
            n += 1
        return n
    rows = folders()
    at = {h: os.path.normcase(shows(h, "")[0]) for h in {x[0] for x in rows} if tabs(h) > 1}
    return [x for x in rows if x[0] not in at or at[x[0]] == os.path.normcase(x[1])]


def tab(h):
    """The tab of a folder window that he sees, as Explorer hands it out, or nothing if that is not certain. All its tabs share the window's number, and Explorer only says which one is showing to a thread of the old kind."""
    import pythoncom
    import win32com.client
    from win32com.shell import shell as com
    top, hits = pythoncom.MakeIID("{4C96BE40-915C-11CF-99D3-00AA004AE837}"), []
    front = pages.u.FindWindowExW(w.HWND(h), None, "ShellTabWindowClass", None)      # the tab that is showing comes first. Before Windows 11 there are none
    for one in win32com.client.Dispatch("Shell.Application").Windows():       # each tab counts as a window of its own here
        try:
            if int(one.HWND) == h and (not front or one._oleobj_.QueryInterface(pythoncom.IID_IServiceProvider).QueryService(top, com.IID_IShellBrowser).GetWindow() == front):
                hits.append(one)
        except (pythoncom.com_error, AttributeError):       # one that is just closing
            continue
    return hits[0] if len(hits) == 1 else None


def shows(h, name):
    """What he sees in that folder window: (the folder, []), or for search results, Home, This PC and the like ("", [the one thing on the disk that the entry of this name stands for])."""
    import pythoncom
    out = []

    def look():
        if not (x := tab(h)):
            return "", []
        path = str(x.Document.Folder.Self.Path)
        return (path, []) if os.path.isdir(path) else ("", real(x.Document.Folder.Items(), name) if name else [])

    def go():
        pythoncom.CoInitialize()
        try:
            out.append(look())
        except Exception:                       # a tab without a list, or one that is just closing
            pass
        finally:
            pythoncom.CoUninitialize()
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(4)
    return out[0] if out else ("", [])


def real(items, name):
    """Where the entry of this name in one of Explorer's lists lies on the disk. Nothing if there are two, if it is not there, or if it lies in the Recycle Bin."""
    if items.Count > 2000:                      # each has to be asked, and he waits
        return []
    want = name.casefold()
    hits = {os.path.normcase(p): p for i in items if want in (str(i.Name).casefold(), os.path.basename(p := str(i.Path)).casefold())}
    return [p for p in hits.values() if len(hits) == 1 and os.path.exists(p) and "$recycle.bin" not in p.casefold()]


def desk():
    """The two folders whose things lie on his desktop: his own, which OneDrive may have moved, and the one for everybody on this PC."""
    import pywintypes
    from win32com.shell import shell as com
    out = []
    for place in ("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "{C4AA340D-F20F-4863-AFEF-F87EF2E6BA25}"):
        try:
            out.append(com.SHGetKnownFolderPath(pywintypes.IID(place), 0, None))
        except pywintypes.com_error:
            continue
    return [p for p in out if os.path.isdir(p)]
