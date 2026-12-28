"""Started on a train: no internet, or a model server that is not up yet. Short commands work at once, the rest is answered honestly, and the brain joins by itself. No model, no window, no sound, no internet.
    python lab/offline_test.py [part ...]        parts: words train hotel starting signin choose other stands comes race thinks"""
import copy, json, os, socket, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import parts; where = parts.where          # the real one, before the other test puts its own there
import soak_test as soak
from soak_test import accounts, app, ask, check, how, later, texts, until
import brain, choices, offline, spare
OUT, SLOW, seen = soak.OUT, soak.SLOW, soak.seen


class Net(soak.Net):
    """The same port again a moment later. Only Linux has to be asked for that, and Windows would let two programs have it."""
    def on(self):
        self.s = socket.socket(); os.name == "nt" or self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); self.s.bind(("127.0.0.2", self.port)); self.port = self.s.getsockname()[1]; self.s.listen(50)
        threading.Thread(target=self.take, args=(self.s,), daemon=True).start()
net = Net(); CLAUDE, parts.VOICE = ("Claude", "127.0.0.2", net.port), ("ChatGPT", "127.0.0.2", net.port); parts.where = lambda m: CLAUDE if m["use"] == "claude" else where(m)
cards = lambda: [m for m in seen if m["t"] == "limited"]
warm = lambda: [m for m in soak.got("claude")] if os.path.exists(f"{soak.MODE}.log") else []


def setup(voice="none", **more):
    how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = voice, "off", ["none"]
    for table, new in more.items(): parts.NOW[table].update(new)
    seen.clear()
def server(voice="none", **more):
    """The program's own way to start, up to the point where the bar is ready."""
    setup(voice, **more); sv = app.Server(port=soak.free(), logs=OUT / "data/calls"); push = sv.push; sv.push = lambda **m: (seen.append(m), push(**m)); sv.ahead(); t = time.time(); sv.prepare(); sv.took = time.time() - t; return sv
def session(): return app.Session(soak.push, set(), OUT / "data/calls", None, app.missing())
def quick(s, text="set a timer for ten minutes"): return ask(s, text)


def words():
    was = parts.NOW; s = Fake(limited=None, terppilot=None, spare=Fake(could=lambda *_: ""))
    try:
        setup(); x = offline.Limited(s); check("a plan: it names it and promises no more than is so", x.text() == "I cannot reach Claude, so only short commands work now. The rest works again by itself once it is back.", x.text()); check("the bar says it shorter", x.card()["text"] == "No connection to Claude" and x.card()["fix"] == "", x.card())
        at = lambda address: setup(brain=dict(use="local", address=address, model="m")) or (x.text(), x.card())
        said, card = at("http://localhost:11434/v1"); check("an unreachable Ollama needs starting, not a model change", said.startswith("Ollama does not answer") and all("Start Ollama" in t and "Start menu" in t and "another model" not in t for t in (said, card["sub"])), (said, card))
        said, card = at("http://localhost:1234/v1"); check("an unreachable LM Studio needs its server switched on", all("server in LM Studio's Developer tab" in t for t in (said, card["sub"])), (said, card))
        said, card = at("http://127.0.0.1:5999/v1"); check("one without a name goes by its port", said.startswith("The model server on port 5999 does not answer") and "check the port" in card["sub"], (said, card))
        said, card = at("http://192.0.2.7:11434/v1"); check("one on another PC is not called this PC's", said.startswith("I cannot reach 192.0.2.7:11434") and "server on that PC" in said and "other PC" in card["sub"], (said, card))
        gone = [CLAUDE]; setup(); check("a sign-in that needs the connection waits for it, any other does not", offline.later("claude", "out", gone) and not offline.later("claude", "missing", gone) and not offline.later("claude", "out", []) and not offline.later("chatgpt", "out", [("x", "y", 1)]))
        check("a Claude plan check that needs the internet waits for it too, an override does not", offline.later("claude", "metered", gone) and offline.later("claude", "unverified", gone) and not offline.later("claude", "override", gone))
        setup(thinker=dict(use="local", address="http://127.0.0.1:1234/v1")); check("only the one for hard questions is not there: that is said", offline.lacks(s, [parts.where(parts.NOW["thinker"])]) == "LM Studio does not answer, so hard questions have to wait", offline.lacks(s, [parts.where(parts.NOW["thinker"])])); voice = ("ChatGPT", "192.0.2.1", 1); was_, parts.VOICE = parts.VOICE, voice; parts.NOW["voice"]["use"] = "chatgpt"; check("only the live voice is not there: it is not put down to another one", offline.lacks(s, [voice]) == "ChatGPT does not answer, so there is no live voice yet, but you can type", offline.lacks(s, [voice])); parts.VOICE = was_; check("nothing is missing: nothing is said", offline.lacks(s, []) == "")
    finally: parts.NOW = was


def train():
    (OUT / "data").mkdir(exist_ok=True); (OUT / "data/timers.json").write_text(json.dumps([dict(at=time.time() - 5, what="to call Sam", kind="reminder")]), "utf-8")
    net.off(); n = len(warm()); sv = server(voice="chatgpt"); s = sv.session; kinds = [m["t"] for m in seen]
    check("no internet: it starts all the same, and soon", s and "ready" in kinds and "broken" not in kinds and sv.took < 12 * SLOW, (f"{sv.took:.1f} s", kinds)); check("the bar says why, after it is ready", cards() and cards()[-1]["on"] and cards()[-1]["text"] == "No connection to Claude" and kinds.index("limited") > kinds.index("ready"), cards())
    check("nothing was asked of a model that is not there", len(warm()) == n, len(warm()) - n); check("a reminder that was due while it was closed comes up", until(lambda: any("call Sam" in x for x in texts("ring")), 5) and [m["t"] for m in seen].index("limited") < max(i for i, m in enumerate(seen) if m["t"] == "ring"), texts("ring"))
    r = quick(s); check("a short command works", r[0] == "done" and s.timers.list and r[2] < 3 * SLOW, r)
    r = ask(s, "write a poem about trains"); check("what needs the model: the truth, within moments", r[0] == "error" and r[1].startswith("I cannot reach Claude, so only short commands") and r[2] < 5 * SLOW, r)
    ask(s, "write another poem"); r = quick(s, "set a timer for five minutes"); check("and the next short command does not wait behind it", r[0] in ("done", "answer") and r[2] < 3 * SLOW, r); check("no process piles up from failed requests", len(warm()) == n and not soak.kids("claude"), len(warm()) - n)
    box = []; threading.Thread(target=lambda: box.append(s.errand("sum up my morning", 60, waits=True)), daemon=True).start(); until(lambda: any("planned for now" in x for x in texts("result")), 8); check("something planned is due: it is kept, not failed", not box and any("planned for now" in x for x in texts("result")), (box, texts("result")))
    r = quick(s); check("and holds nothing up", r[0] == "done", r)
    try: s.start("v=0", None); talk = "opened"
    except Exception as e: talk = str(e)
    net.on(); t = time.time(); check("the internet is back: the brain joins by itself", until(lambda: not s.limited, 15) is True and not isinstance(s.terppilot.brain, offline.Absent), (f"{time.time() - t:.1f} s", talk)); check("the bar says so", cards()[-1]["on"] is False and "again" in cards()[-1]["text"], cards()[-1])
    check("what was planned is done now, once", until(lambda: box, 10) and box[0]["say"] == "Fine." and sum("sum up my morning" in m["what"] for m in warm()) == 1, box); check("and he can ask again", ask(s)[1] == "Fine."); check("the one for hard questions came as well", until(lambda: s.thinker, 10) and not s.thinker.gone())
    until(lambda: s.voice.p, 5); check("and the live voice", s.voice.p is not None and s.start("v=0", None) and s.state == "live", s.state); s.end("", s.call); return s


def hotel():
    """Something answers there and it is still no use."""
    setup(); how(claude="drops"); s = session(); check("the first question fails: it starts limited", s.limited and until(lambda: s.limited and s.limited.failed, 10)); r = ask(s, "write a poem"); check("he hears it at once, not after ten minutes", r[0] == "error" and "cannot reach Claude" in r[1] and r[2] < 5 * SLOW, r)
    check("a short command works", quick(s)[0] == "done"); check("he is not told again and again", len(cards()) <= 1, cards()); how(claude="limit"); ask(s, "write a poem"); until(lambda: s.limited.why, 40); r = ask(s, "write a poem"); check("the plan is used up: then that is what he hears", "resets 3pm" in r[1] and "only short commands" in r[1], r)
    how(); ask(s, "write a poem"); check("it works again: it joins", until(lambda: not s.limited, 10) is True and ask(s)[1] == "Fine."); until(lambda: s.thinker, 10); return s


def starting():
    """It is back, and the planner needs a while: a request waits for that one, and no second one is started."""
    net.off(); setup(); s = session(); made, new, go = [], s.new_brain, threading.Event(); s.new_brain = lambda *a, **k: made.append(1) or go.wait(20) and new(*a, **k); net.on(); until(lambda: made, 10); r = later(s, "write a poem"); time.sleep(2.5)
    check("he is told that it is just starting", any("just starting" in x for x in texts("step")), texts("step")); go.set(); r = r(20); check("the request goes on with the planner that was on its way", r and r[1] == "Fine." and len(made) == 1, (r, made))
    until(lambda: s.thinker, 10); s.warming.join(10); s.close(); net.off(); setup(); s = session(); made.clear(); go.clear(); new = s.new_brain; s.new_brain = lambda *a, **k: made.append(1) or go.wait(20) and new(*a, **k); net.on(); until(lambda: made, 10); r = later(s, "write a poem"); time.sleep(.5); s.stop(); t = time.time(); r = r(5)
    check("Stop ends that waiting", r and r[0] == "stopped" and time.time() - t < 2 * SLOW, r); s.close(); go.set(); time.sleep(1); check("closed while it starts: no planner is left over", until(lambda: not soak.kids("claude"), 5), len(soak.kids("claude")))


def signin():
    was, how_ = accounts.state, ["out"]; accounts.state = lambda who: how_[0]
    try:
        net.off(); sv = server(); s = sv.session; check("signed out and offline: short commands work", s and s.limited and quick(s)[0] == "done"); net.on(); check("online again: the bar offers the sign-in, once", until(lambda: cards()[-1]["fix"] == "claude", 10) and "Sign in" in cards()[-1]["text"] and len(cards()) == 2, cards())
        r = ask(s, "write a poem"); check("and a request says it too", "Sign in to Claude" in r[1], r); how_[0] = "in"; check("signed in: it goes on by itself", until(lambda: not s.limited, 10) is True and ask(s)[1] == "Fine." and cards()[-1]["fix"] == ""); until(lambda: s.thinker, 10)
        w = getattr(s, "warming", None); w and w.join(10); s.close(); plan = ["metered"]; was_plan, accounts.claude_plan = accounts.claude_plan, lambda: plan[0]
        try:
            net.off(); setup(brain=dict(use="claude", plan_only=True)); sv = app.Server(port=soak.free(), logs=OUT / "data/calls"); push = sv.push; sv.push = lambda **m: (seen.append(m), push(**m)); sv.ahead(); stop = threading.Timer(5, sv.closed.set); stop.start(); sv.prepare(); stop.cancel(); s = sv.session
            check("metered Claude plan offline: short commands work", s and s.limited and quick(s)[0] == "done", (bool(s), seen[-2:]))
            s = s or session(); net.on(); check("online again with metered plan_only: the bar offers Sign in with a Claude plan", until(lambda: cards() and cards()[-1]["fix"] == "claude", 10) and "Claude plan" in cards()[-1]["text"], cards())
            plan[0] = "override"; s.limited.nudge.set(); check("a local override drops the sign-in button", until(lambda: cards() and cards()[-1]["fix"] == "" and "Claude settings" in cards()[-1]["text"], 10), cards())
            plan[0] = "in"; s.limited.nudge.set(); check("fixed plan_only sign-in: it joins by itself", until(lambda: not s.limited, 10) is True and ask(s)[1] == "Fine." and cards()[-1]["fix"] == ""); until(lambda: s.thinker, 10); return s
        finally: accounts.claude_plan = was_plan
    finally: accounts.state = was


def choose():
    """He changes something on the settings page while the model is away."""
    net.off(); setup(); s = session(); new = copy.deepcopy(parts.NOW); new["addons"]["use"] = ["none", "lists"]; swap, _ = choices.refit(s, new, threading.Event()); parts.NOW = new; swap(); check("an add-on is switched on, without a planner", "lists" in s.host.addons and s.limited and isinstance(s.terppilot.brain, offline.Absent))
    r = quick(s, "add milk to my shopping list"); check("and works", r[0] in ("done", "answer") and "ilk" in r[1], r); one = Fake(close=lambda: None, kill=lambda: None, drop=lambda: True, gone=lambda: False, long=9e9, ask=lambda text, heard=None, picture=None: heard('{"do":"answer","say":"From here."}') or dict(text="", final="", first=0, total=0)); made = s.new_brain
    s.new_brain = lambda setup=None, addons=None: one if (setup or parts.NOW)["brain"]["use"] == "local" else made(setup, addons); s.new_thinker = lambda setup=None: one; new = copy.deepcopy(new); new["brain"] = new["thinker"] = dict(use="local", address="http://127.0.0.1:1/v1", model="m", context=32768, sees=False, effort="", extra={}); s.warm_search = lambda: None
    swap, _ = choices.refit(s, new, threading.Event()); parts.NOW = new; swap(); check("he picks another model: that one takes over, and nobody waits for the old one", until(lambda: not s.limited, 5) is True and s.terppilot.brain is one and cards()[-1:] and cards()[-1]["on"] is False, cards()); r = ask(s, "write a poem"); check("and it answers", r[1] == "From here.", r); net.on(); return s


def other():
    """What is no matter of the connection still ends the start, and an ordinary start is as it was."""
    setup(); s = app.Session(soak.push, set(), OUT / "data/calls"); check("everything is there: nothing is limited, and nothing is said", not s.limited and not cards() and ask(s)[1] == "Fine."); s.close(); setup(); how(claude="limit")
    try: app.Session(soak.push, set(), OUT / "data/calls").close(); why = ""
    except RuntimeError as e: why = str(e)
    check("the plan is used up at the start: that is said as before", "resets 3pm" in why, why); net.off(); setup(); s = session(); w = s.limited; s.close(); net.on(); check("closed meanwhile: nobody goes on looking", until(lambda: not any(t.name == "offline" for t in threading.enumerate()), 8) and w.absent())


class Home(brain.Warm):
    """The spare model, on a server of his own. It only counts who is alive."""
    alive, long, cut, name, slow, careful = [], 100_000, 0, "", False, True
    def __init__(self): self.alive.append(self)
    def ask(self, text, on_text=None, picture=None):
        said = "Thought at home." if "What they want now" in text else '{"do":"think"}' if "hard one" in text.split("Goal: ")[-1] else '{"do":"answer","say":"From the spare."}'; on_text and "Warm up" not in text and on_text(said + "\n"); return dict(text=said, final=said, first=0, total=0)
    def gone(self): return self not in self.alive
    def drop(self): return True
    def kill(self): self in self.alive and self.alive.remove(self)
    close = kill


def stands():
    """[spare] is set and the usual model is away when it starts: then that one does the work, and the bar says no more and no less."""
    made, home = brain.made, Net(); at = f"http://127.0.0.2:{home.port}/v1"; brain.made = lambda m, *a: Home() if m["use"] == "local" else made(m, *a); mine = dict(use="local", address=at, model="q", context=32768, sees=False, effort="", extra={}, key="")
    try:
        net.off(); sv = server(spare=mine); s = sv.session; how(claude="drops"); check("the usual model is away at the start: the spare has its place", until(lambda: isinstance(s.terppilot.brain, Home), 8) is True and not s.limited, s.terppilot.brain); r = ask(s, "write a poem"); check("and does what needs a model", r[1] == "From the spare.", r); r = ask(s, "a hard one"); check("a hard question too", r[1] == "Thought at home." and r[2] < 8 * SLOW, r)
        said = texts("note") + texts("step"); check("the bar does not say that anything has to wait, and says who took over", not any("have to wait" in x or "does too" in x for x in said) and until(lambda: any("takes over" in x for x in texts("note") + texts("step")), 6) and not cards(), (said, cards())); s.close(); check("nobody is left over", until(lambda: not Home.alive, 5) is True, len(Home.alive))
        home.off(); sv = server(spare=mine); s = sv.session; check("neither is there: short commands", s.limited and cards()[-1]["on"] and quick(s)[0] == "done"); home.on(); check("the spare comes up first: it joins", until(lambda: not s.limited, 12) is True and ask(s, "write a poem")[1] == "From the spare."); check("and the bar does not claim that all is as usual", cards()[-1]["on"] is False and "Everything" not in cards()[-1]["text"], cards()[-1])
        s.close(); home.off(); seen.clear(); sv = server(spare=mine); s = sv.session; real = s.new_brain; s.new_brain = lambda *a: (_ for _ in ()).throw(RuntimeError("no such model")); home.on(); until(lambda: s.limited.vain, 12); s.spare.bad = 0; n = s.limited.looks; [s.limited.nudge.set() or time.sleep(.2) for _ in range(5)]; until(lambda: s.limited.looks > n + 2, 5)
        check("the spare does not work either: that is said once", s.limited and s.limited.looks > n and sum("does not work" in x for x in texts("note")) == 1, texts("note")); s.new_brain = real; s.limited.vain = 0; s.spare.bad = 0; s.limited.nudge.set(); check("it works later: it joins", until(lambda: not s.limited, 12) is True)
        net.on(); o = spare.OUT.get("brain"); o and setattr(o, "at", 0); check("the usual one is back: it has its place again", until(lambda: not isinstance(s.terppilot.brain, Home), 12) is True and ask(s, "write a poem")[1] == "Fine."); return s
    finally: brain.made = made; home.s and home.off(); net.s or net.on()


def comes():
    """It comes and goes, and what he is told goes with it."""
    net.off(); setup(); s = session()
    for _ in range(6): net.on(); time.sleep(.15); net.off(); s.limited and s.limited.nudge.set(); time.sleep(.15)
    r = quick(s); check("the network comes and goes: short commands work", r[0] in ("done", "answer"), r); net.on(); check("then it stays: it joins", until(lambda: not s.limited, 15) is True and ask(s)[1] == "Fine."); until(lambda: s.thinker, 10); s.warming.join(10); time.sleep(.5); check("one of each is alive, not more", len(soak.kids("claude")) <= 3, len(soak.kids("claude"))); s.close(); was = accounts.state; accounts.state = lambda who: "out"
    try:
        net.off(); sv = server(); s = sv.session; net.on(); until(lambda: cards()[-1]["fix"] == "claude", 10); net.off(); check("signed out, and then the connection goes as well: the bar says that, and offers no sign-in that cannot work", until(lambda: cards()[-1]["fix"] == "" and cards()[-1]["text"] == "No connection to Claude", 12) is True, cards()[-1]); r = ask(s, "write a poem"); check("and so does the answer", "cannot reach Claude" in r[1], r)
        net.on(); check("and back", until(lambda: cards()[-1]["fix"] == "claude", 12) is True)
    finally: accounts.state = was
    s.limited.nudge.set(); until(lambda: not s.limited, 10); until(lambda: s.thinker, 10); r = ask(s, "set a timer for ten minutes and write a poem about it"); check("and then all of it", r[0] in ("done", "answer"), r); s.close(); net.off(); setup(); s = session(); n = len(s.timers.list); r = ask(s, "set a timer for ten minutes and write a poem about trains"); check("half of a request is a short command: he is not told that all is done", r[0] == "error" and "cannot reach" in r[1], (r, len(s.timers.list) - n)); net.on(); until(lambda: not s.limited, 10); until(lambda: s.thinker, 10); return s


def delayed_search():
    """A request can get there between assigning the warm-up thread and starting it."""
    from unittest.mock import patch
    s = object.__new__(app.Session)
    setup = {"brain": {"use": "claude", "plan_only": True}}
    s.search_setup = lambda: setup
    s.terppilot = Fake(halted=False, gone=lambda: False)
    s.searcher, s.gone = None, False
    made, closed, requests = [], [], []

    def make(*args):
        helper = Fake(gone=lambda: False, close=lambda: closed.append(helper))
        made.append(helper)
        return helper

    class Worker:
        def __init__(self, target, daemon):
            self.target = target

        def is_alive(self):
            return False

        def start(self):
            if self is s.warming:
                requests.append(s.mind_for("web"))
                self.target()

    s.search_brain = make
    with patch.object(app, "threading", Fake(Thread=Worker)), patch.object(app, "parts", Fake(now=lambda: setup, NOW=setup)):
        s.warm_search()
        check("a delayed warm-up leaves the request's helper alone", len(made) == 1 and requests[0] is s.searcher and not closed)
        def quit_during_check():
            s.gone = True
            return False
        s.searcher.gone = quit_during_check
        try:
            s.mind_for("web")
        except app.Halt:
            pass
        else:
            check("a request cannot take the helper after quit", False)


def race():
    """What is just being started when something else happens may not stay alive with nobody who knows it."""
    delayed_search()
    net.off(); setup(); s = session(); go, waiting, new, search = threading.Event(), [], s.new_thinker, s.search_brain
    def held(role, make):
        b = make(); waiting.append((role, threading.current_thread())); go.wait(20); return b
    s.new_thinker, s.search_brain = lambda: held("thinker", new), lambda: held("search", search)
    net.on(); check("both helpers are starting", until(lambda: sorted(role for role, _ in waiting) == ["search", "thinker"], 12) is True and not s.limited)
    s.close(); go.set()
    for _, t in waiting: t.join(10)
    check("closed just after it joined: nothing stays", all(not t.is_alive() for _, t in waiting) and until(lambda: not soak.kids("claude"), 3) is True, len(soak.kids("claude")))
    net.off(); setup(); s = session(); go, made, new = threading.Event(), [], s.new_thinker
    def slow(*a): made.append(1); go.wait(20); b = new(*a); len(made) > 1 and threading.current_thread().name == "asks" and time.sleep(1.5); return b
    s.new_thinker = slow; net.on(); until(lambda: made, 12); box = []; t = threading.Thread(target=lambda: box.append(s.mind_for("")), daemon=True, name="asks"); t.start(); until(lambda: len(made) > 1 and hasattr(s, "warming"), 5); go.set(); t.join(20); s.warming.join(10); check("a hard question while the thinker starts: one is kept", until(lambda: len(soak.kids("claude")) <= 3, 3) and box and box[0] is s.thinker and not box[0].gone(), len(soak.kids("claude"))); s.close()
    net.off(); setup(); how(claude="limit"); s = session(); net.on(); until(lambda: s.limited.failed, 20); s.limited.failed = 15; s.limited.nudge.set(); until(lambda: s.limited.failed > 15, 10); one = Home(); made = s.new_brain; s.new_brain = lambda setup=None, addons=None: one; s.new_thinker = lambda setup=None: Home(); s.warm_search = lambda: None; other = copy.deepcopy(parts.NOW); other["brain"] = other["thinker"] = dict(use="local", address="http://127.0.0.1:1/v1", model="m", context=32768, sees=False, effort="", extra={})
    swap, _ = choices.refit(s, other, threading.Event()); parts.NOW = other; swap(); check("another model after many vain looks: the bar knows at once", until(lambda: cards()[-1]["on"] is False, 3) is True and s.terppilot.brain is one, cards()[-1]); s.close(); return None


def thinks():
    """Only the one for hard questions is away."""
    setup(); s = session()
    if not until(lambda: s.thinker and not s.waking.is_alive() and hasattr(s, "warming") and not s.warming.is_alive(), 10):
        check("the thinker is ready and both warm-ups finished", False)
        return s
    s.thinker.close(); s.thinker = None; gone = offline.line.Away(("LM Studio", "127.0.0.1", soak.free()))
    def nobody(*_): raise gone
    s.new_thinker = nobody; how(steps=[dict(do="think")]); r = later(s, "why is the sky blue on earth and red on mars", 60); check("a hard question waits for its model", until(lambda: s.away, 10) is True); s.jobs.put((s.epoch, "plan", [], Fake(waits=True, begin=lambda: False, put=lambda *_: None))); time.sleep(1); check("something planned does not end it", s.away); t = time.time(); q = quick(s)
    check("what he asks next does not wait ten minutes behind it", q[0] in ("done", "answer") and time.time() - t < 5 * SLOW, q); r = r(10); check("and he hears that the question was let go", r and r[0] == "error" and "let the question" in r[1], r)
    later(s, "why is the sky blue on earth and red on mars", 60); until(lambda: s.away, 10); s.stop(); check("Stop ends the wait", until(lambda: not s.away and not s.active, 5) is True); how(); return s


ALL = dict(words=words, train=train, hotel=hotel, starting=starting, signin=signin, choose=choose, other=other, stands=stands, comes=comes, race=race, thinks=thinks)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True); how(); s = None
        try: s = ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
        if net.s is None: net.on()
        w = getattr(s, "warming", None); w and w.join(10); s and s.close(); (OUT / "data/timers.json").unlink(missing_ok=True)
    check("no thread died", not soak.died, soak.died); soak.clear_up()
    print("FAILED: " + ", ".join(soak.failed) if soak.failed else "offline: all good", flush=True); os._exit(bool(soak.failed))
