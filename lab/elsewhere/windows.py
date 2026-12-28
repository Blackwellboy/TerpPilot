"""What stands in for Windows. lab/elsewhere.py says how it is used.

The PC it plays has nobody at it, no screen and no window open. What Windows would say of such a PC is said, with the value it documents for that: no window is in front, no key is down,
that window does not exist. Everything else raises NeedsWindows, and is written down as well, because a program that catches every mistake would go on as if nothing was: a test that came by such a place has not passed.
"""
import ast, codecs, collections, ctypes as c, faulthandler, functools, importlib.abc, importlib.machinery, json, os, re, shutil, signal, stat, subprocess, sys, threading, time, types, zlib
import asyncio, getpass, mimetypes          # noqa: F401, E401  they look which PC they are on when they are loaded, and that has to be before the modules below are there
from pathlib import Path

HERE = Path(__file__).resolve().parent
if os.name == "nt": raise ImportError("this is Windows: nothing has to stand in for it")


class NeedsWindows(Exception):
    """Not an OSError: what catches those is there for the things that really go wrong on a PC."""


def where():
    """The line of the program that asked, or of the test when it was that: file:line."""
    f, rows = sys._getframe(2), []
    while f:
        at = f.f_code.co_filename
        if not at.startswith((str(HERE), "<")) and "/lib/python3" not in at: rows.append((at, f"{Path(at).name}:{f.f_lineno}"))
        f = f.f_back
    return next((x for at, x in rows if SRC in at), rows[0][1] if rows else "a part of Python")


def note(kind, what):
    """For lab/elsewhere.py, which counts. One write to the end of a file, so two programs do not mix their lines."""
    at = os.environ.get("ELSEWHERE_SAID") or LOG
    row = (kind, what, where())
    if at and row not in SEEN:
        SEEN.add(row)
        f = os.open(at, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600); os.write(f, (json.dumps(row) + "\n").encode()); os.close(f)


SRC = str(HERE.parent.parent / "src")
LOG, SEEN = os.environ.get("ELSEWHERE_SAID", ""), set()


def needs(what):
    note("needs", what); return NeedsWindows(f"needs Windows: {what}")


faulthandler.register(signal.SIGUSR1, all_threads=False)          # before lab/elsewhere.py ends one that takes too long, it asks where that is


# ---- ctypes: the types as Windows has them, and its libraries ----------------------------------------------
c.c_long, c.c_ulong = c.c_int, c.c_uint          # four bytes there, eight here: every structure would have the wrong size
import ctypes.wintypes as w          # noqa: E402  after the two above, which it is made of

LAST = threading.local()          # each thread's last error


def number(x):
    """What a function is given, as a number."""
    x = getattr(x, "value", x)
    return x if isinstance(x, int) else 0 if x is None else c.cast(x, c.c_void_p).value or 0


def thing(x):
    """What a pointer points at: byref(x), pointer(x), or the array itself."""
    if hasattr(x, "_obj"): return x._obj
    return x.contents if hasattr(x, "contents") else x


def fails(value=0, error=0):
    def f(*a): LAST.error = error; return value
    return f


def window(value=0, but=()):
    """A question about a window, or an order to one. No window is open, so there is none with this number, and Windows says so. but: numbers that mean something else to this one, as all windows do."""
    def f(*a):
        if not a or number(a[0]) in but: return None
        LAST.error = 1400; return value
    return f


def nothing(*a):
    """Windows would call this back for every window there is."""
    return 1


def tick(*a): return int(time.monotonic() * 1000)


HANDLES, COUNT = {}, iter(range(0x100, 1 << 30, 4))          # what this program holds: number -> what it is


def hold(x): n = next(COUNT); HANDLES[n] = x; return n


def held(x, kind):
    """What is behind a handle. One of another kind is not known here, and one that is closed is no good to Windows either."""
    x = HANDLES.get(number(x)); return x if isinstance(x, kind) else None


def let_go(h):
    if number(h) in HANDLES: del HANDLES[number(h)]; return 1
    return fails(0, 6)()


def process(access, inherit, pid):
    """A program that runs, as it runs here."""
    import psutil
    try: return hold(psutil.Process(number(pid)))
    except (psutil.NoSuchProcess, ValueError): return fails(0, 87)()


def image(h, flags, out, size):
    import psutil
    p = held(h, psutil.Process)
    if not p: return None
    try: at = p.exe()
    except psutil.Error: return fails(0, 5)()
    return text(at, out, thing(size)) and 1


def text(s, out, size):
    """Writes it where Windows is asked to, when there is room."""
    if len(s) >= size.value: return fails(0, 122)()
    b = c.create_unicode_buffer(s); c.memmove(out, b, c.sizeof(b)); size.value = len(s); return len(s)


class Token(collections.namedtuple("Token", "pid")): pass


def token(h, access, out):
    import psutil
    if number(h) == 0xFFFFFFFFFFFFFFFF or not held(h, psutil.Process): return None
    thing(out).value = hold(Token(held(h, psutil.Process).pid)); return 1


SID = (c.c_uint32 * 3)(0x101, 0x10000000, 8192)          # S-1-16-8192: somebody's ordinary program, and no administrator's


def about(h, what, out, size, need):
    """Only what rights a program has."""
    if number(what) != 25 or not held(h, Token): return None
    c.cast(out, c.POINTER(c.c_void_p))[0] = c.addressof(SID); return 1


def part(sid, n): return c.cast(c.addressof(SID) + 8 + 4 * number(n), c.POINTER(w.DWORD)) if number(sid) == c.addressof(SID) and number(n) == 0 else None
def parts(sid): return c.cast(c.addressof(SID) + 1, c.POINTER(c.c_ubyte)) if number(sid) == c.addressof(SID) else None
ROOM = threading.Condition()          # one for all events and alarms: who waits, waits for any of them


class Event:
    """One that stays set until it is reset, or that lets one through."""
    due = None
    def __init__(self, stays, on): self.stays, self.on = stays, on
    def ready(self): return self.on
    def take(self): self.on = self.on and self.stays
    def set(self, on=True):
        with ROOM: self.on = on; ROOM.notify_all()
        return 1


class Alarm(Event):
    """A moment on the clock."""
    def ready(self): return self.due is not None and time.time() >= self.due
    def take(self): self.due = self.due if self.stays else None


class Ended:
    """A program, as something to wait for: it is ready when it has ended."""
    due = None
    def __init__(self, p): self.p = p
    def ready(self): return not self.p.is_running() or self.p.status() == "zombie"
    def take(self): pass


def wait_any(things, ms):
    """Which of them came first, or 0x102 when the time is up."""
    end = None if ms & 0xFFFFFFFF == 0xFFFFFFFF else time.monotonic() + (ms & 0xFFFFFFFF) / 1000
    with ROOM:
        while True:
            for n, x in enumerate(things):
                if x.ready(): x.take(); return n
            left = [x for x in (end and end - time.monotonic(), *(x.due and x.due - time.time() for x in things), .02 if any(isinstance(x, Ended) for x in things) else None) if x is not None]
            if end is not None and time.monotonic() >= end: return 0x102
            ROOM.wait(max(.0005, min(left)) if left else None)


def waitable(h):
    import psutil
    x = HANDLES.get(number(h)); return Ended(x) if isinstance(x, psutil.Process) else x if isinstance(x, Event) else None


def wait(h, ms): x = waitable(h); return wait_any([x], number(ms)) if x else None


def those(n, handles):
    if not number(n): return []
    one = getattr(handles, "_obj", None); return [waitable(one if one is not None and not isinstance(one, c.Array) else (one or handles)[i]) for i in range(number(n))]


def wait_many(n, handles, every, ms):
    things = those(n, handles)
    return wait_any(things, number(ms)) if all(things) and not number(every) else None


class Letters(collections.deque):
    """What was sent to one thread: PostThreadMessageW. Nobody else sends any, since there are no windows and nobody presses anything."""
    due = None
    def ready(self): return bool(self)
    def take(self): pass


LETTERS = {}          # by thread; one has a place for them from the first time it looks
def mine(): return LETTERS.setdefault(threading.get_native_id(), Letters())


def post(thread, kind, a, b):
    with ROOM:
        if number(thread) not in LETTERS: return fails(0, 1444)()
        LETTERS[number(thread)].append((number(kind), number(a), number(b))); ROOM.notify_all(); return 1


def fill(m, row): m = thing(m); m.hWnd, (m.message, m.wParam, m.lParam) = None, row; return 1


def peek(m, hwnd, low, high, take):
    if number(hwnd) or number(low) or number(high): return 0 if not mine() else None
    with ROOM: got = mine(); return fill(m, got.popleft() if number(take) & 1 else got[0]) if got else 0


def get(m, hwnd, low, high):
    """Waits for the next one. 0x12, the last, ends it."""
    if number(hwnd) or number(low) or number(high): return None
    box = mine(); wait_any([box], -1)
    with ROOM: row = box.popleft(); fill(m, row); return int(row[0] != 0x12)


def wait_letters(n, handles, ms):
    things = those(n, handles); return wait_any([*things, mine()], number(ms)) if all(x is not None for x in things) else None


def quit_(code):
    with ROOM: mine().append((0x12, number(code), 0)); return 0


def zone(out):
    """Only the one without a summer time, which most machines without a screen are set to."""
    if time.timezone or time.daylight: return None
    z = thing(out); c.memset(c.addressof(z), 0, c.sizeof(z)); names = [f[0] for f in z._fields_ if f[1] is w.WCHAR * 128]
    for f in names: setattr(z, f, "UTC")
    return 0


def alarm(h, due, period, call, more, wake):
    """At a moment (since 1601, in tenths of a microsecond), or after so much time, which is written with a minus. Out of sleep is more than this can do, and 50 is how Windows says that of such a PC."""
    x, at = held(h, Alarm), thing(due).value
    if not x or number(period) or number(call): return None
    with ROOM: x.due = at / 1e7 - 11644473600 if at > 0 else time.time() - at / 1e7; ROOM.notify_all()
    LAST.error = 50 if number(wake) else 0; return 1


def no_alarm(h):
    x = held(h, Alarm)
    if x: x.due = None
    return x and 1


BEGUN = tick()


def idle(out):
    """Nobody has touched it since this program began."""
    x = thing(out); setattr(x, x._fields_[1][0], BEGUN & 0xFFFFFFFF); return 1


US = dict(zip("abcdefghijklmnopqrstuvwxyz0123456789 ", [*range(0x41, 0x5B), *range(0x30, 0x3A), 0x20])) | {"\t": 9, "\r": 13, ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE}
SHIFTED = dict(zip(')!@#$%^&*(:+<_>?~{|}"', "0123456789;=,-./`[\\]'"))
PLACES = {US[x]: n for row, first in (("1234567890-=", 2), ("qwertyuiop[]", 16), ("asdfghjkl;'`", 30), ("\\zxcvbnm,./", 43)) for n, x in enumerate(row, first)} | {9: 15, 13: 28, 0x20: 57, 8: 14, 0x1B: 1, 0x10: 42, 0x11: 29, 0x12: 56, 0x14: 58, 0xA0: 42, 0xA1: 54, 0xA2: 29, 0xA4: 56,
          0x24: 71, 0x26: 72, 0x21: 73, 0x25: 75, 0x27: 77, 0x23: 79, 0x28: 80, 0x22: 81, 0x2D: 82, 0x2E: 83, **{0x70 + n: 59 + n for n in range(10)}, 0x7A: 87, 0x7B: 88}


def key_of(x):
    """On the American keyboard: which key writes it, and 0x100 with Shift. -1 when none does."""
    x = getattr(x, "value", x); x = chr(x) if isinstance(x, int) else x; low = SHIFTED.get(x, x.lower() if x.isascii() else x)
    return US[low] | (0x100 if low != x else 0) if low in US else -1


def place_of(key, how): return PLACES.get(number(key)) if number(how) == 0 else None


def exit_code(h, out):
    """259 while it runs. What it ended with is known to nobody but who started it."""
    import psutil
    x = held(h, psutil.Process)
    if not x or Ended(x).ready(): return None
    thing(out).value = 259; return 1


def split(line, count):
    """A command line, taken apart as Windows does it: the program up to the next quote or space, then its words, where \\" is a quote and "" inside quotes is one too."""
    line = getattr(line, "value", line)
    if not line: return None
    if line[0] == '"': first, _, rest = line[1:].partition('"')
    else: first = re.match(r"[^ \t]*", line)[0]; rest = line[len(first):]
    words, word, inside, n = [first], None, False, 0
    while n < len(rest):
        x = rest[n]
        if x == "\\":
            run = len(rest[n:]) - len(rest[n:].lstrip("\\")); n += run; word = word or ""
            if rest[n:n + 1] == '"':
                word += "\\" * (run // 2)
                if run % 2: word += '"'; n += 1
            else: word += "\\" * run
            continue
        if x == '"':
            word = word or ""
            if inside and rest[n + 1:n + 2] == '"': word += '"'; n += 1
            else: inside = not inside
        elif x in " \t" and not inside:
            if word is not None: words.append(word); word = None
        else: word = (word or "") + x
        n += 1
    if word is not None: words.append(word)
    out = (w.LPWSTR * (len(words) + 1))(*words); thing(count).value = len(words); at = c.cast(out, c.POINTER(w.LPWSTR)); HANDLES[c.addressof(out)] = out; return at


def drive(root):
    """3, a disk of this PC, for a folder that is there. 4, a disk on another one, for what begins as those do."""
    root = str(getattr(root, "value", root) or "\\")
    return 4 if root.startswith("\\\\") else 3 if os.path.isdir(root.replace("\\", "/")) else 1


def event(rights, stays, on, name): return None if name else hold(Event(bool(number(stays)), bool(number(on))))
def clip(name): return 0xC000 + zlib.crc32(str(getattr(name, "value", name)).lower().encode()) % 0x3FFF          # the same number for the same name, in every program


def long_name(at, out, size):
    """There are no short names (PROGRA~1) here, so a path is as long as it gets."""
    at = getattr(at, "value", at)
    if not os.path.exists(at): return fails(0, 2)()
    return len(at) if not number(size) else text(at, out, w.DWORD(number(size)))


# What is known: function: what it gives. None from one of them means: not this case, so it needs Windows.
KNOWN = {
    "user32": {**dict.fromkeys("GetForegroundWindow GetFocus GetActiveWindow GetCapture GetClipboardOwner GetAsyncKeyState GetKeyState FindWindowW FindWindowExW GetLastActivePopup".split(), fails()),
               **dict.fromkeys("IsWindow IsWindowVisible IsIconic IsZoomed IsHungAppWindow IsWindowEnabled IsWindowUnicode GetWindowRect GetClientRect GetClassNameW GetWindowTextW GetWindowTextLengthW GetWindowThreadProcessId GetAncestor GetParent GetWindow "
                               "GetWindowLongW GetWindowLongPtrW GetWindowPlacement GetDpiForWindow GetPropW GetDlgItem GetMenu GetWindowDisplayAffinity GetLayeredWindowAttributes HungWindowFromGhostWindow GhostWindowFromHungWindow "
                               "SetForegroundWindow ShowWindow ShowWindowAsync SetWindowPos MoveWindow DestroyWindow BringWindowToTop SetWindowTextW FlashWindow".split(), window()),
               **dict.fromkeys("PostMessageW SendMessageTimeoutW ScreenToClient ClientToScreen".split(), window(0, (0, 0xFFFF, 0xFFFFFFFFFFFFFFFF))),
               "EnumWindows": nothing, "EnumChildWindows": nothing, "PeekMessageW": peek, "GetMessageW": get, "PostThreadMessageW": post, "PostQuitMessage": quit_, "TranslateMessage": fails(), "DispatchMessageW": fails(), "CloseClipboard": fails(0, 1418),
               "MsgWaitForMultipleObjects": lambda n, h, every, ms, what: None if number(every) else wait_letters(n, h, ms), "MsgWaitForMultipleObjectsEx": lambda n, h, ms, what, how: None if number(how) & 1 else wait_letters(n, h, ms),
               "SetWinEventHook": lambda *a: hold("told of what windows do"), "UnhookWinEvent": let_go, "EnumDisplayMonitors": fails(), "OpenInputDesktop": lambda *a: hold("the desktop"), "CloseDesktop": let_go, "GetGUIThreadInfo": fails(0, 87), "GetSystemMetrics": fails(), "GetCursorPos": fails(0, 5), "GetPhysicalCursorPos": fails(0, 5), "GetLastInputInfo": idle, "OpenClipboard": fails(0, 5),
               "SetProcessDpiAwarenessContext": fails(0, 5), "SetProcessDPIAware": fails(), "VkKeyScanW": key_of, "MapVirtualKeyW": place_of, "RegisterClipboardFormatW": clip},
    "advapi32": {"OpenProcessToken": token, "GetTokenInformation": about, "GetSidSubAuthority": part, "GetSidSubAuthorityCount": parts}, "shell32": {"IsUserAnAdmin": fails(), "CommandLineToArgvW": split},
    "kernel32": {"GetTickCount": lambda *a: tick() & 0xFFFFFFFF, "GetTickCount64": tick, "GetCurrentThreadId": lambda *a: threading.get_native_id(), "GetCurrentProcessId": lambda *a: os.getpid(), "GetLastError": lambda *a: getattr(LAST, "error", 0),
                 "SetLastError": lambda n: setattr(LAST, "error", number(n)) or 0, "Sleep": lambda ms: time.sleep(number(ms) / 1000) or 0, **dict.fromkeys("FreeConsole AttachConsole GetConsoleProcessList GetConsoleWindow".split(), fails(0, 6)), "OpenProcess": process, "CloseHandle": let_go, "GetLongPathNameW": long_name, "QueryFullProcessImageNameW": image, "WaitForSingleObject": wait, "WaitForMultipleObjects": wait_many, "CreateWaitableTimerW": lambda rights, stays, name: None if name else hold(Alarm(bool(number(stays)), False)), "SetWaitableTimer": alarm, "CancelWaitableTimer": no_alarm, "GetDriveTypeW": drive, "GetDynamicTimeZoneInformation": zone, "LocalFree": lambda h: 0 if let_go(h) else None, "GetCurrentThread": lambda: -2, "SetThreadPriority": fails(0, 5), "SetThreadExecutionState": fails(), "GetExitCodeProcess": exit_code, "CreateEventW": event,
                 "SetEvent": lambda h: held(h, Event) and held(h, Event).set(), "ResetEvent": lambda h: held(h, Event) and held(h, Event).set(False)},
    "dwmapi": {"DwmGetWindowAttribute": window(-2147024890)}, "shcore": {"SetProcessDpiAwareness": fails(-2147024891)}, "ole32": {"CoInitialize": fails(), "CoInitializeEx": fails(), "CoUninitialize": fails()},
}
PLAIN = {"GetTickCount", "GetTickCount64", "GetCurrentThreadId", "GetCurrentProcessId", "GetLastError", "SetLastError", "Sleep", "OpenProcess", "CloseHandle", "QueryFullProcessImageNameW", "WaitForSingleObject", "WaitForMultipleObjects", "CreateWaitableTimerW", "SetWaitableTimer", "CancelWaitableTimer", "CreateEventW", "SetEvent", "ResetEvent", "OpenProcessToken", "GetTokenInformation", "GetSidSubAuthority", "GetSidSubAuthorityCount", "RegisterClipboardFormatW"}          # the same everywhere: not worth a line
SYSTEM = set("user32 kernel32 gdi32 dwmapi shell32 advapi32 ole32 oleaut32 oleacc shcore shlwapi version wintrust crypt32 comdlg32 comctl32 iphlpapi userenv wtsapi32 psapi ntdll msftedit winmm uxtheme bcrypt winhttp powrprof propsys".split())


class Function:
    """One function of one of Windows' libraries. Its types can be set, as with a real one."""
    def __init__(self, library, name): self._library, self.__name__, self.argtypes, self.restype, self.errcheck = library, name, None, library._kind, None
    def __repr__(self): return f"<{self._library._name}.{self.__name__}, which needs Windows>"

    def __call__(self, *a):
        full = f"{self._library._name}.{self.__name__}"
        if self.argtypes is not None:
            if len(a) < len(self.argtypes): raise TypeError(f"this function takes at least {len(self.argtypes)} arguments ({len(a)} given)")
            for n, (t, x) in enumerate(zip(self.argtypes, a), 1):
                try: t.from_param(x)
                except (TypeError, ValueError) as e: raise c.ArgumentError(f"argument {n}: {type(e).__name__}: {e}") from None
        known = KNOWN.get(self._library._name, {}).get(self.__name__); out = known(*a) if known else None
        if out is None: raise needs(full)
        if self.__name__ not in PLAIN: note("told", full)
        r = self.restype
        if r is None: return None
        if r is HRESULT:
            if out < 0: raise c.WinError(out)
            return out
        if isinstance(out, c._Pointer): return out
        out = r(out).value if isinstance(r, type) and issubclass(r, c._SimpleCData) else r(out)
        return self.errcheck(out, self, a) if self.errcheck else out


class HRESULT(c.c_int): _type_ = "i"


class Library:
    _kind = c.c_int

    def __init__(self, name, *a, **k):
        name = re.sub(r"\.(dll|drv)$", "", re.split(r"[\\/]", str(name))[-1].lower())
        if name not in SYSTEM: raise needs(f"the library {name}.dll")
        self._name, self._handle = name, 0

    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        f = Function(self, name); setattr(self, name, f); return f
    __getitem__ = __getattr__


class OleLibrary(Library): _kind = HRESULT


class Loader:
    def __init__(self, kind): self._kind = kind
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        x = self._kind(name); setattr(self, name, x); return x
    LoadLibrary = lambda self, name: self._kind(name)


class COMError(Exception):
    def __init__(self, hresult=0, text=None, details=None): super().__init__(hresult, text, details); self.hresult, self.text, self.details = hresult, text, details


MESSAGES = {0: "The operation completed successfully.", 2: "The system cannot find the file specified.", 5: "Access is denied.", 6: "The handle is invalid.", 1400: "Invalid window handle."}


def said(code=None): code = getattr(LAST, "error", 0) if code is None else code; return MESSAGES.get(code, f"Windows error {code}")


def oserror(code=None, descr=None):
    code = getattr(LAST, "error", 0) if code is None else code; e = OSError({2: 2, 3: 2, 5: 13, 32: 13, 33: 13, 183: 17}.get(code, 22), descr or said(code)); e.winerror = code; return e


def last(code=None):
    was = getattr(LAST, "error", 0)
    if code is not None: LAST.error = code
    return was


class Clock:
    """What Windows' library for C is asked for here: another time zone."""
    def __init__(self, name): self._name = name
    def _putenv(self, row): name, _, x = row.decode().partition("="); os.environ.update({name: x}) if x else os.environ.pop(name, None); return 0
    def _tzset(self): time.tzset()

    def __getattr__(self, name):
        if name in ("__class__", "__dict__"): raise AttributeError(name)
        raise needs(f"{self._name}.{name}")


class CDLL(c.CDLL):
    def __new__(cls, name=None, *a, **k): return Clock(name) if str(name).lower().removesuffix(".dll") in ("ucrtbase", "msvcrt") else super().__new__(cls)


class PyDLL(c.PyDLL):
    """page.py loads the same PostMessageW this way so the GIL stays held. Leave Python's own libraries alone."""
    def __new__(cls, name=None, *a, **k):
        if str(name).lower().removesuffix(".dll") == "user32":
            return Library(name)
        return super().__new__(cls)


c.PyDLL = PyDLL
c.CDLL = CDLL
import _ctypes          # noqa: E402
c.WinDLL, c.OleDLL, c.windll, c.oledll = Library, OleLibrary, Loader(Library), Loader(OleLibrary)
c.HRESULT, c.WinError, c.FormatError, c.GetLastError, c.get_last_error, c.set_last_error = HRESULT, oserror, said, last, last, last
c.COMError = _ctypes.COMError = COMError


@functools.cache
def WINFUNCTYPE(back, *takes, use_last_error=False, use_errno=False):
    """The kind of a function: for one of ours that Windows would call, and KIND(("Name", library)) for one of its own."""
    class Kind(c.CFUNCTYPE(back, *takes)):
        _flags_, _restype_, _argtypes_ = 1, back, takes

        def __new__(cls, *a):
            if not a or not isinstance(a[0], tuple): return super().__new__(cls, *a)
            f = Function(a[0][1], a[0][0]); f.restype, f.argtypes = back, takes; return f
    return Kind


c.WINFUNCTYPE = WINFUNCTYPE


# ---- the parts of Python that only Windows has -------------------------------------------------------------
def only(what):
    def f(*a, **k): raise needs(what)
    f.__name__ = what.split(".")[-1]; return f


class Stat:
    """What Python says about a file, with the two things that it says only on Windows. A file is what it is here: nothing is hidden, and nothing is only in the cloud."""
    def __init__(self, was): self._was = was
    def __getattr__(self, name): return getattr(self._was, name)
    def __getitem__(self, n): return self._was[n]
    def __iter__(self): return iter(self._was)
    def __len__(self): return len(self._was)
    def __eq__(self, other): return self._was == getattr(other, "_was", other)
    def __repr__(self): return repr(self._was)
    __hash__ = None
    st_file_attributes = property(lambda s: stat.S_ISDIR(s.st_mode) and 0x10 or 0x20 | (0x400 if stat.S_ISLNK(s.st_mode) else 0) | (not s.st_mode & 0o222))
    st_reparse_tag = property(lambda s: 0xA000000C if stat.S_ISLNK(s.st_mode) else 0)


def seen(f):
    new = functools.wraps(f)(lambda *a, **k: Stat(f(*a, **k)))
    for x in (os.supports_dir_fd, os.supports_fd, os.supports_follow_symlinks): f in x and x.add(new)
    return new


os.stat, os.lstat, os.fstat = seen(os.stat), seen(os.lstat), seen(os.fstat)
class Entry:
    """One thing in a folder, whose stat() is as above."""
    def __init__(self, was): self._was = was
    def __getattr__(self, name): return getattr(self._was, name)
    def __fspath__(self): return self._was.path
    def __repr__(self): return repr(self._was)
    def stat(self, *, follow_symlinks=True): return Stat(self._was.stat(follow_symlinks=follow_symlinks))


class Folder:
    def __init__(self, was): self._was = was
    def __iter__(self): return self
    def __next__(self): return Entry(next(self._was))
    def __enter__(self): return self
    def __exit__(self, *_): self.close()
    def close(self): self._was.close()


_scandir = os.scandir


def scandir(path="."):
    """Python's own modules get what they always do."""
    return Folder(_scandir(path)) if str(HERE.parent.parent) in sys._getframe(1).f_code.co_filename else _scandir(path)


if _scandir in os.supports_fd: os.supports_fd.add(scandir)
os.scandir = scandir
os.startfile, os.add_dll_directory = only("os.startfile"), only("os.add_dll_directory")
sys.getwindowsversion = only("sys.getwindowsversion")
os.O_BINARY = os.O_NOINHERIT = 0
signal.CTRL_C_EVENT, signal.CTRL_BREAK_EVENT, signal.SIGBREAK = 0, 1, 21


import urllib.request          # noqa: E402
for x in ast.walk(ast.parse(Path(urllib.request.__file__).read_text("utf-8"))):          # which proxy is set in Windows: Python has the code for it here as well, and leaves it out
    if isinstance(x, ast.FunctionDef) and x.name in ("getproxies_registry", "proxy_bypass_registry"): exec(compile(ast.Module([x], []), urllib.request.__file__, "exec"), vars(urllib.request))
HOME = Path(os.environ.get("ELSEWHERE_HOME") or os.environ.get("TEMP") or "/tmp")
for name, at in dict(USERPROFILE="", APPDATA="AppData/Roaming", LOCALAPPDATA="AppData/Local", ProgramData="ProgramData", ProgramFiles="Program Files", PUBLIC="Public").items(): os.environ.setdefault(name, str(HOME / at))
os.environ.setdefault("ProgramFiles(x86)", str(HOME / "Program Files (x86)")); os.environ.setdefault("SystemDrive", "C:"); os.environ.setdefault("SystemRoot", "C:\\Windows"); os.environ.setdefault("windir", "C:\\Windows"); os.environ.setdefault("USERNAME", "somebody"); os.environ.setdefault("COMPUTERNAME", "ELSEWHERE"); os.environ.setdefault("PATHEXT", ".COM;.EXE;.BAT;.CMD")


class STARTUPINFO:
    def __init__(self, *, dwFlags=0, hStdInput=None, hStdOutput=None, hStdError=None, wShowWindow=0, lpAttributeList=None): self.dwFlags, self.hStdInput, self.hStdOutput, self.hStdError, self.wShowWindow, self.lpAttributeList = dwFlags, hStdInput, hStdOutput, hStdError, wShowWindow, lpAttributeList or {}


subprocess.STARTUPINFO = STARTUPINFO
for name, n in dict(CREATE_NEW_CONSOLE=0x10, CREATE_NEW_PROCESS_GROUP=0x200, CREATE_NO_WINDOW=0x08000000, DETACHED_PROCESS=8, CREATE_BREAKAWAY_FROM_JOB=0x01000000, STARTF_USESHOWWINDOW=1, STARTF_USESTDHANDLES=0x100, SW_HIDE=0,
                    BELOW_NORMAL_PRIORITY_CLASS=0x4000, IDLE_PRIORITY_CLASS=0x40, ABOVE_NORMAL_PRIORITY_CLASS=0x8000, HIGH_PRIORITY_CLASS=0x80, NORMAL_PRIORITY_CLASS=0x20).items(): setattr(subprocess, name, n)
SUSPENDED = 4 | 0x00080000 | 3          # not started yet, or with more than is known here, or as a debugger: leaving that out would be something else
PROGRAMS = set("powershell pwsh cmd reg schtasks tasklist explorer winget wsl where icacls attrib sc net netsh rundll32 regsvr32 msiexec wmic notepad calc mspaint conhost cscript wscript start robocopy taskkill curl.exe clip whoami.exe shutdown.exe ipconfig".split())
own = lambda x: re.sub(r"\.exe$", "", re.split(r"[\\/]", str(x))[-1].lower())


class Popen(subprocess.Popen):
    """Starts programs as before. What only Windows takes is left out, and a Python that it starts gets this file too."""
    def __init__(self, args, *a, creationflags=0, startupinfo=None, env=None, **k):
        if creationflags & SUSPENDED or getattr(startupinfo, "lpAttributeList", None): raise needs(f"subprocess.Popen with creationflags {creationflags:#x}")
        if isinstance(args, (str, bytes, os.PathLike)) and (k.get("shell") or " " in str(args)): raise needs(f"a command line for Windows to take apart: {str(args)[:60]}")
        args = [args] if isinstance(args, (str, bytes, os.PathLike)) else [os.fspath(x) for x in args]; program = own(args[0]); there = Path(args[0]).is_file()
        if program == "taskkill": args = [sys.executable, str(HERE / "taskkill.py"), *args[1:]]
        elif (program in PROGRAMS and not (there and "\\" not in args[0] and os.access(args[0], os.X_OK))) or str(args[0]).lower().endswith((".cmd", ".bat", ".ps1")): raise needs(f"the program {program}")
        elif str(args[0]).lower().endswith(".exe") and not there: note("perhaps", f"the program {program}.exe")          # not there on Windows either, or only here: the test knows
        if re.fullmatch(r"python[\d.]*w?", program):
            if env is not None: env = {**env, "PYTHONPATH": os.pathsep.join(dict.fromkeys([str(HERE), *filter(None, env.get("PYTHONPATH", "").split(os.pathsep))])), "ELSEWHERE_SAID": env.get("ELSEWHERE_SAID") or LOG, "ELSEWHERE_HOME": env.get("ELSEWHERE_HOME") or str(HOME)}
            args = alone(args)
        super().__init__(args, *a, env=env, **k)


def alone(args):
    """A Python that is told not to look around (-I, -S, -E) does not find this file by itself, so it is given to it."""
    n, out = 1, False
    while n < len(args) and re.fullmatch(r"-[A-Za-z]+", args[n]) and args[n] not in ("-c", "-m"):
        out |= bool(set("ISE") & set(args[n])); n += 2 if args[n] in ("-X", "-W") else 1
    if not out or n >= len(args): return args
    if args[n] == "-c": return [*args[:n], "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import windows; sys.path.remove({str(HERE)!r}); sys.path.append({str(HERE)!r})\n{args[n + 1]}", *args[n + 2:]]
    return [*args[:n], str(HERE / "child.py"), *args[n:]]


subprocess.Popen = Popen
_which = shutil.which


@functools.wraps(_which)
def which(cmd, *a, **k):
    got = _which(cmd, *a, **k)
    if own(cmd) in PROGRAMS: raise needs(f"the program {own(cmd)}")
    return got


shutil.which = which


_splitdrive = os.path.splitdrive


def splitdrive(p):
    """Linux' paths have no letter, and "" is the truth about them. When a test fails after the program asked for one, that is likely why, so it is written down."""
    if SRC in sys._getframe(1).f_code.co_filename: note("perhaps", "the drive a path is on")
    return _splitdrive(p)


os.path.splitdrive = splitdrive


# ---- its modules -------------------------------------------------------------------------------------------
class Absent:
    """Something from a package that is only for Windows. It may be imported and handed around, and not used."""
    def __init__(self, name): self.__dict__["_name"] = name
    def __call__(self, *a, **k): raise needs(self._name)
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Absent(f"{self._name}.{name}")
    def __repr__(self): return f"<{self._name}, which needs Windows>"
    def _no(self, *a): raise needs(self._name)
    __int__ = __index__ = __bool__ = __iter__ = __len__ = __eq__ = __or__ = __ror__ = __and__ = __rand__ = __getitem__ = _no
    __hash__ = object.__hash__


class Module(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        x = Absent(f"{self.__name__}.{name}"); setattr(self, name, x); return x


ONLY = {"win32api", "win32con", "win32gui", "win32file", "win32job", "win32security", "win32print", "win32process", "win32service", "win32evtlog", "win32event", "win32pipe", "win32clipboard", "win32com", "winerror", "pythoncom", "pycaw", "winrt", "winsound", "uiautomation"}


def open_file(name, access, share, rights, how, flags, like):
    """Only a folder that is to be watched, and Windows has disks as well on which that is not possible."""
    if not flags & 0x02000000 or not os.path.isdir(name): raise needs("win32file.CreateFile")
    import pywintypes; note("perhaps", "win32file.ReadDirectoryChangesW"); raise pywintypes.error(50, "CreateFile", "The request is not supported.")


class NoSound:
    """A PC without a loudspeaker or a microphone: what Windows says when it is asked for either."""
    def _none(*a, **k): note("told", "pycaw: no loudspeaker"); raise COMError(-2147023728, "Element not found.", (None, None, None, 0, None))
    GetSpeakers = GetMicrophone = GetAllSessions = staticmethod(_none)


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """The packages for Windows that have no file of their own beside this one."""
    def find_spec(self, name, path=None, target=None): return importlib.machinery.ModuleSpec(name, self, is_package=True) if name.split(".")[0] in ONLY else None
    def create_module(self, spec): return Module(spec.name)
    def exec_module(self, module):
        if module.__name__ == "pythoncom": import pywintypes; module.com_error, module.CoInitialize, module.CoInitializeEx, module.CoUninitialize = pywintypes.com_error, fails(None), fails(None), fails(None)
        if module.__name__ in ("pycaw.pycaw", "pycaw.utils"): module.AudioUtilities = NoSound
        if module.__name__ == "win32file": module.CreateFile = open_file
        if module.__name__ in ("win32file", "win32job", "win32gui", "win32api", "win32service", "win32print", "win32security"): import pywintypes; module.error = pywintypes.error


codecs.register(lambda name: codecs.lookup("cp1252") if name == "mbcs" else None)          # what Windows calls its own alphabet, on a western PC; GetACP says so too
sys.path.append(str(HERE / "modules")); sys.meta_path.append(Finder())
