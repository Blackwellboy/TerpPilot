"""What the models were sent and what they answered, for the last few requests. He reads it on the page "Last request" of the panel.

brain.make() hands every brain through watch(), so nothing can be asked without standing here. All of it is only in memory: never in a file, gone with the
program, and "forget the last ten minutes" takes it as well. It is kept as it was, and what is nobody's business is taken out each time it is shown, because he
may have made a site private since. The version for a bug report is built the other way round: only words from the lists below can get into it.
"""
import copy
import json
import queue
import re
import threading
import time

import fault
import native
import parts
import privacy
import reflex
from steps import FORMS, Steps

KEEP, CALLS, MOST = 10, 60, 24_000_000          # requests; questions and other lines in one of them; characters of pictures and text in all
LATER = 120                                     # seconds after which a question no longer belongs to the request before it
AGENTS, ROWS, EACH, ROOM = 8, 200, 12_000, 400_000        # background agents; what is kept of each: messages, characters of one, characters in all
AGAIN = 5                                       # seconds until a window that counts as private is looked at once more: a browser can have been too busy to answer
HIDDEN = "(private)"
SHUT = "(private window)"
# How a browser says behind its own name that a window is private. In a language nobody listed here something in brackets still stands there.
WORDS = re.compile(r"(?i)\bin[ck][oó]gnito\b|inprivate|\bprivate browsing\b|navigation privée|navegación privada|navigazione anonima|privater? (?:modus|tab|fenster)|^tor browser")
INSIDE = re.compile(r"(?i)[(\uff08](?:in ?|modo )?(?:in[ck][oó]gnito|anonym|private?|privat|privado|privata|privé|an[oôó]nimo|navegação anónima|navigation privée|режим инкогнито|シークレット ?モード)(?: with tor)?[)\uff09]$")       # as Chromium writes it at the very end
BRAND = re.compile(r"\W*(?:Google Chrome|Chromium|Microsoft\W+Edge|Brave|Opera|Vivaldi|Arc)\b[^(\uff08]*[(\uff08]|(?:Mozilla Firefox|Firefox (?:Nightly|Developer Edition)|Nightly|Zen Browser|LibreWolf|Waterfox|Floorp)\W+\w")
# Firefox writes it in the title, behind its own name, before it or in a part of its own, as each language does (browser-main-private-window-title in Mozilla's translations, read on 25 December 2026). So whatever stands there beside its name says it.
FOX = re.compile(r"(?i)(?:Mozilla Firefox|Firefox(?: (?:Nightly|Developer Edition|Enterprise))?|Nightly|Zen Browser|LibreWolf|Waterfox|(?:Ablaze )?Floorp)")
NEAR_FOX = re.compile(r"(?i)\b(?:Firefox|Zen Browser|LibreWolf|Waterfox|Floorp)\b")
HEADS = [(re.compile(r), title) for r, title in (
    (r"Goal: |Now he said it\. Goal: |The goal was misheard|He has just begun|He went on talking", "What you asked"), (r"Recent talk:", "What was said before"), (r"Problem: ", "What had not worked"),
    (r"What came back|What they brought back|What was looked up", "What its steps brought back"), (r"Steps that already ran", "What was done already"), (r"The picture shows", "The picture"),
    (r"Window: |The window (?:now:|is as|in front|cannot)", "The window"), (r"Window \d+ was read|Read just now|This goal reaches", "Another window"), (r"Open windows:", "What else is open"),
    (r"Now: ", "The time, the PC and what it remembers"), (r"What you know about", "What it remembers about you"), (r"What they want now: ", "What you asked"))]
SIGN = re.compile(r'^[-+ ] (?=[\[{"])')           # what is new and what is gone, where only the changes were told
CONTROL = re.compile(r'^\[(\d+)\] (\w+)(?: ("(?:[^"\\]|\\.)*"))?')
# ---- all that may stand in a report ------------------------------------------
ROLES = set("button checkbox combobox edit hyperlink image listitem menuitem radiobutton slider spinner tabitem treeitem group dataitem splitbutton tab document pane text icon".split())
DID = set("clicked set erased searched chose pressed opened typed found scrolled scrolling switched wrote put cancelled looked".split())
ENDS = {"done", "unproven", "unverified", "answer", "ask", "fail", "error", "stopped", "declined", "think"}
MODELS = set("claude gpt sonnet opus haiku fable sol astra terra luna mini nano codex qwen llama gemma mistral ministral devstral phi deepseek glm gemini kimi minimax granite coder instruct".split())
APPS = set("chrome msedge firefox brave opera vivaldi chromium zen librewolf waterfox floorp explorer notepad winword excel powerpnt outlook code discord slack spotify steam obs64 word edge soffice windowsterminal mspaint calculatorapp".split())
SLIPS = [(re.compile(r), say) for r, say in ((r"these checks do not hold", "its proof did not hold"), (r"nothing in the window changed", "nothing changed after the press"), (r"this came up", "something came up after the press"),
         (r"already held before", "its proof held before it began"), (r"no step in your answer", "there was no step in its answer"), (r"unknown step|unreadable", "a step could not be read"))]


class Call:
    """One question to a model."""

    def __init__(self, what, text, picture, known, windows):
        self.at, self.wall, self.what, self.text, self.picture, self.known, self.windows = time.perf_counter(), time.time(), what, text, picture, known, windows
        self.seen, self.out, self.first, self.end, self.wrong, self.dropped, self.kept = bool(picture), [], None, None, None, False, False

    size = property(lambda self: len(self.text) + len(self.picture or ""))


class Request:
    def __init__(self, goal, who=""):
        self.at, self.wall, self.goal, self.who = time.perf_counter(), time.time(), goal, who
        self.calls, self.marks, self.over, self.status, self.say, self.ms, self.left, self.windows = [], [], None, "", "", None, 0, ({}, {})
        self.private = False                            # was it at a private window of a browser at any time
        self.extra = [0, 0]                            # planner and other calls before completion beyond the detail limit

    def attempts(self, calls):
        """Count logical asks, including read-ahead, failed and interrupted attempts. Later work has its own timeline entries."""
        if self.extra is None or self.over and self.ms is None:
            return None
        counts = self.extra.copy()
        for c in calls:
            if not self.over or c.at <= self.over:
                counts[c.what["role"] != "plan"] += 1
        return dict(planner=counts[0], other=counts[1])


class Agent:
    """What one background agent was sent, and what it wrote. Of a long text the beginning is kept, and of a long job the newest, behind what it was told first."""

    def __init__(self, job):
        self.id, self.job, self.wall, self.rows, self.left, self.sent, self.chars = job.id, job, time.time(), [], 0, 0, 0

    def add(self, kind, text, of):
        self.rows.append(dict(wall=time.time(), kind=kind, chars=len(text), text=text[:EACH], of=of))
        if kind in ("told", "back"):
            self.sent, self.chars = self.sent + 1, self.chars + len(text)
        while len(self.rows) > ROWS or len(self.rows) > 2 and sum(len(x["text"]) for x in self.rows) > ROOM:
            self.rows.pop(1)
            self.left += 1


def named(m, system, web):
    """Who is asked, for the page."""
    return dict(use=m["use"], model=m["model"], to=parts.goes(m), role="plan" if "⟦" in system else "web" if web else "other", rules=len(system))


NO_PICTURE = "\n(There is a picture with this, but you cannot see pictures. If the answer needs it, say so.)"


def watch(brain, m, system, web=False):
    """The same brain. What it is asked and what it answers stands in BOOK from now on."""
    ask, what, known = brain.ask, named(m, system, web), [0]           # known: how many questions of this conversation came before

    # Some model clients accept images unconditionally. Apply the saved choice before forwarding anything.
    if m.get("sees") is False:
        brain.sees = False

    def asked(text, on_text=None, picture=None):
        if picture and not getattr(brain, "sees", True):
            text, picture = text + NO_PICTURE, None
        if text.startswith("Warm up"):                  # the same words every time, before he has asked for anything
            return ask(text, on_text, picture)
        c = BOOK.ask(what, text, picture, known[0])

        def heard(piece):
            c.first = c.first or time.perf_counter()
            c.out.append(piece)
            if on_text:
                on_text(piece)
        try:
            r = ask(text, heard, picture)
            c.dropped = bool(getattr(brain, "dropped", False))
            c.out = c.out or [r.get("text") or ""]
            return r
        except BaseException as e:
            c.wrong = e
            raise
        finally:
            c.end, c.kept = time.perf_counter(), getattr(brain, "went", None) is False       # see brain.OpenBrain.cleared: it stayed here
            known[0] += 1
    brain.ask = asked
    return brain


class Book:
    def __init__(self):
        self.lock, self.list, self.session = threading.RLock(), [], None
        self.agents = []                                # the last background agents, the newest last
        self.veiled, self.news = {}, queue.Queue()      # window -> is it a private window of a browser; the ones nobody has looked at yet
        self.looked = {}                                # window -> when it was looked at
        self.looking = None

    # ---- writing it down: this runs while he waits, so it only puts things on a list
    def begin(self, goal, who=""):
        with self.lock:
            new, last = Request(goal, who), self.list[-1] if self.list else None
            if last and not last.over and not last.goal and new.at - last.at < 60:      # it read ahead while he began to speak, and this is what he said
                last = self.list.pop()
                new.calls, new.marks = last.calls, last.marks       # marks: the first part of it was done already, see begun.py
                new.left, new.extra = last.left, last.extra
            elif last and not (last.over or last.calls or last.marks):      # a short command that was tried here and turned out to be none
                self.list.pop()
            elif last:
                last.over = last.over or new.at
            self.list = self.list[1 - KEEP:] + [new]

    def over(self, goal, status, say, ms, start=None):
        """start: when he had said it. The window may have been read, and the model asked, before that."""
        with self.lock:
            if self.list and not self.list[-1].over:
                r = self.list[-1]
                r.at, r.over, r.goal, r.status, r.say, r.ms, r.windows = start or r.at, time.perf_counter(), goal or r.goal, status, str(say or ""), ms, self.windows()

    def ask(self, what, text, picture, known):
        c = Call(what, text, picture, known, self.windows())
        with self.lock:
            r = self.list[-1] if self.list else None
            if r is None or r.over and c.at - r.over > LATER:           # nothing he asked for: dictation being tidied, a lesson that goes on
                r = Request("")
                r.over = r.at
                self.list = self.list[1 - KEEP:] + [r]
            if len(r.calls) < CALLS:
                r.calls.append(c)
            else:
                r.left += 1
                if not r.over and r.extra is not None:
                    r.extra[what["role"] != "plan"] += 1
            rest = sum(x.size for q in self.list for x in q.calls) - MOST
            for x in (x for q in self.list for x in q.calls if x is not c):         # the oldest pictures go first
                if rest <= 0:
                    break
                if x.picture:
                    rest, x.picture = rest - len(x.picture), None
            while rest > 0 and len(self.list) > 1:                                  # and then the oldest requests
                rest -= sum(x.size for x in self.list.pop(0).calls)
        return c

    def note(self, kind, f):
        """A line of the call log that belongs on the page as well."""
        if kind not in ("step", "hold", "answer", "away", "fault"):
            return
        if kind == "fault":                             # for the report. Only the code is kept, and it is made here, so that nothing else can get in
            f = dict(code=fault.code(f.get("error")))
            if not f["code"]:
                return
        with self.lock:
            r = self.list[-1] if self.list else None
            if r and (not r.over or time.perf_counter() - r.over < LATER) and len(r.marks) < CALLS + 10 * (kind == "fault"):          # why it ended is at the end, also of a long request
                r.marks.append((time.perf_counter(), kind, dict(f), None))

    def agent(self, job, kind, text, of=""):
        """What a background agent was told, what came back to it from a tool, or what it wrote. job: the one of workers.py. of: the call that this came back from."""
        with self.lock:
            a = next((a for a in self.agents if a.id == job.id), None)
            if a is None:
                a = Agent(job)
                self.agents = self.agents[1 - AGENTS:] + [a]
            a.add(kind, str(text or ""), of)

    def told(self, text):
        """What the live voice was told, which is a model too."""
        with self.lock:
            r = self.list[-1] if self.list else None
            if r and (not r.over or time.perf_counter() - r.over < 10) and len(r.marks) < CALLS:
                r.marks.append((time.perf_counter(), "voice", dict(text=text), self.windows()))

    def windows(self):
        """({window: (app, title, address)} that this can be about, {number: window} of all that are listed)."""
        try:
            return self.seen()
        except Exception:                               # whatever a window does in this moment, his request goes on, and what it was about counts as private
            self.veiled[0] = True
            return {0: ("", "", "")}, {}

    def seen(self):
        s = self.session
        l, d = getattr(s, "terppilot", None), getattr(s, "desktop", None)
        about = {}
        for w in [getattr(l, "window", None), *dict(getattr(l, "near", None) or {}).values()]:
            if w is not None and (at := (getattr(w, "at", None) or {}).get("window_id")):
                about[at] = getattr(w, "app", ""), getattr(w, "title", ""), getattr(w, "url", "")
        if front := getattr(d, "front", None):
            about.setdefault(front, ("", "", ""))
        numbers = {n: h for h, n in dict(getattr(d, "numbers", None) or {}).items()}
        for h in {*about, *numbers.values()}:
            self.meet(h)
        return about, numbers

    def meet(self, hwnd):
        """A window that may be asked about soon. It is looked at on a thread of its own, so nobody waits for it."""
        if hwnd not in self.veiled:
            self.veiled[hwnd] = None
            self.later(hwnd)

    def later(self, hwnd):
        self.news.put(hwnd)
        if self.looking is None:
            self.looking = threading.Thread(target=self.look, daemon=True, name="private windows")
            self.looking.start()

    def look(self):
        while True:
            h = self.news.get()
            if self.veiled.get(h) is not False:
                self.check(h)

    def check(self, hwnd):
        self.looked[hwnd] = time.monotonic()
        self.veiled[hwnd] = out = veiled(hwnd)
        return out

    # ---- private windows of browsers: the one place that says so, for every part of the program
    def shut(self, hwnd):
        """Is this one? Then nothing of it is kept, written down or handed on. A window stays what it is, so it is looked at once, which takes 5 to 10 ms."""
        known = self.veiled.get(hwnd)
        if known is None:
            return self.check(hwnd)
        if not known and native.kind(hwnd) == "MozillaWindowClass" and foxed(native.title(hwnd)):         # Firefox may name a new window before it says that it is a private one
            self.veiled[hwnd] = known = True
        if known and time.monotonic() - self.looked.get(hwnd, 0) > AGAIN:       # not here: a browser that hangs would hold up whoever asks, and that can be the voice
            self.looked[hwnd] = time.monotonic()
            self.later(hwnd)
        return known

    def here(self, within=10):
        """Is he at one now, or was the request that is running, or was over at most this many seconds ago?"""
        if self.session is None:
            return False
        r = self.list[-1] if self.list else None
        mine = r and (not r.over or time.perf_counter() - r.over < within)
        if mine and not r.private:
            r.private = any(self.shut(h) for w in (self.windows(), *(c.windows for c in list(r.calls))) for h in w[0])
        front = getattr(getattr(self.session, "desktop", None), "front", None)
        return bool(mine and r.private or front and self.shut(front))

    def kept(self, kind, f):
        """A line of the call log as it may be written down. Of a private window only what kind of thing was done, and how it went."""
        if kind in ("start", "end", "mode", "dropped", "failed", "away") or not self.here(LATER if kind in ("said", "tell", "quiet", "late", "result", "trace") else 10):
            return f
        done = kind == "step" and kind_of(f.get("text"))
        return {k: v if v is None or isinstance(v, (bool, int, float)) or k in ("status", "way", "how") else f"{done} in a private window" if done and k == "text" else SHUT for k, v in f.items()}

    def settle(self):
        """Some windows may be being looked at right now."""
        end = time.time() + 1
        while time.time() < end and None in list(self.veiled.values()):
            time.sleep(.02)

    def forget(self, since=0):
        """Everything from then on. The request that is running now stays, without what it was asked."""
        with self.lock:
            for r in self.list:
                r.calls = [c for c in r.calls if c.wall < since]
                r.marks = [] if r.wall >= since else r.marks
                if not r.calls:
                    r.left, r.extra = 0, [0, 0]
                elif r.left:                    # omitted calls have no timestamps to split at the cutoff
                    r.left, r.extra = 0, None   # do not present the retained prefix as an exact count
            self.list = [r for r in self.list if r.wall < since or not r.over]
            for a in self.agents:
                a.rows = [x for x in a.rows if x["wall"] < since]
            self.agents = [a for a in self.agents if a.rows]

    # ---- reading it
    def view(self, n=0, when=None):
        """The n-th request from the end, or the one from that moment, ready for the page."""
        with self.lock:
            rows = [r for r in self.list if r.over or r.calls or r.marks or r.goal][::-1]
            n = next((i for i, r in enumerate(rows) if r.wall == when), max(0, min(int(n), len(rows) - 1)))
            r = copy.copy(rows[n]) if rows else None     # a live task can finish while the page waits for privacy checks
            calls, marks = (sorted(r.calls, key=lambda c: c.at), list(r.marks)) if r else ((), ())
            attempts = r.attempts(calls) if r else None
        if r is None:
            return dict(n=0, of=0, agents=self.hired(Cover(Request(""), (), self.veiled)))
        self.settle()
        cover = Cover(r, calls, self.veiled, rows[n + 1:])
        out, names, shut, ms = [], {}, False, lambda t: round(1000 * (t - r.at))
        for c in (c for q in rows[:n:-1] for c in q.calls if not cover.shuts(c.windows)):           # a number can be one it was told in an earlier request
            names.update(controls(c.text))
        for c in calls:
            names.update(controls(c.text))
            shut = shut or cover.shuts(c.windows)           # the questions after it tell what was read and done there
            answer, to = "".join(c.out), c.what["to"]
            out.append(dict(kind="call", at=ms(c.at), first=c.first and round(1000 * (c.first - c.at)), ms=c.end and round(1000 * (c.end - c.at)), role=c.what["role"], model=cover(parts.called(c.what["model"])), to=to, after=bool(r.over and c.at > r.over),
                            ahead=c.at < r.at, chars=len(c.text), known=c.known, rules=c.what["rules"], dropped=c.dropped, wrong=wrong(c.wrong), unsent=c.kept, shut=shut,
                            picture=not shut and c.picture or "", pictured=c.seen, sent=[] if shut else [dict(p, lines=[cover(x) for x in p["lines"]]) for p in pieces(c.text)],
                            got=[] if shut else [cover(x) for x in (sentences(answer, names) if c.what["role"] == "plan" else answer.strip().split("\n"))]))
        shut = shut or cover.shuts(r.windows)
        for at, kind, f, windows in marks:
            if kind == "step":
                out.append(dict(kind=kind, at=ms(at), text=(kind_of(f.get("text")) or "Something") + " in a private window" if shut else cover(f.get("text")), ok=bool(f.get("ok")), ms=f.get("ms")))
            elif kind == "hold":
                out.append(dict(kind=kind, at=ms(at), text=HIDDEN if shut else cover(f.get("what"))))
            elif kind == "answer":
                out.append(dict(kind=kind, at=ms(at), text="You said yes" if f.get("yes") else "You said no"))
            elif kind == "away":
                out.append(dict(kind=kind, at=ms(at), text=cover(f.get("why"))))
            elif kind == "voice":
                out.append(dict(kind=kind, at=ms(at), text=HIDDEN if shut or cover.shuts(windows) else cover(f["text"])))
        out.sort(key=lambda x: x["at"])
        return dict(n=n, of=len(rows), live=not r.over, goal=cover(r.goal), who=cover(r.who), when=r.wall, status=r.status, say=HIDDEN if shut and r.say else cover(r.say), ms=r.ms, attempts=attempts, left=r.left, parts=out, report=report(r, calls, marks, attempts), agents=self.hired(cover))

    def hired(self, cover):
        """The background agents, the newest first: who, for what, and how much each was sent. All of it only when he opens one."""
        with self.lock:
            return [dict(id=a.id, name=HIDDEN if a.job.private else cover(a.job.name), when=a.wall, live=a.job.ended is None, sent=a.sent, chars=a.chars, model=parts.called(a.job.model), shut=a.job.private) for a in self.agents[::-1]]

    def one(self, id):
        """All that is kept of one of them, ready for the page."""
        with self.lock:
            a, rest = next((a for a in self.agents if a.id == id), None), list(self.list)
            rows = list(a.rows) if a else []
        if a is None or a.job.private:
            return dict(id=id, rows=[], left=0)
        cover, out = Cover(Request(a.job.ask), [Call(None, x["text"], None, 0, ({}, {})) for x in rows], self.veiled, rest), []
        calls = {x["of"]: x["text"] for x in rows if x["kind"] == "asked"}
        for x in rows:
            shut = x["kind"] == "back" and cover(calls.get(x["of"], "")) == HIDDEN           # it asked for a page of a site that is private by now
            out.append(dict(kind=x["kind"], at=round(1000 * (x["wall"] - a.wall)), chars=x["chars"], text=HIDDEN if shut else "\n".join(map(cover, x["text"].split("\n")))))
        return dict(id=id, rows=out, left=a.left)


# ---- what must not be seen ----------------------------------------------------
def veiled(hwnd):
    """Is this a private window of a browser? Chrome says so only in the name of the part that holds its whole content, Firefox in the title. One that is gone before anybody looked counts as private.
    This looks every time. Everybody else asks BOOK.shut(), which remembers it."""
    import page                                         # here, because it needs brain.py by way of others
    try:
        pid, h = page.native.w.DWORD(), page.native.w.HWND(hwnd)
        if not page.native.u.GetWindowThreadProcessId(h, page.native.c.byref(pid)):
            return True
        a, fox = page.client(), page.native.kind(hwnd) == "MozillaWindowClass"
        if not fox and not (page.modern(hwnd) and privacy.program(pid.value).casefold() in reflex.BROWSERS):
            return page.modern(hwnd) and not page.u.IsHungAppWindow(h) and cousin(a, hwnd)          # an app that hangs would hold up whoever asks
        root = a.ElementFromHandle(hwnd)
        return foxed(root.CurrentName or "") if fox else secret(a, root, hwnd, privacy.program(pid.value).casefold())
    except Exception:
        return True


def cousin(a, hwnd):
    """Is it a private window of a browser made from Chrome that nobody listed (Thorium, Comet, Yandex)? The part that holds its whole content is called as in Chrome, and no other app has one like it.
    Only where it says so in words: most windows that come here are no browsers, and those stay as open as they were."""
    try:
        kids = a.ElementFromHandle(hwnd).FindAll(2, a.CreateTrueCondition())
        name = next((k.CurrentName or "" for k in map(kids.GetElement, range(kids.Length)) if (k.CurrentClassName or "").endswith("BrowserRootView")), "")
        return bool(INSIDE.search(name))
    except Exception:
        return False


def secret(a, root, hwnd, app):
    """The same for the browsers made from Chrome. Each one has the name that tells it in a part of its own, and Vivaldi has a badge beside its address field instead."""
    import page
    kids = root.FindAll(2, a.CreateTrueCondition())
    kids = {k.CurrentClassName or "": k.CurrentName or "" for k in map(kids.GetElement, range(kids.Length))}
    if app == "vivaldi.exe":
        for wait in (0, .1, .2, .4, .8):                # it describes itself only once somebody asks
            time.sleep(wait)
            if bar := page.field(hwnd):
                break
            page.wake(hwnd)
        while bar and "toolbar-mainbar" not in (bar.CurrentClassName or ""):
            bar = a.RawViewWalker.GetParentElement(bar)
        found = bar.FindAllBuildCache(4, a.CreateTrueCondition(), a.raw)       # no bar at all: nobody knows, so it counts as one
        return any("PrivateWindowIndicator" in (found.GetElement(i).CurrentClassName or "") for i in range(found.Length))
    if app == "opera.exe":
        return " - Opera" not in kids["RootView"] or marked(kids["RootView"])
    return marked(next((n for k, n in kids.items() if k.endswith("BrowserRootView")), None) or root.FindFirst(4, a.CreatePropertyCondition(30012, "BrowserRootView")).CurrentName or "")         # 30012: the name of its class


def marked(name, words=WORDS):
    """Does a browser's window say that it is private? A profile can be called "Work (Berlin)", so brackets count only behind the browser's own name."""
    end = re.split(r" [-\u2013\u2014] ", name)[-1]
    return not name.strip() or "[InPrivate" in name or bool(words.search(end) or BRAND.match(end))


def foxed(name):
    """The same for the title of a Firefox window: "News \u2014 Mozilla Firefox" is a usual one."""
    *front, end = re.split(r" [-\u2013\u2014] ", name.strip())
    if marked(name) or front and front[-1] == "Anonymn\u00ed prohl\u00ed\u017een\u00ed":
        return True
    return not FOX.fullmatch(end) and bool(NEAR_FOX.search(end) or front and FOX.fullmatch(front[-1]) and "Thunderbird" not in end)


class Cover:
    """Takes out of a line what nobody should find there: secrets, and whatever belongs to an app or a site that is private by now."""

    def __init__(self, r, calls, veils, before=()):
        self.veils, self.gone, self.titles = veils, set(), set()
        for line in (r.goal, *(line for c in calls for line in c.text.split("\n"))):            # "my password is ...": that word is not shown in the model's answer either
            lost = {w.strip("\"'.,;:!?[]{}") for w in set(line.split()) - set(privacy.scrub(line).split())}
            self.gone |= {w for w in lost if len(w) > 3 and (line is r.goal or re.search(r"\d", w))}      # on a page also ordinary words stand beside "password"
        privacy.names.all()
        self.names = [(words, home) for _, _, words, home, joined in privacy.names.tests if len(joined) > 2]
        for q in before:                                # what was done in a private window comes back in the next request, as what was said and done before
            if any(self.shuts(c.windows) for c in q.calls) or self.shuts(q.windows):
                self.titles |= {q.say, *(m[2].get("text") for m in q.marks if m[1] == "step")}
        for h, (_, title, _) in (x for c in calls for x in c.windows[0].items()):
            if self.veils.get(h, True) is not False:
                self.titles.add(title)
        for c in (*calls, *(c for q in before for c in q.calls)):          # of a large window the model may have got only the changes this time, and know a title from before
            for line in c.text.split("\n"):
                if row := listed(line):
                    if self.veils.get(c.windows[1].get(row["window"]), False) is not False:
                        self.titles |= {row.get("title"), *(row.get("tabs") or {}).values()}
        self.titles = {x for t in self.titles if t and str(t).strip(" .") and t != HIDDEN for x in (str(t), json.dumps(str(t), ensure_ascii=False)[1:-1])}

    def shuts(self, windows):
        """Was one of these windows a private one?"""
        return any(self.veils.get(h, True) is not False or privacy.names.hides(*x) for h, x in (windows or ({}, {}))[0].items())

    def __call__(self, line):
        line = str(line or "")
        for title in sorted(self.titles, key=len, reverse=True):
            line = line.replace(title, HIDDEN) if len(title) > 7 else re.sub(rf"(?<!\w){re.escape(title)}(?!\w)", HIDDEN, line)
        if self.names and any(words.search(privacy.flat(line)) or home and home in line.casefold() for words, home in self.names):
            return HIDDEN
        for w in self.gone:
            line = line.replace(w, privacy.GONE)
        return privacy.scrub(line)


# ---- for people ----------------------------------------------------------------
def listed(line):
    """A window in the list of open ones, or nothing."""
    line = SIGN.sub("", line)
    try:
        row = json.loads(line) if line.startswith('{"window":') else None
    except ValueError:
        return None
    return row if isinstance(row, dict) and "app" in row else None


def pieces(text):
    """What a model was sent, taken apart: [{title, size, lines}]."""
    out = []
    for line in text.split("\n"):
        title = next((t for head, t in HEADS if head.match(line)), None)
        if title and not (out and out[-1]["title"] == title) or not out:
            out.append(dict(title=title or "The question", size=0, lines=[]))
        out[-1]["size"] += len(line) + 1
        out[-1]["lines"] += readable(line)
    for p in out:
        while p["lines"] and not p["lines"][-1].strip():
            p["lines"].pop()
    return [p for p in out if p["lines"]]


def readable(line):
    if sign := SIGN.match(line):
        first, *more = readable(line[2:])
        return [sign[0] + first, *more]
    if row := listed(line):
        return [f"{row['window']}: {row['app']}, {row.get('title', '')}" + (" (this one)" if row.get("current") else ""), *(f"    tab {i}: {t}" for i, t in (row.get("tabs") or {}).items())]
    try:
        if line.startswith('{"id":'):
            row = json.loads(line)
            return [f'[{row.pop("id")}] {str(row.pop("role", "")).lower()} {json.dumps(row.pop("name", ""), ensure_ascii=False)}' + "".join(f", {k} {json.dumps(v, ensure_ascii=False)}" for k, v in row.items())]
        if line.startswith("Recent talk: "):
            return [str(x) for x in json.loads(line[13:])]
        if m := re.match(r'(.*?Goal: )("(?:[^"\\]|\\.)*")(.*)', line):
            return [x for x in (json.loads(m[2]), m[3].strip()) if x]
    except (ValueError, TypeError, AttributeError):
        pass
    return [line]


def controls(text):
    """{number: what it is called} in a window as a model got it."""
    out = {}
    for line in (SIGN.sub("", x) for x in text.split("\n") if not x.startswith("- ")):
        try:
            if m := CONTROL.match(line):
                out[int(m[1])] = m[2], json.loads(m[3] or '""')
            elif line.startswith('{"id":'):
                row = json.loads(line)
                out[int(row["id"])] = str(row.get("role", "")).lower(), str(row.get("name", ""))
        except (ValueError, KeyError, TypeError):
            pass
    return out


def understood(answer):
    steps = Steps()
    try:
        return steps.add(answer) + steps.end()
    except Exception:                                   # whatever a model wrote, the page has to come up
        return []


def sentences(answer, names):
    """The steps a model wrote, in words. An answer without any stands as it is."""
    q = lambda x: json.dumps(str(x), ensure_ascii=False)

    def it(step):
        role, name = names.get(step.get("id"), ("", ""))
        return f"{role} {q(name)}" if name else f"{role or 'control'} {step.get('id')}"

    def one(s):
        do = str(s.get("do"))
        told = {"click": lambda: f"Click {it(s)}", "set": lambda: f"{'Add' if s.get('add') else 'Write'} {q(s['value'])} {'to' if s.get('add') else 'in'} {it(s)}", "type": lambda: f"Type {q(s['text'])}", "key": lambda: f"Press {s['keys']}",
                "menu": lambda: "Choose " + " > ".join(map(str, s["path"])), "point": lambda: f"Press {q(s['target'])} in the picture", "scroll": lambda: f"Scroll to {q(s['to'])}" if s.get("to") else f"Scroll {s.get('way', 'down')}",
                "go": lambda: f"Go to {s['url']}", "open": lambda: f"Open {s['app']}", "tab": lambda: f"Go to tab {s['id']}" + (f" of window {s['window']}" if s.get("window") else ""), "window": lambda: f"Go to window {s['window']}",
                "look": lambda: "Look again", "think": lambda: "Leave it to the model for hard questions", "ask": lambda: f"Ask you: {s['say']}", "answer": lambda: f"Say: {s['say']}", "fail": lambda: f"Give up: {s['say']}",
                "done": lambda: "Done" + (f": {s['say']}" if s.get("say") else "") + (f" (to be proved by {json.dumps(s['expect'], ensure_ascii=False)})" if s.get("expect") else "")}.get(do)
        try:
            return told()
        except (KeyError, TypeError):
            return f"Not readable: {do.removeprefix('unreadable ')}" if do.startswith("unreadable") else json.dumps(s, ensure_ascii=False)
    return [one(s) for s in understood(answer)] or [x for x in answer.strip().split("\n") if x]


def wrong(e):
    """What came instead of an answer, in one of a few sentences."""
    if e is None:
        return ""
    kind = type(e).__name__
    return dict(Away="It could not be reached", Refused="It turned the question down", Unchecked="It was not sent, because no verified company was sure to take the picture" if getattr(e, "kept", False) else "No verified company was sure to take it, so it was not sent again").get(kind) or ("It ran out" if re.search(r"(?i)(?:hit|reached) your|out of (?:extra )?usage|usage limit|limit reached|credit balance|no credit left|too much right now", str(e)) else "It is signed out" if re.search(r"(?i)/login|oauth|authenticat|sign(?:ed)? (?:in|out)\b(?! first| to network)", str(e)) else
           "It took too long" if "too long" in str(e) else "It broke off")


# ---- for a report --------------------------------------------------------------
def model(m):
    """Only a recognized prefix. Never search a custom filename or a query string for numbers that look like model sizes."""
    name = re.split(r"[?#]", m["model"], 1)[0].replace("\\", "/").rsplit("/", 1)[-1].casefold().removesuffix(".gguf")
    family = []
    for word in re.split(r"[-_: ]", name, maxsplit=5):
        token = re.fullmatch(r"([a-z]+)?([0-9](?:\.[0-9])?|[1-9][0-9]{0,2}b)?", word)
        if not word or not token:
            break
        if token[1] not in MODELS and not (family and token[1] is None):
            break
        family.extend(x for x in token.groups() if x)
    return " ".join([dict(claude="Claude plan", chatgpt="ChatGPT plan", api="API key", local="local model").get(m["use"], "model"), *family[:5]])


def kind_of(text):
    word = str(text or "").split(" ", 1)[0]
    return word if word.casefold() in DID else ""


def tally(words):
    counts = {}
    for x in words:
        counts[x] = counts.get(x, 0) + 1
    return ", ".join(f"{n} {x}" for x, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])))


def release():
    """Which TerpPilot this is, if the file reads like one."""
    try:
        return v if re.fullmatch(r"\d[\d.]{0,15}", v := parts.version()) else "of an unknown version"
    except (OSError, ValueError):
        return "of an unknown version"


def report(r, calls, marks, attempts=None):
    """The same request for somebody who has to find the fault. Every word in it is written here or comes from the lists at the top: nothing of his can be left in by mistake."""
    s, at = parts.shown(), lambda t: f"{t - r.at:+7.2f} s  "
    small = f" Small jobs: {model(s['helper'])}." if s.get("helper") else ""
    known = {*FORMS.split("|"), "undo", "pc", "timer", "remember", "forget", "feedback", "sys", "draw", "agent", "page", "list", "habit"}
    apps = [re.sub(r"\.exe$", "", str(app or "").casefold()) for about in (*(c.windows[0] for c in calls), r.windows[0]) for app, _, _ in about.values()]
    app = next(filter(None, apps), "")
    rows = [(r.at, "began")]
    summary = []
    if attempts and type(r.ms) is int:
        summary.append(f"Task duration {r.ms} ms. Planner attempts {attempts['planner']}. Other model attempts {attempts['other']}.")
    if r.left:
        summary.append(f"Details omitted for {r.left} additional call{'s' if r.left != 1 else ''}.")
    for c in calls:
        text, answer = c.text, "".join(c.out)
        size = ", ".join(f"{p['title'].lower()} {p['size']}" for p in pieces(text))
        roles = tally(role if role in ROLES else "other" for role, _ in controls(text).values())
        slip = [say for rule, say in SLIPS if text.startswith("Problem") and rule.search(text.split("\n", 1)[0])] or (["something did not work"] if text.startswith("Problem") else [])
        rows.append((c.at, f"asked {model(c.what)} ({dict(plan='planning', web='with web search').get(c.what['role'], 'a side question')}), {c.known} questions before it, {len(text)} characters: {size}"
                     + (f"; controls: {roles}" if roles else "") + ("; with a picture" if c.seen else "") + "".join(f"; it was told that {x}" for x in slip)))
        if c.first:
            rows.append((c.first, "its first word"))
        steps = understood(answer) if c.what["role"] == "plan" else []
        rows.append((c.end or time.perf_counter(), "no answer yet" if not c.end else wrong(c.wrong).lower() if c.wrong else f"its answer is complete, {len(answer)} characters" + (", cut off" if c.dropped else "")
                     + (": " + ", ".join(f"{do}" if (do := str(x.get("do"))) in known else "a step that cannot be read" if do.startswith("unreadable") else "another step" for x in steps[:30]) if steps else ": no step in it" if c.what["role"] == "plan" else "")))
    for t, kind, f, _ in marks:
        rows.append((t, dict(step=f"step: {(kind_of(f.get('text')) or 'another kind').lower()}, {'worked' if f.get('ok') else 'did not work'}, {int(f.get('ms') or 0)} ms", hold="waits for a yes", answer="yes" if f.get("yes") else "no", away="the model cannot be reached", voice="the voice was told something", fault=f"why: {f.get('code')}")[kind]))
    if r.over:
        rows.append((r.over, "ended: " + (r.status if r.status in ENDS else "another way")))
    return "\n".join(["What I asked for (please write it here): ", "What went wrong (please write it here): ", "", f"TerpPilot {release()}, one request. No names, addresses or typed text in here.",
                      f"Planning: {model(s['brain'])}. Hard questions: {model(s['thinker'])}.{small} Voice: {s['voice']['use']}. Ears: {s['ears']['use']}." + (f" Spare: {model(s['spare'])}." if s.get("spare") else ""),
                      f"{len(r.goal.split())} words{', from another program' if r.who else ''}. App: {app if app in APPS else 'another one' if app else 'none'}."
                      + ("" if calls else " No model was asked."), *summary, *(at(t) + text for t, text in sorted(rows, key=lambda x: x[0]))])


BOOK = Book()
