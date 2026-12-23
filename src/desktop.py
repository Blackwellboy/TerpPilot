"""The desktop: which windows are open, which one the user means, and starting apps.

Only installed apps from the Start menu can be started, by name. There is no way
to run a command or a file from here.
"""
import difflib
import json
import re
import threading
import time
from urllib.parse import urlsplit

import native
import page
import reflex
import soundalike
from pilot import Stop, Window

BROWSERS = {"chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "opera.exe", "chromium.exe", "arc.exe"}
FOLDERS = {k: "shell:" + v for k, v in dict(downloads="Downloads", documents="Personal", desktop="Desktop", pictures="My Pictures", videos="My Video",
                                            music="My Music").items()}
HIDDEN = {"cua-driver.exe", "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe"}


def plain(name):
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\.exe$", "", name.casefold()).replace("+", " plus ")).strip()     # Notepad++ is not Notepad


class Desktop:
    def __init__(self, hands, memory=None, eyes=None, mine=lambda pid: False, only=None):
        self.hands, self.memory, self.eyes, self.mine = hands, memory, eyes, mine
        self.only = only            # tests: the only processes that may be seen or touched
        self.front, self.numbers, self.apps = None, {}, None
        self.go_on = lambda: None       # asked while waiting for something to open: it raises if he said stop
        self.rolling = lambda: False    # is a page scrolling by itself right now
        self.seen = {}              # when each title was last in front, to know which of two Twitch tabs he means
        self.watching, self.opener = True, native.launch
        self.eager, self.warmed = False, None       # during a call: get each page read as soon as it is in front
        self.more = None            # anything else worth knowing, added by the call
        threading.Thread(target=self.watch, daemon=True).start()

    def allowed(self, pid):
        return pid in self.only if self.only is not None else not self.mine(pid)

    def watch(self):
        """Remember the last window the user worked in, so clicking on TerpPilot itself does not change the target."""
        while self.watching:
            hwnd = native.u.GetForegroundWindow()
            if hwnd and hwnd != self.front:
                pid = native.w.DWORD()
                native.u.GetWindowThreadProcessId(hwnd, native.c.byref(pid))
                if self.allowed(pid.value):
                    self.front = hwnd
            if self.front:
                self.notice(self.front)
            if self.eager and self.apps is None:
                self.installed()                    # nearly a second, so not when he asks for one
            if self.eager and self.front:
                self.warm(self.front)
            time.sleep(.2)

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
        if now != self.warmed and native.u.IsWindow(native.w.HWND(hwnd)) and page.modern(hwnd):
            self.warmed = now
            try:
                page.Page(None, 0, hwnd).read()
            except Exception:       # it is only a head start
                pass

    def windows(self):
        r = self.hands.call("list_windows")
        if not r["ok"]:
            raise Stop("cannot list the windows: " + r["text"][:200])
        found = [x for x in r["data"]["windows"]
                 if x.get("title") and x["title"] != "Program Manager" and x["app_name"].casefold() not in HIDDEN
                 and (x["is_on_screen"] or x["minimized"]) and x["bounds"]["width"] > 60 and self.allowed(x["pid"])]
        found.sort(key=lambda x: (x["window_id"] != self.front, x["minimized"], -(x["z_index"] or 0)))
        for x in found:
            self.numbers.setdefault(x["window_id"], len(self.numbers) + 1)
        return found

    def at(self, x):
        made = (page.Page if page.modern(x["window_id"]) else Window)(self.hands, x["pid"], x["window_id"], self.memory, self.eyes)
        made.app = x["app_name"]
        return made

    def front_of(self, x):
        self.hands.call("bring_to_front", pid=x["pid"], window_id=x["window_id"])
        self.front = x["window_id"]
        return self.at(x)

    def current(self):
        found = self.windows()
        return self.at(found[0]) if found and not found[0]["minimized"] else None

    def describe(self, window=None):
        here = window.at["window_id"] if window else None
        lines, browsers = [], 0
        for x in self.windows()[:30]:
            row = dict(window=self.numbers[x["window_id"]], app=x["app_name"], title=page.tab_name(x["title"])[:100])
            if x["window_id"] == here:
                row["current"] = True
            elif x["app_name"].casefold() in BROWSERS and browsers < 4:
                browsers += 1
                row["tabs"] = {t["id"]: t["label"][:80] for t in page.tabs(x["window_id"])[:40]}
            lines.append(json.dumps(row, ensure_ascii=False))
        return "Open windows:\n" + "\n".join(lines) + (self.more() if self.more else "")

    def view(self, number, show=False):
        for x in self.windows():
            if self.numbers[x["window_id"]] == number:
                return self.front_of(x).read() if show else self.at(x)
        raise Stop(f"there is no window {number}")

    # ---- the browser ------------------------------------------------------
    def tab(self, number, id, current=None, stay=True):
        """Show one open tab, and make sure it really is the one showing."""
        x = next((x for x in self.windows() if (self.numbers[x["window_id"]] == number if number is not None else
                                                current is not None and x["window_id"] == current.at["window_id"])), None)
        if x is None:
            raise Stop(f"there is no window {number}")
        hit = next((t for t in page.tabs(x["window_id"]) if t["id"] == id), None)
        if hit is None:
            raise Stop(f"window {number} has no tab {id}")
        made = self.front_of(x)
        made.click(hit)
        end = time.perf_counter() + 3
        while time.perf_counter() < end:
            self.go_on()
            if next((t["selected"] for t in page.tabs(x["window_id"]) if t["id"] == id), False):
                return made.settle(1.5) if stay else made.read()
            time.sleep(.05)
        raise Stop(f"the tab {hit['label'][:60]!r} did not come up")

    def go(self, url, stay=True, current=None):
        """Open an address in the user's own browser and wait for the page. A new tab, unless this site is the one in front."""
        parts = urlsplit(url if "//" in url else "https://" + url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or re.search(r"[\s\"<>|^`]", parts.geturl()):
            raise Stop("that is not a web address I can open")
        browsers = lambda: [x for x in self.windows() if x["app_name"].casefold() in BROWSERS]
        site = lambda host: re.sub(r"^(?:www|m|mobile)\.", "", (host or "").casefold()).replace("twitter.com", "x.com")       # all of the name: bbc.co.uk is not amazon.co.uk, and a search is not his mail
        if current is not None and hasattr(current, "visit") and current.app.casefold() in BROWSERS:
            current.read()
            if site(urlsplit(current.url).hostname) == site(parts.hostname):        # already on this site: stay in the same tab
                current.visit(parts.geturl())
                return current.settle(1.2) if stay else current
        before = {(x["window_id"], t["id"]) for x in browsers() for t in page.tabs(x["window_id"])}
        self.opener(parts.geturl())
        end = time.perf_counter() + 12
        while time.perf_counter() < end:
            self.go_on()
            time.sleep(.05)
            for x in browsers():
                new = [t for t in page.tabs(x["window_id"]) if (x["window_id"], t["id"]) not in before]
                if not new:
                    continue
                made = self.front_of(x)
                if not any(t["selected"] for t in new):     # a browser that just started may bring old tabs back, too
                    made.click(new[-1])
                while time.perf_counter() < end:        # the address appears once the site has answered
                    self.go_on()
                    try:
                        made.read()
                    except Stop:
                        pass
                    if made.url.startswith("http") and (len(made.body) > 1 or not stay):
                        return made.settle(1.2) if stay else made
                    if made.url.startswith("chrome-error"):
                        raise Stop(f"{parts.hostname} did not load")
                    time.sleep(.08)
                raise Stop(f"{parts.hostname} is taking too long to load")
        raise Stop("the browser did not open a new tab")

    def folder(self, name):
        before = {x["window_id"] for x in self.windows()}
        native.launch(FOLDERS[name])
        end = time.perf_counter() + 6
        while time.perf_counter() < end:
            self.go_on()
            for x in self.windows():
                if x["app_name"].casefold() == "explorer.exe" and (x["window_id"] not in before or x["window_id"] == native.u.GetForegroundWindow()):
                    return self.front_of(x)
            time.sleep(.1)
        raise Stop(f"the {name} folder did not open")

    def installed(self):
        if self.apps is None:
            r = self.hands.call("list_apps")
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

    def has(self, name):
        """Is there exactly one app this can mean, running or installed?"""
        want = plain(name)
        if any(want in (plain(x["app_name"]), plain(x["app_name"]).removesuffix(" exe")) for x in self.windows()):
            return True
        self.installed()
        return want in self.apps or sum(k.endswith(" " + want) for k in self.apps) == 1

    def open(self, name):
        want = plain(name)
        if not want or re.search(r"[\\/:]", name):
            raise Stop("that is not the name of an app")
        if want.removeprefix("my ").removesuffix(" folder") in FOLDERS:
            return self.folder(want.removeprefix("my ").removesuffix(" folder"))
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
            # "wood" sounds just like Word, and "pint" is nearly Paint: what was perhaps misheard is a question
            best = soundalike.nearest(want, self.apps)
            like = [] if want in reflex.HOMES else list(dict.fromkeys([best] * bool(best) + difflib.get_close_matches(want, self.apps, 2, .6) + soundalike.perhaps(want, self.apps)))[:3]
            raise Stop(f"no installed app is called {name!r}" + (f"; the nearest names are {', '.join(self.apps[k]['name'] for k in like)}. Ask him before opening one of those" if like else ""))
        app, before = self.apps[near[0]], {x["window_id"] for x in self.windows()}
        native.launch(app["launch_path"])           # five times faster than the driver, which waits for the app to settle
        end = time.perf_counter() + 12
        while time.perf_counter() < end:
            self.go_on()
            for x in self.windows():
                if x["window_id"] not in before and (want in plain(x["title"]) or want in plain(x["app_name"]) or
                                                     near[0] in plain(x["title"])):
                    return self.front_of(x)
            time.sleep(.15)
        raise Stop(f"{app['name']} was started, but its window did not appear")
