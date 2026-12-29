"""The first two questions of the setup: what is on this PC already decides which answer Enter gives. Pretend sign-ins and servers: nothing of this PC is looked at, started or written.

    python lab/setup_questions_test.py
"""
import builtins, os, sys, tempfile, threading, time, types
from pathlib import Path
from unittest.mock import call, patch
os.environ["TERPPILOT_LAB"] = "setup-questions"  # never discover keys in the signed-in Windows profile
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.mkdtemp()) / "setup.toml")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import configure, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def pc(claude="missing", chatgpt="missing", card=0, servers=(), keys=()):
    return dict(claude=claude, chatgpt=chatgpt, card=card, servers=list(servers), keys=list(keys))


def order(found, now=""): return [v for v, _ in configure.thinking(found, now)]
def text(found, which, now=""): return dict(configure.thinking(found, now))[which]


three = [("Ollama", ["a", "b", "c", "terppilot-a", "big:cloud"])]
for name, found, want in (("nothing is here: as it always was", pc(), ["claude", "chatgpt", "local", "api"]), ("nothing could be found out: the same", {}, ["claude", "chatgpt", "local", "api"]),
                          ("both signed in: Claude, the best tested", pc("in", "in"), ["claude", "chatgpt"]), ("only ChatGPT signed in", pc("missing", "in"), ["chatgpt"]), ("Claude is here but signed out, ChatGPT signed in", pc("out", "in"), ["chatgpt", "claude"]),
                          ("a model that runs, on a card for it", pc("out", card=24, servers=three), ["local", "claude"]), ("  a sign-in still goes first", pc("in", card=24, servers=three), ["claude", "local"]),
                          ("  a card that is too small for it", pc(card=8, servers=three), ["claude", "chatgpt", "local"]), ("  a server without a model", pc(card=24, servers=[("Ollama", [])]), ["claude", "chatgpt", "local"]),
                          ("  only models that run in Ollama's cloud", pc(card=24, servers=[("Ollama", ["big:cloud"])]), ["claude", "chatgpt", "local"]),
                          ("only a key", pc(keys=["GROQ_API_KEY"]), ["api", "claude"]), ("  what is only to be signed in to goes before what costs", pc("out", keys=["GROQ_API_KEY"]), ["claude", "api"]),
                          ("Claude would bill a key: the plan that is signed in goes first", pc("key", "in"), ["chatgpt", "claude"])):
    got = order(found)
    check(f"thinking, {name}", got[:len(want)] == want and sorted(got) == ["api", "chatgpt", "claude", "local"], got)
check("what he has now stays the first, whatever else is here", order(pc("in", "in"), "api")[:2] == ["api", "claude"] and "what you have now" in text(pc("in"), "api", "api") and "what you have now" not in text(pc("in"), "claude", "api"))
check("each says what was found", "Signed in on this PC" in text(pc("in"), "claude") and "Codex is here, and you sign in once" in text(pc(chatgpt="out"), "chatgpt") and "Claude Code is not here yet" in text(pc(), "claude"), configure.thinking(pc(), ""))
check("  a server: its own copies and what runs elsewhere are not counted", "Ollama is running with 3 models." in text(pc(servers=three), "local") and "with 1 model." in text(pc(servers=[("vLLM", ["x"])]), "local"), text(pc(servers=three), "local"))
check("  and that it has none, or that there is no server", "has no model on this PC yet" in text(pc(servers=[("Ollama", [])]), "local") and "No model server is running yet" in text(pc(), "local"))
check("  a key by its name, and that it costs", "costs. GROQ_API_KEY is set" in text(pc(keys=["GROQ_API_KEY"]), "api") and "A and B and 1 more are set" in text(pc(keys=["A", "B", "C"]), "api"), text(pc(keys=["A", "B", "C"]), "api"))
check("  a key that Claude Code would bill is said", "bills that one, not your plan" in text(pc("key"), "claude") and "Signed in" not in text(pc("key"), "claude"))
check("  nothing is claimed that was not found out", "PC" not in text({}, "claude") and "Codex" not in text({}, "chatgpt"), configure.thinking({}))

amd = lambda size, name="AMD Radeon RX 7900 XTX": text(dict(pc(), other=(name, size)), "local")
check("  AMD's card by its name, and that nobody measured it", "RX 7900 XTX, 24 GB" in amd(24) and "nobody has measured" in amd(24) and "nobody has measured" in amd(None) and "None" not in amd(None) and "NVIDIA" not in amd(24), amd(24))
check("  a small one is called that, and no card is only claimed after a look", "too small" in amd(0, "Intel(R) UHD Graphics 770") and "0 GB" not in amd(0) and "none was found" in text(pc(), "local") and "found" not in text({}, "local"), amd(0))

voices = lambda found, brain, now="": [v for v, _ in configure.talking(found, brain, now)]
for name, got, want in (("Codex is signed in", voices(pc("in", "in"), "claude"), "chatgpt"), ("Codex is here, one sign-in away", voices(pc("in", "out"), "claude"), "chatgpt"), ("only Claude: no second plan needed", voices(pc("in"), "claude"), "local"),
                        ("Codex has only a key", voices(pc("in", "key"), "claude"), "local"), ("he has just chosen the ChatGPT plan", voices(pc(), "chatgpt"), "chatgpt"), ("a model at home: the voice at home", voices(pc("in", "in"), "local"), "local"),
                        ("it could not be found out: as it was", voices({}, "claude"), "chatgpt"), ("what he has now stays", voices(pc("in", "in"), "claude", "none"), "none")):
    check(f"talking, {name}", got[0] == want and sorted(got) == ["chatgpt", "local", "none"], got)

# ---- looking: quick, and it never stops the setup ----
for k in [k for k in os.environ if k.endswith("_API_KEY")]: del os.environ[k]
os.environ["MISTRAL_API_KEY"] = "not-a-real-one"
slow = types.SimpleNamespace(program=lambda who: who, billed=lambda s: False, state=lambda who: time.sleep(.3) or "in" if who == "claude" else time.sleep(30))
configure.others = lambda: []
real = configure.models; hung = threading.Event(); configure.models = lambda at, **k: hung.wait(20) if ":8080/" in at else time.sleep(.5) or (["m"] if ":1234/" in at else None)
t = time.monotonic(); got = configure.servers(); took = time.monotonic() - t; hung.set()
check("the servers are asked at once, and one that never finishes is left", 5 < took < 8 and got == [("LM Studio", "http://127.0.0.1:1234/v1", ["m"])], (took, got))
configure.models = lambda at, **k: time.sleep(.5) or []; t = time.monotonic(); got = configure.servers()
check("  all of them take their time: as long as one, in the usual order", time.monotonic() - t < 1.5 and [n for n, *_ in got] == [n for n, _ in configure.SERVERS], got)
configure.models, configure.card, sys.modules["accounts"] = lambda at, **k: time.sleep(.3) or (["m"] if ":1234/" in at else None), lambda: 24, slow
t = time.monotonic(); got = configure.look(wait=1.5); took = time.monotonic() - t
check("everything at once, and what hangs is given up", took < 2.5 and got == dict(claude="in", chatgpt="unknown", card=24, keys=["MISTRAL_API_KEY"], servers=[("LM Studio", ["m"])]), (took, got))
check("  of a key only the name", "not-a-real-one" not in repr(got), got)
was = parts.looked_up; parts.looked_up = lambda name="": "v" if name == "GOOGLE_API_KEY" else ""; got = configure.look(wait=1.5); parts.looked_up = was; os.environ.pop("GOOGLE_API_KEY")
check("  one that Windows has and this window does not know yet counts, by any name of the service", got["keys"] == ["MISTRAL_API_KEY", "GOOGLE_API_KEY"], got)
configure.card, configure.others = lambda: 0, lambda: [("AMD Radeon", 16)]; got = configure.look(wait=1.5); check("  without a card of NVIDIA's it looks for others", got.get("other") == ("AMD Radeon", 16), got)
def broken(*a, **k): raise RuntimeError("odd PC")
configure.models = configure.card = configure.others = broken; sys.modules["accounts"] = types.SimpleNamespace(program=broken)
got = configure.look(wait=1.5)
check("everything fails: the setup goes on without it", got == dict(keys=["MISTRAL_API_KEY"], servers=[]), got)
sys.modules["accounts"] = None              # it cannot even be loaded
check("  also when accounts.py does not load", configure.look(wait=1.5) == got)
asked = []
sys.modules["accounts"] = types.SimpleNamespace(program=lambda who: asked.append(who) or "x", state=lambda who: "in", billed=lambda s: s["brain"]["use"] == "claude")
got = configure.look(wait=1.5)
check("a key that Claude Code would bill is no plan", got["claude"] == "key" and got["chatgpt"] == "in", got)
asked.clear(); configure.look(False, wait=1.5)
check("only the voice is a question: only Codex is looked at", asked == ["chatgpt"], asked)
with patch.dict(sys.modules, accounts=types.SimpleNamespace(program=lambda name: name, billed=lambda s: False,
                                                            state=lambda name, plan=False: "key" if plan else "in")), \
        patch.object(parts, "has", return_value=False), patch.object(parts, "key", side_effect=AssertionError("cached a key")):
    got = configure.look(wait=1.5, welcome=True)
    check("first install checks Claude billing even without a key in Windows", got["claude"] == "key" and got["chatgpt"] == "in")


# ---- the whole way, with somebody who presses Enter ----
import welcome
home = configure.local
def go(*args, found=None, answer=(), output=None):
    answer, said, looked, real = list(answer), output if output is not None else [], [], builtins.input
    configure.look = lambda brain=True, **k: looked.append(brain) or found
    configure.local = lambda a, previous=None: dict(use="local", model="m", address="http://127.0.0.1:1234/v1")
    configure.print = lambda *a, **k: said.append(" ".join(map(str, a)))
    def reply(question=""):
        said.append(question)
        return answer.pop(0)
    builtins.input, sys.argv = reply, ["configure.py", *args]
    try:
        configure.main()
    finally:
        builtins.input = real
    s = parts.read()
    return s["brain"]["use"], s["voice"]["use"], len(answer), looked


def fresh(): parts.FILE.unlink(missing_ok=True)


registry = {}
with patch.object(sys.stdin, "isatty", return_value=True), patch.object(welcome, "choose") as picker, \
        patch.dict(os.environ, {}, clear=True), patch.object(parts, "looked_up", side_effect=lambda k: registry.get(k, "")):
    def refused(choice):
        fresh()
        picker.return_value = choice
        with patch.object(configure, "write", side_effect=AssertionError("saved a conflicting choice")):
            try:
                go("--welcome", found=pc())
            except SystemExit as stopped:
                return stopped.code == 1 and not parts.FILE.exists()
            return False

    for plan in ("both", "chatgpt", "claude"):
        fresh()
        picker.return_value = (*welcome.profile(plan), {})
        go("--welcome", found=pc("in", "in"))
        loaded = parts.read()
        actual = (loaded["brain"]["use"], loaded["brain"]["model"], loaded["thinker"]["model"], loaded["voice"]["use"])
        check("saved and reloaded " + plan, actual == picker.return_value[:4], actual)
        check("only a Claude plan needs Claude verification " + plan,
              all(loaded[role].get("plan_only", False) == (plan != "chatgpt") for role in ("brain", "thinker")))
        # Default subscription models stay linked to planning, so switching brain in Settings moves hard questions too.
        moved = parts.read(said={**configure.before(), "brain": dict(use="local", model="offline")})
        check("default subscription thinker follows planning " + plan,
              "thinker" not in configure.before() and moved["thinker"] == moved["brain"], configure.before())
    fresh()
    picker.return_value = ("claude", parts.MODELS["claude"][0], parts.MODELS["claude"][0], "none", {})
    go("--welcome", found=pc("in", "in"))
    custom_hard = parts.read()
    check("an explicit non-default subscription thinker is kept with plan_only",
          custom_hard["thinker"]["model"] == parts.MODELS["claude"][0] and custom_hard["thinker"].get("plan_only") is True, custom_hard["thinker"])
    fresh()
    picker.return_value = (*welcome.profile("both"), {})
    go("--welcome", found=pc("missing", "in"))
    loaded = parts.read()
    check("deferred Claude installation keeps the subscription requirement for both models",
          all(loaded[role].get("plan_only") is True for role in ("brain", "thinker")))
    advanced = ("--brain", "claude", "--voice", "none")
    for args, answers, interactive in [(advanced, [""], True), (advanced, ["no"], True),
                                       ((*advanced, "--yes"), [], True), (advanced, [], False),
                                       (("--voice", "local"), [], True), ((), [""], True)]:
        out = []
        with patch.object(sys.stdin, "isatty", return_value=interactive):
            result = go(*args, answer=answers, output=out)
        check(f"subscription kept {args} {answers} tty={interactive}",
              result[2] == 0 and all(parts.read()[r].get("plan_only") for r in ("brain", "thinker")) and
              (not args or "Claude subscription only" in out[-1]))
    out = []
    with patch.dict(registry, ANTHROPIC_API_KEY="test-only-secret"):
        go(*advanced, answer=["yes"], output=out)
    accepted = parts.read()
    check("only an explicit yes enables Claude Code billing for both named roles",
          any("planning and hard questions" in line and "bill a key" in line and "[n]" in line for line in out) and
          out[-1].count("Claude Code settings") == 2 and "test-only-secret" not in str(out) and
          all(not accepted[r].get("plan_only") and accepted[r]["model"] == loaded[r]["model"] for r in ("brain", "thinker")))
    other = dict(use="chatgpt", model="my-choice")
    configure.write(dict(brain=dict(use="claude", plan_only=True), thinker=other, voice=dict(use="none")))
    out = []
    go(*advanced, answer=["y"], output=out)
    check("an independent thinker is outside the Claude billing change",
          any("for planning?" in line and "hard questions" not in line for line in out) and
          "Hard questions: my-choice" in out[-1] and configure.before()["thinker"] == other)
    fresh()
    out = []
    go(*advanced, output=out)
    check("fresh advanced Claude identifies Claude Code as the billing authority", out[-1].count("Claude Code settings") == 2)
    fresh()
    go(*advanced, "--yes")
    check("advanced Claude Code setup keeps its own billing choice",
          not any(parts.read()[role].get("plan_only") for role in ("brain", "thinker")))
    for setting, value in (("ANTHROPIC_BASE_URL", "https://gateway.example"), ("ANTHROPIC_API_KEY", "test-only-secret"),
                           ("ANTHROPIC_AUTH_TOKEN", "test-only-secret"), ("CLAUDE_CODE_USE_VERTEX", "1")):
        for where in (registry, os.environ):
            with patch.dict(where, {setting: value}):
                check("a missing CLI cannot hide a Claude override " + setting, refused((*welcome.profile("claude"), {})))
                check("Claude routing does not block ChatGPT", not welcome.problem("chatgpt", "none", {}))
    # A real CLI install imports the chosen key into its own process.
    # Don't carry that simulated process into the next clean picker launch.
    with patch.dict(os.environ), patch.dict(registry, {p + "_API_KEY": "test-only-secret" for p in welcome.APIS}):
        for provider in welcome.APIS:
            fresh()
            checks = {name: welcome.credential(name)[1] for name in (provider + "_API_KEY", "XAI_API_KEY")}
            picker.return_value = (provider, "test-chat", "", "grok", checks)
            summary = []
            go("--welcome", found=pc(), output=summary)
            loaded = parts.read()
            label = configure.LABELS.get(provider, provider.title())
            check("setup identifies both routes for " + provider, summary[-1].count(f"({label})") == 2)
            check("provider " + provider, loaded["brain"]["key"] == provider + "_API_KEY" and
                  loaded["brain"]["model"] == "test-chat" and loaded["thinker"] == loaded["brain"] and
                  loaded["brain"].get("address") == configure.preset(provider).get("address") and
                  loaded["voice"]["engine"] == "server" and loaded["voice"]["key"] == "XAI_API_KEY" and
                  loaded["voice"]["address"] == "https://api.grok.com/v1" and
                  "test-only-secret" not in parts.FILE.read_text("utf-8"), loaded["brain"].get("address"))
            raw = configure.before()
            raw["brain"] = dict(use="local", model="offline")
            moved = parts.read(said=raw)
            check(provider + " follows the planner to local without a second key or endpoint",
                  moved["thinker"] == moved["brain"] and "key" not in moved["thinker"])
            check(provider + " disappears on the switch to local", f"({label})" not in configure.display_routes(moved)["brain"])

        shared = dict(loaded, brain=dict(configure.preset("GROQ"), model="same", key="WORK_KEY"),
                      thinker=dict(configure.preset("MISTRAL"), model="same"))
        labels = configure.display_routes(shared)
        check("one model, two providers", "(Groq)" in labels["brain"] and "(Mistral)" in labels["thinker"])
        check("a key name cannot identify a custom endpoint", not configure.display_name(dict(shared["brain"], key="GROQ_API_KEY", address="https://api.groq.com.example.test/v1")))

        fresh()
        picker.return_value = ("ANTHROPIC", "picked", "", "none", {"ANTHROPIC_API_KEY": welcome.credential("ANTHROPIC_API_KEY")[1]})
        go("--welcome", found=pc())
        original = configure.before()
        with patch.object(configure, "tried", return_value=(["next"], "")) as sent:
            try:
                go("--address", "https://other.example/v1", "--model", "next", "--yes")
            except SystemExit as stopped:
                check("no inherited key goes to an unknown service", stopped.code == 1 and not sent.called and configure.before() == original)
            else:
                check("address change requires its own key", False)
            go("--address", "https://api.groq.com/openai/v1", "--model", "next", "--yes")
            switched = parts.read()
            check("only the new service is tried and reloaded for both roles",
                  sent.call_count == 1 and sent.call_args.args[0]["key"] == "GROQ_API_KEY" and
                  switched["brain"] == switched["thinker"] and switched["thinker"]["model"] == "next" and
                  switched["thinker"]["key"] == "GROQ_API_KEY" and switched["thinker"]["address"] == "https://api.groq.com/openai/v1")
        check("existing independent API setups retain the usual stronger model when unspecified",
              parts.read(said=dict(brain=original["brain"]))["thinker"]["model"] == parts.MODELS["anthropic"][1])

        fresh()
        sonnet = parts.MODELS["anthropic"][0]
        picker.return_value = ("ANTHROPIC", sonnet, "", "none", {"ANTHROPIC_API_KEY": welcome.credential("ANTHROPIC_API_KEY")[1]})
        go("--welcome", found=pc())
        out = []
        go("--brain", "local", found=pc(), answer=[""], output=out)
        moved = parts.read()
        check("install.cmd keeps the model link on local without a separate API route",
              configure.before().get("thinker") == dict(same_api_model=True) and
              moved["thinker"] == moved["brain"] and moved["brain"]["use"] == "local" and
              "key" not in moved["thinker"] and "separate [thinker]" not in str(out))
        with patch.object(configure, "tried", return_value=([sonnet], "")) as sent:
            go("--brain", "api", "--key", "ANTHROPIC_API_KEY", "--model", sonnet, "--yes")
            back = parts.read()
            check("quick Sonnet to local and back picks Sonnet for hard questions too",
                  sent.call_count == 1 and back["thinker"] == back["brain"] and
                  back["thinker"]["model"] == sonnet and "address" not in back["thinker"])

        raw = configure.before()
        raw["thinker"].update(key="OLD_API_KEY", address="https://old.example/v1", maker="openai", model="old", extra=dict(old=True))
        configure.write(raw)
        go("--brain", "local", "--yes")
        check("the link carries no previous provider overrides across sources",
              configure.before()["thinker"] == dict(same_api_model=True) and parts.read()["thinker"] == parts.read()["brain"])
        go("--brain", "chatgpt", "--yes")
        check("the API link leaves subscription model defaults alone",
              parts.read()["thinker"]["model"] == parts.MODELS["chatgpt"][1] and
              configure.before()["thinker"] == dict(same_api_model=True))
    # Run the real model picker without Tk, threads or a network request.
    wizard = welcome.Welcome.__new__(welcome.Welcome)
    wizard.page = wizard.models = lambda *args: None
    with patch.dict(registry, ANTHROPIC_BASE_URL="https://gateway.example"), \
            patch.object(welcome, "credential", side_effect=AssertionError("read a key for a custom endpoint")):
        refused_at = []
        wizard.providers = lambda provider, note: refused_at.append((provider, note))
        wizard.discover("ANTHROPIC")
        check("a gateway blocks direct discovery before the key is read",
              len(refused_at) == 1 and refused_at[0][0] == "ANTHROPIC" and "advanced" in refused_at[0][1])
    with patch.dict(registry, ANTHROPIC_BASE_URL="https://api.anthropic.com/", CLAUDE_CODE_USE_VERTEX="0"):
        check("standard Claude endpoint with alternate routing disabled", not welcome.problem("claude", "local", {}))
    wizard.providers = lambda *args: check("unexpected discovery error", False)
    key = "OPENAI_API_KEY"
    with patch.dict(registry, {key: "test-only-secret"}), patch.dict(os.environ, {key: "test-only-secret"}), \
            patch.object(welcome.threading, "Thread", side_effect=lambda target, daemon: types.SimpleNamespace(start=target)), \
            patch.object(configure, "fetched", return_value={"data": [{"id": "test-chat"}, {"id": "echo-test-only-secret"}]}) as fetch:
        wizard.discover("OPENAI")
        check("discovery filters echoes using the exact submitted key", wizard.offered == ["test-chat"] and
              fetch.call_args.args == ("https://api.openai.com/v1/models", "test-only-secret", "openai"))
        choice = (wizard.brain, wizard.steps, wizard.hard, wizard.voice, wizard.checks)
        del registry[key]
        check("a removed Windows key cannot fall back to the process copy", refused(choice))
        registry[key] = "replacement"
        check("the checked key no longer agrees with Windows", refused(choice))
        os.environ[key] = "replacement"
        check("a replacement needs its own model discovery", refused(choice))
        wizard.discover("OPENAI")
        check("fresh discovery accepts the replacement", not welcome.problem("OPENAI", "local", wizard.checks))
        with patch.object(configure, "itself", side_effect=lambda *args: registry.clear()):
            check("removal after the dialog closes still prevents saving", refused((*choice[:4], wizard.checks)))
    with patch.dict(registry, {"XAI_API_KEY": "voice-original"}):
        voice = {"XAI_API_KEY": welcome.credential("XAI_API_KEY")[1]}
        registry["XAI_API_KEY"] = "voice-replacement"
        check("voice approval cannot move to another key", refused((*welcome.profile("chatgpt")[:3], "grok", voice)))
    check("an API model can still use a ChatGPT plan", welcome.needed("DEEPSEEK", "chatgpt") == ["chatgpt"])
    check("the combined preset", welcome.profile("both") == ("claude", *parts.MODELS["claude"], "chatgpt"))
    fresh()
    picker.return_value = None
    try:
        go("--welcome", found=pc())
    except SystemExit as stopped:
        check("closing setup saves nothing", stopped.code == 1 and not parts.FILE.exists())
    else:
        check("closing setup must stop", False)
    picker.reset_mock()
    go("--welcome", "--yes")
    go("--welcome", answer=[""])
    check("unattended and existing installs bypass the picker", not picker.called)
for state in ("key", "unknown", "out", "unfit", "missing", "in"):
    check("account gate " + state, welcome.ready(welcome.needed("claude", "chatgpt"), pc("in", state)) == (state in ("in", "missing")))
check("typing needs only Claude", welcome.needed("claude", "none") == ["claude"])
check("one ChatGPT sign-in", welcome.needed("chatgpt", "chatgpt") == ["chatgpt"])


for name, found, want in (("both plans", pc("in", "in"), ("claude", "chatgpt")), ("only Claude", pc("in"), ("claude", "local")), ("only ChatGPT", pc(chatgpt="in"), ("chatgpt", "chatgpt")), ("only a model at home", pc(card=24, servers=three), ("local", "local")), ("nothing found out", {}, ("claude", "chatgpt"))):
    fresh(); got = go(found=found, answer=["", ""])
    check(f"Enter twice, {name}", got[:3] == (*want, 0), got)
fresh(); got = go("--yes", found=pc(chatgpt="in"))
check("--yes never looks, and is the same on every PC", got == ("claude", "chatgpt", 0, []), got)
fresh(); got = go("--yes", "--brain", "local", found={})
check("  with a model at home: the voice at home", got == ("local", "local", 0, []), got)
fresh(); got = go("--brain", "claude", found=pc("in"), answer=[""])
check("the brain is said: one question, one look", got == ("claude", "local", 0, [False]), got)
parts.FILE.write_text('[brain]\nuse = "chatgpt"\n\n[voice]\nuse = "none"\n', "utf-8")
got = go(found=pc("in"), answer=["2", "", ""])
check("choose again, and Enter: what he had stays", got[:3] == ("chatgpt", "none", 0), got)
got = go("--voice", "local", found={})
check("only the voice is said: no question and no look", got == ("chatgpt", "local", 0, []), got)


# ---- odd answers: nobody is caught in a question, and nothing is taken that he did not say ----
def says(do, *answer):
    """What it returns, how many answers are left, and everything that was on the screen. OUT: it still asks when he has nothing more to say."""
    answer, out, real = list(answer), [], builtins.input
    def ask(q=""):
        out.append(q)
        if not answer: raise EOFError
        return answer.pop(0)
    configure.print, builtins.input = lambda *a, **k: out.append(" ".join(map(str, a))), ask
    try: got = do()
    except EOFError: got = "OUT"
    except SystemExit: got = "STOP"
    finally: builtins.input = real
    return got, len(answer), "\n".join(out)


for word in ("y", "Yes", "ja", "J", "oui", "si", "s\u00ed", "sim", "ok", "yes."): got = says(lambda: configure.agreed("Now?"), word); check(f"{word!r} is a yes, as in install.ps1", got[0] is True, got)
line = next(x for x in (parts.HERE.parent / "src/install.ps1").read_text("utf-8-sig").split("\n") if "-match" in x and "|oui|" in x).split("(", 2)[2].split(")")[0].replace("\\u00ed", "\u00ed")
check("  the same words in both", all(configure.re.fullmatch(configure.YES, w) for w in line.split("|")) and len(line.split("|")) > 10, line)
for word in ("", "n", "nein", "what", "yesterday", "no yes"): got = says(lambda: configure.agreed("Now?"), word); check(f"{word!r} is none", got[0] is False, got)
got = says(lambda: configure.agreed("Use https instead?", "y"), "yess", "nein"), says(lambda: configure.agreed("Now?", "y"), "yess", ""); check("where Enter is a yes, a typing mistake is asked again, and no no", [x[:2] for x in got] == [(False, 0), (True, 0)] and "y for yes or n for no" in got[0][2], got)
got = says(lambda: configure.given("NOT_THERE_KEY"), "nein"); check("a no in his language opens no window", got[0] == "NOT_THERE_KEY" and "Later, then" in got[2], got)
pick = lambda *answer: says(lambda: configure.choose("Who?", [("claude", "Your Claude plan"), ("local", "A model"), ("big:27b", "x")], False), *answer)
check("he types the word and not the number", [pick(x)[0] for x in ("Claude", "local", "BIG:27b", "2.", "3)", "")] == ["claude", "local", "big:27b", "local", "big:27b", "claude"])
got = pick("0", "4", "\u00b2", "-1", "yes", "2"); check("  a number that is not there, and a small raised 2, are asked again", got[:2] == ("local", 0) and got[2].count("A number from 1 to 3") == 5, got)
many = [f"maker/m{i}" for i in range(40)] + ["other/sonnet-x", "maker/sonnet-y", "maker/Only-One"]; model = lambda have, *answer: says(lambda: configure.which(have, "Shop"), *answer)
got = model(many, "sonnet", "sonnet", "sonnet", "2"); check("a part of a name that fits several is no model, however often he types it", got[:2] == ("maker/sonnet-y", 0), got)
got = model(many, "only", "only"), model(many, "MAKER/only-one"); check("  one that fits a single model is that one, and capitals do not matter", [x[0] for x in got] == ["maker/Only-One"] * 2, got)
got = model(many, "sonnet", "9", "9", "nope", "nope"); check("  a number that is not there is no name either", got[:2] == ("nope", 0) and "from 1 to 2" in got[2], got)
got = model([], "", "", "3", "yes", "my/model"); check("no list and no name: each time it says what it needs and how to get out", got[:2] == ("my/model", 0) and got[2].count("It needs the name of a model") == 4 and "Ctrl+C" in got[2], got)
got = model(many, "", "", "m7"); check("  with a list too", got[0] == "OUT" and got[2].count("type a part of the name") == 2, got)
check("a card of 8 to 11 GB holds a small model, whoever made it, and that is said with what it is worth", all("holds a small model" in x and "reliable" in x and "slowly" not in x and "that is too small" not in x for x in (amd(8), amd(11), text(pc(card=8), "local"))) and "too small" in amd(6) and "slowly" in text(pc(card=12), "local"), amd(8))

from_where = lambda *answer: says(lambda: configure.whose(), *answer); at = configure.SERVICES
for word, want in (("claude", ("ANTHROPIC_API_KEY", "")), ("ChatGPT", ("OPENAI_API_KEY", "")), ("google", ("GEMINI_API_KEY", at["GEMINI"])), ("openrouter", ("OPENROUTER_API_KEY", at["OPENROUTER"]))): got = from_where(word); check(f"where the key is from: {word}", got[0] == want, got)
got = from_where("yes", "banana", "banana"); check("  a word is only taken as the name of a variable when he insists", got[:2] == (("banana", ""), 0) and "No variable called banana" in got[2] and "called yes" not in got[2], got)
got = from_where("grok"); check("Grok has its own key", got[0] == ("XAI_API_KEY", at["XAI"]), got)
got = from_where(str(len(at) + 3), "yes", "", "3", "api.example.com", "EXAMPLE_API_KEY"); check("  another service: no address is asked again, with a word on what it wants", got[:2] == (("EXAMPLE_API_KEY", "api.example.com"), 0) and got[2].count("It needs the address") == 3, got)
ran = []; was = configure.subprocess; configure.subprocess = types.SimpleNamespace(run=lambda a, **k: ran.append(a) or types.SimpleNamespace(returncode=1))
got = [says(lambda: configure.speaker("piper", False), w) for w in ("nein", "")], len(ran), says(lambda: configure.speaker("piper", False), "ja"), len(ran); configure.subprocess = was
check("another voice: a no and Enter fetch nothing, ja does", [x[0] for x in got[0]] == ["STOP"] * 2 and (got[1], got[3]) == (0, 1), got)

# a model of his own, and nothing is there
def main(*args, had="", found=None, answer=(), serves=lambda: []):
    """The whole setup, with the real local()."""
    fresh(); had and parts.FILE.write_text(had, "utf-8"); sys.argv = ["configure.py", *args]
    configure.look, configure.local, configure.servers, configure.models = lambda *a, **k: found or pc("in", "in"), home, serves, lambda *a, **k: None
    configure.others = configure.cards = lambda: []; configure.program = lambda n: ""
    got = says(configure.main, *answer); return got[0], got[1], got[2], parts.tomllib.loads(parts.FILE.read_text("utf-8")) if parts.FILE.is_file() else {}
got = main(answer=["local", "local", "back", "claude", "none"]); check("he picks a model of his own, has none, and goes back", got[1] == 0 and got[3].get("brain") == dict(use="claude") and got[3]["voice"]["use"] == "none", got)
got = main(answer=["local", "local", "y", "nein", "my-pc", "", "here", "", "back", "chatgpt", ""]); check("  a yes there is no address, and from a wrong address he gets back to this PC", got[1] == 0 and "http://y" not in got[2] and "nein" not in got[2] and got[2].count("No model answers at http://my-pc") == 2 and got[2].count("No program for models") == 5 and got[3]["brain"]["use"] == "chatgpt", got)
got = main("--brain", "local", "--voice", "none", answer=["back"]); check("  where the brain was named, back is not offered", got[0] == "OUT" and "Type back" not in got[2], got)
got = main(answer=["local", "local", "https://openrouter.ai/api/v1", "2", "back", "claude", "none"], serves=lambda: []); check("  a service with a key is no model of his own, and a number is no address", got[1] == 0 and "wants a key" in got[2] and "No model answers" not in got[2] and got[3]["brain"]["use"] == "claude", got)
got = main("--brain", "local", "--address", "openrouter.ai", "--yes"); check("    with --yes it stops there", got[0] == "STOP" and "-Brain api" in got[2] and not got[3], got)
got = main("--brain", "api", "--voice", "none", answer=["TERP_WORK_KEY", "2", "Open Router", "n", "a/b"]); check("  a service called by its name where its address belongs", got[3].get("brain", {}).get("address") == at["OPENROUTER"] and "An address, please" in got[2], got)
old = '[brain]\nuse = "claude"\n'
for args, what in ((("--address", "http://pc:8080"), "-Address"), (("--key", "GROQ_API_KEY"), "-Key"), (("--brain", "chatgpt", "--address", "x", "--key", "GROQ_API_KEY"), "-Address and -Key"), (("--brain", "local", "--key", "GROQ_API_KEY"), "-Key"), (("--yes", "--address", "http://pc:8080"), "-Address")):
    got = main(*args, had=old); check(f"{' '.join(args)}: what the brain cannot use is said, and nothing is written", got[0] == "STOP" and f"{what} ha" in got[2] and "-Brain api" in got[2] and ("-Brain local" in got[2]) == (what == "-Address") and parts.FILE.read_text("utf-8") == old, got)
got = main("--address", "http://pc:8080", answer=["claude", "none"]); check("  one who chose the brain from the list goes on, and hears it too", got[3].get("brain") == dict(use="claude") and "-Address has no use with your Claude plan, so that is left out" in got[2], got)

# A previous effort belongs to that model on that server. Exercise the real local() with only the probes replaced.
here = "http://127.0.0.1:1234/v1"
old = f'[brain]\nuse = "local"\naddress = "{here}"\nmodel = "m"\neffort = "high"\n'
for address, model, keep in ((here, "m", True), (here, "other", False), ("http://127.0.0.1:8000/v1", "m", False)):
    with patch.object(configure, "ollama", return_value=None), patch.object(configure, "loaded", return_value=None), patch.object(configure, "quick", return_value="low") as probe:
        got = main("--brain", "local", "--voice", "none", "--yes", had=old, serves=lambda: [("Lab", address, [model])])
    brain = got[3].get("brain", {})
    check(f"effort for {model} at {address}", got[0] is None and brain.get("effort") == ("high" if keep else "low") and probe.call_args_list == ([] if keep else [call(address, model)]), got)

print(f"{good}/{good + bad}")
sys.stdout.flush(); os._exit(bad > 0)         # one pretend sign-in still hangs, on purpose
