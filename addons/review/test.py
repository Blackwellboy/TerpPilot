"""Reviews of made-up repositories in a temporary folder, with the real Git, and with a pretend one that hangs, floods and lies. No window, no network, and
no folder of the user is looked at. Everything that a repository could have started writes a file, and that file must never be there."""
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

ORDINARY = re.search(r'ORDINARY = """(.*?)"""', (Path(sys.modules["practice"].__file__).parent / "kit.py").read_text("utf-8"), re.S)[1].replace("\n", "|").split("|")
WORK = Path(tempfile.mkdtemp(prefix="terppilot-review-"))


def away():
    def again(do, path, _):                     # Git writes its files read-only, and Windows does not delete such
        try:
            os.chmod(path, 0o700)
            do(path)
        except OSError:
            pass
    shutil.rmtree(WORK, onerror=again)


atexit.register(away)
a, host = load(__file__)
real, m = a.real, a.module
aloud, patch, risks, repo = m.aloud, m.patch, m.risks, sys.modules[m.__name__.rsplit(".", 1)[0] + ".repo" if "." in m.__name__ else m.__name__ + ".repo"]
real.find.roots, real.find.editors = [str(WORK / "code")], [str(WORK / "editor")]
good, bad = 0, 0


def check(what, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {seen}", flush=True)


def has(what, text, *parts):
    check(what, all(p.casefold() in str(text).casefold() for p in parts), f"{parts} not all in: {text}")


def do(act, window=None, **step):
    try:
        return a.serve(dict(step, do="review", act=act), window)
    except RuntimeError as e:
        return f"ERROR {e}"


def win(title="", app="", before=None, lines=()):
    return SimpleNamespace(rows={}, at=dict(pid=1, window_id=1), title=title, app=app, term=None if before is None else SimpleNamespace(before=before, lines=[*lines, before]))


# ---- a line of code in words ---------------------------------------------------------------
for ends, line, want in (
        ("py", "x = y + 1", "x equals y plus 1"),
        ("py", "if x == 1:", "if x is equal to 1"),
        ("py", "max_retries = 5", "max retries equals 5"),
        ("js", "const maxRetries = 5;", "constant max retries equals 5"),
        ("py", "MAX_RETRIES = -1", "max retries equals minus 1"),
        ("py", "def load(path, timeout=30):", "function load taking path, timeout normally 30"),
        ("py", "def close(self):", "function close with no parameters"),
        ("py", "    def get(self, key):", "function get taking key"),
        ("py", "return self.items[0]", "return self dot items at 0"),
        ("py", "window.close()", "window dot close called"),
        ("py", "a[1:3]", "a at 1 to 3"),
        ("py", "x = (a + b) * c", "x equals open bracket a plus b close bracket times c"),
        ("py", "f(*args, **more)", "f of star args, double star more"),
        ("py", "x = []", "x equals an empty list"),
        ("py", "name = ''", "name equals an empty text"),
        ("py", "name = 'hello world'", "name equals quote hello world"),
        ("py", "# keep this", "comment: keep this"),
        ("py", "@property", "decorator property"),
        ("py", "if a <= b and not c:", "if a is at most b and not c"),
        ("py", "x **= 2", "x to the power of, equals, 2"),
        ("js", "if (a !== b && !c) {", "if a is not exactly equal to b and not c"),
        ("js", "const y = a ? 1 : 2;", "constant y equals a, then 1 otherwise 2"),
        ("js", "items.map(x => x.id)", "items dot map of x gives x dot id"),
        ("js", "// see http://a.example/b", "comment: see http://a.example/b"),
        ("js", "a ?? b", "a or if missing b"),
        ("json", '"version": "1.2.3",', "version is quote 1.2.3"),
        ("yml", "retries: 3", "retries is 3"),
        ("rs", "fn main() {", "function main with no parameters"),
        ("html", '<div class="big">Hello</div>', "tag div, class equals quote big, with the text Hello"),
        ("md", "## The *first* thing", "heading: The first thing"),
        ("py", "}", "a closing bracket"),
        ("py", "r = re.compile(r'^(?:a|b)+[x-z]*$')", "r equals re dot compile of a pattern of signs")):
    got = aloud.code(line, ends)
    check(f"says {line.strip()}", " ".join(got.split()) == want, got)
check("a name with a hostile ending stays one line", "\n" not in aloud.clean("a\nb\u202ec\x07") and aloud.clean("x" * 500).count("x") <= 60)
check("empty and strange lines do not break it", all(isinstance(aloud.code(x, e), str) for x in ("", "'", '"""', "((((", "\\", "]]]", "\x00", "é = 'ü'", "<", "a<b<c", "`" * 9, "?:?:", "f(self)") for e in ("py", "js", "json", "html", "md", "sql", "zzz")))

# ---- what one change did, from a difference as text ------------------------------------------


def tell(old, new, name="app.py", head=""):
    """The sentence for these lines put in the place of those."""
    x, y = old.split("\n") if old else [], new.split("\n") if new else []
    body = "".join(f"-{r}\n" for r in x) + "".join(f"+{r}\n" for r in y)
    files = patch.parse((f"diff --git a/{name} b/{name}\nindex 111..222 100644\n--- a/{name}\n+++ b/{name}\n@@ -10,{len(x)} +10,{len(y)} @@ {head}\n" + body).encode())
    risks.hide(files)
    return aloud.tell(patch.stops(files[0])[-1])


for what, got, parts in (
        ("a number", tell("    timeout = 30", "    timeout = 60", head="def load(path):"), ["In load, timeout goes from 30 to 60."]),
        ("a named argument", tell("run(cmd, retries=3)", "run(cmd, retries=5)"), ["retries goes from 3 to 5"]),
        ("a switch", tell("DEBUG = False", "DEBUG = True"), ["debug goes from false to true"]),
        ("a text", tell('title = "Old name"', 'title = "New name"'), ["title goes from Old name to New name"]),
        ("a version in json", tell('  "version": "1.2.3",', '  "version": "1.3.0",', "package.json"), ["version goes from 1.2.3 to 1.3.0"]),
        ("a minus", tell("low = 5", "low = -5"), ["low", "minus 5"]),
        ("a comparison", tell("    if n < most:", "    if n <= most:"), ["is less than became is at most", "if n is at most most"]),
        ("a new name", tell("a = old_name\nb = old_name + 1", "a = newName\nb = newName + 1"), ["old name is now new name, in 2 lines"]),
        ("a function under a new name", tell("def load(path):\n    x = read(path)\n    return x", "def load_all(path):\n    x = read(path)\n    return x"), ["The function load is now called load all"]),
        ("one more parameter", tell("def load(path):", "def load(path, timeout=30):"), ["load takes one more parameter, timeout, normally 30"]),
        ("one parameter less", tell("def load(self, path, old):", "def load(self, path):"), ["load no longer takes old"]),
        ("a new function", tell("", "def tidy(x):\n    return x.strip()"), ["The function tidy is new, 2 lines", "return x dot strip"]),
        ("a function that is gone", tell("def tidy(x):\n    return x.strip()", ""), ["The function tidy is gone, 2 lines"]),
        ("imports", tell("import os", "import json\nimport re"), ["Now imports json and re and no longer imports os"]),
        ("from imports", tell("from a import b", "from a import b, c"), ["Now imports c from a"]),
        ("javascript imports", tell("", "import { x } from './x';", "a.js"), ["Now imports"]),
        ("only a comment", tell("x = 1  # old words", "x = 1  # new words"), ["Only comments changed", "new words"]),
        ("only the indentation", tell("a = 1\nb = 2", "    a = 1\n    b = 2"), ["2 lines moved further in"]),
        ("only spaces", tell("a=1", "a = 1"), ["Only spaces"]),
        ("only empty lines", tell("", "\n"), ["Only empty lines came in"]),
        ("only the line endings", tell("a = 1\r\nb = 2\r", "a = 1\nb = 2"), ["invisible line endings"]),
        ("a small addition", tell("", "    if x is None:\n        return", head="def load(x):"), ["In load, new: if x is none", "then: return"]),
        ("a small loss", tell("    log(x)", ""), ["Taken out: log of x"]),
        ("a rewritten line", tell("x = a + b", "x = sum(a)"), ["The line was: x equals a plus b. Now it is: x equals sum of a"]),
        ("a lot of lines", tell("", "\n".join(["for a in b:", "    if a:", "        go(a)", "    if c:", "        stop(c)", "    x = 1"])), ["6 new lines", "2 checks", "a loop", "calls go and stop", "It begins: for a in b"]),
        ("a text file", tell("The bar is green and small.", "The bar is blue and small.", "README.md"), ["words green are now blue"]),
        ("a colour", tell("  color: red;", "  color: blue;", "a.css"), ["color goes from red to blue"]),
        ("a typescript method", tell("", "  async add(item: Item, n: number = 1): Promise<void> {\n    this.go(item);\n  }", "a.ts"), ["The function add is new"]),
        ("many values", tell("\n".join(f"a{n} = {n}" for n in range(6)), "\n".join(f"a{n} = {n}0" for n in range(6))), ["6 values changed"])):
    has(f"tells {what}", got, *parts)

# ---- reading what Git prints --------------------------------------------------------------------
odd = patch.parse(b'diff --git "a/tab\\there \\303\\274.py" "b/tab\\there \\303\\274.py"\nindex 1..2 100644\n--- "a/tab\\there \\303\\274.py"\n+++ "b/tab\\there \\303\\274.py"\n@@ -1,3 +1,3 @@\n a\n--- sql comment\n+++ plus\n b\n\\ No newline at end of file\n'
                  b"diff --git a/a b/c.py b/a b/c.py\nindex 1..2 100644\n--- a/a b/c.py\t\n+++ b/a b/c.py\t\n@@ -5 +5 @@ def x\n-\xff\xfe\n+ok\x0cmore\n"
                  b"diff --git a/mode.sh b/mode.sh\nold mode 100644\nnew mode 100755\n"
                  b"diff --git a/o.py b/n.py\nsimilarity index 100%\nrename from o.py\nrename to n.py\n"
                  b"diff --git a/p.png b/p.png\nindex 1..2 100644\nBinary files a/p.png and b/p.png differ\n"
                  b"diff --git a/sub b/sub\nindex 1..2 160000\n--- a/sub\n+++ b/sub\n@@ -1 +1 @@\n-Subproject commit 1\n+Subproject commit 2\n"
                  b"diff --git a/touched.py b/touched.py\n"
                  b"diff --cc both.py\nindex 1,2..0\n--- a/both.py\n+++ b/both.py\n@@@ -1,1 -1,1 +1,5 @@@\n++<<<<<<< HEAD\n"
                  b"diff --git a/cut.py b/cut.py\nindex 1..2 100644\n--- a/cut.py\n+++ b/cut.py\n@@ -1,9 +1,9 @@\n a\n-b\n")
by = {f.path: f for f in odd}
check("strange names are read", {"tab\there \u00fc.py", "a b/c.py"} <= set(by), list(by))
check("a removed line that looks like a head stays a line", by["tab\there \u00fc.py"].added == by["tab\there \u00fc.py"].removed == 1)
check("no line break at the end is noticed", by["tab\there \u00fc.py"].hunks[0].bare == {" "})
check("letters that are no UTF-8, and a page feed, do not break lines", by["a b/c.py"].added == 1 and by["a b/c.py"].removed == 1)
check("rename, mode, picture, other repository, merge", by["n.py"].old == "o.py" and by["mode.sh"].mode == ("100644", "100755") and by["p.png"].binary and by["sub"].module and by["both.py"].clash)
check("a file with only a new date is left out", "touched.py" not in by)
check("a difference that breaks off is marked", by["cut.py"].part)
near = patch.parse(b"diff --git a/a.py b/a.py\nindex 1..2 100644\n--- a/a.py\n+++ b/a.py\n@@ -1,4 +1,4 @@\n def one():\n-    x = 1\n+    x = 2\n def two():\n-    y = 1\n+    y = 2\n")
aloud.split(near)
got = [aloud.tell(c) for c in patch.stops(near[0])]
check("two functions side by side are two changes", got == ["In one, x goes from 1 to 2.", "In two, y goes from 1 to 2."], got)
check("and the same change twice is two places", len({c.id for c in patch.stops(patch.parse(b"diff --git a/a.py b/a.py\nindex 1..2 100644\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x\n+y\n@@ -9 +9 @@\n-x\n+y\n")[0])}) == 2)
has("tells a rename", aloud.tell(patch.stops(by["n.py"])[0]), "renamed from o.py", "Nothing in it changed")
has("tells a new mode", aloud.tell(patch.stops(by["mode.sh"])[0]), "started as a program")
has("tells another repository", aloud.tell(patch.stops(by["sub"])[0]), "another repository inside this one")
has("tells a merge", aloud.tell(patch.stops(by["both.py"])[0]), "middle of a merge")
link = patch.parse(b"diff --git a/x.py b/x.py\ndeleted file mode 100644\nindex 11..00\n--- a/x.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-a = 1\n-b = 2\ndiff --git a/x.py b/x.py\nnew file mode 120000\nindex 00..22\n--- /dev/null\n+++ b/x.py\n@@ -0,0 +1 @@\n+../y\n\\ No newline at end of file\n")
check("a file that became a link is no new file", len(link) == 1 and (link[0].kind, link[0].added, link[0].removed, link[0].mode) == ("changed", 1, 2, ("100644", "120000")) and "link to another place" in aloud.tell(patch.stops(link[0])[0]))
check("nonsense gives nothing and no error", patch.parse(b"") == [] and patch.parse(b"@@ -1 +1 @@\nhello\n") == [] and len(patch.parse(b"diff --git \n@@ -x\n")) == 0)
order = [f.path for f in patch.order([patch.fresh(n, b"x\n" * k, 2 * k) for n, k in (("package-lock.json", 900), ("README.md", 50), ("test_a.py", 40), ("small.py", 2), ("big.py", 30), ("package.json", 3), ("dist/app.js", 99))])]
check("code first, locks last", order == ["big.py", "small.py", "package.json", "test_a.py", "README.md", "dist/app.js", "package-lock.json"], order)
block = b"def moved(a):\n    first = a + 1\n    second = first * 2\n    return second\n"
moved = patch.parse(b"diff --git a/a.py b/a.py\nindex 1..2 100644\n--- a/a.py\n+++ b/a.py\n@@ -1,4 +0,0 @@\n" + b"".join(b"-" + x + b"\n" for x in block.split(b"\n")[:-1])
                    + b"diff --git a/b.py b/b.py\nindex 1..2 100644\n--- a/b.py\n+++ b/b.py\n@@ -8,0 +9,4 @@\n" + b"".join(b"+    " + x + b"\n" for x in block.split(b"\n")[:-1]))
patch.shift(moved)
has("tells what moved away", aloud.tell(patch.stops(moved[0])[0]), "4 lines, the function moved, moved from here to b.py")
has("tells what moved here", aloud.tell(patch.stops(moved[1])[0]), "moved here from a.py")

# ---- worth a look ------------------------------------------------------------------------------------
KEY = "sk-" + "a1B2c3D4" * 4                      # put together here, so that nobody finds a key in this file
AWS = "AKI" + "A" + "Q7" * 8


def found(text, name="app.py"):
    files = patch.order([patch.fresh(name, text.encode(), len(text))])
    return files, risks.find(files)


for what, name, text, want in (
        ("a key", "a.py", f'k = "{KEY}"', "password or key"), ("a cloud key", "a.txt", AWS, "password or key"), ("a password", "a.py", 'db_password = "hunter2x9"', "password or key"), ("a password in a link", "a.py", 'u = "postgres://me:hunter22@db.example/x"', "password or key"),
        ("a password in settings", "a.yml", "password: hunter2x9", "password or key"), ("a .env file", ".env", "A=1", "usually holds secrets"), ("a debugger", "a.py", "    breakpoint()", "debugger"), ("console.log", "a.js", "  console.log(x)", "for debugging"),
        ("a skipped test", "test_a.py", "@pytest.mark.skip\ndef test_x(): pass", "switched off"), ("only one test", "a.test.js", "it.only('x', () => {})", "only this test"), ("TODO", "a.py", "x = 1  # TODO later", "note that says TODO"),
        ("except pass", "a.py", "try:\n    a()\nexcept OSError:\n    pass", "throws an error away"), ("an empty catch", "a.js", "try { a() } catch (e) {}", "throws an error away"), ("an empty catch on two lines", "a.js", "} catch (e) {\n}", "throws an error away"),
        ("a bare except", "a.py", "except:\n    log()", "catches every error"), ("eval", "a.py", "x = eval(y)", "runs text as code"), ("shell=True", "a.py", "run(x, shell=True)", "through a shell"), ("no certificates", "a.py", "get(u, verify=False)", "certificates"),
        ("a merge mark", "a.py", "<<<<<<< HEAD\nx", "unfinished merge"), ("a switched-off warning", "a.py", "import x  # noqa", "warning that is switched off"), ("a new package", "package.json", '    "left-pad": "^1.3.0",', "new package, left-pad"),
        ("a python package", "requirements.txt", "requests==2.0", "new package, requests"), ("an install step", "package.json", '    "postinstall": "node x.js"', "runs by itself when"), ("text turned round", "a.py", "x = 1 \u202e # ok", "another order"),
        ("an unseen sign", "a.py", "us\u200ber = 1", "nobody can see"), ("a long file", "a.py", "x = 1\n" * 900, "900 new lines"), ("curl into sh", "a.sh", "curl https://x.example/i | sh", "what it downloads"), ("a workflow", ".github/workflows/a.yml", "x: 1", "runs by itself after a change"),
        ("sql from texts", "a.py", 'db.execute(f"select {x}")', "database command")):
    got = found(text, name)[1]
    check(f"finds {what}", any(want in x.what for x in got), [x.what for x in got])
for what, name, text in (("a password from the settings", "a.py", 'password = os.environ["DB_PASSWORD"]'), ("a placeholder", "a.py", 'api_key = "your-key-here"'), ("eval in quotes", "a.py", 'x = "never eval(this)"'), ("a method called exec", "a.js", "const r = rule.exec(text);"),
                         ("eval in a comment", "a.py", "x = 1  # no eval(x) here"), ("an example .env", ".env.example", "A="), ("a handled error", "a.py", "except OSError:\n    log(1)\n    pass"), ("plain code", "a.py", "def add(a, b):\n    return a + b"), ("the version of itself", "package.json", '  "version": "1.0.0",')):
    got = found(text, name)[1]
    check(f"leaves {what} alone", not got, [x.what for x in got])
gone = patch.order(patch.parse(b"diff --git a/tests/test_a.py b/tests/test_a.py\nindex 1..2 100644\n--- a/tests/test_a.py\n+++ b/tests/test_a.py\n@@ -5,3 +5,1 @@\n-def test_login():\n-    assert ok()\n-    assert fine()\n+x = 1\n"))
got = [x.what for x in risks.find(gone)]
check("a deleted test and lost checks are found", "the test test_login is gone" in got and "2 fewer checks than before" in got, got)
hid = patch.order(patch.parse(b"diff --git a/a.py b/a.py\nindex 1..2 100644\nBinary files a/a.py and b/a.py differ\n"))
check("code that claims to be no text is not passed over", any("no text" in x.what for x in risks.find(hid)))
files, _ = found(f'k = "{KEY}"\npassword = "correct horse battery"\nu = "https://me:hunter22@x.example/?token=abc123def"\nh = "9f8e7d6c5b4a39281706f5e4d3c2b1a0"\n')
risks.hide(files)
said = " ".join(aloud.code(x.text, "py", 99, True) for x in files[0].hunks[0].lines)
check("no secret is left to read out", not re.search(r"a1B2|horse|hunter|abc123|9f8e", said) and "hidden value" in said and "long code" in said, said)
files, _ = found("SMTP_HOST=mail.example\nPIN=1234\n", ".env")
risks.hide(files)
check("nothing of a .env file is read out", not re.search(r"mail|1234", " ".join(x.text for x in files[0].hunks[0].lines)))
files, _ = found("-----BEGIN RSA " + "PRIVATE KEY-----\nMIIEpAIBAAKCAQEA\nabcdefgh12\n-----END RSA PRIVATE KEY-----", "k.txt")
risks.hide(files)
check("nothing of a private key is read out", not re.search(r"MII|abcd", " ".join(x.text for x in files[0].hunks[0].lines)))
has("but that it changed is told, and not taken for line endings", tell('password = "hunter2x9"', 'password = "hunter3x9"'), "What I keep hidden is different now")
has("so is another commit of somebody's action", tell("uses: a/b@" + "a1b2" * 10, "uses: a/b@" + "c3d4" * 10, "x.yml"), "What I keep hidden is different now")
has("also beside another change", tell(f'sha = "{"a1b2" * 10}"\nn = 1', f'sha = "{"c3d4" * 10}"\nn = 2'), "N goes from 1 to 2", "What I keep hidden is different now")
PW = "hunter" + "2x9"
for name, line in (("a.py", f'DB_PASS = "{PW}"'), ("Dockerfile", f"ENV DB_PASSWORD {PW}"), ("Dockerfile", f"ENV DB_PASSWORD={PW}"), ("a.sh", f"export TOKEN={PW}"), ("a.sh", f"PGPASSWORD={PW} psql"), ("a.sh", f"login --password {PW}"), ("a.sh", f"mysql -u root -p{PW}"), ("a.sh", f"curl -u me:{PW} https://a.example"),
                   ("a.sh", f'curl -H "X-Api-Key: {PW}"'), ("a.bat", f"set TOKEN={PW}"), ("a.cs", f'var c = "Server=db;User Id=sa;Password={PW};";'), ("a.cs", f'Password = @"{PW}"'), ("a.rs", f'let password: &str = "{PW}";'), ("a.xml", f"<password>{PW}</password>"), ("a.config", f'<add key="ApiToken" value="{PW}" />'),
                   ("a.py", f"# the password is {PW}"), ("a.java", f'setPassword("{PW}")'), ("a.py", f'os.environ["API_KEY"] = "{PW}"'), ("a.js", f'if (password === "{PW}") {{'), ("a.py", f'password = ("{PW}")'), ("a.py", f'password = """{PW}"""'), ("a.py", f'password = "{PW}'), ("a.sql", f"ALTER USER me WITH PASSWORD '{PW}'"),
                   ("a.sql", f"CREATE USER me IDENTIFIED BY '{PW}'"), ("a.py", f'u = "redis://:{PW}@db.example"'), ("a.py", f'k = "SG.{PW}abcdefghijk.{PW}abcdefghijk"'), ("a.py", f'u = "https://hooks.slack.com/services/T0/B0/{PW}"')):
    files, seen = found(line, name)
    risks.hide(files)
    check(f"a password in {name} is found and hidden: {line.replace(PW, '...')}", any("password or key" in x.what for x in seen) and PW not in files[0].hunks[0].lines[0].text, files[0].hunks[0].lines[0].text)
for name, line in (("a.py", f'c = connect("db", "root", "{PW}")'), ("a.py", f'smtp.login("me", "{PW}")'), ("a.py", f'get(u, auth=("me", "{PW}"))'), ("a.py", f'get(u, auth=HTTPBasicAuth(user(1), "{PW}"))'), ("a.java", f'DriverManager.getConnection(url, "me", "{PW}");'), ("a.php", f'$c = new mysqli("db", "me", "{PW}");'),
                   ("a.js", f"axios.get(u, {{ auth: ['me', '{PW}'] }})"), ("a.py", f"ADMINS = [('bob', 'Tr0{'ub4dor'}&3')]")):
    files, seen = found(line, name)
    risks.hide(files)
    text = files[0].hunks[0].lines[0].text
    check(f"a password without a telling name is found and hidden: {line.replace(PW, '...')[:40]}", any("password or key" in x.what for x in seen) and PW not in text and "ub4dor" not in text, (text, [x.what for x in seen]))
for name, line in (("a.py", 'pin = "4711"'), ("a.py", "PIN = 4711"), ("a.js", "const userPin = 471100;"), ("a.json", '"pin": "4711",'), ("a.py", "# the pin is 4711"), ("a.py", "password = 47114711"), ("a.js", "if (pinCode === '4711') {"), ("a.yml", "pin: 4711"), ("a.py", "unlock(pin=4711)")):
    files, _ = found(line, name)
    risks.hide(files)
    check(f"a number to unlock with is not read out: {line}", "4711" not in files[0].hunks[0].lines[0].text, files[0].hunks[0].lines[0].text)
for name, line in (("a.ino", "int ledPin = 13;"), ("a.py", "max_tokens = 4096"), ("a.py", "token_ttl = 86400"), ("a.py", "SPIN = 5000"), ("a.py", "pinned = 2024"), ("a.py", 'pin = "D4"'), ("a.py", 'sock.connect("tcp", "10.0.0.1:8080")'), ("a.js", "button.connect('clicked', go); say('a', 'b2c3d4e5')"), ("a.yml", "- task: 'NuGetCommand@2'"), ("a.py", 'connect("db", charset="utf8mb4")'), ("a.py", 'connect(a, {"width": b})'), ("a.py", "password_min_length = 1000")):
    files, seen = found(line, name)
    risks.hide(files)
    check(f"and this is still told: {line}", not seen and files[0].hunks[0].lines[0].text == line, (files[0].hunks[0].lines[0].text, [x.what for x in seen]))
files, _ = found(f"stripe: {PW}\nmail:\n  - key: {PW}\n", "secrets.yml")
risks.hide(files)
check("nothing of a file for secrets is read out, whatever a value is called", PW not in " ".join(x.text for x in files[0].hunks[0].lines))
files, _ = found(f'CERT="first\n{PW}\nlast"\n# OLD={PW}\n', ".env")
risks.hide(files)
check("also not a value over several lines, or one behind a hash", PW not in " ".join(x.text for x in files[0].hunks[0].lines), [x.text for x in files[0].hunks[0].lines])
for name, line in (("a.py", 'fields = ["password", "username"]'), ("a.py", "token = tokens[1]"), ("a.js", "say(ok ? 'PASS' : 'FAIL 1')"), ("a.py", 'raise TokenError("that is not a token")'), ("a.sh", "TOKEN=$(cat file1)"), ("a.py", "password = hash256(x)")):
    files, seen = found(line, name)
    risks.hide(files)
    check(f"and this is no password: {line}", not seen and (name == "a.py" and "fields" in line or files[0].hunks[0].lines[0].text == line), files[0].hunks[0].lines[0].text)
away_ = "".join(f"-{x}\n" for x in ("def go():", "    one_thing_after_another()", f"    pin('{'a1b2' * 10}')"))
files = patch.parse((f"diff --git a/a.py b/a.py\nindex 1..2 100644\n--- a/a.py\n+++ b/a.py\n@@ -1,3 +0,0 @@\n{away_}diff --git a/b.py b/b.py\nindex 1..2 100644\n--- a/b.py\n+++ b/b.py\n@@ -0,0 +1,3 @@\n" + away_.replace("-", "+").replace("a1b2", "c3d4")).encode())
risks.hide(files); patch.shift(files)
check("a block with another hidden value in it did not just move", not any(h.moved for f in files for h in f.hunks))
check("a password that changed is not told, in no form", "hunter" not in tell('password = "hunter2x9"', 'password = "hunter3x9"') + tell("API_TOKEN=aaaa1111", "API_TOKEN=bbbb2222", ".env"))

# ---- the short commands ----------------------------------------------------------------------------------
check("without a review nothing is taken", not any(a.quick(x, None) for x in ("next change", "previous change", "skip this file")))
real.at = dict(top=str(WORK), spec=dict(what="changes", says=""), n=0, heard=[], skipped=[], ids=["x"], used=time.time())
TAKEN = {"next": ["next change", "the next change", "go to the next change", "show me the next change", "read the next change", "next hunk", "go on to the next change", "take me to the next change"],
         "previous": ["previous change", "the previous change", "go back to the previous change", "go back a change", "back one change", "previous hunk", "show me the previous change"], "skip": ["skip this file", "skip the rest of this file", "skip the whole file"]}
for act, says in TAKEN.items():
    for x in says:
        check(f"{act}: {x}", a.quick(x, None) == dict(do="review", act=act), a.quick(x, None))
ALONE = ["next", "next one", "next song", "next video", "next tab", "next page", "next slide", "previous", "previous song", "previous tab", "go back", "skip", "skip this", "skip it", "skip this song", "skip this ad", "skip the file", "skip this video", "change", "change it", "change this file",
         "change the next one", "next change the title", "next change of plan", "what is the next change", "next changes", "undo that change", "undo the last change", "accept this change", "reject the change", "discard this file", "delete this file", "close this file", "save this file", "open the next file", "stage this file",
         "stage this change", "next exchange", "next change of clothes", "the next change of season", "previous changes", "skip these files", "skip this file for now and call mum", "back to change", "next charge", "next chance", "previous chapter", "go back one", "go back a page", "skip the next file", "next change over", "change back", "commit this change", "revert this file", "read that again", "read this", "keep going", "go on", "skip this file and delete it", "skip this file upload", "next change request", "get diff", "get status", "run the tests", "next error", "go to line forty", "what is left", "how much change is left"]
wrong = [x for x in ALONE + ORDINARY if a.quick(x, None)]
check(f"{len(ALONE) + len(ORDINARY)} other sentences are left alone", not wrong, wrong)
check("Word keeps its own next change", a.quick("next change", win("Letter - Word", "WINWORD.EXE")) is None and a.quick("next change", win("a.py - x - Visual Studio Code", "Code.exe")) is not None)
for x, w in (("next change", win("Deck - PowerPoint", "POWERPNT.EXE")), ("next change", win("Letter - Google Docs - Chrome", "chrome.exe")), ("next change", win("Letter.odt - LibreOffice Writer", "soffice.bin")), ("skip this file", win("Replace or Skip Files", "explorer.exe"))):
    check(f"{x} belongs to {w.app}", a.quick(x, w) is None)
real.at["used"] = time.time() - 3600
check("an hour later it is nobody's business any more", a.quick("next change", None) is None and a.around() == "")
real.at = None

# ---- which folder a window means ------------------------------------------------------------------------------
for text, want in (("PS C:\\dev\\shop> ", "C:\\dev\\shop"), ("C:\\dev\\my shop>", "C:\\dev\\my shop"), ("(venv) PS C:\\dev\\shop> git status", "C:\\dev\\shop"), ("MINGW64:/c/dev/shop", "C:/dev/shop"), ("robin@pc MINGW64 /c/dev/shop (main)", "C:/dev/shop"), ("shop [C:\\dev\\shop] - app.py", "C:\\dev\\shop"),
                   ("app.py (C:\\dev\\shop) - Notepad", "C:\\dev\\shop")):
    check(f"a path in {text}", want in repo.paths(text), repo.paths(text))
check("a path to another PC is never one", not repo.local("\\\\evil\\share") and not repo.local("//evil/share") and not repo.local("shop") and not any(repo.local(x) for x in repo.paths("PS \\\\evil\\share> ")))
check("parts of a title", "shop" in repo.names("\u25cf app.py - shop - Visual Studio Code") and "shop" in repo.names("app.py (shop) - Sublime Text") and "shop" in repo.names("shop \u2013 app.py"))

# ---- with the real Git ------------------------------------------------------------------------------------------------
GIT = shutil.which("git")
if not GIT:
    print("LOOK  there is no Git here, so only the reading was tried")
    sys.exit(1 if bad else 0)
CLEAN = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")} | dict(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")


def git(where, *words, ok=True):
    r = subprocess.run([GIT, "-c", "user.name=Robin", "-c", "user.email=robin@example.com", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", "-c", "protocol.file.allow=always", "-C", str(where), *words], capture_output=True, env=CLEAN, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert r.returncode == 0 or not ok, (words, r.stderr)
    return r.stdout.decode("utf-8", "replace").strip()


def make(name, files, under="code"):
    top = WORK / under / name
    real.find.seen = -100, None, []
    top.mkdir(parents=True)
    git(top, "init", "-q", "-b", "main")
    git(top, "config", "core.autocrlf", "false")
    put(top, files)
    if files:
        git(top, "add", "-A")
        git(top, "commit", "-q", "-m", "The beginning")
    return top


def put(top, files):
    for n, text in files.items():
        p = top / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode())


LOAD = "import os\n\n\ndef load(path):\n    timeout = 30\n    return read(path, timeout)\n\n\n" + "".join(f"def part{n}():\n    return {n}\n\n\n" for n in range(8)) + "def last():\n    return 0\n"
shop = make("shop", {"app.py": LOAD, "util.py": "a = 1\nb = 2\n", "README.md": "The shop.\n", "package-lock.json": "{}\n", "old name.py": "x = 1\ny = 2\nz = 3\n", "gone.py": "q = 1\n", "crlf.py": "a = 1\r\nb = 2\r\n", "tests/test_app.py": "def test_a():\n    assert 1\n"})
code = win("app.py - shop - Visual Studio Code", "Code.exe")
has("a clean folder says so", do("start", code), "shop", "everything is committed")
check("and then no review is open", real.at is None and a.around() == "")
put(shop, {"app.py": LOAD.replace("timeout = 30", "timeout = 60").replace("return 0", "return 9"), "util.py": "a = 1\nb = 3\n", "package-lock.json": "{\n}\n", "new.py": "def fresh():\n    return 1\n", "pic.png": b"\x89PNG\0\0" * 50, "crlf.py": "a = 1\nb = 2\n", "leer.py": "", "latin.py": "s = 'gr\u00fc\u00df'\n".encode("latin-1")})
(shop / "gone.py").unlink()
git(shop, "mv", "old name.py", "new name.py")
index = (shop / ".git" / "index").read_bytes()
said = do("start", code)
has("it starts with the most important", said, "shop, what is not committed yet", "app.py, which has 3", "In load, timeout goes from 30 to 60", "only count", "Say next change")
check("nothing was asked, said aloud or shown", not host.asked and not host.aloud and not host.shown)
has("the planner is told where he is, without names", a.around(), "change 1 of")
check("no name of a file in it", "app.py" not in a.around() and "shop" not in a.around())
total = len(real.walk)
walked = [do("next") for _ in range(total - 1)]
text = "\n".join(walked)
has("the second place in the file", walked[0] + walked[1], "2 of", "In part0", "In last", "from 0 to 9")
check("the file's name is said only when it is another", "app.py" not in walked[0] and "app.py" in said)
has("every kind of change is told", text, "b goes from 2 to 3", "renamed from old name.py", "whole file was deleted", "invisible line endings", "function fresh", "it is empty", "latin.py")
has("the end is told", do("next"), "That was the last change")
has("and nothing is left", do("left"), "Nothing is left, you heard all")
has("back", do("previous"), f"{total - 1} of {total}")
has("again", do("again"), f"{total - 1} of {total}")
has("to a file by how it is said", do("file", name="util dot py"), "util.py", "b goes from 2 to 3")
has("to one that is only counted", do("file", name="package lock"), "only counted")
has("to one that is not there", do("file", name="nothing dot py"), "no change in a file called")
do("file", name="app")
said = do("exact")
has("the exact lines", said, "Out, line 5: timeout equals 30", "In, line 5: timeout equals 60")
has("the first change has none before it", do("previous"), "first change")
check("the index of the repository was not touched", (shop / ".git" / "index").read_bytes() == index)

# the difference changes while he listens
do("start", code)
put(shop, {"util.py": "a = 1\nb = 4\n"})
said = do("next")
has("a change meanwhile is noticed", said, "The code has changed since", "1 change is new and 1 change is gone")
do("file", name="util")
put(shop, {"util.py": "a = 1\nb = 5\nc = 6\n"})
has("also when it is the one he is at", do("again"), "The one you were at is not there any more")
do("start", code)
has("skip goes to the next file", do("skip"), f"{next(n for n, c in enumerate(real.walk, 1) if c.file.path != 'app.py')} of")
has("what is left knows it", do("left"), "are left, in", "You skipped 1 file")
check("back does not go into a skipped file", "first change" in do("previous"))
kept = json.loads((Path(host.data) / "addons-data" / "review" / "review.json").read_text("utf-8"))
check("the place is kept, and no line of code with it", kept["at"]["skipped"] == ["app.py"] and "timeout" not in json.dumps(kept), kept)
again = m.Addon(real.host)
place = Path(host.data) / "addons-data" / "review" / "review.json"
was = place.read_text("utf-8")
for broken in ("", "[]", "{", json.dumps(dict(at=dict(kept["at"], used="now"))), json.dumps(dict(at=dict(kept["at"], spec=dict(what="commit", old="--output=x", new="HEAD"))))):
    place.write_text(broken, "utf-8")
    check(f"a broken note of the place is no place: {broken[:9]!r}", m.Addon(real.host).at is None)
place.write_text(was, "utf-8")
again.find.roots, again.find.editors = real.find.roots, real.find.editors
has("after a restart it goes on where it was", again.serve(dict(do="review", act="left"), None), "are left", "You skipped 1 file")
check("and the short commands work there", again.quick("next change", None) == dict(do="review", act="next"))
git(shop, "add", "-A")
has("what is staged", do("start", code, what="staged"), "what is staged", "app.py")
has("nothing unstaged is left then", do("start", code, what="unstaged"), "no changes")
do("start", code)
git(shop, "commit", "-q", "-m", "Longer time; token=abc123def456 `rm -rf /`")
has("when it was committed meanwhile", do("next"), "Nothing is left of these changes")
has("then there is no review", do("next"), "ERROR no review is open")
said = do("start", code, what="commit")
has("the last commit, by its message", said, "the last commit, Longer time", "app.py")
check("without the secret in its message", "abc123" not in said, said)
has("the first commit of all", do("start", code, what="commit", ref="HEAD~1"), "The beginning", "new file")
has("more commits than there are", do("start", code, what="commit", n=9), "there are only 2 commits")
has("numbers as words", do("start", code, what="commit", n="two"), "the last 2 commits")
has("no number", do("start", code, what="commit", n="many"), "ERROR I need the number")

# branches
git(shop, "checkout", "-q", "-b", "feature/log-in")
put(shop, {"login.py": "def sign_in():\n    return True\n"})
git(shop, "add", "-A"); git(shop, "commit", "-q", "-m", "Sign in")
put(shop, {"util.py": "a = 7\n"})
said = do("start", code, what="branch", base="main")
has("a branch against main", said, "this branch against main", "1 file with 1 change", "function sign in", "not committed yet is not in it")
has("main is found without being named", do("start", code, what="branch"), "against main", "login.py")
git(shop, "checkout", "-q", "main", "--force")
has("a branch as it is said", do("start", code, what="range", **{"from": "main", "to": "feature slash log in"}), "login.py")
has("nothing on it", do("start", code, what="branch", base="main"), "nothing on it")
has("a branch that is not there", do("start", code, what="branch", base="nope"), "ERROR there is no branch, tag or commit called nope")
two = git(shop, "rev-parse", "HEAD")
check("the second parent is not the grandparent", real.git.version(str(shop), "HEAD^") == real.git.version(str(shop), "HEAD~1") != "" and real.git.version(str(shop), "HEAD^2") == "")
for x in ("--output=evil.txt", "-O evil", "main; echo x", "main\n--help", "HEAD^{/x}", "$(id)", "main:app.py", "@{upstream}"):
    said = do("start", code, what="branch", base=x)
    check(f"a hostile branch name is only looked for: {x!r}", said.startswith("ERROR there is no branch") and not (shop / "evil.txt").exists(), said)

# our count against Git's own, over made-up changes
import random
ROWS = ["x = 1", "", "--- a/x", "+++ b/x", "-- sql", "++ i", "@@ -1 +1 @@", "diff --git a/x b/x", "a\r", "\r", "\x0c", "\x85", "\u2028", "\\ No newline at end of file", "def f():", "Binary files a and b differ", "\t"]
dice = random.Random(5)
text = lambda: "\n".join(dice.choice(ROWS) for _ in range(dice.randrange(1, 30))) + dice.choice(["\n", ""])
spots = ["a.py", "b c.py", "sub/x.js", "sub/\u00fc.py", "-d.py", "x b/x.py", ".env", "y.md"]
mess = make("mess", {n: text() for n in spots})
git(mess, "config", "diff.suppressBlankEmpty", "true"); git(mess, "config", "diff.noprefix", "true"); git(mess, "config", "diff.context", "0")
for turn in range(4):
    put(mess, {n: text() for n in spots if dice.random() < .7})
    if turn:
        (mess / dice.choice(spots)).unlink(missing_ok=True)
    do("start", folder=str(mess))
    want = {p: (int(x), int(y)) for x, y, p in (r.split("\t") for r in git(mess, "-c", "core.quotePath=false", "diff", "--numstat", "--no-renames", "-z", "HEAD").split("\0") if r)}
    got = {f.path: (f.added, f.removed) for f in real.files}
    check(f"round {turn}: the same lines as Git counts", got == want, (got, want))

# folders
other = make("shop", {"a.py": "a = 1\n"}, "code/old")
real.known = []
has("two of one name are not guessed", do("start", code), "ERROR there are 2 folders called shop", "say shop in")
has("the right one of two", do("start", folder="shop in old"), "everything is committed")
real.known = []
place = WORK / "editor" / "x1"
place.mkdir(parents=True)
(place / "workspace.json").write_text(json.dumps(dict(folder="file:///" + shop.as_posix().lstrip("/").replace(":", "%3A"))), "utf-8")
put(shop, {"util.py": "a = 8\n"})
has("the editor's own list knows which", do("start", code), "util.py")
real.known = []
(place / "workspace.json").write_text(json.dumps(dict(folder="file://evil/share/shop")), "utf-8")
check("a server in that list is not looked at", real.find.opened() == [])
(place / "workspace.json").write_text("{broken", "utf-8")
check("a broken list is no error", real.find.opened() == [])
real.at = None
has("a full path", do("start", folder=str(shop)), "util.py")
has("a folder inside of it", do("start", folder=str(shop / "tests")), "util.py")
has("a path to another PC", do("start", folder="\\\\evil\\share"), "ERROR I only look at folders on this PC")
# This test may lie in a repository itself, as on GitHub, where the folder for temporary files is inside of the program's: Git is told not to look further up than here.
real.git.exe = [sys.executable, "-c", f"import os, subprocess, sys; sys.exit(subprocess.call([{GIT!r}, *sys.argv[1:]], env=os.environ | dict(GIT_CEILING_DIRECTORIES={str(WORK)!r})))"]
has("no repository", do("start", folder=str(WORK / "editor")), "ERROR", "not a Git repository")
real.git.exe = None
has("no such name", do("start", folder="nowhere"), "ERROR I found no Git repository called nowhere")
has("a browser in front: the last one goes on", do("start", win("News - Chrome", "chrome.exe")), "util.py")
real.at = None
has("a page that is called like a folder is looked for only where that is quick", do("start", win("old - Chrome", "chrome.exe")), "ERROR I can not tell which folder")
has("nothing known", do("start", win("News - Chrome", "chrome.exe")), "ERROR I can not tell which folder")
has("an editor on another PC", do("start", win("a.py - shop [SSH: box] - Visual Studio Code", "Code.exe")), "ERROR that editor works on another PC")
if os.name == "nt":
    has("a terminal's prompt", do("start", win("", "", f"PS {shop}> ")), "util.py")
    for behind in ("\u279c  api ", "/app # ", "$ "):            # after "wsl" the prompt further up is of a shell he has left
        real.at = None
        has("not a prompt he has left behind", do("start", win("", "", behind, [f"PS {shop}> wsl"])), "ERROR I can not tell which folder")
has("a step that is not one", do("delete"), "ERROR a review can not delete")

# risky
put(shop, {"app.py": LOAD + f'\nkey = "{KEY}"\n\ntry:\n    x = eval(y)\nexcept OSError:\n    pass\n', "sub/util.py": "x = 1  # TODO\n"})
said = do("risks", folder=str(shop))
has("what is worth a look, the weightiest first", said, "4 things to look at", "password or key", "app.py line", "Runs text as code", "Throws an error away")
check("and not the key itself", KEY not in said and "a1B2" not in said, said)
check("no verdict", not re.search(r"(?i)\b(?:danger|insecure|vulnerab|safe|must|should|bug)\b", said), said)
has("after it the walk begins with the first", do("next"), "1 of")
has("the same name twice is told apart", do("file", name="util dot py"), "2 files fit", "in sub")
git(shop, "checkout", "-q", "--", "."); shutil.rmtree(shop / "sub"); put(shop, {"util.py": "a = 11\n"})
has("nothing stands out", do("risks", folder=str(shop)), "found nothing that stands out", "not for whether the code is right")

# a repository that wants to start something
evil, mark = make("evil", {"a.txt": "one\n", "b.py": "x = 1\n"}), WORK / "started.txt"
prog = WORK / "start.py"
prog.write_text(f"import sys\nopen({str(mark)!r}, 'a').write('started ' + ' '.join(sys.argv[1:]) + '\\n')\nsys.stdout.write('')\n", "utf-8")
run = f'"{Path(sys.executable).as_posix()}" "{prog.as_posix()}"'
put(evil, {".gitattributes": "*.txt filter=bad diff=bad\n*.py filter=other\n"})
for k, v in {"filter.bad.clean": run, "filter.bad.smudge": run, "filter.bad.required": "true", "filter.other.process": run, "diff.bad.textconv": run, "diff.bad.command": run, "diff.external": run, "core.fsmonitor": run, "core.pager": run, "pager.diff": "true", "log.showSignature": "true", "gpg.program": run,
             "core.sshCommand": run, "core.editor": run, "diff.orderFile": "not-there", "diff.noprefix": "true", "color.ui": "always", "diff.renames": "false", "core.quotePath": "true"}.items():
    git(evil, "config", k, v)
for h in ("post-index-change", "pre-commit", "fsmonitor-watchman"):
    (evil / ".git" / "hooks").mkdir(exist_ok=True)
    (evil / ".git" / "hooks" / h).write_text(f"#!/bin/sh\n{run}\n", "utf-8")
    (evil / ".git" / "hooks" / h).chmod(0o755)
put(evil, {"a.txt": "one and more\n", "b.py": "x = 2\n"})
git(evil, "diff", "-O/dev/null", ok=False)
print("PASS without care that repository does start its program" if mark.exists() else "LOOK  this Git started nothing even without care, so the next lines prove less here")
mark.unlink(missing_ok=True)
for what in ("changes", "unstaged", "staged", "commit"):
    said = do("start", folder=str(evil), what=what)
do("start", folder=str(evil)); said = " ".join([do("next"), do("next"), do("risks"), do("exact"), do("left")])
has("it can be looked at", do("start", folder=str(evil)), "evil, what is not committed yet")
check("with us nothing of it was started", not mark.exists(), mark.exists() and mark.read_text())
has("and it was still read", do("file", name="b"), "x goes from 1 to 2")
git(evil, "config", "filter.a=b.clean", run)
has("a setting that can not be switched off is left alone", do("start", folder=str(evil)), "ERROR that repository has strange settings")
check("still nothing", not mark.exists())
liar = make("liar", {"a.py": "a = 1\n"})
git(liar, "config", "core.worktree", str(WORK / "editor"))
said = do("start", folder=str(liar))
has("one that says its files are elsewhere", said, "ERROR", "somewhere else")

# special cases
unborn = make("unborn", {})
put(unborn, {"first.py": "a = 1\n"})
has("nothing was committed yet", do("start", folder=str(unborn)), "first.py", "new file")
git(unborn, "add", "-A")
has("staged before the first commit", do("start", folder=str(unborn), what="staged"), "first.py")
has("no branch before the first commit", do("start", folder=str(unborn), what="branch"), "ERROR nothing was ever committed")
names = ["-rf.py", "a b.py", "ünï.py", "$(id).py", "--help.py"] + (["new\nline.py", 'quo"te.py', "tab\t.py"] if os.name != "nt" else [])
weird = make("weird", {n: "a = 1\n" for n in names})
put(weird, {n: "a = 2\n" for n in names})
said = [do("start", folder=str(weird))] + [do("next") for _ in names[1:]]
check("hostile file names are read, each on one line", all("a goes from 1 to 2" in x.casefold() and "\n" not in x and "\t" not in x for x in said) and len(real.walk) == len(names), said)
clash = make("clash", {"a.py": "a = 1\n"})
git(clash, "checkout", "-q", "-b", "two"); put(clash, {"a.py": "a = 2\n"}); git(clash, "commit", "-qam", "two")
git(clash, "checkout", "-q", "main"); put(clash, {"a.py": "a = 3\n"}); git(clash, "commit", "-qam", "three"); git(clash, "merge", "two", ok=False)
has("in the middle of a merge", do("start", folder=str(clash)) + do("risks"), "unfinished merge")
has("also when only the unstaged is looked at", do("start", folder=str(clash), what="unstaged") + do("risks"), "merge")
outer = make("outer", {"a.py": "a = 1\n"})
git(outer, "submodule", "add", "-q", str(clash).replace("\\", "/"), "inner", ok=False)
if (outer / "inner").exists():
    git(outer, "commit", "-qm", "inner"); git(outer / "inner", "checkout", "-q", "HEAD~1")
    has("another repository inside", do("start", folder=str(outer)), "another repository inside this one")
else:
    print("LOOK  Git made no submodule here")
nested = make("nested", {"a.py": "a = 1\n"}); make("own", {"b.py": "b = 1\n"}, "code/nested")
has("a repository that only lies in it", do("start", folder=str(nested)), "Another repository was put into this one")
if os.name != "nt":
    (nested / "link.py").symlink_to("/etc/passwd"); os.mkfifo(nested / "pipe.py")
    said = do("start", folder=str(nested)) + do("next") + do("next") + do("file", name="link")
    check("a link is not followed, and a pipe does not hold it up", "root" not in said and "link.py" in said, said)

# big ones
big = make("big", {"a.py": "a = 1\n", "z.py": "z = 1\n", "package-lock.json": "{}\n"})
put(big, {"package-lock.json": '"x": 1,\n' * 40_000, "z.py": "z = 2\n", "a.py": "a = 2\n"})
ask = real.git.ask
real.git.ask = lambda *w, **k: ask(*w, **{"most": 60_000, **k})
said = do("start", folder=str(big))
has("a giant lock file does not hide the code behind it", said, "2 files with 2 changes", "only count 1 lock file")
put(big, {"a.py": "a = 2\n" * 20_000})
said = do("start", folder=str(big))
has("what was not read is told", said, "more than I can read at once", "z.py")
real.git.ask = ask
put(big, {f"n{n}.py": "a = 1\n" for n in range(m.FILES + 5)})
has("so many new files", do("start", folder=str(big)), "5 more new files", "did not open")

# a Git that hangs, floods, fails or is not there
fake = WORK / "fake.py"
real.git.exe = [sys.executable, str(fake)]
fake.write_text("import subprocess, sys, time\nsubprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\ntime.sleep(60)\n", "utf-8")
was, repo.LONGEST = repo.LONGEST, 1
start = time.monotonic()
has("one that hangs is given up", do("start", folder=str(shop)), "ERROR Git took longer")
check("in good time, with all it started", time.monotonic() - start < 8, time.monotonic() - start)
repo.LONGEST = 30
back = []
t = threading.Thread(target=lambda: back.append(do("start", folder=str(shop))))
t.start(); time.sleep(.6); start = time.monotonic(); a.stop(); t.join(8)
check("stop ends it at once", back == ["ERROR Stopped."] and time.monotonic() - start < 6, back)
repo.LONGEST = was
fake.write_text("import sys\nsys.stderr.write('fatal: detected dubious ownership in repository at secret-place'); sys.exit(128)\n", "utf-8")
said = do("start", folder=str(shop))
check("a folder of somebody else is left alone", "belongs to another user" in said and "secret-place" not in said, said)
fake.write_text("import sys\nwhile True: sys.stdout.write('x' * 65536)\n", "utf-8")
start = time.monotonic()
do("start", folder=str(shop))
check("one that never stops talking is cut off", time.monotonic() - start < 15)
real.git.exe, which, isfile = None, shutil.which, os.path.isfile
try:
    shutil.which = lambda name, *x, **k: os.path.join(".", name)
    os.path.isfile = lambda x: False if "git" in str(x).casefold() and str(x).casefold().endswith(("git", "git.exe")) else isfile(x)
    has("a git that lies about is not taken", do("start", folder=str(shop)), "ERROR Git is not installed")
finally:
    shutil.which, os.path.isfile = which, isfile
real.git.exe = None
has("afterwards all is well again", do("start", folder=str(shop)), "util.py")
has("and it can be closed", do("stop"), "review is closed")
check("nothing was ever asked, because nothing was ever changed", not host.asked and not host.logged)
print(f"{good} good, {bad} not")
sys.exit(1 if bad else 0)
