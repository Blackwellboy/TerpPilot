import datetime as dt
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import reflex, when, words  # noqa: E402
from terp.core import Rect, Row, Step  # noqa: E402

NOW = dt.datetime(2026, 12, 25, 15, 0)              # a Friday
APPS = {"firefox", "spotify", "files", "terminal", "discord", "obs", "calculator", "text editor", "kate", "vs code", "browser", "thunderbird", "email", "settings", "slack", "gimp", "music", "chrome", "libreoffice writer", "steam", "brave", "notes"}
RUNS = {"firefox", "spotify", "terminal", "slack", "discord"}


def rows(*all_):
    return [Row(i, k, n, frame=Rect(10, 30 * i, 80, 24), **(m[0] if m else {})) for i, (k, n, *m) in enumerate(all_, 1)]


class Screen:
    app, bundle, title, url, key, is_browser, partial, dialog, frame, cursor, menus, selected = "Notes", "test.notes", "Draft", "", 1, False, False, None, Rect(0, 0, 800, 600), None, (), ""

    def __init__(self, all_=(), **more):
        self.rows, self.reads = list(all_), 0
        self.__dict__.update(more)

    def read(self):
        self.reads += 1

    def focused(self):
        return next((r for r in self.rows if r.id == self.cursor), None)

    def menu_commands(self):
        return [list(p) for p in self.menus]

    def selection(self):
        return self.selected


class Window:
    def __init__(self, number, app, title):
        self.number, self.app, self.title = number, app, title


class Desk:
    def has(self, name):
        return name.lower() in APPS

    def is_running(self, name):
        return name.lower() in RUNS

    def windows(self):
        return [Window(1, "Notes", "Draft"), Window(2, "LibreOffice Calc", "Budget 2027.ods"), Window(3, "Files", "Receipts")]


FORM = rows(("field", "Message"), ("button", "Send"), ("button", "Save draft"), ("link", "Notifications (3 unread)"), ("link", "Home"), ("button", "Follow"), ("button", "File"), ("text", "Refund policy"), ("checkbox", "Gift wrap"), ("field", "Search"), ("button", "Next"),
            ("field", "Password", dict(secret=True)), ("button", "Delete"), ("button", "Delete"))
MENUS = (("File", "New Folder"), ("File", "Export…"), ("File", "Export as PDF…"), ("View", "Show Sidebar"), ("Edit", "Copy"), ("Format", "Font", "Bold"), ("File", "Save"))


@pytest.mark.parametrize("phrase", ['"Open a new Chrome tab"', "Don't open a new tab in Chrome", "No, open a new tab in Chrome",
                                    "Type open a new Chrome tab", "Open a new Chrome tab and print the page", "Open a private Chrome tab",
                                    "Open a new tab in Chrome and mute", "Open a new tab in Chrome and open Spotify"])
def test_named_tab_requires_a_direct_request(phrase):
    steps = reflex.match(phrase, web(), Desk())
    assert not any(s.act == "chrome tab" or s.get("act") == "new tab" for s in steps or ())


def form(**more):
    return Screen(FORM, **dict(dict(menus=MENUS), **more))


def web(url="https://example.com/", all_=(), **more):
    return Screen(list(all_) or rows(("tab", "Home / X"), ("tab", "Lofi beats - YouTube", dict(selected=True)), ("tab", "Inbox (3) - Gmail"), ("link", "Shorts", dict(web=True)), ("field", "Search", dict(web=True)), ("button", "Skip Ad", dict(web=True)), ("link", "Pricing", dict(web=True))),
                  app="Firefox", bundle="org.mozilla.firefox", url=url, is_browser=True, **more)


def tube():
    return web("https://www.youtube.com/watch?v=abcdefg")


def do(text, screen="form", **context):
    s = {"form": form, "web": web, "tube": tube, "none": lambda: None}[screen]() if isinstance(screen, str) else screen
    got = reflex.match(text, s, Desk(), dict(dict(now=NOW), **context))
    assert got is None or got and all(isinstance(x, Step) for x in got)
    return got


def pc(act, **more):
    return dict(do="pc", act=act, **more)


def short(steps):
    """A step as one line, to compare by."""
    if steps is None:
        return None
    out = []
    for s in steps:
        d = dict(s)
        a = d.pop("do")
        if a == "pc":
            a = d.pop("act")
        out.append(" ".join([a, *(str(v) for v in d.values())]).strip())
    return " | ".join(out)


# ---- what has to be understood ----

SOUND = [("turn it up", "louder"), ("Turn the volume down a bit, please.", "quieter"), ("volume up", "louder"), ("louder", "louder"), ("can you turn the music down a little?", "quieter"), ("volume to thirty", "volume 30"), ("set the volume to forty seven percent", "volume 47"), ("volume 20", "volume 20"),
         ("turn it down to 15", "volume 15"), ("volume two 30", "volume 30"), ("max volume", "volume 100"), ("set the volume to max", "volume 100"), ("mute", "mute"), ("mute it", "mute"), ("unmute the sound", "unmute"), ("mute my mic", "mute microphone"), ("turn my microphone back on", "unmute microphone"),
         ("pause", "pause"), ("pause the music", "pause"), ("resume", "play"), ("play the music", "play"), ("next song", "next"), ("skip this", "next"), ("previous track", "previous"), ("Would you mind pausing that?", "pause"), ("put it on pause", "pause"), ("stop the music", "pause"),
         ("um, turn it up please", "louder"), ("hey terp turn it down", "quieter"), ("turn it up twice", "louder | louder"), ("switch the sound to my headphones", "sound output headphones"), ("What's playing?", "what is playing")]
SYSTEM = [("brightness to 50 percent", "brightness 50"), ("set the brightness to seventy", "brightness 70"), ("brighter", "brighter"), ("dim the screen", "darker"), ("turn on dark mode", "dark mode"), ("switch to light mode", "light mode"), ("turn off dark mode", "light mode"), ("take a screenshot", "screenshot"),
          ("take a screenshot of this window", "screenshot window"), ("lock the screen", "lock"), ("lock my computer", "lock"), ("turn off the wifi", "wifi off"), ("Turn Wi-Fi on", "wifi on"), ("turn bluetooth off", "bluetooth off"), ("enable bluetooth", "bluetooth on"), ("do not disturb", "do not disturb on"),
          ("turn off do not disturb", "do not disturb off"), ("turn on night light", "night light on"), ("put the computer to sleep", "sleep"), ("restart the computer", "restart"), ("shut down my pc", "shut down"), ("log me out", "log out"), ("empty the trash", "empty trash"), ("turn off the screen", "screen off"),
          ("show the desktop", "show desktop"), ("minimize all windows", "show desktop"), ("how much battery do I have left", "battery"), ("turn airplane mode on", "airplane mode on")]
WINDOWS = [("maximize", "maximize"), ("maximize this window", "maximize"), ("minimize it", "minimize"), ("close this", "close"), ("close the window", "close"), ("full screen", "full screen"), ("make it full screen", "full screen"), ("exit full screen", "leave full screen"), ("next workspace", "next workspace"),
           ("go to the next workspace", "next workspace"), ("previous desktop", "previous workspace"), ("go to workspace three", "workspace 3"), ("switch to workspace 2", "workspace 2"), ("move this to workspace 4", "move to workspace 4"), ("move this window to the next workspace", "move to workspace next"),
           ("move this to my other monitor", "other screen"), ("snap left", "left half"), ("put this window on the right", "right half"), ("firefox left, terminal right", "arrange [{'name': 'firefox', 'way': 'left half'}, {'name': 'terminal', 'way': 'right half'}]"),
           ("Put Discord on the right and Firefox on the left", "arrange [{'name': 'discord', 'way': 'right half'}, {'name': 'firefox', 'way': 'left half'}]"), ("put firefox and spotify side by side", "arrange [{'name': 'firefox', 'way': 'left half'}, {'name': 'spotify', 'way': 'right half'}]"),
           ("firefox on the left two thirds and terminal on the right", "arrange [{'name': 'firefox', 'way': 'left two thirds'}, {'name': 'terminal', 'way': 'right third'}]"), ("put slack in the top right corner", "arrange [{'name': 'slack', 'way': 'top right'}]"),
           ("maximize firefox", "arrange [{'name': 'firefox', 'way': 'maximize'}]"), ("send spotify to the other screen", "arrange [{'name': 'spotify', 'way': 'other screen'}]"), ("center this window", "arrange [{'name': '', 'way': 'center'}]")]
APPS_ = [("open Firefox", "open firefox"), ("Can you open Firefox for me, please?", "open firefox"), ("launch spotify", "open spotify"), ("open the terminal", "open terminal"), ("start OBS", "open obs"), ("switch to Slack", "open slack"), ("bring up the calculator", "open calculator"), ("open up my email", "open email"),
         ("go to discord", "open discord"), ("open the text editor app", "open text editor"), ("quit Spotify", "quit spotify"), ("close Firefox", "quit firefox"), ("exit out of slack", "quit slack"), ("open downloads", "open Downloads"), ("open YouTube", "go https://www.youtube.com youtube"),
         ("go to hacker news", "go https://news.ycombinator.com hacker news"), ("google maps", "go https://www.google.com/maps google maps"), ("go to tradingview dot com", "go https://tradingview.com/ tradingview.com"), ("open example.org", "go https://example.org/ example.org"),
         ("no, open Firefox", "open firefox"), ("Okay cool, now open the browser", "open browser"), ("open the, uh, open the terminal", "open terminal"), ("open firefox and spotify", "open firefox | open spotify"), ("switch to the budget window", "window 2"), ("open settings", "open settings"),
         ("firefox", None), ("open Files and maximize it", "open files | maximize"), ("Open Files. Maximize it.", "open files | maximize"), ("open spotify and turn the volume to 30", "open spotify | volume 30"), ("mute it and take a screenshot", "mute | screenshot"), ("open youtube and scroll down", "go https://www.youtube.com youtube | scroll down"),
         ("open firefox, no wait, open spotify", "open spotify"), ("open firefox no wait spotify", "open spotify"), ("set a timer for ten minutes and open Firefox", "timer 600 | open firefox")]
PRESS = [("click Send", "click 2"), ("press save draft", "click 3"), ("go to notifications", "click 4"), ("go to my notifications", "click 4"), ("notifications", "click 4"), ("open my alerts", "click 4"), ("go home", "click 5"), ("click the follow button", "click 6"), ("click file", "click 7"), ("tap gift wrap", "click 9"),
         ("show me my notifications", "click 4"), ("next", "click 11"), ("click delete", "choose [13, 14]"), ("new folder", "menu ['File', 'New Folder']"), ("show sidebar", "menu ['View', 'Show Sidebar']"), ("where is the message field", "mark 1"), ("highlight the refund policy", "mark 8"), ("where's the save draft button", "mark 3"),
         ("how do I export this as a pdf", "how ['File', 'Export as PDF…']"), ("how do i make this bold", "how ['Format', 'Font', 'Bold']"), ("show numbers", "numbers"), ("number everything", "numbers"), ("what can I click?", "numbers"), ("hide the numbers", "unmark"), ("press escape", "key escape"), ("press control shift t", "key ctrl+shift+t"),
         ("hit tab twice", "key tab | key tab"), ("press enter", "key enter"), ("press ctrl s", "key ctrl+s"), ("copy that", "menu ['Edit', 'Copy']"), ("paste", "key ctrl+v"), ("select all", "key ctrl+a"), ("save it", "menu ['File', 'Save']"), ('click "Send"', "click 2")]
SCROLL = [("scroll down", "scroll down"), ("scroll", "scroll down"), ("Scroll down a little bit more.", "scroll down"), ("scroll up", "scroll up"), ("scroll it down for me just a tiny bit", "scroll down"), ("you can scroll down now", "scroll down"), ("scroll to the top", "scroll top"), ("go all the way down", "scroll bottom"),
          ("take me to the bottom of the page", "scroll bottom"), ("scroll down three times", "scroll down | scroll down | scroll down"), ("page down", "scroll down"), ("scroll until you see the refund policy", "seek refund policy False"), ("scroll down until you see refund policy", "seek refund policy False"),
          ("find refund policy on this page", "seek refund policy False"), ("scroll up until you find the introduction", "seek introduction True"), ("scroll to the part about shipping", "seek shipping False"), ("scroll until you reach the end", "scroll bottom"), ("keep scrolling until I say stop", "roll down False"),
          ("scroll down slowly by itself", "roll down True"), ("tell me when it says build succeeded", "watch build succeeded"), ("let me know when the download is finished", "watch True"), ("stop watching", "unwatch")]
PAGES = [("go back", "back"), ("back", "back"), ("forward", "forward"), ("refresh the page", "reload"), ("give it a refresh", "reload"), ("next tab", "next tab"), ("previous tab", "previous tab"), ("new tab", "new tab"), ("close this tab", "close tab"), ("reopen the closed tab", "key ctrl+shift+t"), ("zoom in", "key ctrl+plus"),
         ("go to the gmail tab", "click 3"), ("go to twitter", "click 1"), ("switch to the youtube tab", "click 2"), ("tab two", "click 2"), ("close the youtube tab", "close tab"), ("skip the ad", "click 6"), ("go to pricing", "click 7"), ("search for lofi hip hop", "search 5 lofi hip hop"),
         ("search youtube for Lo-Fi beats", "search Lo-Fi beats https://www.youtube.com/results?search_query=Lo-Fi+beats"), ("google best pizza in Miami", "search best pizza in Miami https://www.google.com/search?q=best+pizza+in+Miami"), ('search for "how to tie a tie"', "search 5 how to tie a tie"), ("search for salt and pepper", "search 5 salt and pepper")]
VIDEO = [("skip ahead 30 seconds", "film 30"), ("go back a minute", "film -60"), ("rewind", "film -10"), ("jump to 2:30", "film 150"), ("start it over", "film 0"), ("skip the ad", "film ad"), ("skip", "film any"), ("fast forward two minutes", "film 120"), ("skip ahead an hour and a half", "film 5400"), ("go to the 5 minute mark", "film 300")]
TIMERS = [("Set a timer for 8 seconds for the pasta.", "timer 8 pasta"), ("Set a ten minute timer.", "timer 600"), ("set a 10-minute timer for the chicken", "timer 600 chicken"), ("start a pasta timer for ten minutes", "timer 600 pasta"), ("timer for half an hour", "timer 1800"), ("set a timer for an hour and a half", "timer 5400"),
          ("set a timer for 1 minute and 30 seconds", "timer 90"), ("remind me in ten minutes to call Mom", "timer 600 to call Mom"), ("remind me to check the oven in 5 minutes", "timer 300 to check the oven"), ("Can you set a timer for a minute?", "timer 60"), ("5 minute timer", "timer 300"), ("set a timer for two and a half hours", "timer 9000"),
          ("remind me in an hour about the laundry", "timer 3600 laundry"), ("remind me in an hour and a half to stretch", "timer 5400 to stretch"), ("set a timer for five no wait ten minutes", "timer 600"), ("cancel the timer", "timer timer"), ("cancel the pasta timer", "timer pasta timer"), ("cancel the kitchen alarm", "timer kitchen alarm"), ("stop my alarm", "timer alarm"),
          ("cancel my 7 am alarm", "timer 7 am alarm"), ("cancel my 7am alarm", "timer 7am alarm"), ("cancel my alarm for 1", "timer 1 alarm"), ("cancel the one reminder", "timer one reminder"), ("turn off the alarm for 7:30", "timer 7:30 alarm"), ("cancel the ten minute timer", "timer ten minute timer"), ("cancel my morning alarm", "timer morning alarm"), ("cancel the last timer", "timer timer"), ("cancel all alarms", "timer all alarms"), ("how long is left on the timer?", "timer True"), ("snooze", "timer 10"), ("snooze for five minutes", "timer 5"), ("snooze the alarm for 90 seconds", "timer 1.5"), ("snooze it for two and a half minutes", "timer 2.5"), ("snooze for 120 seconds", "timer 2"), ("set a kitchen timer for five minutes called Pasta", "timer 300 Pasta"), ("start a new kitchen timer for five minutes named Bread", "timer 300 Bread"), ("set a quick timer for ten minutes for the tea", "timer 600 tea"), ("set a kitchen timer for five minutes", "timer 300"), ("start a new timer for five minutes", "timer 300"), ("set a timer for five minutes for the kitchen", "timer 300 kitchen"), ("remind me in ten minutes about the kitchen", "timer 600 kitchen"), ("set a pasta timer for ten minutes for the kids", "timer 600 pasta"), ("set a kitchen timer for five minutes for pasta and a timer for ten minutes", None), ("in twenty minutes remind me to take the pizza out", "timer 1200 to take the pizza out")]


@pytest.mark.parametrize("text,want", [*SOUND, *SYSTEM, *WINDOWS, *APPS_, *PRESS, *SCROLL])
def test_does(text, want):
    assert short(do(text)) == want


@pytest.mark.parametrize("text,want", [
    ("volume up 10", dict(act="louder", by=10)), ("turn the volume up ten percent", dict(act="louder", by=10)), ("volume down 20", dict(act="quieter", by=20)), ("turn the volume down by 40", dict(act="quieter", by=40)), ("turn my laptop's volume down five points", dict(act="quieter", by=5)),
    ("brightness up 20", dict(act="brighter", by=20)), ("turn the screen brightness down by ten percent", dict(act="darker", by=10)), ("volume up to 10", dict(act="volume", to=10)), ("turn the volume down to 20 percent", dict(act="volume", to=20)), ("volume 10", dict(act="volume", to=10)),
    ("volume up max", dict(act="volume", to=100)), ("brightness down to 20", dict(act="brightness", to=20)), ("volume down half", dict(act="volume", to=50)), ("volume up seventy", None), ("turn the volume down at 10", None), ("brightness up 60", None),
    ("turn it up at eight", None), ("turn the music down at nine", None), ("turn the volume down at twenty one", None), ("turn the brightness up at twenty two", None), ("turn it down at 8 percent", dict(act="volume", to=8)), ("turn it down at thirty", dict(act="volume", to=30)), ("turn the volume up at fifty", dict(act="volume", to=50)),
    ("turn it down to eight", dict(act="volume", to=8)), ("set the volume at eight", dict(act="volume", to=8))])
def test_so_much_louder_is_not_that_loud(text, want):
    assert do(text) == (want and [dict(do="pc", **want)])


@pytest.mark.parametrize("text,want", [
    ("put firefox on the left half and terminal on the right third", ("firefox", "left half", "terminal", "right third")), ("put terminal on the right third and firefox on the left half", ("terminal", "right third", "firefox", "left half")),
    ("put firefox on the left and terminal on the right third", ("firefox", "left two thirds", "terminal", "right third")), ("firefox on the left side, terminal on the right two thirds", ("firefox", "left third", "terminal", "right two thirds")),
    ("put firefox on the left half and terminal on the right two thirds", ("firefox", "left third", "terminal", "right two thirds")), ("firefox left half, terminal right", ("firefox", "left half", "terminal", "right half")), ("put the current window on the left third and firefox on the right", ("", "left third", "firefox", "right two thirds")), ("put the current window and firefox side by side", ("", "left half", "firefox", "right half")),
    ("put the current window in the top right corner", ("", "top right")), ("center the current window", ("", "center")), ("put current on the left", ("current", "left half")), ("maximize current", ("current", "maximize")), ("maximize the firefox window", ("firefox", "maximize")), ("minimize the terminal app", ("terminal", "minimize")),
    ("put the current window on the left", "left half"), ("move the current window to the right half", "right half"), ("move the current window to the other screen", "other screen"), ("maximize the current window", "maximize"), ("minimize the current window", "minimize"), ("maximize this app", "maximize")])
def test_the_window_and_the_width_that_were_said(text, want, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "APPS", APPS | {"current"})          # there is an app of that name, too
    got = do(text)
    assert got == (want and [pc(want)] if want is None or isinstance(want, str) else [dict(do="arrange", windows=[dict(name=n, way=w) for n, w in zip(want[::2], want[1::2])])])


@pytest.mark.parametrize("text,want", [
    ("maximize the current app", "maximize"), ("minimize my current app", "minimize"), ("minimize this app", "minimize"),
    ("maximize current window", "maximize"), ("maximize my current window", "maximize"), ("unmaximize the current window", "restore"),
    ("fullscreen the current window", "full screen"), ("put the current app on the left", "left half")])
def test_focused_app_is_not_the_installed_app_named_current(text, want, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "APPS", APPS | {"current"})
    assert do(text) == [pc(want)]
    assert do(text, "none") is None


def test_current_app_name_beside_focused_app(monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "APPS", APPS | {"current"})
    assert do("put the current app on the left half and Current on the right third") == [
        dict(do="arrange", windows=[dict(name="", way="left half"), dict(name="current", way="right third")])]
    assert do("maximize Current app") == [dict(do="arrange", windows=[dict(name="current", way="maximize")])]
    assert do('maximize the "Current" app') == [dict(do="arrange", windows=[dict(name="current", way="maximize")])]
    assert do('put the "Current" window on the left') == [dict(do="arrange", windows=[dict(name="current", way="left half")])]
    assert do('put "the current app" on the right') is None
    assert do('put the current window and "Current" side by side') == [
        dict(do="arrange", windows=[dict(name="", way="left half"), dict(name="current", way="right half")])]


@pytest.mark.parametrize("text,want", PAGES)
def test_does_in_a_browser(text, want):
    assert short(do(text, "web")) == want


@pytest.mark.parametrize("text,want", VIDEO)
def test_does_with_a_video(text, want):
    assert short(do(text, "tube")) == want


@pytest.mark.parametrize("text,want", TIMERS)
def test_timers(text, want):
    assert short(do(text)) == want and short(do(text, "none")) == want


@pytest.mark.parametrize("text,want", [
    ("snooze for .5 minutes", None), ("snooze the timer for −90 seconds", None),
    ("set a timer for -2 minutes", None), ("set a timer for .5 minutes", None),
    ("start a -10-minute timer", None), ("snooze for 90 seconds", "timer 1.5"),
    ("set a 10-minute timer for the chicken", "timer 600 chicken"),
    ("set a timer for five minutes called K-9", "timer 300 K-9"),
    ("set a pasta timer for five minutes for the rice and a timer for ten minutes", None),
    ("set a pasta timer for five minutes called Pasta and another for ten minutes", None),
    ("set a pasta timer for five minutes named Soup", "timer 300 Soup"),
    ("set a pasta timer for five minutes for the kids", "timer 300 pasta")])
def test_timer_keeps_the_whole_request(text, want):
    assert short(do(text)) == want and short(do(text, "none")) == want


@pytest.mark.parametrize("text,want", [
    ("wake me at half past six", dict(at="06:30", on="2026-12-26", alarm=True, seconds=55800)), ("set an alarm for 7", dict(at="19:00", on="2026-12-25", alarm=True)), ("wake me at 7", dict(at="07:00", on="2026-12-26", alarm=True)), ("set an alarm for quarter to eight in the morning", dict(at="07:45", on="2026-12-26", alarm=True)),
    ("remind me at five to call mom", {"at": "17:00", "on": "2026-12-25", "for": "to call mom", "seconds": 7200}), ("remind me tomorrow at noon to water the plants", {"at": "12:00", "on": "2026-12-26", "for": "to water the plants"}),
    ("set an alarm for every weekday at 6:45", dict(at="06:45", days=[0, 1, 2, 3, 4], alarm=True)), ("remind me every monday at nine to send the report", {"at": "09:00", "days": [0], "for": "to send the report"}), ("remind me every 30 minutes to drink water", {"every": 30, "for": "to drink water"}),
    ("wake me up in twenty minutes", dict(seconds=1200, alarm=True)), ("remind me on March 3 at 10 am to call Sam", {"at": "10:00", "on": "2027-03-03", "for": "to call Sam"}), ("wake me at 5 tomorrow", dict(at="05:00", on="2026-12-26", alarm=True)), ("weck mich um 7", dict(at="07:00", on="2026-12-26", alarm=True))])
def test_by_the_clock(text, want):
    got = do(text)
    assert got and len(got) == 1 and got[0]["do"] == "timer" and {k: got[0].get(k) for k in want} == want


@pytest.mark.parametrize("text,want", [
    ("remind me to call Ana tomorrow at 12 noon", {"at": "12:00", "on": "2026-12-26", "for": "to call Ana"}), ("remind me to call Ana on Sunday at noon", {"at": "12:00", "on": "2026-12-27", "for": "to call Ana"}), ("set an alarm for 12 noon", dict(at="12:00", on="2026-12-26", alarm=True)),
    ("remind me at twelve midnight to sleep", {"at": "00:00", "on": "2026-12-26", "for": "to sleep"}), ("remind me at ten to midnight to sleep", {"at": "23:50", "on": "2026-12-25", "for": "to sleep"}), ("remind me at ten to noon to leave", {"at": "11:50", "on": "2026-12-26", "for": "to leave"}),
    ("remind me to call at half past nine", {"at": "21:30", "for": "to call"}), ("remind me to buy a ticket for Friday at 5", {"at": "17:00", "on": "2026-12-25", "for": "to buy a ticket for Friday"}), ("remind me at 9 to pay rent by Friday", {"at": "21:00", "on": "2026-12-25", "for": "to pay rent by Friday"}),
    ("remind me to enjoy the sun at 9", {"at": "21:00", "for": "to enjoy the sun"}), ("remind me to plan the week at 9", {"at": "21:00", "for": "to plan the week"}),
    ("remind me to pay rent on the first of January at 9", {"at": "09:00", "on": "2027-01-01", "for": "to pay rent"}), ("remind me at 5 to answer the mail from last Friday", {"at": "17:00", "on": "2026-12-25", "for": "to answer the mail from last Friday"}), ("remind me to look at the 2027 budget at 5", {"at": "17:00", "for": "to look at the 2027 budget"}),
    ("remind me to buy the second sun cream at 5", {"at": "17:00", "for": "to buy the second sun cream"})])
def test_noon_and_words_that_are_no_day(text, want):
    got = do(text)
    assert got and len(got) == 1 and {k: got[0].get(k) for k in want} == want


@pytest.mark.parametrize("text", [
    "remind me to pay rent on Feb 3 at 9", "remind me to pay rent on Jan 2nd at 9", "remind me to pay rent on the 3rd of Jan at 9", "remind me at 9 to pay rent on Feb 3", "remind me to pay on 2027-02-03 at 9", "remind me to call Ana on Tue at 9", "set an alarm for Feb 3 at 9",
    "set an alarm at 9 for Feb 3", "remind me to call Ana by Friday at 9", "remind me to call Ana on Christmas day at 9", "remind me to call Ana on Monday the 4th at 9", "remind me to call Ana at the end of the month at 9", "remind me to call Ana on my birthday at 9",
    "remind me to call Ana before Friday at noon", "remind me to call Ana in the mornings at 9", "remind me to call Ana on weeknights at 9", "remind me to pay rent Friday week at noon", "remind me about Black Friday at 9", "remind me to call Ana in two business days at 9",
    "remind me to call mom at half seven tonight", "remind me to pay rent on the first Monday of January at 9", "remind me at 9 to pay rent on the last Friday of the month", "remind me to pay rent on the first Monday at 9", "remind me to pay rent on the first weekday of January at 9", "remind me to pay rent on the 2nd Tue of March at 9",
    "remind me to call Ana on New Year's Day 2027 at 9", "remind me to call Ana on Christmas 2027 at 9", "set an alarm for Christmas Day 2027 at 7", "remind me to pay rent in March 2027 at 9", "remind me to call Ana on Australia Day at 9", "remind me to call Ana on Weds at 6 pm", "remind me at 9 to call Ana on Weds", "set an alarm for Weds at 7"])
def test_a_day_that_is_not_understood_is_not_today(text):
    assert do(text) is None


@pytest.mark.parametrize("text,want", [("undo", "undo"), ("undo that", "undo"), ("put it back", "undo"), ("take that back", "undo"), ("undo the last three", "undo 3"), ("undo everything", "undo True"), ("erase what you wrote", "erase"), ("scratch that", "erase"), ("clear the marks", "unmark")])
def test_taking_back(text, want):
    assert short(do(text)) == want


@pytest.mark.parametrize("text,want", [
    ("type hello world", "type hello world"), ('type "open Firefox"', "type open Firefox"), ("Type Hello, Ada!", "type Hello, Ada!"), ("write hello Ada", "type hello Ada"), ("write: a poem is born", "type a poem is born"), ("type salt and pepper", "type salt and pepper"), ("type lamps in the search box", "set 10 lamps"),
    ("type hello and press enter", "type hello | key enter")])
def test_writes(text, want):
    assert short(do(text, form(cursor=1))) == want


@pytest.mark.parametrize("text", ["write a poem about spring", "write an email to Bob", "write Ada that I am late", "type something nice", "type it in", "type a summary of this", "type faster", "write hello to everyone and send it", "write me a letter", "type hello and open Firefox", "write python code that sorts a list", "write the invoice",
                                  "type and"])
def test_writes_nothing_by_itself(text):
    assert do(text, form(cursor=1)) is None


@pytest.mark.parametrize("text", [
    "remind me every day at 9 for ten days to take my pills", "remind me every day at 9 to take my pills for ten days", "remind me every day at 9 to water the plants until Friday", "remind me every weekday at 8 to stretch except Friday", "remind me every day at 9 to take my pills starting tomorrow",
    "remind me every Monday at 9 to pay for three weeks", "set a daily alarm for 7 for two weeks", "remind me every 2 hours for 30 minutes to stretch", "remind me every 20 minutes to stretch for 2 hours", "remind me every 30 minutes to stretch for an hour and a half", "remind me every hour to stretch for the rest of the day",
    "remind me every hour to drink water today", "remind me every 30 minutes to stretch until 5", "remind me every 10 minutes to check the oven three times",
    "remind me every day at 9 to water the plants for a couple of days", "remind me every day at 9 for a couple of weeks to water the plants", "remind me every day at 9 to water the plants for a fortnight", "set an alarm every day at 7 for a fortnight", "remind me every day at 9 to water the plants for 48 hours",
    "remind me every day at 9 for forty eight hours to water the plants", "wake me every day at 7 for 72 hrs", "remind me every day at 9 to water the plants for up to ten days", "remind me every day at 9 to water the plants for one or two weeks", "remind me every day at 9 to water the plants through the end of the month",
    "remind me every 20 minutes to stretch for 2 hrs", "remind me every 20 minutes for 2hrs to stretch", "remind me every 20 minutes to stretch for 1.5 hours", "remind me every 20 minutes to stretch for 2 or 3 hours"])
def test_what_has_an_end_does_not_come_back_for_ever(text):
    assert do(text) is None


@pytest.mark.parametrize("text", [
    "remind me every day at 7 to work out for 30 minutes", "remind me every day at 9 to take my pill once", "remind me every night at 11 to lock up for the night", "remind me every weekday at 9 to check the calendar for today's meetings", "remind me every evening at 8 to plan for tomorrow",
    "remind me every hour to drink water", "remind me every 30 minutes to drink a glass of water", "set an alarm every weekday at 7 for work", "remind me every day at 8 for my pills",
    "remind me every day at 7 to work out for 2 hrs", "remind me every day at 7 to work out for a couple of hours", "remind me every day at 9 to check the 48 hour forecast", "remind me every Monday at 8 for garbage pickup day", "remind me every Friday at 5 to thank a couple of people", "remind me every Friday at 5 to plan the week"])
def test_what_has_no_end_comes_back(text):
    got = do(text)
    assert got and len(got) == 1 and (got[0].get("days") or got[0].get("every"))


@pytest.mark.parametrize("text", [
    "remind me every day at 9 to take my pills for a couple of weeks",
    "remind me every day at 9 to take my pills for a fortnight",
    "remind me every day at 9 to take my pills for 3 occurrences",
    "remind me every day at 9 to take my pills for 48 hours",
    "remind me every day at 9 to take my pills through December 30",
    "remind me every day at 9 to water the garden through Jan 10",
    "remind me every 20 minutes to stretch for 2 hrs",
    "remind me every 20 minutes to stretch for two more hours",
    "remind me every 20 minutes to stretch for 3 more mins",
    "set a daily alarm for 7 for a couple of weeks",
])
def test_no_unending_replacement_for_a_finite_series(text):
    assert do(text) is None


@pytest.mark.parametrize("text", [
    "remind me every day at 7 to cycle for two hours",
    "remind me every day at 9 to do the crossword for twenty minutes",
    "remind me every day at 9 to look through my notes",
])
def test_activity_length_is_not_the_end_of_the_schedule(text):
    assert do(text)[0]["days"] == list(range(7))


@pytest.mark.parametrize("cursor", [None, 2, 12])
def test_writes_only_in_a_text_box(cursor):
    assert do("type hello world", form(cursor=cursor)) is None


def test_paused_type_preserves_the_boundary_between_verb_and_words():
    s = form(cursor=1)
    assert reflex.paused_type("Please type in.", "hello world", s) == {"do": "type", "text": "hello world"}
    assert reflex.paused_type("Type", "out of stock", s) == {"do": "type", "text": "out of stock"}
    assert reflex.paused_type("Write", "Close the window", s) == {"do": "type", "text": "Close the window"}
    for prefix, rest in [("Write a", "letter"), ("Write", "to my file"), ("Type in", "lamps in the search box"),
                         ("Write", "Close the window. Press Enter"), ("Open", "Firefox")]:
        assert reflex.paused_type(prefix, rest, s) is None


@pytest.mark.parametrize("prefix,rest,written", [
    ("Type", "Send it to team@example.com.", "Send it to team@example.com."),
    ("Type", "Send it to ada+notes@example.org.", "Send it to ada+notes@example.org."),
    ("Type", "Go to https://example.org/C++.", "Go to https://example.org/C++."),
    ("Type", "I live in the U.S.", "I live in the U.S."),
    ("Type", "Thanks! Open enrollment starts Monday", "Thanks! Open enrollment starts Monday"),
    ("Type", "Shipping comes to $12.50.", "Shipping comes to $12.50."),
    ("Type", "Shipping comes to £1,234.50.", "Shipping comes to £1,234.50."),
    ("Type", "Send it to @ada.team.", "Send it to @ada.team."),
    ("Type", "Thanks to @ada.team!", "Thanks to @ada.team!"),
    ("Type", '"hello into @draft.txt"', "hello into @draft.txt"),
    ("Type", "Fees rose to 3.25 percent.", "Fees rose to 3.25 percent."),
    ("Type", "Move it to 5.30pm.", "Move it to 5.30pm."),
    ("Type", "Move it to 5.30p.m.", "Move it to 5.30p.m."),
    ("Type", "Thanks for checking. Click tracking is disabled.", "Thanks for checking. Click tracking is disabled."),
    ("Type", "Thanks. Click tracking has been disabled. We are done.", "Thanks. Click tracking has been disabled. We are done."),
    ("Type", '"Thanks. Please click I have read the terms."', "Thanks. Please click I have read the terms."),
    ("Type", "I heard someone say please open the door.", "I heard someone say please open the door."),
    ("Type", "We heard him asking could you close the door?", "We heard him asking could you close the door?"),
    ("Type", "She said, please click here.", "She said, please click here."),
    ("Type", "My friend said please open the door.", "My friend said please open the door."),
    ("Type", "Thanks. She said please open the door.", "Thanks. She said please open the door."),
    ("Type", "Hit Enter.", "Hit Enter"),
    ("Type", '"Meeting canceled. Hit Enter."', "Meeting canceled. Hit Enter."),
    ("Type", "Thanks. Hit records are rare.", "Thanks. Hit records are rare."),
    ("Write", "Press Enter", "Press Enter"),
    ("Write", "Press Enter!", "Press Enter!"),
    ("Write", "down hello world", "hello world"),
    ("Write", "down Meeting moved to Friday", "Meeting moved to Friday"),
    ("Write", "down The shipment is delayed", "The shipment is delayed"),
    ("Write", "down The steps are complete", "The steps are complete"),
    ("Write", "down The meeting moved to Friday", "The meeting moved to Friday"),
    ("Write", "down Meeting moved to Friday at noon.", "Meeting moved to Friday at noon."),
    ("Write", "down Meeting moved to next Tuesday", "Meeting moved to next Tuesday"),
    ("Write", "down Meeting moved to Tuesday, March 4", "Meeting moved to Tuesday, March 4"),
    ("Write", "down Lunch moved to next Friday at noon", "Lunch moved to next Friday at noon"),
    ("Write", "down Lunch moved to Monday, April 3 at 2pm", "Lunch moved to Monday, April 3 at 2pm"),
    ("Write", "down Dr. Smith is running late", "Dr. Smith is running late"),
    ("Write", "down Prof. Jones will call. Lunch was great.", "Prof. Jones will call. Lunch was great."),
    ("Write", "down Meeting moved to Friday. Bring your book.", "Meeting moved to Friday. Bring your book."),
    ("Write", "down Meeting canceled", "Meeting canceled"),
    ("Write", 'down "the steps required to reset my password"', "the steps required to reset my password"),
    ("Write", "down Lunch at 12:30", "Lunch at 12:30"),
    ("Write", "down Team meeting starts at 9", "Team meeting starts at 9"),
    ("Write", 'down "directions to the airport"', "directions to the airport"),
    ("Type", "the words happy birthday", "happy birthday"),
    ("Write", '"like a pirate"', "like a pirate"),
    ("Write", '"down hello world"', "down hello world"),
    ("Type", '"the words happy birthday"', "the words happy birthday"),
    ("Write", 'down "hello world"', "hello world"),
    ("Type", 'the words "happy birthday!"', "happy birthday!"),
    ("Type", '"hello to notes.txt"', "hello to notes.txt"),
    ("Type", '"hello to C++.txt."', "hello to C++.txt."),
    ("Type", '"Thanks. Click Save changes."', "Thanks. Click Save changes."),
    ("Type", '"Close the window and press Enter"', "Close the window and press Enter"),
])
def test_paused_type_only_removes_unquoted_instructions(prefix, rest, written):
    for verb in (("Type", "Type in") if prefix == "Type" else (prefix,)):
        assert reflex.paused_type(verb, rest, form(cursor=1)) == {"do": "type", "text": written}


@pytest.mark.parametrize("prefix,rest", [
    ("Write", "like a pirate"),
    ("Write", "down directions to the airport"),
    ("Write", "down directions to the airport."),
    ("Write", "down instructions for making coffee"),
    ("Write", "down a poem about the meeting"),
    ("Write", "down what time the meeting is"),
    ("Write", "down directions to the airport at noon"),
    ("Write", "down the steps to reset my password"),
    ("Write", "down the steps required to reset my password"),
    ("Write", "down the steps I have to follow"),
    ("Write", "down instructions needed for making a cake"),
    ("Write", "down the details needed for tomorrow"),
    ("Write", "down the materials required to repair it"),
    ("Write", "down the steps. Required to reset my password."),
    ("Write", "down the steps. Tracking is disabled."),
    ("Write", "down the steps involved"),
    ("Write", "down the instructions which are missing"),
    ("Write", "down Meeting moved to Friday and press Enter"),
    ("Write", "down Meeting canceled. Hit Enter."),
    ("Write", "down Meeting canceled. Press Enter."),
    ("Write", "down Meeting canceled. Please tap the Tab key."),
    ("Write", "down Meeting canceled; push Control plus S."),
    ("Write", "down Meeting canceled and hit Tab"),
    ("Write", "down Meeting moved to next Tuesday and click Save"),
    ("Write", "down Meeting moved to Tuesday, March 4. Hit Enter."),
    ("Write", "down Meeting moved to next Tuesday to reset my password"),
    ("Write", "down Meeting moved to check my email"),
    ("Write", "down Meeting moved to next 5"),
    ("Write", "down Meeting moved to Tuesday Friday"),
    ("Write", "down Dr. Smith. Lunch is at noon."),
    ("Write", "down Dr. Smith is running late. Tap Enter."),
    ("Type", "I heard someone say please open the door. Please click Save."),
    ("Type", "I heard someone say. Please open the door."),
    ("Type", "I heard someone say please open the door please click Save"),
    ("Type", "Thanks for doing what I asked please click Save."),
    ("Type", "Thanks for letting me know what she said please open my email."),
    ("Type", "Thanks and tap Enter"),
    ("Type", "Thanks for checking please hit Enter."),
    ("Type", "Thanks! Open Firefox"),
    ("Type", "Thanks! Click Save draft."),
    ("Write", "Press Enter and click Save draft"),
    ("Type", "hello to notes.txt"),
    ("Type", "hello to C++.txt."),
    ("Write", "hello to draft(2).md!"),
    ("Type", "hello into copy#1.csv"),
    ("Type", "hello to 2026.txt"),
    ("Type", "hello to 12.50.csv."),
    ("Type", "hello to 123.7z"),
    ("Type", "hello to @team/notes.md"),
    ("Type", "hello into @draft.txt"),
    ("Type", "hello in @project.notes"),
    ("Type", "hello to my @draft.txt."),
    ("Type", "Thanks. Please click I have read the terms."),
    ("Type", "Thanks. Please click Tracking is disabled."),
    ("Type", "Thanks, could you click I have read the terms?"),
    ("Type", "Thanks. Click I am over 18."),
    ("Type", "Thanks! Your message arrived. Would you please click I have read the terms?"),
    ("Type", "Thanks for checking please click I have read the terms"),
    ("Type", "Thanks. Click Save changes."),
    ("Type", "Thanks. Click Save. It is ready."),
    ("Type", "Thanks! Click Save changes at noon."),
    ("Type", "Thanks. Click tracking is disabled. Click Save draft."),
    ("Write", "down hello to notes.txt"),
    ("Type", "the words hello and press Enter"),
    ("Type", '"hello" and send it'),
])
def test_paused_type_ambiguous_or_mixed_is_not_a_shortcut(prefix, rest):
    for verb in (("Type", "Type in") if prefix == "Type" else (prefix,)):
        assert reflex.paused_type(verb, rest, form(cursor=1)) is None


def test_paused_type_with_visible_button_does_not_paste_a_second_command():
    s = Screen(rows(("field", "Message"), ("button", "Save changes"), ("button", "Tracking is disabled")), cursor=1)
    assert reflex.paused_type("Type", "Thanks. Click Save changes.", s) is None
    assert reflex.paused_type("Type", "Thanks. Click Tracking is disabled.", s) is None


# ---- what has to be left to somebody who thinks ----

NOTHING = """open the pod bay doors
open the door
open your eyes
open a can of beans
open that file
open the file
open it
open the
open up about your feelings
open firefox and write an email to Bob
open Files and click Downloads
open the second email from Ada
open the newest pdf
open a new account
open source software
open firefox in a private window
is firefox open?
should I close this?
why did you close this
how do I close a tab in vim
what does close tab do
did you close the window
don't close this
do not close this
don't scroll down
never close this window
don't mute it
close to the edge
close the deal
close the door
close the poll on Friday
close all windows
close everything
close all tabs but this one
close the budget window
quit smoking
quit your job
exit through the gift shop
kill the process
force quit firefox
click the first one that looks cheap
click send if it looks right
click unfollow
click the button next to the price
click and drag the card
click subscribe
press releases
press the button that saves
press backwards
press conference at noon
hit the road
hit the gym
tap water is fine
push the changes to github
go to sleep mode settings and tell me what it says
go to school
go to the store and buy milk
go ahead and fix it
go for a walk
go over the numbers with me
go through my mail
go 30 seconds
let's go to Paris
take me to the moon
show me a picture of a cat
show me how you did that
show me the cheapest one
show me what changed
select the three cheapest
select the text about refunds
choose a good laptop
check the weather
check this for typos
check whether the build passed
start the car
start a new project
start working on it
start over with the poem
run git status
run a marathon
get me a coffee
scroll through the reasons why
scroll and tell me what you see
scroll down and find the price
scroll until you see how it ends and then tell me
is there more if I scroll down
why does it scroll down
next week
next steps
what comes next
the next song is great
skip lunch
skip the intro and summarize the rest
play some jazz
play Taylor Swift on Spotify
play this game for me
play the devil's advocate
play it cool
pause for thought
turn it over
turn the page
turn the lights off
turn up at nine
turn left
turn this into a table
turn that frown upside down
turn on the oven
turn down the offer
turn the image to the left
mute everyone except Ada
mute the third person
volume of a sphere
volume two of the encyclopedia
what's the volume
how loud is it
set the volume to where it was before
set the volume to two hundred
volume to
make it louder in the second paragraph
make it bigger
make this window transparent
make the text red
maximize profit
maximize the budget for next year
minimize the risk
minimize costs and tell me how
brightness of the sun
lock in the price
lock the door
lock this cell
restart the discussion
restart the server
shut down the company
shut down
log out of facebook
log the error
delete the last row
delete everything
delete this file
clear my schedule
remove the background
empty the cart
send it
send hello to Ada
buy it
post it
reply to Ada
add milk to my shopping list
save this page as a pdf on my desktop
save the whales
save money
copy the table into the spreadsheet
copy that style to the title
paste it three rows below
select all posts about cats
search for
search for some...
search for a
search for what the capital of France is
search my files for the invoice
search
google
google it
look up from your desk
look at this
look for it
find the typos in this document
find the biggest number in this list
find a hotel in Rome
find my phone
where is my phone
where is Rome
where am I
where did you put the file
what is this
what is the time
what is on my screen
who wrote this
how do I cook rice
how are you
how long is this movie
how long does it take
tell me a joke
tell me when dinner is ready
tell me when the next train goes
tell me when my laundry is done
let me know what you think
set a timer
set a timer for eight
set a timer for zero minutes
set two timers for five minutes
set a timer for ten minutes for the pasta and five minutes for the eggs
remind me to send the video in the morning
remind me later
remind me to call mom
remind me in ten minutes to check the page and tell me what it says
wake me at seven or eight
wake me when it is over
wake me at 25
set an alarm
cancel the meeting
cancel my flight
turn off tomorrow's alarm
cancel alarm at 7 am
cancel the alarm for tomorrow
cancel the next alarm
stop the timer in ten minutes
alarm clock history
move it to the right
move this to the right
move the cursor to the right
move the card to done
move to Berlin
put the code on the left
put the milk in the fridge
put it down
put that in the email
put milk on the left and eggs on the right
left wing politics
firefox left the market
dark mode is ugly
I like dark mode
is dark mode on
what is dark mode
the screenshot is blurry
take a screenshot and send it to Ada
take a note of the price and compare it
wifi is slow
why is the wifi off
my bluetooth is off
bluetooth speakers under 50 dollars
workspace ideas
my workspace is messy
desktop computers are cheap
zoom call with Ada
zoom meeting tomorrow at nine
undo the damage he did
undo the rename
put my downloads back
take back what you said about him
he said close this tab
she told me to open Firefox
the button says click here
"open Firefox"
the note says "delete everything"
what happens if I say "close this window"
reply with "scroll down"
translate "open the door" into French
draft a mail that says "turn it off"
when I say stop, open mail
when I say it is time I mean it
remember to call Ada at five
remember when we met
do you remember my name?
remember that Ada likes tea and open mail
make that four
no wait, make that four
actually two would be better
no
yes
okay
stop
never mind
goodbye
seven
three
the second one
faster
slower
again
next one
that's good
uh
hmm
um the
and
the
thanks
hello
write a poem
write hello world
draw a house
summarize this page
translate this
explain this
read this page to me
read it
fix this
I need to close a chapter in my life
I went back home yesterday
we should go back to the old design
it was a volume of poems
my sister moves on Monday. Write her a card.
Compare these two tabs
Fill in this form, my name is Ada
Reply to this mail with the March figures
Like every post about cats on this page
Unsubscribe from all of these except my bank
Press Claim the moment it appears
What did I miss
Do I need an umbrella tomorrow
öffne die Tür zu meinem Herzen und sag etwas
abre la puerta de la nevera
ouvre la bouteille de vin
warum ist das Fenster offen
no cierres esto
não feche isso
ne ferme pas la fenêtre
non chiudere la finestra
cierra
was kostet das""".split("\n")


@pytest.mark.parametrize("text", ["play the next song twice", "Could you play the previous track three times?", "please play the last song a couple of times", "pause the music for one minute", "Would you mind pausing that for one minute?"])
def test_how_often_and_how_long_is_not_dropped(text):
    assert do(text) is None


@pytest.mark.parametrize("text,want", [("skip twice", "next | next"), ("next song three times", "next | next | next"), ("go back a song twice", "previous | previous"), ("play the next song", "next"), ("play the last song", "previous"), ("pause it for a minute", "pause"), ("pause it, just one minute", "pause"), ("pause the music for one second", "pause")])
def test_going_on_by_several_songs(text, want):
    assert short(do(text)) == want


@pytest.mark.parametrize("text", NOTHING)
def test_left_to_the_brain(text):
    assert do(text) is None


@pytest.mark.parametrize("text", ["open the pod bay doors", "scroll down and tell me the price", "is this tab open?", "close the pricing tab", "close the gmail tab", "go back to school", "go back to the drawing board", "back to work", "forward this to Ada", "forward the email", "refresh my memory", "reload the gun", "play the second video", "go to the invoice tab",
                                  "search the web", "search this page for typos", "google it", "search for C++ tutorials", "click the shorts that are funny", "skip ahead", "skip ahead 30 seconds", "jump to conclusions", "new tab groups are nice", "zoom in on the second chart", "tab nine", "next tab over is broken", "the back of the book", "open the third result", "subscribe"])
def test_left_to_the_brain_in_a_browser(text):
    assert do(text, "web") is None


@pytest.mark.parametrize("text", ["skip a grade", "go 30 seconds", "jump the gun", "go back to 2019", "skip ahead to the good part", "start the video over my dead body", "how long is this video", "jump to the part where he sings", "rewind the tape in your mind"])
def test_left_to_the_brain_with_a_video(text):
    assert do(text, "tube") is None


@pytest.mark.parametrize("text", ["close this", "maximize", "scroll down", "go back", "show numbers", "click Send", "type hello", "snap left", "undo that button", "read this", "tell me when this is done", "close this tab", "copy that"])
def test_nothing_without_a_window(text):
    assert do(text, "none") is None


@pytest.mark.parametrize("text", ["Google Chrome", "Google Slides, editing", "look for tax files and take that text out again", "search for lamps and show me the next page", "search messages", "search files", "search the search bar", "search the shop for lamps", "Look for the invoice in",
                                  "scroll down to the", "hide that", "next field", "open the next tab", "remember that", "previous tab"])
def test_found_in_the_tests_for_windows(text):
    assert do(text) is None


@pytest.mark.parametrize("text,words_,url", [("search the search bar for rainy piano", "rainy piano", ""), ("search here for floor lamps", "floor lamps", ""), ("Alan Turing in Wikipedia", None, ""), ("Search Alan Turing in Wikipedia", "Alan Turing", "wikipedia"),
                                              ("Procura sapatos vermelhos na Amazon", "sapatos vermelhos", "amazon"), ("google pizza in rome", "pizza in rome", "google")])
def test_searches(text, words_, url):
    got = do(text)
    assert got is None if words_ is None else (got[0]["do"], got[0]["words"]) == ("search", words_) and url in got[0].get("url", "")


def test_search_on_a_site_with_no_words():
    assert do("Search on YouTube.")[0]["do"] == "go"


@pytest.mark.parametrize("text", [
    "Search the log for how to render all 12 layers",
    "Search my notes for project alpha",
    "Search the log",
    "Search history",
    "Search for rent in saved notes",
    'Search the log for "Project Canary" on Google',
    "Search my saved notes for Project Canary on YouTube",
    "Search browser history for Project Canary",
    "Search for Project Canary in my logs from yesterday",
    "Search for Project Canary in my app logs",
    'Search OneNote notes for "Project Canary" without using Obsidian',
    "Search my Desktop for Project Canary",
    "Search Desktop for Project Canary",
    "Search for Project Canary in Finder",
    "Search for Project Canary on the desktop",
    "Search for Project Canary in File Explorer",
    "Search for Project Canary in my OneDrive folder",
    "Search for rent in my notes on Google",
    "Search in the search box for Project Canary in my notebooks",
    "Search for songs from my notebook on YouTube",
    "Search for songs from the Project Canary notebook on YouTube",
    "Search for 'Project Canary' in my notes",
    "Search for ‘Project Canary’ in Finder on Google",
    "Search for rent in our databases on YouTube",
    "Search for rent in saved notes in databases on YouTube",
    'Search my OneNote notes for "Project Canary" on Google',
    "Search my crash logs for Project Canary",
    "Search for launch dates in my Atlas project notes",
    "Search for rent in Chrome history",
    "Search for rent in Safari history on Google",
    "Search for budget in the files I downloaded",
    "Search the notes I took yesterday for Project Canary",
    "Search the files I downloaded for budget",
    "Search the files on my desktop for budget",
    "Search the documents that we saved last week for budget on Google",
    "Search Project Atlas logs I copied for rent",
    "Search for tips on Notion in my notes",
    "Search for rent in the notes I took yesterday",
    "Search for Apollo in the Project Atlas logs",
    "Search for rent in Apple Notes",
    "Search for Project Canary on Apple Notes",
    "Search meeting notes from yesterday for Project Canary",
    "Search for Project Canary in my handwritten meeting notes",
    "Search yesterday's logs for Apollo",
    "Search yesterday’s logs for Apollo",
    "Search that log for rent", "Search for rent in my chat history",
    "Search here for logs for rent", "Search here for my notes for rent",
    "Search this document for project alpha",
    "Search logs for how to render all 12 layers",
    "Search local logs for project alpha",
    "Search all my notes for project alpha",
    "Search all files for project alpha",
    "Search for project alpha in the log",
    "Search for project alpha in this chat",
    "Search for project alpha in our database",
    'Search for "project alpha" in the log',
    'Search all my notes for "project alpha"',
])
@pytest.mark.parametrize("destination", ["default", "youtube", "box"])
def test_local_search_scope_never_uses_the_ambient_search(text, destination):
    # No native Find menu, no box on YouTube, and an unrelated site's Search field.
    draft = rows(("text", "Draft"))
    screen = {"default": Screen(draft), "youtube": web("https://www.youtube.com/", draft), "box": web()}[destination]
    assert do(text, screen) is None


def test_named_search_box_can_receive_a_bare_category():
    text = "Search in the search box for notebooks"
    assert do(text, web())[0]["words"] == "notebooks"
    assert do(text, web("https://www.youtube.com/", rows(("text", "Draft")))) is None


@pytest.mark.parametrize("text, query, engine", [
    ("Search Google for notes for project alpha", "notes for project alpha", "google"),
    ("Search YouTube for local logs for beginners", "local logs for beginners", "youtube"),
    ("Search for lectures on databases on YouTube", "lectures on databases", "youtube"),
    ("Search for piano notes for beginners on YouTube", "piano notes for beginners", "youtube"),
    ("Search for tips on Apple Notes on YouTube", "tips on Apple Notes", "youtube"),
    ("Search for songs from The Notebook on YouTube", "songs from The Notebook", "youtube"),
    ("Search for indexing in databases on YouTube", "indexing in databases", "youtube"),
    ("Search for 'indexing in databases'", "indexing in databases", "google"),
    ("Search for ‘rent in saved notes’", "rent in saved notes", "google"),
    ("Search for 'rent in my notes' on YouTube", "rent in my notes", "youtube"),
    ("Search for meeting notes templates", "meeting notes templates", "google"),
    ('Search for "project alpha in the log"', "project alpha in the log", "google"),
    ("Search for flights to Miami in July", "flights to Miami in July", "google"),
    ("Search for great moments in history", "great moments in history", "google"),
    ("Search for tutorials on Apple Notes for beginners", "tutorials on Apple Notes for beginners", "google"),
    ("Search for tips on Notion", "tips on Notion", "google"),
    ("Search for tips on Obsidian", "tips on Obsidian", "google"),
    ("Search for tutorials on OneNote for beginners", "tutorials on OneNote for beginners", "google"),
    ("Search for log cabins", "log cabins", "google"),
])
def test_named_engine_literal_and_travel_searches_keep_their_query(text, query, engine):
    assert do(text, Screen()) == [dict(do="search", words=query, url=reflex.ENGINES[engine] + query.replace(" ", "+"))]


def test_more_no_than_yes():
    yes = len(SOUND + SYSTEM + WINDOWS + APPS_ + PRESS + SCROLL + PAGES + VIDEO + TIMERS)
    assert len(NOTHING) + 60 > yes > 200


# ---- numbers, corrections, routines ----

@pytest.mark.parametrize("t,i", [("three", 2), ("number three", 2), ("the third one", 2), ("click three", 2), ("3", 2), ("the last one", 4), ("the first", 0), ("option two", 1), ("two", 1), ("to", 1), ("number five please", 4), ("seven", None), ("zero", None), ("yes", None), ("scroll down", None), ("three hundred", None), ("open mail", None), ("", None),
                                 ("I want to", None), ("open for", None), ("half", None), ("no, two", None), ("no two", None), ("is it three?", None)])
def test_pick(t, i):
    assert reflex.pick(t, 5) == i


def test_pick_goes_through_match():
    assert short(do("seven", choice=9)) == "pick 6" and do("seven", choice=5) is None and reflex.pick("twenty one", 40) == 20 and reflex.pick("the second one", 40) == 1
    assert short(do("scroll down", choice=9)) == "scroll down" and reflex.pick("to", 5, True) is None
    assert reflex.may_pick("click number") and reflex.may_pick("twenty") and not reflex.may_pick("open Files")


@pytest.mark.parametrize("said,last,want", [
    ("no wait, make that four", "set a timer for three minutes", "timer 240 timer True"), ("make that ten minutes", "set a timer for five minutes for the pasta", "timer 600 pasta pasta True"), ("no, forty", "volume to 30", "volume 40"), ("actually 20", "set the volume to thirty", "volume 20"), ("make it 5", "volume to 30", "volume 5"),
    ("no, make that seven", "wake me at six", "timer 07:00"), ("no, I meant spotify", "open firefox", "open spotify"), ("workspace three", "go to workspace two", "workspace 3"), ("no wait, make that three", "go to workspace two", "workspace 3")])
def test_corrections(said, last, want):
    steps = do(said, last=last)
    if want.startswith("timer "):
        assert len(steps) == 1 and steps[0].get("correcting") is True
        assert steps[0]["cancel"] == ("alarm" if "wake" in last else "pasta" if "pasta" in last else "timer")
    got = short(steps)
    assert got and got.startswith(want)


@pytest.mark.parametrize("said,last", [("no wait, make that four", "add two lamps to the order"), ("make that four", "set a timer for 3 minutes and 20 seconds"), ("make that seven", "wake me at half past six"), ("no", "volume to 30"), ("four", "volume to 30"), ("make it better", "volume to 30"), ("make that 200", "volume to 30"),
                                       ("no, I meant the other one", "open firefox"), ("no wait, make that four", ""), ("no, not that", "open firefox"), ("make that four?", "volume to 30"), ("make that four lamps", "volume to 30"), ("no wait", "set a timer for three minutes")])
def test_no_correction(said, last):
    assert do(said, last=last) is None


def test_while_it_scrolls():
    assert short(do("faster", rolling=True)) == "pace True" and short(do("a little slower", rolling=True)) == "pace False" and short(do("slow it down", rolling=True)) == "pace False"
    assert short(do("that's good", rolling=True)) == "halt roll" and short(do("stop", rolling=True)) == "halt roll" and short(do("scroll up", rolling=True)) == "roll up False" and short(do("speed it up", rolling=True)) == "pace True"
    assert short(do("next one", sought=True)) == "onward" and short(do("again", sought=True)) == "onward"


def test_routines():
    r = reflex.kept("When I say stream mode, open OBS, mute the sound, and turn on dark mode.")
    assert r == dict(do="routine", name="stream mode", goals=["open OBS", "mute the sound", "turn on dark mode"])
    assert reflex.kept("when I say tea, write salt and pepper")["goals"] == ["write salt and pepper"]
    assert short(do("When I say stream mode, open OBS and mute the sound.")) == "routine stream mode ['open OBS', 'mute the sound']"
    assert short(do("stream mode", routines=["Stream mode"])) == "run routine Stream mode" and short(do("start stream mode", routines=["Stream mode"])) == "run routine Stream mode" and do("stream mode is great", routines=["Stream mode"]) is None
    for t in ("when I say stop, open mail", "when I say yes, open mail", "when I say it is time I mean it", "when I say hello she smiles"):
        assert reflex.kept(t) is None


def test_notes():
    assert reflex.kept("Remember that Ada likes tea.") == dict(do="remember", note="Ada likes tea") and reflex.kept("please remember my locker is 12")["note"] == "My locker is 12" and reflex.kept("Take a note: buy milk")["note"] == "Buy milk"
    for t in ("do you remember my name?", "remember to call Ada at five", "remember when we met", "what did I say", "remember that Ada likes tea and open mail", "remember", "remember the", "I remember that day", "take a note"):
        assert reflex.kept(t) is None, t


@pytest.mark.parametrize("text,note", [
    ("Please note Thatcham is our next stop.", "Thatcham is our next stop"), ("Make a note thatched roofs need care.", "Thatched roofs need care"), ("note that Thatcham is our next stop", "Thatcham is our next stop"), ("Note that’ll be enough.", "That’ll be enough"),
    ("make a note that's the last blue tile", "That's the last blue tile"), ("note to self: that's the last blue tile", "That's the last blue tile"), ("note that: the milk is out", "The milk is out"), ("note to self that's the last blue tile", None), ("take a note thatched roofs need care", None), ("note that's", None),
    ("Make a note: kW is the power unit.", "kW is the power unit"), ("Keep in mind pH was seven.", "pH was seven"), ("remember that mm is short for millimetre", "mm is short for millimetre"), ("remember iPhone cases are in the drawer", "iPhone cases are in the drawer"),
    ("Note that'd.", None), ("Make a note that’d!", None), ("Note that’d save time.", "That’d save time"),
    ("Remember that μm is a unit", "μm is a unit"), ("Note µW per meter", "µW per meter"),
    ("remember that kids eat at six", "Kids eat at six"), ("remember that cmd is a program", "Cmd is a program"), ("take a note that McDonald's closes at ten", "McDonald's closes at ten")])
def test_a_note_keeps_its_first_word(text, note):
    assert (reflex.kept(text) or {}).get("note") == note


def test_private():
    name = lambda t: (lambda s: s and s["do"] == "private" and ("list" if s.get("list") else ("open " if s.get("off") else "shut ") + s["name"] + ("" if s["sure"] else "?")))(reflex.kept(t))
    assert name("Never look at Chase.") == "shut Chase" and name("don't look at chase dot com") == "shut chase.com" and name("this window is private") == "shut this" and name("don't look at the price") == "shut price?" and name("You can look at Chase again.") == "open Chase" and name("what's private?") == "list"
    for t in ("don't look at me", "stay out of trouble", "never look at it that way", "never look back", "is this window private?", "what is a private window"):
        assert not name(t), t


# ---- taking a sentence apart ----

@pytest.mark.parametrize("text,n", [
    ("Open Hacker News and tell me the top story.", 2), ("Open Discord. Click general.", 2), ("Refresh the page and then read me the headline", 2), ("search for salt and pepper", 1), ("My sister moves on Monday. Write her a card.", 1), ("Two things. One, go mute the radio. And then open my notes.", 2),
    ("Write Ada that the door is stuck. Open the window instead.", 1), ("search for dr. who", 1), ("remind me in ten minutes to check the page and tell me what it says", 1), ("set a timer for ten minutes and open YouTube", 2), ("open Notes and pick a pen", 1), ("scroll to the top and hit play", 2),
    ("put Notes on the left two thirds and put Firefox on the right", 1), ("search for lofi and play the first one", 2), ('click "save and open" now', 1), ("type hello and open the door", 1), ("type hello and press enter", 2), ("add milk and look for eggs to my shopping list", 1), ("Abre Firefox y maximiza la ventana", 2), ("take a note: call mom and tell Sam", 1)])
def test_parts(text, n):
    assert len(reflex.parts(text)) == n


@pytest.mark.parametrize("want", [
    ["search for 'Stay! Read On'", "explain the title"], ["search for ‘Stay! Read On’", "explain the title"], ['search for "Stay! Read On"', "explain the title"], ["search for 'keep calm and scroll down'", "scroll up"], ["search for 'keep calm and scroll down' on youtube", "scroll up"], ["search for 'cats'", "refresh"], ["refresh", "search for 'Stay! Read On'", "explain the title"],
    ["scroll up", "search for give and take examples", "explain the results"], ["refresh", "search for stop and go traffic"], ["refresh", "search for stop and go traffic", "refresh"], ["refresh", "search for cats", "open the first one"],
    ["search for dogs' toys", "open the girls' page"], ["open 'Stay", "Play'", "scroll up"], ["search for '80s music", "open the kids' page"], ["search for 'til dawn", "open the girls' page"], ["search for the class of '84", "open the kids' page"], ["search for rock 'n roll", "open the kids' page"], ["search for 'twas the night", "open the kids' page"]])
def test_what_is_looked_for_stays_whole(want):
    joined = want[0] + "".join((" and " if p.startswith(("Play", "open the")) else " then ") + p for p in want[1:])
    assert reflex.parts(joined) == want


@pytest.mark.parametrize("suffix", [
    "cancel the pasta timer", "cancel my alarm", "snooze my timer for five minutes",
    "note that Thatcham is our next stop", "remember my code name is Thatcham", "forget the Thatcham note",
])
def test_private_followup_after_a_quoted_search(suffix):
    for start in ("google 'tea' then ", "search for 'tea' then ", "search for “tea” and then please ",
                  "search for ‘80s and skip twice’ on YouTube. ", "refresh then google 'tea' then "):
        assert do(start + suffix, "web") is None
        assert reflex.local_search(start + suffix)


def test_quoted_search_and_timer_boundaries():
    for title in ("Thatcham and cancel the pasta timer", "80s and note that Thatcham is home", "tea then remember this"):
        said = f"search for '{title}' then skip twice"
        assert short(do(said, "web")) == f"search 5 {title} | next | next"
        assert not reflex.local_search(said)
    said = "search for 'cancel my alarm' then set a timer for five minutes called K-9"
    assert short(do(said, "web")) == "search 5 cancel my alarm | timer 300 K-9"
    assert not reflex.local_search(said)
    assert not reflex.local_search("make a note that 'tea' then remember the date")


def test_a_search_in_single_quotation_marks():
    assert short(do("search for '80s music and scroll down' then scroll up", "web")) == "search 5 80s music and scroll down | scroll up"
    assert short(do("search for ‘80s and play the next song twice’ then skip twice", "web")) == "search 5 80s and play the next song twice | next | next"
    assert reflex.parts("search for '80s music and open the kids' page") == ["search for '80s music", "open the kids' page"]
    assert short(do("search for 'keep calm and scroll down'", "web")) == "search 5 keep calm and scroll down" and short(do("Search for 'Stay! Read On'. Refresh.", "web")) == "search 5 Stay! Read On | reload"
    assert do("search for 'keep calm and scroll down' and mute it", "web") is None


@pytest.mark.parametrize("text, n", [("Open YouTube and search for cats and also mute it", 3), ("refresh, then search for salt and pepper and please turn the volume down", 3), ("Refresh. Search for cats. And mute it.", 3), ('refresh, then search for "cats" and mute it', 3), ("Search for 'cats' and also mute it", 2), ("Search for '80s music. Open the kids' page.", 2),
    ("refresh, then search for cats and mute it", 2), ("Search for 'cats' on YouTube. Refresh.", 1)])
def test_an_order_after_a_search_is_not_looked_for(text, n):
    assert len(reflex.parts(text)) == n


def test_plain():
    assert reflex.plain("Two things. One, mute the music") == "mute the music" and reflex.plain("open two things") == "open two things" and reflex.plain("Hey Terp, could you please go back now, thanks") == "go back" and reflex.plain("") == ""


@pytest.mark.parametrize("t,ok", [("scroll down", 1), ("open Firefox", 1), ("volume to 30", 1), ("show numbers", 1), ("close this", 1), ("firefox left terminal right", 1), ("skip ahead 30 seconds", 1), ("tradingview", 0), ("abre YouTube", 1), ("go to", 0), ("open the", 0), ("put notes on the left", 0), ("search for lofi", 0), ("skip ahead", 0), ("rewind", 0),
                                  ("skip ahead a minute", 0), ("volume to", 0), ("open Files and", 0), ("what is this", 0), ("", 0), ("tell me when it says build", 0), ("clear that", 1), ("undo", 1)])
def test_shaped(t, ok):
    assert reflex.shaped(t) is bool(ok)


def test_later_and_rolls():
    assert reflex.is_later("tell me when it says done") and reflex.is_later("please let me know when this is ready") and not reflex.is_later("tell me a story")
    assert reflex.rolls("keep scrolling") and reflex.rolls("scroll until I say stop") and not reflex.rolls("scroll down") and not reflex.rolls("keep scrolling and tell me what you see")


# ---- other languages ----

@pytest.mark.parametrize("text,want", [
    ("Öffne Firefox", "open firefox"), ("Abre Firefox, por favor", "open firefox"), ("ouvre Spotify", "open spotify"), ("abre o Spotify", "open spotify"), ("apri Spotify", "open spotify"), ("ouvre le navigateur", "open browser"), ("öffne die Dateien", "open files"), ("schließ das Fenster", "close"), ("cierra esta pestaña", "close tab"),
    ("chiudi Spotify", "quit spotify"), ("ferme Spotify", "quit spotify"), ("clique sur Send", "click 2"), ("pulsa Send", "click 2"), ("premi Send", "click 2"), ("clica em Send", "click 2"), ("drück auf Send", "click 2"), ("nach unten scrollen", "scroll down"), ("baja un poco", "scroll down"), ("descends un peu", "scroll down"), ("desce", "scroll down"), ("scorri giù", "scroll down"),
    ("mach die Musik leiser", "quieter"), ("sube el volumen", "louder"), ("monte le son", "louder"), ("aumenta o volume", "louder"), ("abbassa il volume", "quieter"), ("Lautstärke auf 30 Prozent", "volume 30"), ("volume a trenta", "volume 30"), ("stell einen Timer auf zehn Minuten", "timer 600"), ("pon un temporizador de cinco minutos", "timer 300"),
    ("mets un minuteur de dix minutes", "timer 600"), ("coloca um temporizador de dez minutos", "timer 600"), ("metti un timer di dieci minuti", "timer 600"), ("rückgängig", "undo"), ("deshacer", "undo"), ("dunkelmodus an", "dark mode"), ("Abre Firefox y maximiza la ventana", "open firefox | maximize"), ("nächster Arbeitsbereich", "next workspace"),
    ("bloquea la pantalla", "lock"), ("fais une capture d'écran", "screenshot")])
def test_other_languages(text, want):
    assert short(do(text)) == want
    code = next((c for c, w in (("de", "Öffne|öffne|schließ|drück|nach |mach |Laut|stell |rück|dunkel|nächster"), ("fr", "ouvre|ferme|clique sur|descends|monte le|mets|fais")) if text.startswith(tuple(w.split("|")))), None)
    if code:
        assert short(do(text, lang=code)) == want


# ---- being careful ----

def test_it_reads_the_window_once_and_only_when_needed():
    s = form()
    do("turn it up", s), do("open Firefox", s), do("set a timer for ten minutes", s), do("scroll down", s)
    assert s.reads == 0
    do("click Send", s)
    assert s.reads == 1
    calls = []
    assert short(do("click Send", s, look=lambda: calls.append(1) or FORM)) == "click 2" and calls == [1] and s.reads == 1


def test_the_delete_key_is_nobodys_guess():
    s = Screen(rows(("row", "Mail from Ada")))
    assert do("press delete", s) is None and do("press alt f4 now or never", s) is None and short(do("press page down", s)) == "key pagedown"


def test_a_dead_window():
    class Dead(Screen):
        def read(self): raise RuntimeError("gone")
        menu_commands = focused = selection = read
    s = Dead(FORM)
    assert do("click Send", s) is None and do("read this", s) is None and do("type hello there", s) is None and do("new folder", s) is None and short(do("turn it up", s)) == "louder"


def test_reads_the_selection():
    assert short(do("read this to me", form(selected="Some words"))) == "aloud" and do("read this to me") is None


def test_a_terminal_is_no_text_box():
    s = Screen(rows(("area", "Terminal")), app="Terminal", bundle="org.gnome.Terminal", cursor=1)
    assert short(do("copy that", s)) == "key ctrl+shift+c" and short(do("paste it", s)) == "key ctrl+shift+v" and do("select all", s) is None


def test_paused_open_and_media_followups_stay_local():
    for lead in ("Can you", "I want you", "I want you to", "How about"):
        assert short(do(lead + " open Spotify")) == "open spotify"
        assert short(do(lead + " play a song")) == "play"
    assert short(do("Play a song.")) == "play"
    for other in ("Play a song called Blue Sky", "Play a song by Ada", "Don't play a song",
                  "Search for play a song", "Type play a song", "How about I play a song"):
        assert short(do(other)) != "play", other


def test_song_request_waits_for_the_artist_but_the_final_is_local():
    for lead in ("", "Can you ", "I want you ", "I want you to ", "How about ", "Hey Terp, could you please "):
        for request in ("play a song", "play music"):
            prefix = lead + request
            assert not reflex.shaped(prefix) and not reflex.shaped(prefix + ", please.")
            assert short(do(prefix)) == "play"
            assert short(do(prefix + " by Nina Simone")) != "play"
    assert not reflex.shaped("Open the folder,") and reflex.shaped("Open the folder.")
    assert short(do("Play")) == "play"
    for command, action in (("Press play", "play"), ("Resume", "play"), ("Press pause", "pause"), ("Pause", "pause")):
        assert reflex.shaped(command) and short(do(command)) == action


def test_the_button_or_the_music():
    s = web("https://www.youtube.com/watch?v=abcdefg", rows(("button", "Pause (k)")))
    assert short(do("hit pause", s)) == "pause" or short(do("hit pause", s)) == "click 1"
    assert do("hit play", s) is None and short(do("hit play", web(all_=rows(("button", "Play (k)"))))) == "click 1" and short(do("hit play", form())) == "play"


def test_results_on_known_sites():
    v = lambda i, n: ("link", n, dict(web=True, url=f"https://www.youtube.com/watch?v=video{i}xx"))
    s = web("https://www.youtube.com/results?search_query=lofi", rows(v(1, ""), v(1, "First of all"), v(2, "Second song"), v(3, "Third")))
    assert short(do("play the second one", s)) == "click 3" and short(do("open the first video", s)) == "click 2" and do("play the fifth one", s) is None
    ad = web("https://www.youtube.com/results?search_query=lofi", rows(("text", "Sponsored"), v(1, "First"), v(2, "Second")))
    assert do("play the second one", ad) is None and do("open the second result", web()) is None


def test_menu_command():
    m = [list(p) for p in MENUS]
    assert reflex.menu_command("export", m) == ["File", "Export…"] and reflex.menu_command("bold", m) == ["Format", "Font", "Bold"] and reflex.menu_command("cook rice", m) is None and reflex.menu_command("make text bold", m) is None


def test_in_order():
    r = [Row(1, "button", "a", frame=Rect(200, 10, 50, 20)), Row(2, "button", "b", frame=Rect(10, 12, 50, 20)), Row(3, "button", "c", frame=Rect(10, 80, 50, 20)), Row(4, "button", "d")]
    assert [x.id for x in reflex.in_order(r)] == [2, 1, 3, 4]


@pytest.mark.parametrize("text,hour,want", [
    ("wake me tomorrow at 8", 0, None), ("remind me tomorrow at 9 to call Ana", 1, None), ("set an alarm for 7 tomorrow", 3, None), ("remind me tomorrow morning at 8 to call Ana", 0, None), ("wake me at 8", 0, "2026-12-25 08:00"), ("wake me tomorrow at 8", 4, "2026-12-26 08:00"),
    ("wake me tomorrow at 3", 15, None), ("set an alarm for 2 tomorrow", 15, None), ("wake me on Sunday at 3", 15, None), ("set an alarm for every day at 3", 15, None), ("wake me tomorrow at 3 am", 15, "2026-12-26 03:00"), ("wake me tomorrow at 4", 15, "2026-12-26 04:00"),
    ("remind me tomorrow at 3 to call Ana", 15, "2026-12-26 15:00"), ("set an alarm for 3", 13, "2026-12-25 15:00"), ("set an alarm for 12", 14, None), ("set an alarm for 12", 9, "2026-12-25 12:00"), ("remind me at 0605 to call Ana", 15, "2026-12-26 06:05"), ("remind me at 605 to call Ana", 15, "2026-12-25 18:05"),
    ("set a morning alarm for 7", 15, None), ("set a morning alarm for 7", 21, "2026-12-26 07:00"), ("remind me at 8 to take my evening pill", 1, None), ("remind me at 8 to take my evening pill", 15, "2026-12-25 20:00"), ("remind me at 8 pm to plan breakfast", 15, "2026-12-25 20:00")])
def test_nobody_guesses_the_night_or_the_afternoon(text, hour, want):
    got = do(text, now=NOW.replace(hour=hour, minute=40))
    assert (f"{got[0]['on']} {got[0]['at']}" if got else None) == want


@pytest.mark.parametrize("text,want", [("set a timer for 90 seconds for the eggs", "Okay, 1 minute 30 seconds for eggs."), ("remind me in an hour to call my mom", "Okay, I'll remind you in 1 hour to call your mom."), ("wake me at half past six", "Okay, the alarm rings at 6:30 AM tomorrow."),
                                       ("remind me every weekday at nine to stretch", "Okay, I'll remind you every weekday at 9:00 AM to stretch."), ("cancel the timer", "Okay, it is cancelled."), ("how long is left on the timer", ""), ("turn it up", ""), ("remind me every 30 minutes to drink water", "Okay, I'll remind you every 30 minutes to drink water.")])
def test_told(text, want):
    assert reflex.told(do(text)[0]) == want


def test_numbers():
    assert [when.number(x) for x in ("forty seven", "47", "half", "max", "twenty", "ninety nine", "seventy eleven", "-3", "101", "", "to")] == [47, 47, 50, 100, 20, 99, None, None, None, None, None]
    assert when.seconds("two and a half hours") == 9000 and when.seconds("a quarter of an hour") == 900 and when.seconds("a while") is None and when.seconds("an hour and ten minutes") == 4200


def test_fast():
    words.warm()
    many = rows(*[("button", f"Button number {i} of the list") for i in range(1500)])
    s = Screen(many, menus=[["File", f"Command {i}"] for i in range(300)], cursor=None)
    all_ = [t for t, _ in SOUND + SYSTEM + WINDOWS + APPS_ + PRESS + SCROLL + TIMERS] + NOTHING
    for t in all_:
        do(t, s)                                    # the names of the rows are kept
    took = []
    for t in all_:
        words.english.cache_clear()
        at = time.perf_counter()
        do(t, s)
        took.append((time.perf_counter() - at, t))
    took.sort(reverse=True)
    assert took[len(took) // 20][0] < .01, took[:5]          # 5 ms on a PC of its own; this one is shared
    for t in ("open " * 150, "scroll down until you see " * 30, "the thank you okay please now " * 30, "put a on the left and " * 40, "set a timer for ten minutes and " * 25, "search for a and b and " * 40, "no wait " * 100, "remind me at nine to " * 40, "9 9 9 9 " * 100, "go to the " * 90):
        at = time.perf_counter()
        do(t, s), reflex.shaped(t), reflex.parts(t)
        assert time.perf_counter() - at < .5, t[:30]


def test_ticks_and_lists_by_their_names():
    s = Screen(rows(("checkbox", "Gift wrap", dict(selected=False)), ("popup", "Country"), ("button", "Order")))
    for said, want in (("tick gift wrap", (1, "on")), ("untick the gift wrap box", (1, "off")), ("check Gift Wrap", (1, "on")), ("set the country to Spain", (2, "Spain")), ("change country to New Zealand", (2, "New Zealand"))):
        got = reflex.match(said, s, Desk())
        assert [(g["do"], g["id"], g["value"]) for g in got] == [("set", *want)], said
    for said in ("check the order", "check my mail", "set the order to fast"):
        assert not any(g["do"] == "set" for g in reflex.match(said, s, Desk()) or []), said


def test_a_box_by_its_name_without_the_word_box():
    s = Screen(rows(("field", "Name"), ("area", "Notes")), cursor=1)
    step = reflex.match("type eggs and milk in notes", s, Desk())[0]
    assert (step["do"], step.get("id"), step.get("value")) == ("set", 2, "eggs and milk")


@pytest.mark.parametrize("said, want", [
    ("switch to budget 2027", [dict(do="window", window=2)]), ("switch to receipts", [dict(do="window", window=3)]), ("show me the receipts window", [dict(do="window", window=3)]), ("switch to firefox", [dict(do="open", app="firefox")]),
    ("switch to home", [dict(do="click", id=5)]), ("switch to a better plan", None), ("switch to the other window", None), ("switch to dark mode", [dict(do="pc", act="dark mode")]), ("go to sleep", None),
    ("how much time is left", [dict(do="timer", list=True)]), ("how much time do I have left", [dict(do="timer", list=True)]), ("how much time is left in the movie", None), ("how long is left on the download", None),
    ("forget that I like tea", [dict(do="forget", note="I like tea")]), ("forget that my sister lives in Bonn.", [dict(do="forget", note="My sister lives in Bonn")]), ("forget what I said about coffee", [dict(do="forget", note="Coffee")]),
    ("forget that", None), ("forget it", None), ("forget that meeting", None), ("forget the milk", None), ("forget that I said anything", None), ("forget that I like tea and open Firefox", None),
    ("scroll to the order button", [dict(do="seek", words="order", up=False)])])
def test_what_went_to_a_model_for_nothing(said, want):
    got = reflex.match(said, form(), Desk(), dict(now=NOW))
    assert (got and [dict(s) for s in got]) == want


def test_words_in_a_picture_are_pressed_only_when_they_are_exactly_that():
    seen = [Row(90001, "text", "Layers", hint="seen", frame=Rect(5, 5, 60, 20)), Row(90002, "text", "Price 20.00 EUR", hint="seen", frame=Rect(5, 50, 60, 20)), Row(90003, "text", "Canvas", hint="seen", frame=Rect(5, 80, 60, 20)), Row(90004, "text", "Canvas", hint="seen", frame=Rect(5, 120, 60, 20))]
    say = lambda t, **m: reflex.match(t, Screen(seen, **m), Desk(), {})
    assert say("click layers") == [dict(do="click", id=90001)] and say("click price") is None and say("click canvas") is None and say("layers") is None
    assert say("click layers", app="xterm", bundle="xterm") is None
