"""OMP adapter (Oh My Pi): the sessions of the terminal agent `omp`.

- open sessions: a card that TerpPilot's extension (bridges/omp.ts) keeps in <agent folder>/terppilot. It counts only
  while that very process runs: number, program and start time.
- write: a message in the same folder, which the extension gives to OMP's own sendUserMessage. Nothing is typed into
  a terminal, so what he has half written there stays his.
- read, closed sessions: <agent folder>/sessions/<project>/<time>_<id>.jsonl, a tree of entries.
- a session that was open before the extension was there: `omp session lease` says so. Readable, not reachable.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import uuid
from typing import List, Optional

import psutil

from .. import mailbox, procs
from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, NotOpen, ThreadList, frame_text, parse_frame,
                    receipt_for, rest_state, strip_frame)

EXE = "omp.exe"
_SLEEPS = 14 * 86400        # closed sessions older than this are not listed
_TAIL = 1_500_000
_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SETUP = "that session is open, but not connected yet. Close it and open it again"
MISSING = "it is not connected yet. Run: python src/terppilot.py connect omp"


def agent_dir() -> str:
    return os.environ.get("PI_CODING_AGENT_DIR") or os.path.join(os.path.expanduser("~"), os.environ.get("PI_CONFIG_DIR") or ".omp", "agent")


def program() -> Optional[str]:
    own = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Tern", "omp", "bin", EXE)      # Tern brings it along
    return shutil.which("omp") or (own if os.path.isfile(own) else None)


def _alive(pid, began) -> bool:
    """Is this still the process that wrote the card? Windows gives a number out again."""
    try:
        return procs.is_running(pid, EXE) and abs(psutil.Process(pid).create_time() * 1000 - began) < 5000
    except (psutil.Error, TypeError, ValueError, OverflowError):
        return False


def _entries(path: str, most: int, since: Optional[int] = None) -> History:
    """The last part of the file, or all that was added to it after it had this size."""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        start = since if since is not None and since <= size else max(0, size - most)
        f.seek(start)
        lines = f.read().decode("utf-8", "replace").split("\n")
    out = []
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue                                # the first one can be cut, and the last one half written
        if isinstance(d, dict):
            out.append(d)
    return History(out, clipped=start > 0)


def _branch(entries: List[dict]) -> List[dict]:
    """He can go back and take another way. Only the way that leads to the newest entry is this conversation."""
    by_id = {e["id"]: e for e in entries if e.get("id") and e.get("type") != "session"}
    at, out = next((e for e in reversed(entries) if e.get("id") in by_id), None), []
    while at:
        out.append(at)
        by_id.pop(at["id"])
        at = by_id.get(at.get("parentId"))
    return out[::-1]


def _text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    return "\n".join(b.get("text") or "" for b in content or [] if isinstance(b, dict) and b.get("type") == "text").strip()


class OmpAdapter(Adapter):
    name = "omp"
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self):
        self._heads: dict = {}          # session file -> (mtime, title, cwd)
        self._held = 0.0, frozenset(), frozenset()

    @property
    def _folder(self) -> str:
        return os.path.join(agent_dir(), "terppilot")

    def connected(self) -> bool:
        return os.path.isfile(os.path.join(agent_dir(), "extensions", "terppilot.ts"))

    def available(self) -> bool:
        return os.path.isdir(os.path.join(agent_dir(), "sessions")) or bool(program())

    def doctor(self) -> dict:
        rows = self.list(limit=1000)
        return {"app": "omp", "program": program() or "(none)", "connected": self.connected(), "running": bool(self._cards()),
                "sessions_live": sum(r["status"] not in ("closed", "not connected") for r in rows), "sessions_total": len(rows)}

    # ------------------------------------------------------------------ who there is

    def _cards(self) -> dict:
        out: dict = {}
        try:
            names = os.listdir(self._folder)
        except FileNotFoundError:
            return out
        except OSError as e:
            raise ConnectError("omp: could not list its open sessions") from e
        for name in names:
            m = re.fullmatch(rf"({_ID.pattern})\.(\d+)\.json", name)
            card = m and mailbox.load(os.path.join(self._folder, name))
            if not card or card.get("v") != 1 or card.get("id") != m[1] or card.get("pid") != int(m[2]):
                continue
            if _alive(card["pid"], card.get("began")):
                if m[1] in out:
                    raise ConnectError("omp: the same session is open twice")
                out[m[1]] = card
            else:                                   # it crashed or was ended: nobody else tidies up after it
                try:
                    os.remove(os.path.join(self._folder, name))
                except OSError:
                    pass
        return out

    def _files(self) -> dict:
        """id -> (file, when it was last written), of the last two weeks."""
        out, now = {}, time.time()
        try:
            folders = [d.path for d in os.scandir(os.path.join(agent_dir(), "sessions")) if d.is_dir()]
        except FileNotFoundError:
            return out
        except OSError as e:
            raise ConnectError("omp: could not list its sessions") from e
        for folder in folders:
            try:
                for f in os.scandir(folder):
                    m = f.name.endswith(".jsonl") and _ID.search(f.name)
                    if m and now - (at := f.stat().st_mtime) < _SLEEPS and at > out.get(m[0], ("", 0))[1]:
                        out[m[0]] = f.path, at
            except OSError:
                continue
        return out

    @staticmethod
    def titled(path: str) -> str:
        return OmpAdapter()._head(path, 0)[0]

    def _head(self, path: str, at: float) -> tuple:
        old = self._heads.get(path)
        if old and old[0] == at:
            return old[1:]
        title = cwd = ""
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for _ in range(3):
                    d = json.loads(f.readline(100_000) or "{}")
                    title, cwd = d.get("title") or title, d.get("cwd") or cwd
        except (OSError, ValueError, AttributeError):
            pass
        self._heads[path] = at, " ".join(str(title).split()), str(cwd)
        return self._heads[path][1:]

    def _open_elsewhere(self, ids: List[str], cards: dict) -> frozenset:
        """Those that a running omp has without telling us, because it began before it was connected."""
        rest = procs.pids(EXE) - {c["pid"] for c in cards.values()}
        if not ids or not rest or not program():
            return frozenset()
        at, asked, held = self._held
        if time.time() - at < 15 and asked >= set(ids):
            return held
        try:
            p = subprocess.run([program(), "session", "lease", "--json", "--", *ids], capture_output=True, text=True, encoding="utf-8",
                               stdin=subprocess.DEVNULL, timeout=4, creationflags=_HIDE)
            got = json.loads(p.stdout)
            held = frozenset(got["held"]) | frozenset(got["unknown"])
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            held = frozenset()                      # an older omp cannot say. Sending to a closed one is refused anyway
        self._held = time.time(), frozenset(ids), held
        return held

    @staticmethod
    def _live(card: dict, at: float) -> dict:
        cwd, state = str(card.get("cwd") or ""), card.get("state")
        changed = (card.get("changed") or 0) / 1000
        return {"app": "omp", "id": card["id"], "title": " ".join(str(card.get("title") or "").split()) or os.path.basename(cwd.rstrip("\\/")) or "(unnamed)",
                "status": state or "?", "state": {"working": WORKING, "waiting": NEEDS_YOU}.get(state) or (rest_state(changed) if at else IDLE),
                "updated": max(at, changed), "steps": 0, "extra": cwd, "_binding": [card["pid"], card["began"]], "_pid": card["pid"],
                "_file": card.get("file") or ""}

    def list(self, limit: int = 20) -> List[dict]:
        cards, files = self._cards(), self._files()
        rows = [self._live(c, files.get(i, ("", 0))[1]) for i, c in cards.items()]
        shut = []
        for i, (path, at) in files.items():
            title, cwd = ("", "") if i in cards else self._head(path, at)
            if title:                               # one without a title was never talked in, or a program ran it
                shut.append({"app": "omp", "id": i, "title": title, "status": "closed", "state": rest_state(at), "updated": at, "steps": 0,
                             "extra": cwd, "_binding": None, "_pid": 0, "_file": path})
        held = self._open_elsewhere([r["id"] for r in shut], cards)
        for r in shut:
            if r["id"] in held:
                r["status"] = "not connected"
        return ThreadList(sorted(rows + shut, key=lambda r: -r["updated"]), limit)

    def _card(self, conv: dict) -> dict:
        card = conv.get("_pid") and mailbox.load(os.path.join(self._folder, f"{conv['id']}.{conv['_pid']}.json"))
        if not card or card.get("id") != conv["id"] or not _alive(card.get("pid"), card.get("began")):
            raise NotOpen("omp: that session is closed. Open it in OMP once, then it can be reached")
        if [card["pid"], card["began"]] != conv.get("_binding"):
            raise ConnectError("omp: that session changed before I could send the message")
        return card

    # ------------------------------------------------------------------ read

    def _path(self, conv: dict) -> str:
        if conv.get("_file") and os.path.isfile(conv["_file"]):
            return conv["_file"]
        return self._files().get(conv["id"], ("", 0))[0]

    def read(self, conv: dict, last: int = 20, full: bool = False, since: Optional[int] = None) -> List[dict]:
        path, out = self._path(conv), []
        if not path:                                # nothing is written down before the first answer
            return History([], clipped=False)
        try:
            entries = _entries(path, _TAIL, since)
        except OSError as e:
            raise ConnectError(f"omp: could not read that session ({e.__class__.__name__})") from e
        for e in _branch(entries):
            m = e.get("message") if e.get("type") == "message" else None
            if not isinstance(m, dict):
                continue
            text, at, role = _text(m.get("content")), e.get("timestamp") or "", m.get("role")
            if role == "user" and text:
                who = parse_frame(text)
                out.append({"role": "inbox" if who else "user", "text": strip_frame(text), "at": at, "sender": who})
            elif role == "assistant":
                if text:
                    out.append({"role": "agent", "text": text if full or len(text) <= 1500 else text[:1500] + " …", "at": at, "sender": None})
                tools = [str(b.get("name")) for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "toolCall"]
                if tools:
                    out.append({"role": "tools", "text": f"({', '.join(tools)})", "at": at, "sender": None})
                if m.get("stopReason") == "error":
                    out.append({"role": "event", "text": "It stopped with an error: " + str(m.get("errorMessage") or "it does not say which")[:300], "at": at, "sender": None})
        return History(out[-last:], clipped=entries.clipped or len(out) > last)

    def _size(self, conv: dict) -> int:
        try:
            return os.path.getsize(self._path(conv))
        except OSError:
            return 0

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """Only in what was written since, and in all of that: the same question asked a moment ago has an answer of its own."""
        return super()._mine(conv, receipt, self.read(conv, last=1_000_000, full=True, since=receipt.get("size")) if msgs is None else msgs)

    def marker(self, conv: dict):
        try:
            state = self._card(conv).get("state")
        except NotOpen:
            state = "closed"
        return state, self._size(conv)

    def busy(self, conv: dict) -> bool:
        return bool(conv.get("_pid")) and self._card(conv).get("state") != "idle"

    def answer(self, conv: dict, receipt: dict) -> dict:
        """Up to the next message: what it writes after that one is no answer to this one."""
        busy = self.busy(conv)                      # asked first: then what is read below cannot be older than that
        pos, msgs = self._mine(conv, receipt)
        return self.reply(msgs, pos, busy, "omp")

    @staticmethod
    def reply(msgs: List[dict], pos: int, busy: bool, app: str) -> dict:
        if pos < 0:
            return {"seen": False, "done": False, "text": ""}
        end = next((i for i in range(pos + 1, len(msgs)) if msgs[i]["role"] in ("user", "inbox")), len(msgs))
        said = [m for m in msgs[pos + 1:end] if m["role"] in ("agent", "event")]
        done = not busy or end < len(msgs) and bool(said)
        if done and said and said[-1]["role"] == "event":           # also behind half an answer
            raise ConnectError(f"{app}: " + said[-1]["text"])
        return {"seen": True, "done": done, "text": next((m["text"] for m in reversed(said) if m["role"] == "agent"), "")}

    # ------------------------------------------------------------------ write

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, title: str = "", cancelled=None) -> dict:
        if conv.get("status") == "not connected":
            raise ConnectError("omp: " + (SETUP if self.connected() else MISSING))
        card = self._card(conv)
        receipt = receipt_for(text, size=self._size(conv))
        mailbox.hand_over(self._folder, f"{conv['id']}.{card['pid']}", dict(id=conv["id"], pid=card["pid"], began=card["began"],
                                                                          text=frame_text(text, sender, note), now=bool(conv.get("_targeted_stop")), title=title), "omp", cancelled=cancelled)
        return receipt

    def _start(self, argv: List[str], folder: str) -> None:
        """In a window of its own, so that he sees it and can go on in it."""
        subprocess.Popen(argv, cwd=folder, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None) -> dict:
        """The words go through the bridge, never onto a command line, where every program could read them."""
        exe = program()
        if not exe:
            raise ConnectError("omp: OMP is not on this PC")
        if not self.connected():
            raise ConnectError("omp: " + MISSING)
        if not cwd or not os.path.isdir(cwd):
            raise ConnectError("omp: which folder should it work in?")
        if cancelled and cancelled():
            raise ConnectError(mailbox.STOPPED)
        ident = str(uuid.uuid4())
        try:
            self._start([exe, "--session-id", ident, *(["--model", model] if model else [])], cwd)
        except OSError as e:
            raise ConnectError(f"omp: it did not start ({e.__class__.__name__})") from e
        end = time.monotonic() + 40
        while not (card := self._cards().get(ident)):
            if cancelled and cancelled():
                raise ConnectError(mailbox.STOPPED)
            if time.monotonic() > end:
                raise ConnectError("omp: it opened, but did not get ready in time. Your message was not sent")
            time.sleep(.2)
        conv = self._live(card, 0)
        receipt = self.send(conv, text, sender, note, title=title or "", cancelled=cancelled)
        return {**conv, "title": title or conv["title"], "state": WORKING, "receipt": receipt}
