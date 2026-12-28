"""What the PC is doing this moment: what works and how far it is, what is stuck, downloads, errors that just came up, how busy everything is, sound,
microphone and camera, the network. One picture for everybody who has to know, read only when somebody asks, and answered in one sentence.

In between nothing is read. One thread sleeps until Windows says that a program put up a box, because "what was that error?" comes when it is gone
again. What such a box said stays in memory only, for half an hour, and never from a private app.
"""
import ctypes as c
import os
import re
import struct
import sys
import threading
import time
import winreg
from ctypes import wintypes as w

import native
import page
import privacy
import system
from pilot import Unsure

u, k = c.WinDLL("user32"), c.WinDLL("kernel32")         # of its own: other parts give the same functions other types
RING = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
u.SetWinEventHook.argtypes, u.SetWinEventHook.restype = [w.DWORD, w.DWORD, w.HMODULE, RING, w.DWORD, w.DWORD, w.DWORD], w.HANDLE
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, c.c_void_p, w.UINT, w.UINT, c.POINTER(c.c_size_t)]
u.EnumWindows.argtypes, u.EnumChildWindows.argtypes, u.IsHungAppWindow.argtypes, u.IsWindowVisible.argtypes = [native.PROC, w.LPARAM], [w.HWND, native.PROC, w.LPARAM], [w.HWND], [w.HWND]
u.HungWindowFromGhostWindow.argtypes, u.HungWindowFromGhostWindow.restype = [w.HWND], w.HWND
u.GetWindowThreadProcessId.argtypes, u.PostThreadMessageW.argtypes = [w.HWND, c.POINTER(w.DWORD)], [w.DWORD, w.UINT, w.WPARAM, w.LPARAM]
k.CreateFileW.argtypes, k.CreateFileW.restype = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p], c.c_void_p
k.DeviceIoControl.argtypes, k.CloseHandle.argtypes = [c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, c.c_void_p], [c.c_void_p]

MB, CORES, KEPT = 1 << 20, os.cpu_count() or 1, 1800
# What a program does when it works, by its file name. Only what runs for a while and then is done.
JOBS = {"rendering": "blender, aerendercore, aerender, afterfx, maya, mayabatch, 3dsmax, 3dsmaxcmd, cinema 4d, commandline, keyshot, resolve, adobe premiere pro",
        "converting video": "ffmpeg, handbrake, handbrakecli, adobe media encoder, shotcut, melt, mkvmerge, av1an, x264, x265, svtav1encapp",
        "building a program": "cl, link, lld link, msbuild, cargo, rustc, gcc, clang, clang cl, cc1, cc1plus, ninja, cmake, make, javac, tsc, vbcscompiler, csc, compile, nvcc, cicc, unrealeditor cmd, unrealbuildtool",
        "copying files": "robocopy, xcopy, teracopy, fastcopy, rclone, rsync", "packing or unpacking files": "7z, 7za, 7zg, 7zfm, winrar, rar, unrar", "installing something": "msiexec, winget",
        "installing Windows updates": "tiworker", "scanning for viruses": "msmpeng"}
JOBS = {exe: job for job, names in JOBS.items() for exe in names.split(", ")}
OWN = {"installing Windows updates", "scanning for viruses", "installing something"}       # Windows' own work: the program's name says nothing, and it runs all day
VIDEO, COPY = ("rendering", "converting video"), ("copying files", "working on files")
MEANT = dict(render=VIDEO, export=VIDEO, encode=VIDEO, encoding=VIDEO, conversion=VIDEO, build=("building a program",), compile=("building a program",), copy=COPY, copying=COPY, move=COPY, transfer=COPY, backup=COPY, unzip=("packing or unpacking files",),
             extraction=("packing or unpacking files",), install=("installing something",), installation=("installing something",), update=("installing Windows updates",), scan=("scanning for viruses",))
BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "chromium", "zen", "librewolf", "waterfox", "floorp"}         # "50% off" in a tab is no progress
SHARE = re.compile(r"(?<![\d.,-])(\d{1,3})(?:[.,]\d+)?[ \u00a0\u202f]?%|(?<![\w.,%-])%[ \u00a0]?(\d{1,3})(?:[.,]\d+)?(?![\w%])")         # French "50 %" has a space of its own kind, and Turkish writes "%50"
ZOOM = re.compile(r"(?i)(?:@ ?|zoom\W{0,3}|\S.*[(\[])(?:[\d.,]+[ \u00a0\u202f]?%|%[ \u00a0]?\d)|%\W*zoom")       # "plum.psd @ 66.7%", "plum (75%)": how big a picture is shown, not how far anything is
LEFT = "an app you want left alone"
WRONG = re.compile(r"(?i)error|fail|can(?:no|')t\b|could ?n[o']t|unable|denied|problem|crash|invalid|missing|exception|warning|not found|not respond|stopped working|corrupt|fehler|konnte nicht|kann nicht|erreur|impossible|"
                   r"\bno se p|fallo|impossibile|falha|n\u00e3o foi poss|b\u0142\u0105d|\u043e\u0448\u0438\u0431\u043a|\u30a8\u30e9\u30fc|\u9519\u8bef|\u932f\u8aa4")
FILLED = {"edit", "combobox", "comboboxex32", "syslistview32", "systreeview32", "duiviewwndclassname", "listbox", "msctls_progress32"}      # something to fill in, to choose from or to wait for: no message


def spell(seconds):
    n, one = (seconds, "second") if seconds < 90 else (seconds / 60, "minute") if seconds < 5400 else (seconds / 3600, "hour") if seconds < 129600 else (seconds / 86400, "day")
    return f"{max(1, round(n))} {one}{'s' * (round(n) > 1)}"


def once(jobs, wait=4):
    """Reads everything at the same time. What fails or takes too long is None, so one broken part does not hold up the rest."""
    out, going = {}, []
    for name, f in jobs.items():
        def run(name=name, f=f):
            c.WinDLL("ole32").CoInitializeEx(None, 0)       # for those that ask Windows' own parts
            try:
                out[name] = f()
            except Exception:
                pass
        going.append(threading.Thread(target=run, daemon=True))
        going[-1].start()
    end = time.perf_counter() + wait
    for t in going:
        t.join(max(0, end - time.perf_counter()))
    return {name: out.get(name) for name in jobs}


# ---- boxes that came up ---------------------------------------------------------
def words(hwnd, room=600):
    """The text of a window or a control, asked for in a way that a program that hangs cannot hold up."""
    text, got = c.create_unicode_buffer(room), c.c_size_t()
    return text.value.strip() if u.SendMessageTimeoutW(hwnd, 13, room, c.addressof(text), 2, 300, c.byref(got)) else ""


def box(hwnd):
    """(program, title, text) of a box that says something went wrong, or None. Not one that wants something filled in, and never one of a private app."""
    if native.kind(hwnd) != "#32770" or privacy.names.shut(hwnd):
        return None
    kids, pid = [], w.DWORD()
    u.EnumChildWindows(hwnd, native.PROC(lambda h, _: kids.append((native.kind(h).casefold(), h)) or True), 0)
    if any(kind in FILLED or "edit" in kind for kind, _ in kids):
        return None
    title, said, buttons = words(hwnd), [words(h) for kind, h in kids if kind == "static"], sum(kind == "button" for kind, _ in kids)
    if any(kind == "directuihwnd" for kind, _ in kids):                 # the newer sort paints its words itself, so they are asked for another way
        a = page.client()
        root = a.ElementFromHandle(hwnd)
        every = lambda kind: [x.GetElement(i) for x in [root.FindAll(4, a.CreatePropertyCondition(page.KIND, kind))] for i in range(min(x.Length, 12))]
        said, buttons = [x.CurrentName for x in every(50020)], sum(x.CurrentAutomationId.startswith("Command") for x in every(50000))
    text = " ".join(" ".join(dict.fromkeys(x for x in said if x)).split())
    if not text or not (WRONG.search(title + " " + text) or buttons == 1):           # with nothing but OK it tells something; with a choice it only asks
        return None
    u.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return system.program(pid.value), privacy.scrub(title)[:80], privacy.scrub(text)[:400]


class Boxes:
    """Remembers what message boxes said: [(when, program, title, text)], the newest last."""

    def __init__(self):
        self.past, self.lock, self.id, self.up = [], threading.Lock(), 0, threading.Event()
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        def ring(hook, event, hwnd, thing, child, thread, ms):
            try:
                self.note(box(hwnd))
            except Exception:                   # gone before it could be read
                pass
        call, m, self.id = RING(ring), w.MSG(), k.GetCurrentThreadId()
        u.PeekMessageW(c.byref(m), None, 0, 0, 0)
        hook = u.SetWinEventHook(0x10, 0x10, None, call, 0, 0, 2)       # a dialog begins, in any program but this one
        self.up.set()
        while u.GetMessageW(c.byref(m), None, 0, 0) > 0:
            u.DispatchMessageW(c.byref(m))
        u.UnhookWinEvent(w.HANDLE(hook))

    def note(self, got, again=True):
        with self.lock:
            if got and (again or got not in [x[1:] for x in self.past]):
                self.past = [x for x in self.past if time.time() - x[0] < KEPT and x[1:] != got][-9:] + [(time.time(), *got)]

    def all(self):
        """With the ones that are open now, for those that came before this program did."""
        def visit(h, _):
            try:
                if u.IsWindowVisible(h) and native.kind(h) == "#32770":
                    self.note(box(h), False)
            except Exception:                   # this one went away or does not answer; the others still count
                pass
            return True
        u.EnumWindows(native.PROC(visit), 0)
        with self.lock:
            return [x for x in self.past if time.time() - x[0] < KEPT and not (privacy.names.hides(x[1], x[2]) or privacy.names.hides("", x[3]))]

    def close(self):
        if self.up.wait(1):
            u.PostThreadMessageW(self.id, 0x12, 0, 0)


# ---- what Windows knows ---------------------------------------------------------
def drives():
    """{letter: (time, time it had nothing to do)} of every drive in this PC, counted since it started."""
    out, b, n = {}, c.create_string_buffer(128), w.DWORD()
    for letter in (chr(65 + i) for i in range(26) if k.GetLogicalDrives() >> i & 1 and k.GetDriveTypeW(chr(65 + i) + ":\\") == 3):
        h = k.CreateFileW(f"\\\\.\\{letter}:", 0, 7, None, 3, 0, None)       # without the right to read anything on it
        if h not in (None, c.c_void_p(-1).value):
            if k.DeviceIoControl(h, 0x70020, None, 0, b, len(b), c.byref(n), None):
                out[letter] = struct.unpack_from("<q", b, 56)[0], struct.unpack_from("<q", b, 32)[0]
            k.CloseHandle(h)
    return out


def net():
    import psutil
    return {name: (x.bytes_recv, x.bytes_sent) for name, x in psutil.net_io_counters(pernic=True).items() if "loopback" not in name.casefold()}


def crashes(minutes=30):
    """Programs that crashed or were closed because they hung, from Windows' own log: [(when, program, what happened)], the newest first."""
    import win32evtlog as e
    ask = f"*[System[Provider[@Name='Application Error' or @Name='Application Hang'] and (EventID=1000 or EventID=1002) and TimeCreated[timediff(@SystemTime) <= {minutes * 60000}]]]"
    return [x for x in (crash(e.EvtRender(x, e.EvtRenderEventXml)) for x in e.EvtNext(e.EvtQuery("Application", e.EvtQueryChannelPath | e.EvtQueryReverseDirection, ask), 20)) if x]


def crash(body):
    import calendar
    at, data = re.search(r"SystemTime=['\"]([\dT:-]{19})", body), re.findall(r"<Data(?: Name=['\"]\w+['\"])?>([^<]*)</Data>", body)
    part = data[3] if len(data) > 3 and data[3].casefold() not in (data[0].casefold(), "unknown", "") else ""
    return (calendar.timegm(time.strptime(at[1], "%Y-%m-%dT%H:%M:%S")), data[0], "stopped responding and was closed" if "Application Hang" in body else "crashed" + (f" in {part}" if part else "")) if at and data else None


def listening(what):
    """The programs that Windows says have the microphone or the camera ("webcam") open now, as paths or names of packages."""
    return list(using(what))


def using(what):
    """The same, and since when: {program: seconds since 1970}. veil.py asks who takes a picture of the screen."""
    out, top = {}, rf"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\{what}"
    for part in (top, top + r"\NonPackaged"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, part) as key:
                for name in [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]:
                    with winreg.OpenKey(key, name) as x:
                        try:
                            if (since := winreg.QueryValueEx(x, "LastUsedTimeStart")[0]) and not winreg.QueryValueEx(x, "LastUsedTimeStop")[0]:
                                out[name.replace("#", "\\")] = since / 1e7 - 11644473600
                        except OSError:         # never used it
                            pass
        except OSError:
            pass
    return out


def loud():
    """The numbers of the programs that can be heard right now. Only how loud they are is asked for, never the sound itself."""
    from pycaw.api.endpointvolume import IAudioMeterInformation
    from pycaw.utils import AudioUtilities
    meters, out = [(s.ProcessId, s._ctl.QueryInterface(IAudioMeterInformation)) for s in AudioUtilities.GetAllSessions() if s.State == 1 and s.ProcessId], set()
    for _ in range(8 if meters else 0):         # speech and music have gaps
        out |= {pid for pid, m in meters if m.GetPeakValue() > .001}
        time.sleep(.03)
    return out


class Download(list):
    """A one-file search result. A new search or 'forget' drops its download check too."""
    def __init__(self, path, size, at):
        super().__init__([path])
        self.size, self.at = size, at


# ---- the picture ------------------------------------------------------------------
class Pulse:
    """s: the System this belongs to; it knows the windows, his folders and the graphics card."""
    drives, net, crashes, listening, loud = map(staticmethod, (drives, net, crashes, listening, loud))        # a test puts made-up ones here

    def __init__(self, s):
        self.s, self.boxes = s, Boxes()

    def close(self):
        self.boxes.close()

    def forget(self, since=0):
        with self.boxes.lock:
            self.boxes.past = [x for x in self.boxes.past if x[0] < since]

    # ---- reading
    @staticmethod
    def programs():
        """{number: (name, processor time, memory, when it began, bytes read and written)}. Number 0 is the time that nobody needed."""
        return {p.pid or 0: ("TerpPilot" if p.pid == os.getpid() else p.exe, p.user + p.kernel, p.own, p.born, p.read + p.wrote) for p in system.entries()}

    def load(self, span=.25):
        """How busy the PC is, from two looks this far apart. What each program did in between is under "who", the private ones together and without a name."""
        import psutil
        looks = []
        for wait in (span, 0):
            looks.append((time.perf_counter(), self.programs(), self.drives(), self.net()))
            time.sleep(wait)
        (t, a, da, na), (end, b, db, nb) = looks
        passed, who, hidden, m = end - t, {}, {name for name in {x[0] for x in b.values()} if self.hides(name)}, psutil.virtual_memory()
        for pid, (name, busy, mem, born, moved) in b.items():
            if pid:
                x, was = who.setdefault(LEFT if name in hidden else name, dict(cpu=0, mem=0, io=0, pids=set(), since=0)), a.get(pid)
                cpu, io = (100 * (busy - was[1]) / passed / 1e7, (moved - was[4]) / passed) if was and was[3] == born else (0, 0)       # cpu: percent of one core
                x["cpu"], x["mem"], x["io"] = x["cpu"] + cpu, x["mem"] + mem, x["io"] + io
                x["pids"].add(pid)
                if cpu > 5 or io > MB:
                    x["since"] = min(x["since"] or born, born)
        part = lambda x: max(0, min(100, x))
        disk = {d: part(100 - 100 * (db[d][1] - da[d][1]) / ((db[d][0] - da[d][0]) or 1)) for d in db if d in da}
        rates = [((nb[x][0] - na[x][0]) / passed, (nb[x][1] - na[x][1]) / passed) for x in nb if x in na]
        return dict(cpu=part(100 - (b[0][1] - a[0][1]) / passed / 1e5 / CORES), who=who, disk=disk, net=max(rates, key=sum, default=(0, 0)), memory=(m.total - m.available, m.total))       # net: the busiest card, since a VPN counts everything a second time

    @staticmethod
    def hides(*what):
        return privacy.names.hides(*what)

    def windows(self):
        """Every window but the private ones: (window, process, program, title). Nothing in them is read."""
        return [x for x in self.s.windows() if not self.hides(x[2], x[3])]

    def jobs(self, load, windows):
        """[(what is being done, by which program, percent or None, for how many seconds or None)] of all that works now, the busiest first."""
        out, share, stays, best = [], {}, set(), {}
        for h, pid, exe, title in windows:
            kind, m = native.kind(h), SHARE.search(title)
            if kind != "ConsoleWindowClass":
                stays.add(pid)
            if m and (done := int(m[1] or m[2])) <= 100 and system.simple(exe) not in BROWSERS and not ZOOM.search(title):
                if kind == "OperationStatusWindow":             # Explorer copies, moves or deletes
                    out.append(("working on files", exe, done, None, 100))
                else:
                    share.setdefault(exe, done)           # the window in front comes first
        for exe, x in load["who"].items():
            what, opened = JOBS.get(system.simple(exe)), bool(x["pids"] & stays)
            if exe not in share and (opened or what in OWN):    # these are there all day, so only real work counts, and what sort of work it is nobody can say
                if what and x["cpu"] >= 100:
                    out.append((what if what in OWN else "busy", exe, None, None, x["cpu"]))
            elif (what or exe in share) and (x["cpu"] >= 5 or x["io"] >= MB):
                out.append((what or "busy", exe, share.get(exe), None if opened or not x["since"] else time.time() - (x["since"] / 1e7 - 11644473600), x["cpu"]))
        for x in sorted(out, key=lambda x: (x[2] is None, -x[4])):          # a build is ten programs at once, and one job
            key = x[1] if x[0] == "busy" else x[0]
            had = best.setdefault(key, x)
            if x[3] and had[3] and x[3] > had[3]:
                best[key] = (*had[:3], x[3], had[4])
        return [x[:4] for x in best.values()]

    def downloads(self, span=.5):
        """(those that run: [(name, bytes so far, bytes a second, seconds without a new byte)], those that came in the last hour: [(path, bytes, when)], the newest first)."""
        from habits import PARTIAL, written_to
        half, done, now, seen = [], [], time.time(), set()
        for place in ("downloads", "desktop", "documents", "videos", "pictures"):           # a browser that asks where puts the half file there
            for folder in self.s.files.places.get(place, ()):
                try:
                    every = [f for f in os.scandir(folder) if f.is_file()]
                except OSError:
                    continue
                for f in every:
                    low = f.name.casefold()
                    if f.path in seen or not low.endswith(PARTIAL) and (place != "downloads" or low.endswith((".ini", ".tmp"))):
                        continue
                    seen.add(f.path)
                    if low.endswith(PARTIAL):
                        half.append(f.path)
                    elif (x := f.stat()).st_size and now - x.st_ctime < 86400 and now - (at := max(x.st_mtime, x.st_ctime)) < 3600:      # an old file he worked on did not just arrive
                        done.append((f.path, x.st_size, at))
        looks, run = [], []
        for wait in ((span, 0) if half else ()):        # asked for one by one: a folder's own list lags behind while a file grows
            looks.append({})
            for path in half:
                try:
                    looks[-1][path] = os.stat(path)
                except OSError:                 # it was finished just now
                    pass
            time.sleep(wait)
        for path, new in (looks[1].items() if half else ()):
            rate, still = (new.st_size - looks[0][path].st_size) / span if path in looks[0] else 0, max(0, time.time() - new.st_mtime)
            if (rate > 0 or still < 60 or written_to(path)) and not self.hides("", name := self.called(path, PARTIAL)):       # else he gave it up last week
                run.append((name[:60], new.st_size, rate, 0 if rate > 0 else still))
        return run, sorted((x for x in done if not self.hides("", os.path.splitext(os.path.basename(x[0]))[0])), key=lambda x: -x[2])

    @staticmethod
    def called(path, ends):
        name = os.path.basename(path)
        name = name[:-len(next(e for e in ends if name.casefold().endswith(e)))]
        name = re.sub(r"\.[\w-]{8}(\.\w{1,5})$", r"\1", name) if path.casefold().endswith(".part") else name         # Firefox puts eight letters in the middle
        return "a file" if re.fullmatch(r"(?i)unconfirmed \d+", name) or not name else name

    def users(self, what):
        """Who has the microphone or the camera open: (names, is a private one among them). A program that crashed with it open stays in Windows' list, so it has to run."""
        running, names, private = {x[0].casefold() for x in self.programs().values()}, [], False
        bare, live = lambda x: re.sub(r"\W|_", "", x.casefold().removesuffix(".exe")), getattr(self.s.host, "live", False)
        for x in self.listening(what):
            exe = os.path.basename(x)
            if live and (x.casefold() == sys.executable.casefold() or x.casefold().startswith(os.path.dirname(os.path.abspath(__file__)).casefold() + "\\")):
                names.append("TerpPilot")
                continue
            if "\\" not in x:                   # a package: MSTeams_8wekyb3d8bbwe
                exe = next((r for r in running if len(bare(r)) > 6 and bare(r) in bare(x.split("_")[0])), "")
            if exe.casefold() in running:
                private = private or bool(self.hides(exe))
                names += [] if self.hides(exe) else [system.nice(exe)]
        return list(dict.fromkeys(names)), private

    def heard(self):
        every = self.programs()
        return list(dict.fromkeys(system.nice(every[p][0]) for p in self.loud() if p in every and not self.hides(every[p][0])))

    def hung(self):
        out, pid = [], w.DWORD()
        for h, _, exe, title in self.s.windows():
            if ghost := native.kind(h) == "Ghost":              # after some seconds Windows hides the window that hangs and shows a picture of it, which belongs to the desktop
                u.GetWindowThreadProcessId(u.HungWindowFromGhostWindow(h), c.byref(pid))
                exe = system.program(pid.value) or exe
            if ghost or u.IsHungAppWindow(h):
                out.append(LEFT if self.hides(exe, title) else system.nice(exe))
        return list(dict.fromkeys(out))

    def went_wrong(self):
        """What came up or crashed lately, the newest last: [(when, a sentence, the program)]."""
        out, since = [], lambda at: f"{spell(time.time() - at)} ago"
        for at, exe, title, text in self.boxes.all():
            head = title and title.casefold() not in (text.casefold(), system.nice(exe).casefold(), exe.casefold())
            out.append((at, f"{system.nice(exe)} said" + (f", {since(at)}" if time.time() - at > 20 else "") + f": {title + '. ' if head else ''}{text}", exe))
        return sorted(out + [(at, f"{system.nice(exe)} {how} {since(at)}.", exe) for at, exe, how in self.crashes() or () if not self.hides(exe)])

    # ---- in one sentence
    def look(self, span=.25, **more):
        got = once(dict(load=lambda: self.load(span), windows=self.windows, card=self.s.card, hung=self.hung, **more))
        if not got["load"]:
            raise system.Trouble("Windows does not tell me what it is doing")
        got["hung"] = got["hung"] and self.still(got["hung"])
        return got

    @staticmethod
    def still(names):
        text = f"{system.listed(names)} {'is' if len(names) == 1 else 'are'} not responding"
        return text[0].upper() + text[1:]

    @staticmethod
    def top(load, what):
        return max(((exe if exe == LEFT else system.nice(exe), x[what]) for exe, x in load["who"].items()), key=lambda x: x[1], default=("", 0))

    @staticmethod
    def amount(x):
        name, had, rate, still = x
        return f"{name}, {system.size(had)} so far" + (f" at {system.size(rate)} a second" if rate > 0 else f" and nothing new for {spell(still)}" if still >= 5 else "")

    def doing(self):
        got = self.look(down=self.downloads, sound=self.heard, mic=lambda: self.users("microphone"), cam=lambda: self.users("webcam"), wrong=lambda: self.crashes(10))
        load, parts, run, card = got["load"], [], (got["down"] or ([],))[0], got["card"] or (0,)
        for what, exe, share, ran in self.jobs(load, got["windows"] or [])[:3]:
            parts.append((what if what in OWN else f"{what} with {system.nice(exe)}") + (f", {share} percent done" if share is not None else f" for {spell(ran)}" if ran else ""))
        parts += [f"downloading {self.amount(run[0])}"] if len(run) == 1 else [f"downloading {len(run)} files"] if run else []
        parts += [f"playing sound from {system.listed(got['sound'][:3])}"] if got["sound"] else []
        for what, (names, _) in (("microphone", got["mic"] or ((), 0)), ("camera", got["cam"] or ((), 0))):
            if names := [x for x in names if x != "TerpPilot"]:
                parts.append(f"letting {system.listed(names[:3])} use the {what}")
        busy, (name, most) = f"the processor at {load['cpu']:.0f} percent", self.top(load, "cpu")
        busy += (f", mostly {name}" if load["cpu"] >= 25 and most / CORES > load["cpu"] / 3 else "") + (f", and the graphics card at {card[0]}" if card[0] >= 25 else "")
        gone = next((x for x in got["wrong"] or () if not self.hides(x[1])), None)
        return (f"{got['hung']}. " if got["hung"] else "") + (f"Your PC is {'; '.join(parts) if any(',' in x for x in parts) else system.listed(parts)}, with {busy}." if parts else f"Nothing big is running: {busy}.") + \
               (f" {system.nice(gone[1])} {gone[2].split(' in ')[0]} {spell(time.time() - gone[0])} ago." if gone else "")

    def tight(self, load):
        """The drives that never get a pause, and who sees to that. "" when there is none."""
        io, moved = self.top(load, "io")
        full = [d for d, busy in load["disk"].items() if busy >= 90]
        return full and f"Drive{'s' * (len(full) > 1)} {system.listed(full)} {'have' if len(full) > 1 else 'has'} no pause" + (f", and {io} reads and writes the most, {system.size(moved)} a second." if moved > 5 * MB else ".") or ""

    def held(self):
        """What holds the PC back and shows nowhere else, for fixit.py, which knows the rest: [(what, a sentence)]."""
        got = self.look(.6)
        card, tight = got["card"], self.tight(got["load"])
        return ([("hung", got["hung"] + ".")] if got["hung"] else []) + ([("drive", tight)] if tight else []) + \
               ([("card", f"The graphics card is at {card[0]} percent" + (f", busiest with {card[4][0][0]}" if card[4] else "") + ".")] if card and card[0] >= 95 else [])

    def drive(self):
        load = self.load(.6)
        return self.tight(load) or "No drive has much to do right now" + (": " + system.listed(f"{d} is busy {busy:.0f} percent of the time" for d, busy in load["disk"].items()) if load["disk"] else "") + "."

    def download(self):
        from habits import written_to
        self.s.found, self.s.every, self.s.fresh = [], [], 0     # "open it" can no longer mean an earlier answer
        run, done = self.downloads()
        new = ""
        if done:
            path, size, at = done[0]
            writing = written_to(path)
            new = os.path.basename(path)[:60] + (" is still being written" if writing else f" is done, {system.size(size)}, {spell(time.time() - at)} ago")
        if not run:
            if done and not writing:            # "open it"
                self.s.found, self.s.every, self.s.fresh = Download(path, size, at), [path], time.time()
            return new + "." if new else "Nothing is downloading into your folders, and nothing new came into your downloads in the last hour."
        return ("It stands still: " if all(x[3] >= 20 for x in run) else "Still downloading: ") + "; ".join(self.amount(x) for x in run[:3]) + (f"; and {len(run) - 3} more" if len(run) > 3 else "") + \
               (f". {new}." if new and time.time() - done[0][2] < 600 else ".")

    def job(self, which, loose):
        got, want = self.look(), MEANT.get(which)
        them = [x for x in self.jobs(got["load"], got["windows"] or []) if (x[0] in want or JOBS.get(system.simple(x[1])) in want if want else x[0] not in OWN)]
        if not them:
            if loose:
                raise Unsure("nothing of that kind works now")          # the window in front may say more
            return f"I see no {which or 'render, build or copy'} working right now."
        what, exe, share, ran = them[0]
        return f"{'Windows' if what in OWN else system.nice(exe)} is still {what}" + (f", {share} percent done." if share is not None else (f", for {spell(ran)} now" if ran else "") + ". It does not show how far it is.")

    def error(self, which, loose):
        which = "" if which in ("it", "that", "this") else which
        them = [x for x in self.went_wrong() if not which or system.simple(which) in (system.simple(x[2]), system.simple(system.nice(x[2])))]
        if loose and not (them and (which or time.time() - them[-1][0] < 300)):          # "that error" is hardly one from twenty minutes ago
            raise Unsure("no program showed an error just now")
        return them[-1][1] if them else "No program crashed or put up an error in the last half hour, as far as Windows says."

    def stuck(self):
        hung = self.hung()
        return self.still(hung) + "." if hung else "Nothing is stuck, every open window responds."

    def sound(self):
        names = self.heard()
        return f"The sound comes from {system.listed(names)}." if names else "Nothing is playing a sound right now."

    def using(self, what):
        names, private = self.users(what)
        me, names, what = "TerpPilot" in names, [x for x in names if x != "TerpPilot"] + [LEFT] * private, dict(webcam="camera").get(what, what)
        if not names:
            return f"Only I am using the {what}, to hear you." if me else f"Nothing is using the {what} right now."
        text = system.listed(names)
        return f"{text[:1].upper() + text[1:]} {'is' if len(names) == 1 else 'are'} using the {what}" + (", and so am I, to hear you." if me else ".")

    def traffic(self):
        got = self.look(.5, down=self.downloads)
        (come, go), run = got["load"]["net"], (got["down"] or ([],))[0]
        return f"{system.size(come)} a second come in and {system.size(go)} go out" + (", and this is downloading: " + "; ".join(self.amount(x) for x in run[:2]) + "." if run else ". Windows does not tell me which program it is.")

    def answer(self, about, which="", loose=False):
        """What a step asks for, in a sentence, or None when it is about something else."""
        if about in ("microphone", "mic", "camera", "webcam"):
            return self.using("webcam" if about in ("camera", "webcam") else "microphone")
        if about in ("job", "error"):
            return getattr(self, about)(which, loose)
        return getattr(self, about)() if about in ("doing", "drive", "download", "stuck", "sound", "traffic") else None


# ---- his words --------------------------------------------------------------------
PC, WORK = r"(?:my|the|this) (?:pc|computer|laptop|machine|system)", "|".join(MEANT)
NOW = r"(?: (?:right |just )?(?:now|yet|already|at the moment|currently|again|today|all of a sudden|suddenly))*"
ANY, WHO = r"(?:any|some)(?:thing| app| program| window)", r"(?:what|who|which (?:app|program|one))(?:'s| is)"
MIC, CAM, DISK = r"(?:my|the) (?:mic|microphone)", r"(?:my|the) (?:camera|webcam)", r"(?:my|the) (?:disk|drive|hard drive|hard disk|ssd)"
IT, GOES = r"(?:that|the|my|this)", r"(?:doing|going|coming(?: along)?)"
ASKED = [(re.compile(rf"(?:{p}){NOW}"), about) for p, about in (
    (rf"what(?:'s| is) {PC} (?:doing|up to|busy with|working on)|what(?:'s| is) (?:running|going on|happening) (?:on|in|with) {PC}|what(?:'s| is) keeping {PC} (?:so )?busy|is {PC} (?:busy|doing (?:any|some)thing)", "doing"),
    (rf"why(?:'s| is) {DISK} (?:(?:so|always|being) )*(?:busy|loud|slow|at (?:100|a hundred)(?: percent)?|working so hard)|{WHO} (?:hammering|writing to|reading from) {DISK}", "drive"),
    (rf"(?:is|are|did|has|have) (?:{IT}|those|these) downloads? (?:still )?(?:done|finish(?:ed)?|completed?|ready|there|through|running|going|downloading)|how far (?:along )?(?:is|are) {IT} downloads?(?: along)?|how(?:'s| is) {IT} download {GOES}|"
     rf"{WHO} (?:being downloaded|downloading)|is {ANY} (?:being downloaded|downloading)", "download"),
    (rf"(?:is|did) {IT} (?P<job>{WORK}) (?:still )?(?:done|finish(?:ed)?|ready|complete|through|running|going)|how far (?:along )?is {IT} (?P<far>{WORK})(?: along)?|how(?:'s| is) {IT} (?P<how>{WORK}) {GOES}", "job"),
    (r"what (?:was|were) (?:that|the|those) (?:last )?(?:errors?|warnings?|crash|pop ?up)(?: (?:message|window|box|pop ?up))?(?: about)?|what did (?:that|the) (?:last )?(?:error|warning|pop ?up)(?: (?:message|window|box))? say|"
     r"what error (?:was that|did i (?:just )?get|(?:just )?came up)|what (?:app |program )?(?:just )?crashed|did (?:any|some)thing (?:just )?crash|why did (?P<app>[\w .+-]{2,30}?) (?:just )?crash", "error"),
    (rf"is {ANY} (?:stuck|frozen|hanging|hung|not responding)|{WHO} (?:stuck|frozen|hanging|not responding)", "stuck"),
    (rf"{WHO} making (?:that|the|this) (?:sound|noise|music|racket)|what (?:makes|made) (?:that|the|this) (?:sound|noise|racket)|where(?:'s| is) (?:that|the|this) (?:sound|noise|music) coming from|{WHO} playing (?:that |the |this )?(?:sound|noise)", "sound"),
    (rf"{WHO} (?:using|accessing|listening to|recording) {MIC}|is {ANY} (?:using|listening to|accessing|recording) {MIC}", "mic"),
    (rf"{WHO} (?:using|accessing|recording) {CAM}|is {ANY} (?:using|accessing) {CAM}|is {CAM} (?:on|in use|being used|recording)", "camera"),
    (rf"{WHO} (?:using|eating|hogging|taking)(?: up)?(?: all)?(?: of)? (?:my|the) (?:internet|bandwidth|network|wifi|wi fi|connection)", "traffic"))]


def asked(text):
    """The step that answers this at once, or None. loose: when there is nothing to tell, the planner takes over and looks at the window."""
    for rule, about in ASKED:
        if m := rule.fullmatch(text):
            which = next((x for x in m.groupdict().values() if x), None)
            return dict(do="sys", act="pc", about=about, aloud=True, **(dict(which=which) if which else {}), **(dict(loose=True) if about in ("job", "error") else {}))
    return None
