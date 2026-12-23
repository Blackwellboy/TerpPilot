"""Small read-only Win32 helpers the driver does not cover."""
import ctypes as c
import time
from ctypes import wintypes as w

u, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32", use_last_error=True)
PROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]
u.EnumChildWindows.argtypes = [w.HWND, PROC, w.LPARAM]
u.GetForegroundWindow.restype = w.HWND
for f in (u.SetForegroundWindow, u.IsWindow, u.GetWindowThreadProcessId):
    f.argtypes = [w.HWND] + ([c.POINTER(w.DWORD)] if f is u.GetWindowThreadProcessId else [])
u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
CB_GETCOUNT, CB_GETLBTEXT, CB_GETLBTEXTLEN = 0x146, 0x148, 0x149


def send(hwnd, message, a=0, b=0):
    out = c.c_size_t()
    if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, 60, c.byref(out)):
        return -1
    return c.c_int(out.value & 0xFFFFFFFF).value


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
                    found[i] = [text(child, n) for n in range(min(max(send(child, CB_GETCOUNT), 0), 60))]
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


u.GetDpiForWindow.argtypes = [w.HWND]
u.MonitorFromWindow.argtypes, u.MonitorFromWindow.restype = [w.HWND, w.DWORD], w.HMONITOR


def stretch(hwnd):
    """How much Windows enlarges an app that ignores display scaling. 1.0 for apps that handle it themselves."""
    x, y = w.UINT(), w.UINT()
    c.windll.shcore.GetDpiForMonitor(w.HMONITOR(u.MonitorFromWindow(hwnd, 2)), 0, c.byref(x), c.byref(y))
    own = u.GetDpiForWindow(hwnd) or 96
    return max(1.0, x.value / own) if own == 96 else 1.0


class keep_focus:
    """Menus can only open in the active window. Hand the keyboard back straight after, and record how long it was away."""

    def __init__(self, target, bring):
        self.target, self.bring, self.ms, self.back = target, bring, 0.0, True

    def __enter__(self):
        self.before, self.start = u.GetForegroundWindow(), time.perf_counter()
        return self

    def __exit__(self, *_):
        end = time.perf_counter() + .08         # activation can arrive late
        while u.GetForegroundWindow() == self.before and time.perf_counter() < end:
            time.sleep(.005)
        if self.before and u.GetForegroundWindow() != self.before and u.IsWindow(self.before):
            pid = w.DWORD()
            u.GetWindowThreadProcessId(self.before, c.byref(pid))
            for _ in range(3):                  # Windows may refuse this process, so the driver does it
                self.bring(pid=pid.value, window_id=self.before)
                time.sleep(.02)
                self.back = u.GetForegroundWindow() == self.before
                if self.back:
                    break
            self.ms = 1000 * (time.perf_counter() - self.start)
        return False


def launch(command):
    """Start an installed app from its Start menu entry, the way a click on it would."""
    shell = c.windll.shell32
    if command.lower().startswith(("shell:", "https://", "http://")):
        exe, rest = command, None
    else:
        n = c.c_int()
        shell.CommandLineToArgvW.restype = c.POINTER(w.LPWSTR)
        parts = shell.CommandLineToArgvW(w.LPCWSTR(command), c.byref(n))
        exe = parts[0]
        after = command[len(exe) + 2:] if command.startswith('"') else command[len(exe):]
        rest = after.strip() or None
    shell.ShellExecuteW.restype = c.c_ssize_t
    code = shell.ShellExecuteW(None, "open", exe, rest, None, 1)
    if code <= 32:
        raise OSError(f"Windows could not start it (code {code})")


def kind(window_id):
    """The window's class name, which says what sort of window it is."""
    name = c.create_unicode_buffer(256)
    c.windll.user32.GetClassNameW(w.HWND(window_id), name, 256)
    return name.value


def around(pid, window_id):
    """What a click can change outside of its window: whether that is still there, the other windows of the same program, which window is in front, and what was copied."""
    mine, found, pid_of = c.windll.user32, [], w.DWORD()        # not "u": that one has its own idea of the arguments

    def visit(h, _):
        mine.GetWindowThreadProcessId(w.HWND(h), c.byref(pid_of))
        if pid_of.value == pid and mine.IsWindowVisible(w.HWND(h)):
            found.append(h)
        return True
    mine.EnumWindows(PROC(visit), 0)
    return bool(u.IsWindow(w.HWND(window_id))), tuple(sorted(found)), mine.GetForegroundWindow(), mine.GetClipboardSequenceNumber()


def under_mouse(window_id):
    """Where the mouse is, in screen pixels, when it is over this window. Otherwise nothing."""
    p = w.POINT()
    if not u.GetPhysicalCursorPos(c.byref(p)):
        return None
    u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
    top = u.GetAncestor(w.HWND(u.WindowFromPoint(p) or 0), 2)
    return (p.x, p.y) if top == window_id else None


def ahead():
    """This program goes before the heavy work in the background: "stop" has to get through on a PC where every core is busy. What it starts runs as usual."""
    k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = w.HANDLE, [w.HANDLE, w.DWORD]
    return bool(k.SetPriorityClass(k.GetCurrentProcess(), 0x8000))
