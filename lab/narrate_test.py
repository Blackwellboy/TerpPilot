"""What it says about itself: the last answer again, the rest of one he cut off, what it did, what is on the screen, and every step out loud.

    python lab/narrate_test.py                                      no window, no model, no sound: the real session, voice and hands-on loop, with a brain that is a script
    TERPPILOT_LAB=NAME python lab/aside.py lab/narrate_test.py real    what is on the screen, on a practice page and in a practice window
"""
from here import LAB, ROOT, SCRATCH
import io, json, os, queue, re, shutil, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, gaming, host, pilot, narrate, native, reflex, speech, tongue
from pilot import TerpPilot
HOME = Path(SCRATCH + "/steps")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def until(ok, wait=6):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.005)
    return ok()


class Stub(speech.Reader):
    title, least = "stub", 0
    def sound(self, text): return speech.np.zeros(400, speech.np.int16) if hasattr(speech, "np") else __import__("numpy").zeros(400, "int16"), 16000


class Script:                       # the brain: it writes what the test tells it, and every question to it is counted
    long, slow = 10 ** 9, False
    def __init__(self): self.lines, self.asked, self.told = [], 0, []
    def ask(self, prompt, on_text=None, picture=None):
        self.asked += 1; self.told.append(prompt)
        if not self.lines: raise RuntimeError("the model was needed")
        text = "\n".join(map(json.dumps, self.lines.pop(0))) + "\n"
        on_text and on_text(text); return text
    def drop(self): return False


native.u.IsWindow = lambda h: True              # the window below is only made up, and it is there all the time


class Shop:
    """An app with an order in it. What is pressed and set really changes it."""
    def __init__(self):
        w = self.w = pilot.Window(None, 1, 1); w.title, w.app, w.options, w.snapshot = "Order Desk", "orders.exe", {3: ["Low", "High"]}, "s"
        row = lambda role, label, **k: dict(role=role, label=label, enabled=True, **k)
        w.rows = {1: row("Edit", "Customer", value="Maya", focused=True), 2: row("Edit", "Password", value="hunter2", is_password=True), 3: row("ComboBox", "Priority", value="Low"), 4: row("Edit", "Item", value=""), 5: row("Button", "Add"),
                  6: row("Button", "Refresh"), 7: row("Button", "Delete order"), 8: row("TitleBar", "Order Desk"), 9: row("Button", "Close", parent_index=8), 10: row("Button", "Print list")}
        w.labels, self.did = ["Ready", "Three orders wait for you today. The oldest is from Monday."], []
        w.read = lambda: (setattr(w, "text", "\n".join([f"{r['label']}\n{r.get('value') or ''}" for r in w.rows.values()] + w.labels)), w)[1]
        w.read()

    def call(self, what, **k):
        at = int(str(k.get("element_token", "s:0")).split(":")[1])
        if what == "set_value": self.w.rows[at]["value"] = k["value"]
        if what == "click": self.did.append(self.w.rows[at]["label"]); self.w.labels[0] = f"{len(self.did)} done: {self.did[-1]}"
        return dict(ok=True, ms=1, text="", data={})


class Call:
    """A whole call without a window: the real session, planner loop, voice and add-on. The window plays what it is sent, as far as `plays` says."""
    def __init__(self, steps=False):
        self.shop, self.pushed, self.logs, self.plays, self.sounds = Shop(), [], [], True, queue.Queue(); threading.Thread(target=self.window, daemon=True).start()
        s = self.s = app.Session.__new__(app.Session); s.data, s.alone, s.state, s.epoch, s.hush, s.goes_on, s.ringing = HOME, True, "live", 1, False, False, False
        HOME.mkdir(parents=True, exist_ok=True); (HOME / "settings.json").write_text(json.dumps(dict(steps=steps)), "utf-8")
        s.jobs, s.pending, s.answered, s.active, s.lane, s.asking, s.outcome, s.asked = queue.Queue(), None, 0.0, None, threading.RLock(), threading.Lock(), None, (0.0, 0.0)
        s.quiet, s.moved, s.file, s.last, s.tell_front, s.head, s.goals, s.odd = None, 0, None, None, lambda: None, None, 0, {}
        s.push, s.log, s.hands = self.push, lambda kind, **k: self.logs.append((kind, k)), self.shop; s.ears = Fake(talking=False, level=.08, peak=.08, up=threading.Event())
        fresh = lambda: (setattr(self.shop.w, "hasty", False), self.shop.w)[1]          # the real one gives a new one every time
        s.desktop = Fake(current=fresh, numbers={}, front=None, windows=lambda: [], describe=lambda w=None: "", allowed=lambda p: False, open=None, seen={}, rolling=lambda: False, known=lambda w: fresh(), more=None)
        s.forget(); s.near = .08; self.brain = Script(); s.timers, s.memory = Fake(list=[], ringing=[]), Fake(told=lambda step: "")
        s.terppilot = TerpPilot(self.shop, self.brain, s.approve, s.on_step); s.host = s.terppilot.host = host.Host(s); self.n = s.host.addons["narrate"] = narrate.Narrate(s.host)
        s.names = lambda: []; s.refresh = lambda: None; s.look_on = lambda epoch: None
        speech.choose = lambda *_: Stub(); self.v = s.voice = speech.LocalVoice(s.on_voice, self.push); s.voice.start("")
        reflex.EXTRA[:] = [s.host.shaped]; threading.Thread(target=s.work, daemon=True).start()

    def push(self, **m):
        self.pushed.append(m)
        if m["t"] == "say steps": (HOME / "settings.json").write_text(json.dumps(dict(steps=m["on"])), "utf-8")
        if m.get("wav") and self.plays: self.sounds.put(m["n"])

    def window(self):               # plays one after the other, as the real one does
        while True: n = self.sounds.get(); self.v.spoke(n, False); time.sleep(.01); self.v.spoke(n, True)

    def hears(self, text):          # he says it, and this PC's ears wrote it down
        now = time.perf_counter(); self.s.turn_here(text, now - .4, now)

    spoken = property(lambda self: [k["text"] for kind, k in self.logs if kind == "said"])

    def ask(self, text, *turns, wait=15):
        """One request. What was said about it, and how often the brain was asked."""
        self.brain.lines, had, asked, results = [list(t) for t in turns], len(self.spoken), self.brain.asked, sum(m["t"] == "result" for m in self.pushed)
        self.s.stilled = 0.0            # it has been quiet for a while, so nobody takes his words for an echo of its own
        self.hears(text); until(lambda: sum(m["t"] == "result" for m in self.pushed) > results, wait)
        until(lambda: len(self.spoken) > had or self.v.saying, .6); until(lambda: not self.v.saying and not self.n.busy_ and not self.s.speaking, 5); time.sleep(.1)
        return self.spoken[had:], self.brain.asked - asked

    def close(self): self.s.state = "over"; self.n.close(); self.v.hang_up()


done = lambda say="ok": dict(do="done", say=say)
FOUR = "The shop opens at nine. It closes at six. On Sunday it is closed. Parking is free."


def phrases():
    c = Call(); q = lambda text: (c.s.host.quick(text, c.shop.w) or {}).get("act")
    for text in ("What did you just do?", "Hey Terp, what have you done?", "what did you change", "What was the last thing you did?", "What did you do just now?", "What have you changed just now, please?"): check(f"what it did: {text}", q(text) == "did", q(text))
    for text in ("What is on the screen?", "what's on my screen right now", "Tell me what is on the screen, please", "describe this window"): check(f"what is there: {text}", q(text) == "screen", q(text))
    for text in ("where is the cursor", "What is focused?", "which box am I in"): check(f"the keyboard: {text}", q(text) == "focus", q(text))
    check("nothing was said yet, so there is nothing to say again or go on with", q("say that again") is q("go on") is None, (q("say that again"), q("go on")))
    c.s.lastly, c.s.rest = "It is raining.", dict(at=time.time(), text="Take a coat.", after="")
    for text in ("Say that again.", "say that again please", "What did you say?", "What did you say just now?", "What did you say now, please?", "Repeat that", "Sorry, I didn't catch that", "Come again?"): check(f"again: {text}", q(text) == "again", q(text))
    for text in ("Go on.", "continue", "Keep going, please", "what were you saying?", "Tell me the rest", "Finish your sentence"): check(f"the rest: {text}", q(text) == "on", q(text))
    for text in ("say the word again", "go on YouTube", "continue the video", "what did you do with the file", "what is on the menu", "what did he say", "repeat the song", "go ahead", "say every word", "what is on the screen of my phone", "what does the screen say about parking", "describe the picture", "stop saying that"):
        check(f"not for here: {text}", q(text) is None, q(text))
    c.shop.w.rows[11] = dict(role="Button", label="Continue", enabled=True); check("a button called Continue: that word presses it, and the others still go on", q("continue") is None and q("keep going") == "on", (q("continue"), q("keep going"))); c.shop.w.rows.pop(11)
    c.s.saying = "Do you want me to open the map?"; check("it said something else since: go on is about that, and the rest still has words of its own", q("go on") is None and q("tell me the rest") == "on", (q("go on"), q("tell me the rest"))); c.s.saying = ""
    c.s.rest["at"] -= 1000; check("what he cut off long ago is over", q("go on") is None, q("go on"))
    for text, on in (("say every step out loud", True), ("Read out each step", None), ("read each step", None), ("read each step out loud", True), ("say each step you take", True), ("stop saying every step", False), ("Don't read the steps out loud", False)):
        step = c.s.host.quick(text, c.shop.w) or {}; check(f"the switch: {text}", step.get("on") is on, step)
    was = tongue.code
    try:
        for code, again, on in (("es", "Repite eso", "Qué decías"), ("de", "Sag das nochmal", "Rede weiter"), ("fr", "Répète ça", "Dis-moi la suite"), ("pt", "Repete isso", "Conta o resto"), ("it", "Cosa hai detto?", "Dimmi il resto")):
            tongue.use(code) if hasattr(tongue, "use") else setattr(tongue, "code", code); c.s.rest = dict(at=time.time(), text="x", after="")
            check(f"in {code}", (q(again), q(on)) == ("again", "on"), (q(again), q(on), tongue.en(again), tongue.en(on)))
    finally: tongue.use(was) if hasattr(tongue, "use") else setattr(tongue, "code", was)
    c.s.terppilot.guest = Fake(risk=lambda *a: None); check("another program gets none of it", not any(q(t) for t in ("say that again", "what did you just do", "say every step out loud", "what is on the screen")))
    try: c.n.serve(dict(do="narrate", act="did"), None); check("  not even by the step itself", False)
    except RuntimeError: check("  not even by the step itself", True)
    c.close()


def cut():
    c = Call(); c.plays = False; c.s.speak(FOUR)
    check("all four sentences arrived before the interruption", until(lambda: sum(bool(m.get("wav")) for m in c.pushed) >= 4))
    n = [m["n"] for m in c.pushed if m.get("wav")]
    check("one clip for each sentence, in order", len(n) == 4 and n == [line[0] for line in c.v.saying], n)
    check("the stand-in read it", isinstance(c.v.engine, Stub), type(c.v.engine).__name__)
    c.v.spoke(n[0], False); c.v.spoke(n[0], True); c.v.spoke(n[1], False); c.v.spoke(n[1], True); c.v.spoke(n[2], False); c.v.paused(n[2], .3); c.hears("stop")
    line = c.s.recent[-2] if c.s.recent[-1][0] == "user" else c.s.recent[-1]
    check("cut off in sentence 3 of 4: what the brain is told ends where he stopped hearing it", line[1].startswith("The shop opens at nine. It closes at six. [The user cut in") and '"On Sunday it is closed. Parking is free."' in line[1], c.s.recent)
    c.plays = True; had = c.brain.asked; said, asked = c.ask("Go on.")
    check("go on: the two he missed, and no model", " ".join(said) == "On Sunday it is closed. Parking is free." and asked == 0, (said, asked))
    said, asked = c.ask("go on", [dict(do="answer", say="There is no more.")]); check("once more: nothing is left, so the brain hears it", asked == 1 and said == ["There is no more."], (said, asked)); heard = c.brain.told[-1]; check("  and the brain is told where he cut in", "cut in here and did not hear" in heard and "On Sunday" in heard, heard[-900:])
    said, asked = c.ask("say that again"); check("say that again: the last answer, and no model", said == ["There is no more."] and asked == 0, (said, asked))

    c.plays = False; c.s.speak("Alone here. And gone."); until(lambda: len(c.v.saying) == 2 and c.pushed[-1].get("wav")); c.hears("stop"); check("cut off before the first word: all of it is still to be said", c.s.rest and c.s.rest["text"] == "Alone here. And gone.", c.s.rest)
    c.s.speak("One is here. Two."); until(lambda: c.pushed[-1].get("wav")); k = c.v.saying[-1][0]; c.v.spoke(k - 1, True); c.v.spoke(k, False); c.v.paused(k, .95); c.s.rest = None; c.hears("stop")
    check("he cut in on the very last word: he heard it, so nothing is left", c.s.rest is None and c.s.recent[-2][1] == "One is here. Two.", (c.s.rest, c.s.recent[-3:]))
    c.plays = False; c.s.speak("Old one. Old two."); until(lambda: len(c.v.saying) == 2 and c.pushed[-1].get("wav")); c.hears("stop"); c.plays = True; old = c.s.rest["text"]
    add = c.v.flow(); add("New one. "); until(lambda: c.v.saying, 1); until(lambda: not c.v.saying); c.v.hush(); c.s.speak("New one. New two."); check("cut off while the next one was being written: only the end of that one is left", old == "Old one. Old two." and c.s.rest["text"] == "New two.", (old, c.s.rest))
    c.plays = False; tale = " ".join(f"word{n}" for n in range(150)) + "."; c.s.speak(tale); until(lambda: c.pushed[-1].get("wav")); k = c.v.saying[-1][0]; c.v.spoke(k, False); c.v.paused(k, .9); c.hears("stop"); check("the last tenth of a sentence of 150 words is not its last word", c.s.rest["text"] == tale, c.s.rest); c.plays = True
    c.s.rest = dict(at=time.time(), text="a", after=""); c.s.lastly = "b"; c.n.done.append(dict(at=time.time(), goal="g", steps=[("x", True)], status="done", say=""))
    c.n.forget(time.time() - 60); check("forget the last minute: what it did is gone as well", not c.n.done)
    c.close()


def private():
    """His notifications may be said again, and still stand in no log and reach no brain."""
    s = Fake(hush=False, state="live", mode=False, terppilot=Fake())
    n = narrate.Narrate(Fake(s=s))
    n.on, n.busy_ = lambda: True, True         # inspect the queue without starting speech
    n.stepped("Opened Notes", True)
    copied = "Clover quartz terrace"
    host.Host.private(n.host)
    n.stepped("Typed " + copied, False)
    n.noted("Put what I copied in Notes", dict(status="stopped", say=copied))
    s.hush = False                          # another call, with its own log
    check("private progress keeps the failure but never repeats the clipboard", "Opened Notes" in n.did() and not n.done[-1]["steps"][-1][1] and copied not in str((n.waiting, n.done, n.did())))

    c = Call(); s = c.s; s.file = io.StringIO(); keep = s.log; s.log = lambda kind, **k: (keep(kind, **k), app.Session.log(s, kind, **k))
    words_ = "Priya wrote: the spare key is under the blue flowerpot. Tom wrote: dinner moved to Thursday evening."
    c.plays = False; s.host.quote(words_, secret=True); until(lambda: any(m.get("wav") for m in c.pushed)); ids = [m["n"] for m in c.pushed if m.get("wav")]
    c.v.spoke(ids[0], False); c.v.spoke(ids[0], True); c.hears("stop"); time.sleep(.2); c.plays = True
    check("cut off, the brain is not given them", not any("flowerpot" in t or "Thursday" in t for _, t in s.recent), s.recent)
    s.secrets = [(at - 1000, there) for at, there in s.secrets]         # a good while later
    said, asked = c.ask("say that again"); check("he hears them again", "flowerpot" in " ".join(said) and asked == 0, (said, asked))
    check("and still no log and no brain has them", not any(w in s.file.getvalue() + str(s.recent) + str(s.outcome) for w in ("flowerpot", "Thursday")), (s.file.getvalue()[-600:], s.recent, s.outcome))
    check("with every step out loud nothing is added after them", c.n.result("Read out your notifications.") == "", c.n.result("Read out your notifications."))
    c.close()


def did():
    c = Call(); said, asked = c.ask("What did you just do?"); check("nothing yet", said == ["I have not done anything yet."] and asked == 0, (said, asked))
    c.ask("add a lamp", [dict(do="set", id=4, value="lamp"), dict(do="click", id=5), done("The lamp is on the list.")], [done("The lamp is on the list.")])
    said, asked = c.ask("What did you just do?"); check("what was asked, both steps, what came of it, no model", asked == 0 and "add a lamp" in said[0] and "Set Item to lamp. Clicked Add. The lamp is on the list." in said[0], said)
    c.ask("click refresh"); said, _ = c.ask("what did you just do"); check("a quick one, too", "Clicked Refresh." in said[0] and "lamp" not in said[0], said)
    said, _ = c.ask("and before that?"); check("and before that", "Clicked Add" in said[0], said)
    said, _ = c.ask("what is on the screen"); lines = re.split(r"(?<=[.!?]) ", said[0])
    check("the window, the keyboard, how it begins, and what to use", said[0].startswith("Orders: Order Desk. The keyboard is in the Customer box. It says: Maya.") and "It begins: Three orders wait for you today." in said[0] and "You can use: Customer, Password, Item, Priority, Add, Refresh, and 2 more." in said[0], said)
    check("no password, no title bar, short sentences", "hunter2" not in said[0] and "Close" not in said[0] and max(len(x.split()) for x in lines) <= 25, said)
    c.shop.w.rows[1]["focused"], c.shop.w.rows[2]["focused"] = False, True; said, _ = c.ask("where is the cursor"); check("in the password box: what is in it stays there", said == ["The keyboard is in the Password box. What is in it I do not read out."], said)
    for label, hint in (("To confirm your account please enter the six digit verification code", ""), ("Enter here", "OTP")):
        c.shop.w.rows[2].update(label=label, hint=hint, is_password=False)
        for act in ("focus", "screen"):
            text = c.n.serve(dict(act=act), c.shop.w)
            check(f"{act}: a code at the end of a long label or in the hint stays private", "hunter2" not in text and "do not read out" in text, text)
    c.shop.w.blind = True; said, asked = c.ask("what is on the screen", [dict(do="answer", say="A chess board.")]); check("only a picture in it: the brain looks at that, as before", said == ["A chess board."] and asked == 1, (said, asked)); c.shop.w.blind = False
    was, gaming.games.at = gaming.games.at, lambda hwnd: True; got = c.n.quick("what is on the screen", c.s.desktop.current()); gaming.games.at = was; check("a game: that is the brain's too, nothing is read in it", got is None, got)
    def private(): raise pilot.Private("no")
    read, c.shop.w.read = c.shop.w.read, private; c.shop.w.recent = private; said = c.n.serve(dict(do="narrate", act="screen"), c.shop.w); check("a private one: nothing of it", "private" in said and "Order" not in said, said); c.shop.w.read = c.shop.w.recent = read
    c.close()


GOALS = [("set the item to lamp", [dict(do="set", id=4, value="lamp"), done("It is a lamp now.")], ("Item", "lamp")), ("click refresh", "Refresh", ""), ("press print list", "Print list", ""), ("click add", "Add", "")] + [
    (f"order {n} for {who}", [dict(do="set", id=1, value=who), dict(do="set", id=4, value=n), dict(do="click", id=5), done(f"{who} gets a {n}.")], (who, n, "Add", f"{who} gets a {n}.")) for who, n in
    (("Ada", "lamp"), ("Theo", "chair"), ("Priya", "desk"), ("Maya", "mat"), ("Sam", "clock"), ("Lena", "shelf"), ("Omar", "stool"), ("Ivy", "rug"))] + [
    (f"make {who} urgent", [dict(do="set", id=1, value=who), dict(do="set", id=3, value="High"), done(f"{who} comes first now.")], (who, "High", f"{who} comes first now.")) for who in ("Ada", "Theo", "Sam", "Ivy")] + [
    (f"look up {who}", [dict(do="set", id=1, value=who), dict(do="click", id=6), done(f"{who} has one order.")], (who, "Refresh", f"{who} has one order.")) for who in ("Omar", "Lena", "Maya", "Priya")]


def steps():
    for on in (True, False):
        c, all_said, missing, longest = Call(on), [], [], 0
        for goal, script, want in [g if isinstance(g[1], list) else (g[0], [], tuple(x for x in g[1:] if x)) for g in GOALS]:
            said, _ = c.ask(goal, *([script, script[-1:]] if script else []))
            text = " ".join(said); all_said.append(text); longest = max([longest] + [len(x.split()) for x in re.split(r"(?<=[.!?]) ", text)])
            if on and not all(w.casefold() in text.casefold() for w in want): missing.append((goal, text))
        if on:
            check(f"{len(GOALS)} requests, every step out loud: what was done and what came of it is in what was said", not missing, missing); check("no sentence over 25 words", longest <= 25, longest)
            check("the steps come before the result, not after it", all(x.rfind("Add") < x.rfind("gets a") for x in all_said if "gets a" in x), all_said); print("      ", all_said[0], "|", all_said[5])
            check("what the brain is told of the talk is only the results", not any("clicked" in t.lower() for _, t in c.s.recent), c.s.recent)
        else: check("the control, switch off: not one step is said", not any(re.search(r"(?i)\bclicked|set \w+ to", x) for x in all_said) and all_said[1] == "", all_said)
        c.close()
    c = Call(); said, asked = c.ask("Say every step out loud"); check("switched on by saying so", said == ["Okay, I say every step."] and asked == 0 and c.n.on(), (said, asked)); said, _ = c.ask("stop saying every step"); check("and off", not c.n.on() and len(said) == 1, said); c.close()
    kept = []; app.Server.push(Fake(desk=None, seen=queue.Queue(), saw=lambda m: None, early=None, set=lambda **k: kept.append(k)), t="say steps", on=True); check("the app writes that into the settings", kept == [dict(steps=True)], kept)


def questions():
    """The yes stays with him: with every step out loud he hears all of the question first."""
    many = [f"Order {n} of the week" for n in "one two three four five six".split()]
    for on in (True, False):
        c, box = Call(on), []; c.plays = False
        ask = lambda *a, **k: threading.Thread(target=lambda: box.append(c.s.approve(*a, **k)), daemon=True).start()
        ask("Delete 6 orders", "", many=many); until(lambda: c.s.pending and len(c.v.saying) >= 2); question = c.s.pending["question"]
        check("a list is read whole" if on else "without the switch the first three, as before", ("six" in question) is on and ("more" in question) is not on, question)
        until(lambda: sum(bool(m.get("wav")) for m in c.pushed) >= len(c.v.saying)); ids = [x[0] for x in c.v.saying]
        if on:
            c.v.spoke(ids[0], False); c.v.spoke(ids[0], True); c.hears("yes"); time.sleep(.1); check("a yes in the middle of it does not count", not box and c.s.pending and not c.s.pending["yes"], (box, c.s.pending))
            check("and it is asked again, as he has not heard all of it", not c.s.pending["put"] and until(c.s.drifted, 5), c.s.pending)      # watch_order() asks when this says so
            c.s.answer(False, "test"); until(lambda: box); box.clear(); c.plays = True
            ask("Delete order", "Maya - Lamp"); until(lambda: c.s.pending and c.s.pending["put"]); had = len(c.spoken); c.hears("say that again"); until(lambda: len(c.spoken) > had)
            check("say that again: the question once more, and that is no answer", c.spoken[-1] == "Delete order: Maya - Lamp. Should I?" and not box, (c.spoken, box)); until(lambda: not c.v.saying); time.sleep(.5)
            c.s.stilled = 0; c.hears("yes"); until(lambda: box); check("and a yes after it counts", box == [True], box)
            check("once it is answered, it is not put again by \"say that again\"", not c.s.lastly and c.s.host.quick("say that again", c.shop.w) is None, c.s.lastly); box.clear(); c.plays = False
            ask("Delete 6 orders", "", many=many); until(lambda: c.s.pending and sum(bool(m.get("wav")) for m in c.pushed) and len(c.v.saying) >= 2); c.v.spoke(c.v.saying[0][0], False); time.sleep(.5); c.s.stilled = 0; c.hears("no"); until(lambda: box); check("a no in the middle of it counts at once", box == [False], box); c.plays = True
            box.clear(); had = c.s.speakers; c.plays = True; c.s.speakers = Fake(others=lambda: True, theirs=lambda a, b: False); ask("Delete order", "Maya - Lamp"); until(lambda: c.s.pending and c.s.pending["put"]); until(lambda: not c.v.saying); time.sleep(.5); c.s.stilled = 0; c.hears("yes"); time.sleep(.3)
            check("while somebody else can be heard, a yes after the whole question needs a click too", not box and c.s.pending and c.s.pending.get("press"), (box, c.s.pending)); c.s.speakers, c.plays = had, False; c.s.answer(False, "test"); until(lambda: box)
            box.clear(); box.append(0); c.s.alone = False; ask("Delete order", "Maya - Lamp"); until(lambda: c.s.pending); check("with the live voice a yes counts from when it always did", c.s.pending["full"] is False, c.s.pending); c.s.answer(False, "test"); until(lambda: len(box) > 1); c.s.alone = True
            box.clear(); long = " ".join(f"word{n}" for n in range(120)); ask(f'Send "{long}" to Maya'); until(lambda: c.s.pending); check("a long message is read to its end", "word119" in c.s.pending["question"], c.s.pending["question"]); c.s.answer(False, "test"); until(lambda: box)
        else: c.s.answer(False, "test"); until(lambda: box)
        check("nothing is left open", c.s.pending is None, c.s.pending); c.close()


PAGE = """<!doctype html><title>Garden club</title><p>Welcome to the garden club. We meet on Fridays.</p><input id=n aria-label="Your name" value="Ada"><input type=password aria-label="Secret" value="hunter2"><button>Join</button> <a href="#news">News</a><script>n.focus()</script>"""


def real():
    import http.server, desk, lab_chrome as lc, page
    from desktop import Desktop
    from hands import Hands
    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
        def log_message(self, *a): pass
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=web.serve_forever, daemon=True).start()
    hands = Hands("narrate"); hands.call("set_agent_cursor_enabled", enabled=False); D = None; c = Call()
    try:
        p, hwnd = lc.start(hands, f"http://127.0.0.1:{web.server_port}/"); time.sleep(2); P = page.Page(hands, p.pid, hwnd); P.app = "chrome.exe"; time.sleep(1); P.read(); took = []
        for _ in range(5): t = time.perf_counter(); said = c.n.serve(dict(do="narrate", act="screen"), P); took.append(1000 * (time.perf_counter() - t))
        print("      ", said, f"| {sorted(took)[2]:.0f} ms, the middle of 5"); check("a page: its title, how it begins, what to use", "Garden club" in said and "Welcome to the garden club." in said and "Your name" in said and "Join" in said and "hunter2" not in said, said)
        D = desk.Desk("asks", "asks_box.ps1"); x = Desktop(hands, only={D.pid}).windows()[0]; W = pilot.Window(hands, x["pid"], x["window_id"]).read(); said = c.n.serve(dict(do="narrate", act="screen"), W); print("      ", said)
        check("a window: its title and its buttons, not those of the frame", W.title in said and "You can use:" in said and "Minimize" not in said, said); said = c.n.serve(dict(do="narrate", act="focus"), W); print("      ", said); check("where the keyboard is", "keyboard" in said, said)
    finally:
        c.close(); D and D.close(); lc.stop(); web.shutdown(); hasattr(hands, "close") and hands.close()


try:
    for f in ((real,) if sys.argv[1:] == ["real"] else [globals()[n] for n in sys.argv[1:]] or (phrases, cut, private, did, steps, questions)):
        try: f()
        except Exception: import traceback; check(f.__name__ + ": no surprises", False, traceback.format_exc())
finally: shutil.rmtree(HOME, True)
print(f"{good} passed, {bad} failed", flush=True); os._exit(bool(bad))
