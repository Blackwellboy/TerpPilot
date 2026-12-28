"""Beside a screen reader, and a yes with one key or a resting mouse, without a window: when TerpPilot is silent, which spoken yes counts, and what the one key does.
The session is the real one without a brain; the screen reader and how loud it is are made up.
    python lab/access_test.py"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, sys, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("TERPPILOT_LAB", "access")          # before access.py is loaded: no key of this PC is taken
import access, app, count, narrate, native, tongue
OUT = Path(SCRATCH + "/access-test"); shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
good = bad = 0; B = access.beside; now = time.perf_counter


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def until(ok, wait=5):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.005)
    return ok()


def setup(**f):
    access.wants.update(dict(reader="auto", answer="usual", pace=2, press="F9"), **f); B.name, B.talks, B.heard, B.near = "", False, -1e9, True


class Call(app.Session):
    """The real asking, speaking and listening for an answer, in a call."""
    def __init__(self):
        self.asking, self.pending, self.state, self.mode, self.sent, self.terppilot = threading.Lock(), None, "live", "", [], types.SimpleNamespace(card=None, window=None, roll=types.SimpleNamespace(on=False), halted=False)
        self.data, self.answered, self.outside, self.host = OUT, 0.0, types.SimpleNamespace(now=None), types.SimpleNamespace(heard=lambda t: None, addons={}, busy=lambda: False)
        self.last, self.speaking, self.saying, self.spoke, self.stilled, self.recent, self.over, self.active, self.alone, self.said, self.knows = None, False, "", 0, 0, [], 0, None, True, [], []
        self.ears = types.SimpleNamespace(sound=object(), since=now(), hung_up=-1.)
        self.news, self.his = [], 0.0; self.turns, self.agreed = 0, (-9.0, -1); self.voice = types.SimpleNamespace(say=self.said.append, know=self.knows.append, sure=False, kind="chatgpt")
    def push(self, **m): self.sent.append(m)
    def log(self, *_, **__): pass
    def rung(self, *_): return False
    def running(self, _): return False
    def secret(self, _): return False
    def shown(self, kind): return [m for m in self.sent if m["t"] == kind]


def ask(s, *a):
    s.sent.clear(); s.said.clear(); s.pending = None; s.agreed = (-9.0, -1); got = []; t = threading.Thread(target=lambda: got.append(s.approve(*(a or ("Press Send", "")))), daemon=True); t.start(); until(lambda: s.pending and s.shown("hold") and (s.said or access.reads())); time.sleep(.02); s.pending["reads"] = 0; return t, got          # each question is a moment of its own, and he has had the time to read it


def yes(s, text="yes"): s.settled(text, now()); time.sleep(.02)


def silent():
    setup(); s = Call(); s.speak("It is four."); check("no screen reader: the voice talks, as always", s.said == ["It is four."] and not s.shown("said"))
    B.name = "NVDA"; s = Call(); s.tell("It is four."); check("NVDA runs: the voice is silent and the words are there at once, whole", not s.said and s.shown("said") == [dict(t="said", text="It is four.", final=True)], (s.said, s.sent))
    check("the live voice is told what he heard", len(s.knows) == 1 and "It is four." in s.knows[0]); time.sleep(5.3); check("and it is not said once more after five seconds", len(s.shown("said")) == 1 and not s.said, s.sent)
    t, got = ask(s); check("a question: the card has it, and nobody says it a second time", not s.said and not s.shown("said") and s.pending["put"] and "Send" in s.saying, (s.said, s.sent)); s.answer(False, "click"); t.join(3); check("a no is a no", got == [False])
    setup(reader="voice"); B.name = "NVDA"; s = Call(); s.speak("It is four."); check("\"Terp talks\": the voice talks", s.said == ["It is four."] and access.mode() == "voice")
    setup(); B.name = "NVDA"; s = Call(); n = narrate.Narrate(types.SimpleNamespace(s=s, data=OUT)); n.waiting = [("Opened Outlook", True), ("Clicked Save", False)]; n.catch_up()
    check("every step out loud: the steps go to the reader too, and the voice does not talk into it", not s.said and [m["text"] for m in s.shown("said")] == ["Opened Outlook, clicked Save, which did not work."], (s.said, s.sent))
    k, pushed = count.Count.__new__(count.Count), []; k.on, k.ending, k.lock, k.unsaid, k.host, k.voice = True, False, threading.RLock(), {}, types.SimpleNamespace(s=s, push=lambda **m: pushed.append(m)), s.voice
    k.say("Blue mugs, fourteen."); check("counting out loud: the reader says it back, and not a voice of its own", not s.said and pushed == [dict(t="saying", text="Blue mugs, fourteen.")], (s.said, pushed)); setup(); k.say("Six."); check("without a reader the voice does", s.said == ["Six."] and len(pushed) == 1, (s.said, pushed))
    setup(); s = Call(); n.host.s, n.waiting = s, [("Opened Outlook", True)]; n.catch_up(); check("without a reader the voice says them", s.said == ["[read] Opened Outlook."] and not s.shown("said"), (s.said, s.sent))
    setup(reader="off"); B.name = "NVDA"; check("off: nothing is different", access.mode() == "" and not access.slow())
    setup(reader="text"); check("a reader I do not know: chosen by hand it holds all the same", access.reads())


def counts():
    s = Call(); setup(); t, got = ask(s); s.pending["put"] = s.pending["at"]; yes(s); t.join(3); check("the usual way a spoken yes counts", got == [True], got)
    for reply in ("yes?", "yes？", "yes؟", "yes\u037e", "yes‽", "yes⁇", "yes⁈", "yes⁉", "yes﹖", "yes❓", "go ahead？"):
        t, got = ask(s)
        s.pending["put"] = s.pending["at"]
        yes(s, reply)
        check(f"{reply} leaves the approval open", t.is_alive() and not got and s.pending and not s.pending["done"].is_set(), got)
        if s.pending:
            s.answer(False, "stop")
        t.join(1)
    t, got = ask(s); s.pending["put"] = s.pending["at"]; yes(s, "Yes!"); t.join(3)
    check("a clear affirmative still approves", got == [True], got)
    for name, more in (("one key", dict(answer="key")), ("the resting mouse", dict(answer="rest"))):
        setup(**more); t, got = ask(s); s.pending["put"] = s.pending["at"]; n = len(s.said); yes(s); yes(s, "yes, do it"); check(f"{name}: a spoken yes does not count, and he hears why", t.is_alive() and len(s.said) == n + 2 and "count" in s.said[-1], s.said)
        for _ in range(4): yes(s)
        check("three times at most", len(s.said) == n + 3, s.said); yes(s, "no"); t.join(3); check("a spoken no does", got == [False], got)
    def reader(text, heard, near=True, **more):
        setup(**more); B.name, B.near = "NVDA", near; t, got = ask(s); B.heard = heard(); yes(s, text); t.join(.2); open_ = t.is_alive(); s.pending and s.answer(False, "click"); t.join(3); return got, open_
    got, open_ = reader("yes", now); check("the reader is still talking: that yes may be its own", got == [False] and open_ and "screen reader" in s.shown("said")[-1]["text"], (got, s.sent))
    got, open_ = reader("yes, do it", lambda: -1e9); check("nobody can tell when it talks: no spoken yes", got == [False] and open_ and "Alt + Y" in s.shown("said")[-1]["text"], (got, s.sent))
    got, open_ = reader("no", now); check("a no counts, whoever said it", got == [False] and not open_)
    class Playing(app.Speakers): others = lambda self, back=8.0: True          # speakers.py hears that somebody talks, but not who
    Call.speakers = Playing()
    for near in (True, False):
        got, open_ = reader("yes", now, near=near); check(f"somebody was heard from this PC a moment ago, {'on loudspeakers' if near else 'on headphones'}: no spoken yes, and it names the keys and not a click", got == [False] and open_ and "click" not in s.shown("said")[-1]["text"] and s.shown("hold")[0]["press"], (got, s.sent))
    check("a no counts all the same", reader("no", now) == ([False], False)); setup(); t, got = ask(s); s.pending["put"] = s.pending["at"]; yes(s); check("no reader: it needs a click, as always", t.is_alive() and "needs a click" in s.said[-1], s.said); s.answer(False, "click"); t.join(3); del Call.speakers
    got, open_ = reader("yes", now, near=False); check("with headphones the microphone hears only him", got == [True], got)
    setup(); B.name = "NVDA"; t, got = ask(s); B.heard = now(); time.sleep(.3); yes(s); t.join(3); check("it has read the question and is quiet: his yes counts", got == [True], got)
    setup(reader="off"); B.name = "NVDA"; t, got = ask(s); s.pending["put"] = s.pending["at"]; yes(s); check("switched off, but it runs and nobody can tell when it talks: no spoken yes either", t.is_alive()); s.answer(False, "click"); t.join(3)
    setup(reader="text"); tongue.use("de"); s.speak(access.doubt(now(), now())); check("in his language", "Screenreader" in s.shown("said")[-1]["text"], s.sent[-1:]); tongue.use("en")


def waits():
    """How long a question stays open, with a clock that runs faster."""
    real, spent = threading.Event, []
    class Fast(real):
        def wait(self, t=None): spent.append(t); return super().wait(.002)
    app.threading.Event = Fast; locked, native.locked, access.PATIENCE = native.locked, lambda: False, .4
    try:
        for name, more, longer in (("usual", {}, False), ("buttons or keys", dict(answer="buttons"), False), ("one key", dict(answer="key"), True), ("beside a reader", dict(reader="text"), True)):
            setup(**more); s = Call(); spent.clear(); t = now(); r = s.approve("Press Send", ""); check(f"{name}: no answer is a no{', after a longer wait' if longer else ''}", r is False and (now() - t > .35) is longer and s.pending is None, (r, now() - t))
        native.locked = lambda: True; t = now(); r = s.approve("Press Send", ""); check("behind the lock screen in a call it is not longer", r is False and now() - t < .3, now() - t)
    finally: app.threading.Event, native.locked, access.PATIENCE = real, locked, 600


def key():
    setup(answer="key"); s, made = Call(), []; P = access.Press; access.Press = lambda *a: made.append(P(*a)) or made[-1]
    t, got = ask(s); until(lambda: made and made[0].id); card = s.shown("hold")[0]; native.u.PostThreadMessageW(made[0].id, 0x312, 8, 0)
    check("the key goes to the bar, with the number of this question", until(lambda: s.shown("onekey")) and s.shown("onekey") == [dict(t="onekey", of=card["of"])], s.sent); check("and is no answer by itself: the bar knows which one is marked", t.is_alive()); s.answer(True, "click"); t.join(3)
    made[0].join(2); check("answered: the key is given back", got == [True] and not made[0].is_alive()); t, got = ask(s); check("the next question has another number", s.shown("hold")[0]["of"] != card["of"])
    register, access.register = access.register, lambda keys: False; s.answer(False, "click"); t.join(3); t, got = ask(s); check("another program owns the key: the bar is told", until(lambda: s.shown("onekey")) and s.shown("onekey")[0]["lost"] is True, s.sent); s.answer(False, "click"); t.join(3)
    server = app.Server(port=47691, logs=OUT / "calls"); pushed = []; server.push = lambda **m: pushed.append(m); server.set(press="F7"); check("settings: a key that is taken stays with the other program", server.settings["press"] == "F9" and any(m["t"] == "note" and "F7" in m["text"] for m in pushed), pushed[:2])
    access.register = register; access.Press = P; server.set(press="F7", pace=4, answer="key"); check("one that is free is kept, and holds at once", access.wants["press"] == "F7" and access.wants["pace"] == 4 and json.loads((OUT / "settings.json").read_text())["answer"] == "key", access.wants)
    server.set(press="a"); server.set(press="Space"); server.set(pace=0); server.set(answer="always"); server.set(reader=3); check("a letter, a pace of nothing and a way that is not there are refused", (access.wants["press"], access.wants["pace"], access.wants["answer"], access.wants["reader"]) == ("F7", 4, "key", "auto"), access.wants)
    buttons(server)
    (OUT / "settings.json").write_text(json.dumps(dict(press="b", pace=99, answer="rest"))); setup(); server = app.Server(port=47691, logs=OUT / "calls"); check("a file with nonsense in it: only what is right is used", (access.wants["press"], access.wants["pace"], access.wants["answer"]) == ("F9", 2, "rest"), access.wants)


def buttons(server):
    server.set(answer="buttons"); setup(); server = app.Server(port=47691, logs=OUT / "calls")
    check("buttons or keys survives a restart without taking a switch key", access.wants["answer"] == "buttons" and not access.slow())
    server.push = lambda **m: None
    server.session = s = Call(); t, got = ask(s); p = s.pending; p["put"] = p["at"]; began = now()
    server.set(answer="usual"); s.settled("yes", began); s.clicked(True, "previous"); s.clicked(True)
    check("relaxing the setting cannot admit buffered speech, a stale click or an untagged one", not p["done"].is_set() and p["card"].get("manual"))
    s.clicked(True, p["card"]["of"]); t.join(2); check("this card's click counts", got == [True] and p["how"] == "click")
    t, got = ask(s); s.pending["put"] = s.pending["at"]; yes(s); t.join(2); check("spoken yes works again on the next question", got == [True])
    for choice in ("buttons", "key", "rest"):
        t, got = ask(s); p = s.pending; p["put"] = p["at"]
        def switch(*_):
            server.set(answer=choice)
            server.set(answer="usual")
        s.whose = types.SimpleNamespace(doubt=switch)
        yes(s); check(f"{choice}: a switch during speaker verification bars the in-flight yes", p["card"].get("manual") and not p["done"].is_set())
        yes(s, "no"); t.join(2); check("the voice can still decline", got == [False])
    server.set(answer="buttons"); t, got = ask(s); s.pending.update(put=None, full=False); yes(s, "no"); t.join(2)
    check("a spoken no need not wait for the question to finish", got == [False])
    server.set(answer="rest"); t, got = ask(s)
    card = s.pending["card"]; original, pending = card["of"], card["dwell"]
    server.set(answer="buttons"); s.clicked(True, pending)
    server.set(answer="rest"); s.clicked(True, pending)
    check("a delayed hover cannot approve after switching away and back", card["dwell"] != pending and not s.pending["done"].is_set())
    s.clicked(True, card["dwell"]); t.join(2)
    check("a fresh hover can approve the same card", got == [True] and card["of"] == original)
    t, got = ask(s); card = s.pending["card"]; pending = card["dwell"]
    server.set(pace=3); s.clicked(True, pending)
    check("the old, shorter hover does not count at a new pace", not s.pending["done"].is_set())
    server.set(answer="buttons"); s.clicked(True, card["of"]); t.join(2)
    check("a physical click still counts after turning off hover", got == [True])


def watching():
    setup(); names, sent, loud, live = {1: "explorer.exe", 2: "notepad.exe"}, [], [False], [True]; asked = []
    access.running, access.called = lambda: list(names), lambda p: asked.append(p) or names[p]; access.loud = lambda pids: ((lambda: loud[0]), True)
    w = access.Watch(lambda **m: sent.append(m), lambda: live[0], threading.Event()); w.turn(0); check("none runs: nothing is said", not sent and not B.name)
    names[3] = "nvda.exe"; w.turn(1); check("looked up every three seconds, not more", not B.name); w.turn(4); check("NVDA starts: he is told once, and the windows as well", B.name == "NVDA" and [m["t"] for m in sent] == ["access", "shell", "note"] and sent[0]["mode"] == "text" and sent[1]["on"] is True, sent); check("only new programs are asked for their name", asked == [1, 2, 3], asked)
    sent.clear(); loud[0] = True; w.turn(4.1); check("it talks: the microphone rests", [m["shut"] for m in sent] == [True], sent); loud[0] = False; w.turn(4.2); check("a short pause in its words changes nothing", len(sent) == 1); time.sleep(.45); w.turn(4.7); check("it is quiet: the microphone is open again", [m["shut"] for m in sent] == [True, False], sent)
    access.loud = lambda pids: ((lambda: loud[0]), False); sent.clear(); w.turn(8); loud[0] = True; w.turn(8.1); check("on headphones the microphone stays open", [(m["talks"], m["shut"]) for m in sent] == [(True, False)], sent); live[0] = False; w.turn(8.2); check("no call: nothing is measured", not B.talks and w.meter is None)
    live[0] = True; access.loud = lambda pids: 1 / 0; sent.clear(); over = threading.Event(); w = access.Watch(lambda **m: sent.append(m), lambda: True, over); w.start(); time.sleep(.6); check("the sound service fails: the watch goes on, and the microphone is open", w.is_alive() and not B.talks); over.set()
    names.pop(3); w.turn(1e9); check("it is closed: Terp talks again", B.name == "" and access.mode() == "" and sent[-1]["on"] is False, sent[-2:])


def real():
    """What this PC says itself: only looked at."""
    import importlib; importlib.reload(access); t = now(); pids = access.running(); first = {p: access.called(p) for p in pids}; took = now() - t; t = now(); access.running(); again = now() - t
    print(f"  {len(pids)} programs: {1000 * took:.0f} ms the first time, {1000 * again:.1f} ms every three seconds after that"); check("this program is found among them", "python.exe" in first[os.getpid()], first.get(os.getpid()))
    try: meter, near = access.loud([os.getpid()]); check("and it cannot be heard", meter() is False and near in (True, False), near)
    except Exception as e: print("  no sound on this PC:", repr(e)[:80])


setup(); silent(); counts(); waits(); key(); watching(); real()
print(f"{good}/{good + bad}", flush=True); os._exit(bad > 0 or not good)
