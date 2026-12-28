"""Stop, Escape, a second request and an answer at an awkward moment: while the last request is still being wound up, while the voice service hangs, just as a question comes up or goes away.

    python lab/stopping_test.py        the real session with stand-ins for the voice and the hands. No sound, no window, no model
"""
import os, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, native, outside
now, bad = time.perf_counter, []


def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:300], flush=True); ok or bad.append(name)


def until(test, wait=3):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


def session(alone=True, say=None):
    s = app.Session.__new__(app.Session); s.pushed, s.told, s.ran, s.speakers, s.whose = [], [], [], Fake(others=lambda: False, surely=lambda *a: False, theirs=lambda *a: False, above=lambda *a: None, on=False), Fake(doubt=lambda *a: "", clicked=lambda *a: None)
    s.push, s.log, s.ringing, s.logs, s.data = lambda **m: s.pushed.append(m), lambda *a, **k: None, False, Path("."), Path(".")
    s.voice = Fake(say=say or s.told.append, know=lambda t: None, kind="local" if alone else "chatgpt", hush=lambda: None, go_on=lambda: None, sure=True)
    s.terppilot = Fake(coming=lambda: None, has_read=lambda: False, halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False, slow=False), clear=threading.Event(), roll=Fake(on=False, stop=lambda: None), window=None, card={})
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.alone, s.outcome, s.asked, s.asking = outside.Jobs(), None, 0.0, None, "live", 1, alone, None, (0.0, 0.0), threading.Lock()
    s.ears, s.lane = Fake(talking=False, since=0.0, level=.08, peak=.08, sure=None, model=1), threading.RLock()
    s.host = Fake(stop=lambda **k: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, awaits=lambda t: False, addons={}, around=lambda: "", s=s, engaged=False)
    s.desktop, s.quiet, s.moved, s.file, s.last, s.head = Fake(front=0, current=lambda: None), None, 0, None, None, None
    s.forget(); return s


def says(s, text, ago=.4): s.turn_here(text, now() - ago - .5, now() - ago)
def texts(s, kind): return [m.get("text") for m in s.pushed if m["t"] == kind]
def lined(s): return [j[1] for j in list(s.jobs.queue) if j[0] == s.epoch and j[1]]
# A callback already past the listener's last check can arrive on either side of Stop.
for local in (True, False):
    s = session(alone=local)
    s.ears.since, s.ears.hung_up = now(), -1.
    s.ears.feed = lambda data: setattr(s.ears, "hung_up", now())
    deliver = s.turn_here if local else s.here
    before = s.voice_capture()
    s.stop()
    s.jobs.put((s.epoch, "replacement task", [], None))
    for capture in (before, s.voice_capture()):
        deliver("Stop.", before[2], before[2], capture=capture)
    check(f"late Stop cannot cancel a replacement task (local={local})", lined(s) == ["replacement task"], s.pushed)
    s.ears.since = now()
    deliver("Stop.", s.ears.since, now(), capture=s.voice_capture())
    check(f"a fresh Stop cancels it (local={local})", not lined(s), s.pushed)


def switches():
    """A pause after Yes isn't permission to act while a correction is coming."""
    import ears, numpy as np
    from unittest.mock import patch
    loud = np.tile(np.array([.04, -.04], np.float32), ears.FRAME // 2)
    quiet = np.zeros(ears.FRAME, np.float32)
    for start, correction, want, gap in (("Yes.", "cancel that", False, 12), ("Yeah.", "no.", False, 15),
                                         ("Yes.", "cancel that", False, 20), ("Yes.", "", True, 22),
                                         ("Yes.", "no problem.", True, 14), ("No.", "", False, 8), ("Stop.", "", False, 8)):
        s = session()
        at = now() - 8
        p = s.pending = dict(what="Press Send", card={}, done=threading.Event(), at=at, put=at, shown=at, yes=False)
        s.begins = s.nothing = lambda: None
        s.running = lambda text: False       # only an open card, no work or other Stop handler
        s.whose = Fake(doubt=lambda *a: False)
        seen = []
        def read(model, sound, names):
            first = np.any((sound > .035) & (sound < .045))
            second = sound.min() < -.05
            return (start.rstrip(".") + ", " + correction if first else correction) if second else start
        def deliver(text, began, ended, **kw):
            seen.append(text)
            s.settled(text, began, **kw)
        s.turn_here = deliver
        with patch.object(ears, "voices", return_value=lambda frame: 1.), patch.object(ears, "read", read), \
                patch.object(app, "Ears", lambda *a, **k: ears.Ears(*a, model=Fake(), **k)), patch.object(ears.nearby, "shut") as shut:
            finished = threading.Event()
            shut.side_effect = lambda model: finished.set()
            e = s.ears = s.new_ears(dict(voice=dict(use="local"), ears=dict(use="off", device="cpu")))
            e.whose = None
            try:
                frames = [loud] * 12 + [quiet] * gap
                if correction:
                    frames += [1.5 * loud] * 13 + [quiet] * 24
                e.sound.put((now(), np.concatenate(frames)))
            finally:
                e.close()
                done = finished.wait(2)
            check(f"pending {start} after {gap} frames then {correction!r}", done and not e.failed and p["done"].is_set() and p["yes"] is want and len(seen) == 1, (seen, p["yes"], e.failed))


switches()


def asks(s, what="Send the report"):
    out = []; t = threading.Thread(target=lambda: out.append(s.approve(what)), daemon=True); t.start(); until(lambda: s.pending and (s.told or s.pending["put"])); return t, out


# A shortcut name can grow across a breath. Stop still interrupts the pending name.
for verb in ("Open", "Launch"):
    s = session()
    s.active = "Win this game of chess"
    waits = []
    s.later = waits.append
    at = now()
    s.turn_here(verb + " Calculator.", at - 1, at - .25)
    # The next word starts 400 ms after the first phrase. Advance any earlier timer.
    if waits and waits[0] < .15:
        s.turn_over(*s.piece, s.epoch)
    check(verb + ": leave time for the next word", len(waits) == 1 and not lined(s), waits)
    s.turn_here("Plus.", at + .15, at + .45)
    s.turn_over(*s.piece, s.epoch)
    check(verb + ": dispatch only the whole title", [app.reflex.plain(t) for t in lined(s)] == [verb.lower() + " calculator plus"], lined(s))
s = session()
s.later = lambda wait: None
says(s, "Open Calculator.")
says(s, "Stop.", .1)
check("Stop cancels the pending title immediately", not lined(s) and not s.piece[0] and s.epoch == 2, s.pushed)
s = session()
s.later = lambda wait: None
says(s, "Open Calculator.")
s.ears.since, s.ears.hung_up = now(), -1.
s.unheard_title(s.ears, now())
check("an unclear continuation asks again without opening the shorter name", not s.piece[0] and not lined(s) and s.told, s.pushed)


# ---- the last request is done but for the last word about it, and the next one is in line already ----------------------------------------------
for how, stop in (("said", lambda s: says(s, "stop", .1)), ("written down by the voice service", lambda s: s.settled("stop", now() - .1)), ("typed", lambda s: s.written("stop")), ("Stop on the bar", lambda s: s.stop())):
    s = session(alone=how != "written down by the voice service"); s.jobs.put((s.epoch, "send the report to Priya", [], None)); stop(s)
    check(f"stop ({how}) reaches a request that has not begun yet", not lined(s), lined(s))
    check("  and the bar does not go on saying that it works on it", texts(s, "result") and [m["status"] for m in s.pushed if m["t"] == "result"] == ["stopped"], s.pushed)
s = session(); s.stop(); check("with nothing in line a stop reports nothing", not texts(s, "result"), s.pushed)
s = session(); s.jobs.put((s.epoch, "", [], app.Head(""))); s.stop(); check("nor when the brain only read the window for later", not texts(s, "result"), s.pushed)
s = session(); s.active = "open the mail"; s.jobs.put((s.epoch, "send it", [], None)); s.stop(); check("what is being done reports its own end, once", not texts(s, "result") and any(m["t"] == "stopping" for m in s.pushed), s.pushed)
s = session(); s.jobs.put((s.epoch, "send it", [], None)); s.stop(quiet=True); check("the end of a call says nothing about it", not texts(s, "result"), s.pushed)
s = session(); s.terppilot.roll.on = True; s.jobs.put((s.epoch, "open the mail", [], None)); s.settled("stop", now() - .1); check("while a page scrolls by itself, stop is for that", lined(s) == ["open the mail"], lined(s))

# ---- the voice service hangs -----------------------------------------------------------------------------------------------------------------------
gate = threading.Event()
s = session(say=lambda t: gate.wait(6)); s.pending = dict(what="Send", card={}, done=threading.Event(), shown=now(), quick=False, reads=5, yes=False, how="", at=now()); t = now(); s.clicked(True); took = now() - t
check("a click on the card does not wait for the voice, or the whole bar would stand still", took < 1, took); gate.set()
gate = threading.Event(); s = session(say=lambda t: gate.wait(6)); s.active, s.tell_front, s.overdue, s.deaf, s.line, down, was = "send the report", lambda: None, lambda: None, lambda: False, Fake(show=lambda: None), [], native.u
class Keys:
    def __getattr__(self, n): return getattr(was, n)
    def GetAsyncKeyState(self, key): return down.pop() if key == 0x1B and down else 0
s.pending = dict(put=None, asked=1, heard=now() - 2, at=now() - 9, question="Should I?", done=threading.Event(), shown=0, yes=False, how=""); native.u = Keys()
try:
    for f in (s.watch_orders, *filter(None, [getattr(s, "watch_escape", None)])): threading.Thread(target=f, daemon=True).start()
    until(lambda: s.pending["asked"] > 1); down.append(1); time.sleep(.15); down.append(1); check("Escape twice stops it while the voice service does not answer", until(lambda: s.terppilot.halted, 1.5))
finally: gate.set(); time.sleep(.1); native.u = was

gate = threading.Event(); s = session(alone=False, say=lambda t: gate.wait(6)); out = []; threading.Thread(target=lambda: out.append(s.approve("Send the report")), daemon=True).start()
until(lambda: any(m["t"] == "hold" for m in s.pushed)); time.sleep(.1); s.stop(); check("a question that the voice cannot say is over at once when the card is answered", until(lambda: out, 1) == [False] and not s.pending, out); gate.set()

# ---- an answer belongs to the question it was given to ----------------------------------------------------------------------------------------------
s = session(); t, out = asks(s, "Send the report"); old = s.pending["card"]["of"]; s.answer(False, "stop"); t.join(2); s.told.clear(); t, out = asks(s, "Delete the mats")
s.clicked(True, old); time.sleep(.1); check("a click that was still on its way from the card before is no yes to this one", not out and s.pending, out)
s.pending and s.clicked(True, s.pending["card"]["of"]); s.pending and (time.sleep(s.pending["reads"] + .1), s.clicked(True, s.pending["card"]["of"])); t.join(3); check("a click on this one is", out == [True], out)
s = session(); t, out = asks(s, "Send the report"); first = s.pending; first["put"] = now() - 3; second = dict(first, what="Delete the mats", done=threading.Event())
def turns(*a): first["done"].set(); s.pending = second; return ""       # its time is up in the very moment in which he is listened to
s.whose.doubt = turns; s.settled("yes", now() - .5); check("nor is a spoken yes one to the question that comes up while it is weighed", not second["yes"] and not second["done"].is_set(), second["yes"])

def interrupted_answer(how):
    s = session()
    s.voice.hang_up = lambda: None
    at = now() - 2
    p = s.pending = dict(what="Post", item="Hello", question="Post: Hello. Should I?", own="", card={}, final=True, at=at, begun=at, put=at, shown=at, yes=False, done=threading.Event())
    checking, resume, returned = threading.Event(), threading.Event(), threading.Event()
    def verify(*a):
        checking.set()
        return "" if resume.wait(3) else "other"
    def reply():
        s.settled("yes", at + 1)
        returned.set()
    s.whose.doubt = verify
    worker = threading.Thread(target=reply, daemon=True)
    worker.start()
    try:
        paused = checking.wait(2)
        if how == "stop":
            s.stop()
        elif how == "repeat":
            s.repeating(p, again=True)                # same words and same card, asked a second time
            s.turn = []
            s.pause("yes", at + 1, 0, s.speech_cut)
            check("the first pause timer cannot answer the repeat", not p["done"].is_set() and p["put"] is None, p)
        else:
            s.finish("connection dropped", kept=True)
        if how in ("repeat", "reconnect"):
            s.state = "live"
            s.on_voice("said", dict(text=p["question"], final=True))
            check(how + ": the new reading has its own time", p["put"] and p["put"] > at + 1, p["put"])
    finally:
        resume.set()
        worker.join(2)
    check(how + ": the old yes is discarded", paused and returned.is_set() and not p["yes"] and p["done"].is_set() == (how == "stop"), p)
    if how in ("repeat", "reconnect"):
        s.settled("yes", at + 1)
        check(how + ": the old words are too early even after the repeat", not p["done"].is_set(), p)
        s.settled("yes" if how == "reconnect" else "no", now() + .1)
        check(how + ": a fresh answer counts", p["done"].is_set() and p["yes"] == (how == "reconnect"), p)

for how in ("drop", "stop", "repeat", "reconnect"):
    interrupted_answer(how)

s = session(); s.host.addons["gaming"] = stream = Fake(on_air=False)
t, out = asks(s); p = s.pending; p.update(put=now() - 2, final=True)
def starts_streaming(*a):
    stream.on_air = True
    return False
s.played = starts_streaming
s.settled("yes", now())
check("streaming starts while checking playback: this still takes a click", not p["done"].is_set() and p["card"].get("press") == "live", p)
s.settled("no", now()); t.join(2)
check("a spoken no still counts while live", out == [False], out)

# ---- a request, and a question of the job before it comes up before he is done ------------------------------------------------------------------------
def between(answer, text="Open the invoice folder"):
    s = session(); s.active = "send the report"; says(s, text, .1); t, out = asks(s); time.sleep(2.5); early = lined(s)
    s.pending["put"] = now() - 2; answer(s); t.join(3); s.active = None; until(lambda: lined(s), 2); return early, lined(s), out
early, late, out = between(lambda s: says(s, "yes", .1)); check("what he had asked for waits behind the question, and is done after it", not early and late == ["Open the invoice folder"] and out == [True], (early, late, out))
early, late, out = between(lambda s: says(s, "no", .1)); check("after a no as well", late == ["Open the invoice folder"] and out == [False], (early, late, out))
early, late, out = between(lambda s: says(s, "stop", .1)); check("a stop drops both", not late and out == [False], (early, late, out))
early, late, out = between(lambda s: s.answer(False, "click"), "yes"); check("a yes from before the question is neither an answer nor a request", not late and out == [False], (early, late, out))

def lent(s, ask="Run the tests"):
    s.outside = Fake(now=None)
    out, gone = [], threading.Event(); threading.Thread(target=lambda: out.append(s.wanted(ask, "", "Codex", gone=gone, once=True)), daemon=True).start(); until(lambda: s.pending); return out
s = session(); says(s, "Open the invoice folder", .1); out = lent(s); check("a question of another program, which can wait, does not hold up what he had just asked for himself", until(lambda: lined(s), 4) == ["Open the invoice folder"] and until(lambda: out, 1) == [None], (lined(s), out))
s = session(); s.wants_else = lambda text: False; says(s, "Open the invoice folder", .1); lent(s); s.head = head = app.Head("Open the invoice folder"); s.terppilot.coming = lambda: dict(do="click", id=1)
end, n = now() + 2.5, threading.active_count()
while now() < end: s.rested(head); time.sleep(.01)
check("while a question is open and the brain has its first step, the wait is one timer and not a new one with every look", threading.active_count() - n < 6, threading.active_count() - n); s.epoch += 1

# ---- two listeners write down the same stop, the slower one a second later ----------------------------------------------------------------------------
for name, late_ in (("a whole phrase", lambda s, at: s.settled("stop", at)), ("a stop with a new request", lambda s, at: s.called_off("cancel that and open the mail", at))):
    s = session(alone=False); s.jobs.put((s.epoch, "send the report to Priya", [], None)); began = now() - .3; s.here("stop", began, now() - .1); gone = not lined(s)
    s.terppilot.halted, s.active, epoch = False, "open the mail", s.epoch; late_(s, began + .1); check(f"the same stop, written down once more, does not end the request after it ({name})", gone and s.epoch == epoch and not s.terppilot.halted, (gone, s.epoch, epoch))

print(f"{len(bad)} failed" if bad else "All good.", flush=True); os._exit(bool(bad))
