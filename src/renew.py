"""A new version of TerpPilot itself: "is there a new version?", "what's new?", "update yourself."

Once a day at most it asks GitHub which release is the newest, with a request that says nothing about him or this PC; a switch turns that off, and with every part on this PC it only looks when he
asks. What it finds is one line in the panel. An update starts with his own words or his own click and nothing else, and after his yes: the ZIP comes from one address, its SHA-256 has to be the one
that was released with it, it is unpacked beside the running copy and has to pass its own health check there. Then swap.py puts it in place, and takes it back if it does not come up.
"""
import contextlib
import hashlib
import http.client
import io
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections import Counter
from pathlib import Path

import parts
import pc
import privacy
import swap
import tongue
import undo
import words
from pc import Trouble
from swap import same

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "src" and (HERE.parent / "VERSION").is_file() else None         # the folder of an installed copy. The workshop, where all files lie in one folder, is none
SITE = "https://github.com/OnlyTerp/TerpPilot"
NOTES = "https://raw.githubusercontent.com/OnlyTerp/TerpPilot"
STORES = "https://release-assets.githubusercontent.com/", "https://objects.githubusercontent.com/"         # where GitHub sends for the files of a release
DAY, MOST, LONG = 86400, 200_000_000, 900           # seconds; bytes and seconds that a download may have
OWN = {"data", ".venv", ".update", ".git"}          # never part of a release
NEEDED = "VERSION", "CHANGELOG.md", "requirements.txt", "src/app.py", "src/start.py", "src/swap.py", "src/doctor.py", "src/shell/package.json"

# ---- what he says ----------------------------------------------------------
_ME = r"(?:yourself|you|terp ?pilot|terp|this app|this assistant)"
_NEWER = r"(?:new|newer|newest|latest|more recent)"
_VERSION = "(?:version|release|update)"
LOOK = re.compile(rf"(?:(?:is|are) there|check(?: if there(?:'s| is))?(?: for)?|look for) (?:(?:a|an|any|some) )?(?:{_NEWER} )?(?:{_VERSION})s? (?:of|for|to) {_ME}|"
                  rf"(?:is there|do you have|have you got|check(?: if there(?:'s| is))?(?: for)?) (?:a |any )?{_NEWER} version(?: (?:out|available|yet|now))*|(?:are|is) {_ME} (?:up to date|(?:on )?the {_NEWER} version)|"
                  rf"(?:what|which) version (?:are you|of {_ME} is this|of {_ME} do i have)(?: on| running)?|what's your version|(?:does|do) {_ME} (?:need|have) (?:an|any) updates?")
_THIS = rf"(?:{_ME}|(?:this|the {_NEWER}|the last|your {_NEWER}) {_VERSION}|the update)"
NEWS = re.compile(rf"(?:(?:tell|show) me )?(?:what's|what is|whats) new(?: (?:in|with|about) {_THIS})?|(?:tell me )?what(?: has|'s)? changed in {_THIS}")
UPDATE = re.compile(rf"(?:update|upgrade) (?:yourself|terp ?pilot|this assistant)(?: (?:now|to (?:the )?(?:{_NEWER}(?: {_VERSION})?|version \S+)))*|"
                    rf"(?:get|install|take|switch to|go to|download) (?:the|your) {_NEWER} {_VERSION} of (?:yourself|terp ?pilot)|(?:get|install) your (?:own )?(?:update|{_NEWER} version)")
IT = re.compile(r"(?:update|install|get|take)(?: (?:it|that|the update|the new (?:one|version)))(?: now)?|update(?: now)?")          # right after it told him of one


def number(version):
    return tuple(map(int, re.findall(r"\d+", str(version))[:4]))


# ---- fetching --------------------------------------------------------------
class Straight(urllib.request.HTTPRedirectHandler):
    """GitHub sends on to where it keeps the files. Anywhere else ends it."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise Trouble("the download was sent on to another address, so I took nothing")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def allowed(url):
    return url.startswith((SITE + "/releases/", *STORES)) and not re.search(r"\.\.|%2e|\\", url, re.I)


def get(url, most=1_000_000, going=lambda: None):
    """The bytes at this address, or None if there is nothing. No more is sent than the request itself."""
    end = time.time() + LONG
    try:
        with urllib.request.build_opener(Straight, parts.through()).open(urllib.request.Request(url, headers={"User-Agent": "TerpPilot"}), timeout=20) as r:
            some, whole = bytearray(), r.length
            while more := r.read1(65536):           # what is there: read waits until it is full, and the time would not be looked at
                going()
                some += more
                if len(some) > most or time.time() > end:
                    raise Trouble("the download is larger or slower than a release can be, so I took nothing")
            if whole and len(some) < whole:
                raise Trouble("the download broke off")
            return bytes(some)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise Trouble(f"GitHub answered with an error, {e.code}") from e
    except (OSError, http.client.HTTPException) as e:
        raise Trouble("I could not reach GitHub") from e


def newest(version=""):
    """(version, SHA-256 of its ZIP) of the newest release, or of this one. Both stand in one small file."""
    at = f"{SITE}/releases/" + (f"download/v{version}" if version else "latest/download") + "/SHA256SUMS.txt"
    found = get(at)
    if found is None:                           # in the first minutes after a release GitHub's way to it can lead nowhere
        time.sleep(3)
        found = get(at)
    if found is None:
        raise Trouble("GitHub shows no checksum for the newest release, and without that I take nothing. If it came out just now, try again in a few minutes")
    m = re.search(r"(?m)^([0-9a-f]{64}) [ *]TerpPilot-(\d+(?:\.\d+)+)\.zip\s*$", found.decode("utf-8", "replace"))
    if not m or version and m[2] != version:
        raise Trouble("what GitHub answered is no list of checksums")
    return m[2], m[1]


def fetch(version, sha, going=lambda: None):
    """name -> bytes of every file in that release. One name that does not belong there spoils all of it."""
    data = get(f"{SITE}/releases/download/v{version}/TerpPilot-{version}.zip", MOST, going)
    if data is None:
        raise Trouble(f"the file of {version} is not there")
    if hashlib.sha256(data).hexdigest() != sha:
        raise Trouble("what arrived is not what was released: its checksum is another one. I threw it away")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        files = [i for i in z.infolist() if not i.is_dir()]
        for i in files:
            top, *bits = i.filename.split("/")
            if top != "TerpPilot" or not bits or bits[0].casefold() in OWN or any(b != b.rstrip(". ") or not b or re.search(r'[<>:"|?*\\\x00-\x1f]', b) for b in bits):
                raise Trouble("there are files in it that do not belong into a release")
        if len(files) > 5000 or sum(i.file_size for i in files) > MOST:
            raise Trouble("it is larger than a release can be")
        return {i.filename.split("/", 1)[1]: z.read(i) for i in files}
    except (zipfile.BadZipFile, zlib.error, NotImplementedError, EOFError, RuntimeError) as e:
        raise Trouble("the file of the release is broken") from e


# ---- which files change ----------------------------------------------------
def compare(root, new, old):
    """What has to happen to the files: (for swap.py, those that he changed and the new version too, those that only he changed).
    new: the files of the new version. old: how each was released, for the version that is here now."""
    p, his, kept = dict(files=[], gone=[], fresh=[], before={}, bytes={}), [], []
    # ZIP names preserve case. Only borrow an earlier spelling if it identifies
    # this very file on disk and neither release has competing spellings.
    previous = {}
    for name in old:
        previous.setdefault(name.casefold(), []).append(name)
    low = Counter(name.casefold() for name in new)
    for f in sorted(new):
        at = root / f
        data = at.read_bytes() if at.exists() else None
        now = same(data) if data is not None else None
        if now is None:
            p["fresh"].append(f)
        elif now == (to := same(new[f])):
            continue
        else:
            prior = old.get(f)
            if prior is None and low[f.casefold()] == 1:
                names = previous.get(f.casefold(), ())
                if len(names) == 1 and (root / names[0]).is_file() and at.samefile(root / names[0]):
                    prior = old[names[0]]
            if now != prior:                   # he changed it, or has something of his own under that name
                if prior == to:                # and the new version did not: his stays
                    kept.append(f)
                    continue
                his.append(f)
        p["files"].append(f)
        p["before"][f] = now
        p["bytes"][f] = hashlib.sha256(data).hexdigest() if data is not None else None
    for f in sorted(old):
        if f.casefold() not in low and (root / f).is_file() and same(data := (root / f).read_bytes()) == old[f]:
            p["gone"].append(f)
            p["before"][f] = old[f]
            p["bytes"][f] = hashlib.sha256(data).hexdigest()
    return p, his, kept


def other(read):
    """The parts from other makers that a version runs on: its Python packages, and the program that draws the window."""
    try:
        return read("requirements.txt").decode("utf-8", "replace").split(), json.loads(read("src/shell/package.json")).get("devDependencies")
    except (OSError, ValueError, AttributeError):
        return None


# ---- what is new -----------------------------------------------------------
def notes(text, to, since=""):
    """The lines of CHANGELOG.md for the versions after `since` up to `to`, or for `to` alone: (New or Fixed, title, sentences, what to try)."""
    out, take, kind = [], False, ""
    for line in text.splitlines():
        if m := re.match(r"## (\d+(?:\.\d+)+)", line):
            take = number(since) < number(m[1]) <= number(to) if since else number(m[1]) == number(to)
        elif line.startswith("### "):
            kind = line[4:].strip()
        elif take and kind in ("New", "Fixed") and line.startswith("- "):
            line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line[2:].strip()).replace("`", "")
            m = re.match(r"\*\*(.+?)\*\*\s*(.*?)\s*(?:Try this: (\".+?\").*)?$", line)
            out.append((kind, m[1].rstrip(".:"), m[2], m[3] or "") if m else (kind, "", line, ""))
    return out


DULL = set("this that with what your from have when they them then than only into there about does will would could make please open show just like want also after before every".split())


def common(text):
    return {w for w in re.findall(r"[^\W\d_]{4,}", text.casefold())} - DULL


def best(found, used, most=3):
    """The ones about what he does here, going by the words of his own requests. New things before repairs; without any requests, the order of the list."""
    often = Counter(w for x in found for w in common(" ".join(x)))
    worth = {x: sum(math.log1p(used[w]) / often[w] for w in common(" ".join(x)) if used[w]) for x in found}
    return sorted(found, key=lambda x: (x[0] != "New", -worth[x]))[:most]


def aloud(x):
    _, title, text, to_try = x
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z\"])", text)[0]
    return words.shown((f"{title}: " if title else "") + first + (f" Try {to_try}" + "." * (to_try[-2:-1] not in ".?!") if to_try else ""))


# ---- the add-on ------------------------------------------------------------
def clear_update(home, plan):
    """Caller holds swap.lock. Recovery stays possible until both journals agree and old/ has left its name."""
    if (home / "half").exists() or swap.read(home) != plan:
        raise Trouble("another update is in progress")
    if plan:
        if plan["state"] not in ("back", "done"):
            raise Trouble("the earlier update needs to finish first")
        # A damaged primary or a stale switching spare must not become the
        # only journal after an interruption in cleanup.
        swap.mark(home, plan.copy())
    old, spent = home / "old", home / ("finished-" + os.urandom(8).hex())
    if old.exists():
        if not plan:
            raise Trouble("an earlier update needs recovery")
        old.rename(spent)               # atomic or nothing. Keep both receipts if it is busy
    clear_stage(home)
    # Even if Windows will not delete a read-only original, it can no
    # longer look like the only way back from an interrupted update.
    if spent.exists():
        shutil.rmtree(spent, ignore_errors=True)


def clear_stage(home):
    """Only while holding the lock, before switching or after retirement."""
    for name in ("spare.json", "plan.json", "up", "room", "swap.py"):
        (home / name).unlink(missing_ok=True)
    if (home / "new").exists():
        shutil.rmtree(home / "new")


def clear_empty(home):
    # The lock has to be closed first. A concurrent user holds it open
    # on Windows. Never recursively remove a folder we no longer own.
    with contextlib.suppress(OSError):
        (home / "lock").unlink(missing_ok=True)
        home.rmdir()


class Renew:
    DO, PROMPT = {"renew"}, ""          # the planner is not told of it: what a model wants never replaces the program

    def __init__(self, host):
        self.host, self.over, self.told_at, self.at_work = host, threading.Event(), -1e9, threading.Lock()
        self.file, self.home = host.data / "news.json", ROOT and ROOT / ".update"
        if ROOT:
            threading.Thread(target=self.after, daemon=True).start()
            if getattr(host.s, "real", False):              # no test asks GitHub by itself
                threading.Thread(target=self.watch, daemon=True).start()

    def quick(self, text, window=None):
        ways = [text]
        if re.search(r"(?i)\bterp ?pilot\W*$", getattr(self.host, "asked", "")):           # "update TerpPilot": its name at the end was taken for calling it
            ways.append(text + " terppilot")
        for act, rule in (("look", LOOK), ("news", NEWS), ("update", UPDATE)):
            if any(map(rule.fullmatch, ways)):
                return privacy.Sure(do="renew", act=act, **(dict(more=True) if act != "update" else {}))         # more: he may go on, "of Blender", "in this document"
        return privacy.Sure(do="renew", act="update") if time.monotonic() - self.told_at < 120 and IT.fullmatch(text) else None

    def serve(self, step, window=None):
        job = (getattr(self.host.s, "job", None) or [None])[-1]         # what a schedule, a watcher or a guide hands in is marked: he did not ask for it just now
        if not isinstance(step, privacy.Sure) or getattr(self.host.terppilot, "guest", None) or undo.routine(self.host) or isinstance(job, queue.Queue) and getattr(job, "waits", False):
            raise Trouble("only the user's own words start that, not a routine, a page or another program")
        return tongue.say(dict(look=self.look, news=self.news, update=self.update)[step["act"]]())

    def told(self, step):
        # History records this step even if he declines or the new version has yet to start.
        return dict(news="Read what is new", update="Requested a TerpPilot update").get(step.get("act"), "Looked for a new version")

    def around(self):
        return ""

    def stop(self):
        pass

    def close(self):
        self.over.set()

    # ---- looking -----------------------------------------------------------
    def kept(self):
        try:
            d = json.loads(self.file.read_text("utf-8"))
            return d if type(d) is dict else {}
        except (OSError, ValueError):
            return {}

    def keep(self, **new):
        try:
            pc.keep(self.file, json.dumps(self.kept() | new))
        except Trouble:
            pass

    def wanted(self):
        """May it look by itself? His switch says so, and nothing goes out by itself where every part is on this PC."""
        try:
            on = json.loads((self.host.data / "settings.json").read_text("utf-8-sig")).get("news", True)
        except FileNotFoundError:
            on = True
        except (OSError, ValueError, AttributeError):
            return False           # he may have switched it off. Look again when the settings can be read
        return on is not False and not parts.stays()

    def ask(self, *, requested=False):
        """The newest version and its checksum. The time is written down first, so a look that fails is the one of that day as well."""
        self.keep(looked=time.time())
        to, sha = newest()
        self.keep(to=to)
        self.line(to, requested=requested)
        return to, sha

    def line(self, to, *, requested=False):
        """The one line in the panel, or none when there is nothing newer."""
        here = parts.version()
        notice = dict(t="news", now=here, to=to if number(to) > number(here) else "")
        if requested:
            notice["requested"] = True       # a spoken or typed request, even if daily checks are off
        self.host.push(**notice)

    def watch(self):
        if (to := self.kept().get("to")) and self.wanted():
            self.line(to)
        while not self.over.wait(60):           # not in the first minute: that one is his
            self.daily()

    def daily(self):
        if 0 <= time.time() - (self.kept().get("looked") or 0) < DAY or not self.wanted():
            return
        try:
            self.ask()
        except Trouble as e:                    # no internet, or no release: nobody asked, so nobody hears of it
            self.host.log("note", text=f"no look for a new version: {e}")

    def look(self):
        here = parts.version()
        try:
            to, _ = self.ask(requested=True)
        except Trouble as e:                    # which one he has is known without the internet, and that may be all he asked
            raise Trouble(f"{e}. You are on {here}") from e
        if number(to) > number(here):
            self.told_at = time.monotonic()
            return f"Yes, {to} is out, and you are on {here}. Say \"what's new\" or \"update yourself\"."
        return f"You are on {here}, and that is the newest." if number(to) == number(here) else f"You are on {here}, which is newer than the newest release, {to}."

    def news(self):
        here, text = parts.version(), None
        to = here
        try:
            to, _ = self.ask(requested=True)
            if number(to) > number(here):
                text = get(f"{NOTES}/v{to}/CHANGELOG.md")
        except Trouble:
            pass                                # then what is in the version he has
        if text:
            found, self.told_at = notes(text.decode("utf-8", "replace"), to, here), time.monotonic()
        else:
            to = here
            found = notes((ROOT / "CHANGELOG.md").read_text("utf-8", "replace"), here) if ROOT and (ROOT / "CHANGELOG.md").is_file() else []
        if not found:
            return f"I could not read what is new in {to}. It is on the project's page on GitHub, under releases."
        lead, end = (f"In {to}, which you do not have yet:", " Say \"update yourself\" to get it.") if text else (f"In {here}, the version you have:", "")
        return self.his_language(" ".join([lead, *map(aloud, best(found, self.used()))]) + end)

    def used(self):
        """The words of his own requests of the last weeks, counted. They are only looked at here."""
        n = Counter()
        for path in sorted((self.host.data / "calls").glob("*.jsonl"))[-40:]:
            try:
                for line in path.read_text("utf-8", "replace").split("\n"):          # not splitlines: that also cuts at U+2028 and U+0085, which stand in JSON as they are
                    if '"trace"' in line:
                        n.update(common(str(json.loads(line).get("goal") or "")))
            except (OSError, ValueError, AttributeError):
                continue
        return n

    def his_language(self, text):
        if tongue.code == "en":
            return text
        try:
            return self.host.brain("fast").ask(f"Say this to the user in {tongue.ALL[tongue.code]['english']}. Keep every version number, and leave nothing out: {text}")["final"].strip() or text
        except Exception as e:
            self.host.log("note", text=f"what is new, not translated: {e!r}"[:200])
            return text

    # ---- updating ----------------------------------------------------------
    def update(self):
        here = parts.version()
        if not ROOT:
            return "This copy was not installed from a release, so I leave it alone."
        if swap.read(self.home) and swap.busy(self.home) or not self.at_work.acquire(blocking=False):
            return "I am at it already."
        try:
            previous = swap.read(self.home)
            if previous and previous["state"] not in ("done", "back") or not previous and (self.home / "old").exists():
                raise Trouble("an earlier update has not finished. Start TerpPilot again to recover it first")
            clone = self.clone()
            to, sha = self.ask(requested=True)
            if number(to) <= number(here):
                return f"You are on {here}, and that is the newest."
            agents = any(getattr(a, "state", "") in ("working", "needs_you") for a in getattr(self.host.addons.get("workers"), "all", None) or [])
            ends = ("Your call ends" if self.host.live else "I close for a moment") + ", background agents that are still working stop" * agents
            making = any(getattr(j, "state", "") in ("working", "queued", "needs_you") for j in getattr(self.host.addons.get("media"), "jobs", None) or [])
            left = any(j.state in ("working", "queued") and not j.halted and j.at < len(j.rows) for j in getattr(self.host.addons.get("programs"), "jobs", None) or [])       # winget itself goes on without this program, and nobody begins with the next one
            if self.host.approve(f"Update TerpPilot from {here} to {to}", f"{HOW_LONG}. {ends}, and I start again by myself. {'The video or file I am still making stops, and you have to ask for it again. ' * making}{'The program I am on now finishes, but the others I have not begun stay as they are, and you have to ask for them again. ' * left}Your settings, history and add-ons stay. If {to} does not come up, {here} comes back") is not True:
                return f"Okay, I stay on {here}."
            self.home.mkdir(exist_ok=True)
            try:
                with swap.lock(self.home) as mine:
                    if not mine:
                        raise Trouble("another update is in progress")
                    clear_update(self.home, previous)
                    try:
                        note = self.stage(here, to, sha, clone)
                    except BaseException:        # including Stop. Nothing was switched under this lock
                        with contextlib.suppress(OSError):
                            clear_stage(self.home)
                        raise
            except BaseException:
                clear_empty(self.home)
                raise
            self.go()                            # if launch fails, startup can still settle the ready plan
            threading.Thread(target=self.leave, daemon=True).start()
            return f"{to} is here and passed its check. I close now and come back as {to}.{note}"
        except OSError as e:
            raise Trouble("the disk is full" if swap.full(e) else f"{Path(e.filename).name if e.filename else 'a file'} could not be written") from e
        finally:
            self.at_work.release()

    def tell(self, text):
        self.host.push(t="saying", text=text)

    def git(self, *a, wait=60):
        try:
            return subprocess.run([shutil.which("git") or "git", "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, creationflags=swap.HIDE, timeout=wait)
        except (OSError, subprocess.SubprocessError) as e:
            raise Trouble("this copy was made with git, and git did not answer. Close me and run update.cmd in my folder") from e

    def clone(self):
        """Was this copy made with git? One with changes of his own is left alone."""
        if not (ROOT / ".git").exists():
            return False
        r = self.git("status", "--porcelain", "--untracked-files=no")
        if r.returncode:
            raise Trouble("this copy was made with git, and git cannot read it. Close me and run update.cmd in my folder, it says what is in the way")
        if r.stdout.strip():
            raise Trouble("this copy is a git clone with changes of your own, so I leave it alone. Commit them, or put them aside with: git stash. Then close me and run update.cmd in my folder")
        checkout = self.git("rev-parse", "HEAD", "--symbolic-full-name", "HEAD")
        if checkout.returncode or len(checkout.stdout.splitlines()) != 2:
            raise Trouble("I could not check which Git revision this is, so I left it alone")
        return checkout.stdout.splitlines()

    def commit(self, to):
        """What git calls that release, once it is sure that it only goes forward from here."""
        ref, behind = f"refs/tags/v{to}", lambda: self.git("merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD").returncode == 0
        if self.git("fetch", "--quiet", SITE + ".git", ref, wait=300).returncode:
            raise Trouble("git could not get the new version")
        if not behind() and (ROOT / ".git/shallow").exists():           # it came without its history
            self.git("fetch", "--quiet", "--unshallow", SITE + ".git", ref, wait=300)
        if not behind():
            raise Trouble("this copy is a git clone with commits that the release does not have, so I leave it alone. Close me and run update.cmd in my folder, it says how to bring them together")
        return self.git("rev-parse", "FETCH_HEAD^{commit}").stdout.strip()

    def stage(self, here, to, sha, clone):
        """All of the new version beside this one, checked and tried, and the plan for swap.py. What is said about his own changes comes back."""
        going, home, new = self.host.terppilot.check, self.home, self.home / "new"
        self.tell(f"Getting {to}")
        files = fetch(to, sha, going)
        if missing := [f for f in NEEDED if f not in files]:
            raise Trouble(f"{missing[0]} is missing in that release, so I took nothing")
        if files["VERSION"].decode("utf-8", "replace").strip() != to:
            raise Trouble("the file of the release is of another version, so I took nothing")
        commit = self.commit(to) if clone else ""
        old = {f: same((ROOT / f).read_bytes()) for f in self.git("ls-files", "-z").stdout.split("\0") if f and (ROOT / f).is_file()} if clone else self.released(here, going)
        need = 2 * sum(map(len, files.values())) + 50_000_000
        if shutil.disk_usage(ROOT).free < need:
            raise Trouble(f"there is too little room on the disk. It takes {need // 1_000_000} MB for a moment")
        plan, his, kept = compare(ROOT, files, old)
        # The user could have saved a tracked file during approval or the
        # download. Never adopt that edit as the clean release baseline.
        if self.clone() != clone:
            raise Trouble("the Git checkout changed during the update, so I left it alone")
        files |= {f: (ROOT / f).read_bytes() for f in kept}             # so that what is tried is what will be there
        if other(lambda f: (ROOT / f).read_bytes()) != other(files.get):
            raise Trouble(f"{to} also needs new parts from other makers, and those I do not install by myself. Close me and run update.cmd in my folder, it brings them")
        for f, data in files.items():
            going()
            (new / f).parent.mkdir(parents=True, exist_ok=True)
            with open(new / f, "wb") as one:
                one.write(data)
                one.flush()
                os.fsync(one.fileno())          # on the disk, and not only on its way there
        self.tell(f"Trying {to} before I switch")
        if wrong := self.wrong(new / "src", going):
            raise Trouble(f"{to} does not work on this PC, so I stay on {here}. Its check says: {wrong}")
        if h := next((f for f in plan["files"] + plan["gone"] if f not in plan["fresh"] and swap.held(ROOT / f)), None):
            raise Trouble(f"{h} is open in another program. Close it there and ask me again")
        note = self.aside(here, his, bool(old))
        shutil.copyfile(HERE / "swap.py", home / "swap.py")
        (home / "room").write_bytes(os.urandom(200_000))                # the last lines of the switch fit in here if the disk is full by then
        local = "local" in (parts.now()["brain"]["use"], parts.now()["thinker"]["use"])
        swap.mark(home, plan, **{"state": "ready", "from": here, "to": to, "pid": os.getpid(), "born": swap.born(os.getpid()), "start": [str(python("pythonw")), "-E", str(ROOT / "src/start.py")],
                                 "wait": 495 if local else 255, "commit": commit, "checkout": clone, "git": shutil.which("git") or "", "note": note})       # wait: all that app.py gives itself for a start. Its window 60 s, a server 4, sign-ins 25, the brains 60 (on this PC 300), its ears 90
        return note

    def released(self, here, going):
        """How the files of this version were released, to know which of them he changed. {} if nobody can tell any more."""
        try:
            return {f: same(data) for f, data in fetch(here, newest(here)[1], going).items()}
        except Trouble as e:
            self.host.log("note", text=f"how {here} was released: {e}")
            return {}

    def aside(self, here, his, sure):
        """His own changes in files that the new version changes too are kept in data/changed."""
        for f in his:
            to = self.host.data / "changed" / here / f
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, to)
        if not his:
            return ""
        if not sure:
            return f" I could not tell which of my files you had changed, so the old ones are in data/changed/{here}."
        return f" You had changed {his[0] + ', and so did they. Yours is' if len(his) == 1 else f'{len(his)} files that they changed too. Yours are'} in data/changed/{here}."

    def wrong(self, new, going):
        """What the new copy's own health check finds and this copy's does not. It runs in its own folder, with his setup."""
        import stage
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", TERPPILOT_SETUP=str(parts.FILE), TERPPILOT_ELECTRON=str(stage.ELECTRON))

        def ran(src, *a):
            p, got, end = subprocess.Popen([str(python()), "-E", *a], cwd=src, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=swap.HIDE), [], time.time() + 300
            t = threading.Thread(target=lambda: got.append(p.communicate()), daemon=True)
            t.start()
            try:
                while t.is_alive() and time.time() < end:
                    going()
                    t.join(.1)
            finally:
                if p.poll() is None:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=swap.HIDE)
            return (p.poll(), *(x.decode("utf-8", "replace") for x in got[0])) if got else (1, "", "no answer within five minutes")

        def bad(src):
            code, text, error = ran(src, str(src / "doctor.py"), "--json")
            try:
                return {c["name"]: c.get("seen") or "missing" for c in json.loads(text[text.index("{"):])["checks"] if c["needed"] and not c["ok"]}
            except (ValueError, KeyError, TypeError):
                return {"the health check": (error.strip().splitlines() or ["it did not run"])[-1]}
        code, _, error = ran(new, "-c", "import sys; sys.path.insert(0, '.'); import app")
        if code:
            return (error.strip().splitlines() or ["it does not start"])[-1][:200]
        found = bad(new)
        before = bad(ROOT / "src") if found else {}
        return "; ".join(f"{name}, {seen}" for name, seen in found.items() if name not in before)[:300]

    def go(self):
        """swap.py waits in a program of its own, outside the parts that change, until this one has ended."""
        subprocess.Popen([getattr(sys, "_base_executable", "") or sys.executable, "-I", str(self.home / "swap.py")], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True, creationflags=0x00000008 | 0x00000200)
        end = time.time() + 15
        while not swap.busy(self.home):
            if time.time() > end:
                raise Trouble("the switch did not start, so nothing was changed")
            time.sleep(.1)

    def leave(self):
        """What he dictates, types into the bar, or has asked for meanwhile, is finished first, for ten minutes at most. swap.py waits longer than that."""
        s, end, still = self.host.s, time.time() + 600, 0
        while time.time() < end and still < 15:         # a second and a half of nothing: until the answer begins, and between his last word and what is done for it, nothing shows either
            time.sleep(.1)
            still = 0 if self.host.engaged or s.drafting or (head := s.head) and not head.idle or s.jobs.qsize() else still + 1           # idle: it only reads the window ahead
        self.host.push(t="renewed")

    def after(self):
        """The first start after an update: how it went, once. He asked for it, so he hears it."""
        plan, end = swap.read(self.home), time.time() + 400
        while plan and plan["state"] not in ("done", "back") and time.time() < end:
            if self.over.wait(.3):
                return
            if swap.came(self.home, plan) and not swap.busy(self.home):         # the switcher is gone, and this one is up
                swap.settle(self.home)
            plan = swap.read(self.home)
        if not plan or plan["state"] not in ("done", "back"):
            return
        while not getattr(self.host.s, "terppilot", None):
            if self.over.wait(.2):
                return
        if self.over.wait(2):                   # "Ready" wipes the bar
            return
        with self.at_work:
            try:
                with swap.lock(self.home) as mine:
                    if not mine:
                        return
                    clear_update(self.home, plan)
            except (OSError, Trouble):
                return                         # a busy file can wait until the next start
            clear_empty(self.home)
        here, done = parts.version(), plan["state"] == "done"
        self.host.say(tongue.say(f"I'm on {here} now." if done else f"The update to {plan['to']} did not work: {plan['why']}. I'm on {here} again, and nothing of yours has changed.") + plan["note"] * done)
        self.line(self.kept().get("to") or here)


def up():
    """The app says that it is there. That ends a switch, if one is going on."""
    if ROOT:
        with contextlib.suppress(OSError):
            swap.up(ROOT / ".update", parts.version())
    os.environ.pop("TERPPILOT_TRYING", None)


HOW_LONG = "It takes a minute or two"


def python(name="python"):
    return ROOT / f".venv/Scripts/{name}.exe"
