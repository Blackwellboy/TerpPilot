"""The desktop: which windows are open, which one the user means, and starting apps.

Only installed apps from the Start menu can be started, by name. There is no way
to run a command or a file from here.
"""
import contextlib
import difflib
import json
import os
import re
import subprocess
import threading
import time
import unicodedata
from urllib.parse import urlsplit

import envelope
import psutil

import gaming
import gecko
import handover
import java
import native
import page
import privacy
import reflex
import sent
import went
import webstate
import words
from fresh import changes, owner
from hands import Handless
from pilot import APP_EDITION, TABLE, AppChanged, Private, Stop, Window, web_address

BROWSERS = reflex.BROWSERS
# How each browser is told to open an address in a private window: in the one that is open, or in another private one. Arc is not known to have a word for it, and Tor Browser takes no address from outside
PRIVATELY = {"chrome.exe": "--incognito", "chromium.exe": "--incognito", "brave.exe": "--incognito", "vivaldi.exe": "--incognito", "msedge.exe": "--inprivate", "opera.exe": "--private", **dict.fromkeys(reflex.FOXES, "-private-window")}
PROFILE = re.compile(r"--?(?:user-data-dir|profile-directory|profile|p)(?:=.*)?", re.I)         # which of his browsers it is
SLOW = 33               # seconds more for an app that is visibly still starting
FOLDERS = {k: "shell:" + v for k, v in dict(downloads="Downloads", documents="Personal", desktop="Desktop", pictures="My Pictures", videos="My Video",
                                            music="My Music").items()}
HIDDEN = {"cua-driver.exe", "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "searchapp.exe", "shellhost.exe", "startmenuexperiencehost.exe", "lockapp.exe"}      # searchapp is the search of Windows 10, shellhost the quick settings since 24H2


# What Windows' own apps are called, by what stays the same in every language: the package or the program. The app list has them in Windows' language, and he may speak another one.
OWN = {"microsoft.windowscalculator": "calculator|rechner|taschenrechner|calculatrice|calculadora|calcolatrice", "microsoft.windowsnotepad": "notepad|editor|bloc notes|bloc de notas|blocco note|bloco de notas",
       "microsoft.windows.photos": "photos|fotos|foto", "microsoft.windowscamera": "camera|kamera|fotocamera", "microsoft.windowsalarms": "clock|alarms|uhr|horloge|reloj|orologio|relogio",
       "microsoft.screensketch": "snipping tool|snip and sketch|outil capture d ecran|herramienta recortes|strumento di cattura", "microsoft.microsoftstickynotes": "sticky notes|kurznotizen|pense bete|notas rapidas",
       "microsoft.windowsstore": "microsoft store|store|app store", "microsoft.windowssoundrecorder": "sound recorder|voice recorder|audiorecorder|sprachrekorder|enregistreur vocal|grabadora de voz",
       "windows.immersivecontrolpanel": "settings|windows settings|einstellungen|parametres|configuracion|impostazioni|configuracoes|definicoes"}
OWN.update({"notepad.exe": OWN["microsoft.windowsnotepad"], "calc.exe": OWN["microsoft.windowscalculator"], "taskmgr.exe": "task manager|taskmanager|gestionnaire des taches|administrador de tareas|gestione attivita|gerenciador de tarefas",
            "code.exe": "vs code|vscode"})
EXPLORER = "file explorer|windows explorer|explorer|datei explorer|dateiexplorer|explorateur de fichiers|explorador de archivos|esplora file|explorador de arquivos".split("|")       # its Start menu entry names no program, so it is in no list
REMOVES = re.compile(r"(?:un|de)install\w*\b.*|(?:desinstall|desinstal|disinstall)\w*\b.*|.*\buninstall(?:er)?")        # "Uninstall Foo" stands beside Foo in the Start menu
SHARED = {"update", "python", "pythonw", "java", "javaw", "electron", "chrome proxy", "msedge proxy", "explorer", "mmc", "rundll32", "msiexec", "cmd", "wscript", "nw"}        # one name, many programs


def plain(name):
    """Notepad++ is not Notepad, and "notepad plus plus" is what he says for it. Letters of every script stay, ours without their accents."""
    name = words.pluses(re.sub(r"\.exe$", "", name.casefold()))
    if not name.isascii():
        name = unicodedata.normalize("NFC", re.sub("(?<=[a-z])[\u0300-\u036f]+", "", unicodedata.normalize("NFD", name)))
        return " ".join("".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in name).split())
    return re.sub(r"[^a-z0-9]+", " ", name).strip()


def program_of(app):
    """What a Start menu entry starts, in small letters: "code.exe", or the package of a Store app. Discord and others start through an Update.exe."""
    path = str(app.get("launch_path") or "")
    if path.casefold().startswith("shell:appsfolder\\"):
        return path[17:].partition("_")[0].partition("!")[0].casefold()
    if m := re.search(r"--processStart[ =]+\"?([^\s\"]+\.exe)", path, re.I):
        return m[1].casefold()
    m = re.match(r'"([^"]+)"', path) or re.match(r"(?i)(.+?\.exe)(?=\s|$)", path)
    return (m[1] if m else path).replace("/", "\\").rpartition("\\")[2].casefold()


def looked(window):
    """Reads a window. A private one stays unread, and comes up all the same."""
    try:
        return window.read()
    except Private:
        return window


def arguments(pid):
    """What a program was started with."""
    try:
        return psutil.Process(pid).cmdline()[1:]
    except (psutil.Error, OSError):
        return []


def profile_args(argv):
    """Keep only explicit profile choices. Accept both --option=value and --option value."""
    choices = []
    for i, word in enumerate(argv):
        if not PROFILE.fullmatch(word):
            continue
        key, sep, value = word.partition("=")
        if not sep:
            value = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("-") else ""
        choices.append((key.casefold(), value))
    return sorted(choices)


def site(host):
    return handover.site(page.host_of(f"[{host}]" if ":" in (host or "") else host or "")).replace("twitter.com", "x.com")


def place(host):
    """What goes into one tab: a site. Google's and YouTube's are many in one, and a search must not take his mail, his document or his call away."""
    return page.host_of(host) if site(host) in ("google.com", "youtube.com") else site(host)


class Desktop:
    quit = staticmethod(lambda: False)      # did he say stop? Then what starts slowly is not waited for any longer
    behind = None                   # the window that kept the keyboard when Windows refused to bring another one to the front
    listed = [], [], 0.0            # the last list of windows: what Windows said then, what the driver said, and when

    def __init__(self, hands, memory=None, eyes=None, mine=lambda pid: False, only=None):
        self.hands, self.memory, self.eyes, self.mine = hands, memory, eyes, mine
        self.only = only            # tests: the only processes that may be seen or touched, and then nothing else is started either
        self.front, self.numbers, self.apps, self.counting = None, {}, None, threading.Lock()
        self.rolling = lambda: False    # is a page scrolling by itself right now
        self.seen = {}              # when each title was last in front, to know which of two Twitch tabs he means
        self.watching, self.opener = True, self.start
        self.eager, self.warmed = False, None       # during a call: get each page read as soon as it is in front
        self.talking, self.idle = lambda: False, lambda: True       # is he saying something right now; is nothing being done or thought about for him
        self.spoke, self.ahead, self.next = 0.0, threading.Lock(), 0.0      # when he last did; one reader ahead at a time, and not before then
        self.went, self.gone, self.looks = went.Went(), None, threading.Lock()      # did he go there himself; and the last window he went to, for the dictation
        self.up, self.since, self.ours = None, 0.0, False       # what is in front right now, since when, and did a step for him bring it up
        self.taken, self.prior, self.sent = None, None, (None, 0.0)     # what look() made of self.front; the window he worked in before that one; and the last one that was brought up for him, and when
        self.begun, self.said = 0.0, -9.0       # when he began to say something, and when he was last heard
        self.more = None            # anything else worth knowing, added by the call
        threading.Thread(target=self.watch, daemon=True).start()

    def start(self, command):
        """Hand a program or an address to Windows. An address opens in the browser somebody uses every day, so a test that lost its practice browser stops here."""
        if self.only is not None:
            raise Stop("a test may only use its own windows, so nothing else is started")
        native.launch(command)

    def allowed(self, pid):
        return pid in self.only if self.only is not None else not self.mine(pid)

    def watch(self):
        """Remember the last window the user worked in, so clicking on TerpPilot itself does not change the target."""
        tidy = 0
        while self.watching:
            try:
                self.watch_once()
                if time.monotonic() > tidy:
                    tidy = time.monotonic() + 60
                    page.Kept.forget()
            except Exception as e:              # the driver is just being started again, or a window went away in the middle: look again
                self.trouble = repr(e)[:200]
                time.sleep(1)
            time.sleep(.2)

    def look(self):
        """Gives the window in front right now, whoever brought it there. The one he works in is self.front: a window that only just came up by itself is not that yet."""
        with self.looks:                        # the dictation looks as well, and more often
            hwnd, by_hand = self.went.look()
            if not hwnd or not self.allowed(owner(hwnd)):
                return None
            if hwnd != self.up:
                sent.BOOK.meet(hwnd)            # is it a private one? Known before anything is asked there
            if self.behind and (hwnd != self.behind or by_hand or not native.above(self.front, hwnd)):
                self.behind = None              # he has gone to another window since, or clicked that one
            now = time.monotonic()
            if self.talking():
                self.begun, self.said = self.begun if now - self.said < .5 else now, now
            if hwnd != self.up:
                self.up, self.since, self.ours = hwnd, now, bool(self.front) and not self.idle() and owner(hwnd) == owner(self.front)
            if self.front != self.taken:
                self.sent = self.front, now
            if by_hand:
                self.gone = hwnd
            if hwnd not in (self.front, self.behind) and not (went.bare(hwnd) and self.shows_up(self.front)) and (by_hand or self.meant(hwnd, now)):
                self.prior, self.front = None if hwnd == self.prior else self.front, hwnd
            self.taken = self.front
            return hwnd

    def meant(self, hwnd, now):
        """May what he says now be about this window, although he did not go there with his own hand? He has to have had the time to see it, and may not have begun to speak before it came."""
        if self.ours or hwnd == self.prior or hwnd == self.sent[0] and now - self.sent[1] < 5 or not self.shows_up(self.front):
            return True                         # it was opened for him, he is back, or the one he was in is gone
        return self.begun > self.since + .5 if now - self.said < 2 else now - self.since > went.LATE

    def shows_up(self, hwnd):
        """Can he see this window at all? Not one that is closed, small, or on another desktop. One that was just opened for him may still be kept out of sight for a moment."""
        return bool(hwnd) and bool(native.u.IsWindowVisible(hwnd)) and not native.u.IsIconic(hwnd) and not (
            native.elsewhere(hwnd) and hwnd == self.taken and not (hwnd == self.sent[0] and time.monotonic() - self.sent[1] < 5))

    def watch_once(self):
        self.look()
        if self.front:
            self.notice(self.front)
        if self.eager and self.apps is None:
            self.installed()                    # nearly a second, so not when he asks for one
        if self.eager and self.front:
            self.warm(self.front)
            self.prepare(self.front)
            if self.talking():
                self.windows()                  # so that the list is there when he is done

    def notice(self, hwnd):
        name = native.c.create_unicode_buffer(300)
        native.u.GetWindowTextW(native.w.HWND(hwnd), name, 300)
        title = reflex.bare(page.tab_name(words.site(name.value)))
        self.seen.pop(title, None)
        self.seen[title] = time.time()
        while len(self.seen) > 200:
            self.seen.pop(next(iter(self.seen)))

    def warm(self, hwnd):
        """A browser only describes a page once somebody asks, and that takes a moment. So ask before the user does."""
        name = native.c.create_unicode_buffer(300)
        native.u.GetWindowTextW(native.w.HWND(hwnd), name, 300)
        now = (hwnd, name.value)
        if java.WINDOW.match(native.kind(hwnd)) and hwnd != (self.warmed or [0])[0] and not gaming.closed(hwnd):       # what asks a Java program is a program of its own, and that has to start
            self.warmed = now
            java.entries(hwnd)
        if now != self.warmed and native.u.IsWindow(native.w.HWND(hwnd)) and page.modern(hwnd):
            self.warmed = now
            try:
                p = page.Page(None, 0, hwnd, None, self.eyes).read()
                if p.canvas and self.eyes:      # and its picture, beside this: waking the text recognition can take longer
                    def ahead():
                        with contextlib.suppress(Exception):
                            p.look()
                    threading.Thread(target=ahead, daemon=True).start()
            except Exception:       # it is only a head start
                pass

    def prepare(self, hwnd):
        """A very long page takes a second to read. So it is read while he is still talking, and once more if it changes meanwhile."""
        now, talking, web = time.perf_counter(), self.talking(), page.modern(hwnd)
        begins, self.spoke = talking and now - self.spoke > 1, now if talking else self.spoke
        if now - self.spoke > 2.5 or now < self.next or self.ahead.locked() or page.Known.of(hwnd).stirred > self.spoke or 0 < changes.quiet(hwnd) < .25:
            return                              # the last two: what he asked for is being done already; something moves all the time, or is just coming up
        if not web and not (begins and self.idle() and native.kind(hwnd) in Window.TELL and native.table(hwnd) <= TABLE):
            return                              # reading Explorer again takes away the numbers a job is working with, so only once and only before there is one. And asking for a huge table would stop that app for seconds

        def go():
            with self.ahead:
                begun = time.perf_counter()
                try:
                    (page.Page(None, 0, hwnd) if web else Window(self.hands, owner(hwnd), hwnd)).recent(2 if talking else 4)
                except Exception:               # it is only a head start
                    pass
                self.next = time.perf_counter() + 3 * (time.perf_counter() - begun)     # most of the time the browser is left alone
        threading.Thread(target=go, daemon=True).start()

    def private(self, hwnd):
        """Is this an app or a site that he keeps private? A page that does not say where it is counts as one."""
        url = page.address(hwnd) if page.modern(hwnd) else None
        return url == "" or bool(privacy.names.shut(hwnd, url))

    def shy(self, hwnd):
        """Is this a window that nothing may be noted about: one he keeps private, or a private window of a browser?"""
        return bool(sent.BOOK.shut(hwnd)) or self.private(hwnd)

    def inside(self, front):
        """Only what the page or the window in front shows itself: for ears that are not on this PC, see scribe.py."""
        return page.labels(front, inside=True) if front else []

    def names(self, front):
        """The words he may be about to say: what the window in front shows, then the other windows and their tabs, then the apps he could open."""
        out, others = page.labels(front) if front else [], [x for x in native.titles() if x[0] != front and self.allowed(x[1])][:30]
        out += [page.tab_name(title) for _, _, title in others]
        for hwnd in [h for h, _, _ in others if page.modern(h)][:4]:
            out += [t["label"] for t in page.tabs(hwnd)[:40]]
        return out + list(self.seen)[-30:] + [a["name"] for a in (self.apps or {}).values()]

    def windows(self, age=2):
        """Windows itself says within a few milliseconds which windows there are, in which order, where and with which titles. The driver's list takes 40 to 180, so it is only asked for again when that changed.
        age: seconds after which it is asked for in any case. Whoever waits for a new window wants less, in case the driver notices something that Windows did not tell."""
        now, (names, listed, when) = [(*x, *native.shape(x[0])) for x in native.titles()], self.listed
        if now != names or not listed or time.perf_counter() - when > age or not {x["window_id"] for x in listed} <= {x[0] for x in now}:        # a driver that is only just starting knows of none
            when = time.perf_counter()
            try:
                r = self.hands.call("list_windows")
            except RuntimeError as e:
                if not isinstance(e, Handless) and getattr(self.hands, "version", "") != "?":         # "?": it has never started, because security software stops it, for one. That is as good as missing
                    raise
                r = dict(ok=True, data=dict(windows=[]))         # without the driver no window can be worked in, but a question, a timer and his lists need none
            if not r["ok"]:
                raise Stop("cannot list the windows: " + r["text"][:200])
            listed = [x for x in r["data"]["windows"] if x.get("title")]
            self.listed = now, listed, when
        found = [x for x in listed
                 if x["title"] != "Program Manager" and x["app_name"].casefold() not in HIDDEN
                 and (x["is_on_screen"] or x["minimized"]) and x["bounds"]["width"] > 60 and self.allowed(x["pid"])]
        found.sort(key=lambda x: (x["window_id"] != self.front, x["minimized"], native.elsewhere(x["window_id"]), -(x["z_index"] or 0)))         # of two windows of a program the one on this desktop
        with self.counting:             # a layout opens several apps at once, and no two windows may get the same number
            for x in found:
                self.numbers.setdefault(x["window_id"], len(self.numbers) + 1)
        return found

    def at(self, x):
        hwnd = x["window_id"]
        web = gecko.ours(hwnd, selecting=True) if x["app_name"].casefold() in reflex.FOXES and native.kind(hwnd) == gecko.KIND else page.modern(hwnd)
        made = (page.Page if web else Window)(self.hands, x["pid"], hwnd, self.memory, self.eyes)
        made.app = x["app_name"]
        return made

    def front_of(self, x):
        r = self.hands.call("bring_to_front", pid=x["pid"], window_id=x["window_id"]) or {}
        behind = None
        if not r.get("ok", True):               # Windows may refuse, and then he sees nothing of it: that is not done
            if not native.uncover(x["window_id"]):
                raise Stop(f"Windows kept another window in front of {x.get('app_name') or 'it'}")
            behind = native.u.GetForegroundWindow()         # it still has the keyboard, but "this window" is the one he asked for
        self.front, self.behind = x["window_id"], behind
        return self.at(x)

    def current(self):
        found = self.windows()
        x = found[0] if found and not found[0]["minimized"] else None
        if x and (x["window_id"] != self.front or native.elsewhere(self.front) and not self.shows_up(self.front)):
            x = self.instead([x for x in found if not x["minimized"]])
        return self.at(x) if x else None

    def instead(self, found):
        """What he worked in is gone, on another desktop, or no window of its own: a list or a box without a title. Then it is the window that this belongs to, or the one in front of the others.
        What stays on top of all, as a small video or a note does, is always in front and says nothing."""
        belongs, by = self.front, {x["window_id"]: x for x in found if not native.elsewhere(x["window_id"])}
        for _ in range(5):
            if not (belongs := belongs and native.home(belongs)):
                break
            if belongs in by:
                return by[belongs]
        return min(by.values(), key=lambda x: native.u.GetWindowLongW(native.w.HWND(x["window_id"]), -20) & 8, default=None)

    def known(self, hwnd):
        """That window, if it is still there. It may be behind others."""
        return next((self.at(x) for x in self.windows() if x["window_id"] == hwnd), None) if hwnd else None

    def describe(self, window=None):
        here = window.at["window_id"] if window else None
        lines, browsers = [], 0
        for x in self.windows()[:30]:
            row = dict(window=self.numbers[x["window_id"]], app=x["app_name"], title="(private)" if privacy.names.shut(x["window_id"]) else page.tab_name(x["title"])[:100])
            if x["window_id"] == here:
                row["current"] = True
            if box := next((self.numbers[b] for b in native.popups(x["window_id"]) if b in self.numbers), None):
                row["waits_for"] = f"window {box}"
            if x["window_id"] != here and x["app_name"].casefold() in BROWSERS and browsers < 4:
                browsers += 1
                row["tabs"] = {t["id"]: t["label"][:80] for t in page.tabs(x["window_id"])[:40]}
            lines.append(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
        return "Open windows:\n" + "\n".join(lines) + (self.more() if self.more else "")

    def view(self, number, show=False):
        for x in self.windows():
            if self.numbers[x["window_id"]] == number:
                return looked(self.front_of(x)) if show else self.at(x)
        raise Stop(f"there is no window {number}")

    # ---- the browser ------------------------------------------------------
    def tab(self, number, id, current=None, stay=True, behind=False):
        """Show one open tab, and make sure it really is the one showing. behind: its window stays where it is."""
        x = next((x for x in self.windows() if (self.numbers[x["window_id"]] == number if number is not None else
                                                current is not None and x["window_id"] == current.at["window_id"])), None)
        if x is None:
            raise Stop(f"there is no window {number}")
        hit = next((t for t in page.tabs(x["window_id"]) if t["id"] == id), None)
        if hit is None:
            raise Stop(f"window {number} has no tab {id}")
        import deck
        if current is not None and current.at["window_id"] != x["window_id"]:
            deck.leave(current)
        made = self.at(x) if behind else self.front_of(x)
        made.click(hit)
        end, slid = time.perf_counter() + 3, time.perf_counter() + 1
        while time.perf_counter() < end:
            hit = next((t for t in page.tabs(x["window_id"]) if t["id"] == id), hit)
            if hit["selected"]:
                return made.settle(1.5) if stay else looked(made)
            if slid and time.perf_counter() > slid:         # the row moved under the press, as it does while another tab opens or closes. Showing a tab once more does no harm
                slid = made.select(hit)
            time.sleep(.05)
        raise Stop(f"the tab {hit['label'][:60]!r} did not come up")

    def veiled(self, current=None):
        """The private window of a browser that he is in, as (window, process), or nothing."""
        for hwnd in dict.fromkeys(((getattr(current, "at", None) or {}).get("window_id"), self.front)):
            if hwnd and privacy.program(pid := owner(hwnd)).casefold() in BROWSERS and sent.BOOK.shut(hwnd):
                return hwnd, pid
        return None

    def privately(self, url, pid):
        """Opens an address in a private window of this browser. Windows itself would take the normal one, and there it stays in the history."""
        exe = privacy.file(pid)
        word = PRIVATELY.get(privacy.program(pid).casefold())
        if not word or re.search(r"(?i)\btor browser\b", exe):
            raise Stop("a private window is in front, and this browser cannot be told to open a page there. I did not open it in the normal one, where it would stay in the history. Open a new tab there yourself, or go to a normal window first")
        his = arguments(pid)
        same = [x for i, x in enumerate(his) if PROFILE.fullmatch(x) or i and PROFILE.fullmatch(his[i - 1]) and "=" not in his[i - 1] and not x.startswith("-")]
        self.start(f'"{exe}" ' + subprocess.list2cmdline([*same, word, url]))

    def starting(self, since):
        """Is something that began after that still at work? An app that has not been open for days comes from a hard disk in 20 to 40 seconds, and reads all that time.
        Looks twice, a second apart. An app that is up, and only has no window to show, stands still by then."""
        def work():
            done = 0
            for p in psutil.process_iter():
                try:
                    if p.create_time() >= since and self.allowed(p.pid):
                        m, t = p.memory_info(), p.cpu_times()
                        done += getattr(m, "num_page_faults", 0) + 50 * (t.user + t.system)
                except (psutil.Error, OSError):         # gone again, or not for us to see
                    pass
            return done
        was = work()
        time.sleep(1)
        return work() - was > 30

    def waits(self, since):
        """For a window to come up: 12 seconds, and longer only while something is still starting. There is always one more look after the last wait."""
        end, on = time.perf_counter() + 12, True
        while time.perf_counter() < end:
            yield
        while on and time.perf_counter() < end + SLOW and not self.quit():
            on = self.starting(since)
            yield

    def go(self, url, stay=True, current=None):
        """Open an address in the user's own browser and wait for the page. A new tab, unless this site is the one in front. From a private window it stays in private ones."""
        try:
            parts = urlsplit(web_address(url))
            parts.port                          # "view-source:https://..." with our https:// before it has a port that is no number
        except ValueError:                      # half a number in brackets
            raise Stop("that is not a web address I can open") from None
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or re.search(r"[\s\"<>|^`]", parts.geturl()) or "\\" in parts.netloc:
            raise Stop("that is not a web address I can open")
        browsers = lambda: [x for x in self.windows() if x["app_name"].casefold() in BROWSERS]
        veil = self.veiled(current)
        if current is not None and hasattr(current, "visit") and current.app.casefold() in BROWSERS and (not veil or current.at["window_id"] == veil[0]):
            looked(current)
            if place(urlsplit(current.url).hostname) == place(parts.hostname):        # already on this site: stay in the same tab
                with contextlib.suppress(page.NoBar):       # then in a new tab
                    current.visit(parts.geturl())
                    current.retried = False
                    stay and current.settle(1.2)
                    webstate.again(current, parts.geturl())
                    return current
        open_ = [(x, page.tabs(x["window_id"])) for x in browsers()]
        before, tells = {(x["window_id"], t["id"]) for x, ts in open_ for t in ts}, {x["app_name"] for x, ts in open_ if ts}
        shows = lambda x: (x["title"], page.address(x["window_id"]) if page.modern(x["window_id"]) else None)
        mute = {x["window_id"]: shows(x) for x, ts in open_ if not ts}       # some do not tell their tabs: Vivaldi draws them itself, an older Firefox. Where the others of a program do, it is a site opened as an app
        quit = getattr(current, "quit", None) or self.quit
        over = quit()                           # a stop from before is not about this
        import deck
        deck.leave(current)
        since, begun = time.time(), time.perf_counter()
        self.privately(parts.geturl(), veil[1]) if veil else self.opener(parts.geturl())
        for _ in self.waits(since):
            time.sleep(.05)
            if quit() and not over:
                raise Stop("he said stop before the browser had opened it")
            for x in browsers():
                if veil and not sent.BOOK.shut(x["window_id"]):
                    continue                    # a normal window that did something of its own
                known = page.tabs(x["window_id"])
                if known and (old := mute.pop(x["window_id"], None)) and x["title"] == old[0] and (not old[1] or page.address(x["window_id"]) == old[1]):
                    before |= {(x["window_id"], t["id"]) for t in known}        # it only now tells its tabs, and shows what it did before: none of them is new
                new = [t for t in known if (x["window_id"], t["id"]) not in before]
                if not new and (known or x["app_name"] in tells or not self.came(parts, *(now := shows(x)), mute.get(x["window_id"])) and not (
                        time.perf_counter() > begun + 4 and (now[1] or "").startswith("http") and mute.get(x["window_id"], ("", "none"))[1] not in ("", None, now[1]) and x["window_id"] == native.u.GetForegroundWindow())):       # gmail.com leads to another site: four seconds later the page in front is a new one, and that is it
                    continue
                made = self.front_of(x)
                made.quit = quit
                if not hasattr(made, "visit"):  # its page cannot be read from here, only its window
                    return looked(made)
                if new and not any(t["selected"] for t in new):     # a browser that just started may bring old tabs back, too
                    made.click(new[-1])
                end, shown = time.perf_counter() + 12, 0
                while time.perf_counter() < end or time.perf_counter() < end + 13 and getattr(made, "loading", bool)():        # the address appears once the site has answered
                    if quit() and not over:
                        raise Stop("he said stop while the page was on its way")
                    try:
                        made.read()
                    except Private:
                        return made             # it is open, and that is all there is to know
                    except Stop:
                        pass
                    if getattr(made, "failed", False) and not made.url.startswith(page.ERRORS):             # first: Firefox shows its own page for that under the address that was asked for
                        raise Stop(f"{parts.hostname} did not load")
                    shown = made.url.startswith("http") and (shown or time.perf_counter())
                    if shown and (len(made.body) > 1 or not stay or time.perf_counter() > shown + 2 and not getattr(made, "loading", bool)()):        # a picture, or one line of text, can be all there is
                        if page.A_VIDEO.match(made.url):
                            deck.begun(made)
                        stay and made.settle(1.2)
                        webstate.again(made, parts.geturl())
                        return made
                    if made.url.startswith(page.ERRORS):
                        if webstate.again(made, parts.geturl()):
                            end = max(end, time.perf_counter() + 4)
                            continue
                        raise Stop(f"{parts.hostname} did not load. {webstate.wrong(made)}".strip())
                    time.sleep(.08)
                raise Stop(f"{parts.hostname} is taking too long to load")
        raise Stop("the browser did not open a new tab")

    @staticmethod
    def came(parts, title, url, was):
        """Did the page he wanted come up in a browser that does not tell its tabs? By its address. One that tells no address either (None): by a title of a page that was not there before."""
        if url is not None:
            return (title, url) != was and site(urlsplit(url).hostname) == site(parts.hostname)
        return title != (was or [""])[0] and words.site(title) != title

    @staticmethod
    def called(name):
        """What a window that shows this folder can have in its title."""
        with contextlib.suppress(Exception):
            import system
            page.client()
            return {name}.union(*map(system.shown_as, system.places().get(name, [])))
        return {name}

    def arriving(self, before, seconds, since=None, still=bool):
        """The list of windows again and again, while one that was not there before is on its way. Windows is looked at every 20 ms. The driver, whose list takes 40 to 180, is asked
        when a window that is new, or the one in front, looks different, and every 150 ms in any case: a title that counts or blinks does not keep it busy. Neither does "Loading 37%",
        nor one that was there all along and is no window of his, such as one kept out of sight: of that it only matters whether it can be seen now.
        since: an app was started then, and it gets longer, as in `waits`, but only while something is still starting, or still() says that it shows so. There is always one more look after the last wait."""
        end, seen, asked, on, old = time.perf_counter() + seconds, None, 0.0, since is not None, {x[0] for x in self.listed[0] or ()}
        while time.perf_counter() < end or on and time.perf_counter() < end + SLOW and not self.quit():
            if time.perf_counter() >= end:
                on, asked = still() or self.starting(since), 0.0
            new = [(*x, *native.shape(x[0])) for x in native.titles() if x[0] not in before]
            now = native.u.GetForegroundWindow(), [(x[0], *x[-2:]) if x[0] in old else (*x[:2], re.sub(r"\d+", "0", x[2]), *x[3:]) for x in new]
            if now != seen or time.perf_counter() - asked > .15:
                yield self.windows(.15)
                seen, asked = now, time.perf_counter()
            time.sleep(.02)

    def met(self, x):
        """Bring a window to the front that has just come up. Nothing, if it is gone already: the first picture of an app that starts is, and its real window is still to come."""
        try:
            return self.front_of(x)
        except Stop:
            if any(h == x["window_id"] for h, *_ in native.titles()):
                raise
            return None

    def folder(self, name, go_on=lambda: None):
        before, front = {x["window_id"]: x["title"] for x in self.windows()}, native.u.GetForegroundWindow()
        self.start(FOLDERS[name])
        began, names = time.perf_counter(), [{name}]
        t = threading.Thread(target=lambda: names.append(self.called(name)), daemon=True)       # a folder on a server that is away can hold this up for long
        t.start()
        t.join(.2)
        for some in self.arriving(before, 6):
            up = native.u.GetForegroundWindow()
            go_on()
            for x in some:
                new = x["window_id"] not in before or x["window_id"] == up and (up != front or x["title"] != before[up])        # a window, another one that shows it already, or a new tab in this one
                if x["app_name"].casefold() == "explorer.exe" and (new or x["window_id"] == up and (any(n in x["title"].casefold() for n in names[-1]) or time.perf_counter() > began + 3)) and (it := self.met(x)) is not None:       # the folder he was in is not the answer while the other one may still come
                    return it
        raise Stop(f"the {name} folder did not open")

    def installed(self, hands=None, *, fresh=False):
        """hands: a driver of its own for this, because it takes a second and the usual one does one thing at a time."""
        if fresh or (known := self.apps) is None:
            r = (hands or self.hands).call("list_apps")
            if not r["ok"]:
                raise Stop("cannot list the apps: " + r["text"][:200])
            found = {}
            for a in r["data"].get("apps", []):         # what runs comes first, then the newest. Of two with one name an old entry can point to a program that is gone
                if not a.get("name") or not a.get("launch_path") or not (k := plain(a["name"])):
                    continue
                prev = found.get(k)
                if not prev:
                    found[k] = a
                elif self.app_id(prev) != self.app_id(a):
                    # Ordinary launches keep their preferred shortcut. A saved name or approval must not guess.
                    first = a if self.removed(prev) and not self.removed(a) else prev
                    found[k] = dict(first, ambiguous=True)
            self.apps = found
            return found                        # another thread may want them anew by now
        return known

    @staticmethod
    def removed(app):
        path = str(app.get("bundle_id") or "")
        return os.path.isabs(path) and not os.path.isfile(path)

    @staticmethod
    def fair(k, want):
        """May this app be meant by a name that is not its whole name? Not what removes one, and nothing that runs commands or lets others in: a yes for that needs its name."""
        return not REMOVES.fullmatch(k) and ("plus plus" in want or "plus plus" not in k) and not any(rule.search(k) and not rule.search(want) for rule in (envelope.SHELL, envelope.REMOTE))

    def meant_app(self, want, apps):
        """The installed app he means by this, by its name in the list, or nothing."""
        if want in apps:
            return want
        if own := next((k for k, a in apps.items() if want in OWN.get(program_of(a), "").split("|")), None):
            return own
        fair = [k for k in apps if self.fair(k, want)]
        if near := [k for k in fair if f" {want} " in f" {k} " and words.label_numbers(want, k)]:            # also in the middle: Adobe Photoshop 2025. The one with the fewest words that are not his; of two versions the newer one
            more = lambda k: [x for x in f" {k} ".replace(f" {want} ", " ", 1).split() if not x.isdecimal() and x not in ("x64", "x86", "bit")]
            return min(near, key=lambda k: (len(more(k)), sum(map(len, more(k))), [-int(x) for x in k.split() if x.isdecimal()]))
        if own := next((k for k in fair if want not in SHARED and want == plain(program_of(apps[k]))), None):        # a window layout only knows the program: devenv, idea64
            return own
        # Fuzzy similarity can turn a missing name into a different application.
        # Exact names, aliases and whole-word matches have already been tried.
        if not want.isascii():
            return None
        # An explicit edition is part of the name, never a typo to discard.
        if re.search(rf" {APP_EDITION}(?: app)?$", want):
            return None
        return next(iter(difflib.get_close_matches(want, [k for k in fair if k.isascii() and k[0] == want[0] and words.same_numbers(want, k)], 1, .8)), None)         # Steam is not a misheard Teams

    @staticmethod
    def starts(name, app, apps, want=""):
        """The program whose windows are this app's, or nothing where it is that of others too: a game that Steam starts is not Steam, and many a program is called launcher.exe. An entry that only gives its program something more, as "VLC (reset settings)" does, takes nothing from VLC itself."""
        prog, bare = program_of(app), lambda a: "--processstart" in str(a["launch_path"]).casefold() or str(a["launch_path"]).strip(' "').casefold().endswith(program_of(a))
        path, kin = (lambda a: str(a["launch_path"]).replace('"', "").strip().casefold()), lambda k: [w for w in k.split() if not w.isdecimal()]        # either version will do unless he named one
        same = [o for k, o in apps.items() if program_of(o) == prog and path(o) != path(app) and (kin(k) != kin(name) or not words.same_numbers(want, k))]
        return "" if any(not bare(app) or bare(o) for o in same) else plain(prog)

    @staticmethod
    def of_app(x, name, app, starts):
        """Is this window one of that app, whatever he called it? By its program, or as Windows' own apps are called in his language or another."""
        title, prog, calls = plain(x["title"]), plain(x["app_name"]), OWN.get(program_of(app), "").split("|")
        flat = lambda t: t.replace(" ", "")
        if x["app_name"].casefold() in BROWSERS or prog in SHARED:
            return False
        return flat(prog) in (flat(name), calls[0] or None) or bool(starts) and prog == starts or bool(title) and (title in calls or str(app["launch_path"]).casefold().startswith("shell:") and len(title) > 2 and name.endswith(" " + title))        # Microsoft Photos calls its window Photos

    def shows(self, x, want, name, app, starts):
        """Did this new window come from the app that was started?"""
        title, prog = plain(x["title"]), plain(x["app_name"])
        def mentions(label, text):
            return label in text and words.label_numbers(label, text)
        return (mentions(want, title) or mentions(want, prog) or mentions(name, title)
                or bool(starts) and prog == starts and prog not in SHARED - {"explorer"} or self.of_app(x, name, app, starts))

    def elsewhere(self, pick, here=None):
        """A tab in another browser window, as (window number, tab). With several, the window that was used last."""
        found = [(self.numbers[x["window_id"]], t) for x in self.windows()
                 if x["app_name"].casefold() in BROWSERS and x["window_id"] != here for t in [pick(page.tabs(x["window_id"]))] if t]
        return found[0] if found else None

    def running(self, name):
        """The one open window of that app, if there is exactly one and it is not a browser with all its tabs."""
        want = plain(name)
        hits = [x for x in self.windows() if x["app_name"].casefold() not in BROWSERS and
                (want in (plain(x["app_name"]), plain(x["title"])) or plain(x["title"]).endswith(" " + want))]
        return hits[0] if len(hits) == 1 else None

    def titled(self, name):
        """The one open window called just that, in any alphabet, unless he is in it. A browser's title is only the page in front, so those do not count."""
        full = lambda x: " ".join(words.clean(x)).replace("'", "")
        want = full(name)
        if not want or not any(full(x) == want for *_, x in native.titles()):       # most words are no title, and Windows tells that at once
            return None
        hits = [x for x in self.windows() if full(x["title"]) == want and x["app_name"].casefold() not in BROWSERS]
        return hits[0] if len(hits) == 1 and hits[0]["window_id"] != self.front else None

    def has(self, name):
        """Is there exactly one app this can mean, running or installed?"""
        want = plain(name)
        if any(want in (plain(x["app_name"]), plain(x["app_name"]).removesuffix(" exe")) for x in self.windows()):
            return True
        apps = self.installed()                 # and not self.apps: another thread may want the list anew just now
        return bool(want) and (want in apps or any(want in OWN.get(program_of(a), "").split("|") for a in apps.values()) or sum(k.endswith(" " + want) and self.fair(k, want) for k in apps) == 1)

    @staticmethod
    def app_id(app):
        # The complete command matters, including arguments and Store launch ID.
        return app.get("bundle_id"), app["launch_path"]

    @staticmethod
    def chosen_window(x, app, starts):
        """A matching document title alone is never enough to stand for the chosen app."""
        prog = x["app_name"].casefold()
        if str(app["launch_path"]).casefold().startswith("shell:"):
            names = OWN.get(program_of(app), "").split("|")
            if prog == "applicationframehost.exe":
                return bool(plain(x["title"])) and plain(x["title"]) in (plain(app["name"]), *names)
            if names[0] and plain(prog) == names[0]:
                return True
        if not starts or plain(prog) != starts or starts in SHARED:
            return False
        path = str(app.get("bundle_id") or "")
        if os.path.isabs(path) and os.path.basename(path).casefold() == prog and os.path.normcase(privacy.file(x["pid"])) != os.path.normcase(path):
            return False
        # A profile shortcut can have a sibling window from the very same executable.
        launch = str(app["launch_path"])
        parts = [s.replace('"', "") for s in re.findall(r'(?:[^\s"]|"[^"]*")+', launch)]
        if profile := profile_args(parts):
            if any(not value for _, value in profile) or launch.count('"') % 2:
                return False
            return profile_args(arguments(x["pid"])) == profile
        return True

    def app_choice(self, name, *, fresh=False):
        """Resolve a preference or approval without correction by spelling or first-match tie breaks."""
        want = plain(name)
        if not want or re.search(r"[\\/:]", name):
            raise AppChanged("that is not the name of an app")
        try:
            apps = self.installed(fresh=fresh)
            there = self.windows(0)
        except (Stop, OSError, RuntimeError) as e:
            raise AppChanged(f"I couldn't verify the app and window for {name!r}. Please choose again") from e
        if want in apps:
            matches = [want]
        else:
            matches = [k for k, a in apps.items() if want in OWN.get(program_of(a), "").split("|")]
            if not matches:
                matches = [k for k in apps if (k.endswith(" " + want) or k.startswith(want + " ")) and self.fair(k, want)]
        if not matches:
            raise AppChanged(f"no installed app is called {name!r}")
        near = matches[0]
        app = apps[near]
        if len(matches) != 1 or app.get("ambiguous"):
            raise AppChanged(f"more than one app is called {name!r}. Please choose which one to open")
        starts = self.starts(near, app, apps, want)
        up = [x for x in there if self.chosen_window(x, app, starts) and (not native.LATE.search(x["title"]) or native.LATE.search(near))]
        if len(up) > 1:
            raise AppChanged(f"more than one window belongs to {name!r}. Please choose which one to show")
        window = tuple(up[0][k] for k in ("window_id", "pid", "app_name", "title")) if up else None
        return (want, near, self.app_id(app), window), there, app, starts, up

    def bind_app(self, name):
        """Keep the selected command and window local to this one request."""
        if not hasattr(self, "hands") and type(self).open is not Desktop.open:
            return None
        if plain(name).removeprefix("my ").removesuffix(" folder") in FOLDERS:
            return None
        return self.app_choice(name)[0]

    def open(self, name, *, target=None):
        over = self.quit()                      # a stop from before is not about this

        def go_on():
            if self.quit() and not over:        # what was started may still come up, but nothing brings it to the front
                raise Stop(f"he said stop while {name} was being opened")
        if target is not None:
            choice, there, app, starts, up = self.app_choice(name, fresh=True)
            go_on()
            if choice != target:
                raise AppChanged(f"the app or window for {name!r} changed. Please choose again")
            if up:
                return self.front_of(up[0])
            return self.start_app(choice[0], choice[1], app, starts, there, go_on, bound=True)
        want, own = plain(name), self.titled(name)
        if not (want or own) or re.search(r"[\\/:]", name):
            raise Stop("that is not the name of an app")
        if want.removeprefix("my ").removesuffix(" folder") in FOLDERS:
            return self.folder(want.removeprefix("my ").removesuffix(" folder"), go_on)
        if own:
            return self.front_of(own)
        running = [x for x in self.windows() if want in (plain(x["app_name"]), plain(x["title"])) or
                   plain(x["title"]).endswith(" " + want)]
        go_on()
        if running := [x for x in running if not native.LATE.search(x["title"]) or native.LATE.search(want)]:          # Discord Updater is not Discord yet
            return self.front_of(running[0])
        apps = self.installed()
        if want in EXPLORER and want not in apps:
            near, app = "explorer", dict(name="File Explorer", launch_path=os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "explorer.exe"))
        else:
            if not (near := self.meant_app(want, apps)):
                self.apps = None                # he may have installed it since the list was made
                near = self.meant_app(want, apps := self.installed())
            if not near:
                raise Stop(f"no installed app is called {name!r}")
            app = apps[near]
        there, starts = self.windows(), self.starts(near, app, apps, want)
        go_on()                                 # the list of apps can take seconds
        if up := [x for x in there if self.of_app(x, near, app, starts) and (not native.LATE.search(x["title"]) or native.LATE.search(near))]:       # open under another name than his: "VS Code", or Calculator where Windows calls it Rechner
            return self.front_of(up[0])
        return self.start_app(want, near, app, starts, there, go_on)

    def start_app(self, want, near, app, starts, there, go_on, *, bound=False):
        before, since = {x["window_id"] for x in there}, time.time()
        try:
            self.start(app["launch_path"])           # five times faster than the driver, which waits for the app to settle
        except OSError as e:                    # an update may have moved it since the list was made
            if bound:
                raise AppChanged(f"I couldn't start {app['name']!r}. Please choose again") from e
            self.apps, was = None, app["launch_path"]
            app = self.installed().get(near)
            if not app or app["launch_path"] == was:
                raise
            self.start(app["launch_path"])
        begun, splash = time.perf_counter(), 0.0
        for some in self.arriving(before, 12, since, lambda: time.perf_counter() < splash + 3):           # while it shows that it is starting, it gets longer
            go_on()
            for x in some:
                if x["window_id"] in before or not (self.chosen_window(x, app, starts) if bound else self.shows(x, want, near, app, starts)):
                    continue
                late = not native.LATE.search(near) and native.passing(x["window_id"], x["title"])
                if late and (late == "says so" or time.perf_counter() < begun + 8):     # the real one comes after it
                    splash = time.perf_counter()
                elif (it := self.met(x)) is not None:
                    return it
        raise Stop(f"{app['name']} is still starting" if splash and time.perf_counter() < splash + 3 else f"{app['name']} was started, but its window did not appear")
