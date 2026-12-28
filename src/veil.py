"""While others can see his screen, what is private stays off it: his sticky notes, and what a reminder is about. His lists, his day and his notifications are shown and read out only after a yes.

Others see it while OBS is live, and while he shares it in Zoom, Teams, Meet, Discord or another call. OBS writes into its own log that it is live (gaming.py reads it).
Discord and browsers take the picture through Windows, which keeps a list of who does that now. Browsers, Zoom and Teams also put up a small window of their own that says so.
Both are looked at once a second, and nothing of the call or of the picture itself.

What was hidden comes back by itself. In the file, and in his own "hide my notes", nothing is changed.
"""
import ctypes as c
import re
import threading
import time
from ctypes import wintypes as w

import gaming
import native
import privacy
import pulse

# Whose picture of the screen goes to other people. Anything else that takes one is his own tool: a screenshot, a recorder, OBS while it is not live
CALLS = {"discord": "Discord", "discordptb": "Discord", "discordcanary": "Discord", "zoom": "Zoom", "cpthost": "Zoom", "ms-teams": "Teams", "teams": "Teams", "slack": "Slack", "ciscocollabhost": "Webex",
         "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera", "vivaldi": "Vivaldi"}
TAKES = "graphicsCaptureProgrammatic", "graphicsCaptureWithoutBorder"           # what Windows calls taking a picture of a window or of the screen
SURE, OVER = 2, 3               # looks in a row until it counts, and until it is over: the list to choose a window from takes a short picture of each, and he may change over to another window
# The small window of a browser: "meet.google.com is sharing your screen." In every language the site stands first
SAYS = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[\w-]+(?::\d+)?\W? ?\S|.*\bis sharing (?:your|a|the) (?:screen|window)", re.I)
# What shows or says something of his: what he is asked first, and by which acts of that step
READS = {"agenda": ("Look up your day", lambda act: True), "inbox": ("Read out your notifications", lambda act: act != "leave"), "recall": ("Say what I know about you", lambda act: True),
         "list": ("Say what is on your lists", lambda act: act in ("", "read", "has", "lists", "open", "clear", "remove", "change")), "pin": ("Show your sticky notes", lambda act: act in ("show", "list")),
         "habit": ("Say what your reminders and routines are", lambda act: act in ("list", "timers")), "backup": ("Say what is scheduled", lambda act: act == "list"),
         "call": ("Read out what came in", lambda act: act == "missed"),
         "narrate": ("Say what you said yes and no to", lambda act: act == "asked"),
         "seen": ("Read out of your browsers' history", lambda act: True), "hours": ("Say how long you were in each program", lambda act: act in ("", "all", "one"))}       # add-ons that come with TerpPilot
HIDDEN = "Your sticky notes are hidden, what a reminder is about waits, and I ask before I show or read out your lists, your day or your notifications."
BARS = set()                    # the windows of browsers that said so. "Hide" on one ends nothing: only when the window itself is gone is the sharing over


def stem(path):
    """The name of a program, from its path or from the name of its package."""
    name = re.split(r"[\\/]", path)[-1].casefold().removesuffix(".exe")
    return "ms-teams" if name.startswith("msteams_") else name


def taking():
    """The calls that take a picture of a window or of the screen now, as Windows has it. A program that crashed stays on that list, so one has to run that was there when it began."""
    import psutil
    found = {(CALLS[stem(path)], stem(path), since) for what in TAKES for path, since in pulse.using(what).items() if stem(path) in CALLS}
    alive = [(stem(p.info["name"] or ""), p.info["create_time"] or 0) for p in psutil.process_iter(["name", "create_time"])] if found else []
    return [app for app, name, since in found if any(name == n and began <= since + 2 for n, began in alive)]


def says(kind, title, height, on_top):
    """Is this the small window that a program puts up while the screen is shared?"""
    if kind == "ZPFloatToolbarClass" or re.match(r"sharing control bar\b", title, re.I) or kind.startswith("Mozilla") and re.search(r"\bsharing indicator$", title, re.I):        # Zoom, Teams, Firefox
        return True
    return on_top and height < 160 and bool(SAYS.match(title)) and not re.search(r" [-\u2013\u2014] ", title)


def shown():
    """The calls that say themselves, in a window of their own, that the screen is shared."""
    out, there = [], set()

    def visit(h, _):
        if (native.u.IsWindowVisible(w.HWND(h)) or h in BARS) and (kind := native.kind(h)) in ("Chrome_WidgetWin_1", "ZPFloatToolbarClass", "MozillaWindowClass", "MozillaDialogClass", "TeamsWebView"):
            title, box, pid = c.create_unicode_buffer(300), w.RECT(), w.DWORD()
            native.u.GetWindowTextW(w.HWND(h), title, 300)
            native.u.GetWindowRect(w.HWND(h), c.byref(box))
            if says(kind, title.value, box.bottom - box.top, native.u.GetWindowLongW(w.HWND(h), -20) & 8):
                native.u.GetWindowThreadProcessId(w.HWND(h), c.byref(pid))
                out.append(CALLS.get(stem(privacy.program(pid.value))))
                if out[-1] and kind[:3] in ("Chr", "Moz"):          # Zoom and Teams may keep theirs for the next time
                    there.add(h)
        return True
    native.u.EnumWindows(native.PROC(visit), 0)
    BARS.clear()
    BARS.update(there)
    return [x for x in out if x]


def sharing():
    """Where his screen is shared now, or nothing."""
    return next(iter(shown() or taking()), "")


class Veil:
    DO, PROMPT = set(), ""

    def __init__(self, host, look=sharing):
        self.host, self.look, self.why, self.live, self.call = host, look, "", False, ""       # why: "you are live", "your screen is shared in Zoom", or nothing
        self.yes = self.no = 0
        self.lock, self.off, self.thread = threading.RLock(), threading.Event(), None
        self.obs = gaming.Obs() if host.s.real else None        # a test must never go by what he shares
        if host.s.real:
            self.thread = threading.Thread(target=self.watch, daemon=True, name="veil")
            self.thread.start()

    def watch(self):
        took = 0
        while not self.off.wait(max(1, 20 * took)):          # on a PC that is busy a look takes longer, and then there are fewer
            t = time.perf_counter()
            try:
                self.turn()
            except Exception as e:
                self.host.log("note", text=f"veil: {e!r}"[:200])
                self.off.wait(30)
            took = min(.25, time.perf_counter() - t)

    def turn(self):
        if self.obs and "gaming" not in self.host.addons:        # that part has its eye on OBS, unless he switched it off
            tail = self.streams(self.obs.live())
            tail and self.host.push(t="note", text="You are live." + tail)
        app = self.look()
        self.yes, self.no = (self.yes + 1, 0) if app else (0, self.no + 1)
        if app and self.yes >= SURE or not app and self.no >= OVER:
            if self.put(call=app) and app:
                self.host.push(t="note", text=f"Your screen is shared in {app}. {HIDDEN}")

    def streams(self, live):
        """From whoever knows how it is with OBS. Gives what to add to "You are live", once a stream."""
        return " " + HIDDEN if self.put(live=live) and live else ""

    def put(self, **now):
        """How it is now. Gives whether something began to be hidden just now."""
        with self.lock:
            was = self.why
            for name, value in now.items():
                setattr(self, name, value)
            self.why = "you are live" if self.live else f"your screen is shared in {self.call}" if self.call else ""
            if self.why != was:
                self.tell()
            return bool(self.why) and not was

    def tell(self):
        """To the parts that show something of his by themselves, and to the panel."""
        for a in [*self.host.addons.values(), self.host.s]:         # the session: reminders ring there
            if hasattr(a, "watched"):
                try:
                    a.watched(self.why)
                except Exception as e:          # the others still have to hear it
                    self.host.log("note", text=f"watched: {e!r}"[:200])
        self.host.push(t="veil", why=self.why)

    def asks(self, step):
        """What he is asked before this step runs, or nothing. The question itself says nothing of what will be shown."""
        what, those = READS.get(step["do"], ("", None))
        if step["do"] == "backup" and not step.get("jobs"):         # how his backups went is nothing private. With "jobs" his reminders come too
            return ""
        return f"{what} while {self.why}" if self.why and what and those(str(step.get("act") or "")) else ""

    def quick(self, text, window=None):
        return None

    def serve(self, step, window):
        raise ValueError("there is no step for this")

    def told(self, step):
        return ""

    def around(self):
        return "Others see his screen and hear you now. Say nothing private about him that he did not ask for in this request." if self.why else ""

    def stop(self):
        pass

    def close(self):
        self.off.set()
        self.put(live=False, call="")


def why(host):
    """Why his things are hidden now, or nothing."""
    return getattr((getattr(host, "addons", None) or {}).get("veil"), "why", "")
