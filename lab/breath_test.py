"""How long is he waited for? No longer than needed after a whole sentence, longer after one that lacks something, and as long as he is used to.

    python lab/breath_test.py        no sound, no model, no window. Seconds
"""
import sys, threading, time
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, pauses_test, reflex, tongue, turns_test, words

WHOLE = "Send the invoice to Karen.|Send Karen the invoice.|Rename the file to budget draft.|Actually, make it blue.|Set a ten minute timer.|Put it next to the logo.|Tell Omar the keys are under the mat.|Remind me to water the plants.|What time is it?|Which one is cheaper?|Close the browser when the download is done.|If it rains, tell me.|Show me what you have.|Merge the pull request.|Switch the windows.|Turn the page.|Put these two windows side by side.|Send the reply now.|Call me when you can.|Until when can I hand in my expenses?"
LACK = "Send the invoice.|Rename the file.|Move the second card.|Put the meeting with Omar.|Tell Omar.|Tell Omar. The keys are|Remind me tomorrow.|Reply to Karen.|Write an email to Louise.|Add milk. Eggs.|Book the room.|If the price is under fifty.|I think we should|How many people|Which of these?|Post it with the caption,|Find the photo that|Search for a hotel near|Set the alarm before|Put the red card in|Move the card by"
AS_EVER = {"Look for the invoice in": 1.8, "Set the arm to": 3.0, "The mats arrived": 1.4, "I want five of those": .5, "No, not that one": .45, "Stop": .7, "Is there a train?": .5}
good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)

bad = [(t, words.patience(t)) for t in WHOLE.split("|") if words.patience(t) > .1]; check("a whole sentence", not bad, bad)
bad = [(t, words.patience(t)) for t in LACK.split("|") if words.patience(t) < 1.1]; check("something has to follow", not bad, bad)
bad = [(t, words.patience(t)) for t, s in AS_EVER.items() if abs(words.patience(t) - s) > .01]; check("the others as ever", not bad, bad)
# ---- cut off or kept waiting: he stops in the middle of a sentence that sounds whole, or his whole sentence ends with a word like "on" ----
CUT_OFF = "Tell Bob I'm|Check whether|Open the file that I|Open the document I was|Close everything except|Show me the emails from last|Open the, you know,|Send it to, hmm|Remind me tomorrow to call|Make the text a bit more|Text mom that I'll be|Write down that the meeting is|What I want is|Can you|Could you please|What should I|Why does it|How do I|Let me know when|Can you tell me why|Tell Ann I'm in|What are you going to|What is the capital of|Put it on the"
KEPT_WAITING = "Close the tab I'm on.|Open the project we talked about.|Show me what you're working on.|Open the page I was looking at.|What is this for|What are you looking for|What's the weather like|What does it look like|Who are they talking to|What is it made of|Fill it in.|Click on About.|Tell me why.|Make it a bit bigger.|Remind me to call Tom.|What did he say?|Can you help me?|Let me know when it's done.|Scroll down until you find it.|Play World War I|Take me to the ER"
soonest = lambda t: .05 if reflex.shaped(reflex.gist(t)) and turns_test.app.shortcut_ended(t) else words.patience(t)
bad = [(t, soonest(t)) for t in CUT_OFF.split("|") if soonest(t) < 1.1]; check("he is not cut off", not bad, bad)
bad = [(t, soonest(t)) for t in KEPT_WAITING.split("|") if soonest(t) > .5]; check("he is not kept waiting", not bad, bad)
bad = [(t[:12], round(s, 2)) for t in ("you know ", "the my ", "what i ", "the file i ", "fill it ", "until you ", "why do i ") for a in [time.perf_counter()] for _ in [words.patience(t * (3000 // len(t)))] for s in [time.perf_counter() - a] if s > .5]; check("a very long text costs little", not bad, bad)
tongue.use("de"); check("another language as ever", words.patience("Schick Karen die Rechnung") == words.settles("Schick Karen die Rechnung"), ""); tongue.use("en")
check("a model for the sound", (words.patience("The mats arrived", .9), words.patience("Send it to Karen.", .1), words.patience("Set the arm to", .99)) == (.1, 1.4, 3.0))
unfinished = LACK.split("|") + ["Move this file", "Actually, move this file.", "Would you mind", "Open Notes, ", "Play a song by", "Play music by",
                                "Can you play music by?", "Who is listening to music by", "What if I sort by?",
                                "Who is the person sitting by", "Who is that girl standing by?", "Who is the man playing music by", "Who is that playing music by",
                                "Turn it op by", "Turn the heat op", "Turn the wolume don when", "Turn the volume down if"]
bad = [(t, score, words.patience(t, score)) for t in unfinished for score in (.1, .5, .9) if words.patience(t, score) < max(1.1, words.patience(t))]
check("even a confident end cannot shorten an unfinished request", not bad, bad)
check("a doubtful end can still extend the pause", words.patience("Send the invoice", .1) == 1.4)
for t in ("Who is this song by?", "Who’s it by?", "Who was this written by?", "Who are these paintings by?", "Who is the person sitting by the window?",
          "Who was the song produced by?", "When is it due by?", "When do you need it by?",
          "What should I sort by?", "Play a song by Adele.", "Actually, make it blue."):
    check(t + " is complete", words.patience(t) <= .5 and words.patience(t, .9) == .1)


def listener():
    """Drive the microphone callback and its timers in order, without a worker taking the queued jobs."""
    s = turns_test.session()
    s.voice = Fake(kind="local", hush=lambda: None, go_on=lambda: None)
    s.ears = Fake(talking=True, level=.08, peak=.08, sure=.99)
    s.ringing = False
    s.push = s.log = lambda *a, **k: None
    s.waits = []
    s.later = s.waits.append
    return s


for text, score in (("Send the invoice", .9), ("Move this file", .5), ("Post it with the caption,", .9), ("The total looks wrong,", None),
                    ("Who is the person sitting by", .99)):
    s, now = listener(), time.perf_counter()
    s.ears.sure = score
    s.turn_here(text, now - 1, now)
    s.ears.talking = False
    s.terppilot.coming = lambda: {"do": "click"}
    due = s.rested(s.head)
    check(text + " waits on both the timer and a ready first step", s.waits[-1] >= 1.1 and due and due >= now + .25 + 1.1, (s.waits, due and due - now))

for text, wait in (("Open Notes,", 1.1), ("Click Send,", 1.1), ("Open Notes.", .75), ("Next tab", .05),
                   ("Back to the page before", .05), ("turn it op", .05), ("turn the wolume don", .05), ("Could you turn it op?", .05),
                   ("Turn it op,", 1.1), ("Go back to the page before,", 1.1), ("Open the page before", 1.1)):
    s, now = listener(), time.perf_counter()
    with patch.object(turns_test.app, "time", wraps=time) as clock:
        clock.perf_counter.return_value = now
        s.turn_here(text, now - 1, now)
    check(text + " has the right short-command timer", s.waits == [wait + words.extra()] and s.jobs.empty(), s.waits)

# Recognition already consumed part or all of the title extension window.
for lag, wait in ((.4, .35), (.8, .05)):
    s, now = listener(), time.perf_counter()
    with patch.object(turns_test.app, "time", wraps=time) as clock:
        clock.perf_counter.return_value = now + lag
        s.turn_here("Open Notes.", now - 1, now)
    check("recognition delay counts toward the launch wait", len(s.waits) == 1 and abs(s.waits[0] - wait - words.extra()) < 1e-6 and s.jobs.empty(), s.waits)

s, now = listener(), time.perf_counter()
s.turn_here("Who is the person sitting by", now - 2, now - 1)
first = (*s.piece, s.epoch)
s.turn_here("the window?", now - .2, now)
s.ears.talking = False
s.turn_over(*first)
check("the first timer cannot split the question", s.piece[0] == "Who is the person sitting by the window?", s.piece)

s, now, lines = listener(), time.perf_counter(), []
s.mode, s.dictation = "dictate", Fake(on=True, model=None, add=lines.append)
s.turn_here("Play a song by", now - 1, now)
check("dictation goes straight to the writer", lines == ["Play a song by"] and not s.waits and s.jobs.empty(), lines)


desk = Fake(has=lambda name: name == "notes", seen={}, elsewhere=lambda *a: None)
for lead in ("I want you", "Can you", "How about", "I want you.", "Can you?", "How about?"):
    s, now = listener(), time.perf_counter()
    s.turn_here(lead, now - 4, now - 3)
    check(lead + " waits without planning", s.jobs.empty() and not s.head and s.waits and s.waits[-1] > 2, s.waits)
    with patch.object(turns_test.app, "time", wraps=time) as clock:
        clock.perf_counter.return_value = now
        s.turn_here("Open Notes.", now - 1, now)
    s.ears.talking = False
    s.turn_over(lead, now - 3, s.epoch)             # the old timer cannot finish the new words
    check(lead + " keeps the launch extension window", s.jobs.empty() and s.waits[-1] == .75 + words.extra(), s.waits)
    s.turn_over(*s.piece, s.epoch)
    job = s.jobs.get_nowait() if not s.jobs.empty() else None
    hit = job and reflex.find(job[1], None, desktop=desk)
    check(lead + " opens Notes once", hit and (hit.kind, hit.value) == ("app", "notes") and s.jobs.empty(), job)

for last in ("", "Stop", "Cancel"):
    s, now = listener(), time.perf_counter()
    s.turn_here("Can you", now - 4, now - 3)
    if last:
        s.turn_here(last, now - 1, now)
    s.ears.talking = False
    s.turn_over("Can you", now - 3, s.epoch)
    check((last or "Silence") + " discards an unfinished request", not s.piece[0] and s.jobs.empty(), s.piece)

for first, literal in (("Go to Apple Music", False), ("Message Sam that", True)):
    s, now, last = listener(), time.perf_counter(), "And shut it down."
    s.going = Fake(begun=False, text=first, added="", ended=now - 2)
    s.turn_here(last, now - 1, now)
    s.ears.talking = False
    s.turn_over(*s.piece, s.epoch)
    if literal:
        check("the end of a message stays in the message", s.going.added == last and s.jobs.empty(), s.going)
    else:
        check("the close waits for the open to finish", not s.going.added and s.jobs.qsize() == 1 and s.jobs.get_nowait()[1] == last, s.going)
    s = listener()
    s.alone, s.going = False, Fake(text=first, added="", ended=now - 2)
    check("voice service continuation after " + first, s.adds(last, now - 1, now) == literal and s.going.added == (last if literal else ""), s.going)
    for fragment in ("I want you", "And shut it."):
        s = listener()
        s.alone, s.going = False, Fake(text=first, added="", ended=now - 2)
        attached = s.adds(fragment, now - 1, now)
        check(fragment + " belongs only to a message, not " + first if not literal else first + " keeps " + fragment,
              attached == literal and s.going.added == (fragment if literal else ""), s.going)
        s = listener()
        s.going = Fake(begun=False, text=first, added="", ended=now - 2)
        s.turn_here(fragment, now - 1, now)
        s.ears.talking = False
        s.turn_over(*s.piece, s.epoch)
        check(first + " with a local pause on " + fragment, s.jobs.empty() and s.going.added == (fragment if literal else ""), s.going)

for lead, last in (("And shut it.", "Down."), ("I want you.", "To shut it down.")):
    s, now = listener(), time.perf_counter()
    s.turn_here(lead, now - 4, now - 3)
    check(lead + " has not reached the planner", s.jobs.empty() and not s.head, s.piece)
    s.turn_here(last, now - 1, now)
    s.ears.talking = False
    s.turn_over(*s.piece, s.epoch)
    job = s.jobs.get_nowait() if not s.jobs.empty() else None
    check(lead + " " + last + " uses the verified close path once", job and words.SHUT_IT.fullmatch(job[1]) and job[3] is None and s.jobs.empty(), job)
check("extra words do not ask for a close", not words.SHUT_IT.fullmatch(words.continued("And shut it.", "Down the street.")))


def typed_stop():
    for first in ("And shut it.", "And shut it down.", "Open Notes."):
        s, now = listener(), time.perf_counter()
        s.voice_app = object()                     # the previous verified opening
        s.turn_here(first, now - .6, now - .1)
        timer = (*s.piece, s.epoch)
        check(first + " can still be stopped before its timer fires", s.waiting() and s.jobs.empty(), s.piece)
        s.written("Stop")
        s.ears.talking = False
        s.turn_over(*timer)
        check("typed Stop discards " + first, s.state == "live" and not s.waiting() and not s.piece[0] and s.voice_app is None and s.jobs.empty(), s.piece)
        if first == "And shut it.":
            s.turn_here("Down.", now + 1, now + 1.5)
            check("the next words cannot complete a cancelled close", s.piece[0] == "Down.", s.piece)

    s, now = listener(), time.perf_counter()
    s.turn_here("And shut it down.", now - .6, now)
    s.ears.talking = False
    s.beside = lambda text: s.written("Stop")       # the timer has just handed off the words
    s.turn_over(*s.piece, s.epoch)
    check("typed Stop in the handoff still wins", s.jobs.empty() and not s.waiting())

    s, now = listener(), time.perf_counter()
    s.voice_app, epoch = object(), s.epoch
    s.turn_here("Can you?", now - 9, now - 8)
    s.ears.talking = False
    s.turn_over(*s.piece, epoch)
    check("an expired lead is no work", not s.at_work() and s.jobs.empty())
    s.written("Stop")
    check("idle Stop forgets the opening without interrupting the call", s.voice_app is None and s.epoch == epoch and s.state == "live" and not s.terppilot.halted)
    s.turn_here("Open Notes.", now - .6, now)
    s.turn_over(*s.piece, s.epoch)
    check("a fresh request still reaches the queue once", s.jobs.qsize() == 1 and s.jobs.get_nowait()[1] == "Open Notes." and not s.waiting())

    s = listener()
    s.alone, s.piece = False, ("And shut it.", now)
    check("a service transcript alone is not a pending local timer", not s.waiting() and not s.at_work())


typed_stop()


def service_stop():
    """The PC can hear both sides of a pause even when only the service heard Stop."""
    def call():
        s = listener()
        s.alone, s.voice.kind, s.ears.talking = False, "chatgpt", False
        s.speakers = Fake(theirs=lambda *a: False, surely=lambda *a: False)
        return s

    for gap in (.1, 1.):
        for source in ("typed", "service", "PC", "no Stop"):
            s, now = call(), time.perf_counter()
            epoch, lead = s.epoch, "And shut it."
            # Both gaps fit inside the split-close window. The shorter one
            # also exercises the ordinary joining of consecutive phrases.
            stop = now - .7 - gap
            s.here(lead, stop - gap - .6, stop - gap)
            held = s.piece[0] == lead and not s.at_work()
            if source == "typed":
                s.written("Stop")
            elif source == "service":
                s.on_voice("heard", dict(text="Stop.", final=True))
            elif source == "PC":
                s.here("Stop.", stop, stop + .3)
            idle = s.epoch == epoch and not s.terppilot.halted and s.state == "live" and s.jobs.empty() and not s.head
            before = s.piece[0]
            s.here("Down.", now - .4, now)
            joined = words.SHUT_IT.fullmatch(s.piece[0])
            right = joined if source == "no Stop" else not before and s.piece[0] == "Down."
            check(f"service close with {source}, {gap:g}s gaps", held and idle and right, (before, s.piece, idle))

    s, now = call(), time.perf_counter()
    s.here("And shut it.", now - .6, now)
    s.settled("Stop.", now - 2)
    check("an old Stop does not retire the next phrase", s.piece[0] == "And shut it.", s.piece)
    s.active = "job"
    s.written("Stop")
    check("stopping an active service job discards the older lead too", not s.piece[0] and s.terppilot.halted, s.piece)

    s, now = call(), time.perf_counter()
    s.going = Fake(text="Message Sam that", added="", ended=now - 1)
    s.here("And shut it.", now - .6, now)
    check("the service keeps a literal fragment in the message",
          s.going.added == "And shut it." and not s.piece[0] and s.jobs.empty(), s.going)


service_stop()


for first, lead, last in (("Message Sam that", "I want you", "to shut it down"), ("Message Sam that", "I want you.", "To shut it down."),
                          ("Go to Apple Music", "I want you", "to shut it down"), ("Message Sam that", "I want you", "Stop")):
    s, now, stopped = listener(), time.perf_counter(), []
    s.stop = lambda **kw: stopped.append(True)
    s.active = None if lead.endswith(".") else first   # also before work on the message begins
    s.going = Fake(begun=bool(s.active), text=first, added="", ended=now - 4.4)
    s.turn_here(lead, now - 2.1, now - 1)
    s.turn_here(last, now - .8, now)      # only the first phrase began near enough to the message
    s.ears.talking = False
    s.turn_over(lead, now - 1, s.epoch)
    if s.piece[0]:
        s.turn_over(*s.piece, s.epoch)
    if last == "Stop":
        check("Stop interrupts a paused message", stopped == [True] and not s.piece[0] and not s.going.added and s.jobs.empty())
    elif first == "Message Sam that":
        check(lead + " stays in the message", s.going.added == lead + " " + last and not stopped and s.jobs.empty(), s.going)
    else:
        job = s.jobs.get_nowait() if not s.jobs.empty() else None
        check("outside a message the same words still close promptly", job and job[1] == "shut it down" and job[3] is None
              and s.waits[-1] <= .5 + words.extra() and not s.going.added and not stopped and s.jobs.empty(), (job, s.waits))


def timed(name, once):
    """A busy PC runs everything late, so what is measured in tenths of a second gets three tries."""
    for _ in range(3):
        ok, seen = once()
        if ok: break
    check(name, ok, seen)


def call(**more):
    """A call with the local voice and the real planner loop. closed: when his request was."""
    c = pauses_test.Call(("zzz", "zzz"), "local", **more); c.closed = lambda: [t for t, kind, _ in c.log if kind == "heard"]; c.zero = time.perf_counter(); return c
def says(c, text, pause=0.0):
    """He said it a quarter of a second ago, after so many seconds of quiet."""
    time.sleep(pause); now = time.perf_counter(); c.s.turn_here(text, now - .26, now - .25); return now - c.zero

for think, least, most in ((.05, .05, .35), (2.0, .4, .7)):       # the brain is ready, or not: then closing it would win nothing
    def once():
        c = call(think=think); at = says(c, "Send the invoice to Karen."); time.sleep(.9); c.s.state = "over"; return c.closed() and least < c.closed()[0] - at < most, c.log
    timed(f"closed when that helps, {think} s", once)
def once():
    c = call(); says(c, "Send the invoice."); says(c, "To Karen.", .8); time.sleep(.9); c.s.state = "over"; return [k["text"] for _, kind, k in c.log if kind == "heard"] == ["Send the invoice. To Karen."], c.log
timed("waits for the rest", once)
def once():
    c = pauses_test.Call(("Send the invoice.", "To Karen."), "local", think=.07, pace=.03)
    c.s.ears.sure = .9
    c.play(.8, long=.3)
    return [(step, goal) for _, step, goal in c.did] == [(2, "Send the invoice. To Karen.")], c.did
timed("a confident ending and a ready planner still act only once on both halves", once)
c = call(think=3.0); says(c, "Look for the invoice in"); c.s.stop(); says(c, "Open the calculator.")
check("Stop during a pause: the next request begins with its own words", c.s.piece[0] == "Open the calculator.", c.s.piece); c.s.state = "over"

def slow_speaker(before):
    """He always stops for a second in the middle. Closed after the first half, or did it wait?"""
    c = call(think=3.0); c.s.breaths.extend(before); says(c, "Copy the first three rows."); time.sleep(.8); c.s.ears.talking = True; time.sleep(.2); says(c, "into a new sheet."); c.s.ears.talking = False; time.sleep(1.3)
    c.s.state = "over"; return [k["text"] for _, kind, k in c.log if kind == "heard"], list(c.s.breaths)
def once():
    one = slow_speaker([]); two = slow_speaker(one[1] + [0.0]); three = slow_speaker(one[1] + [0.0] + two[1][-1:]); return [len(x[0]) for x in (one, two, three)] == [2, 2, 1] and three[0][0].endswith("into a new sheet."), (one, two, three)
timed("used to his pauses after two of them", once)
c = call(); [c.s.breaths.append(x) for x in (0, 0, .9, 0, 0)]; check("one long pause changes nothing", c.s.slowly() <= 0, c.s.breaths); c.s.state = "over"

for name, step, soon in (("the brain knows what to do about it", '{"do":"click","id":1}', True), ("it only has an answer", '{"do":"answer","say":"I see."}', False)):
    def once():
        c = call(); feed = c.terppilot.brain; feed.ask = lambda prompt, tell, picture=None, step=step: (time.sleep(.2), tell(step + "\n"), dict(final="", text=""))[2]
        at = says(c, "The total in the last row looks wrong."); time.sleep(1.9); wait = c.closed()[0] - at if c.closed() else 9; c.s.state = "over"; return .6 < wait < 1.0 if soon else 1.3 < wait < 1.9, (wait, c.log)
    timed(name, once)

ears.read, ears.voices, got, given = lambda model, sound, likely=None: "Open it", lambda: None, [], []       # the place for that model: it gets the phrase, and its word is there with the text
for judge, want in ((lambda sound: (given.append(len(sound)), .8)[1], .8), (lambda sound: 1 / 0, None)):
    e = ears.Ears(lambda *a: got.append(e.sure), Fake(), whole=True, ending=judge); e.up.wait(5); noise = np.random.default_rng(1).normal(0, .1, 16000); sound = np.concatenate((np.zeros(8000), noise, np.zeros(16000)))
    e.feed((sound * 32767).clip(-32768, 32767).astype(np.int16).tobytes()); time.sleep(.6); check("the ears ask it" if want else "it breaks, and he is heard all the same", got == [want] and (not want or given and 16000 < given[0] < 24000), (got, given, e.failed)); got.clear(); e.close()

def room(*parts, late=0):
    """What the ears take for one phrase each, in seconds of sound. parts: seconds and loudness. Everything above a whisper is a voice here, noticed so many frames late."""
    seen, run = [], [0]; rng = np.random.default_rng(2)
    def talks(frame): run[0] = run[0] + 1 if np.abs(frame).mean() > .004 else 0; return float(run[0] > late)
    ears.voices, ears.read = lambda: talks, lambda model, sound, likely=None: (seen.append(len(sound) / 16000), "Open it")[1]
    said = []; e = ears.Ears(lambda *a: said.append(seen[-1]), Fake(), whole=True); e.up.wait(5); a = np.concatenate([rng.normal(0, 1, int(s * 16000)) * loud for s, loud in ((1, 0), *parts, (.6, 0))])
    e.feed((a * 32767).clip(-32768, 32767).astype(np.int16).tobytes()); e.sound.put(None); end = time.time() + 5
    while not e.sound.empty() and time.time() < end: time.sleep(.01)
    time.sleep(.2); return said
r = room((1.5, .1), (6, .04)); check("a television goes on behind him: his request is over all the same", len(r) == 2 and r[0] < 3.8, r)
r = room((1.5, .1), (.8, .05)); check("he says the end softly: that is his as well", len(r) == 1 and r[0] > 2.3, r)
r = room((1.5, .1), (.8, .05), (.5, .1), (.8, .05), (.5, .1)); check("softly in between, and it stays one", len(r) == 1, r)
r = room((.4, .1), (1.3, .045), (.2, .08), (1.3, .045)); check("one loud word first, and the long rest at half of it stays one sentence", len(r) == 1 and r[0] > 3.2, r)
r = room((.4, .1), (4, .055)); check("a shout, and then he talks on far softer: that may become two, but nothing of it is lost", len(r) < 3 and sum(r) > 4.4, r)
r = room((.6, .1), (4, .055)); check("the first words are nearly twice as loud as the rest: one sentence", len(r) == 1 and r[0] > 4.4, r)
r = room((1.5, .1), late=8); check("he is noticed late, and his first sound is there", len(r) == 1 and r[0] > 1.6, r)

def odd_mic(*parts, vad=None, offset=0.0, piece=512, tail=b""):
    """What a strange microphone delivers. parts: seconds and loudness. When each phrase began and ended after the first sample, by the clock of this PC, and how loud it was."""
    seen, clock, real, rng = [], [0.0], ears.time, np.random.default_rng(4); ears.voices, ears.read = lambda: vad, lambda model, sound, likely=None: "Open it"
    ears.time = Fake(perf_counter=lambda: clock[0], sleep=time.sleep)
    try:
        e = ears.Ears(lambda text, began, ended: seen.append((round(began, 2), round(ended, 2), round(e.level, 4))), Fake(), whole=True); e.up.wait(5); a = np.concatenate([rng.normal(0, 1, int(s * 16000)) * loud for s, loud in parts]) + offset
        a = (a * 32767).clip(-32768, 32767).astype(np.int16)
        for i in range(0, len(a), piece): clock[0] = min(i + piece, len(a)) / 16000; e.feed(a[i:i + piece].tobytes() + tail)
        e.sound.put(None); end = time.time() + 5
        while not e.sound.empty() and time.time() < end: time.sleep(.01)
        time.sleep(.2); return seen
    finally: ears.time = real
near = lambda r, *want: len(r) == len(want) and all(abs(x - y) < .07 for got, (b, e) in zip(r, want) for x, y in ((got[0], b), (got[1], e)))
SAYS = (1, .0005), (1.5, .08), (1, .0005)
plain = odd_mic(*SAYS); check("a plain microphone: from his first sound to his last", near(plain, (1, 2.5)), plain)
r = odd_mic(*SAYS, offset=.1); check("a microphone with a constant offset: heard the same, and as loud", near(r, (1, 2.5)) and abs(r[0][2] - plain[0][2]) < .002, r)
r = odd_mic(*SAYS, piece=8000); check("half a second arrives in one piece: he said it no later", near(r, (1, 2.5)), r)
r = odd_mic(*SAYS, tail=b"\0"); check("half a number at the end of each piece: heard all the same", near(r, (1, 2.5)), r)
voice = lambda frame: float(frame.std() > .0006)
r = odd_mic((1, .0001), (.6, .004), (.6, .0012), (.4, .004), (.6, .0012), (1, .0001), vad=voice); check("a very quiet microphone: his soft words belong to it, and it stays one", near(r, (1, 3.2)), r)
r = odd_mic((1, .0001), (2, .0012), (1, .0001), vad=voice); check("only something as faint as that: nobody speaks to it", not r, r)
r = odd_mic((1, .0001), (1.5, .08), (2, .0012), vad=voice); check("something faint behind a normal voice does not hold it up", near(r, (1, 2.5)), r)
def gone(*_): raise RuntimeError("CUDA failed with error unknown")        # after a sleep, on a PC that has only the model for the graphics card
had, ears.read, ears.load, over = (ears.read, ears.load), gone, gone, []; e = ears.Ears(lambda *a: over.append("heard"), Fake(), whole=True, nothing=lambda: over.append("nothing")); e.up.wait(5)
for i in range(0, len(sound), 512): e.feed((sound[i:i + 512] * 32767).clip(-32768, 32767).astype(np.int16).tobytes())
end = time.time() + 5
while time.time() < end and (e.model or e.talking): time.sleep(.01)
check("the model is gone in the middle of a sentence: he does not count as talking for ever", (e.model, e.talking, over) == (None, False, ["nothing"]), (e.model, e.talking, over)); ears.read, ears.load = had

def hung_up(late=False):
    """He hangs up, or the line drops, in the middle of a sentence: no quiet comes after it, the microphone is just gone."""
    was, ears.read, heard = ears.read, lambda model, sound, likely=None: str(round(len(sound) / 16000, 1)), []        # what it hears is how long it was
    if late:
        reading, back, read = threading.Event(), threading.Event(), ears.read
        ears.read = lambda *a: (reading.set(), back.wait(5), read(*a))[-1]
    c = call(); s = c.s; s.ears = e = ears.Ears(lambda text, *t: heard.append((s.state, float(text))), Fake(), whole=True, nothing=lambda: None); e.up.wait(5); talk, calm = ((x * 32767).astype(np.int16) for x in (noise[:12800], np.zeros(8000)))
    s.stop, s.push, s.log, s.file, s.dictation, s.voice, s.speakers, s.wake = lambda **k: None, lambda **k: None, lambda *a, **k: None, None, Fake(on=False), Fake(hang_up=lambda: None), Fake(clean=lambda data: data), None
    s.desktop.eager, s.held = False, 0.0
    def mic(*what):
        for x in np.array_split(np.concatenate(what), 9): s.sound(x.tobytes())
        time.sleep(.4)
    s.state = "live"; mic(calm, talk)
    if late: s.sound(calm.tobytes()); blocked = reading.wait(3)
    before = e.talking; s.finish("he hung up")
    if late: s.state = "live"; back.set()        # the last words of the old call come back only now
    time.sleep(.4); after = e.talking
    s.state = "live"; mic(talk, calm); s.state = "over"; e.close(); ears.read = was; new = [n for state, n in heard if state == "live"]
    return (not late or blocked) and before and not after and len(new) == 1 and new[0] < 1.4, (before, after, heard)
timed("he hangs up in the middle of a sentence: it is not the beginning of the next call", hung_up)
timed("the next call opens before his last words come back: only the new words count", lambda: hung_up(True))

def stopped(typed=False):
    """Stop interrupts a read even before the first transcript. Only the next breath gets through."""
    reading, back, fresh = threading.Event(), threading.Event(), threading.Event()
    was, heard, s = ears.read, [], listener() if typed else call().s
    def read(*a):
        if reading.is_set():
            return "fresh"
        reading.set()
        back.wait(5)
        return "old"
    def deliver(text, *t):
        heard.append(text)
        if text == "fresh":
            fresh.set()
    ears.read = read
    s.ears = e = ears.Ears(deliver, Fake(), whole=True, want=dict(use="auto", device="auto"))
    try:
        chunk = (sound * 32767).clip(-32768, 32767).astype(np.int16).tobytes()
        e.up.wait(3)
        e.feed(chunk)
        blocked = reading.wait(3)
        epoch = s.epoch
        if typed:
            s.written("Stop")
        else:
            s.stop()
        e.feed(chunk)
        back.set()
        check(("Typed " if typed else "") + "Stop while reading: only the new request reaches this same call",
              blocked and fresh.wait(3) and s.state == "live" and heard == ["fresh"], heard)
        if typed:
            check("a typed Stop before the first transcript keeps the idle call", s.epoch == epoch and not s.terppilot.halted and s.jobs.empty(), s.epoch)
    finally:
        back.set()
        e.close()
        s.state, ears.read = "over", was
stopped()
stopped(typed=True)

def delivering(stage):
    """Stop after recognition but before local playback checks or the final handoff to the planner return."""
    s, sent, blocked, back = call().s, [], threading.Event(), threading.Event()
    def hold(*a):
        blocked.set()
        back.wait(5)
        return False
    s.jobs.put = sent.append
    text, at = "Open the calculator.", time.perf_counter()
    if stage == "playback":
        s.played = hold
        deliver = lambda: s.turn_here(text, at - .5, at)
    else:
        s.beside, s.piece = hold, (text, at)
        deliver = lambda: s.turn_over(text, at, s.epoch)
    returned = threading.Event()
    worker = threading.Thread(target=lambda: (deliver(), returned.set()), daemon=True)
    worker.start()
    paused = blocked.wait(3)
    s.stop()
    back.set()
    worker.join(3)
    check("Stop during " + stage + ": no old request enters the new queue", paused and returned.is_set() and not s.piece[0] and not sent, (s.piece, sent))
    s.state = "over"
delivering("playback")
delivering("handoff")

c = call(think=.05); c.s.ears.sure = .1; at = says(c, "The total looks wrong."); time.sleep(.9); check("the sound says that more is coming", not c.closed(), c.log); c.s.state = "over"

print(f"{sum(good)} of {len(good)}", "breath: all good" if all(good) else "good"); sys.stdout.flush(); __import__("os")._exit(not all(good))
