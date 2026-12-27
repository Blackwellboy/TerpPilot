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
import ntpath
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
_REPLY_BYTES = 16_000_000  # A single tool result can exceed the ordinary history tail.
_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SETUP = "that session is open, but not connected yet. Close it and open it again"
MISSING = "it is not connected yet. Run: python src/terppilot.py connect omp"
CHANGED = "omp: that session changed before I could send the message"


class _Index(dict):
    """Coverage belongs to this particular read, even during overlapping polls."""
    partial = False


def agent_dir() -> str:
    return os.environ.get("PI_CODING_AGENT_DIR") or os.path.join(os.path.expanduser("~"), os.environ.get("PI_CONFIG_DIR") or ".omp", "agent")


def connection() -> str:
    from ..omp_tools import installed
    path = os.path.join(agent_dir(), "extensions", "terppilot.ts")
    try:
        if not os.path.islink(path):
            with open(path, encoding="utf-8", newline="") as f:
                return installed(f.read(100_000))
    except (OSError, ValueError):
        pass
    return ""


def program() -> Optional[str]:
    own = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Tern", "omp", "bin", EXE)      # Tern brings it along
    return shutil.which("omp") or (own if os.path.isfile(own) else None)


def frame_message(text: str, sender: Optional[str], note: str = "") -> tuple[str, dict]:
    """An opaque per-message reference in the frame, not in the user's words."""
    if not sender:
        return text, {}
    ref = uuid.uuid4().hex
    return frame_text(text, sender, f"{note or 'peer agent message'}; ref={ref}"), {"id": ref}


def _alive(pid, began) -> bool:
    """Is this still the process that wrote the card? Windows gives a number out again."""
    try:
        return procs.is_running(pid, EXE) and abs(psutil.Process(pid).create_time() * 1000 - began) < 5000
    except (psutil.Error, TypeError, ValueError, OverflowError):
        return False


def _entries(path: str, most: int, since: Optional[int] = None) -> History:
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        first = max(0, size - most) if since is None else since
        if first > size:
            return History([], clipped=True)
        # Never clip the start of a receipt: a later identical prompt or a copied ref could take its place.
        if size - first > most:
            raise ConnectError("Too much new history to verify that reply. Check the session before trying again")
        f.seek(max(0, first - 1))
        partial = first and f.read(1) != b"\n"
        data = f.read(size - first)
        if len(data) != size - first:
            raise ConnectError("The session changed while reading its history")
    out, offset = [], first
    for n, line in enumerate(data.split(b"\n")):
        start, offset = offset, offset + len(line) + 1
        if partial and not n:
            continue                                # the read may start in the middle of an entry
        try:
            d = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            continue                                # the last line can be half written
        if isinstance(d, dict):
            d["_offset"] = start
            out.append(d)
    return History(out, clipped=first > 0)


def _branch(entries: List[dict]) -> List[dict]:
    """He can go back and take another way. Only the way that leads to the newest entry is this conversation."""
    by_id = {e["id"]: e for e in entries if isinstance(e.get("id"), str) and e["id"] and e.get("type") != "session"}
    at, out = next((e for e in reversed(entries) if isinstance(e.get("id"), str) and e["id"] in by_id), None), []
    while at:
        out.append(at)
        by_id.pop(at["id"])
        parent = at.get("parentId")
        at = by_id.get(parent) if isinstance(parent, str) else None
    return out[::-1]


def _text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    return "\n".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)).strip()


class OmpAdapter(Adapter):
    name = "omp"
    connection = staticmethod(connection)
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self):
        self._heads: dict = {}          # session file -> (mtime, title, cwd, id)
        self._held = 0.0, frozenset(), frozenset()

    @property
    def _folder(self) -> str:
        return os.path.join(agent_dir(), "terppilot")

    def connected(self) -> bool:
        return bool(self.connection())

    def available(self) -> bool:
        return os.path.isdir(os.path.join(agent_dir(), "sessions")) or bool(program())

    def doctor(self) -> dict:
        rows = self.list(limit=1000)
        return {"app": "omp", "program": program() or "(none)", "connected": self.connected(), "running": bool(self._cards(self.connection())),
                "sessions_live": sum(r["status"] not in ("closed", "not connected") for r in rows), "sessions_total": len(rows)}

    # ------------------------------------------------------------------ who there is

    def _cards(self, link: str) -> _Index:
        out = _Index()
        if not link:
            return out
        try:
            names = os.listdir(self._folder)
        except FileNotFoundError:
            return out
        except OSError as e:
            raise ConnectError("omp: could not list its open sessions") from e
        for name in names:
            m = re.fullmatch(rf"({_ID.pattern})\.(\d+)\.json", name)
            if not m:
                continue
            card = mailbox.load(os.path.join(self._folder, name))
            if (not card or card.get("v") != 1 or card.get("id") != m[1] or card.get("pid") != int(m[2])
                    or type(card.get("pid")) is not int or type(card.get("began")) is not int):
                out.partial = True
                continue
            if _alive(card["pid"], card["began"]):
                if (card.get("connection") != link or not isinstance(card.get("target"), str) or not re.fullmatch("[0-9a-f]{32}", card["target"])
                        or not all(isinstance(card.get(k), str) for k in ("title", "file", "cwd"))
                        or not ntpath.isabs(card["cwd"]) or card.get("state") not in ("working", "idle", "waiting")
                        or type(card.get("changed")) not in (float, int)):
                    out.partial = True
                    continue
                if m[1] in out:
                    raise ConnectError("omp: the same session is open twice")
                out[m[1]] = card
            elif card["pid"] in procs.pids(EXE):
                out.partial = True                   # a process we cannot verify is not evidence of a closed chat
            else:                                   # it crashed or was ended: nobody else tidies up after it
                try:
                    os.remove(os.path.join(self._folder, name))
                except OSError:
                    pass
        return out

    def _files(self) -> _Index:
        """id -> (file, when it was last written), of the last two weeks."""
        out, now = _Index(), time.time()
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
                    if m and now - (at := f.stat().st_mtime) < _SLEEPS:
                        if m[0] in out:
                            out.partial = True
                            out[m[0]] = ("", 0)
                            continue
                        out[m[0]] = f.path, at
            except OSError:
                out.partial = True
        return out

    def _head(self, path: str, at: float) -> Optional[tuple]:
        old = self._heads.get(path)
        if old and old[0] == at:
            return old[1:]
        title = cwd = ident = ""
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for _ in range(3):
                    line = f.readline(100_000)
                    if ident and len(line) == 100_000 and not line.endswith("\n"):
                        break  # No optional title before a large message. Don't parse a cut-off body as a header.
                    d = json.loads(line or "{}")
                    if d.get("type") == "session":
                        ident, cwd = d.get("id"), d.get("cwd")
                    elif d.get("type") == "title":
                        title = d.get("title", "")
                    if ident and title:
                        break
        except (OSError, ValueError, AttributeError):
            return None
        if not isinstance(ident, str) or not _ID.fullmatch(ident) or not isinstance(title, str) or not isinstance(cwd, str):
            return None
        self._heads[path] = at, " ".join(title.split()), cwd, ident
        return self._heads[path][1:]

    def _open_elsewhere(self, ids: List[str], cards: _Index) -> frozenset:
        """Those that a running omp has without telling us, because it began before it was connected."""
        rest = procs.pids(EXE) - {c["pid"] for c in cards.values()}
        if not ids or not rest:
            return frozenset()
        if not program():
            cards.partial = True
            return frozenset()
        at, asked, held = self._held
        if time.time() - at < 15 and asked >= set(ids):
            return held
        try:
            p = subprocess.run([program(), "session", "lease", "--json", "--", *ids], capture_output=True, text=True, encoding="utf-8",
                               stdin=subprocess.DEVNULL, timeout=4, creationflags=_HIDE)
            got = json.loads(p.stdout)
            if p.returncode or not all(isinstance(got[k], list) for k in ("held", "unknown")):
                raise ValueError()
            held = frozenset(got["held"]) | frozenset(got["unknown"])
            if got["unknown"]:
                cards.partial = True
                return held
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            cards.partial = True
            return frozenset()
        self._held = time.time(), frozenset(ids), held
        return held

    @staticmethod
    def _live(card: dict, at: float) -> dict:
        cwd, state = str(card.get("cwd") or ""), card.get("state")
        changed = (card.get("changed") or 0) / 1000
        return {"app": "omp", "id": card["id"], "title": " ".join(str(card.get("title") or "").split()) or os.path.basename(cwd.rstrip("\\/")) or "(unnamed)",
                "status": state or "?", "state": {"working": WORKING, "waiting": NEEDS_YOU}.get(state) or (rest_state(changed) if at else IDLE),
                "updated": max(at, changed), "steps": 0, "extra": cwd, "place": ntpath.basename(cwd.rstrip("\\/")),
                "_connection": card["connection"], "_binding": [card["pid"], card["began"], card["connection"], card["target"]], "_pid": card["pid"],
                "_file": card.get("file") or "", "_stop_source": card["changed"] if state == "working" else None}

    def list(self, limit: int = 20) -> List[dict]:
        link = self.connection()
        if not link:
            return ThreadList([], limit)
        cards, files = self._cards(link), self._files()
        rows = [self._live(c, files.get(i, ("", 0))[1]) for i, c in cards.items()]
        shut = []
        for i, (path, at) in files.items():
            if i in cards or not path:
                continue
            head = self._head(path, at)
            if not head or head[2] != i:
                files.partial = True
                continue
            title, cwd, _ = head
            if title:                               # one without a title was never talked in, or a program ran it
                shut.append({"app": "omp", "id": i, "title": title, "status": "closed", "state": rest_state(at), "updated": at, "steps": 0,
                             "extra": cwd, "place": ntpath.basename(cwd.rstrip("\\/")), "_connection": link, "_binding": None, "_pid": 0, "_file": path})
        held = self._open_elsewhere([r["id"] for r in shut], cards)
        for r in shut:
            if r["id"] in held:
                r["status"] = "not connected"
        if self.connection() != link:
            raise ConnectError("omp: " + MISSING)
        return ThreadList(sorted(rows + shut, key=lambda r: -r["updated"]), limit, partial=cards.partial or files.partial)

    def _card(self, conv: dict) -> dict:
        link = self.connection()
        if not link or link != conv.get("_connection"):
            raise ConnectError("omp: " + MISSING)
        cards = self._cards(link)
        if cards.partial:
            raise ConnectError("omp: I could not verify every open session")
        card = cards.get(conv["id"])
        if not card:
            raise NotOpen("omp: that session is closed. Open it in OMP once, then it can be reached")
        current = self._live(card, 0)
        if any(current[k] != conv.get(k) for k in ("_binding", "_pid", "title", "extra", "_file")):
            raise ConnectError(CHANGED)
        return card

    # ------------------------------------------------------------------ read

    def _path(self, conv: dict) -> str:
        if not conv.get("_connection") or self.connection() != conv["_connection"]:
            raise ConnectError("omp: " + MISSING)
        if conv.get("_pid"):
            self._card(conv)
        path = conv.get("_file") or self._files().get(conv["id"], ("", 0))[0]
        if not path or not os.path.isfile(path):
            return ""
        try:
            head = self._head(path, os.path.getmtime(path))
        except OSError:
            head = None
        if (not head or head[2] != conv["id"] or not conv.get("_pid") and head[0] != conv["title"]
                or ntpath.normcase(ntpath.normpath(head[1])) != ntpath.normcase(ntpath.normpath(conv.get("extra") or ""))):
            raise ConnectError("omp: I could not verify that session's history")
        return path

    def read(self, conv: dict, last: int = 20, full: bool = False, most: int = _TAIL, *,
             positions: bool = False, since: Optional[int] = None) -> List[dict]:
        path, out = self._path(conv), []
        if not path:                                # nothing is written down before the first answer
            return History([], clipped=False)
        try:
            entries = _entries(path, most, since)
        except OSError as e:
            raise ConnectError(f"omp: could not read that session ({e.__class__.__name__})") from e
        for e in _branch(entries):
            m = e.get("message") if e.get("type") == "message" else None
            if not isinstance(m, dict):
                continue
            text, at, role = _text(m.get("content")), e.get("timestamp") or "", m.get("role")
            if role == "user" and text:
                who = parse_frame(text)
                row = {"role": "inbox" if who else "user", "text": strip_frame(text), "at": at, "sender": who}
                if positions:
                    row["_offset"] = e["_offset"]
                    ref = re.match(r"\[From [^\]\r\n]*; ref=([0-9a-f]{32})\]\n", text) if who else None
                    row["client"] = ref[1] if ref else None
                out.append(row)
            elif role == "assistant":
                if text:
                    out.append({"role": "agent", "text": text if full or len(text) <= 1500 else text[:1500] + " …", "at": at, "sender": None})
                blocks = m.get("content")
                tools = [str(b.get("name")) for b in blocks if isinstance(b, dict) and b.get("type") == "toolCall"] if isinstance(blocks, list) else []
                if tools:
                    out.append({"role": "tools", "text": f"({', '.join(tools)})", "at": at, "sender": None})
                if m.get("stopReason") == "error":
                    # Provider diagnostics can contain headers, local paths or the original request.
                    out.append({"role": "event", "text": "It stopped with an error. Check the session for details", "at": at, "sender": None})
        return History(out[-last:], clipped=entries.clipped or len(out) > last)

    def _size(self, conv: dict) -> int:
        try:
            return os.path.getsize(self._path(conv))
        except OSError:
            return 0

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """Match the first new, complete prompt on this branch. A repeated ending is not a receipt."""
        start = receipt.get("size")
        if type(start) is not int or start < 0:
            return -1, []
        if msgs is None:
            msgs = self.read(conv, last=1_000_000, full=True, most=_REPLY_BYTES, positions=True, since=start)
        ref = receipt.get("id")
        found = -1
        for i, row in enumerate(msgs):
            if row["role"] not in ("user", "inbox") or row.get("_offset", -1) < start or row.get("client") != ref:
                continue
            if ref and found >= 0:
                return -1, msgs                     # a copied reference is not unique
            if row["text"].strip() == receipt["text"].strip():
                if not ref:
                    return i, msgs
                found = i
            elif ref:
                return -1, msgs
        return found, msgs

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
        # OMP can retry in the same turn. An error after partial text wins until a new answer replaces it.
        last = next((msgs[i] for i in range(end - 1, pos, -1) if msgs[i]["role"] in ("agent", "event")), None)
        done = not busy or end < len(msgs) and last is not None
        if done and last and last["role"] == "event":
            raise ConnectError(f"{app}: " + last["text"])
        return {"seen": True, "done": done, "text": last["text"] if last and last["role"] == "agent" else ""}

    # ------------------------------------------------------------------ write

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, title: str = "", cancelled=None) -> dict:
        if cancelled and cancelled():
            raise ConnectError(mailbox.STOPPED)
        if conv.get("status") == "not connected":
            raise ConnectError("omp: " + (SETUP if self.connected() else MISSING))
        card = self._card(conv)
        now = bool(conv.get("_targeted_stop"))
        if now and (card["state"] != "working" or card["changed"] != conv.get("_stop_source")):
            raise ConnectError(CHANGED)
        framed, refs = frame_message(text, sender, note)
        receipt = receipt_for(text, size=self._size(conv), **refs)
        message = {key: card[key] for key in ("id", "pid", "began", "connection", "target", "changed")}
        message.update(text=framed, now=now, title=title)

        def revoked():
            return (cancelled and cancelled()) or self.connection() != card["connection"]

        mailbox.hand_over(self._folder, f"{conv['id']}.{card['pid']}", message, "omp", cancelled=revoked)
        return receipt

    def _start(self, argv: List[str], folder: str) -> None:
        """In a window of its own, so that he sees it and can go on in it."""
        subprocess.Popen(argv, cwd=folder, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None, expected_connection=None) -> dict:
        """The words go through the bridge, never onto a command line, where every program could read them."""
        exe = program()
        if not exe:
            raise ConnectError("omp: OMP is not on this PC")
        link = self.connection()
        if not link or expected_connection is not None and link != expected_connection:
            raise ConnectError("omp: " + MISSING)
        if not cwd or not os.path.isdir(cwd):
            raise ConnectError("omp: which folder should it work in?")
        if cancelled and cancelled() or self.connection() != link:
            raise ConnectError(mailbox.STOPPED)
        ident = str(uuid.uuid4())
        try:
            self._start([exe, "--session-id", ident, *(["--model", model] if model else [])], cwd)
        except OSError as e:
            raise ConnectError(f"omp: it did not start ({e.__class__.__name__})") from e
        end = time.monotonic() + 40
        while True:
            if cancelled and cancelled() or self.connection() != link:
                raise ConnectError(mailbox.STOPPED)
            cards = self._cards(link)
            if cards.partial:
                raise ConnectError("omp: I could not verify every open session")
            if card := cards.get(ident):
                break
            if time.monotonic() > end:
                raise ConnectError("omp: it opened, but did not get ready in time. Your message was not sent")
            time.sleep(.2)
        conv = self._live(card, 0)
        if ntpath.normcase(ntpath.normpath(card["cwd"])) != ntpath.normcase(os.path.abspath(cwd)):
            raise ConnectError(CHANGED)
        receipt = self.send(conv, text, sender, note, title=title or "", cancelled=cancelled)
        return {**conv, "title": " ".join((title or "").split()) or conv["title"], "state": WORKING, "receipt": receipt}
