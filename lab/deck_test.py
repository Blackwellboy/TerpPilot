"""Pause, play and next: which player they reach. First with stand-ins for the page and for Windows. Then, on a hidden desktop, on a page of its own in a Chrome of its own.

    python lab/deck_test.py plain
    python lab/aside.py lab/deck_test.py
"""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
import deck, listen, pc
good, log, real = [], [], (deck.deck, deck.others, deck.skip, pc.media, pc.playing, deck.where, deck.ad, listen.invoke)
settled, deck.settled = deck.settled, lambda d: None        # tried by itself below: it looks at the clock of a real page
SILENT = "Windows' media controls did not answer"


def check(name, ok, why=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else why, flush=True)


class Video:
    """A video of a page. works: its button does something."""
    def __init__(self, name, playing, works=True, there=True):
        self.name, self.playing, self.works, self.there, self.window = name, playing, works, there, type("Window", (), dict(url=f"https://{name}.example/"))()
    def look(self, fully=True): return self if self.there else None
    def press(self, play):
        log.append((self.name, "play" if play else "pause"))
        if self.works: self.playing = play
        return self.works


class Music:
    """What Windows knows: one player, or no answer at all."""
    def __init__(self, playing=None): self.playing = playing
    def media(self, act):
        if self.playing is None: raise pc.Trouble(SILENT)
        if act in ("play", "pause") and self.playing == (act == "play"): return dict(idle=True)
        log.append(("music", act))
        if act in ("play", "pause"): self.playing = act == "play"
    def now(self): return {} if self.playing is None else dict(title="Slow river", by="Mara", playing=self.playing)


def scene(front=None, far=(), music=None, skips=True):
    """The windows as they are now. What was done before stays known."""
    def skip(d, act):
        if skips: log.append((d.name, act))
        return skips
    deck.deck, deck.others, deck.skip, deck.where = lambda w: front, lambda w: iter(far), skip, lambda d: d.window.url
    m = Music(music); pc.media, pc.playing = m.media, m.now
    return m


def say(act):
    log.clear()
    try: deck.media(act, object()); return ""
    except pc.Trouble as e: return str(e)


def new(): deck.last = None, None, False


def adverts():
    """What is in front of the video, look after look: True: an advert that cannot be skipped yet, "skip": one with its button. When the button was pressed it is gone."""
    from types import SimpleNamespace as Fake
    tabs, address, client = deck.page.tabs, deck.page.address, deck.page.client
    listener = type("Listener", (), dict(serve=lambda s, step, w: log.append(tuple(sorted(step.items())))))()
    v = Video("video", True); v.window.url, v.window.tabs, was = "https://www.youtube.com/watch?v=abcDEF12_-9", [dict(id=1, selected=True)], deck.time
    v.window.at = dict(window_id=123)
    class Clock:                                # no waiting in a test
        now = 0.0
        def perf_counter(s): return s.now
        def sleep(s, t): s.now += t
        def __getattr__(s, n): return getattr(was, n)
    def numbered(state, *labels, player=7, hidden=False, kind="ytp-ad-simple-ad-badge", on_read=None):
        """Real badge reader, with only the Skip's own player and text nodes provided."""
        rows = [Fake(CachedName=name, CachedClassName=kind, CachedIsOffscreen=hidden) for name in labels]
        def find(scope, want, cache):
            assert scope == 4 and want == (deck.page.KIND, 50020)
            if on_read: on_read()
            return Fake(Length=len(rows), GetElement=rows.__getitem__)
        return state, Fake(CurrentClassName="html5-video-player ad-showing", GetRuntimeId=lambda: (123, player), FindAllBuildCache=find)
    def run(looks, do, then=(None,), change=None, during=None, after_second=(None,)):
        """looks: how often each is seen. then: what comes after a press"""
        log.clear(); scene(v); left = list(looks); deck.time = Clock()
        def control(n):
            e = Fake(CurrentClassName="ytp-skip-ad-button", CurrentName="Skip", CurrentIsEnabled=True, GetRuntimeId=lambda: (123, n))
            def press():
                log.append(("skip ad" if n == 1 else "skip second ad") if e.CurrentIsEnabled else "pressed while disabled")
                left[:] = then if len(log) == 1 else after_second if len(log) == 2 else [None]
            def pattern(_):
                if not e.CurrentIsEnabled:
                    raise ValueError("no Invoke while disabled")
                return Fake(QueryInterface=lambda _: Fake(Invoke=press))
            e.GetCurrentPattern = pattern
            return e
        button, second = control(1), control(2)
        deck.page.client = lambda: Fake(RawViewWalker=Fake(GetParentElement=lambda e: getattr(e, "parent", None)),
                                        CreateCacheRequest=lambda: Fake(AddProperty=lambda x: None), CreatePropertyCondition=lambda *args: args)
        deck.page.tabs = lambda _: v.window.tabs
        def current(_):
            if during: during(button)
            return v.window.url
        deck.page.address = current
        if change:
            def again(w):
                if len(left) == 1: change()
                return v
            deck.deck = again
        def advert(d):
            seen = left.pop(0) if len(left) > 1 else left[0] if left else None
            seen, player = seen if isinstance(seen, tuple) else (seen, None)
            if seen in ("skip", "disabled", "replacement", "second disabled"):
                e = second if seen in ("replacement", "second disabled") else button
                e.parent, e.CurrentIsEnabled = player, seen in ("skip", "replacement")
                return e
            return seen
        deck.ad = advert
        try: do(); return ""
        except pc.Trouble as e: return str(e)
        finally: deck.time = was
    skip = lambda **k: deck.media("next", object(), **k)
    try:
        check('"skip" with an advert that can be skipped: only that is pressed', not run(["skip"], lambda: skip(skips="any")) and log == ["skip ad"], log)
        check('"skip" three seconds too early: it waits, and the video stays', not run([True] * 20 + ["skip"], lambda: skip(skips="any")) and log == ["skip ad"], log)
        check("Skip is disabled during the countdown: wait for that button", not run(["disabled"] * 20 + ["skip"], lambda: skip(skips="any")) and log == ["skip ad"], log)
        check("disabled Skip does not restart the eight-second wait", "does not let me skip" in run(["disabled"] * 55 + ["skip"], lambda: skip(skips="any")) and not log, log)
        check("the same words on a replacement button do not count", "changed" in run(["disabled", "replacement"], lambda: skip(skips="ad")) and not log, log)
        check("a replacement while obtaining Invoke leaves the old button untouched", "changed" in run(["skip", "replacement"], lambda: skip(skips="ad")) and not log, log)
        check("Skip gets disabled again just before the press", not run(["skip", "disabled", "skip"], lambda: skip(skips="ad")) and log == ["skip ad"], log)
        check("Stop during the countdown leaves the video alone", run(["disabled"] * 10 + ["skip"], lambda: skip(skips="any", halted=lambda: deck.time.now > .3)) == "stopped" and not log, log)
        check("no Skip on a video that replaced the first during the countdown", "lost sight" in run(["disabled", "skip"], lambda: skip(skips="any"), change=lambda: setattr(v.window, "url", "https://www.youtube.com/watch?v=abcdefghijk")) and not log, log)
        v.window.url = "https://www.youtube.com/watch?v=abcDEF12_-9"
        first = numbered("disabled", "Ad 1 of 2 · 0:05")
        next_ad = numbered("replacement", "Ad 2 of 2")
        check("a second advert after the first: its Skip is pressed as well", not run([True] * 20 + [numbered("skip", "Ad 1 of 2")], lambda: skip(skips="any"), [True] * 35 + [next_ad]) and log == ["skip ad", "skip second ad"], log)
        check("the first disabled Skip expired: press only the second advert's new button", not run([first, True, numbered("second disabled", "Ad 2 of 2"), next_ad], lambda: skip(skips="ad")) and log == ["skip second ad"], log)
        ready, reused = numbered("skip", "Ad 1 of 2"), numbered("skip", "Ad 2 of 2")
        check("the first disabled Skip is reused by the next advert", not run([first, True, reused], lambda: skip(skips="ad")) and log == ["skip ad"], log)
        check("one button skips two numbered ads exactly once each", not run([ready], lambda: skip(skips="ad"),
              [ready, True, ready, numbered("disabled", "Ad 2 of 2"), reused], after_second=[True, reused, None]) and log == ["skip ad"] * 2, log)
        check("a gap and the same badge do not rearm Skip", not run([ready], lambda: skip(skips="ad"), [True, ready, None]) and log == ["skip ad"], log)
        check("same button, different player", "changed" in run([first, numbered("skip", "Ad 2 of 2", player=8)], lambda: skip(skips="ad")) and not log, log)
        check("a reused button cannot jump over an ad", "changed" in run([numbered("disabled", "Ad 1 of 3"), numbered("skip", "Ad 3 of 3")], lambda: skip(skips="ad")) and not log, log)
        check("the reused button loses its new badge during the live video check", "changed" in run([first, reused], lambda: skip(skips="ad"), during=lambda b: setattr(b, "parent", first[1])) and not log, log)
        switched = numbered("skip", "Ad 2 of 2", on_read=lambda: v.window.tabs[0].update(id=2))
        check("the tab changes while reading the final badge", "lost sight" in run([first, reused, switched], lambda: skip(skips="ad")) and not log, log)
        v.window.tabs[0].update(id=1)
        check("same button, same tab but different video", "lost sight" in run([first, reused], lambda: skip(skips="ad"), change=lambda: setattr(v.window, "url", "https://www.youtube.com/watch?v=abcdefghijk")) and not log, log)
        v.window.url = "https://www.youtube.com/watch?v=abcDEF12_-9"
        check("a brief gap cannot rearm an already pressed Skip", not run(["skip"], lambda: skip(skips="ad"), [True, "skip", None]) and log == ["skip ad"], log)
        check("the same ad after a gap still owns its disabled button", "changed" in run(["disabled", True, "replacement"], lambda: skip(skips="ad")) and not log, log)
        for bad in [numbered("replacement", "Ad 1 of 2"), numbered("replacement", "Ad 2 of 3"), numbered("replacement", "Ad 2 of 2", player=8),
                    numbered("replacement", "Ad 2 of 2", hidden=True), numbered("replacement", "Ad 2 of 2", kind="caption"),
                    numbered("replacement", "Ad 1 of 2", "Ad 2 of 2")]:
            check("a replacement needs one visible next number in the same player", "changed" in run([first, True, bad], lambda: skip(skips="ad")) and not log, log)
        check("the ad number changes while getting Invoke", "changed" in run([first, next_ad, numbered("replacement", "Ad 1 of 2")], lambda: skip(skips="ad")) and not log, log)
        check("a new disabled countdown does not extend the first wait", "does not let me skip" in run([first] * 45 + [numbered("second disabled", "Ad 2 of 2")] * 10 + [next_ad], lambda: skip(skips="ad")) and not log, log)
        # Three six-second countdowns cannot keep extending a single request.
        series = [[True] * 40 + [numbered(state, f"Ad {n} of 3")] for n, state in enumerate(("skip", "replacement", "skip"), 1)]
        check("even a verified series has a total deadline", "does not let me skip" in run(series[0], lambda: skip(skips="ad"), series[1], after_second=series[2]) and log == ["skip ad", "skip second ad"], log)
        check("even the right ad number cannot follow a tab switch", "lost sight" in run([first, True, next_ad], lambda: skip(skips="ad"), change=lambda: v.window.tabs[0].update(id=2)) and not log, log)
        v.window.tabs[0].update(id=1)
        check("the button stays there for a moment after the press: not pressed again", not run(["skip"], lambda: skip(skips="any"), ["skip"] * 4 + [None]) and log == ["skip ad"], log)
        check("a short advert that ends by itself: nothing is pressed", not run([True] * 20 + [None], lambda: skip(skips="any")) and not log, log)
        check('"skip" without an advert is the next video', not run([None], lambda: skip(skips="any")) and log == [("video", "next")], log)
        check('"skip the ad" without one never skips the video', "no ad" in run([None], lambda: skip(skips="ad")) and not log, log)
        check('"next video" during an advert is the next video', not run([True], skip) and log == [("video", "next")], log)
        check("one that cannot be skipped at all: it says so, and the video stays", "does not let me skip" in run([True], lambda: skip(skips="any")) and not log, log)
        check("moving the video waits for the advert first", not run([True] * 9 + ["skip"], lambda: deck.seek(v.window, by=30, listener=listener)) and log == ["skip ad", (("act", "jump"), ("by", 30))], log)
        halts = iter([False] * 5 + [True] * 99); check("a stop while it waits: the video is not moved any more", run([True] * 9 + ["skip"], lambda: deck.seek(v.window, by=30, listener=listener, halted=lambda: next(halts))) == "stopped" and not log, log)
        check("to a moment", not run([None], lambda: deck.seek(v.window, to=150, listener=listener)) and log == [(("act", "jump"), ("to", "2:30"))], log)
        check("Skip turns into Subscribe during the final check", run(["skip"], lambda: skip(skips="ad"), during=lambda b: setattr(b, "CurrentName", "Subscribe")) and not log, log)
        check("the button is no longer an ad control", run(["skip"], lambda: skip(skips="ad"), during=lambda b: setattr(b, "CurrentClassName", "ytp-next-button")) and not log, log)
        stopped = []
        check("Stop just before Skip", run(["skip"], lambda: skip(skips="ad", halted=lambda: bool(stopped)), during=stopped.append) == "stopped" and not log, log)
        check("another video during the last ad lookup: no jump", run([None], lambda: deck.seek(v.window, by=30, listener=listener), during=lambda _: setattr(v.window, "url", "https://www.youtube.com/watch?v=justChanged")) and not log, log)
        check("another tab with the same video while waiting for the ad: no jump there", run([True, None], lambda: deck.seek(v.window, by=30, listener=listener), change=lambda: v.window.tabs[0].update(id=2)) and not log, log)
        check("another video in the same tab: its ad is left alone", run([True, "skip"], lambda: skip(skips="ad"), change=lambda: setattr(v.window, "url", "https://www.youtube.com/watch?v=abcdefghijk")) and not log, log)
        v.window.url = "https://www.youtube.com/"; check("no video there: it says so", "do not see a video" in run([None], lambda: deck.seek(v.window, by=30, listener=listener)) and not log, log)
    finally:
        deck.ad, listen.invoke = real[6:]
        deck.page.tabs, deck.page.address, deck.page.client = tabs, address, client


def plain():
    new(); v = Video("video", True); scene(v)
    check("the video in front stops, although Windows does not answer", not say("pause") and log == [("video", "pause")], log)
    check("it goes on", not say("play") and log == [("video", "play")] and v.playing, log)
    check("play, while it plays: nothing is pressed", not say("play") and not log, log)
    new(); v = Video("video", False); m = scene(v, music=True)
    check("the video stands and music plays: the music stops", not say("pause") and log == [("music", "pause")], log)
    check("and the music goes on, not the video", not say("play") and log == [("music", "play")] and not v.playing, log)
    check("the next song is the music's", not say("next") and log == [("music", "next")], log)
    v.playing = True; check("with the video playing, next is the video's", not say("next") and log == [("video", "next")], log)
    new(); v = Video("video", True); scene(v, skips=False, music=True); check("a video that cannot skip leaves it to Windows", not say("next") and log == [("music", "next")], log)
    new(); scene(Video("video", False)); check("next with the video standing and Windows silent: the video's", not say("next") and log == [("video", "next")], log)
    new(); scene(); check("next with nothing there: it says so", say("next") == SILENT and not log, log)
    new(); far = Video("far", True); scene(None, [far]); check("another window in front: the video that plays elsewhere stops", not say("pause") and log == [("far", "pause")], log)
    check("and that one goes on", not say("play") and log == [("far", "play")] and far.playing, log)
    new(); far = Video("far", True); scene(Video("video", False), [far]); check("the video in front stands already, another one plays: that one stops", not say("pause") and log == [("far", "pause")], log)
    check("and play is for that one again, not for the one in front", not say("play") and log == [("far", "play")], log)
    new(); far, v = Video("far", True), Video("video", True); scene(v, [far]); say("pause"); scene(other := Video("other", False)); check("the one in front was stopped, and by now another one is in front: play is for that", not say("play") and log == [("other", "play")], log)
    new(); some = [Video("one", True), Video("two", True), Video("three", False)]; scene(None, some); check("two play: both stop, the third is left alone", not say("pause") and log == [("one", "pause"), ("two", "pause")], log)
    new(); one, two, v = Video("one", True), Video("two", True), Video("video", False); scene(v, [one, two]); say("pause"); one.works = False; why = say("play")
    check("two were stopped and one of them does not start: the other goes on, the one in front stays as it was, and he is told", "one of the videos does not start" in why and log == [("one", "play"), ("two", "play")] and two.playing and not v.playing, (why, log))
    check("play again after the partial start leaves the one in front alone", not say("play") and not log and not v.playing and two.playing, log)
    check("and pause is for the one that went on", not say("pause") and log == [("two", "pause")], log); two.works = False; check("that one does not start either: then it is the one in front", not say("play") and log[-1] == ("video", "play") and v.playing, log)
    new(); one, two = Video("one", True), Video("two", True); scene(None, [one, two], music=False); say("pause"); two.works = False; check("nor is music started for the one that does not start", "one of the videos" in say("play") and log == [("one", "play"), ("two", "play")], log)
    check("repeated play does not add music while the resumed video plays", not say("play") and not log and one.playing, log)
    one.playing = False
    check("the resumed one has stopped: play can start music again", not say("play") and log == [("music", "play")], log)
    new(); one, two, v = Video("one", True), Video("two", True), Video("video", False); scene(v, [one, two]); say("pause"); two.works = False; say("play")
    v.window.url = "https://other.example/"
    check("a different video is in front after the partial start: play is for that one", not say("play") and log == [("video", "play")], log)
    new(); far = Video("far", True); scene(None, [far]); say("pause"); far.there = False; check("its page is gone: play says that it cannot", say("play") == SILENT and not log, log)
    new(); far = Video("far", True); scene(None, [far]); say("pause"); far.window.url = "https://other.example/"; check("another page is open there by now: nothing is pressed on it", say("play") == SILENT and not log, log)
    new(); scene(Video("video", False)); check("it stands still already: no failure, nothing pressed", not say("pause") and not log, log)
    new(); scene(); check("nothing plays anywhere: it says so", say("pause") == SILENT and say("play") == SILENT, log)
    new(); scene(Video("video", True, works=False)); check("its button does nothing and Windows is silent: it says so", say("pause") == SILENT, log)
    new(); scene(Video("video", True, works=False), music=True); check("its button does nothing: Windows does it", not say("pause") and log[-1] == ("music", "pause"), log)
    new(); v = Video("video", True); scene(v, music=False); say("pause"); check('"pause" said twice, with music that stood before: nothing more is pressed', not say("pause") and not log, log)
    check("and play is for the video, not for that music", not say("play") and log == [("video", "play")], log)
    new(); far = Video("far", True); scene(None, [far], music=False); check("Windows knows only of music that stands, and a video plays elsewhere: that one stops", not say("pause") and log == [("far", "pause")], log)
    new(); scene(Video("video", True, works=False), music=False); check("its button does nothing, and Windows knows only of music that stands: it says so", "plays on" in say("pause"), log)
    new(); m = scene(Video("video", False), music=True)
    def unseen(act): log.append(("music", act)); raise pc.Sent("I pressed next, and the song did not change")
    pc.media = unseen; check("the player took next and nobody saw a new song: the video in front is not skipped as well", "did not change" in say("next") and log == [("music", "next")], log)
    def hours(n): deck.since -= 3600 * n
    new(); v = Video("video", False); scene(v, music=True); say("pause"); hours(5); check("the music was stopped hours ago: play is for the video in front", not say("play") and log == [("video", "play")], log)
    new(); far, v = Video("far", True), Video("video", False); scene(v, [far]); say("pause"); hours(5); check("the same for a video in another window", not say("play") and log == [("video", "play")], log)
    new(); far = Video("far", True); scene(None, [far], music=False); say("pause"); hours(5); check("no video in front: then Windows is asked first", not say("play") and log == [("music", "play")], log)
    new(); far = Video("far", True); scene(None, [far]); say("pause"); hours(5); check("and with nothing else there, that old video still is what he can mean", not say("play") and log == [("far", "play")], log)
    new(); v = Video("video", False); m = scene(v, music=True); say("pause"); m.playing = True; check("the music goes on already by his own hand: play is for the video in front", not say("play") and log == [("video", "play")], log)
    new(); v = Video("video", False, works=False); scene(v, music=True); check("the button of the video does nothing, and music plays: play does not say that it worked", "did nothing" in say("play") and ("music", "play") not in log, log)
    for title, yes in (("One - YouTube", 1), ("One - YouTube - Google Chrome", 1), ("One - YouTube and 3 more pages - Personal - Microsoft Edge", 1), ("One - YouTube und 1 weitere Seite - Microsoft Edge", 1), ("One - YouTube Music - Google Chrome", 0), ("How YouTube works - Blog", 0)):
        check(f"{title}: {'a video' if yes else 'no video'}", bool(deck.TITLE.search(title)) == bool(yes))
    # what "undo that" asks first: is it still as it was left
    new(); v = Video("video", True); m = scene(v, music=True); say("pause"); check("undo looks at the video it stopped, not at the music", deck.playing(object()) is False)
    v.playing = True; check("he let it go on himself: undo sees that", deck.playing(object()) is True)
    new(); v = Video("video", False); m = scene(v, music=True); say("pause"); say("play"); check("after the music went on, undo looks at the music", deck.playing(object()) is True)
    new(); scene(); check("nothing can be seen", deck.playing(object()) is None)


def begun():
    """A video that has only just begun starts by itself once more after it was stopped."""
    class Starts(Video):
        def __init__(self, at): super().__init__("video", False); self.at, self.end = at, deck.time.perf_counter() + .3
        def look(self, fully=True):
            if self.end and deck.time.perf_counter() > self.end: self.playing, self.end = True, None
            return self
    kept = listen.Player
    try:
        for at, again in ((2, True), (None, True), (60, False)):
            v = Starts(at); log.clear(); listen.Player = lambda w: type("Clock", (), dict(look=lambda s: at is not None and type("At", (), dict(at=at))()))(); t = deck.time.perf_counter(); settled(v); took = deck.time.perf_counter() - t
            check(f"stopped at {'an unknown moment' if at is None else f'{at} seconds'}: {'it is stopped again when it starts once more' if again else 'nobody waits'}", log == ([("video", "pause")] if again else []) and not v.playing and (took > 1 if again else took < .2), (log, took))
    finally: listen.Player = kept


def pressed_once():
    """A slow PC: the button says only after a while what it did. A second press would undo the first."""
    import page
    kept, clock = (listen.invoke, listen.time, page.client), listen.time
    class Clock:
        now = 0.0
        def perf_counter(s): return s.now
        def sleep(s, t): s.now += t
        def __getattr__(s, n): return getattr(clock, n)
    class Slow(listen.Player):
        """late: how long it takes to say so. deaf: how many presses are lost. drawn: when the page makes a new button of it."""
        def __init__(self, late, deaf=0, drawn=None): super().__init__(None); self.late, self.deaf, self.drawn, self.on, self.due, self.hits = late, deaf, drawn, True, [], 0
        def look(self, fully=True):
            while self.due and self.due[0] <= listen.time.now: self.due.pop(0); self.on = not self.on
            self.button = "new" if self.drawn is not None and listen.time.now > self.drawn else "old"; self.playing = self.on; return self
    def hit(b):
        v.hits += 1
        if v.deaf: v.deaf -= 1
        else: v.due.append(listen.time.now + v.late)
        return True
    try:
        listen.invoke = hit; page.client = lambda: type("Client", (), dict(CompareElements=lambda s, a, b: a == b))()
        for name, v, hits in (("at once", Slow(.05), 1), ("after 1.4 seconds", Slow(1.4), 1), ("after 2 seconds", Slow(2), 1), ("the first press is lost", Slow(.1, 1), 2), ("the page made a new button of it, and the press is lost", Slow(.1, 1, .3), 2)):
            listen.time = Clock(); done = v.press(False); took = listen.time.now; listen.time.now += 9; v.look()
            check(f"stopped, and it says so {name}: pressed {hits} time{'s' * (hits > 1)}, and it stands", done and v.hits == hits and not v.playing and (v.drawn is None or took < 1.5), (done, v.hits, v.playing, took))
    finally: listen.invoke, listen.time, page.client = kept


def next_seen():
    """The next video has come when the page has another title, or the address names another video. What is only a new number of messages is none."""
    kept = listen.invoke, deck.native.title, deck.where, deck.time; clock = deck.time
    class Clock:
        now = 0.0
        def perf_counter(s): return s.now
        def sleep(s, t): s.now += t
        def __getattr__(s, n): return getattr(clock, n)
    d = type("Seen", (), dict(skips=dict(next="its button"), window=type("Window", (), dict(at=dict(window_id=7), url=""))()))(); hits = []
    listen.invoke = lambda b: hits.append(b) or True
    first = ["https://www.youtube.com/watch?v=one"]
    def come(titles, urls=first):
        hits.clear(); deck.time = t = Clock(); at = lambda rows: rows[min(int(t.now), len(rows) - 1)]
        deck.native.title, deck.where = lambda h: at(titles), lambda d: at(urls)
        try: return real[2](d, "next")
        except pc.Trouble as e: return e
    try:
        check("the next video comes", come(["One - YouTube"] + ["Two - YouTube"]) is True and len(hits) == 1)
        check("it takes six seconds to load: still seen", come(["One - YouTube"] * 6 + ["Two - YouTube"]) is True and len(hits) == 1)
        check("its title is not there yet, its address is", come(["One - YouTube"], first + ["https://www.youtube.com/watch?v=two"]) is True)
        check("only the number of messages in the title changes: that is no next video, and it is not pressed again", isinstance(come(["One - YouTube", "(1) One - YouTube", "(2) One - YouTube"]), pc.Sent) and len(hits) == 1)
        check("the same video with another ending to its address is no next one", isinstance(come(["One - YouTube"], first + ["", "https://www.youtube.com/watch?v=one&t=3s"]), pc.Sent))
    finally: listen.invoke, deck.native.title, deck.where, deck.time = kept


def moved():
    """"Ahead 30 seconds" finds the line under the video in any language, and a playlist stays when the address has to do it."""
    import page
    of = __import__("types").SimpleNamespace
    value = of(CurrentValue=61.0); value.QueryInterface = lambda i: value
    slider = lambda name, kind: of(CurrentName=name, CurrentClassName=kind, GetCurrentPattern=lambda n: value)
    def page_with(*rows): return of(doc=of(FindAll=lambda n, c: of(Length=len(rows), GetElement=lambda i: rows[i])))
    kept, page.client, listen.U = (page.client, listen.U), lambda: of(CreatePropertyCondition=lambda *a: None), of(IUIAutomationRangeValuePattern=None); L = listen.Listen.__new__(listen.Listen)
    volume = slider("Lautst\u00e4rke", "ytp-volume-panel")
    try:
        for name, w, wanted in (("English", page_with(volume, line := slider("Seek slider", "ytp-progress-bar")), line), ("German", page_with(volume, line := slider("Schieberegler f\u00fcr die Wiedergabe", "ytp-progress-bar")), line), ("a page without one", page_with(volume), None)):
            hit = L.bar(w); check(f"the line under the video: {name}", (hit[0] if hit else None) is wanted)
        went = []; w = of(url="https://www.youtube.com/watch?v=abcDEF12_-9&list=PLx_1-2&index=4&t=5s", hover=lambda *a: None, visit=went.append)
        L.bar, L.arrived = lambda w: None, lambda *a: True; L.seek(w, 90); check("by its address: the playlist stays", went == ["https://www.youtube.com/watch?v=abcDEF12_-9&list=PLx_1-2&index=4&t=90s"], went)
        went.clear(); w.url = "https://www.youtube.com/watch?v=abcDEF12_-9"; L.seek(w, 90); check("and without one nothing is added", went == ["https://www.youtube.com/watch?v=abcDEF12_-9&t=90s"], went)
    finally: page.client, listen.U = kept


def gives_way():
    """He asks for another video that is open in another tab. Two at once are none: the one he came from is paused, but only when the new one is seen to play."""
    import comtypes, time
    pressed, at, kept = [], [1], (deck.place, deck.deck, listen.invoke, deck.native.title)
    class Button:
        def __init__(self, name, gone=False): self.name, self.gone = name, gone
        @property
        def CurrentName(self):
            if self.gone: raise comtypes.COMError(-2147220991, "gone", None)
            return self.name
    class Seen(deck.Deck):
        def look(self, fully=True): self.button, self.frame = tabs[at[0]], None; self.playing = bool(self.button) and self.runs(self.button.name); return self if self.button else None
    window = type("Window", (), dict(at=dict(window_id=7), url="", steady=lambda s: s, sounding=lambda s: True))()
    real_deck, deck.Deck = deck.Deck, Seen
    deck.place, deck.deck, deck.native.title = lambda w: (7, at[0]), lambda w: Seen(w).look(), lambda h: "One - YouTube"
    listen.invoke = lambda b: pressed.append(b) or setattr(b, "name", "Play (k)" if b.name.startswith("Pause") else "Pause (k)") or True
    try:
        for name, old, new, do, wanted in (("another video is started in another tab: the first one is paused, once", "Pause (k)", "Pause (k)", "begun", 1), ("he only looks at another tab: it goes on", "Pause (k)", "Pause (k)", "", 0),
                                           ("the new one does not start: it goes on", "Pause (k)", "Play (k)", "begun", 0), ("he said stop: nothing is pressed any more", "Pause (k)", "Pause (k)", "stop", 0), ("he says stop while the new one is still loading: nothing is pressed any more", "Pause (k)", "later", "stop later", 0),
                                           ("then back to where he was, and the new one plays there: the first one is paused", "Pause (k)", "Pause (k)", "back", 1), ("back again, and the new one never started: the first one goes on", "Pause (k)", "Play (k)", "back", 0),
                                           ("he went to another tab himself: nobody knows whether the new one plays, so the first one goes on", "Pause (k)", "Pause (k)", "away", 0),
                                           ("the first one stood still: nothing is pressed", "Play (k)", "Pause (k)", "begun", 0), ("its button is gone: the new video is not paused in its place", "gone", "Pause (k)", "begun", 0)):
            tabs = {1: Button("Pause (k)" if old == "gone" else old), 2: Button("Play (k)" if new == "later" else new), 3: None}; at[0] = 1; pressed.clear(); deck.leave(window); at[0] = 2; tabs[1].gone = old == "gone"
            if do: deck.begun(window)
            if do == "back": deck.leave(window); at[0] = 1
            if do == "away": at[0] = 3
            begun_at, said = time.perf_counter(), do == "stop"
            def halted():
                if do == "stop later" and time.perf_counter() - begun_at > .3: tabs[2].name = "Pause (k)"; return True
                return said
            deck.alone(halted); check(name, pressed == [tabs[1]] * wanted and not deck.left and deck.over == [None, []], [b is tabs[1] for b in pressed])
        tabs = {1: Button("Pause (k)")}; at[0] = 1; pressed.clear(); deck.leave(window); deck.begun(window); deck.alone(); check("the same tab: it is not paused by itself", not pressed)
    finally: deck.place, deck.deck, listen.invoke, deck.native.title = kept; deck.Deck = real_deck


PAGE = """<!doctype html><meta charset=utf-8><title>One - YouTube</title><input aria-label=Search><div id=p class="html5-video-player playing-mode"></div><p>text</p>
<script>const $=i=>document.getElementById(i);let n=1,plays=true,ads=false;window.S={log:[],keys:0};
function draw(){$('p').innerHTML='<button id=play class="ytp-play-button ytp-button"></button>'+(location.search.includes('list')?'<a href="#n" id=next class="ytp-next-button ytp-button" aria-label="Next (SHIFT+n)">n</a>':'');name()}
function name(){$('play').setAttribute('aria-label',(plays?'Pause':'Play')+' (k)');$('p').className='html5-video-player '+(plays?'playing-mode':'paused-mode')+(ads?' ad-showing':'')}
function on(){n++;S.log.push('next');$('p').innerHTML='';setTimeout(()=>{document.title=['','One','Two','Three','Four','Five'][n]+' - YouTube';plays=true;draw()},400)}
S.plays=()=>plays;S.ads=()=>ads;S.advert=ms=>{ads=true;name();setTimeout(()=>{$('p').insertAdjacentHTML('beforeend','<button id=skip class="ytp-skip-ad-button">Skip</button>');$('skip').onclick=e=>{e.stopPropagation();S.log.push('skip');ads=false;$('skip').remove();name()}},ms)};S.set=x=>{plays=x;name()};S.away=ms=>{$('p').innerHTML='';setTimeout(draw,ms)};draw();
document.onclick=e=>{const b=e.target.closest('#play,#next');if(!b)return;e.preventDefault();if(b.id=='next')return on();plays=!plays;S.log.push(plays?'play':'pause');name()};
document.onkeydown=e=>{if(e.target.tagName!='INPUT'&&e.shiftKey&&e.key.toLowerCase()=='n')on();else if(e.target.tagName=='INPUT')S.keys++}</script>"""


def on_a_page():
    import http.server, shutil, threading, time
    import guide_test as gt, lab_chrome as lc, page
    from hands import Hands
    deck.deck, deck.others, deck.skip, _, pc.playing, deck.where, deck.ad, listen.invoke = real; new(); deck.TEST = False           # below it only gets this test's own window
    def silent(act): raise pc.Trouble(SILENT)
    pc.media = silent
    class Web(http.server.BaseHTTPRequestHandler):
        def do_GET(s):
            body = PAGE.encode(); s.send_response(200); s.send_header("Content-Type", "text/html"); s.send_header("Content-Length", str(len(body))); s.end_headers(); s.wfile.write(body)
        def log_message(s, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=server.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{server.server_port}"
    deck.VIDEO = __import__("re").compile(r"127\.0\.0\.1:\d+/watch"); hands = Hands("decklab"); web = gt.Web(hands, base + "/watch?v=one"); js = web.js
    def do(act, w):
        t = time.perf_counter()
        try: deck.media(act, w); why = ""
        except pc.Trouble as e: why = str(e)
        return why, f"{1000 * (time.perf_counter() - t):.0f} ms {why} {js('S.log')}"
    try:
        w = page.Page(hands, web.pid, web.hwnd, None, None); d = deck.deck(w); check("it sees the video and that it plays", d and d.playing)
        whole, start = page.labels(web.hwnd), time.perf_counter(); inside = page.labels(web.hwnd, inside=True); took = 1000 * (time.perf_counter() - start); frame = [x for x in whole if x not in inside]
        check("names for ears that are not on this PC: those of the page, and none of its tabs or of the browser around it", "text" in inside and any("One - YouTube" in x for x in frame) and not any("One - YouTube" in x for x in inside) and len(frame) > 5, f"{took:.0f} ms {inside} not {frame}")
        others = deck.others; deck.others = lambda w: (x for x in others(w) if x.window.at["window_id"] == web.hwnd)
        for act, plays in (("pause", False), ("play", True)) * 3:
            why, note = do(act, w); check(f"{act}: the page did it", not why and js("S.plays()") is plays, note)
        js("S.away(500)"); why, note = do("pause", w); check("while the player is drawn anew, it waits for it", not why and js("S.plays()") is False, note)
        js("S.set(true);document.querySelector('input').focus()"); why, note = do("next", w); check("next by its key, with the cursor in the search box: no letter lands there", not why and js("document.title") == "Two - YouTube" and not js("S.keys"), note)
        web.go(base + "/watch?v=one&list=1", 1); why, note = do("next", w); check("next by its link, once", not why and js("document.title") == "Two - YouTube" and js("S.log.filter(x=>x=='next').length") == 1, note)
        web.go(base + "/watch?v=one", 1); w.read(); js("S.advert(2500)"); t = time.perf_counter(); seen = deck.ad(deck.deck(w)); deck.media("next", w, "any"); check("an advert is seen, its Skip is waited for and pressed, and the video stays", seen is True and js("S.log.join()") == "skip" and js("S.ads()") is False and js("document.title") == "One - YouTube", (seen, js("S.log"), f"{time.perf_counter() - t:.1f} s"))
        deck.others = lambda w: iter(others(w)) if w else (x for x in others(w) if x.window.at["window_id"] == web.hwnd)
        class Private:
            def all(s): return ["a site"]
            def shut(s, hwnd, url=None): return "a site" if url else None
        names, page.privacy.names = page.privacy.names, Private(); new(); why, note = do("pause", None); check("a page that is private, which only its address says: not touched", why == SILENT and js("S.plays()") is True, note)
        page.privacy.names = names
        new(); why, note = do("pause", None); check("another window in front: found and stopped", not why and js("S.plays()") is False, note)
        why, note = do("play", None); check("and it goes on", not why and js("S.plays()") is True, note)
        # the video he asks for is open in another tab of the same window, and stands still there
        import re; from desktop import Desktop
        web.go(base + "/watch?v=one", 1); other = lc.tab(base + "/watch?v=two"); time.sleep(1.5); two = lc.Tab(next(t for t in lc.pages() if t["id"] == other)["webSocketDebuggerUrl"]); two.js("S.set(false);document.title='Two - YouTube'"); time.sleep(.5)
        of, page.OF_YOUTUBE = page.OF_YOUTUBE, re.compile(r"(?:https?://)?127\.0\.0\.1:\d+/")
        desk = Desktop(hands, only={web.pid}); desk.watching = False; desk.front_of = desk.at
        def over_to(label, play):
            w = desk.at(desk.windows()[0]); w.read(); t = next(t for t in page.tabs(web.hwnd) if label in t["label"]); w = desk.tab(None, t["id"], w)
            if play: w.press(next(r for r in w.body if r["role"] == "Button" and r["label"].startswith("Play")))
            deck.alone(); time.sleep(1.2); return f"{js('S.plays()')} {js('S.log')} | {two.js('S.plays()')} {two.js('S.log')}"
        js("S.log.length=0"); note = over_to("Two", False); check("only over to the other tab: the video goes on", js("S.plays()") is True and two.js("S.plays()") is False, note)
        over_to("One", False); note = over_to("Two", True); check("over to the other tab and play it: the first video is paused there, once", js("S.plays()") is False and js("S.log").count("pause") == 1 and two.js("S.plays()") is True, note)
        page.OF_YOUTUBE = of; two.close()
    except Exception:
        import traceback; traceback.print_exc(); check("ran to the end", False)
    finally:
        lc.stop(); hands.close(); server.shutdown(); time.sleep(1); shutil.rmtree(lc.HOME, ignore_errors=True)


plain(); adverts(); begun(); pressed_once(); next_seen(); moved(); gives_way()
if "plain" not in sys.argv and os.environ.get("TERPPILOT_LAB"): on_a_page()
elif "plain" not in sys.argv: print("The rest needs: python lab/aside.py lab/deck_test.py")
print(f"{sum(good)} of {len(good)}" + ("" if all(good) else ", NOT GOOD")); sys.stdout.flush(); os._exit(not all(good))
