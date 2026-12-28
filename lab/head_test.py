"""With the local voice it thinks before it is certain that he is done talking. Nothing may be done for it until then, and nothing he adds may get lost.

    python lab/head_test.py        with a stand-in for the model. No sound, no window
"""
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, pilot


def make(say, slow=.03):
    log = []
    class Brain:
        long, name, slow, reads_ahead = 10**9, "b", True, True; asking = dropped = False
        def ask(self, text, on_text=None, picture=None):
            self.asking, self.dropped = True, False; log.append(("ask", text))
            for line in say(text):
                time.sleep(slow)
                if self.dropped: log.append(("cut",)); break
                on_text(line + "\n")
            self.asking = False; return dict(final="", text="")
        def drop(self): self.dropped = self.asking; return True
        def gone(self): return False
    done = []
    window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe")
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), lambda *a: False)
    l.act = lambda step, w, *_: done.append(step["id"]); l.reflex = lambda *a, **k: None
    return l, window, log, done
desk = Fake(describe=lambda w: "", current=lambda: None)
good = []
steps = lambda text: ['{"do":"click","id":%d}' % i for i in (range(1, 4) if "urgent" not in text else range(7, 9))] + ['{"do":"answer","say":"ok"}']
def run(script, first="five mats", slow=.03):
    l, window, log, done = make(steps, slow); head = app.Head(first)
    l.pointed = lambda g: ""
    def talk():
        for wait, what in script:
            time.sleep(wait); what(l, head)
    threading.Thread(target=talk, daemon=True).start()
    r = l.run(first, window, 8, desk, [], head=lambda known: head.wait(known, lambda: l.halted))
    return r, [x[0] for x in log], done, log
def check(name, ok, seen):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen)


def close_followup():
    l, _, log, _ = make(steps)
    del l.reflex                              # run the real local commands with a stand-in desktop
    music = Fake(app="AppleMusic.exe", at=dict(window_id=77, pid=1234))
    desk = Fake(has=lambda name: name == "apple music", seen={}, elsewhere=lambda *a: None, open=lambda name: music)
    first = l.run("Go to Apple Music", None, desktop=desk)
    opened = pilot.opened_app(first, l.window, lambda: True)
    check("the local open identifies the app", opened and first["calls"] == 0, first)
    request = dict(first, steps=[dict(do="open", name="VS Code")])
    def alias(app):
        return pilot.opened_app(request, Fake(app=app, title="VS Code", at=music.at), lambda: True)
    check("an exact installed alias names its own executable only", alias("Code.exe") and not any(alias(a) for a in ("other.exe", "Chrome.exe", "mycode.exe")), request)
    for target in ("Chrome", "Firefox", "DuckDuckGo", "Whale", "Thorium"):
        attempt = dict(first, steps=[dict(do="open", name=target)])
        check("a browser is not a closeable app follow-up " + target, not pilot.opened_app(attempt, Fake(app=target + ".exe", at=music.at), lambda: True), attempt)
    def follow(target=opened, text="And shut it down.", **options):
        return l.run(text, music, desktop=desk, voice_app=target, **options)
    with (patch.object(pilot.native.u, "GetForegroundWindow", return_value=77) as front,
          patch.object(pilot.native, "popups", return_value=[]) as popups,
          patch.object(pilot, "owner", return_value=1234) as owner,
          patch.object(pilot.pc, "frame") as frame):
        check("no close from a partial", follow(quick=True) is None, log)
        refused = [follow(None), follow(text="Shut it down?"), follow(pilot.opened_app(first, music, lambda: False))]
        refused.extend([follow(second=lambda: "leave it open"), follow(late=lambda: "actually don't")])
        for bad in (dict(first, status="fail"), dict(first, calls=1), dict(first, steps=first["steps"] * 2)):
            refused.append(follow(pilot.opened_app(bad, music, lambda: True)))
        with patch.object(pilot.time, "perf_counter", return_value=time.perf_counter() + 20):
            refused.append(follow())
        for field, other in ((front, 45), (owner, 6789), (popups, [54])):
            old, field.return_value = field.return_value, other
            refused.append(follow())
            field.return_value = old
        check("ask on a missing, failed, stale, interrupted or ambiguous opening", not frame.called and all(r["status"] == "ask" and not r["calls"] for r in refused), refused)
        done = follow()
        check("only the verified window gets a normal close", done["status"] == "done" and frame.call_count == 1 and frame.call_args.args == ("close", 77), done)
        frame.side_effect = pilot.pc.Trouble("it asks something first: save?")
        refused = follow()
        check("a Save question stops the close without retrying", refused["status"] == "fail" and frame.call_count == 2 and not log, (refused, log))
    check("power, rejection and dictation stay separate", not any(pilot.words.SHUT_IT.fullmatch(t) for t in ("Shut down my computer", "Don't shut it down", "Type shut it down")), "")


close_followup()
more, over = (lambda text: lambda l, h: h.more(text)), (lambda text: lambda l, h: h.over(text))
both = "five mats urgent"
for name, script, first, want, *slow in [        # slow: seconds a line takes, where he has to come in between two of them
  ("done at once", [(.3, over("five mats"))], "five mats", (["ask"], [1, 2, 3])),
  ("he goes on while it thinks", [(.05, more(both)), (.3, over(both))], "five mats", (["ask", "cut", "ask"], [7, 8]), .15),
  ("he goes on after it thought", [(.8, more(both)), (.3, over(both))], "five mats", (["ask", "ask"], [7, 8])),
  ("all of it comes with the end", [(.8, over(both))], "five mats", (["ask", "ask"], [7, 8])),
  ("forget it", [(.2, over(None))], "five mats", (["ask"], [])),
  ("stop", [(.05, lambda l, h: setattr(l, "halted", True))], "five mats", (["ask"], [])),
  ("the window is read while he talks", [(.8, more("five mats")), (.2, over("five mats"))], "", (["ask", "ask"], [1, 2, 3])),
  ("and he goes on after that", [(.8, more("five mats")), (.05, more(both)), (.6, over(both))], "", (["ask", "ask", "cut", "ask"], [7, 8]), .15),
  ("it was only a cough", [(.2, over(None))], "", (["ask"], [])),
]:
    r, asked, done, log = run(script, first, *slow); check(name, (asked, done) == want, (asked, done, r))
    if not first and done == [1, 2, 3]:
        check("then the window is not sent again", "just begun" in log[0][1] and "A window." in log[0][1] and "as described before." in log[1][1] and "A window." not in log[1][1] and "five mats" in log[1][1], log)
for first, script in [("", [(.2, over(both))]), ("five", [(.05, more(both)), (.2, over(both))])]:
    l, window, log, done = make(steps); head = app.Head(first); l.pointed = lambda g: ""; l.act = lambda step, w, *_: done.append(l.goal)
    threading.Thread(target=lambda: [(time.sleep(wait), what(l, head)) for wait, what in script], daemon=True).start()
    l.run(first, window, 8, desk, [], head=lambda known: head.wait(known, lambda: False))
    check(f"a step knows all he said, begun with {first!r}", done == [both] * 2, done)         # a drawing goes to Paint because of these words
l, window, log, done = make(steps); l.pointed = lambda g: ""; more = [both, None]
r = l.run("five mats", window, 8, desk, [], head=lambda known: ("five mats", True), late=lambda: more.pop())
check("he was done, and nothing is asked twice", done == [1, 2, 3] and len(more) == 1, (done, more, r))
l, window, log, done = make(steps); l.pointed = lambda g: ""
r = l.run("five mats", window, 8, desk, [], head=lambda known: ("five mats", True), late=lambda: more.pop() if more else None)
check("he goes on after the end, before the first step", done == [7, 8] and not more, (done, more, r))
def adds(first, *more, talk=()):
    """What counts as his order in the end, if he goes on when a step is done"""
    l, window, log, done = make(steps); l.pointed = lambda g: ""; l.act = lambda step, w, *_: done.append(l.order); more, heard = list(more), [first]
    def late():
        if not done or not more: return ""
        heard.append(more.pop(0)); return " ".join(heard)
    l.run(first, window, 8, desk, [*talk, "user: " + first], late=late); return done[-1]
mail, before = "open the mail from Tom", ["user: delete that mail", "assistant: Done."]
for more in (["urgent"], ["and listen for my name"], ["and can you read it out too?"], ["no, open the other one"], ["and archive it", "and star it"]):
    check(f"he goes on with {more} when a step is done: that is an order as well", adds(mail, *more) == " ".join([mail, *more]), adds(mail, *more))
for more in (["and delete it"], ["and can you delete it too?"], ["and press delete"], ["and send it to Anna"], ["and buy two of them"], ["and star it, and unsubscribe"], ["but don't delete it"], ["and don\u2019t send it", "or delete it"], ["without deleting it"], ["ask me before you delete it"], ["I'll delete it myself"], ["is it safe to delete?"], ["he said delete it"], ["stop deleting things"], ["don\u00b4t delete it"], ["let me delete it"], ["Tom wants me to delete it"], ["the delete button looks odd"], ["anything but delete it"],
             ["show it to me first, then delete it"], ["and delete it tomorrow"], ["and see whether to delete it"], ["and reply: delete it"]):
    check(f"he goes on with {more}: no order to do it", adds(mail, *more) == mail, adds(mail, *more))
check("\"open it again\" there means this mail, and brings no earlier request back", adds(mail, "and open it again", talk=before) == mail + " and open it again", adds(mail, "and open it again", talk=before))
got = adds("the pasta one", "and the other one", talk=["user: cancel the timer", "assistant: Which one?"]); check("what he answered to still counts when he goes on", "cancel" in got and "the other one" in got, got)
l, window, log, done = make(steps, slow=1); head = app.Head(""); l.pointed = lambda g: ""
l.reflex = lambda goal, *a, **k: dict(status="done", say="", steps=[], quick=True) if goal == "volume up" else None
threading.Timer(.1, over("volume up"), (l, head)).start(); start = time.time()
r = l.run("", window, 8, desk, [], head=lambda known: head.wait(known, lambda: False))
check("what needs no model does not wait for the reading", time.time() - start < .5 and r and r["status"] == "done", (time.time() - start, r))
l, window, log, done = make(steps, slow=1); head = app.Head("block"); l.pointed = lambda g: ""; knew = []
l.reflex = lambda goal, *a, **k: knew.append((goal, l.wish())) or dict(status="done", say="", steps=[], quick=True)
threading.Timer(.1, over("block Tom"), (l, head)).start(); l.run("block", window, 8, desk, [], head=lambda known: head.wait(known, lambda: False))
check("what he named is all he said by the end, not how he began", knew == [("block Tom", "block Tom")], knew)
rows = ["Window: x"] + ['{"id": %d, "name": "row %d"}' % (i, i) for i in range(40)]
now = rows[:7] + ['{"id": 6, "name": "row six"}'] + rows[8:]
told = pilot.changes("\n".join(rows), "\n".join(now))
check("only what changed is told", told and "row six" in told and "row 6" not in told and "row 7" not in told, told)
check("nothing changed", pilot.changes("a\nb", "a\nb") == "The window is as described before.", "")
l, window, log, done = make(steps); l.pointed = lambda g: ""
ask = lambda goal: (l.run(goal, window, 8, desk, []), log[-1][1])[1]
first, second = ask("five mats"), ask("five mats"); l.brain.cut = 1; third, fourth = ask("five mats"), ask("five mats"); l.sent += 40000; fifth = ask("five mats"); l.brain.slow = False; sixth = ask("five mats")
check("a second request in the same window does not send it again", "A window." in first and "A window." not in second and "as described before" in second, (first, second))
check("but it does when the brain forgot something, after a long talk, and always for a quick one", ["A window." in x for x in (third, fourth, fifth, sixth)] == [True, False, True, True], (third, fourth, fifth, sixth))
# he says stop while the brain is in the middle of a line
l, window, log, done = make(lambda text: ['{"do":"click","id":1}', '{"do":"cli'])
class Half:
    long, name, slow, asking, dropped = 10**9, "b", False, False, False
    def __init__(self): self.asked = 0
    def ask(self, text, on_text=None, picture=None):
        self.asked += 1; self.asking, self.dropped = True, False; on_text('{"do":"click","id":1}\n{"do":"cli')
        while not self.dropped and self.asked < 2: time.sleep(.01)
        self.asking = False; return dict(final="", text="")
    def drop(self): self.dropped = self.asking; return False
l.brain = Half(); threading.Timer(.3, lambda: (setattr(l, "halted", True), l.brain.drop())).start()
r = l.run("press it", window, 4, desk, []); time.sleep(.1)
check("after a stop nothing more is asked", r["status"] == "stopped" and l.brain.asked == 1 and done == [1], (r["status"], l.brain.asked, done))
# saving adds a row, and then every control below it has another number
orders = lambda *names: {i: dict(role=r, label=n, value=v) for i, (r, n, v) in enumerate([("ListItem", n, None) for n in names] + [("Button", "New order", None), ("Edit", "Customer", "Ada"), ("Edit", "Quantity", "2")])}
class Form:
    at, title, app = dict(window_id=1), "", "x.exe"
    def __init__(self): self.rows, self.text = orders("Maya"), ""
    def read(self): return self
    def describe(self): return "A window."
    holds = pilot.Window.holds
def saved(rows, *checks):
    l, _, _, _ = make(lambda text: ['{"do":"click","id":1}', pilot.json.dumps(dict(do="done", say="Saved.", expect=list(checks)))] if "Problem" not in text else ['{"do":"fail","say":"not saved"}'])
    form = Form(); form.rows[2]["value"] = form.rows[3]["value"] = ""; l.act = lambda step, w, *_: setattr(form, "rows", rows)
    return l.run("add an order for Ada", form, 4, desk, [])["status"]
check("a check still finds its field after a new row moved it", saved(orders("Maya", "Ada"), {"id": 2, "value": "Ada"}, {"id": 3, "value": "2"}) == "done", "")
check("and still says no when that field is wrong", saved(orders("Maya", "Ada"), {"id": 2, "value": "Grace"}) == "fail", "")
twice = orders("Maya", "Ada"); twice[9] = dict(role="Edit", label="Customer", value="Ada")
check("or when two fields could be meant", saved(twice, {"id": 2, "value": "Ada"}) == "fail", "")
# somebody selects another row while a yes is asked for: the yes does not count, and the next one may not be for the wrong row
class List(Form):
    snapshot, blind = 1, False
    def __init__(self): self.rows, self.text = {**{i: dict(role="ListItem", label=n, selected=False) for i, n in enumerate(("Maya", "Priya"))}, 2: dict(role="Button", label="Delete order")}, ""
    def describe(self): return str(self.rows)
    def pick(self, at): [r.update(selected=i == at) for i, r in self.rows.items() if i < 2]
forms, asked, pressed = List(), [], []
def approve(what, chosen):
    asked.append(chosen)
    if len(asked) == 1: forms.pick(0)
    return True
def press(name, element_token=None, **k):
    n = int(element_token.split(":")[1]); pressed.append((n, [r["label"] for r in forms.rows.values() if r.get("selected")]))
    if n < 2: forms.pick(n)
    return dict(ok=True, ms=1, data={}, image=None, text="")
l = pilot.TerpPilot(Fake(call=press), l.brain, approve); real_kind, pilot.native.kind = pilot.native.kind, lambda w: ""
l.steps, l.served, l.waited = [], 0, 0; do = lambda n: l.act(dict(do="click", id=n), forms)
def told(n):
    try: do(n)
    except pilot.Stop as e: return str(e)
do(1); first, second = told(2), told(2); do(1); third = told(2)
check("a yes for a row that is no longer selected does not count", "approval was dropped" in first and asked[0] == ["Priya"], (first, asked))
check("and another row is not asked about by mistake", second and '"Maya"' in second and '"Priya"' in second and third is None and asked == [["Priya"], ["Priya"]] and [p for p in pressed if p[0] == 2] == [(2, ["Priya"])], (second, third, asked, pressed))
pilot.native.kind = real_kind
check("another window is told in full", pilot.changes("\n".join(rows), "\n".join(["Window: y"] + rows[1:])) is None and pilot.changes("\n".join(rows), "\n".join(rows[:1] + [r.replace("row", "line") for r in rows[1:]])) is None, "")
# he answers before the question has been asked: that is the answer, and nobody asks any more
import outside

def session(piece, alone=False, **more):
    s = object.__new__(app.Session); s.lane, s.jobs, s.shown = threading.RLock(), outside.Jobs(), []
    s.withheld = app.dictate.Withheld()
    s.ears, s.alone, s.state, s.pending, s.epoch, s.piece, s.recent = Fake(talking=False, level=.08), alone, "live", None, 3, piece, [("user", "message the bot and say hi")]
    s.claim, s.trying, s.since, s.turn, s.taken, s.got, s.kept, s.owed, s.handed, s.phrase, s.raw = None, None, [], [], 0, [], "", 0.0, [], 0, ""
    s.traced = []; s.odd, s.full_at, s.log, s.push = {}, 1e12, lambda *a, **k: None, lambda **k: s.shown.append(k); vars(s).update(more)
    return s
now = time.perf_counter(); WHICH = "Which list, Work or Home?"
s = session(("Reminders. The home list is fine.", now)); took = s.answered_ahead(WHICH, now - 4); job = s.jobs.get() if not s.jobs.empty() else None
check("an answer that came before the question is used", took and job and job[1] == "Reminders. The home list is fine." and job[2][-2:] == [("assistant", WHICH), ("user", job[1])], (took, job))
check("and it counts once", s.piece == ("", 0.0) and s.claim and not s.answered_ahead(WHICH, now - 4), (s.piece, s.claim))
s = session(("message the bot and say hi", now - 5)); check("the request itself is no answer", not s.answered_ahead(WHICH, now - 4) and s.jobs.empty(), s.recent)
for said in ("stop", "goodbye", "that was wrong"):
    s = session((said, now)); check(f"nor is {said!r}", not s.answered_ahead(WHICH, now - 4) and s.jobs.empty(), said)
s = session(("the home list", now), alone=True); check("without a voice service his words come by themselves", s.answered_ahead(WHICH, now - 4) and s.jobs.empty() and s.recent[-1] == ("assistant", WHICH), s.recent)
s = session(("", 0.0)); check("silence: the question is asked", not s.answered_ahead(WHICH, now - 4), s.recent)

# the voice service needs a second to pass his words on; the brain reads them meanwhile, and nothing happens twice
def called(**more):
    s = session(("", 0.0), voice=Fake(kind="chatgpt", know=lambda *_: None, go_on=lambda: None), playing=0.0, covered=0.0, caught=0.0, closed=0.0, mode="", wrote=0.0, tried="", outcome=None, turned=0.0, answered=0.0, ear=None, host=Fake(doing=lambda t: False, addons={}),
                terppilot=Fake(roll=Fake(on=False), halted=False), trying="", saying="", began=None, asked=(0, 0), fired=0.0, promised=0.0, turns=0, agreed=(-9.0, -1), head=None, dictation=Fake(on=False, drop=lambda why="": None), active=None, speaking=False, last=None, going=None, latest=None, near=0.0, **more)
    s.moded, s.took = lambda *_: False, []
    threading.Thread(target=lambda: [s.took.append(s.jobs.get()) for _ in range(9)], daemon=True).start()       # the one that does the work takes a job at once
    return s
def settle(s):                                      # until the one that does the work has taken what there is
    end = time.time() + 2; time.sleep(.02)
    while not s.jobs.empty() and time.time() < end: time.sleep(.005)
    time.sleep(.005)
def said(s, text, gap=.01):
    t = time.perf_counter() - gap; s.here(text, t - 1, t); settle(s)
    s.turn += pilot.words.clean(text); s.raw = (s.raw + " " + text).strip()           # the voice service writes it down a little later
def handed(s, text): s.passed_on(dict(text=text, talk=[("user", text)])); settle(s)
def waits(s): return [j[3] for j in s.took]
s = called(); said(s, "Send Priya the invoice for the mats"); head = s.head
check("it reads an order before the voice has passed it on", head and waits(s) == [head] and head.waits, waits(s))
time.sleep(.6); check("a moment later it is certain, and that is the same job", not head.waits and head.text == "Send Priya the invoice for the mats" and waits(s) == [head] and not s.head and not head.known, (head.waits, waits(s)))
handed(s, "Send Priya the invoice for the mats."); check("the voice passes it on after that: nothing runs twice", waits(s) == [head], waits(s))
s, ended = called(), []; s.host.addons, s.host.stop, s.terppilot.roll.stop, s.terppilot.brain, s.answer = dict(agents=Fake(letgo=lambda: ended.append("sum"))), lambda: ended.append("rest"), lambda: None, Fake(drop=lambda: True), lambda *a: None; s.stop(quiet=True); s.stop()
check("stop ends what is only being put together for him, before all that can take a moment, and hanging up does not", ended == ["rest", "sum", "rest"], ended)
for on in (True, False): s = called(); s.jobs, s.routine, s.host.busy, s.host.addons, s.ringing, s.pending = outside.Jobs(), lambda: False, lambda: False, dict(agents=Fake(summing=lambda: on)), False, None; check(f"a stop {'reaches it, typed as well as said' if on else 'has nothing to end without one'}", (s.at_work(), s.running("stop"), s.running("what time is it")) == (on, on, False), (s.at_work(), s.running("stop")))
s = called(); said(s, "Send Priya the invoice for the mats"); head = s.head; handed(s, "Send Priya the invoice for the mats, please.")
check("the voice was faster: same words, no new start", not head.waits and head.text == "Send Priya the invoice for the mats" and waits(s) == [head], (head.text, waits(s)))
time.sleep(.6); check("and still only once", waits(s) == [head], waits(s))
s = called(); said(s, "Send Priya the invoice for the 15 mats"); head = s.head; s.turn[:] = pilot.words.clean("Send Priya the invoice for the 50 mats"); handed(s, "Send Priya the invoice for the 50 mats.")
check("the voice heard something else that matters: its words count", not head.waits and "50" in head.text and head.known, head.text)
s = called(); said(s, "What do you think about the weather up there?"); head = s.head
check("a question is read ahead as well", head and head.waits, waits(s)); head.until = 0; time.sleep(2.7); check("and dropped when the voice answers it itself", not head.waits and head.text is None and not s.head, (head.waits, head.text))
s = called(); said(s, "yes please"); check("an answer is not", s.head is None and not waits(s), waits(s))
s = called(); said(s, "Send Priya the invoice"); head = s.head; said(s, "for the mats"); check("he goes on: it reads all of it", s.head is head and head.waits and head.text == "Send Priya the invoice for the mats", head.text)
s = called(); said(s, "What is the best lamp here?"); head = s.head; time.sleep(.01); s.piece = ("", 0.0); said(s, "Scroll down."); check("a short command does not wait behind it", not head.waits and head.text is None and waits(s)[-1] == -1, (head.waits, waits(s)))

# the voice answers a request by itself, as if it were small talk
def chats(text, step, tries=9):
    begun, s = time.perf_counter(), called(); s.voice.know = lambda t: None; s.terppilot.coming = lambda: step
    said(s, text); head = s.head
    threading.Thread(target=lambda: head.wait(head.text, lambda: False, lambda: s.mine(head)), daemon=True).start()
    time.sleep(.1); before = head.waits; s.speaking, s.spoke = True, time.perf_counter(); time.sleep(.15)
    if time.perf_counter() - begun > .42 and tries: return chats(text, step, tries - 1)       # after .45 s it is certain in any case. On a busy PC that can be now, and then this says nothing
    return s, head, before
CLICK, FIVE = dict(do="click", id=5), "Priya actually wants five of those mats"
s, head, before = chats(FIVE, CLICK); check("the voice answers a request by itself: the brain does it", before and not head.waits and head.text == FIVE and s.handed == pilot.words.clean(FIVE), (before, head.waits, head.text))
handed(s, FIVE); check("and once only, if the voice passes it on after all", waits(s) == [head], waits(s))
s, head, before = chats(FIVE, dict(do="answer", say="Nice.")); check("small talk stays with the voice", head.waits and s.head is head, head.waits)
s, head, before = chats(FIVE, None); check("nothing is taken over before the brain has written a step", head.waits, head.waits)
s, head, before = chats("Which of these mats sells best in winter?", CLICK); check("a question stays with the voice", head.waits, head.waits)
s = called(); said(s, "Send Priya the invoice for the mats"); head = s.head; s.terppilot.brain, s.host.stop, s.terppilot.roll.stop, s.answer = Fake(drop=lambda: True), lambda: None, lambda: None, lambda *a: None; s.stop()
check("stop ends it", not head.waits and head.text is None, (head.waits, head.text))

# what he takes back is never lost to the wording it was thinking about already
for more, runs in (("Delete the standing mat order no don't", "Delete the standing mat order no don't"), ("Delete the standing mat order please", "Delete the standing mat order"), ("Delete the standing mat order except for Priya's", "Delete the standing mat order except for Priya's")):
    s = called(); said(s, "Delete the standing mat order", gap=.01); head = s.head
    s.turn = pilot.words.clean(more); s.piece = ("", 0.0); handed(s, more)
    check(f"passed on as: {more}", not head.waits and head.text == runs, head.text)

# this PC's ears missed the first word, and the voice service has it
s = called(); said(s, "Five of those mats and it is urgent"); head = s.head
s.better("Priya actually wants five of those mats, and it is urgent.")
check("the brain gets the better words", head.waits and head.text.startswith("Priya") and s.piece[0] == head.text and waits(s) == [head], head.text)
s.better("Priya actually wants five of those mats and it is urgent"); check("the same words again change nothing", head.text.startswith("Priya actually wants five of those mats, and"), head.text)
s = called(); said(s, "Send Priya the invoice for the mats"); head = s.head; s.better("Send Priya the invoice for the mats."); check("no better words, no new thinking", head.text == "Send Priya the invoice for the mats", head.text)
s = called(); s.better("Priya actually wants five of those mats"); check("nothing was being thought about: nothing starts here", not s.took and not s.head, s.took)

# the ears of this PC are still loading, or off: then the voice service's own words have to do
def written(s, text):
    s.on_voice("heard", dict(text=text, final=True)); time.sleep(.02)
def loading(text, step, spoke=.1):
    s = called(); s.closed = s.caught = 0.0; s.since, s.turn, s.raw = [], [], ""; s.quiet = None; s.complaint = lambda *a: None
    s.voice.know = lambda t: None; s.terppilot.coming = lambda: step; s.terppilot.clear = threading.Event(); s.ear = time.perf_counter()
    s.log = lambda kind, **k: s.shown.append(dict(t=kind, **k))
    s.speaking, s.spoke = True, time.perf_counter()          # it has begun to answer before his words are written down
    written(s, text); head = s.head
    if head: threading.Thread(target=lambda: head.wait(head.text, lambda: False, lambda: s.mine(head)), daemon=True).start()
    time.sleep(.15); return s, head
s, head = loading(FIVE, CLICK)
check("no ears: the brain reads what the voice service wrote, and does it", head and not head.waits and head.text == FIVE and waits(s) == [head], (head and head.text, waits(s)))
handed(s, FIVE); check("passed on after all: still only once", waits(s) == [head], waits(s))
s, head = loading(FIVE, dict(do="answer", say="Nice.")); check("no ears, and small talk: the voice keeps it", head and head.waits, head and head.text)
handed(s, FIVE); check("passed on a little later: the same job", not head.waits and waits(s) == [head], waits(s))
s, head = loading("yes please", CLICK); check("an answer is still no request", head is None and not waits(s), waits(s))
s = called(); s.closed = s.caught = 0.0; s.since, s.quiet, s.complaint, s.terppilot.clear = [], None, lambda *a: None, threading.Event(); s.terppilot.coming = lambda: None; s.ear = time.perf_counter()
said(s, FIVE); head = s.head; written(s, FIVE); check("the ears had it: nothing is read twice", s.head is head and waits(s) == [head], waits(s))
s = called(); s.closed = s.caught = 0.0; s.since, s.quiet, s.complaint, s.terppilot.clear = [], None, lambda *a: None, threading.Event(); s.ear = time.perf_counter()
written(s, FIVE); head = s.head; t = time.perf_counter(); s.here(FIVE, t - 3, t - .5); time.sleep(.02); check("the ears are only late: their words change nothing", s.head is head and head and head.text == FIVE and waits(s) == [head], (head and head.text, waits(s)))
s, head = loading("I like to play guitar.", None); s.terppilot.coming = lambda: CLICK; s.spoke = time.perf_counter(); written(s, FIVE); time.sleep(.15)
check("no ears, a request right behind small talk: it is done", s.took and s.took[-1][3].text == FIVE and not s.took[-1][3].waits, [(j[1], j[3].text) for j in s.took])
# the ears had it, and it was written down before the brain took it over
s, head, before = chats(FIVE, None); s.closed = s.caught = 0.0; s.since, s.quiet, s.complaint, s.terppilot.clear = [], None, lambda *a: None, threading.Event()
written(s, FIVE); s.terppilot.coming = lambda: CLICK; time.sleep(.15); took = not head.waits and head.text == FIVE
handed(s, FIVE); check("written down first, then taken over, then passed on: once", took and waits(s) == [head], (took, waits(s)))

# a model at home uses the pause after a job to read the window
def pause(read, slow=True, mode="", talking=False):
    s = called(); s.alone, s.mode, s.ears.talking, s.terppilot.brain, s.terppilot.has_read = True, mode, talking, Fake(slow=slow, reads_ahead=slow), lambda: read[0]
    s.rests(); time.sleep(.02); head = s.head
    if head: threading.Thread(target=lambda: head.wait("", lambda: False, lambda: s.rested(head)), daemon=True).start()
    return s, head
read = [False]; s, head = pause(read)
check("a pause: it reads the window", head and head.idle and head.text == "" and waits(s) == [head] and s.took[0][1] == "", waits(s))
time.sleep(.15); before = head.waits; read[0] = True; time.sleep(.15); check("it has read, and nobody talks: over", before and not head.waits and head.text is None and s.head is None, (before, head.waits, head.text))
read = [False]; s, head = pause(read); s.begins(); read[0] = True; time.sleep(.15)
check("he begins to talk meanwhile: it waits for his words, and reads only once", head.waits and s.head is head and waits(s) == [head], (head.waits, waits(s)))
for text, again in (("the same page", False), ("the mail he opened since", True)):
    read = [False]; s, head = pause(read); see = lambda text: Fake(at=dict(window_id=1), text=text, recent=lambda: see(text)); s.terppilot.window, s.desktop = see("the same page"), Fake(current=lambda: see(text))
    s.begins(); time.sleep(.1); early = s.head is head; read[0] = True; time.sleep(.15); new = s.head
    check(f"he began to talk while it read, and now the window shows {text}: " + ("read once more" if again else "read once"), early and (new is not head and not head.waits and new.waits and not new.idle and waits(s)[-1] is new if again else new is head and head.waits), (early, waits(s)))
read = [False]; s, head = pause(read); s.begins(); read[0] = True; time.sleep(.15)
s.nothing(); check("it was only a cough", not head.waits and s.head is None, head.waits)
read = [False]; s, head = pause(read); s.jobs = outside.Jobs(); s.jobs.put((3, "volume up", [], None)); time.sleep(.15)
check("something else to do does not wait for the reading", not head.waits and s.head is None, head.waits)
s, head = pause([False], talking=True); check("he was talking already when the job ended", head and not head.idle, head)
check("a quick model, or a call on hold, needs none of it", pause([False], slow=False)[1] is None and pause([False], mode="hold")[1] is None, "")
for model, address, allowed in (("here", "127.0.0.1", True), ("near", "192.168.1.2", True), ("there:cloud", "127.0.0.1", False), ("there-cloud", "localhost", False), ("there", "example.org", False)):
    m = app.parts.read(said=dict(brain=dict(use="local", address=f"http://{address}/v1", model=model, rules="full")))["brain"]
    b = app.brains.made(m, pilot.SYSTEM, False)
    s = session(("", 0.0), alone=True, terppilot=Fake(brain=b), playing=False, active=None, head=None, mode="", his_part=lambda: None)
    for when in (s.rests, s.begins):
        when()
        check(f"{model}: {when.__name__} reads ahead only at home", bool(s.head) == allowed, s.head)
        s.no_head()
        if not s.jobs.empty(): s.jobs.get()
    b.close()
l, window, log, done = make(steps); l.brain.reads_ahead = False; l.pointed = lambda g: ""
def after_swap(known):
    end = time.monotonic() + 2
    while not l.has_read() and time.monotonic() < end: time.sleep(.01)
    return "five mats", True
r = l.run("", window, 8, desk, [], head=after_swap)
check("switched to a service after queuing a look: only the actual request goes there", len(log) == 1 and "five mats" in log[0][1] and "A window." in log[0][1] and done == [1, 2, 3], (log, done))
l, window, log, done = make(lambda text: ['{"do":"look"}'], .1); l.pointed = lambda g: ""; seen = []
threading.Thread(target=lambda: seen.append(l.run("", window, 8, desk, [], head=lambda known: app.Head("").wait(known, lambda: False, lambda: seen.append(l.has_read()) if len(seen) < 6 else setattr(l, "halted", True)))), daemon=True).start(); time.sleep(.7)
check("it knows when the brain is done reading", seen[0] is False and True in seen, seen)

# the disk hiccups while a line goes into the log. That must not cost him a request, now or later
class Bad:
    def __init__(self, n): self.n = n
    def write(self, line): pass
    def flush(self):
        self.n -= 1
        if self.n >= 0: raise OSError(22, "Invalid argument")
def hiccup(n):
    s = called(); del s.log; s.hush, s.file, s.logs = False, Bad(n), Path(".")
    s.closed = s.caught = 0.0; s.since, s.quiet, s.complaint, s.terppilot.clear = [], None, lambda *a: None, threading.Event(); s.ear, s.held_over, s.kept, s.moved = None, None, "", 0.0
    s.escape = s.early = s.tell_front = lambda *a: None; s.drifted = s.deaf = lambda: False; return s
s = hiccup(1)
try: written(s, FIVE)
except OSError as e: print("   ", repr(e))
check("a line that cannot be logged: his sentence is still read", s.head and s.head.text == FIVE, s.head)
s = hiccup(1); left = ["Set the monitor arm to three", "Set the monitor arm to four"]; s.overdue = lambda: left.pop(0) if left else None; s.passed_on = lambda d: s.shown.append(d["text"])
threading.excepthook = lambda a: print("    a thread ended:", repr(a.exc_value)); threading.Thread(target=s.watch_orders, daemon=True).start(); time.sleep(.6)
check("and what looks after missed requests goes on", "Set the monitor arm to four" in s.shown, s.shown)
s = hiccup(0); n = [0]; again = threading.Event()
def odd():
    n[0] += 1
    if n[0] > 1: again.set()
    raise KeyError("anything")
s.pending = {"asked": 1}                    # only an open question needs a check for a missed reading
s.drifted = odd; threading.Thread(target=s.watch_orders, daemon=True).start()
check("whatever goes wrong there", again.wait(2) and n[0] > 1, n)
s.pending = None

s = hiccup(0); s.follow_account, s.moved, over = odd, 0, []; s.end = over.append; threading.Thread(target=s.watch_idle, daemon=True).start(); time.sleep(2.4)
check("the call still ends when nobody speaks", over and "hung up" in over[0], over)

# a model on this PC reads the window between two requests. Ending the call then is no request that was stopped
def ended(words, over, read=lambda: None):
    """The real work loop with the real planner. What is shown and said when the call ends with these words asked."""
    l, window, *_ = make(lambda t: ['{"do":"look"}'] * 40); window.read = read; l.pointed = lambda g: ""; told, head = [], app.Head(words); line, ended.head = [(1, words, [], head)], head
    class Over(BaseException): pass
    def get():
        if line: return line.pop()
        raise Over
    s = Fake(jobs=Fake(get=get, put=lambda j: None), epoch=1, speech_cut=0, voice_app=None, state="live", active=None, alone=True, goes_on=False, pending=None, pondering=False, asked=(0, 0), wrote=0, goals=0, going=None, hush=False, last=None, recent=[], trying="", lane=threading.RLock(), only_shown=False, terppilot=l, desktop=Fake(describe=lambda w: "", current=lambda: window),
             host=Fake(addons={}, noted=lambda *a: None, shown=0), offers=lambda *a: {}, push=lambda **m: told.append((m["t"], m.get("text"))), log=lambda *a, **k: None, speak=lambda x: told.append(("spoken", x)), tell=lambda x: told.append(("told", x)), done_quietly=lambda *a: None, rests=lambda: None, refresh=lambda: None, went_on=lambda h: "", takes=lambda goal, early: None, halfway=lambda n: "Stopped.")
    s.chess_revision, s.chess_report, s.from_phone = 0, "", lambda: False
    s.all_said = lambda h, known, slow: h.wait(known, lambda: l.halted)
    def hang_up(): over(head); s.speech_cut += 1; s.epoch = 2; l.halted = True
    t = threading.Timer(.3, hang_up); t.start()
    try: app.Session.carry_out(s)
    except Over: return told
told = ended("", lambda h: h.over(None)); check("a call that ends while nobody has asked anything reports nothing", told == [], told)
told = ended("", lambda h: None); check("also when the planner gives up before the head is told", told == [], told)
told = ended("Delete the mats", lambda h: h.over("Delete the mats")); check("a request that was asked is reported as stopped", any(k == "result" and "Stopped" in x for k, x in told), told)
def gone(): raise RuntimeError("driver exited")
told = ended("", lambda h: None, gone); check("the window cannot be read while nobody has asked anything: nothing is said", told == [], told)
check("and his next words are not taken by the reading that broke off", not ended.head.more("Open the mail") and not ended.head.over("Open the mail"), ended.head.text)
told = ended("Delete the mats", lambda h: None, gone); check("with a request it says that something broke", any(k == "result" and "broke" in x for k, x in told), told)

print(f"{sum(good)}/{len(good)}", flush=True)
os._exit(not all(good))
