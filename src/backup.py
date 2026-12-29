"""Backups that go on while TerpPilot is closed: "back up my documents to the external drive every Sunday at eight".

He hears what goes where and when, and nothing is set up before his yes. Then it is a task in Windows' own scheduler (scheduler.py), which starts a small
program of its own (copies.py). That one only ever adds: nothing is deleted there. What came of it is told by this program: soon if it is open, else at its next start.
"""
import contextlib
import ctypes as c
import datetime as dt
import json
import os
import platform
import re
import threading
import time
import uuid
from collections import Counter
from ctypes import wintypes as w
from pathlib import Path

import psutil

import copies
import late
import native
import pc
import scheduler
import tidy
import undo
import when
from pilot import No, Unsure
from pc import Trouble
from space import Sure
from system import listed, places, size

k = copies.k
NONE = c.c_void_p(-1).value
k.CreateFileW.argtypes, k.CreateFileW.restype = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p], c.c_void_p
k.DeviceIoControl.argtypes, k.CloseHandle.argtypes = [c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.POINTER(w.DWORD), c.c_void_p], [c.c_void_p]


# ---- the drives ------------------------------------------------------------------
def asks(letter, code, send, n):
    """A question to the drive itself. It needs no rights and reads nothing on it."""
    h = k.CreateFileW(f"\\\\.\\{letter}:", 0, 3, None, 3, 0, None)
    if h in (None, NONE):
        return None
    out, got = c.create_string_buffer(n), w.DWORD()
    ok = k.DeviceIoControl(h, code, send, len(send), out, n, c.byref(got), None)
    k.CloseHandle(h)
    return out.raw if ok else None


def disk(letter):
    """Which piece of hardware a letter is on: C and D can be one disk."""
    raw = asks(letter, 0x2D1080, b"", 12)
    return raw and raw[:8]


def letters():
    return [x for i, x in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if i > 1 and k.GetLogicalDrives() >> i & 1]


def outside():
    """The drives he can pull out: [(letter, name)]."""
    out = []
    for x in letters():
        kind = k.GetDriveTypeW(f"{x}:\\")
        usb = kind == 3 and (raw := asks(x, 0x2D1400, bytes(12), 40)) and int.from_bytes(raw[28:32], "little") == 7        # a big one says it is built in, but hangs on a USB cable
        if (kind == 2 or usb) and (v := copies.volume(f"{x}:\\")):          # a card reader without a card has a letter too
            out.append((x, v[1]))
    return out


# ---- his words -------------------------------------------------------------------
USUAL = dict(docs="documents", document="documents", files="documents", photos="pictures", photo="pictures", picture="pictures", images="pictures", video="videos", movies="videos", songs="music", recording="recordings", screenshot="screenshots", download="downloads")
ALL = {"everything", "all my files", "my files", "all my stuff", "my stuff", "all of my files", "all my folders", "my things"}
EVERYTHING = ("documents", "desktop", "pictures", "videos", "music")
CAN_MOVE = (*EVERYTHING, "downloads")               # what Windows can have in another place from one day to the next, above all when OneDrive takes it over
FOLDER = rf"(?:{'|'.join(sorted({*USUAL, *USUAL.values(), *EVERYTHING}, key=len, reverse=True))})"
MINE = rf"(?:all )?(?:of )?(?:my |the )?(?:new )?{FOLDER}(?: folder)?"
WHAT = rf"(?P<what>{'|'.join(ALL)}|{MINE}(?:(?: and)? {MINE})*)"
ONE = re.compile(r"\b(?:document|photo|picture|video|recording|screenshot|download)\b(?! folder)")
OUTSIDE = r"(?:(?:my |the |an? )?(?:(?:external|usb|portable|backup) (?:hard )?(?:drive|disk|stick|ssd)|(?:thumb|flash) drive|usb|stick))"
TO = rf"(?: (?:to|on|onto|in|into) (?P<to>{OUTSIDE}|(?:the |my )?(?:drive )?[c-z](?: drive)?))?"
MAKE = re.compile(rf"(?:(?P<b>back ?up|(?:make|do|create|set up|schedule) (?:a )?backups? of)|copy) {WHAT}{TO}(?: now| right now| again)?")
GATE = re.compile(r"\bback(?:ing)? ?ups?\b|\bbacked up\b|\bcopy\b|\bjobs?\b|\bschedul\w+|^(?:run|start) it\b")
THINGS = r"(?:backups?|scheduled (?:jobs|tasks|backups))"
LIST = re.compile(rf"(?:what|which) {THINGS} (?:do i have|are there|have i (?:got|set up)|are (?:set up|on))|(?:list|show|show me|tell me|what are) (?:all )?(?:my |the )?{THINGS}|"
                  r"when (?:was|is|did|does|will) (?:my |the )?(?:last |next )?backup(?: run)?|did (?:my |the )?(?:last )?backups? (?:work|run|go through|finish|happen)|(?:is|are) (?:my |all my )?(?:stuff|files|documents|pictures|everything) backed up|(?:how|what) (?:is|are|about) (?:my |the )backups?")
PLANNED = re.compile(r"what(?:'s| is) (?:on my schedule|scheduled)|(?:list|show|show me) (?:all )?(?:my |the )?schedules?|(?:what|which) schedules (?:do i have|are there|have i got)")
OFF = re.compile(r"(?:(?:stop|quit) backing up|(?:stop|cancel|delete|remove|end|drop|turn off) (?:(?P<all>all)(?: of)? )?(?:the |my |that |this )?(?:(?P<a>[\w ]+?) )?(?:backups?|scheduled (?:backup|job)s?|(?P<job>job))(?: (?:of|for))?)(?: (?P<b>.+))?")
NOW = re.compile(r"(?:run|do|start|make) (?:the |my |that |a )?(?:(?P<a>[\w ]+?) )?backup(?: (?:of |(?=to ))(?P<b>.+?))?(?: (?:now|right now|right away|again))?")
VERIFY = re.compile(r"(?:check|verify) (?:the |my )?(?:(?P<a>[\w ]+?) )?backup(?: (?:of |(?=to ))(?P<b>.+))?")
IT = re.compile(r"(?:run|start) it(?: now| right away)?")
ABOUT = re.compile(r"(?i)back(?:ed|ing)?[ -]?up|\bcopy\b.*\b(?:every|daily|weekly)\b")
SMALL = set("my the of all to and folder every backup backups on at drive that a external usb".split())
HOURS = dict(morning="at 9 am", night="at 10 pm", tonight="at 10 pm")           # nobody said when exactly. The question names it


def time_in(text):
    """The days and the time in these words, if they are nothing else. "Every Sunday" is in the evening, when the PC is on."""
    text = re.sub(r"^(?:weekly|every week|once a week)(?: on| every)?(?= (?:mon|tues|wednes|thurs|fri|satur|sun)days?\b)", "every", text)          # he names the day himself
    text = re.sub(r"^(?:weekly|every week|once a week)\b", "every sunday", dict(nightly="every night").get(text, text))
    text = re.sub(r"^once a day\b", "every day", text)
    for more in ("", " " + next((HOURS[x] for x in text.split() if x in HOURS), "at 7 pm")):
        if (got := when.read(text + more)) and (step := when.meant(got, False, False, dt.datetime.now())):
            return None if "every" in step else step
    return None


def parted(text):
    """The request and its time, which stands behind it or in front."""
    x = text.split()
    for i in range(1, len(x)):
        if x[i] in ("every", "daily", "weekly", "nightly", "each", "on", "at", "tomorrow", "tonight", "once", "weekdays", "next", "this") and (got := time_in(" ".join(x[i:]))):
            return " ".join(x[:i]), got
    for i in range(1, len(x)):
        if x[i] in ("back", "backup", "copy", "make") and (got := time_in(" ".join(x[:i]))):
            return " ".join(x[i:]), got
    return text, {}


def bare(text):
    return {USUAL.get(x, x) for x in re.findall(r"[^\W_]+", str(text or "").casefold())} - SMALL


def hour(d):
    return f"{d:%I:%M %p}".lstrip("0").replace(":00", "")


def moment(at):
    """A time as people say it."""
    d = at if isinstance(at, dt.datetime) else dt.datetime.fromtimestamp(at)
    days = (d.date() - dt.date.today()).days
    day = {-1: "yesterday", 0: "today", 1: "tomorrow"}.get(days) or ("on " + d.strftime("%A") if 0 < days < 7 else f"on {d:%A, %B} {d.day}")
    return f"{day} at {hour(d)}"


def starts(p):
    """The day and hour of a plan that runs once."""
    return dt.datetime.fromisoformat(f"{p['on']}T{p['at']}")


def valid_time(p):
    """A stored plan runs immediately, on a date, or on weekdays. Never interpret a bad day as a Python list index."""
    days, on, at = p.get("days"), p.get("on"), p.get("at")
    if days is None and on is None and at is None:
        return True
    if not isinstance(at, str):
        return False
    if days is not None and (not isinstance(days, list) or any(type(d) is not int or not 0 <= d <= 6 for d in days)):
        return False
    if days:
        dt.datetime.strptime(at, "%H:%M")       # accept the same clocks as rhythm()
        return on is None
    # Older one-off plans could have a numeric YYYYMMDD date. starts() knows both forms.
    return type(on) in (str, int) and starts(p).tzinfo is None


def rhythm(p):
    """When a plan runs, in words."""
    if p.get("days"):
        name = {(0, 1, 2, 3, 4, 5, 6): "every day", (0, 1, 2, 3, 4): "on weekdays", (5, 6): "on weekends"}.get(tuple(p["days"])) or "every " + listed(scheduler.DAYS[d] for d in p["days"])
        return f"{name} at {hour(dt.datetime.strptime(p['at'], '%H:%M'))}"
    return "once, " + moment(starts(p)) if p.get("on") else "once"


def some(n, what, many=""):
    return f"{n:,} {what if n == 1 else many or what + 's'}"


# ---- the add-on -------------------------------------------------------------------
class Backup:
    DO = {"backup"}
    PROMPT = '''{"do":"backup","what":"documents","to":"E:","days":["sun"],"at":"19:00"}  copies on a schedule'''
    MORE = 'The backup step runs also while you are closed, and asks him itself. what: folders by name or path, a list if several. to: a drive, "external drive" or a folder. days as in a schedule, or "on" with a date; without a time: once, now. Or "act": list, verify (compare a saved backup with the originals, read only), now (run one that is set up) or drop, with what. After it done without expect or say.'

    def __init__(self, host, windows=None, wait=4):
        self.host, self.dir, self.tasks, self.bell = host, Path(host.data) / "backups", windows or scheduler.Tasks(host.data, "Backup"), getattr(host, "bell", lambda kind: None)("backup")
        self.recent = None                     # the plan we just offered to run
        self.lock, self.over, self.stir, self.thread, self.near, self.wait, self.checked = threading.RLock(), threading.Event(), threading.Event(), None, 0, wait, 0       # near: when he last heard about them, for "run it now" and "stop that job"
        self.plans, self.unread = {}, {f.stem: False for f in (self.dir.glob("*.json") if self.dir.is_dir() else ()) if f.stem.isdigit()}         # unread: {number: is it damaged}
        self.fetch()
        for id in self.unread:
            self.host.log("note", text=f"backup {id}.json cannot be read")
        if self.plans or self.unread:
            self.watch()

    # ---- the files ---------------------------------------------------------------
    def fetch(self, *, damaged=False):
        """The plans that are not read yet. One that cannot be read must not take the others with it, and one that another program holds is tried again at every look: it is not gone."""
        with self.lock:
            bad = {}
            for id in [x for x, broken in self.unread.items() if broken == damaged]:
                try:
                    if (text := pc.bytes_of(self.dir / f"{id}.json")) is not None:
                        plan = json.loads(text.decode("utf-8"))
                        if not isinstance(plan, dict) or str(plan.get("id")) != id or not {"what", "where", "from", "root", "below"} <= plan.keys():
                            raise ValueError
                        if not isinstance(plan["from"], list) or not plan["from"] or not all(isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) and x for x in pair) for pair in plan["from"]):
                            raise ValueError
                        if not valid_time(plan):
                            raise ValueError
                        self.plans[id] = plan
                    del self.unread[id]
                except Trouble:
                    self.unread[id] = False     # a previously damaged file may be held open while being repaired
                except (ValueError, LookupError, TypeError, RecursionError):
                    self.unread[id] = True
                    if damaged:
                        bad[id] = text
            return bad

    def aside(self, id, expected):
        """On Windows rename fails if the destination exists. Never overwrite an earlier recovery or unlink a new plan."""
        path = self.dir / f"{id}.json"
        # A plan number can be reused before the Windows clock ticks again.
        kept = self.dir / f"{id}.unreadable.{time.time_ns()}.{uuid.uuid4().hex}.json"
        if kept.exists():
            raise FileExistsError(kept)
        path.rename(kept)
        try:
            same = kept.read_bytes() == expected
        except OSError:
            if not path.exists():
                kept.rename(path)
            raise
        if path.exists():
            return False                       # a replacement has already arrived
        if not same:
            kept.rename(path)                  # the repair won the race with the rename
            return False
        return True

    def spoiled(self):
        """What he hears about plans that nobody can read any more. Once: then they go, from Windows' list as well."""
        with self.lock:
            gone = []
            # The first read can be at startup, long before he asks about his backups.
            for id, original in self.fetch(damaged=True).items():
                try:
                    if not self.aside(id, original):
                        self.unread[id] = False
                        self.fetch()
                        continue
                except OSError:
                    continue                   # keep the number reserved, and retry without dropping the task
                with contextlib.suppress(OSError):
                    self.tasks.drop(id)
                    (self.dir / f"{id}.result.json").unlink(missing_ok=True)
                gone.append(id)
                del self.unread[id]
        many = len(gone) > 1
        return f"The {'plans' if many else 'plan'} for {len(gone) if many else 'one'} of your backups {'are' if many else 'is'} damaged, so {'they do' if many else 'it does'} not run any more. Set {'them' if many else 'it'} up again." if gone else ""

    def save(self, p):
        self.dir.mkdir(parents=True, exist_ok=True)
        copies.write(self.dir / f"{p['id']}.json", p)

    def came(self, p):
        """What the last run wrote down."""
        try:
            result = json.loads((self.dir / f"{p['id']}.result.json").read_text("utf-8"))
            return result if isinstance(result, dict) and "began" in result else {}
        except (OSError, ValueError):
            return {}

    def clear(self, p):
        self.plans.pop(str(p["id"]), None)
        for end in (".json", ".result.json", ".new", ".result.new"):
            (self.dir / (str(p["id"]) + end)).unlink(missing_ok=True)

    def there(self):
        """What Windows has of ours, or None if it does not say."""
        try:
            return self.tasks.list()
        except OSError as e:
            self.host.log("note", text=f"backup: {e}"[:200])
            return None

    # ---- the steps ---------------------------------------------------------------
    def serve(self, step, window):
        offered = getattr(step, "offered", None)
        if offered and (offered is not self.recent or self.plans.get(str(offered["id"])) is not offered or time.time() - offered["made"] >= 600):
            raise Unsure("which backup do you mean?")
        self.recent = None
        do = dict(make=self.make, list=self.list, verify=self.verify, now=self.now, drop=self.drop).get(str(step.get("act") or "make").casefold())
        if not do:
            raise Trouble(f"there is no {step.get('act')!r} for a backup; there is list, verify, now and drop")
        try:
            text = do(step)
        except No:                              # to Python that is an OSError as well
            raise
        except OSError as e:
            raise Trouble((e.strerror or str(e))[:150])
        except Trouble as e:
            if isinstance(step, Sure) and not getattr(e, "certain", False):
                raise Unsure(str(e))            # his words alone were not enough: a brain may find what he means, or asks him
            raise
        self.near, me = time.time(), self.host.terppilot
        step["aloud"], me.report = True, " ".join(filter(None, (getattr(me, "report", ""), text)))
        return text

    def yes(self, step, what, item):
        if self.host.approve(what, item):
            return True
        if not isinstance(step, Sure):
            raise No("you said no")
        return False

    def usual(self):
        return {os.path.realpath(p) for some in self.host.addons["system"].files.places.values() for p in some}

    def folders(self, what):
        """The full paths of what he wants copied."""
        system = self.host.addons.get("system")
        if system is None:
            raise Trouble("that needs the part called Windows and files, and it is switched off")
        with contextlib.suppress(OSError):
            system.files.places.update(places())          # they can have moved since the start
        one = bool(re.search(r"[\\/]", str(what)))
        with contextlib.suppress(Trouble):
            one = one or not isinstance(what, list) and bool(system.files.where(str(what or "")))            # "Research and Development" is one folder, if he has one of that name
        out = []
        for name in what if isinstance(what, list) else [what] if one else re.split(r",\s*(?:and )?| and ", str(what or "")):
            name = str(name).strip()
            if name.casefold() in ALL:
                out += [p for x in EVERYTHING for p in system.files.places.get(x, [])]
            elif name := re.sub(r"^(?:all )?(?:of )?(?:my |the )?(?:new )?| folder$", "", name, flags=re.I):
                out += system.files.where(USUAL.get(name.casefold(), name))
        out = [p for p in dict.fromkeys(os.path.realpath(p) for p in out) if os.path.isdir(p)]
        out = [p for p in out if not any(p != q and Path(p).is_relative_to(q) for q in out)]           # his videos can be in his documents
        for p in map(Path, out):
            if p.parent == p or p == Path(os.path.realpath(Path.home())) or p.is_relative_to(os.environ.get("SystemRoot") or "C:\\Windows"):
                raise Trouble(f"{p} is more than a backup of files can do. Name the folders in it that matter")
        if not out:
            raise Trouble("I did not hear which folder to back up")
        return out

    def target(self, to):
        """The drive or folder he named, what tells that drive from others, and how it is called."""
        literal = str(to or "").strip().strip("\"'")
        name = re.sub(r"^(?:my|the|an?) ", "", literal, flags=re.I)
        letter = re.fullmatch(r"(?:drive )?([a-z])(?: drive|:[\\/]?)?", name, re.I)
        volumes = {} if letter or not name or re.search(r"[\\/]", name) else {x: v for x in letters() if (v := copies.volume(f"{x}:\\")) and v[1]}
        called = [x for x, v in volumes.items() if v[1].casefold() == literal.casefold()] or [x for x, v in volumes.items() if v[1].casefold() == name.casefold()]
        if letter:
            root = letter[1].upper() + ":\\"
        elif len(called) > 1:
            raise Trouble(f"more than one drive is called {literal}. Name its letter")
        elif len(called) == 1:
            root = called[0] + ":\\"
        elif not name or re.fullmatch(OUTSIDE, name.casefold()):
            out = outside()
            if len(out) != 1:
                names = listed(f"{n or 'one without a name'} ({x}:)" for x, n in out)
                e = Trouble("where should the copies go? Name a drive or a folder" if not name else f"there are {len(out)} external drives: {names}. Say which one" if out else "I see no external drive. Plug it in and say it again")
                e.certain = bool(name)          # nobody can find what is not plugged in
                raise e
            root = out[0][0] + ":\\"
        else:
            root = os.path.realpath(name if re.match(r"[a-z]:[\\/]|\\\\", name, re.I) else self.host.addons["system"].files.where(name)[0])
        if not os.path.isdir(root):
            raise Trouble(f"there is no {'drive ' + root[0] if letter else 'folder ' + root}")
        whole = Path(root).parent == Path(root)
        if not whole and tidy.windows_own(root):
            raise Trouble(f"{root} belongs to Windows and the programs. Name another place for the copies")
        number, label = copies.volume(root) or (0, "")
        if called and (not number or (number, label) != volumes[called[0]]):
            raise Trouble("the drive changed while I checked it. Name the drive again")
        return root, [number, label], root if not whole or root[1:2] != ":" else f"{label} ({root[:2]})" if label else f"drive {root[0]}"

    @staticmethod
    def times(step):
        """dict(at, days) or dict(at, on), or nothing for once, now."""
        at, days, on = str(step.get("at") or ""), step.get("days"), step.get("on")
        if step.get("every") or step.get("in"):
            raise Trouble("a backup goes by days of the week and a time, such as every day at 19:00")
        if not (at or days or on):
            return {}
        out = dict(at=when.on_clock(at or "19:00"))
        if not out["at"]:
            raise Trouble("it needs a time, such as 19:00")
        if days or not on:
            out["days"] = when.week(days or "daily")
            if not out["days"]:
                raise Trouble("it needs days of the week, such as mon")
            return out
        try:
            over = starts(dict(out, on=on)) <= dt.datetime.now()
        except ValueError:
            raise Trouble("that is not a date")
        if over:
            raise Trouble("that time is already over")
        return dict(out, on=on)

    def make(self, step):
        folders, at = self.folders(step.get("what")), self.times(step)
        if not step.get("to") and not at and (same := [p for p in self.plans.values() if set(folders) <= {f for f, _ in p["from"]}]):
            exact = [p for p in same if len(p["from"]) == len(folders)]          # "my documents" does not ask for the pictures as well
            if len(exact) != 1:
                raise Trouble(f"which backup do you mean? There is {'; '.join(self.line(p) for p in exact or same)}")
            return self.go(exact[0])
        root, drive, where = self.target(step.get("to"))
        net = lambda path: path.startswith("\\\\")
        who, whole = os.environ.get("USERNAME"), Path(root).parent == Path(root) or net(root)
        place = lambda number, path: f"{number}|{os.path.normcase(path if net(path) or not number else path[2:])}|"          # one place for copies: the drive by its number, because another one can come with the same letter
        here = [p for p in self.plans.values() if place((p.get("drive") or [0])[0], p["root"]) == place(drive[0], root)]
        # two PCs can share a drive or a folder, and so can two people on one PC. A plan that was made without a folder of its own there keeps its place
        below = min(here, key=lambda p: not {f for f, _ in p["from"]} & set(folders))["below"] if here else f"Backup of {platform.node() or 'this PC'}" + (f" ({who})" if who else "")
        base, names, pairs = os.path.join(root, below) if below else root, {copies.EARLIER.casefold()}, []
        spot = place(drive[0], base)
        try:
            ever = json.loads((self.dir / "names").read_text("utf-8"))          # {folder: what its copy is called}, also of backups that are over: their copies are still there. And {place|folder: the same}, for where it really is
        except (OSError, ValueError):
            ever = {}
        ours = {**{x[len(spot):]: n for x, n in ever.items() if x.startswith(spot)}, **{f: n for p in here if p["below"] == below for f, n in p["from"]}}         # what this program has put there
        names |= {n.casefold() for n in [*ever.values(), *ours.values()]}         # two folders of one name must not end up in one, also when they come from two plans
        free = lambda x: not any(copies.look(os.path.join(base, *way, x)) for way in ((), (copies.EARLIER,)))          # what lies there and is not ours is never touched, whoever it belongs to
        for f in folders:
            if Path(base).is_relative_to(f) or Path(f).is_relative_to(base if whole else root):
                raise Trouble(f"{os.path.basename(f)} and its copies would be in one another. Name another place for the copies")
            name = ours.get(f) or (x if (x := ever.get(f)) and free(x) else next(x for n in range(1, 99) if (x := os.path.basename(f) + f" {n}" * (n > 1)).casefold() not in names and free(x)))
            names.add(name.casefold())
            pairs.append([f, name])
        what = ", ".join(n for _, n in pairs[:-1]) + " and " * (len(pairs) > 1) + pairs[-1][1]
        again = lambda p: p["from"] == pairs or p.get("moved") and all(f in folders or p["moved"].get(p["usual"].get(f)) in folders for f, _ in p["from"])          # also with the new place of what has moved
        old = next((p for p in here if (p.get("days") if at.get("days") else not self.ahead(p)) and again(p)), None)        # the same with another time takes its place, and so does one that did not work
        usual = {os.path.realpath(x): n for n in CAN_MOVE for x in self.host.addons["system"].files.places.get(n, [])[:1]}
        p = dict(id=int(old["id"]) if old else max([int(x) for x in {*self.plans, *self.unread}] or [0]) + 1, what=what, where=where, root=root, below=below, drive=drive, made=time.time(), bell=bool(self.bell), usual={f: usual[f] for f in folders if f in usual}, **{"from": pairs}, **at)
        p.update({x: old[x] for x in ("told", "good", "cloud", "newer") if old and x in old})        # what he has heard about it already
        old = old if old and self.ahead(old) else None
        far = [f for f in folders if f not in self.usual()]
        item = [f"From {listed(far)}"] * bool(far) + [f"The copies go into {base}", "Nothing you have there is deleted, and of a file that changes the version before is kept"] + ["It also runs while TerpPilot is closed"] * bool(at)
        if old:
            item.append(f"Until now it was {rhythm(old)}")
        if root[1:2] == ":" and any(f[0].upper() == root[0].upper() or disk(f[0]) and disk(f[0]) == disk(root[0]) for f in folders):
            item.append("It is the same disk, so this does not help if that disk breaks")
        if not self.yes(step, f"Back up {what} to {where}, {rhythm(p)}" + ", now" * (not at), ". ".join(item)):
            return "Okay, nothing is set up."
        with self.lock:
            before = "" if at else self.before(p)
            self.put(p)
            copies.write(self.dir / "names", {**ever, **dict(pairs), **{spot + f: n for f, n in pairs}})
        undo.note(self.host, "setting", f"{what}: {'backed up as before' if old else 'not backed up any more'}. The copies that are there stay.", lambda: self.back(p, old))
        if not at:
            return before + self.go(p)
        if p.get("days"):
            self.recent = p
        return f"Done. {what} will be backed up {rhythm(p)}" + f", the first time {moment(p['next'])}. Say run it now, and I do it right away." * bool(p.get("days")) + "." * (not p.get("days"))

    def put(self, p):
        """In our files and on Windows' list, and there it is read back. Never half of it."""
        had, now = self.plans.get(str(p["id"])), dt.datetime.now()
        at = starts(p) if p.get("on") else dt.datetime.combine(now.date(), dt.time.fromisoformat(p["at"])) if p.get("days") else None
        if at and p.get("days") and at <= now:
            at += dt.timedelta(1)               # Windows counts from here. Today's time is over, and that is not one it missed
        command = [scheduler.quiet(), str(Path(copies.__file__).resolve()), str((self.dir / f"{p['id']}.json").resolve())]
        try:
            self.save({x: y for x, y in p.items() if x != "gone"})
            self.tasks.put(p["id"], scheduler.xml(command, f"Backs up {p['what']} to {p['where']}. To end it, tell TerpPilot: stop my backup.", p.get("days"), at))
            there = self.tasks.list().get(str(p["id"]))
            if not there or not there["on"] or at and not there["next"]:
                raise OSError("Windows' scheduler did not keep it, so no backup is set up")
        except OSError:
            with contextlib.suppress(OSError):
                self.save(had) if had else self.clear(p)
                had or self.tasks.drop(p["id"])
            raise
        p.pop("gone", None)
        p["next"] = (there["next"] or now).timestamp()
        self.plans[str(p["id"])] = p
        self.watch()

    @staticmethod
    def ahead(p):
        """Will it run again by itself?"""
        return bool(p.get("days") or p.get("on") and starts(p) > dt.datetime.now())

    def back(self, p, old=None):
        with self.lock:
            if old:
                return self.put(old)
            r = self.came(p)
            cut = r and "ended" not in r
            self.tasks.drop(p["id"])
            self.clear(p)
        for _ in range(20 if cut else 0):       # it was ended in the middle: the file it was at is half a file, and nobody will come back for it
            with contextlib.suppress(copies.Away, OSError):
                half = copies.long(os.path.join(copies.find(p)[1], copies.part(p)))
                if not self.alive(r):
                    return os.path.lexists(half) and os.remove(half)
            time.sleep(.1)

    def go(self, p):
        """Now, not only when its time comes. Windows starts it here too, so it goes on when TerpPilot is closed."""
        r = self.came(p)
        if r and "ended" not in r and self.alive(r):
            return f"The backup of {p['what']} is running already."
        with self.lock:
            before = self.before(p)
        if not self.tasks.run(p["id"]):
            raise Trouble(f"the backup of {p['what']} is not in Windows' scheduler any more. Set it up again")
        with self.lock:
            p["asked"] = True
            self.save(p)
        self.watch()
        return before + f"The backup of {p['what']} has started. I tell you when it is done."

    def before(self, p):
        """What came of the run before, if he has not heard it yet. Else it would be taken for what comes of the new one."""
        r = self.came(p)
        return self.heard_of(p, r) + " " if r.get("ended") and r["ended"] != p.get("told") else ""

    @staticmethod
    def line(p):
        return f"{p['what']} to {p['where']}, {rhythm(p)}"

    @staticmethod
    def destinations(every, text):
        """A saved name first, including its article. A live drive is identified by its volume number.

        The second result allows a drive request to span folders on that volume.
        """
        name = text.strip().strip("\"'").casefold()
        if not name:
            return [], False
        if re.search(r"[\\/]", name):
            return [p for p in every if Path(p["root"]) == Path(name)], False

        def named(label):
            def matches(p):
                where = p["where"].casefold()
                return label in (Path(p["root"]).name.casefold(), where, re.sub(r" \([a-z]:\)$", "", where))
            return [p for p in every if matches(p)]

        short = re.sub(r"^(?:the|my|an?) ", "", name)
        if m := re.fullmatch(r"(?:drive )?([a-z])(?: drive|:)?", short):
            letter, label = m[1].upper(), None
        elif exact := named(name) or (short != name and named(short)):
            return exact, False
        elif re.fullmatch(OUTSIDE, name):
            drives = outside()
            if len(drives) != 1:
                return [], False
            letter, label = drives[0]
        else:
            return [], False
        volume = copies.volume(f"{letter}:\\")
        if not volume or not volume[0] or label is not None and volume[1] != label:
            return [], False
        return [p for p in every if (p.get("drive") or [0])[0] == volume[0] and p["root"][1:2] == ":"], True

    def pick(self, step):
        """The one he means, by its folders, its drive or its days."""
        what, every = step.get("what"), list(self.plans.values())
        if not every or not step.get("to") and str(what).casefold() == "all":
            return every

        def title(text):
            return re.findall(r"[^\W_]+", str(text).casefold().removeprefix("my ").removeprefix("the "))

        def matches(p, source, targeted, literal=False):
            # A folder in the destination or in a parent path is not a source. Never silently include another source.
            asked = title(source or "")
            if asked and asked == title(listed(n for _, n in p["from"])):
                return True                    # the complete name, including "Documents and Documents 2"
            if literal:
                return asked == title(listed(os.path.basename(f) for f, _ in p["from"]))
            want = bare(source)
            folders = want & {*CAN_MOVE, "recordings", "screenshots"}
            names = [bare(p.get("usual", {}).get(f) or os.path.basename(f)) for f, _ in p["from"]]
            sources = set().union(*names)
            if sum(USUAL.get(x, x) in folders for x in asked) > len(folders):
                return False                   # two named sources cannot become one by dropping repeated words
            if targeted and asked and asked != ["all"] and want != sources:
                return False                   # the destination cannot supply missing words in the source
            if folders or want & sources:
                if not folders <= sources <= want:
                    return False
                if len({frozenset(n) for n in names}) < len(names):
                    # One Windows name can mean both OneDrive and the local folder. A namesake elsewhere is not one of them.
                    extra = want - folders
                    if not folders or extra and (any(asked == title(n) for _, n in p["from"]) or not extra <= bare(f"{p['where']} {rhythm(p)}")):
                        return False
                    system = self.host.addons.get("system")
                    known = system.files.places if system else {}
                    return {os.path.normcase(f) for f, _ in p["from"]} == {os.path.normcase(os.path.realpath(f)) for n in folders for f in known.get(n, ())}
                if len(names) > len(sources):
                    return False
            return want - folders <= bare(f"{self.line(p)} {' '.join(f for f, _ in p['from'])}")

        # "Ready to Ship" can be a folder. Try the whole name and each possible split.
        # if two readings name different backups, neither gets the other's permission.
        splits = list(re.finditer(r"(?i)(?<!\S)to\s+", what)) if isinstance(what, str) and not getattr(step, "offered", None) else []
        choices, drive = self.destinations(every, str(step["to"])) if step.get("to") else (every, False)
        hit = [p for p in choices if matches(p, what, bool(step.get("to")), literal=bool(splits))]
        for split in splits:
            source, dest = what[:split.start()].strip(), what[split.end():]
            there, _ = self.destinations(every, dest)
            hit.extend(p for p in choices if p not in hit and p in there and matches(p, source, True))
        many = step.get("all") and not splits and (not step.get("to") or drive or len({p["root"] for p in hit}) == 1)
        if not hit or len(hit) > 1 and not many:
            raise Trouble(f"which one? There is {'; '.join(self.line(p) for p in every)}")
        return hit

    def now(self, step):
        hit = self.pick(step)
        return " ".join(self.go(p) for p in hit) or "No backup is set up yet. Say what to back up, where to and when."

    def verify(self, step):
        hit = self.pick(step)
        if len(hit) != 1:
            return "Name one backup to check." if hit else "No backup is set up to check."
        p, check = hit[0], self.host.terppilot.check
        if self.moved(p):
            return "A folder has moved since the backup was set up. I could not check it."
        counts, left, links = Counter(), [], []
        try:
            check()
            root, base = copies.find(p)
            for top, name in p["from"]:
                try:
                    # Do not count tentative matches if a folder moved or became a link during the read.
                    pair = Counter(copies.verify(top, base, name, left, links, check, root=root))
                    counts.update(pair)
                except OSError:
                    counts["unreadable"] += 1
            check()
            if copies.find(p)[0] != root:
                raise copies.Away()
        except copies.Away:
            return "I could not check the backup. The drive is not connected or its folder is gone."
        if p.get("days") and p.get("made"):
            self.recent = p
        if not counts and not left and not links:
            return "I found no original files to check."
        counts["unreadable"] += len(left)
        matches = some(counts.pop("match", 0), "match", "matches")
        rest = [f"{n:,} {why}" for why, n in counts.items() if n]
        if links:
            rest.append(some(len(links), "link skipped", "links skipped"))
        return f"I found {listed([matches, *rest])}. Nothing was changed."

    def drop(self, step):
        hit = self.pick(step)
        if not hit:
            return "There is no backup set up, so there is nothing to stop."
        if not self.yes(step, f"Stop backing up {'; '.join(self.line(p) for p in hit)}", "The copies that are there stay"):
            return "Okay, it goes on as before."
        with self.lock:
            current = self.pick(step)
            if len(current) != len(hit) or any(a is not b for a, b in zip(current, hit)):
                raise Trouble("the backup changed while I asked, so I left it alone")
            still = [p for p in hit if self.ahead(p)]
            for p in hit:
                self.back(p)
            if {str(p["id"]) for p in hit} & set(self.tasks.list()):
                raise Trouble("Windows' scheduler did not let go of it")

        def back():
            with self.lock:
                now = [p for p in still if self.ahead(p)]
                for p in now:
                    self.put(p)
            late = [f"The time for the backup of {p['what']} is over by now, so it does not run. Say back it up now." for p in still if p not in now]
            if not now:                         # he must not count on copies that nobody makes
                raise undo.Left(" ".join(late)) if late else undo.Gone("That backup was not going to run again, so there is nothing to put back.")
            return late
        undo.note(self.host, "setting", f"{'; '.join(self.line(p) for p in hit)}: backed up as before.", back)
        return f"Done. No more backups of {'; '.join(p['what'] for p in hit)}. The copies that are there stay."

    def list(self, step):
        self.fetch()
        damage = self.spoiled()
        habits, now = self.host.addons.get("habits"), self.there() if self.plans else {}
        out = [f"{self.line(p)}. {self.last(p, now)}".strip() for p in self.plans.values()] + list(filter(None, [damage]))
        if any(self.unread.values()):
            out.append("A damaged backup plan could not be put aside. Its file and task were kept.")
        if False in self.unread.values():
            out.append("The plan for one of your backups cannot be read right now, because another program holds it.")
        if not step.get("jobs") and (once := self.once(always=not out)):
            out.append(once + " Nothing is set up to run again." * (not out))
        if step.get("jobs") and habits and not (rest := habits.tell_list({}, None)).startswith("Nothing"):
            out.append(rest.rstrip(".") + ".")          # his timers, schedules and what is watched for: he asked for all of it
        return " ".join(out) or "No backup is set up. Say for example: back up my documents to the external drive every Sunday."

    def once(self, always):
        """The last one that was for once only. Its plan is gone, and he can still ask how it went. always: also when that is long ago."""
        try:
            d = json.loads((self.dir / "once").read_text("utf-8"))
            return self.words(d, d["run"]) if always or time.time() - d["run"]["ended"] < 2 * 86400 else ""
        except (OSError, ValueError, KeyError, TypeError):
            return ""

    @staticmethod
    def missed(p, r, t):
        """Windows tried to start it, but it wrote nothing. The very first start can be in the same second as the plan."""
        if t and t["last"] and not t["running"]:
            at = t["last"].timestamp()
            if at >= int(p["made"]) and at > r.get("ended", 0) + 30 and time.time() - at > 60:
                return f"Windows started the backup of {p['what']} {moment(at)}, and nothing came of it{': ' * bool(t['trouble'])}{t['trouble']}."
        return ""

    def last(self, p, now):
        r, there = self.came(p), (now or {}).get(str(p["id"]))
        if now is not None and not (there and there["on"]):
            return f"But it is {'switched off in' if there else 'gone from'} Windows' scheduler, so it does not run."
        if r and "ended" not in r and self.alive(r):
            return "It is running now" + (f", {r['done']:,} of {some(r['of'], 'file')} are done." if "of" in r else ".")
        came = self.missed(p, r, there) or (self.words(p, r) if "ended" in r else "The last run broke off." if r else "")
        return " ".join(filter(None, [came, f"The {'next' if came else 'first'} one is {moment(there['next'])}." if there and there["next"] else ""]))

    # ---- what came of it ---------------------------------------------------------
    @staticmethod
    def alive(r):
        with contextlib.suppress(psutil.Error, KeyError):
            return abs(psutil.Process(r["pid"]).create_time() - r["began"]) < 60          # and not another program that has its number by now
        return False

    @staticmethod
    def bad(r):
        return bool(r.get("trouble") or r.get("missing"))

    @staticmethod
    def words(p, r):
        """One run in words."""
        name = f"The backup of {p['what']} {moment(r['began'])}"
        if r.get("trouble"):
            return f"{name} did not work: {r['trouble']}. " + (f"The last good one was {moment(p['good'])}." if p.get("good") else "There is no good one yet.")
        n, m = r["new"] + r["changed"], r["missing"]
        text = f"{name} copied {some(n, 'file')}, {size(r['bytes'])}" if n else f"{name} found nothing new" if m or r["same"] or r["cloud"] or r["newer"] else f"{name} found no files in it"
        if m:
            text += f", but {some(m, 'file')} could not be copied: " + "; ".join(f"{os.path.basename(f)}, {why}" for f, why in r["left"][:2]) + f"; and {m - 2} more" * (m > 2)
        return text + "." + f" {some(r['cloud'], 'file is', 'files are')} only in the cloud and not in it." * bool(r["cloud"]) + f" {some(r.get('links', 0), 'link in it leads', 'links in it lead')} somewhere else, and what is there was left out. Name that place if you want it backed up too." * bool(r.get("links")) + f" {some(r['newer'], 'copy is', 'copies are')} newer than the file here and stayed" * bool(r["newer"]) + (": " + ", ".join(os.path.basename(f) for f in r["stayed"][:2]) + f", and {r['newer'] - 2} more" * (r["newer"] > 2) if r.get("stayed") else "") + "." * bool(r["newer"])

    def heard_of(self, p, r):
        """One run in words, and the plan notes that he knows of it."""
        p["told"], have = r["ended"], sum(r.get(x, 0) for x in ("new", "changed", "same", "newer"))
        if not r.get("trouble"):
            p["newer"] = r.get("newer", 0)
            p["cloud"] = r.get("cloud", 0) if copies.cloudy(p, r) else min(r.get("cloud", 0), p.get("cloud", 0))
        if not self.bad(r) and not r.get("newer") and r.get("cloud", 0) < have and not self.moved(p):        # a file whose copy says something else, more left out than there, or a place he does not use any more: that is no good one
            p["good"] = r["ended"]
        return self.words(p, r)

    @staticmethod
    def moved(p):
        """{name: where} of his usual folders that Windows has in another place by now, as after OneDrive took them over. What is new there is not in the backup."""
        now, mine = {}, {n for f, n in p.get("usual", {}).items() if os.path.isdir(os.path.splitdrive(f)[0] + "\\")}          # one on a drive that is not plugged in has not moved
        with contextlib.suppress(OSError):
            now = places() if mine else {}
        now = {n: os.path.realpath(now[n][0]) for n in sorted(mine) if now.get(n)}
        return {n: at for n, at in now.items() if not any(Path(at).is_relative_to(f) for f, _ in p["from"])}

    def look(self, windows=False):
        """Tells what he has not heard yet. windows: also ask the scheduler whether every one is still on its list, and came to something."""
        there, here = self.there() if windows and self.plans else None, self.is_there()
        self.fetch()
        if here and (said := self.spoiled()):
            self.tell(said, True, 0, True)
        for p in list(self.plans.values()):
            r, t, said, loud = self.came(p), (there or {}).get(str(p["id"])), "", True
            if r and "ended" not in r and not self.alive(r):        # the PC went off, or somebody ended it
                r = self.came(p)                # it can have ended between the two looks
                if r and "ended" not in r:
                    r = dict(r, ended=r["began"], trouble="it broke off before it was done")
                    copies.write(self.dir / f"{p['id']}.result.json", r)
            new, ring = r.get("ended") and r["ended"] != p.get("told"), True          # ring: Windows has no notification of it yet
            moved = self.moved(p) if new or windows else {}
            news, must = moved and moved != p.get("moved"), self.bad(r) or copies.cloudy(p, r) or copies.behind(p, r)
            if new and (here or not (must or news or p.get("asked") or not self.ahead(p))):          # only one that went well and will run again is told to an empty room
                asked = p.pop("asked", False)
                said, loud, ring = self.heard_of(p, r), must or asked, "pid" in r         # with that it broke off, and had no time to tell Windows
            elif there is not None and not (t and t["on"]) and not p.get("gone"):
                said, p["gone"] = f"The backup of {p['what']} is {'switched off in' if t else 'gone from'} Windows' scheduler, so it does not run. Set it up again if you still want it.", True
            elif (missed := self.missed(p, r, t)) and t["last"].timestamp() != p.get("lost"):
                said, p["lost"] = missed, t["last"].timestamp()
                p.pop("asked", None)
            if news and here:
                p["moved"], loud, ring = moved, True, True
                said += f"{' ' * bool(said)}Windows has your {listed(n.capitalize() for n in moved)} in {listed(dict.fromkeys(os.path.dirname(x) for x in moved.values()))} now, and the backup of {p['what']} still copies the old place. Set it up again, and it copies the new one."
            if not said:
                continue
            with self.lock:
                if self.plans.get(str(p["id"])) is not p:           # he stopped or changed it this moment
                    continue
                if r.get("ended") and not self.bad(r) and not self.ahead(p):         # once was all he wanted, and its time is over
                    with contextlib.suppress(OSError):
                        copies.write(self.dir / "once", dict(what=p["what"], run=r))         # he can ask for it later
                    self.back(p)
                else:
                    self.save(p)
            self.tell(said, loud, p["id"], ring)

    def is_there(self):
        """Is he there to hear it? Until then Windows' own notification stands for it, and he hears it when he is back."""
        return getattr(self.host, "live", False) or not native.locked() and late.quiet() < late.AWAY

    def tell(self, text, loud, id=0, ring=False):
        """ring: Windows shows it too, if nobody says it aloud."""
        self.host.log("backup", text=text)
        end = time.time() + 120
        while loud and getattr(self.host, "engaged", False) and time.time() < end and not self.over.wait(.5):
            pass
        aloud = getattr(self.host, "live", False) and not getattr(getattr(self.host, "s", None), "mode", "")          # without a call it is only a line on the bar for some seconds
        if self.bell and aloud:
            self.bell.keep({}, f"{id}-")        # he hears it here, so Windows need not say it
        elif self.bell and loud and ring:
            self.bell.keep({f"{id}-{int(time.time())}"[-16:]: (time.time() + 5, "Your backup", text, False)}, f"{id}-")
        pc.news(self.host, text) if loud else self.host.push(t="note", text=text)

    def watch(self):
        """Looks at the result files now and then, as long as there is a plan."""
        self.stir.set()
        if not (self.thread and self.thread.is_alive() or self.over.is_set()):
            self.thread = threading.Thread(target=self.loop, daemon=True, name="backup")
            self.thread.start()

    def loop(self):
        self.over.wait(self.wait)               # starting up comes first
        while not self.over.is_set():
            windows = time.time() - self.checked > 1800 and self.is_there()         # what Windows' list has to tell is told once, too
            try:
                self.look(windows)
            except Exception as e:
                self.host.log("note", text=f"backup: {e!r}"[:200])
            self.checked = time.time() if windows else self.checked
            self.stir.wait(1 if any(p.get("asked") and self.came(p).get("ended") in (None, p.get("told")) for p in list(self.plans.values())) else 20)          # one he asked for is still on its way
            self.stir.clear()

    # ---- the rest ------------------------------------------------------------------
    def quick(self, text, window):
        t = " ".join(text.split())
        if len(t) > 160 or not GATE.search(t):
            return None

        def selection(act, m):
            a, b = m["a"] or "", m["b"] or ""
            step = Sure(do="backup", act=act, what=" ".join(filter(None, (a, b))))
            if b.startswith("to "):             # the destination follows "backup" itself
                step.update(what=a, to=b[3:])
            if m.groupdict().get("all"):
                step["all"] = True
            return step

        if LIST.fullmatch(t) or self.plans and PLANNED.fullmatch(t):
            return Sure(do="backup", act="list", **({"jobs": True} if re.search("job|task|schedul", t) else {}))
        if m := VERIFY.fullmatch(t):
            return selection("verify", m)
        said, at = parted(t)
        if ONE.search(said):
            return None                         # "back up the video" is about the one he watches, and one document is not all of them
        if (m := MAKE.fullmatch(said)) and (m["b"] or at.get("days") and m["to"]):         # "copy my pictures to E", once, is for the files part
            return Sure(do="backup", what=m["what"], **({"to": m["to"]} if m["to"] else {}), **at)
        fresh = time.time() - self.near < 600
        if not self.plans:
            return None
        if IT.fullmatch(t):                     # its last sentence was "say run it now". Without the "now" it can be about anything
            last, now = self.recent, re.search(r"(?i)\bnow\b|right away", self.host.asked)
            if fresh and now and last and self.plans.get(str(last["id"])) is last and time.time() - last["made"] < 600:
                step = Sure(do="backup", act="now", what=last["what"])
                step.offered = last
                return step
            return None
        for act, m in (("drop", OFF.fullmatch(t)), ("now", NOW.fullmatch(t))):
            if m and (not m.groupdict().get("job") or fresh):           # "stop that job" can be about something else
                return selection(act, m)
        return None

    def noted(self, goal, r):
        """After a different action, 'run it now' is not about the backup any more."""
        last = next((s.get("do") for s in reversed(r.get("steps") or []) if s.get("do") != "done"), None)
        if last != "backup":
            self.recent, self.near = None, 0

    def around(self):
        if not ABOUT.search(str(self.host.said or "")):
            return ""
        return "\n".join([self.MORE] + ["Backups set up: " + "; ".join(self.line(p) for p in self.plans.values())] * bool(self.plans))

    def told(self, s):
        return dict(list="Looked at the backups", verify="Checked the backup", now="Started the backup", drop="Changed the backups").get(str(s.get("act")), "Set up the backup")

    def stop(self):
        """What copies goes on: it does nothing in front of him. "Stop my backup" ends it."""

    def forget(self):
        """Everything of him goes, so these go too. The copies are his files and stay."""
        with self.lock:
            self.recent, self.near = None, 0
            for id in {*self.plans, *self.unread, *(self.there() or {})}:
                with contextlib.suppress(OSError):          # one that stays finds no plan any more and does nothing
                    self.tasks.drop(id)
            self.plans.clear()
            self.unread.clear()
        if self.bell:
            self.bell.keep({})

    def close(self):
        self.over.set()
        self.stir.set()
