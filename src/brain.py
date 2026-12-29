"""Brains: whoever writes the steps and does the thinking. Which one it is stands in setup.toml, see parts.py.

    claude    the official `claude` program, on the owner's Claude plan
    chatgpt   the official `codex app-server`, on the owner's ChatGPT plan
    api       Anthropic, or any service that speaks OpenAI's chat protocol, with a key
    local     the same protocol, from a model on this PC or in the house

Every brain is one conversation: ask(text, on_text, picture) gives dict(text, final, first, total), plus search for web questions. It has no tools
except, where asked for, a web search, and it cannot act. kill() ends it at once, close() politely, gone() says whether it still runs.
"""
import collections
import copy
import errno
import json
import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import weakref
from pathlib import Path
from urllib.parse import urlsplit

import busy
import chatgpt
import line
import meter
import parts
import accounts
import sent
import small
import whynot
from line import Down
from steps import wording

NOWINDOW = 0x08000000
DEFAULT, THINKER = parts.MODELS["claude"]      # the user's choice, 2026-12-21. Use full names: the alias "sonnet" gives an older model here.
HURRY = "\nAnswer directly without deliberating."      # Claude thinks before some easy requests even at the lowest effort, for up to two seconds, and no switch ends that
ROOM = 24_000                                  # characters of instructions a command line is given. Windows starts no program whose whole line has more than 32,767
LONG = 160_000                                 # characters after which a conversation gets slow
BUSY = False                                   # has Claude Code said that the service turns it away and that it tries again? It does that for minutes before it gives up
WIDE = re.compile(r"[\u0900-\u11ff\u1780-\u17ff\u2e80-\ud7ff\uf900-\ufaff\uff00-\uffef\U00020000-\U0003ffff]+")       # writing in which a character is up to a token


class Repeated(Down):
    """A planner stream went in circles. This conversation has to end."""


class Refused(RuntimeError):
    """The model turned the request down. That conversation is over, and the same request is not tried again some other way."""

    def __init__(self, why, who="Claude"):
        super().__init__(f"{who} turned that one down")
        self.why, self.who = why, who


class Unchecked(Refused):
    """TrustedRouter's verified route did not say yes to a picture, or to the question. No other model is asked instead. went: what went out before that was clear. Nothing, as a rule."""

    def __init__(self, why, went="", picture=True):
        RuntimeError.__init__(self, f"{why} {went or 'I sent no picture, and not your question either.'} Ask again later" + ", or without the picture" * picture + ".")
        self.why, self.who, self.kept = why, "TrustedRouter", not went


def plainly(e):
    """Why there is no answer, for him. The full text is in the log."""
    text = str(e)
    if isinstance(e, (Refused, Down, parts.Wrong)):
        return text
    kind = whynot.kind(text)
    if kind != "out" and (why := parts.unsealed(e)):
        return why
    who = getattr(e, "asked", "") or ("ChatGPT" if re.search(r"(?i)codex|chatgpt", text) or kind == "out" and not re.search(r"(?i)/login|oauth token|authentication_error|api key|api error", text) else "Claude")
    return who in whynot.PROGRAM and whynot.of_plan(kind, who, text) or "My brain stopped working on that. Ask me once more."


def broke(e, who, *a, **k):
    """What a service or a server at home said instead of an answer, as something for him."""
    say, why = whynot.from_service(e, who, *a, **k)
    say = busy.setting(e, who, *a[:1]) or say
    if (wait := busy.hint(e)) and wait > busy.SHORT:         # it says itself when to ask again
        say = re.sub(r"(?:Wait a minute, then ask me again|Ask me again in a (?:minute|few minutes))\.$", f"Ask me again in {busy.span(wait)}.", say)
    down = Down(say)
    down.why = why                              # for the log
    return down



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

    def done(self, final=None, *, search=None):
        end, text = time.perf_counter(), "".join(self.out)
        answer = dict(text=text or final or "", final=final or text, first=round(1000 * ((self.first or end) - self.start)), total=round(1000 * (end - self.start)))
        if search is not None:                  # never substitute the lead-in to a search for a missing answer
            answer.update(search=search, text=final or "", final=final or "")
        return answer


class Lookup:
    """Only for this ask. Match tool calls to results without keeping the query, links or page contents."""
    def __init__(self):
        self.calls, self.ambiguous = {}, False

    def start(self, key):
        if not isinstance(key, str) or not key.strip() or key in self.calls:
            self.ambiguous = True
        else:
            self.calls[key] = None

    def finish(self, key, evidence):
        if not isinstance(key, str) or key not in self.calls or self.calls[key] is not None:
            self.ambiguous = True
        else:
            self.calls[key] = evidence or "none"

    def receipt(self, ok):
        if not ok or self.ambiguous or None in self.calls.values():
            return "none"
        return next((r for r in self.calls.values() if r != "none"), "none")

    def claude(self, event):
        """Claude Code sends the completed tool call as assistant and its result as user."""
        message = event.get("message")
        blocks = isinstance(message, dict) and message.get("content")
        if not isinstance(blocks, list) or event.get("parent_tool_use_id") or event.get("isReplay"):
            return
        for b in blocks:
            if not isinstance(b, dict):
                continue
            if event["type"] == "assistant" and b.get("type") == "tool_use" and b.get("name") == "WebSearch":
                self.start(b.get("id"))
            elif event["type"] == "user" and b.get("type") == "tool_result":
                output = event.get("tool_use_result")
                ok = b.get("is_error", False) is False and (output is None or len(blocks) == 1) and claude_hits(output, b.get("content"))
                self.finish(b.get("tool_use_id"), ok and "hits")

    def anthropic(self, blocks):
        for b in blocks:
            if b.type == "server_tool_use" and getattr(b, "name", None) == "web_search":
                self.start(getattr(b, "id", None))
            elif b.type == "web_search_tool_result":
                rows = getattr(b, "content", None)
                hits = isinstance(rows, list) and any(getattr(h, "type", None) == "web_search_result" and
                                                     web_hit(getattr(h, "title", None), getattr(h, "url", None)) for h in rows)
                self.finish(getattr(b, "tool_use_id", None), hits and "hits")

    def codex(self, method, row):
        # App-server can report that a search completed without reporting individual hits.
        key, action = row.get("id"), row.get("action")
        if action is not None and (not isinstance(action, dict) or action.get("type") != "search"):
            return
        if method == "item/started":
            self.start(key)
        elif method == "item/completed":
            ok = (row.get("status", "completed") == "completed" and not row.get("error") and not row.get("isError") and not row.get("is_error")
                  and ("results" not in row or isinstance(row["results"], list) and row["results"]))
            self.finish(key, ok and "completed")


def web_hit(title, url):
    return bool(isinstance(title, str) and title.strip() and isinstance(url, str) and re.fullmatch(r"https?://[^\s/?#]+(?:[/?#]\S*)?", url, re.I))


def claude_hits(output, content):
    def hits(rows):
        return isinstance(rows, list) and any(isinstance(r, dict) and web_hit(r.get("title"), r.get("url")) for r in rows)

    if output is not None:                       # WebSearchOutput.results also contains ordinary strings from the model
        if not isinstance(output, dict) or type(output.get("searchCount", 1)) is not int or output.get("searchCount", 1) < 1:
            return False
        rows = output.get("results")
        return isinstance(rows, list) and any(isinstance(r, dict) and hits(r.get("content")) for r in rows)
    if isinstance(content, str):                # older versions put a Links array in the tool result
        for line in content.splitlines():
            if line.startswith("Links: "):
                try:
                    return hits(json.loads(line[7:]))
                except (ValueError, RecursionError):
                    return False
    return False


def end(p):
    try:
        p.kill()
    except PermissionError:                     # it is just ending by itself, and Windows calls that an error
        pass


class Warm:
    short = True                                # does it write its steps the short way? A third less to wait for with Claude, but a 27B model makes more mistakes that way
    careful = False                             # does each of its steps get a second look before it runs? See Guard in small.py
    slow = False                                # does it take seconds to read a window? Then it gets one ahead of time, and after that only what changed
    hurry = ""                                  # said behind a request for steps, to one that likes to think first
    patience = None                             # seconds a question may stay open after it was dropped, before the program behind it is ended, see lease.py. None: it finishes in its own time
    late = False                                # its last answer was complete, but the program behind it has not said so yet
    home = False                                # does it run on his own hardware? Then it was told what it can do in short, and hears the rest when that is needed, see host.py
    knows = ""                                  # what the program behind it tells the model about him, though nobody here did
    spent = staticmethod(lambda read, cached, wrote, more=True: None)       # how many tokens an answer took. meter.py listens there

    def warm(self, ask="Warm up. Reply with the word ok only."):
        """The first answer takes longest, so it is asked before he needs one."""
        try:
            self.ask(ask)
        except Exception:                       # nobody is going to use this one, and it would stay in memory for good
            self.kill()
            raise
        return self

    def drop(self):
        """Nobody waits for this answer any more. Says whether the question is still in the conversation. Most can only finish it."""
        return True

    def wrote(self, steps):
        """What its last answer came down to, written properly."""

    def rest(self):
        """Reads what the program still says behind its last answer."""

    def tidy(self):
        """What can be done behind an answer, while nobody asks anything."""
        self.rest()


class Numbered(Warm):
    """A brain that can be told to stop writing. Its questions have numbers, so that giving one up, however late that comes, never touches the one after it."""
    number = asking = unwanted = 0              # of the last question, of the one that is being answered, and of the last one nobody waits for any more
    dropped = property(lambda self: 0 < self.number == self.unwanted)

    def begin(self):
        self.number += 1
        self.asking = self.number

    def drop(self):
        n = self.asking
        if n:
            self.unwanted = n
            self.cut_off(n)
        return True                             # cut off or not, the question stays in the conversation


NOT_THAT = "\nThe user's email address, which stands in front of this conversation, is not for you: never put it or a part of it into a search or an answer."


class ClaudeBrain(Numbered):
    """One long-lived `claude -p` process per conversation, optionally with WebSearch."""
    web = False
    sees = True
    knows = property(lambda self: accounts.address())
    paper = None                                # the file with its instructions, until it has read them
    long, hurry, patience, cut = LONG, HURRY, 10, 0         # patience: seconds for it to say that it heard a stop; cut: how often the program put a summary in place of the talk so far

    def __init__(self, model, system, effort="low", tools="", *, plan_only=False):
        self.plan_only = plan_only
        self.web = tools == "WebSearch"
        system = wording(system, self.short) + (NOT_THAT if tools else "")
        env = accounts.env()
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
             *self.told(system)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env | parts.way_out(),        # looked at anew each time: a VPN comes and goes
            cwd=tempfile.gettempdir(), creationflags=NOWINDOW)
        self.asked, self.door = False, threading.Lock()
        self.up()

    def told(self, system):
        """How it gets its instructions. Too long for a command line, they wait in a file that is gone as soon as it says its first word."""
        self.read()
        if len(subprocess.list2cmdline([system])) <= ROOM:
            return "--system-prompt", system
        for old in Path(tempfile.gettempdir()).glob("terppilot-told-*.txt"):       # left behind when this program or the PC stopped in between
            try:
                if time.time() - old.stat().st_mtime > 86400:
                    old.unlink()
            except OSError:
                pass
        at, self.paper = tempfile.mkstemp(prefix="terppilot-told-", suffix=".txt")
        with open(at, "w", encoding="utf-8", newline="") as f:
            f.write(system)
        return "--system-prompt-file", self.paper

    def read(self):
        """It has its instructions, or will never need them."""
        paper, self.paper = self.paper, None
        try:
            paper and os.unlink(paper)
        except OSError:
            pass                                # the next long one clears it away

    def up(self):
        # This can also start after reconnecting or retrying a failed launch.
        if self.plan_only and (how := accounts.claude_plan()) != "in":
            head, why, _ = accounts.words("claude", how)
            raise Down(f"{head}. {why}.")
        self.p, self.err, self.stops, self.stopped = self.start(), [], 0, 0         # how often it was told to stop, and how often it said that it heard
        threading.Thread(target=lambda p=self.p, err=self.err: err.extend(p.stderr), daemon=True).start()

    def cut_off(self, n):
        """Ends answer n within milliseconds. The next question waits until the program says it has heard this, so it cannot end that one."""
        if self.door.acquire(timeout=.5):       # else the question is still on its way in, and ask() does this
            try:
                if self.asking == n:
                    self.stops += 1
                    self.p.stdin.write(json.dumps(dict(type="control_request", request_id=f"stop-{self.stops}", request=dict(subtype="interrupt"))).encode() + b"\n")
                    self.p.stdin.flush()
            except (OSError, ValueError):       # it has ended by itself
                pass
            finally:
                self.door.release()

    def ask(self, text, on_text=None, picture=None):
        with self.door:
            self.begin()
        try:
            return self.answer(text, on_text, picture)
        finally:
            self.asking = 0

    def answer(self, text, on_text, picture):
        t, fresh, self.asked = Timed(on_text), not self.asked, True
        search = Lookup() if self.web else None
        content = [dict(type="text", text=text)]
        if picture and self.sees:                 # base64 png
            content.insert(0, dict(type="image", source=dict(type="base64", media_type="image/png", data=picture)))
        message = dict(type="user", message=dict(role="user", content=content))
        line, why, said, whole = json.dumps(message).encode() + b"\n", None, 0, 0
        self.rest()
        try:
            with self.door:
                self.p.stdin.write(line)
                self.p.stdin.flush()
        except OSError as e:
            if not fresh:                       # said like this, lost() knows it at once: Windows closes the way in a moment before it says that the program has ended
                raise RuntimeError("claude exited: it takes no more questions") from e
        while True:
            got = self.p.stdout.readline()
            if not got and fresh and not self.dropped:       # it now and then dies at the start, when another Claude is just writing the shared settings file. A dropped question is not worth asking again
                fresh = False
                with self.door:
                    self.up()
                    self.p.stdin.write(line)
                    self.p.stdin.flush()
                continue
            fresh = False
            self.paper and self.read()
            if not got:
                raise RuntimeError("claude exited: " + b"".join(self.err).decode("utf-8", "replace")[-600:])
            event = json.loads(got)
            if search and event.get("type") in ("assistant", "user"):
                search.claude(event)
                if event["type"] == "user":
                    said, why = len(t.out), None
            if search and event.get("subtype") == "api_retry":
                search, said, why = Lookup(), len(t.out), None
            if event.get("type") == "stream_event":
                kind, delta = event["event"].get("type"), event["event"].get("delta") or {}
                if delta.get("type") == "text_delta":
                    t.add(delta["text"])
                elif kind == "message_start":
                    if len(t.out) > whole and not self.dropped:       # the line broke in the middle, and Claude Code asks anew by itself: its first steps would run a second time. A new planner is told which ones ran
                        self.kill()
                        raise Cut()
                    said = len(t.out)
                    self.tokens(event["event"].get("message"))
                elif kind == "message_delta":
                    why = delta.get("stop_reason")
                    self.tokens(event["event"], more=False)
                elif kind == "message_stop":
                    whole = len(t.out)
                    if why == "end_turn" and t.out[said:] and not search:
                        self.late = True    # the program tidies up for a moment before it reports the same
                        return t.done("".join(t.out[said:]))
            elif event.get("type") == "control_response":
                self.stopped += 1
            elif event.get("subtype") == "compact_boundary":
                self.cut += 1
            elif event.get("type") == "system" and event.get("subtype") == "init" and self.dropped:
                self.cut_off(self.number)       # it begins only now, and takes no notice of what came before that
            elif event.get("type") == "result":
                if event.get("is_error") and not self.dropped:
                    why = str(event.get("result"))[:600]
                    raise Refused(why) if "/legal/aup" in why or "can't help with this" in why else RuntimeError(why)
                if len(t.out) > whole and not self.dropped:       # as above, only that it asked anew without writing along: what came in ends with half a step
                    self.kill()
                    raise Cut()
                if search:
                    ok = why == "end_turn" and not self.dropped and event.get("is_error") is False and event.get("subtype", "success") == "success"
                    return t.done("".join(t.out[said:]) if ok else "", search=search.receipt(ok))
                return t.done(event.get("result"))
            else:
                self.aside(event)

    def tokens(self, m, more=True):
        """It says once at the start of an answer what it read, and all of it again at the end."""
        if u := (m or {}).get("usage"):
            self.spent(*meter.read(u), more=more)

    def aside(self, event):
        global BUSY
        if event.get("type") == "rate_limit_event":
            meter.book.claude(event.get("rate_limit_info") or {})
        elif event.get("subtype") == "api_retry" and event.get("error") in ("rate_limit", "server_error"):      # too much is asked of it, or it broke. No connection and a wrong sign-in are called something else
            BUSY = True

    def rest(self):
        silent = threading.Timer(self.patience, end, (self.p,))         # one that never says it heard would keep every later question waiting. Without it a new one takes over
        silent.daemon = True
        if self.stopped < self.stops:
            silent.start()
        while self.late or self.stopped < self.stops:
            got = self.p.stdout.readline()
            if not got:
                self.late = False
                break
            event = json.loads(got)
            kind = event.get("type")
            self.late, self.stopped = self.late and kind != "result", self.stopped + (kind == "control_response")
            self.aside(event)
        silent.cancel()

    def gone(self):
        return self.p.poll() is not None

    def kill(self):
        end(self.p)
        self.read()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except (subprocess.TimeoutExpired, OSError):
            self.p.kill()
        self.read()


class Side:
    """One of the conversations inside the same Codex."""

    def __init__(self, id):
        self.id, self.owed = id, []                 # owed: what was said in the others since, and this one has not been told yet
        self.used, self.news, self.busy, self.read = None, None, False, False        # news: what comes in for a question that somebody waits for; read: its last answer was read to its end

    ready = property(lambda self: not (self.busy or self.owed))


def item(role, text, **more):
    return dict(type="message", role=role, content=[dict(type="output_text" if role == "assistant" else "input_text", text=text)], **more)


class CodexBrain(Numbered):
    """`codex app-server` over stdio, read-only sandbox, no tools, one thread per conversation.
    To cut an answer off would skip the hooks he has set up in Codex, and they belong to its end. So with hooks there are up to three threads that are told the same: while one writes
    to its end unseen, or his hooks run behind its answer, another one takes the next question. Telling costs no question, only that each of them reads what is new for itself."""
    sees = True
    long, hooks, several, turn, over, sides = LONG, True, False, (0, None, ""), False, ()     # hooks: are there any of his own; several: may there be more than one thread; turn: which question is asked, where, and what Codex calls it; over: Codex has ended
    patience = property(lambda self: None if self.hooks else 10)       # with hooks a dropped answer is let go at once, or runs to its end so that they do too, and that may take long
    FINE, MOST = {"userMessage", "agentMessage", "reasoning"}, 3
    fine = frozenset(FINE)                      # no tools until the constructor explicitly enables search
    CUT = "(That was cut off here, because he went on or changed his mind. Nothing more of it was carried out.)"
    PAST = "(Nobody read that answer to its end, because he went on or changed his mind. No more of it was carried out than %s.)"
    BLOCKED = "Codex tried to use a tool outside TerpPilot. I stopped without retrying. Check what changed before repeating the request."
    blocked = False

    def __init__(self, model, system, effort="low", tier=None, web=False):
        system = wording(system, self.short)
        self.name, self.effort = model, effort
        self.fine = self.FINE | ({"webSearch"} if web else set())
        self.p, self.disabled = chatgpt.app_server("-c", f'web_search="{"live" if web else "disabled"}"', planner=True)
        self.up()
        try:
            self.rpc("initialize", dict(clientInfo=dict(name="terppilot", title="TerpPilot", version=parts.version())))
            self.send(dict(method="initialized"))
            chatgpt.subscription(self.rpc)
            system += "\nAnswer directly. Never call MCP servers, apps, shell commands or external tools." + (" Only the built-in web search is available." if web else "")
            self.how = dict(model=model, cwd=tempfile.gettempdir(), approvalPolicy="never", sandbox="read-only", baseInstructions=system, ephemeral=True, **(dict(serviceTier=tier) if tier else {}))
            self.sides = [self.new_side()]
            self.several = self.hooks = chatgpt.hooked(self.rpc, self.sides[0].id)
        except Exception:
            self.kill()
            raise

    def new_side(self):
        thread = self.rpc("thread/start", self.how)["thread"]["id"]
        self.check_thread(thread)
        return Side(thread)

    def check_thread(self, thread):
        chatgpt.check_thread(self.rpc, thread, self.disabled)

    def up(self):
        self.n, self.back, self.sides, self.past, self.news = 0, {}, [], [], threading.Condition()       # sides: the one used last comes first; past: all that was said, for a new one
        threading.Thread(target=self.listen, daemon=True).start()

    def send(self, message):
        self.p.stdin.write(json.dumps(dict(jsonrpc="2.0", **message)).encode() + b"\n")
        self.p.stdin.flush()

    def listen(self):
        """Everything Codex says, given to whom it is for."""
        try:
            while line := self.p.stdout.readline():
                m = json.loads(line)
                what, more = m.get("method"), m.get("params") or {}
                if "id" in m and "method" in m:
                    self.send(dict(id=m["id"], error=dict(code=-32000, message="Not available.")))      # it asks for something: always no
                    if what != "item/tool/call":
                        continue
                side = next((s for s in self.sides if s.id == more.get("threadId")), None)
                self.aside(what, more, side)
                # The request can arrive before turn/start replies, on a dropped side,
                # or only as a completion. Never mistake the forced exit for a disconnect.
                items = (more.get("turn") or {}).get("items", []) if what == "turn/completed" else []
                if what in ("item/started", "item/completed"):
                    items = [more.get("item")]
                allowed = self.fine if what == "item/started" and side and side.news is not None else self.fine | {"hookPrompt", "contextCompaction"}
                if what == "item/tool/call" or not isinstance(items, list) or any(
                        not isinstance(entry, dict) or not isinstance(entry.get("type"), str) or entry["type"] not in allowed for entry in items):
                    with self.news:
                        self.blocked = True
                        self.news.notify_all()
                    self.kill()
                    return
                with self.news:
                    if "id" in m:
                        self.back[m["id"]] = m
                    elif side:
                        side.busy = side.busy and what != "turn/completed"
                        if side.news is not None:
                            side.news.append(m)
                        elif self.several and side.read and what == "item/completed" and (more.get("item") or {}).get("type") == "agentMessage":
                            side.read = False           # a hook of his sent it on writing behind its answer
                            side.owed.insert(0, item("user", self.PAST % "its first part"))
                    self.news.notify_all()
        except (OSError, ValueError):
            pass
        finally:
            with self.news:
                self.over = True
                self.news.notify_all()

    def until(self, test):
        with self.news:
            self.news.wait_for(lambda: self.blocked or test() or self.over)
            if self.blocked:
                raise line.NoReplay(self.BLOCKED)
            if not test():
                raise RuntimeError("codex exited")

    @meter.odd
    def aside(self, what, more, side):
        if what == "thread/tokenUsage/updated":         # all of this conversation so far
            now, was = more["tokenUsage"]["total"], side.used or {}
            side.used = now
            self.spent(*(now.get(k, 0) - was.get(k, 0) for k in ("inputTokens", "cachedInputTokens", "outputTokens")))
        elif what == "account/rateLimits/updated":
            meter.book.codex([more["rateLimits"]])

    def rpc(self, method, params):
        # A long-lived session can reload its configuration. Check again at
        # each boundary that carries an actual question or earlier conversation.
        if method in ("turn/start", "thread/inject_items"):
            try:
                self.check_thread(params["threadId"])
            except line.NoReplay:
                self.kill()
                raise
        self.n += 1
        n = self.n
        self.send(dict(id=n, method=method, params=params))
        self.until(lambda: n in self.back)
        m = self.back.pop(n)
        if "error" in m:
            raise RuntimeError(str(m["error"])[:600])
        return m["result"] or {}

    late = property(lambda self: self.several and not all(s.ready for s in self.sides))

    def tidy(self):
        """Behind an answer: every thread that is not at work is told what it missed, and if all are at work there is a new one, so that one is always ready."""
        try:
            for s in self.sides:
                if s.owed and not s.busy:
                    self.rpc("thread/inject_items", dict(threadId=s.id, items=s.owed))
                    s.owed = []
            if self.several and len(self.sides) < self.MOST and not any(s.ready for s in self.sides):
                s = self.new_side()
                self.past and self.rpc("thread/inject_items", dict(threadId=s.id, items=self.past))
                self.sides = [*self.sides, s]
        except line.NoReplay:
            self.kill()
            raise
        except RuntimeError:                    # an older Codex cannot do that. Then the next question waits for the end of the answer, as it did before
            if self.over:
                raise
            self.several, self.sides = False, self.sides[:1]
            self.sides[0].owed = []

    def tell(self, asked, *said, but=None, note=None):
        """A question and what came of it. The thread it was put to knows that, and may need a note instead."""
        items = [dict(type="message", role="user", content=asked), *said]
        if len(self.sides) < self.MOST:         # with all of them there, nobody new has to be told
            self.past += items
        for s in self.sides:
            s.owed += items if s is not but else [note] if note else []

    def cut_off(self, n):
        """Ends answer n, or with hooks of his own only the wait for it: that one writes on by itself."""
        at, thread, turn = self.turn
        if self.several:
            with self.news:
                self.news.notify_all()
        elif at == n and not self.hooks:
            try:
                self.send(dict(id=f"stop-{n}", method="turn/interrupt", params=dict(threadId=thread, turnId=turn)))
            except (OSError, ValueError):       # it has ended by itself
                pass

    def ask(self, text, on_text=None, picture=None):
        self.begin()
        try:
            return self.answer(text, on_text, picture)
        except (OSError, ValueError, RuntimeError):
            if self.blocked:
                raise line.NoReplay(self.BLOCKED) from None
            raise
        finally:
            self.asking = 0

    def answer(self, text, on_text, picture):
        t, last, begun, given_up = Timed(on_text), "", None, lambda: self.several and self.dropped        # begun: the piece of its answer that is still being written
        search = Lookup() if "webSearch" in self.fine else None
        picture = "data:image/png;base64," + picture if picture and self.sees else None
        asked = [*([dict(type="input_image", image_url=picture, detail="high")] if picture else []), dict(type="input_text", text=text)]
        while not (side := next((s for s in self.sides if s.ready), None)):
            self.tidy()
            self.until(lambda: given_up() or not all(s.busy for s in self.sides))
            if given_up():                      # never put, but whoever gave it up counts on it being known
                self.tell(asked, item("user", self.CUT))
                return t.done(search="none" if search else None)
        self.sides = [side, *(s for s in self.sides if s is not side)]
        side.news, side.busy, side.read = collections.deque(), True, False
        try:
            try:
                turn = self.rpc("turn/start", dict(threadId=side.id, effort=self.effort, input=[*([dict(type="image", url=picture)] if picture else []), dict(type="text", text=text)])).get("turn") or {}
            except RuntimeError:
                side.busy = False
                raise
            self.turn = self.number, side.id, turn.get("id")
            turn_id = turn.get("id") if isinstance(turn.get("id"), str) and turn["id"].strip() else None
            if self.dropped:                    # before it had a name
                self.cut_off(self.number)
            while True:
                self.until(lambda: given_up() or side.news)
                if given_up():
                    so_far = "".join(t.out)
                    self.tell(asked, *([item("assistant", so_far)] if so_far else []), item("user", self.CUT), but=side, note=item("user", self.PAST % (json.dumps(so_far, ensure_ascii=False) if so_far else "nothing")))
                    return t.done("" if search else last, search="none" if search else None)
                m = side.news.popleft()
                method, params = m.get("method", ""), m.get("params", {})
                if search and method.startswith("item/") and (not turn_id or params.get("turnId") != turn_id):
                    if method != "item/started" or params["item"].get("type") in self.fine:
                        continue               # an old turn must not supply this answer or its search
                if begun is not None and not self.dropped and (method == "error" and params.get("willRetry") or method == "item/agentMessage/delta" and params.get("itemId", "") != begun):
                    self.kill()                 # the line broke in the middle, and Codex asks anew by itself: its first steps would run a second time. A new planner is told which ones ran
                    raise Cut()
                if search and method == "error":
                    search, last = Lookup(), ""
                elif search and method in ("item/started", "item/completed") and params["item"].get("type") == "webSearch":
                    search.codex(method, params["item"])
                    last = ""
                elif method == "item/agentMessage/delta":
                    begun = params.get("itemId", "")
                    t.add(params["delta"])
                elif method == "item/completed" and params["item"].get("type") == "agentMessage":
                    if search:
                        begun = None
                        if params["item"].get("phase") in (None, "final_answer"):
                            last = params["item"].get("text") or ""
                        continue                # wait for the outcome, even after a final_answer
                    last, begun = params["item"].get("text") or last, None
                    if last and params["item"].get("phase") == "final_answer":
                        break                   # his own Codex hooks run now, and take up to two seconds
                elif method == "turn/completed":
                    turn = params.get("turn", {})
                    if search and (not turn_id or turn.get("id") != turn_id or turn.get("status") != "completed" or turn.get("error")):
                        search, last = Lookup(), ""
                    if turn.get("status") == "failed":
                        why = turn.get("error") or {}
                        if re.search(r"(?i)(?:policy|safety|cyber)(?!_?capacity)", str(why.get("codexErrorInfo") or "")):
                            raise Refused(str(why.get("message"))[:600], "ChatGPT")
                        raise RuntimeError(str(why)[:600])
                    break
            if self.several:
                self.tell(asked, item("assistant", last if search else last or "".join(t.out), phase="final_answer"), but=side)
            return t.done(last, search=search.receipt(not self.dropped) if search else None)
        finally:
            side.news, side.read = None, not given_up()

    def gone(self):
        return self.p.poll() is not None

    def kill(self):
        end(self.p)
        try:
            self.p.stdin.close()                # installed with npm, Codex runs behind a codex.cmd, and only that one has ended. The real one ends with its input
        except (OSError, ValueError):
            pass

    def close(self):
        """An answer that is still running out, with his hooks behind it, gets its time first."""
        def leave():
            with self.news:
                self.news.wait_for(lambda: self.over or not any(s.busy for s in self.sides), 60)
            self.kill()
        threading.Thread(target=leave, daemon=True).start() if self.hooks and any(s.busy for s in self.sides) else self.kill()


class Cut(RuntimeError):
    """The line broke in the middle of an answer. In the words that line.py knows, so that a request can go on from where it is."""

    def __init__(self):
        super().__init__("connection closed before the answer was over")


def broken(e, lib):
    """Did the line break, and not the service say something? The libraries pass on what happens in the middle of an answer as it is."""
    return isinstance(e, (lib.APIConnectionError, Cut, OSError)) or type(e).__module__.split(".")[0].startswith(("httpx", "httpcore"))


DONE = re.compile(rb"(?:^|\n)data: ?\[DONE\]")
REST = 2                                        # seconds for the few bytes behind it


def kept_open(lib, **way):
    """The line to a service with a key, open for a minute after each answer. The library hangs up after five seconds, and he mostly takes longer than that until his next request:
    then each one waited for a new line first, which is three trips to the service and back instead of one. way: which way out it takes, see outward()."""
    usual = lib.DEFAULT_CONNECTION_LIMITS
    web = sys.modules[type(usual).__module__.partition(".")[0]]         # httpx, or what a newer library has in its place

    unread = set()                              # answers whose last few bytes are still to come

    class ToTheEnd(web.SyncByteStream):
        """OpenAI's library stops reading at the word DONE, just before the very end, and a line that was not read to its end cannot be used again.
        So the last few bytes are read here, beside everything else. An answer that is cut off before that word is closed at once, as ever: the service has to stop writing."""

        def __init__(self, inner, wire):
            self.inner, self.wire, self.bits, self.tail, self.over = inner, wire, iter(inner), b"", False
            self.lock, self.ended = threading.Lock(), False

        def __iter__(self):
            for bit in self.bits:
                self.tail = self.tail[-16:] + bit
                self.over = self.over or bool(DONE.search(self.tail))
                yield bit

        def close(self):
            if self.over:
                unread.add(self)
                late = threading.Timer(REST, self.cut)
                late.daemon = True
                late.start()
                threading.Thread(target=self.finish, args=(late,), daemon=True).start()
            else:
                self.inner.close()

        def cut(self):
            """The service said DONE and then never ended. Closing the line does not wake the thread that reads from it. This does."""
            with self.lock:                     # not a line that is whole again: the next question may be on it
                if not self.ended:
                    try:
                        self.wire.get_extra_info("socket").shutdown(socket.SHUT_RDWR)
                    except Exception:           # gone already
                        pass

        def finish(self, late):
            try:
                for _ in self.bits:
                    pass
            except Exception:                   # the line is gone, then the next question opens another one
                pass
            finally:
                late.cancel()
                with self.lock:
                    self.ended = True
                unread.discard(self)
                self.inner.close()

    class Client(lib.DefaultHttpxClient):
        def close(self):                        # the brain is closed: nothing goes on reading
            for s in list(unread):
                s.cut()
            super().close()

    def whole(response):
        response.stream = ToTheEnd(response.stream, response.extensions.get("network_stream"))
    return Client(limits=type(usual)(max_connections=usual.max_connections, max_keepalive_connections=usual.max_keepalive_connections, keepalive_expiry=60),
                  event_hooks=dict(request=[watch_request], response=[watch_response, whole]), **way)


class Web(Warm):
    """What the two brains that are reached over HTTP have in common. They start nothing and keep the conversation here."""
    dead, stream, rules, asking, dropped, guess = False, None, "", False, False, False
    out, way = None, ""         # out: the library and the address, for a service with a key; way: how it went there when that was last looked at

    def goes(self, lib, address):
        self.out, self.way = (lib, address), ways(address)
        return outward(lib, address, self.way)

    def moved(self, e):
        """Nobody got through. Is the way out another one by now, as after the laptop came home from the office? Then it takes that one, and the question can be asked again at once."""
        if not self.out or self.dead or self.dropped or isinstance(e, self.lib.APITimeoutError) and type(e.__cause__).__name__ != "ConnectTimeout":
            return False
        parts.anew()
        if ways(self.out[1]) == self.way:
            return False
        old, self.client = self.client, self.client.with_options(http_client=self.goes(*self.out))
        old.close()
        self.dead and self.client.close()       # it was stopped meanwhile
        return not self.dead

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
        value = parts.key(name)
        if not value:
            raise Down(f"There is no key in {name}. Set that variable in Windows, then try again.")
        return value


def ways(address):
    """The proxies in the variables or in Windows' settings, or else the one that a script names there for this address. Nothing for a PC nearby."""
    u = urlsplit(address)
    return "" if parts.beside(u.hostname) else urllib.request.getproxies() or parts.scripted(u.hostname, u.port or (443 if u.scheme == "https" else 80))


REDIRECTS = (301, 302, 303, 307, 308)
DIRECT_URL = "The model server redirected the request. I stopped there. Check the provider's API base URL and use the direct address."


def outward(lib, address, way):
    """The way out for a service with a key. The libraries know the proxy in Windows' settings, but not the one that a script names there."""
    # A 307 or 308 could resend the whole prompt and screenshot elsewhere.
    return kept_open(lib, verify=parts.trusted(), proxy=way if way and isinstance(way, str) else None,
                     trust_env=not parts.beside(urlsplit(address).hostname), follow_redirects=False)


class AnthropicBrain(Web):
    """Claude with an API key, through Anthropic's own library."""
    sees = True
    long, hurry, keeps = LONG, HURRY, False # half an answer cannot stay in its conversation, so the question goes as well

    def __init__(self, model, system, key="ANTHROPIC_API_KEY", effort="low", web=False, client=None):
        system = wording(system, self.short)
        import anthropic
        self.lib, self.name, self.effort, self.talk, self.kept = anthropic, model, effort, [], key
        self.client, self.rules = client or anthropic.Anthropic(api_key=self.key(key), max_retries=0, http_client=self.goes(anthropic, os.environ.get("ANTHROPIC_BASE_URL") or "https://api.anthropic.com")), system        # busy.py asks again
        self.system = [dict(type="text", text=system, cache_control=dict(type="ephemeral", ttl="1h"))]        # long, and the same all day
        self.tools = dict(tools=[dict(type="web_search_20260318", name="web_search", max_uses=2)]) if web else {}

    def ask(self, text, on_text=None, picture=None):
        t = Timed(on_text)
        search = Lookup() if self.tools else None
        content = [dict(type="text", text=text)]
        if picture and self.sees:
            content.insert(0, dict(type="image", source=dict(type="base64", media_type="image/png", data=picture)))
        before, tries, a = len(self.talk), busy.Tries(self, "Anthropic"), self.lib
        self.asking, self.dropped = True, False
        self.talk.append(dict(role="user", content=content))

        def wanted():
            if self.dead or self.dropped:
                raise RuntimeError("stopped" if self.dead else "dropped")

        try:
            while True:
                wanted()                        # including a retry or search continuation
                n = len(t.out)
                try:
                    with self.client.messages.stream(model=self.name, max_tokens=32000, system=self.system, messages=self.talk, cache_control=dict(type="ephemeral"),
                                                     output_config=dict(effort=self.effort), **self.tools) as self.stream:
                        for piece in self.stream.text_stream:
                            wanted()
                            t.add(piece)
                            wanted()            # the callback can drop even the last piece
                        m = self.stream.get_final_message()
                    wanted()
                except Exception as e:
                    if len(t.out) == n and (isinstance(e, a.APIConnectionError) and self.moved(e) or tries.again(e)):
                        continue
                    if self.dropped:            # while it waited
                        raise RuntimeError("dropped") from e
                    if len(t.out) > n and busy.cut(e) and not self.dead:
                        raise line.Broke("Anthropic") from e
                    raise
                if u := getattr(m, "usage", None):
                    old, new = (getattr(u, k, 0) or 0 for k in ("cache_read_input_tokens", "cache_creation_input_tokens"))
                    self.spent((u.input_tokens or 0) + new + old, old, u.output_tokens or 0)
                if m.stop_reason == "refusal":
                    raise Refused(str(getattr(getattr(m, "stop_details", None), "explanation", "") or "refusal")[:600])
                if search:                     # a pause_turn can split a tool call, its result and the answer
                    search.anthropic(m.content)
                kept = [b for b in m.content if b.type != "text" or b.text.strip()]          # it may end without a word, and the service refuses every later question of a conversation with an empty answer in it, or with one that ends in a thought
                if not kept and not t.out and m.stop_reason != "pause_turn":
                    raise Down("Claude gave no answer. Ask me once more.")
                self.talk.append(dict(role="assistant", content=kept if kept and "thinking" not in kept[-1].type else kept + [dict(type="text", text="...")]))         # else as it came, thinking included: the service checks that
                if m.stop_reason != "pause_turn":
                    break
            at = max((i for i, b in enumerate(m.content) if b.type.endswith("tool_result")), default=-1)      # what it says after its last search
            before = None
            final = "".join(b.text for b in m.content[at + 1:] if b.type == "text")
            return t.done(final, search=search.receipt(m.stop_reason == "end_turn" and not self.dropped) if search else None)
        except Exception as e:
            if busy.status(e) in REDIRECTS:
                raise Down(DIRECT_URL) from None
            known = self.trouble(e)
            raise known from (e if known is not e else None)
        finally:
            self.stream, self.asking = None, False
            if before is not None:              # a question without an answer does not stay in the conversation
                del self.talk[before:]

    def trouble(self, e):
        if not isinstance(e, self.lib.APIStatusError) and (why := parts.unsealed(e, "Anthropic")):
            return Down(why)
        if isinstance(e, self.lib.APIError) or broken(e, self.lib):         # the second one: the line broke in the middle of an answer, and the library may let that through as it is
            return broke(e, "Anthropic", self.name, self.kept, begun=self.stream is not None)
        return e


ENDING = re.compile(r'^[ \t]*\{"do": ?"(?:done|ask|fail|look)".*\}[ \t]*$', re.M)


def circles(text):
    """Small models can get stuck and say the same thing for ever. Is that what the end of this looks like?"""
    m = re.search(r"(.{3,200}?)\1{7,}$", text[-2400:], re.S)
    return bool(m) and len(m[0]) >= 240 and len(set(re.findall(r"\w", m[1]))) > 1


ENDS = set()                    # the servers and models that say how an answer ended. Not all do


# Each reader runs exactly one SDK call. HTTP/1.1 lends it one connection until
# response_closed, even if the SDK is still decoding the last event afterwards.
reading = threading.local()


class PendingReply:
    def __init__(self, cancelled):
        self.stop, self.lock, self.wire = threading.Event(), threading.Lock(), None
        self.cancelled = cancelled

    def check(self):
        # The SDK can be preparing a request while the caller drops it.
        # A later ask resets the brain's flag, never this reader's own stop.
        if self.stop.is_set() or self.cancelled():
            self.stop.set()
            raise RuntimeError("cancelled")

    def trace(self, name, info):
        if name in ("http11.send_request_headers.started", "http11.send_request_body.started"):
            self.check()
        elif name in ("connection.connect_tcp.complete", "connection.start_tls.complete"):
            self.using(info.get("return_value"))
        elif name == "http11.response_closed.started":
            self.using(None)                    # before this connection can go back into the pool

    def using(self, wire):
        with self.lock:
            self.wire = wire
            if self.stop.is_set():
                self.wake()

    def wake(self):
        if self.wire is not None:
            try:
                self.wire.get_extra_info("socket").shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass
            self.wire = None

    def cancel(self):
        with self.lock:
            self.stop.set()
            self.wake()


def watch_request(request):
    pending = getattr(reading, "reply", None)
    if pending:
        pending.check()
        request.extensions["trace"] = pending.trace


def watch_response(response):
    if response.http_version != "HTTP/1.1":
        return
    wire = response.extensions.get("network_stream")
    if wire is None:
        return
    pending = getattr(reading, "reply", None)
    if pending:
        pending.using(wire)
    # A pooled line has no connect event on its next request. Bind it on
    # the first write, before the server can stall awaiting headers. Never
    # keep the previous reader or guess which socket a pool will lend.
    try:
        if getattr(wire.write, "_watched", False):
            return
        original = weakref.WeakMethod(wire.write)

        def write(*args, **kwargs):
            send = original()
            if owner := getattr(reading, "reply", None):
                owner.using(send.__self__)
            return send(*args, **kwargs)

        write._watched = True
        wire.write = write
    except (AttributeError, TypeError):
        # Other transports may expose only a read-only stream. The connect
        # and response hooks still handle new lines and open responses.
        pass


def interruptible(slots, request, cancelled, dispatch=None):
    """Only the HTTP reader can block on a server. Keep callbacks and the conversation
    on the asking thread. A cancelled reader owns only its old stream and mailbox."""
    if cancelled():
        return
    if not slots.acquire(blocking=False):
        raise Down("The model server is still busy with interrupted requests. Please try again shortly.")
    inbox, pending = queue.Queue(16), PendingReply(cancelled)
    stop = pending.stop

    def send(item):
        while not stop.is_set():
            try:
                inbox.put(item, timeout=.05)
                return True
            except queue.Full:
                pass
        return False

    def receive():
        stream = None
        error = None
        try:
            with pending.lock:
                if stop.is_set() or cancelled():
                    return
                if dispatch:
                    dispatch()
            reading.reply = pending
            try:
                stream = request()
                if not stop.is_set() and send(("opened", stream)):
                    for part in stream:
                        if not send(("data", part)):
                            break
            finally:
                del reading.reply
                pending.using(None)
        except BaseException as e:
            error = e
        finally:
            try:
                if hasattr(stream, "close"):
                    stream.close()
            except Exception:
                pass
            slots.release()
            send(("end", error))

    try:
        threading.Thread(target=receive, daemon=True, name="model response").start()
    except BaseException:
        slots.release()
        raise
    try:
        while not cancelled():
            try:
                kind, value = inbox.get(timeout=.04)
            except queue.Empty:
                continue
            if cancelled():
                return
            if kind == "end":
                if value is not None:
                    raise value
                return
            yield kind, value
    finally:
        pending.cancel()


class OpenBrain(Web):
    """Anything that speaks OpenAI's chat protocol: OpenAI and OpenRouter with a key, or Ollama, LM Studio, llama.cpp and vLLM without one."""
    keeps, short = True, False

    def __init__(self, model, system, address=None, key=None, effort="", context=None, sees=True, extra=None, client=None, own=None):
        self.tells, self.counts, self.tries = "⟦" in system, True, None      # is it told of a window only what changed, and does this server take the word that asks for the number of tokens
        system = wording(system, self.short)
        import openai
        self.lib, self.name, self.sees, self.where = openai, model, sees, re.sub(r"^https?://|/v1/?$", "", address or "api.openai.com")
        self.called, self.kept = whynot.at(address), key or ""          # how he hears of it, and which variable has the key
        own = not key if own is None else own       # his own server, whether it wants a key or not
        self.near = own and (not address or parts.near(address)) or self.called in ("Ollama", "LM Studio", whynot.HOME)
        self.client = client or openai.OpenAI(base_url=address, api_key=self.key(key) if key else "none", max_retries=0, timeout=openai.Timeout(300 if own else 180, connect=5),       # at home it may load the model first, without a word. busy.py asks again
                                              http_client=self.goes(openai, address or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com") if key and not (own and parts.near(address or "") or parts.at_home(dict(use="api", address=address or ""))) else openai.DefaultHttpxClient(event_hooks=dict(request=[watch_request], response=[watch_response]), verify=(address or "").startswith("http://") or parts.trusted(), trust_env=False, follow_redirects=False))      # a model at home: past every proxy, and nowhere else
        if not client and address and not re.search(r"(?:^|\.)api\.openai\.com$", parts.urlsplit(address).hostname or ""):       # eu.api.openai.com is OpenAI too
            self.client.organization = self.client.project = None       # the library takes them from Windows' variables and would tell every service, not only OpenAI
        self.more = dict(**(dict(reasoning_effort=effort) if effort else {}), **(dict(extra_body=extra) if extra else {}))
        self.guess = bool(not own and effort)       # not every service knows that word: see ask
        self.readers = threading.BoundedSemaphore(4)  # timeouts bound the life of a server that never replies
        self.talk, self.rules, self.slow, self.cut = [dict(role="system", content=system)], system, own, 0
        self.routed, self.fit, self.went = parts.routed(dict(use="api", maker="openai", address=str(getattr(self.client, "base_url", None) or address or ""), model=model, extra=extra)), 0, True       # fit: until when what its list said counts, went: did a try with this picture go out. See cleared
        self.careful, self.plans, self.form, self.muses = own, False, None, False       # does it write steps, what keeps it to them, and does it think first
        self.room = 3 * context if context else 4 * LONG        # characters, see weigh(); a little under what fits, so an answer still does
        self.warmed = address if address and own and parts.at_home(dict(address=address)) else None
        self.long = min(LONG, self.room // 2)
        self.most = 300 if own else 1200        # seconds for one answer

    def warm(self, ask=None):
        """A model at home mostly has room for one conversation. Whatever else is read ahead pushes the planner's rules out again, and reading those takes seconds. So only the planner is warmed up, and it says so by what it asks."""
        return super().warm(ask) if ask else self if self.slow else super().warm()

    def wrote(self, steps):
        """A model copies its own habits: after one badly written answer the next is nearly always bad too. So it only ever sees good ones."""
        if steps and self.talk[-1]["role"] == "assistant" and self.talk[-1]["content"].strip() != steps:
            self.talk[-1]["content"] = steps

    def slipped(self):
        """It ignored the effort setting or its answer could not be read. The server keeps the next one to the form of a step, if it can, and with a small model all that follow."""
        if self.plans and small.FORM.setdefault((self.where, self.name), True):
            self.form = small.form(self)

    def unformed(self):
        """This server does not know the form, takes no notice of it, or stops the model from thinking first, which a small one needs more."""
        small.FORM[self.where, self.name], self.form = False, None

    def at_once(self):
        """Without thinking first, unless the setup says how much. Not every server knows that word: see ask."""
        if "reasoning_effort" not in self.more:
            self.more["reasoning_effort"], self.guess = "none", True

    @staticmethod
    def weigh(text):
        """Its length in characters as English has them, three or more to a token. In Chinese, Japanese, Korean, Hindi or Thai one character is up to a whole token, so it counts as three."""
        return len(text) if text.isascii() else 3 * len(text) - 2 * len(WIDE.sub("", text))

    @classmethod
    def size(cls, m, picture=6000):
        return cls.weigh(m["content"]) if isinstance(m["content"], str) else sum(cls.weigh(p.get("text", "")) or picture for p in m["content"])

    @staticmethod
    def words(m):
        """The characters of text alone. A picture is a few thousand tokens to one model and 256 to another, so it says nothing about how much was read."""
        return len(m["content"]) if isinstance(m["content"], str) else sum(len(p.get("text", "")) for p in m["content"])

    @property
    def place(self):
        """The number of the question that comes next. Only a brain that has to forget some by itself has this."""
        return self.cut + len(self.talk) // 2

    def forgets(self, number, more):
        """Does it have to forget this question to make room for so many characters more?"""
        sizes = list(map(self.size, self.talk))
        while number >= self.cut and len(sizes) > 2 and sum(sizes) + more > self.room:
            del sizes[1:3]
            number -= 1
        return number < self.cut

    def ask(self, text, on_text=None, picture=None):
        if picture and not self.sees:
            text, picture = text + sent.NO_PICTURE, None
        self.talk.append(dict(role="user", content=[dict(type="image_url", image_url=dict(url="data:image/png;base64," + picture)), dict(type="text", text=text)] if picture else text))
        while len(self.talk) > 2 and sum(map(self.size, self.talk)) > self.room:
            del self.talk[1:3]                  # the oldest question and its answer
            self.cut += 1
        t = Timed(on_text)
        # drop() tells the planner whether it can refer back to this question.
        # Starting the SDK alone is no evidence that the server received it.
        self.keeps = False
        self.asking, self.dropped, self.tries, self.went = True, False, busy.Tries(self, self.called), False
        try:
            try:
                while self.read(t):             # once more
                    pass
            except Down as e:
                if t.out or self.cancelled() or not self.guess or getattr(e.__cause__, "status_code", 0) not in (400, 422) or busy.known(e.__cause__):
                    raise
                del self.more["reasoning_effort"]       # it does not take that word, so it is asked without
                self.guess = False
                while self.read(t):
                    pass
        except BaseException:
            self.talk.pop()                     # a question without an answer does not stay in the conversation
            raise
        finally:
            self.asking = False
        if not self.keeps and not t.out:
            self.talk.pop()                     # no later request may carry even the text of an unsent question
            return t.done()
        if self.dropped:
            self.unseen(self.talk[-1:])         # keep the words, but never resend a cancelled picture, even after partial output
        self.talk.append(dict(role="assistant", content="".join(t.out) or "..."))        # cut short, the question stays: what was read once is not read again
        self.warmed and busy.awake(self.warmed, self.name)
        return t.done()

    def kill(self):
        super().kill()
        self.warmed and busy.let_go(self.warmed, self.name)

    close = kill

    def tighter(self, e):
        """The server says that it was too much, so the talk had fewer tokens to a character here than usual. From now on it remembers half. One that is told only what changed in a window
        may just have forgotten that window, so its question is not put again as it is: whoever asked tells all of it anew."""
        if len(self.talk) < 3:
            return False
        self.room = sum(map(self.size, self.talk)) // 2
        self.long = min(self.long, self.room // 2)
        if self.tells:
            raise line.Broke(self.called, whynot.of_service("long", self.called, self.name, home=self.near))
        while len(self.talk) > 2 and sum(map(self.size, self.talk)) > self.room:
            del self.talk[1:3]
            self.cut += 1
        return True

    @staticmethod
    def unseen(talk):
        """Takes the pictures out of these questions. True if there were any."""
        had = [m for m in talk if not isinstance(m["content"], str)]
        for m in had:
            m["content"] = "\n".join(p["text"] for p in m["content"] if "text" in p) + "\n(There was a picture with this. It is gone now.)"
        return bool(had)

    def cleared(self):
        """Before a picture goes to TrustedRouter's verified route, also one from earlier that is still in the conversation: its list has to say that the route is kept to verified companies and takes pictures.
        If not, a question with a picture stays here, and the older pictures come out, so that he can go on without them. False if he dropped the question meanwhile."""
        shown, why = not isinstance(self.talk[-1]["content"], str), ""
        if all(isinstance(m["content"], str) for m in self.talk):
            return True
        if not self.dropped and time.monotonic() >= self.fit:
            try:
                models = self.client.models
                listing = interruptible(self.readers, lambda: (models.list(timeout=10),), self.cancelled)
                rows = [value for kind, value in listing if kind == "data"]
                if self.cancelled():
                    if self.dead:
                        raise RuntimeError("stopped")
                    return False
                row = next((m.to_dict() for m in rows[0].data if m.id == parts.ROUTE), None)
                takes = row and row["architecture"]["input_modalities"]
                if not row:
                    why = f"TrustedRouter does not list {parts.ROUTE} right now."
                elif not row["trustedrouter"]["default_min_privacy_tier"] >= 3:
                    why = f"TrustedRouter no longer says that {parts.ROUTE} is kept to companies it has verified."
                elif not isinstance(takes, list) or "image" not in takes:
                    why = "No company that TrustedRouter has verified takes pictures right now."
                else:
                    self.fit = time.monotonic() + 60
            except Exception:                   # not reached, or not in the form that is known: then nobody has said yes
                why = f"I could not find out from TrustedRouter whether {parts.ROUTE} takes pictures right now."
        if self.dead:
            raise RuntimeError("stopped")
        if why:
            self.unseen(self.talk)
        if self.dropped or not why:
            return not self.dropped
        if shown:
            raise Unchecked(why, "The first try broke off, and I did not send your picture again." if self.went else "")
        return True

    def cancelled(self):
        return self.dead or self.dropped

    def read(self, t):
        """One answer. True if there was none, and it is worth asking once more."""
        if self.routed and not self.cleared():
            return
        o, sent, used, why = self.lib, sum(self.size(m, 0) for m in self.talk), None, None
        hidden = Hidden(lambda text: None if self.cancelled() else t.add(text))
        wrote, looked, mused = "", 0, False     # everything it writes, its thoughts as well
        before = self.went
        def dispatched():
            self.went = True
        reply = None
        try:
            create = self.client.chat.completions.create
            request = dict(model=self.name, messages=copy.deepcopy(self.talk), stream=True,
                           **(dict(stream_options=dict(include_usage=True)) if self.counts else {}),
                           **self.more, **(dict(response_format=self.form) if self.form else {}))
            reply = interruptible(self.readers, lambda: create(**request), self.cancelled, dispatched)
            for kind, chunk in reply:
                if kind == "opened":
                    self.keeps, self.stream = True, chunk
                    continue
                used = getattr(chunk, "usage", None) or used
                for c in getattr(chunk, "choices", None) or ():       # not every server sends all that belongs in there
                    if not getattr(c, "delta", None):
                        why = getattr(c, "finish_reason", None) or why
                        continue
                    if getattr(c.delta, "refusal", None):
                        raise Refused(c.delta.refusal[:600], self.name)
                    hidden.add(c.delta.content or "")
                    if self.cancelled():
                        break
                    thought = getattr(c.delta, "reasoning_content", None) or getattr(c.delta, "reasoning", None)
                    wrote += c.delta.content or (thought if isinstance(thought, str) else "")
                    mused = mused or bool(thought.strip() if isinstance(thought, str) else thought) or hidden.mused
                    why = c.finish_reason or why
                if len(wrote) - looked > 300:
                    looked = len(wrote)
                    if circles(wrote):
                        if self.plans and (m := ENDING.search("".join(t.out))):       # it wrote its ending and then again and again: up to the first one it is a good answer, and nothing runs after that
                            t.out[:] = [m.string[:m.end()]]
                            return
                        raise Repeated(f"{self.name} got stuck repeating itself. Ask me once more. If it happens often, use a larger model.")
                if time.perf_counter() - t.start - self.tries.waited > self.most:
                    raise Down(whynot.of_service("late", self.called, self.name, home=self.near))
        except Exception as e:
            self.fit = 0                        # whatever is tried next, its list is read anew first
            if isinstance(e, o.APIStatusError): # an HTTP reply, including a busy server awaiting a retry
                self.keeps = True
            if type(e.__cause__).__name__ in ("ConnectError", "ConnectTimeout"):
                self.went = before              # nobody was reached, so nothing went
            if not (isinstance(e, o.APIError) or busy.cut(e) or busy.late(e)):          # the last two: the line broke in the middle of an answer, and the library lets that through as it is
                raise
            if not t.out and (isinstance(e, o.APIConnectionError) and self.moved(e) or self.tries.again(e)):
                return True
            if self.dead:                       # maybe while it waited
                raise RuntimeError("stopped") from e
            if self.dropped:
                return
            return self.trouble(e, t, wrote)
        finally:
            if reply is not None:
                reply.close()
            self.stream = None
        if self.dead:
            raise RuntimeError("stopped")
        if self.dropped:
            return
        read, old = getattr(used, "prompt_tokens", None) or 0, getattr(getattr(used, "prompt_tokens_details", None), "cached_tokens", None) or 0
        if why:
            ENDS.add((self.where, self.name))
        elif not used and (self.where, self.name) in ENDS:      # it always says how it ended, and not now: the line was cut without an error, and half an answer is none
            raise RuntimeError("connection closed in the middle of the answer")
        if used:
            self.spent(read, old, getattr(used, "completion_tokens", None) or 0)
        hidden.end()
        quiet = self.more.get("reasoning_effort") == "none"
        if not self.form and quiet and mused:       # noticed at warm-up, in time for the first request
            self.slipped()
        elif self.form and (not small.KEPT.match("".join(t.out)) or self.muses and not mused and not quiet):
            self.unformed()
        elif self.form and not self.rules.startswith(small.RULES):      # a large model slips once in a long while, and would write slower for the rest of the day
            small.FORM.pop((self.where, self.name), None)
            self.form = None
        self.muses = self.muses or mused
        if why == "content_filter":
            raise Refused("content filter", self.name)
        if read and read + old < sent / 9:      # some servers silently drop the beginning, and with it every rule it has. old: a few leave out what they still knew, and one that lost the beginning knows nothing any more
            raise Down(f"{self.name} only read a part of what I sent. Give it a longer context, 32,000 tokens or more.")
        if not t.out:
            if self.slow and why == "stop" and not wrote and not self.dropped and not self.tries.once:
                self.tries.once = True          # a local model ended cleanly without a single token. Nothing has run, so ask once more
                return True
            raise Down(f"{self.name} gave no answer" + (" before it ran out of room. Give it a longer context, 32,000 tokens or more." if why == "length" and self.near else ". Ask me once more."))

    def trouble(self, e, t, wrote):
        """It did not work, and the same again would not help. Raises why, for him, or says like read() that it can be asked in another way."""
        o, n, begun = self.lib, busy.status(e), self.stream is not None
        if n in REDIRECTS:
            raise Down(DIRECT_URL) from None
        if self.routed and n == 400 and "No route candidates" in busy.said(e):          # its list knows who may take it, not who is there
            shown = not isinstance(self.talk[-1]["content"], str)
            if t.out:
                raise Unchecked("TrustedRouter stopped partway through the answer.", "I did not ask again.", shown) from e
            if not shown and self.unseen(self.talk):        # maybe only the picture from before was too much
                return True
            raise Unchecked("No company that TrustedRouter has verified can take that right now.", "TrustedRouter got it and passed it on to nobody.", shown) from e
        if not t.out and n in (400, 422) and self.counts and re.search(r"stream_options|include_usage", busy.said(e)):
            self.counts = False
            return True
        if not t.out and busy.full(e) and self.tighter(e):
            return True
        if self.form and not wrote and not busy.known(e) and (not begun and n not in (0, 401, 404) or begun and not busy.cut(e) and not busy.late(e)):        # asked again without it. Nothing has come in yet. Some say 400 to a form they cannot use, some 500, some 200 and then what went wrong
            self.unformed()
            return True
        if not isinstance(e, o.APIStatusError):
            if why := parts.unsealed(e, self.where, own=self.slow):
                raise Down(why) from e
            if begun and busy.cut(e):           # a line that worked broke: whoever waits for it goes on once it is back
                raise line.Broke(self.called) from e
            if begun and line.BROKEN.search(str(e)):        # a line further on broke: asked again by whoever waits for it
                raise e
        raise broke(e, self.called, self.name, self.kept, self.near, begun=begun) from e


class Hidden:
    """Some local models write their thinking into the answer, between <think> marks. That part is not for anybody."""

    def __init__(self, put):
        self.put, self.held, self.inside, self.begun, self.mused = put, "", False, False, False

    def add(self, text):
        self.held += text
        while self.held:
            mark = "</think>" if self.inside else "<think>"
            at = self.held.find(mark)
            if at >= 0:
                self.out(self.held[:at])
                self.held, self.inside = self.held[at + len(mark):], not self.inside
                continue
            keep = next((n for n in range(min(len(mark) - 1, len(self.held)), 0, -1) if mark.startswith(self.held[-n:])), 0)
            self.out(self.held[:len(self.held) - keep])
            self.held = self.held[len(self.held) - keep:]
            return

    def out(self, text):
        if self.inside:
            self.mused = self.mused or bool(text.strip())       # empty marks do not count
            return
        text = text if self.begun else text.lstrip()        # models like to start with an empty line
        self.begun = self.begun or bool(text)
        self.put(text)

    def end(self):
        if not self.inside:
            self.out(self.held)
        self.held = ""


def lost(brain, e):
    """Would a new conversation help against this? His sign-in changed, or the program behind it ended."""
    ended = isinstance(e, OSError) and e.errno in (errno.EPIPE, errno.EINVAL)            # nobody reads at the other end: Windows says so with 22, and a moment before the program counts as ended
    return not isinstance(e, (Refused, Down)) and (ended or brain.gone() or chatgpt.signed_out(e) or bool(re.search(r"(?i)/login|oauth token|authentication_error|^\w+ exited", str(e))))


def make(role, system, web=False, setup=None):
    """A brain for this role, "brain" (plans), "thinker" or "helper", as the setup says. web: it may search the web, if this kind can."""
    setup = setup or parts.now()
    m = setup[role]
    where = parts.where(m)
    try:
        one = made(m, system, web)
    except Exception as e:
        e.asked = where[0]                      # so that he is told the right name
        raise
    # Plans and the Anthropic API accept pictures by default. The caller needs to know before taking one.
    one.sees = m.get("sees", True) and role not in setup.get("_text_only", ()) and getattr(one, "sees", True)
    b = sent.watch(line.guard(meter.watch(one, m), where), m, system, web)
    b.runs = m                                  # spare.py looks there whether it was the spare that broke off
    return b


def holds(m):
    """(characters after which a conversation with this model gets slow, does it take seconds to read). As the brain itself has it, but nothing is started to find out."""
    if m["use"] in ("claude", "chatgpt") or m.get("maker") == "anthropic":
        return LONG, False
    return min(LONG, (3 * m["context"] if m.get("context") else 4 * LONG) // 2), m["use"] == "local"


def made(m, system, web):
    use = m["use"]
    def configured(b):
        if not m.get("sees", True):
            b.sees = False
        return b

    if use == "claude":
        return configured(ClaudeBrain(m["model"], system, m["effort"], "WebSearch" if web else "", plan_only=m.get("plan_only", False)))
    if use == "chatgpt":
        return configured(CodexBrain(m["model"], system, m["effort"], "priority", web))
    if use == "api" and m["maker"] == "anthropic":
        parts.check_address(m["maker"], m.get("address"))
        return configured(AnthropicBrain(m["model"], system, m["key"], m["effort"], web))
    if use == "local":
        m = dict(m, address=parts.nearest(m["address"]))
    plans = use == "local" and "⟦" in system           # only the planner's instructions have the two ways to write a step
    b = OpenBrain(m["model"], small.rules(system, m) if plans else system, m.get("address"), m.get("key"), m["effort"], m.get("context"), m["sees"], m.get("extra"), own=use == "local")
    b.plans, b.form, b.home = plans, small.form(b) if plans else None, use == "local"
    b.reads_ahead = b.home and b.slow and parts.near(m["address"]) and not parts.cloud(m)       # even at localhost, Ollama can pass the window on
    return b


def searches(role="brain", setup=None):
    """Can this kind look things up on the web by itself?"""
    m = (setup or parts.now())[role]
    return m["use"] in ("claude", "chatgpt") or m.get("maker") == "anthropic"
