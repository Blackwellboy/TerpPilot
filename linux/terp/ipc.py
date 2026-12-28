"""How `terppilot talk` and the like reach the program that runs: a socket in the user's own runtime folder, one JSON object on each line.

Only the same user gets in: the folder is 0700, the socket 0600, and the kernel says who is calling. A yes has rules of its own, see `by_hand`."""
from __future__ import annotations

import fcntl
import json
import os
import re
import select
import socket
import stat
import struct
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

from . import core

MOST = 256 * 1024                       # the longest line that is read
ANSWER = 12 * 1024 * 1024               # the longest answer: a picture may be in it
GUESTS = 32                             # connections at once


class NotRunning(Exception):
    """TerpPilot does not run, or does not answer."""


class Taken(Exception):
    """It runs already."""


def path() -> Path:
    return core.runtime() / "terppilot.sock"


# ---- who is calling ----

@dataclass
class Peer:
    pid: int = 0
    uid: int = -1

    def by_hand(self) -> bool:
        """Did somebody type this in a terminal? A yes needs that. It keeps out key bindings, scripts and the commands that a coding agent runs, also in a terminal
        that tmux, screen or `script` makes for them. It is no wall against a hostile program of the same user: that one can press the keys itself."""
        return by_hand(self.pid)


AGENTS = re.compile(r"claude|codex|gemini|agy|aider|goose|opencode|cursor-agent|copilot|qwen|crush|amp|"
                    r"hermes(?:[ _-]agent|_cli(?:\.main)?)?|t3[ _-]?code(?:[-_](?:alpha|nightly)| \((?:alpha|nightly)\))?", re.I)


def _stat(pid: int) -> list[str]:
    """What /proc says about a process: state, parent, group, session, terminal, the group in front there."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(errors="replace").rpartition(")")[2].split()
    except OSError:
        return []


def _args(pid: int) -> list[str]:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
    except OSError:
        return []


# linux/terppilot replaces its shell with this Python invocation. Keep the caller above it.
_LAUNCH = ["-I", "-c", 'import sys, runpy; sys.path.insert(0, sys.argv.pop(1)); runpy.run_module("terp", run_name="__main__", alter_sys=True)',
           str(Path(__file__).resolve().parents[1])]


def launcher(args: list[str]) -> bool:
    return args[1:5] == _LAUNCH


def agent(args: list[str]) -> bool:
    """Is that the command line of a coding agent, or of an MCP server?"""
    if launcher(args):
        return args[5:6] == ["mcp"]
    return any(AGENTS.fullmatch(re.sub(r"\.(js|mjs|py|exe)$", "", os.path.basename(a))) for a in args[:3]) or "mcp" in args[1:5]


SHELLS = {"sh", "bash", "zsh", "dash", "ash", "ksh", "mksh", "fish", "csh", "tcsh", "yash", "elvish", "nu", "xonsh"}
# Where people type. What is on no list is no terminal: better a user who has to click than an agent that says yes.
TERMINALS = re.compile(r"(?:gnome|xfce4|mate|deepin|elementary|cosmic)-term(?:inal)?(?:-server)?|io\.elementary\.terminal|ptyxis(?:-agent)?|kgx|gnome-console|konsole|yakuake|xterm|u?xterm|kitty|alacritty|foot(?:client)?|wezterm(?:-gui)?|ghostty|terminator|tilix|guake|tilda|lxterminal|"
                       r"qterminal|terminology|cool-retro-term|sakura|roxterm|u?rxvtd?|st|warp(?:-terminal)?|rio|contour|login|sshd(?:-session|-auth)?", re.I)


def _named(args: list[str]) -> list[str]:
    """What the program may be called: its own name, or that of the script a Python or Perl runs."""
    names = [os.path.basename(a.split(" ")[0].rstrip(":")).lstrip("-") for a in args[:2]]
    return names if names and re.fullmatch(r"(?:python|perl)[\d.]*", names[0]) else names[:1]


def _typed_into(args: list[str]) -> bool:
    """A shell that waits for what somebody types, and not one that was given a command or a script."""
    if not _named(args) or _named(args)[0] not in SHELLS:
        return False
    rest = [a for i, a in enumerate(args[1:], 1) if a and args[i - 1] not in ("--rcfile", "--init-file")]
    return all(a.startswith("-") and (a.startswith("--") and not a.startswith("--command") and not a.startswith("--init-command") or not a.startswith("--") and not set("cC") & set(a)) for a in rest)


def typed(above: list[list[str]]) -> bool:
    """`above`: the command lines of all that stands above a program, the nearest first. Shells that somebody types into, then a terminal, and no agent anywhere."""
    n = next((n for n, a in enumerate(above) if not _typed_into(a)), len(above))
    return 0 < n < len(above) and any(TERMINALS.fullmatch(x) for x in _named(above[n])) and not any(agent(a) for a in above)


def by_hand(pid: int) -> bool:
    s = _stat(pid)
    if len(s) < 6 or s[4] == "0" or s[2] != s[5]:                       # no terminal, or not the program in front in it
        return False
    try:
        if not stat.S_ISCHR(os.stat(f"/proc/{pid}/fd/0").st_mode) or not re.match(r"/dev/(pts/|tty)", os.readlink(f"/proc/{pid}/fd/0")):
            return False
    except OSError:
        return False
    above: list[list[str]] = []
    for _ in range(40):
        up = _stat(pid)
        pid = int(up[1]) if len(up) > 1 else 0
        if pid <= 1:
            return typed(above)
        above.append(_args(pid))
    return False


# ---- the side that runs ----

@dataclass
class Subscription:
    """A read-only reply that owns the rest of this connection."""
    serve: Callable[[Callable[[dict], bool], Callable[[], bool]], None]


class Server:
    """`handle(message, peer, tell)` gives the answer. It runs on a thread for each caller, so it may wait. `tell(dict)` sends something before the answer and gives
    False once the caller is gone."""

    def __init__(self, handle: Callable[[dict, Peer, Callable[[dict], bool]], dict | Subscription], at: Path | None = None):
        self.handle, self.at = handle, at or path()
        self.at.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        where = os.lstat(self.at.parent)
        if where.st_uid != os.getuid() or stat.S_IMODE(where.st_mode) & 0o022:
            raise OSError(f"{self.at.parent} is open to others, so it is no place for a socket")
        self.lock = os.open(self.at.with_suffix(".lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # gone with the process, however that ends
        except OSError:
            os.close(self.lock)
            raise Taken("TerpPilot runs already") from None
        self.at.unlink(missing_ok=True)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        self.sock.bind(str(self.at))    # the folder is not writable for others, and _listen asks who calls. No umask here: it would hold for the folders other threads make now
        os.chmod(self.at, 0o600)
        self.sock.listen(16)
        self.room, self.open = threading.Semaphore(GUESTS), True
        threading.Thread(target=self._listen, name="ipc", daemon=True).start()

    def _listen(self) -> None:
        while self.open:
            try:
                c, _ = self.sock.accept()
            except OSError:
                if not self.open:
                    return
                time.sleep(.1)
                continue
            if not self.room.acquire(blocking=False):
                c.close()
                continue
            threading.Thread(target=self._guest, args=(c,), name="ipc-guest", daemon=True).start()

    def _guest(self, c: socket.socket) -> None:
        try:
            pid, uid, _ = struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != os.getuid():
                return
            peer, busy = Peer(pid, uid), threading.Lock()

            def connected() -> bool:
                return not select.select([c], [], [], 0)[0] and self.open

            def tell(m: dict, *, stream: bool = False) -> bool:
                try:
                    with busy:
                        data = json.dumps(m, ensure_ascii=False, default=str).encode() + b"\n"
                        # Admission, status formatting and even encoding can
                        # outlast a subscription. Check at the write boundary.
                        if stream and not connected():
                            return False
                        c.sendall(data)
                    return True
                except OSError:
                    return False
            for line in lines(c, 600):
                try:
                    m = json.loads(line)
                    if not isinstance(m, dict) or not isinstance(m.get("cmd"), str):
                        raise ValueError
                except (ValueError, RecursionError):
                    tell(dict(ok=False, error="That is no command I know."))
                    continue
                try:
                    answer = self.handle(m, peer, tell)
                except Exception as e:                      # one bad call never ends the program
                    answer = dict(ok=False, error=f"Something went wrong inside TerpPilot ({type(e).__name__}).")
                if isinstance(answer, Subscription) or m["cmd"] == "subscribe":
                    # Even a refused subscription ends input. A later line
                    # on this read-only connection cannot become a command.
                    c.settimeout(2)

                    def send(reply: dict) -> bool:
                        return tell(reply, stream=True)

                    if isinstance(answer, Subscription):
                        answer.serve(send, connected)
                    else:
                        send(answer)
                    return
                if not tell(answer):
                    return
        except (OSError, ValueError):
            pass
        finally:
            c.close()
            self.room.release()

    def close(self) -> None:
        if not self.open:
            return
        self.open = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
        self.at.unlink(missing_ok=True)
        os.close(self.lock)


def lines(c: socket.socket, timeout: float | None, most: int = MOST) -> Iterator[bytes]:
    c.settimeout(timeout)
    kept = b""
    while True:
        at = kept.find(b"\n")
        if at >= 0:
            line, kept = kept[:at], kept[at + 1:]
            if line.strip():
                yield line
            continue
        if len(kept) > most:
            raise ValueError("too long")
        more = c.recv(65536)
        if not more:
            return
        kept += more


# ---- the side that calls ----

@dataclass
class Line:
    """An open line to the program that runs."""
    at: Path = field(default_factory=path)

    def __post_init__(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        self.sock.settimeout(3)
        try:
            self.sock.connect(str(self.at))
        except OSError:
            self.sock.close()
            raise NotRunning("TerpPilot is not running.") from None

    def ask(self, message: dict, on: Callable[[dict], None] | None = None, timeout: float | None = 5) -> dict:
        """Sends one message and gives the answer to it. `on` gets what comes before that."""
        try:
            self.sock.settimeout(5)
            self.sock.sendall(json.dumps(message, ensure_ascii=False).encode() + b"\n")
            for line in lines(self.sock, timeout, ANSWER):
                m = json.loads(line)
                if "ok" in m and "event" not in m:
                    return m
                if on:
                    on(m)
        except (OSError, ValueError):
            pass
        raise NotRunning("TerpPilot did not answer.")

    def close(self) -> None:
        try:
            self.sock.shutdown(socket.SHUT_RDWR)                    # wakes whoever waits for an answer on it
        except OSError:
            pass
        self.sock.close()

    def __enter__(self) -> "Line":
        return self

    def __exit__(self, *_) -> None:
        self.close()


def call(message: dict, on: Callable[[dict], None] | None = None, timeout: float | None = 5) -> dict:
    with Line() as l:
        return l.ask(message, on, timeout)


def running() -> bool:
    try:
        return call(dict(cmd="ping"), timeout=2).get("ok", False)
    except NotRunning:
        return False
