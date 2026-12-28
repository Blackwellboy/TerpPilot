"""Play, pause, next and back: the buttons of the video in front of you, and Windows' own media controls.

Windows' controls know every player, but on some PCs they stop answering. A video that shows needs none of that: its own button is pressed, and seen to have worked.
"""
import os
import re
import sys
import threading
import time

import page                                     # first: it decides how COM runs in this program
import comtypes
import listen
import native
import pc

SKIP = {"next": "ytp-next-button", "previous": "ytp-prev-button"}
AD_BUTTON = re.compile(r"\bytp-(?:skip-ad-button|ad-skip-button)\b")
AD_BADGE = re.compile(r"(?:^|\s)ytp-ad-(?:simple-ad-badge|badge|text)(?=\s|$)")
AD_POSITION = re.compile(r"(?i)(?:ad|advertisement|sponsored)\s*(?:[·•:]\s*)?([1-9]\d?) of ([1-9]\d?)(?:\s*[·•]\s*\d{1,2}:\d\d)?")
VIDEO = re.compile(r"youtube\.com/(?:watch|shorts/|live/)")
FILM = re.compile(r"youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/)([\w-]+)")
TITLE = listen.TUBE                                     # while a page is drawn anew its address can be missing
PLAIN = re.compile(r"(?i)(play|pause|wiedergeben|wiedergabe|abspielen|pausieren|anhalten|reproducir|pausar|pausa|lire|lecture|mettre en pause|reproduzir|riproduci|metti in pausa)(?: video| \(k\)| \(space\))?")       # a site's own button, when it has just the one
WINDOWS = "windows"
TEST = os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0]))) == "lab"      # a test never presses anything in a browser window that is not its own
last = None, None, False                               # action, Windows or videos, and (on pause) whether further back or (on a partial resume) which foreground to leave alone
since, LONG = 0.0, 3600                                 # and when. After an hour "play" is for the video in front, or for what Windows thinks of


class Deck(listen.Player):
    """The one video of a page. Unlike in listen.py no clock is needed: an advert or a live stream can be paused as well."""
    heard, skips = False, {}

    def look(self, fully=True):
        if not fully and self.button is not None:
            try:
                self.playing = self.runs(self.button.CurrentName or "")
                return self
            except comtypes.COMError:
                pass
        self.button, self.frame, self.skips = None, None, {}
        a, want, plain = page.client(), page.client().CreateCacheRequest(), []
        for x in (page.NAME, page.CLASS):
            want.AddProperty(x)
        try:
            for kind in (50000, 50005):         # its buttons, and "next", which is a link
                found = self.window.doc.FindAllBuildCache(4, a.CreatePropertyCondition(page.KIND, kind), want)
                for e in (found.GetElement(i) for i in range(found.Length)):
                    name, its = e.CachedName or "", e.CachedClassName or ""
                    if "ytp-play-button" in its:
                        self.button = self.button or e
                    elif kind == 50000 and PLAIN.fullmatch(name.strip()) and not e.CurrentIsOffscreen:
                        plain.append(e)
                    for act, mark in SKIP.items():
                        if mark in its:
                            self.skips.setdefault(act, e)
            if self.button is None and len(plain) == 1:         # "Pause" can also be a download, or an agent at work: only on a page that is heard, or was
                self.heard = self.heard or getattr(self.window, "sounding", bool)()
                self.button = plain[0] if self.heard else None
            if self.button is None:
                return None
            self.playing = self.runs(self.button.CurrentName or "")
        except (comtypes.COMError, AttributeError):
            return None
        return self


def deck(window):
    """The video of this browser window, or nothing."""
    if window is None or not hasattr(window, "steady"):
        return None
    end = time.perf_counter() + 1.5             # YouTube draws its player anew while a video begins, and for half a second there is no button
    while True:
        try:
            window.steady()
            found = Deck(window).look() if getattr(window, "doc", None) else None
        except (page.Stop, comtypes.COMError):
            found = None
        if found or not (VIDEO.search(getattr(window, "url", "") or "") or TITLE.search(native.title(window.at["window_id"]))) or time.perf_counter() > end:
            return found
        time.sleep(.05)


left, over = [], [None, []]                             # the videos that played in the tabs this request has gone away from; where it then started another one, and which of them that one takes the place of


def place(window):
    """The tab that is showing, as one that keeps its number."""
    return window.at["window_id"], next((t["id"] for t in page.tabs(window.at["window_id"]) if t["selected"]), None)


def leave(window):
    """This request goes to another tab. If a video plays here, it is remembered: only that, he may well want to go on hearing it."""
    try:
        if window is None or not hasattr(window, "steady") or not (TITLE.search(native.title(window.at["window_id"])) or window.sounding()):
            return
        window.steady()
        d, at = Deck(window).look(), place(window)
        if d and over[0] and over[0][1] == at:
            over[0][2:] = [d]                   # the new one is left again: from now on only its button says whether it plays
        if d and d.playing and at not in [x for x, _ in left]:
            left.append((at, d))
    except (page.Stop, comtypes.COMError, OSError, AttributeError):
        pass


def begun(window):
    """This request started a video here, so those it came from have to give way."""
    try:
        if left:
            at = place(window)
            over[:] = [window, at], over[1] + [x for x in left if x[0] != at]
            left.clear()
    except (page.Stop, comtypes.COMError, OSError, AttributeError):
        pass


def alone(halted=bool):
    """The request is over. Two videos at once are none: the older one is paused where it is, once the new one is seen to play. Pressed only once: in a tab that is not showing, the button says a second later what it does.
    halted: has he said stop? Then nothing is pressed any more."""
    new, old = over
    left.clear()
    over[:] = None, []
    if not old:
        return

    def plays():
        if place(new[0]) == new[1]:
            return (d := deck(new[0])) and d.playing
        return len(new) > 2 and new[2].runs(new[2].button.CurrentName or "")       # he wanted to be somewhere else again after that
    try:
        end = time.perf_counter() + 2.5
        while not plays():
            if halted() or time.perf_counter() > end:
                return
            time.sleep(.05)
    except (page.Stop, comtypes.COMError, OSError, AttributeError):
        return
    for at, d in old:
        try:
            if at != new[1] and not halted() and d.runs(d.button.CurrentName or ""):        # this very button, or none: looked for anew, it would be the one of the video that plays now
                listen.invoke(d.button)
        except (comtypes.COMError, OSError):
            pass


def others(window):
    """The videos in the other browser windows, as far as they show."""
    for hwnd, _, _ in [] if TEST else native.titles():
        if window is not None and hwnd == window.at["window_id"] or not page.modern(hwnd) or native.u.IsIconic(hwnd) or page.privacy.names.shut(hwnd):
            continue
        url = page.address(hwnd)                # a private site may show in the address alone
        if page.privacy.names.shut(hwnd, url) if url else page.privacy.names.all():
            continue
        try:
            doc = page.awake(page.client().ElementFromHandle(hwnd), hwnd)
        except comtypes.COMError:
            continue
        if doc and (d := Deck(type("Seen", (), dict(at=dict(window_id=hwnd), doc=doc))()).look()):
            yield d


def focus(button):
    """It returns seconds after the button has the keyboard, so nobody waits for it."""
    comtypes.CoInitializeEx(0)
    try:
        button.SetFocus()
    except comtypes.COMError:
        pass


def skip(d, act):
    """The next video, seen to have come. YouTube often has no button for it, but always the key."""
    title = lambda: re.sub(r"^\(\d+\+?\) ", "", native.title(d.window.at["window_id"]))         # YouTube counts his messages in front of it
    which = lambda: (m := FILM.search(where(d))) and m[1]        # the address is there before the title is
    was, film = title(), which()
    if act in d.skips:
        if not listen.invoke(d.skips[act]):
            return False
    elif act == "next" and VIDEO.search(getattr(d.window, "url", "") or ""):
        try:
            threading.Thread(target=focus, args=(d.button,), daemon=True).start()       # not in the search box: there the key would be a letter
            end = time.perf_counter() + 3
            while not d.button.CurrentHasKeyboardFocus:
                if time.perf_counter() > end:
                    return False
                time.sleep(.02)
            d.window.chord("shift+n")
        except (comtypes.COMError, page.Stop):
            return False
    else:
        return False
    end = time.perf_counter() + 8               # a slow line
    while time.perf_counter() < end:
        if title() != was or film and which() not in (film, None):
            return True
        time.sleep(.05)
    raise pc.Sent(f"I pressed {act}, and the video did not change")       # not a second time some other way: that would skip two


def where(d):
    return page.address(d.window.at["window_id"])


def settled(d):
    """It was just stopped. A video that has only begun starts by itself once more, so for a moment somebody has to look."""
    clock = listen.Player(d.window).look()
    end = time.perf_counter() + (1.2 if not clock or clock.at < 6 else 0)
    while time.perf_counter() < end:
        time.sleep(.05)
        if d.look(False) and d.playing:
            d.press(False)


def press(videos, play, far=False):
    """All of these, and seen to have done so."""
    global last, since
    done = [d for d in videos if d.playing == play or d.press(play)]
    for d in done if not play else ():
        settled(d)
    if done:
        last, since = ("play" if play else "pause", [(d, where(d)) for d in done], far), time.monotonic()
        if play:
            begun(done[0].window)
    return len(done) == len(videos) > 0


def stopped():
    """The videos that the last pause stopped, as far as they are still there and still stand."""
    return [d for d, url in last[1] if where(d) == url and d.look() and not d.playing] if last[0] == "pause" and last[1] != WINDOWS else []


def windows(act):
    """Gives whether it did something. When it was so already, "play" still goes on with what was really stopped last."""
    global last, since
    did = not (pc.media(act) or {}).get("idle")
    if did and act not in SKIP:
        last, since = (act, WINDOWS, False), time.monotonic()
    return did


def fresh_start():
    """Music that was looked for plays now, and whatever was stopped before it is over: "play" is for this one."""
    global last, since
    last, since = ("play", WINDOWS, False), time.monotonic()
    pc.player.forget()


def foreground(d):
    """The player a repeated 'play' could start by mistake after a partial resume."""
    return (getattr(d.window, "at", {}).get("window_id"), where(d)) if d else None


def media(act, window=None, skips="", halted=bool):
    """Raises pc.Trouble when nothing did it. skips: he said "skip", which means the advert while one runs, or "ad", which means nothing else. halted: has he said stop?"""
    global last
    d = deck(window)
    if skips and d and past(d, window, halted):
        return
    if skips == "ad":
        raise pc.Trouble("I see no ad to skip")
    if act in SKIP:
        if d and d.playing and skip(d, act):
            return
        try:
            return windows(act)                 # the video in front stands still: then the music is meant
        except pc.Sent:
            raise
        except pc.Trouble:
            if d and not d.playing and skip(d, act):
                return
            raise
    play, fresh = act == "play", time.monotonic() - since < LONG
    if play and fresh and last[:2] == ("pause", WINDOWS):     # the music was stopped, not the video that happens to be in front
        try:
            if windows(act) or not d or d.playing:
                return                          # else the music goes on already, so it is not what he means
        except pc.Trouble:
            pass
    if play and fresh and last[0] == "partial" and not (d and d.playing) and foreground(d) == last[2] and playing(window):
        return                                  # already playing, as for a video in front
    if play and fresh and last[0] == "pause" and not (d and d.playing) and (last[2] or not d):       # not the one in front, when that stood still before
        were = stopped()
        if press(were, True):
            return
        if were and last[0] == "play":          # some of them go on: then no other one is started beside them
            last = "partial", last[1], foreground(d)
            raise pc.Trouble("one of the videos does not start, its button did nothing")
    if d and (d.playing != play and press([d], play) or play and d.playing):
        return
    why = None
    try:
        if windows(act) or play and not d:
            return
    except pc.Trouble as e:
        why = e
    d = deck(window)                            # the player was being drawn anew a moment ago. It is never pressed blindly, only while it says the other thing
    if d and d.playing != play and press([d], play):
        return
    on = [] if play else [x for x in others(window) if x.playing]        # also when Windows says that nothing plays: it does not know every video
    if on and press(on, False, True) or not on and (d.playing == play if d else not why):
        return
    if play and not fresh and not d and press(stopped(), True):       # from hours ago, but there is nothing else he can mean
        return
    raise why or pc.Trouble("the video does not start, its button did nothing" if play else "a video plays on, its button did nothing")


def playing(window):
    """Does it play, what was started or stopped last? None: that cannot be seen."""
    if last[1] and last[1] != WINDOWS:
        now = [d.playing for d, url in last[1] if where(d) == url and d.look()]
        return any(now) if now else None
    d = None if last[1] else deck(window)
    return d.playing if d else pc.playing().get("playing")


def ad(d):
    """The advert in front of the video: "Skip" when it can be skipped, True while it cannot, else nothing."""
    p = listen.Player(d.window)
    p.look()
    up, walk = p.button, page.client().RawViewWalker
    for _ in range(8):                          # an advert that cannot be skipped has no button of its own, but the player says so
        if p.ad or not up:
            break
        p.ad, up = "html5-video-player" in (kind := up.CurrentClassName or "") and "ad-showing" in kind, walk.GetParentElement(up)
    if not p.ad:
        return None
    a = page.client()
    found = d.window.doc.FindAll(4, a.CreatePropertyCondition(page.KIND, 50000))
    return next((e for e in (found.GetElement(i) for i in range(found.Length)) if AD_BUTTON.search(e.CurrentClassName or "")), True)


def ad_number(button):
    """Only a visible ad badge in this Skip's own player can identify the next advert."""
    try:
        a = page.client()
        walk, player = a.RawViewWalker, button
        for _ in range(12):
            player = walk.GetParentElement(player)
            if not player:
                return None
            classes = (player.CurrentClassName or "").split()
            if "html5-video-player" in classes:
                break
        else:
            return None
        if "ad-showing" not in classes or not (key := tuple(player.GetRuntimeId() or ())):
            return None
        want = a.CreateCacheRequest()
        for prop in (page.NAME, page.CLASS, page.OFF):
            want.AddProperty(prop)
        found = player.FindAllBuildCache(4, a.CreatePropertyCondition(page.KIND, 50020), want)
        numbers = set()
        for i in range(found.Length):
            text = found.GetElement(i)
            if text.CachedIsOffscreen or not (m := AD_POSITION.fullmatch(" ".join((text.CachedName or "").split()))):
                continue
            # The words can be a plain text node just inside the badge.
            if not AD_BADGE.search(text.CachedClassName or ""):
                parent = walk.GetParentElement(text)
                if not parent or not AD_BADGE.search(parent.CurrentClassName or ""):
                    continue
            n, total = map(int, m.groups())
            if n > total:
                return None
            numbers.add((key, total, n))
        return numbers.pop() if len(numbers) == 1 else None
    except (comtypes.COMError, AttributeError, ValueError):
        return None


def past(d, window, halted=bool):
    """Gets the advert out of the way: its Skip is pressed once there is one. Most have it after five seconds, and short ones are over by then. Gives whether there was an advert."""
    def target(w, live=False):
        hwnd = w.at["window_id"]
        tabs, url = (page.tabs(hwnd), page.address(hwnd)) if live else (w.tabs, w.url)
        return hwnd, next((t["id"] for t in tabs if t["selected"]), None), listen.video_id(url) or url
    was = target(d.window)
    def check(live=False):
        if not d or target(d.window, live) != was:
            raise pc.Trouble("I lost sight of the video while I waited for the ad")
        if halted():
            raise pc.Trouble("stopped")
    def button(e, expected=None):
        mark = e is not True and e and AD_BUTTON.search(e.CurrentClassName or "")
        key = mark and (tuple(e.GetRuntimeId() or ()), mark[0], e.CurrentName)
        if not key or not key[0] or expected and key != expected:
            raise pc.Trouble("the Skip button changed, so I did not press it")
        return key
    waiting = number = None
    there = pressed = False
    end = time.perf_counter() + 8
    latest = end + 8
    while skip_it := listen.steadily(lambda: ad(d)):
        there = True
        if halted():
            raise pc.Trouble("stopped")
        if time.perf_counter() > end:
            raise pc.Trouble("an ad is playing, and YouTube does not let me skip it yet")
        if skip_it is not True:                 # a missing button alone never starts a new advert
            try:
                key = button(skip_it)
                # The player may keep its Skip across ads. Only a consecutive
                # badge in the same series can rearm it, with or without a new ID.
                seen = ad_number(skip_it) if waiting is None or number else None
                if waiting is None:
                    number = seen
                elif key != waiting or (seen and seen != number):
                    if not (was[1] is not None and listen.video_id(d.window.url)
                            and key[1:] == waiting[1:] and number and seen == (*number[:2], number[2] + 1)):
                        raise pc.Trouble("the Skip button changed, so I did not press it")
                    check(live=True)
                    pressed, number = False, seen
                waiting = key
                if not pressed and skip_it.CurrentIsEnabled:     # during the countdown it can be present without an Invoke pattern
                    invoke = skip_it.GetCurrentPattern(10000).QueryInterface(page.U.IUIAutomationInvokePattern).Invoke
                    current = ad(d)
                    button(current, waiting)
                    check(live=True)
                    if number:
                        if ad_number(current) != number:
                            raise pc.Trouble("the Skip button changed, so I did not press it")
                        check(live=True)        # the selected tab can change during the badge read
                    button(current, waiting)
                    button(skip_it, waiting)
                    if current.CurrentIsEnabled and skip_it.CurrentIsEnabled:
                        if halted():
                            raise pc.Trouble("stopped")
                        if time.perf_counter() > end:
                            raise pc.Trouble("an ad is playing, and YouTube does not let me skip it yet")
                        invoke()
                        pressed, end = True, min(latest, time.perf_counter() + 8)
            except (comtypes.COMError, ValueError):
                raise pc.Trouble("the Skip button did not answer") from None
        time.sleep(.15)
        d = deck(window)
        check()
    check(live=True)                            # the tab can change during the very last look, too
    return there


def seek(window, by=None, to=None, listener=None, halted=bool):
    """Ahead or back by some seconds, or to a moment. The listening part does it, on the video's own line, and sees it arrive."""
    d = deck(window)
    if not d or not VIDEO.search(window.url or ""):
        raise pc.Trouble("I do not see a video to move here")
    if listener is None:
        raise pc.Trouble("moving a video needs the listening part, and that is switched off")
    past(d, window, halted)
    if halted():
        raise pc.Trouble("stopped")
    listener.serve(dict(act="jump", by=by) if by is not None else dict(act="jump", to=listen.clock(to)), window)
