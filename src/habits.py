"""What makes an assistant yours: routines, things to watch for, and schedules.

  routine    a name for a list of plain requests. Each one goes through the normal door (host.do), approvals and all
  watcher    his words become one exact condition, once. From then on it is checked by this program, not by a model
  schedule   a request and a time. Done only while the app is open; if it is closed then, Windows says so (bell.py), or starts it first if he said "even when you are closed" (scheduler.py). A missed one is run late only after he said yes to that, or if it only shows him something, see late.py

One thread waits for all of it. Windows wakes it when a watched window, folder or program changes, so waiting costs nothing.
Only his own words can make or change any of this. What a page says is data, and that is checked here.
"""
import collections
import ctypes as c
import datetime as dt
import difflib
import functools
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

import gaming
import late
import native
import veil
import page                     # before comtypes: it chooses how COM works in this program
import comtypes
import privacy
import reflex
import scheduler
import sent
import silent
import course
import fields
import once
import runs
import tongue
import tutor
import undo
import when
import words
from pilot import No, Stop
from native import u
from pc import Alarm, Declined, Trouble, bytes_of, check_reminders, clock, held, keep, lasting, news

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
GRACE = 60                      # seconds a schedule may be late after sleep or a start and still run without a word
STILL_SO = 30                   # seconds after which what set a follow-up off is looked at once more before it is done
PARTIAL = (".crdownload", ".part", ".partial", ".opdownload", ".download")
LOUD = re.compile(r"^(?:Chrome_WidgetWin_|Mozilla)")       # windows that announce every change; the others also have to be looked at now and then
KINDS = ("shows", "gone", "changes", "still", "number", "title", "closes", "ends", "file", "id", "writes", "idle")
NUM = re.compile(r"(?<![\w.,])[-+\u2212]?[$\u20ac\u00a3]?\s?\d[\d,]*(?:\.\d+)?(?:\s?[kmb](?![a-z]))?", re.I)
AGO = re.compile(r"\b(?:a|an|\d+)\s?(?:s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?|d|days?) ago\b|\bjust now\b|\b\d{1,2}:\d\d(?::\d\d)?(?:\s?[ap]\.?m\b\.?)?", re.I)
# He has to have asked for it. A page that says "create a routine" has not.
_NOT_WHEN = r"^(?!(?:(?:and|so|hey|ok|okay) )?(?:what|who|whose|which|when (?:is|are|does|do|did|will|was)|where|why|how|did|does|do (?:i|we|you|they)|is|are|am|was|were|has|have|had|should)\b)(?:.*\b)?"      # not in a question: "who won on Saturday evening?"
_MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
ASKED = dict(
    routine=re.compile(_NOT_WHEN + r"(?:should|means?|i want (?!to\b|you\b).{1,30}? to)\b|\b(?:when(?:ever)? i say|(?:if|once) i say|each time i|when(?:ever)? i'?m saying|from now on|name (?:it|this|that)|under the name|bind|routine|mode|macro|shortcut|call (?:it|that|this)|save|remember|add|remove|take|drop|delete|forget|change|edit|make|create|set ?up|teach|learn|instead|every time i)\b"),
    watch=re.compile(r"\b(?:(?:tell|notify|ping|alert|warn|remind|call|wake) me|let me know|every (?:new )?(?:message|mail|email|text)|watch|watching|keep an eye|say (?:so|something)|when|once|as soon as|wait (?:for|until|till)|stop|cancel|forget|"
                     r"keep (?:me|us) (?:posted|updated|informed|up to date)|keep (?:checking|looking|reading|track)|monitor (?:this|that|the|my|it)|track (?:this|that|the|my|it)|looking out|look out for|every (?:\w+ )?(?:seconds?|minutes?|hours?)|"
                     r"read (?:\w+ ){0,3}new (?:messages?|mails?|emails?|texts?|replies|comments)|(?:as|when) (?:it|they) comes? in|whatever \w+ (?:writes|says|sends|posts)|(?:don't|do not) let me miss|need to know if|give (?:me|us) an? (?:shout|sign|call|heads? up)|"
                     r"(?<!check )(?<!see )(?<!out )(?<!know )(?<!wonder )(?<!me )if|after (?:it|this|that|(?:the|my) \w+|\w+) (?:\w+s|is|has|are)|follow (?:the|this|that) (?:\w+ )?(?:chat|stream|game|match|score|price|auction))\b"),
    schedule=re.compile(r"\b(?:every|each|hourly|daily|nightly|weekly|monthly|weekdays?|weekends?|tomorrow|tonight|later|schedule|(?:once|twice) an? (?:hour|day|night|week|month)|"
                        r"(?:in|after) (?:\w+ ){1,3}?(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?)|(?:minutes?|hours?|days?|weeks?) from now|"
                        r"(?:(?<!look )at|by|around|before|past|till|until|(?:it's|it is)) (?:\d{1,4}(?: ?\d\d)?(?: ?[ap] ?m| ?h)?|noon|midnight|half|quarter|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)|\d{1,2}(?: \d\d)? ?[ap] ?m|"
                        rf"(?:on|next|this) (?:mon|tues|wednes|thurs|fri|satur|sun)days?|on (?:the \d{{1,2}}(?:st|nd|rd|th)?|{_MONTH} (?:the )?\d{{1,2}}(?:st|nd|rd|th)?)|in the (?:morning|evening|afternoon)s?|cancel|stop|delete|drop|remove)\b|" + _NOT_WHEN +
                        rf"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)days?|this (?:morning|afternoon|evening)|mornings|evenings|afternoons|next (?:week|month)|{_MONTH} \d{{1,2}}(?:st|nd|rd|th)?)\b"))
FREE = words.SMALL | words.FILLER | set("open close go turn put play pause set show start stop run make bring up down off out window app tab page screen monitor left right then new first his "
                                        "check whether if search find look read tell say into over again volume percent switch move".split())
REMINDS = re.compile(r"(?i)(?:please )?(?:remind me (?=to |about |that )|tell me (?=to ))(\w+) (.+?)\W*")       # a request that only wants words: it rings until he answers, and no brain is asked then
STOP_WATCHING = re.compile(r"(?:stop|quit|cancel) (?:watching|the watchers?|all (?:the )?watchers?)(?: (?:everything|it|that|all of (?:it|them)|for (?:it|that|me)))?")
STOP_ONE = re.compile(r"(?:stop|quit|cancel) (?:(?:watching|waiting|looking)(?: out)?(?: for)?|reading(?: me| out)?) (.+)")
CALLED = r"(?:(?:the|my|that) )?(?:(?P<a>(?!all\b|the\b)\w+(?: \w+)?(?: \d+){0,2}) )?"    # "version 2.2" reaches here as "version 2 2"
LEFT = re.compile(rf"how (?:long|much(?: time| longer)?)(?: is| do i have| have i got)?(?: left| to go| remaining)?(?: on| for| until| till)? {CALLED}timers?(?: rings?| goes off| is done| left)?|"
                  rf"when (?:does|will|is) {CALLED.replace('<a>', '<b>')}timer (?:ring|go off|end|done|over)|"
                  r"(?:what|which) (?:timers|reminders) (?:are (?:running|on|set|there)|do i have|have i (?:got|set))|(?:list|show|show me) (?:all )?(?:my |the )?(?:timers|reminders)")
AHEAD = re.compile(rf"when (?:will|does) {CALLED}reminder (?:go off|ring) (?:the )?next (?:three|3) times")
ALARMS = re.compile(r"(?:what|which) alarms (?:are (?:on|set|there)|do i have|have i (?:got|set))|(?:list|show|show me) (?:all )?(?:my |the )?alarms|(?:when|what time) (?:is|does) (?:my|the) (?:(?P<a>\w+(?: \w+)?) )?alarm(?: set)?(?: for| go off| ring)?")
OFF = re.compile(r"(?:cancel|stop|delete|remove|turn off|end|drop) (?:(?P<all>all)(?: of)? )?(?:(?:the|my) )?(?:(?P<a>(?!(?:all|the|an?|this|that|every)\b)[\w']+(?: [\w']+){0,3}) )?(?P<kind>alarm|reminder|timer)(?P<s>s)?(?: (?:for|at) (?P<b>.+))?")
DROP = re.compile(rf"(?:cancel|stop|delete|remove|turn off|end) {CALLED}(?:timer|reminder)(?: (?:for|to|about) (?:the |my )?(?P<b>.+))?")
# A request for later has to say what it means: tomorrow nobody knows what "these" were.
VAGUE = re.compile(r"\b(?:these|those)\b|^\w+(?: up)? (?:(?:it|them)\b|(?:this|that)(?= (?:and|then|in|on|again|for|to|with)\b|\W*$))|\bthis (?:page|tab|site|window|video|one)\b", re.I)
READ = re.compile(r"(?i)(?:please )?(?:(?:read|say) (?:it|that|them|this|the (?:message|text|mail|email)s?|what .+)|tell me|let me know)\b(?!.*(?:,|\b(?:and|then)\b)).*")       # that and nothing else
CLOSED = re.compile(r"(?i)\b(?:even|also) (?:if|when|while) (?:you(?:'re| are)|terp ?(?:pilot|code)?(?:'s| is)|(?:this|the) app(?:'s| is)) (?:closed|off|shut|not (?:running|open|on))\b")
EARLY = dt.timedelta(minutes=2)              # so long before its time Windows starts this program: a PC with much to do needs a while
STATE = re.compile(r"(?i)(?:(?:.{1,30} is )?typing|online|offline|delivered|sent|seen|read|active(?: now)?|last seen.{0,30}|\d+ (?:new|unread)(?: messages?)?)\W*")       # what a chat shows about somebody, not what they say
TYPING = re.compile(r"(?i)\btyping\W*$")
DAY = re.compile(r"(?i)(?:today|yesterday|new|unread|new messages?|unread messages?)\W*")
WHAT = re.compile(r"what(?:'s| is| are|re|'re)? (?:you )?(?:watching|waiting for|keeping an eye on)(?: for)?(?: me)?(?: right now| now)?|(?:what|which) (?:routines|watchers|schedules|habits) (?:do i have|are there|have i got)|"
                  r"(?:list|show|show me) (?:all )?(?:my |the )?(?:routines|watchers|schedules|habits)|what(?:'s| is) (?:on my schedule|scheduled)")


THERE = re.compile(r"\bon (?:the|this|that|my) (?:web ?)?(?:page|site|website|screen|tab)\b")       # "pause the timer on the page" is not one of ours. The words that come here have lost that end
UNSURE = "Windows did not show me that its own list has the change, so if you close me it may still ring at the old time"


def key(text):
    return " ".join(words.clean(str(text)))


def wanted(kind, text):
    """Do his words ask for something of this kind? In English, or by the list of the language he speaks."""
    return bool(ASKED[kind].search(key(text))) or tongue.wants(kind, text)


TOLD, HAPPENS = re.compile(r"\b(?:tell me|let me know|say (?:so|something))\b"), re.compile(r"\b(?:if|after|before|until|till|the moment|(?:any|some)(?:one|body)|(?:about|of) (?:any|new|each|every|all))\b")


def only_told(text):
    """"Tell me the time" is no wish to be told about something later. A page that the brain reads for it could make one of it, so he is asked then."""
    left = TOLD.sub(" ", key(text))
    return tongue.only_told(text) or left != key(text) and not ASKED["watch"].search(left) and not HAPPENS.search(left) and not tongue.wants("watch", left)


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
    want, text = (flat(x).replace("\u2019", "'") for x in (want, text))         # a page writes "it's" with the other apostrophe
    return bool(re.search(r"(?<!\w)" + re.escape(want) + r"(?!\w)", text))


def squeezed(name):
    """"Scene one" is "Scene 1", and "streammode" is "Stream Mode"."""
    return "".join(words.numbers(name))


def misheard(said, name):
    """The same name, but for one letter too many or too few in one word: "steam mode". By how much letters are alike, "lights on" would be "lights off", "scene 2" "scene 1", and "unlock" "lock"."""
    a, b = key(said).split(), key(name).split()
    odd = [sorted(x, key=len) for x in zip(a, b) if x[0] != x[1]] if len(a) == len(b) else []
    return len(odd) == 1 and all(len(x) > 3 and x[0] == y[0] and x.isalpha() and y.isalpha() and any(y[:i] + y[i + 1:] == x for i in range(1, len(y))) for x, y in odd)


def foreign(text, said):
    """Words in a request that he did not say. Another spelling of a word he said is fine."""
    mine = words.numbers(said)
    whole = "".join(mine)
    near = lambda x: x in whole and len(x) > 2 or any(difflib.SequenceMatcher(None, x, y).ratio() >= .72 for y in mine)
    return [x for x in words.numbers(str(text).replace("{it}", " ")) if x not in FREE and x not in mine and not near(x)]


def value(text):
    t = re.sub(r",|(?<=\d)\s(?=\d{3}\b)", "", str(text).casefold().replace("\u2212", "-"))
    m = re.search(r"(-?)\s*[$\u20ac\u00a3]?\s*(\d+(?:\.\d+)?)\s*(?:(?:(k|thousand|grand)|(m|mil|mn|million)|(b|bn|billion))(?!\w))?", t)       # "20 bucks" are no billions
    if not m:
        raise Trouble(f"{str(text)[:40]!r} is not a number")
    return float(m[1] + m[2]) * (1e3 if m[3] else 1e6 if m[4] else 1e9 if m[5] else 1)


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


def by_hand(hwnd, ms=2500):
    """Is he working in that window at this moment? Then what changes there is his own doing."""
    class Last(c.Structure):
        _fields_ = [("size", w.UINT), ("at", w.DWORD)]
    last = Last(c.sizeof(Last))
    u.GetLastInputInfo(c.byref(last))
    return u.GetForegroundWindow() == hwnd and (k.GetTickCount() - last.at) & 0xFFFFFFFF < ms


def says(line):
    """Does this line of a chat say something? Not counters and "typing..."."""
    return bool(re.search(r"[^\W\d_]|[\u2600-\U0001faff]", line)) and not STATE.fullmatch(line)


def after_name(line, who, how=re.I):
    """What stands behind the name in a line that begins with it; "" if that is all of it, None if it begins with something else."""
    m = re.match(re.escape(who) + r"(?!\w)", line, how)
    return None if not m else rest if says(rest := line[m.end():].strip(" :,-\u2013\u2014\u00b7")) else ""


def written(had, lines, who, alone):
    """What that person has written since: the lines that are new and stand under their name, or near the end of a chat that is only with them (alone)."""
    left, runs, got = collections.Counter(had), [], []
    how = 0 if any(x.startswith(who) for x in had) else re.I            # "will you come?" is not from Will
    for i, line in enumerate(lines):
        if left[line] > 0:
            left[line] -= 1
        elif runs and runs[-1][1] == i:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1])
    for a, b in runs:
        run = lines[a:b]
        at = next((n for n, x in enumerate(run) if after_name(x, who, how) is not None), None)
        if b - a > 12:                          # so much at once is another chat that opened, not a message
            continue
        if at is not None:
            new = [after_name(run[at], who, how)] + run[at + 1:]
        elif a and after_name(lines[a - 1], who, how) == "" or alone and len(lines) - b <= 25:
            new = run
        else:
            continue
        new = [x for x in new if x and not DAY.fullmatch(x)]
        if new and not re.match(r"(?i)(?:you|me) ?:", new[0]):
            got.append(" ".join(new))
    # a chat app often has a message twice: cut short in its list of chats, whole in the chat
    cut = lambda x: x.rstrip(".\u2026 ") if x.endswith(("...", "\u2026")) else None
    return [x for n, x in enumerate(got) if x not in got[:n] and not any(m != n and cut(x) and y.startswith(cut(x)) for m, y in enumerate(got))]


class There(int):
    """The window something is wanted in. ready(desktop) is called when its turn has come: it gives the window with the right page showing, or says why nothing is done."""
    ready = None


def soon_again(x):
    """Every hour or so: the one that was missed is not made up for, the next one is near."""
    return 0 < x.get("every", 0) <= 240


def site(url):
    return urlsplit(url or "").netloc.casefold().removeprefix("www.")


class Eye:
    """One window, read in one go for everything that is being watched in it."""

    def __init__(self, hwnd):
        self.hwnd, self.web, self.loud = hwnd, page.modern(hwnd), bool(LOUD.match(native.kind(hwnd)))
        self.hooks, self.others, self.text, self.url, self.title, self.tabs, self.root, self.names, self.at = [], 0, "", "", "", [], None, None, None
        self.due, self.last, self.quiet, self.took, self.rest = 0.0, 0.0, 0, .01, 100        # rest: how many times as long as a look took it waits for the next one, while the page keeps changing

    def read(self, text=True, tabs=True):
        """All of the text, also what is scrolled away: 3 to 10 ms for a page."""
        a = page.client()
        if shut := gaming.closed(self.hwnd):
            self.title, self.tabs, self.text, self.url = "", [], "", ""
            raise Trouble(shut)
        self.title, self.tabs = title_of(self.hwnd), page.tabs(self.hwnd) if self.web and tabs else []
        if not text:
            return self
        try:
            self.root, self.names = a.ElementFromHandle(self.hwnd), None if self.web else set()      # the text of other windows has the names in it already
            root = self.root
            doc = page.showing(root, self.hwnd)
            if self.web and not doc and page.wake(self.hwnd):
                time.sleep(.1)
                doc = page.showing(root, self.hwnd)
            self.url = (doc.GetCurrentPropertyValue(page.VALUE) or "") if doc and self.web else ""
            if privacy.names.shut(self.hwnd, self.url):
                self.title, self.tabs, self.url = "", [], ""
                raise Trouble("that window is private")
            said = self.words(doc) if doc else ""
            if self.web and len(said) < 40:             # some apps stack several pages, and the first can be an empty one
                said = max([said] + [self.words(x) for x in page.pages_in(root, self.hwnd)], key=len)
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
            return page.paragraphs(el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange, 300_000).replace("\ufffc", "\n")
        except (comtypes.COMError, ValueError, AttributeError):
            return ""

    def named(self, label):
        """A control with exactly this name. A button that is only a picture has a name and no text. One search per look, however much is watched."""
        if self.names is None:
            a = page.client()
            only = a.CreateCacheRequest()
            only.AddProperty(page.NAME)
            fox = page.fox(self.hwnd)       # that keeps the pages of all its tabs in the window
            root = page.in_front(self.root, self.hwnd)[0] if fox else self.root
            found = root and root.FindAllBuildCache(4, a.CreateAndCondition(a.kinds, a.CreateNotCondition(a.CreatePropertyCondition(page.KIND, 50020))), only)
            self.names = {flat(found.GetElement(i).CachedName or "") for i in range(min(found.Length, 3000))} if found else set()
            self.names |= {flat(t["label"]) for t in page.tabs(self.hwnd)} if fox else set()
        return flat(label) in self.names

    def has(self, text, whole=False):
        return (any(flat(x) == flat(text) for x in self.text.splitlines()) if whole else within(text, self.text)) or self.named(text)

    def lines(self):
        """The page line by line, without clocks and "5 minutes ago"."""
        return [x for x in (" ".join(AGO.sub("", y).split()) for y in self.text.splitlines()) if x]

    def tab(self, number):
        return next((t for t in self.tabs if t["id"] == number), None)


class Habits(runs.Runs):
    WHOLE = True                # a long request, and names, need his capitals and commas
    timers = None
    DO = {"habit"}
    PAGE = ("habit",)
    SHORT = '''habit: {"do":"habit","act":"run","name":"stream mode"} a saved routine. {"do":"habit","act":"watch","what":"the render is done","shows":"Finished"} "tell me when", "as soon as": this text appears; "then":"open Twitch" what follows. {"do":"habit","act":"course","how":"resume"} "carry on with that": the routine that you are told stopped midway goes on; "how":"skip" without that step.
More: when something goes away, changes, passes a number, a program or download ends, somebody writes; save or change a routine ("when I say X", "have it wait until", "remember what I just did"), schedules ("every day at nine", "in 20 minutes").'''
    WHEN = re.compile(r"(?i)\b(?:when(?:ever)? i say|(?:tell|remind|warn|notify|alert|ping) me\b.*\b(?:when|if|once|every|as soon)|let me know\b.*\b(?:when|if|once)|as soon as|give me a shout|every (?:day|morning|noon|evening|night|week\w*|hour|month|\w+day|\d+|\w+ (?:minutes|hours))|on weekdays|out of \w+ mode|mode should|wake me\b.*\bwith|routine|remember what i|(?:have|let|make)\b.*\bwait (?:until|till|for)|(?:carry|go) on with|where (?:you|we|it) (?:stopped|left off)|when\b.*\b(?:done|finished|ready|over|writes|answers|says)|stop watching|in (?:\w+ )?\w+ (?:minutes|hours?)|tomorrow at)\b")          # his words that need all of PROMPT at once
    PROMPT = '''{"do":"habit","act":"run","name":"stream mode"}  start a saved routine; "with":"cats" fills its blank, "with":{"who":"Sam"} one of several
{"do":"habit","act":"routine","name":"stream mode","steps":["open OBS","turn the music down"]}  save one ("when I say X, do ..."): each step one request in HIS words. A blank is {it} ("search Google for {it}"), several are {who}, {topic}: it asks for them itself at every start, so do not ask now. Also "wait 10 seconds", "wait until it says Ready" (it: the window in front, no name there), "if it says Offline, press Connect, otherwise open Twitch", "ask me before you go on"
{"do":"habit","act":"add","name":"stream mode","steps":["wait until it says Ready"],"before":"open Twitch"}  puts steps in, without before at the end. "drop" with "step":"open OBS" takes one out, "delete" drops the routine
{"do":"habit","act":"keep","name":"stream mode"}  "remember what I just did as ..."; "last":3 for only that many
{"do":"habit","act":"watch","what":"the render is done","shows":"Finished","then":"upload it"}  "tell me when ...". what: said once it has happened. then: only what he asked for after it, his words. Current window, or "window":2. It needs one of these conditions, here shows:
"shows":"Finished" text appears | "gone":"Stop" text or button there now goes away (an AI app shows Stop while busy) | "id":5 that control changes | "changes":true the page does
"number":"Bitcoin","now":"149,200.15","above":150000 now: copied exactly from the window; or "below" | "still":20 seconds without new text, for terminals
"writes":"Sam" that person's next message in a chat or inbox. It is read out by itself, so no then. "each":true for all of them, only if he said every or whenever
"title":"text" | "closes":true | "ends":"blender" a program quits | "idle":"blender" it stays open but is done working | "file":"downloads" running downloads finish, or a full path stops growing
{"do":"habit","act":"unwatch","what":"render"}  without what: all
{"do":"habit","act":"schedule","request":"open my calendar","at":"09:00","days":"weekdays"}  days: daily, weekdays, weekends, ["mon","thu"]; none: once, "on":"2026-12-24" for a date. Or "in":20 or "every":30 (minutes). A plain reminder is a timer. {"do":"habit","act":"unschedule","what":"calendar"} drops one
{"do":"habit","act":"course","how":"resume"}  "carry on with that": the routine that stopped midway, if you are told of one below, goes on. how: also "skip" that step, "again" what failed, "over", "where", "pause", "forget"; "from" with "step":2, the first is 0
{"do":"habit","act":"list"}
After these, end with done and no expect.'''

    def __init__(self, host):
        self.host, self.path, self.alarm = host, Path(host.data) / "habits.json", Alarm()
        self.bell, self.rung, self.timers = getattr(host, "bell", lambda kind: None)("plan"), None, getattr(host, "timers", None)
        self.starter, self.woken, self.clock = scheduler.Tasks(host.data, "Start"), None, threading.Lock()       # woken: the schedules for which Windows starts this program. None: not looked yet, one may be left from before
        self.deaf = ""                                                          # what its scheduler last said against that
        self.lock, self.live, self.eyes, self.hooked, self.folders = threading.RLock(), {}, {}, {}, {}
        self.state = dict(routines={}, watchers=[], schedules=[], missed=[], late=[], next=1)
        self.names, self.recent, self.touched, self.turn, self.running, self.runs, self.closed = {}, [], False, 0, set(), 0, False
        self.going, self.slow = {}, set()       # what repeats and is on its way right now: [how often it came up again, was a question open then]; which of them were too slow for their own clock, as he was told
        self.unread = False                     # another program held the file at the start
        self.begun()
        self.load()
        if self.timers:
            self.timers.changed = self.show
        self.left = {x["id"]: x.pop("seen", None) for x in self.state["watchers"] if x["kind"] == "writes"}      # the lines of the chat when the app was closed
        if any(self.left.values()):
            self.save()                         # good for one start only: after a crash an older list would have him hear old messages
        self.returned = {x["id"]: "While I was closed:" for x in self.state["watchers"]}       # set before the app was last closed, or put back by "undo that", and not looked at yet
        self.wake, self.call = k.CreateEventW(None, False, False, None), EVENT(self.changed)
        self.since, self.seen, self.dark, self.zone = time.time(), time.time(), (0, 0), None        # when this began; when the waiting thread last came by; the last time that it did not, because the PC slept
        self.checking = False
        self.late = late.Late(host, lambda: not any(x["id"] in self.returned for x in self.state["watchers"]) and not self.checking, self.dealt)
        self.late.add([self.row(e["request"], e["at"], e["why"], next((x for x in self.state["schedules"] + self.state["watchers"] if x["id"] == e.get("id")), None), about=e.get("about", ""), entry=e) for e in self.state["late"]])
        self.thread = threading.Thread(target=self.loop, daemon=True, name="habits")
        self.thread.start()

    # ---- the file ----------------------------------------------------------
    def load(self):
        self.missing = ""                       # what he should know about it, see Server.prepare
        try:
            if (raw := bytes_of(self.path, 30)) is None:        # tries for a moment: a virus scanner looks at it just when the PC starts
                raise FileNotFoundError
            kept = json.loads(raw.decode("utf-8"))
            if isinstance(kept, dict) and not isinstance(kept.get("course", {}), dict):
                kept["course"] = {}             # only how far the last run got, and no reason to lose the rest
            if isinstance(kept, dict) and kept.get("course") and not course.fresh(kept["course"]):
                kept["course"] = {}             # nobody goes on with that any more, and it has his words in it
            if isinstance(kept, dict) and isinstance(all_ := kept.get("routines"), dict) and (bad := [n for n, r in all_.items() if not self.sound(r)]):
                self.path.with_name("habits.unreadable.json").write_bytes(raw)         # as it was, for him to repair
                self.host.log("habit", trouble=f"routines that cannot be read: {', '.join(bad)}"[:200])
                self.missing = f"{len(bad)} of your routines"
                kept["routines"] = {n: r for n, r in all_.items() if n not in bad}
            if odd := [k for k, v in self.state.items() if type(kept.get(k, v)) is not type(v)] if isinstance(kept, dict) else ["all of it"]:
                raise ValueError(f"not what belongs there: {', '.join(odd)}")
            self.state.update(kept)

            def whole(x):                       # also when it comes back: an interval or a day that nobody can count with stops all the others, see due
                try:
                    return isinstance(x["request"], str) and "id" in x and isinstance(x["next"], (int, float)) and bool(when.sound(dict(at=x["next"], what=x["request"], days=x.get("days"), every=x.get("every"), clock=x.get("at"))))
                except (OSError, ValueError, TypeError, LookupError, AttributeError, OverflowError, StopIteration):
                    return False
            if lame := [x for x in self.state["schedules"] if not whole(x)]:            # one row that he or a tool broke, and none of the others would ever run
                self.state["schedules"] = [x for x in self.state["schedules"] if whole(x)]
                self.host.log("habit", trouble=f"habits.json has {len(lame)} planned things that cannot be read; the file as it was is habits.unreadable.json")
                self.path.with_name("habits.unreadable.json").write_bytes(raw)
                self.missing += " and " * bool(self.missing) + f"{len(lame)} of your plans"
            if self.missing:
                self.missing += " could not be read and will not run. The file as it was is kept as habits.unreadable.json"
        except FileNotFoundError:
            pass
        except Trouble as e:                    # nothing is wrong with it: it stays where it is, and nothing goes over it
            self.unread = True
            self.host.log("habit", trouble=f"habits.json is held by another program: {e}"[:200])
            self.missing = "Another program holds the file with your routines, watches and plans, so none of them run until you start me again"
        except (OSError, ValueError, TypeError) as e:   # never write over something he may still want to repair
            self.host.log("habit", trouble=f"habits.json cannot be read: {e!r}"[:200])
            self.path.replace(self.path.with_name("habits.unreadable.json"))
            self.missing = "Your routines, watches and plans could not be read, so I start without them. The file is kept as habits.unreadable.json"
        self.names = {key(n): n for n in self.state["routines"]}

    @staticmethod
    def sound(r):
        return isinstance(r, dict) and isinstance(r.get("steps"), list) and bool(r["steps"]) and all(isinstance(x, str) for x in r["steps"]) and isinstance(r.get("taught", {}), dict)

    def save(self):
        for x in self.state["schedules"]:
            if x.get("at"):
                x["wall"] = dt.datetime.fromtimestamp(x["next"]).isoformat()       # nine o'clock stays nine o'clock in another time zone, see moved
        if self.unread:
            raise Trouble("the habits file could not be read when I started, so I keep nothing new until I am started again")
        keep(self.path, json.dumps(dict(self.state, course={} if self.state["course"].get("private") or self.state["course"].get("how") and not course.fresh(self.state["course"]) else self.state["course"], watchers=[x for x in self.state["watchers"] if not x.get("private")]), ensure_ascii=False, indent=1))       # what he waits for in a private window stands in no file
        self.names = {key(n): n for n in self.state["routines"]}

    def jot(self):
        """Like save, for what happens by itself: a full disk is no reason not to do what was promised."""
        try:
            self.save()
        except (OSError, Trouble) as e:
            self.host.log("habit", trouble=f"habits.json was not written: {e!r}"[:200])

    def swap(self, kind, new):
        """This is the list from now on, and it is in the file. If it does not get there he hears that it did not work, so then it must not go on in here either."""
        was, self.state[kind] = self.state[kind], new
        try:
            self.save()
        except (OSError, Trouble):
            self.state[kind] = was
            raise

    def put(self, kind, x):
        with self.lock:
            x["id"], self.state["next"] = self.state["next"], self.state["next"] + 1
            self.swap(kind, self.state[kind] + [x])

    def take(self, kind, gone, sure=False):
        """Off the list and out of the file. Gives what was really still there. sure: he asked for it, so he has to hear when the file still has it."""
        with self.lock:
            before = self.state[kind]
            had = [x for x in gone if x in before]
            if not had:
                return []
            self.state[kind] = [x for x in before if x not in had]
            if sure:
                # A restart between this save and late.drop must not offer a cancelled plan.
                offers = self.state.get("late")
                if offers:
                    ids = {x["id"] for x in had}
                    self.state["late"] = [e for e in offers if e.get("id") not in ids]
                try:
                    self.save()
                except (OSError, Trouble):
                    self.state[kind] = before
                    if offers:
                        self.state["late"] = offers
                    raise
            else:
                self.jot()                  # an expired watch stays expired even when the disk is full
        for r in [r for r in self.late.rows if any(r.get("id") == x["id"] for x in had)] if sure else []:      # and he is not asked about it any more either
            self.late.drop(r)
        return had

    def write(self, routines):
        """Routines by name, None for one that goes."""
        with self.lock:
            self.swap("routines", {n: r for n, r in {**self.state["routines"], **routines}.items() if r})

    def change(self, new):
        """The same when he asked for it: then "undo that" puts back what was there."""
        with self.lock:
            was = {n: self.state["routines"].get(n) for n in new}
            self.write(new)
        self.show()
        name = next(iter(new))

        def back():
            now = {n: self.state["routines"].get(n) for n in new}
            if now == was:
                raise undo.Gone(f"{cap(name)} is as it was already." if was[name] else f"The routine {name} is gone already.")
            if now != new:
                raise undo.Left(f"The routine {name} was changed since, so I left it.")
            stays = {x for r in was.values() if r for x in r["steps"]}
            for n, r in new.items():            # where steps would be lost he is asked, as for deleting. One that he just made longer only gets shorter again
                old, here = was[n] and was[n]["steps"], r and r["steps"]
                if here and not set(here) <= stays and not (old and set(old) <= set(here)) and not self.host.approve(f"Put {n} back to what it was" if old else f"Delete the routine {n}", "; ".join(old or here)):
                    raise PermissionError(n)
            self.write(was)
            self.show()
        undo.note(self.host, "habit", f"the routine {name}" if was[name] else f"The routine {name} {'has its old name again' if len(new) > 1 else 'is gone again'}.", back)

    def note(self, kind, items, came):
        """For "undo that": these were put on the list, or taken off it."""
        def off():
            ids = {x["id"] for x in items}
            if not (here := [x for x in self.state[kind] if x["id"] in ids]):
                raise undo.Gone("That is off the list already.")
            if any(x.get("days") or x.get("every") for x in here) and not self.host.approve(f"Take this off the schedule, {self.when(here[0])}", here[0]["request"]):
                raise PermissionError(kind)
            self.take(kind, here, True)

        def on():
            with self.lock:
                ids = {x["id"] for x in self.state[kind]}
                gone = [x for x in items if x["id"] not in ids]
                lost = [x for x in gone if x.get("next", time.time() + 1) <= time.time() and not (x.get("days") or x.get("every"))]
                if len(lost) == len(gone):
                    raise undo.Left("Its time is over by now, so it stays off.") if lost else undo.Gone("That is on the list already.")
                if kind == "watchers":
                    self.returned.update({x["id"]: "While I was not watching:" for x in gone})
                self.swap(kind, self.state[kind] + [dict(x, next=self.following(x, time.time())) if x.get("next", time.time() + 1) <= time.time() else x for x in gone if x not in lost])

        def back():
            off() if came else on()
            k.SetEvent(self.wake)
            self.show()
        what = short(items[0]["what" if kind == "watchers" else "request"], 60) if len(items) == 1 else f"all {len(items)}"
        said = (f"I stopped watching for {what}.", f"I am watching for {what} again.") if kind == "watchers" else (f"I took {what} off the schedule.", f"{cap(what)} is on the schedule again.")
        undo.note(self.host, "habit", said[not came], back)

    def listed(self):
        """Everything in plain words, for the panel."""
        with self.lock:
            s, note = self.state, lambda x: self.live.get(x["id"], {}).get("note")
            return dict(routines=[dict(name=n, steps=r["steps"]) for n, r in s["routines"].items()],
                        watchers=[dict(id=x["id"], text=cap(x["what"]), about=". ".join(filter(None, (short(x.get("where"), 60), cap(note(x) or ""), x.get("then") and "Then: " + x["then"])))) for x in s["watchers"]],
                        schedules=[dict(id=x["id"], text=x["request"], about=cap(self.when(x))) for x in s["schedules"]],
                        timers=[dict(id="timer " + self.timers.name(t), text=cap(t["what"]), about=cap(f"{self.timers.often(t)[2:] or 'Rings'}{'' if t.get('every') else ' at ' + clock(t['at'], not t.get('days'))}"), at=t["at"]) for t in sorted(self.timers.list, key=lambda t: t["at"])]
                        + [dict(id="paused " + self.timers.name(t), text=cap(t["what"]), about=f"Paused, {lasting(t['left'])} left") for t in self.timers.paused] if self.timers else [])

    def show(self):
        self.followed()
        self.host.push(t="habit", do="list", **self.listed())

    # ---- the host's side ---------------------------------------------------
    def clicked(self, d):
        """A button in the panel. That is him, so it needs no further yes."""
        if d.get("do") in ("run", "course"):
            try:
                self.begin(self.find(d.get("name"))) if d["do"] == "run" else self.pick_up(d.get("act"))
            except Trouble as e:
                self.host.push(t="habit", do="ran", name=d.get("name"), ok=False, text=cap(e) + ".")
        elif d.get("do") == "remove":
            if str(d.get("id")).startswith("timer ") and self.timers:
                self.timers.drop_many([t for t in self.timers.list if "timer " + self.timers.name(t) == d["id"]])
            elif str(d.get("id")).startswith("paused ") and self.timers:
                self.timers.drop_many([t for t in self.timers.paused if "paused " + self.timers.name(t) == d["id"]])
            elif d.get("id") is not None:
                for kind in ("watchers", "schedules"):
                    if self.take(kind, [x for x in self.state[kind] if x["id"] == d["id"]], sure=True):
                        break
                k.SetEvent(self.wake)
            elif d.get("name") in self.state["routines"]:
                self.write({d["name"]: None})
        self.show()

    def quick(self, text, window=None):
        return self.taking(text) or self.short(reflex.plain(text)) or self.about(text) or self.long(text)

    def short(self, text):
        said = re.sub(r"^(?:switch|shut) off (?=.*\b(?:alarm|timer|reminder)s?\b)", "turn off ", re.sub(r"^(?:turn|switch|shut) (.*\b(?:alarm|timer|reminder)s?) off$", r"turn off \1", key(text)))
        if self.timers and (m := AHEAD.fullmatch(said)):
            return dict(do="habit", act="timers", ahead=True, what=m["a"] or "")
        if WHAT.fullmatch(said):
            return dict(do="habit", act="list", aloud=True)
        if STOP_WATCHING.fullmatch(said):
            return dict(do="habit", act="unwatch", aloud=True) if self.state["watchers"] else None
        if m := STOP_ONE.fullmatch(said):
            bare = lambda text: {x.removesuffix("'s") for x in words.clean(text)} - words.SMALL - words.FILLER - {"message", "messages"}
            hit = [x for x in self.state["watchers"] if bare(m[1]) and bare(m[1]) <= bare(x["what"]) and words.same_numbers(m[1], x["what"])]
            return dict(do="habit", act="unwatch", id=hit[0]["id"], aloud=True) if len(hit) == 1 else None
        if self.timers and self.timers.all and (m := ALARMS.fullmatch(said) or OFF.fullmatch(said)):
            asks, alarm = m.re is ALARMS, m.re is ALARMS or m["kind"] == "alarm"
            if not asks and m["a"] and m["b"] and m["a"] != m["b"]:
                return None
            name = m["a"] or not asks and m["b"] or ""
            if not asks and m["kind"] == "timer" and name and not re.search(r"\btimers? at ", said):
                # A bare numeric label is not an hour, even if another timer rings then.
                if (number := when.timer_number(self.timers.all, name)):
                    mine = [t for t in self.timers.all if not t.get("kind") and t["what"] == number]
                    if len(mine) != 1 or m["s"]:
                        return None
                    return dict(do="habit", act="timers", ids=[self.timers.name(mine[0])], cancel=True, aloud=True)
            mine = [t for t in self.timers.all if (t.get("kind") == "alarm") == alarm and (asks or alarm or m["kind"] == "reminder" or not t.get("kind")) and (not name or when.called(t, name))]
            if not asks and m["all"] and m["kind"] == "reminder" and any(not t.get("kind") and not t["what"].startswith("to ") for t in mine):
                return None                     # "delete all reminders", and one of them may be the timer for the pasta
            if mine and (asks or m["all"] and m["s"] and not name or len(mine) == 1 and not m["s"]):
                return dict(do="habit", act="timers", ids=[self.timers.name(t) for t in mine], **({} if asks else {"cancel": True}), aloud=True)
        if self.timers and (step := self.changes(said)):
            return step
        if self.timers and self.timers.all and (m := LEFT.fullmatch(said) or DROP.fullmatch(said)):       # with none of ours running he means one on the screen
            if m["a"] and m["b"] and m["a"] != m["b"]:
                return None
            name = m["a"] or m["b"] or ""
            mine = [t for t in self.timers.all if when.matches_name(t, name)]
            if m.re is DROP:                    # "cancel the timer", and only the alarm is set: that one stays
                timer = bool(re.search(r"\btimer\b", said))
                mine = [t for t in mine if t.get("kind") != "alarm" and not (timer and not name and t.get("kind"))]
            if name and not mine and len(long := [t for t in self.timers.set_for(name) if t.get("kind") != "alarm"]) == 1:         # "the 10 minute timer"
                return dict(do="habit", act="timers", ids=[self.timers.name(long[0])], **({} if m.re is LEFT else {"cancel": True}), aloud=True)
            if m.re is LEFT:
                return dict(do="habit", act="timers", what=name) if mine else None
            return dict(do="habit", act="timers", cancel=mine[0]["what"], aloud=True) if len(mine) == 1 else None
        if not self.names:
            return None
        said = " ".join(x for x in said.split() if x not in ("um", "uh", "uhm", "er", "erm"))
        bare = re.sub(r"^(?:(?:hey|ok|okay|please|terp ?pilot|terp|can you|now|let's|lets|go ahead and) )+|(?: (?:please|now|for me))+$", "", said)
        started = re.sub(r"^(?:start|run|do|launch|activate|begin|trigger|execute|kick off|fire up|turn on|go into|get into|switch to|enter|hit)(?: up)? (?:the |my )?", "", bare)
        called = re.sub(r"^routine (?:called |named )?", "", started) if started != bare else re.sub(r"^(?:my|the) (?=\w+ \w)", "", bare)
        for want in dict.fromkeys((bare, started, started.removesuffix(" routine"), called)):
            name = self.known(want)
            if name and (want != bare or " " in want and " " in key(name)):          # "focus" alone may mean something else, "start focus" does not
                return None if self.blank(name) else dict(do="habit", act="run", name=name)
            m = re.fullmatch(r"(.+?) (?:for|on|about|with) (.+)", want)
            if m and (name := self.names.get(m[1])) and self.blank(name):
                if not self.state["routines"][name].get("taught"):
                    blanks = fields.names(self.steps(name))
                    if len(blanks) != 1 or blanks[0] in fields.MONEY:
                        continue                # about() separates several blanks and still has the decimal point, sign and currency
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
            if CLOSED.search(self.host.said or ""):
                out.append("The schedule step also works while you are closed, if he says so as he did now: it sees to that itself. Leave those words out of the request")
            if course.open(s["course"]) and not s["course"].get("private"):
                out.append(course.tell(s["course"], self.on_way()))
            if self.lesson.open():
                out.append("He is teaching you a routine step by step. Do each request as usual; it is noted by itself, so save nothing")
            missed = [t for at, t in s["missed"] if time.time() - at < 12 * 3600]
            if missed:
                out.append("Missed, not done: " + "; ".join(missed))
        return "\n".join(out)

    def told(self, step):
        act, name = step.get("act"), step.get("name")
        return dict(run=f"Starting {name}", once=f"Starting {name}", routine=f"Saved {name}", add=f"Added to {name}", drop=f"Changed {name}", delete=f"Deleted {name}", keep=f"Saved {name}", watch=f"Watching: {short(step.get('what'), 60)}. \"Stop watching\" ends it", timers="Your timers",
                    unwatch="Stopped watching", schedule=f"Scheduled: {short(step.get('request'), 60)}", unschedule="Took it off the schedule").get(act, "Your habits")

    def noted(self, request, result):
        """The host tells every finished request here, so "remember what I just did" has something to remember."""
        mine, self.touched = self.touched, False
        names = privacy.names.all()
        front = getattr(getattr(self.host, "desktop", None), "front", None)
        private = names is privacy.Names.UNREAD or bool(names and front and privacy.names.shut(front)) or sent.BOOK.here()
        if request not in self.errands and not self.remote():         # what a schedule or a watcher does is no step of a lesson, and no word of his. What a phone asks for is no step of one either
            self.lesson_noted(request, result, private)
        self.own = False
        if not mine and not self.running and not private and (result or {}).get("status") == "done" and not sent.BOOK.here() and not tutor.secret(request):
            text = tutor.one(request)           # joining lines can put a code beside its name
            if text != request and tutor.secret(text):
                return
            self.recent = [r for r in self.recent if time.time() - r[0] < 1800][-20:] + [(time.time(), text[:300], tutor.numbered(result.get("steps") or []))]

    def busy(self):
        return bool(self.running)

    def stop(self):
        self.turn += 1                  # a running routine ends here. What is being watched stays

    def close(self):
        self.closed = True
        self.late.close()
        k.SetEvent(self.wake)
        self.thread.join(3)
        with self.lock:
            chats = [x for x in self.state["watchers"] if x["kind"] == "writes" and self.live.get(x["id"], {}).get("lines")]
            for x in chats:
                x["seen"] = [zlib.crc32(y.encode()) for y in self.live[x["id"]]["lines"] if says(y)][-3000:]
            if chats:
                self.save()

    def serve(self, step, window=None):
        self.touched = True
        do = dict(run=self.run, routine=self.routine, add=self.routine, drop=self.drop, delete=self.delete, keep=self.keep, watch=self.watch, unwatch=self.unwatch,
                  schedule=self.schedule, course=self.picked, once=self.partly, long=self.longer, edit=self.edited, lesson=self.taught, unschedule=self.unschedule, list=self.tell_list, timers=self.clocks).get(str(step.get("act")))
        if not do:
            raise Trouble(f"{step.get('act')!r} is not something habits can do")
        return do(step, window)

    def his(self, kind, what, *texts):
        """He asked for this, in these words. If something in it is not from him, he is asked, with the exact text in front of him."""
        said, texts = key(self.host.said or ""), [t for t in texts if t]
        if not wanted(kind, self.host.said or ""):
            raise Trouble("he did not ask for this himself, so it was not done")
        now = getattr(self.host, "order", "") or self.host.said             # "tell me when the pasta is done" was about the pasta
        later = getattr(self.host, "by_phone", False) and texts and not (kind == "schedule" and self.only_words(texts[0]))         # what runs later runs as his own word, so a phone needs his yes for it. A reminder only rings
        if (later or not wanted(kind, now) or any(foreign(t, said) for t in texts) or what and kind == "watch" and only_told(now)) and not self.host.approve(what, "; ".join(texts)):
            raise Declined("he said no, so nothing was saved")

    # ---- routines ----------------------------------------------------------
    def steps(self, name):
        return self.state["routines"][name]["steps"]

    def blank(self, name):
        r = self.state["routines"][name]
        return bool(r.get("blanks")) if r.get("taught") else bool(fields.names(r["steps"]))

    def known(self, said):
        """The routine with this name, however the ears wrote it."""
        same = [said] if said in self.names else [n for n in self.names if said and squeezed(n) == squeezed(said)]
        return self.names[same[0]] if len(same) == 1 else None

    def find(self, name):
        want = key(name)
        if hit := self.known(want):
            return hit
        near = [n for n in self.names if misheard(want, n)]
        if len(near) != 1:
            raise Trouble(f"there is no routine called {short(name, 40)!r}" + (f"; there are: {', '.join(self.names.values())}" if self.names else ""))
        return self.names[near[0]]

    def store(self, name, steps, most=6, shown=None, instead=None, also={}):
        """shown: what teach.py saw him do, by the words of each step. A step added or taken out by voice leaves the others as they are. instead: the name it had until now. also: other routines that change with it, and go back with it; without them the ones that need it for the new name."""
        said = key(name)
        if not said or len(said.split()) > most or words.is_stop(said) or words.is_goodbye(said) or words.verdict(said) is not None:
            raise Trouble("that cannot be a name for a routine")
        if said not in self.names and (words.mode(said) in ("hush", "loud") or silent.wish(said, live=False) is not None):          # his voice switch comes before any routine
            raise Trouble(f"\u201c{short(name, 40)}\u201d already switches my voice off or on, so the routine would never start. Give it another name")
        if not 0 < len(steps) <= 25:
            raise Trouble("a routine needs between 1 and 25 steps")
        if any(key(x) in (said, "start " + said, "run " + said) for x in steps):
            raise Trouble("a routine cannot start itself")
        with self.lock:
            name = self.names.get(said, one(name))
            shown = shown or {k: v for k, v in self.state["routines"].get(name, {}).items() if k != "steps"}
            self.change({name: dict(shown, steps=steps) if set(steps) & set(shown.get("taught", ())) else dict(steps=steps), **(also or self.callers(None, name)), **({instead: None} if instead and instead != name else {})})
        return f"{name} is now: " + "; ".join(steps)

    def replaces(self, name, steps):
        old = self.state["routines"].get(self.names.get(key(name)), {}).get("steps")
        if old and old != steps and not self.host.approve(f"Replace {one(name)}", "; ".join(old)):
            raise Declined("he said no, so the old one stays")

    def routine(self, step, _):
        steps, name = step.get("steps"), one(step.get("name"))
        steps = [one(x, 300) for x in (steps if isinstance(steps, list) else [steps or step.get("step")]) if x and one(x)]
        if step["act"] == "add":
            name = self.find(name)
            old, at = self.steps(name), step.get("at")
            if step.get("before"):              # its words: a model miscounts
                at = old.index(self.which_step(name, step["before"]))
            self.his("routine", f"Add to {name}", *steps)
            at = at if isinstance(at, int) and 0 <= at < len(old) else len(old)
            return self.store(name, old[:at] + steps + old[at:])
        self.his("routine", f"Save {name}", name, *steps)
        self.replaces(name, steps)
        return self.store(name, steps)

    def drop(self, step, _):
        name = self.find(step.get("name"))
        self.his("routine", f"Change {name}")
        old, hit = self.steps(name), self.which_step(name, step.get("step"))
        if len(old) == 1:
            raise Trouble("that is its only step; delete the routine instead")
        if self.remote() and not self.host.approve(f"Take this out of {name}", hit):
            raise Declined("he said no, so it stays as it is")
        return self.store(name, [x for x in old if x is not hit])

    def which_step(self, name, words_):
        old, want = self.steps(name), flat(words_ or "")
        hit = [x for x in old if flat(x) == want] or [x for x in old if want and want in flat(x)]
        if len(hit) != 1:
            raise Trouble(f"I could not tell which step; {name} is: {'; '.join(old)}")
        return hit[0]

    def delete(self, step, _):
        name = self.find(step.get("name"))
        self.his("routine", "")
        if not self.host.approve(f"Delete the routine {name}", "; ".join(self.steps(name))):
            raise Declined("he wants to keep it")
        self.change({name: None})

    def keep(self, step, _):
        """What he did last, up to the last long pause, becomes a routine."""
        name = one(step.get("name"))
        self.his("routine", f"Save {name}", *([] if self.remote() else [name]))
        got, last = [], time.time()
        for at, text, counted in reversed(self.recent):
            if last - at > 300:
                break
            if counted:                         # "click 14": next time 14 can be another button
                raise Trouble("some of it was done by numbers, and next time a number can be on something else. Do it again with the names of the buttons, then I can keep it")
            got, last = [text] + got, at
        got = [x for n, x in enumerate(got) if not n or key(x) != key(got[n - 1])][-int(step.get("last") or 25):]
        if not got:
            raise Trouble("there is nothing recent to remember")
        if self.remote() and not self.host.approve(f"Save {name}", "; ".join(got)):         # only now it is known what it would be
            raise Declined("he said no, so nothing was saved")
        self.replaces(name, got)
        return self.store(name, got)

    def run(self, step, _, only=None):
        name, what = self.find(step.get("name")), step.get("with")
        what = what if isinstance(what, dict) else one(what, 200)
        text = "; ".join(map(str, what.values())) if isinstance(what, dict) else what
        # A page can say "run pay the rent" as well. What he said about it before is no order; "clean up" is all small words, so there the name itself has to be in it
        said = getattr(self.host, "order", None) or self.host.said or ""
        if only is None and (any(k in step for k in ("only", "steps")) or once.limited(key(said), name, self.blank(name))):
            raise Trouble("Which steps should I run? I did not start the whole routine.")
        # A planner can also lose a sign. The word comparison below sees both -.50 and 50 as 50.
        amounts = {k: v for k, v in fields.given(self.steps(name), what).items() if k in fields.MONEY}
        heard = amounts and fields.heard(key(said), name, self.steps(name), said) or {}
        changed = any(heard.get(k) != v for k, v in amounts.items())
        named = bool(foreign(name, "")) or f" {key(name)} " in f" {key(said)} "
        if (changed or foreign(f"{name} {text}", said) or not named) and not self.host.approve(f"Start {name}{': ' * bool(text)}{text}", self.preview(name, what)):
            raise Declined("he said no")
        self.begin(name, what, only)

    def preview(self, name, what):
        return self.steps(name) if self.state["routines"][name].get("taught") else fields.fill(self.steps(name), what, rest="...")

    # runs.py asks for these, it knows nothing of windows
    def front(self):
        window = self.host.desktop.current() if self.host.desktop else None
        return window.at["window_id"] if window is not None else None

    def standing(self):
        """Only unambiguous, live handles. A cached row can outlast a dialog."""
        try:
            rows = self.host.desktop.windows(age=0) if self.host.desktop else []
            count = collections.Counter(x["window_id"] for x in rows)
            return {h for x in rows if count[h := x["window_id"]] == 1 and x["pid"] == owner(h)}
        except (OSError, RuntimeError, Trouble, Stop):
            return set()

    @staticmethod
    def window_identity(hwnd):
        """Titles change during Save As. The process, UI thread and owner must not."""
        pid = w.DWORD()
        thread = u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
        if thread and pid.value and (start := born(pid.value)) and (kind := native.kind(hwnd)):
            return pid.value, start, thread, kind, native.home(hwnd)

    @staticmethod
    def can_return(child, owner):
        return not u.IsWindow(child) and bool(u.IsWindowEnabled(w.HWND(owner)))

    @staticmethod
    def kin(hwnd, other):
        """Does this window belong to the other one, as a dialog does? A second window of the same program does not: he may have opened that himself."""
        for _ in range(9):
            if not (hwnd := native.home(hwnd)) or hwnd == other:
                break
        return bool(hwnd) and hwnd == other

    def shown(self, hwnd=None):
        """All the text of the window in front, or of that one."""
        if not (hwnd := hwnd or self.front()):
            raise Trouble("there is no window in front")
        if not u.IsWindow(hwnd):
            raise Trouble("the window was closed")
        return Eye(hwnd).read().text

    @staticmethod
    def programs():
        return {name for _, _, name in programs()}

    def tell_list(self, step, _):
        got = self.listed()
        some = lambda xs, kind, many: f"{len(xs)} {many if len(xs) > 1 else kind}: " + "; ".join(xs[:8]) if xs else ""
        text = ". ".join(filter(None, (some([x["what"] + (f", in {short(x['where'], 40)}" if x.get("where") else "") for x in self.state["watchers"]], "thing I'm watching for", "things I'm watching for"),
                                       self.state["watchers"] and 'Say "stop watching" to end that' + (", or which one" if len(self.state["watchers"]) > 1 else ""),
                                       self.timers and self.timers.all and self.timers.said().rstrip("."),
                                       some([f"{short(x['text'], 60)}, {x['about']}" for x in got["schedules"]], "thing scheduled", "things scheduled"),
                                       some([x["name"] for x in got["routines"]], "routine", "routines")))) or "Nothing right now: no watchers, schedules or routines"
        self.show()
        return text

    def clocks(self, step, _):
        """The timers, for the short questions and commands that need no model."""
        if step.get("ahead"):
            name, now = set(key(step.get("what") or "").split()), time.time()
            mine = [t for t in self.timers.list if (t.get("kind") == "reminder" or not t.get("kind") and t["what"].startswith("to ")) and name <= set(key(t["what"]).split())]
            mine = [t if t["at"] > now else dict(t, at=when.following(t, now)) for t in mine if t["at"] > now or when.often(t)]       # just after waking, the list may still be catching up
            if len({t["what"] for t in mine}) > 1:
                return "Which reminder do you mean?"
            times = sorted(at for t in mine for at in when.ahead(t, 3))[:3]
            if not times:
                return "I have no such reminder coming up."
            days, hours = [f"{time.strftime('%A %B', time.localtime(at))} {time.localtime(at).tm_mday}" for at in times], [clock(at, False) for at in times]
            both = lambda x: " and ".join(filter(None, (", ".join(x[:-1]), x[-1])))
            return "It rings on " + (f"{both(days)} at {hours[0]}" if len(set(hours)) == 1 else both([f"{d} at {h}" for d, h in zip(days, hours)])) + "."
        if step.get("change"):
            return self.alter(step)
        if step.get("ids"):
            mine = [t for t in self.timers.all if self.timers.name(t) in step["ids"]]
            if not step.get("cancel"):
                return self.timers.said(mine)
            check_reminders(self.host.said, mine)
            if (back := [t for t in mine if when.often(t)]) and not self.host.approve("Take this off the schedule" + (f", {when.at_times(mine[0])}" if len(mine) == 1 else ""), "; ".join(t["what"] + (f", {when.at_times(t)}" if when.often(t) else "") for t in mine)):
                raise Declined("he wants to keep it" if len(back) == 1 else "he wants to keep them")
            mine = self.timers.drop_many(mine)
            if not mine:
                raise Trouble("it has rung already")
            undo.note(self.host, "timer", "what I cancelled", lambda: [self.timers.again(t) for t in mine] and None)
            name = lambda t: f"{'' if t['what'] == 'Alarm' else t['what'] + ' '}alarm for {clock(t['at'], not when.often(t))}{self.timers.often(t)}" if t.get("kind") == "alarm" else f"reminder {t['what']}" if t.get("kind") or t["what"].startswith("to ") else "timer" if t["what"] == "Timer" else f"{t['what']} timer"
            return f"Okay, I cancelled {'the ' + name(mine[0]) if len(mine) == 1 else 'all ' + str(len(mine)) + ' of them'}."
        if step.get("cancel"):
            old = self.timers.cancel(step["cancel"], lambda t: self.host.approve(f"Take this off the schedule, {when.at_times(t)}", t["what"]),
                                     order=self.host.said)
            undo.note(self.host, "timer", f"the timer {old['what']}", lambda: self.timers.again(old) and None)
            what = old["what"]
            return "Okay, I cancelled the " + ("timer." if what == "Timer" else f"reminder {what}." if what.startswith("to ") else f"{what} timer.")
        return self.timers.said([t for t in self.timers.all if when.matches_name(t, str(step.get("what") or ""))])

    def changes(self, said):
        """"Five more minutes on the pasta", "pause the timer", if there is one that he can mean."""
        if not self.timers.all or not (c := when.change(said)) or THERE.search(key(getattr(self.host, "asked", ""))):
            return None
        fit = when.which(self.timers.all, c["name"], {"pause": False, "on": True}.get(c["act"]))        # "pause the timer" with one that runs and one that stands: the first
        ids = [self.timers.name(t) for t in fit]
        if not c["name"] and not re.search(r"\btimers?\b", said):
            # "Cut ten seconds off" can be about a video, even while a timer runs.
            if not any(self.timers.mentioned.get(i, 0) > time.monotonic() for i in ids):
                return None
        return privacy.Sure(do="habit", act="timers", change=c["act"], seconds=c.get("seconds", 0), ids=ids, every=c.get("every", False), aloud=True, more=True) if fit else None

    def alter(self, step):
        """More or less time, pause, go on. Only by his own words, see changes(): no model writes this. Said back with the new time, once Windows' own list is read again."""
        if not isinstance(step, privacy.Sure):
            raise Trouble("a timer can only be cancelled and set again this way")
        act, by, timers = step["change"], step["seconds"], self.timers
        rows = [t for t in timers.all if timers.name(t) in step["ids"]]
        if not rows:
            raise Trouble("it has rung already")
        if len(rows) < len(step["ids"]) and not step["every"]:
            raise Trouble("one of them has rung meanwhile, so I changed nothing")        # the one that is left need not be the one he meant
        named = lambda t: "the timer" if t["what"] == "Timer" else f"the reminder {when.yours(t['what'])}" if t["what"].startswith("to ") else f"the {t['what']} timer"
        if len(rows) > 1 and not step["every"]:
            timers.mention(rows)               # the clarification names these timers for the next request
            rows.sort(key=lambda t: t.get("left") or t["at"] - time.time())
            one = rows[0]["what"].removeprefix("to ") if rows[0]["what"] != rows[1]["what"] else "first" if rows[0]["what"] == "Timer" else "first " + rows[0]["what"].removeprefix("to ")
            like = {"more": f"add {lasting(by)} to", "less": f"take {lasting(by)} off", "pause": "pause", "on": "carry on with"}[act]
            return f"I changed nothing, because {len(rows)} timers fit: " + "; ".join(f"{t['what']}, {'paused with ' if 'left' in t else ''}{lasting(t.get('left') or t['at'] - time.time())} left" for t in rows) + f'. Say which one, such as "{like} the {one} timer"'
        out, done = [], []
        for t in rows:
            now, new = time.time(), None
            left = t["left"] if "left" in t else t["at"] - now
            if act in ("more", "less"):
                left += by if act == "more" else -by
                if left < 1:
                    out.append(f"{cap(named(t))} has only {lasting(left + by)} left, so I left it as it is")
                    continue
                if left > 30 * 86400:
                    raise Trouble("that is not a time I can set")
                new = dict(t, left=left) if "left" in t else dict(t, at=now + left)
            elif ("left" in t) == (act == "pause"):
                out.append(f"{cap(named(t))} {'is paused already, with ' + lasting(left) + ' left' if act == 'pause' else 'is not paused. It rings in ' + lasting(left)}")
                continue
            else:
                new = dict(t, left=left) if act == "pause" else dict({k: v for k, v in t.items() if k != "left"}, at=now + left)
            try:
                new = left > 0 and timers.swap(t, new)
            except Trouble as e:
                if not done:
                    raise
                out.append(f"{cap(named(t))} is as it was, because {str(e).removesuffix(', so I changed nothing')}")
                continue
            if not new:
                out.append(f"{cap(named(t))} has rung already")
                continue
            done.append((t, new))
            out.append(f"{cap(named(t))} is {'still ' * (act != 'pause')}paused, with {lasting(left)} left" if "left" in new else f"{cap(named(t))} {'goes on and ' * (act == 'on')}{'now ' * (act != 'on')}rings in {lasting(left)}, at {clock(new['at'])}")
        late = not all(timers.taken(t, new) for t, new in done)
        if done:
            timers.mention([new for _, new in done])
            undo.note(self.host, "timer", " ".join(f"{cap(named(t))} {'is as it was' if act in ('more', 'less') else 'goes on' if act == 'pause' else 'is paused again'}." for t, _ in done), lambda: self.unalter(done))
        return ("Okay. " if done else "") + ". ".join(out) + (". " + UNSURE if late else "")

    def unalter(self, done):
        """"Undo that": the time it had before, or it runs or stands again from where it is now."""
        late, over = False, []
        for old, new in done:
            now = time.time()
            if ("left" in old) == ("left" in new):
                back = old
                if "left" not in old and old["at"] <= now + 1:
                    over.append("The time it had before is over by now, so it keeps the new one.")
                    continue
            else:
                back = dict({k: v for k, v in old.items() if k != "left"}, at=now + new["left"]) if "left" in new else dict(old, left=max(.1, new["at"] - now))
            if not (back := self.timers.swap(new, back)):
                over.append(f"{cap(old['what'].removeprefix('to '))}: it has rung since, or was changed again.")
                continue
            late = not self.timers.taken(new, back) or late
        if len(over) == len(done):
            raise undo.Gone(over[0])
        if over:
            raise undo.Left(" ".join(over + ["The rest is as it was."] + [UNSURE + "."] * late))      # not "all of them go on again"
        return [UNSURE + "."] if late else None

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
    def hour(x):
        """The time of day he said for it. When the clocks go forward the next one may be at 3:30, but every day is still 2:30."""
        at = x.get("days") and when.on_clock(x.get("at"))
        return dt.time(*map(int, at.split(":"))) if at else dt.datetime.fromtimestamp(x["next"]).time()

    @staticmethod
    def when(x):
        t, at = time.localtime(x["next"]), Habits.hour(x)
        clock = (at.strftime("%I:%M %p").lstrip("0") if tongue.code == "en" else f"{at.hour}:{at.minute:02}") + ", also when I am closed" * bool(x.get("wakes"))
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
        if m := VAGUE.search(ask):
            raise Trouble(f"{m[0]!r} will mean nothing by then. Schedule it again with the names or addresses of what he means, as the windows and tabs show them")
        if step.get("every") or step.get("in") is not None:
            minutes = float(step.get("every") or step["in"])
            if not 0 < minutes <= 60 * 24 * 60 or step.get("every") and minutes < 1:
                raise Trouble("that is not a time I can set")
            x.update(next=now + 60 * minutes, **(dict(every=minutes) if step.get("every") else {}))
        else:
            x["at"] = when.on_clock(step.get("at"))
            if not x["at"]:
                raise Trouble("it needs a time, such as 09:00")
            if days:
                x["days"] = when.week(days)
                if not x["days"]:
                    raise Trouble("it needs days, such as weekdays or mon")
            try:
                day = dt.datetime.fromisoformat(f"{step.get('on') or dt.datetime.fromtimestamp(now).date()}T{x['at']}")
                if step.get("on") and days and day.weekday() not in x["days"]:
                    raise Trouble("that date is not one of the chosen days")
                x["next"] = day.timestamp() if step.get("on") else self.following(x, now)
                if day.timestamp() <= now < (again := day.replace(fold=1).timestamp()) and day.weekday() in x.get("days", SPANS["daily"]):
                    x["next"] = again           # the night the clocks go back has this time twice, and only the first one is over, see when.row
            except ValueError:
                raise Trouble("that is not a date")
            if x["next"] <= now:
                raise Trouble("that time is already over")
        self.his("schedule", f"{cap(self.when(x))}, do this", ask)
        if what := self.only_words(ask):
            what, had = dict(step, **{"for": what}), self.timers.list
            new = self.timers.add(60 * float(step["in"]), what["for"], "reminder") if step.get("in") is not None and not step.get("every") else self.timers.set(what)
            undo.rings(self.host, self.timers, had, new, f"Cancelled: {when.told(new)}.")
            return f"Okay, {when.told(new)}."
        closed, base = bool(CLOSED.search(self.host.said or "")), lambda y: self.when(dict(y, wakes=False))
        old = [y for y in self.state["schedules"] if key(y["request"]) == key(ask) and base(y) == base(x)]
        if any(y.get("wakes") or not closed for y in old):
            raise Trouble("that is already scheduled")
        if closed:
            if step.get("every"):
                raise Trouble("while I am closed Windows can start me at a time of day only, such as every day at 09:00")
            if not self.host.approve(f"Let Windows start TerpPilot by itself {self.when(x)}, if it is closed then", ask):
                raise No("he does not want that, so nothing is scheduled")
            x["wakes"] = True
            self.put("schedules", x)
            try:
                self.wakers()
                if str(x["id"]) not in self.starter.list():
                    raise OSError("Windows' scheduler did not keep it")
            except OSError as e:
                self.take("schedules", [x])
                raise Trouble(f"{e}, so nothing is scheduled")
            self.take("schedules", old)         # until now it was only done while this app is open
        else:
            self.put("schedules", x)
        self.note("schedules", [x], True)
        k.SetEvent(self.wake)
        self.show()
        if x.get("wakes"):
            return f"Scheduled {self.when(x)}. Windows starts me two minutes before, if the PC is on and you are signed in."
        return f"Scheduled {self.when(x)}, while this app is open" + ("; if it is closed then, Windows tells you." if self.bell else ".")

    def only_words(self, ask):
        """What a request reminds him of, if it wants nothing else. Such a one rings, and no brain is asked."""
        m = self.timers and REMINDS.fullmatch(ask)
        return m and not reflex.JOINED.search(m[2].casefold()) and ("to " if m[1].casefold() == "to" else "") + m[2]

    @staticmethod
    def pick(items, field, step, what):
        """The one he means, by number or by his words."""
        want = step.get("what")
        hit = [x for x in items if x["id"] == step.get("id")] or [x for x in items if want and flat(want) in flat(x[field])] or ([] if want else items)
        if not hit:
            need = set(words.clean(str(want))) - words.SMALL
            shared = lambda x: len(need & set(words.clean(x[field])))
            best = len(need) if re.search(r"\d", str(want)) else max(map(shared, items), default=0)
            hit = [x for x in items if best and shared(x) == best]
        hit = [x for x in hit if words.same_numbers(want, x[field])]
        if len(hit) != 1:
            raise Trouble(f"I could not tell which one; there are: {'; '.join(short(x[field], 60) for x in items)}" if items else f"nothing is {what}")
        return hit[0]

    def unschedule(self, step, _):
        self.his("schedule", "")
        x = self.pick(self.state["schedules"], "request", step, "scheduled")
        if (x.get("days") or x.get("every")) and not self.host.approve(f"Take this off the schedule, {self.when(x)}", x["request"]):
            raise Declined("he wants to keep it")
        self.note("schedules", self.take("schedules", [x], True), False)
        k.SetEvent(self.wake)                   # so that it is off Windows' list at once
        self.show()

    def moved(self):
        """He is in another time zone, or was when this was written down. What was planned for nine is for nine o'clock there."""
        if (zone := late.zone()) == self.zone:
            return
        begun, self.zone = self.zone, zone
        late.follow_zone()
        with self.lock:
            off = [(x, at) for x in self.state["schedules"] if x.get("wall") and dt.datetime.fromtimestamp(x["next"]) != (at := dt.datetime.fromisoformat(x["wall"])) and at.timestamp() != x["next"]]
            for x, at in off:
                x["next"] = at.timestamp()
            if off:
                self.jot()
        if self.timers:
            self.timers.moved()
        if off:
            self.since = 0 if begun else self.since      # what is over there by now was not missed because this program was closed
            self.host.log("habit", zone=zone[0], moved=len(off))
            self.show()

    def slept(self):
        """This thread comes by every half minute, unless the PC sleeps. Asked again right before what is due is looked at: it can fall asleep in between as well."""
        now = time.time()
        if now - self.seen > 60:
            self.dark = self.seen, now
            for info in list(self.live.values()):       # what is watched slept as well: that was no quiet, so it is counted from now on
                info.update({n: time.monotonic() for n in ("changed", "since") if n in info})
        self.seen = now

    def due(self):
        """Run what is due now. What was due while this program was closed or the PC slept goes to late.py, which asks him once about all of it."""
        self.slept()
        now, behind, run = self.seen, [], []
        with self.lock:
            came = sorted((x for x in self.state["schedules"] if x["next"] <= now), key=lambda x: x["next"])
            if not came:
                return
            for x in came:
                at = x["next"] = when.catch_up(dict(at=x["next"], days=x.get("days"), every=x.get("every"), clock=x.get("at")), now)[0]      # the last time that has gone by
                if now - at <= GRACE:
                    if self.only_words(x["request"]) or self.starts(x):
                        run.append((x, at))
                elif not soon_again(x):
                    behind.append(self.row(x["request"], at, "closed" if at < self.since else "asleep" if self.dark[0] <= at <= self.dark[1] else "behind", x, about=self.when(x)))
                if x.get("days") or x.get("every"):
                    x["next"] = self.following(x, now)
                else:
                    self.state["schedules"].remove(x)
            self.jot()                                  # first, so a crash can never make it run twice
        for x, at in run:
            if what := self.only_words(x["request"]):       # one from before reminders came back by themselves
                self.timers.again(dict(at=now, what=what, kind="reminder"))
                continue
            self.host.push(t="habit", do="fired", text=x["request"])
            self.host.log("habit", schedule=x["request"])
            threading.Thread(target=self.hand_in, args=(x["request"], None, x, at), daemon=True).start()
            time.sleep(.02)                     # two for the same time get in line in their order
        if behind:
            self.late.add(behind)
        self.show()

    def row(self, ask, at, why, x=None, window=None, so=None, about="", entry=None):
        """What late.py has to know about one that is not done yet. It is in the file as well until he has answered: he may close this program or the PC before."""
        again, text = bool(x and (x.get("days") or x.get("every") or x.get("each"))), short(ask) + (f", {about}" if about else "")
        entry = entry or dict(request=ask, at=at, why=why, about=about, **(dict(id=x["id"]) if x else {}))
        with self.lock:
            if window is None and entry not in self.state["late"]:       # a window is only good for one run
                self.state["late"] = (self.state["late"] + [entry])[-20:]
            if not (x or {}).get("private"):        # that list is in the file
                self.state["missed"] = ([m for m in self.state["missed"] if m[1] != text] + [[time.time(), text]])[-5:]
            self.jot()

        def do():
            if not again or self.starts(x):
                self.hand_in(ask, window, x if again else None, time.time(), so)
        return dict(ask=ask, at=at, why=why, id=x["id"] if x else None, when=f", {about}" if about else "", harmless=self.harmless(ask), so=so, do=do, entry=entry)

    def harmless(self, ask):
        r = self.state["routines"].get(self.names.get(key(ask)))
        return all(map(late.harmless, r["steps"])) if r else late.harmless(ask)

    def dealt(self, rows, known=True):
        """These are answered, or he has been told. known: and they need not be offered any more."""
        with self.lock:
            self.state["late"] = [e for e in self.state["late"] if not any(e is r["entry"] for r in rows)]
            if known:
                self.state["missed"] = [m for m in self.state["missed"] if not any(m[1] == short(r["ask"]) + r["when"] for r in rows)]
            self.jot()

    def tell_windows(self):
        """What is planned is on Windows' list too, in case this program is closed by then. Only the words: Windows does not do it."""
        if not self.bell or self.unread:        # what stands there is from the file that nobody could read
            return
        with self.lock:
            rows = {f"{x['id']}-{int(x['next'])}"[-16:]: (x["next"] + GRACE + 5, short(x["request"], 100), f"Planned for {clock(x['next'])}. TerpPilot was not running, so it was not done.", False)
                    for x in self.state["schedules"]}
        if (rows, silent.on) != self.rung:
            self.bell.keep(rows)
            self.rung = rows, silent.on

    def wakers(self):
        """The same for those he wants done although this program is closed: each is a task that starts it (scheduler.py). Then it does what is planned as always."""
        if self.unread:                         # nobody knows which of them he still wants, so none is taken off
            return
        with self.clock:                        # a new one is put there while the thread looks as well
            with self.lock:
                want = {str(x["id"]): x for x in self.state["schedules"] if x.get("wakes")}
            if want.keys() == self.woken:
                return
            there = set(self.starter.list())
            for i in there - want.keys():
                self.starter.drop(i)
            for i in want.keys() - there:           # one that is there stays as it is: he may have switched it off in Windows
                at, days = dt.datetime.combine(dt.datetime.fromtimestamp(want[i]["next"]), self.hour(want[i])), want[i].get("days")      # a time that is left out when the clocks go forward: Windows starts it right after the gap
                first = at - EARLY
                if not days:
                    # One-off leads are elapsed minutes. The local clock can jump
                    # across the lead or display the same minute twice.
                    lead = want[i]["next"] - EARLY.total_seconds()
                    first = dt.datetime.fromtimestamp(lead)
                    if first.replace(fold=0).timestamp() != first.replace(fold=1).timestamp():
                        first = dt.datetime.fromtimestamp(lead, dt.timezone.utc)
                days = days and [(d - (first.date() < at.date())) % 7 for d in days]           # just after midnight: Windows starts it the evening before
                self.starter.put(i, scheduler.xml([scheduler.quiet(), str(Path(scheduler.__file__).resolve()), "wake"], "Starts TerpPilot for something you planned. To end it, take that off TerpPilot's schedule.", days, first, late=False))
            self.woken = set(want)

    def starts(self, x):
        """What repeats is on its way once at a time. Gives whether this may be it; if not, it is counted."""
        if not (x.get("every") or x.get("days") or x.get("each")):
            return True
        with self.lock:
            at = self.going.get(x["id"])
            if at:
                at[:] = at[0] + 1, at[1] or getattr(self.host, "waiting", False)
            else:
                self.going[x["id"]] = [0, False]
            return not at

    def hand_in(self, ask, window=None, x=None, due=None, so=None):
        """x: the schedule or the lasting watcher it comes from, once starts(x) said yes. If he takes that off the list before its turn has come, it does not run any more.
        due: when it was wanted. If its turn comes much later he hears that, and is asked first if it does more than show him something. so: False if what set it off is not so any more."""
        again, listed = x and x["id"] in self.going, lambda: any(y is x for kind in ("schedules", "watchers") for y in self.state[kind])
        due, held = due or time.time(), []

        def still():
            """Its turn has come, on the work thread."""
            waited = time.time() - due
            if again and not listed():
                return False
            if so and window is None and waited > STILL_SO and so() is False:
                held.append("over")
            elif waited <= late.SOON or again and soon_again(x):
                pass
            elif not (self.harmless(ask) and waited <= late.STALE):
                held.append("late")
            else:
                threading.Thread(target=news, args=(self.host, f"This was for {clock(due)}{'' if window else ', I do it now'}: {late.cut(ask)}.",), daemon=True).start()
            return not held
        self.errands.append(ask)
        try:
            r = self.host.do(ask, still=still, **(dict(window=window) if window else {})) or {}
        except Exception as e:
            self.host.log("habit", trouble=repr(e)[:200])
            r = {}
        finally:
            self.errands.remove(ask)
        if held == ["over"]:
            self.late.add(news=[f"That was a while ago and is not so any more, so I did not {short(ask)}. Say so if you still want it."])
        with self.lock:
            n, asked = self.going.pop(x["id"]) if again else (0, False)
            new = again and x["id"] not in self.slow
        if (held == ["late"] or r.get("missed")) and (not again or listed()):       # otherwise what came of it was told already, or he does not want it any more
            self.late.add([self.row(ask, due, "behind", x, window, so)])
        if not n or not listed() or self.closed or held or r.get("status") == "stopped":        # he said stop: that goes for the rest too
            return
        self.host.log("habit", left_out=n)
        if x.get("each"):                       # something new happened meanwhile. Once more is enough for all of it
            return self.starts(x) and threading.Thread(target=self.hand_in, args=(ask, window, x), daemon=True).start()
        if asked or new and not r.get("missed"):
            asked or self.slow.add(x["id"])     # he hears once that it is slower than its clock, not every time
            self.report("missed", f"{cap(short(ask))}: that came up {'once' if n == 1 else f'{n} times'} more while {'I waited for your answer' if asked else 'I was still busy with it'}, so I left {'that' if n == 1 else 'those'} out.")

    def report(self, do, text, then=None, window=None, quoted=None, by=None, inbox=False, so=None, secret=False, watch=None, **more):
        """Tell him, and only then hand in what he wanted done after it, for the window it happened in. Not on the waiting thread: the voice may take its time.
        quoted: somebody else's words. They are read out as they stand, and this part's line in the log gets this instead. by: the watcher, if it stays. inbox: they are from his notifications, which are in no log at all. secret: it happened in a private window of a browser."""
        if quoted and (why := veil.why(self.host)):            # what others write to him is not for whoever sees his screen
            text, inbox = f"Somebody you wait for wrote. I do not read it out while {why}.", False
        if watch and not watch():
            return
        self.host.push(t="habit", do=do, text=text, then=then, **more)
        self.host.log("habit", **{do: quoted or (sent.SHUT if secret else text)})
        due = time.time()

        def tell():
            if watch and not watch():
                return
            if not (quoted and inbox):
                news(self.host, text, bool(quoted))
            elif not held(self.host, text, "secret", still=watch):
                try:
                    self.host.inbox.tell(text, [], still=watch)
                except Trouble:                 # he stopped it or excluded the sender while a question was open
                    return
            if then and (not by or self.starts(by)):
                self.hand_in(then, window, by, due, so)
        threading.Thread(target=tell, daemon=True).start()

    # ---- watchers: setting one ---------------------------------------------
    def watch(self, step, window):
        kinds = [x for x in KINDS if step.get(x) not in (None, False, "")]
        if len(kinds) != 1:
            raise Trouble("a watcher needs exactly one condition")
        kind, what, then, info = kinds[0], short(step.get("what") or "that", 120), one(step.get("then")), {}
        if kind == "writes" and READ.fullmatch(then):
            then = ""                           # it is read out anyway
        self.his("watch", f"When {what}, do this" if then else f"Tell you when {what}", then)
        if len(self.state["watchers"]) >= 40:
            raise Trouble("I am already watching 40 things")
        x, note = dict(id=0, what=what, kind=kind, since=round(time.time(), 1), **(dict(then=then) if then else {})), None
        if kind == "file":
            self.set_file(x, str(step["file"]), info)
        elif kind == "ends":
            note = self.set_process(x, str(step["ends"]))
        elif kind == "idle":
            note = self.set_process(x, str(step["idle"]))
            before, start = self.worked(x), time.monotonic()
            time.sleep(.6)
            if self.used(before, self.worked(x)) / (time.monotonic() - start) < .1:
                raise Trouble(f"{x['where']} is not busy now. If that means it is done, tell him so; else watch for something the window shows")
        else:
            window = self.host.desktop.view(step["window"]) if step.get("window") is not None else window
            try:
                if window is None:
                    raise Trouble("there is no window to watch")
                info = self.set_window(x, step, window)
            except Trouble:
                if kind != "writes" or not self.inbox() or re.fullmatch(r"(?i)(?:any|some|every)(?:one|body)|people|him|her|them|he|she|they", one(step["writes"], 60)):
                    raise
                x.pop("on", None)               # that person is in no window here, so it goes by what Windows notifies him of
                x.update(who=one(step["writes"], 60), where="your notifications", **(dict(each=True) if step.get("each") else {}))
                note = "I go by your notifications for that, so it has to be somebody who shows up there."
            if "tab" in x.get("on", ()) and kind not in ("title", "closes"):
                note = "I can only read that page while its tab is showing" + (", but its title shows the number too, so that keeps working." if x.get("title") else ".")
        with self.lock:
            self.live[self.state["next"]] = info
            self.put("watchers", x)
        self.note("watchers", [x], True)
        k.SetEvent(self.wake)
        self.show()
        return note and f"{self.told(step)}. {note}"        # he gets to see this as it stands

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
        x.update(dict(private=True) if sent.BOOK.shut(hwnd) else {})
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
        elif kind == "writes":
            name = one(step["writes"], 60)
            rows = [y for y in eye.lines() if after_name(y, name) is not None]
            heads = collections.Counter(y for y in rows if len(y.split()) <= len(name.split()) + 1)       # "Sam" may be "Sam Miller" here
            x["who"] = next((y for y in heads if flat(y) == flat(name)), None) or (heads.most_common(1)[0][0] if heads else name)       # spelled as it is here
            if not rows and not within(name, x["where"]):
                raise Trouble(f"{name!r} is not to be seen in this window. Open the chat, or the list with that person in it, first")
            x.update(dict(each=True) if step.get("each") else {})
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
            root, rule = a.ElementFromHandle(eye.hwnd), a.CreateAndCondition(by, a.CreatePropertyCondition(page.KIND, code)) if code else by
            if not page.fox(eye.hwnd):
                return root.FindFirst(4, rule) or None
            top = page.in_front(root, eye.hwnd)[0]
            if hit := top and top.FindFirst(4, rule):
                return hit
            found = root.FindAll(4, rule)       # no page: a button of Firefox itself
            return next((e for e in map(found.GetElement, range(found.Length)) if not e.CurrentIsOffscreen and not page.behind(e)), None)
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

    @staticmethod
    def worked(x):
        """The processor seconds used so far by a program and by everything it has started, one by one."""
        all_, mine, out = programs(), {x["process"][0]}, {}
        while more := {pid for pid, parent, _ in all_ if parent in mine} - mine:
            mine |= more
        for pid in mine:
            try:
                out[pid] = sum(psutil.Process(pid).cpu_times()[:2])
            except psutil.Error:
                pass
        return out

    @staticmethod
    def used(before, now):
        return sum(t - before.get(pid, 0) for pid, t in now.items())

    def check_idle(self, x, info):
        """A render is over when the program goes quiet, even if it stays open and shows nothing that can be read. Gives the seconds until the next look."""
        now = time.monotonic()
        if now < info.get("next", 0):
            return info["next"] - now
        if born(x["process"][0]) != x["process"][1]:
            self.fire(x, "The program is closed.")
            return 0
        work, info["next"] = self.worked(x), now + 3
        if now - info.get("at", now) > 20:
            info["quiet"] = now                 # the PC was asleep, and so was the program
        if "work" in info:
            rate = self.used(info["work"], work) / (now - info["at"])
            if rate >= max(.1, min(.5, .2 * x.get("pace", 0))):         # against how hard it worked before. Between two pictures a render may keep only one core busy for long
                x["pace"], info["quiet"] = .8 * x.get("pace", rate) + .2 * rate, now
                self.returned.pop(x["id"], None)
            elif now - info["quiet"] >= 12:
                self.fire(x, "The program has gone quiet.")
                return 0
        info.update(work=work, at=now, quiet=info.get("quiet", now))
        return 3

    def set_file(self, x, name, info):
        if key(name).removeprefix("my ").removesuffix(" folder") in ("downloads", "download"):
            path = self.downloads()
            info["had"] = {f.name: f.stat().st_mtime for f in os.scandir(path)}
            x["parts"] = [n for n, t in info["had"].items() if n.casefold().endswith(PARTIAL) and (time.time() - t < 60 or written_to(path / n))]       # one he gave up last week would never finish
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
        gone = self.take("watchers", [self.pick(items, "what", step, "being watched")] if step.get("what") or step.get("id") else items, True)
        if not gone:
            raise Trouble("I am not watching anything")
        self.note("watchers", gone, False)
        k.SetEvent(self.wake)
        self.show()
        return f"Okay, I stopped watching for {gone[0]['what']}." if len(gone) == 1 else f"Okay, I stopped watching all {len(gone)}."

    # ---- watchers: waiting -------------------------------------------------
    def loop(self):
        message = w.MSG()
        peek(c.byref(message), None, 0, 0, 0)           # gives this thread the queue that Windows' notices arrive in
        while not self.closed:
            try:
                self.slept()
                self.moved()
                self.due()
                self.tell_windows()
                try:
                    self.wakers()
                except OSError as e:                    # tried again in half a minute, but written down once
                    if str(e) != self.deaf:
                        self.host.log("habit", trouble=str(e)[:200])
                    self.deaf = str(e)
                self.alarm.set(min([x["next"] for x in list(self.state["schedules"])], default=None))
                self.checking = bool(self.returned)       # the last watch comes off the list before its news reaches the question
                handles, wait = self.check_all()
            except Exception as e:                      # one broken watcher must not end the others
                self.host.log("habit", trouble=repr(e)[:300])
                handles, wait = [], 2.0
            finally:
                self.checking = False
            all_ = ([self.wake, self.alarm.handle] + handles)[:60]
            wait_any(len(all_), (w.HANDLE * len(all_))(*all_), max(0, min(30_000, int(1000 * wait) + 1)), 0x4FF, 4)
            while peek(c.byref(message), None, 0, 0, 1):        # the notices are handed out in here
                u.DispatchMessageW(c.byref(message))
        self.alarm.close()
        [self.disarm(e) for e in self.eyes.values()]
        [k.FindCloseChangeNotification(h) for h in self.folders.values()]
        [k.CloseHandle(x["handle"]) for x in self.live.values() if x.get("handle")]

    def arm(self, eye):
        """Ask Windows to say when something in this window changes. Once is enough: then it is read, and asked again."""
        if not eye.hooks:
            eye.others, eye.hooks = 0, [hook(lo, hi, None, self.call, owner(eye.hwnd), 0, 0) for lo, hi in ((0x8000, 0x800A), (0x800C, 0x8019), (0x11E, 0x11F))]      # not 800B: something moved. 11E and 11F: words came or went, for which Firefox may say nothing else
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
            eye.due = min(eye.due, max(time.monotonic() + .03, eye.last + min(1.2, max(.3, eye.rest * eye.took))))

    def check_all(self):
        """Look at everything that may have changed. Gives what to wait on, and for how long at most."""
        with self.lock:
            watchers = list(self.state["watchers"])
            soon = 30
            for gone in set(self.live) - {x["id"] for x in watchers}:
                if handle := self.live.pop(gone).get("handle"):
                    k.CloseHandle(handle)
        handles, folders, windows = [], set(), {}
        for x in watchers:
            info = self.live.setdefault(x["id"], {})
            if x["kind"] == "ends":
                soon = min(soon, self.check_process(x, info))
                handles += [info["handle"]] if info.get("handle") else []
            elif x["kind"] == "idle":
                soon = min(soon, self.check_idle(x, info))
            elif "on" not in x and x["kind"] == "writes":
                soon = min(soon, self.check_inbox(x, info))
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
        eye.rest = 25 if any(x["kind"] == "still" for x, _ in group) else 100          # the quiet is counted from the look that saw the last word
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
                    self.returned.pop(x["id"], None)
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

    def inbox(self):
        """The part that reads his notifications, if he has switched that on."""
        inbox = getattr(self.host, "addons", {}).get("inbox")
        return inbox if inbox and inbox.on() else None

    def check_inbox(self, x, info):
        """Has this person written, going by his notifications? Gives when to look again."""
        box = self.inbox()
        if not box:
            info["note"] = "waiting until you switch Read my notifications on again"
            return 5
        info["note"] = ""
        after = info.setdefault("after", time.time() if x.get("each") else x["since"])        # what came while the app was closed still counts for the one message he waits for
        try:
            new, watch = box.watching(x["who"], after)
        except (Trouble, AttributeError):       # Windows does not give them just now, or he switched it off this moment
            info["note"] = "waiting for Windows to show your notifications"
            return 5
        if new and watch():
            info.update(after=new[-1]["at"], latest=None)
            self.fire(x, f'{x["who"]} wrote: "{short(" ".join(e["text"] or e["who"] for e in new), 400)}"', watch=watch)
        self.returned.pop(x["id"], None)
        return 1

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
        if kind == "writes":
            if now < info.get("hold", 0):
                return info["hold"] - now
            had, has = [[y for y in some if says(y)] for some in (info["lines"], lines)]
            typed = {flat(y) for y in getattr(self.host, "typed", list)()}
            own = self.own_doing(info, eye, had, has)
            got = [] if own else [y for y in written(had, has, x["who"], within(x["who"].split()[0], title)) if flat(y) not in typed]
            if got:
                info["latest"] = lines
            elif own or not any(TYPING.search(y) for y in lines):       # "typing..." often stands where the last message was, which then comes back
                info["lines"] = lines
            return f'{x["who"]} wrote: "{short(" ".join(got), 400)}"' if got else False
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
                self.returned.pop(x["id"], None)        # still at work, so its end is not something that was missed
            left = x["still"] - (now - info["changed"])
            return left <= 0 or max(.05, left)
        return self.differs(x, info, eye, lines, title, now)

    @staticmethod
    def own_doing(info, eye, had, has):
        """Is what is new in that chat his own message, or an older one that he scrolled to or opened?"""
        enter, came, gone = native.since(0x0D, "habits", u.GetAsyncKeyState), collections.Counter(has), collections.Counter(had)      # pressed now, or since the last look
        came, gone = came - gone, gone - came
        was, info["place"] = info.get("place"), (eye.url, page.depth(page.showing(eye.root, eye.hwnd)) if eye.web else None)
        # what he wrote stood in the box below before it was sent
        return by_hand(eye.hwnd) and bool(enter or sum(came.values()) > 4 or was and was != info["place"] or any(y.startswith(g) for y in came for g in gone))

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
            at = page.depth(page.showing(eye.root, eye.hwnd))
            if at != info["scroll"]:                    # he scrolled, and the page brought more
                info.update(scroll=at, lines=lines, title=title)
                return False
        return True

    def check_process(self, x, info):
        """Has it ended? Gives the seconds until the next look, for one that Windows does not wake us for."""
        if not info.get("handle"):
            h = k.OpenProcess(0x101000, False, x["process"][0])
            if born(x["process"][0]) == x["process"][1]:
                info["handle"] = h
                if not h:                       # one of Windows' own, such as the installer service: it runs, but nobody may wait for it
                    self.returned.pop(x["id"], None)
                    return 2
            elif h:                             # Windows gives the numbers of ended programs to new ones
                k.CloseHandle(h)
        code = w.DWORD()
        if info.get("handle") and k.WaitForSingleObject(info["handle"], 0):
            self.returned.pop(x["id"], None)
        else:
            known = info.get("handle") and k.GetExitCodeProcess(info["handle"], c.byref(code))
            if h := info.pop("handle", None):
                k.CloseHandle(h)
            self.fire(x, f"It ended with code {code.value}, so it may have failed." if known and code.value else "")
        return 30

    def check_file(self, x, info):
        now, path = time.monotonic(), Path(x["file"])
        info["next"] = now + 5
        if x.get("parts"):
            if any((path / p).exists() for p in x["parts"]):
                return self.returned.pop(x["id"], None)
            had = info.get("had") or {}                 # what is new here since he asked; after a restart only the time can tell
            try:
                here = list(os.scandir(path))
            except OSError:                             # a drive that was unplugged, or a folder that was moved away
                return self.lost(x, "the folder it goes to is gone")
            done = [f for f in here if f.is_file() and not f.name.casefold().endswith(PARTIAL + (".ini",)) and f.stat().st_size and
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
                self.returned.pop(x["id"], None)
        if (first or now - info["since"] >= .9) and not is_dir:     # not while it is being written to in short bursts: this look could get in the way
            info["busy"] = written_to(path)
            info["held"] = info.get("held") or info["busy"]
        if info.get("busy"):
            self.returned.pop(x["id"], None)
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
        if left := collections.Counter(self.left.pop(x["id"], None) or ()):
            info["lines"] = []
            for y in filter(says, eye.lines()):        # the others came while the app was closed
                if left[n := zlib.crc32(y.encode())] > 0:
                    left[n] -= 1
                    info["lines"].append(y)
        info["eye"] = self.eyes.get(eye.hwnd) or eye
        info["eye"].due = 0
        return info["eye"]

    # ---- watchers: it happened ---------------------------------------------
    def fire(self, x, more="", instead=None, watch=None):
        """Once, and only once: it is off the list and in the file before anything is said or done."""
        if x.get("each") and x not in self.state["watchers"]:
            return                              # he ended it while the window was being read
        if x.get("each"):                       # this one stays. What is said now counts as known first, and what comes next is gathered for a moment
            self.live[x["id"]].update(lines=self.live[x["id"]]["latest"], hold=time.monotonic() + 3, sure=False)
        elif not self.take("watchers", [x]):
            return
        # The first look after a restart, or after "undo that" put it back, finds what happened meanwhile. What he wanted done after it is not done late by surprise.
        closed, then = self.returned.get(x["id"]), x.get("then")
        quoted = f"{x['who']} wrote" if x["kind"] == "writes" else None
        offers = closed and then and not instead and not x.get("each") and not x.get("private")          # he is asked about it, together with everything else that is late
        left = (f" I did not {short(then)}." + " Say so if you still want it." * (not offers)) if then and (closed or instead) else ""
        news = " ".join(filter(None, (closed, instead or not quoted and cap(x["what"]) + "."))) + f"\n{more}" * bool(more)
        text = news.replace("\n", " ").strip() + left
        where = There(x["on"]["window"]) if "on" in x and x["kind"] != "closes" else None
        if where:
            where.ready = functools.partial(self.there, x, float("-inf") if offers else time.monotonic())
        row = [self.row(then, time.time(), "after", None, where, functools.partial(self.still_so, x))] if offers else []
        if closed and not quoted:
            self.host.push(t="habit", do="fired", text=text, id=x["id"], where=short(x.get("where"), 60))
            self.host.log("habit", fired=sent.SHUT if x.get("private") else text)
            self.late.add(row, [news + ("" if offers else left)])
        else:
            self.report("fired", text, None if closed or instead else then, where, quoted, x if x.get("each") else None, "on" not in x, functools.partial(self.still_so, x) if then else None, bool(x.get("private")), watch=watch, id=x["id"], where=short(x.get("where"), 60))
            row and self.late.add(row)
        self.returned.pop(x["id"], None)
        self.show()

    def there(self, x, since, desktop):
        """What he wanted done after it is up now. It can have waited behind a question, and he can have gone to another tab in that window: a "Next" there is not the one he meant."""
        on, hwnd = x["on"], x["on"]["window"]
        no = lambda why: Trouble(f"{why}, so I did not {short(x['then'])}. Say so if you still want it.")
        there = owner(hwnd) == on["pid"] and desktop.known(hwnd)
        if not there:
            raise Trouble("The window this was for is gone, so I did nothing.")
        eye = Eye(hwnd)
        try:
            if "tab" in on:
                tab = eye.read(False).tab(on["tab"])
                if not tab:
                    raise no("The tab this was for is closed or hidden")
                if not tab["selected"]:
                    if by_hand(hwnd):
                        raise no("You are busy in another tab of that window")
                    there = desktop.tab(None, on["tab"], there, behind=True)
            eye.read()
        except comtypes.COMError:
            raise no("That window cannot be read right now")
        if site(eye.url) != site(on["url"]):
            raise no("Another site is open there now")
        if time.monotonic() - since > STILL_SO and self.holds_yet(x, eye) is False:
            raise no("That was a while ago and is not so any more")
        return there

    def holds_yet(self, x, eye):
        """Is what happened still so? None if that cannot be said: a message was written, a page did change, and that stays true."""
        kind, title = x["kind"], self.title_in(x, eye)
        if kind == "shows":
            return eye.has(x["text"]) or within(x["text"], title)
        if kind == "gone":
            return not eye.has(x["text"], x["whole"])
        if kind == "title":
            return flat(x["text"]) in flat(title)
        if kind == "number":
            got = number_at(eye.text, x["place"], x["now"])
            return None if got is None else bool(self.crossed(x, got))
        if kind == "id":
            is_ = self.condition_of(self.control(eye, x["control"]))
            return None if is_ is None else is_ != x["was"]

    def still_so(self, x):
        """The same before he is asked, without touching anything. There() looks again when it is done."""
        kind = x["kind"]
        try:
            if kind == "file":
                return None if x.get("parts") else os.path.exists(x["file"])
            if kind == "ends":                  # started again since
                return not any(exe.casefold() == x["where"].casefold() and (born(pid) or 0) > x["process"][1] for pid, _, exe in programs())
            if kind == "idle":
                before, start = self.worked(x), time.monotonic()
                time.sleep(.6)
                return self.used(before, self.worked(x)) / (time.monotonic() - start) < .1
            if "on" not in x or kind == "closes":
                return None
            eye, tab = Eye(x["on"]["window"]), None
            if "tab" in x["on"]:
                tab = eye.read(False).tab(x["on"]["tab"])
                if not tab or not tab["selected"]:
                    return None                 # it can only be read while it shows
            eye.read()
            return self.holds_yet(x, eye) if site(eye.url) == site(x["on"]["url"]) else None
        except (Trouble, OSError, comtypes.COMError):
            return None

    def lost(self, x, why):
        if not self.take("watchers", [x]):
            return
        if self.returned.pop(x["id"], None):
            self.host.push(t="habit", do="lost", text=(text := f"I stopped watching for {x['what']}: {why}."), id=x["id"])
            self.host.log("habit", lost=sent.SHUT if x.get("private") else text)
            self.late.add(news=[text])
            self.show()
        else:
            self.report("lost", f"I stopped watching for {x['what']}: {why}.", secret=bool(x.get("private")), id=x["id"])
            self.show()
