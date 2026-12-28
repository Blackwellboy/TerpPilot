"""The servers a developer has running on this PC: what is on a port, for which project, since when, who can reach it, and freeing a port.

It reads Windows' own list of what listens. It never connects to any of them, so it can say that something listens, not that it answers.
"""
import ctypes
import re
import threading
import time
import unicodedata
from ctypes import wintypes

import psutil

from .kinds import kind, language, bare, SPAWNED
from .spoken import port as spoken

DEV, DEBUG = ("site", "web", "code", "data", "model", "box"), {*range(9229, 9240), 24678, 5678}       # the second: ports for debuggers and live reload, where no page is
# Without these Windows does not run, or he loses his screen. Everything else in the Windows folder is refused as well.
VITAL = set("system registry smss csrss wininit winlogon services lsass lsaiso svchost dwm explorer fontdrvhost sihost spoolsv taskhostw runtimebroker ctfmon audiodg msmpeng securityhealthservice memcompression".split()) | {"system idle process", "memory compression"}
USUAL = dict(postgres=5432, postgresql=5432, mysql=3306, redis=6379, mongo=27017, mongodb=27017, ollama=11434)       # where they are when Docker holds the port and nobody can see what is in it
FILLER = set("a an the my our this that is it of on in for local localhost dev development server servers site sites website page web app application program process project folder thing one running".split())
LEAF = set("src app apps api web www server client backend frontend packages services public dist build site ui core main".split())       # says little without the folder around it
GENTLE = 5                                      # seconds a program with a window has to close by itself


# ---- Windows (the test puts pretend ones in the place of these) ------------------
def windows_of(pid):
    """The windows of this program that can be seen. A server in a terminal has none: that window is the terminal's."""
    u, found = ctypes.WinDLL("user32"), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(handle, _):
        whose = wintypes.DWORD()
        u.GetWindowThreadProcessId(wintypes.HWND(handle), ctypes.byref(whose))
        if whose.value == pid and u.IsWindowVisible(wintypes.HWND(handle)):
            found.append(handle)
        return True
    u.EnumWindows(each, 0)
    return found


def shut(handle):
    """The same as pressing its X: it can still save, ask or say no."""
    ctypes.WinDLL("user32").PostMessageW(wintypes.HWND(handle), 0x10, 0, 0)


def browse(address):
    shell = ctypes.WinDLL("shell32")
    shell.ShellExecuteW.argtypes, shell.ShellExecuteW.restype = [wintypes.HWND, *[wintypes.LPCWSTR] * 4, ctypes.c_int], ctypes.c_ssize_t
    return shell.ShellExecuteW(None, "open", address, None, None, 1) > 32


# ---- words -----------------------------------------------------------------------
def clean(text, n=30):
    """A name from the PC as one short line: no control or invisible characters, no quotes that could end ours."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in str(text) if c not in "\"“”`")
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n - 1] + "…"


def pieces(path):
    return [x for x in re.split(r"[\\/]+", str(path or "")) if x and x != "?"]


def project(cwd):
    """The project a folder stands for: "shop", or "the api folder of shop". Nothing for a drive, for Windows, for Program Files and for his home folder."""
    parts = pieces(cwd)
    if len(parts) < 2 or parts[1].casefold() in ("windows", "program files", "program files (x86)", "programdata") or parts[1].casefold() in ("users", "home") and len(parts) < 4:
        return ""
    home, name = 3 if parts[1].casefold() in ("users", "home") else 1, clean(parts[-1])
    if parts[-1].casefold() in LEAF:
        above = next((x for x in reversed(parts[home:-1]) if x.casefold() not in LEAF), "")
        return f"the {name} folder of {clean(above)}" if above else name
    return name


def ago(seconds):
    m = int(max(0, seconds) // 60)
    n, unit = (m, "minute") if m < 60 else (m // 60, "hour") if m < 48 * 60 else (m // 1440, "day")
    return f"{n} {unit}{'s' * (n != 1)}" if m else "less than a minute"


def listed(names, most=None):
    names = list(map(str, names))
    if most is not None and len(names) > most:
        names = names[:most] + [f"{len(names) - most} more"]
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def ports(numbers, most=None):
    return f"port{'s' * (len(numbers) != 1)} {listed(sorted(numbers), most)}"


def loopback(ip):
    return re.fullmatch(r"(?:::ffff:)?127\.\d+\.\d+\.\d+|::1", str(ip).split("%")[0]) is not None


def ask(what, other=None):
    """What Windows says about a program, or `other` when it does not say."""
    try:
        return what()
    except (psutil.Error, OSError):
        return other


class Program:
    """One that listens, as it is right now. p is None when it has ended and only its port is left."""

    def __init__(self, pid):
        self.pid, self.p = pid, ask(lambda: psutil.Process(pid))
        self.at = {}                            # port: the addresses it listens on
        p = self.p
        self.born, self.file, self.exe = (ask(p.create_time), ask(p.name, ""), ask(p.exe, "")) if p else (None, "", "")
        self.cwd = ask(p.cwd, "") if p and pid > 4 else ""
        self.kind, self.sort = self.what() if p else ("", "")
        self.folder = project(self.cwd) if self.sort in ("site", "web", "code") else ""        # a database or Spotify is no project of his

    def what(self):
        started = ask(self.p.cmdline, []) if self.sorted_by_start() else []          # looked at in kinds.py and forgotten
        if language(self.file) == "python" and SPAWNED.search(" ".join(started[:6])):
            boss = above(self.p)
            if boss and language(ask(boss.name, "")) == "python":
                started = ask(boss.cmdline, [])
        return kind(self.file, self.exe, started)

    def sorted_by_start(self):
        return bool(language(self.file))

    @property
    def name(self):
        return self.kind or clean(re.sub(r"(?i)\.exe$", "", self.file)) or ("a program that has ended" if not self.p else "a program Windows does not name")

    @property
    def called(self):
        return self.name + (f" in {self.folder}" if self.folder else "")

    @property
    def open(self):
        return {n for n, ips in self.at.items() if not all(map(loopback, ips))}

    @property
    def id(self):
        return self.pid, self.born


def above(p):
    """The program that started this one, if it still runs. A number that was given to a later program is not it."""
    boss = ask(lambda: psutil.Process(p.ppid()))
    return boss if boss and boss.pid != p.pid and (ask(boss.create_time) or 0) <= (ask(p.create_time) or 0) else None


def line(p):
    """Everything that started this one, the nearest first."""
    out = []
    while p and len(out) < 40 and (p := above(p)) and p.pid not in [x.pid for x in out]:
        out.append(p)
    return out


class Addon:
    DO = {"ports"}
    PROMPT = """
    Servers a developer runs on this PC. Not for websites on the internet, Discord servers, or the firewall.
    {"do":"ports","act":"list"}                  which dev servers and databases run. "all":true adds every other program that listens
    {"do":"ports","act":"who","port":3000}       what is on that port, which project, how long, and whether others on the network can reach it
    {"do":"ports","act":"up","name":"api"}       is it running and how long, by the user's word for it: a project, vite, postgres, database
    {"do":"ports","act":"open","port":5173}      the local site in the browser. Without a port or "name" it takes the only one
    {"do":"ports","act":"free","port":8080}      stops what holds that port. The user is asked by it. No port known: list first
    It cannot start or restart anything: say so. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.halt = host, threading.Event()
        self.wire, self.asked = "tcp", {}       # asked: when the window of which program was asked to close
        self.root = re.split(r"[\\/](?:data[\\/])?addons[\\/]", str(host.here))[0]

    # ---- looking
    def programs(self):
        """Every program that listens, by its number: for TCP, or while self.wire says so, for UDP."""
        try:
            found = psutil.net_connections(self.wire)
        except (psutil.Error, OSError):
            raise RuntimeError("Windows did not tell me which programs listen")
        out = {}
        for c in found:
            if (self.wire == "udp" or c.status == psutil.CONN_LISTEN) and c.laddr:
                pid = c.pid or 0
                out[pid] = out.get(pid) or Program(pid)
                out[pid].at.setdefault(c.laddr.port, set()).add(c.laddr.ip)
        return out

    def on(self, n, all_=None):
        return [x for x in (self.programs() if all_ is None else all_).values() if n in x.at]

    def port(self, step, need=True):
        said = step.get("port")
        if said in (None, ""):
            if need:
                raise RuntimeError("say which port")
            return None
        n = spoken(said)
        if n is None:
            raise RuntimeError("that is no port number. They go from 1 to 65535")
        return n

    def about(self, x, which=None, age=True):
        """One program in one line. which: the ports that are asked about, or all."""
        which = set(x.at if which is None else which)
        old = f", up for {ago(time.time() - x.born)}" if age and x.born and x.pid > 4 else ""
        return f"{x.called} on {ports(which, 4)}{old}" + (", open to your network" if which & x.open else "")

    def fits(self, name, all_):
        """The programs somebody means by "the api", "vite" or "my shop project"."""
        said = re.sub(r"\bfront[ -]?end\b", "frontend", re.sub(r"\bback[ -]?end\b", "backend", re.sub(r"\bmy (?:sequel|sql)\b", "mysql", re.sub(r"\bdata base\b", "database", str(name).casefold()))))
        want = [w for w in re.findall(r"\w+", said) if w not in FILLER]
        dev = [x for x in all_ if x.sort in DEV]
        if not want:
            return [x for x in dev if x.sort in ("site", "web", "code")]

        def hits(x):
            has = [re.sub(r"\W", "", x.kind.casefold())] + re.findall(r"[^\W_]+", " ".join([x.kind, bare(x.file), *(pieces(x.cwd)[-3:] if x.folder else [])]).casefold())
            return all(any(h == w or len(w) > 2 and h.startswith(w) for h in has) for w in want)
        found = [x for x in all_ if hits(x)]
        if not found and len(want) > 1:         # "mongo db", "fast api", "post gres"
            want = ["".join(want)]
            found = [x for x in all_ if hits(x)]
        if not found and len(want) == 1:
            sort = dict(frontend="site", api="web", backend="web", database="data", databases="data", db="data").get(want[0])
            found = [x for x in dev if x.sort == sort] or [x for x in dev if USUAL.get(want[0]) in x.at]
        return found

    # ---- what can be asked
    def serve(self, step, window):
        self.halt.clear()
        self.wire = "tcp"
        act = str(step.get("act") or ("who" if step.get("port") else "list"))
        if act == "restart":
            raise RuntimeError("I can stop a server, but not start it again")
        if act not in ("list", "who", "up", "open", "free"):
            raise RuntimeError(f"ports cannot {clean(act)}")
        return getattr(self, "find" if act == "list" else act)(step)

    def find(self, step):
        all_ = self.programs().values()
        order = lambda x: (DEV.index(x.sort) if x.sort in DEV else 9, min(x.at))
        dev = sorted((x for x in all_ if x.sort in DEV), key=order)
        servers = sum(x.sort in ("site", "web", "code") for x in dev)
        out = [f"{servers} dev server{'s' * (servers != 1)} {'is' if servers == 1 else 'are'} running." if servers else "No dev server is running."]
        lines = [self.about(x) for x in dev[:6]]
        out += [f"{s[0].upper()}{s[1:]}." for s in lines] + [f"And {len(dev) - 6} more."] * (len(dev) > 6)
        if step.get("all") is True:
            rest = sorted((x for x in all_ if x.sort not in DEV), key=order)
            his = [x for x in rest if x.pid > 4 and x.p and not self.windows(x)]
            out += [f"Also listening: {listed([f'{x.name} on {ports(x.at, 2)}' for x in his], 6)}."] * bool(his)
            out += [f"{len(rest) - len(his)} part{'s' * (len(rest) - len(his) != 1)} of Windows listen{'s' * (len(rest) - len(his) == 1)} too."] * (len(rest) > len(his))
        return "\n".join(out)

    def who(self, step):
        n = self.port(step)
        found = self.on(n)
        if not found:
            self.wire = "udp"
            if not (found := self.on(n)):
                return f"Nothing is listening on port {n}."
        out = ["It is held over UDP, not over TCP as a web server would."] * (self.wire == "udp")
        for x in found:
            more = set(x.at) - {n}
            what = "Windows itself, perhaps for a web server such as IIS," if x.pid <= 4 else x.called
            out.append(f"{what[0].upper()}{what[1:]} is on port {n}" + (f", up for {ago(time.time() - x.born)}" if x.born and x.pid > 4 else "") + ". "
                       + ("Others on your network can reach it unless the firewall stops them." if n in x.open else "Only this PC can reach it.") + (f" It is on {ports(more, 3)} as well." if more and x.pid > 4 else ""))
        return "\n".join(out)

    def up(self, step):                         # no yes or no in front: he may have asked whether it is down
        n, all_ = self.port(step, need=False), list(self.programs().values())
        name = clean(step.get("name") or "dev server")
        found = [x for x in all_ if n in x.at] if n else self.fits(name, all_)
        if not found:
            dev = [x for x in all_ if x.sort in ("site", "web", "code")]
            return (f"Not running: nothing is listening on port {n}." if n else f"Not running: I see nothing on this PC that looks like {name}.") + (f" What runs: {listed([f'{x.called} on {ports(x.at, 2)}' for x in dev], 3)}." if dev else " No dev server is running.")
        return f"Running: {'. '.join(self.about(x, n and {n}) for x in found[:3])}." + f" And {len(found) - 3} more." * (len(found) > 3) + " I see that it is listening, not whether it answers."

    def open(self, step):
        n, all_ = self.port(step, need=False), list(self.programs().values())
        if n:
            found = {n: x for x in sorted(all_, key=lambda x: any(map(loopback, x.at.get(n, ())))) if n in x.at}       # of two, the one on localhost
            if not found:
                raise RuntimeError(f"nothing is listening on port {n}, so there is no page to open")
        else:
            some = self.fits(step["name"], all_) if step.get("name") else all_
            some = next((s for sort in ("site", "web", "code") if (s := [x for x in some if x.sort == sort])), [])      # with Vite and an API running, the site is Vite
            found = {k: x for x in some for k in x.at if k not in DEBUG}
            if not found:
                raise RuntimeError("I see no local site running on this PC")
            if len(found) > 1:
                raise RuntimeError(f"there are {len(found)}: {listed([f'{x.called} on port {k}' for k, x in sorted(found.items())], 4)}. Say which port")
        (n, x), = found.items()
        if x.sort == "data":
            raise RuntimeError(f"port {n} is {x.name}, a database. There is no page to open")
        if not any(loopback(ip) or ip in ("0.0.0.0", "::") for y in all_ for ip in y.at.get(n, ())):
            raise RuntimeError(f"what is on port {n} does not listen on localhost, only on a network address")
        if not browse(f"http://localhost:{n}"):
            raise RuntimeError("Windows did not open the browser")
        return f"Your browser has localhost {n}: {x.called}."

    # ---- freeing a port
    def windows(self, x):
        parts = [p.casefold() for p in pieces(x.exe)]
        return bare(x.file) in VITAL or len(parts) > 1 and parts[1] == "windows"

    def never(self, x):
        """Why this one is not ended, in a sentence, or nothing."""
        if x.pid <= 4:
            return "Windows itself holds it, perhaps for a web server such as IIS. That has to be stopped where it was started"
        if not x.p:
            return "the program that opened it has ended, and something it started still holds the port. I cannot see what, so close that yourself"
        if x.sort == "box":
            return "Docker holds it for a container. Stop the container instead" if x.kind == "Docker" else "it belongs to a program inside Linux on this PC. Stop it there"
        if self.windows(x):
            return f"{x.name} is a part of Windows"
        return self.others(x.p, x.name) or self.mine(x)

    def others(self, p, name):
        """Not his own program, or one that nobody can say it of."""
        me, whose = ask(psutil.Process().username), ask(p.username)
        if not whose or not me or ask(p.create_time) is None or not ask(p.exe):
            return f"Windows does not let me see whose program {name} is. It may run as administrator"
        return f"{name} belongs to another user of this PC or to Windows" if whose.casefold() != me.casefold() else ""

    def mine(self, x):
        me, up = psutil.Process(), line(x.p)
        ours = [me.pid, *(p.pid for p in line(me))]
        inside = lambda path: f"{path}\\".replace("/", "\\").casefold().startswith(f"{self.root}\\".replace("/", "\\").casefold())
        if x.pid in ours or inside(x.exe) or inside(x.cwd) and me.pid in [p.pid for p in up]:
            return "that is TerpPilot itself or a program it runs in"
        for p in up:
            name = bare(ask(p.name, ""))
            if name == "svchost" or p.pid in ours:      # the first also starts ordinary programs, and from the second on it is where TerpPilot comes from too
                break
            if name == "services":
                return f"{x.name} runs as a Windows service. Stop it in Windows' Services, or it comes back"
        return ""

    def tree(self, x):
        """The programs it started, and theirs. Windows' own helper for text windows ends by itself.
        One with a window of its own, such as the browser that a server opened, is his and stays, with all that belongs to it."""
        kids = ask(lambda: x.p.children(recursive=True))
        if kids is None:
            raise RuntimeError(f"Windows does not tell me what {x.name} started, so I left it alone")
        out, below = [], {x.pid}
        for p in kids:                          # the nearest first
            boss = above(p)                     # looked at once more: psutil also counts an old program whose starter's number was given to a later one
            if not boss or boss.pid not in below or windows_of(p.pid):
                continue
            below.add(p.pid)
            name = ask(p.name)
            if name is None and not p.is_running() or name and bare(name) == "conhost":
                continue
            why = f"{clean(name)} is a part of Windows" if name and bare(name) in VITAL else self.others(p, clean(name or "one of them"))
            if why:
                raise RuntimeError(f"I left it alone. {x.name} started other programs, and {why}")
            out.append(p)
        return out

    def state(self, n, x, all_):
        """All that the question is about. When any of it is different after the yes, the yes was for something else."""
        kids = self.tree(x)
        family = {x.pid, *(p.pid for p in kids)}
        return dict(id=x.id, file=x.file, kind=x.kind, folder=x.folder, kids={(p.pid, ask(p.create_time)) for p in kids}, ports=frozenset(k for y in all_.values() if y.pid in family for k in y.at)), kids, [y for y in all_.values() if y.pid in family]

    def question(self, n, x, kids, family, window):
        """What the yes is for, short enough that nothing of it is cut off. The rest of a long list stands below it on the card."""
        others, names = sorted({k for y in family for k in y.at} - {n}), [clean(ask(p.name, "?"), 20) for p in kids]
        data = "data" in [y.sort for y in family] + [kind(ask(p.name, ""), "", [])[1] for p in kids]
        gentle = window and not self.pushed(x)
        end = "Its window is asked to close, and nothing is forced before I ask you again" if gentle else "It is still open and is now ended by force" if window else "It is ended by force"
        end += ". DATABASE: its data can be damaged" if data else ". Your local AI stops" if x.sort == "model" else "" if gentle else ", unsaved work is lost"
        for most, long in ((3, 40), (2, 30), (1, 20), (0, 14)):
            also = f" and also {ports(others, most)}" if most and others else f" and {len(others)} other port{'s' * (len(others) != 1)}" if others else ""
            some = f" ({listed(list(dict.fromkeys(names)), most)})" if most and names else ""
            what = f'Stop {clean(x.name, 24)} ({clean(x.file, 24)})' + (f' in "{clean(x.folder, long)}"' if x.folder else "") + f" on port {n}{' (UDP)' * (self.wire == 'udp')}{also}" + (f", with {len(kids)} program{'s' * (len(kids) != 1)} it started{some}" if kids else "") + f". {end}"
            if len(what) <= 200:
                break
        else:
            raise RuntimeError("too much hangs on that program to ask about it in one question. Stop it where you started it")
        if len(others) <= most and len(set(names)) <= most and len(x.folder) <= long:
            return what, f"Port {n}"
        return what, f"All its ports: {', '.join(map(str, [n, *others]))}" + (f". Project: {x.folder}" if x.folder else "") + (f". Programs it started: {', '.join(names)}" if names else "")

    def free(self, step):
        n = self.port(step)
        all_ = self.programs()
        found = self.on(n, all_)
        if not found:                           # held all the same, only the other way
            self.wire = "udp"
            all_ = self.programs()
            if not (found := self.on(n, all_)):
                return f"Port {n} is free already."
        for x in found:                         # all of them first: ending one of two would free nothing
            if why := self.never(x):
                raise RuntimeError(f"I left port {n} alone: {why}")
        ids = {x.pid for x in found}
        found = [x for x in found if not ids & {p.pid for p in line(x.p)}]         # one that another one of them started goes with it
        ended = []
        try:
            for x in found:
                if ended and n not in getattr((all_ := self.programs()).get(x.pid), "at", ()):
                    continue                    # it ended along with the one before
                if told := self.one(n, x, all_):
                    return told + f" I had stopped {listed(ended)} before." * bool(ended)
                ended.append(x.called)
        except RuntimeError as e:
            raise RuntimeError(f"{e}. I had stopped {listed(ended)} before") if ended else e
        return self.freed(n, ended, {x.pid for x in found})

    def one(self, n, x, all_):
        """Ask about one program and end it. Says why when it was not ended."""
        seen, kids, family = self.state(n, x, all_)
        if self.host.approve(*self.question(n, x, kids, family, bool(windows_of(x.pid)))) is not True:
            return f"Left it. {x.called} is still on port {n}."
        if self.halt.is_set():
            raise RuntimeError(f"stopped, and {x.name} was not ended")
        all_ = self.programs()
        now = all_.get(x.pid)
        if now is None or n not in now.at or now.id != x.id:
            if not self.on(n, all_):
                return f"Port {n} is free. {x.name} had ended by itself."
            raise RuntimeError(f"port {n} belongs to another program now, so I did not end that. Ask me again")
        again, kids, _ = self.state(n, now, all_)
        if self.never(now) or again != seen:
            raise RuntimeError(f"{x.name} changed while I asked, so I did not end it. Ask me again")
        self.end(now, kids)

    def pushed(self, x):
        """Was its window asked to close a moment ago, and is it still there? Only then may it be ended by force."""
        return time.monotonic() - self.asked.get(x.id, -9999) < 600

    def end(self, x, kids):
        shown = windows_of(x.pid) if x.p.is_running() and not self.pushed(x) else []
        for handle in shown:
            shut(handle)
        until = time.monotonic() + GENTLE
        while shown and x.p.is_running() and time.monotonic() < until:
            if self.halt.wait(.05):
                raise RuntimeError(f"stopped. I had asked {x.name} to close, but forced nothing")
        if shown and x.p.is_running():          # it may show "Save changes?" right now
            self.asked[x.id] = time.monotonic()
            raise RuntimeError(f"I asked {x.name} to close, but it is still open. Look whether it asks you about saving. Tell me once more to free the port, and I ask you whether to end it by force")
        for p in [x.p, *kids]:                  # itself first, so that it does not start the others again
            try:
                p.kill()                        # psutil looks once more whether the number still belongs to the same program
            except psutil.NoSuchProcess:
                pass
            except (psutil.Error, OSError):
                if p is x.p:                    # Windows also refuses for one that is just ending
                    ask(lambda: psutil.wait_procs([p], timeout=1))
                    if ask(p.is_running, True):
                        raise RuntimeError(f"Windows did not let me end {x.name}, so everything is still running")
        ask(lambda: psutil.wait_procs([x.p, *kids], timeout=3))
        still = [clean(ask(p.name, "one program")) for p in [x.p, *kids] if ask(p.is_running, True)]
        if still:
            raise RuntimeError(f"{listed(dict.fromkeys(still), 3)} did not end, Windows did not let me")

    def freed(self, n, ended, old):
        """Look again, and for a moment: some programs are started again at once by the one that watches them."""
        until, clear = time.monotonic() + 3, 0
        while time.monotonic() < until and clear < 7:
            found = self.on(n)
            clear = 0 if found else clear + 1
            if [x for x in found if x.pid not in old and x.p]:
                break
            if self.halt.wait(.15):
                break
        found = self.on(n)
        if not found:
            return f"Port {n} is free. I stopped {listed(ended)}."
        back = next((x for x in found if x.pid not in old and x.p), None)
        raise RuntimeError(f"I stopped {listed(ended)}, but port {n} is taken again, now by {back.called}. Something starts it again by itself" if back else f"I stopped {listed(ended)}, but port {n} is not free yet")

    # ---- the user's words
    def quick(self, text, window):
        if len(text) > 90 or not GATE.search(text):
            return None
        for rule, act in ON:
            if m := rule.fullmatch(text):
                n = spoken(m[1])
                return dict(do="ports", act=act, port=n) if n and n > 79 else None        # "port five" may be the beginning of "five one seven three"
        if LIST.fullmatch(text):
            return dict(do="ports", act="list")
        if ALL.fullmatch(text):
            return dict(do="ports", act="list", all=True)
        if SITE.fullmatch(text):
            return dict(do="ports", act="open")
        m = UP.fullmatch(text)
        return dict(do="ports", act="up", name=m[1] or m[2]) if m else None

    def told(self, step):
        n = spoken(step.get("port"))
        at = f"port {n}" if n else ""
        return dict(who=f"Looked at {at or 'the ports'}", up=f"Looked whether {at or clean(step.get('name') or 'it')} is up", open=f"Opened {at or 'the local site'}", free=f"Freeing {at or 'a port'}").get(step.get("act"), "Looked at what is running")

    def stop(self):
        self.halt.set()

    def close(self):
        self.halt.set()


# What is certain without a model. Everything else is for the planner: "open port 3000" can also mean the firewall, "stop the server" does not say which.
GATE = re.compile(r"\bports?\b|\blocal ?host\b|\bservers?\b|\blocal (?:web ?)?site\b|\b(?:api|back ?end|front ?end|database|postgres|redis|mongo|mysql)\b")
P, L, IS = r"port (?:number )?", r"(?:https? )?(?:colon )?(?:slash slash )?local ?host (?:colon )?(?:port )?", r"(?:is|'s)"
SEE = r"(?:tell me |show me |check |see |look (?:at )?)?"
THING = r"((?:the |my )(?:(?:local )?(?:api|back ?end|front ?end|database)(?: server)?|(?:local )?dev(?:elopment)? server|local server|(?:vite|django|flask|node|next(?: js)?|rails) server)|postgres|redis|mongo(?: ?db)?|mysql)"
ON = [(re.compile(rule), act) for rule, act in (
    (rf"{SEE}(?:what(?: ?{IS}|s)?|who(?: ?{IS}|s)?|which (?:program|process|app|server) is)(?: (?:using|blocking|holding|hogging|occupying|taking(?: up)?)| (?:(?:running|listening|sitting) )?on) (?:{P}|{L})(.+?)", "who"),
    (rf"(?:is (?:there )?(?:anything|something) (?:(?:running|listening) )?(?:on|using) |check (?:on )?|look at ){P}(.+?)", "who"),
    (rf"(?:is ){P}(.+?) (?:free|in use|taken|used|available|busy|blocked|occupied)", "who"),
    (rf"how long has {P}(.+?) been (?:up|running|in use|open)", "who"),
    (rf"(?:free|free up|clear|release|unblock) {P}(.+?)", "free"),
    (rf"(?:kill|stop|end|quit|shut down) (?:(?:the (?:server|program|process|app|thing)|whatever(?: is|'s)?|what(?: is|'s)|everything|anything)(?: that is| that's)? (?:(?:running |listening |sitting )?on |using |blocking |holding ))?{P}(.+?)", "free"),
    (rf"(?:open|go to|show me|visit) (?:up )?{L}(.+?)(?: in (?:the|my) browser)?", "open"),
    (rf"open (?:the |my )?(?:local )?(?:site|page|app|website) on {P}(.+?)(?: in (?:the|my) browser)?", "open"))]
LIST = re.compile(r"(?:tell me |show me )?(?:what|which|list|show|show me)(?: all)?(?: of)?(?: the| my)? (?:dev(?:elopment)?|local) servers(?: (?:are|do i have))?(?: (?:currently|still))?(?: (?:running|up|on))?|(?:do i have|are there) any (?:dev|development|local) servers(?: still)? (?:running|up)|"
                  r"(?:what|which) servers are (?:still )?(?:running|up) on (?:this|my) (?:pc|computer|machine)")
ALL = re.compile(r"(?:tell me |show me )?(?:what|which) (?:local )?ports are (?:open|in use|taken|being used|used|busy|listening)(?: on (?:this|my) (?:pc|computer|machine))?|(?:list|show)(?: me)?(?: all)?(?: the| my)? (?:open|used|listening) ports|what(?: is|'s) listening on (?:this|my) (?:pc|computer|machine)")
SITE = re.compile(r"(?:open|show me|go to) (?:up )?(?:the|my) (?:local (?:dev )?(?:web ?)?site|local ?host|dev site)(?: in (?:the|my) browser)?")
UP = re.compile(rf"(?:is|check if) {THING}(?: is)?(?: still)? (?:up|running|up and running|down|alive)(?: on (?:this|my) (?:pc|computer|machine))?|how long has {THING} been (?:up|running)")
