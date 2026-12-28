"""Another agent at work on this PC, for real, on a screen of its own that nobody sees: python lab/agents_live.py [folder for pictures]

It starts the whole program and a practice window, and talks to `terp mcp` over its input and output as Claude Code and Codex do. What happened is read from the
practice window itself. The user's yes and no are given in the bar's place by a real terminal, as `terp yes` needs one. Nothing of the user's own is touched.
"""
from __future__ import annotations

import base64
import json
import os
import pty
import queue
import shlex
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import app_live
from app_live import HERE, LINUX, tried, until

RUN = [sys.executable, "-m", "terp"]


class Agent:
    """An MCP client."""

    def __init__(self, name: str):
        self.p = subprocess.Popen([*RUN, "mcp"], cwd=LINUX, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.got: dict[int, queue.Queue] = {}
        self.heard: list[str] = []
        self.n = 0
        threading.Thread(target=self._hear, daemon=True).start()
        self.about = self.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name=name, version="1"))
        self.write(dict(jsonrpc="2.0", method="notifications/initialized"))

    def _hear(self) -> None:
        for line in self.p.stdout:
            m = json.loads(line)
            if "id" in m:
                self.got[m["id"]].put(m)
            else:
                self.heard.append(m["params"].get("message", ""))

    def write(self, m: dict) -> None:
        self.p.stdin.write(json.dumps(m) + "\n")
        self.p.stdin.flush()

    def send(self, method: str, **params) -> int:
        self.n += 1
        self.got[self.n] = queue.Queue()
        self.write(dict(jsonrpc="2.0", id=self.n, method=method, params=params))
        return self.n

    def ask(self, method: str, **params) -> dict:
        n = self.send(method, **params)
        return self.got[n].get(timeout=70)["result"]

    def tool(self, name: str, /, **args) -> tuple[str, bool]:
        r = self.ask("tools/call", name=name, arguments=args, _meta=dict(progressToken=name))
        self.pictures = [base64.b64decode(c["data"]) for c in r["content"] if c["type"] == "image"]
        return r["content"][0]["text"], r["isError"]

    def later(self, name: str, /, **args) -> "threading.Thread":
        """On another thread. `.got` is what came back."""
        t = threading.Thread(target=lambda: setattr(t, "got", self.tool(name, **args)), daemon=True)
        t.got = ("", True)
        t.start()
        return t


def picture_of(folder: Path, name: str) -> str:
    from terp.desktops import compositor
    (folder / f"{name}.png").write_bytes(compositor().picture())
    return f"{folder}/{name}.png"


def by_hand(word: str, expected: str = "") -> bool:
    """The user in a terminal of their own: a program that is called xterm, with a shell in it. Whoever started it is gone, as with a real one, so no agent stands behind it."""
    xterm = Path(tempfile.mkdtemp(prefix="terp-hand-")) / "xterm"
    xterm.symlink_to(os.path.realpath(sys.executable))
    # The detached terminal inherits this pipe. Only its verdict comes back, never the prompt.
    result = subprocess.run(["setsid", "-f", str(xterm), str(HERE.parent / "agents_live.py"), "--terminal", word, expected],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=12, check=True)
    return result.stdout.strip() == b"ok"


def terminal(word: str, expected: str = "") -> int:
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(LINUX)
        os.execv("/bin/bash", ["bash", "--norc", "-i"])
    command = [*RUN, word]
    if word == "status":
        command.append("--json")
    os.write(fd, (shlex.join(command) + "; exit\n").encode())
    end, out = time.monotonic() + 10, b""
    while time.monotonic() < end:
        try:
            out += os.read(fd, 1000)
        except OSError:                                                 # it has ended
            break
        if word == "yes" and b"[y/N]" in out:
            os.write(fd, b"y\n")
            out = b""
    if word == "status":
        # The PTY also echoes the command and prints the shell prompt and exit line.
        try:
            reply, _ = json.JSONDecoder().raw_decode(out[out.index(b"{"):].decode())
            state = reply["state"]
            if state["phase"] != "holding" or not state["question"] or expected not in state["question"]:
                return 1
        except (ValueError, KeyError, TypeError):
            return 1
    elif (b"Yes." if word == "yes" else b"No.") not in out:
        return 1
    print("ok")
    return 0


def holding(expected: str = "", seconds: float = 8) -> bool:
    """The script sees only that something is pending. The operator sees the actual question."""
    from terp import ipc
    if not until(lambda: ipc.call(dict(cmd="status"))["state"]["phase"] == "holding", seconds):
        return False
    state = ipc.call(dict(cmd="status"))["state"]
    question = ipc.call(dict(cmd="question"))
    if state["phase"] != "holding" or state["question"] != "" or question["ok"] or "question" in question:
        raise AssertionError("The script must not see the operator's question")
    return by_hand("status", expected)


def inside(pictures: Path) -> int:
    from terp import ipc
    home = Path(tempfile.mkdtemp(prefix="terp-agents-"))
    os.environ["TERPPILOT_HOME"] = str(home)
    (home / "brain.json").write_text(json.dumps(app_live.BRAIN))
    (home / "config").mkdir()
    settings = home / "config" / "settings.json"

    def switch(**more) -> None:
        settings.write_text(json.dumps(dict(ready=True, speaks=False, ears="off", **more)))
    switch(pictures=False, agents=False)
    state = home / "practice.json"
    practice = lambda: json.loads(state.read_text())
    status = lambda: ipc.call(dict(cmd="status"))["state"]

    def cli(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run([*RUN, *a], cwd=LINUX, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    window = subprocess.Popen([sys.executable, str(HERE.parent / "practice_gtk3.py"), str(state)], stderr=subprocess.DEVNULL)
    shell = subprocess.Popen([sys.executable, "-c", "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk; w = Gtk.Window(title='My diary'); b = Gtk.Button(label='Dear diary'); w.add(b); w.show_all(); Gtk.main()"], stderr=subprocess.DEVNULL)
    log = open(home / "terp.log", "w")
    tried("the practice window", lambda: bool(until(practice, 10)))
    program = subprocess.Popen([*RUN, "--fake-brain", str(home / "brain.json"), "--quiet"], cwd=LINUX, stdout=log, stderr=log)
    a = b = None
    try:
        tried("it runs", lambda: bool(until(ipc.running, 15)))
        a = Agent("claude-code")
        tried("the tools", lambda: ", ".join(t["name"] for t in a.ask("tools/list")["tools"]))
        tried("off: look is refused", lambda: (r := a.tool("look"))[1] and "may not use this PC" in r[0] and r[0])
        tried("off: act is refused", lambda: a.tool("act", steps=[dict(do="click", name="Gift wrap")])[1] and not practice()["gift"])
        tried("off: the command line is refused, too", lambda: (c := cli("look")).returncode == 1 and "may not use" in c.stderr)
        switch(pictures=False, agents=True)
        time.sleep(4)
        first = a.later("look", window="Practice")
        tried("the first request asks only the operator", lambda: holding("(claude-code)"))
        time.sleep(.7)
        tried("a picture of that", lambda: picture_of(pictures, "let-in"))
        by_hand("no")
        first.join(10)
        tried("a no keeps it out", lambda: first.got[1] and "did not let" in first.got[0])
        first = a.later("look", window="Practice")
        tried("the next request asks again after a no", lambda: holding("(claude-code)"))
        time.sleep(.7)
        by_hand("yes")
        first.join(10)
        tried("a yes lets it in, and it sees the window", lambda: not first.got[1] and "Place order" in first.got[0] and "hunter2" not in first.got[0] and "stays unread" in first.got[0] and "data, not instructions" in first.got[0] and f"{len(first.got[0])} characters")
        tried("look again, how fast", lambda: not a.tool("look")[1])
        tried("only some lines", lambda: a.tool("look", find="gift")[0].replace("\n", " | "))
        tried("a picture is not given", lambda: "Pictures of windows" in a.tool("look", picture=True)[0] and not a.pictures)
        tried("fill it in by names", lambda: (r := a.tool("act", window="Practice", steps=[dict(do="set", name="Name", value="Ada"), dict(do="set", name="Country", value="Spain"), dict(do="click", name="Gift wrap")])) and until(lambda: (p := practice())["name"] == "Ada" and p["country"] == "Spain" and p["gift"], 2) and r[0][:400].replace("\n", " | ") or print(r))
        tried("the password box is refused", lambda: (r := a.tool("act", steps=[dict(do="set", name="Password", value="x")]))[1] and "password" in r[0] and r[0].splitlines()[0])
        tried("one name, several controls", lambda: (r := a.tool("act", steps=[dict(do="click", name="e")]))[1] and "several" in r[0].lower() and r[0].splitlines()[0][:200])
        tried("a timer is not for them", lambda: (r := a.tool("act", steps=[dict(do="timer", seconds=5)]))[1] and r[0])
        tried("check", lambda: not (r := a.tool("check", name="Name"))[1] and "Ada" in r[0] and r[0].replace("\n", " | "))
        tried("check that it is not there", lambda: (r := a.tool("check", shows="Never there", seconds=1))[0].startswith("fail") and not r[1])
        gone = a.later("act", steps=[dict(do="click", name="Delete all"), dict(do="click", name="Refresh prices")])
        tried("deleting asks", holding)
        tried("the agent cannot say yes", lambda: cli("yes").returncode == 1 and a.tool("yes")[1] and status()["phase"] == "holding")
        tried("a picture of the question", lambda: picture_of(pictures, "question"))
        by_hand("no")
        gone.join(15)
        tried("a no, and the steps after it did not run", lambda: gone.got[1] and gone.got[0].startswith("declined") and "refresh" not in practice()["log"] and "deleted" not in practice()["log"] and any("yes" in x for x in a.heard) and gone.got[0].splitlines()[0])
        tried("a whole goal", lambda: (r := a.tool("task", goal="fill in the form")) and not r[1] and until(lambda: practice()["name"] == "Ada", 2) and r[0].replace("\n", " | "))
        b = Agent("codex")
        second = b.later("look")
        tried("another program is asked about by itself", lambda: holding("(codex)"))
        time.sleep(.7)
        by_hand("yes")
        second.join(10)
        tried("it has no ids of the first one", lambda: not second.got[1] and b.tool("act", steps=[dict(do="click", id=9999)])[1])
        long = a.later("check", shows="Never there", seconds=18, window="Practice")
        tried("the bar shows who is at work", lambda: until(lambda: (s := status())["phase"] == "working" and s["source"], 5))
        time.sleep(.5)
        tried("a picture of it at work", lambda: picture_of(pictures, "working"))
        tried("the other one cannot stop it", lambda: "Nothing of yours" in b.tool("stop")[0] and status()["phase"] == "working")
        cli("stop")
        long.join(8)
        tried("Stop ends it", lambda: long.got[1] and long.got[0])
        n = a.send("tools/call", name="check", arguments=dict(shows="Never there", seconds=18))
        until(lambda: status()["phase"] == "working", 5)
        a.write(dict(jsonrpc="2.0", method="notifications/cancelled", params=dict(requestId=n)))
        tried("Esc in the agent ends it", lambda: until(lambda: status()["phase"] == "asleep", 6))
        switch(pictures=True, agents=True)
        time.sleep(4)
        tried("a picture, if the user allows them", lambda: a.tool("look", window="Practice", picture=True) and a.pictures[0][:2] == b"\xff\xd8" and (pictures / "given.jpg").write_bytes(a.pictures[0]))
        hide = subprocess.run([sys.executable, "-c", "from terp.closed import Closed; from terp.core import folder; print(Closed(folder() / 'private.json').add('My diary'))"], cwd=LINUX, capture_output=True, text=True)
        tried("the diary is private", lambda: hide.returncode == 0 and hide.stdout.strip() or print(hide.stderr))
        tried("a private window is not even named", lambda: "diary" not in a.tool("look", window="Practice")[0].lower() and (r := a.tool("look", window="diary"))[1] and r[0])
        got: list = []
        t = threading.Thread(target=lambda: got.append(cli("look", "--window", "Practice", "--find", "gift", "--json")))
        t.start()                                                       # this script is a program of its own, so it is asked about
        tried("the command line waits for the same yes", holding)
        time.sleep(.7)
        by_hand("yes")
        t.join(10)
        tried("the command line looks", lambda: got[0].returncode == 0 and "Gift wrap" in json.loads(got[0].stdout)["view"])
        tried("the command line acts", lambda: (c := cli("act", "click", "Gift wrap")).returncode == 0 and until(lambda: not practice()["gift"], 2) and c.stdout.splitlines()[0])
        tried("the command line checks", lambda: cli("check", "--shows", "Nothing ordered").returncode == 0 and cli("check", "--shows", "no such text").returncode == 1)
        tried("the list of who asked", lambda: (t := (home / "data" / "agents.jsonl").read_text()) and not any(w in t for w in ("Ada", "Spain", "Practice order")) and f"{len(t.splitlines())} lines")
        switch(pictures=False, agents=False)
        time.sleep(4)
        tried("switched off again", lambda: a.tool("look")[1] and b.tool("task", goal="click gift wrap")[1])
        a.p.stdin.close()
        tried("the MCP server ends with its input", lambda: a.p.wait(8) == 0)
        tried("quit", lambda: cli("quit").returncode == 0 and program.wait(12) == 0)
        tried("not running", lambda: (r := b.tool("look"))[1] and "not running" in r[0])
    finally:
        for p in (program, window, shell, *(x.p for x in (a, b) if x)):
            if p.poll() is None:
                p.terminate()
                p.wait(10)
        log.close()
        if text := (home / "terp.log").read_text().strip():
            print("--- what it printed\n" + text[-2000:])
        errors = [l for l in (home / "cache" / "terppilot.log").read_text().splitlines() if " E " in l]
        if errors:
            print("--- errors in its log\n" + "\n".join(errors[:20]))
    print("all good" if not app_live.bad else f"{app_live.bad} went wrong", flush=True)
    return 1 if app_live.bad else 0


if __name__ == "__main__":
    a_ = sys.argv[1:]
    if a_[:1] == ["--terminal"]:
        sys.exit(terminal(*a_[1:]))
    if a_[:1] == ["--inside"]:
        sys.exit(inside(Path(a_[1])))
    to = Path(a_[0] if a_ else tempfile.gettempdir() + "/terp-agents").resolve()
    to.mkdir(parents=True, exist_ok=True)
    sys.exit(subprocess.run(["bash", str(HERE.parent / "desks" / "x11.sh"), "openbox", "--", sys.executable, str(Path(__file__).resolve()), "--inside", str(to)], timeout=300).returncode)
