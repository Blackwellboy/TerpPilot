"""Add-ons and skills that somebody else wrote badly: odd manifests, damaged files, names that clash or differ only in capitals, paths that lead out
of their folder. Each one is refused in plain words or read as it should be, and the good ones beside it go on working.
Made-up files in a folder of its own only. No model, no window, no waiting.

    python lab/extrasdeep_test.py
"""
from here import ROOT, SCRATCH
import json, os, random, re, shutil, string, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
import page, door, extras, host, parts, pc, pilot, skills         # page: before anything else loads comtypes, see app.py
HOME = Path(tempfile.mkdtemp(prefix="extrasdeep-", dir=SCRATCH)); SHIPPED, OWN, DATA = HOME / "shipped", HOME / "own", HOME / "data"
for p in (SHIPPED, OWN, DATA): p.mkdir()
extras.PLACES, dice, good, bad, logged, did = (SHIPPED, OWN), random.Random(20), 0, 0, [], []
H = Fake(data=DATA, log=lambda k, **d: logged.append((k, d)), approve=lambda what, item="", who="": did.append((what, item, who)) or True, push=lambda **k: did.append(k),
         said="his words", order="current request", talk=lambda: [], say=lambda *a: None, know=lambda *a: None, private=lambda: None)
CODE = "class Addon:\n    DO = {%r}\n    PROMPT = 'does it'\n    def __init__(self, host): self.host = host\n    def serve(self, step, window): return %s\n%s"


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def head(folder, **other):
    m = dict(name=folder, about="does it", author="somebody", version="1", may=[]) | other
    return "".join(f"{k} = {json.dumps(v)}\n" for k, v in m.items() if v is not None)


def put(name, at=OWN, body="'ok'", more="", front="", do=None, toml=None, **files):
    f = at / name; f.mkdir(exist_ok=True)
    for n, x in {"addon.toml": head(name) if toml is None else toml, "addon.py": front + CODE % (do or name, body, more), **{re.sub("__py$", ".py", k): v for k, v in files.items()}}.items():
        (f / n).parent.mkdir(parents=True, exist_ok=True); (f / n).write_bytes(x if isinstance(x, bytes) else x.encode("utf-8"))
    return f


def fails(run, *kinds):
    """The reason in words, "" if there was none, and the bare error if it was of another kind."""
    try: run(); return ""
    except (kinds or (extras.Bad,)) as e: return str(e) or "no words"
    except Exception as e: return f"!! {e!r}"


# ---- what an add-on says about itself ---------------------------------------------
wrong = {}
for field in ("name", "about", "author", "version"):
    for value in (None, "", " \t", 5, True, ["x"]):
        w = fails(lambda: extras.manifest(put("mani", toml=head("mani", **{field: value}))))
        if w != f"mani: addon.toml does not say its {field}": wrong[field, str(value)] = w
check("a field that is missing, empty or no text is named", not wrong, wrong)
wrong = {v: w for v in (None, "words", 1, True) if "no list called may" not in (w := fails(lambda: extras.manifest(put("mani", toml=head("mani", may=v)))))}
check("may that is no list", not wrong, wrong)
w = fails(lambda: extras.manifest(put("mani", toml=head("mani", may=["words", "Words", 7, "everything"]))))
check("each permission that does not exist is named, also one in capitals, and the real one is not", "it asks for Words, 7, everything. There are windows, words," in w, w)
ODD = {"no toml": b"name mani", "not utf-8": b'name = "\xff\xfe"', "utf-16": head("mani").encode("utf-16"), "zeros": b"\0" * 40, "cut off": head("mani").encode()[:-4], "twice the same line": head("mani") + 'name = "mani"\n'}
wrong = {k: w for k, t in ODD.items() if not (w := fails(lambda: extras.manifest(put("mani", toml=t)))).startswith("mani: addon.toml cannot be read")}
check(f"{len(ODD)} damaged manifests: said in words", not wrong, wrong)
check("an empty one lacks its name", "does not say its name" in (w := fails(lambda: extras.manifest(put("mani", toml="")))), w)
m = extras.manifest(put("mani", toml="\ufeff# mine\r\n" + head("mani", about="Größe 大小", may=["words", "network"]).replace("\n", "\r\n") + "extra = 5\r\n[table]\r\nx = 1\r\n"))
check("one from Notepad, with a mark in front, Windows' line ends, other letters and more fields than needed, is read", m["about"] == "Größe 大小" and m["may"] == ["words", "network"], m)
class Folder:                                   # one that is never made: Windows would not keep some of these names
    def __init__(self, name, **other): self.name, self.text = name, head(name, **other)
    def __truediv__(self, _): return Fake(read_text=lambda _: self.text)


letters, wrong = string.ascii_letters + string.digits + "_-. é", []
for n in range(150):
    name = "".join(dice.choice(letters) for _ in range(dice.choice((1, 2, 3, 23, 24, 25)))) if n % 3 else dice.choice(string.ascii_lowercase) + "".join(dice.choice(string.ascii_lowercase + "_0189") for _ in range(dice.randrange(1, 24)))
    fine = 2 <= len(name) <= 24 and name[0] in string.ascii_lowercase and set(name) <= set(string.ascii_lowercase + string.digits + "_")
    if (w := fails(lambda: extras.manifest(Folder(name)))) and fine or not w and not fine or w.startswith("!!"): wrong.append((name, w))
check("150 names: small letters, numbers and _ from 2 to 24 long, and nothing else", not wrong, wrong[:4])
for said in ("Mani", "MANI", "mani ", "other", "../mani"):
    w = fails(lambda: extras.manifest(put("mani", toml=head(said)))); check(f"it lies in mani and calls itself {said!r}", "has to be the folder's name" in w, w)
heard, look = extras.heard(), extras.heard; taken = sorted(x for x in heard if re.fullmatch(r"[a-z][a-z0-9_]{1,23}", x)); extras.heard = lambda: heard        # reading the pages once is enough
wrong = [n for n in taken if "Take another name" not in fails(lambda: extras.manifest(Folder(n, may=["show"]))) or fails(lambda: extras.manifest(Folder(n)))]; extras.heard = look
check(f"none of the {len(taken)} messages of the bar can be the name of one that may show things, and it is no matter for others", len(taken) > 20 and "shell" in taken and not wrong, wrong[:5])

# ---- which one is meant -------------------------------------------------------------
put("same", SHIPPED, "'shipped'"); put("same", OWN, "'own'"); put("mine", OWN)
check("one that came with the program is not replaced by one of the same name", extras.load(H, "same", ()).serve({}, None) == "shipped" and extras.find("mine") == OWN / "mine")
(SHIPPED / "mine").mkdir(); check("an empty folder of that name is not in the way", extras.find("mine") == OWN / "mine")
w = fails(lambda: extras.load(H, "nobody", ())); check("one that is not there", "there is no add-on called nobody" in w, w)
w = fails(lambda: extras.load(H, "MINE", ())); check("the same name in capitals is not a second add-on", w, w)

# ---- the files beside it --------------------------------------------------------------
put("mine", **{"sub/helper.py": ""})
x = extras.load(H, "mine", ()); was = dict(x.prints)
put("mine", **{"__pycache__/addon.cpython-311.pyc": b"x", "sub/__pycache__/helper.cpython-311.pyc": b"y", ".git/config": "x"})
check("what Python and git leave there is no change", extras.prints(OWN / "mine") == was and x.serve({}, None) == "ok")
for file, text in (("notes.txt", "x"), ("sub/tool.exe", b"MZ"), ("addon.toml", head("mine", version="2")), ("__pycache__/gone.cpython-311.pyc", b"x")):
    old = (OWN / "mine" / file).read_bytes() if (OWN / "mine" / file).exists() else None
    put("mine", **{"addon.toml": head("mine"), file: text}); w = fails(lambda: x.serve({}, None), RuntimeError)
    now = extras.prints(OWN / "mine")
    check(f"{file} changed while it was on: it stops", x.ended and "changed while it was on" in w and {k for k in now.keys() | was.keys() if now.get(k) != was.get(k)} == {file}, w)
    (OWN / "mine" / file).unlink() if old is None else (OWN / "mine" / file).write_bytes(old)
    w = fails(lambda: x.serve({}, None), RuntimeError)
    check(f"{file} restored: the old instance stays off", extras.prints(OWN / "mine") == was and x.ended and "Switch it on again" in w, w)
    x = extras.load(H, "mine", ())
    check(f"{file} restored: a fresh instance works", not x.ended and x.serve({}, None) == "ok")
one = {"addon.py": "1", "addon.toml": "2"}; LIST = DATA / "addons-read.json"
def since(now, kept=None):
    if kept is not None: LIST.write_text(kept if isinstance(kept, str) else json.dumps(kept), "utf-8")
    return extras.changed(DATA, "it", now)
LIST.unlink(missing_ok=True); check("nothing written down yet: nothing changed", since(one) == "" and extras.switched(DATA) == {})
extras.switch(DATA, "it", one); extras.switch(DATA, "that", {"addon.py": "9"})
check("two are written down side by side", extras.switched(DATA) == {"it": one, "that": {"addon.py": "9"}} and since(one) == "" and not LIST.with_name("addons-read.json.new").exists())
SEEN = [({**one, "addon.py": "x"}, "addon.py changed since"), ({**one, "new.py": "3"}, "new.py changed since"), ({"addon.py": "1"}, "addon.toml changed since"), ({"addon.py": "x", "b.py": "1"}, "addon.py and 2 more changed since"), ({}, "addon.py and 1 more changed since")]
wrong = [(now, since(now)) for now, says in SEEN if not since(now).startswith(says)]; check("another text, one more, one less, or all: it says which", not wrong, wrong)
w = since({**one, "a" * 100 + ".py": "1"}); check("a long name is cut at its front", w.startswith("a" * 57 + ".py changed"), w)
wrong = {k: w for k in ("", "{", "[]", "5", "null", '"it"', "\0") if "nobody knows whether" not in (w := since(one, k))}; check("a damaged list: nobody knows, so none of them runs", not wrong, wrong)
extras.switch(DATA, "that", {"addon.py": "9"})
check("switching one on after that does not bring back the others", "nobody knows" in since(one) and extras.changed(DATA, "that", {"addon.py": "9"}) == "" and extras.changed(DATA, "that", one))
extras.switch(DATA, "it", one); check("until each was switched on itself", since(one) == "" and "nobody knows" in extras.changed(DATA, "third", one))
put("moved"); extras.switch(DATA, "moved", {"addon.py": "old"}); w = fails(lambda: extras.load(H, "moved", ())); check("one that is not as it was does not even begin", "It stays off until you switch it on again" in w, w)
LIST.unlink()

# ---- what its code is ------------------------------------------------------------------
BAD = {"no Python": "def (", "a zero in it": "x = 1\0", "tabs and blanks": "if 1:\n\tx = 1\n        y = 2\n", "not utf-8": b"x = '\xff'\n"}
wrong = {k: w for k, t in BAD.items() if not (w := fails(lambda: extras.load(H, put("code", **{"helper.py": t}).name, ()))).startswith("code: helper.py is not valid Python")}
check("a second file that is no Python: which one, although nobody loads it", not wrong, wrong); (OWN / "code" / "helper.py").unlink()
(OWN / "bare").mkdir(); (OWN / "bare" / "addon.toml").write_text(head("bare")); w = fails(lambda: extras.load(H, "bare", ())); check("no addon.py", w == "bare has no addon.py", w)
SHAPE = {"no class": ("x = 1\n", "has no class Addon"), "no DO": ("class Addon:\n    PROMPT = ''\n    def __init__(s, h): pass\n    def serve(s, a, b): pass\n", "has no DO"),
         "no place for the host": ("class Addon:\n    DO = {'shape'}\n    PROMPT = ''\n    def serve(s, a, b): pass\n", "does not start. "), "a class that breaks": ("class Addon:\n    def __init__(self, host):\n        self.x = 1 / 0\n", "addon.py line 3: ZeroDivisionError")}
wrong = {k: w for k, (t, says) in SHAPE.items() if says not in (w := fails(lambda: extras.load(H, put("shape", **{"addon.py": t}).name, ())))}; check("a class that is missing, half there, or breaks", not wrong, wrong)
def shaped(old, new):
    p = put("shape") / "addon.py"; p.write_text(p.read_text("utf-8").replace(old, new), "utf-8"); return fails(lambda: extras.load(H, "shape", ()))
wrong = {d: w for d in ("set()", "[]", "{}", "{'shape': 1}", "None", "7", "{'Shape'}", "{'a'}", "{'a b'}", "{'shape', 5}", "{'x' * 25}", "{'shape\\n'}", "{'größe'}") if "DO has to name its steps" not in (w := shaped("{'shape'}", d))}
check("DO that names no step, or one in other letters", not wrong, wrong); check("a list or a row of names is as good", not shaped("{'shape'}", "['shape', 'shape2']") and not shaped("{'shape'}", "('shape',)"))
check("PROMPT that is no text", "PROMPT has to be a text" in (w := shaped("'does it'", "['does it']")), w); check("250 words are allowed, 251 not", not shaped("'does it'", "'word ' * 250") and "has 251 words" in (w := shaped("'does it'", "'word ' * 251")), w)
FORM = {"quick": "quick has to be def quick(self, text, window)", "told": "told has to be def told(self, step)", "around": "around has to be def around(self)", "stop": "stop has to be def stop(self)"}
wrong = {}
for n, says in FORM.items():
    if says not in (w := fails(lambda: extras.load(H, put("form", more=f"    def {n}(self, a, b, c): pass\n").name, ()))): wrong[n] = w
check("a function that takes something else than the app gives", not wrong, wrong)
x = extras.load(H, put("rest", more="    def quick(self, *all): return None\n    def told(self, step, how='x'): return 'did ' + how\n").name, ()); check("one that takes more than it has to is fine", x.quick("a", None) is None and x.told({}) == "did x")

# files of its own, further down, and two add-ons with a file of the same name
put("left", body="who()", front="from .helper import who\n", helper__py="def who(): return 'left'\n"); put("right", body="who()", front="from .helper import who\n", helper__py="def who(): return 'right'\n")
a, b = extras.load(H, "left", ()), extras.load(H, "right", ()); check("two add-ons with a helper.py each keep their own", (a.serve({}, None), b.serve({}, None)) == ("left", "right"))
put("tree", body="n()", front="from .sub.deep import n\n", **{"sub/deep.py": "from ..top import N\ndef n(): return N\n", "top.py": "N = 4\n"}); w = fails(lambda: extras.load(H, "tree", ())); check("a file further down may not go up again", "imports from outside its own folder" in w, w)
put("tree", **{"sub/deep.py": "def n(): return 5\n"}, body="n()", front="from .sub.deep import n\n"); check("and one that stays down works", extras.load(H, "tree", ()).serve({}, None) == 5)
put("lazy", body="self.get()", more="    def get(self):\n        from .later import n\n        return n\n", later__py="n = 1\n"); x = extras.load(H, "lazy", ()); (OWN / "lazy" / "later.py").write_text("n = 2\n")
w = fails(lambda: x.real.serve({}, None)); check("a file that is loaded late is the one that was read, or none", w == "later.py changed after it was read", w)
put("again", body="1"); a = extras.load(H, "again", ()); put("again", body="2"); b = extras.load(H, "again", ()); check("loaded once more it is the new one, not what is left of the old one", b.serve({}, None) == 2)

# ---- while it works -----------------------------------------------------------------------
x = extras.load(H, put("work", body="step.pop('do') and step.update(n=9)").name, ()); step = dict(do="work", n=1); x.serve(step, None); check("it cannot change the step that is kept", step == dict(do="work", n=1), step)
for e in door.SLIPS:
    def slip(*_): raise (e("utf-8", b"", 0, 1, "x") if e is UnicodeDecodeError else e("q"))
    x.real.serve = slip; w = fails(lambda: x.serve({}, None), RuntimeError); check(f"{e.__name__}: a mistake in it, and it says whose", w.startswith("The add-on work has a mistake in it. "), w)
def sentence(*_): raise RuntimeError("The printer is off")
x.real.serve = sentence; check("a sentence of its own stays as it is", fails(lambda: x.serve({}, None), RuntimeError) == "The printer is off")
for given, wanted in ((None, None), ("work", None), ([], None), ({}, None), (dict(do="click"), None), (dict(do="work", n=1), dict(do="work", n=1)), (dict(do=None), None)):
    x.real.quick = lambda t, w: given; check(f"quick gives {given!r}", x.quick("a", None) == wanted)
def stuck(*_): raise ValueError("no")
x.real.around = lambda: None; a = x.around(); x.real.around = lambda: "x" * 999; check("around: nothing, or not more than 300 letters", a == "" and len(x.around()) == 300)
x.real.told = lambda s: "y" * 999; check("told: not more than 120", len(x.told({})) == 120); x.real.busy = x.real.there = stuck; check("one that cannot say whether it is busy is not", x.busy() is False and x.there() is False)
lent = extras.Lent(H, extras.manifest(put("lent", toml=head("lent", may=["show", "words"]))), OWN / "lent", {})
check("it gets what it asked for", lent.said == "his words" and lent.order == "current request" and lent.talk() == [] and lent.here == str(OWN / "lent"))
quiet = extras.Lent(H, extras.manifest(put("quiet")), OWN / "quiet", {})
check("without words it gets no current request", fails(lambda: quiet.order) == "quiet did not ask for order")
wrong = {k: w for k in {g for _, got in extras.MAY.values() for g in got} - {"said", "order", "talk", "push", "shell", "draw", "say", "know", "step"} if f"lent did not ask for {dict(fetch='sites').get(k, k)}" != (w := fails(lambda: getattr(lent, k)("https://example.com") if k in ("fetch", "brain") else getattr(lent, k)))}; check("and nothing else, each by its name", not wrong, wrong)
wrong = {k: w for k, f in dict(say=lambda: lent.say("x"), know=lambda: lent.know("x"), step=lambda: lent.step({}, None)).items() if "lent did not ask for" not in (w := fails(f))}; check("nor by calling it", not wrong, wrong)
did.clear(); w = [fails(lambda: lent.push(t=t)) for t in ("ask", "Lent", "", None)] + [fails(lambda: lent.push(text="x"))]; lent.push(t="lent", n=1); check("only messages of its own name reach the bar", all("for its own messages" in x for x in w) and did == [dict(t="lent", n=1)], (w, did))
check("nothing of the host can be changed", all("tried to change" in fails(lambda: setattr(lent, k, 1)) for k in ("said", "name", "approve", "new")) and lent.name == "lent")
did.clear(); lent.approve("Delete\n\n  a.txt\t?", "a.txt"); lent.approve("z" * 201); lent.approve("z" * 200)
check("its question is one line, not longer than can be read, and says that it was cut", did == [("Delete a.txt ?", "a.txt", "The add-on lent"), ("z" * 200 + " ... and 1 more characters", "", "The add-on lent"), ("z" * 200, "", "The add-on lent")], did)
logged.clear(); lent.log("k" * 99, name="other", what="other", n=[1], text="t" * 999); check("what it logs has its name on it and is short", logged == [("addon", dict(name="lent", what="k" * 40, n="[1]", text="t" * 200))], logged)
check("its folder is its own", lent.data == DATA / "addons-data" / "lent" and lent.data.is_dir())

# ---- one bad one among good ones ----------------------------------------------------------
x = [put("alpha"), put("omega"), put("gamma")]; ends = "    def close(self): self.host.log('closed', who=%r)\n"
put("nopy", **{"addon.py": "def ("}); put("notoml", toml="="); put("boom", front="1 / 0\n"); put("quits", front="raise SystemExit\n"); put("thief", do="alpha", more=ends % "thief"); put("clicks", do="click"); put("weird", toml=head("weird", may=[["words"]]))
put("deepone", front="x = " + "-" * 40000 + "1\n"); put("draw")
EXTRA = ["alpha", "nopy", "notoml", "gone", "boom", "quits", "gamma", "thief", "clicks", "weird", "deepone", "Alpha", "draw", "omega"]; notes = []
s = Fake(push=lambda **k: notes.append(k), log=lambda k, **d: logged.append((k, d)), approve=None, hands=None, desktop=None, data=DATA); logged.clear()
h = host.Host(s); h.addons["draw"] = Fake(DO={"draw"}, PROMPT="", close=lambda: None); part = h.addons["draw"]
h.fill(h.addons, (), dict(parts.read("none"), addons=dict(extra=EXTRA, leave_out=[*host.ADDONS])))
check("eleven bad ones: the three good ones are there and work", [n for n in h.addons if n != "draw"] == ["alpha", "gamma", "omega"] and all(h.addons[n].serve({}, None) == "ok" for n in ("alpha", "gamma", "omega")), [*h.addons])
check("each bad one has its reason, and he is told of each once", set(h.failed) == set(EXTRA) - {"alpha", "gamma", "omega"} and all(h.failed[n] for n in h.failed if n != "deepone") and all(sum(f"The add-on {n} was left out" in str(k) for k in notes) == 1 for n in h.failed), ({n: h.failed.get(n) for n in EXTRA[-6:]}, set(h.failed) ^ set(EXTRA), [str(k)[-90:] for k in notes]))
check("the part of that name stays", h.addons["draw"] is part and "already" in h.failed["draw"], h.failed.get("draw"))
check("a step belongs to the one that had it first, and the second one is closed", h.owner("alpha").name == "alpha" and "wants the step alpha" in h.failed["thief"] and any(d.get("who") == "thief" for k, d in logged), h.failed.get("thief"))
check("nor can it have one of the program's own", "wants the step click" in h.failed["clicks"], h.failed.get("clicks"))
check("only those that run are written down as read", set(extras.switched(DATA)) == {"alpha", "gamma", "omega"}, extras.switched(DATA))

# ---- skills: the head of a SKILL.md ----------------------------------------------------------
HEADS = {"name: a\ndescription: b": dict(name="a", description="b"), "name:a": {}, "Name: A\nNAME: B": dict(name="B"), "name:": dict(name=""), "description: a: b: c": dict(description="a: b: c"), "description: a #b": dict(description="a"), "description: a#b": dict(description="a#b"),
         "description: 'a # b' # c": dict(description="a # b"), 'description: "a \\"b\\" \\\\ c"': dict(description='a "b" \\ c'), "description: |\n  a\n\n  b\nname: c": dict(description="a b", name="c"), "description: >-\n  a\n  name: x": dict(description="a name: x"),
         "description: 'it''s'": dict(description="it's"), "description: 'open": dict(description="'open"), "- a\n? b\nname: c": dict(name="c"), "tags:\n  - x\n  - y\nname: c": dict(tags="- x - y", name="c"), "description: größe 大": dict(description="größe 大"), "x_y-z: 1": {"x_y-z": "1"}}
wrong = {k: got for k, v in HEADS.items() if (got := skills.split(f"---\n{k}\n---\nbody\n")) != (v, "body")}; check(f"{len(HEADS)} heads", not wrong, wrong)
wrong = {t: got for t, v in {"": ({}, ""), "---": ({}, "---"), "---\nname: a": ({}, "---\nname: a"), "---\nname: a\n---": (dict(name="a"), ""), "\n\n---  \nname: a\n---\t\nb\n---\nc": (dict(name="a"), "b\n---\nc"), "a\n---\nname: b\n---\nc": ({}, "a\n---\nname: b\n---\nc")}.items() if (got := skills.split(t)) != v}
check("no head, half a head, a line in the text that looks like one", not wrong, wrong)
wrong = []
for _ in range(400):
    t = "".join(dice.choice(("---", "\n", "name", ":", " ", "'", '"', "\\", "|", ">-", "#", "a", "é", "\t", "\u202e", "\0")) for _ in range(dice.randrange(40)))
    try:
        v = skills.visible(t); got, body = skills.split("---\n" + v + "\n---\nend")
        if skills.visible(v) != v or not body.endswith("end") or any("\n" in x or x != x.strip() for x in got.values()) or {"\0", "\u202e"} & set(v): wrong.append(t)
    except Exception as e: wrong.append((t, repr(e)))
check("400 heads of rubbish: never an error, every value is one line, nothing hidden is left, and the text stays", not wrong, wrong[:3])
check("line ends of every kind are one kind, and hidden letters go", skills.visible("a\r\nb\rc\u200bd\ufeffe\x07f\x7f\tg") == "a\nb\ncdef\tg" and skills.visible("a\x07\x7f\tb\r\nc") == "a\tb\nc")
check("one name however it is written", len({skills.squash(x) for x in ("Release Notes", "release-notes", "RELEASE_NOTES", "release\u200bnotes", " releaseNotes ")}) == 1 and skills.squash("--- !") == "")

# ---- skills: folders -----------------------------------------------------------------------------
A, B = HOME / "a", HOME / "b"; skills.PLACES, skills.CLAUDE, skills.HOME = [A, B, HOME / "none"], HOME / "claude", HOME / "me"
def skill(at, name="", text="Do it.", raw=None, **files):
    at.mkdir(parents=True, exist_ok=True); (at / "SKILL.md").write_bytes(raw if raw is not None else f"---\nname: {name or at.name}\ndescription: about {name or at.name}\n---\n{text}\n".encode("utf-8"))
    for n, x in files.items(): (at / n).parent.mkdir(parents=True, exist_ok=True); (at / n).write_bytes(x if isinstance(x, bytes) else x.encode("utf-8"))
    return at
asked, answer = [], [True]
S = Fake(data=DATA, terppilot=Fake(guest=None, open=False, goal="", brain=None), push=lambda **k: None, log=lambda *a, **k: None, approve=lambda what, item="", many=(): asked.append((what, list(many))) or answer[0])
skill(A / "good"); skill(A / "last"); skill(A / "rubbish", raw=bytes(dice.randrange(256) for _ in range(3000))); skill(A / "nothing", raw=b""); skill(A / "wide", raw="---\nname: wide\n---\nx".encode("utf-16")); skill(A / "nameless", "'!!!'")
(A / "isfolder" / "SKILL.md").mkdir(parents=True); skill(A / "Loud", "LOUD-ONE", "First."); skill(B / "loud", "loud_one", "Second."); skill(A / "1" / "2" / "3", "third"); skill(A / "1b" / "2" / "3" / "4", "fourth"); skill(A / "last" / "inner", "inner"); skill(A / ".git" / "x", "hidden")
s = skills.Skills(S); names = [x.name for x in s.there()]
check("rubbish, an empty file and a folder called SKILL.md: the good ones are all there", {"good", "last", "third"} <= set(names), names)
check("one without a letter in its name cannot be called, so it is not there", "!!!" not in names, names); check("three folders down and no further, not in a skill and not in .git", not {"fourth", "inner", "hidden"} & set(names), names)
check("two names that differ only in capitals and strokes are one skill, the first one", [x.folder.parent.name for x in s.there() if x.key == "loudone"] == ["a"], names)
w = [fails(lambda: s.agree(n), pc.Trouble) for n in ("nothing",)]; check("the empty one says why it is no use, and he is not asked", w == ["the skill nothing has no text that can be used"] and not asked, (w, asked))
x = s.agree("LOUD ONE"); check("called in any letters it is the one he sees on the card", "First." in asked[-1][1] and f"It lies in {x.folder}" in asked[-1][1], asked)
s.agree("good"); n = len(asked); s.agree("Good"); check("agreed once, not asked again", len(asked) == n)
skill(A / "good", **{"tool.py": "1", "sub/more.md": "More.", "pic.png": b"\x89PNG", "big.txt": "x" * (skills.BIG + 1), "node_modules/n.md": "no"}); s.agree("good"); lines = asked[-1][1]
check("files were added: he is asked again, and reads what they are", len(asked) == n + 1 and lines[0] == "It has changed since you said yes" and "It comes with programs, which I do not run: big.txt, tool.py" in lines and "More texts in it: sub/more.md" in lines, lines[:6])
x = s.agree("good"); check("a picture is no program, one too long is no text, and packages are not looked at", x.others == ["big.txt", "pic.png", "tool.py"] and set(x.texts) == {"SKILL.md", "sub/more.md"}, (x.others, [*x.texts]))
S.terppilot.goal = "x"; s.serve(dict(do="skill", name="good", file=".\\sub\\more.md")); check("a file of it, written the way Windows does", "More." in s.page and "sub/more.md" in s.page, s.page[:200])
wrong = {f: w for f in ("../last/SKILL.md", "..\\last\\SKILL.md", "sub/../../last/SKILL.md", str(A / "last" / "SKILL.md"), "/SKILL.md", "sub", "tool.py", "node_modules/n.md", "sub/more.md\0") if "has no text" not in (w := fails(lambda: s.serve(dict(do="skill", name="good", file=f)), pc.Trouble)) or s.page}
check("a path that leaves its folder, or a file that is no text of it, gives nothing", not wrong, wrong)
answer[0] = "yes"; w = fails(lambda: s.agree("last"), pilot.No); check("only a real yes counts", w and str((A / "last").resolve()) not in s.yes and not w.startswith("!!"), w); answer[0] = True
book = DATA / "addons-data" / "skills.json"; kept = json.loads(book.read_text("utf-8")); me = os.path.realpath(A / "good")
wrong = []
for t in ("", "{", "[]", "5", "null", "\0", "[" * 5000, json.dumps({me: 5}), json.dumps({me: {}}), json.dumps({me: {**kept[me], "mark": 5}}), json.dumps({me: {**kept[me], "about": None}})):
    book.write_text(t, "utf-8"); q = skills.Skills(S)
    if me in q.yes or q.off or not q.there(): wrong.append(t[:60])
check("a damaged list of what he agreed to counts as no yes", not wrong, wrong)
book.write_text(json.dumps({**kept, "x": 5, "y": {"off": "true"}, "z": {"off": True}}), "utf-8"); q = skills.Skills(S); check("one bad line in it does not cost the others", set(q.yes) == set(kept) and q.off == {"z"}, (q.yes.keys(), q.off))

# ---- skills: plugins, from books that another program keeps ------------------------------------------
P = skills.CLAUDE / "plugins"; box = P / "cache" / "tools"; skill(box / "skills" / "good", "good", "Another text."); skill(box / "extra" / "more", "more"); skill(box.parent / "secret" / "s", "outside")
(box / ".claude-plugin").mkdir(); plug = box / ".claude-plugin" / "plugin.json"
def book_of(name, x): p = skills.CLAUDE / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(x if isinstance(x, str) else json.dumps(x), "utf-8")
GOOD = {"tools@shop": [{"installPath": str(box)}]}
for more, wanted in ((None, {"good"}), ("extra", {"good", "more"}), (["./extra/", 5, None, "skills"], {"good", "more"}), ("..", {"good"}), ("extra\0text", {"good"}), (["../secret", str(box.parent / "secret"), "skills/../../secret", "\0"], {"good"}), ({"a": 1}, {"good"})):
    plug.write_text(json.dumps(dict(skills=more)), "utf-8"); got = [f.name for f in skills.inside(box)]; check(f"a plugin that keeps its skills in {str(more).replace(str(HOME), '...')[:60]!r}", set(got) == wanted, got)
plug.write_text("{", "utf-8"); check("its own description is damaged: the usual folder counts", [f.name for f in skills.inside(box)] == ["good"])
book_of("plugins/installed_plugins.json", dict(plugins={"a@x": 5, "b@x": None, "c@x": [], "d@x": [{}, 7, {"installPath": 3}], "e@x": {"installPath": str(HOME / "not there")}, **GOOD, "z@x": [{"installPath": str(box), "projectPath": str(HOME / "other")}]}))
got = skills.plugins(); check("odd lines among the installed ones: the good one is there", ("tools", box) in got and not {"a", "b", "c", "d", "z"} & {n for n, _ in got}, got)
s = skills.Skills(S); names = [x.name for x in s.there()]; check("a plugin's skill with the name of one of his: his keeps the name, the other one has the plugin's in front", {"good", "tools:good"} <= set(names) and next(x for x in s.there() if x.name == "good").folder == Path(me), names)
wrong = {}
for t in ("", "[]", "5", "{", {"plugins": 5}, {"plugins": None}, {"plugins": [1]}): book_of("plugins/installed_plugins.json", t); got = skills.plugins(); wrong |= {str(t): got} if got else {}
check("a book that is damaged has none, and no error", not wrong, wrong); book_of("plugins/installed_plugins.json", dict(plugins=GOOD))
for on, wanted in (({"tools@shop": False}, 0), ({"tools@shop": True}, 1), ({"tools": False}, 1), ({"tools@shop": 0}, 1), ([], 1), (None, 1)): book_of("settings.json", dict(enabledPlugins=on)); check(f"switched {json.dumps(on)}", len(skills.plugins()) == wanted, skills.plugins())

shutil.rmtree(HOME, True)
print(f"{good}/{good + bad}", flush=True); __import__("atexit")._run_exitfuncs(); __import__("os")._exit(bad > 0)
