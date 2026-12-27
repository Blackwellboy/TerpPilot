"""He changes his mind while the brain still writes. How soon does it start anew, does it know all that was said, and is nothing of the old answer carried out any more?

    python lab/warm_test.py             no model, no window, no sound. Under a minute
    python lab/warm_test.py times       "No, the other one.", 20 times for each brain: how long until its first new step
    python lab/aside.py lab/warm_test.py window      the part with a real page, in a test Chrome on the hidden desktop
    python lab/warm_test.py real        the same five times with the real Claude, which costs some of the plan. The window is still a pretend one

The programs behind the brains are stand-ins that speak their protocol, each a process or a server of its own. The Codex here keeps to what the real one did on 2026-12-23
(codex 0.166.0): its conversations run side by side, a stop skips the hooks, and what is put into one with thread/inject_items is part of it from then on.
"""
import json, os, shutil, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.stdout.reconfigure(encoding="utf-8")


def answer(text):
    """What the model writes, with the pauses in front of each piece. "q7 x40" gives forty words "q7"; a goal gives 16 steps, one every .3 s, for the first one (id 100 and on) or the other one (id 200 and on)."""
    if "Goal: " in text or "other one" in text:
        id = 200 if "other one" in text else 100
        return [(.6 if n == 0 else .3, json.dumps(dict(do="click", id=id + n)) + "\n") for n in range(16)] + [(.1, '{"do":"answer","say":"ok"}\n')]
    tag, n = (text.split() + ["x1"])[:2]
    return [(.02, tag + " ")] * int(n[1:]) if n[1:].isdigit() else [(0, "ok")]


def codex(how):
    door, threads = threading.Lock(), {}        # thread: what it knows, and what it is at
    def out(**m):
        with door: sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
    def note(**m):
        with door, open(os.environ["SEEN"], "a", encoding="utf-8") as f: f.write(json.dumps(m) + "\n")
    def turn(id, at, text):
        t, n = threads[at], f"turn{id}"; say = lambda method, **p: out(method=method, params=dict(threadId=at, turnId=n, **p))
        t.update(on=n, stop=False); out(id=id, result=dict(turn=dict(id=n))); note(put=text, thread=at, knows=t["knows"]); t["knows"] = [*t["knows"], ["user", text]]; said = ""
        for pause, piece in answer(text):
            time.sleep(pause)
            if t["stop"]: break
            said += piece; say("item/agentMessage/delta", delta=piece)
            if "falls" in text: os._exit(1)
            if "reaches" in text and len(said) > 80: say("item/started", item=dict(type="commandExecution"))
        else:
            say("item/completed", item=dict(type="agentMessage", text=said, phase="final_answer"))
            if "hooks" in how: say("hook/started"); time.sleep(.3); note(hook=text); say("hook/completed")
        t["knows"] = [*t["knows"], ["assistant", said]]; t["on"] = None
        say("thread/tokenUsage/updated", tokenUsage=dict(total=dict(inputTokens=0, cachedInputTokens=0, outputTokens=0))); say("turn/completed", turn=dict(status="interrupted" if t["stop"] else "completed"))
    for line in sys.stdin:
        m = json.loads(line); do, p, id = m.get("method"), m.get("params") or {}, m.get("id"); t = threads.get(p.get("threadId"))
        if id is None: continue
        if do == "turn/start":
            if t["on"]: note(wrong="a question into a conversation that is at work"); continue
            t["on"] = "soon"; threading.Thread(target=turn, args=(id, p["threadId"], p["input"][-1]["text"]), daemon=True).start(); continue
        if do == "thread/start": threads[f"t{id}"] = dict(knows=[], on=None, stop=False)
        if do == "thread/inject_items":
            if "old" in how: out(id=id, error=dict(code=-32600, message="unknown method")); continue
            if t["on"]: note(wrong="told while at work")
            t["knows"] = [*t["knows"], *([i["role"], i["content"][-1]["text"]] for i in p["items"])]
        if do == "turn/interrupt": t["stop"] = t["on"] == p["turnId"]; note(stop=1)
        out(id=id, result={"mcpServerStatus/list": dict(data=[]), "account/read": dict(account=dict(type="chatgpt")), "thread/start": dict(thread=dict(id=f"t{id}")), "hooks/list": dict(data=[dict(hooks=[dict(eventName="stop", enabled=True)] if "hooks" in how else [], errors=[])])}.get(do, {}))
    os._exit(0)


def claude():
    door, put, turn = threading.Lock(), threading.Semaphore(0), dict(on=False, stop=False); waiting = []
    def out(**m):
        with door: sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
    ev = lambda **e: out(type="stream_event", event=e)
    def work():
        while True:
            put.acquire(); text, said = waiting.pop(0), ""; turn.update(on=True, stop=False); ev(type="message_start")
            for pause, piece in answer(text):
                end = time.perf_counter() + pause
                while time.perf_counter() < end and not turn["stop"]: time.sleep(.005)
                if turn["stop"]: break
                said += piece; ev(type="content_block_delta", delta=dict(type="text_delta", text=piece))
            turn["on"] = False
            if turn["stop"]: out(type="result", subtype="error_during_execution", is_error=True, terminal_reason="aborted_streaming"); continue
            ev(type="message_delta", delta=dict(stop_reason="end_turn")); ev(type="message_stop"); out(type="result", subtype="success", is_error=False, result=said)
    threading.Thread(target=work, daemon=True).start()
    for line in sys.stdin:
        m = json.loads(line)
        if m["type"] == "control_request": turn["stop"] = turn["on"]; out(type="control_response", response=dict(subtype="success", request_id=m["request_id"])); continue
        waiting.append(m["message"]["content"][-1]["text"]); put.release()
    os._exit(0)


if sys.argv[1:2] == ["codex"]: codex(sys.argv[2:])
if sys.argv[1:2] == ["claude"]: claude()

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
import subprocess
import accounts, brain, chatgpt, meter, pauses_test, tongue, words        # before Popen is another one
OUT = Path(tempfile.mkdtemp(prefix="warm-", dir=os.environ.get("TERPPILOT_OUT") or None)); SEEN = OUT / "seen.txt"; os.environ["SEEN"] = str(SEEN); SEEN.write_text("")
real, HOW, failed = subprocess.Popen, [], []
def popen(cmd, *a, **k):
    kind = {"fake-claude": "claude", "fake-codex": "codex"}.get(str(cmd[0])) if isinstance(cmd, list) else None
    return real([sys.executable, __file__, kind, *HOW], *a, **{**k, "cwd": os.getcwd(), "env": dict(os.environ)}) if kind else real(cmd, *a, **k)
if not {"real", "window"} & set(sys.argv): subprocess.Popen, accounts.program, chatgpt.servers, chatgpt.HOME = popen, lambda who: "fake-codex" if who == "chatgpt" else "fake-claude", lambda: [], OUT
if not {"real", "window"} & set(sys.argv): chatgpt.planner_overrides = lambda *a: ([], frozenset())
def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:1200]), flush=True); ok or failed.append(name)
def until(test, wait=8):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r
def seen(what=None): return [m for m in map(json.loads, SEEN.read_text("utf-8").splitlines()) if what is None or what in m]
def made(*how, use="chatgpt"):
    HOW[:] = how; SEEN.write_text(""); b = (brain.CodexBrain if use == "chatgpt" else brain.ClaudeBrain)("m", "RULES"); HOW.clear(); return meter.watch(b, dict(use=use, model="m"))
def asked(b, text):
    """Asks in a thread of its own. box: the pieces that came, and at the end what it was in the end."""
    box = Fake(got=[], first=None, end=None)
    def on(piece): box.first = box.first or time.perf_counter(); box.got.append(piece)
    def go():
        try: box.end = b.ask(text, on)["text"]
        except Exception as e: box.end = repr(e)
    threading.Thread(target=go, daemon=True).start(); return box


def corrections():
    """Three times over: a long answer, given up in the middle, and the next question at once."""
    b = made("hooks"); b.ask("hello x1"); until(lambda: not b.late); took, wrong = [], []
    for i in range(3):
        old = asked(b, f"old{i} x60"); until(lambda: len(old.got) > 5); at = time.perf_counter(); b.drop(); new = asked(b, f"new{i} x3")
        until(lambda: new.end is not None); had = len(old.got); took.append(new.first - at); time.sleep(.2)
        if len(old.got) != had or new.end.split() != [f"new{i}"] * 3 or old.end is None: wrong.append((len(old.got), had, new.end))
    check(f"the new answer begins while the old one is still written (slowest {1000 * max(took):.0f} ms)", max(took) < 1 and not seen("wrong"), took)       # the rest of the old one took 1.1 s, and his hooks .3 s
    check("and nothing of the old one arrives any more", not wrong, wrong)
    b.ask("last x1"); knows = seen("put")[-1]["knows"]; put = [t for who, t in knows if who == "user" and t[0] != "("]; notes = [t for _, t in knows if t[0] == "("]
    check("the conversation that answers knows every question, in the order he asked", put == ["hello x1", "old0 x60", "new0 x3", "old1 x60", "new1 x3", "old2 x60", "new2 x3"], put)
    check("and of each answer nobody waited for, that it was not carried out", len(notes) == 3 and all("carried out" in n for n in notes), notes)
    until(lambda: not any(s.busy for s in b.sides)); b.tidy(); all_ = {m["thread"] for m in seen("put")}
    check("all are told the rest behind it, there are no more than three, and his hooks ran for every answer", not b.late and len(all_) <= 3 >= len(b.sides) and sorted(m["hook"] for m in seen("hook")) == sorted(m["put"] for m in seen("put")) and not seen("stop"), (all_, seen("hook")))
    b.kill()


def random_order():
    """Given up at any moment, or not at all. Whoever is asked next must know the same as if there were only one conversation."""
    import random
    rnd, b, put, wrong = random.Random(3), made("hooks"), [], []
    for i in range(30):
        q = f"q{i} x{rnd.choice((1, 3, 12))}"; box = asked(b, q); put.append(q); time.sleep(rnd.choice((0, 0, .01, .05, .15)))
        if rnd.random() < .5: b.drop()
        else: until(lambda: box.end is not None)
        until(lambda: box.end is not None)
        if set((box.end or "").split()) - {f"q{i}"}: wrong.append(box.end)
    b.ask("last x1"); knows = [t for who, t in seen("put")[-1]["knows"] if who == "user" and t[0] != "("]
    check("30 questions, every second one given up somewhere: none is missing, doubled or out of its place", knows == put and not wrong and not seen("wrong"), (knows, wrong, seen("wrong")))
    b.close(); check("and closing waits for the answers and hooks that still run", until(b.gone) and len(seen("hook")) == len(seen("put")), (len(seen("hook")), len(seen("put"))))


def others():
    b = made(); b.ask("hello x1"); old = asked(b, "old x60"); until(lambda: len(old.got) > 5); b.drop(); new = b.ask("new x3")["text"]
    check("without hooks one conversation is enough: the old answer is cut off", new.split() == ["new"] * 3 and len(b.sides) == 1 and seen("stop") and {m["thread"] for m in seen("put")} == {seen("put")[0]["thread"]}, (new, b.sides)); b.kill()
    b = made("hooks", "old"); b.ask("hello x1"); until(lambda: not b.several); old = asked(b, "old x40"); until(lambda: len(old.got) > 5); b.drop(); new = b.ask("new x3")["text"]
    check("a Codex that cannot be told anything: one conversation, the old answer runs out first, and nothing is lost", new.split() == ["new"] * 3 and not b.several and len(seen("hook")) >= 2 and not seen("wrong"), (new, b.several, seen("wrong"))); b.kill()
    b = made("hooks"); box = asked(b, "falls x9"); check("a Codex that ends in the middle is noticed", until(lambda: box.end is not None) and "exited" in box.end and until(b.gone), box.end)
    b = made("hooks"); b.ask("hello x1"); until(lambda: not b.late); old = asked(b, "reaches x60"); until(lambda: len(old.got) > 2); b.drop(); check("an answer nobody reads any more reaches for a tool: Codex is ended", until(b.gone, 3)); b.kill()
    cut, brain.CodexBrain.MOST = brain.CodexBrain.MOST, 1; b = made("hooks"); b.ask("hello x1"); until(lambda: not b.late); old = asked(b, "old x60"); until(lambda: len(old.got) > 5); at = time.perf_counter(); b.drop(); b.ask("new x3"); took = time.perf_counter() - at; b.kill(); brain.CodexBrain.MOST = cut
    check(f"with one conversation alone it would have waited ({1000 * took:.0f} ms), so this test can fail", took > 1, took)


class Server:
    """A model at home: OpenAI's chat protocol on this PC."""
    def __init__(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        class Door(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]; text = text if isinstance(text, str) else text[-1]["text"]
                self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
                try:
                    for pause, piece in answer(text):
                        time.sleep(pause); self.wfile.write(("data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(content=piece), finish_reason=None)])) + "\n\n").encode()); self.wfile.flush()
                    self.wfile.write(b"data: [DONE]\n\n")
                except OSError: pass
        self.at = ThreadingHTTPServer(("127.0.0.1", 0), Door); self.at.daemon_threads = True; threading.Thread(target=self.at.serve_forever, daemon=True).start()
    address = property(lambda self: f"http://127.0.0.1:{self.at.server_port}/v1")


def through_the_app(name, b, rounds, waits=(1.0, .3, 2.8), window=None, other=lambda id: id >= 200):
    """The app's own session and planner, with this brain behind them. "Open the first one." is heard, and so many seconds later he begins to say "No, the other one.", which takes him .8 s.
    The clock starts when this PC's ears have written it down. Until then the microphone tells that he talks."""
    took, wrong = [], []
    for i in range(rounds):
        c = pauses_test.Call(("Open the first one.", "No, the other one."), "local"); s, L = c.s, c.terppilot; L.brain = b
        if window: s.desktop.current().describe = lambda: window
        now = time.perf_counter(); s.turn_here(c.halves[0], now - 1.5, now - .2); time.sleep(waits[i % len(waits)])
        s.ears.since, s.ears.talking = time.perf_counter(), True; time.sleep(1.05)
        now = time.perf_counter(); t0 = c.now(); s.turn_here(c.halves[1], s.ears.since, now - .25); s.ears.talking = False; until(lambda: any(other(id) for _, id, _ in c.did), 12); time.sleep(.7)
        new = [t for t, id, _ in c.did if other(id)]; late = [(round(t - t0, 2), goal) for t, id, goal in c.did if not other(id) and t > t0 + .02]
        took.append(new[0] - t0 if new else 99); late and wrong.append((i, late)); s.state = "over"; L.halted = True; b.drop(); until(lambda: not b.asking)        # each round is an app of its own, and an app has one question at a time
    took.sort(); print(f"      {name}: middle {1000 * took[len(took) // 2]:.0f} ms, fastest {1000 * took[0]:.0f}, slowest {1000 * took[-1]:.0f}, old steps after his words: {len(wrong)}", flush=True)
    return took, wrong


def times(rounds):
    """The model itself needs .6 s for its first step here."""
    server = Server(); all_ = []
    for name, make in (("Claude", lambda: made(use="claude")), ("ChatGPT, no hooks", made), ("ChatGPT, with hooks", lambda: made("hooks")), ("a model at home", lambda: brain.OpenBrain("m", "RULES", server.address, context=131072))):
        b = make(); b.ask("hello x1"); all_.append(threading.Thread(target=through_the_app, args=(name, b, rounds)))
    [t.start() for t in all_]; [t.join() for t in all_]


def last_moment():
    """A step is ready, and while the window is read for it he goes on, or the cursor goes somewhere else. The planner itself, with a pretend window and hands that write down what they did."""
    import pilot, native
    here = native.u.GetDesktopWindow(); native.kind, native.press, native.popups, native.title = lambda *_: "", lambda *_: False, lambda *_: [], lambda *_: ""
    class Brain:
        long, name, short, slow, dropped = 10 ** 9, "written", True, False, False
        def __init__(self, *out): self.out, self.asked, self.before = list(out), [], lambda: None
        def ask(self, text, on_text=None, picture=None): self.asked.append(text); self.before(); on_text(out := self.out.pop(0) if self.out else '{"do":"answer","say":"ok"}\n'); return dict(text=out, final=out)
        def gone(self): return False
        def drop(self): return False
    def run(answers, late=None, moves=None, goal="Open the first one"):
        w = pilot.Window(None, 1, here); w.title, w.options, w.snapshot, w.at, w.text, w.labels = "Guests", {}, "s", dict(window_id=here, pid=1), "", []; did = []; w.box = (1, "Edit", "Notes")
        w.rows = {1: dict(role="Edit", label="Notes", value="", enabled=True), 2: dict(role="Button", label="First", enabled=True), 3: dict(role="Button", label="Other", enabled=True), 4: dict(role="MenuItem", label="View", enabled=True)}
        w.read = lambda: w; w.cursor = lambda: dict(zip(("id", "role", "label"), w.box)) if w.box else None
        def call(what, **k): what in ("bring_to_front",) or did.append((what, k.get("element_token", k.get("text", k.get("key", k.get("path")))))); return dict(ok=True, ms=1, text="", data={})
        b = Brain(*answers); b.before = lambda: moves and len(b.asked) == 1 and setattr(w, "box", moves); L = pilot.TerpPilot(Fake(call=call), b, lambda *_: True); L.reflex, L.pointed = (lambda *a, **k: None), lambda g: ""
        r = L.run(goal, w, 6, Fake(describe=lambda w: "", current=lambda: w, front=here), [], late=late); return r, did, b
    line = lambda **s: json.dumps(s) + "\n"
    for step in (dict(do="click", id=2), dict(do="set", id=1, value="first"), dict(do="type", text="first"), dict(do="key", keys="space"), dict(do="menu", path=["View", "First"])):
        says = ["", "Open the first one no the other one"]; r, did, b = run([line(**step), line(do="click", id=3)], late=lambda: says.pop(0) if says else "")
        check(f"he goes on while a {step['do']} is being got ready: it is not done, and the brain is told all of it", did == [("click", "s:3")] and len(b.asked) >= 2 and "no the other one" in b.asked[1], (did, b.asked[1:2], r))
    says = ["", None]; r, did, b = run([line(do="click", id=2)], late=lambda: says.pop(0) if says else None); check("he says nothing more: it is done, once", did == [("click", "s:2")], (did, r))
    n = []; r, did, b = run([line(do="click", id=2)], late=lambda: n.append(1) or time.sleep(.3 if len(n) == 2 else 0) or ""); check("he spoke, and it was no part of it: done once, after another look", did == [("click", "s:2")] and len(n) >= 3, (did, n))
    n = []; r, did, b = run([line(do="click", id=2)], late=lambda: n.append(1) or time.sleep(.3) or ""); check("somebody talks on and on: the step is done all the same, once", did == [("click", "s:2")] and len(n) < 6, (did, n))
    first = [line(do="click", id=2) + line(do="click", id=2), line(do="click", id=3)]; says = ["", "", "", "Open the first one and the other one"]; r, did, b = run(first, late=lambda: says.pop(0) if says else "")
    check("one step is done already: the brain is told that, and what comes now", did == [("click", "s:2"), ("click", "s:3")] and "already ran" in b.asked[1] and "and the other one" in b.asked[1], (did, b.asked[1:2]))
    for step, name in ((dict(do="type", text="Dear Ada"), "text"), (dict(do="key", keys="enter"), "enter")):
        r, did, b = run([line(**step), line(do="click", id=3)], moves=(9, "Edit", "Search")); check(f"the cursor went to another box after the look: {name} does not go there, and the brain looks again", did == [("click", "s:3")] and "Search" in b.asked[1], (did, b.asked[1:2]))
        r, did, b = run([line(**step)], moves=(9, "Edit", "Notes")); check(f"the same box, only drawn anew: {name} goes there", len(did) == 1, (did, b.asked[1:2]))
        r, did, b = run([line(**step)], moves=None); check(f"nothing changed: {name} goes there at once", len(did) == 1 and len(b.asked) <= 2, (did, b.asked[1:2]))
    r, did, b = run([line(do="key", keys="escape")], moves=(9, "Edit", "Search")); check("a key that does not belong to a box is pressed all the same", len(did) == 1, did)


def dictated():
    """The box he dictates into is the page of the last job, and that one was stopped."""
    import page
    for name, says, want in (("a stop from before does not hold up what he dictates now", lambda n: True, ["one", "shift+enter", "two", "shift+enter", "three"]), ("a stop in the middle does", lambda n: n > 2, ["one", "shift+enter", "two"])):
        did, n = [], []; box = type("Box", (page.Page,), dict(fox=False, body=()))
        box = box.__new__(box); box.quit, box.chars, box.chord = lambda: n.append(1) or says(len(n)), did.append, did.append
        try: box.write("one\ntwo\nthree", True)
        except page.Stop: pass
        check(name, did == want, did)


def in_chrome():
    """The same with a real page: a box that the page itself jumps to after the look, and a stop in the middle of a long text."""
    import http.server
    import lab_chrome as lc, pilot; from hands import Hands; from desktop import Desktop
    page = """<title>Letters</title><h1>Letters</h1><p>Write to your guests here.</p><form onsubmit="sent.textContent='sent: '+q.value;return false"><label>Search<input id=q value=old></label><button>Go</button></form>
<label>Notes<textarea id=n rows=9 cols=60></textarea></label><p id=sent>nothing sent</p>""".encode()
    class Door(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(page)
    door = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Door); threading.Thread(target=door.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{door.server_port}/"
    class Brain:
        long, name, short, slow, dropped = 10 ** 9, "written", True, False, False
        def ask(self, text, on_text=None, picture=None): self.asked.append(text); self.do(len(self.asked)); on_text(out := self.out.pop(0) if self.out else '{"do":"answer","say":"ok"}\n'); return dict(text=out, final=out)
        def gone(self): return False
        def drop(self): return False
    h, b, d = Hands(), Brain(), None
    try:
        pid, hwnd = lc.reuse(h, at); d = Desktop(h, only={pid}); d.front = hwnd; L = pilot.TerpPilot(h, b, lambda *_: True); L.reflex, L.pointed = (lambda *a, **k: None), lambda g: ""
        def run(out, do=lambda n, t: None):
            lc.reuse(h, at); t = lc.Tab(next(p for p in lc.pages() if p["url"].startswith(at))["webSocketDebuggerUrl"]); t.js("n.focus()"); time.sleep(.4); b.out, b.asked, b.do = list(out), [], lambda k: do(k, t)
            try: r = L.run("Write to them", d.current(), 6, d, []); return r, json.loads(t.js("JSON.stringify([n.value,q.value,sent.textContent])")), list(b.asked)
            finally: t.close()
        jump = lambda k, t: k == 1 and (t.js("q.focus()"), time.sleep(.4)); line = lambda **s: json.dumps(s) + "\n"
        r, now, asked_ = run([line(do="type", text="Dear Ada")]); check("a real page, nothing moves: the text is in its box at once", now[:2] == ["Dear Ada", "old"], (now, r))
        r, now, asked_ = run([line(do="type", text="Dear Ada")], jump); check("the page jumps to another box after the look: nothing is typed there, and the brain hears why", now[:2] == ["", "old"] and len(asked_) == 2 and "Search" in asked_[1], (now, r, asked_[1:]))
        r, now, asked_ = run([line(do="key", keys="enter")], jump); check("nor is enter pressed there, which would have sent it", now[2] == "nothing sent" and len(asked_) == 2, (now, r))
        r, now, asked_ = run([line(do="type", text="\n".join(f"line {n}" for n in range(90)))], lambda k, t: threading.Timer(1.5, lambda: setattr(L, "halted", True)).start()); lines = now[0].count("\n")
        check(f"stop in the middle of 90 lines: it ends after {lines}", r["status"] == "stopped" and lines < 60, (r["status"], lines))
    finally:
        d and setattr(d, "watching", False); h.close(); door.shutdown(); lc.stop(); time.sleep(.5); shutil.rmtree(lc.HOME, ignore_errors=True)


def real_one():
    import pilot, parts
    parts.NOW = parts.read("none"); b = brain.make("brain", pilot.SYSTEM + pilot.DESK).warm('Warm up. Reply with {"do":"look"} only.')
    took, wrong = through_the_app(f"the real {b.name}", b, 5, (.3, .7, 1.1, 1.5, 1.9), 'Window: "Invoices"\nControls: [{"id": 1, "role": "Button", "name": "Open the invoice of Ada"}, {"id": 2, "role": "Button", "name": "Open the invoice of Ben"}]', lambda id: id == 2)
    print("      each of them:", [round(t, 2) for t in took], wrong, meter.book.now.by if meter.book.now else ""); b.close(); check("each time the other one, and the first one no more after his words", took[-1] < 30 and not wrong, (took, wrong))


def app():
    yes = ("No, the other one.", "no, open the other one", "wait, the blue one", "Actually make it five.", "not that one", "I meant Friday", "Sorry, the second one.", "Don't save it!", "But don't save it yet.", "Do not save it.", "Please don't press save.", "Don't close the window.", "Don't send it. Save it as a draft."); no = ("No.", "Sorry.", "no thanks", "Never mind.", "Stop.", "No problem.", "Not bad.", "No, open Spotify.", "Actually, remind me to call Ada.", "Open the calculator.", "What time is it?", "the other one", "Don't worry about it.", "Don't forget the milk.", "Don't mind me.", "Don't you think?", "Don't they close at eight?", "Don't get me wrong.", "Don't look at this site.", "Do not disturb.")
    about = lambda t: words.corrects(t) and words.goes_on("Open the first one.", t); bad = [t for t in yes if not about(t)] + [t for t in no if about(t)]; check("what takes back the job that runs, also after a while, and what does not", not bad, bad)
    for code, said in dict(de=("nein, das andere", "nein danke", "lauter"), es=("no, el otro", "no gracias", "no"), fr=("non, l'autre", "non merci", "non")).items(): tongue.use(code); check(f"the same in {code}", [about(t) for t in said] == [True, False, False], [about(t) for t in said])
    tongue.use("en")
    b = made("hooks"); b.ask("hello x1"); until(lambda: not b.late); took, wrong = through_the_app("ChatGPT with hooks, in the app", b, 3); b.kill()
    check("\"No, the other one.\" in the app, said early, late and very late: the first new step comes soon, and no old step after his words", took[-1] < 2 and not wrong, (took, wrong))


if __name__ == "__main__":
    if "times" in sys.argv: times(next((int(a) for a in sys.argv if a.isdigit()), 20))
    elif "real" in sys.argv: real_one()
    elif "window" in sys.argv: in_chrome()
    else:
        for part in (corrections, random_order, others, last_moment, dictated, app): part()
    print(f"{len(failed)} failed: {failed}" if failed else "all good"); sys.stdout.flush(); shutil.rmtree(OUT, ignore_errors=True); os._exit(bool(failed))
