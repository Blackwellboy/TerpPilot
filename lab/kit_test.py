"""Add-ons that others wrote: what the loader lets in, what it keeps out, and what an add-on gets. Nothing on the screen is touched.

    python lab/kit_test.py
"""
from here import LAB, ROOT, SCRATCH
import re, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
sys.path.append(str(Path(__file__).resolve().parent.parent / "kit")); import nowindows         # on a Mac or Linux it stands in for Windows, and all of this still holds
import page, extras, host, parts         # page: before anything else loads comtypes, see app.py
HOME = Path(tempfile.mkdtemp(prefix="kit-", dir=SCRATCH)); extras.PLACES = (HOME,); good = bad = 0
asked, logged = [], []
H = Fake(data=HOME / "data", approve=lambda what, item="", who="": asked.append((what, item, who)) or False, log=lambda k, **d: logged.append((k, d)), said="his words", talk=lambda: [], desktop="desktop",
         say=lambda *a: None, push=lambda **k: None, terppilot=Fake(act=lambda s, w: asked.append(("act", s))), hands="hands", notes="private")
CODE = "import re\nclass Addon:\n    DO = {'%s'}\n    PROMPT = '{\"do\":\"%s\"}   does it'\n    def __init__(self, host): self.host = host\n    def serve(self, step, window):\n        return %s\n"


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def put(name, body="'ok'", may="", more="", do=None):
    f = HOME / name; f.mkdir(exist_ok=True)
    (f / "addon.toml").write_text(f'name="{name}"\nabout="x"\nauthor="x"\nversion="1"\nmay=[{may}]\n', "utf-8")
    (f / "addon.py").write_text(more + CODE % (do or name, do or name, body), "utf-8")
    return name


def refused(name, says, taken=(), there=()):
    try: extras.load(H, name, taken, there); return "it was loaded"
    except extras.Bad as e: return "" if says in str(e) else str(e)


x = extras.load(H, put("fine"), ()); check("a plain one loads and works", x.serve(dict(do="fine"), "a window") == "ok")
for name, says, how in [("net", "network", dict(more="import urllib.request\n")), ("late", "files", dict(body="open('x').read()")), ("run", "programs", dict(more="import subprocess\n")), ("peek", "words", dict(body="self.host.said")),
                        ("see", "windows", dict(body="window.text"))]:
    check(f"uses {says} without asking for it", not (w := refused(put(name, **how), f"{says} (")), w); check(f"  and with asking it loads", bool(extras.load(H, put(name, may=f'"{says}"', **how), ())))
for name, body in [("ev", "eval('1')"), ("sub", "().__class__.__subclasses__()"), ("imp", "__import__('os')"), ("lum", "self.host.terppilot.act(step, window)"), ("und", "self.host._host"), ("hnd", "self.host.desktop.hands.call('click')"), ("prs", "window.click(5)"), ("nts", "self.host.notes")]:
    check(f"never, whatever it asks for: {body}", not (w := refused(put(name, body, '"windows","files","programs","network","words"'), f"{name}: addon.py")), w)
check("a package it brings along", not (w := refused(put("pkg", more="import evilpkg\n"), "cannot use")), w)
check("a step that exists", not (w := refused(put("clash", do="click"), "exists already", {"click"})), w); check("the name of a part that exists", not (w := refused(put("draw"), "already", (), {"draw"})), w)
put("odd"); (HOME / "odd" / "addon.toml").write_text('name="odd"\nabout="x"\nauthor="x"\nversion="1"\nmay=["everything"]\n'); check("a permission that does not exist", not (w := refused("odd", "asks for everything")), w)
check("one that is not there", not (w := refused("nobody", "no add-on called")), w); put("long"); p = HOME / "long" / "addon.py"; p.write_text(p.read_text().replace("does it", "word " * 300)); check("too much for the planner", not (w := refused("long", "250 is the most")), w)
x = extras.load(H, put("sly", "getattr(self.host, 'sa' + 'id')"), ())
try: x.serve(dict(do="sly"), None); why = "it got it"
except extras.Bad as e: why = str(e)
check("what it did not ask for is not there either", "did not ask for said" in why, why)
x = extras.load(H, put("ask", "str(self.host.approve('Delete a.txt', 'a.txt')) + str(self.host.data)"), ()); r = x.serve(dict(do="ask"), None)
check("its question carries its name, and it has a folder of its own", asked[-1] == ("Delete a.txt", "a.txt", "The add-on ask") and r.startswith("False") and r.endswith("ask") and "addons-data" in r, (asked, r))
x = extras.load(H, put("wins", "self.host.step(dict(do='click', id=1), window)", '"windows"'), ()); x.serve(dict(do="wins"), Fake()); check("pressing goes through the same gate as his own requests", asked[-1] == ("act", dict(do="click", id=1)), asked[-1])
class W:
    at, rows, pressed = {}, {1: dict(id=1, label="Send", el="handle")}, []
    def tap(s, i): s.pressed.append(i)
    def read(s): return s
for name, body in [("alias", "(lambda w: w.tap(1))(window)"), ("spelled", "getattr(window, 't' + 'ap')(1)"), ("again", "(lambda w: w.tap(1))(window.read())"), ("handle", "window.rows[1]['el']")]:
    x = extras.load(H, put(name, body, '"windows"'), ())
    try: why = f"it got {x.serve(dict(do=name), W())!r}"
    except (AttributeError, KeyError, RuntimeError, extras.Bad): why = ""
    check(f"it cannot press by itself either, under another name: {body}", not why and not W.pressed, why)
x = extras.load(H, put("looks", "window.rows[1]['label'] + str(len(window.read().rows))", '"windows"'), ()); check("and looking still works", x.serve(dict(do="looks"), W()) == "Send1")
got = []; x = extras.load(H, put("blind"), ()); x.real.serve = lambda s, w: got.append(w); x.serve(dict(do="blind"), "his window"); check("without windows it does not see one", got == [None], got)
x = extras.load(H, put("slow"), ()); n = []; x.real.quick = lambda t, w: n.append(1) or time.sleep(.01); [x.quick("a", None) for _ in range(20)]; check("a slow quick is not asked for long", len(n) == 4, len(n))
n, now, x.late = [], [0], 0; x.real.quick = lambda t, w: n.append(1) or now.__setitem__(0, now[0] + .01 * (len(n) % 5 == 0))        # by a clock of its own: this PC may be busy as well
with patch.object(extras, "time", Fake(perf_counter=lambda: now[0])): [x.quick("a", None) for _ in range(40)]
check("a quick that a busy PC held up now and then goes on being asked", len(n) == 40, len(n))
x.late = 0; x.real.quick = lambda t, w: dict(do="click", id=1); check("quick cannot hand in somebody else's step", x.quick("a", None) is None)
# what addon.toml can get wrong
def told(text): put("toml"); (HOME / "toml" / "addon.toml").write_text(text, "utf-8"); return refused("toml", "\0")
TOP4 = 'name="toml"\nabout="x"\nauthor="x"\nversion="1"\n'
for has, says in [('may=[["files"]]', "asks for ['files']"), ('may=[{a=1}]', "asks for {'a': 1}"), ('may=[1]', "asks for 1"), ('may="files"', "no list called may"), ("", "no list called may"), ('[options]\nsides={is=6,about="x"}\nmay=[]', "may stands below [options]"),
                  ('[[try]]\nsay="x"\nmay=[]', "may stands below [try]"), ("may=" + "[" * 9000 + "]" * 9000, "")]:
    w = told(TOP4 + has); check(f"addon.toml with {has[:40]!r} is refused in words", w and w != "it was loaded" and says in w, w)
w = told('may=[]\n[options]\n' + TOP4); check("the other lines as well", "name stands below [options]" in w, w)
# mistakes say where they are, and what to write instead
def also(name, file, text): (HOME / name / file).write_text(text, "utf-8"); return name
check("a second file beside addon.py", (extras.load(H, also(put("two", "roll()", more="from .helper import roll\n"), "helper.py", "def roll(): return 'four'\n"), ()).serve(dict(do="two"), None)) == "four")
check("a second file is read as well", not (w := refused(also(put("two2", more="from . import helper\n"), "helper.py", "import socket\n"), "network (helper.py:1")), w)
check("the wrong way to import it says the right one", not (w := refused(also(put("two3", more="import helper\n"), "helper.py", ""), "from .helper import")), w)
for n, line in enumerate(("from .test import x", "from . import test")): check(f"test.py is not checked, so nothing may use it: {line}", not (w := refused(also(put(f"tst{n}", more=line + "\n"), "test.py", "x = 1"), "nobody checks")), w)
(HOME / "deep" / "sub").mkdir(parents=True); put("deep"); check("a test.py further down is read", not (w := refused(also("deep", "sub/test.py", "import socket\n"), "network (test.py:1")), w)
import py_compile
check("Test.py is read, whatever Windows thinks of its name", not (w := refused(also(put("caps", more="from .Test import x\n"), "Test.py", "import socket\nx = 1\n"), "network (Test.py:1")), w)
also(put("comp", more="from .helper import x\n"), "helper.py", "import socket\nx = 1\n"); py_compile.compile(str(HOME / "comp" / "helper.py"), str(HOME / "comp" / "helper.pyc")); (HOME / "comp" / "helper.py").unlink()
check("compiled Python cannot be read, so it is refused", not (w := refused("comp", "helper.pyc is Python that is not read")), w); check("nor .pyw, which Windows imports as well", not (w := refused(also(put("winpy", more="from .helper import x\n"), "helper.pyw", "import socket\nx = 1\n"), "helper.pyw is Python")), w)
check("nothing from outside its folder", not (w := refused(put("out", more="from ..extras import MAY\n"), "outside its own folder")), w)
check("the way out of its own folder is files", not (w := refused(put("up", "str(self.host.data.parent)"), "files (addon.py:7")), w)
check("a mistake at the start has its line", not (w := refused(put("key", more="x = {}['n']\n"), "addon.py line 1: KeyError: 'n'")), w); check("one that wants to end the program is only left out", not (w := refused(put("bye", more="raise SystemExit(3)\n"), "SystemExit")), w)
def says(f):
    try: return str(f())
    except Exception as e: return str(e)
x = extras.load(H, put("slip", "step['n']"), ()); w = says(lambda: x.serve(dict(do="slip"), None)); check("one while it works is said in words, with its line", w == "The add-on slip has a mistake in it. addon.py line 7: KeyError: 'n'", w)
def broken(t, w): raise KeyError("q")
x = extras.load(H, put("quik"), ()); x.real.quick = broken; w = [says(lambda: x.quick("a", None)) for _ in range(6)]; check("a quick that breaks is not asked for long", w[-1] == "None" and "KeyError" in w[0], w)
x.real.told = lambda s: s["nothing"]; check("a told that breaks does not undo what was done", x.told(dict(do="quik")) == "quik")
p = HOME / put("args") / "addon.py"; p.write_text(p.read_text().replace("(self, step, window)", "(self, step)")); check("serve without the window", not (w := refused("args", "serve has to be def serve(self, step, window)")), w)
p = HOME / put("text") / "addon.py"; p.write_text(p.read_text().replace("{'text'}", "'text'")); check("DO as a plain text", not (w := refused("text", 'DO = {"text"}')), w)
p = HOME / put("gone") / "addon.py"; p.write_text(p.read_text().replace("DO = {'gone'}", "DO = {'X'}") + "    def close(self): self.host.log('closed')\n"); w = refused("gone", "DO has to"); check("one that is refused after it began is closed", not w and logged[-1][1].get("what") == "closed", (w, logged[-1:]))
kept = []; H.private = lambda: kept.append(1); extras.load(H, put("open"), ()).serve(dict(do="open"), None); check("only one that says so keeps out of the logs", not kept); extras.load(H, put("shy", may='"private"'), ()).serve(dict(do="shy"), None); check("  and the user reads that it does", kept == [1] and "logs" in extras.MAY["private"][0])
x = extras.load(H, put("here", "self.host.here"), ()); check("it knows its own folder, as a text", x.serve(dict(do="here"), None) == str(HOME / "here"))

# "undo that": an add-on may say how it takes back what it just did. All the way through the real one: serve, its gates, and what he hears
from pilot import TerpPilot
BOX = """
class Addon:
    DO, PROMPT = {'%s'}, '{"do":"%s"}   counts'
    def __init__(self, host): self.host, self.n, self.last = host, [], None
    def serve(self, step, window):
        act, self.last = step.get("act"), None
        if act == "add": self.n.append(len(self.n)); self.last = len(self.n); return f"{len(self.n)} now."
        if act == "back":
            if step.get("mark") not in (None, len(self.n)): raise RuntimeError("it is another one by now")
            if step.get("ask") and not self.host.approve("Take it off"): raise PermissionError("you said no")
            if step.get("slip"): return {}["n"]
            self.n.pop(); return f"{len(self.n)} again."
    def told(self, step): return "Looked at the box"
    def way_back(self, step): return %s
"""
def box(name, back='self.last and dict(do="%s", act="back", mark=self.last)'):
    put(name); (HOME / name / "addon.py").write_text(BOX % (name, name, back.replace("%s", name)), "utf-8"); return name
steps = []
def his(*names):
    """TerpPilot with these add-ons, and one of its own parts."""
    p = TerpPilot(None, None, lambda what, item="": True); all_ = {n: extras.load(H, n, ()) for n in names}
    own = Fake(DO={"lamp"}, on=[], serve=lambda s, w: own.on.append(1) and None, told=lambda s: "Switched the lamp", way_back=lambda s: steps.append("asked") or dict(do="lamp"))
    p.host = host.Host.__new__(host.Host); p.host.addons, p.host.data = dict(all_, lamp=own), H.data; p.host.s = Fake(unanswered=False, terppilot=p); p.host.log = lambda *a, **k: steps.append(k); p.host.push = lambda **k: None
    return p, all_
def does(p, *acts, **more):
    p.past.begin(); [p.serve(dict(do=a.split()[0], act=a.split()[1], **more), None) for a in acts]
def back(p, **step): p.told.clear(); p.past.begin(); return says(lambda: p.serve(dict(step, do="undo"), None) or p.past.report[1])
p, a = his(box("box")); real = a["box"].real
does(p, "box add"); does(p, "box add"); w = back(p); check("undo that: the add-on takes back its last one, and he hears it in its words", w == "1 again." and len(real.n) == 1, (w, real.n))
check("  then the one before, and then nothing", back(p) == "0 again." and "nothing of mine" in back(p) and real.n == [], real.n)
does(p, "box add", "box add", "box add"); w = back(p); check("three in one request go back together", real.n == [] and "2 again." in w and "0 again." in w, (w, real.n))
does(p, "box add"); does(p, "box look"); w = [back(p), back(p), back(p, n="all")]; check("the last thing cannot be taken back: said, and nothing older is touched", real.n == [0] and all("Looked at the box, and that cannot be taken back from here" in x for x in w), (w, real.n))
p, a = his("box"); real = a["box"].real; does(p, "lamp on"); does(p, "box add"); does(p, "box add"); real.n.append("by hand"); w = [back(p), back(p)]
check("it changed since: left alone, and the next one is not the one before it", len(real.n) == 3 and "another one by now" in w[0] and "cannot be taken back" in w[1], (w, real.n))
p, a = his(box("plainbox", 'dict(do="%s", act="back") if step["act"] == "add" else None')); real = a["plainbox"].real; does(p, "plainbox add"); does(p, "plainbox add"); does(p, "plainbox look"); w = back(p, n="all"); check("one that knows only its last change is not asked for an older one", len(real.n) == 2 and "something else after that" in w, (w, real.n))
p, a = his(box("askbox", 'dict(do="%s", act="back", ask=True) if step["act"] == "add" else None')); real = a["askbox"].real; asked.clear(); does(p, "askbox add"); w = back(p)
check("it may ask first, and a no leaves it", real.n == [0] and asked == [("Take it off", "", "The add-on askbox")] and "You said no" in w, (w, asked)); yes, H.approve = H.approve, lambda *a: True; w = back(p); H.approve = yes; check("  and he can say it again", w == "0 again." and real.n == [], w)
p.host.addons["askbox"] = extras.load(H, "askbox", ()); does(p, "askbox add"); p.host.addons["askbox"] = extras.load(H, "askbox", ()); w = back(p); check("switched on again since: the new one does not know of it and is not asked", "changed since" in w, w)
for name, how in (("wrongbox", 'dict(do="click", id=1)'), ("slipbox", "self.nothing"), ("textbox", '"undo"')):
    p, a = his(box(name, how)); steps.clear(); does(p, f"{name} add"); w = back(p); check(f"a way back that makes no sense is none: {how}", len(a[name].real.n) == 1 and "cannot be taken back" in w and steps, (w, steps))
p, a = his(box("brokebox", 'dict(do="%s", act="back", slip=True)')); does(p, "brokebox add"); w = back(p); check("one that breaks on the way back is not told as done", "I could not put back what the add-on brokebox did" in w and "mistake" in w, w)
p, a = his("fine"); steps.clear(); does(p, "lamp on"); w = back(p); check("only add-ons from others are asked", "Switched the lamp, and that cannot" in w and "asked" not in steps, (w, steps)); does(p, "fine x"); w = back(p); check("one without a way back is as before", "cannot be taken back from here" in w, w)
p, a = his("box"); does(p, "box add"); w = says(lambda: p.serve(dict(do="box", act="back", mark=77), None)); check("nobody else can say which change is meant", a["box"].real.n == [], w)
extras.PLACES, H.approve = (Path(__file__).resolve().parent.parent / "addons",), lambda *a: True
for name, first, then, says_ in (("streaks", dict(act="start", name="running"), dict(act="done", name="running"), "Running stands at 0"), ("score", dict(act="start", players=["Sam", "Alex"]), dict(act="add", who="Sam", n=2), "Took back 2 points for Sam"), ("spending", dict(act="add", amount="5", what="tea"), dict(act="add", amount="7", what="lunch"), "1 expense is noted")):
    p, a = his(name); [(p.past.begin(), p.serve(dict(step, do=name), None)) for step in (first, then)]; w = back(p); check(f"{name}: undo that takes back the last one and says how it is now", says_ in w and len(p.past.done) == 1, w)
# what only looked, or changed nothing, leaves "undo that" to what was done before it
H.live, H.waiting = True, False
def after(name, *steps, no=False, ready=None, window=None):
    """The box is changed, then these steps run. What "undo that" says after that."""
    extras.PLACES = (HOME,); p, a = his("box"); extras.PLACES = (Path(__file__).resolve().parent.parent / "addons", Path(__file__).resolve().parent.parent / "kit" / "kinds"); p.host.addons[name] = x = extras.load(H, name, ()); ready and ready(x.real)
    first, rest = steps[:-1], steps[-1]; [(p.past.begin(), p.serve(dict(s, do=name), window)) for s in first]; does(p, "box add"); H.approve = lambda *a: not no; p.past.begin(); p.serve(dict(rest, do=name), window); H.approve = lambda *a: True
    w = back(p); x.close(); return w == "0 again." and not a["box"].real.n, w
def answers(**k): return lambda real: vars(real).update({n: (lambda *a, v=v: v) for n, v in k.items()})
lamp = [Fake(entity_id="light.hall", state="off", attributes={"friendly_name": "Hall"})]; hall = lambda real: vars(real).update(all=lambda: sys.modules["addon_house.names"].things([vars(x) for x in lamp]))
book = lambda real: vars(real).update(host=Fake(fetch=lambda *a, **k: Fake(json=lambda: dict(docs=[]))))
for say, name, *steps, more in (
        ("How is the air quality in Lisbon?", "air", dict(what="air", place="Lisbon"), dict(ready=answers(where=("Lisbon", (38.7, -9.1)), most={"european_aqi": (20, "12:00")}))),
        ("which pull requests wait for me", "hub", dict(act="reviews"), dict(ready=answers(reviews="None."))), ("is the hall light on", "house", dict(act="read", name="hall"), dict(ready=hall)),
        ("turn off the hall light, which is off", "house", dict(act="off", name="hall"), dict(ready=hall)), ("which files have I begun", "bookmark", dict(act="list"), {}),
        ("how many rounds are left", "rounds", dict(act="start", rounds=3, work=60), dict(act="left"), {}), ("who is next", "turns", dict(act="start", who=["Ann", "Ben"], each=60), dict(act="left"), {}),
        ("who has my drill", "loans", dict(act="lent", thing="drill", who="Tom"), dict(act="list"), {}), ("forget the drill, and then a no", "loans", dict(act="lent", thing="saw", who="Tom"), dict(act="forget", thing="saw"), dict(no=True)),
        ("what is due", "care", dict(act="start", name="water the plants"), dict(act="due"), {}), ("forget the plants, and then a no", "care", dict(act="start", name="feed the cat"), dict(act="drop", name="feed the cat"), dict(no=True)),
        ("what is left on the packing list", "checklists", dict(act="make", name="packing", items=["passport", "socks"]), dict(act="left", name="packing"), {}), ("delete the packing list, and then a no", "checklists", dict(act="drop", name="packing"), dict(no=True)),
        ("which recipes do I have", "cook", dict(act="list"), {}), ("what is the score", "score", dict(act="start", players=["Sam", "Alex"]), dict(act="show"), {}), ("three points, for whom?", "score", dict(act="start", players=["Sam", "Alex"]), dict(act="add", n=3), {}),
        ("the pattern for counts: show", "keeps", dict(act="show"), {}), ("the pattern for sites", "site", dict(title="Dune"), dict(ready=book))):
    ok, w = after(name, *steps, **more); check(f"{name}, {say}: undo that goes to what was done before it", ok, w)
for name, *steps in (("checklists", dict(act="make", name="beach", items=["towel", "hat"]), dict(act="drop", name="beach")), ("checklists", dict(act="make", name="gym", items=["towel", "shoes"]), dict(act="start", name="gym")), ("rounds", dict(act="start", rounds=3, work=60)), ("score", dict(act="start", players=["Sam", "Alex"]), dict(act="end"), dict(act="undo"))):
    ok, w = after(name, *steps); check(f"{name}, {steps[-1]['act']}: a change without a way back is still said, and nothing older is touched", not ok and "cannot be taken back" in w, w)
extras.PLACES = (HOME,); put("standup"); (HOME / "standup" / "addon.py").unlink(); (HOME / "standup" / "addon.toml").write_text('name = "standup"\nabout = "Writes my standup"\nauthor = "Sam"\nversion = "1"\nmay = ["windows"]\nsay = ["write my standup"]\nsteps = ["Write what I did."]\n', "utf-8")
p, a = his("box", "standup"); does(p, "box add"); p.past.begin(); p.serve(dict(do="standup"), None); p.serve(dict(do="box", act="add"), None); w = [back(p), back(p)]
check("write my standup, an add-on in words: undo that takes back what was written, and then what was done before it", w == ["1 again.", "0 again."] and not a["box"].real.n, w)
extras.PLACES, H.approve = (HOME,), yes
p_ = HOME / box("badbox") / "addon.py"; p_.write_text(p_.read_text().replace("def way_back(self, step)", "def way_back(self)")); check("way_back without the step", not (w := refused("badbox", "way_back has to be def way_back(self, step)")), w)

# a conversation with the model is its own: nothing of the parts here in it, nor of another add-on
class Talk:
    """A pretend model. It says what it was told in this conversation, and who paid for it."""
    long = 10 ** 9
    def __init__(self, role, system=None, setup=None): self.role, self.said, self.ended, self.gate = role, [], False, None; made.append(self)
    def warm(self): return self
    def gone(self): return self.ended
    def ask(self, text, on_text=None, picture=None): self.said.append(text.split("\n")[0]); self.gate and self.gate.wait(3); return dict(text="|".join(self.said), final="")
    def close(self): self.ended = True
    def kill(self): self.ended = True; self.gate and self.gate.set()
    def drop(self): self.kill()
made, real_make, host.make = [], host.make, Talk
session = Fake(push=lambda **k: None, log=lambda *a, **k: None, approve=None, hands=None, desktop=None, data=HOME / "data", worker=None)
B = host.Host(session); shared = B.minds["fast"]; shared.ask("the letter from his doctor")
for n in ("asks", "asks2"): B.addons[n] = extras.load(B, put(n, "self.host.brain(step.get('kind', 'fast')).ask(step['text'])['text']", '"brain"'), ())
says_ = lambda n, text, **k: says(lambda: B.addons[n].serve(dict(k, do=n, text=text), None))
check("a conversation is made at the first use", len(made) == 1 and len(B.minds) == 6, (made, len(B.minds)))
w = [says_("asks", "one"), says_("asks2", "two"), says_("asks", "three"), says_("asks", "hard", kind="deep"), shared.ask("four")["text"]]
check("each add-on has its own, and it goes on", w == ["one", "two", "one|three", "hard", "the letter from his doctor|four"], w)
check("the same models as before, so it is counted as before", [x.role for x in made] == ["brain", "brain", "brain", "thinker"], [x.role for x in made])
import threading
made[1].gate = threading.Event(); out = []; t = threading.Thread(target=lambda: out.append(says_("asks", "slow"))); session.worker = t; t.start(); end = time.time() + 2
while "slow" not in made[1].said and time.time() < end: time.sleep(.01)
B.addons_, B.addons = B.addons, {}; B.stop(); t.join(2); B.addons = B.addons_; check("stop ends the answer that his request waits for", made[1].ended and not made[2].ended and not made[0].ended, out); session.worker = None
says_("asks", "again"); old, new = B.addons["asks"], extras.load(B, "asks", ()); mine_ = made[-1]; new.serve(dict(do="asks", text="new one"), None); new_, held = made[-1], old.lent.brain("fast"); old.close()
check("closed with the add-on, and not that of the new one in its place", mine_.ended and not new_.ended and new_ is not mine_, (mine_.ended, new_.ended))
n = len(made); w = says(lambda: held.ask("x")), says(lambda: old.lent.brain("fast")); check("a thread of it that goes on gets no other one", "has ended" in w[0] and "switched off" in w[1] and len(made) == n, w)
check("the others and the shared one go on", not made[0].ended and says_("asks2", "x") == "two|x"); B.addons["asks"] = new; B.close(); check("at the end all of them are closed", all(x.ended for x in made), [x.ended for x in made]); host.make = real_make

# a file that is written whole or not at all, and only in its own folder
K = extras.load(H, put("keeps", "self.host.keep(step['at'](self.host.data) if callable(step['at']) else step['at'], step['text'])"), ()); own_ = H.data / "addons-data" / "keeps"
keeps = lambda at, text="new\n": says(lambda: K.serve(dict(do="keeps", at=at, text=text), None))
w = keeps("a.json", "one\ntwö"), keeps(lambda d: d / "sub" / "b.bin", b"\0\1"); check("host.keep writes a text or bytes, byte for byte, with nothing asked for", w == ("None", "None") and (own_ / "a.json").read_bytes() == "one\ntwö".encode() and (own_ / "sub" / "b.bin").read_bytes() == b"\0\1", w)
(H.data / "his.txt").write_text("his")
for at in ("../../his.txt", str(H.data / "his.txt"), H.data / "his.txt", "", ".", "sub/../..", "../keeps2/x", lambda d: Path(str(d) + "2") / "x"): w = keeps(at); check(f"nothing outside: {at if not callable(at) else 'a folder with a longer name'}".replace(str(H.data), "DATA"), "only in host.data" in w and (H.data / "his.txt").read_text() == "his" and not (H.data / "addons-data" / "keeps2").exists(), w)
try: (own_ / "way").symlink_to(H.data, True); w = keeps("way/his.txt"); check("nor through a link", "only in host.data" in w and (H.data / "his.txt").read_text() == "his", w); (own_ / "way").unlink()
except OSError: print("     no links here, so that was not tried")
w = keeps("a.json", {"n": 1}); check("something else than a text is refused", "json.dumps" in w, w)
was_ = Path.replace; Path.replace = lambda self, to: (_ for _ in ()).throw(PermissionError(13, "held")); w = keeps("a.json"); Path.replace = was_
check("held by another program: the old one stays, nothing is left beside it, and it is said", w == "a.json cannot be written" and (own_ / "a.json").read_text("utf-8") == "one\ntwö" and not list(own_.glob("*.new")), w)

# the kit itself: from nothing to a checked add-on, and the examples
import contextlib, importlib.util, io, shutil
TOP = Path(__file__).resolve().parent.parent; import kit
(TOP / "data").mkdir(exist_ok=True); NEW = Path(tempfile.mkdtemp(prefix="kit-", dir=TOP / "data")); kit.OWN = (NEW,); extras.PLACES = (NEW, kit.EXAMPLES)       # beside kit, where the real ones are
def run(f, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try: r = f(*a)
        except SystemExit as e: r, _ = False, print(e)
    return r, out.getvalue()
r, w = run(kit.new, "Focus Timer"); check("a name that cannot be gets a better one", "such as focus_timer" in w, w); r, w = run(kit.new, "media"); check("nor the name of a part", "of its own" in w, w); r, w = run(kit.new, "x1", "nothing"); check("an example that is not there", "There are clips, focus, followup, player, proofread, standup" in w, w)
run(kit.new, "coin2"); r, w = run(kit.check, "coin2", False, 1); check("a name with a number in it works too", r, w[-600:])
run(kit.new, "coin"); r, w = run(kit.check, "coin", False, 1); check("new makes one that passes at once, and says how to switch it on", r and "[addons]" in w and '"coin"]' in w, w)
r, w = run(kit.attempt, "coin", ["Flip", "a", "coin,", "please."]); check("try: a sentence", '"sides": 2' in w and ("Heads" in w or "Tails" in w), w)
r, w = run(kit.attempt, "coin", ["sides=20", "n=3"]); check("try: a step", "together" in w and r, w); r, w = run(kit.attempt, "coin", ["sides=5000"]); check("  and what goes wrong", "went wrong  that is not a roll" in w and not r, w); r, w = run(kit.attempt, "coin", ["open", "the", "door"]); check("  and what it leaves alone", "the planner decides" in w, w)
r, w = run(kit.attempt, "coin", ["do=coin", "due=in", "two", "weeks"]); check("try: a step without its quotes is no sentence", not r and "Put quotes" in w, w)
run(kit.new, "keeps"); p = NEW / "keeps" / "addon.py"; p.write_text(p.read_text("utf-8").replace("sides, n = int", 'self.host.keep("n.json", "1"); sides, n = int'), "utf-8"); r, w = run(kit.attempt, "keeps", ["n=1"]); check("try: what it kept is named, and that it is gone", r and "n.json (gone now" in w, w)
p.write_text(p.read_text("utf-8").replace("import re\n", "import re\nimport csv  # x\n", 1), "utf-8"); r, w = run(kit.check, "keeps", False, 1); check("a permission that is missing: what to do about it", not r and "put it in may" in w and "host.keep" in w, w)
p = NEW / "coin" / "addon.py"; p.write_text(p.read_text("utf-8").replace('"n":2}', '"n":2,}'), "utf-8"); r, w = run(kit.check, "coin", False, 1); check("a comma too many in the PROMPT is shown", not r and "is not JSON" in w and '"n":2,}' in w, w)
run(kit.new, "pomo", "focus"); r, w = run(kit.check, "pomo", False, 1); check("new --like: the example under another name", r and '"do":"pomo"' in (NEW / "pomo" / "addon.py").read_text("utf-8"), w)
for kind in kit.KINDS:
    run(kit.new, "my_" + kind, "", kind); r, w = run(kit.check, "my_" + kind, False, 1); check(f"new --kind {kind} passes as it is made", r and "FAIL" not in w and "NOTE" not in w and "LEFT" not in w and "| its own test | yes |" in w, w[-1500:])
    left = [f"{f.name}:{n}" for f in (NEW / f"my_{kind}").glob("*.*") for n, line in enumerate(f.read_text("utf-8").splitlines(), 1) if re.search(rf"""(["']){'dice' if kind == 'says' else kind}\1""", line)]; check("  under its new name only", not left, left)
r, w = run(kit.new, "plain2"); check("without a kind it is the plain one, and the others are named", (NEW / "plain2" / "addon.py").read_text("utf-8").count("dice") and all(f"new plain2 --kind {k}" in w for k in ("keeps", "site", "acts")), w)
r, w = run(kit.new, "x1", "", "nothing"); check("a kind that is not there", "There are says, keeps, site, acts" in w and not (NEW / "x1").exists(), w)
r, w = run(kit.new, "x1", "clips", "acts"); check("an example and a kind together", "Take --kind or --like" in w and not (NEW / "x1").exists(), w)
for name in ("player", "clips", "focus"): r, w = run(kit.check, name, False, 1); check(f"the example {name} holds", r, w[-1500:])

def edit(name, file, change): p = NEW / name / file; p.write_text(change(p.read_text("utf-8")), "utf-8")
run(kit.new, "dado"); edit("dado", "addon.toml", lambda t: t.replace("# [options]\n# sides", "[options]\nsides")); edit("dado", "addon.py", lambda t: t.replace('step.get("sides") or 6', 'step.get("sides") or self.host.options["sides"]').replace("came = [", "self.host.approve('Roll it', f'{sides} sides'); came = ["))
read, parts.read = parts.read, lambda *a: dict(read("none"), options=dict(dado=dict(sides=20), coin=dict(sides=4))); r, w = run(kit.attempt, "dado", ["n=1"]); check("try: with what the user set for it, and all of the card", r and '{"sides": 20}' in w and "Roll it | 20 sides" in w, w)
parts.read = lambda *a: dict(read("none"), options=dict(dado=dict(sides=7))); r, w = run(kit.attempt, "dado", ["n=1"]); check("  and what cannot be set is said", not r and "[options.dado]" in w, w); parts.read = read
run(kit.new, "hides"); (NEW / "hides" / "random.py").write_text("x = 1\n"); r, w = run(kit.check, "hides", False, 1); check("a file called like a part of Python is refused, before its test runs", not r and "FAIL its files have names of their own | random.py" in w and "its own test" not in w, w)
(NEW / "hides" / "random.py").rename(NEW / "hides" / "chance.py"); (NEW / "hides" / "json").mkdir(); r, w = run(kit.check, "hides", False, 1); check("  a folder without __init__.py hides nothing", r, w); (NEW / "hides" / "json" / "__init__.py").write_text(""); r, w = run(kit.check, "hides", False, 1); check("  and one with it does", not r and "json/ has the name" in w, w)
run(kit.new, "greedy"); edit("greedy", "addon.toml", lambda t: t.replace("may = []", 'may = ["windows"]\nportable = true')); edit("greedy", "addon.py", lambda t: t.replace('        """The user\'s words', '        if window and "Total" in window.text:\n            return dict(do="greedy")\n        """The user\'s words'))
r, w = run(kit.check, "greedy", False, 1); check("quick that takes everything as soon as a window is there", not r and "FAIL quick leaves other people's sentences alone | open youtube" in w, w)
edit("greedy", "addon.py", lambda t: t.replace('"Total" in window.text', "window.click(1)")); r, w = run(kit.check, "greedy", False, 1); check("  and the pretend window cannot be pressed either", not r and "window.click" in w, w)
if not nowindows.WINDOWS:
    import ctypes
    own = ctypes.PyDLL(None)
    check("the kit leaves Python's own libraries alone", isinstance(own, ctypes.PyDLL) and isinstance(own._handle, int) and own._handle != 0)
    check("page still gets a stand-in for user32", all(ctypes.PyDLL(name)._handle == 0 for name in ("user32", "USER32.DLL")))
    run(kit.new, "port"); edit("port", "addon.toml", lambda t: t.replace("may = []", 'may = ["programs"]')); edit("port", "addon.py", lambda t: t.replace("import re\n", "import re\nimport subprocess\n"))
    r, w = run(kit.check, "port", False, 1); check("a test that may need Windows is left, and the card says later", r and "LEFT its own test" in w and "| its own test | later |" in w, w)
    if importlib.util.find_spec("pyflakes"): check("an import that nothing uses is named and not counted", r and "NOTE imports that nothing uses | addon.py:" in w and "subprocess" in w, w)
    edit("port", "addon.toml", lambda t: t.replace("# portable = true", "portable = true")); r, w = run(kit.check, "port", False, 1); check("one that says portable is run, and the card says where", r and "| its own test | yes | not on Windows" in w, w)
    edit("port", "test.py", lambda t: t.replace('print("ok")', 'raise SystemExit("it broke")')); r, w = run(kit.check, "port", False, 1); check("  and counts", not r and "it broke" in w, w)
    edit("port", "addon.toml", lambda t: t.replace("portable = true", 'portable = "yes"')); r, w = run(kit.check, "port", False, 1); check("  portable is true or false and nothing else", not r and "portable is true or false" in w, w)
# the pretend TerpPilot that a test works with
import practice
run(kit.new, "voice2"); edit("voice2", "addon.toml", lambda t: t.replace("may = []", 'may = ["speak", "windows", "sites"]\n[sites]\n"api.example.com" = {}'))
a, h = practice.load(NEW / "voice2"); mine = a.real.host; mine.say("one"); h.waiting = True; mine.say("two"); mine.know("three"); time.sleep(.05); quiet = h.aloud == ["one"] and not h.known and mine.waiting is True
h.waiting = False; check("practice: what is said into an open question comes after it", quiet and h.aloud == ["one", "two"] and h.known == ["three"] and mine.waiting is False, (h.aloud, h.known))
no = mine.approve("Delete it", "a.txt"); h.yes = True; h.web["POST https://api.example.com/n"] = {}; mine.fetch("https://api.example.com/n", send=dict(text="milk"))
check("practice: host.cards has the whole card, and host.asked only the words", no is False and h.asked[0] == "Delete it" and len(h.asked) == 2 and h.cards[0] == dict(what="Delete it", item="a.txt", who="The add-on voice2") and "milk" in h.cards[1]["item"] and h.cards[1]["who"] == "The add-on voice2", h.cards)
check("practice: the add-on's folder lies in that of TerpPilot", mine.data == h.data / "addons-data" / "voice2" and mine.data.is_dir(), mine.data)
w = a.pane(practice.Window("Total", dict(role="Button", label="Buy", el="handle"), title="Shop")); check("practice: a pretend window, seen as in TerpPilot", w.text.count("Total") == 2 and w.labels == ["Total"] and [(k, v["label"], "el" in v) for k, v in w.read().rows.items()] == [(2, "Buy", False)] and w.title == "Shop", (w.text, w.rows))
a, h = practice.load(NEW / "my_acts"); mine, box_ = a.real.host, dict(role="CheckBox", label="A", selected=False); w = practice.Window(box_, dict(role="Edit", label="Name"), dict(role="RadioButton", label="x", selected=True), dict(role="RadioButton", label="y", selected=False)); seen = a.pane(w)
for step in (dict(do="click", id=1), dict(do="set", id=2, value="Sam"), dict(do="click", id=4)): mine.step(step, seen)
check("practice: a press works in the pretend window, and the texts follow", [r["selected"] for r in seen.rows.values()] == [True, False, False, True] and "Sam" in seen.text and len(h.steps) == 3 and box_["selected"] is False, seen.rows)
h.trouble = True; mine.step(dict(do="click", id=1), seen); h.trouble = PermissionError("you said no"); no = says(lambda: mine.step(dict(do="click", id=1), seen)); check("practice: trouble changes nothing, or is raised", no == "you said no" and seen.rows[1]["selected"] and len(h.steps) == 5, (no, seen.rows))

# what an add-on presses is taken back by TerpPilot itself, as the guide says, and a way_back of its own as well would turn it twice
import undo
extras.PLACES, there_, undo.there = (Path(__file__).resolve().parent.parent / "addons",), undo.there, lambda h: True
for twice in (False, True):
    p, a = his("boxes"); w = practice.Window(*(dict(role="CheckBox", label=x, selected=x == "B") for x in "ABC")); now = lambda: "".join("01"[r["selected"]] for r in w.rows.values())
    def act(step, window): done = undo.about(p, step, w, w.rows[step["id"]]); w.takes(step); done(step)
    p.act, was, H.terppilot = act, H.terppilot, p
    if twice: a["boxes"].real.way_back = lambda step: dict(do="boxes", to="off")
    p.past.begin(); p.serve(dict(do="boxes", to="on"), w); undo.finished(p); full = now(); p.told.clear(); p.past.begin(); said = says(lambda: p.serve(dict(do="undo"), w) or p.past.report[1]); H.terppilot = was
    if twice: check("  and with a way_back as well it is wrong, which is why the guide says none", now() != "010", (said, now()))
    else: check("boxes: undo that puts back those it ticked and leaves the one that was ticked before", full == "111" and now() == "010" and "Put back" in said, (full, said, now()))
undo.there, extras.PLACES = there_, (NEW, kit.EXAMPLES)
run(kit.new, "busy"); (NEW / "busy" / "test.py").write_text("raise SystemExit(75)\n", "utf-8"); r, w = run(kit.check, "busy", False, 1); check("a test that could not run has not passed", not r and "| its own test | **not tried** |" in w and "FAIL" not in w and "[addons]" not in w, w)
def told():
    """What the planner is told while an add-on is scored, with a stand-in for the planner."""
    import brain
    from types import SimpleNamespace as Fake
    seen, make = [], brain.make
    brain.make = lambda role, system: seen.append(system) or Fake(warm=lambda text: Fake(ask=lambda text: dict(text='{"do":"coin2"}'), kill=lambda: None))
    try: x = extras.load(kit.practice.Host(), "coin2", ()); return kit.score(x, kit.taken()[1], [dict(say="flip a coin", do="coin2")], 1), seen[0]
    finally: brain.make = make
r, w = told(); check("it is scored with all that the planner is told in the program", r[1] and all("- " + line in w for need, line in host.FITS if need in host.ADDONS) and "coin2" in w, (r, w[-600:]))

# the score: a planner that writes as real ones do, the short form and the slips with it
import brain
class Says:
    long = 0
    def warm(self, *_): return self
    def ask(self, text): return dict(text=next(a for q, a in SAID.items() if q in text))
    def kill(self): pass
SAID = {"flip it": '{"do":"dice","sides":2}\ndone', "over lines": '{"do":"dice",\n "sides":2}\ndone', "row three": 'click 3\n{"do":"dice"}', "a slip": '{"do":"look",,}\ndone "No."', "mine": 'click 3\n{"do":"dice"}'}
make, brain.make = brain.make, lambda *_: Says()
r, w = run(kit.score, Fake(name="dice", DO={"dice"}, PROMPT="x"), {}, [dict(say=k, do="dice" if k in ("flip it", "over lines", "mine") else "") for k in SAID], 1); brain.make = make
check("the score reads the planner as TerpPilot does", r and r[2] == '4/5; "mine" gave click', (r, w))

# the focus timer, with a pretend Windows setting: the power goes, and the PC sleeps
import practice; f = practice.load(kit.EXAMPLES / "focus")[0]; q = f.module.quiet = Fake(value=None); q.setting = lambda: q.value; q.put = lambda v: setattr(q, "value", v); q.off = lambda: q.value == 0
f.serve(dict(do="focus"), None); f.real.bell.cancel(); f.real.was.write_bytes(bytes(4)); w = says(lambda: type(f.real)(f.real.host) and "")
check("focus: a half-written file does not keep notifications off for good", not w and q.value == 1 and not f.real.was.exists(), (w, q.value))

f.module.LOOK = .05; f.serve(dict(do="focus"), None); clock = time.time; time.time = lambda: clock() + 3600
try:
    for _ in range(100): time.sleep(.05 * bool(f.real.end or q.value != 1))         # the end is noted first, notifications come a moment later
finally: time.time = clock
check("focus: over at its time, also when the PC slept over it", not f.real.end and q.value == 1, (f.real.end, q.value)); f.close()

r, w = run(kit.new, "timer"); check("new does not take the name of a step, which could never be loaded", "a step called timer" in w and not (NEW / "timer").exists(), w)

shutil.rmtree(NEW, True); extras.PLACES = (HOME,)
parts.NOW = dict(parts.read("none"), addons=dict(extra=["fine", "net2", "draw"], leave_out=[n for n in host.ADDONS if n != "draw"])); put("net2", more="import socket\n"); put("draw")
class S: pass
s = S(); s.push = lambda **k: got.append(k); s.log = lambda *a, **k: None; s.approve = None; s.hands = None; s.desktop = None; s.data = HOME
h = host.Host(s).load(); check("the app takes the good one, leaves the bad ones out and says so", list(h.addons) == ["draw", "fine"] and type(h.addons["draw"]).__name__ == "Draw" and set(h.failed) == {"net2", "draw"} and any("net2 was left out" in str(g) for g in got), (list(h.addons), h.failed))
check("and the planner hears of it", '{"do":"fine"}' in h.prompt() and h.owner("fine").name == "fine")
print(f"{good}/{good + bad}", flush=True); __import__("atexit")._run_exitfuncs(); __import__("os")._exit(bad > 0)
