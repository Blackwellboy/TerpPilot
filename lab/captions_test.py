"""Live captions. Never his microphone, his windows or what he plays, and nothing anybody can hear: computer-made speech goes in as a file.

    python lab/captions_test.py               what he may say, the lines, the file, and the way through the real app. No sound, no model
    python lab/captions_test.py say           the real speech models on computer-made English, Spanish and Italian, as fast as it is spoken: how many words are right, how late they come,
                                              whether a line that is showing ever changes, and what it costs his own words
    TERPPILOT_LAB=captions python lab/aside.py lab/captions_test.py look       the lines in the real windows, on the hidden desktop: over the bar and the taskbar, and clicks go through
"""
import collections, difflib, json, os, re, subprocess, sys, tempfile, threading, time, types, wave
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import captions, ears, listen, parts, pc, reflex
captions.native.titles = lambda: []            # not a look at his windows
Fake, P, RATE = types.SimpleNamespace, time.perf_counter, 16000
OUT = Path(os.environ.get("TERPPILOT_OUT") or tempfile.mkdtemp(prefix="captions-")) / "captions-test"; OUT.mkdir(parents=True, exist_ok=True); failed = []


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)
def until(test, wait=5):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r
def catch(do, *a):
    try: do(*a)
    except pc.Trouble as e: return str(e)
def over(): print("FAILED: " + ", ".join(failed) if failed else "captions: all good", flush=True); os._exit(bool(failed))


class Host:
    """What an add-on gets, with nothing behind it. Two screens."""
    def __init__(s, model=None, on=True):
        s.data = Path(tempfile.mkdtemp(dir=OUT)); s.sent, s.asked, s.yes, s.live, s.notes = [], [], True, False, []
        (s.data / "settings.json").write_text(json.dumps(dict(listen=on)))
        s.s = Fake(active=None, speakers=Fake(sounding=-1e9), ears=Fake(model=model, talking=False, failed=None))
        s.listen = L = listen.Listen.__new__(listen.Listen); L.host, L.ring, L.failed, L.also = s, listen.Ring(), None, False
        s.addons = dict(listen=L); s.c = s.addons["captions"] = captions.Captions(s)
    answers = True          # the drawing window, which says that it has the words
    def push(s, **m): s.sent.append((P(), m)); m["t"] == "captions" and m["lines"] and s.answers and s.c.clicked(dict(t="captions shown"))
    def log(s, kind, **f): s.notes.append(f)
    def shell(s, do, **f): s.sent.append((P(), dict(t="shell", do=do, **f)))
    def busy(s): return False
    def approve(s, *a): s.asked.append(a); return s.yes
    def screens(s): return [dict(x=0, y=0, w=1920, h=1080, main=True), dict(x=-1600, y=0, w=1600, h=900, main=False)]
    lines = property(lambda s: next(([x for x, _ in m["lines"]] for _, m in reversed(s.sent) if m["t"] == "captions"), []))


class Speaks:
    """A speech model that knows what is said: one word for every 0.4 s of sound. It is unsure of the last one, as the real ones are."""
    many = False
    def __init__(s, words="one two three four five six seven eight nine ten eleven twelve".split()): s.words = words
    def transcribe(s, x, task="transcribe", language=None, prefix=None, **_):
        n = max(1, round(len(x) / RATE / .4)); w = s.words[:n]; w = w[:-1] + [w[-1][:2]] if n < len(s.words) else w
        return [Fake(text=" ".join(w), no_speech_prob=0, avg_logprob=0, compression_ratio=1)], None


def placement(c):
    """Work on the main screen, VLC on the left. Only an actual video or call in front should win."""
    from unittest.mock import patch

    def bounds(h, box):
        box._obj.left, box._obj.top, box._obj.right, box._obj.bottom = (-1500, 50, -100, 800) if h.value == 22 else (100, 50, 1500, 800)
        return True

    front = Fake(title="Engineering", at=dict(window_id=33))
    windows = Fake(IsWindow=lambda h: True, IsIconic=lambda h: False, GetWindowRect=bounds)
    def titles():
        return [(33, 1, front.title), (44, 3, "https://meet.google.com/abc - Browser"), (22, 2, "Movie - VLC")]

    with patch.object(captions, "u", windows), patch.object(captions.native, "titles", titles):
        for url in ("https://example.org/teams/engineering", "https://example.org/watch?next=https://meet.google.com/abc",
                    "https://example.org/?file=movie.mp4", "https://example.org/movie.mp4/notes#zoom",
                    "https://meet.google.com@example.org/", "https://guest:@teams.microsoft.com/", "https://@teams.microsoft.com/",
                    "https://teams.microsoft.com.example.org/", "https://not-youtube.com/", "https://zoom.example.org/",
                    "https://teams.microsoft.com:bad/", "https://[invalid/teams"):
            front.url = url
            c.window = c.film(front)
            check(f"VLC stays on the left with {url} in front", c.follow() and (c.window, c.screen) == (22, 1), (c.window, c.screen))
        front.title = "https://example.org/youtube - Browser"
        front.url = "https://example.org/youtube"
        check("a URL repeated in the window title is still just a URL", c.film(front) == 22)
        front.title = "Language class"
        for url in ("https://teams.microsoft.com/l/meetup-join", "https://teams.live.com/", "https://teams.cloud.microsoft/",
                    "https://us02web.zoom.us/j/1", "https://MUSIC.YouTube.COM:443/watch", "https://player.vimeo.com/video/1",
                    "https://media.example.org/lesson.MP4?part=2", "file:///C:/Videos/lesson.webm"):
            front.url = url
            c.window = c.film(front)
            check(f"the foreground player or call wins at {url}", c.follow() and (c.window, c.screen) == (33, 0), (c.window, c.screen))
        front.url = ""
        for title in ("Language class - Microsoft Teams", "Zoom Meeting", "Lesson.mkv - Player", "Movie - Jellyfin",
                      "https://meet.google.com/abc - Browser", "https://player.vimeo.com/video/7 - Browser"):
            front.title = title
            check(f"the foreground title alone can identify {title}", c.shows(front) and c.film(front) == 33)


def says():
    h = Host(); c = h.c; film, plain = Fake(title="Big Buck Bunny - YouTube", at=dict(window_id=0)), Fake(title="Budget - Excel", at=dict(window_id=0))
    q = lambda text, w=film: c.quick(reflex.plain(text), w)
    on = lambda more=False, **k: dict(act="on", do="captions", **k, **(dict(more=True) if more else {}))
    for text, want in {"Put captions on this video.": on(True), "Translate this stream into English while it plays.": on(to="en"), "can you put subtitles on this please": on(True), "turn on live captions": on(True), "captions on": on(True), "show me captions in English": on(to="en"),
                       "caption this video": on(True), "translate this video": on(True, to="en"), "translate this video from Spanish to English": on(to="en", **{"from": "es"}), "live captions for this call": on(True), "translate this Spanish stream into English": on(to="en", **{"from": "es"}), "put captions on this French video": on(True, **{"from": "fr"}), "translate this new video into English": on(to="en"), "no captions": None, "captions": None, "translate what they're saying": None, "put captions on this video on my left screen": on(True, screen="my left screen")}.items():
        check(f"{text!r}", q(text) == want, q(text))
    for text in ("put captions on this video", "translate this", "translate this page into English", "translate this into German", "make a video with subtitles", "put captions on the last recording", "bigger", "stop", "higher", "make it bigger", "save this", "show me the original"):
        check(f"not ours without a video: {text!r}", q(text, plain) is None, q(text, plain))
    check("nor is a page, with a video beside it", not q("translate this") and not q("translate this page into English"))
    # a clip he just made, and music plays meanwhile: his words are about the clip, unless a video is in front
    h.addons["media"] = Fake(quick=lambda text, w: dict(do="media")); h.s.speakers.sounding = P(); check("music plays: captions go on the clip he just made", not q("add subtitles to it", plain)); check("and with a video in front, on that", q("put captions on this video")); del h.addons["media"]; check("something plays in a window without a known name", q("put captions on this video", plain)); h.s.speakers.sounding = -1e9
    (h.data / "settings.json").write_text('{"listen": false}'); check("the switch is off: \"turn on the captions\" is about the site's own", not q("turn on the captions") and q("put captions on this video") and q("turn on live captions")); (h.data / "settings.json").write_text('{"listen": true}')
    c.on, c.to, c.asked = True, "en", time.monotonic()
    for text in ("down", "up", "both", "original", "no captions", "scroll down"): check(f"on, and still not ours: {text!r}", not q(text), q(text))
    for text, act in {"Stop the captions.": "off", "turn the captions off": "off", "get rid of the subtitles": "off", "stop": "off", "stop translating": "off", "bigger": "bigger", "make them a bit bigger": "bigger", "captions smaller": "smaller", "higher": "higher", "move the captions up a bit": "higher", "a little lower": "lower",
                      "put them at the top": "top", "show me the original as well": "both", "show both languages": "both", "only the translation": "single", "hide the original": "single", "save these captions": "save", "move them to my left screen": "place"}.items():
        check(f"while they are on: {text!r}", (q(text) or {}).get("act") == act, q(text))
    captions.native.titles = lambda: [(11, 1, "Budget - Excel"), (22, 2, "Tears of Steel - YouTube - Google Chrome")]; check("at work in one window, the video in another: they follow the video", c.film(Fake(title="Budget - Excel", at=dict(window_id=11))) == 22 and c.film(Fake(title="Sintel - Twitch", at=dict(window_id=33))) == 33); captions.native.titles = lambda: []
    captions.native.titles = lambda: [(22, 2, "Movie - VLC")]
    meeting = Fake(title="Language class", url="https://meet.google.com/", at=dict(window_id=33))
    check("the meeting in front, known by its address, before a player on another screen", c.film(meeting) == 33, c.film(meeting)); captions.native.titles = lambda: []
    placement(c)
    c.asked -= 100; check("a minute later a bare word is about something else", not q("bigger") and not q("higher") and not q("show both") and q("make the captions bigger") and q("show me the original as well"))
    c.on = False


def lines():
    S = captions.Stream; talk, calm = np.full(512, .3, np.float32), np.zeros(512, np.float32); loud = lambda f: float(abs(f).max() > .1)
    m = Speaks(); st, out = S(lambda x, before: m.transcribe(x)[0][0].text, loud), []
    for i in range(150):
        st.feed(talk)
        if st.due(): out += st.look()
    check("words come out once two looks agree, each once", out == m.words[:len(out)] and len(out) >= 9, out)
    for _ in range(14): st.feed(calm)
    out += st.look(); check("a pause brings the rest", out == m.words, out); check("and then nothing waits", not st.due() and not st.sound)
    check("it changed its mind: what is out stays, what is new follows", captions.left("the cat sat".split(), "the cats sat on it".split()) == ["on", "it"])
    st = S(lambda x, b: "x", loud); [st.feed(talk) for _ in range(round(captions.LONGEST * RATE / 512) + 2)]; st.look(); check("somebody who never pauses is cut before it is too long", st.long() < 4, st.long())
    seen = []; st = S(lambda x, b: seen.append((len(x) / RATE, b)) or (b + " new words").strip(), loud, whole=True)
    for _ in range(2): [st.feed(talk) for _ in range(40)]; [st.feed(calm) for _ in range(14)]; r = st.look()
    check("a translation has the sentence before it, and gives only the new one", r == ["new", "words"] and seen[1][1] == "new words" and seen[1][0] > 1.9 * seen[0][0] * .9, (r, seen))
    b, was, bad, tops, now = captions.Board(), [], 0, 0, 0.0; words_ = [f"word{i}" for i in range(120)]
    while (words_ or b.queue) and now < 200:
        if words_ and not round(now * 10) % 3: b.put(words_[:1], now, now); words_ = words_[1:]
        b.tick(now); new = list(b.lines); tops = max(tops, len(new))
        bad += not (new == was or [x[:len(y)] for x, y in zip(new, was)] == was or len(was) == 2 and new[0] == was[1]); was = new; now += .1
    check("a line that shows is only added to or moves up", not bad and tops == 2, bad); check("no line is wider than it may be", all(len(x) <= captions.WIDE for _, x in b.kept)); check("all words are there", " ".join(x for _, x in b.kept).split() == [f"word{i}" for i in range(120)])
    b.tick(now + 60); check("after a while of quiet they go", b.lines == [])
    b = captions.Board(wide=5); b.put(["first", "next"], 1, 1); b.tick(1); b.rows = 1; b.put(["third", "last"], 2, 2); b.tick(2)
    check("show both languages: one line each, with time to read each one", b.lines == ["third"] and len(b.queue) == 1, b.lines)
    b.rows = 2; b.tick(3); check("only the translation again: just the last two lines", b.lines == ["third", "last"] and len(b.kept) == 4, b.lines)
    for rows in (1, 2):
        b = captions.Board(rows=rows, wide=9)
        b.put(["one"], 1, 1); b.tick(1)
        b.put(["two", "three"] + (["another"] if rows == 2 else []), 2, 2); b.tick(2)
        check(f"a late word gets reading time with {rows} lines", b.lines[0] == "one two" and len(b.queue) == 1, b.lines)
        b.tick(2.5)
        check("the waiting text follows once", not b.queue and b.lines[0] == "three" and b.kept[0] == [1, "one two"], b.kept)
    b = captions.Board(); b.put(("so " * 200).split(), 0, 0); t = 0
    while b.queue: t += .05; b.tick(t)
    check("however much comes at once, it can be read", 15 < t < 30, f"600 letters in {t:.0f} s"); check("Japanese is cut without spaces", captions.split("今日は、いい天気です。") == list("今日") + ["は、"] + list("いい天気で") + ["す。"])
    text = captions.srt([[1.0, "Hello there"], [2.0, "Übung – 日本"], [3700.5, "Bye"]]); check("the file", text.startswith("1\n00:00:01,000 --> 00:00:02,000\nHello there\n\n2\n00:00:02,000 --> ") and "3\n01:01:40,500 --> 01:01:42,000\nBye\n" in text, text)
    # a translated sentence that fills three lines at once: in the file each has its turn, and the next sentence begins on time
    text = captions.srt([[1.0, "a" * 40], [1.0, "b" * 40], [1.0, "c" * 20], [7.0, "d"]]); at = [[sum(float(n) * 60 ** (2 - i) for i, n in enumerate(x.replace(",", ".").split(":"))) for x in row.split(" --> ")] for row in text.splitlines() if "-->" in row]
    check("saved: the lines of one translated sentence come one after the other", len(at) == 4 and all(b - a > 1 for a, b in at) and all(abs(x[1] - y[0]) < .01 for x, y in zip(at, at[1:])) and at[3][0] == 7, at)
    for x in ("Thank you.", "Thanks for watching!", "Subtitles by the Amara.org community", "you", ""): check(f"not a caption: {x!r}", captions.EMPTY.fullmatch(x))
    check("but this is", not captions.EMPTY.fullmatch("Thank you for coming tonight"))


def forgotten():
    """Old and new speech have opposite signs. Forget in the middle of each kind of work."""
    def across(where):
        h = Host(); c, ring = h.c, h.listen.ring
        c.on, c.of, c.hears = True, "en", "en"
        if where == "translation":
            c.of, c.hears, c.to, c.both = "es", "es", "en", True
        if where == "language":
            c.of = c.hears = None
        ready, entered, resume = threading.Event(), threading.Event(), threading.Event()
        def pause():
            entered.set()
            resume.wait(3)
        def identify(x):
            if x.max() > .1: pause()
            return "en"
        def reader(english):
            def read(x, before):
                old = x.max() > .1
                if old and (where == "reading" or where == "translation" and english): pause()
                return ("Old" if old or "Old" in before else "New") + (" English" if english else " speech")
            return read
        def speak(level, n):
            return np.full(captions.FRAME * n, level, np.float32)
        c.follow, c.reader, c.language = lambda: ready.set() or True, reader, identify
        thread = threading.Thread(target=c.go, args=(lambda: c.on,), daemon=True)
        thread.start()
        try:
            assert ready.wait(2)
            if where == "unfinished":
                ring.put(speak(.3, 8))
                assert until(lambda: any(s.sound for s in list(c.streams.values())), 2)
            else:
                ring.put(np.r_[speak(.3, 32), speak(0, 18)])
                assert until(lambda: "Old" in str(h.lines), 2) if where == "visible" else entered.wait(2)
            ring.clear()
            c.forget()
            clear, mark = not h.lines, len(h.sent)
            ring.put(np.r_[speak(-.3, 48), speak(0, 18)])
            resume.set()
            fresh = until(lambda: "New speech" in h.lines and (where != "translation" or "New English" in h.lines), 3)
        finally:
            resume.set()
            c.close()
            thread.join(2)
        kept = [b.kept for b in c.boards.values()]
        check("forget during " + where + ": only new words on screen and for the file",
              clear and fresh and not thread.is_alive() and "Old" not in str((kept, h.sent[mark:])), kept)

    voices, ears.voices = ears.voices, lambda: lambda x: float(abs(x).max() > .1)
    try:
        for where in ("unfinished", "visible", "reading", "language", "translation"):
            across(where)
    finally:
        ears.voices = voices
    h = Host(); c = h.c
    with tempfile.TemporaryDirectory(dir=OUT) as d:
        folder = Path(d)
        downloads = captions.habits.Habits.downloads
        captions.habits.Habits.downloads = staticmethod(lambda: folder)
        try:
            c.boards["spoken"] = b = captions.Board()
            b.kept.append([0., "Old words"])
            h.approve = lambda *a: c.forget() or True
            check("forget while the question is open: a late yes cannot save those words",
                  "gone" in (catch(c.save) or "") and not list(folder.iterdir()))
            c.boards["spoken"] = b = captions.Board()
            b.kept.append([0., "New words"])
            def accept(*a):
                b.kept[0][1] += " Later"
                return True
            h.approve = accept
            c.save()
            saved, = folder.glob("*.srt")
            text = saved.read_text("utf-8")
            check("a fresh yes saves just the lines when asked", "New words" in text and "Later" not in text)
        finally:
            captions.habits.Habits.downloads = staticmethod(downloads)


def revoked():
    """The switch can go off between two polls, or while a local translation is in progress."""
    from unittest.mock import patch
    for when in ("before", "during", "allowed"):
        h = Host()
        c, ring, calls = h.c, h.listen.ring, []
        switch = lambda: (h.data / "settings.json").write_text('{"listen":false}')
        sound = np.r_[np.full(20 * captions.FRAME, .3, np.float32), np.zeros(15 * captions.FRAME, np.float32)]
        since = ring.since
        def receive(at):
            ring.since = since
            if when == "before":
                switch()
            ring.put(sound)
            return since(at)
        def transcribe(*a, **kw):
            calls.append(kw["task"])
            if when == "during":
                switch()
            return [Fake(text="Translated line", no_speech_prob=0, avg_logprob=0, compression_ratio=1)], None
        ring.since = receive
        with patch.object(ears, "voices", return_value=lambda frame: float(abs(frame).max() > .1)), \
                patch.object(c, "model", return_value=Fake(transcribe=transcribe)):
            try:
                c.serve({"act": "on", "from": "es", "to": "en"}, None)
                if when == "allowed":
                    check("translation while listening is on", until(lambda: h.lines == ["Translated line"]) and calls == ["translate"])
                else:
                    stopped = until(lambda: not c.on and not h.listen.also, 4)
                    check(f"switch off {when} translation: no new lines on screen or to save",
                          stopped and calls == ([] if when == "before" else ["translate"])
                          and not any(m["lines"] for _, m in h.sent if m["t"] == "captions")
                          and not any(b.kept or b.queue for b in c.boards.values()) and not h.notes)
            finally:
                c.close()


def runs():
    """From his words to the screen, with a pretend model and sound that is put into the ring."""
    ears.voices = lambda: lambda frame: float(abs(frame).max() > .1)
    slow = Host(); entered, resume = threading.Event(), threading.Event()
    slow.c.go = lambda mine: entered.set() or resume.wait(5)
    slow.c.serve(dict(act="on"), None); listening = entered.wait(3) and slow.listen.also; slow.c.off()
    check("stop while the model is busy: let go of the sound at once", listening and not slow.listen.also)
    resume.set(); slow.c.close()
    h = Host(Speaks()); c, L = h.c, h.listen; c.language = lambda sound: "en"
    go = lambda **k: c.serve(dict(do="captions", **k), None)
    def play(seconds, loud=.3):
        for _ in range(round(seconds * 50)): L.ring.put(np.full(RATE // 50, loud, np.float32)); time.sleep(.02)
    go(act="on"); check("captions take the sound without a call", until(lambda: L.also)); play(3); x = " ".join(h.lines); check("words show while they are spoken", x.startswith("one two three") and "twelve" not in x, x)
    check("the sound stands still, as a paused video does: the rest shows", until(lambda: len(" ".join(h.lines).split()) >= 7, 3), h.lines)
    go(act="bigger"); go(act="higher"); m = until(lambda: (m := h.sent[-1][1])["t"] == "captions" and m["size"] > 1.2 and m["up"] > 0 and m); check("bigger and higher, at once", m, h.sent[-1]); check("and the next time too", captions.Captions(h).size == c.size == 1.25)
    check("another language than English: he hears that it cannot", "only translate into English" in (catch(lambda: go(act="on", to="de", **{"from": "en"})) or "")); h.order = "translate this stream into German"; check("nor when he does not say what is spoken", "only translate into English" in (catch(lambda: go(act="on", to="de")) or "")); h.order = ""; go(act="place", screen="my left screen"); until(lambda: c.screen == 1); check("the left screen", c.screen == 1); check("a screen that is not there", "screens" in (catch(lambda: go(act="place", screen="third screen")) or ""))
    c.window = None; c.screen = 5; until(lambda: c.screen == 1); check("a screen was unplugged: they stay where there is one", c.screen == 1)
    n = len(h.sent); time.sleep(.2); c.clicked(dict(t="draw ready")); check("the drawing window was opened again: it gets the lines again", until(lambda: any(m["t"] == "captions" for _, m in h.sent[n:]) or not h.lines, 2))
    # his own request first
    n = len(h.sent); h.s.ears.talking = True; t = P(); threading.Timer(.8, lambda: setattr(h.s.ears, "talking", False)).start(); c.first(); check("he speaks: they wait", .7 < P() - t < 1.2, f"{P() - t:.2f}"); h.s.ears.talking = True; was, captions.YIELD = captions.YIELD, .3; t = P(); c.first(); captions.YIELD = was; h.s.ears.talking = False; check("but not for ever", .25 < P() - t < .6)
    # the file
    folder = OUT / "Downloads"; folder.mkdir(exist_ok=True); captions.habits.Habits.downloads = staticmethod(lambda: folder); [f.unlink() for f in folder.iterdir()]
    h.yes = False; check("a no: nothing is written", "not saved" in (catch(lambda: go(act="save")) or "") and not list(folder.iterdir()) and h.asked)
    h.yes = True; go(act="save"); go(act="save"); got = sorted(folder.iterdir()); check("a yes: the file is there, and a second one beside it", len(got) == 2 and "one two three" in got[0].read_text("utf-8") and len(h.asked) == 3, got)
    go(act="both"); n = 0; was, c.boards = c.boards, {k: captions.Board() for k in ("spoken", "english")}; [b.kept.append([1.0, k]) for k, b in c.boards.items()]; n = len(list(folder.iterdir())); go(act="save"); check("both languages: the question names both files, and both are there", h.asked[-1][1].count(".srt") == 2 and len(list(folder.iterdir())) == n + 2, h.asked[-1]); [f.unlink() for f in sorted(folder.iterdir(), key=lambda f: f.stat().st_mtime_ns)[n:]]; c.both, c.boards = False, was
    c.off(); check("off: gone from the screen", h.lines == []); check("the sound is let go", until(lambda: not L.also)); go(act="save"); check("they can still be saved", len(list(folder.iterdir())) == 3); c.forget(); check("unless he asked to forget", "no captions" in (catch(lambda: go(act="save")) or ""))
    # how they end by themselves
    captions.SILENCE = 1; h.sent.clear(); go(act="on"); check("nothing plays: they end and say why, on the screen only", until(lambda: any("nothing has played" in str(m.get("text")) for _, m in h.sent), 5) and not c.on, h.sent[-1:]); captions.SILENCE = 180
    go(act="on"); (h.data / "settings.json").write_text('{"listen": false}'); check("the switch goes off: so do they", until(lambda: not c.on, 4))
    h.sent.clear(); check("and without it they do not begin", "Hear what the PC plays" in (catch(lambda: go(act="on")) or "") and h.sent[-1][1]["do"] == "open-panel" and not c.on)
    (h.data / "settings.json").write_text('{"listen": true}'); h.answers = False; go(act="on"); play(2); check("no window to show them: they end and say so", until(lambda: not c.on, 9) and "did not answer" in str(h.sent[-1][1].get("text")), h.sent[-1]); h.answers = True
    h.s.ears.model.transcribe = lambda *a, **k: 1 / 0; go(act="on"); play(1); check("the model breaks: they end, and say so", until(lambda: not c.on and "went wrong" in str(h.sent[-1][1].get("text")), 3), h.sent[-1])
    h.s.ears.model = Speaks(); c.language = lambda sound: "ja"; was, ears.many = ears.many, lambda *a: None; go(act="on"); play(2); check("a language this PC has no model for: said, with its name", until(lambda: not c.on, 3) and "Japanese" in h.sent[-1][1]["text"], h.sent[-1]); ears.many = was; c.close()
    first_pause()


def first_pause():
    """A short greeting and a pause, then the next sentence straight away."""
    frame = lambda n, level: np.full(n * captions.FRAME, level, np.float32)
    for of in ("es", None):
        h = Host()
        h.c.reader = lambda english: lambda x, before: "First sentence" if english and len(x) < 2 * RATE else "Joined the next sentence"
        h.c.language = lambda sound: "es"
        pieces = iter([np.r_[frame(22, .3), frame(14, 0)], frame(128, .3)])
        h.listen.ring.since = lambda at: (next(pieces, frame(0, 0)), at + 1)
        h.c.serve(dict(act="on", to="en", **{"from": of}), None)
        check(f"the first sentence is translated at its own pause ({of or 'automatic'})", until(lambda: h.lines, 3) == ["First sentence"], h.lines)
        h.c.close()
    # A progress callback queued before Forget must not write over new words.
    from unittest.mock import patch
    h = Host()
    h.c.on, h.c.here = True, lambda: (None, dict(use="tiny", device="cpu"))
    with patch.object(captions.threading, "Timer") as timer, patch.object(ears, "many", return_value="tiny"), patch.object(ears, "load", return_value=Fake(many=True)):
        h.c.model(True)
        waiting = timer.call_args.args[1]
        waiting()
        check("the current model can report that it is loading", h.lines == ["Captions in a moment"], h.lines)
        h.c.forget()
        h.c.paint([["New speech", False]])
        waiting()
        check("an old loading message cannot replace new captions", h.lines == ["New speech"], h.lines)
    h.c.close()


def app_():
    """The real session, from the words he types to the lines and back. The planner is a stand-in, the model too."""
    import soak_test as soak
    soak.how(); soak.parts.NOW = now = soak.parts.read("none"); now["voice"]["use"], now["addons"]["use"] = "none", ["listen", "captions", "media"]
    now["ears"]["use"] = "off"; (soak.OUT / "data").mkdir(exist_ok=True); s = soak.app.Session(soak.push, set(), soak.OUT / "data/calls"); now["ears"]["use"] = "auto"
    c, L = s.host.addons["captions"], s.host.addons["listen"]; L.shut.set(); time.sleep(.6)              # the real sound of this PC is not touched
    s.ears = Fake(model=Speaks(), talking=False, failed=None, level=.1, peak=.1, since=0.0, names=None, feed=lambda d: None, close=lambda: None); c.language = lambda x: "en"
    (Path(s.host.data) / "settings.json").write_text('{"listen": true}'); shows = lambda: next(([x for x, _ in m["lines"]] for m in reversed(soak.seen) if m["t"] == "captions"), [])
    r = s.errand("turn on live captions"); check("app: his words, and nothing goes to the planner", r["status"] == "done" and c.on and not [m for m in soak.got("claude") if "caption" in str(m.get("what"))], r)
    for _ in range(150): L.ring.put(np.full(RATE // 50, .3, np.float32)); time.sleep(.02)
    s.host.clicked(dict(t="captions shown")); check("app: word from the drawing window arrives", c.seen); check("app: the words show", " ".join(shows()).startswith("one two three"), shows())
    log = "".join(f.read_text("utf-8", "replace") for f in (soak.OUT / "data").rglob("*") if f.is_file() and f.suffix in (".jsonl", ".json", ".txt", ".md")); check("app: none of it is in a file", "one two" not in log)
    soak.how(steps=[dict(do="captions", act="on", to="en"), dict(do="answer", say="They are in English now.")]); r = s.errand("could it be that I would rather have all of that text in English from now on"); check("app: the planner can do it as well", c.to == "en" and r["status"] in ("done", "answer"), r)
    folder = OUT / "AppDownloads"; folder.mkdir(exist_ok=True); captions.habits.Habits.downloads = staticmethod(lambda: folder); [f.unlink() for f in folder.iterdir()]
    box = []; t = threading.Thread(target=lambda: box.append(s.errand("save these captions")), daemon=True); t.start(); until(lambda: s.pending, 8); check("app: saving asks, and nothing is there before the yes", s.pending and not list(folder.iterdir()))
    s.answer(True, "click"); t.join(10); check("app: then it is there", len(list(folder.iterdir())) == 1 and box and box[0]["status"] == "done", box)
    s.stop(quiet=True); check("app: the call ends, the captions stay", c.on); s.written("stop"); check("app: a typed stop ends them, with nothing else running", not c.on and shows() == [])
    s.errand("turn on live captions"); on = c.on; s.written("stop everything"); check("app: \"stop everything\" ends them as well", on and not c.on); s.errand("turn on live captions"); s.stop(everybody=True); check("app: also while something else runs", not c.on)
    s.state = "live"
    for way in ("stop the captions", "stop"): s.errand("turn on live captions"); on = c.on; s.here(way, P(), P()); check(f"app: {way!r}, spoken in a call", on and until(lambda: not c.on, 6), (on, [m for m in soak.seen if m["t"] != "captions"][-3:]))
    s.state = "idle"; s.host.close(); os.chdir(HERE.parent)


# ---- the real models --------------------------------------------------------------------------------------------------------------------
def clips():
    import captions_words as W
    folder = OUT / "clips"; folder.mkdir(exist_ok=True)
    if len(list(folder.glob("*.wav"))) < 3:
        (folder / "rows.txt").write_text("\n".join(f"{k}\t{v}" for k, v in W.ROWS.items()), "utf-8")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "captions_say.ps1"), "-Out", str(folder), "-Rows", str(folder / "rows.txt"), "-Voice", "Zira"], check=True, creationflags=0x08000000)
    out = {}
    for k in ("en", "es", "it"):
        with wave.open(str(folder / f"{k}.wav")) as f: x = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
        rows = sorted((float(a), b) for a, b in (r.split("\t") for r in (folder / f"{k}.txt").read_text("utf-8-sig").splitlines() if "\t" in r))
        out[k] = x, rows
    return out, W
def plain(text): return re.findall(r"\w+", text.casefold().replace("40%", "forty percent").replace("5,000", "five thousand").replace("5.000", "cinco mil"))
def right(want, got):
    """The share of the words that are right: 1 less every wrong, missing and added one."""
    a, b = plain(want), plain(got); d = np.arange(len(b) + 1)
    for i, x in enumerate(a, 1):
        p = d.copy(); d[0] = i
        for j, y in enumerate(b, 1): d[j] = min(p[j] + 1, d[j - 1] + 1, p[j - 1] + (x != y))
    return 1 - d[-1] / len(a)


def say():
    talk, W = clips(); want = parts.now()["ears"]; mine = ears.load(want["use"], want["device"], False); t = P(); other = ears.load(want["use"], want["device"], "translate"); print("     ears on", mine.model.device, "| translating with", Path(ears.many(want["use"], want["device"], True)).parents[1].name, f"| loaded in {P() - t:.0f} s", flush=True)
    def one(name, sound, spoken, text, during=None, **step):
        h = Host(mine); c, ring = h.c, h.listen.ring; c.own = other; c.serve(dict(do="captions", act="on", **step), None); time.sleep(.3); start = P()
        for i in range(0, len(sound) + 3 * RATE, 320):
            ring.put(sound[i:i + 320] if i < len(sound) else np.zeros(320, np.float32)); time.sleep(max(0, start + (i + 320) / RATE - P()))
            if during and i // 320 % 100 == 50: threading.Thread(target=during, args=(h,), daemon=True).start()
        time.sleep(1.5); rows, was, changed, fresh = [(t - start, [x for x, _ in m["lines"]]) for t, m in h.sent if m["t"] == "captions"], [], 0, []
        for t, new in rows:
            if was == ["Captions in a moment"]: was = []
            same = not new or new == was or [x[:len(y)] for x, y in zip(new, was)] == was or len(was) == 2 and new[0].startswith(was[1]); changed += not same
            old = " ".join(was).split(); now = " ".join(new).split(); fresh += [(t, x) for x in now[len(old):]] if new[:1] == was[:1] or not was else [(t, x) for x in " ".join(new[len(was) - 1:]).split()[len(was[-1].split()) if new[0] == was[-1] else 0:]] if new else []; was = new
        got = " ".join(x for _, x in sorted(sum((b.kept for b in c.boards.values()), []), key=lambda row: row[0])); c.off(); notes = [m["text"] for _, m in h.sent if m["t"] == "note"]
        late = []
        if spoken and "to" not in step:
            a, b = [captions.key(x) for _, x in spoken], [captions.key(x) for _, x in fresh]
            for m in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks(): late += [fresh[m.b + k][0] - (spoken[m.a + k + 1][0] if m.a + k + 1 < len(spoken) else spoken[m.a + k][0] + .4) for k in range(m.size)]
        else:                                   # a translation: from the end of the sentence. Those are the pauses of the clip
            quiet = np.array([float(np.abs(sound[i:i + 1600]).max()) < .01 for i in range(0, len(sound), 1600)]); ends = [i / 10 for i in range(1, len(quiet) - 3) if not quiet[i - 1] and quiet[i:i + 4].all()] + [len(sound) / RATE]
            late = [t - max([e for e in ends if e < t], default=0) for t in sorted({round(t, 2) for t, _ in fresh})]
        until(lambda: not h.listen.also, 8); late = late or [0]
        print(f"{name:34} words right {right(text, got):.0%} | late: half within {np.median(late):.1f} s, 95 of 100 within {np.percentile(late, 95):.1f} s | shown lines that changed: {changed} of {len(rows)}{' | ' + '; '.join(notes) if notes else ''}\n      {got[:600]}", flush=True)
        return right(text, got), np.median(late), changed
    en, es, it = talk["en"], talk["es"], talk["it"]
    r = one("English", *en, W.ENGLISH); check("English: words, time, nothing rewritten", r[0] > .95 and r[1] < 2 and not r[2], r)
    x = en[0] * 1e-4; r = one("English, very soft, a hiss behind it", x + np.random.default_rng(1).normal(0, 1e-6, len(x)).astype(np.float32), en[1], W.ENGLISH); check("a video that is turned right down", r[0] > .9 and not r[2], r)
    for name, code, (x, rows), text, means in (("Spanish", "es", es, W.SPANISH, W.SPANISH_MEANS), ("Italian", "it", it, W.ITALIAN, W.ITALIAN_MEANS)):
        r = one(f"{name}, as spoken", x, rows, text, **{"from": code}); check(f"{name} as it is spoken: nothing rewritten", not r[2], r)
        r = one(f"{name} into English", x, rows, means, to="en", **{"from": code}); check(f"{name} into English: nothing rewritten", not r[2], r)
    # what they cost his own words: a short command read by his ears, with captions at work and without, by turns
    phrase = en[0][int(4.2 * RATE):int(6 * RATE)]; took = collections.defaultdict(list)
    def command(h, into="with"):
        h.s.ears.talking = True; time.sleep(.6); t = P(); ears.read(mine, phrase); took[into].append(1000 * (P() - t)); h.s.ears.talking = False
    for k in range(3):
        one(f"round {k + 1}, with his commands in between", en[0][:20 * RATE], en[1], W.ENGLISH[:290], during=command)
        for _ in range(10): command(Host(mine), "without")
    print("a command read by his ears: " + "; ".join(f"{k} captions {np.median(v):.0f} ms (middle of {len(v)}, slowest {max(v):.0f})" for k, v in took.items())); check("his own words are not slowed", np.median(took["with"]) < np.median(took["without"]) + 60)


def look():
    import app, app_test, stage, bar_test as B
    data = OUT / "look"; (data / "data").mkdir(parents=True, exist_ok=True); server = app.Server(port=app_test.port(47665), logs=data / "data/calls"); server.run(); p = stage.shell(server.port, server.key, data / "shell.json", "--show-in-captures=1", "--test")
    page = lambda code: B.ask(server, window="overlay 0", js=code); bar = lambda code: B.ask(server, window="capsule", js=code)
    def put(*lines, **m): server.push(**{**dict(t="captions", screen=0, lines=[[x, False] for x in lines], wide=42, size=1, up=0), **m}); time.sleep(.45)
    def box(): return page("(()=>{const r=document.querySelector('#words').getBoundingClientRect();return [r.x,r.y,r.right,r.bottom,innerWidth,innerHeight]})()")
    def cap(): st = B.ask(server, state=True); o = server.windows["overlays"][0]; k = o["w"] / box()[4]; r = bar("(()=>{const r=[...document.querySelectorAll('[data-solid]')].map(e=>e.getBoundingClientRect()).filter(r=>r.width);return [screenX+Math.min(...r.map(r=>r.left)),screenY+Math.min(...r.map(r=>r.top)),screenX+Math.max(...r.map(r=>r.right)),screenY+Math.max(...r.map(r=>r.bottom))]})()"); return [x - y for x, y in zip(r, (o["x"] / k, o["y"] / k) * 2)]
    apart = lambda a, b: a[0] >= b[2] or b[0] >= a[2] or a[1] >= b[3] or b[1] >= a[3]
    shot = lambda name: B.ask(server, window="overlay 0", picture=str(OUT / f"{name}.png"))
    try:
        until(lambda: getattr(server, "windows", None) and server.socket, 15); server.push(t="ready"); time.sleep(.5); h = server.windows["overlays"][0]["hwnd"]; seen = lambda: bool(B.native.u.IsWindowVisible(h))
        check("nothing to write: no window", not seen()); put("We asked the engineer who planned it why", "nobody had tried this before."); a = box(); check("two lines show, near the bottom", seen() and a[3] > .75 * a[5] and page("document.querySelectorAll('#words div').length") == 2, a); check("not under the bar", apart(a, b := cap()), (a, b)); shot("two")
        s = page("(()=>{const c=getComputedStyle(document.querySelector('#words'));return [c.color,parseFloat(c.fontSize)/innerHeight,c.backgroundColor,c.textShadow!='none',c.fontWeight]})()"); check("small, white, a soft edge, no box", s[0] == "rgb(255, 255, 255)" and s[1] < .03 and s[2] == "rgba(0, 0, 0, 0)" and s[3], s)
        x = box()[0]; put("We asked the engineer who planned it why", "nobody had tried this before. She"); check("a word more: nothing moves", box()[:2] == a[:2], box()); put("nobody had tried this before. She laughed"); check("one line keeps the place of two", box()[:2] == a[:2], box())
        put("We asked the engineer", size=2); check("bigger", box()[2] - box()[0] > 1.8 * (a[2] - a[0]) or box()[2] - box()[0] > .9 * a[4]); check("still not under the bar", apart(box(), cap()), (box(), cap())); put("Hello", up=.5); check("higher", box()[3] < .55 * a[5], box())
        put("Buenas tardes a todos", "Good evening, everybody", wide=64); check("both languages, a line each", page("[...document.querySelectorAll('#words div')].map(d=>d.textContent).join('|')") == "Buenas tardes a todos|Good evening, everybody"); shot("both")
        put("We asked the engineer who planned it why", "nobody had tried this before."); server.push(t="hold", what="Post", item="Hello world. " * 12, who=""); time.sleep(.8); check("a question opens over them: they make room", apart(box(), cap()), (box(), cap())); shot("question"); server.push(t="held", yes=False); time.sleep(.8)
        check("clicks go through", B.native.c.windll.user32.GetWindowLongW(B.native.w.HWND(h), -20) & 0x20); put(); check("no lines: the window goes", until(lambda: not seen(), 3)); put("Hello"); check("and is back", seen()); put("Hello", screen=7); check("on another screen: gone from this one", until(lambda: not seen(), 3))
        t = B.ask(server, window="overlay 0", js="document.getAnimations().length"); check("nothing runs on", t == 0, t); trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the windows", not trouble, trouble[:2])
    finally: subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)


if __name__ == "__main__":
    kind = sys.argv[1] if len(sys.argv) > 1 else ""
    if kind: dict(say=say, look=look)[kind]()
    else: says(); lines(); forgotten(); revoked(); runs(); app_()
    over()
