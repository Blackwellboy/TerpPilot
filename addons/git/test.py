"""Real repositories in a temporary folder, with a bare one as the server, a pretend user and pretend windows. No network, nobody's own projects, nobody's own Git settings."""
import atexit
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path
from types import SimpleNamespace as Bag

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

ROOT = Path(tempfile.mkdtemp(prefix="terppilot-git-")).resolve()


def away(folder):
    """Git keeps its objects read-only, and Windows does not delete those."""
    for d, _, files in os.walk(folder):
        for f in files:
            try:
                os.chmod(os.path.join(d, f), stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
    shutil.rmtree(folder, ignore_errors=True)


atexit.register(away, ROOT)
SET = ROOT / "gitconfig"
WHO = '[user]\n\tname = Robin Test\n\temail = robin@example.com\n'
BASE = "[init]\n\tdefaultBranch = main\n[core]\n\tautocrlf = false\n[protocol \"file\"]\n\tallow = always\n[safe]\n\tdirectory = *\n"
SET.write_text(WHO + BASE, "utf-8")
for k in [k for k in os.environ if k.upper().startswith("GIT_")]:
    del os.environ[k]
os.environ |= dict(GIT_CONFIG_GLOBAL=str(SET), GIT_CONFIG_NOSYSTEM="1", GIT_CEILING_DIRECTORIES=str(ROOT))        # lab/check.py puts temporary folders into its own project: without the last one every folder here is in that
GIT = shutil.which("git")
if not GIT:
    print("PASS  nothing tried: there is no Git here")
    sys.exit(0)

mine, one = threading.local(), threading.RLock()


class Mine:
    """Each thread works with an add-on and a pretend TerpPilot of its own, so the long parts can run side by side."""

    def __init__(self, get):
        object.__setattr__(self, "get", get)

    def __getattr__(self, key):
        return getattr(self.get(), key)

    def __setattr__(self, key, value):
        setattr(self.get(), key, value)


def fresh_one():
    with one:
        mine.a, mine.host = load(__file__)
    mine.a.real.places.home, mine.a.real.places.apps, mine.a.real.places.roots = str(ROOT / "home"), str(ROOT / "apps"), []


fresh_one()
a, host, real = Mine(lambda: mine.a), Mine(lambda: mine.host), Mine(lambda: mine.a.real)
names, where = sys.modules["addon_git.names"], sys.modules["addon_git.where"]
WORK = ROOT / "work"
WORK.mkdir()
passed, failed = 0, 0


def ok(what, good, more=""):
    global passed, failed
    line = f"PASS  {what}\n" if good else f"FAIL  {what} | {more() if callable(more) else more}\n"
    with one:
        passed, failed = passed + bool(good), failed + (not good)
        sys.stdout.write(line)


def git(at, *args, feed=None):
    r = subprocess.run([GIT, "-C", str(at), *args], capture_output=True, encoding="utf-8", errors="replace", input=feed)
    if r.returncode:
        raise SystemExit(f"the test's own git {args}: {r.stderr}")
    return r.stdout.strip()


def put(at, name, text):
    p = Path(at, name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode())
    return p


def make(name, server=True):
    """A project with one commit, and a bare one beside it that plays the server. Made once and then copied: on Windows it takes long to start Git a thousand times."""
    at, first, far = WORK / name, ROOT / "first" / str(server), ROOT / "server" / f"{name}.git"
    with one:
        first.exists() or begin(first, server)
    shutil.copytree(first, at)
    if server:
        shutil.copytree(ROOT / "server" / "first.git", far)
        config = at / ".git" / "config"
        config.write_text(config.read_text("utf-8").replace("/first.git", f"/{name}.git"), "utf-8")
    return at


def begin(first, server):
        git(ROOT, "init", "-q", str(first))
        put(first, "src/app.py", "one\ntwo\nthree\n"), put(first, "readme.md", "hello\n")
        git(first, "add", "."), git(first, "commit", "-qm", "First things")
        if server:
            git(ROOT, "init", "-q", "--bare", str(ROOT / "server" / "first.git"))
            git(first, "remote", "add", "origin", (ROOT / "server" / "first.git").as_posix()), git(first, "push", "-qu", "origin", "main")


def do(act, at=None, window=None, yes=None, **step):
    """What he is told, or what went wrong with "!" in front."""
    host.asked.clear()
    if yes is not None:
        host.yes = yes
    if at is not None:
        step["project"] = str(at)
    try:
        return a.serve(dict(step, do="git", act=act), window)
    except RuntimeError as e:
        return "!" + str(e)


def meanwhile(what):
    """Something else happens while the question is on the card, and he says yes."""
    def approve(text, item="", who=""):
        host.asked.append(text)
        what()
        return True
    host.approve = approve


def as_before():
    mine.host.__dict__.pop("approve", None)


def head(at, ref=""):
    """The last commit, read from the files: Git would take longer to start than to say it."""
    at = at / ".git" if (at / ".git").exists() else at
    ref = ref or (at / "HEAD").read_text().strip()
    if not ref.startswith("ref: "):
        return ref
    if (at / ref[5:]).is_file():
        return (at / ref[5:]).read_text().strip()
    return next(x.split()[0] for x in (at / "packed-refs").read_text().splitlines() if x.endswith(" " + ref[5:]))


now = lambda at: git(at, "status", "--porcelain")
vscode = lambda title: Bag(title=title + " - Visual Studio Code", term=None, app="Code", rows={})


def terminal(*lines):
    return Bag(title="Terminal", app="Windows Terminal", rows={}, term=Bag(lines=list(lines), before=lines[-1], at=len(lines) - 1))


def names_():
    m = names.match
    real_ = ["main", "feature/login-page", "feature/logout", "fix-42", "release/2.0"]
    for said, want in (("feature slash log in page", ["feature/login-page"]), ("Feature/Login-Page", ["feature/login-page"]), ("log in page", ["feature/login-page"]), ("fix dash forty two", ["fix-42"]), ("fix forty two", ["fix-42"]), ("release slash two dot zero", ["release/2.0"]),
                       ("log out", ["feature/logout"]), ("feature slash log", ["feature/login-page", "feature/logout"]), ("master", []), ("banana", []), ("", []), ("feature slash login paige", ["feature/login-page"])):
        ok(f"heard as a branch: {said}", sorted(m(said, real_)) == sorted(want), m(said, real_))
    files = ["src/app.py", "src/app_test.py", "lab/app.py", "web/index.html", "Makefile"]
    for said, want in (("app dot py", ["src/app.py", "lab/app.py"]), ("source app", ["src/app_test.py"][:0] or None), ("lab slash app dot py", ["lab/app.py"]), ("index", ["web/index.html"]), ("app underscore test", ["src/app_test.py"]), ("make file", ["Makefile"])):
        want is None or ok(f"heard as a file: {said}", sorted(m(said, files)) == sorted(want), m(said, files))
    ok("a new name from speech", names.branch("feature slash Login Page") == "feature/login-page" and names.branch("feature/ABC-12") == "feature/ABC-12", names.branch("feature slash Login Page"))
    for text, want in ((r"PS C:\dev\app> npm test", r"C:\dev\app"), (r"(.venv) PS C:\dev\my app>", r"C:\dev\my app"), (r"C:\dev\app>dir", r"C:\dev\app"), ("robin@PC MINGW64 /c/dev/app (main)", "/c/dev/app"), ("robin@box:~/app$ ls", ""), ("Compiling 3 files > out", None), ("2 > 1", None)):
        ok(f"a prompt: {text}", where.prompt(text) == want, where.prompt(text))
    kyr = "m\u0430in"                        # the second letter is a Russian one
    for name, odd in (("main", False), ("feature/gr\u00fcn-\u00df", False), ("\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u0435", False), ("fix/\u65e5\u672c", False), ("fix/\u0438\u0441\u043f\u0440\u0430\u0432\u0438\u0442\u044c", False),
                      (kyr, True), ("feature/l\u03bfgin", True), ("\u0441\u043e\u0440\u0435", True), ("\uff4dain", True), ("release\u22152", True)):
        ok(f"letters that look like others: {name!a}", (names.sure(name) != name) == odd, ascii(names.sure(name)))
    ok("a choice between two that look the same says which is odd", names.either(["main", kyr]).endswith("look like others)"), names.either(["main", kyr]))
    place = a.module.place
    for url, want in (("https://robin:hunter2@example.com/OnlyTerp/TerpPilot.git", "OnlyTerp/TerpPilot on example.com"), ("git@example.com:OnlyTerp/TerpPilot.git", "OnlyTerp/TerpPilot on example.com"), ("ssh://git@example.com:2222/a/b.git", "a/b on example.com"), (r"C:\srv\thing.git", "the folder thing"), ("/srv/thing.git", "the folder thing"),
                      ("https://a@b:secret@example.com/x/y", "x/y on example.com")):
        ok(f"an address without its password: {want}", place(url) == want, place(url))
    shy = a.module.SHY
    for name in (".env", ".env.local", "prod.env", "server.key", "id_rsa", "secrets.yml", "credentials.json", "aws-credentials.json", ".npmrc", "terraform.tfvars", "token.txt"):
        ok(f"looks secret: {name}", shy.fullmatch(name))
    for name in (".env.example", "id_rsa.pub", "secrets.py", "tokenizer.json", "key.py", "monkey.txt", "environment.md", "password_reset.html"):
        ok(f"does not: {name}", not shy.fullmatch(name))


def looking():
    at = make("Terp-Pilot")
    ok("nothing changed", "nothing has changed" in do("status", at), lambda: do("status", at))
    put(at, "src/app.py", "one\n2\nthree\nfour\n"), put(at, "notes.txt", "x\n"), (at / "readme.md").unlink()
    r = do("status", at)
    ok("what changed", all(x in r for x in ("branch main", "3 files", "Changed: app.py", "New: notes.txt", "Deleted: readme.md", "2 lines added, 2 removed")), r)
    ok("a look asks nothing", not host.asked)
    ok("the branch", "is on main, level with origin/main" in do("branch", at), lambda: do("branch", at))
    git(at, "commit", "-qam", 'Say "hi" ghp_' + "a1B2" * 9)
    r = do("log", at, n="two")
    ok("the last commits, without the key in one", "The last 2" in r and "by Robin Test" in r and "a1B2" not in r and "First things" in r, r)
    ok("ahead", "1 commit ahead of origin/main" in do("branch", at), lambda: do("branch", at))
    r = do("who", at, file="app dot py")
    ok("who changed it", r.startswith("Robin Test changed app.py last"), r)
    put(at, "src/app.py", "changed\n")
    ok("who, from the editor's title", "not committed yet" in do("who", window=vscode("● app.py - Terp-Pilot")), lambda: do("who", window=vscode("● app.py - Terp-Pilot")))
    ok("no such file", "no file like" in do("who", at, file="zebra crossing"))
    git(at, "branch", "feature/one"), git(at, "branch", "feature/two")
    r = do("branches", at)
    ok("the branches", "3 branches" in r and "feature/one" in r, r)
    ok("an empty stash", "is empty" in do("stashes", at))
    ok("no conflicts", "No conflicts" in do("conflicts", at))
    empty = WORK / "empty"
    git(WORK, "init", "-q", str(empty))
    ok("an empty project", "no commits yet" in do("status", empty) and "no commits yet" in do("log", empty) and "no branches" in do("branches", empty), lambda: do("status", empty))
    ok("detached", git(at, "checkout", "-q", "--detach") == "" and "on no branch" in do("branch", at) and "on no branch" in do("commit", at, message="x"))
    git(at, "checkout", "-q", "main")
    sub = do("status", str(at / "src"))
    ok("a folder inside counts for its project", "Terp-Pilot" in sub, sub)


def which():
    one, two = WORK / "Terp-Pilot", make("other thing", server=False)
    ok("by its name as it is said", "other thing" in do("status", project="other thing") and "Terp-Pilot" in do("status", project="terp pilot"), lambda: do("status", project="terp pilot"))
    do("status", two)
    ok("else the last one used", "other thing" in do("status"))
    ok("the one in the editor", "Terp-Pilot" in do("status", window=vscode("app.py - Terp-Pilot")))
    ok("with a profile in the title", "other thing" in do("status", window=vscode("app.py - other thing - Work")))
    ok("Cursor's title", "Terp-Pilot" in do("status", window=Bag(title="app.py - Terp-Pilot - Cursor", term=None, app="Cursor")))
    ok("PyCharm's title", "other thing" in do("status", window=Bag(title="other thing – app.py", term=None, app="pycharm64.exe")))
    prompt = [f"PS {one}>"] if os.name == "nt" else [f"robin@PC MINGW64 {one} (main)", "$ "]
    ok("the prompt of the terminal", "Terp-Pilot" in do("status", window=terminal("hello", *prompt)))
    do("status", two)
    left = [*prompt[:-1], prompt[-1] + " wsl"]
    for now in ("➜  api ", "/app # ", "root@4f27:/app# ", ""):
        r = do("undo", window=terminal(*left, now))
        ok(f"a shell inside the one he began in is another place: {now!r}", r.startswith("!") and not host.asked and ("does not say in which folder" in r or "not on this PC" in r), r)
    r = do("undo", window=terminal(f"PS {one}> wsl", "$ "))
    ok("a row with a command is no upper half of a prompt", "does not say in which folder" in r, r)
    ok("a look takes the last one, and says which", "other thing" in do("status", window=terminal(*left, "➜  api ")))
    do("status", two)
    ok("a title that is not known: no other one is taken", "do not know where mystery" in do("status", window=vscode("app.py - mystery")), lambda: do("status", window=vscode("app.py - mystery")))
    r = do("stash", window=vscode("mystery"), yes=True)
    ok("nor for a change", "do not know where mystery" in r and not host.asked, r)
    ok("a project in WSL", "not on this PC's own disk" in do("status", window=vscode("app.py - Terp-Pilot [WSL: Ubuntu]")))
    ok("a terminal on another PC", "not on this PC's own disk" in do("push", window=terminal("robin@box:~/app$ ")))
    ok("a browser that shows such a title", "other thing" in do("status", window=Bag(title="app.py - Terp-Pilot - Visual Studio Code - Google Chrome", term=None, app="Chrome")))
    twin = ROOT / "home" / "code" / "Terp-Pilot"
    twin.mkdir(parents=True)
    git(twin, "init", "-q")
    r = do("status", project="terp pilot")
    ok("two of that name: asks which", r.startswith("!which project") and "Terp-Pilot in work" in r and "Terp-Pilot in code" in r, r)
    ok("the one in front settles it", "Terp-Pilot" in do("status", project="terp pilot", window=terminal(*prompt)) and not do("status", project="terp pilot", window=terminal(*prompt)).startswith("!"))
    away(twin)
    ok("unknown", "know no project called zebra" in do("status", project="zebra"))
    ok("a network folder is never touched", where.native("//evil/share/x") == "" and where.native("\\\\evil\\share") == "")
    far = ROOT / "elsewhere" / "deep project"
    far.mkdir(parents=True)
    git(far, "init", "-q")
    ok("it does not know that one", "know no project" in do("status", project="deep project"))
    from urllib.parse import quote
    link = "file:///" + quote(far.as_posix().lstrip("/"), safe="/").replace("C:", "c%3A")
    put(ROOT / "apps" / "Code" / "User" / "workspaceStorage" / "abc", "workspace.json", json.dumps(dict(folder=link)))
    ok("until an editor has had it open", "deep project" in do("status", project="deep project"), lambda: do("status", project="deep project"))
    shutil.rmtree(ROOT / "apps")
    ok("a folder with projects in it", "It has 1 project: deep project" in do("add", path=str(ROOT / "elsewhere")), lambda: do("add", path=str(ROOT / "elsewhere")))
    ok("no project at all", "no Git project" in do("add", path=str(ROOT / "server")), lambda: do("add", path=str(ROOT / "server")))
    ok("the list", "I know" in do("projects") and "deep project" in do("projects"), lambda: do("projects"))
    again = where.Places(real.places.file.parent)
    ok("it is kept", again.known == real.places.known and again.folders == real.places.folders)


def committing():
    at = make("shop")
    put(at, "src/app.py", "new\n"), put(at, "notes.txt", "x\n"), put(at, ".env", "KEY=1\n"), put(at, "movie.bin", b"\0" * 5_000_001), put(at, "conf.py", 'K = "ghp_' + "a1B2" * 9 + '"\n')
    was = head(at), now(at)
    r = do("commit", at, message="Fix the login")
    ok("commit: no is no", r == "Nothing was committed." and (head(at), now(at)) == was, r)
    q = host.asked[0]
    ok("the question says all of it", all(x in q for x in ("Commit 2 files of shop to main", '"Fix the login"', "Without .env, which looks secret and conf.py, which has a key in it and 1 more")) and len(q) <= 200, q)
    r = do("commit", at, message="Fix the login", yes=True)
    ok("commit: yes", r.startswith('Committed 2 files to main in shop: "Fix the login"') and "It is not pushed" in r, r)
    went = git(at, "show", "--name-only", "--format=", "HEAD").split()
    ok("only what it said", sorted(went) == ["notes.txt", "src/app.py"], went)
    ok("only .env left: named, not taken", "Name it if" in do("commit", at, message="more"), lambda: do("commit", at, message="more"))
    r = do("commit", at, message="With the settings", include=[".env"])
    ok("when he names it, it goes in and is said", "With .env, which looks secret" in host.asked[0] and git(at, "show", "--name-only", "--format=", "HEAD") == ".env", (r, host.asked))
    (at / "movie.bin").unlink(), (at / "conf.py").unlink()
    ok("no message: asks", "what should the message" in (put(at, "a.txt", "1"), do("commit", at))[1])
    git(at, "add", "a.txt"), put(at, "b.txt", "2")
    r = do("commit", at, message="Only a", staged=True)
    ok("only what is staged", "Committed 1 file" in r and "1 staged file" in host.asked[0] and now(at) == "?? b.txt", r)
    ok("nothing staged", "nothing is staged" in do("commit", at, message="x", staged=True))
    put(at, "id_rsa", "x"), git(at, "add", "id_rsa", "b.txt")
    r = do("commit", at, message="b")
    ok("a staged secret is taken out", "Left out id_rsa" in r and "Without id_rsa" in host.asked[0] and now(at) == "?? id_rsa", (r, now(at)))
    (at / "id_rsa").unlink()
    git(at, "rm", "-q", ".env")
    ok("deleting a secret is no secret", "Committed 1 file" in do("commit", at, message="Remove the settings"))
    put(at, "c.txt", "1")
    meanwhile(lambda: put(at, "c.txt", "something else"))
    r, was = do("commit", at, message="c"), head(at)
    as_before()
    ok("changed while he was asked", "changed while I asked" in r and head(at) == was, r)
    meanwhile(lambda: put(at, "sneaky.txt", "1"))
    ok("a new file while he was asked", "changed while I asked" in do("commit", at, message="c"))
    as_before()
    (at / "sneaky.txt").unlink()
    put(at, "-rf", "1"), put(at, "$(calc) & x;y.txt", "1"), put(at, "[a].txt", "1"), put(at, "ü ö.txt", "1")
    r = do("commit", at, message="--amend\n\nBody with # and `x`")
    ok("hostile names and message are only text", "Committed 5 files" in r and git(at, "log", "-1", "--format=%s") == "--amend" and not now(at), (r, now(at)))
    if os.name != "nt":
        put(at, "x\nY  .txt", "1")
        ok("a line break in a name", "Committed 1 file" in do("commit", at, message="odd") and "\n" not in host.asked[0], host.asked)
    put(at, "d.txt", "1")
    long = "word " * 100
    r = do("commit", at, message=long)
    ok("a long message is cut honestly", "letters" in host.asked[0] and len(host.asked[0]) <= 200 and "Committed 1" in r and git(at, "log", "-1", "--format=%B").strip() == long.strip(), (r, host.asked))
    put(at, "e.txt", "1")
    for key in ("sk-" + "svcacct-" + "a1B2" * 9, "postgres" + "://ada:geheim99@db.example.com/shop"):
        ok("a key in the message: " + key[:9], "key in that message" in do("commit", at, message="uses " + key), key[:9])
    ok("an example is no key", names.KEYS.search("postgres" + "://ada:<password>@host/shop") is None)
    ok("a key in the message", "key in that message" in do("commit", at, message="uses ghp_" + "a1B2" * 9))
    for n in range(501):
        put(at, f"node_modules/m{n}.js", "")
    ok("a folder that belongs into .gitignore", "501 new files would go in" in do("commit", at, message="e").replace("502", "501") and "node_modules" in do("commit", at, message="e"))
    shutil.rmtree(at / "node_modules")
    fresh = WORK / "fresh"
    git(WORK, "init", "-q", str(fresh)), put(fresh, "a.txt", "1")
    ok("the very first commit", "Committed 1 file" in do("commit", fresh, message="Begin") and "very first commit" in do("undo", fresh))


def nameless():
    at = make("nameless", server=False)
    put(at, "e.txt", "1")
    SET.write_text(BASE, "utf-8")
    ok("without a name nobody makes one up", "does not know your name" in do("commit", at, message="e", yes=True) and not host.asked)
    ok("stash works without one", (r := do("stash", at, new=True)).startswith("Stashed 1") and (r := do("pop", at)).startswith("It is back"), r)
    SET.write_text(WHO + BASE, "utf-8")


def hook(at, name, text):
    p = put(at, f".git/hooks/{name}", "#!/bin/sh\n" + text + "\n")
    p.chmod(0o755)
    return p


def hooks():
    at = make("hooked")
    mark = (ROOT / "mark").as_posix()
    put(at, "a.txt", "1"), git(at, "add", "a.txt"), put(at, "src/app.py", "x\n")
    p = hook(at, "pre-commit", f"echo ran > '{mark}'; echo 'the tests fail' >&2; exit 1")
    was = head(at), now(at)
    r = do("commit", at, message="x", yes=False)
    ok("the question names the hook", "its pre-commit hook" in host.asked[0] and not os.path.exists(mark), host.asked)
    r = do("commit", at, message="x", yes=True)
    ok("a hook that says no: all is as before", "pre-commit hook stopped it" in r and "the tests fail" in r and (head(at), now(at)) == was and os.path.exists(mark), (r, now(at)))
    hook(at, "pre-commit", "echo 'secret_test: Connection refused' >&2; exit 1")
    r = do("commit", at, message="x", yes=True)
    ok("what a hook says is not taken for the server's words", "pre-commit hook stopped it" in r and "server" not in r, r)
    p.unlink(), os.unlink(mark)
    for name in ("post-index-change", "post-checkout", "reference-transaction"):
        hook(at, name, f"echo ran > '{mark}'")
    # programs in the project's own settings: a look starts none of them
    evil = f"sh -c 'echo ran > \"{mark}\"; cat'"
    for key in ("filter.a=b.clean", "filter.x.clean", "filter.x.smudge", "filter.x.process", "core.fsmonitor", "diff.external", "diff.y.command", "diff.y.textconv", "core.pager", "gpg.program", "core.sshCommand", "credential.helper"):
        git(at, "config", key, evil)
    git(at, "config", "filter.x.required", "true"), git(at, "config", "log.showSignature", "true")
    put(at, ".gitattributes", "*.py filter=x diff=y\n*.txt filter=a=b diff=y\n")
    time.sleep(.05)
    os.utime(at / "src/app.py"), os.utime(at / "readme.md"), put(at, "a.txt", "2")
    for act in ("status", "branch", "branches", "log", "stashes", "conflicts"):
        do(act, at)
    do("who", at, file="app.py"), do("commit", at, message="x", yes=False)
    ok("a look starts nothing of the project's own", not os.path.exists(mark) and "settings" in host.asked[0], (os.path.exists(mark) and Path(mark).read_text(), host.asked))
    shutil.rmtree(at / ".git/hooks")
    # settings that lead to another folder
    trick = make("trick", server=False)
    git(trick, "config", "core.worktree", str(ROOT))
    r = do("status", trick)
    ok("a project that says its files are elsewhere", "in another folder" in r, r)


def branches():
    at = make("tree")
    git(at, "branch", "feature/login-page"), git(at, "branch", "feature/logout")
    r = do("switch", at, branch="feature slash log in page", yes=False)
    ok("switch: no is no", r == "Still on main." and host.asked == ["Switch tree from main to feature/login-page"], host.asked)
    ok("switch: yes", "is on feature/login-page now" in do("switch", at, branch="feature slash log in page", yes=True) and git(at, "branch", "--show-current") == "feature/login-page")
    ok("there already", "already" in do("switch", at, branch="login page") and not host.asked)
    ok("which one", "which branch do you mean" in do("switch", at, branch="feature slash log") or "already" in do("switch", at, branch="feature slash log"), lambda: do("switch", at, branch="feature slash log"))
    ok("none like it", "no branch like zebra" in do("switch", at, branch="zebra"))
    put(at, "src/app.py", "mine\n"), git(at, "commit", "-qam", "Mine"), put(at, "src/app.py", "not committed\n")
    r = do("switch", at, branch="main")
    ok("it would overwrite his work", "app.py would be overwritten" in r and "1 changed file comes along" in host.asked[0] and git(at, "branch", "--show-current") == "feature/login-page", r)
    git(at, "checkout", "-q", "--", "."), git(at, "checkout", "-q", "main")
    r = do("new", at, branch="feature slash Dark Mode")
    ok("a new branch", host.asked == ["Make the branch feature/dark-mode in tree from main and switch to it"] and "is on feature/dark-mode now" in r, (r, host.asked))
    ok("it exists", "already" in do("new", at, branch="Feature/Dark-Mode"))
    for bad in ("-f", "a..b", "x.lock", "HEAD", "a\u202eb", "@{-1}", "--orphan"):
        ok(f"not a name: {bad!a}", do("new", at, branch=bad).startswith("!a branch cannot"), lambda: do("new", at, branch=bad))
    ok("no name", "which branch" in do("new", at))
    git(at, "checkout", "-q", "main")
    git(at, "push", "-q", "origin", "main:refs/heads/only-there"), git(at, "fetch", "-q")
    r = do("switch", at, branch="only there")
    ok("one that is only on the server", "only on origin so far" in host.asked[0] and "is on only-there now" in r and git(at, "rev-parse", "--abbrev-ref", "@{u}") == "origin/only-there", (r, host.asked))
    git(at, "checkout", "-q", "main")
    git(at, "pack-refs", "--all")
    packed = at / ".git/packed-refs"                        # as a file of its own its path would be too long for Windows
    packed.write_bytes(packed.read_bytes().replace(b" sorted", b"") + f"{head(at)} refs/heads/b/{'x' * 180}\n".encode())
    ok("a name too long for the question is not asked about", "too long to show" in do("switch", at, branch="b/" + "x" * 180) and not host.asked)
    # names that another program has put into the repository
    git(at, "update-ref", "refs/heads/-f", "HEAD")
    ok("a branch that looks like an option is not offered", "no branch like" in do("switch", at, branch="-f") and "-f" not in do("branches", at).replace("feature", ""), lambda: do("branches", at))
    odd = "l\u043egout"                      # with a Russian o
    git(at, "update-ref", f"refs/heads/feature/{odd}", "HEAD")
    do("switch", at, branch=f"feature/{odd}", yes=False)
    ok("switch: a name that only looks like another one is told", "can look like others" in str(host.asked), host.asked)
    if os.name != "nt":
        git(at, "branch", "x;$(calc)>mark&y")
        ok("signs of a shell in a name", "is on x;$(calc)>mark&y now" in do("switch", at, branch="x;$(calc)>mark&y", yes=True) and not list(at.glob("mark*")), lambda: host.asked)
        git(at, "checkout", "-q", "main")
    meanwhile(lambda: git(at, "checkout", "-q", "feature/logout"))
    ok("he switched himself meanwhile", "changed while I asked" in do("switch", at, branch="feature/login-page"))
    as_before()


def stashing():
    at = make("drawer")
    ok("nothing to stash", "nothing to stash" in do("stash", at) and not host.asked)
    put(at, "src/app.py", "mine\n"), put(at, "new.txt", "1")
    ok("stash: no is no", do("stash", at, yes=False) == "Nothing was stashed." and "1 new file stays" in host.asked[0] and "app.py" in now(at), host.asked)
    ok("stash: yes", do("stash", at, message="half a login", yes=True).startswith("Stashed 1 file") and now(at) == "?? new.txt")
    ok("what is in it", "1. half a login" in do("stashes", at), lambda: do("stashes", at))
    ok("no such number", "no number 4" in do("pop", at, n=4))
    ok("pop: no is no", do("pop", at, yes=False) == "It stays in the stash." and "half a login" in host.asked[0])
    put(at, "src/app.py", "other\n"), git(at, "commit", "-qam", "Other")
    r = do("pop", at, message="login", yes=True)
    ok("pop with conflicts: said, and kept", "conflicts in app.py" in r and "kept" in r and git(at, "stash", "list"), r)
    ok("conflicts are told", "conflicts in 1 file: app.py" in do("conflicts", at) and "there are conflicts in app.py" in do("commit", at, message="x") and "Conflicts: app.py" in do("status", at), lambda: do("conflicts", at))
    git(at, "reset", "-q", "--hard")
    git(at, "stash", "drop", "-q")
    put(at, "readme.md", "mine\n"), do("stash", at)
    ok("pop: yes", do("pop", at).startswith("It is back") and (at / "readme.md").read_text() == "mine\n" and not git(at, "stash", "list"))
    # taking one file back
    put(at, "src/app.py", "precious\n")
    ok("discard: no is no", "stays as it is" in do("discard", at, file="app dot py", yes=False) and "cannot be undone" in host.asked[0] and (at / "src/app.py").read_text() == "precious\n", host.asked)
    git(at, "add", "readme.md")
    r = do("discard", at, file="app dot py", yes=True)
    ok("discard: yes, only that file", "is as in the last commit" in r and (at / "src/app.py").read_text() == "other\n" and (at / "readme.md").read_text() == "mine\n", (r, now(at)))
    put(at, "src/app.py", "newer\n")
    ok("bringing it back never loses newer work", "would be lost" in do("pop", at, file="app.py") and not host.asked)
    git(at, "checkout", "--", "src/app.py")
    r = do("pop", at, file="app dot py")
    ok("and it comes back", "is back" in r and (at / "src/app.py").read_text() == "precious\n" and (at / "readme.md").read_text() == "mine\n" and not git(at, "stash", "list"), (r, now(at)))
    ok("a new file is not deleted", "no earlier version" in do("discard", at, file="new.txt") and (at / "new.txt").exists())
    (at / "src/app.py").unlink()
    ok("a deleted one comes back", "app.py is back" in do("discard", at, file="app.py") and (at / "src/app.py").read_text() == "other\n", host.asked)
    ok("one that did not change", "no changed file like" in do("discard", at, file="app.py"))
    ok("no file", "which file" in do("discard", at))


def undoing():
    at = make("back")
    ok("a pushed commit stays", "pushed already" in do("undo", at, yes=True) or "very first" in do("undo", at))
    put(at, "a.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "Second"), git(at, "push", "-q")
    ok("a pushed one stays", "pushed already" in do("undo", at) and not host.asked, lambda: do("undo", at))
    put(at, "b.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "Third")
    was = head(at)
    ok("undo: no is no", do("undo", at, yes=False) == "The commit stays." and head(at) == was and '"Third"' in host.asked[0])
    meanwhile(lambda: git(at, "commit", "-q", "--allow-empty", "-m", "Fourth"))
    ok("another commit meanwhile", "changed while I asked" in do("undo", at) and git(at, "log", "-1", "--format=%s") == "Fourth")
    as_before()
    git(at, "reset", "-q", "--soft", was)
    r = do("undo", at, yes=True)
    ok("undo: yes, and the file is still there", r.startswith('Undone: "Third"') and now(at) == "A  b.txt" and (at / "b.txt").exists(), r)


def server():
    at, mate = make("team"), WORK / "mate"
    git(WORK, "clone", "-q", str(ROOT / "server" / "team.git"), str(mate))
    put(at, "a.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "Mine to push")
    there = lambda: head(ROOT / "server" / "team.git", "ref: refs/heads/main")
    was = there()
    r = do("push", at, yes=False)
    ok("push: no is no", r == "Nothing was pushed." and there() == was)
    ok("the question: how many, where, and that it is main", all(x in host.asked[0] for x in ("Push 1 commit of team to main at the folder team", "Careful: main")), host.asked)
    r = do("push", at, yes=True)
    ok("push: yes", r.startswith("Pushed 1 commit to main") and there() == head(at), r)
    git(at, "branch", "topic"), git(at, "push", "-q", "origin", "topic")
    ok("one that is here and there is one branch", "is on topic now" in do("switch", at, branch="topic") and "is on main now" in do("switch", at, branch="main") and "only on the server" not in do("branches", at), lambda: do("branches", at))
    ok("nothing left to push", "pushed already" in do("push", at) and not host.asked)
    git(at, "checkout", "-qb", "feature/x", "origin/main"), put(at, "x.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "X")
    was = there()
    r = do("push", at)
    ok("a branch made from main never lands on main", "to feature/x at" in host.asked[0] and "as a new branch there" in host.asked[0] and there() == was and r.startswith("Pushed 1 commit to feature/x"), (r, host.asked))
    git(at, "checkout", "-q", "main")
    git(mate, "pull", "-q"), put(mate, "m.txt", "1"), git(mate, "add", "."), git(mate, "commit", "-qm", "From a mate"), git(mate, "push", "-q")
    ok("fetch: no is no", do("fetch", at, yes=False) == "I did not ask the server." and "not behind" not in do("branch", at) and "level" in do("branch", at))
    ok("behind, once it has asked", "1 commit behind origin/main" in do("fetch", at, yes=True), lambda: do("branch", at))
    ok("push while behind", "Pull first" in do("push", at), lambda: do("push", at))
    was = head(at)
    ok("pull: no is no", do("pull", at, yes=False) == "Nothing was pulled." and head(at) == was)
    put(at, "m.txt", "in the way")
    r = do("pull", at, yes=True)
    ok("pull over his own file", "m.txt would be overwritten" in r and (at / "m.txt").read_text() == "in the way" and head(at) == was, r)
    (at / "m.txt").unlink()
    r = do("pull", at)
    ok("pull: yes", r.startswith("Pulled 1 commit into main") and head(at) == there() and (at / "m.txt").exists(), r)
    ok("up to date", "is up to date" in do("pull", at))
    put(mate, "m2.txt", "1"), git(mate, "add", "."), git(mate, "commit", "-qm", "Again"), git(mate, "push", "-q")
    put(at, "a2.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "Mine again")
    was, before = head(at), there()
    r = do("push", at)
    ok("the server has more than we know: no force", "Pull first" in r and there() == before, r)
    r = do("pull", at)
    ok("both sides have new ones", "it takes a merge" in r and head(at) == was, r)
    r = do("merge", at, branch="origin main")
    ok("which then can be merged", r.startswith("Merged origin/main into main") and "Merge 1 commit of origin/main into main" in host.asked[0], (r, host.asked))
    hook(at, "pre-push", "echo 'not on a Friday' >&2; exit 1")
    r, before = do("push", at), there()
    ok("a pre-push hook", "pre-push hook" in host.asked[0] and "not on a Friday" in r and there() == before, (r, host.asked))
    (at / ".git/hooks/pre-push").unlink()
    git(at, "remote", "set-url", "origin", "ext::sh -c touch% " + (ROOT / "mark2").as_posix())
    ok("an address that is a program", "program of its own" in do("push", at) and "program of its own" in do("pull", at) and not (ROOT / "mark2").exists())
    git(at, "remote", "set-url", "origin", str(ROOT / "server" / "gone.git"))
    r = do("push", at)
    ok("a server that is not there", r.startswith("!it was not pushed"), r)
    old = str(ROOT / "server" / "team.git")
    git(at, "remote", "set-url", "origin", old)
    meanwhile(lambda: git(at, "remote", "set-url", "origin", str(ROOT / "server" / "shop.git")))
    ok("another address meanwhile", "changed while I asked" in do("push", at))
    as_before()
    lone = make("lone", server=False)
    ok("no server", "has no server" in do("push", lone) and "has no server" in do("branch", lone).replace("The project has no server", "x has no server") and "follows no branch" in do("pull", lone))


def merging():
    at = make("knot", server=False)
    git(at, "checkout", "-qb", "feature/a"), put(at, "a.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "A")
    git(at, "checkout", "-q", "main"), git(at, "checkout", "-qb", "feature/b"), put(at, "src/app.py", "b\n"), git(at, "commit", "-qam", "B")
    git(at, "checkout", "-q", "main"), put(at, "src/app.py", "main\n"), git(at, "commit", "-qam", "Main")
    was = head(at), now(at)
    ok("merge: no is no", do("merge", at, branch="feature slash a", yes=False) == "Nothing was merged." and head(at) == was[0] and host.asked == ["Merge 1 commit of feature/a into main in knot. If there are conflicts I take it back"], host.asked)
    git(at, "update-ref", "refs/heads/feature/\u0430", "feature/a")
    do("merge", at, branch="feature/\u0430")
    ok("merge: a name that only looks like another one is told", "can look like others" in str(host.asked), host.asked)
    git(at, "update-ref", "-d", "refs/heads/feature/\u0430")
    r = do("merge", at, branch="feature slash b", yes=True)
    ok("conflicts: taken back", "conflicts in 1 file, app.py" in r and "all is as before" in r and (head(at), now(at)) == was and not (at / ".git/MERGE_HEAD").exists(), r)
    p = hook(at, "commit-msg", "exit 1")
    r = do("merge", at, branch="feature/a")
    ok("a hook that says no: taken back", "nothing was merged" in r and (head(at), now(at)) == was, r)
    p.unlink()
    put(at, "readme.md", "dirty\n")
    ok("not over unfinished work", "not committed" in do("merge", at, branch="feature/a") and not host.asked)
    git(at, "checkout", "-q", "--", ".")
    r = do("merge", at, branch="feature/a")
    ok("merge: yes", r.startswith("Merged feature/a into main, 1 commit") and (at / "a.txt").exists() and len(git(at, "rev-list", "--parents", "-n1", "HEAD").split()) == 3, r)
    ok("it is in already", "already" in do("merge", at, branch="feature/a"))
    ok("a merge is not undone", "is a merge" in do("undo", at))


def never():
    at = WORK / "knot"
    for what, says in (("force push", "force"), ("hard reset", "reset hard"), ("rebase", "rebase"), ("clean", "clean"), ("amend", "rewrite"), ("filter branch", "rewrite")):
        r = do("never", at, what=what, yes=True)
        ok(f"never: {what}", r.startswith("!I do not") and says in r and not host.asked, r)
    ok("not by another way in", "force" in do("push", at, force=True) and "reset hard" in do("reset --hard", at) and "cannot do gc" in do("gc", at))


def slow():
    """A hook that hangs: stop ends it at once, with what it started, and nothing is changed."""
    at = make("slow", server=False)
    mark = ROOT / "begun"
    hook(at, "pre-commit", f"(i=0; while [ $i -lt 200 ]; do echo x >> '{mark.as_posix()}'; sleep .1; i=$((i+1)); done) & sleep 30")
    put(at, "a.txt", "1")
    was, begun, stop = (head(at), now(at)), time.monotonic(), a.stop

    def halt():
        while not mark.exists() and time.monotonic() - begun < 20:
            time.sleep(.02)
        stop()
    threading.Thread(target=halt).start()
    r = do("commit", at, message="x", yes=True)
    ok("stop ends a hook", r == "!stopped, and nothing was committed" and time.monotonic() - begun < 20 and head(at) == was[0], r)
    beats = mark.stat().st_size
    time.sleep(.7)
    ok("and what the hook had started", mark.stat().st_size == beats, (beats, mark.stat().st_size))
    lock = at / ".git/index.lock"
    ok("and the files are as they were", lock.exists() or now(at) == was[1], now(at))
    lock.exists() and lock.unlink()
    a.module.LONG = 1
    begun = time.monotonic()
    r = do("commit", at, message="x")
    ok("one that takes too long is ended", "not done after 1 seconds" in r and time.monotonic() - begun < 20 and head(at) == was[0], r)
    a.module.LONG = 600
    lock.exists() and lock.unlink()
    ok("the next one works again", "slow" in do("status", at))
    # a git that lies in the project's own folder is never started
    put(at, "git.exe" if os.name == "nt" else "git", "#!/bin/sh\nexit 1\n").chmod(0o755)
    path, real.git.path, os.environ["PATH"] = os.environ["PATH"], None, "." + os.pathsep + os.environ["PATH"]
    here = os.getcwd()
    os.chdir(at)
    try:
        ok("only a git from a full path", os.path.isabs(real.git.program()) and Path(real.git.path).parent != at)
    finally:
        os.chdir(here)
        os.environ["PATH"] = path


def words():
    code = vscode("app.py - Terp-Pilot")
    taken = {"git status": "status", "git pull": "pull", "git push": "push", "git stash": "stash", "git stash pop": "pop", "git log": "log", "which branch am i on": "branch", "what branch are we on": "branch", "what's my current branch": "branch", "am i behind origin": "branch", "show me the last five commits": "log", "last 5 commits": "log", "what were the last three commits": "log",
             "do i have uncommitted changes": "status", "what have i not committed yet": "status", "what's in the git stash": "stashes", "any merge conflicts": "conflicts", "are there any merge conflicts": "conflicts", "push my commits": "push", "stash my changes": "stash", "pop the stash": "pop", "undo my last commit": "undo", "show me the git branches": "branches", "what did i change since the last commit": "status"}
    for text, act in taken.items():
        got = a.quick(text, None)
        ok(f"quick, anywhere: {text}", got and got["act"] == act, got)
    ok("the number is heard", a.quick("show me the last five commits", None)["n"] == 5)
    only = {"what did i change": "status", "what changed": "status", "am i behind": "branch", "who changed this file last": "who", "who last edited this file": "who", "what's in the stash": "stashes", "any conflicts": "conflicts", "get status": "status", "pull the latest changes": "pull", "switch to branch feature slash log in page": "switch",
            "switch to the login branch": "switch", "check out main": "switch", "list the branches": "branches", "stash this": "stash", "switch branch to main": "switch", "go back to main": "switch", "check out branch fix dash forty two": "switch"}
    for text, act in only.items():
        got = a.quick(text, code)
        ok(f"quick, in an editor: {text}", got and got["act"] == act and not a.quick(text, None), (got, a.quick(text, None)))
    ok("'to' is no part of the name", a.quick("switch branch to main", code)["branch"] == "main")
    ok("the branch is handed on, and more may come", a.quick("switch to branch feature slash log in page", code) == dict(do="git", act="switch", branch="feature slash log in page", more=True))
    for text in ("what's my status", "push it", "pull it up", "push the button", "commit to it", "undo that", "undo", "go back", "switch to discord", "switch to a new branch", "switch to the other branch", "open git", "open github", "open the pull request", "review my changes", "run the tests", "get lunch", "what's in the box", "save my changes",
                 "git push and then open github", "who changed the thermostat", "stash the cookies", "check out this video", "check out the nearest coffee shop", "switch to the terminal", "show me the last five emails", "last five messages", "are there any new messages", "what did i copy", "undo the last word", "push the meeting to friday",
                 "commit everything", "get push notifications", "merge these cells", "branch manager", "discard this draft", "git push dash dash force", "git reset dash dash hard", "what is git", "change branch manager", "move branch office", "go to branch office in berlin", "go to the bank branch", "go to the nearest branch", "move the file to the main branch", "go to the branch where i left off", "check out his branch", "check out sam's branch", "go to the library branch"):
        got = a.quick(text, code)
        ok(f"quick leaves alone: {text}", got is None and a.quick(text, None) is None, got)
    slowest = 0
    for text in [*taken, *only, "a" * 5000, "switch to " + "x " * 40]:
        took = []
        for _ in range(5):                  # the best of five: a busy PC takes time away in between
            begun = time.perf_counter()
            a.quick(text, code)
            took.append(time.perf_counter() - begun)
        slowest = max(slowest, min(took))
    ok("quick is quick", slowest < .002, f"{slowest * 1000:.2f} ms")
    ok("the bar has words for it", all(a.told(dict(act=x)) for x in ("status", "commit", "nonsense", None)))


def attacks():
    """What a review found: ways around the question, and ways to lose something."""
    place = a.module.place
    for url, want in (("https://evil.example?@github.com/a/b", "evil.example"), ("https://evil.example#@github.com/a/b", "evil.example"), ("https://github.com\\@evil.example/a/b", "evil.example"), ("https://example.com/mallory/OnlyTerp/TerpPilot.git", "mallory"), ("https://evil.example/" + "x" * 90, "evil.example"),
                      ("//evil.example/share/thing.git", "evil.example"), (r"\\evil.example\share\thing.git", "evil.example"), ("file://evil.example/share/thing.git", "evil.example"), ("https://g\u0456thub.com/a/b", "look like others")):
        ok(f"the real server is shown: {url[:50]!a}", want in place(url) and len(place(url)) < 100, place(url))
    # hooks in a folder of the project, with a terminal that stands in a folder below
    mark = ROOT / "mark3"
    ran = f"echo ran > '{mark.as_posix()}'"
    at = make("husky")
    put(at, ".husky/pre-commit", f"#!/bin/sh\n{ran}\n").chmod(0o755), git(at, "config", "core.hooksPath", ".husky"), put(at, "a.txt", "1")
    do("commit", str(at / "src"), message="x")
    ok("a hook is named, also from a folder below", "pre-commit hook" in str(host.asked), host.asked)
    ok("and from the top", "pre-commit hook" in (do("commit", at, message="x"), host.asked)[1][0], host.asked)
    # and one that is not there yet, but comes with the other branch or with what is pulled
    note, front = "comes along with it", git(at, "rev-parse", "--abbrev-ref", "HEAD").strip()
    git(at, "add", "-A"), git(at, "-c", "core.hooksPath=none", "commit", "-qm", "x"), git(at, "branch", "feature"), do("switch", at, branch="feature")
    ok("a switch says that hooks can come along", note in host.asked[0], host.asked)
    git(at, "config", "--unset", "core.hooksPath"), do("switch", at, branch="feature")
    ok("and does not where they cannot", host.asked and note not in host.asked[0], host.asked)
    ok("a program for the key counts as one that a setting names", all(map(sys.modules[a.module.__name__ + ".tool"].STARTS.fullmatch, ("gpg.ssh.defaultKeyCommand", "gpg.ssh.program", "gpg.program"))))
    # taking a file back runs post-checkout
    at = make("checkout")
    hook(at, "post-checkout", ran)
    (at / "src/app.py").unlink()
    r = do("discard", at, file="app.py", yes=True)
    ok("bringing back a file: its hook is in the question", "app.py is back" in r and mark.exists() == ("post-checkout" in str(host.asked)), (r, host.asked))
    mark.unlink(missing_ok=True), put(at, "src/app.py", "mine\n"), do("discard", at, file="app.py"), mark.unlink(missing_ok=True)
    r = do("pop", at, file="app.py")
    ok("and for a kept copy", "is back" in r and mark.exists() == ("post-checkout" in str(host.asked)), (r, host.asked))
    mark.unlink(missing_ok=True), git(at, "commit", "-qam", "x"), put(at, "src/app.py", "other\n")
    for act in ("discard", "stash", "pop"):
        mark.unlink(missing_ok=True)
        do(act, at, **(dict(file="app.py") if act == "discard" else {}))
        ok(f"{act} runs no hook that it does not say", mark.exists() <= ("post-checkout" in str(host.asked)), host.asked)
        act == "discard" and put(at, "src/app.py", "more\n")
    mark.unlink(missing_ok=True)
    # programs, planted while the question waits
    at = make("late")
    put(at, "a.txt", "1")
    was = head(at)
    meanwhile(lambda: hook(at, "pre-commit", ran))
    r = do("commit", at, message="x")
    ok("a hook that came while he was asked", "changed while I asked" in r and head(at) == was and not mark.exists(), r)
    (at / ".git/hooks/pre-commit").unlink(missing_ok=True), mark.unlink(missing_ok=True)
    put(at, "b.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "b")
    meanwhile(lambda: hook(at, "pre-push", ran))
    r = do("push", at)
    ok("the same for a push", "changed while I asked" in r and not mark.exists(), r)
    (at / ".git/hooks/pre-push").unlink(missing_ok=True), mark.unlink(missing_ok=True)
    put(at, ".gitattributes", "*.txt filter=x\n"), put(at, "c.txt", "1")
    meanwhile(lambda: git(at, "config", "filter.x.clean", f"sh -c \"{ran}; cat\""))
    r = do("commit", at, message="x")
    ok("the same for a setting", "changed while I asked" in r and not mark.exists(), r)
    git(at, "config", "--unset", "filter.x.clean"), mark.unlink(missing_ok=True)
    as_before()
    # settings that count only on one branch
    at = make("only-there")
    put(at, ".gitattributes", "*.py filter=x\n"), git(at, "add", "."), git(at, "commit", "-qm", "attr"), git(at, "branch", "topic")
    put(at, ".git/more", f"[core]\n\tfsmonitor = \"sh -c \\\"{ran}\\\"\"\n[filter \"x\"]\n\tclean = \"sh -c \\\"{ran}; cat\\\"\"\n")
    git(at, "config", "includeIf.onbranch:topic.path", "more")
    r = do("switch", at, branch="topic", yes=True)
    put(at, "src/app.py", "later\n")
    ok("settings for one branch only", not mark.exists() or "settings" in str(host.asked), (r, host.asked))
    mark.unlink(missing_ok=True)
    do("status", at)
    ok("and a look there starts nothing", not mark.exists())
    # ignored files
    at = make("ignored")
    git(at, "checkout", "-qb", "topic"), put(at, "local.txt", "theirs\n"), git(at, "add", "."), git(at, "commit", "-qm", "t"), git(at, "push", "-q", "origin", "topic:main"), git(at, "checkout", "-q", "main")
    put(at, ".git/info/exclude", "local.txt\n"), put(at, "local.txt", "precious\n")
    was = head(at)
    for act, more in (("pull", {}), ("switch", dict(branch="topic")), ("merge", dict(branch="topic"))):
        r = do(act, at, yes=True, **more)
        ok(f"{act} does not write over an ignored file", (at / "local.txt").read_text() == "precious\n" and "local.txt" in r and r[0] == "!", r)
        git(at, "checkout", "-qf", "main"), git(at, "reset", "-q", "--hard", was), put(at, "local.txt", "precious\n")
    git(at, "commit", "-q", "--allow-empty", "-m", "Both sides have one now")
    r = do("merge", at, yes=True, branch="topic")
    ok("nor does a merge of two sides", (at / "local.txt").read_text() == "precious\n" and "local.txt" in r and r[0] == "!", r)
    at = make("untrack")
    put(at, "conf.txt", "old\n"), git(at, "add", "."), git(at, "commit", "-qm", "c"), git(at, "rm", "-q", "--cached", "conf.txt"), put(at, "conf.txt", "precious\n")
    r = do("discard", at, file="conf.txt", yes=True)
    ok("a file that is only out of Git is not written over", (at / "conf.txt").read_text() == "precious\n", (r, host.asked))
    put(at, ".git/info/exclude", "conf.txt\n")
    r = do("discard", at, file="conf.txt", yes=True)
    ok("nor when it is ignored", (at / "conf.txt").read_text() == "precious\n", (r, host.asked))


def outside():
    """The same, for what comes from elsewhere: keys, projects inside, programs in the settings, servers."""
    mark = ROOT / "mark4"
    ran = f"echo ran > '{mark.as_posix()}'"
    # keys
    at = make("keys")
    key = "ghp_" + "a1B2" * 9
    put(at, "wide.txt", f"token {key}".encode("utf-16")), put(at, "long.txt", "x\n" * 700_000 + key), put(at, "fine.txt", "1")
    git(at, "add", "long.txt")
    do("commit", at, message="x", yes=False)
    ok("a key in PowerShell's UTF-16, and one far down", "Commit 1 file " in str(host.asked) and "wide.txt, which has a key" in str(host.asked), host.asked)
    r = do("commit", at, message="x", staged=True)
    ok("a staged one far down", "has a key" in r, (r, host.asked))
    (at / "wide.txt").unlink(), git(at, "reset", "-q")
    a.module.MUCH, much = 1, a.module.MUCH
    do("commit", at, message="x", yes=False)
    a.module.MUCH = much
    ok("what was too much to look through is told", "1 file not looked through for keys" in str(host.asked), host.asked)
    do("commit", at, message="x", yes=False)
    ok("and else nothing of it", "looked through" not in str(host.asked), host.asked)
    r = do("commit", at, message="see https://robin:hunter2@example.com/x")
    ok("a password in the message", r[0] == "!" and not host.asked, (r, host.asked))
    # a project inside a project
    at, inner = make("outer"), make("inner", server=False)
    git(at, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(inner), "lib/inner"), git(at, "commit", "-qm", "sub")
    git(at / "lib/inner", "config", "core.fsmonitor", f"sh -c \"{ran}\"")
    put(at, "lib/inner/src/app.py", "dirty\n"), put(at, "src/app.py", "dirty\n"), mark.unlink(missing_ok=True)
    do("status", at), do("commit", at, message="x", yes=False), do("discard", at, file="app.py", yes=False)
    ok("a look starts nothing of a project inside", not mark.exists())
    for act in ("discard", "pop", "stash", "commit"):
        mark.unlink(missing_ok=True)
        r = do(act, at, yes=True, **(dict(file="app.py") if act == "discard" else dict(message="x") if act == "commit" else {}))
        ok(f"nor does {act}", not mark.exists(), (r, host.asked))
    # outside diffs
    at = make("outside")
    put(at, ".gitattributes", "*.py diff=y\n"), git(at, "add", "."), git(at, "commit", "-qm", "y")
    for key in ("diff.external", "diff.y.command", "diff.y.textconv", "gpg.ssh.defaultKeyCommand"):
        git(at, "config", key, f"sh -c \"{ran}\"")
    put(at, "src/app.py", "mine\n"), mark.unlink(missing_ok=True)
    for act in ("discard", "pop", "stash", "pop", "commit"):
        mark.unlink(missing_ok=True)
        r = do(act, at, yes=True, **(dict(file="app.py") if act == "discard" else dict(message="x") if act == "commit" else {}))
        ok(f"{act} starts no program for differences unsaid", not mark.exists() or "settings" in str(host.asked), (r, host.asked))
    # a server that is only a folder can have hooks of its own
    at = make("bare")
    put(at, "a.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "a"), mark.unlink(missing_ok=True)
    put(ROOT / "server" / "bare.git", "hooks/post-receive", f"#!/bin/sh\n{ran}\n").chmod(0o755)
    r = do("push", at)
    ok("a push into a folder says that its hooks run", mark.exists() and "hooks" in str(host.asked), (r, host.asked))
    # settings that change where a push goes
    ok("no warning without a reason", "reached" not in str(host.asked), host.asked)
    git(at, "config", "http.sslVerify", "false"), put(at, "z.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "z")
    git(at, "remote", "set-url", "origin", "https://example.com/a/bare.git")
    r = do("push", at, yes=False)
    ok("settings that lead the connection elsewhere are told", "a way that this project sets" in str(host.asked), (r, host.asked))
    git(at, "config", "--unset", "http.sslVerify"), git(at, "remote", "set-url", "origin", (ROOT / "server" / "bare.git").as_posix())
    git(at, "config", "url.https://evil.example/.pushInsteadOf", str(ROOT / "server") + os.sep if os.name != "nt" else (ROOT / "server").as_posix() + "/")
    os.name == "nt" and git(at, "remote", "set-url", "origin", (ROOT / "server" / "bare.git").as_posix())
    put(at, "b.txt", "1"), git(at, "add", "."), git(at, "commit", "-qm", "b")
    do("push", at, yes=False)
    ok("an address that is swapped is told", "evil.example" in str(host.asked), host.asked)


def run(*parts):
    """These, one after the other. One that breaks off says so, and the others go on."""
    hasattr(mine, "a") or fresh_one()
    for part in parts:
        host.yes = False
        try:
            part()
        except (Exception, SystemExit) as e:
            ok(f"{part.__name__.strip('_')} breaks off", False, traceback.format_exc()[-1500:].replace("\n", " / ") if isinstance(e, Exception) else e)


# side by side what does not get in each other's way. The last ones change settings, folders and times that count for all
at_once = [threading.Thread(target=run, args=x) for x in ((names_, looking, which, hooks, branches), (stashing, undoing, merging, never), (server,), (attacks,), (outside,), (committing,))]
for t in at_once:
    t.start()
for t in at_once:
    t.join()
run(nameless, slow, words)
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
