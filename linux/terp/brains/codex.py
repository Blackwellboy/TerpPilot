"""ChatGPT through the official `codex app-server`, on the plan the user signed in with: read-only sandbox, no tools, one thread for each conversation.

It talks JSON-RPC, one message a line. Codex keeps the sign-in; nothing of it passes through here.
"""
from __future__ import annotations

import base64
import os
import re
import threading
import time
from pathlib import Path
from typing import Callable

from .. import core
from . import program
from .program import Gone, Program, Refused

KEYS = ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN")            # never bill per call
OFF = ("plugins", "apps", "shell_tool", "unified_exec", "browser_use", "browser_use_external", "computer_use", "multi_agent", "in_app_browser", "image_generation", "goals", "sleep_tool", "view_image", "tool_suggest", "memories")
LESS = ("agents.enabled=false", "skills.include_instructions=false", "skills.bundled.enabled=false", "include_permissions_instructions=false", "include_environment_context=false",
        "include_apps_instructions=false", "include_collaboration_mode_instructions=false", "project_doc_max_bytes=0", "notify=[]")
FINE = {"userMessage", "agentMessage", "reasoning"}
OUT = "ChatGPT is signed out in Codex. Sign in under Settings, Brain, then ask me again."
AUTH = "Codex couldn't verify your ChatGPT sign-in. In Settings, Brain, choose ChatGPT and press Sign in if you're signed out."
AUTH_ERROR = re.compile(r"\b401\b|unauthori[sz]ed|token_(?:revoked|expired|invalidated)|invalidated oauth|not (?:logged|signed) in|signed out|sign in again|could not be refreshed", re.I)
BILLED = "Codex is signed in with a key, so this would be billed. Sign in with ChatGPT under Settings, Brain, then ask me again."
MISSING = "I couldn't find Codex. If it's not installed, install it first. Then run terppilot doctor."
AWAY = "ChatGPT cannot be reached. Is this computer online?"
BEST = dict(planner="gpt-6.2-sol", thinker="gpt-6.3-astra")


class ModelIssue(core.Down):
    """Only these fixed diagnoses may be included in a Doctor report."""
    guidance = {
        "unavailable": ("ChatGPT couldn't use this model.", "In Settings under Brain, clear Model for Best available or enter one your plan offers."),
        "empty": ("Codex listed no usable models.", "Update Codex or enter a model your ChatGPT plan offers in Settings under Brain."),
        "list": ("Codex couldn't list your models.", "Check your ChatGPT sign-in and update Codex, or enter a model in Settings under Brain."),
    }

    def __init__(self, code: str):
        self.code = code
        super().__init__(" ".join(self.guidance[code]))


def env(exe: str = "") -> dict[str, str]:
    return program.around(lambda k: k.upper() in KEYS, None, exe)


def servers() -> list[str]:
    """Tool servers the user set up in Codex, so that each can be switched off for this process only. Only their names are read."""
    try:
        text = (Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml").read_text("utf-8")
    except (OSError, ValueError):
        return []
    return list(dict.fromkeys(re.findall(r"""^\s*\[\s*mcp_servers\s*\.\s*("[^"\]]+"|'[^'\]]+'|[A-Za-z0-9_-]+)""", text, re.M)))


def down(why: str, model: str = "", kind: str = "") -> core.Down:
    has = lambda p: re.search(p, why, re.I)
    if re.search(r"policy|safety|cyber", kind, re.I):
        return Refused("ChatGPT turned that one down.")
    if issue := program.launch_problem(why, "Codex"):
        return issue
    if AUTH_ERROR.search(why):
        return core.Down(AUTH)
    if has(r"you've (?:hit|reached)|you have hit|usage limit|limit reached") or re.search(r"usageLimit", kind, re.I):
        return program.limit(why, "ChatGPT")
    if has(r"\b404\b|\b(?:unknown|invalid|unsupported|unavailable) model\b|model(?:_not_found|\b[^\n]{0,150}(?:not (?:found|supported|available|allowed|exist)|does not exist|do not have access))"):
        return ModelIssue("unavailable")
    if has(r"\b429\b"):
        return core.Down("ChatGPT says that is too much right now. Try again in a minute.")
    if re.search(r"contextWindow", kind, re.I):
        return core.Down("That was too much for ChatGPT to read at once.")
    # The CLI may include a workspace path. A folder containing "dns" isn't an outage.
    if has(r"waiting for network|lookup address|error sending request|connection failed|(?<![\w./\\-])dns(?![\w/\\-]|\.\w)"):
        return core.Down(AWAY)
    return core.Down("ChatGPT had a problem. Ask me once more. If it happens again, run terppilot doctor to check Codex.")


def available_model(reply: dict, role: str) -> str:
    """Prefer the model for this role, then the account's default, then its first usable model."""
    models = reply.get("data") if isinstance(reply, dict) else None
    first = default = ""
    if not isinstance(models, list):
        models = []
    for entry in models:
        if not isinstance(entry, dict) or entry.get("hidden") or not isinstance(entry.get("model"), str):
            continue
        name = entry["model"].strip()
        if not name or not name.isprintable():
            continue
        if name == BEST.get(role):
            return name
        if not default and entry.get("isDefault") is True:
            default = name
        first = first or name
    if not first:
        raise ModelIssue("empty")
    return default or first


class CodexBrain:
    ended = False
    room, sees, near, short = 48_000, True, False, True
    unknown: set[str] = set()                   # settings this Codex does not have: it is older or newer than the one these were written for
    patience, first, away = 60, 90, 8           # seconds without a word: in the middle of an answer, before it, and while it says that it finds no network

    def __init__(self, model: str, rules: str, effort: str = "low", web: bool = False, role: str = "planner", extra: list[str] | None = None):
        self._chosen = model.strip()
        self.name, self.rules, self.effort, self.web, self.role, self.extra = self._chosen, rules, effort or "low", web, role, extra or []
        self.fine = FINE | ({"webSearch"} if web else set())
        self.lock, self.busy = threading.RLock(), threading.Lock()
        self.p: Program | None = None
        self.thread = self.turn = None          # the conversation, and the answer in it that is not over yet
        self.n = self.stops = 0
        self.at = self.asked = self.again = False
        self.used: dict = {}

    # ---- the process ----

    def args(self, exe: str) -> list[str]:
        no = lambda c: c.split("=")[0] in self.unknown
        off = [x for n in servers() for x in ("-c", f"mcp_servers.{n}.enabled=false")] + [x for c in (*(f"features.{f}=false" for f in OFF), *LESS) if not no(c) for x in ("-c", c)]
        return [exe, "app-server", *off, "-c", f'web_search="{"live" if self.web else "disabled"}"', *self.extra]

    def _start(self, off) -> Program:
        with self.lock:
            if self.p and self.p.running:
                return self.p
            exe = program.find("codex")
            if not exe:
                raise core.Down(MISSING)
            try:
                p = self.p = Program(self.args(exe), env(exe))
            except OSError:
                raise core.Down("I couldn't start Codex. Check that codex --version works in a terminal, then run terppilot doctor.") from None
            self.thread = self.turn = None
        try:
            try:
                self._rpc(p, "initialize", dict(clientInfo=dict(name="terppilot", title="TerpPilot", version="1")), off)
            except Gone as e:
                new = {n if "." in n or n in {c.split("=")[0] for c in LESS} else "features." + n for n in re.findall(r"unknown (?:configuration field|feature(?: flag| key)?s?)[: ]*[`'\"]?([\w.]+)", str(e), re.I)} - self.unknown
                if not new and re.search(r"error: (?:invalid|unknown|failed to (?:parse|load))", str(e), re.I):
                    new = {c.split("=")[0] for c in LESS} - self.unknown        # it means something else by one of them, and does not say which
                if not new:
                    raise
                self.unknown |= new
                self._drop(p)
                return self._start(off)
            p.send(dict(jsonrpc="2.0", method="initialized"))
            self._check(p, off)
            if not self._chosen:  # A new Codex process can belong to a different account.
                try:
                    reply = self._rpc(p, "model/list", {}, off)
                except (Gone, core.Down):
                    raise ModelIssue("list") from None
                self.name = available_model(reply, self.role)
        except BaseException:
            self._drop(p)
            raise
        return p

    def _check(self, p: Program, off) -> None:
        """Only a ChatGPT sign-in, and nothing its agent could use."""
        account = self._rpc(p, "account/read", {}, off)
        who = account.get("account")
        kind = who.get("type") if isinstance(who, dict) else None
        if kind != "chatgpt":
            if kind == "apiKey":
                raise core.Down(BILLED)
            raise core.Down(OUT if "account" in account and who is None else AUTH)
        if any(s.get("tools") for s in self._rpc(p, "mcpServerStatus/list", {}, off).get("data") or []):
            raise core.Down("Codex still offers tools to its own agent. I will not use it like that.")

    def _open(self, p: Program, off) -> str:
        if self.again:
            self.thread, self.again = None, False
        if not self.thread:
            got = self._rpc(p, "thread/start", dict(model=self.name, cwd=str(program.nowhere()), approvalPolicy="never", sandbox="read-only", baseInstructions=self.rules, ephemeral=True), off)
            self.thread, self.asked = (got.get("thread") or {}).get("id"), False
            if not self.thread:
                raise core.Down("Codex did not start a conversation. Ask me once more.")
        return self.thread

    def _drop(self, p: Program) -> None:
        with self.lock:
            p.kill()
            if self.p is p:
                self.p = self.thread = self.turn = None

    def _rpc(self, p: Program, method: str, params: dict, off=lambda: False, seconds: float = 30) -> dict:
        self.n += 1
        mine, until = self.n, time.monotonic() + seconds
        p.send(dict(jsonrpc="2.0", id=mine, method=method, params=params), off)
        while True:
            m = p.next(until - time.monotonic())
            if off():
                raise core.Halt()
            if m is None:
                raise Gone(f"no answer to {method}")
            if "method" in m:
                self._aside(p, m)
            elif m.get("id") == mine:
                if e := m.get("error"):
                    raise down(str(e.get("message") if isinstance(e, dict) else e), self.name)
                return m.get("result") or {}

    def _aside(self, p: Program, m: dict) -> None:
        """What it says beside the answer. Whatever it asks permission for: always no."""
        if "id" in m:
            p.send(dict(jsonrpc="2.0", id=m["id"], error=dict(code=-32000, message="Not available.")))
        elif m.get("method") == "turn/completed" and ((m.get("params") or {}).get("turn") or {}).get("id") == self.turn:
            self.turn = None
        elif m.get("method") == "thread/tokenUsage/updated":
            u = ((m.get("params") or {}).get("tokenUsage") or {}).get("last") or {}
            self.used = dict(read=u.get("inputTokens", 0), cached=u.get("cachedInputTokens", 0), wrote=u.get("outputTokens", 0))

    # ---- for the rest of TerpPilot ----

    def warm(self) -> None:
        """Starts it and opens a conversation, which takes about half a second. Raises Down if ChatGPT cannot be used."""
        with self.busy:
            try:
                self._open(self._start(lambda: False), lambda: False)
            except Gone as e:
                raise down(str(e), self.name) from None

    def fresh(self) -> None:
        self.again = self.again or self.asked

    def stop(self) -> None:
        with self.lock:
            self.stops += 1
            p = self.p if self.at else None
        if p:
            p.wake()

    def close(self) -> None:
        self.stop()
        with self.lock:
            if self.p:
                self._drop(self.p)

    def ask(self, text: str, picture: bytes | None = None, on_text: Callable[[str], None] | None = None) -> str:
        mine = self.stops
        off = lambda: self.stops != mine
        with self.busy:
            if off():
                raise core.Halt()
            self.at, self.ended = True, False
            try:
                return self._ask(text, picture, on_text, off)
            except Gone as e:
                self.p and self._drop(self.p)
                if off():
                    raise core.Halt() from None
                raise down(str(e), self.name) from None
            finally:
                self.at = False

    def _ask(self, text, picture, on_text, off) -> str:
        p = self._start(off)
        until = time.monotonic() + 5
        while self.turn and not self.again:             # the end of the last answer, or of one that was stopped
            m = p.next(until - time.monotonic())
            if off():
                raise core.Halt()
            if m is None:
                self._drop(p)
                p = self._start(off)
            elif "method" in m:
                self._aside(p, m)
        self.turn = None
        thread = self._open(p, off)
        self.asked = True
        parts: list[dict] = [dict(type="text", text=text, text_elements=[])]
        if picture:
            parts.insert(0, dict(type="image", url=f"data:{program.kind_of(picture)};base64,{base64.b64encode(picture).decode()}"))
        # From here on an answer is on its way, so a stop has to wait for its name to end it.
        got = self._rpc(p, "turn/start", dict(threadId=thread, effort=self.effort, input=parts))
        self.turn = turn = (got.get("turn") or {}).get("id")
        out, last, heard, lost = [], "", time.monotonic(), 0.0
        while True:
            if off():
                try:
                    self.n += 1
                    p.send(dict(jsonrpc="2.0", id=self.n, method="turn/interrupt", params=dict(threadId=thread, turnId=turn)), seconds=1)
                except Gone:
                    self._drop(p)
                raise core.Halt()
            m, now = p.next(1), time.monotonic()
            if lost and now - lost > self.away:
                self._drop(p)
                raise core.Down(AWAY)
            if m is None:
                if now - heard > (self.patience if out else self.first):
                    self._drop(p)
                    raise core.Down("ChatGPT took too long to answer. Ask me once more.")
                continue
            method, params = m.get("method", ""), m.get("params") or {}
            if not method:
                continue
            item = params.get("item") or {}
            if "id" in m or params.get("turnId", turn) != turn or (params.get("turn") or {}).get("id", turn) != turn or params.get("threadId", thread) != thread:
                self._aside(p, m)
                continue
            if method == "error" and params.get("willRetry"):
                error = params.get("error") or {}
                if AUTH_ERROR.search(str(error.get("message") if isinstance(error, dict) else error)):
                    self._drop(p)
                    raise core.Down(AUTH)
                lost = lost or now                      # it would try for ever
                continue
            heard = now
            if method == "item/agentMessage/delta":
                lost = 0.0
                if d := params.get("delta"):
                    out.append(d)
                    if on_text and not off():
                        on_text(d)
            elif method == "item/started" and item.get("type") not in self.fine:
                self._drop(p)
                raise core.Down("Codex tried to use a tool of its own, so I stopped it.")
            elif method == "item/completed" and item.get("type") == "agentMessage":
                last = item.get("text") or ""
                if item.get("phase") == "final_answer":
                    if not last:
                        raise core.Down("ChatGPT gave no final answer. Ask me once more.")
                    self.ended = True
                    return last                         # programs of the user's own that Codex runs at the end may take seconds
            elif method == "turn/completed":
                self.turn = None
                over = params.get("turn") or {}
                if over.get("status") == "failed":
                    e = over.get("error") or {}
                    raise down(f"{e.get('message') or ''} {e.get('additionalDetails') or ''}", self.name, str(e.get("codexErrorInfo") or ""))
                if not (last or out):
                    raise core.Down("ChatGPT gave no answer. Ask me once more.")
                self.ended = over.get("status") == "completed"
                return last or "".join(out)
            else:
                self._aside(p, m)
