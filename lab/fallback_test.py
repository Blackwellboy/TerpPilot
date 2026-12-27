"""His plan is used up in the middle of a request: another brain he has goes on with it, after his yes and never without. The real session, with stand-ins for Claude Code and for a model server.

    python lab/fallback_test.py [part ...]        parts: words places pictures yes no resets think key gone back page slept others
"""
import datetime as dt
import json, os, sys, tempfile, threading, time
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HOME = Path(tempfile.mkdtemp(prefix="fallback-", dir=os.environ.get("TERPPILOT_OUT") or None)); os.environ["TERPPILOT_SETUP"] = str(HOME / "setup.toml")
for k in ("ANTHROPIC_API_KEY", "PRACTICE_KEY"): os.environ.pop(k, None)
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import soak_test as soak
import accounts, brain, fallback, line, meter, parts
from soak_test import TWO, ask, check, got, how, later, session, texts, until
LIMIT = "You've hit your limit · resets 3pm (Europe/Berlin)"
near, STATE, asked = parts.where, dict(claude="in", chatgpt="out"), []
parts.where = lambda m: near(m) if m["use"] in ("claude", "chatgpt") else (f"127.0.0.1:{M.port}", "127.0.0.1", M.port)
accounts.state = lambda who, *, plan=False: STATE[who]


class Model(ThreadingHTTPServer):
    """A model server: it leaves out the steps that it is told have run, as the stand-in for Claude does."""
    port, steps, on = property(lambda m: m.server_address[1]), [], True
    def __init__(m): super().__init__(("127.0.0.1", 0), Answer); m.asked = []; threading.Thread(target=m.serve_forever, daemon=True).start()


class Answer(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.give(json.dumps(dict(data=[dict(id="big-model"), dict(id="other")] if M.on else [])), "application/json")
    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); text = m["messages"][-1]["content"] if "messages" in m else ""; M.asked += [text] * bool(text)          # else a question about the server itself, which this one does not know
        if not M.on or not text: self.send_response(500); self.end_headers(); return
        steps = M.steps[1:] if "already ran" in text else M.steps
        said = '{"do":"look"}' if "Warm up" in text else "\n".join(map(json.dumps, steps or [dict(do="answer", say="Fine at home.")]))
        self.give("".join("data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="big-model", choices=[dict(index=0, delta=d, finish_reason=why)])) + "\n\n" for d, why in ((dict(role="assistant", content=said), None), ({}, "stop"))) + "data: [DONE]\n\n", "text/event-stream")
    def give(self, text, kind): self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(text.encode()))); self.end_headers(); self.wfile.write(text.encode())
M = Model()


def has(**known): (HOME / "choices.json").write_text(json.dumps(known), "utf-8")
def own(): return {"at x": dict(use="local", address=f"http://127.0.0.1:{M.port}/v1", model="big-model")}
def begin(yes, **known):
    """A session with these brains set up. yes: his answer to the card. What it asked is in `asked`."""
    asked.clear(); M.asked.clear(); M.on, M.steps = True, []; has(**(known or own())); meter.book.ends.clear(); s = session(); ask_him = s.ask_him
    def card(what, chosen, *a, **k):
        asked.append((what, chosen, (k.get("lent") or {}).get("ask") or "")); threading.Thread(target=lambda: until(lambda: s.pending) and yes is not None and s.answer(yes, "click"), daemon=True).start(); return ask_him(what, chosen, *a, **k)
    s.ask_him = card; return s
def halfway(s):
    """The first step runs, and then Claude says that the plan is used up."""
    how(steps=TWO, claude="half"); r = later(s, "remember one and two"); until(lambda: s.notes.all()[-1:] == ["one"]); how(steps=TWO, claude="limit"); return r(40)


def words():
    yes = [LIMIT, "Claude AI usage limit reached|1766700000", "You're out of extra usage · resets 3pm", "You’ve hit your weekly limit · resets Dec 28 at 3pm", "5-hour limit reached ∙ resets 3pm", "You've hit your Opus limit · resets 3pm"]
    no = ["API Error: 429 Too many requests", "API Error: 529 Overloaded", "Context limit reached · /compact or /clear to continue", "Credit balance is too low", "rate_limit_error: This request would exceed your organization's rate limit", "Not logged in · Please run /login",
          "Unable to connect to API", "prompt is too long", "claude exited: ", "You have reached your specified API usage limits", "You've hit your rate limit", "You've reached your maximum context limit", "You've hit your API rate limit", "Tool said: You've hit your limit"]
    for x in yes: check(f"the plan is used up: {x}", fallback.used_up(RuntimeError(x), "claude"))
    for x in no: check(f"an ordinary error: {x}", not fallback.used_up(RuntimeError(x), "claude"))
    codex = RuntimeError(str(dict(message="You've hit your usage limit. Try again at 3:05 PM.", codexErrorInfo="usageLimitExceeded")))
    check("the same for ChatGPT", fallback.used_up(codex, "chatgpt") and not any(fallback.used_up(RuntimeError(x), "chatgpt") for x in ("{'message': 'stream error', 'codexErrorInfo': 'serverOverloaded'}", "429 Too Many Requests")))
    check("a key or a model at home has no plan, and a refusal is no limit", not any(fallback.used_up(RuntimeError(LIMIT), u) for u in ("api", "local")) and not fallback.used_up(brain.Refused(LIMIT), "claude") and not fallback.used_up(line.Down(LIMIT), "claude"))
    at = lambda *a: time.mktime((*a, 0, 0, 0, -1)); noon = at(2026, 12, 25, 12, 0); meter.book.ends.clear(); meter.book.plans.clear()
    for text, want in ((LIMIT, at(2026, 12, 25, 15, 0)), ("resets 9:30am", at(2026, 12, 26, 9, 30)), ("resets 11:55am", at(2026, 12, 25, 11, 55)), ("resets Jan 2 at 3pm", at(2027, 1, 2, 15, 0)), ("Try again at Dec 28th, 2026 3:05 PM.", at(2026, 12, 28, 15, 5)), ("no time", 0), ("resets Feb 31 at 3pm", 0), ("reached|1798300000", 1798300000)):
        check(f"when it starts again: {text}", fallback.until(RuntimeError(text), "claude", noon) == want, fallback.until(RuntimeError(text), "claude", noon))
    meter.book.claude(dict(status="rejected", rateLimitType="five_hour", resetsAt=noon + 99)); check("what the service itself says counts first", fallback.until(RuntimeError(LIMIT), "claude", noon) == noon + 99); meter.book.ends.clear()


def places():
    spare = fallback.Spare(None); parts.NOW = parts.read("none"); at = time.time() + 60
    say = lambda m: spare.question("claude", at, parts.mind(dict(m), 0, parts.FILE)); here = say(own()["at x"]); gpt = say(dict(use="chatgpt"))
    check("a model at home: the question says until when, and no company", here[0] == "Go on with your own model" and "used up until" in here[2] and here[2].endswith("Go on with your own model?") and " go to " not in here[2], here)
    check("the other plan: who gets his words now, on the card and aloud", all("go to OpenAI" in x for x in gpt[1:]) and "money" not in gpt[1], gpt)
    where, parts.where = parts.where, near; key = say(dict(use="api", address="https://openrouter.ai/api/v1", key="PRACTICE_KEY", model="m")); same = say(dict(use="api")); parts.where = where
    check("a key: who gets them, and that it costs money", all("OpenRouter" in x and "money" in x for x in key[1:]), key); check("a key for the same company: only the money", "money" in same[1] and " go to " not in same[1], same)
    cloud = say(dict(use="local", model="big:cloud")); check("Ollama's cloud is not at home", "Ollama's cloud" in cloud[0] and "go to Ollama's cloud" in cloud[2], cloud)
    has(a=dict(use="api", address="https://openrouter.ai/api/v1", key="PRACTICE_KEY", model="m"), **own()); check("at home comes first, a key last", [m["use"] for m in fallback.known(parts.now())] == ["local", "claude", "chatgpt", "api"], fallback.known(parts.now()))
    has(a=dict(use="nonsense"), b=dict(use="local")); check("nonsense in the file is passed over", {m["use"] for m in fallback.known(parts.now())} == {"claude", "chatgpt"})
    os.environ["ANTHROPIC_API_KEY"] = "practice"; check("Claude Code that would bill a key is never offered as his plan", not fallback.answers(dict(use="claude"))); del os.environ["ANTHROPIC_API_KEY"]
    # Even a previously used CLI account is offered as a subscription here.
    for history in ({}, {"old": dict(use="claude", plan_only=False)}):
        has(**history)
        saved = dict(use="claude", model="custom")
        candidate = next(m for m in fallback.known(dict(thinker=saved)) if m["use"] == "claude")
        check("subscription stays guarded during launch and retries",
              candidate.get("plan_only") is True and parts.thinks({}, candidate, parts.FILE).get("plan_only") is True
              and "plan_only" not in saved)
        with patch("welcome.override", return_value=""):
            for status in ("in", "key", "unknown", "out"):
                with patch.object(accounts, "state", return_value=status) as probe:
                    check(f"a Claude plan must be verified before the offer ({status})",
                          fallback.answers(candidate) == (status == "in") and probe.call_args.kwargs == {"plan": True})
        with patch("welcome.override", return_value="custom route"), patch.object(accounts, "state") as probe:
            check("separate Claude routing is never offered as a subscription", not fallback.answers(candidate) and not probe.called)


def pictures():
    """A yes to the temporary provider cannot change either role's picture setting."""
    from types import SimpleNamespace as Fake
    from unittest.mock import Mock

    def model(*args):
        wire = Mock(return_value=dict(text="ok"))
        return Fake(ask=wire, wire=wire, close=Mock())

    def attempt(setup, standin, role="brain", change=None, starting=None):
        parts.NOW = parts.read(said=setup)
        candidate = parts.mind(dict(standin), 0, parts.FILE)
        approve = Mock(side_effect=lambda *a, **k: (change() if change else None) or True)
        built = []
        def start(new):
            built.append(brain.make("brain", "test", setup=new))
            if starting:
                starting()
            return built[-1]
        session = Fake(terppilot=Fake(guest=False, halted=False), wanted=approve, new_brain=start, push=Mock(), log=Mock())
        spare = fallback.Spare(session)
        spare.home = {}                         # no timer in this test
        spare.use = Mock(side_effect=lambda new: setattr(parts, "NOW", new))
        with patch.object(fallback, "known", return_value=[candidate]):
            result = spare.offer(RuntimeError(LIMIT), role)
        return result, approve.call_args, built, spare.use

    book = Mock()
    book.ask.side_effect = lambda *a: Fake(out=[], first=None)
    with (patch.object(parts, "NOW", None), patch.object(parts, "where", near),
          patch.object(parts, "redirected", return_value=("", "")),
          patch.object(fallback, "answers", return_value=True), patch.object(fallback, "until", return_value=0),
          patch.object(brain, "made", side_effect=model), patch.object(brain.sent, "BOOK", book),
          patch.object(brain.line, "guard", lambda b, _: b), patch.object(brain.meter, "watch", lambda b, _: b)):
        api = dict(use="api", maker="anthropic")
        for label, plan, hard, other, expected in (
            ("same provider, paid API", False, {}, api, (False, False)),
            ("another plan", False, {}, dict(use="chatgpt"), (False, False)),
            ("thinker separately allowed", False, dict(sees=True), dict(use="chatgpt"), (False, True)),
            ("thinker separately refused", True, dict(sees=False), api, (True, False)),
            ("stand-in cannot see", True, {}, dict(use="chatgpt", sees=False), (False, False)),
        ):
            setup = dict(brain=dict(use="claude", sees=plan), thinker=hard)
            planner, question, _, _ = attempt(setup, other)
            for role, b, enabled in zip(("brain", "thinker"), (planner, brain.make("thinker", "test")), expected):
                b.ask("Read this", picture="dummy")
                sent = b.wire.call_args.args[2]
                check(label + " on " + role, b.sees is enabled and sent == book.ask.call_args.args[2] == ("dummy" if enabled else None))
            spoken, written = question.kwargs["ask"], question.args[1]
            check(label + " disclosed on the card and aloud",
                  all(("picture" in x) == (other != api and any(expected)) for x in (spoken, written)), question)
            check(label + " leaves the saved setup alone", parts.read(said=setup)["brain"]["sees"] is plan)

        setup = dict(brain=dict(use="chatgpt"), thinker=dict(use="claude", sees=False))
        result, _, built, _ = attempt(setup, api, "thinker")
        check("only the exhausted thinker moves", result is True and not built and parts.now()["brain"]["use"] == "chatgpt"
              and parts.now()["thinker"]["use"] == "api" and not parts.now()["thinker"]["sees"])
        setup = dict(brain=dict(use="claude"))
        refuse = lambda: parts.now()["brain"].update(sees=False)
        result, _, built, switch = attempt(setup, api, change=refuse)
        check("the picture setting changed on the card", result is None and not built and not switch.called)
        def reroute():
            parts.redirected.return_value = ("ANTHROPIC_BASE_URL", "https://other.invalid")
        result, _, built, switch = attempt(setup, api, change=reroute)
        check("a new API destination needs its own approval", result is None and not built and not switch.called)
        parts.redirected.return_value = ("", "")
        changed = lambda: setattr(parts, "NOW", parts.read(said=dict(brain=dict(use="chatgpt"))))
        result, _, built, switch = attempt(setup, api, starting=changed)
        check("a new selection during startup wins", result is None and not switch.called and built[0].close.called
              and parts.now()["brain"]["use"] == "chatgpt")


def yes():
    s = begin(True); M.steps = TWO
    # The plan in this example has a genuine future reset, even when run just after 3pm.
    tomorrow = dt.datetime.now() + dt.timedelta(days=1)
    meter.book.ends[accounts.NAMES["claude"]] = tomorrow.replace(hour=15, minute=0, second=0, microsecond=0).timestamp()
    r = halfway(s); first = next((t for t in M.asked if "Warm up" not in t), "")
    check("after a yes the same request is finished by his own model", r and r[1] == "Both are written down.", r); check("no step ran twice", s.notes.all() == ["one", "two"], s.notes.all())
    check("he was asked once, until when", len(asked) == 1 and "3:00 PM" in asked[0][2], asked); check("the model knew the request and what had run", "remember one and two" in first and "already ran" in first, first[:300])
    check("a model at home gets the second look at its steps", s.terppilot.brain.careful); n = len(got("claude")); M.steps = []; r = ask(s, "and now?")
    check("the next request goes there without a question, and nothing to Claude", r[1] == "Fine at home." and len(asked) == 1 and len(got("claude")) == n, (r, asked)); check("what it says about where his words go is true now", "Anthropic" not in parts.leaves() and parts.now()["thinker"]["use"] == "local", parts.leaves())
    parts.NOW["addons"] = {}; check("background agents are still there, and it still says that they ask Claude", "workers" in parts.addons(["workers"]) and "background agents" in parts.leaves() and "Anthropic" in parts.leaves() and not parts.stays(), parts.leaves())
    check("the setup file was not touched", not parts.FILE.exists()); return s


def no():
    s = begin(False); r = halfway(s); check("after a no it ends as it always did", r and r[0] == "error" and "resets 3pm" in r[1], r); check("and the model got nothing", not M.asked, M.asked)
    r = ask(s, "again"); check("he is not asked twice about the same limit", len(asked) == 1 and "resets 3pm" in r[1], (asked, r)); check("the choice is as it was", parts.now()["brain"]["use"] == "claude"); s.close()
    s = begin(True); how(claude="dies"); ask(s); how(claude="out"); ask(s); check("a brain that breaks or is signed out is no used-up plan: no question", not asked and not M.asked, asked); how()
    s.close(); s = begin(None); how(claude="limit"); r = later(s, "wait"); until(lambda: s.pending); s.stop(); r = r(10); check("Stop at the question: stopped, and nothing went anywhere", r and r[0] == "stopped" and not M.asked, r); return s


def resets():
    """Do not ask twice if the reset passed before or during the question."""
    s = begin(False)
    reset = dt.datetime(2026, 12, 25, 15).timestamp()
    with patch.object(fallback, "time", wraps=time) as clock:
        for offset, delay in ((-60, 0), (-60, 30), (0, 0), (120, 0), (120, 60), (-1, 2)):
            clock.time.return_value = reset + offset
            questions = []
            def decline(what, item, **kw):
                questions.append(item)
                clock.time.return_value += delay
                return False
            s.wanted = decline
            spare = fallback.Spare(s)
            spare.offer(RuntimeError(LIMIT))
            spare.offer(RuntimeError(LIMIT))
            check(f"one question for a refusal at {offset:+d}s, after {delay}s", len(questions) == 1, questions)
            check("only a future reset is announced", questions and ("3:00 PM" in questions[0]) == (offset < 0), questions)
            quiet = reset if offset + delay < 0 else clock.time() + fallback.QUIET
            check("a real reset ends the refusal, a stale one gets a quiet period", spare.quiet.get("claude") == quiet, spare.quiet)
            clock.time.return_value = quiet - 1
            spare.offer(RuntimeError(LIMIT))
            check("reading the card does not spend the quiet period", len(questions) == 1, questions)
            clock.time.return_value = quiet + 1
            spare.offer(RuntimeError(LIMIT))
            check("a new limit can be offered after that", len(questions) == 2, questions)
    check("declining never changed the provider", not M.asked and parts.now()["brain"]["use"] == "claude")
    return s


def think():
    """Only the hard question meets the limit: a stronger model can have one of its own."""
    s = begin(True); how(steps=[dict(do="think", needs="")]); until(lambda: s.thinker, 5); s.thinker.ask = lambda *a, **k: (_ for _ in ()).throw(RuntimeError(LIMIT)); r = ask(s, "why is the sky blue")
    check("the thinker's plan is used up: after a yes the other one answers", len(asked) == 1 and "Fine at home" in r[1] and parts.now()["thinker"]["use"] == "local", (asked, r)); check("and it plans from now on as well, with one planner left", s.terppilot.brain.name == "big-model" and ask(s, "next")[1] == "Fine at home."); return s


def key():
    paid = dict(k=dict(use="api", maker="openai", address=f"http://127.0.0.1:{M.port}/v1", key="PRACTICE_KEY", model="big-model")); s = begin(False, **paid); how(claude="limit"); r = ask(s)
    check("a key that is not set is not offered", not asked and "resets 3pm" in r[1], asked); s.close(); os.environ["PRACTICE_KEY"] = "practice"; s = begin(False, **paid); how(claude="limit"); ask(s)
    check("a paid key is never used without his yes", len(asked) == 1 and "money" in asked[0][2] and not M.asked, (asked, M.asked)); s.close(); s = begin(True, **paid); how(claude="limit"); r = ask(s)
    check("and with it, it is", r[1] == "Fine at home." and len(asked) == 1, (r, asked)); del os.environ["PRACTICE_KEY"]; return s


def gone():
    s = begin(True); M.on = False; how(claude="limit"); r = ask(s); check("a model that does not answer is not offered", not asked and "resets 3pm" in r[1], (asked, r)); s.close()
    s = begin(True); answers = fallback.answers; fallback.answers = lambda m: m["use"] == "local"; M.on = False; how(claude="limit"); r = ask(s); fallback.answers = answers
    check("it breaks when it is to start: both are said, and Claude stays the choice", "used up" in r[1] and "your own model did not start" in r[1] and parts.now()["brain"]["use"] == "claude" and s.standin.home is None, r); how(); check("and the next request works", ask(s)[1] == "Fine."); return s


def back():
    s = begin(True); how(claude="limit"); ask(s, "one"); check("the other one stands in", s.standin.home and parts.now()["brain"]["use"] == "local"); s.standin.close(); time.sleep(1.2); was = fallback.AGAIN; wait, fallback.until, fallback.AGAIN = fallback.until, lambda *a: 0, .5
    s.standin.over = threading.Event(); s.standin.full["claude"] = time.time() - 60; n = len(got("claude")); threading.Thread(target=s.standin.back, args=(s.standin.home,), daemon=True).start()
    until(lambda: len(got("claude")) > n); time.sleep(.5); check("still used up when it looks: the other one stays", parts.now()["brain"]["use"] == "local" and s.standin.home)
    meter.book.ends.clear(); how(); s.active = "a request"; time.sleep(2); check("never in the middle of a request", s.standin.home); s.active = None
    check("the plan starts again: back to Claude, and the bar says so", until(lambda: parts.now()["brain"]["use"] == "claude") and until(lambda: any("plan is back" in x for x in texts("note"))) and s.standin.home is None, texts("note"))
    fallback.AGAIN, fallback.until = was, wait; n = len(M.asked); check("the next request is Claude's", ask(s, "two")[1] == "Fine." and len(M.asked) == n); how(claude="limit"); ask(s, "three"); check("a new limit is a new question", len(asked) == 2, asked); return s


def page():
    s = begin(True); how(claude="limit"); ask(s); mine, was = parts.now(), dict(brain=dict(use="claude")); said = {**was, "voice": dict(use="none", speed=120)}
    new = s.standin.keep(parts.read(said=said), was, said); check("he changes the voice meanwhile: the one that stands in stays", new["brain"] == mine["brain"] and new["voice"]["speed"] == 120); s.standin.chosen(was, said); check("and it still goes back later", s.standin.home)
    check("he chooses Claude himself: that holds", s.standin.keep(parts.read(said=was), was, was)["brain"]["use"] == "claude"); s.standin.chosen(was, dict(brain=own()["at x"])); check("he chooses a brain himself: nothing changes it back later", s.standin.home is None); return s


def slept():
    """The old planner or thinker had ended, as after a sleep: only the new one hears that the plan is used up."""
    s = begin(True); how(steps=TWO); s.terppilot.brain.kill(); until(s.terppilot.brain.gone); how(claude="limit"); r = ask(s, "after a sleep")
    check("a planner that has to start anew meets the limit: he is asked, and the request goes on", len(asked) == 1 and r[1] == "Fine at home.", (asked, r)); s.close()
    s = begin(False); s.terppilot.brain.kill(); until(s.terppilot.brain.gone); how(claude="limit"); r = ask(s); check("and after a no it says why, and nothing went anywhere", len(asked) == 1 and "resets 3pm" in r[1] and not M.asked, (asked, r)); s.close()
    s = begin(True); how(steps=[dict(do="think", needs="")]); until(lambda: s.thinker, 5); s.thinker.kill(); until(s.thinker.gone); s.new_thinker, real = lambda setup=None: (_ for _ in ()).throw(RuntimeError(LIMIT)) if parts.now()["thinker"]["use"] == "claude" else real(setup), s.new_thinker
    r = ask(s, "why is the sky blue"); check("the same for the thinker", len(asked) == 1 and "Fine at home" in r[1], (asked, r)); return s


def others():
    """What else goes on while another brain stands in."""
    import choices
    from types import SimpleNamespace as Fake
    s = begin(True); how(claude="limit"); ask(s, "one"); s.standin.close(); time.sleep(1.2); how(); own_, mine = s.terppilot, s.terppilot.brain
    guest = type(own_)(s.hands, None, lambda *a: False, lambda *a, **k: None); guest.host, guest.guest = s.host, Fake(now=None)
    def looks():
        s.standin.over = threading.Event()
        s.standin.full["claude"] = time.time() - 60
        thread = threading.Thread(target=s.standin.back, args=(s.standin.home,), daemon=True)
        thread.start()
        return thread
    s.terppilot = guest; worker = looks(); time.sleep(3); check("another program is just being let in: nothing is swapped in its hands", guest.brain is None and s.standin.home and parts.now()["brain"]["use"] == "local", (guest.brain, parts.now()["brain"]["use"]))
    s.terppilot = own_; check("then it goes back, with one planner that is his", until(lambda: s.standin.home is None) and own_.brain is not mine and own_.brain.name != "big-model" and parts.now()["brain"]["use"] == "claude")
    # back() still has to close the previous planner and announce the change.
    # Let that finish before the next session clears the shared event list.
    worker.join(10)
    check("the first plan really came back", not worker.is_alive() and any("plan is back" in x for x in texts("note")), texts("note"))
    s.close()
    s = begin(True); parts.NOW = {**parts.now(), "brain": parts.mind(own()["at x"], 0, parts.FILE)}; s.standin.home = {r: parts.now()[r] for r in ("brain", "thinker")} | dict(of="claude")
    attempted = threading.Event()
    def unavailable(setup=None):
        attempted.set()
        raise RuntimeError(LIMIT)
    s.new_thinker = unavailable
    worker = looks()
    check("the thinker was tried", attempted.wait(10))
    s.standin.close()
    worker.join(10)
    check("the plan does only the thinking: it is not back before the thinker answers", not worker.is_alive() and s.standin.home and not any("plan is back" in x for x in texts("note")), texts("note"))
    s.close()
    s = begin(True); how(claude="limit"); ask(s, "one"); stands, home = parts.now(), {k: v for k, v in parts.now().items() if k != "away"} | {r: s.standin.home[r] for r in ("brain", "thinker")}; undone, refit = [], choices.refit
    def slow(*a): parts.NOW, s.standin.home = home, None; return lambda: None, lambda: undone.append(1)
    choices.refit = slow; page = choices.Choices(Fake(session=s, push=lambda **k: None, learned=None))
    try: page.replace(parts.read(said=dict(voice=dict(use="none", speed=120))), dict(voice=dict(use="none", speed=120))); no = ""
    except choices.No as e: no = str(e)
    choices.refit = refit; check("the plan is back while he changes the voice: the one that stood in does not come back unseen", parts.now()["brain"]["use"] == "claude" and "Choose it once more" in no and undone and not parts.FILE.exists(), (parts.now()["brain"]["use"], no)); how(); parts.FILE.unlink(missing_ok=True); return s


ALL = dict(words=words, places=places, pictures=pictures, yes=yes, no=no, resets=resets, think=think, key=key, gone=gone, back=back, page=page, slept=slept, others=others)
if __name__ == "__main__":
    for part in sys.argv[1:] or ALL:
        print("==", part, flush=True); how(); s = None
        try: s = ALL[part]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{part} ran", False, repr(e))
        s and s.close(); (soak.OUT / "data/memory.md").unlink(missing_ok=True)
    check("no thread died", not soak.died, soak.died); soak.clear_up()
    print("FAILED: " + ", ".join(soak.failed) if soak.failed else "fallback: all good", flush=True); os._exit(bool(soak.failed))
