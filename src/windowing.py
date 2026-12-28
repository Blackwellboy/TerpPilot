"""Windows by voice alone, for whoever cannot see them or cannot reach them: "what windows are open", "go to the second one", "next window",
"make the window wider", "move the window left a bit", "open the start menu", "what's on the taskbar", "close all the browser windows".

What system.py says and does already (snap, hide all, bring them back) stays there. No model is asked. A window that he keeps private, and one that a
browser itself calls private, is told only as "a private window". Closing is asking the program to close, as ever, so it can still offer to save; and
whatever takes more than one window or tab with it is asked first.
"""
import contextlib
import ctypes as c
import re
import time
from ctypes import wintypes as w

import gaming
import native
import page
import pc
import privacy
import reflex
import system
import undo
import words
from pc import Declined, Trouble
from pilot import Stop
from reader import PRIVATE

own = c.WinDLL("user32")          # a handle of its own, so the types set here change nothing for the other parts
own.FindWindowW.argtypes, own.FindWindowW.restype, own.GetParent.argtypes, own.GetParent.restype = [w.LPCWSTR, w.LPCWSTR], w.HWND, [w.HWND], w.HWND

SAID = 5                # so many windows at once; "more" tells the next ones
FRESH = 45              # seconds in which "the second one" and "more" are about what was just told
ROUND = 60              # seconds in which "next window" goes on through the same round
STEP = {"little": 1 / 16, None: 1 / 8, "lot": 1 / 4}       # of the screen, for one "bigger" or "left"
FEWEST = .15            # no smaller than this part of the screen
GROWS = dict(bigger=(1, 1, 1), smaller=(-1, 1, 1), wider=(1, 1, 0), narrower=(-1, 1, 0), taller=(1, 0, 1), shorter=(-1, 0, 1))      # which way, and whether across and down
LIKE = dict(larger="bigger", enlarge="bigger", grow="bigger", shrink="smaller", widen="wider", narrow="narrower")
BROWSERS = reflex.BROWSERS | {"firefox.exe"}
MENU = {"startmenuexperiencehost.exe", "searchhost.exe", "searchapp.exe", "searchui.exe", "shellexperiencehost.exe"}      # who shows the Start menu, from one Windows to the next
SECRET = "a private window"

THE = r"(?:(?:the|this|that|my|the current) )?window"
MUCH = r"(?:just )?(a (?:little|tiny|little tiny)(?: bit)?|a bit|a touch|slightly|a lot|much|way)"
GO = r"(?:go(?: back)? to|switch to|change to|take me to|show(?: me)?|bring up|open)"
PLACE = {**{k: n + 1 for k, n in reflex.FIRSTS.items() if k != "top"}, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
NTH, COUNT = "(" + "|".join(PLACE) + ")", r"(\d{1,2}|" + "|".join([x for x in reflex.NUMBERS if x != "zero"]) + ")"
OPEN = r"(?:open|running|up)"
LIST = re.compile(rf"(?:what|which) (?:windows|apps|programs)(?: and (?:windows|apps|programs))? (?:are {OPEN}|do i have {OPEN}|have i got {OPEN})|what do i have open|how many windows (?:are|do i have) {OPEN}|"
                  rf"(?:list|read(?: me| out)?|tell me|name|show(?: me)?) (?:all )?(?:of )?(?:(?:the|my) )?(?:open )?windows|(?:list|read(?: me| out)?|show(?: me)?) (?:all )?(?:the |my )?open (?:apps|programs)")
MORE = re.compile(r"(?:(?:and|say|tell me|read|read me|give me) )?(?:more|the rest|the others|the next ones)|(?:and )?what else")
LAST = re.compile(r"(?:switch|change|swap) windows?|(?:go|switch) to (?:the|my) other window|(?:(?:go(?: back)?|switch(?: back)?|get back|take me back) to )?(?:the |my )?(?:last|previous) window|(?:go )?back to the window (?:before|i was in)")
NEXT = re.compile(r"(?:(?:go to|switch to|show me|move to|change to) )?(?:the )?next window")
PICK = re.compile(rf"(?:{GO} )?(?:the )?{NTH} window|(?:{GO} )?window (?:number )?{COUNT}")
PICK_ONE = re.compile(rf"{GO} (?:the )?{NTH}(?: one)?|{GO} number {COUNT}")
BACK = re.compile(r"(?:bring|get|put) (?:them all|all of them|(?:all )?(?:of )?(?:the|my) windows) back(?: up)?|bring back (?:everything|(?:all )?(?:of )?(?:the |my )?windows)|(?:show|open) (?:(?:all )?(?:the|my) windows|everything|them all) again|un ?minimi[sz]e (?:everything|(?:all )?(?:the |my )?windows|them all)")
RESTORE = re.compile(rf"(?:restore|un ?maximi[sz]e|un ?minimi[sz]e) {THE}|(?:bring|get|put) {THE} back(?: up)?|bring back {THE}|(?:make|put) {THE} (?:back to )?(?:its )?normal(?: size)?(?: again)?")
SIZE = re.compile(rf"make {THE} (?:{MUCH} )?(bigger|larger|smaller|wider|narrower|taller|shorter)(?: {MUCH})?|(enlarge|grow|shrink|widen|narrow) {THE}(?: {MUCH})?")
SHIFT = re.compile(rf"(?:move|nudge|shift|slide|push|pull) {THE} (?:{MUCH} )?(?:further |more |over )?(?:to the )?(left|right|up|down)(?:wards?)?(?: {MUCH})?")
START = re.compile(r"(?:(?:open|show|show me|bring up|press|click|hit|go to|pull up)(?: on)? )?(?:the )?(?:(?:windows )?start menu|windows (?:start )?button)")          # "the start button" can be one in the window
START_OFF = re.compile(r"(?:close|hide|dismiss|get out of|leave|exit) (?:the )?(?:windows )?start menu")
BAR = re.compile(r"(?:what(?:'s| is)|what (?:apps|programs|icons|buttons) are|read(?: me)?(?: what(?:'s| is))?|list(?: what(?:'s| is))?|tell me what(?:'s| is)) (?:on |in |down on )?(?:the |my )?(?:(task ?bar)|(?:system |notification )?tray|notification area)")
SHUT = re.compile(r"(?:close|shut) (?:(?:the|this|that|my|the current|the front) )?window")
SHUT_NTH = re.compile(rf"(?:close|shut) (?:the )?{NTH} window|(?:close|shut) window (?:number )?{COUNT}")
SHUT_ONE = re.compile(rf"(?:close|shut) (?:the )?{NTH} one|(?:close|shut) number {COUNT}")
SHUT_ALL = re.compile(r"(?:close|shut) (?:all(?: of)?|every one of)(?: (?:the|my|these|those))?(?: open)?(?: (.+?))? windows(?: that are open)?|(?:close|shut) every(?: open)?(?: (.+?))? window|(?:close|shut) (?:the|my) (other) windows")
NAMES = {"browser": "browser", "browsers": "browser", "web browser": "browser", "web": "browser", "internet": "browser", "folder": "file explorer", "folders": "file explorer", "files": "file explorer", "other": "other", "others": "other"}


def much(*said):
    """How much he said: little, lot, or nothing."""
    said = next((x for x in said if x), None)
    return said and ("lot" if re.search(r"\b(?:lot|much|way)\b", said) else "little")


def grown(box, area, how, step):
    """The box after "bigger" or "narrower". It keeps its middle as far as the screen allows, and what is as large as the screen already never shrinks by growing."""
    way, *sides = GROWS[how]
    out = list(box)
    for k, on in enumerate(sides):
        if not on:
            continue
        low, high, size = area[k], area[k + 2], box[k + 2] - box[k]
        room = high - low
        want = max(size, min(size + round(step * room), room)) if way > 0 else min(size, max(size - round(step * room), round(FEWEST * room)))
        if want == size:
            continue
        out[k] = max(low, min(round((box[k] + box[k + 2] - want) / 2), high - want))
        out[k + 2] = out[k] + want
    return tuple(out)


def moved(box, area, way, step):
    """The box after "left a bit", up to the edge of its screen and never past it."""
    k, on = (0 if way in ("left", "right") else 1), (-1 if way in ("left", "up") else 1)
    far = round(step * (area[k + 2] - area[k]))
    by = max(0, min(far, box[k] - area[k] if on < 0 else area[k + 2] - box[k + 2])) * on
    out = list(box)
    out[k], out[k + 2] = box[k] + by, box[k + 2] + by
    return tuple(out)


def near(a, b, most=3):
    return all(abs(x - y) <= most for x, y in zip(a, b))


def calls(app, title):
    """A window in a few words: (its program, what is in it). "Inbox - Gmail - Google Chrome" is Chrome, and in it "Inbox - Gmail"."""
    title = re.sub(r"[\u200b-\u200f]", "", title or "").strip()
    exe, store = system.simple(app), app.casefold() == "applicationframehost.exe"
    m = re.match(r"(.*\S)\s[-|\u2013\u2014]\s(.+)$", title)
    end = system.simple(m[2]) if m else ""
    if m and (store or end and (end.endswith(exe) or system.ALIAS.get(end) == exe)):
        name, title = re.sub(r"^(?:Google|Microsoft|Mozilla) ", "", m[2]), m[1]
    else:
        name = title if store else system.nice(app)
    name = name.capitalize() if name.isupper() and len(name) > 4 else name
    if app.casefold() in BROWSERS:
        title = re.sub(r" and \d+ more pages?$", "", re.sub(r" - (?:Personal|Work|Profile \d+)$", "", title))
    title = undo.short(reflex.bare(page.tab_name(title)), 60)
    return name, "" if system.simple(title) == system.simple(name) else title


def buttons(text):
    """What a button on the taskbar is called, without how many windows it has: "Inbox - Google Chrome - 2 running windows" is Google Chrome."""
    text = " ".join(str(text or "").split())
    m = re.match(r"(.+)\s[-\u2013\u2014]\s\d+ \D+$", text)
    return re.split(r"\s[-\u2013\u2014]\s", m[1])[-1].strip() if m else re.sub(r" pinned$", "", text)


class Windowing:
    DO, PROMPT = {"windowing"}, ""              # said in a few fixed ways, and none of them needs a model

    def __init__(self, host):
        self.host, self.outcome = host, ""
        self.told_, self.rest, self.at, self.here = [], [], 0.0, None        # the windows of the last list, as (window, process); what was not said of it yet; when that was, and which window he was in
        self.ring = [], None, 0.0               # the round that "next window" goes through, where it is now, and when

    # ---- his words --------------------------------------------------------
    def quick(self, text, window):
        if getattr(self.host.terppilot, "guest", None):        # another program asks: that goes the way it always went
            return None
        t, do = " ".join(text.split()), lambda act, **more: dict(do="windowing", act=act, **more)
        fresh = time.time() - self.at < FRESH
        counted = lambda rule, one: fresh and self.told_ and (rule.fullmatch(t) or self.here == (window and window.at["window_id"]) and one.fullmatch(t))       # in another window by now, "the second one" is something in that one
        if LIST.fullmatch(t):
            return do("list", aloud=True, more=True)           # "what apps are open source"
        if fresh and MORE.fullmatch(t) and words.clean(getattr(self.host, "asked", "") or "")[:1] != ["no"]:         # "no more" is not "more"
            return do("more", aloud=True)
        if LAST.fullmatch(t) or NEXT.fullmatch(t):
            return do("next" if NEXT.fullmatch(t) else "last", aloud=True, more=True)           # "next window seat"
        if (m := counted(PICK, PICK_ONE)) and (n := self.nth(m)):
            return do("to", n=n, aloud=True)
        if BACK.fullmatch(t):
            return dict(do="sys", act="undo") if "system" in self.host.addons else None
        if RESTORE.fullmatch(t):
            return do("restore")
        if m := SIZE.fullmatch(t):
            how, amount = m[2] or m[4], much(m[1], m[3], m[5])
            return do("size", to=LIKE.get(how, how), **(dict(much=amount) if amount else dict(more=True)))      # "a bit" may still come
        if m := SHIFT.fullmatch(t):
            amount = much(m[1], m[3])
            return do("move", to=m[2], **(dict(much=amount) if amount else dict(more=True)))
        if START.fullmatch(t) or START_OFF.fullmatch(t):
            return do("start", to="close" if START_OFF.fullmatch(t) else "open")
        if m := BAR.fullmatch(t):
            return do("taskbar" if m[1] else "tray", aloud=True)
        if SHUT.fullmatch(t):
            return do("close", aloud=True, more=True)
        if (m := counted(SHUT_NTH, SHUT_ONE)) and (n := self.nth(m)):
            return do("close", n=n, aloud=True)
        if m := SHUT_ALL.fullmatch(t):
            name = next((x for x in m.groups() if x), "")
            who = NAMES.get(name, name)
            return do("close all", of=who, aloud=True, more=True) if who in ("", "browser", "other") or self.runs(who) else None
        return None

    @staticmethod
    def nth(m):
        said = next(x for x in m.groups() if x)
        return PLACE.get(said) or reflex.number(said)

    def runs(self, name):
        """Is a program of that name open? Windows tells that at once."""
        return any(self.host.desktop.allowed(pid) and self.fits(name, system.program(pid)) for pid in {x[1] for x in native.titles()})

    @staticmethod
    def fits(name, exe):
        want, exe = system.simple(name), system.simple(exe)
        return bool(want and exe) and (exe in (want, system.ALIAS.get(want)) or system.simple(system.nice(exe)) == want)

    def told(self, step):
        to = step.get("to")
        return self.outcome or dict(size=f"Made the window {to}", move=f"Moved the window {to}", restore="Restored the window", start="Closed the Start menu" if to == "close" else "The Start menu is open").get(step.get("act"), "Done")

    # ---- what he asked for ------------------------------------------------
    def serve(self, step, window):
        act, self.outcome = str(step.get("act") or "").replace(" ", "_"), ""
        if getattr(self.host.terppilot, "guest", None) or act not in ("list", "more", "last", "next", "to", "restore", "size", "move", "start", "taskbar", "tray", "close", "close_all"):
            raise Trouble("only the user can ask for that")
        return getattr(self, "do_" + act)(step, window)

    def private(self, x):
        """Must it stay without a name? Where a browser is, only its address says for certain, and that is asked when he has a list of private things."""
        h = x["window_id"]
        return bool(PRIVATE.search(x["title"]) or privacy.names.shut(h) or x["app_name"].casefold() in reflex.BROWSERS and privacy.names.all() and self.host.desktop.private(h))

    def name(self, x):
        if self.private(x):
            return SECRET
        app, title = calls(x["app_name"], x["title"])
        return f"{app}: {title}" if title else app

    def find(self, h):
        return next((x for x in self.host.desktop.windows() if x["window_id"] == h), None)

    def nth_told(self, n):
        """The window that had this number in the list, if it is still the same one."""
        if not 1 <= n <= len(self.told_):
            raise Trouble(f"there {'was only one window' if len(self.told_) == 1 else f'were only {len(self.told_)} windows'}")
        x = self.find(self.told_[n - 1][0])
        if not x or x["pid"] != self.told_[n - 1][1]:
            raise Trouble("that window is closed by now")
        return x

    # ---- telling ----------------------------------------------------------
    def do_list(self, step, window):
        rows, here = self.host.desktop.windows(), window and window.at["window_id"]
        self.told_, self.here = [(x["window_id"], x["pid"]) for x in rows], here
        if not rows:
            return "No window is open."
        lines = [f"{n}, {self.name(x)}" + (", in front" if x["window_id"] == here else ", minimised" if x["minimized"] else "") for n, x in enumerate(rows, 1)]
        return self.say(f"{len(rows)} windows are open." if len(rows) > 1 else "One window is open.", lines)

    def say(self, head, lines):
        """The first few, and how to hear the others."""
        now, self.rest, self.at = lines[:SAID], lines[SAID:], time.time()
        more = f"Say more for the other {len(self.rest)}." if len(self.rest) > 1 else "Say more for the last one." if self.rest else ""
        return " ".join(x for x in (head, " ".join(x if x[-1:] in ".!?" else x + "." for x in now), more) if x)

    def do_more(self, step, window):
        return self.say("", self.rest) if self.rest else "That was all."

    def bar(self):
        """What is on the taskbar: ([programs], [icons in the tray]). Windows 11 draws all of it in one piece and says of each button which sort it is; before that the two were windows of their own."""
        top = own.FindWindowW("Shell_TrayWnd", None)
        if not top:
            raise Trouble("I cannot find the taskbar")
        try:
            a = page.client()
            button = a.CreatePropertyCondition(30003, 50000)

            def within(h):
                found = a.ElementFromHandle(h).FindAll(4, button)
                return [(e.CurrentName or "", e.CurrentClassName or "") for e in map(found.GetElement, range(found.Length))]
            every = within(top)
            open_, tray = ([name for name, kind in every if kind.startswith(x)] for x in ("Taskbar.TaskList", "SystemTray."))
            if not (open_ or tray):
                kids = native.parts(top)
                open_ = [name for h, kind, _ in kids if kind == "MSTASKLISTWCLASS" for name, _ in within(h)]
                tray = [name for h, kind, _ in kids if kind == "TOOLBARWINDOW32" and native.kind(own.GetParent(h)).upper() in ("SYSPAGER", "TRAYNOTIFYWND") for name, _ in within(h)]
        except page.comtypes.COMError:
            raise Trouble("the taskbar did not answer")
        return open_, tray

    def told_bar(self, names, head, none):
        """Those with a name, each once. One that he keeps private is only counted."""
        names = [x for x in dict.fromkeys(" ".join(n.split()) for n in names) if x]
        shown = [x for x in names if not (privacy.names.hides(x, x) or PRIVATE.search(x))]
        shut = len(names) - len(shown)
        self.told_ = []                         # "the second one" is no window now
        lines = [undo.short(x, 60) for x in shown] + ([f"{shut} private one{'s' * (shut > 1)}"] if shut else [])
        return self.say(head, lines) if lines else none

    def do_taskbar(self, step, window):
        return self.told_bar([buttons(x) for x in self.bar()[0]], "On the taskbar:", "I cannot see any program on the taskbar.")

    def do_tray(self, step, window):
        return self.told_bar(self.bar()[1], "In the tray:", "I cannot see any icon in the tray.")

    # ---- going to a window ------------------------------------------------
    def show(self, x):
        """In front of everything, looked at, and said: he may not see which one it is."""
        h, name = x["window_id"], self.name(x)
        try:
            self.host.desktop.front_of(x)
        except Stop as e:                       # what it says can hold the name of the program
            raise Trouble("that window did not come to the front") if name == SECRET else e
        if not system.until(lambda: not system.u.IsIconic(h) and (native.popups(h) or not native.covered(h)), 1, .03):
            raise Trouble("that window did not come to the front")
        return f"{name[:1].upper()}{name[1:]}."

    def others(self, window):
        """(the window he is in, those he can go to with it among them). A window that waits for its own box is left out, because only the box can be used."""
        rows = self.host.desktop.windows()
        ids, here = {x["window_id"] for x in rows}, window and window.at["window_id"]
        rows = [x for x in rows if not ids & set(native.popups(x["window_id"]))]
        if not any(x["window_id"] != here for x in rows):
            raise Trouble("no other window is open")
        return here, rows

    def do_last(self, step, window):
        here, rows = self.others(window)
        return self.show(next(x for x in rows if x["window_id"] != here))       # they come in the order in which he was in them

    def do_next(self, step, window):
        """One after the other, and not to and fro between two: the order is kept while he goes on. The small ones only when there is nothing else."""
        here, rows = self.others(window)
        up = [x for x in rows if not x["minimized"]]
        rows = up if any(x["window_id"] != here for x in up) else rows
        by, (order, at, when) = {x["window_id"]: x for x in rows}, self.ring
        if at != here or set(order) != set(by) or time.time() - when > ROUND:
            order = list(by)
        to = order[(order.index(here) + 1) % len(order)] if here in order else order[0]
        said = self.show(by[to])
        self.ring = order, to, time.time()
        return said

    def do_to(self, step, window):
        return self.show(self.nth_told(int(step["n"])))

    # ---- its place and size -----------------------------------------------
    @contextlib.contextmanager
    def kept(self, h):
        """What is done to a window in here can be taken back, by "undo that" and by "put the windows back"."""
        s = self.host.addons.get("system")
        if s:
            s.keep()
        was, before = s.layouts[-1] if s else [undo.look(h)], undo.look(h)[1:3]
        drop = lambda: s and was in s.layouts and s.layouts.remove(was)
        try:
            yield
        finally:
            if system.u.IsWindow(h) and undo.look(h)[1:3] != before:
                undo.windows(self.host, was, drop, do="layout")
            else:
                drop()

    def free(self, window, sizes=False):
        """(window, where it is, the part of its screen for windows, that screen). Not one that is full screen, and for a new size none whose size is its own."""
        if window is None:
            raise Trouble("there is no window in front")
        h = window.at["window_id"]
        if not system.u.IsZoomed(h) and pc.covers(h):
            raise Trouble("it is full screen; say leave full screen first")
        if sizes and not system.u.GetWindowLongW(h, -16) & 0x40000:
            raise Trouble("the size of that window cannot be changed")
        screen = next((s for s in pc.screens() if s[0] == pc.screen_of(h)), None) or pc.screen_at(pc.frame_of(h))
        return h, system.rect(h, True), pc.edges(screen[2]), screen

    def do_size(self, step, window):
        h, box, area, screen = self.free(window, True)
        how, full = step["to"], bool(system.u.IsZoomed(h))
        to = grown(area if full else box, area, how, STEP[step.get("much")])
        at_end = "it is as large as the screen allows" if GROWS[how][0] > 0 else "it does not go any smaller"
        if near(to, area if full else box):
            raise Trouble(at_end)
        with self.kept(h):
            over = system.put(h, to, screen)
            now, size = system.rect(h, True), lambda b: (b[2] - b[0], b[3] - b[1])
            if near(size(now), size(box)):      # it has a smallest size of its own, and must not wander off instead
                system.put(h, box, screen)
                raise Trouble(at_end)
        if max(over) > 12:
            return "It does not go any smaller than this."

    def do_move(self, step, window):
        h, box, area, screen = self.free(window)
        if system.u.IsZoomed(h):
            raise Trouble("it fills the screen; say restore the window first")
        to = moved(box, area, step["to"], STEP[step.get("much")])
        if near(to, box):
            raise Trouble(dict(up="it is at the top of the screen already", down="it is at the bottom of the screen already").get(step["to"], f"it is at the {step['to']} edge already"))
        with self.kept(h):
            system.put(h, to, screen)
            if near(system.rect(h, True), box):
                raise Trouble("the window did not move")

    def do_restore(self, step, window):
        """One that fills the screen gets its normal size. Else the one that was made small last comes back."""
        if window is not None and system.u.IsZoomed(window.at["window_id"]):
            h = window.at["window_id"]
            with self.kept(h):
                pc.frame("restore", h)
            return None
        small, seen = [x for x in self.host.desktop.windows() if x["minimized"]], getattr(self.host.desktop, "seen", {})
        if not small:
            raise Trouble("it has its normal size already" if window else "there is no window to bring back")
        when = lambda x: seen.get(reflex.bare(page.tab_name(re.sub(r" - (?:Google Chrome|Microsoft\W+Edge|Brave)$", "", x["title"]))), 0)      # as desktop.py writes it down
        x = max(small, key=when)
        with self.kept(x["window_id"]):
            return self.show(x)

    # ---- the Start menu ---------------------------------------------------
    @staticmethod
    def started():
        """Is the Start menu, or the search that belongs to it, what he would type into now?"""
        pid = w.DWORD()
        h = system.u.GetForegroundWindow()
        return bool(h) and bool(system.u.GetWindowThreadProcessId(h, c.byref(pid))) and system.program(pid.value).casefold() in MENU

    def do_start(self, step, window):
        on = step.get("to") != "close"
        if self.started() == on:
            self.outcome = "The Start menu is open already" if on else "The Start menu is not open"
            return None
        self.press(0x5B)                        # the Windows key alone, and nothing else opens it
        if not system.until(lambda: self.started() == on, 2, .04):
            raise Trouble(f"the Start menu did not {'open' if on else 'close'}")

    press = staticmethod(system.System.press)       # it leaves a game alone

    # ---- closing ----------------------------------------------------------
    def shut(self, x, hidden):
        """Asks the program to close this window, as ever. Gives why it is still there, or nothing."""
        try:
            pc.frame("close", x["window_id"])
        except Trouble as e:
            asks = bool(native.popups(x["window_id"]))
            return ("it asks something first" if asks else "it is still open") if hidden else str(e)      # its question can name what is in it

    def ask(self, what, item="", lines=()):
        """Blocks until he answered. The clock does not count this against the request."""
        me, since = self.host.terppilot, time.perf_counter()
        me.check()
        yes = self.host.approve(what, item, many=lines)
        me.waited += time.perf_counter() - since
        me.check()
        if not yes:
            raise Declined("the user said no, so nothing was closed")

    def tabs(self, x):
        return len(page.tabs(x["window_id"])) if x["app_name"].casefold() in BROWSERS else 0

    def do_close(self, step, window):
        if not step.get("n") and window is None:
            raise Trouble("there is no window in front")
        if step.get("n"):
            x = self.nth_told(int(step["n"]))
        else:                                   # one without a title is on no list
            h = window.at["window_id"]
            x = self.find(h) or dict(window_id=h, pid=window.at.get("pid"), app_name=getattr(window, "app", "") or "", title=native.title(h))
        name, n = self.name(x), self.tabs(x)
        if n > 1:
            self.ask(f"Close this window with its {n} tabs", name)
        if why := self.shut(x, name == SECRET):
            if step.get("n") and native.popups(x["window_id"]):
                with contextlib.suppress(Stop):         # what it asks waits behind the others, where he would never find it
                    self.host.desktop.front_of(x)
            raise Trouble(why)
        undo.note(self.host, "window", f"I closed {name}, and a closed window does not come back. I can open it again.")
        self.told_ = [(h, pid) if h != x["window_id"] else (0, 0) for h, pid in self.told_]        # the others keep their numbers
        return f"Closed {name}."

    def do_close_all(self, step, window):
        who, here = step.get("of") or "", window and window.at["window_id"]
        rows = [x for x in self.host.desktop.windows() if not native.home(x["window_id"]) and (       # a box goes with the window it belongs to
                x["app_name"].casefold() in BROWSERS if who == "browser" else x["window_id"] != here and here not in native.popups(x["window_id"]) if who == "other" else not who or self.fits(who, x["app_name"]))]
        games = [x for x in rows if gaming.closed(x["window_id"]) == gaming.GAME]
        rows = [x for x in rows if x not in games]
        kind = "" if who in ("", "other") else who + " "
        if not rows:
            raise Trouble("only a game is open, and I leave that alone" if games else f"no {kind or 'other ' * (who == 'other')}window is open")
        names = {x["window_id"]: self.name(x) for x in rows}
        lines = [names[x["window_id"]] + (f", {n} tabs" if (n := self.tabs(x)) > 1 else "") for x in rows]
        self.ask(f"Close {len(rows)} {'other ' * (who == 'other')}{kind}window{'s' * (len(rows) > 1)}", lines=lines)
        gone, left = 0, []
        try:
            for x in rows:
                self.host.terppilot.check()     # "stop" keeps the rest open
                h = x["window_id"]
                if not system.u.IsWindow(h):    # it went with another one
                    gone += 1
                elif why := self.shut(x, names[h] == SECRET):
                    left.append((x, f"{names[h][:1].upper()}{names[h][1:]} stays open: {why.rstrip('.')}."))
                else:
                    gone += 1
        finally:
            self.told_ = []
            if gone:
                undo.note(self.host, "window", f"I closed {gone} window{'s' * (gone > 1)}, and those do not come back.")
        if left:
            with contextlib.suppress(Stop):     # the first that asks him something, where he can answer it
                self.host.desktop.front_of(left[0][0])
        if not gone:
            raise Trouble(left[0][1].rstrip(".") if len(left) == 1 else f"all {len(left)} are still open, and the first one says: {left[0][1]}")
        return " ".join([f"Closed {gone} window{'s' * (gone > 1)}."] + [why for _, why in left[:2]] + [f"{len(left) - 2} more are still open."] * (len(left) > 2) + ["I left the game open."] * bool(games))

    def close(self):
        pass
