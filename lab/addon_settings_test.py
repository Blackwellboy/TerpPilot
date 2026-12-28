"""Add-ons that others wrote, on the settings page: what is shown of each, setting its options there, and what must never happen. Pretend add-ons in a folder of its own; nothing on the screen is touched.

    python lab/addon_settings_test.py
"""
from here import LAB, ROOT, SCRATCH
import json, os, sys, tempfile, threading, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
HOME = Path(tempfile.mkdtemp(prefix="addonpage-", dir=SCRATCH)); (HOME / "data").mkdir(); (HOME / "addons").mkdir(); FILE = HOME / "data" / "setup.toml"; os.environ["TERPPILOT_SETUP"] = str(FILE)           # never the user's own
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
sys.path.append(str(Path(__file__).resolve().parent.parent / "kit")); import nowindows         # on a Mac or Linux it stands in for Windows
import page, choices, extras, host, options, parts         # page: before anything else loads comtypes, see app.py
extras.PLACES = (HOME / "shipped", HOME / "addons"); KEY, good, bad = "sk-" + "test0123456789abcdefnotakey", 0, 0
for v in ("TEA_TOKEN", "TEA_URL"): os.environ.pop(v, None)
CODE = "class Addon:\n    DO = {'%s'}\n    PROMPT = 'x'\n    def __init__(self, host): self.host = host; self.at = %s\n    def serve(self, step, window): return 'x'\n    def busy(self): return %s\n"
TEA = '''[options]
cups = {is = 2, about = "How many cups"}
strength = {is = 1.5, about = "Spoons for each"}
loud = {is = false, about = "Aloud"}
kinds = {is = ["Earl Grey"], about = "Which teas you have"}
days = {is = ["Mon"], about = "When", one_of = ["Mon", "Tue", "Wed"]}
milk = {is = "", about = "With what", one_of = ["", "milk", "oat"]}
note = {is = "", about = "What to write on the cup"}
kettle = {is = "", about = "The name of the Windows variable with the code of your kettle"}
'''


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def put(name, more="", may="", at="1", busy="False", about="Makes tea", where="addons"):
    f = HOME / where / name; f.mkdir(parents=True, exist_ok=True); (f / "addon.toml").write_text(f'name = "{name}"\nabout = "{about}"\nauthor = "Sam"\nversion = "1.2"\nmay = [{may}]\n{more}', "utf-8"); (f / "addon.py").write_text(CODE % (name, at, busy), "utf-8")


class App:
    """The program without its windows: a real host with real add-ons, and planners that are only made and closed."""
    def __init__(self):
        self.out, self.data, self.stuck, self.learned, self.closed, self.made = [], HOME / "data", None, 3, threading.Event(), 0
        s = self.session = Fake(push=self.push, standin=None, approve=None, log=lambda *a, **k: None, hands=None, desktop=None, data=self.data, active=False, state="idle", alone=False, ears=None, voice=None, thinker=None, searcher=None, goals=0, outside=Fake(goals=0), terppilot=Fake(busy=threading.Lock(), brain=None, sent=0), introduce=lambda: None)
        s.new_brain = self.brain; s.host = host.Host(s); s.host.addons = {}
    def brain(self, new, mine): self.made += 1; return Fake(close=lambda: None)
    def push(self, **m): self.out.append(json.loads(json.dumps(m)))
    last = property(lambda self: next(m for m in reversed(self.out) if m["t"] == "choices"))
    def row(self, name): self.page.show(); return next(x for x in self.last["addons"] if x["id"] == name)
    def ask(self, do, name, **more): self.page.asked(dict(do=do, what="addons", id=name, **more)); return self.last["last"]
    def options(self, name="tea"): return dict(self.session.host.addons[name].options)


def file(): return FILE.read_text("utf-8") if FILE.is_file() else ""
def write(text): FILE.write_text(text, "utf-8"); parts.NOW = None


def main():
    choices.ADDONS = host.ADDONS = {}           # only what others wrote
    put("tea", TEA + '[[try]]\nsay = "Make me a tea."\ndo = "tea"\n[[try]]\nsay = "Make me a coffee."\ndo = ""\n' + "".join(f'[[try]]\nsay = "Tea number {n}"\ndo = "tea"\n' for n in range(5)))
    put("kettle", '[sites]\n"api.example.com" = {key = "TEA_TOKEN"}\n', '"sites", "private"'); put("two", '[sites]\n"a.example.com" = {}\nhome = {address = "TEA_URL", key = "TEA_TOKEN"}\n', '"sites"'); put("wide", "", '"programs"', where="shipped"); put("falls", at="{}['n']")
    put("odd", 'try = "x"\n', about="one\\ntwo \\u202e three"); put("busy", TEA, busy="True"); write("# mine\n"); a = App(); a.page = choices.Choices(a); row, ask = a.row, a.ask

    # what is shown
    t = row("tea"); field = {o["id"]: o for o in t["options"]}
    check("three sentences of its own, and none that is not", t["says"] == ["Make me a tea.", "Tea number 0", "Tea number 1"], t["says"])
    check("a field for each option, by what it holds", [o["kind"] for o in t["options"]] == ["number", "number", "yes", "many", "some", "one", "text", "text"], t["options"])
    check("its name can be read, an empty choice has one, numbers come as they are written", (field["kettle"]["name"], field["milk"]["of"][0], field["cups"]["now"], field["strength"]["now"]) == ("Kettle", ["", "Nothing chosen"], "2", "1.5"), field)
    check("who wrote it, which version, and that it did not come with TerpPilot", (t["by"], t["version"], t["shipped"], row("wide")["shipped"]) == ("Sam", "1.2", False, True), t)
    check("its site is named, and what it may do is what extras says", row("kettle")["may"] == extras.may(extras.manifest(HOME / "addons" / "kettle")) and "api.example.com" in row("kettle")["may"][0], row("kettle")["may"])
    check("one that may start programs is marked as able to do everything", row("wide")["all"] and not row("kettle")["all"])
    check("odd texts are one line, and an odd try is no reason for an empty page", (row("odd")["about"], row("odd")["says"]) == ("one two three", []), row("odd"))
    # a key: only the name
    k = row("kettle"); check("a key that is missing: its variable by name, and what to do", k["needs"][0]["name"] == "TEA_TOKEN" and k["wants"].startswith("Put your key in the Windows variable TEA_TOKEN"), k)
    check("one that has another site to work with needs nothing first, but says what is missing", not row("two")["wants"] and [n["name"] for n in row("two")["needs"] if n["why"]] == ["TEA_URL", "TEA_TOKEN"], row("two"))
    os.environ["TEA_TOKEN"] = KEY; k = row("kettle"); check("there: nothing is missing", not k["wants"] and not k["needs"][0]["why"], k)
    os.environ["TEA_TOKEN"] = "two words " + KEY; k = row("kettle"); check("one that cannot be a key is said", "cannot be a key" in k["wants"], k); check("the key itself was never sent to the page", KEY not in json.dumps(a.out)); del os.environ["TEA_TOKEN"]

    # setting, while it is off
    r = ask("set", "tea", options=dict(cups="4")); check("set while it is off: kept, and said that it does not count yet", "once you switch this on" in r.get("kept", ""), r)
    check("only what was set stands in the file, below his note", file() == "# mine\n\n[options.tea]\ncups = 4\n", file())
    check("and it is still off", not row("tea")["on"] and not a.session.host.addons and "extra" not in file())
    for name, given, why in [("a word for a number", dict(cups="two"), "whole number"), ("half a cup", dict(cups="1.5"), "whole number"), ("digits of another script", dict(cups="\u0663"), "whole number"), ("no number at all", dict(strength="nan"), "a number"), ("a switch that is a text", dict(loud="yes"), "on or off"), ("not one of them", dict(milk="soy"), "not one of the choices"), ("one of several that is not there", dict(days=["Mon", "Sun"]), "not one of the choices"),
                             ("two lines", dict(note="a\nb"), "one line"), ("endless", dict(note="x" * 501), "500 letters"), ("a list with something else in it", dict(kinds=[1]), "a list"), ("a table", dict(note={}), "a text"), ("a key", dict(note=KEY), "looks like a key"), ("a key in a list", dict(kinds=["a", KEY]), "looks like a key"), ("a key where its variable belongs", dict(kettle="hunter2 !"), "Only the name")]:
        before = file(); r = ask("set", "tea", options=given); check(f"refused, at its field, and nothing kept: {name}", why in r.get("wrong", "") and r.get("field") == next(iter(given)) and file() == before, r)
    check("  and the key is in no message and no file", KEY not in json.dumps(a.out) and KEY not in file() and "hunter2" not in json.dumps(a.out))
    before = file()
    for name, id, given in [("an option it does not have", "tea", dict(sugar="1")), ("no options", "tea", None), ("an add-on that is not there", "nobody", {}), ("a way out of the folder", "../tea", {})]: r = ask("set", id, options=given); check(f"refused: {name}", r.get("wrong") and file() == before, r)
    a.page.asked(dict(do="set", what="brain", id="claude", options={})); check("  and nothing but add-ons is set this way", a.last["last"].get("wrong") and file() == before, a.last["last"])

    # on
    seal = row("tea")["seal"]; r = ask("use", "tea", on=True, seal=seal); check("switched on, it has what was set before", not r.get("wrong") and a.options()["cups"] == 4, (r, a.session.host.failed))
    old, n = a.session.host.addons["tea"], a.made; r = ask("set", "tea", options=dict(cups=" 6 ", strength="2", loud=True, kinds=["Assam", " ", "Assam", "Chai"], days=["Tue", "Wed"], milk="oat", note='say "hi" \u00fc', kettle="KETTLE_KEY")); now = a.options()
    check("set while it is on: it runs with all of it at once", r.get("kept") == "Saved" and now == dict(cups=6, strength=2.0, loud=True, kinds=("Assam", "Chai"), days=("Tue", "Wed"), milk="oat", note='say "hi" \u00fc', kettle="KETTLE_KEY") and a.session.host.addons["tea"] is not old and a.made == n + 1, (r, now))
    check("  the file says the same, and his note is there", options.chosen("tea", extras.manifest(HOME / "addons" / "tea")["options"], parts.read()["options"]["tea"]) == now and file().startswith("# mine\n") and FILE.read_text("utf-8").count("[options.tea]") == 1, file())
    f = {o["id"]: o for o in row("tea")["options"]}; check("  the page as well, with what it is without him", (f["cups"]["now"], f["cups"]["usual"], f["loud"]["usual"], f["kettle"]["variable"]) == ("6", "2", "off", "missing"), f)
    ask("set", "tea", options=dict(cups="2")); check("set back to what it was: that counts, too", a.options()["cups"] == 2 and row("tea")["options"][0]["usual"] == "")
    # when it does not work out
    ok, old = file(), a.session.host.addons["tea"]; load = extras.load; extras.load = lambda *_: (_ for _ in ()).throw(extras.Bad("tea does not start. addon.py line 3: KeyError: 'n'")); r = ask("set", "tea", options=dict(cups="9")); extras.load = load
    check("it does not start with that: said, the one before goes on, and the file is as it was", "KeyError" in r.get("wrong", "") and a.session.host.addons["tea"] is old and a.options()["cups"] == 2 and file() == ok and not row("tea")["fix"], (r, row("tea")["fix"]))
    ask("use", "busy", on=True, seal=row("busy")["seal"]); r = ask("set", "busy", options=dict(cups="9")); check("one in the middle of something is not started anew", "still running" in r.get("wrong", "") and a.options("busy")["cups"] == 2, r)
    code = HOME / "addons" / "tea" / "addon.py"; was = code.read_text("utf-8"); code.write_text(was + "# more\n", "utf-8"); kept = (HOME / "data" / "addons-read.json").read_text("utf-8"); t = row("tea"); check("files that changed: off, and what to do", not t["on"] and "addon.py changed" in t["fix"] and "switch it on again" in t["fix"], t["fix"])
    r = ask("set", "tea", options=dict(cups="7")); check("  setting an option does not switch it on again", "switch it on again first" in r.get("wrong", "") and (HOME / "data" / "addons-read.json").read_text("utf-8") == kept and "cups = 7" not in file(), r); code.write_text(was, "utf-8")
    r = ask("use", "falls", on=True, seal=row("falls")["seal"]); check("one with a mistake in it says where, and stays off", "KeyError" in r["wrong"] and "falls" not in parts.read()["addons"]["extra"], r)
    a.session.host.failed["busy"] = "busy does not start"; check("one that is on and could not start says that it does nothing", "does nothing: busy does not start" in row("busy")["fix"], row("busy")["fix"]); a.session.host.failed.clear()

    # its files change while it is on: it ends at once, and he can leave it off as well as switch the new one on
    f = put("news"); f = HOME / "addons" / "news" / "addon.py"; f.write_text(f.read_text("utf-8") + "    def quick(self, text, window): return dict(do='news') if text == 'any news' else None\n    def around(self): return 'News is on'\n    shut = 0\n    def close(self): self.shut += 1\n", "utf-8"); first = f.read_text("utf-8")
    def runs(): x = a.session.host.addons["news"]; return bool(x.quick("any news", None)), bool(x.around()), bool(x.PROMPT), not x.ended
    r = ask("use", "news", on=True, seal=row("news")["seal"]); check("one that hears a sentence and tells the planner something", not r.get("wrong") and all(runs()), (r, runs())); old = a.session.host.addons["news"].real
    f.write_text(first + "# another\n", "utf-8"); t = row("news"); check("its files changed: once the page has seen it, it hears nothing, tells nothing and is closed", not any(runs()) and old.shut == 1 and t["changed"] and not t["on"], (runs(), old.shut, t["fix"]))
    check("  and the planner gets a clean memory", a.session.goals >= 24, a.session.goals)
    f.write_text(first, "utf-8"); t = row("news"); check("  with its old files back it does not begin again by itself, and the page does not say that it is on", not any(runs()) and t["changed"] and not t["on"] and "while it was on" in t["fix"], t["fix"])
    r = ask("use", "news", on=True, seal=row("news")["seal"]); check("  switched on again, it runs", not r.get("wrong") and all(runs()) and not row("news")["changed"], (r, runs()))
    f.write_text(first + "# another\n", "utf-8"); r, new = "", a.session.host.addons["news"].real
    try: a.session.host.addons["news"].serve(dict(do="news"), None)
    except RuntimeError as e: r = str(e)
    check("asked for something first: the same, and it says why", "changed while it was on" in r and not any(runs()), (r, runs()))
    r = ask("use", "news", on=False); check("left off: it is out of the file and not among what runs, so that share.py can take it away", not r.get("wrong") and "news" not in parts.read()["addons"].get("extra", []) and "news" not in a.session.host.addons and not row("news")["changed"] and not row("news")["fix"], (r, file()))
    check("  and it was closed once each time, not twice", (old.shut, new.shut) == (1, 1), (old.shut, new.shut))
    r = ask("use", "news", on=True, seal=row("news")["seal"]); check("  and the new one can be switched on after that", not r.get("wrong") and all(runs()), r); ask("use", "news", on=False)

    # what somebody wrote into the file
    write('# mine\n[addons]\nextra = []\n\n[options.tea]  # his\n# strong\nmilk = "soy"\ncups = 5\nsugar = 1\n\n[options.busy]\ncups = 3   # three\n'); a.session.host.addons = {}; a.page = choices.Choices(a); t = row("tea")
    check("a mistake in the file: said, and the fields hold what can be", "sugar" in t["wrong"] and [o["now"] for o in t["options"] if o["id"] in ("cups", "milk")] == ["5", ""], t)
    r = ask("set", "tea", options=dict(milk="oat")); check("saving here mends it, and leaves the rest of the file alone", r.get("kept") and parts.read()["options"]["tea"] == dict(cups=5, milk="oat") and "# strong" in file() and "# three" in file() and not row("tea")["wrong"], file())
    check("  his own file lies beside it", 'milk = "soy"' in FILE.with_name("setup.before.toml").read_text("utf-8"))
    write('options.tea = {cups = 5}\n'); a.page = choices.Choices(a); ask("set", "tea", options=dict(loud=True)); check("written in another way, it is still right", tomllib.loads(file())["options"] == dict(tea=dict(cups=5, loud=True)), file())
    # the page
    html = (Path(ROOT) / "ui" / "panel.html").read_text("utf-8"); check("the page has a field for every kind there is, and sends what was set", all(f"o.kind==='{k}'" in html for k in ("yes", "one", "some", "many", "number")) and "do:'set',what:'addons'" in html)
    check("one that changed has a button to leave it off, which sends off", "x.changed&&!ask&&keyed(btn('Leave it off',()=>use(false))" in html and "x.changed?use(false):draw()" in html)
    check("and switching one on still takes a second press", "if(on&&!ask){sure=x.id;draw()" in html and "seal:x.seal" in html)


if __name__ == "__main__":
    main(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
