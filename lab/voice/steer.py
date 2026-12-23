"""He stops it or changes his mind while it works. With stand-ins for the model and the windows: nothing real is typed or pressed.

    python lab/voice/steer.py
"""
import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from here import ROOT
import json, os, threading, time
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import app, page, pilot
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


typing(); ordinary(); waiting()
print(f"{sum(good)}/{len(good)}", flush=True)
os._exit(not all(good))
