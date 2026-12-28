"""What a model hands in that is nearly right: a number as text, a name with a capital, a part that fails without a word. Stand-ins only: no window, no model, no sound.

    python lab/handed_test.py
"""
import json, sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import page, app, pc, pilot, small         # page: before anything else loads comtypes, see app.py
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


class Brain:
    """Writes the given answers and keeps what it was asked."""
    long, name, short, slow, sees = 10 ** 9, "script", False, False, False
    def __init__(self, careful, *answers): self.careful, self.nudges, self.answers, self.asked = careful, 0, list(answers), []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text((self.answers.pop(0) if self.answers else '{"do":"fail","say":"stop"}') + "\n"); return dict(text="", final="")
    def drop(self): return True
    def gone(self): return False


class Part:
    """One that does what its test says, and keeps what it was handed."""
    DO, PROMPT = {"thing"}, "x"
    def __init__(self, does): self.does, self.had = does, []
    def quick(self, text, window): return None
    def serve(self, step, window): self.had.append(dict(step)); return self.does(step)
    def told(self, step): return "Did the thing"


def job(does, *answers, careful=False):
    """One request: (how it ended, what the part was handed, what the model was asked)."""
    part, brain = Part(does), Brain(careful, *answers); L = pilot.TerpPilot(Fake(), brain, lambda *a: False)
    L.host = Fake(addons=dict(thing=part), owner=lambda do: part if do == "thing" else None, title=lambda name: 'The part "Thing"', log=lambda *a, **k: None)
    L.services = dict(pc=lambda step, w: part.had.append(dict(step)))
    return L.run("do the thing twice", None, 5, Fake(describe=lambda w: "", windows=lambda: [], current=lambda: None, talking=bool)), part.had, brain.asked


def handed(step, careful=False):
    """The step as it runs, of what a model wrote."""
    brain, got = Brain(careful, step if isinstance(step, str) else json.dumps(step)), []; L = pilot.TerpPilot(Fake(), brain, None); L.host, L.sent = None, 0
    L.think("Goal", Fake(put=got.append)); return next((s for kind, s in got if kind == "step"), {"do": got})


# ---- a part that fails and does not say why: Python's own timeouts have no words
def silent(step):
    if step["n"] == 1: raise TimeoutError()
    return "Two."
r, had, asked = job(silent, '{"do":"thing","n":1}\n{"do":"thing","n":2}\n{"do":"done","say":"Both are done."}')
check("a failure without words is not taken for success", r["status"] != "done", r)
check("  and what was to come after it does not run", len(had) == 1, had)
check("  and the model hears of it", len(asked) > 1 and "Problem: " in asked[1] and "TimeoutError" in asked[1], asked[1:])
r, had, asked = job(lambda step: "", '{"do":"thing","act":"Hide One"}\n{"do":"pc","act":" Mute"}\n{"do":"done","say":"Done."}'); check("a capital in what to do changes nothing", [x["act"] for x in had] == ["hide one", "mute"] and r["status"] == "done", (had, r))

# ---- numbers as text, for every model
for careful in (False, True):
    who = "a model at home" if careful else "any other model"
    check(f"{who}: the number of a control as text", handed(dict(do="click", id="5"), careful) == dict(do="click", id=5) and handed(dict(do="tab", window="2", id="[14]"), careful) == dict(do="tab", window=2, id=14), handed(dict(do="click", id="5"), careful))
    check(f"{who}: in the checks as well", handed(dict(do="done", expect=[dict(id="8", value="7")]), careful) == dict(do="done", expect=[dict(id=8, value="7")]))
    check(f"{who}: the path of a menu as one text", handed(dict(do="menu", path="File > Export"), careful) == dict(do="menu", path=["File", "Export"]))
    check(f"{who}: scrolling to a word still looks for that word", handed(dict(do="scroll", to="release-notes"), careful) == dict(do="scroll", to="release-notes"), handed(dict(do="scroll", to="release-notes"), careful))
    check(f"{who}: what is typed stays a text", handed(dict(do="set", id="8", value="5"), careful) == dict(do="set", id=8, value="5"))
    check(f"{who}: a yes or no as text", handed(dict(do="set", id=8, value="false", add="false"), careful) == dict(do="set", id=8, value="false", add=False), handed(dict(do="set", id=8, value="false", add="false"), careful))


class Desk(pilot.Window):
    """A window with two boxes. The cursor is in the first."""
    def __init__(self): super().__init__(self, 1, 1); self.did, self.title = [], "Form"; self.read()
    def call(self, tool, **a): self.did.append((tool, a.get("element_token"), a.get("value") or a.get("text"))); return dict(ok=True, ms=1, text="", data={})
    def read(self):
        self.rows = {i: dict(role=r, label=x, value="", enabled=True) for i, (r, x) in enumerate((("Edit", "Name"), ("Edit", "City"), ("Button", "OK")))}; self.tree, self.snapshot, self.old, self.blind, self.options, self.labels = "", "s", False, False, {}, []
        self.text = "Name\nCity\nOK"; return self


r, had, asked = job(lambda step: "", '{"do":"thing","act":"tidy","bin":"false","name":"true","all":"True"}\n{"do":"pc","act":"x","alarm":"true","for":"false"}\n{"do":"done","say":"Done."}')
check("\"bin\":\"false\" keeps the Recycle Bin out of it, and \"alarm\":\"true\" is an alarm", [had[0]["bin"], had[0]["all"], had[1]["alarm"]] == [False, True, True] and had[0]["name"] == "true" and had[1]["for"] == "false", had)
w = Desk(); b = Brain(False, '{"do":"type","id":1,"text":"Rome"}\n{"do":"done"}'); pilot.TerpPilot(w, b, lambda *a: False).run("put Rome in the city", w, 5); told = b.asked[1] if len(b.asked) > 1 else ""
check("typing into a certain box does not go wherever the cursor is", not [x for x in w.did if x[0] in ("type_text", "set_value")] and "Problem: type has no id" in told and '"add":true' in told, (w.did, told[:300]))
for name, steps in (("twice in a row", [dict(do="type", id=1, text="Ro"), dict(do="type", id=1, text="me")]), ("after all in it was chosen", [dict(do="key", keys="ctrl+a"), dict(do="type", id=1, text="Rome")])):
    w = Desk(); b = Brain(False, "\n".join(json.dumps(x) for x in [dict(do="click", id=1), *steps])); pilot.chords.press, was = lambda *a, **k: None, pilot.chords.press
    try: pilot.TerpPilot(w, b, lambda *a: True).run("put Rome in the city", w, 5)
    finally: pilot.chords.press = was
    check(f"  but into the box that was clicked it does, {name}", "".join(x[2] for x in w.did if x[0] == "type_text") == "Rome" and "type has no id" not in str(b.asked), (w.did, b.asked[1:]))
w = Desk(); b = Brain(False, '{"do":"click","id":1}\n{"do":"key","keys":"tab"}\n{"do":"type","id":1,"text":"Rome"}'); pilot.TerpPilot(w, b, lambda *a: True).run("put Rome in the city", w, 5); check("  and not once the cursor went on", not [x for x in w.did if x[0] == "type_text"], w.did)
w = Desk(); b = Brain(False, '{"do":"key","key":"enter"}'); pilot.TerpPilot(w, b, lambda *a: False).run("press enter", w, 5); told = b.asked[1] if len(b.asked) > 1 else ""
check("what a step lacks is said in words", "Problem: key needs 'keys'" in told, told[:200])

def goes(answer):
    """In the window with two boxes: (how it ended, what was done in it, what the model was told)."""
    w = Desk(); b = Brain(False, answer); r = pilot.TerpPilot(w, b, lambda *a: False).run("do it", w, 5); return r["status"], w.did, (b.asked[1:] or [""])[0]


for name, step in (("nothing at all", dict(do="type", text=None)), ("a list", dict(do="set", id=1, value=["a", "b"])), ("an object", dict(do="set", id=1, value=dict(a=1)))):
    end, did, told = goes(json.dumps(step)); check(f"{name} is not written into his window", not did and "Problem: " in told and "as one text" in told, (did, told[:200]))
end, did, told = goes('{"do":"click","id":[0,2]}'); check("two controls in one step do not end the request", not did and "a step for each" in told, (end, did, told[:200]))
check("  and one in a list is that one", goes('{"do":"click","id":[2]}')[1] == goes('{"do":"click","id":2.0}')[1] == [("click", "s:2", None)])
check("keys in a list", handed(dict(do="key", keys=["ctrl", "s"])) == dict(do="key", keys="ctrl+s"))
for expect in ("Kyoto", dict(shows="Kyoto")):         # every letter of it stands in the window, the word does not
    w = Desk(); had = w.read; w.read = lambda w=w, had=had: (had(), setattr(w, "text", "Name City OK" + " Kyo to" * bool(w.did)))[0]; b = Brain(False, '{"do":"click","id":2}\n' + json.dumps(dict(do="done", say="Done.", expect=expect)))
    r = pilot.TerpPilot(w, b, lambda *a: False).run("press ok", w, 5); check(f"a check that is not in a list is one check: {expect!r}", r["status"] != "done" and "Kyoto" in (b.asked[1:] or [""])[0].partition("Steps that")[0], (r["status"], r["say"], (b.asked[1:] or [""])[0][:200]))
check("  and a number as a check ends nothing", goes('{"do":"click","id":2}\n{"do":"done","expect":[5]}')[0] == "fail")


def why(f, *a):
    try: f(*a); return ""
    except Exception as e: return f"{type(e).__name__}: {e}"

# ---- the volume
done, real, me = [], pc.sound, Fake(terppilot=Fake(halted=False)); pc.sound = lambda act, to=None: done.append((act, to)); W = Fake(at=dict(window_id=1))
def pc_(**step): done.clear(); said = why(app.Session.pc, me, dict(do="pc", **step), W); return done[:] or said
try:
    check("a volume as it is", pc_(act="volume", to=30) == [("volume", 30)], pc_(act="volume", to=30)); check("  with a sign behind it, or in words", pc_(act="volume", to="30%") == pc_(act="volume", to="30 percent") == [("volume", 30)], pc_(act="volume", to="30%"))
    for to in ("+20", "-10", None, "half", "-10%"): seen = pc_(act="volume", to=to); check(f"{to!r} is no volume, and nothing is changed", isinstance(seen, str) and "0 to 100" in seen and "louder" in seen, seen)
    check("other words for the same", [pc_(act=x)[0][0] for x in ("volume up", "volume_down")] == ["louder", "quieter"], pc_(act="volume up"))
    seen = pc_(act="explode"); check("what it cannot do says what it can", "mute" in seen and "minimize" in seen and "close tab" in seen, seen)
finally: pc.sound = real
long = []; me = Fake(timers=Fake(trouble="", list=[], add=lambda s, what, kind=None: long.append((s, what)) or dict(what=what, at=0)), s=None)
real, app.undo.note = app.undo.note, lambda *a, **k: None
try: seen = why(app.Session.timer, me, dict(do="timer", hours=1, minutes=30, **{"for": "bread"}), None), why(app.Session.timer, me, dict(do="timer", hours="2", **{"for": "tea"}), None)
finally: app.undo.note = real
check("an hour and thirty minutes is not half an hour", long == [(5400.0, "bread"), (7200.0, "tea")], (long, seen))
print(f"{good}/{good + bad}", flush=True); __import__("os")._exit(bad > 0)
