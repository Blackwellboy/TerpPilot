"""The first minutes on a new PC: signed out at first, then the three things to try. With stand-ins: nothing real is asked, opened or signed in to.

    python lab/first_test.py
"""
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, app, offer, parts, tongue, voice as calls, whynot
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def says():
    """What the two programs answer, word for word, and what is made of it."""
    real, had = accounts.subprocess.run, accounts.program
    accounts.program = lambda who: "x"
    for who, code, text, want in [("claude", 0, '{"loggedIn": true}', "in"), ("claude", 1, '{"loggedIn": false}', "out"), ("chatgpt", 0, "Logged in using ChatGPT", "in"),
                                  ("claude", 0, '{"loggedIn": false}', "out"), ("claude", 0, '{}', "unknown"), ("claude", 0, "", "unknown"),
                                  ("chatgpt", 1, "Not logged in to ChatGPT", "out"),
                                  ("chatgpt", 0, "Run ChatGPT login", "unknown"),
                                  ("chatgpt", 1, "Logged in using ChatGPT", "unknown"),
                                  ("chatgpt", 0, "Logged in using ChatGPT\nAPI key configured", "key"),
                                  ("chatgpt", 1, "Not logged in", "out"), ("chatgpt", 0, "Logged in using an API key - sk-***", "key"), ("chatgpt", 1, "error: unknown config", "unknown")]:
        accounts.subprocess.run = lambda *a, code=code, said=text, **k: Fake(returncode=code, stdout=said, stderr="")
        check(f"{who} says {text[:28]!r}: {want}", accounts.state(who) == want, accounts.state(who))

    for text, want in [('{"loggedIn": true}', "in"),
                       ('{"loggedIn": true, "authMethod": "claude.ai", "apiProvider": "firstParty", "extra": 7}', "in"),
                       ('{"loggedIn": true, "authMethod": "claude.ai", "subscriptionType": "pro", "orgName": "Console"}', "in"),
                       ('{"loggedIn": true, "authMethod": "api_key"}', "key"),
                       ('{"loggedIn": true, "authMethod": "claude.ai", "apiKeySource": "ANTHROPIC_API_KEY"}', "key"),
                       ('{"loggedIn": true, "authMethod": "claude.ai", "subscriptionType": "Console"}', "key"),
                       ('{"loggedIn": true, "authMethod": "oauth", "subscriptionType": "metered"}', "key"),
                       ('{"loggedIn": true, "subscriptionType": "pay_as_you_go"}', "key"),
                       ('{"loggedIn": true, "subscriptionType": ["max"]}', "unknown"),
                       ('{"loggedIn": true, "apiProvider": "bedrock"}', "unknown"),
                       ('{"loggedIn": false, "apiKeySource": "ANTHROPIC_API_KEY"}', "out")]:
        accounts.subprocess.run = lambda *a, said=text, **k: Fake(returncode=0, stdout=said, stderr="")
        check("the picker verifies plan access separately from CLI login", accounts.state("claude", plan=True) == want)
        check("an intentional CLI setup still works", accounts.state("claude") == ("out" if want == "out" else "in"))
    check("the Claude warning names the API key instead of the plan",
          accounts.words("claude", "key") == ("Sign in with Claude", accounts.BILLED, True))

    import disguise
    previous, asked = accounts.MAIL[:], accounts.ASKED[0]
    def protected(mail):
        return disguise.address("send to " + mail, "look up the weather", accounts.address())
    try:
        accounts.MAIL.clear()
        for text, want in [('{"email":"first.user@example.invalid"}', "unknown"),
                           ('{"loggedIn":true,"subscriptionType":"max","email":"first.user@example.invalid"}', "in"),
                           ('unreadable', "unknown"), ('[]', "unknown"), ('{}', "unknown"),
                           ('{"loggedIn":"true","email":"other@example.invalid"}', "unknown"),
                           ('{"loggedIn":true,"email":{}}', "in"), ('{"loggedIn":true}', "in")]:
            accounts.subprocess.run = lambda *a, said=text, **k: Fake(returncode=0, stdout=said, stderr="")
            check("only the current response decides plan access", accounts.state("claude", plan=True) == want)
            check("a missing or unverified address never removes outbound protection", protected("first.user@example.invalid"))
        accounts.subprocess.run = lambda *a, **k: Fake(returncode=0, stdout='{"loggedIn":true,"authMethod":"api_key","email":"another.person@example.invalid"}', stderr="")
        check("a confirmed account switch updates privacy even when the new account is metered",
              accounts.state("claude", plan=True) == "key" and accounts.address() == "another.person@example.invalid" and protected("another.person@example.invalid"))
    finally:
        accounts.MAIL[:], accounts.ASKED[0] = previous, asked

    def slow(*a, **k):
        raise accounts.subprocess.TimeoutExpired("x", 20)
    accounts.subprocess.run = slow
    check("a program that hangs keeps nobody out", accounts.state("claude") == "unknown")
    path, os.environ["PATH"] = os.environ["PATH"], ""; new = accounts.find("powershell.exe"), accounts.find("no such program.exe"); os.environ["PATH"] = path
    check("a program installed after this terminal was opened is found", new[0] and not new[1], new)
    accounts.subprocess.run, accounts.program, getter, accounts.getter = real, lambda who: None, accounts.getter, lambda who: None
    check("not installed is not the same as signed out", accounts.state("claude") == "missing" and not accounts.words("claude", "missing")[2], accounts.words("claude", "missing"))
    check("  and it says that this program has to be closed for install.cmd", "Quit me" in accounts.words("claude", "missing")[1] and accounts.start("claude") is None)
    accounts.getter = lambda who: "winget"; check("where the PC itself can fetch it, there is something to click", accounts.words("claude", "missing")[2] and "asks before" in accounts.words("claude", "missing")[1])
    ran, asked = [], []
    def installed(line, **kwargs):
        ran.append(line)
        status = '{"loggedIn": true}' if line[1:] == ["auth", "status"] else ""
        return Fake(returncode=0, stdout=status, stderr="")
    accounts.subprocess.run = installed
    accounts.input, accounts.print = lambda text: asked.append(text) or "", lambda *a: None
    check("  only Enter is no yes: nothing is installed", not accounts.get("claude") and not ran and "Install it now with winget" in asked[0], (ran, asked))
    accounts.input = lambda text: asked.append(text) or "y"; there = ["claude.exe"]; accounts.program = lambda who: there[0]
    check("  yes: it is fetched, and its sign-in follows", accounts.get("claude") and ran[:2] == [["winget", "install", "-e", "--source", "winget", "--id", "Anthropic.ClaudeCode"], ["claude.exe", "auth", "login"]], ran)
    check("  and whoever has terms asks him himself", not any("accept" in x for line in accounts.GET.values() for x in line))
    ran.clear(); asked.clear(); there[:] = [None]; check("  that did not work: it says what else to do, and nobody is signed in to anything", not accounts.get("claude") and len(ran) == 1 and "install.cmd" in asked[-1], (ran, asked))
    began, popen, accounts.subprocess.Popen = [], accounts.subprocess.Popen, lambda line, **k: began.append((line, k["creationflags"], k["cwd"])) or "p"
    check("  it all happens in a window that he sees", accounts.start("claude") == "p" and began[0][0][1:] == [str(Path(accounts.__file__).resolve()), "claude", "--get"] and began[0][0][0].endswith("python.exe") and began[0][1] == 0x10, began)
    check("  and does not begin in a folder of his, where Python would look for winget first", Path(began[0][2]) == Path(accounts.__file__).resolve().parent, began)
    accounts.subprocess.Popen = popen; del accounts.input, accounts.print
    accounts.subprocess.run, accounts.program, accounts.getter = real, had, getter
    import brain, chatgpt, voice
    for why, who in [(voice.plainly(RuntimeError(chatgpt.OUT)), "chatgpt"), (voice.plainly(RuntimeError(chatgpt.BILLED)), "chatgpt"), (brain.plainly(RuntimeError("401 Unauthorized")), "chatgpt"),
                     (brain.plainly(RuntimeError("Not logged in. Please run /login")), "claude"), ("The voice did not start. Press Talk to try again.", "")]:
        check(f"{why[:45]!r} gets the button for {who or 'nobody'}", accounts.whose(why) == who, accounts.whose(why))
    local = dict(brain=dict(use="local"), thinker=dict(use="local"), voice=dict(use="local"))
    check("all local: no sign-in is asked for", accounts.used(local) == [], accounts.used(local))
    check("a local brain with the live voice: only ChatGPT", accounts.used(dict(local, voice=dict(use="chatgpt"))) == ["chatgpt"])


def deferred_plan():
    """After quick setup installs Claude Code, only a subscription may start these models."""
    from unittest.mock import patch
    import brain
    setup = parts.read(said=dict(brain=dict(use="claude", plan_only=True), voice=dict(use="none")))
    paid = '{"loggedIn":true,"subscriptionType":"console","orgName":"private-name"}'
    plan = '{"loggedIn":true,"subscriptionType":"max"}'
    status = Fake(returncode=0, stdout=paid, stderr="")
    with patch.dict(os.environ, {"TERPPILOT_LAB": "deferred"}, clear=True), patch.object(parts, "NOW", setup), \
            patch.object(parts, "way_out", return_value={}), patch.object(accounts, "program") as program, \
            patch.object(accounts.subprocess, "run", return_value=status) as auth, \
            patch.object(brain.subprocess, "Popen", return_value=Fake(stderr=[])) as start:
        program.return_value = None
        check("installation was deferred", accounts.wanting() == [("claude", "missing")] and not auth.called)
        program.return_value = "fake-claude.exe"
        check("a signed-in Console seat cannot complete subscription setup", accounts.wanting() == [("claude", "metered")])
        check("metered sign-in offers a subscription",
              "subscription" in accounts.words("claude", "metered")[1] and accounts.words("claude", "metered")[2])
        status.stdout = "{}"
        check("unconfirmed access waits for a fresh check", accounts.wanting() == [("claude", "unverified")])
        status.stdout = plan
        with patch.dict(os.environ, ANTHROPIC_BASE_URL="https://gateway.invalid"):
            auth.reset_mock()
            check("changed routing holds startup before even asking the CLI",
                  accounts.wanting() == [("claude", "override")] and not auth.called)
        check("a clean plan completes installation", not accounts.wanting())
        status.stdout = paid
        for role in ("brain", "thinker"):
            try:
                brain.made(setup[role], "instructions", False)
            except brain.Down as e:
                check("no metered launch after startup for " + role, not start.called and "subscription" in str(e) and "private-name" not in str(e))
            else:
                check("blocked " + role, False)
        status.stdout = plan
        model = brain.made(setup["brain"], "instructions", False)
        check("a subscription can start Claude Code", start.call_count == 1)
        status.stdout = paid
        try:
            model.up()
        except brain.Down:
            check("a fresh-process retry rechecks billing", start.call_count == 1)
        else:
            check("blocked a metered retry", False)
        with patch.object(parts, "NOW", parts.read(said=dict(brain=dict(use="chatgpt"), thinker=setup["thinker"], voice=dict(use="none")))):
            check("an independent Claude thinker still needs the subscription", accounts.required("claude") == "metered")
        with patch.object(parts, "NOW", parts.read(said=dict(voice=dict(use="none")))):
            check("explicit CLI setup can keep a metered seat", not accounts.wanting())
            brain.made(parts.now()["brain"], "instructions", False)
            check("unmarked CLI setup still launches", start.call_count == 2)
        try:
            parts.read(said=dict(brain=dict(use="api", plan_only=True)))
        except parts.Wrong as e:
            check("a contradictory API setup cannot silently bill", "plan_only" in str(e))
        else:
            check("refuse plan_only on an API", False)


def linked_api():
    """Change only the planner in Settings. Which model would be warmed for a hard question?"""
    from unittest.mock import patch
    import choices
    api = dict(use="api", maker="openai", address="https://old.example/v1", key="OLD_API_KEY", model="paid")
    at = "at http://127.0.0.1:1234/v1"
    page = choices.Choices.__new__(choices.Choices)
    page.known, page.tried, page.halt = {at: dict(model="on-pc")}, {}, threading.Event()
    page.say = lambda *_: None
    saved = []
    page.put = lambda said, **kw: saved.append(parts.read(said=said))
    with patch.object(choices, "fitted", side_effect=lambda m, *_: m), patch.object(choices, "trial", return_value="OK"), \
            patch.object(app.brains, "make", side_effect=lambda role, text, setup: Fake(warm=lambda: setup[role])):
        for separate in (False, True):
            page.said = lambda: dict(brain=dict(api), thinker=dict(api) if separate else dict(same_api_model=True), voice=dict(use="none"))
            page.to_mind(dict(what="brain", id=at, model="on-pc"), False)
            setup = saved[-1]
            warmed = app.Session.new_thinker(None, setup)
            check("a deliberate independent thinker survives" if separate else "a linked thinker warms only the local model",
                  setup["brain"]["use"] == "local" and
                  (warmed == parts.mind(dict(api), 1, parts.FILE) if separate else
                   warmed == setup["brain"] and warmed["model"] == "on-pc" and "key" not in warmed))


def billed():
    """A key lies in Windows, and he chose his plan. Claude Code takes the key first, so he is told; it keeps every way to sign in. Nothing is started here."""
    import parts
    had, now = {k: os.environ.pop(k, None) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "CLAUDECODE")}, parts.NOW
    here = accounts.env
    if "startswith" in Path(accounts.__file__).read_text("utf-8").split("def env")[1].split("def billed")[0]:      # in the workshop no key reaches Claude Code at all
        accounts.env = lambda: {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    try:
        def told(**said):
            parts.NOW = parts.read(said=said); return accounts.billed()
        check("no key, nothing to tell", not told())
        os.environ["ANTHROPIC_API_KEY"], os.environ["CLAUDECODE"] = "made-up", "1"; key = dict(use="api", key="ANTHROPIC_API_KEY"); home = dict(use="local", model="m")
        check("he chose his plan and a key lies in Windows: he is told who pays", told())
        check("the plan for hard questions only: he is told as well", told(brain=home, thinker=dict(use="claude")))
        check("he chose the key himself: nothing to tell", not told(brain=key, thinker=key))
        check("a model at home: nothing to tell", not told(brain=home, thinker=home))
        check("a model at home, and agents he switched on: they are Claude's, so he is told", told(brain=home, thinker=home, addons=dict(use=["workers"])))
        os.environ["ANTHROPIC_BASE_URL"] = "https://gateway.example/v1"; check("an address of his own: the key belongs to that one", not told())
        os.environ["ANTHROPIC_BASE_URL"] = "https://api.anthropic.com"; check("the usual address changes nothing", told())
        check("and Claude Code keeps every way to sign in", accounts.env().get("ANTHROPIC_API_KEY") == "made-up" and "CLAUDECODE" not in accounts.env(), sorted(accounts.env())[:3])
    finally:
        accounts.env, parts.NOW = here, now
        for k, v in had.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def until(ok, wait=12):
    end = time.time() + wait
    while time.time() < end and not ok():
        time.sleep(.02)
    return ok()


def language():
    """A PC whose Windows speaks German, and somebody new on it. No model is loaded, and the process that would fetch one is a stand-in."""
    import json
    real = offer.windows, offer.model, offer.subprocess.Popen, app.Server.other_ears, app.parts.shown
    fetched, hears, on = [], [None], dict(ears=dict(use="auto", device="auto"), voice=dict(use="local"), brain=dict(use="claude"))
    offer.windows, offer.model, app.Server.other_ears, app.parts.shown = lambda: "de", lambda: "small", lambda self: hears[0], lambda: on

    class Job:
        def __init__(self, line, **k): fetched.append(line); self.over, self.env = None, k["env"]; jobs.append(self)
        def poll(self): return self.over
        def kill(self): self.over = 1
    jobs, offer.subprocess.Popen = [], Job

    def new(folder=None):
        home = Path(folder or tempfile.mkdtemp()); s = app.Server(port=47799, logs=home / "calls"); s.home, s.seen_, pushed = home, [], s.push
        s.push = lambda **m: (s.seen_.append(m), pushed(**m)); s.offer.begin(s.new); return s
    kept = lambda s: json.loads((s.home / "settings.json").read_text("utf-8")) if (s.home / "settings.json").exists() else {}
    told = lambda s: next((m for m in reversed(s.seen_) if m["t"] == "tongue"), {}).get("offer") or {}
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        s = new(); check("a German Windows: asked in German, and nothing has changed yet", told(s).get("text") == "Wollen wir Deutsch sprechen?" and not told(s)["more"] and tongue.code == "en" and "language" not in kept(s), told(s))
        check("the bar itself still speaks English", s.offer.told()["lines"] == {})
        s.offer.clicked(True); check("yes: German, kept", tongue.code == "de" and kept(s)["language"] == "de" and s.offer.told()["lines"]["Sign in"] == "Anmelden" and not told(s), kept(s))
        check("and not asked again", not told(new(s.home))); tongue.use("en")
        s = new(); s.offer.clicked(False); check("no: English, and never asked again", tongue.code == "en" and kept(s)["language"] == "en" and not told(s) and not told(new(s.home)))
        s.offer.begin(s.new); check("  nor when the start failed and is tried again", not told(s))
        s.offer.clicked(True); check("a second click on a button that is gone does nothing", tongue.code == "en")
        s = new(); s.set(steps=True); check("whoever has changed a setting is not asked at the next start", not told(new(s.home)))
        old = Path(tempfile.mkdtemp()); (old / "calls").mkdir(); (old / "calls/2026.jsonl").write_text("{}", "utf-8"); check("nor is anybody who has used it before", not told(new(old)))
        (old / "learned").write_text("1", "utf-8"); (old / "hints.json").write_text("[]", "utf-8"); check("not in his first three things either", not told(new(old)))
        bad_ = Path(tempfile.mkdtemp()); (bad_ / "settings.json").write_text("{", "utf-8"); check("nor one whose settings could not be read", not told(new(bad_)))
        offer.windows = lambda: ""; check("an English Windows, or a language that is not here: nothing", not told(new())); offer.windows = lambda: "de"
        s = new(); s.set(language="es"); check("he chooses one himself meanwhile: the question goes away", tongue.code == "es" and not told(s) and s.offer.state == ""); tongue.use("en")

        hears[0] = False; s = new()
        check("its own ears need another model: the size is in the question, and nothing is fetched", "480 MB" in told(s)["more"] and told(s)["yes"] == "Ja, laden" and not fetched, told(s))
        s.offer.clicked(True); until(lambda: jobs)
        check("yes: only then, only that one, and English until it is here", fetched[0][-2:] == ["--load", "small"] and "HF_HUB_OFFLINE" not in jobs[0].env and tongue.code == "en" and kept(s)["coming"] == "de" and "480 MB" in told(s)["text"], (fetched, told(s)))
        hears[0], jobs[0].over = None, 0; check("it is here: German by itself", until(lambda: tongue.code == "de" and not told(s)) and kept(s)["coming"] == "" and kept(s)["language"] == "de", kept(s)); tongue.use("en")
        hears[0] = False; s = new(); s.offer.clicked(True); until(lambda: len(jobs) == 2); jobs[1].over = 1
        check("no internet: it says so and offers it once more", until(lambda: told(s).get("yes") == "Noch einmal") and tongue.code == "en", told(s))
        s.offer.clicked(True); until(lambda: len(jobs) == 3); s.offer.clicked(False)
        check("English while it loads: called off for good", jobs[2].over == 1 and not told(s) and kept(s)["coming"] == "" and tongue.code == "en" and not told(new(s.home)))
        s = new(); s.offer.clicked(True); until(lambda: len(jobs) == 4); s.closed.set(); check("closed in the middle: it stops", until(lambda: jobs[3].over == 1))
        n = len(jobs); again = new(s.home); check("and the next start goes on with it, because he said yes", until(lambda: len(jobs) == n + 1) and "480 MB" in told(again)["text"]); again.closed.set()
        s = new(); s.offer.clicked(True); until(lambda: len(jobs) == n + 2); s.offer.begin(s.new); time.sleep(.3); check("a start that is tried again does not fetch it a second time", len(jobs) == n + 2, len(jobs))
        s.set(language="en"); check("he settles it in Settings while it loads: it stops, and the next start does not change his language", until(lambda: jobs[-1].over == 1) and kept(s)["coming"] == "", kept(s))
        on["ears"]["use"] = "off"; check("ears that he switched off: nothing is offered for them", not told(new()))
    finally:
        os.environ.pop("HF_HUB_OFFLINE", None); tongue.use("en")
        offer.windows, offer.model, offer.subprocess.Popen, app.Server.other_ears, app.parts.shown = real


def server():
    home, now, opened = Path(tempfile.mkdtemp()), dict(claude="out", chatgpt="out"), []
    accounts.state, accounts.start = lambda who: now[who], lambda who: opened.append(who) or True
    accounts.used = lambda s=None: ["chatgpt", "claude"]
    app.missing, app.Session = lambda *_: [], lambda *a: Fake(own=set(), host=Fake(addons={}), wake=Fake(use=lambda *a: None))
    setup, parts.NOW = parts.NOW, parts.read(said=dict(thinker=dict(use="chatgpt")))         # both are needed
    s, seen = app.Server(port=47799, logs=home / "data/calls"), []
    pushed = app.Server.push
    s.push = lambda **m: (seen.append(m), pushed(s, **m))
    import threading
    threading.Thread(target=s.prepare, daemon=True).start()
    last = lambda kind: next((m for m in reversed(seen) if m["t"] == kind), {})
    check("signed out: it says so and offers a click", until(lambda: last("broken").get("fix") == "chatgpt") and last("broken")["head"] == "Sign in to ChatGPT", last("broken"))
    check("  and that another one follows", last("broken")["why"] == "First of two, in its own window. Claude is next", last("broken"))
    s.sign_in("chatgpt"); s.sign_in("chatgpt"); s.sign_in("rm -rf"); time.sleep(.3)
    check("two clicks open one window, and nothing else can be opened", opened == ["chatgpt"], opened)
    now["chatgpt"] = "in"
    check("then the next one", until(lambda: last("broken").get("fix") == "claude"), last("broken"))
    now["claude"] = "in"
    check("signed in: it starts by itself", until(lambda: bool(last("ready"))), seen[-3:])
    check("a new PC gets the three things to try", last("ready").get("learned") == 0, last("ready"))
    s.push(t="result", status="error", ms=1, text="no"); check("a failure teaches nothing", s.learned == 0)
    for n in (1, 2, 3):
        s.push(t="result", status="done", ms=1, text="Done")
        check(f"after {n}", s.learned == n and last("learned")["n"] == n, last("learned"))
    n = len(seen); s.push(t="result", status="done", ms=1, text="Done"); check("and then never again", len(seen) == n + 1, seen[n:])
    check("also after a restart", app.Server(port=47799, logs=home / "data/calls").learned == 3)
    old = Path(tempfile.mkdtemp()); (old / "calls").mkdir(); (old / "calls/2026.jsonl").write_text("{}", "utf-8")
    check("somebody who made calls before is not taught", app.Server(port=47799, logs=old / "calls").learned == 3)
    now["chatgpt"] = "out"; opened.clear(); time.sleep(5.2); s.sign_in("chatgpt"); time.sleep(.2); now["chatgpt"] = "in"
    check("signed out later on: a click, and it notices when it is done", until(lambda: last("signed in").get("who") == "ChatGPT") and opened == ["chatgpt"], (opened, last("signed in")))
    parts.NOW = setup; SHOWN.extend(seen)


SHOWN = []             # every message of these starts, for translated()


class Kept(list):
    def append(self, m): SHOWN.append(m); super().append(m)


def translated():
    """What the bar said in all of these starts: a line that somebody new reads is there in each language."""
    s, seen, last, _ = rig([], {}, dict(brain=dict(use="api", key="NO_SUCH_KEY_HERE"))); s.pause = lambda n: s.closed.set(); s.prepare()
    for gone in ([("http://127.0.0.1:11434/v1", "127.0.0.1", 11434)], [("http://127.0.0.1:9/v1", "127.0.0.1", 9)], [("Claude", "api.anthropic.com", 443)]):
        for brain in ("local", "claude"):
            s, *_ = rig([], {}, dict(brain=dict(use=brain, model="x"))); app.missing = lambda *_, gone=gone: gone; s.pause = lambda n, s=s: s.closed.set(); s.prepare()
    for how in ("missing", "key", "out"):
        for getter in (None, "npm"):
            accounts.getter = lambda who, getter=getter: getter
            for who in accounts.NAMES: line, under, _ = accounts.words(who, how); SHOWN.append(dict(t="broken", head=line, why=under))
    lines = {x for m in SHOWN if m["t"] in ("broken", "failed") for x in (m.get("head"), m.get("why")) if x and not x.startswith("The brain took")}
    check("the starts said what they say", len(lines) > 20 and "Your key is missing" in lines, sorted(lines))
    for c in tongue.ALL:
        left = [x for x in lines if tongue.bar(x, c) == x or re.search(r"\b(Sign|press|type|Start|pick|Settings|again|for the voice)\b", tongue.bar(x, c))]
        check(f"{c}: all {len(lines)} of them are translated", not left, left)


class Window:
    """The window of a sign-in: open, until it is given a code."""
    code = None
    def poll(self): return self.code


def rig(use, now, setup, begins=None):
    """A start with stand-ins. Gives (server, what was pushed, the last of a kind, the windows that were opened)."""
    seen, windows = Kept(), []
    accounts.used, accounts.state = lambda s=None: use, lambda who: now[who]
    accounts.start = lambda who: windows.append(Window()) or windows[-1]
    app.missing, app.Session, parts.NOW = lambda *_: [], begins or (lambda *a: Fake(own=set(), spare=Fake(could=lambda *a: ""), host=Fake(addons={}), wake=Fake(use=lambda *a: None))), parts.read(said=setup)
    s = app.Server(port=47799, logs=Path(tempfile.mkdtemp()) / "data/calls"); s.push = lambda **m: seen.append(m)
    return s, seen, lambda kind: next((m for m in reversed(seen) if m["t"] == kind), {}), windows


def voice():
    """ChatGPT is only the voice: the rest starts without it."""
    import threading
    now = dict(claude="out", chatgpt="out"); s, seen, last, windows = rig(["chatgpt", "claude"], now, {})
    threading.Thread(target=s.prepare, daemon=True).start()
    check("what plans comes first, and he hears that the voice wants one too", until(lambda: last("broken").get("fix") == "claude") and last("broken")["why"].endswith("ChatGPT is next, for the voice"), last("broken"))
    s.sign_in("claude"); check("a click: it says where to look", until(lambda: "browser" in last("broken")["why"], 2), last("broken"))
    windows[0].code = 1; check("he closed that window: it says so at once", until(lambda: last("broken")["why"].startswith("It was not finished"), 2), last("broken"))
    s.sign_in("claude"); check("  and the button works again, at once", until(lambda: len(windows) == 2, 2), windows)
    until(lambda: "browser" in last("broken")["why"], 2); now["claude"] = "in"; t = time.time(); windows[1].code = 0
    check("done: it goes on at once, without ChatGPT", until(lambda: bool(last("ready")), 2), (time.time() - t, seen[-2:]))
    check("  he can type, and the button for the voice is there", until(lambda: last("failed").get("fix") == "chatgpt", 2) and "type" in last("failed")["why"] and seen.index(last("ready")) < seen.index(last("failed")) and len(last("failed")["why"]) <= 140, last("failed"))
    s.sign_in("chatgpt"); until(lambda: len(windows) == 3); time.sleep(.5); now["chatgpt"] = "in"; windows[2].code = 0
    check("  signed in for the voice: it says so", until(lambda: last("signed in").get("who") == "ChatGPT", 2), last("signed in"))
    now["chatgpt"] = "out"
    for how, getter in (("missing", None), ("missing", "npm"), ("key", None)):
        accounts.getter = lambda who: getter; seen.clear(); s.voiceless(how)
        check(f"  {how}, {getter or 'nothing to fetch it'}: a button only where it does something, and short enough", bool(last("failed").get("fix")) == bool(getter or how == "key") and len(last("failed")["why"]) <= 140, last("failed"))
    seen.clear(); accounts.state = lambda who: "in"; s.voiceless("out", .01); check("  nothing, if he signed in while something else was being read", not seen, seen)
    accounts.state = lambda who: "out"
    import silent
    for name, on, setup in (("silent", True, {}), ("another voice", False, dict(voice=dict(use="none")))):
        silent.on, parts.NOW = on, parts.read(said=setup); seen.clear(); s.voiceless("out"); check(f"  nothing about a voice either, if he chose {name} while the rest was starting", not seen, seen)
    silent.on = False
    now = dict(chatgpt="out"); s, seen, last, windows = rig(["chatgpt"], now, dict(brain=dict(use="chatgpt")))
    threading.Thread(target=s.prepare, daemon=True).start(); until(lambda: last("broken")); time.sleep(.3); accounts.used = lambda s=None: []; parts.NOW = parts.read(said={}); t = time.time()
    check("he chooses something else instead: it goes on at once", until(lambda: bool(last("ready")), 1.5), (time.time() - t, seen))


def refused():
    """The sign-in looks good and is not: only the start itself finds out. It used to stay there for good."""
    now, tries = dict(claude="in"), []
    def begins(*a):
        tries.append(1)
        if len(tries) == 1: raise RuntimeError("Claude is signed out on this PC. Sign in to Claude Code, then ask me again.")
        return Fake(own=set(), host=Fake(addons={}), wake=Fake(use=lambda *a: None))
    s, seen, last, windows = rig(["claude"], now, dict(voice=dict(use="none")), begins)
    def begin():
        try: s.prepare()
        except Exception as e: s.failed(e, begin)
    begin(); check("signed out after all: the button for it", last("broken").get("fix") == "claude" and last("broken")["head"] == "Sign in to Claude", last("broken"))
    s.sign_in("claude"); until(lambda: windows); time.sleep(1); check("it still looks signed in: that alone starts nothing", len(tries) == 1 and not last("ready"), tries)
    windows[0].code = 0; check("once that window is done it starts again by itself", until(lambda: bool(last("ready")), 3) and len(tries) == 2, (tries, seen[-2:]))
    check("  the bar says that it wakes up, and has no button to sign in once more", [m["t"] for m in seen if m["t"] in ("warming", "ready")][-2:] == ["warming", "ready"], seen[-3:])
    s.failed(RuntimeError("The brain took too long to start."), begin); check("other trouble keeps its words, and no button that does not help", "fix" not in last("broken") and last("broken")["why"] == "The model took too long" and last("broken")["again"], last("broken"))
    accounts.start = lambda who: (_ for _ in ()).throw(OSError("blocked")); s.signing.clear(); s.sign_in("claude"); check("it cannot be opened: he is told", until(lambda: "did not open" in last("broken")["why"], 2), last("broken"))
    n = len(seen); s.sign_in("claude"); check("  and another click tries again at once", until(lambda: len(seen) > n, 2), seen[n:])
    s.stuck, s.session = None, Fake(); s.signing.clear(); s.sign_in("claude"); check("  told as well when TerpPilot is up already", until(lambda: "did not open" in (last("note") or {}).get("text", ""), 2), seen[-2:]); s.session = None


def crossed():
    """The start and the sign-in window do not wait for each other."""
    now, tries, hold = dict(claude="out"), [], threading.Event()
    def begins(*a):
        tries.append(1)
        if len(tries) == 1: hold.wait(5); raise RuntimeError("Claude is signed out on this PC. Sign in to Claude Code, then ask me again.")
        return Fake(own=set(), host=Fake(addons={}), wake=Fake(use=lambda *a: None))
    s, seen, last, windows = rig(["claude"], now, dict(voice=dict(use="none")), begins)
    def begin():
        try: s.prepare()
        except Exception as e: s.failed(e, begin)
    threading.Thread(target=begin, daemon=True).start(); until(lambda: last("broken")); s.sign_in("claude"); until(lambda: windows); now["claude"] = "in"
    check("signed in: while the rest is starting the button is gone", until(lambda: tries, 5) and seen[-1]["t"] == "warming", seen[-2:])
    hold.set()
    check("that start failed while the window was still open: he is signed in, so it starts again", until(lambda: bool(last("ready")), 3) and len(tries) == 2, (tries, seen[-2:]))
    s.stuck, windows[:] = begin, []; s.signing.clear(); now["claude"] = "out"; s.session = None; s.sign_in("claude"); until(lambda: windows); windows[0].code = 0
    check("the window ends well and nobody is signed in: he can go on from there", until(lambda: last("broken")["why"].startswith("It was not finished"), 3), last("broken"))
    s, seen, last, windows = rig(["claude"], now, dict(voice=dict(use="none"))); hold.clear()
    app.Session = lambda *a: hold.wait(5) and Fake(own=set(), host=Fake(addons={}), wake=Fake(use=lambda *a: None))
    threading.Thread(target=s.prepare, daemon=True).start(); until(lambda: last("broken")); s.sign_in("claude"); until(lambda: windows); now["claude"] = "in"; until(lambda: last("warming"), 5)
    windows[0].code = 1; time.sleep(.6); check("signed in, and he closed that window himself: nothing says that it was not finished", not s.under["claude"], s.under); hold.set()
    was_plan, plan = accounts.claude_plan, ["metered"]
    accounts.claude_plan = lambda: plan[0]
    try:
        s, seen, last, windows = rig(["claude"], dict(claude="in"), dict(brain=dict(use="claude", plan_only=True), voice=dict(use="none")))
        s.session = Fake(); s.sign_in("claude"); until(lambda: windows); time.sleep(.4); plan[0] = "in"
        check("plan_only metered sign-in completes as soon as the subscription is active", until(lambda: last("signed in").get("who") == "Claude", 3), seen[-2:])
        s.closed.set()
        s, seen, last, windows = rig(["claude"], dict(claude="in"), dict(brain=dict(use="claude", plan_only=True), voice=dict(use="none")))
        s.stuck = lambda: None; plan[0] = "metered"; s.sign_in("claude"); until(lambda: windows); time.sleep(.4); windows[0].code = 0
        check("plan_only sign-in that ends still metered tells the user it was not finished", until(lambda: last("broken").get("why", "").startswith("It was not finished"), 3), last("broken"))
        s.closed.set()
        for change in ("closed", "replaced", "metered", "override"):
            s, seen, last, windows = rig(["claude"], dict(claude="in"), dict(brain=dict(use="claude", plan_only=True), voice=dict(use="none")))
            s.session = Fake()
            def check_plan():
                if change == "closed":
                    s.closed.set()
                elif change == "replaced":
                    s.signing["claude"] = 1
                return "in" if change in ("closed", "replaced") else change
            accounts.claude_plan = check_plan
            def opened(who):
                return Fake(poll=lambda: 0)
            # Run the polling callback synchronously to exercise a close or
            # replacement during the plan check without relying on a sleep.
            from unittest.mock import patch
            with patch.object(accounts, "start", opened), patch.object(app, "threading", Fake(Thread=lambda target, **kw: Fake(start=target))):
                s.sign_in("claude")
            check("a late or unsuccessful sign-in never claims success: " + change, not last("signed in"), seen[-2:])
            if change in ("metered", "override"):
                check("the running bar sees the sign-in failure: " + change, ("settings" if change == "override" else "not finished") in last("note").get("text", ""), seen[-2:])
            s.closed.set()
    finally:
        accounts.claude_plan = was_plan


def no_way():
    """The internet, or what of it can be seen from here."""
    away, own = ("Claude", "api.anthropic.com", 443), ("127.0.0.1:9", "127.0.0.1", 9); 
    s, seen, last, _ = rig([], {}, dict(brain=dict(use="claude"), voice=dict(use="none"))); app.missing = lambda *_: [away]; s.prepare()
    check("no internet: it starts all the same, and says what has to wait", bool(last("ready")) and not last("broken") and "Claude does not answer" in last("note").get("text", ""), seen)
    real, app.line.socket.create_connection = app.line.socket.create_connection, lambda *a, **k: (_ for _ in ()).throw(TimeoutError()); s.session.limited = Fake(nudge=threading.Event())
    early = app.line.reaches(*away[1:]); s.sign_in("anyway"); check("  a click on Try anyway: nothing here says any more that there is no way, and the model is looked for at once", not early and s.session.limited.nudge.is_set() and app.line.reaches(*away[1:]) and not app.line.reaches("127.0.0.1", 9, .2), early)
    app.line.sees([away]); check("  while none can be seen from here that stays, also when everything runs", app.line.blind)
    look, app.line.outside = app.line.outside, lambda *a: True; app.line.sees([own]); still = app.line.blind; app.line.sees([own, away]); app.line.outside = look; check("  and once one is seen it waits for the internet again, as ever", still and not app.line.blind)
    app.line.socket.create_connection, app.line.blind = real, False
    look, app.line.outside = app.line.outside, lambda *a: True; app.line.blind = True; app.missing = lambda *_: []; s, seen, last, _ = rig([], {}, dict(brain=dict(use="claude"), voice=dict(use="none"))); s.prepare()
    check("  that look is taken as soon as everything runs", bool(last("ready")) and until(lambda: not app.line.blind, 5)); app.line.outside, app.line.blind = look, False
    s, seen, last, _ = rig([], {}, dict(brain=dict(use="local", model="m", address="http://127.0.0.1:9/v1"), thinker=dict(use="claude"), voice=dict(use="chatgpt"))); app.missing = lambda *_: [away, parts.VOICE]; s.prepare()
    check("the model that plans is on this PC: no internet for the rest does not hold it up either", bool(last("ready")) and not last("broken") and "no live voice" in last("note")["text"] or "live voice does too" in last("note")["text"], seen)
    for why, passes in ((whynot.of_plan("certificate", "Claude"), True), ("Claude cannot be reached.", True), ("Your network wants you to sign in first. Do that in the browser, then ask me again.", True), ("The brain took too long to start.", False)):
        s, seen, last, _ = rig([], {}, {}); tries = []; again = lambda: tries.append(1); s.closed = Fake(wait=lambda t: False, is_set=lambda: False); s.failed(RuntimeError(why), again); time.sleep(.2)
        check(f"it could not start: {why[:30]}: {'tried again by itself' if passes else 'left alone'}", tries == [1] * passes and next(m for m in seen if m["t"] == "broken").get("fix") == ("again" if passes else None) and ("date and time" in last("broken").get("head", "")) == ("date and time" in why), (tries, seen))
    s, seen, last, _ = rig([], {}, {}); tries = []; again = lambda: tries.append(1); s.failed(RuntimeError("Claude cannot be reached."), again); s.sign_in("again"); s.sign_in("again"); time.sleep(.2); check("  or at once with a click, and two clicks are one", tries == [1], tries); s.closed.set()


def other_plan():
    """What was asked ahead was about the brain he had chosen before."""
    now, key = dict(claude="out"), parts.key; s, seen, last, windows = rig([], now, dict(brain=dict(use="api"), voice=dict(use="none")))
    accounts.used = lambda s=None: [x for x in [parts.now()["brain"]["use"]] if x in accounts.NAMES]; parts.key = lambda *a, **k: ""; s.ahead(); [f.result() for f in s.first.values()]
    threading.Thread(target=s.prepare, daemon=True).start(); until(lambda: last("broken")); parts.NOW = parts.read(said=dict(voice=dict(use="none")))
    check("no key, so he takes his plan instead: that sign-in is asked for", until(lambda: last("broken").get("fix") == "claude" or last("ready"), 4) and not last("ready"), seen[-2:]); s.closed.set(); parts.key = key


def names():
    """The bar knows the keys before anything waits: they are the way to the sign-in for somebody without a mouse."""
    s, seen, *_ = rig([], {}, {}); s.run = s.ahead = lambda: None; s.pressed = lambda: None; s.socket = object(); window = Fake(pid=0, poll=lambda: None)
    s.prepare = lambda pid: (s.push(t="broken", why="Your key is missing", waiting=True), s.closed.set())
    had = app.shell, app.film, app.access.Watch, app.native.ahead, app.pc.player.glance, app.subprocess.run, os._exit
    app.shell, app.film, app.access.Watch, app.native.ahead, app.pc.player.glance, app.subprocess.run, os._exit = lambda *a, **k: window, lambda now: now, lambda *a: Fake(start=lambda: None), lambda: None, lambda *a: None, lambda *a, **k: None, lambda code: None
    try: app.main(s, Path(tempfile.mkdtemp()))
    finally: app.shell, app.film, app.access.Watch, app.native.ahead, app.pc.player.glance, app.subprocess.run, os._exit = had
    check("the names of the keys come before what it waits for", [m["t"] for m in seen if m["t"] in ("key", "broken")] == ["key", "broken"], [m["t"] for m in seen])


def failures():
    """What goes wrong at the start or with a call: what he reads, and the button that helps."""
    s, seen, ran, launch = app.Server(port=47799, logs=Path(tempfile.mkdtemp()) / "data/calls"), [], [], app.native.launch
    s.push = lambda **m: seen.append(m); app.native.launch = ran.append
    try:
        s.asks(dict(t="microphone", page="ms-settings:about", to="https://example.com")); check("the bar can have one page of Windows opened, whatever the message says", until(lambda: ran) and ran == ["ms-settings:privacy-microphone"], ran)
    finally: app.native.launch = launch
    tried = []; s.asks(dict(t="retry")); s.stuck = lambda: tried.append(1); s.asks(dict(t="retry")); s.asks(dict(t="retry")); check("Try again starts once, and only what is stuck", until(lambda: tried) and tried == [1] and [m["t"] for m in seen] == ["warming"], (tried, seen))
    gone = app.unstarted(FileNotFoundError(2, "No such file", str(Path("models") / "model.bin"))); check("a missing file: its name first, the folder only with the mouse", gone["why"].startswith("model.bin is missing.") and "models" not in gone["why"] and gone["more"].endswith("models") and gone["again"], gone)
    odd = app.unstarted(KeyError("brain")); check("what Python says is not the first thing he reads", "brain" not in odd["why"] and "KeyError" in odd["more"], odd)
    for e, fix in ((RuntimeError(app.brains.plainly(RuntimeError("oauth token expired"))), "claude"), (RuntimeError(app.chatgpt.OUT), "chatgpt")): check(f"signed out at the start: Sign in, {fix}", app.unstarted(e).get("fix") == fix, app.unstarted(e))
    for raw, key in (("401 Unauthorized", "fix"), (app.chatgpt.BILLED, "fix"), ("429 rate limit", "page"), ("the codex app is not installed", "page"), ("Codex still offers tools to its own agent: x", "page"), (app.EARS, "page")):
        why = app.plainly(RuntimeError(raw)); check(f"a call that fails has its button: {raw[:30]}", key in app.helps(why) and app.plainly(RuntimeError(why)) == why, why)
    check("what a program says to a program is not shown", app.plainly(RuntimeError("account/read: no answer")) == app.plainly(OSError(2, "x")) == calls.FAILED, app.plainly(RuntimeError("account/read: no answer")))


says()
deferred_plan()
linked_api()
billed()
names()
language()
server()
voice()
refused()
crossed()
other_plan()
no_way()
translated()
failures()
print(f"{good}/{good + bad}", flush=True)
os._exit(bool(bad))
