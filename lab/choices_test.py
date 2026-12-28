"""Choosing what TerpPilot runs on, in the window: what is found, trying, switching while it runs, and what must never happen.
Pretend model servers on this PC, so it costs nothing, and no real sign-in, key or setup file is touched.

    python lab/choices_test.py
    python lab/choices_test.py window     the page itself, clicked through in a Chrome without a window
"""
import json, os, psutil, socket, subprocess, sys, tempfile, threading, time, tomllib, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
os.environ.setdefault("TERPPILOT_LAB", "choices")
HOME = Path(tempfile.mkdtemp()); FILE = HOME / "data" / "setup.toml"; os.environ["TERPPILOT_SETUP"] = str(FILE)
SECRET = "sk-" + "test-0123456789abcdef-not-a-key"
# Pretend installations start with no inherited subscription overrides.
# claude_plan injects conflicting routes separately.
for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_CUSTOM_HEADERS",
          "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
          "OPENAI_API_KEY", "OPENROUTER_API_KEY", "AIMLAPI_API_KEY", "TRUSTEDROUTER_API_KEY", "ELEVENLABS_API_KEY"):
    os.environ.pop(k, None)
os.environ["OPENROUTER_API_KEY"] = SECRET
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, app, choices, parts, speech
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


class Pretend(BaseHTTPRequestHandler):
    """A model server. `have`: its models, `plan`: what it says, `got`: what came in. It answers with its own name, so it is clear who was asked."""
    def log_message(self, *_): pass

    def give(self, status, out):
        out = json.dumps(out).encode(); self.send_response(status); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

    def do_GET(self):
        self.got.append((self.path, dict(self.headers), None)); self.give(200 if self.path.endswith("/models") else 404, dict(data=[dict(id=m) for m in self.have]))

    def do_POST(self):
        self.got.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        if self.plan.get("status"): return self.give(self.plan["status"], dict(error=dict(message=self.plan.get("why", "no"))))
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        put = lambda delta, end=None: (self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=delta, finish_reason=end)])).encode() + b"\n\n"), self.wfile.flush())
        try:
            for w in self.plan["say"]: put(dict(content=w)); time.sleep(self.plan.get("slow", 0))
            put({}, "stop"); self.wfile.write(b"data: [DONE]\n\n")
        except OSError: pass                    # stopped in the middle, on purpose


def serve(name, *have):
    kind = type(name, (Pretend,), dict(plan=dict(say=[f"Hello from {name}."]), got=[], have=have))
    s = ThreadingHTTPServer(("127.0.0.1", 0), kind); threading.Thread(target=s.serve_forever, daemon=True).start()
    return kind, f"http://127.0.0.1:{s.server_port}/v1"


def others():
    """Runs as a program of its own: a model server and a speech server at ports nobody expects, and everything else that can sit behind a port. It says what each was asked."""
    E, e = serve("Erik", "extra-large", "text-embed"); S, s = serve("Sound", "whisper-1"); P, p = serve("Page"); R, r = serve("Bounce"); L, l = serve("Locked", "secret-one"); M, m = serve("Camera")
    P.do_GET = lambda self: (self.send_response(200), self.send_header("Content-Type", "text/html"), self.end_headers(), self.wfile.write(b"<h1>My photos</h1>"))
    R.do_GET = lambda self: (self.send_response(302), self.send_header("Location", e + "/models"), self.send_header("Content-Length", "0"), self.end_headers())
    L.do_GET = lambda self: self.give(401, dict(error="key"))
    def film(self):
        self.send_response(200); self.send_header("Content-Type", "multipart/x-mixed-replace"); self.end_headers()
        try:
            while True: self.wfile.write(b"x" * 1000); time.sleep(.01)
        except OSError: pass                    # nobody watches any more
    M.do_GET = film
    B, b = serve("Both", "whisper-1", "chat-too"); D, d = serve("Drip")          # speech and a chat model in one, as KoboldCpp does; and one whose answer never ends
    def drip(self):
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        try:
            while True: self.wfile.write(b" "); time.sleep(.05)
        except OSError: pass
    D.do_GET = drip
    mute = socket.create_server(("127.0.0.1", 0)); rude = socket.create_server(("127.0.0.1", 0))        # one never says a word, one talks before it is asked, as a database does
    def talk():
        while True: k, _ = rude.accept(); k.sendall(b"\x4a\x00\x00\x00\x0a8.0.36\x00" * 9); k.close()
    threading.Thread(target=talk, daemon=True).start()
    print(json.dumps(dict(pid=os.getpid(), chat=e, sound=s, both=b, rest=[p, r, l, m, d] + [f"http://127.0.0.1:{x.getsockname()[1]}/v1" for x in (mute, rude)])), flush=True)
    for _ in sys.stdin: print(json.dumps([path for path, _, _ in E.got]), flush=True)


def nearby():
    """Look again: every model server on this PC, wherever it listens, and no harm to what else does."""
    choices.SERVERS = {"http://127.0.0.1:9/v1": "vLLM"}; accounts.state = lambda who: "missing"; choices.heard_by = lambda use: True
    it = subprocess.Popen([sys.executable, __file__, "others"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); there = json.loads(it.stdout.readline())
    from unittest.mock import patch
    with patch.object(psutil, "net_connections", side_effect=RuntimeError("GetExtendedTcpTable failed")):
        check("if Windows cannot list listeners, discovery skips unknown ports", choices.strangers(set()) == {})
    choices.SPEECH = [there["both"]]          # a usual port of speech servers
    asked = lambda: (it.stdin.write("\n"), it.stdin.flush(), json.loads(it.stdout.readline()))[-1]
    real = psutil.net_connections; psutil.net_connections = lambda kind: [c for c in real(kind) if c.pid == there["pid"]]          # nothing else that runs on this PC is asked
    try:
        write(""); w = Quiet(); page = choices.Choices(w); rows = lambda: {r["id"]: r for r in w.last["brains"] if r["id"].startswith("at ")}; chat, sound, both = "at " + there["chat"], "at " + there["sound"], "at " + there["both"]; heard = lambda: sorted(x["id"] for x in w.last["speech"]["ears"])
        page.asked(dict(do="look")); check("opening the page asks only the usual ports", not rows() and asked() == [], (rows(), asked()))
        root = os.environ["SystemRoot"]; os.environ["SystemRoot"] = str(Path(psutil.Process(there["pid"]).exe()).parent); page.asked(dict(do="look", wide=True)); os.environ["SystemRoot"] = root
        check("Windows' own programs are left alone", not rows() and asked() == [], (rows(), asked()))
        start = time.time(); page.asked(dict(do="look", wide=True)); took = time.time() - start
        check("Look again finds a model server at any port, and the chat models in it", rows().get(chat, {}).get("models") == ["extra-large"] and rows()[chat]["name"] == "Model server on port " + there["chat"].split(":")[2].split("/")[0] and "unless that program passes it on" in rows()[chat]["about"], rows())
        check("and nothing that is something else, also not one that wants a key", sorted(rows()) == sorted([chat, both]), list(rows()))
        check("a chat model beside the speech at a usual port of those", rows().get(both, {}).get("models") == ["chat-too"], rows())
        check("a speech server is offered for the ears, and not for thinking", heard() == sorted([sound, both]) and sound not in rows(), w.last["speech"])
        check("one that never answers and one that never ends hold nothing up", took < 8, took)
        n = len(asked()); fresh = choices.Choices(w); fresh.asked(dict(do="look", wide=True)); check("one that was just found is not asked for its models twice, only once more for its speech", len(asked()) - n <= 3, asked()[n:])
        page.asked(dict(do="look")); check("it stays on the page", sorted(rows()) == sorted([chat, both]) and heard() == sorted([sound, both]), (rows(), w.last["speech"]))
        page.asked(dict(do="look", wide=True)); check("and is there once, however often he looks", len([r for r in w.last["brains"] if r["id"] == chat]) == 1 and heard() == sorted([sound, both]), w.last["speech"])
        late = choices.Choices(w); late.looks.acquire(); threading.Timer(1, late.looks.release).start(); late.asked(dict(do="look", wide=True)); check("pressed while it was still looking by itself: his look comes behind that, and is not lost", chat in rows(), rows())
        page.asked(dict(do="use", what="brain", id=chat, model="extra-large")); check("one click, and it is in use", parts.read()["brain"].get("address") == there["chat"] and parts.now()["brain"]["model"] == "extra-large", FILE.read_text("utf-8"))
        again = choices.Choices(w); again.asked(dict(do="look")); check("after a new start it still has a name", rows()[chat]["name"].startswith("Model server on port"), rows())
        kept, page.known = page.known, {"at http://127.0.0.1:80801/v1": dict(use="local", address="http://127.0.0.1:80801/v1", model="x")}; w.out.clear(); page.asked(dict(do="look", wide=True)); check("an address with a port that cannot be does not spoil the page", chat in rows(), w.out[-1:]); page.known = kept
        psutil.net_connections = lambda kind: (_ for _ in ()).throw(psutil.AccessDenied()); page.asked(dict(do="look", wide=True)); check("a PC that does not tell its ports: the rest is still found", chat in rows(), (rows(), w.last.get("note")))
    finally:
        psutil.net_connections = real; it.kill()


def until(ok, wait=20):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.03)
    return ok()


def write(text):
    FILE.parent.mkdir(parents=True, exist_ok=True); FILE.write_text(text, "utf-8"); parts.NOW = None


def told():
    """Everything the file can say comes back as it was, and his own notes stay."""
    text = '# mine\n[brain]   # plans\nuse = "claude"\n# a note\n\n[voice]\nuse = "local"   # he likes this one\n\n[addons]\nleave_out = ["media"]\n'
    said = dict(tomllib.loads(text), brain=dict(use="local", model='odd "name" \\ ö', context=9, sees=False, extra=dict(temperature=.3, stop=["a", "b"])))
    out = choices.edited(text, said)
    check("another brain: the file says so", tomllib.loads(out) == said, out)
    check("and the rest of it stays word for word", "# mine\n[brain]   # plans\n" in out and "# a note" in out and 'use = "local"   # he likes this one' in out, out)
    for odd in ('brain = { use = "claude" }\n', '[brain]\nuse="local"\nmodel="x"\n[brain.extra]\ntop_k=3\n', "[brain", '  [brain]\nuse="claude"\n', "", '[brain]\nmodel = """\n[voice]\n"""\n'):
        got = choices.edited(odd, said); check(f"however he wrote it: {odd[:24]!r}", tomllib.loads(got) == said, got)
    check("a choice taken back leaves nothing behind", tomllib.loads(choices.edited(text, dict(voice=dict(use="local"), addons=dict(leave_out=["media"])))) == dict(brain={}, voice=dict(use="local"), addons=dict(leave_out=["media"])))
    example = (Path(parts.HERE) / "setup.example.toml") if (Path(parts.HERE) / "setup.example.toml").is_file() else Path(parts.HERE).parent / "setup.example.toml"
    got = choices.edited(example.read_text("utf-8"), dict(brain=dict(use="chatgpt"))); check("the example file with its help keeps its help", tomllib.loads(got)["brain"] == dict(use="chatgpt") and got.count("#") == example.read_text("utf-8").count("#"), got[:500])
    s = lambda t: parts.read(said=tomllib.loads(t))
    check("what leaves the PC: Claude and the live voice", all(x in parts.leaves(s("")) for x in ("Anthropic", "voice goes to OpenAI")), parts.leaves(s("")))
    check("everything at home: nothing", parts.leaves(s('[brain]\nuse="local"\nmodel="q"\n[voice]\nuse="local"')).startswith("Nothing you say"), 0)
    out = parts.leaves(s('[brain]\nuse="local"\nmodel="q"\n[voice]\nuse="local"\n[addons]\nextra=["dice"]')); check("somebody else's add-on is not answered for", out.startswith("TerpPilot sends nothing") and out.endswith("its author: dice."), out)
    check("a model on another PC is not nothing", "another PC of yours, far" in parts.leaves(s('[brain]\nuse="local"\nmodel="q"\naddress="http://far:1/v1"\n[voice]\nuse="none"')), 0)
    check("agents that stay on Claude are not kept quiet", "background agents" in parts.leaves(s('[brain]\nuse="local"\nmodel="q"\n[voice]\nuse="local"\n[addons]\nuse=["workers"]')), 0)
    out = s('[brain]\nuse="local"\nmodel="gpt-oss:120b-cloud"\n[voice]\nuse="none"'); check("a model that Ollama runs on its own servers is not called at home", "go to Ollama's cloud" in parts.leaves(out) and "own PC" not in parts.told(out)["brain"], (parts.leaves(out), parts.told(out)))
    check("a key says whose", "OpenRouter" in parts.leaves(s('[brain]\nuse="api"\nmaker="openai"\nkey="K"\nmodel="m"\naddress="https://openrouter.ai/api/v1"')), 0)
    name, more = choices.KEYS["AIMLAPI_API_KEY"]
    check("an AI/ML API key: by its name, to its own host, and said so", name == "AI/ML API" and more == dict(maker="openai", address="https://api.aimlapi.com/v1") and parts.goes(dict(use="api", **more)).startswith("AI/ML API (aimlapi.com)")
          and [parts.goes(dict(use="api", maker="openai", address=a)) for a in ("https://api.aimlapi.com.example.test/v1", "https://aimlapi.com/v1")] == ["api.aimlapi.com.example.test", "aimlapi.com"], (name, more))
    name, more = choices.KEYS["TRUSTEDROUTER_API_KEY"]
    check("a TrustedRouter key: by its name, to its own host, and said so", name == "TrustedRouter" and more == dict(maker="openai", address="https://api.trustedrouter.com/v1") and parts.goes(dict(use="api", **more)).startswith("TrustedRouter (trustedrouter.com)")
          and parts.goes(dict(use="api", maker="openai", address="https://api.trustedrouter.com.example.test/v1")) == "api.trustedrouter.com.example.test", (name, more))
    check("  its list, as it comes: the chat models, not the others", choices.chats(dict(object="list", data=[dict(id=i, name=i, architecture=dict(modality=m)) for i, m in (("anthropic/claude-sonnet-5.6", "text+image->text"), ("z-ai/glm-5.3", "text+image->text"), ("openai/text-embedding-3-small", "text->embedding"), ("openai/whisper-1", "audio->transcription"))]))
          == ["anthropic/claude-sonnet-5.6", "z-ai/glm-5.3"], 0)


class Quiet:
    """The server without its windows: keeps what it would have sent to them."""
    def __init__(self): self.out, self.session, self.stuck, self.learned, self.closed = [], None, None, 3, threading.Event()
    def push(self, **m): self.out.append(json.loads(json.dumps(m)))
    last = property(lambda self: next(m for m in reversed(self.out) if m["t"] == "choices"))


def screenshot_choice():
    """Real setup file, simulated model metadata and trial. A capability is not a new preference."""
    from unittest.mock import patch
    import configure, sent
    address = "http://127.0.0.1:11434/v1"
    row = "at " + address
    start = f'[brain]\nuse = "local"\naddress = "{address}"\nmodel = "text"\n'
    args = types.SimpleNamespace(brain="local", model="camera", address=address, voice="local", yes=True, key="", maker="")
    trials = []

    def seed(value):
        parts.FILE.parent.mkdir(parents=True, exist_ok=True)
        parts.FILE.write_text(value, "utf-8")
        parts.NOW = None

    def answer(url, body=None, **kwargs):
        return dict(version="stub", capabilities=["vision"] if body and body.get("model") == "camera" else [])

    def reload():
        parts.NOW = None
        return parts.now()

    # Keep the remembered server (choices.json) out of the later discovery tests.
    with patch.object(parts, "FILE", HOME / "consent" / "setup.toml"), patch.object(parts, "NOW", None), \
         patch.multiple(configure, found_at=lambda a: (address, ["text", "camera"]), ollama=lambda a: address,
                        sizes=lambda a: {}, can=lambda root, model, report_missing=False: ["vision"] if model == "camera" else [],
                        roomy=lambda root, model: model, quick=lambda *a: None), \
         patch.object(choices, "get", answer), patch.object(choices, "trial", lambda role, m, stop: trials.append(m["sees"]) or {}):
        for value, expect in (("false", False), ("true", True), ("", True)):
            initial = start + (f"sees = {value}\n" if value else "")
            seed(initial)
            configure.setup(args)
            check(f"installer keeps screenshot choice {value or 'default'} on a vision model",
                  reload()["brain"]["sees"] is expect and choices.raw()["brain"]["model"] == "camera")
            seed(initial)
            page = choices.Choices(Quiet())
            page.say = lambda text: None
            for model in ("text", "camera"):
                page.to_mind(dict(what="brain", id=row, model=model), False)
                allowed = expect and model == "camera"
                check(f"{value or 'default'} on {model} survives trial, save and reload",
                      trials[-1] is allowed and reload()["brain"]["sees"] is allowed
                      and (value != "false" or choices.raw()["brain"].get("sees") is False))
            # Start with no cached setup or settings page. Read the file the previous process saved.
            probe = "import parts; print(parts.now()['brain']['sees'])"
            fresh = subprocess.check_output([sys.executable, "-B", "-c", probe], cwd=Path(parts.__file__).parent,
                                            env=dict(os.environ, TERPPILOT_SETUP=str(parts.FILE)), text=True, timeout=10)
            check(f"{value or 'default'} after restarting on a vision model", fresh.strip() == str(expect))
        seed(start + "sees = false\n")
        page = choices.Choices(Quiet())
        check("changing providers does not allow pictures", page.table("brain", "chatgpt").get("sees") is False)
        check("a thinker following the brain inherits the refusal", page.table("thinker", row, "camera").get("sees") is False)
        seed(start + "sees = true\n[thinker]\nsees = false\n")
        page.to_mind(dict(what="thinker", id="same"), False)
        after = reload()
        check("same provider can keep a separate refusal", after["brain"]["sees"] and not after["thinker"]["sees"])
        for role in ("brain", "thinker"):
            got = []
            model = types.SimpleNamespace(ask=lambda text, on_text, picture: got.append(picture) or {})
            with patch.object(sent, "BOOK", sent.Book()):
                sent.watch(model, after[role], "").ask("A test", picture=b"fixture")
            check(f"the {role} adapter receives only permitted images", got == ([b"fixture"] if role == "brain" else [None]))

        # A second settings editor can save a refusal while the picker is waiting.
        for phase in ("trial", "refit", "setup", "voice", "voice engine", "save", "installer save", "volume"):
            seed(start + "sees = true\n")
            page = choices.Choices(Quiet())
            page.say = lambda text: None
            saved = start + "sees = false\n[thinker]\nsees = false\n"
            backup = parts.FILE.with_name("setup.before.toml")
            backup.write_bytes(b"# previous backup\n")
            page.engine = "old-local"
            events = []

            def refuse(*args, **kwargs):
                parts.FILE.write_text(saved, "utf-8")
                if phase == "refit":
                    return lambda: events.append("swap"), lambda: events.append("undo")
                if phase == "setup":
                    return dict(use="local", address=address, model="camera", sees=True)
                if phase == "voice":
                    return dict(engine="server", address=address), {}
                if phase == "voice engine":
                    return dict(engine="new-local", address=address), {}
                return {}

            stopped = False
            try:
                if phase in ("save", "installer save", "volume"):
                    def later(commit, *args):
                        refuse()
                        return commit()
                    with patch.object(choices.pc, "patient", later):
                        if phase == "installer save":
                            configure.setup(args)
                        elif phase == "volume":
                            stopped = "setup changed" in (page.tune(speed=105) or "")
                        else:
                            page.to_mind(dict(what="brain", id=row, model="camera"), False)
                elif phase == "setup":
                    with patch.object(configure, "local", refuse):
                        configure.setup(args)
                elif phase in ("voice", "voice engine"):
                    with patch.object(page, "tried_out", refuse):
                        page.to_voice(dict(id=row), False)
                else:
                    if phase == "refit":
                        page.server.session = types.SimpleNamespace(standin=None, active=False)
                    with patch.object(choices, phase, refuse):
                        page.to_mind(dict(what="brain", id=row, model="camera"), False)
            except choices.No as e:
                stopped = phase not in ("setup", "installer save") and "setup changed" in str(e)
            except SystemExit as e:
                stopped = phase in ("setup", "installer save") and e.code == 1
            check("a later refusal survives " + phase,
                  stopped and parts.FILE.read_text("utf-8") == saved and not reload()["brain"]["sees"]
                  and events == (["undo"] if phase == "refit" else []), events)
            if phase in ("voice", "voice engine"):
                check("a rejected server voice leaves the local engine intact", page.engine == "old-local", page.engine)
            check("a stale choice keeps the previous backup at " + phase, backup.read_bytes() == b"# previous backup\n")


def repair_consent():
    """An unrelated save or repair cannot turn the last refusal into permission."""
    from unittest.mock import patch
    import configure
    denied = b'[brain]\nuse = "local"\nmodel = "text"\nsees = false\n[thinker]\nsees = false\n'
    allowed = denied.replace(b"false", b"true")
    args = types.SimpleNamespace(brain="chatgpt", model="", address="", voice="none", yes=True, key="", maker="")
    trials = []

    def open_page(data):
        parts.FILE.write_bytes(data)
        parts.NOW = None
        page = choices.Choices(Quiet())
        page.say = lambda text: None
        return page

    def saved(source, permission):
        now = parts.read()
        return now["brain"]["use"] == source and all(now[role]["sees"] is permission for role in ("brain", "thinker"))

    with patch.object(parts, "FILE", HOME / "repair" / "setup.toml"), patch.object(parts, "NOW", None), \
         patch.object(choices, "trial", lambda role, m, stop: trials.append(m["sees"]) or {}):
        parts.FILE.parent.mkdir(parents=True, exist_ok=True)
        backup = parts.FILE.with_name("setup.before.toml")
        for kind in ("missing", "empty"):
            page = open_page(denied)
            parts.now()
            if kind == "missing":
                parts.FILE.unlink()
            else:
                parts.FILE.write_bytes(b"")
            original = configure.setup_snapshot()
            trials.clear()
            refused = False
            try:
                page.to_mind(dict(what="brain", id="key OPENAI_API_KEY", model="test"), True)
            except choices.No:
                refused = True
            check(kind + " setup cannot send a key trial via defaults",
                  refused and not trials and configure.setup_snapshot() == original, trials)
            why = page.tune(speed=105)
            check(kind + " setup retains the last refusal when adjusting speed",
                  not why and parts.read()["voice"]["speed"] == 105 and saved("local", False), why)

        for kind, data in (("invalid setting", denied + b'modle = "typo"\n'),
                           ("broken table", denied + b"[bad\n"),
                           ("dotted key", b'brain."sees" = false\n[bad\n'),
                           ("inline table", b'brain = { use = "local", sees = false }\n[bad\n'),
                           ("BOM", b'\xef\xbb\xbfsees = false\n[bad\n')):
            page = open_page(allowed)
            parts.now()
            parts.FILE.write_bytes(data)
            check(kind + " is left intact by a volume change",
                  page.tune(loud=80) and parts.FILE.read_bytes() == data)
            page.to_ears(dict(id="off"), False)
            check(kind + " overrides a stale permission when repairing listening",
                  parts.read()["ears"]["use"] == "off" and saved("local", False) and backup.read_bytes() == data)
            parts.FILE.write_bytes(data)
            configure.setup(args)
            check(kind + " preserves the refusal and original bytes at setup",
                  saved("chatgpt", False) and backup.read_bytes() == data)

        broken = denied.replace(b'"local"', b'"api"') + b"[bad\n"
        page = open_page(broken)
        try:
            page.to_ears(dict(id="off"), False)
            refused = False
        except choices.No:
            refused = True
        check("a cold repair trusts only the refusal, not the broken route",
              refused and parts.FILE.read_bytes() == broken and page.said()["brain"]["sees"] is False)
        parts.FILE.write_bytes(b"# brain.sees = false\n[bad\n")
        configure.setup(args)
        check("a comment alone does not change the repair defaults", saved("chatgpt", True))

        page = open_page(denied)
        parts.FILE.write_bytes(allowed)
        page.to_ears(dict(id="off"), False)
        check("a valid later opt-in replaces the cached refusal", saved("local", True))
        trials.clear()
        page = open_page(b"")
        page.to_mind(dict(what="brain", id="key OPENAI_API_KEY", model="test"), True)
        check("a fresh empty setup can still try a key", trials == [True], trials)


def damaged_at_the_start():
    """Everything ran on his PC. A slip in setup.toml, a new start, and one click on the page: no service gets anything that he did not choose there."""
    from unittest.mock import patch
    home = ('[brain]\nuse = "local"\naddress = "http://127.0.0.1:11434/v1"\nmodel = "qwen"\nsees = false\n\n[voice]\nuse = "local"\nspeed = 110\n\n'
            '[ears]\nuse = "small"\n\n[addons]\nleave_out = ["media"]\n')

    def start(data):
        parts.FILE.write_bytes(data)
        parts.NOW = None
        page = choices.Choices(Quiet())
        page.say = lambda text: None
        return page

    def click(page, do):
        """What the page answers, and what the file says then."""
        try:
            do(page)
        except choices.No as e:
            return str(e), None
        return "", parts.read()

    off, ears = lambda page: page.to_addons(dict(id="draw", on=False), False), lambda page: page.to_ears(dict(id="tiny"), False)
    voice, hard = lambda page: page.to_voice(dict(id="local"), False), lambda page: page.to_mind(dict(what="thinker", id="same"), False)
    model = lambda page: page.to_mind(dict(what="brain", id="at http://127.0.0.1:11434/v1", model="qwen"), False)
    with patch.object(parts, "FILE", HOME / "damaged" / "setup.toml"), patch.object(parts, "NOW", None), \
         patch.object(choices, "trial", lambda role, m, stop: {}), patch.object(choices, "fitted", lambda m, *a: m):
        parts.FILE.parent.mkdir(parents=True, exist_ok=True)
        for slip, text in (("a name that is not there", home.replace('"small"\n', '"small"\ndevise = "cpu"\n')), ("no quotes", home.replace('"small"', "small")), ("half a heading", home.replace("[voice]", "[voice")),
                           ("a misspelt heading", home.replace("[brain]", "[brian]")), ("a misspelt kind", home.replace('"local"', '"lokal"')), ("typing only", home.replace('[voice]\nuse = "local"', '[voice]\nuse = "none"') + "[bad\n"),
                           ("only its beginning", home[:14]), ("only zeros", "\0" * 300), ("a note about a service", home + '# use = "claude"\n[bad # use = "claude"\n'),
                           ("quoted note", home + '[options.draw]\nnote = "Do not use Claude"\n[bad\n'),
                           ("other role", home + '[options.draw]\nuse = "api"\n[bad\n'),
                           ("too many nested lists", home + "nested = " + "[" * 1500 + "]" * 1500)):
            for data in (text.encode(), text.encode("utf-16")) if slip == "no quotes" else (text.encode(),):
                page = start(data)
                got = [click(page, do) for do in (off, ears, voice, hard)]
                check(f"damaged at the start, {slip}: no click picks a service, and the file stays as it is", all("under Planning first" in why for why, _ in got) and parts.FILE.read_bytes() == data, got)
                why, now = click(page, model)
                check("  once he chose his model, all of it is on this PC, and what he wrote is beside it", now and parts.stays(now) and not now["brain"]["sees"] and now["voice"]["use"] == ("none" if slip == "typing only" else "local")
                      and parts.FILE.with_name("setup.before.toml").read_bytes() == data, why or now)
                why, now = click(page, off)
            parts.NOW = None
            check("  and the next click changes only what it is for, even after restart",
                  now and parts.stays(parts.now()) and "draw" in parts.now()["addons"]["leave_out"]
                  and parts.FILE.with_name("setup.before.toml").read_bytes() == data, why or now)
        for what, text in (("brain", home.replace('"local"\naddress', '"claude"\naddress')), ("voice", home.replace('"local"\nspeed', '"chatgpt"\nspeed'))):
            broken = (text + "[bad\n").encode()
            page = start(broken)
            why, now = click(page, off)
            check(f"a broken {what} choice cannot authorize a service", not now and "Planning" in why and parts.FILE.read_bytes() == broken, why or now)
            why, now = click(page, model)
            check(f"a local repair after a broken {what} choice stays local", now and parts.stays(now) and not now["brain"]["sees"], why or now)
        page = start(b"[brain\n")
        click(page, off)
        parts.FILE.write_text(home, "utf-8")
        why, now = click(page, off)
        check("once he has corrected the file, everything in it counts", now and parts.stays(now) and now["brain"]["model"] == "qwen" and "media" in now["addons"]["leave_out"], why or now)
        parts.FILE.write_bytes(b"[brain\n")
        why, now = click(page, ears)
        check("and if it breaks again while the program runs, that is what is kept", now and parts.stays(now) and now["brain"]["model"] == "qwen", why or now)


def vision_lookup():
    """An unavailable capabilities service says nothing about the model's vision."""
    import configure, ssl, urllib.error
    from unittest.mock import patch
    address = "http://127.0.0.1:11434/v1"
    model = choices.copy_of("camera")
    trials = []

    def reply(url, body=None, **kwargs):
        if url.endswith("/api/version"):
            return dict(version="stub")
        assert url.endswith("/api/show"), url
        if error == "certificate":
            raise ssl.SSLCertVerificationError("certificate failed")
        if error == "HTTP":
            raise urllib.error.HTTPError(url, 503, "busy", {}, None)
        return error

    with patch.object(parts, "FILE", HOME / "vision" / "setup.toml"), patch.object(parts, "NOW", None), \
         patch.multiple(configure, get=reply, found_at=lambda a: (a.address, [a.model]), cards=lambda: [],
                        sizes=lambda root: {}, quick=lambda *a: None), \
         patch.object(choices, "get", reply), patch.object(choices, "trial", lambda role, m, stop: trials.append(m["sees"]) or {}):
        parts.FILE.parent.mkdir(parents=True, exist_ok=True)
        for error, sees, target, server, expected in (
            ("certificate", "true", model, address, True), ("HTTP", "true", model, address, True),
            ({}, "true", model, address, True), (dict(capabilities=[]), "true", model, address, False),
            ("HTTP", "true", choices.copy_of("other"), address, False),
            ("HTTP", "true", model, address.replace("11434", "11435"), False),
            (dict(capabilities=["vision"]), "false", model, address, False),
        ):
            for action in ("setup", "picker"):
                parts.NOW = None
                parts.FILE.write_text(f'[brain]\nuse = "local"\naddress = "{address}"\nmodel = "{model}"\nsees = {sees}\n', "utf-8")
                if action == "setup":
                    configure.setup(types.SimpleNamespace(brain="local", model=target, address=server, voice="none", yes=True, key="", maker=""))
                else:
                    page = choices.Choices(Quiet())
                    page.say = lambda text: None
                    page.to_mind(dict(what="brain", id="at " + server, model=target), False)
                read = parts.read()["brain"]
                check(f"{action} vision for {target} at {server} with {error}",
                      read["sees"] is expected and (action == "setup" or trials[-1] is expected), read["sees"])


def signed_in_while_looking():
    """The panel asks for an ordinary look on 'signed in', even if an older one is still running."""
    from unittest.mock import patch
    write('[brain]\nuse = "chatgpt"\n[voice]\nuse = "none"\n')
    w = Quiet()
    page = choices.Choices(w)
    page.known = {}
    page.found = dict(claude="out", chatgpt="out", places={}, ears={"auto": True}, voices=["test"])
    sampled, finish, done = threading.Event(), threading.Event(), threading.Semaphore(0)
    status, seen = "out", []

    def signed(who):
        if who == "claude":
            return "out"
        answer = status
        seen.append(answer)
        if answer == "out":
            sampled.set()
            finish.wait(5)
        return answer

    def refresh():
        page.asked(dict(do="look"))
        done.release()

    with patch.object(choices, "signed", signed), patch.object(choices, "SERVERS", {}), patch.object(choices, "SPEECH", []), \
         patch.object(choices, "card", return_value=None), patch.object(choices, "strangers", return_value={}) as wide:
        workers = [threading.Thread(target=refresh, daemon=True) for _ in range(7)]
        workers[0].start()
        try:
            # The initial settings snapshot can be slow on a fresh Windows
            # install. Start the race at the actual probe, never before it.
            if not sampled.wait(20):
                raise AssertionError("the first scan did not reach the sign-in probe")
            status = "in"
            for t in workers[1:]:
                t.start()
            check("repeated requests leave at most one waiting and none probing in parallel",
                  all(done.acquire(timeout=2) for _ in workers[2:]) and seen == ["out"], seen)
        finally:
            finish.set()
        for t in workers:
            t.join(3)
        row = next(r for r in w.last["brains"] if r["id"] == "chatgpt")
        check("signing in during a scan restores Try after a single ordinary refresh",
              not any(t.is_alive() for t in workers) and seen == ["out", "in"] and not wide.called and not row["fix"] and not w.last["live"], (seen, row))
        refresh()
        check("the next ordinary look still runs once", seen == ["out", "in", "in"], seen)


def trial_auth():
    """A successful response carrying a login failure cannot replace a working model."""
    from unittest.mock import patch
    path = HOME / "trial-auth" / "setup.toml"
    path.parent.mkdir(exist_ok=True)
    with patch.object(parts, "FILE", path), patch.object(parts, "NOW", None), patch.object(choices.brains, "make") as make:
        path.write_text('[brain]\nuse = "chatgpt"\n[voice]\nuse = "none"\n', "utf-8")
        before, active = path.read_bytes(), parts.now()
        page = choices.Choices(Quiet())
        page.say, page.show = lambda text: None, lambda **kw: None
        row = dict(what="brain", id="key OPENROUTER_API_KEY", model="test-model")
        mark = "brain " + row["id"]
        failures = []
        for error in ("credentials required", "Error: invalid API key " + SECRET, "AUTHENTICATION_REQUIRED"):
            for action in ("try", "use"):
                make.return_value.ask.return_value = dict(final=error, total=3)
                page.change(action, row)
                result = page.tried[mark]
                if not (result.get("wrong") and "said" not in result and SECRET not in str(result)
                        and path.read_bytes() == before and parts.now() is active):
                    failures.append(action)
        check("credential errors in model replies never count as a working connection", not failures, failures)
        for action in ("try", "use"):
            make.return_value.ask.return_value = dict(final='<html><title>Guest Wi-Fi</title><form action="/login">Sign in to the network</form></html>', total=3)
            page.change(action, row)
            result = page.tried[mark]
            check(f"{action}: a network sign-in is not a provider login", "in the browser" in result.get("wrong", "")
                  and "said" not in result and path.read_bytes() == before and parts.now() is active, result)
        answer = "Air scatters blue light more strongly than red light."
        make.return_value.ask.return_value = dict(final=answer, total=3)
        page.change("use", row)
        check("a normal trial still answers and switches the model", page.tried[mark].get("said") == answer
              and choices.raw()["brain"]["model"] == parts.now()["brain"]["model"] == row["model"])


def claude_plan():
    """Switch from a paid API to a plan. No CLI, real environment, file, or provider."""
    from unittest.mock import patch
    import welcome
    page = choices.Choices.__new__(choices.Choices)
    page.server, page.one, page.tried = types.SimpleNamespace(session=None, stuck=None), threading.Lock(), {}
    page.good = {}
    page.found, page.lists, page.known = dict(claude="in", chatgpt="in", places={}), {}, {}
    page.at_key, page.show, page.say = lambda k: "", lambda **kw: None, lambda text: None
    page.slipped = lambda *a: False
    api = dict(use="api", maker="anthropic", key="ANTHROPIC_API_KEY", model="test-model")
    page.said = lambda: dict(brain=dict(api), thinker=dict(api), voice=dict(use="none"))
    saved, registry, process = [], {}, types.SimpleNamespace(environ={})
    real_trial = choices.trial
    page.starts = threading.Lock()
    page.replace = lambda new, said, redo, *, original: saved.append(said)

    def request(role, action, source="claude"):
        page.change(action, dict(what=role, id=source))
        return page.tried[f"{role} {source}"].get("wrong", "")

    with patch.object(parts, "os", process), patch.object(welcome, "os", process), \
            patch.object(parts, "looked_up", side_effect=lambda k: registry.get(k, "")), \
            patch.object(accounts, "state", return_value="in") as login, \
            patch.object(choices, "trial", return_value=dict(said="ready")) as trial:
        for where in (registry, process.environ):
            for name, value in (("ANTHROPIC_API_KEY", SECRET), ("ANTHROPIC_AUTH_TOKEN", SECRET),
                                ("ANTHROPIC_BASE_URL", "https://gateway.example"), ("CLAUDE_CODE_USE_VERTEX", "1")):
                with patch.dict(where, {name: value}):
                    row = next(r for r in page.rows(page.said()) if r["id"] == "claude")
                    assert row["fix"] and SECRET not in str(row) and "gateway.example" not in str(row)
                    for role in ("brain", "thinker"):
                        for action in ("try", "use"):
                            assert "advanced setup" in request(role, action)
        assert not login.called and not trial.called and not saved
        for how in ("key", "out", "unknown", "missing", "unfit"):
            login.return_value = how
            for role in ("brain", "thinker"):
                for action in ("try", "use"):
                    assert "subscription" in request(role, action)
        login.assert_called_with("claude", plan=True)
        login.side_effect = lambda *a, **kw: page.halt.set() or "in"
        assert "Stopped" in request("brain", "use")
        login.side_effect = lambda *a, **kw: registry.update(ANTHROPIC_API_KEY=SECRET) or "in"
        assert "advanced setup" in request("thinker", "try")
        check("neither Try nor Use can bill a key or gateway as a Claude plan", not trial.called and not saved)

        login.reset_mock()
        login.side_effect, login.return_value = None, "in"
        assert not request("brain", "try", "key ANTHROPIC_API_KEY") and not login.called
        assert trial.call_args.args[1]["use"] == "api" and not trial.call_args.args[1].get("plan_only")
        registry.clear()
        trial.reset_mock()
        for role in ("brain", "thinker"):
            assert not request(role, "try") and not saved
            assert trial.call_args.args[1]["plan_only"] is True
        assert trial.call_count == 2
        assert not request("thinker", "use") and len(saved) == 1
        assert saved[0]["thinker"]["use"] == "claude" and saved[0]["brain"] == api
        assert saved[0]["thinker"]["plan_only"] is True
        login.side_effect = lambda *a, **kw: "key" if page.starts.locked() else "in"
        check("explicit API and clean plan still work, a changed login cannot be saved",
              "API billing" in request("brain", "use") and len(saved) == 1)

        legacy = dict(use="claude", model="sonnet", plan_only=False)
        page.known["claude"] = legacy
        page.said = lambda: dict(brain=dict(use="chatgpt"), thinker=dict(legacy))
        login.side_effect, trial.side_effect = None, real_trial
        with patch.object(choices.brains, "make") as make:
            make.return_value.ask.return_value = dict(final="ready", total=1)
            assert not request("brain", "use")
            make.assert_called_once()
            assert make.call_args.kwargs["setup"]["brain"]["plan_only"] is True
        check("a remembered Claude model is tried and saved on the plan only for the chosen role",
              len(saved) == 2 and saved[-1]["brain"] == dict(legacy, plan_only=True)
              and saved[-1]["thinker"] == legacy and legacy["plan_only"] is False)


def stopped_speech():
    """A warm-up can finish just after Stop. No second request, sample or saved choice can follow it."""
    from unittest.mock import patch
    for role in ("ears", "voice"):
        page = choices.Choices.__new__(choices.Choices)
        page.halt, page.said, page.server = threading.Event(), dict, types.SimpleNamespace(out=[])
        page.server.push = lambda **m: page.server.out.append(m)
        page.offers, page.tried, calls = {}, {}, []
        page.say = lambda *a: None
        def send(*args):
            calls.append("request")
            if len(calls) == 1:
                page.halt.set()
            return [types.SimpleNamespace(text="ready")], {}
        fake = types.SimpleNamespace(ask=send, says=types.SimpleNamespace(ask=send), close=lambda: None)
        req = dict(id="at http://127.0.0.1:9/v1", model="demo")
        with patch.object(choices.nearby, "Hears", return_value=fake), patch.object(choices.speech, "Server", return_value=fake), \
             patch.object(choices, "spoken", return_value=(b"mock", True)), patch.object(choices.speech.Reader, "wav", side_effect=lambda *a: calls.append("request") or b"voice"):
            try:
                page.tried_out(role, req, True)
            except choices.No as e:
                check(role + " stops after warm-up", "Stopped" in str(e) and calls == ["request"] and not (page.server.out or page.offers or page.tried), (e, calls))
            else:
                check(role + " stops after warm-up", False)
            page.halt = threading.Event()
            _, got = page.tried_out(role, req, True)
            check(role + " can be tested again", bool(got["said"]) and len(calls) == 3 and len(page.server.out) == int(role == "voice"), (got, calls))
    for url in ("http://@127.0.0.1/", "http://127.0.0.1/v1#other", "http://127.0.0.1:80000/v1", "http://some host/v1"):
        try: choices.base(url)
        except choices.No: continue
        check("reject a malformed speech address before looking for models", False, url)


def stopped_probe(model):
    """Stop while the model is still loading, including when the answer wins the race with the polling loop."""
    row = "at " + model["address"]
    request = dict(what="brain", id=row, model=model["model"])
    page = choices.Choices.__new__(choices.Choices)
    page.known = {row: dict(model, effort="high")}
    page.good = {}
    page.said = lambda: dict(brain=dict(model, effort=""))
    check("the current setup file takes precedence over a remembered setting", page.table("brain", row, model["model"])["effort"] == "")
    page.said, page.known = dict, {}
    started, release, ended = threading.Event(), threading.Event(), threading.Event()
    page.halt = threading.Event()
    calls, errors = [], []
    page.put, page.say = lambda *a: calls.append("write"), lambda *a: None
    real = choices.get, choices.trial

    def probe(url, body=None, **kwargs):
        if not body:
            return {}
        started.set()
        release.wait(5)
        ended.set()
        return dict(choices=[dict(message=dict(content="Ready"))])

    def use():
        try:
            page.to_mind(request, False)
        except Exception as e:
            errors.append(str(e))

    try:
        choices.get = probe
        choices.trial = lambda *a: calls.append("trial") or dict(said="ok")
        worker = threading.Thread(target=use, daemon=True)
        worker.start()
        ready = started.wait(2)
        page.asked(dict(do="stop"))
        worker.join(1)
        early = not worker.is_alive()
        release.set()
        worker.join(2)
        check("Stop returns before the blocked effort probe and its late answer starts no trial", ready and early and ended.wait(1) and not calls and errors == ["Stopped. Nothing was changed."], (calls, errors))
        page.halt = threading.Event()
        choices.trial = lambda *a: page.halt.set() or dict(said="ok")
        use()
        check("a trial ending together with Stop cannot change settings", not calls and errors == ["Stopped. Nothing was changed."] * 2, (calls, errors))
    finally:
        release.set()
        choices.get, choices.trial = real


def denied():
    """Find uses the typed endpoint alone. No credentials, no connections."""
    from unittest.mock import patch
    from urllib.error import HTTPError
    page = choices.Choices.__new__(choices.Choices)
    page.lists, page.offers, page.tried, page.found = {}, {}, {}, {"places": {}}
    page.one, page.looks, page.server = threading.Lock(), threading.Lock(), types.SimpleNamespace(session=None)
    shown = []
    page.show = lambda **m: shown.append(m)
    at = "https://lab.invalid/one/v1"
    def find(address):
        page.asked(dict(do="address", what="brain", id=address))
        return shown[-1].get("last", {}).get("wrong", "")

    with patch.object(choices.line, "reaches", return_value=True), patch.object(choices, "get") as request:
        for code, advice in [(401, "-Brain api"), (403, "permission"), (404, "base address"), (429, "Wait"), (500, "server's status")]:
            request.side_effect = HTTPError(at, code, SECRET, {}, None)
            text = find(at)
            check(f"Find explains HTTP {code} without leaking the response or adding a server",
                  f"HTTP {code}" in text and advice in text and at not in text and SECRET not in str(shown)
                  and page.found == {"places": {}} and choices.models(at) is None, text)
        request.side_effect = None
        request.return_value = dict(data=[dict(id="ok")])
        check("the same server can be found again", not find(at) and page.found[at] == ["ok"]
              and all(c.args == (at + "/models",) and not c.kwargs.get("key") for c in request.call_args_list), request.call_args_list)
        request.reset_mock()
        for pasted in (at + "?token=private-value", "https://me:private-pass@lab.invalid/v1"):
            check("a pasted credential is cleared before Find", find(pasted) and shown[-1].get("slip") == dict(what="brain", id="")
                  and "private-" not in str(shown) + str(page.tried) and not request.called)


def fixed_model_rows():
    """Try and Use must match the model named on each row without a text box."""
    from unittest.mock import patch
    page = choices.Choices.__new__(choices.Choices)
    page.good, page.found, page.lists, page.tried = {}, None, {}, {}
    page.halt, page.say, page.claude_plan = threading.Event(), lambda *_: None, lambda: None
    key = "ANTHROPIC_API_KEY"
    local = dict(use="local", model="offline", sees=False)
    paid = dict(use="api", maker="anthropic", key=key, sees=False)
    with patch.dict(os.environ, ANTHROPIC_BASE_URL=""), patch.object(choices.configure, "setup_snapshot", return_value=None), \
            patch.object(choices.welcome, "override", return_value=""), patch.object(parts, "has", lambda k: k == key), \
            patch.object(choices, "raw", lambda: page.said()), patch.object(choices, "trial") as trial:
        trial.return_value = dict(said="ok")
        for kind in ("anthropic", "claude", "chatgpt"):
            provider = paid if kind == "anthropic" else dict(use=kind, sees=False)
            first, second = parts.MODELS[kind]
            row_id = "key " + key if kind == "anthropic" else kind
            page.known = {row_id: dict(provider, model=second)}
            for role, brain, thinker, expected in (
                    ("brain", local, dict(provider, model=second), first),
                    ("thinker", dict(provider, model=first), local, second),
                    ("thinker", local, dict(provider, model=first), first)):
                saved = []
                page.said = lambda: dict(brain=dict(brain), thinker=dict(thinker))
                page.put = lambda settings, **kw: saved.append(parts.read(said=settings))
                row = next(r for r in page.rows(parts.read(said=page.said())) if r["id"] == row_id)
                # panel.html sends the raw role model or an empty string when the row has none.
                request = dict(what=role, id=row_id, model=row.get("model", {}).get(role, ""))
                trial.reset_mock()
                page.to_mind(request, True)
                page.to_mind(request, False)
                models = [call.args[1] for call in trial.call_args_list] + [s[role] for s in saved]
                check(f"{kind} {role} shows, tries and saves {expected}",
                      row["usual"][role] == parts.called(expected) and len(saved) == 1 and len(models) == 3
                      and all(m["model"] == expected and choices.source(m) == row_id and not m["sees"]
                              and bool(m.get("plan_only")) == (kind == "claude") for m in models),
                      (row["usual"][role], [m["model"] for m in models]))


def key_routes():
    """No file, account, environment lookup or transport. Record the destinations of List, Try and Use."""
    from unittest.mock import patch
    page = choices.Choices.__new__(choices.Choices)
    page.good, page.found, page.lists, page.tried = {}, None, {}, {}
    page.halt, page.show, page.say = threading.Event(), lambda: None, lambda text: None
    key = "OPENAI_API_KEY"
    old = dict(use="api", key=key, maker="openai", model="old", address="https://old.example/v1")
    a = dict(old, model="first", address="https://gateway.example/one/v1")
    b = dict(old, model="second", address="https://gateway.example/two/v1")
    said, calls, saved = dict(brain=a, thinker=b), [], []
    page.known = {"key " + key: old, choices.source(a): old, "key PRIVATE_THING": dict(old, key="PRIVATE_THING")}
    def save(settings, *, original, claude_plan=False):
        if claude_plan:
            raise AssertionError("an API endpoint cannot select a Claude subscription")
        saved.append(settings)
    page.put = save

    def listing(at, name, wait):
        calls.append(("list", at, name))
        return [at.split("/")[-2]]

    def trial(role, m, halt):
        calls.append((role, m["address"], m["key"]))
        return dict(said="ok")

    with patch.object(choices, "raw", lambda: {r: dict(m) for r, m in said.items()}), patch.object(parts, "has", lambda k: k == key), \
            patch.object(choices, "models", listing), patch.object(choices, "trial", trial):
        rows = lambda: {r["id"]: r for r in page.rows(parts.read(said=said))}
        first, second = choices.source(a), choices.source(b)
        seen = rows()
        check("one key, two paths: each role sees its own row and no private path", first != second and seen[first]["roles"] == ["brain"] and seen[second]["roles"] == ["thinker"] and "/one/" not in json.dumps(seen))
        for role, id, current in (("brain", first, a), ("thinker", second, b)):
            page.asked(dict(do="models", what=role, id=id))
            page.to_mind(dict(what=role, id=id, model="other"), role == "brain")
        check("List, Try and Use ignore remembered hosts and keep the selected role's endpoint",
              calls == [("list", a["address"], key), ("brain", a["address"], key), ("list", b["address"], key), ("thinker", b["address"], key)]
              and saved[0]["thinker"]["address"] == b["address"] and rows()[first]["models"] == ["one"] and rows()[second]["models"] == ["two"], calls)
        calls.clear()
        page.lists.clear()
        def refused(role, id):
            for request in (lambda: page.list(role, id), lambda: page.to_mind(dict(what=role, id=id, model="other"), False)):
                try:
                    request()
                except choices.No:
                    continue
                raise AssertionError("accepted a different destination")

        for role, id in (("brain", second), ("thinker", first), ("brain", "key " + key), ("brain", "key PRIVATE_THING"), (None, first), ("brain", "key " + key + " https://elsewhere.example")):
            refused(role, id)
        said["brain"] = dict(a, address="https://changed.example/v1")
        refused("brain", first)
        with patch.object(choices, "raw", lambda: None):
            refused("brain", first)
        check("a changed or broken setup, another role and a forged row send nothing", not calls and len(saved) == 1, calls)
        with patch.object(choices, "trial", lambda *args: said.update(thinker=a) or dict(said="ok")):
            try:
                page.to_mind(dict(what="thinker", id=second, model="other"), False)
            except choices.No as e:
                check("Use leaves an endpoint changed during the trial alone", "setup changed" in str(e) and len(saved) == 1)
            else:
                raise AssertionError("overwrote a changed setup")
        said["brain"] = dict(a, address="http://gateway.example/v1")
        page.list("brain", choices.source(said["brain"]))
        check("focus alone never sends a key over public HTTP", not calls)
        said["brain"] = dict(a, key="MY_GATEWAY_KEY")
        own = choices.source(said["brain"])
        with patch.object(parts, "has", lambda k: k == "MY_GATEWAY_KEY"):
            page.list("brain", own)
            page.to_mind(dict(what="brain", id=own, model="other"), True)
        check("an explicitly configured custom variable works at its own address", calls == [("list", a["address"], "MY_GATEWAY_KEY"), ("brain", a["address"], "MY_GATEWAY_KEY")], calls)
        calls.clear()
        said.clear()
        refused("brain", own)
        router = "OPENROUTER_API_KEY"
        with patch.object(parts, "has", lambda k: k == router):
            page.list("brain", "key " + router)
            page.to_mind(dict(what="brain", id="key " + router, model="other"), True)
        at = choices.KEYS[router][1]["address"]
        check("a built-in service still works after the custom key is removed", calls == [("list", at, router), ("brain", at, router)], calls)

        custom, standard = "TEAM_CLAUDE_KEY", "ANTHROPIC_API_KEY"
        api = dict(use="api", maker="anthropic", key=custom)
        said.update(brain=dict(api, model="small"), thinker=dict(api, model="large"))
        own, direct = choices.source(api), choices.source(dict(api, key=standard))
        calls.clear()
        with patch.object(parts, "has", lambda k: k in (custom, standard)), \
                patch.object(choices, "trial", lambda role, m, halt: calls.append((role, m["key"], m["model"])) or dict(said="ok")):
            seen = rows()
            check("a custom Anthropic key without a list allows typing either model",
                  seen[own]["types"] and seen[own]["models"] == [] and seen[own]["model"] == dict(brain="small", thinker="large"))
            check("the built-in Anthropic key still offers the usual models",
                  not seen[direct]["types"] and seen[direct]["usual"] == {r: parts.called(m) for r, m in zip(("brain", "thinker"), parts.MODELS["anthropic"])})
            page.list("brain", own)
            page.to_mind(dict(what="brain", id=own, model="test-model"), True)
            page.to_mind(dict(what="thinker", id=own, model="chosen-model"), False)
            check("focus sends nothing and Try and Use keep the custom key and typed models",
                  calls == [("brain", custom, "test-model"), ("thinker", custom, "chosen-model")] and saved[-1]["brain"] == said["brain"]
                  and saved[-1]["thinker"] == dict(api, model="chosen-model"), calls)

        said.clear()
        said["brain"] = dict(a, sees=False, extra=dict(temperature=0.4))
        trials = []
        with patch.object(choices, "trial", lambda role, m, halt: trials.append(m) or dict(said="ok")):
            for role, row in (("brain", first), ("brain", "key " + router), ("thinker", "key " + router)):
                request = dict(what=role, id=row, model="custom/selected")
                page.to_mind(request, True)
                page.to_mind(request, False)
                kept = parts.read(said=tomllib.loads(choices.edited("", saved[-1])))[role]
                check(f"{role} stays text-only through Try, Use and reload with {row.split()[1]}",
                      all(m["sees"] is False and m["model"] == "custom/selected" and choices.source(m) == row
                          and "extra" not in m for m in [*trials[-2:], kept]))
            # Exercise a verified plan without asking the real CLI. The API-only
            # save spy above must still reject an unexpected subscription switch.
            with patch.object(accounts, "state", return_value="in") as login, \
                    patch.object(parts, "looked_up", return_value=""), patch.object(page, "put") as commit:
                page.to_mind(dict(what="brain", id="claude"), False)
                login.assert_called_once_with("claude", plan=True)
                commit.assert_called_once_with(dict(brain=dict(use="claude", sees=False, plan_only=True)),
                                               original=choices.configure.setup_snapshot(), claude_plan=True)
                check("a verified plan inherits the opt-out without the API key or address",
                      trials[-1]["sees"] is False and trials[-1]["plan_only"] is True)
            said["thinker"] = dict(b, key="OTHER_KEY", sees=True)
            page.to_mind(dict(what="thinker", id=first, model="chosen"), False)
            check("choosing a text-only destination still respects its restriction",
                  trials[-1]["sees"] is False and saved[-1]["thinker"]["sees"] is False)
            page.to_mind(dict(what="thinker", id="key " + router, model="chosen"), False)
            check("an independent role keeps normal image support", trials[-1]["sees"] is True and saved[-1]["brain"] == said["brain"])
            said.update(brain=a, thinker=dict(b, sees=False))
            page.to_mind(dict(what="thinker", id="same"), False)
            same = parts.read(said=saved[-1])
            check("Same as planning changes the source without dropping the thinker's opt-out",
                  same["brain"]["sees"] and not same["thinker"]["sees"] and same["thinker"]["model"] == a["model"])
            check("the thinker's explicit override survives leaving Same as planning",
                  page.table("thinker", "key " + router, "chosen", saved[-1])["sees"] is False)

            address = "http://192.0.2.12:11434/v1"
            at = dict(what="brain", id="at " + address, model="camera")
            routed = dict(what="brain", id="key " + router, model="custom/chosen")

            def discovery(url, body, wait):
                if url.endswith("/api/show"):
                    return dict(capabilities=[] if body["model"] == "text" else ["vision"])
                return {"/api/version": dict(version="1"), "/api/create": {}}[url.removeprefix(address.removesuffix("/v1"))]

            with patch.object(choices, "get", discovery):
                said.clear()
                said["brain"] = dict(a, sees=False)
                page.known[at["id"]] = dict(use="local", address=address, model="camera", sees=True)
                page.to_mind(at, True)
                page.to_mind(at, False)
                said.update(tomllib.loads(choices.edited("", saved[-1])))
                check("a remembered network model and its vision probe cannot override an API opt-out",
                      all(m["sees"] is False and m["address"] == address and "key" not in m
                          for m in [*trials[-2:], said["brain"], parts.read(said=said)["brain"]]))
                page.to_mind(routed, False)
                check("the opt-out survives a return from a network PC to a routed service",
                      not trials[-1]["sees"] and saved[-1]["brain"]["sees"] is False and trials[-1]["model"] == routed["model"])
                said["brain"] = a
                page.to_mind(at, False)
                check("without an opt-out a vision-capable server still works", trials[-1]["sees"] and saved[-1]["brain"]["sees"])
                page.to_mind(dict(at, model="text"), False)
                said.update(tomllib.loads(choices.edited("", saved[-1])))
                check("a text model gets no pictures without turning a detected limitation into a lasting opt-out",
                      "sees" not in said["brain"] and not trials[-1]["sees"] and not parts.read(said=said)["brain"]["sees"])
                page.to_mind(routed, False)
                check("a local model's capabilities do not change a new API model's defaults", trials[-1]["sees"] is True)

                # Older installers wrote false for text-only models. It is indistinguishable
                # from a refusal. Show the detected capability without granting permission.
                legacy = dict(use="local", address=address, model="text", context=choices.ROOM, sees=False)
                said["brain"] = legacy
                notices = []
                page.one, page.offers = threading.Lock(), {}
                page.show = lambda **kw: notices.append(kw)
                page.change("use", at)
                reloaded = tomllib.loads(choices.edited("", saved[-1]))
                check("an upgraded local model reports vision but stays text only until he opts in",
                      notices[-1].get("at") == "brain" and "sees = true under [brain]" in notices[-1]["note"]
                      and trials[-1]["model"] == choices.copy_of("camera") and not trials[-1]["sees"]
                      and reloaded["brain"]["sees"] is False and not parts.read(said=reloaded)["brain"]["sees"], notices)
                page.known[at["id"]] = legacy
                said["brain"] = dict(reloaded["brain"], sees=True)
                page.change("use", at)
                check("an explicit opt-in for this model takes precedence over the remembered text model",
                      "note" not in notices[-1] and trials[-1]["sees"] and saved[-1]["brain"]["sees"]
                      and parts.read(said=saved[-1])["brain"]["sees"], notices)
                def no_metadata(url, body, wait):
                    if url.endswith("/api/show"):
                        raise OSError("no model metadata")
                    return discovery(url, body, wait)
                said["brain"] = legacy
                with patch.object(choices, "get", no_metadata):
                    page.change("use", at)
                check("missing metadata does not prevent text-only setup or promise pictures",
                      "note" not in notices[-1] and not trials[-1]["sees"] and saved[-1]["brain"]["sees"] is False
                      and trials[-1]["model"] == choices.copy_of("camera"), notices)


def rules():
    A, a = serve("Anna", "small-one", "big-one", "text-embed"); B, b = serve("Bert", "only-one"); C, c = serve("Cloud", "maker/model-x")
    choices.SERVERS = {a: "Ollama", b: "LM Studio", "http://127.0.0.1:9/v1": "vLLM"}; choices.SPEECH = []; choices.KEYS["OPENROUTER_API_KEY"] = ("OpenRouter", dict(maker="openai", address=c))
    accounts.state = lambda who: dict(claude="missing", chatgpt="out")[who]; choices.heard_by = lambda use: use != "tiny"
    write(""); w = Quiet(); page = choices.Choices(w); page.asked(dict(do="look")); m = w.last; rows = {r["id"]: r for r in m["brains"]}
    check("it finds the servers that run and what is in them", [rows["at " + x]["models"] for x in (a, b)] == [["small-one", "big-one"], ["only-one"]] and m["absent"] == ["vLLM"], m["brains"])
    check("a key by its name, and what it costs", "Key in OPENROUTER_API_KEY" in rows["key OPENROUTER_API_KEY"]["about"] and "Costs per use" in rows["key OPENROUTER_API_KEY"]["about"] and "key OPENAI_API_KEY" not in rows, rows)
    check("signed out is offered a sign-in", rows["chatgpt"]["fix"] == "Sign in to ChatGPT" and m["live"] == "Sign in to ChatGPT", rows["chatgpt"])
    check("speech models that are not here say so", [h["id"] for h in m["hears"] if h["fix"]] == ["tiny", "elevenlabs"], m["hears"])
    page.asked(dict(do="try", what="brain", id="at " + a, model="big-one")); got = w.last["tried"]["brain at " + a]
    check("trying: a real question, its answer and the time", got["said"] == "Hello from Anna." and got["ms"] >= 0 and A.got[-1][2]["model"] == "big-one" and A.got[-1][2]["messages"][-1]["content"] == choices.QUESTION, got)
    check("trying changes nothing", FILE.read_text("utf-8") == "" and parts.now()["brain"]["use"] == "claude", parts.now())
    page.asked(dict(do="use", what="brain", id="at " + a, model="big-one"))
    check("choosing: in force at once, and in the file", parts.now()["brain"]["model"] == "big-one" and parts.read()["thinker"]["model"] == "big-one" and w.last["brain"] == "at " + a, FILE.read_text("utf-8"))
    A.plan.update(status=500); before = FILE.read_text("utf-8"); B.plan.update(status=404); page.asked(dict(do="use", what="brain", id="at " + b, model="only-one"))
    check("one that does not answer is not taken", FILE.read_text("utf-8") == before and parts.now()["brain"]["model"] == "big-one" and "no model called" in w.last["tried"]["brain at " + b]["wrong"], w.last["tried"]); A.plan.pop("status"); B.plan.pop("status")
    page.asked(dict(do="use", what="thinker", id="at " + b, model="only-one"))
    check("another one for hard questions", (parts.read()["brain"]["model"], parts.read()["thinker"]["model"], w.last["thinker"]) == ("big-one", "only-one", "at " + b), FILE.read_text("utf-8"))
    page.asked(dict(do="use", what="thinker", id="at " + a, model="small-one")); row = next(r for r in w.last["brains"] if r["id"] == "at " + a)
    check("a small and a large model from the same server, each in its place", row["model"] == dict(brain="big-one", thinker="small-one") and parts.read()["brain"]["model"] == "big-one", row)
    page.asked(dict(do="use", what="thinker", id="same")); check("and back to the same as planning", parts.read()["thinker"]["model"] == "big-one" and w.last["thinker"] == "same", FILE.read_text("utf-8"))
    # keys
    n = len(C.got); page.asked(dict(do="use", what="brain", id="key OPENROUTER_API_KEY")); check("a key without a model asks for one, and sends nothing", "which model" in w.last["tried"]["brain key OPENROUTER_API_KEY"]["wrong"] and len(C.got) == n, w.last["tried"])
    R, r = serve("Bounce"); O, o = serve("Elsewhere", "x"); R.do_GET = lambda self: (R.got.append((self.path, dict(self.headers), None)), self.send_response(302), self.send_header("Location", o + "/models"), self.send_header("Content-Length", "0"), self.end_headers())
    choices.get(r + "/models", key="OPENROUTER_API_KEY")
    real, sent = choices.get, []
    choices.get = lambda url, body=None, *a, **k: sent.append((url, body)) or (dict(choices=[dict(message=dict(content="Ready"))]) if body else {})
    glimmer = dict(use="local", address="http://127.0.0.1:1/v1", model="muse-glimmer-1.5-30b"); got = [choices.fitted(m, *a).get("effort") for m, *a in ((glimmer,), (dict(glimmer, effort="high"),), (dict(glimmer, effort=""),), (glimmer, False), (dict(glimmer, model="gemma-12b"),))]
    choices.get = real; check("the settings page: little thinking for a model that was measured so, never over what he chose himself, and not for hard questions", got == ["low", "high", "", None, None] and len([1 for _, b in sent if b]) == 1, (got, sent))
    stopped_probe(glimmer)
    stopped_speech()
    check("a key goes to the address it is for, and does not follow a redirect elsewhere", [h.get("Authorization") for _, h, _ in R.got] == ["Bearer " + SECRET] and len(O.got) == 1 and "Authorization" not in O.got[0][1], (R.got, O.got))
    R.do_GET = lambda self: (self.send_response(302), self.send_header("Location", "http://192.0.2.1/v1/models"), self.send_header("Content-Length", "0"), self.end_headers()); start = time.time()
    try: choices.get(r + "/models"); said = "followed"
    except OSError as e: said = getattr(e, "code", repr(e))
    check("a server on this PC cannot send a question on to another one", said == 302 and choices.models(r) is None and time.time() - start < 1.5, (said, time.time() - start))
    T, t = serve("Typed"); T.do_GET = lambda self: self.give(200, dict(data=[dict(id="chat-a", type=choices.CHAT), dict(id="chat-a", type="anthropic/messages"), dict(id="pics", type="openai/image-generations"), dict(id="clips", type="internal/video-generations/submit"), dict(id="base-b", type="base"), dict(id="plain")]))
    check("a service that says what each model is for: only the chat models, each once", choices.models(t) == ["chat-a", "base-b", "plain"], choices.models(t))
    with socket.create_server(("127.0.0.1", 0)) as other:           # another program has that port, and speaks something else
        def speaks():
            while True:                         # the first one only looks whether anybody is there
                try: one = other.accept()[0]
                except OSError: return
                try: one.recv(9999); one.sendall(b"SSH-2.0-OpenSSH_9.5\r\n")
                except OSError: pass
                one.close()
        threading.Thread(target=speaks, daemon=True).start()
        try: said = choices.models(f"http://127.0.0.1:{other.getsockname()[1]}/v1")
        except Exception as e: said = repr(e)
    check("a program that is no web server at that port: nobody there, and no crash", said is None, said)
    page.asked(dict(do="models", what="brain", id="key OPENROUTER_API_KEY")); check("it can list the models behind a key", next(r for r in w.last["brains"] if r["id"].startswith("key"))["models"] == ["maker/model-x"], w.last["brains"])
    page.asked(dict(do="use", what="brain", id="key OPENROUTER_API_KEY", model="maker/model-x")); asked = [g for g in C.got if g[2]]
    check("with a key: one question, not two", len(asked) == 1 and asked[0][1]["Authorization"] == "Bearer " + SECRET and parts.read()["brain"]["key"] == "OPENROUTER_API_KEY", (len(asked), w.last["tried"]))
    G, g_ = serve("Gate", "gate/only"); there_, n = page.known, len(C.got)
    page.known = {**there_, "key OPENROUTER_API_KEY": dict(use="api", maker="openai", key="OPENROUTER_API_KEY", address=g_.replace("127.0.0.1", "localhost") + "/", model="gate/only")}
    page.lists.clear(); page.asked(dict(do="models", what="brain", id="key OPENROUTER_API_KEY"))
    check("an old gateway in choices.json never receives the current key", len(C.got) == n + 1 and not G.got)
    gate_, before_ = page.known["key OPENROUTER_API_KEY"], FILE.read_text("utf-8")
    write(choices.edited("", dict(brain=gate_))); n = len(C.got)
    page.asked(dict(do="models", what="brain", id=choices.source(gate_))); row_ = next(r for r in w.last["brains"] if r["id"].startswith("key"))
    check("a key with an address of its own is asked there and not at the usual service, and the page says so", len(C.got) == n and len(G.got) == 1 and row_["models"] == ["gate/only"] and "Goes to localhost" in row_["about"], (C.got[n:], G.got, row_)); page.known = there_; write(before_)
    kept_, there_, page.known = parts.FILE.read_text("utf-8"), page.known, {}; os.environ["OPENAI_API_KEY"] = SECRET; write('[brain]\nuse = "claude"\n[voice]\nuse = "local"\n'); w.out.clear(); page.show()
    check("a key that is not in use, with a voice on this PC: the page still opens", any(r["id"] == "key OPENAI_API_KEY" for r in w.last["brains"]), w.out); del os.environ["OPENAI_API_KEY"]; parts.FILE.write_text(kept_, "utf-8"); page.known = there_
    C.plan.update(status=401, why=f"Incorrect API key provided: {SECRET}"); page.asked(dict(do="try", what="brain", id="key OPENROUTER_API_KEY", model="maker/model-x")); check("a key that is refused: said plainly", "did not accept the key" in w.last["tried"]["brain key OPENROUTER_API_KEY"]["wrong"], w.last["tried"]); C.plan.pop("status")
    everything = json.dumps(w.out) + "".join(p.read_text("utf-8") for p in HOME.rglob("*") if p.is_file()); check("the key itself is on no page and in no file", SECRET not in everything and SECRET[8:20] not in everything)
    os.environ["PRIVATE_THING"] = "x"; page.asked(dict(do="try", what="brain", id="key PRIVATE_THING", model="m")); check("no other variable can be sent anywhere", "There is no such choice" in w.last["tried"]["brain key PRIVATE_THING"]["wrong"], w.last["tried"])
    # A speech key belongs to one address. The page cannot ask for the contents of a Windows variable.
    E, e = serve("Ears", "whisper"); V, v = serve("Voice", "tts"); os.environ["TEST_SPEECH_KEY"] = SECRET
    write(f'[ears]\nuse="server"\naddress="{e}"\nkey="TEST_SPEECH_KEY"\n'); page = choices.Choices(w); page.asked(dict(do="look"))
    check("speech models behind a key, with only its name on the page", len(E.got) == 2 and all(h.get("Authorization") == "Bearer " + SECRET for _, h, _ in E.got) and "TEST_SPEECH_KEY" in str(w.last["speech"]) and SECRET not in str(w.last))
    tried, real = [], choices.hearing; choices.hearing = lambda table, halt: tried.append(table) or dict(said="Hello")
    try:
        for at in (e, v): page.asked(dict(do="use", what="ears", id="at " + at, key="PRIVATE_THING"))
        check("another speech server gets neither the old key nor one named by the page", [t.get("key") for t in tried] == ["TEST_SPEECH_KEY", None] and "key" not in parts.read()["ears"] and SECRET not in FILE.read_text("utf-8"))
    finally:
        choices.hearing = real; os.environ.pop("TEST_SPEECH_KEY")
    # back, with everything as it was
    write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\neffort = "none"\nextra = {{ temperature = 0.7 }}\n'); page.asked(dict(do="use", what="brain", id="at " + b, model="only-one")); page.asked(dict(do="use", what="brain", id="at " + a, model="small-one"))
    check("going back brings his own settings back", (parts.read()["brain"]["effort"], parts.read()["brain"]["extra"]) == ("none", dict(temperature=.7)), FILE.read_text("utf-8"))
    D, d = serve("Dora", "far-one"); page.asked(dict(do="address", what="brain", id=d.removeprefix("http://").removesuffix("/v1"))); check("a server somewhere else, by its address", any(r["id"] == "at " + d for r in w.last["brains"]), w.last["brains"])
    page.asked(dict(do="address", what="brain", id="http://127.0.0.1:9")); check("and one that is not there", "Nothing answers" in w.last["last"]["wrong"], w.last["last"])
    page.asked(dict(do="address", what="brain", id="file:///C:/Windows/x")); check("and nonsense", "not an address" in w.last["last"]["wrong"], w.last["last"])
    # a key pasted into the wrong box
    pasted, before, n, names_ = "sk-proj-" + "Zq8" * 9, parts.FILE.read_text("utf-8"), [len(x.got) for x in (A, B, C, D)], []; at_ = len(w.out); reaches_ = choices.line.reaches; choices.line.reaches = lambda *a: names_.append(a) or False
    for m_ in (dict(do="use", what="brain", id="at " + a, model=pasted), dict(do="try", what="thinker", id="key OPENROUTER_API_KEY", model=f'"{pasted}"'), dict(do="use", what="ears", id="at " + a, model=pasted), dict(do="try", what="voice", id="at " + a, speaker=pasted),
               *(dict(do="address", what=x, id=y) for x in ("brain", "ears", "voice") for y in (pasted, "http://" + pasted, "https://api.openai.com/v1/" + pasted, "https://me:" + pasted + "@far/v1", "OPENAI_API_KEY=" + pasted))):
        page.asked(m_); check(f"a key in the box for {'an address' if m_['do'] == 'address' else 'a model or voice'}, {m_['what']}: refused, and the page clears that box", "looks like an API key" in w.last["last"]["wrong"] and w.last["slip"] == dict(what=m_["what"], id="" if m_["do"] == "address" else m_["id"]) and not w.last["doing"], w.last["last"])
    choices.line.reaches = reaches_; check("  it went nowhere: not to a server, not to a file, not back to the page", n == [len(x.got) for x in (A, B, C, D)] and not names_ and parts.FILE.read_text("utf-8") == before and "Zq8Zq8" not in json.dumps(w.out[at_:]) + repr(vars(page)) + "".join(p.read_text("utf-8") for p in HOME.rglob("*") if p.is_file()), names_)
    check("  names of models and addresses are no keys", not any(choices.keyed(x) for x in ("qwen4:35b-a3b-iq3xxs", "maker/model-x", "hf.co/unsloth/Qwen3-30B-A3B-GGUF:Q4_K_M", "claude-sonnet-5-6-20260101", "")) and not any(choices.keyed(x, True) for x in ("sk-nas:8080", "http://192.168.1.20:8080/v1", "https://gateway.ai.cloudflare.com/v1/0123456789abcdef0123456789abcdef/mine/openai", "other-pc")))
    page.found[a] = [*page.found[a], pasted]; check("  nor is what a server itself calls so", not page.slipped("use", dict(what="brain", id="at " + a, model=pasted))); page.found[a].remove(pasted)
    # add-ons, ears, voice
    page.asked(dict(do="use", what="addons", id="media", on=False)); check("an add-on off", parts.read()["addons"]["leave_out"] == ["media"], FILE.read_text("utf-8"))
    page.asked(dict(do="use", what="addons", id="media", on=True)); check("and on again", "media" in parts.addons(choices.ADDONS, parts.read()) and not parts.read()["addons"].get("leave_out"), FILE.read_text("utf-8"))
    write('[addons]\nuse = ["draw"]\n'); page.asked(dict(do="use", what="addons", id="draw", on=False)); check("the last one off is none, not all", parts.addons(choices.ADDONS, parts.read()) == ["privacy"], parts.read()["addons"])
    page.asked(dict(do="use", what="addons", id="nobody", on=True)); check("an add-on that is not there", "no add-on called" in w.last["last"]["wrong"], w.last["last"])
    check("the missing add-on points to its manifest instead of the model connection", "addon.toml" in w.last["last"]["wrong"] and "connection" not in w.last["last"]["wrong"], w.last["last"])
    write('[ears]\nuse = "off"\n'); page.asked(dict(do="use", what="voice", id="local", name="Zira")); check("the voice on this PC switches its ears on", (parts.read()["voice"], parts.read()["ears"]["use"]) == (dict(use="local", name="Zira"), "auto"), FILE.read_text("utf-8"))
    page.asked(dict(do="use", what="ears", id="off")); check("and they cannot be taken from it", "needs this PC's ears" in w.last["last"]["wrong"] and parts.read()["ears"]["use"] == "auto", w.last["last"])
    # a call goes on, a mistake in the file is said
    w.session = type("S", (), dict(state="live", host=type("H", (), dict(failed={}))))(); done = threading.Thread(target=page.asked, args=(dict(do="use", what="voice", id="none"),)); done.start(); time.sleep(.5)
    check("in a call the voice waits for its end", w.last["note"] == "Changes when this call ends" and parts.read()["voice"]["use"] == "local", w.last.get("note")); w.session = None; done.join(5); check("then it changes", parts.read()["voice"]["use"] == "none", FILE.read_text("utf-8"))
    write('[brain]\nmodle = "x"\n'); page.asked(dict(do="look")); check("a mistake in the file is on the page", "no setting called modle" in w.last["wrong"], w.last["wrong"])
    page.asked(dict(do="use", what="brain", id="at " + b, model="only-one")); check("and a click there repairs it, with the old one beside", w.last["wrong"] == "" and parts.now()["brain"]["model"] == "only-one" and "modle" in FILE.with_name("setup.before.toml").read_text("utf-8"), FILE.read_text("utf-8"))
    # what is chosen at a bad moment
    quick, accounts.state = accounts.state, lambda who: (time.sleep(1), "missing")[1]; typed = choices.Choices(w); seen = []
    for _ in range(2):
        looks = threading.Thread(target=typed.asked, args=(dict(do="look"),)); looks.start(); time.sleep(.2); typed.asked(dict(do="address", what="brain", id=c)); seen.append(w.last["last"]); looks.join(); typed.found["places"].pop(c, None) if "at " + c not in [r["id"] for r in w.last["brains"]] else seen.append("there")
        if _ == 0: typed.found["places"].pop(c, None); typed.found.pop(c, None)
    accounts.state = quick; check("an address typed while it is still looking stays on the page, the first time and later", seen == [{}, "there"] * 2, seen)
    write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n'); parts.now(); page.asked(dict(do="look")); FILE.write_text("[brain\n# his note\n", "utf-8"); page.asked(dict(do="look")); check("a mistake made while it runs is said as well", "cannot be read" in w.last["wrong"], w.last["wrong"])
    page.asked(dict(do="use", what="addons", id="media", on=False)); page.asked(dict(do="use", what="addons", id="draw", on=False)); check("and the next click does not turn the rest back to the cloud", (parts.now()["brain"]["use"], parts.read()["brain"]["model"], parts.now()["voice"]["use"]) == ("local", "small-one", "none"), FILE.read_text("utf-8"))
    check("two clicks later his own file is still there", "# his note" in FILE.with_name("setup.before.toml").read_text("utf-8"), FILE.with_name("setup.before.toml").read_text("utf-8"))
    for lost in ("empty", "missing"):
        write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n'); parts.now(); page.show()
        FILE.unlink() if lost == "missing" else FILE.write_bytes(b"")
        page.asked(dict(do="use", what="addons", id="media", on=False))
        check(f"setup.toml {lost} while it runs: the model and voice stay on this PC", parts.stays() and parts.read()["brain"]["model"] == "small-one" and parts.read()["addons"].get("leave_out") == ["media"], FILE.read_text("utf-8"))
    FILE.write_bytes('# für mich\n[voice]\nuse = "none"\n'.encode("cp1252")); parts.NOW = None; page.asked(dict(do="look")); page.asked(dict(do="use", what="ears", id="off"))
    check("a file saved in another writing than UTF-8: a click repairs that as well, and what he wrote is beside it", w.last["wrong"] == "" and parts.read()["ears"]["use"] == "off" and "für mich".encode("cp1252") in FILE.with_name("setup.before.toml").read_bytes(), (w.last["wrong"], w.last.get("last"))); page.asked(dict(do="use", what="ears", id="auto"))
    live = type("S", (), dict(state="live", host=type("H", (), dict(failed={}))))(); w.session = live; two = [threading.Thread(target=page.asked, args=(d,)) for d in (dict(do="use", what="ears", id="small"), dict(do="use", what="voice", id="none", name="Zira"))]
    for t in two: t.start(); time.sleep(.2)
    w.session = None; [t.join(5) for t in two]; check("ears and a voice chosen in the same call: both", (parts.read()["ears"]["use"], parts.read()["voice"].get("name")) == ("small", "Zira"), FILE.read_text("utf-8"))
    with page.starts:
        t = threading.Thread(target=page.asked, args=(dict(do="use", what="ears", id="off"),)); t.start(); time.sleep(.4); check("while it starts nothing is changed under it", parts.now()["ears"]["use"] == "small" and "has started" in w.last["doing"]["say"], w.last["doing"])
    t.join(5); check("and afterwards it is", parts.now()["ears"]["use"] == "off", parts.now()["ears"])
    B.plan.update(say=["a "] * 400, slow=.05); before = FILE.read_text("utf-8"); t = threading.Thread(target=page.asked, args=(dict(do="use", what="brain", id="at " + b, model="only-one"),)); t.start(); time.sleep(.8); page.asked(dict(do="stop")); t.join(8)
    check("stopped in the middle: nothing changed", not t.is_alive() and "Stopped" in w.last["last"]["wrong"] and FILE.read_text("utf-8") == before and parts.now()["brain"]["model"] == "small-one", w.last["last"])
    page.asked(dict(do="look")); check("an address he typed is still there after looking again", any(r["id"] == "at " + d for r in w.last["brains"]), w.last["brains"])
    class Mind:
        def __init__(self, name): self.name, self.shut = name, False
        def close(self): self.shut = True
    made, new = [], lambda: (made.append(Mind(parts.now()["brain"]["model"])), time.sleep(.4), made[-1])[-1]
    s = type("S", (), dict(terppilot=type("L", (), dict(busy=threading.Lock(), brain=Mind("old"), sent=0))(), host=type("H", (), dict(addons={}))(), goals=0, pondering=False, rests=lambda _: None, thinker=Mind("old"), searcher=None, searching=threading.Lock(), gone=False, log=lambda *_, **k: None, new_brain=lambda _: new(), new_thinker=lambda _: new(), search_brain=lambda _: new()))()
    for do, now in ((app.Session.refresh, lambda: s.terppilot.brain.name), (app.Session.renew, lambda: s.thinker.name), (app.Session.warm_search, lambda: s.searcher and s.searcher.name)):
        parts.NOW = parts.read(said=dict(brain=dict(use="claude"))); made.clear(); t = threading.Thread(target=do, args=(s,)); t.start(); until(lambda: made); parts.NOW = parts.read(said=dict(brain=dict(use="local", model="mine"))); until(lambda: made[0].shut and now() in ("mine", None)); time.sleep(.2); t.join()
        check(f"{do.__name__}: the model he left does not come back", now() in ("mine", None) and made[0].shut, (now(), [(m.name, m.shut) for m in made]))
    parts.NOW = None; choices.WAITS["local"] = 1; B.plan.update(say=["a "] * 400, slow=.05); start = time.time(); page.asked(dict(do="try", what="brain", id="at " + b, model="only-one"))
    check("one that hangs is given up, and nothing goes on", "too long" in w.last["last"]["wrong"] and time.time() - start < 8 and w.last["doing"] is None, (w.last["last"], time.time() - start))


CHECKS = [dict(name="Signed in to Claude", ok=False, needed=True, seen="", fix="Run start.cmd and click Sign in"), dict(name="Codex", ok=False, needed=True, seen="", fix="Run in the TerpPilot folder: .\\install.cmd -Keep. It offers to install it"),
          dict(name="Key in OPENAI_API_KEY", ok=False, needed=True, seen="", fix="Press the Windows key, type environment variables, open it"), dict(name="Programs may use the microphone", ok=False, needed=True, seen="", fix="Windows Settings, Privacy and security, Microphone: switch it on"),
          dict(name="Python packages", ok=False, needed=True, seen="cv2 (ImportError)", fix="Run in the TerpPilot folder: .\\install.cmd -Keep"), dict(name="Speech recognition on this PC", ok=False, needed=True, seen="it crashed", fix="Run in the TerpPilot folder: .\\install.cmd -Keep -Gpu off. Then the processor does the hearing"),
          dict(name="It has big-one", ok=False, needed=True, seen="", fix="It has: nothing. Run .\\install.cmd -Brain local, and choose one"), dict(name="Window", ok=False, needed=False, seen="mail somebody@example.com", fix="x"), dict(name="Windows", ok=True, needed=True, seen="build 26100", fix="")]


def helper(text):
    """Stands in for a program that the page starts, and answers with this at once."""
    return lambda *a, **k: subprocess.Popen([sys.executable, "-c", text], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")


def mend():
    """What was not brought by the installer, or is not right on this PC, and putting it right from the page."""
    held = {n: getattr(choices, n) for n in ("heard_by", "native", "subprocess")}; state, program, getter, looked_up = accounts.state, accounts.program, accounts.getter, parts.looked_up; accounts.getter = lambda who: None; parts.looked_up = lambda name="": ""; here = {}; opened, started = [], []; real = subprocess.Popen
    choices.SERVERS, choices.SPEECH = {}, []; accounts.state = lambda who: "missing"; choices.heard_by = lambda use: use in here; choices.native = types.SimpleNamespace(launch=opened.append)
    popen = types.SimpleNamespace(**{n: getattr(subprocess, n) for n in ("PIPE", "DEVNULL", "STDOUT")}, Popen=lambda a, **k: (started.append((a, k)), helper(popen.says)())[1]); popen.says = "pass"; choices.subprocess = popen
    write('[brain]\nuse = "chatgpt"\n[voice]\nuse = "none"\n'); w = Quiet(); page = choices.Choices(w); page.asked(dict(do="look")); m, rows = w.last, {r["id"]: r for r in w.last["brains"]}
    check("a plan whose program is missing is there, and says what is missing", rows["claude"]["fix"] == "Claude Code is not on this PC" and rows["chatgpt"]["fix"] == "Codex is not on this PC", rows)
    check("the keys he could have are named, and the one he has is not", "OPENAI_API_KEY" in m["keys"] and "OPENROUTER_API_KEY" not in m["keys"], m["keys"])
    # a program that he goes to get
    accounts.program = lambda who: who in here; t = threading.Thread(target=page.asked, args=(dict(do="open", id="claude"),), daemon=True); t.start(); until(lambda: opened); here["claude"] = accounts.state = lambda who: "out" if who == "claude" else "missing"; t.join(8)
    check("Get it opens the maker's page, and once it is there the row offers the sign-in by itself", opened == ["https://code.claude.com/docs/en/setup"] and next(r for r in w.last["brains"] if r["id"] == "claude")["fix"] == "Sign in to Claude", (opened, w.last["brains"]))
    n = len(opened), len(started); [page.asked(dict(do="open", id=x)) for x in ("https://example.com", "C:/x.exe", "", None)]; check("nothing else can be opened from there", (len(opened), len(started)) == n, (opened, started))
    # a key that he puts into Windows while it runs
    key = SECRET + "-new"; parts.looked_up = lambda name="": key if name == "OPENAI_API_KEY" else SECRET + "-other" if name == "OPENROUTER_API_KEY" else ""; page = choices.Choices(w); page.asked(dict(do="look", wide=True)); row = [r for r in w.last["brains"] if r["id"] == "key OPENAI_API_KEY"]
    check("a new key counts without a new start", row and row[0]["fix"] == "" and "OPENAI_API_KEY" not in w.last["keys"], w.last["keys"]); check("one that was set for this start alone is left as it is", os.environ["OPENROUTER_API_KEY"] == SECRET)
    parts.looked_up = lambda name="": key + "2" if name == "OPENAI_API_KEY" else ""; page.asked(dict(do="look", wide=True)); check("and one that he corrects there is taken as well", os.environ["OPENAI_API_KEY"] == key + "2"); check("no key is on the page or in a file", key not in json.dumps(w.out) + "".join(p.read_text("utf-8") for p in HOME.rglob("*") if p.is_file())); del os.environ["OPENAI_API_KEY"]
    parts.looked_up = lambda name="": key if name in ("ANTHROPIC_API_KEY", "ELEVENLABS_API_KEY") else ""; os.environ.pop("ELEVENLABS_API_KEY", None); page = choices.Choices(w); page.asked(dict(do="look")); page.asked(dict(do="look", wide=True)); check("a key set after the start is on every list, ears included, with no click at all", "ANTHROPIC_API_KEY" not in w.last["keys"] and any(r["id"] == "key ANTHROPIC_API_KEY" and not r["fix"] for r in w.last["brains"]) and next(h for h in w.last["hears"] if h["id"] == "elevenlabs")["fix"] == "", w.last["keys"])
    check("but looking does not hand Anthropic's to Claude Code, which would go on at its cost", "ANTHROPIC_API_KEY" not in os.environ); os.environ.pop("ELEVENLABS_API_KEY", None)
    vars_, parts.variables, late = parts.variables, lambda: opened.append("variables"), {}; parts.looked_up = lambda name="": late.get(name, ""); page = choices.Choices(w); opened.clear(); t = threading.Thread(target=page.asked, args=(dict(do="open", id="keys"),), daemon=True); t.start(); until(lambda: opened); time.sleep(2.5); waits = t.is_alive(); late["OPENAI_API_KEY"] = key; t.join(8)
    check("the window for variables: it waits until the key is there, then looks", opened == ["variables"] and waits and not t.is_alive() and "OPENAI_API_KEY" not in w.last["keys"], (opened, waits)); parts.variables = vars_; os.environ.pop("OPENAI_API_KEY", None); parts.looked_up = lambda name="": ""
    accounts.getter = lambda who: "winget" if who == "claude" else None; accounts.state = lambda who: "missing"; page.asked(dict(do="look")); check("where this PC can fetch the program itself, the page knows", w.last["gets"] == ["claude"], w.last["gets"]); got = [choices.remedy(dict(name=n, ok=False, needed=True, seen="", fix="")) for n in ("Claude Code", "Codex")]; check("  and so does the health check", got[0].get("who") == "claude" and got[1].get("open") == "chatgpt", got); accounts.getter = lambda who: None
    # the speech model
    size = next(h for h in w.last["hears"] if h["id"] == "auto"); check("a speech model that is not here says how big it is", size["fix"] == "Not on this PC" and size["size"] == "145 MB", size); before = FILE.read_text("utf-8"); popen.says = "print('MB 60', flush=True); import time; time.sleep(.3)"; here["auto"] = 1; started.clear(); page.asked(dict(do="get", what="voice", id="local"))
    check("fetched after a click: that model and no other, and it may go to the internet for once", len(started) == 1 and started[0][0][-1] == "base.en" and "HF_HUB_OFFLINE" not in started[0][1]["env"], started); check("it says how far it is", any((x.get("doing") or {}).get("say") == "Downloading, 60 MB of 145 MB" for x in w.out)); check("then it can be used, and nothing was switched", next(h for h in w.last["hears"] if h["id"] == "auto")["fix"] == "" and "Click it" in w.last["note"] and w.last["at"] == "voice" and FILE.read_text("utf-8") == before, w.last.get("note"))
    popen.says = "print('No space left on device'); raise SystemExit(1)"; page.asked(dict(do="get", what="ears", id="large")); check("a download that fails says why and what to do", "No space left on device" in w.last["last"]["wrong"] and "press it again" in w.last["last"]["wrong"] and w.last["doing"] is None, w.last["last"])
    popen.says = "import time; time.sleep(60)"; t = threading.Thread(target=page.asked, args=(dict(do="get", what="ears", id="large"),), daemon=True); at = time.time(); t.start(); until(lambda: w.last["doing"]); time.sleep(.3); page.asked(dict(do="stop")); t.join(10); check("Stop ends it", not t.is_alive() and time.time() - at < 8 and "Stopped" in w.last["last"]["wrong"], w.last["last"]); started.clear(); page.asked(dict(do="get", what="ears", id="../x")); page.asked(dict(do="get", what="ears", id="elevenlabs")); check("nothing else can be fetched", not started, started)
    # what it starts does not outlive it
    import workers; put_, box_, tie_, real_tied = [], workers.bundle, workers.win32job.AssignProcessToJobObject, choices.tied; choices.TIE.clear(); workers.bundle = lambda: "job"; workers.win32job.AssignProcessToJobObject = lambda *a: put_.append(a); choices.tied(types.SimpleNamespace(_handle=7)); workers.bundle, workers.win32job.AssignProcessToJobObject = box_, tie_; choices.TIE.clear()
    tied_ = []; choices.tied = lambda p: tied_.append(p) or p; popen.says = "print('{}')"; page.asked(dict(do="get", what="ears", id="large")); page.asked(dict(do="check")); choices.tied = real_tied; page.health = {}
    check("a download and a health check end with the program, however that ends", put_ == [("job", 7)] and len(tied_) == 2, (put_, len(tied_))); started.clear()
    # the health check
    start = "Open LM Studio, load your model, and switch the server on in its Developer tab"
    button = choices.remedy(dict(name="Model server at http://127.0.0.1:1234/v1", fix=start, ok=False, seen="nothing answers"))
    check("the server's own startup instructions survive the settings button", button.get("go") == "brain" and button.get("say", start) == start and "another" not in button["text"], button)
    hidden = choices.why(RuntimeError("Bearer synthetic-secret-value"))
    check("an unknown failure gives a check to run without repeating server text", "Settings" in hidden and "synthetic-secret-value" not in hidden, hidden)
    popen.says = f"import json; print(json.dumps(dict(ok=False, checks={CHECKS!r}))); raise SystemExit(1)"; page.asked(dict(do="check")); h = w.last["health"]; do = {c["name"]: c.get("do") for c in h.get("checks", [])}
    check("the health check is the one of the terminal, and only looks", started[-1][0][1:] == [str(parts.HERE / "doctor.py"), "--json"], started[-1][0]); check("while it looks the page says so", any(x.get("health") == dict(busy=True) for x in w.out))
    check("what he can put right has the button for it", (do["Signed in to Claude"]["who"], do["Codex"]["open"], do["Key in OPENAI_API_KEY"]["open"], do["Programs may use the microphone"]["open"], do["It has big-one"]["go"], do["Python packages"]["open"]) == ("claude", "chatgpt", "keys", "microphone", "brain", "folder"), do)
    check("  and where a double-click would not do it, or nothing is wrong, there is none", do["Speech recognition on this PC"] is None and do["Windows"] is None, do); check("the report has every line, and nothing private", all(c["name"] in h["report"] for c in CHECKS) and "Not right yet: 7" in h["report"] and "somebody@" not in h["report"], h["report"])
    accounts.state = lambda who: "in" if who == "claude" else "missing"; page.asked(dict(do="look")); h = w.last["health"]; mine_ = next(c for c in h["checks"] if c["name"] == "Signed in to Claude"); check("signed in after the check: that line is right, the others stay", mine_["ok"] and "do" not in mine_ and "PASS  Signed in to Claude" in h["report"] and not h["ok"] and sum(not c["ok"] for c in h["checks"]) == sum(not c["ok"] for c in CHECKS) - 1, h); accounts.state = lambda who: "missing"
    popen.says = "print('Traceback')"; page.asked(dict(do="check")); check("one that breaks off says so, and can be made again", "once more" in w.last["health"]["wrong"] and page.checking is None, w.last["health"])
    popen.says = "import time; time.sleep(60)"; t = threading.Thread(target=page.asked, args=(dict(do="check"),), daemon=True); at = time.time(); t.start(); until(lambda: page.checking); n = len(started); page.asked(dict(do="check")); check("pressed twice it is made once", len(started) == n); page.asked(dict(do="check stop")); t.join(8); check("and it can be stopped, which is no mistake", not t.is_alive() and time.time() - at < 8 and "once more" in w.last["health"].get("wrong", ""), w.last["health"]); page.health = {}; t = threading.Thread(target=page.asked, args=(dict(do="check"),), daemon=True); t.start(); until(lambda: page.checking); page.asked(dict(do="check stop")); t.join(8); check("  the page is as it was before", w.last["health"] == {}, w.last["health"])
    import doctor; real_names = {n for n in ("Signed in to ", "Cua Driver answers", "Windows Settings, Privacy and security, Microphone", "Windows Settings, Time and language, Speech", "Windows Settings, Network and internet, Proxy", "Model server at ", "It has ") if n not in Path(doctor.__file__).read_text("utf-8")}; check("the lines that get a button are still called that in doctor.py", not real_names, real_names)
    for n, v in held.items(): setattr(choices, n, v)
    accounts.state, accounts.program, accounts.getter, parts.looked_up = state, program, getter, looked_up


def window():
    """The real page in front of the real choices: only with `python lab/choices_test.py window`. Pictures of it go to the folder in TERPPILOT_PICTURES, if there is one."""
    from playwright.sync_api import sync_playwright
    choices.SERVERS, choices.SPEECH = {"http://127.0.0.1:9/v1": "Ollama"}, []; accounts.state = lambda who: dict(claude="out", chatgpt="missing")[who]; accounts.getter = lambda who: None; parts.looked_up = lambda name="": ""; choices.heard_by = lambda use: False; choices.card = lambda: None; speech.Engine = lambda: types.SimpleNamespace(names=["Microsoft Zira - English", "Microsoft Mark - English"]); write('[brain]\nuse = "claude"\n[voice]\nuse = "none"\n'); w = Quiet(); p = choices.Choices(w); sent, came, wrong = [], [0], []; pictures = os.environ.get("TERPPILOT_PICTURES")
    with sync_playwright() as play:
        own = os.environ.get("TERPPILOT_CHROME"); chrome = play.chromium.launch(headless=True, **(dict(executable_path=own) if own else dict(channel="chrome"))); g = chrome.new_page(viewport=dict(width=1000, height=900)); g.on("pageerror", lambda e: wrong.append(str(e))); g.expose_function("heard", lambda t: sent.append(json.loads(t)))
        g.goto((Path(__file__).resolve().parents[1] / "src/ui/panel.html").as_uri() + "?preview#settings"); g.evaluate("ws={readyState:1,send:t=>heard(t)};on({t:'key',name:'Ctrl+Alt+L',write:'Ctrl+Alt+K'});0"); k = lambda x: g.locator(f'[data-k="{x}"]')
        def pump():
            while came[0] < len(w.out): m = w.out[came[0]]; came[0] += 1; g.evaluate("m=>on(m)", m)
            g.wait_for_timeout(120)
        def picture(name, of=None): pictures and (of or g).screenshot(path=str(Path(pictures) / f"{name}.png"))
        last = lambda **f: any(all(m.get(a) == b for a, b in f.items()) for m in sent[-4:])
        p.asked(dict(do="look")); pump(); picture("settings"); find = k("find setting"); shown = lambda: g.locator(".page > .set:visible .t").all_inner_texts()
        # A temporarily busy shortcut stays selected as the saved choice.
        # Picking its active fallback must trigger a real change, even on restart.
        g.evaluate("""on({t:'settings',callkey:'P',typekey:'U',hold:'Ctrl+Alt+D',activehold:'Ctrl+Alt+G',
            keyissues:{callkey:'Ctrl + Alt + P is unavailable. Using Ctrl + Alt + L.',
                       typekey:'Ctrl + Alt + U is unavailable. Using Ctrl + Alt + K.',hold:'Using Ctrl + Alt + G.'}});0""")
        typing = k("typekey")
        check("the saved key and working fallback are distinct", typing.input_value() == "U" and
              typing.get_attribute("aria-describedby") == "issue-typekey" and "Using Ctrl + Alt + K" in g.locator("#issue-typekey").inner_text())
        check("a dictation fallback also says which key works", "Ctrl + Alt + G" in g.locator("#issue-hold").inner_text())
        picture("typing-key", typing.locator("xpath=.."))
        for role, saved in (("callkey", "P"), ("hold", "Ctrl+Alt+D"), ("typekey", "U")):
            retry = k("retry " + role)
            start = len(sent)
            retry.press("Enter")
            g.wait_for_timeout(80)
            check("retry exactly the saved " + role, retry.get_attribute("aria-describedby") == "issue-" + role and
                  [m for m in sent[start:] if m.get("t") == "set"] == [{"t": "set", role: saved}], sent[start:])
        g.evaluate("on({t:'settings',callkey:'P',typekey:'U',hold:'Ctrl+Alt+D',keyissues:{typekey:'Using Ctrl + Alt + K.'}});0")
        check("a busy key can be retried again without taking focus", g.evaluate("document.activeElement.dataset.k") == "retry typekey"
              and not k("retry callkey").count() and not k("retry hold").count())
        typing.select_option("K")
        g.wait_for_timeout(80)
        check("keep the working fallback", last(t="set", typekey="K"), sent[-4:])
        g.evaluate("on({t:'settings',typekey:'K',hold:'Ctrl+Alt+D',activehold:'Ctrl+Alt+D',keyissues:{}});0")
        check("the warning clears when the key sticks", k("typekey").input_value() == "K" and not g.locator(".key-issue").count())
        everything = len(shown()); find.press_sequentially("notif"); check("a search leaves what fits", 0 < len(shown()) < 4 and everything > 15, (everything, shown())); p.show(); pump(); check("what he typed, the cursor and the search stay when the page is drawn again", find.input_value() == "notif" and g.evaluate("document.activeElement.dataset.k") == "find setting" and len(shown()) < 4, shown()); picture("find")
        find.fill("spotify"); check("nothing found says so", not shown() and "No setting with" in g.locator(".page").inner_text()); find.fill("ollama"); check("what is behind Change is found as well", shown() and shown()[0] == "Planning", shown()); find.press("Escape"); check("Escape brings all back", len(shown()) == everything, len(shown()))
        k("open brain").click(); check("a missing program: Get it, and what is signed out: Sign in", "Codex is not on this PC" in g.locator(".picks").inner_text() and k("sign brain claude").count() == 1, g.locator(".picks").inner_text()); k("go chatgpt ChatGPT plan").click(); g.wait_for_timeout(50); check("  asks for that page", last(do="open", id="chatgpt"), sent[-3:]); accounts.getter = lambda who: "npm"; p.show(); pump(); k("go chatgpt ChatGPT plan").click(); g.wait_for_timeout(50); check("  where this PC can fetch it, the window of the sign-in, which asks", last(t="signin", who="chatgpt"), sent[-3:]); accounts.getter = lambda who: None; p.show(); pump(); k("go keys for an API key, brain").click(); g.wait_for_timeout(50); check("a key: the window for variables", last(do="open", id="keys") and "OPENAI_API_KEY" in g.locator(".picks").inner_text(), sent[-3:]); picture("brain")
        # A real sign-in notification asks for a regular scan and replaces
        # the stale Sign in button right in the open list.
        start = len(sent)
        accounts.state = lambda who: "in" if who == "claude" else "missing"
        g.evaluate("on({t:'signed in',who:'Claude'});0")
        g.wait_for_timeout(150)
        scans = [m for m in sent[start:] if m.get("t") == "choose" and m.get("do") == "look"]
        check("signed in on the open settings page asks once, without wide discovery",
              len(scans) == 1 and not scans[0].get("wide"), scans)
        for request in scans:
            p.asked(request)
        pump()
        check("Try replaces Sign in without closing the list", k("try brain claude").is_visible()
              and not k("sign brain claude").count(), g.locator(".picks").inner_text())
        k("open brain").click()
        g.evaluate("on({t:'skills',rows:[],more:0});0"); g.wait_for_timeout(150); find.fill("make a skill"); b_ = k("open skills"); there = b_.count(); b_.click(); g.wait_for_timeout(100); check("a part that was found by its first words stays when it opens, and keeps the keyboard", there == 1 and b_.is_visible() and g.evaluate("document.activeElement.dataset.k") == "open skills", (there, shown())); b_.click(); find.fill("")
        k("open voice").click(); check("no speech model: the voice on this PC can be fetched, with its size", k("get voice local").inner_text() == "Download, 145 MB", k("get voice local").count()); k("get voice local").scroll_into_view_if_needed(); k("get voice local").click(); g.wait_for_timeout(50); check("  and that is what it asks for", last(do="get", what="voice", id="local"), sent[-3:]); picture("voice")
        p.doing = dict(what="voice", id="local", say="Downloading, 60 MB of 145 MB"); p.show(); pump(); check("while it comes: how far, and Stop", k("get voice local").inner_text() == "Stop" and "60 MB of 145 MB" in g.locator(".picks").inner_text(), g.locator(".picks").inner_text()); picture("voice-loading"); p.doing = None; p.show(); pump(); k("open voice").click(); k("open ears").click(); picture("ears")
        check("ElevenLabs without a key has the window for it", k("go keys for ElevenLabs").count() == 1)
        check("the large speech model shows its download size", k("get ears large").inner_text() == "Download, 1.5 GB", k("get ears large").inner_text())
        k("open ears").click()
        k("open brain").click(); slip = "sk-proj-" + "Zq8" * 9; box = k("address brain"); box.fill(slip); box.press("Enter"); g.wait_for_timeout(50); p.asked(sent[-1]); pump(); check("a key in the box for an address: the box is empty, and it says where a key goes", box.input_value() == "" and "goes into a Windows variable" in g.locator(".picks").inner_text() and "API key" in g.locator("#told").inner_text() and "Zq8" not in g.content(), box.input_value()); k("open brain").click()
        k("check").scroll_into_view_if_needed(); k("check").click(); g.wait_for_timeout(50); check("the health check starts from the page", last(do="check"), sent[-3:]); picture("health-before"); p.health = dict(busy=True); p.show(); pump(); check("it can be stopped", k("check").inner_text() == "Stop")
        p.health = dict(ok=False, report=choices.report(False, CHECKS), checks=[dict(c, **({"do": d} if (d := choices.remedy(c)) else {})) for c in CHECKS]); p.show(); pump(); box = k("check").locator("xpath=.."); text = box.inner_text(); box.scroll_into_view_if_needed(); check("what is wrong first, advice after it, what is fine only when asked", "7 things need" in text and "1 more is only advice" in text and "build 26100" not in text and text.index("Python packages") < text.index("Window\n"), text); g.locator("#main").evaluate("e=>e.scrollTop=e.scrollHeight"); picture("health", box)
        check("beside a red dot stands what is wrong, not what should be so", all(x in text for x in ("Not signed in to Claude", "Codex is missing", "No key in OPENAI_API_KEY", "Programs may not use the microphone", "It crashed.")) and "\nSigned in" not in text, text)
        check("a screen reader hears how the check ended", g.locator("#told").inner_text().startswith("Health check: 7 things need"), g.locator("#told").inner_text())
        for x in ("nvda", "narrator", "jaws", "tremor", "hover", "accessibility"): find.fill(x); check(f"{x} finds a setting", 0 < len(shown()) < 5, shown())
        find.fill("tremor"); g.wait_for_timeout(800); check("a search says how much it found", g.locator("#told").inner_text() == "1 setting found", g.locator("#told").inner_text()); find.fill("spotify"); g.wait_for_timeout(800); check("  and that it found nothing", "No setting with" in g.locator("#told").inner_text()); find.fill("spotify "); g.evaluate("location.hash='settings/ears'"); g.wait_for_timeout(150); at_ = lambda: g.evaluate("document.activeElement.dataset.k"); check("opened from the bar at one part: a search is over, and the keyboard is there", at_() == "open ears" and k("open ears").get_attribute("aria-expanded") == "true" and k("open ears").is_visible(), at_()); k("open ears").click()
        g.evaluate("window.C_=C;C=null;location.hash='settings/brain'"); g.wait_for_timeout(100); early = at_(); g.evaluate("on(C_)"); check("  also when what is there comes later", early != "open brain" and at_() == "open brain", (early, at_())); k("open brain").click(); g.evaluate("C=null;location.hash='settings/brain'"); g.wait_for_timeout(100); find.press("a"); g.evaluate("on(C_)"); check("  but not when he has begun with something else", at_() == "find setting", at_()); find.fill(""); k("open brain").click()
        k("health Signed in to Claude").click(); g.wait_for_timeout(50); check("Sign in from there", last(t="signin", who="claude"), sent[-3:]); k("health copy").click(); g.wait_for_timeout(50); check("the report is copied from a text he can see", k("health text").input_value() == p.health["report"] and k("health copy").inner_text() == "Copied", k("health copy").inner_text()); picture("health-report", box); k("health It has big-one").click(); check("Choose another opens that part", k("open brain").get_attribute("aria-expanded") == "true" and g.evaluate("document.activeElement.dataset.k") == "open brain"); g.set_viewport_size(dict(width=720, height=800)); g.wait_for_timeout(100)
        out = g.evaluate("""()=>{const c=[...document.querySelectorAll('.page button,.page input,.page select,.page textarea')].filter(e=>e.offsetWidth),ks=c.map(e=>e.dataset.k).filter(Boolean);return {wide:document.documentElement.scrollWidth-innerWidth,out:c.filter(e=>{const r=e.getBoundingClientRect();return r.right>innerWidth+1||r.left<0}).map(e=>e.dataset.k||e.textContent),twice:ks.filter((x,i)=>ks.indexOf(x)!==i),mute:c.filter(e=>!(e.getAttribute('aria-label')||e.textContent.trim())).map(e=>e.outerHTML.slice(0,120))}}"""); check("on a small window nothing sticks out, and every control has a name and a key of its own", out["wide"] <= 0 and not (out["out"] or out["twice"] or out["mute"]), out); g.locator("#main").evaluate("e=>e.scrollTop=e.scrollHeight"); picture("small"); check("the page never made a mistake", not wrong, wrong); chrome.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["others"]: others(); sys.exit()
    if sys.argv[1:] == ["window"]: window(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
    trial_auth()
    fixed_model_rows()
    screenshot_choice(); repair_consent(); damaged_at_the_start(); vision_lookup(); claude_plan(); signed_in_while_looking(); denied(); key_routes(); told(); nearby(); mend(); rules(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
