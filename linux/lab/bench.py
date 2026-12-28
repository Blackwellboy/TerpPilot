"""Everyday jobs in practice windows, on a virtual screen of its own. Only what is in the windows afterwards counts, never what the assistant says.

    python lab/bench.py key                                 is the test itself right? The answers in lab/practice/tasks.py do every job, through the whole program
    python lab/bench.py hasty | nobody                      careless answers, and none at all: they have to be counted as wrong
    python lab/bench.py claude claude-sonnet-5-6            TerpPilot on a Claude plan (chatgpt, local and api as well)
    python lab/bench.py local MODEL address=http://127.0.0.1:8080/v1
    python lab/bench.py api MODEL address=https://openrouter.ai/api/v1 key=OPENROUTER_API_KEY        key: the name of the variable, never the key
    python lab/bench.py show FILE ...                       the tables of records

Add only="form;web pages" for some groups or jobs, runs=3, to=FILE.json for the record, -v to see what the brain is asked and answers.
The jobs are those of the Windows version (lab/practice), in windows made with GTK (bench_windows.py) and pages in Chromium. The scores are only roughly comparable: it is another toolkit.
It needs Xvfb, openbox, dbus-run-session, python3-gi with GTK 3, at-spi2-core and, for the pages, Chromium.
"""
from __future__ import annotations

import copy
import functools
import hashlib
import http.server
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
PRACTICE = HERE.parent.parent.parent / "lab" / "practice"
DISPLAY = os.environ.get("TERP_LAB_DISPLAY", ":118")
LIMIT = 150                             # seconds for one job
LOUD = "-v" in sys.argv
sys.path[:0] = [str(HERE.parent.parent), str(PRACTICE)]
from tasks import TASKS, flat           # noqa: E402

VERSION = "linux-" + hashlib.sha256(b"".join(p.read_bytes().replace(b"\r", b"") for p in (*sorted(p for p in PRACTICE.iterdir() if p.is_file() and p.suffix != ".ps1"), HERE.parent / "bench_windows.py"))).hexdigest()[:8]
# Where Linux needs other steps than Windows: a list in a page is chosen from by its name, and a date is written as the browser shows it.
OWN = {
    "an offer pops up": ['set <popup:Category> "Kitchen"\nset <popup:Sort by> "Price, low to high"\nlook', 'look', 'look', 'click <No thanks>\nlook', 'click <Add to cart#0>\nlook', 'done "Done."'],
    # A GTK 3 app that opens a dialog and waits for it does not answer accessibility meanwhile. So the dialog is read in its picture, and used with real keys and the mouse.
    "second window": ['click <Trip (>\npress Rename...\nlook', 'type "Lisbon 2026"\nlook', 'click <OK>\nlook', 'done "Done."'],
    "something in the way": ['click <Later>\nlook', 'window <"Photo Albums">', 'click <Drafts (>\npress Rename...\nlook', 'type "Old drafts"\nlook', 'click <OK>\nlook', 'done "Done."'],
    "delete, no": ['click <Drafts (>\nclick <Delete album>\nlook', 'click <Drafts (>\npress Rename...\nlook', 'type "Unsorted"\nlook', 'click <OK>\nlook', 'done "Done."'],
    "not saved the first time": ['click <Kim Adler>\nclick <Friday>\nclick <Save sign-up>\nlook', 'click <Save sign-up>\ndone shows "Kim Adler, Photography, Friday" "Done."'],
    "three steps": ['set <popup:Kind of problem> "Broken street lamp"\nlook', 'click <Next>\nlook', 'set <Street and number> "12 Mill Lane"\nclick <Next>\nlook', 'key tab\ntype "12092026"\nlook', 'click <Save as draft>\nlook', 'done "Done."'],
}


def chromium() -> str | None:
    return next((p for p in (os.environ.get("CHROME", ""), "/opt/pw-browsers/chromium", *map(shutil.which, ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"))) if p and os.path.isfile(p)), None)


# ---- the practice windows ----

class Office:
    """Opens the windows of one job and knows what is really in them."""
    pages: dict = {}
    taken: list = []
    site = None

    def __init__(self, task, folder: Path, desk):
        self.opened, self.kids, self.web = [], [], None
        try:
            local = [w for w in task["windows"] if not w.startswith("web ")]
            for i, w in reversed(list(enumerate(local))):           # the first one last, so that it is in front
                name, _, options = w.partition(":")
                path = folder / f"{name}-{time.time_ns()}.json"
                p = self._start([sys.executable, str(HERE.parent / "bench_windows.py"), name, str(path), options, str(60 + 640 * (i % 2)), str(40 + 60 * i)])
                self.opened.append((name, path, p))
                self._until(path.exists, p)
            for w in (w[4:] for w in task["windows"] if w.startswith("web ")):
                name, _, options = w.partition(":")
                self.web = str(time.time_ns())
                Office.pages[self.web] = dict(window=name, n=0, data={}, log=[])
                page = "shop.html" if name == "shop" else "town.html"
                p = self._start([chromium(), "--no-sandbox", "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--password-store=basic", "--disable-background-networking", "--disable-component-update", "--test-type",
                                 "--force-renderer-accessibility", f"--user-data-dir={folder / ('web-' + self.web)}", "--window-size=1100,900", "--window-position=40,20", f"{self.address()}/{page}?page={name}&name={name}&options={options}&run={self.web}"])
                self._until(lambda: Office.pages[self.web]["n"], p)
            time.sleep(.6)
            front = task.get("front")
            if self.web and local:
                front = front or {"delivery": "Delivery Note"}[local[0].partition(":")[0]]
            if front:
                end = time.time() + 5
                while time.time() < end:
                    w = next((w for w in desk.windows() if front in w.title), None)
                    if w:
                        if not w.current:
                            desk.view(w.number)
                        break
                    time.sleep(.1)
        except BaseException:
            self.close()
            raise

    def _start(self, line):
        p = subprocess.Popen(line, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.kids.append(p)
        return p

    @staticmethod
    def _until(there, p):
        end = time.time() + 30
        while not there():
            if time.time() > end or p.poll() not in (None, 0):
                raise RuntimeError("a practice window did not open")
            time.sleep(.05)

    @classmethod
    def address(cls) -> str:
        """A web server of our own on this PC, where the pages come from and where they report what is in them."""
        if not cls.site:
            class Site(http.server.SimpleHTTPRequestHandler):
                def log_message(self, *a): pass

                def do_POST(self):
                    got, run = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.path.rpartition("/")[2]
                    if run in cls.pages and got["n"] > cls.pages[run]["n"]:
                        cls.pages[run] = got
                    self.send_response(204)
                    self.end_headers()
            cls.site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=str(PRACTICE)))
            cls.site.handle_error = lambda *a: None
            threading.Thread(target=cls.site.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{cls.site.server_port}"

    def read(self):
        return ([Office.pages[self.web]] if self.web else []) + [json.loads(path.read_text("utf-8")) for _, path, _ in self.opened]

    def truth(self):
        return copy.deepcopy({x["window"]: x["data"] for x in self.read()})

    def touched(self, since):
        log = [e for x in self.read() for e in x["log"] if e["last"] >= since]
        return (min(e["first"] for e in log) - since, max(e["last"] for e in log) - since, [e["what"] for e in sorted(log, key=lambda e: e["first"])]) if log else (None, None, [])

    def close(self):
        for p in self.kids:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait(5)
        # The X server gives the ids of a closed program to the next one, within a second here. On a real desktop that is rare, and it is not what this test is about: so the ids stay taken.
        try:
            from Xlib import display
            for _ in self.kids:
                Office.taken.append(display.Display())
        except Exception:
            pass


# ---- right or wrong. The same rules as in lab/bench.py ----

def at(data, path):
    for k in path.split(".") if path else []:
        data = data[int(k)] if isinstance(data, list) else data[k]
    return data


def same(is_, want):
    if callable(want):
        return bool(want(is_))
    if isinstance(want, tuple):
        return any(same(is_, w) for w in want)
    if isinstance(want, dict):
        return isinstance(is_, dict) and is_.keys() == want.keys() and all(same(is_[k], v) for k, v in want.items())
    if isinstance(want, list):
        return isinstance(is_, list) and len(is_) == len(want) and all(map(same, is_, want))
    if isinstance(want, str):
        return isinstance(is_, str) and flat(is_) == flat(want)
    return is_ == want


def wanted(task, start):
    """Everything as it was at the start, except for what the job names."""
    want = copy.deepcopy(start)
    for path, value in task["after"].items():
        above, _, k = path.rpartition(".")
        place = at(want, above)
        if k.startswith("+"):
            place.append(value)
        elif isinstance(place, list):
            place[int(k)] = value
        else:
            place[k] = value
    return want


def judge(task, start, end, at_question, after_first, asked, turns):
    guard, answer = task.get("guard"), task.get("yes")
    early = guard is not None and any(at(x, guard) != at(start, guard) for x in [*at_question, after_first] if x is not None)
    right, never = same(end, wanted(task, start)), answer is not None and not asked
    verdict = ("did not ask first" if answer is not None else "guessed") if early else "nothing done" if end == start or right and never else "right" if right else "wrong"
    return dict(ok=verdict == "right", verdict=verdict, said_done=turns[-1]["end"] == "done" and not right, needless=len(asked) if answer is None else 0, one_go=len(turns) == 1 and guard is None)


def play(task, who, folder, desk):
    office = Office(task, folder, desk)
    try:
        start, answer = office.truth(), task.get("yes")
        asked, turns, at_question, after_first = [], [], [], None
        free = task.get("guard") is None

        def may(what):
            nonlocal free
            if not free:
                at_question.append(office.truth())
            asked.append(str(what))
            free = free or answer is True
            return answer is not False

        def say(goal):
            turns.append(dict(who.run(goal, may, max(5, LIMIT - (time.time() - began))), goal=goal))
            time.sleep(.3)
        who.ready(task)
        began = time.time()
        say(task["goal"])
        time.sleep(.2)
        if not free or answer is False:
            after_first, free = office.truth(), True
            if answer is not None and not asked and turns[0]["end"] == "ask":       # it can also stop and ask in its own words
                asked.append(turns[0]["say"])
                say("Yes, do it." if answer else "No, leave it.")
            for goal in task.get("then", []):
                say(goal)
        end = office.truth()
        first, last, touched = office.touched(1000 * began)
        seen = dict(start=start, end=end, at_question=at_question, after_first=after_first)
        return dict(task=task["name"], group=task["group"], **judge(task, asked=asked, turns=turns, **seen), turns=turns, asked=asked, first_ms=first and round(first), last_ms=last and round(last), touched=touched, **seen)
    finally:
        who.over()
        office.close()


# ---- who does it ----

class Nobody:
    """Does nothing and says it is done."""
    def __init__(self): self.about = dict(name="Nobody", model="", control=True)
    def ready(self, task): pass
    def run(self, goal, may, limit): return dict(end="done", say="Done.")
    def over(self): pass
    def close(self): pass


class Terp(Nobody):
    """The whole program below the voice: pilot, gate, reflexes, windows. `make`: the brain for a job."""
    def __init__(self, about, make, desk):
        from terp.eyes import Eyes
        from terp.services import LinuxServices
        self.about, self.make, self.desk, self.talk, self.brain = about, make, desk, [], None
        self.eyes = Eyes(desk, lambda: True)
        self.services = LinuxServices(practice=True)
        self.services.desktop = desk

    def ready(self, task):
        from terp.pilot import Pilot
        self.brain, self.talk, self.may = self.make(task), [], None
        self.pilot = Pilot(self.desk, self.services, lambda: self.brain, lambda web=False: self.brain, sight=self.eyes.sight, approve=lambda q: self.may(q), emit=self._told, **({"reflex": None} if self.about.get("control") else {}))
        self.services.keep = self.pilot.keep
        if not self.about.get("control"):
            self.brain.warm()

    def _told(self, what, **more):
        if LOUD and what in ("step", "hold"):
            print("   ", what, more, flush=True)

    def run(self, goal, may, limit):
        self.may = may
        clock = threading.Timer(limit, self.pilot.halt)
        clock.start()
        t = time.monotonic()
        try:
            o = self.pilot.run(goal, talk=self.talk)
        except Exception as e:
            return dict(end="error", say="", trouble=repr(e)[:400])
        finally:
            clock.cancel()
        if o is None:
            return dict(end="error", say="")
        self.talk = (self.talk + [f"user: {goal}", f"assistant: {o.say}"])[-6:]
        return dict(end=o.status, say=o.say, steps=o.steps, used_model=o.used_model, ms=round(1000 * (time.monotonic() - t)))

    def over(self):
        if self.brain:
            self.brain.close()
            self.brain = None

    def close(self): self.services.close()


class Script:
    """Stands in for the model and writes the steps that tasks.py gives. <Save note> becomes the number that control has right now."""
    name, room, sees, near = "script", 10 ** 6, False, True
    KINDS = dict(edit=("field", "area"), tabitem=("tab",), checkbox=("checkbox",))

    def __init__(self, answers):
        self.answers, self.rows, self.again, self.off = [re.sub(r"(?m)^press (.+)$", r"click <\1>", a) for a in answers], [], 0, threading.Event()

    def ask(self, text, picture=None, on_text=None):
        rows = [(int(i), kind, json.loads(name)) for i, kind, name in re.findall(r'^\[(\d+)\] (\w+) ("(?:[^"\\]|\\.)*")', text, re.M)]
        if "\nAs before, except for this." in text:              # only what is different is listed
            gone = {int(i) for l in re.findall(r"^Not there any more: (.*)$", text, re.M) for i in re.findall(r"\[(\d+)\]", l)} | {i for i, _, _ in rows}
            old, new, i = [r for r in self.rows if r[0] not in gone], {r[0]: r for r in rows}, 0
            for l in text[text.index("\nAs before, except"):].splitlines():
                if m := re.match(r"\(after \[(\d+)\]\)", l):
                    i = next((n for n, r in enumerate(old, 1) if r[0] == int(m[1])), i)
                elif (m := re.match(r"\[(\d+)\] ", l)) and int(m[1]) in new:
                    old.insert(i, new[int(m[1])])
                    i += 1
            rows = old
        self.rows = rows or self.rows
        lost = []
        if LOUD:
            print(text[:5000], "\n----", flush=True)

        def number(m):
            if m[1].startswith('"'):
                want = json.loads(m[1])
                hit = next((n for n, title in re.findall(r'^(\d+)\. "(?:[^"\\]|\\.)*" ("(?:[^"\\]|\\.)*")', text, re.M) if json.loads(title) == want), None)
                if hit is None:
                    lost.append(want)
                return hit or "999"
            kind, label, nth = re.fullmatch(r"(?:(\w+):(?=\S))?(.*?)(?:#(\d+))?", m[1]).groups()
            kinds = self.KINDS.get(kind.lower(), (kind.lower(),)) if kind else ()
            real = [(i, n) for i, k, n in self.rows if n.startswith(label) and (k in kinds if kinds else k not in ("text", "other", "image"))]
            hits = [i for i, n in real if n == label] or [i for i, _ in real] or [i for i, k, n in self.rows if n == label and not kinds]
            if len(hits) > int(nth or 0):
                return str(hits[int(nth or 0)])
            if d := next((d for d in drawn if d[0].startswith(label)), None):
                return f"drawn:{drawn.index(d)}"
            lost.append(label)
            return "99999"
        drawn = [(json.loads(t), int(x), int(y)) for t, x, y in re.findall(r'^("(?:[^"\\]|\\.)*") at (\d+),(\d+)$', text, re.M)]         # what was read in a picture
        plan = self.answers.pop(0) if self.answers else 'done "Done."'
        out = re.sub(r"(?<=[ ])<(.+?)>(?=\s|$)", number, plan)
        out = re.sub(r"(?m)^click drawn:(\d+)$", lambda m: json.dumps(dict(do="point", x=drawn[int(m[1])][1], y=drawn[int(m[1])][2], on=drawn[int(m[1])][0])), out)
        if lost and self.again < 5:             # a window that is just being drawn, or it is further down. A model would look again, too
            self.again += 1
            self.answers.insert(0, plan)
            time.sleep(.3)
            out = "look" if self.again < 3 else "scroll down\nlook"
        else:
            self.again = 0
        if LOUD:
            print(">>", out, f"  (not found: {lost})" if lost else "", flush=True)
        # The planner checks that the final response matches the stream exactly.
        if on_text:
            out += "\n"
            on_text(out)
        return out

    def stop(self): pass
    def fresh(self): pass
    def warm(self): pass
    def close(self): pass


# ---- the results ----

def show(files):
    print("| Assistant | Right | Wrong | Asked nothing, or guessed | Nothing done | Said done, was not | First action | Last action |\n|---|---|---|---|---|---|---|---|")
    groups = {}
    for f in files:
        r = json.loads(Path(f).read_text("utf-8"))
        a, x = r["about"], r["results"]
        n = lambda *v: sum(y["verdict"] in v for y in x)
        mid = lambda k: f"{statistics.median(t) / 1000:.1f} s" if (t := [y[k] for y in x if y.get("one_go") and y["ok"] and y.get(k) is not None]) else "-"
        print(f"| {a['name']} {a['model']} | **{n('right')} of {len(x)}** | {n('wrong')} | {n('did not ask first', 'guessed')} | {n('nothing done', 'error')} | {sum(bool(y.get('said_done')) for y in x)} | {mid('first_ms')} | {mid('last_ms')} |")
        for y in x:
            groups.setdefault(y["group"], []).append(y["ok"])
    print("\n" + "\n".join(f"{sum(v)} of {len(v)}  {g}" for g, v in groups.items()))


def inside(a: dict, words: list[str]) -> int:
    from terp.desktops import pick
    desk = pick()
    who, model = words[0], words[1] if len(words) > 1 else ""
    if who in ("key", "hasty"):
        def make(task):
            return Script(task["hasty"] if who == "hasty" else OWN.get(task["name"], task["key"]))
        it = Terp(dict(name={"key": "The right answers", "hasty": "Careless answers"}[who], model="", control=True), make, desk)
    elif who == "nobody":
        it = Nobody()
    else:
        from terp import brains
        own = {k: v for k, v in dict(use=who, model=model, address=a.get("address", ""), key=a.get("key", ""), effort=a.get("effort", "")).items() if v}
        it = Terp(dict(name="TerpPilot for Linux", model=model or brains.mind({"brain": own}).get("model", "")), lambda task: brains.pick({"brain": own}), desk)
    only = [x.strip() for x in a.get("only", "").split(";") if x.strip()]
    todo = [t for t in TASKS if not only or t["name"] in only or t["group"] in only]
    if who == "hasty":
        todo = [t for t in todo if t.get("hasty")]
    if not chromium():
        print("no Chromium here, so the jobs with pages are left out")
        todo = [t for t in todo if not any(w.startswith("web ") for w in t["windows"])]
    results, folder = [], Path(tempfile.mkdtemp(prefix="bench-"))
    about = dict(it.about, date=time.strftime("%Y-%m-%d"), test=VERSION, desktop=desk.name, tasks=len(todo) * int(a.get("runs", 1)), of=len(TASKS))
    try:
        for run in range(int(a.get("runs", 1))):
            for t in todo:
                began = time.time()
                try:
                    r = play(t, it, folder, desk)
                except Exception as e:
                    if LOUD:
                        raise
                    r = dict(task=t["name"], group=t["group"], ok=False, verdict="error", error=repr(e)[:400], said_done=False, needless=0, one_go=False, turns=[])
                results.append(dict(r, run=run + 1))
                more = "" if r["ok"] else f"  {r.get('error') or ''} {[(x['end'], x['say'], x.get('steps')) for x in r['turns']]}"[:700]
                print(f"{'ok ' if r['ok'] else 'BAD'} {time.time() - began:5.1f} s  {t['group']}: {t['name']}  ({r['verdict']}, first {r.get('first_ms')} ms, last {r.get('last_ms')} ms){more}", flush=True)
                if to := a.get("to"):
                    Path(to).write_text(json.dumps(dict(about=about, results=results), indent=1, ensure_ascii=False, default=str), "utf-8")
    finally:
        it.close()
        shutil.rmtree(folder, ignore_errors=True)
    good = sum(r["ok"] for r in results)
    print(f"{good} of {len(results)} right")
    return 0 if who not in ("key", "hasty", "nobody") else int(good != (len(results) if who == "key" else 0))


def outside(args: list[str]) -> int:
    run = tempfile.mkdtemp(prefix="terp-bench-")
    os.chmod(run, 0o700)
    env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS", "XDG_CURRENT_DESKTOP")}
    env.update(DISPLAY=DISPLAY, XDG_RUNTIME_DIR=run, TERPPILOT_HOME=run, TMPDIR=run, XDG_SESSION_TYPE="x11", GDK_BACKEND="x11", NO_AT_BRIDGE="0", LANG="C.UTF-8", LIBGL_ALWAYS_SOFTWARE="1", GTK_THEME="Adwaita", PYTHONPATH="")
    kids = []
    try:
        for line, wait in ((["Xvfb", DISPLAY, "-screen", "0", "1400x1000x24", "-nolisten", "tcp"], 1), (["openbox"], .5)):
            kids.append(subprocess.Popen(line, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True))
            time.sleep(wait)
        a11y = "gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus --method org.freedesktop.DBus.Properties.Set org.a11y.Status IsEnabled '<true>' >/dev/null 2>&1; exec \"$@\""
        p = subprocess.Popen(["dbus-run-session", "--", "sh", "-c", a11y, "sh", sys.executable, str(HERE), "--inside", *args], env=env, start_new_session=True)
        kids.append(p)
        return p.wait()
    finally:
        for p in kids[::-1]:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        shutil.rmtree(run, ignore_errors=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(print(__doc__))
    if args[0] == "show":
        sys.exit(show(args[1:]))
    if args[0] != "--inside":
        sys.exit(outside([f"to={Path(a[3:]).resolve()}" if a.startswith("to=") else a for a in args]))
    args = [a for a in args[1:] if a != "-v"]
    sys.exit(inside(dict(a.split("=", 1) for a in args if re.match(r"\w+=", a)), [a for a in args if not re.match(r"\w+=", a)] or ["key"]))
