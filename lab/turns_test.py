"""Whole conversations with the local voice, as sound: who is talking, when is it over, and what may be taken for a request.

    python lab/turns_test.py [names]

Everything is computer-made and stays in memory: two people with different voices, coughs, music, a television, and TerpPilot's own voice coming
back into the microphone. No microphone, no loudspeaker, no model that costs anything. The real ears, the real session and the real local voice
run at normal speed; only the brain is a stand-in that writes down what reaches it, and when.
"""
import base64, collections, io, queue, sys, threading, time, wave
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, speech, words
from types import SimpleNamespace as Fake
import app
from app import Session

RATE, TICK = 16000, 512
THINKS = 1.0                    # seconds until the brain has its first step; what a warm Claude needs about
rng = np.random.default_rng(7)


def sound(wav):
    with wave.open(io.BytesIO(wav)) as f: a, rate = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768, f.getframerate()
    a = np.interp(np.arange(0, len(a), rate / RATE), np.arange(len(a)), a).astype(np.float32)
    loud = np.where(np.abs(a) > .01)[0]
    return a[loud[0]:loud[-1]] if len(loud) else a


def as_loud(a, rms):
    level = np.sqrt(np.mean(a[np.abs(a) > .01] ** 2)) if (np.abs(a) > .01).any() else 1
    return a * (rms / level)


SAID, ENGINES = {}, {}
def say(who, text):
    """One of the people says it. A | is a pause of so many tenths of a second: "open the |15 calculator"."""
    if (who, text) not in SAID:
        name = dict(you="Zira", other="Mark", tv="David")[who]
        ENGINES[name] = ENGINES.get(name) or speech.Engine(name)
        out = []
        for n, part in enumerate(text.split("|")):
            gap, _, part = part.partition(" ") if n else ("0", "", part)
            out += [np.zeros(int(int(gap) / 10 * RATE), np.float32), as_loud(sound(ENGINES[name].wav(part)), .08)]
        SAID[who, text] = np.concatenate(out)
    return SAID[who, text]


def cough(_=""):
    out = []
    for k in range(2):
        n = int(.22 * RATE); t = np.arange(n) / RATE; a = np.convolve(rng.normal(0, 1, n), np.hanning(9), "same") * np.minimum(1, t / .008) * np.exp(-t * 14)
        out += [a + .5 * np.sin(2 * np.pi * 280 * t) * np.exp(-t * 10), np.zeros(int(.12 * RATE))]
    return as_loud(np.concatenate(out).astype(np.float32), .14)


def door(_=""):
    t = np.arange(int(.5 * RATE)) / RATE
    return as_loud(((np.sin(2 * np.pi * 70 * t) + .6 * rng.normal(0, 1, len(t)) * np.exp(-t * 40)) * np.exp(-t * 12)).astype(np.float32), .2)


def keys(_=""):
    out = np.zeros(3 * RATE, np.float32)
    for at in np.arange(.05, 2.9, .13): i, n = int(at * RATE), 400; out[i:i + n] += rng.normal(0, .1, n) * np.exp(-np.arange(n) / 60)
    return out


def music(seconds):
    t = np.arange(int(float(seconds) * RATE)) / RATE; out = np.zeros(len(t))
    for bar, root in enumerate((220, 174.6, 261.6, 196) * 20):
        a, b = int(bar * RATE), min(len(t), int((bar + 1) * RATE))
        if a >= len(t): break
        x = t[a:b] - bar
        for f in (root, root * 1.25, root * 1.5, root * 2 * (1 + (bar % 2) / 2)): out[a:b] += sum(np.sin(2 * np.pi * f * h * x) / h for h in (1, 2, 3)) * np.exp(-x * 1.5)
        for beat in (0, .25, .5, .75): i = a + int(beat * RATE); n = min(2500, b - i); out[i:i + n] += 1.5 * rng.normal(0, 1, n) * np.exp(-np.arange(n) / 500)
    return as_loud(out.astype(np.float32), .05)


def session():
    """The real one, without a brain, hands or a window."""
    s = Session.__new__(Session); s.alone, s.state, s.epoch, s.mode, s.data = True, "live", 1, "", HERE
    s.terppilot = Fake(coming=lambda: None, halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False, slow=False), clear=threading.Event(), roll=Fake(on=False, stop=lambda: False))
    s.jobs, s.pending, s.answered, s.active, s.lane, s.asking, s.outcome, s.asked = queue.Queue(), None, 0.0, None, threading.RLock(), threading.Lock(), None, (0.0, 0.0)
    s.host = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, awaits=lambda t: False, addons={}, around=lambda: "")
    s.quiet, s.moved, s.file, s.last, s.tell_front, s.head = None, 0, None, None, lambda: None, None
    s.forget(); return s


class Room:
    """One call. who, seconds after the end of the thing before (after its start for what it says itself), and what."""

    def __init__(self, model, script, echo=.1, answers=(), mode="", long=6):
        self.script, self.echo, self.answers, self.long = script, echo, list(answers), long
        self.jobs, self.said, self.cut, self.wavs, self.now = [], [], None, collections.deque(), None
        s = self.s = session(); s.voice, s.mode, s.push = speech.LocalVoice(self.event, self.window), mode, self.window
        s.voice.live = True; s.log = lambda kind, **k: self.lines.append((round(self.t, 2), kind, k)); self.lines, self.t = [], 0.0
        s.speak = s.voice.say
        more = dict(watch=lambda: s.speaking and not s.far(), partly=s.partly) if hasattr(s, "partly") else {}
        s.ears = ears.Ears(s.turn_here, model, whole=True, begins=s.begins, nothing=s.nothing, **more); s.ears.up.wait(20)
        s.near = .08                            # he has said something before
        threading.Thread(target=self.brain, daemon=True).start()

    def event(self, kind, data):
        self.s.on_voice(kind, data)
        if kind == "said" and data["final"]: self.said.append(data["text"])

    def window(self, **m):
        if m["t"] == "speak":
            if m.get("stop"): self.wavs.clear(); self.cut, self.now = self.cut or self.t, None
            else: self.wavs.append((m["n"], as_loud(sound(base64.b64decode(m["wav"])), .1)))

    def brain(self):
        """Thinks for a second and then has its first step. While he may still be talking it thinks already, and starts over when there is more."""
        s = self.s
        while True:
            _, text, _, head = s.jobs.get(); s.terppilot.halted, s.active, since, sure = False, text, time.perf_counter(), head is None
            slow = Fake(start=lambda: None)
            while not sure:
                now, sure = s.all_said(head, text, slow)
                if now != text: text, since = now, time.perf_counter()
            while text:
                time.sleep(max(0, since + THINKS - time.perf_counter()))
                more = s.went_on(head) if head and hasattr(s, "went_on") else None
                if not more: break
                text, since = more, time.perf_counter()
            s.active = None
            if s.terppilot.halted: continue
            if text:
                self.jobs.append((self.t, text))
                if self.answers: self.s.voice.say(self.answers.pop(0))

    def run(self):
        s, mic, begins, last = self.s, np.zeros(RATE * 60, np.float32), {}, .5
        self.starts, self.ends, it = [], [], []
        for who, gap, what in self.script:
            at = last + gap
            if who == "it": it.append((at, what)); last = at; continue
            name = who.split("@")[0]; a = dict(cough=cough, door=door, keys=keys, music=music).get(name, lambda text: say(name, text))(what)
            a = a * (float(who.split("@")[1]) if "@" in who else 1); i = int(at * RATE); mic[i:i + len(a)] += a
            if name != "music": last = at + len(a) / RATE
            if who == "you": self.starts.append(at); self.ends.append(last)
        end = last + self.long; mic += rng.normal(0, .001, len(mic)).astype(np.float32); heard = collections.deque([np.zeros(TICK, np.float32)] * 3); start, quiet, i = time.perf_counter(), 99, 0
        while i * TICK / RATE < end or (self.wavs or self.now) and i * TICK / RATE < 50:
            self.t = i * TICK / RATE
            while it and self.t >= it[0][0]: s.voice.say(it.pop(0)[1])
            if not self.now and self.wavs:
                n, a = self.wavs.popleft(); self.now = [n, a, 0]; s.voice.spoke(n, False)
            out, now = np.zeros(TICK, np.float32), self.now
            if now:
                x = now[1][now[2]:now[2] + TICK]; out[:len(x)] = x; now[2] += TICK
                if now[2] >= len(now[1]) and self.now is now: self.now = None; s.voice.spoke(now[0], True)
            quiet = 0 if np.sqrt(np.mean(out * out)) * 5 > .03 else quiet + 1
            if quiet == 0 and not s.playing: s.playing = time.perf_counter()
            elif quiet > 16 and s.playing: s.playing = 0.0
            heard.append(np.convolve(out, np.ones(4) / 4, "same") * self.echo)       # it comes out of a box, through the room, a tenth of a second later
            s.ears.feed((np.clip(mic[i * TICK:(i + 1) * TICK] + heard.popleft(), -1, 1) * 32767).astype(np.int16).tobytes())
            i += 1; time.sleep(max(0, start + i * TICK / RATE - time.perf_counter()))
        s.state = "over"; s.voice.live = False
        return self


LONG = "The biggest order is from Priya Nair, who wants forty standing mats. After that comes Theo Brandt with twelve monitor arms. The third one is from Grace Hopper, and it is for nine desk lamps. All the others are for five pieces or less."
OFFER = "I found two lamps in the list. Do you want me to delete the second one?"
# name: the script, what has to reach the brain (every group of words in one request, in this order), and more to check
SCENES = dict(
    plain=([("you", 0, "Set the monitor arm to three.")], ["arm three|3"]),
    question=([("you", 0, "What is the biggest order on my screen right now?")], ["biggest order"]),
    pause_the=([("you", 0, "Can you open the |14 calculator for me?")], ["open calculator"]),
    pause_to=([("you", 0, "Set the monitor arm to |16 three.")], ["arm three|3"]),
    pause_long=([("you", 0, "Put a note on the cable tray that says |24 ship by Friday.")], ["note friday"]),
    pause_um=([("you", 0, "Set the monitor arm to, |8 um, |14 three.")], ["arm three|3"]),
    pause_comma=([("you", 0, "I need an order for Ada Lovelace, |9 two brass gears, |9 and make it high priority.")], ["ada gears priority"]),
    pause_think=([("you", 0, "Can you find the email from |10 what is his name |12 Theo Brandt?")], ["email theo"]),
    pause_because=([("you", 0, "Move the meeting to Thursday because |16 Grace is away on Wednesday.")], ["thursday wednesday"]),
    pause_in=([("you", 0, "Look for the invoice in |15 the shared folder.")], ["invoice folder"]),
    pause_story=([("you", 0, "So the shop closes early on Friday. |11 Can you tell Theo to come at noon?")], ["friday noon|12"]),
    ramble=([("you", 0, "I was looking at the orders from last week and there is one from Priya that I do not understand, because she normally wants the same thing every month, and this time she wants forty of them, and they have to be there by Tuesday, which is really soon, "
              "and then there is also the one from Theo that nobody has looked at yet, so what I would like you to do is go through all of them, write down who wants what and by when, put the urgent ones at the top, and then tell me which ones we can not make in time.")], ["priya urgent time"]),
    hold_mid=([("you", 0, "Set the monitor arm to |6 hold on |22 three.")], ["arm three|3"]),
    sec_mid=([("you", 0, "Add an order for |6 give me a second |24 Ada Lovelace, two brass gears.")], ["order ada gears"]),
    cough_alone=([("cough", 0, "")], []),
    cough_mid=([("you", 0, "Set the monitor arm to"), ("cough", .4, ""), ("you", .5, "three.")], ["arm three|3"]),
    cough_after=([("you", 0, "Set the monitor arm to three."), ("cough", .3, "")], ["arm three|3"]),
    door=([("door", 0, ""), ("door", .4, "")], []),
    bump=([("you", 0, "Set the monitor arm to three and then open the calculator for me."), ("door@2.5", -2, ""), ("door@2.5", .6, "")], ["arm three|3 open calculator"]),
    keys=([("keys", 0, "")], []),
    um_alone=([("you", 0, "Um."), ("you", 2.5, "Hmm.")], []),
    music=([("music", 0, "9")], []),
    music_under=([("music@.5", 0, "14"), ("you", 2, "Set the monitor arm to three.")], ["arm three|3"]),
    tv_under=([("tv@.12", 0, "The committee met on Tuesday to talk about the new bridge, and several people from the town came to listen. The mayor said the work would begin in spring, and that the old road will stay open until the summer."), ("you", -9, "Set the monitor arm to three.")], ["arm three|3"]),
    tv_after=([("you", 0, "Set the monitor arm to three."), ("tv@.12", .1, "The committee met on Tuesday to talk about the new bridge, and several people from the town came to listen. The mayor said the work would begin in spring.")], ["arm three|3"]),
    other_far=([("you", 0, "Set the monitor arm to three."), ("other@.12", 2.5, "I told you, it is on the kitchen table next to the bread.")], ["arm three|3"]),
    other_close=([("you", 0, "Hold on a second, somebody is at the door."), ("other", .8, "I told you, it is on the kitchen table."), ("you", .8, "I am back. |12 Set the monitor arm to three.")], ["arm three|3"]),
    echo=([("it", 0, LONG)], [], dict(whole=True)),
    echo_loud=([("it", 0, LONG)], [], dict(whole=True, echo=.4)),
    echo_offer=([("it", 0, OFFER)], [], dict(whole=True, echo=.4)),
    nod_mhm=([("it", 0, LONG), ("you", 2.5, "Mm-hmm.")], [], dict(whole=True)),
    nod_okay=([("it", 0, LONG), ("you", 2.5, "Okay."), ("you", 2.5, "Yeah, right.")], [], dict(whole=True)),
    nod_after=([("it", 0, "The monitor arm is set to three now."), ("you", 4, "Okay, cool.")], []),
    offer_okay=([("it", 0, OFFER), ("you", 6.3, "Okay.")], ["okay|ok"]),
    offer_yes=([("it", 0, OFFER), ("you", 5.2, "Yes.")], ["yes"]),
    cough_it=([("it", 0, LONG), ("cough", 3, "")], [], dict(whole=True)),
    cut=([("it", 0, LONG), ("you", 3, "No wait, I meant the biggest order from last week, not from today.")], ["biggest last week"], dict(cut=1.5)),
    cut_loud=([("it", 0, LONG), ("you", 3, "No wait, I meant the biggest order from last week, not from today.")], ["biggest last week"], dict(cut=1.5, echo=.25)),
    cut_stop=([("it", 0, LONG), ("you", 3, "Stop.")], [], dict(cut=1.5)),
    cut_no=([("it", 0, "I know that nobody has opened the second order since noon, and now it is late. " + LONG), ("you", 2, "No, stop.")], [], dict(cut=1.5)),
    cut_hold=([("it", 0, LONG), ("you", 3, "Hold on. |9 What was the second one?")], ["second"], dict(cut=1.5)),
    cut_shut=([("it", 0, LONG), ("you", 3, "Be quiet.")], [], dict(cut=1.5)),
    cut_ask=([("it", 0, LONG), ("you", 3.5, "What is the biggest order?")], ["what biggest order"], dict(cut=2.5)),
    cut_word=([("it", 0, LONG), ("you", 3, "Show me the one from Grace Hopper instead.")], ["show grace"], dict(cut=1.5)),
)


def judge(name, room, want, whole=False, cut=None, **_):
    wrong, got = [], [" ".join(words.numbers(t)) for _, t in room.jobs]
    if len(got) != len(want): wrong.append(f"{len(got)} requests, not {len(want)}")
    for text, need in zip(got, want):
        lost = [w for w in need.split() if not any(x in text for x in w.split("|"))]
        if lost: wrong.append("lost " + " ".join(lost))
    if whole and room.cut: wrong.append(f"fell silent after {room.cut:.1f} s")
    if cut: 
        if not room.cut: wrong.append("went on talking")
        elif room.cut - room.starts[0] > cut: wrong.append(f"talked over him for {room.cut - room.starts[0]:.1f} s")
    return wrong


NODS = "Mm-hmm.|Mhm|Okay.|Okay, cool.|Yeah, right.|Uh-huh.|Got it.|I see.|All right.|Oh, okay, thanks."
NO_NODS = "Yes.|Yes, do it.|No.|Okay, open it.|Go ahead.|Right side.|Stop.|Cool, now close it.|The right one.|Great question, but why?"
OPEN = "Look for the invoice in|Can you find the email from?|Tell Bob about|Set the arm to|Can you open the?|Put it next to|I need the number of the|Find the email from. What is his name?|Search for a, let me think"
DONE = "Turn it on.|Switch the other one on.|Put it on.|What is this for?|What does it look like?|Zoom in.|Who is it from?|What is this about?|Sign in.|What is his name?|Hop on.|Look at this page. What is that called?|Who should I send it to?|Log me in.|Open the second one."
SAYS = "The biggest order is from Priya Nair, who wants forty standing mats. Do you want me to delete it? Should I do it?"
OWN = [("The biggest order is from free and there.", ""), ("who wants 40 standing mats", ""), ("Do it.", ""), ("Should I do it?", ""), ("No.", "No."), ("Now.", "Now."), ("The biggest order is from Priya Nair who wants a second or... No.", "No."), ("Stop.", "Stop."), ("who wants 40 standing mats stop", "stop"),
       ("The biggest order is from Priya no wait I meant the oldest one", "The biggest order is from Priya no wait I meant the oldest one"), ("Open the calculator.", "Open the calculator."), ("Yes, delete the lamp.", "Yes, delete the lamp."), ("Who is Priya Nair?", "")]


def small():
    """The rules by themselves, without sound."""
    bad = [("a nod", t) for t in NODS.split("|") if not words.is_nod(t)] + [("not a nod", t) for t in NO_NODS.split("|") if words.is_nod(t)]
    bad += [("more is coming", t) for t in OPEN.split("|") if words.settles(t) < 1.8] + [("that was all", t) for t in DONE.split("|") if words.settles(t) >= 1.8]
    bad += [("left of", t, words.not_own(t, SAYS)) for t, want in OWN if words.not_own(t, SAYS) != want]
    bad += [("his question", t) for t in ("Who is Priya Nair?", "What is the biggest order?") if words.not_own(t, SAYS, True) != t]
    for label, text, loud, speaks, want in (("his yes", "Yes, do it.", .08, False, True), ("a yes from the television", "Yes, do it.", .015, False, None), ("its own voice", "Do it.", .08, True, None), ("mhm is no yes", "Mm-hmm.", .08, False, None),
                                            ("okay is no yes", "Okay.", .08, False, None), ("a soft no counts", "No.", .015, False, False), ("its own words and a yes in one", "Should I do it? Yes.", .08, True, None)):
        s, now = session(), time.perf_counter(); s.log, s.push = lambda *a, **k: None, lambda **k: None; s.voice, s.ears = Fake(hush=lambda: False, say=lambda t: None), Fake(level=loud, peak=loud, talking=False)
        s.near, s.speaking, s.saying, p = .08, speaks, SAYS, dict(at=now - 2, put=now - 2, shown=now - 2, yes=None, done=threading.Event()); s.pending = p; s.takes_turn(text, now - 1, now - .3)
        if p["yes"] is not want: bad.append((label, p["yes"]))
    def call(mode="", speaks=False, pending=False):
        s = session(); s.push, s.log, s.mode, s.near, s.speaking, s.saying, s.told = lambda **k: None, lambda *a, **k: None, mode, .08, speaks, SAYS, []
        s.voice = Fake(hush=lambda: False, say=s.told.append, know=lambda t: None); s.pending = dict(at=time.perf_counter() - 9, put=time.perf_counter() - 9, shown=0, yes=None, done=threading.Event()) if pending else None; return s
    def said(s, text, loud):
        now = time.perf_counter(); s.ears = Fake(level=loud, peak=loud, talking=False); return s.takes_turn(text, now - .4, now)
    s = call("hush"); far = said(s, "The mayor said the work would begin in spring.", .015); near = said(s, "The lamps are all sold out now.", .08)
    more = [("quiet, and a television", not far and bool(near))]
    s = call(); more += [("a change from far away", bool(said(s, "Priya actually wants five of those.", .015)))]
    s = call(speaks=True, pending=True); said(s, "Stop.", .015); more += [("a soft stop while it talks", s.pending["yes"] is False)]
    s = call(pending=True); said(s, "Yes, do it.", .015); said(s, "Yes, do it.", .015); more += [("a yes from far away is asked about once", s.pending["yes"] is None and len(s.told) == 1)]
    s = call(); said(s, "Delete the second lamp.", .02); s.pending = dict(at=time.perf_counter() - 9, put=time.perf_counter() - 9, shown=0, yes=None, done=threading.Event()); said(s, "Yes, do it.", .02); more += [("he gave the order from there", s.pending["yes"] is True)]
    s = call(); s.ears = Fake(level=.08, peak=.08, talking=False); s.going, s.piece = app.Head("old"), ("open the calculator", 1.0); s.terppilot.halted = True; s.turn_over("open the calculator", 1.0, 1); more += [("a request right after a stop", s.jobs.qsize() == 1)]
    with open(HERE / "voice/clips/delete.wav", "rb") as f: a = np.concatenate((np.zeros(25 * RATE, np.float32), sound(f.read())))      # a browser gives real silence while nobody talks
    talks = ears.voices(); p = [talks(a[i:i + TICK]) for i in range(0, len(a) - TICK, TICK)] if talks else []
    more += [("the first word after a long quiet", not p or max(p[25 * RATE // TICK:][:9]) > .5)]
    bad += [(label,) for label, good in more if not good]
    pushed, s = [], speech.LocalVoice(lambda *a: None, lambda **k: pushed.append(k)); s.live, was = True, speech.Engine       # he cuts in while the next sentence is still being made
    speech.Engine = lambda name: Fake(wav=lambda line: (time.sleep(.2), b"x")[1]); s.say("This is one long sentence."); time.sleep(.1); s.hush(); time.sleep(.3); speech.Engine = was
    if [k for k in pushed if "wav" in k]: bad.append(("spoke after it was cut off", pushed))
    n = sum(len(x.split("|")) for x in (NODS, NO_NODS, OPEN, DONE)) + len(OWN) + 10 + len(more)
    print(f"{n - len(bad)} of {n} rules", *bad, sep="\n    "); return bad


def main():
    wrong = small() if hasattr(words, "is_nod") else []
    names = [a for a in sys.argv[1:] if a != "-v"] or list(SCENES); model, todo, out, lock = ears.load(), queue.Queue(), {}, threading.Lock()
    for n in names:
        script, want, *more = SCENES[n]; todo.put((n, script, want, more[0] if more else {}))
    spoken = [(who.split("@")[0], what) for n in names for who, _, what in SCENES[n][0] if who.split("@")[0] in ("you", "other", "tv")]
    first = threading.Thread(target=lambda: [say(*x) for x in spoken]); first.start(); first.join()        # all the speech first: Windows' voices belong to one thread
    def worker():
        while True:
            try: n, script, want, more = todo.get_nowait()
            except queue.Empty: return
            room = Room(model, script, echo=more.get("echo", .1))
            room.run(); wrong = judge(n, room, want, **more)
            with lock:
                out[n] = room, wrong
                late = [t - room.ends[-1] for t, _ in room.jobs[-1:] if room.ends]
                print(f"{'ok ' if not wrong else 'BAD'} {n:14}", *(f"{x:.2f} s" for x in late), [t for _, t in room.jobs], *wrong, sep="  ", flush=True)
                if "-v" in sys.argv: print(*room.lines, sep="\n     ")
    crew = [threading.Thread(target=worker) for _ in range(5)]
    [t.start() for t in crew]; [t.join() for t in crew]
    bad = [n for n, (_, w) in out.items() if w]
    print(f"{len(out) - len(bad)} of {len(out)}", "good" if not bad else "good. Not: " + " ".join(bad)); return bool(bad or wrong)


if __name__ == "__main__":
    import os; code = main(); sys.stdout.flush(); os._exit(code)
