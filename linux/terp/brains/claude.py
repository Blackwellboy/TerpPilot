"""Claude through the official `claude` program, on the plan the user signed in with. One long-lived process for each conversation, with every tool removed.

What was found out about it (version 2.1.358, against a service that writes down what it is sent, see lab/claude_wire.py):
  - "@/some/file" in a question makes it read that file and send it along, also with no tools. A window or a web page can say that, so it is switched off
    twice: by CLAUDE_CODE_DISABLE_ATTACHMENTS and by a rule against reading.
  - A question that begins with "/" is taken for a command, also with --disable-slash-commands. So none begins with it.
  - An interrupt ends an answer within milliseconds, and the conversation goes on afterwards.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import threading
import time
from typing import Callable

from .. import core
from . import program
from .program import Gone, Program, Refused

KEEP = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN"}
ADD = dict(MAX_THINKING_TOKENS="0", CLAUDE_CODE_MAX_RETRIES="2", CLAUDE_CODE_DISABLE_ATTACHMENTS="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_SAFE_MODE="1",
           CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1")
CLOSED = json.dumps(dict(permissions=dict(deny=["Read", "Edit", "Write", "Bash", "Glob", "Grep", "WebFetch"]), disableAllHooks=True))
OUT = "Claude Code couldn't verify your sign-in. In Settings, Brain, choose Claude and press Sign in if you're signed out."
MISSING = "I couldn't find Claude Code. If it's not installed, install it first. Then run terppilot doctor."


def env(exe: str = "") -> dict[str, str]:
    """It uses the plan it is signed in with, never a key that is billed, and nothing of a Claude Code that TerpPilot may have been started from."""
    return program.around(lambda k: k.startswith(("CLAUDE", "ANTHROPIC")) and k not in KEEP, ADD, exe)


def down(why: str, model: str = "", status: int | None = None) -> core.Down:
    """What went wrong, for the user."""
    has = lambda p: re.search(p, why, re.I)
    if has(r"/legal/aup|safeguards flagged|can't help with this"):
        return Refused("Claude turned that one down.")
    if issue := program.launch_problem(why, "Claude Code"):
        return issue
    if status == 401 or has(r"\b401\b|/login|not logged in|signed out|oauth token|authentication_error|failed to authenticate|invalid api key"):
        return core.Down(OUT)
    if has(r"you've (?:hit|reached)|you have hit|(?:you're|your org is) out of|usage limit|limit reached"):
        return program.limit(why, "Claude")
    if status == 402 or has(r"credit balance"):
        return core.Down("The Claude account that is signed in has no credit left.")
    if status == 403:
        return core.Down("Claude does not allow that with the account that is signed in.")
    if status == 404 or has(r"issue with the selected model"):
        return core.Down(f"Claude has no model called {model}, or your plan does not include it. Choose another in Settings.")
    if status == 429:
        return core.Down("Claude says that is too much right now. Try again in a minute.")
    if status == 413 or has(r"prompt is too long|request too large"):
        return core.Down("That was too much for Claude to read at once.")
    if status and status >= 500 or has(r"overloaded"):
        return core.Down("Claude has a problem on its side right now. Try again in a minute.")
    if has(r"connection (?:refused|error|reset)|unable to connect|ECONN|ENOTFOUND|EAI_AGAIN|ETIMEDOUT|network|getaddrinfo|fetch failed|timed out"):
        return core.Down("Claude cannot be reached. Is this computer online?")
    if has(r"unknown option"):
        return core.Down("This Claude Code is too old for TerpPilot. Run claude update in a terminal, then ask me again.")
    return core.Down("Claude stopped working on that. Ask me once more. If it happens again, run terppilot doctor to check Claude Code.")


class Talk(Program):
    """One process with one conversation in it."""
    asked = False                       # has it been asked anything?
    owed = 0                            # answers whose end it has not reported yet
    told = heard = 0                    # how often it was told to stop, and how often it said that it did


class ClaudeBrain:
    room, sees, near, short = 48_000, True, False, True         # short: it writes its steps in short lines, see prompts.PLANNER_BRIEF
    patience, first = 60, 90                                    # seconds without a word, in the middle of an answer and before it
    ended = False

    def __init__(self, model: str, rules: str, effort: str = "low", web: bool = False, add: dict[str, str] | None = None):
        self.name, self.rules, self.effort, self.web, self.add = model, rules, effort or "low", web, add or {}
        self.lock, self.busy = threading.RLock(), threading.Lock()
        self.p: Talk | None = None
        self.spare: Talk | None = None
        self.stops, self.at = 0, 0                              # how often stop() was called, and whether a question is being answered
        self.used: dict = {}                                    # tokens of the last answer: read, cached, wrote

    # ---- the process ----

    def _paper(self) -> str:
        """Its rules are in a file: on a command line everybody on this computer could read them, and they may hold what TerpPilot remembers."""
        text = self.rules.encode()
        at = core.runtime() / f"rules-{hashlib.sha256(text).hexdigest()[:16]}.txt"
        if not at.exists() or at.read_bytes() != text:
            fresh = at.with_suffix(f".{os.getpid()}-{threading.get_ident()}")
            with open(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(text)
            fresh.replace(at)
        return str(at)

    def args(self, exe: str) -> list[str]:
        tools = "WebSearch" if self.web else ""
        return [exe, "-p", "--model", self.name, "--effort", self.effort, "--input-format", "stream-json", "--output-format", "stream-json", "--include-partial-messages", "--verbose",
                "--tools", tools, *(["--allowedTools", tools] if tools else []), "--setting-sources", "", "--settings", CLOSED, "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                "--system-prompt-file", self._paper()]

    def _make(self) -> Talk:
        exe = program.find("claude")
        if not exe:
            raise core.Down(MISSING)
        try:
            return Talk(self.args(exe), env(exe) | self.add)
        except OSError:
            raise core.Down("I couldn't start Claude Code. Check that claude --version works in a terminal, then run terppilot doctor.") from None

    def _ready(self) -> Talk:
        with self.lock:
            if not (self.p and self.p.running):
                self.p, self.spare = self.spare if self.spare and self.spare.running else self._make(), None
            return self.p

    def _drop(self, p: Talk) -> None:
        with self.lock:
            p.kill()
            if self.p is p:
                self.p = None

    def warm(self) -> None:
        self._ready()

    def fresh(self) -> None:
        """What one window said must not work on in the next request, so each gets a process of its own. The next one was started while the last was answering."""
        with self.lock:
            if self.p and self.p.asked:
                self.p.kill()
                self.p = None

    def stop(self) -> None:
        with self.lock:
            self.stops += 1
            p = self.p if self.at else None
        if p:
            p.wake()

    def close(self) -> None:
        self.stop()
        with self.lock:
            for p in (self.p, self.spare):
                p and p.kill()
            self.p = self.spare = None

    # ---- one question ----

    def ask(self, text: str, picture: bytes | None = None, on_text: Callable[[str], None] | None = None) -> str:
        mine = self.stops
        content: list[dict] = [dict(type="text", text="\n" + text if text.lstrip().startswith("/") else text)]
        if picture:
            content.insert(0, dict(type="image", source=dict(type="base64", media_type=program.kind_of(picture), data=base64.b64encode(picture).decode())))
        message = dict(type="user", message=dict(role="user", content=content))
        off = lambda: self.stops != mine
        with self.busy:
            if off():
                raise core.Halt()
            self.at, self.ended = 1, False
            try:
                for again in (False, True):
                    p = self._ready()
                    young, p.asked = not p.asked, True
                    out: list[str] = []
                    settled = False
                    try:
                        self._settle(p, off)
                        settled = True
                        p.send(message, off)
                        p.owed += 1
                        self._spare(off)
                        return self._answer(p, out, on_text, off)
                    except Gone as e:
                        self._drop(p)
                        if off():
                            raise core.Halt() from None
                        if again or out or settled and not young or re.search(r"/login|unknown option|error:", str(e), re.I):
                            raise down(str(e), self.name) from None
                        # Now and then it dies at the start, when another Claude is just writing the settings they share. Once more with a new one.
                raise AssertionError
            finally:
                self.at = 0

    def _spare(self, off: Callable[[], bool] = lambda: False) -> None:
        with self.lock:                                         # close() may have been here a moment ago, and nobody would end this one
            if not off() and not (self.spare and self.spare.running):
                try:
                    self.spare = self._make()
                except core.Down:
                    self.spare = None

    def _settle(self, p: Talk, off: Callable[[], bool]) -> None:
        """Reads what it still says behind its last answer, so that a late word or a late stop never touches this one. If it does not come to an end, it is ended."""
        until = time.monotonic() + 4
        while p.owed > 0 or p.heard < p.told:
            if off():
                raise core.Halt()
            e = p.next(until - time.monotonic())
            if e is None:
                raise Gone("it did not finish its last answer")
            self._count(p, e)

    @staticmethod
    def _count(p: Talk, e: dict) -> None:
        if e.get("type") == "result":
            p.owed -= 1
        elif e.get("type") == "control_response":
            p.heard += 1

    def _hush(self, p: Talk) -> None:
        """Ends the answer it is writing. The conversation stays."""
        try:
            p.told += 1
            p.send(dict(type="control_request", request_id=f"stop-{p.told}", request=dict(subtype="interrupt")), seconds=1)
        except Gone:
            self._drop(p)

    def _answer(self, p: Talk, out: list[str], on_text, off) -> str:
        said, why, last = 0, "", time.monotonic()
        while True:
            if off():
                self._hush(p)
                raise core.Halt()
            e = p.next(1)
            if e is None:
                if time.monotonic() - last > (self.patience if out else self.first):
                    self._drop(p)
                    raise core.Down("Claude took too long to answer. Ask me once more.")
                continue
            if e is program.NUDGE:
                continue
            last = time.monotonic()
            self._count(p, e)
            kind = e.get("type")
            if kind == "stream_event":
                ev = e.get("event") or {}
                delta, what = ev.get("delta") or {}, ev.get("type")
                if what == "content_block_delta" and delta.get("type") == "text_delta" and delta.get("text"):
                    out.append(delta["text"])
                    if on_text and not off():
                        on_text(delta["text"])
                elif what == "content_block_start" and (ev.get("content_block") or {}).get("type") == "tool_use" and not self.web:
                    self._drop(p)
                    raise core.Down("Claude tried to use a tool of its own, so I stopped it.")
                elif what == "message_start":
                    said, why = len(out), ""                    # what it said before it searched the web is not the answer
                    self._tokens((ev.get("message") or {}).get("usage"))
                elif what == "message_delta":
                    why = delta.get("stop_reason") or why
                    self._tokens(ev.get("usage"))
                elif what == "message_stop" and why == "end_turn" and out[said:]:
                    self.ended = True
                    return "".join(out[said:])                  # it tidies up for a moment before it reports the same
            elif kind == "result":
                text = e.get("result") or ""
                if e.get("is_error") or e.get("subtype") not in (None, "success"):
                    raise down(text or " ".join(map(str, e.get("errors") or [])), self.name, e.get("api_error_status"))
                if not (text or out[said:]):
                    raise core.Down("Claude gave no answer. Ask me once more.")
                self.ended = why == "end_turn"
                if self.ended and text:
                    return text  # let the planner compare the completed result with the streamed instructions
                return "".join(out[said:]) or text

    def _tokens(self, u: dict | None) -> None:
        if u:
            n = lambda k: u.get(k) or 0
            if "input_tokens" in u and n("input_tokens") + n("cache_read_input_tokens") + n("cache_creation_input_tokens"):
                self.used = dict(read=n("input_tokens") + n("cache_read_input_tokens") + n("cache_creation_input_tokens"), cached=n("cache_read_input_tokens"), wrote=0)
            self.used["wrote"] = n("output_tokens")
