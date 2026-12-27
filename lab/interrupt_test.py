"""An answer nobody waits for any more ends at once, and never stands in for the one after it. The programs behind the brains are stand-ins that behave as the real ones did
when they were interrupted at every moment (2026-12-23, claude 2.1.280 and codex 0.166.0). No model, no window, no sound.

    python lab/interrupt_test.py
"""
import json, os, queue, random, subprocess, sys, tempfile, threading, time
import psutil
from pathlib import Path
from types import SimpleNamespace as Fake
sys.stdout.reconfigure(encoding="utf-8")


# ---- the stand-ins, each a process of its own. "q7 x40": forty words, and every one of them is "q7"
def program(kind, hooks):
    door, news, waiting, turn = threading.Lock(), threading.Condition(), [], dict(on=None, stop=False)
    def out(**m):
        with door: sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
    ev = lambda **e: out(type="stream_event", event=e)
    def words(text):
        last = text.split("Now: ")[-1]
        if "Warm up" in text: return ["ok"]
        if "What they want now" in text: return ["thought "] * 60
        if "Goal: " in text:
            goal = text.rsplit("Goal: ", 1)[1].split('"')[1]
            return ['{"do":"think"}\n'] if "explain" in goal else ['{"do":"answer","say":"'] + [f"{goal} "] * (150 if "long" in goal else 2) + ['"}']
        tag, n = last.split()[:2]; return [tag + " "] * int(n[1:])
    def claude():
        while True:
            with news:
                while not waiting: news.wait()
                text = waiting.pop(0)
            time.sleep(.007); turn.update(on=True, stop=False)          # until here nobody can interrupt it
            out(type="system", subtype="init"); out(type="system", subtype="status"); time.sleep(.01)
            said = []; begun = False
            for w in words(text):
                if turn["stop"]: break
                if not begun: begun = True; ev(type="message_start")
                said.append(w); ev(type="content_block_delta", delta=dict(type="text_delta", text=w)); time.sleep(.02 if len(said) < 50 else .04)
            if turn["stop"]:
                out(type="user", message=dict(role="user", content=[dict(type="text", text="[Request interrupted by user]")])); turn["on"] = None
                out(type="result", subtype="error_during_execution", is_error=True, terminal_reason="aborted_streaming"); continue
            ev(type="message_delta", delta=dict(stop_reason="end_turn")); ev(type="message_stop"); time.sleep(.012); turn["on"] = None
            out(type="result", subtype="success", is_error=False, result="".join(said))
    turns = {}                                  # of Codex: what runs in each conversation. They run side by side
    def codex(id, thread, text):
        n = f"turn{id}"; mine = turns[thread] = dict(on=n, stop=False); say = lambda method, **p: out(method=method, params=dict(threadId=thread, turnId=n, **p))
        out(id=id, result=dict(turn=dict(id=n))); say("turn/started", turn=dict(id=n))
        for w in words(text):
            if mine["stop"]: break
            say("item/agentMessage/delta", delta=w); time.sleep(.02)
        else:
            say("item/completed", item=dict(type="agentMessage", text="".join(words(text)), phase="final_answer"))
            if hooks: say("hook/started"); time.sleep(.1); say("hook/completed")
        mine["on"] = None; say("turn/completed", turn=dict(status="interrupted" if mine["stop"] else "completed"))
    if kind == "claude": threading.Thread(target=claude, daemon=True).start()
    for line in sys.stdin:
        m = json.loads(line)
        if kind == "claude":
            if m["type"] == "control_request" and "deaf" in sys.argv: continue
            if m["type"] == "control_request": turn["stop"] = bool(turn["on"]); out(type="control_response", response=dict(subtype="success", request_id=m["request_id"])); continue
            put = m["message"]["content"][-1]["text"]
        else:
            do, p = m.get("method"), m.get("params") or {}
            if "id" not in m: continue
            if do == "turn/interrupt":
                if turns.get(p["threadId"], dict(on=None))["on"] != p["turnId"]: out(id=m["id"], error=dict(code=-32600, message="no active turn to interrupt")); continue
                turns[p["threadId"]]["stop"] = True; print("INTERRUPTED", file=open(os.environ["SEEN"], "a"))
            if do != "turn/start":
                out(id=m["id"], result={"mcpServerStatus/list": dict(data=[]), "account/read": dict(account=dict(type="chatgpt")), "thread/start": dict(thread=dict(id=f"t{m['id']}")), "hooks/list": dict(data=[dict(hooks=[dict(eventName="stop", enabled=True)] if hooks else [], errors=[])])}.get(do, {})); continue
            if turns.get(p["threadId"], dict(on=None))["on"]: out(id=m["id"], error=dict(code=-32600, message="this conversation is still at work")); continue
            turns[p["threadId"]] = dict(on="soon", stop=False); threading.Thread(target=codex, args=(m["id"], p["threadId"], p["input"][-1]["text"]), daemon=True).start(); continue
        with news: waiting.append(put); news.notify()


if sys.argv[1:2] in (["claude"], ["codex"]): program(sys.argv[1], "hooks" in sys.argv); sys.exit()

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import accounts, app, brain, chatgpt, line, pilot, pace, parts, pc
OUT = Path(tempfile.mkdtemp(prefix="interrupt-", dir=os.environ.get("TERPPILOT_OUT") or None)); os.environ["SEEN"] = str(OUT / "seen.txt")
real, HOOKS, failed, died = subprocess.Popen, [], [], []
threading.excepthook = lambda a: a.exc_type is SystemExit or died.append(f"{a.thread.name}: {a.exc_value!r}")


def popen(cmd, *a, **k):
    kind = {"fake-claude": "claude", "fake-codex": "codex"}.get(str(cmd[0])) if isinstance(cmd, list) else None
    return real([sys.executable, __file__, kind, *HOOKS], *a, **{**k, "cwd": os.getcwd(), "env": dict(os.environ)}) if kind else real(cmd, *a, **k)


subprocess.Popen, accounts.program = popen, lambda who: "fake-codex" if who == "chatgpt" else "fake-claude"
chatgpt.servers, chatgpt.HOME = lambda: [], OUT
chatgpt.planner_overrides = lambda *a: ([], frozenset())
line.reaches = lambda *a, **k: True; pc.playing, pc.volume = lambda: {}, lambda: None
def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more}"[:900]), flush=True); ok or failed.append(name)
def until(test, wait=10):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


def asked(b, text):
    """Asks in a thread of its own. Gives what waits for the end of it: the answer and when it was over."""
    box = []; begun = threading.Event()
    def go():
        begun.set()
        try: r = b.ask(text)["text"]
        except Exception as e: r = repr(e)
        box.append((r, time.perf_counter()))
    t = threading.Thread(target=go); t.start(); begun.wait(); return lambda: (t.join(20), box and box[0] or ("never", 1e9))[1]


# ---- every order of events ------------------------------------------------------
def orders(name, b, rounds, ends=True):
    """Given up at any moment, once or twice, and the next question right behind it."""
    wrong, slow, cut, rnd = [], [], 0, random.Random(7)
    for i in range(rounds):
        words = rnd.choice((1, 4, 25)); wait = rnd.choice((0, 0, .002, .006, .009, .02, .05, .02 * words + rnd.uniform(-.01, .03)))
        over = asked(b, f"old{i} x{words}"); time.sleep(max(0, wait)); t = time.perf_counter()
        for _ in range(rnd.choice((1, 1, 2))): b.drop()
        if rnd.random() < .3: threading.Timer(rnd.uniform(0, .02), b.cut_off, (b.number,)).start()        # and one that comes far too late
        text, end = over(); cut += len(text.split()) < words; slow.append(end - t)
        if set(text.split()) - {f"old{i}"}: wrong.append((i, text))
        r = b.ask(f"new{i} x3"); r["text"].split() == [f"new{i}"] * 3 and not b.dropped or wrong.append((i, words, round(wait, 3), r["text"]))
    slow.sort(); check(f"{name}: {rounds} answers given up at every moment, and the next one is always whole and its own", not wrong, wrong[:4])
    if ends: check(f"and gone at once ({cut} were cut short, the slowest took {1000 * slow[-1]:.0f} ms)", cut > rounds / 4 and slow[-1] < .3, slow[-5:])


b = brain.ClaudeBrain("m", "s"); b.ask("Warm up"); orders("Claude", b, 120)
first = asked(b, "first x3"); first(); n = b.number; over = asked(b, "second x20"); time.sleep(.1); b.cut_off(n); b.unwanted = n; text = over()[0]
check("giving up the one before does nothing to the one that is being written", text.split() == ["second"] * 20, text)
b.drop(); b.drop(); check("nor does it when nothing is being written", b.ask("quiet x5")["text"].split() == ["quiet"] * 5 and not b.dropped)
over = asked(b, "gone x40"); time.sleep(.1); b.kill(); b.drop(); check("a program that ended is still noticed", "exited" in over()[0] and until(b.gone), over()); b.close()
HOOKS[:] = ["deaf"]; b = brain.ClaudeBrain("m", "s"); HOOKS.clear(); b.patience = .5; b.ask("Warm up"); over = asked(b, "old x5"); time.sleep(.05); b.drop(); over(); over = asked(b, "new x3"); text = over()[0]
check("one that never says it heard the stop does not keep the next question waiting: it counts as ended, and a new one takes over", "Error" in text and until(b.gone) and brain.lost(b, OSError(22, "Invalid argument")), text); b.close()
b = brain.CodexBrain("m", "s"); b.ask("Warm up"); orders("ChatGPT without hooks", b, 60); b.kill()
HOOKS[:] = ["hooks"]; (OUT / "seen.txt").write_text(""); b = brain.CodexBrain("m", "s"); b.ask("Warm up"); orders("ChatGPT with hooks of his own", b, 12, False)
check("whose answers all run to their end, so that his hooks do too", b.hooks and not (OUT / "seen.txt").read_text()); b.kill(); HOOKS.clear()
# installed with npm it is a codex.cmd, and the real one runs behind that. This one ends by itself after 12 seconds in any case
(OUT / "it.py").write_text("""import json, os, sys, threading
threading.Timer(12, lambda: os._exit(3)).start(); open(sys.argv[1], "w").write(str(os.getpid()))
for line in sys.stdin:
    m = json.loads(line)
    if "id" in m and m["method"] != "turn/start": print(json.dumps(dict(id=m["id"], result={"mcpServerStatus/list": dict(data=[]), "account/read": dict(account=dict(type="chatgpt")), "thread/start": dict(thread=dict(id="t")), "hooks/list": dict(data=[])}.get(m["method"], {}))), flush=True)
os._exit(0)
"""); (OUT / "codex.cmd").write_text(f'@"{sys.executable}" "{OUT / "it.py"}" "{OUT / "pid"}"\n')
had, accounts.program = accounts.program, lambda who: str(OUT / "codex.cmd"); b = brain.CodexBrain("m", "s"); accounts.program = had; behind = psutil.Process(int((OUT / "pid").read_text()))
over = asked(b, "a question"); until(lambda: b.asking); time.sleep(.2); t = time.perf_counter(); b.kill(); text, end = over(); check("Codex from npm: a question that is open ends when the brain is ended", "exited" in text and end - t < 5, (text, end - t))
check("and what runs behind codex.cmd ends too", until(lambda: not behind.is_running(), 3), behind)
says = lambda r: (lambda method, params: r if not isinstance(r, Exception) else (_ for _ in ()).throw(r)); none = dict(data=[dict(hooks=[], errors=[])])
check("an older Codex that cannot list them counts as one with hooks", chatgpt.hooked(says(RuntimeError("unknown method")), "t") and chatgpt.hooked(says({}), "t") and not chatgpt.hooked(says(none), "t"))
(OUT / "config.toml").write_text('notify = ["mine.exe"]\n'); check("and so does a program of his that is told when an answer is over", chatgpt.hooked(says(none), "t")); (OUT / "config.toml").unlink()


# ---- the planner: a question that was given up before it was put ---------------------
class Slow:
    long, name, short, slow = 10 ** 9, "b", False, True; dropped = False
    def __init__(self): self.got = []
    def ask(self, text, on_text=None, picture=None): self.got.append(text); on_text('{"do":"answer","say":"ok"}\n'); return dict(text="", final="")
    def drop(self): return True


window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window with a list.", title="", app="x.exe"); desk = Fake(describe=lambda w: "", current=lambda: None)
l = pilot.TerpPilot(Fake(), Slow(), lambda *a: False); l.reflex = lambda *a, **k: None; l.pointed = lambda g: ""
l.busy.acquire(); threading.Timer(.3, l.busy.release).start()           # the answer before it is not over yet
r = l.run("five", window, 8, desk, [], head=lambda known: ("five mats", True))
check("he went on before the question was put: only the whole one is, and with the window in it", r["status"] == "answer" and len(l.brain.got) == 1 and "five mats" in l.brain.got[0] and "A window with a list." in l.brain.got[0], l.brain.got)
l.brain.got.clear(); l.busy.acquire(); threading.Timer(.1, lambda: setattr(l, "halted", True)).start(); r = l.run("old", window, 8, desk, []); l.busy.release(); time.sleep(.2)
check("stopped before it was put: it never is", r["status"] == "stopped" and not l.brain.got, l.brain.got)
l.run("new", window, 8, desk, []); check("and the next one brings the window again", "A window with a list." in l.brain.got[-1], l.brain.got)
l.brain.got.clear(); l.busy.acquire()
for goal in ("first", "second"): threading.Timer(.1, lambda: setattr(l, "halted", True)).start(); l.run(goal, window, 8, desk, [])
l.busy.release(); time.sleep(.2); check("two stopped behind one long answer: neither is ever put", not l.brain.got, l.brain.got)
sheet = (1, 2, Fake(drawn=lambda p: "png")); window.painted = None; l.sheet, l.pictured, l.window = sheet, None, window; l.lines = q = queue.Queue(); l.busy.acquire(); t = threading.Thread(target=l.think, args=("p", q)); t.start(); time.sleep(.05); l.drop(); l.busy.release(); t.join()
check("a picture that was never sent does not count as seen", l.pictured is None and not l.brain.got)
l.sheet, l.lines = (1, 2, Fake(drawn=lambda p: 1 / 0)), queue.Queue(); t = threading.Thread(target=l.think, args=("p", l.lines), daemon=True); t.start(); t.join(5)
check("a picture that cannot be made is an error like any other, and nobody waits for ever", not l.lines.empty() and l.lines.get()[0] == "error" and not l.brain.got)
l.shown = l.pictured = "what the newer one told"; l.posed, q = queue.Queue(), queue.Queue(); l.think("p", q); check("  one that was given up does not make the brain forget what a newer one told it", q.get()[0] == "error" and l.shown == l.pictured == "what the newer one told"); l.sheet = l.shown = l.pictured = l.posed = None
class Given:
    """Steps another program sent. There is nothing to end, and it has no drop()."""
    long, name = 10 ** 9, "steps"
    def ask(self, text, on_text=None, picture=None): time.sleep(.4); on_text('{"do":"click","id":1}\n'); return dict(text="", final="")
l.brain = Given(); threading.Timer(.1, lambda: setattr(l, "halted", True)).start(); r = l.run("old", window, 8, desk, []); time.sleep(.5)
check("steps of another program can be stopped too", r["status"] == "stopped" and not l.steps, r)


# ---- through the app: he says stop, and then something else ---------------------------
seen = []; parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["none"]
import hands
class Still:
    """Hands that find no window and press nothing: what is measured here is only how fast an answer ends, and a new PC (GitHub's) has no driver yet."""
    begun, closed = None, False
    def call(self, name, **k): return dict(ok=True, data=dict(windows=[], apps=[]), text="", windows=[], apps=[])
    def close(self): self.closed = True
if not hands.DRIVER.is_file() or "still" in sys.argv: app.Hands = lambda name: Still()
s = app.Session(lambda **m: seen.append(m), set(), OUT / "data/calls"); s.errand("hello", 30)


def after_stop(goal, begun):
    """How long after a stop is the answer to something else there, and is it the right one?"""
    seen.clear(); box = []; t = threading.Thread(target=lambda: box.append(s.errand(goal, 30))); t.start(); until(begun); time.sleep(.3)
    at = time.perf_counter(); s.stop(); r = s.errand("short", 30); took = time.perf_counter() - at; t.join(20)
    return took, r.get("say", ""), box[0].get("status"), box[0].get("say", "")


writing = lambda: s.terppilot.brain.asking; thinks = lambda: getattr(s.thinker, "asking", 0)
for name, goal, begun in (("the planner writes", "long one", writing), ("the thinker thinks", "explain it", thinks)):
    right = []
    def once(): took, *rest = after_stop(goal, begun); right.append(rest); return took
    quick, (took,) = pace.within(.8, once, 1); say, status, old = next((x for x in right if x[0].split() != ["short"] * 2 or x[1] != "stopped"), right[-1])         # quick is what one of them has to be, right is what all of them have to be
    check(f"stop while {name}, then another request: answered {1000 * took:.0f} ms after the stop", quick and say.split() == ["short"] * 2 and status == "stopped" and "thought" not in old, (took, say, status, old))
kept = s.terppilot.brain, s.thinker
check("with the same planner and thinker, so nothing has to start anew", not any(b.gone() for b in kept) and s.errand("explain that", 30)["say"].split() == ["thought"] * 60 and (s.terppilot.brain, s.thinker) == kept)
fast = s.host.brain("fast"); fast.warm(); mine = s.worker
for name, ends in (("a step of his request asks the quick helper: that ends too, and the half of it counts for nothing", True), ("somebody else asks it: that goes on", False)):
    over = asked(fast, "help x40"); until(lambda: fast.who); time.sleep(.2); s.worker = fast.who if ends else mine; t = time.perf_counter(); s.host.stop(); text, end = over(); s.worker = mine
    check(name, end - t < .3 and text == "Halt()" if ends else len(text.split()) == 40, (end - t, text))
brain.ClaudeBrain.cut_off = lambda self, n: None; took = after_stop("long one", writing)[0]
check(f"and without the interrupt it would have waited for the old answer ({1000 * took:.0f} ms), so this test can fail", took > 1.5, took)
s.close(); check("no thread died", not died, died)
print(f"{len(failed)} failed: {failed}" if failed else "all good"); sys.stdout.flush(); os._exit(bool(failed))
