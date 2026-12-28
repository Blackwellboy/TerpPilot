"""One button or key that stays down in one window, until the time is up or he says stop.

It is let go whatever happens: at "stop", when the call ends, when something fails, when another tab is showing, when the window is put away. If this
program is closed the hard way, nobody is left here to do that. So a small helper is started before the press, and told what letting go takes. It does
nothing but wait for its line to this program to break, and then does it.
"""
import subprocess
import sys
import threading
import time

from native import u, w

LONGEST = 10 * 60               # seconds, for "until I say stop"
FIRST, NEXT = .5, .033          # a keyboard repeats a key that is held after half a second, and then thirty times a second
HELPER = """import ctypes, sys
post = ctypes.WinDLL("user32").PostMessageW
post.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
if not sys.stdin.buffer.read():
    for a in sys.argv[1:]:
        post(*map(int, a.split(",")))"""
u.IsIconic.argtypes = u.IsHungAppWindow.argtypes = [w.HWND]
now = None                      # what is held at the moment, by whichever part. Only ever one


class Held:
    """window: the whole window, hwnd: the part of it that gets the messages. send: how the press is put to it; unless: is that set by the time it is about to go, it does not. again: what is sent over and over meanwhile.
    same: is it still the page it was, asked twice a second. gone: a quicker question for the same, asked each time before it is sent again. over: told why, when it ends by itself before anybody said so."""

    def __init__(self, window, hwnd, what, send, down, up, again=(), seconds=None, same=lambda: True, over=lambda why: None, gone=lambda: False):
        global now
        let_go()
        self.window, self.hwnd, self.what, self.send, self.down, self.up, self.again = window, hwnd, what, send, down, up, again
        self.open, self.seconds, self.same, self.over, self.gone = seconds is None, min(seconds or LONGEST, LONGEST), same, over, gone
        self.why, self.end, self.pressed, self.wrong, self.cut = "", threading.Event(), threading.Event(), None, False      # cut: somebody let go before the time was up
        self.helper = subprocess.Popen([sys.executable, "-I", "-S", "-c", HELPER] + [",".join(map(str, (hwnd, *m))) for m in up], stdin=subprocess.PIPE,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        self.thread = threading.Thread(target=self.run, daemon=True)
        now = self
        self.thread.start()
        self.pressed.wait(2)

    def run(self):
        try:
            self.send(self.down)
            self.pressed.set()
            self.keep()
        except Exception as e:                  # whoever waits for it says so
            self.wrong = e
        finally:
            try:
                self.send(self.up)              # the same way as the press: Firefox has to find the button up when it hears of it
            except Exception:
                for m in self.up:
                    u.PostMessageW(self.hwnd, *m)
            self.pressed.set()
            self.end.set()
            try:
                self.helper.stdin.write(b"1")
                self.helper.stdin.close()
            except OSError:                     # somebody ended the helper; it is not needed any more
                pass
            self.helper.wait()
        if self.why:
            self.over(self.why)

    def keep(self):
        begun = last = looked = time.monotonic()
        due = begun + FIRST
        while not self.end.wait(min(.015, max(.001, begun + self.seconds - time.monotonic()))):
            t = time.monotonic()
            if t - begun >= self.seconds:
                self.why = "ten minutes are over" if self.open else ""
                return
            if t - last > 5:                    # the PC was asleep
                self.why = "the PC was asleep"
                return
            if t - looked > .5:
                looked = t
                if not u.IsWindow(self.window) or u.IsIconic(self.window) or not self.same():
                    self.why = "that is no longer showing"
                    return
            if self.again and t >= due and not u.IsHungAppWindow(self.window):      # else hundreds of them would pile up there
                due = t + NEXT
                if why := self.gone():
                    self.why = why if isinstance(why, str) else "that is no longer showing"
                    return
                if self.end.is_set():           # to look for the cursor can take a moment, and he may have said stop
                    return
                self.send(self.again, unless=self.end)
            last = t


def on():
    return bool(now and not now.end.is_set())


def let_go(window=None):
    """Lets go at once, and gives what it was. With a window: only if it is held there."""
    it = now
    if not on() or window not in (None, it.window):
        return ""
    it.cut = True
    it.end.set()
    if it.thread is not threading.current_thread():
        it.thread.join(1)
    return it.what
