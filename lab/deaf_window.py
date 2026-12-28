"""Practice windows that are deaf in one way each. What they heard they write to a file, and paint it.

    python lab/deaf_window.py KIND FILE        a window of our own: down char told focus front state
                                               made with somebody else's tools, where this PC has them: tk qt sdl glfw

    down    takes a key being pressed, no letter               char    takes letters, no key
    told    only listens after Windows told it "you are the active one" (as Qt and many games do)
    focus   asks Windows whether the cursor is in it           front   asks whether it is the window in front
    state   never reads its mail: asks which keys are down. Its file is Python's, which does not tell. lab/deaf_own.cs has the same with a file that does

A hidden desktop has no keyboard, no mouse and no window in front. So front and state also take a message of their own (REAL) for what the hardware would say;
only lab/deaf_test.py's stand-in for "to the front" sends that.
"""
import ctypes as c, json, os, sys, time
from ctypes import wintypes as w
from pathlib import Path
u = c.WinDLL("user32"); u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]; u.GetForegroundWindow.restype = u.GetFocus.restype = u.GetActiveWindow.restype = w.HWND
REAL = u.RegisterWindowMessageW("TerpPilotLabHardware")          # a: the key, or 1000 + a mouse message, or 999 for "in front"; b: down or up
NAMES = {38: "up", 13: "enter", 116: "f5", 8: "backspace"}
QT = [Path(os.environ.get("ProgramFiles", ""), "obs-studio/bin/64bit")]
SDL = [*Path(os.environ.get("ProgramFiles", ""), "Blender Foundation").glob("Blender */blender.shared/SDL2.dll")]
GLFW = [Path(os.environ.get("GLFW_DLL", "glfw3.dll"))]
S = dict(up=0, chord=0, text="", click=0, hwnd=0, came=0)        # came: how often it became the active window


def note(**more):
    S.update(more); new = FILE.with_suffix(".new"); new.write_text(json.dumps(S), "utf-8")
    for _ in range(50):
        try: return new.replace(FILE)
        except OSError: time.sleep(.004)        # the test reads it just now


def heard(key, ctrl=False):
    """A key went down, by its number."""
    if ctrl: return key == 83 and note(chord=S["chord"] + 1)
    if key == 38: note(up=S["up"] + 1)
    elif 48 <= key <= 90 or key == 32: note(text=S["text"] + chr(key).lower())


def own(kind):
    import win32con as k, win32gui as g
    on, down, front = [False], set(), [False]
    listens = dict(told=lambda h: on[0], focus=lambda h: u.GetFocus() == h, front=lambda h: front[0], state=lambda h: front[0]).get(kind, lambda h: True)
    hard = kind == "state"

    def key(h, m, a, b):
        if kind != "char" and not hard and listens(h) and not (kind == "down" and b >> 31 & 1): heard(a, u.GetKeyState(17) & 0x8000); g.InvalidateRect(h, None, True)
        return 0
    def letter(h, m, a, b):
        if kind == "char":
            if a == 19: note(chord=S["chord"] + 1)
            elif a >= 32: note(text=S["text"] + chr(a))
            g.InvalidateRect(h, None, True)
        return 0
    def click(h, m, a, b):
        if not hard and listens(h): note(click=S["click"] + 1); g.InvalidateRect(h, None, True)
        return 0
    def real(h, m, a, b):
        if a == 999: front[0] = bool(b)
        elif b and hard and a not in down and listens(h):
            if a >= 1000: a == 1000 + 0x201 and note(click=S["click"] + 1)
            else: heard(a, 17 in down)
            g.InvalidateRect(h, None, True)
        (down.add if b else down.discard)(a); return 0
    def active(h, m, a, b): on[0] = bool(a & 0xFFFF); S["came"] += on[0]; return u.DefWindowProcW(h, m, a, b)
    def cursor(h, m, a, b): on[0] = m == k.WM_SETFOCUS; return 0
    def paint(h, *_):
        dc, ps = g.BeginPaint(h); g.DrawText(dc, f"up {S['up']}   saved {S['chord']}   pressed {S['click']}   {S['text'][-40:]}", -1, (20, 20, 460, 80), 0); g.EndPaint(h, ps); return 0
    cl = g.WNDCLASS(); cl.lpszClassName, cl.hbrBackground = "Deaf" + kind.capitalize(), 6
    cl.lpfnWndProc = {k.WM_KEYDOWN: key, k.WM_CHAR: letter, k.WM_LBUTTONDOWN: click, REAL: real, k.WM_ACTIVATE: active, k.WM_SETFOCUS: cursor, k.WM_KILLFOCUS: cursor, k.WM_PAINT: paint, k.WM_DESTROY: lambda *a: g.PostQuitMessage(0) or 0}
    h = g.CreateWindow(g.RegisterClass(cl), "Deaf " + kind, k.WS_OVERLAPPEDWINDOW, 100, 100, 520, 200, 0, 0, 0, None); g.ShowWindow(h, 4); g.UpdateWindow(h); note(hwnd=h); g.PumpMessages()


def tk():
    import tkinter
    r = tkinter.Tk(); r.title("Deaf tk"); r.geometry("500x200+100+100"); e = tkinter.Entry(r); e.pack(); b = tkinter.Button(r, text="Press", command=lambda: note(click=S["click"] + 1)); b.pack(); e.focus_force()
    r.bind("<Up>", lambda _: note(up=S["up"] + 1)); r.bind("<Control-s>", lambda _: note(chord=S["chord"] + 1)); e.bind("<KeyRelease>", lambda _: note(text=e.get()))
    r.after(400, lambda: note(hwnd=int(r.frame(), 16), spot=[b.winfo_rootx() + 15, b.winfo_rooty() + 10])); r.mainloop()


def qt(folder):
    """Qt itself, by its bare C++ names: a window with a number box, a text box, a button and a shortcut."""
    os.add_dll_directory(str(folder)); os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(next(p for p in (folder / "platforms", folder) if (p / "qwindows.dll").exists()))
    core, gui, wid = (c.WinDLL(str(folder / f"Qt6{x}.dll")) for x in ("Core", "Gui", "Widgets")); P = c.c_void_p; keep = []
    class Text(c.Structure): _fields_ = [("d", P), ("at", P), ("n", c.c_ssize_t)]
    def f(lib, name, *types, back=None): x = getattr(lib, name); x.argtypes, x.restype = types, back; return x
    def text(s): b = c.create_unicode_buffer(s); t = Text(None, c.cast(b, P), len(s)); keep.append((b, t)); return c.byref(t)
    def new(lib, name, *a, types=()): m = c.create_string_buffer(4096); keep.append(m); f(lib, name, P, *types, back=P)(m, *a); return c.addressof(m)
    argc, argv = c.c_int(1), (c.c_char_p * 2)(b"deaf", None); keep += [argc, argv]
    new(wid, "??0QApplication@@QEAA@AEAHPEAPEADH@Z", c.byref(argc), argv, 0x060000, types=(P, P, c.c_int))
    top = new(wid, "??0QMainWindow@@QEAA@PEAVQWidget@@V?$QFlags@W4WindowType@Qt@@@@@Z", None, 0, types=(P, c.c_int))
    number = new(wid, "??0QSpinBox@@QEAA@PEAVQWidget@@@Z", top, types=(P,)); line = new(wid, "??0QLineEdit@@QEAA@PEAVQWidget@@@Z", top, types=(P,))
    button = new(wid, "??0QPushButton@@QEAA@AEBVQString@@PEAVQWidget@@@Z", text("Press"), top, types=(P, P))
    place = f(wid, "?setGeometry@QWidget@@QEAAXAEBVQRect@@@Z", P, P); box = lambda *r: c.byref((c.c_int * 4)(r[0], r[1], r[0] + r[2] - 1, r[1] + r[3] - 1))
    f(wid, "?setMaximum@QSpinBox@@QEAAXH@Z", P, c.c_int)(number, 9999); f(wid, "?setCheckable@QAbstractButton@@QEAAX_N@Z", P, c.c_bool)(button, True)
    f(wid, "?setWindowTitle@QWidget@@QEAAXAEBVQString@@@Z", P, P)(top, text("Deaf qt"))
    keys = c.create_string_buffer(64); f(gui, "??0QKeySequence@@QEAA@AEBVQString@@W4SequenceFormat@0@@Z", P, P, c.c_int, back=P)(keys, text("Ctrl+S"), 1)
    save = f(wid, "?addAction@QWidget@@QEAAPEAVQAction@@AEBVQString@@AEBVQKeySequence@@@Z", P, P, P, back=P)(top, text("Save"), keys); f(gui, "?setCheckable@QAction@@QEAAX_N@Z", P, c.c_bool)(save, True)
    for x, *r in ((top, 100, 100, 500, 200), (number, 20, 20, 120, 30), (line, 160, 20, 200, 30), (button, 20, 80, 120, 40)): place(x, box(*r))
    f(wid, "?show@QWidget@@QEAAXXZ", P)(top); go = f(core, "?processEvents@QCoreApplication@@SAXV?$QFlags@W4ProcessEventsFlag@QEventLoop@@@@@Z", c.c_int)
    f(wid, "?setFocus@QWidget@@QEAAXXZ", P)(number)
    value, on, saved = f(wid, "?value@QSpinBox@@QEBAHXZ", P, back=c.c_int), f(wid, "?isChecked@QAbstractButton@@QEBA_NXZ", P, back=c.c_bool), f(gui, "?isChecked@QAction@@QEBA_NXZ", P, back=c.c_bool)
    hwnd, was, focus = f(wid, "?winId@QWidget@@QEBA_KXZ", P, back=c.c_size_t)(top), [0, False, False], f(wid, "?setFocus@QWidget@@QEAAXXZ", P); written = f(wid, "?text@QLineEdit@@QEBA?AVQString@@XZ", P, P, back=P)
    size = u.GetDpiForWindow(w.HWND(hwnd)) / 96; at = w.POINT(round(80 * size), round(100 * size)); u.ClientToScreen(w.HWND(hwnd), c.byref(at)); note(hwnd=hwnd, spot=[at.x, at.y])
    while u.IsWindow(w.HWND(hwnd)):
        go(0); got = Text(); written(line, c.byref(got)); now = [value(number), saved(save), on(button)]; said = c.wstring_at(got.at, got.n) if got.n else ""
        if now != was or said != S["text"]: note(up=now[0], chord=S["chord"] + (now[1] != was[1]), click=S["click"] + (now[2] != was[2]), text=said); was = now
        for x, part in ((".line", line), (".number", number)):         # the test wants to type here now
            if Path(str(FILE) + x).exists(): Path(str(FILE) + x).unlink(); focus(part)
        time.sleep(.002)


def sdl(file):
    os.environ["SDL_VIDEO_HIGHDPI_DISABLED"] = "1"; s = c.WinDLL(str(file)); s.SDL_CreateWindow.restype = c.c_void_p; s.SDL_Init(0x20); s.SDL_StartTextInput()
    s.SDL_CreateWindow.argtypes = [c.c_char_p] + [c.c_int] * 4 + [c.c_uint]; s.SDL_CreateWindow(b"Deaf sdl", 100, 100, 500, 200, 4); e, hwnd = c.create_string_buffer(256), 0
    while True:
        s.SDL_PumpEvents(); hwnd or note(hwnd=(hwnd := u.FindWindowW("SDL_app", "Deaf sdl") or 0))
        while s.SDL_PollEvent(e):
            what, n = int.from_bytes(e.raw[:4], "little"), lambda at, size=4: int.from_bytes(e.raw[at:at + size], "little")
            if what == 0x300: sym, mod = n(20), n(24, 2); (sym == 0x40000052 and note(up=S["up"] + 1)) or (sym == 115 and mod & 0xC0 and note(chord=S["chord"] + 1))
            if what == 0x303: note(text=S["text"] + e.raw[12:44].split(b"\0")[0].decode())
            if what == 0x401: note(click=S["click"] + 1)
        time.sleep(.002)


def glfw(file):
    f = c.CDLL(str(file)); f.glfwCreateWindow.restype = c.c_void_p; f.glfwInit(); win = c.c_void_p(f.glfwCreateWindow(500, 200, b"Deaf glfw", None, None)); f.glfwSetWindowPos(win, 100, 100)
    K, C, M = (c.CFUNCTYPE(None, c.c_void_p, *[c.c_int] * n) for n in (4, 1, 3)); f.glfwGetWin32Window.restype = c.c_void_p
    a = K(lambda _, key, scan, did, mods: did == 1 and (key == 265 and note(up=S["up"] + 1) or key == 83 and mods & 2 and note(chord=S["chord"] + 1)) and None or None)
    b = C(lambda _, ch: note(text=S["text"] + chr(ch))); d = M(lambda _, button, did, mods: note(click=S["click"] + 1) if did == 1 else None)
    f.glfwSetKeyCallback(win, a); f.glfwSetCharCallback(win, b); f.glfwSetMouseButtonCallback(win, d); note(hwnd=f.glfwGetWin32Window(win))
    while not f.glfwWindowShouldClose(win): f.glfwPollEvents(); time.sleep(.002)


if __name__ == "__main__":
    KIND, FILE = sys.argv[1], Path(sys.argv[2]); there = dict(qt=QT, sdl=SDL, glfw=GLFW).get(KIND)
    if there is not None:
        hit = next((p for p in there if p.exists()), None)
        if not hit: sys.exit(f"{KIND} is not on this PC")
        dict(qt=qt, sdl=sdl, glfw=glfw)[KIND](hit)
    elif KIND == "tk": tk()
    else: own(KIND)
