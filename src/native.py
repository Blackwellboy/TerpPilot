"""Small read-only Win32 helpers the driver does not cover."""
import base64
import contextlib
import ctypes as c
import functools
import io
import itertools
import os
import re
import sys
import threading
import time
import winreg
from collections import namedtuple
from ctypes import wintypes as w

import stage

u, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32", use_last_error=True)
PROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]
u.EnumChildWindows.argtypes = [w.HWND, PROC, w.LPARAM]
u.GetForegroundWindow.restype = u.GetLastActivePopup.restype = w.HWND
u.GetLastActivePopup.argtypes = u.IsWindowEnabled.argtypes = [w.HWND]
for f in (u.SetForegroundWindow, u.IsWindow, u.GetWindowThreadProcessId):
    f.argtypes = [w.HWND] + ([c.POINTER(w.DWORD)] if f is u.GetWindowThreadProcessId else [])
u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
k.CreateMutexW.restype, k.CreateMutexW.argtypes = w.HANDLE, [c.c_void_p, w.BOOL, w.LPCWSTR]
CB_GETCOUNT, CB_GETLBTEXT, CB_GETLBTEXTLEN = 0x146, 0x148, 0x149


LOOKS, PRESSES, TOLD = threading.Lock(), {}, {}
HANDS = (16, 17, 18, 91, 92, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)          # shift, ctrl, alt and the Windows key, on either side
FED = {}                        # window: when it last took a key that was handed over to it. Whoever posts something there takes it out, because what is handed over overtakes that
JOINED = threading.RLock()      # while a browser shares its keyboard with one of our threads. A second one would press its keys with the ctrl of the first


def single(do):
    """One of these at a time."""
    @functools.wraps(do)
    def alone(*a, **more):
        with JOINED:
            return do(*a, **more)
    return alone


def as_held(state):
    """This state of a keyboard, with shift, ctrl, alt and the Windows key as his own hands have them now."""
    for k in HANDS:
        state[k] = 0x80 if u.GetAsyncKeyState(k) & 0x8000 else 0
    return state


def since(key, who, ask=None):
    """Is this key down (0x8000), and was it pressed since `who` asked last (1)? Windows says "since" only to the first who asks, whoever that is, so everybody here asks through this."""
    with LOOKS:
        state, before = (ask or u.GetAsyncKeyState)(key), PRESSES.get(key, 0)
        PRESSES[key] = count = before + (state & 1)
        new = count != TOLD.get((who, key), before)
        TOLD[who, key] = count
    return state & 0x8000 | new


def send(hwnd, message, a=0, b=0):
    out = c.c_size_t()
    if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, 60, c.byref(out)):
        return -1
    return c.c_int(out.value & 0xFFFFFFFF).value


def ansi():
    """How editors older than UTF-8 write on this PC, and Excel its plain CSV: in Polish, Russian or Japanese ways of writing where Windows is set to that. Where Windows is set to UTF-8 there is none, and the western one is the likeliest."""
    return "cp1252" if k.GetACP() == 65001 else "mbcs"


def covered(hwnd):
    """Is another window over a good part of this one? Not counted: what always stays on top, what the mouse goes through, and what Windows keeps but does not show."""
    r, over, seen = w.RECT(), [], [False]
    if not u.GetWindowRect(hwnd, c.byref(r)) or u.IsIconic(w.HWND(hwnd)) or not u.IsWindowVisible(w.HWND(hwnd)):
        return True
    size = max(1, (r.right - r.left) * (r.bottom - r.top))

    def visit(h, _):                            # from the front to the back
        if h == hwnd:
            seen[0] = True
            return False
        q, hidden = w.RECT(), w.DWORD()
        if u.IsWindowVisible(w.HWND(h)) and not u.IsIconic(w.HWND(h)) and not u.GetWindowLongW(w.HWND(h), -20) & 0x28 and u.GetWindowRect(h, c.byref(q)):
            c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(h), 14, c.byref(hidden), 4)
            part = max(0, min(r.right, q.right) - max(r.left, q.left)) * max(0, min(r.bottom, q.bottom) - max(r.top, q.top))
            if not hidden.value and part > .15 * size:
                over.append(h)
                return False
        return True
    u.EnumWindows(PROC(visit), 0)
    return bool(over) or not seen[0]


def uncover(hwnd):
    """Windows did not let this window come to the front. Lift it over the others without the keyboard, and say whether he can see it now."""
    end = time.perf_counter() + .6
    if u.IsIconic(w.HWND(hwnd)):
        u.ShowWindowAsync(w.HWND(hwnd), 9)
    while covered(hwnd):
        if time.perf_counter() > end:
            return False
        if not u.IsIconic(w.HWND(hwnd)) and not u.GetWindowLongW(w.HWND(hwnd), -20) & 8:
            for where in (-1, -2):              # on top of all, and then an ordinary window again
                u.SetWindowPos(w.HWND(hwnd), w.HWND(where), 0, 0, 0, 0, 0x4013)
        time.sleep(.04)
    return True


def above(a, b):
    """Is window a nearer the front than window b?"""
    for _ in range(2000):
        b = u.GetWindow(w.HWND(b), 3)
        if not b or b == a:
            return bool(b)
    return False


def options(hwnd, rows):
    """Options of each native drop-down, read without opening it. Other kinds are left out."""
    boxes = {i: e["frame"] for i, e in rows.items() if e["role"] == "ComboBox" and e.get("frame")}
    found = {}
    if not boxes:
        return found

    def visit(child, _):
        name = c.create_unicode_buffer(128)
        u.GetClassNameW(child, name, 128)
        if "COMBOBOX" in name.value.upper():
            r = w.RECT()
            u.GetWindowRect(child, c.byref(r))
            for i, f in boxes.items():
                if abs(r.left - f["x"]) < 4 and abs(r.top - f["y"]) < 4 and abs(r.right - r.left - f["w"]) < 6:
                    found[i] = [text(child, n) for n in range(min(max(send(child, CB_GETCOUNT), 0), 300))]
        return True

    def text(child, n):
        size = send(child, CB_GETLBTEXTLEN, n)
        if not 0 <= size < 400:
            return ""
        buffer = c.create_unicode_buffer(size + 2)
        send(child, CB_GETLBTEXT, n, c.addressof(buffer))
        return buffer.value

    u.EnumChildWindows(hwnd, PROC(visit), 0)
    return found


def table(hwnd):
    """How many rows the longest classic table in this window has."""
    found = [0]

    def visit(child, _):
        name = c.create_unicode_buffer(128)
        u.GetClassNameW(child, name, 128)
        if "SYSLISTVIEW32" in name.value.upper() and u.IsWindowVisible(w.HWND(child)):
            found.append(send(child, 0x1004))
        return True
    u.EnumChildWindows(hwnd, PROC(visit), 0)
    return max(found)


u.GetDpiForWindow.argtypes = [w.HWND]
u.GetWindowDpiAwarenessContext.restype, u.GetAwarenessFromDpiAwarenessContext.argtypes = c.c_void_p, [c.c_void_p]
u.MonitorFromWindow.argtypes, u.MonitorFromWindow.restype = [w.HWND, w.DWORD], w.HMONITOR
u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [w.POINT, w.DWORD], w.HMONITOR


u.GetWindowDpiAwarenessContext.argtypes, u.GetWindowDpiAwarenessContext.restype = [w.HWND], c.c_void_p
u.GetAwarenessFromDpiAwarenessContext.argtypes = [c.c_void_p]
u.MapWindowPoints.argtypes = [w.HWND, w.HWND, c.c_void_p, w.UINT]


def scaled(hwnd):
    """How much larger than it was drawn Windows shows a window, less than 1 when it is made smaller. An app that ignores display scaling is drawn for 96, and one that
    only looks at it once for the scaling the main screen had when he signed in: it is right there, and enlarged or shrunk on every other screen."""
    x, y = w.UINT(), w.UINT()
    c.windll.shcore.GetDpiForMonitor(w.HMONITOR(u.MonitorFromWindow(hwnd, 2)), 0, c.byref(x), c.byref(y))
    own = u.GetDpiForWindow(hwnd)               # nothing for a window that is gone
    if not own or not x.value or u.GetAwarenessFromDpiAwarenessContext(u.GetWindowDpiAwarenessContext(hwnd)) == 2:
        return 1.0                              # 2: it follows every screen by itself, also in the moment when it lies on two and has not changed yet
    return x.value / own


def stretch(hwnd):
    """How much Windows enlarges an app that does not follow the scaling of the screen it is on. 1.0 for apps that handle it themselves."""
    return max(1.0, scaled(hwnd))


def zoom(hwnd):
    """How much bigger than at 100% this window is on the screen, also one that Windows blows up because it cannot do that itself."""
    return scaled(hwnd) * (u.GetDpiForWindow(hwnd) or 96) / 96


def corner_of(high, wide, k, empty):
    """How high and wide the window is in a picture that has it small, in the top left corner, with only black to the right of it and below. Nothing when it fills the picture:
    since 0.84 the driver enlarges it itself. A plain white or grey side is no proof, a window can look like that. empty: is this part (left, top, right, bottom) all black?"""
    h, v = round(high / k), round(wide / k)
    return (h, v) if wide >= v + 8 and high >= h + 8 and empty((v + 4, 0, wide, high)) and empty((0, h + 4, wide, high)) else None


def missing(hwnd, k):
    """What a small picture lacks at its left and top, in its own pixels. The driver cuts off the frame that nobody sees, and one pixel, as wide as they are on the screen,
    but the picture has them k times narrower: so a part of the window goes as well, and all the rest would be taken for something further left."""
    r, box = w.RECT(), w.RECT()
    u.GetWindowRect(hwnd, c.byref(r))
    c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(box), c.sizeof(box))
    if not (r.left <= box.left + 1 < box.right - 1 <= r.right and r.top <= box.top + 1 < box.bottom - 1 <= r.bottom):
        return 0, 0                             # then it cuts nothing
    return tuple(round(v * (k - 1) / k) for v in (box.left + 1 - r.left, box.top + 1 - r.top))


def scale_at(box):
    """How much bigger than at 100% Windows shows everything on the screen where this box is."""
    x, y = w.UINT(), w.UINT()
    c.windll.shcore.GetDpiForMonitor(w.HMONITOR(u.MonitorFromPoint(w.POINT(round((box[0] + box[2]) / 2), round((box[1] + box[3]) / 2)), 2)), 0, c.byref(x), c.byref(y))
    return (x.value or 96) / 96


def photo(hands, at, most=1500):
    """The whole window for a brain that sees, base64, or nothing. An app that ignores display scaling can be captured small, in the corner of an
    empty picture: that part is cut off, because the brain gives places as parts of the picture and would point far beside what it means."""
    k = stretch(at["window_id"])
    r = hands.call("get_window_state", **at, include_accessibility_tree=False, max_image_dimension=round(most * k))
    if not r["ok"] or not r.get("image") or k < 1.01:
        return r["ok"] and r.get("image") or None
    from PIL import Image
    image, out, box = Image.open(io.BytesIO(base64.b64decode(r["image"]))).convert("RGB"), io.BytesIO(), w.RECT()
    if not (small := corner_of(image.height, image.width, k, lambda b: not image.crop(b).getbbox())):
        return r["image"]
    c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(at["window_id"]), 9, c.byref(box), c.sizeof(box))
    less = min(1.0, image.width / max(1, box.right - box.left - 2))         # the driver made it smaller to fit
    x, y = (round(v * less) for v in missing(at["window_id"], k))
    page = Image.new("RGB", small[::-1])
    page.paste(image, (x, y))
    page.save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def inside(hwnd):
    """The inside of a window on the screen, without its title bar and frame: left, top, right, bottom."""
    r = w.RECT()
    u.GetClientRect(w.HWND(hwnd), c.byref(r))
    u.MapWindowPoints(hwnd, None, c.byref(r), 2)            # both corners at once: in a window laid out from right to left, as in Arabic, the first one is the right edge
    return r.left, r.top, r.right, r.bottom


def untouched():
    """Seconds since somebody last used the keyboard or the mouse."""
    last = (c.c_uint * 2)(8, 0)
    return ((c.windll.kernel32.GetTickCount() - last[1]) & 0xFFFFFFFF) / 1000 if u.GetLastInputInfo(last) else 99.0


class keep_focus:
    """Menus can only open in the active window. Hand the keyboard back straight after, and record how long it was away."""

    def __init__(self, target, bring):
        self.target, self.bring, self.ms, self.back = target, bring, 0.0, True

    @staticmethod
    def identity(hwnd):
        pid = w.DWORD()
        thread = u.GetWindowThreadProcessId(hwnd, c.byref(pid)) if hwnd else 0
        return thread, pid.value

    def __enter__(self):
        self.before, self.start = u.GetForegroundWindow(), time.perf_counter()
        self.original, self.destination = self.identity(self.before), self.identity(self.target)
        self.owner = home(self.target)
        self.owner_id = self.identity(self.owner)
        return self

    def ours(self, front):
        """An owned dialog may take over, or close back to its owner.
        Another document in the same program is still his choice."""
        if not self.destination[1]:
            return False
        if not u.IsWindow(self.target):
            return (front == self.owner and self.owner_id[1] == self.destination[1]
                    and self.identity(front) == self.owner_id)
        for _ in range(10):
            if front == self.target:
                return self.identity(front) == self.destination
            if not front or self.identity(front)[1] != self.destination[1]:
                break
            front = home(front)
        return False

    def __exit__(self, *_):
        end = time.perf_counter() + .08         # activation can arrive late
        front = u.GetForegroundWindow()
        for attempt in range(3):                # Windows may refuse this process, so the driver does it
            while (not front or not attempt and front == self.before) and time.perf_counter() < end:
                time.sleep(.005)
                front = u.GetForegroundWindow()
            if front == self.before:
                self.back = True
                break
            if not front or not self.original[1] or not self.ours(front):
                break
            # A finished typing bar no longer accepts the keyboard. Check
            # the recipient and foreground again before each attempt.
            if (self.identity(self.before) != self.original or u.GetWindowLongW(w.HWND(self.before), -20) & 0x08000000
                    or u.GetForegroundWindow() != front):
                break
            self.bring(pid=self.original[1], window_id=self.before)
            time.sleep(.02)
            front = u.GetForegroundWindow()
            self.back = front == self.before
            self.ms = 1000 * (time.perf_counter() - self.start)
        return False


def program(command):
    """The program in a command that has its full path and no quotes, as many Start menu entries say it: C:\\Program Files\\... has a space in it.
    What comes after it is for the program. A file without an ending, such as "Program", is none. Where two could be meant, neither is started."""
    if not os.path.isabs(command) or os.path.isdir(command):
        return command if os.path.isabs(command) else None
    found = [at for at in (command[:i] for i in [i for i, x in enumerate(command) if x == " "] + [len(command)]) if os.path.splitext(at)[1] and os.path.isfile(at)]
    on = command.find("\\", len(found[0])) if found else -1
    if len(found) > 1 or on > 0 and os.path.isdir(command[:on]):            # "Suite.exe" beside a folder "Suite.exe Tools"
        raise OSError("its path could mean two programs")
    return found[0] if found else None


RULE = "a rule on this PC does not allow it. Only whoever manages the PC can change that"
EXPLORER, SYSTEM = (r"Software\Microsoft\Windows\CurrentVersion\Policies" + x for x in (r"\Explorer", r"\System"))
# These start all the same and then only show a box that says no, which has the title of the program and would pass for it
SHUT = {"taskmgr.exe": (SYSTEM, "DisableTaskMgr"), "regedit.exe": (SYSTEM, "DisableRegistryTools"), "cmd.exe": (r"Software\Policies\Microsoft\Windows\System", "DisableCMD"), "control.exe": (EXPLORER, "NoControlPanel")}


def policy(path, name):
    """What a rule for this PC or for this user says there, for the PC first: [value, ...]."""
    out = []
    for root in winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER:
        with contextlib.suppress(OSError), winreg.OpenKey(root, path) as key:
            out.append(winreg.QueryValueEx(key, name)[0])
    return out


def shut(exe):
    """Has whoever manages this PC switched this part of Windows off?"""
    return exe in SHUT and any(isinstance(x, int) and x for x in policy(*SHUT[exe]))


def launch(command):
    """Start an installed app from its Start menu entry, the way a click on it would."""
    shell = c.WinDLL("shell32", use_last_error=True)
    if re.search(r"(?i)(?:^|\s)https?://", command) and (os.environ.get("TERPPILOT_LAB") or os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0]))) == "lab"):
        raise OSError(f"a test wanted to open {command[:80]} in the browser of whoever uses this PC. Give its Desktop an opener of its own")
    if command.lower().startswith(("shell:", "https://", "http://")):
        exe, rest = command, None
    elif exe := program(command):
        rest = command[len(exe):].strip() or None
    elif " " in command and os.path.isabs(command):         # Windows would try what stands before the first space, and that is something else
        raise OSError("that program is not on this PC any more")
    else:
        n = c.c_int()
        shell.CommandLineToArgvW.restype = c.POINTER(w.LPWSTR)
        parts = shell.CommandLineToArgvW(w.LPCWSTR(command), c.byref(n))
        exe = parts[0]
        after = command[len(exe) + 2:] if command.startswith('"') else command[len(exe):]
        rest = after.strip() or None
    home = None
    if exe and os.path.isabs(exe) and os.path.splitext(exe)[1]:         # a program that looks for its files beside it finds them, and one of Windows' own does not begin in our folder
        home, windows = os.path.dirname(exe), os.environ.get("SystemRoot")
        if windows and os.path.join(home, "").casefold().startswith(os.path.join(windows, "").casefold()):
            home = os.path.expanduser("~")
    if shut(re.split(r"[\\/]", exe)[-1].casefold()):
        raise OSError(RULE)
    shell.ShellExecuteW.restype = c.c_ssize_t
    c.set_last_error(0)
    code = shell.ShellExecuteW(None, "open", exe, rest, home, 1)
    if code <= 32:
        why = c.get_last_error()
        if why == 1223:
            raise OSError("Windows asked for permission to start it and got no yes")
        if why in stage.RULED:
            raise OSError(RULE)
        raise OSError(f"Windows could not start it (code {code})")


LATE = re.compile(r"(?i)\b(?:updater|splash ?screen|splash)\W*$")


def passing(window_id, title=""):
    """Is this only what an app shows while it is starting? "says so": by its title, as Discord Updater does. "looks so": small, and without a title bar and an edge to pull at."""
    if LATE.search(title):
        return "says so"
    r = w.RECT()
    u.GetWindowRect(w.HWND(window_id), c.byref(r))
    small = 0 < (r.right - r.left) * (r.bottom - r.top) < .35 * u.GetSystemMetrics(0) * u.GetSystemMetrics(1)
    return "looks so" if small and not u.GetWindowLongW(w.HWND(window_id), -16) & 0xC40000 else ""


def kind(window_id):
    """The window's class name, which says what sort of window it is."""
    name = c.create_unicode_buffer(256)
    c.windll.user32.GetClassNameW(w.HWND(window_id), name, 256)
    return name.value


def titles():
    """Every window with a title that can be seen, in front first, as (window, process, title)."""
    out = []

    def visit(h, _):
        name, pid = c.create_unicode_buffer(300), w.DWORD()
        if u.IsWindowVisible(w.HWND(h)) and u.GetWindowTextW(w.HWND(h), name, 300):
            u.GetWindowThreadProcessId(h, c.byref(pid))
            out.append((h, pid.value, name.value))
        return True
    u.EnumWindows(PROC(visit), 0)
    return out


def shape(window_id):
    """Where a window is, and whether it is small or kept out of sight, as those on another desktop and those that are only just coming up are."""
    r, hidden = w.RECT(), w.DWORD()
    u.GetWindowRect(w.HWND(window_id), c.byref(r))
    c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(window_id), 14, c.byref(hidden), 4)
    return r.left, r.top, r.right, r.bottom, bool(u.IsIconic(w.HWND(window_id))), hidden.value


def elsewhere(window_id):
    """Does Windows itself keep this window out of sight? So it does with those on another virtual desktop."""
    hidden = w.DWORD()
    c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(window_id), 14, c.byref(hidden), 4)
    return bool(hidden.value & 2)


def free(window_id, box, tall=.6):
    """A spot in this part of a window over which no other window lies, because a page gives the turn of a wheel to what can be seen there: a video that floats
    over it, a note, the pill. If it is covered all over, or nothing is known, the usual one."""
    spots = [(round(box[0] + x * (box[2] - box[0])), round(box[1] + y * (box[3] - box[1]))) for x, y in ((.5, tall), (.5, .3), (.5, .85), (.3, .6), (.7, .6), (.15, .5), (.85, .5))]
    more = ((round(box[0] + (i + .5) / 20 * (box[2] - box[0])), round(box[1] + (j + .5) / 20 * (box[3] - box[1]))) for i in range(20) for j in range(20))        # of most of it only a strip can show
    return next((p for p in itertools.chain(spots, more) if at(*p) == window_id), spots[0])


def at(x, y):
    """The window that can be seen at this spot of the screen."""
    u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
    return u.GetAncestor(w.HWND(u.WindowFromPoint(w.POINT(x, y)) or 0), 2)


def under_mouse(window_id):
    """Where the mouse is, in screen pixels, when it is over this window. Otherwise nothing."""
    p = w.POINT()
    if not u.GetPhysicalCursorPos(c.byref(p)):
        return None
    u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
    top = u.GetAncestor(w.HWND(u.WindowFromPoint(p) or 0), 2)
    return (p.x, p.y) if top == window_id else None


def locked():
    """Is the lock screen up, or is somebody else using this PC while he stays signed in? What is on the desktop goes on behind it, but he does not see it."""
    t, p, n = c.WinDLL("wtsapi32"), c.c_void_p(), w.DWORD()
    t.WTSQuerySessionInformationW.argtypes, t.WTSFreeMemory.argtypes = [w.HANDLE, w.DWORD, c.c_int, c.c_void_p, c.c_void_p], [c.c_void_p]
    if not t.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, c.byref(p), c.byref(n)):
        return None                             # Windows does not say. Most take that for no, and phonedesk.py for yes
    try:
        got = c.cast(p, c.POINTER(c.c_int32))
        return n.value >= 20 and (got[4] == 0 or got[3] == 4)           # level, (nothing), session, state: 4 without a screen and a keyboard, flags: 0 locked, 1 not
    finally:
        t.WTSFreeMemory(p)


def dark():
    """Why there may be no picture of anything right now, or nothing: then it is up to the one window."""
    if locked():
        return "the PC is locked, so Windows gives no picture. Unlock it, then ask again"
    if u.GetSystemMetrics(0x1000):              # Windows draws nothing there while nobody looks
        return "Windows gives no picture. Over Remote Desktop that happens while its window is minimized: open it, then ask again. Is it open? Then this does not let itself be captured"


CALL = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
u.DefWindowProcW.restype, u.DefWindowProcW.argtypes = c.c_ssize_t, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.CreateWindowExW.restype, u.CreateWindowExW.argtypes = w.HWND, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [c.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]
plainly = CALL(lambda h, message, a, b: u.DefWindowProcW(h, message, a, b))         # kept for good: Windows calls it as long as the class is there


class Class(c.Structure):
    _fields_ = [("style", w.UINT), ("does", CALL), ("more", c.c_int), ("extra", c.c_int), ("of", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("back", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


@contextlib.contextmanager
def lit():
    """A browser stops drawing and describing its page as soon as other windows cover it, and then nothing can be done in there. It goes on while Windows shows
    its small previews of all windows, which it knows by a window of this name. So one is there for as long as this lasts: a single point that nobody can see or
    press. Nothing of his is moved or brought up, and if it does not work, all is as before."""
    up, over = threading.Event(), threading.Event()

    def stand():
        name = "TaskListThumbnailWnd"
        u.RegisterClassW(c.byref(Class(does=plainly, name=name)))        # from the second time on it is there already
        h = u.CreateWindowExW(0x080800A0, name, "", 0x80000000, 0, 0, 1, 1, None, None, None, None)        # never active, not in the taskbar, clicks go through it
        u.SetLayeredWindowAttributes(w.HWND(h), 0, 0, 2)
        u.ShowWindow(w.HWND(h), 4)
        up.set()
        message, told = w.MSG(), time.perf_counter()
        while not over.wait(.03):               # a window that does not answer would hold up others
            if time.perf_counter() > told + .25:                    # a browser that was minimised listens only from then on
                told = time.perf_counter()
                u.NotifyWinEvent(0x8002, w.HWND(h), 0, 0)
            while u.PeekMessageW(c.byref(message), None, 0, 0, 1):
                u.DispatchMessageW(c.byref(message))
        u.ShowWindow(w.HWND(h), 0)
        u.DestroyWindow(w.HWND(h))
    threading.Thread(target=stand, daemon=True).start()
    up.wait(1)
    try:
        yield
    finally:
        over.set()


def ahead():
    """This program goes before the heavy work in the background: "stop" has to get through on a PC where every core is busy. What it starts runs as usual."""
    k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = w.HANDLE, [w.HANDLE, w.DWORD]
    return bool(k.SetPriorityClass(k.GetCurrentProcess(), 0x8000))


# ---- message boxes, and pressing a button without waiting for what it starts
u.IsWindowEnabled.argtypes = u.IsWindowVisible.argtypes = u.GetParent.argtypes = u.GetDlgCtrlID.argtypes = [w.HWND]
u.GetParent.restype = w.HWND
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]


def title(hwnd):
    name = c.create_unicode_buffer(300)
    u.GetWindowTextW(w.HWND(hwnd), name, 300)
    return name.value


def home(hwnd):
    """The window that this one belongs to, as a dialog belongs to its program."""
    return c.WINFUNCTYPE(w.HWND, w.HWND, w.UINT)(("GetWindow", u))(hwnd, 4)


def popups(hwnd):
    """The windows that wait for an answer in front of this one, which cannot be used until then. Also "Replace it?" over its "Save as", and a message that belongs to no
    window: .NET gives it none when its program was not in front, as after a press from here, and only switches off the other windows of its thread."""
    if u.IsWindowEnabled(hwnd):
        return []
    found, lone, thread = [], [], u.GetWindowThreadProcessId(hwnd, None)

    def visit(h, _):
        if h != hwnd and u.IsWindowVisible(h) and u.IsWindowEnabled(h):
            of = first = home(h)
            for _ in range(9):
                if not of or of == hwnd or u.IsWindowEnabled(of):       # what is in between waits as well
                    break
                of = home(of)
            if of == hwnd:
                found.append(h)
            elif not first and thread and u.GetWindowThreadProcessId(h, None) == thread and u.GetWindowLongW(h, -16) & 0xC00000 == 0xC00000:      # with a title bar, so no tooltip
                lone.append(h)
        return True
    u.EnumWindows(PROC(visit), 0)
    return found or lone


def parts(hwnd):
    """The controls of a window that are windows themselves, as (window, class, place)."""
    kids, out = [], []
    u.EnumChildWindows(hwnd, PROC(lambda h, _: (u.IsWindowVisible(h) and kids.append(h)) or True), 0)
    for h in kids:
        r = w.RECT()
        u.GetWindowRect(h, c.byref(r))
        out.append((h, kind(h).upper(), (r.left, r.top, r.right, r.bottom)))
    return out


def words(hwnd):
    """What is written on a control."""
    text = c.create_unicode_buffer(600)
    u.SendMessageTimeoutW(hwnd, 0xD, 600, c.addressof(text), 2, 60, c.byref(c.c_size_t()))
    return " ".join(text.value.split())


def message(hwnd):
    """What a message box says, and the names of its buttons."""
    said, buttons = [], []
    for h, k, _ in parts(hwnd)[:60]:
        if "STATIC" in k or "BUTTON" in k:
            (said if "STATIC" in k else buttons).append(words(h) if "STATIC" in k else words(h).replace("&", ""))
    return " ".join(" ".join(said).split())[:400], [b for b in buttons if b]


def says(hwnd):
    """Is this a box that only says something, or a window he opened to fill something in?"""
    fills = any(x in k for _, k, _ in parts(hwnd) for x in ("EDIT", "COMBO", "LIST", "TREE", "TAB"))
    return not fills and bool(kind(hwnd) == "#32770" or message(hwnd)[0])


ButtonScope = namedtuple("ButtonScope", "hwnd identity roots")


def button_scope(hwnd):
    """The window and the roots that can answer for it. Never adopt a new dialog on the strength of a previous yes."""
    def live(h):
        return u.IsWindowVisible(h) and not u.IsIconic(w.HWND(h))
    if not live(hwnd):
        return None
    roots = [hwnd] if u.IsWindowEnabled(hwnd) else popups(hwnd)
    return ButtonScope(hwnd, keep_focus.identity(hwnd), frozenset((h, keep_focus.identity(h)) for h in roots if live(h)))


def press(hwnd, row, wait=True, *, approved=None):
    """Press a normal button by telling it so. Asked through accessibility instead, a button that opens a message box answers only once that is closed, and
    until then (4 seconds) nothing in the program can be read. True if the message went through, False for driver fallback,
    None if an approved recipient changed and the driver must not retry."""
    f = row.get("frame")
    if row.get("role") != "Button" or not f:
        return False
    roots = [h for h, _ in approved.roots] if approved else [hwnd] * bool(u.IsWindowEnabled(hwnd)) + popups(hwnd)
    hits = [(h, k, top) for top in roots for h, k, r in parts(top) if "BUTTON" in k and
            abs(r[0] - f["x"]) < 3 and abs(r[1] - f["y"]) < 3 and abs(r[2] - r[0] - f["w"]) < 4 and abs(r[3] - r[1] - f["h"]) < 4]
    if len(hits) != 1 or not u.IsWindowEnabled(hits[0][0]):
        return False
    h, k, top = hits[0]
    if words(h).replace("&", "") != " ".join((row.get("label") or "").split()):        # another button can stand there by now, and nobody said yes to that one
        return False
    if approved and (button_scope(hwnd) != approved or not u.IsChild(w.HWND(top), w.HWND(h)) or not u.IsWindowEnabled(h)):
        return None
    # An old style button: what it would tell its window itself, which also works while that is not the active one.
    if not (u.PostMessageW(u.GetParent(h), 0x111, u.GetDlgCtrlID(h) & 0xFFFF, h) if k == "BUTTON" else u.PostMessageW(h, 0xF5, 0, 0)):
        return False
    for _ in range(3 * wait):                   # until the program has dealt with it, or waits in a message box. Such a question overtakes a press that still lies in the queue, so not just once
        time.sleep(.01)
        u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 2000, c.byref(c.c_size_t()))
    return True
