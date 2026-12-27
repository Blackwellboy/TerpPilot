"""A model that is alive but says nothing. After "stop" it must not keep every later request waiting for good. First the rules on a clock of their own, then the real
brains, planner and repair with a stand-in program that falls silent. No model, no window, no sound.

    python lab/lease_test.py
"""
import json, os, subprocess, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.stdout.reconfigure(encoding="utf-8")


def program(kind):
    """Answers a question with the last word of its first line, except after "mute": then it says nothing for good and hears no stop. "slow" is an answer that takes a while and stops when it is told."""
    out, mute, stop = lambda **m: print(json.dumps(m), flush=True), False, threading.Event()
    def slow(end):
        stop.wait(20); end()
    for line in sys.stdin:
        m = json.loads(line)
        if mute: continue
        if kind == "claude":
            if m["type"] == "control_request": out(type="control_response"); stop.set(); continue
            word = m["message"]["content"][-1]["text"].split("\n")[0].split()[-1]; mute = word == "mute"; end = lambda w=word: (out(type="stream_event", event=dict(type="content_block_delta", delta=dict(type="text_delta", text=w))), out(type="stream_event", event=dict(type="message_stop")), out(type="result", result=w))
        else:
            do, p, id = m.get("method"), m.get("params") or {}, m.get("id")
            if id is None: continue
            if do == "turn/interrupt": stop.set(); continue
            if do != "turn/start": out(id=id, result={"mcpServerStatus/list": dict(data=[]), "account/read": dict(account=dict(type="chatgpt")), "thread/start": dict(thread=dict(id="t")), "hooks/list": dict(data=[dict(hooks=[], errors=[])])}.get(do, {})); continue
            word = p["input"][-1]["text"].split("\n")[0].split()[-1]; mute = word == "mute"; out(id=id, result=dict(turn=dict(id="n")))
            end = lambda w=word: (out(method="item/completed", params=dict(threadId="t", item=dict(type="agentMessage", text=w))), out(method="turn/completed", params=dict(threadId="t", turn=dict(status="completed"))))
        if mute: continue
        if word == "slow": stop.clear(); threading.Thread(target=slow, args=(end,), daemon=True).start()
        else: end()


if sys.argv[1:2] in (["claude"], ["codex"]): program(sys.argv[1]); sys.exit()

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")]
import queue
import accounts, app, brain, chatgpt, line, pilot
failed = []
def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more}"[:600]), flush=True); ok or failed.append(name)
def until(test, wait=10):
    end = time.monotonic() + wait
    while not test() and time.monotonic() < end: time.sleep(.01)
    return bool(test())


# ---- the rules, on a clock of their own ------------------------------------------
def rules():
    from lease import Lease
    now, killed = [100.0], []; new = lambda: Lease(10, lambda: now[0]); kill = lambda q, who="old": q.kill(lambda: killed.append(who))
    q = new(); now[0] += 9999; check("a question somebody waits for may take as long as it likes", not kill(q) and q.state == "open")
    q.drop(); now[0] += 9.9; check("a dropped one has ten seconds", not q.overdue and not kill(q))
    q.drop(); now[0] += .1; check("saying stop again does not begin them anew", q.overdue and kill(q) and killed == ["old"])
    now[0] += 100; q.drop(); check("and it is ended once", not kill(q) and not kill(q) and killed == ["old"] and q.state == "killed")
    q, killed[:] = new(), []; q.drop(); now[0] += 5; q.over(); now[0] += 100; q.drop(); check("one that ended in time is left alone for good", not kill(q) and not killed and q.state == "over")
    old, later = new(), new(); old.drop(); old.over(); now[0] += 100; check("nor does the old one count for the next", not kill(old) and not kill(later) and later.state == "open" and not killed)
    # the last moment: it is being ended just when its answer comes in after all. The next question begins behind over(), so over() has to wait
    q = new(); q.drop(); now[0] += 10; order, inside, go = [], threading.Event(), threading.Event()
    def how(): inside.set(); go.wait(5); order.append("killed")
    a = threading.Thread(target=q.kill, args=(how,)); a.start(); inside.wait(5)
    b = threading.Thread(target=lambda: (q.over(), order.append("next one"))); b.start(); time.sleep(.1); early = list(order); go.set(); a.join(5); b.join(5)
    check("the next question cannot begin while the old one is being ended", (early, order) == ([], ["killed", "next one"]), (early, order))
    many, count = new(), []; many.drop(); now[0] += 10; t = [threading.Thread(target=many.kill, args=(lambda: count.append(1),)) for _ in range(20)]; [x.start() for x in t]; [x.join() for x in t]
    check("twenty at once end it once", len(count) == 1, count)


# ---- the real brains, with a program that falls silent ---------------------------
real = subprocess.Popen
def popen(cmd, *a, **k):
    kind = {"fake-claude": "claude", "fake-codex": "codex"}.get(str(cmd[0])) if isinstance(cmd, list) else None
    return real([sys.executable, os.path.abspath(__file__), kind], *a, **{**k, "cwd": os.getcwd(), "env": dict(os.environ), "creationflags": 0}) if kind else real(cmd, *a, **k)


def made(kind, patience=.6):
    """The way make() does it, with a short patience. kills: how often somebody ended it."""
    if kind == "Claude": C = type("Quick", (brain.ClaudeBrain,), dict(patience=patience))
    else: C = type("Quick", (brain.CodexBrain,), dict(patience=patience))
    b = C("m", "s"); kill, b.kills = b.kill, []; b.kill = lambda: (b.kills.append(1), kill())[1]
    return line.guard(b, ("the lab", "127.0.0.1", 9))


def asked(b, text):
    box = []
    def go():
        try: box.append(b.ask(text)["final"])
        except Exception as e: box.append(e)
    t = threading.Thread(target=go, daemon=True); t.start(); return t, box


def brains(kind):
    b = made(kind); b.ask("say ok"); t, box = asked(b, "go mute"); until(lambda: b.asking); time.sleep(1.5)
    check(f"{kind}: silent while somebody waits for it, it is left alone", t.is_alive() and not b.kills)
    b.drop(); t.join(8); check("silent after it was dropped, its program is ended and the question with it", not t.is_alive() and until(b.gone) and box and brain.lost(b, box[0]) and not isinstance(box[0], line.Away), box)
    time.sleep(1.2); check("exactly once", b.kills == [1] and not line.OPEN, b.kills)
    b = made(kind); b.ask("say ok"); t, box = asked(b, "go slow"); until(lambda: b.asking); time.sleep(.2); b.drop(); t.join(5)
    check("one that hears the stop ends by itself", box == ["slow"] and not b.kills, box)
    t, box = asked(b, "go slow"); time.sleep(2); fine = t.is_alive() and not b.kills          # far longer than the patience of the one before
    check("and the next question is not ended for it, however long it takes", fine, (box, b.kills)); b.drop(); t.join(5)
    check("and the same program still answers", b.ask("say fine")["final"] == "fine" and not b.kills); b.kill()


def first():
    """The very first question of a program is asked again when that ends at once. Not when nobody waits for it."""
    b = made("Claude"); p = b.p; t, box = asked(b, "go mute"); until(lambda: b.asking); time.sleep(.2); b.drop(); t.join(8)
    check("silent from its first question on: ended too, and not begun anew", not t.is_alive() and b.p is p and b.kills == [1], (t.is_alive(), b.kills)); t.is_alive() and brain.end(b.p)


def without():
    b = made("Claude", None); b.ask("say ok"); t, _ = asked(b, "go mute"); until(lambda: b.asking); b.drop(); time.sleep(1.5)
    check("a brain without a patience finishes in its own time", t.is_alive() and not b.kills); b.kill(); t.join(5)
    check("that is one at home, which may read for long, one with a key, and ChatGPT with hooks of his own", not any(getattr(C, "patience", 1) for C in (brain.OpenBrain, brain.AnthropicBrain)) and getattr(brain.CodexBrain.__new__(brain.CodexBrain), "patience", 1) is None)
    c = brain.CodexBrain.__new__(brain.CodexBrain); c.hooks = False; check("Claude and ChatGPT without hooks have ten seconds", brain.ClaudeBrain.patience == getattr(c, "patience", 0) == 10)


def ending():
    """Windows breaks the pipe a moment before the program counts as ended. Who asks right then needs a new one as well."""
    still = Fake(gone=lambda: False); check("a pipe that nobody reads any more is a program that ended", brain.lost(still, OSError(22, "Invalid argument")) and brain.lost(still, BrokenPipeError(32, "Broken pipe")))
    check("a file that is not there is not", not brain.lost(still, FileNotFoundError(2, "No such file")))


# ---- the planner behind it ---------------------------------------------------------
def planner():
    """Stop, then another request: it gets an answer from a new planner. Before, it waited for good."""
    b = made("Claude"); b.ask("say ok"); it, new = pilot.TerpPilot(None, b, None), []; it.sent = 0
    def think(text):
        lines = queue.Queue(); it.lines = lines; threading.Thread(target=it.think, args=(text, lines), daemon=True).start(); return lines
    one = think("go mute"); until(lambda: b.asking); it.drop(); two = think('{"do":"done"}')
    def said(lines):
        try: return lines.get(timeout=8)
        except queue.Empty: return "nothing", None
    r1, r2 = said(one), said(two); check("the planner is free again: the next request hears that this brain is gone", (r1[0], r2[0]) == ("error", "error") and brain.lost(b, r2[1]), (r1, r2))
    if r2[0] != "error": return brain.end(b.p)
    s = Fake(spare=Fake(gave_up=lambda role, e, old=None: e, planner=lambda *a: None), standin=None, terppilot=it, log=lambda *a, **k: None, new_brain=lambda: new.append(made("Claude")) or new[-1], goals=3)
    it.brain = app.Session.mend(s, r2[1]); r = said(think('{"do":"done"}')); check("and the usual repair gives it a new one, which answers", len(new) == 1 and it.brain is new[0] and r[0] == "step" and r[1].get("do") == "done", r); new[0].kill()


subprocess.Popen, accounts.program = popen, lambda who: "fake-codex" if who == "chatgpt" else "fake-claude"
chatgpt.app_server = lambda *a, **kw: (popen(["fake-codex"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL), frozenset())
line.reaches = lambda *a, **k: True
chatgpt.HOME = Path(__file__).resolve().parent / "no such folder"        # the settings of whoever runs this can name a program for Codex to call, and that counts as a hook
for part in (rules, lambda: brains("Claude"), first, ending, planner, without, lambda: brains("ChatGPT")): part()
print(f"\n{len(failed)} failed" if failed else "\nall fine", flush=True)
sys.stdout.flush(); os._exit(bool(failed))
