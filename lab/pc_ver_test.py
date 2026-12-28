"""Windows versions and editions that are not the one this was made on: Windows 10, the first and the newest builds, LTSC and Server, a language without text recognition.

    python lab/pc_ver_test.py          what can be held against stand-ins. Changes nothing on this PC
"""
from here import LAB, ROOT, SCRATCH
import os, sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def tried(f):
    """What it gives, or what went wrong."""
    try: return f()
    except Exception as e: return repr(e)


class Registry:
    """Windows' registry as another PC has it: {(key, value): what stands there}. Every key can be opened that has a value."""
    HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE = "HKCU", "HKLM"
    def __init__(self, rows): self.rows = rows
    def OpenKey(self, root, path, *_):
        if not any(key == path for key, _ in self.rows): raise FileNotFoundError(2, "no such key")
        return Key(path)
    def QueryValueEx(self, key, name):
        if (key.path, name) not in self.rows: raise FileNotFoundError(2, "no such value")
        return self.rows[key.path, name], 3


class Key:
    def __init__(self, path): self.path = path
    def __enter__(self): return self
    def __exit__(self, *_): pass


def desktops():
    import ctypes, system
    n = ctypes.c_ulong(); ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(n))
    top = r"Software\Microsoft\Windows\CurrentVersion\Explorer"
    a, b, own, was = b"a" * 16, b"b" * 16, rf"{top}\SessionInfo\{n.value}\VirtualDesktops", system.winreg
    def seen(rows): system.winreg = Registry(rows); return tried(system.System.spaces)
    try:
        for name, rows, want in (("Windows 11 with two virtual desktops, the second one showing", {(system.SPACES, "VirtualDesktopIDs"): a + b, (system.SPACES, "CurrentVirtualDesktop"): b}, (1, 2)),
                                 ("Windows 10 says elsewhere which one is showing", {(system.SPACES, "VirtualDesktopIDs"): a + b, (own, "CurrentVirtualDesktop"): b}, (1, 2)),
                                 ("a Windows that never had a second desktop has one", {(top, "x"): 1}, (0, 1)),
                                 ("and one whose list is empty as well", {(system.SPACES, "VirtualDesktopIDs"): None}, (0, 1))):
            got = seen(rows); check(name, got == want, got)
        system.winreg, pressed = Registry({(top, "x"): 1}), []
        def keys(*codes): pressed.append(codes); system.winreg = Registry({(system.SPACES, "VirtualDesktopIDs"): a + b, (own, "CurrentVirtualDesktop"): b})
        me, note, system.undo.note = Fake(spaces=system.System.spaces, keys=keys, host=None), system.undo.note, lambda *a, **k: None
        try: got = tried(lambda: system.System.do_space(me, dict(to="new"), None))
        finally: system.undo.note = note
        check("\"new desktop\" works on a Windows 10 that never had one", got is None and pressed == [(0x5B, 0x11, 0x44)], (got, pressed))
    finally: system.winreg = was


def shell():
    """The search of Windows 10 and the quick settings of 24H2 are no window he works in."""
    import desktop
    row = lambda id, app, title: dict(window_id=id, pid=id, app_name=app, title=title, is_on_screen=True, minimized=False, bounds=dict(width=700, height=600), z_index=100 - id)
    every = [row(1, "SearchApp.exe", "Search"), row(2, "ShellHost.exe", "Quick settings"), row(3, "SearchHost.exe", "Search"), row(4, "notepad.exe", "letter.txt - Notepad")]
    watch, desktop.Desktop.watch = desktop.Desktop.watch, lambda self: None
    try:
        d = desktop.Desktop(Fake(call=lambda *a, **k: dict(ok=True, data=dict(windows=every)))); d.front = 1
        got = [x["app_name"] for x in d.windows()]
    finally: desktop.Desktop.watch = watch
    check("Windows' own search and quick settings are not taken for his window", got == ["notepad.exe"], got)


def report():
    import doctor
    at, was, screens = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", sys.modules["winreg"], doctor.screens
    doctor.screens = lambda: ""
    try:
        for name, has, want in (("Windows 10 2004, which has no DisplayVersion", dict(UBR=1415, EditionID="CoreN", ReleaseId="2004"), " 2004 CoreN, build "), ("Windows 11 25H2", dict(UBR=1415, EditionID="Professional", ReleaseId="2009", DisplayVersion="25H2"), " 25H2 Professional, build ")):
            sys.modules["winreg"] = Registry({(at, k): v for k, v in has.items()})
            got = tried(lambda: doctor.this_pc()[1])
            check(f"the report for help names {name}", want in got and got.endswith(".1415"), got)
    finally: sys.modules["winreg"], doctor.screens = was, screens


def store():
    import programs
    was, path, home = programs.WINGET, os.environ.get("PATH", ""), os.environ.get("LOCALAPPDATA", "")
    programs.WINGET, os.environ["PATH"], os.environ["LOCALAPPDATA"] = None, "", r"C:\nothing here"
    try: got = tried(programs.winget)
    finally: programs.WINGET, os.environ["PATH"], os.environ["LOCALAPPDATA"] = was, path, home
    check("without the Store it says where else winget comes from", "github.com/microsoft/winget-cli" in str(got), got)


for part in (desktops, shell, report, store): part()
print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(1 if bad else 0)
