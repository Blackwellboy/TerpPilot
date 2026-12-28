"""Programs of the system, and the commands the user said yes to. No shell sees a word from a screen or a model, except in run(), and there the user saw all of it."""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import threading
import time
import unicodedata
from pathlib import Path
from typing import Callable

from ..core import Failed, Halt, Trouble, Unsure

ENGLISH = {"LC_ALL": "C.UTF-8", "LANGUAGE": ""}         # what is read by us comes in English, and with a point in its numbers


def tool(*args: str, wait: float = 5, feed: str | None = None) -> str:
    """One of the system's own small programs. Gives what it printed, or raises Trouble."""
    try:
        p = subprocess.run(args, capture_output=True, timeout=wait, env={**os.environ, **ENGLISH}, **({"input": feed.encode()} if feed is not None else {"stdin": subprocess.DEVNULL}))
    except FileNotFoundError:
        raise Trouble(f"the program {args[0]} is not installed") from None
    except subprocess.TimeoutExpired:
        raise Trouble(f"{args[0]} did not answer") from None
    except OSError as e:
        raise Trouble(f"{args[0]} could not be started ({e.strerror})") from None
    if p.returncode:
        raise Trouble(f"{args[0]} could not do that")
    return p.stdout.decode(errors="replace")


def there(*names: str) -> str:
    """The first of these programs that is installed, or ""."""
    return next((n for n in names if shutil.which(n)), "")


def spawn(*args: str) -> subprocess.Popen:
    """Starts something that goes on without us."""
    try:
        p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as e:
        raise Trouble(f"{args[0]} could not be started ({e.strerror})") from None
    threading.Thread(target=p.wait, daemon=True).start()        # so that it does not stay behind as a zombie
    return p


ROOT = re.compile(r"(?:^|[\s;&|(`/\\'\"$={])(?:sudo|sudoedit|pkexec|doas|run0|su)(?=$|[\s;&|)`'\"\\}])", re.I)


class Commands:
    """Runs one command line after the user agreed to it: in a group of its own, without a terminal, with an end."""
    def __init__(self, stopped: Callable[[], bool] = lambda: False):
        self.stopped, self._groups, self._ended, self._lock = stopped, set(), set(), threading.Lock()

    @staticmethod
    def check(command: str) -> str:
        """The command as it will run, or Trouble if it is one that is not run at all. For the gate, before it asks."""
        c = command.strip()
        if not c:
            raise Trouble("there is no command")
        if ROOT.search(c):
            raise Trouble("I don't run commands as the administrator")
        if len(c) > 3000:           # the question shows it whole. What cannot be shown is not run
            raise Trouble("that command is too long to show. Make it shorter")
        if any(ch not in "\n\t" and unicodedata.category(ch) in ("Cc", "Cf", "Zl", "Zp", "Cs", "Co", "Cn") for ch in c):
            raise Trouble("that command has characters in it that nobody can see")
        return c

    def run(self, command: str, cwd: str | Path | None = None, limit: float = 180) -> str:
        from ..gate import refuse
        c = self.check(command)
        if why := refuse(c):                                    # once more right before it runs, whoever asked for it
            raise Trouble(f"I don't run that, because {why}")
        at = Path(cwd).expanduser() if cwd else Path.home()
        if not at.is_dir():
            raise Trouble("the folder for that command is not there")
        env = {k: v for k, v in os.environ.items() if not k.startswith("TERPPILOT_") and k not in ("VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH")}
        env.update(PAGER="cat", GIT_PAGER="cat", SYSTEMD_PAGER="", GIT_TERMINAL_PROMPT="0", TERM="dumb", DEBIAN_FRONTEND="noninteractive")
        shell = shutil.which("bash")
        try:
            p = subprocess.Popen([shell, "--noprofile", "--norc", "-c", c] if shell else ["/bin/sh", "-c", c], cwd=at, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as e:
            raise Trouble(f"the command could not be started ({e.strerror})") from None
        got, seen, late = bytearray(), threading.Event(), time.monotonic() + limit
        tail = bytearray()

        def read():
            while d := os.read(p.stdout.fileno(), 65536):        # what comes after the limit is thrown away, so that the command does not wait for a reader
                room = 200_000 - len(got)
                got.extend(d[:max(0, room)])
                tail.extend(d[max(0, room):])
                del tail[:-100_000]
            seen.set()
            p.stdout.close()
        threading.Thread(target=read, daemon=True).start()
        with self._lock:
            self._groups.add(p.pid)
        try:
            while p.poll() is None:
                if self.stopped() or p.pid in self._ended:
                    self._end(p)
                    raise Halt()
                if time.monotonic() > late:
                    self._end(p)
                    raise Unsure(f"the command was still running after {int(limit)} seconds, so I ended it")
                seen.wait(.01) if not seen.is_set() else time.sleep(.01)
            if p.pid in self._ended:
                raise Halt()
        finally:
            with self._lock:
                self._groups.discard(p.pid)
                self._ended.discard(p.pid)
        seen.wait(.2)               # something it left running may keep the pipe open
        text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\r(?=\n)", "", (bytes(got) + bytes(tail)).decode(errors="replace")).strip()
        if p.returncode:            # what was to come after it may need what it did not do
            by = next((s.name for s in signal.Signals if s == -p.returncode), f"signal {-p.returncode}")        # not all of them have a name
            why = f"the command ended with error {p.returncode}" if p.returncode > 0 else f"the command was ended from outside ({by})"
            raise Failed(why, text[:400] + " … " + text[-1000:] if len(text) > 1500 else text)
        return "The command worked." + (" It printed: " + (text[:2000] + " … " + text[-1400:] if len(text) > 3500 else text) if text else "")

    @staticmethod
    def _end(p: subprocess.Popen) -> None:
        for how, wait in ((signal.SIGTERM, .3), (signal.SIGKILL, 2)):       # KILL also when it ended by itself: what it started may still be there
            try:
                os.killpg(p.pid, how)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                p.wait(wait)
            except subprocess.TimeoutExpired:
                pass

    def close(self) -> None:
        """The program ends: what still runs ends with it, whether it wants to or not."""
        with self._lock:
            groups = list(self._groups)
        self.stop()
        if groups:
            time.sleep(.2)
        for g in groups:
            try:
                os.killpg(g, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass

    def stop(self) -> None:
        """From any thread. run() then raises Halt."""
        with self._lock:
            groups = list(self._groups)
            self._ended.update(groups)
        for g in groups:
            try:
                os.killpg(g, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
