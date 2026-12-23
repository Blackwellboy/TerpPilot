"""The rest of Windows: where windows sit, the clipboard, his files, pictures of the screen, recording, sound per app, the state of the PC, power.

Direct Windows calls, each read back. What touches hardware or the shared clipboard sits in a small class of its own (Clip, Sound, Power),
so a test can put a stand-in there and never change anything he would notice.
"""
import collections
import ctypes as c
import datetime as dt
import io
import itertools
import os
import re
import shutil
import struct
import threading
import time
import uuid
import winreg
from ctypes import wintypes as w
from pathlib import Path

import native
import page                                 # sets up COM and the accessibility client the same way everywhere
import pc
import reflex
import soundalike
from pc import Declined, Trouble

# handles of its own, so the types set here change nothing for the other parts
u, k, g, dwm, shell = c.WinDLL("user32"), c.WinDLL("kernel32"), c.WinDLL("gdi32"), c.WinDLL("dwmapi"), c.WinDLL("shell32")
H, I, P = w.HWND, c.c_int, c.c_void_p
for f, args, back in ((k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t), (k.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], P), (k.CloseHandle, [P], w.BOOL),
                      (k.TerminateProcess, [P, w.UINT], w.BOOL), (k.CancelIoEx, [P, P], w.BOOL), (k.QueryFullProcessImageNameW, [P, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)], w.BOOL),
                      (u.OpenClipboard, [H], w.BOOL), (u.SetClipboardData, [w.UINT, P], P), (u.GetClipboardData, [w.UINT], P), (u.AddClipboardFormatListener, [H], w.BOOL), (u.PostThreadMessageW, [w.DWORD, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
                      (u.SendMessageTimeoutW, [H, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, P], w.LPARAM), (u.EnumChildWindows, [H, native.PROC, w.LPARAM], w.BOOL),
                      (u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, I, I, I, I, H, P, P, P], H), (u.SetWindowPos, [H, H, I, I, I, I, w.UINT], w.BOOL), (u.ShowWindowAsync, [H, I], w.BOOL), (u.IsIconic, [H], w.BOOL),
                      (u.IsZoomed, [H], w.BOOL), (u.IsWindow, [H], w.BOOL), (u.GetWindowRect, [H, P], w.BOOL), (u.GetWindowThreadProcessId, [H, P], w.DWORD), (u.GetForegroundWindow, [], H), (u.IsWindowVisible, [H], w.BOOL), (u.IsHungAppWindow, [H], w.BOOL), (u.GetWindowTextW, [H, w.LPWSTR, I], I), (u.GetWindowLongW, [H, I], w.LONG), (u.GetDC, [H], P), (u.ReleaseDC, [H, P], I),
                      (u.PrintWindow, [H, P, w.UINT], w.BOOL), (u.DefWindowProcW, [H, w.UINT, w.WPARAM, w.LPARAM], c.c_ssize_t), (g.CreateCompatibleDC, [P], P), (g.CreateDIBSection, [P, P, w.UINT, c.POINTER(P), P, w.DWORD], P),
                      (g.SelectObject, [P, P], P), (g.BitBlt, [P, I, I, I, I, P, I, I, w.DWORD], w.BOOL), (g.DeleteObject, [P], w.BOOL), (g.DeleteDC, [P], w.BOOL), (dwm.DwmGetWindowAttribute, [H, w.DWORD, P, w.DWORD], c.c_long)):
    f.argtypes, f.restype = args, back

# Parts of a screen, as left, top, right, bottom from 0 to 1.
SPOTS = {"left": (0, 0, .5, 1), "right": (.5, 0, 1, 1), "top": (0, 0, 1, .5), "bottom": (0, .5, 1, 1), "top left": (0, 0, .5, .5), "top right": (.5, 0, 1, .5), "bottom left": (0, .5, .5, 1), "bottom right": (.5, .5, 1, 1),
         "left third": (0, 0, 1 / 3, 1), "middle third": (1 / 3, 0, 2 / 3, 1), "right third": (2 / 3, 0, 1, 1), "left two thirds": (0, 0, 2 / 3, 1), "right two thirds": (1 / 3, 0, 1, 1), "centre": None}
SPOT = {"center": "centre", "middle": "centre", "upper left": "top left", "upper right": "top right", "lower left": "bottom left", "lower right": "bottom right", "center third": "middle third", "centre third": "middle third"}
ROWS = {2: ("left", "right"), 3: ("left third", "middle third", "right third"), 4: ("top left", "top right", "bottom left", "bottom right")}
ALIAS = {"vs code": "code", "visual studio code": "code", "edge": "msedge", "microsoft edge": "msedge", "file explorer": "explorer", "word": "winword", "powerpoint": "powerpnt", "obs": "obs64", "obs studio": "obs64",
         "task manager": "taskmgr", "terminal": "windowsterminal", "google chrome": "chrome", "my browser": "chrome", "browser": "chrome"}
NICE = {"msedge": "Edge", "code": "VS Code", "obs64": "OBS", "dwm": "the Windows desktop", "msmpeng": "Windows Defender", "system": "Windows itself", "explorer": "File Explorer", "winword": "Word", "svchost": "Windows services",
        "memory compression": "compressed memory", "memcompression": "compressed memory", "audiodg": "Windows sound", "chatgpt": "ChatGPT"}
SPELT = {"vs code": "VS Code", "youtube": "YouTube", "obs": "OBS", "chatgpt": "ChatGPT", "github": "GitHub", "this": "this window"}
KEEP = {"csrss", "wininit", "winlogon", "lsass", "services", "smss", "dwm", "system", "svchost", "explorer", "fontdrvhost", "sihost"}      # ending one of these takes Windows down with it
KINDS = {"video": "mp4 mkv mov avi webm m4v flv wmv", "picture": "png jpg jpeg webp gif heic bmp tiff svg avif", "pdf": "pdf", "document": "docx doc pdf txt md rtf odt", "spreadsheet": "xlsx xls csv ods", "presentation": "pptx ppt key odp",
         "audio": "mp3 wav flac m4a ogg aac opus", "archive": "zip rar 7z tar gz", "app": "exe msi msix", "folder": "", "file": ""}
KINDS = {name: set(x.split()) for name, x in KINDS.items()}
CALLED = {"photo": "picture", "image": "picture", "screenshot": "picture", "recording": "video", "clip": "video", "movie": "video", "doc": "document", "word doc": "document", "text file": "document", "text": "document", "note": "document", "sheet": "spreadsheet", "song": "audio",
          "zip": "archive", "zip file": "archive", "slide": "presentation", "powerpoint": "presentation", "download": "file", "installer": "app", "pdf file": "pdf", "video file": "video"}
SKIP = {"node_modules", ".git", "__pycache__", ".venv", "venv", "site-packages", "$recycle.bin", "appdata"}
RUNS = {".py", ".pyw", ".ps1", ".lnk", ".url", ".jar", ".sh"}           # these run something when opened, though Windows does not count them as dangerous
PAGES = {"windows": "", "pc": "", "computer": "", "display": "display", "screen": "display", "monitor": "display", "resolution": "display", "night light": "nightlight", "bluetooth": "bluetooth", "sound": "sound", "audio": "sound",
         "volume mixer": "apps-volume", "wifi": "network-wifi", "wi fi": "network-wifi", "network": "network-status", "internet": "network-status", "ethernet": "network-ethernet", "vpn": "network-vpn", "hotspot": "network-mobilehotspot",
         "airplane mode": "network-airplanemode", "windows update": "windowsupdate", "update": "windowsupdate", "mouse": "mousetouchpad", "touchpad": "devices-touchpad", "keyboard": "keyboard", "printer": "printers", "camera": "privacy-webcam",
         "microphone": "privacy-microphone", "privacy": "privacy", "notification": "notifications", "do not disturb": "notifications", "power": "powersleep", "sleep": "powersleep", "battery": "batterysaver", "storage": "storagesense",
         "app": "appsfeatures", "installed app": "appsfeatures", "default app": "defaultapps", "startup": "startupapps", "startup app": "startupapps", "wallpaper": "personalization-background", "background": "personalization-background",
         "theme": "themes", "color": "colors", "taskbar": "taskbar", "lock screen": "lockscreen", "start menu": "personalization-start", "language": "regionlanguage", "time": "dateandtime", "date and time": "dateandtime",
         "accessibility": "easeofaccess", "text size": "easeofaccess-display", "game mode": "gaming-gamemode", "graphics": "display-advancedgraphics", "clipboard": "clipboard", "about": "about", "account": "yourinfo", "multitasking": "multitasking"}
PLAIN = {"display", "screen", "monitor", "night light", "bluetooth", "sound", "audio", "volume mixer", "wifi", "wi fi", "ethernet", "vpn", "windows update", "mouse", "keyboard", "printer", "power", "battery", "storage", "default app",
         "startup", "startup app", "taskbar", "lock screen", "wallpaper", "windows", "pc", "computer", "microphone", "airplane mode", "touchpad"}      # a site has no page like these, so they can only mean Windows
OBS = "OBSApp.OBSBasic.controlsDock.OBSBasicControls.controlsFrame."
LOOKS, SPACES = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", r"Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops"


def until(test, wait, every=.008):
    """Wait for something to become true, and say whether it did."""
    end = time.perf_counter() + wait
    while not test():
        if time.perf_counter() > end:
            return False
        time.sleep(every)
    return True


def listed(names):
    names = [str(n) for n in names]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names) or "nothing"


def size(n):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.1f} {unit}" if n < 10 and unit in ("GB", "TB") else f"{n:.0f} {unit}"
        n /= 1024


def nice(exe):
    name = re.sub(r"\.exe$", "", exe, flags=re.I)
    return NICE.get(name.casefold()) or name[:1].upper() + name[1:]


def simple(name):
    return " ".join(re.findall(r"[a-z0-9]+", re.sub(r"\.exe$", "", str(name).casefold())))


# ---- windows ------------------------------------------------------------------
def rect(h, seen=False):
    """Where a window is. seen: what can be seen of it, without the invisible edges Windows puts around it."""
    r = w.RECT()
    if not seen or dwm.DwmGetWindowAttribute(h, 9, c.byref(r), c.sizeof(r)):
        u.GetWindowRect(h, c.byref(r))
    return r.left, r.top, r.right, r.bottom


def put(h, box, screen=None):
    """Put a window exactly there. Its invisible edges are counted, so two halves really touch. Gives how much wider and higher it stayed than asked."""
    if u.IsIconic(h) or u.IsZoomed(h):
        u.ShowWindowAsync(h, 4)                 # normal size, without making it the active one
        until(lambda: not u.IsIconic(h) and not u.IsZoomed(h), .6)
    if screen and pc.screen_of(h) != screen[0]:             # there first: with another scaling it changes its own size
        u.SetWindowPos(h, None, box[0] + 20, box[1] + 20, 0, 0, 0x4015)
        until(lambda: pc.screen_of(h) == screen[0], .4)
        time.sleep(.04)
    for _ in range(2):                          # the edges can change on the way
        a, b, x, y = (s - o for s, o in zip(rect(h, True), rect(h)))
        u.SetWindowPos(h, None, box[0] - a, box[1] - b, box[2] - box[0] + a - x, box[3] - box[1] + b - y, 0x4014)      # not on top, not active, and never waiting for a stuck app
        if until(lambda: all(abs(p - q) < 3 for p, q in zip(rect(h, True), box)), .3):
            return 0, 0
    now = rect(h, True)
    if abs(now[0] - box[0]) > 12 or abs(now[1] - box[1]) > 12:
        raise Trouble("Windows does not let me move that window; it may be running as administrator")
    return max(0, now[2] - box[2]), max(0, now[3] - box[3])


def lift(h):
    """Above the other windows, without giving it the keyboard."""
    if not u.GetWindowLongW(h, -20) & 8:
        u.SetWindowPos(h, H(-1), 0, 0, 0, 0, 0x4013)
        u.SetWindowPos(h, H(-2), 0, 0, 0, 0, 0x4013)


def picture(h=None, box=None):
    """A window, also when it is covered, or a piece of the screen."""
    from PIL import Image
    x, y, x2, y2 = box or rect(h)
    wide, high = x2 - x, y2 - y
    if wide < 1 or high < 1:
        raise Trouble("there is nothing to take a picture of")
    screen, bits = u.GetDC(None), P()
    mem = g.CreateCompatibleDC(screen)
    bmp = g.CreateDIBSection(screen, struct.pack("<IiiHHIIiiII", 40, wide, -high, 1, 32, 0, 0, 0, 0, 0, 0), 0, c.byref(bits), None, 0)
    old = g.SelectObject(mem, bmp)
    try:
        ok = u.PrintWindow(h, mem, 2) if h else g.BitBlt(mem, 0, 0, wide, high, screen, x, y, 0x40CC0020)
        g.GdiFlush()
        im = Image.frombuffer("RGB", (wide, high), c.string_at(bits, wide * high * 4), "raw", "BGRX", 0, 1)
    finally:
        g.SelectObject(mem, old), g.DeleteObject(bmp), g.DeleteDC(mem), u.ReleaseDC(None, screen)
    if h:
        seen = rect(h, True)
        im = im.crop((max(0, seen[0] - x), max(0, seen[1] - y), min(wide, seen[2] - x), min(high, seen[3] - y)))
    if not ok or max(b for _, b in im.resize((96, 96)).getextrema()) < 3:
        raise Trouble("the picture came out black; that does not let itself be captured")
    return im


# ---- processes ----------------------------------------------------------------
class Entry(c.Structure):
    _fields_ = [("next", w.ULONG), ("threads", w.ULONG), ("own", c.c_longlong), ("a", w.ULONG), ("b", w.ULONG), ("cycles", c.c_ulonglong), ("born", c.c_longlong), ("user", c.c_longlong), ("kernel", c.c_longlong),
                ("length", w.USHORT), ("room", w.USHORT), ("name", P), ("prio", w.LONG), ("pid", P), ("parent", P)]


def procs():
    """Every process as (pid, name, processor time, memory, parent), in one call. Asked one by one it takes six seconds here."""
    room, need = 1 << 21, w.ULONG()
    while True:
        b = c.create_string_buffer(room)
        code = c.WinDLL("ntdll").NtQuerySystemInformation(5, b, room, c.byref(need)) & 0xFFFFFFFF
        if code != 0xC0000004:
            break
        room = need.value + (1 << 18)
    out, at = [], 0
    while not code:
        p = Entry.from_buffer(b, at)
        out.append((p.pid or 0, c.wstring_at(p.name, p.length // 2) if p.name else "Idle", p.user + p.kernel, p.own, p.parent or 0))
        if not p.next:
            break
        at += p.next
    return out


def program(pid):
    """The file name of a process."""
    h, name, n = k.OpenProcess(0x1000, False, pid), c.create_unicode_buffer(600), w.DWORD(600)
    if not h:
        return ""
    k.QueryFullProcessImageNameW(h, 0, name, c.byref(n))
    k.CloseHandle(h)
    return os.path.basename(name.value)


# ---- clipboard ----------------------------------------------------------------
class Clip:
    """The clipboard and the last 20 texts that were on it. They live in memory here and nowhere else.
    What a password manager marks as private is never read, not even once."""
    TEXT, DIB, FILES = 13, 8, 15

    def __init__(self):
        self.past, self.lock, self.hwnd, self.thread, self.up = collections.deque(maxlen=20), threading.RLock(), None, 0, threading.Event()
        self.now = "nothing", 0                 # what kind of thing is on it, and how long: this much may be known without asking
        name = u.RegisterClipboardFormatW
        self.shy, self.may = [name("ExcludeClipboardContentFromMonitorProcessing"), name("Clipboard Viewer Ignore")], name("CanIncludeInClipboardHistory")
        self.news, self.open_ = threading.Event(), True
        threading.Thread(target=self.listen, daemon=True).start()
        threading.Thread(target=self.follow, daemon=True).start()

    def follow(self):
        """Reading happens here and not in listen: that one owns the window, and Windows waits five seconds for it if it is busy."""
        while self.news.wait() and self.open_:
            self.news.clear()
            self.note()

    def listen(self):
        """Windows says when something was copied, so waiting costs nothing."""
        self.thread, m = k.GetCurrentThreadId(), w.MSG()
        self.hwnd = u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, H(-3), None, None, None)
        u.AddClipboardFormatListener(self.hwnd)
        self.up.set()
        self.news.set()
        while u.GetMessageW(c.byref(m), None, 0, 0) > 0:
            if m.message == 0x31D:
                self.news.set()
            u.DispatchMessageW(c.byref(m))
        u.DestroyWindow(H(self.hwnd))

    def note(self):
        try:
            kind, text = self.look()
        except Trouble:
            return
        self.remember(kind, text)

    def remember(self, kind, text):
        with self.lock:
            self.now = kind, len(text)
            if kind == "text" and text.strip():
                text = text[:200_000]
                if text in self.past:
                    self.past.remove(text)
                self.past.appendleft(text)

    def open(self):
        self.up.wait(1)
        if not until(lambda: u.OpenClipboard(self.hwnd), .3):
            raise Trouble("another program is holding the clipboard")

    @staticmethod
    def raw(kind):
        h = u.GetClipboardData(kind)
        p = h and k.GlobalLock(h)
        if not p:
            return b""
        try:
            return c.string_at(p, k.GlobalSize(h))
        finally:
            k.GlobalUnlock(h)

    def look(self):
        """What is on it: ("text", the text), ("files", names), ("picture", ""), ("private", "") or ("nothing", "")."""
        has = u.IsClipboardFormatAvailable
        with self.lock:
            self.open()
            try:
                if any(has(f) for f in self.shy) or has(self.may) and self.raw(self.may)[:4] == bytes(4):
                    return "private", ""
                if has(self.TEXT):
                    return "text", self.raw(self.TEXT).decode("utf-16-le", "replace").split("\0")[0]
                if has(self.FILES):
                    return "files", "\n".join(x for x in self.raw(self.FILES)[20:].decode("utf-16-le", "replace").split("\0") if x)
                return ("picture" if has(self.DIB) else "nothing"), ""
            finally:
                u.CloseClipboard()

    def put(self, kind, data):
        with self.lock:
            self.open()
            try:
                u.EmptyClipboard()
                h = k.GlobalAlloc(2, len(data))
                c.memmove(k.GlobalLock(h), data, len(data))
                k.GlobalUnlock(h)
                if not u.SetClipboardData(kind, h) or self.raw(kind)[:len(data)] != data:
                    raise Trouble("Windows did not take it onto the clipboard")
            finally:
                u.CloseClipboard()

    def text(self, text):
        self.put(self.TEXT, text.encode("utf-16-le", "surrogatepass") + b"\0\0")
        self.remember("text", text)

    def image(self, im):
        b = io.BytesIO()
        im.save(b, "BMP")
        self.put(self.DIB, b.getvalue()[14:])       # a bitmap file without its file header is what the clipboard takes

    def files(self, paths):
        self.put(self.FILES, struct.pack("<IiiII", 20, 0, 0, 0, 1) + ("\0".join(map(str, paths)) + "\0\0").encode("utf-16-le"))

    def close(self):
        self.open_ = False
        self.news.set()
        if self.thread:
            u.PostThreadMessageW(self.thread, 0x12, 0, 0)


# ---- sound and power ----------------------------------------------------------
class Sound:
    """Which device plays, how loud each app is, and the microphone."""

    def all(self, flow=0):
        """[(id, name, is it the one in use)]. Flow 0 plays, 1 records."""
        page.client()
        from comtypes import CLSCTX_INPROC_SERVER, GUID, COMError, CoCreateInstance
        from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
        from pycaw.api.mmdeviceapi.depend.structures import PROPERTYKEY
        from pycaw.constants import CLSID_MMDeviceEnumerator
        them, key = CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_INPROC_SERVER), PROPERTYKEY()
        key.fmtid, key.pid = GUID("{a45c254e-df1c-4efd-8020-67d146a850e0}"), 14
        try:
            now = them.GetDefaultAudioEndpoint(flow, 1).GetId()
        except COMError:
            now = None
        found = them.EnumAudioEndpoints(flow, 1)
        every = [found.Item(i) for i in range(found.GetCount())]
        return [(d.GetId(), str(d.OpenPropertyStore(0).GetValue(c.pointer(key)).GetValue()), d.GetId() == now) for d in every]

    def use(self, id):
        page.client()
        from pycaw.constants import ERole
        from pycaw.utils import AudioUtilities
        AudioUtilities.SetDefaultDevice(id, [ERole.eConsole, ERole.eMultimedia, ERole.eCommunications])

    def apps(self):
        """[(pid, its own volume control)] of every app that makes or made sound."""
        page.client()
        from pycaw.utils import AudioUtilities
        return [(s.ProcessId, s.SimpleAudioVolume) for s in AudioUtilities.GetAllSessions() if s.ProcessId]

    def mic(self):
        page.client()
        from pycaw.pycaw import IAudioEndpointVolume
        from pycaw.utils import AudioUtilities
        return AudioUtilities.GetMicrophone().Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume)


class Power:
    def lock(self):
        return u.LockWorkStation()

    def sleep(self):
        threading.Timer(1.5, c.WinDLL("powrprof").SetSuspendState, (0, 0, 0)).start()       # after the answer was spoken
        return True

    def dark(self):
        threading.Timer(1.5, lambda: u.DefWindowProcW(u.GetForegroundWindow(), 0x112, 0xF170, 2)).start()
        return True

    def down(self, again):
        """Ask every app to close, in ten seconds. Nothing is forced, so an app with unsaved work can still hold it up."""
        self.right()
        return c.WinDLL("advapi32").InitiateShutdownW(None, "Say cancel to stop this.", 10, 0x4 if again else 0x8, 0x80000000) == 0

    def cancel(self):
        self.right()
        return c.WinDLL("advapi32").AbortSystemShutdownW(None)

    def right(self):
        import win32api
        import win32security as s
        s.AdjustTokenPrivileges(s.OpenProcessToken(win32api.GetCurrentProcess(), 0x28), False, [(s.LookupPrivilegeValue(None, "SeShutdownPrivilege"), 2)])


# ---- files --------------------------------------------------------------------
def places():
    """The usual folders by name. Where Windows says they are comes first, because OneDrive moves them; the plain ones count too when they exist."""
    home, out = Path.home(), {}
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
        for name, value in dict(downloads="{374DE290-123F-4565-9164-39C4925E467B}", documents="Personal", desktop="Desktop", pictures="My Pictures", videos="My Video", music="My Music").items():
            try:
                mine = [Path(os.path.expandvars(winreg.QueryValueEx(key, value)[0]))]
            except OSError:
                mine = []
            out[name] = list({os.path.normcase(os.path.realpath(p)): p for p in mine + [home / name.capitalize()] if p.is_dir()}.values())
    if (obs := Path.home() / "Videos/OBS").is_dir():
        out["recordings"], out["videos"] = [obs], out["videos"] + [obs]
    out["screenshots"] = [home / "Pictures/TerpPilot"] + [p / "Screenshots" for p in out["pictures"]]
    return out


def span(text, now=None):
    """The time he means, as from and to. He is often up past midnight, so a day here ends at five in the morning."""
    now, said = now or dt.datetime.now(), re.sub(r"^(?:from|on|in|the|in the) ", "", str(text).casefold().strip())
    day, h, late = lambda n=0: now.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=n), dt.timedelta(hours=1), now.hour < 5
    first = day().replace(day=1)
    fixed = {"today": (day(1) + 5 * h if late else day(), now), "yesterday": (day(2) + 5 * h if late else day(1), day() if late else day() + 5 * h), "last night": (day(1) + 18 * h, min(now, day() + 6 * h)),
             "tonight": (day(1) + 18 * h if late else day() + 17 * h, now), "this morning": (day() + 5 * h, now), "this week": (day(now.weekday()), now), "last week": (day(now.weekday() + 7), day(now.weekday())),
             "this month": (first, now), "last month": ((first - h).replace(day=1, hour=0), first), "recently": (day(7), now), "just now": (now - h / 2, now), "last hour": (now - h, now)}
    a, b = fixed.get(said, (None, None))
    m = re.fullmatch(r"(last |past )?(\w+) (hour|day|week|month)s?( ago)?", said)
    n = m and (int(m[2]) if m[2].isdigit() else dict(reflex.NUMBERS, a=1, an=1, few=4, couple=2).get(m[2]))
    days, name = "monday tuesday wednesday thursday friday saturday sunday".split(), said.removeprefix("last ")
    if a is None and n:
        back = n * dict(hour=h, day=24 * h, week=168 * h, month=730 * h)[m[3]]
        a, b = (now - back * 1.3, now - back * .7) if m[4] and m[3] != "day" else (day(n), day(n - 1) + 5 * h) if m[4] else (now - back, now)
    elif a is None and name in days:
        n = (now.weekday() - days.index(name)) % 7 or 7
        a, b = day(n), day(n - 1) + 5 * h
    elif a is None:
        try:
            a = dt.datetime.fromisoformat(said)
            b = a + 24 * h
        except ValueError:
            raise Trouble(f"I do not know which time {text!r} is")
    return a.timestamp(), b.timestamp()


def ago(t):
    then, now = dt.datetime.fromtimestamp(t), dt.datetime.now()
    clock, n = then.strftime("%I:%M %p").lstrip("0"), (now.date() - then.date()).days
    return f"today at {clock}" if n == 0 else f"yesterday at {clock}" if n == 1 else then.strftime("%A at ") + clock if n < 7 else then.strftime("%B ") + str(then.day) + (f", {then.year}" if then.year != now.year else "")


class Files:
    """What is in his usual folders, kept in memory. Windows says which folder changed, and only that one is looked at again."""

    def __init__(self, places, wait=3, limit=40_000):
        self.places, self.dirs, self.dirty, self.limit = places, {}, set(), limit      # folder -> [(name, ending or "folder", bytes, made, changed)]
        self.lock, self.hurry, self.halt, self.handles = threading.RLock(), threading.Event(), False, []
        self.roots = list(dict.fromkeys(str(p) for name in ("recordings", "downloads", "desktop", "videos", "pictures", "documents", "music") for p in places.get(name, [])))
        self.ready = {r: threading.Event() for r in self.roots}
        threading.Thread(target=self.warm, args=(wait,), daemon=True).start()

    def warm(self, wait):
        self.hurry.wait(wait)                   # starting up comes first, unless he already asks
        for r in self.roots:
            threading.Thread(target=self.watch, args=(r,), daemon=True).start()
            self.walk(r, r)
            self.ready[r].set()

    def watch(self, root):
        import pywintypes
        import win32file
        try:
            h = win32file.CreateFile(root, 1, 7, None, 3, 0x02000000, None)
            self.handles.append(h)
            while not self.halt:
                for _, name in win32file.ReadDirectoryChangesW(h, 65536, True, 0x53) or [(0, None)]:
                    self.dirty.add(os.path.dirname(os.path.join(root, name)) if name else root + "\\*")     # too much at once: everything there again
        except pywintypes.error:
            pass

    @staticmethod
    def inside(name, ext):
        return ext == "folder" and name.casefold() not in SKIP and not name.startswith(".")

    def walk(self, start, root):
        todo, count = [start], 0
        while todo and count < self.limit and not self.halt:
            d = todo.pop()
            rows = self.scan(d)
            with self.lock:
                self.dirs[d] = rows
            count += len(rows)
            if d[len(root):].count("\\") < 7:
                todo += [os.path.join(d, r[0]) for r in rows if self.inside(r[0], r[1])]
            if not self.hurry.is_set():
                time.sleep(.001)                # the first look round must not slow anything else down

    @staticmethod
    def scan(d):
        out = []
        try:
            for e in os.scandir(d):
                s = e.stat(follow_symlinks=False)
                if not s.st_file_attributes & 2 and s.st_reparse_tag not in (0xA0000003, 0xA000000C):       # nothing hidden, and no link that may lead in circles
                    out.append((e.name, "folder" if e.is_dir() else os.path.splitext(e.name)[1][1:].casefold(), s.st_size, s.st_ctime, s.st_mtime))
        except OSError:
            pass
        return out

    def fresh(self):
        """Look again at the folders Windows said have changed."""
        time.sleep(.004)
        for d in [self.dirty.pop() for _ in range(len(self.dirty))]:
            root = next((r for r in self.roots if (d + "\\").startswith(r + "\\")), None)
            if d.endswith("\\*"):
                self.walk(d[:-2], d[:-2])
            elif root and not os.path.isdir(d):
                with self.lock:
                    for x in [x for x in self.dirs if x == d or x.startswith(d + "\\")]:
                        del self.dirs[x]
            elif root and (d in self.dirs or not SKIP & set(d.casefold().split("\\"))):
                rows = self.scan(d)
                with self.lock:
                    self.dirs[d] = rows
                for r in rows:
                    p = os.path.join(d, r[0])
                    if self.inside(r[0], r[1]) and p not in self.dirs:
                        self.walk(p, root)

    def find(self, words="", kind="", where=None, when=None):
        """The best matches first, [(path, bytes, time)], how many there are, and the folders that were still being looked through."""
        kind = str(kind or "").casefold()
        kind = next((CALLED.get(x, x) for x in (kind, kind.removesuffix("s")) if x in CALLED or x in KINDS), kind)
        ends = KINDS.get(kind, {kind} if kind else set())
        want = [x for x in re.findall(r"[a-z0-9]+", str(words or "").casefold()) if x not in LOOSE]
        a, b = span(when) if when else (0, 1e12)
        roots = [str(p) for p in self.where(where)] if where else self.roots
        self.hurry.set()
        end = time.perf_counter() + 4
        behind = [r for r in self.roots if any((x + "\\").startswith(r + "\\") for x in roots) and not self.ready[r].wait(max(0, end - time.perf_counter()))]
        self.fresh()
        with self.lock:
            there = [(d, rows) for d, rows in self.dirs.items() if any((d + "\\").startswith(r + "\\") for r in roots)]
        there += [(r, self.scan(r)) for r in roots if r not in self.dirs]       # a folder outside the usual ones: only what lies right in it
        found = {}
        for d, rows in there:
            low = d.casefold()
            for name, ext, n, made, changed in rows:
                if (ext == "folder") != (kind == "folder") or ends and ext not in ends or name == "Thumbs.db" or not (a <= made <= b or a <= changed <= b):
                    continue
                flat = re.sub(r"[^a-z0-9]+", "", name.casefold()) if want else ""
                hits = [x in flat for x in want]
                if all(h or x in low for h, x in zip(hits, want)):
                    found[os.path.join(d, name)] = (sum(hits) + ("".join(want) in flat) + (ext == "folder" and "".join(want) == flat), max(made, changed), n)      # "the harbor folder" is Harbor, not a newer harbor_old
        best = sorted(found.items(), key=lambda x: x[1][:2], reverse=True)
        return [(p, n, t) for p, (_, t, n) in best[:8]], len(best), behind

    def folders(self, where=None):
        """The names of all folders in his usual ones, or in one of them."""
        roots = [str(p) for p in self.where(where)] if where else self.roots
        with self.lock:
            return list(dict.fromkeys(r[0] for d, rows in self.dirs.items() if any((d + "\\").startswith(r + "\\") for r in roots) for r in rows if self.inside(r[0], r[1])))

    def where(self, name):
        """The folders a name means: a usual one, a full path, "documents/taxes", or a folder of that name inside the usual ones."""
        name = str(name).strip().strip("\"'")
        first, _, rest = name.replace("\\", "/").partition("/")
        known = self.places.get(re.sub(r"^my | folder$", "", first.casefold()))
        if known:
            return [p / rest for p in known] if rest else known
        if re.match(r"[a-z]:[\\/]", name, re.I) and os.path.isdir(name):
            return [Path(os.path.normpath(name))]
        want = re.sub(r"^my | folder$", "", name.casefold())
        same = [d for d in list(self.dirs) if os.path.basename(d).casefold() == want]
        if len(same) != 1:
            raise Trouble(f"there are {len(same)} folders called {name!r}" if same else f"I do not know a folder {name!r}")
        return [Path(same[0])]

    def close(self):
        self.halt = True
        self.hurry.set()
        for h in self.handles:
            k.CancelIoEx(int(h), None)


def binned(path):
    """Is this in his Recycle Bin? Each thing in there has a small file beside it that says where it came from."""
    import win32api
    import win32security as s
    me = s.ConvertSidToStringSid(s.GetTokenInformation(s.OpenProcessToken(win32api.GetCurrentProcess(), 8), s.TokenUser)[0])
    try:
        notes = sorted((e for e in os.scandir(os.path.join(os.path.splitdrive(path)[0] + "\\", "$Recycle.Bin", me)) if e.name.startswith("$I")), key=lambda e: -e.stat().st_mtime)[:20]
        return any(Path(e.path).read_bytes()[28:].decode("utf-16-le", "replace").split("\0")[0].casefold() == path.casefold() for e in notes)
    except OSError:
        return False


def has_bin(path):
    """USB sticks and network drives have none, and Windows then deletes for good without a word."""
    return k.GetDriveTypeW(os.path.splitdrive(path)[0] + "\\") == 3


def recycle(path):
    """Into the Recycle Bin, never past it. A drive without one is refused, and afterwards the bin itself is asked."""
    drive = os.path.splitdrive(path)[0] + "\\"
    if not has_bin(path):
        raise Trouble(f"{drive} has no Recycle Bin, so it would be gone for good. I left it")

    class Op(c.Structure):
        _fields_ = [("hwnd", H), ("func", w.UINT), ("src", P), ("dst", P), ("flags", w.WORD), ("aborted", w.BOOL), ("map", P), ("title", P)]
    names = c.create_unicode_buffer(path + "\0")
    op = Op(None, 3, c.addressof(names), None, 0x40 | 0x10 | 0x4 | 0x4000, False, None, None)      # keep it, no question, no window, but warn before really destroying
    if shell.SHFileOperationW(c.byref(op)) or op.aborted or os.path.exists(path):
        raise Trouble("Windows did not move it to the Recycle Bin")
    if not until(lambda: binned(path), 1, .05):
        raise Trouble("it left its folder, but I cannot see it in the Recycle Bin")


# ---- the add-on ---------------------------------------------------------------
IT = r"(?:it|this|that|this window|that window|the window|this one|this app)"
WHERE = "|".join(sorted([x for x in list(SPOTS) + list(SPOT) if x not in ("top", "bottom")], key=len, reverse=True))
WHEN = r"today|yesterday|last night|tonight|this morning|this week|last week|this month|last month|just now|(?:last )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
THINGS = r"video|recording|clip|pdf|picture|photo|image|screenshot|document|spreadsheet|file|download|zip|folder"
LOUD = {"discord", "spotify", "chrome", "edge", "firefox", "obs", "steam", "teams", "zoom", "slack", "vlc", "brave", "roblox"}
SAY = r"(?:pc|computer|laptop|machine|system)"
CERTAIN = [(re.compile(p), step) for p, step in (
    (r"(?:show|show me|go to|bring up|see) (?:the |my )?desktop|(?:minimi[sz]e|hide) (?:everything|all(?: (?:of )?(?:the |my )?(?:windows|apps))?)", dict(act="desktop")),
    (r"(?:bring|put|get) (?:everything|(?:all )?(?:the |my |them |all )?(?:windows )?)\s?back(?: (?:how|where|the way) (?:it was|it were|they were|i had (?:it|them)))?|(?:restore|undo) (?:the |my )?(?:windows|layout|window layout)", dict(act="undo")),
    (rf"(?:keep|pin|make|put|leave) {IT} (?:always )?on top(?: of everything)?|always on top", dict(act="top", to="on")),
    (rf"(?:unpin {IT}|(?:stop keeping|do not keep|don't keep|take) {IT} (?:always |off )?(?:on )?(?:the )?top(?: anymore)?)", dict(act="top", to="off")),
    (r"(?:go to |switch to |move to )?(?:the |my )?(?:next|other|second) (?:virtual )?desktop|switch desktops?", dict(act="space", to="next")),
    (r"(?:go to |switch to |go back to )?(?:the |my )?(?:previous|last|first) (?:virtual )?desktop", dict(act="space", to="previous")),
    (r"(?:open |make |create |add )?(?:a )?new (?:virtual )?desktop", dict(act="space", to="new")),
    (r"copy (?:it|this|the selection|(?:the |my )?selected text|what i(?: have|'ve)? (?:selected|highlighted)|the highlighted text)", dict(act="copy")),
    (r"paste(?: (?:it|this|that|what i copied))?(?: (?:here|in here|in there))?", dict(act="paste", n=1)),
    (r"paste (?:the )?(?:thing|one|text|bit|part) (?:before(?: that| this| it)?|i copied before(?: that| this)?)", dict(act="paste", n=2)),
    (r"(?:what(?:'s| is)|read(?: me)?(?: out)?|show me)(?: (?:on|in))? (?:the |my )?clipboard|what did i (?:just )?copy|what(?:'s| is) copied", dict(act="clipboard")),
    (r"(?:take|grab|get|capture|make) (?:a |another )?(?:screen ?shot|screen ?grab)(?: of)?(?: (?:the|my|this) (?:whole |entire )?(?:screen|monitor))?|screen ?shot(?: (?:the|my|this) screen)?", dict(act="shot", of="screen")),
    (r"(?:(?:take|grab|get|capture|make) (?:a )?)?screen ?shot(?: of)? (?:this|it|that|this window|the window|this app|the current window|just this window)", dict(act="shot", of="window")),
    (r"(?:(?:take|grab|get|capture|make) (?:a )?)?screen ?shot(?: of)? (?:an area|a part of (?:the|my) screen|a region|part of the screen)|(?:open )?(?:the )?snipping tool", dict(act="shot", of="area")),
    (r"start (?:the |a |my |screen )?recording(?: (?:my|the) screen)?(?: (?:in|on|with) obs)?|record my screen", dict(act="record", to="start")),
    (r"(?:stop|end|finish) (?:the |my |screen )?recording(?: (?:in|on) obs)?", dict(act="record", to="stop")), (r"pause (?:the |my )?recording", dict(act="record", to="pause")),
    (r"(?:resume|unpause|continue) (?:the |my )?recording", dict(act="record", to="resume")),
    (r"mute (?:my |the )?(?:mic|microphone)|turn (?:off my (?:mic|microphone)|my (?:mic|microphone) off)", dict(act="mic", to="mute")),
    (r"unmute (?:my |the )?(?:mic|microphone)|turn (?:on my (?:mic|microphone)|my (?:mic|microphone) (?:back )?on)", dict(act="mic", to="unmute")),
    (r"(?:is )?my (?:mic|microphone) (?:muted|on|off)", dict(act="mic")), (r"(?:what|which) (?:sound|audio|output|speaker)s?(?: output)?s?(?: devices?)?(?: do i have| are there| am i using| is on)", dict(act="output")),
    (rf"(?:(?:turn on|switch to|enable|go to|use|put (?:my |the )?{SAY} in) )?dark mode(?: on)?|turn off light mode", dict(act="theme", to="dark")),
    (rf"(?:(?:turn on|switch to|enable|go to|use|put (?:my |the )?{SAY} in) )?light mode(?: on)?|turn off dark mode", dict(act="theme", to="light")),
    (rf"why is (?:my|the|this) {SAY} (?:so |being )?(?:slow|slow(?:ed)? down|lagging|laggy|loud|hot)(?: right)?|how(?:'s| is) (?:my|the|this) {SAY}(?: doing)?", dict(act="pc", about="all")),
    (rf"how long has (?:my|the|this) {SAY} been (?:on|up|running)", dict(act="pc", about="uptime")), (r"(?:am i|are we) (?:online|connected(?: to the internet)?)|is (?:the|my) (?:internet|wifi|network) (?:working|down|on|up)", dict(act="pc", about="network")),
    (r"how much battery (?:do i have|is|have i got)(?: left)?|what(?:'s| is) my battery(?: at)?", dict(act="pc", about="battery")), (r"how much (?:(?:disk |free )?space|storage|disk)(?: space)?(?: (?:do i have|is|have i got))?(?: (?:left|free))?", dict(act="pc", about="disk")),
    (rf"lock (?:my |the |this )?(?:{SAY}|screen)", dict(act="power", to="lock")), (rf"put (?:my |the |this )?{SAY} to sleep|sleep (?:my |the |this ){SAY}", dict(act="power", to="sleep")),
    (r"turn (?:off (?:my |the )?(?:screens?|monitors?|displays?)|(?:my |the )?(?:screens?|monitors?|displays?) off)", dict(act="power", to="screen off")),
    (rf"(?:restart|reboot) (?:my |the |this )?{SAY}", dict(act="power", to="restart")), (rf"(?:shut ?down|turn off|power off) (?:my |the |this )?{SAY}|shut (?:my |the |this )?{SAY} down", dict(act="power", to="shut down")))]
SNAP = re.compile(rf"(?:snap|put|move|dock|stick|throw|tile) (.+?) ?(?:over )?(?:to |on |in |at |into |onto )?(?:the )?({WHERE}|top half|bottom half)(?: (?:side|half|corner))?(?: of (?:the |my )?(?:screen|monitor))?|snap (left|right)|(cent(?:er|re)) (.+)")
SIDES = re.compile(r"(?:(?:put|place|have|show|i want|snap|open) )?(.+?) on (?:the )?(left|right)(?: (?:side|half))?(?: and)? (?:put )?(.+?) on (?:the )?(left|right)(?: (?:side|half))?")
BESIDE = re.compile(r"(?:put|place|show|open|tile|snap|have) (.+?) (?:and|next to|beside|with) (.+?)(?: side by side| next to each other)?|split (?:the |my )?screen (?:between|with) (.+?) and (.+)")
TURN = re.compile(r"(?:turn|bring) (.+?) (up|down)(?: (?:a (?:little|bit)|a little bit|some))?|(mute|unmute) (.+)|(?:set|turn|put|bring) (.+?)(?:'s)?(?: volume)? (?:down |up )?(?:to|at) (.+?)(?: percent)?")
USES = re.compile(r"what(?:'s| is) (?:using|eating|hogging|taking(?: up)?)(?: up)?(?: all)?(?: of)?(?: (?:my|the|so much|that much))? (cpu|processor|memory|ram|gpu|graphics card|graphics|disk)(?: (?:usage|power|space))?|"
                  r"(?:what(?:'s| is)|how(?:'s| is|'s)) (?:my|the) (cpu|processor|memory|ram|gpu)(?: (?:usage|use|load|doing|at|temperature|temp))*|how much (memory|ram|cpu|gpu)(?: (?:am i|is|do i|are we))?(?: (?:using|used|in use|being used|have left|left|free))?")
OUTPUT = re.compile(r"(?:switch|change|set|move|put|send) (?:the |my )?(?:sound|audio|output|speakers?)(?: output| device)? (?:over )?(?:to|through|on) (?:the |my )?(.+)|(?:use|switch to) (?:the |my )?((?:\w+ )?(?:headphones|headset|speakers|earbuds|airpods))")
BRIGHT = re.compile(r"(?:(?:set|turn|put) )?(?:the |my )?(?:screen |monitor )?brightness (?:(up|down)|(?:up |down )?(?:to |at )?(.+?)(?: percent)?)|(dim|brighten) (?:the |my )?(?:screens?|monitors?)")
SETTING = re.compile(r"(?:(?:open|go to|show me|show|take me to|bring up|pull up) )?(?:up )?(?:the |my )?(windows )?(.+?) settings?(?: (?:page|menu))?")
SEEK = re.compile(rf"(find|open|show me|pull up|bring up|where(?:'s| is)|play|look for)(?: me)? (?:the |that |my |a |an )*?(?:(last|latest|newest|most recent|recent) )?({THINGS})s?(?: (?:that )?(?:i|we)(?: (?:just|have|had))? (recorded|downloaded|made|took|saved|got|edited|worked on|exported|had))?"
                  rf"(?: (?:from|in|on) (?:the |my )?(downloads|documents|desktop|pictures|videos|recordings)(?: folder)?)?(?: (?:from |on )?({WHEN}))?")
LOOSE = {"the", "a", "my", "that", "file", "called", "named", "about", "i", "of", "for"}         # words around a name, not part of one
FOLDER = re.compile(r"(?:open|show me|show|go to|bring up|pull up)(?: up)? (?:the |my )?(?!new |this |that |first |last |latest )(.+?) folder")
AGAIN = re.compile(r"(open|play|show|copy) (?:it|that|that one|(?:that|this|the) (?:file|folder|picture|photo|image|screenshot|recording|video|document|pdf)|(?:the )?(first|second|third|fourth)(?: one)?)|(show) (?:it|me|that|me where it is)(?: in (?:the|its) folder)")
CLEAR = {"move": r"\b(?:move|drag|transfer)\b", "rename": r"\brenam(?:e|ing)\b"}
PUT = r"\b(?:put|send|throw|stick)\b"           # these also mean something else, so he has to have said where to as well
TIDY = r"\b(?:organi[sz]e|sort|clean|tidy)\b"   # and with these, what is to be tidied
LOOK = r"\bsort\b(?!.*\b(?:into|folders?)\b).*\bby\b"       # only the order that a list is shown in
NOT = r"\b(?:don'?t|do not|never|without|instead of|not)\b(?:\W+\w+){0,2}?\W+(?:mov|put|drag|send|throw|stick|transfer|organi|sort|clean|tidy|renam|call|nam)"


def clear(how, said, to, paths=()):
    """Did he ask for this himself? "Send Tom the report" is no order to move the report, and "sort these by date" moves nothing."""
    said, spell = said.replace("\u2019", "'"), lambda x: r"\W+".join(re.escape(p.rstrip("s")) + "s?" for p in re.findall(r"[^\W_]+", x.casefold()))
    if re.search(NOT, said, re.I):
        return False
    if re.search(CLEAR[how], said, re.I):
        return True
    to = spell(to)
    if how == "rename":
        return bool(to and re.search(rf"\b(?:call|name)\b.*\b{to}\b", said, re.I))
    if to and re.search(rf"{PUT}.*\b(?:in|into|inside|to|onto|on|under)\W+(?:\w+\W+){{0,2}}?{to}\b", said, re.I):
        return True
    if not re.search(TIDY, said, re.I) or re.search(LOOK, said, re.I):
        return False
    return bool(re.search(r"\b(?:files|folders)\b", said, re.I)) or bool(paths) and all(re.search(rf"\b{spell(name)}\b", said, re.I) for name in {os.path.basename(os.path.dirname(p)) or "?" for p in paths})


class System:
    DO = {"sys"}
    PROMPT = '''
    {"do":"sys","act":"snap","app":"Discord","to":"left"}     put a window: left, right, top, bottom, top left ... bottom right, left third, middle third, right third, left two thirds, right two thirds, centre. "app" is any app or site; without it, the current window. "screen":"other" also moves it there
    {"do":"sys","act":"arrange","apps":["Chrome","Discord"]}  two to four side by side, left to right
    Both open an app that is not open.
    {"do":"sys","act":"desktop"}  hide all windows. "undo" puts them back. "top" with "to":"on" or "off" keeps a window in front. "space" with "to":"next", "previous" or "new": virtual desktops
    {"do":"sys","act":"copy"}     the selected text, or "id":5, or "text":"...". "paste" goes where the cursor is; "n":2 is what was copied before. "clipboard" tells you what is copied, "read" the selected text or "id"; "aloud":true speaks it
    {"do":"sys","act":"find","kind":"video","words":"...","in":"downloads","when":"last night"}  his files, newest first; every part optional. "open":true opens the first
    {"do":"sys","act":"file","n":1,"how":"open"}  a found file, or [1,2], or "all": open, show, copy, rename, move, delete; "to" is the new name or folder
    {"do":"sys","act":"shot","of":"window"}       or "screen", "area" (he draws it), or "id":5
    {"do":"sys","act":"record","to":"start"}      OBS: start, stop, pause, resume
    {"do":"sys","act":"app","app":"Discord","to":30}  one app's sound; or louder, quieter, mute, unmute. "output" with "to":"headphones". "mic": mute, unmute. "theme": dark, light. "brightness"
    {"do":"sys","act":"pc","about":"cpu"}         cpu, memory, gpu, disk, network, battery, uptime, all
    {"do":"sys","act":"power","to":"lock"}        lock, sleep, screen off, restart, shut down, cancel. "force close" with "app" for a stuck app
    {"do":"sys","act":"settings","to":"bluetooth"}  a Windows settings page
    After clipboard, read, find and pc end with look: the answer comes next turn.'''

    guess = None                                # what was found, when it is only called something that sounds like his words

    def __init__(self, host, clip=None, sound=None, power=None, where=None, wait=3):
        self.host, self.clip, self.sound, self.power = host, clip or Clip(), sound or Sound(), power or Power()
        self.files = Files(where or places(), wait)
        self.layouts, self.found, self.fresh, self.exes, self.obs, self.keys, self.halt, self.down = [], [], 0, {}, ("obs64.exe", OBS), self.press, False, 0

    def serve(self, step, window):
        act = str(step.get("act") or "").casefold()
        do = getattr(self, "do_" + re.sub(r"\W+", "_", dict(screenshot="shot", volume="app", side="arrange", kill="force close", microphone="mic").get(act, act)), None)
        if do is None:
            raise Trouble(f"there is no {step.get('act')!r} for sys")
        return do(step, window)

    def stop(self):
        self.halt = True
        if self.busy():                         # "stop" while the PC is about to go down
            self.down = 0
            self.host.say("Okay, the PC stays on." if self.power.cancel() else "Windows did not let me stop that.")

    def close(self):
        self.clip.close()
        self.files.close()

    def around(self):
        kind, n = self.clip.now
        lines = [dict(text=f"Clipboard: {n} characters of text", files="Clipboard: files", picture="Clipboard: a picture", private="Clipboard: something private, not read").get(kind, "")]
        if self.found and time.time() - self.fresh < 600:
            lines.append("Found files: " + "; ".join(f"{i}. {os.path.basename(p)}" for i, p in enumerate(self.found[:8], 1)))
        return "\n".join(x for x in lines if x)

    def told(self, s):
        act, to = s.get("act"), str(s.get("to") if s.get("to") is not None else "")
        proper = lambda x: SPELT.get(str(x).casefold()) or " ".join(y[:1].upper() + y[1:] for y in str(x).split())
        app = proper(s.get("app") or "")
        return dict(snap=f"Put {app or 'the window'} {'in the centre' if to in ('centre', 'center', 'middle') else 'on the ' + to}", arrange=f"Put {listed(proper(x) for x in s.get('apps') or [])} side by side", desktop="Cleared the desktop", undo="Put the windows back",
                    top="Keeping it on top" if to != "off" else "No longer on top", space="New desktop" if to == "new" else f"Went to the {to} desktop", copy="Copied it", paste="Pasted it", clipboard="Looked at the clipboard", read="Read it",
                    find="Looked for " + (" ".join([str(s[x]) for x in ("words", "kind") if s.get(x)] + ([f"from {s['when']}"] if s.get("when") else [])) or "files"), file=dict(open="Opened the file", show="Showed it in its folder", copy="Copied the file", rename=f"Renamed it to {to}", move=f"Moved it to {to}",
                    delete="Put it in the Recycle Bin").get(s.get("how"), "Opened the file"), shot="Took a screenshot, saved and copied", record=dict(start="Recording", stop="Stopped recording", pause="Paused the recording", resume="Recording again").get(to, "Recording"),
                    app=dict(louder=f"Turned {app} up", quieter=f"Turned {app} down", mute=f"Muted {app}", unmute=f"Unmuted {app}").get(to, f"{app} at {to} percent"), output=f"Sound now plays on the {to}" if to else "Looked at the sound devices", mic=dict(mute="Microphone muted", unmute="Microphone on").get(to, "Checked the microphone"), theme=f"Switched to {to} mode", brightness=f"Brightness {to}",
                    pc="Checked the PC", power=dict(lock="Locked", sleep="Going to sleep", restart="Restarting", cancel="Cancelled it").get(to, to.capitalize()), settings=f"Opened {to} settings").get(act) or f"{str(act).capitalize()} {app or to}".strip()

    # ---- which window ---------------------------------------------------------
    def windows(self):
        """Every window he could mean, the front one first: [(handle, process, program, title)]."""
        out, pid, cloak = [], w.DWORD(), w.DWORD()

        def visit(h, _):
            if u.IsWindowVisible(h):
                name = c.create_unicode_buffer(300)
                if u.GetWindowTextW(h, name, 300) and not u.GetWindowLongW(h, -20) & 0x80:
                    dwm.DwmGetWindowAttribute(h, 14, c.byref(cloak), 4)
                    u.GetWindowThreadProcessId(h, c.byref(pid))
                    if not cloak.value and name.value != "Program Manager" and self.host.desktop.allowed(pid.value):
                        if pid.value not in self.exes:
                            self.exes[pid.value] = program(pid.value)
                        out.append((h, pid.value, self.exes[pid.value], name.value))
            return True
        if len(self.exes) > 300:
            self.exes.clear()                   # numbers get used again
        u.EnumWindows(native.PROC(visit), 0)
        return [x for x in out if x[2].casefold() not in ("textinputhost.exe", "cua-driver.exe", "shellexperiencehost.exe")]

    def match(self, name, but=()):
        """The open window he means by a name: its program first, then its title. That way "YouTube" finds the browser that shows it."""
        want, best = simple(name), (0, None)
        want = ALIAS.get(want, want)
        for x in self.windows() if want else []:
            exe, title = simple(x[2]), simple(x[3])
            score = 3 if want == exe or want == title else 2 if title.endswith(" " + want) or want == exe.replace(" ", "") or want.replace(" ", "") == exe else 1 if len(want) > 2 and f" {want} " in f" {title} " else 0
            if score > best[0] and x[0] not in but:
                best = score, x
        return best[1]

    def pick(self, step, window, but=(), open=False):
        """(handle, name) of the window a step is about."""
        name, number = step.get("app"), step.get("window")
        if number is not None:
            h = next((h for h, n in self.host.desktop.numbers.items() if n == number), None)
            if h and u.IsWindow(h):
                return h, f"window {number}"
            raise Trouble(f"there is no window {number}")
        if name and not re.fullmatch(IT + "|current|current window", str(name).casefold()):
            hit = self.match(name, but)
            if hit is None and open:
                try:
                    return self.host.desktop.open(str(name)).at["window_id"], name
                except Exception as e:
                    raise Trouble(f"{name} is not open, and I could not open it ({e})")
            if hit is None:
                raise Trouble(f"{name} is not open in a window of its own; it may be a tab in the background")
            return hit[0], name
        h = window.at["window_id"] if window else self.host.desktop.front
        if not h or not u.IsWindow(h):
            raise Trouble("there is no window in front")
        return h, "it"

    def front(self, h):
        """In front of everything, and the one the next request is about."""
        if h and self.host.hands:
            pid = w.DWORD()
            u.GetWindowThreadProcessId(h, c.byref(pid))
            self.host.hands.call("bring_to_front", pid=pid.value, window_id=h)
            self.host.desktop.front = h

    # ---- windows --------------------------------------------------------------
    def keep(self):
        """Remember how all windows are now, for undo."""
        import win32gui
        self.layouts = self.layouts[-9:] + [[(x[0], "small" if u.IsIconic(x[0]) else "full" if u.IsZoomed(x[0]) else "normal", rect(x[0], True), win32gui.GetWindowPlacement(x[0])[4]) for x in self.windows()]]

    def place(self, h, to, screen=None):
        area = pc.pick_screen(pc.screens(), pc.screen_of(h), screen) if screen else next(s for s in pc.screens() if s[0] == pc.screen_of(h))
        r = area[2]
        wide, high, part = r.right - r.left, r.bottom - r.top, SPOTS[to]
        if part is None:                        # centre: as big as it is, unless that fills the screen
            a = rect(h, True)
            x, y = (min(a[2] - a[0], wide), min(a[3] - a[1], high)) if not u.IsZoomed(h) and not u.IsIconic(h) else (wide, high)
            x, y = x if x < .9 * wide else round(.7 * wide), y if y < .92 * high else round(.85 * high)
            box = r.left + (wide - x) // 2, r.top + (high - y) // 2, r.left + (wide + x) // 2, r.top + (high + y) // 2
        else:
            box = r.left + round(part[0] * wide), r.top + round(part[1] * high), r.left + round(part[2] * wide), r.top + round(part[3] * high)
        over = put(h, box, area)
        lift(h)
        return over if part else (0, 0)

    def do_snap(self, step, window):
        to = re.sub(r" (?:half|side|corner)$", "", str(step.get("to") or "left").casefold())
        to = SPOT.get(to, to)
        h, name = self.pick(step, window, open=True)
        if to not in SPOTS:
            raise Trouble(f"I cannot put a window at {to!r}; it can be {listed(SPOTS)}")
        self.keep()
        if max(self.place(h, to, step.get("screen"))) > 12:
            return f"{name.capitalize()} is there, but it does not go any smaller, so it sticks out a little."

    def do_arrange(self, step, window):
        apps = step.get("apps") or []
        if len(apps) not in ROWS:
            raise Trouble("I can put two, three or four windows side by side")
        self.keep()
        found = []
        for a in apps:
            found.append(self.pick(dict(app=a) if isinstance(a, str) else dict(window=a), window, [h for h, _ in found], open=True))
        home, over = pc.screen_of(found[0][0]), []
        if len({h for h, _ in found}) < len(found):
            raise Trouble("those are in the same window; one of them has to be moved into its own first")
        for (h, name), to in zip(found, ROWS[len(found)]):
            if pc.screen_of(h) != home:         # all on the screen the first one is on
                r = next(s for s in pc.screens() if s[0] == home)
                put(h, (r[2].left + 40, r[2].top + 40, r[2].left + 900, r[2].top + 700), r)
            over += [name] if max(self.place(h, to)) > 12 else []
        if over:
            return f"They are side by side, but {listed(over)} does not go any smaller, so they overlap a little."

    def do_desktop(self, step, window):
        open_ = [x[0] for x in self.windows() if not u.IsIconic(x[0])]
        if not open_:
            return "The desktop is already showing."
        self.keep()
        for h in open_:
            u.ShowWindowAsync(h, 7)             # small, and without waking up the next one
        until(lambda: all(u.IsIconic(h) for h in open_), 1)
        left = [h for h in open_ if u.IsWindow(h) and not u.IsIconic(h)]
        if len(left) == len(open_):
            raise Trouble("the windows did not go away")
        if left:
            return f"{len(left)} of {len(open_)} windows do not let themselves be hidden."

    def do_undo(self, step, window):
        import win32gui
        if not self.layouts:
            raise Trouble("there is no earlier layout to go back to")
        was, back = self.layouts.pop(), []
        state = lambda h: "small" if u.IsIconic(h) else "full" if u.IsZoomed(h) else "normal"
        for h, how, box, normal in reversed(was):       # the lowest first, so the front one ends up in front
            if not u.IsWindow(h) or (state(h), rect(h, True)) == (how, box):
                continue
            back.append((h, how, box))
            if how == "small":
                u.ShowWindowAsync(h, 7)
                continue
            if how == "full":
                win32gui.SetWindowPlacement(h, (4, 3, (-1, -1), (-1, -1), normal))
            else:
                put(h, box, next((s for s in pc.screens() if s[1].left <= (box[0] + box[2]) // 2 < s[1].right and s[1].top <= (box[1] + box[3]) // 2 < s[1].bottom), None))
            lift(h)
        if not until(lambda: all(state(h) == how for h, how, _ in back), 1):
            raise Trouble("not every window went back to where it was")
        front = next((h for h, how, *_ in was if how != "small" and u.IsWindow(h)), None)
        if any(front == b[0] for b in back):
            self.front(front)

    def do_top(self, step, window):
        h, _ = self.pick(step, window)
        on = str(step.get("to") or "on") != "off"
        u.SetWindowPos(h, H(-1 if on else -2), 0, 0, 0, 0, 0x4013)
        if not until(lambda: bool(u.GetWindowLongW(h, -20) & 8) == on, .4):
            raise Trouble("Windows did not change that for this window")

    @staticmethod
    def spaces():
        """(which virtual desktop is showing, how many there are)."""
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SPACES) as key:
            every, now = (winreg.QueryValueEx(key, x)[0] or b"" for x in ("VirtualDesktopIDs", "CurrentVirtualDesktop"))
        every = [every[i:i + 16] for i in range(0, len(every), 16)]
        return (every.index(now) if now in every else 0), max(1, len(every))

    @staticmethod
    def press(*codes):
        """Real keys, for the few things Windows offers no other way."""
        for x in codes:
            u.keybd_event(x, 0, 1 if 0x21 <= x <= 0x2E or x == 0x5B else 0, 0)
        for x in reversed(codes):
            u.keybd_event(x, 0, 3 if 0x21 <= x <= 0x2E or x == 0x5B else 2, 0)

    def do_space(self, step, window):
        to, (at, n) = str(step.get("to") or "next"), self.spaces()
        if to != "new" and (at + 1 >= n if to == "next" else at < 1):
            raise Trouble("there is only one virtual desktop; say new desktop to make another" if n < 2 else f"there is no {to} desktop")
        self.keys(0x5B, 0x11, dict(new=0x44, next=0x27).get(to, 0x25))
        if not until(lambda: self.spaces() != (at, n), 1.5, .03):
            raise Trouble("the desktop did not change")

    # ---- clipboard ------------------------------------------------------------
    def selected(self, window):
        """The selected text in a window, read in the background."""
        a = page.client()
        if hasattr(window, "tap"):
            row = window.cursor()
            spots = [x for x in (row and row["el"], window.doc) if x]
        else:
            found = a.ElementFromHandle(window.at["window_id"]).FindAll(4, a.CreatePropertyCondition(30040, True))
            spots = sorted([found.GetElement(i) for i in range(min(found.Length, 40))], key=lambda e: not e.CurrentHasKeyboardFocus)
        for el in spots:
            try:
                parts = el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).GetSelection()
                text = "\n".join(parts.GetElement(i).GetText(200_000) for i in range(parts.Length))
            except (page.comtypes.COMError, ValueError, AttributeError):
                continue
            if text.strip():
                return text.replace("\r\n", "\n").replace("\r", "\n")
        return "" if hasattr(window, "tap") else self.old_box(window.at["window_id"])

    @staticmethod
    def old_box(h):
        """The same for the plain text boxes of older apps, which only answer the old questions."""
        kids, ask = [], lambda box, m, a=0, b=0: u.SendMessageTimeoutW(box, m, a, b, 2, 200, c.byref(c.c_size_t()))
        u.EnumChildWindows(H(h), native.PROC(lambda x, _: kids.append(x) or True), 0)
        for box in kids:
            kind = native.kind(box).upper()
            if "EDIT" in kind and "RICH" not in kind and u.IsWindowVisible(box) and not u.GetWindowLongW(box, -16) & 0x20:      # never a password box
                a, b, text = w.DWORD(), w.DWORD(), c.create_unicode_buffer(100_000)
                ask(box, 0xB0, c.addressof(a), c.addressof(b))
                if b.value > a.value and ask(box, 0xD, 100_000, c.addressof(text)):
                    return text.value[a.value:b.value].replace("\r\n", "\n")
        return ""

    def words(self, id, window):
        """The text of one control."""
        row = window and window.rows.get(id)
        if not row:
            raise Trouble(f"there is no control with id {id}")
        if row.get("is_password"):
            raise Trouble("that is a password box, so I do not read it")
        return (row.get("el") is not None and page.written(row["el"])) or str(row.get("value") or row.get("label") or "")

    def do_copy(self, step, window):
        if window is None and not step.get("text"):
            raise Trouble("there is no window in front to copy from")
        text = str(step["text"]) if step.get("text") else self.words(step["id"], window) if step.get("id") is not None else self.selected(window)
        if not text.strip():
            raise Trouble("nothing is selected, as far as this window says")
        self.clip.text(text)

    def do_clipboard(self, step, window):
        kind, text = self.clip.look()
        if kind in ("text", "files"):           # the call log must never hold this, so it is only told where the host can leave it out
            if not hasattr(self.host, "private"):
                return f"A text of {len(text.split())} words is copied." if kind == "text" else f"{len(text.splitlines())} files are copied."
            self.host.private()
        return dict(text=f"The clipboard says: {text[:4000]}", files=f"These files are copied: {listed(os.path.basename(x) for x in text.splitlines())}", picture="A picture is copied.",
                    private="Something private is copied, so I did not read it.").get(kind, "The clipboard is empty.")

    def do_read(self, step, window):
        if window is None:
            raise Trouble("there is no window in front to read from")
        text = self.words(step["id"], window) if step.get("id") is not None else self.selected(window)
        if not text.strip():
            raise Trouble("nothing is selected, as far as this window says")
        if not step.get("aloud"):
            return text[:6000]
        self.host.say(text[:3000])

    def do_paste(self, step, window):
        if window is None:
            raise Trouble("there is no window in front to paste into")
        n, (kind, text), past = int(step.get("n") or 1), self.clip.look(), list(self.clip.past)
        if n > 1:
            past = past if kind == "text" else [None] + past
            if len(past) < n:
                raise Trouble("nothing was copied before that since I started")
            kind, text = "text", past[n - 1]
        if kind == "nothing":
            raise Trouble("the clipboard is empty")
        web = hasattr(window, "tap")
        row = window.rows.get(step["id"]) if step.get("id") is not None else window.read().cursor() if web else None
        if web and row is None:
            raise Trouble("the cursor is in no box; click into one first")
        if self.host.terppilot.risk(dict(do="type", text="", id=row and row.get("id", step.get("id"))), window):       # a terminal runs what is typed into it
            if not self.host.approve(f"Paste the copied {'text, ' + str(len(text.splitlines())) + ' lines,' if kind == 'text' else kind} into {row and row.get('label') or window.app or 'the terminal'}"):
                raise Declined("the user said no, so nothing was pasted")
        if web:
            if step.get("id") is not None:
                window.tap(*window.point(row))
                time.sleep(.06)
            had, flat = window.value_of(row), lambda x: "".join(str(x).split())
            if kind == "text" and len(text) <= 1000:        # typed, so it needs no clipboard and stays in the background
                window.write(text, window.lines(row))
            else:
                if n > 1:
                    self.clip.text(text)
                window.chord("ctrl+v")
            if not until(lambda: (flat(text)[:4000] in flat(window.value_of(row))) if kind == "text" else window.value_of(row) != had, 1.5 + len(text) / 1000, .03):
                raise Trouble("I pasted, but the box does not show it" if kind == "text" else "I pasted it, but cannot see from here whether it arrived")
            return
        if n > 1 or kind != "text":
            if n > 1:
                self.clip.text(text)
            r = self.host.hands.call("hotkey", **window.at, keys=["ctrl", "v"])
        else:
            r = self.host.hands.call("type_text", **window.at, text=text)
        if not r["ok"]:
            raise Trouble(r["text"][:200])
        if kind == "text" and not until(lambda: " ".join(text.split())[:60] in " ".join(window.read().text.split()), 1.5, .05):
            raise Trouble("I pasted, but the window does not show it")

    # ---- files ----------------------------------------------------------------
    def do_find(self, step, window):
        kind, where = str(step.get("kind") or ""), step.get("in")
        if not where and re.match(r"(?:screen ?)?recording|screen ?shot", kind) and self.files.places.get(name := "recordings" if "rec" in kind else "screenshots"):
            where = name                        # he means the folder these go to, not every video there is
        hits, n, behind = self.files.find(step.get("words"), kind, where, step.get("when"))
        if not hits and not kind:               # he said no kind, and no file is called that: perhaps a folder is
            hits, n, behind = self.files.find(step.get("words"), "folder", where, step.get("when"))
        name, near = None, []
        if not hits and not behind and step.get("words") and kind in ("", "folder"):       # nothing is called that, but perhaps it was only misheard
            called = self.files.folders(where)
            name = soundalike.nearest(step["words"], called)
            if name:
                hits, n, behind = self.files.find(name, "folder", where, step.get("when"))
            else:
                near = soundalike.perhaps(step["words"], called)
        self.found, self.fresh = [p for p, *_ in hits], time.time()
        self.guess = self.found if name else None
        late = f" I am still looking through {listed(os.path.basename(b) for b in behind)}." if behind else ""
        if not hits:
            raise Trouble(f"I found no {step.get('kind') or 'file'} like that in {step.get('in') or 'the usual folders'}" + (f"; folders that sound a little like it: {listed(near)}. Ask which one he means" if near else "") + (";" + late if late else ""))
        if step.get("open") and name and not soundalike.same(step["words"], name):
            raise Trouble(f"I found no folder called {step['words']}, so nothing was opened. {os.path.basename(self.found[0])} sounds like it. Ask whether he means that one")
        if step.get("open"):
            return self.open(self.found[0]) or f"Opened {os.path.basename(self.found[0])}, from {ago(hits[0][2])}."
        rows = [f"{i}. {os.path.basename(p)}, {'' if os.path.isdir(p) else size(b) + ', '}{ago(t)}, in {os.path.basename(os.path.dirname(p))}" for i, (p, b, t) in enumerate(hits[:5], 1)]
        return (f"Found it: {rows[0][3:]}." if n == 1 else f"Found {n}. " + ". ".join(rows) + ".") + late

    def open(self, path):
        ext = os.path.splitext(path)[1].casefold()
        if not os.path.isdir(path) and (ext in RUNS or c.WinDLL("shlwapi").AssocIsDangerous(w.LPCWSTR(ext))):         # Windows calls a name without an ending dangerous, and folders have none
            if not self.host.approve(f"Run {os.path.basename(path)}", "This file is a program"):
                raise Declined("the user said no, so it was not opened")
        before, stem = {x[0]: x[3] for x in self.windows()}, os.path.splitext(os.path.basename(path))[0].casefold()[:30]
        os.startfile(path)
        new = lambda: next((x[0] for x in self.windows() if x[0] not in before or before[x[0]] != x[3] and stem in x[3].casefold()), None)
        if not until(new, 6, .04):
            return f"Windows took {os.path.basename(path)}, but no window has come up for it yet. Do not open it again: that would open it twice."
        self.front(new())

    def enter(self, window, label):
        """Double-click for File Explorer: opens what is shown there under this name. A folder opens in the same window; a file has the same question before it as anywhere else."""
        out = []

        def go():                               # Explorer only says which tab is showing to a thread of the old kind, and the others here are not
            try:
                out.append(self.step_in(window.at["window_id"], label))
            except Exception as e:
                out.append(e)
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(12)
        if not out:
            raise Trouble("File Explorer does not answer")
        if isinstance(out[0], Trouble):
            raise out[0]
        if isinstance(out[0], Exception):
            raise Trouble("File Explorer did not let me do that")
        return self.open(out[0]) if out[0] else None

    @staticmethod
    def step_in(h, label):
        """Goes into the folder of this name in the tab that is showing. For anything else its path comes back, and nothing was opened."""
        import pythoncom
        import win32com.client
        from win32com.shell import shell as com
        pythoncom.CoInitialize()
        try:
            name, top = label.casefold(), pythoncom.MakeIID("{4C96BE40-915C-11CF-99D3-00AA004AE837}")
            u.FindWindowExW.restype, u.FindWindowExW.argtypes = H, [H, H, w.LPCWSTR, w.LPCWSTR]
            front = u.FindWindowExW(h, None, "ShellTabWindowClass", None)       # the tab that is showing comes first
            x = None
            for one in win32com.client.Dispatch("Shell.Application").Windows():       # each tab counts as a window of its own here
                try:
                    if int(one.HWND) == h and one._oleobj_.QueryInterface(pythoncom.IID_IServiceProvider).QueryService(top, com.IID_IShellBrowser).GetWindow() == front:
                        x = one
                except (pythoncom.com_error, AttributeError):   # one that is just closing
                    continue
            if x is None:
                raise Trouble("I cannot tell which folder is showing")
            hits = [i for i in x.Document.Folder.Items() if name and name in (str(i.Name).casefold(), os.path.basename(str(i.Path)).casefold())]
            if len(hits) != 1:
                raise Trouble(f"{label!r} is there more than once" if hits else f"I do not see {label!r} in this folder")
            path = str(hits[0].Path)
            if not hits[0].IsFolder or os.path.isfile(path):    # Windows counts a zip as a folder
                return path
            x.Navigate2(path)

            def arrived():
                try:
                    return os.path.normcase(str(x.Document.Folder.Self.Path)) == os.path.normcase(path)
                except (pythoncom.com_error, AttributeError):   # between two folders
                    return False
            if not until(arrived, 4, .05):
                raise Trouble(f"{label} did not open")
            return None
        finally:
            x = one = hits = None               # let go of Explorer before COM ends
            pythoncom.CoUninitialize()

    def allowed(self, how, what, to="", paths=()):
        """His own words were clear, or he says yes now."""
        if (self.guess is not None and self.guess is self.found or not clear(how, self.host.said or "", to, paths)) and not self.host.approve(what):      # a name that was only guessed is never clear
            raise Declined("the user said no, so nothing was changed")

    def do_file(self, step, window):
        n, how, to = step.get("n") or 1, str(step.get("how") or "open"), str(step.get("to") or "").strip()
        try:
            paths = self.found[:] if n == "all" else [self.found[int(i) - 1] for i in (n if isinstance(n, list) else [n]) if int(i) > 0]
        except IndexError:
            paths = []
        if not paths:
            raise Trouble("there is no such file in what I found; use find first")
        gone = [p for p in paths if not os.path.exists(p)]
        if gone:
            raise Trouble(f"{os.path.basename(gone[0])} is not there any more")
        paths = list(dict.fromkeys(paths))
        if to and how in ("move", "copy") and len({os.path.basename(p).casefold() for p in paths}) < len(paths):       # the second would replace the first
            raise Trouble("some of these have the same name, so they cannot all go into one folder; nothing was changed. Take them one at a time")
        self.fresh, names = time.time(), listed(os.path.basename(p) for p in paths)
        if how == "open":
            return self.open(paths[0])
        if how == "show":
            return self.show(paths[0])
        if how == "copy" and not to:
            return self.clip.files(paths)
        if how == "delete":
            if not self.host.approve(f"Move {len(paths)} things to the Recycle Bin" if len(paths) > 1 else f"Move {names} to the Recycle Bin", names[:500]):
                raise Declined("the user said no, so nothing was deleted")
            for p in paths:
                recycle(p)
            return None
        if how == "rename":
            old = paths[0]
            end = os.path.splitext(old)[1]
            to += end if not to.casefold().endswith(end.casefold()) and os.path.isfile(old) else ""
            if not to.strip(". ") or re.search(r'[<>:"/\\|?*\x00-\x1f]', to):
                raise Trouble(f"{to!r} cannot be a file name")
            self.allowed("rename", f"Rename {os.path.basename(old)} to {to}", os.path.splitext(to)[0])
            self.carry(old, os.path.join(os.path.dirname(old), to), True)
            return None
        if how not in ("move", "copy"):
            raise Trouble(f"I cannot {how!r} a file")
        folder = self.files.where(to)[0]
        if not folder.is_dir():
            if not folder.parent.is_dir():
                raise Trouble(f"there is no folder {to!r}")
        if how == "move":
            self.allowed("move", f"Move {names[:200]} to {folder.name}", folder.name, paths)
        folder.mkdir(exist_ok=True)
        for p in paths:
            self.carry(p, str(folder / os.path.basename(p)), how == "move")

    def carry(self, a, b, move):
        """Move, rename or copy one thing. What is already there is never replaced without a yes, and then it goes to the Recycle Bin."""
        same, into = os.path.normcase(a) == os.path.normcase(b) or os.path.exists(b) and os.path.samefile(a, b), None
        if same and not move:                   # a copy beside the original needs a name of its own
            stem, end = (a, "") if os.path.isdir(a) else os.path.splitext(a)
            b, same = next(x for x in (f"{stem} - Copy{f' ({n})' * (n > 1)}{end}" for n in itertools.count(1)) if not os.path.exists(x)), False
        if os.path.isdir(a) and (os.path.normcase(b) + os.sep).startswith(os.path.normcase(a) + os.sep) and not same:
            raise Trouble("a folder cannot go into itself")
        if not same and (os.path.normcase(os.path.realpath(a)) + os.sep).startswith(os.path.normcase(os.path.realpath(b)) + os.sep):      # replacing it would throw away the very thing that is to go there
            raise Trouble(f"it lies inside the {os.path.basename(b)} it would replace, so I left both as they are")
        if os.path.exists(b) and not same:
            if not self.host.approve(f"Replace {os.path.basename(b)} in {os.path.basename(os.path.dirname(b))}", "The old one goes to the Recycle Bin"):
                raise Declined(f"{os.path.basename(b)} already exists there, so I left both as they are")
            into, b = b, os.path.join(os.path.dirname(b), f"~{uuid.uuid4().hex[:12]}{os.path.splitext(b)[1]}")       # the old one goes only once the new one is there
        size_, far, self.halt = os.path.getsize(a), os.path.splitdrive(a)[0].casefold() != os.path.splitdrive(b)[0].casefold(), False
        begun = False                           # only what this copy itself made may be cleared away when it fails
        try:
            if move and not far:
                os.rename(a, b)
            elif os.path.isdir(a):
                os.mkdir(b)
                begun = True
                shutil.copytree(a, b, dirs_exist_ok=True)
            else:
                with open(a, "rb") as x, open(b, "xb") as y:
                    begun = True
                    while piece := x.read(1 << 23):
                        if self.halt:
                            raise Trouble("stopped; the original is untouched")
                        y.write(piece)
                shutil.copystat(a, b)
        except (OSError, Trouble) as e:
            if begun:
                shutil.rmtree(b, True) if os.path.isdir(b) else os.path.exists(b) and os.remove(b)
            raise e if isinstance(e, Trouble) else Trouble("another program has that file open" if getattr(e, "winerror", 0) == 32 else f"Windows said no: {e.strerror or e}")
        if not os.path.exists(b) or os.path.isfile(b) and os.path.getsize(b) != size_ or move and not far and not same and os.path.exists(a):
            raise Trouble("it did not arrive as it should")
        if into:
            try:
                recycle(into)
                os.rename(b, into)
            except (OSError, Trouble) as e:     # back to how it was
                if move and not far:
                    os.rename(b, a)
                else:
                    shutil.rmtree(b, True) if os.path.isdir(b) else os.remove(b)
                raise e if isinstance(e, Trouble) else Trouble(f"Windows said no: {e.strerror or e}")
            b = into
        if move and far:
            if os.path.isdir(a):
                raise Trouble("I copied the folder to the other drive and left the old one where it is")
            os.remove(a)
        if move:
            self.found = [b if x == a else x for x in self.found]
        self.files.dirty |= {os.path.dirname(a), os.path.dirname(b)}

    def show(self, path):
        """Its folder, with the file picked out."""
        page.client()
        shell.ILCreateFromPathW.restype, shell.ILCreateFromPathW.argtypes = P, [w.LPCWSTR]
        item = shell.ILCreateFromPathW(path)
        if not item:
            raise Trouble("Windows does not know that file")
        shell.SHOpenFolderAndSelectItems(P(item), 0, None, 0)
        shell.ILFree(P(item))
        name = os.path.basename(os.path.dirname(path)).casefold()
        there = lambda: next((x[0] for x in self.windows() if x[2].casefold() == "explorer.exe" and name in x[3].casefold() and native.kind(x[0]) == "CabinetWClass"), None)
        if not until(there, 5, .05):
            raise Trouble("the folder did not open")
        self.front(there())

    # ---- screen ---------------------------------------------------------------
    def do_shot(self, step, window):
        of, at = step.get("of") or ("control" if step.get("id") is not None else "screen"), pc.screens()
        if of == "area" and step.get("id") is None:
            native.launch("ms-screenclip:")         # Windows' own way to draw a box; it copies and saves by itself
            return "Draw a box around what you want."
        h = None if window is None and not step.get("app") and of != "window" else self.pick(step, window)[0]
        name = next((nice(x[2]) for x in self.windows() if x[0] == h), "Window")
        if step.get("id") is not None or isinstance(of, list):
            r = rect(h, True)
            if isinstance(of, list):                # 0 to 1000 across the window, as for drawing
                x, y, wide, high = (float(v) / 1000 for v in of)
                a = [round((r[2] - r[0]) * v) for v in (x, x + wide)] + [round((r[3] - r[1]) * v) for v in (y, y + high)]
                box = a[0], a[2], a[1], a[3]
            else:
                row = window.rows.get(step["id"]) or {}
                f = row.get("frame")
                spot = (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else row.get("at") if len(row.get("at") or ()) == 4 else None
                if not spot:
                    raise Trouble("I do not know where that is in the window")
                box = spot[0] - r[0], spot[1] - r[1], spot[2] - r[0], spot[3] - r[1]
            im = picture(h).crop([max(0, int(v)) for v in box])
        elif of == "window":
            im = picture(h)
        else:
            s = next(x for x in at if x[0] == pc.screen_of(h)) if h else next(x for x in at if x[3])
            s = s if of == "screen" or len(at) < 2 else pc.pick_screen(at, s[0], of)
            im, name = picture(box=(s[1].left, s[1].top, s[1].right, s[1].bottom)), "Screen"
        folder = self.files.places["screenshots"][0]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{time.strftime('%Y-%m-%d %H-%M-%S')} {name}.png"
        self.clip.image(im)
        im.save(path, "PNG", compress_level=1)
        if path.stat().st_size < 100:
            raise Trouble("the picture was not saved")
        self.found, self.fresh = [str(path)], time.time()

    def button(self, name):
        """One of the buttons in OBS' own window. They work in the background, and need no password and no hotkey."""
        a = page.client()
        for x in self.windows():
            if x[2].casefold() == self.obs[0]:
                e = a.ElementFromHandle(x[0]).FindFirst(4, a.CreatePropertyCondition(30011, self.obs[1] + name))
                if e:
                    return e
        return None

    def do_record(self, step, window):
        to, b = str(step.get("to") or "start"), self.button("recordButton")
        if b is None:
            raise Trouble("OBS is open but hidden, so I cannot reach its record button; bring its window up once" if any(p[1].casefold() == self.obs[0] for p in procs()) else "OBS is not open")
        press = lambda e: e.GetCurrentPattern(10000).QueryInterface(page.U.IUIAutomationInvokePattern).Invoke()
        on = lambda: b.CurrentName.startswith("Stop Rec")
        if to in ("start", "stop"):
            if on() == (to == "start"):
                return "It is already recording." if to == "start" else "It is not recording."
            press(b)
            if not until(lambda: on() == (to == "start") and "ing..." not in b.CurrentName, 6, .05):
                raise Trouble("OBS did not " + to + " recording; look at its window, it may be asking something")
            if to == "stop" and (hits := self.files.find(kind="video", where="recordings", when="just now")[0] if self.files.places.get("recordings") else []):
                self.found, self.fresh = [hits[0][0]], time.time()
                return f"Stopped. The recording is {os.path.basename(hits[0][0])}, {size(os.path.getsize(hits[0][0]))}."
            return None
        if not on():
            raise Trouble("OBS is not recording")
        p = self.button("pauseRecordButton")
        if p is None:
            raise Trouble("OBS offers no pause with its current recording settings")
        paused = lambda: p.CurrentName.startswith("Unpause") or bool(p.GetCurrentPropertyValue(30086) == 1)
        if paused() != (to == "pause"):
            press(p)
            if not until(lambda: paused() == (to == "pause"), 3, .05):
                raise Trouble("OBS did not " + to)

    # ---- sound and looks ------------------------------------------------------
    def do_output(self, step, window):
        every, to = self.sound.all(0), simple(step.get("to") or "")
        if not to:
            return f"Sound plays on {listed(n for _, n, on in every if on)}." + (f" There is also {listed(n for _, n, on in every if not on)}." if len(every) > 1 else "")
        hits = [d for d in every if to in simple(d[1])] or [d for d in every if set(to.split()) & (set(simple(d[1]).split()) - {"audio", "device", "high", "definition"})] or \
               ([d for d in every if not d[2]] if to in ("other", "the other one", "other one") and len(every) == 2 else [])
        if len(hits) != 1:
            raise Trouble(("more than one device fits: " if hits else f"there is no {step['to']}; there is ") + listed(n for _, n, _ in hits or every))
        self.sound.use(hits[0][0])
        if not until(lambda: any(on and id == hits[0][0] for id, _, on in self.sound.all(0)), .6, .03):
            raise Trouble("Windows did not switch to it")

    def do_app(self, step, window):
        want, to = simple(step.get("app") or ""), str(step.get("to")).casefold()
        want = ALIAS.get(want, want)
        every = [(simple(program(pid)), v) for pid, v in self.sound.apps()]
        mine = [v for n, v in every if n and want and (want == n or want in n.split() or want.replace(" ", "") == n)]
        if not mine:
            raise Trouble(f"{step.get('app')} is not making any sound; what is: {listed(sorted({nice(n) for n, _ in every if n}))}")
        if to == "none":
            return f"{nice(want)} is at {100 * mine[0].GetMasterVolume():.0f} percent" + (", muted." if mine[0].GetMute() else ".")
        for v in mine:
            if to in ("mute", "unmute"):
                v.SetMute(to == "mute", None)
                if bool(v.GetMute()) != (to == "mute"):
                    raise Trouble("its sound did not change")
                continue
            now = v.GetMasterVolume()
            try:
                goal = now * 1.35 + .05 if to == "louder" else now * .65 if to == "quieter" else float(to.strip("% ")) / 100
            except ValueError:
                raise Trouble(f"{to!r} is not a volume")
            goal = max(0, min(1, goal))
            v.SetMasterVolume(goal, None)
            if goal:
                v.SetMute(False, None)
            if abs(v.GetMasterVolume() - goal) > .02:
                raise Trouble("its volume did not change")

    def do_mic(self, step, window):
        m, to = self.sound.mic(), step.get("to")
        if to not in ("mute", "unmute"):
            return "Your microphone is muted." if m.GetMute() else "Your microphone is on."
        m.SetMute(to == "mute", None)
        if bool(m.GetMute()) != (to == "mute"):
            raise Trouble("the microphone did not change")
        if to == "mute":
            return "Your microphone is muted everywhere, so I cannot hear you now either."

    def do_theme(self, step, window):
        light = int(str(step.get("to")) == "light")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, LOOKS, 0, winreg.KEY_ALL_ACCESS) as key:
            for x in ("AppsUseLightTheme", "SystemUsesLightTheme"):
                winreg.SetValueEx(key, x, 0, winreg.REG_DWORD, light)
            if any(winreg.QueryValueEx(key, x)[0] != light for x in ("AppsUseLightTheme", "SystemUsesLightTheme")):
                raise Trouble("Windows did not keep the setting")
        name = c.create_unicode_buffer("ImmersiveColorSet")
        threading.Thread(target=lambda: u.SendMessageTimeoutW(H(0xFFFF), 0x1A, 0, c.addressof(name), 2, 200, c.byref(c.c_size_t())), daemon=True).start()      # so open apps change now

    @staticmethod
    def lamps():
        """The screens that let the PC change their brightness: [(now, highest, set)]."""
        d, out = c.WinDLL("dxva2"), []

        class Lamp(c.Structure):
            _fields_ = [("h", P), ("name", w.WCHAR * 128)]
        for s in pc.screens():
            n = w.DWORD()
            d.GetNumberOfPhysicalMonitorsFromHMONITOR(P(s[0]), c.byref(n))
            every = (Lamp * n.value)()
            d.GetPhysicalMonitorsFromHMONITOR(P(s[0]), n.value, every)
            for x in every:
                lo, now, hi = w.DWORD(), w.DWORD(), w.DWORD()
                if d.GetMonitorBrightness(P(x.h), c.byref(lo), c.byref(now), c.byref(hi)) and hi.value:
                    out.append((now.value, hi.value, lambda v, h=x.h: d.SetMonitorBrightness(P(h), v)))
        return out

    def do_brightness(self, step, window):
        every, to = self.lamps(), str(step.get("to") or "")
        if not every:
            raise Trouble("your screens do not let Windows change their brightness; DDC/CI can be switched on in the screen's own menu")
        if not to:
            return "Your screens are at " + listed(f"{100 * now / top:.0f} percent" for now, top, _ in every) + "."
        want = []
        for now, top, put_ in every:
            at = 100 * now / top
            want.append(round(max(0, min(100, at + 20 if to in ("up", "louder", "brighter") else at - 20 if to in ("down", "quieter", "darker") else float(to.strip("% ")))) * top / 100))
            put_(want[-1])
        if not until(lambda: all(abs(x[0] - v) <= 1 for x, v in zip(self.lamps(), want)), 1, .08):
            raise Trouble("the screen did not take the new brightness")

    # ---- the PC ---------------------------------------------------------------
    @staticmethod
    def most(rows, n=3):
        """The biggest by program: [(name, amount)]."""
        total = collections.Counter()
        for name, amount in rows:
            total[nice(name)] += amount
        return total.most_common(n)

    def busy(self):
        """Is the PC about to go down? "Stop" keeps it on."""
        return time.time() - self.down < 12

    def load(self):
        a, t = procs(), time.perf_counter()
        time.sleep(.12)
        b, real = procs(), (time.perf_counter() - t) * 1e7 * os.cpu_count()
        old = {p[0]: p[2] for p in a}
        used = [(p[1], 100 * (p[2] - old[p[0]]) / real) for p in b if p[0] in old and p[0]]
        top = [x for x in self.most(used) if x[1] >= 1]
        return f"The processor is at {min(100, sum(x for _, x in used)):.0f} percent" + (", mostly " + listed(f"{n} with {x:.0f}" for n, x in top) if top else "") + "."

    def memory(self):
        import psutil
        m, top = psutil.virtual_memory(), self.most([(p[1], p[3]) for p in procs() if p[0]])
        return f"{(m.total - m.available) / 2**30:.0f} of {m.total / 2**30:.0f} gigabytes of memory are in use, most by " + listed(f"{n} with {x / 2**30:.1f}" for n, x in top) + "."

    def graphics(self):
        try:
            import pynvml as n
            n.nvmlInit()
            h = n.nvmlDeviceGetHandleByIndex(0)
            m, use, heat = n.nvmlDeviceGetMemoryInfo(h), n.nvmlDeviceGetUtilizationRates(h).gpu, n.nvmlDeviceGetTemperature(h, 0)
        except Exception:
            raise Trouble("I cannot read the graphics card here")
        try:
            top = [x for x in self.most([(program(p.pid) or "something else", p.smUtil) for p in n.nvmlDeviceGetProcessUtilization(h, int((time.time() - 2) * 1e6)) if p.smUtil <= 100], 2) if x[1] >= 2]
        except n.NVMLError:                     # nothing used it in the last moment
            top = []
        return f"The graphics card is at {use} percent and {heat} degrees, with {m.used / 2**30:.0f} of {m.total / 2**30:.0f} gigabytes used" + (", busiest with " + listed(x for x, _ in top) if top else "") + "."

    def do_pc(self, step, window):
        about = str(step.get("about") or "all").casefold()
        if about in ("cpu", "processor"):
            return self.load()
        if about in ("memory", "ram"):
            return self.memory()
        if about in ("gpu", "graphics", "graphics card"):
            return self.graphics()
        if about in ("disk", "space", "storage"):
            drives = [f"{x}:\\" for i, x in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if k.GetLogicalDrives() >> i & 1 and k.GetDriveTypeW(f"{x}:\\") == 3]
            return "Free space: " + listed(f"{size(shutil.disk_usage(d).free)} of {size(shutil.disk_usage(d).total)} on {d[0]}" for d in drives) + "."
        if about == "battery":
            import psutil
            b = psutil.sensors_battery()
            return "This PC has no battery." if b is None else f"The battery is at {b.percent:.0f} percent" + (", charging." if b.power_plugged else f", good for about {b.secsleft // 3600} hours and {b.secsleft // 60 % 60} minutes." if b.secsleft > 0 else ".")
        if about in ("network", "internet", "wifi"):
            page.client()
            net = page.comtypes.client.CreateObject("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}", dynamic=True)
            return "You are online." if net.IsConnectedToInternet else "The network is on, but there is no internet." if net.IsConnected else "You are offline."
        if about == "uptime":
            k.GetTickCount64.restype = c.c_ulonglong
            m = k.GetTickCount64() // 60000
            return "The PC has been on for " + (f"{m // 1440} days and {m // 60 % 24} hours." if m >= 2880 else f"{m // 60} hours and {m % 60} minutes." if m >= 60 else f"{m} minutes.")
        hung = [nice(x[2]) for x in self.windows() if u.IsHungAppWindow(x[0])]
        try:
            card = " " + self.graphics()
        except Trouble:
            card = ""
        return (f"{listed(hung)} is not responding. " if hung else "") + self.load() + " " + self.memory() + card

    def do_force_close(self, step, window):
        """End a stuck app, and what it started. Never Windows itself, and never this program."""
        h, name = self.pick(step, window)
        pid = w.DWORD()
        u.GetWindowThreadProcessId(h, c.byref(pid))
        exe, every, mine = program(pid.value), procs(), {pid.value}
        if simple(exe) in KEEP or pid.value == os.getpid() or not self.host.desktop.allowed(pid.value):
            raise Trouble(f"I do not end {nice(exe) if exe else 'that'}; Windows needs it")
        for _ in range(4):
            mine |= {p[0] for p in every if p[4] in mine and simple(p[1]) not in KEEP and p[0] != os.getpid()}
        if not self.host.approve(f"Force {nice(exe)} to close", "It is not responding" if u.IsHungAppWindow(h) else "Anything unsaved in it is lost"):
            raise Declined("the user said no, so it was left alone")
        for p in mine:
            if x := k.OpenProcess(1, False, p):
                k.TerminateProcess(x, 1)
                k.CloseHandle(x)
        if not until(lambda: not u.IsWindow(h), 3, .03):
            raise Trouble("Windows does not let me end it; it may be running as administrator")

    def do_power(self, step, window):
        to = str(step.get("to") or "").casefold()
        to = dict(shutdown="shut down", reboot="restart").get(to, to)
        if to in ("restart", "shut down"):
            if not self.host.approve("Restart the PC" if to == "restart" else "Shut the PC down", "Open apps are asked to close first"):
                raise Declined("the user said no, so the PC stays on")
            ok = self.power.down(to == "restart")
            if ok:
                self.down = time.time()
                return f"The PC {'restarts' if to == 'restart' else 'shuts down'} in ten seconds. Say stop if you changed your mind."
        elif to in ("lock", "sleep", "screen off", "cancel"):
            self.down = 0 if to == "cancel" else self.down
            ok = dict(lock=self.power.lock, sleep=self.power.sleep, cancel=self.power.cancel).get(to, self.power.dark)()
        else:
            raise Trouble(f"I cannot {to!r} the PC")
        if not ok:
            raise Trouble("nothing is about to shut down" if to == "cancel" else "Windows refused")

    def do_settings(self, step, window):
        name = simple(re.sub(r"\bsettings?\b|\bthe\b|\bmy\b", " ", str(step.get("to") or "").casefold()))
        at = next((PAGES[x] for x in (name, name.removeprefix("windows "), name.removesuffix("s"), "windows" if not name else "") if x in PAGES), None)
        if at is None:
            raise Trouble(f"I do not know a settings page for {step.get('to')!r}")
        native.launch("ms-settings:" + at)
        there = lambda: next((x[0] for x in self.windows() if not u.IsIconic(x[0]) and (x[2].casefold() == "applicationframehost.exe" and "setting" in x[3].casefold() or x[2].casefold() == "systemsettings.exe")), None)
        if not until(there, 6, .04):
            raise Trouble("the settings window did not come up")
        self.front(there())

    # ---- certain words --------------------------------------------------------
    def named(self, name, window=None):
        """An app name exactly as he said it, if it is plain which open window that is. "this" is the current one."""
        return "" if re.fullmatch(IT, name) else re.sub(r"^(?:the|my) ", "", name) if self.match(re.sub(r"^(?:the|my) ", "", name)) else None

    def only_folder(self, name):
        """Is there exactly one folder called just this in his usual places? Asked while he talks, so it only looks at what is known already."""
        flat = lambda x: re.sub(r"[^a-z0-9]+", "", x.casefold())
        if not name.isascii() or not flat(name) or LOOSE & set(name.split()):       # find() passes over these, and would take another folder for it
            return False
        with self.files.lock:
            return sum(flat(os.path.basename(d)) == flat(name) for d in self.files.dirs) == 1

    def quick(self, text, window):
        t = " ".join(text.split())
        if not t or len(t) > 110:
            return None
        for p, step in CERTAIN:
            if p.fullmatch(t):
                if step["act"] == "record" and not any(x[2].casefold() == self.obs[0] for x in self.windows()):
                    return None                 # the brain can open OBS first
                return dict(step, do="sys")
        if window is None and (m := FOLDER.fullmatch(t)) and self.only_folder(m[1]):       # nothing in front that the words could be about, and one folder of that very name
            return dict(do="sys", act="find", kind="folder", words=m[1], open=True)
        if m := SNAP.fullmatch(t):
            what, to = (m[1], m[2]) if m[1] else ("it", m[3]) if m[3] else (m[5], "centre")
            app = self.named(what)
            if app is not None and (app or window) and not re.search(r"\b(?:screen|monitor)$", what):
                return dict(dict(do="sys", act="snap", to=to.removesuffix(" half")), **(dict(app=app) if app else {}))
        if (m := SIDES.fullmatch(t)) and m[2] != m[4]:
            two = [self.named(m[1]), self.named(m[3])]
            if None not in two and (window or all(two)):
                return dict(do="sys", act="arrange", apps=[x or "this" for x in (two if m[2] == "left" else two[::-1])])
        if ("side by side" in t or "next to" in t or t.startswith("split")) and (m := BESIDE.fullmatch(t)):
            two = [self.named(x) for x in (m[1] or m[3], m[2] or m[4])]
            if None not in two and (window or all(two)):
                return dict(do="sys", act="arrange", apps=[x or "this" for x in two])
        if m := TURN.fullmatch(t):
            app = re.sub(r"^(?:the|my) ", "", m[1] or m[4] or m[5])
            to = dict(up="louder", down="quieter").get(m[2]) or m[3] or reflex.number(m[6] or "")
            if to is not None and app in LOUD:
                return dict(do="sys", act="app", app=app.capitalize(), to=to)
        if m := USES.fullmatch(t):
            return dict(do="sys", act="pc", about={"processor": "cpu", "ram": "memory", "graphics card": "gpu", "graphics": "gpu"}.get(x := m[1] or m[2] or m[3], x))
        if m := OUTPUT.fullmatch(t):
            return dict(do="sys", act="output", to=m[1] or m[2])
        if (m := BRIGHT.fullmatch(t)) and (to := m[1] or dict(dim="down", brighten="up").get(m[3]) or reflex.number(m[2] or "")) is not None:
            return dict(do="sys", act="brightness", to=to)
        if (m := SETTING.fullmatch(t)) and (name := next((x for x in (m[2], m[2].removesuffix("s")) if x in PAGES), None)) and (m[1] or name in PLAIN):
            return dict(do="sys", act="settings", to=m[2])
        if t in ("open windows settings", "windows settings"):
            return dict(do="sys", act="settings", to="windows")
        if (m := SEEK.fullmatch(t)) and (m[2] and m[3] in ("recording", "screenshot", "download") or m[4] and (m[6] or m[2]) or m[5] and (m[6] or m[2]) or
                                         m[6] and m[3] in ("pdf", "document", "spreadsheet", "recording", "screenshot", "zip") and not re.match("play|show", m[1])):
            where = m[5] or ("downloads" if m[4] == "downloaded" or m[3] == "download" else "recordings" if m[4] == "recorded" and m[3] in ("video", "clip", "file") else None)
            step = dict(do="sys", act="find", kind=m[3], **({"in": where} if where and (where in self.files.places) else {}), **(dict(when=m[6]) if m[6] else {}))
            return dict(step, open=True) if m[1] in ("open", "play", "pull up", "bring up", "show me") and (m[2] or m[6]) else step
        if self.found and time.time() - self.fresh < 45 and (m := AGAIN.fullmatch(t)) and (n := reflex.FIRSTS.get(m[2], 0)) < len(self.found):
            how = "show" if m[3] or t.startswith("show it in") else dict(play="open", show="open").get(m[1], m[1])
            return dict(do="sys", act="file", n=n + 1, how=how)
        if re.fullmatch(r"(?:cancel|abort|stop) (?:the )?(?:shut ?down|restart|reboot)", t):
            return dict(do="sys", act="power", to="cancel")
        return None
