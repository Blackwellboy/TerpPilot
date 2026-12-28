"""A new version of the program itself: looked for, told about, checked, put in place, and taken back. The releases come from a server of this test on 127.0.0.1, and what is replaced is a small
program that only says which version it is, with the real start.py, swap.py and a Python environment of its own. No model, no window, nothing from the internet.

    python lab/renew_test.py [part ...]         parts: words download look news stage leaving switch cut trouble git session
"""
import contextlib, hashlib, http.server, io, json, os, queue, re, shutil, subprocess, sys, tempfile, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest import mock
OUT = Path(tempfile.mkdtemp(prefix="renew-", dir=os.environ.get("TERPPILOT_OUT") or None)); os.environ["TERPPILOT_SETUP"] = str(OUT / "setup.toml")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import parts, pc, privacy, reflex, renew, swap, tongue
CODE = Path(swap.__file__).resolve().parent; START = next(p for p in (CODE / "release/public/src/start.py", CODE / "start.py") if p.exists())
CLOUD = '[brain]\nuse="claude"\n[voice]\nuse="none"\n[ears]\nuse="off"\n[addons]\nuse=["privacy","renew"]\n'
(OUT / "setup.toml").write_text(CLOUD); HIDE = 0x08000000; failed = []


def check(name, ok, seen=""): print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   | {seen!r}"[:900]), flush=True); ok or failed.append(name)
def until(test, wait=20):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.02)
    return r
def says(f, *a):
    try: return f(*a)
    except pc.Trouble as e: return f"Trouble: {e}"


# ---- a program with versions ----
APP = '''import os, sys, time
from pathlib import Path
import one, two, three, swap
root = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    here = {n: getattr(m, "V") for n, m in dict(one=one, two=two, three=three).items()}; here["VERSION"] = (root / "VERSION").read_text("utf-8").strip()
    if HOW == "crash": raise RuntimeError("this one is broken")
    with open(root / "data/ran.txt", "a", encoding="utf-8") as f: f.write(" ".join(sorted(set(here.values()))) + "\\n")
    if HOW == "silent": time.sleep(120)
    swap.up(root / ".update", here["VERSION"])
'''
DOCTOR = '''import json, sys, os
bad = HEALTH
print(json.dumps({"ok": not bad, "checks": [{"name": "Signed in to Claude", "ok": False, "needed": True, "seen": "no"}, {"name": "Text recognition", "ok": not bad, "needed": True, "seen": "it is gone"}]})); sys.exit(1)
'''
def release(version, how="up", health="False", **more):
    """name -> text of all files of a version."""
    f = {"VERSION": f"{version}\n", "README.md": f"This is {version}\n", "docs/same.md": "the same in all\n", "docs/Grüße.md": f"Umlaute {version}\n", "requirements.txt": "numpy>=1\n", "src/shell/package.json": '{"devDependencies": {"electron": "1.0"}}',
         "CHANGELOG.md": NEWS, "src/app.py": APP.replace("HOW", repr(how)), "src/doctor.py": DOCTOR.replace("HEALTH", health), "src/start.py": START.read_text("utf-8"), "src/swap.py": (CODE / "swap.py").read_text("utf-8")}
    for n in ("one", "two", "three"): f[f"src/{n}.py"] = f'V = "{version}"\n'
    f[f"src/only_{version.replace('.', '_')}.py"] = "x = 1\n"
    return {k: v for k, v in (f | more).items() if v is not None}
NEWS = '''# What is new

## 0.3.1

### New

- **Counting out loud.** Say names and numbers, and each goes into its row. Doubts wait. Try this: "Let me count into this table."
- **Pictures made small.** Mark them and say so. Try this: "Make these small enough to send."
- **Rename photos by date.** It reads [the date](docs/x.md) in `EXIF`. Try this: "Sort my photos by month."

### Fixed

- A full list no longer stops it.

### Known gaps

- Some.

## 0.3.0

### New

- **Your day.** Paste your calendar's address once. It only reads it. Try this: "What does my day look like?"

## 0.2.0

### New

- **The very old thing.** It is old.
'''
def pack(files, top="TerpPilot/"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files.items(): z.writestr(top + n, t)
    return b.getvalue()


# ---- GitHub, as far as it is needed ----
SITE, GOT, SEEN = {}, [], []            # address -> bytes, a number for an error, or an address to go to
class Hub(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        GOT.append(self.path); SEEN.append(dict(self.headers)); a = SITE.get(self.path, 404)
        if callable(a): a = a()
        if isinstance(a, str): self.send_response(302); self.send_header("Location", a); self.send_header("Content-Length", "0"); return self.end_headers()
        self.send_response(a if isinstance(a, int) else 200); body = b"" if isinstance(a, int) else a[0] if isinstance(a, tuple) else a
        self.send_header("Content-Length", str(a[1] if isinstance(a, tuple) else len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *_): pass
def serve(handler=Hub): s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler); threading.Thread(target=s.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{s.server_port}"
HUB, OTHER = serve(), serve(); renew.SITE, renew.NOTES, renew.STORES = HUB + "/OnlyTerp/TerpPilot", HUB + "/raw", (HUB + "/store/",)
def publish(version, data=None, sums=None, newest=True, **k):
    """A release as GitHub has it: the short address leads to the long one, and that to where the files are kept."""
    data, base = data if data is not None else pack(release(version, **k)), "/OnlyTerp/TerpPilot/releases/"; name = f"TerpPilot-{version}.zip"
    SITE[f"/store/{version}.zip"], SITE[f"/store/{version}.txt"] = data, sums if sums is not None else f"{hashlib.sha256(data).hexdigest()} *{name}\n".encode()
    SITE[f"{base}download/v{version}/{name}"], SITE[f"{base}download/v{version}/SHA256SUMS.txt"], SITE[f"/raw/v{version}/CHANGELOG.md"] = f"{HUB}/store/{version}.zip", f"{HUB}/store/{version}.txt", NEWS.encode()
    if newest: SITE[f"{base}latest/download/SHA256SUMS.txt"] = f"{HUB}{base}download/v{version}/SHA256SUMS.txt"
def fresh(newest="0.3.1", **k): SITE.clear(); GOT.clear(); SEEN.clear(); publish("0.3.0", newest=False); publish(newest, **k)


# ---- a copy that is installed ----
VENV = OUT / "venv"
def install(name, version="0.3.0", files=None):
    if not VENV.exists(): subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(VENV)], check=True, creationflags=HIDE)
    root = OUT / name; shutil.rmtree(root, ignore_errors=True); lay(root, files or release(version)); shutil.copytree(VENV, root / ".venv"); lay(root, {"data/memory.md": "He has a dog\n", "data/settings.json": "{}", "addons/mine.py": "x = 'his'\n"}); return root
def lay(root, files):
    for n, t in files.items(): (root / n).parent.mkdir(parents=True, exist_ok=True); (root / n).write_bytes(t.encode() if isinstance(t, str) else t)
def ran(root): p = root / "data/ran.txt"; return p.read_text("utf-8").splitlines() if p.exists() else []
def start(root, wait=60): return subprocess.run([str(root / ".venv/Scripts/pythonw.exe"), "-E", str(root / "src/start.py")], cwd=root, timeout=wait, creationflags=HIDE, env={k: v for k, v in os.environ.items() if k != "TERPPILOT_SETUP"}).returncode
def whole(root, version, **k): return [n for n, t in release(version, **k).items() if not (root / n).exists() or (root / n).read_text("utf-8") != t]
def is_(root, version): other = "0.3.1" if version == "0.3.0" else "0.3.0"; return not whole(root, version) and not (root / f"src/only_{other.replace('.', '_')}.py").exists()
def his(root): return (root / "data/memory.md").read_text() == "He has a dog\n" and (root / "addons/mine.py").read_text() == "x = 'his'\n"


class Him:
    """The app around it. The real renew.Renew works with this, and he says yes or no."""
    engaged = False
    def __init__(self, root, yes=True, live=False):
        self.root, self.yes, self.live, self.cards, self.pushed, self.logs, self.said, self.addons = root, yes, live, [], [], [], [], {}
        self.data = root / "data" if root else OUT / "nowhere"; self.data.mkdir(parents=True, exist_ok=True); self.s = Fake(speaking=False, playing=False, real=False, terppilot=1, head=None, jobs=queue.Queue(), drafting=False); self.terppilot = Fake(guest=None, check=self.check); self.halt = False
        renew.ROOT = root; self.old = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], creationflags=HIDE); parts.version = lambda: (root / "VERSION").read_text().strip() if root else "0.3.0"
        self.r = renew.Renew(self)
    def check(self):
        if self.halt: raise RuntimeError("stopped")
    def approve(self, what, item): self.cards.append((what, item)); return self.yes
    def push(self, **m): self.pushed.append(m); m["t"] == "renewed" and self.old.kill()           # the app ends
    def log(self, *_, **k): self.logs.append(k)
    def say(self, text): self.said.append(text)
    def ask(self, text, wait=0):
        step = self.r.quick(reflex.plain(text))
        if wait:            # the minute it waits for the new one is shorter here
            real = swap.mark; m = mock.patch.object(swap, "mark", lambda home, plan, **new: real(home, plan, **(new | (dict(wait=wait) if "wait" in new else {}))))
        else: m = mock.patch.object(self, "live", self.live)
        with m, mock.patch.object(renew.os, "getpid", lambda: self.old.pid): return says(self.r.serve, step) if step else None
    def end(self): self.r.close(); self.old.kill()
def over(root): return until(lambda: (swap.read(root / ".update") or {}).get("state") in ("done", "back"), 60) and until(lambda: not swap.busy(root / ".update"), 30)


def words():
    h = Him(None); r = h.r
    def act(t): h.asked = t; return (r.quick(reflex.plain(t)) or {}).get("act")
    for said in ("Is there a new version?", "Are you up to date?", "Is there an update for you?", "What version are you?", "Check for a new version of yourself", "Do you have a newer version?", "Is TerpPilot up to date?"): check(f"looks: {said}", act(said) == "look", act(said))
    for said in ("What's new?", "What is new in this version?", "What's new in the new version?", "What changed in the last update?", "Tell me what's new in TerpPilot"): check(f"tells: {said}", act(said) == "news", act(said))
    for said in ("Update yourself", "Update yourself now please", "Update TerpPilot", "Can you update yourself to the newest version?", "Get the new version of yourself", "Hey, upgrade yourself"): check(f"updates: {said}", act(said) == "update", act(said))
    for said in ("Update everything", "Update Chrome", "Update it", "Install it", "Update the total in C7", "Update", "Scroll down, TerpPilot", "What's new on X?", "What's new from Sam?", "What needs updating?", "Is there a new version of VLC?", "Is Chrome up to date?", "Is there an update for my graphics card?", "Don't update yourself",
                 "He said update yourself", "Update yourself on the news", "Write update yourself", "Install the new version", "Check for updates", "What version is this?", "What's new in version 3.13?"): check(f"is not about this: {said}", act(said) is None, act(said))
    more = [(r.quick(reflex.plain(t)) or {}).get("more") for t in ("What's new", "Is there a new version", "Update yourself")]; check("he may go on with \"in this document\" or \"of Blender\", so those two wait for the end of the sentence", more == [True, True, None], more)
    r.told_at = time.monotonic(); check("right after it told him of one, \"update\" and \"install it\" are enough", act("Update") == act("Install it") == "update"); r.told_at -= 200; check("and two minutes later they are not", act("Install it") is None)
    for code, look, news, update in (("de", "Gibt es eine neue Version von dir?", "Was ist neu in dieser Version?", "Aktualisiere dich"), ("es", "¿Hay una nueva versión?", "¿Qué hay de nuevo en esta versión?", "Actualízate"), ("fr", "Y a-t-il une nouvelle version ?", "Quoi de neuf dans cette version ?", "Mets-toi à jour"),
                                     ("pt", "Tem uma nova versão?", "O que há de novo nesta versão?", "Atualize-se"), ("it", "C'è una nuova versione?", "Cosa c'è di nuovo in questa versione?", "Aggiornati")):
        tongue.use(code)
        try: got = [act(tongue.en(x)) for x in (look, news, update)]
        finally: tongue.use("en")
        check(f"in {code} as well", got == ["look", "news", "update"], got)
    seen = []; busy = Fake(jobs=[Fake(state="working")]); app = Fake(live=True, addons=dict(media=busy), approve=lambda what, item: seen.append(item) and False); me = Fake(home=OUT / "none", at_work=threading.Lock(), clone=lambda: False, ask=mock.Mock(return_value=("99.0.0", "")), host=app)
    with mock.patch.object(renew, "ROOT", OUT), mock.patch.object(renew.swap, "read", lambda home: None):
        for state, addons in (("working", dict(media=busy)), ("done", dict(media=busy)), ("done", {})): busy.jobs[0].state, app.addons = state, addons; renew.Renew.update(me)
    check("a video in the making is named in the question; one that is done is not", ["The video or file I am still making stops, and you have to ask for it again. Your settings" in x for x in seen] == [True, False, False], seen)
    import programs; twelve = programs.Job(None, "update", [dict(id=f"Practice.{n}", name=f"Practice {n}") for n in range(12)]); app.addons = dict(media=busy, programs=Fake(jobs=[twelve])); busy.jobs[0].state = "working"
    with mock.patch.object(renew, "ROOT", OUT), mock.patch.object(renew.swap, "read", lambda home: None):
        for twelve.state, twelve.at, twelve.halted in (("working", 3, False), ("queued", 0, False), ("working", 12, False), ("working", 3, True), ("stopped", 3, False)): renew.Renew.update(me)
    check("each update checks for a release at his request", me.ask.call_args_list == [mock.call(requested=True)] * len(seen), me.ask.call_args_list)
    check("programs he said yes to and that have not begun are named as well; not the last one, nor what he stopped", ["ask for it again. The program I am on now finishes, but the others I have not begun stay as they are, and you have to ask for them again. Your settings" in x for x in seen[3:]] == [True, True, False, False, False], seen[3:])
    twelve.home, twelve.halted, began = Fake(closed=False, host=Fake(log=lambda *a, **k: None, push=lambda **m: None)), False, []; twelve.go, twelve.look = lambda row, lead: began.append((row["id"], twelve.at)) or setattr(twelve.home, "closed", len(began) == 3) or 0, lambda row, code: ""; twelve.run()
    check("  a job knows how many of them it has begun with", began == [(f"Practice.{n}", n + 1) for n in range(3)] and twelve.at == 3, (began, twelve.at))
    for code in tongue.ALL:
        tongue.use(code)
        try: got = tongue.about(seen[3])
        finally: tongue.use("en")
        check(f"  in {code} as well", len(got.split(". ")) == 6 and not set(got.split(". ")) & set(seen[3].split(". ")), got)


def download():
    fresh(); v, sha = renew.newest(); files = renew.fetch(v, sha); check("a good release: its version, its sum and its files", v == "0.3.1" and files["VERSION"] == b"0.3.1\n" and "docs/Grüße.md" in files, (v, list(files)[:3]))
    sent = [{k.casefold(): v for k, v in h.items()} for h in SEEN]; check("what it sends: the address, and nothing about him", all(set(h) <= {"host", "user-agent", "accept-encoding", "connection"} and h["user-agent"] == "TerpPilot" for h in sent), sent[0])
    base = "/OnlyTerp/TerpPilot/releases/"; z = f"{base}download/v0.3.1/TerpPilot-0.3.1.zip"; whole_ = SITE["/store/0.3.1.zip"]
    def bad(name, says_, f=lambda: renew.fetch(*renew.newest())): t = time.time(); r = says(f); check(name, isinstance(r, str) and says_ in r and time.time() - t < 25, r)
    SITE["/store/0.3.1.zip"] = whole_[:900] + bytes([whole_[900] ^ 1]) + whole_[901:]; bad("one byte is wrong", "its checksum is another one")
    SITE["/store/0.3.1.zip"] = whole_[:-500], len(whole_); bad("the download breaks off", "broke off")
    fresh(data=whole_[:2000]); bad("a ZIP that is broken, with the right sum", "is broken")
    fresh(data=b"MZ no zip"); bad("no ZIP at all, with the right sum", "is broken")
    fresh(); SITE[f"{base}latest/download/SHA256SUMS.txt"] = 404; bad("a release without its checksum", "shows no checksum")
    fresh(); k = f"{base}latest/download/SHA256SUMS.txt"; was = SITE[k]; SITE[k] = 404; threading.Timer(1.5, SITE.__setitem__, (k, was)).start(); r = says(renew.newest); check("GitHub's way to it leads nowhere for a moment: it looks once more", r[0] == "0.3.1", r)
    fresh(sums=b"<html>please sign in to this network</html>"); bad("a hotel's sign-in page instead", "no list of checksums")
    fresh(); SITE[f"{base}latest/download/SHA256SUMS.txt"] = 503; bad("GitHub has trouble", "error, 503")
    for where, to in (("another server", OTHER + "/store/0.3.1.zip"), ("another project", HUB + "/Somebody/Else/releases/download/v0.3.1/x.zip"), ("a way around", HUB + "/OnlyTerp/TerpPilot/releases/../../../Somebody/x.zip"), ("the same, hidden", HUB + "/store/%2e%2e/x.zip")):
        fresh(); SITE[z] = to; GOT.clear(); bad(f"sent on to {where}: it ends there", "sent on to another address")
    fresh(); SITE[z] = "file:///C:/Windows/win.ini"; bad("sent on to a file on this PC", "error, 302")
    check("  and that other address was never asked", not [p for p in GOT if "x.zip" in p or p.startswith("/store/0.3.1.zip")], GOT)
    for name in ("../evil.py", "src/../../evil.py", "data/settings.json", "DATA/x", ".venv/x.py", "C:/evil.py", "src/a.py:stream", "/evil.py", "src/con. "):
        fresh(data=pack(release("0.3.1") | {name: "x"})); bad(f"a file called {name!r} in it: nothing of it is taken", "do not belong")
    fresh(data=pack(release("0.3.1"), top="")); bad("no folder of its own in it", "do not belong")
    check("the real addresses are GitHub's, with https", [re.search(rf'^{n} = "(https://[a-z.]+/OnlyTerp/TerpPilot)"$', (CODE / "renew.py").read_text("utf-8"), re.M) is not None for n in ("SITE", "NOTES")] == [True, True])


def look():
    root = install("look"); fresh(); h = Him(root); h.r.daily(); n = len(GOT); line = [m for m in h.pushed if m["t"] == "news"]
    check("the look of the day: one line for the panel, not a word and no card", n and line == [dict(t="news", now="0.3.0", to="0.3.1")] and not h.said and not h.cards and len(h.pushed) == 1, h.pushed)
    for _ in range(5): h.r.daily()
    check("no second one that day", len(GOT) == n, GOT)
    h2 = Him(root); h2.r.daily(); check("nor after a restart", len(GOT) == n)
    d = json.loads((root / "data/news.json").read_text()); (root / "data/news.json").write_text(json.dumps(d | dict(looked=time.time() - 86500))); h2.r.daily(); check("but the day after", len(GOT) == 2 * n, GOT)
    (root / "data/news.json").write_text(json.dumps(d | dict(looked=time.time() + 9e6))); h2.r.daily(); check("a clock that was wrong does not end it for ever", len(GOT) == 3 * n)
    for bad in ("", "[1]", "{"): (root / "data/news.json").write_text(bad); check(f"a damaged note about it is no trouble: {bad!r}", h2.r.kept() == {})
    GOT.clear(); (root / "data/news.json").unlink(); (root / "data/settings.json").write_text('{"news": false}'); h2.r.daily(); check("switched off: nothing goes out", not GOT, GOT)
    read = Path.read_text
    def held(path, *a, **k):
        if path.name == "settings.json": raise PermissionError
        return read(path, *a, **k)
    with mock.patch.object(Path, "read_text", held): h2.r.daily()
    check("  also while another program holds the settings", not GOT, GOT); GOT.clear(); (root / "data/news.json").unlink(missing_ok=True)
    (root / "data/settings.json").write_text("{}")
    with mock.patch.object(parts, "stays", lambda: True): h2.r.daily()
    check("every part on this PC: nothing goes out by itself", not GOT, GOT); r = h2.ask("Is there a new version?"); check("  and it looks when he asks", GOT and r == 'Yes, 0.3.1 is out, and you are on 0.3.0. Say "what\'s new" or "update yourself".', r)
    h3 = Him(root); (root / "data/news.json").unlink()
    with mock.patch.object(renew, "SITE", "http://127.0.0.1:9/x"):
        h3.r.daily(); check("without internet: silent", not h3.pushed and not h3.said and h3.logs, (h3.pushed, h3.said)); r = h3.ask("Is there a new version?"); check("  and when he asks, it says so, and which one he has", r == "Trouble: I could not reach GitHub. You are on 0.3.0", r)
    publish("0.3.0"); r = h3.ask("are you up to date"); check("the newest is what he has", r == "You are on 0.3.0, and that is the newest." and h3.pushed[-1]["to"] == "", (r, h3.pushed)); r = h3.ask("update yourself"); check("  and an update asks him nothing", "that is the newest" in r and not h3.cards, r)
    publish("0.2.9"); r = h3.ask("update yourself"); check("an older one is never put in", "that is the newest" in r and not h3.cards, r); publish("0.10.0"); r = h3.ask("is there a new version"); check("0.10 is newer than 0.9 and 0.3", r.startswith("Yes, 0.10.0"), r)
    r = Him(None).ask("update yourself"); check("a copy that was not installed is left alone", r == "This copy was not installed from a release, so I leave it alone.", r)
    for x in (h, h2, h3): x.end()


def news():
    root = install("news"); fresh(); h = Him(root); r = h.ask("what's new"); check("what is new in the one he does not have, and only that", r.startswith("In 0.3.1, which you do not have yet: Counting out loud: Say names and numbers, and each goes into its row. Try \"Let me count into this table.\"") and "very old" not in r and "Your day" not in r and r.count("Try ") == 3, r)
    check("nothing of how it is written stays", not re.search(r"[*`\[\]]|\.md", r), r); (root / "data/calls").mkdir(); line = lambda g: json.dumps(dict(kind="trace", goal=g)) + "\n"
    (root / "data/calls/a.jsonl").write_text("broken\n" + line("sort the photos of July") + line("send these photos to Sam") + line("show my photos"), "utf-8"); r = h.ask("what's new"); check("what he uses comes first", r.split(": ")[1] == "Rename photos by date", r)
    (root / "data/calls/a.jsonl").write_text(json.dumps(dict(kind="trace", goal="a line\u2028end"), ensure_ascii=False) + "\n" + line("sort the photos of July") + line("send these photos to Sam"), "utf-8"); n = h.r.used(); check("a request with another kind of line end in it does not hide the later ones", n["photos"] == 2, n)
    many = "## 0.3.1\n\n### New\n" + "".join(f"- **Thing {i}.** It does thing number {i} for you. Try this: \"Do {i}\"\n" for i in range(40)); SITE["/raw/v0.3.1/CHANGELOG.md"] = many.encode(); r = h.ask("what's new"); check("of forty lines he hears three", r.count("Try ") == 3 and len(r) < 400, r)
    SITE["/raw/v0.3.1/CHANGELOG.md"] = 404; r = h.ask("what's new"); check("the notes did not come: what the version he has can do", r.startswith("In 0.3.0, the version you have: Your day:"), r)
    publish("0.3.0"); r = h.ask("what's new"); check("up to date: the same", r == 'In 0.3.0, the version you have: Your day: Paste your calendar\'s address once. Try "What does my day look like?"', r)
    (root / "CHANGELOG.md").unlink(); r = h.ask("what's new"); check("no notes at all: it says where they are", "on the project's page on GitHub" in r, r); h.end()


def stage():
    root = install("Terps Büro ü (neu)"); fresh(); h = Him(root, yes=False, live=True); r = h.ask("update yourself"); what, item = h.cards[0]
    check("one card: from which to which, how long, that the call ends", what == "Update TerpPilot from 0.3.0 to 0.3.1" and "a minute or two" in item and "Your call ends" in item and "0.3.0 comes back" in item, h.cards); check("a no changes nothing and gets nothing", r == "Okay, I stay on 0.3.0." and not (root / ".update").exists() and not [g for g in GOT if g.endswith(".zip")], (r, GOT)); h.live = False
    check("its buttons are named after it", __import__("effects").own(what) == dict(yes="Update", no="Don't update"), __import__("effects").own(what)); h.yes = True
    def left(name, want, **k):
        r = h.ask("update yourself"); check(name, want in str(r) and not (root / ".update").exists() and is_(root, "0.3.0") and h.old.poll() is None, r)
    fresh(health="True"); left("the new one fails its health check: it stays on the old one and says why", "Text recognition, it is gone"); check("  what is missing here already is not held against it", "Signed in" not in str(says(h.r.serve, h.r.quick("update yourself"))))
    fresh(**{"src/two.py": "V = (\n"}); left("the new one cannot be loaded", "SyntaxError"); fresh(**{"requirements.txt": "numpy>=2\n"}); left("it needs other packages: update.cmd does that", "run update.cmd"); fresh(**{"src/swap.py": None}); left("a part that every release has is missing", "src/swap.py is missing")
    fresh(**{"VERSION": "9.9.9\n"}); left("it says it is another version", "another version"); fresh()
    with mock.patch.object(shutil, "disk_usage", lambda p: Fake(free=1000)): left("too little room: it says how much it takes", "too little room")
    def full(fd): raise OSError(28, "No space left on device")
    with mock.patch.object(renew.os, "fsync", full): left("the disk gets full on the way", "the disk is full")
    with open(root / "src/two.py", "rb"): left("another program holds a file: it says which, before anything is closed", "src/two.py is open in another program")
    h.halt = True; r = None
    try: h.ask("update yourself")
    except RuntimeError as e: r = str(e)
    check("stop, while it gets it: nothing stays", r == "stopped" and not (root / ".update").exists() and is_(root, "0.3.0"), r); h.halt = False
    for who, step, guest in (("the planner", dict(do="renew", act="update"), None), ("another program", privacy.Sure(do="renew", act="update"), Fake())):
        GOT.clear(); n = len(h.cards); h.terppilot.guest = guest; r = says(h.r.serve, step); check(f"{who} cannot start it", "only the user's own words" in r and not GOT and len(h.cards) == n, r); h.terppilot.guest = None
    h.addons["habits"] = Fake(busy=lambda: True, runs="mornings"); GOT.clear(); r = says(h.r.serve, h.r.quick("update yourself")); check("a routine cannot either", "only the user's own words" in r and not GOT, r); h.end()


def leaving():
    h, none, one, waits = Him(None), queue.Queue(), queue.Queue(), []; one.put(1)
    def closes(goes_on):
        """The second in which it closes, by a clock that costs no time. goes_on: second -> does he dictate or talk, what is being thought about, what is in line, and is there text on the bar that he has not sent."""
        now = [0.0]; h.pushed.clear()
        def sleep(n): now[0] += n; h.engaged, h.s.head, h.s.jobs, h.s.drafting = (*goes_on(now[0]), False)[:4]
        with mock.patch.object(renew, "time", Fake(time=lambda: now[0], sleep=sleep)): h.r.leave()
        return now[0] if h.pushed == [dict(t="renewed")] else -1
    t = closes(lambda t: (False, None, none)); check("nothing goes on: it closes once the answer can have begun", 1.4 < t < 1.8, t); t = closes(lambda t: (t < 40, None, none)); check("he dictates while it gets the new one: that is finished first", 41 < t < 42, t)
    t = closes(lambda t: (9.6 < t < 20, Fake(idle=False) if t < 5 else None, one if 5.4 < t < 9 else none)); check("  what he asked for meanwhile as well, also in the moments when nothing shows", 21 < t < 22, t)
    t = closes(lambda t: (False, None, one if 30 < t < 35 else none, t < 30)); check("  and what he is typing: he can finish it, send it, and it is done", 36 < t < 37, t)
    forgot = closes(lambda t: (False, None, none, True)); check("  words he left there hold it up for ten minutes at most", 599 < forgot < 601, forgot)
    t = closes(lambda t: (False, Fake(idle=True), none)); check("  reading the window ahead is nothing he asked for", 1.4 < t < 1.8, t); most = closes(lambda t: (True, None, none)); check("  and after ten minutes it closes all the same", 599 < most < 601, most); h.end()
    home = OUT / "patient/.update"; home.mkdir(parents=True); swap.write(home / "plan.json", json.dumps(dict(state="ready", pid=0, files=[], gone=[], fresh=[])))
    with mock.patch.object(swap, "ended", lambda pid, wait: waits.append(wait)): swap.run(home)
    check("the switch waits longer than that", waits and waits[0] > most + 60 and swap.read(home)["why"] == "I did not close in time", (waits, most))


def switch():
    root = install("Terps Büro ü ß"); fresh(); lay(root, {"README.md": "my own words\n", "docs/same.md": "mine too\n", "src/mine.py": "y = 1\n"}); h = Him(root); t = time.time(); r = h.ask("update yourself")
    check("it comes, is checked, and it says so before it closes", r.startswith("0.3.1 is here and passed its check. I close now and come back as 0.3.1.") and is_old(root), r); check("the old one ends, the new one starts by itself", until(lambda: ran(root) == ["0.3.1"], 60), ran(root)); over(root); took = time.time() - t
    left = whole(root, "0.3.1"); check("all files are the new version's, but the one that only he changed", left == ["docs/same.md"] and (root / "docs/same.md").read_text() == "mine too\n" and not (root / "src/only_0_3_0.py").exists(), left)
    check("his change in a file that is new as well is kept aside, and he hears where", (root / "data/changed/0.3.0/README.md").read_text() == "my own words\n" and "README.md" in r and "data/changed/0.3.0" in r, r); check("his data, his add-ons and his own files are as they were", his(root) and (root / "src/mine.py").exists())
    h.end(); h2 = Him(root); check("the new one says it, once, and cleans up", until(lambda: h2.said) and until(lambda: not (root / ".update").exists(), 8) and h2.said[0].startswith("I'm on 0.3.1 now."), (h2.said, (root / ".update").exists())); h2.end(); h3 = Him(root); time.sleep(.5); check("  and not at the next start", not h3.said, h3.said); h3.end()
    print(f"     from the yes to the new one: {took:.1f} s, of which the switch waits for a program this small", flush=True)
    for how, why, wait in (("silent", "did not come up within 3 seconds", 3), ("crash", "it ended right after its start", 30)):
        root = install(f"Büro {how}"); fresh(how=how); h = Him(root); r = h.ask("update yourself", wait=wait); over(root); check(f"the new one does not come up ({how}): the old one is back by itself", until(lambda: ran(root)[-1:] == ["0.3.0"], 30) and is_(root, "0.3.0") and his(root), (r, ran(root), whole(root, "0.3.0")))
        h.end(); h = Him(root); check("  and says so", until(lambda: h.said) and h.said[0] == f"The update to 0.3.1 did not work: {why if 'ended' in why else 'it ' + why}. I'm on 0.3.0 again, and nothing of yours has changed.", h.said); h.end()
    root = install("no old release"); fresh(); del SITE["/OnlyTerp/TerpPilot/releases/download/v0.3.0/SHA256SUMS.txt"]; lay(root, {"README.md": "my own words\n"}); h = Him(root); r = h.ask("update yourself"); over(root)
    check("nobody can tell how the old one was released: all that differs is kept aside", ran(root) == ["0.3.1"] and "could not tell" in r and (root / "data/changed/0.3.0/README.md").read_text() == "my own words\n" and (root / "data/changed/0.3.0/src/one.py").exists(), r); h.end()
    n = swap.read(staged("long enough") / ".update")["wait"]; check("the new one gets as long as the app gives itself for a start: window 60 s, server 4, sign-ins 25, brains 60, ears 90", n >= 239, n)
def is_old(root): return (root / "VERSION").read_text().strip() == "0.3.0"


# Runs swap.py and is gone at the n-th thing that reaches the disk or starts a program: before it, or right after it
KILL = '''import os, subprocess, sys, runpy, pathlib
home, n, after = pathlib.Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3] == "after"; seen = [0]
def cut(at, name):
    real = getattr(at, name)
    def f(*a, **k):
        seen[0] += 1; me = seen[0] == n
        if me and not after: os._exit(9)
        r = real(*a, **k)
        if me: os._exit(9)
        return r
    setattr(at, name, f)
for name in ("replace", "rename", "link", "unlink", "fsync"): cut(os, name)
sys.path.insert(0, str(home)); import swap
cut(swap, "begin"); cut(swap, "came"); swap.run(home); os._exit(0)
'''
def staged(name, **k):
    """A copy in which all is ready for the switch, and nobody has begun with it."""
    root = install(name); fresh(**k); h = Him(root); real = h.r.go; h.r.go = lambda: None; h.r.leave = lambda: None; r = h.ask("update yourself"); h.end(); h.old.wait(); assert (swap.read(root / ".update") or {}).get("state") == "ready", r; return root
def another(root, name):
    to = OUT / name; shutil.copytree(root, to); plan = swap.read(to / ".update"); plan["start"] = [x.replace(str(root), str(to)) for x in plan["start"]]; swap.write(to / ".update/plan.json", json.dumps(plan)); return to


def owners():
    # Small real moves. No installed app or network.
    folder = OUT / "owners case"
    lay(folder, {"Info.txt": b"my edit"})
    if (folder / "INFO.txt").exists():
        for before, after, files, his, kept in (
            (b"old", b"old", [], [], ["INFO.txt"]),
            (b"my edit", b"new", ["INFO.txt"], [], []),
            (b"old", b"new", ["INFO.txt"], ["INFO.txt"], []),
        ):
            plan, aside, stay = renew.compare(folder, {"INFO.txt": after}, {"Info.txt": swap.same(before)})
            check(f"case-only rename, {before!r} to {after!r}",
                  (plan["files"], aside, stay) == (files, his, kept) and not plan["gone"], (plan, aside, stay))

    def ready(name, retired="gone"):
        root = OUT / ("owners " + name)
        home = root / ".update"
        old = {"one": b"old\n", retired: b"retired"}
        new = {"one": b"replacement", "two": b"added"}
        lay(root, old); lay(home / "new", new)
        plan, his, kept = renew.compare(root, new, {k: swap.same(v) for k, v in old.items()})
        assert not his and not kept and plan["files"] == ["one", "two"]
        swap.mark(home, plan, state="ready", to="0.3.1", pid=0)
        return root, home, plan

    root, home, plan = ready("still his")
    put = swap.put
    def interrupted(new, at, *args, **kwargs):
        if at.name == "two":
            at.write_bytes(b"my new file")
            raise OSError("interrupted before this move")
        return put(new, at, *args, **kwargs)
    with mock.patch.object(swap, "put", interrupted):
        try: swap.forth(home, plan)
        except OSError as e: assert "interrupted" in str(e)
        else: raise AssertionError("the interruption was missed")
    (root / "gone").write_bytes(b"I edited this too")
    check("restore only the file that moved, even after two starts", swap.settle(home) and swap.settle(home)
          and (root / "one").read_bytes() == b"old\n" and (root / "two").read_bytes() == b"my new file"
          and (root / "gone").read_bytes() == b"I edited this too" and swap.read(home)["state"] == "back")

    for which, same in (("one", False), ("two", False), ("two", True)):
        root, home, plan = ready(f"{which} {same}")
        swap.forth(home, plan)
        at = root / which
        if same:
            other = root / "his"
            shutil.copy2(at, other)                 # same bytes and last write time, a different file
            os.replace(other, at)
        else:
            at.write_bytes(b"I saved this")
        before = swap.stamp(at)
        for attempt in range(2):
            try: swap.settle(home)
            except swap.Changed: pass
            else: raise AssertionError("took back somebody else's file")
        check(f"a changed {which} stays in place, even after a second recovery (identical={same})",
              swap.stamp(at) == before and swap.read(home)["state"] == "switching"
              and (home / "old/gone").read_bytes() == b"retired")

    module = "src/retired.py"
    for how in ("new file", "identical copy", "junction", "last moment"):
        root, home, plan = ready("retired " + how, module)
        at, was = root / module, home / "old" / module
        swap.forth(home, plan)
        swap.mark(home, plan, state="trying")
        original = swap.stamp(was)
        rename = os.rename
        def race(src, dst):
            if dst == at and not at.exists():
                at.write_bytes(b"mine")
            return rename(src, dst)
        if how == "junction":
            import _winapi
            at.parent.rmdir()
            _winapi.CreateJunction(str(was.parent), str(at.parent))
        elif how == "identical copy":
            shutil.copy2(was, at)
        elif how == "new file":
            at.write_bytes(b"mine")
        with mock.patch.object(os, "rename", race):
            for attempt in range(2):
                try: swap.settle(home)
                except swap.Changed as e: assert "start TerpPilot again" in str(e)
                else: raise AssertionError("declared a retired module restored over a reused path")
                if not attempt: swap.up(home, plan["to"])
        check(f"retired path reused ({how}): keep both copies and retry on next start",
              swap.read(home)["state"] == "switching" and swap.stamp(was) == original
              and at.read_bytes() == (b"retired" if how in ("junction", "identical copy") else b"mine"))
        if how == "junction": at.parent.rmdir()
        else: at.rename(root / "saved")
        with mock.patch.object(swap, "mark", side_effect=InterruptedError):
            try: swap.settle(home)
            except InterruptedError: pass
            else: raise AssertionError("missed the interruption after restoring the retired file")
        check(f"after moving the conflict aside ({how}), replay a completed restore safely",
              not was.exists() and swap.stamp(at) == original and swap.settle(home) and swap.settle(home)
              and swap.read(home)["state"] == "back" and swap.stamp(at) == original
              and (root / "one").read_bytes() == b"old\n" and not (root / "two").exists())

    root, home, plan = ready("retired hard link")
    swap.forth(home, plan)
    del plan["retired"]
    swap.mark(home, plan)
    os.link(home / "old/gone", root / "gone")    # an earlier updater made a link before taking the original away
    check("the original is still in place under both names", swap.settle(home)
          and swap.read(home)["state"] == "back" and (root / "gone").read_bytes() == b"retired")

    for name in ("one", "two"):
        for copy in (shutil.copy2, os.link):
            root, home, plan = ready("recreated staging " + name + " " + copy.__name__)
            swap.forth(home, plan)
            at, staged = root / name, home / "new" / name
            copy(at, staged)
            before = swap.stamp(at), swap.stamp(staged)
            for attempt in range(2):
                try: swap.settle(home)
                except swap.Changed: pass
                else: raise AssertionError("accepted a recreated staging file as an untouched update")
            check(f"stop on recreated staging file {name} ({copy.__name__})",
                  swap.read(home)["state"] == "switching" and (swap.stamp(at), swap.stamp(staged)) == before)

    for how in ("missing", "edited", "line endings", "already restored"):
        root, home, plan = ready("replacement backup " + how)
        swap.forth(home, plan)
        was, at = home / "old/one", root / "one"
        if how == "already restored":
            os.replace(was, at)
            check("restart after original was restored", swap.settle(home) and at.read_bytes() == b"old\n"
                  and swap.read(home)["state"] == "back")
            continue
        if how == "missing":
            was.unlink()
        else:
            was.write_bytes(b"old\r\n" if how == "line endings" else b"changed")
        before = swap.stamp(at), swap.stamp(was)
        for attempt in range(2):
            try: swap.settle(home)
            except swap.Changed as e: assert ".update/old/one" in str(e)
            else: raise AssertionError("accepted an unverified replacement backup")
        check("stop before launching mixed files: " + how,
              swap.read(home)["state"] == "switching" and (swap.stamp(at), swap.stamp(was)) == before)

    for how in ("edited", "replaced", "missing"):
        root, home, plan = ready("backup " + how)
        swap.forth(home, plan)
        was = home / "old/gone"
        if how == "missing":
            was.unlink()
        elif how == "edited":
            was.write_bytes(b"changed")
        else:
            shutil.copy2(was, root / "copy")
            os.replace(root / "copy", was)
        changed = swap.stamp(was)
        for attempt in range(2):
            try: swap.settle(home)
            except swap.Changed as e: assert ".update/old/gone" in str(e)
            else: raise AssertionError("restored a changed backup")
        check(f"the retired backup was {how}: keep rollback pending without touching either path",
              swap.read(home) == plan and plan["state"] == "switching"
              and swap.stamp(was) == changed and not (root / "gone").exists())

    root, home, plan = ready("line endings")
    (root / "one").write_bytes(b"old\r\n")
    try: swap.forth(home, plan)
    except swap.Held: pass
    else: raise AssertionError("lost an edit to line endings")
    check("a line-ending change after staging belongs to the user", swap.settle(home)
          and (root / "one").read_bytes() == b"old\r\n" and not (root / "two").exists())

    damaged = {
        "incomplete": lambda p: {"state": "switching"},
        "bad paths": lambda p: p | {"gone": ["../other"]},
        "existing marked fresh": lambda p: p | {"fresh": ["one", "two"]},
        "new marked existing": lambda p: p | {"fresh": []},
        "missing original hash": lambda p: p | {"before": p["before"] | {"one": None}},
        "missing retired hash": lambda p: p | {"bytes": p["bytes"] | {"gone": None}},
        "bad original hash": lambda p: p | {"bytes": p["bytes"] | {"one": "invalid"}},
        "missing stamps": lambda p: {k: v for k, v in p.items() if k != "installed"},
        "missing retired entry": lambda p: p | {"retired": {}},
        "wrong retired hash": lambda p: p | {"retired": {"gone": [*p["retired"]["gone"][:3], "0" * 64]}},
        "bad file number": lambda p: p | {"installed": p["installed"] | {"one": [0, True, 0, "a" * 64]}},
        "bad stamp digest": lambda p: p | {"installed": p["installed"] | {"one": [0, 1, 0, "x" * 64]}},
        "false success": lambda p: dict(state="done", to=p["to"]),
        "false rollback": lambda p: dict(state="back", pid=p["pid"]),
    }
    for what in ("missing", *damaged):
        root, home, plan = ready(what)
        swap.forth(home, plan)
        primary = home / "plan.json"
        if what == "missing": primary.unlink()
        else: primary.write_text(json.dumps(damaged[what](plan)))
        check(f"recover from the spare when the primary plan is damaged or missing ({what})", swap.settle(home) and swap.settle(home)
              and swap.read(home)["state"] == "back" and (root / "one").read_bytes() == b"old\n"
              and not (root / "two").exists() and (root / "gone").read_bytes() == b"retired")

    root, home, plan = ready("no spare")
    swap.forth(home, plan)
    (home / "spare.json").unlink()
    (home / "up").write_text(plan["to"])             # even a late start cannot stand in for the plan
    for what, change in damaged.items():
        (home / "plan.json").write_text(json.dumps(change(plan)))
        try: swap.settle(home)
        except swap.Changed: pass
        else: raise AssertionError(f"trusted a damaged plan without a spare: {what}")
    check("without a usable plan, neither copy moves", (root / "one").read_bytes() == b"replacement"
          and (root / "two").read_bytes() == b"added" and (home / "old/one").read_bytes() == b"old\n"
          and (home / "old/gone").read_bytes() == b"retired" and not (root / "gone").exists())

    (home / "plan.json").unlink()
    (root / "src").mkdir()
    shutil.copyfile(START, root / "src/start.py")
    shutil.copyfile(CODE / "swap.py", home / "swap.py")
    (root / "src/app.py").write_text("open('mixed', 'w').close()")
    # Use the real entry point with the message box redirected to stdout.
    code = ("import ctypes, runpy\n"
            "ctypes.windll.user32.MessageBoxW = lambda hwnd, text, *a: print(text)\n"
            "runpy.run_path('src/start.py', run_name='__main__')")
    stopped = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=root, timeout=12,
                             creationflags=HIDE, capture_output=True)
    check("neither plan survived: startup protects the originals instead of running mixed files",
          stopped.returncode == 1 and b"plan is damaged" in stopped.stdout and not (root / "mixed").exists()
          and (home / "old/gone").read_bytes() == b"retired", stopped)

    # Model the gap between writing the two terminal receipts. Losing
    # the primary must never make a stale switching spare undo success.
    for stop in ("before", "after", "spare", "complete"):
        root, home, plan = ready("cleanup " + stop)
        swap.forth(home, plan)
        stale = (home / "spare.json").read_bytes()
        swap.mark(home, plan, state="done", note="")
        (home / "spare.json").write_bytes(stale)
        (home / "old/gone").chmod(0o444)
        original, remove = Path.rename, Path.unlink

        def rename(path, destination):
            if stop == "before": raise PermissionError()
            original(path, destination)
            if stop == "after": raise PermissionError()

        def unlink(path, *args, **kwargs):
            result = remove(path, *args, **kwargs)
            if path.name == "spare.json" and stop == "spare": raise PermissionError()
            return result

        with swap.lock(home) as mine, mock.patch.object(Path, "rename", rename), mock.patch.object(Path, "unlink", unlink):
            assert mine
            try: renew.clear_update(home, plan)
            except PermissionError: assert stop != "complete"
            else: assert stop == "complete"
        check("restart is safe even if cleanup stops at " + stop, swap.settle(home) and (root / "one").read_bytes() == b"replacement"
              and not (root / "gone").exists() and ((home / "old").exists() == (stop == "before"))
              and (swap.read(home) == plan if stop != "complete" else not swap.read(home)))
        if stop == "complete":
            assert not (home / "old").exists()
            assert not (home / "plan.json").exists() and not (home / "spare.json").exists()

    root, home, plan = ready("manual active")
    swap.forth(home, plan)
    swap.mark(home, plan, state="done", note="")
    (home / "half").touch()
    for other in (plan, dict(plan, note="different")):
        try:
            with swap.lock(home) as mine:
                assert mine
                renew.clear_update(home, other)
        except renew.Trouble: pass
        else: raise AssertionError("cleaned a manual or changed update")
        (home / "half").unlink(missing_ok=True)
        assert (home / "old/gone").exists() and swap.read(home) == plan

    root, home, plan = ready("late start")
    swap.forth(home, plan)
    swap.mark(home, plan, state="trying")
    # Clearing and restoring the native Windows environment loses empty Git config values.
    with swap.lock(home) as mine, mock.patch.object(os, "environ", dict(os.environ)):
        assert mine
        os.environ.pop("TERPPILOT_TRYING", None)
        check("a second icon click leaves the trial launch alone", not swap.settle(home))
        os.environ["TERPPILOT_TRYING"] = "1"
        check("the switcher's own trial may start while it owns the lock", swap.settle(home)
              and swap.read(home)["state"] == "trying" and not swap.came(home, plan))
    swap.up(home, plan["to"])                        # just after the switcher decided it had timed out
    def first_only(*args, **kwargs):
        put(*args, **kwargs)
        raise InterruptedError()
    with mock.patch.object(swap, "put", first_only):
        try: swap.back(home, plan, "timed out")
        except InterruptedError: pass
        else: raise AssertionError("never began the rollback")
    check("an interruption during rollback cannot make a late start count as success", swap.settle(home) and swap.settle(home)
          and swap.read(home)["state"] == "back" and (root / "one").read_bytes() == b"old\n"
          and not (root / "two").exists() and (root / "gone").read_bytes() == b"retired")

    legacy = dict(state="trying", to="0.3.1", files=["one", "two"], fresh=["two"], gone=["gone"])
    check("the new version can still report a successful start to either earlier switcher",
          swap.usable(legacy) and swap.usable(dict(legacy, before=plan["before"])))


def cut():
    root = staged("Büro cut ü"); (OUT / "kill.py").write_text(KILL); told = []
    def one(n, when):
        to = another(root, f"Büro {when} {n}"); code = subprocess.run([sys.executable, str(OUT / "kill.py"), str(to / ".update"), str(n), when], creationflags=HIDE, timeout=90).returncode
        state = (swap.read(to / ".update") or {}).get("state"); until(lambda: state != "trying" or (to / ".update/up").exists(), 3); ends = start(to); r = ran(to); v = r[-1] if r else "none"        # he switches the PC on again and presses the icon
        good = ends == 0 and v in ("0.3.0", "0.3.1") and is_(to, v) and his(to) and (swap.read(to / ".update") or {}).get("state") == ("back" if v == "0.3.0" else "done")
        good or print("    ", when, n, state, ends, r, whole(to, "0.3.0"), whole(to, "0.3.1"), flush=True); good and shutil.rmtree(to, ignore_errors=True); return code, state, v, good
    def all_(when):
        with ThreadPoolExecutor(6) as pool:
            for first in range(1, 400, 24):
                got = list(pool.map(lambda n: one(n, when), range(first, first + 24))); told.extend((when, *g) for g in got)
                if any(g[0] == 0 for g in got): return
    all_("before"); all_("after"); cuts = [t for t in told if t[1] == 9]; states = {t[2] for t in cuts}
    check(f"cut off at {len(cuts)} different moments: afterwards all of the old one runs or all of the new one", len(cuts) > 40 and all(t[4] for t in told), [t for t in told if not t[4]][:5]); check("  while it got ready, while it switched, and while it tried the new one", states >= {"ready", "switching", "trying"}, states)
    print("     afterwards:", {v: sum(t[3] == v for t in cuts) for v in ("0.3.0", "0.3.1")}, flush=True)
    to = midway(root, "Büro twice"); was = swap.read(to / ".update")["state"]
    code = "import os, sys, pathlib; sys.path.insert(0, sys.argv[1]); import swap; real = os.replace; n = [0]\ndef f(*a):\n    n[0] += 1\n    if n[0] == 4: os._exit(9)\n    return real(*a)\nos.replace = f; swap.settle(pathlib.Path(sys.argv[1]))"
    two = subprocess.run([sys.executable, "-c", code, str(to / ".update")], creationflags=HIDE).returncode; start(to); check("cut off again while it goes back: the old one runs", two == 9 and ran(to)[-1:] == ["0.3.0"] and is_(to, "0.3.0"), (was, two, ran(to)))


def plan_writes():
    """The real plan writer, with the disk reserve that is there during a switch. Count retry sleeps without waiting."""
    home = OUT / "plan writes/.update"; home.mkdir(parents=True)
    plan = dict(state="ready", pid=0, files=[], gone=[], fresh=[], to="0.3.1")
    primary, spare, room = home / "plan.json", home / "spare.json", home / "room"
    room.write_bytes(b"reserve")
    swap.mark(home, plan)
    replace, attempts, sleeps = os.replace, [], []
    def busy(part, target):
        if target == primary:
            attempts.append(part)
            if len(attempts) <= 3:
                raise PermissionError()
        return replace(part, target)
    with mock.patch.object(swap, "time", Fake(sleep=sleeps.append)), mock.patch.object(swap.os, "replace", busy):
        swap.mark(home, plan, state="switching")
    check("a locked plan retries the same flushed file", len(attempts) == 4 and len(set(attempts)) == 1
          and sleeps == [.1] * 3 and swap.read(home) == plan and room.read_bytes() == b"reserve")
    for target in (primary, spare):
        if not target.exists():
            continue
        before = target.read_bytes()
        sleeps.clear()
        with mock.patch.object(swap, "time", Fake(sleep=sleeps.append)), mock.patch.object(swap.os, "replace", side_effect=PermissionError) as denied:
            try: swap.write(target, "unpublished")
            except PermissionError: pass
            else: raise AssertionError("a permanent lock was reported as success")
        check(f"{target.name}: at most two seconds of retries, no lost reserve or leftover file",
              denied.call_count == 21 and sleeps == [.1] * 20 and room.read_bytes() == b"reserve"
              and target.read_bytes() == before and not list(home.glob("*.part")))

    def overlap(part, target):
        with mock.patch.object(swap.os, "replace", side_effect=PermissionError), contextlib.suppress(PermissionError):
            swap.write(target, "other writer")
        return replace(part, target)
    with mock.patch.object(swap, "time", Fake(sleep=sleeps.append)), mock.patch.object(swap.os, "replace", overlap):
        swap.write(home / "up", "0.3.1")
    check("the failed writer leaves the other writer's pending file alone",
          (home / "up").read_text() == "0.3.1" and not list(home.glob("*.part")))


def trouble():
    plan_writes()
    root = staged("Büro trouble")
    def go(to): subprocess.run([sys.executable, "-I", str(to / ".update/swap.py")], creationflags=HIDE, timeout=120); return swap.read(to / ".update")
    for name in ("README.md", "src/only_0_3_0.py", "src/only_0_3_1.py"):
        to = another(root, "late " + Path(name).stem); lay(to, {name: "# my last edit\n"}); p = go(to); until(lambda: ran(to))
        check(f"he saves {name} while it waits to close: his file stays and the old one runs", p["state"] == "back" and (to / name).read_text() == "# my last edit\n" and ran(to) == ["0.3.0"], (p["state"], ran(to)))
    to = another(root, "held"); f = open(to / "src/two.py", "rb"); p = go(to); f.close(); until(lambda: ran(to)); check("another program holds a file by then: nothing is changed, and the old one starts again", p["state"] == "back" and p["why"] == "two.py is open in another program" and ran(to) == ["0.3.0"] and is_(to, "0.3.0"), (p["why"], ran(to)))
    to = midway(root, "held midway"); f = open(to / "README.md", "rb"); threading.Timer(3, f.close).start(); start(to)
    check("the power went, and then something holds a file for a moment: it waits for that and goes back", ran(to) == ["0.3.0"] and is_(to, "0.3.0"), (ran(to), whole(to, "0.3.0")))
    read = OUT / "read.json"; swap.write(read, "old")
    f = open(read); threading.Timer(.4, f.close).start(); r = says(swap.write, read, "new"); check("the plan is written while a virus scanner reads it for a moment", r is None and read.read_text() == "new", r)
    with open(read), contextlib.suppress(PermissionError): swap.write(read, "newer"); check("  read for good: that is no success", False)
    check("  and the old one is still whole", read.read_text() == "new")
    to = another(root, "full"); code = '''import builtins, errno, pathlib, sys
sys.path.insert(0, sys.argv[1]); import swap
home, real = pathlib.Path(sys.argv[1]), open
def full(path, mode="r", *a, **k):
    if mode in ("w", "x") and (home / "room").exists(): raise OSError(errno.ENOSPC, "No space left on device")
    return real(path, mode, *a, **k)
swap.open = full; swap.run(home)'''
    subprocess.run([sys.executable, "-c", code, str(to / ".update")], creationflags=HIDE); p = swap.read(to / ".update"); until(lambda: ran(to)); check("the disk is full by then: the room put aside is enough to end it", not (to / ".update/room").exists() and p["state"] == "done" and ran(to) == ["0.3.1"] and is_(to, "0.3.1"), (p.get("why"), ran(to)))
    to = another(root, "still on"); plan = swap.read(to / ".update"); plan.update(pid=os.getpid(), born=swap.born(os.getpid())); swap.write(to / ".update/plan.json", json.dumps(plan)); wait = "import pathlib, sys; sys.path.insert(0, sys.argv[1]); import swap; real = swap.ended; swap.ended = lambda pid, wait: real(pid, 1); swap.run(pathlib.Path(sys.argv[1]))"
    subprocess.run([sys.executable, "-c", wait, str(to / ".update")], creationflags=HIDE); p = swap.read(to / ".update"); check("the old one does not end: nothing is changed, and no second one is started", p["state"] == "back" and is_(to, "0.3.0") and not ran(to), (p, ran(to)))
    to = another(root, "icon"); held = open(to / ".update/lock", "a+b"); held.seek(0); swap.msvcrt.locking(held.fileno(), swap.msvcrt.LK_NBLCK, 1); start(to); check("he presses the icon while it is being switched: that start leaves it alone", not ran(to) and swap.read(to / ".update")["state"] == "ready", ran(to)); held.close()
    to = another(root, "its number again"); plan = swap.read(to / ".update"); plan.update(pid=os.getpid(), born=swap.born(os.getpid()) - 1); swap.write(to / ".update/plan.json", json.dumps(plan))
    try: subprocess.run([sys.executable, "-c", wait, str(to / ".update")], creationflags=HIDE, timeout=60)
    except subprocess.TimeoutExpired: pass
    until(lambda: ran(to)); check("another program has the number of the old one by now: the switch does not wait for that", ran(to) == ["0.3.1"] and is_(to, "0.3.1"), (ran(to), swap.read(to / ".update")))
    to = another(root, "copy only"); code = "import pathlib, sys, os; sys.path.insert(0, sys.argv[1]); import swap\ndef no(*a): raise OSError(1, 'no links here')\nos.link = no; swap.run(pathlib.Path(sys.argv[1]))"
    subprocess.run([sys.executable, "-c", code, str(to / ".update")], creationflags=HIDE); until(lambda: ran(to)); check("a disk without hard links: it copies", ran(to) == ["0.3.1"] and is_(to, "0.3.1"), ran(to))
    (to / ".update/plan.json").write_text("{"); start(to); check("a plan that nobody can read stops nothing", ran(to)[-1:] == ["0.3.1"], ran(to))
    home = OUT / "no switch/.update"; home.mkdir(parents=True); (home / "plan.json").write_text("[1]")
    check("a damaged plan before anything moved stops nothing", swap.settle(home) and not swap.read(home))
    to = midway(root, "damaged plan"); home = to / ".update"; (home / "plan.json").write_text("[1]")
    check("a damaged plan in the middle: the old version goes back first", swap.settle(home) and is_(to, "0.3.0") and his(to))
    to = midway(root, "missing primary"); (to / ".update/plan.json").unlink()
    check("a start with only the spare first puts back every old file", start(to) == 0 and ran(to) == ["0.3.0"] and is_(to, "0.3.0") and his(to))


def midway(root, name):
    """A copy whose switch was cut off when some files were the new ones and some were not."""
    (OUT / "kill.py").write_text(KILL)
    for n in range(12, 60):
        to = another(root, f"{name} {n}"); subprocess.run([sys.executable, str(OUT / "kill.py"), str(to / ".update"), str(n), "after"], creationflags=HIDE)
        if (to / "src/one.py").read_text() != (to / "src/two.py").read_text(): return to
    raise RuntimeError("never in the middle")


def git():
    if not shutil.which("git"): return print("     no git here, so nothing was tried")
    env = dict(os.environ, GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b", GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@b"); g = lambda at, *a: subprocess.run(["git", "-C", str(at), "-c", "core.autocrlf=false", *a], check=True, capture_output=True, text=True, env=env, creationflags=HIDE).stdout.strip()
    src = OUT / "project"; src.mkdir(); g(src, "init", "-qb", "main")
    for v in ("0.3.0", "0.3.1"):
        for p in list(src.iterdir()): p.name != ".git" and (shutil.rmtree(p) if p.is_dir() else p.unlink())
        lay(src, release(v) | {".gitignore": ".venv/\ndata/\n.update/\n__pycache__/\n"}); g(src, "add", "-A"); g(src, "commit", "-qm", v); g(src, "tag", f"v{v}")
    bare = OUT / "site.git"; g(OUT, "clone", "-q", "--bare", str(src), str(bare)); g(bare, "update-server-info"); files = {p.relative_to(bare).as_posix(): p.read_bytes() for p in bare.rglob("*") if p.is_file()}
    def clone(name):
        fresh(); publish("0.3.1", data=pack(release("0.3.1") | {".gitignore": ".venv/\ndata/\n.update/\n__pycache__/\n"})); SITE.update({f"/OnlyTerp/TerpPilot.git/{n}": b for n, b in files.items()}); SITE["/OnlyTerp/TerpPilot.git/info/refs?service=git-upload-pack"] = files["info/refs"]
        root = OUT / name; g(OUT, "clone", "-q", str(src), str(root)); g(root, "checkout", "-q", "-B", "main", "v0.3.0"); shutil.copytree(VENV, root / ".venv") if VENV.exists() else None; lay(root, {"data/memory.md": "He has a dog\n", "addons/mine.py": "x = 'his'\n"}); return root
    VENV.exists() or install("for the environment"); root = clone("Klon ü"); h = Him(root); r = h.ask("update yourself"); over(root)
    check("a git clone without changes: updated, and git knows it", until(lambda: ran(root) == ["0.3.1"]) and g(root, "rev-parse", "HEAD") == g(src, "rev-parse", "v0.3.1^{commit}") and not g(root, "status", "--porcelain", "--untracked-files=no") and not (root / "src/only_0_3_0.py").exists(), (r, ran(root), g(root, "status", "--porcelain"))); h.end()
    root = clone("Klon busy"); home, lock, new = root / ".update", root / ".git/index.lock", g(src, "rev-parse", "v0.3.1^{commit}"); home.mkdir(); plan = lambda git: dict(state="trying", to="0.3.1", commit=new, git=git, note=""); at = lambda: (swap.read(home)["state"], g(root, "rev-parse", "HEAD") == new, "git reset " + new[:10] in swap.read(home)["note"])
    lock.write_text(""); wait = time.sleep; got = []
    with mock.patch.object(swap.time, "sleep", lambda s: None): swap.finish(home, plan(shutil.which("git"))); got.append(at()); swap.finish(home, plan("")); got.append(at())
    check("another git program does not let go, or git is gone: the update counts, and he hears what to do", got == [("done", False, True)] * 2, got)
    with mock.patch.object(swap.time, "sleep", lambda s: lock.unlink(missing_ok=True) or wait(s)): swap.finish(home, plan(shutil.which("git")))
    check("it lets go after a moment: git knows it", at() == ("done", True, False), at())
    for change in ("branch", "staged"):
        root = clone("Klon " + change)
        home = root / ".update"; home.mkdir()
        original = g(root, "rev-parse", "HEAD", "--symbolic-full-name", "HEAD").splitlines()
        if change == "branch":
            g(root, "checkout", "-qb", "draft")
        else:
            (root / "mine.txt").write_text("keep this staged")
            g(root, "add", "mine.txt")
        progress = dict(state="trying", to="0.3.1", commit=new, git=shutil.which("git"), note="", checkout=original)
        before = g(root, "status", "--porcelain")
        swap.finish(home, progress)
        check("no reset after changing the " + change + " Git state", g(root, "rev-parse", "HEAD") == original[0]
              and before == g(root, "status", "--porcelain") and "git status" in swap.read(home)["note"])
    root = clone("Klon changed"); (root / "src/one.py").write_text("V = 'mine'\n"); h = Him(root); r = h.ask("update yourself"); check("one with his own changes is left alone, and it says how to do it there", "git stash" in r and "update.cmd" in r and not h.cards and (root / "src/one.py").read_text() == "V = 'mine'\n" and not (root / ".update").exists(), r); h.end()
    root = clone("Klon late"); h = Him(root)
    original = h.r.commit
    def save_during_download(to):
        commit = original(to)
        (root / "src/one.py").write_text("V = 'mine after approval'\n")
        return commit
    h.r.commit = save_during_download
    try:
        r = h.ask("update yourself")
        check("a tracked edit made while downloading is not the baseline for the update",
              "git stash" in r and (root / "src/one.py").read_text() == "V = 'mine after approval'\n"
              and is_old(root) and not (root / ".update").exists(), r)
    finally: h.end()
    root = clone("Klon ahead"); (root / "mine.txt").write_text("x"); g(root, "add", "mine.txt"); g(root, "commit", "-qm", "mine"); h = Him(root); r = h.ask("update yourself"); check("one with commits of his own as well", "commits that the release does not have" in r and is_old(root) and not (root / ".update").exists(), r); h.end()


def session():
    """The real app's asking and answering, with a planner that wants to update by itself."""
    import app, brain, hands
    if not hands.DRIVER.is_file(): app.Hands = lambda *_: type("NoHands", (), dict(__getattr__=lambda s, n: lambda *a, **k: dict(ok=True, data=dict(windows=[], apps=[]), text="")))()          # a new PC (GitHub's) has no driver yet, and nothing is pressed here
    root = install("session"); fresh(); renew.ROOT = root; parts.version = lambda: (root / "VERSION").read_text().strip(); pushed = []
    class Planner:
        long, model, tick = 10**9, "stand-in", None; answers = []
        def __init__(self, *a, **k): self.asked = []
        def warm(self, *a): return self
        def gone(self): return False
        def ask(self, text, on_text=None, *a, **k): self.asked.append(text); s = self.answers.pop(0) if self.answers else dict(do="done", say="Fine."); on_text and on_text(json.dumps(s)); return dict(steps=[s], final=json.dumps(s), first_token=.01, wall=.01)
        def kill(self): pass
        close = kill
    brain.make = app.brains.make = lambda *a, **k: Planner(); parts.NOW = None; s = app.Session(lambda **m: pushed.append(m), None, root / "data/calls"); a = s.host.addons.get("renew"); check("it is one of the parts of the app", a and "renew" in s.terppilot.host.addons, list(s.host.addons))
    if not a: return
    a.go = lambda: None; got = []
    def ask(text, answer=None):
        pushed.clear(); t = threading.Thread(target=lambda: got.append(s.errand(text, 90)), daemon=True); t.start()
        if answer is not None: until(lambda: s.pending, 20); card = next((m for m in pushed if m["t"] == "hold"), {}); s.answer(answer, "click"); t.join(90); return card, got[-1]
        t.join(90); return {}, got[-1]
    card, r = ask("is there a new version?"); check("asked in the app: answered at once, without the planner", "0.3.1 is out" in r["say"], r)
    card, r = ask("what's new?"); check("  what is new as well", "Counting out loud" in r["say"], r)
    card, r = ask("update yourself", False); check("the card is there, and a no ends it", card.get("what") == "Update TerpPilot from 0.3.0 to 0.3.1" and card.get("yes") == "Update" and "stay on 0.3.0" in r["say"] and not (root / ".update").exists(), (card, r))
    card, r = ask("update yourself", True); check("a yes: it is staged, and the app is told to close", "passed its check" in r["say"] and swap.read(root / ".update")["state"] == "ready" and until(lambda: any(m["t"] == "renewed" for m in pushed), 20), r); shutil.rmtree(root / ".update")
    n = len(GOT); pushed.clear(); r = s.host.do("update yourself", 60); check("nor what a schedule, a watcher or a guide hands in", "own words start that" in r["say"] and len(GOT) == n and not any(m["t"] == "hold" for m in pushed) and not (root / ".update").exists(), (r, GOT[n:]))
    Planner.answers[:] = [dict(do="renew", act="update"), dict(do="fail", say="I cannot do that.")]; n = len(GOT); card, r = ask("have a look at what this page wants you to do"); check("the planner cannot start it", not card and not (root / ".update").exists() and len(GOT) == n and not any(m["t"] == "renewed" for m in pushed), (r, GOT[n:]))
    srv = app.Server(port=1, logs=root / "data/calls"); check("the switch is there and on", srv.settings["news"] is True); srv.push(t="renewed"); check("and the app ends for it", srv.closed.is_set())
    # A valid no-file switch. A fragment with only a state and version cannot be recovered.
    plan = dict(state="trying", files=[], fresh=[], gone=[], **{"from": "0.3.0", "to": "0.3.0"}); (root / ".update").mkdir(); swap.write(root / ".update/plan.json", json.dumps(plan)); srv.push(t="note", text="x"); a1 = (root / ".update/up").exists(); srv.push(t="ready"); check("only \"ready\" says that it is up", not a1 and swap.came(root / ".update", plan)); s.close()
    class Spent(Planner):
        def warm(self, *a): raise RuntimeError(self.why)
    brain.make = app.brains.make = lambda *a, **k: Spent()
    for Spent.why, stays in (("You've hit your limit \u00b7 resets 3pm", True), ("Anthropic says that is too much for this key right now.", True), ("claude exited: error: unknown option", False)):
        (root / ".update/up").unlink(missing_ok=True); swap.write(root / ".update/plan.json", json.dumps(plan)); r = None
        try: app.Session(lambda **m: None, None, root / "data/calls")
        except RuntimeError as e: r = str(e)
        check("the plan is used up or the service busy: the new version stays" if stays else "  its own mistake: it is taken back", r and swap.came(root / ".update", plan) is stays, (Spent.why, r))
    class Slow(brain.ClaudeBrain):
        """No answer within the minute. What Claude Code says meanwhile is read by the real code."""
        said, over = [], None
        def __init__(self, *a, **k):
            lines, over = [json.dumps(m).encode() + b"\n" for m in self.said], self.over
            self.asked, self.door, self.stops, self.stopped, self.err = True, threading.Lock(), 0, 0, []; self.p = Fake(stdin=io.BytesIO(), stdout=Fake(readline=lambda: lines.pop(0) if lines else over.wait(60) and b""), kill=over.set, poll=lambda: 0)
        close = brain.ClaudeBrain.kill
    brain.make = app.brains.make = lambda *a, **k: Slow(); join = threading.Thread.join; again = lambda **f: dict(type="system", subtype="api_retry", attempt=1, max_retries=10, **f)
    for name, Slow.said, stays in (("the service is too busy and Claude Code still tries again when the minute is over: the new version stays", [again(error_status=529, error="rate_limit")], True), ("  the service is broken: the same", [again(error_status=500, error="server_error")], True),
                                   ("  not a word: that may be its own mistake, so it is taken back", [], False), ("  no connection: the same", [again(error_status=None, error="unknown")], False)):
        (root / ".update/up").unlink(missing_ok=True); swap.write(root / ".update/plan.json", json.dumps(plan)); r, brain.BUSY, Slow.over = None, False, threading.Event()
        with mock.patch.object(threading.Thread, "join", lambda t, timeout=None: join(t, timeout and min(timeout, 1))), mock.patch.dict(os.environ, TERPPILOT_TRYING="1"):          # the minute is a second here
            try: app.Session(lambda **m: None, None, root / "data/calls")
            except RuntimeError as e: r = str(e)
        Slow.over.set(); check(name, r == ("The brain took too long to start." if stays else "Claude cannot be reached.") and swap.came(root / ".update", plan) is stays, r)
    brain.BUSY = False


ALL = dict(words=words, download=download, look=look, news=news, stage=stage, leaving=leaving, switch=switch, owners=owners, cut=cut, trouble=trouble, git=git, session=session)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True)
        try: ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
    import psutil
    for p in psutil.Process().children(recursive=True):
        try: p.kill()
        except psutil.NoSuchProcess: pass
    for _ in range(20):
        shutil.rmtree(OUT, onerror=lambda f, p, _: Path(p).exists() and os.chmod(p, 0o666))          # git writes its files read-only
        if not OUT.exists(): break
        time.sleep(.25)
    print(f"FAILED: {', '.join(failed)}" if failed else "renew: all good", flush=True); os._exit(bool(failed))
