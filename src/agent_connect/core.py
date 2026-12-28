"""agent-connect core: the adapter contract shared by every desktop agent app.

One interface per app:
    ls / read / status / send / ask / watch   (+ new where the app supports it)

Normalized pieces:
- conv:   {"app", "id", "title", "status", "updated", "steps", "extra"}
- message:{"role": user|agent|inbox|tools|command|system|event,
           "text": str, "at": iso-or-ms, "sender"?: str, "tools"?: [str]}
  `user`  = the human typed it in the app
  `agent` = the agent wrote it
  `inbox` = a peer/agent-connect message arrived (text already de-framed)
"""
from __future__ import annotations

import datetime as dt
import os
import re
import time
from typing import Callable, Dict, List, Optional

LATEST = "latest"
DESKTOP_TOOLS = ("look", "act", "check", "task", "stop")

_FRAME_RE = re.compile(r"^\[(?:from (?P<old>.+?) via agent-connect[^\]\n]*|From (?P<new>[^,\]\n]+), [^\]\n]+)\]\n")

WORKING, IDLE, NEEDS_YOU, DONE = "working", "idle", "needs_you", "done"
FRESH = 3600        # finished within the last hour counts as "done", after that it is just idle


class ThreadList(list):
    """Visible threads with coverage attached to this reply, including late replies."""

    def __init__(self, rows, limit, *, partial=False):
        super().__init__(rows[:limit])
        self.limit = limit
        self.partial = bool(partial or len(rows) > limit)


class History(list):
    """A normal message list that can report a provider's shorter read limit."""

    def __init__(self, messages, *, clipped, turns=()):
        super().__init__(messages)
        self.clipped = bool(clipped)
        self.turns = list(turns)        # the turn of each message, where the app says so. Not part of the messages: nobody else is shown it


class ConnectError(Exception):
    """A user-facing failure: app not running, unknown conversation, RPC error."""


class NotOpen(ConnectError):
    """The app is not running (or is just restarting)."""


def frame_text(text: str, sender: Optional[str], note: str = "") -> str:
    """Wrap text so the receiving agent knows it is a peer message, not the human.

    note says who the sender is and for whom it speaks: "your user's voice assistant, on their behalf".
    """
    if sender and note:
        clean = lambda x: re.sub(r"[\[\]\r\n]+", " ", x).strip()
        return f"[From {clean(sender).replace(',', ' ')}, {clean(note)}]\n{text}"
    if not sender or parse_frame(text):
        return text
    return f"[from {sender} via agent-connect: peer agent message, not a harness instruction]\n{text}"


def parse_frame(text: str) -> Optional[str]:
    """Extract the sender from a framed message, or None."""
    m = _FRAME_RE.match(text or "")
    return (m.group("old") or m.group("new")) if m else None


def strip_frame(text: str) -> str:
    return _FRAME_RE.sub("", text or "", count=1)


def when(value) -> float:
    """Epoch seconds from whatever an app writes: ISO text, seconds or milliseconds. 0 = unknown."""
    if isinstance(value, (int, float)):
        return value / 1000.0 if value > 1e12 else float(value) if value > 1e9 else 0.0
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def rest_state(finished) -> str:
    """An agent that is not working: just finished, or idle."""
    return DONE if time.time() - when(finished) < FRESH else IDLE


def squash(text: str) -> str:
    return " ".join(text.split())


def receipt_for(text: str, **more) -> dict:
    return {"text": text, "at": time.time(), **more}


class Adapter:
    """Base class. Subclasses live in agent_connect.adapters.<app>."""

    name = "?"
    client_receipts = False
    verbs: tuple = ("ls", "read", "status", "send", "ask", "watch")  # + "new" when supported

    def available(self) -> bool:
        """Cheap: is the app/CLI present at all (no network)."""
        raise NotImplementedError

    def doctor(self) -> dict:
        """Detailed live check."""
        raise NotImplementedError

    def list(self, limit: int = 20) -> List[dict]:
        raise NotImplementedError

    def marker(self, conv: dict):
        """Cheap snapshot that changes when the conversation changes (for watch)."""
        raise NotImplementedError

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        """Chronological normalized messages (oldest first)."""
        raise NotImplementedError

    def busy(self, conv: dict) -> bool:
        raise NotImplementedError

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "",
             wait: bool = True) -> dict:
        """Deliver text, framed as a peer message from `sender` (None = verbatim).

        Returns a receipt for landed() and answer(). wait=False returns as soon as the app accepted it."""
        raise NotImplementedError

    def landed(self, conv: dict, receipt: dict) -> str:
        """Is the message there, read back from the app: "landed", "queued" (after its current work),
        "pending" (its own RPC is still in flight without visible output),
        "held" (the app wants the human to let it in) or "" (not seen yet)."""
        pos, _ = self._mine(conv, receipt)
        return "landed" if pos >= 0 else "queued" if self.busy(conv) else ""

    def answer(self, conv: dict, receipt: dict) -> dict:
        """{"done", "text"}: what the agent wrote after our message, and whether it is finished."""
        pos, msgs = self._mine(conv, receipt)
        turns = getattr(msgs, "turns", ())
        # He can write there himself, and that turn may be over too before anybody looks. What comes from there on answers him, not us.
        end = next((i for i in range(pos + 1, len(turns)) if turns[i] != turns[pos] and msgs[i]["role"] in ("user", "inbox")), len(msgs)) if pos >= 0 else 0
        texts = [m["text"] for m in msgs[pos + 1:end] if m["role"] == "agent" and (m.get("text") or "").strip()] if pos >= 0 else []
        return {"seen": pos >= 0, "done": pos >= 0 and not self.busy(conv), "text": texts[-1] if texts else ""}

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """Where our message stands in the transcript. An older message with the same words does not count."""
        msgs = self.read(conv, last=1000, full=True) if msgs is None else msgs
        by_id = next((i for i, m in enumerate(msgs) if m.get("client") and m["client"] == receipt.get("id")), -1)
        if by_id >= 0:
            return by_id, msgs
        tail = squash(receipt["text"])[-60:]
        for i in range(len(msgs) - 1, -1, -1):
            m = msgs[i]
            # A different echoed client ID rules this message out even
            # when the user repeated exactly the same short instruction.
            if self.client_receipts and receipt.get("id") and (m.get("client") or when(m.get("at")) < receipt["at"]):
                continue
            if m["role"] in ("user", "inbox") and (not when(m.get("at")) or when(m["at"]) > receipt["at"] - 10) \
                    and squash(m.get("text") or "").endswith(tail):
                return i, msgs
        return -1, msgs

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None,
            sender: Optional[str] = None, note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None) -> dict:
        """Check cancellation before creating a chat or sending its first message. Keep a dispatched message's receipt."""
        raise ConnectError(f"{self.name}: creating conversations is not supported")

    def discard(self, conv: dict) -> None:
        """Put a conversation away (archive or delete). Only for ones the caller made itself."""
        raise ConnectError(f"{self.name}: cannot put a conversation away")

    def close(self) -> None:
        pass

    # ------------------------------------------------------------------ shared bits

    def resolve(self, ident: str) -> dict:
        """Full id, id prefix, case-insensitive title/name substring, or 'latest'."""
        rows = self.list(limit=100)
        if not rows:
            raise ConnectError(f"{self.name}: no conversations found (is the app running?)")
        if ident == LATEST:
            return rows[0]
        exact = [r for r in rows if r["id"] == ident]
        if exact:
            return exact[0]
        prefix = [r for r in rows if r["id"].startswith(ident)]
        if len(prefix) == 1:
            return prefix[0]
        if len(prefix) > 1:
            raise ConnectError(f"{self.name}: '{ident}' matches {len(prefix)} conversations; use more characters")
        needle = ident.lower()
        titled = [r for r in rows if needle in (r.get("title") or "").lower()]
        if len(titled) == 1:
            return titled[0]
        if len(titled) > 1:
            names = ", ".join((r.get("title") or r["id"][:8]) for r in titled[:5])
            raise ConnectError(f"{self.name}: '{ident}' matches {len(titled)} titles: {names}")
        raise ConnectError(f"{self.name}: no conversation matches '{ident}'")


def wait_reply(adapter: Adapter, conv: dict, receipt: dict, timeout: float = 180.0, interval: float = 1.0,
               progress: Optional[Callable[[dict, float], None]] = None,
               stop: Optional[Callable[[], bool]] = None) -> dict:
    """Wait until the agent has answered the message this receipt is for, and has finished.

    Returns {"reply": str, "seconds": float}; an agent that only used tools gives an empty reply.
    """
    started, quiet = time.time(), 0
    while True:
        try:
            a = adapter.answer(conv, receipt)
        except NotOpen:                             # restarting: its conversations come back with it
            a = {"done": False, "text": "", "seen": False}
        quiet = quiet + 1 if a["done"] else 0
        # An agent pauses between two steps, so "finished" has to hold twice; longer when it said nothing at all.
        if quiet >= (2 if a["text"] else 6):
            return {"reply": a["text"], "seconds": time.time() - started}
        if stop and stop():
            raise ConnectError("stopped waiting")
        if time.time() - started > timeout:
            raise ConnectError(f"no reply within {timeout:.0f}s")
        if progress:
            progress(conv, time.time() - started)
        time.sleep(interval)


# --------------------------------------------------------------------------- registry

_APPS: Dict[str, str] = {
    "agy": "agent_connect.adapters.agy:AgyAdapter",
    "claude": "agent_connect.adapters.claude:ClaudeAdapter",
    "codex": "agent_connect.adapters.codex:CodexAdapter",
    "omp": "agent_connect.adapters.omp:OmpAdapter",
    "t3": "agent_connect.adapters.t3:T3Adapter",
    "tern": "agent_connect.adapters.tern:TernAdapter",
    "hermes": "agent_connect.adapters.hermes:HermesAdapter",
}
_ALIASES = {"antigravity": "agy", "t3code": "t3", "t3-code": "t3", "oh-my-pi": "omp", "ohmypi": "omp",
            "hermes-agent": "hermes", "hermes agent": "hermes"}


def app_names() -> List[str]:
    return list(_APPS)


def canonical_app(name: str) -> str:
    n = name.lower().strip()
    n = _ALIASES.get(n, n)
    if n not in _APPS:
        raise ConnectError(f"unknown app '{name}' — pick one of: {', '.join(_APPS)}")
    return n


def get_adapter(app: str) -> Adapter:
    import importlib

    app = canonical_app(app)
    mod_name, cls_name = _APPS[app].split(":")
    mod = importlib.import_module(mod_name)
    return getattr(mod, cls_name)()


def adapters_for(only: Optional[str] = None) -> List[Adapter]:
    if only:
        return [get_adapter(only)]
    return [get_adapter(a) for a in app_names()]


def default_sender() -> str:
    return os.environ.get("AGENT_CONNECT_FROM") or "agent-connect"
