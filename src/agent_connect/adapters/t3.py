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

import hashlib
import http.client
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path, PureWindowsPath
from typing import Callable, List, Optional
from urllib.parse import quote

from .. import link_files, t3_tools
from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, NotOpen, ThreadList, frame_text, parse_frame,
                    receipt_for, rest_state, strip_frame, when)

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_PROTOCOL = "2"
_HOUR = 3600
_LIVE = {"preparing", "queued", "starting", "running", "waiting"}
_ID = re.compile(r"[\w:.-]{1,200}")
_MODEL = re.compile(r"[\w:./+\[\]-]{1,200}")       # "openai/gpt-oss-120b", "opus[1m]"
_TITLE = re.compile(r"\w[\w '-]{0,79}")
_HERMES = {"hermes", "hermesagent", "hermes-agent", "hermes_agent"}
_UNCERTAIN = "t3: I could not verify what T3 Code received. Check the thread before sending again"


class _NoGenerateTitle(ConnectError):
    """The command rejected this flag before trying to create a thread."""


def _home() -> str:
    return os.environ.get("T3CODE_HOME") or os.path.join(os.path.expanduser("~"), ".t3")


def _stamp(*parts) -> str:
    """Stable across Python processes. Only an equality check, never permission to operate."""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class T3Adapter(Adapter):
    name = "t3"
    client_receipts = True
    checks_dispatch = True
    checks_project = True
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self, home: Optional[str] = None):
        self._home = home or _home()
        self.can_read: Optional[Callable[[dict], bool]] = None
        self._lock = threading.Lock()
        self._denied = False
        self._session: Optional[dict] = None        # {"id", "token", "port", "pid", "ends"}
        self._last = (0.0, None)                    # when the threads were read, and they
        self._env = ("", "")                        # (server, the id its links have)

    # ------------------------------------------------------------------ the app

    def available(self) -> bool:
        return os.path.isfile(self._command())

    def _command(self) -> str:
        desktop = os.path.join(self._home, "bin", "t3.cmd" if os.name == "nt" else "t3")
        if os.name == "nt" and not os.path.isfile(desktop):
            standalone = os.path.join(self._home, "bin", "t3.exe")
            if os.path.isfile(standalone):
                return standalone
        return desktop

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

    def runtime_key(self) -> tuple:
        """Local identity for an in-flight choice, with no sign-in or session details."""
        now = self._runtime()
        return self._home, now["port"], now["pid"], now["version"]

    def _providers(self) -> dict:
        return self._settings()[0]

    def _settings(self) -> tuple:
        """One bounded read per snapshot. Keep no settings, paths or arguments in the rows."""
        try:
            data = link_files.read(Path(self._home) / "userdata" / "settings.json")
            if data is None:
                return {}, {}
            settings = json.loads(data.decode("utf-8-sig"), object_pairs_hook=t3_tools._unique, parse_constant=t3_tools._invalid_number)
            instances = t3_tools._child(settings, "providerInstances", {})
            if not isinstance(instances, dict):
                raise ValueError
            providers = {}
            for ident, entry in instances.items():
                key = ident.lower()
                if key in providers or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", ident) or not isinstance(entry, dict):
                    raise ValueError
                driver = t3_tools._child(entry, "driver", None)
                enabled = t3_tools._child(entry, "enabled", True)
                if not isinstance(driver, str) or not driver or type(enabled) is not bool:
                    raise ValueError
                hermes = False
                if driver == "acpRegistry":
                    config = t3_tools._child(entry, "config", {})
                    if t3_tools._child(config, "source", None) == "local":
                        path = t3_tools._child(config, "commandPath", None)
                        args = t3_tools._child(config, "commandArgs", [])
                        if t3_tools._local(path) or isinstance(path, str) and path.lower() in ("hermes.exe", "hermes-acp.exe"):
                            exe = PureWindowsPath(path).name.lower()
                            hermes = (exe == "hermes-acp.exe" and args == [] or exe == "hermes.exe" and args == ["acp"])
                providers[key] = (ident, enabled, hermes, _stamp(entry))
            projects = t3_tools._child(settings, "projectSettingsOverrides", {})
            if not isinstance(projects, dict):
                raise ValueError
            for project, override in projects.items():
                local = t3_tools._child(override, "providerInstances", {})
                if not isinstance(local, dict):
                    raise ValueError
                for ident, pref in local.items():
                    key = ident.lower()
                    enabled = t3_tools._child(pref, "enabled", None)
                    if enabled is None:
                        continue
                    configured, _, hermes, digest = providers.get(key, (ident, None, key in _HERMES, ""))
                    if configured != ident or type(enabled) is not bool or (project, key) in providers:
                        raise ValueError
                    providers[project, key] = (ident, enabled, hermes, digest)
            return providers, settings
        except (link_files.FileError, ValueError, RecursionError):
            raise ConnectError("t3: I could not verify the local provider settings") from None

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
            if args[0] == "thread":
                raise ConnectError(_UNCERTAIN) from None
            raise ConnectError("t3: its command did not answer in time")
        except OSError as e:
            raise ConnectError(f"t3: its command cannot be started ({e.__class__.__name__})")
        if r.returncode:
            if args[0] == "thread":
                if "--generate-title" in args and re.match(rb"(?i)\s*(?:error:\s*)?(?:unknown|unrecognized) (?:flag|option)[: ]+['\"]?--generate-title\b", r.stderr):
                    raise _NoGenerateTitle("t3: this version cannot generate a title")
                # A disconnect after dispatch must not queue another send for when the app opens.
                raise ConnectError(_UNCERTAIN)
            self._refused((r.stderr + b"\n" + r.stdout).decode("utf-8", "replace"))
        try:
            got = json.loads(r.stdout)
            if not isinstance(got, dict):
                raise ValueError
            return got
        except ValueError:
            if args[0] == "thread":
                raise ConnectError(_UNCERTAIN) from None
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
        return self._rows(self._shell(), self._providers(), limit)

    def _rows(self, s: dict, providers: dict, limit: int) -> List[dict]:
        threads = s.get("threads") if isinstance(s, dict) else None
        if not isinstance(threads, list):
            raise ConnectError("t3: incomplete thread list")
        ids = set()
        for t in threads:
            ident = t.get("id") if isinstance(t, dict) else None
            if not isinstance(ident, str) or not ident or ident in ids:
                raise ConnectError("t3: incomplete thread list")
            ids.add(ident)
        homes = {}
        for p in s.get("projects") or []:
            if p.get("deletedAt"):
                continue
            if p.get("id") in homes:
                raise ConnectError("t3: ambiguous project")
            homes[p.get("id")] = p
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
                    requests.add(_stamp(t["id"], request))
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
                         "place": home.get("title") or "", "by": self._by(t, providers, listing=True), "_binding": self._binding(t, providers, home),
                         "seen": seen, "pulls": pulls[t["id"]], "linked": sorted(linked[t["id"]]), "_project": t.get("projectId") or ""})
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
    def _instance(t, providers, who):
        return providers.get((t.get("projectId"), who), providers.get(who))

    @staticmethod
    def _by(t: dict, providers: dict, *, listing: bool = False) -> str:
        """A disabled instance still owns its history for privacy and panel labels."""
        ident = str((t.get("modelSelection") or {}).get("instanceId") or "")
        who = ident.lower()
        if entry := T3Adapter._instance(t, providers, who):
            configured, enabled, hermes, _ = entry
            if configured != ident or (not enabled and not listing):
                return ""
            if hermes:
                return "hermes"
            if who in _HERMES:
                return ""
        elif who in _HERMES:
            return "hermes"
        return next((name for start, name in (("claude", "claude"), ("codex", "codex"), ("antigravity", "agy"), ("grok", "grok")) if who.startswith(start)), who)

    def _provider_key(self, t: dict, providers: dict) -> str:
        model = t.get("modelSelection") or {}
        ident = str(model.get("instanceId") or "")
        return _stamp(str(self._home), ident, model.get("model"), self._instance(t, providers, ident.lower()))

    def _binding(self, t: dict, providers: dict, home: dict) -> list:
        """The destination survives a restart or generated title. A new question invalidates a send only."""
        ask = t.get("pendingRuntimeRequest")
        destination = _stamp(self._provider_key(t, providers), t["id"], t.get("createdAt"), t.get("projectId"),
                             home.get("title"), home.get("workspaceRoot"), t.get("worktreePath"))
        return [destination, _stamp(ask.get("id"), ask.get("kind"), ask.get("blocking"), ask.get("userOnly")) if ask else None]

    def _thread(self, conv: dict, *, writing: bool = False) -> dict:
        shell = self._shell()
        found = [t for t in shell.get("threads") or [] if t.get("id") == conv["id"]]
        if not found:
            raise ConnectError("t3: that thread is gone")
        if len(found) != 1:
            raise ConnectError("t3: that thread ID is ambiguous")
        live = found[0]
        homes = [p for p in shell.get("projects") or [] if p.get("id") == live.get("projectId") and not p.get("deletedAt")]
        if len(homes) != 1 or self._inside(live) or live.get("archivedAt") or live.get("deletedAt"):
            raise ConnectError("t3: that thread is no longer available")
        providers = self._providers()
        binding = self._binding(live, providers, homes[0])
        by = self._by(live, providers)
        title = " ".join(str(live.get("title") or "").split()) or "(untitled)"
        old = conv.get("_binding")
        if (not isinstance(old, list) or len(old) != 2 or old[0] != binding[0] or conv.get("app") != "t3"
                or conv.get("_project") != live.get("projectId") or conv.get("by") != by or not by
                or conv.get("place") != (homes[0].get("title") or "")
                or conv.get("extra") != (live.get("worktreePath") or homes[0].get("workspaceRoot") or "")
                or writing and old != binding
                or conv.get("title") != title and (writing or self.can_read is None)):
            raise ConnectError("t3: the thread or its question changed. Check it in T3 Code")
        if self.can_read and not self.can_read(dict(conv, title=title)):
            raise ConnectError("t3: this thread is private now")
        return live

    def marker(self, conv: dict):
        t = self._thread(conv)
        return t.get("updatedAt"), t.get("status"), t.get("visibleItemCount"), (t.get("pendingRuntimeRequest") or {}).get("id")

    def busy(self, conv: dict) -> bool:
        t = self._thread(conv)
        return self._works(t) or self._asks(t)

    def _transcript(self, conv: dict) -> list:
        self._thread(conv)
        body = self._get(f"/api/orchestration/threads/{quote(conv['id'], safe='')}/transcript")
        if body.get("threadId") != conv["id"] or not isinstance(body.get("items"), list):
            raise ConnectError("t3: I could not verify the transcript")
        self._thread(conv)  # A provider, project or privacy rule can change during the read.
        return body["items"]

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        out: List[dict] = []
        for x in self._transcript(conv):
            it = x.get("item") or {}
            m = self._entry(it, full)
            if m:
                out.append(dict(m, at=it.get("completedAt") or it.get("startedAt") or it.get("updatedAt")))
        return out[-last:]

    def _local_items(self, conv: dict):
        """Forked threads also show the parent's timeline. It cannot acknowledge a delivery here."""
        for x in self._transcript(conv):
            if not isinstance(x, dict) or not isinstance(x.get("item"), dict):
                raise ConnectError("t3: I could not verify the transcript")
            item = x["item"]
            if x.get("visibility") == "local" and x.get("sourceThreadId") == conv["id"] == item.get("threadId"):
                yield item

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """Find the local turn by native id, even after a restart or thousands of steps."""
        if not receipt.get("_destination") or (conv.get("_binding") or [None])[0] != receipt["_destination"]:
            raise ConnectError("t3: the original recipient cannot be verified")
        request, message = receipt.get("requestId"), receipt.get("id")
        if bool(request) == bool(message):
            raise ConnectError("t3: the original message cannot be verified")
        if msgs is None:
            msgs = []
            for item in self._local_items(conv):
                m = self._entry(item, True)
                if not m and item.get("type") == "user_message":
                    # Attachment-only messages also start a new turn.
                    m = dict(role="user", text="", client=item.get("messageId"))
                if m:
                    msgs.append(dict(m, _run=item.get("runId"),
                                     _question=item.get("requestId") if item["type"] == "user_input_request" else None))
        key, ident = ("_question", request) if request else ("client", message)
        matches = [i for i, m in enumerate(msgs) if m.get(key) == ident]
        if not matches:
            return -1, []  # A queued message may not be visible yet. Never fall back to its text.
        at = matches[0]
        run = msgs[at].get("_run")
        if len(matches) == 1 and run is None and receipt.get("runId"):
            return -1, []  # T3 can project a queued message before it has a run.
        if len(matches) != 1 or not isinstance(run, str) or not run.strip() or receipt.get("runId", run) != run:
            raise ConnectError("t3: I could not verify which run received the message")
        # Agents.after needs the next user boundary, but nothing written in reply to it.
        turn = [msgs[at]]
        for m in msgs[at + 1:]:
            if m["role"] in ("user", "inbox"):
                turn.append(m)
                break
            if m.get("_run") == run and not m.get("_question"):
                turn.append(m)
        return 0, turn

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
        if (a["done"] and not a["text"] and t.get("status") == "failed"
                and receipt.get("runId") and t.get("latestRunId") == receipt["runId"]):
            raise ConnectError("t3: it stopped with an error: " + str(t.get("lastError") or "it does not say which").strip()[:200].rstrip("."))
        return a

    # ------------------------------------------------------------------ writes

    def _question(self, conv: dict, ask: dict, text: str) -> tuple:
        """The CLI matches a fixed choice against the entire input. Only a verified choice can lose its frame."""
        reason = "t3: answer that question in T3 Code"
        matches = [it for it in self._local_items(conv) if it.get("requestId") == ask["id"]]
        if len(matches) != 1 or matches[0].get("type") != "user_input_request":
            raise ConnectError(reason)
        item = matches[0]
        run, questions = item.get("runId"), item.get("questions")
        if (not isinstance(run, str) or not run.strip() or item.get("status") not in ("pending", "waiting", "running")
                or item.get("questionAnswer") is not None or not isinstance(questions, list) or len(questions) != 1
                or not isinstance(questions[0], dict)):
            raise ConnectError(reason)
        question = questions[0]
        options = question.get("options")
        if (not question.get("id") or not question.get("question") or not isinstance(options, list)
                or type(question.get("allowCustomAnswer", True)) is not bool or type(question.get("multiSelect", False)) is not bool
                or question.get("multiSelect") and question.get("minSelections", 1) != 1):
            raise ConnectError(reason)
        # Like T3's messageAnswer: exact provider values win over trimmed labels.
        named = set()
        exact = False
        for option in options:
            label = option.get("label") if isinstance(option, dict) else None
            value = option.get("value", label) if isinstance(option, dict) else None
            if not isinstance(label, str) or not isinstance(value, str):
                raise ConnectError(reason)
            exact = exact or text == value
            if text.strip() in (label.strip(), value.strip()):
                named.add(value)
        if not text.strip() or (not exact and len(named) > 1) or (not named and question.get("allowCustomAnswer") is False):
            raise ConnectError(reason)
        return run, exact or bool(named)

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *,
             cancelled: Optional[Callable[[], bool]] = None) -> dict:
        self._runtime()                             # not open: said at once, and by its right name
        if not _ID.fullmatch(conv["id"]):
            raise ConnectError("t3: that is not the id of a thread or a project")
        # The CLI treats a pending question as the recipient of this text. Recheck it immediately before writing.
        live = self._thread(conv, writing=True)
        ask = dict(live.get("pendingRuntimeRequest") or {})  # Keep the verified id through the transcript read and dispatch.
        if ask.get("userOnly") or ask and (not isinstance(ask.get("id"), str) or not ask["id"].strip()):
            raise ConnectError("t3: the thread or its question changed. Check it in T3 Code")
        if ask and ask.get("kind") != "user_input":
            raise ConnectError("t3: handle that request in T3 Code")
        receipt = receipt_for(text, _destination=conv["_binding"][0])
        if cancelled and cancelled():
            raise ConnectError("Stopped, so nothing was sent.")
        wire = frame_text(text, sender, note)
        if ask:
            run, literal = self._question(conv, ask, text)
            if literal:
                wire = text
            current = self._thread(conv, writing=True)  # The request may have changed during the transcript read.
            if current.get("activeRunId") not in (None, run):
                raise ConnectError("t3: the question changed. Check it in T3 Code")
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
        got = self._t3("thread", "send", conv["id"], "-", text=wire, cancelled=cancelled)
        self._last = 0.0, None
        if got.get("threadId") != conv["id"]:
            raise ConnectError(_UNCERTAIN)
        if ask:
            if got.get("delivery") != "answered" or got.get("requestId") != ask["id"]:
                raise ConnectError(_UNCERTAIN)
            return dict(receipt, id=None, requestId=ask["id"], runId=run)
        if (got.get("delivery") not in ("queued", "started") or not isinstance(got.get("messageId"), str)
                or not got["messageId"].strip() or not isinstance(got.get("runId"), str) or not got["runId"].strip()):
            raise ConnectError(_UNCERTAIN)
        return dict(receipt, id=got["messageId"], runId=got["runId"])

    def projects(self, *, fresh: bool = False) -> List[dict]:
        """[{"id", "title", "folder"}]"""
        return self._projects(self._shell(0 if fresh else 5))

    @staticmethod
    def _projects(shell: dict) -> List[dict]:
        return [{"id": p["id"], "title": p.get("title") or "", "folder": p.get("workspaceRoot") or ""} for p in shell.get("projects") or []
                if p.get("id") and not p.get("deletedAt")]

    def launch_key(self, project: str, model: Optional[str] = None) -> tuple:
        """For approval: the actual provider family and a transient identity to recheck before launch."""
        return self._selection(project, model, self._shell())[1]

    @staticmethod
    def _preferred(settings, project, shell, want):
        """T3 0.1.18's projectSettings.ts. A stored null clears the default. Once
        folded, the old project row no longer controls the composer."""
        get = t3_tools._child
        try:
            local = get(get(settings, "projectSettingsOverrides", {}), project, {})
            folded = get(settings, "projectSettingsFolded", False)
            if type(folded) is not bool:
                raise ValueError
            row = next((p for p in shell.get("projects") or [] if p.get("id") == project and not p.get("deletedAt")), {})
            legacy = None if folded else row.get("defaultModelSelection")
            pick = get(local, "defaultModelSelection", legacy or get(settings, "defaultModelSelection", None))
            if pick is None:
                if not want and "defaultModelSelection" in local:
                    raise ConnectError("t3: Choose a model for this project in T3 Code first")
                return None, False
            ident, model = get(pick, "instanceId", None), get(pick, "model", None)
            if ident is None:
                ident = get(pick, "provider", None)
            if isinstance(model, str):
                model = model.strip()
            if not isinstance(ident, str) or not _ID.fullmatch(ident) or not isinstance(model, str) or not _MODEL.fullmatch(model):
                raise ValueError
            return dict(instanceId=ident, model=model, options=get(pick, "options", None)), (
                "defaultModelSelection" in local or not legacy or bool(get(settings, "fallbackModelSelection", None)))
        except ValueError:
            raise ConnectError("t3: I could not verify the project's model settings") from None

    @staticmethod
    def _visible(settings, pick):
        """Apply catalog visibility to the actual choice, including one from history."""
        get = t3_tools._child
        ident, model = pick["instanceId"], pick["model"]
        try:
            hidden = get(get(get(settings, "providerModelPreferences", {}), ident, {}), "hiddenModels", [])
            if not isinstance(hidden, list):
                raise ValueError
            if model in hidden:
                entry = get(get(settings, "providerInstances", {}), ident, {})
                custom = get(get(entry, "config", {}), "customModels", [])
                # A custom slug stays visible in T3 even if its catalog counterpart is hidden.
                if not isinstance(custom, list):
                    raise ValueError
                names = (item.get("slug") if isinstance(item, dict) else item for item in custom)
                if not any(isinstance(name, str) and name.strip() == model for name in names):
                    raise ConnectError("t3: choose a visible model for this project in T3 Code")
        except ValueError:
            raise ConnectError("t3: I could not verify which models are visible") from None

    def _selection(self, project: str, model: Optional[str], shell: dict) -> tuple:
        providers, settings = self._settings()
        default, pin = self._preferred(settings, project, shell, model)
        flags = self._model(project, model, shell, providers, default)
        pick = dict(instanceId=flags[1], model=flags[3]) if flags else default
        if not pick:
            raise ConnectError("t3: Choose a model for this project in T3 Code first")
        self._visible(settings, pick)
        selected = dict(projectId=project, modelSelection=pick)
        by = self._by(selected, providers)
        if not by:
            raise ConnectError("t3: the selected provider is disabled or could not be verified")
        options = None
        if default and (pick["instanceId"], pick["model"]) == (default["instanceId"], default["model"]):
            options = default["options"]
            # Keep settings out of process arguments. T3 applies its own options
            # when launched without flags. A usage fallback could redirect it.
            if options:
                if settings.get("fallbackModelSelection"):
                    raise ConnectError("t3: a fallback could switch models. Start this thread in T3 Code, then ask me to message it")
                flags = ()
            elif pin:
                flags = "--provider", pick["instanceId"], "--model", pick["model"]
        return flags, (by, self._provider_key(selected, providers), _stamp(options))

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled: Optional[Callable[[], bool]] = None,
            expected_project: Optional[dict] = None, expected_runtime: Optional[tuple] = None, expected_provider: Optional[tuple] = None) -> dict:
        """cwd: the folder of a project, or its id. model: "opus" or "codex", as he says it. Without a title T3 Code finds one itself, so that nothing of the text stands on the command line."""
        runtime = self.runtime_key() if expected_runtime is None else expected_runtime
        where = dict(expected_project) if expected_project is not None else None
        provider = expected_provider
        prior = set()
        receipt = receipt_for(text)
        name = " ".join(re.sub(r"[^\w '-]+", " ", (title or text.strip()).replace("\u2019", "'")).split())[:60].strip(" '-")
        told = frame_text(text, sender, note)

        def check():
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            if self.runtime_key() != runtime:
                raise ConnectError("t3: T3 Code restarted or changed. Choose the project again")

        def start(*more):
            nonlocal where, provider
            check()
            # One uncached snapshot for both the destination and the provider, including on the older CLI fallback.
            shell = self._shell()
            matches = [p for p in self._projects(shell) if cwd and (cwd == p["id"] or p["folder"] and
                       os.path.normcase(os.path.normpath(cwd)) == os.path.normcase(os.path.normpath(p["folder"])))]
            if not matches:
                raise ConnectError("t3: that folder is no project in T3 Code")
            if len(matches) != 1 or where is not None and where != matches[0]:
                raise ConnectError("t3: the project changed or is ambiguous. Choose it again")
            where = matches[0]
            pick, selected = self._selection(where["id"], model, shell)
            if provider is not None and selected != provider:
                raise ConnectError("t3: the provider or model changed. Choose it again")
            provider = selected
            prior.update(t.get("id") for t in shell.get("threads") or [])
            check()
            options = {"cancelled": cancelled} if cancelled is not None else {}
            return self._t3("thread", "start", where["id"], "-", *more, *pick, text=told, **options)

        if title and name:
            got = start("--title", name)
        else:                                       # with none at all it is called like the first line, and that is who it is from
            try:
                got = start("--title", "New thread", "--generate-title")
            except _NoGenerateTitle:
                got = start("--title", "New thread")
        self._last = 0.0, None
        ident, run = got.get("threadId"), got.get("runId")
        if (got.get("projectId") != where["id"] or not isinstance(ident, str) or not _ID.fullmatch(ident)
                or ident in prior or not isinstance(run, str) or not run.strip()):
            raise ConnectError(_UNCERTAIN)
        # The launch response names a run, not a message. Resolve the actual row and its first local message.
        # Losing the connection now is an uncertain write, never a reason to queue another launch.
        try:
            check()
            shell, providers = self._shell(), self._providers()
            threads = shell["threads"]
            live = next(t for t in threads if t["id"] == ident)
            if (live.get("projectId") != where["id"] or where not in self._projects(shell)
                    or self._provider_key(live, providers) != provider[1]):
                raise ConnectError(_UNCERTAIN)
            row = next(r for r in self._rows(shell, providers, len(threads)) if r["id"] == ident)
            messages = [it for it in self._local_items(row) if it.get("type") == "user_message" and it.get("runId") == run]
            if (len(messages) != 1 or messages[0].get("text") != told.strip()
                    or not isinstance(messages[0].get("messageId"), str) or not messages[0]["messageId"].strip()):
                raise ConnectError(_UNCERTAIN)
            check()
        except (ConnectError, StopIteration, KeyError, TypeError, AttributeError):
            raise ConnectError(_UNCERTAIN) from None
        receipt.update(id=messages[0]["messageId"], runId=run, _destination=row["_binding"][0])
        return dict(row, receipt=receipt)

    def _model(self, project: str, want: Optional[str], shell: dict, providers: dict, default: Optional[dict]) -> tuple:
        """Use the project default first, then the most recent matching local selection."""
        if not want and default:
            return ()
        asked = [w for w in re.findall(r"[a-z]+|\d+", (want or "").lower()) if w not in ("the", "a", "model", "latest", "newest", "code", "with", "t")]
        hermes = "hermes" in asked or "hermesagent" in asked
        if hermes:
            asked = [w for w in asked if w not in ("hermes", "hermesagent", "agent")]
        version = " ".join(w for w in asked if w.isdigit())             # "6.3" and "6" are that, and "3" or "3.6" is not

        def words(name):
            return re.findall(r"[a-z]+|\d+", name.lower())
        used = sorted((t for t in shell.get("threads") or [] if not self._inside(t) and t.get("modelSelection") and not t.get("deletedAt")),
                      key=lambda t: (t.get("projectId") == project, when(t.get("latestUserMessageAt")) or when(t.get("createdAt"))), reverse=True)
        if hermes and default:
            used.insert(0, {"projectId": project, "modelSelection": default})
        best = None
        for t in used:
            by = self._by(t, providers)
            if hermes and by != "hermes":
                continue
            pick = str(t["modelSelection"].get("instanceId") or ""), str(t["modelSelection"].get("model") or "")
            if not _ID.fullmatch(pick[0]) or not _MODEL.fullmatch(pick[1]) or best and pick[0] != best[0]:
                continue
            provider, model = words(pick[0]), words(pick[1])
            terms = provider + model
            if not all(w in terms or w == by for w in asked if not w.isdigit()):
                continue
            if version and not re.search(rf"(?<!\d )\b{version}\b", " ".join(terms)):
                continue
            best = best or pick
            # A provider alone means the last model. It can also qualify the model on either side.
            if not asked or asked == provider or asked == [by]:
                break
            for name in (model, words(pick[1].rsplit("/", 1)[-1])):
                if any(asked == prefix + name or asked == name + prefix for prefix in ([], provider, [by])):
                    return "--provider", pick[0], "--model", pick[1]
        if best:
            return "--provider", best[0], "--model", best[1]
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
        launcher = self._command()
        if not launcher.lower().endswith(".cmd"):
            return ""  # The standalone CLI is not the Electron window or a script.
        try:
            with open(launcher, encoding="utf-8", errors="replace") as fh:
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
