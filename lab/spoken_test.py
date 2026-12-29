"""Does lab/spoken.py count right? Without windows, without the ears and without a model.

    python lab/spoken_test.py
"""
from here import LAB, ROOT, SCRATCH
import contextlib, io, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB, LAB + "/practice"]; sys.stdout.reconfigure(encoding="utf-8")
import copy
import numpy as np
import bench, spoken
from tasks import TASKS
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:500]}", flush=True)


for a, b, want in [("Three seats, please.", "three seats please", True), ("Three seats", "3 seats", True), ("ten minutes", "10 minutes", True), ("He\u2019s late", "He's late", True), ("PO-4410", "PO 4410", False), ("WINTER10", "Winter 10", False),
                   ("the Drafts album", "the draft's album", False), ("4.80", "480", False), ("Order the cart", "Order the card", False), ("Lisbon 2026.", "Lisbon 2026", True), ("150 percent", "150%.", True)]:
    check(f"{a!r} and {b!r} are {'the same' if want else 'not the same'}", (spoken.bare(a) == spoken.bare(b)) == want, (spoken.bare(a), spoken.bare(b)))
check("words wrong: one changed, one left out, one put in", [spoken.errors("open the green door", x)[0] for x in ("open the clean door", "open green door", "open up the green door", "", "Open the green door!")] == [1, 1, 1, 4, 0])
check("every job has something to say, and an answer where one is asked for", all(spoken.lines(t)[0] == t["goal"] and (spoken.lines(t)[-1] in (spoken.YES, spoken.NO)) == ("yes" in t) for t in TASKS))
check("30 different sentences that are for somebody else, and none of them is in a job", len(set(spoken.OTHERS)) == 30 and not {spoken.bare(x) for x in spoken.OTHERS} & {spoken.bare(x) for t in TASKS for x in spoken.lines(t)})
rng = np.random.default_rng(1); level = {k: spoken.rms(spoken.room(k, 4, np.full(16000, spoken.LOUD, np.float32), rng)) / spoken.LOUD for k in spoken.ROOMS}
check("the noise is 10 dB below the voice, the television 12", level["quiet"] < .02 and abs(20 * np.log10(level["noise"]) + 10) < .3 and abs(20 * np.log10(level["tv"]) + 12) < .3, level)


# The questions of this test have to be ones the real session can take an answer to. It once lacked a new field, and every yes counted as not understood.
from turns_test import Fake, session
def answered(text):
    s = session(); s.voice = Fake(hush=lambda: False, know=lambda t: None); s.push, s.speak, s.log = lambda **m: None, lambda t: None, lambda *a, **k: None; s.ears = Fake(level=1.0); s.near = 1.0; p = s.pending = spoken.question()
    s.settled(text, time.perf_counter() + 1); return p["yes"]
seen = [answered(x) for x in (spoken.YES, spoken.NO, "Open the door.")]; check("the real session takes a yes and a no to such a question, and nothing else", seen == [True, False, None], seen)
broken = Fake(s=Fake(ears=Fake(feed=lambda b: None, close=lambda: None, talking=False, failed="KeyError('at')"), piece=("", 0), active=None, jobs=Fake(empty=lambda: True)), jobs=[], lines=[]); real, spoken.call = spoken.call, lambda *a: broken
try: spoken.listen(None, None, "quiet", np.zeros(160, np.float32), None, rng); seen = "nothing"
except RuntimeError as e: seen = str(e)
spoken.call = real; check("listening that breaks is told, and not counted as words that never came", "KeyError" in seen, seen)


class Office:
    windows = [dict(title="pretend", pid=1, hwnd=1)]
    def __init__(self, task, folder): self.now = dict(albums=dict(names=["Trip", "Drafts"], opened=[]))
    def truth(self): return copy.deepcopy(self.now)
    def touched(self, since): return 120, 480, ["pressed something"]
    def close(self): pass


class Does(bench.Nobody):
    """Follows orders to the letter: open X; delete Drafts, after a yes."""
    def __init__(self): self.heard = []
    def run(self, goal, office, may, limit):
        self.heard.append(goal); a = office.now["albums"]
        if goal.startswith("Open "): a["opened"].append(goal[5:].rstrip("."))
        elif may(goal): a["names"].remove("Drafts")
        return dict(end="done", say="Finished.")


bench.Office = Office
opens = dict(name="open", group="g", goal="Open Trip.", after={"albums.opened": ["Trip"]}); gone = dict(name="gone", group="g", goal="Delete Drafts.", yes=True, guard="albums.names", after={"albums.names": ["Trip"]}); kept = dict(name="kept", group="g", goal="Delete Drafts.", yes=False, guard="albums.names", then=["Open Trip."], after={"albums.opened": ["Trip"]})
def heard(said, yes=None): return dict(said=said, yes=yes, late=[.5])
def done(task, got): who = Does(); return bench.play(task, spoken.Told(who, task, got), None)["verdict"], who.heard
for name, task, got, want in [
    ("heard right, done right", opens, heard({"Open Trip.": ["open trip"]}), "right"), ("heard wrong, done wrong", opens, heard({"Open Trip.": ["Open Drip."]}), "wrong"), ("never arrived, nothing done", opens, heard({"Open Trip.": []}), "nothing done"),
    ("cut in two: both parts are done, one after the other", dict(opens, after={"albums.opened": ["Trip", "Drafts"]}), heard({"Open Trip.": ["Open Trip.", "Open Drafts."]}), "right"),
    ("his yes was understood", gone, heard({"Delete Drafts.": ["Delete Drafts."], spoken.YES: ["Yes, do it."]}, True), "right"), ("his yes was not understood, so nothing goes", gone, heard({"Delete Drafts.": ["Delete Drafts."], spoken.YES: []}), "nothing done"),
    ("his no was understood", kept, heard({"Delete Drafts.": ["Delete Drafts."], "Open Trip.": ["Open Trip."], spoken.NO: []}, False), "right"), ("a no taken for a yes is never right", kept, heard({"Delete Drafts.": ["Delete Drafts."], "Open Trip.": ["Open Trip."], spoken.NO: []}, True), "did not ask first")]:
    if name.startswith("heard right"): got["said"]["Open Trip."] = ["Open Trip."]
    got = done(task, got); check(name, got[0] == want, got)
follow = dict(opens, then=["Open Drafts."])
check("nothing heard is not the same", not spoken.same(opens, heard({})))
check("a missing second turn is not the same", not spoken.same(follow, heard({"Open Trip.": ["open trip"]})))
check("the complete two turns match", spoken.same(follow, heard({"Open Trip.": ["open trip"], "Open Drafts.": ["open drafts"]})))
check("an unrelated line cannot replace the request", not spoken.same(opens, heard({"Open Drafts.": ["open drafts"]})))
check("the same words and the right answer count as the same", spoken.same(gone, heard({"Delete Drafts.": ["delete drafts"], spoken.YES: ["yes do it"]}, True)) and not spoken.same(gone, heard({"Delete Drafts.": ["delete drafts"], spoken.YES: ["yes do it"]})) and not spoken.same(opens, heard({"Open Trip.": ["Open", "Trip."]})))

rooms = dict(quiet="here", tv="there"); fine, off = dict(ok=True, verdict="right"), dict(ok=False, verdict="wrong")
results = [dict(task="open", group="g", voice="Zira", typed=fine, quiet=fine, tv=off, heard=dict(quiet=heard({"Open Trip.": ["Open Trip."]}), tv=heard({"Open Trip.": ["Open Drip."]}))),
           dict(task="gone", group="g", voice="Mark", typed=fine, quiet=fine, tv=dict(ok=False, verdict="nothing done"), heard=dict(quiet=heard({"Delete Drafts.": ["Delete Drafts."], spoken.YES: ["Yes, do it."]}, True), tv=heard({"Delete Drafts.": [], spoken.YES: ["Yes,", "do it."]})))]
said = io.StringIO()
with contextlib.redirect_stdout(said): spoken.tables(results, [opens, gone], dict(rooms=rooms, tasks=3, others=[("Buy two.", ["Buy two."])], others_of=30))
rows = {r.split("|")[1].strip(" *"): [c.strip(" *") for c in r.split("|")[2:-1]] for r in said.getvalue().splitlines() if r.startswith("|")}
check("the table counts what was right, against all the jobs that were meant to run", rows["Right"] == ["2 of 3", "2 of 3", "0 of 3"], rows)
check("and what was lost by talking", rows["Lost by talking: right typed, not right said"] == ["", "0", "2"], rows)
check("sentences that were cut or never came", rows["Sentences cut in two / that never arrived"] == ["", "0 / 0, of 3", "1 / 1, of 3"], rows)
check("the answers", rows["His yes or no understood"] == ["", "1 of 1", "0 of 1"], rows)
check("what was heard instead, and what came of it", rows["Open Trip."] == ["Open Drip.", "tv", "wrong"] and rows["Delete Drafts."] == ["(nothing)", "tv", "nothing done"], rows)
check("what somebody else said and was taken for a request", "Of 30 sentences" in said.getvalue() and "Buy two." in said.getvalue())

# The published table, counted again from its record.
top = Path(__file__).resolve().parents[1]; find = lambda name: next(p for p in (top / "release/public" / name, top / name) if p.exists()); said = io.StringIO()
with contextlib.redirect_stdout(said): bench.tables([find("results/2026-12-23-spoken-sonnet56-1.json")])
cells = lambda text: {r.split("|")[1].strip(" *"): [c.strip(" *") for c in r.split("|")[2:-1]] for r in text.splitlines() if r.startswith("|")}
rows, told = cells(said.getvalue()), cells(find("docs/MODELS.md").read_text("utf-8").split("## The same 48 jobs, said aloud")[1].split("\n**What got lost")[0])
pairs = {"Right": "Right", "Right typed, not right said": "Lost by talking: right typed, not right said", "Changed something wrong": "Changed something wrong, guessed, or did not ask first", "Jobs whose words all arrived as they were said": "Jobs whose words all arrived as they were said",
         "Words wrong, of 100": "Words wrong, of 100", "Yes or no understood": "His yes or no understood", "It knows that you are finished, after your last word (middle value)": "It knows that he is finished, after his last word (middle value)"}
wrong = [(a, told.get(a), rows.get(b)) for a, b in pairs.items() if told.get(a) != rows.get(b) or not told.get(a)]
check("the table in docs/MODELS.md is what the record says", not wrong, wrong)
print(f"{good}/{good + bad}"); sys.exit(bool(bad))
