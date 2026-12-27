"""The socket: who gets in, one program only, and who may say yes."""
import json
import os
import shlex
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import guests, ipc  # noqa: E402
from terp.app import Next  # noqa: E402
from terp.core import Outcome  # noqa: E402
from terp.run import Desk  # noqa: E402

LINUX = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def server(home):
    s = ipc.Server(lambda m, peer, tell: dict(ok=True, pid=peer.pid, uid=peer.uid, hand=peer.by_hand(), got=m))
    yield s
    s.close()


def test_there_and_back(server):
    a = ipc.call(dict(cmd="x", text="Größe\n\"quoted\""))
    assert a["ok"] and a["got"]["text"] == "Größe\n\"quoted\"" and a["uid"] == os.getuid() and a["pid"] == os.getpid()
    assert ipc.running()


def test_open_to_nobody_else(server):
    assert stat.S_IMODE(os.stat(server.at).st_mode) == 0o600 and stat.S_IMODE(os.stat(server.at.parent).st_mode) == 0o700


def test_another_user(server, monkeypatch):
    monkeypatch.setattr(ipc.os, "getuid", lambda: 12345)
    with pytest.raises(ipc.NotRunning):
        ipc.call(dict(cmd="x"))


def test_only_one(server):
    with pytest.raises(ipc.Taken):
        ipc.Server(lambda *a: {})
    assert ipc.running()                                    # the first one was not hurt


def test_after_a_crash(home):
    """The socket file is still there, but nobody listens."""
    at = ipc.path()
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(at))
    s.close()
    with pytest.raises(ipc.NotRunning):
        ipc.call(dict(cmd="x"))
    new = ipc.Server(lambda *a: dict(ok=True))
    assert ipc.running()
    new.close()
    assert not at.exists() and not ipc.running()


def test_rubbish(server):
    for bad in (b"hello\n", b"[1]\n", b"{\"cmd\": 5}\n", b"[" * 5000 + b"\n", b"\xff\xfe\n"):
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(str(server.at))
            s.sendall(bad)
            assert json.loads(s.recv(4096))["ok"] is False
    with socket.socket(socket.AF_UNIX) as s:                # one endless line
        s.connect(str(server.at))
        s.settimeout(5)
        try:
            for _ in range(40):
                s.sendall(b"x" * 65536)
            got = s.recv(10)
        except OSError:
            got = b""
        assert got == b""
    assert ipc.running()


def test_a_handler_that_breaks(home):
    s = ipc.Server(lambda m, p, t: 1 / 0)
    a = ipc.call(dict(cmd="x"))
    assert a["ok"] is False and "ZeroDivisionError" in a["error"]
    s.close()


def test_events_come_first(home):
    def handle(m, peer, tell):
        tell(dict(event="step", text="one"))
        tell(dict(event="step", text="two", ok=True))
        return dict(ok=True)
    s, got = ipc.Server(handle), []
    assert ipc.call(dict(cmd="do"), got.append)["ok"] and [g["text"] for g in got] == ["one", "two"]
    s.close()


# ---- who may say yes ----

ASK = "import sys; sys.path.insert(0, %r); from terp import ipc; print(ipc.call(dict(cmd='x'))['hand'], flush=True)" % str(LINUX)


def in_terminal(tmp_path, args, called="xterm", shell=("bash", "--norc", "-i")):
    """What it says when it is typed into a shell, in a program of that name that gives it a terminal."""
    name = tmp_path / called
    name.symlink_to(os.path.realpath(sys.executable))
    host = "import os, pty, sys\npid, fd = pty.fork()\nif pid == 0: os.execvp(sys.argv[2], sys.argv[2:])\nos.write(fd, sys.argv[1].encode())\ntry:\n    while b := os.read(fd, 4096): os.write(1, b)\nexcept OSError: pass\nos.waitpid(pid, 0)\n"
    return subprocess.run([str(name), "-c", host, shlex.join(args) + "; exit\n", *shell], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30).stdout


def test_typed_in_a_terminal(server, monkeypatch, tmp_path):
    monkeypatch.setattr(ipc, "agent", lambda args: False)                   # the test itself may be run by one
    (tmp_path / "ask.py").write_text(ASK)
    line = [sys.executable, str(tmp_path / "ask.py")]
    assert "True" in in_terminal(tmp_path, line)
    assert "False" in in_terminal(tmp_path, line, "tmux")
    assert "False" in in_terminal(tmp_path, line, "somebody")               # an agent that is on no list


def test_who_types():
    sh, term = ["-bash"], ["/usr/libexec/gnome-terminal-server"]
    for above in ([sh, term], [["zsh"], ["/usr/bin/zsh", "-i"], ["/usr/libexec/ptyxis-agent", "--socket-fd=3"]], [["bash", "--rcfile", "/x/kitty.bash"], ["kitty"], ["systemd"]], [["fish"], ["/usr/bin/python3", "/usr/bin/terminator"]],
                  [["-bash"], ["sshd: ada@pts/0"], ["sshd: ada [priv]"]], [["-bash"], ["/bin/login", "-p", "--"]], [["bash"], ["foot"]]):
        assert ipc.typed(above), above
    for above in ([], [sh], [term], [sh, ["tmux", "new", "-d"], term], [sh, ["SCREEN"]], [sh, ["script", "-qc", "x"], sh, term], [["sh", "-c", "terppilot yes"], term], [["bash", "x.sh"], sh, term], [["bash", "-lc", "x"], term], [["python3", "agent.py"], sh, term],
                  [sh, ["node", "/x/some-agent.js"], sh, term], [sh, term, ["claude"]], [sh, ["code", "--type=ptyHost"]], [["fish", "-C", "terppilot yes"], term], [sh, ["python3", "/x/tool.py"]]):
        assert not ipc.typed(above), above


def test_what_an_agent_is():
    assert ipc.agent(["node", "/usr/lib/node_modules/@openai/codex/bin/codex.js"]) and ipc.agent(["/opt/claude"]) and ipc.agent(["python", "-m", "terp", "mcp"])
    assert not ipc.agent(["/bin/bash", "-i"]) and not ipc.agent(["gnome-terminal", "--", "vim", "claude.txt"])


@pytest.mark.parametrize("args", [["/opt/bin/hermes", "chat"], ["python3", "/opt/bin/hermes-agent"], ["python", "-m", "hermes_cli.main"],
                                  ["node", "/opt/bin/t3code.js"], ["/opt/t3-code"], ["/opt/T3 Code (Nightly)"]])
def test_agent_above_a_terminal_cannot_answer(args):
    assert ipc.agent(args)
    assert not ipc.typed([["bash"], ["kitty"], args])


@pytest.mark.parametrize("name", ["myhermes", "hermescope", "t3", "t3codec", "at3-code"])
def test_unrelated_process_above_a_terminal(name):
    assert not ipc.agent([name])
    assert ipc.typed([["bash"], ["kitty"], [name]])


def test_not_from_a_script(server):
    out = subprocess.run([sys.executable, "-c", ASK], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20).stdout
    assert "False" in out


def test_not_from_an_agent(server, tmp_path):
    """Even one that has a terminal."""
    agent = tmp_path / "codex"
    agent.write_text(f"#!{sys.executable}\nimport subprocess, sys\nsubprocess.run([sys.executable, '-c', {ASK!r}])\n")
    agent.chmod(0o700)
    assert "False" in in_terminal(tmp_path, [str(agent)])


class App:
    """What Desk needs of the Assistant."""

    def __init__(self, **settings):
        self.settings = settings
        self.parts = type("P", (), dict(tests=False, problems={}, took={}, told=lambda s: {}))()
        self.s = dict.fromkeys(("line", "notes"), "private words") | dict(phase="asleep", question="", asked=0.0, busy=False, source="you", open=False, muted=False, quiet=False, speaking=False, dictating=False, failed=False,
                                                                        mood="off", since=0, shortcut="", shortcut_note="", voice=False, voice_note="", ready=True, locked=False)
        self.did, self.cancelled = [], []

    def state(self): return self.s
    def answer(self, yes, asked): self.did.append(("answer", yes))
    def stop(self): self.did.append("stop")
    def cancel(self, n): self.cancelled.append(n)
    def request(self, text, source="you", told=None, done=None, **more):
        self.did.append((text, source))
        self.last = Next(text, source=source, told=told, done=done, **more)
        if done and text != "for ever":
            if told:
                told("step", dict(text="Did it", ok=True))
            done(Outcome("done", "Done"))
        return self.last


class Peer:
    def __init__(self, hand): self.hand = hand
    def by_hand(self): return self.hand


YOU, SCRIPT, nobody = Peer(True), Peer(False), lambda m: True


def test_yes_needs_a_hand():
    a = App(agents=True)
    a.s.update(phase="holding", question="Delete it", asked=time.time() - 5)
    d = Desk(a, lambda: True)
    for cmd in ("question", "yes", "no"):
        assert not d.handle(dict(cmd=cmd, asked=a.s["asked"]), SCRIPT, nobody)["ok"]
    assert a.did == []
    q = d.handle(dict(cmd="question"), YOU, nobody)
    assert q["question"] == "Delete it" and not q["seen"]                                 # there is a bar, but who knows whether somebody saw it
    assert d.handle(dict(cmd="question"), YOU, nobody)["seen"]
    a.s["asked"] -= 1                                                                    # another question in its place
    assert not (q := d.handle(dict(cmd="question"), YOU, nobody))["seen"]
    assert not d.handle(dict(cmd="yes", asked=q["asked"] - 1), YOU, nobody)["ok"]        # another question
    assert not d.handle(dict(cmd="yes"), YOU, nobody)["ok"] and a.did == []
    assert d.handle(dict(cmd="yes", asked=q["asked"]), YOU, nobody)["ok"] and a.did == [("answer", True)]


def test_a_question_nobody_has_seen():
    a = App()
    a.s.update(phase="holding", question="Delete it", asked=time.time() - 5)
    d = Desk(a)
    assert not d.handle(dict(cmd="question"), YOU, nobody)["seen"] and d.handle(dict(cmd="question"), YOU, nobody)["seen"]
    a.s["asked"] = time.time()
    assert not d.handle(dict(cmd="yes", asked=a.s["asked"]), YOU, nobody)["ok"]          # it came up just now


def test_do_never_answers():
    a = App(agents=True)
    d = Desk(a)
    for text in ("yes", "yes do it", "sure, go ahead"):
        assert not d.handle(dict(cmd="do", text=text), YOU, nobody)["ok"]
    assert a.did == []
    assert d.handle(dict(cmd="do", text="undo that"), YOU, nobody)["ok"]                 # a no only where there is a question
    a.s["phase"] = "holding"
    for text in ("no", "undo that", "open Files"):
        assert not d.handle(dict(cmd="do", text=text), YOU, nobody)["ok"]
    assert len(a.did) == 1


@pytest.mark.parametrize("agents", [False, True])
def test_a_question_is_not_for_everybody(agents):
    """It may hold a whole message that is about to be sent."""
    a = App(agents=agents)
    a.s.update(phase="holding", question="Send “see you at 7” to Ada?")
    d = Desk(a)
    assert "see you" in d.handle(dict(cmd="status"), YOU, nobody)["state"]["question"]
    got = d.handle(dict(cmd="status"), SCRIPT, nobody)["state"]
    assert got["phase"] == "holding" and got["question"] == ""
    if agents:
        assert d.handle(dict(cmd="status", agent=True), YOU, nobody)["state"] == dict(phase="holding", busy=False)


def test_nonwait_early_completion_is_not_registered_again(monkeypatch):
    a = App(agents=True)
    d, notes = Desk(a), []
    monkeypatch.setattr(guests, "note", lambda who, program, verb, o: notes.append((who, verb, o.status)))
    assert d.handle(dict(cmd="do", text="open Files", source="codex"), SCRIPT, nobody)["ok"]
    assert not d.theirs and notes == [("codex", "do", "done")]
    a.settings["agents"] = False
    d.changed({"agents"})
    assert not a.cancelled
    assert d.handle(dict(cmd="do", text="open Files"), YOU, nobody)["ok"]
    assert a.did[-1] == ("open Files", "you") and len(notes) == 1


def test_nonwait_revoke_while_posting_cannot_come_back(monkeypatch):
    a = App(agents=True)
    d, notes, job = Desk(a), [], object()
    callbacks = {}

    def request(text, **more):
        callbacks.update(more)
        a.settings["agents"] = False
        d.changed({"agents"})
        a.settings["agents"] = True
        return job

    monkeypatch.setattr(a, "request", request)
    monkeypatch.setattr(guests, "note", lambda who, program, verb, o: notes.append(o.status))
    d.handle(dict(cmd="do", text="open Files"), SCRIPT, nobody)
    assert a.cancelled == [job] and not d.theirs
    assert callbacks["enter"](None).status == "declined"
    callbacks["done"](Outcome("stopped"))
    callbacks["done"](Outcome("done"))
    assert notes == ["stopped"]


def test_other_programs_need_leave():
    a = App(agents=False)
    d = Desk(a)
    for m in (dict(cmd="do", text="open Files"), dict(cmd="undo"), dict(cmd="status", agent=True), dict(cmd="do", text="x", agent=True)):
        assert "may not use this PC" in d.handle(m, SCRIPT, nobody)["error"]
    a.settings["agents"] = True
    said = []
    got = d.handle(dict(cmd="do", text="open Files", wait=True, agent=True, source="codex"), SCRIPT, lambda m: said.append(m) or True)
    assert got["ok"] and got["outcome"]["say"] == "Done" and a.did == [("open Files", "codex")] and said[0]["text"] == "Did it"
    assert "private words" not in json.dumps(d.handle(dict(cmd="status"), YOU, nobody)) + json.dumps(d.handle(dict(cmd="status", agent=True), SCRIPT, nobody))


def test_whoever_asked_is_gone():
    a = App()
    d = Desk(a)
    began = time.monotonic()
    got = d.handle(dict(cmd="do", text="for ever", wait=True), YOU, lambda m: False)
    assert a.cancelled == [a.last] and a.last.goal == "for ever"
    assert got["outcome"]["status"] == "stopped" and time.monotonic() - began < 8


# ---- MCP ----

def test_mcp_without_the_program(home):
    say = [dict(jsonrpc="2.0", id=1, method="initialize", params=dict(protocolVersion="2025-06-18", clientInfo=dict(name="codex <b>"))), dict(jsonrpc="2.0", method="notifications/initialized"),
           dict(jsonrpc="2.0", id=2, method="tools/list"), dict(jsonrpc="2.0", id=3, method="tools/call", params=dict(name="do", arguments=dict(request="open Files"))), dict(jsonrpc="2.0", id=4, method="nonsense")]
    p = subprocess.Popen([sys.executable, "-m", "terp", "mcp"], cwd=LINUX, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    p.stdin.write("".join(json.dumps(m) + "\n" for m in say))
    p.stdin.flush()
    got = {m["id"]: m for m in (json.loads(p.stdout.readline()) for _ in range(4))}
    p.stdin.close()
    assert p.wait(10) == 0
    assert got[1]["result"]["protocolVersion"] == "2025-06-18" and got[4]["error"]["code"] == -32601
    names = [t["name"] for t in got[2]["result"]["tools"]]
    assert names == ["look", "act", "check", "task", "status", "stop"]                        # and nothing that answers a question
    assert got[3]["result"]["isError"] and "not running" in got[3]["result"]["content"][0]["text"]


def test_command_line_without_the_program(home):
    def run(*a): return subprocess.run([sys.executable, "-m", "terp", *a], cwd=LINUX, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    assert run("talk").returncode == 2 and "not running" in run("stop").stderr
    assert json.loads(run("status", "--json").stdout) == dict(ok=False, running=False)
    assert run("nonsense").returncode == 1 and run("--help").returncode == 0 and run("do").returncode == 1


def test_a_fake_brain_does_not_open_the_door():
    """Whoever starts it with --fake-brain gets no more than the settings allow."""
    a = App(agents=False)
    a.parts.tests = True
    d = Desk(a, lambda: None)
    for m in (dict(cmd="do", text="open Files", wait=True, agent=True, source="codex"), dict(cmd="do", text="open Files", wait=True)):
        got = d.handle(m, SCRIPT, lambda m: True)
        assert not got["ok"] and "settings" in got["error"]
