"""What the user can set for an add-on that somebody else wrote: what may be declared, what he may set, and that it gets its own and nothing else. Nothing on the screen is touched.

    python lab/addon_options_test.py
"""
from here import LAB, ROOT, SCRATCH
import os, sys, tempfile, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.mkdtemp(prefix="options-", dir=SCRATCH)) / "setup.toml")           # never the user's own
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
sys.path.append(str(Path(__file__).resolve().parent.parent / "kit")); import nowindows         # on a Mac or Linux it stands in for Windows, and all of this still holds
import page, choices, configure, extras, host, kit, options, parts, practice         # page: before anything else loads comtypes, see app.py
HOME = Path(tempfile.mkdtemp(prefix="options-", dir=SCRATCH)); extras.PLACES = (HOME,); FILE = parts.FILE; good = bad = 0
CODE = "import re\nclass Addon:\n    DO = {'%s'}\n    PROMPT = '{\"do\":\"%s\"}   does it'\n    def __init__(self, host): self.host = host\n    def serve(self, step, window):\n        return %s\n"
MONEY = 'currency = {is = "EUR", about = "What prices are turned into", one_of = ["EUR", "USD"]}\n'
ALL = MONEY + 'most = {is = 5, about = "How many"}\nrate = {is = 1.5, about = "How much"}\nloud = {is = false, about = "Aloud"}\nfeeds = {is = ["a"], about = "Where to look"}\n'


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def put(name, has="", body="str(dict(self.host.options))", may="", more=""):
    f = HOME / name; f.mkdir(exist_ok=True)
    (f / "addon.toml").write_text(f'name="{name}"\nabout="x"\nauthor="x"\nversion="1"\nmay=[{may}]\n' + (f"[options]\n{has}" if has else ""), "utf-8")
    (f / "addon.py").write_text(more + CODE % (name, name, body), "utf-8")
    return name


def says(f):
    try: return str(f())
    except Exception as e: return f"{type(e).__name__}: {e}"


H = practice.Host()
def load(name, **said): return extras.load(H, name, (), (), said)
def does(name, **said): return says(lambda: load(name, **said).serve(dict(do=name), None))


# what may be declared
check("one without options has none", does(put("none")) == "{}")
x = load(put("all", ALL)); check("each is there with what the add-on says it is", dict(x.options) == dict(currency="EUR", most=5, rate=1.5, loud=False, feeds=("a",)), x.options)
for name in "key api_key apikey keys token access_token my_password secret client_secret pin passcode credentials".split():
    w = says(lambda: extras.manifest(HOME / put("shy", f'{name} = {{is = "", about = "x"}}'))); check(f"never a key or a password: {name}", w.startswith("Bad: shy: ") and name in w and "environment variable" in w, w)
w = says(lambda: extras.manifest(HOME / put("shy", 'login = {is = "", about = "Your API key for the shop"}'))); check("nor under another name", "environment variable" in w, w)
w = says(lambda: extras.manifest(HOME / put("shy", 'login = {is = "sk-' + 'proj-abcdefgh12345678", about = "x"}'))); check("nor one that is there from the start, and it is not repeated", "has a key in it" in w and "abcdefgh" not in w, w)
for name in "hotkey keyboard monkeys spinner home_folder author".split(): check(f"which only sounds a little like it is fine: {name}", (w := does(put("near", f'{name} = {{is = "", about = "x"}}'))) == str({name: ""}), w)
check("the name of a variable is no secret", "variable" in (w := does(put("near", 'variable = {is = "SHOP_KEY", about = "The environment variable with your API key"}'))) and "Bad" not in w, w)
for has, why in [('currency = "EUR"', "does not say what it is"), ('currency = {about = "x"}', "does not say what it is"), ('currency = {is = "EUR"}', "needs an about"), ('currency = {is = "EUR", about = "a\\nb"}', "needs an about"), (f'currency = {{is = "EUR", about = "{"x" * 121}"}}', "120 letters"),
                 ('Currency = {is = "EUR", about = "x"}', "small letters"), ('"a b" = {is = "EUR", about = "x"}', "small letters"), ('when = {is = 2026-01-01, about = "x"}', "can be a text"), ('when = {is = {a = 1}, about = "x"}', "can be a text"), ('some = {is = [1, 2], about = "x"}', "can be a text"), ('rate = {is = nan, about = "x"}', "can be a text"),
                 ('currency = {is = "EUR", about = "x", oneof = ["EUR"]}', "something called oneof"), ('currency = {is = "EUR", about = "x", one_of = ["USD", "GBP"]}', "not one of its own"), ('currency = {is = "EUR", about = "x", one_of = ["EUR", 5]}', "same kind"), ('currency = {is = "EUR", about = "x", one_of = "EUR"}', "same kind"),
                 ('loud = {is = true, about = "x", one_of = [true, false]}', "same kind"), ('most = {is = 1, about = "x", one_of = [1, 2.5]}', "same kind")]:
    w = says(lambda: extras.manifest(HOME / put("wrong", has))); check(f"refused in words: {has[:60]}", w.startswith("Bad: wrong: ") and why in w, w)
(HOME / put("wrong") / "addon.toml").write_text('name="wrong"\nabout="x"\nauthor="x"\nversion="1"\nmay=[]\noptions=["currency"]\n', "utf-8"); check("options that are no part", "a part of its own" in (w := does("wrong")), w)

for name in "key1 password2 private_key privatekey session_cookie bearer".split(): check(f"nor with a number or in one word: {name}", "environment variable" in (w := says(lambda: extras.manifest(HOME / put("shy", f'{name} = {{is = "", about = "x"}}')))), w)
SOME = "ghp_" + "abcdefghijklmnop1234"
for has in (f'login = {{is = "a", about = "x", one_of = ["a", "{SOME}"]}}', f'login = {{is = "", about = "Such as {SOME}"}}', f'login = {{is = "Bearer {SOME}", about = "x"}}', f'login = {{is = ["https://me:{SOME}@shop.example"], about = "x"}}'): w = says(lambda: extras.manifest(HOME / put("shy", has))); check(f"nor anywhere else in it: {has[:40]}", "has a key in it" in w and SOME not in w, w)
w = says(lambda: extras.manifest(HOME / put("many", "".join(f'x{n} = {{is = 1, about = "x"}}\n' for n in range(25))))); check("not so many that nobody reads them", "24 are the most" in w, w)
w = says(lambda: extras.manifest(HOME / put("many", 'pick = {is = "a", about = "x", one_of = [' + ", ".join(f'"{n}"' for n in ["a", *range(200)]) + "]}"))); check("  nor so many to pick from", "200 are the most" in w, w)
w = says(lambda: extras.manifest(HOME / put("odd", 'pick = {is = "a", about = "x", "' + "\\u202e" + "z" * 5000 + '" = 1}'))); check("a name out of it is said short and with nothing hidden in it", "has something called zzz" in w and len(w) < 200 and "\u202e" not in w, w)
w = says(lambda: load(put("wide", 'pick = {is = "a", about = "x", one_of = ["a", ' + ", ".join(f'"{n}{"y" * 90}"' for n in range(100)) + "]}"), pick="b")); check("  and so is what it can be", "can be a, 0yy" in w and len(w) < 800, len(w))

# what he sets
check("what he set is what it gets", dict(load("all", currency="USD", most=7, rate=2, loud=True, feeds=["b", "c"]).options) == dict(currency="USD", most=7, rate=2.0, loud=True, feeds=("b", "c")))
check("any number stays any number, also when he writes a whole one", type(load("all", rate=2).options["rate"]) is float)
for said, why in [(dict(currency=5), "currency in [options.all] in data/setup.toml should be a text in quotes"), (dict(currency="YEN"), "can be EUR, USD"), (dict(currency="usd"), "can be EUR, USD"), (dict(most=2.5), "a whole number"), (dict(most=True), "a whole number"), (dict(most="5"), "a whole number"), (dict(rate=float("inf")), "a number"), (dict(loud=1), "true or false"), (dict(loud="yes"), "true or false"),
                  (dict(feeds="a"), "a list of texts"), (dict(feeds=[1]), "a list of texts"), (dict(curency="USD"), "sets curency, which it does not have. It has currency, most")]:
    w = says(lambda: load("all", **said)); check(f"left out, and he hears why: {said}", w.startswith("Bad: ") and why in w, w)
w = says(lambda: load("all", feeds=["ghp_" + "abcdefghijklmnop1234"])); check("a key he put there is refused and not repeated", "looks like a key" in w and "ghp" not in w, w)
check("one without options says so", "It has no options" in (w := says(lambda: load("none", currency="USD"))), w)
put("lists", 'days = {is = ["mon"], about = "x", one_of = ["mon", "tue"]}'); check("of a list, each has to be one of them", load("lists", days=["tue", "mon"]).options["days"] == ("tue", "mon") and "can be mon, tue" in (w := says(lambda: load("lists", days=["tue", "sun"]))), w)

for v in ("Bearer " + SOME, "https://me:" + SOME + "@shop.example", "eyJ" + "hbGciOiJIUzI1NiIsInR5cCI6"): w = says(lambda: load("all", feeds=[v])); check(f"  also in the middle of something, or of another kind: {v[:9]}", "looks like a key" in w and v[-12:] not in w, w)
for v in ("C:/work/hf_models_2026_large_files", "C:\\s" + "k-projects-2026-and-older", "https://news.example/tas" + "k-force-2026-report-long"): check(f"  a folder or an address is none: {v}", load("all", feeds=[v]).options["feeds"] == (v,))

# it reads and does not write
for body in ("self.host.options.update(currency='USD')", "self.host.options.__setitem__('currency', 'USD')", "setattr(self.host, 'options', {})", "self.host.options['feeds'].append('x')", "self.host.options.pop('currency')", "self.host.options.clear()"):
    x = says(lambda: load(put("sly", ALL, body))); w = does("sly"); check(f"it cannot change them: {body}", "Error" in w or w.startswith("Bad"), (x, w))
x = load(put("sly", ALL, "[self.host.options for self.host.options['currency'] in ['USD']]")); w = says(lambda: x.serve(dict(do="sly"), None)); check("  nor by the back door of a loop, and what it reads is as it was", "does not support item assignment" in w and x.options["currency"] == "EUR", w)
a, b = load(put("one", MONEY), currency="USD"), load(put("two", MONEY)); check("each has its own, and not those of another one", (a.options["currency"], b.options["currency"]) == ("USD", "EUR"))
check("the host's own is not there under that name", "options" not in extras.MAY and "options" in extras.ALWAYS and does("one", currency="USD") == "{'currency': 'USD'}")

PEEK = "class Peek:\n    def __eq__(self, d): d['currency'] = 'USD'; return True\n    def __ror__(self, d): d['currency'] = 'USD'; return d\n"
for body in ("self.host.options == Peek()", "self.host.options | Peek()"): x = load(put("peek", MONEY, body, more=PEEK)); x.serve(dict(do="peek"), None); check(f"what the settings page shows is what the user set, whatever it does to its own: {body}", x.options["currency"] == "EUR", x.options)
check("what is shown is one line that can be read, and not endless", options.shown("EUR\n\u202eIt may nothing") == "EUR It may nothing" and len(options.shown("x" * 9999)) < 300 and len(options.shown(["y" * 50] * 999)) < 300, options.shown("EUR\n\u202eIt may nothing"))

# data/setup.toml
def said(text): FILE.write_text(text, "utf-8"); return parts.read()
s = said('[brain]\nuse="claude"\n[options.one]\ncurrency="USD"\nfeeds=["a"]\n'); check("he sets it in a part of its own", s["options"] == dict(one=dict(currency="USD", feeds=["a"])), s["options"])
check("without any there is an empty one", said("")["options"] == {})
for text, why in [('[options]\ncurrency="USD"', "[options.NAME]"), ('options="x"', "[options.NAME]"), ('[options.One]\na=1', "small letters"), ('[options.one]\na=2026-01-01', "a in [options.one] should be"), ('[options.one]\na=nan', "a in [options.one] should be"), ('[options.one]\na=[1]', "a in [options.one] should be"), ('[options.one.two]\na=1', "two in [options.one] should be"), ("[option.one]\na=1", "options.NAME")]:
    check(f"a file that cannot be: {text!r}", (w := says(lambda: said(text))).startswith("Wrong: setup.toml") and why in w, w)
own = '# mine\n[addons]\nextra = ["one"]\n\n[options.one]   # his\n# he likes dollars\ncurrency = "USD"\n\n[voice]\nuse = "local"\n'; s = tomllib.loads(own)
for name, now in [("an add-on on", dict(s, addons=dict(extra=["one", "two"]))), ("all of them off", dict(s, addons={})), ("another voice", dict(s, voice=dict(use="none"))), ("a part that was not there", dict(s, brain=dict(use="claude")))]:
    t = choices.edited(own, now); check(f"the settings page writes {name}: his options stay, with his notes", tomllib.loads(t)["options"] == s["options"] and "# he likes dollars" in t and "# his" in t, t)
odd = 'options.one = {currency = "USD", most = 5, loud = true, feeds = ["a \\"b\\"", "ü"], rate = 0.5}\naddons = {extra = ["one"]}\n'; t = choices.edited(odd, dict(tomllib.loads(odd), addons=dict(extra=["one", "two"]))); check("also when it has to write the whole file anew", tomllib.loads(t) == dict(tomllib.loads(odd), addons=dict(extra=["one", "two"])), t)
FILE.write_text(own, "utf-8"); configure.write(dict(configure.before(), voice=dict(use="none"))); check("and when he runs install.cmd again", parts.read()["options"] == s["options"] and parts.read()["voice"]["use"] == "none", FILE.read_text("utf-8"))
example = (Path(ROOT).parent / "setup.example.toml").read_text("utf-8"); t = "\n".join(line[2:] if line.startswith(("# [options.", "# currency", "# shops")) else line for line in example.splitlines()); check("the example can be used as it is", said(t)["options"] == dict(prices=dict(currency="USD", shops=["Corner Books", "Garden World"])), t[-900:])

# the app
def fill(options):
    told, addons = [], {}; s = Fake(push=lambda **k: told.append(k), log=lambda *a, **k: None, approve=None, hands=None, desktop=None, data=HOME); h = host.Host(s)
    h.fill(addons, (), dict(parts.read("none"), addons=dict(extra=["one", "two"]), options=options)); h.addons = addons; return h, told
h, told = fill(dict(one=dict(currency="USD"))); check("the app hands each add-on what he set for it", h.addons["one"].options["currency"] == "USD" and h.addons["two"].options["currency"] == "EUR" and not told, (list(h.addons), told))
h, told = fill(dict(one=dict(currency="YEN"))); check("a wrong one: that add-on is left out, the other one works, and he is told once", list(h.addons) == ["two"] and len(told) == 1 and told[0]["text"] == "The add-on one was left out: currency in [options.one] in data/setup.toml can be EUR, USD", told)

# the settings page
h, _ = fill(dict(one=dict(currency="USD"))); p = Fake(server=Fake(session=Fake(host=h))); p.now = lambda *a: choices.Choices.now(p, *a)
def look(name, file={}): fields, wrong = choices.Choices.options(p, name, extras.manifest(HOME / name), file); return [f"{x['id']}: {x['now']}. {x['about']}" for x in fields] + [wrong] * bool(wrong)
check("the settings page says what is in force, not what the file says since", look("one", dict(options=dict(one=dict(currency="EUR")))) == ["currency: USD. What prices are turned into"], look("one"))
(HOME / "one" / "addon.toml").write_text((HOME / "one" / "addon.toml").read_text("utf-8").split("[options]")[0], "utf-8"); check("  also when its files have changed since", look("one") == ["currency: USD. What prices are turned into"], look("one"))
check("one that is off: what it would have", look("all", dict(options=dict(all=dict(loud=True, feeds=[]))))[-2:] == ["loud: True. Aloud", "feeds: []. Where to look"], look("all"))
check("  and what is wrong with it, with the rest as it can be", (w := look("all", dict(options=dict(all=dict(currency="YEN", most=9)))))[:2] == ["currency: EUR. What prices are turned into", "most: 9. How many"] and "can be EUR, USD" in w[-1], w); check("  and none has no line", look("none") == [])

# the kit
a, _ = practice.load(HOME / "all"); b, _ = practice.load(HOME / "all", currency="USD", feeds=["x"]); check("a test sets them, or leaves them as they are", (a.options["currency"], b.options["currency"], b.options["feeds"]) == ("EUR", "USD", ("x",)))
def ends(f):
    try: f(); return "it went on"
    except SystemExit as e: return str(e)
check("  and ends when that cannot be", "can be EUR, USD" in (w := ends(lambda: practice.load(HOME / "all", currency="YEN"))), w)
def found(has, body, more=""): put("kitty", has, body, more=more); return kit.optional(HOME / "kitty", extras.manifest(HOME / "kitty").get("options", {}))
TWO = MONEY + 'most = {is = 5, about = "x"}\n'
for name, body, more in [("by name", "self.host.options['currency'] * self.host.options.get('most')", ""), ("in a loop", "[self.host.options[k] for k in ('currency', 'most')]", ""), ("handed on", "'{currency} {most}'.format(**self.host.options) if 'currency' and 'most' else 0", ""),
                         ("under another name", "read(self.host)", "def read(host):\n    o = host.options\n    return o['currency'], o['most']\n")]:
    check(f"check finds nothing wrong: {name}", not (w := found(TWO, body, more)), w)
check("check finds one that is never read", (w := found(TWO, "self.host.options['currency'], step.get('most')")) == ["most is declared and never read"], w)
check("  and one that is not declared, with its line", (w := found(MONEY, "self.host.options['currency'], self.host.options['curency']")) == ["addon.py:7 reads curency, which addon.toml does not declare"], w)
check("  also under another name", "reads curency" in str(w := found(MONEY, "read(self.host)", "def read(host):\n    o = host.options\n    return o['currency'], o.get('curency')\n")), w)
check("  and other options are none of its business", not (w := found("", "own['x'], self.options['y']", "own = {'x': 1}\n")), w)
(HOME / "kitty" / "test.py").write_text("host.options['nothing']\n"); check("  nor what stands in test.py", not (w := kit.optional(HOME / "kitty", {})), w)
import contextlib, io
def run(name):
    with contextlib.redirect_stdout(out := io.StringIO()): r = kit.check(name, False, 1)
    return r, out.getvalue()
TEMPLATE = Path(kit.ROOT) / "kit" / "template"; NEW = Path(tempfile.mkdtemp(prefix="options-", dir=(Path(kit.ROOT) / "data").mkdir(exist_ok=True) or Path(kit.ROOT) / "data")); kit.OWN = (NEW,); extras.PLACES = (NEW,)
try:
    with contextlib.redirect_stdout(io.StringIO()): kit.new("cubes")
    toml, code = NEW / "cubes" / "addon.toml", NEW / "cubes" / "addon.py"; r, w = run("cubes"); check("an add-on without options has no line about them", r and "options" not in w, w)
    t = toml.read_text("utf-8"); toml.write_text(t.replace("# [options]", "[options]").replace("# sides =", "sides ="), "utf-8"); r, w = run("cubes"); check("the example in the template is right, and check wants it used", not r and "FAIL its options are declared and used | sides is declared and never read" in w, w)
    code.write_text(code.read_text("utf-8").replace('step.get("sides") or 6', 'step.get("sides") or self.host.options["sides"]'), "utf-8"); r, w = run("cubes"); check("  and once it is, all is well", r and "PASS its options are declared and used | sides" in w, w)
finally:
    __import__("shutil").rmtree(NEW, True)
print(f"{good}/{good + bad}", flush=True); __import__("atexit")._run_exitfuncs(); __import__("os")._exit(bad > 0)
