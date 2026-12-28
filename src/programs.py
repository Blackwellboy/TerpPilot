"""Programs by name: "install VLC", "update everything", "uninstall that". Windows' own winget does it; this part finds the right one, asks, and looks afterwards.

Three rules. Nothing is installed on a guess: only a program whose name is exactly what he said gets a card, everything else is a question.
His yes is for what stands on the card: that id, that version, from winget's own list and no other. And "done" is only said when Windows lists it.
"""
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
import uuid
import winreg
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import reflex
import words
from pilot import No, Unsure
from pc import Trouble, news
from system import listed, nice

WINGET = []                     # the program to run. A test puts its stand-in here
FRESH, NEAR, LONG = 180, 120, 600       # seconds a question of ours stays open; "remove that" still means the program just spoken of; after which an installer probably waits for him
OPEN = {"queued", "working"}
# What people say, and the one program they mean by it, where winget's own search has nothing or several under that name. Each id was looked up.
KNOWN = dict(x.split("=") for x in """vlc=VideoLAN.VLC vlcmediaplayer=VideoLAN.VLC googlechrome=Google.Chrome mozillafirefox=Mozilla.Firefox microsoftedge=Microsoft.Edge chrome=Google.Chrome firefox=Mozilla.Firefox thunderbird=Mozilla.Thunderbird edge=Microsoft.Edge brave=Brave.Brave opera=Opera.Opera spotify=Spotify.Spotify discord=Discord.Discord
steam=Valve.Steam epic=EpicGames.EpicGamesLauncher epicgames=EpicGames.EpicGamesLauncher epicgameslauncher=EpicGames.EpicGamesLauncher gog=GOG.Galaxy goggalaxy=GOG.Galaxy obs=OBSProject.OBSStudio obsstudio=OBSProject.OBSStudio
7zip=7zip.7zip winrar=RARLab.WinRAR notepad++=Notepad++.Notepad++ vscode=Microsoft.VisualStudioCode visualstudiocode=Microsoft.VisualStudioCode cursor=Anysphere.Cursor git=Git.Git githubdesktop=GitHub.GitHubDesktop
python=Python.Python.3.14 node=OpenJS.NodeJS.LTS nodejs=OpenJS.NodeJS.LTS docker=Docker.DockerDesktop dockerdesktop=Docker.DockerDesktop ffmpeg=Gyan.FFmpeg ollama=Ollama.Ollama lmstudio=ElementLabs.LMStudio claude=Anthropic.Claude
zoom=Zoom.Zoom slack=SlackTechnologies.Slack teams=Microsoft.Teams microsoftteams=Microsoft.Teams telegram=Telegram.TelegramDesktop signal=OpenWhisperSystems.Signal notion=Notion.Notion obsidian=Obsidian.Obsidian figma=Figma.Figma
blender=BlenderFoundation.Blender gimp=GIMP.GIMP.3 krita=KDE.Krita inkscape=Inkscape.Inkscape audacity=Audacity.Audacity handbrake=HandBrake.HandBrake libreoffice=TheDocumentFoundation.LibreOffice sharex=ShareX.ShareX
powertoys=Microsoft.PowerToys qbittorrent=qBittorrent.qBittorrent bitwarden=Bitwarden.Bitwarden 1password=AgileBits.1Password dropbox=Dropbox.Dropbox googledrive=Google.GoogleDrive
adobereader=Adobe.Acrobat.Reader.64-bit acrobatreader=Adobe.Acrobat.Reader.64-bit""".split())
# winget's exit codes (they all begin with 8A15), as he would want to hear them
WHY = {0x08: "the download failed", 0x10: "there is no version for this PC", 0x11: "the file was not the one winget expects, so it was not run", 0x14: "winget does not have that version any more", 0x19: "it needs administrator rights", 0x2B: "winget has no update that fits this PC",
       0x2D: "Windows' security check stopped it", 0x2E: "the download was cut off", 0x2F: "it came without an uninstaller", 0x30: "its own uninstaller failed", 0x3A: "a rule on this PC forbids it", 0x45: "winget could not reach its list of programs",
       0x46: "winget wants its own terms accepted first: run winget list once in a terminal", 0x49: "its installer failed", 0x4B: "winget could not reach its list of programs", 0x56: "it cannot be installed as administrator, and I run as one", 0x68: "it is pinned to the version you have", 0x86: "the download came out empty",
       0x8E: "the new version installs in another way; remove the old one first", 0x101: "it is open; close it and ask me again", 0x102: "Windows is still installing something else", 0x103: "it is open; close it and ask me again", 0x104: "something it needs is missing", 0x105: "the disk is full",
       0x106: "there is not enough memory", 0x107: "there is no internet", 0x10A: "the PC has to restart first", 0x10C: "it was cancelled", 0x10E: "you have a newer version already", 0x10F: "a rule on this PC forbids it", 0x111: "another program is using it; close that and ask me again",
       0x113: "it does not run on this PC", 0x114: "its installer cannot update it; remove the old one first"}
RESTART = {3010, 1641, 0x8A150109, 0x8A15010B}          # it worked, and Windows has to start again to finish


# ---- names -----------------------------------------------------------------------
def key(text):
    """Notepad++ and "notepad plus plus", 7-Zip and "7 zip", Paint.NET and "paint dot net" are one name. Letters of every script stay."""
    text = re.sub(r"(?i)\bplus plus\b", "++", re.sub(r"(?i)\b(?:dot|dash)\b", "", unicodedata.normalize("NFKC", str(text))))
    return "".join(c for c in text.casefold() if c.isalnum() or c in "+#")


def forms(text):
    """The same with its numbers written out and not: "seven zip" is 7-Zip, but OneDrive is not 1Drive."""
    return {key(text), key(" ".join(words.DIGITS.get(w, w) for w in str(text).casefold().split()))} - {""}


def names(row):
    """What a program can be called: its name, also without "(x64)", without the version behind it and without its maker in front."""
    out = {row["name"], re.sub(r"\s*\([^)]*\)", "", row["name"])}
    out |= {re.sub(r"(?i)[\s-]+(?:version\s+)?v?\d+(?:\.\d+)+\S*$", "", x) for x in out}
    maker = key(row["id"].split(".")[0])
    return ({key(x) for x in out} | {k[len(maker):] for k in map(key, out) if k.startswith(maker)}) - {""}


def called(row):
    """The name to say: Windows writes "7-Zip 26.05 (x64 edition)"."""
    return words.shown(re.sub(r"(?i)\s*\((?:x64|x86|64-bit|user|x64 edition|en-us)\)", "", row["name"])).strip()[:80] or row["id"]


# ---- winget ------------------------------------------------------------------------
def winget():
    """Where it is. Never one that merely lies in the folder we were started from."""
    if WINGET:
        return WINGET
    for place in [os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps"), *os.environ.get("PATH", "").split(os.pathsep)]:
        if os.path.isabs(place) and os.path.exists(path := os.path.join(place, "winget.exe")):
            return [path]
    raise Trouble("Windows' package manager, winget, is not on this PC. It comes with App Installer from the Microsoft Store. A Windows without the Store, such as LTSC or Server, gets it from github.com/microsoft/winget-cli/releases")


def ask(*args, wait=60):
    """Only looks something up, so it may be asked again. Gives (exit code, text)."""
    more, pauses = ["--output-locale", "en-US"], [.3, 1, 3, 5]
    while True:
        try:
            r = subprocess.run([*winget(), *args, "--disable-interactivity", *more], stdin=subprocess.DEVNULL, capture_output=True, timeout=wait, creationflags=0x08000000)
        except subprocess.TimeoutExpired:
            raise Trouble("winget did not answer")
        except OSError as e:
            raise Trouble(f"winget does not start: {e.strerror or e}")
        code = r.returncode & 0xFFFFFFFF
        if more and code == 0x8A150002:         # an older one does not know these two words
            more = []
        elif not pauses or code == 0 or code & 0xFFF in WHY and code & 0xFFF not in (0x45, 0x4B):
            return code, r.stdout.decode("utf-8", "replace")
        else:                                   # it trips over itself for some seconds, above all on a new PC, or renews its list
            time.sleep(pauses.pop(0))
            more = more if len(pauses) > 2 else []


def reason(code):
    return WHY.get(code & 0xFFF if code >> 16 == 0x8A15 else {1602: 0x10C, 1223: 0x10C, 1618: 0x102}.get(code)) or f"winget ended with code {code if code < 0x80000000 else f'{code:X}'}"


def spots(text):
    """In which column of a table each letter stands: Chinese and Japanese ones are two wide."""
    at, out = 0, []
    for c in text:
        out.append(at)
        at += 0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
    return out


def tables(text, *last):
    """The tables winget prints, as lists of rows. Columns are told by where they stand and not by their headings, which can be in his language.
    last: what can come after name, id and version. If there are fewer columns, the first of these are the ones missing."""
    lines, out = [x.rstrip() for x in re.split(r"[\r\n]+", text)], []
    cut = lambda x, a, b: "".join(c for c, p in zip(x, spots(x)) if a <= p < b).strip()
    for n, line in enumerate(lines[1:], 1):
        if not re.fullmatch(r"-{10,}", line):
            continue
        head, rows = lines[n - 1], []
        starts = [spots(head)[m.start()] for m in re.finditer(r"\S+", head)]
        free = lambda x, s: not s or not cut(x, s - 1, s)           # a column has a gap in front of it
        for x in lines[n + 1:]:
            if len(starts) < 3 or not free(x, starts[1]) or not cut(x, starts[2], 10 ** 6):         # every row has a version. What follows the table is a sentence
                break
            rows.append(x)
        starts = [s for s in starts if all(free(x, s) for x in rows)]           # a heading of two words is one column
        while len(starts) > 3 + len(last):          # and so it is where nothing stands under the second word
            starts.remove(next((s for s, e in zip(starts[3:], starts[4:]) if not any(cut(x, s, e) for x in rows)), starts[-1]))
        fields = ["name", "id", "version", *last[max(0, len(last) + 3 - len(starts)):]]
        rows = [dict(dict.fromkeys(last, ""), **{f: cut(x, a, b) for f, a, b in zip(fields, starts, [*starts[1:], 10 ** 6])}) for x in rows]
        out.append([r for r in rows if r["name"] and r["id"] and "\u2026" not in r["id"]])          # an id that was cut off is no id
    return out


def search(name):
    return listing(name, int(time.time() / 60))


@lru_cache(64)
def listing(name, minute):              # the same name is often asked for twice: by his words, and then by the brain
    code, text = ask("search", "--query", name, "--source", "winget", "--count", "200")
    if code not in (0, 0x8A150014):
        raise Trouble(reason(code))
    return next(iter(tables(text, "match")), [])


def show(id):
    """What winget says about exactly this id: its name, maker, version and licence. None if there is no such thing."""
    code, text = ask("show", "--id", id, "--exact", "--source", "winget")
    lines = [x.rstrip() for x in re.split(r"[\r\n]+", text) if x.strip()]
    at = next((n for n, x in enumerate(lines) if x.endswith(f"[{id}]")), None)
    if code == 0x8A150014 or not code and at is None:
        return None
    if code:
        raise Trouble(reason(code))
    said = [x.partition(":") for x in lines[at + 1:] if not x.startswith(" ")]
    get = lambda label, n: next((v.strip() for k, _, v in said if k == label), said[n][2].strip() if n is not None and len(said) > n else "")       # in another language only the order is known
    return dict(name=re.sub(r"^\W*Found ", "", lines[at][:-len(id) - 2]).strip(), id=id, version=get("Version", 0), maker=get("Publisher", 1), licence=get("License", None))


def here(id="", source=""):
    """What is installed, or only the one with this id."""
    code, text = ask("list", *(["--id", id, "--exact"] if id else []), *(["--source", source] if source else []))
    if code == 0x8A150046 and not source:           # Microsoft's store wants its terms accepted first. That is his to do, and winget's own list has none
        return here(id, "winget")
    if code not in (0, 0x8A150014):
        raise Trouble(reason(code))
    rows = next(iter(tables(text, "available", *([] if source else ["source"]))), [])
    return [dict(r, source=source or r["source"]) for r in rows if not id or r["id"] == id]


def updates():
    """What has an update. The second table winget prints is of programs that it leaves alone unless they are named."""
    code, text = ask("upgrade", "--source", "winget")
    if code not in (0, 0x8A150014, 0x8A15002B):
        raise Trouble(reason(code))
    all_ = [[r for r in t if r["available"]] for t in tables(text, "available")]
    return (all_ or [[]])[0], [r for t in all_[1:] for r in t]


def makers():
    """Who made what is installed, as each program told Windows: by its key there and by its name."""
    out = {}
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for part in ("", "WOW6432Node\\"):
            try:
                with winreg.OpenKey(hive, rf"SOFTWARE\{part}Microsoft\Windows\CurrentVersion\Uninstall") as top:
                    for own in [winreg.EnumKey(top, n) for n in range(winreg.QueryInfoKey(top)[0])]:
                        try:
                            with winreg.OpenKey(top, own) as one:
                                who = str(winreg.QueryValueEx(one, "Publisher")[0]).strip()
                                out.setdefault(own, who)
                                out.setdefault(str(winreg.QueryValueEx(one, "DisplayName")[0]).strip(), who)
                        except OSError:
                            continue
            except OSError:
                continue
    return out


def signed(rows):
    """The same rows with their makers. A single one is looked up in winget if Windows does not know."""
    by = makers()
    rows = [dict(r, maker=by.get(re.sub(r"^ARP\\\w+\\\w+\\", "", r["id"])) or by.get(r["name"], "")) for r in rows]
    return rows if len(rows) > 1 or rows[0]["maker"] or rows[0].get("source") != "winget" else [dict(rows[0], maker=(show(rows[0]["id"]) or {}).get("maker", ""))]


def mine(row):
    """Is this the Python that TerpPilot itself runs on? Changing it would pull the floor away."""
    v = f"{sys.version_info.major}.{sys.version_info.minor}"
    return row["id"] == f"Python.Python.{v}" or bool(re.match(rf"Python {re.escape(v)}(?!\d)", row["name"]))


# ---- which one he means ------------------------------------------------------------
def exact(name, rows):
    """The ones with exactly this name, whatever their version. Where one maker has several, "Mozilla.Firefox" stands for "Mozilla.Firefox.de" as well."""
    want = forms(name)
    known = {KNOWN[w] for w in want if w in KNOWN}
    hits = [r for r in rows if r["id"] in known or want & (names(r) | {key(r["id"])}) or r.get("match", "").startswith("Moniker: ") and key(r["match"][9:]) in want]
    return [r for r in hits if all(o is r or o["id"].startswith(r["id"] + ".") for o in hits)] or hits


def same(row, rows):
    """This program among what is installed. Chrome from winget is Google.Chrome and is listed as Google.Chrome.EXE once it is there, Discord as ARP\\User\\X64\\Discord."""
    a = row["id"]
    alias = lambda b: a.startswith("ARP\\") != b.startswith("ARP\\") or a.startswith(b + ".") or b.startswith(a + ".")
    return [r for r in rows if r["id"] == a] or [r for r in rows if alias(r["id"]) and key(row["name"]) in names(r)]


def choice(name, rows):
    """Repeating a name shared by two programs does not pick the first one."""
    want = key(name)
    hits = [r for r in rows if want in (key(r["id"]), key(called(r)))]
    return hits[0] if len(hits) == 1 else None


def close(name, rows):
    """The ones that have all his words in their name, the shortest first."""
    cut = lambda x: {key(w) for w in re.findall(r"[^\W_]+", x)}
    want, whole = cut(name), [f for f in forms(name) if len(f) > 3]
    return sorted((r for r in rows if want and want <= cut(r["name"]) or any(f in k for f in whole for k in names(r))), key=lambda r: len(r["name"]))


def split(name):
    """VLC and 7-Zip are two."""
    return [x for x in re.split(r"(?i)\s*,\s*(?:and\s+)?|\s+and\s+", name) if x]


def his_words(name, said):
    """Is this program in what he said? "VS Code" and Visual Studio Code are one. In his language it can have an ending, or no space around it."""
    cut = re.sub(r"(?<=[!-~])(?=[^\x00-\x7f])|(?<=[^\x00-\x7f])(?=[!-~])", " ", re.sub(r"(?i)\bplus plus\b", "++", said)).split()
    his, want = {f for a in range(len(cut)) for b in range(a + 1, a + 7) for f in forms(" ".join(cut[a:b]))}, forms(name)
    return bool(want & his or {KNOWN.get(f, "") for f in want} & {KNOWN.get(f) for f in his} or not name.isascii() and key(name) in key(said) or
                any(f.startswith(w) and len(w) > 3 and len(f) - len(w) < 3 for f in his for w in want))


class Sure(dict):
    """A step that his own words were. One that a model wrote is never this."""


class Job:
    """What one yes was for. Windows can only install one thing at a time, so they go one after the other."""

    def __init__(self, home, verb, rows):
        self.home, self.verb, self.rows, self.id = home, verb, rows, uuid.uuid4().hex[:8]
        self.name = f"{verb.capitalize()} {called(rows[0]) if len(rows) == 1 else f'{len(rows)} programs'}"
        self.state, self.step, self.result, self.begun, self.ended, self.halted, self.loading = "queued", "Waiting", "", time.time(), None, False, False
        self.at = 0                             # how many of them it has begun with

    def fields(self):
        return dict(id=self.id, app="Programs", name=self.name, state=self.state, step=self.step, seconds=round((self.ended or time.time()) - self.begun), result=self.result, files=[], at=round(1000 * (self.ended or self.begun)))

    def card(self, step=None):
        if step != self.step:
            self.step = step or self.step
            self.home.host.push(t="work", do="card", **self.fields())

    def run(self):
        self.state, good, bad, again = "working", [], [], False
        for n, row in enumerate(self.rows, 1):
            if self.halted or self.home.closed:
                break
            self.at = n
            try:
                code = self.go(row, f"{n} of {len(self.rows)}: {called(row)}, " if len(self.rows) > 1 else "")
                if code is None:                # he stopped it while it was only being downloaded
                    break
                try:
                    why = self.look(row, code)
                except Trouble:                 # winget ran, and only the look afterwards failed
                    why = f"that did not work, {reason(code)}" if code else "winget says it is done, but I could not look whether that is so"
            except Exception as e:
                code, why = 0, f"that did not work, {e if isinstance(e, Trouble) else 'something broke on my side'}"
                self.home.host.log("note", text=f"programs: {e!r}"[:300])
            again = again or code in RESTART and not why
            (bad if why else good).append((called(row), why))
        self.told(good, bad, again)

    def verify(self, row):
        """A queued job can start long after its card. Resolve the exact target again before giving winget a command."""
        if not re.fullmatch(r"v?\d[\w.+-]*", row["version"]):
            raise Trouble("winget cannot identify the installed version, so I left it alone")
        current = here(row["id"], row.get("source", ""))
        if self.verb == "remove":               # --version selects the installed version only for an uninstall
            current = [r for r in current if r["version"] == row["version"]]
        fields = ("id", "name", "version", "source") + (("available",) if self.verb == "update" else ())
        if len(current) != 1 or any(current[0].get(k) != row.get(k) for k in fields):
            raise Trouble("the program or version changed since I asked, so I left it alone")
        if row.get("maker") and signed(current)[0]["maker"] != row["maker"]:
            raise Trouble("the publisher changed since I asked, so I left it alone")

    def go(self, row, lead):
        """Runs winget for one program and waits for it. Its words go into a file, so that it can finish even if TerpPilot is closed."""
        verb, version = dict(install=("install", row["version"]), update=("upgrade", row.get("available")), remove=("uninstall", row["version"]))[self.verb]
        line = [verb, "--id", row["id"], "--exact", *(["--source", row["source"]] if row.get("source") else []), *(["--version", version] if version else []), "--silent", "--disable-interactivity",
                *(["--accept-package-agreements"] if self.verb != "remove" else [])]
        path, since, told, doing = self.home.home / "winget.txt", time.monotonic(), False, lead + dict(install="installing", update="updating", remove="removing")[self.verb]
        path.parent.mkdir(parents=True, exist_ok=True)
        self.loading = False
        self.card(doing)
        if self.verb in ("remove", "update"):
            self.verify(row)
        if self.halted or self.home.closed:
            return None
        self.home.host.log("program", line=" ".join(line))
        with open(path, "wb") as f:
            p = subprocess.Popen([*winget(), *line], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, creationflags=0x08000000)
        while p.poll() is None:
            time.sleep(.4)
            self.loading, part = phase(path.read_bytes()[-20000:].decode("utf-8", "replace"))
            if self.halted and self.loading:
                p.kill()                        # nothing has been touched yet. Once an installer runs, it is safer to let it finish
                p.wait()
                return None
            self.card(f"{lead}downloading{part}" if self.loading else doing)
            if not told and not self.loading and time.monotonic() - since > LONG:
                told = True
                news(self.home.host, f"{called(row)} is taking long. Its installer may be waiting for you in a window of its own.")
        self.loading = False
        return p.returncode & 0xFFFFFFFF

    def look(self, row, code):
        """What Windows lists now decides, not what the installer says of itself. Gives why it did not work, or nothing."""
        end = time.monotonic() + (0 if code else 20)            # some uninstallers go on for a moment after they say that they are done
        while True:
            now = same(row, here()) if self.verb == "install" else [r for r in here(row["id"], row.get("source", "")) if not row.get("twin") or r["version"] == row["version"]]
            if not now if self.verb == "remove" else now and (self.verb == "install" or not any(r["available"] for r in now)) or code in RESTART:
                return ""
            if time.monotonic() > end:
                return f"that did not work, {reason(code)}" if code else "winget says it is done, but " + dict(install="Windows does not list it", update="Windows still lists the old version", remove="Windows still lists it")[self.verb]
            time.sleep(1.5)

    def told(self, good, bad, again):
        """The sentence he hears, and the card."""
        left, some = len(self.rows) - len(good) - len(bad), [n for n, _ in good]
        text = [f"{listed(some) if len(some) < 4 else f'{len(some)} programs'} {'is' if len(some) == 1 else 'are'} {dict(install='installed', update='up to date', remove='gone')[self.verb]}."] if some else []
        text += ["Windows has to restart to finish it."] * again + [f"{n}: {why}." for n, why in bad[:3]] + [f"{len(bad) - 3} more did not work either."] * (len(bad) > 3)
        text += [f"Stopped. {f'{left} left as they were' if left > 1 else f'{called(self.rows[-1])} is as it was'}."] * bool(left)
        self.state, self.step, self.ended = *(("stopped", "Stopped") if left else ("failed", "Did not work out") if bad else ("done", "Done")), time.time()
        self.result = "\n".join([" ".join(text), *(f"{n}: {why}" for n, why in bad[3:])])
        self.card()
        if not self.home.closed:
            news(self.home.host, " ".join(text))


def phase(text):
    """Is winget still downloading, and how far is it? The line with the address begins the download, the next line of words ends it."""
    lines = [x.strip() for x in re.split(r"[\r\n]+", text)]
    at = max((n for n, x in enumerate(lines) if re.search(r"https?://\S+$", x)), default=None)
    rest = [x for x in lines[at + 1:] if x] if at is not None else []
    if at is None or any(len(re.findall(r"[^\W\d_]{3,}", x)) > 1 for x in rest):
        return False, ""
    m = re.search(r"([\d.,]+) ?([KMG]?B) / ([\d.,]+) ?([KMG]?B)", rest[-1]) if rest else None
    size = lambda n, unit: float(n.replace(",", ".")) * dict(B=1, KB=1e3, MB=1e6, GB=1e9)[unit]
    try:
        return True, f", {min(100, round(100 * size(m[1], m[2]) / size(m[3], m[4])))}%"
    except (TypeError, ValueError, ZeroDivisionError):
        return True, ""


# ---- the add-on --------------------------------------------------------------------
IT = r"(?:it|this|that|(?:this|that) (?:one|app|program))"
PC = r"(?: (?:from|on|off|to) (?:my|the|this) (?:pc|computer|laptop|machine|system))"
# "Install the update", "install this extension", "install it from their site": somebody who sees the screen has to say what that is
OTHER = re.compile(r"\b(?:extensions?|add ?ons?|plug ?ins?|mods?|drivers?|packages?|themes?|updates?|an?|some|something|fonts?|skills?|everything|all|button|page|version|pip|npm|it|this|that|these|those|them|one|first|second|last|from|with|using|in|on|for|by|if|when|then|windows|"
                   # "Uninstall Steam later", "... but keep my games", "... no wait, Teams", "install the dependencies", "... and install Teams": no name ends like that. After Effects and No Man's Sky are some
                   r"later|tomorrow|tonight|today|(?<!^)(?:after(?! effects)|before|until|unless|once)|never ?mind|actually|wait|instead|but|(?<!^)(?:no|never)|not|nothing|and (?:then |also )?(?:(?:un)?install|open|launch|start|run|close|delete|remove|update|restart|reboot)|completely|dependenc(?:y|ies)|requirements|modules?|certificates?|dotfiles)\b|^(?:apps?|programs?|software)$")
INSTALL = re.compile(rf"(?:download and |go )?install (?:me )?(?:the )?(?:program |app )?(.+?)(?: (?:program|app))?{PC}?(?: again)?")
REMOVE = re.compile(rf"(?:uninstall|un install|deinstall) (?:the )?(?:program |app )?(.+?)(?: (?:program|app))?{PC}?|(?:remove|delete|get rid of) (?:the )?(?:(?:program|app) (.+?){PC}?|(.+?) (?:program|app){PC}?|(.+?){PC})")
UPDATE = re.compile(rf"(?:update|upgrade) (?:the )?(?:program |app )?(.+?)(?: (?:program|app))?{PC}?(?: to the (?:latest|newest)(?: version)?)?")
ALL = re.compile(rf"(?:install all (?:the )?|install (?:the |my )?(?:program|app) )updates|(?:update|upgrade) (?:everything|(?:all )?(?:of )?(?:my |the )?(?:programs|apps|software))(?: that needs (?:it|updating|an update))?{PC}?")
WHAT = re.compile(r"(?:what|which(?: (?:programs|apps|ones))?|does anything|do any (?:of my )?(?:programs|apps)) (?:needs?|has|have) (?:updating|updates?|an update|to be updated|upgrading)|what can be updated|check (?:my |the )?(?:programs|apps) for updates|"
                  r"(?:are there|do i have|check for|any|show me|look for|list) (?:any |the |my )?(?:(?:program|app|software) updates|updates (?:for|on|to) (?:any of )?(?:my |the )?(?:programs|apps|software))")
LATER = re.compile(r"(?i)\b(?:tomorrow(?: \w+)?|tonight|later(?: on| today)?|(?:next|this) (?:week|weekend|month|evening|afternoon)|(?:on|next) (?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:in|after) (?:\w+ ){1,3}(?:minutes?|hours?|days?|weeks?)|"
                   r"at (?:\d[\d:]*(?: ?[ap]\.?m\.?)?|noon|midnight|\w+ o'?clock))\W*(?:please\W*)?$")
STOP = re.compile(r"(?:stop|cancel|abort) (?:the |my |all (?:the )?)?(?:installs?|installing|installation|uninstall|uninstalling|updates?|updating|upgrades?)(?: (?:the |my )?(?:programs|apps|everything))?")
ELSEWHERE = re.compile(r"(?i)\b(?:(?:on|in|from) (?:this|the|that) \w+|here)\W*$")        # "update everything on this page" is about the page. "On this PC" is not elsewhere
PICK = re.compile(rf"(?:(?:install|update|uninstall|remove|take|i (?:mean|want)) )?(?:the )?(?:({'|'.join(reflex.FIRSTS)})(?: one)?|(?:number )?(one|two|three|four))(?: please)?")


class Programs:
    DO, PAGE, WHOLE = {"program"}, ("work",), True          # WHOLE: his words as he wrote them, because "Notepad++" is not Notepad
    PROMPT = '''{"do":"program","act":"install","name":"VLC"}  or act remove, update (name "all"), updates (lists them). It asks itself'''

    def __init__(self, host):
        self.host, self.home, self.jobs, self.lock, self.busy_, self.closed = host, Path(host.data), [], threading.Lock(), False, False
        self.open, self.last, self.did, self.begun = None, None, "", False         # begun: did the last step change something? open: the question that waits for "the second one"; last: when a program was spoken of, and which

    # ---- what the host calls -------------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "").casefold()
        act = dict(uninstall="remove", delete="remove", upgrade="update", list="updates", check="updates", cancel="stop").get(act, act)
        do = dict(install=self.install, remove=self.remove, update=self.update, updates=self.wanting, stop=self.halt).get(act)
        if do is None:
            raise Trouble(f"there is no {act!r} for programs")
        self.begun = False
        self.did = "Looked for updates" if act in ("update", "updates") else "Looked for the program"
        text, L = do(step, window), self.host.terppilot
        L.report = " ".join(x for x in (getattr(L, "report", ""), text) if x)          # he hears what came of it, not what the brain expected
        return text

    def quick(self, text, window):
        t = reflex.plain(text)
        if not t or len(t) > 90:
            return None
        if rows := self.asked():
            m = PICK.fullmatch(t)
            if m:
                n = reflex.FIRSTS[m[1]] if m[1] else int(words.DIGITS[m[2]]) - 1
                row = rows[n] if n < len(rows) else None
            else:
                row = choice(re.sub(r"^(?:install|update|uninstall|remove) ", "", t), rows)
            if row:               # "remove the second one" is not a yes to installing it
                return Sure(do="program", act=dict(uninstall="remove").get(w := t.split()[0], w if w in ("install", "update", "remove") else self.open["act"]), row=row)
        if LATER.search(text):                  # "install Spotify tomorrow" is for the schedule, and no program is called that
            return None
        if ELSEWHERE.search(text) and not re.search(rf"(?i){PC}\W*$", text):
            return None
        if ALL.fullmatch(t):
            return Sure(do="program", act="update", name="all", more=True)            # more: he may go on with "in the sheet", or with the rest of a name
        if WHAT.fullmatch(t):
            return Sure(do="program", act="updates", more=True)
        if STOP.fullmatch(t):
            return Sure(do="program", act="stop") if self.going() else None
        if (m := re.fullmatch(rf"(uninstall|remove|update) {IT}", t)) and self.last and time.monotonic() - self.last[0] < NEAR:
            return Sure(do="program", act="update" if m[1] == "update" else "remove", row=self.last[1])
        for act, rule in (("remove", REMOVE), ("install", INSTALL), ("update", UPDATE)):
            m = rule.fullmatch(t)
            name = m and next(g for g in m.groups() if g)
            known = name and forms(name) & KNOWN.keys()
            sure = act != "update" and not (act == "remove" and m and m[4])          # "update the spreadsheet" is no program, and "delete the report from my PC" is a file
            if known or name and sure and len(name.split()) < 6 and not OTHER.search(name):
                his = re.search(r"[\W_]+".join(map(re.escape, name.split())) + r"[+#]*", words.pluses(text), re.I)
                return Sure(do="program", act=act, name=re.sub(r"(?i) plus plus\b", "++", his[0] if his else name), loose="install" not in t, more=True)
        return None

    def around(self):
        out = [f"{j.name}: {j.step}" for j in self.going()]
        if rows := self.asked():
            out.append(f"Programs he can pick from, to {self.open['act']}: " + "; ".join(f"{n}. {called(r)} ({r['id']})" for n, r in enumerate(rows, 1)))
        return "\n".join(out)

    def told(self, step):
        return self.did

    def noted(self, goal, r):
        """Another request came in between, so "remove that" is not about a program any more."""
        if not any(s.get("do") == "program" for s in r.get("steps") or []):
            self.last = self.open = None

    def clicked(self, d):
        if d.get("do") == "list":
            return self.host.push(t="work", do="list", jobs=[j.fields() for j in self.jobs])
        for j in self.jobs:
            if j.id == d.get("id") and d.get("do") == "stop":
                j.halted = True

    def stop(self):
        """A plain "stop" is about what is in front of him. An installation ends when he says so."""

    def close(self):
        self.closed = True

    def going(self):
        return [j for j in self.jobs if j.state in OPEN]

    # ---- finding -------------------------------------------------------------------
    def asked(self):
        """What he may still pick from."""
        return self.open["rows"] if self.open and time.monotonic() - self.open["at"] < FRESH else []

    def question(self, act, rows, text):
        """Several fit, or none has just that name: he says which."""
        rows = rows[:4]
        self.open = dict(at=time.monotonic(), act=act, rows=rows, said=self.host.said)
        return text + "; ".join(f"{n}. {called(r)}, {r['id']}, version {r['version']}" for n, r in enumerate(rows, 1)) + (". Which one?" if len(rows) > 1 else ". Say its name if you want that one.")

    def named(self, step, window):
        """The name in this step, as long as he said it himself. A page or a message can name a program as well, and then nothing is even looked up."""
        name, said = str(step.get("name") or "").strip()[:80], self.host.said or ""
        if not name or re.fullmatch(IT, name.casefold()):
            if window is None or not re.search(rf"(?i)\b{IT}\b", said):
                raise Trouble("ask him which program")
            return nice(window.app)
        if not isinstance(step, Sure):
            if other := next((x for x in split(name) if not his_words(x, said)), None):
                raise Trouble(f"he did not say {other}. Use the name in his own words, or ask him; he has to say its name")
        return name

    def picked(self, step):
        """The row of this step: from his own words, or one of those he was just asked about."""
        if isinstance(step, Sure):
            return step.get("row")
        if not self.asked() or self.open["said"] == self.host.said:         # he has not answered yet, and the brain does not answer for him
            return None
        return choice(step.get("name") or "", self.asked())

    def find(self, name, sure):
        """The one program in winget's list with this name, or a question."""
        if id := next((KNOWN[f] for f in forms(name) if f in KNOWN), None):
            return dict(id=id, name=name)
        rows, hits = [], []
        for x in dict.fromkeys([name, re.sub(r"[\s_]+", "-", name), *sorted(forms(name))]):         # winget finds 7-Zip under "7-zip" and not under "7 zip"
            rows += [r for r in search(x) if r["id"] not in {y["id"] for y in rows}]
            if hits := exact(name, rows):
                break
        if len(hits) == 1:
            return hits[0]
        if hits:
            return self.question("install", hits, f"There are several called {name}: ")
        if sure:
            raise Unsure("no program with just that name")          # the brain sees the screen, and it may be a button there
        if near := close(name, rows):
            return self.question("install", near, f"winget has no program called just {name}. The nearest: ")
        return f"I found no program called {name} in winget, Windows' own list. It may be in the Microsoft Store or on its maker's site."

    def installed(self, act, step, window, rows):
        """Those of these installed programs he means, or a question. None if there is none."""
        if row := self.picked(step):
            hits = [r for r in rows if all(r.get(k) == row.get(k) for k in ("id", "version", "name", "source"))]
            if not hits and not (self.open and self.open["act"] in ("remove", "update")):       # Windows may write a new install differently, but a choice among installed versions must still be there
                hits = same(row, rows)
            return self.question(act, hits, "There are several of that: ") if len(hits) > 1 else hits or None
        name, out = self.named(step, window), []
        for x in [name] if exact(name, rows) else split(name):
            hits = exact(x, rows) or ([] if act == "remove" and step.get("loose") else close(x, rows))        # "delete the photos app" may be about something else here, so nothing similar will do
            if len(hits) != 1:
                return self.question(act, hits, f"Several fit {x}: ") if hits else f"I see no program called {x} on this PC." if len(split(name)) > 1 else None
            out += [h for h in hits if h not in out]
        return out

    # ---- what he can ask for ---------------------------------------------------------
    def install(self, step, window):
        row, sure = self.picked(step), isinstance(step, Sure)
        name = "" if row else self.named(step, window)
        name and self.shop(step, window, "install")
        pool = ThreadPoolExecutor(4)            # not "with": a question need not wait for the list
        all_, found = pool.submit(here), [row] if row else []           # it takes the longest, so it is fetched meanwhile
        for x in split(name):
            found.append(self.find(x, sure))
            if isinstance(found[-1], str):
                return found[-1]
        infos = list(pool.map(lambda r: show(r["id"]), found))
        had = [info and same(info, all_.result()) for info in infos]
        rows, notes = [], []
        for r, info, now in zip(found, infos, had):
            if info is None:
                notes.append(f"winget does not have {called(r)} any more.")
            elif self.pending(info) or same(info, rows):
                notes.append(f"{called(info)} is already being worked on.")
            elif now:
                self.last = time.monotonic(), now[0]
                notes.append(f"{called(info)} is already here" + (f", and there is an update to {now[0]['available']}. Say update that if you want it." if now[0]["available"] else "."))
            else:
                rows.append(dict(info, source="winget"))
        return " ".join(notes + ([self.agree("install", rows, step)] if rows else []))

    def shop(self, step, window, verb):
        """In Steam or a shop he means the button that is there, and the brain can see it."""
        if isinstance(step, Sure) and any(re.match(rf"(?i)\W*{verb}\b", str(r.get("label") or "")) for r in (getattr(window, "rows", None) or {}).values()):
            raise Unsure(f"there is a button here that says {verb}")

    def remove(self, step, window):
        rows = here()
        found = self.installed("remove", step, window, rows)
        if found is None and step.get("loose"):
            raise Unsure("no such program")         # "delete the calendar app" may be about something on a page
        if not isinstance(found, list):
            return found or "I see no such program on this PC."
        return self.hands_off(found) or self.agree("remove", signed([dict(r, twin=sum(x["id"] == r["id"] for x in rows) > 1) for r in found]), step)

    def update(self, step, window):
        every = re.fullmatch(r"(?i)(?:all|everything|all (?:my |the )?(?:programs|apps))", str(step.get("name") or ""))
        every and self.shop(step, window, "update all")
        with ThreadPoolExecutor(2) as pool:
            new, all_ = pool.submit(updates), None if every else pool.submit(here)
            (rows, alone), all_ = new.result(), all_ and all_.result()
        if every:
            own = next((r for r in rows if mine(r)), None)
            rows = sorted((dict(r, source="winget") for r in rows if not mine(r) and not self.pending(r)), key=lambda r: r["id"] == "Microsoft.AppInstaller")      # that one is winget itself, so it comes last
            return (self.agree("update", signed(rows), step) if rows else "Everything else winget knows is up to date." if own else "Everything winget knows is up to date.") + (f" I leave out {called(own)}, because I run on it myself." if own else "")
        found = self.installed("update", step, window, all_)
        if not isinstance(found, list):
            return found or "I see no such program on this PC."
        if text := self.hands_off(found):
            return text
        new = [(r, [u for u in same(r, rows + alone) if u["version"] == r["version"]]) for r in found]           # the list of updates can have it under another id
        if any(len(x) > 1 for _, x in new):
            raise Trouble("more than one update fits that program")
        late, fine = [dict(x[0], source="winget") for _, x in new if x], [called(r) for r, x in new if not x]
        return " ".join(([f"winget has no update for {listed(fine)}."] if fine else []) + ([self.agree("update", signed(late), step)] if late else []))

    def wanting(self, step, window):
        rows = updates()[0]
        some = [called(r) for r in rows[:5]] + [f"{len(rows) - 5} more"] * (len(rows) > 5)
        return f"{len(rows)} program{'s have' if len(rows) > 1 else ' has'} an update: {listed(some)}. Say update everything, or name one." if rows else "Everything winget knows is up to date."

    def halt(self, step, window):
        going = self.going()
        for j in going:
            j.halted = True
        self.did = "Stopping" if going else "Nothing to stop"
        return ("Okay, I stop the download." if going[0].loading else "Okay. The one that is running now finishes first.") if going else "I am not installing anything."

    # ---- his yes, and the work -------------------------------------------------------
    def pending(self, row):
        return any(same(row, j.rows) for j in self.going())

    def hands_off(self, rows):
        return next((f"I run on {called(r)} myself, so I leave that one alone." if mine(r) else f"I am still working on {called(r)}." for r in rows if mine(r) or self.pending(r)), "")

    def agree(self, verb, rows, step):
        """The card, then the work in the background. The yes is for these ids in these versions."""
        one, self.open = rows[0] if len(rows) == 1 else None, None
        self.last = (time.monotonic(), one) if one else None
        version = lambda r: f"{r['version']} to {r['available']}" if verb == "update" else f"version {r['version']}"
        line = lambda r: ", ".join(x for x in (f"by {r['maker']}" if r.get("maker") else "maker not known" if one else "", r["id"], version(r), {"winget": "from winget", "msstore": "from the Microsoft Store"}.get(r["source"], "")) if x)
        lic = (one or {}).get("licence")
        terms = "" if verb == "remove" else f"A yes also accepts {'its licence' if one else 'their licences'}{f', {lic}' if lic else ''}" + (f". {'It' if one else 'What'} may close if it is open" if verb == "update" else "")
        what = f"{verb.capitalize()} " + (called(one) if one else f"{len(rows)} programs. {terms}")
        yes = self.host.approve(what, f"{line(one)[:1].upper()}{line(one)[1:]}. {terms or 'Its settings may go with it'}") if one else self.host.approve(what, "", many=[f"{called(r)}, {line(r)}" for r in rows])
        if yes is not True:
            self.did = "Left it"
            if not isinstance(step, Sure):
                raise No(what)
            return "Okay, I left it."
        job, self.begun = Job(self, verb, rows), True
        with self.lock:
            self.jobs = [j for j in self.jobs if j.state in OPEN or time.time() - (j.ended or 0) < 7200] + [job]
            start, self.busy_ = not self.busy_, True
        job.card()
        if start:
            threading.Thread(target=self.labour, daemon=True).start()
        self.did = f"{dict(install='Installing', update='Updating', remove='Removing')[verb]} {called(one) if one else f'{len(rows)} programs'}"
        return f"{self.did}. Windows may ask you for permission."

    def labour(self):
        while True:
            with self.lock:
                job = next((j for j in self.jobs if j.state in OPEN), None)
                self.busy_ = bool(job) and not self.closed
                if not self.busy_:
                    return
            try:
                job.run()
            except Exception as e:              # one that breaks must not keep the next from its turn
                job.state, job.ended = "failed", time.time()
                self.host.log("note", text=f"programs: {e!r}"[:300])
            self.host.desktop.apps = None       # so that "open VLC" finds it
