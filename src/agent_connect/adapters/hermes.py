"""Hermes Agent over its local ACP server. Only sessions started here belong here.

Each turn has its own pipe. An update from an old process cannot become part of
a later reply. Listing the user's agents never starts Hermes, scans its history
or attaches to a terminal, a messaging gateway or another app's ACP session.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from ..acp import ACP
from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, ThreadList,
                    frame_text, parse_frame, receipt_for, rest_state, strip_frame)

_ID = re.compile(r"[\w:.-]{1,200}")
_MISSING = "I can't find Hermes Agent. Install Hermes with ACP support and try again."
_UNKNOWN = "I lost contact with Hermes. Check that chat before trying again. I won't repeat the message."
_CHANGED = "That Hermes chat or its working folder changed. Choose the chat again."
_MAX_TEXT = 128_000


def default_home() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "hermes"
    return Path.home() / ".hermes"


def profile() -> Path:
    """Match Hermes' profile selection, including the native Windows installer."""
    if location := os.environ.get("HERMES_HOME", "").strip():
        home = Path(location)
        if not home.is_absolute():
            raise ConnectError("Use an absolute folder for HERMES_HOME.")
        return home
    home = default_home()
    try:
        selected = (home / "active_profile").read_text("utf-8").strip()
    except FileNotFoundError:
        selected = ""
    except (OSError, UnicodeError):
        raise ConnectError("I couldn't verify which Hermes profile is active.") from None
    if not selected or selected == "default":
        return home
    folder = home / "profiles" / selected
    if not re.fullmatch(r"[\w-]{1,64}", selected) or not folder.is_dir():
        raise ConnectError("Select an active profile in Hermes first.")
    return folder


def launcher():
    """An absolute executable. Never resolve 'hermes' in a project or run a .cmd file."""
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    roots = [local / "hermes", Path.home() / ".hermes"]
    installed = [root / "hermes-agent" / env / "Scripts"
                 for root in roots for env in ("venv", ".venv")]
    # Hermes ships two ACP entry points. Only use the general hermes.exe
    # inside its own installation, never a namesake on PATH.
    candidates = [(folder / name, args) for name, args in (("hermes-acp.exe", []), ("hermes.exe", ["acp"]))
                  for folder in installed]
    for entry in os.get_exec_path():
        folder = Path(entry)
        if folder.is_absolute() and folder != Path.cwd() and not str(folder).startswith("\\\\"):
            candidates.append((folder / "hermes-acp.exe", []))
    return next(([str(p), *args] for p, args in candidates
                 if p.is_absolute() and not p.drive.startswith("\\\\") and p.is_file()), None)


@dataclass
class _Turn:
    session: str
    receipt: dict
    wire: ACP
    answer: str = ""
    error: str = ""
    seen: bool = False
    cancelled: bool = False
    finished: threading.Event = field(default_factory=threading.Event)


@dataclass
class _Chat:
    id: str
    title: str
    cwd: str
    binding: str
    updated: float
    history: deque = field(default_factory=lambda: deque(maxlen=80))
    recent: deque = field(default_factory=lambda: deque(maxlen=10))
    revision: int = 0
    turn: _Turn | None = None
    loading: bool = False
    clipped: bool = False

    def row(self):
        latest = self.recent[-1] if self.recent else None
        status = WORKING if self.turn else NEEDS_YOU if latest and latest.error else rest_state(self.updated) if latest else IDLE
        return dict(app="hermes", id=self.id, title=self.title, status="open", state=status,
                    updated=self.updated, steps=len(self.history), extra=self.cwd, place=Path(self.cwd).name,
                    _binding=self.binding, _live_turn=self.turn.receipt["id"] if self.turn else "")

    def add(self, message):
        self.clipped |= len(self.history) == self.history.maxlen
        self.history.append(message)


class HermesAdapter(Adapter):
    name = "hermes"
    verbs = Adapter.verbs + ("new",)
    client_receipts = checks_dispatch = checks_profile = True

    def __init__(self, *, home=None, data=None, argv=None, factory=ACP):
        self._home = Path(home) if home else None
        self._argv = argv
        self._factory = factory
        self._lock = threading.RLock()
        self._closed = self._broken = self._dirty = False
        self._forget_epoch = 0
        self._file = self._bound = self._saved = None
        self._chats = {}
        if data:
            self.bind(data)

    def home(self):
        return self._home or profile()

    def available(self):
        return bool(self._argv or launcher())

    def doctor(self):
        with self._lock:
            running = any(c.turn for c in self._chats.values())
        return dict(app=self.name, available=self.available(), running=running)

    def bind(self, data):
        """Keep references for resuming, never a prompt, reply, key or approval."""
        self._file = Path(data) / "hermes_chats.json"
        try:
            self._file.lstat()
        except FileNotFoundError:
            return  # keep Agents startup independent of the Windows file helpers until first use
        except OSError:
            self._broken = True
            return
        from .. import link_files
        try:
            self._saved = link_files.read(self._file)
            if self._saved is None:
                return
            saved = json.loads(self._saved)
            if not isinstance(saved["chats"], list):
                raise ValueError
            if saved["chats"]:
                self._bound = Path(saved["profile"])
                if not self._bound.is_absolute():
                    raise ValueError
            for r in saved["chats"]:
                if (not _ID.fullmatch(r["id"]) or r["id"] in self._chats or not isinstance(r["title"], str)
                        or not Path(r["cwd"]).is_absolute() or not _ID.fullmatch(r["binding"])):
                    raise ValueError
                updated = float(r["updated"])
                if not math.isfinite(updated):
                    raise ValueError
                self._chats[r["id"]] = _Chat(r["id"], r["title"], r["cwd"], r["binding"], updated, clipped=True)
        except (KeyError, TypeError, ValueError, OverflowError, RecursionError, link_files.FileError):
            self._chats.clear()
            self._broken = True

    def _save(self, *, changed=True):
        if not self._chats:
            self._bound = None
        if not self._file:
            return
        from .. import link_files
        # A cutoff that matches nothing must still detect other writers, but
        # leave older records byte for byte. Retry a previously failed write.
        self._dirty = changed or self._dirty
        after = self._saved
        if self._dirty:
            chats = [dict(id=c.id, title=c.title, cwd=c.cwd, binding=c.binding, updated=c.updated)
                     for c in self._chats.values()]
            after = json.dumps(dict(profile=str(self._bound), chats=chats)).encode() if chats else None
        try:
            link_files.commit([(self._file, self._saved, after)])
        except link_files.FileError:
            raise ConnectError("I couldn't update the local Hermes chat list. Check for changes or file permissions.") from None
        self._saved, self._dirty = after, False

    def _until_forget(self, cancelled):
        # session/new and session/load can return after Forget has removed the local references.
        epoch = self._forget_epoch
        return lambda: epoch != self._forget_epoch or bool(cancelled and cancelled())

    def _check(self, cancelled=None):
        if self._closed or cancelled and cancelled():
            raise ConnectError("Stopped before sending to Hermes.")
        if self._broken:
            raise ConnectError("I couldn't read TerpPilot's Hermes chat list. Check the local data folder.")
        if self._bound and self.home() != self._bound:
            raise ConnectError("The active Hermes profile changed. Switch back before continuing these chats.")

    def list(self, limit=20):
        with self._lock:
            if not self._chats and not self._broken:
                return ThreadList([], limit)
            self._check()
            return ThreadList([c.row() for c in sorted(self._chats.values(), key=lambda c: -c.updated)], limit)

    def _chat(self, conv):
        self._check()
        c = self._chats.get(conv["id"])
        if (not c or conv.get("app") != self.name or conv.get("_binding") != c.binding
                or conv.get("extra") != c.cwd or conv.get("title") != c.title):
            raise ConnectError(_CHANGED)
        return c

    def profile_key(self):
        with self._lock:
            self._check()
            home = self.home()
            argv = self._argv or launcher()
            if not argv:
                raise ConnectError(_MISSING)
            return home, tuple(argv)

    @staticmethod
    def _check_workspace(cwd):
        try:
            folder = Path(cwd)
            if folder.is_dir() and str(folder.resolve()) == cwd:
                return
        except (OSError, RuntimeError):
            pass
        raise ConnectError(_CHANGED)

    def _connect(self, cwd, home, expected=None):
        argv = self._argv or launcher()
        if not argv:
            raise ConnectError(_MISSING)
        if expected and (home, tuple(argv)) != expected:
            raise ConnectError("The active Hermes profile or installation changed. Choose the chat again.")
        if home != self.home():
            raise ConnectError(_CHANGED)
        self._check_workspace(cwd)
        env = dict(os.environ, HERMES_HOME=str(home), PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        # Start away from the user's project. Only the ACP session works there.
        return self._factory(argv, str(Path(__file__).resolve().parent), env=env)

    def new(self, text, title=None, model=None, sender=None, note="", cwd=None, wait=True, *, cancelled=None, expected_profile=None):
        if model:
            raise ConnectError("Choose the model in Hermes before starting a chat.")
        if not cwd or not Path(cwd).is_absolute() or not text.strip():
            raise ConnectError("I need a working folder and a message for Hermes.")
        # Agents already resolved and displayed the folder before approval.
        # A second resolution must never replace it with a new junction target.
        cwd = str(Path(cwd)) if expected_profile is not None else str(Path(cwd).resolve())
        with self._lock:
            cancelled = self._until_forget(cancelled)
            self._check(cancelled)
            home = self.home()
        wire = self._connect(cwd, home, expected_profile)
        try:
            self._check_workspace(cwd)
            self._check(cancelled)
            result = wire.rpc("session/new", dict(cwd=cwd, mcpServers=[]), timeout=45)
            ident = result.get("sessionId") if isinstance(result, dict) else None
            self._check_workspace(cwd)
            with self._lock:
                self._check(cancelled)
                if home != self.home() or not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in self._chats:
                    raise ConnectError("Hermes didn't identify a new chat. I didn't send the message.")
                name = " ".join((title or "").split())[:72] or f"Chat {len(self._chats) + 1}"
                chat = _Chat(ident, name, cwd, uuid.uuid4().hex, time.time())
                self._bound, self._chats[ident] = home, chat
                try:
                    turn = self._begin(chat, wire, text, sender, note, cancelled)
                except Exception:
                    self._chats.pop(ident, None)
                    self._save()
                    raise
        except Exception:
            wire.close()
            raise
        if wait:
            turn.finished.wait()
        return dict(chat.row(), receipt=turn.receipt)

    def _load(self, wire, conv, c, cancelled):
        """Buffer the replay privately until Hermes proves which chat was loaded.

        Only explicit reads or follow-ups load a cold chat, never list/poll.
        The replay has no reliable timestamps. Do not invent activity times.
        """
        replay = deque(maxlen=c.history.maxlen)
        def update(params):
            u = params.get("update") or {}
            kind, content = u.get("sessionUpdate"), u.get("content")
            if (params.get("sessionId") != c.id or kind not in ("user_message_chunk", "agent_message_chunk")
                    or not isinstance(content, dict) or content.get("type") != "text"
                    or not isinstance(content.get("text"), str)):
                return
            role = "user" if kind == "user_message_chunk" else "agent"
            if not replay and role != "user":
                return
            if not replay or replay[-1]["role"] != role:
                replay.append(dict(role=role, text=""))
            replay[-1]["text"] = (replay[-1]["text"] + content["text"])[:_MAX_TEXT]

        self._check_workspace(c.cwd)
        self._check(cancelled)
        result = wire.rpc("session/load", dict(sessionId=c.id, cwd=c.cwd, mcpServers=[]), timeout=45,
                          update=update if c.clipped and not c.history else None)
        self._check_workspace(c.cwd)
        with self._lock:
            self._check(cancelled)
            if not isinstance(result, dict) or result.get("sessionId", c.id) != c.id or self._chat(conv) is not c:
                raise ConnectError(_CHANGED)
            # A missing session can come back as {}. A successful RPC alone is not a match.
            try:
                provenance = result["_meta"]["hermes"]["sessionProvenance"]["acpSessionId"]
            except KeyError:
                provenance = result.get("sessionId") if "_meta" not in result else None
            except TypeError:
                provenance = None
            if provenance != c.id:
                raise ConnectError(_CHANGED)
            for message in replay:
                if message["role"] == "user" and (sender := parse_frame(message["text"])):
                    message.update(role="inbox", sender=sender, text=strip_frame(message["text"]))
                c.add(message)

    def restore(self, conv, *, cancelled=None):
        """A read-only session/load on request. It never sends a session/prompt."""
        with self._lock:
            c = self._chat(conv)
            if not c.clipped or c.history or c.turn:
                return
            if c.loading:
                raise ConnectError("Hermes is already loading this chat.")
            cancelled = self._until_forget(cancelled)
            self._check(cancelled)
            c.loading = True
        try:
            wire = self._connect(c.cwd, self._bound or self.home())
            try:
                self._load(wire, conv, c, cancelled)
            finally:
                wire.close()
        finally:
            with self._lock:
                c.loading = False

    def send(self, conv, text, sender=None, note="", wait=True, *, cancelled=None):
        """Load this exact session. ACP resume is allowed to create a substitute, so never use it."""
        with self._lock:
            c = self._chat(conv)
            cancelled = self._until_forget(cancelled)
            self._check(cancelled)
            if not text.strip() or c.turn or c.loading:
                raise ConnectError("Wait for Hermes to finish before sending another message.")
            c.loading = True
        try:
            wire = self._connect(c.cwd, self._bound or self.home())
            try:
                self._load(wire, conv, c, cancelled)
                with self._lock:
                    if self._chat(conv) is not c:
                        raise ConnectError(_CHANGED)
                    turn = self._begin(c, wire, text, sender, note, cancelled)
            except Exception:
                wire.close()
                raise
        finally:
            with self._lock:
                c.loading = False
        if wait:
            turn.finished.wait()
        return turn.receipt

    def _begin(self, c, wire, text, sender, note, cancelled):
        self._check(cancelled)
        turn = _Turn(c.id, receipt_for(text, id=uuid.uuid4().hex), wire)
        # A recent follow-up on an old chat must still be forgettable after a restart.
        c.updated = turn.receipt["at"]
        self._save()
        self._check(cancelled)
        c.turn = turn
        c.recent.append(turn)
        c.revision += 1
        threading.Thread(target=self._run, args=(c, turn, frame_text(text, sender, note), cancelled),
                         daemon=True, name="Hermes reply").start()
        return turn

    def _run(self, c, turn, prompt, cancelled):
        def update(params):
            u = params.get("update") or {}
            if params.get("sessionId") != c.id or u.get("sessionUpdate") not in ("agent_message_chunk", "tool_call", "tool_call_update"):
                return
            with self._lock:
                if c.turn is not turn or turn.cancelled:
                    return
                turn.seen = True
                chunk = u.get("content")
                if u.get("sessionUpdate") == "agent_message_chunk" and isinstance(chunk, dict) and chunk.get("type") == "text":
                    turn.answer = (turn.answer + str(chunk.get("text") or ""))[-_MAX_TEXT:]
                c.revision += 1
        try:
            self._check_workspace(c.cwd)
            with self._lock:
                self._check(cancelled)
                if turn.cancelled or self._chats.get(c.id) is not c:
                    raise ConnectError("Stopped before sending to Hermes.")
            result = turn.wire.rpc("session/prompt", dict(sessionId=c.id, prompt=[dict(type="text", text=prompt)]),
                                   timeout=12 * 3600, update=update, cancelled=lambda: turn.cancelled)
            if result.get("stopReason") != "end_turn":
                raise ConnectError("Hermes stopped before finishing. Check the chat before trying again.")
            turn.seen = True
        except ConnectError as e:
            turn.error = str(e)
        except Exception:
            turn.error = _UNKNOWN
        finally:
            turn.wire.close()
            with self._lock:
                if turn.cancelled:
                    turn.error = "I stopped waiting for this Hermes turn. Check what it did before trying again."
                if c.turn is turn:
                    if turn.seen:
                        c.add(dict(role="inbox", text=turn.receipt["text"], client=turn.receipt["id"], at=turn.receipt["at"]))
                    if not turn.error and turn.answer:
                        c.add(dict(role="agent", text=turn.answer, at=time.time()))
                    c.turn = None
                    c.revision += 1
                    c.updated = time.time()
                turn.finished.set()

    def marker(self, conv):
        with self._lock:
            return self._chat(conv).revision

    def busy(self, conv):
        with self._lock:
            return self._chat(conv).turn is not None

    def read(self, conv, last=20, full=False):
        with self._lock:
            c = self._chat(conv)
            messages = [dict(m) for m in list(c.history)[-last:]]
            if not full:
                for m in messages:
                    m["text"] = strip_frame(m["text"])[:4000]
            return History(messages, clipped=c.clipped or len(c.history) > last)

    def _receipt(self, conv, receipt):
        c = self._chat(conv)
        turn = next((t for t in c.recent if t.receipt["id"] == receipt.get("id")), None)
        if not turn:
            raise ConnectError(_UNKNOWN)
        if turn.error:
            raise ConnectError(turn.error)
        return turn

    def landed(self, conv, receipt):
        with self._lock:
            turn = self._receipt(conv, receipt)
            # A long first inference may emit no visible content. Keep
            # following this specific RPC without claiming it was echoed.
            return "landed" if turn.seen else "pending" if not turn.finished.is_set() else ""

    def answer(self, conv, receipt):
        with self._lock:
            turn = self._receipt(conv, receipt)
            return dict(seen=turn.seen, done=turn.finished.is_set(), text=turn.answer if turn.finished.is_set() else "")

    @staticmethod
    def _cancel(turn):
        if not turn or turn.finished.is_set():
            return False
        turn.cancelled = True
        try:
            turn.wire.notify("session/cancel", dict(sessionId=turn.session))
        except ConnectError:
            turn.wire.close()
            return None
        if not turn.finished.wait(1):
            turn.wire.close()
        return True

    def cancel(self, conv):
        with self._lock:
            turn = self._chat(conv).turn
            if turn and conv.get("_live_turn") != turn.receipt["id"]:
                raise ConnectError("Hermes moved to another turn. Choose the chat again.")
        sent = self._cancel(turn)
        if sent is None:
            raise ConnectError("I lost contact with Hermes. Check the chat to see whether it stopped.")
        return sent

    def forget(self, since):
        remove = []
        try:
            with self._lock:
                self._forget_epoch += 1
                if since and self._broken:
                    raise ConnectError("I couldn't read the local Hermes chat list to check the dates.")
                remove = [c for c in self._chats.values() if c.updated >= since]
                for c in remove:
                    del self._chats[c.id]
                if not since:
                    self._broken = False
                self._save(changed=bool(remove) or not since)
        finally:
            for c in remove:
                self._cancel(c.turn)

    def close(self):
        with self._lock:
            self._closed = True
            pending = [c.turn for c in self._chats.values() if c.turn]
        for turn in pending:
            self._cancel(turn)
