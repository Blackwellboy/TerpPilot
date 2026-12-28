"""Brains that are reached over HTTP: Anthropic's Messages API with a key, and whatever speaks OpenAI's chat protocol: OpenRouter and the like with a key, or
LM Studio, llama.cpp and vLLM on this PC or in the user's own network. Ollama is spoken to in its own words, because only those can ask for enough room.

Python's own http.client does it. No distribution carries a library for this, and here a stop has to end an answer at once, from any thread, by cutting the line.
Rules that hold for all of them:
  - What is in the windows goes over plain http only to this PC and to the user's own network. A key goes over plain http to this PC only.
  - A question, and the key with it, goes to the address that was entered. Nobody can send it on to another one.
"""
from __future__ import annotations

import base64
import http.client
import ipaddress
import json
import queue
import re
import socket
import ssl
import threading
import time
import urllib.request
from typing import Callable, Iterator
from urllib.parse import urlsplit

from .. import core
from . import program
from .program import Refused

ANTHROPIC = "https://api.anthropic.com"
VERSION = "2026-10-21"
CONTEXT = 32_768                        # tokens a local model is given
PROGRAMS = {11434: "Ollama", 1234: "LM Studio", 8080: "llama.cpp", 8000: "vLLM"}
LINE = 1 << 24
HABITS: dict[tuple, bool] = {}          # does this model write its thoughts into the answer, and mark only where they end?


# ---- where an address leads ----

def host_of(address: str) -> str:
    try:
        return (urlsplit(address).hostname or "").lower()
    except ValueError:
        return ""


def _private(ip: str) -> bool:
    """An address that only exists inside a network. 100.64/10 is what Tailscale gives."""
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
        a = getattr(a, "ipv4_mapped", None) or a
        return a.is_loopback or a.is_link_local or any(a.version == n.version and a in n for n in _NETS)
    except ValueError:
        return False


_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fc00::/7")]


def is_here(address: str) -> bool:
    """This PC itself."""
    h = host_of(address)
    try:
        return h == "localhost" or ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def is_home(address: str) -> bool:
    """This PC, or a machine in the same private network."""
    h = host_of(address)
    if not h:
        return False
    if "." not in h and ":" not in h or h.endswith((".local", ".lan", ".home.arpa", ".internal", ".ts.net")):
        return True
    return _private(h)


def leads_away(found: list[str]) -> bool:
    """A name such as bigbox.local says "at home", but the network decides where it leads.
    A machine at home may have a public IPv6 address as well, so that one counts only when there is no other."""
    four = [a for a in found if ":" not in a]
    return not all(map(_private, four)) if four else bool(found) and not any(map(_private, found))


def _look_up(host: str, port: int) -> list[str]:
    for name in (host, host + ".local") if "." not in host and ":" not in host and host != "localhost" else (host,):       # "bigbox" may be a name only ssh knows
        try:
            return list(dict.fromkeys(a[4][0] for a in socket.getaddrinfo(name, port, type=socket.SOCK_STREAM)))
        except OSError:
            continue
    raise core.Down(f"This computer cannot find a machine called {host}. A name from your ssh settings does not count here: use its IP address." if is_home(f"http://{host}") else f"{host} cannot be reached. Is this computer online?")


# ---- one answer on its way ----

class Job:
    """One request. over() ends it from any thread, whatever it is waiting for."""

    def __init__(self):
        self.q: queue.SimpleQueue = queue.SimpleQueue()
        self.lock, self.sock, self.dead = threading.Lock(), None, False

    def hold(self, sock: socket.socket | None) -> None:
        with self.lock:
            self.sock = sock
            if self.dead and sock:
                self._cut(sock)
        if self.dead:
            raise core.Halt()

    @staticmethod
    def _cut(sock) -> None:
        try:
            socket.socket.shutdown(sock, socket.SHUT_RDWR)      # wakes up whoever reads from it. Not the polite goodbye of TLS, which could wait
        except OSError:
            pass

    def over(self) -> None:
        with self.lock:
            self.dead = True
            if self.sock:
                self._cut(self.sock)
        self.q.put(("halt", None))


class Unknown(Exception):
    """The server does not take one of the extra words in the request. Asked again without them."""


class Hidden:
    """Some local models write their thinking into the answer, between <think> marks. That part is not for anybody."""

    def __init__(self):
        self.held, self.inside, self.begun = "", False, False

    def add(self, text: str) -> str:
        self.held, out = self.held + text, ""
        while True:
            mark = "</think>" if self.inside else "<think>"
            at = self.held.find(mark)
            if at >= 0:
                out += "" if self.inside else self.held[:at]
                self.held, self.inside = self.held[at + len(mark):], not self.inside
                continue
            keep = next((n for n in range(min(len(mark) - 1, len(self.held)), 0, -1) if mark.startswith(self.held[-n:])), 0)      # the mark may be cut in two
            out += "" if self.inside else self.held[:len(self.held) - keep]
            self.held = self.held[len(self.held) - keep:]
            return self._start(out)

    def rest(self) -> str:
        out, self.held = "" if self.inside else self.held, ""
        return self._start(out)

    def _start(self, out: str) -> str:
        out = out if self.begun else out.lstrip()       # models like to begin with an empty line
        self.begun = self.begun or bool(out)
        return out


def circles(text: str) -> bool:
    """Small models can get stuck and say the same thing for ever. Is that what the end of this looks like?"""
    m = re.search(r"(.{3,200}?)\1{7,}$", text[-2400:], re.S)
    return bool(m) and len(m[0]) >= 240 and len(set(re.findall(r"\w", m[1]))) > 1


class Web:
    """What they have in common: the conversation is kept here, and each question sends all of it."""
    sees = True
    patience = 180                      # seconds without a word. A local model may have to be loaded first
    ended = False
    most = 900                          # seconds for one answer

    def __init__(self, address: str, key: Callable[[], str] | str, model: str, rules: str, room: int = 48_000):
        self.address, self.name, self.rules, self.room = address.strip().rstrip("/"), model, rules, room
        self._key, self._held = key, None
        self.host = host_of(self.address)
        self.lock, self.busy = threading.Lock(), threading.Lock()
        self.talk: list[dict] = []
        self.keep = 600_000                                     # characters of conversation before the oldest questions are forgotten
        self.job: Job | None = None
        self.stops = self.age = 0
        self.idle: tuple | None = None                          # a connection that is still open, and since when
        self.used: dict = {}
        self.near = False

    # ---- what differs ----

    def headers(self) -> dict[str, str]: raise NotImplementedError
    def write(self, job: Job, text: str, picture: bytes | None) -> dict: raise NotImplementedError      # answers one question. Puts ("text", ...) in job.q, gives what stays of it in the conversation

    @property
    def who(self) -> str:
        return self.host

    def at(self, path: str) -> str:
        return urlsplit(self.address).path.rstrip("/") + path

    # ---- the line ----

    def key(self) -> str:
        if self._held is None:
            self._held = self._key() if callable(self._key) else self._key
        return self._held

    def _check(self) -> tuple:
        try:
            u = urlsplit(self.address)
            port = u.port or (443 if u.scheme == "https" else 80)
        except ValueError:
            u, port = None, 0
        if not u or u.scheme not in ("http", "https") or not u.hostname or u.username or u.query:
            raise core.Down("That is not a working address for a model. It looks like http://127.0.0.1:11434/v1.")
        if u.scheme == "http":
            if not is_home(self.address):
                raise core.Down(f"I will not send what is in your windows to {self.host} without https.")
            if self.key() and not is_here(self.address):
                raise core.Down(f"I will not send your key to {self.host} without https.")
        return u, port

    def _dial(self, job: Job, seconds: float = 6):
        u, port = self._check()
        home, proxy = is_home(self.address), None
        if not home:                                            # a model at home: past every proxy
            ways = urllib.request.getproxies_environment()
            way = ways.get("https") or ways.get("all")
            if way and not urllib.request.proxy_bypass_environment(self.host, ways):
                proxy = urlsplit(way if "://" in way else "http://" + way)
                if not proxy.scheme.startswith("http"):
                    proxy = None                                # a SOCKS proxy: tried without
        to, at = (proxy.hostname, proxy.port or 80) if proxy else (u.hostname, port)
        found = _look_up(to, at)
        if u.scheme == "http" and leads_away(found):
            raise core.Down(f"In this network, {self.host} leads to a machine outside of it, so I will not send what is in your windows there without https.")
        trouble: Exception | None = None
        for ip in found[:4]:                                    # to what was just looked at, not to whatever the name means a moment later
            sock = socket.socket(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(seconds)
            try:
                job.hold(sock)
                sock.connect((ip, at))
                trouble = None
                break
            except OSError as e:
                sock.close()
                trouble = e
                job.hold(None)
        if trouble:
            raise trouble
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            c = http.client.HTTPConnection(u.hostname, port, timeout=self.patience)
            if proxy:
                more = {}
                if proxy.username:
                    more["Proxy-Authorization"] = "Basic " + base64.b64encode(f"{urllib.request.unquote(proxy.username)}:{urllib.request.unquote(proxy.password or '')}".encode()).decode()
                through = http.client.HTTPConnection(to, at)
                through.set_tunnel(u.hostname, port, more)
                through.sock = sock
                through._tunnel()
            if u.scheme == "https":
                sock = ssl.create_default_context().wrap_socket(sock, server_hostname=u.hostname)
                job.hold(sock)
                # Knows the port, so that the Host line is right
                c.default_port = 443
            sock.settimeout(self.patience)
            c.sock, c.auto_open = sock, 0
            return c
        except BaseException:
            sock.close()
            raise

    def _open(self, job: Job, path: str, body: dict | None, seconds: float | None = None) -> tuple:
        """Sends it and gives (connection, response) as soon as an answer begins. Raises Down or Unknown for everything that is no 200."""
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        headers = {"Content-Type": "application/json", "Accept": "text/event-stream, application/json", "User-Agent": "TerpPilot"} | self.headers()
        for again in range(3):
            with self.lock:
                old, self.idle = self.idle, None
            c = old[0] if old and time.monotonic() - old[1] < 50 else None
            if old and not c:
                old[0].close()
            reused = c is not None
            try:
                if c:
                    job.hold(c.sock)
                else:
                    c = self._dial(job)
                if seconds:
                    c.sock.settimeout(seconds)
                c.request("POST" if data is not None else "GET", self.at(path), data, headers)
                r = c.getresponse()
            except (OSError, http.client.HTTPException) as e:
                c and c.close()
                if job.dead:
                    raise core.Halt() from None
                if reused:                                      # it was closed on the other side in the meantime
                    continue
                raise self.unreached(e) from None
            except BaseException:
                c and c.close()
                raise
            if r.status == 200:
                return c, r
            try:
                why = r.read(4000).decode("utf-8", "replace")
            except (OSError, http.client.HTTPException):
                why = ""
            wait = r.headers.get("retry-after", "")
            c.close()
            if job.dead:
                raise core.Halt()
            wait = float(wait) if re.fullmatch(r"\d{1,4}(?:\.\d+)?", wait) else .7
            if not again and wait <= 3 and (r.status in (408, 500, 502, 503, 504, 529) or r.status == 429):
                until = time.monotonic() + wait
                while time.monotonic() < until:                 # it may be over in a moment
                    if job.dead:
                        raise core.Halt()
                    time.sleep(.05)
                continue
            raise self.trouble(r.status, why)
        raise core.Down(f"The connection to {self.who} broke off. Ask me once more.")

    def _done(self, job: Job, c, r) -> None:
        """Keeps the connection for the next question, if the answer was read to its end."""
        try:
            if not r.isclosed():
                c.sock.settimeout(.3)
                r.read(4096)
            if r.isclosed() and c.sock and not r.will_close:
                c.sock.settimeout(self.patience)
                job.hold(None)                                  # the end of this question must not cut it
                with self.lock:
                    old, self.idle = self.idle, (c, time.monotonic())
                old and old[0].close()
                return
        except (OSError, http.client.HTTPException, AttributeError, core.Halt):
            pass
        c.close()

    def _events(self, job: Job, r) -> Iterator[dict]:
        """Every message in the stream: `data:` lines, or a JSON object on each line."""
        whole = b""
        try:
            while line := r.readline(LINE):
                if job.dead:
                    raise core.Halt()
                line = line.strip()
                if line.startswith(b"data:"):
                    line = line[5:].strip()
                elif not line.startswith(b"{"):
                    if whole or line[:1] in b"[<":
                        whole += line[:2000]
                    continue
                if line == b"[DONE]":
                    yield dict(finished=True)
                    return
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if isinstance(o, dict):
                    yield o
        except (OSError, http.client.HTTPException, ValueError) as e:
            if job.dead:
                raise core.Halt() from None
            if isinstance(e, TimeoutError):
                raise core.Down(f"{self.name} took too long to answer.") from None
            raise core.Down(f"The connection to {self.who} broke off in the middle of the answer. Ask me once more.") from None

    # ---- what went wrong ----

    def unreached(self, e: Exception) -> core.Down:
        if isinstance(e, ssl.SSLCertVerificationError):
            return core.Down(f"{self.host} could not prove that it is {self.host}, so I sent nothing.")
        if isinstance(e, ssl.SSLError):
            return core.Down(f"There is no safe connection to {self.host}. Is the address right, and is it https there?")
        if is_home(self.address):
            port = urlsplit(self.address).port
            name = PROGRAMS.get(port or 0)
            check = "Check the address under Settings, Brain, then press Find models."
            if isinstance(e, TimeoutError):
                return core.Down(f"The model server did not answer in time. {check}")
            if isinstance(e, (ConnectionResetError, http.client.HTTPException)):
                return core.Down(f"The model server broke off the connection. {check}")
            where = self.host + (f":{port}" if port else "") if is_here(self.address) else "the configured model server"
            start = f"If you use {name}, start its server." if name else "Make sure your model server is running."
            return core.Down(f"Nothing answers at {where}. {start} {check}")
        return core.Down(f"{self.who} cannot be reached. Is this computer online?")

    def trouble(self, status: int, why: str) -> Exception:
        """For an answer that is not 200. `why` is what the server said, and may hold a part of the key."""
        has = lambda p: re.search(p, why, re.I)
        if 300 <= status < 400:
            return core.Down(f"{self.who} points to another address. Check the server address under Settings, Brain.")
        if status == 401:
            return core.Down(f"{self.who} did not accept the key. Check it under Settings, Brain." if self.key() else
                             f"{self.who} requires authentication. If it wants a key, set it under Settings, Brain.")
        if status == 403:
            return core.Down(f"{self.who} denied access. Check that this account can use the selected model under Settings, Brain.")
        if status == 402 or has(r"credit balance|insufficient_quota|insufficient credits"):
            return core.Down("The key's account has no credit left.")
        if status == 404:
            return core.Down(f"{self.who} has no model called {self.name}. Choose another in Settings." if has("model") or not self.near else f"{self.who} answered, but not like a server for models. Does the address end in /v1?")
        if status == 413 or has(r"context.{0,20}(?:length|window|size)|too long|too many tokens|exceeds? the (?:available|maximum)"):
            return core.Down(f"That was too much for {self.name} to read at once. Give it a longer context, 32,000 tokens or more." if self.near else f"That was too much for {self.name} to read at once.")
        if status == 429:
            return core.Down(f"{self.who} says that is too much right now. Try again in a minute.")
        if status >= 500:
            return core.Down(f"{self.who} has a problem on its side right now ({status}). Try again in a minute.")
        # Error bodies may echo a prompt, credentials or a URL. None of
        # that belongs in the message read aloud.
        return core.Down(f"{self.who} did not take the request ({status}). Check the model and address under Settings, Brain.")

    # ---- for the rest of TerpPilot ----

    def fresh(self) -> None:
        with self.lock:
            self.talk, self.age = [], self.age + 1

    def stop(self) -> None:
        with self.lock:
            self.stops += 1
            job = self.job
        job and job.over()

    def close(self) -> None:
        self.stop()
        with self.lock:
            old, self.idle = self.idle, None
        old and old[0].close()

    def warm(self) -> None:
        """Opens the line. Raises Down if there is nobody."""
        with self.lock:
            if self.idle:
                return
        self.key()
        try:
            c = self._dial(Job())
        except OSError as e:
            raise self.unreached(e) from None
        with self.lock:
            old, self.idle = self.idle, (c, time.monotonic())
        old and old[0].close()

    @staticmethod
    def size(m: dict) -> int:
        c = m.get("content")
        return len(c) if isinstance(c, str) else sum(6000 if b.get("type") in ("image", "image_url") else len(json.dumps(b)) for b in c or [])

    def _room(self, more: int) -> None:
        """Forgets the oldest questions, with their answers, when the conversation gets too long."""
        talk = self.talk
        while len(talk) >= 2 and sum(map(self.size, talk)) + len(self.rules) + more > self.keep:
            talk = talk[2:]
        if len(talk) != len(self.talk):
            self.talk = [m if isinstance(m["content"], str) else m | dict(content=[b for b in m["content"] if b.get("type") not in ("thinking", "redacted_thinking")] or "...") for m in talk]       # thoughts count only in the conversation they were made in

    def ask(self, text: str, picture: bytes | None = None, on_text: Callable[[str], None] | None = None) -> str:
        mine = self.stops
        if picture and not self.sees:
            text, picture = text + "\n(There is a picture with this, but you cannot see pictures. If the answer needs it, say so.)", None
        with self.busy:
            job = Job()
            with self.lock:
                if self.stops != mine:
                    raise core.Halt()
                self.job, age, self.ended = job, self.age, False
                self._room(len(text) + (6000 if picture else 0))
            out: list[str] = []

            def work():
                try:
                    job.q.put(("done", self.write(job, text, picture)))
                except (core.Down, core.Halt) as e:
                    job.q.put(("down", e))
                except Exception as e:                          # what it says may hold what was sent, so only its kind is told
                    job.q.put(("down", core.Down(f"{self.who} answered something I cannot read ({type(e).__name__}). Is the address right?")))
            threading.Thread(target=work, daemon=True, name="terp-brain-web").start()
            begun = last = time.monotonic()
            try:
                while True:
                    try:
                        kind, v = job.q.get(timeout=1)
                    except queue.Empty:
                        now = time.monotonic()
                        if now - last > self.patience + 10 or now - begun > self.most:
                            raise core.Down(f"{self.name} took too long to answer.") from None
                        continue
                    last = time.monotonic()
                    if job.dead or kind == "halt":
                        raise core.Halt()
                    if kind in ("text", "alive") and last - begun > self.most:         # also one that only thinks
                        raise core.Down(f"{self.name} took too long to answer.")
                    if kind == "text":
                        out.append(v)
                        if on_text:
                            on_text(v)
                    elif kind == "alive":
                        pass
                    elif kind == "down":
                        raise v
                    elif kind == "done":
                        self._remember(age, v["asked"], v["said"])
                        self.ended = v["ended"]
                        return v["text"]
            except core.Halt:
                self._remember(age, self.question(text, None), "".join(out).strip() or "...")      # the question stays: what comes next may be about it
                raise
            finally:
                job.over()
                with self.lock:
                    if self.job is job:
                        self.job = None

    def question(self, text: str, picture: bytes | None):
        return text

    def _remember(self, age: int, asked, said) -> None:
        with self.lock:
            if age == self.age:
                self.talk = self.talk + [dict(role="user", content=asked), dict(role="assistant", content=said)]


# ---- Anthropic ----

class AnthropicBrain(Web):
    """Claude with an API key. Its rules are kept by the service for an hour, and the conversation for five minutes, so only what is new is read again."""
    short, patience = True, 120

    def __init__(self, model: str, rules: str, key, effort: str = "low", web: bool = False, address: str = ANTHROPIC):
        super().__init__(address or ANTHROPIC, key, model, rules)
        self.effort, self.web = effort or "low", web

    @property
    def who(self) -> str:
        return "Anthropic" if self.host == "api.anthropic.com" else self.host

    def key(self) -> str:
        if not super().key():
            raise core.Down("There is no key for Anthropic. Add one under Settings, Brain.")
        return self._held

    def headers(self) -> dict[str, str]:
        return {"x-api-key": self.key(), "anthropic-version": VERSION}

    def question(self, text: str, picture: bytes | None):
        out: list[dict] = [dict(type="text", text=text)]
        if picture:
            out.insert(0, dict(type="image", source=dict(type="base64", media_type=program.kind_of(picture), data=base64.b64encode(picture).decode())))
        return out

    def body(self, talk: list[dict]) -> dict:
        b = dict(model=self.name, max_tokens=32_000, stream=True, cache_control=dict(type="ephemeral"), messages=talk)
        if self.rules:
            b["system"] = [dict(type="text", text=self.rules, cache_control=dict(type="ephemeral", ttl="1h"))]
        if not re.search(r"claude-3|haiku-4|sonnet-4-5|(?:opus|sonnet)-4-[01]\b", self.name):       # older ones do not know the word
            b["output_config"] = dict(effort=self.effort)
        if self.web:
            old = re.search(r"claude-3|-4-5|(?:opus|sonnet)-4-[01]\b", self.name)
            b["tools"] = [dict(type="web_search_20250305" if old else "web_search_20260318", name="web_search", max_uses=2)]
        return b

    def write(self, job: Job, text: str, picture: bytes | None) -> dict:
        asked, before = self.question(text, picture), list(self.talk)
        said: list[dict] = []
        for _ in range(4):
            blocks, why = self._one(job, before + [dict(role="user", content=asked)] + ([dict(role="assistant", content=said)] if said else []))
            said += blocks
            if why != "pause_turn":
                break
        if why == "refusal":
            raise Refused("Claude turned that one down.")
        at = max((i for i, b in enumerate(said) if str(b.get("type")).endswith("tool_result")), default=-1)      # the answer is what it says after its last search
        words = "".join(b.get("text", "") for b in said[at + 1:] if b.get("type") == "text")
        if not words.strip():
            raise core.Down("That was too much for Claude to read at once." if why == "model_context_window_exceeded" else "Claude gave no answer" + (" before it ran out of room." if why == "max_tokens" else ". Ask me once more."))
        return dict(asked=asked, said=said, text=words, ended=why == "end_turn")

    def _one(self, job: Job, talk: list[dict]) -> tuple[list[dict], str]:
        c, r = self._open(job, "/v1/messages", self.body(talk))
        blocks: dict[int, dict] = {}
        why, over = "", False
        try:
            for o in self._events(job, r):
                kind = o.get("type")
                job.q.put(("alive", None))
                if kind == "message_start":
                    self._tokens((o.get("message") or {}).get("usage"))
                elif kind == "content_block_start":
                    blocks[o["index"]] = dict(o["content_block"])
                    if t := o["content_block"].get("text"):
                        job.q.put(("text", t))
                elif kind == "content_block_delta":
                    b, d = blocks.get(o["index"]), o.get("delta") or {}
                    if b is None:
                        continue
                    what = d.get("type")
                    if what == "text_delta":
                        b["text"] = b.get("text", "") + d.get("text", "")
                        if d.get("text"):
                            job.q.put(("text", d["text"]))
                    elif what == "thinking_delta":
                        b["thinking"] = b.get("thinking", "") + d.get("thinking", "")
                    elif what == "signature_delta":
                        b["signature"] = b.get("signature", "") + d.get("signature", "")
                    elif what == "input_json_delta":
                        b["_json"] = b.get("_json", "") + d.get("partial_json", "")
                    elif what == "citations_delta":
                        b["citations"] = (b.get("citations") or []) + [d.get("citation")]
                elif kind == "content_block_stop":
                    if (b := blocks.get(o["index"])) and (j := b.pop("_json", "")):
                        b["input"] = json.loads(j)
                elif kind == "message_delta":
                    why = (o.get("delta") or {}).get("stop_reason") or why
                    self._tokens(o.get("usage"))
                elif kind == "message_stop":
                    over = True
                    break
                elif kind == "error":
                    e = o.get("error") or {}
                    raise self.trouble(dict(overloaded_error=529, rate_limit_error=429, authentication_error=401, permission_error=403, billing_error=402, not_found_error=404,
                                            request_too_large=413, invalid_request_error=400).get(e.get("type"), 500), json.dumps(o))
        except BaseException:
            c.close()
            raise
        if not over:
            c.close()
            raise core.Down("The connection to Claude broke off in the middle of the answer. Ask me once more." if blocks else f"{self.who} answered something I cannot read. Is the address right?")
        self._done(job, c, r)
        return [b for _, b in sorted(blocks.items()) if b.get("type") != "text" or b.get("text")], why      # as it came, thoughts included: the service checks that

    def _tokens(self, u: dict | None) -> None:
        n = lambda k: (u or {}).get(k) or 0
        if n("input_tokens") + n("cache_read_input_tokens") + n("cache_creation_input_tokens"):
            self.used = dict(read=n("input_tokens") + n("cache_read_input_tokens") + n("cache_creation_input_tokens"), cached=n("cache_read_input_tokens"), wrote=0)
        if u:
            self.used["wrote"] = n("output_tokens")


# ---- everything that speaks OpenAI's chat protocol, and Ollama ----

class OpenBrain(Web):
    short = False

    def __init__(self, address: str, model: str, rules: str, key="", effort: str = "", thinks: bool = False, sees: bool | None = None, context: int = 0, local: bool = False):
        super().__init__(address, key, model, rules)
        self.effort, self.thinks, self.context = effort, thinks, context or CONTEXT
        self.near = local and is_home(address) and not away(model)
        self.sees, self._sees = bool(sees) if sees is not None or local else True, sees
        self.local, self.plain, self.ollama = local, False, None
        if local:
            self.keep = 3 * self.context                        # characters, a little under what fits, so that an answer still does
            self.room = min(48_000, self.keep // 2)
            self.most = 300

    def key(self) -> str:
        if not super().key() and not self.local:
            raise core.Down(f"There is no key for {self.who}. Add one under Settings, Brain.")
        return self._held

    def headers(self) -> dict[str, str]:
        return {"Authorization": "Bearer " + self.key()} if self.key() else {}

    def question(self, text: str, picture: bytes | None):
        if not picture:
            return text
        return [dict(type="image_url", image_url=dict(url=f"data:{program.kind_of(picture)};base64,{base64.b64encode(picture).decode()}")), dict(type="text", text=text)]

    # ---- which server it is, and what the model can do ----

    def _get(self, path: str, body: dict | None = None, seconds: float = 3) -> dict:
        """A small question to the server, outside of /v1. {} if it does not know it."""
        c = None
        try:
            c = self._dial(Job(), 2)
            c.sock.settimeout(seconds)
            data = json.dumps(body).encode() if body is not None else None
            c.request("POST" if data else "GET", self.at(path), data, {"Content-Type": "application/json"} | self.headers())
            r = c.getresponse()
            o = json.loads(r.read(1 << 23)) if r.status == 200 else {}
            return o if isinstance(o, dict) else {}
        except ssl.SSLError as e:
            # A failed identity check is not a statement about model capabilities.
            raise self.unreached(e) from None
        except ConnectionRefusedError as e:
            if c is None and path == "/api/version":
                # A refused connection to the server cannot be repaired by
                # trying its other metadata paths before the actual request.
                raise self.unreached(e) from None
            return {}
        except (OSError, http.client.HTTPException, ValueError, core.Down, core.Halt):
            return {}
        finally:
            c and c.close()

    def learn(self) -> None:
        """Find a model and optional capabilities. Keep connection errors distinct from an empty list."""
        if not self.local:
            return
        if self.ollama is None and self.address.endswith("/v1") and (v := self._get("/api/version")):
            self.ollama = "version" in v
        if not self.name:
            all_ = models(self.address, self.key())[1]
            pick = next((m for m in all_ if m["loaded"]), None) or (all_ or [None])[0]
            if pick:
                self.name = pick["id"]
                self.near = self.near and not away(self.name)
        if self._sees is None and self.name:
            if self.ollama:
                caps = self._get("/api/show", dict(model=self.name)).get("capabilities")
                # Missing metadata can be retried on the next warm-up.
                if isinstance(caps, list):
                    self._sees = "vision" in caps
            else:
                self._sees = next((m["sees"] for m in _lm_studio(self._get("/api/v0/models")) if m["id"] == self.name), None)
                if self._sees is None and (p := self._get("/props")):
                    modes = p.get("modalities")
                    if isinstance(modes, dict) and isinstance(modes.get("vision"), bool):
                        self._sees = modes["vision"]
            self.sees = bool(self._sees)

    # ---- one answer ----

    def body(self, talk: list[dict], most: int = 0) -> tuple[str, dict]:
        """(where, what)"""
        talk = ([dict(role="system", content=self.rules)] if self.rules else []) + talk
        if self.ollama:
            def own(m):
                if isinstance(m["content"], str):
                    return m
                return dict(role=m["role"], content="".join(p.get("text", "") for p in m["content"]), images=[p["image_url"]["url"].split(",", 1)[1] for p in m["content"] if p["type"] == "image_url"])
            b = dict(model=self.name, messages=[own(m) for m in talk], stream=True, keep_alive="30m", options=dict(num_ctx=self.context, temperature=.3) | (dict(num_predict=most) if most else {}))
            return "/api/chat", b if self.plain or self.thinks else b | dict(think=False)
        b = dict(model=self.name, messages=talk, stream=True)
        if most:
            b["max_tokens"] = most
        if not self.plain:
            b["stream_options"] = dict(include_usage=True)
            if self.local:
                b["temperature"] = .3                           # steps, not stories
            if self.effort:
                b["reasoning_effort"] = self.effort
            elif self.local and not self.thinks:                # the one is for LM Studio and the like, the other for vLLM and llama.cpp
                b |= dict(reasoning_effort="none", chat_template_kwargs=dict(enable_thinking=False))
        return "/chat/completions", b

    def trouble(self, status: int, why: str) -> Exception:
        e = super().trouble(status, why)
        return Unknown() if status in (400, 422, 501) and not self.plain and "too much" not in str(e) and "credit" not in str(e) else e

    @property
    def habit(self) -> tuple:
        return self.address, self.name, self.thinks, self.plain

    def write(self, job: Job, text: str, picture: bytes | None, most: int = 0, aside: bool = False) -> dict:
        self._check()
        if self.local and (self.ollama is None or not self.name):
            self.learn()
            if job.dead:
                raise core.Halt()
        if not self.name:
            if not self.local:
                raise core.Down("Say which model to use under Settings, Brain.")
            raise core.Down("The server listed no usable models. Load one, then press Find models under Settings, Brain.")
        asked, before = self.question(text, picture), [] if aside else list(self.talk)
        talk = before + [dict(role="user", content=asked)]
        try:
            return dict(asked=asked) | self._one(job, talk, most, aside)
        except Unknown:
            self.plain = True                                   # asked again without what it does not know
            return dict(asked=asked) | self._one(job, talk, most, aside)

    def at(self, path: str) -> str:
        base = super().at("")
        return (re.sub(r"/v1$", "", base) if path.startswith(("/api/", "/props")) else base) + path         # what is a server's own lives beside /v1

    def _one(self, job: Job, talk: list[dict], most: int, aside: bool) -> dict:
        path, body = self.body(talk, most)
        c, r = self._open(job, path, body)
        hidden, all_, why, over, begun, thoughts, used = Hidden(), "", "", False, False, 0, None
        # Some models mark only where their thoughts end. Until it is known that this is none of them, nothing counts before the answer is complete.
        held: str | None = "" if self.local and HABITS.get(self.habit, True) else None

        wrote, looked = "", 0                                   # all of it, with its thoughts

        def give(t: str) -> None:
            nonlocal all_, held
            all_ += t
            if held is None:
                t and not aside and job.q.put(("text", t))
                return
            held += t
            if "</think>" in held:
                rest, held = held.split("</think>", 1)[1].lstrip(), None
                HABITS[self.habit] = True
                rest and not aside and job.q.put(("text", rest))
        try:
            for o in self._events(job, r):
                begun = True
                if o.get("finished"):
                    over = True
                    break
                if e := o.get("error"):
                    code = e.get("code") if isinstance(e, dict) else 0
                    t = self.trouble(code if isinstance(code, int) and 400 <= code < 600 else 500, json.dumps(o))
                    raise core.Down(f"{self.who} did not take the request.") if isinstance(t, Unknown) else t
                if self.ollama and "choices" not in o:
                    m = o.get("message") or {}
                    d, stop = dict(content=m.get("content"), reasoning=m.get("thinking")), (o.get("done_reason") or "stop") if o.get("done") else None
                    if o.get("done"):
                        used, over = dict(prompt_tokens=o.get("prompt_eval_count") or 0, completion_tokens=o.get("eval_count") or 0), True
                else:
                    used = o.get("usage") or used
                    ch = (o.get("choices") or [{}])[0] or {}
                    d, stop = ch.get("delta") or ch.get("message") or {}, ch.get("finish_reason")
                    over = over or "message" in ch              # it does not stream: all of it at once
                if d.get("refusal"):
                    raise Refused(f"{self.name} turned that one down.")
                thought = d.get("reasoning_content") or d.get("reasoning")
                thoughts += len(thought) if isinstance(thought, str) else 0
                job.q.put(("alive", None))
                t = d.get("content")
                if isinstance(t, list):
                    t = "".join(p.get("text", "") for p in t if isinstance(p, dict))
                if self.local:
                    wrote += t or (thought if isinstance(thought, str) else "")
                    if len(wrote) - looked > 300:
                        looked = len(wrote)
                        if circles(wrote):
                            raise core.Down(f"{self.name} got stuck repeating itself. Ask me once more. If it happens often, use a larger model.")
                if t:
                    give(hidden.add(t))
                why = stop or why
                if why == "content_filter":
                    raise Refused(f"{self.name} turned that one down.")
                if self.ollama and over:
                    break
        except BaseException:
            c.close()
            raise
        if not (over or why):
            c.close()
            raise core.Down(f"The connection to {self.who} broke off in the middle of the answer. Ask me once more." if begun else f"{self.who} answered something I cannot read. Is the address right?")
        give(hidden.rest())
        self._done(job, c, r)
        if held is not None:
            HABITS[self.habit] = False
            held and not aside and job.q.put(("text", held))
        words = all_.rsplit("</think>", 1)[-1].lstrip() if self.local else all_
        if used and not aside:
            self.used = dict(read=used.get("prompt_tokens") or 0, cached=(used.get("prompt_tokens_details") or {}).get("cached_tokens") or 0, wrote=used.get("completion_tokens") or 0)
            sent = len(self.rules) + sum(self.size(m) for m in talk if isinstance(m["content"], str))
            if self.local and not self.ollama and 0 < self.used["read"] < sent / 9:         # some servers silently drop the beginning, and with it every rule it has
                raise core.Down(f"{self.name} only read a part of what I sent. Give it a longer context, 32,000 tokens or more.")
        if not words.strip() and not aside:
            raise core.Down(f"{self.name} gave no answer" + (" before it ran out of room." if why == "length" else ", only thoughts. Ask me once more." if thoughts else ". Ask me once more."))
        return dict(said=words, text=words, ended=why == "stop")

    warmed = 0.0

    def warm(self) -> None:
        """A model at home is loaded, and has read its rules, when the first question comes. That can take many seconds."""
        self.learn()
        if not self.local or not self.near:
            return super().warm()
        if time.monotonic() - self.warmed < 120 and self.warmed:
            return
        self.warmed = time.monotonic()
        try:
            self.write(Job(), "Reply with the word ready only.", None, 60, True)
        except core.Down:
            self.warmed = 0.0
            raise


def away(model: str) -> bool:
    """Ollama lists models that run on its own servers beside the ones on this PC. Only the name tells them apart."""
    return bool(re.search(r"[:-]cloud$", model or "", re.I))


def _lm_studio(o: dict) -> list[dict]:
    return [dict(id=m["id"], sees=m.get("type") == "vlm", loaded=m.get("state") == "loaded", context=m.get("loaded_context_length") or m.get("max_context_length") or 0)
            for m in o.get("data") or [] if isinstance(m, dict) and m.get("id") and m.get("type") in ("llm", "vlm")]


def models(address: str, key: str = "", seconds: float = 8) -> tuple[str, list[dict]]:
    """(the address that worked, its models) for the settings. Each model: id, sees (None if nobody says), loaded, context (0 if unknown). Raises Down.
    "127.0.0.1:11434" and an address without /v1 are understood."""
    address = address.strip().rstrip("/")
    if address and "://" not in address:
        address = ("http://" if is_home("http://" + address) else "https://") + address
    b = OpenBrain(address, "", "", key, local=True)
    b.near = True
    ways = [address] if urlsplit(address).path.strip("/") else [address + "/v1", address]
    trouble: Exception | None = None
    for way in ways:
        b.address = way
        try:
            c, r = Web._open(b, Job(), "/models", None, seconds)
            try:
                o = json.loads(r.read(1 << 25))
                found = [m for m in o["data"] if isinstance(m, dict) and isinstance(m.get("id"), str)]
            finally:
                c.close()
        except core.Down as e:
            trouble = trouble or e
            if "Nothing answers" in str(e) or "cannot" in str(e):
                break
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, Unknown):
            trouble = trouble or core.Down(f"{host_of(address)} answered, but gave no list of models. Does the address end in /v1?")
        else:
            own = {m["id"]: m for m in _lm_studio(b._get("/api/v0/models", seconds=1))} if is_home(way) else {}
            out = []
            for m in found:
                if own and m["id"] not in own or re.search(r"embed|rerank|whisper", m["id"], re.I):
                    continue
                architecture = m.get("architecture")
                modes = architecture.get("input_modalities") if isinstance(architecture, dict) else None
                see = "image" in modes if isinstance(modes, list) else None
                out.append(own.get(m["id"]) or dict(id=m["id"], sees=see, loaded=False, context=m.get("max_model_len") or m.get("context_length") or (m.get("meta") or {}).get("n_ctx_train") or 0))
            return way, out
    raise trouble if isinstance(trouble, core.Down) else core.Down(f"Nothing answers at {host_of(address)}.")
