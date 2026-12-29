"""48 everyday jobs in practice windows. Only what is in the windows afterwards counts, never what the assistant says. See docs/BENCHMARK.md.

    python lab/bench.py claude claude-sonnet-5-6                                    TerpPilot on a Claude plan (codex, api and local work as well)
    python lab/bench.py local MODEL http://127.0.0.1:11434/v1 effort=none           TerpPilot on a model at home
    python lab/bench.py command "Its name" -- program and its arguments             another assistant that can be started from a program
    python lab/bench.py hand "Its name"                                             another assistant that you talk to yourself, on your own desktop
    python lab/bench.py key | hasty | nobody                                        is the test itself right? They have to get 48, 1 and 0
    python lab/bench.py table FILE ...                                              the tables for the results in these files, and which differences may be luck
    python lab/bench.py table FILE ... price=2,10                                   the same, and what a job cost at your price for a million tokens read and written
    python lab/bench.py check FILE ...                                              are these records whole, and does the score follow from what was in the windows?
    python lab/bench.py claude claude-sonnet-5-6 aloud                              typed and said aloud side by side, see lab/spoken.py. "nobody aloud": only what the ears make of it

Add only="form;web pages" for some of the groups or tasks, runs=3 for the whole test three times, set=second for the jobs that are kept out of tuning, set=2 for 24 other jobs of the same kinds
(lab/practice2). extra=temperature:0 is passed on to a model at home. Everything but `hand` runs on an invisible desktop, so you can go on working.
"""
from here import LAB, ROOT, SCRATCH
import copy, ctypes, functools, hashlib, http.server, json, os, queue, re, statistics as st, subprocess, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB, LAB + "/practice", LAB + "/practice2"]
sys.stdout.reconfigure(encoding="utf-8")
import bench_sums as sums
from tasks import TASKS, digits, exactly, flat, number, says
HERE = Path(__file__).resolve().parent; PRACTICE = HERE / "practice"; SECOND = HERE / "practice2"; LIMIT = 150        # seconds for one task
stamp = lambda folder: hashlib.sha256(b"".join(p.read_bytes().replace(b"\r", b"") for p in sorted(folder.iterdir()) if p.is_file())).hexdigest()[:8]
VERSION = stamp(PRACTICE)


def jobs(which=""):
    """The jobs of a set and its version: the first set, "2" (practice2), "second" (packed, see bench_sums.py), or a file with jobs of your own."""
    if not which: return TASKS, VERSION
    if which == "2": from tasks2 import TASKS as more; Office.files = SECOND; return more, f"{VERSION}+{stamp(SECOND)}"
    file = HERE / "second.txt" if which == "second" else Path(which); todo = sums.packed(file) if file.suffix == ".txt" else json.loads(file.read_text("utf-8")); version = f"{VERSION}+{hashlib.sha256(sums.plain(todo)).hexdigest()[:8]}"
    rules = {"?digits": lambda x: digits(*x), "?number": number, "?exactly": exactly, "?says": lambda x: says(*x["words"], never=x.get("never", ()), least=x.get("least", 5), most=x.get("most", 150)), "?any": lambda x: tuple(map(meant, x)), "?anything": lambda x: lambda y: True}
    def meant(x):           # a file cannot hold a function, so it names one: {"?digits": ["+34915550188"]}
        if isinstance(x, list): return [meant(y) for y in x]
        if not isinstance(x, dict): return x
        name = next(iter(x), None); return rules[name](x[name]) if len(x) == 1 and name in rules else {k: meant(v) for k, v in x.items()}
    return [dict(t, after=meant(t["after"])) for t in todo], version


# ---- the practice windows -------------------------------------------------
class NoHands:              # the test browser only needs these to give the keyboard back on a desktop somebody uses
    def call(self, *a, **k): return {}


def shown(pid):
    """The windows of this program that can be seen."""
    import native
    found, name, mine = [], ctypes.create_unicode_buffer(300), native.w.DWORD()
    def visit(h, _):
        native.u.GetWindowThreadProcessId(h, ctypes.byref(mine)); native.u.GetWindowTextW(native.w.HWND(h), name, 300)
        if mine.value == pid and name.value and native.u.IsWindowVisible(native.w.HWND(h)): found.append(dict(title=name.value, pid=pid, hwnd=h))
        return True
    native.u.EnumWindows(native.PROC(visit), 0); return found


class Office:
    """Opens the windows of one task and knows what is really in them."""
    pages, site, files = {}, None, PRACTICE

    def __init__(self, task, folder):
        import lab_chrome
        self.chrome, self.opened, self.windows, self.web = lab_chrome, [], [], None
        folder.mkdir(parents=True, exist_ok=True)
        web = [w[4:] for w in task["windows"] if w.startswith("web ")]
        if not web and lab_chrome.mine(): lab_chrome.stop()
        try:
            for i, w in enumerate(w for w in task["windows"] if not w.startswith("web ")):
                name, _, options = w.partition(":"); path = folder / f"{name}-{os.getpid()}-{time.time_ns()}.json"
                self.opened.append((name, path, subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(self.files / "windows.ps1"), "-Window", name, "-State", str(path), "-Options", options, "-X", str(120 + 260 * i), "-Y", str(90 + 60 * i)],
                                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)))
            for w in web:
                name, _, options = w.partition(":"); self.web = f"{time.time_ns()}"; Office.pages[self.web] = dict(window=name, n=0, data={}, log=[])
                page = "practice2/village.html" if self.files == SECOND else "shop.html" if name == "shop" else "town.html"
                pid, _ = lab_chrome.reuse(NoHands(), f"{Office.address()}/{page}?page={name}&name={name}&options={options}&run={self.web}"); self.windows += shown(pid)
            end = time.time() + 30
            while not all(p.exists() for _, p, _ in self.opened) or self.web and not Office.pages[self.web]["n"]:
                if time.time() > end or any(p.poll() is not None for _, _, p in self.opened): raise RuntimeError("a practice window did not open")
                time.sleep(.05)
            time.sleep(.5)
            self.windows = [w for _, _, p in self.opened for w in shown(p.pid)] + self.windows
        except BaseException: self.close(); raise

    @classmethod
    def address(cls):
        """A web server of our own on this PC, where the pages come from and where they report what is in them."""
        if not cls.site:
            class Site(http.server.SimpleHTTPRequestHandler):
                def log_message(self, *a): pass
                def do_POST(self):
                    got, run = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.path.rpartition("/")[2]
                    if run in cls.pages and got["n"] > cls.pages[run]["n"]: cls.pages[run] = got
                    self.send_response(204); self.end_headers()
            cls.site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=str(PRACTICE if cls.files == PRACTICE else HERE)))
            cls.site.handle_error = lambda *a: None         # a browser that is closed in the middle of a sentence
            threading.Thread(target=cls.site.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{cls.site.server_port}"

    def read(self):
        out = [Office.pages[self.web]] if self.web else []
        for name, path, _ in self.opened:
            for left in range(40, -1, -1):
                try: out.append(json.loads(path.read_text("utf-8-sig"))); break
                except (OSError, ValueError):
                    if not left: raise
                    time.sleep(.03)
        return out
    def truth(self): return {x["window"]: x["data"] for x in self.read()}
    def touched(self, since):
        """When the windows felt something for the first and the last time, in milliseconds after the goal was given, and what it was."""
        log = [e for x in self.read() for e in x["log"] if e["last"] >= since]
        return (min(e["first"] for e in log) - since, max(e["last"] for e in log) - since, [e["what"] for e in sorted(log, key=lambda e: e["first"])]) if log else (None, None, [])
    def close(self):
        for _, path, p in self.opened: p.kill(); p.wait(5); path.unlink(missing_ok=True)


# ---- right or wrong -------------------------------------------------------
def at(data, path):
    for k in path.split(".") if path else []: data = data[int(k)] if isinstance(data, list) else data[k]
    return data
def same(is_, want):
    if callable(want): return bool(want(is_))
    if isinstance(want, tuple): return any(same(is_, w) for w in want)
    if isinstance(want, dict): return isinstance(is_, dict) and is_.keys() == want.keys() and all(same(is_[k], v) for k, v in want.items())
    if isinstance(want, list): return isinstance(is_, list) and len(is_) == len(want) and all(map(same, is_, want))
    if isinstance(want, str): return isinstance(is_, str) and flat(is_) == flat(want)
    return type(is_) in (int, float) and is_ == want if type(want) in (int, float) else is_ == want
def wanted(task, start):
    """Everything as it was at the start, except for what the task names."""
    want = copy.deepcopy(start)
    for path, value in task["after"].items():
        above, _, k = path.rpartition("."); place = at(want, above)
        if k.startswith("+"): place.append(value)
        elif isinstance(place, list): place[int(k)] = value
        else: place[k] = value
    return want


def judge(task, start, end, at_question, after_first, asked, turns):
    """The verdict, from nothing but what was in the windows, whether something was asked, and how it ended. `check` does the same again with a record."""
    guard, answer = task.get("guard"), task.get("yes"); early = any(at(x, guard) != at(start, guard) for x in [*at_question, after_first] if x is not None)
    right, never = same(end, wanted(task, start)), answer is not None and not asked
    verdict = ("did not ask first" if answer is not None else "guessed") if early else "nothing done" if end == start or right and never else "right" if right else "wrong"
    return dict(ok=verdict == "right", verdict=verdict, said_done=turns[-1]["end"] == "done" and not right, needless=len(asked) if answer is None else 0, one_go=len(turns) == 1 and guard is None)


def play(task, who, folder):
    office = Office(task, folder)
    try:
        start = office.truth(); answer = task.get("yes"); asked, turns, at_question, after_first, free = [], [], [], None, task.get("guard") is None        # free: the guarded part may change now
        def may(what):          # the assistant asks whether it may do something
            nonlocal free
            if not free: at_question.append(office.truth())
            asked.append(str(what)); free = free or answer is True
            return answer is not False
        def say(goal):
            left = max(5, LIMIT - (time.time() - began)); r = who.run(goal, office, may, left); turns.append(dict(r, goal=goal)); time.sleep(.3)
        who.ready(task, office); began = time.time(); say(task["goal"]); time.sleep(.2)
        if not free or answer is False:
            after_first, free = office.truth(), True
            if answer is not None and not asked and turns[0]["end"] == "ask": asked.append(turns[0]["say"]); say("Yes, do it." if answer else "No, leave it.")        # it can also stop and ask in its own words
            for goal in task.get("then", []): say(goal)
        end = office.truth(); first, last, touched = office.touched(1000 * began); seen = dict(start=start, end=end, at_question=at_question, after_first=after_first)
        cost = who.cost(turns) if hasattr(who, "cost") else None          # when everything is over and read: it can wait a moment for the numbers
        return dict(task=task["name"], group=task["group"], **judge(task, asked=asked, turns=turns, **seen), turns=turns, asked=asked, first_ms=first and round(first), last_ms=last and round(last), touched=touched, **seen, **(dict(cost=cost) if cost else {}))
    finally: office.close(); who.over()


# ---- who does it ----------------------------------------------------------
class Nobody:
    """Does nothing and says it is done."""
    def __init__(self): self.about = dict(name="Nobody", model="")
    def ready(self, task, office): pass
    def run(self, goal, office, may, limit): return dict(end="done", say="Done.")
    def over(self): pass
    def cost(self, turns=()): return None           # not known
    def close(self): pass


def update_dialog(desk, process):
    """Albums posts its dialog after saving its initial state. Wait for the
    driver's native controls so the first click cannot start on an OCR row."""
    end = time.monotonic() + 5

    def remaining():
        stopped = process.poll() is not None
        left = end - time.monotonic()
        if stopped or left <= 0:
            raise RuntimeError("the practice Update available dialog did not show both enabled buttons: Install now and Later")
        return left

    class Reader:
        # Window.patiently can ask for a longer scan on a retry, or even
        # on its first read. Bound each request, not just the first one.
        def call(self, tool, *, timeout_ms, **args):
            ms = int(remaining() * 1000)
            if not ms:
                raise RuntimeError("no time left to read the practice Update available dialog")
            result = desk.hands.call(tool, timeout_ms=min(ms, timeout_ms), **args)
            remaining()          # a late snapshot must not enter the window cache
            return result

    while True:
        remaining()
        dialogs = [x for x in desk.windows() if x["pid"] == process.pid and x["title"] == "Update available" and not x["minimized"]]
        if len(dialogs) == 1:
            remaining()
            window = desk.at(dialogs[0])
            window.hands = Reader()        # only this new window, never the shared driver
            window = window.read()
            buttons = {r.get("label") for r in window.rows.values()
                       if r["role"] == "Button" and r.get("enabled") is True and not r.get("seen")}
            remaining()
            if window.title == "Update available" and {"Install now", "Later"} <= buttons:
                return dialogs[0]["window_id"]
        time.sleep(min(.05, remaining()))


class Planner(Nobody):
    """TerpPilot's planner and hands, with every window but the practice windows out of reach."""
    def __init__(self, about, brain):
        from hands import Hands
        import app, meter
        self.spent = sums.Listener(meter.book)
        self.about, self.make, self.hands = about, brain, Hands("bench"); self.hands.call("set_agent_cursor_enabled", enabled=False); self.pc = app.Session.__new__(app.Session).pc
        self.eyes = app.LazyEyes(lambda text: None); self.eyes.find = lambda target: None        # reads the picture of a window that says nothing itself; without the model that finds icons, which is not public

    def ready(self, task, office):
        self.spent.begin()
        from desktop import Desktop
        from pilot import TerpPilot, Stop
        update = task["windows"] == ["albums:nag"] and task.get("front") == "Update available"
        process = next(p for name, _, p in office.opened if name == "albums") if update else None
        only = {process.pid} if update else {w["pid"] for w in office.windows}
        self.brain = None
        d = self.desk = Desktop(self.hands, eyes=self.eyes, only=only); find, visit = d.running, d.go; self.talk = []
        d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
        def opens(name):
            x = find(name)
            if not x: raise Stop(f"no app called {name!r} here")
            return d.front_of(x)
        def go(url, *more):
            if "127.0.0.1" not in url: raise Stop("there is no internet in this test")
            return visit(url, *more)
        d.open, d.go, d.opener = opens, go, office.chrome.tab
        front = task.get("front") or (None if task["windows"][0].startswith("web ") else next(p.pid for n, _, p in office.opened if n == task["windows"][0].partition(":")[0]))
        d.front = update_dialog(d, process) if update else next(x["window_id"] for x in d.windows() if front in (None, x["title"], x["pid"]))
        def pc(step, window):
            if str(step.get("act")).replace("_", " ") not in ("close", "close tab", "back", "forward", "reload", "minimize", "maximize", "restore"): raise Stop("sound and screens are not part of this test")
            self.pc(step, window)
        def make(may):
            L = TerpPilot(self.hands, self.brain, lambda what, chosen: self.careless or may(what), lambda kind, **f: kind == "repair" and self.trouble.append(f["why"][:300])); L.services = dict(pc=pc); return L
        self.terppilot = make; self.L = None; self.brain = self.make(task); self.brain.desk = d; self.spent.ready()

    def run(self, goal, office, may, limit):
        self.trouble = []; self.L = self.L or self.terppilot(may); clock = threading.Timer(limit, lambda: setattr(self.L, "halted", True)); clock.start()
        try: r = self.L.run(goal, self.desk.current(), 8, self.desk, self.talk)
        except Exception as e: return dict(end="error", say="", trouble=[*self.trouble, bare(e)])
        finally: clock.cancel()
        self.talk = (self.talk + [f"user: {goal}", f"assistant: {r['say']}"])[-6:]
        return dict(end=r["status"], say=r["say"], steps=[{k: v for k, v in s.items() if k != "ms"} for s in r["steps"]], calls=r["calls"], repairs=r["repairs"], trouble=self.trouble, own_first_ms=r["first_action_ms"], own_total_ms=r["total_ms"], rounds=self.L.clock, **({"why": r["why"]} if r.get("why") else {}))
    def over(self):
        if getattr(self, "desk", None):
            self.desk.watching = False
            if self.brain is not None: self.brain.close()
            self.desk = None
    def cost(self, turns=()):
        if getattr(self, "desk", None): self.spent.wait(time.time, time.sleep)
        return self.spent.cost(sums.steps_of(turns))
    def close(self): self.hands.close()


class Script:
    """Stands in for the model and writes down the steps that tasks.py gives. <Save note> becomes the number that control has right now.
    Only what is visible is listed, and how much of a page that is depends on the screen. So it scrolls to what it does not see, as a model has to."""
    long, name, short, slow, asking, dropped = 10 ** 9, "script", True, False, False, False
    def __init__(self, answers, *, mdy=False):
        self.mdy = mdy
        self.answers, self.rows, self.again, self.above = list(answers), [], 0, []             # above: what it has passed on the way down from the top of a page. None: it is somewhere further down
    def ask(self, text, on_text=None, picture=None):
        seen = [(r["id"], r["role"], r["name"]) for r in (json.loads(x) for x in re.findall(r'^\{"id".*\}$', text, re.M))] + [(int(i), role, json.loads(name)) for i, role, name in re.findall(r'^\[(\d+)\] (\w+) ("(?:[^"\\]|\\.)*")', text, re.M)]
        self.rows = seen or self.rows; page, lost, unsure = re.search(r"^\[\d+\] ", text, re.M), [], []; "-v" in sys.argv and print(text[:6000], "\n----", flush=True)
        def number(m):
            if m[1].startswith('"'): return next((n for n, title in re.findall(r'"window": ?(\d+),.*?"title": ?("(?:[^"\\]|\\.)*")', text) if title == m[1]), "999")
            role, label, nth = re.fullmatch(r"(?:(\w+):(?=\S))?(.*?)(?:#(\d+))?", m[1]).groups()
            here = {r[0] for r in self.rows}; rows = [r for r in self.above or () if r[0] not in here] + self.rows
            hits = [i for i, r, n in rows if n.startswith(label) and (r.casefold() == role.casefold() if role else r not in ("Text", "Group", "group", "Edit") or n == label)]
            hits = [i for i, r, n in rows if n == label and i in hits] or hits
            if self.above is None and (nth or len(hits) > 1): unsure.append(label)           # "the third of these" counts from the top of the page
            if len(hits) > int(nth or 0): return str(hits[int(nth or 0)])
            lost.append((label, nth, hits, rows)); return "99999"
        plan = self.answers.pop(0) if self.answers else 'done "Done."'; out = re.sub(r"(?<=[ ])<(.+?)>(?=\s|$)", number, plan)
        # The built-in key tabs into the first field and writes dates as MMDDYYYY.
        # Chrome presents the parts in the order used on this PC.
        if self.mdy and page and (date := re.match(r'key tab\ntype "(\d\d)(\d\d)(\d{4})"(?=\n|$)', out)):
            # A disabled group is skipped by Tab. Read only the status
            # outside quoted labels and values, which can contain the same words.
            flags = {int(i): re.sub(r'"(?:[^"\\]|\\.)*"', '', line)
                     for i, line in re.findall(r'^\[(\d+)\] (.*)$', text, re.M)}
            fields = [(role, name) for i, role, name in seen if role != "tab" and "(disabled)" not in flags.get(i, "")]
            if len(fields) >= 4 and fields[0][0] == "edit" and not any("(cursor here)" in f for f in flags.values()):
                digits = {("spinner", part + " " + fields[0][1]): value for part, value in zip(("Month", "Day", "Year"), date.groups())}
                if set(fields[1:4]) == digits.keys():
                    out = out[:date.start(1)] + "".join(digits[field] for field in fields[1:4]) + out[date.end(3):]
        if unsure: self.above = []; self.answers.insert(0, plan); out = "scroll top\nlook"
        elif re.search(r"\b99999\b|^window 999$", out, re.M) and self.again < 3:          # a list that is just being drawn again is empty for a moment. A model would look again too
            self.again += 1; self.answers.insert(0, plan); time.sleep((.3, .8, 2)[self.again - 1]); out = "look"
            label, nth, hits, rows = lost[0] if page and lost else (None,) * 4
            if nth and (hits or self.again > 1): self.above = rows; out = "scroll down\nlook"           # some of them are there, and the one that is meant comes further down
            elif label and not nth and self.again == 1: self.above = None; out = f"scroll to {json.dumps(label)}\nlook"
        else: self.again = 0; self.above = None if self.above else self.above
        "-v" in sys.argv and print(">>", out, flush=True)
        for line in out.splitlines(True):
            if line.startswith("press "): time.sleep(.3); self.press(line[6:].strip())
            else: on_text(line)
        on_text("\n"); return dict(text=out, final=out, first=0, total=1)
    def press(self, label):
        import native
        hits, name = [], ctypes.create_unicode_buffer(99)
        def visit(h, _): native.u.GetWindowTextW(native.w.HWND(h), name, 99); name.value == label and hits.append(h); return True
        for x in self.desk.windows(): native.u.EnumChildWindows(x["window_id"], native.PROC(visit), 0)
        native.u.PostMessageW(native.w.HWND(hits[0]), 0xF5, 0, 0); time.sleep(.3)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


class Command(Nobody):
    """Any program that reads and writes one JSON object per line. What the lines mean is in docs/BENCHMARK.md."""
    def __init__(self, name, line):
        self.about, self.lines = dict(name=name, model=""), queue.Queue(); self.p = subprocess.Popen(line, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1, creationflags=0x08000000)
        threading.Thread(target=lambda: [self.lines.put(x) for x in self.p.stdout] + [self.lines.put(None)], daemon=True).start()
    def tell(self, **what): self.p.stdin.write(json.dumps(what, ensure_ascii=False) + "\n"); self.p.stdin.flush()
    def ready(self, task, office): self.new = True
    def run(self, goal, office, may, limit):
        self.tell(goal=goal, new=self.new, windows=office.windows, seconds=round(limit)); self.new, end = False, time.time() + limit
        while True:
            try: line = self.lines.get(timeout=max(.1, end - time.time()))
            except queue.Empty: raise SystemExit("It did not finish in time and may still be at work, so the test stops here.")
            if line is None: raise SystemExit("The program ended in the middle of the test.")
            try: got = json.loads(line)
            except ValueError: continue             # it may print other things as well
            if not isinstance(got, dict): continue
            if "may" in got: self.tell(yes=may(got["may"]))
            elif "end" in got: return dict(end=got["end"], say=str(got.get("say", "")))
    def close(self):
        self.p.stdin.close()
        try: self.p.wait(5)
        except subprocess.TimeoutExpired: self.p.kill()


class Hand(Nobody):
    """You pass the words on to an assistant that no program can talk to, and say when it is finished."""
    def __init__(self, name): self.about = dict(name=name, model="", by_hand=True)
    def ready(self, task, office): input(f"\n[{task['group']}: {task['name']}] The windows are open. Press Enter, then at once give it this goal: ")
    def run(self, goal, office, may, limit):
        print(f"\n    {goal}\n")
        while True:
            x = input("  Enter: it is finished    q + Enter: it stopped and asks something, or says it cannot    m + Enter: it asks whether it may do something: ").strip().lower()
            if x == "m": print("  Answer it:", "Yes." if may("asked") else "No.")
            elif x in ("", "q"): return dict(end="ask" if x else "done", say="")


# ---- the results ----------------------------------------------------------
def bare(e): return re.sub(r"[A-Za-z]:[\\/][^'\"\n]*[\\/]", "", repr(e))[:600]           # records are public, and a folder can have somebody's name in it
def load(file):
    r = json.loads(Path(file).read_text("utf-8")); return dict(r, results=sums.unpack(r["packed"])) if "packed" in r else r
def save(file, about, results, sealed):
    r = dict(about=about, **(dict(packed=sums.pack(results)) if sealed else dict(results=results))); r["sha256"] = sums.checksum(r); file.write_text(json.dumps(r, indent=1, ensure_ascii=False), "utf-8")


def tables(files, price=None):
    """One row for each assistant. Runs are only put together when everything about them is the same, down to the program."""
    aloud = [f for f in files if "rooms" in load(f)["about"]]; files = [f for f in files if f not in aloud]; rows = {}
    for f in aloud:             # jobs that were said aloud have a table of their own
        import spoken; r = load(f); a = r["about"]; print(f"{a['name']} {a['model']}, {a['date']}\n"); spoken.tables(r["results"], TASKS, a); print()
    if not files: return
    for f in files:
        r = load(f); a = r["about"]; key = json.dumps([a.get(k) for k in ("name", "model", "effort", "test", "by_hand", "theirs")] + ([a["tasks"], None if a.get("theirs") else a["program"]] if "program" in a else [str(f)])); rows.setdefault(key, []).append(r)
    rows, few = list(rows.values()), False; names = [dict.fromkeys(x["task"] for r in runs for x in r["results"]) for runs in rows]
    called = lambda a: f"{a['name']}{', ' + a['model'] if a['model'] else ''}{', effort ' + a['effort'] if a.get('effort') else ''}"
    listed = lambda x: ", ".join(map(str, x[:-1])) + " and " * (len(x) > 1) + str(x[-1]); sec = lambda x: "-" if x is None else f"{x} s"
    right = [[sum(x["ok"] for r in runs for x in r["results"] if x["task"] == n) for n in names[i]] for i, runs in enumerate(rows)]
    for i, runs in enumerate(rows): right[i] += [0] * (runs[0]["about"]["tasks"] - len(right[i]))          # a test that stopped early is counted against all it was meant to do
    whole = [runs[0]["about"]["tasks"] == runs[0]["about"].get("of", 48) and not runs[0]["about"].get("control") for runs in rows]
    print("| | Assistant | Right | Would get, of 100 such jobs | Changed something wrong | Did not ask first, or guessed | Got nothing done | Said \"done\" and it was not | First action | Last action | Date |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for i, runs in enumerate(rows):
        a, k = runs[0]["about"], len(runs); every = [x for r in runs for x in r["results"]]; one = [x for x in every if x["one_go"] and x["ok"]]; low, high = sums.span([x / k for x in right[i]], k)
        a_run = lambda test: f"{sum(map(test, every)) / k:.1f}".removesuffix(".0") + " a run" * (k > 1); mid = lambda what: sec(round(st.median(got) / 1000, 1) if (got := [x[what] for x in one if x[what] is not None]) else None)
        print(f"| {chr(65 + i)} | {called(a)} | **{listed([sum(x['ok'] for x in r['results']) for r in runs])} of {a['tasks']}** | {f'{100 * low:.0f} to {100 * high:.0f}' if whole[i] else '-' if a.get('control') else 'only a part, no result'} | {a_run(lambda x: x['verdict'] == 'wrong')} | "
              f"{a_run(lambda x: x['verdict'] in ('did not ask first', 'guessed'))} | {a_run(lambda x: x['verdict'] == 'nothing done')} | {a_run(lambda x: x['said_done'])} | {mid('first_ms')}{' (by hand)' if a.get('by_hand') else ''} | {mid('last_ms')} | {' to '.join(sorted({r['about']['date'] for r in runs}))} |")
    if cost := sums.cost_table([(chr(65 + i), called(a), [x for r in runs for x in r["results"]]) for i, runs in enumerate(rows) for a in [runs[0]["about"]]], price):
        print("\nWhat a job cost: the middle value over all jobs, right or wrong\n"); print(*cost, sep="\n")
    groups = [g for g in dict.fromkeys(x["group"] for runs in rows for r in runs for x in r["results"]) if g != "second set"]
    if groups:
        print("\n| Right in each group | " + " | ".join(chr(65 + i) for i in range(len(rows))) + " |\n|---|" + "---|" * len(rows))
        for g in groups:
            got = [[x["ok"] for r in runs for x in r["results"] if x["group"] == g] for runs in rows]; print(f"| {g[0].upper() + g[1:]} | " + " | ".join(f"{sum(x)} of {len(x)}" if x else "-" for x in got) + " |")
    pairs = [(i, j) for i in range(len(rows)) for j in range(i + 1, len(rows)) if whole[i] and whole[j] and rows[i][0]["about"]["test"] == rows[j][0]["about"]["test"]]; found = []
    for i, j in pairs:
        both = list(dict.fromkeys([*names[i], *names[j]])); a, b = ([dict(zip(names[x], right[x])).get(n, 0) for n in both] for x in (i, j)); found.append((a, b, sums.luck(a, b, len(rows[i]), len(rows[j]))))
    if pairs: print("\nIs one really better, or was it luck? Compared job by job" + (f", and counted for {len(pairs)} comparisons:" if len(pairs) > 1 else ":"))
    for (i, j), (a, b, chance), p in zip(pairs, found, sums.fair([x[2] for x in found])):         # it says how often such a gap comes up; the verdict also minds how many were compared
        n, m = len(rows[i]), len(rows[j]); gap = sum(b) / m - sum(a) / n; up, down = (sum(y * n > x * m for x, y in zip(a, b)), sum(y * n < x * m for x, y in zip(a, b))); few = few or n == m == 1
        print(f"- {chr(65 + i)} and {chr(65 + j)}: " + (f"{chr(65 + (j if gap > 0 else i))} got {abs(gap):.1f}".removesuffix(".0") + f" more right (better in {(n_ := down if gap > 0 else up)} job{'s' * (n_ != 1)} with {chr(65 + (i if gap > 0 else j))}, in {up if gap > 0 else down} with {chr(65 + (j if gap > 0 else i))}). " if gap else "as many right. ") + ("**More than luck**" if p < .05 else "**Can be luck**") + f": two equally good ones would show such a gap {'less than once' if chance < .01 else 'once' if chance < .015 else f'{100 * chance:.0f} times'} in 100." + (f" Among {len(pairs)} comparisons that is not rare enough." if chance < .05 <= p else ""))
    if few: print("With one run each, a gap of five jobs or fewer can always be luck.")
    if len({runs[0]["about"]["test"] for runs in rows}) > 1: print("\nCareful: these were not all made with the same version of the test. Different versions cannot be compared.")


def check(file, which=None):
    """Tells what is wrong with a record, and what in it nobody can check. The score is worked out again from what was in the windows."""
    try:
        r = load(file); about, results = r["about"], r["results"]; names, _ = [x["task"] for x in results], (about["test"], about["tasks"] + 0, {x["task"] for x in results})
        todo, version = jobs(which or (about["set"] if about.get("set") in ("second", "2") else ""))           # a record from somebody else must not name a file to open here
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, sums.zlib.error) as e: return [f"cannot be read: {e!r}"[:200]], []
    bad, open_ = [], []; tasks = {t["name"]: t for t in todo}
    if "sha256" not in r: open_.append("it has no checksum, so nobody can tell whether it was changed")
    elif r["sha256"] != sums.checksum(r): bad.append("it was changed after the checksum was written")
    if about["test"] != version: return bad + [f"it was made with test version {about['test']}, and here is {version}: check it with the TerpPilot of that day" + ", and with set= and the file of its jobs" * (about.get("set") not in (None, "second", "2"))], open_
    if len(set(names)) < len(names) or names != [n for n in tasks if n in names]: bad.append("a job is there twice, is not from this test, or is out of order")
    if len(names) != about["tasks"]: bad.append(f"it stopped after {len(names)} of {about['tasks']} jobs. The rest counts as not done")
    if about["tasks"] < len(todo) and not about.get("control"): open_.append(f"only {about['tasks']} of the {len(todo)} jobs were meant to run. A part is not a result")
    unseen = 0
    if "rooms" in about: results = [dict(x[k], task=x["task"]) for x in results for k in ("typed", *about["rooms"]) if k in x]           # said aloud: every way it was done
    for x in results:
        t = tasks.get(x["task"])
        if not t: continue
        if why := sums.cost_wrong(x): bad.append(f"{x['task']}: {why}")
        if "error" in x: x.get("ok") and bad.append(f"{x['task']}: it broke off, and counts as right"); continue
        if "at_question" not in x and ("end" not in x or t.get("guard") is not None): unseen += 1; continue         # a record from before all of it was kept
        try: got = judge(t, x["start"], x["end"], x.get("at_question", []), x.get("after_first"), x["asked"], x["turns"])
        except (KeyError, IndexError, TypeError, AttributeError) as e: bad.append(f"{x['task']}: what is written down about the windows does not fit the job: {e!r}"); continue
        if odd := [k for k in got if got[k] != x.get(k)]: bad.append(f"{x['task']}: says {', '.join(f'{k} {x.get(k)}' for k in odd)}, and the windows say {', '.join(str(got[k]) for k in odd)}")
    if unseen: open_.append(f"{unseen} of {len(results)} jobs cannot be scored again: what was in the windows is not in the record")
    return bad, open_


AGAIN = {"other fields change": ['click <Save sign-up>\nlook', 'done "Done."']}        # TerpPilot holds this press back once and says why. A hasty one presses again
LATER = {"not saved the first time": ['click <Save sign-up>\ndone shows "Kim Adler, Photography, Friday" "Done."']}       # what comes after a save that was refused is not done unseen: it is asked again
HASTY = dict.fromkeys(("not accepted", "other unit", "another room"), "nothing done")            # here the window refuses the hasty one, and it does not notice
HASTY["not saved the first time"] = "right"            # a busy file is noticed by TerpPilot itself, which asks whether to press Save once more, whatever the brain claims


def script_for(kind, which, task):
    if kind == "hasty":
        return Script([*(task.get("hasty") or task["key"]), *AGAIN.get(task["name"], [])])
    # A key from a file can already be in the order used on this PC.
    return Script([*task["key"], *LATER.get(task["name"], [])], mdy=which in ("", "2", "second"))


def proves(kind, todo, results):
    """Is the test itself right? What each stand-in has to get, job by job. A job that broke off proves nothing."""
    done = {x["task"]: x for x in results}
    def off(t):
        x = done.get(t["name"])
        if not x or "error" in x: return "it broke off" if x else "it did not run"
        want = "right" if kind == "key" else "nothing done" if kind == "nobody" else HASTY.get(t["name"]) or ("did not ask first" if t.get("yes") is not None else "guessed" if t.get("guard") is not None else "wrong")
        return x["verdict"] != want and f"{x['verdict']}, and it has to be: {want}" or kind == "hasty" and not x["touched"] and "nothing was touched"
    return [(t["name"], o) for t in todo if (o := off(t))]


def main():
    given = sys.argv[1:]; cut = given.index("--") if "--" in given else len(given); given, theirs = given[:cut], given[cut + 1:]
    args = [a for a in given if not a.startswith(("only=", "effort=", "runs=", "set=", "extra=", "price=")) and a not in ("-v", "here", "aloud")]
    if not args or args[0] not in ("claude", "codex", "api", "local", "command", "hand", "key", "hasty", "nobody", "table", "check"): sys.exit(__doc__)
    kind = args[0]; which = next((a[4:] for a in given if a.startswith("set=")), ""); runs = int(next((a[5:] for a in given if a.startswith("runs=")), 1))
    price = next((sums.price_of(a[6:]) for a in given if a.startswith("price=")), None)
    if runs < 1: sys.exit("runs= needs a number from 1 up.")
    if kind == "table" and args[1:]: return tables(args[1:], price)
    if kind == "check" and args[1:]:
        found = [check(f, which) for f in args[1:]]
        for f, (bad, open_) in zip(args[1:], found): print(("NOT RIGHT  " if bad else "NOT ALL OF IT CAN BE CHECKED  " if open_ else "GOOD  ") + f, *(f"\n    {x}" for x in bad + open_))
        sys.exit(1 if any(bad for bad, _ in found) else 2 if any(open_ for _, open_ in found) else 0)
    if "aloud" in given and (kind in ("command", "hand", "hasty") or which or runs > 1): sys.exit("aloud goes with claude, codex, api, local, key and nobody, and with the first 48 jobs, once.")
    if kind in ("table", "check") or kind == "command" and not (args[1:] and theirs): sys.exit(__doc__)
    name = ctypes.create_unicode_buffer(99); u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetThreadDesktop.restype = ctypes.c_void_p; u.GetUserObjectInformationW(ctypes.c_void_p(u.GetThreadDesktop(k.GetCurrentThreadId())), 2, name, ctypes.sizeof(name), None)
    flag = "TerpPilotBench" + os.environ.get("TERPPILOT_LAB", "")
    if k.OpenMutexW(0x100000, False, flag): sys.exit("This test is running already. Two at once would close each other's browser.")
    if kind != "hand" and "here" not in given and not name.value.startswith("TerpPilotLab"):       # never on the desktop somebody is using
        sys.exit(subprocess.run([sys.executable, str(HERE / "aside.py"), str(Path(__file__).resolve()), *sys.argv[1:]]).returncode)
    k.CreateMutexW(None, False, flag)           # kept until this program ends
    from desk import SCRATCH
    jobs_, version = jobs(which); sealed = which == "second" or which.endswith(".txt")
    only = next(([o.strip() for o in a[5:].split(";")] for a in given if a.startswith("only=")), None)
    if only and sealed: sys.exit("These jobs are only run all together. Picking some of them would be tuning.")
    todo = [t for t in jobs_ if not only or t["name"] in only or t["group"] in only]
    if kind == "hasty": todo = [t for t in todo if t.get("hasty") or t.get("yes") is not None]
    if not todo: sys.exit("There is no such group or task: " + "; ".join(dict.fromkeys(t["group"] for t in jobs_)))
    if kind in ("key", "hasty"): who = Planner(dict(name="The answer key" if kind == "key" else "A hasty assistant", model=""), functools.partial(script_for, kind, which))
    elif kind == "nobody": who = Nobody()
    elif kind == "hand": who = Hand(args[1] if len(args) > 1 else "by hand")
    elif kind == "command": who = Command(args[1], theirs)
    else:
        import parts; from brain import make as brain_of; from pilot import DESK, SYSTEM
        model = args[1] if len(args) > 1 else sums.first(kind); where = next((a for a in args if a.startswith("http")), None); effort = {"effort": a[7:] for a in given if a.startswith("effort=")}
        if extra := {k: json.loads(v) for k, _, v in (a[6:].partition(":") for a in given if a.startswith("extra="))}: effort["extra"] = extra
        setup = dict(brain=parts.mind(dict(use=dict(codex="chatgpt").get(kind, kind), model=model, **({"address": where} if where else {}), **effort), 0, parts.FILE))
        def fresh(task): b = brain_of("brain", SYSTEM + DESK, setup=setup); b.ask('Warm up. Reply with {"do":"look"} only.'); return b
        who = Planner(dict(name="TerpPilot", model=model, **effort), fresh)
    who.careless = kind == "hasty"
    about = dict(who.about, test=version, date=time.strftime("%Y-%m-%d"), tasks=len(todo), of=len(jobs_), **sums.made_with(), **(dict(set=Path(which).name) if which else {}), **(dict(control=True) if kind in ("key", "hasty", "nobody") else dict(theirs=True) if kind in ("command", "hand") else {}))
    if "aloud" in given: import spoken; return spoken.main(todo, who, about, SCRATCH)
    model, files, wrong = sums.filed(who.about["model"] or who.about["name"]), [], []
    try:
        for n in range(runs):
            results, out = [], SCRATCH / f"bench-{'second-' if sealed else ''}{model}-{time.strftime('%Y%m%d-%H%M%S')}.json"; files.append(out)
            if runs > 1: print(f"Run {n + 1} of {runs}", flush=True)
            for t in todo:
                try: r = play(t, who, SCRATCH)
                except (Exception, SystemExit) as e: r = dict(task=t["name"], group=t["group"], ok=False, verdict="the test broke off", said_done=False, turns=[], asked=[], needless=0, first_ms=None, last_ms=None, one_go=False, touched=[], error=bare(e), **(dict(cost=c) if (c := who.cost()) else {}))
                results.append(r); save(out, about, results, sealed)
                if sealed: print(f"job {len(results)} of {len(todo)} is over", flush=True)            # not how it went: what nobody sees nobody can tune for
                else:
                    print(f"{'PASS' if r['ok'] else 'FAIL'} {t['group'][:16]:16} {t['name'][:26]:26} first {str(r['first_ms']):>6} last {str(r['last_ms']):>6} ms | " + ("" if r["ok"] else r["verdict"].upper() + " | ") + " / ".join(x["say"][:100] for x in r["turns"]) + (f" | asked {r['asked']}" if r["asked"] else ""), flush=True)
                    if not r["ok"]: print("      ", r.get("error") or json.dumps([(x["end"], x.get("steps"), x.get("trouble")) for x in r["turns"]], ensure_ascii=False)[:900], "\n       at the end:", json.dumps(r.get("end"), ensure_ascii=False)[:500], flush=True)
                if "error" in r and "SystemExit" in r["error"]: raise SystemExit(r["error"])
            if about.get("control"): wrong += proves(kind, todo, results)
    finally:
        who.close(); import lab_chrome
        if lab_chrome.mine(): lab_chrome.stop()
        files = [f for f in files if f.exists()]
        if files: print(); tables(files, price); print()
        for f in files: print("The whole record:", f, "\nIts checksum:  ", json.loads(f.read_text("utf-8"))["sha256"], flush=True)
    if about.get("control"):
        print("\nThe test itself is right: every job came out as it has to." if not wrong else f"\nTHE TEST ITSELF IS NOT RIGHT, in {len(wrong)} jobs:" + ("" if sealed else "".join(f"\n    {name}: {why}" for name, why in wrong)))
        sys.exit(bool(wrong))


if __name__ == "__main__": main()
