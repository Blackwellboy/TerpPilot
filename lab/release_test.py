"""Releases: the notes that go out, the ZIP and its checksum, and the owner's one command, with folders on this PC standing in for GitHub. No window, no model, no internet.

    python lab/release_test.py
"""
import functools
import hashlib
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "release" / "public" if (ROOT / "release" / "public").is_dir() else ROOT        # before the export the files lie in two places
sys.path[:0] = [str(ROOT / "src" if (ROOT / "src").is_dir() else ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
import parts
import release

HOME = Path(tempfile.mkdtemp(prefix="release-"))
os.environ.update(GIT_CONFIG_GLOBAL=str(HOME / "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
(HOME / "gitconfig").write_text("[user]\nname = t\nemail = t@example.com\n[core]\nautocrlf = true\n[init]\ndefaultBranch = main\n", "utf-8")          # autocrlf, as on GitHub's Windows
good = bad = 0
VERSION, NOTES = (ROOT / "VERSION").read_text("utf-8").strip(), (PUBLIC / "CHANGELOG.md").read_text("utf-8")


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[-900:]}", flush=True)


def git(*a, at): return subprocess.run(["git", "-C", str(at), *a], capture_output=True, text=True, encoding="utf-8", check=True, creationflags=0x08000000).stdout.strip()


def stops(do, *a, **k):
    """What it says when it refuses, or '' if it does not."""
    try: do(*a, **k)
    except SystemExit as e: return str(e)
    return ""


# ---- the notes ----
wrong = release.problems(VERSION, NOTES)
check("VERSION and the real CHANGELOG.md are fit to go out", not wrong, wrong)
check("the program knows its own number", parts.version() == VERSION, parts.version())
SMALL = '## 1.2.0\n\n### New\n\n- **Ears.** It hears. Try this: "Hello, 3 of 4."\n\n### Known gaps\n\n- Some.\n\n## 1.1.9\n\n### Fixed\n\n- A thing.\n\n### Known gaps\n\n- More.\n'
check("small notes that are right", release.problems("1.2.0", SMALL) == [], release.problems("1.2.0", SMALL))
for what, version, a, b, says in [("no known gaps", "1.2.0", "### Known gaps\n\n- Some.\n", "", "'Known gaps' is missing"), ("known gaps with nothing under them", "1.2.0", "- Some.\n", "", "'Known gaps' is missing"), ("a word of advertising", "1.2.0", "It hears", "It hears seamlessly", "says nothing"),
                                  ("a number that leads nowhere", "1.2.0", "It hears", "It hears 9 of 10 words", "needs a link"), ("a place that is not filled in", "1.2.0", "It hears", "It hears @@LOCAL@@", "filled in"),
                                  ("nothing to try", "1.2.0", 'Try this: "Hello, 3 of 4."', "", "Try this"), ("notes for another version", "1.3.0", "x", "x", "top of CHANGELOG.md is about 1.2.0"),
                                  ("the older one on top", "1.2.0", "1.1.9", "1.10.0", "newest at the top"), ("a version that is no version", "1.2", "1.2.0", "1.2", "three numbers")]:
    seen = release.problems(version, SMALL.replace(a, b))
    check(f"refused: {what}", any(says in x for x in seen), seen)
check("a number with a link is fine", release.problems("1.2.0", SMALL.replace("It hears", "It hears [9 of 10 words](docs/MODELS.md)")) == [])

# ---- what it runs on: an update leaves alone what still fits, so the oldest version that fits has to be a sound one ----
packages_ask = dict(re.findall(r"(?m)^([\w.-]+)[>=]=([\d.]+)", (PUBLIC / "requirements.txt").read_text("utf-8")))
number = lambda v: (*map(int, v.split(".")), 0, 0)[:3]
SOUND = dict(aiohttp="3.14.4", anthropic="0.87", anyio="4.14.2", mcp="1.30", pillow="13", pypdf="7.2", certifi="2026.10.18", cryptography="50", filelock="4.3", fsspec="2026.6", httpcore2="2.10", httpx2="2.12", idna="3.15", multidict="6.9.1", protobuf="6.33.5", PyJWT="2.15", starlette="1.3.1",
             **{"pydantic-settings": "2.14.2", "python-dotenv": "1.2.2", "python-multipart": "0.0.31"})         # from here on without a published hole in what is used here, on 2026-12-25
old_ones = {n: packages_ask.get(n) for n, v in SOUND.items() if number(packages_ask.get(n, "0")) < number(v)}
check("requirements.txt lets no package stay that is older than its last security correction", not old_ones, old_ones)

# ---- the ZIP ----
top, out = HOME / "tree", HOME / "out"
for n in release.WHOLE | {".github/workflows/release.yml"}:
    (top / n).parent.mkdir(parents=True, exist_ok=True); (top / n).write_text(f"{n}\n", "utf-8", newline="\n")
for n in ("get.ps1", ".gitattributes"): shutil.copyfile(PUBLIC / n, top / n)
(top / "VERSION").write_text("1.2.0\n"); (top / "CHANGELOG.md").write_text(SMALL.replace("It hears.", "It [hears](docs/MODELS.md), see [this](https://example.com/a)."), "utf-8")
git("init", "-q", at=top); git("add", ".", at=top); git("commit", "-qm", "one", at=top)
version, path = release.make(top, out)
sums = (out / "SHA256SUMS.txt").read_bytes().decode()
check("the checksum is the ZIP's", sums == f"{hashlib.sha256(path.read_bytes()).hexdigest()} *TerpPilot-1.2.0.zip\n", sums)
looks = re.search(r"\[regex\]::Match\(.*?, '(\(\?m\).+?)'\)", (PUBLIC / "get.ps1").read_text("utf-8"))[1]
check("get.ps1 can read it", (m := re.search(looks, sums)) and m[2] == "1.2.0", looks)
with zipfile.ZipFile(path) as z:
    check("Windows line ends for PowerShell and cmd, and nothing else is changed", b"\r\n" in z.read("TerpPilot/get.ps1") and z.read("TerpPilot/start.cmd").endswith(b"\r\n") and z.read("TerpPilot/VERSION") == b"1.2.0\n", z.read("TerpPilot/VERSION"))
notes = (out / "notes.md").read_text("utf-8")
check("who has a version from before 0.5.0 learns that only update.cmd brings a new one", "(from 0.5.0 on)" in notes.split("\n")[0] and "before 0.5.0 only that" in NOTES.split("\n## ")[0], (notes[:200], NOTES[:300]))
check("links in the notes lead to that release, and those to other places stay", "](https://github.com/OnlyTerp/TerpPilot/blob/v1.2.0/docs/MODELS.md)" in notes and "](https://example.com/a)" in notes and "1.1.9" not in notes, notes)
(top / "src/app.py").write_text("half done\n")
check("something is not committed: refused", "src/app.py" in stops(release.make, top, out))
git("checkout", "-q", "src/app.py", at=top)
git("rm", "-q", "--cached", "get.ps1", at=top); git("commit", "-qm", "without", at=top)
check("a part is missing: refused", "get.ps1" in stops(release.make, top, out))
git("reset", "-q", "--hard", "HEAD~1", at=top)

# ---- the one command ----
hub, site = HOME / "hub.git", HOME / "site"
site.mkdir(); subprocess.run(["git", "init", "-q", "--bare", str(hub)], check=True, creationflags=0x08000000)
git("remote", "add", "origin", str(hub), at=top); git("push", "-q", "origin", "main", at=top)
(top / "README.md").write_text("two\n"); git("commit", "-qam", "two", at=top)
one, two = git("rev-parse", "HEAD~1", at=top), git("rev-parse", "HEAD", at=top)


class Site(http.server.SimpleHTTPRequestHandler):
    """GitHub, from outside. The second time somebody asks for a release whose tag has arrived, it is there."""
    asked, spoil, main_then, extra = 0, False, None, None

    def do_GET(self):
        tags = git("tag", at=hub).split()
        if "v1.2.0" in tags:
            Site.asked += 1
            if Site.asked == 2:
                Site.main_then = git("rev-parse", "main", at=hub)
                git("checkout", "-q", "v1.2.0", at=top); release.make(top, site / "releases/download/v1.2.0"); git("checkout", "-q", "main", at=top)
                if Site.spoil: (site / "releases/download/v1.2.0/TerpPilot-1.2.0.zip").write_bytes(b"something else")
                if Site.extra:
                    at = site / "releases/download/v1.2.0"; made = at / "TerpPilot-1.2.0.zip"; Site.extra(made); (at / "SHA256SUMS.txt").write_text(f"{hashlib.sha256(made.read_bytes()).hexdigest()} *{made.name}\n")
        super().do_GET()

    def log_message(self, *_): pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=str(site)))
threading.Thread(target=server.serve_forever, daemon=True).start()
questions = []


def go(answer="yes", most=1):
    def ask(q):
        questions.append(q)
        if answer is None: raise EOFError
        return answer
    return stops(release.publish, top, f"http://127.0.0.1:{server.server_port}", ask, .05, most)


def there(): return git("tag", at=hub), git("rev-parse", "main", at=hub)


for answer in "", "no", "y", None:
    said = go(answer)
    check(f"{answer!r} is not a yes: nothing goes out", "Nothing went out" in said and there() == ("", one), (said, there()))
git("checkout", "-qb", "side", at=top)
check("not from another branch", "This is the branch side" in go() and there() == ("", one)); git("checkout", "-q", "main", at=top)
Site.spoil = True
said = go()
check("a ZIP that does not fit its checksum: main stays where it was", "do not belong together" in said and there() == ("v1.2.0", one), (said, there()))
Site.spoil = False


def not_from_here(change):
    """The published ZIP is changed, and its checksum with it."""
    Site.extra, Site.asked = change, 0; shutil.rmtree(site / "releases", ignore_errors=True); said = go(); Site.extra = None; return said


def one_more(made):
    with zipfile.ZipFile(made, "a") as z: z.writestr("TerpPilot/src/more.py", "")


def one_other(made):
    with zipfile.ZipFile(made) as z: had = [(i.filename, z.read(i)) for i in z.infolist()]
    with zipfile.ZipFile(made, "w") as z: [z.writestr(n, b"other\n" if n == "TerpPilot/README.md" else raw) for n, raw in had]


for change, name in (one_more, "src/more.py"), (one_other, "README.md"), (lambda made: made.write_bytes(b"no zip"), "VERSION"):
    said = not_from_here(change); check(f"a ZIP that is not this commit, with a checksum that fits it: main stays, and {name} is named" if name != "VERSION" else "no ZIP at all, with a checksum that fits it: main stays", "not what this commit holds" in said and (name in said or name == "VERSION") and there() == ("v1.2.0", one), (said, there()))
Site.asked = 0; shutil.rmtree(site / "releases")
asked = len(questions)
said = go(most=0)
check("GitHub is not finished: it says so, and main stays", "Not published yet" in said and there()[1] == one, said)
said = go()
check("run again: it goes on without asking twice, and brings main up", said == "" and there() == ("v1.2.0", two) and len(questions) == asked, (said, there()))
check("  main moved only after the release was there", Site.main_then == one, Site.main_then)
check("run once more: nothing happens", go() == "" and there() == ("v1.2.0", two) and len(questions) == asked)
(top / "README.md").write_text("three\n"); git("commit", "-qam", "three", at=top)
check("another commit under the same number: refused", "went out already" in (said := go()) and there() == ("v1.2.0", two), said)
(top / "VERSION").write_text("1.1.9\n"); (top / "CHANGELOG.md").write_text(SMALL[SMALL.index("## 1.1.9"):]); git("commit", "-qam", "older", at=top)
check("a lower number than what is out: refused", "would be older" in (said := go()) and there() == ("v1.2.0", two), said)
git("reset", "-q", "--hard", one, at=top); (top / "README.md").write_text("else\n"); git("commit", "-qam", "else", at=top)
check("GitHub has work that is not in here: refused", "git pull" in (said := go()) and there() == ("v1.2.0", two), said)
server.shutdown()

shutil.rmtree(HOME, onerror=lambda do, path, _: (os.chmod(path, 0o666), do(path)))
print(f"\n{good} of {good + bad}"); sys.exit(bool(bad))
