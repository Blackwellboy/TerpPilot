"""T3 Code adapter: the threads of the T3 Code app on this PC, whichever agent works in them.

Surface (surveyed + live-verified 2026-12-25, T3 Code 0.1.18-nightly.20261222):
- <home>/userdata/server-runtime.json says where its server listens ({origin, pid, port, serverVersion}).
  home = %T3CODE_HOME% or ~/.t3
- <home>/bin/t3.cmd is the app's own command, which the app writes and renews by itself.
- read: GET /api/orchestration/shell (every thread of every project, 12-30 ms) and .../threads/<id>/transcript.
  The command hands out a session for that which can only read and ends after an hour
  (`t3 auth session issue --scope orchestration:read`, 0.3 s). It is kept in memory, never on the disk, goes only to
  127.0.0.1, and is given back at the end. The app lists it under Settings, Sharing & access.
- write: `t3 thread send <thread> -` and `t3 thread start <project> -` (0.4 s). The text goes in through stdin and
  never stands on a command line. A busy thread gets it as its next turn; one that asked something takes it as the answer.
- open: the link t3code://threads/<environment>/<thread>, given to the app itself (0.3 s).
"""
from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import threading
import time
from typing import List, Optional
from urllib.parse import quote

from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, NotOpen, ThreadList, frame_text, parse_frame,
                    receipt_for, rest_state, strip_frame, when)

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_PROTOCOL = "2"
_HOUR = 3600
_LIVE = {"preparing", "queued", "starting", "running", "waiting"}
_ID = re.compile(r"[\w:.-]{1,200}")
_MODEL = re.compile(r"[\w:./+\[\]-]{1,200}")       # "openai/gpt-oss-120b", "opus[1m]"
_TITLE = re.compile(r"\w[\w '-]{0,79}")


def _home() -> str:
    return os.environ.get("T3CODE_HOME") or os.path.join(os.path.expanduser("~"), ".t3")


class T3Adapter(Adapter):
    name = "t3"
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self, home: Optional[str] = None):
        self._home = home or _home()
        self._lock = threading.Lock()
        self._denied = False
        self._session: Optional[dict] = None        # {"id", "token", "port", "pid", "ends"}
        self._last = (0.0, None)                    # when the threads were read, and they
        self._env = ("", "")                        # (server, the id its links have)

    # ------------------------------------------------------------------ the app

    def available(self) -> bool:
        return os.path.isfile(self._command())

    def _command(self) -> str:
        return os.path.join(self._home, "bin", "t3.cmd" if os.name == "nt" else "t3")

    def _check_access(self) -> None:
        if self._denied:
            # Hub passes only the message to horizon.sessions. "Permission denied" ends a standing watch.
            raise ConnectError("t3: permission denied. Restart TerpPilot to try again")

    def _runtime(self) -> dict:
        """Where its server listens right now."""
        self._check_access()
        try:
            with open(os.path.join(self._home, "userdata", "server-runtime.json"), encoding="utf-8") as fh:
                d = json.load(fh)
            port, pid = int(d["port"]), int(d.get("pid") or 0)
        except (OSError, ValueError, KeyError, TypeError):
            raise NotOpen("t3: T3 Code is not open")
        return {"port": port, "pid": pid, "version": str(d.get("serverVersion") or "")}

    def _t3(self, *args: str, text: Optional[str] = None, timeout: float = 30.0, cancelled=None) -> dict:
        """Its own command. Only ids, fixed words and a title of plain letters may stand on the line: a .cmd file reads % and & in it as orders."""
        self._check_access()
        if not self.available():
            raise ConnectError("t3: its command is not there yet. Open T3 Code once, so that it writes it")
        if any(not {"--model": _MODEL, "--title": _TITLE}.get(before, _ID).fullmatch(a) for before, a in zip(("", *args), args)):
            raise ConnectError("t3: that is not the id of a thread or a project")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "T3CODE_"))}
        env["T3CODE_HOME"] = self._home
        command = [self._command(), *args, "--json"]
        data = (text or "").encode("utf-8", "replace")       # bytes keep every newline intact
        if cancelled and cancelled():
            raise ConnectError("Stopped, so nothing was sent.")
        try:
            r = subprocess.run(command, input=data, capture_output=True,
                               env=env, cwd=self._home, timeout=timeout, creationflags=_NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise ConnectError("t3: its command did not answer in time")
        except OSError as e:
            raise ConnectError(f"t3: its command cannot be started ({e.__class__.__name__})")
        if r.returncode:
            self._refused((r.stderr + b"\n" + r.stdout).decode("utf-8", "replace"))
        try:
            return json.loads(r.stdout)
        except ValueError:
            raise ConnectError("t3: its command answered in a way I do not know")

    @staticmethod
    def _refused(said: str) -> None:
        said = [x.strip() for x in re.sub(r"\x1b\[[0-9;]*m", "", said).splitlines() if x.strip()]
        if any(re.search(r"(?i)unknown (?:subcommand|command|flag|option)|unrecognized", x) for x in said):
            raise ConnectError("t3: this T3 Code is too old for that. A newer version of it can do it")
        if any(re.search(r"(?i)not running|ECONNREFUSED|could not (?:reach|connect)|no running", x) for x in said):
            raise NotOpen("t3: T3 Code is not open")
        raise ConnectError("t3: " + (re.split(r"(?<=\w)\.(?:\s|$)", said[0])[0][:200] if said else "its command failed without a reason"))

    # ------------------------------------------------------------------ reads

    def _signed(self) -> dict:
        """The session that can only read. A new one before the old one ends, and when T3 Code was started again."""
        now = self._runtime()
        with self._lock:
            self._check_access()
            s = self._session
            if s and s["ends"] > time.time() + 60 and (s["port"], s["pid"]) == (now["port"], now["pid"]):
                return s
            got = self._t3("auth", "session", "issue", "--scope", "orchestration:read", "--ttl", "1h", "--label", "TerpPilot")
            if not got.get("token"):
                raise ConnectError("t3: it gave no access to its list of threads")
            self._session = dict(now, id=str(got.get("sessionId") or ""), token=str(got["token"]), ends=time.time() + _HOUR)
            return self._session

    def _ask(self, path: str, token: str = "", port: int = 0):
        """Only ever to this PC, whatever address the app is told to use for others."""
        c = http.client.HTTPConnection("127.0.0.1", port or self._runtime()["port"], timeout=10)
        try:
            c.request("GET", path, headers={"Accept": "application/json", "x-t3-orchestration-protocol": _PROTOCOL,
                                            **({"Authorization": "Bearer " + token} if token else {})})
            r = c.getresponse()
            return r.status, r.read()
        except (OSError, http.client.HTTPException) as e:
            if isinstance(e, TimeoutError):
                raise ConnectError("t3: it did not answer in time")
            raise NotOpen("t3: T3 Code is not open")        # the file stays behind when it is ended the hard way
        finally:
            c.close()

    def _get(self, path: str) -> dict:
        s = self._signed()
        status, body = self._ask(path, s["token"], s["port"])
        if status in (401, 403):
            # Access may have been revoked. Neither this request nor a background poll should issue another session.
            with self._lock:
                if self._session is s:
                    self._denied = True
                    self._session = dict(s, token="")       # keep the id for close()
                    self._last = 0.0, None
        self._check_access()
        if status == 404:
            raise ConnectError("t3: that thread is gone")
        if status == 400:
            raise ConnectError("t3: this version of T3 Code speaks differently from the one I know")
        if status != 200:
            raise ConnectError(f"t3: it answered with an error ({status})")
        try:
            return json.loads(body)
        except ValueError:
            raise ConnectError("t3: it answered in a way I do not know")

    def _shell(self, old: float = 0.0) -> dict:
        """Every project and thread. old: this many seconds old is new enough. 0 asks in any case."""
        self._check_access()
        at, got = self._last
        if got is None or not old or time.time() - at > old:
            got = self._get("/api/orchestration/shell")
            self._last = time.time(), got
        return got

    def doctor(self) -> dict:
        out = {"app": "t3", "command": self._command() if self.available() else "(none)", "running": False}
        out["version"], s = self._runtime()["version"], self._shell()
        out.update(running=True, threads=len(s.get("threads", [])), projects=len(s.get("projects", [])))
        return out

    @staticmethod
    def _inside(t: dict) -> bool:
        """A subagent or a side chat. T3 Code shows these within another thread and not in its list."""
        of = t.get("lineage") or {}
        return of.get("relationshipToParent") == "subagent" or of.get("sideChat") is True

    @staticmethod
    def _asks(t: dict) -> bool:
        ask = t.get("pendingRuntimeRequest")
        return bool(ask) and ask.get("blocking") is not False

    @staticmethod
    def _works(t: dict) -> bool:
        return t.get("status") in _LIVE or bool(t.get("activityRunStatus"))

    def _state(self, t: dict, stuck: bool = False) -> str:
        if self._asks(t) or stuck:
            return NEEDS_YOU
        if self._works(t):
            return WORKING
        if t.get("settledOverride") == "settled":
            return IDLE
        return NEEDS_YOU if t.get("hasActionableProposedPlan") else rest_state(t.get("latestRunCompletedAt"))

    def list(self, limit: int = 20) -> List[dict]:
        s = self._shell()
        threads = s.get("threads") if isinstance(s, dict) else None
        if not isinstance(threads, list):
            raise ConnectError("t3: incomplete thread list")
        ids = set()
        for t in threads:
            ident = t.get("id") if isinstance(t, dict) else None
            if not isinstance(ident, str) or not ident or ident in ids:
                raise ConnectError("t3: incomplete thread list")
            ids.add(ident)
        homes = {p.get("id"): p for p in s.get("projects") or []}
        all_ = [t for t in threads if not t.get("deletedAt") and not t.get("archivedAt")]
        # A helper's question belongs to its visible thread. Compare only
        # blocking request identities, independent of the shell's row order.
        stuck = {}
        for t in all_:
            if self._asks(t):
                root = t["lineage"].get("rootThreadId") if self._inside(t) else t["id"]
                requests = stuck.setdefault(root, set())
                request = t["pendingRuntimeRequest"].get("id")
                if isinstance(request, (str, int)) and request != "":
                    requests.add(hash((t["id"], request)))
        rows, pulls, linked = [], {}, {}        # linked: only their numbers, also of those that it has not looked at yet
        for t in all_:                          # what its subagent opened belongs to the thread itself. "in": where it was really found, for that one can be private
            found = [" ".join(str(x or "").split()) for x in (t.get("title"), (homes.get(t.get("projectId")) or {}).get("title"))]
            root = (t.get("lineage") or {}).get("rootThreadId") if self._inside(t) else t["id"]
            # Keep one number per link. A second link on a helper may still be
            # unsynced even when the root already has a snapshot for that number.
            linked.setdefault(root, []).extend(p["number"] for p in t.get("pullRequests") or []
                                               if p.get("source") != "stack-dismissed" and type(p.get("number")) is int)
            pulls.setdefault(root, []).extend(dict(p, _source=(t["id"], t.get("projectId")), **{"in": found}) for p in self._pulls(t))
        for t in all_:
            if self._inside(t):
                continue
            home = homes.get(t.get("projectId")) or {}
            said = t.get("latestVisibleMessage") or {}
            seen = max(when(t.get("lastVisitedAt")), when((t.get("opens") or {}).get("openedAt")))
            rows.append({"app": "t3", "id": t["id"], "title": " ".join(str(t.get("title") or "").split()) or "(untitled)",
                         "status": t.get("status") or "?", "state": self._state(t, t["id"] in stuck),
                         "updated": max(when(x) for x in (said.get("updatedAt"), t.get("latestUserMessageAt"), t.get("latestRunCompletedAt"), t.get("createdAt"))),
                         "steps": t.get("visibleItemCount") or 0, "extra": t.get("worktreePath") or home.get("workspaceRoot") or "",
                         "place": home.get("title") or "", "by": self._by(t), "seen": seen, "pulls": pulls[t["id"]], "linked": sorted(linked[t["id"]]), "_project": t.get("projectId") or ""})
            if requests := stuck.get(t["id"]):
                # Only current blockers, never a history or the original IDs.
                rows[-1]["_request"] = tuple(sorted(requests))
        rows.sort(key=lambda r: -r["updated"])
        return ThreadList(rows, limit)

    @staticmethod
    def _pulls(t: dict) -> List[dict]:
        """The pull requests that are linked to it, as T3 Code last saw them: it looks at an open one every one to five minutes. One it has not looked at yet is left out."""
        out, line = [], lambda x: " ".join(str(x or "").split())
        for p in t.get("pullRequests") or []:
            s = p.get("snapshot")
            if not s or type(p.get("number")) is not int or p.get("source") == "stack-dismissed":
                continue
            checks = s.get("checksState")
            out.append({"host": line(p.get("host")), "repo": line(p.get("repository")), "n": p["number"], "url": line(p.get("url")), "title": line(s.get("title")), "state": s.get("state") or "open", "draft": bool(s.get("isDraft")),
                        "checks": checks or "", "failed": [line(x) for x in (p.get("watch") or {}).get("failedChecks") or []] if checks == "failing" else [], "review": s.get("reviewDecision") or "",
                        "clash": s.get("mergeability") == "conflicting", "free": s.get("mergeability") == "mergeable", "behind": bool(s.get("rebaseRequired")),
                        "merged": when(s.get("mergedAt")), "closed": when(s.get("closedAt")), "at": when(s.get("syncedAt"))})
        return out

    @staticmethod
    def _by(t: dict) -> str:
        """Whose agent works in it, by the names used here."""
        who = str((t.get("modelSelection") or {}).get("instanceId") or "").lower()
        return next((name for start, name in (("claude", "claude"), ("codex", "codex"), ("antigravity", "agy"), ("grok", "grok")) if who.startswith(start)), who)

    def _thread(self, conv: dict, old: float = .3) -> dict:
        t = next((t for t in self._shell(old).get("threads") or [] if t.get("id") == conv["id"]), None)
        if t is None:
            raise ConnectError("t3: that thread is gone")
        return t

    def marker(self, conv: dict):
        t = self._thread(conv)
        return t.get("updatedAt"), t.get("status"), t.get("visibleItemCount"), (t.get("pendingRuntimeRequest") or {}).get("id")

    def busy(self, conv: dict) -> bool:
        t = self._thread(conv)
        return self._works(t) or self._asks(t)

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        out: List[dict] = []
        for x in self._get(f"/api/orchestration/threads/{quote(conv['id'], safe='')}/transcript").get("items") or []:
            it = x.get("item") or {}
            m = self._entry(it, full)
            if m:
                out.append(dict(m, at=it.get("completedAt") or it.get("startedAt") or it.get("updatedAt")))
        return out[-last:]

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """In all of it: a long job leaves thousands of steps behind his message."""
        return super()._mine(conv, receipt, self.read(conv, last=1_000_000, full=True) if msgs is None else msgs)

    @staticmethod
    def _entry(it: dict, full: bool) -> Optional[dict]:
        kind, text = it.get("type"), str(it.get("text") or "").strip()
        if kind == "user_message" and text:
            who = parse_frame(text) or ("another thread" if it.get("senderThreadId") else None)
            return {"role": "inbox" if who else "user", "text": strip_frame(text), "sender": who, "client": it.get("messageId")}
        if kind == "proposed_plan":
            text = str(it.get("markdown") or "").strip()
        if kind == "user_input_request":            # what it wants to know, as it would have written it
            text = " ".join(f"{q.get('question')}" + (f" ({', '.join(o.get('label') or '' for o in q['options'])})" if full and q.get("options") else "")
                            for q in it.get("questions") or [] if q.get("question"))
        if kind in ("assistant_message", "proposed_plan", "user_input_request") and text:
            return {"role": "agent", "text": text if full or len(text) <= 1500 else text[:1500] + " …", "sender": None}
        if kind == "command_execution" and it.get("input") and it.get("title") != "Workspace ready":
            text = "$ " + str(it["input"]).splitlines()[0][:200]
            if full and str(it.get("output") or "").strip():
                text += "\n" + str(it["output"]).strip()[:2000]
            return {"role": "command", "text": text, "sender": None}
        if kind == "approval_request":
            return {"role": "tools", "text": f"(wants an OK: {it.get('prompt') or it.get('reason') or it.get('requestKind') or 'a step'})"[:300], "sender": None}
        if kind in ("dynamic_tool", "file_change", "file_search", "web_search", "subagent"):
            return {"role": "tools", "text": f"({it.get('toolName') or it.get('title') or kind.replace('_', ' ')})"[:200], "sender": None}
        if kind == "error":
            return {"role": "event", "text": str((it.get("failure") or {}).get("message") or it.get("title") or "It stopped with an error"), "sender": None}
        return None                                 # reasoning, checkpoints and the like are noise here

    def answer(self, conv: dict, receipt: dict) -> dict:
        a = super().answer(conv, receipt)
        t = self._thread(conv)
        if a["done"] and not a["text"] and t.get("status") == "failed":
            raise ConnectError("t3: it stopped with an error: " + str(t.get("lastError") or "it does not say which").strip()[:200].rstrip("."))
        return a

    # ------------------------------------------------------------------ writes

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, cancelled=None) -> dict:
        self._runtime()                             # not open: said at once, and by its right name
        receipt = receipt_for(text)
        got = self._t3("thread", "send", conv["id"], "-", text=frame_text(text, sender, note), cancelled=cancelled)
        receipt["id"], self._last = got.get("messageId"), (0.0, None)
        return receipt

    def projects(self) -> List[dict]:
        """[{"id", "title", "folder"}]"""
        return [{"id": p["id"], "title": p.get("title") or "", "folder": p.get("workspaceRoot") or ""} for p in self._shell(5).get("projects") or []
                if p.get("id") and not p.get("deletedAt")]

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None) -> dict:
        """cwd: the folder of a project, or its id. model: "opus" or "codex", as he says it. Without a title T3 Code finds one itself, so that nothing of the text stands on the command line."""
        self._runtime()
        where = next((p for p in self.projects() if cwd and (cwd == p["id"] or p["folder"] and os.path.normcase(os.path.normpath(cwd)) == os.path.normcase(os.path.normpath(p["folder"])))), None)
        if not where:
            raise ConnectError("t3: that folder is no project in T3 Code")
        receipt = receipt_for(text)
        name = " ".join(re.sub(r"[^\w '-]+", " ", (title or text.strip()).replace("\u2019", "'")).split())[:60].strip(" '-")
        pick, told = self._model(where["id"], model), frame_text(text, sender, note)

        def start(*more):
            # Model lookup and an older command's rejection can both outlast Stop.
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            options = {"cancelled": cancelled} if cancelled is not None else {}
            return self._t3("thread", "start", where["id"], "-", *more, *pick, text=told, **options)

        if title and name:
            got = start("--title", name)
        else:                                       # with none at all it is called like the first line, and that is who it is from
            try:
                got = start("--title", "New thread", "--generate-title")
            except ConnectError as e:
                if "too old" not in str(e):
                    raise
                got = start("--title", "New thread")
        self._last = 0.0, None
        return {"app": "t3", "id": got["threadId"], "title": name or "(untitled)", "by": "", "status": "running", "state": WORKING, "updated": time.time(),
                "steps": 0, "extra": where["folder"], "place": where["title"], "seen": 0.0, "_project": where["id"], "receipt": receipt}

    def _model(self, project: str, want: Optional[str] = None) -> tuple:
        """A project without a model of its own wants one named: that of the thread he used last there, or else anywhere. want: one he asks for, out of those he has used."""
        s = self._shell(5)
        if not want and next((p for p in s.get("projects") or [] if p.get("id") == project), {}).get("defaultModelSelection"):
            return ()
        asked = [w for w in re.findall(r"[a-z]+|\d+", (want or "").lower()) if w not in ("the", "a", "model", "latest", "newest", "code", "with", "t")]
        version = " ".join(w for w in asked if w.isdigit())             # "6.3" and "6" are that, and "3" or "3.6" is not

        def fits(pick):
            pick = " ".join(re.findall(r"[a-z]+|\d+", " ".join(pick).lower()))
            return all(w in pick for w in asked if not w.isdigit()) and (not version or bool(re.search(rf"(?<!\d )\b{version}\b", pick)))
        used = sorted((t for t in s.get("threads") or [] if not self._inside(t) and t.get("modelSelection")),
                      key=lambda t: (t.get("projectId") == project, when(t.get("latestUserMessageAt")) or when(t.get("createdAt"))), reverse=True)
        for t in used:
            pick = str(t["modelSelection"].get("instanceId") or ""), str(t["modelSelection"].get("model") or "")
            if _ID.fullmatch(pick[0]) and _MODEL.fullmatch(pick[1]) and fits(pick):
                return "--provider", pick[0], "--model", pick[1]
        if want:
            raise ConnectError(f"t3: none of your threads there works with {want[:40]!r} yet, so I do not know its full name. Pick it once in T3 Code")
        return ()

    # ------------------------------------------------------------------ its window

    def show(self, conv: dict) -> None:
        """Opens this thread in the app's window, as a click on a link to it does."""
        now = self._runtime()
        if self._env[0] != f"{now['port']}/{now['pid']}":
            status, body = self._ask("/.well-known/t3/environment", port=now["port"])
            try:
                self._env = f"{now['port']}/{now['pid']}", str(json.loads(body)["environmentId"]) if status == 200 else ""
            except (ValueError, KeyError, TypeError):
                self._env = "", ""
        exe = self._window()
        if not self._env[1] or not exe or not _ID.fullmatch(conv["id"]) or not _ID.fullmatch(self._env[1]):
            raise ConnectError("t3: I cannot open a thread in this version")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("ELECTRON_")}
        env["T3CODE_HOME"] = self._home
        try:
            subprocess.Popen([exe, f"t3code://threads/{quote(self._env[1], safe='')}/{quote(conv['id'], safe='')}"], env=env, cwd=self._home, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        except OSError as e:
            raise ConnectError(f"t3: its window cannot be started ({e.__class__.__name__})")

    def _window(self) -> str:
        """The program that its command runs: the app itself. Its own link handler would be the last T3 Code that was installed, and that can be another one."""
        try:
            with open(self._command(), encoding="utf-8", errors="replace") as fh:
                exe = re.search(r'(?mi)^"([^"\r\n]+\.exe)" ', fh.read())
        except OSError:
            return ""
        return exe[1] if exe and os.path.isfile(exe[1]) else ""

    def close(self) -> None:
        s, self._session = self._session, None
        if not s or not _ID.fullmatch(s["id"]):
            return
        env = dict(os.environ, T3CODE_HOME=self._home)          # nobody waits for it: this program is closing
        try:
            subprocess.Popen([self._command(), "auth", "session", "revoke", s["id"]], env=env, cwd=self._home, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        except OSError:
            pass                                    # it ends by itself within the hour
