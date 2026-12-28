"""What fills the disk, what he has twice, and what starts with Windows. Numbers first, then a plan that waits for his yes.

Looking changes nothing. What goes, goes to the Recycle Bin and comes back with "undo". What starts with Windows is switched off the way
the Task Manager does it, so the program stays as it is and Windows shows the same switch in its own settings.
"""
import collections
import contextlib
import ctypes as c
import hashlib
import heapq
import itertools
import os
import re
import shutil
import struct
import threading
import time
import winreg
from ctypes import wintypes as w
from pathlib import Path

import system
import tidy
import undo
from pilot import No, Unsure
from pc import Trouble, news
from system import listed, size

k = c.WinDLL("kernel32", use_last_error=True)
k.CreateFileW.argtypes, k.CreateFileW.restype = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p], c.c_void_p
k.GetFileInformationByHandleEx.argtypes, k.CloseHandle.argtypes = [c.c_void_p, c.c_int, c.c_void_p, w.DWORD], [c.c_void_p]
k.QueryFullProcessImageNameW.argtypes, k.OpenProcess.restype = [c.c_void_p, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)], c.c_void_p
LINKS = 0xA0000003, 0xA000000C                  # a folder that is really somewhere else


# ---- what fills a disk ----------------------------------------------------------
ENTRY = struct.Struct("<I44xqIII28xQ")          # one line of a folder as Windows gives it: next, bytes on the disk, attributes, length of the name, kind of link, number of the file
LATE = {"node_modules", "site-packages", "__pycache__", ".git", ".venv", "venv", "winsxs", "servicing", "driverstore", "assembly"}      # very many small files: these come last
BIG, DEEP = 50 << 20, 7
HOLDERS = {"users", "appdata", "local", "roaming", "locallow", "programs", "packages", "program files", "program files (x86)", "programdata", "steamapps", "common"}      # their names say nothing, what is in them does
KNOWN = {"windows": "Windows itself", "windows.old": "the Windows from before the last big update", "$recycle.bin": "the Recycle Bin", "pagefile.sys": "Windows' own memory file", "hiberfil.sys": "the file Windows needs for sleep"}
HIS = set().union(*system.KINDS.values()) | {"iso"}         # endings of files somebody made or fetched, not parts of a program


def rows(folder, room):
    """What is in a folder: [(name, bytes on the disk, number of the file, is it a folder)]. A name costs time, so only a folder or a big file has one.
    None when Windows does not let us look. Real bytes: a file that is only in the cloud takes none, and a half empty disk image only what is in it."""
    h = k.CreateFileW("\\\\?\\" + folder, 1, 7, None, 3, 0x02000000, None)
    if h in (None, c.c_void_p(-1).value):
        return None
    out = []
    try:
        while k.GetFileInformationByHandleEx(h, 10, room, len(room)):
            at = 0
            while True:
                after, n, kind, long, link, id = ENTRY.unpack_from(room, at)
                if kind & 16:
                    name = room[at + 104:at + 104 + long].decode("utf-16-le", "replace")
                    if name not in (".", "..") and not (kind & 0x400 and link in LINKS):
                        out.append((name, 0, 0, True))
                else:
                    out.append((room[at + 104:at + 104 + long].decode("utf-16-le", "replace") if n >= BIG else "", n, id, False))
                if not after:
                    break
                at += after
        if c.get_last_error() == 18:            # no more files
            return out
    finally:
        k.CloseHandle(h)
    try:                                        # a stick or a disk that does not number its files
        every = [(e, e.stat(follow_symlinks=False)) for e in os.scandir(folder)]
        return [(e.name, 0 if e.is_dir() else s.st_size, 0, e.is_dir()) for e, s in every if s.st_reparse_tag not in LINKS]
    except OSError:
        return None


class Node:
    __slots__ = "name", "up", "deep", "size", "seen", "kids"

    def __init__(self, name, up=None):
        self.name, self.up, self.deep, self.size, self.seen, self.kids = name, up, up.deep + 1 if up else 0, 0, 0, []          # seen: how many folders in it were read

    def path(self):
        return os.path.join(self.up.path(), self.name) if self.up else self.name


class Count:
    """Adds up a folder or a whole drive, on threads of its own. It can be asked how far it is at any moment."""

    def __init__(self, root, hands=4):
        self.root, self.at, self.halt, self.calm = Node(root), time.time(), False, False
        self.todo, self.ids, self.big, self.busy, self.lock = [(0, root, self.root)], set(), [], 0, threading.Lock()
        self.threads = [threading.Thread(target=self.work, args=(i,), daemon=True) for i in range(hands)]
        for t in self.threads:
            t.start()

    def work(self, number):
        room, since = c.create_string_buffer(1 << 16), time.perf_counter()
        while not self.halt:
            if self.calm:                       # he has his answer: two of us go on, with pauses
                if number > 1:
                    return
                if time.perf_counter() - since > .02:
                    time.sleep(.01)
                    since = time.perf_counter()
            with self.lock:
                job = heapq.heappop(self.todo) if self.todo else None
                self.busy += bool(job)
                if not job and not self.busy:
                    return
            if not job:
                time.sleep(.002)                # another one is still reading, and may bring more
                continue
            try:
                self.read(*job[1:], room)
            finally:
                with self.lock:
                    self.busy -= 1

    def read(self, path, node, room):
        found, total, folders = rows(path, room) or (), 0, []
        protected = None
        for name, n, id, folder in found:
            if folder:
                folders.append(name)
                continue
            if id and n >= 1 << 16:             # one file under two names takes its space once
                if id in self.ids:
                    continue
                self.ids.add(id)
            total += n
            if n >= BIG and self.his(big := os.path.join(path, name)):
                # Check once per folder before it can crowd out personal files.
                # A file directly on a drive can still be his.
                if protected is None:
                    protected = os.path.dirname(path) != path and tidy.windows_own(path)
                if protected:
                    continue
                with self.lock:
                    heapq.heappush(self.big, (n, big))
                    len(self.big) > 300 and heapq.heappop(self.big)
        late = os.path.basename(path).casefold() in LATE
        with self.lock:
            up = node
            while up:
                up.size += total
                up.seen += 1
                up = up.up
            # The next one is where a folder has held the most so far, so that a very full disk is explained early and a million small files come last
            near = node.up or node
            hope = 0 if late else -(near.size + (64 << 20)) / near.seen
            for name in folders:
                kid = node
                if node.deep < DEEP and not late:           # further down it counts for the folder above, or a big disk would fill the memory with names
                    kid = Node(name, node)
                    node.kids.append(kid)
                heapq.heappush(self.todo, (hope, os.path.join(path, name), kid))

    def done(self):
        return not any(t.is_alive() for t in self.threads)

    def wait(self, seconds):
        end = time.perf_counter() + seconds
        for t in self.threads:
            t.join(max(0, end - time.perf_counter()))
        if self.done() and self.ids:            # what is left is asked about again for a while, and small folders are never told
            self.ids, todo = set(), [self.root]
            while todo:
                node = todo.pop()
                node.kids = [x for x in node.kids if x.size > self.root.size / 1000]
                todo += node.kids
        return self.done()

    def top(self, most=5):
        """The folders that explain the most, the biggest first: not "Users", but the ones in there that he knows by name."""
        home = os.path.normcase(Path.home())
        with self.lock:
            heap, out = [(-self.root.size, 0, self.root)], []
            while heap and len(out) < most:
                n, _, node = heapq.heappop(heap)
                name = node.name.casefold()     # further into a folder that is nearly all one other folder, but never into Windows
                if node.kids and name not in KNOWN and (not node.up or name in HOLDERS or os.path.normcase(node.path()) == home or max(x.size for x in node.kids) > .8 * node.size):
                    for x in node.kids:
                        x.size and heapq.heappush(heap, (-x.size, id(x), x))
                elif node.up:
                    out.append((node.path(), -n))
        return out

    @staticmethod
    def his(path):
        """Can it be a file of his, by its name and place? Asked before one is kept, or the many big ones of a game would push his out."""
        return os.path.splitext(path)[1][1:].casefold() in HIS and not re.search(r"\\(?:appdata|\$recycle\.bin|steamapps)\\", path, re.I)

    def files(self, most=8):
        """His biggest files, [(bytes, path)]. What belongs to Windows or a program is none of them."""
        with self.lock:
            every = sorted(self.big, reverse=True)
        return list(itertools.islice((x for x in every if not tidy.windows_own(x[1]) and os.path.exists(x[1])), most))


def called(path, home=None):
    """A folder as one would say it: "Downloads", "Captures in Videos", "the data of Docker"."""
    p, home = Path(path), Path(home or Path.home())
    if name := KNOWN.get(p.name.casefold()):
        return name
    parts = p.relative_to(home).parts if p.is_relative_to(home) else p.parts[1:]
    if len(parts) > 2 and parts[0].casefold() == "appdata":
        inside = parts[2].casefold()
        if inside == "temp":
            return "temporary files"
        return "the data of " + (store(parts[3]) if inside == "packages" and len(parts) > 3 else parts[3] if inside == "programs" and len(parts) > 3 else parts[2])
    return f"{parts[-1]} in {parts[-2]}" if len(parts) > 1 else parts[0] if parts else str(p)


def store(package):
    """SpotifyAB.SpotifyMusic_zpdnekdrzrea0 is Spotify Music."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", package.split("_")[0].split(".")[-1]) or package


class Bin(c.Structure):
    _fields_ = [("size", w.DWORD), ("bytes", c.c_int64), ("things", c.c_int64)]


def in_bin(root):
    b = Bin(c.sizeof(Bin))
    return b.bytes if c.WinDLL("shell32").SHQueryRecycleBinW(w.LPCWSTR(root), c.byref(b)) == 0 else 0


# ---- what he has twice ------------------------------------------------------------
SPARE = re.compile(r"back[ _-]?ups?\b|sicherung|sauvegarde|respaldo|copia de seguridad", re.I)         # there a second one is the point of it
COPY = re.compile(r"(?: ?\(\d{1,3}\)| - (?:copy|kopie|copie|copia|cópia)(?: \(\d+\))?)$", re.I)


class Twins:
    """Files that are the same to the last byte. The size first, then the beginning and the end, then all of it, so that most files are never read."""

    ENDS = 1 << 17                              # up to this size the beginning and the end are all of it

    def __init__(self):
        self.known, self.halt = {}, False       # known: what was read already, so that a second try goes on where the first one ended

    def files(self, roots, ends):
        """[(path, bytes, made)] without projects, programs and backups: there a second one has its reason."""
        out, seen, todo, now = [], set(), collections.deque((str(r), True) for r in roots), time.time()
        while todo and not self.halt:
            d, top = todo.popleft()
            if os.path.normcase(d) in seen:
                continue
            seen.add(os.path.normcase(d))
            every = system.Files.scan(d)
            names, exts = {r[0].casefold() for r in every}, {r[1] for r in every}
            if os.path.exists(os.path.join(d, ".git")) or not top and (names & tidy.PROJECT or {"exe", "dll"} <= exts):
                continue
            for name, ext, n, made, changed in every:
                if system.Files.inside(name, ext):
                    SPARE.search(name) or name.casefold().endswith(".lrdata") or todo.append((os.path.join(d, name), False))
                elif n and ext in ends and now - max(made, changed) > 120:             # not one that is still arriving
                    out.append((os.path.join(d, name), n, min(made, changed)))
        return out

    def mark(self, path, whole):
        """A number that only the same content has. whole: from all of it, else from its beginning and end."""
        s = os.stat(path)
        key = path, s.st_size, s.st_mtime_ns, s.st_dev, s.st_ino, whole
        if key not in self.known:
            if whole or s.st_size <= self.ENDS:
                self.known[key] = undo.file_digest(path, lambda: self.halt)
            else:
                h = hashlib.sha256()
                with open(path, "rb") as f:
                    h.update(f.read(1 << 16))
                    f.seek(max(0, s.st_size - (1 << 16)))
                    h.update(f.read(1 << 16))
                self.known[key] = h.digest()
        return self.known[key]

    def current(self, path):
        """A decision to recycle needs a new read, even after a scan with a cache hit."""
        before = tidy.file_mark(path)
        if before and not self.halt:
            try:
                digest = undo.file_digest(path, lambda: self.halt)
                if before == tidy.file_mark(path):
                    return before, digest
            except OSError:
                pass

    def same(self, a, b):
        """Both still match the bytes that earned them a place on the card."""
        left, right = tidy.file_mark(a), tidy.file_mark(b)
        if not left or not right:
            return False
        expected = self.known.get((a, *left, left[0] > self.ENDS))
        return (expected is not None and expected == self.known.get((b, *right, right[0] > self.ENDS))
                and self.current(a) == (left, expected) and self.current(b) == (right, expected)
                and left == tidy.file_mark(a) and not self.halt)

    def split(self, group, whole):
        out = collections.defaultdict(list)
        for x in group:
            with contextlib.suppress(OSError):          # open somewhere, or gone by now
                out[self.mark(x[0], whole)].append(x)
        return [g for g in out.values() if len(g) > 1]

    def find(self, files, seconds=45):
        """([[the one that stays, its copies ...]], how many sizes there was no time for). The most space first. The same file on another drive is a backup, and stays."""
        end, sizes, out = time.perf_counter() + seconds, collections.defaultdict(list), []
        for x in files:
            sizes[os.path.splitdrive(x[0])[0], x[1]].append(x)
        todo = sorted((g for g in sizes.values() if len(g) > 1), key=lambda g: -g[0][1] * (len(g) - 1))
        for i, group in enumerate(todo):
            if self.halt or time.perf_counter() > end:
                return out, len(todo) - i
            here = {}
            for x in group:                     # one file under two names takes no space twice, and one in the cloud would have to be fetched first
                with contextlib.suppress(OSError):
                    s = os.stat(x[0])           # one file reached by two ways, through a folder that is moved elsewhere, is no copy: gone is gone
                    s.st_file_attributes & 0x401000 or s.st_nlink > 1 or here.setdefault((s.st_dev, s.st_ino) if s.st_ino else os.path.realpath(x[0]), x)
            for g in self.split(here.values(), False):
                out += [sorted(same, key=self.stays) for same in (self.split(g, True) if g[0][1] > self.ENDS else [g])]
        return out, 0

    @staticmethod
    def stays(x):
        """The one to keep comes first: not "photo (1)", not the one in Downloads, then the oldest."""
        path, _, made = x
        return bool(COPY.search(os.path.splitext(os.path.basename(path))[0])), "\\downloads\\" in path.casefold(), made, len(path), path


# ---- what starts with Windows -------------------------------------------------------
RUN, SWITCH = r"Software\Microsoft\Windows\CurrentVersion\Run", r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved" + "\\"
STORE = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData"
START = r"Microsoft\Windows\Start Menu\Programs\Startup"
HOSTS = {"cmd.exe", "powershell.exe", "pwsh.exe", "python.exe", "pythonw.exe", "wscript.exe", "cscript.exe", "rundll32.exe", "node.exe", "explorer.exe", "java.exe", "javaw.exe", "conhost.exe", "mshta.exe"}      # these run something else, so neither their name nor their memory says anything


class Startup:
    """The list of the Task Manager: programs in the registry, in the Startup folders and from the Store, and whether each is switched on."""

    def __init__(self, user=winreg.HKEY_CURRENT_USER, machine=winreg.HKEY_LOCAL_MACHINE, folders=None):
        self.user, self.machine = user, machine
        self.folders = folders or (os.path.join(os.environ.get("APPDATA", ""), START), os.path.join(os.environ.get("ProgramData", ""), START))

    @staticmethod
    def values(root, key):
        try:
            with winreg.OpenKey(root, key) as x:
                return [winreg.EnumValue(x, i)[:2] for i in range(winreg.QueryInfoKey(x)[1])]
        except OSError:
            return []

    @staticmethod
    def keys(root, key):
        try:
            with winreg.OpenKey(root, key) as x:
                return [winreg.EnumKey(x, i) for i in range(winreg.QueryInfoKey(x)[0])]
        except OSError:
            return []

    def items(self):
        """[dict(name, key: its name in the list, root and list: where its switch is, exe, on, no: why we cannot switch it)]"""
        out, all_ = [], "it is set up for everybody here, which takes an administrator"
        for root, key, where in ((self.user, RUN, "Run"), (self.machine, RUN, "Run"), (self.machine, RUN.replace("Software", r"Software\WOW6432Node", 1), "Run32")):
            out += [dict(key=name, root=root, list=where, exe=target(str(cmd)), no=all_ * (root == self.machine)) for name, cmd in self.values(root, key) if name and str(cmd).strip()]
        for root, folder in zip((self.user, self.machine), self.folders):
            with contextlib.suppress(OSError):
                out += [dict(key=e.name, root=root, list="StartupFolder", exe=(tidy.Used.leads(e.path) or "") if e.name.casefold().endswith(".lnk") else e.path, no=all_ * (root == self.machine))
                        for e in os.scandir(folder) if e.is_file() and e.name.casefold() != "desktop.ini"]
        for x in out:
            x["name"], x["on"] = title(x), not (self.read(x) or b"\2")[0] & 1
        for package in self.keys(self.user, STORE):
            for task in self.keys(self.user, f"{STORE}\\{package}"):
                state = dict(self.values(self.user, f"{STORE}\\{package}\\{task}")).get("State")
                if isinstance(state, int):
                    out.append(dict(key=package, root=self.user, list="", exe="", name=store(package), on=state in (2, 4), no="it comes from the Microsoft Store"))
        same = collections.Counter(x["name"].casefold() for x in out)
        for x in out:
            if same[x["name"].casefold()] > 1:              # two that call themselves the same: then he has to hear which is which
                x["name"] += f" ({x['key']})"
        return out

    def read(self, x):
        """The switch as it stands in the registry. Nothing there means on."""
        return next((v for name, v in self.values(x["root"], SWITCH + x["list"]) if name == x["key"] and isinstance(v, bytes)), b"")

    def write(self, x, value):
        """Gives whether the list was there before. One that we made goes again with the last switch in it."""
        there = x["list"] in self.keys(x["root"], SWITCH[:-1])
        with winreg.CreateKeyEx(x["root"], SWITCH + x["list"], 0, winreg.KEY_ALL_ACCESS) as key:
            if value:
                winreg.SetValueEx(key, x["key"], 0, winreg.REG_BINARY, value)
            else:
                with contextlib.suppress(FileNotFoundError):
                    winreg.DeleteValue(key, x["key"])
        if self.read(x) != value:
            raise Trouble(f"Windows did not keep the switch for {x['name']}")
        return there

    def drop(self, x):
        if not self.values(x["root"], SWITCH + x["list"]):
            with contextlib.suppress(OSError):
                winreg.DeleteKey(x["root"], SWITCH + x["list"])


def target(cmd):
    """The program a command line starts. Discord and the like start a small updater, whose line says what comes after it."""
    cmd = os.path.expandvars(cmd).strip()
    m = re.match(r'"([^"]+)"|(.+?\.(?:exe|cmd|bat|com|vbs|js|ps1))(?=\s|$)|(\S+)', cmd, re.I)
    exe = (m[1] or m[2] or m[3]) if m else ""
    m = re.search(r'--processStart(?:=|\s+)"?([^"\s]+)', cmd, re.I)
    return os.path.join(os.path.dirname(exe), m[1]) if m else exe


def title(x):
    """What he would call it. The list has names like com.squirrel.Discord.Discord."""
    plain = re.sub(r"\.(?:lnk|exe|url|cmd|bat|vbs)$", "", x["key"], flags=re.I)
    if os.path.basename(x["exe"]).casefold() not in HOSTS and x["list"] != "StartupFolder":
        with contextlib.suppress(Exception):    # no such file, or it says nothing about itself
            import win32api
            a, b = win32api.GetFileVersionInfo(x["exe"], r"\VarFileInfo\Translation")[0]
            for field in ("ProductName", "FileDescription"):
                name = re.sub("[®™]", "", win32api.GetFileVersionInfo(x["exe"], rf"\StringFileInfo\{a:04x}{b:04x}\{field}") or "").strip()
                if name and len(name) < 40 and "operating system" not in name.casefold():
                    return name
    return re.sub(r"^(?:com\.squirrel|electron\.app)\.(?:.*\.)?|_[0-9A-Fa-f]{16,}$", "", plain) or plain


def held(items):
    """How much memory each one holds now, with everything that runs from its own folder: {place in the list: bytes}."""
    shared = {os.path.normcase(os.environ.get(x, "")) for x in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "APPDATA", "USERPROFILE")}
    shared |= {os.path.join(x, "system32") for x in shared}
    want, out, name = [], collections.Counter(), c.create_unicode_buffer(1000)
    for i, x in enumerate(items):
        exe = os.path.normcase(x["exe"])
        if os.path.isabs(exe) and os.path.basename(exe) not in HOSTS:
            want.append((i, exe, "" if os.path.dirname(exe) in shared else os.path.dirname(exe) + "\\"))
    for pid, _, _, own, _ in system.procs() if want else ():
        if pid and (h := k.OpenProcess(0x1000, False, pid)):
            n = w.DWORD(1000)
            path = os.path.normcase(name.value) if k.QueryFullProcessImageNameW(h, 0, name, c.byref(n)) else ""
            k.CloseHandle(h)
            for i, exe, folder in want:
                if path == exe or folder and path.startswith(folder):
                    out[i] += own
    return out


# ---- the add-on -------------------------------------------------------------------
PC = r"(?:pc|computer|laptop|machine)"
DISK = r"(?:(?:hard )?(?:disk|drive)|hard ?drive|ssd)"
IN = r"(?: (?:in|on) (?:my |the )?(downloads|documents|desktop|pictures|videos|music|[c-z] drive)(?: folder)?)?"
HERE = rf"(?: (?:in|on) (?:my |the |this )?(?:{PC}|{DISK}))?"
FULL = [re.compile(p) for p in (
    rf"(?:my |the )(?:([c-z] drive)|{DISK}(?: space)?|storage|{PC})(?:'s| is) (?:almost |nearly |completely |totally |so )?full(?: again)?", rf"(?:i(?:'m| am)|we(?:'re| are)|my {PC} is) (?:almost |nearly )?(?:running )?(?:out of|low on) (?:disk |hard drive |storage )?(?:space|storage)()",
    rf"what(?:'s| is) (?:eating|filling|using|hogging|taking|clogging)(?: up)?(?: (?:all(?: of)?|most of|so much of))? (?:my |the )(?:{DISK}(?: space)?|storage(?: space)?|disk space|space)(?: up)?{IN}{HERE}",
    rf"what(?:'s| is) (?:taking|using|eating)(?: up)? (?:so much |all the |the most |all that )?(?:disk |storage )?(?:space|storage){IN}{HERE}",
    rf"what (?:takes|uses|needs)(?: up)? (?:the most|so much|most of my|all my) (?:disk |storage )?(?:space|storage){IN}{HERE}", rf"where (?:did|has|is) all (?:of )?my (?:disk |free )?(?:space|storage)(?: (?:go|gone|going))?(){HERE}",
    rf"(?:what are |show me |find )?(?:the |my )?(?:biggest|largest) (?:files|folders)(?: and (?:files|folders))?(?: (?:do i have|i have))?{IN}{HERE}")]
FREE = re.compile(rf"(?:free|clear)(?: me)? up (?:some |more |some more |a bit of )?(?:disk |hard drive |storage )?(?:space|storage){HERE}|(?:clean|clear) (?:up )?(?:my |the ){DISK}(?: up)?|make (?:some )?(?:more )?(?:disk )?(?:space|room) on (?:my |the )(?:{PC}|{DISK})")
THING = r"(picture|photo|image|screenshot|video|file|document|pdf|download)s?"
TWICE = [re.compile(p) for p in (
    rf"(?:(?:find|show me|look for|search for|check for|list|delete|remove|get rid of|throw (?:out|away)|clean(?: up| out)?|clear(?: out)?)(?: all)?(?: of)?(?: (?:the|my|any))?|do i have(?: any)?|are there(?: any)?) duplicated? {THING}{IN}{HERE}",
    rf"(?:which|what) {THING} do i have (?:twice|more than once|two of){IN}{HERE}", rf"do i have (?:any )?{THING} (?:twice|more than once){IN}{HERE}", rf"(?:find|delete|remove|get rid of|show me)(?: (?:the|my|any|all))* (?:copies|duplicates) of (?:my |the )?{THING}{IN}{HERE}")]
BOOT = r"(?:start(?:ing|s)?(?: ?up)?|boot(?:ing|s)?(?: up)?|turn on|come on)"
WITH = rf"(?:with windows|(?:at|on) (?:startup|start up|boot|login)|when (?:i (?:turn on|start|boot)(?: up)? (?:my |the )?{PC}|i turn (?:my|the) {PC} on|windows starts|(?:my|the) {PC} starts)|when i log ?in)"
SLOW = [re.compile(p) for p in (
    rf"what(?:'s| is)? (?:slows|slowing|makes|making|holds|holding)(?: down| up)? (?:my |the )?(?:{PC} |windows )?{BOOT}(?: (?:up|down|time|so slow|slow))*", rf"why (?:does|is) (?:my |the |this )?(?:{PC}|windows) (?:take (?:so long|forever|ages) to {BOOT}|(?:so )?slow to {BOOT}|{BOOT} so slow(?:ly)?)",
    rf"(?:what|which)(?: (?:apps|programs|things))? (?:starts?|opens?|runs?|launch(?:es)?|loads?)(?: up)? (?:automatically|(?:(?:automatically|by itself|by themselves) )?{WITH})", r"(?:show me |list |what are )?(?:my |the )?(?:startup|autostart) (?:apps|programs|items|list)")]
NAME = r"((?!(?:it|this|that|them|these|those|everything|all)\b)\S+(?: \S+){0,3}?)"
ALONE = rf"(?:{WITH}|automatically(?: {WITH})?|by itself|on its own)"
HOLD = [re.compile(p) for p in (
    rf"(?:stop|keep|prevent) {NAME} from (?:starting|opening|launching|running|loading)(?: up)? {ALONE}", rf"(?:turn off|switch off|disable) {NAME} (?:at|on|from) (?:startup|start up|boot|login)", rf"(?:don't|do not) let {NAME} (?:start|open|launch|run)(?: up)? {ALONE}",
    rf"(?:remove|take) {NAME} (?:from|off|out of) (?:my |the )?(?:startup|autostart)(?: (?:list|apps|programs))?")]
AGAIN = [re.compile(p) for p in (rf"(?:turn|switch) {NAME} back on (?:at|on|for) (?:startup|start up|boot|login)", rf"let {NAME} (?:start|open|launch|run)(?: up)? {WITH} again")]


class Sure(dict):
    """A step from his own words. No brain has looked at it."""


class Space:
    DO = {"space"}
    PROMPT = '''{"do":"space","act":"full"}  what fills the disk. "free" space, "copies" of files, "startup" ("app","to":"off") ask him'''

    def __init__(self, host, startup=None, wait=6):
        self.host, self.starts, self.twins, self.patience = host, startup or Startup(), Twins(), wait
        self.count, self.list, self.at, self.halt = None, [], 0, False         # list: what starts with Windows, as he heard it last

    def serve(self, step, window):
        act = str(step.get("act") or "full").casefold()
        do = dict(full=self.full, copies=self.copies, free=self.copies, startup=self.startup).get(act)
        if do is None:
            raise Trouble(f"there is no {act!r} for space; there is full, copies, free and startup")
        self.halt = self.twins.halt = False
        text, me = do(step), self.host.terppilot
        step["aloud"], me.report = True, " ".join(filter(None, (getattr(me, "report", ""), text)))         # these are the numbers, whatever a brain would make of them. "Neither Discord nor Steam" can be two steps
        return text

    def stop(self):
        self.halt = self.twins.halt = True
        if self.count:
            self.count.halt, self.count = True, None

    close = stop

    def around(self):
        if not self.list or time.time() - self.at > 600:
            return ""
        on, off = ([x["name"] for x in self.list if x["on"] == way] for way in (True, False))
        return f"Starts with Windows: {', '.join(on) or 'nothing'}; switched off: {', '.join(off) or 'nothing'}"

    def told(self, s):
        if s.get("act") in ("copies", "free"):
            return "Looked for what can go"
        if s.get("act") != "startup":
            return "Looked at the disk"
        return f"{listed(names(s['app']))} {'on' if wants_on(s) else 'off'} at the start of Windows" if s.get("app") else "Looked at what starts with Windows"

    def system(self):
        s = self.host.addons.get("system")
        if s is None:
            raise Trouble("that needs the part called Windows and files, and it is switched off")
        return s

    # ---- the disk ---------------------------------------------------------------
    def places(self, name):
        """The drive or folders he means."""
        if m := re.fullmatch(r"(?:drive )?([a-z])(?: drive|:[\\/]?)?", str(name).strip(), re.I):
            if not os.path.isdir(root := m[1].upper() + ":\\"):
                raise Trouble(f"there is no drive {m[1].upper()}")
            return [Path(root)]
        return self.system().files.where(name)

    def full(self, step):
        if step.get("in"):
            root = str(self.places(step["in"])[0])
        else:                                   # the drive with the least room is the one he talks about
            drives = []
            for d in (f"{x}:\\" for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
                with contextlib.suppress(OSError):          # no such drive, or a locked one
                    if k.GetDriveTypeW(d) == 3:
                        drives.append((shutil.disk_usage(d).free / shutil.disk_usage(d).total, d))
            root = min(drives)[1]
        count = self.count
        if not count or count.root.name != root or time.time() - count.at > 600 or count.halt:
            if count:
                count.halt = True
            count = self.count = Count(root)
        done = count.wait(self.patience)
        if self.halt:
            return "Stopped. I only looked, nothing has changed."
        text = self.sizes(count, done)
        if not done and not count.calm:
            count.calm = True
            threading.Thread(target=self.later, args=(count, dict(count.top())), daemon=True).start()
        return text

    def sizes(self, count, done):
        root, seen, u = count.root.name, count.root.size, shutil.disk_usage(count.root.name)
        drive, top, big = Path(root).parent == Path(root), count.top(), count.files()
        text = f"{root[0]} is {100 * u.used / u.total:.0f} percent full, with {size(u.free)} of {size(u.total)} free." if drive else f"{Path(root).name} holds {size(seen)}{' so far' * (not done)}."
        if drive and not done:                  # before the names, for these can still change
            text += f" That is a lot to count: {size(seen)} of the {size(u.used)} in use so far. I go on, and tell you if that changes the picture."
        if top:
            text += f" The most {'so far ' * (not done)}is in " + listed(f"{called(p)} with {size(n)}" for p, n in top) + "."
        if big:
            if s := self.host.addons.get("system"):         # "delete the second one" means these
                s.every, s.fresh = [p for _, p in big], time.time()
                s.found = s.every[:8]
            text += f" Your biggest file{'s are' if len(big) > 1 else ' is'} " + listed(f"{f'{i}. ' * (len(big) > 1)}{os.path.basename(p)} with {size(n)}" for i, (n, p) in enumerate(big[:3], 1)) + "."
        if not drive:
            return text
        if (n := in_bin(root)) > 1 << 30 and not any("$recycle.bin" in p.casefold() for p, _ in top):
            text += f" The Recycle Bin still holds {size(n)}."
        if done and u.used - seen > u.used / 20:
            text += f" Another {size(u.used - seen)} is where I am not allowed to look, such as Windows' restore points."
        return text + ' Say "free up space" and I look for what can go.'

    def later(self, count, had):
        """The rest of a very full disk. He hears of it only when it is news."""
        done, now, root = count.wait(240), count.top(3), count.root.name
        if count is self.count and not count.halt and any(n > 1.25 * had.get(p, 0) for p, n in now):
            news(self.host, f"I have counted {'all' if done else size(count.root.size)} of {root[0] if len(root) < 4 else called(root)} now. The most is in {listed(f'{called(p)} with {size(n)}' for p, n in now)}.")
        count.halt = count.halt or not done
        if count is self.count and not done:    # half a count is no use later, and it holds a hundred megabytes
            self.count = None

    # ---- twice --------------------------------------------------------------------
    def copies(self, step):
        """What can go without a loss: the plan first, one yes for all of it, one undo for all of it."""
        s, free, kind = self.system(), step.get("act") == "free", str(step.get("kind") or "").casefold()
        kind = kind or "".join(re.findall(rf"\b{THING}\b", str(self.host.said or ""), re.I)[:1]).casefold()         # "do I have photos twice": his own word for it is enough
        kind = next((system.CALLED.get(x, x) for x in (kind, kind.removesuffix("s")) if x in system.CALLED or x in system.KINDS), "file")
        usual, roots = [Path(os.path.realpath(p)) for ps in s.files.places.values() for p in ps], self.places(step["in"]) if step.get("in") else [Path(r) for r in s.files.roots]
        for r in list(roots):
            if why := tidy.off_limits(r, usual):
                roots.remove(r)                 # his Documents can be a project, and his pictures are looked at all the same
                if step.get("in") or not roots:
                    raise Trouble(f"I do not look for copies in {r.name or r}: {why}")
        every = self.twins.files(roots, system.KINDS[kind] or HIS)
        groups, left = self.twins.find(every)
        junk = [x for d in s.files.places.get("downloads", []) if Path(d) in roots for x in tidy.plan(str(d), system.KINDS)[1]] if free else []
        if self.halt:
            return "Stopped. I only looked, nothing has changed."
        twins, some = {x[0] for g in groups for x in g}, lambda n, x="file": f"{n:,} {x}{'s' * (n != 1)}"
        out = [(p, n, g[0][0], "") for g in groups for p, n, _ in g[1:]] + [(p, os.path.getsize(p), None, why) for p, why in junk if p not in twins and why != "the same file twice" and os.path.exists(p)]
        out.sort(key=lambda x: -x[1])
        where, late = listed(dict.fromkeys(r.name for r in roots)), f" I ran out of time with {some(left, 'size')} left to compare; ask again and I go on." if left else ""
        if not out:
            return (f"There are no copies, old installers or unpacked zips in {where}." if free else f"I looked at {some(len(every), kind)} in {where}, and none is there twice.") + late
        lines, plan, long, spot = [], [], 0, lambda p: f"{os.path.basename(p)} in {os.path.basename(os.path.dirname(p))}"
        for p, n, first, why in out:
            lines.append(f"{spot(p)}, {size(n)}: {why or 'the same as ' + spot(first)}")
            long += len(lines[-1]) + 1
            if long > 28000:                    # a yes is for what is on the card, and more does not fit on it
                lines.pop()
                break
            plan.append((p, n, first))
        more = f" {some(len(out) - len(plan), 'more file')} can go after these; ask again." if len(out) > len(plan) else ""
        twice = all(first for _, _, first in plan)
        name, total = f"{len(plan):,} cop{'y' if len(plan) == 1 else 'ies'}" if twice else some(len(plan)), size(sum(n for _, n, _ in plan))
        if why := system.past_bin([p for p, _, _ in plan]):
            return f"I found {name}, {total}, but {why}, so {'it' if len(plan) == 1 else 'they'} would be gone for good. I left everything where it is.{more}{late}"
        before = {p: self.twins.current(p) for p, _, first in plan if not first}
        if self.halt:
            return "Stopped. I only looked, nothing has changed."
        if not self.host.approve(f"Put {name} in the Recycle Bin, {total}" + "; one of each stays" * twice, "", many=lines):
            return f"I found {name}, {total}. I left everything where it is.{more}{late}"
        reasons, end = dict(junk), time.perf_counter() + 3
        go = [p for p, _, first in plan if not self.halt and (self.twins.same(p, first) if first else
              before[p] and self.twins.current(p) == before[p] and tidy.still_spare(p, reasons[p], before[p][0], end))]
        with s.noting(step, "deleted copies", plan=[["bin", p] for p in go]) as did:
            s.bin(go, did, lambda: self.halt)
        s.files.dirty |= {os.path.dirname(p) for p in go}
        went = {x[1] for x in did}
        if not went:
            raise Trouble("nothing was moved: " + ("stopped" if self.halt else "the files are open, or have changed since I looked"))
        stay = len(plan) - len(went)
        return f"{'Stopped' if self.halt else 'Done'}: {some(len(went))} in the Recycle Bin, {size(sum(n for p, n, _ in plan if p in went))}. The space is free once you empty the bin. Say undo to get them back." + \
            f" {some(stay)} stayed, open or changed since I looked." * bool(stay and not self.halt) + more + late

    # ---- what starts with Windows ---------------------------------------------------
    def startup(self, step):
        self.list, self.at = self.starts.items(), time.time()
        if step.get("app"):
            return self.switch(names(step["app"]), wants_on(step), isinstance(step, Sure))
        on = [x for x in self.list if x["on"]]
        if not on:
            return "No program is set to start with Windows."
        mem = held(on)
        rest = [x["name"] for i, x in enumerate(on) if i not in mem]
        return f"{len(on)} program{'s start' if len(on) > 1 else ' starts'} with Windows." + (" By the memory they hold now: " + listed(f"{on[i]['name']} with {size(n)}" for i, n in mem.most_common(6)) + "." if mem else "") + \
            f" {'Also' if mem else 'There is'} {listed(rest[:6] + [f'{len(rest) - 6} more'] * (len(rest) > 6))}." * bool(rest) + " Windows does not tell me how many seconds each one costs. Say which one I should switch off."

    def switch(self, wanted, on, sure=False):
        """One switch or several, under one yes. sure: from his words alone. "Stop videos from opening by themselves" may be about a page, so what is not clear then goes to a brain, which knows the list by now."""
        mine = []
        for name in wanted:
            want, near = plain(name), lambda x: f" {plain(x['name'])} {plain(x['key'])} "
            fits = [x for x in self.list if want and want in (plain(x["name"]), plain(x["key"]), plain(os.path.basename(x["exe"])))] or [x for x in self.list if want and f" {want} " in near(x)]
            if not fits:
                raise (Unsure if sure else Trouble)(f"{name} is not on the list of what starts with Windows" + f"; there is {listed(x['name'] for x in self.list[:12])}" * bool(self.list))
            if len({x["name"] for x in fits}) > 1:
                raise (Unsure if sure else Trouble)(f"{name} could be {' or '.join(dict.fromkeys(x['name'] for x in fits))}")
            mine += [x for x in fits if x not in mine]
        todo = [x for x in mine if x["on"] != on]
        said = listed(dict.fromkeys(x["name"] for x in todo or mine))
        if not todo:
            return f"{said} {'starts' if on else 'does not start'} with Windows as it is, so there is nothing to change."
        for x in todo:
            if x["no"]:
                raise Trouble(f"I cannot switch {x['name']}: {x['no']}. Say open startup settings for Windows' own list")
        if not self.host.approve(f"Let {said} start with Windows again" if on else f"Stop {said} from starting with Windows", "" if on else "It stays installed, and you can still open it yourself"):
            if sure:
                return "Okay, I left it."
            raise No("you said no")             # and nobody tries it another way, in Windows' settings
        value, was = b"\2" + bytes(11) if on else b"\3\0\0\0" + struct.pack("<Q", time.time_ns() // 100 + 116444736000000000), []         # off since when, as the Task Manager writes it
        try:
            for x in todo:
                old = self.starts.read(x)
                was.append((x, old, self.starts.write(x, value)))
                x["on"] = on
        finally:
            if was:
                undo.note(self.host, "setting", f"what starts with Windows, {listed(x['name'] for x, *_ in was)}", lambda: self.back(was, value))
        return f"Done: {said} will start with Windows again." if on else f"Done: {said} will not start with Windows any more. Say undo to change that back."

    def back(self, was, value):
        same = [x for x in was if self.starts.read(x[0]) == value]
        bad = [f"You changed {x['name']} since, so I left it." for x, *_ in was if x not in [y[0] for y in same]]
        if not same:
            raise undo.Left(" ".join(bad[:3]))
        for x, old, there in reversed(same):
            self.starts.write(x, old)
            there or self.starts.drop(x)
        return bad

    # ---- certain words -----------------------------------------------------------------
    def quick(self, text, window):
        t = " ".join(text.split())
        if not t or len(t) > 110:
            return None
        for p in FULL:
            if m := p.fullmatch(t):
                return dict(do="space", act="full", **({"in": m[1]} if m[1] else {}))
        if FREE.fullmatch(t):
            return dict(do="space", act="free")
        for p in TWICE:
            if m := p.fullmatch(t):
                where = m[2] or "downloads" * (m[1] == "download")
                return dict(do="space", act="copies", **({} if m[1] in ("file", "download") else dict(kind=m[1])), **({"in": where} if where else {}))
        if any(p.fullmatch(t) for p in SLOW):
            return dict(do="space", act="startup")
        for to, ways in (("off", HOLD), ("on", AGAIN)):
            if m := next(filter(None, (p.fullmatch(t) for p in ways)), None):
                return Sure(do="space", act="startup", app=m[1], to=to)
        return None


def names(app):
    """One name or several, as the planner or he himself gives them: "Discord", ["Discord", "Steam"], "discord and steam"."""
    return [str(x).strip() for x in (app if isinstance(app, list) else re.split(r",\s*(?:and )?| and ", str(app or ""))) if str(x).strip()]


def plain(name):
    """A name to compare with, in any alphabet."""
    return " ".join(re.findall(r"[^\W_]+", re.sub(r"\.(?:exe|lnk)$", "", str(name).casefold())))


def wants_on(step):
    return str(step.get("to") or "off").casefold() in ("on", "true", "enable", "start")
