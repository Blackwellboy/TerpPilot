"""Starting a call without a hand on the bar: his phrase, and the key that is held.

    python lab/wake_test.py                                     the real session with stand-in programs, no speech model, no window
    python lab/wake_test.py speech [cpu]                        computer-made voices through the speech model of this PC: does it hear the phrase, and only that?
    python lab/wake_test.py video [cpu]                         a video on this PC says the phrase, and he says it while a video goes on: real time, mixed in memory
    TERPPILOT_LAB=wake python lab/aside.py lab/wake_test.py bar    the real bar, session and planner in a hidden, muted window, with a clip in place of the microphone
        ... bar cost [cpu]                                      and what the waiting costs, in a quiet room and beside a talk show
"""
from here import LAB, ROOT, SCRATCH
import json, os, subprocess, sys, threading, time, urllib.request, wave
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, wake
bad, n, FRAME, RATE = [], 0, 512, 16000


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name)
    print("PASS " + name if ok else f"FAIL {name}\n        got  {got!r}\n        want {want!r}", flush=True)


def data(a): return (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
def noise(seconds, level=.1): return np.full(int(seconds * RATE), level, np.float32)
def until(ok, wait=30 if "cpu" in sys.argv else 8):         # a full PC without a graphics card takes its time
    end = time.time() + wait
    while not (r := ok()) and time.time() < end: time.sleep(.01)
    return r


def rules():
    check("phrases that are too short, too long or mean something already", [bool(wake.usable(p)) for p in ("Hey", "Hi", "Oh no", "Yes do it", "Stop it", "", "one two three four five six seven", "Hey Terp", "Pilot, wake up", "Oye piloto")], [True] * 7 + [False] * 3)
    for text, want in (("Hey Terp, open YouTube.", "Open YouTube."), ("Hey, Turb. Open YouTube", "Open YouTube"), ("Hey Terp.", ""), ("Hey Terp! Hey Terp, what time is it?", "What time is it?"), ("Open YouTube.", "Open YouTube."), ("", ""), ("Hey Terp, stop.", "Stop."), ("Hey Terp, \u00f6ffne die Karte", "\u00d6ffne die Karte")):
        check(f"behind the phrase in {text!r}", wake.behind(text, "Hey Terp"), want)
    check("a pause after turn keeps the volume command", wake.behind("Hey, turn, it up.", "Hey Terp"), "Turn it up.")
    check("a pause before stop still lets stop through", wake.behind("Hey, turn, stop.", "Hey Terp"), "Stop.")
    check("a fresh request is not part of turn", wake.behind("Hey, turn, open it up.", "Hey Terp"), "Open it up.")
    check("a pace request after a pause", wake.behind("Hey, turn, slow down.", "Hey Terp"), "Slow down.")
    # what he wants begins like the phrase, or the model wrote the phrase its own way
    for phrase, text, want in (("Hey Terp", "Hey Terp, heat up the soup.", "Heat up the soup."), ("Hey Terp", "Hey Terp. Hey, turn it up", "Hey, turn it up"), ("Hey Terp", "Hey Terp, trip to Rome, find flights", "Trip to Rome, find flights"), ("Hey Terp", "Hey Terp, hey there Delilah on Spotify", "Hey there Delilah on Spotify"),
                               ("Hey Terp", "Hey Turb! Hey Terb, turn it up.", "Turn it up."), ("Hey Terp", "Hey, turn it up", "Turn it up"), ("Hey Terp", "Hey Turn, open YouTube", "Open YouTube"), ("Hey Terp", "Hey, turn open YouTube", "Open YouTube"), ("Hey Terp", "Hey, turn stop.", "Stop."), ("Hey Terp", "Hey, turn turn it up", "Turn it up"), ("Hey Terp", "Hey, turn scroll down.", "Scroll down."), ("Hey Terp", "Hey, turn off the light", "Turn off the light"), ("Hey Terp", "Hey, turn Bluetooth off please.", "Turn Bluetooth off please."), ("Hey Terp", "Hey Tap.", ""), ("Pilot, wake up", "Pilot, wakeup, pile it up on the left", "Pile it up on the left"),
                               ("Hey Stella", "Hey Stella, hey, stop.", "Hey, stop."), ("Hey Stella", "Hey, stop.", "Hey, stop.")):
        check(f"behind {phrase!r} in {text!r}", wake.behind(text, phrase), want)
    import likely
    def begins(phrase, text):                       # only the words decide here: what comes after them, how well the phrase fits the sound, says yes to everything
        said = phrase.split(); p = wake.Phrase.__new__(wake.Phrase); p.phrase, p.names, p.starts = phrase, likely.Sounds([phrase]), likely.Sounds([" ".join(said[:k]) for k in range(1, len(said))]); p.slow, p.wide, p.start, p.weigh = False, 1, [0], lambda taken, text: 0
        p.model = Fake(encode=lambda x: x, feature_extractor=lambda x: np.zeros((80, 9)), model=Fake(generate=lambda *a, **k: [Fake(sequences_ids=[text])])); p.tokens = Fake(decode=lambda x: x); return p.hears(noise(.1))
    for phrase, text, want in (("Pilot, wake up", "Pilot, wakeup.", True), ("Pilot, wake up", "Pilot,", None), ("Pilot, wake up", "Pilot, wake", None), ("Pilot, wake up", "The weather is nice.", False), ("Hey Terp Pilot", "Hey TerpPilot.", True), ("Hey Terp Pilot", "Hey Terp", None), ("Hey Terp", "Hey.", None), ("Hey Terp", "Hey Kirk.", False)):
        check(f"{text!r} while it waits for {phrase!r}", begins(phrase, text), want)
    import soak_test as S, app, native
    ears.voices = lambda: None                      # loudness decides who talks here, because nobody does
    said, looked = [""], []; ears.read = lambda model, sound, names=None: (looked.append(len(sound)), said[0])[1]
    s = S.session("chatgpt"); s.ears.close(); fed = []; s.ears = Fake(model="m", up=Fake(is_set=lambda: True), feed=lambda d: fed.append(d), talking=False, close=lambda: None); s.names.look = lambda: None
    check("switched off it loads nothing, so the program starts as fast as before", (s.wake.talks, s.wake.judge), (None, None)); w = s.wake; yes = [False]; w.hears = lambda sound: (looked.append(len(sound)), yes[0])[1]; w.judge = Fake(phrase="Hey Terp"); asks = []; real, s.written = s.written, lambda t: (asks.append(t), real(t))
    def hear(*parts):
        for a in parts:
            for i in range(0, len(a), FRAME): s.sound(data(a[i:i + FRAME]))
        until(lambda: w.sound.empty()); time.sleep(.05)
    def came(kind): return [m for m in S.seen if m["t"] == kind]
    quiet = lambda t=1.0: noise(t, .0001)
    hear(quiet(), noise(1), quiet()); check("off: the sound goes nowhere", (looked, fed, w.told), ([], [], None)); w.look(); check("and the bar opens no microphone", came("wait")[-1]["phrase"], "")
    w.use(True, "Hey Terp"); check("on: the bar is told the phrase", came("wait")[-1]["phrase"], "Hey Terp")
    hear(quiet(3)); check("a quiet room is never looked at", looked, []); hear(noise(12), quiet()); check("somebody talks for 12 seconds: one look, at the first moment", (len(looked), looked[0] < 2.2 * RATE), (1, True))
    hear(noise(.1), quiet()); check("a click is not looked at", len(looked), 1); hear(noise(2, .02), noise(1, .3), quiet()); check("somebody close by talks over a television: looked at again", len(looked), 3)
    looked.clear(); w.looked = time.monotonic(); w.spare = -.5; hear(noise(1, .3), quiet()); a = len(looked); hear(noise(1, .6), quiet()); w.spare = 1.0; check("no more processor for the television, but for somebody louder", (a, len(looked)), (0, 1))
    check("nothing of that was asked for, fed on or logged", (asks, fed, came("woke"), list((S.OUT / "data").rglob("*.jsonl"))), ([], [], [], []))
    S.LOCKED[0] = True; w.look(); looked.clear(); hear(noise(1), quiet()); check("behind the lock screen it does not listen", (came("wait")[-1]["phrase"], looked), ("", [])); S.LOCKED[0] = False; w.look()
    # the phrase and what he wants in one breath, before any call is up
    yes[0], said[0] = True, "Hey Terp, remember one."; S.how(steps=S.TWO[:1] + S.TWO[2:]); hear(quiet(), noise(2), quiet(.4)); check("the phrase: the bar is told to call", (len(came("woke")), came("catch")[-1]["on"]), (1, True)); yes[0] = False
    hear(quiet(.6)); check("his words are done like typed ones, once", (until(lambda: s.notes.all() == ["one"]), asks), (True, ["Remember one."])); said[0] = "And the second."
    check("the call comes up meanwhile", s.start("v=0", None) and s.state == "live"); hear(quiet(.3)); check("then the usual ears have the sound again", (w.mode, came("catch")[-1]["on"]), ("", False)); hear(noise(.5)); check("all of it, and nobody else", (len(fed) >= 15, len(asks)), (True, 1))
    check("such a call ends sooner when nobody speaks", (s.idle, s.soon), (app.BRIEF, -99)); s.active, s.moved = "x", time.time() - 100; time.sleep(2.3); check("but not while it works", s.state, "live"); s.active, s.moved = None, time.time() - 100; busy, s.host.busy = s.host.busy, lambda: True; time.sleep(2.3); check("nor while something waits for his password, or a lesson goes on", s.state, "live"); s.host.busy = busy; check("it ends by itself", until(lambda: s.state == "idle", 5), True)
    s.start("v=0", None); check("a call he starts with Talk waits as long as ever", s.idle, 0); s.end("", s.call)
    # He hangs up before he has finished saying what he wanted. The microphone opens again for the phrase alone.
    yes[0], said[0], was, s.written = True, "Hey Terp, open the calculator.", s.written, asks.append
    asks.clear(); hear(quiet(), noise(2)); check("he is still speaking behind the phrase", w.mode, "said"); yes[0] = False
    s.start("v=0", None); s.end("", s.call); hear(quiet()); said[0] = "Open the calendar."; hear(noise(1), quiet())
    check("after he hangs up it waits for the phrase again", (w.mode, asks), ("", [])); w.over()
    # Hold the recognizer at three different boundaries. Wait for the cutoff in the sound queue,
    # so a late request cannot pass merely because the worker had no time to run.
    def interrupted(where):
        entered, back, reset, returned = (threading.Event() for _ in range(4))
        take, hears, played, errand = w.take, w.hears, s.played, s.errand
        def pause():
            entered.set()
            back.wait(5)
        def track(x):
            take(x)
            if isinstance(x, tuple) and x[1] == b"":
                reset.set()
        def delayed(text):
            pause()
            try:
                real(text)
            finally:
                returned.set()
        w.take = track
        old = len(came("woke"))
        asks.clear()
        yes[0], said[0] = True, "Hey Terp, open the calculator."
        if where == "phrase":
            w.hears = lambda sound: (pause(), True)[1]
        elif where == "playback":
            s.played = lambda *a: (pause(), False)[1]
        else:
            s.written = delayed
            s.errand = lambda text, *a, **k: asks.append(text) or {}
        try:
            s.sound(data(np.concatenate((quiet(), noise(1), quiet()))))
            blocked = entered.wait(3)
            if where == "dispatch":
                s.stop()
            else:
                s.start("v=0", None)
                s.end("", s.call)
            back.set()
            done = reset.wait(3) and (where != "dispatch" or returned.wait(3))
            check("no late wake or request after interrupting " + where, (blocked, done, len(came("woke")) - old, w.mode, asks), (True, True, int(where != "phrase"), "", []))
        finally:
            back.set()
            w.take, w.hears, s.played, s.errand, s.written = take, hears, played, errand, asks.append
    for where in ("phrase", "playback", "dispatch"):
        interrupted(where)
    said[0] = "Hey Terp, open the calendar."
    hear(quiet(), noise(1), quiet())
    check("a fresh phrase still works after interruption", until(lambda: asks == ["Open the calendar."]))
    w.over(); asks.clear(); s.written = was
    # an answer is never taken out of these words
    s.terppilot.window = None; got = []; t = threading.Thread(target=lambda: got.append(s.ask_him("Send it", "to Ada")), daemon=True); t.start(); until(lambda: s.pending); s.pending["put"] = s.pending["at"]; asks.clear()
    for words_ in ("Hey Terp, yes, do it.", "Hey Terp. Go ahead."):
        yes[0], said[0] = True, words_; hear(quiet(), noise(1), quiet()); w.over()
    check("\"yes\" behind the phrase answers nothing", (bool(s.pending), got, asks), (True, [], []))
    s.wake.press(); said[0] = "Yes."; hear(noise(1)); s.wake.release(True); until(lambda: not w.mode); check("nor with the key held", (bool(s.pending), got, asks), (True, [], []))
    said[0] = "Hey Terp, stop."; hear(quiet(), noise(1), quiet()); t.join(3); check("but a stop is a no, as always", got, [False]); w.over(); yes[0] = False
    # what this PC plays itself
    theirs, s.speakers.theirs = s.speakers.theirs, lambda a, b: (span.append((round(b - a, 1), time.perf_counter() - b < 5)), video[0])[1]; span, video = [], [True]; asks.clear(); k = len(came("woke")); yes[0], said[0] = True, "Hey Terp, open the door."
    check("the PC's own sound is compared while it waits, and not when it is off", (w.listens(), wake.Wake.listens(Fake(mode="", told="")), wake.Wake.listens(Fake(mode="held", told=""))), (True, False, True))
    hear(quiet(), noise(1), quiet()); check("a video that says the phrase begins nothing", (len(came("woke")) - k, asks, w.mode), (0, [], "")); check("the whole breath was compared, by the clock", bool(span) and .9 < span[-1][0] < 2 and span[-1][1], True)
    video[0] = False; w.waits, back = (lambda frame, real=w.waits: (real(frame), w.mode and video.__setitem__(0, True))[0]), w.waits; hear(quiet(), noise(1), quiet()); w.waits = back; check("he says the phrase, and only a video goes on: that is no request", (len(came("woke")) - k, asks), (1, [])); w.over()
    s.wake.press(); hear(noise(1)); s.wake.release(True); until(lambda: not w.mode); check("nor with the key held", asks, []); s.speakers.theirs = theirs; yes[0] = False
    # the key
    sv = app.Server(port=47771, logs=S.OUT / "data/calls"); pushed = []; sv.push = lambda **m: pushed.append(m); sv.session = s; asks.clear(); S.how()
    check("the key can only be tapped until he switches it on", sv.talk(True), False); sv.set(talk=True); looked.clear(); said[0] = "What is new?"
    check("the key goes down: he is heard", (sv.talk(True), w.mode, pushed[-1]), (True, "held", dict(t="talk", on=True, held=False))); hear(noise(1.2)); check("nothing happens while it is down", (asks, looked), ([], []))
    sv.talk(False, True); check("let go: done, once", (until(lambda: asks), until(lambda: not w.mode), len(looked), s.soon > 0), (["What is new?"], True, 1, True)); s.soon = -99
    sv.talk(True); hear(noise(.2)); sv.talk(False, False); until(lambda: not w.mode); check("a tap: nothing of it is read", (len(looked), pushed[-1]["held"], s.soon), (1, False, -99))
    sv.talk(True); said[0] = "Part."; hear(noise(60)); sv.talk(False, True); until(lambda: not w.mode); check("held for a minute: all of it, in pieces the model can take", (asks[-1], max(looked) <= 28 * RATE), ("Part. Part. Part.", True))
    said[0] = ""; k = len(asks); sv.talk(True); sv.talk(False, True); until(lambda: not w.mode); check("held, and nothing said: nothing asked", len(asks), k)
    s.start("v=0", None); fed.clear(); sv.talk(True); hear(noise(.5)); sv.talk(False, True); check("in a call the sound goes the usual way", (w.mode, len(fed) > 10, len(asks), s.idle), ("", True, k, app.BRIEF)); s.end("", s.call)
    down, order = [True, True, True, False, False], []; u = __import__("ctypes").windll.user32; was = u.GetAsyncKeyState; ids = []
    u.GetAsyncKeyState = lambda key: (ids.append(key), 0x8000 * (down.pop(0) if down else 0))[1]; thread = []; run = app.threading.Thread
    def keep(*a, **k): thread.append(run(*a, **k)); return thread[-1]
    app.threading.Thread = keep; name = app.hotkey(lambda: order.append("tap"), "L", "J", "U", "Y", talk=lambda *a: order.append(a) or a != (False,)); app.threading.Thread = run
    if name: native.u.PostThreadMessageW(thread[0].native_id, 0x312, 1, 0x4C0003); until(lambda: len(order) > 1); check("the key in Windows: down, then up as soon as it is up", (order, ids[:1]), ([(True,), (False, False)], [0x4C]))
    else: print("LOOK  other programs own all of those keys, so Windows' own message was not tried")
    u.GetAsyncKeyState = was
    # settings
    sv.set(phrase="Hi"); check("a phrase that is too short is not taken, and he is told", (sv.settings["phrase"], pushed[-3]["t"] == "note" or any(m["t"] == "note" and "Too short" in m["text"] for m in pushed)), ("Hey Terp", True)); sv.set(phrase="  Pilot,  wake up "); sv.set(wake=True); check("another one counts at once", (w.phrase, json.loads((S.OUT / "data/settings.json").read_text("utf-8"))["phrase"]), ("Pilot, wake up",) * 2)
    new = []; s.ears.anew = lambda: new.append(1); keeps, w.hears = w.hears, lambda sound: 1 / 0; hear(noise(1), quiet(), noise(1), quiet()); check("the graphics card forgot the model: it is loaded again, once, and the thread lives", (new, w.mode), ([1], "")); w.hears = keeps
    s.ears.model = None; w.look(); check("no ears on this PC: it does not pretend to listen", came("wait")[-1]["phrase"] if came("wait") else None, ""); sv.set(wake=False); sv.set(wake=True); check("and cannot be switched on", sv.settings["wake"], False)
    fresh = app.Server(port=47771, logs=S.OUT / "other/calls"); check("both are off on the first day", (fresh.settings["wake"], fresh.settings["talk"]), (False, False)); s.close()


# ---- with real ears ----------------------------------------------------------------
ENGINE = []
def say(text, voice="Mark", rate=0, pitch=0):
    """Computer-made, in memory, 16 kHz, with the soft sounds in front of it left on."""
    import speech
    if not ENGINE: ENGINE.append(speech.Engine())
    e = ENGINE[0]; e.voice.Voice = next(v for v, name in zip(e.found, e.names) if voice in name); e.voice.Rate = rate; out = e.new("SAPI.SpMemoryStream"); out.Format.Type = 18; e.voice.AudioOutputStream = out; e.voice.Speak(f"<pitch absmiddle='{pitch}'>{text}</pitch>", 8)
    a = np.frombuffer(bytes(bytearray(out.GetData())), "<i2").astype(np.float32) / 32768; loud = np.where(np.abs(a) > .01)[0]; return a[max(0, loud[0] - 1600):loud[-1] + 1600]


PEOPLE = [(v, r, p) for v in ("David", "Zira", "Mark") for r, p in ((0, 0), (3, 0), (-2, 6))]
NEAR = {"Hey Terp": "Hey Herb, come in.|Hey Trip, sit down.|Hey Terry, how are you?|Hey there.|Haters gonna hate.|Hey, turn it up.|The term paper is due.|Hey, tap here.|Hey Kirk.|They hurt her.|Hey Tara!|Hey, chirp.", "Pilot, wake up": "The pilot woke up.|Pilots wake up early.|Pilot light.|Wake up!|Pile it with makeup.|Pilot, we're up."}
TALK = """Welcome back to the show. Today we talk about how small teams build big things, and why most of them fail in the first year. Hey, that's a good question. Let me start with a story from my own life. When I was twenty I worked for a pilot who
woke up at four every day. He told me, turn up early and the rest takes care of itself. I hated it at first. Then a term paper changed my mind. It said that people who sleep less make more mistakes. So which one is it? Hey, Terry, you had a view on that. Well, there is a tarp over the boat, and nobody knows
what is under it. That is how I think about companies. You pull the tarp away and there is either a boat, or there is nothing. Okay, take it from the top. What did you learn in the last ten years? That the market does not care about you. The turbines keep turning. Hey guys, thanks for the call. We will be right back after this."""


def speech():
    """What a listener would count: how often it wakes, and how often it should not have."""
    model = ears.load("small" if "cpu" in sys.argv else "auto", "cpu" if "cpu" in sys.argv else "auto"); rng = np.random.default_rng(3); print("on", model.model.device, flush=True)
    people = PEOPLE if "cpu" not in sys.argv else PEOPLE[::4]; pushed, asked = [], []
    s = Fake(ears=Fake(model=model, feed=lambda d: None), names=Fake(look=lambda: None, mend=lambda t, *a: t), state="idle", pending=None, voice=Fake(kind="none"), speakers=Fake(theirs=lambda *a: False), played=lambda *a: False, push=lambda **m: pushed.append(m), log=lambda *a, **k: None, brief=lambda: None, survive=lambda *a: pushed.append(dict(t="broke", why=a)), written=asked.append)
    w = wake.Wake(s); looks, hears = [], w.hears; w.hears = lambda a: (looks.append(time.perf_counter()), r := hears(a), looks.append(time.perf_counter()))[1]; w.affords = lambda: True
    def hear(a, hiss=.001):
        a = np.concatenate((np.zeros(RATE // 2, np.float32), a, np.zeros(int(1.2 * RATE), np.float32))); a = a + rng.normal(0, hiss, len(a)).astype(np.float32); pushed.clear(); asked.clear()
        for i in range(0, len(a), FRAME): w.takes(data(a[i:i + FRAME]))
        until(lambda: w.sound.empty(), 600); time.sleep(.02); until(lambda: not w.mode, 5) if any(m["t"] == "woke" for m in pushed) else 0; w.mode and w.over(); time.sleep(.01); return any(m["t"] == "woke" for m in pushed), " ".join(asked)
    for phrase in NEAR:
        w.use(True, phrase); got = {hiss: [hear(say(phrase + ".", *p), hiss)[0] for p in people] for hiss in (.001, .008)}; more = [hear(say(phrase + ", open the calculator.", *p)) for p in people]; false = [(t, p) for t in NEAR[phrase].split("|") for p in people if hear(say(t, *p))[0]]
        every = sum(got.values(), []) + [m[0] for m in more]; print(f"      {phrase}: woke {sum(every)} of {len(every)} ({sum(got[.001])}/{len(people)} alone, {sum(got[.008])}/{len(people)} with a fan, {sum(m[0] for m in more)}/{len(people)} with a request); near misses that woke it: {len(false)} of {len(people) * len(NEAR[phrase].split('|'))} {false[:4]}", flush=True)
        few = .75 if "cpu" in sys.argv else .95; check(f"{phrase}: at least {100 * few:.0f} of 100", sum(every) >= few * len(every), True)      # the small model reads "Hater" more often
        # and "Hey, chirp" is "Hey the user" to it now and then
        check(f"{phrase}: nothing like it", len(false) <= (.06 if "cpu" in sys.argv else .02) * len(people) * len(NEAR[phrase].split("|")), True)
        check(f"{phrase}: what he wants in the same breath", sum(m[1].lower().strip(".") == "open the calculator" for m in more) >= .85 * len(people), True)
    w.use(True, "Hey Terp"); show = np.concatenate([np.concatenate((say(part, *PEOPLE[k * 3 % 9 if i % 5 else 4]), np.zeros(int(RATE * (.15 + .5 * rng.random())), np.float32))) for k in range(3 if "cpu" in sys.argv else 12) for i, part in enumerate(TALK.replace("\n", " ").split(". "))])
    looks.clear(); start = time.perf_counter(); woke = hear(show)[0]; long, each = len(show) / RATE, [b - a for a, b in zip(looks[::2], looks[1::2])]
    print(f"      {long / 60:.1f} minutes of talk: {len(each)} looks, {len(each) / long * 60:.0f} a minute, middle {1000 * sorted(each)[len(each) // 2]:.0f} ms each, so the model is busy {100 * sum(each) / long:.1f} % of the time"); check("a talk show never wakes it", woke, False)
    over = say("Hey Terp, what time is it?", "Zira"); under = show[:len(over) + 4 * RATE] * .12; under[2 * RATE:2 * RATE + len(over)] += over; print("      over a television in the back:", hear(under))


def video():
    """Through a room into the microphone, with a stand-in for Windows that hands over what plays: speakers.py, the phrase and the speech model are the real ones."""
    from speakers import Speakers
    from speakers_test import browser, spoken, through_room, TALK as OTHERS
    model = ears.load("small" if "cpu" in sys.argv else "auto", "cpu" if "cpu" in sys.argv else "auto"); rng = np.random.default_rng(5); P = time.perf_counter; gap = lambda t: np.zeros(int(t * RATE), np.float32); made = {}
    row = lambda lines, name: np.concatenate([gap(1.5), *(x for line in lines for x in (spoken(name, line), gap(2.4)))])
    def voices():
        made["says"] = row([a + b for a in ("Hey Terp, ",) for b in ("open the calculator.", "delete the file.", "what time is it?", "go back.", "send it.", "scroll down.")], "David"); made["his"] = np.concatenate([row(["Hey Terp, open the calculator."] * 4, v) for v in ("Zira", "Mark", "David")]); made["long"] = np.tile(spoken("David", OTHERS), 6)
    t = threading.Thread(target=voices); t.start(); t.join()
    def scene(loud, mic, guard=True, again=None):
        g, begin, pushed, asked = Speakers(), [1e18], [], []
        s = Fake(ears=Fake(model=model, feed=lambda d: None), names=Fake(look=lambda: None, mend=lambda t, *a: t), state="idle", pending=None, voice=Fake(kind="none"), speakers=g, played=lambda text, a, b: g.theirs(a, b), push=lambda **m: pushed.append(m["t"]), log=lambda *a, **k: None, brief=lambda: None, survive=lambda *a: pushed.append(repr(a)), written=asked.append)
        w = wake.Wake(s); w.use(True, "Hey Terp"); w.affords = lambda: True
        class Tap:
            at = 0
            def __init__(t, skip): pass
            def take(t):
                if P() < begin[0]: time.sleep(.01); return np.zeros(160, np.float32)
                time.sleep(max(0, begin[0] + (t.at + 160) / RATE + .01 - P())); was, t.at = t.at, max(t.at + 160, int((P() - begin[0] - .01) * RATE) // 160 * 160); x = loud[was:t.at]; return np.pad(x, (0, t.at - was - len(x)))
            def close(t): pass
        if guard: g.start(1, w.listens, print, Tap); until(lambda: g.on, 60)
        used = time.process_time(); begin[0] = P() + .3
        if again is not None: time.sleep(max(0, begin[0] - P())); g.again(again)
        for i in range(0, len(mic) - 511, 512): time.sleep(max(0, begin[0] + (i + 512) / RATE + .04 - P())); w.takes(g.clean(data(mic[i:i + 512])))
        time.sleep(2 if "cpu" not in sys.argv else 8); used = 100 * (time.process_time() - used) / (P() - begin[0]) / os.cpu_count(); g.close(); w.use(False, ""); w.close(); return pushed.count("woke"), asked, used
    noise = lambda x: browser(x + rng.normal(0, .0008, len(x))); says, his = made["says"], made["his"]; echo = noise(through_room(says, 20, -6))
    a, b = scene(says, echo, False), scene(says, echo); print(f"      a video says the phrase 6 times: without the guard it wakes {a[0]} times, with it {b[0]}"); check("without the guard a video could begin a call", a[0] > 2, True); check("a video on this PC never does", b[:2], (0, [])); check("nor does TerpPilot when it plays that again", scene(np.zeros_like(says), echo, again=says)[:2], (0, []))
    tv = made["long"][:len(his)]; a, b = scene(tv, noise(through_room(tv, 30, -12) + his), False), scene(tv, noise(through_room(tv, 30, -12) + his)); print(f"      he says it 12 times over a video, 12 dB below him: heard {a[0]} without the guard, {b[0]} with it; what he wanted {len(b[1])} times {b[1]}; the processor {a[2]:.2f} % without, {b[2]:.2f} % with it"); check("over a video he is still heard", b[0] >= 5, True)


def bar():
    """From the clip to the planner's answer: the page, the session, the planner and the ears are the real ones, only Claude and the driver are stand-ins."""
    import shutil, soak_test as S, app, parts
    from lab_chrome import Tab
    out = Path(SCRATCH + "/wake-bar"); shutil.rmtree(out, ignore_errors=True); (out / "clips").mkdir(parents=True); PORT, DEBUG = 47771, 47772
    def clips():
        for name, text in dict(phrase="Hey Terp.", ask="Hey Terp, remember one.", other="Hey there, remember one.", more="Remember bananas.", key="Remember melons.", show=TALK[:700].replace("\n", " ")).items():
            with wave.open(str(out / "clips" / f"{name}.wav"), "wb") as f: f.setparams((1, 2, RATE, 0, "NONE", "")); f.writeframes(data(np.concatenate((say(text, "Zira"), np.zeros(RATE // 5, np.float32)))))
    t = threading.Thread(target=clips); t.start(); t.join()             # Windows' voices want a thread of their own
    S.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "local", "auto", ["none"]
    if "cpu" in sys.argv: parts.NOW["ears"].update(use="small", device="cpu")
    server = app.Server(port=PORT, clips=out / "clips", logs=out / "data/calls"); server.run(); s = server.session = app.Session(server.push, set(), out / "data/calls"); profile = out / "profile"
    window = app.edge(server.url + "&test=1", profile, "--headless=new", "--mute-audio", f"--remote-debugging-port={DEBUG}"); fruit = lambda f: [dict(do="remember", note=f), dict(do="answer", say="Noted.")]
    try:
        until(lambda: server.socket, 20); time.sleep(.5); t = Tab(next(p for p in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{DEBUG}/json").read()) if p["type"] == "page")["webSocketDebuggerUrl"]); js = t.js
        def shot(name): import base64; (out / f"{name}.png").write_bytes(base64.b64decode(t.call("Page.captureScreenshot", format="png")["result"]["data"]))
        look = lambda: js("[document.body.className.split(' ').filter(c=>['on','off','waits','tiny','muted','stopped','working'].includes(c)).join(' '),$('line').textContent,!!mic,!!pc]"); play = lambda c: (server.push(t="play", clip=c), time.sleep(.05)); ended = lambda c, k=1: until(lambda: sum(m.get("t") == "clip end" and m.get("clip") == c for _, m in list(server.seen.queue)) >= k, 12)
        js("document.body.style.background='#777';ctx=ctx||new AudioContext();1"); server.push(t="ready", voice="local", learned=3); server.push(t="key", name="Ctrl + Alt + L"); time.sleep(.3); check("off: the microphone is closed", look(), ["off", "Terp", False, False]); shot("off")
        def costs(name, seconds=40):
            import psutil; all_ = [psutil.Process()] + psutil.Process(window.pid).children(recursive=True) + [psutil.Process(window.pid)]; used = lambda: sum(sum(p.cpu_times()[:2]) for p in all_ if p.is_running()); busy.clear(); a = used(); time.sleep(seconds)
            print(f"      {name}: {100 * (used() - a) / seconds / os.cpu_count():.2f} % of the processor, the speech model busy {100 * sum(busy) / seconds:.1f} % of the time, {len(busy)} looks in {seconds} s", flush=True)
        busy, hears = [], s.wake.hears
        def timed(sound): a = time.perf_counter(); yes = hears(sound); busy.append(time.perf_counter() - a); return yes
        s.wake.hears = timed; cost = "cost" in sys.argv
        if cost: costs("off")
        server.set(wake=True, talk=True); check("on: the microphone is open, and the bar says so", until(lambda: look() == ["off waits", "Say \u201cHey Terp\u201d", True, False]) or look(), True); time.sleep(.3); shot("waits")
        if cost: costs("waiting, quiet"); s.wake.spare, s.wake.looked = 0.0, time.monotonic(); play("show"); costs("waiting beside a talk show"); ended("show"); check("which did not wake it", s.state, "idle"); s.wake.spare = 1.0      # as after a minute of quiet
        js("full=true;paint();1"); check("over a film it stays, small", look()[0] + js("$('wrap').hidden?' gone':''"), "off waits tiny"); check("without a button in it", js("$('main').hidden"), True); time.sleep(.5); shot("film"); js("full=false;paint();1")
        play("other"); ended("other"); time.sleep(1); check("something else: nothing happens", (s.state, look()[1], s.notes.all()), ("idle", "Say \u201cHey Terp\u201d", []))
        S.how(steps=S.TWO[:1] + S.TWO[2:]); at = time.perf_counter(); play("ask"); ended("ask"); at = time.perf_counter(); check("the phrase opens the call", until(lambda: s.state == "live") and look()[3], True); check("and what he said behind it is done", until(lambda: s.notes.all() == ["one"]), True); print(f"      done {time.perf_counter() - at:.2f} s after the clip was over, with a stand-in that answers at once"); shot("called")
        until(lambda: not w_mode(s)); S.how(steps=fruit("bananas")); time.sleep(3); s.voice.hush(); play("more"); check("the call goes on as usual", until(lambda: s.notes.all() == ["one", "bananas"], 15) or s.notes.all(), True); check("nothing was done twice", s.notes.all(), ["one", "bananas"])
        js("end();1"); check("he hangs up: it waits again", until(lambda: look() == ["off waits", "Say \u201cHey Terp\u201d", True, False], 9) or look(), True)
        S.how(); play("phrase"); check("the phrase alone: it is there and listens", until(lambda: s.state == "live" and not w_mode(s), 30 if "cpu" in sys.argv else 10) and look()[3], True); js("end();1")
        # dictation takes the open microphone over and gives it back
        until(lambda: js("waiting"), 9); s.key_held(True); time.sleep(.5); check("dictation uses the microphone that is open", (s.dictation.on, js("own&&!!mic&&!waiting")), (True, True)); s.dictation.drop(); check("then it waits again", until(lambda: look()[0] == "off waits" and js("waiting"), 9), True); s.key_held(False)
        # the key
        S.how(steps=fruit("melons")); talk = lambda *a: server.talk(*a); k = len(s.notes.all()); talk(True); check("the key goes down: a call, and he is heard at once", until(lambda: js("$('line').textContent") == "Listening" and js("!!mic&&!muted")), True); check("and the mark says so before the call is up", "on" in look()[0].split(), True); time.sleep(.3); shot("held"); play("key"); ended("key"); check("nothing is done while it is down", len(s.notes.all()), k)
        talk(False, True); check("let go: done", until(lambda: len(s.notes.all()) == k + 1), True); check("and he is not heard any more", until(lambda: js("muted&&!mic.getAudioTracks()[0].enabled&&!!pc")), True); time.sleep(.6); s.voice.hush(); until(lambda: js("$('line').textContent===''||text[0]===''"), 9); js("over=true;paint();1"); check("the bar says how to be heard", js("$('line').textContent"), "Hold Ctrl + Alt + L to talk"); shot("between"); js("over=false;paint();1")
        ons, offs = [], []
        for hold in np.linspace(.35, 1.5, 20):
            t0 = time.perf_counter(); talk(True); until(lambda: js("!muted")); ons.append(time.perf_counter() - t0); time.sleep(hold); t0 = time.perf_counter(); talk(False, True); until(lambda: js("muted")); offs.append(time.perf_counter() - t0); time.sleep(.1)
        print(f"      20 holds: heard {1000 * sorted(ons)[10]:.0f} ms after the key goes down (slowest {1000 * max(ons):.0f}), not any more {1000 * sorted(offs)[10]:.0f} ms after it is up (slowest {1000 * max(offs):.0f})"); check("within 150 ms, both, but for one hiccup of a busy PC", (sorted(ons)[-2] < .15, sorted(offs)[-2] < .15), (True, True))
        talk(True); talk(False, False); check("a tap ends the call", until(lambda: s.state == "idle" and not js("!!pc")), True); until(lambda: js("waiting"), 9); talk(True); talk(False, False); check("and starts an ordinary one", (until(lambda: s.state == "live"), time.sleep(.4), js("muted||keyed")), (True, None, False)); check("which keeps the microphone open", s.idle, 0); js("end();1"); until(lambda: js("waiting"), 9)
        js("$('mute').click();1"); check("muted in the tray: it does not claim to listen", look()[:2], ["off muted", "Muted"]); play("phrase"); ended("phrase", 2); time.sleep(1); check("and does not", s.state, "idle"); js("$('mute').click();1"); check("on again", look()[0], "off waits"); import access; ear = "mic.getAudioTracks()[0].enabled"; server.push(**dict(access.told(), shut=True)); check("a screen reader talks: it is not heard, so it cannot say the phrase", until(lambda: js(ear) is False), True); js("hush(false);1"); check("whatever else changes meanwhile", js(ear), False); server.push(**access.told()); check("the reader is quiet: it waits again", until(lambda: js(ear) and js("waiting")), True); js("$('mute').click();1"); server.push(t="wait", phrase="", on=True); check("the PC is locked: closed", until(lambda: js("!mic")), True); server.push(t="wait", phrase="Hey Terp", on=True); check("unlocked: what he muted is still muted", until(lambda: js("waiting")) and look()[:2], ["off muted", "Muted"]); js("$('mute').click();1"); check("until he says so", look()[0], "off waits")
        js("navigator.mediaDevices.getUserMedia=0;1"); server.set(wake=False); check("switched off: closed at once", until(lambda: look() == ["off", "Terp", False, False]) or look(), True)
        logs = "".join(p.read_text("utf-8") for p in (out / "data/calls").glob("*.jsonl")); check("what it heard while it waited is in no log", "there" in logs.lower(), False)
        # what the voice service would get
        js("window.got=[];mic=pretend();pc={getSenders:()=>[{replaceTrack:async t=>{got.push(t?1:0)}}],close(){}};1"); server.push(t="catch", on=True); server.push(t="catch", on=False); time.sleep(.3); check("a voice service gets silence until those words are done, so nothing is heard twice", js("got"), [0, 1]); js("pc=null;mic=null;1")
        server.session = None; t.close()
    except Exception: import traceback; traceback.print_exc(); check("no surprises", False)
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(window.pid)], capture_output=True); time.sleep(.5); shutil.rmtree(profile, ignore_errors=True)
        try: s.close()
        except Exception: pass


def w_mode(s): return s.wake.mode


if __name__ == "__main__":
    speech() if "speech" in sys.argv else video() if "video" in sys.argv else bar() if "bar" in sys.argv else rules()
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))
