"""The second model that takes over: when it does, when it must not, and that nothing is done twice. Stand-ins only: no model, no window, no sound, no internet.

    python lab/spare_test.py [part ...]         parts: file words table away limit never think back between rounds leaves broken both small start pictures
"""
import itertools, json, os, sys, threading, time, tomllib, traceback
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import parts; WHERE = parts.where               # soak_test.py puts another one there
import soak_test as soak
import app, brain, choices, helper, line, meter, privacy, small, spare
parts.where, parts.VOICE = WHERE, ("ChatGPT", "chatgpt.com", 443)
check, until, texts = soak.check, soak.until, soak.texts
UP, HOW, ASKED, ALIVE = {}, {}, [], []          # which places answer; how each model behaves; what each was asked; the conversations that are open
CLAUDE, HOME = "api.anthropic.com", "127.0.0.1"
OFFLINE, LIMIT = "API Error: Unable to connect to API (ConnectionRefused)", "You've hit your limit · resets 3pm (Europe/Berlin)"
TWO = [dict(do="remember", note="one"), dict(do="remember", note="two"), dict(do="answer", say="Both are written down.")]
line.reaches = lambda host, port, *a, **k: UP.get(host, True)


class Model(brain.Warm):
    """Any model. It answers what its line in HOW says: steps, an error in place of an answer, or an error after so many steps."""
    long, short, name = 100_000, False, ""

    def __init__(self, m, system):
        self.m, self.use, self.system, self.dead = m, m["use"], system, False
        self.careful = m["use"] == "local"
        time.sleep(HOW.get(self.use, {}).get("loads", 0)); ALIVE.append(self)

    def ask(self, text, on_text=None, picture=None):
        self.received = picture
        how = HOW.get(self.use, {}); ASKED.append((self.use, text, self)); steps, ran = how.get("steps") or [dict(do="answer", say=f"From {self.use}.")], "already ran" in text
        if self.dead: raise RuntimeError("claude exited: ")
        if "Warm up" in text and not how.get("wrong"): return dict(text="ok", final="ok", first=0, total=0)
        if ran: steps = steps[1:]
        if how.get("turns"): steps = how["turns"].pop(0)
        said = "" if "Warm up" in text else "\n".join(json.dumps(s) for s in (steps[:how["after"]] if "after" in how else steps)) + "\n"
        if "⟦" not in self.system and "Goal: " not in text: said = f"Thought by {self.use}."
        if not how.get("wrong") or how.get("after"): on_text and on_text(said)
        if how.get("waits"): how["waits"].wait(20)
        if "Warm up" in text and isinstance(how["wrong"], brain.Refused): return dict(text="ok", final="ok", first=0, total=0)
        if how.get("wrong"): raise how["wrong"] if isinstance(how["wrong"], Exception) else RuntimeError(how["wrong"])
        return dict(text=said, final=said, first=0, total=0)

    def gone(self): return self.dead
    def kill(self): self.dead = True; self in ALIVE and ALIVE.remove(self)
    close = kill


brain.made = lambda m, system, web: Model(m, system)
SPARE = dict(use="local", model="q")


def setup(*, said=SPARE, **more): return parts.read(said=dict(voice=dict(use="none"), ears=dict(use="off"), addons=dict(use=["none"]), **(dict(spare=dict(said)) if said else {}), **more))
def day(**k):
    """The app, with these parts, on a day when all is well."""
    UP.clear(); HOW.clear(); ASKED.clear(); soak.seen.clear(); ALIVE.clear(); spare.USED.clear(); meter.book.plans.clear(); soak.how(); parts.NOW = setup(**k)
    return app.Session(soak.push, set(), soak.OUT / "data/calls")
def asked(use, word=""): return [t for u, t, _ in ASKED if u == use and "Warm up" not in t and word in t]
def told(): return [x for x in texts("step") + texts("note") if "takes over" in x]
def soon(o): o.at = 0                           # as if the time until the next look had gone by


def file_():
    s = setup(); check("the spare is read like a brain", (s["spare"]["use"], s["spare"]["model"], s["spare"]["address"]) == ("local", "q", "http://127.0.0.1:11434/v1"), s["spare"])
    check("nobody invents one", parts.read(said={})["spare"] == {} and "spare" not in parts.told(parts.read(said={})) and spare.setup("brain") is None)
    def wrong(**x):
        try: return parts.read(said=dict(spare=x)) and ""
        except parts.Wrong as e: return str(e)
    check("a mistake in it is told", "say what the [spare] is" in wrong(model="q") and "which model" in wrong(use="local") and "can be" in wrong(use="magic") and "key itself" in wrong(use="api", key="sk-abc"), [wrong(model="q"), wrong(use="local")])
    check("the start does not wait for it", parts.reaches(s) == [("Claude", CLAUDE, 443)], parts.reaches(s))
    text = '[brain]\nuse = "claude"\n\n[spare]                         # mine\nuse = "local"\nmodel = "q"\n'; out = choices.edited(text, dict(brain=dict(use="chatgpt"), spare=dict(use="local", model="q")))
    check("the settings page leaves it alone", "[spare]                         # mine" in out and 'use = "chatgpt"' in out, out)
    raw = (Path(__file__).resolve().parents[1] / "setup.example.toml").read_text("utf-8"); check("the example shows it, switched off", "# [spare]" in raw and not tomllib.loads(raw).get("spare"))


def words():
    home, cloud = dict(brain=dict(use="local", model="m")), dict(use="claude"); say = lambda **k: parts.leaves(setup(**k))
    check("all at home, the spare too: nothing leaves, and that is said as before", parts.stays(setup(**home)) and say(**home) == say(said=None, **home) and say(**home).startswith("Nothing you say"), say(**home))
    x = say(said=cloud, **home); check("all at home and a spare that is not: said in plain words, and it does not count as staying", not parts.stays(setup(said=cloud, **home)) and "Anthropic" in x and "spare" in x and not x.startswith("Nothing"), x)
    x = say(said=dict(use="chatgpt")); check("two services: both are named", "go to Anthropic." in x and "goes to OpenAI" in x, x); check("the same service twice is one", say(said=cloud) == say(said=None))
    check("privacy says it as well", "spare" in privacy.leaves(setup(said=cloud, **home))); check("what it runs on names it", parts.told(setup())["spare"] == "q, on your own PC" and "spare" in parts.about(setup()) and "spare" not in parts.about(setup(said=None)))
    parts.NOW = setup(said=dict(use="chatgpt")); check("a skill says who may get its text", parts.asked() == "Anthropic, or to OpenAI while your spare model stands in" and parts.asked(setup(said=None)) == "Anthropic", parts.asked())
    no = lambda e, cause=None: (setattr(e, "__cause__", cause), spare.why(e))[1]; away = line.Away(("Claude", CLAUDE, 443))
    check("what a spare helps against", [no(away), no(RuntimeError(LIMIT)), no(brain.Down("The key's account has no credit left.")), no(RuntimeError("{'message': \"You've hit your usage limit.\", 'codexErrorInfo': 'usageLimitExceeded'}"))] == ["away"] + 3 * ["limit"])
    check("and what not", [no(brain.Refused("no")), no(line.Away(("Claude", CLAUDE, 443)), brain.Refused("usage limit")), no(RuntimeError("Not logged in · Please run /login")), no(brain.Down("Anthropic did not accept the key.")), no(RuntimeError("dropped"))] == [""] * 5)


def away():
    s = day(); check("at first there is no spare: a model at home needs memory", {b.use for b in ALIVE} == {"claude"} and soak.ask(s)[1] == "From claude."); old = s.terppilot.brain
    HOW.update(claude=dict(steps=TWO, wrong=OFFLINE, after=1), local=dict(steps=TWO)); UP[CLAUDE] = False; r = soak.ask(s, "remember one and two")
    check("the internet goes away after the first step: the spare goes on", r[1] == "Both are written down." and s.terppilot.brain.use == "local", r); check("and no step ran twice", s.notes.all() == ["one", "two"], s.notes.all())
    check("it is told what was done already", len(asked("local", "Steps that already ran (do not repeat them blindly)")) == 1); check("he is told once, who and why", told() == ["Claude cannot be reached. Until it works again, q, on your own PC, takes over."], told())
    HOW["local"] = {}; check("the next one goes straight to it", soak.ask(s)[1] == "From local." and len(told()) == 1 and old.gone(), told()); n = len(asked("claude")); soak.ask(s); check("and nobody bothers the other one", len(asked("claude")) == n)
    fresh = s.new_brain(); check("a planner made anew meanwhile is the spare as well, and knows what it is", fresh.use == "local" and "This copy: q, on their own PC" in fresh.system, fresh.system[-400:]); fresh.close()
    check("so are the small jobs beside it", s.host.brain("fast").ask("tidy this")["final"] == "Thought by local."); return s


def limit():
    s = day(); HOW["claude"] = dict(wrong=LIMIT); r = soak.ask(s); check("the plan is used up: the spare answers", r[1] == "From local.", r); check("the bar says until when", len(told()) == 1 and "resets 3pm" in told()[0], told())
    o = spare.OUT["brain"]; now = time.time(); meter.book.plan("Claude", [("these 5 hours", 100, now + 3000), ("this week", 40, now + 90000), ("this week, opus", 100, now + 80000)]); o.plan()
    check("it looks again when the plan starts anew, not before", abs(o.at - now - 3005) < 5, o.at - now); meter.book.plan("Claude", [("this week", 100, now + 90000)]); o.plan(); check("and now and then when that is days away", abs(o.at - now - spare.RECHECK) < 5, o.at - now)
    meter.book.plans.clear(); o.wait = spare.TRY; waits = []
    for _ in range(6): o.plan(); waits.append(round(o.at - time.time()))
    check("nobody knows until when: less and less often", waits == [120, 240, 480, 960, 1800, 1800], waits); s.close()
    s = day(said=None); HOW["claude"] = dict(wrong=LIMIT); r = soak.ask(s); check("without a spare it is as before", r[0] == "error" and "resets 3pm" in r[1] and not told() and not spare.OUT, r); return s


def never():
    s = day(); HOW["claude"] = dict(wrong=brain.Refused("policy")); r = soak.ask(s, "something bad"); check("what the model turned down is not put to the spare", r[0] == "error" and "turned that one down" in r[1] and not asked("local") and not spare.OUT, (r, asked("local"))); s.close()
    s = day(); go = threading.Event(); HOW["claude"] = dict(waits=go, wrong=OFFLINE); r = soak.later(s); until(lambda: asked("claude")); s.stop(); UP[CLAUDE] = False; go.set(); r = r(10); check("he said stop: the spare is not asked", r and r[0] == "stopped" and not asked("local") and not spare.OUT, r); s.close()
    s = day(); HOW.update(claude=dict(wrong=OFFLINE), local=dict(loads=3)); UP[CLAUDE] = False; r = soak.later(s); until(lambda: spare.OUT); t = time.time(); s.stop(); r = r(10); took = time.time() - t
    check("stop while it loads: at once, and it is not kept", r and r[0] == "stopped" and took < 2 and not spare.OUT and not asked("local"), (r, took)); check("  nor left in memory", until(lambda: time.time() - t > 3.5, 5) and not [b for b in ALIVE if b.use == "local"]); s.close()
    s = day(); HOW["claude"] = dict(wrong="Not logged in · Please run /login"); r = soak.ask(s); check("signed out: that is his to put right", r[0] == "error" and "igned out" in r[1] and not asked("local"), r); s.close()
    s = day(said=dict(use="claude", model="claude-haiku-5-5")); HOW["claude"] = dict(wrong=OFFLINE); UP[CLAUDE] = False; app.LATE, was = 2, app.LATE; r = soak.ask(s); app.LATE = was; check("a spare at the same place is no help against that", "Ask me again" in r[1] and not told(), r); return s


def think():
    s = day(thinker=dict(use="chatgpt")); HOW["claude"] = dict(steps=[dict(do="think")]); check("a hard question goes to its own model", soak.ask(s, "why is the sky blue")[1] == "Thought by chatgpt.")
    HOW["chatgpt"] = dict(wrong="You've hit your usage limit."); r = soak.ask(s, "why is the sea blue"); check("that one's limit is reached: the spare thinks, the usual one goes on planning", r[1] == "Thought by local." and s.terppilot.brain.use == "claude" and list(spare.OUT) == ["thinker"], (r, spare.OUT)); check("and he is told once", len(told()) == 1, told())
    HOW["chatgpt"] = {}; soon(spare.OUT["thinker"]); check("it comes back by itself", until(lambda: not spare.OUT) is True and until(lambda: s.thinker and s.thinker.use == "chatgpt") and soak.ask(s, "why is grass green")[1] == "Thought by chatgpt.")
    HOW["chatgpt"] = dict(wrong=brain.Refused("no", "ChatGPT")); n = len(asked("local")); r = soak.ask(s, "something bad"); check("turned down: not asked elsewhere", r[0] == "error" and "turned that question down" in r[1] and len(asked("local")) == n, r); return s


def back():
    s = day(); UP[CLAUDE] = False; HOW["claude"] = dict(wrong=OFFLINE); soak.ask(s); o = spare.OUT["brain"]; until(lambda: o.at); check("it is looked for sparingly", 20 < o.at - time.time() <= spare.LOOK, o.at - time.time())
    n = len(ASKED); soon(o); until(lambda: o.at); check("still away: nothing is asked, it only knocks", len(ASKED) == n and spare.OUT and o.wait == 4 * spare.LOOK, o.wait); UP[CLAUDE] = True; soon(o); until(lambda: o.at); check("something answers there and it is still no use: the spare stays", spare.OUT and s.terppilot.brain.use == "local")
    HOW["claude"] = {}; go = threading.Event(); HOW["local"] = dict(waits=go); r = soak.later(s); until(lambda: len(asked("local")) == 2); soon(o); time.sleep(2.5); check("it answers again: a running request is finished first", s.terppilot.brain.use == "local" and bool(spare.OUT)); go.set(); r = r(10)
    check("then the usual one is back", r and r[1] == "From local." and until(lambda: s.terppilot.brain.use == "claude") and soak.ask(s)[1] == "From claude.", r); check("he is told, once", until(lambda: [x for x in texts("note") if x == "Claude Sonnet 5.6 works again and takes over from your spare"], 5) and len(told()) == 2, told())
    check("the spare is closed: nothing of it stays in memory", until(lambda: not [b for b in ALIVE if b.use == "local"]) is True and not spare.OUT, [b.use for b in ALIVE]); check("nobody looks any more", until(lambda: not s.spare.watching) is True); return s


def between():
    """The usual one is there again in the middle of a request that takes two turns, and while another program is served."""
    s = day(); UP[CLAUDE] = False; HOW.update(claude=dict(wrong=OFFLINE)); soak.ask(s); o = spare.OUT["brain"]; until(lambda: o.at); UP[CLAUDE] = True; HOW["claude"] = {}
    HOW["local"] = dict(turns=[TWO[:1], TWO[2:]]); here, go, save = threading.Event(), threading.Event(), s.notes.save
    def slow(*a, **k): here.set(); go.wait(20); return save(*a, **k)
    s.notes.save = slow; r = soak.later(s, "remember one and two"); got = here.wait(10); soon(o); time.sleep(2.5); check("it is back between two turns, while no model is asked: the spare keeps the request", got and s.terppilot.brain.use == "local" and bool(spare.OUT), (got, s.terppilot.brain.use))
    go.set(); r = r(10); s.notes.save = save; check("  and finishes it", r and r[1] == "Both are written down." and not asked("claude", "remember one and two"), (r, asked("claude"))); check("  after that the usual one is back", until(lambda: s.terppilot.brain.use == "claude" and not spare.OUT, 5) is True); s.close()
    s = day(); UP[CLAUDE] = False; HOW.update(claude=dict(wrong=OFFLINE)); soak.ask(s); own, o = s.terppilot, spare.OUT["brain"]; until(lambda: o.at); UP[CLAUDE] = True; HOW["claude"] = {}
    guest = Fake(brain="the guest's", busy=threading.Lock(), sent=5, halted=False); s.terppilot = guest; soon(o); until(lambda: not spare.OUT, 5); s.terppilot = own
    check("another program is served at that moment: his own planner is changed, not that one's", guest.brain == "the guest's" and guest.sent == 5 and own.brain.use == "claude", (guest.brain, own.brain.use)); return s


def rounds():
    """What must not go on and on."""
    s = day(); UP[HOME] = False; HOW["claude"] = dict(wrong=LIMIT); made, real = [], s.new_brain
    def new(*a):
        made.append(1)
        if len(made) > 20: s.terppilot.halted = True
        raise RuntimeError(LIMIT)
    s.new_brain, was, brain.lost = new, brain.lost, lambda *a: True
    try: r = soak.ask(s)
    finally: brain.lost = was
    check("a limit, and nobody where the spare is: one more try, and then he hears of the limit", r[0] == "error" and "resets 3pm" in r[1] and len(made) <= 2, (r, len(made))); s.new_brain = real; s.close()
    s = day(); s.terppilot.halted = True; n = len(ALIVE); check("he said stop: no other planner is made", s.mend(line.Away(("Claude", CLAUDE, 443))) is None and len(ALIVE) == n); s.terppilot.halted = False; s.close()
    s = day(); UP[CLAUDE] = False; HOW["claude"] = dict(wrong=OFFLINE); soak.ask(s); gone = s.terppilot.brain; s.spare.fails("brain", brain.Down("x")); UP.update({CLAUDE: True, HOME: False}); HOW["claude"] = {}; t = time.time()
    e = s.spare.gave_up("brain", line.Away(("127.0.0.1", HOME, 11434)), gone); check("what is left of a spare that failed: the usual one is looked for, not the spare", isinstance(e, line.Away) and e.host == CLAUDE and gone.dead, e)
    r = soak.ask(s); check("  and the next request has it at once", r[1] == "From claude." and time.time() - t < 5, r); s.close()
    s = day(); UP[CLAUDE] = False; HOW.update(claude=dict(wrong=OFFLINE)); soak.ask(s); first = s.terppilot.brain; HOW["local"] = dict(wrong=line.Broke("q")); real = Model.ask
    calm = [True]
    def once(self, *a, **k):
        if self is not first and calm[0]: HOW["local"] = {}
        return real(self, *a, **k)
    Model.ask = once
    try: r = soak.ask(s)
    finally: Model.ask = real
    check("one answer of the spare breaks off: it gets a new conversation, and goes on", r[1] == "From local." and s.terppilot.brain is not first and spare.OUT and not any("does not work" in x for x in texts("note")), (r, texts("note")))
    calm[0] = False; HOW["local"] = dict(wrong=line.Broke("q")); UP[CLAUDE] = True; HOW["claude"] = {}; r = soak.ask(s); check("  again right after that: it does not work, and the usual one goes on", r[1] == "From claude." and any("does not work" in x for x in texts("note")), (r, texts("note"))); return s


def leaves():
    """Both models are at home, and the spare is not: he hears it for each of them."""
    home = dict(use="local", model="m"); s = day(brain=dict(home), thinker=dict(use="local", model="t", address="http://127.0.0.1:1234/v1"), said=dict(use="claude")); away = line.Away(("127.0.0.1", HOME, 11434)); UP[HOME] = False
    s.spare.takes("thinker", away, 1); s.spare.takes("brain", away, 1); x = told(); check("a second one goes to a spare that is not here: told as well, with what it gets", len(x) == 2 and "Hard questions" in x[0] and "what stands in your windows goes to Anthropic" in x[1], x); return s


def broken():
    s = day(); UP.update({CLAUDE: False, HOME: False}); HOW["claude"] = dict(wrong=OFFLINE); r = soak.later(s); until(lambda: any("I go on when it is back" in x for x in texts("step"))); check("neither answers: it waits, as without a spare", not told() and not asked("local")); UP[CLAUDE] = True; HOW["claude"] = {}; r = r(10); check("and goes on", r and r[1] == "From claude.", r); s.close()
    s = day(); UP[CLAUDE] = False; HOW.update(claude=dict(steps=TWO, wrong=OFFLINE, after=1), local=dict(steps=TWO[:1] + TWO, wrong=OFFLINE, after=1)); r = soak.later(s, "remember one and two"); UP[HOME] = True
    until(lambda: any("I go on when it is back" in x for x in texts("step"))); check("the spare breaks off as well: he is told, and it waits for the usual one", any("Your spare model does not work" in x for x in texts("note")) and not spare.OUT, (texts("note"), spare.OUT))
    HOW["claude"] = dict(steps=[TWO[0], TWO[2]]); UP[CLAUDE] = True; r = r(15); check("which finishes it, and no step ran twice", r and r[1] == "Both are written down." and s.notes.all() == ["one"] and s.terppilot.brain.use == "claude", (r, s.notes.all())); s.close()
    s = day(); HOW.update(claude=dict(wrong=LIMIT), local=dict(wrong=brain.Down("Nothing answers at 127.0.0.1:11434. Is it running?"))); r = soak.ask(s); check("a limit, and a spare that does not start: the limit is what he hears", r[0] == "error" and "resets 3pm" in r[1] and not spare.OUT, r); HOW["claude"] = {}; check("and the next request works", soak.ask(s)[1] == "From claude."); return s


def both():
    """A helper and a spare at once, another program's request, and the wipe."""
    s = day(said=dict(use="chatgpt"), helper=dict(use="local", model="h")); UP.update({CLAUDE: False, HOME: False}); HOW.update(claude=dict(wrong=OFFLINE), local=dict(wrong=brain.Down("Nothing answers at 127.0.0.1:11434."))); fine = lambda t: bool(t)
    check("helper and usual one down: the spare has the request", soak.ask(s)[1] == "From chatgpt." and list(spare.OUT) == ["brain"], spare.OUT)
    check("  and the small job, after one try with the helper", [helper.ask(s.host, "tidy", fine)["final"] for _ in range(2)] == 2 * ["Thought by chatgpt."] and len([u for u, *_ in ASKED if u == "local"]) == 1, [x[:2] for x in ASKED]); r = soak.ask(s, "why is the sky blue"); check("  and what it is asked goes to nobody else", r[1] == "From chatgpt.", r)
    HOW["claude"] = dict(wrong=LIMIT); UP[CLAUDE] = True; HOW["chatgpt"] = dict(wrong="You've hit your usage limit."); n = len(asked("claude")); r = soak.ask(s); check("the spare is at its limit: told, not asked round and round", r[0] in ("error", "answer") and len(asked("claude")) - n <= 1 and not spare.OUT, (r, len(asked("claude")) - n))
    s.close(); s = day(brain=dict(use="local", model="m"), said=dict(use="claude")); say = lambda: privacy.Privacy.elsewhere(None); check("the wipe: a spare may have got something before the last start", "If your spare model ever stood in, what it got went to Claude" in say(), say())
    spare.USED.add("Anthropic"); check("  and has, when it stood in", say() == " What already went to Claude is there under their rules, I cannot take that back.", say()); return s


def small_():
    made = []; real = small.Guard; small.Guard = lambda *a, **k: made.append(1) or real(*a, **k)
    try: s = day(); HOW["claude"] = dict(wrong=LIMIT); soak.ask(s); check("a small spare gets its second look from its first step on", made == [1], made)
    finally: small.Guard = real
    return s


def start():
    soak.how(); UP.clear(); HOW.clear(); parts.NOW = setup(); soak.seen.clear(); ASKED.clear(); HOW["claude"] = dict(wrong=LIMIT); s = app.Session(soak.push, set(), soak.OUT / "data/calls"); check("the plan is used up before it starts: it starts with the spare", soak.ask(s)[1] == "From local.")
    check("and has it ready for the bar, for after the start", "resets 3pm" in s.spare.news and "takes over" in s.spare.news and not told(), (s.spare.news, told())); s.close(); parts.NOW = setup(said=None)
    try: app.Session(soak.push, set(), soak.OUT / "data/calls"); said = ""
    except RuntimeError as e: said = str(e)
    check("without a spare it does not start, and says why, as before", "resets 3pm" in said, said)


def pictures():
    """The model sees exactly what the role permits, even if an add-on supplies a picture anyway."""
    from unittest.mock import patch
    book = brain.sent.Book()
    def ask(role, allowed, why):
        b = brain.make(role, "test", setup=spare.setup(role))
        b.ask("Warm up.", picture="dummy")
        warm = b.received
        b.ask("Look", picture="dummy")
        got = getattr(b, "sees", True), warm, b.received, book.list[-1].calls[-1].picture
        expected = "dummy" if allowed else None
        check(why, got == (allowed, expected, expected, expected), got)
        return b

    HOW.clear()
    with patch.object(brain.sent, "BOOK", book), patch.object(parts, "NOW", None), patch.object(spare, "OUT", {}):
        for provider in (dict(use="claude"), dict(use="chatgpt"), dict(use="api", maker="anthropic")):
            parts.NOW = setup(brain=dict(provider, sees=False))
            for role in ("brain", "thinker"):
                ask(role, False, f"{provider['use']} keeps the refusal on {role} at startup").close()
        parts.NOW = setup(brain=dict(use="local", model="text"), thinker=dict(use="chatgpt", sees=True), said=dict(use="claude", sees=True))
        s = spare.Spare(Fake(log=lambda *a, **k: None, push=lambda **k: None))
        away = line.Away(parts.where(parts.NOW["brain"]))
        for role in ("brain", "thinker"):
            spare.OUT[role] = spare.Out(role, away, "away")
        b = ask("brain", False, "automatic retry keeps a local planner's text-only default")
        ask("thinker", True, "the same spare can still see for the other role").close()
        check("a failed spare with restricted pictures is still recognized", s.gave_up("brain", RuntimeError(LIMIT), b) is away and b.dead and "brain" not in spare.OUT)
        b.close()
        parts.NOW = setup(brain=dict(use="api", maker="openai", model="first", sees=False), said=dict(use="api", maker="anthropic"))
        spare.OUT["thinker"] = spare.Out("thinker", RuntimeError(LIMIT), "limit")
        ask("thinker", False, "a second API after a limit respects the inherited refusal").close()
        parts.NOW = setup(brain=dict(use="chatgpt", sees=True), said=dict(use="claude", sees=False))
        ask("brain", True, "choosing a model with pictures on still works").close()
        spare.OUT["brain"] = spare.Out("brain", away, "away")
        ask("brain", False, "the spare can also refuse pictures").close()


def table():
    """What is said about where his words go, for every mix of models, held against where they can go."""
    at = dict(home=dict(use="local", model="m"), pc=dict(use="local", model="m", address="http://192.0.2.7:1234/v1"), claude=dict(use="claude"), chatgpt=dict(use="chatgpt"), mart=dict(use="api", model="m", address="https://api.martllm.com/v1", key="K"))
    names, wrong, n = dict(home="", pc="192.0.2.7", claude="Anthropic", chatgpt="OpenAI", mart="MartLLM"), {}, 0
    for b, t, h, s, voice, use in itertools.product(at, at, ["", *at], ["", *at], ("none", "chatgpt"), ("none", "workers", "own")):
        said = dict(brain=dict(at[b]), thinker=dict(at[t]), voice=dict(use=voice), ears=dict(use="off"), addons=dict(use=["none" if use == "own" else use], **(dict(extra=["theirs"]) if use == "own" else {})), **(dict(helper=dict(model="small", **at[h]) if h == "chatgpt" else dict(at[h])) if h else {}), **(dict(spare=dict(at[s])) if s else {}))
        p = parts.read(said=said); n += 1; gets = {names[x] for x in (b, t, h, s) if x} | {"OpenAI" if voice == "chatgpt" else "", "Anthropic" if use == "workers" else ""} - {""}; gets.discard("")
        text, aloud, asked_ = parts.leaves(p), privacy.leaves(p), parts.asked(p); bad = lambda what: wrong.setdefault(what, (b, t, h, s, voice, use, text))
        for x in filter(None, names.values()):
            if (x in text) != (x in gets) or (x in aloud) != (x in gets): bad("leaves out somebody" if x in gets else "names somebody who gets nothing")
            if (x in asked_) != (x in {names[b], names[t], names.get(s, "")}): bad("a skill's text: somebody left out, or too many")
        if gets and (aloud.startswith("Nothing") or text.startswith(("Nothing", "TerpPilot sends nothing"))) or not gets and not text.startswith(("Nothing", "TerpPilot sends nothing")): bad("nothing leaves")
        if use == "own" and "nothing you say, and nothing in your windows, leaves" in text: bad("speaks for somebody else's add-on")
        if s and names[s] and "Planning and thinking stay on this PC." in text: bad("planning stays here, with a spare that is not here")
        if s and names[s] and "" in (names[b], names[t]) and "When that does" in text: bad("the spare stands in for the model on this PC too")
        if parts.stays(p) != (not gets): bad("stays")
        if "MartLLM" in gets and "has not verified" not in text: bad("who is behind MartLLM")
    check(f"{n} mixes: what is said about where it goes is so", not wrong, wrong)



ALL = dict(file=file_, words=words, table=table, away=away, limit=limit, never=never, think=think, back=back, between=between, rounds=rounds, leaves=leaves, broken=broken, both=both, small=small_, start=start, pictures=pictures)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True); s = None
        try: s = ALL[name]()
        except Exception as e: traceback.print_exc(); check(f"{name} ran", False, repr(e))
        s and s.close(); (soak.OUT / "data/memory.md").unlink(missing_ok=True)
    check("no thread died", not soak.died, soak.died); soak.clear_up()
    print("FAILED: " + ", ".join(soak.failed) if soak.failed else "spare: all good", flush=True); os._exit(bool(soak.failed))
