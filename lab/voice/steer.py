"""He stops it or changes his mind while it works. With stand-ins for the model and the windows: nothing real is typed or pressed.

    python lab/voice/steer.py
"""
import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from here import ROOT
import json, os, queue, threading, time
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import app, page, pilot, words
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def until(test, wait=3):
    end = time.perf_counter() + wait
    while not test() and time.perf_counter() < end:
        time.sleep(.005)
    return test()


class Brain:
    """Answers with the lines that the test gives for a prompt."""
    long, name, slow = 10 ** 9, "b", False
    def __init__(self, says, wait=0): self.says, self.wait, self.asked, self.dropped = says, wait, [], False
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); self.dropped, end = False, time.perf_counter() + self.wait
        while time.perf_counter() < end and not self.dropped: time.sleep(.005)
        if not self.dropped: on_text("".join(json.dumps(x) + "\n" for x in self.says(text)))
        return dict(final="", text="")
    def drop(self): self.dropped = True; return True


class Web(page.Page):
    """One web page with one box. What is typed shows a moment later, as in a browser."""
    def __init__(self, tells=True, lag=.02):
        self.at, self.title, self.app, self.url, self.tabs, self.snapshot, self.blind, self.text = dict(pid=1, window_id=7), "Notes", "chrome.exe", "https://notes.example/", [], True, False, "Notes"
        self.typed, self.sent, self.tells, self.lag, self.options = "", [], tells, lag, {}
    @property
    def rows(self): return {1: dict(id=1, role="Edit", label="Note", value=self.value_of(None), enabled=True, selected=None, at=(0, 0, 9, 9), focused=True)}
    @property
    def body(self): return list(self.rows.values())
    def read(self): return self
    steady = read
    def describe(self): return "A page with one box."
    def lines(self, r): return False
    def point(self, r): return 1, 1
    def tap(self, x, y): pass
    def key(self, name): pass
    def put(self, r, value): self.typed = value
    def value_of(self, r): return self.typed if self.tells else ""
    def chars(self, text): self.sent.append(text); threading.Timer(self.lag, lambda: setattr(self, "typed", self.typed + text)).start()


LONG = " ".join(f"word{n}" for n in range(500))
DESK = Fake(describe=lambda w: "", current=lambda: None)
def hand(brain, call=None):
    l = pilot.TerpPilot(Fake(call=call), brain, lambda *a: False)
    l.reflex, l.pointed, l.touch, l.risk = lambda *a, **k: None, lambda g: "", lambda *a, **k: None, lambda *a: None
    return l
def stop(l): l.halted = True; l.brain.drop()
def types(what, then="Written."): return lambda text: [what, dict(do="done", say=then, expect=[{"id": 1, "value": LONG}])]


def typing():
    l, web = hand(Brain(types(dict(do="set", id=1, value=LONG)))), Web(); out = []
    t = threading.Thread(target=lambda: out.append(l.run("write it down", web, 4, DESK, []))); t.start()
    until(lambda: len(web.typed) > 200); stop(l); at = time.perf_counter(); t.join(5); took = time.perf_counter() - at; time.sleep(.1); r, there = out[0], web.typed
    check("a stop in the middle of a long text leaves the rest out", r["status"] == "stopped" and 200 < len(there) < len(LONG) / 2 and LONG.startswith(there) and took < .3, (r["status"], len(there), took))
    check("he is told that a part is there", "What was typed so far is still there" in app.stopped_after(r["steps"]), r["steps"])
    check("and it can be taken out again", l.draft and l.past.last()[1] == dict(do="set", id=1, value=""), l.draft)
    l, web = hand(Brain(types(dict(do="set", id=1, value=LONG)))), Web(lag=.002)
    r = l.run("write it down", web, 4, DESK, []); check("without a stop all of it arrives, in order", r["status"] == "done" and web.typed == LONG, (r, web.typed[-60:]))
    l, web = hand(Brain(types(dict(do="set", id=1, value=LONG)))), Web(lag=.002); l.clear.clear(); n = []
    t = threading.Timer(.3, lambda: (n.append(len(web.sent)), l.clear.set())); l.clear.set(); threading.Timer(.02, l.clear.clear).start(); t.start()
    r = l.run("write it down", web, 4, DESK, []); check("half a stop only holds it up", r["status"] == "done" and web.typed == LONG and n[0] < len(LONG) // page.PIECE, (r["status"], n))
    web = Web(tells=False); start = time.perf_counter(); web.pour(LONG, web.rows[1]); check("a box that does not say what is in it gets the text without waiting for each piece", "".join(web.sent) == LONG and time.perf_counter() - start < .6, time.perf_counter() - start)
    web = Web(lag=1); start = time.perf_counter(); web.pour("short and sweet", web.rows[1]); check("a short text waits for nothing", web.sent == ["short and sweet"] and time.perf_counter() - start < .05, web.sent)


class Win(pilot.Window):
    """An ordinary window with one field."""
    def __init__(self): super().__init__(None, 1, 5); self.app, self.title, self.text, self.snapshot, self.rows = "notes.exe", "Notes", "Notes", "s", {1: dict(role="Edit", label="Note", value="")}
    def read(self): return self
    def describe(self): return "A window with one field."


def ordinary():
    parts, win = [], Win()
    def call(tool, text="", **k): parts.append(text); time.sleep(.02); return dict(ok=True, ms=1, text="", data={}, image=None)
    l = hand(Brain(types(dict(do="type", text=LONG))), call); threading.Timer(.15, stop, (l,)).start(); r = l.run("write it down", win, 4, DESK, [])
    check("an ordinary window gets long text in pieces, and a stop gets through", r["status"] == "stopped" and 1 < len(parts) < len(LONG) / pilot.PIECE and LONG.startswith("".join(parts)) and r["steps"][-1].get("cut"), (r["status"], len(parts)))
    parts.clear(); l = hand(Brain(lambda text: [dict(do="type", text=LONG), dict(do="answer", say="ok")]), call); l.run("write it down", win, 4, DESK, []); check("all of it without a stop", "".join(parts) == LONG, len(parts))
    did = []; l = hand(Brain(types(dict(do="set", id=1, value=LONG)), wait=2), lambda tool, **k: did.append(tool) or dict(ok=True, ms=1, text="", data={}, image=None)); threading.Timer(.15, stop, (l,)).start(); at = time.perf_counter(); r = l.run("write it down", win, 4, DESK, []); took = time.perf_counter() - at; time.sleep(.2)
    check("a stop while it still thinks: nothing is written at all", r["status"] == "stopped" and not did and took < .4 and app.stopped_after(r["steps"]) == "Stopped before I changed anything.", (r, did, took))
    l = hand(None); l.brain = Brain(types(dict(do="set", id=1, value=LONG))); l.hands = Fake(call=lambda *a, **k: (stop(l), dict(ok=True, ms=1, text="", data={}, image=None))[1]); at = time.perf_counter(); r = l.run("write it down", win, 4, DESK, [])
    check("a stop right after the text went in at once: no claim that it is done, and he hears how to get it out", r["status"] == "stopped" and time.perf_counter() - at < .3 and "undo that" in app.stopped_after(r["steps"]), r)
    check("the usual words after a stop", app.stopped_after([dict(do="click")]) == "Stopped. 1 step had already run." and app.stopped_after([dict(do="click"), dict(do="click")]).startswith("Stopped. 2 steps"), "")


def waiting():
    """A page that never comes up: the stop does not wait for it."""
    import desktop
    d = desktop.Desktop.__new__(desktop.Desktop); d.windows, d.opener, d.go_on = lambda: [], lambda url: None, lambda: None
    d.describe = lambda w=None: ""
    l = hand(Brain(lambda text: [dict(do="go", url="https://slow.example/", say="Opened.")])); threading.Timer(.2, stop, (l,)).start(); at = time.perf_counter(); r = l.run("open the slow page", Win(), 4, d, [])
    check("a stop does not wait for a page that is still loading", r["status"] == "stopped" and time.perf_counter() - at < .6, (r, time.perf_counter() - at)); d.go_on(); check("and nobody else is held up afterwards", True)


def call(brain, window=None, kind="local", busy=lambda: False, stops=lambda: None):
    """A call with everything but the sound, the screen and the model. Requests are carried out as always."""
    s = app.Session.__new__(app.Session); s.pushed, s.told, s.results = [], [], []
    s.push = lambda **m: s.pushed.append(m); s.log = lambda k, **f: s.results.append(f) if k == "result" else None
    s.voice = Fake(say=s.told.append, know=lambda t: None, kind=kind, hush=lambda: None, sure=True)
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.head = queue.Queue(), None, 0.0, None, "live", 1, None
    s.ears, s.lane, s.outcome, s.asked, s.asking = Fake(talking=False), threading.RLock(), None, (0.0, 0.0), threading.Lock()
    s.host = Fake(stop=stops, busy=busy, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, around=lambda: "", owner=lambda do: None)
    s.quiet, s.moved, s.file, s.last, s.goals, s.thinker = None, 0, None, None, 0, None; s.forget()
    s.terppilot = hand(brain); s.terppilot.approve, s.terppilot.host = s.approve, s.host
    s.desktop = Fake(current=lambda: window, describe=lambda w: "", numbers={})
    threading.Thread(target=s.work, daemon=True).start(); return s
def say(s, text): now = time.perf_counter(); s.turn_here(text, now - .4, now)                                                   # the local voice: this PC's ears are all there is
def hear(s, text): s.on_voice("heard", dict(text=text, final=False)); s.on_voice("heard", dict(text=text, final=True))          # the live voice
def idle(s, n=1): until(lambda: len(s.results) >= n, 6); return [r["status"] for r in s.results]


def in_time():
    did = []
    s = call(Brain(lambda text: [dict(do="set", id=1, value="x"), dict(do="answer", say="ok")]), Win()); s.terppilot.hands = Fake(call=lambda *a, **k: did.append(a) or dict(ok=True, ms=1, text="", data={}, image=None))
    window = s.desktop.current(); s.desktop.current = lambda: (s.stop(), window)[1]
    s.errand("write it", 2); check("a stop between taking a request and beginning it counts", idle(s) == ["stopped"] and not did, (s.results, did))
    s.desktop.current = lambda: window; s.errand("write it", 2); check("and the next request runs as always", idle(s, 2) == ["stopped", "answer"] and len(did) == 1, (s.results, did))
    import system
    for kind, stop_it in (("local", say), ("chatgpt", hear)):
        y, cancelled = system.System.__new__(system.System), []; y.halt, y.down, y.power = False, time.time(), Fake(cancel=lambda: cancelled.append(1) or True); s = call(Brain(None), kind=kind, busy=y.busy, stops=y.stop); y.host = Fake(say=s.told.append)
        stop_it(s, "Stop."); until(lambda: cancelled, 1); time.sleep(.05); stop_it(s, "Stop."); time.sleep(.5)
        check(f"stop keeps the PC on after the request to restart it is over, once, {kind} voice", cancelled == [1] and s.told == ["Okay, the PC stays on."], (cancelled, s.told))


def told_apart():
    """Changing what is being done, or something else: one more request, a remark, or a word that only begins the same way."""
    for text in ("no wait, go to the contact page instead", "No, wait. Go to the contact page instead.", "go to the contact page instead", "Actually make that five.", "No, the contact page.", "I meant the contact page", "no I said Leek soup",
                 "wrong page, go to contact", "never mind, open my notes", "stop, play the next one", "Stop. Go to the contact page.", "not that one, the blue one", "Okay. No wait, search for pancakes.", "uh no sorry I meant Sam", "actually the second one",
                 "no not the story page the contact page", "no, to Priya", "scratch that, write hello", "can you open the other one instead?", "no, delete the lamp order instead"):
        if not words.corrects(text): check(f"a correction: {text}", False)
    for text in ("also open my notes", "and then open my notes", "open my notes", "No wait, also add a lamp", "wait for it to load", "wait until it's done and then tell me", "no problem", "no thanks", "no, that's fine", "no, leave it", "No, don't open it.", "no, keep going", "no, go ahead", "wait, yes, do it",
                 "actually that's good", "actually the weather is nice", "actually I like this page", "stop the music", "stop scrolling", "cancel the timer for pasta", "stop", "no", "no wait", "wait, what's that?", "what should I do instead?", "That's wrong.", "actually yes",
                 "no it's the weather app that is slow", "when you're done, open the contact page instead of the story page", "scroll down"):
        if words.corrects(text): check(f"no correction: {text}", False)
    check("only waiting", all(map(words.wavers, ("no wait", "Wait, wait.", "hang on", "no no no"))) and not any(map(words.wavers, ("no", "wait for it", "actually", "no wait the contact page", "okay"))))


class Site(Web):
    """A small website. Its pages have the same links, each with new numbers, and a new page takes a moment."""
    PAGES = ("Home", "Recipes", "Story", "Contact")
    def __init__(self): super().__init__(); self.place, self.first, self.pressed, self.title = "Home", 10, [], "Home"; self.go("Home")
    def go(self, name): self.place, self.first, self.title, self.url, self.text = name, self.first + 10, name, f"https://shop.example/{name.lower()}", f"{name} page. Home Recipes Story Contact"
    @property
    def rows(self): return {self.first + n: dict(id=self.first + n, role="Hyperlink", label=name, value="/" + name.lower(), enabled=True, selected=None, at=(0, n, 9, n + 1), focused=False) for n, name in enumerate(self.PAGES)}
    def describe(self): return f"Window: {self.title}\nAddress: {self.url}\n" + "\n".join(f'[{i}] hyperlink "{r["label"]}"' for i, r in self.rows.items())
    def click(self, r): self.pressed.append(r["label"]); threading.Timer(.03, self.go, (r["label"],)).start()
    def settle(self, wait=None): time.sleep(.08); return self
    def id(self, name): return self.first + self.PAGES.index(name)


def wanders(site, second):
    """A model that goes round the site for the first request, and does second(text, how often it was asked for it) for the other one."""
    n = []
    def says(text):
        if '"look at every recipe' in text.split("\n")[0] or "Continue with the same goal" in text and not n:
            time.sleep(.05); return [dict(do="click", id=site.id("Recipes" if site.place != "Recipes" else "Home")), dict(do="look")]
        n.append(text); return second(text, len(n))
    return Brain(says)


ROUND, OTHER = "look at every recipe and tell me the best one", "No wait, go to the contact page instead."
def right(site): return lambda text, n: [dict(do="click", id=site.id("Contact")), dict(do="done", say="The contact page is open.", expect=[dict(address="/contact")])]
def begun(brain, site, kind="local", first=ROUND):
    s = call(brain, site, kind); s.jobs.put((s.epoch, first, [], None)); until(lambda: len(site.pressed) > 1 or brain.wait); return s


def changes_mind():
    for name, tell in dict(spoken=say, typed=lambda s, text: s.wrote_in(text), live=lambda s, text: (hear(s, text), s.on_voice("handoff", dict(id="x", text=text, talk=[])))).items():
        site = Site(); brain = wanders(site, right(site)); s = begun(brain, site, "chatgpt" if name == "live" else "local"); before = len(site.pressed); tell(s, OTHER)
        got = idle(s, 2); after = site.pressed[before:]
        check(f"the job ends at once and the other one is done, {name}", got == ["stopped", "done"] and site.place == "Contact" and after.count("Contact") == 1 and len(after) < 3, (got, site.place, after))
        ask = next((x for x in brain.asked if x.startswith('Goal: "No wait')), ""); check(f"the model is told what he had asked and what ran of it, {name}", ROUND in ask and '"do": "click"' in ask and f"Address: {site.url}" not in ask and "Address: https://shop.example/" in ask, ask[:900])
        check(f"nothing is said about the stop, {name}", s.told == [] or s.told == ["The contact page is open."], s.told)
    site = Site(); wrong = lambda text, n: [dict(do="click", id=site.id("Story")), dict(do="done", say="I opened the contact page.", expect=[dict(changed=site.id("Story"))])] if n == 1 else right(site)(text, n)
    brain = wanders(site, wrong); s = begun(brain, site); say(s, OTHER); got = idle(s, 2)
    check("it pressed Story and said the contact page was open: that does not pass, and it is put right", got == ["stopped", "done"] and site.pressed[-2:] == ["Story", "Contact"] and s.results[-1]["say"] == "The contact page is open.", (got, site.pressed, s.results))
    site = Site(); brain = wanders(site, right(site)); s = begun(brain, site); s.jobs.put((s.epoch, "open my notes", [], None)); say(s, OTHER); idle(s, 2)
    check("what was waiting is not lost", s.jobs.empty() and any("open my notes" in x and "has not begun" in x for x in brain.asked), brain.asked[-1][:600])
    site = Site(); brain = wanders(site, right(site)); s = begun(brain, site); say(s, "Also open my notes."); time.sleep(1.2); going = s.active == ROUND and not s.results; queued = s.jobs.qsize(); s.stop(); idle(s)
    check("one more request waits for its turn", going and queued == 1, (going, queued, s.results))
    site = Site(); brain = wanders(site, right(site)); s = begun(brain, site); say(s, "No, wait."); idle(s); n = len(site.pressed); time.sleep(.3); still = len(site.pressed) == n; say(s, "Go to the contact page."); got = idle(s, 2)
    check("no wait, and only then what he wants", still and got == ["stopped", "done"] and site.place == "Contact" and any(ROUND in x and "contact page" in x.split(chr(10))[0] for x in brain.asked), (still, got, site.pressed))
    site = Site(); brain = wanders(site, lambda text, n: (time.sleep(.5), [dict(do="click", id=site.id("Story")), dict(do="look")])[1] if '"No, the story' in text.split("\n")[0] else right(site)(text, n)); s = begun(brain, site); say(s, "No, the story page."); until(lambda: s.active == "No, the story page."); time.sleep(.1); s.asked = (0, 0); say(s, "No, the contact page."); got = idle(s, 3)
    check("he changes it twice", got == ["stopped", "stopped", "done"] and site.place == "Contact" and all(x in brain.asked[-1] for x in (ROUND, "No, the story page.")), (got, site.pressed, brain.asked[-1][:500]))
    site = Site(); brain = wanders(site, right(site)); s = begun(brain, site); say(s, "Stop."); idle(s); s.jobs.put((s.epoch, "go to the contact page", [], None)); idle(s, 2)
    check("after a plain stop the next request stands on its own", ROUND not in brain.asked[-1] and s.told[0].startswith("Stopped."), (brain.asked[-1][:300], s.told))


def never_a_yes():
    """A question is open when he changes his mind: nothing goes out, and the new job has to ask again."""
    class Shop(Site):
        PAGES = ("Home", "Delete lamp order", "Delete mat order")
        def settle(self, wait=None): return self
    site = Shop(); one = lambda name, end: [dict(do="click", id=site.id(name)), dict(do="done", say=end, expect=[dict(address="/delete")])]
    brain = Brain(lambda text: one("Delete lamp order", "Gone.") if "lamp" in text.split("\n")[0] and "instead" not in text.split("\n")[0] else one("Delete mat order", "Gone."))
    s = call(brain, site); del s.terppilot.risk; s.jobs.put((s.epoch, "delete the lamp order", [], None)); until(lambda: s.pending); s.pending["put"] = time.perf_counter() - 1
    first = s.pending["what"]; say(s, "No wait, delete the mat order instead."); until(lambda: s.pending and s.pending["what"] != first, 4); again = s.pending and s.pending["what"]
    check("a change of mind is a no to the open question, and the new thing is asked about", first == "Delete lamp order" and again == "Delete mat order" and not site.pressed, (first, again, site.pressed)); s.answer(False, "test")
    idle(s, 2); check("still nothing was pressed", not site.pressed, site.pressed)
    s = call(Brain(None), Site()); s.active, s.terppilot.guest = "agent: tidy up", True; check("another program's job is not his to be corrected", not s.turn_round(OTHER) and s.broken is None)


typing(); ordinary(); waiting(); in_time(); told_apart(); changes_mind(); never_a_yes()
print(f"{sum(good)}/{len(good)}", flush=True)
os._exit(not all(good))
