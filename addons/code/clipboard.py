"""Windows' clipboard, borrowed for a moment: the code goes on it, the editor takes it, and what he had copied comes back.

Pictures, files and formatted text are kept as well, and so is the mark with which a password manager says that nobody should look.
Only a drawing in Windows' old metafile form is lost when it lies beside something else that can be kept, such as its picture. What is on it is only carried from here to there: nothing here reads it, logs it or gives it to anybody.
"""
import ctypes as c
import threading
import time
from ctypes import wintypes as w

u, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32")
P = c.c_void_p
PROC = c.WINFUNCTYPE(c.c_ssize_t, P, w.UINT, w.WPARAM, w.LPARAM)
for f, takes, gives in ((u.OpenClipboard, [P], w.BOOL), (u.CloseClipboard, [], w.BOOL), (u.EmptyClipboard, [], w.BOOL), (u.EnumClipboardFormats, [w.UINT], w.UINT), (u.GetClipboardData, [w.UINT], P), (u.SetClipboardData, [w.UINT, P], P),
                        (u.RegisterClipboardFormatW, [w.LPCWSTR], w.UINT), (u.DestroyWindow, [P], w.BOOL), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t),
                        (k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalFree, [P], P), (u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, P, P, P, P], P),
                        (u.GetClipboardOwner, [], P), (u.GetOpenClipboardWindow, [], P), (u.GetWindowThreadProcessId, [P, P], w.DWORD), (u.SetWindowLongPtrW, [P, c.c_int, P], P), (u.CallWindowProcW, [P, P, w.UINT, w.WPARAM, w.LPARAM], c.c_ssize_t),
                        (u.PeekMessageW, [P, P, w.UINT, w.UINT, w.UINT], w.BOOL), (u.DispatchMessageW, [P], c.c_ssize_t)):
    f.argtypes, f.restype = takes, gives
TEXT, DIB, MOST = 13, 8, 64 << 20
HANDLES = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E}         # pictures and palettes that are no memory. Windows makes a bitmap (2) again from its other form
SHY = u.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")        # so that no clipboard history keeps the code that only passes through
OLE = {u.RegisterClipboardFormatW(x) for x in ("DataObject", "Ole Private Data")}        # say which running program to ask. After this it is not asked any more


FILE = u.RegisterClipboardFormatW("FileContents")
# How a password manager says "do not keep this". Some say it with the name alone and no data, and without it the password would land in the history when it is put back
MARKS = {SHY, *(u.RegisterClipboardFormatW(x) for x in ("CanIncludeInClipboardHistory", "CanUploadToCloudClipboard", "Clipboard Viewer Ignore"))}


hidden = lambda: u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, -3, None, None, None)


class Held:
    """The clipboard, open. Windows wants a window as its owner; this one is never seen."""

    def __init__(self, me=None):
        self.me, self.keep = me, bool(me)       # a window that is needed for longer

    def __enter__(self):
        self.me = self.me or hidden()
        for _ in range(50):
            if u.OpenClipboard(self.me):
                return self
            time.sleep(.01)
        self.keep or u.DestroyWindow(self.me)
        raise RuntimeError("another program is holding the clipboard, so I put nothing in")

    def __exit__(self, *_):
        u.CloseClipboard()
        self.keep or u.DestroyWindow(self.me)


def pump(wait=.004):
    """Answers what Windows asks this thread's window."""
    while u.PeekMessageW(c.byref(m := w.MSG()), None, 0, 0, 1):
        u.DispatchMessageW(c.byref(m))
    time.sleep(wait)


def owner(window):
    """The number of the program a window belongs to, or 0."""
    at = w.DWORD()
    window and u.GetWindowThreadProcessId(window, c.byref(at))
    return at.value


def everything():
    """All that is on it, as [(format, bytes)]. Raises when it could not be given back."""
    out, kind, size, lost, files = [], 0, 0, False, False
    while kind := u.EnumClipboardFormats(kind):
        if kind in HANDLES or 0x300 <= kind <= 0x3FF:
            lost = True
            continue
        h = kind not in OLE and u.GetClipboardData(kind)
        p = h and k.GlobalLock(h)
        if not p:
            if kind in MARKS:
                out.append((kind, bytes(4)))
            lost, files = True, files or kind == FILE
            continue
        try:
            n = k.GlobalSize(h)
            size += n
            if size > MOST:
                raise RuntimeError("what you copied is too big to keep while I put the code in, so I put nothing in")
            out.append((kind, c.string_at(p, n)))
        finally:
            k.GlobalUnlock(h)
    if lost and all(kind in MARKS for kind, _ in out) or files and not any(kind == 15 for kind, _ in out):        # an attachment out of a mail has only its name here. A file from a folder is there by its path (15)
        raise RuntimeError("what you copied is something I could not give back, so I put nothing in")
    return out


def fill(them):
    u.EmptyClipboard()
    return give(them)


def give(them):
    for kind, raw in them:
        h = k.GlobalAlloc(2, max(len(raw), 1))
        p = h and k.GlobalLock(h)
        if not p:
            return False
        c.memmove(p, raw, len(raw))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(kind, h):
            k.GlobalFree(h)
            return False
    return True


class Lent:
    """with Lent(text, window id) as lent: lent.press(keys). The text is on the clipboard, and afterwards what was there is back, unless somebody has copied something else by then.

    An editor that is busy takes it seconds later, and must not find his old copy then. So the text is only promised: Windows asks for it when somebody wants to have it,
    and that is how we know it was taken. Until then it stays, for TAKES seconds at most, and a thread gives his things back also when nobody waits for that any more."""
    owing = None                                # one that is still waiting for its editor
    TAKES, BLIND, SECRET = 20, 8, 90            # BLIND: somebody else had asked first, and nobody is told of a second time. SECRET: how long a password stays

    def __init__(self, text, window=None):
        self.lost = False                       # what he had copied could not be put back
        self.raw, self.window = text.replace("\n", "\r\n").encode("utf-16-le") + b"\0\0", window
        self.pressed = self.seen = self.blind = self.late = False       # seen: it stands in the window. late: nobody has taken it yet
        self.taken = self.wrong = None          # taken: when
        self.ready, self.done, self.over, self.given = (threading.Event() for _ in range(4))

    def __enter__(self):
        if Lent.owing and not Lent.owing.given.is_set():
            raise RuntimeError("the editor has not taken the last piece of code yet, so I put nothing in. Give it a moment")
        self.thread = threading.Thread(target=self.lend, daemon=True)
        self.thread.start()
        self.ready.wait()
        if self.wrong:
            raise self.wrong
        return self

    def press(self, how):
        """how: presses the keys. A plain error out of it means that nothing was pressed."""
        self.pressed = True
        try:
            how()
        except RuntimeError:
            self.pressed = False
            raise

    def __exit__(self, *_):
        self.late = self.waits()
        if self.late:
            Lent.owing = self
        self.done.set()
        if not self.late:
            self.given.wait(5)

    def waits(self):
        return self.pressed and not self.seen and not self.taken

    # ---- in its own thread: the window that owns the promise has to answer there
    def lend(self):
        me = hidden()
        try:
            self.answer = PROC(self.asked)      # kept here: Windows calls it as long as the window lives
            self.usual = u.SetWindowLongPtrW(me, -4, c.cast(self.answer, P))
            if not self.usual:
                raise RuntimeError("Windows gave me no way to the clipboard, so I put nothing in")
            with Held(me):
                self.had = everything()
                ok = fill([(SHY, bytes(4))])
                u.SetClipboardData(TEXT, None)
                if not ok or not u.IsClipboardFormatAvailable(TEXT):
                    fill(self.had)
                    raise RuntimeError("Windows did not take the code onto the clipboard, so I put nothing in")
        except Exception as e:                  # it belongs to the one who called
            self.wrong = e if isinstance(e, RuntimeError) else RuntimeError("the clipboard did not work, so I put nothing in")
            me and u.DestroyWindow(me)
            self.given.set()
            self.ready.set()
            return
        self.ready.set()
        while not self.done.is_set():
            pump()
        end = time.monotonic() + (self.BLIND if self.blind else self.TAKES)
        while self.waits() and not self.over.is_set() and time.monotonic() < end and u.GetClipboardOwner() == me:
            pump()
        if self.taken:                          # it may ask for more than one kind of thing
            while time.monotonic() < self.taken + .2 and not self.over.is_set():
                pump()
        mine = self.back(me)
        self.given.set()
        if mine and any(kind in MARKS for kind, _ in self.had):         # his password manager may have looked just while the code lay there, and then it never takes the password off again
            end = time.monotonic() + self.SECRET
            while time.monotonic() < end and not self.over.is_set() and u.GetClipboardOwner() == me:
                pump(.05)
            try:
                if not self.over.is_set() and u.GetClipboardOwner() == me:
                    with Held(me):
                        if u.GetClipboardOwner() == me:
                            u.EmptyClipboard()
            except RuntimeError:
                pass
        u.DestroyWindow(me)

    def asked(self, me, message, kind, more):
        """What Windows says to the window. 0x305: somebody wants the text now, and has the clipboard open for it."""
        if message == 0x305:
            give([(TEXT, self.raw)])
            by, his = owner(u.GetOpenClipboardWindow()), owner(self.window)
            if not self.pressed or by and his and by != his:            # a program that notes down all that is copied. Browsers and VS Code do not say who they are
                self.blind = True
            else:
                self.taken = time.monotonic()
            return 0
        if message == 0x306:                    # the window goes and could not give his things back
            return 0
        return u.CallWindowProcW(self.usual, me, message, kind, more)

    def back(self, me):
        """His things on it again. False when something else lies there by now, which stays."""
        for _ in range(4):                      # a clipboard history may be reading it just now
            try:
                with Held(me):
                    if u.GetClipboardOwner() != me:
                        return False
                    self.lost = not fill(self.had)
                    return True
            except RuntimeError:
                pump()
        self.lost = True
        return False


def close():
    """TerpPilot ends: what is still borrowed goes back now."""
    if last := Lent.owing:
        last.over.set()
        last.given.wait(3)
