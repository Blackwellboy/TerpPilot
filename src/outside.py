"""Other programs may use the PC through TerpPilot: Claude Code, Codex, a script. They ask through terppilot.py; this is the side that decides.
callers.py says which program it is.

What holds for all of them:
- Off until he turns it on in the settings. Only from this PC, and only with the key that is made at that moment.
- Each program is let in by him once, under the name Windows has for it. One that has changed, or whose name nobody can vouch for, is asked about again.
- They go through the same checks as his own requests, and none of their words count as his. So whatever has to be asked is asked, always,
  on the same card, with their name on it. There is no way to answer that card from here.
- He comes first. The moment he wants something, what they are doing ends, and it is not started again by itself.
- They never see TerpPilot's own windows, what it knows about him, or a password manager.
- They take turns, and a check that only waits lets the others work. Two sessions of the same program are two programs.
"""
import difflib
import itertools
import json
import queue
import re
import secrets
import threading
import time

import brain as brains
import effects
import pilot
import native
import parts
import pc
import privacy
import reflex
import sent
import spare
import words
from pilot import DESK, GOING, SYSTEM, TerpPilot, Stop, wording

VERBS = {"look", "act", "check", "task"}
FRAMES = {"back", "forward", "reload", "maximize", "minimize", "restore", "move"}       # of what "pc" can do: only the window's own things
PRIVATE = re.compile(r"1password|bitwarden|keepass|lastpass|dashlane|proton ?pass|nordpass|enpass|authenticator|credential", re.I)
# Where another agent asks its own user for permission. An agent must not press that button for itself.
AGENTS = re.compile(r"claude|codex|cursor|antigravity|chatgpt|copilot|windsurf|grok|devin|terp ?code|^code\.exe|^(?:omp|tern)(?:\.exe)?$|gemini", re.I)
AGENT_SITES = re.compile(r"//(?:[\w-]+\.)*(?:claude\.ai|claude\.com|chatgpt\.com|grok\.com|devin\.ai|gemini\.google\.com|github\.com/settings)\b", re.I)
# A name or local port can only add a question. Neither identifies the caller at the door.
HERMES_T3 = re.compile(r"\b(?:hermes(?:[ _-]?(?:agent|desktop))?|t3[ _-]?code)\b|^t3\.exe$", re.I)
HERMES_T3_SITES = re.compile(r"^(?:t3code[\w-]*://app|https?://(?:app\.t3\.codes\.?(?::\d+)?|(?:localhost\.?|127\.0\.0\.1|\[::1\]):(?:3773|9119|9120)))(?=[/?#]|$)", re.I)
FIRM = effects.GIVES
GUEST = """

These goals do not come from the user but from another program on this PC. It cannot talk to the user, and neither can you: ask means asking that program.
- Do what the goal says and nothing beyond it. "say" goes back to that program: the result it asked for, in one or two sentences, and nothing else you happen to see.
- Not available: think, remember, forget, feedback, undo, timer, sound and media. What needs thought is that program's own job, so answer with what the window shows."""
WAITING, EACH = 9, 4    # requests in line, from everybody together and from one program. app.py has 12 threads for them, so a "stop" always gets one
WHOLE = 4000            # a window with less text than this is always told in full; of a longer one, a program that remembers is told what is new
NEEDS = dict(set="value", type="text", key="keys", menu="path", point="target", open="app", go="url", tab="id", window="window", pc="act")
LET, NOT_YET = "Let it look at your windows and work in them", 600        # after a no, a program may bring that question up again after ten minutes
FILLED = {"Edit", "ComboBox", "Slider", "Spinner", "Document"}


class Later(Exception):
    """This request only waits for something, and somebody else has work to do. It goes on after that."""


def flat(x):
    return " ".join(str(x or "").split()).casefold()


def quoted(x, n=80):
    return json.dumps(str(x)[:n], ensure_ascii=False)


def name(who):
    """How a program is called on his screen. Whoever made it chose the name, so it can not be his, or TerpPilot's."""
    who = " ".join(re.sub(r"[^\w .+-]", " ", words.plain(who)).split())[:24]
    return who if who and not re.search(r"(?i)\b(?:terp|terppilot|terp ?pilot|terp|user|you|me|owner|windows|system|add-on)\b", who) else "Another program"


def seconds(d):
    try:
        return max(0.0, min(float(d.get("seconds") or 0), 20))
    except (TypeError, ValueError):
        return 0.0


# ---- controls by their name -------------------------------------------------
def called(row):
    return row.get("label") or row.get("hint") or ""


def named(rows, step):
    """The controls a program can mean by a name: those with exactly that name, or else those that have it as whole words. Never a password box."""
    want, role = flat(step["name"]), flat(step.get("role"))
    there = {i: flat(called(r)) for i, r in rows.items() if not r.get("is_password") and r["role"] != "TitleBar" and role in ("", flat(r["role"])) and (step.get("do") != "set" or r["role"] in FILLED)}
    hits = [i for i, t in there.items() if t == want] or [i for i, t in there.items() if re.search(rf"(?<!\w){re.escape(want)}(?!\w)", t)]
    for better in (lambda r: r["role"] != "Text", lambda r: r.get("enabled") is not False):       # not the words next to a button, and not its greyed out twin
        hits = [i for i in hits if better(rows[i])] or hits
    return hits


def telling(window, i):
    """What a control says right now."""
    r = window.rows[i]
    out, value = dict(id=i, role=r["role"], name=called(r)[:160]), r.get("value")
    if r["role"] in FILLED and r.get("el") is not None:
        value = window.value_of(r)              # all of it; the row has only the beginning
    if (value not in (None, "") or r["role"] in FILLED) and not r.get("is_password"):
        out["value"] = str(value or "")
    if r.get("selected") is not None:
        out["selected"] = bool(r["selected"])
    if r.get("enabled") is False:
        out["enabled"] = False
    return out


def cut(x, most):
    """A long text by its beginning and its end. What is left out is said."""
    return x if not isinstance(x, str) or len(x) <= most else f"{x[:most // 2]} ... ({len(x) - most // 2 * 2} more characters) ... {x[-(most // 2):]}"


def sight(window):
    """How a window is right now. The description cuts long texts short, so what changed at the end of one is only in the text."""
    return window.describe(), window.text


def holds(window, d, before=None):
    """Are these words there, or gone, in the window or in the control with that name? With neither: is the control there, or is anything different from before?"""
    if not d.get("name"):
        asked = [{k: str(d[k])} for k in ("shows", "gone") if d.get(k)]
        return all(map(window.holds, asked)) if asked else before is None or sight(window) != before
    controls = [telling(window, i) for i in named(window.rows, d if d.get("role") else dict(name=d["name"]))]
    says = flat(" ".join(f"{t['name']} {t.get('value', '')}" for t in controls))
    return (not d.get("shows") or flat(d["shows"]) in says) and flat(d["gone"]) not in says if d.get("gone") else bool(controls) and flat(d.get("shows")) in says


# ---- requests -----------------------------------------------------------------
class Job(queue.Queue):
    """One request. The work thread treats it like the way back of a typed request: what comes of it is put in."""

    def __init__(self, caller, verb, ask):
        super().__init__()
        self.caller, self.who, self.verb, self.ask, self.id = caller, name(caller.name), verb, ask, secrets.token_hex(4)
        self.me, self.call = owner(caller.key, ask), str(ask.get("call") or "")
        self.text = str(ask.get("goal") or "") if verb == "task" else "; ".join(str(s.get("do")) for s in ask.get("steps") or []) if verb == "act" else verb
        self.state, self.result, self.done, self.halted, self.at = "in line", None, threading.Event(), False, time.time()
        self.turn, self.until, self.before = threading.Event(), None, None      # its turn is over; a check: until when, and how the window was
        self.refused = False                    # a refusal can also finish as stopped
        self.ran, self.news, self.told, self.wants = [], [], threading.Condition(), ""

    def put(self, r):
        with self.told:
            if self.done.is_set():
                return
            self.result, self.state = r, r["status"]
            if self.refused:
                # Status checks need the final receipt, not the rejected request.
                self.ask, self.text, self.wants, self.ran, self.news = {}, "", "", [], []
            self.done.set()
            self.turn.set()
            self.told.notify_all()

    def tell(self, text):
        """Something happened that the program can hear about while it waits."""
        with self.told:
            self.news.append(text)
            self.told.notify_all()

    def hear(self, wait, heard=None):
        """Until it is over. With `heard`, also until there is more news than that."""
        with self.told:
            self.told.wait_for(lambda: self.done.is_set() or heard is not None and len(self.news) > heard, wait)

    def step(self, step, ok, name=None, **_):
        """A step ran, or did not."""
        self.ran.append((step, ok, name))
        if ok:
            what = name or next((step[k] for k in ("target", "keys", "app", "url", "act", "way", "path") if step.get(k)), "")
            n = sum(ok for _, ok, _ in self.ran)
            self.tell(f"{n}{' of ' + str(len(self.ask['steps'])) if self.verb == 'act' else ''}: {step['do']} {quoted(what) if what else ''}".strip())


def owner(who, ask):
    """Whose request it is. Two sessions of Claude Code have the same name, but not the same windows in mind."""
    return (who, ask["client"]) if ask.get("client") else who


class Jobs(queue.Queue):
    """The requests for the work thread. His own ones end whatever another program is doing."""
    first = staticmethod(lambda: None)

    def put(self, item, *more):
        if not isinstance(item[3], Job):
            self.first()
        super().put(item, *more)


class Given:
    """Stands where the brain stands, but only hands on the steps that the other program wrote.
    A control given by its name is looked up when its step is due, in the window as it is by then."""
    long, name, given, kill = 10 ** 9, "steps", True, staticmethod(lambda: None)

    def __init__(self, steps, seen, job):
        self.steps, self.seen, self.job = list(steps), seen, job
        self.went, self.ran, self.before, self.over = False, False, None, False     # opened something else; ran any step; how the window was at first; has it been read since the last step

    def ask(self, text, on_text=None, picture=None):
        trouble = re.match(r"Problem: (.*?)\. The steps after it did not run\.\n", text, re.S)
        out, why, moved = [], trouble and trouble[1], False
        if self.before is None:
            self.before = sight(self.window()) if self.window() else ("", "")
        while self.steps and not why and not self.job.halted:
            s = self.steps[0]
            if out and (s["do"] == "wait" or s.get("add")):
                break                           # first what comes before it
            if s["do"] == "wait":
                why = self.wait(s)
            elif s.get("id") is not None and s["do"] not in GOING:
                why = self.moved(s["id"])
                out = [] if why else out        # then none of them run, not even the ones before it
            elif s["do"] in ("click", "set"):
                if moved:
                    break                       # what runs before it can change the window: look again first
                id, why = self.find(s, 0 if out else 3 if self.ran else .5)
                if why and out:                 # perhaps it is there once the ones before it have run
                    why = None
                    break
                s = dict({k: v for k, v in s.items() if k not in ("name", "role")}, id=id)
            if why:
                break
            self.steps.pop(0)
            self.ran = True
            if s["do"] != "wait":
                out.append(s)
                moved = moved or s["do"] != "set"
            if s["do"] in GOING:                # opens something else, so what comes after it is a round of its own
                self.went = True
                break
        self.over = not out
        if not out:
            out = [dict(do="fail", say=why) if why else dict(do="answer", say="")]
        elif out[-1]["do"] not in GOING:
            out.append(dict(do="look"))
        on_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in out))

    def moved(self, id):
        """Is that id still the control it was when the other program looked?"""
        if self.went:
            return "the ids belong to the window from before; give the name of the control, or look at the new window first"
        was, now = self.seen.get(id), self.window() and self.window().rows.get(id)
        if was is None:
            return f"there was no control with id {id} when you looked; look first"
        if now is None or wording(now) != was:
            return "the window changed since you looked, so that step was not done; look again"

    def until(self, wait, test):
        """Read the window until the test holds, the time is over or he said stop. Gives why it cannot be read, if so."""
        end = time.perf_counter() + wait
        try:
            while not test() and time.perf_counter() < end and not self.job.halted:
                time.sleep(.1)
                self.window().read()
        except Stop:
            return "the window is closed, or cannot be read any more"

    def find(self, s, wait):
        """The id of the one control with that name, or why there is none. What a click brings up can take a moment."""
        w, hits = self.window(), []
        if w is None:
            return None, "there is no window in front; open an app first"

        def there():
            hits[:] = named(w.rows, s)
            return len(hits) == 1 and w.rows[hits[0]].get("enabled") is not False
        why = self.until(wait, there)
        if why or len(hits) == 1:               # a greyed out one is told by the step itself
            return hits[0] if hits else None, why
        told = lambda i: f"{w.rows[i]['role']} {quoted(called(w.rows[i]))} (id {i})"
        if hits:
            return None, f"{len(hits)} controls fit {quoted(s['name'])}: {', '.join(map(told, hits[:6]))}{' and more' if len(hits) > 6 else ''}. Use the id"
        labels = {flat(called(r)): i for i, r in w.rows.items() if called(r) and not r.get("is_password") and (s["do"] != "set" or r["role"] in FILLED)}
        near = difflib.get_close_matches(flat(s["name"]), labels, 3, .6) + [t for t in labels if set(flat(s["name"]).split()) & set(t.split())]
        return None, f"there is no {'field' if s['do'] == 'set' else 'control'} {quoted(s['name'])}" + (f"; there is {', '.join(told(labels[t]) for t in list(dict.fromkeys(near))[:3])}" if near else "")

    def wait(self, s):
        """Wait in the middle of the steps. Gives why it was in vain."""
        w = self.window()
        if w is None:
            return "there is no window in front to wait for"
        was, yes = sight(w), []

        def there():
            yes[:] = [1] if holds(w, s, was) else []
            return yes
        why = self.until(seconds(s) or 5, there)
        wanted = [f"{quoted(s[k])} {how}" for k, how in (("shows", "did not come up"), ("gone", "did not go away")) if s.get(k)] or s.get("name") and [f"there is no control {quoted(s['name'])}"]
        return why or (None if yes or not wanted else "waited, but " + " and ".join(wanted))        # with nothing asked for it only gives the window time


class Outside:
    def __init__(self, session):
        self.s, self.seen, self.known, self.line, self.turns = session, {}, {}, [], {}
        self.now, self.brain, self.goals, self.lock = None, None, 0, threading.Condition()
        self.here, self.nos = set(), {}         # who may come in until it closes; whom he said no to, and until when that holds
        self.cancelled = {}                    # a Stop can arrive before the original HTTP request
        self.planner_owner = None
        session.jobs.first = self.make_way
        threading.Thread(target=self.feed, daemon=True).start()

    # ---- the door ---------------------------------------------------------
    def ask(self, d, caller):
        """One call from another program. Gives an answer after `wait` seconds at the latest; a longer job is asked about again by its number.
        With `heard`, a count of the news it had, it also gives one as soon as there is more."""
        verb = str(d.get("verb"))
        if caller is None:
            return dict(status="fail", say="Windows does not say which program this is, so it is not let in.")
        try:
            wait = max(0.0, min(float(d.get("wait", 45)), 55))
        except (TypeError, ValueError):
            wait = 45.0
        for field in ("client", "call", "job"):
            if field in d and (not isinstance(d[field], str) or not d[field].strip() or len(d[field]) > 256):
                return dict(status="fail", say=f"Invalid {field}.")
        me, heard = owner(caller.key, d), d["heard"] if isinstance(d.get("heard"), int) else None
        if verb == "stop":
            return self.stop(me, d.get("call", ""), job=d.get("job"))
        if verb == "check" and d.get("job"):
            job = self.known.get(str(d["job"]))
            if job is None or job.me != me:
                return dict(status="fail", say="There is no such job.")
        else:
            wrong = self.wrong(verb, d)
            if wrong:
                return dict(status="fail", say=wrong)
            if native.locked():
                return dict(status="fail", say="The PC is locked. Nothing was done.")
            job = Job(caller, verb, d)
            with self.lock:
                if job.call and self.cancelled.get((me, job.call), 0) > time.monotonic():
                    return dict(status="stopped", say="Stopped before it began.")
                busy = [j for j in self.known.values() if not j.done.is_set()]
                if len(busy) >= WAITING or sum(j.me == me for j in busy) >= EACH:
                    return dict(status="busy", say="Too much is waiting already. Try again later.")
                while job.id in self.known:
                    job.id = secrets.token_hex(4)
                self.known[job.id] = job
                for old in [k for k, j in self.known.items() if j.done.is_set() and time.time() - j.at > 1800]:
                    del self.known[old]
                self.line.append(job)
                self.lock.notify_all()
        job.hear(wait, heard)
        return self.tell(job, heard)

    def wrong(self, verb, d):
        """What can be said before anything runs."""
        if verb not in VERBS:
            return "The verbs are look, act, check, stop and task."
        if verb == "task" and not (isinstance(d.get("goal"), str) and 0 < len(d["goal"].strip()) <= 4000):
            return "A task needs a goal in plain words, up to 4,000 characters."
        if verb == "act":
            steps = d.get("steps")
            if not isinstance(steps, list) or not 0 < len(steps) <= 20 or not all(isinstance(s, dict) for s in steps):
                return 'act needs a list of 1 to 20 steps, such as [{"do":"click","name":"Save"}].'
            for s in steps:                     # some models write a number as text
                s.update({k: int(s[k]) for k in ("id", "window") if isinstance(s.get(k), str) and re.fullmatch(r"[0-9]{1,9}", s[k])})
                s.pop("say", None)              # to the planner that means "and this was all", and the steps after it would be dropped
            return next((f"Nothing ran, because of step {n}: {why}." for n, s in enumerate(steps, 1) if (why := s.get("do") != "wait" and self.barred(s) or self.lacks(s))), None)

    @staticmethod
    def lacks(s):
        """What is missing in a step."""
        do, id = s["do"], s.get("id")
        if id is not None and type(id) is not int:
            return f'{do} needs a number as "id"; the words on a control go into "name"'
        if do in ("click", "set") and id is None and not (isinstance(s.get("name"), str) and s["name"].strip()):
            return f'{do} needs "name", the words on the control, or its "id" from the last look'
        if s.get(NEEDS.get(do, "do")) in (None, [], "" if do != "set" else None):
            return f'{do} needs "{NEEDS[do]}"'
        if do == "menu" and not isinstance(s["path"], list):
            return 'menu needs its "path" as a list, such as ["File","Export"]'
        if do == "scroll" and s.get("way", "down") not in ("up", "down", "top", "bottom"):
            return "scroll goes up, down, top or bottom"

    def tell(self, job, heard=None):
        news = dict(news=job.news[heard:], heard=len(job.news)) if heard is not None else {}
        if job.done.is_set():
            return dict(job.result, **news)
        now = self.now
        say = dict([("in line", f"{now.who} comes first." if now and now.me != job.me else "Something else comes first."),
                    ("waiting for the user", f"The user has to say yes or no on their own screen{': ' + job.wants if job.wants else ''}. Nobody else can.")]).get(job.state, "Still at it." + (f" So far {job.news[-1]}." if job.news else ""))
        return dict(status=job.state, job=job.id, say=f'{say} Ask again with check and job "{job.id}".', **news)

    def stop(self, me, call="", *, job=None):
        """A bare Stop applies to this channel. A resumed check names one job, not a call tag."""
        with self.lock:
            mine = [j for j in self.known.values() if j.me == me and not j.done.is_set()
                    and (j.id == job if job is not None else call in ("", j.call, j.id))]
            if not mine and job is None and re.fullmatch("[0-9a-f]{12}", call):
                # An abandoned MCP worker can submit after Stop. Keep only generated call tags
                # for a little longer than the client's 70 second HTTP timeout, never the goal.
                now = time.monotonic()
                self.cancelled = {k: end for k, end in self.cancelled.items() if end > now}
                if len(self.cancelled) >= 256:
                    self.cancelled.pop(next(iter(self.cancelled)))
                self.cancelled[me, call] = now + 90
        for j in mine:
            self.end(j)
        return dict(status="done", say=f"Stopped {len(mine)}." if mine else "Nothing of yours was running.")

    def end(self, job):
        with self.lock:
            if job.done.is_set():
                return
            job.halted = True
            if job is not self.now:
                return job.put(dict(status="stopped", say="Stopped before it began."))
            guest, p = self.s.terppilot, self.s.pending
        if guest and guest.guest is self:
            guest.halted = True
            if p and p.get("who") == job.who and p.get("job") and not p.get("lent"):
                self.s.answer(False, "stopped", p)

    def make_way(self):
        """He wants something, so he gets the PC."""
        if current := self.now:
            self.end(current)

    # ---- one after the other, and never in his way ------------------------
    def feed(self):
        s = self.s
        for n in itertools.count(1):
            with self.lock:
                while not self.line:
                    self.lock.wait()
                job = min(self.line, key=lambda j: self.turns.get(j.me, 0))     # whoever had the PC longest ago
                self.line.remove(job)
            while not job.done.is_set() and not self.free(job.verb in ("look", "check") and self.known_to_him(job.caller)):
                time.sleep(.05)
            with self.lock:
                if job.done.is_set():
                    continue
                # Stop must see either the queued job or this reservation. Never clear
                # a queued cancellation's wakeup after it has finished the job.
                job.turn.clear()
                self.now = job
            self.turns.pop(job.me, None)
            self.turns[job.me] = n
            if len(self.turns) > 40:
                self.turns.pop(next(iter(self.turns)))
            # The worker reads the goal from job. Its last queue tuple can outlive the request.
            s.jobs.put((s.epoch, job.verb, [], job))
            job.turn.wait()
            with self.lock:
                self.now = None

    def free(self, only_looks):
        s = self.s
        if s.terppilot is None or s.active or s.pending or s.trying or not s.jobs.empty():
            return False
        return only_looks or not s.dictation.on and (s.state != "live" or not (s.ears.talking or s.speaking or s.playing) and time.perf_counter() - s.wrote > 1.5)

    def visit(self, job):
        """On the work thread, in place of a request of his. His planner is set aside meanwhile, with all it knows."""
        def blocked():
            if job.halted:
                return dict(status="stopped", say="Stopped before it began.")
            if native.locked():
                return dict(status="fail", say="The PC is locked. Nothing was done.")

        if job.done.is_set():
            return
        if no := blocked():
            return job.put(no)
        s, own, more, start = self.s, self.s.terppilot, self.s.desktop.more, time.perf_counter()
        before = getattr(own.past, "last", 0)

        def seen(kind, **f):
            s.on_step(kind, **f)
            if kind == "step":
                job.step(**f)
        g = TerpPilot(s.hands, None, lambda what, chosen: self.approve(job, what, chosen), seen)
        g.host, g.roll, g.clear, g.services, g.guest, g.past = s.host, own.roll, own.clear, own.services, self, own.past      # one list, so "undo that" is about whatever changed last
        g.gone = lambda epoch=s.job[0]: job.halted or epoch != s.epoch         # as it was when the job was handed in
        try:
            s.terppilot = g                        # so the question belongs to this request, and not to one of his that he stopped before
            no = self.let_in(job) or blocked()
        except Exception as e:                  # the work thread has to live on
            s.log("note", text=f"outside: {e!r}"[:300])
            no = dict(status="error", say="Something broke inside TerpPilot.")
        finally:
            s.terppilot = own
        if no:
            job.refused = True
            self.note(job, no, 0, admitted=False)
            return job.put(no)
        shown = f"{job.who}: {job.text}"[:300]
        s.desktop.more, job.state = None, "running"
        if job.verb in ("act", "task"):
            s.terppilot, s.active = g, shown
            sent.BOOK.begin(job.text, job.who)
            s.push(t="working", text=shown)
        try:
            r = getattr(self, job.verb)(job, g)
        except Later:
            s.desktop.more, job.state = more, "in line"
            with self.lock:
                self.line.append(job)
            return job.turn.set()
        except Stop as e:
            r = dict(status="fail", say=str(e))
        except Exception as e:
            s.log("note", text=f"outside: {e!r}"[:300])
            r = dict(status="error", say=brains.plainly(e) if isinstance(e, (brains.Down, brains.Refused)) else "Something broke inside TerpPilot.")
        s.terppilot, s.desktop.more, s.active = own, more, None
        g.halted, g.guest, g.approve, g.emit, g.goal = False, None, own.approve, own.emit, ""       # the way back runs with these hands too, and then it is him who asked
        took = round(1000 * (time.perf_counter() - start))
        if r["status"] == "declined":
            job.refused = True
        if job.halted or r["status"] == "stopped":
            n = len(g.steps) if job.verb in ("act", "task") else 0
            r = dict(status="stopped", say="The user needed the PC, or stopped this. " + (f"{n} step{'s' * (n != 1)} had already run. Look before you go on." if n else "Nothing was changed."), **(dict(steps=self.proof(job)) if n else {}))
        if job.verb in ("act", "task"):         # the program is told what to do next, he only what happened
            # A declined task's title can contain the whole guest request.
            hidden = job.verb == "task" and job.refused
            sent.BOOK.over(privacy.GONE if hidden else job.text, r["status"], "" if hidden else r["say"], took)
            ran = f"{r.get('ran', 0)} step{'s' * (r.get('ran', 0) != 1)} done"
            s.push(t="result", status=r["status"], text=f"{job.who}: {dict(done=ran if job.verb == 'act' else '', stopped='stopped').get(r['status']) or r['say'] or 'done'}"[:300], ms=took, **s.offers(before, True), **(dict(ran=True) if job.verb == "act" and r["status"] == "done" else {}))       # ran: the steps did, nobody looked what came of it
        self.note(job, r, took, admitted=not job.refused)
        job.put(r)

    def approve(self, job, what, chosen):
        job.state, job.wants = "waiting for the user", str(what)[:200]
        job.tell(f"waiting for the user's own yes: {job.wants}")
        try:
            yes = not job.halted and self.s.approve(what, chosen, job.who)
            if not yes:
                job.refused = True
            return yes
        finally:
            job.state = "running"

    def note(self, job, r, took, *, admitted):
        """Without permission keep the caller and outcome, never the program's own text."""
        try:
            self.s.data.mkdir(parents=True, exist_ok=True)
            path = self.s.data / "agents.jsonl"
            if path.exists() and path.stat().st_size > 2_000_000:
                path.replace(path.with_suffix(".old.jsonl"))
            with open(path, "a", encoding="utf-8", errors="replace") as f:       # half an emoji, where a script cut its goal off: the work is done by now, and must not be told as broken
                says = str(job.ask.get("who") or "")[:40] if admitted else ""
                asked = privacy.scrub(job.text)[:300] if admitted else ""
                f.write(json.dumps(dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), who=job.who, says=says, verb=job.verb, asked=asked, status=r["status"], ms=took), ensure_ascii=False) + "\n")
        except OSError as e:
            self.s.log("note", text=f"agents.jsonl: {e}")

    # ---- who they are -----------------------------------------------------
    def book(self):
        """The programs he let in. A file that makes no sense lets nobody in."""
        try:
            kept = json.loads((self.s.data / "callers.json").read_text("utf-8"))
            return kept if isinstance(kept, dict) else {}
        except (OSError, ValueError):
            return {}

    def known_to_him(self, caller):
        return caller.key in self.here or caller.lasting and caller.key in self.book()

    def let_in(self, job):
        """Asks him about a program that is new here. Gives what it is told when it may not come in."""
        c = job.caller
        if self.known_to_him(c):
            return None
        same = c.key if c.lasting else c.where  # one that is never the same twice cannot ask again by starting anew
        if time.time() > self.nos.get(same, 0):
            start = time.perf_counter()
            yes = self.approve(job, LET + ("" if c.lasting else ", until it closes"), "")
            if job.halted:
                return dict(status="stopped", say="The user needed the PC, or stopped this. Nothing was changed.")
            if yes and native.locked():
                return dict(status="fail", say="The PC is locked. Nothing was done.")
            if yes and key(self.s.data):        # he can have switched all of it off meanwhile
                if not (c.lasting and trust(self.s.data, c)):       # what stands in the list holds as long as it stands there, and no longer
                    self.here.add(c.key)
                return None
            self.nos[same] = time.time() + (NOT_YET if self.s.answered > start else 30)        # no answer at all: he was not there
        return dict(status="declined", say="The user has not let this program in, so nothing was done. Do not ask again by yourself; tell the user.")

    def about(self, job):
        """What stands under its question: who made it and where it lies, by Windows. The first time also what it calls itself."""
        c = job.caller
        if self.known_to_him(c):
            return c.where.split("\n")[0 if c.signed else -1]
        says = words.shown(job.ask.get("who") or "")[:40]
        return c.where + (f"\nIt calls itself \u201c{says}\u201d" if says and flat(says) != flat(job.who) else "")

    def forget(self):
        self.here, self.nos = set(), {}

    # ---- what they may do -------------------------------------------------
    def barred(self, step):
        """Why another program may not use this step, or nothing."""
        do = str(step.get("do"))
        if do == "open" and PRIVATE.search(str(step.get("app"))) or do in ("window", "tab") and any(
                self.secret(x["window_id"], x["app_name"], x["title"]) for x in self.s.desktop.windows() if self.s.desktop.numbers[x["window_id"]] == step.get("window")):
            return "that window is private"
        if do in pilot.ACTIONS or do in GOING:
            return None
        if do == "pc":
            return None if str(step.get("act")).replace("_", " ") in FRAMES else f"other programs may not use {step.get('act')!r}"
        host = self.s.host.owner(do)
        return None if host and do in getattr(host, "OPEN", ()) else f"other programs have no step {do!r}, only {', '.join(sorted(pilot.ACTIONS | GOING | {'pc', 'wait'}))}"

    def risk(self, step, window):
        """What he is asked on top of what he would be asked for his own requests."""
        do, row = step["do"], window.rows.get(step.get("id")) or {}
        self.shown(window)
        label = " ".join(x for x in (pilot.called(row), row.get("seen") and words.plain(row.get("value")), words.plain(step.get("target"))) if x) or words.plain(step.get("keys"))
        app, url = window.app or "", getattr(window, "url", "") or ""
        terminal = getattr(window, "term", None) or pilot.SHELL_APP.search(app)
        if do != "scroll" and (AGENTS.search(app) or AGENT_SITES.search(url) or HERMES_T3.search(app) or HERMES_T3_SITES.search(url)
                               or terminal and HERMES_T3.search(getattr(window, "title", "") or "")):
            return f'{dict(click="Press", key="Press", point="Press").get(do, "Type")} "{pilot.whole(step.get("value") or step.get("text") or label)}" in {window.app or "another agent"}'
        few = 4 if row.get("role") == "Text" and not row.get("seen") else 80        # in a picture of a window its buttons are text as well
        names = {label, str(row.get("label") or step.get("target") or "")}
        if do in ("click", "point") and (row.get("role") != "Edit" or row.get("seen")) and any(len(x) <= 80 and len(x.split()) <= few and FIRM.search(x) for x in names):
            return pilot.whole(label, 160)
        if do == "set" and row.get("role") == "ComboBox" and any(FIRM.search(x) for x in words.readings(str(step["value"]).replace("&", ""))):
            return f"{pilot.whole(words.plain(step['value']), 80)}: {label}"
        if do == "menu" and step.get("id") is not None:
            path = [step["path"]] if isinstance(step["path"], str) else [str(x) for x in step["path"]]
            if any(FIRM.search(x) for x in words.readings(" ".join(path).replace("&", ""))):
                return f'{pilot.whole(words.plain(" > ".join(path)), 160)}: {label}'
        return None

    @staticmethod
    def secret(hwnd, app, title):
        """A password manager, or a private window of a browser."""
        return bool(PRIVATE.search(f"{app} {title}")) or bool(hwnd) and (app.casefold() in reflex.BROWSERS or native.kind(hwnd).startswith(("Chrome_WidgetWin_", "MozillaWindowClass"))) and sent.BOOK.shut(hwnd)

    @staticmethod
    def shown(window):
        """The window, unless it is none of their business. A step before this one can have led there."""
        if Outside.secret((getattr(window, "at", None) or {}).get("window_id"), window.app or "", getattr(window, "title", "")):
            raise Stop("that window is private")
        return window

    def windows(self):
        """The windows other programs may know about."""
        return [x for x in self.s.desktop.windows() if not (self.secret(x["window_id"], x["app_name"], x["title"]) or privacy.names.shut(x["window_id"]))]

    def window(self, job, last=True):
        """The window a request is about: the one it names, the one this program looked at last, or the one in front."""
        d, want = self.s.desktop, job.ask.get("window")
        if want is None:
            found = last and job.me in self.seen and self.seen[job.me][0] or d.current()
        else:
            there, text = self.windows(), flat(want)
            hits = [x for x in there if str(d.numbers[x["window_id"]]) == text] if text.isdigit() else \
                [x for x in there if text == flat(x["title"])] or [x for x in there if text in flat(f"{x['app_name']} {x['title']}")]
            if len(hits) != 1:
                listed = "; ".join(f"{d.numbers[x['window_id']]} {quoted(x['title'], 60)} ({x['app_name']})" for x in (hits or there)[:12])
                raise Stop(f"{len(hits) or 'no'} windows fit {str(want)[:60]!r}; " + (f"use its number: {listed}" if hits else f"open are {listed or 'none'}"))
            found = d.at(hits[0])
        if found is None:
            raise Stop("no window is open in front")
        if not pilot.native.u.IsWindow(pilot.native.w.HWND(found.at["window_id"])):
            raise Stop("that window is closed; look again")
        if not d.allowed(found.at["pid"]):
            raise Stop("that window is private")
        return self.shown(found)

    def nowhere(self, job):
        """Is there no window to begin in? None is in front, or the one that this program used is closed."""
        found = job.me in self.seen and self.seen[job.me][0] or self.s.desktop.current()
        return found is None or not pilot.native.u.IsWindow(pilot.native.w.HWND(found.at["window_id"]))

    def view(self, job, window, whole=False):
        """What a window shows, and remembered, so its ids are only good for as long as they mean the same.
        A program that says it remembers as well gets only what is new in a long one."""
        (now, text), last = sight(self.shown(window)), self.seen.pop(job.me, None)
        self.seen[job.me] = window, {i: wording(r) for i, r in window.rows.items()}, (now, text)
        if len(self.seen) > 40:
            self.seen.pop(next(iter(self.seen)))
        if whole or not job.ask.get("remembers") or len(now) <= WHOLE or not last or last[0].at != window.at or not last[2]:
            return now
        return pilot.changes(last[2][0], now) or now

    # ---- the verbs --------------------------------------------------------
    def look(self, job, g):
        w = self.window(job, last=False)
        w.sees = True
        w.look()
        view, find, say = self.view(job, w, True), flat(job.ask.get("find")), ""
        if find:                                # only the lines with these words, in any order
            self.seen[job.me] = (*self.seen[job.me][:2], None)      # so the program has not seen all of it
            lines = [x for x in view.splitlines()[1:] if not x.startswith("Other text: ")] + [json.dumps(x, ensure_ascii=False) for x in w.labels]
            hits = [x for x in dict.fromkeys(lines) if all(q in flat(x) for q in find.split())]
            view, say = "\n".join(view.splitlines()[:1] + hits[:80]), "" if hits else "Nothing in view has these words. Scrolling can bring up more."
        else:
            open_ = {self.s.desktop.numbers[x["window_id"]] for x in self.windows()}
            view += "\n" + "\n".join(x for x in self.s.desktop.describe(w).splitlines() if not PRIVATE.search(x) and ((row := sent.listed(x)) is None or row["window"] in open_))
        r = dict(status="done", say=say, view=view)
        if job.ask.get("picture") and w.painted and w.bare():       # with the numbers of what has no words
            r["picture"] = w.sight.drawn(w.painted)
        elif job.ask.get("picture"):
            if w.painted:
                w.sight.given = None            # places in the picture of the whole window are not places in the painted part
            r["picture"] = native.photo(self.s.hands, w.at)
        return r

    def act(self, job, g):
        seen, d, steps = self.seen.get(job.me, (None, {})), self.s.desktop, job.ask["steps"]
        first = job.ask.get("window") is None and steps[0]["do"] in GOING and self.nowhere(job)        # opening something needs no window
        w = None if first else self.window(job)
        if w is None or seen[0] is None or seen[0].at != w.at:
            seen = (w, {})
        had = {x["window_id"] for x in d.windows()}
        came = lambda: [dict(window=d.numbers[x["window_id"]], app=x["app_name"], title=x["title"][:100]) for x in self.windows()
                        if x["window_id"] not in had and x["window_id"] != g.window.at["window_id"]]
        g.brain = brain = Given(steps, seen[1], job)
        brain.window = lambda: g.window
        r = g.run(job.text, w, 2 * len(steps) + 3, d)
        if job.halted:                          # he is waiting
            return dict(status="stopped")
        n, done, now, new = len(g.steps), r["status"] in ("answer", "done"), None, []
        try:                                    # how it is now, which saves the next look
            if g.window is not None:
                if not brain.over or not done:
                    hasattr(g.window, "tap") and g.window.settle()
                    g.window.look()
                now, new = sight(g.window), came()
                until = time.perf_counter() + (.8 if done and n and g.steps[-1]["do"] in ("click", "key", "menu", "point") else 0)
                while now == brain.before and not new and time.perf_counter() < until and not job.halted:         # some apps take a moment to react
                    time.sleep(.1)
                    now, new = sight(g.window.look()), came()
        except Stop:                            # it closed
            self.seen.pop(job.me, None)
            now, new = None, came()
        say = f"{n} step{'s' * (n != 1)} ran." if done else f"{r['say']} ({n} of {len(steps)} steps ran)"
        if now is None and g.window is not None:
            say += " That window is closed now."
        elif n and now == brain.before and not new:
            say += " Nothing in the window changed."
        out = dict(status="done" if done else r["status"], ran=n, say=say, steps=self.proof(job, now is not None and g.window))
        if new:
            out["opened"] = new
        if now is not None:
            out["view"] = self.view(job, g.window)
        return out

    def proof(self, job, window=None):
        """The steps that ran, and what the control of each says now: read from the window, not taken from what was asked for."""
        out, alike = [], lambda a, b: re.sub(r"\d+", "", a or "") == re.sub(r"\d+", "", b or "")
        same = max((i for i, (s, *_) in enumerate(job.ran, 1) if s["do"] in GOING), default=0)      # from here on it was this window
        for i, (s, ok, name) in enumerate(job.ran):
            row = {k: v for k, v in s.items() if k in ("do", "id", "keys", "url", "app", "way", "path", "target", "window", "act")}
            if name:
                row["name"] = str(name)[:160]
            if not ok:
                row["failed"] = True
            elif window and i >= same and s["do"] in ("click", "set"):
                here = window.rows.get(s["id"])
                kept = name or all(t["do"] == "set" for t, *_ in job.ran[i:])       # without a name nothing tells whether the rows moved after a click
                same_one = here and (here.get("el") is not None or kept and alike(here.get("label"), name))         # on a page an id is never given to anything else
                hits = [s["id"]] if same_one else [k for k, r in window.rows.items() if name and alike(r.get("label"), name)]
                if len(hits) == 1:
                    says = telling(window, hits[0])
                    row["now"] = {k: cut(v, 300) for k, v in says.items() if k in ("value", "selected", "enabled") or k == "name" and name and v != name[:160]}
                    want, has = flat(s.get("value")), flat(says.get("value"))
                    if s["do"] == "set" and "value" in says and (want not in has if s.get("add") else want != has):
                        row["differs"] = True   # the app made something else of it
                elif name and not hits:
                    row["gone"] = True
            out.append(row)
        return out

    def check(self, job, g):
        """Does the window, or one control in it, show this? Or did anything change? Waits a little for it, and touches nothing."""
        w, d, last = self.window(job), job.ask, self.seen.get(job.me)
        wants, wait = any(d.get(k) for k in ("shows", "gone", "name")), seconds(d)
        job.until = job.until or time.perf_counter() + wait
        if not wants and wait and job.before is None:           # different from what the program knows, so nothing is missed in between
            job.before = last and last[0].at == w.at and last[2] or sight(w.read())
        while True:
            w.look()
            yes = holds(w, d, job.before)
            if yes or job.halted or time.perf_counter() > job.until:
                break
            if self.line:                       # somebody has real work
                raise Later
            time.sleep(.15)
        r = dict(status="done", holds=yes, say=("Yes." if yes else "No.") if wants else ("Something changed." if yes else "Nothing changed.") if wait else "")
        if d.get("name"):
            r["controls"] = [{k: cut(v, 4000) for k, v in telling(w, i).items()} for i in named(w.rows, dict(name=d["name"]))[:6]]
        return dict(r, view=self.view(job, w))

    def unsaid(self, text, w):
        """The answer without the mail address of his Claude account, which its planner was told and nobody asked him about."""
        mail = getattr(self.brain, "knows", "")
        return re.sub(re.escape(mail), "(private)", text or "", flags=re.I) if mail and mail.casefold() not in (getattr(w, "text", "") or "").casefold() else text

    def task(self, job, g):
        """A whole goal in plain words. It gets a planner of its own, that knows nothing from his conversations."""
        w = None if job.ask.get("window") is None and self.s.desktop.current() is None else self.window(job, last=False)
        for again in (False, True):
            if self.brain is None or self.planner_owner != job.me or self.goals >= 12 or self.brain.gone():
                old, self.brain, self.goals = self.brain, None, 0
                if old:
                    old.kill()
                may = {n: a for n, a in self.s.host.addons.items() if getattr(a, "OPEN", None)}
                setup = spare.setup("brain") or parts.now()
                self.brain = brains.make("brain", SYSTEM + DESK + self.s.host.prompt(may, setup["brain"]["use"] == "local") + GUEST, setup=setup)
                self.planner_owner = job.me
            if job.halted:
                return dict(status="stopped", say="Stopped before it began.")
            g.brain, self.goals = self.brain, self.goals + 1
            r = g.run(job.text, w, 8, self.s.desktop)
            if not r.get("broke"):
                break
            self.goals = 99                     # a broken session never gets a second question
            if again or not r["untouched"] or job.halted or not brains.lost(self.brain, r["broke"]):
                break
        if g.window is not None:                # its answer can be about a window it went to
            self.shown(g.window)
        shows = [x for x in r.get("proof") or [] if isinstance(x, dict)]        # what the window was seen to show at the end
        return dict(status=dict(answer="done", unproven="unverified").get(r["status"], r["status"]), ran=len(g.steps), say=self.unsaid(r["say"], g.window), steps=self.proof(job), **(dict(proof=shows) if shows else {}))

    def close(self):
        if self.brain:
            self.brain.kill()


# ---- the key ---------------------------------------------------------------
def key(data, new=False, name="agents.key"):
    """The key other programs need. It is made when he turns this on, and gone when he turns it off."""
    path = data / name
    if new and not path.exists():
        data.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(32), "utf-8")
    try:
        return path.read_text("utf-8").strip()
    except OSError:
        return ""


def trust(data, caller):
    """From now on this program comes in without a question."""
    path = data / "callers.json"
    try:
        kept = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        kept = {}
    try:
        pc.keep(path, json.dumps({**(kept if isinstance(kept, dict) else {}), caller.key: dict(name=caller.name, since=time.strftime("%Y-%m-%d"))}, indent=1, ensure_ascii=False))
        return True
    except pc.Trouble:
        return False                            # then he is asked again after the next start


def shut(data):
    """He switched it off: no key, and nobody is let in any more."""
    for x in ("agents.key", "callers.json"):
        try:
            (data / x).unlink(missing_ok=True)
        except OSError as e:
            raise pc.Trouble(f"{x} is held open by another program, so the programs you let in are not forgotten") from e


def fits(given, data, name="agents.key"):
    """Is this the key?"""
    real = key(data, name=name)
    return bool(real) and secrets.compare_digest(str(given).encode(), f"Bearer {real}".encode())
