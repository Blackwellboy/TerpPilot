"""Claude adapter — Claude Code sessions (desktop Code tab / remote-control workers).

Surface (surveyed + live-verified 2026-12-08, Claude Code 2.1.280):
- discovery: ~/.claude/sessions/<pid>.json registry (status, messagingSocketPath,
  sessionId, cwd, procStart); validate the pid is a live claude.exe process.
- write: the session's cross-session messaging named pipe; auth frame carries the
  peerToken from ~/.claude/sessions/<pid>.<sha256(lowercased pipe path)>.key.
- read: transcript ~/.claude/projects/<cwd with non-alnum -> '-'>/<sessionId>.jsonl.
- busy: the registry `status` field (idle / busy / ...), live-updated.
- titles, and whether a finished session waits for its human: the desktop app's own record of each
  session, %APPDATA%/Claude/claude-code-sessions/**/local_<id>.json (title, postTurnSummary).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import glob
import hashlib
import json
import math
import os
import re
import time
import uuid
from typing import List, Optional

from .. import procs
from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, NotOpen, ThreadList, frame_text, parse_frame,
                    receipt_for, rest_state, strip_frame, when)

_TAIL_BYTES = 1_500_000
_ENVELOPE = re.compile(r'^<cross-session-message([^>]*)>\n(.*)\n</cross-session-message>\s*$', re.S)
_SLEEPS = 14 * 86400        # closed sessions older than this are not listed


def _config_dir() -> str:
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def _sessions_dir() -> str:
    return os.path.join(_config_dir(), "sessions")


def _projects_dir() -> str:
    return os.path.join(_config_dir(), "projects")


def _encode_cwd(cwd: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def _desktop_dir() -> str:
    return os.environ.get("CLAUDE_DESKTOP_SESSIONS") or os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~"), "Claude", "claude-code-sessions")


def _live_claude_pids(among) -> set:
    return {p for p in among if procs.is_running(p, "claude.exe")}


def _open_envelope(text: str):
    """(sender, body) of a cross-session message, else (None, text)."""
    m = _ENVELOPE.match(text)
    if not m:
        return None, text
    who = re.search(r'from-name="([^"]*)"', m.group(1)) or re.search(r'from="([^"]*)"', m.group(1))
    return who.group(1) if who else "another session", m.group(2)


def _tail_lines(path: str, max_bytes: int = _TAIL_BYTES) -> List[str]:
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        data = f.read().decode("utf-8", "replace")
    lines = data.split("\n")            # not splitlines: that also cuts at U+2028 and U+0085, which stand in JSON as they are
    if size > max_bytes and lines:
        lines = lines[1:]  # first line may be partial
    return History(lines, clipped=size > max_bytes)


class ClaudeAdapter(Adapter):
    name = "claude"
    verbs = ("ls", "read", "status", "send", "ask", "watch")

    def __init__(self):
        self._seen: dict = {}           # the desktop app's session files -> (mtime, record, read at)

    def available(self) -> bool:
        return os.path.isdir(_sessions_dir())

    def _records(self, *, verify=None) -> dict:
        """Cache the desktop list, but always reread a chat gaining a live process during approval."""
        out, now = {}, time.time()
        for f in (e for d in glob.glob(os.path.join(_desktop_dir(), "*", "*")) if os.path.isdir(d) for e in os.scandir(d)
                  if e.name.startswith("local_") and e.name.endswith(".json")):
            try:
                m, f = f.stat().st_mtime, f.path        # Windows hands the time over with the folder listing: no call per file
                old = self._seen.get(f)
                # They can be close to 1 MB and a working session rewrites its own all the time: every 5 s is enough.
                if not old or (old[0] != m and now - old[2] > 5) or (verify and old[1].get("sessionId") == verify):
                    d = {}
                    if now - m < _SLEEPS:
                        with open(f, encoding="utf-8") as fh:
                            d = json.load(fh)
                    self._seen[f] = (m, {k: d.get(k) for k in ("sessionId", "cliSessionId", "cwd", "title", "isArchived",
                                                              "lastActivityAt", "postTurnSummary")}, now)
            except (OSError, ValueError):
                continue
            r = self._seen[f][1]
            if r.get("sessionId") and not r["isArchived"]:
                if verify == r["sessionId"] and verify in out:
                    return {}                  # conflicting desktop records cannot prove a destination
                out[r["sessionId"]] = r
        return out

    def doctor(self) -> dict:
        entries = self._entries(alive_only=False)
        live = self._entries(alive_only=True)
        out = {"app": "claude", "running": bool(live) or live.partial, "config_dir": _config_dir(),
               "sessions_live": len(live), "sessions_total": len(entries)}
        if live.partial:
            out["partial"] = True
        return out

    # ------------------------------------------------------------------ registry

    def _entries(self, alive_only: bool = True) -> ThreadList:
        out, unreadable = [], set()
        folder = _sessions_dir()
        try:
            names = os.listdir(folder)  # glob would turn an access error into an empty list
        except FileNotFoundError:
            names = []
        except OSError as e:
            raise ConnectError("claude: could not list the session registry") from e
        for name in names:
            if not re.fullmatch(r"[0-9]+\.json", name, re.I):
                continue
            pid, f = int(name[:-5]), os.path.join(folder, name)
            try:
                with open(f, encoding="utf-8") as fh:
                    reg = json.load(fh)
            except (OSError, ValueError):
                reg = None
            if not isinstance(reg, dict) or not any(isinstance(reg.get(k), str) and reg[k].strip()
                                                    for k in ("sessionId", "hostSessionId", "name", "cwd")):
                unreadable.add(pid)
                continue
            reg["_pid"] = pid
            reg["_regfile"] = f
            out.append(reg)
        if alive_only:
            # A live session may be rewriting its registry. It can conceal a
            # second match. Stale files left by exited processes cannot.
            pids = _live_claude_pids({r["_pid"] for r in out} | unreadable)
            out = [r for r in out if r["_pid"] in pids]
            unreadable.intersection_update(pids)
        out.sort(key=lambda r: str(r.get("updatedAt") or ""), reverse=True)
        return ThreadList(out, len(out), partial=unreadable)

    def _transcript_path(self, reg: dict) -> str:
        return os.path.join(_projects_dir(), _encode_cwd(reg.get("cwd") or ""),
                            (reg.get("sessionId") or "") + ".jsonl")

    @staticmethod
    def _binding(reg: dict) -> list:
        # The fallback PID can have exactly the same digits as a real session ID.
        # An older registration may have only the process and its pipe.
        pipe = reg.get("messagingSocketPath") if not reg.get("sessionId") else None
        endpoint = hashlib.sha256(pipe.lower().encode()).hexdigest() if isinstance(pipe, str) and pipe else None
        return [bool(reg.get("sessionId")), reg.get("hostSessionId"), reg.get("procStart"), endpoint]

    def _conv(self, reg: dict, rec: Optional[dict] = None) -> dict:
        cwd, status, rec = reg.get("cwd") or "", reg.get("status") or "?", rec or {}
        # A host can start another CLI session before the desktop record
        # refreshes. Its title and last question belong to the same session.
        sid, folder = reg.get("sessionId"), rec.get("cwd")
        identified = isinstance(sid, str) and sid.strip()
        conflict = (rec.get("cliSessionId") and rec["cliSessionId"] != sid
                    or rec.get("sessionId") and rec["sessionId"] != reg.get("hostSessionId")
                    or folder and (not isinstance(folder, str) or not isinstance(cwd, str) or not cwd
                                   or os.path.normcase(os.path.normpath(folder)) != os.path.normcase(os.path.normpath(cwd))))
        if conflict or not identified or rec.get("cliSessionId") != sid:
            rec = {}
        changed = reg.get("statusUpdatedAt") or reg.get("updatedAt") or ""
        state = WORKING if status not in ("idle", "?", "blocked", "waiting") else \
            NEEDS_YOU if status in ("blocked", "waiting") else self._rest(rec, changed)
        # Process and folder labels remain useful for browsing. They cannot
        # identify the particular chat and task someone asked us to stop.
        title = rec.get("title") or reg.get("name")
        explicit = identified and not conflict and isinstance(title, str) and title.strip()
        return {"app": "claude", "id": sid or str(reg["_pid"]), "_binding": self._binding(reg),
                "title": title or os.path.basename(cwd.rstrip("\\/")) or "(unnamed)",
                "_stop_source": (reg.get("hostSessionId"), bool(rec.get("title"))) if explicit else None,
                "status": status, "state": state, "updated": reg.get("updatedAt") or "", "steps": 0, "extra": cwd,
                "kind": reg.get("entrypoint") or "", "_pid": reg["_pid"], "_regfile": reg["_regfile"]}

    @staticmethod
    def _rest(rec: dict, changed) -> str:
        """Not working. The app's own summary of the last turn says whether it stopped because it needs its human."""
        last = rec.get("postTurnSummary")
        if not isinstance(last, dict):
            last = {}
        if last.get("status_category") == "blocked" or last.get("needs_action") or last.get("asks_user"):
            return NEEDS_YOU
        return rest_state(changed)

    def _all(self) -> ThreadList:
        recs = self._records()
        live = self._entries()
        rows = [self._conv(r, recs.get(r.get("hostSessionId"))) for r in live]
        open_ = {r.get("hostSessionId") for r in live} | {r.get("sessionId") for r in live}
        # Compare eligible closed chats on one clock, before applying the limit.
        now, closed = time.time(), []
        for k, r in recs.items():
            sid = r.get("cliSessionId")
            if k in open_ or not isinstance(sid, str) or not sid.strip() or sid in open_:
                continue
            stamp = r.get("lastActivityAt")
            if isinstance(stamp, str) and re.fullmatch(r"[0-9]{10}(?:[0-9]{3})?", stamp):
                stamp = int(stamp)
            try:
                age = now - when(stamp)
            except (OSError, OverflowError, ValueError):  # one date out of range must not hide the other chats
                continue
            if math.isfinite(age) and age <= _SLEEPS:
                closed.append((age, k, r, stamp))
        for age, k, r, stamp in sorted(closed, key=lambda x: x[0]):
            rows.append({"app": "claude", "id": r["cliSessionId"], "title": r.get("title") or "(unnamed)", "status": "closed",
                         "state": self._rest(r, stamp) if age < 86400 else IDLE,
                         "updated": stamp, "steps": 0, "extra": r.get("cwd") or "", "kind": "claude-desktop",
                         "_pid": 0, "_regfile": "", "_binding": ["desktop", k] if r.get("title") else None})
        return ThreadList(rows, len(rows), partial=live.partial)

    def reopened(self, before: dict, live: dict) -> bool:
        """Only a desktop conversation can gain a process during approval.
        Keep the new process binding intact for both reads before dispatch."""
        binding = live.get("_binding")
        if (before.get("status") != "closed" or before.get("_pid") != 0 or not live.get("_pid")
                or live.get("status") == "closed" or not isinstance(binding, list) or len(binding) != 4
                or binding[0] is not True or not binding[2] or before.get("_binding") != ["desktop", binding[1]]):
            return False
        host, sid, cwd, title = binding[1], live["id"], live.get("extra"), live.get("title")
        if not all(isinstance(v, str) and v.strip() for v in (host, sid, cwd, title)):
            return False
        if not os.path.isabs(cwd) or not os.path.splitdrive(cwd)[0]:
            return False
        try:
            rec = self._records(verify=host).get(host) or {}
        except (OSError, ValueError, TypeError, AttributeError):
            return False
        return (rec.get("sessionId") == host and rec.get("cliSessionId") == sid == before.get("id")
                and rec.get("cwd") == cwd == before.get("extra") and rec.get("title") == title == before.get("title"))

    def list(self, limit: int = 20) -> List[dict]:
        rows = self._all()
        return ThreadList(rows, limit, partial=getattr(rows, "partial", False))

    def resolve(self, ident: str) -> dict:
        try:
            return super().resolve(ident)
        except ConnectError:
            hit = [r for r in self._all() if ident.isdigit() and str(r["_pid"]) == ident
                   or len(ident) > 3 and ident.lower() in (r.get("extra") or "").lower()]
            if len(hit) != 1:
                raise
            return hit[0]

    def _reg(self, conv: dict) -> dict:
        if not conv.get("_pid"):
            return {"cwd": conv.get("extra"), "sessionId": conv["id"], "status": "idle", "_pid": 0}
        try:
            with open(conv["_regfile"], encoding="utf-8") as fh:
                reg = json.load(fh)
            if (reg.get("sessionId") or str(conv["_pid"])) != conv["id"]:
                raise ConnectError("claude: that session changed")
            reg["_pid"] = conv["_pid"]
            if conv.get("_in_project"):
                source = conv.get("_stop_source")
                if (not source or not reg.get("sessionId") or self._binding(reg) != conv.get("_binding")
                        or (reg.get("cwd") or "") != conv.get("extra") or reg.get("status") != conv.get("status")
                        or (reg.get("updatedAt") or "") != conv.get("updated")
                        or not source[1] and reg.get("name") != conv.get("title")):
                    raise ConnectError("claude: the project session changed")
            return reg
        except (OSError, ValueError) as e:
            raise NotOpen(f"claude: that session is closed now ({e.__class__.__name__})")

    # ------------------------------------------------------------------ read / status

    def read(self, conv: dict, last: int = 20, full: bool = False, tail: int = _TAIL_BYTES) -> List[dict]:
        reg = self._reg(conv)
        path = self._transcript_path(reg)
        if not os.path.isfile(path):
            raise ConnectError(f"claude: transcript missing: {path}")
        out: List[dict] = []
        lines = _tail_lines(path, tail)
        clipped = getattr(lines, "clipped", False)
        for line in lines:
            try:
                d = json.loads(line)
            except ValueError:
                clipped |= bool(line.strip())
                continue
            t = d.get("type")
            if t == "user":
                msg = d.get("message") or {}
                content = msg.get("content")
                if isinstance(content, list):
                    kinds = {b.get("type") for b in content if isinstance(b, dict)}
                    if kinds and kinds <= {"tool_result"}:
                        continue  # tool results are noise here
                    text = " ".join(b.get("text", "") for b in content
                                    if isinstance(b, dict) and b.get("type") == "text").strip()
                else:
                    text = (content or "").strip() if isinstance(content, str) else ""
                if not text:
                    continue
                origin = d.get("origin") or {}
                kind = origin.get("kind")
                # Claude wraps peer mail in a note of its own to the agent; `origin.body` is the bare message.
                who, body = _open_envelope(origin.get("body") or text)
                if kind == "peer" or who:
                    role, sender, text = "inbox", origin.get("name") or who or origin.get("from"), strip_frame(body)
                elif kind == "task-notification":
                    role, sender = "system", None
                else:
                    role, sender = "user", None
                out.append({"role": role, "text": text, "at": d.get("timestamp") or "",
                            "sender": sender, "client": origin.get("msg_id")})
            elif t == "assistant":
                msg = d.get("message") or {}
                texts, tools = [], []
                for b in msg.get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        texts.append(b.get("text", ""))
                    elif b.get("type") == "tool_use":
                        tools.append(b.get("name") or "?")
                text = "\n".join(x for x in texts if x).strip()
                if not text and not tools:
                    continue
                if not full and len(text) > 1500:
                    text = text[:1500] + " …"
                role = "agent" if text else "tools"
                if tools:
                    text = (text + "  " if text else "") + "(" + ", ".join(tools) + ")"
                out.append({"role": role, "text": text, "at": d.get("timestamp") or "",
                            "sender": None})
        return History(out[-last:], clipped=clipped or 0 < last < len(out))

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """The pictures and long outputs of its work can push our message out of the part that is read. Once it is through, all is read that came since we sent it."""
        pos, msgs = super()._mine(conv, receipt, msgs)
        if pos < 0 and receipt.get("size") is not None and not self.busy(conv):
            more = self._size(conv) - receipt["size"] + 1       # with the line end before it, because the first line is dropped
            if more > _TAIL_BYTES:
                return super()._mine(conv, receipt, self.read(conv, last=1_000_000, full=True, tail=more))
        return pos, msgs

    def _send_reg(self, conv: dict) -> dict:
        try:
            reg = self._reg(conv)
        except NotOpen:
            if not conv.get("_reopened"):
                raise
            # The queue cannot carry the desktop and workspace proof forward.
            raise ConnectError("claude: that session changed before I could send the message") from None
        if ((reg.get("sessionId") or str(conv["_pid"])) != conv["id"]
                or conv.get("_reopened") and (reg.get("cwd") != conv["extra"] or reg.get("status") == "closed")
                or "_binding" in conv and self._binding(reg) != conv["_binding"]):
            # NotOpen would queue an ordinary message for a later retry.
            raise ConnectError("claude: that session changed before I could send the message")
        if conv.get("_targeted_stop"):
            source = conv.get("_stop_source")
            if (not source or reg.get("sessionId") != conv["id"] or reg.get("hostSessionId") != source[0]
                    or (reg.get("cwd") or "") != conv["extra"] or not source[1] and reg.get("name") != conv["title"]
                    or reg.get("status") in (None, "", "idle", "?", "blocked", "waiting", "closed")):
                raise ConnectError("claude: that session changed before I could send the message")
        return reg

    def _size(self, conv: dict, *, expected_pipe=None) -> int:
        # Only the transcript size is optional. A failed identity check
        # while preparing a message must prevent the pipe write.
        reg = self._send_reg(conv) if expected_pipe else self._reg(conv)
        if expected_pipe and reg.get("messagingSocketPath") != expected_pipe:
            raise ConnectError("claude: that session changed before I could send the message")
        try:
            return os.path.getsize(self._transcript_path(reg))
        except OSError:
            return 0

    def marker(self, conv: dict):
        reg = self._reg(conv)
        path = self._transcript_path(reg)
        try:
            st = os.stat(path)
            size, mtime = st.st_size, st.st_mtime
        except OSError:
            size, mtime = 0, 0
        return (reg.get("status"), size, mtime)

    def busy(self, conv: dict) -> bool:
        return (self._reg(conv).get("status") or "idle") != "idle"

    # ------------------------------------------------------------------ write

    def landed(self, conv: dict, receipt: dict) -> str:
        """A session that skips its permission prompts keeps mail from a sender that has none of its own
        until its human lets it in. That is Claude's safeguard: report it, never talk round it."""
        # A new session has no transcript before its first message is taken up, and that may be this one.
        if not os.path.isfile(self._transcript_path(self._reg(conv))):
            return ""
        return super().landed(conv, receipt) or ("held" if time.time() - receipt["at"] > 8 else "")

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, cancelled=None) -> dict:
        if not conv.get("_pid"):
            raise NotOpen("claude: that session is closed. Open it in Claude once, then it can be reached")
        reg = self._send_reg(conv)
        pipe = reg.get("messagingSocketPath")
        if not pipe:
            raise ConnectError("claude: session has no messagingSocketPath (old CLI version?)")
        key_name = f"{conv['_pid']}.{hashlib.sha256(pipe.lower().encode()).hexdigest()}.key"
        key_path = os.path.join(_sessions_dir(), key_name)
        try:
            with open(key_path, encoding="utf-8") as fh:
                token = json.load(fh)["peerToken"]
        except (OSError, ValueError, KeyError) as e:
            raise ConnectError(f"claude: cannot read pipe auth key ({key_name}): {e}")
        # Claude's own envelope. `from` must be an address it can reply to, and this program has none, so it
        # gives only its name. It asserts no permission mode either, because it has none.
        name = re.sub(r'["<>\r\n]+', "", sender or "agent-connect")
        body = (frame_text(text, name, note) if note else text).replace("</cross-session-message", "<\\/cross-session-message")
        size = self._size(conv, expected_pipe=pipe)
        receipt = receipt_for(text, id=str(uuid.uuid4()), size=size)
        frames = [
            json.dumps({"type": "auth", "token": token}),
            json.dumps({"msgV": 1, "msg_id": receipt["id"], "type": "user", "priority": "next",
                        "message": {"role": "user", "content":
                                    f'<cross-session-message from-name="{name}">\n{body}\n</cross-session-message>'}}),
        ]
        # CRT file objects can't do concurrent read+write on a pipe handle
        # (errno 22) and close() hangs while a read is blocked — so use raw Win32:
        # WriteFile for the frames, then non-blocking PeekNamedPipe to detect the
        # fast close a bad auth frame triggers (~50 ms). No ack bytes ever arrive
        # on success, so absence of a fast close = accepted.
        if cancelled and cancelled():
            raise ConnectError("Stopped, so nothing was sent.")
        k32 = ctypes.windll.kernel32
        INVALID = ctypes.c_void_p(-1).value
        k32.CreateFileW.restype = ctypes.c_void_p
        h = k32.CreateFileW(pipe, 0xC0000000, 0, None, 3, 0, None)  # GENERIC_READ|WRITE, OPEN_EXISTING
        if h in (None, INVALID):
            raise ConnectError(f"claude: cannot open session pipe: "
                               f"GetLastError={k32.GetLastError()}")
        try:
            for line in frames:
                # Opening the connection and sending the first frame can both block.
                if cancelled and cancelled():
                    raise ConnectError("Stopped, so nothing was sent.")
                data = line.encode() + b"\n"
                off = 0
                while off < len(data):
                    written = ctypes.wintypes.DWORD()
                    if not k32.WriteFile(ctypes.c_void_p(h), data[off:], len(data) - off,
                                         ctypes.byref(written), None):
                        raise ConnectError(f"claude: pipe write failed: "
                                           f"GetLastError={k32.GetLastError()}")
                    off += written.value
            deadline = time.time() + .25         # a refused token closes the pipe within about 50 ms
            while time.time() < deadline:
                avail = ctypes.wintypes.DWORD()
                if not k32.PeekNamedPipe(ctypes.c_void_p(h), None, 0, None,
                                         ctypes.byref(avail), None):
                    err = k32.GetLastError()
                    if err in (109, 232):  # ERROR_BROKEN_PIPE / ERROR_NO_DATA
                        raise ConnectError("claude: pipe closed immediately — auth token "
                                           "rejected (session restarted?)")
                    break
                time.sleep(.02)
        finally:
            k32.CloseHandle(ctypes.c_void_p(h))
        return receipt
