"""What he sees around his work: the Electron windows (capsule, panel, drawing)."""
import contextlib
import ctypes
import os
import subprocess
from ctypes import wintypes as w
from pathlib import Path

HERE = Path(__file__).resolve().parent
ELECTRON = Path(os.environ.get("TERPPILOT_ELECTRON") or HERE / "shell/node_modules/electron/dist/electron.exe")


RULED = 1260, 4551          # AppLocker and older rules; App Control, which is also what Smart App Control says


def refusal(e):
    """What to tell him if a rule on this PC did not let one of our files run, or nothing. A library that is refused has no number, only Windows' own words for it."""
    said = str(e)
    if getattr(e, "winerror", None) in RULED or any((x := ctypes.FormatError(n).strip(" .")) and not x.startswith("<") and x in said for n in RULED):
        return ("Windows did not let a part of TerpPilot run, because a rule on this PC allows only programs it knows. Installing it again does not change that, and TerpPilot does not work around it. "
                "On a PC from work or school, whoever manages it can tell you whether TerpPilot is allowed. On your own, the rule is Windows' Smart App Control.")
    return ""


AWAKE = {}          # started, and waiting for its key: how it was started -> the process


def wake(port, data, *extra):
    """The program behind the windows takes as long to start as this one, so they do it side by side. It shows nothing before it has the key, and ends if this program does."""
    if not ELECTRON.is_file() or not (HERE / "shell/main.js").is_file():
        return
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
    AWAKE[port, str(data), extra] = subprocess.Popen([str(ELECTRON), str(HERE / "shell"), f"--port={port}", "--key-stdin", f"--data={data}", *extra],
                                                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, creationflags=0x08000000)


def shell(port, key, data, *extra, captured=None):
    """The windows. The key goes over stdin, so no other program can read it from the command line. captured: may they be in screenshots and recordings?"""
    how = port, str(data), extra
    if how not in AWAKE or AWAKE[how].poll() is not None:           # not woken, or it went away for one that was still open
        wake(*how[:2], *extra)
    p = AWAKE.pop(how, None)
    if p:
        with contextlib.suppress(OSError):      # it goes away in this very moment: whoever waits for the windows sees that
            p.stdin.write((key if captured is None else f"{key} {int(captured)}").encode() + b"\n")
            p.stdin.flush()
    return p


def fell(p):
    """Did the program behind the windows crash? Windows gives one that does an end code of its own, such as 0x80000003 when Chromium gives up on the graphics driver.
    Its own way out and the Task Manager leave a small number, other tools -1, and a PC that shuts down 0xC000013A: somebody wanted those."""
    code = p.poll()
    return code is not None and 0x80000000 <= code & 0xFFFFFFFF and code & 0xFFFFFFFF not in (0xFFFFFFFF, 0xC000013A)


def rest():
    """Nobody needs those that were woken: without a key they end."""
    while AWAKE:
        with contextlib.suppress(OSError):
            AWAKE.popitem()[1].stdin.close()


u = ctypes.WinDLL("user32")
u.GetForegroundWindow.restype = u.MonitorFromWindow.restype = ctypes.c_void_p


class Monitor(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]


# the desktop, the Start menu and search, Alt+Tab: as big as the screen too, but nothing he watches
SHELL = ("Progman", "WorkerW", "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow", "MultitaskingViewFrame")


def film(was=None, front=None):
    """(window, box) of an app that has a whole screen to itself: a film, a game, slides. It stays that one while he works on another screen. No app: None."""
    def fills(h):
        if not h or not u.IsWindowVisible(w.HWND(h)) or u.IsIconic(w.HWND(h)):
            return None
        name, r, m = ctypes.create_unicode_buffer(64), w.RECT(), Monitor(ctypes.sizeof(Monitor))
        u.GetClassNameW(w.HWND(h), name, 64)
        u.GetWindowRect(w.HWND(h), ctypes.byref(r))
        u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromWindow(w.HWND(h), 2)), ctypes.byref(m))
        a = m.all
        if name.value in SHELL or u.GetWindowLongW(w.HWND(h), -16) & 0x40000 or (r.left, r.top, r.right, r.bottom) != (a.left, a.top, a.right, a.bottom):
            return None                                     # Windows' own, or a window with an edge to pull: only maximised
        return h, dict(x=a.left, y=a.top, w=a.right - a.left, h=a.bottom - a.top)
    front = front or u.GetForegroundWindow()
    if now := fills(front):
        return now
    if was and (still := fills(was[0])) and (not front or u.MonitorFromWindow(w.HWND(front), 2) != u.MonitorFromWindow(w.HWND(was[0]), 2)):
        return still
    return None
