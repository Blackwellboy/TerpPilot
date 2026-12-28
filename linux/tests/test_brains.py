"""The brains, against programs and servers that only pretend: slow, cut off, refusing, talking nonsense, and stopped in the middle."""
import http.server
import json
import os
import signal
import stat
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import brains, core
from terp.brains import claude, codex, keys, program, web

PNG = b"\x89PNG\r\n\x1a\nxxxx"
SECRET = "sk-" "test-0123456789abcdefXYZ"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    for k in list(os.environ):
        if k.startswith(("CLAUDE", "ANTHROPIC", "OPENAI", "CODEX")) or k.lower().endswith("_proxy"):
            monkeypatch.delenv(k)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path / "terp"))
    (tmp_path / "bin").mkdir()
    monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin")
    monkeypatch.setattr(program, "folders", lambda: [])
    web.HABITS.clear()
    monkeypatch.setattr(codex.CodexBrain, "unknown", set())
    return tmp_path


def exe(home, name, code):
    at = home / "bin" / name
    at.write_text(f"#!{sys.executable}\n" + textwrap.dedent(code))
    at.chmod(at.stat().st_mode | stat.S_IXUSR)
    return at


def stopped(brain, text="long", after=.3):
    """Asks, stops in the middle, and says how many ms that took and what had come."""
    at, got = {}, []
    first = threading.Event()

    def stop():
        first.wait(5)
        time.sleep(after)
        at["t"] = time.monotonic()
        brain.stop()
    threading.Thread(target=stop, daemon=True).start()
    with pytest.raises(core.Halt):
        brain.ask(text, on_text=lambda t: (got.append(t), first.set()))
    return 1000 * (time.monotonic() - at["t"]), got


def alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def gone(pid, seconds=4):
    until = time.monotonic() + seconds
    while alive(pid) and time.monotonic() < until:
        time.sleep(.02)
    return not alive(pid)


# ---- Claude Code ----

CLAUDE = r'''
import json, os, sys, threading, time
home = os.environ["HOME"]
mode = open(home + "/mode").read() if os.path.exists(home + "/mode") else "ok"
if sys.argv[1:3] == ["auth", "status"]:
    print(json.dumps({"loggedIn": mode != "out", "authMethod": "api_key" if mode == "key" else "claude.ai"})); sys.exit(mode == "out")
with open(home + "/starts", "a") as f:
    f.write(json.dumps(dict(pid=os.getpid(), args=sys.argv[1:], cwd=os.getcwd(), files=os.listdir("."), env=sorted(os.environ), rules=open(sys.argv[sys.argv.index("--system-prompt-file") + 1]).read())) + "\n")
n = len(open(home + "/starts").readlines())
if mode == "dies once" and n == 1 or mode == "dies": print("settings file is being written", file=sys.stderr); sys.exit(1)
if mode == "deaf": time.sleep(60)
def say(**o): sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()
def ev(**o): say(type="stream_event", event=o)
stop = threading.Event(); told = []
def answer(text, talk):
    if mode == "garbage": print("Warning: something\n{broken\n[1,2]\n\"x\"", flush=True)
    if mode == "error": return say(type="result", subtype="success", is_error=True, result=open(home + "/why").read(), api_error_status=json.load(open(home + "/status")))
    ev(type="message_start", message=dict(usage=dict(input_tokens=3, cache_read_input_tokens=100, output_tokens=1)))
    if mode in ("at once", "at once, no room"):
        ev(type="message_delta", delta=dict(stop_reason="end_turn" if mode == "at once" else "max_tokens")); ev(type="message_stop")
        return say(type="result", subtype="success", is_error=False, result="whole")
    for i in range(200 if "long" in text else 3):
        if stop.is_set(): return say(type="result", subtype="error_during_execution", is_error=True, errors=["stopped"])
        if mode == "cut" and i == 2: os._exit(1)
        if mode == "tool": ev(type="content_block_start", content_block=dict(type="tool_use", name="Bash"))
        ev(type="content_block_delta", delta=dict(type="text_delta", text=f"w{i} ")); time.sleep(.02)
    ev(type="content_block_delta", delta=dict(type="text_delta", text=f"[{len(talk)}]"))
    ev(type="message_delta", delta=dict(stop_reason="max_tokens" if mode == "no room" else "end_turn"), usage=dict(output_tokens=7)); ev(type="message_stop")
    if mode == "tidies": time.sleep(.5)
    say(type="result", subtype="success", is_error=False, result="whole")
jobs = []; more = threading.Condition(); talk = []
def work():
    while True:
        with more:
            while not jobs: more.wait()
            text = jobs.pop(0)
        stop.clear(); talk.append(text); open(home + "/asked", "a").write(json.dumps(text) + "\n"); answer(text, talk)
threading.Thread(target=work, daemon=True).start()
for line in sys.stdin:
    o = json.loads(line)
    if o["type"] == "control_request": stop.set(); say(type="control_response", response=dict(subtype="success", request_id=o["request_id"]))
    else:
        with more: jobs.append(json.dumps(o["message"]["content"])); more.notify()
'''


@pytest.fixture
def cl(home):
    exe(home, "claude", CLAUDE)
    b = claude.ClaudeBrain("claude-sonnet-5-6", "THE RULES")
    yield b
    b.close()


def starts(home):
    return [json.loads(x) for x in (home / "starts").read_text().splitlines()]


def test_claude_answers_and_remembers(cl, home, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    monkeypatch.setenv("CLAUDECODE", "1")
    got = []
    assert cl.ask("one", PNG, got.append) == "w0 w1 w2 [1]" == "".join(got)
    assert cl.ask("two").endswith("[2]")
    assert cl.used == dict(read=103, cached=100, wrote=7) and cl.ended
    s = starts(home)[0]
    assert "THE RULES" not in " ".join(s["args"]) and s["rules"] == "THE RULES"
    assert not {"ANTHROPIC_API_KEY", "CLAUDECODE"} & set(s["env"]) and "CLAUDE_CODE_DISABLE_ATTACHMENTS" in s["env"]
    assert s["files"] == [] and stat.S_IMODE(os.stat(s["cwd"]).st_mode) == 0o700
    a = s["args"]
    assert a[a.index("--tools") + 1] == "" and a[a.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in a
    assert all(stat.S_IMODE(f.stat().st_mode) == 0o600 for f in core.runtime().glob("rules-*"))


def test_claude_a_slash_is_no_command(cl, home):
    cl.ask("/clear")
    assert json.loads(json.loads((home / "asked").read_text()))[0]["text"] == "\n/clear"


def test_claude_stop_and_go_on(cl):
    ms, got = stopped(cl)
    assert ms < 100 and got
    assert cl.ask("next").endswith("[2]")            # the same conversation, and nothing of the stopped answer in it
    cl.stop()                                         # nobody is being asked: this one touches nothing
    assert cl.ask("next").endswith("[3]")


def test_claude_fresh_uses_the_one_that_waits(cl, home):
    cl.warm()
    cl.fresh()
    assert cl.ask("one").endswith("[1]")
    first, second = cl.p.p.pid, cl.spare.p.pid
    cl.fresh()
    assert cl.ask("two").endswith("[1]") and cl.p.p.pid == second
    assert gone(first)
    cl.close()
    assert all(gone(s["pid"]) for s in starts(home))


def test_claude_does_not_wait_for_the_tidying_up(cl, home):
    (home / "mode").write_text("tidies")
    cl.warm()
    time.sleep(.3)
    t = time.monotonic()
    cl.ask("one")
    assert time.monotonic() - t < .45
    assert cl.ask("two") == "w0 w1 w2 [2]"


@pytest.mark.parametrize("mode, said", [("dies", "stopped working"), ("cut", "stopped working"), ("tool", "a tool of its own")])
def test_claude_trouble(cl, home, mode, said):
    (home / "mode").write_text(mode)
    with pytest.raises(core.Down, match=said):
        cl.ask("one")


@pytest.mark.parametrize("mode, said, ended", [("no room", "w0 w1 w2 [1]", False), ("at once", "whole", True), ("at once, no room", "whole", False)])
def test_claude_says_whether_it_came_to_its_end(cl, home, mode, said, ended):
    """Also when none of it was streamed."""
    (home / "mode").write_text(mode)
    assert cl.ask("one") == said and cl.ended is ended


def test_claude_dies_once_at_the_start(cl, home):
    (home / "mode").write_text("dies once")
    assert cl.ask("one").endswith("[1]")


def test_claude_garbage_in_between(cl, home):
    (home / "mode").write_text("garbage")
    assert cl.ask("one") == "w0 w1 w2 [1]"


def test_claude_deaf(cl, home):
    (home / "mode").write_text("deaf")
    cl.first = 1
    with pytest.raises(core.Down, match="too long"):
        cl.ask("one")


def test_claude_deaf_stop_while_sending(cl, home):
    """A picture does not fit in the pipe of a program that does not read."""
    (home / "mode").write_text("deaf")
    threading.Timer(.4, cl.stop).start()
    t = time.monotonic()
    with pytest.raises(core.Halt):
        cl.ask("one", PNG * 100_000)
    assert time.monotonic() - t < .8


@pytest.mark.parametrize("why, status, said", [
    ("Not logged in · Please run /login", None, "signed out"), ("Failed to authenticate. API Error: 401 x", 401, "signed out"), ("You've hit your limit · resets 3pm", 429, "^You've hit your limit · resets 3pm.$"),
    ("API Error: Request rejected (429)", 429, "too much right now"), ("There's an issue with the selected model (x).", 404, "no model called claude-sonnet-5-6"), ("API Error: 529 Overloaded", 529, "on its side"),
    ("API Error: Connection refused (ECONNREFUSED)", None, "online"), ("Sonnet's safeguards flagged this message (https://www.anthropic.com/legal/aup)", None, "turned that one down"), ("Credit balance is too low", None, "no credit"), ("odd", None, "Ask me once more")])
def test_claude_reasons(cl, home, why, status, said):
    (home / "mode").write_text("error")
    (home / "why").write_text(why)
    (home / "status").write_text(json.dumps(status))
    with pytest.raises(core.Down, match=said):
        cl.ask("one")


def test_claude_missing(home, monkeypatch):
    monkeypatch.setenv("PATH", str(home / "bin"))
    with pytest.raises(core.Down, match="not installed"):
        claude.ClaudeBrain("m", "r").warm()


@pytest.mark.skipif(not Path("/proc").exists(), reason="Linux")
def test_programs_die_with_us(home):
    """Also when TerpPilot is killed, and not when only the thread that asked has ended."""
    exe(home, "claude", CLAUDE)
    code = f"""
import sys, threading, time, os
sys.path.insert(0, {str(Path(__file__).resolve().parents[1])!r})
from terp.brains import claude
b = claude.ClaudeBrain("m", "r")
t = threading.Thread(target=b.warm); t.start(); t.join(); time.sleep(.4)
print(b.p.running and b.p.p.pid, os.getpgid(b.p.p.pid) == b.p.p.pid, flush=True)
time.sleep(30)
"""
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    pid, own = p.stdout.readline().split()
    assert own == "True" and alive(int(pid))
    p.send_signal(signal.SIGKILL)
    p.wait()
    assert gone(int(pid))


# ---- Codex ----

CODEX = r'''
import json, os, sys, threading, time
home = os.environ["HOME"]
mode = open(home + "/mode").read() if os.path.exists(home + "/mode") else "ok"
if sys.argv[1:3] == ["login", "status"]: print({"out": "Not logged in", "key": "Logged in using an API key"}.get(mode, "Logged in using ChatGPT"), file=sys.stderr); sys.exit()
open(home + "/starts", "a").write(json.dumps(dict(pid=os.getpid(), args=sys.argv[1:], env=sorted(os.environ))) + "\n")
if mode == "old" and "features.goals=false" in sys.argv: print("Error: unknown configuration field `features.goals` for -c/--config.", file=sys.stderr); sys.exit(1)
lock = threading.Lock(); halted = set(); turns = 0; threads = 0
def say(**o):
    with lock: sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()
def note(m, **p): say(method=m, params=p)
def run(thread, turn, text):
    base = dict(threadId=thread, turnId=turn)
    item = lambda k, **i: note("item/" + k, item=i, **base)
    over = lambda **t: note("turn/completed", threadId=thread, turn=dict(id=turn, **t))
    item("started", type="userMessage"); item("started", type="agentMessage")
    if mode == "asks": say(id="q1", method="item/commandExecution/requestApproval", params=base)
    if mode == "tool": item("started", type="commandExecution")
    if mode in ("offline", "reauth"):
        why = "token_revoked https://invalid.test/private" if mode == "reauth" else "Reconnecting... waiting for network"
        while True: note("error", error=dict(message=why), willRetry=True, **base); time.sleep(.1)
    if mode.startswith("fail"): return over(status="failed", error=dict(message=mode[5:], codexErrorInfo="cyberPolicy" if "policy" in mode else None))
    said = ""
    for i in range(200 if "long" in text else 3):
        if turn in halted: return over(status="interrupted")
        if mode == "cut" and i == 2: os._exit(1)
        said += f"w{i} "; note("item/agentMessage/delta", delta=f"w{i} ", **base); time.sleep(.02)
    said += thread; note("item/agentMessage/delta", delta=thread, **base)
    if mode in ("no room", "no phase"): return over(status="completed" if mode == "no phase" else "interrupted")
    item("completed", type="agentMessage", text=said, phase="final_answer"); time.sleep(.3); over(status="completed")
for line in sys.stdin:
    o = json.loads(line); open(home + "/heard", "a").write(line); m, p, i = o.get("method"), o.get("params") or {}, o.get("id")
    if m == "account/read": say(id=i, result=dict(account=None if mode == "out" else dict(type="apiKey" if mode == "key" else "chatgpt")))
    elif m == "mcpServerStatus/list": say(id=i, result=dict(data=[dict(name="mine", tools=dict(x=1) if mode == "tools" else {})]))
    elif m == "model/list": say(id=i, result=dict(data=[dict(model="a"), dict(model="b", isDefault=True)]))
    elif m == "thread/start": threads += 1; say(id=i, result=dict(thread=dict(id=f"t{threads}")))
    elif m == "turn/start": turns += 1; say(id=i, result=dict(turn=dict(id=f"n{turns}"))); threading.Thread(target=run, args=(p["threadId"], f"n{turns}", p["input"][-1]["text"]), daemon=True).start()
    elif m == "turn/interrupt": halted.add(p["turnId"]); say(id=i, result={})
    elif m == "initialize": say(id=i, result={})
'''


@pytest.fixture
def cx(home):
    exe(home, "codex", CODEX)
    b = codex.CodexBrain("gpt-6.2-sol", "THE RULES")
    yield b
    b.close()


def test_codex_answers(cx, home, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    (home / ".codex").mkdir()
    (home / ".codex/config.toml").write_text('[mcp_servers.files]\ncommand="x"\n[mcp_servers."odd one".env]\n')
    got = []
    assert cx.ask("one", PNG, got.append) == "w0 w1 w2 t1" == "".join(got)
    assert cx.ask("two").endswith("t1") and cx.ended
    cx.fresh()
    assert cx.ask("three").endswith("t2")
    s = starts(home)
    assert len(s) == 1 and "OPENAI_API_KEY" not in s[0]["env"] and "mcp_servers.files.enabled=false" in s[0]["args"] and 'mcp_servers."odd one".enabled=false' in s[0]["args"]
    assert "features.shell_tool=false" in s[0]["args"]


@pytest.mark.parametrize("mode, ended", [("no room", False), ("no phase", True)])
def test_codex_says_whether_it_came_to_its_end(cx, home, mode, ended):
    (home / "mode").write_text(mode)
    assert cx.ask("one") == "w0 w1 w2 t1" and cx.ended is ended


def test_codex_stop_and_go_on(cx):
    ms, got = stopped(cx)
    assert ms < 100 and got
    assert cx.ask("next") == "w0 w1 w2 t1"


def test_codex_always_says_no(cx, home):
    (home / "mode").write_text("asks")
    cx.ask("one")
    assert any('"q1"' in x and "error" in x for x in (home / "heard").read_text().splitlines())


@pytest.mark.parametrize("mode, said", [("out", "signed out"), ("key", "would be billed"), ("tools", "still offers tools"), ("tool", "a tool of its own"), ("offline", "online"), ("cut", "once more"), ("fail 401 Unauthorized", "signed out"),
                                        ("fail You've hit your usage limit. Try later", "^You've hit your usage limit"), ("fail policy", "turned that one down"), ("fail odd", "ChatGPT had a problem.*terppilot doctor"),
                                        ("reauth", "Codex.*Settings, Brain.*Sign in")])
def test_codex_trouble(cx, home, mode, said):
    (home / "mode").write_text(mode)
    cx.away = 1
    with pytest.raises(core.Down, match=said) as got:
        cx.ask("one")
    assert "odd" not in str(got.value) and "invalid.test" not in str(got.value)


@pytest.mark.parametrize("folder", ("tc-adnsbcde", "dns", "fresh-dns-project", "project.dns"))
def test_codex_does_not_diagnose_a_workspace_name_as_a_network_outage(folder):
    path = f"/tmp/{folder}/private-workspace"
    message = str(codex.down(f"token {path}"))
    assert "terppilot doctor" in message and path not in message


@pytest.mark.parametrize("failure", ("DNS error", "dns lookup failed", "could not resolve DNS.", "DNS: timed out"))
def test_codex_still_explains_real_dns_errors(failure):
    assert str(codex.down(failure)) == codex.AWAY


@pytest.mark.parametrize("cli, name", [(claude, "Claude Code"), (codex, "Codex")])
def test_provider_recovery_does_not_repeat_command_output(cli, name, tmp_path):
    workspace = tmp_path / "private-workspace"
    private = f"https://invalid.test/private?key={SECRET} {workspace}"
    for why in ("token " + private, "Usage limit " + private, "401 Unauthorized " + private,
                "/usr/bin/env: 'node': No such file or directory " + private):
        said = str(cli.down(why))
        assert all(x not in said for x in ("https", SECRET, str(workspace), workspace.name, "invalid.test"))
        if "401" in why:
            assert name in said and "Settings, Brain" in said and "Sign in" in said and "is signed out" not in said
        elif "node" in why:
            assert name in said and "Node.js" in said and "terppilot doctor" in said
        elif "limit" in why:
            assert "usage limit" in said
        else:
            assert name in said and "terppilot doctor" in said


@pytest.mark.parametrize("factory, exe", [(claude.ClaudeBrain, "claude"), (codex.CodexBrain, "codex")])
def test_provider_cannot_start(monkeypatch, factory, exe):
    def blocked(*args, **kwargs):
        raise PermissionError(SECRET)

    b = factory("m", "r")
    monkeypatch.setattr(program, "find", lambda name: None)
    with pytest.raises(core.Down, match="couldn't find.*terppilot doctor"):
        b.warm()
    monkeypatch.setattr(program, "find", lambda name: "/fake/bin/" + name)
    monkeypatch.setattr(b, "args", lambda path: [path])
    monkeypatch.setattr(program, "start", blocked)
    with pytest.raises(core.Down, match=f"{exe} --version.*terppilot doctor") as got:
        b.warm()
    assert SECRET not in str(got.value) and "signed out" not in str(got.value)


def test_codex_account_must_identify_a_key_before_claiming_billing(monkeypatch):
    b = codex.CodexBrain("m", "rules")
    for account, hint in (({}, codex.AUTH), ({"account": {}}, codex.AUTH), ({"account": {"type": "other"}}, codex.AUTH),
                          ({"account": None}, codex.OUT), ({"account": {"type": "apiKey"}}, codex.BILLED)):
        monkeypatch.setattr(b, "_rpc", lambda *args: account)
        with pytest.raises(core.Down) as got:
            b._check(None, lambda: False)
        assert str(got.value) == hint


def test_codex_of_another_age(cx, home):
    (home / "mode").write_text("old")
    assert cx.ask("one").endswith("t1")
    assert cx.unknown == {"features.goals"}


def test_codex_takes_what_there_is(home):
    from terp.wiring import brain_settings
    exe(home, "codex", CODEX)
    b = brains.pick(brain_settings(dict(brain="chatgpt")), rules="r")
    b.warm()
    b.close()
    assert b.name == "b"


def codex_offers(monkeypatch, reply, account="chatgpt"):
    """Exercise settings through thread/start, with no CLI, profile or network."""
    calls = []

    class Listing:
        running = True

        def send(self, msg, off=None):
            calls.append(msg)

        def next(self, seconds):
            msg = calls[-1]
            if msg["method"] == "model/list":
                return dict(id=msg["id"], **reply)
            result = {"initialize": {}, "account/read": dict(account=dict(type=account)),
                      "mcpServerStatus/list": dict(data=[]), "thread/start": dict(thread=dict(id="fixture"))}
            return dict(id=msg["id"], result=result[msg["method"]])

        def kill(self):
            self.running = False

    monkeypatch.setattr(program, "find", lambda name: "codex")
    monkeypatch.setattr(program, "nowhere", lambda: "fixture")
    monkeypatch.setattr(codex, "servers", lambda: [])
    monkeypatch.setattr(codex, "env", lambda exe: {})
    monkeypatch.setattr(codex, "Program", lambda args, env: Listing())
    return calls


@pytest.mark.parametrize("role, chosen", [("planner", ""), ("thinker", " \t"), ("planner", " my-model "), ("thinker", "mine")])
def test_codex_selected_account_model(monkeypatch, role, chosen):
    from terp.wiring import brain_settings
    settings = dict(brain="chatgpt", chatgpt_model="other-role", chatgpt_thinker="other-role")
    settings["chatgpt_model" if role == "planner" else "chatgpt_thinker"] = chosen
    result = dict(data=[dict(model="a"), dict(model=" b ", isDefault=True)])
    calls = codex_offers(monkeypatch, dict(result=result))
    b = brains.pick(brain_settings(settings), role, rules="r")
    assert not calls
    for expected in ("b", codex.BEST[role]):
        b.warm()
        b.warm()
        b.close()
        methods = [msg["method"] for msg in calls]
        assert methods == ["initialize", "initialized", "account/read", "mcpServerStatus/list"] + ([] if chosen.strip() else ["model/list"]) + ["thread/start"]
        assert calls[-1]["params"]["model"] == b.name == (chosen.strip() or expected)
        calls.clear()
        result["data"] += [dict(model=m) for m in codex.BEST.values()]


@pytest.mark.parametrize("reply", [
    dict(result={}), dict(result=[SECRET]), dict(result=dict(data={})), dict(result=dict(data=[])),
    dict(result=dict(data=[None, SECRET, {}, dict(model=17), dict(model=" "), dict(model="private\ntext"), dict(model=SECRET, hidden=True)])),
    dict(error=dict(message=SECRET)),
])
def test_codex_no_usable_model_stops_before_thread(monkeypatch, reply):
    calls = codex_offers(monkeypatch, reply)
    b = brains.pick(dict(brain=dict(use="chatgpt")), rules="r")
    with pytest.raises(core.Down, match="Settings under Brain") as error:
        b.warm()
    assert SECRET not in str(error.value) and b.p is None and calls[-1]["method"] == "model/list"


def test_codex_paid_account_cannot_reach_model_selection(monkeypatch):
    calls = codex_offers(monkeypatch, dict(result=dict(data=[dict(model="offered")])), account="apiKey")
    b = brains.pick(dict(brain=dict(use="chatgpt")), rules="r")
    with pytest.raises(core.Down, match="would be billed"):
        b.warm()
    assert [msg["method"] for msg in calls] == ["initialize", "initialized", "account/read"]


def test_codex_first_usable_model_and_private_error():
    entries = [None, dict(model=""), dict(model="a"), dict(model="b", isDefault="false")]
    assert codex.available_model(dict(data=entries), "planner") == "a"
    error = codex.down("model not available " + SECRET, SECRET)
    assert SECRET not in str(error) and "Best available" in str(error)


# ---- over HTTP ----

class Server:
    def __init__(self):
        self.mode, self.got, self.heads, self.gone = "ok", [], [], threading.Event()
        self.kind, self.models, self.connections = "openai", ["m1", "text-embed-x"], set()
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a): pass

            def reply(self, code, o, **h):
                b = o if isinstance(o, bytes) else json.dumps(o).encode()
                self.send_response(code)
                for k, v in (dict(Content_Length=str(len(b)), Content_Type="application/json") | h).items():
                    self.send_header(k.replace("_", "-"), v)
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path == "/api/version" and me.kind == "ollama":
                    return self.reply(200, dict(version="0.9"))
                if self.path == "/v1/models":
                    if me.mode == "architectures":
                        return self.reply(200, dict(data=me.entries))
                    return self.reply(200, dict(data=[dict(id=m) for m in me.models])) if me.mode != "401" else self.reply(401, {})
                self.reply(404, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/show":
                    return self.reply(200, dict(capabilities=["vision"]))
                me.got.append((self.path, body))
                me.heads.append(dict(self.headers))
                me.connections.add(self.client_address)
                mode = me.mode
                if mode == "busy once":
                    me.mode = "ok"
                    return self.reply(503, {})
                if mode == "no extras":
                    return self.reply(400, dict(error=dict(message="unknown field stream_options"))) if "stream_options" in body else self.stream(body, "ok")
                if mode == "moved":
                    return self.reply(302, {}, Location="http://example.com/")
                if mode.isdigit():
                    return self.reply(int(mode), dict(error=dict(message=f"model? you sent {SECRET}")), Retry_After="60")
                if mode == "html":
                    return self.reply(200, b"<html>hello</html>", Content_Type="text/html")
                if mode == "probe":
                    content, finish = me.probe
                    return self.reply(200, dict(choices=[dict(message=dict(content=content), finish_reason=finish)]))
                if mode == "whole":
                    return self.reply(200, dict(choices=[dict(message=dict(content="all at once"), finish_reason="stop")]))
                self.stream(body, mode)

            def stream(self, body, mode):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()

                def raw(b):
                    self.wfile.write(f"{len(b):x}\r\n".encode() + b + b"\r\n")
                    self.wfile.flush()
                text = str(body["messages"][-1]["content"])
                try:
                    if self.path == "/v1/messages":
                        self.anthropic(raw, body, mode, text)
                    elif self.path == "/api/chat":
                        raw(b'{"message":{"role":"assistant","content":"","thinking":"hm"},"done":false}\n')
                        for i in range(200 if "long" in text else 3):
                            raw(json.dumps(dict(message=dict(content=f"o{i} "), done=False)).encode() + b"\n")
                            time.sleep(.01)
                        raw(b'{"message":{"content":""},"done":true,"done_reason":"stop","prompt_eval_count":50,"eval_count":3}\n')
                    else:
                        self.openai(raw, body, mode, text)
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                except OSError:
                    me.gone.set()
                    self.close_connection = True

            def openai(self, raw, body, mode, text):
                d = lambda **c: raw(b"data: " + json.dumps(dict(choices=[c])).encode() + b"\n\n")
                raw(b": waiting\n\n")
                if mode == "refusal":
                    return d(delta=dict(refusal="no"))
                if mode == "garbage":
                    raw(b"data: {broken\n\nwhat\n\ndata: 5\n\n")
                if mode == "error":
                    return raw(b'data: {"error":{"code":429,"message":"slow down"}}\n\n')
                if mode == "silent":
                    d(delta=dict(content=""), finish_reason="length")
                    return raw(b"data: [DONE]\n\n")
                say = {"thinks": ["<thi", "nk>secret</th", "ink>", "\n\nanswer"], "half thinks": ["secret ", "thought</thi", "nk>", "answer"], "circles": ["again and again. "] * 400}.get(mode) or [f"w{i} " for i in range(200 if "long" in text else 3)]
                for i, w in enumerate(say):
                    if mode == "cut" and i == 2:
                        self.connection.shutdown(2)
                        raise OSError
                    d(delta=dict(content=w))
                    mode == "circles" or time.sleep(.01)
                d(delta={}, finish_reason="length" if mode == "no room" else "stop")
                raw(b'data: {"choices":[],"usage":{"prompt_tokens":%d,"completion_tokens":3,"prompt_tokens_details":{"cached_tokens":5}}}\n\ndata: [DONE]\n\n' % (7 if mode == "forgets" else 4000))

            def anthropic(self, raw, body, mode, text):
                def e(kind, **o):
                    raw(f"event: {kind}\ndata: {json.dumps(dict(type=kind, **o))}\n\n".encode())
                e("message_start", message=dict(usage=dict(input_tokens=2, cache_read_input_tokens=90, output_tokens=1)))
                if mode == "overloaded":
                    return e("error", error=dict(type="overloaded_error", message="Overloaded"))
                e("content_block_start", index=0, content_block=dict(type="thinking", thinking="", signature=""))
                e("content_block_delta", index=0, delta=dict(type="signature_delta", signature="SIG"))
                e("content_block_stop", index=0)
                paused = mode == "search" and len(me.got) == 1
                if paused:
                    e("content_block_start", index=1, content_block=dict(type="server_tool_use", id="s1", name="web_search", input={}))
                    e("content_block_delta", index=1, delta=dict(type="input_json_delta", partial_json='{"query":'))
                    e("content_block_delta", index=1, delta=dict(type="input_json_delta", partial_json='"x"}'))
                    e("content_block_stop", index=1)
                    e("content_block_start", index=2, content_block=dict(type="web_search_tool_result", tool_use_id="s1", content=[]))
                    e("content_block_stop", index=2)
                else:
                    e("content_block_start", index=1, content_block=dict(type="text", text=""))
                    for i in range(200 if "long" in text else 3):
                        if mode == "cut" and i == 2:
                            return
                        e("content_block_delta", index=1, delta=dict(type="text_delta", text=f"a{i} "))
                        time.sleep(.01)
                    e("content_block_stop", index=1)
                e("message_delta", delta=dict(stop_reason="pause_turn" if paused else "refusal" if mode == "refusal" else "max_tokens" if mode == "no room" else "end_turn"), usage=dict(output_tokens=9))
                e("message_stop")
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_port
        threading.Thread(target=self.srv.serve_forever, kwargs=dict(poll_interval=.02), daemon=True).start()


@pytest.fixture
def srv():
    s = Server()
    yield s
    s.srv.shutdown()
    s.srv.server_close()


def local(srv, **more):
    return web.OpenBrain(f"http://127.0.0.1:{srv.port}/v1", **(dict(model="m1", rules="R" * 30, local=True) | more))


def anth(srv, **more):
    return web.AnthropicBrain("claude-sonnet-5-6", "THE RULES", SECRET, address=f"http://127.0.0.1:{srv.port}", **more)


@pytest.mark.parametrize("reply,finish,success", [
    ("ready", "stop", True), (" READY. ", "stop", True), ("Ready!", "stop", True),
    ("credentials required", "stop", False), ("not ready", "stop", False),
    ("ready", "length", False), ("ready: " + SECRET, "stop", False),
])
def test_try_brain_needs_the_requested_answer(srv, reply, finish, success):
    from types import SimpleNamespace
    from terp.face import Face

    srv.mode, srv.probe = "probe", (reply, finish)
    brain = local(srv, rules="")
    face = SimpleNamespace(app=SimpleNamespace(parts=SimpleNamespace(_brain=lambda *_: brain)))
    result = Face.try_brain(face)
    assert bool(result) != success
    assert SECRET not in result
    assert len(srv.got) == 1


@pytest.mark.parametrize("ollama,metadata", [
    (True, {"capabilities": "no vision"}),
    (True, {"capabilities": {"vision": False}}),
    (False, {"modalities": {"vision": "false"}}),
    (False, {"modalities": "no vision"}),
])
def test_malformed_vision_metadata_does_not_enable_pictures(srv, monkeypatch, ollama, metadata):
    b = local(srv)
    b.ollama = ollama
    monkeypatch.setattr(b, "_get", lambda *a: metadata)
    b.learn()
    assert not b.sees
    b.ask("one", PNG)
    message = srv.got[-1][1]["messages"][-1]
    assert isinstance(message["content"], str) and "images" not in message


@pytest.mark.parametrize("ollama", [True, False])
def test_unknown_vision_can_recover_but_explicit_choices_win(srv, monkeypatch, ollama):
    b = local(srv)
    b.ollama = ollama
    replies = iter([{}, {"capabilities": ["vision"]} if ollama else {"modalities": {"vision": True}}])
    monkeypatch.setattr(b, "_get", lambda path, *a: {} if path == "/api/v0/models" else next(replies))
    b.learn()
    assert not b.sees
    b.learn()
    assert b.sees
    for chosen in (True, False):
        explicit = local(srv, sees=chosen)
        explicit.ollama = ollama
        monkeypatch.setattr(explicit, "_get", lambda *a: pytest.fail("unexpected capability probe"))
        explicit.learn()
        assert explicit.sees is chosen


def test_model_discovery_requires_a_list_of_modalities(srv):
    srv.mode = "architectures"
    srv.entries = [dict(id="bad", architecture="unknown"),
                   dict(id="text", architecture=dict(input_modalities="no image")),
                   dict(id="photo", architecture=dict(input_modalities=["image", "text"])),
                   dict(id="plain", architecture=dict(input_modalities=["text"]))]
    _, found = web.models(f"http://127.0.0.1:{srv.port}/v1")
    assert [m["sees"] for m in found] == [None, None, True, False]


def test_model_probe_reports_certificate_failure_without_caching_it(srv, monkeypatch):
    import ssl

    b = local(srv)
    b.ollama = True
    def bad_cert(*a):
        raise ssl.SSLCertVerificationError(SECRET)
    monkeypatch.setattr(b, "_dial", bad_cert)
    with pytest.raises(core.Down, match="could not prove") as error:
        b.learn()
    assert SECRET not in str(error.value) and not b.sees
    monkeypatch.setattr(b, "_get", lambda *a: {"capabilities": ["vision"]})
    b.learn()
    assert b.sees and not srv.got


def test_local_answers_and_remembers(srv):
    b, got = local(srv), []
    assert b.near and not b.sees
    assert not b.ended and b.ask("one", None, got.append) == "w0 w1 w2 " == "".join(got) and b.ended
    got.clear()
    b.ask("two", None, got.append)
    assert len(got) == 3                                # it is known now that it writes no thoughts into its answer, so it is heard at once
    path, body = srv.got[1]
    assert path == "/v1/chat/completions" and [m["content"] for m in body["messages"]] == ["R" * 30, "one", "w0 w1 w2 ", "two"] and body["reasoning_effort"] == "none"
    assert len(srv.connections) == 1                    # one line for all
    assert "Authorization" not in srv.heads[0] and b.used["cached"] == 5
    b.fresh()
    b.ask("three")
    assert len(srv.got[2][1]["messages"]) == 2


@pytest.mark.parametrize("make", [lambda srv: local(srv), lambda srv: anth(srv)])
def test_an_answer_that_ran_out_of_room_is_not_whole(srv, make):
    b = make(srv)
    assert b.ask("one") and b.ended
    srv.mode = "no room"
    assert b.ask("two") and not b.ended


def test_local_stop(srv):
    b = local(srv, thinks=True)
    b.ask("one")
    ms, got = stopped(b)
    assert ms < 100 and got and srv.gone.wait(2)        # and the server is not left writing for nobody
    b.ask("next")
    assert [m["role"] for m in srv.got[-1][1]["messages"]] == ["system"] + ["user", "assistant"] * 2 + ["user"]


def test_stop_while_nothing_comes(srv):
    """The server takes the question and says nothing."""
    import socket
    s = socket.create_server(("127.0.0.1", 0))
    b = web.OpenBrain(f"http://127.0.0.1:{s.getsockname()[1]}/v1", "m", "r", local=True)
    b.ollama = False
    b._sees = False
    threading.Timer(.3, b.stop).start()
    t = time.monotonic()
    with pytest.raises(core.Halt):
        b.ask("one")
    assert time.monotonic() - t < .5
    s.close()


@pytest.mark.parametrize("mode, said", [("thinks", "answer"), ("half thinks", "answer"), ("garbage", "w0 w1 w2 "), ("whole", "all at once"), ("no extras", "w0 w1 w2 "), ("busy once", "w0 w1 w2 ")])
def test_local_oddities(srv, mode, said):
    b, got = local(srv), []
    srv.mode = mode
    assert b.ask("one", None, got.append) == said == "".join(got)


@pytest.mark.parametrize("mode, said", [("404", "no model called m1"), ("401", "wants a key"), ("429", "too much right now"), ("500", "on its side"), ("400", "did not take the request"), ("moved", "another address"), ("html", "cannot read"),
                                        ("refusal", "turned that one down"), ("cut", "broke off in the middle"), ("error", "too much right now"), ("silent", "ran out of room"), ("circles", "stuck repeating"), ("forgets", "only read a part")])
def test_local_trouble(srv, mode, said):
    b = local(srv, rules="R" * 900)
    srv.mode = mode
    with pytest.raises(core.Down, match=said):
        b.ask("one")
    assert b.talk == []                                 # a question without an answer does not stay
    srv.mode = "ok"
    assert b.ask("two")


def test_ollama_in_its_own_words(srv):
    srv.kind = "ollama"
    b, got = local(srv, model=""), []
    b.warm()
    assert b.name == "m1" and b.sees
    assert b.ask("one", PNG, got.append) == "o0 o1 o2 " == "".join(got) and b.ended
    path, body = srv.got[-1]
    assert path == "/api/chat" and body["options"]["num_ctx"] == 32768 and body["think"] is False and body["messages"][-1]["images"]
    assert "one" not in str(srv.got[0]) and len(body["messages"]) == 2      # getting ready left nothing in the conversation


def test_forgets_the_oldest(srv):
    b = local(srv, context=1000)
    for i in range(5):
        b.ask(f"{i}" * 1000)
    sent = srv.got[-1][1]["messages"]
    assert sent[0]["role"] == "system" and sent[1]["content"][0] == "3" and sent[-1]["content"][0] == "4"


def test_nothing_there():
    with pytest.raises(core.Down, match="Nothing answers at 127.0.0.1:9"):
        web.OpenBrain("http://127.0.0.1:9/v1", "m", "r", local=True).ask("x")


@pytest.mark.parametrize("model", ["", "m1"])
def test_offline_local_server_stops_at_the_first_refused_connection(monkeypatch, model):
    b = web.OpenBrain("http://127.0.0.1:11434/v1", model, "r", local=True)
    calls = []

    def refused(*args):
        calls.append(1)
        raise ConnectionRefusedError(SECRET)

    monkeypatch.setattr(b, "_dial", refused)
    with pytest.raises(core.Down, match="Nothing answers.*Ollama.*Settings, Brain.*Find models") as got:
        b.write(web.Job(), "one", None)
    assert calls == [1] and SECRET not in str(got.value) and not b.talk


def test_answering_server_without_models_has_a_different_fix(monkeypatch):
    b = web.OpenBrain("http://127.0.0.1:1234/v1", "", "r", local=True)
    monkeypatch.setattr(b, "_get", lambda *args: {})
    monkeypatch.setattr(web, "models", lambda *args: (b.address, []))
    with pytest.raises(core.Down, match="no usable models.*Load one.*Find models"):
        b.write(web.Job(), "one", None)


def test_server_error_text_and_redirects_stay_private():
    b = web.OpenBrain("http://127.0.0.1:1234/v1", "m1", "r", local=True)
    b.plain = True
    why = json.dumps(dict(error=dict(message=f"https://invalid.test/secret {SECRET}")))
    for code in (302, 400, 401, 403):
        said = str(b.trouble(code, why))
        assert "Settings, Brain" in said and "invalid.test" not in said and SECRET not in said
        if code == 403:
            assert "denied access" in said and "key" not in said


@pytest.mark.parametrize("address, key, said", [("http://example.com/v1", "", "in your windows to example.com without https"), ("http://192.168.1.5/v1", SECRET, "your key to 192.168.1.5"), ("nonsense", "", "not a working address"), ("ftp://x/v1", "", "not a working address"), ("http://127.0.0.1:99999/v1", "", "not a working address")])
def test_where_nothing_is_sent(address, key, said):
    with pytest.raises(core.Down, match=said) as e:
        web.OpenBrain(address, "m", "r", key, local=True).ask("x")
    assert SECRET not in str(e.value)


def test_a_name_that_leads_away(monkeypatch):
    monkeypatch.setattr(web, "_look_up", lambda *a: ["93.184.216.34"])
    with pytest.raises(core.Down, match="leads to a machine outside"):
        web.OpenBrain("http://bigbox.local/v1", "m", "r", local=True).ask("x")


def test_home():
    assert all(map(web.is_home, ("http://localhost", "http://bigbox:1", "http://10.1.2.3", "http://172.20.0.1", "http://100.100.1.1", "http://[fd00::1]", "http://[::1]:5", "http://x.ts.net")))
    assert not any(map(web.is_home, ("http://example.com", "http://172.32.0.1", "http://8.8.8.8", "http://100.200.1.1", "", "http://[2001:db8::1]", "http://127.0.0.1.example.com")))
    assert web.leads_away(["8.8.8.8", "10.0.0.1"]) and not web.leads_away(["10.0.0.1", "2a00::1"]) and web.leads_away(["2a00::1"])


def test_anthropic(srv):
    b, got = anth(srv), []
    assert b.ask("one", PNG, got.append) == "a0 a1 a2 " == "".join(got) and b.ended
    b.ask("two")
    path, body = srv.got[1]
    assert path == "/v1/messages" and body["system"][0]["cache_control"]["ttl"] == "1h" and body["cache_control"] and body["output_config"] == dict(effort="low")
    assert not {"temperature", "thinking"} & set(body)
    assert body["messages"][1]["content"][0] == dict(type="thinking", thinking="", signature="SIG")       # as it came
    assert {k.lower(): v for k, v in srv.heads[0].items()}["x-api-key"] == SECRET and b.used == dict(read=92, cached=90, wrote=9)


def test_anthropic_searches(srv):
    b = anth(srv, web=True)
    srv.mode = "search"
    assert b.ask("one") == "a0 a1 a2 "
    again = srv.got[1][1]["messages"]
    assert again[-1]["role"] == "assistant" and again[-1]["content"][1]["input"] == dict(query="x")


def test_anthropic_stop(srv):
    b = anth(srv)
    ms, got = stopped(b)
    assert ms < 100 and got
    b.ask("next")
    assert [m["role"] for m in srv.got[-1][1]["messages"]] == ["user", "assistant", "user"]


@pytest.mark.parametrize("mode, said", [("401", "did not accept the key"), ("404", "no model called claude-sonnet-5-6"), ("429", "too much right now"), ("400", "did not take"), ("529", "on its side"), ("refusal", "turned that one down"), ("cut", "broke off"), ("overloaded", "on its side"), ("html", "cannot read")])
def test_anthropic_trouble(srv, mode, said):
    b = anth(srv)
    srv.mode = mode
    with pytest.raises(core.Down, match=said) as e:
        b.ask("one")
    assert SECRET not in str(e.value) and b.talk == []


def test_a_broken_key_is_not_repeated(srv, monkeypatch):
    monkeypatch.setenv("SOME_KEY", SECRET + "\nX: y")
    b = brains.pick(dict(brain=dict(use="api", model="m", key="SOME_KEY", address=f"http://127.0.0.1:{srv.port}/v1")))
    with pytest.raises(core.Down, match="characters in it") as e:
        b.ask("x")
    assert SECRET not in repr(e.value) and not srv.got
    with pytest.raises(core.Down) as e:
        brains.pick(dict(brain=dict(use="api", key=SECRET)))
    assert SECRET not in str(e.value)


# ---- the rest ----

def test_pick():
    p = lambda s, r="planner", **m: brains.pick(s, r, rules="r", **m)
    a, t = p({}), p(None, "thinker")
    assert (type(a), a.name, t.name) == (claude.ClaudeBrain, *brains.MODELS["claude"])
    s = dict(brain=dict(use="chatgpt"), thinker=dict(use="claude"))
    assert isinstance(p(s), codex.CodexBrain) and p(s, "thinker").name == brains.MODELS["claude"][1]
    s = dict(brain=dict(use="local", model="q", address="http://10.0.0.5:8000/v1"), thinker={})
    assert p(s).near and p(s, "thinker").name == "q" and not p(s).thinks and p(s, "thinker").thinks
    assert not p(dict(brain=dict(use="local", model="big:cloud"))).near and brains.leaves(dict(brain=dict(use="local", model="big:cloud"))) == "Ollama's cloud"
    assert isinstance(p(dict(brain=dict(use="api"))), web.AnthropicBrain)
    r = p(dict(brain=dict(use="api", model="a/b", address="https://openrouter.ai/api/v1", key="")))
    assert isinstance(r, web.OpenBrain) and not r.near and r.sees
    assert brains.mind(dict(brain=dict(use="api", address="https://openrouter.ai/api/v1")))["key"] == "OPENROUTER_API_KEY"
    for bad in (dict(use="other"), dict(use="api", address="https://x.com/v1")):
        with pytest.raises(core.Down):
            p(dict(brain=bad))


def test_every_brain_is_one():
    for use in ("claude", "chatgpt", "local", "api"):
        b = brains.pick(dict(brain=dict(use=use)), rules="r")
        assert all(hasattr(b, n) for n in ("name", "room", "sees", "near", "ended", "ask", "stop", "fresh", "warm", "close"))
        b.stop()
        b.close()


def test_discover_and_status(srv, home, monkeypatch):
    monkeypatch.setattr(web, "PROGRAMS", {srv.port: "Ollama", 9: "none"})
    found = brains.discover()
    assert [(f["name"], [m["id"] for m in f["models"]]) for f in found] == [("Ollama", ["m1"])]
    assert brains.models(f"127.0.0.1:{srv.port}")[0].endswith("/v1")
    exe(home, "claude", CLAUDE)
    exe(home, "codex", CODEX)
    s = brains.status()
    assert s["claude"]["ok"] and s["chatgpt"]["ok"] and s["local"] == found
    (home / "mode").write_text("key")
    assert brains.state("claude") == brains.state("chatgpt") == "key"
    (home / "mode").write_text("out")
    assert brains.state("claude") == brains.state("chatgpt") == "out"


SECRET_TOOL = r'''
import json, os, sys
at = os.environ["HOME"] + "/ring"; ring = json.load(open(at)) if os.path.exists(at) else {}
open(os.environ["HOME"] + "/argv", "a").write(repr(sys.argv))
what, name = sys.argv[1], sys.argv[-1]
if what == "store": ring[name] = sys.stdin.read()
if what == "clear": ring.pop(name, None)
json.dump(ring, open(at, "w"))
if what == "lookup": sys.stdout.write(ring.get(name, "")); sys.exit(name not in ring)
'''


def test_keys(home, monkeypatch):
    monkeypatch.setenv("PATH", str(home / "bin"))
    with pytest.raises(core.Down, match="libsecret"):
        keys.key_set("MY_KEY", SECRET)
    assert keys.key_get("MY_KEY") == "" == keys.key_where("MY_KEY")
    exe(home, "secret-tool", SECRET_TOOL)
    keys.key_set("MY_KEY", f" {SECRET}\n")
    assert keys.key_get("MY_KEY") == SECRET and keys.key_where("MY_KEY") == "keyring" and SECRET not in (home / "argv").read_text()
    monkeypatch.setenv("MY_KEY", "from-outside")
    assert keys.key_get("MY_KEY") == "from-outside" and keys.key_where("MY_KEY") == "environment"
    monkeypatch.delenv("MY_KEY")
    keys.key_drop("MY_KEY")
    assert keys.key_get("MY_KEY") == ""
    with pytest.raises(core.Down) as e:
        keys.key_get(SECRET)
    assert SECRET not in str(e.value)


# ---- found when it was read once more ----

def test_a_model_that_thinks_for_ever(monkeypatch):
    b = web.OpenBrain("http://127.0.0.1:9/v1", "m", "", local=True)
    b.most = .3

    def write(job, *_):
        while not job.dead:
            job.q.put(("alive", None))
            time.sleep(.02)
        raise core.Halt()
    monkeypatch.setattr(b, "write", write)
    out = []

    def go():
        try:
            b.ask("x")
        except core.Down as e:
            out.append(str(e))
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(4)
    b.stop()
    assert out and "too long" in out[0]


def test_claude_no_spare_after_the_end(cl, monkeypatch):
    settle, make, made = cl._spare, cl._make, []
    monkeypatch.setattr(cl, "_make", lambda: made.append(make()) or made[-1])

    def late(*a):
        threading.Timer(.0, cl.close).start()       # the program is closed just between the question and the spare one
        time.sleep(.2)
        settle(*a)
    monkeypatch.setattr(cl, "_spare", late)
    with pytest.raises(core.Halt):
        cl.ask("hello")
    time.sleep(.3)
    left = [p for p in made if p.running]
    for p in left:
        p.kill()
    assert not left
