"""The check itself: does it find each kind of mistake, and does it leave good files alone? With made-up files and tests in a temp folder.

    python lab/check_test.py
"""
import _thread, base64, contextlib, io, json, subprocess, sys, tempfile, textwrap, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.stdout.reconfigure(encoding="utf-8")
import check as c
TOP, JS = Path(tempfile.mkdtemp(prefix="check Zoë-")), Path(tempfile.mkdtemp(prefix="check-")); good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def put(name, text):
    p = TOP / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, "utf-8"); return p


def found(name, text, public=True):
    p = put(name, text); out = c.read([p], JS, TOP, public); p.unlink(); return [(line, what) for _, line, what in out]


# ---- reading. The private things are put together here, or this file would be one of the findings
NODE = c.shutil.which("node")
for what, name, text, line, says in filter(None, [
        ("a name that does not exist", "a.py", "def f():\n    return nobody\n", 2, "undefined name 'nobody'"), ("an import nobody uses", "a.py", "import os\nimport sys\nprint(sys)\n", 1, "'os' imported but unused"),
        ("two functions of one name", "a.py", "class Two:\n    def f(self): return 1\n    def f(self): return 2\n", 3, "redefinition"), ("a method that a value takes the place of", "a.py", "class One:\n    def f(self): self.g = set()\n    def g(self): return 1\n", 2, "self.g is a method of One"), ("a name that a second one took the place of", "a.py", "OWN = [1]\n\n\ndef f(): return OWN\n\n\nOWN = dict(a=2)\n", 7, "already something else"), ("Python that does not compile", "a.py", "x = 1\nif x\n", 2, "does not compile"),
        ("a check that is always true", "a.py", "assert (1 == 2, 'no')\n", 1, "assertion is always true"), ("broken JSON", "a.json", "{'a': 1}", 0, "cannot be read"), ("broken settings", "a.toml", "a = \n", 0, "cannot be read"),
        ("a page whose script does not compile", "a.html", "<p>x</p>\n<script>\nlet a = 1;\nlet b = ;\n</script>", 4, "does not compile") if NODE else (),
        ("a window's script that does not compile", "main.cjs", "const a = {\n", 0, "does not compile") if NODE else (), ("PowerShell that does not compile", "a.ps1", "$a = 1\nif ($a { 'x' }\n", 2, "does not compile"),
        ("a folder on somebody's PC", "a.md", "Look in T:" + "/work/things.\n", 1, "a path on"), ("somebody's own folder", "a.py", "x = 'C" + ":/Use" + "rs/bob/x'\n", 1, "a path on"),
        ("a key", "a.toml", 'key = "sk-' + 'a1B2' * 6 + '"\n', 1, "a key"), ("somebody's address", "a.md", "Ask bob" + "@mail.com\n", 1, "e-mail")]):
    got = found(name, text); check(f"found: {what}", any(says in x and (n == line or not line) for n, x in got), got)
    if says in ("a path on", "a key", "e-mail"): check("  and it is not written into the log", not any("bob" in x or "a1B2" in x or "things" in x for _, x in got), got)
for what, name, text in [("an import with its reason beside it", "a.py", "import os       # for its effect\n"), ("a list that grows", "a.py", "WORDS = [1]\nWORDS = [*WORDS, 2]\nWORDS += [3]\n"), ("a name that is only sometimes there", "a.py", "try:\n    import json\nexcept ImportError:\n    json = None\nprint(json)\n"),
                         ("a script of another kind, and one from a file", "a.html", '<script type="application/json">{x</script>\n<script src="x.js"></script>\n<script type="module">import a from "./a.js"; await a;</script>'),
                         ("paths that are nobody's", "a.md", "C:/path/to/TerpPilot, C:\\Windows, https://x.com/home, me@example.com\n"), ("PowerShell 5 as it is", "a.ps1", "param([string]$Name = 'x')\nforeach ($n in 1..3) { \"$Name $n\" }\n")]:
    got = found(name, text); check(f"left alone: {what}", not got, got)

# ---- live key shapes and committed .env files. Made up and put together here, so this file stays clean
BODY = "a1B2c3D4e5F6g7H8j9K0"
HEX48 = "0123456789abcdef" * 3
def jwt(claim):
    enc = lambda x: base64.urlsafe_b64encode(json.dumps(x, separators=(",", ":")).encode()).decode().rstrip("=")
    return enc({"alg": "HS256", "typ": "JWT"}) + "." + enc(claim) + "." + "s1gn4tur3" * 4
for what, text in [
        ("a Stripe live secret key", 'key = "sk_' + 'live_' + BODY + '"\n'),
        ("a Stripe test secret key", 'key = "sk_' + 'test_' + BODY + '"\n'),
        ("a Stripe restricted live key", 'key = "rk_' + 'live_' + BODY + '"\n'),
        ("a Stripe publishable live key", 'key = "pk_' + 'live_' + BODY + '"\n'),
        ("a Stripe webhook secret", 'key = "wh' + 'sec_' + BODY + '"\n'),
        ("a Supabase secret key", 'key = "sb_' + 'secret_' + BODY + 'AbCdEfGhIjK"\n'),
        ("a Supabase service role JWT", 'key = "' + jwt({"role": "service_" + "role", "iss": "supabase"}) + '"\n'),
        ("a Supabase service role value in config", 'service_' + 'role = "' + BODY + 'AbCdEfGhIjKlMnOp"\n'),
        ("an AWS temporary key id", 'key = "ASIA' + "A1B2C3D4E5F6G7H8" + '"\n'),
        ("an AWS secret access key", 'aws_' + 'secret_' + 'access_' + 'key = "' + BODY + BODY + '"\n'),
        ("a Google OAuth client secret", 'key = "GOC' + 'SPX-' + BODY + 'AbCd"\n'),
        ("a Google OAuth access token", 'key = "ya' + '29.' + BODY + 'AbCd"\n'),
        ("a GitHub token", 'key = "gh' + 'p_' + BODY + '"\n'),
        ("a GitHub fine-grained token", 'key = "github_' + 'pat_' + BODY + '"\n'),
        ("an OpenAI key", 'key = "sk-' + 'proj-' + BODY + '"\n'),
        ("an Anthropic key", 'key = "sk-' + 'ant-' + 'api03-' + BODY + '"\n'),
        ("an ElevenLabs key", 'key = "sk_' + HEX48 + '"\n'),
        ("a Fireworks key", 'key = "fw_' + BODY + 'Ab12"\n'),
        ("a private key block", "-----BEGIN " + "PRIVATE KEY-----\nMIIE\n-----END PRIVATE KEY-----\n")]:
    got = found("a.txt", text); check(f"found: {what}", any("a key" in x and n == 1 for n, x in got), got)
    check("  and the key itself is not written into the log", not any(frag in x for _, x in got for frag in (BODY, HEX48)), got)
for name, text in [(".env", "API_KEY=12345\n"), (".env.local", "API_KEY=12345\n"), (".env.production", "DB=12345\n")]:
    got = found(name, text); check(f"refused: a committed {name} file", any(n == 0 and ".env" in x for n, x in got), got)
for name in (".env.example", ".env.sample", ".env.template", ".envrc"):
    got = found(name, "API_KEY=name\n"); check(f"left alone: a clean {name} file", not got, got)
got = found(".env.example", 'key = "sk_' + 'live_' + BODY + '"\n'); check("found: a real key in an example .env file", any("a key" in x for _, x in got), got)
for what, text in [("a short lookalike", 'key = "sk_' + 'live_' + 'abc"\n'), ("an env name that only mentions it", 'key = "SUPABASE_' + 'SERVICE_' + 'ROLE_KEY"\n'),
                   ("a short Slack lookalike", 'key = "xox' + 'b-' + 'abcdefghij"\n'), ("an uppercase hex body", 'key = "sk_' + "A" * 48 + '"\n')]:
    got = found("a.txt", text); check(f"left alone: {what}", not got, got)
check("in the project itself paths may stand", not found("a.py", "x = 'T:" + "/work/things'\n", public=False))
put("src/a.py", "x = 1\n"); put("data/calls/his.py", "nobody\n"); put(".venv/b.py", "nobody\n"); here = [p.relative_to(TOP).as_posix() for p in c.files(TOP)]
check("nobody's data and no packages are looked at", here == ["src/a.py"], here)
broken = put(".git", "gitdir: nowhere\n"); here = [p.relative_to(TOP).as_posix() for p in c.files(TOP) if p != broken]; broken.unlink()
check("nor where Git refuses, and what is there is still read", here == ["src/a.py"], here)
if c.shutil.which("git"):
    put(".gitignore", "data/\n.venv/\n"); subprocess.run(["git", "init", "-q", str(TOP)], creationflags=c.HIDE); here = [p.relative_to(TOP).as_posix() for p in c.files(TOP)]
    check("nor in a clone, and a new file is", here == [".gitignore", "src/a.py"], here)

# ---- what two files have to say alike: the project as it is, with one thing changed that a merge can lose
sys.path.insert(0, str(c.SRC)); import parts
PANEL, SETUP, FRONT = (c.where(x).read_text("utf-8-sig") for x in ("ui/panel.html", "setup.example.toml", "README.md")); CODE = {p.name: p.read_text("utf-8-sig") for p in c.SRC.glob("*.py")}
def without(text, a, b=""):
    assert a in text, f"this test no longer finds {a!r}"; return text.replace(a, b, 1)
nav = c.re.search(r'<button[^>]*data-page="memory".*?</button>', PANEL, c.re.S)[0]
for what, rows, says in (
        ("a page without its button at the side", lambda: c.pages(without(PANEL, nav)), "no button at the side opens the page memory"), ("a button whose page was lost", lambda: c.pages(without(PANEL, "\nmemory(){", "\nold_memory(){")), "V has no memory()"),
        ("a button that opens the wrong page", lambda: c.pages(without(PANEL, "'memory','usage'", "'usage'")), "go() does not know it"),
        ("a part of the settings that is made and not shown", lambda: c.pages(PANEL + "\nout.lost=group('x')"), "the part lost of the settings is made and never shown"), ("one that is shown and not made", lambda: c.pages(PANEL + "\nP.lost"), "shown and never made"),
        ("a list at the side that is gone", lambda: c.pages("<p>x</p>"), "has no list of pages"), ("a button that nobody listens to", lambda: c.switches(PANEL + "\nsend({t:'lost thing'})", CODE), "sends 'lost thing'"),
        ("a switch that is not kept", lambda: c.switches(PANEL + "\nsend({t:'set',lost:1})", CODE), "a switch 'lost'"),
        ("a setting that the example does not show", lambda: c.settings(SETUP + "\n", CODE, type("P", (), dict(vars(parts), FIELDS=dict(parts.FIELDS, brain=dict(parts.FIELDS["brain"], lost=str))))), "does not show lost, which can be set in [brain]"),
        ("one that nothing reads", lambda: c.settings(SETUP, CODE, type("P", (), dict(vars(parts), FIELDS=dict(parts.FIELDS, brain=dict(parts.FIELDS["brain"], unheard=str))))), "nothing in the code reads unheard"),
        ("one that the example shows and nobody takes", lambda: c.settings(without(SETUP, "[brain]", "[brain]\n# lost = 1"), CODE, parts), "shows lost in [brain]"),
        ("one that the code reads and nobody can set", lambda: c.settings(SETUP, dict(CODE, x="setup['brain'].get('lost')"), parts), "the code reads lost in [brain]"),
        ("a sentence on the front page that no test says", lambda: c.sentences(FRONT + '\n', ["nothing"]), "tells people to say")):
    got = rows(); check(f"found: {what}", any(says in x for _, x in got), got)
got = c.whole(); check("and the project as it is has none of them", not got, got)

# ---- the parts that the program loads
fine = "class Mine:\n    DO, PROMPT = {'x'}, ''\n    def serve(self, step, window): pass\n    def quick(self, text, window=None): pass\n    def told(self, *step): pass\n"
put("src/host.py", "ADDONS = dict(mine='Mine')\nADDONS['mine'] = 'Mine'\n"); put("src/door.py", (c.SRC / "door.py").read_text("utf-8"))
for what, more, says in [("a good one", "    def stop(self): self.all = 1\n    close = stop\n", ""), ("a lock under the name busy", "    def __init__(self, h):\n        self.busy = 1\n", "self.busy is a value"), ("a value for all of them", "    stop = None\n", "stop is a value"),
                         ("a function of its own under that name", "    def heard(self, who, text, start): pass\n", "heard() has to take 1"), ("one that asks for more", "    def around(self, *, now): pass\n", "around() has to take 0")]:
    put("src/mine.py", fine + more); got = c.loaded(TOP / "src"); check(f"a part: {what}", [says in x for *_, x in got] == [True] * bool(says), got)
for how, asks in (("import half", "half.Half"), ("from half import Half", "Half")):
    put("src/half.py", "class Half:\n    def __init__(self, h):\n        self.own, self.doing = 1, ''\n"); put("src/mine.py", how + "\n" + fine.replace("class Mine:", f"class Mine({asks}):")); got = c.loaded(TOP / "src")
    check(f"a part whose other half is in a file of its own ({how}): that is read as well", [(p.name, "self.doing is a value" in x) for p, _, x in got] == [("half.py", True)], got)
put("src/mine.py", fine.replace("told", "said")); got = c.loaded(TOP / "src"); check("a part: something is missing", [x for *_, x in got] == ["Mine has no told"], got)
put("src/mine.py", "x = 1\n"); got = c.loaded(TOP / "src"); check("a part: not the class that is loaded", len(got) == 1 and "no class Mine" in got[0][2], got); c.shutil.rmtree(TOP / "src")

check("the list says which practice windows need PowerShell 7", all("pwsh" in c.ELSEWHERE[n] for n in ("drops", "proof", "controls", "longday", "reader", "yourown", "real")) and "pwsh" not in c.ELSEWHERE["carry"])

# ---- one list for several machines
def whole_list(some, of): return sorted(t for n in range(1, of + 1) for t in c.share(some, n, of)) == sorted(some)
later = [*c.TESTS, "zz_test.py", "zz_test.py more", "aa_test.py", c.TESTS[0], *(f"new{n}_test.py" for n in range(40))]          # what somebody adds one day, and one that is there twice
check("every test is in exactly one share, however many there are", all(whole_list(x, of) for x in (c.TESTS, later, c.TESTS[:2], []) for of in range(1, 9)))
check("each machine comes to the same shares, in whatever order the list is", all(c.share(later, n, 3) == c.share(later[::-1], n, 3) for n in (1, 2, 3)))
load = [sum(c.SECONDS.get(t, 9) for t in c.share(c.TESTS, n, 3)) + 120 * (n == 1) for n in (1, 2, 3)]; check("and they take about as long as each other", max(load) - min(load) < 4 * 60, load)
order = [c.SECONDS.get(t, 9) for t in c.longest(c.TESTS)]; check("without a share all of them run, the longest first", sorted(c.longest(c.TESTS)) == sorted(c.TESTS) and order == sorted(order, reverse=True), order)
WORKS = c.TOP / ".github/workflows/tests.yml"
if WORKS.is_file():
    text = WORKS.read_text("utf-8"); line = c.re.search(r"^ +share: \[(.*)\]", text, c.re.M); shares = c.re.findall(r"'(\d+)/(\d+)'", line[1]) if line else []; of = len(shares)
    check("GitHub runs everything on every Python: in one piece, or in all the shares there are", "exclude:" not in text and ("python lab/check.py share=${{ matrix.share }}\n" in text and shares == [(str(n), str(of)) for n in range(1, of + 1)] if line else "run: python lab/check.py\n" in text), shares)
    jobs = lambda text: dict(c.re.findall(r"(?ms)^  (\w+):[^\n]*\n(.*?)(?=^  \w|\Z)", text.split("\njobs:\n")[1])); these, bench = jobs(text), jobs(WORKS.with_name("bench.yml").read_text("utf-8"))
    check("and where it is shared out, the last job fails unless all of them are good", not line or all(x in these["tests"] for x in ("needs: [changed, shares, files]", "if: always()", 'else test "${{ needs.shares.result }}" = success; fi')))
    check("  or left out for a reason, with the files read instead", all(x in these["tests"] for x in ("ELSEWHERE: ${{ needs.changed.outputs.elsewhere }}", 'if [ "$ELSEWHERE" = yes ]; then test "$CAME" = "changed success, shares skipped, files success"\n')) and all(f"- run: {x}" in these["files"] for x in ("python lab/check.py quick\n", "python lab/elsewhere.py lab/docs_test.py ")))
    unless, only = "    needs: changed\n    if: ${{ !cancelled() && needs.changed.outputs.elsewhere != 'yes' }}\n", "    needs: changed\n    if: ${{ !cancelled() && needs.changed.outputs.elsewhere == 'yes' }}\n"
    check("only a plain yes leaves Windows out: an error, no answer and a push run everything", unless in these["shares"] and unless in bench["controls"] and only in these["files"] and all("if: github.event_name == 'pull_request' " in x["changed"] for x in (these, bench)))
    look = textwrap.dedent(these["changed"].split("        run: |\n")[1]); check("both workflows ask in the same words", these["changed"] == bench["changed"], (these["changed"], bench["changed"]))
    if c.shutil.which("git"):
        own = JS / "asks"; own.mkdir(); (own / "look.py").write_text(look, "utf-8")
        def git(*a, **k): return subprocess.run(["git", "-C", str(own / "repo"), "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "core.autocrlf=false", "-c", "core.protectNTFS=false", *a], capture_output=True, encoding="utf-8", check=True, creationflags=c.HIDE, **k).stdout.strip()
        subprocess.run(["git", "init", "-q", str(own / "repo")], check=True, creationflags=c.HIDE); blob = git("hash-object", "-w", "--stdin", input="a file\n")
        def commit(names, *parents):          # out of names alone, so that one that Windows cannot have is tried as well
            git("read-tree", "--empty"); git("update-index", "-z", "--index-info", input="".join(f"100644 {blob}\t{n}\0" for n in names)); return git("commit-tree", git("write-tree"), *(x for p in parents for x in ("-p", p)), "-m", "x")
        def asked(new, merge=True, gone=()):
            old = ["src/app.py", "android/Old.kt", "linux/old.py"]; new = [*(x for x in old if x not in gone), *new]; base = commit(old); head = commit(new, base); head = commit(new, base, head) if merge else head; git("update-ref", "--no-deref", "HEAD", head)
            out = own / "out"; out.write_text(""); r = subprocess.run([sys.executable, str(own / "look.py")], cwd=own / "repo", env=dict(c.os.environ, GITHUB_OUTPUT=str(out)), capture_output=True, encoding="utf-8", creationflags=c.HIDE); return out.read_text(), r.returncode
        YES, NO = ("elsewhere=yes\n", 0), ("", 0)
        for what, wants, how in (("only Android", YES, dict(new=["android/core/A.kt"])), ("Android, Linux and Mac at once", YES, dict(new=["android/a.kt", "linux/a.py", "mac/a b.swift"])), ("a file that Android no longer has", YES, dict(new=[], gone=["android/Old.kt"])), ("one that moves from Linux to Android", YES, dict(new=["android/old.py"], gone=["linux/old.py"])),
                                 ("Android and one file of ours", NO, dict(new=["android/a.kt", "src/b.py"])), ("a file of ours that moves to Android", NO, dict(new=["android/app.py"], gone=["src/app.py"])), ("one of Android that moves to us", NO, dict(new=["src/Old.kt"], gone=["android/Old.kt"])), ("a workflow, also that of Android", NO, dict(new=["android/a.kt", ".github/workflows/android.yml"])),
                                 ("nothing at all", NO, dict(new=[])), ("a folder that only sounds like it", NO, dict(new=["androids/a.kt", "Android/a.kt"])), ("the notes of a release", NO, dict(new=["android/a.kt", "CHANGELOG.md"])), ("a script that only Windows can read", NO, dict(new=["android/a.PS1"])),
                                 *((f"a name that Windows cannot have: {x}", NO, dict(new=[x])) for x in ("android/aux.kt", "android/a:b.kt", "android/con/a.kt", "android/a.", "android/a /b.kt", "android/" + "a" * 200)), ("a name over two lines", NO, dict(new=["android/a\nelsewhere=yes"])), ("a commit that is no merge", ("", 1), dict(new=["android/a.kt"], merge=False))):
            got = asked(**how); check(f"what GitHub leaves out: {what}", got == wants, got)
# main() with everything that takes time put aside: what would it read, and what would it run?
kept = {x: getattr(c, x) for x in ("tests", "files", "read", "whole", "loaded", "TOP", "CHROME", "CI", "subprocess")}; ran, looked = [], []
c.tests = lambda picked, tmp, once=False: ran.append(picked) or []; c.files = lambda: looked.append(1) or []; c.read = lambda *a: []; c.whole = lambda: []; c.loaded = lambda src: []; c.TOP = JS; c.subprocess = type("Idle", (), dict(run=lambda *a, **k: None))
def goes(*words):
    ran.clear(); looked.clear()
    with contextlib.redirect_stdout(io.StringIO()): return c.main(list(words)), sorted(ran[0]) if ran else None, len(looked)
every = goes(); got = [goes(f"share={n}/3") for n in (1, 2, 3)]
check("the three shares together run what one run does, and only the first reads", [x[0] for x in got] == [0] * 3 and sorted(sum((x[1] for x in got), [])) == every[1] and [x[2] for x in (every, *got)] == [1, 1, 0, 0], (every, got))
c.CHROME = not c.CHROME; other = [goes(f"share={n}/3")[1] for n in (1, 2, 3)]; c.CHROME = not c.CHROME
check("a machine without a Chrome does not move the others about", all({x for x in set(a) ^ set(b[1]) if not x.startswith("barmic_test.py")} <= {"sheet_test.py startup"} for a, b in zip(other, got)), other)
got = [goes(*x) for x in (["share=4/3"], ["share=0/3"], ["share=2"], ["share=1/3", "rules"], ["share=1/3", "quick"], ["share=1/3", "share=2/3"])]; check("a share that makes no sense runs nothing and is no success", got == [(2, None, 0)] * 6, got)
for x, y in kept.items(): setattr(c, x, y)

# ---- running
c.LAB = c.TOP = TOP
once = "import os, sys\nfrom pathlib import Path\np = Path(__file__).with_suffix('.ran'); n = p.read_text() if p.exists() else ''; p.write_text(n + 'x')\n"
order, original_run, original_pool = [], c.run, c.ThreadPoolExecutor
class DeferredPool:
    """Pending work runs only when observed. Submitting a job is not completing it."""
    def __init__(self, *args): pass
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def submit(self, f, test):
        from types import SimpleNamespace
        pending = [test]
        def finish():
            if pending: f(pending.pop())
            return True
        return SimpleNamespace(result=finish, done=finish)
def record(test, tmp):
    order.append(test)
    return 0, 0, ""
try:
    c.run = record
    for pool in (original_pool, DeferredPool):
        order.clear()
        c.ThreadPoolExecutor = pool
        with contextlib.redirect_stdout(io.StringIO()):
            out = c.tests(["ordinary_test.py", "addon_together_test.py", "devaddons_test.py"], TOP, once=True)
        check("both cold loads finish before the ordinary pool", not out and order == ["addon_together_test.py", "devaddons_test.py", "ordinary_test.py"], order)
finally:
    c.run = original_run
    c.ThreadPoolExecutor = original_pool
put("good_test.py", "print('1/1')\n"); put("wrong_test.py", "print('FAIL it adds up')\nraise SystemExit(1)\n"); put("busy_test.py", once + "print('' if n else 'FAIL in time')\nsys.exit(not n)\n"); put("rules.py", once + "print('FAIL a yes')\nsys.exit(1)\n")
put("own_test.py", "import os, tempfile\nassert os.environ['TEMP'] in tempfile.mkdtemp() and 'none.toml' in os.environ['TERPPILOT_SETUP'] and os.environ['TERPPILOT_LAB']\n")
with contextlib.redirect_stdout(io.StringIO()) as told: out = c.tests(["good_test.py", "wrong_test.py", "busy_test.py", "rules.py", "own_test.py"], TOP)
check("a real mistake fails, a busy moment does not", sorted(out) == ["rules.py", "wrong_test.py"], out)
check("both are told, with what went wrong", all(x in told.getvalue() for x in ("exit 1, twice\n      FAIL it adds up", "at the second try. The first said:\n      FAIL in time")), told.getvalue())
check("the rules about a yes get no second try, others get one", ((TOP / "rules.ran").read_text(), (TOP / "busy_test.ran").read_text()) == ("x", "xx"))
put("stuck_test.py", "import subprocess, sys, time\nprint('begun', flush=True)\nsubprocess.run([sys.executable, '-c', 'import time; time.sleep(60)'])\n"); t = time.time(); code, _, text = c.run("stuck_test.py", TOP, 3)
check("one that hangs is ended, with what it started", "not done" in str(code) and time.time() - t < 15 and "begun" in text, (code, text, time.time() - t))
put("stuck_test.py", "import time\ntime.sleep(60)\n"); threading.Timer(2, _thread.interrupt_main).start(); t = time.time()
with contextlib.redirect_stdout(io.StringIO()):
    try: c.tests(["stuck_test.py"] * 6, TOP); seen = "ran on"
    except KeyboardInterrupt: seen = "stopped"
check("Ctrl+C ends all of it at once", seen == "stopped" and time.time() - t < 15 and not c.GOING, (seen, time.time() - t, c.GOING))
unlisted = [x for x in c.TESTS if not (Path(__file__).parent / x.split()[0]).is_file()]; check("every test on the list is there", not unlisted, unlisted)
[c.shutil.rmtree(x, ignore_errors=True) for x in (TOP, JS)]
print(f"{good}/{good + bad}"); sys.exit(bool(bad))
