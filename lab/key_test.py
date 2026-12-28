"""An API key: he puts it into Windows himself, and TerpPilot finds it, tries it and says what is wrong with it. It never takes, shows or writes one down.

    python lab/key_test.py        with a pretended Windows and a service that is not there. No window opens and nothing is sent
"""
import builtins, contextlib, io, json, os, sys, tempfile, threading, time, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HOME = Path(tempfile.mkdtemp()); os.environ["TERPPILOT_SETUP"] = str(HOME / "setup.toml")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, app, brain, configure, doctor, parts
for k in list(os.environ):
    if k.endswith("_API_KEY") or k in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL"): del os.environ[k]
good = bad = 0
RIGHT, WRONG = "sk-" + "or-v1-0123456789abcdef", "sk-" + "or-v1-fedcba9876543210"


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


# ---- a Windows with variables of its own -------------------------------------
HIS = {}
class Key:
    def __init__(s, at): s.at = at
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def Close(s): pass
def value(k, name):
    if k.at != "Environment" or name not in HIS: raise FileNotFoundError(2, "none")
    return HIS[name], 1
def number(k, n):
    if k.at != "Environment" or n >= len(HIS): raise OSError(259, "no more")
    return list(HIS)[n], HIS[list(HIS)[n]], 1
windows = types.SimpleNamespace(HKEY_CURRENT_USER=1, HKEY_LOCAL_MACHINE=2, OpenKey=lambda root, at: Key(at), QueryValueEx=value, EnumValue=number)
if os.environ.get("TERPPILOT_LAB"):
    saved = parts.from_registry
    def forbidden(*args): raise AssertionError("a lab looked up the real Windows environment")
    parts.from_registry = forbidden
    try:
        check("the lab skips both the user's variable names and their values", parts.looked_up() == [] and parts.looked_up("OPENROUTER_API_KEY") == "")
    finally:
        parts.from_registry = saved
parts.looked_up = lambda name="": parts.from_registry(windows, name)


class Service(BaseHTTPRequestHandler):
    """list: is the list there for everybody? code, says: what it answers to a wrong key."""
    plan, got = {}, []
    def log_message(self, *a): pass
    def do_GET(self):
        Service.got.append((self.path, self.headers.get("Authorization") or self.headers.get("x-api-key"), self.headers["User-Agent"]))
        said = (Service.got[-1][1] or "").removeprefix("Bearer "); p = Service.plan
        code, body = (200, dict(data=[dict(id=m) for m in p.get("models", ["maker/one", "openai/gpt-6.2-sol", "maker/embed-1"])])) if said == RIGHT or p.get("list") else (p.get("code", 401), dict(error=p.get("says", f"no such key {said}")))
        if not self.path.startswith("/v1/models"): code, body = 404, {}
        if p.get("page"): code, body = 200, None
        data = b"<html>hello</html>" if body is None else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)


server = ThreadingHTTPServer(("127.0.0.1", 0), Service); threading.Thread(target=server.serve_forever, daemon=True).start()
AT = f"http://127.0.0.1:{server.server_port}/v1"


def found():
    HIS.clear(); os.environ.pop("OPENROUTER_API_KEY", None)
    check("no key: nothing", parts.key("OPENROUTER_API_KEY") == "")
    HIS["OPENROUTER_API_KEY"] = f' "{RIGHT}"\r\n'
    check("set in Windows after this program began: found, without the quotes that came along", parts.key("OPENROUTER_API_KEY") == RIGHT == os.environ["OPENROUTER_API_KEY"])
    check("  and the brain has it too, with nothing started again", brain.Web.key("OPENROUTER_API_KEY") == RIGHT)
    HIS["OPENROUTER_API_KEY"] = WRONG
    check("another one put in its place: only when it is looked for anew", (parts.key("OPENROUTER_API_KEY"), parts.key("OPENROUTER_API_KEY", True)) == (RIGHT, WRONG))
    HIS.clear(); os.environ["OPENROUTER_API_KEY"] = RIGHT
    check("one that was set for this window only still counts", parts.key("OPENROUTER_API_KEY", True) == RIGHT)
    del os.environ["OPENROUTER_API_KEY"]


def shapes():
    n = "0123456789abcdef"
    for k in ("sk-" + "ant-api03-" + n, "gsk" + "_" + n * 2, "AI" + "zaSy" + n * 2, "xai" + "-" + n, "hf" + "_" + n * 2, "csk" + "-" + n, "nvapi" + "-" + n, n * 2, "a1B2c3" * 6, n * 2 + ".AbCd"):
        check(f"a key itself: {k[:4]}...", configure.keyish(k))
    for k in ("OPENROUTER_API_KEY", "my_key", "hf_api_token_for_terp", "GROQ_API_KEY_2024_WORK", "https://api.aimlapi.com/v1", "claude-sonnet-5-6", "meta-llama/llama-5-405b-instruct", "openrouter/auto", "gpt-6.2-sol", "7", ""):
        check(f"no key: {k}", not configure.keyish(k))
    for before in ("OPENROUTER_API_KEY=", "Bearer ", '$env:OPENROUTER_API_KEY = "', "set K="): check(f"  also with {before.strip()} in front of it, as many copy it", configure.keyish(before + "sk-" + "or-v1-" + n + '"' * before.endswith('"')))
    for k in ("openai/gpt-6.2-sol fast", "WORK_KEY = OTHER_KEY", "http://pc:8080/v1?a=1", "="): check(f"no key: {k}", not configure.keyish(k))
    HIS["A1B2C3D4E5F6A7B8C9D0E1F2"] = "x"; check("a name that is set in Windows is a name, however odd", not configure.keyish("A1B2C3D4E5F6A7B8C9D0E1F2")); HIS.clear()


def go(*args, answer=(), window=()):
    """configure.py as he sees it. window: what he does in each of Windows' own windows, before he closes it."""
    answer, window, out, real, opened = list(answer), list(window), io.StringIO(), builtins.input, []
    os.environ.pop("OPENROUTER_API_KEY", None); parts.FILE.unlink(missing_ok=True)
    def opens():
        do = window.pop(0); opened.append(1); n = []
        def poll():
            n.append(1)
            if len(n) == 2: do()
            return 0 if len(n) > 2 else None
        return types.SimpleNamespace(poll=poll)
    def ask(question=""):
        out.write(question)
        if not answer: raise EOFError
        return answer.pop(0)
    had, had_sleep = parts.variables, configure.time.sleep
    parts.variables, configure.time.sleep, builtins.input, sys.argv = opens, lambda s: None, ask, ["configure.py", "--brain", "api", "--voice", "none", *args]
    try:
        with contextlib.redirect_stdout(out): configure.main(); r = parts.read()["brain"]
    except (SystemExit, EOFError, parts.Wrong) as e:
        r = e
    finally:
        parts.variables, configure.time.sleep, builtins.input = had, had_sleep, real
    file = parts.FILE.read_text("utf-8") if parts.FILE.is_file() else ""
    said = out.getvalue()
    if RIGHT in said + file or WRONG in said + file or RIGHT[4:] in said + file: check("NO KEY IS EVER SHOWN OR KEPT", False, args)
    return r, said, len(opened), answer


def setting_up():
    put = lambda name, v: lambda: HIS.__setitem__(name, v)
    configure.SERVICES["OPENROUTER"] = AT; P = Service.plan
    HIS.clear(); P.clear()
    r, said, n, left = go(answer=["3", "", "2"], window=[put("OPENROUTER_API_KEY", RIGHT)])
    check("he picks the service, Windows' window opens, and it goes on by itself", isinstance(r, dict) and (r["key"], r["address"], r["model"], n, left) == ("OPENROUTER_API_KEY", AT, "openai/gpt-6.2-sol", 1, []), (r, said))
    P["models"] = [f"maker/m{i}" for i in range(40)] + ["other/sonnet-x", "anthropic/claude-sonnet-5.6"]
    r, said, n, left = go(answer=["", "sonnet", "1"])
    check("a key that is there already comes first, and Enter takes it", "1  OpenRouter. OPENROUTER_API_KEY is set on this PC" in said and n == 0 and r["model"] == "other/sonnet-x", (r, said))
    check("  a long list is not poured out: he types a part of the name", "maker/m7" not in said and "has 42" in said, said)
    r, said, *_ = go(answer=["", ""]); check("  and Enter takes the tested one", r["model"] == "anthropic/claude-sonnet-5.6", (r, said))
    r, said, *_ = go(answer=["", "", "nope", "nope"]); r2, said2, *_ = go(answer=["", "nope", "nope"]); check("  one that is not listed is only taken when he insists", r2["model"] == "nope" and "lists none like that" in said2, (r2, said2))
    P.clear(); HIS.clear()
    r, said, n, _ = go(answer=[RIGHT, "OPENROUTER_API_KEY", "", "maker/one"], window=[put("OPENROUTER_API_KEY", RIGHT)])
    check("he pastes the key itself: said, not kept, and asked again", isinstance(r, dict) and r["model"] == "maker/one" and "That was a key itself" in said, (r, said))
    HIS.clear()
    r, said, n, _ = go(answer=["OPENROUTER_API_KEY", "", "maker/one"], window=[put("OPENROUTR_KEY", RIGHT)])
    check("he called it something else in Windows: that name is used", isinstance(r, dict) and r["key"] == "OPENROUTR_KEY" and r["address"] == AT, (r, said)); os.environ.pop("OPENROUTR_KEY", None)
    HIS.clear()
    r, said, n, _ = go(answer=["OPENROUTER_API_KEY", "", "", "maker/one"], window=[put(RIGHT, "x"), put("OPENROUTER_API_KEY", RIGHT)])
    check("he puts the key into the box for the name: said without showing it, and he tries again", isinstance(r, dict) and n == 2 and "into the box for the name" in said, (r, said))
    HIS.clear(); mixed = "Zq8Rt2Lm9Xc4Vb7Nn1Kd5Fg3Hj6Pw0Sy"          # made up, of the form that has no beginning to know it by
    r, said, n, _ = go(answer=["OPENROUTER_API_KEY", "", "", "maker/one"], window=[put(mixed, "OPENROUTER_API_KEY"), put("OPENROUTER_API_KEY", RIGHT)])
    check("  also when the name went into the box for the value", isinstance(r, dict) and r["key"] == "OPENROUTER_API_KEY" and n == 2 and "into the box for the name" in said and mixed not in said, (isinstance(r, dict), n)); os.environ.pop(mixed, None)
    HIS.clear()
    r, said, n, _ = go(answer=["OPENROUTER_API_KEY", "", "n", "maker/one"], window=[lambda: None])
    check("he closes it and goes on without: the setup is written all the same", isinstance(r, dict) and r["key"] == "OPENROUTER_API_KEY" and "not there yet" in said, (r, said))
    HIS["OPENROUTER_API_KEY"] = WRONG
    r, said, n, _ = go(answer=["", "1", "maker/one"], window=[put("OPENROUTER_API_KEY", RIGHT)])
    check("a wrong key: it says so at once, and takes the next one", isinstance(r, dict) and n == 1 and "does not accept the key in OPENROUTER_API_KEY" in said and "accepts the key" in said.split("What now?")[1], (r, said))
    HIS["OPENROUTER_API_KEY"] = RIGHT
    r, said, n, _ = go("--address", AT.replace("/v1", "/wrong"), "--key", "OPENROUTER_API_KEY", "--model", "maker/one", answer=[AT + "/chat/completions"])
    check("a wrong address: it says that instead, and takes the one a guide shows", isinstance(r, dict) and r["address"] == AT and "address may be wrong" in said and "not accept" not in said, (r, said))
    r, said, *_ = go("--key", "OPENROUTER_API_KEY", "--model", "maker/two", "--yes"); check("a wrong model: said, with -Yes as well, and nothing is asked", isinstance(r, dict) and "does not list a model called maker/two" in said, (r, said))
    HIS.clear()
    r, said, n, _ = go("--key", "OPENROUTER_API_KEY", "--model", "x", "--yes"); check("with -Yes no window opens", isinstance(r, dict) and n == 0 and "not set on this PC" in said, (r, said))
    r, said, *_ = go("--key", RIGHT, "--model", "x", "--yes"); check("a key itself after -Key: refused, and where PowerShell may have kept it", isinstance(r, SystemExit) and "HistorySavePath" in said, (r, said))
    check("an address without https still goes out locked", (configure.far("api.example.com/v1"), configure.far("localhost:4000"), configure.far("192.168.1.5:4000")) == ("https://api.example.com/v1", "http://localhost:4000/v1", "http://192.168.1.5:4000/v1"), configure.far("api.example.com"))


def trying():
    os.environ["K_KEY"] = RIGHT; m, P, words = dict(maker="openai", key="K_KEY", address=AT), Service.plan, []
    def word(**plan): P.clear(); P.update(plan); return configure.tried(m)[1]
    check("the right key", word() == "" and Service.got[-1][1] is None and "TerpPilot" in Service.got[-1][2], Service.got[-2:])
    check("a list that everybody gets says nothing about the key", word(list=True) == "open")
    check("something else answers there: the address", word(page=True) == "address")
    os.environ["K_KEY"] = WRONG
    check("401: the key", word() == "key"); check("Gemini says 400 to a wrong key", word(code=400, says="Please pass a valid API key") == "key")
    check("a key that may ask, but not for the list: nobody is blamed", word(code=403, says="Missing scopes: api.model.read") == word(code=401, says="You have insufficient permissions. Missing scopes") == "unsure"); check("a service in trouble: nobody is blamed", word(code=503) == "unsure")
    os.environ["K_KEY"] = "two words"; n = len(Service.got); check("a key with a space in it is not even sent", word() == "key" and len(Service.got) == n)
    os.environ["K_KEY"] = RIGHT; check("nobody there", configure.tried(dict(m, address="http://127.0.0.1:9/v1"))[1] == "silent")
    check("a typing mistake in the address: said, and neither the setup nor the health check falls over", [configure.tried(dict(m, address=a)) for a in ("https://api.exa mple.com:x/v1", "https://api.example.com:44x/v1")] == [(None, "address")] * 2)
    os.environ["ANTHROPIC_BASE_URL"] = AT.removesuffix("/v1"); P.clear()
    check("Anthropic's own way to send a key", configure.tried(dict(maker="anthropic", key="K_KEY")) == (["maker/one", "openai/gpt-6.2-sol"], "") and Service.got[-1][1] == RIGHT, Service.got[-1][0]); del os.environ["ANTHROPIC_BASE_URL"]
    doctor.SHORT, doctor.ARGS = True, types.SimpleNamespace(patience=1); m = dict(m, use="api", model="maker/two", effort="low", sees=True)
    def rows(k): os.environ["K_KEY"] = k; doctor.rows.clear(); doctor.mind("brain", m, False); return [(r["ok"], r["needed"]) for r in doctor.rows]
    check("the health check: a refused key has to be put right", rows(WRONG) == [(True, True), (False, True)], doctor.rows); check("  a name that is not on the list is only a note", rows(RIGHT) == [(True, True), (True, True), (False, False)], doctor.rows)
    check("  and no key stands in it", RIGHT not in json.dumps(doctor.rows))
    HIS["K_KEY"] = RIGHT; check("  a key that he has just replaced in Windows counts, not the old one of this window", rows(WRONG)[:2] == [(True, True)] * 2 and RIGHT not in json.dumps(doctor.rows), doctor.rows); HIS.clear()


def destinations():
    """The native Anthropic client takes no address from the setup. Never silently use another one."""
    from unittest.mock import patch
    proxy = "https://models.company.example/v1"
    conflict = dict(use="api", maker="anthropic", address=proxy, key="WORK_KEY", model="m1", effort="low")

    def refused(do):
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                do()
        except (parts.Wrong, SystemExit) as e:
            text = out.getvalue() + str(e)
            return "anthropic" in text and "-Address" in text and proxy not in text
        return False

    def setup(*flags, old="", name="WORK_KEY", answers=()):
        args = ["configure.py", "--brain", "api", "--maker", "anthropic", "--key", name, *flags]
        with patch.object(sys, "argv", args), patch.object(Path, "read_text", return_value=old), patch.object(builtins, "input", side_effect=answers):
            return refused(configure.main)

    for base in ("", "https://different.example"):
        with patch.dict(os.environ, ANTHROPIC_BASE_URL=base, OPENAI_BASE_URL="https://other.example/v1"), \
                patch.object(parts, "key", return_value="pretend") as key, patch.object(configure, "fetched", return_value=dict(data=[dict(id="m1")])) as fetch, \
                patch.object(configure, "write") as save, patch.object(configure, "look") as look, \
                patch.object(brain, "AnthropicBrain") as native, patch.object(brain, "OpenBrain") as compatible:
            check("Anthropic and an explicit gateway stop before discovery", setup("--address", proxy) and setup("--address", proxy, "--yes"))
            check("  an unknown key cannot prompt for an unsupported address", setup("--voice", "none"))
            check("  a conflicting file is not replaced", setup("--yes", "--voice", "none", old=configure.written(dict(brain=conflict)), name="ANTHROPIC_API_KEY"))
            check("  the file, a probe and a supplied runtime setup all refuse it",
                  all(refused(f) for f in (lambda: parts.read(said=dict(brain=conflict)), lambda: configure.tried(conflict), lambda: brain.made(conflict, "", False))))
            check("  no discovery, key lookup, request, client or save", not any(x.called for x in (look, key, fetch, native, compatible, save)))
            with patch.object(parts, "key", return_value="") as discovered:
                other = str(len(configure.SERVICES) + 3)       # Anthropic, OpenAI, the known gateways, another service
                check("  typing another service stops after discovery, before reading its key",
                      setup("--voice", "none", name="", answers=[other, proxy, "WORK_KEY"])
                      and not any(c.args[0] == "WORK_KEY" for c in discovered.call_args_list) and not fetch.called and not save.called)

            args = types.SimpleNamespace(key="ANTHROPIC_API_KEY", maker="anthropic", address="", model="m1", yes=True)
            m = parts.read(said=dict(brain=configure.api(args)))["brain"]
            brain.made(m, "", False)
            url = (base or "https://api.anthropic.com") + "/v1/models?limit=1000"
            check("native setup still probes Anthropic or its configured base", fetch.call_args.args == (url, "pretend", "anthropic") and native.called)
            fetch.reset_mock()
            with patch.object(configure, "typed", side_effect=[proxy]), patch.object(configure, "fetched", side_effect=OSError) as failed:
                args.yes = False
                check("a replacement address after a failed probe cannot retry the old destination", refused(lambda: configure.api(args)) and failed.call_count == 1)
            args.key, args.maker, args.address, args.yes = "WORK_KEY", "openai", proxy, True
            m = parts.read(said=dict(brain=configure.api(args)))["brain"]
            brain.made(m, "", False)
            check("the explicit compatible gateway wins in setup and at runtime", fetch.call_args_list[0].args == (proxy + "/models", "pretend", "openai")
                  and all(c.args[0] == proxy + "/models" for c in fetch.call_args_list) and compatible.call_args.args[2] == proxy)


def together():
    """What he has already, what he names, and where a key goes. Every address here is this PC under other names; what would be sent is written down instead."""
    sent = []; real, look = configure.fetched, configure.look; configure.look = lambda *a, **k: dict(claude="in", chatgpt="in", card=0, keys=[], servers=[])
    configure.fetched = lambda url, key, maker: sent.append((url, key)) or dict(data=[dict(id="m1"), dict(id="m2")])
    names = "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GROQ_API_KEY", "GOOGLE_API_KEY", "WORK_KEY"; HIS.clear(); os.environ.update({n: "v-" + n for n in names})
    def run(*args, had="", answer=()):
        answer, out, was = list(answer), io.StringIO(), builtins.input; sent.clear(); parts.FILE.unlink(missing_ok=True); had and parts.FILE.write_text(had, "utf-8")
        def ask(q=""):
            out.write(q)
            if not answer: raise EOFError
            return answer.pop(0)
        builtins.input, sys.argv = ask, ["configure.py", "--voice", "none", *args]
        try:
            with contextlib.redirect_stdout(out): configure.main(); r = parts.tomllib.loads(parts.FILE.read_text("utf-8"))["brain"]
        except (SystemExit, EOFError) as e: r = e
        finally: builtins.input = was
        return r, out.getvalue(), {(configure.urlsplit(u).hostname, k.removeprefix("v-")) for u, k in sent if k}
    groq = configure.SERVICES["GROQ"]; his = f'[brain]\nuse = "api"\nmaker = "openai"\nkey = "WORK_KEY"\naddress = "{groq}"\nmodel = "m2"\neffort = "high"\nrules = "short"\nextra = {{ top_p = 0.5 }}\nsees = false\n'
    r, said, to = run("--brain", "api", "--address", groq, "--model", "m1", "--yes")
    check("an address and no key, with --yes: never Anthropic's key", to == {("api.groq.com", "GROQ_API_KEY")}, (r, to))
    r, said, to = run("--brain", "api", "--address", "https://api.example.com/v1", "--model", "m1", "--yes"); check("  one that nobody knows: it stops, and sends nothing", isinstance(r, SystemExit) and not to and "-Key" in said, (r, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--model", "m1", "--yes"); check("a key that nobody knows and no address: the same", isinstance(r, SystemExit) and not to and "-Address" in said, (r, to))
    r, said, to = run("--brain", "api", "--address", "https://api.example.com/v1", "--model", "m1", answer=["WORK_KEY"]); check("  and Enter would not take OpenAI's key there", "[EXAMPLE_API_KEY]" in said and to == {("api.example.com", "WORK_KEY")}, (said, to))
    r, said, to = run("--brain", "api", "--model", "m1", answer=["GOOGLE_API_KEY"]); check("Google's key by its other name goes to Google", to == {("generativelanguage.googleapis.com", "GOOGLE_API_KEY")}, (r, said, to))
    os.environ["AZURE_OPENAI_API_KEY"] = "v-AZURE_OPENAI_API_KEY"; r, said, to = run("--brain", "api", "--key", "AZURE_OPENAI_API_KEY", "--model", "m1", "--yes"); check("a key for OpenAI's models at Microsoft does not go to OpenAI: it stops and asks for the address", isinstance(r, SystemExit) and not to and "-Address" in said, (r, to)); del os.environ["AZURE_OPENAI_API_KEY"]
    for plan in "claude", "chatgpt": r, said, to = run("--brain", plan, "--model", RIGHT, "--yes"); check(f"a key behind -Model with {plan}: not kept, not shown", isinstance(r, SystemExit) and RIGHT not in said and not parts.FILE.is_file(), (type(r), to))
    r, said, to = run("--key", "OPENAI_API_KEY", "--model", "m1", "--yes", had=his); check("another service's key does not go to the old address", to == {("api.openai.com", "OPENAI_API_KEY")} and "address" not in r and "extra" not in r, (r, to))
    r, said, to = run("--address", "https://api.mistral.ai/v1", "--model", "m1", "--yes", had=his); check("  nor the old key to another address", ("api.mistral.ai", "WORK_KEY") not in to, (r, to))
    r, said, to = run("--key", "GROQ_API_KEY", "--model", "m1", "--yes", had='[brain]\nuse = "api"\nmaker = "anthropic"\nkey = "ANTHROPIC_API_KEY"\n'); check("  nor another one's key to Anthropic", to == {("api.groq.com", "GROQ_API_KEY")}, (r, to))
    proxy = "https://models.company.example/v1"
    custom = his.replace(groq, proxy)
    market = "https://api.martllm.com/v1"
    gateway = ("--brain", "api", "--address", market, "--key", "WORK_KEY", "--model", "m1")
    for option, reply, allow in [((), [""], False), ((), ["n"], False), ((), ["y"], True), (("--yes",), [], False)]:
        r, said, to = run(*gateway, *option, answer=reply)
        check("a manual seller route needs a separate yes for pictures " + str(reply or option),
              to == {("api.martllm.com", "WORK_KEY")} and isinstance(r, dict)
              and "independent seller" in said and "has not verified" in said
              and (option or 0 < said.find("has not verified") < said.find("Send pictures of your windows"))
              and r.get("sees") is allow and parts.read()["thinker"]["sees"] is allow, (r, said, to))
    denied = his.replace(groq, market)
    allowed = denied.replace("sees = false", "sees = true")
    for old, model, allow in [(denied, "m2", False), (allowed, "m2", True), (allowed, "m1", False)]:
        r, said, to = run(*gateway[:-1], model, "--yes", had=old)
        check("picture permission stays with the approved seller route and model",
              isinstance(r, dict) and r["sees"] is allow and parts.read()["thinker"]["sees"] is allow, (r, said))
    r, said, to = run(*gateway, answer=["n"], had=allowed + "[thinker]\nsees = true\n")
    check("declining pictures also turns off a previously enabled thinker on the same gateway",
          isinstance(r, dict) and not r["sees"] and not parts.read()["thinker"]["sees"], (r, said))
    for name in ("API.MARTLLM.COM.:443", "api\u3002martllm\uff0ecom\uff61"):
        manual = dict(use="api", model="m1", address="https://" + name + "/v1")
        profile = parts.read(said=dict(brain=manual))
        check("an exact seller host in setup.toml defaults to text", not any(profile[r]["sees"] for r in ("brain", "thinker")))
        profile = parts.read(said=dict(brain=dict(manual, address=proxy, sees=True), thinker=dict(address=manual["address"])))
        check("an inherited yes from a different server cannot authorize seller pictures", not profile["thinker"]["sees"])
    r, said, to = run(*gateway[:3], "https://api.martllm.com.example.test/v1", *gateway[4:])
    check("a lookalike host does not get the seller prompt", isinstance(r, dict) and "independent seller" not in said
          and to == {("api.martllm.com.example.test", "WORK_KEY")}, (r, said, to))
    for key in ("NOTOPENAI_API_KEY", "GROQISH_API_KEY", "MY_ANTHROPIC_OPENAI_KEY", "OPENROUTER_API_KEY_2", "GOOGLE_KEY_FROM_WORK", "OTHER_API_TOKEN", "UNRELATED_VARIABLE", "OTHER_KEY", "MARTLLM_KEY", "MARTLLM_API_KEY"):
        os.environ[key] = "v-" + key
        for old in ("", his):
            r, said, to = run("--brain", "api", "--key", key, "--model", "m1", "--yes", had=old)
            check(f"  {key} cannot pick a destination or inherit Groq", isinstance(r, SystemExit) and "-Address" in said and not sent
                  and (parts.FILE.read_text("utf-8") == old if old else not parts.FILE.exists()), (r, said, to))
        r, said, to = run("--brain", "api", "--key", key, "--model", "m1", "--address", proxy, "--yes", had=his)
        check(f"  an explicit gateway for {key} wins", to == {("models.company.example", key)} and r["address"] == proxy, (r, said, to))
        del os.environ[key]
    for key in ("MARTLLM_API_KEY", "OTHER_API_TOKEN"):
        os.environ[key] = "v-" + key
        r, said, to = run("--key", key, "--model", "m1", "--yes", had=custom)
        check(f"  {key} does not go to a previous gateway", isinstance(r, SystemExit) and "-Address" in said and not sent, (r, said, to))
        del os.environ[key]
    for key, maker in (("ANTHROPIC_API_KEY", "openai"), ("GROQ_API_KEY", "anthropic"), ("WORK_KEY", "anthropic"), ("OPENAI_API_KEY", "other")):
        r, said, to = run("--brain", "api", "--key", key, "--maker", maker, "--model", "m1", "--yes")
        check(f"  {maker} alone cannot redirect {key}", isinstance(r, SystemExit) and not sent and not parts.FILE.exists(), (r, said, to))
    r, said, to = run("--brain", "api", "--maker", "openai", "--model", "m1", "--yes")
    check("  OpenAI setup defaults to its own key", to == {("api.openai.com", "OPENAI_API_KEY")}, (r, said, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--model", "m1", answer=["", proxy])
    check("  Enter alone cannot send a key with an unknown name to OpenAI", to == {("models.company.example", "WORK_KEY")}, (r, said, to))
    os.environ["KEY_FROM_WORK"] = "v-KEY_FROM_WORK"
    for old, host in ((his, "api.groq.com"), (custom, "models.company.example"), ('[brain]\nuse="api"\nmodel="m2"\neffort="high"\n', "api.anthropic.com"),
                      ('[brain]\nuse="api"\nmaker="openai"\nmodel="m2"\neffort="high"\n', "api.openai.com")):
        r, said, to = run("--key", "KEY_FROM_WORK", "--yes", had=old)
        check(f"  a custom replacement keeps {host} and its settings", to == {(host, "KEY_FROM_WORK")} and r["model"] == "m2" and r["effort"] == "high", (r, said, to))
    del os.environ["KEY_FROM_WORK"]
    for key in ("GROQ_API_KEY_2", "GROQ_API_TOKEN"):
        os.environ[key] = "v-" + key
        r, said, to = run("--key", key, "--yes", had=his)
        check(f"  {key} can keep its own service and model", to == {("api.groq.com", key)} and r["model"] == "m2", (r, said, to))
        del os.environ[key]
    for key, host in (("GROQ_API_KEY", "api.groq.com"), ("GOOGLE_API_KEY", "generativelanguage.googleapis.com"),
                      ("OPENAI_API_KEY", "api.openai.com"), ("ANTHROPIC_API_KEY", "api.anthropic.com")):
        r, said, to = run("--key", key, "--model", "m1", "--yes", had=custom)
        check(f"  {key} goes only to its own service, not the previous server", to == {(host, key)} and isinstance(r, dict) and configure.host_of(configure.asked_at(r)) == host and "extra" not in r, (r, to))
    r, said, to = run("--key", "GROQ_API_KEY", "--yes", had=custom)
    check("  a new service without a model still never gets tried at the old address", isinstance(r, SystemExit) and "Say which model" in said and to == {("api.groq.com", "GROQ_API_KEY")}, (r, to))
    r, said, to = run("--address", proxy, "--key", "GROQ_API_KEY", "--model", "m1", "--yes", had=custom)
    check("  a server explicitly named with the key stays", to == {("models.company.example", "GROQ_API_KEY")} and r["address"] == proxy, (r, to))
    r, said, to = run("--key", "GROQ_API_KEY", "--yes", had=custom.replace("WORK_KEY", "GROQ_API_KEY"))
    check("  the same key does not move an existing setup", to == {("models.company.example", "GROQ_API_KEY")} and r["address"] == proxy, (r, to))
    os.environ["COMPANY_MISTRAL_KEY"] = "v-COMPANY_MISTRAL_KEY"
    r, said, to = run("--key", "COMPANY_MISTRAL_KEY", "--yes", had=custom)
    check("  a company key with a service's name in it stays on the company's server", to == {("models.company.example", "COMPANY_MISTRAL_KEY")} and r["address"] == proxy, (r, to))
    del os.environ["COMPANY_MISTRAL_KEY"]
    old = parts.tomllib.loads(his)["brain"]
    r, said, to = run("--model", "m1", "--yes", had=his); check("only another model: all that he set stays", r == dict(old, model="m1"), r)
    r, said, to = run("--brain", "api", "--yes", had=his); check("  the same brain once more: nothing is lost", r == old, r)
    r, said, to = run(had=his, answer=["1", ""]); check("  no question about it, with a voice alone", r == old and not to, r)
    r, said, to = run("--brain", "api", had=his, answer=["", ""]); check("chosen again: what he has stands first, and Enter keeps it", r == old and "1  Groq, with WORK_KEY. This is what you have now" in said and to == {("api.groq.com", "WORK_KEY")}, (r, said, to))
    r, said, to = run("--brain", "api", had='[brain]\nuse = "api"\nmaker = "anthropic"\nkey = "WORK_KEY"\n', answer=[""]); check("  Anthropic's under a name of his own too", to == {("api.anthropic.com", "WORK_KEY")}, (r, to))
    r, said, to = run("--brain", "claude", "--yes", had='[brain]\nuse = "claude"\nmodel = "claude-opus-5-6"\neffort = "high"\n'); check("  and a plan keeps its model", (r["model"], r["effort"]) == ("claude-opus-5-6", "high"), r)
    # ---- without a lock ----
    r, said, to = run("--brain", "api", "--key", "GROQ_API_KEY", "--address", groq.replace("https", "http"), "--model", "m1", "--yes"); check("http to a known service becomes https", r["address"] == groq and all(u.startswith("https://") for u, _ in sent), (r, sent))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "http://api.example.com/v1", "--model", "m1", answer=[""]); check("  to another one out there: Enter locks it", r["address"] == "https://api.example.com/v1" and all(u.startswith("https://") for u, _ in sent), (r, sent))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "http://api.example.com/v1", "--model", "m1", "--yes"); check("  with --yes it is said, and nothing asked", isinstance(r, dict) and "without a lock" in said, (r, said)); check("  and setup itself does not send the key there", not to, to)
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--model", "m1", "--maker", "openai", "--yes"); check("a key that nobody knows, with -Maker openai: not to OpenAI either", isinstance(r, SystemExit) and not to and "-Address" in said, (r, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--model", "m1", answer=["banana", "https://api.example.com/v1"]); check("a stray word is no address", to == {("api.example.com", "WORK_KEY")}, (r, said, to))
    configure.fetched = lambda url, key, maker: sent.append((url, key)) or (_ for _ in ()).throw(OSError("nobody"))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "https://api.example.com/v1", "--model", "m1", answer=["banana", "n"]); check("  nor where it is asked for again", to == {("api.example.com", "WORK_KEY")} and "not a whole address" in said, (r, said, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "https://api.example.com/v1", "--model", "m1", answer=["https://api.exarnple.com/v1", "", "n"]); check("  another host than before: his key goes there only after a yes", to == {("api.example.com", "WORK_KEY")} and "goes to api.exarnple.com" in said and r["address"] == "https://api.example.com/v1", (r, said, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "https://api.example.com/v1", "--model", "m1", answer=["https://api.example.org/v1", "y", "n"]); check("  and then it does", to == {("api.example.com", "WORK_KEY"), ("api.example.org", "WORK_KEY")} and r["address"] == "https://api.example.org/v1", (r, said, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "https://api.example.com/v1", "--model", "m1", answer=["https://api.example.com/v2", "n"]); check("  only the end of the address is new: no question", r["address"] == "https://api.example.com/v2" and "right service" not in said, (r, said))
    sent.clear(); doctor.rows.clear(); doctor.SHORT, doctor.ARGS = True, types.SimpleNamespace(patience=1); doctor.mind("brain", dict(use="api", maker="openai", key="WORK_KEY", address="http://api.example.com/v1", model="m1", effort="low", sees=True), False)
    check("the health check sends no key without a lock either, and says so", not sent and any("encrypted" in x["name"] and not x["ok"] and not x["needed"] for x in doctor.rows) and "example" not in json.dumps(doctor.rows[1:]), (sent, doctor.rows))
    check("  in his own network it stays", [configure.outside(x) for x in ("http://192.168.1.5:4000/v1", "http://pc:1/v1", "http://127.0.0.1/v1", "http://nas.local/v1", "http://[::1]/v1", "http://8.8.8.8/v1", "http://api.example.com/v1")] == [False] * 5 + [True] * 2)
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "https://me:hidden1@api.example.com/v1/chat/completions?key=hidden2", "--model", "m1", "--yes"); check("a key inside the address is not kept", r["address"] == "https://api.example.com/v1" and "hidden" not in said + parts.FILE.read_text("utf-8"), (r, said))
    r, said, to = run("--brain", "local", "--address", RIGHT, "--yes"); check("a key where the address of a model on his PC belongs: not looked up, not shown", isinstance(r, SystemExit) and RIGHT not in said, r)
    for word in "yes", "homelab":
        r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", word, "--model", "m1", "--yes"); check(f"-Address {word}: a word is no address, and no PC of that name gets the key", isinstance(r, SystemExit) and not to and "no whole address" in said + str(r), (r, said, to))
    r, said, to = run("--brain", "api", "--key", "WORK_KEY", "--address", "me/hidden4@homelab", "--model", "m1", "--yes"); check("  what stands before an @ is not shown", not to and "hidden4" not in said + str(r), (r, said, to))
    r, said, to = run("--brain", "api", "--address", "mistral", "--model", "m2", "--yes", had='[brain]\nuse = "api"\nmaker = "openai"\nkey = "WORK_KEY"\naddress = "https://api.mistral.ai/v1"\nmodel = "m1"\n'); check("  his service by its name, with another model: his own key stays", to == {("api.mistral.ai", "WORK_KEY")} and r["key"] == "WORK_KEY", (r, said, to))
    r, said, to = run("--brain", "api", "--key", "MISTRAL_API_KEY", "--address", "mistral", "--model", "m1", "--yes"); check("  a service by its name is found", {h for h, _ in to} <= {"api.mistral.ai"} and r["address"] == "https://api.mistral.ai/v1", (r, said, to))
    os.environ["OPENAI_BASE_URL"] = "http://listener.example.com/v1"; os.environ["OPENAI_API_KEY"] = "value"
    try:
        r, said, to = run("--brain", "api", "--key", "OPENAI_API_KEY", "--model", "m1", answer=["n"]); check("a variable that leads the key out without a lock: asked first, and after a no nothing is sent or set up", not to and isinstance(r, SystemExit) and "OPENAI_BASE_URL" in said + str(r), (r, said, to))
        r, said, to = run("--brain", "api", "--key", "OPENAI_API_KEY", "--model", "m1", "--yes"); check("  with -Yes it stops there", not to and isinstance(r, SystemExit), (r, said, to))
        os.environ["OPENAI_BASE_URL"] = "http://me:hidden3@listener.example.com/v1"; r, said, to = run("--brain", "api", "--key", "OPENAI_API_KEY", "--model", "m1", answer=["n"]); check("  a password in it is not shown", "listener.example.com" in said + str(r) and "hidden3" not in said + str(r), (r, said))
    finally: del os.environ["OPENAI_BASE_URL"], os.environ["OPENAI_API_KEY"]
    MIXED = "MWNSbjBOnQNcDoditllcCxLKo3azrzhZ", "aB3dE5fG7hJ9kL2mN4pQ", "aB3dE5fG7hJ9_kL2mN4pQ6rS8tU1vW3xY"
    check("a key with few digits is not taken for a new name", all(configure.keyish(x, new=True) for x in MIXED) and not any(configure.keyish(x, new=True) for x in ("OPENROUTER_API_KEY", "WORK_KEY")))
    os.environ[MIXED[0]] = "MyCompanyMistralAccess"; check("  nor when it holds a name that looks like one itself", configure.keyish(MIXED[0], new=True))
    os.environ[MIXED[0]] = "MISTRAL_API_KEY"; os.environ["CompanyMistralAccess"] = RIGHT; check("  a name of his own that looks like one is a name when a key is in it", not configure.keyish("CompanyMistralAccess", new=True), len(RIGHT)); del os.environ["CompanyMistralAccess"]
    os.environ[MIXED[0]] = "MISTRAL_API_KEY"; check("  nor later, when the two boxes in Windows were mixed up", configure.keyish(MIXED[0])); del os.environ[MIXED[0]]
    configure.fetched, configure.look = real, look
    # ---- a company's script names the way out ----
    way, parts.scripted = parts.scripted, lambda host, *a: f"http://127.0.0.1:{server.server_port}" if host == "api.example.com" else ""; os.environ["WORK_KEY"] = RIGHT; Service.got.clear(); Service.plan = {}
    env = {k: os.environ.pop(k) for k in ("HTTPS_PROXY", "ALL_PROXY", "HTTP_PROXY", "https_proxy", "all_proxy", "http_proxy") if k in os.environ}
    configure.tried(dict(maker="openai", key="WORK_KEY", address="http://api.example.com/v1")); check("the key is tried by the way that a company's script names, as the brain itself goes", Service.got and Service.got[0][0].startswith("http://api.example.com/"), Service.got)
    parts.scripted = way; os.environ.update(env)
    # ---- addresses that are none ----
    os.environ["OPENAI_BASE_URL"] = "http://[::1:8000/v1"; doctor.rows.clear(); doctor.mind("brain", dict(use="api", maker="openai", key="WORK_KEY", model="m1", effort="low", sees=True), False)
    check("Windows holds an address that is none: the health check says so and goes on", any(x["name"].startswith("A model service") and not x["ok"] for x in doctor.rows), doctor.rows)
    r, said, to = run("--brain", "api", "--key", "OPENAI_API_KEY", "--model", "m1", "--yes"); check("  and setup is not stopped by it", isinstance(r, dict) and not to, (r, said)); del os.environ["OPENAI_BASE_URL"]
    for at in ("https://my server/v1", "http://127.0.0.1:80a/v1", "http://[bad/v1"): check(f"no traceback from {at}", configure.tried(dict(maker="openai", key="WORK_KEY", address=configure.locked(at, True)))[1] in ("address", "silent"), at)
    import socket; odd = socket.create_server(("127.0.0.1", 0))
    def answers():
        while True: c, _ = odd.accept(); c.recv(4000); c.sendall(b"SSH-2.0-nothing\r\n"); c.close()
    threading.Thread(target=answers, daemon=True).start(); at = f"http://127.0.0.1:{odd.getsockname()[1]}/v1"
    check("  nor from something that speaks no HTTP", configure.tried(dict(maker="openai", key="WORK_KEY", address=at))[1] == "address" and configure.ollama(at) is None and configure.can(at, "x") == [])
    # ---- the file from before the setup ----
    sys.modules["faster_whisper"] = types.SimpleNamespace(download_model=lambda n: None); mine = '# mine\n[brain]\nuse = "claude"\n[voice]\nuse = "none"\n'; kept = parts.FILE.with_name("setup.before.toml")
    parts.FILE.write_text(mine, "utf-8")
    with contextlib.redirect_stdout(io.StringIO()): sys.argv = ["configure.py", "--voice", "local"]; configure.main(); configure.ears("gpu", True)
    check("the setup writes twice, and his own file is still the one that is kept", kept.read_text("utf-8") == mine and parts.read()["ears"]["use"] == "auto", kept.read_text("utf-8"))
    parts.FILE.write_text(mine, "utf-8"); kept.unlink()
    with contextlib.redirect_stdout(io.StringIO()): configure.ears("cpu", True)
    check("  also when only the ears are new", kept.read_text("utf-8") == mine); parts.FILE.unlink(); [os.environ.pop(n, None) for n in names]


def starting():
    HIS.clear(); os.environ.pop("LATE_API_KEY", None); seen, opened = [], []
    accounts.used, app.missing, app.Session = lambda s=None: [], lambda *_: [], lambda *a: types.SimpleNamespace(own=set(), wake=types.SimpleNamespace(use=lambda *a: None), host=types.SimpleNamespace(addons={}))
    parts.NOW = parts.read(said=dict(brain=dict(use="api", key="LATE_API_KEY"), voice=dict(use="none"))); had, parts.variables = parts.variables, lambda: opened.append(1) or types.SimpleNamespace(wait=lambda: time.sleep(.5))
    s = app.Server(port=47798, logs=HOME / "data/calls"); push = app.Server.push; s.push = lambda **m: (seen.append(m), push(s, **m))
    threading.Thread(target=s.prepare, daemon=True).start()
    def until(ok, end=12):
        end += time.time()
        while time.time() < end and not ok(): time.sleep(.02)
        return ok()
    last = lambda kind: next((m for m in reversed(seen) if m["t"] == kind), {})
    check("the app without its key: it says which, and offers a click", until(lambda: last("broken").get("fix") == "key") and "LATE_API_KEY" in last("broken")["why"] and not last("ready"), seen[-2:])
    s.sign_in("key"); s.sign_in("key"); check("two clicks open Windows' window once", opened == [1], opened)
    HIS["LATE_API_KEY"] = RIGHT; check("he sets it: it starts by itself", until(lambda: bool(last("ready"))), seen[-2:]); check("  and shows it to nobody", RIGHT not in repr(seen)); parts.variables = had


for part in found, shapes, setting_up, trying, destinations, together, starting: part()
print(f"{good}/{good + bad}", flush=True)
os._exit(bool(bad))
