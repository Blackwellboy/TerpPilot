"""Which program is behind a request that comes in through outside.py. Windows is asked; what the program calls itself decides nothing.

Every connection has a number at its other end, and Windows knows which process that is. Three kinds of process say little about whose work it is,
so it goes on from them: terppilot.py, curl and a command window only pass on, so whoever started them counts. Python, Node and the like
run anybody's code, so the script counts. And a command window with nobody behind it is let in only until it closes.
A program with a valid signature is known by its maker and its name, so it stays the same one after an update. Any other is known by its file as
it is now, and one that has changed is asked about again.

It is no wall. A program of the same user can do most things without TerpPilot, and one that wants to can work through a program that was let in.
"""
import ctypes as c
import hashlib
import re
import socket
import threading
from ctypes import wintypes as w
from pathlib import Path

import psutil

import words

OURS = Path(__file__).resolve().with_name("terppilot.py")
SHELLS = {"cmd", "powershell", "pwsh", "bash", "sh", "zsh", "conhost", "py", "uv", "uvx", "curl", "wget"}         # they do what somebody else says
RUNNERS = SHELLS | {"python", "pythonw", "node", "nodejs", "deno", "bun", "ruby", "perl", "php", "java", "javaw", "dotnet", "electron", "wscript", "cscript", "mshta", "rundll32"}      # they run anybody's code
ENDS = {"explorer", "windowsterminal", "openconsole", "svchost", "services", "sihost", "winlogon", "taskhostw"}        # Windows itself, or a window with commands in it: nobody in particular
u, k = c.WinDLL("iphlpapi"), c.WinDLL("kernel32", use_last_error=True)
v, t, crypt = c.WinDLL("version"), c.WinDLL("wintrust"), c.WinDLL("crypt32")
k.OpenProcess.restype = w.HANDLE
k.CloseHandle.argtypes = [w.HANDLE]
k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
k.GetProcessTimes.argtypes = [w.HANDLE] + [c.POINTER(c.c_ulonglong)] * 4
c.windll.ntdll.NtQueryInformationProcess.argtypes = [w.HANDLE, c.c_int, c.c_void_p, c.c_ulong, c.c_void_p]
t.WinVerifyTrust.argtypes, t.WinVerifyTrust.restype = [w.HWND, c.c_void_p, c.c_void_p], c.c_long
t.WTHelperProvDataFromStateData.argtypes, t.WTHelperProvDataFromStateData.restype = [w.HANDLE], c.c_void_p
t.WTHelperGetProvSignerFromChain.argtypes, t.WTHelperGetProvSignerFromChain.restype = [c.c_void_p, w.DWORD, w.BOOL, w.DWORD], c.c_void_p
t.WTHelperGetProvCertFromChain.argtypes, t.WTHelperGetProvCertFromChain.restype = [c.c_void_p, w.DWORD], c.c_void_p
crypt.CertGetNameStringW.argtypes = [c.c_void_p, w.DWORD, w.DWORD, c.c_void_p, w.LPWSTR, w.DWORD]


class Caller:
    """key: the same for the same program, and never for another. where: what he reads about it, all of it from Windows. lasting: can it be known again when it is started anew?"""

    def __init__(self, key, name, where="", lasting=True, signed=False):
        self.key, self.name, self.where, self.lasting, self.signed = key, name, where, lasting, signed


# ---- a process ----------------------------------------------------------------
class Row(c.Structure):
    _fields_ = [(n, w.DWORD) for n in ("state", "at", "port", "to", "far", "pid")]


def holder(port):
    """The process that listens at this port of this PC, whoever it belongs to."""
    size = w.DWORD(0)
    for _ in range(5):
        raw = c.create_string_buffer(size.value + 4)
        wrong = u.GetExtendedTcpTable(raw, c.byref(size), False, 2, 3, 0)       # IPv4, those that listen
        if not wrong:
            rows = (Row * w.DWORD.from_buffer(raw).value).from_buffer(raw, 4)
            return max(((r.at, r.pid) for r in rows if r.at in (0, socket.ntohl(0x7F000001)) and socket.ntohs(r.port & 0xFFFF) == port and r.pid), default=(0, None))[1]        # one for this very address gets what comes there, not one for all (0)
        if wrong != 122:
            break


def owner(port, ours):
    """The process at the other end of a connection to our port."""
    size = w.DWORD(0)
    for _ in range(5):                          # the list can grow between the two questions
        raw = c.create_string_buffer(size.value + 4)
        wrong = u.GetExtendedTcpTable(raw, c.byref(size), False, 2, 4, 0)       # IPv4, connections with their process
        if not wrong:
            here, real = socket.ntohl(0x7F000001), lambda p: socket.ntohs(p & 0xFFFF)
            rows = (Row * w.DWORD.from_buffer(raw).value).from_buffer(raw, 4)
            return next((r.pid for r in rows if r.at == r.to == here and real(r.port) == port and real(r.far) == ours and r.pid), None)
        if wrong != 122:
            break


class Process:
    """What Windows says about one: its file as it is called now, when it began, and who started it."""

    def __init__(self, pid):
        self.pid, self.path, self.began, self.parent = pid, "", 0, 0
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return
        try:
            name, n, at, basic = c.create_unicode_buffer(32768), w.DWORD(32768), [c.c_ulonglong() for _ in range(4)], (c.c_void_p * 6)()
            if k.QueryFullProcessImageNameW(h, 0, name, c.byref(n)):       # psutil gives the name from the start, also when another file has it by now
                self.path = name.value
            if k.GetProcessTimes(h, *map(c.byref, at)):
                self.began = at[0].value
            if not c.windll.ntdll.NtQueryInformationProcess(h, 0, basic, c.sizeof(basic), None):
                self.parent = basic[5] or 0
        finally:
            k.CloseHandle(h)

    stem = property(lambda self: re.sub(r"[\d.]+$", "", Path(self.path).stem.casefold()))

    def above(self):
        """Who started it, if that one is still there. A number that was given to a later process is not it."""
        p = Process(self.parent) if self.parent else None
        return p if p and p.path and self.began and 0 < p.began <= self.began else None

    def script(self):
        """The file that it runs, with what stands before it, or all it was told when that is no file."""
        try:
            p = psutil.Process(self.pid)
            said, at = p.cmdline()[1:], Path(p.cwd())
        except (psutil.Error, OSError):
            return None, []
        for i, x in enumerate(said):
            try:
                if (at / x).is_file():
                    return (at / x).resolve(), said[:i]
            except (OSError, ValueError):       # a text that can be no file's name
                pass
        return None, said


# ---- a file ---------------------------------------------------------------------
def told(path):
    """What the file says it is: its product's name, and the name it was made with."""
    n = v.GetFileVersionInfoSizeW(path, None)
    raw, at, size = c.create_string_buffer(n), c.c_void_p(), w.UINT()
    if not n or not v.GetFileVersionInfoW(path, 0, n, raw):
        return "", ""
    langs = ["040904b0", "040904e4"]
    if v.VerQueryValueW(raw, "\\VarFileInfo\\Translation", c.byref(at), c.byref(size)) and size.value >= 4:
        a, b = (w.WORD * 2).from_address(at.value)
        langs.insert(0, f"{a:04x}{b:04x}")

    def says(what):
        for x in langs:
            if v.VerQueryValueW(raw, f"\\StringFileInfo\\{x}\\{what}", c.byref(at), c.byref(size)) and size.value:
                return c.wstring_at(at.value).strip()
        return ""
    return says("ProductName"), says("OriginalFilename")


class What(c.Structure):
    _fields_ = [("size", w.DWORD), ("path", w.LPCWSTR), ("file", w.HANDLE), ("subject", c.c_void_p)]


class Trust(c.Structure):
    _fields_ = [("size", w.DWORD), ("policy", c.c_void_p), ("client", c.c_void_p), ("ui", w.DWORD), ("revoked", w.DWORD), ("kind", w.DWORD), ("what", c.POINTER(What)), ("do", w.DWORD),
                ("state", w.HANDLE), ("url", w.LPCWSTR), ("flags", w.DWORD), ("context", w.DWORD), ("settings", c.c_void_p)]


def maker(path):
    """Who signed this file, if the signature is good and Windows trusts whoever vouches for that name. Nothing is asked over the internet."""
    what = What(c.sizeof(What), path, None, None)
    d = Trust(size=c.sizeof(Trust), ui=2, kind=1, what=c.pointer(what), do=1, flags=0x1010)
    check = (c.c_ubyte * 16).from_buffer_copy(bytes.fromhex("6bc5aa0044cdd0118cc200c04fc295ee"))        # WINTRUST_ACTION_GENERIC_VERIFY_V2
    try:
        if t.WinVerifyTrust(None, check, c.byref(d)):
            return ""
        s = t.WTHelperGetProvSignerFromChain(t.WTHelperProvDataFromStateData(d.state), 0, False, 0)
        cert = s and t.WTHelperGetProvCertFromChain(s, 0)
        name = c.create_unicode_buffer(300)
        if cert:
            crypt.CertGetNameStringW(c.c_void_p.from_address(cert + 8).value, 3, 0, c.c_char_p(b"2.5.4.10"), name, 300)        # its organisation
        return name.value.strip()
    finally:
        d.do = 2
        t.WinVerifyTrust(None, check, c.byref(d))


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def short(path):
    """A file's name, never without its ending: a program that only calls its file Claude Code is still Claude Code.exe."""
    p = Path(path)
    end = p.suffix[:6] or " file"
    return (p.stem if len(p.stem + end) <= 24 else p.stem[:22 - len(end)] + "..") + end


# ---- whose request it is ---------------------------------------------------------
KNOWN, LOCK = {}, threading.Lock()


def of(pid):
    """The program that this process works for."""
    p = Process(pid)
    if not p.path:
        return None
    with LOCK:
        if (pid, p.began) not in KNOWN:
            if len(KNOWN) > 200:
                KNOWN.clear()
            KNOWN[pid, p.began] = find(p)
        return KNOWN[pid, p.began]


def find(p):
    q = p
    while q and q.stem in ("python", "pythonw"):
        file, before = q.script()
        if {"-c", "-m"} & set(before) or not file or file != OURS and (file.name != OURS.name or digest(file) != digest(OURS)):       # then that is what it runs. A copy of terppilot.py only passes on as well
            break
        last, q = q, q.above()
    if q is p and p.stem not in SHELLS:
        return about(p)
    if q is None or q.stem in ENDS:
        return Caller(f"only {last.pid} {last.began}", "Another program", "Whoever started terppilot.py has ended, so Windows cannot say who it was", False)
    r = q
    while r and r.stem in SHELLS:               # a command window: started by a program, or by him
        r = r.above()
    return about(q if r is None or r.stem in ENDS else r)


def about(p):
    try:
        with open(p.path, "rb"):                # held open it cannot be renamed, so the file that is looked at is the one that runs
            if Process(p.pid).path != p.path:
                return None
            product, first = told(p.path)
            if not {p.stem, re.sub(r"[\d.]*(?:\.\w+)?$", "", first.casefold()), product.casefold().split(".")[0]} & RUNNERS:
                by = maker(p.path)
                name = words.plain(product).strip()
                name = Path(p.path).stem.capitalize() if not name or "Operating System" in name else name       # all of Windows has that one name
                return Caller(f"signed|{by}|{name}|{first.casefold()}", name, f"Signed by {by}\n{p.path}", signed=True) if by else \
                    Caller(f"file|{p.path}|{digest(p.path)}", short(p.path), f"It carries no maker's signature\n{p.path}")
            file, before = p.script()
            if file:
                return Caller("|".join(["script", p.path, *before, str(file), digest(file)]), short(file), f"A script, run by {Path(p.path).name}\n{file}")
    except OSError:                             # not for us to read
        pass
    return Caller(f"only {p.pid} {p.began}", short(p.path), f"{p.path}", False)


def behind(port, ours):
    """Who is at the other end of this connection. None: Windows does not say, so nobody is let in."""
    pid = owner(port, ours)
    return of(pid) if pid else None
