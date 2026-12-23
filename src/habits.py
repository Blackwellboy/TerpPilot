"""What makes an assistant yours: routines, things to watch for, and schedules.

  routine    a name for a list of plain requests. Each one goes through the normal door (host.do), approvals and all
  watcher    his words become one exact condition, once. From then on it is checked by this program, not by a model
  schedule   a request and a time. Kept only while the app is open; a missed one is reported, never run late

One thread waits for all of it. Windows wakes it when a watched window, folder or program changes, so waiting costs nothing.
Only his own words can make or change any of this. What a page says is data, and that is checked here.
"""
import ctypes as c
import datetime as dt
import difflib
import json
import os
import re
import threading
import time
import zlib
from ctypes import wintypes as w
from pathlib import Path
from urllib.parse import urlsplit

import psutil

import native
import page                     # before comtypes: it chooses how COM works in this program
import comtypes
import words
from native import u
from pc import Declined, Trouble

k = c.WinDLL("kernel32", use_last_error=True)
for f, args, out in ((k.CreateEventW, [c.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR], w.HANDLE), (k.SetEvent, [w.HANDLE], w.BOOL), (k.CloseHandle, [w.HANDLE], w.BOOL),
                     (k.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], w.HANDLE), (k.GetExitCodeProcess, [w.HANDLE, c.POINTER(w.DWORD)], w.BOOL),
                     (k.FindFirstChangeNotificationW, [w.LPCWSTR, w.BOOL, w.DWORD], w.HANDLE), (k.FindNextChangeNotification, [w.HANDLE], w.BOOL),
                     (k.FindCloseChangeNotification, [w.HANDLE], w.BOOL), (k.WaitForSingleObject, [w.HANDLE, w.DWORD], w.DWORD),
                     (k.CreateFileW, [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE], w.HANDLE)):
    f.argtypes, f.restype = args, out
# These have prototypes of their own, because user32 is shared with the other files.
EVENT = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
hook = c.WINFUNCTYPE(w.HANDLE, w.DWORD, w.DWORD, w.HANDLE, EVENT, w.DWORD, w.DWORD, w.DWORD)(("SetWinEventHook", u))
unhook = c.WINFUNCTYPE(w.BOOL, w.HANDLE)(("UnhookWinEvent", u))
root_of = c.WINFUNCTYPE(w.HWND, w.HWND, w.UINT)(("GetAncestor", u))
wait_any = c.WINFUNCTYPE(w.DWORD, w.DWORD, c.POINTER(w.HANDLE), w.DWORD, w.DWORD, w.DWORD)(("MsgWaitForMultipleObjectsEx", u))
peek = c.WINFUNCTYPE(w.BOOL, c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT)(("PeekMessageW", u))
BAD = c.c_void_p(-1).value

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SPANS = dict(daily=[0, 1, 2, 3, 4, 5, 6], weekdays=[0, 1, 2, 3, 4], weekends=[5, 6])
GRACE = 60                      # seconds a schedule may be late and still run
PARTIAL = (".crdownload", ".part", ".partial", ".opdownload", ".download")
LOUD = re.compile(r"^(?:Chrome_WidgetWin_|Mozilla)")       # windows that announce every change; the others also have to be looked at now and then
KINDS = ("shows", "gone", "changes", "still", "number", "title", "closes", "ends", "file", "id")
NUM = re.compile(r"(?<![\w.,])[-+\u2212]?[$\u20ac\u00a3]?\s?\d[\d,]*(?:\.\d+)?(?:\s?[kmb](?![a-z]))?", re.I)
AGO = re.compile(r"\b(?:a|an|\d+)\s?(?:s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?|d|days?) ago\b|\bjust now\b|\b\d{1,2}:\d\d(?::\d\d)?(?:\s?[ap]\.?m\b\.?)?", re.I)
# He has to have asked for it. A page that says "create a routine" has not.
ASKED = dict(
    routine=re.compile(r"\b(?:when(?:ever)? i say|routine|mode|macro|shortcut|call (?:it|that|this)|save|remember|add|remove|take|drop|delete|forget|change|edit|make|create|set ?up|teach|learn|instead|every time i)\b"),
    watch=re.compile(r"\b(?:(?:tell|notify|ping|alert|warn|remind|call|wake) me|let me know|watch|watching|keep an eye|say (?:so|something)|when|once|as soon as|wait (?:for|until|till)|stop|cancel|forget)\b"),
    schedule=re.compile(r"\b(?:every|each|daily|hourly|weekdays?|weekends?|tomorrow|tonight|later|schedule|(?:in|after) (?:\w+ ){1,3}?(?:seconds?|minutes?|hours?|days?|weeks?)|(?:at|by) (?:\d|noon|midnight|half|quarter|one|two|three|four|five|six|seven|"
                        r"eight|nine|ten|eleven|twelve)|(?:on|next|this) (?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:in|this) the (?:morning|evening|afternoon)|cancel|stop|delete|drop|remove)\b"))
FREE = words.SMALL | words.FILLER | set("open close go turn put play pause set show start stop run make bring up down off out window app tab page screen monitor left right then new first his "
                                        "check whether if search find look read tell say into over again volume percent switch move".split())
STOP_WATCHING = re.compile(r"(?:stop|quit|cancel) (?:watching|the watchers?|all (?:the )?watchers?)(?: (?:everything|it|that|all of (?:it|them)|for (?:it|that|me)))?")
WHAT = re.compile(r"what(?:'s| is| are|re|'re)? (?:you )?(?:watching|waiting for|keeping an eye on)(?: for)?(?: me)?(?: right now| now)?|(?:what|which) (?:routines|watchers|schedules|habits) (?:do i have|are there|have i got)|"
                  r"(?:list|show|show me) (?:all )?(?:my |the )?(?:routines|watchers|schedules|habits)|what(?:'s| is) (?:on my schedule|scheduled)")


def key(text):
    return " ".join(words.clean(str(text)))


def one(text, n=400):
    return " ".join(str(text or "").split())[:n]


def short(text, n=80):
    text = one(text, 9999)
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "..."


def cap(text):
    text = one(text).rstrip(".!")
    return text[:1].upper() + text[1:]


def flat(text):
    return " ".join(str(text).split()).casefold()


def within(want, text):
    """These words, as whole words: "done" is not in "abandoned"."""
    return bool(re.search(r"(?<!\w)" + re.escape(flat(want)) + r"(?!\w)", flat(text)))


def foreign(text, said):
    """Words in a request that he did not say. Another spelling of a word he said is fine."""
    mine = words.numbers(said)
    whole = "".join(mine)
    near = lambda x: x in whole and len(x) > 2 or any(difflib.SequenceMatcher(None, x, y).ratio() >= .72 for y in mine)
    return [x for x in words.numbers(str(text).replace("{it}", " ")) if x not in FREE and x not in mine and not near(x)]


def value(text):
    t = re.sub(r"[^\d.kmb-]", "", str(text).casefold().replace("\u2212", "-"))
    m = re.match(r"-?\d+(?:\.\d+)?", t)
    if not m:
        raise Trouble(f"{str(text)[:40]!r} is not a number")
    return float(m[0]) * dict(k=1e3, m=1e6, b=1e9).get(t[m.end():m.end() + 1], 1)


def beside(text, m):
    """What stands next to a number, without the other numbers: that stays the same while they all change."""
    shape = lambda s: re.sub(r"\s+", " ", re.sub(r"[-+\u2212\u25b2\u25bc]?\d[\d,.]*", "#", s)).casefold()
    return [shape(text[max(0, m.start() - 60):m.start()])[-24:], shape(text[m.end():m.end() + 40])[:12]]


def place_of(text, now, label=""):
    """Where the number he means is, so it can be found again after it has changed. A price can move while he speaks, so 2% off is still it."""
    all_ = [(m, value(m[0])) for m in NUM.finditer(text)]
    hits = [x for x in all_ if x[1] == now] or [x for x in all_ if abs(x[1] - now) <= .02 * abs(now)]
    if not hits:
        return None
    at = text.casefold().find(label.casefold()) if label else -1
    m, v = min(hits, key=lambda x: (x[0].start() < at, abs(x[0].start() - at))) if at >= 0 else hits[0]
    same = [x.start() for x, _ in all_ if beside(text, x) == beside(text, m)]
    return dict(beside=beside(text, m), nth=same.index(m.start())), v


def number_at(text, place, near):
    """The number in that place as it is now, or nothing."""
    both, half = [], []
    for m in NUM.finditer(text):
        a, b = beside(text, m)
        if a == place["beside"][0]:
            (both if b == place["beside"][1] else half).append(value(m[0]))
    if both:
        return both[min(place["nth"], len(both) - 1)]
    half = [v for v in half if abs(near) / 3 <= abs(v) <= abs(near) * 3]       # only half of the surroundings match, so it has to look like the same number
    return half[0] if half else None


def written_to(path):
    """Does a program still have this file open for writing?"""
    h = k.CreateFileW(str(path), 0x80000000, 1 | 4, None, 3, 0x02000000, None)      # "nobody may be writing": Windows refuses if somebody is
    if h == BAD:
        return c.get_last_error() == 32
    k.CloseHandle(h)
    return False


class Running(c.Structure):
    _fields_ = [("size", w.DWORD), ("uses", w.DWORD), ("pid", w.DWORD), ("heap", c.c_size_t), ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("base", w.LONG), ("flags", w.DWORD), ("name", w.WCHAR * 260)]


def programs():
    """Every program that runs, as (number, number of its parent, name), in one call of a few ms. Asking one by one takes half a minute on a busy PC."""
    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    shot, p, out = k.CreateToolhelp32Snapshot(2, 0), Running(size=c.sizeof(Running)), []
    more = k.Process32FirstW(w.HANDLE(shot), c.byref(p))
    while more:
        out.append((p.pid, p.parent, p.name))
        more = k.Process32NextW(w.HANDLE(shot), c.byref(p))
    k.CloseHandle(shot)
    return out


def born(pid):
    try:
        return round(psutil.Process(pid).create_time(), 2)
    except psutil.Error:
        return None


def owner(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    return pid.value


def title_of(hwnd):
    name = c.create_unicode_buffer(300)
    u.GetWindowTextW(w.HWND(hwnd), name, 300)
    return page.tab_name(name.value)


def by_hand(hwnd):
    """Is he working in that window at this moment? Then what changes there is his own doing."""
    class Last(c.Structure):
        _fields_ = [("size", w.UINT), ("at", w.DWORD)]
    last = Last(c.sizeof(Last))
    u.GetLastInputInfo(c.byref(last))
    return u.GetForegroundWindow() == hwnd and (k.GetTickCount() - last.at) & 0xFFFFFFFF < 2500


class Eye:
    """One window, read in one go for everything that is being watched in it."""

    def __init__(self, hwnd):
        self.hwnd, self.web, self.loud = hwnd, page.modern(hwnd), bool(LOUD.match(native.kind(hwnd)))
        self.hooks, self.others, self.text, self.url, self.title, self.tabs, self.root, self.names, self.at = [], 0, "", "", "", [], None, None, None
        self.due, self.last, self.quiet, self.took = 0.0, 0.0, 0, .01

    def read(self, text=True):
        """All of the text, also what is scrolled away: 3 to 10 ms for a page."""
        a = page.client()
        self.title, self.tabs = title_of(self.hwnd), page.tabs(self.hwnd) if self.web else []
        if not text:
            return self
        try:
            self.root, self.names = a.ElementFromHandle(self.hwnd), None if self.web else set()      # the text of other windows has the names in it already
            root = self.root
            doc = root.FindFirst(4, a.document)
            if self.web and not doc and page.wake(self.hwnd):
                time.sleep(.1)
                doc = root.FindFirst(4, a.document)
            self.url = (doc.GetCurrentPropertyValue(page.VALUE) or "") if doc and self.web else ""
            said = self.words(doc) if doc else ""
            if self.web and len(said) < 40:             # some apps stack several pages, and the first can be an empty one
                docs = root.FindAll(4, a.document)
                said = max([said] + [self.words(docs.GetElement(i)) for i in range(min(docs.Length, 12))], key=len)
            if not self.web:
                if not said and (el := root.FindFirst(4, a.CreatePropertyCondition(30040, True))):      # a terminal
                    said = self.words(el)
                found = root.FindAllBuildCache(4, a.kinds, a.wanted)
                for e in (found.GetElement(i) for i in range(min(found.Length, 1500))):
                    said += f"\n{e.CachedName or ''}\n{'' if e.GetCachedPropertyValue(page.PASSWORD) else e.GetCachedPropertyValue(page.VALUE) or ''}"
            self.text = said
        except (comtypes.COMError, ValueError, AttributeError) as e:
            raise Trouble(f"the window cannot be read right now ({type(e).__name__})")
        return self

    @staticmethod
    def words(el):
        try:
            return el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange.GetText(300_000).replace("\ufffc", "\n")
        except (comtypes.COMError, ValueError, AttributeError):
            return ""

    def named(self, label):
        """A control with exactly this name. A button that is only a picture has a name and no text. One search per look, however much is watched."""
        if self.names is None:
            a = page.client()
            only = a.CreateCacheRequest()
            only.AddProperty(page.NAME)
            found = self.root.FindAllBuildCache(4, a.CreateAndCondition(a.kinds, a.CreateNotCondition(a.CreatePropertyCondition(page.KIND, 50020))), only)
            self.names = {flat(found.GetElement(i).CachedName or "") for i in range(min(found.Length, 3000))}
        return flat(label) in self.names

    def has(self, text, whole=False):
        return (any(flat(x) == flat(text) for x in self.text.splitlines()) if whole else within(text, self.text)) or self.named(text)

    def lines(self):
        """The page line by line, without clocks and "5 minutes ago"."""
        return [x for x in (" ".join(AGO.sub("", y).split()) for y in self.text.splitlines()) if x]

    def tab(self, number):
        return next((t for t in self.tabs if t["id"] == number), None)


class Habits:
    DO = {"habit"}
    PAGE = ("habit",)
    PROMPT = '''{"do":"habit","act":"run","name":"stream mode"}   start a saved routine; "with":"..." fills its blank
{"do":"habit","act":"routine","name":"stream mode","steps":["open OBS","turn the music down"]}   save one ("when I say X, do ..."): each step one request in HIS words, {it} for a blank ("search Google for {it}")
{"do":"habit","act":"add","name":"stream mode","steps":["mute Discord"]}   {"do":"habit","act":"drop","name":"stream mode","step":"open OBS"}   {"do":"habit","act":"delete","name":"stream mode"}
{"do":"habit","act":"keep","name":"stream mode"}   "remember what I just did as ..."; "last":3 for only that many
{"do":"habit","act":"watch","what":"the render is done", ONE condition, "then":"upload it"}   "tell me when ...". what: said once it has happened. then: only what he asked for after it, his words. Current window, or "window":2. Conditions:
"shows":"Finished" text appears | "gone":"Stop" text or button there now goes away (an AI app shows Stop while busy) | "id":5 that control changes | "changes":true the page does
"number":"Bitcoin","now":"149,200.15","above":150000 now: copied exactly from the window; or "below" | "still":20 seconds without new text, for terminals
"title":"text" | "closes":true | "ends":"blender" a program quits | "file":"downloads" running downloads finish, or a full path stops growing
{"do":"habit","act":"unwatch","what":"render"}   without what: all
{"do":"habit","act":"schedule","request":"open my calendar","at":"09:00","days":"weekdays"}   days: daily, weekdays, weekends, ["mon","thu"]; none: once, "on":"2026-12-24" for a date. Or "in":20 or "every":30 (minutes). A plain reminder is a timer. {"do":"habit","act":"unschedule","what":"calendar"} drops one
{"do":"habit","act":"list"}
After these, end with done and no expect.'''

    def __init__(self, host):
        self.host, self.path = host, Path(host.data) / "habits.json"
        self.lock, self.live, self.eyes, self.hooked, self.folders = threading.RLock(), {}, {}, {}, {}
        self.state = dict(routines={}, watchers=[], schedules=[], missed=[], next=1)
        self.names, self.recent, self.touched, self.turn, self.running, self.closed = {}, [], False, 0, set(), False
        self.load()
        self.returned = {x["id"] for x in self.state["watchers"]}       # set before the app was last closed, and not looked at yet
        self.wake, self.call = k.CreateEventW(None, False, False, None), EVENT(self.changed)
        self.thread = threading.Thread(target=self.loop, daemon=True, name="habits")
        self.thread.start()

    # ---- the file ----------------------------------------------------------
    def load(self):
        try:
            self.state.update(json.loads(self.path.read_text("utf-8")))
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:              # never write over something he may still want to repair
            self.host.log("habit", trouble=f"habits.json cannot be read: {e!r}"[:200])
            self.path.replace(self.path.with_name("habits.unreadable.json"))
        self.names = {key(n): n for n in self.state["routines"]}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".new")
        with open(new, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        for left in range(9, -1, -1):
            try:
                os.replace(new, self.path)
                break
            except PermissionError:                     # a virus scanner or an editor is looking at it
                if not left:
                    raise Trouble("the habits file is locked by another program")
                time.sleep(.03)
        self.names = {key(n): n for n in self.state["routines"]}

    def put(self, kind, x):
        with self.lock:
            x["id"], self.state["next"] = self.state["next"], self.state["next"] + 1
            self.state[kind].append(x)
            self.save()

    def take(self, kind, gone):
        """Off the list and out of the file. Gives what was really still there."""
        with self.lock:
            had = [x for x in gone if x in self.state[kind]]
            self.state[kind] = [x for x in self.state[kind] if x not in had]
            self.save()
        return had

    def erase(self, name):
        with self.lock:
            del self.state["routines"][name]
            self.save()

    def listed(self):
        """Everything in plain words, for the panel."""
        with self.lock:
            s, note = self.state, lambda x: self.live.get(x["id"], {}).get("note")
            return dict(routines=[dict(name=n, steps=r["steps"]) for n, r in s["routines"].items()],
                        watchers=[dict(id=x["id"], text=cap(x["what"]), about=". ".join(filter(None, (short(x.get("where"), 60), cap(note(x) or ""), x.get("then") and "Then: " + x["then"])))) for x in s["watchers"]],
                        schedules=[dict(id=x["id"], text=x["request"], about=cap(self.when(x))) for x in s["schedules"]])

    def show(self):
        self.host.push(t="habit", do="list", **self.listed())

    # ---- the host's side ---------------------------------------------------
    def clicked(self, d):
        """A button in the panel. That is him, so it needs no further yes."""
        if d.get("do") == "run":
            try:
                self.begin(self.find(d.get("name")))
            except Trouble as e:
                self.host.push(t="habit", do="ran", name=d.get("name"), ok=False, text=cap(e) + ".")
        elif d.get("do") == "remove":
            if d.get("id") is not None:
                for kind in ("watchers", "schedules"):
                    self.take(kind, [x for x in self.state[kind] if x["id"] == d["id"]])
                k.SetEvent(self.wake)
            elif d.get("name") in self.state["routines"]:
                self.erase(d["name"])
        self.show()

    def quick(self, text, window=None):
        said = key(text)
        if WHAT.fullmatch(said):
            return dict(do="habit", act="list", aloud=True)
        if STOP_WATCHING.fullmatch(said):
            return dict(do="habit", act="unwatch", aloud=True) if self.state["watchers"] else None
        if not self.names:
            return None
        bare = re.sub(r"^(?:(?:hey|ok|okay|please|terp|terp ?pilot|terp|can you|now|let's|lets|go ahead and) )+|(?: (?:please|now|for me))+$", "", said)
        started = re.sub(r"^(?:start|run|do|launch|activate|begin|turn on|go into|switch to|enter|hit)(?: up)? (?:the |my )?", "", bare)
        for want in dict.fromkeys((bare, started, started.removesuffix(" routine"))):
            name = self.names.get(want)
            if name and (want != bare or " " in want):          # "focus" alone may mean something else, "start focus" does not
                return None if self.blank(name) else dict(do="habit", act="run", name=name)
            m = re.fullmatch(r"(.+?) (?:for|on|about|with) (.+)", want)
            if m and (name := self.names.get(m[1])) and self.blank(name):
                return dict(do="habit", act="run", name=name, **{"with": m[2]})
        return None

    def around(self):
        with self.lock:
            s, out = self.state, []
            if s["routines"]:
                out.append("Routines: " + "; ".join(f"{n} ({short(', '.join(r['steps']), 120)})" for n, r in list(s["routines"].items())[:15]))
            if s["watchers"]:
                out.append("Watching for: " + "; ".join(x["what"] for x in s["watchers"][:15]))
            if s["schedules"]:
                out.append("Scheduled: " + "; ".join(f"{short(x['request'], 60)}, {self.when(x)}" for x in s["schedules"][:15]))
            missed = [t for at, t in s["missed"] if time.time() - at < 12 * 3600]
            if missed:
                out.append("Missed, not done: " + "; ".join(missed))
        return "\n".join(out)

    def told(self, step):
        act, name = step.get("act"), step.get("name")
        return dict(run=f"Starting {name}", routine=f"Saved {name}", add=f"Added to {name}", drop=f"Changed {name}", delete=f"Deleted {name}", keep=f"Saved {name}", watch=f"Watching for {step.get('what')}",
                    unwatch="Stopped watching", schedule=f"Scheduled: {short(step.get('request'), 60)}", unschedule="Took it off the schedule").get(act, "Your habits")

    def noted(self, request, result):
        """The host tells every finished request here, so "remember what I just did" has something to remember."""
        mine, self.touched = self.touched, False
        if not mine and not self.running and (result or {}).get("status") == "done":
            self.recent = [r for r in self.recent if time.time() - r[0] < 1800][-20:] + [(time.time(), one(request, 300))]

    def busy(self):
        return bool(self.running)

    def stop(self):
        self.turn += 1                  # a running routine ends here. What is being watched stays

    def close(self):
        self.closed = True
        k.SetEvent(self.wake)
        self.thread.join(3)

    def serve(self, step, window=None):
        self.touched = True
        do = dict(run=self.run, routine=self.routine, add=self.routine, drop=self.drop, delete=self.delete, keep=self.keep, watch=self.watch, unwatch=self.unwatch,
                  schedule=self.schedule, unschedule=self.unschedule, list=self.tell_list).get(str(step.get("act")))
        if not do:
            raise Trouble(f"{step.get('act')!r} is not something habits can do")
        return do(step, window)

    def his(self, kind, what, *texts):
        """He asked for this, in these words. If something in it is not from him, he is asked, with the exact text in front of him."""
        said, texts = key(self.host.said or ""), [t for t in texts if t]
        if not ASKED[kind].search(said):
            raise Trouble("he did not ask for this himself, so it was not done")
        if any(foreign(t, said) for t in texts) and not self.host.approve(what, "; ".join(texts)):
            raise Declined("he said no, so nothing was saved")

    # ---- routines ----------------------------------------------------------
    def steps(self, name):
        return self.state["routines"][name]["steps"]

    def blank(self, name):
        return any("{it}" in x for x in self.steps(name))

    def find(self, name):
        want = key(name)
        near = [want] if want in self.names else difflib.get_close_matches(want, self.names, 2, .8)
        if len(near) != 1:
            raise Trouble(f"there is no routine called {short(name, 40)!r}" + (f"; there are: {', '.join(self.names.values())}" if self.names else ""))
        return self.names[near[0]]

    def store(self, name, steps):
        said = key(name)
        if not said or len(said.split()) > 6 or words.is_stop(said) or words.is_goodbye(said) or words.verdict(said) is not None:
            raise Trouble("that cannot be a name for a routine")
        if not 0 < len(steps) <= 25:
            raise Trouble("a routine needs between 1 and 25 steps")
        if any(key(x) in (said, "start " + said, "run " + said) for x in steps):
            raise Trouble("a routine cannot start itself")
        with self.lock:
            name = self.names.get(said, one(name))
            self.state["routines"][name] = dict(steps=steps)
            self.save()
        self.show()
        return f"{name} is now: " + "; ".join(steps)

    def replaces(self, name, steps):
        old = self.state["routines"].get(self.names.get(key(name)), {}).get("steps")
        if old and old != steps and not self.host.approve(f"Replace {one(name)}", "; ".join(old)):
            raise Declined("he kept the old one")

    def routine(self, step, _):
        steps, name = step.get("steps"), one(step.get("name"))
        steps = [one(x, 300) for x in (steps if isinstance(steps, list) else [steps or step.get("step")]) if x and one(x)]
        if step["act"] == "add":
            name = self.find(name)
            old, at = self.steps(name), step.get("at")
            self.his("routine", f"Add to {name}", *steps)
            at = at if isinstance(at, int) and 0 <= at < len(old) else len(old)
            return self.store(name, old[:at] + steps + old[at:])
        self.his("routine", f"Save {name}", name, *steps)
        self.replaces(name, steps)
        return self.store(name, steps)

    def drop(self, step, _):
        name, want = self.find(step.get("name")), flat(step.get("step") or "")
        self.his("routine", f"Change {name}")
        old = self.steps(name)
        hit = [x for x in old if flat(x) == want] or [x for x in old if want and want in flat(x)]
        if len(hit) != 1:
            raise Trouble(f"I could not tell which step; {name} is: {'; '.join(old)}")
        if len(old) == 1:
            raise Trouble("that is its only step; delete the routine instead")
        return self.store(name, [x for x in old if x is not hit[0]])

    def delete(self, step, _):
        name = self.find(step.get("name"))
        self.his("routine", "")
        if not self.host.approve(f"Delete the routine {name}", "; ".join(self.steps(name))):
            raise Declined("he wants to keep it")
        self.erase(name)
        self.show()

    def keep(self, step, _):
        """What he did last, up to the last long pause, becomes a routine."""
        name = one(step.get("name"))
        self.his("routine", f"Save {name}", name)
        got, last = [], time.time()
        for at, text in reversed(self.recent):
            if last - at > 300:
                break
            got, last = [text] + got, at
        got = [x for n, x in enumerate(got) if not n or key(x) != key(got[n - 1])][-int(step.get("last") or 25):]
        if not got:
            raise Trouble("there is nothing recent to remember")
        self.replaces(name, got)
        return self.store(name, got)

    def run(self, step, _):
        name, what = self.find(step.get("name")), one(step.get("with"), 200)
        if foreign(f"{name} {what}", self.host.said or "") and not self.host.approve(f"Start {name}", what):
            raise Declined("he said no")
        self.begin(name, what)

    def begin(self, name, what=""):
        if self.blank(name) and not what:
            raise Trouble(f"{name} needs to know what for")
        if name in self.running:
            raise Trouble(f"{name} is already running")
        self.running.add(name)
        threading.Thread(target=self.go, args=(name, [x.replace("{it}", what) for x in self.steps(name)], self.turn), daemon=True).start()

    def go(self, name, asks, turn):
        """Every step is a request of its own, so each one is read back, and asked about if it sends or deletes something."""
        bad, start = [], time.perf_counter()
        try:
            for n, ask in enumerate(asks, 1):
                if self.turn == turn and not self.closed:
                    self.host.push(t="habit", do="run", name=name, step=n, of=len(asks), text=ask)
                    r = self.host.do(ask) or {}
                if self.turn != turn or self.closed or r.get("status") == "stopped":
                    return self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{cap(name)} stopped at step {n} of {len(asks)}.")
                if r.get("status") not in ("done", "answer", "unproven"):
                    bad.append((ask, short(r.get("say") or "it did not work", 120)))
        except Exception as e:
            self.host.log("habit", trouble=repr(e)[:200])
            bad.append((ask, "something broke on my side"))
        finally:
            self.running.discard(name)
        text = f"{cap(name)} is ready." if not bad else f"{cap(name)}: {len(asks) - len(bad)} of {len(asks)} done. " + " ".join(f'"{short(a, 50)}" did not work: {s}' for a, s in bad[:2])
        self.host.push(t="habit", do="ran", name=name, ok=not bad, text=text, ms=round(1000 * (time.perf_counter() - start)))
        self.host.log("habit", ran=name, steps=len(asks), failed=len(bad))
        self.host.say(text)

    def tell_list(self, step, _):
        got = self.listed()
        some = lambda xs, kind, many: f"{len(xs)} {many if len(xs) > 1 else kind}: " + "; ".join(xs[:8]) if xs else ""
        text = ". ".join(filter(None, (some([x["what"] for x in self.state["watchers"]], "thing I'm watching for", "things I'm watching for"),
                                       some([f"{short(x['text'], 60)}, {x['about']}" for x in got["schedules"]], "thing scheduled", "things scheduled"),
                                       some([x["name"] for x in got["routines"]], "routine", "routines")))) or "Nothing right now: no watchers, schedules or routines"
        self.show()
        if step.get("aloud"):
            self.host.say(text + ".")
        return text

    # ---- schedules ---------------------------------------------------------
    @staticmethod
    def following(x, after):
        """The next time it is due, after this moment."""
        if x.get("every"):
            return x["next"] + 60 * x["every"] * (int(max(0, after - x["next"]) // (60 * x["every"])) + 1)
        day, at = dt.datetime.fromtimestamp(after).date(), dt.time(*map(int, x["at"].split(":")))
        for n in range(9):
            t = dt.datetime.combine(day + dt.timedelta(n), at).timestamp()
            if t > after and (not x.get("days") or (day + dt.timedelta(n)).weekday() in x["days"]):
                return t

    @staticmethod
    def when(x):
        t = time.localtime(x["next"])
        clock = time.strftime("%I:%M %p", t).lstrip("0")
        if x.get("every"):
            return f"every {x['every']:g} minutes"
        if x.get("days"):
            span = next((n for n in SPANS if SPANS[n] == x["days"]), None)
            return f"{'every day' if span == 'daily' else span or ', '.join(DAYS[d].capitalize() for d in x['days'])} at {clock}"
        days = (dt.date(*t[:3]) - dt.date.today()).days
        return f"{'today' if days == 0 else 'tomorrow' if days == 1 else time.strftime('%A, %B %d', t)} at {clock}"

    def schedule(self, step, _):
        ask, now, days = one(step.get("request")), time.time(), step.get("days")
        x = dict(id=0, request=ask)
        if not ask:
            raise Trouble("there is nothing to do at that time")
        if step.get("every") or step.get("in") is not None:
            minutes = float(step.get("every") or step["in"])
            if not 0 < minutes <= 60 * 24 * 60 or step.get("every") and minutes < 1:
                raise Trouble("that is not a time I can set")
            x.update(next=now + 60 * minutes, **(dict(every=minutes) if step.get("every") else {}))
        else:
            m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(step.get("at") or ""))
            if not m:
                raise Trouble("it needs a time, such as 09:00")
            x["at"] = f"{int(m[1]):02}:{m[2]}"
            if days:
                named = [str(d).casefold()[:3] for d in ([days] if isinstance(days, str) else days)]
                x["days"] = SPANS.get(days) if isinstance(days, str) and days in SPANS else sorted({DAYS.index(d) for d in named if d in DAYS})
                if not x["days"]:
                    raise Trouble("it needs days, such as weekdays or mon")
            try:
                x["next"] = dt.datetime.fromisoformat(f"{step['on']}T{x['at']}").timestamp() if step.get("on") else self.following(x, now)
            except ValueError:
                raise Trouble("that is not a date")
            if x["next"] <= now:
                raise Trouble("that time is already over")
        self.his("schedule", f"{cap(self.when(x))}, do this", ask)
        if any(key(y["request"]) == key(ask) and self.when(y) == self.when(x) for y in self.state["schedules"]):
            raise Trouble("that is already scheduled")
        self.put("schedules", x)
        k.SetEvent(self.wake)
        self.show()
        return f"Scheduled {self.when(x)}, while this app is open."

    @staticmethod
    def pick(items, field, step, what):
        """The one he means, by number or by his words."""
        want = step.get("what")
        hit = [x for x in items if x["id"] == step.get("id")] or [x for x in items if want and flat(want) in flat(x[field])] or ([] if want else items)
        if not hit:
            shared = lambda x: len((set(words.clean(str(want))) - words.SMALL) & set(words.clean(x[field])))
            best = max(map(shared, items), default=0)
            hit = [x for x in items if best and shared(x) == best]
        if len(hit) != 1:
            raise Trouble(f"I could not tell which one; there are: {'; '.join(short(x[field], 60) for x in items)}" if items else f"nothing is {what}")
        return hit[0]

    def unschedule(self, step, _):
        self.his("schedule", "")
        x = self.pick(self.state["schedules"], "request", step, "scheduled")
        if (x.get("days") or x.get("every")) and not self.host.approve(f"Take this off the schedule, {self.when(x)}", x["request"]):
            raise Declined("he wants to keep it")
        self.take("schedules", [x])
        self.show()

    def due(self):
        """Run what is due now. What was due while the app was closed or the PC slept is reported once and not run."""
        now, late, run = time.time(), [], []
        with self.lock:
            for x in [x for x in self.state["schedules"] if x["next"] <= now]:
                if now - x["next"] <= GRACE:
                    run.append(x["request"])
                else:
                    late.append(f"{short(x['request'])}, {self.when(x)}")
                if x.get("days") or x.get("every"):
                    x["next"] = self.following(x, now)
                else:
                    self.state["schedules"].remove(x)
            if not run and not late:
                return
            self.state["missed"] = (self.state["missed"] + [[now, x] for x in late])[-5:]
            self.save()                                 # first, so a crash can never make it run twice
        for ask in run:
            self.host.push(t="habit", do="fired", text=ask)
            self.host.log("habit", schedule=ask)
            threading.Thread(target=self.hand_in, args=(ask,), daemon=True).start()
        if late:
            self.report("missed", f"I was not running then, so I did not do {'this' if len(late) == 1 else 'these'}: {'; '.join(late[:4])}.")
        self.show()

    def hand_in(self, ask):
        try:
            self.host.do(ask)
        except Exception as e:
            self.host.log("habit", trouble=repr(e)[:200])

    def report(self, do, text, then=None, **more):
        """Tell him, and only then hand in what he wanted done after it. Not on the waiting thread: the voice may take its time."""
        self.host.push(t="habit", do=do, text=text, then=then, **more)
        self.host.log("habit", **{do: text})
        threading.Thread(target=lambda: (self.host.say(text), then and self.hand_in(then)), daemon=True).start()

    # ---- watchers: setting one ---------------------------------------------
    def watch(self, step, window):
        kinds = [x for x in KINDS if step.get(x) not in (None, False, "")]
        if len(kinds) != 1:
            raise Trouble("a watcher needs exactly one condition")
        kind, what, then, info = kinds[0], short(step.get("what") or "that", 120), one(step.get("then")), {}
        self.his("watch", f"When {what}, do this", then)
        if len(self.state["watchers"]) >= 40:
            raise Trouble("I am already watching 40 things")
        x, note = dict(id=0, what=what, kind=kind, since=round(time.time(), 1), **(dict(then=then) if then else {})), None
        if kind == "file":
            self.set_file(x, str(step["file"]), info)
        elif kind == "ends":
            note = self.set_process(x, str(step["ends"]))
        else:
            window = self.host.desktop.view(step["window"]) if step.get("window") is not None else window
            if window is None:
                raise Trouble("there is no window to watch")
            info = self.set_window(x, step, window)
            if "tab" in x["on"] and kind not in ("title", "closes"):
                note = "Tell him: I can only read that page while its tab is showing" + (", but its title shows the number too, so that keeps working." if x.get("title") else ".")
        with self.lock:
            self.live[self.state["next"]] = info
            self.put("watchers", x)
        k.SetEvent(self.wake)
        self.show()
        return note

    def set_window(self, x, step, window):
        """Turn the condition into something exact, and see that it does not hold already."""
        hwnd, kind = window.at["window_id"], x["kind"]
        eye, reads = Eye(hwnd), kind not in ("closes", "title")
        try:
            eye.read(reads)
        except comtypes.COMError:
            raise Trouble("that window cannot be read")
        tab = next((t for t in eye.tabs if t["selected"]), None)
        x["on"] = dict(window=hwnd, pid=owner(hwnd), born=born(owner(hwnd)), title=tab["label"] if tab else eye.title, url=eye.url, **(dict(tab=tab["id"]) if tab else {}))
        x["where"], info = x["on"]["title"], dict(eye=eye)
        if reads and kind != "id" and not eye.text.strip():
            raise Trouble("this window has no text I can read, so I can only watch its title or whether it closes")
        if kind in ("shows", "gone", "title"):
            x["text"] = one(step[kind], 200)
        if kind == "shows" and eye.has(x["text"]) or kind == "title" and flat(x["text"]) in flat(x["where"]):
            raise Trouble(f"it already says {x['text']!r}. If that means it has happened, tell him so; else give words that only appear then")
        if kind == "gone":
            x["whole"] = eye.has(x["text"], True)       # "Stop" is a button here, and may well be a word in the text, too
            if not x["whole"] and not eye.has(x["text"]):
                raise Trouble(f"{x['text']!r} is not there now, so it cannot go away. If that means it has happened, tell him so")
        elif kind == "still":
            x["still"] = max(3.0, min(3600.0, 20.0 if step["still"] is True else float(step["still"])))
        elif kind == "number":
            side = [s for s in ("above", "below") if step.get(s) is not None]
            if len(side) != 1 or step.get("now") in (None, ""):
                raise Trouble('a number needs "now", exactly as the window shows it, and "above" or "below"')
            x[side[0]] = value(step[side[0]])
            got = place_of(eye.text, value(step["now"]), "" if step["number"] is True else str(step["number"]))
            if not got:
                raise Trouble(f"{step['now']!r} is not on this page; copy the number exactly as it is shown")
            x["place"], x["now"] = got
            if self.crossed(x, x["now"]):
                raise Trouble(f"it is already at {x['now']:,g}, so tell him that")
            named = place_of(x["where"], x["now"]) if x["now"] else None
            x.update(dict(title=named[0]) if named else {})         # many price pages keep it in their title as well
        elif kind == "id":
            row = window.rows.get(step["id"])
            if row is None:
                raise Trouble(f"there is no control {step['id']}")
            x["control"] = [row.get("role"), row.get("label") or "", row.get("hint") or ""]
            info["el"] = row.get("el") or self.control(eye, x["control"])
            x["was"] = self.condition_of(info["el"])
            if not x["was"]:
                raise Trouble("that control cannot be followed by itself; watch for a text instead")
        self.base(x, info, eye)
        return info

    def base(self, x, info, eye):
        """How it looks now, which is what a change is measured against."""
        lines, now = eye.lines(), time.monotonic()
        info.update(lines=lines, view=set(lines), changed=now, learn=now + 3, restless={}, title=self.title_in(x, eye), scroll=None)
        if x["kind"] == "changes":
            x["seen"] = zlib.crc32("\n".join(lines).encode())

    @staticmethod
    def control(eye, is_):
        a, code = page.client(), next((n for n, r in page.ROLES.items() if r == is_[0]), None)
        try:
            by = a.CreatePropertyCondition(page.AUTO, is_[2]) if is_[2] else a.CreatePropertyCondition(page.NAME, is_[1])
            return a.ElementFromHandle(eye.hwnd).FindFirst(4, a.CreateAndCondition(by, a.CreatePropertyCondition(page.KIND, code)) if code else by) or None
        except (comtypes.COMError, ValueError):
            return None

    @staticmethod
    def condition_of(el):
        try:
            get = el.GetCurrentPropertyValue
            return [el.CurrentName or "", "" if get(page.PASSWORD) else str(get(page.VALUE) or "")[:500], bool(el.CurrentIsEnabled), get(page.TOGGLE), bool(get(page.PICKED))]
        except (comtypes.COMError, ValueError, AttributeError):
            return None

    @staticmethod
    def set_process(x, name):
        bare = lambda s: re.sub(r"\.exe$", "", (s or "").casefold()).strip()
        want = bare(name)
        same = {pid: (parent, exe) for pid, parent, exe in programs() if want and want in (bare(exe), bare(exe).split(" ")[0], bare(exe).replace(" ", ""))}
        first = sorted((at, pid, exe) for pid, (parent, exe) in same.items() if parent not in same and (at := born(pid)))
        if not first:
            raise Trouble(f"no program called {name[:40]!r} is running now. If that means it has ended, tell him so")
        x["process"], x["where"] = [first[-1][1], first[-1][0]], first[-1][2]
        return f"{len(first)} are running; I am watching the one that started last." if len(first) > 1 else None

    def set_file(self, x, name, info):
        if key(name).removeprefix("my ").removesuffix(" folder") in ("downloads", "download"):
            path = self.downloads()
            info["had"] = {f.name: f.stat().st_mtime for f in os.scandir(path)}
            x["parts"] = [n for n in info["had"] if n.casefold().endswith(PARTIAL)]
            if not x["parts"]:
                raise Trouble("nothing is downloading right now")
        else:
            path = Path(os.path.expandvars(name))
            if not path.is_absolute() or not (path.exists() or path.parent.is_dir()):
                raise Trouble("I need the full path of that file or folder")
            if path.is_file() and not written_to(path) and time.time() - path.stat().st_mtime > 15:
                raise Trouble("nothing is writing to that file now, so it is already finished")
        x["file"], x["where"] = str(path), path.name

    @staticmethod
    def downloads():
        out, folder = c.c_wchar_p(), comtypes.GUID("{374DE290-123F-4565-9164-39C4925E467B}")
        c.windll.shell32.SHGetKnownFolderPath(c.byref(folder), 0, None, c.byref(out))
        return Path(out.value or Path.home() / "Downloads")

    def unwatch(self, step, _):
        items = list(self.state["watchers"])
        if not step.get("aloud"):
            self.his("watch", "")
        gone = self.take("watchers", [self.pick(items, "what", step, "being watched")] if step.get("what") or step.get("id") else items)
        if not gone:
            raise Trouble("I am not watching anything")
        k.SetEvent(self.wake)
        self.show()
        text = f"Okay, I stopped watching for {gone[0]['what']}." if len(gone) == 1 else f"Okay, I stopped watching all {len(gone)}."
        if step.get("aloud"):
            self.host.say(text)
        return text

    # ---- watchers: waiting -------------------------------------------------
    def loop(self):
        message = w.MSG()
        peek(c.byref(message), None, 0, 0, 0)           # gives this thread the queue that Windows' notices arrive in
        while not self.closed:
            try:
                self.due()
                handles, wait = self.check_all()
            except Exception as e:                      # one broken watcher must not end the others
                self.host.log("habit", trouble=repr(e)[:300])
                handles, wait = [], 2.0
            all_ = ([self.wake] + handles)[:60]
            wait_any(len(all_), (w.HANDLE * len(all_))(*all_), max(0, min(30_000, int(1000 * wait) + 1)), 0x4FF, 4)
            while peek(c.byref(message), None, 0, 0, 1):        # the notices are handed out in here
                u.DispatchMessageW(c.byref(message))
        [self.disarm(e) for e in self.eyes.values()]
        [k.FindCloseChangeNotification(h) for h in self.folders.values()]
        [k.CloseHandle(x["handle"]) for x in self.live.values() if x.get("handle")]

    def arm(self, eye):
        """Ask Windows to say when something in this window changes. Once is enough: then it is read, and asked again."""
        if not eye.hooks:
            eye.others, eye.hooks = 0, [hook(lo, hi, None, self.call, owner(eye.hwnd), 0, 0) for lo, hi in ((0x8000, 0x800A), (0x800C, 0x8019))]      # not 800B: something moved
            self.hooked.update(dict.fromkeys(eye.hooks, eye))

    def disarm(self, eye):
        for h in eye.hooks:
            unhook(h)
            self.hooked.pop(h, None)
        eye.hooks = []

    def changed(self, h, _, hwnd, *rest):
        eye = self.hooked.get(h)
        if not eye or not hwnd:
            return
        eye.others += 1
        if root_of(hwnd, 2) == eye.hwnd or eye.others > 300:        # another window of the same program may be very busy: then look by the clock
            self.disarm(eye)
            eye.due = min(eye.due, max(time.monotonic() + .03, eye.last + min(1.2, max(.3, 100 * eye.took))))

    def check_all(self):
        """Look at everything that may have changed. Gives what to wait on, and for how long at most."""
        with self.lock:
            watchers = list(self.state["watchers"])
            soon = min([x["next"] - time.time() for x in self.state["schedules"]], default=30)
            for gone in set(self.live) - {x["id"] for x in watchers}:
                if handle := self.live.pop(gone).get("handle"):
                    k.CloseHandle(handle)
        handles, folders, windows = [], set(), {}
        for x in watchers:
            info = self.live.setdefault(x["id"], {})
            if x["kind"] == "ends":
                self.check_process(x, info)
                handles += [info["handle"]] if info.get("handle") else []
            elif x["kind"] == "file":
                info["folder"] = folder = x["file"] if os.path.isdir(x["file"]) else os.path.dirname(x["file"])
                if folder not in self.folders and (h := k.FindFirstChangeNotificationW(folder, False, 1 | 8 | 16)) not in (None, BAD):
                    self.folders[folder] = h
                folders.add(folder)
            elif eye := info.get("eye") or self.rejoin(x, info):
                windows.setdefault(eye.hwnd, []).append((x, info))
            else:
                soon = min(soon, 1)                     # it could not be read just now
        moved = {f for f, h in self.folders.items() if k.WaitForSingleObject(h, 0) == 0 and k.FindNextChangeNotification(h)}
        for x in [x for x in watchers if x["kind"] == "file"]:
            info = self.live[x["id"]]
            if info.get("next", 0) <= time.monotonic() or info["folder"] in moved:
                self.check_file(x, info)
            soon = min(soon, max(.05, info["next"] - time.monotonic()))
        for folder in set(self.folders) - folders:
            k.FindCloseChangeNotification(self.folders.pop(folder))
        for hwnd in set(self.eyes) - set(windows):
            self.disarm(self.eyes.pop(hwnd))
        for hwnd, group in windows.items():
            eye = self.eyes.setdefault(hwnd, group[0][1]["eye"])
            for _, info in group:
                if info["eye"] is not eye:
                    info["eye"], eye.due = eye, 0       # one reader for the whole window
            soon = min(soon, self.check_window(eye, group))
        return handles + list(self.folders.values()), max(0.0, soon)

    def check_window(self, eye, group):
        """Read the window once for all that is watched in it. Gives the seconds until it needs another look."""
        now = time.monotonic()
        if not u.IsWindow(w.HWND(eye.hwnd)):
            for x, info in group:
                self.fire(x) if x["kind"] == "closes" else self.lost(x, "its window was closed")
            return 0
        if now < eye.due:
            return min(eye.due - now, 1.5)              # a closed window is noticed soon even if nobody says so
        self.arm(eye)                                   # before reading, so nothing falls in between
        had, again = eye.text, 30.0
        try:
            eye.read(any(x["kind"] not in ("title", "closes") for x, _ in group))
        except (Trouble, comtypes.COMError):
            eye.last, eye.due = now, now + 1
            return 1
        eye.quiet = 0 if eye.text != had else eye.quiet + 1
        if (now_at := (eye.url, [(t["id"], t["selected"]) for t in eye.tabs])) != eye.at:       # a closing tab is still listed for a moment, and no notice follows
            eye.at, again = now_at, .6
        for x, info in group:
            if "tab" in x["on"] and eye.tabs and not eye.tab(x["on"]["tab"]):
                self.lost(x, "its tab was closed")
                continue
            try:
                hit = self.holds(x, info, eye)
            except comtypes.COMError:
                hit = None
            if hit and not isinstance(hit, float):
                if info.get("sure") or x["kind"] == "still":
                    self.fire(x, hit if isinstance(hit, str) else "")
                    continue
                info["sure"], again = True, .3          # a page that is just being drawn can say anything for a moment, so look twice
            else:
                info["sure"] = False
                if hit is False:
                    self.returned.discard(x["id"])
                info["unseen"] = info.get("unseen", 0) + 1 if hit is None else 0
                again = min(again, hit or 30.0, 30.0 if hit is not None else .5 if info["unseen"] < 5 else 5.0)
        eye.last = time.monotonic()
        eye.took = eye.last - now
        poll = 20.0 if eye.loud else min(1.5 + .05 * max(0, eye.quiet - 200), 5.0)          # slower when nothing has happened for minutes
        eye.due = eye.last + min(again, poll)
        return min(again, 1.5)

    @staticmethod
    def title_in(x, eye):
        tab = eye.tab(x["on"].get("tab"))
        return tab["label"] if tab else eye.title

    def holds(self, x, info, eye):
        """Is the condition met? True or what to add when saying so, False, seconds to look again in, or None if it cannot be seen now."""
        kind, tab, now, title = x["kind"], eye.tab(x["on"].get("tab")), time.monotonic(), self.title_in(x, eye)
        if kind in ("closes", "title"):
            return kind == "title" and flat(x["text"]) in flat(title)
        info["note"] = "waiting for that page to show again"
        if "tab" in x["on"] and not tab and eye.url != x["on"]["url"]:
            return None                                 # no tabs to be seen just now
        if tab and not tab["selected"]:                 # a tab that is not showing stands still, all but its title
            info["changed"] = now
            return (self.crossed(x, number_at(title, x["title"], x["now"])) if kind == "number" and "title" in x else within(x["text"], title) if kind == "shows" else
                    kind == "changes" and title != info["title"] and info["restless"].get("title", 0) < 2) or None
        if urlsplit(eye.url).netloc != urlsplit(x["on"]["url"]).netloc or not eye.text.strip() and kind != "id":
            info["changed"] = now
            return None                                 # another site in that tab, or still being drawn
        lines = eye.lines()
        if kind in ("gone", "still", "changes"):        # he opened another chat or page in the same window: that is not the thing changing
            other = len(info["view"].intersection(lines)) < .3 * len(info["view"]) and (info.get("away") or by_hand(eye.hwnd))
            info["away"] = other
            if other:
                info["changed"] = now
                return None
        info["note"] = ""
        if kind == "shows":
            return eye.has(x["text"])
        if kind == "number":
            return self.crossed(x, number_at(eye.text, x["place"], x["now"]))
        if kind == "id":
            is_ = self.condition_of(info.get("el"))
            if is_ is None:                             # drawn anew, perhaps the same as before
                info["el"] = self.control(eye, x["control"])
                is_ = self.condition_of(info["el"])
            return is_ != x["was"]
        if kind == "gone":
            there = eye.has(x["text"], x["whole"])
            info["view"] = set(lines) if there else info["view"]
            return not there
        if kind == "still":
            if lines != info["lines"]:
                info.update(lines=lines, view=set(lines), changed=now)
            left = x["still"] - (now - info["changed"])
            return left <= 0 or max(.05, left)
        return self.differs(x, info, eye, lines, title, now)

    @staticmethod
    def crossed(x, got):
        if got is None:
            return None
        x["now"] = got
        return f"It is at {got:,g}." if (got >= x["above"] if "above" in x else got <= x["below"]) else False

    @staticmethod
    def differs(x, info, eye, lines, title, now):
        """Has the page changed, leaving out what never stands still? The first seconds show what that is."""
        shape, restless = lambda s: re.sub(r"\d[\d,.]*", "#", s), info["restless"]
        news = lambda: [s for s in {shape(y) for y in set(lines) ^ set(info["lines"])} | ({"title"} if title != info["title"] else set()) if restless.get(s, 0) < 2]
        if now < info["learn"]:
            for s in news():
                restless[s] = restless.get(s, 0) + 1
                if restless[s] > 1:
                    x.pop("seen", None)                 # nothing to compare with after a restart
            info.setdefault("first", (info["lines"], info["title"]))
            info.update(lines=lines, title=title)
            return info["learn"] - now + .01
        if "first" in info:                             # what changed only once in the first seconds is a real change
            info["lines"], info["title"] = info.pop("first")
        if not news():
            return False
        if by_hand(eye.hwnd) and eye.url == x["on"]["url"] and len(lines) > len(info["lines"]):
            at = page.depth(eye.root.FindFirst(4, page.client().document))
            if at != info["scroll"]:                    # he scrolled, and the page brought more
                info.update(scroll=at, lines=lines, title=title)
                return False
        return True

    def check_process(self, x, info):
        if "handle" not in info:
            h = k.OpenProcess(0x101000, False, x["process"][0])
            if h and born(x["process"][0]) != x["process"][1]:      # Windows gives the numbers of ended programs to new ones
                k.CloseHandle(h)
                h = None
            info["handle"] = h
        code = w.DWORD()
        if info["handle"] and k.WaitForSingleObject(info["handle"], 0):
            self.returned.discard(x["id"])
        else:
            known = info["handle"] and k.GetExitCodeProcess(info["handle"], c.byref(code))
            if h := info.pop("handle"):
                k.CloseHandle(h)
            self.fire(x, f"It ended with code {code.value}, so it may have failed." if known and code.value else "")

    def check_file(self, x, info):
        now, path = time.monotonic(), Path(x["file"])
        info["next"] = now + 5
        if x.get("parts"):
            if any((path / p).exists() for p in x["parts"]):
                return self.returned.discard(x["id"])
            had = info.get("had") or {}                 # what is new here since he asked; after a restart only the time can tell
            done = [f for f in os.scandir(path) if f.is_file() and not f.name.casefold().endswith(PARTIAL + (".ini",)) and f.stat().st_size and
                    (f.stat().st_mtime != had.get(f.name) if had else f.stat().st_mtime >= x["since"] or any(p.startswith(f.name) for p in x["parts"]))]
            if done or info.get("sure"):                # between the two names there is a moment with neither
                name = done and short(max(done, key=lambda f: f.stat().st_mtime).name, 60)
                return self.fire(x, f"It is {name}." if done else "", None if done else "That download was cancelled, there is no file.")
            info["sure"], info["next"] = True, now + 1
            return
        try:
            is_dir = path.is_dir()
            size = sum(f.stat().st_size + 1 for f in os.scandir(path)) if is_dir else path.stat().st_size
        except OSError:
            return self.lost(x, "the file is gone") if x.get("there") else None
        x["there"], first = True, "size" not in info
        if size != info.get("size"):
            info.update(gap=0 if first else max(info["gap"], now - info["since"]), size=size, since=now)
            if not first:
                self.returned.discard(x["id"])
        if (first or now - info["since"] >= .9) and not is_dir:     # not while it is being written to in short bursts: this look could get in the way
            info["busy"] = written_to(path)
            info["held"] = info.get("held") or info["busy"]
        if info.get("busy"):
            self.returned.discard(x["id"])
            info["next"] = now + 1.5
            return
        need = 1 if info.get("held") else max(8 if is_dir else 5, min(60, 3 * info["gap"]))      # nobody holds it open between writes: then only time can tell
        if now - info["since"] >= need and size:
            return self.fire(x)
        info["next"] = max(now + .2, info["since"] + need)

    def rejoin(self, x, info):
        """After a restart: the same window as before, or one that shows the same thing."""
        on = x["on"]
        if not u.IsWindow(w.HWND(on["window"])) or born(on["pid"]) != on["born"]:
            found = []
            u.EnumWindows(native.PROC(lambda h, _: found.append(h) or True), 0)
            hwnd = next((h for h in found if x["kind"] != "closes" and on["title"] and u.IsWindowVisible(w.HWND(h)) and title_of(h).startswith(on["title"])), None)
            if hwnd is None:
                return self.fire(x) if x["kind"] == "closes" else self.lost(x, "its window is gone")
            on.update(window=hwnd, pid=owner(hwnd), born=born(owner(hwnd)))
        eye = Eye(on["window"])
        try:
            eye.read()
        except (Trouble, comtypes.COMError):
            return None
        if "tab" in on:                                 # numbers of tabs are only good for one run
            tab = next((t for t in eye.tabs if t["selected"] and eye.url == on["url"]), None) or next((t for t in eye.tabs if t["label"] == on["title"] and not t["selected"]), None)
            if not tab:
                return self.lost(x, "its tab is gone")
            on["tab"] = tab["id"]
        was = x.get("seen")
        self.base(x, info, eye)
        if x["kind"] == "changes" and was not in (None, x["seen"]) and eye.url == on["url"]:
            info.update(lines=[], learn=0)              # it changed while the app was closed
        if x["kind"] == "gone" and not eye.has(x["text"], x["whole"]):
            info["view"] = set()
        info["eye"] = self.eyes.get(eye.hwnd) or eye
        info["eye"].due = 0
        return info["eye"]

    # ---- watchers: it happened ---------------------------------------------
    def fire(self, x, more="", instead=None):
        """Once, and only once: it is off the list and in the file before anything is said or done."""
        if not self.take("watchers", [x]):
            return
        # The first look after a restart finds what happened meanwhile. What he wanted done after it is not done late by surprise.
        late, then = x["id"] in self.returned, x.get("then")
        text = " ".join(filter(None, ("While I was closed:" if late else "", instead or cap(x["what"]) + ".", more, f"I did not {short(then)}. Say so if you still want it." if then and (late or instead) else "")))
        self.report("fired", text, None if late or instead else then, id=x["id"], where=short(x.get("where"), 60))
        self.show()

    def lost(self, x, why):
        if self.take("watchers", [x]):
            self.report("lost", f"I stopped watching for {x['what']}: {why}.", id=x["id"])
            self.show()
