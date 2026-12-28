"""PCs whose way out is not like the one this was made on: "localhost" that is ::1 first, a company's proxy that stands in a script, a filter that signs the
connections itself, a clock that is wrong, a hotel's Wi-Fi before its sign-in. Everything answers on this PC. Nothing goes out, no model, no window, and nothing is changed.

    python lab/pc_net_test.py"""
from here import SCRATCH                        # noqa: F401  its own folders
import os, socket, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.gettempdir()) / "pc-net-none.toml")
for n in "HTTPS_PROXY HTTP_PROXY ALL_PROXY NO_PROXY https_proxy http_proxy all_proxy no_proxy SSL_CERT_FILE SSL_CERT_DIR".split(): os.environ.pop(n, None)
import brain, choices, line, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class swapped:
    """One thing replaced for a moment."""
    def __init__(self, at, **new): self.at, self.new = at, new
    def __enter__(self): self.old = {k: getattr(self.at, k) for k in self.new}; [setattr(self.at, k, v) for k, v in self.new.items()]
    def __exit__(self, *_): [setattr(self.at, k, v) for k, v in self.old.items()]


def windows(open_at, tried):
    """socket.create_connection as Windows has it for a model server that is only at these addresses: "localhost" is ::1 and then 127.0.0.1, and a closed port takes two seconds."""
    def connect(way, timeout=9, *a, **k):
        for at in ("::1", "127.0.0.1") if way[0] == "localhost" else (way[0],):
            tried.append(at)
            if at in open_at: return Fake(close=lambda: None)
            time.sleep(min(2, timeout))
        raise TimeoutError if timeout < 2 else ConnectionRefusedError
    return connect


def localhost():
    tried = []
    with swapped(socket, create_connection=windows(["127.0.0.1"], tried)):
        t = time.time(); got = parts.nearest("http://localhost:11434/v1"); check("localhost: the address where Ollama is, at once", got == "http://127.0.0.1:11434/v1" and time.time() - t < .4, (got, time.time() - t))
        b = brain.made(dict(use="local", model="x:70b", address="http://localhost:11434/v1", effort="", sees=False, rules="full"), "You plan.", False)
        check("  and the brain is asked there, so no question waits two seconds for ::1", b.client.base_url.host == "127.0.0.1", b.client.base_url); b.kill()
        with swapped(choices, get=lambda *a, **k: dict(data=[dict(id="qwen")])): got = choices.models("http://localhost:11434/v1")
        check("typed on the settings page: the server is found, though ::1 takes its time", got == ["qwen"], got)
    with swapped(socket, create_connection=windows(["::1"], tried)): got = parts.nearest("http://localhost:1234/v1")
    check("a server that is only at ::1 is asked there", got == "http://[::1]:1234/v1" and parts.at_home(dict(address=got)), got)
    with swapped(socket, create_connection=windows([], tried)): got = parts.nearest("http://localhost:1234/v1")
    check("nobody there yet: the usual address", got == "http://127.0.0.1:1234/v1", got)
    for at in "127.0.0.1", "::1":
        with swapped(socket, create_connection=windows([at], tried)): got = parts.nearest("http://me:p%40ss@localhost:1234/v1")
        check(f"a server with a password, at {at}: name and password stay as they were", got == f"http://me:p%40ss@{'[::1]' if ':' in at else at}:1234/v1", got)
    tried.clear()
    with swapped(socket, create_connection=windows([], tried)): got = [parts.nearest(a) for a in ("http://nas:8080/v1", "https://localhost:8443/v1", "http://127.0.0.1:1/v1")]
    check("every other address stays as it is, and nobody knocks there", got == ["http://nas:8080/v1", "https://localhost:8443/v1", "http://127.0.0.1:1/v1"] and not tried, (got, tried))


def script():
    """A company's PC: Windows has no proxy of its own, only the address of a script that names one. Windows itself fetches and runs it here."""
    import http.server, winreg
    slow, asked = [0], []
    class Pac(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            asked.append(self.path); time.sleep(slow[0])
            d = ('function FindProxyForURL(url, host) { return host == "straight.example" ? "DIRECT" : "PROXY 127.0.0.1:%d; PROXY second.example:81; DIRECT"; }' % at).encode()
            self.send_response(200); self.send_header("Content-Type", "application/x-ns-proxy-autoconfig"); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    gate = socket.create_server(("127.0.0.1", 0)); at = gate.getsockname()[1]
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pac); threading.Thread(target=web.serve_forever, daemon=True).start()
    says = dict(ProxyEnable=0, AutoConfigURL=f"http://127.0.0.1:{web.server_port}/proxy.pac")
    def value(key, name):
        if name not in says: raise FileNotFoundError(name)
        return says[name], 1
    os.environ["PC_NET_KEY"] = "none"
    with swapped(winreg, OpenKey=lambda *a, **k: Fake(Close=lambda: None), QueryValueEx=value):
        way = f"http://127.0.0.1:{at}"
        check("the script names a proxy: Claude Code is told that one", parts.way_out().get("HTTPS_PROXY") == way, parts.way_out())
        check("  whether Claude is there is asked at that proxy, so the start goes on", parts.door("api.anthropic.com", 443) == ("127.0.0.1", at) and line.reaches("api.anthropic.com", 443, 1), parts.door("api.anthropic.com", 443))
        for b in (brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY"), brain.OpenBrain("x", "You plan.", "https://openrouter.ai/api/v1", "PC_NET_KEY")):
            got = [t._pool._proxy_url for t in b.client._client._mounts.values() if t]; check(f"  and {b.where if hasattr(b, 'where') else 'Anthropic'} with a key goes through it", got and got[0].port == at, got); b.kill()
        n = len(asked); parts.door("api.anthropic.com", 443); check("  the script is not run for every look", len(asked) == n, asked)
        check("a host it lets through goes straight there, and so does this PC", parts.door("straight.example", 443) == ("straight.example", 443) and parts.proxy("127.0.0.1", 80) == "", parts.door("straight.example", 443))
        check("  nor does this PC under its other number", parts.proxy("::1", 80) == "" and parts.door("::1", 11434) == ("::1", 11434), parts.door("::1", 11434))
        os.environ["ANTHROPIC_BASE_URL"] = "http://localhost:4000"; b = brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY"); del os.environ["ANTHROPIC_BASE_URL"]
        got = [t for t in b.client._client._mounts.values() if t]; check("Anthropic's address is one on this PC: the key does not go to the company's proxy", not got, got); b.kill()
        parts.KEPT.clear(); slow[0] = .5; says["AutoConfigURL"] += "?three"; got = []; every = [threading.Thread(target=lambda: got.append(parts.door("api.anthropic.com", 443))) for _ in range(3)]
        [(t.start(), time.sleep(.05)) for t in every]; [t.join() for t in every]; check("three ask at once while the script is fetched: each is told the proxy", got == [("127.0.0.1", at)] * 3, got)
        parts.KEPT.clear(); slow[0] = 5; says["AutoConfigURL"] += "?home"
        with swapped(parts, RUN=.5): t = time.time(); got = parts.door("api.anthropic.com", 443); check("the script cannot be reached: straight there, and nobody waits long", got == ("api.anthropic.com", 443) and time.time() - t < 2, (got, time.time() - t))
        parts.KEPT.clear(); slow[0] = 0; gate.close(); check("the proxy it names is gone: Claude Code is not told", parts.way_out() == {}, parts.way_out())
        says.clear(); parts.KEPT.clear(); check("no script: nothing of all this", parts.way_out() == {} and parts.door("x.example", 443) == ("x.example", 443))
    web.shutdown()


def signed():
    """A virus scanner or a company that looks into connections and signs them itself. Its certificate is in Windows, and in no list that came with a library."""
    import ssl
    read = []
    class Trust(ssl.SSLContext):
        def load_default_certs(self, *a): read.append(self); return ssl.SSLContext.load_default_certs(self, *a)
        def broken(self, *a): raise ssl.SSLError("nested asn1 error")
    import httpx
    os.environ["PC_NET_KEY"], real = "none", httpx.create_ssl_context
    def context(*a, **k): c = real(*a, **k); c.__class__ = Trust; return c
    makes = lambda: (brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY"), brain.OpenBrain("x", "You plan.", "https://openrouter.ai/api/v1", "PC_NET_KEY"))
    with swapped(httpx, create_ssl_context=context):
        for name, b in zip(("Anthropic", "OpenRouter"), makes()):
            its = b.client._client._transport._pool._ssl_context
            check(f"{name} with a key: what Windows trusts counts, beside the library's own list, and it is checked as strictly", its in read and its.verify_mode == ssl.CERT_REQUIRED and its.check_hostname and its.cert_store_stats()["x509_ca"] > 50, (read, its)); b.kill()
    with swapped(Trust, load_default_certs=Trust.broken), swapped(httpx, create_ssl_context=context):
        got = [b.client._client._transport._pool._ssl_context.cert_store_stats()["x509_ca"] > 50 for b in makes()]
    check("a broken certificate in Windows: their own list, as before", got == [True, True], got)


def certificates():
    """Something answers, but it is not Claude: the clock is wrong, a Wi-Fi shows its sign-in page, a filter is in between."""
    import ssl
    where = "Claude", "api.anthropic.com", 443
    def fails(e):
        def ask(*a): raise e
        with swapped(line, reaches=lambda *a, **k: True):
            try: line.guard(Fake(ask=ask, kill=lambda: None), where).ask("hi")
            except Exception as x: return x
    for text, word in (("API Error: Unable to connect to API: SSL certificate is not yet valid", "date or time"), ("API Error: Unable to connect to API: SSL certificate has expired", "date or time"),
                       ("API Error: Unable to connect to API: Self-signed certificate detected", "sign-in page"), ("API Error: Unable to connect to API: SSL certificate hostname mismatch", "sign-in page"), ("API Error: Unable to connect to API", "Claude cannot be reached.")):
        e = fails(RuntimeError(text)); check(f"Claude Code says {text[35:] or 'only that'!r}: he is told what it is, and the request waits", isinstance(e, line.Away) and word in str(e), e)
    e = fails(line.Down("Claude Code is not installed")); check("what has a reason of its own keeps it", str(e) == "Claude Code is not installed", e)
    import anthropic, httpx, openai
    os.environ["PC_NET_KEY"] = "none"
    def client(lib, why):
        def send(request):
            try: raise ssl.SSLCertVerificationError(f"[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: {why} (_ssl.c:1006)")
            except ssl.SSLError as e: raise httpx.ConnectError(str(e)) from e
        return dict(http_client=lib.DefaultHttpxClient(transport=httpx.MockTransport(send)), api_key="none", max_retries=0)
    for why, word in ("certificate is not yet valid", "date or time"), ("self-signed certificate in certificate chain", "sign-in page"):
        said = []
        for b in (brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY", client=anthropic.Anthropic(**client(anthropic, why))), brain.OpenBrain("x", "You plan.", "https://openrouter.ai/api/v1", "PC_NET_KEY", client=openai.OpenAI(base_url="https://openrouter.ai/api/v1", **client(openai, why)))):
            try: b.ask("hi")
            except Exception as e: said.append(e)
        check(f"the same with a key, {why}", len(said) == 2 and all(isinstance(e, line.Down) and word in str(e) for e in said), said)

    import offline
    class Hotel:
        """The third try gets through."""
        def __init__(self): self.tries, self.said, self.terppilot, self.host, self.thinker, self.searcher = [], [], Fake(brain=None, busy=threading.Lock(), sent=0), Fake(addons={}), Fake(), Fake(); self.spare, self.state, self.voice, self.door = Fake(first=lambda build: build(), bad=0), "idle", Fake(), threading.Lock()
        def push(self, **m): self.said.append(m)
        def log(self, *a, **k): pass
        def new_brain(self):
            self.tries.append(1)
            if len(self.tries) < 3: raise line.Away(where, "SSL certificate hostname mismatch")
            return Fake(close=lambda: None)
    with swapped(offline, LOOK=.05, place=lambda role, s=None: where if role != "voice" else None), swapped(offline.line, reaches=lambda *a, **k: True), swapped(offline.accounts, state=lambda who: "in"):
        s = Hotel(); short = s.limited = offline.Limited(s); s.terppilot.brain = short.brain; short.begin(); done = short.back.wait(5)
    cards = [m for m in s.said if m["t"] == "limited"]
    check("started in a hotel before the sign-in: it says so, tries again and gets the model by itself", done and len(s.tries) == 3 and [m["on"] for m in cards] == [True, False] and "sign-in page" in cards[0]["text"], (done, len(s.tries), cards))


def given_up():
    """Claude Code tries for minutes when it cannot get through. The start goes on without it, over and over, and what then arrives late is not kept in memory for good."""
    import threading
    import app
    class Any:
        def __init__(self): self.closed = []
        def __getattr__(self, n): return Any() if n[:2] != "__" else object.__getattribute__(self, n)
        def __call__(self, *a, **k): return Any()
    class Late:
        def __init__(self): self.gone = threading.Event()
        def close(self): self.gone.set()
    late, wait, ears, ahead = Late(), threading.Event(), Late(), [0]
    def clock(): ahead[0] += 61; return time.time() + ahead[0]          # the minute is over at once
    speakers = Late(); speakers.start = lambda *a: None
    stands = {n: lambda *a, **k: Any() for n in ("Hands", "Desktop", "LazyEyes", "Host", "Around", "Whose")}
    with swapped(app, **stands, Speakers=lambda: speakers, time=Fake(**{**{n: getattr(time, n) for n in dir(time) if n[0] != "_"}, "time": clock})), swapped(app.pc, Timers=lambda *a, **k: Any(), Notes=lambda *a: Any()), \
            swapped(app.speech, make=lambda *a: Any()), swapped(app.Session, new_ears=lambda s: Any(), new_brain=lambda s: wait.wait(20) and late, new_thinker=lambda s: Any(), voiced=lambda s: None, rehearse=lambda s: None):
        got = []
        def enough(hands, planner, *a): got.append(planner); raise line.Down("far enough")
        with swapped(app, TerpPilot=enough):
            try: app.Session(lambda **k: None, None, Path(SCRATCH) / "pc-late" / "calls")
            except line.Down: pass
        check("no word from Claude Code for a minute: it starts without, and that is tried again later", got and isinstance(got[0], app.offline.Absent), got)
        wait.set(); check("  a Claude Code that is ready after that is ended", late.gone.wait(5))


def elevenlabs():
    """ElevenLabs as the ears on a company's PC: only the proxy leads out."""
    import scribe
    asked = []
    def serve(s):
        while True:
            try: c = s.accept()[0]
            except OSError: return
            asked.append(c.recv(4096).split(b"\r\n")[0].decode()); c.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n"); c.close()
    gate, straight = (socket.create_server(("127.0.0.1", 0)) for _ in range(2)); [threading.Thread(target=serve, args=(s,), daemon=True).start() for s in (gate, straight)]
    def opens(where):
        one = scribe.Scribe("no key", where)
        try: one.works()
        except Exception: pass
        one.close()
    with swapped(parts, proxy=lambda host, port=443: f"http://127.0.0.1:{gate.getsockname()[1]}"):
        opens("wss://ears.invalid/v1"); check("ElevenLabs is asked for through the proxy", asked == ["CONNECT ears.invalid:443 HTTP/1.1"], asked); asked.clear()
        with swapped(parts, proxy=lambda host, port=443: f"socks4://127.0.0.1:{gate.getsockname()[1]}"): opens(f"ws://127.0.0.1:{straight.getsockname()[1]}/v1")
        check("  a SOCKS proxy in Windows' settings, which aiohttp cannot speak: straight, as before", len(asked) == 1 and asked[0].startswith("GET /v1?"), asked); asked.clear()
        port = gate.getsockname()[1]; gate.close()
        with swapped(parts, proxy=lambda host, p=443: f"http://127.0.0.1:{port}"): opens(f"ws://127.0.0.1:{straight.getsockname()[1]}/v1")
        check("  and straight, when that proxy is gone", len(asked) == 1 and asked[0].startswith("GET /v1?"), asked)
    straight.close()


class Office:
    """A company's network: only its proxy leads out, and only the script in Windows' settings names it. The proxy answers everything itself, with the same words."""
    def __init__(self, says=b"{}", kind="application/json"):
        import http.server
        asked = self.asked = []
        class Proxy(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                asked.append(self.path); self.rfile.read(int(self.headers.get("Content-Length") or 0))
                self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(says))); self.end_headers(); self.wfile.write(says)
            do_POST = do_GET
            def do_CONNECT(self): asked.append("CONNECT " + self.path); self.send_error(403)
        self.web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy); threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.way = f"http://127.0.0.1:{self.web.server_port}"
    def close(self): self.web.shutdown(); self.web.server_close()


def others():
    """All that goes out besides the brain, on a company's PC: the weather, captions, lists of models, downloads, calendars, releases, and what is started."""
    import json, ssl, subprocess, urllib.error, urllib.request
    import agenda, chatgpt, configure, listen, renew, weather
    office = Office(json.dumps(dict(data=[dict(id="gpt-x")], events=[dict(tStartMs=0, segs=[dict(utf8="Hello there")])])).encode()); os.environ["PC_NET_KEY"] = "none"; asked = office.asked
    def got(do):
        asked.clear()
        try: do()
        except (Exception, SystemExit) as e: return repr(e), asked
        return list(asked)
    with swapped(parts, scripted=lambda host, port=443: office.way):
        seen = got(lambda: weather.ask("http://sky.example/v1", q=1)); check("the weather is asked for through the proxy that the script names", seen == ["http://sky.example/v1?q=1"], seen)
        seen = got(lambda: weather.ask("https://sky.example/v1")); check("  and so is every https address", asked == ["CONNECT sky.example:443"], seen)
        seen = got(lambda: choices.get("http://models.example/v1/models", key="PC_NET_KEY")); check("the models behind a key are listed through it", seen == ["http://models.example/v1/models"], seen)
        feed = agenda.Feed("http://calendar.example/a.ics", None, None); seen = got(feed.read); check("a calendar comes through it", seen == ["http://calendar.example/a.ics"], seen)
        seen = got(lambda: renew.get("http://releases.example/x")); check("and what a new version is", seen == ["http://releases.example/x"], seen)
        with swapped(urllib.request, urlopen=lambda *a, **k: 1 / 0), swapped(subprocess, run=lambda *a, **k: ran.append(k.get("env") or {}) or Fake(returncode=0)), \
             swapped(configure, SPEAKERS=dict(x=("a-package", "", "", "http://voices.example/", "", {"a.onnx": 1})), pc=Fake(patient=lambda *_: None)), swapped(parts, HERE=Path(SCRATCH) / "pc-net" / "src", read=lambda *a: dict(voice=dict(use="local"))):
            ran = []; seen = got(lambda: configure.speaker("x", True)); check("a better voice is downloaded through it, and pip is told", seen == ["http://voices.example/a.onnx"] and ran and ran[0].get("HTTPS_PROXY") == office.way, (seen, ran and ran[0].get("HTTPS_PROXY")))
        import faster_whisper
        told, real = [], dict(os.environ)
        with swapped(faster_whisper, download_model=lambda n: told.append(os.environ.get("HTTPS_PROXY"))), swapped(configure, before=lambda: {}), swapped(parts, read=lambda *a: dict(ears=dict(use="tiny"))):
            configure.ears("cpu", False)
        os.environ.clear(); os.environ.update(real); check("Hugging Face's own downloader is told, before the speech model is fetched", told == [office.way], told)
        ran = []
        def starts(*a, **k): ran.append(k.get("env") or {}); return Fake(communicate=lambda timeout=0: (b"{}",), kill=lambda: None)
        with swapped(subprocess, Popen=starts), swapped(chatgpt.accounts, program=lambda who: "codex.exe"), swapped(chatgpt, servers=lambda: []): chatgpt.app_server()
        check("Codex is told that proxy when it starts", ran and ran[0].get("HTTPS_PROXY") == office.way, ran and ran[0].get("HTTPS_PROXY")); ran.clear()
        reader = Fake(refused=0, halted=False, fetching=None); fetch = next(c.fetch for c in vars(listen).values() if isinstance(c, type) and hasattr(c, "fetch"))
        with swapped(subprocess, Popen=starts), swapped(listen, track=lambda d: "https://www.youtube.com/api/timedtext?v=x"): seen = got(lambda: fetch(reader, "x"))
        check("captions: the program that looks for them is told, and they come through it", ran and ran[0].get("HTTPS_PROXY") == office.way and asked == ["CONNECT www.youtube.com:443"], (ran and ran[0].get("HTTPS_PROXY"), asked))
        asked.clear(); home = "127.0.0.1", "localhost", "::1", "192.168.1.20", "10.0.0.7", "100.101.1.2", "nas", "Gaming-PC.local"
        check("this PC and one at home are never asked for there", not any(parts.proxy(h, 11434) for h in home) and parts.proxy("8.8.8.8") == parts.proxy("example.com") == office.way, [(h, parts.proxy(h, 80)) for h in home])
    with swapped(urllib.request, getproxies=lambda: dict(http=office.way, https=office.way)), swapped(configure, urllib=Fake(request=Fake(Request=urllib.request.Request, urlopen=lambda ask, timeout=0: asked.append(ask.full_url) or 1 / 0))):
        seen = got(lambda: configure.get("http://192.0.2.1:9/v1/models", wait=.3)); check("setup asks a model server at home directly, also where Windows names a proxy", not asked, seen)
    class Host: log = lambda *a, **k: None; terppilot = None
    def distrusts(*a, **k): raise urllib.error.URLError(ssl.SSLCertVerificationError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate is not yet valid (_ssl.c:1006)"))
    with swapped(weather, ask=distrusts):
        try: weather.Weather.get(Fake(silent=0, host=Host()), "x"); said = ""
        except weather.Trouble as e: said = str(e)
    check("the weather with a wrong clock: he hears what it is", "date or time" in said and "_ssl" not in said, said)
    office.close()


def moves():
    """A laptop: the brain with a key was made in the office, and now it is at home, where the company's proxy is not. And the other way round."""
    import json
    data = lambda *all: "".join(f"event: {d.get('type', 'x')}\ndata: {json.dumps(d)}\n\n" for d in all).encode()
    claude = data(dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="x", content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))),
                  dict(type="content_block_start", index=0, content_block=dict(type="text", text="")), dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text="hello")), dict(type="content_block_stop", index=0),
                  dict(type="message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=1)), dict(type="message_stop"))
    other = "".join(f"data: {json.dumps(dict(id='c', object='chat.completion.chunk', created=1, model='x', choices=[dict(index=0, delta=d, finish_reason=f)]))}\n\n" for d, f in ((dict(role="assistant", content="hello"), None), (dict(), "stop"))).encode() + b"data: [DONE]\n\n"
    with socket.create_server(("127.0.0.1", 0)) as s: dead = f"http://127.0.0.1:{s.getsockname()[1]}"
    way, looks = [dead], []
    def scripted(host, port=443): looks.append(1); return way[0]
    os.environ["PC_NET_KEY"], os.environ["ANTHROPIC_BASE_URL"] = "none", "http://claude.example"
    for name, answer, make in (("Anthropic", claude, lambda: brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY")), ("OpenRouter", other, lambda: brain.OpenBrain("x", "You plan.", "http://openrouter.example/v1", "PC_NET_KEY"))):
        new = Office(answer, "text/event-stream")
        with swapped(parts, scripted=scripted):
            way[0] = dead; b = make(); n = len(b.talk); looks.clear(); wrong = None
            try: b.ask("hi")
            except Exception as e: wrong = e
            check(f"{name}, the way out is broken and still the same: it is tried once more after a moment, and then it says so", isinstance(wrong, line.Down) and len(looks) == 2 and len(b.talk) == n, (wrong, looks))
            way[0] = new.way
            try: got = b.ask("hi")["text"]
            except Exception as e: got = repr(e)
            check("  the laptop is in another network: the same question is answered, without a restart", got == "hello" and len(new.asked) == 1 and len(b.talk) == n + 2, (got, new.asked, len(b.talk))); looks.clear()
            try: got = b.ask("again")["text"]
            except Exception as e: got = repr(e)
            check("  and while it works, nobody looks for the way", got == "hello" and not looks, (got, looks)); b.kill()
        new.close()
    del os.environ["ANTHROPIC_BASE_URL"]
    parts.KEPT[("s", "h", 443)] = "http://old:1", time.monotonic(), None; parts.anew(); check("the script is asked again after that, and not a minute later", parts.KEPT.pop(("s", "h", 443)) == ("http://old:1", 0, None))


def offline():
    """A model at home, the live voice, and no internet: only the voice is missing."""
    import app
    setup = parts.now(); at_home = dict(use="local", model="x", address="http://127.0.0.1:11434/v1", key="", maker="")
    def start(brain_, thinker, gone):
        server, made = app.Server(logs=Path(SCRATCH) / "pc-net" / "calls"), []
        class Session:
            def __init__(self, push, *_): made.append(1); self.host, self.wake, self.spare, self.limited = Fake(addons={}), Fake(use=lambda *_: None), Fake(could=lambda *_: ""), None
        with swapped(parts, now=lambda: dict(setup, brain=brain_, thinker=thinker, voice=dict(setup["voice"], use="chatgpt"))), swapped(app, Session=Session, missing=lambda: gone), swapped(app.accounts, wanting=lambda: [], billed=lambda: False):
            t = threading.Thread(target=server.prepare, daemon=True); t.start(); t.join(1.5); server.closed.set(); t.join(6)
        return bool(made), [m for _, m in list(server.seen.queue)]
    made, got = start(at_home, at_home, [parts.VOICE]); check("offline with a model at home: it starts, and he can type", made and "ready" in [m["t"] for m in got] and any("no live voice yet" in m.get("text", "") for m in got if m["t"] == "note"), got)
    made, got = start(at_home, at_home, [parts.where(at_home), parts.VOICE]); check("  before that model answers too: short commands work", made and "ready" in [m["t"] for m in got] and "broken" not in [m["t"] for m in got], got)
    talks = dict(use="chatgpt", model="x"); made, got = start(talks, talks, [parts.VOICE]); check("  and with ChatGPT as the brain", made and "ready" in [m["t"] for m in got] and "broken" not in [m["t"] for m in got], got)


if __name__ == "__main__":
    for part in (localhost, script, signed, certificates, given_up, elevenlabs): part()
    for part in (localhost, script, signed, certificates, elevenlabs, others): part()
    for part in (localhost, script, signed, certificates, elevenlabs, others, moves): part()
    for part in (localhost, script, signed, certificates, elevenlabs, others, moves, offline): part()
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
