"""The desktop: which windows are open, which one the user means, and starting apps.

Only installed apps from the Start menu can be started, by name. There is no way
to run a command or a file from here.
"""
import contextlib
import difflib
import json
import re
import threading
import time
from urllib.parse import urlsplit

import gaming
import handover
import java
import native
import page
import privacy
import reflex
import soundalike
import words
from fresh import changes, owner
from pilot import TABLE, Private, Stop, Window

BROWSERS = reflex.BROWSERS
FOLDERS = {k: "shell:" + v for k, v in dict(downloads="Downloads", documents="Personal", desktop="Desktop", pictures="My Pictures", videos="My Video",
                                            music="My Music").items()}
HIDDEN = {"cua-driver.exe", "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "lockapp.exe"}


def plain(name):
    """Notepad++ is not Notepad, and "notepad plus plus" is what he says for it."""
    return re.sub(r"[^a-z0-9]+", " ", words.pluses(re.sub(r"\.exe$", "", name.casefold()))).strip()


def looked(window):
    """Reads a window. A private one stays unread, and comes up all the same."""
    try:
        return window.read()
    except Private:
        return window


class Desktop:
    behind = None                   # the window that kept the keyboard when Windows refused to bring another one to the front

    def __init__(self, hands, memory=None, eyes=None, mine=lambda pid: False, only=None):
        self.hands, self.memory, self.eyes, self.mine = hands, memory, eyes, mine
        self.only = only            # tests: the only processes that may be seen or touched, and then nothing else is started either
        self.front, self.numbers, self.apps, self.counting = None, {}, None, threading.Lock()
        self.last = None, 0.0               # what current() found last, and when
        self.rolling = lambda: False    # is a page scrolling by itself right now
        self.seen = {}              # when each title was last in front, to know which of two Twitch tabs he means
        self.watching, self.opener = True, self.start
        self.eager, self.warmed = False, None       # during a call: get each page read as soon as it is in front
        self.talking, self.idle = lambda: False, lambda: True       # is he saying something right now; is nothing being done or thought about for him
        self.spoke, self.ahead, self.next = 0.0, threading.Lock(), 0.0      # when he last did; one reader ahead at a time, and not before then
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
        while self.watching:
            try:
                self.watch_once()
            except Exception as e:              # the driver is just being started again, or a window went away in the middle: look again
                self.trouble = repr(e)[:200]
                time.sleep(1)
            time.sleep(.2)

    def look(self):
        hwnd = native.u.GetForegroundWindow()
        if self.behind and hwnd and (hwnd != self.behind or not native.above(self.front, hwnd)):
            self.behind = None                  # he has gone to another window since, or clicked that one
        if hwnd and hwnd not in (self.front, self.behind):
            pid = native.w.DWORD()
            native.u.GetWindowThreadProcessId(hwnd, native.c.byref(pid))
            if self.allowed(pid.value):
                self.front = hwnd

    def watch_once(self):
        self.look()
        if self.front:
            self.notice(self.front)
        if self.eager and self.apps is None:
            self.installed()                    # nearly a second, so not when he asks for one
        if self.eager and self.front:
            self.warm(self.front)
            self.prepare(self.front)

    def notice(self, hwnd):
        name = native.c.create_unicode_buffer(300)
        native.u.GetWindowTextW(native.w.HWND(hwnd), name, 300)
        title = reflex.bare(page.tab_name(re.sub(r" - (?:Google Chrome|Microsoft\W+Edge|Brave)$", "", name.value)))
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

    def windows(self):
        r = self.hands.call("list_windows")
        if not r["ok"]:
            raise Stop("cannot list the windows: " + r["text"][:200])
        found = [x for x in r["data"]["windows"]
                 if x.get("title") and x["title"] != "Program Manager" and x["app_name"].casefold() not in HIDDEN
                 and (x["is_on_screen"] or x["minimized"]) and x["bounds"]["width"] > 60 and self.allowed(x["pid"])]
        found.sort(key=lambda x: (x["window_id"] != self.front, x["minimized"], -(x["z_index"] or 0)))
        with self.counting:             # a layout opens several apps at once, and no two windows may get the same number
            for x in found:
                self.numbers.setdefault(x["window_id"], len(self.numbers) + 1)
        return found

    def at(self, x):
        made = (page.Page if page.modern(x["window_id"]) else Window)(self.hands, x["pid"], x["window_id"], self.memory, self.eyes)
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
        x, when = self.last                 # his ears ask, and right after that whoever does the work. The list takes 40 to 180 ms, and the window he is in stands first in it anyway
        there = native.w.HWND(x and x["window_id"])
        if not (x and x["window_id"] == self.front and time.perf_counter() - when < 1 and native.u.IsWindowVisible(there) and not native.u.IsIconic(there)):
            when, found = time.perf_counter(), self.windows()
            x = found[0] if found and not found[0]["minimized"] else None
            self.last = x, when
        return self.at(x) if x else None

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
        end = time.perf_counter() + 3
        while time.perf_counter() < end:
            if next((t["selected"] for t in page.tabs(x["window_id"]) if t["id"] == id), False):
                return made.settle(1.5) if stay else looked(made)
            time.sleep(.05)
        raise Stop(f"the tab {hit['label'][:60]!r} did not come up")

    def go(self, url, stay=True, current=None):
        """Open an address in the user's own browser and wait for the page. A new tab, unless this site is the one in front."""
        parts = urlsplit(url if "//" in url else "https://" + url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or re.search(r"[\s\"<>|^`]", parts.geturl()):
            raise Stop("that is not a web address I can open")
        browsers = lambda: [x for x in self.windows() if x["app_name"].casefold() in BROWSERS]
        site = lambda host: handover.site((host or "").casefold().removeprefix("www.")).replace("twitter.com", "x.com")
        if current is not None and hasattr(current, "visit") and current.app.casefold() in BROWSERS:
            looked(current)
            if site(urlsplit(current.url).hostname) == site(parts.hostname):        # already on this site: stay in the same tab
                current.visit(parts.geturl())
                return current.settle(1.2) if stay else current
        before = {(x["window_id"], t["id"]) for x in browsers() for t in page.tabs(x["window_id"])}
        import deck
        deck.leave(current)
        self.opener(parts.geturl())
        end = time.perf_counter() + 12
        while time.perf_counter() < end:
            time.sleep(.05)
            for x in browsers():
                new = [t for t in page.tabs(x["window_id"]) if (x["window_id"], t["id"]) not in before]
                if not new:
                    continue
                made = self.front_of(x)
                if not any(t["selected"] for t in new):     # a browser that just started may bring old tabs back, too
                    made.click(new[-1])
                while time.perf_counter() < end:        # the address appears once the site has answered
                    try:
                        made.read()
                    except Private:
                        return made             # it is open, and that is all there is to know
                    except Stop:
                        pass
                    if made.url.startswith("http") and (len(made.body) > 1 or not stay):
                        if page.A_VIDEO.match(made.url):
                            deck.begun(made)
                        return made.settle(1.2) if stay else made
                    if made.url.startswith("chrome-error"):
                        raise Stop(f"{parts.hostname} did not load")
                    time.sleep(.08)
                raise Stop(f"{parts.hostname} is taking too long to load")
        raise Stop("the browser did not open a new tab")

    def folder(self, name):
        before = {x["window_id"] for x in self.windows()}
        self.start(FOLDERS[name])
        end = time.perf_counter() + 6
        while time.perf_counter() < end:
            for x in self.windows():
                if x["app_name"].casefold() == "explorer.exe" and (x["window_id"] not in before or x["window_id"] == native.u.GetForegroundWindow()):
                    return self.front_of(x)
            time.sleep(.1)
        raise Stop(f"the {name} folder did not open")

    def installed(self, hands=None):
        """hands: a driver of its own for this, because it takes a second and the usual one does one thing at a time."""
        if self.apps is None:
            r = (hands or self.hands).call("list_apps")
            if not r["ok"]:
                raise Stop("cannot list the apps: " + r["text"][:200])
            self.apps = {plain(a["name"]): a for a in r["data"].get("apps", []) if a.get("name") and a.get("launch_path")}
        return self.apps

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
        self.installed()
        return want in self.apps or sum(k.endswith(" " + want) for k in self.apps) == 1

    def open(self, name):
        want, own = plain(name), self.titled(name)
        if not (want or own) or re.search(r"[\\/:]", name):
            raise Stop("that is not the name of an app")
        if want.removeprefix("my ").removesuffix(" folder") in FOLDERS:
            return self.folder(want.removeprefix("my ").removesuffix(" folder"))
        if own:
            return self.front_of(own)
        running = [x for x in self.windows() if want in (plain(x["app_name"]), plain(x["title"])) or
                   plain(x["title"]).endswith(" " + want)]
        if running:
            return self.front_of(running[0])
        self.installed()
        near = [k for k in self.apps if k == want] or [k for k in self.apps if k.startswith(want + " ") or k.endswith(" " + want)] \
            or want not in reflex.HOMES and ([k for k in self.apps if soundalike.same(want, k)] or [k for k in self.apps if k[0] == want[0] and difflib.SequenceMatcher(None, want.replace(" ", ""), k.replace(" ", "")).ratio() > .92])[:1] or []
        if len(near) > 1:
            near.sort(key=len)
        if not near:
            # "wood" sounds just like Word, and "teams" is written nearly like Steam: what was perhaps misheard is a question
            best = soundalike.nearest(want, self.apps)
            like = [] if want in reflex.HOMES else list(dict.fromkeys([best] * bool(best) + difflib.get_close_matches(want, self.apps, 2, .6) + soundalike.perhaps(want, self.apps)))[:3]
            raise Stop(f"no installed app is called {name!r}" + (f"; the nearest names are {', '.join(self.apps[k]['name'] for k in like)}. Ask him before opening one of those" if like else ""))
        app, before = self.apps[near[0]], {x["window_id"] for x in self.windows()}
        self.start(app["launch_path"])           # five times faster than the driver, which waits for the app to settle
        end = time.perf_counter() + 12
        while time.perf_counter() < end:
            for x in self.windows():
                if x["window_id"] not in before and (want in plain(x["title"]) or want in plain(x["app_name"]) or
                                                     near[0] in plain(x["title"])):
                    return self.front_of(x)
            time.sleep(.15)
        raise Stop(f"{app['name']} was started, but its window did not appear")
