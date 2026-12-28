"""Which program is in front, and whether somebody is there. Never its title and never what stands in it."""
import ctypes as c
from ctypes import wintypes as w

u, k, t = c.WinDLL("user32"), c.WinDLL("kernel32"), c.WinDLL("wtsapi32")
P = c.c_void_p
for f, takes, gives in ((u.GetForegroundWindow, [], w.HWND), (u.GetWindowThreadProcessId, [w.HWND, P], w.DWORD), (u.FindWindowExW, [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR], w.HWND), (u.GetLastInputInfo, [P], w.BOOL),
                        (k.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], w.HANDLE), (k.QueryFullProcessImageNameW, [w.HANDLE, w.DWORD, w.LPWSTR, P], w.BOOL), (k.CloseHandle, [w.HANDLE], w.BOOL), (k.GetTickCount, [], w.DWORD),
                        (t.WTSQuerySessionInformationW, [w.HANDLE, w.DWORD, c.c_int, P, P], w.BOOL), (t.WTSFreeMemory, [P], None)):
    f.argtypes, f.restype = takes, gives


def quiet():
    """Seconds since somebody last used the keyboard or the mouse."""
    last = (c.c_uint * 2)(8, 0)
    return ((k.GetTickCount() - last[1]) & 0xFFFFFFFF) / 1000 if u.GetLastInputInfo(c.byref(last)) else 1e9


def locked():
    """Is the lock screen up? The same question as native.locked() in TerpPilot, which an add-on cannot call."""
    p, n = P(), w.DWORD()
    if not t.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, c.byref(p), c.byref(n)):
        return False
    try:
        return n.value >= 20 and c.cast(p, c.POINTER(c.c_int32))[4] == 0
    finally:
        t.WTSFreeMemory(p)


def window():
    return u.GetForegroundWindow()


def program(hwnd):
    """The name of its file without .exe, in small letters, or "" when Windows does not say."""
    name = file(hwnd)
    if name == "applicationframehost":          # the frame around apps from the Store. The app itself is the window in it
        name = file(u.FindWindowExW(hwnd, None, "Windows.UI.Core.CoreWindow", None))
    return "" if name in ("applicationframehost", "lockapp", "logonui") else name


def file(hwnd):
    pid, name, size = w.DWORD(), c.create_unicode_buffer(500), w.DWORD(500)
    if not hwnd or not u.GetWindowThreadProcessId(hwnd, c.byref(pid)):
        return ""
    h = k.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    try:
        return name.value.rsplit("\\", 1)[-1].casefold().removesuffix(".exe")[:60] if k.QueryFullProcessImageNameW(h, 0, name, c.byref(size)) else ""
    finally:
        k.CloseHandle(h)
