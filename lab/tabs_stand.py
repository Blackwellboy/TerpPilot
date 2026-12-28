"""A stand-in for Windows Terminal, which itself may not be opened in tests: a window of its kind with real shells in it, one for each tab, behind real pseudo consoles.
    pythonw lab/tabs_stand.py TITLE command [command ...]
The window shows the console of one tab as text that Windows can hand over. Like the real one it takes letters only while it is in front. (On a hidden desktop Windows names none, so the stand-in of the driver marks its letters with 7.) Message 0x8001 with a number goes to that tab."""
import ctypes as c, sys, threading
from ctypes import wintypes as w
k, u = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("user32", use_last_error=True); u.SetProcessDpiAwarenessContext(c.c_void_p(-4)); L = c.c_ssize_t
P = c.WINFUNCTYPE(L, w.HWND, w.UINT, w.WPARAM, w.LPARAM); u.CreateWindowExW.restype = u.GetForegroundWindow.restype = w.HWND; k.CreateFileW.restype = w.HANDLE
u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [c.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]; u.SendMessageW.argtypes, u.SendMessageW.restype = [w.HWND, w.UINT, w.WPARAM, c.c_void_p], L
u.DefWindowProcW.argtypes, u.DefWindowProcW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], L; u.CallWindowProcW.argtypes, u.CallWindowProcW.restype = [c.c_void_p, w.HWND, w.UINT, w.WPARAM, w.LPARAM], L; COLS, ROWS = 100, 24


class Start(c.Structure): _fields_ = [("cb", w.DWORD), ("r1", w.LPWSTR), ("desk", w.LPWSTR), ("title", w.LPWSTR)] + [(n, w.DWORD) for n in "x y cx cy tx ty fill flags".split()] + [("show", w.WORD), ("n2", w.WORD), ("r2", c.c_void_p), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE), ("list", c.c_void_p)]
class Made(c.Structure): _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]
class Kind(c.Structure): _fields_ = [("style", w.UINT), ("proc", c.c_void_p), ("a", c.c_int), ("b", c.c_int), ("inst", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("brush", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]
class Screen(c.Structure): _fields_ = [("size", w._COORD), ("at", w._COORD), ("look", w.WORD), ("view", w.SMALL_RECT), ("most", w._COORD)]


def shell(line):
    """A program in a pseudo console: (its number, the pipe for what is typed)."""
    a, b, x, y, h, n = w.HANDLE(), w.HANDLE(), w.HANDLE(), w.HANDLE(), c.c_void_p(), c.c_size_t(); k.CreatePipe(c.byref(a), c.byref(b), None, 0); k.CreatePipe(c.byref(x), c.byref(y), None, 0)
    k.CreatePseudoConsole.argtypes = [w._COORD, w.HANDLE, w.HANDLE, w.DWORD, c.c_void_p]; assert k.CreatePseudoConsole(w._COORD(COLS, ROWS), a, y, 0, c.byref(h)) == 0
    k.InitializeProcThreadAttributeList(None, 1, 0, c.byref(n)); some = c.create_string_buffer(n.value); k.InitializeProcThreadAttributeList(some, 1, 0, c.byref(n))
    k.UpdateProcThreadAttribute.argtypes = [c.c_void_p, w.DWORD, c.c_size_t, c.c_void_p, c.c_size_t, c.c_void_p, c.c_void_p]; assert k.UpdateProcThreadAttribute(some, 0, 0x20016, h, 8, None, None)
    s, p = Start(flags=0x100, list=c.cast(some, c.c_void_p)), Made(); s.cb = c.sizeof(s); assert k.CreateProcessW(None, c.create_unicode_buffer(line), None, None, False, 0x80000, None, None, c.byref(s), c.byref(p)), c.get_last_error()

    def drain():
        z, m = c.create_string_buffer(4096), w.DWORD()
        while k.ReadFile(x, z, 4096, c.byref(m), None) and m.value: pass
    threading.Thread(target=drain, daemon=True).start(); return p.pid, b


TABS, on, last = [shell(x) for x in sys.argv[2:]], 0, None


def show():
    """The console of this tab, as text with the cursor in it."""
    global last
    s, n = Screen(), w.DWORD(); out = w.HANDLE(k.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)); k.GetConsoleScreenBufferInfo(out, c.byref(s)); row, rows = c.create_unicode_buffer(COLS + 1), []
    for y in range(ROWS): k.ReadConsoleOutputCharacterW(out, row, COLS, w._COORD(0, y), c.byref(n)); rows.append(row[:n.value].replace("\0", ""))
    k.CloseHandle(out); at = sum(len(x.rstrip()) + 1 for x in rows[:s.at.Y]) + s.at.X; rows = [x[:s.at.X] + x[s.at.X:].rstrip() if y == s.at.Y else x.rstrip() for y, x in enumerate(rows)]
    if last != (rows, at): last = rows, at; u.SendMessageW(box, 0xC, 0, c.c_wchar_p("\r".join(rows))); u.SendMessageW(box, 0xB1, at, c.c_void_p(at))


def go(n):
    global on
    on = n; k.FreeConsole(); k.AttachConsole(TABS[n][0]); k.SetConsoleCtrlHandler(None, True); show(); return 1


@P
def heard(h, m, a, b):
    if m == 0x8001: return go(a)
    if m == 0x113: show()
    if m == 2: u.PostQuitMessage(0)
    return u.DefWindowProcW(h, m, a, b)


@P
def typed(h, m, a, b):
    if m == 0x102:
        if b == 7 or u.GetForegroundWindow() == top: x = chr(a).encode(); k.WriteFile(TABS[on][1], x, len(x), c.byref(w.DWORD()), None)
        return 0
    return 0 if m in (0x100, 0x101, 0x302) else u.CallWindowProcW(was, h, m, a, b)


rich = Kind(); c.WinDLL("msftedit"); u.GetClassInfoW(None, "RICHEDIT50W", c.byref(rich)); was = rich.proc; rich.proc, rich.name = c.cast(typed, c.c_void_p), "TermControl"; rich.inst = None; assert u.RegisterClassW(c.byref(rich))
top_ = Kind(proc=c.cast(heard, c.c_void_p), name="CASCADIA_HOSTING_WINDOW_CLASS", brush=6); assert u.RegisterClassW(c.byref(top_))
top = u.CreateWindowExW(0, "CASCADIA_HOSTING_WINDOW_CLASS", sys.argv[1], 0x00CF0000, 40, 40, 1100, 760, None, None, None, None); box = u.CreateWindowExW(0, "TermControl", "", 0x50000004, 0, 0, 1080, 720, top, None, None, None); assert box, c.get_last_error()
go(0); u.ShowWindow(w.HWND(top), 8); u.SetTimer(w.HWND(top), 1, 60, None); m = w.MSG()
while u.GetMessageW(c.byref(m), None, 0, 0) > 0: u.TranslateMessage(c.byref(m)); u.DispatchMessageW(c.byref(m))
