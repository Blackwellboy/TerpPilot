"""A program that runs beside us and is talked to line by line: Claude Code and Codex.

It starts in an empty private folder, in a process group of its own, and ends when TerpPilot ends, whatever way that happens.
"""
from __future__ import annotations

import ctypes
import io
import json
import os
import queue
import re
import select
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as Late
from pathlib import Path
from typing import Callable

from .. import core

NUDGE: dict = {}                        # a line that says nothing. It only wakes up whoever waits for one
LONGEST = 1 << 25                       # bytes in one line


class Gone(Exception):
    """The program has ended. The text is what it said last, and not for the user."""


class Refused(core.Down):
    """The model turned the request down. The same request is not tried again some other way."""


def folders() -> list[str]:
    """Where such programs live. An app that was started from the desktop's menu often has a bare PATH."""
    home = Path.home()
    out = [str(home / p) for p in (".local/bin", ".claude/local", ".npm-global/bin", ".bun/bin", ".volta/bin", ".local/share/pnpm", "bin")]
    out += ["/usr/local/bin", "/usr/bin", "/bin", "/snap/bin", "/home" "/linuxbrew/.linuxbrew/bin"]
    node = sorted((home / ".nvm/versions/node").glob("v*/bin"), key=lambda p: [int(n) if n.isdigit() else 0 for n in p.parent.name[1:].split(".")], reverse=True)
    return out + [str(p) for p in node]


def find(name: str) -> str | None:
    """Where a command line program is installed, if it is."""
    return shutil.which(name) or shutil.which(name, path=os.pathsep.join(folders()))


def around(drop: Callable[[str], bool], add: dict[str, str] | None = None, exe: str = "") -> dict[str, str]:
    """The environment for such a program, without the names that `drop` says yes to."""
    env = {k: v for k, v in os.environ.items() if not drop(k)}
    path = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    env["PATH"] = os.pathsep.join(dict.fromkeys(([os.path.dirname(exe)] if exe else []) + path + folders()))        # a script of npm's needs its node
    return env | (add or {})


def nowhere() -> Path:
    """An empty folder that nobody else can look into. These programs read what lies around where they start."""
    at = core.runtime() / "nowhere"
    at.mkdir(mode=0o700, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="nowhere-", dir=at.parent)) if any(at.iterdir()) else at


# The kernel ends a child when the THREAD that started it ends, not only the program. So all of them are started by one thread that stays.
_starter = ThreadPoolExecutor(1, "terp-starter")


def _leash() -> None:
    ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM)          # PR_SET_PDEATHSIG


def start(args: list[str], env: dict[str, str], cwd: str | Path | None = None, **more) -> subprocess.Popen:
    """Starts it on a leash. Raises OSError if it cannot be started."""
    tie = shutil.which("setpriv", path="/usr/bin:/bin:/usr/sbin:/sbin")         # from util-linux. Without it Python does the same in the child, which is a little less safe with threads
    if tie and not os.access(args[0], os.X_OK):
        raise FileNotFoundError(args[0])
    full = [tie, "--pdeathsig", "TERM", "--", *args] if tie else args
    opts = dict(env=env, cwd=str(cwd or nowhere()), start_new_session=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) | more
    if not tie:
        opts["preexec_fn"] = _leash
    try:
        return _starter.submit(lambda: subprocess.Popen(full, **opts)).result(20)
    except (RuntimeError, Late) as e:               # Python itself is ending
        raise OSError(str(e)) from None


def end(p: subprocess.Popen, how: int = signal.SIGTERM) -> None:
    """The program and everything it started."""
    try:
        os.killpg(p.pid, how)
    except (ProcessLookupError, PermissionError):
        pass


def once(args: list[str], env: dict[str, str], seconds: float, said: str = "") -> tuple[int, str] | None:
    """Runs it to its end: its exit code and what it wrote. None if it could not start or took too long."""
    try:
        p = start(args, env, stderr=subprocess.STDOUT)
    except OSError:
        return None
    try:
        out, _ = p.communicate(said.encode(), timeout=seconds)
        return p.returncode, out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        end(p, signal.SIGKILL)
        try:
            p.communicate(timeout=2)
        except (subprocess.TimeoutExpired, ValueError):
            pass
        return None


class Program:
    def __init__(self, args: list[str], env: dict[str, str]):
        self.p = start(args, env, bufsize=0)
        os.set_blocking(self.p.stdin.fileno(), False)
        self.lines: queue.SimpleQueue[dict | None] = queue.SimpleQueue()
        self.door, self.err, self.over = threading.Lock(), bytearray(), False
        read = threading.Thread(target=self._read, daemon=True, name="terp-brain-out")
        read.start()
        threading.Thread(target=self._errors, daemon=True, name="terp-brain-err").start()
        threading.Thread(target=self._wait, args=(read,), daemon=True, name="terp-brain-end").start()

    def _read(self) -> None:
        out = io.BufferedReader(self.p.stdout, 1 << 16)
        try:
            while line := out.readline(LONGEST):
                try:
                    o = json.loads(line)
                except ValueError:
                    o = None
                if isinstance(o, dict):
                    self.lines.put(o)
                else:
                    self.note(line)                         # a warning in between, or its last words
        except (OSError, ValueError):
            pass

    def _errors(self) -> None:
        try:
            while d := self.p.stderr.read(4096):
                self.note(d)
        except (OSError, ValueError):
            pass

    def _wait(self, read: threading.Thread) -> None:
        self.p.wait()
        end(self.p, signal.SIGKILL)                         # helpers it left behind, which may still hold the pipe
        read.join(1)
        self.over = True
        self.lines.put(None)

    def note(self, d: bytes) -> None:
        self.err += d
        del self.err[:-20_000]

    @property
    def said(self) -> str:
        """What it wrote that was no message: for finding out why it stopped."""
        return self.err.decode("utf-8", "replace")

    @property
    def running(self) -> bool:
        return not self.over and self.p.poll() is None

    def send(self, o: dict, off: Callable[[], bool] = lambda: False, seconds: float = 20) -> None:
        """Never waits for long: a program that does not read is ended. off: is this not wanted any more?"""
        data, until = memoryview(json.dumps(o, ensure_ascii=False).encode("utf-8", "replace") + b"\n"), time.monotonic() + seconds
        with self.door:
            try:
                fd = self.p.stdin.fileno()
                ready = select.poll()
                ready.register(fd, select.POLLOUT)
                while data:
                    if off() or time.monotonic() > until:
                        self.kill()                         # half a line was sent, so nothing can follow it
                        raise core.Halt() if off() else Gone("it does not listen")
                    if ready.poll(50):
                        try:
                            data = data[os.write(fd, data[:1 << 16]):]
                        except BlockingIOError:
                            pass
            except (OSError, ValueError):
                raise Gone(self.said) from None

    def next(self, seconds: float) -> dict | None:
        """The next message, or None if none came in time. Raises Gone at its end."""
        try:
            o = self.lines.get(timeout=max(.001, seconds))
        except queue.Empty:
            return None
        if o is None:
            self.lines.put(None)
            raise Gone(self.said)
        return o

    def wake(self) -> None:
        self.lines.put(NUDGE)

    def kill(self) -> None:
        if self.p.returncode is None:
            end(self.p)
            late = threading.Timer(1.5, lambda: self.p.returncode is None and end(self.p, signal.SIGKILL))
            late.daemon = True
            late.start()
        self.over = True
        self.lines.put(None)


def kind_of(picture: bytes) -> str:
    """PNG, unless it says otherwise."""
    return "image/jpeg" if picture[:3] == b"\xff\xd8\xff" else "image/webp" if picture[:4] == b"RIFF" and picture[8:12] == b"WEBP" else "image/png"


def launch_problem(why: str, name: str) -> core.Down | None:
    """The error may contain a path, login URL or token. Only use it to identify the problem."""
    if re.search(r"\bnode\b.{0,12}(?:no such file|not found|command not found|permission denied)", why, re.I):
        return core.Down(f"{name} couldn't start Node.js. Check that node runs from the same installation, then run terppilot doctor.")
    return None


def limit(why: str, name: str) -> core.Down:
    # Only a recognizable reset time may leave the provider's message.
    clock = re.search(r"\bresets (1[0-2]|[1-9])(:[0-5][0-9])?(am|pm)\b", why, re.I)
    if clock:
        return core.Down(f"You've hit your limit · resets {clock[1]}{clock[2] or ''}{clock[3].lower()}.")
    return core.Down(f"You've hit your usage limit for {name}. Try later or choose another brain in Settings.")
