"""Brains: whoever writes the steps and does the thinking. Which one it is stands in setup.toml, see parts.py.

    claude    the official `claude` program, on the owner's Claude plan
    chatgpt   the official `codex app-server`, on the owner's ChatGPT plan
    api       Anthropic, or any service that speaks OpenAI's chat protocol, with a key
    local     the same protocol, from a model on this PC or in the house

Every brain is one conversation: ask(text, on_text, picture) gives dict(text, final, first, total). It only returns text. It has no tools
except, where asked for, a web search, and it cannot act. kill() ends it at once, close() politely, gone() says whether it still runs.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import chatgpt
import parts
import accounts

NOWINDOW = 0x08000000
DEFAULT, THINKER = parts.MODELS["claude"]      # the user's choice, 2026-12-21. Use full names: the alias "sonnet" gives an older model here.
LONG = 160_000                                 # characters after which a conversation gets slow


class Refused(RuntimeError):
    """The model turned the request down. That conversation is over, and the same request is not tried again some other way."""

    def __init__(self, why, who="Claude"):
        super().__init__(f"{who} turned that one down")
        self.why, self.who = why, who


class Down(RuntimeError):
    """The model cannot be used right now. The text is for him."""


def plainly(e):
    """Why there is no answer, for him. The full text is in the log."""
    text = str(e)
    if isinstance(e, (Refused, Down, parts.Wrong)):
        return text
    if re.search(r"(?i)/login|oauth token|authentication_error|invalid api key", text):
        return "Claude is signed out on this PC. Sign in to Claude Code, then ask me again."
    if chatgpt.signed_out(e):
        return chatgpt.OUT
    limit = re.search(r"(?i)(?:you've hit|you have hit|usage limit|limit reached)[^\n]{0,90}", text)
    return limit[0].strip().rstrip(".") + "." if limit else "My brain stopped working on that. Ask me once more."


class Timed:
    """Measures one answer while it comes in."""

    def __init__(self, on_text):
        self.start, self.first, self.out, self.on_text = time.perf_counter(), None, [], on_text

    def add(self, text):
        if text:
            self.first = self.first or time.perf_counter()
            self.out.append(text)
            if self.on_text:
                self.on_text(text)

    def done(self, final=None):
        end, text = time.perf_counter(), "".join(self.out)
        return dict(text=text or final or "", final=final or text, first=round(1000 * ((self.first or end) - self.start)), total=round(1000 * (end - self.start)))


class Warm:
    slow = False                                # does it take seconds to read a window? Then it gets one ahead of time, and after that only what changed

    def warm(self, ask="Warm up. Reply with the word ok only."):
        """The first answer takes longest, so it is asked before he needs one."""
        self.ask(ask)
        return self

    def drop(self):
        """Nobody waits for this answer any more. Says whether the question is still in the conversation. Most can only finish it."""
        return True


class ClaudeBrain(Warm):
    """One long-lived `claude -p` process per conversation, all tools removed."""
    long = LONG

    def __init__(self, model, system, effort="low", tools=""):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_SSE_PORT")}
        env["MAX_THINKING_TOKENS"] = "0"
        # Never go through claude.cmd: a batch file cuts an argument at its first line break,
        # which silently drops all but the first line of the system prompt.
        exe = accounts.program("claude")
        if exe is None:
            raise Down("Claude Code is not installed on this PC, and the setup says to use it.")
        self.name = model
        self.start = lambda: subprocess.Popen(
            [str(exe), "-p", "--model", model, "--effort", effort, "--input-format", "stream-json",
             "--output-format", "stream-json", "--include-partial-messages", "--verbose", "--tools", tools, *(["--allowedTools", tools] if tools else []),
             "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
             "--system-prompt", system],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
            cwd=tempfile.gettempdir(), creationflags=NOWINDOW)
        self.asked = False
        self.up()

    def up(self):
        self.p, self.err = self.start(), []
        threading.Thread(target=lambda p=self.p, err=self.err: err.extend(p.stderr), daemon=True).start()

    def ask(self, text, on_text=None, picture=None):
        t, fresh, self.asked = Timed(on_text), not self.asked, True
        content = [dict(type="text", text=text)]
        if picture:                 # base64 png
            content.insert(0, dict(type="image", source=dict(type="base64", media_type="image/png", data=picture)))
        message = dict(type="user", message=dict(role="user", content=content))
        line = json.dumps(message).encode() + b"\n"
        try:
            self.p.stdin.write(line)
            self.p.stdin.flush()
        except OSError:
            if not fresh:
                raise
        while True:
            got = self.p.stdout.readline()
            if not got and fresh:       # it now and then dies at the start, when another Claude is just writing the shared settings file
                fresh = False
                self.up()
                self.p.stdin.write(line)
                self.p.stdin.flush()
                continue
            fresh = False
            if not got:
                raise RuntimeError("claude exited: " + b"".join(self.err).decode("utf-8", "replace")[-600:])
            event = json.loads(got)
            if event.get("type") == "stream_event":
                delta = event["event"].get("delta") or {}
                if delta.get("type") == "text_delta":
                    t.add(delta["text"])
            elif event.get("type") == "result":
                if event.get("is_error"):
                    why = str(event.get("result"))[:600]
                    raise Refused(why) if "/legal/aup" in why or "can't help with this" in why else RuntimeError(why)
                return t.done(event.get("result"))

    def gone(self):
        return self.p.poll() is not None

    def kill(self):
        self.p.kill()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except (subprocess.TimeoutExpired, OSError):
            self.p.kill()


class CodexBrain(Warm):
    """`codex app-server` over stdio, read-only sandbox, no tools, one thread per conversation."""
    long = LONG
    FINE = {"userMessage", "agentMessage", "reasoning"}

    def __init__(self, model, system, effort="low", tier=None, web=False):
        self.name, self.effort, self.n = model, effort, 0
        self.fine = self.FINE | ({"webSearch"} if web else set())
        self.p = chatgpt.app_server("-c", f'web_search="{"live" if web else "disabled"}"')
        try:
            self.rpc("initialize", dict(clientInfo=dict(name="terppilot", title="TerpPilot", version="0.3")))
            self.send(dict(method="initialized"))
            chatgpt.checked(self.rpc)
            params = dict(model=model, cwd=tempfile.gettempdir(), approvalPolicy="never", sandbox="read-only", baseInstructions=system, ephemeral=True)
            if tier:
                params["serviceTier"] = tier
            self.thread = self.rpc("thread/start", params)["thread"]["id"]
        except Exception:
            self.kill()
            raise

    def send(self, message):
        self.p.stdin.write(json.dumps(dict(jsonrpc="2.0", **message)).encode() + b"\n")
        self.p.stdin.flush()

    def read(self):
        line = self.p.stdout.readline()
        if not line:
            raise RuntimeError("codex exited")
        return json.loads(line)

    def rpc(self, method, params):
        self.n += 1
        self.send(dict(id=self.n, method=method, params=params))
        while True:
            m = self.read()
            if m.get("id") == self.n and "method" not in m:
                if "error" in m:
                    raise RuntimeError(str(m["error"])[:600])
                return m["result"] or {}

    def ask(self, text, on_text=None, picture=None):
        t, last = Timed(on_text), ""
        self.rpc("turn/start", dict(threadId=self.thread, effort=self.effort, input=[
            *([dict(type="image", url="data:image/png;base64," + picture)] if picture else []), dict(type="text", text=text)]))
        while True:
            m = self.read()
            method, params = m.get("method", ""), m.get("params", {})
            if "id" in m and method:            # it asks for something: always no
                self.send(dict(id=m["id"], error=dict(code=-32000, message="Not available.")))
            elif method == "item/agentMessage/delta":
                t.add(params["delta"])
            elif method == "item/started" and params["item"].get("type") not in self.fine:
                self.kill()                     # it has nothing to work with here, so this should not happen
                raise RuntimeError(f"codex tried to use {params['item'].get('type')}")
            elif method == "item/completed" and params["item"].get("type") == "agentMessage":
                last = params["item"].get("text") or last
            elif method == "turn/completed":
                turn = params.get("turn", {})
                if turn.get("status") == "failed":
                    why = turn.get("error") or {}
                    if re.search(r"(?i)policy|safety|cyber", str(why.get("codexErrorInfo") or "")):
                        raise Refused(str(why.get("message"))[:600], "ChatGPT")
                    raise RuntimeError(str(why)[:600])
                return t.done(last)

    def gone(self):
        return self.p.poll() is not None

    def kill(self):
        self.p.kill()

    close = kill


class Web(Warm):
    """What the two brains that are reached over HTTP have in common. They start nothing and keep the conversation here."""
    dead, stream, rules, asking, dropped, guess = False, None, "", False, False, False

    def warm(self, ask="Warm up. Reply with the word ok only."):
        """There is nothing to start. Only a long set of rules is worth sending ahead, so that it is already read."""
        return super().warm(ask) if len(self.rules) > 4000 else self

    def gone(self):
        return self.dead

    def kill(self):
        self.dead = True
        for s in (self.stream, self.client):
            try:
                s and s.close()
            except Exception:
                pass

    close = kill

    def drop(self):
        self.dropped = self.asking
        return self.keeps

    @staticmethod
    def key(name):
        value = os.environ.get(name, "")
        if not value:
            raise Down(f"There is no key in {name}. Set that variable, then start TerpPilot again.")
        return value


class AnthropicBrain(Web):
    """Claude with an API key, through Anthropic's own library."""
    long, keeps = LONG, False               # half an answer cannot stay in its conversation, so the question goes as well

    def __init__(self, model, system, key="ANTHROPIC_API_KEY", effort="low", web=False, client=None):
        import anthropic
        self.lib, self.name, self.effort, self.talk = anthropic, model, effort, []
        self.client, self.rules = client or anthropic.Anthropic(api_key=self.key(key), max_retries=1), system
        self.system = [dict(type="text", text=system, cache_control=dict(type="ephemeral", ttl="1h"))]        # long, and the same all day
        self.tools = dict(tools=[dict(type="web_search_20260318", name="web_search", max_uses=2)]) if web else {}

    def ask(self, text, on_text=None, picture=None):
        t = Timed(on_text)
        content = [dict(type="text", text=text)]
        if picture:
            content.insert(0, dict(type="image", source=dict(type="base64", media_type="image/png", data=picture)))
        before, a = len(self.talk), self.lib
        self.asking, self.dropped = True, False
        self.talk.append(dict(role="user", content=content))
        try:
            while True:
                with self.client.messages.stream(model=self.name, max_tokens=32000, system=self.system, messages=self.talk, cache_control=dict(type="ephemeral"),
                                                 output_config=dict(effort=self.effort), **self.tools) as self.stream:
                    for piece in self.stream.text_stream:
                        if self.dropped:
                            raise RuntimeError("dropped")
                        t.add(piece)
                    m = self.stream.get_final_message()
                if m.stop_reason == "refusal":
                    raise Refused(str(getattr(getattr(m, "stop_details", None), "explanation", "") or "refusal")[:600])
                self.talk.append(dict(role="assistant", content=m.content))         # as it came, thinking included: the service checks that
                if m.stop_reason != "pause_turn":
                    break
            at = max((i for i, b in enumerate(m.content) if b.type.endswith("tool_result")), default=-1)      # what it says after its last search
            before = None
            return t.done("".join(b.text for b in m.content[at + 1:] if b.type == "text"))
        except Exception as e:
            known = self.trouble(e)
            raise known from (e if known is not e else None)
        finally:
            self.stream, self.asking = None, False
            if before is not None:              # a question without an answer does not stay in the conversation
                del self.talk[before:]

    def trouble(self, e):
        a = self.lib
        try:
            raise e
        except a.AuthenticationError:
            return Down("Anthropic did not accept the key.")
        except a.NotFoundError:
            return Down(f"Anthropic has no model called {self.name}.")
        except a.RateLimitError:
            return Down("Anthropic says that is too much for this key right now.")
        except a.APIStatusError:
            return Down("The key's account has no credit left." if "credit balance" in str(e) else f"Anthropic had a problem ({e.status_code}).")
        except a.APIConnectionError:
            return Down("Anthropic cannot be reached.")
        except Exception:
            return e


class OpenBrain(Web):
    """Anything that speaks OpenAI's chat protocol: OpenAI and OpenRouter with a key, or Ollama, LM Studio, llama.cpp and vLLM without one."""
    keeps = True

    def __init__(self, model, system, address=None, key=None, effort="", context=None, sees=True, extra=None, client=None):
        import openai
        self.lib, self.name, self.sees, self.where = openai, model, sees, re.sub(r"^https?://|/v1/?$", "", address or "api.openai.com")
        self.client = client or openai.OpenAI(base_url=address, api_key=self.key(key) if key else "none", max_retries=1, timeout=openai.Timeout(180, connect=5))
        self.more = dict(**(dict(reasoning_effort=effort) if effort else {}), **(dict(extra_body=extra) if extra else {}))
        self.talk, self.rules, self.slow, self.cut = [dict(role="system", content=system)], system, not key, 0
        self.room = 3 * context if context else 4 * LONG        # characters; a little under what fits, so an answer still does
        self.long = min(LONG, self.room // 2)

    def at_once(self):
        """Without thinking first, unless the setup says how much. Not every server knows that word: see ask."""
        if "reasoning_effort" not in self.more:
            self.more["reasoning_effort"], self.guess = "none", True

    @staticmethod
    def size(m):
        return len(m["content"]) if isinstance(m["content"], str) else sum(len(p.get("text", "")) or 6000 for p in m["content"])

    def forgets(self, more):
        """Would it have to drop some of its talk to take in this much more?"""
        return sum(map(self.size, self.talk)) + more > self.room

    def ask(self, text, on_text=None, picture=None):
        if picture and not self.sees:
            text, picture = text + "\n(There is a picture with this, but you cannot see pictures. If the answer needs it, say so.)", None
        self.talk.append(dict(role="user", content=[dict(type="image_url", image_url=dict(url="data:image/png;base64," + picture)), dict(type="text", text=text)] if picture else text))
        while len(self.talk) > 2 and sum(map(self.size, self.talk)) > self.room:
            del self.talk[1:3]                  # the oldest question and its answer
            self.cut += 1
        t = Timed(on_text)
        self.asking, self.dropped = True, False
        try:
            try:
                self.read(t)
            except Down as e:
                if not self.guess or getattr(e.__cause__, "status_code", 0) not in (400, 422):
                    raise
                del self.more["reasoning_effort"]       # it does not take that word, so it is asked without
                self.guess = False
                self.read(t)
        except BaseException:
            self.talk.pop()                     # a question without an answer does not stay in the conversation
            raise
        finally:
            self.asking = False
        self.talk.append(dict(role="assistant", content="".join(t.out) or "..."))        # cut short, the question stays: what was read once is not read again
        return t.done()

    def read(self, t):
        o, sent, used, why, hidden = self.lib, sum(map(self.size, self.talk)), None, None, Hidden(t.add)
        try:
            self.stream = self.client.chat.completions.create(model=self.name, messages=self.talk, stream=True, stream_options=dict(include_usage=True), **self.more)
            for chunk in self.stream:
                if self.dropped:                # only now: a server that is cut off while it reads has to read all of it again
                    self.stream.close()
                    return
                used = chunk.usage or used
                for c in chunk.choices:
                    if getattr(c.delta, "refusal", None):
                        raise Refused(c.delta.refusal[:600], self.name)
                    hidden.add(c.delta.content or "")
                    why = c.finish_reason or why
        except o.AuthenticationError:
            raise Down(f"{self.where} did not accept the key.")
        except o.NotFoundError:
            raise Down(f"{self.where} has no model called {self.name}.")
        except o.RateLimitError:
            raise Down(f"{self.where} says that is too much right now.")
        except o.APIStatusError as e:
            raise Down(f"{self.where} had a problem ({e.status_code}).") from e
        except o.APITimeoutError as e:
            raise Down(f"{self.name} took too long to answer.") from e
        except o.APIConnectionError as e:
            if self.dead:
                raise RuntimeError("stopped") from e
            raise Down(f"Nothing answers at {self.where}. Is it running?") from e
        finally:
            self.stream = None
        if self.dead:
            raise RuntimeError("stopped")
        hidden.end()
        if why == "content_filter":
            raise Refused("content filter", self.name)
        if used and used.prompt_tokens and used.prompt_tokens < sent / 9:       # some servers silently drop the beginning, and with it every rule it has
            raise Down(f"{self.name} only read a part of what I sent. Give it a longer context, 32,000 tokens or more.")
        if not t.out:
            raise Down(f"{self.name} gave no answer" + (" before it ran out of room." if why == "length" else "."))


class Hidden:
    """Some local models write their thinking into the answer, between <think> marks. That part is not for anybody."""

    def __init__(self, put):
        self.put, self.held, self.inside, self.begun = put, "", False, False

    def add(self, text):
        self.held += text
        while self.held:
            mark = "</think>" if self.inside else "<think>"
            at = self.held.find(mark)
            if at >= 0:
                if not self.inside:
                    self.out(self.held[:at])
                self.held, self.inside = self.held[at + len(mark):], not self.inside
                continue
            keep = next((n for n in range(min(len(mark) - 1, len(self.held)), 0, -1) if mark.startswith(self.held[-n:])), 0)
            if not self.inside:
                self.out(self.held[:len(self.held) - keep])
            self.held = self.held[len(self.held) - keep:]
            return

    def out(self, text):
        text = text if self.begun else text.lstrip()        # models like to start with an empty line
        self.begun = self.begun or bool(text)
        self.put(text)

    def end(self):
        if not self.inside:
            self.out(self.held)
        self.held = ""


def lost(brain, e):
    """Would a new conversation help against this? His sign-in changed, or the program behind it ended."""
    return not isinstance(e, (Refused, Down)) and (brain.gone() or chatgpt.signed_out(e) or bool(re.search(r"(?i)/login|oauth token|authentication_error", str(e))))


def make(role, system, web=False, setup=None):
    """A brain for this role, "brain" (plans) or "thinker", as the setup says. web: it may search the web, if this kind can."""
    m = (setup or parts.now())[role]
    use = m["use"]
    if use == "claude":
        return ClaudeBrain(m["model"], system, m["effort"], "WebSearch" if web else "")
    if use == "chatgpt":
        return CodexBrain(m["model"], system, m["effort"], "priority", web)
    if use == "api" and m["maker"] == "anthropic":
        return AnthropicBrain(m["model"], system, m["key"], m["effort"], web)
    return OpenBrain(m["model"], system, m.get("address"), m.get("key"), m["effort"], m.get("context"), m["sees"], m.get("extra"))


def searches(role="brain", setup=None):
    """Can this kind look things up on the web by itself?"""
    m = (setup or parts.now())[role]
    return m["use"] in ("claude", "chatgpt") or m.get("maker") == "anthropic"
