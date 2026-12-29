"""The rest of Windows: where windows sit, the clipboard, his files, pictures of the screen, recording, sound per app, the state of the PC, power.

Direct Windows calls, each read back. What touches hardware or the shared clipboard sits in a small class of its own (Clip, Sound, Power),
so a test can put a stand-in there and never change anything he would notice.
"""
import calendar
import collections
import contextlib
import ctypes as c
import datetime as dt
import errno
import hashlib
import heapq
import html
import io
import itertools
import json
import os
import re
import shutil
import stat
import struct
import threading
import time
import unicodedata
import winreg
from ctypes import wintypes as w
from pathlib import Path

import borrow
import carry
import disguise
import envelope
import gaming
import monitors
import knobs
import native
import page                                 # sets up COM and the accessibility client the same way everywhere
import pc
import privacy
import pulse
import reflex
import sent
import terminal
import tidy
import tongue
import undo
import went
import words
from pilot import formula, runs, whole
from pc import Declined, Trouble, patient

# handles of its own, so the types set here change nothing for the other parts
u, k, g, dwm, shell = c.WinDLL("user32"), c.WinDLL("kernel32", use_last_error=True), c.WinDLL("gdi32"), c.WinDLL("dwmapi"), c.WinDLL("shell32")
H, I, P = w.HWND, c.c_int, c.c_void_p
for f, args, back in ((k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t), (k.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], P), (k.CloseHandle, [P], w.BOOL),
                      (k.DuplicateHandle, [P, P, P, c.POINTER(P), w.DWORD, w.BOOL, w.DWORD], w.BOOL),
                      (k.CreateFileW, [w.LPCWSTR, w.DWORD, w.DWORD, P, w.DWORD, w.DWORD, P], P),
                      (k.GetFileInformationByHandleEx, [P, I, P, w.DWORD], w.BOOL),
                      (k.GetFinalPathNameByHandleW, [P, w.LPWSTR, w.DWORD, w.DWORD], w.DWORD),
                      (k.GetVolumeInformationByHandleW, [P, w.LPWSTR, w.DWORD, P, P, P, w.LPWSTR, w.DWORD], w.BOOL),
                      (k.SetFileInformationByHandle, [P, I, P, w.DWORD], w.BOOL),
                      (k.GetFileSizeEx, [P, c.POINTER(c.c_longlong)], w.BOOL),
                      (k.SetFilePointerEx, [P, c.c_longlong, P, w.DWORD], w.BOOL),
                      (k.ReadFile, [P, P, w.DWORD, c.POINTER(w.DWORD), P], w.BOOL),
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
         "task manager": "taskmgr", "terminal": "windowsterminal", "google chrome": "chrome"}
NICE = {"msedge": "Edge", "code": "VS Code", "obs64": "OBS", "dwm": "the Windows desktop", "msmpeng": "Windows Defender", "system": "Windows itself", "explorer": "File Explorer", "winword": "Word", "svchost": "Windows services",
        "memory compression": "compressed memory", "memcompression": "compressed memory", "audiodg": "Windows sound", "chatgpt": "ChatGPT"}
SPELT = {"vs code": "VS Code", "youtube": "YouTube", "obs": "OBS", "chatgpt": "ChatGPT", "github": "GitHub", "this": "this window"}
KEEP = {"csrss", "wininit", "winlogon", "lsass", "services", "smss", "dwm", "system", "svchost", "explorer", "fontdrvhost", "sihost"}      # ending one of these takes Windows down with it
KINDS = {"video": "mp4 mkv mov avi webm m4v flv wmv", "picture": "png jpg jpeg jfif webp gif heic heif bmp tif tiff svg avif dng nef cr2 arw", "pdf": "pdf", "document": "docx doc pdf txt md rtf odt", "spreadsheet": "xlsx xls csv ods", "presentation": "pptx ppt key odp",
         "audio": "mp3 wav flac m4a ogg aac opus", "archive": "zip rar 7z tar gz", "app": "exe msi msix", "folder": "", "file": ""}
KINDS = {name: set(x.split()) for name, x in KINDS.items()}
CALLED = {"photo": "picture", "image": "picture", "screenshot": "picture", "recording": "video", "clip": "video", "movie": "video", "doc": "document", "word doc": "document", "text file": "document", "text": "document", "note": "document", "sheet": "spreadsheet", "song": "audio",
          "zip": "archive", "zip file": "archive", "slide": "presentation", "powerpoint": "presentation", "download": "file", "installer": "app", "pdf file": "pdf", "video file": "video"}
BIN, BIN_POLICY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket", r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"         # how he has set his Recycle Bin
SKIP = {"node_modules", ".git", "__pycache__", ".venv", "venv", "site-packages", "$recycle.bin", "appdata"}
GLUE = str.maketrans("", "", " -_.,;()[]{}&+#'!@~=")                     # what stands between the words of a file name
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
HELPS = {"magnifier": "magnifier", "narrator": "narrator", "high contrast": "highcontrast", "contrast theme": "highcontrast", "color filter": "colorfilter", "colour filter": "colorfilter", "caption": "closedcaptioning", "live caption": "closedcaptioning", "captions": "closedcaptioning",
         "mouse pointer": "mousepointer", "pointer": "mousepointer", "text cursor": "cursor", "visual effects": "visualeffects", "visual effect": "visualeffects", "audio accessibility": "audio", "mono audio": "audio", "keyboard accessibility": "keyboard", "sticky key": "keyboard",
         "filter key": "keyboard", "toggle key": "keyboard", "mouse key": "mouse"}      # the pages for eyes, ears and hands, see ease.py
PAGES |= {name: "easeofaccess-" + at for name, at in HELPS.items()}
PLAIN |= HELPS.keys() | {"accessibility", "text size"}
LOOKS, SPACES = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", r"Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops"


def closed(page):
    """Is this page of the settings, or all of them, switched off by whoever manages this PC? Windows opens the first page then, or a box that says no, and neither is what he asked for."""
    if native.shut("control.exe"):
        return True
    for said in native.policy(native.EXPLORER, "SettingsPageVisibility"):
        m = re.fullmatch(r"(?is)\s*(showonly|hide)\s*:(.*)", str(said))
        if page and m and (page in {x.strip().casefold().removeprefix("ms-settings:") for x in m[2].split(";")}) == (m[1].casefold() == "hide"):
            return True
    return False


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


def starts(path):
    """Does opening this run something? A name is enough, and one without an ending counts as well. A folder only opens, unless its own name makes something else of it."""
    ext = os.path.splitext(path)[1].casefold()
    return not (os.path.isdir(path) and not ext.startswith(".{")) and (ext in RUNS or bool(c.WinDLL("shlwapi").AssocIsDangerous(w.LPCWSTR(ext))))


def simple(name):
    """Letters of every script stay, with the marks that belong to them: "Наушники" or "扬声器" is all the name that a device has on some PCs."""
    name = re.sub(r"\.exe$", "", unicodedata.normalize("NFC", str(name)).casefold().replace("i\u0307", "i"))         # the last is a Turkish capital i
    return " ".join(re.findall(r"[a-z0-9]+", name) if name.isascii() else "".join(x if x.isalnum() or unicodedata.category(x)[0] == "M" and x != "\ufe0f" else " " for x in name).split())


def meant(name, open_):
    """The program he means, among the names of those that are open, the front one first: "my browser" is whichever he uses."""
    if name in ("browser", "my browser", "the browser"):
        return next((x for x in open_ if x.replace(" ", "") + ".exe" in reflex.BROWSERS), "chrome")
    return ALIAS.get(name, name)


# ---- windows ------------------------------------------------------------------
def itself(h):
    """The window itself, when h is only the picture Windows shows of one that hangs. That picture belongs to Windows and not to the program."""
    return native.kind(h) == "Ghost" and pulse.u.HungWindowFromGhostWindow(h) or h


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
    if screen and pc.screen_of(h) != screen[0]:             # there first: with another scaling it changes its own size. As small as it will be, because it belongs to the screen that has most of it
        u.SetWindowPos(h, None, box[0], box[1], box[2] - box[0], box[3] - box[1], 0x4014)
        until(lambda: pc.screen_of(h) == screen[0], .4)
        time.sleep(.04)

    def go(to):
        a, b, x, y = (s - o for s, o in zip(rect(h, True), rect(h)))
        u.SetWindowPos(h, None, to[0] - a, to[1] - b, to[2] - to[0] + a - x, to[3] - to[1] + b - y, 0x4014)      # not on top, not active, and never waiting for a stuck app
    for _ in range(2):                          # the edges can change on the way
        go(box)
        if until(lambda: all(abs(p - q) < 3 for p, q in zip(rect(h, True), box)), .3):
            return 0, 0
    now = rect(h, True)
    if abs(now[0] - box[0]) > 12 or abs(now[1] - box[1]) > 12:
        raise Trouble("Windows does not let me move that window; it may be running as administrator")
    over = max(0, now[2] - box[2]), max(0, now[3] - box[3])
    for _ in range(2 if screen and max(over) > 12 else 0):      # it does not go that small: rather over the window beside it than half on the next screen. Twice, because it may change its size with the scaling again
        back = monitors.inside(now, pc.edges(screen[2]))
        if back != now:
            go(back)
            until(lambda: rect(h, True) != now, .4)
            time.sleep(.04)
            now = rect(h, True)
    return over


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
        raise Trouble(native.dark() or "the picture came out black; that does not let itself be captured")
    return im


# ---- processes ----------------------------------------------------------------
class Entry(c.Structure):
    _fields_ = [("next", w.ULONG), ("threads", w.ULONG), ("own", c.c_longlong), ("a", w.ULONG), ("b", w.ULONG), ("cycles", c.c_ulonglong), ("born", c.c_longlong), ("user", c.c_longlong), ("kernel", c.c_longlong),
                ("length", w.USHORT), ("room", w.USHORT), ("name", P), ("prio", w.LONG), ("pid", P), ("parent", P), ("c", w.ULONG * 2), ("d", c.c_size_t * 3), ("faults", w.ULONG), ("e", c.c_size_t * 9), ("times", c.c_ulonglong * 3), ("read", c.c_ulonglong), ("wrote", c.c_ulonglong)]
    exe = property(lambda self: c.wstring_at(self.name, self.length // 2) if self.name else "Idle")


def entries():
    """Every process, in one call. Asked one by one it takes six seconds here."""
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
        out.append(p)
        if not p.next:
            break
        at += p.next
    return out


def procs():
    """Every process as (pid, name, processor time, memory, parent)."""
    return [(p.pid or 0, p.exe, p.user + p.kernel, p.own, p.parent or 0) for p in entries()]


def program(pid):
    """The file name of a process."""
    h, name, n = k.OpenProcess(0x1000, False, pid), c.create_unicode_buffer(600), w.DWORD(600)
    if not h:
        return ""
    k.QueryFullProcessImageNameW(h, 0, name, c.byref(n))
    k.CloseHandle(h)
    return os.path.basename(name.value)


# ---- clipboard ----------------------------------------------------------------
SHOWN = 6000        # letters that fit on the card with a question


class TerminalPaste(str):
    """Text already checked for controls and size in do_paste. Show it with every space and line intact."""


class Clip:
    """The clipboard and the last 20 texts that were on it. They live in memory here and nowhere else.
    What a password manager marks as private is never read, not even once."""
    TEXT, DIB, FILES = 13, 8, 15

    def __init__(self):
        self.past, self.lock, self.hwnd, self.thread, self.up = collections.deque(maxlen=20), threading.RLock(), None, 0, threading.Event()
        self.now = "nothing", 0                 # what kind of thing is on it, and how long: this much may be known without asking
        name = u.RegisterClipboardFormatW
        self.shy, self.may = [name("ExcludeClipboardContentFromMonitorProcessing"), name("Clipboard Viewer Ignore")], name("CanIncludeInClipboardHistory")
        self.html = name("HTML Format")
        self.news, self.open_ = threading.Event(), True
        threading.Thread(target=self.listen, daemon=True).start()
        threading.Thread(target=self.follow, daemon=True).start()

    def follow(self):
        """Reading happens here and not in listen: that one owns the window, and Windows waits five seconds for it if it is busy."""
        while self.news.wait() and self.open_:
            borrow.free.wait(60)                # what lies there while a drawing has it is not his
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
        if not borrow.echo(text):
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

    def cells(self):
        """What a sheet would take from it. That can be more than its text says: a table from a page brings its own cells, and some of them their formulas."""
        kind, text = self.look()
        if kind in ("private", "files"):
            return ""
        with self.lock:
            self.open()
            try:
                more = self.raw(self.html).decode("utf-8", "replace")
            finally:
                u.CloseClipboard()
        kept = [m[2] for m in re.finditer(r"""(?is)(?:formula|fmla)=(["'])(.*?)\1""", more)]
        more = re.split(r"<[^>]*>", re.sub(r"(?i)<(?!/?(?:t[dhr]|p|div|br|li|table)\b)[^>]*>", "", more))         # a cell can have bold letters in the middle
        return "\n".join([text] + [" ".join(html.unescape(x).split()) for x in kept + more])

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
        """[(pid, its own volume control)] of every app that makes or made sound, on any output: Discord can play on the headset and all else on the speakers. The usual output comes first."""
        page.client()
        from comtypes import COMError
        from pycaw.api.audioclient import ISimpleAudioVolume
        from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
        from pycaw.utils import AudioUtilities
        them, out = AudioUtilities.GetDeviceEnumerator(), []
        try:
            main = them.GetDefaultAudioEndpoint(0, 1).GetId()
        except COMError:
            main = None
        found = them.EnumAudioEndpoints(0, 1)
        for d in sorted((found.Item(i) for i in range(found.GetCount())), key=lambda d: d.GetId() != main):
            try:
                there = d.Activate(IAudioSessionManager2._iid_, 23, None).QueryInterface(IAudioSessionManager2).GetSessionEnumerator()
                out += [(one.QueryInterface(IAudioSessionControl2).GetProcessId(), one.QueryInterface(ISimpleAudioVolume)) for one in map(there.GetSession, range(there.GetCount()))]
            except COMError:                    # unplugged a moment ago
                pass
        return [x for x in out if x[0]]

    def mic(self):
        page.client()
        from comtypes import COMError
        from pycaw.pycaw import IAudioEndpointVolume
        from pycaw.utils import AudioUtilities
        them, found = AudioUtilities.GetDeviceEnumerator(), {}
        for role in range(3):                   # Windows can keep another one for calls: Teams takes the headset while the rest takes the webcam's
            try:
                d = them.GetDefaultAudioEndpoint(1, role)
                found.setdefault(d.GetId(), d)
            except COMError:                    # there is none
                pass
        if not found:
            raise Trouble("Windows has no microphone right now: none is plugged in, or it is switched off")
        return Mics([d.Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume) for d in found.values()])


PHONE = re.compile(r"(?i)\bhands.?free\b")


def model(name):
    """"WH-1000XM4" for both "Headphones (WH-1000XM4 Stereo)" and "Headset (2- WH-1000XM4 Hands-Free AG Audio)": Windows numbers one that it set up again."""
    return re.sub(r"(?i)^[^(]*\((?:\d+- )?|\)$|\s*\b(?:stereo|hands.?free\b.*)", "", name).strip().casefold()


class Mics:
    """The microphones that Windows gives to programs, as one. It is muted when none of them hears him."""

    def __init__(self, each):
        self.each, self.mine = each, []         # mine: those that were muted here. Taking that back does not open one that he had muted himself

    def GetMute(self):
        return all(m.GetMute() for m in self.each)

    def SetMute(self, on, why):
        if on:
            self.mine = [m for m in self.each if not m.GetMute()]
        for m in self.mine or self.each:
            m.SetMute(on, why)


class Power:
    def lock(self):
        return u.LockWorkStation()

    def sleep(self):
        lib, can = c.WinDLL("powrprof"), (c.c_ubyte * 128)()
        if lib.GetPwrCapabilities(can) & 0xFF and not any(can[3:6]):        # none of the three old kinds of sleep
            if can[20]:                         # a newer laptop: it only has standby, which begins when the screen goes off
                return self.dark()
            raise Trouble("Windows says that this PC cannot sleep")
        threading.Timer(1.5, lib.SetSuspendState, (0, 0, 0)).start()       # after the answer was spoken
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


class Display:
    """How the screens are joined, and the size and speed of each. Only what the screen itself lists is ever set."""
    HOW = {"main only": 1, "duplicate": 2, "extend": 4, "second only": 8}

    def joined(self):
        """How they are joined now, by the names above."""
        paths, modes, how = w.UINT(), w.UINT(), w.UINT()
        u.GetDisplayConfigBufferSizes(4, c.byref(paths), c.byref(modes))
        u.QueryDisplayConfig(4, c.byref(paths), c.create_string_buffer(72 * paths.value + 1), c.byref(modes), c.create_string_buffer(64 * modes.value + 1), c.byref(how))
        return next((name for name, n in self.HOW.items() if n == how.value), "")

    def join(self, how, try_=False):
        return u.SetDisplayConfig(0, None, 0, None, self.HOW[how] | (0x40 if try_ else 0x80)) == 0

    @staticmethod
    def name(screen):
        import win32api
        return screen if isinstance(screen, str) else win32api.GetMonitorInfo(int(screen))["Device"]

    def modes(self, screen):
        """(wide, high, how often a second) now, and all it can do."""
        import win32api
        name, every, i, tell = self.name(screen), set(), 0, lambda m: (m.PelsWidth, m.PelsHeight, m.DisplayFrequency)
        now = win32api.EnumDisplaySettings(name, -1)
        while True:
            try:
                m = win32api.EnumDisplaySettings(name, i)
            except win32api.error:
                return tell(now), every
            if m.BitsPerPel == now.BitsPerPel:
                every.add(tell(m))
            i += 1

    def set(self, screen, mode, try_=False, keep=True):
        """try_: only asks whether it would work. keep: also after the next start."""
        import win32api
        name = self.name(screen)
        m = win32api.EnumDisplaySettings(name, -1)
        m.PelsWidth, m.PelsHeight, m.DisplayFrequency = mode
        m.Fields = 0x80000 | 0x100000 | 0x400000
        return win32api.ChangeDisplaySettingsEx(name, m, 2 if try_ else int(keep)) == 0


# ---- files --------------------------------------------------------------------
def places():
    """The usual folders by name. Where Windows says they are comes first, because OneDrive moves them; the plain ones count too when they exist."""
    home, out = Path.home(), {}
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
        for name, value in dict(downloads="{374DE290-123F-4565-9164-39C4925E467B}", documents="Personal", desktop="Desktop", pictures="My Pictures", videos="My Video", music="My Music", screenshots="{B7BEDE81-DF94-4682-A7D8-57A52620B86F}").items():
            try:
                mine = [Path(os.path.expandvars(winreg.QueryValueEx(key, value)[0]))]
            except OSError:
                mine = []
            out[name] = list({os.path.normcase(os.path.realpath(p)): p for p in mine + [home / name.capitalize()] * (name != "screenshots") if os.path.isdir(p)}.values())      # not p.is_dir(): that breaks off for a server which cannot be reached, or a locked drive
    if obs := next((p / "OBS" for p in [*out["videos"], home / "Videos"] if (p / "OBS").is_dir()), None):
        out["recordings"], out["videos"] = [obs], out["videos"] + [obs]
    # where he looks for pictures, which OneDrive or he himself may have moved. Older ones can still be in the first place
    shots = [p / "TerpPilot" for p in (out["pictures"] or [home / "Pictures"])[:1]]
    theirs = out["screenshots"]                 # where Windows itself puts them: that folder can be moved alone, and be called something else
    out["screenshots"] = shots + [p for p in [home / "Pictures/TerpPilot"] if p.is_dir() and p not in shots] + theirs + [p for x in out["pictures"] if (p := x / "Screenshots") not in theirs]
    return out


MONTHS, SEASONS = "january february march april may june july august september october november december".split(), dict(spring=3, summer=6, autumn=9, fall=9, winter=12)
FEASTS = {"christmas": (12, 24, 3), "xmas": (12, 24, 3), "new year": (12, 31, 2), "new years": (12, 31, 2), "new years eve": (12, 31, 2), "halloween": (10, 31, 1), "valentines day": (2, 14, 1), "valentines": (2, 14, 1)}
SOUTH = {"AU", "NZ", "ZA", "AR", "CL", "UY", "PY", "BR", "PE", "BO", "NA", "BW", "ZW", "MZ", "MG", "LS", "SZ"}


def south():
    """Does he live where summer is in January?"""
    b = c.create_unicode_buffer(16)
    return bool(k.GetUserDefaultGeoName(b, 16)) and b.value in SOUTH


def easter(y):
    a, b, c_ = y % 19, y // 100, y % 100        # the usual rule for the western churches
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    x = (32 + 2 * (b % 4) + 2 * (c_ // 4) - h - c_ % 4) % 7
    n = h + x - 7 * ((a + 11 * h + 22 * x) // 451) + 114
    return dt.datetime(y, n // 31, n % 31 + 1)


def season(said, now):
    """Months, seasons, years, weekends and the best known holidays, as from and to. Without a year it is the last one that has begun: "July" is last year's in March. Nothing when it is none of these."""
    said = re.sub(r"[',.]", "", said)
    if m := re.fullmatch(r"(?:between |from )?(.+?)(?: (?:to|until|till|through|and) | ?/ ?)(.+)", said):         # june to august 2023
        year = re.search(r"\b(?:19|20)\d\d$", m[2])
        a, b = season(f"{m[1]} {year[0]}" if year and not re.search(r"\d{4}", m[1]) else m[1], now), season(m[2], now)
        return a and b and (a[0] if a[0] < b[1] else a[0].replace(year=a[0].year - 1), b[1])
    if m := re.fullmatch(r"(since|before|after) (.+)", said):
        one = season(m[2], now)
        return one and dict(since=(one[0], now), before=(dt.datetime(1980, 1, 1), one[0]), after=(one[1], now))[m[1]]
    if m := re.fullmatch(r"((?:19|20)\d\d)(?:-(\d\d))?(?:-(\d\d))?", said):
        said = m[1] if not m[2] else f"{MONTHS[(int(m[2]) - 1) % 12]} {int(m[3]) if m[3] else ''} {m[1]}".replace("  ", " ")
    m = re.fullmatch(r"(?:(last|past|this|the) )*(.*?) ?(?:(?:of |in )?((?:19|20)\d\d|(?:last|this) year))?", said)
    which, name = m[1], m[2].strip()
    year = m[3] and (int(m[3]) if m[3].isdigit() else now.year - m[3].startswith("last"))
    if not name and year:
        return dt.datetime(year, 1, 1), dt.datetime(year + 1, 1, 1)
    if re.fullmatch(r"weekends?", name) and not year:
        begun = (now - dt.timedelta(days=(now.weekday() - 5) % 7)).replace(hour=0, minute=0, second=0, microsecond=0)
        begun -= dt.timedelta(days=7 * (which == "last" and now < begun + dt.timedelta(days=2, hours=5)))
        return begun, begun + dt.timedelta(days=2, hours=5)
    day = re.fullmatch(r"(?:(?P<a>\w+) (?:the )?(?P<n>\d{1,2})(?:st|nd|rd|th)?|(?P<m>\d{1,2})(?:st|nd|rd|th)? (?:of )?(?P<b>\w+))", name)
    month = next((i for i, x in enumerate(MONTHS, 1) if len(word := (day["a"] or day["b"]) if day else name) > 2 and x.startswith(word)), 0)
    on = name.removesuffix(" day") if name.removesuffix(" day") in FEASTS else name

    def in_(y):
        if month and day:
            a = dt.datetime(y, month, int(day["n"] or day["m"]))
            return a, a + dt.timedelta(days=1, hours=5)
        if month:
            return dt.datetime(y, month, 1), dt.datetime(y + month // 12, month % 12 + 1, 1)
        if name in SEASONS:
            n = (SEASONS[name] + 6 * south() - 1) % 12
            return dt.datetime(y, n + 1, 1), dt.datetime(y + (n + 3) // 12, (n + 3) % 12 + 1, 1)
        if on in FEASTS:
            a = dt.datetime(y, *FEASTS[on][:2])
            return a, a + dt.timedelta(days=FEASTS[on][2], hours=5)
        if name == "easter":
            return easter(y) - dt.timedelta(days=2), easter(y) + dt.timedelta(days=2)
        if name == "thanksgiving":              # the fourth Thursday in November
            a = dt.datetime(y, 11, 22 + (3 - dt.datetime(y, 11, 22).weekday()) % 7)
            return a, a + dt.timedelta(days=4)
    if in_(2024) is None:
        return None
    if year:
        return in_(year)
    over = 1 if which in ("last", "past") else 0
    leap = (month, day and int(day["n"] or day["m"])) == (2, 29)         # only the years that have one
    return next((x for y in range(now.year, now.year - 9, -1) if (not leap or calendar.isleap(y)) and (x := in_(y))[over] <= now), None)


def span(text, now=None):
    """The time he means, as from and to. He is often up past midnight, so a day here ends at five in the morning."""
    now, said = now or dt.datetime.now(), re.sub(r"^(?:from|on|in|the|in the) ", "", str(text).casefold().strip())
    day, h, late = lambda n=0: now.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=n), dt.timedelta(hours=1), now.hour < 5
    first = day().replace(day=1)
    fixed = {"today": (day(1) + 5 * h if late else day(), now), "yesterday": (day(2) + 5 * h if late else day(1), day() if late else day() + 5 * h), "last night": (day(1) + 18 * h, min(now, day() + 6 * h)),
             "tonight": (day(1) + 18 * h if late else day() + 17 * h, now), "this morning": (day() + 5 * h, now), "this week": (day(now.weekday()), now), "last week": (day(now.weekday() + 7), day(now.weekday())),
             "this month": (first, now), "last month": ((first - h).replace(day=1, hour=0), first), "this year": (first.replace(month=1), now), "last year": (first.replace(month=1, year=now.year - 1), first.replace(month=1)), "recently": (day(7), now), "just now": (now - h / 2, now), "last hour": (now - h, now)}
    a, b = fixed.get(said, (None, None))
    m = re.fullmatch(r"(last |past )?(\w+) (hour|day|week|month|year)s?( ago)?", said)
    n = m and (int(m[2]) if m[2].isdigit() else dict(reflex.NUMBERS, a=1, an=1, few=4, couple=2).get(m[2]))
    days, name = "monday tuesday wednesday thursday friday saturday sunday".split(), said.removeprefix("last ")
    if a is None and n:
        back = n * dict(hour=h, day=24 * h, week=168 * h, month=730 * h, year=8766 * h)[m[3]]
        a, b = season(str(now.year - n), now) if m[4] and m[3] == "year" else (now - back * 1.3, now - back * .7) if m[4] and m[3] != "day" else (day(n), day(n - 1) + 5 * h) if m[4] else (now - back, now)
    elif a is None and name in days:
        n = (now.weekday() - days.index(name)) % 7 or 7
        a, b = day(n), day(n - 1) + 5 * h
    elif a is None:
        try:
            a = dt.datetime.fromisoformat(said)
            b = a + 24 * h
        except ValueError:
            try:
                a, b = season(said, now) or (None, None)
            except ValueError:                  # February 31
                pass
        if a is None:
            raise Trouble(f"I do not know which time {text!r} is")
    return a.timestamp(), b.timestamp()


def ago(t):
    then, now = dt.datetime.fromtimestamp(t), dt.datetime.now()
    clock, n = then.strftime("%I:%M %p").lstrip("0"), (now.date() - then.date()).days
    return f"today at {clock}" if n == 0 else f"yesterday at {clock}" if n == 1 else then.strftime("%A at ") + clock if n < 7 else then.strftime("%B ") + str(then.day) + (f", {then.year}" if then.year != now.year else "")


def shows(path, program, title):
    """Does this window show that file or folder? "Meeting notes - Chrome" is not notes.txt: it counts by its whole name with the ending, or when nothing else but the program stands beside it."""
    (stem, ext), title, folder = os.path.splitext(os.path.basename(path).casefold()), title.casefold(), os.path.isdir(path)
    if folder:
        stem, ext = stem + ext, ""
    if ext in (".exe", ".lnk"):                 # an app that runs already only comes to the front
        return program.casefold() == stem + ".exe" or bool(re.search(rf"(?:^| [-\u2013\u2014] ){re.escape(stem)}$", title))
    if not stem or folder != (program.casefold() == "explorer.exe"):
        return False
    alone = re.fullmatch(rf"[*\u25cf\u2022 ]*{re.escape(stem)}(?: and \d+ more tabs?)?(?: +[-\u2013\u2014] +(?:(?! [-\u2013\u2014] ).)+)?", title)
    return bool(ext and re.search(rf"(?<!\w){re.escape(stem + ext)}(?!\w)", title) or alone and program.casefold() not in reflex.BROWSERS)


def under(path, folder):
    """Is it this folder, or something in it? A drive ends with a backslash of its own, and so does what a server shares: D:\\ and \\\\server\\docs\\. Some keep their Documents right there."""
    return (path + "\\").startswith(folder.rstrip("\\") + "\\")


NOTE_LOOKUP = re.compile(r"(?:please )?(?:find|locate|look for|where is) (?:the |my |a )?(?:obsidian|markdown) note\b", re.I)
NOTE_LEAD = re.compile(
    r"^(?:(?:hey|hi|okay|ok|alright|all right|thanks|thank you|terp ?pilot|terp|please|just|now|uh|um|uhm|er|"
    r"(?:can|could|would|will) you|i (?:want|need) you to)(?:[,.]?\s+))+", re.I)
VAULT_WORDS = re.compile(r'[\w-]+(?:\.[\w-]+)*(?: [\w-]+(?:\.[\w-]+)*)*', re.I)
VAULT_JOIN = re.compile(r'\b(?:and|or|then|on|in|using|via|with|from|to|for|across|through)\b', re.I)


def vault_clause(text):
    """Strip polite openings from a note lookup without accepting negations or other clauses."""
    if not isinstance(text, str) or len(text) > 600:
        return ""
    return NOTE_LEAD.sub("", text.strip().replace("“", '"').replace("”", '"'))


def named_note(text):
    """Only a request to locate a named Markdown file, never to read or act on it."""
    text = vault_clause(text)
    if not text:
        return None
    text = re.sub(r'(?<!\bfor)(?:,\s+|\s+)please([?.!]*)$', r'\1', text, flags=re.I)
    if vault := reflex.VAULT_SEARCH.match(text):
        # Only one named folder and one filename. "My Obsidian vault" is
        # not permission to guess which folder, even if one is named Obsidian.
        folder = vault[1].strip()
        tail = re.fullmatch(r'\s+for\s+("[^"]+"|[^"]+?)[?.!]?', text[vault.end():], re.I)
        if not tail or vault[0].lower().endswith("vaults") or folder.casefold() in ("", "obsidian", "markdown"):
            return None
        title = tail[1].strip()
        if any(not VAULT_WORDS.fullmatch(x) or VAULT_JOIN.search(x) for x in (folder, title) if not re.fullmatch(r'"[^"]+"', x)):
            return None
        title, folder = (x.strip('"').strip() for x in (title, folder))
        if title and folder and not title.startswith(".") and not re.search(r'[\\/:*?<>|]', title + folder):
            return title, folder
        return None
    m = re.fullmatch(NOTE_LOOKUP.pattern + ' '
                     r'(?:(?:named|called|titled) )?("[^"]+"|[^"\\/]+?) in (?:the |my )?(?:(?:obsidian )?(?:vault|folder) )?'
                     r'("[^"]+"|[^"]+?)(?: (vault|folder))?[?.!]?', text, re.I)
    if m:
        title, folder = (x.strip().strip('"') for x in (m[1], m[2]))
        if m[3] and not m[2].startswith('"') and re.search(r"[\\/]", folder):
            folder += " " + m[3]                # Documents/Work Vault is a path, not the Work folder
        if title and folder and not title.startswith(".") and not re.search(r'[\\/:*?<>|]', title):
            return title, folder


class FilenameSearch(dict):
    """Only quick can supply the spoken clause. Keep it out of the recorded step."""
    def __init__(self, clause):
        super().__init__(do="sys", act="filenames")
        self.clause = clause


class Files:
    """What is in his usual folders, kept in memory. Windows says which folder changed, and only that one is looked at again."""
    ask = None                                  # a test can put a stand-in here for the question to the Windows index
    rounds = ()                                 # threads that look once more through the folders of self.blind: on a slow line that takes seconds, and on one that is away half a minute

    def __init__(self, places, wait=3, limit=40_000, used=None):
        self.places, self.dirs, self.dirty, self.limit = places, {}, set(), limit      # folder -> [(name, ending or "folder", bytes, made, changed)]
        self.lock, self.hurry, self.halt, self.handles = threading.RLock(), threading.Event(), False, []
        self.rest, self.used, self.reader, self.stopped = {}, tidy.Used(used), tidy.Reader(), False           # rest: where the first look round ended, on a disk with very much on it
        self.days = {}                          # photo -> (its size and date, the day it was taken)
        self.blind = {}                         # folder of which Windows does not say what changes, as some servers do not -> when it was last looked through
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
                for action, name in win32file.ReadDirectoryChangesW(h, 65536, True, 0x53) or [(0, None)]:
                    if name and any(x.startswith(".") for x in name.split("\\")[:-1]):
                        continue                # .obsidian, .git: nothing in there is ever looked through
                    path = os.path.join(root, name) if name else None
                    # A replacement can retain the same creation time. A removed
                    # or renamed indexed folder needs the same rescan as overflow.
                    if path is None or (action in (2, 4) and path in self.dirs):
                        self.dirty.add(root + "\\*")
                        if path:                # a different tree can already have the same name by the next lookup
                            self.dirty.add(path + "\\**")
                    if path:                    # after a removal too: that rescan ends at the limit, and the folder can lie behind it
                        self.dirty.add(os.path.dirname(path))
        except pywintypes.error:
            self.halt or self.blind.setdefault(root, 0)

    @staticmethod
    def inside(name, ext):
        return ext == "folder" and name.casefold() not in SKIP and not name.startswith(".")

    def walk(self, start, root, until=None, within=None):
        """The folders nearest the top first: what he asks for is hardly ever nine folders deep."""
        todo, count = collections.deque(self.rest.pop(root, ()) if until else [start]), 0
        while todo and not self.halt:
            if time.perf_counter() > until or self.stopped if until else count >= self.limit:
                self.rest.setdefault(root, collections.deque()).extend(todo)
                break
            d = todo.popleft()
            if within and not within(d):
                self.rest.setdefault(root, collections.deque()).append(d)
                continue
            rows = self.known(d)
            count += len(rows)
            if d[len(root):].count("\\") < 7:
                todo += [os.path.join(d, r[0]) for r in rows if self.inside(r[0], r[1])]
            if not self.hurry.is_set():
                time.sleep(.001)                # the first look round must not slow anything else down

    @staticmethod
    def scan(d, only=None):
        out = []
        try:
            for e in os.scandir(d):
                if only and e.name.casefold() != only.casefold():
                    continue
                s = e.stat(follow_symlinks=False)
                if not s.st_file_attributes & 2 and s.st_reparse_tag not in (0xA0000003, 0xA000000C):       # nothing hidden, and no link that may lead in circles
                    out.append((e.name, "folder" if e.is_dir() else os.path.splitext(e.name)[1][1:].casefold(), s.st_size, s.st_ctime, s.st_mtime))
        except OSError:
            pass
        return out

    def again(self, root):
        """Look through a folder of which Windows does not say what changes. What lies nearest the top comes first, and a new file is mostly there."""
        try:
            self.rest.pop(root, None)
            self.walk(root, root)
        finally:
            self.blind[root] = time.monotonic()

    def waited(self, most):
        """Gives those looks round a moment, all of them together. Are any still at it?"""
        end = time.perf_counter() + most
        for t in self.rounds:
            t.join(max(0, end - time.perf_counter()))
        return any(t.is_alive() for t in self.rounds)

    def known(self, d):
        """What is in this folder now. A folder in it that was renamed, moved or thrown away takes along what was in it: Windows only tells of the folder itself, and says it here, where it was."""
        rows = self.scan(d)
        with self.lock:
            now, was = {r[0] for r in rows if r[1] == "folder"}, self.dirs.get(d, ())
            self.dirs[d] = rows
        for p in [os.path.join(d, r[0]) for r in was if r[1] == "folder" and r[0] not in now]:
            if rows or not os.path.isdir(p):        # nothing at all can also mean that this folder could not be read just now
                self.forget(p)
        return rows

    def forget(self, d):
        with self.lock:
            for x in [x for x in self.dirs if x == d or x.startswith(d + "\\")]:
                del self.dirs[x]
            # A folder that disappeared from the visible listing may still be waiting
            # for its first scan. Do not follow it later if it became hidden or a link.
            for root, todo in list(self.rest.items()):
                if under(d, root) or under(root, d):
                    kept = collections.deque(p for p in todo if not under(p, d))
                    if kept:
                        self.rest[root] = kept
                    else:
                        self.rest.pop(root, None)

    def fresh(self):
        """Look again at the folders Windows said have changed."""
        time.sleep(.004)
        for r, last in list(self.blind.items()):
            if self.ready[r].is_set() and time.monotonic() - last > 3:
                self.blind[r] = float("inf")
                t = threading.Thread(target=self.again, args=(r,), daemon=True)
                t.start()
                self.rounds = [x for x in self.rounds if x.is_alive()] + [t]
        self.waited(.3)                         # enough for a small folder, and for the top of a large one. Who finds nothing waits longer, see find()
        # Discard removed subtrees before scanning their parents, in either notification order.
        pending = []
        for d in [self.dirty.pop() for _ in range(len(self.dirty))]:
            if d.endswith("\\**"):
                self.forget(d[:-3])
            else:
                pending.append(d)
        for d in pending:
            root = next((r for r in self.roots if under(d, r)), None)
            if d.endswith("\\*"):
                self.walk(d[:-2], d[:-2])
            elif root and not os.path.isdir(d):
                self.forget(d)
            elif root and (d in self.dirs or not SKIP & set(d.casefold().split("\\"))):
                for r in self.known(d):
                    p = os.path.join(d, r[0])
                    if self.inside(r[0], r[1]) and p not in self.dirs:
                        self.walk(p, root)

    def all(self, wait=4):
        """Everything it knows of right now, as (folder, its rows), and whether there is more that it did not get to."""
        self.hurry.set()
        end = time.perf_counter() + wait
        late = [r for r in self.roots if not self.ready[r].wait(max(0, end - time.perf_counter()))]
        self.fresh()
        with self.lock:
            return list(self.dirs.items()), bool(late or self.rest)

    def filenames(self, query):
        """A bounded look at names already in memory. No index query, disk refresh or content fallback."""
        terms = tidy.wanted(query)
        # A dotted number with a release tag (v2.0-beta, 1.2.3rc1) is
        # still part of a name. A digit alone doesn't rule out .7z or .3gp.
        suffix = ending[0].casefold() if (ending := re.search(r"\.(?!\d+$)[\w-]+$", query)) else ""
        if suffix and re.search(r"\d\.\d+(?:[-_][\w-]+|(?:alpha|beta|rc|dev|pre|preview)\d*|(?:post|rev|[abcrp])\d+)$", query, re.I):
            suffix = ""
        with self.lock:
            folders = list(itertools.islice(self.dirs.items(), 10_000))
            partial = len(folders) < len(self.dirs) or bool(self.dirty or self.rest) or any(not e.is_set() for e in self.ready.values())
        hits, left, end = [], 50_000, time.perf_counter() + .25
        for folder, rows in folders:
            for name, ext, *_ in rows:
                if self.stopped or self.halt:
                    raise Trouble("Stopped looking for files.")
                if not left or len(hits) == 5 or time.perf_counter() >= end:
                    return hits, True
                left -= 1
                if ext == "folder" or name.startswith(".") or name == "Thumbs.db":
                    continue
                low = name.casefold()
                if terms and low.endswith(suffix) and all(t in low for t in terms) and words.same_numbers(query, name):
                    hits.append(f"{name} in {os.path.basename(folder)}")
        return hits, partial

    def find(self, words="", kind="", where=None, when=None, deep=False, *, names_only=False):
        """The best matches first, [(path, bytes, time)], how many there are, and the folders that were still being looked through.
        By name first. When no name fits, or with deep, by what is in the files. A picker asking for names_only must not read unrelated documents."""
        kind = str(kind or "").casefold()
        kind = next((CALLED.get(x, x) for x in (kind, kind.removesuffix("s")) if x in CALLED or x in KINDS), kind)
        ends = KINDS.get(kind, {kind} if kind else set())
        if names_only:
            words = unicodedata.normalize("NFC", str(words or ""))
        want, self.how, self.stopped = tidy.wanted(words), "", False
        a, b = span(when) if when else (0, 1e12)
        shots = bool(when) and kind == "picture"        # a photo counts by the day it was taken. For the last few days also by when it was saved, and so for what he downloaded
        strict, end_shots, later = shots and b - a > 8 * 86400 and "download" not in str(where).casefold(), time.perf_counter() + 2.5, {}
        roots = [str(p) for p in self.where(where)] if where else self.roots
        self.hurry.set()
        known = [] if names_only or kind == "folder" or strict else tidy.index(want, ends, roots, when and (a, b), self.ask)
        end = time.perf_counter() + 4 * (not known)
        behind = [r for r in self.roots if any(under(x, r) for x in roots) and not self.ready[r].wait(max(0, end - time.perf_counter()))]
        self.fresh()
        more = self.waited(0)             # asked first: what it finds after the next lines is not in them

        def overlaps(d):
            return any(under(x, d) or under(d, x) for x in roots)

        if names_only and self.rest and not more and not behind:
            # A picker needs all namesakes, even after an early hit. Resume before taking
            # the snapshot: a deferred folder can already have an old listing in memory.
            end = time.perf_counter() + 3
            for r in list(self.rest):
                if not overlaps(r):
                    continue
                self.walk(r, r, end, overlaps if where else None)
                if self.stopped:
                    return [], 0, roots
        with self.lock:
            there = [(d, rows) for d, rows in self.dirs.items() if any(under(d, r) for r in roots)]
        for r in [r for r in roots if r not in self.dirs]:                      # a folder outside the usual ones is looked through now, as far as a moment goes
            there += self.beyond(r)
        used, found, near, may = self.used.all(), {}, {}, []
        targets = {}

        def target(link):
            if link not in targets:
                targets[link] = self.used.leads(link)
            return targets[link]

        def matches(name):
            flat = unicodedata.normalize("NFC", name).translate(GLUE)
            return all(x in flat for x in want)

        def see(rows):
            for d, name, ext, n, made, changed in rows:
                if (ext == "folder") != (kind == "folder") or ends and ext not in ends or name == "Thumbs.db":
                    continue
                low = name.casefold()
                if names_only and want and not matches(low):
                    continue
                opened = used.get(low, (0,))[0] if when else 0
                if names_only and opened:
                    # A shortcut to yesterday's report is not evidence about a namesake elsewhere.
                    if not a <= opened <= b or Path(target(used[low][1]) or "") != Path(d, name):
                        opened = 0
                fits, t = a <= made <= b or a <= changed <= b or when and a <= opened <= b, max(made, changed, opened)
                if shots and max(made, changed) >= a and ext in tidy.SHOTS and (day := self.taken(os.path.join(d, name), (n, changed), end_shots)):       # no file is older than its photo
                    if a <= day <= b:
                        fits, t = True, day
                    elif strict:
                        if fits and not want:
                            later[os.path.join(d, name)] = t, n
                        continue
                if not fits:
                    continue
                if want and not names_only:     # this runs for every file he has, so the slow part comes last
                    flat = low.translate(GLUE)
                    hits = [x in flat for x in want]
                    if not all(hits) and not all(h or x in d.casefold() for h, x in zip(hits, want)):
                        if any(hits) and 2 * sum(h or x in d.casefold() for h, x in zip(hits, want)) >= len(want):
                            near[os.path.join(d, name)] = (sum(hits), t, n)
                        if n and ext in tidy.READS:
                            may.append((t, n, d, name))
                        continue
                    found[os.path.join(d, name)] = (100 + sum(hits) + (len(want) > 1 and "".join(want) in flat) + (ext == "folder" and "".join(want) == flat), t, n)     # "the harbor folder" is Harbor, not a newer harbor_old
                else:
                    found[os.path.join(d, name)] = (100, t, n)
        see((d, *r) for d, rows in there for r in rows)
        if not found and more:
            self.waited(1.5)
            had = {d: set(rows) for d, rows in there}
            with self.lock:
                there = [(d, rows) for d, rows in self.dirs.items() if any(under(d, r) for r in roots)]
            see((d, *r) for d, rows in there for r in rows if r not in had.get(d, ()))
        if not where and (want or when):        # what he opened himself, wherever it lies
            mine = {os.path.basename(p).casefold() for p in [*found, *near]} | {m[3].casefold() for m in may}
            far = [link for name, (t, link) in sorted(used.items(), key=lambda x: -x[1][0]) if (name not in mine or names_only and want) and a <= t <= b and
                   (not ends or os.path.splitext(name)[1][1:] in ends) and (not want or (matches(name) if names_only else any(x in name for x in want)))][:12]
            see((os.path.dirname(p), *r) for p in filter(None, map(target, far)) for r in self.scan(os.path.dirname(p), os.path.basename(p)))
        named = bool(found) and not deep        # then a file that only mentions it is not one he asked for, and "all of them" must not mean it either
        for p, n, t in known:
            if not named or all(x in p.casefold().translate(GLUE) for x in want):
                found.setdefault(p, (50, t, n))
        slow = [r for r in list(self.rest) if overlaps(r)]
        if want and not names_only and not known and (deep or not found):
            rows = [(os.path.join(d, name), size_, t) for t, size_, d, name in heapq.nlargest(3000, may)]
            inside, n = self.reader.look(rows, want, stopped=lambda: self.stopped)
            found.update({p: (inside[p], t, size_) for p, size_, t in rows if p in inside})
            if inside:
                self.how = "by what is in it"
            if n < len(may):
                self.how += f"{'; ' if self.how else ''}I looked into the newest {n} of {len(may)} files that can be read"
        if not names_only and not found and slow and not self.stopped:         # more than the first look round got to: a little further now, and further still next time
            end, had = time.perf_counter() + 3, set(self.dirs)
            for r in slow:
                self.walk(r, r, end)
            see((d, *r) for d in list(self.dirs) if d not in had and any(under(d, x) for x in roots) for r in self.dirs[d])
        if not found and later and not names_only:
            found, self.how = {p: (1, t, n) for p, (t, n) in later.items()}, "saved then, but the photos are from another time"
        if shots and time.perf_counter() > end_shots:
            self.how += "; " * bool(self.how) + "not every photo was asked for its day; ask again and I go on"
        if not found and near:
            found, self.how = near, "not all of your words fit"
        if not found and (any(r in self.rest for r in slow) or self.waited(0)):
            self.how = "there is more in there than I got to; ask again and I go on"
        best = sorted(found.items(), key=lambda x: x[1][:2], reverse=True)
        if names_only:
            behind.extend(r for r in slow if r not in behind and (not where or any(map(overlaps, self.rest.get(r, ())))))
            if more and not behind:
                behind = roots
        return [(p, n, t) for p, (_, t, n) in best[:2000]], len(best), behind

    def taken(self, path, stamp, until):
        """The day of a photo, read once. Nothing when there is no time left for it now."""
        if self.days.get(path, (None,))[0] != stamp:
            if time.perf_counter() > until or self.stopped:
                return None
            self.days[path] = stamp, tidy.taken(path)
        return self.days[path][1]

    def beyond(self, root, seconds=1.5):
        """The same rows of a folder that is not kept in memory, those nearest the top first."""
        out, todo, end = [], collections.deque([root]), time.perf_counter() + seconds
        while todo and time.perf_counter() < end and not self.stopped:
            d = todo.popleft()
            out.append((d, self.scan(d)))
            todo += [os.path.join(d, r[0]) for r in out[-1][1] if self.inside(r[0], r[1])]
        return out

    def refresh_vault_folders(self, local_entries, check):
        """A file save need not invalidate a vault name. Leave tree changes for fresh()."""
        left, end, seen = 2_048, time.perf_counter() + .25, set()
        while self.dirty:
            pending = tuple(itertools.islice(self.dirty, 5))
            changed = sorted((d for d in pending if d not in seen), key=len, reverse=True)     # what lies deepest first: looking there changes the date of the folder above
            if not changed or len(seen) + len(self.dirty) > 4:
                return
            for d in changed:
                check()
                if d not in self.dirs or not any(under(d, r) for r in self.ready):
                    return
                old, rows = self.dirs[d], []
                left -= len(old)
                if left < 0 or time.perf_counter() >= end:
                    return
                # Take the notification first so a new change during the scan survives.
                seen.add(d)
                self.dirty.discard(d)
                try:
                    with local_entries(Path(d)) as entries:
                        for e in entries:
                            check()
                            left -= 1
                            if left < 0 or time.perf_counter() >= end:
                                return
                            s = e.stat(follow_symlinks=False)
                            if s.st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN:
                                continue
                            if s.st_file_attributes & 0x441400:
                                return
                            kind = "folder" if s.st_file_attributes & stat.FILE_ATTRIBUTE_DIRECTORY else os.path.splitext(e.name)[1][1:].casefold()
                            rows.append((e.name, kind, s.st_size, s.st_ctime, s.st_mtime))
                    check()
                    # Saving a file inside a subfolder bumps only its mtime in the parent.
                    if time.perf_counter() >= end or {(r[0], r[3]) for r in old if r[1] == "folder"} != {(r[0], r[3]) for r in rows if r[1] == "folder"}:
                        return
                    self.dirs[d] = rows
                except (OSError, Trouble):
                    check()                         # Stop and the lookup deadline still take priority
                    return
                finally:
                    if self.dirs.get(d) is not rows:
                        self.dirty.add(d)

    def markdown(self, title, where):
        """A named note in one local folder. Never ask the content index, recent files or Reader."""
        todo, found, left, end = collections.deque(), [], 20_000, time.perf_counter() + 1.5

        def check():
            if self.stopped or self.halt:
                raise Trouble("Stopped looking for the note.")
            if left < 0 or time.perf_counter() >= end:
                raise Trouble("I could not check the whole vault in time. Name a smaller folder.")

        def local_entries(folder):
            # realpath and isdir can follow a junction to a server. Check every
            # component before listing, including queued and changed folders.
            if not re.match(r"^[A-Za-z]:\\", str(folder)) or folder.parent == folder or ".." in folder.parts or k.GetDriveTypeW(folder.anchor) not in (2, 3):
                raise Trouble("Name one local folder without links for the note.")
            at = Path(folder.anchor)
            for part in folder.parts[1:]:
                check()
                at /= part
                if os.lstat(at).st_file_attributes & 0x441400:
                    raise Trouble("Name one local folder without links for the note.")
            check()
            return os.scandir(folder)

        check()
        scope = where.replace("\\", "/")
        if not scope or scope.startswith("/") or "//" in scope or any(x.startswith(".") for x in scope.split("/")) or ":" in scope[2:]:
            raise Trouble("Name one local folder or vault for the note.")
        # The general resolver probes drives before returning a path and strips
        # "my" and "folder" even from a literal folder name. Resolve here first.
        first, _, rest = scope.partition("/")
        if re.match(r"^[A-Za-z]:/", scope):
            roots = [Path(scope)]
        elif ":" in scope:
            raise Trouble("Name one local folder or vault for the note.")
        elif rest and first.casefold() in self.places:
            roots = [p / rest for p in self.places[first.casefold()]]
        else:
            # A short name needs an unambiguous folder. A usual folder
            # (Documents, for example) can share its name with another vault.
            roots = list(self.places.get(scope.casefold(), ()))
            with self.lock:
                if self.rest or any(not ready.is_set() for ready in self.ready.values()):
                    raise Trouble("The folder list is incomplete. Give the full path of one local vault.")
                if self.dirty:
                    self.refresh_vault_folders(local_entries, check)
                    check()
                if self.dirty or self.rest:
                    raise Trouble("The folder list is incomplete. Give the full path of one local vault.")
                for d in self.dirs:
                    left -= 1
                    check()
                    if os.path.basename(d).casefold() == scope.casefold() and Path(d) not in roots:
                        roots.append(Path(d))
                        if len(roots) > 1:
                            break
        if not roots:
            raise Trouble("I do not know that vault. Give the full path of one local folder.")
        if len(roots) != 1:
            raise Trouble("There is more than one folder with that name. Give the full path of the vault.")
        root = Path(roots[0])
        title = title.casefold()
        names = {title} if title.endswith((".md", ".markdown")) else {title + ".md", title + ".markdown"}
        todo.append(root)
        while todo:
            check()
            folder = todo.popleft()
            try:
                with local_entries(folder) as entries:
                    for e in entries:
                        left -= 1
                        check()
                        if e.name.startswith("."):
                            continue
                        attributes = e.stat(follow_symlinks=False).st_file_attributes
                        check()
                        if attributes & stat.FILE_ATTRIBUTE_HIDDEN:
                            continue
                        if attributes & 0x441400:
                            # An inaccessible subtree or exact match prevents
                            # both a negative result and a claim of uniqueness.
                            if attributes & stat.FILE_ATTRIBUTE_DIRECTORY or e.name.casefold() in names:
                                raise Trouble("I could not check the whole vault. Name a local folder without links or online-only notes.")
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if self.inside(e.name, "folder"):
                                todo.append(Path(e.path))
                        elif e.name.casefold() in names and e.is_file(follow_symlinks=False):
                            found.append(str(Path(e.path).relative_to(root)))
            except OSError:
                raise Trouble("I could not check the whole folder. Give the path of a readable folder.")
        check()
        return found

    def where(self, name):
        """The folders a name means: a usual one, a full path, "documents/taxes", or a folder of that name inside the usual ones."""
        name = str(name).strip().strip("\"'")
        first, _, rest = name.replace("\\", "/").partition("/")
        known = self.places.get(re.sub(r"^my | folder$", "", first.casefold()))
        if known:
            return [p / rest for p in known] if rest else known
        if re.match(r"[a-z]:[\\/]", name, re.I) and os.path.isdir(name):
            return [Path(os.path.normpath(name))]
        if (m := re.fullmatch(r"(?:my |the )?(?:([a-z]):(?: drive)?|([a-z]) drive|drive ([a-z]):?)", name, re.I)) and os.path.isdir(at := f"{m[1] or m[2] or m[3]}:\\".upper()):
            return [Path(at)]                   # "my D drive"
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


class Shown(c.Structure):
    """How Windows shows a file or a folder."""
    _fields_ = [("icon", P), ("n", I), ("kind", w.DWORD), ("name", w.WCHAR * 260), ("type", w.WCHAR * 80)]


shell.SHGetFileInfoW.argtypes, shell.SHGetFileInfoW.restype = [w.LPCWSTR, w.DWORD, P, w.UINT, w.UINT], c.c_size_t


def shown_as(folder):
    """Its name on the disk, and the one on the screen: Documents is Dokumente in a German Windows. In small letters."""
    info = Shown()
    shell.SHGetFileInfoW(str(folder), 0, c.byref(info), c.sizeof(info), 0x200)
    return {x.casefold() for x in (os.path.basename(folder), info.name) if x}


PROGRESS = c.WINFUNCTYPE(w.DWORD, *[c.c_longlong] * 4, w.DWORD, w.DWORD, w.HANDLE, w.HANDLE, P)
pc.k.CopyFileExW.argtypes, pc.k.CopyFileExW.restype = [w.LPCWSTR, w.LPCWSTR, PROGRESS, P, P, w.DWORD], w.BOOL


def poured(a, b, stopped):
    """One file, copied by Windows: with its dates and with what hangs on it, such as the mark that it came from the internet. Never over one that is there. stopped is asked all the time."""
    held = P()
    def progress(total, done, size, through, stream, why, source, dest, data):
        if stopped():
            return 1
        if dest and not held.value:
            # Keep the very file Windows is writing. Reopening b after the copy
            # could give us a sync client's replacement instead.
            k.DuplicateHandle(P(-1), dest, P(-1), c.byref(held), 0, False, 2)
        return 0
    try:
        if stopped() or not pc.k.CopyFileExW(a, b, PROGRESS(progress), None, None, 1):    # fail if the name is taken
            why = 1235 if stopped() else c.get_last_error()
            raise Trouble("stopped; the original is untouched") if why == 1235 else Trouble("there is not enough room for it there") if why in (39, 112) else c.WinError(why)
        # CopyFileEx finishes the timestamps after its last progress callback.
        return copy_stamp(held) if held.value else None
    finally:
        if held.value:
            k.CloseHandle(held)


def hydrated_file(h, attributes):
    """Only a local, non-directory cloud placeholder, never a symlink or junction."""
    if attributes & (stat.FILE_ATTRIBUTE_DIRECTORY | 0x441000):  # offline or recall on open/data access
        return False
    info = (w.DWORD * 2)()     # FileAttributeTagInfo
    return bool(k.GetFileInformationByHandleEx(h, 9, c.byref(info), c.sizeof(info))
                and info[1] & ~0xF000 == 0x9000001A)     # IO_REPARSE_TAG_CLOUD through _F


def copy_stamp(h, source=False):
    """The open object and its timestamps. Some filesystems coalesce rapid changes."""
    identity = (c.c_ulonglong * 3)()       # FILE_ID_INFO: volume serial and 128-bit file ID
    basic = (c.c_longlong * 5)()           # FILE_BASIC_INFO: four timestamps and attributes
    if (k.GetFileInformationByHandleEx(h, 18, c.byref(identity), c.sizeof(identity))
            and k.GetFileInformationByHandleEx(h, 0, c.byref(basic), c.sizeof(basic))
            and any(identity[1:]) and not basic[4] & 0x401000):
        if basic[4] & stat.FILE_ATTRIBUTE_REPARSE_POINT and not (source and hydrated_file(h, basic[4])):
            return None
        # Children change a directory's times. Windows only removes it once empty.
        if basic[4] & stat.FILE_ATTRIBUTE_DIRECTORY:
            return bytes(identity)
        if basic[3]:
            return bytes(identity), basic[2], basic[3]


@contextlib.contextmanager
def copy_handle(path, removing=False, stable=False):
    # Open a reparse point itself. Deny writes and renames during the final check.
    # A cross-volume move also needs FILE_READ_DATA on the handle used for deletion.
    access = (0x10000 if removing else 0) | (0x81 if stable or not removing else 0x80)
    h = k.CreateFileW(os.fsdecode(path), access, 1 if removing or stable else 3, None, 3, 0x02200000, None)
    try:
        yield h if h != P(-1).value else None
    finally:
        if h != P(-1).value:
            k.CloseHandle(h)


def undo_partial(created):
    """Discard only entries we actually created, children first. Never traverse the destination."""
    for path, stamp in reversed(created.items()):
        if stamp:
            with copy_handle(path, removing=True) as h:
                if h and copy_stamp(h) == stamp:
                    flags = w.DWORD(0x11)     # FileDispositionInfoEx: delete, including read-only copies.
                    k.SetFileInformationByHandle(h, 21, c.byref(flags), c.sizeof(flags))


def copy_folder(source, dest, bring, stopped, created, evidence):
    """A name only belongs to us after exclusive creation. Keep a receipt even in the middle of a tree."""
    skip = round_and_round(source, dest)

    def walk(a, b):
        entries = []
        with os.scandir(a) as scan:
            for entry in scan:
                if stopped():
                    raise Trouble("stopped; the original is untouched")
                entries.append(entry)
        ignore = set(skip(a, [entry.name for entry in entries])) if skip else set()
        if stopped():
            raise Trouble("stopped; the original is untouched")
        os.mkdir(b)
        # Hold the parent against renames until its children have been copied.
        with copy_handle(b) as h:
            created[b] = copy_stamp(h) if h else None
            if not h:
                raise Trouble("the destination folder could not be checked")
            s = os.lstat(b)
            if stat.S_ISDIR(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 0x401400:
                evidence[b] = s.st_dev, s.st_ino
            else:
                raise Trouble("the destination folder changed")
            for entry in entries:
                if entry.name in ignore:
                    continue
                if stopped():
                    raise Trouble("stopped; the original is untouched")
                x, y = entry.path, os.path.join(b, entry.name)
                try:
                    if entry.is_dir():
                        walk(x, y)
                    else:
                        bring(x, y)
                except shutil.Error:
                    raise
                except OSError as e:
                    raise shutil.Error([(x, y, str(e))]) from e
            shutil.copystat(a, b)

    walk(source, dest)


def cleared(folder):
    """Takes the half copy of a folder away again, also files that are marked as read-only, as in every git repository. Is all of it gone?"""
    def again(do, path, _):
        with contextlib.suppress(OSError):
            os.chmod(path, stat.S_IWRITE)
            do(path)
    shutil.rmtree(folder, onerror=again)
    return not os.path.lexists(folder)


def copy_identity(path, *, existing=False):
    # A downloaded cloud document can be one of the user's two existing files.
    # We still never claim a reparse point as a copy that we made.
    with copy_handle(path) as h:
        return copy_stamp(h, source=existing) if h else None


def move_identity(path):
    # Check before creating the destination. A cloud placeholder may be a local
    # file, but an online-only item, link or unverifiable source must stay put.
    stamp = copy_identity(path, existing=True)
    if not stamp:
        raise Trouble("I could not verify the original, so I left it in place")
    return stamp


def move_key(stamp):
    """Directories keep their ID. Files also need the write and change times after the rename."""
    if stamp:
        return stamp.hex() if isinstance(stamp, bytes) else f"{stamp[0].hex()}:{stamp[1]}:{stamp[2]}"


def drag_size(h):
    size = c.c_longlong()
    if not k.GetFileSizeEx(h, c.byref(size)) or size.value < 0:
        raise Trouble("I could not verify the file size")
    return size.value


def drag_tree(path, stopped):
    """Bind a folder drag to the entries it carries. A directory ID alone survives new children."""
    until, left = time.monotonic() + 2, 4096
    digest = hashlib.sha256()
    def check():
        if stopped():
            raise Trouble("stopped")
        if left < 0 or time.monotonic() > until:
            raise Trouble("the folder is too large to verify for a drag")

    def visit(folder, depth):
        nonlocal left
        names = set()
        with os.scandir(folder) as entries:
            for entry in entries:
                left -= 1
                check()
                if entry.name in names:
                    raise Trouble("the folder changed while I checked it")
                names.add(entry.name)
        for name in sorted(names):
            check()
            if depth >= 64 or name.endswith((" ", ".")) or ":" in name:
                raise Trouble("I could not verify everything in the folder")
            child = os.path.join(folder, name)
            with copy_handle(child, stable=True) as h:
                stamp = h and copy_stamp(h)
                if not stamp:                     # includes links, junctions and placeholders
                    raise Trouble("I could not verify everything in the folder")
                digest.update(json.dumps([depth, name, move_key(stamp), None if isinstance(stamp, bytes) else drag_size(h)]).encode())
                if isinstance(stamp, bytes):
                    visit(child, depth + 1)
        # A new sibling may have appeared while we were inside a subfolder.
        with os.scandir(folder) as entries:
            for entry in entries:
                check()
                if entry.name not in names:
                    raise Trouble("the folder changed while I checked it")
                names.remove(entry.name)
        if names:
            raise Trouble("the folder changed while I checked it")

    visit(path, 0)
    check()
    return digest.hexdigest()


@contextlib.contextmanager
def drag_parents(path, other, stopped):
    """Keep both paths pinned through the rename. Only parent IDs, never their times, matter."""
    parents = []
    with contextlib.ExitStack() as held:
        for end in (path, other) if other else (path,):
            drive, tail = os.path.splitdrive(end)
            root = drive + "\\"
            parts = tail.replace("/", "\\").split("\\")
            if (not re.fullmatch("[a-zA-Z]:", drive) or parts[0] or not 1 < len(parts) <= 65
                    or any(not n or n.endswith((" ", ".")) or ":" in n for n in parts[1:])
                    or k.GetDriveTypeW(root) not in (2, 3, 6)):
                raise Trouble("I could not verify a local folder for this drag")
            for name in parts[1:-1] or [""]:   # a file at the root of a drive
                if stopped():
                    raise Trouble("stopped")
                root = os.path.join(root, name)
                # Windows must open the destination directory for writing during the
                # rename. Share read/write here, still denying deletion and rename.
                h = held.enter_context(copy_handle(root))
                stamp = h and copy_stamp(h)
                if not isinstance(stamp, bytes):
                    raise Trouble("I could not verify the folder path")
            parents.append(move_key(stamp))
        yield parents


@contextlib.contextmanager
def drag_entry(path, other, stopped, *, moving=False):
    """The checked handle itself will be renamed. Reopening the name could take a replacement."""
    with drag_parents(path, other, stopped) as parents, copy_handle(path, removing=moving, stable=True) as h:
        if not h and moving and c.get_last_error() in (5, 32, 33):
            raise PermissionError("the file is in use")
        stamp = h and copy_stamp(h, source=True)
        if not stamp:
            raise Trouble("I could not verify the file to move")
        receipt = dict(parents=parents, item=move_key(stamp))
        if isinstance(stamp, bytes):
            receipt["tree"] = drag_tree(path, stopped)
        else:
            receipt["size"] = drag_size(h)
        yield h, stamp, receipt


def drag_rename(h, target):
    """FileRenameInfo with no replace flag. RootDirectory is null, so the name is absolute."""
    raw = target.encode("utf-16-le")
    class Rename(c.Structure):
        _fields_ = [("flags", w.DWORD), ("root", P), ("length", w.DWORD), ("name", w.WCHAR * (len(raw) // 2 + 1))]
    info = Rename(length=len(raw))
    c.memmove(c.addressof(info) + Rename.name.offset, raw, len(raw))
    if not k.SetFileInformationByHandle(h, 3, c.byref(info), c.sizeof(info)):
        raise c.WinError(c.get_last_error())


class DragMoves(list):
    """Keep the old three-field move and bin rows. Their identities travel beside them."""
    def __init__(self):
        super().__init__()
        self.identities = {}


def same_contents(source, target, stopped):
    """Compare the two locked files without resolving either name again.
    A rapid edit can have the same length, write time *and* change time."""
    first, second = c.c_longlong(), c.c_longlong()
    if (not k.GetFileSizeEx(source, c.byref(first)) or not k.GetFileSizeEx(target, c.byref(second))
            or first.value < 0 or first.value != second.value):
        return False
    # A sharing violation can retry the whole check with the same target.
    if not k.SetFilePointerEx(source, 0, None, 0) or not k.SetFilePointerEx(target, 0, None, 0):
        return False
    left = first.value
    size = min(left, 512 * 1024)
    a, b, read = c.create_string_buffer(size), c.create_string_buffer(size), w.DWORD()
    while left:
        n = min(left, size)
        for h, buf in ((source, a), (target, b)):
            if stopped() or not k.ReadFile(h, buf, n, c.byref(read), None) or read.value != n:
                return False
        if a[:n] != b[:n]:
            return False
        left -= n
    return not stopped()


def named_streams(h):
    """Names and sizes on this handle, or None when the list can't be trusted."""
    data = c.create_string_buffer(65536)
    if not k.GetFileInformationByHandleEx(h, 7, data, len(data)):    # FileStreamInfo
        flags = w.DWORD()
        if (k.GetVolumeInformationByHandleW(h, None, 0, None, None, c.byref(flags), None, 0)
                and not flags.value & 0x40000):                    # FILE_NAMED_STREAMS
            return {}
        return None
    streams, at = {}, 0
    while at + 24 <= len(data):
        step, length, size = struct.unpack_from("<IIq", data, at)
        end = at + 24 + length
        if length % 2 or end > len(data) or size < 0 or step and at + step < end:
            return None
        try:
            name = data[at + 24:end].decode("utf-16-le")
        except UnicodeError:
            return None
        if name in streams or not re.fullmatch(r":[^:/\\\0]*:\$DATA", name):
            return None
        streams[name] = size
        if not step:
            if streams.pop("::$DATA", None) is None:
                return None
            return streams
        at += step


def identical_files(source, target, stopped, held):
    """Hold every compared stream until the deletion decision. A browser's
    download mark, for example, isn't part of the ordinary file bytes."""
    if not same_contents(source, target, stopped):
        return False
    streams = named_streams(source)
    if streams is None or named_streams(target) != streams:
        return False

    def opened(h, name):
        path = c.create_unicode_buffer(32768)
        if not 0 < k.GetFinalPathNameByHandleW(h, path, len(path), 0) < len(path):
            return None
        # Share the primary handle's delete access, but deny writes.
        stream = k.CreateFileW(path.value + name, 0x81, 5, None, 3, 0x02200000, None)
        if stream == P(-1).value:
            return None
        held.callback(k.CloseHandle, stream)
        stamp = copy_stamp(h, source=True)
        if stamp and copy_stamp(stream, source=True) == stamp:
            return stream

    for name in streams:
        if stopped():
            return False
        a, b = opened(source, name), opened(target, name)
        if not a or not b or not same_contents(a, b, stopped):
            return False
    return named_streams(source) == streams == named_streams(target) and not stopped()


def discard_duplicate(a, b, original, receipt):
    """Keep a stable handle on the unchanged original while undoing just our copy."""
    if not original or not receipt:
        return False
    with copy_handle(a, stable=True) as source:
        if not source or copy_stamp(source, source=True) != original:
            return False
        # Stop must stay responsive even if the copy is very large. If the
        # cleanup cannot finish its own check promptly, keep both files.
        until = time.monotonic() + .3
        with copy_handle(b, removing=True, stable=True) as target, contextlib.ExitStack() as held:
            if (not target or copy_stamp(target) != receipt
                    or not identical_files(source, target, lambda: time.monotonic() >= until, held)):
                return False
            flags = w.DWORD(0x11)
            if not k.SetFileInformationByHandle(target, 21, c.byref(flags), c.sizeof(flags)):
                return False
        return not os.path.lexists(b)


@contextlib.contextmanager
def replacing(host, a, b, did, stopped):
    """The approval covers these two entries. Keep this replacement's exact bin receipt until it succeeds."""
    def entries():
        original = move_identity(a)    # even a same-letter move may cross a mount point
        with copy_handle(a, stable=True) as source, copy_handle(b, stable=True) as target:
            prior = target and copy_stamp(target, source=True)
            if not source or copy_stamp(source, source=True) != original or not prior:
                raise Trouble("I could not verify the files to replace, so I left both in place")
            # Both entries stay read-only while checked. Timestamps can have
            # the same value across a quick edit, even on a local drive.
            def content(path, stamp):
                if isinstance(stamp, bytes):     # directories have only an identity
                    return os.lstat(path).st_mtime_ns
                try:
                    return undo.file_digest(path, stopped)
                except OSError as e:
                    raise Trouble("stopped; the original is untouched" if stopped() else
                                  "I could not read both files to verify the replacement, so I left them in place") from e
            return original, prior, content(a, original), content(b, prior)

    before = entries()
    bin_takes([b])
    if not host.approve(f"Replace {os.path.basename(b)} in {os.path.basename(os.path.dirname(b))}", "The old one goes to the Recycle Bin"):
        raise Declined(f"{os.path.basename(b)} already exists there, so I left both as they are")
    if stopped():
        raise Trouble("stopped; the original is untouched")
    if entries() != before:
        raise Trouble("one of the files changed during approval, so I left both as they are")
    if stopped():
        raise Trouble("stopped; the original is untouched")
    notes = {}
    try:
        recycle(b, notes=notes)
        if stopped():
            raise Trouble("stopped; the original is untouched")
        yield before[0]
    except (OSError, Trouble):
        if notes.get(b) and not os.path.lexists(b):
            with contextlib.suppress(OSError, Trouble):
                if unbin(b, binned(b, notes[b])):
                    notes.clear()
        raise
    finally:
        if notes.get(b):
            if did is not None:
                did.append(["bin", b, notes[b]])
            else:
                undo.recycled(host, [b], receipts=notes)


def finish_move(a, b, original, receipt, stopped):
    """Keep the destination stable while removing exactly the file we copied."""
    with copy_handle(b, stable=True) as target:
        if not receipt or not target or copy_stamp(target) != receipt:
            raise Trouble("I could not verify the copy, so I left the original where it is")
        if patient(lambda: not stopped() and left_behind(a, original, stopped, target), .3):
            return
    # Close the deny-delete handle before cleaning up our cancelled copy.
    if discard_duplicate(a, b, original, receipt):
        raise Trouble("stopped; the original is untouched")
    raise Trouble("stopped; I could not safely remove the copy, so I left it in place")


def left_behind(path, original, stopped, target):
    """Revalidate after every sharing violation. Do not reopen the name for deletion."""
    with copy_handle(path, removing=True, stable=True) as h, contextlib.ExitStack() as held:
        if not h:
            reason = c.get_last_error()
            if reason == 2:     # Windows reports the file itself is gone
                return True
            raise c.WinError(reason)
        if copy_stamp(h, source=True) != original:
            raise Trouble("the original changed during the move, so I left both files")
        if not identical_files(h, target, stopped, held):
            if stopped():
                return False
            raise Trouble("I could not verify identical contents, so I left both files")
        if stopped():
            return False
        flags = w.DWORD(0x11)         # FileDispositionInfoEx, including a read-only original
        if not k.SetFileInformationByHandle(h, 21, c.byref(flags), c.sizeof(flags)):
            raise c.WinError(c.get_last_error())
        return True


def round_and_round(top, to):
    """For copying a folder: which links in it to leave out, because they lead back to a folder they lie in, or into the copy, and there would be no end."""
    real = lambda p: os.path.normcase(os.path.realpath(p))
    ways = {top: (real(top), frozenset((real(top), real(to))))}

    def leave(folder, names):
        (here, above), out = ways.pop(folder), []
        for name in names:
            path = os.path.join(folder, name)
            try:
                kind = os.lstat(path).st_file_attributes
            except OSError:
                kind = 0x410                    # nobody knows, so it is taken for a link to a folder: that one is looked at closest
            at = real(path) if kind & 0x400 else os.path.join(here, os.path.normcase(name))          # only a link can lead anywhere else
            if at in above:
                out.append(name)
            elif kind & 0x410:
                ways[path] = at, above | {at}
        return out
    return leave


def bin_folder(drive):
    """His part of the Recycle Bin on that drive."""
    import win32api
    import win32security as s
    me = s.ConvertSidToStringSid(s.GetTokenInformation(s.OpenProcessToken(win32api.GetCurrentProcess(), 8), s.TokenUser)[0])
    return os.path.join(drive + "\\", "$Recycle.Bin", me)


def note_names(drive):
    with contextlib.suppress(OSError):
        return {n for n in os.listdir(bin_folder(drive)) if n.startswith("$I")}
    return set()


def really_at(path):
    """Where this really is, also when it has gone: the folder it is in may be a link to another drive, a letter given to a folder, or said with its short name, RUNNER~1.
    The Recycle Bin is the one of the drive where it really is, and it writes down that place. What is itself a link stays that link."""
    path, buf = os.path.abspath(path), c.create_unicode_buffer(33000)
    folder, name = os.path.split(path)
    return os.path.join(os.path.realpath(folder), os.path.basename(buf.value) if k.GetLongPathNameW(path, buf, 33000) else name) if name else path


def origin(note):
    """Where the thing with this note was."""
    return Path(note).read_bytes()[28:].decode("utf-16-le", "replace").split("\0")[0]


def came_from(note):
    return origin(note).casefold()


def short_for(short, name):
    """Can QUARTE~1.TXT be the short name of quarterly report.txt? Once a file has gone, Windows no longer says."""
    (at, a), (where, b) = os.path.split(short.casefold()), os.path.split(name.casefold())
    (a, x), (b, y) = os.path.splitext(a), os.path.splitext(b)
    return at == where and "~" in a and a[:2] == re.sub(r"[ .]", "", b)[:2] and x == y[:4]


def bin_notes(drive, most=100, but=()):
    """{where it came from, without case: its note} of what was put in the Recycle Bin last. Each thing in there has a small file beside it that says where it came from.
    but: names of notes that do not count."""
    try:
        notes = sorted((e for e in os.scandir(bin_folder(drive)) if e.name.startswith("$I") and e.name not in but), key=lambda e: -e.stat().st_mtime)[:most]
    except OSError:
        return {}
    found = {}
    for e in reversed(notes):                   # the newest wins
        try:
            found[patient(lambda: came_from(e.path), .2)] = Path(e.path)
        except FileNotFoundError:               # another program took this one out just now: the others are still there
            pass
        except OSError:                         # held by another program: an older file from the same place may not pass for it
            found.clear()
    return found


def binned(path, name=None, since=0, notes=None):
    """Is this in his Recycle Bin? Gives its note. name: what recycle() said its note is called, because other files from the same place can be in there too.
    Without one it is the last from there, if that was put in at this time or later. PermissionError: it is in there, and another program does not let go of it."""
    try:
        if name:
            note = Path(bin_folder(os.path.splitdrive(really_at(path))[0]), name)
            was, at = patient(lambda: came_from(note)), really_at(path).casefold()
            return note if was == at or short_for(at, was) else None
        note = (bin_notes(os.path.splitdrive(really_at(path))[0], 5000) if notes is None else notes).get(really_at(path).casefold())
        return note if note and note.stat().st_mtime >= since else None
    except OSError as e:
        if name and isinstance(e, PermissionError):
            raise
        return None


def unbin(path, note):
    """Back from the Recycle Bin to where it was, by its note. False when it is not in there any more, or something else has its place now."""
    if note is None or os.path.lexists(path) or not os.path.lexists(thing := note.with_name("$R" + note.name[2:])) or os.path.lexists(to := patient(lambda: origin(note))):
        return False
    os.makedirs(os.path.dirname(to), exist_ok=True)
    patient(lambda: os.rename(thing, to))       # with its whole name, also when it was said with the short one
    with contextlib.suppress(OSError):          # it is back. A note without its thing shows nowhere
        patient(lambda: note.unlink(True), .3)
    shell.SHUpdateRecycleBinIcon()
    return True


def drag_bin_missing(drive, receipt):
    """A failed lookup alone cannot retire Undo. Check the exact note and its payload."""
    if not re.fullmatch("[a-zA-Z]:", drive) or k.GetDriveTypeW(drive + "\\") != 3:
        return False
    folder = bin_folder(drive)
    for name in (receipt, "$R" + receipt[2:]):
        try:
            os.lstat(os.path.join(folder, name))  # lexists also says no on access errors
        except FileNotFoundError as e:
            if getattr(e, "winerror", None) not in (None, 2, 3):
                return False
            os.stat(drive + "\\")                 # the disk itself may have gone away
            return True
    return False


def past_bin(paths):
    """Why Windows would destroy these and not keep them in the Recycle Bin. "" when they go in. It says nothing about it when the bin is switched off for their drive.
    When they are too big for it, it asks him on the screen, and whoever deletes waits for that."""
    def value(root, key, name):
        with contextlib.suppress(OSError):
            with winreg.OpenKey(root, key) as h:
                return winreg.QueryValueEx(h, name)[0]
    drives = {}
    for p in paths:
        drives.setdefault(os.path.splitdrive(really_at(p))[0].upper(), []).append(str(p))
    for drive, mine in drives.items():
        if k.GetDriveTypeW(drive + "\\") != 3:
            return f"{drive}\\ has no Recycle Bin"
        if any(value(root, BIN_POLICY, "NoRecycleFiles") for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE)):
            return "the Recycle Bin is switched off on this PC"
        volume = c.create_unicode_buffer(64)
        if len(drive) != 2 or not k.GetVolumeNameForVolumeMountPointW(drive + "\\", volume, 64):        # a disk without a letter, for one: nobody could look whether they arrived
            return f"I cannot see the Recycle Bin of {drive}"
        key = BIN + "\\Volume\\" + volume.value[10:].strip("\\")
        if value(winreg.HKEY_CURRENT_USER, key, "NukeOnDelete"):
            return f"the Recycle Bin is switched off for {drive} (right-click it, Properties)"
        room = value(winreg.HKEY_CURRENT_USER, key, "MaxCapacity")
        if isinstance(room, int) and weight(mine, room << 20) > room << 20:
            return f"the Recycle Bin of {drive} only takes {size(room << 20)}"
    return ""


def weight(paths, most, wait=5):
    """How much is in these files and folders. A link counts as nothing: only the link goes. It stops when that is more than most, and after some seconds: Windows itself asks before it destroys what is too big."""
    total, end, left = 0, time.monotonic() + wait, [str(p) for p in paths]
    while left and total <= most and time.monotonic() < end:
        p = left.pop()
        with contextlib.suppress(OSError):
            s = os.lstat(p)
            if s.st_reparse_tag in (0xA0000003, 0xA000000C):         # to a folder, or to a file
                continue
            if s.st_file_attributes & 16:
                left += (e.path for e in os.scandir(p))
            else:
                total += s.st_size
    return total


def bin_takes(paths):
    """Before he is asked: he says yes to the Recycle Bin, and not to for good."""
    if why := past_bin(paths):
        it = "it" if len(paths) == 1 else "they"
        raise Trouble(f"{why}, so {it} would be gone for good. I left {'it' if it == 'it' else 'them'}")


def recycle(*paths, notes=None):
    """Into the Recycle Bin, never past it: where there is none, or it is switched off or too small, nothing is deleted. Afterwards the bin itself is asked.
    notes gets the name of each one's note, also when only some of them went."""
    bin_takes(paths)

    class Op(c.Structure):
        _fields_ = [("hwnd", H), ("func", w.UINT), ("src", P), ("dst", P), ("flags", w.WORD), ("aborted", w.BOOL), ("map", P), ("title", P)]
    at, notes = {p: really_at(p) for p in paths}, {} if notes is None else notes
    names, before = c.create_unicode_buffer("\0".join(at.values()) + "\0"), {d: note_names(d) for d in {os.path.splitdrive(x)[0] for x in at.values()}}

    def there():
        for drive, but in before.items():
            now = bin_notes(drive, 100 + len(paths), but)
            notes.update({p: now[x.casefold()].name for p, x in at.items() if x.casefold() in now})
        return len(notes) == len(at)
    op = Op(None, 3, c.addressof(names), None, 0x40 | 0x10 | 0x4 | 0x4000, False, None, None)      # keep it, no question, no window, but warn before really destroying
    if shell.SHFileOperationW(c.byref(op)) or op.aborted or any(map(os.path.exists, paths)):
        there()
        raise Trouble("Windows did not move it to the Recycle Bin")
    if not until(there, 1 + len(paths) / 100, .05):
        raise Trouble("it left its folder, but I cannot see it in the Recycle Bin")


def restore(was):
    """Put windows back to how undo.look() saw them. Gives those that had to move."""
    import win32gui
    back = []
    for h, how, box, normal in reversed(was):       # the lowest first, so the front one ends up in front
        if not u.IsWindow(h) or undo.look(h)[1:3] == (how, box):
            continue
        back.append((h, how))
        if how == "small":
            u.ShowWindowAsync(h, 7)
            continue
        if how == "full":
            win32gui.SetWindowPlacement(h, (4, 3, (-1, -1), (-1, -1), normal))
        else:
            at = pc.screen_at(box)
            put(h, box if monitors.seen(box, [pc.edges(s[1]) for s in pc.screens()]) else monitors.inside(box, pc.edges(at[2])), at)      # its screen may be gone by now
        lift(h)
    if not until(lambda: all(undo.look(h)[1] == how for h, how in back), 1):
        raise Trouble("not every window went back to where it was")
    return [h for h, _ in back]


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
    (rf"(?:(?:turn on|switch to|enable|go to|use|put (?:my |the )?{SAY} in) )?dark mode(?: on)?|(?:turn|switch) (?:the )?dark mode (?:back )?on|(?:turn off|switch off|disable) light mode|(?:(?:turn|switch) )?light mode off", dict(act="theme", to="dark")),
    (rf"(?:(?:turn on|switch to|enable|go to|use|put (?:my |the )?{SAY} in) )?light mode(?: on)?|(?:turn|switch) (?:the )?light mode (?:back )?on|(?:turn off|switch off|disable) dark mode|(?:(?:turn|switch) )?(?:the )?dark mode off", dict(act="theme", to="light")),
    (rf"why is (?:my|the|this) {SAY} (?:so |being )?(?:loud|hot)(?: right)?|how(?:'s| is) (?:my|the|this) {SAY}(?: doing)?", dict(act="pc", about="all")),
    (rf"how long has (?:my|the|this) {SAY} been (?:on|up|running)", dict(act="pc", about="uptime")), (r"(?:am i|are we) (?:online|connected(?: to the internet)?)|is (?:the|my) (?:internet|wifi|network) (?:working|down|on|up)", dict(act="pc", about="network")),
    (r"how much battery (?:do i have|is|have i got)(?: left)?|what(?:'s| is) my battery(?: at)?", dict(act="pc", about="battery")), (r"how much (?:(?:disk |free )?space|storage|disk)(?: space)?(?: (?:do i have|is|have i got))?(?: (?:left|free))?", dict(act="pc", about="disk")),
    (rf"lock (?:my |the |this )?(?:{SAY}|screen)", dict(act="power", to="lock")), (rf"put (?:my |the |this )?{SAY} to sleep|sleep (?:my |the |this ){SAY}", dict(act="power", to="sleep")),
    (r"turn (?:off (?:my |the )?(?:screens?|monitors?|displays?)|(?:my |the )?(?:screens?|monitors?|displays?) off)", dict(act="power", to="screen off")),
    (rf"(?:restart|reboot) (?:my |the |this )?{SAY}", dict(act="power", to="restart")), (rf"(?:shut ?down|turn off|power off) (?:my |the |this )?{SAY}|shut (?:my |the |this )?{SAY} down", dict(act="power", to="shut down")))]
SNAP = re.compile(rf"(?:snap|put|move|dock|stick|throw|tile) (.+?) ?(?:over )?(?:to |on |in |at |into |onto )?(?:the )?({WHERE}|top half|bottom half)(?: (?:side|half|corner))?(?: of (?:the |my )?(?:screen|monitor))?|snap (left|right)|(cent(?:er|re)) (.+)")
SIDES = re.compile(r"(?:(?:put|place|have|show|i want|snap|open) )?(.+?) on (?:the )?(left|right)(?: (?:side|half))?(?: and)? (?:put )?(.+?) on (?:the )?(left|right)(?: (?:side|half))?")
BESIDE = re.compile(r"(?:put|place|show|open|tile|snap|have) (.+?) (?:and|next to|beside|with) (.+?)(?: side by side| next to each other)?|split (?:the |my )?screen (?:between|with) (.+?) and (.+)")
# "Bring Discord up" shows it, as "bring up Discord" does
TURN = re.compile(r"(?:turn|bring(?! .*\bup(?! to\b))) (.+?) (up|down)(?: (?:a (?:little|bit)|a little bit|some))?|(mute|unmute) (.+)|(?:set|turn|put|bring) (.+?)(?:'s)?(?: volume)? (?:down |up )?(?:to|at) (.+?)(?: percent)?|turn (?P<way>up|down) (?P<app>.+?)(?:'s volume)?(?: (?:a (?:little|bit)|a little bit|some))?")
USES = re.compile(r"what(?:'s| is) (?:using|eating|hogging|taking(?: up)?)(?: up)?(?: all)?(?: of)?(?: (?:my|the|so much|that much))? (cpu|processor|memory|ram|gpu|graphics card|graphics|disk)(?: (?:usage|power|space))?|"
                  r"(?:what(?:'s| is)|how(?:'s| is|'s)) (?:my|the) (cpu|processor|memory|ram|gpu)(?: (?:usage|use|load|doing|at|temperature|temp))*|how much (memory|ram|cpu|gpu)(?: (?:am i|is|do i|are we))?(?: (?:using|used|in use|being used|have left|left|free))?")
OUTPUT = re.compile(r"(?:switch|change|set|move|put|send) (?:the |my )?(?:sound|audio|output|speakers?)(?: output| device)? (?:over )?(?:to|through|on) (?:the |my )?(.+)|(?:use|switch to) (?:the |my )?((?:\w+ )?(?:headphones|headset|speakers|earbuds|airpods))")
# "Set the sound to thirty" is how loud it is, and "to something nicer" no loudspeaker either
NO_SPEAKER = re.compile(r"(?:mute|pause|hold|silent|silence|off|on|normal|(?:a )?(?:bit |little |lot )*(?:low|high|loud|soft|quiet|lower|higher|louder|softer|quieter|medium|minimum|maximum|max)(?: (?:level|volume))?|(?:some|any)thing.*|a (?:third|quarter)|three quarters)")
SETTING = re.compile(r"(?:(?:open|go to|show me|show|take me to|bring up|pull up) )?(?:up )?(?:the |my )?(windows )?(.+?) settings?(?: (?:page|menu))?")
SEEK = re.compile(rf"(find|open|show me|pull up|bring up|where(?:'s| is)|play|look for)(?: me)? (?:the |that |my |a |an )*?(?:(last|latest|newest|most recent|recent) )?({THINGS})s?(?: (?:that )?(?:i|we)(?: (?:just|have|had))? (recorded|downloaded|made|took|saved|got|edited|worked on|exported|had))?"
                  rf"(?: (?:from|in|on) (?:the |my )?(downloads|documents|desktop|pictures|videos|recordings)(?: folder)?)?(?: (?:from |on )?({WHEN}))?")
AGAIN = re.compile(r"(open|play|show|copy|unzip|unpack|extract) (?:it|that|that one|(?:the )?(first|second|third|fourth)(?: one)?|(?:that|this|the) (?P<kind>file|folder|picture|photo|image|screenshot|recording|video|document|pdf))|(show) (?:it|me|that|me where it is)(?: in (?:the|its) folder)|(show) me where (?:it|that) is")
HOLDS = r"(?:setup|layout|windows|window layout|window setup|arrangement)"
KEEP_AS = re.compile(rf"(?:save|remember|keep|store) (?:(?:this|my|the|these|current|how my) )*{HOLDS}(?: are)? (?:as|under|called|and call it) (?:my |the )?(.+?)(?: {HOLDS})?|(?:save this as|call this|make this) my (.+?) {HOLDS}")
PUT_UP = re.compile(rf"(?:(?:open|load|use|put up|put|show me|show|start|set up|switch to|go to|bring up|restore|get) )?(?:up )?(?:the |my )?(.+?) {HOLDS}(?: (?:back|up))?")
TIDY = re.compile(r"(?:clean(?: up| out)?|tidy(?: up)?|organi[sz]e|sort(?: out)?) (?:the |my )?(downloads?|desktop|documents|pictures|videos|screenshots)(?: folder)?(?: up| out)?(?: (?:by|into) (kind|type|month|date)s?)?")
PHOTOS = re.compile(r"(?:put|sort|organi[sz]e|file|group|arrange|move|split|tidy(?: up)?)(?: out)? (?:all )?(?:of )?(?:(?:the|my|all) )*(?:(?P<of>these|those|this) )?(?:photos?|pictures?|pics|images?)(?: folder)?"
                    r"(?: (?:in|on|from) (?:the |my )?(?P<in>downloads|desktop|documents|pictures|this folder|here)(?: folder)?)?(?: (?:up|out))?"
                    r" (?:(?:in|into|to) (?:(?:separate|different|their own|new|sub) ?)*folders? (?:(?:by|per|for each|for every|for the|one per|one for each) )?(?:the )?(?:month|date)s?|(?:by|into) (?:the )?months?)(?: (?:they were|it was) taken| i took them)?")
BACK = re.compile(r"(?:undo|reverse|revert) (?:the |that |my )?(?:clean ?(?:up|ing)|tidy(?:ing)?(?: up)?|sorting|renam(?:e|ing)|file moves?)|put (?:all )?(?:my |the )?(?:files|downloads|desktop files|documents|names) back(?: (?:how|where|the way) (?:it was|they were|i had them))?")
CLEAR = {"copy": r"\b(?:cop(?:y|ies)|duplicate|back ?up|put|save|send|export|transfer|throw|stick)\b", "power": r"\b(?:lock|sleep|(?<!on )(?<!on my )(?<!on the )(?<!on this )(?<!on that )(?:screens?|monitors?|displays?)|standby|off|cancel|stop|don't|abort|undo)\b",
         "mic": r"\b(?:mic|microphone|mute|unmute|(?<!you )(?<!you still )(?<!you even )hear)\b", "record": r"\b(?:record\w*|film|capture|stop|pause|resume|go on|continue)\b",
         "text": r"\b(?:cop(?:y|ied)|clipboard|cut|grab|put|save|paste)\b", "move": r"\b(?:move|put|drag|send|throw|stick|transfer|organi[sz]e|sort|clean|tidy)\b", "rename": r"\b(?:rename|call|name)\b"}
NOT = re.compile(r"\b(?:don'?t|do not|never|without|instead of|not)\b(?:\W+\w+){0,2}?\W+(?:mov|put|drag|send|throw|stick|transfer|organi|sort|clean|tidy|renam|call|nam)", re.I)     # "leave it, do not move it" has the word in it too


class System:
    DO = {"sys"}
    SHORT = '''sys: {"do":"sys","act":"snap","app":"Discord","to":"left"} right, top, bottom, centre; no app: this window. {"do":"sys","act":"arrange","apps":["Chrome","Discord"]} side by side. {"do":"sys","act":"find","kind":"pdf","words":"lease","in":"downloads","when":"yesterday"} his files, every part optional, then look. {"do":"sys","act":"file","n":1,"how":"open"} a found one. {"do":"sys","act":"read"} the marked text ("this part"), then look; {"do":"sys","act":"paste","text":"..."} puts new words over it.
More: screenshots, one app's sound, lock or restart the PC, tidy a folder, move, rename, delete files, clipboard, thirds, window layouts, virtual desktops, hide windows, keep on top, record the screen, sound output, microphone, theme, brightness, display, what the PC is doing or what slows it, how far a download or render is, an error or crash just seen, settings pages.'''
    WHEN = re.compile(r"(?i)\b(?:screenshot|lock|sleep|restart|reboot|shut ?down|force close|turn \w+ (?:up|down|to)|tidy|clean(?:ed)? up|mess|organi[sz]e|rename|names of|unzip|clipboard|things? i copied|(?:left|right|middle) third|two thirds|layout|my windows|virtual desktop|(?:other|next|new) desktop|on top|recording in obs|obs|(?:start|stop|end|finish|pause|resume) (?:the |this )?recording|(?:record|capture) (?:this|the|my)\b(?! (?:sound|audio))|headphones|speakers|microphone|mic|(?:dark|light) mode|windows (?:dark|light)|brightness|hertz|hz|resolution|(?:this|other|second|main) (?:monitor|screen)|(?:eating|using|slowing|hogging)\b.*\b(?:memory|cpu|gpu|pc|computer|disk)|(?:bluetooth|wi-?fi|windows|sound|display|network) settings|put (?:them|those|these|the|my)\b.*\bback|(?:move|copy|delete)\b.*\b(?:files?|folder|documents|downloads|pictures|desktop|first one|them)|(?:open|show)\b.*\b(?:one|file) (?:in|with)|streaming|(?:how far|how long|done|finished|progress)\b.*\b(?:download|render|build|export|copy\w*)|(?:download|render|build|export)\b.*\b(?:done|finished|yet|far)|(?:pc|computer)\b.*\b(?:doing|busy|hot|fan)|camera|webcam|error\b.*\bpopped up|crash\w*|froze\w*|hangs?|stuck|makes? (?:that|this) (?:noise|sound))\b")          # his words that need all of PROMPT at once
    PROMPT = '''
    {"do":"sys","act":"snap","app":"Discord","to":"left"}  put a window: left, right, top, bottom, top left ... bottom right, centre, left third, middle third, right third, left two thirds, right two thirds. "app": any app or site; none is the current window. "screen":"other" also moves it there
    {"do":"sys","act":"arrange","apps":["Chrome","Discord"]}  two to four, left to right. Both open what is not open
    {"do":"sys","act":"desktop"}  hide all windows. "undo" puts them back. {"do":"sys","act":"top","to":"on"} or "off": a window stays in front. {"do":"sys","act":"space","to":"next"} previous or new: virtual desktops
    {"do":"sys","act":"copy"}  the selected text, "id":5 or "text":"...". "paste" goes where the cursor is; "n":2 is what was copied before. "clipboard": what is copied, "read": the selected text or "id"; "aloud":true speaks it
    {"do":"sys","act":"find","kind":"video","words":"...","in":"downloads","when":"last night"}  his files, newest first; every part optional. "words": from the name or text. "open":true opens the first
    {"do":"sys","act":"file","n":1,"how":"open"}  a found file, or [1,2], or "all": open ("with":"VLC"), show, copy, rename, move, unzip, delete; "to" is the new name or folder; many: "to":"Trip {n}". "swap":["old part","new part"] instead of "to" changes a part of the names
    {"do":"sys","act":"tidy","in":"downloads"}  sorts a folder by kind, or "by":"month"; it asks him itself. "bin":false keeps everything
    {"do":"sys","act":"put back"}  undoes the last file change
    {"do":"sys","act":"layout","name":"streaming","to":"use"}  window layouts: use, save, forget
    {"do":"sys","act":"shot","of":"window"}  or "screen", "area" (he draws it), or "id":5
    {"do":"sys","act":"record","to":"start"}  OBS: start, stop, pause, resume
    {"do":"sys","act":"app","app":"Discord","to":30}  one app's sound, which pc cannot do; or louder, quieter, mute, unmute
    {"do":"sys","act":"output","to":"headphones"}  where the sound comes out. {"do":"sys","act":"mic","to":"mute"} or unmute, or which one
    {"do":"sys","act":"theme","to":"dark"}  or light. {"do":"sys","act":"brightness","to":50}  {"do":"sys","act":"display","to":"144 hz"} or "1920x1080", extend, duplicate, main only, second only
    {"do":"sys","act":"pc","about":"cpu"}  or memory, gpu, network, battery, uptime, doing (all of it), download, job (render, build, copy), error (just seen, crash), stuck, sound, mic, camera
    {"do":"sys","act":"power","to":"lock"}  or sleep, screen off, restart, shut down, cancel. "force close" with "app" for a stuck app
    {"do":"sys","act":"settings","to":"bluetooth"}  a Windows settings page
    After clipboard, read, find and pc end with look: the answer comes next turn.'''

    def __init__(self, host, clip=None, sound=None, power=None, where=None, wait=3, display=None, used=None):
        self.host, self.clip, self.sound, self.power, self.display = host, clip or Clip(), sound or Sound(), power or Power(), display or Display()
        self.files, self.every, self.laid = Files(where or places(), wait, used=used), [], 0         # every: all that was found, not only the first few
        self.store_lock = threading.RLock()
        self.home = host.data and Path(host.data) / "system.json" if hasattr(host, "data") else None      # his layouts, and what was done to files lately
        try:
            self.kept = dict(dict(layouts={}, done=[]), **json.loads((pc.bytes_of(self.home, 30) or b"{}").decode("utf-8")))        # tries for a moment: a virus scanner looks at it just when the PC starts
        except Trouble:                         # it stays out of reach: nothing is written over the layouts in it
            self.kept, self.home = dict(layouts={}, done=[]), None
            self.layouts_unread = True
        except (AttributeError, OSError, ValueError, TypeError):
            self.kept = dict(layouts={}, done=[])
        self.layouts, self.found, self.fresh, self.exes, self.obs, self.keys, self.halt, self.down = [], [], 0, {}, ("obs64.exe", OBS), self.press, False, 0
        self.pulse = pulse.Pulse(self)          # what the PC is doing right now

    def serve(self, step, window):
        act = str(step.get("act") or "").casefold()
        do = getattr(self, "do_" + re.sub(r"\W+", "_", dict(screenshot="shot", volume="app", side="arrange", kill="force close", microphone="mic").get(act, act)), None)
        if do is None:
            raise Trouble(f"there is no {step.get('act')!r} for sys")
        to, had = str(step.get("to") or ""), self.layouts[-1:]
        if to and act in ("mic", "microphone") or act == "record" and to in ("", "start"):
            self.host.said and self.allowed("mic" if act != "record" else act, f"Turn your microphone {'off' if to in ('off', 'mute') else 'on or off'}" if act != "record" else "Record your screen")
        try:
            return do(step, window)
        finally:
            if self.layouts[-1:] != had and act != "undo":          # also when only some of the windows moved
                was = self.layouts[-1]
                undo.windows(self.host, was, lambda: was in self.layouts and self.layouts.remove(was), do="layout")

    def save(self, *, layouts=None):
        with self.store_lock:
            self.kept["done"] = self.kept["done"][-20:]
            if self.home:
                state = self.kept if layouts is None else dict(self.kept, layouts=layouts)
                pc.keep(self.home, json.dumps(state, ensure_ascii=False))

    def change_layout(self, name, rows=None):
        # A failed change must not be picked up later by an unrelated file-history save.
        with getattr(self, "store_lock", contextlib.nullcontext()):
            changed = self.kept["layouts"]
            if getattr(self, "home", None):
                changed = changed.copy()
            if rows is None:
                del changed[name]
            else:
                changed[name] = rows
            if getattr(self, "home", None):
                self.save(layouts=changed)
                self.kept["layouts"] = changed

    def busy(self):
        """The PC is about to go down: a stop has to get through although nothing else is at work."""
        return time.time() - self.down < 12

    def stop(self):
        self.halt = self.files.stopped = True
        if self.busy():
            self.down = 0
            self.power.cancel()

    def close(self):
        self.clip.close()
        self.files.close()
        self.pulse.close()

    def around(self):
        kind, n = self.clip.now
        lines = [dict(text=f"Clipboard: {n} characters of text", files="Clipboard: files", picture="Clipboard: a picture", private="Clipboard: something private, not read").get(kind, "")]
        if self.found and time.time() - self.fresh < 600:
            more = len(self.whole()) - len(self.found[:8])
            lines.append("Found files: " + "; ".join(f"{i}. {json.dumps(os.path.basename(p), ensure_ascii=False)}" for i, p in enumerate(self.found[:8], 1)) + (f"; and {more} more" if more > 0 else ""))
        if self.kept["layouts"]:
            lines.append("Saved window layouts: " + ", ".join(self.kept["layouts"]))
        return "\n".join(x for x in lines if x)

    def told(self, s):
        act, to = s.get("act"), str(s.get("to") if s.get("to") is not None else "")
        proper = lambda x: SPELT.get(str(x).casefold()) or " ".join(y[:1].upper() + y[1:] for y in str(x).split())
        app = proper(s.get("app") or "")
        return dict(snap=f"Put {app or 'the window'} {'in the centre' if to in ('centre', 'center', 'middle') else 'on the ' + to}", arrange=f"Put {listed(proper(x) for x in s.get('apps') or [])} side by side", desktop="Cleared the desktop", undo="Put the windows back",
                    layout=dict(save=f"Saved the {s.get('name')} layout", forget=f"Forgot the {s.get('name')} layout").get(to, f"Your {s.get('name')} layout is up"), tidy="Tidied the folder", put_back="Put the files back", display=f"Display: {to}",
                    top="Keeping it on top" if to != "off" else "No longer on top", space="New desktop" if to == "new" else f"Went to the {to} desktop", copy="Copied it", paste="Pasted it", clipboard="Looked at the clipboard", read="Read it",
                    find="Looked for " + (" ".join([str(s[x]) for x in ("words", "kind") if s.get(x)] + ([f"from {s['when']}"] if s.get("when") else [])) or "files"), file=dict(open="Opened the file", show="Showed it in its folder", copy="Copied the file", rename=f"Renamed it to {to}", move=f"Moved it to {to}",
                    delete="Put it in the Recycle Bin", unzip="Unpacked it").get(s.get("how"), "Opened the file"), shot="Took a screenshot, saved and copied", record=dict(start="Recording", stop="Stopped recording", pause="Paused the recording", resume="Recording again").get(to, "Recording"),
                    app=dict(louder=f"Turned {app} up", quieter=f"Turned {app} down", mute=f"Muted {app}", unmute=f"Unmuted {app}").get(to, f"{app} at {to} percent"), output=f"Sound now plays on the {to}" if to else "Looked at the sound devices", mic=dict(mute="Microphone muted", unmute="Microphone on").get(to, f"Now using {to}" if to else "Checked the microphone"), theme=f"Switched to {to} mode", brightness=f"Brightness {to}",
                    pc="Checked the PC", power=dict(lock="Locked", sleep="Going to sleep", restart="Restarting", cancel="Cancelled it").get(to, to.capitalize()), settings=f"Opened {to} settings").get(str(act).replace(" ", "_")) or f"{str(act).capitalize()} {app or to}".strip()

    # ---- which window ---------------------------------------------------------
    def windows(self):
        """Every window he could mean, the front one first: [(handle, process, program, title)]."""
        out, pid, cloak = [], w.DWORD(), w.DWORD()

        def visit(h, _):
            if u.IsWindowVisible(h):
                name = c.create_unicode_buffer(300)
                if u.GetWindowTextW(h, name, 300) and not u.GetWindowLongW(h, -20) & 0x80:
                    dwm.DwmGetWindowAttribute(h, 14, c.byref(cloak), 4)
                    u.GetWindowThreadProcessId(itself(h), c.byref(pid))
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
        best, every = (0, None), self.windows() if simple(name) else []
        want = meant(simple(name), [simple(x[2]) for x in every])
        for x in every:
            exe, title = simple(x[2]), simple(x[3])
            if want == exe or want == title:
                score = 3
            elif ((want == exe.replace(" ", "") or want.replace(" ", "") == exe)
                  and words.label_numbers(want, exe)):
                score = 2
            elif words.label_numbers(want, title):
                score = 2 if title.endswith(" " + want) else 1 if len(want) > 2 and f" {want} " in f" {title} " else 0
            else:
                score = 0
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
        if not h or not u.IsWindow(h) or not window and went.bare(h):        # the bare desktop and the taskbar are nothing to move or keep on top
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
        self.laid = time.time()
        self.layouts = self.layouts[-9:] + [[undo.look(x[0]) for x in self.windows()]]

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
            return f"{name.capitalize()} is there, but it does not go any smaller, so it takes more room."

    def do_arrange(self, step, window):
        apps = step.get("apps") or []
        if len(apps) not in ROWS:
            raise Trouble("I can put two, three or four windows side by side")
        self.keep()
        found = []
        for a in apps:
            found.append(self.pick(dict(app=a) if isinstance(a, str) else dict(window=a), window, [h for h, _ in found], open=True))
        home, over = pc.screen_of(found[0][0]), []
        home = pc.pick_screen(pc.screens(), home, step["screen"])[0] if step.get("screen") else home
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
        if not self.layouts:
            raise Trouble("there is no earlier layout to go back to")
        was = self.layouts.pop()
        back = restore(was)
        if past := undo.past(self.host):
            past.forget("layout")
        front = next((h for h, how, *_ in was if how != "small" and u.IsWindow(h)), None)
        if front in back:
            self.front(front)

    def called(self, name):
        """The saved layout he means, or nothing."""
        flat = lambda x: re.sub(rf"^(?:my|the) | {HOLDS}$", "", " ".join(str(x).casefold().split()))
        return next((x for x in self.kept["layouts"] if flat(x) == flat(name)), None)

    @staticmethod
    def app(x):
        """The program of a window. Store apps all run in the same one, so there it is the end of the title."""
        return x[2] if x[2].casefold() != "applicationframehost.exe" else x[3].split(" - ")[-1]

    def do_layout(self, step, window):
        """Which windows where, on every screen, under a name."""
        if getattr(self, "layouts_unread", False):
            raise Trouble("Your saved layouts could not be read. Restart TerpPilot before changing or using them.")
        to, name = str(step.get("to") or "use").casefold(), " ".join(str(step.get("name") or "").split())[:40]
        had, every = self.called(name), self.kept["layouts"]
        if not name:
            raise Trouble("what should the layout be called?" if to == "save" else "which layout?")
        if to == "save":
            return self.keep_layout(had, name)
        if not had:
            raise Trouble(f"there is no layout called {name}; " + (f"there is {listed(every)}" if every else f"put the windows where you want them and say: save this layout as {name}"))
        if to == "forget":
            if not self.host.approve(f"Forget the window layout {had}"):
                raise Declined("the user said no, so I kept it")
            return self.change_layout(had)
        rows, at, failed = every[had], pc.screens(), []
        self.keep()
        self.halt, mine = False, self.pair(rows)
        self.lay(rows, mine, at)                # what is open stands before the rest has come up
        missing = {r["app"].casefold(): r["app"] for i, r in enumerate(rows) if i not in mine} if len(mine) < len(rows) else {}
        for i in mine:                          # a second window of an app that runs is not opened: which page or file was in it, nobody knows
            missing.pop(rows[i]["app"].casefold(), None)

        def start(app):
            try:
                self.host.desktop.open(nice(app))
            except Exception:
                failed.append(app)
        jobs = [threading.Thread(target=start, args=(app,), daemon=True) for app in missing.values()]       # all at once, so it takes as long as the slowest one
        for j in jobs:
            j.start()
        until(lambda: self.halt or not any(j.is_alive() for j in jobs), 15, .05)
        if missing and not self.halt:
            self.lay(rows, mine := self.pair(rows), at)
        if not mine:
            raise Trouble(f"I could not open {listed(dict.fromkeys(nice(r['app']) for r in rows))}")
        self.front(mine[min(mine)])
        gone = [nice(r["app"]) for i, r in enumerate(rows) if i not in mine]
        if gone:
            return f"{had.capitalize()} is up, but without {listed(dict.fromkeys(gone))}: " + ("I could not open it." if failed else "there were more of its windows then.")

    def keep_layout(self, had, name):
        import win32gui
        at, rows = pc.screens(), []
        for x in self.windows():
            if not u.IsIconic(x[0]):
                s, full = next(s for s in at if s[0] == pc.screen_of(x[0])), bool(u.IsZoomed(x[0]))
                a, box = s[2], win32gui.GetWindowPlacement(x[0])[4] if full else rect(x[0], True)
                if full and not u.GetWindowLongW(x[0], -20) & 0x80:             # Windows counts these places from the inside of a taskbar at the top or on the left, but not for tool windows
                    box = [v + (a.left - s[1].left, a.top - s[1].top)[i % 2] for i, v in enumerate(box)]
                rows.append(dict(app=self.app(x), title="" if sent.BOOK.shut(x[0]) else x[3][:200], full=full, n=at.index(s), main=s[3], screen=[s[1].left, s[1].top, s[1].right, s[1].bottom],
                                 box=[(box[0] - a.left) / (a.right - a.left), (box[1] - a.top) / (a.bottom - a.top), (box[2] - a.left) / (a.right - a.left), (box[3] - a.top) / (a.bottom - a.top)]))
        if not rows:
            raise Trouble("there are no open windows to remember")
        apps, screens = listed(dict.fromkeys(nice(r["app"]) for r in rows)), len({r["n"] for r in rows})
        if had and not self.host.approve(f"Replace the window layout {had}", f"It becomes {apps}"):
            raise Declined("the user said no, so I kept the old one")
        self.change_layout(had or name, rows)
        return f"Saved {had or name}: {apps}" + (f", on {screens} screens." if screens > 1 else ".")

    def pair(self, rows):
        """Which open window is which one of a layout: {its place in the layout: handle}. The same title first, then the same app."""
        left, out = self.windows(), {}
        for same in (True, False):
            for i, r in enumerate(rows):
                hit = next((x for x in left if self.app(x).casefold() == r["app"].casefold() and (not same or x[3][:200] == r["title"])), None) if i not in out else None
                if hit:
                    out[i] = hit[0]
                    left.remove(hit)
        return out

    @staticmethod
    def lay(rows, mine, screens_):
        """Every window to its place on its own screen, or on the main one when that screen is not there now. The lowest first, so the front one ends up in front."""
        main = next(s for s in screens_ if s[3])
        for i in sorted(mine, reverse=True):
            h, r = mine[i], rows[i]
            s = screens_[monitors.again(r, [pc.edges(s[1]) for s in screens_], screens_.index(main))]
            a, b = s[2], r["box"]
            wide, high = a.right - a.left, a.bottom - a.top
            if not (r["full"] and u.IsZoomed(h) and pc.screen_of(h) == s[0]):
                try:
                    put(h, (a.left + round(b[0] * wide), a.top + round(b[1] * high), a.left + round(b[2] * wide), a.top + round(b[3] * high)), s)
                except Trouble:                 # one that belongs to an administrator must not keep the others from their places
                    continue
                if r["full"]:
                    u.ShowWindowAsync(h, 3)
                    until(lambda: u.IsZoomed(h), .5)
            lift(h)

    def do_top(self, step, window):
        h, _ = self.pick(step, window)
        on = str(step.get("to") or "on") != "off"
        is_, set_ = lambda: bool(u.GetWindowLongW(h, -20) & 8), lambda on: u.SetWindowPos(h, H(-1 if on else -2), 0, 0, 0, 0, 0x4013)
        was = is_()
        set_(on)
        if not until(lambda: is_() == on, .4):
            raise Trouble("Windows did not change that for this window")
        undo.setting(self.host, "window", "whether that window stays on top", was, is_, set_)

    @staticmethod
    def spaces():
        """(which virtual desktop is showing, how many there are)."""
        def value(key, name):                   # neither is there before he has made a second desktop for the first time
            with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as h:
                return winreg.QueryValueEx(h, name)[0]
        mine = w.DWORD()
        k.ProcessIdToSessionId(os.getpid(), c.byref(mine))
        every = value(SPACES, "VirtualDesktopIDs") or b""
        now = value(SPACES, "CurrentVirtualDesktop") or value(SPACES.replace("VirtualDesktops", rf"SessionInfo\{mine.value}\VirtualDesktops"), "CurrentVirtualDesktop") or b""       # Windows 10 keeps it for each session
        every = [every[i:i + 16] for i in range(0, len(every), 16)]
        return (every.index(now) if now in every else 0), max(1, len(every))

    @staticmethod
    def press(*codes):
        """Real keys, for the few things Windows offers no other way."""
        gaming.keys_free()                      # the program in front gets them as well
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
        now = self.spaces()

        def back():
            if self.spaces() != now:
                raise undo.Left("You went to another desktop since, so I stay here.")
            self.do_space(dict(to="next" if to == "previous" else "previous"), window)
        undo.note(self.host, "window", "Went back to the desktop before." + " The new one is still there." * (to == "new"), back)

    # ---- clipboard ------------------------------------------------------------
    def selected(self, window):
        """The selected text in a window, read in the background."""
        a = page.client()
        if shut := gaming.closed(window.at["window_id"]):
            raise Trouble(shut)
        if hasattr(window, "tap"):
            row = window.cursor()
            if row and row.get("is_password"):
                raise Trouble("that is a password box, so I do not read it")
            spots = [x for x in (row and row["el"], window.doc) if x]
        else:
            found = a.ElementFromHandle(window.at["window_id"]).FindAll(4, a.CreatePropertyCondition(30040, True))
            spots = sorted([found.GetElement(i) for i in range(min(found.Length, 40))], key=lambda e: not e.CurrentHasKeyboardFocus)
            spots = [e for e in spots if not e.CurrentIsPassword]
        for el in spots:
            try:
                parts = el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).GetSelection()
                text = "\n".join(page.paragraphs(parts.GetElement(i), 200_000) for i in range(parts.Length))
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
        if step.get("text") and self.host.said:
            self.allowed("text", f'Copy "{whole(step["text"])}"')
        text = str(step["text"]) if step.get("text") else self.words(step["id"], window) if step.get("id") is not None else self.selected(window)
        if not text.strip():
            raise Trouble("nothing is selected, as far as this window says")
        self.copied(text)

    def copied(self, text):
        """Copy this, so that what was copied before can come back."""
        was = self.clip.past[0] if self.clip.now[0] == "text" and self.clip.past else None
        self.clip.text(text)

        def back():
            if not self.clip.past or self.clip.past[0] != text:
                raise undo.Left("You copied something else since, so I left it.")
            self.clip.text(was)
        undo.note(self.host, "clipboard", "what was copied before" if was else "I copied that over what was there before", back if was else None)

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
        n, on, past = int(step.get("n") or 1), self.clip.look(), list(self.clip.past)
        kind, text = on
        if n > 1:
            past = past if kind == "text" else [None] + past
            if len(past) < n:
                raise Trouble("nothing was copied before that since I started")
            kind, text = "text", past[n - 1]
        if kind == "nothing":
            raise Trouble("the clipboard is empty")
        web, L = hasattr(window, "tap"), self.host.terppilot
        row = window.rows.get(step["id"]) if step.get("id") is not None else window.read().cursor() if web else None
        if web and row is None:
            raise Trouble("the cursor is in no box; click into one first")
        shell, left = runs(window, row), 0
        mint = not web and native.kind(window.at["window_id"]) == terminal.MINTTY       # Git Bash, which is read from its picture
        if shell:                               # it is typed there and never pasted, so what runs is what he was shown and not what is on the clipboard by then
            if kind == "files":
                kind, text = "text", " ".join(f'"{x}"' for x in text.splitlines())
            if kind != "text":
                raise Trouble(f"{'a picture' if kind == 'picture' else 'something private'} is copied, and I cannot show what that would do in a terminal")
            lines = re.sub(r"\r\n?|[\x85\u2028\u2029]", "\n", text).expandtabs(4)         # a tab that is typed there completes a name, and that would not be what he was shown
            text = "".join(x for x in lines if x == "\n" or unicodedata.category(x) not in ("Cc", "Cf"))
            left = len(lines) - len(text)
            if len(text) > SHOWN:
                raise Trouble("that is more than I can show before it runs, so nothing was pasted")
        goes = dict(do="type", text=text if kind == "text" else "", id=row and row.get("id", step.get("id")))
        what = not shell and formula(L, dict(do="key", keys="ctrl+v") if n == 1 else goes, window)
        if what or L.risk(goes, window):        # a terminal runs what is typed into it, and elsewhere a new line can send it
            sight = lambda: (window.at["window_id"], re.sub(r"\d+", "", str(window.title)), window.signature(goes) if web else terminal.asked(window) if mint else term.sign() if (term := getattr(window, "term", None)) else window.text)       # a terminal may go on writing, but the line it goes to is the same
            (window.look if mint else window.read)()
            count, was = len(text.splitlines()), sight()
            what = what or (f"Paste the copied {f'text, {count} line' + 's' * (count != 1) + ',' if kind == 'text' else kind} into {row and row.get('label') or (nice(window.app) if window.app and not shell else 'the terminal')}" +
                            " and press enter" * (shell and text.endswith("\n")) + (terminal.waits(window) + terminal.comes(window) + terminal.enters(text) if shell else "") + f", without the {left} invisible character{'s' * (left != 1)} in it" * bool(left))
            if hasattr(self.host, "private"):
                self.host.private()             # what is copied stands on the card, and must not get into the logs
            if not self.host.approve(what, TerminalPaste(text) if shell else text if kind == "text" else ""):
                raise Declined("the user said no, so nothing was pasted")
            time.sleep(.12 * web)               # a browser tells us a moment late what just changed on its page
            (window.look if mint else window.read)()
            L.check()                           # "yes", and "stop" right after it
            if sight() != was or self.clip.look() != on:
                raise Trouble("the window or the clipboard changed while he was asked, so nothing was pasted")
        unseen = "I typed it, but the terminal does not show it. It may have run, so look before you do it again"
        if web:
            mine = None
            if step.get("id") is not None:
                if getattr(window, "fox", False):
                    if not (mine := window.aim(row, window.point(row))):
                        raise Trouble("that box did not take the cursor, so nothing was pasted")
                else:
                    window.tap(*window.point(row))
                    time.sleep(.06)
            had, flat, fox = window.value_of(row), lambda x: "".join(str(x).split()), getattr(window, "fox", False)
            typed = kind == "text" and (shell or len(text) <= 1000 and not (fox and "\n" in text.strip() and not window.lines(row)))      # it needs no clipboard then and stays in the background. Firefox does not always say which box has lines, but for what is pasted it goes by that itself
            fox and window.aimed()
            if kind == "text":
                undo.wrote(L, window, row, row["id"], undo.full(window, row), text, "type")
            many, there = typed and window.lines(row), lambda: not fox or window.cursor_in(row, mine)
            with borrow.Clip() if n > 1 and not typed else contextlib.nullcontext() as clip:       # what he copied last is on it again afterwards
                clip and clip.put(text)
                if not there():
                    raise Trouble("the cursor went on to another box, so nothing was pasted")
                window.write(text, many, **dict(still=there) if fox else {}) if typed else window.chord("ctrl+v")
                sees = lambda: (flat(text)[:4000] in flat(window.value_of(row))) if kind == "text" else window.value_of(row) != had
                # Given back before a slow page has read it, his own copy would go in there, a password maybe. That the same words stood there before proves nothing
                there = until(lambda: sees() and (not clip or window.value_of(row) != had), 1.5 + 3 * bool(clip) + len(text) / 1000, .03) or bool(clip) and sees()
            if not there:
                raise Trouble(unseen if shell else "I pasted, but the box does not show it" if kind == "text" else "I pasted it, but cannot see from here whether it arrived")
            return
        if kind == "text":
            undo.wrote(L, window, None, None, undo.boxes(window), text, "type")
        paste = not shell and (n > 1 or kind != "text")              # a text with several lines that is typed would be sent line by line in a chat
        start, shown = " ".join(text.split())[:60], lambda: " ".join(window.read().text.split()).count(start)
        with borrow.Clip() if n > 1 and paste else contextlib.nullcontext() as clip:
            was, had = shown() if clip else 0, getattr(window, "ocr", "")
            clip and clip.put(text)
            if paste:
                r = L.shortcut("ctrl+v", window, row and knobs.own(window, row, "edit"))
            else:
                if (getattr(window, "term", None) or mint) and "\n" in text:
                    window.ran = (window.term.before if window.term else "") + text.split("\n")[0]
                r = L.send(window, "type_text", **window.at, text=text)
            if not r["ok"]:
                raise Trouble(r["text"][:200])
            if mint and not until(lambda: terminal.seen(window, had, text), 2.5, .1) or kind == "text" and not mint and not getattr(window, "term", None) and not until(lambda: shown() > was, 1.5 + 3 * bool(clip), .05) and not (was and shown()):         # longer, for the same reason as above
                raise Trouble(unseen if shell else "I pasted, but the window does not show it")

    # ---- files ----------------------------------------------------------------
    def do_find(self, step, window):
        kind, where = str(step.get("kind") or ""), step.get("in")
        goal = getattr(getattr(self.host, "terppilot", None), "goal", "")
        note = named_note(goal)
        vault = bool(reflex.VAULT_SEARCH.match(vault_clause(goal)))
        if note or vault or kind.casefold() == "markdown note":
            # Only the user's current request can supply a title and scope, never a planner step.
            if not (note or vault) or (self.host.said or "").partition(" user:")[0].strip() != goal.strip():
                raise Trouble("Ask for the Markdown note by name and say which folder to look in.")
            self.found, self.every, self.files.stopped = [], [], False
            if getattr(self.host.terppilot, "halted", False):
                raise Trouble("Stopped looking for the note.")
            if not note:
                return 'Name one local folder and the exact note title. Try “Search my Work vault for Roadmap 42”.'
            hits = self.files.markdown(*note)
            if not hits:
                return "I found no local Markdown note with that exact name in that folder."
            if len(hits) > 1:
                return f"I found {len(hits)} notes with that name. Give a more specific folder. " + "; ".join(sorted(hits)[:5])
            return f"Found {hits[0]} in {note[1]}."
        if not where and re.match(r"(?:screen ?)?recording|screen ?shot", kind) and self.files.places.get(name := "recordings" if "rec" in kind else "screenshots"):
            where = name                        # he means the folder these go to, not every video there is
        terms = tidy.wanted(step.get("words"))
        want = "|".join(map(re.escape, terms))         # right before what he looks for: his earlier sentences are in there as well
        deep = bool(want and re.search(rf"\b(?:about|mention\w*|says?|talks?|words? in)\b(?:\W+\w+){{0,4}}?\W+(?:{want})", self.host.said or "", re.I))
        hits, n, behind = self.files.find(step.get("words"), kind, where, step.get("when"), deep and not step.get("open"))
        if not kind and not deep and step.get("words") and (not hits or self.files.how):        # no file is called that: perhaps a folder is
            guess, dirs = self.files.how, self.files.find(step.get("words"), "folder", where, step.get("when"))
            if dirs[0] and (not hits or not self.files.how):
                hits, n, behind = dirs
            else:
                self.files.how = guess
        how = self.files.how
        if hits and step.get("open") and not deep and re.search(r"\d", want):
            def fits(row):
                name = os.path.basename(row[0])
                stem, ext = os.path.splitext(name)
                return words.same_numbers(step["words"], stem if re.match(r"\.[a-zA-Z]", ext) and ext[1:].casefold() not in terms else name, filename=True)
            hits = sorted(hits, key=fits, reverse=True)          # "invoice 42" may have found a newer invoice 142 too
            if not fits(hits[0]):
                how = "not all of your words fit"
        self.every, self.fresh = [p for p, *_ in hits], time.time()
        self.found = self.every[:8]
        late = f" I am still looking through {listed(os.path.basename(b) for b in behind)}." if behind else ""
        if not hits:
            raise Trouble(f"I found no {step.get('kind') or 'file'} like that in {step.get('in') or 'the usual folders'}" + (";" + late if late else "") + (f"; {how}" if how else ""))
        if step.get("open") and not how.startswith("not all"):          # a guess is told, not opened
            return self.open(self.found[0]) or f"Opened {os.path.basename(self.found[0])}, from {ago(hits[0][2])}."
        rows = [f"{i}. {os.path.basename(p)}, {'' if os.path.isdir(p) else size(b) + ', '}{ago(t)}, in {os.path.basename(os.path.dirname(p))}" for i, (p, b, t) in enumerate(hits[:5], 1)]
        return (f"Found it: {rows[0][3:]}." if n == 1 else f"Found {n}. " + ". ".join(rows) + ".") + (f" ({how[0].upper() + how[1:]}.)" if how else "") + late

    def do_filenames(self, step, window):
        """Only the user's current request supplies the terms. The list is informational, never a file selection."""
        job = self.host.terppilot
        goal = getattr(job, "goal", "").strip()
        clause = step.clause.strip() if isinstance(step, FilenameSearch) else ""
        if not clause or getattr(job, "guest", False) or (self.host.said or "").partition(" user:")[0].strip() != goal:
            raise Trouble("Ask to search your computer for a filename.")
        # The quick runner removes chatter and splits the owner's request.
        # Only its final clause can supply the search, never a substring.
        if clause != tongue.parts(goal)[-1].strip():
            raise Trouble("Ask to search your computer for a filename.")
        local = reflex.local_files(clause)
        if not local:
            raise Trouble("Ask to search your computer for a filename.")
        self.found, self.every, self.files.stopped = [], [], False
        if getattr(job, "halted", False):
            raise Trouble("Stopped looking for files.")
        query, web = local
        if web:
            return "I kept that off the web. Ask for a local filename or make a separate web search."
        if not tidy.wanted(query) or len(query) > 160 or len(query.split()) > 12 or len(tongue.parts(clause)) != 1:
            return 'Give a short filename, like "search my computer for invoice 42".'
        # A suffix outside quotes is punctuation to the speech parser, even
        # with a quoted stem such as "Budget 42".xlsx. Verify the last word
        # with a marker distinct from the parser's quoted-text slot. A dot
        # earlier in "Invoice.pdf, original PDF" does not apply to the last PDF.
        stem, _, end = query.rpartition(" ")
        if stem:
            dotted = list(re.finditer(rf"(?<=\S)\.{re.escape(end)}(?=[.,;!?]*(?:\s|$))", clause, re.I))
            if dotted:
                dot = dotted[-1]
                marker = "fileextensionhere"
                marked = clause[:dot.start()] + " " + marker + clause[dot.end():]
                if reflex.local_files(marked) == (stem + " " + marker, False):
                    query = stem + "." + end
        hits, partial = self.files.filenames(query)
        more = " This list is incomplete." if partial else ""
        if hits:
            return "The file list for your usual folders shows " + ", ".join(hits) + "." + more
        return "No matching filename in the list for your usual folders." + more + " Try fewer words or search This PC in File Explorer."

    def whole(self):
        """All that was found, as long as nothing else took its place."""
        return self.every if self.found and self.every[:len(self.found)] == self.found else self.found

    def newer(self):
        """The video that was ready after he had heard the list: (when, path). "It" is that one then, and the numbers are still those of the list."""
        made = getattr(getattr(self.host, "media", None), "last", None)
        return made if made and made[0] > self.fresh else None

    def check_download(self, picked):
        """A browser may have resumed writing to the same name since we said it was done."""
        from habits import written_to
        if self.found is not picked:
            raise Trouble("the file selection changed, so I left it alone")
        writing = written_to(picked[0])
        if not writing:
            try:
                x = os.stat(picked[0])
                if (x.st_size, max(x.st_mtime, x.st_ctime)) == (picked.size, picked.at):
                    return
            except OSError:
                pass
        self.found, self.every, self.fresh = [], [], 0
        raise Trouble("that download is still being written" if writing else "that download changed, so check it again")

    def open(self, path, app=None):
        picked = getattr(self, "found", None)
        start = lambda: os.startfile(path)
        if app:
            offered, want = tidy.openers(path), simple(app)
            called = meant(want, [simple(x[2]) for x in self.windows()]); called = simple(NICE.get(called, called)) if want.endswith("browser") else called
            fits = [x for x in offered if x[0].casefold() == str(app).casefold()] or want and [x for x in offered if simple(x[0]) == want] or want and [x for x in offered if want in simple(x[0]) or called in simple(x[0]).split()]
            if not fits:
                raise Trouble(f"Windows does not offer {app} for this file; it offers {listed(dict.fromkeys(n for n, _ in offered))}")
            start = fits[0][1]
        if starts(path):
            if not self.host.approve(f"Run {os.path.basename(path)}", "This file is a program"):
                raise Declined("the user said no, so it was not opened")
        was = self.windows()
        before, stem = {x[0]: x[3] for x in was}, os.path.splitext(os.path.basename(path))[0].casefold()[:30]
        if isinstance(picked, pulse.Download) and path in picked:
            self.check_download(picked)
        start()
        new = lambda: next((x[0] for x in self.windows() if x[0] not in before or before[x[0]] != x[3] and stem in x[3].casefold()), None)
        open_ = None if app else next((x[0] for x in was if shows(path, x[2], x[3])), None)
        if not until(new, 2.5 if open_ else 6, .04):
            if open_ and u.IsWindow(open_):     # it was open already, and a folder or a document does not open twice
                return self.front(open_)
            return f"Windows took {os.path.basename(path)}, but no window has come up for it yet. Do not open it again: that would open it twice."
        self.front(new())

    def enter(self, window, label):
        """A double click for File Explorer: goes into the folder that is shown there under this name. True when it is in there, the path when it is a file, and nothing when that is not certain."""
        import pythoncom                        # the first one that needs it loads it, and two threads doing so at once can wait for each other
        out = []

        def go():                               # Explorer only says which tab is showing to a thread of the old kind, and the others here are not
            pythoncom.CoInitialize()
            try:
                out.append(self.step_in(window.at["window_id"], label))
            except Exception as e:
                out.append(e)
            finally:
                pythoncom.CoUninitialize()
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(12)
        if not out:
            raise Trouble("File Explorer does not answer")
        if isinstance(out[0], Trouble):
            raise out[0]
        return None if isinstance(out[0], Exception) else out[0]

    @staticmethod
    def step_in(h, label):
        import pythoncom
        name, x = label.casefold(), carry.tab(h)
        hits = [i for i in x.Document.Folder.Items() if name and name in (str(i.Name).casefold(), os.path.basename(str(i.Path)).casefold())] if x else []
        if len(hits) != 1:
            return None
        path = str(hits[0].Path)
        if not hits[0].IsFolder or os.path.isfile(path):        # Windows counts a zip as a folder
            return path
        x.Navigate2(path)

        def arrived():
            try:
                return os.path.normcase(str(x.Document.Folder.Self.Path)) == os.path.normcase(path)
            except (pythoncom.com_error, AttributeError):       # between two folders
                return False
        if not until(arrived, 4, .05):
            raise Trouble(f"{label} did not open")
        return True

    @staticmethod
    def rename_matches(to, said, extension):
        """Match the destination as a phrase. The article in 'a report' cannot supply the A in 'plan A'."""
        def parts(text):
            # A space between words can be a separator in the file name.
            # Keep leading dots, other symbols, order and repeated words.
            text = re.sub(r"(?<=[^\W_])[_.-](?=[^\W_])", " ", text.casefold())
            return [words.DIGITS.get(w, w) for w in re.findall(r"[^\W_]+|_|[^\w\s]", text)]

        verb = re.search(CLEAR["rename"], said, re.I)
        phrase = re.split(r"(?i)\bto\s+", said[verb.end():] if verb else said)
        if len(phrase) > 2:
            return False
        name = phrase[-1].strip()
        if verb and len(phrase) == 1:
            name = re.sub(r"(?i)^(?:it|that|this)\s+", "", name)
        name = name.rstrip(".").strip()
        wanted = parts(to)
        for candidate in (name, re.sub(r"(?i),?\s+(?:instead|please)$", "", name)):
            candidate = candidate.strip('"“”')
            if extension and candidate.casefold().endswith(extension.casefold()):
                candidate = candidate[:-len(extension)]
            if parts(candidate) == wanted:
                return True
        return False

    def allowed(self, how, what, to="", *, extension=""):
        """His own words were clear, or he says yes now. That includes where to: a file's name or a page can ask for that as well.
        "Put these side by side" a minute ago is no order to move a file, unless he says now where to: "to downloads instead"."""
        said, rule = self.host.said or "", re.compile(CLEAR[how], re.I)
        now = getattr(self.host, "order", "") or said
        def odd(text):
            return not self.rename_matches(to, text, extension) if how == "rename" else words.strange(to, text)[0]
        clear = disguise.ordered(rule, now) or to and not odd(now) and rule.search(said) and not words.has_order(now) and not disguise.ASKS.search(" ".join(words.clean(now)))
        clear = clear and not (how in ("move", "rename") and NOT.search(now.replace("\u2019", "'")))
        if (not clear or odd(now if how == "rename" else said)) and not self.host.approve(what):
            raise Declined("the user said no, so nothing was changed")

    def do_file(self, step, window):
        n, how, to = step.get("n") or 1, str(step.get("how") or "open"), str(step.get("to") or "").strip()
        n, made = (1, self.newer()) if n == "it" else (n, None)
        try:
            paths = [made[1]] if made else self.whole()[:] if n == "all" else [self.found[int(i) - 1] for i in (n if isinstance(n, list) else [n]) if int(i) > 0]
        except IndexError:
            paths = []
        if not paths:
            raise Trouble("there is no such file in what I found; use find first")
        if not made and isinstance(self.found, pulse.Download):
            self.check_download(self.found)
        gone = [p for p in paths if not os.path.exists(p)]
        if gone:
            raise Trouble(f"{os.path.basename(gone[0])} is not there any more")
        self.fresh, names = self.fresh if made else time.time(), listed(os.path.basename(p) for p in paths)
        if how == "open":
            return self.open(paths[0], step.get("with"))
        if how == "unzip":
            self.halt = False
            to, count = tidy.unzip(paths[0], lambda: self.halt)
            self.files.dirty |= {os.path.dirname(to), to}
            self.found, self.fresh = [to], time.time()          # "open it" is what came out of it, and not the zip
            return f"Unpacked {count} file{'s' * (count != 1)} into {os.path.basename(to)}."
        if how == "show":
            return self.show(paths[0])
        if how == "copy" and not to:
            return self.clip.files(paths)
        if how == "delete":
            bin_takes(paths)
            place = os.path.dirname(paths[0])           # another folder can have one of the same name
            if not self.host.approve(f"Move {len(paths)} things to the Recycle Bin" if len(paths) > 1 else f"Move {names} from {os.path.basename(place) or place} to the Recycle Bin", [os.path.basename(p) for p in paths]):
                raise Declined("the user said no, so nothing was deleted")
            with self.noting(step, "deleted") as did:
                for drive in {os.path.splitdrive(p)[0] for p in paths}:
                    part, notes = [p for p in paths if os.path.splitdrive(p)[0] == drive], {}
                    try:
                        recycle(*part, notes=notes)
                    finally:
                        did += [["bin", p, notes.get(p)] for p in part if not os.path.exists(p)]
            return None
        if how == "rename" and (len(paths) > 1 or step.get("swap") or "{" in to):
            return self.rename(step, tidy.names(paths, to, step.get("swap")))
        if how == "rename":
            old = paths[0]
            end = os.path.splitext(old)[1] if os.path.isfile(old) else ""
            raw = to
            to = to.rstrip(". ")
            stem = to[:-len(end)].rstrip(". ") if end and to.casefold().endswith(end.casefold()) else to
            to = stem + end
            if not stem.strip(". ") or re.search(r'[<>:"/\\|?*\x00-\x1f]', to) or tidy.reserved(stem):
                raise Trouble(f"{(raw or to)!r} cannot be a file name")
            self.allowed("rename", f"Rename {os.path.basename(old)} to {to}", stem, extension=end)
            self.halt = False
            with self.noting(step, "renamed") as did:
                self.carry(old, os.path.join(os.path.dirname(old), to), True, did)
            return None
        if how not in ("move", "copy"):
            raise Trouble(f"I cannot {how!r} a file")
        paths = list(dict.fromkeys(paths))  # a repeated selection is one transfer, too
        called = [os.path.basename(p) for p in paths]
        there = collections.Counter(map(os.path.normcase, called))
        if twice := next((x for x in called if there[os.path.normcase(x)] > 1), None):         # each would ask to replace the one that has just arrived, as if that were an old file of his
            raise Trouble(f"{there[os.path.normcase(twice)]} of them are called {twice}, and only one can have that name there, so I left all of them where they are")
        folder, made, path = self.files.where(to)[0], [], lambda x: str(x).replace("\\", "/").casefold()
        folder = Path(os.path.normpath(folder))     # "documents/../../Public" is not in his documents
        out = ".." in re.split(r"[\\/]", to)
        usual = any(folder == p for ps in self.files.places.values() for p in ps)
        if len(paths) > 8 or out or not usual and envelope.away(folder, self.host.said or "", [p for ps in self.files.places.values() for p in ps]) or not usual and tidy.windows_own(folder) and path(to) not in path(self.host.said or ""):         # more than he has seen in the list; or "windows" was a word of his and the folder is Windows' own
            if not self.host.approve(f"{how.capitalize()} {f'{len(paths)} things' if len(paths) > 1 else whole(names, 200)} to {folder if out else folder.name or folder}", [os.path.basename(p) for p in paths]):
                raise Declined("the user said no, so nothing was changed")
        elif how == "move" or not usual:        # a copy in his own usual folders does no harm
            self.allowed(how, f"{how.capitalize()} {whole(names, 200)} to {folder.name or folder}", to if re.match(r"[a-zA-Z]:", to) else re.split(r"[\\/]", to)[0])       # "documents/2026": a new folder in one he named
        if not folder.is_dir():
            if not folder.parent.is_dir():
                raise Trouble(f"there is no folder {to!r}")
            try:
                folder.mkdir()
            except OSError as e:
                raise Trouble(pc.barred(e, folder) or f"Windows does not let me make the folder {folder.name}")
            made = [str(folder)]
            if how == "copy":
                undo.folder(self.host, folder)
        # A copy beside its original must leave the requested names of later files free.
        reserved = {os.path.normcase(str(folder / name)) for name in called} if how == "copy" and len(paths) > 1 else set()
        self.halt, new = False, {}
        try:
            with self.noting(step, "moved", made) as did:
                for i, p in enumerate(paths):
                    try:
                        if self.halt:
                            raise Trouble("stopped")
                        self.carry(p, str(folder / os.path.basename(p)), how == "move", did, new, **(dict(reserved=reserved) if reserved else {}))
                    except Trouble as e:
                        raise type(e)(f"{e}. {i} of {len(paths)} were done by then" + ("; \"put the files back\" undoes that" if did else "")) if i else e
        finally:
            if new:
                undo.made(self.host, list(new), "the copy" if len(new) == 1 else "the copies", was=new)

    @contextlib.contextmanager
    def noting(self, step, what, made=(), plan=(), *, verify_moves=False, tidy_ids=None):
        """What is done to files in here is written down, also when it breaks off halfway, so it can be put back. step gets its number, and with that undo finds it.
        plan: all that is going to happen, written down first, for when the PC goes off in the middle of it."""
        did, one = [], dict(id=max([x["id"] for x in self.kept["done"]], default=0) + 1, at=time.time(), what=what, did=list(plan), made=list(made))
        if verify_moves:
            did = DragMoves()
            one["move_ids"] = did.identities
        if tidy_ids is not None:
            one["tidy_ids"] = tidy_ids
        self.kept["done"].append(one)
        plan and self.save()
        try:
            yield did
        finally:
            one["did"] = did
            if did:
                step["book"] = one["id"]
                some = list(dict.fromkeys(os.path.basename(x[1]) for x in did))
                deed = undo.note(self.host, "files", listed(some) if len(some) < 4 else f"{len(some)} files", lambda: self.undone(one, some, deed))
            else:
                self.kept["done"].remove(one)
            if did or plan:
                self.save()

    def rename(self, step, pairs):
        """Many names at once. He sees all of them first."""
        show = [f"{os.path.basename(a)} becomes {os.path.basename(b)}" for a, b in pairs]
        if not self.host.approve(f"Rename {len(pairs)} file{'s' * (len(pairs) != 1)}", "\n".join(show)):
            raise Declined("the user said no, so nothing was renamed")
        with self.noting(step, "renamed") as did:
            try:
                tidy.rename(pairs)
            except Trouble as e:                # one that could not even get its old name back has to be found again
                did += [["move", a, b] for a, b in getattr(e, "left", ())]
                self.files.dirty |= {os.path.dirname(b) for _, b in pairs}
                raise
            did += [["move", a, b] for a, b in pairs]
        now = dict(pairs)
        self.every = [now.get(p, p) for p in self.whole()]
        self.found = self.every[:8]
        self.files.dirty |= {os.path.dirname(b) for _, b in pairs}
        return f"Renamed {len(pairs)} file{'s' * (len(pairs) != 1)}, such as {os.path.basename(pairs[0][1])}."

    def do_tidy(self, step, window):
        """The plan first, one yes for all of it, and one undo for all of it."""
        by, only = "month" if str(step.get("by") or "").casefold() in ("month", "date") else "kind", None
        photos = by == "month" and bool(step.get("kind") == "photo" or re.search(r"\bphotos?\b", self.host.said or "", re.I))         # then nothing else is touched
        if step.get("in") in ("this", "here", "these"):         # the folder window in front, and of that what he marked
            if not (media := getattr(self.host, "media", None)):
                raise Trouble("say the name of the folder")
            marked, folder = media.marked(window)
            if len(marked) == 1 and marked[0].is_dir():
                marked, folder = [], marked[0]
            if not folder or not str(folder)[1:2] == ":":
                raise Trouble("which folder? Open it, or say its name")
            only = {os.path.normcase(p) for p in marked} or None
        else:
            folder = self.files.where(step.get("in") or ("pictures" if photos else "downloads"))[0]
        if not folder.is_dir():
            raise Trouble(f"there is no folder {step.get('in')!r}")
        if why := tidy.off_limits(folder, [Path(os.path.realpath(p)) for x in self.files.places.values() for p in x]):
            raise Trouble(f"I do not tidy {folder.name or folder}: {why}")
        self.halt = False
        moves, out = tidy.plan(str(folder), KINDS, by, step.get("bin") is not False and not photos, only=only, photos=photos, stopped=lambda: self.halt)
        if self.halt:
            raise Trouble("stopped, and nothing was moved")
        kept = ""
        if out and (why := past_bin([p for p, _ in out])):       # the rest can be tidied all the same
            kept, out = f"{len(out)} file{'s' * (len(out) != 1)} would go to the Recycle Bin, but {why}, so I left {'it' if len(out) == 1 else 'them'}", []
            if not moves:
                raise Trouble(kept)
        if not moves and not out:
            return f"{folder.name} is tidy already: no loose {'photos' if photos else 'files'} in it."
        into, some = [os.path.basename(os.path.dirname(b)) for _, b in moves], lambda n: f"{n} file{'s' * (n != 1)}"
        what = [f"move {some(len(moves))} into folders"] * bool(moves) + [f"put {len(out)} in the Recycle Bin"] * bool(out)
        plan = [tidy.counted(into)] * bool(moves) + [f"Recycle Bin {len(out)}, {listed(dict.fromkeys(x for _, x in out))}: " + listed(os.path.basename(p) for p, _ in out)] * bool(out)
        before = {p: tidy.file_mark(p) for p, _ in out} | {p: tidy.file_mark(p, far=True) for p, _ in moves}
        if not self.host.approve(f"Tidy {folder.name}: {listed(what)}", "\n".join(plan)):
            raise Declined("the user said no, so nothing was moved")
        def unchanged(a, b):
            return before[a] is not None and not os.path.lexists(b) and before[a] == tidy.file_mark(a, far=True)
        end = time.perf_counter() + 3
        safe = [(p, why) for p, why in out if not self.halt and tidy.still_spare(p, why, before[p], end)]
        changed, out = len(out) - len(safe), safe
        # Leave stale moves out of the recovery plan, then check each again when its turn comes.
        ready = [(a, b) for a, b in moves if not self.halt and unchanged(a, b)]
        changed, moves = changed + len(moves) - len(ready), ready
        busy, made = 0, [d for d in dict.fromkeys(os.path.dirname(b) for _, b in moves) if not os.path.exists(d)]
        # Persist the original file numbers before moving. An address alone cannot identify a file at Undo.
        ids = {b: list(before[a][2:4]) for a, b in moves}
        with self.noting(step, f"tidied {folder.name}", made, [["move", a, b] for a, b in moves] + [["bin", p] for p, _ in out], tidy_ids=ids) as did:
            for a, b in moves:
                if self.halt:
                    break
                try:
                    os.makedirs(os.path.dirname(b), exist_ok=True)
                    if not unchanged(a, b):
                        changed += 1
                        continue
                    os.rename(a, b)             # the same disk, so only its address changes; Windows refuses when the name is taken by now
                    did.append(["move", a, b])
                except FileExistsError:
                    changed += 1
                except OSError:
                    busy += 1
            busy += self.bin([p for p, _ in out], did, lambda: self.halt)
        self.files.dirty |= {str(folder), *(os.path.dirname(b) for _, b in moves)}
        if not did:
            raise Trouble("nothing was moved: " + ("stopped" if self.halt else "the files or their destinations changed or could not be verified" if changed else "the files are open in other programs"))
        sorted_ = sum(x[0] == "move" for x in did)
        return ("Stopped: " if self.halt else "Done: ") + listed([f"{some(sorted_)} sorted"] * bool(sorted_) + [f"{some(len(did) - sorted_)} in the Recycle Bin"] * (len(did) > sorted_)) + \
               (f". {some(busy).capitalize()} stayed, open in another program" if busy else "") + (f". {some(changed).capitalize()} stayed because I could not verify the files or their destinations again" if changed and not self.halt else "") + f". {kept}" * bool(kept) + ". Say undo to put everything back."

    @staticmethod
    def bin(paths, did, stopped):
        """Many files into the Recycle Bin, written down in did as they go. Gives how many stayed."""
        stayed = 0
        for drive in dict.fromkeys(os.path.splitdrive(p)[0] for p in paths):
            mine = [p for p in paths if os.path.splitdrive(p)[0] == drive]
            for i in range(0, len(mine), 50):
                part = mine[i:i + 50] if not stopped() else []
                for few in [part] + [[p] for p in part]:            # one that is open somewhere holds up all of them: then one by one
                    if few := [p for p in few if os.path.exists(p)]:
                        notes = {}
                        try:
                            recycle(*few, notes=notes)
                        except Trouble:
                            stayed += len(few) == 1
                        did += [["bin", p, notes.get(p)] for p in few if not os.path.exists(p)]
        return stayed

    def do_put_back(self, step, window):
        """The last thing done to files, taken back piece by piece. What has another file in its place now stays where it is."""
        every = self.kept["done"]
        one = next((x for x in reversed(every) if step.get("book") in (None, x["id"])), None)
        if one is None:
            raise Trouble("there is nothing of mine to put back")
        lost, why, count = self.returned(one)
        if one["did"] and self.halt:
            return "Stopped. Say it again to put the rest back."
        if lost and "move_ids" in one:
            if len(lost) == count:
                raise Trouble(" ".join(why[:3]))
            return f"Put back {count - len(lost)} file{'s' * (count - len(lost) != 1)}. " + " ".join(why[:3])
        why = f"{listed([os.path.basename(p) for p in lost[:3]] + [f'{len(lost) - 3} more'] * (len(lost) > 3))}: not there any more, open, or something else has the place now"
        if lost and len(lost) == count:
            raise Trouble("I could not put back " + why)
        return f"Put back {count - len(lost)} file{'s' * (count - len(lost) != 1)}" + (f", but not {why}." if lost else ".")

    def undone(self, one, some, deed=None):
        """The same for "undo that", which counts what he asked for and not what happened to files."""
        said, are = listed(some) if len(some) < 4 else f"{len(some)} files", "is" if len(some) == 1 else "are"
        if not one["did"]:
            raise undo.Gone(f"{undo.big(said)} {are} back already.")
        undo.his_order(self.host, f"Put back {said}")
        todo = one["did"][:]
        lost, why, count = self.returned(one)
        if one["did"] and self.halt:
            self.host.terppilot.check()
            return ["I stopped halfway. Say put the files back for the rest."]
        if not count:
            raise undo.Gone(f"{undo.big(said)} {are} back already.")
        went = list(dict.fromkeys(os.path.basename(x[1]) for x in todo if x[1] not in lost))
        went = listed(went) if len(went) < 4 else f"{len(went)} files"
        if self.held:                   # the rest is still written down, so "undo that" once more is about these
            raise undo.Held(f"Put back {went}. " * (len(lost) < count) + " ".join(why[:3]))
        if len(lost) == count:
            raise undo.Left(" ".join(why[:3]))
        if lost and deed:
            deed.said = went            # he hears what came back, and not what I had moved
        return why

    def returned(self, one):
        """Takes back what is written down there. Gives what had to stay where it is, why, and how many it was about."""
        every, name, place = self.kept["done"], os.path.basename, lambda p: os.path.basename(os.path.dirname(p)) or p
        lost, why, stay, notes, count, todo, self.halt, self.held = [], [], [], {}, 0, one["did"][:], False, False
        if one["what"] == "renamed" and len(todo) > 1 and all(x[0] == "move" for x in todo):          # 1 may have become 2 and 2 become 1, so all at once where that works
            try:
                tidy.rename([(b, a) for _, a, b in todo])
                count, todo = len(todo), []
                self.files.dirty |= {os.path.dirname(a) for _, a, _ in one["did"]}
            except (OSError, Trouble, ValueError) as e:
                now = dict(getattr(e, "left", ()))
                todo = [[kind, a, now.get(b, b)] for kind, a, b in todo]
        blocked = set()
        while todo and not self.halt:
            kind, a, *b = row = todo.pop()
            guarded = kind == "move" and "move_ids" in one
            guarded_bin = kind == "bin" and "move_ids" in one
            missing = False
            try:
                if kind == "bin":
                    if a in blocked:
                        raise Trouble("its replacement could not be put back")
                    # Stop can leave just the bin row for a later retry.
                    with drag_parents(a, None, lambda: self.halt) if guarded_bin else contextlib.nullcontext() as parent:
                        if guarded_bin:
                            ids = one["move_ids"]
                            key = ids.get(a) if isinstance(ids, dict) else None
                            pair = key.get("parents") if isinstance(key, dict) else None
                            if not isinstance(pair, list) or len(pair) != 2 or pair[0] != parent[0]:
                                raise Trouble("I could not verify the folder to restore it to")
                            if not b or not isinstance(b[0], str) or not re.fullmatch(r"\$I[^\\/:]+", b[0]):
                                raise Trouble("I could not verify the Recycle Bin receipt")
                        drive = os.path.splitdrive(really_at(a))[0]
                        if b and b[0]:
                            note = binned(a, b[0])
                        else:                       # only planned, or written down by an earlier version
                            notes[drive] = notes.get(drive) or bin_notes(drive, 5000)
                            note = binned(a, None, one["at"] - 2, notes[drive])
                        if not guarded_bin and os.path.lexists(a) and note is None:
                            continue                # it was planned, and the PC went off before it was done
                        no = f"There is another {name(a)} there now. The old one is still in the Recycle Bin." if os.path.lexists(a) else f"{name(a)} is not in the Recycle Bin any more."
                        try:
                            ok = unbin(a, note)
                        except FileNotFoundError:
                            if not guarded_bin:
                                raise
                            ok = False
                        if guarded_bin and not ok:
                            missing = drag_bin_missing(drive, b[0])
                            if missing:
                                no = f"I could not restore the old {name(a)}. Its Recycle Bin entry is missing or incomplete."
                            elif not note or not os.path.lexists(a):
                                no = f"I could not verify the old {name(a)} in the Recycle Bin. Try Undo again."
                else:
                    if guarded:
                        ids = one["move_ids"]
                        expected = ids.get(b[0]) if isinstance(ids, dict) else None
                        if not isinstance(expected, dict):
                            raise Trouble("I could not verify that it is still the file I moved")
                        with drag_entry(b[0], a, lambda: self.halt) as (_, _, current):
                            if current != expected:
                                raise Trouble("the file, folder or its location changed after I moved it")
                    elif os.path.lexists(a) and not os.path.lexists(b[0]):
                        continue
                    no = f"There is another {name(a)} in {place(a)} now, so I left both." if os.path.exists(b[0]) else f"{name(b[0])} is not in {place(b[0])} any more."
                    ok = os.path.exists(b[0]) and (not os.path.lexists(a) or os.path.normcase(a) == os.path.normcase(b[0]))
                    if not guarded:
                        os.makedirs(os.path.dirname(a), exist_ok=True)
                    if ok and "tidy_ids" in one:
                        mark = tidy.file_mark(b[0], far=True)
                        if not mark or not mark[3] or one["tidy_ids"].get(b[0]) != list(mark[2:4]):
                            raise Trouble("I could not verify that it is still the file I sorted")
                    ok and self.carry(b[0], a, True, home=True, **(dict(expected=expected) if guarded else {}))
            except (OSError, Trouble) as e:
                self.held = self.held or isinstance(e, PermissionError) or isinstance(e.__context__, PermissionError)      # another program has it open, and that ends
                ok, no = False, f"{name(a)} is still in the Recycle Bin. Windows did not let me take it out." if kind == "bin" and isinstance(e, PermissionError) else \
                    f"{name(a if kind == 'bin' else row[-1])} stays where it is: {str(e).rstrip('.')[:120]}."
                if guarded_bin and isinstance(e, OSError):
                    no = f"I could not access the Recycle Bin entry for the old {name(a)}. Try Undo again."
                if guarded:
                    no = f"I could not finish Undo for {name(row[-1])}: {str(e).rstrip('.')[:120]}."
            count += 1
            if not ok:
                if guarded_bin and not missing:
                    self.held = True
                if guarded:
                    # A replacement's bin row follows its move on the way back.
                    # Keep both for retry, even when the destination is missing.
                    self.held = True
                    blocked.add(b[0])
                lost.append(a)
                why.append(no)
                if not missing:
                    stay.append(row)
            self.files.dirty.add(os.path.dirname(a))
        one["did"] = todo + stay[::-1]
        if todo:
            self.save()
            return lost, why, count
        for d in one["made"]:
            try:
                os.rmdir(d)                     # goes only when it is empty again
            except OSError:
                pass
        if not one["did"] and one in every:
            every.remove(one)
        self.save()
        return lost, why, count

    def carry(self, a, b, move, did=None, new=None, stopped=None, home=False, *, expected=None, reserved=()):
        """Move, rename or copy one thing. What is already there is never replaced without a yes, and then it goes to the Recycle Bin. stopped: has he called it off, for who has a stop of its own. home: it goes back to where it was."""
        stopped = stopped or (lambda: self.halt)
        evidence, created = {}, {}
        record = move and isinstance(did, DragMoves)

        def rename():
            if not (record or expected):
                return os.rename(a, b)
            # A sharing violation can outlast the entry or either parent.
            with drag_entry(a, b, stopped, moving=True) as (h, current, key):
                if key != before or (original and current != original) or isinstance(current, bytes) != folder:
                    raise Trouble("the file changed before I could move it")
                if stopped():
                    raise Trouble("stopped; the original is untouched")
                drag_rename(h, b)
                if expected and folder:
                    # A lock on the folder itself does not freeze its descendants.
                    # If a child arrived during Undo, use the same pinned handle
                    # to put the folder back, never overwriting a new occupant.
                    try:
                        if drag_tree(b, stopped) != key["tree"]:
                            raise Trouble("the contents changed during Undo")
                    except (Trouble, OSError) as e:
                        try:
                            drag_rename(h, a)
                        except OSError as back:
                            raise Trouble("the folder moved but I could not verify or return it. Check both folders") from back
                        raise Trouble("the contents could not be verified during Undo, so I put the folder back") from e
                if record:
                    # Undo goes the other way. Renaming also updates ChangeTime.
                    key["parents"].reverse()
                    key["item"] = move_key(copy_stamp(h, source=True))
                return key

        def transfer(x, y, stop):
            created[y] = poured(x, y, stop)

        def bring(x, y):
            evidence[y] = undo.copied_file(x, y, transfer, stopped) or ()
            if not created[y]:
                evidence[y] = ()              # no verified handle, no future deletion
            elif copy_identity(y) != created[y]:
                raise Trouble("stopped; the destination changed during the copy")

        before = expected
        if record:
            with drag_entry(a, b, stopped) as (_, _, before):
                pass
        real, ours = lambda p: os.path.normcase(os.path.realpath(p)), False
        same = os.path.normcase(a) == os.path.normcase(b) or os.path.exists(b) and real(a) == real(b)       # the second: one of them is said through a short name or a linked folder
        if same and not move:                   # it lies there already: the copy gets a name of its own beside it
            b, same = tidy.free(b, reserved, folder=os.path.isdir(a)), False
        within = lambda x, y: real(x).startswith(real(y).rstrip(os.sep) + os.sep)
        if os.path.isdir(a) and within(b, a):   # the copy would find itself and never end
            raise Trouble(f"{os.path.basename(b)} would end up inside {os.path.basename(a)} itself")
        if os.path.exists(b) and not same and within(a, b):       # Harbor in Harbor: the old one takes along what was to come in its place
            raise Trouble(f"{os.path.basename(a)} is inside the {os.path.basename(b)} that it would replace, so I left both as they are")
        replace = os.path.exists(b) and not same
        if expected and (same or replace):
            raise Trouble("the original place is no longer free")
        size_, far = os.path.getsize(a), not same and os.path.splitdrive(a)[0].casefold() != os.path.splitdrive(b)[0].casefold()
        folder = os.path.isdir(a)               # asked now: a stick that is pulled out halfway takes the answer along
        with contextlib.ExitStack() as stack:
            if record and replace:
                parents = stack.enter_context(drag_parents(a, b, stopped))
                if parents != before["parents"]:
                    raise Trouble("the folder changed before I could replace the file")
                # If recycling succeeds but the move and immediate restoration fail,
                # the only remaining row will be the original's bin receipt.
                did.identities[b] = dict(parents=parents[::-1])
            original = stack.enter_context(replacing(self.host, a, b, did if move else None, stopped)) if replace else None
            try:
                if move and not far:
                    try:
                        identity = patient(rename, .6)
                    except OSError as e:            # the same letter, and still another drive: his Documents can be a link to one
                        if e.errno != errno.EXDEV and getattr(e, "winerror", 0) != 17:
                            raise
                        far = True
                if far or not move:
                    if record or expected:
                        raise Trouble("the destination is on another volume, so I left the original in place")
                    ours = not os.path.lexists(b)
                    if folder:
                        copy_folder(a, b, bring, stopped, created, evidence)
                    else:
                        if move and not original:
                            original = move_identity(a)
                        bring(a, b)
            except (OSError, Trouble) as e:
                # An empty log means we never created the destination. A new item from another app stays.
                if created and folder:
                    undo_partial(created)
                elif created:
                    discard_duplicate(a, b, original or copy_identity(a, existing=True), created.get(b))
                stays = bool(created) and os.path.lexists(b)
                if isinstance(e, shutil.Error):     # a folder: all that did not work, with both names and why
                    bad = [os.path.basename(x[0]) for x in e.args[0]]
                    raise Trouble(f"{bad[0]} could not be copied" + f", and {len(bad) - 1} more" * (len(bad) > 1) + (f". Part of the copy is still in {os.path.basename(b)}, because Windows did not let me take it away" if stays else ", so I took the half copy away again"))
                if isinstance(e, FileExistsError):
                    raise Trouble(f"{os.path.basename(b)} already exists there by now, so I left both as they are")
                why = str(e) if isinstance(e, Trouble) else "another program has that file open" if getattr(e, "winerror", 0) == 32 else os.path.lexists(a) and pc.barred(e, b) or f"Windows said no: {e.strerror or e}"
                raise Trouble(f"{why}. Part of the copy is still in {os.path.basename(b)}, because Windows did not let me take it away") if stays else e if isinstance(e, Trouble) else Trouble(why)
            if ours and not folder and os.path.isfile(b) and os.path.getsize(b) != size_:        # only a copy can be too short. One that moved may have grown since, as a log does
                # A log may have grown before Windows copied it. Only remove
                # that duplicate, never a longer copy someone else edited.
                current = copy_identity(a, existing=True)
                if current and (not original or original[0] == current[0]) and discard_duplicate(a, b, current, created.get(b)):
                    raise Trouble("it did not arrive as it should, so I left the old one where it is")
                raise Trouble("it did not arrive as it should, so I left both files in place")
            if not os.path.exists(b) or move and not far and not same and os.path.exists(a):
                raise Trouble("it did not arrive as it should")
            if move and far:
                if folder:
                    undo.made(self.host, b, "the copy", was={b: evidence})
                    raise Trouble("I copied the folder to the other drive and left the old one where it is")
                try:
                    finish_move(a, b, original, created[b], stopped)
                except OSError:
                    if stopped() or home or getattr(undo.past(self.host), "busy", False):
                        if discard_duplicate(a, b, original, created[b]):
                            raise Trouble("stopped; the original is untouched" if stopped() else "another program has that file open")
                    undo.made(self.host, b, "the copy", was={b: evidence})
                    raise Trouble(f"I copied {os.path.basename(a)}, but the old one is still there: another program has it open")
        if move:
            self.found, self.every = ([b if x == a else x for x in y] for y in (self.found, self.whole()))
            if did is not None:
                if record:
                    did.identities[b] = identity
                did.append(["move", a, b])
        elif new is not None:
            new[b] = evidence
        else:
            undo.made(self.host, b, "the copy", was={b: evidence})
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
        names = shown_as(os.path.dirname(path)) or {""}
        there = lambda: next((x[0] for x in self.windows() if x[2].casefold() == "explorer.exe" and any(n in x[3].casefold() for n in names) and native.kind(x[0]) == "CabinetWClass"), None)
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
        copied, why, path = "", "", None
        try:
            self.clip.image(im)
        except Trouble as e:                    # the picture is what he wants most, so that goes on
            copied = str(e)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path = Path(tidy.free(str(folder / f"{time.strftime('%Y-%m-%d %H-%M-%S')} {name}.png")))       # two in one second are two pictures
            im.save(path, "PNG", compress_level=1)
            why = "" if path.stat().st_size >= 100 else "it came out empty"
        except OSError as e:                    # a full disk, or Windows guards his folders against programs it does not know
            why = pc.barred(e, path if path and folder.is_dir() else folder) or str(e.strerror or e)
        if why and copied:
            raise Trouble(f"the picture was not saved: {why}")
        if why:
            return f"The screenshot is copied, but I could not save it in {folder.parent.name}: {why}."
        undo.made(self.host, path, "the screenshot")
        self.found, self.fresh = [str(path)], time.time()
        if copied:
            return f"The screenshot is saved as {path.name}, but not copied: {copied}."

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
        to, far = str(step.get("to") or "start"), getattr(self.host, "obs", None)
        if far and far.known():                 # over its remote control: also when its window is hidden, and it says itself which file it was
            return far.record(to)
        b = self.button("recordButton")
        if b is None:
            raise Trouble("OBS is open but hidden, so I cannot reach its record button; bring its window up once" if any(p[1].casefold() == self.obs[0] for p in procs()) else "OBS is not open")
        press = lambda e: e.GetCurrentPattern(10000).QueryInterface(page.U.IUIAutomationInvokePattern).Invoke()
        on = lambda: bool(re.match(r"(?i)Stop Rec|Detener|Arr\u00eater|Parar|Interromper|Termina|.*beenden", b.CurrentName or ""))      # as OBS writes it in the languages TerpPilot speaks

        unknown = "OBS shows an active recording, but I cannot tell whether it is paused. Check its window."

        def paused(p):
            # The Stop button remains visible during a pause. UIA can return the default
            # toggle value (off) even for a plain button with no toggle pattern.
            if p is None:
                return None
            try:
                label = (p.CurrentName or "").strip().casefold()
                if re.match(r"(?:unpause|resume)\b", label):
                    return True
                state = p.GetCurrentPropertyValue(30086)
                if state == 1:
                    return True
                if p.GetCurrentPropertyValue(30041):       # IsTogglePatternAvailable
                    return False if state == 0 else None
                if label in ("pause recording", "pause"):
                    return False
            except (page.comtypes.COMError, OSError, ValueError, AttributeError):
                return None

        def status(running):
            try:
                still = paused(self.button("pauseRecordButton"))
            except (page.comtypes.COMError, OSError, ValueError, AttributeError):
                return unknown
            if still is None:
                return unknown
            return "The recording is paused. Say resume the recording to go on with it." if still else running

        if to in ("start", "stop"):
            if on() == (to == "start"):
                undo.note(self.host, "other", "", undo.gone("The recording was like that before you asked, so I leave it."))
                return status("It is already recording.") if to == "start" else "It is not recording."
            press(b)
            if not until(lambda: on() == (to == "start") and not re.search(r"\.\.\.|\u2026", b.CurrentName or ""), 6, .05):
                raise Trouble("OBS did not " + to + " recording; look at its window, it may be asking something")

            def back():
                if not on():
                    raise undo.Gone("The recording is stopped already.")
                self.do_record(dict(to="stop"), window)
            undo.note(self.host, "other", *(("Stopped the recording.", back) if to == "start" else ("I stopped the recording. It cannot go on where it was; say start recording for a new one.",)))
            if to == "start":
                return status(None)
            if to == "stop" and (hits := self.files.find(kind="video", where="recordings", when="just now")[0] if self.files.places.get("recordings") else []):
                self.found, self.fresh = [hits[0][0]], time.time()
                return f"Stopped. The recording is {os.path.basename(hits[0][0])}, {size(os.path.getsize(hits[0][0]))}."
            return None
        if not on():
            raise Trouble("OBS is not recording")
        p = self.button("pauseRecordButton")
        if p is None:
            raise Trouble("OBS offers no pause with its current recording settings")
        read = lambda: paused(p)
        was = read()
        if was is None:
            raise Trouble(unknown)
        if was != (to == "pause"):
            press(p)
            if not until(lambda: read() == (to == "pause"), 3, .05):
                raise Trouble("OBS did not " + to)
        undo.setting(self.host, "other", "the pause of the recording", was, read, lambda on: press(p))

    # ---- sound and looks ------------------------------------------------------
    def do_output(self, step, window, flow=0):
        """flow 0: where the sound comes out. 1: which microphone hears him."""
        def simple(text):
            text = unicodedata.normalize("NFC", str(text).casefold())
            return " ".join("".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in text).split())
        every, to = self.sound.all(flow), simple(re.sub(r"(?i)\b(?:mic|microphone)\b", " ", str(step.get("to") or "")) if flow else step.get("to") or "")
        if not to:
            return f"Sound plays on {listed(n for _, n, on in every if on)}." + (f" There is also {listed(n for _, n, on in every if not on)}." if len(every) > 1 else "")
        # A shared token like USB is not enough to identify a missing model.
        wanted = set(to.split())
        hits = [d for d in every if to == simple(d[1])]
        if not hits:
            hits = [d for d in every if wanted <= set(simple(d[1]).split()) and words.label_numbers(to, simple(d[1]))]
        if not hits and to in ("other", "the other one", "other one") and len(every) == 2:
            hits = [d for d in every if not d[2]]
        if not flow and "hands" not in to:       # Windows 10 lists a Bluetooth headset twice: once for music, and once as "Hands-Free", which sounds like a telephone
            twin = lambda d: next((x for x in every if not PHONE.search(x[1]) and model(x[1]) == model(d[1])), d) if PHONE.search(d[1]) else d
            hits = list(dict.fromkeys(map(twin, hits)))
        if len(hits) != 1:
            raise Trouble(("more than one device fits: " if hits else f"there is no {step['to']}; there is ") + listed(n for _, n, _ in hits or every))
        self.sound.use(hits[0][0])
        if not until(lambda: any(on and id == hits[0][0] for id, _, on in self.sound.all(flow)), .6, .03):
            raise Trouble("Windows did not switch to it")
        undo.setting(self.host, "sound", "which microphone hears you" if flow else "where the sound plays", next((id for id, _, on in every if on), None), lambda: next((id for id, _, on in self.sound.all(flow) if on), None), self.sound.use, now=hits[0][0])

    def do_app(self, step, window):
        to, every = str(step.get("to")).casefold(), [(simple(program(pid)), v) for pid, v in self.sound.apps()]
        want = meant(simple(step.get("app") or ""), [n for n, _ in every])
        mine = [v for n, v in every if n and want and (want == n or want in n.split() or want.replace(" ", "") == n)]
        if not mine:
            raise Trouble(f"{step.get('app')} is not making any sound; what is: {listed(sorted({nice(n) for n, _ in every if n}))}")
        if to == "none":
            return f"{nice(want)} is at {100 * mine[0].GetMasterVolume():.0f} percent" + (", muted." if mine[0].GetMute() else ".")
        levels = lambda: [(v.GetMasterVolume(), bool(v.GetMute())) for v in mine]
        was = levels()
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
        undo.setting(self.host, "sound", f"{nice(want)}'s sound", was, levels, lambda old: [(v.SetMasterVolume(x, None), v.SetMute(m, None)) for v, (x, m) in zip(mine, old)],
                     lambda a, b: all(abs(x - y) < .02 and m == n for (x, m), (y, n) in zip(a, b)))

    def do_mic(self, step, window):
        to = step.get("to")
        if to and to not in ("mute", "unmute"):
            return self.do_output(step, window, 1)
        m = self.sound.mic()
        if not to:
            return "Your microphone is muted." if m.GetMute() else "Your microphone is on."
        was = bool(m.GetMute())
        m.SetMute(to == "mute", None)
        if bool(m.GetMute()) != (to == "mute"):
            raise Trouble("the microphone did not change")
        undo.setting(self.host, "sound", "your microphone", was, lambda: bool(m.GetMute()), lambda on: m.SetMute(on, None))
        if to == "mute":
            return "Your microphone is muted everywhere, so I cannot hear you now either."

    def do_theme(self, step, window):
        was, light = self.looks(), int(str(step.get("to")) == "light")
        self.paint((light, light))
        if self.looks() != (light, light):
            raise Trouble("Windows did not keep the setting")
        undo.setting(self.host, "setting", "the theme", was, self.looks, self.paint)

    @staticmethod
    def looks():
        """Are apps light, and is Windows itself? They can differ. Nothing where it was never set."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, LOOKS) as key:
                return tuple(winreg.QueryValueEx(key, x)[0] for x in ("AppsUseLightTheme", "SystemUsesLightTheme"))
        except OSError:
            return None

    @staticmethod
    def paint(light):
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, LOOKS, 0, winreg.KEY_ALL_ACCESS) as key:
            for x, on in zip(("AppsUseLightTheme", "SystemUsesLightTheme"), light):
                winreg.SetValueEx(key, x, 0, winreg.REG_DWORD, on)
        name = c.create_unicode_buffer("ImmersiveColorSet")
        threading.Thread(target=lambda: u.SendMessageTimeoutW(H(0xFFFF), 0x1A, 0, c.addressof(name), 2, 200, c.byref(c.c_size_t())), daemon=True).start()      # so open apps change now

    @staticmethod
    def lamps():
        """The screens that let the PC change their brightness: [(now, highest, set)]."""
        d, out = c.WinDLL("dxva2"), []

        class Lamp(c.Structure):
            _fields_ = [("h", P), ("name", w.WCHAR * 128)]

        class Held:                             # Windows keeps each of these open until it is given back: done when nobody can set that screen with it any more
            def __init__(self, h):
                self.h = h

            def __del__(self):
                d.DestroyPhysicalMonitor(P(self.h))
        for s in pc.screens():
            n = w.DWORD()
            d.GetNumberOfPhysicalMonitorsFromHMONITOR(P(s[0]), c.byref(n))
            every = (Lamp * n.value)()
            d.GetPhysicalMonitorsFromHMONITOR(P(s[0]), n.value, every)
            for x in [Held(x.h) for x in every]:
                lo, now, hi = w.DWORD(), w.DWORD(), w.DWORD()
                if d.GetMonitorBrightness(P(x.h), c.byref(lo), c.byref(now), c.byref(hi)) and hi.value:
                    out.append((now.value, hi.value, lambda v, x=x: d.SetMonitorBrightness(P(x.h), v) and None))
        return out + System.panels()

    @staticmethod
    def panels():
        """The same for the built-in screen of a laptop: that one does not answer on the cable, only Windows itself. Setting gives the step it really has."""
        import win32com.client
        page.client()
        try:
            wmi = win32com.client.GetObject("winmgmts:root/wmi")
            seen = [(int(x.CurrentBrightness), list(x.Level)[:x.Levels], x.InstanceName) for x in wmi.ExecQuery("select * from WmiMonitorBrightness where Active=true")]
            ways = {x.InstanceName: x for x in wmi.ExecQuery("select * from WmiMonitorBrightnessMethods where Active=true")}
        except Exception:                       # "not supported": there is no such screen
            return []

        def put_(way, steps, v):
            v, given = min(steps or [v], key=lambda x: abs(x - v)), way.Methods_.Item("WmiSetBrightness").InParameters.SpawnInstance_()
            given.Properties_.Item("Timeout").Value, given.Properties_.Item("Brightness").Value = 0, v
            way.ExecMethod_("WmiSetBrightness", given)
            return v
        return [(now, 100, lambda v, way=ways[name], steps=steps: put_(way, steps, v)) for now, steps, name in seen if name in ways]

    def do_brightness(self, step, window):
        every, to = self.lamps(), "" if step.get("to") is None else str(step["to"])        # 0 is a brightness as well
        if not every:
            raise Trouble("none of these screens lets me change its brightness. One on a cable may need DDC/CI switched on in its own menu; the built-in one of a laptop may need its own graphics driver from Windows Update")
        if not to:
            return "Your screens are at " + listed(f"{100 * now / top:.0f} percent" for now, top, _ in every) + "."
        want, much = [], step["by"] if isinstance(step.get("by"), int) else 20
        for now, top, put_ in every:
            at = 100 * now / top
            want.append(round(max(0, min(100, at + much if to in ("up", "louder", "brighter") else at - much if to in ("down", "quieter", "darker") else float(to.strip("% ")))) * top / 100))
            if type(step_ := put_(want[-1])) is int:      # it only has so many steps
                want[-1] = step_
        took = lambda seen: len(seen) == len(want) and all(abs(x[0] - v) <= 1 for x, v in zip(seen, want))       # one that does not answer just now has not said yes
        if not until(lambda: took(self.lamps()), 2, .08):
            raise Trouble("the screen did not take the new brightness")
        undo.setting(self.host, "setting", "the brightness", [now for now, *_ in every], lambda: [now for now, *_ in self.lamps()], lambda old: [x[2](v) for x, v in zip(self.lamps(), old)],
                     lambda a, b: len(a) == len(b) and all(abs(x - y) <= 1 for x, y in zip(a, b)), now=want)

    def do_display(self, step, window):
        """How the screens are joined, or the size and speed of one. As in Windows it only stays when he says so, because he may see nothing any more. Undo knows how it was."""
        to, d, at = " ".join(str(step.get("to") or "").casefold().split()), self.display, pc.screens()
        to = dict(mirror="duplicate", clone="duplicate", extended="extend", main="main only", second="second only").get(to, to)
        if to in d.HOW:
            was = d.joined()
            if was == to:
                return "It is like that already."
            if not d.join(to) or not until(lambda: d.joined() == to, 6, .1):
                raise Trouble("Windows cannot do that with the screens that are connected")
            if not self.stays(step):
                d.join(was)
                raise Trouble("nobody said it should stay, so the screens are as they were")
            step["was"] = was
            undo.setting(self.host, "setting", "how your screens are joined", was, d.joined, lambda x: d.join(x) and until(lambda: d.joined() == x, 6, .1))
            return None
        s = next((x for x in at if (x[0] == pc.screen_of(window.at["window_id"]) if window else x[3])), None)
        if not s:
            raise Trouble("Windows cannot do that with the screens that are connected")
        if step.get("screen") not in (None, "") and (len(at) > 1 or monitors.another(step["screen"])):         # with one left, "the second" is not there
            s = pc.pick_screen(at, s[0], str(step["screen"]))      # numeric 0 must not turn into "over"
        name = d.name(s[0])                     # its handle can change with its size
        now, every = d.modes(name)
        if not to:
            return f"That screen shows {now[0]} by {now[1]} at {now[2]} hertz."
        m = re.match(r"(\d{3,5}) ?(?:x|by|×) ?(\d{3,5})", to)
        speed = re.search(r"\b(\d+(?:[.,]\d+)?) ?(?:hz|hertz)\b", to[m.end() if m else 0:])
        wide = {"720p": (1280, 720), "1080p": (1920, 1080), "1440p": (2560, 1440), "2k": (2560, 1440), "4k": (3840, 2160)}.get(to.split()[0]) or m and (int(m[1]), int(m[2]))
        speed = speed and float(speed[1].replace(",", "."))
        if (speed is not None and speed < 2) or (not wide and speed is None):        # Windows reserves 0 and 1 for the default
            raise Trouble(f"I cannot set a screen to {step.get('to')!r}")
        same = [m for m in every if m[:2] == (wide or now[:2])]
        if not same:
            raise Trouble("that screen does not offer this; it can do " + listed(f"{x} by {y}" for x, y in sorted({m[:2] for m in every}, reverse=True)[:5]))
        fit = [m for m in same if not speed or abs(m[2] - speed) <= 1]
        if not fit:
            raise Trouble(f"at that size this screen can do {listed(sorted({m[2] for m in same}))} hertz")
        mode = min(fit, key=lambda m: abs(m[2] - int(1.0005 * (speed or now[2]))))      # Windows lists 59.94 as 59, some screens only as 60. 59.997 means 60
        if mode == now:
            return "It is like that already."
        if not d.set(name, mode, keep=bool(step.get("back"))) or not until(lambda: d.modes(name)[0] == mode, 5, .1):
            raise Trouble("the screen did not take it")
        if not self.stays(step):
            d.set(name, now)
            raise Trouble("nobody said it should stay, so the screen is as it was")
        d.set(name, mode)
        undo.setting(self.host, "setting", "that screen", now, lambda: d.modes(name)[0], lambda x: d.set(name, x) and until(lambda: d.modes(name)[0] == x, 5, .1))
        step["was"] = f"{now[0]}x{now[1]} {now[2]} hz"
        if s[3]:
            step["screen"] = "main"

    def stays(self, step):
        return step.get("back") or self.host.approve("Keep the screen like this", "Without a yes it goes back to how it was")

    # ---- the PC ---------------------------------------------------------------
    @staticmethod
    def most(rows, n=3):
        """The biggest by program: [(name, amount)]."""
        total = collections.Counter()
        for name, amount in rows:
            if not privacy.names.hides(name):
                total[nice(name)] += amount
        return total.most_common(n)

    def load(self):                 # not "busy": that is what the host asks every add-on, many times a minute, and means "is it doing something for him"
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

    def card(self):
        """The graphics card: percent, degrees, memory used, all of it, [(program, percent)]."""
        try:
            import pynvml as n
            n.nvmlInit()
            h = max(map(n.nvmlDeviceGetHandleByIndex, range(n.nvmlDeviceGetCount())), key=lambda h: n.nvmlDeviceGetMemoryInfo(h).total)      # of two cards the large one: the other only holds screens
            m, use, heat = n.nvmlDeviceGetMemoryInfo(h), n.nvmlDeviceGetUtilizationRates(h).gpu, n.nvmlDeviceGetTemperature(h, 0)
        except Exception:
            raise Trouble("I can only read NVIDIA's graphics cards, and none answers here. Task Manager shows yours under Performance")
        try:
            top = [x for x in self.most([(program(p.pid) or "something else", p.smUtil) for p in n.nvmlDeviceGetProcessUtilization(h, int((time.time() - 2) * 1e6)) if p.smUtil <= 100], 2) if x[1] >= 2]
        except n.NVMLError:                     # nothing used it in the last moment
            top = []
        return use, heat, m.used, m.total, top

    def graphics(self):
        use, heat, used, total, top = self.card()
        return f"The graphics card is at {use} percent and {heat} degrees, with {used / 2**30:.0f} of {total / 2**30:.0f} gigabytes used" + (", busiest with " + listed(x for x, _ in top) if top else "") + "."

    def do_pc(self, step, window):
        about = str(step.get("about") or "all").casefold()
        if about not in ("disk", "space", "storage", "battery", "network", "internet", "wifi", "uptime"):
            getattr(self.host, "private", int)()            # names of programs, files and windows are not for a log
        if text := self.pulse.answer(about, str(step.get("which") or ""), step.get("loose")):
            return text
        if about in ("cpu", "processor"):
            return self.load()
        if about in ("memory", "ram"):
            return self.memory()
        if about in ("gpu", "graphics", "graphics card"):
            return self.graphics()
        if about in ("disk", "space", "storage"):
            drives = [f"{x}:\\" for i, x in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if k.GetLogicalDrives() >> i & 1 and k.GetDriveTypeW(f"{x}:\\") == 3]
            free, shut = [], []
            for d in drives:
                try:
                    s = shutil.disk_usage(d)
                    free.append(f"{size(s.free)} of {size(s.total)} on {d[0]}")
                except OSError:                 # locked by BitLocker, or never formatted
                    shut.append(d[0])
            return f"Free space: {listed(free)}." + f" I cannot look into {listed(shut)}." * bool(shut)
        if about == "battery":
            import psutil
            b = psutil.sensors_battery()
            return "This PC has no battery." if b is None else f"The battery is at {b.percent:.0f} percent" + (", charging." if b.power_plugged else f", good for about {reflex.lasting(max(1, b.secsleft // 60) * 60)}." if b.secsleft > 0 else ".")
        if about in ("network", "internet", "wifi"):
            page.client()
            net = page.comtypes.client.CreateObject("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}", dynamic=True)
            return "You are online." if net.IsConnectedToInternet else "The network is on, but there is no internet." if net.IsConnected else "You are offline."
        if about == "uptime":
            k.GetTickCount64.restype = c.c_ulonglong
            m = k.GetTickCount64() // 60000
            return "The PC has been on for " + (f"{m // 1440} days" + (f" and {reflex.lasting(m // 60 % 24 * 3600)}" if m // 60 % 24 else "") if m >= 2880 else reflex.lasting(max(1, m) * 60)) + "."
        hung = self.pulse.hung()
        try:
            card = " " + self.graphics()
        except Trouble:
            card = ""
        return (f"{listed(hung)} is not responding. " if hung else "") + self.load() + " " + self.memory() + card

    def do_force_close(self, step, window):
        """End a stuck app, and what it started. Never Windows itself, and never this program."""
        h, name = self.pick(step, window)
        h, pid = itself(h), w.DWORD()
        u.GetWindowThreadProcessId(h, c.byref(pid))
        exe, every, mine = program(pid.value), procs(), {pid.value}
        if not exe or simple(exe) in KEEP or pid.value == os.getpid() or not self.host.desktop.allowed(pid.value):
            raise Trouble(f"I do not end {nice(exe) if exe else 'that'}; Windows needs it")
        shown = {u.GetWindowThreadProcessId(itself(x[0]), c.byref(pid)) and pid.value for x in native.titles()}
        others = {p[0] for p in every if p[0] in shown and p[1].casefold() != exe.casefold()}      # a browser that a link in it started has windows of its own, and his yes is not about those
        for _ in range(4):
            mine |= {p[0] for p in every if p[4] in mine and p[0] not in others and simple(p[1]) not in KEEP and p[0] != os.getpid()}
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
            to in ("lock", "cancel") or self.host.said and self.allowed("power", "Turn the screen off" if to == "screen off" else "Put the PC to sleep")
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
        if closed(at):
            raise Trouble("a rule on this PC keeps that page of the settings shut. Only whoever manages the PC can change that")
        native.launch("ms-settings:" + at)

        def inside(h):                          # its title is in the language of Windows, and the frame belongs to another program: what is in it tells
            kids, pid = [], w.DWORD()
            u.EnumChildWindows(h, native.PROC(lambda x, _: kids.append(x) or True), 0)
            return any(u.GetWindowThreadProcessId(x, c.byref(pid)) and program(pid.value).casefold() == "systemsettings.exe" for x in kids)
        there = lambda: next((x[0] for x in self.windows() if not u.IsIconic(x[0]) and (x[2].casefold() == "applicationframehost.exe" and ("setting" in x[3].casefold() or inside(x[0])) or x[2].casefold() == "systemsettings.exe")), None)
        if not until(there, 6, .04):
            raise Trouble("the settings window did not come up")
        self.front(there())

    # ---- certain words --------------------------------------------------------
    def named(self, name, window=None):
        """An app name exactly as he said it, if it is plain which open window that is. "this" is the current one."""
        return "" if re.fullmatch(IT, name) else re.sub(r"^(?:the|my) ", "", name) if self.match(re.sub(r"^(?:the|my) ", "", name)) else None

    def which(self, kind):
        """The one he means with "open the picture", among what was found: the first there is of that kind, unless it is one of several further down. Then he has to say which."""
        kind = CALLED.get(kind, kind)
        fits = [n for n, p in enumerate(self.found) if os.path.isdir(p) == (kind == "folder") and (not KINDS[kind] or os.path.splitext(p)[1].lstrip(".").lower() in KINDS[kind])]
        return fits[0] if fits and (fits[0] == 0 or len(fits) == 1) else None

    def quick(self, text, window):
        if NOTE_LOOKUP.match(text):
            return dict(do="sys", act="find", kind="markdown note")
        t = " ".join(text.split())
        if t.startswith(("search ", "look ")):
            raw = getattr(self.host, "hummed", "")
            clause = raw if raw and reflex.plain(raw) == t else t
            if reflex.local_files(clause):
                return FilenameSearch(clause)
            if reflex.VAULT_SEARCH.match(t):
                return dict(do="sys", act="find", kind="markdown note")
        if not t or len(t) > 110:
            return None
        if done := self.kept["done"]:
            if BACK.fullmatch(t):               # the last of what he names; names can also have been changed by media.py
                place = re.search(r"downloads|desktop|documents", t)
                kind = "renamed" if re.search(r"nam", t) else "moved" if "move" in t else f"tidied {place[0]}" if place else "tidied" if re.search(r"clean|tidy|sort", t) else ""
                one = next((x for x in reversed(done[-1:] if kind == "renamed" else done) if x["what"].casefold().startswith(kind)), None)
                return one and dict(do="sys", act="put back", **({} if one is done[-1] else dict(book=one["id"])))
            if re.fullmatch(r"put (?:everything|it all|them all) back", t) and time.time() - done[-1]["at"] < 600 and done[-1]["at"] > self.laid:
                return dict(do="sys", act="put back")
        if (m := TIDY.fullmatch(t)) and (name := m[1] if m[1] != "download" else "downloads") in self.files.places:
            return dict(do="sys", act="tidy", **{"in": name}, **(dict(by="month") if m[2] in ("month", "date") else {}))
        if m := PHOTOS.fullmatch(t):
            where = next((x for x in (m["in"], m["of"]) if x), None)
            here = where and where not in self.files.places
            if not here or window is not None and window.app.casefold() == "explorer.exe":
                return dict(do="sys", act="tidy", kind="photo", by="month", **{"in": "this" if here else where or "pictures"})
        if (m := KEEP_AS.fullmatch(t)) and not any(words.has_order(x) for x in re.split(r" (?:and(?: then)?|then) ", m[1] or m[2])[1:]):         # "... as work and lock the PC" is two things
            return dict(do="sys", act="layout", name=m[1] or m[2], to="save")
        if self.kept["layouts"] and (m := PUT_UP.fullmatch(t)) and (name := self.called(m[1])) and not ((his := getattr(self.host, "habits", None)) and his.quick(t)):     # a routine of that very name comes first
            return dict(do="sys", act="layout", name=name, to="use")
        if step := pulse.asked(t):
            return step
        for p, step in CERTAIN:
            if p.fullmatch(t):
                if step["act"] == "record" and not any(x[2].casefold() == self.obs[0] for x in self.windows()) and not ((far := getattr(self.host, "obs", None)) and far.known()):
                    return None                 # the brain can open OBS first
                return dict(step, do="sys")
        there = re.fullmatch(rf"(.+?) (?:of|on) ({monitors.NAME})", t)          # "... on the left half of my second screen"
        put_, there = (there[1], dict(screen=monitors.word(there[2]))) if there else (t, {})
        if m := SNAP.fullmatch(put_):
            what, to = (m[1], m[2]) if m[1] else ("it", m[3]) if m[3] else (m[5], "centre")
            app = self.named(what)
            if app is not None and (app or window) and not re.search(r"\b(?:screen|monitor)$", what):
                return dict(dict(do="sys", act="snap", to=to.removesuffix(" half")), **(dict(app=app) if app else {}), **there)
        if (m := SIDES.fullmatch(put_)) and m[2] != m[4]:
            two = [self.named(m[1]), self.named(m[3])]
            if None not in two and (window or all(two)):
                return dict(do="sys", act="arrange", apps=[x or "this" for x in (two if m[2] == "left" else two[::-1])], **there)
        if ("side by side" in put_ or "next to" in put_ or put_.startswith("split")) and (m := BESIDE.fullmatch(put_)):
            two = [self.named(x) for x in (m[1] or m[3], m[2] or m[4])]
            if None not in two and (window or all(two)):
                return dict(do="sys", act="arrange", apps=[x or "this" for x in two], **there)
        if there and re.fullmatch(r"(?:(?:take|grab|get|capture|make) (?:a |another )?)?screen ?(?:shot|grab)", put_):
            return dict(do="sys", act="shot", of=there["screen"])
        if m := TURN.fullmatch(t):
            app = re.sub(r"^(?:the|my) |(?:'s)? volume$", "", m[1] or m[4] or m[5] or m["app"])
            to = dict(up="louder", down="quieter").get(m[2] or m["way"]) or m[3] or reflex.number(m[6] or "")
            if to is not None and app in LOUD:
                return dict(do="sys", act="app", app=app.capitalize(), to=to)
        if m := USES.fullmatch(t):
            return dict(do="sys", act="pc", about={"processor": "cpu", "ram": "memory", "graphics card": "gpu", "graphics": "gpu"}.get(x := m[1] or m[2] or m[3], x))
        if (m := OUTPUT.fullmatch(t)) and not (NO_SPEAKER.fullmatch(to := m[1] or m[2]) or reflex.loudness(t) or reflex.number(to.removesuffix(" percent")) is not None):
            return dict(do="sys", act="output", to=to)
        if level := reflex.brightness(t):
            return dict(do="sys", **level)
        if (m := SETTING.fullmatch(t)) and (name := next((x for x in (m[2], m[2].removesuffix("s")) if x in PAGES), None)) and (m[1] or name in PLAIN):
            return dict(do="sys", act="settings", to=m[2])
        if t in ("open windows settings", "windows settings"):
            return dict(do="sys", act="settings", to="windows")
        if (m := SEEK.fullmatch(t)) and (m[2] and m[3] in ("recording", "screenshot", "download") or m[4] and (m[6] or m[2]) or m[5] and (m[6] or m[2]) or
                                         m[6] and m[3] in ("pdf", "document", "spreadsheet", "recording", "screenshot", "zip") and not re.match("play|show", m[1])):
            where = m[5] or ("downloads" if m[4] == "downloaded" or m[3] == "download" else "recordings" if m[4] == "recorded" and m[3] in ("video", "clip", "file") else None)
            step = dict(do="sys", act="find", kind=m[3], **({"in": where} if where and (where in self.files.places) else {}), **(dict(when=m[6]) if m[6] else {}))
            return dict(step, open=True) if m[1] in ("open", "play", "pull up", "bring up", "show me") and (m[2] or m[6]) else step
        if self.found and (m := AGAIN.fullmatch(t)):
            made = None if m[2] else self.newer()
            n = None if made and m["kind"] else self.which(m["kind"]) if m["kind"] else reflex.FIRSTS.get(m[2], 0)
            if n is not None and n < len(self.found) and time.time() - (made or [self.fresh])[0] < 45:
                how = "show" if m[4] or m[5] or t.startswith("show it in") else dict(play="open", show="open", unpack="unzip", extract="unzip").get(m[1], m[1])
                return dict(do="sys", act="file", n="it" if made else n + 1, how=how)
        if re.fullmatch(r"(?:cancel|abort|stop) (?:the )?(?:shut ?down|restart|reboot)", t):
            return dict(do="sys", act="power", to="cancel")
        return None
