"""A timer that runs already: more time, less time, pause, go on, also after a restart. No model, no window, no sound.
Windows' own list of notifications is a stand-in here, a dictionary behind the same three calls; lab/bell_test.py has the real one.

    python lab/timers_test.py
"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ.setdefault("TERPPILOT_LAB", "timers"); HOME = Path(SCRATCH + "/timers-test"); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
import habits, pc, reflex, undo, when
count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1; print("PASS" if good else "FAIL", f"{name:86}", note if not good else "", flush=True)


def until(test, wait=3.0):
    end = time.time() + wait
    while not test() and time.time() < end: time.sleep(.005)
    return test()


class WindowsList:
    """What Windows would ring for. deaf: it takes no change. mute: it does not even say what it has."""
    def __init__(self): self.rows, self.on, self.deaf, self.mute, self.calls = {}, True, False, False, []
    def keep(self, rows, only=""): self.calls.append(set(rows)); time.sleep(.01); self.rows = self.rows if self.deaf else dict(rows); return not self.deaf
    def list(self, otherwise=frozenset()): return otherwise if self.mute else set(self.rows)
    def shown(self): return set()


class World:
    """The real timers and the real habits, on their own file, with this Windows."""
    def __init__(self, name, box=None):
        self.box, self.rang, self.told, self.file = box or WindowsList(), [], [], HOME / f"{name}.json"
        self.timers = pc.Timers(self.file, lambda what, late: self.rang.append(what), self.box)
        self.past = undo.Past(); self.past.begin()
        host = Fake(data=HOME / name, said="", desktop=None, push=lambda **k: None, log=lambda *a, **k: None, approve=lambda *a: True, timers=self.timers, terppilot=Fake(past=self.past), say=lambda text, *a: self.told.append(text)); host.data.mkdir(exist_ok=True)
        self.host, self.h = host, habits.Habits(host)
    def step(self, text): self.host.said = self.host.asked = text; return self.h.quick(reflex.plain(reflex.gist(text)))
    def __call__(self, text):
        step = self.step(text); self.told.clear(); return self.h.serve(step) if step else None
    def left(self, what): return next((round(t.get("left") or t["at"] - time.time()) for t in self.timers.all if t["what"] == what), None)
    def on_disk(self): return json.loads(self.file.read_text("utf-8"))
    def names(self): return {self.timers.name(t) for t in self.timers.list}
    def back(self): deeds = self.past.jobs()[0]; return [x for d in deeds for x in (d.back() or [])], deeds
    def close(self): self.h.close(); self.timers.close()


def near(a, b): return a is not None and abs(a - b) <= 2


# ---- what it understands -------------------------------------------------------
MORE = {"five more minutes on the pasta": (300, "pasta"), "Add five minutes to the pasta timer.": (300, "pasta"), "another two minutes on the pasta": (120, "pasta"), "add another minute to the timer": (60, ""), "one more minute on the timer": (60, ""),
        "add 30 seconds to the timer": (30, ""), "give the pasta five more minutes": (300, "pasta"), "extend the pasta timer by half an hour": (1800, "pasta"), "make the timer ten minutes longer": (600, ""), "add an extra five minutes to the pasta": (300, "pasta"),
        "put five more minutes on the timer for the pasta": (300, "pasta"), "add ten minutes": (600, ""), "add an hour and a half to the timer": (5400, ""), "can you add five minutes to the timer please": (300, "")}
LESS = {"take two minutes off": (120, ""), "take two minutes off the pasta": (120, "pasta"), "take a minute off the timer": (60, ""), "shorten the timer by two minutes": (120, ""), "make the pasta timer two minutes shorter": (120, "pasta"), "subtract 30 seconds from the timer": (30, "")}
HOLD = {"pause the timer": "", "Pause the pasta timer.": "pasta", "pause the timer for the pasta": "pasta", "put the timer on hold": "", "hold the timer": ""}
GO_ON = {"carry on with the timer": "", "resume the timer": "", "continue the pasta timer": "pasta", "unpause the timer": "", "start the timer again": "", "let the timer run on": ""}
said = lambda text: when.change(habits.key(reflex.plain(reflex.gist(text))))
for act, rows in (("more", MORE), ("less", LESS)):
    for text, want in rows.items(): c = said(text) or {}; ok(f"{act}: {text}", (c.get("act"), c.get("seconds"), c.get("name")) == (act, *want), c)
for act, rows in (("pause", HOLD), ("on", GO_ON)):
    for text, want in rows.items(): c = said(text) or {}; ok(f"{act}: {text}", (c.get("act"), c.get("name")) == (act, want), c)
ok("all of them", all((said(t) or {}).get("every") for t in ("pause all timers", "pause the timers", "resume both timers", "pause all of my timers")), said("resume both timers"))

w = World("words"); w.timers.add(600, "pasta"); w.timers.add(900, "video")
MUSIC = ["pause", "Pause.", "pause it", "pause the music", "pause the video", "pause this", "resume", "resume the video", "play", "continue", "carry on", "continue playing", "unpause", "hold on", "stop", "pause the pasta", "put it on pause"]
for text in MUSIC: ok(f"not the timer, though one runs: {text}", w.step(text) is None, w.step(text))
ok("pause alone is the music", all(reflex.find(t, Fake(at={}, url="", tabs=[], body=[], tap=1)).value == "pause" for t in ("pause", "pause the music", "pause the video")))
for text in ("set a timer for ten minutes", "five more minutes", "five minutes for the pasta", "add milk to the pasta list", "add five minutes to the meeting", "add five minutes to it", "take the last two minutes off", "skip ahead two minutes", "go back five minutes", "take five", "give me five more minutes", "pause the timer and open YouTube", "pause the timer in five minutes",
             "pause the timer on the page", "pause the egg timer", "add five more slides to the deck", "start the timer", "restart the timer", "five more minutes on the pasta and the rice", "make it five minutes longer", "how do I pause the timer", "don't pause the timer", "add zero minutes to the timer", "add a few minutes to the timer", "take a break"):
    ok(f"left alone: {text}", w.step(text) is None, w.step(text))
ok("what only looks is still answered", "Pasta rings in 10 minutes" in w("how long is left on the pasta timer"))
w.timers.put([]); ok("none of ours runs: he means one on the screen", not any(w.step(t) for t in [*MORE, *LESS, *HOLD, *GO_ON]))
w.timers.set(dict(at="07:00", alarm=True)); w.timers.set(dict(at="09:00", days="daily", **{"for": "to take my pills"})); ok("alarms and reminders at a time on the clock are no timers", not any(w.step(t) for t in ("pause the timer", "add five minutes", "pause all timers"))); w.timers.put([]); w.close()

w = World("only-reminders")
pasta = w.timers.add(600, "pasta")
w.host.said = "Please delete all my reminders."
for label in ("all reminders", "pasta"):
    try:
        w.timers.cancel(label, order=w.host.said)
    except pc.Trouble:
        pass
    ok("last timer stays after a reminder cancellation by " + label, w.timers.all == [pasta])
note = w.timers.add(300, "to stretch")
try:
    w.h.serve(dict(act="timers", cancel=True, ids=[w.timers.name(t) for t in w.timers.all]))
except pc.Trouble:
    pass
ok("a mixed selection changes neither item", len(w.timers.all) == 2)
w.h.serve(dict(act="timers", cancel=True, ids=[w.timers.name(note)]))
ok("a reminder can still be removed beside a timer", w.timers.all == [pasta])
w.timers.cancel("pasta", order="cancel the pasta timer")
ok("the timer itself can be removed by name", not w.timers.all)
w.close()

from datetime import datetime, timedelta
tomorrow = datetime.now() + timedelta(days=1)
w = World("numeric-label")
w.timers.add(600, "50")["at"] = tomorrow.replace(hour=5, minute=0, second=0).timestamp()
w.timers.add(600, "5")["at"] = tomorrow.replace(hour=6, minute=0, second=0).timestamp()
ok("a different leading zero does not pick a timer by hour", not w.step("cancel the timer for 05"))
w("cancel the 5 timer")
ok("numeric name wins over coincidental hour", [t["what"] for t in w.timers.all] == ["50"])
w.close()
w = World("numeric-missing")
w.timers.add(600, "50")["at"] = tomorrow.replace(hour=5, minute=0, second=0).timestamp()
try: w.timers.cancel("5")
except pc.Trouble: pass
ok("a missing numeric label does not fall back to the hour", [t["what"] for t in w.timers.all] == ["50"])
w("cancel the timer at 5")
ok("an explicit hour still works for a numbered timer", not w.timers.all)
w.close()

w = World("patch-version"); w.timers.add(600, "Version 2.2.1")
ok("the shorter version cannot select a patch release", not any(w.step(text) for text in ("cancel the Version 2.2 timer", "cancel the timer for version 2.2", "pause the version 2 2 timer", "add five minutes to the version 2 2 timer")))
try: w.timers.cancel("version 2.2"); kept = False
except pc.Trouble: kept = True
ok("direct cancellation also checks the whole version", kept and len(w.timers.list) == 1)
ok("the patch release can be selected by its own name", (w.step("cancel the Version 2.2.1 timer") or {}).get("cancel") == "Version 2.2.1")
w.timers.add(600, "Version 2.2")
ok("both present: only the shorter version is selected", (w.step("cancel the Version 2.2 timer") or {}).get("cancel") == "Version 2.2")
w.close()

w = World("numbered names")
for label in ("Version2_2025", "Version2 2025", "Invoice 42 2025", "Invoice 42 2025-04-01"):
    w.timers.add(600, label)
    name = "Version2" if label.startswith("Version") else "Invoice 42"
    ok(f"a timer name is not a dated file: {label}", not w.step("pause the timer for " + name))
w.close()

w = World("versions"); w.timers.add(600, "Version 2.3")
ok("one 2 cannot pause, extend or cancel version 2.3 as version 2.2", not any(w.step(text) for text in ("pause the version 2 2 timer", "add five minutes to the version 2 2 timer", "cancel the version 2 2 timer")))
try: w.timers.cancel("version 2.2"); kept = False
except pc.Trouble: kept = True
ok("no confirmation available for the wrong version: it stays", kept and len(w.timers.list) == 1)
w("pause the version 2 3 timer")
ok("only its own name can resume the paused timer", not w.timers.list and not w.step("resume the version 2 2 timer") and w.step("resume the version 2 3 timer"))
w.timers.add(600, "Version 2.2"); r = w("how long is left on the version 2 2 timer") or ""
ok("only the requested version is read back", "Version 2.2" in r and "Version 2.3" not in r, r)
ok("the duration does not override different versions", [t["what"] for t in w.timers.set_for("10 minute version 2 2 timer")] == ["Version 2.2"])
w("resume the version 2 3 timer"); ok("both are running after resume", len(w.timers.list) == 2 and not w.timers.paused); w.close()

# ---- one timer, and Windows' list with it -------------------------------------------
w = World("one"); w.timers.add(600, "pasta"); until(lambda: w.box.rows); before = w.names()
for text in ("cancel the 10 minute timer for rice", "cancel the pasta timer for soup", "cancel the pasta timer for 20 minutes", "stop the pasta timer about rice"):
    step = w.step(text)
    ok("keep both descriptions: " + text, step is None and w.names() == before, step)
ok("a single timer name still works", (w.step("cancel the pasta timer") or {}).get("cancel"))
ok("he may still say 'to the clip' after a bare time", w.step("add five seconds").get("more") and not w.step("add five seconds to the clip"))
w.timers.mentioned = {i: time.monotonic() - 1 for i in before}
ok("a timer not mentioned lately leaves a bare edit alone", not w.step("cut 10 seconds off") and not w.step("add five seconds"))
ok("the timer itself still works", w.step("cut 10 seconds off the timer") and w.step("add five seconds to the pasta"))
w("how long is left on the pasta timer")
ok("a question names the timer again", w.step("cut 10 seconds off"))
w.timers.mentioned.clear()
r = w("five more minutes on the pasta"); ok("five more minutes: fifteen left, and only the app says it", near(w.left("pasta"), 900) and not w.told and "15 minutes" in r and "pasta timer" in r, (r, w.told))
ok("Windows has the new time and not the old one, when it says so", set(w.box.rows) == w.names() and not before & set(w.box.rows), w.box.rows); ok("so does the file", len(w.on_disk()) == 1 and near(w.on_disk()[0]["at"] - time.time(), 900))
r = w("take two minutes off"); ok("take two minutes off", near(w.left("pasta"), 780) and set(w.box.rows) == w.names(), (r, w.left("pasta")))
r = w("take twenty minutes off the timer"); ok("more than is left: nothing changes, and it says so", near(w.left("pasta"), 780) and "only 13 minutes left" in r and not r.startswith("Okay"), r)
w.past.begin(); w("add ten minutes to the timer"); bad, deeds = w.back(); ok("undo that: the old time, at Windows too", not bad and near(w.left("pasta"), 780) and set(w.box.rows) == w.names() and deeds[0].said.endswith("as it was."), (bad, deeds))
r = w("pause the timer"); ok("pause the timer", not w.timers.list and near(w.timers.paused[0]["left"], 780) and "paused, with 13 minutes left" in r, r); ok("Windows has nothing left to ring for", not w.box.rows, w.box.rows)
r = w("pause the timer"); ok("twice: it says so", "paused already" in r and not r.startswith("Okay") and len(w.timers.all) == 1, r)
r = w("how long is left"); ok("how long is left, of one that stands", "Pasta is paused, with 13 minutes left" in (w("how long is left on the timer") or ""), w("how long is left on the timer")); ok("the brain is told", w.timers.describe() == ["pasta paused, with 13 minutes left"], w.timers.describe()); ok("the panel shows it, without a time to count to", [(x["about"], x.get("at")) for x in w.h.listed()["timers"]] == [("Paused, 13 minutes left", None)], w.h.listed()["timers"])
w("add two minutes to the pasta"); ok("more time for one that stands: it still stands", near(w.timers.paused[0]["left"], 900) and not w.timers.list and not w.box.rows)
r = w("carry on with the timer"); ok("carry on with the timer", near(w.left("pasta"), 900) and not w.timers.paused and set(w.box.rows) == w.names() and "left" not in w.timers.list[0] and "rings in 15 minutes" in r, r); r = w("carry on with the timer"); ok("twice: it says that it runs", "is not paused" in r and not r.startswith("Okay"), r)
w.past.begin(); w("pause the timer"); w.back(); ok("undo a pause: it runs", near(w.left("pasta"), 900) and not w.timers.paused and set(w.box.rows) == w.names()); w("pause the timer"); w.past.begin(); w("resume the timer"); w.back(); ok("undo going on: it stands", len(w.timers.paused) == 1 and not w.timers.list and not w.box.rows)
w.past.begin(); w("cancel the timer"); ok("cancel one that stands", not w.timers.all and w.on_disk() == [], w.timers.all); w.back(); ok("undo that: it stands again and does not ring", len(w.timers.paused) == 1 and not w.timers.list and not w.rang)
w.h.clicked(dict(do="remove", id=w.h.listed()["timers"][0]["id"])); ok("removed in the panel", not w.timers.all and w.on_disk() == []); w.close()

# ---- closed while it stands -----------------------------------------------------------
w = World("hurry"); keep = w.box.keep; w.box.keep = lambda rows, only="": (time.sleep(.15), keep(rows))[1]; w.timers.add(60, "eggs"); time.sleep(.05); w("pause the timer"); w.close(); ok("paused and closed while Windows is still taking the one before: it does not ring for it", not w.box.rows, w.box.rows)
w = World("restart"); w.timers.add(2, "eggs"); w("pause the timer"); box = w.box; ok("paused with two seconds to go", w.timers.paused and not w.rang, (w.timers.all, w.rang)); w.close(); ok("closed: nothing on Windows' list, the file has what is left", not box.rows and [("left" in t) for t in w.on_disk()] == [True], (box.rows, w.on_disk()))
time.sleep(2.5); w = World("restart", box); time.sleep(.3); ok("opened after its time: still paused, not rung, not on Windows' list", len(w.timers.paused) == 1 and not w.timers.list and not w.rang and not box.rows, (w.timers.all, w.rang, box.rows))
w("carry on with the timer"); ok("and goes on from where it was: it rings, once", until(lambda: w.rang) and w.rang == ["eggs"] and not time.sleep(.2) and len(w.rang) == 1 and w.on_disk() == [], w.rang); w.timers.add(600, "tea"); w("pause the timer"); w.close()
(HOME / "bad.json").write_text('[{"at": 1, "what": "x", "left": -5}]', "utf-8"); w = World("bad"); ok("a spoiled line does not ring and is kept aside", not w.timers.all and (HOME / "bad.unreadable.json").exists() and not w.rang, (w.timers.all, w.rang)); w.close()

# The panel uses a timer's moment as its name, even while the timer is paused.
same_file = HOME / "same-moment.json"
same = pc.Timers(same_file, lambda *args: None, waits=True)
first = same.add(600, "pasta")
held = same.swap(first, dict(first, left=500))
other = same.again(dict(first, what="rice"))
ok("the new timer leaves the paused one its name", same.name(held) != same.name(other) and same.paused == [held] and same.list == [other], same.all)
same.close()
same_file.write_text(json.dumps([dict(first, what="rice"), held]), encoding="utf-8")
same = pc.Timers(same_file, lambda *args: None, waits=True)
ok("separate names after restart too", len({same.name(t) for t in same.all}) == 2 and same.paused == [held] and same.list[0]["what"] == "rice", same.all)
same.close()

# A persisted cancellation has to reach disk before the caller announces success.
from unittest.mock import patch
timer_file = HOME / "cancel-held.json"
group = pc.Timers(timer_file, lambda *args: None, waits=True)
saved = group.add(600, "orchid")
with patch.object(pc, "keep", side_effect=pc.Busy("the file is held")):
    transient = group.add(900, "aspen")
    ok("an unsaved timer can still be cancelled", group.trouble and group.drop(transient) and group.list == [saved])
    try: result = group.cancel("orchid")
    except pc.Trouble as e: result = str(e)
    ok("the saved timer stays when its cancellation cannot be written", "changed nothing" in result and group.list == [saved] and json.loads(timer_file.read_bytes()) == [saved], result)
group.close()
group = pc.Timers(timer_file, lambda *args: None, waits=True)
ok("a retry after restart cancels exactly once", group.list == [saved] and group.cancel("orchid") == saved and not group.drop(saved) and json.loads(timer_file.read_bytes()) == [])
group.close()

# Panel removal and a spoken selection must not silently split memory from disk.
group = pc.Timers(timer_file, lambda *args: None, waits=True)
first = group.add(600, "orchid")
second = group.swap(None, dict(at=first["at"] + 10, what="aspen", left=610))
panel = Fake(timers=group, show=lambda: None, host=Fake(said="cancel all timers"))
selection = dict(cancel=True, ids=[group.name(first), group.name(second)])
with patch.object(pc, "keep", side_effect=pc.Busy("the file is held")):
    try: habits.Habits.clicked(panel, dict(do="remove", id="timer " + group.name(first)))
    except pc.Trouble: pass
    ok("a blocked panel removal keeps the active row", group.all == [first, second] == json.loads(timer_file.read_bytes()))
    try: habits.Habits.clocks(panel, selection, None)
    except pc.Trouble: pass
    ok("a blocked batch also keeps the paused row", group.all == [first, second] == json.loads(timer_file.read_bytes()))
with patch.object(pc, "keep", wraps=pc.keep) as commits, patch.object(undo, "note") as recorded:
    habits.Habits.clocks(panel, selection, None)
    ok("one commit and one undo for both timers", commits.call_count == recorded.call_count == 1 and not group.all and json.loads(timer_file.read_bytes()) == [])
group.close()

for text in ("pause all timers for pasta", "resume both timers called pasta", "add two minutes to every timer for pasta"):
    change = when.change(text)
    ok(f"the name stays in {text}", change and change.get("every") and change["name"] == "pasta", change)
ok("two competing names", when.change("pause the rice timer for pasta") is None)
ok("all still means all", when.change("pause all timers") == dict(act="pause", name="", every=True))
ok("a while is no name", when.change("pause all timers for a bit") == dict(act="pause", name="", every=True) and when.change("resume both timers for us") == dict(act="on", name="", every=True))
w = World("named-group")
w.timers.add(600, "pasta"); w.timers.add(800, "pasta"); w.timers.add(900, "rice")
w("pause all timers for pasta")
ok("only the two pasta timers pause", [t["what"] for t in w.timers.list] == ["rice"] and len(w.timers.paused) == 2, w.timers.all)
w.close()

# ---- several ------------------------------------------------------------------------------
w = World("several"); w.timers.add(600, "pasta"); w.timers.add(1200, "rice"); w.timers.add(3000, "to call my mom")
w.timers.mentioned.clear()
ok("a bare adjustment before the timer question has no target", not w.step("take two minutes off"))
r = w("pause the timer"); ok("two run: it says which, and changes nothing", not w.timers.paused and "2 timers fit" in r and "pasta" in r and "rice" in r and "mom" not in r and "pause the pasta timer" in r, r); r = w("take two minutes off"); ok("so for the time", near(w.left("pasta"), 600) and near(w.left("rice"), 1200) and "take 2 minutes off the pasta timer" in r, r)
like = r.split('"')[1]; w(like); ok("what it proposes to say works", near(w.left("pasta"), 480), (like, w.left("pasta"))); w("pause the rice timer"); ok("by its name: only that one", [t["what"] for t in w.timers.paused] == ["rice"] and set(w.box.rows) == w.names() and len(w.timers.list) == 2)
w("carry on with the timer"); ok("only one stands: that is the one", not w.timers.paused); r = w("five more minutes on the mom"); ok("a reminder that runs down, by its name", near(w.left("to call my mom"), 3300) and "the reminder to call your mom now rings" in r.casefold(), r)
r = w("pause all timers"); ok("all of them", {t["what"] for t in w.timers.paused} == {"pasta", "rice"} and near(w.timers.list[0]["at"] - time.time(), 3300), w.timers.all); w("resume both timers"); ok("and on again", not w.timers.paused and set(w.box.rows) == w.names()); w.timers.put([])
w.timers.add(300, None); w.timers.add(900, None); r = w("add a minute to the timer"); ok("two without a name: by which rings first", "the first timer" in r, r); w(r.split('"')[1]); ok("the first timer", sorted(round((t["at"] - time.time()) / 60) for t in w.timers.list) == [6, 15], w.timers.list); w("pause the last timer"); ok("the last timer", near(w.timers.paused[0]["left"], 900)); w.close()

# ---- the wrong one of several ---------------------------------------------------------------
def some(name, *rows):
    x = World(name); [x.timers.add(s, what) for s, what in rows]; return x


def follow(x, text): return x(x(text).split('"')[1])                 # he says what it proposes
stand = lambda x: [(t["what"], round(t["left"])) for t in x.timers.paused]
w = some("exact", (600, "pasta"), (1200, "pasta sauce")); w("pause the pasta timer"); ok("pasta, beside pasta sauce: the one with just that name", stand(w) == [("pasta", 600)], stand(w)); w.close()
w = some("twins", (600, "pasta"), (1200, "pasta"), (300, "rice")); r = follow(w, "pause the pasta timer"); ok("two pastas and a rice: the first pasta, not the first of all", stand(w) == [("pasta", 600)], r); w.close()
w = some("stood", (100, None), (600, None), (900, None)); w("pause the first timer"); r = follow(w, "pause the timer"); ok("one stands, two run: the first that runs", stand(w) == [("Timer", 100), ("Timer", 600)], r); w.close()
w = some("mom", (100, "to call mom"), (600, None), (900, None)); r = follow(w, "pause the timer"); ok("the first timer is not a reminder", stand(w) == [("Timer", 600)], r); w.close()
w = some("meanwhile", (600, "pasta"), (900, "rice")); step = w.step("pause the timer"); w.timers.put(w.timers.list[1:])
try: r = w.h.serve(step)
except pc.Trouble as e: r = str(e)
ok("one of two rings before it is done: the other is not touched", "changed nothing" in r and not w.timers.paused, r); w.close()
w = some("back", (600, "pasta"), (900, "rice")); w("pause all timers"); w.past.begin(); w("resume both timers"); w.timers.put([t for t in w.timers.list if t["what"] == "rice"]); r = ""
try: w.back()
except undo.Left as e: r = str(e)
ok("undo for two, one has rung: the other goes back, and he hears it", [t["what"] for t in w.timers.paused] == ["rice"] and near(w.left("rice"), 900) and "Pasta: it has rung since" in r, (r, w.timers.all)); w.close()
w = some("half", (600, "pasta"), (900, "rice")); w.past.begin(); keep, writes = pc.keep, []; pc.keep = lambda *a: keep(*a) if not writes.append(1) and len(writes) < 2 else (_ for _ in ()).throw(pc.Trouble("the file is held"))
try: r = w("pause all timers")
except pc.Trouble as e: r = f"trouble: {e}"
finally: pc.keep = keep
ok("the second cannot be written down: he hears which one stands, and can undo it", "Okay" in r and "is as it was" in r and len(stand(w)) == 1 and w.past.jobs() and not w.back()[0] and not w.timers.paused, r); w.close()

# ---- beside the shopping list -----------------------------------------------------------------
import lists
w = World("beside"); L = lists.Lists(w.host); w.host.addons = dict(habits=w.h); L.serve(L.quick("add milk to my shopping list")); hers = lambda text: (setattr(w.host, "asked", text), L.quick(text))[1]
ok("no timer runs: ten eggs and ten minutes go on the list as before", hers("add ten eggs") and hers("add ten minutes")); w.timers.add(600, "pasta")
ok("one runs: minutes are for that, eggs still for the list", hers("add ten eggs") and not any(hers(t) for t in ("add ten minutes", "take two minutes off", "Add five minutes to the pasta timer.")) and w.step("add ten minutes")); w.close()

# ---- what must not be said ------------------------------------------------------------------
w = World("honest"); w.timers.add(600, "pasta"); until(lambda: w.box.rows); w.box.deaf = True; t = time.time(); r = w("pause the timer"); ok("Windows does not take it off: he hears that it may still ring, and soon", habits.UNSURE in r and time.time() - t < 2.5, r); w.box.deaf = False; until(lambda: w.timers.bell.keep({}) and not w.box.rows)
w.box.mute = True; r = w("resume the timer"); ok("Windows does not say what it has: that is no yes", habits.UNSURE in r, r); w.box.mute = False
keep, pc.keep = pc.keep, lambda *a: (_ for _ in ()).throw(pc.Trouble("timers.json is held by another program")); was = w.timers.all
try: r = w("pause the timer")
except pc.Trouble as e: r = f"trouble: {e}"
finally: pc.keep = keep
ok("not written down: nothing changed, and no okay", r.startswith("trouble") and "changed nothing" in r and w.timers.all == was and not w.told, (r, w.told, w.timers.all))
step = w.step("pause the timer"); w.timers.put([])
try: r = w.h.serve(step)
except pc.Trouble as e: r = str(e)
ok("it rang in between", r == "it has rung already", r); w.timers.add(600, "pasta")
try: r = w.h.serve(dict(do="habit", act="timers", change="pause", seconds=0, every=True, ids=list(w.names())))
except pc.Trouble as e: r = "refused"
ok("a step that a model wrote pauses nothing", r == "refused" and not w.timers.paused, r); w.close()
off = World("off"); off.timers.bell.on = False; off.timers.add(600, "pasta"); r = off("pause the timer"); ok("a PC without such a list: no word about it", habits.UNSURE not in r and off.timers.paused, r); off.close()

w = some("deaf", *[(600 + n, f"egg {n}") for n in range(4)]); until(lambda: len(w.box.rows) == 4); w.box.deaf = True; t = time.time(); r = w("pause all timers"); ok("four at once, and Windows takes none: he waits once, not four times", habits.UNSURE in r and time.time() - t < 3, time.time() - t); w.close()

# ---- while it rings --------------------------------------------------------------------------
rings = lambda *what: [dict(at=1, what=x) for x in what]; later = lambda text, *what: when.answer(when.unnamed(text, rings(*what)))
ok("five more minutes on the pasta, while it rings: it rings again then", later("Five more minutes on the pasta!", "pasta") == 300 and later("add two minutes to the pasta timer", "pasta") == 120)
ok("not when something else rings, or two do", later("five more minutes on the pasta", "rice") is None and later("five more minutes on the pasta", "rice", "pasta") is None and later("take two minutes off the pasta", "pasta") is None); ok("the other answers are as they were", (later("okay", "pasta"), later("snooze", "pasta"), later("five more minutes", "pasta"), later("open YouTube", "pasta")) == (0, 600, 300, None))
ok("the timer that rings is meant, not the one that still runs", all(later(x, "pasta") == 300 for x in ("add five minutes to the timer", "five more minutes on the timer", "add five minutes")) and later("add five minutes to all timers", "pasta") is None)
ok("but a reminder that rings is no timer", when.answer(when.unnamed("add five minutes to the timer", [dict(at=1, what="to take my pills", kind="reminder")])) is None)
print(f"{count[0]}/{count[1]}", flush=True); os._exit(count[0] != count[1])
