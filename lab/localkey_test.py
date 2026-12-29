"""A first setup with a model server of his own that wants a key, or that cannot be used yet for another reason. The servers are pretend ones on this PC that lock the same
doors as the real ones: an older llama.cpp shows its models to everybody (one of December 2026 does not), Basalt says who it is, vLLM and LM Studio say nothing. No model, no window, nothing of his.

    python lab/localkey_test.py [part ...]      parts: setup sentences leaks elsewhere brains health page messages
"""
import builtins, http.server, io, json, os, sys, tempfile, threading, tomllib, types
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
HOME = Path(tempfile.mkdtemp()); os.environ.update(TERPPILOT_SETUP=str(HOME / "setup.toml"), TERPPILOT_LAB="localkey")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import configure, parts
KEY, WRONG = "not-a-real-key-0123456789abcdef", "another-made-up-key-9876543210"
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Pretend(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *_): pass
    def answer(self, status, out, kind="application/json"):
        body = out if isinstance(out, bytes) else json.dumps(out).encode()
        self.send_response(status); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self, sent=None):
        s, shown = self.server, self.headers.get("Authorization", "")
        s.got.append((self.path, shown, sent))
        if self.path not in s.open and s.key and shown != "Bearer " + s.key:
            return self.answer(401, dict(error=dict(code=401, message=f"Invalid API Key: {shown}", type="authentication_error")))
        if self.path == "/v1/chat/completions":
            word = dict(index=0, delta=dict(content="MANGO"), finish_reason="stop")
            return self.answer(200, b"data: " + json.dumps(dict(choices=[word])).encode() + b"\n\ndata: [DONE]\n\n", "text/event-stream")
        out = s.plan.get(self.path)
        self.answer(404 if out is None else 200, dict(error="not found") if out is None else out)
    def do_POST(self): self.do_GET(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))


def serve(kind, key="", room=32768, have=("tiny-1b",), port=0):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), Pretend)
    s.key, s.got, s.kind, s.at = key, [], kind, f"http://127.0.0.1:{s.server_port}/v1"
    rows = [dict(id=m, **({"max_model_len": room} if kind == "vLLM" else {"context_length": room} if kind == "Basalt" else {})) for m in have]
    s.plan = {"/v1/models": dict(data=rows), "/health": dict(status="ok", **(dict(service="basalt") if kind == "Basalt" else {}))}
    if kind in ("llama.cpp", "Basalt"): s.plan["/props"] = dict(default_generation_settings=dict(n_ctx=room))
    s.open = {"/health"} | ({"/v1/models"} if kind == "llama.cpp" else set())
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s


def port_of(kind): return "llama.cpp" if kind == "Basalt" else kind             # it has the port of llama.cpp


def main(*args, on=(), answer=(), had="", card=24, **variables):
    """The whole setup, with these variables set: (how it ended, all that was on the screen, what was asked, the file)."""
    parts.FILE.unlink(missing_ok=True); had and parts.FILE.write_text(had, "utf-8")
    said, asked, answer = io.StringIO(), [], list(answer)
    def ask(question=""):
        asked.append(question); said.write(question)
        if not answer: raise EOFError
        return answer.pop(0)
    def window(key, again=False):
        asked.append(f"(Windows' window for {key})")
        if answer: os.environ[key] = answer.pop(0)
        return key
    env = {k: v for k, v in os.environ.items() if not k.endswith("_KEY")} | variables
    getattr(configure, "KEYED", {}).clear()
    with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["configure.py", *args]), patch.object(builtins, "input", ask), redirect_stdout(said), \
            patch.multiple(configure, SERVERS=tuple((port_of(s.kind), s.server_port) for s in on), given=window, cards=lambda: [card] if card else [], others=lambda: [], program=lambda name: "",
                           look=lambda *a, **k: {}):
        try: end = configure.main()
        except (SystemExit, EOFError) as e: end = e
    file = parts.FILE.read_text("utf-8") if parts.FILE.is_file() else ""
    return types.SimpleNamespace(end=end, ok=end is None, said=said.getvalue(), asked=asked, file=file, brain=tomllib.loads(file).get("brain", {}))


def sentence(text, *words): return any(all(w in one for w in words) for one in text.splitlines())


def setup():
    """From nothing to a finished setup, for each kind of server."""
    for kind, name in ("llama.cpp", "LLAMA_API_KEY"), ("Basalt", "BASALT_API_KEY"), ("vLLM", "VLLM_API_KEY"):
        s = serve(kind, KEY)
        r = main("--brain", "local", "--voice", "none", on=[s], answer=[""], **{name: KEY})
        check(f"{kind} with a key, already in its usual variable: one question, Enter", r.ok and len(r.asked) == 1 and f"{kind} wants a key" in r.said and r.brain == dict(use="local", address=s.at, model="tiny-1b", context=32768, key=name), (r.end, r.asked, r.said))
        r = main("--brain", "local", "--voice", "none", on=[s], answer=["MY_BOX", KEY])
        check("  a variable that is not set yet: its name, then Windows' own window", r.ok and len(r.asked) == 2 and "window for MY_BOX" in r.asked[1] and r.brain.get("key") == "MY_BOX", (r.end, r.asked, r.said))
        for more in (), ("--address", s.at):
            r = main("--brain", "local", "--voice", "none", "--key", "MY_BOX", "--yes", *more, on=[s], MY_BOX=KEY)
            check(f"  -Yes with -Key{' and -Address' if more else ''}: no question", r.ok and not r.asked and r.brain.get("key") == "MY_BOX" and r.brain["address"] == s.at, (r.end, r.said))
        was = r.file
        r = main("--brain", "local", "--voice", "none", "--yes", on=[s], had=was, MY_BOX=KEY)
        check("  set up again without naming it: the variable stays", r.ok and r.brain.get("key") == "MY_BOX", (r.end, r.said))
        s.shutdown()
    s = serve("Basalt", KEY)
    r = main("--brain", "local", "--voice", "none", "--key", "MY_BOX", "--yes", "--address", "localhost", on=[s], MY_BOX=KEY)
    check("a PC by its name alone, and the server at one of the usual ports: it is shown the key there", r.ok and r.brain.get("key") == "MY_BOX" and r.brain["address"] == s.at.replace("127.0.0.1", "localhost"), (r.end, r.said))
    r = main("--servers", on=[s]); check("--servers says that one wants a key", "Basalt" in r.said and "it wants a key" in r.said, r.said); s.shutdown()
    s, keyed = serve("LM Studio", have=("other-1b",)), serve("Basalt", KEY)
    r = main("--brain", "local", "--voice", "none", "--key", "MY_BOX", "--yes", on=[s, keyed], MY_BOX=KEY)
    check("two servers and -Key: the one that wants it, and the other never sees it", r.ok and r.brain["address"] == keyed.at and not any(shown for _, shown, _ in s.got), (r.end, r.said, s.got))
    r = main("--brain", "local", "--voice", "none", "--yes", on=[s, keyed])
    check("  without -Key: the one that is open", r.ok and r.brain["address"] == s.at and "key" not in r.brain, (r.end, r.said))
    r = main("--brain", "local", "--voice", "none", "--key", "NOT_SET", "--yes", "--address", s.at, on=[s])
    check("a server that wants none: the name is left out, and said", r.ok and "key" not in r.brain and "wants no key" in r.said, (r.end, r.said)); s.shutdown(); keyed.shutdown()


def sentences():
    """What to do, in one sentence, for each thing that can be missing."""
    yes = "--brain", "local", "--voice", "none", "--yes"
    r = main(*yes); check("no server", not r.ok and sentence(r.said, "No program for models runs on this PC: start yours, or get Ollama with winget install Ollama.Ollama"), r.said)
    s = serve("llama.cpp", have=()); r = main(*yes, on=[s]); check("a server without a model", not r.ok and sentence(r.said, "llama.cpp answers", "but it has no model: start it again with one"), r.said); s.shutdown()
    for kind, name in ("llama.cpp", "LLAMA_API_KEY"), ("Basalt", "BASALT_API_KEY"), ("vLLM", "VLLM_API_KEY"):
        s = serve(kind, KEY); r = main(*yes, on=[s])
        check(f"{kind} wants a key: the whole line to run, and no word of a paid way", not r.ok and sentence(r.said, f"{kind} wants a key: put it into a Windows variable called {name}, then run install.cmd again with -Brain local -Address {s.at} -Key {name}") and "-Brain api" not in r.said, r.said)
        r = main(*yes, "--key", "MY_BOX", on=[s]); check("  the variable is not set", not r.ok and sentence(r.said, "MY_BOX is not set on this PC yet: put the key"), r.said)
        r = main(*yes, "--key", "MY_BOX", on=[s], MY_BOX=WRONG); check("  a wrong key", not r.ok and sentence(r.said, f"{kind} does not accept the key in MY_BOX: put the right one"), r.said)
        r = main("--brain", "local", "--voice", "none", "--key", "MY_BOX", on=[s], answer=["", KEY], MY_BOX=WRONG); check("  put right on the way: it goes on", r.ok and r.brain.get("key") == "MY_BOX", (r.end, r.asked, r.said))
        s.shutdown()
    for kind, how in ("llama.cpp", "--ctx-size 32768 --parallel 1"), ("Basalt", '"max-context" to 32768'), ("vLLM", "--max-model-len 32768"):
        s = serve(kind, KEY, 8192); r = main(*yes, "--key", "MY_BOX", on=[s], MY_BOX=KEY)
        check(f"{kind} with too little room: said before anything is asked of it, and how to change it", r.ok and sentence(r.said, f"{kind} gives tiny-1b only 8,192 tokens, and TerpPilot needs 32,768: ", how), r.said); s.shutdown()
    s = serve("llama.cpp", "", 4096); real = builtins.input
    r = main("--brain", "local", "--voice", "none", on=[s], answer=["", ""]); check("  asked once, and Enter goes on as it is", r.ok and len(r.asked) == 1, (r.end, r.asked)); s.shutdown()
    for gb, names in (32, ["qwen3.8:27b", "gemma4:12b", "muse-glimmer-1.5:30b"]), (24, ["qwen3.8:27b", "gemma4:12b"]):
        s = serve("Ollama", have=()); s.plan["/api/version"] = dict(version="0.41.0"); r = main("--brain", "local", "--voice", "none", on=[s], card=gb, answer=[""])
        check(f"an empty Ollama and a card of {gb} GB: {len(names)} measured models, and Enter downloads none", all(n in r.said for n in names) and "GB to download" in r.said and "Nothing was downloaded" in r.said and not any(p == "/api/pull" for p, *_ in s.got) and ("muse-glimmer" in r.said) == (gb == 32), (r.said, s.got)); s.shutdown()


def leaks():
    """The key is on no screen, in no file, and in no error."""
    for kind in "llama.cpp", "Basalt", "vLLM":
        s = serve(kind, KEY); seen = ""
        for value in KEY, WRONG, KEY + "\nX-Other: y", KEY + "\u00e9":
            r = main("--brain", "local", "--voice", "none", "--key", "MY_BOX", "--yes", on=[s], MY_BOX=value); seen += r.said + r.file + repr(r.end)
        check(f"{kind}: right, wrong or broken, no key is printed or kept", KEY not in seen and WRONG not in seen and "Traceback" not in seen and "MY_BOX" in seen, seen); s.shutdown()
    s = serve("Basalt", KEY); r = main("--brain", "local", "--voice", "none", "--yes", "--key", "sk-" + "a1b2c3" * 5, on=[s])
    check("the key itself behind -Key: refused, not repeated, not sent", not r.ok and "a1b2c3" not in r.said and "NAME of an environment variable" in r.said and not s.got, (r.said, s.got))
    r = main("--brain", "local", "--voice", "none", on=[s], answer=["sk-" + "a1b2c3" * 5, "MY_BOX"], MY_BOX=KEY)
    check("  typed where the name belongs: the same, and asked again", r.ok and "a1b2c3" not in r.said and "a1b2c3" not in r.file, (r.end, r.said)); s.shutdown()
    text = '[brain]\nuse = "local"\nmodel = "m"\nkey = "%s"\n'
    for value in "two words", "sk-" + "a1b2c3" * 5:
        try: parts.read(said=tomllib.loads(text % value)); why = ""
        except parts.Wrong as e: why = str(e)
        check("a key itself in setup.toml is refused without repeating it", "key itself" in why and value not in why, why)


def elsewhere():
    """A key for a server of his own goes to that one alone."""
    s = serve("Basalt", KEY); other = serve("llama.cpp")
    move = type("Move", (Pretend,), dict(do_GET=lambda self, sent=None: (self.send_response(302), self.send_header("Location", other.at + "/models"), self.send_header("Content-Length", "0"), self.end_headers())))
    away = http.server.ThreadingHTTPServer(("127.0.0.1", 0), move); threading.Thread(target=away.serve_forever, daemon=True).start()
    main("--brain", "local", "--voice", "none", "--yes", "--key", "MY_BOX", "--address", f"http://127.0.0.1:{away.server_port}/v1", MY_BOX=KEY)
    check("a server that sends it on: the key does not go along", other.got and not any(shown for _, shown, _ in other.got), other.got); away.shutdown()
    with patch.object(configure.DIRECT, "open", side_effect=AssertionError("asked")) as asked:
        for args in ("--key", "MY_BOX", "--address", "https://models.example.com/v1"), ("--key", "GROQ_API_KEY"):
            r = main("--brain", "local", "--voice", "none", "--yes", *args, on=[s], MY_BOX=KEY, GROQ_API_KEY=KEY)
            check(f"{' '.join(args)}: not a server of his own, or the key of a service: it stops, and nothing is asked", not r.ok and "-Brain api" in r.said and not asked.called and not r.file, r.said)
    text = f'[brain]\nuse = "local"\nmodel = "m"\naddress = "{s.at}"\nkey = "MY_BOX"\n\n[thinker]\nmodel = "big"\n'
    check("hard questions at the same server have its key", parts.read(said=tomllib.loads(text))["thinker"].get("key") == "MY_BOX")
    check("  at another one they do not", "key" not in parts.read(said=tomllib.loads(text + 'address = "http://tower:8080/v1"\n'))["thinker"]); s.shutdown(); other.shutdown()


def brains():
    """A model of his own is one of his own with a key as well."""
    import brain
    make = lambda at, use="local", **more: brain.made(parts.mind(dict(use=use, model="tiny-1b", address=at, **more), 0, parts.FILE), "You plan.", False)
    s = serve("llama.cpp", KEY)
    with patch.dict(os.environ, MY_BOX=KEY):
        plain, locked, paid = make(s.at), make(s.at, key="MY_BOX"), make("https://models.example.com/v1", "api", key="MY_BOX")
        traits = lambda b: (b.slow, b.careful, b.near, b.most, b.client.timeout.read, b.warmed, b.home)
        check("with a key it gets the same help, and the same five minutes", traits(plain) == traits(locked) == (True, True, True, 300, 300, s.at, True), (traits(plain), traits(locked)))
        check("  a service does not", traits(paid) == (False, False, False, 1200, 180, None, False), traits(paid))
        check("  and nor is its conversation cut like one at home", [brain.holds(parts.mind(dict(use=u, model="m", address=s.at, key="MY_BOX"), 0, parts.FILE))[1] for u in ("local", "api")] == [True, False])
        got = locked.ask("Which word?")
        check("a question reaches it with the key", got["final"] == "MANGO" and s.got[-1][1] == "Bearer " + KEY, s.got[-1:])
        with patch.dict(os.environ, MY_BOX=WRONG):
            try: make(s.at, key="MY_BOX").ask("x"); why = ""
            except brain.Down as e: why = str(e)
        check("  a wrong one: which variable to put right", "did not accept the key" in why and "MY_BOX" in why and WRONG not in why, why)
        try: make(s.at).ask("x"); why = ""
        except brain.Down as e: why = str(e)
        check("  none: how to name one", "-Brain local and -Key" in why, why)
        [b.close() for b in (plain, locked, paid)]
    s.shutdown()


def health():
    """doctor.py, for the same servers."""
    import doctor
    doctor.ARGS, doctor.SHORT = types.SimpleNamespace(patience=20), True
    def rows(m, **variables):
        doctor.rows.clear(); getattr(configure, "KEYED", {}).clear()
        with patch.dict(os.environ, variables), redirect_stdout(io.StringIO()): doctor.mind("brain", parts.mind(m, 0, parts.FILE), False)
        return {r["name"]: r for r in doctor.rows}, json.dumps(doctor.rows)
    for kind in "llama.cpp", "Basalt":
        s = serve(kind, KEY); m = dict(use="local", model="tiny-1b", address=s.at)
        r, text = rows(dict(m, key="MY_BOX"), MY_BOX=KEY); check(f"{kind}: the right key passes, up to a long question and its answer", all(x["ok"] for x in r.values()) and "Brain, tiny-1b" in r and KEY not in text, r)
        r, text = rows(dict(m, key="MY_BOX"), MY_BOX=WRONG); last = list(r.values())[-1]; check("  a wrong key: which variable", not last["ok"] and "MY_BOX" in last["fix"] and "accept" in last["fix"] and WRONG not in text and "Brain, tiny-1b" not in r, r)
        r, text = rows(dict(m, key="NOT_SET")); check("  a variable that is not set", not r["Key in NOT_SET"]["ok"] and len(r) == 1, r)
        r, text = rows(dict(m)); last = list(r.values())[-1]; check("  no key named: the line to run", not last["ok"] and "-Brain local" in last["fix"] and "-Key" in last["fix"], r); s.shutdown()
    r, text = rows(dict(use="local", model="m", address="http://127.0.0.1:9/v1")); check("nothing there: still said as before", [x["seen"] for x in r.values()] == ["nothing answers"], r)
    with patch.object(configure, "card", return_value=24): text = doctor.quicker(dict(use="local", model="other:70b", address="http://127.0.0.1:9/v1"))
    check("too slow: what to do, in one sentence", ". " not in text and "smaller model" in text and "Claude or ChatGPT plan" in text, text)


def page():
    """The settings page, where a server with a key looked as if it was off."""
    import choices
    s = serve("Basalt", KEY); llama = serve("llama.cpp", KEY)
    with patch.dict(os.environ, MY_BOX=KEY, BAD=WRONG):
        got = [choices.own_models(x.at, k) for x in (s, llama) for k in ("MY_BOX", "BAD", "")]
        check("with the right key its models, otherwise it is locked and not off", [(list(g), isinstance(g, configure.Locked)) for g in got] == [(["tiny-1b"], False), ([], True), ([], True), (["tiny-1b"], False), (["tiny-1b"], True), (["tiny-1b"], True)], got)
        check("  one that is off is off", choices.own_models("http://127.0.0.1:9/v1", "MY_BOX") is None)
        here = dict(use="local", model="tiny-1b", address=s.at, key="MY_BOX")
        one = types.SimpleNamespace(found=dict(places={s.at: "Basalt"}, claude="in", chatgpt="in"), known={}, lists={}, model=lambda *a: dict(brain="tiny-1b", thinker="tiny-1b"))
        def row(have, **m):
            one.found[s.at] = have
            with patch.object(choices, "providers", return_value={}): return next(r for r in choices.Choices.rows(one, parts.read(said=dict(brain=dict(here, **m)))) if r["id"] == "at " + s.at)
        far = "https://models.example.com/v1"; one.found = dict(places={far: ""}, claude="in", chatgpt="in", **{far: ["m"]})
        with patch.object(choices, "providers", return_value={}): about = next(r for r in choices.Choices.rows(one, parts.read(said=dict(brain=dict(use="local", model="m", address=far)))) if r["id"] == "at " + far)["about"]
        check("  one on the internet is not called his PC", "models.example.com, on the internet" in about and "yours" not in about, about)
        one.found = dict(places={s.at: "Basalt"}, claude="in", chatgpt="in")
        check("  its row says what is missing", [row(["tiny-1b"])["fix"], row(configure.Locked(), key="BAD")["fix"], row(configure.Locked(), key="NOT_SET")["fix"], row(None)["fix"]] == ["", "It does not accept the key in BAD", "No key in NOT_SET", "Not running"], row(configure.Locked(), key="BAD"))
        table = lambda known, id="at " + s.at: choices.Choices.table(types.SimpleNamespace(known=known, said=lambda: {}), "brain", id, "tiny-1b", dict(brain=dict(use="claude")))
        check("back from another brain: the server has its variable again", table({"at " + s.at: here}).get("key") == "MY_BOX", table({"at " + s.at: here}))
        check("  but never one that was for another address", "key" not in table({"at " + s.at: dict(here, address=llama.at)}))
    s.shutdown(); llama.shutdown()


def messages():
    """Free and at home is told by where it is, never by whether there is a key."""
    at = lambda address, **m: parts.read(said=dict(brain=dict(use="local", model="m", address=address, **m), voice=dict(use="none"), addons=dict(use=[])))
    for more in {}, dict(key="MY_BOX"):
        s = at("http://127.0.0.1:8080/v1", **more); check(f"on this PC, {'with' if more else 'without'} a key: nothing leaves it", parts.stays(s) and parts.told(s)["brain"] == "m, on your own PC" and "leaves this PC" in parts.leaves(s), (parts.told(s), parts.leaves(s)))
        s = at("http://tower:8080/v1", **more); check("  in his network", parts.told(s)["brain"] == "m, on your own network" and "another PC of yours, tower" in parts.leaves(s) and "Careful" not in parts.leaves(s), parts.leaves(s))
        s = at("https://models.example.com/v1", **more); check("  out on the internet: never called his own", not parts.stays(s) and "your own" not in parts.told(s)["brain"] and "models.example.com, which is on the internet" in parts.leaves(s) and "PC of yours" not in parts.leaves(s), (parts.told(s), parts.leaves(s)))
    s = at("http://models.example.com/v1", key="MY_BOX"); check("  there without encryption: that is said", "without encryption" in parts.leaves(s), parts.leaves(s))
    check("a list that is refused: at home the way with a key, elsewhere the one for services", "-Brain local" in configure.model_problem(401, home=True) and "-Brain api" in configure.model_problem(401))


if __name__ == "__main__":
    for part in [globals()[n] for n in sys.argv[1:] if n in globals()] or (setup, sentences, leaks, elsewhere, brains, health, page, messages):
        try: part()
        except Exception as e: check(f"{part.__name__} got to its end", False, f"{type(e).__name__}: {e}")
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(not all(good))
