"""Codex adapter — OpenAI Codex desktop app / CLI threads via the app-server protocol.

Surface (surveyed + live-verified 2026-12-08, codex 0.166.0):
- spawn `codex.exe app-server` (stdio), newline-delimited JSON-RPC, initialize with
  capabilities.experimentalApi=true (required for thread/queue/* methods).
- read: thread/list (useStateDbOnly), thread/read, thread/turns/list (itemsView "full").
- write: thread/queue/add (multi-process-safe queue table). If no running server
  drains the queue within a few seconds, thread/resume loads the thread into OUR
  server, which drains it itself (verified live).
- busy: thread/read status.type == active, or latest turn status == inProgress.
"""
from __future__ import annotations

import json
import os
import queue as queue_mod
import re
import shutil
import subprocess
import threading
import time
import uuid
from typing import List, Optional

from .. import __version__, procs
from ..core import (DONE, IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, ThreadList, frame_text, parse_frame, receipt_for,
                    rest_state, strip_frame, when)

_ids = threading.Lock()
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


class _Denied(ConnectError):
    """A refusal must not fall through to a different read or a retry."""


class _Stopped(ConnectError):
    """This request did not reach the helper. Earlier requests may have succeeded."""


def _check_stop(cancelled):
    if cancelled and cancelled():
        raise _Stopped("Stopped, so nothing was sent.")


def _rpc_error(method, error):
    # Diagnostics can contain paths, chat text or credentials. Classify
    # access failures locally; never forward the provider's raw message.
    err = error if isinstance(error, dict) else {}
    data = err.get("data")
    fields = (err, data) if isinstance(data, dict) else (err,)
    denied = any(str(source.get(key)) in ("401", "403") for source in fields
                 for key in ("code", "status", "statusCode", "httpStatusCode"))
    message = str(err.get("message") or "")
    if denied or re.search(r"(?i)\b(?:unauthorized|forbidden|unauthenticated|(?:access|permission) denied|"
                           r"(?:authentication|login|sign[ -]?in) required|not logged in|invalid credentials)\b|"
                           r"(?:^|\b(?:http|status)[: ]+)(?:401|403)\b", message):
        return _Denied("codex: permission denied. Check access and sign in to Codex again")
    if message == "Codex's helper closed":
        return ConnectError("codex: its helper closed")
    return ConnectError(f"codex: {method} failed")


def _default_exe() -> Optional[str]:
    env = os.environ.get("CODEX_EXE")
    if env:
        return env
    pkg = os.path.join(os.path.expanduser("~"), ".codex", "packages", "standalone",
                       "current", "bin", "codex.exe" if os.name == "nt" else "codex")
    if os.path.isfile(pkg):
        return pkg
    return shutil.which("codex")


class AppServer:
    """One persistent codex.exe app-server child over stdio NDJSON JSON-RPC. Any thread may call it."""

    def __init__(self, argv: Optional[List[str]] = None):
        exe = _default_exe()
        if argv is None:
            if not exe:
                raise ConnectError("codex: CLI not found (set CODEX_EXE or install Codex)")
            argv = [exe, "app-server"]
        self.argv = argv
        self._p: Optional[subprocess.Popen] = None
        self._id = 0
        self._lock, self._write = threading.Lock(), threading.Lock()
        self._waiting: dict = {}                        # request id -> the queue its answer goes to
        self.turns: dict = {}                           # thread id -> pending turn ids and their terminal states
        self.ended = threading.Condition()

    def alive(self) -> bool:
        return self._p is not None and self._p.poll() is None

    def start(self) -> None:
        with self._lock:
            if self.alive():
                return
            try:
                self._p = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           stderr=subprocess.DEVNULL, bufsize=0, creationflags=_NO_WINDOW)
            except OSError:
                raise ConnectError("codex: cannot start its helper") from None
            # A list of its own: what an old one started can hold its pipe open for seconds, and only then its reader ends.
            self._waiting = {}
            threading.Thread(target=self._reader, args=(self._p, self._waiting), daemon=True).start()
            try:
                self.init_result = self.call("initialize", {
                    "clientInfo": {"name": "agent-connect", "version": __version__},
                    "capabilities": {"experimentalApi": True}}, timeout=30)
                self._send({"method": "initialized", "params": {}})
            except ConnectError:
                self.close()                        # it runs, but refuses every call from now on: the next try needs a new one
                raise

    def _reader(self, p, waiting: dict) -> None:
        for line in iter(p.stdout.readline, b""):
            try:
                o = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            method = o.get("method")
            if method and "id" in o:
                # It asks for permission. Nobody sits in front of this process, so the answer is no;
                # the agent is told and goes on, instead of hanging for ever.
                self._send({"id": o["id"], "result": {"decision": "decline"}} if method.endswith("requestApproval")
                           else {"id": o["id"], "error": {"code": -32000, "message": "Nobody is here to answer."}})
            elif method == "turn/completed":
                with self.ended:
                    t = o.get("params") or {}
                    turn = t.get("turn") or {}
                    status = turn.get("status")
                    ended = self.turns.setdefault(t.get("threadId"), {})
                    ended[turn.get("id")] = status if status in ("completed", "interrupted") else "failed"
                    self.ended.notify_all()
            elif (reply := waiting.pop(o.get("id"), None)) is not None:
                reply.put(o)                       # a timed-out request can disappear before its reply arrives
        for q in list(waiting.values()):          # it closed: nobody should wait for an answer
            q.put({"error": {"message": "Codex's helper closed"}})
        waiting.clear()
        with self.ended:
            self.ended.notify_all()

    def _send(self, obj: dict, *, cancelled=None) -> None:
        try:
            data = json.dumps(obj).encode() + b"\n"
            with self._write:
                _check_stop(cancelled)      # another writer may have held the pipe
                self._p.stdin.write(data)
                self._p.stdin.flush()
        except (OSError, ValueError, AttributeError):
            raise ConnectError("codex: its helper is gone") from None

    def call(self, method: str, params: dict, timeout: float = 45.0, *, cancelled=None) -> dict:
        q: "queue_mod.Queue" = queue_mod.Queue()
        with _ids:
            self._id += 1
            rid = self._id
        waiting = self._waiting
        waiting[rid] = q
        try:
            message = {"method": method, "id": rid, "params": params}
            if cancelled is None:
                self._send(message)
            else:
                self._send(message, cancelled=cancelled)
            o = q.get(timeout=timeout)
        except queue_mod.Empty:
            raise ConnectError(f"codex: {method}: timed out")
        finally:
            waiting.pop(rid, None)
        if "error" in o:
            raise _rpc_error(method, o["error"])
        return o.get("result") or {}

    def close(self) -> None:
        p, self._p = self._p, None
        if p is None:
            return
        try:
            p.terminate()
            p.wait(timeout=8)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


class CodexAdapter(Adapter):
    name = "codex"
    client_receipts = True
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")
    # The panel asks for 80 rows and a watch can ask for 500. Share a deadline instead of
    # allowing every summary to block the next interactive list for 30 seconds.
    STATUS_LIMIT = 100
    STATUS_SECONDS = 1.5

    def __init__(self, argv: Optional[List[str]] = None):
        self._srv: Optional[AppServer] = None
        self._argv = argv
        self._lock = threading.Lock()
        self._working = set()
        self._pending = {}
        self._unverified = {}                       # thread -> last turn at clearance, "" for empty, None for unknown
        self._finished = {}
        self._recent = []
        self._resume = None

    def _server(self) -> AppServer:
        """The one warm app-server; a new one when the old one has died."""
        with self._lock:
            if self._srv is None:
                self._srv = AppServer(self._argv)
            self._srv.start()
            return self._srv

    def close(self) -> None:
        if self._srv is not None:
            self._srv.close()

    def available(self) -> bool:
        return _default_exe() is not None or self._argv is not None

    def doctor(self) -> dict:
        exe = _default_exe()
        out = {"app": "codex", "exe": exe or "(none)", "running": False}
        pkg = os.path.join(os.path.expanduser("~"), ".codex", "packages", "standalone",
                           "current", "codex-package.json")
        try:
            with open(pkg, encoding="utf-8") as fh:
                out["version"] = json.load(fh).get("version")
        except (OSError, ValueError):
            pass
        srv = self._server()
        out["running"] = True
        out["codex_home"] = srv.init_result.get("codexHome")
        try:
            out["threads"] = len(self._threads(100))
        except ConnectError:
            out["threads"] = None
        return out

    # ------------------------------------------------------------------ reads

    def _threads(self, limit: int) -> ThreadList:
        # From Codex's own index. Without useStateDbOnly it first reads through every rollout file on the
        # disk (33 GB here): 24 s for a list that takes 60 ms.
        # The panel needs one page. Watches and larger target lookups
        # can follow up to five pages, sharing one deadline.
        pages = 5 if limit > 100 else 1
        end = time.monotonic() + (3 if pages > 1 else 20)
        rows, ids, cursors = [], set(), set()
        params = {"sortKey": "updated_at", "sortDirection": "desc", "useStateDbOnly": True}
        for _ in range(pages):
            left = end - time.monotonic()
            if left <= 0:
                break
            size = min(100, limit - len(rows))
            reply = self._server().call("thread/list", dict(params, limit=size), timeout=left)
            data = reply.get("data") if isinstance(reply, dict) else None
            if not isinstance(data, list):
                raise ConnectError("codex: incomplete thread list")
            for t in data[:size]:
                ident = t.get("id") if isinstance(t, dict) else None
                if not isinstance(ident, str) or not ident or ident in ids:
                    raise ConnectError("codex: incomplete thread list")
                ids.add(ident)
                rows.append(t)
            if len(data) > size:
                break
            # Older servers omit the cursor. Only a short first page can
            # stand alone in that case. Never infer the end mid-pagination.
            if "nextCursor" not in reply:
                return ThreadList(rows, limit, partial=bool(cursors) or len(data) >= size)
            cursor = reply["nextCursor"]
            if cursor is None:
                return ThreadList(rows, limit)
            if len(rows) >= limit or not isinstance(cursor, str) or not cursor or cursor in cursors:
                break
            cursors.add(cursor)
            params["cursor"] = cursor
        return ThreadList(rows, limit, partial=True)

    @staticmethod
    def _questions(status: dict) -> tuple:
        flags = status.get("activeFlags")
        kinds = ("waitingOnApproval", "waitingOnUserInput")
        return tuple(k for k in kinds if k in flags) if isinstance(flags, list) else ()

    def _active_state(self, status, row, turn):
        row.pop("_live_turn", None)
        waiting = self._questions(status)
        if not waiting:
            return WORKING
        # A flag names the kind, not the question. Only a different live
        # turn proves another request of the same kind. A missing summary,
        # or learning the ID for the first time, must not replay the alert.
        prior, key = self._pending.get(row["id"], (None, None))
        current = turn.get("id") if turn.get("status") == "inProgress" else None
        if isinstance(current, str) and current:
            # The deduplication token below survives a missing summary. A
            # scoped send needs evidence from this read, even on the same thread.
            row["_live_turn"] = hash(current)
            if prior and current != prior:
                key = None
            prior = current
        key = key or uuid.uuid4().hex
        row["_pending"] = prior, key
        row["_request"] = tuple((kind, key) for kind in waiting)
        return NEEDS_YOU

    def list(self, limit: int = 20) -> List[dict]:
        rows = []
        threads = self._threads(limit)
        for t in threads:
            preview = strip_frame(t.get("preview") or "").strip()
            title = t.get("name") or (preview.splitlines() or [""])[0][:80] or "(untitled)"
            rows.append({"app": "codex", "id": t.get("id"), "title": title, "status": (t.get("status") or {}).get("type") or "?",
                         "state": IDLE, "updated": t.get("updatedAt") or "",
                         "steps": t["turns"] if isinstance(t.get("turns"), int) else 0,
                         "extra": t.get("cwd") or "", "kind": t.get("originator") or "", "_path": t.get("path")})
        # A small panel read must not evict the watch's progress on older pages.
        # Keep at most one deep list's worth of identities, never the transcript.
        ids = [r["id"] for r in rows]
        history = dict.fromkeys(ids + (self._recent if threads.partial else []))
        self._recent = list(history)[:5 * self.STATUS_LIMIT]
        keep = set(self._recent)
        self._finished = {k: v for k, v in self._finished.items() if k in keep}

        # Only fresh summary reads count. Start at the first unchecked thread
        # next time, including when the rollout has no usable file stamp.
        deep = len(rows) > self.STATUS_LIMIT
        start = ids.index(self._resume) if deep and self._resume in ids else 0
        resume, unknown = None, set()
        end, left = time.monotonic() + self.STATUS_SECONDS, self.STATUS_LIMIT
        for i in range(len(rows)):
            index = (start + i) % len(rows)
            r, thread = rows[index], threads[index]
            tid = r["id"]
            indexed = thread.get("status") or {}
            active = r["status"] == "active"
            if active or r["status"] == "systemError" or tid in self._pending:
                self._finished.pop(tid, None)
            if active and not self._questions(indexed):
                r["state"] = WORKING
                continue
            if r["status"] == "systemError":
                unknown.add(tid)
                continue
            if not (active or tid in self._pending or tid in self._working or time.time() - when(r["updated"]) < 86400):
                continue

            # Never infer completion from a file date. Reuse only a verified,
            # unchanged completion and recompute whether it's still recent.
            stamp = None
            if not active and tid not in self._pending and time.monotonic() < end:
                stamp = self._stamp(r)
                if stamp and self._finished.get(tid) == stamp:
                    r["state"] = rest_state(r["updated"])
                    continue
                self._finished.pop(tid, None)
            if deep and (not left or time.monotonic() >= end):
                resume = resume or tid
                # The index alone can show a question. It cannot prove which
                # live turn would receive an approved message.
                r["state"] = self._active_state(indexed, r, {}) if active else None
            else:
                left -= 1
                try:
                    r["state"] = self._state(r, end, indexed)
                except _Denied:
                    raise
                except ConnectError:
                    if not deep or time.monotonic() < end:
                        raise
                    r["state"] = None
            if r["state"] is None:
                unknown.add(tid)
            elif r["state"] == DONE:
                if stamp and self._stamp(r) == stamp:
                    self._finished[tid] = stamp
                r["state"] = rest_state(r["updated"])
        if deep:
            self._resume = resume
        rows = [r for r in rows if r["id"] not in unknown]
        self._pending = {k: v for k, v in self._pending.items() if k in keep}
        self._unverified = {k: v for k, v in self._unverified.items() if k in keep}
        self._working.intersection_update(keep)
        for r in rows:
            tid = r["id"]
            # A shorter panel read must not promote the old turn to a new
            # completion. Publish the baseline only after a successful scan.
            if "_baseline" in r:
                self._unverified[tid] = r.pop("_baseline")
            elif r["state"] != IDLE and not (r["state"] == WORKING and self._unverified.get(tid)):
                self._unverified.pop(tid, None)
            if r["state"] == NEEDS_YOU:
                self._pending[tid] = r.pop("_pending")
            else:
                self._pending.pop(tid, None)
            if r["state"] in (WORKING, NEEDS_YOU):
                self._working.add(tid)
            else:
                self._working.discard(tid)
        return ThreadList(rows, limit, partial=threads.partial or unknown)

    @staticmethod
    def _stamp(row):
        if row["_path"]:
            try:
                st = os.stat(row["_path"])
                return row["updated"], row["status"], st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns
            except OSError:
                pass

    @staticmethod
    def _live(srv, tid, timeout):
        thread = srv.call("thread/read", {"threadId": tid, "includeTurns": False}, timeout=timeout).get("thread") or {}
        if thread.get("id", tid) != tid:
            raise ConnectError("codex: inconsistent thread status")
        return thread.get("status") or {}

    @staticmethod
    def _ended_before(srv, tid, expected, latest, timeout):
        """A queued follow-up can finish before the next poll. Check the waiting turn itself, not just the newer one."""
        terminal = ("completed", "failed", "interrupted")
        if not isinstance(latest.get("id"), str) or not latest["id"].strip() or latest.get("status") not in terminal:
            return False
        try:
            turns = srv.call("thread/turns/list", {"threadId": tid, "limit": 10, "sortDirection": "desc",
                                                   "itemsView": "summary"}, timeout=timeout).get("data")
        except _Denied:
            raise
        except ConnectError:
            return False
        if not isinstance(turns, list):
            return False
        for i, turn in enumerate(turns):
            if not isinstance(turn, dict) or turn.get("status") not in terminal:
                return False
            if not i and (turn.get("id"), turn["status"]) != (latest["id"], latest["status"]):
                return False
            if turn.get("id") == expected:
                return True
        return False

    def _state(self, conv: dict, end: float, indexed: dict) -> Optional[str]:
        """An incomplete scan must not replace the watch's last good observation."""
        def remaining():
            left = end - time.monotonic()
            if left <= 0:
                raise ConnectError("codex: thread status check timed out")
            return left

        srv, tid = self._server(), conv["id"]
        timeout = remaining()
        try:
            turn = self._last_turn(srv, tid, timeout=timeout)
        except _Denied:
            raise
        except ConnectError:
            turn = {}                              # some servers refuse a summary during a live turn
        if indexed.get("type") == "active":
            return self._active_state(indexed, conv, turn or {})
        if turn is None and tid not in self._working and tid not in self._pending:
            return IDLE                            # an empty thread has not finished a job
        status = (turn or {}).get("status")
        ident = (turn or {}).get("id")
        if not isinstance(ident, str) or not ident.strip():
            ident = None
        current = None
        if tid in self._pending:
            # A stale index can still point at the completed turn before
            # this question. Check the live thread before clearing the wait.
            current = self._live(srv, tid, remaining())
            if current.get("type") == "active":
                return self._active_state(current, conv, turn or {})
            expected, _ = self._pending[tid]
            if not expected:
                # The question came and went before an in-progress ID was
                # available. Live idle can clear it, never prove it finished.
                if current.get("type") == "idle" and not current.get("activeFlags") and (
                        turn is None or status in ("completed", "failed", "interrupted")):
                    conv["_baseline"] = "" if turn is None else ident
                    return IDLE
                return None
            if current.get("type") not in ("idle", "notLoaded"):
                return None
            if ident != expected and not self._ended_before(srv, tid, expected, turn or {}, remaining()):
                return None
        if tid in self._unverified and status in ("completed", "failed", "interrupted"):
            # A short turn may finish between two polls. Learning the old
            # turn's ID late is not proof of a different one.
            baseline = self._unverified[tid]
            if baseline is None:
                conv["_baseline"] = ident
            if baseline is None or not ident or ident == baseline:
                return IDLE
            if status == "completed":
                current = self._live(srv, tid, remaining())
                if current.get("type") == "active":
                    return self._active_state(current, conv, turn)
                if current.get("type") not in ("idle", "notLoaded") or current.get("activeFlags"):
                    return None
        if status == "completed":
            return DONE                            # list() applies the freshness window after verifying the stamp
        if status in ("failed", "interrupted"):
            return IDLE
        if status == "inProgress":
            try:
                if time.time() - os.path.getmtime(conv.get("_path") or "") < 1800:
                    return WORKING
            except OSError:
                return WORKING
        if current is None:
            current = self._live(srv, tid, remaining())
        live = current.get("type")
        if live == "active":
            return self._active_state(current, conv, turn or {})
        if status == "inProgress" and live in ("idle", "notLoaded"):
            return IDLE                            # an abandoned rollout can stay inProgress indefinitely
        raise ConnectError("codex: incomplete thread status")

    def _last_turn(self, srv: AppServer, tid: str, full: bool = False, timeout: float = 30) -> Optional[dict]:
        r = srv.call("thread/turns/list", {"threadId": tid, "limit": 1, "sortDirection": "desc",
                                           "itemsView": "full" if full else "summary"},
                     timeout=timeout)
        data = r.get("data")
        if not isinstance(data, list) or data and not isinstance(data[0], dict):
            raise ConnectError("codex: incomplete turn summary")
        return data[0] if data else None

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        srv = self._server()
        need_turns = min(10, max(2, last // 4 + 1))
        r = srv.call("thread/turns/list", {"threadId": conv["id"], "limit": need_turns,
                                           "sortDirection": "desc", "itemsView": "full"},
                     timeout=45)
        turns = list(reversed(r.get("data", [])))  # chronological
        out: List[dict] = []
        of: list = []                              # which turn each of them belongs to, for answer()
        for index, turn in enumerate(turns):
            for it in turn.get("items", []):
                t = it.get("type")
                at = it.get("completedAtMs") or it.get("startedAtMs")
                if t == "userMessage":
                    text = "".join(x.get("text", "") for x in it.get("content", [])
                                   if x.get("type") == "text").strip() or "(no words, perhaps a picture)"     # it is a message all the same: what comes behind it answers that
                    if text:
                        who = parse_frame(text)
                        out.append({"role": "inbox" if who else "user", "text": strip_frame(text), "at": at, "sender": who,
                                    "client": it.get("clientId")})
                elif t == "agentMessage":
                    text = (it.get("text") or "").strip()
                    if text:
                        if not full and len(text) > 1500:
                            text = text[:1500] + " …"
                        out.append({"role": "agent", "text": text, "at": at, "sender": None})
                elif t == "commandExecution":
                    cmd = (it.get("command") or "")
                    if isinstance(cmd, list):
                        cmd = " ".join(str(c) for c in cmd)
                    first = cmd.splitlines()[0][:200] if cmd else "?"
                    text = "$ " + first
                    if full:
                        agg = (it.get("aggregatedOutput") or "").strip()
                        if agg:
                            text += "\n" + agg[:2000]
                    out.append({"role": "command", "text": text, "at": at, "sender": None})
                elif t in ("mcpToolCall", "collabToolCall", "dynamicToolCall", "webSearchCall"):
                    name = it.get("tool") or it.get("server") or t
                    out.append({"role": "tools", "text": f"({name})", "at": at, "sender": None})
                # reasoning / plan / fileChange etc. are skipped as noise
            # Separate rows can have missing or repeated IDs. Only equality within this read matters.
            of += [index] * (len(out) - len(of))
        # Some versions omit the cursor. A full page then leaves coverage unknown.
        older = r.get("nextCursor") or ("nextCursor" not in r and len(turns) >= need_turns)
        return History(out[-last:], clipped=older or 0 < last < len(out), turns=of[-last:])

    def marker(self, conv: dict):
        srv = self._server()
        try:
            th = srv.call("thread/read", {"threadId": conv["id"], "includeTurns": False},
                          timeout=30).get("thread", {})
        except _Denied:
            raise
        except ConnectError:
            th = {}
        lt = self._last_turn(srv, conv["id"])
        return (th.get("updatedAt"), (th.get("status") or {}).get("type"),
                (lt or {}).get("id"), (lt or {}).get("status"))

    def busy(self, conv: dict) -> bool:
        srv, tid = self._server(), conv["id"]
        try:
            turn = self._last_turn(srv, tid)
        except _Denied:
            raise
        except ConnectError:
            turn = {}                              # a failed read is not proof of an empty thread
        live = self._live(srv, tid, 20).get("type")
        if live == "active":
            return True                             # it runs in our own app-server
        if live not in ("idle", "notLoaded"):
            raise ConnectError("codex: incomplete thread status")
        if turn is None:
            return tid in self._working or tid in self._pending
        if turn.get("status") in ("completed", "failed", "interrupted"):
            expected, _ = self._pending.get(tid, (None, None))
            if tid not in self._pending:
                return False
            return not expected or turn.get("id") != expected and not self._ended_before(srv, tid, expected, turn, 20)
        if turn.get("status") != "inProgress":
            raise ConnectError("codex: incomplete turn status")
        if tid in self._pending:
            return True                             # an old file cannot clear a question
        try:                                        # a turn whose program was killed says "inProgress" for ever
            return time.time() - os.path.getmtime(conv.get("_path") or "") < 1800
        except OSError:
            return True

    # ------------------------------------------------------------------ writes

    def _queued(self, srv: AppServer, tid: str) -> int:
        return len(srv.call("thread/queue/list", {"threadId": tid}, timeout=20).get("data", []))

    def _wait_turn(self, srv: AppServer, tid: str, timeout: float = 3600.0, *, turn_id: Optional[str] = None) -> str:
        """Until the turn that runs in OUR app-server ends. It dies with this process, so whoever started it stays."""
        def result():
            # A second turn can finish before we wake. Only queue draining
            # lacks the specific turn ID returned by turn/start.
            ended = srv.turns.pop(tid, {})
            return ended.get(turn_id) if turn_id else next(reversed(ended.values()), None)

        end = time.time() + timeout
        while time.time() < end:
            with srv.ended:
                st = result()
                if st is None and srv.alive():
                    srv.ended.wait(2)
                    st = result()
            if st:
                return st
            if not srv.alive():
                raise ConnectError("codex: its helper closed while the agent was working")
            try:                                    # in case the event was missed
                turn = self._last_turn(srv, tid) or {}
            except _Denied:
                raise
            except ConnectError:
                continue
            if turn_id and turn.get("id") != turn_id:
                continue
            st = turn.get("status")
            if st in ("completed", "failed", "interrupted"):
                return st
        raise ConnectError("codex: still working after %.0f minutes" % (timeout / 60))

    def _let_go(self, srv: AppServer, tid: str) -> None:
        """Unload a thread we ran, so the desktop app is alone with it again."""
        try:
            srv.call("thread/unsubscribe", {"threadId": tid}, timeout=10)
        except ConnectError:
            pass

    def _drain(self, srv: AppServer, conv: dict) -> None:
        """See to it that a queued message is taken up. A program that has the thread loaded does that itself;
        if none does, load it here and stay until the turn is over."""
        tid = conv["id"]
        end = time.time() + (4 if self._argv or procs.pids("ChatGPT.exe", "Codex.exe") else 0)
        while True:
            if not self._queued(srv, tid):
                return
            if time.time() >= end:
                break
            time.sleep(.15)
        if self.busy(conv):
            return                                  # it comes after the turn that is running: that is what the queue is for
        srv.turns.pop(tid, None)
        srv.call("thread/resume", {"threadId": tid}, timeout=45)
        end = time.time() + 6
        while self._queued(srv, tid):
            if time.time() > end:
                raise ConnectError("codex: message queued but no server drained it (thread stuck in another client?)")
            time.sleep(.15)
        st = self._wait_turn(srv, tid)
        self._let_go(srv, tid)
        if st != "completed":
            raise ConnectError(f"codex: turn ended {st}: the message was delivered but the reply may be missing")

    def _check_question(self, srv, conv):
        # The index can flag a question before the turn summary arrives.
        # That is enough for an alert but not for delivery, even if the next
        # turn asks the same kind of question in the same conversation.
        expected = conv.get("_live_turn")
        if expected is None:
            raise ConnectError("I couldn't verify which Codex question is waiting. Nothing was sent.")
        tid = conv["id"]
        live = self._live(srv, tid, self.STATUS_SECONDS)
        turn = self._last_turn(srv, tid, timeout=self.STATUS_SECONDS) or {}
        current = turn.get("id")
        if (live.get("type") != "active" or self._questions(live) != tuple(k for k, _ in conv["_request"])
                or turn.get("status") != "inProgress" or not isinstance(current, str) or not current
                or hash(current) != expected):
            raise ConnectError("The Codex question changed. Nothing was sent.")

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, cancelled=None) -> dict:
        srv, mid = self._server(), str(uuid.uuid4())
        if conv.get("_request"):
            self._check_question(srv, conv)
        receipt = receipt_for(text, id=mid)
        params = {"threadId": conv["id"], "clientUserMessageId": mid, "input": _input(frame_text(text, sender, note))}
        _check_stop(cancelled)
        options = {"cancelled": cancelled} if cancelled is not None else {}
        srv.call("thread/queue/add", params, timeout=30, **options)
        if wait:
            self._drain(srv, conv)
        else:
            _later(receipt, self._drain, srv, conv)
        return receipt

    def landed(self, conv: dict, receipt: dict) -> str:
        if receipt.get("trouble"):
            raise ConnectError(receipt["trouble"])
        pos, _ = self._mine(conv, receipt)
        if pos >= 0:
            return "landed"
        return "queued" if self._queued(self._server(), conv["id"]) and self.busy(conv) else ""

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None) -> dict:
        _check_stop(cancelled)
        srv, cwd, mid = self._server(), cwd or os.getcwd(), str(uuid.uuid4())
        options = {"cancelled": cancelled} if cancelled is not None else {}

        def dispatch(method, params, timeout):
            _check_stop(cancelled)
            return srv.call(method, params, timeout=timeout, **options)

        params = {"cwd": cwd}
        if model:
            params["model"] = model
        th = dispatch("thread/start", params, 45).get("thread") or {}
        tid = th.get("id")
        if not tid:
            raise ConnectError("codex: thread/start returned no thread id")
        try:
            try:
                dispatch("thread/name/set", {"threadId": tid, "name": title or text.strip().splitlines()[0][:60]}, 20)
            except (_Denied, _Stopped):
                raise
            except ConnectError:
                pass
            conv = {"app": "codex", "id": tid, "title": title or text.strip()[:60], "status": "active", "state": WORKING,
                    "updated": time.time(), "steps": 0, "extra": cwd, "_path": th.get("path"),
                    "receipt": receipt_for(text, id=mid)}
            started = dispatch("turn/start", {"threadId": tid, "clientUserMessageId": mid,
                                              "input": _input(frame_text(text, sender, note))}, 45)
        except _Stopped:
            self._let_go(srv, tid)
            raise ConnectError("Stopped before sending the message. Codex opened a chat and may have set its title.") from None
        turn_id = (started.get("turn") or {}).get("id")
        if not isinstance(turn_id, str) or not turn_id:
            self._let_go(srv, tid)
            raise ConnectError("codex: turn/start returned no turn id")

        def see_through():
            # An interruption can be the user's Stop, even before any text.
            try:
                conv["status"] = self._wait_turn(srv, tid, turn_id=turn_id)
                conv["state"] = DONE if conv["status"] == "completed" else IDLE
            finally:
                self._let_go(srv, tid)
        if wait:
            see_through()
        else:
            _later(conv["receipt"], see_through)
        return conv

    def discard(self, conv: dict) -> None:
        self._server().call("thread/archive", {"threadId": conv["id"]}, timeout=30)


def _input(text: str) -> List[dict]:
    return [{"type": "text", "text": text, "text_elements": []}]


def _later(receipt: dict, what, *args) -> None:
    """Run on a thread; what goes wrong is kept in the receipt for whoever asks."""
    def run():
        try:
            what(*args)
        except ConnectError as e:
            receipt["trouble"] = str(e)
    threading.Thread(target=run, daemon=True).start()
