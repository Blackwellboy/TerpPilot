"""Waiting for a name in what this PC plays, and playing the last seconds again. The sound is made here and comes in where Windows' own would; nothing real is recorded and nothing is played.

    python lab/hearsay_test.py          words, sound, session. No model, no window
"""
import json, os, re, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
os.environ.setdefault("TERPPILOT_LAB", "hearsay")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import soak_test as soak
import ears, hearsay, listen, outside, parts, pc, reflex, speakers
check, until, FULL = soak.check, soak.until, listen.FULL


class Tap:
    """Where Windows would hand over the sound of this PC. put() plays something."""
    open, made, shut, waiting, fails = 0, 0, 0, [], False
    def __init__(self, pid, only=False, full=False):
        if Tap.fails: raise OSError("no")
        assert full; Tap.open += 1; Tap.made += 1; Tap.waiting.clear()
    def take(self): time.sleep(.01); got = Tap.waiting[:]; del Tap.waiting[:len(got)]; return np.concatenate(got) if got else np.zeros((0, 2), np.float32)
    def close(self): Tap.open -= 1
    @staticmethod
    def put(x): Tap.waiting.append(x)


def tone(seconds, hz=440, loud=.4): t = np.arange(int(seconds * FULL)) / FULL; x = (loud * np.sin(2 * np.pi * hz * t)).astype(np.float32); return np.stack((x, x), 1)
def pitch(x, rate=FULL): f = np.abs(np.fft.rfft(x * np.hanning(len(x)))); return f.argmax() * rate / len(x)


def words():
    h = hearsay.Hearsay(Fake(asked="", addons={}, terppilot=Fake(roll=Fake(on=False))))
    def step(text): h.host.asked = text; s = h.quick(reflex.plain(text), None); return s and {k: v for k, v in s.items() if k not in ("do", "more")}
    check("an explicit request to stop listening to this PC stays local even if already off", step("stop listening to this PC") == {"act": "stop"})
    check("a stop aimed at a different device stays out", step("stop listening to the other PC") is None)
    for text, want in {"Tell me when they say my name": {"for": ["my name"]}, "let me know if someone mentions Priya for the next hour": {"for": ["Priya"], "minutes": 60}, "Tell me when they say Priya or budget in the meeting": {"for": ["Priya", "budget"]},
                       "notify me when my name is called": {"for": ["my name"]}, "listen out for the word budget for 20 minutes": {"for": ["budget"], "minutes": 20}, "Can you tell me when the teacher says homework?": {"for": ["homework"]}, "tell me when you hear my name": {"for": ["my name"]},
                       "Play that again, slower.": dict(again=10, speed=70), "play the last ten seconds again at 70 percent and loop it": dict(again=10, speed=70, loop=True), "loop the last five seconds": dict(again=5, loop=True), "replay the last minute": dict(again=60, loop=False), "play the last second again at 150 percent": dict(again=1, speed=150, loop=False), "Play that again at 70%": dict(again=10, speed=70), "play the last twenty seconds at seventy five percent": dict(again=20, speed=75, loop=False),
                       "play that again at half speed": dict(again=10, speed=50), "loop the last 8 seconds at 60 percent and make it 5 percent faster each time": dict(again=8, speed=60, loop=True, grow=5)}.items(): check(f"{text!r}", step(text) == want, step(text))
    for text in ("repeat the last sentence", "repeat the last part", "give me the last part", "give me the last minute", "tell me when they say something about the exam", "tell me when he says he is done", "tell me when the download is finished", "tell me when Sam writes", "tell me when the page says sold out", "tell me when someone mentions me", "tell me when somebody mentions Priya on Discord", "tell me if anyone calls me", "play that again", "play it slower", "play the last song again", "play the last episode of severance", "slower", "loop it", "repeat that", "again",
                 "stop listening for my name", "what did they say", "tell me what they say about my name"): check(f"not his: {text!r}", step(text) is None, step(text))
    h.now = 1
    for text, want in {"slower": dict(again=0, speed=71), "a bit faster": dict(again=0, speed=115), "at 50 percent": dict(again=0, speed=50), "make it slower": dict(again=0, speed=71), "play it slower": dict(again=0, speed=71), "play it again": dict(again=0), "loop it": dict(again=0, loop=True), "stop the loop": dict(act="quiet"), "scroll down slower": None, "yes": None}.items(): check(f"while it plays: {text!r}", step(text) == want, step(text))
    h.now = None; t = time.perf_counter(); [h.quick("could you open the third one and tell me what it says about the price", None) for _ in range(1000)]; t = time.perf_counter() - t; check("other words cost nothing", t < .3, f"{t:.3f} ms each")
    a = hearsay.Alike(["Priya, Robby"]); a.once = lambda said, weight, judge: ([re.sub("Freya|Pria", "Priya", w) for w in said], (0, [])) if {"Freya", "Pria"} & set(said) else (None, None); judge = Fake(slow=False, weigh=lambda said: (0, [0] * len(said)))
    for said, want in (("Ask Robbie about it.", "Ask Robby about it."), ("The ruby is red.", "The ruby is red."), ("I saw Freya there.", "I saw Freya there."), ("I saw Pria there.", "I saw Priya there.")): check(f"spelled another way: {said!r}", a.mend(said, judge) == want, a.mend(said, judge))
    named = lambda *notes: hearsay.Hearsay(Fake(s=Fake(notes=Fake(all=lambda: list(notes))))).name()
    for note in ("My name is Priya", "The user's name is Priya.", "Call me Priya", "The user wants to be called Priya", "Name: Priya"): check(f"his name, from {note!r}", named("The user has a dog. His name is Biscuit", note, "My sister's name is Ann", "The dog is called Biscuit") == "Priya")
    try: check("no other name passes for his", False, named("My dog's name is Biscuit", "His boss is called Tom", "The cat's name is Fig"))
    except pc.Trouble: check("no other name passes for his", True)
    for name, said, want in (("Priya", "Can Priya take that one?", 1), ("Priya", "That is Priya's plan.", 1), ("Priya", "Priyanka will do it.", 0), ("budget", "The Budget, please.", 1), ("Will", "Will you come?", 0), ("Will", "We will see.", 0), ("Will", "Thanks. Will, can you go on?", 1), ("Will", "I think Will knows.", 1), ("Anne Marie", "Ask Anne-Marie.", 1), ("明美", "それは明美さんです", 1), ("Zoë", "zoë is late", 1)):
        check(f"{name!r} in {said!r}: {'yes' if want else 'no'}", bool(hearsay.meant(name).search(said)) == bool(want))


def sound():
    x, thin, out, r = tone(4, 3000), listen.Thin(), [], np.random.default_rng(1); i = 0
    while i < len(x): n = int(r.integers(1, 1500)); out.append(thin(x[i:i + n])); i += n
    y = np.concatenate(out); check("for the ears: a third of the values, the same pitch", abs(len(y) - 64000) < 2 and abs(pitch(y, 16000) - 3000) < 1 and abs(np.sqrt((y ** 2).mean()) - .283) < .005, (len(y), pitch(y, 16000)))
    y = listen.Thin()(tone(2, 11000)); check("what is too high for them does not come out as something else", np.abs(y[100:]).max() < .005, float(np.abs(y[100:]).max()))
    for part in (.4, .7, 1.15):
        y = hearsay.stretch(tone(10), part); m = y[FULL // 5:-FULL // 5, 0]; e = np.sqrt(np.convolve(m ** 2, np.ones(960) / 960, "valid")); check(f"440 Hz at {part:.0%}: {pitch(y[:, 0]):.1f} Hz, {len(y) / FULL:.2f} s, even", abs(pitch(y[:, 0]) - 440) < 4.4 and abs(len(y) / FULL * part / 10 - 1) < .01 and e.min() > .9 * e.max(), float(e.min() / e.max()))
    ring = listen.Ring(10, 2, 2); ring.put(np.ones((15, 2), np.float32)); ring.put(np.full((9, 2), 2, np.float32)); x, n = ring.since(18); check("a ring of two channels goes round", ring.last(9).shape == (20, 2) and ring.last(.9)[:, 0].tolist() == [2] * 9 and n == 24 and len(x) == 6)
    # what is played again reaches the microphone. Windows leaves it out of what other programs play, so it is put in there by hand
    x = r.normal(size=5 * 16000).astype(np.float32) * np.repeat(r.uniform(.002, .2, 50), 1600).astype(np.float32); room = np.concatenate((np.zeros(1600, np.float32), .3 * np.tile(x, 2)))
    for every, bare in ((160, False), (8000, True)):       # nothing else plays: Windows hands over silence, or nothing at all
        for put in (True, False):
            g = speakers.Speakers(); g.on = True; g.again(x if put else None, True); a = g.own[1] if put else time.perf_counter()
            for n in range(160, 8 * 16000, 160): (n % every) or g.played(np.zeros(0 if bare else 160, np.float32), a + n / 16000); (n % 480) or g.clean((room[n - 480:n] * 32767).astype("<i2").tobytes(), a + n / 16000)
            check(f"a replay in the microphone, {'nothing' if bare else 'silence'} from Windows, {'known' if put else 'not known'}: {'not' if put else 'taken for'} him", g.theirs(a + 5.5, a + 7.2) == put and g.others(1e6) == put)
    d = hearsay.wav(tone(1)); check("a wav file, with no click at its ends", d[:4] == b"RIFF" and len(d) == 44 + 4 * FULL and d[44:48] == bytes(4) and d[-4:] == bytes(4))


def forgotten():
    """Forget while the device, the filter, the recognizer or a replay is busy.
    No real device. The first packet is positive and the one after Forget is negative."""
    tap, thin, stretch, playing = listen.Tap, listen.Thin, hearsay.stretch, pc.playing
    sample = np.full((FULL, 2), .35, np.float32)

    def captured(where):
        caught, let, again, arrived = (threading.Event() for _ in range(4))
        def wait():
            caught.set()
            let.wait(3)

        class Device:
            def __init__(self, *args, **kwargs): pass
            def take(self):
                if not caught.is_set():
                    if where == "device":
                        wait()
                    return sample
                if again.is_set() and not arrived.is_set():
                    arrived.set()
                    return -sample
                time.sleep(.01)
                return np.zeros((0, 2), np.float32)
            def close(self): pass

        class Filter(thin):
            def __call__(self, x):
                if where == "filter" and not caught.is_set():
                    wait()
                return super().__call__(x)

        listen.Tap, listen.Thin = Device, Filter
        part = listen.Listen(Fake(addons=dict(hearsay=Fake(on=True)), live=False))
        try:
            assert caught.wait(3)
            part.forget()
            again.set()
            let.set()
            fresh = until(lambda: arrived.is_set() and np.any(part.ring.last(3) < -.25), 3)
            check(f"forgotten at the {where}: only the next sound comes through", fresh and np.any(part.full.last(3) < -.25) and
                  not np.any(part.full.last(3) > .1) and not np.any(part.ring.last(3) > .1))
            def words_after_forget(*args, **kwargs):
                part.forget()
                return [Fake(start=0, text="Earlier words", no_speech_prob=0, avg_logprob=0, compression_ratio=1)], None
            part.host.s = Fake(ears=Fake(talking=False, model=Fake(transcribe=words_after_forget)))
            try:
                lost = not part.hear(3)
            except hearsay.Trouble:
                lost = True
            check("a transcript that came back after forgetting is discarded", lost)
        finally:
            let.set()
            part.shut.set()
            until(lambda: not part.flows, 2)

    def playback(where):
        pushed = []
        host = Fake(live=False, addons={}, s=Fake(ears=Fake(), speakers=Fake(again=lambda *a: None)))
        h = hearsay.Hearsay(host)
        def push(**m):
            pushed.append(m)
            if m.get("n"):
                h.clicked(dict(t="hears", n=m["n"], do="began"))
        def during(x, when):
            if when == where:
                h.forget()
            return x
        host.push = push
        host.addons["listen"] = Fake(full=Fake(last=lambda n: during(sample, "lookup")))
        hearsay.stretch = lambda x, speed: during(x, "stretch")
        try:
            h.again(dict(again=1))
        except hearsay.Trouble:
            pass
        check(f"forgotten during {where}: no replay, no saved words", not pushed and h.now is h.clip is h.wav is h.flat is None)
        where = ""
        h.again(dict(again=1))
        check("new sound can be played", h.now and h.wav and len(pushed) == 1)
        h.forget()

    def replaced():
        """The first page has not answered when a second replay takes its place."""
        first, results = threading.Event(), []
        host = Fake(live=False, addons=dict(listen=Fake(full=Fake(last=lambda n: sample))),
                    s=Fake(ears=Fake(), speakers=Fake(again=lambda *a: None)))
        h = hearsay.Hearsay(host)
        def play():
            try:
                h.again(dict(again=1))
                results.append("played")
            except hearsay.Trouble:
                results.append("stopped")
        def push(**m):
            if m.get("n") == 1:
                first.set()
            elif m.get("n") == 2:
                h.clicked(dict(t="hears", n=1, do="over", failed=True))
                h.clicked(dict(t="hears", n=2, do="began"))
        host.push = push
        old = threading.Thread(target=play, daemon=True)
        old.start()
        assert first.wait(3)
        h.forget()
        old.join(1)
        check("forget wakes the old caller before any reply", results == ["stopped"])
        play()
        check("the late reply cannot stop the new replay", results == ["stopped", "played"] and h.now == 2)
        h.forget()

    def alert():
        """The recognizer returns the old words after Forget. Only new ones may ring."""
        ring, messages, ready = listen.Ring(keep=4), [], threading.Event()
        host = Fake(live=False, addons={}, s=Fake(ears=Fake(talking=False)), log=lambda *a, **kw: None,
                    push=lambda **m: messages.append(m["text"]) if m["t"] == "ring" else None)
        h = hearsay.Hearsay(host)
        def new(size):
            ring.put(np.full(size * listen.RATE, .4, np.float32))
            ring.loud = 0
        def read(x, job):
            if len(x) == listen.RATE:
                ring.clear()
                h.forget()
                new(2)
                return "Priya before"
            return "Priya after"
        h.finished, h.read = lambda *a: ready.set(), read
        h.job = Fake(words=["Priya"], find=[("Priya", re.compile("Priya"))], mine="", told=-hearsay.REST)
        thread = threading.Thread(target=h.follow, args=(h.job, Fake(ring=ring)), daemon=True)
        thread.start()
        try:
            assert ready.wait(2)
            new(1)
            check("only the new name rings", until(lambda: messages, 2) and len(messages) == 1 and "after" in messages[0], messages)
        finally:
            h.job = None
            thread.join(2)

    voices = ears.voices
    try:
        for at in ("device", "filter"):
            captured(at)
        pc.playing = lambda: {}
        for at in ("lookup", "stretch"):
            playback(at)
        replaced()
        ears.voices = lambda: None
        alert()
    finally:
        ears.voices = voices
        listen.Tap, listen.Thin, hearsay.stretch, pc.playing = tap, thin, stretch, playing


def replay_tap(stopped, drained, clock):
    """The speaker worker asks for the next block only after processing the previous one."""
    empty = np.zeros(0, np.float32)
    while not stopped.wait(.05):
        yield empty
    yield np.zeros(speakers.WIDE, np.float32)  # finish any partial frame of replay before advancing time
    clock.perf_counter = time.perf_counter
    yield np.zeros(9 * speakers.RATE, np.float32)
    drained.set()
    while True:
        time.sleep(.05)
        yield empty


def session():
    """The whole program with stand-ins for Claude, the voice and the driver; only what stands before Windows and the speech model is made up."""
    players, now, says = [], dict(playing=False), [""]; listen.Tap = Tap; ears.voices = lambda: None; pc.playing = lambda: dict(now); pc.media = lambda do: (players.append(do), now.update(playing=do == "play"))
    hearsay.Hearsay.read = lambda self, x, job: says[0] if np.abs(x).max() > .01 else ""
    def begin(voice, **chosen):
        soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = voice, "off", ["listen", "hearsay", "habits", "privacy"]; soak.seen.clear()
        s = soak.app.Session(soak.push, set(), soak.OUT / "data/calls"); (soak.OUT / "data").mkdir(exist_ok=True); (soak.OUT / "data/settings.json").write_text(json.dumps(chosen), "utf-8")
        s.ears = Fake(model=1, up=Fake(wait=lambda t: True), talking=False, since=0.0, feed=lambda data: None, close=lambda: None, failed=None); s.host.listen.checked = 0.0; return s
    def asks(text, yes=None, wait=30):
        """(what came of it, the question he got)"""
        back = soak.later(s, text, wait); hold = until(lambda: s.pending and s.pending.get("card"), 1.5 if yes is None else 8)
        if hold: s.answer(bool(yes), "click")
        return back(wait), hold and hold["what"]
    def plays(text, seconds=.6): says[0] = text; Tap.put(tone(seconds, 300)); Tap.put(np.zeros((FULL, 2), np.float32))
    pushed = lambda kind: [m for m in soak.seen if m["t"] == kind]; chip = lambda: (pushed("hears") or [dict(text="")])[-1]["text"]; logs = lambda: "".join(p.read_text("utf-8", "replace") for p in (soak.OUT / "data").rglob("*") if p.is_file())
    told = lambda: [m["text"] for m in pushed("ring")]
    s = begin("none"); h = s.host.hearsay
    r, q = asks("tell me when they say my name"); check("it does not know his name: it says so and does not listen", "my name is" in r[1] and not q and not Tap.made and not h.on, r); s.notes.add("The user's name is Priya")
    r, q = asks("tell me when they say my name", False); check("the switch for the PC's sound is off: it asks, and a no is a no", q and "Priya" in q and r[0] == "declined" and "not listening" in r[1] and not Tap.made and not h.on and not chip(), (r, q))
    r, q = asks("tell me when they say my name", True); check("yes: it listens, says so and the bar shows it, without a call", r[0] == "done" and "listening for \u201cPriya\u201d" in r[1] and Tap.open == 1 and chip() == "Listening for \u201cPriya\u201d", (r, chip()))
    plays("We go on with the green part."); time.sleep(.6); check("other words: nothing", not told()); t = time.time(); plays("So the lamp is fixed. Could Priya look at the violet door? It sticks."); check("his name: the bar rings and shows the sentence", until(told, 4) and told() == ['They said your name: "Could Priya look at the violet door? It sticks."'], (told(), round(time.time() - t, 2)))
    plays("Priya, are you there?"); time.sleep(1.5); check("right after that it stays quiet", len(told()) == 1); h.job.told -= 30; plays("Priya, are you there?"); check("later it tells him again", until(lambda: len(told()) == 2, 4), told())
    asks("stop"); check("a plain stop does not end it", h.on and Tap.open == 1); h.clicked(dict(t="draw bar")); check("a new page of the bar shows it again", chip() and len(pushed("hears")) == 2)
    r, q = asks("tell me when they say budget"); check("one more word: no second question", not q and h.job.words == ["Priya", "budget"] and Tap.made == 1, (r, q)); check("\u201cstop waiting\u201d can be about something else", h.quick("stop waiting", None) is None and h.quick("stop watching", None) is None)
    r, q = asks("stop listening for my name"); check("he ends it: the sound is gone, and so is the sign", r[0] == "done" and not h.on and until(lambda: not Tap.open, 2) and until(lambda: s.host.listen.ring.box is None and s.host.listen.full.box is None, 1) and chip() == "", r)
    asks("tell me when they say Priya", True); plays("The code is 4711."); until(lambda: s.host.listen.ring.loud, 3)
    try: s.host.listen.just(dict(seconds=20), None); check("yes to the name is no yes to telling the rest: the switch is off", False)
    except pc.Trouble as e: check("yes to the name is no yes to telling the rest: the switch is off", h.on and "switched off" in str(e) and "listen \"just\"" not in s.host.listen.around(), e)
    h.end(); check("it ends: what was kept is gone at once", s.host.listen.ring.n < 4000 and s.host.listen.full.n < 12000); until(lambda: not Tap.open, 2); until(lambda: s.host.listen.ring.box is None, 1)
    n = len(told()); Tap.waiting.clear(); plays("Priya?"); time.sleep(.8); check("then nothing is taken in or told any more", len(told()) == n and s.host.listen.ring.n == 0)
    check("nobody's words are in a log or on the disk, and no sound", not any(w in logs() for w in ("violet", "Could Priya look", "are you there")) and not [p for p in soak.OUT.rglob("*") if p.suffix in (".wav", ".raw", ".flac") or p.is_file() and p.stat().st_size > 1e6])
    asks("tell me when they say Priya", True); h.clicked(dict(t="hears", do="stop")); check("a click on the sign ends it", not h.on and until(lambda: not Tap.open, 2)); asks("tell me when they say Priya", True); s.goodbye("Okay, stop listening"); check("\u201cstop listening\u201d ends this as well", not h.on)
    for long, want in (("100 minutes", "1 hour 40 minutes"), ("one minute", "1 minute"), ("two hours", "2 hours")): r = asks(f"tell me when they say Priya for {long}", True)[0]; check(f"it says how long: {want}", f" for the next {want}." in r[1], r); h.end()
    asks("tell me when they say Priya for 20 minutes", True); check("for as long as he said", h.job.until - time.monotonic() < 1201); h.job.until = 0; check("its time is over: told, and it ends", until(lambda: not h.on, 2) and until(lambda: any("time you gave me" in m["text"] for m in pushed("saying")), 2))
    asks("tell me when they say Priya", True); h.job.at = s.host.listen.ring.loud = -9e9; check("nothing was played for long: it ends", until(lambda: not h.on, 2) and until(lambda: any("quiet for 20" in m["text"] for m in pushed("saying")), 2)); until(lambda: not Tap.open, 2)
    asks("tell me when they say Priya", True); was = hearsay.BACK_TO; hearsay.BACK_TO = hearsay.WINDOW; hearsay.time = Fake(monotonic=time.monotonic, sleep=time.sleep, perf_counter=lambda: 50 * time.perf_counter()); hearsay.Hearsay.read, read_ = lambda self, x, job: time.sleep(.2) or "", hearsay.Hearsay.read
    for _ in range(5): plays("and so on"); time.sleep(.5)
    check("the PC cannot keep up: it says so and ends", until(lambda: not h.on, 3) and any("too slow" in m["text"] for m in pushed("saying"))); hearsay.time, hearsay.BACK_TO, hearsay.Hearsay.read = time, was, read_
    asks("tell me when they say Priya", True); s.ears.model = None; check("its ears went away: it does not pretend", until(lambda: not h.on, 2) and not chip()); s.ears.model = 1; until(lambda: not Tap.open, 2)
    Tap.fails = True; r, q = asks("tell me when they say Priya", True); Tap.fails = False; check("Windows gives no sound: it says so and shows nothing", "does not let me" in r[1] and not h.on and not chip(), r); s.host.listen.failed = None

    # what others want
    n = Tap.made; time.sleep(3.2); soak.how(steps=[{"do": "hearsay", "for": ["password"]}, dict(do="answer", say="ok")]); r, q = asks("what does this page say"); check("a page wants it to listen: no", not h.on and Tap.made == n and not q, (r, q))
    soak.how(steps=[{"do": "hearsay", "for": ["password"]}, dict(do="done")]); r, q = asks("could you keep an ear on the meeting and say if my name comes up", False); check("the brain wants other words than he said: he is asked", q and "password" in q and not h.on, (r, q))
    soak.how(steps=[{"do": "hearsay", "for": ["my name"], "minutes": 30}, dict(do="done")]); r, q = asks("could you keep an ear on the meeting for half an hour and say if my name comes up", True); check("in other words, through the brain", h.on and h.job.words == ["Priya"] and r[0] == "done", (r, q))
    h.end()
    for step in ({}, {"for": []}, {"for": ["x"]}, {"for": ["my name"], "minutes": "soon"}, {"again": "all"}, {"again": 5, "speed": "slow"}):
        soak.how(steps=[dict(step, do="hearsay"), dict(do="answer", say="ok")]); r, q = asks("could you keep an ear on the meeting and say if my name comes up", True); check(f"a step that makes no sense, {step}: nothing begins", not h.on and not h.now and r[0] in ("answer", "error", "done"), (r, q, h.on))
    soak.how(steps=[{"do": "hearsay", "for": ["my name"]}, dict(do="done")]); asks("could you keep an ear on the meeting and say if my name comes up", True)
    sent = [m["what"] for m in soak.got("claude")][-3:]; check("how it is written stands with a request that fits", any('"do":"hearsay","for"' in t for t in sent)); h.end(); soak.how(steps=[dict(do="answer", say="Fine.")]); soak.ask(s, "how are you?"); check("and with no other", '"do":"hearsay"' not in soak.got("claude")[-1]["what"])
    s.terppilot.guest = "Other"
    try: h.serve(hearsay.Sure(do="hearsay", **{"for": ["Priya"]})); check("another program may not", False)
    except pc.Trouble as e: check("another program may not", not h.on and "other programs" in str(e)); s.terppilot.guest = None
    check("nor over the agents' door", outside.Outside.barred(Fake(s=s), dict(do="hearsay", act="stop")))

    # once more, slower
    page = [True]                               # the page of the bar: says when it plays
    def bar():
        seen = 0
        while page[0]:
            batch = soak.seen[seen:]
            for m in batch:
                if m["t"] == "replay" and not m.get("stop"): h.clicked(dict(t="hears", n=m["n"], do="began") if page[0] is True else dict(t="hears", n=m["n"], do="over", failed=True))
            seen += len(batch); time.sleep(.02)
    soak.seen.clear(); threading.Thread(target=bar, daemon=True).start(); r, q = asks("play that again slower", True); check("nothing was kept: it says so, and keeps it from now on", "had not kept" in r[1] and h.on and chip() == "Keeping the last minute of sound" and not pushed("replay"), (r, q))
    Tap.put(tone(3, 440)); Tap.put(tone(2, 880)); Tap.put(np.zeros((FULL, 2), np.float32)); now["playing"] = True; until(lambda: s.host.listen.full.n > 5.5 * FULL, 3); r, q = asks("play the last four seconds again at 50 percent"); x = np.frombuffer(h.wav[44:], "<i2").reshape(-1, 2)[:, 0] / 32768
    check("the last four seconds at half the speed, without the silence after them", r[0] == "done" and abs(len(x) / FULL - 8) < .05 and abs(pitch(x[:3 * FULL]) - 440) < 4 and abs(pitch(x[-3 * FULL:]) - 880) < 8, (r, len(x) / FULL)); check("the player waits meanwhile", players == ["pause"], players)
    served = lambda ok: soak.app.asyncio.run(soak.app.Server.replay(Fake(session=s, known=lambda r: ok), None)); a, b = served(True), served(False); check("the bar gets it, nobody without the key does", a.body == h.wav and a.headers["Cache-Control"] == "no-store" and b.status == 404)
    n = h.n; asks("slower"); check("slower", h.speed == 36 or h.speed == 40, h.speed); asks("at 80 percent"); asks("loop it"); check("in a loop at 80 percent", h.speed == 80 and pushed("replay")[-1]["loop"] is True and h.n == n + 3, h.speed); h.clicked(dict(t="hears", n=n, do="over")); check("an older one that ends changes nothing", h.now == h.n)
    s.stop(); check("stop: it is silent, the player stays as it is, it goes on keeping", pushed("replay")[-1].get("stop") and h.now is None and players == ["pause"] and h.on); now["playing"] = True; asks("play the last 2 seconds again at 90 percent, 5 percent faster each time"); a = h.speed; h.clicked(dict(t="hears", n=h.n, do="over")); b = h.speed; h.clicked(dict(t="hears", n=h.n, do="over")); check("faster each time, up to its own speed", (a, b, h.speed) == (90, 95, 100) and pushed("replay")[-1]["loop"], (a, b, h.speed)); s.stop()
    players.clear(); now["playing"] = True; asks("play the last 2 seconds again"); h.clicked(dict(t="hears", n=h.n, do="over")); check("it is over: the player goes on", players == ["pause", "play"], players); 
    players.clear(); now["playing"] = True; asks("loop the last 2 seconds"); asks("loop the last second"); check("another piece while one plays: the player still waits", players == ["pause"] and h.now, players); h.clicked(dict(t="draw bar")); check("the page is gone: the player goes on", players == ["pause", "play"] and not h.now, players)
    page[0] = "broken"; r, q = asks("play it again slower"); check("the bar could not play it: he hears that", r[0] != "done" and "could not play" in r[1], r); page[0] = False
    # With a direct request it forgets at once, while asks() is still waiting for a
    # question. Silence keeps coming in. Look for the actual old sound, not its age.
    part = s.host.listen
    check("there is sound to forget", np.any(part.full.last(listen.AGAIN)) and np.any(part.ring.last(listen.KEEP)))
    r, q = asks("forget the last ten minutes", True)
    check("he has it forget: the piece is gone too", r[0] == "done" and h.clip is h.wav is h.flat is None and
          not np.any(part.full.last(listen.AGAIN)) and not np.any(part.ring.last(listen.KEEP)), r)
    h.end(); s.close(); check("closed: nothing goes on", not h.on and until(lambda: not Tap.open, 2))

    # in a call, with the switch on
    s = begin("chatgpt", listen=True); h = s.host.hearsay; s.start("v=0", None); until(lambda: s.state == "live"); n = len(soak.got("codex")); r, q = asks("tell me when they say Priya"); check("the switch is on: no question", h.on and not q, (r, q)); read = lambda: [m["what"] for m in soak.got("codex")[n:] if "They said" in m["what"]]
    asked = []; threading.Thread(target=lambda: asked.append(s.approve("Post", "Hello")), daemon=True).start(); until(lambda: s.pending); plays("Priya, yes, go ahead."); time.sleep(2); check("a question is open: nothing is read into it", not read() and not asked and s.pending); s.answer(False, "click")
    check("afterwards it is read out, word for word", until(read, 6) and "Priya, yes, go ahead" in read()[0] and "[read]" in read()[0] and asked == [False], read()); check("and is in no log", "go ahead" not in logs()); s.on_voice("said", dict(text='They said "Priya": "Priya, yes, go ahead."', final=True)); check("nor when the voice says it", "go ahead" not in logs())
    s.ears.talking = True; h.job.told = -99; n = len(soak.got("codex")); plays("Priya, one more thing."); time.sleep(1.2); early = bool(read()); s.ears.talking = False; check("he is talking: his words go first, then it catches up", not early and until(read, 4))
    def yes(playing):
        result = []
        t = threading.Thread(target=lambda: result.append(s.approve("Post", "Hello")), daemon=True)
        t.start()
        def shown():
            with s.showing:
                p = s.pending
                return p if p and p["of"] == ("Post", "Hello") and not p["done"].is_set() else None
        p = until(shown, 3)
        if not p:
            raise AssertionError("Post approval did not appear")
        s.on_voice("said", dict(text=p["question"], final=True))
        s.settled("Yes, do it.", time.perf_counter())
        if playing:
            check("a yes while somebody's words are played again: he has to click",
                  h.now and s.speakers.others() and s.pending is p and p.get("press") and not p["done"].is_set() and not result)
            s.answer(False, "click", p)
        t.join(3 * soak.SLOW)
        check("the click declined that question" if playing else "it is silent again: his yes counts",
              not t.is_alive() and s.pending is None and p["put"] and p["done"].is_set() and
              p["how"] == ("click" if playing else "voice") and result == [not playing], (p["how"], result, t.is_alive()))
        if t.is_alive():
            s.answer(False, "test", p)
            t.join(1)

    # Start the speaker clock nine seconds behind. Catch it up with silence after Stop,
    # without resetting the detector or sleeping through its eight-second guard.
    stopped, drained = threading.Event(), threading.Event()
    clock = Fake(perf_counter=lambda: time.perf_counter() - 9, sleep=time.sleep)
    samples = replay_tap(stopped, drained, clock)
    with patch.object(speakers, "time", clock):
        s.speakers.start(1, lambda: s.state == "live", tap=lambda skip: Fake(take=samples.__next__, close=lambda: None))
        check("the speaker listener started", until(lambda: s.speakers.on, 3))
        says[0] = ""; Tap.put(tone(3, 440)); until(lambda: s.host.listen.full.n > 3 * FULL, 4); time.sleep(1); page[0] = True; threading.Thread(target=bar, daemon=True).start(); r, q = asks("loop the last two seconds")
        check("the speaker listener hears the replay", until(lambda: h.now and s.speakers.others(), 3), (r, h.now))
        page[0] = False
        yes(True)
        s.host.stop()
        check("Stop ends replay but its words still count", h.now is None and s.speakers.own is None and s.speakers.others())
        stopped.set()
        check("the speaker listener processed the silence", drained.wait(3 * soak.SLOW) and not s.speakers.others(), s.speakers.failed)
    yes(False)
    s.end("", s.call); check("the call ends: it goes on, as the bar shows", h.on and Tap.open == 1); h.end(); r, q = asks("tell me when they say Priya"); (soak.OUT / "data/settings.json").write_text('{"listen": false}', "utf-8"); check("he turns the switch off that stood for his yes: it ends and says so", not q and until(lambda: not h.on, 4) and until(lambda: any("switched off" in m["text"] for m in pushed("saying")), 2), (r, q))
    s.close(); check("closed", until(lambda: not Tap.open, 2) and not h.on)
    s = begin("none"); h = s.host.hearsay; s.notes.add("Call me Priya"); hearsay.tongue.code = "de"; soak.how(steps=[{"do": "hearsay", "for": ["my name"]}, dict(do="done")]); r, q = asks("sag mir Bescheid, wenn mein Name f\u00e4llt", True); hearsay.tongue.code = "en"; check("in another language: through the brain, and he is asked", h.on and q, (r, q)); s.close()


if __name__ == "__main__":
    t = time.time(); words(); sound(); forgotten(); session()
    print(f"\n{'all good' if not soak.failed and not soak.died else f'{len(soak.failed)} FAILED: {soak.failed} {soak.died}'}, {time.time() - t:.0f} s"); sys.stdout.flush(); os._exit(bool(soak.failed or soak.died))
