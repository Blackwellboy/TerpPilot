"""The clipboard is his. What needs it for a moment borrows it here, and gives it back as it was: every kind of thing that lay on it.

    with borrow.Clip() as clip:
        clip.put("a text")

It goes back when that block ends, however it ends: done, an error, "stop", a page that crashed. When another program holds the clipboard just then,
it goes back as soon as that one lets go, and when TerpPilot ends in the middle, home() does it. If he copies something himself meanwhile, that stays.
What is put there is marked: not for Windows' clipboard history, not for his other devices. What was on it is only held in memory, until it is back.
"""
import atexit
import contextlib
import ctypes as c
import threading
import time
from ctypes import wintypes as w

from pc import Trouble

u, k, g, P = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32"), c.WinDLL("gdi32"), c.c_void_p
for f, args, back in ((u.OpenClipboard, [P], w.BOOL), (u.GetClipboardData, [w.UINT], P), (u.SetClipboardData, [w.UINT, P], P), (u.GetClipboardFormatNameW, [w.UINT, w.LPWSTR, c.c_int], c.c_int), (u.GetClipboardOwner, [], P),
                      (u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, P, P, P, P], P), (u.DestroyWindow, [P], w.BOOL), (u.SendMessageTimeoutW, [P, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, P], w.LPARAM), (u.GetWindowThreadProcessId, [P, P], w.DWORD), (k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t),
                      (k.GlobalFree, [P], P), (g.GetEnhMetaFileBits, [P, w.UINT, P], w.UINT), (g.SetEnhMetaFileBits, [w.UINT, P], P), (g.DeleteEnhMetaFile, [P], w.BOOL)):
    f.argtypes, f.restype = args, back

TEXT, DRAWING, FILES, PAGE = 13, 14, 15, u.RegisterClipboardFormatW("Chromium internal source URL")
turn = u.GetClipboardSequenceNumber             # another number after every copy, and asking costs nothing
QUIET = {"ExcludeClipboardContentFromMonitorProcessing": b"\1", "CanIncludeInClipboardHistory": bytes(4), "CanUploadToCloudClipboard": bytes(4)}
SHY = {*QUIET, "Clipboard Viewer Ignore"}
QUIET = [(u.RegisterClipboardFormatW(name), data) for name, data in QUIET.items()]
ANSWER = '{"type":"excalidraw'                  # what a board says when it is asked what is on it
SMALL = 4_000_000                               # up to here his things also go back between two steps, so his own Ctrl+V works while we draw
ONE, live, free = threading.Lock(), [], threading.Event()      # one at a time. live: who has it now. free: nobody has
free.set()


def echo(text):
    """Was that said to us by a board, and not copied by him?"""
    return bool(live or Clip.owing) and text.startswith(ANSWER)


def home():
    """TerpPilot ends: what is still borrowed goes back now."""
    for x in [*live, Clip.owing]:
        if x and not x.back:
            x.over = True                       # and nothing of ours goes on it any more
            x.give(2)


atexit.register(home)


class Clip:
    """window: the page that will be asked to copy something, if any."""
    owing = None                                # the last one, while it could not be given back yet or an answer to it is still to come

    def __init__(self, window=None):
        self.window, self.kept, self.seen, self.owed = window, [], None, 0       # seen: the turn that was ours. owed: how often an app was asked to copy and has not done it yet
        self.asked = self.back = self.over = self.used = self.wrote = False
        self.by, self.done = 0, threading.Event()

    # ---- the clipboard itself
    @contextlib.contextmanager
    def open(self, wait=.5):
        if self.by == threading.get_ident():
            yield
            return
        me, end = u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, -3, None, None, None), time.perf_counter() + wait      # two that come without a window both get in, at the same time
        try:
            while not u.OpenClipboard(me):
                if time.perf_counter() > end:
                    raise Trouble("another program is holding the clipboard")
                time.sleep(.005)
            self.by = threading.get_ident()
            try:
                yield
            finally:
                self.by, wrote, self.wrote = 0, self.wrote, False
                u.CloseClipboard()
                if wrote:
                    now = turn()                # only now: closing it counts as well
                    if u.GetClipboardOwner() == me:         # else he copied something in this very moment, and that is his
                        self.seen = now
        finally:
            u.DestroyWindow(me)                 # nobody would answer in its name

    @staticmethod
    def raw(number):
        """The bytes, or None when its program does not hand them out."""
        h = u.GetClipboardData(number)
        if not h:
            return None
        if number == DRAWING:
            data = c.create_string_buffer(g.GetEnhMetaFileBits(h, 0, None))
            g.GetEnhMetaFileBits(h, len(data), data)
            return data.raw
        at = k.GlobalLock(h)
        try:
            return c.string_at(at, k.GlobalSize(h)) if at else b""
        finally:
            at and k.GlobalUnlock(h)

    def read(self):
        """All that is on it. Nothing has been changed yet when something cannot be kept."""
        with self.open():
            whose = u.GetClipboardOwner()       # one that hangs would hold us up for half a minute with every kind of thing
            if whose and not u.SendMessageTimeoutW(whose, 0, 0, 0, 2, 1000, c.byref(c.c_size_t())) and c.get_last_error() != 5:         # 5: it runs as administrator, and may not be asked that
                raise Trouble("the program you copied from does not answer, so I could not put back what you copied")
            kept, number, name, files, note = [], 0, c.create_unicode_buffer(200), u.IsClipboardFormatAvailable(FILES), "DataObject"
            while number := u.EnumClipboardFormats(number):
                called = name.value if number >= 0xC000 and u.GetClipboardFormatNameW(number, name, 200) else ""
                if number in (2, 3, 9) or 0x80 <= number <= 0x8E or 0x200 <= number <= 0x3FF or called == "DataObject":
                    continue                    # Windows makes these again out of the others
                if called.startswith(("FileContents", "FileGroupDescriptor")):          # only its program can hand these out. Copied files are there by their names as well
                    if not files:
                        raise Trouble("I could not put back what you copied, a file out of a mail or an archive. Paste it first, or copy something else")
                    note = "Ole Private Data"   # speaks of what is left out here
                    continue
                data = self.raw(number)
                if data is not None or called in SHY:
                    kept.append((called, number, data or b""))
            return [(number, data) for called, number, data in kept if called != note]

    def fill(self, things):
        """Only these things on it from now on."""
        with self.open():
            u.EmptyClipboard()
            self.wrote = self.used = True
            lost = False
            for number, data in things:
                if number == DRAWING:
                    h = g.SetEnhMetaFileBits(len(data), data)
                else:
                    h = k.GlobalAlloc(2, len(data) or 1)
                    if at := h and k.GlobalLock(h):
                        c.memmove(at, data, len(data))
                        k.GlobalUnlock(h)
                if not (h and u.SetClipboardData(number, h)):
                    lost = True
                    h and (g.DeleteEnhMetaFile if number == DRAWING else k.GlobalFree)(h)
            if lost:
                raise Trouble("Windows did not take it onto the clipboard")

    def text(self):
        with self.open():
            return (self.raw(TEXT) or b"").decode("utf-16-le", "replace").split("\0")[0]

    # ---- whose is it
    def ours(self):
        """What lies there now: did we put it there, or did a board, because we asked?"""
        return turn() == self.seen or self.asked and self.text().startswith(ANSWER)

    def renew(self):
        """He copied something since: from now on that is what he gets back."""
        if self.seen is not None and turn() != self.seen:
            with self.open():
                if self.ours():
                    self.fill(self.between())
                else:
                    self.kept = self.read()
                    self.seen = turn()

    def between(self):
        """His things while it is not over yet: marked, so that Windows does not note them down again after every step.
        Nothing at all while an answer is missing: a page that far behind may not have read yet what it is to paste."""
        his = self.kept if not self.owed and sum(len(data) for _, data in self.kept) < SMALL else []
        return his + [x for x in QUIET if x[0] not in {number for number, _ in his}]

    def put(self, text):
        with self.open():                       # looked at and written in one go, so nothing of his gets lost in between
            if self.over:
                raise Trouble("TerpPilot is closing")
            self.renew()
            self.fill([(TEXT, (text + "\0").encode("utf-16-le", "surrogatepass"))] + QUIET)

    def give(self, wait=.5):
        """His things back on it, unless he copied something since. False when another program has it open."""
        try:
            with self.open(wait):
                if self.ours() and (self.used or turn() != self.seen):
                    self.fill(self.kept)
        except Trouble:
            return False
        self.back = True
        return True

    # ---- asking an app to copy
    def copied(self, press, wait=.5):
        """What the app copies when asked to, or None if it copied nothing."""
        if self.owed:                           # an old answer must not pass for the new one
            self.late(.1)
        self.renew()
        was, end = turn(), time.perf_counter() + wait
        self.owed, self.asked = self.owed + 1, True
        press()
        while turn() == was:
            if time.perf_counter() > end:
                return None
            time.sleep(.002)
        with self.open():
            text = self.text()
            if text.startswith(ANSWER) or self.said():
                self.owed -= 1
                self.fill(self.between())
        return text

    def said(self):
        """Words alone: one of the texts on the board was open for writing, and that is what was copied. By the window that was asked, not by him somewhere else."""
        whose = lambda hwnd: (u.GetWindowThreadProcessId(hwnd, c.byref(at := w.DWORD())), at.value)[1]
        page, site = (self.raw(PAGE) or b"").decode("utf-8", "replace"), "/".join((getattr(self.window, "url", "") or "").split("/")[:3])
        return self.window is not None and whose(u.GetClipboardOwner()) == whose(self.window.at["window_id"]) and (not page or page.startswith(site))

    def late(self, wait):
        """What was asked for and comes after all: off the clipboard again, and his own things back on it."""
        end = time.perf_counter() + wait
        while self.owed and time.perf_counter() < end:
            stop = self.done.wait(.01)
            if turn() != self.seen:
                try:
                    with self.open():
                        if self.text().startswith(ANSWER):
                            self.owed -= 1
                            self.fill(self.kept if self.back else self.between())
                        else:                   # he copied something himself: that stays, also when the answer comes later still
                            try:
                                self.renew()
                            except Trouble:     # it cannot be kept
                                self.owed = 0
                except Trouble:                 # somebody has it open: in a moment
                    pass
            if stop:
                return

    # ---- the loan
    def __enter__(self):
        if not ONE.acquire(timeout=20):
            raise Trouble("I am still using the clipboard for something else")
        last, Clip.owing = Clip.owing, None
        try:
            if last:
                last.done.set()
                last.watcher.join(3)
                self.owed, self.asked, self.seen = last.owed, last.asked, last.seen
            with self.open():
                if last and self.ours():
                    self.kept, self.used = last.kept, not last.back or turn() != self.seen
                else:
                    self.kept = self.read()
                self.seen = turn()              # while it is still open: what he copies right after that is his
        except BaseException:
            last and last.watch()
            ONE.release()
            raise
        live.append(self)
        free.clear()
        return self

    def __exit__(self, *_):
        self.give()
        live.remove(self)
        if self.owed or not self.back:
            self.watch()
        if not live:
            free.set()
        ONE.release()

    def watch(self):
        """Another program had the clipboard open, or the PC is so busy that an answer comes long after we are done here."""
        self.done.clear()
        Clip.owing, self.watcher = self, threading.Thread(target=self.after, daemon=True)
        self.watcher.start()

    def after(self):
        end = time.perf_counter() + 60
        while not self.back and not self.done.is_set() and time.perf_counter() < end:
            self.give(.1) or self.done.wait(.05)
        self.late(10)
        if Clip.owing is self and not self.done.is_set():
            Clip.owing = None
