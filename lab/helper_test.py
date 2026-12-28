"""The helper: which jobs a small model gets, that the program looks at what it answers, and that without one everything goes where it always went.

    python lab/helper_test.py        pretend models only. Costs nothing.
"""
import os, sys, tempfile, threading, types
from pathlib import Path
HOME = Path(tempfile.mkdtemp(prefix="helper-")); os.environ.setdefault("TERPPILOT_SETUP", str(HOME / "none.toml")); os.environ.setdefault("TERPPILOT_DATA", str(HOME))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, brain, dictate, helper, host as hosts, line, listen, onair, parts, pilot, privacy, reader, tongue, weather
F, good = types.SimpleNamespace, []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def setup(text):
    p = HOME / "setup.toml"; p.write_text(text, "utf-8"); return parts.read(p)


def wrong(text):
    try: return setup(text) and ""
    except parts.Wrong as e: return str(e)


class Model:
    """One conversation. answers: what it says next, or the error it ends with."""
    long, slow = brain.LONG, False
    made = []

    def __init__(s, role, system, setup=None): s.role, s.asked, s.dropped, s.dead = role, [], False, False; Model.made.append(s)
    def warm(s): return s
    def gone(s): return s.dead
    def close(s): s.dead = True
    kill = close
    def drop(s): s.dropped = True; return True
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); out = ANSWERS[s.role]; out = out(s) if callable(out) else out
        if isinstance(out, Exception): raise out
        for i in range(0, len(out), 7): on_text and on_text(out[i:i + 7])
        return dict(text=out, final=out)


ANSWERS = {}
hosts.make = Model
HOMELY = '[helper]\nuse="local"\nmodel="small-one"\n'


def fresh(text="", **answers):
    """A host with these models, and what was asked of each since."""
    parts.NOW = setup(text); Model.made = []; ANSWERS.clear(); ANSWERS.update(dict(brain="usual", thinker="thinker", helper="small") | answers)
    s = F(push=lambda **k: None, log=lambda kind, **f: NOTES.append(f), approve=None, hands=None, desktop=F(front=None), data=HOME, terppilot=F(goal="", report=""), state="live", active=None, pending=None, speaking=False, playing=0.0, mode="", recent=[], stop=None, worker=None)
    s.spoken = []; h = hosts.Host(s); h.say = lambda t, exact=False: s.spoken.append(t); h.private = lambda: None; NOTES.clear(); return h


NOTES = []
asked = lambda role: [t for m in Model.made if m.role == role for t in m.asked]
who = lambda: (len(asked("helper")), len(asked("brain")), len(asked("thinker")))


def rules():
    own = setup("")
    check("no helper unless he says so", not own["helper"] and "helper" not in parts.told(own) and "small text jobs" not in parts.about(own), own["helper"])
    check("an empty part is none either", setup("[helper]\n") == own)
    s = setup('[helper]\nuse="claude"'); check("with Claude it is the smallest one, asked for little", (s["helper"]["model"], s["helper"]["effort"]) == ("claude-haiku-5-5", "low"), s["helper"])
    check("the others stay what they were", (s["brain"], s["thinker"]) == (own["brain"], own["thinker"]))
    check("a key of Anthropic's: the same model", setup('[helper]\nuse="api"')["helper"]["model"] == "claude-haiku-5-5")
    for text, says in (('[helper]\nmodel="x"', "runs on"), ('[helper]\nuse="chatgpt"', "which model"), ('[helper]\nuse="local"', "which model"), ('[helper]\nuse="api"\naddress="https://openrouter.ai/api/v1"', "which model"), ('[helper]\nuse="gemini"', "can be claude"), ('[helper]\nuse="api"\nkey="sk-abc"', "a key itself")):
        got = wrong(text); check(f"a mistake is told plainly: {says}", says in got and "sk-abc" not in got, got)
    plain, home = parts.leaves(own), '[brain]\nuse="local"\nmodel="m"\n[voice]\nuse="local"\n'
    t = parts.leaves(setup(HOMELY)); check("at home beside a cloud model: what stays here, and when it goes out after all", "done on this PC" in t and "goes to Anthropic only when" in t and t.startswith(plain[:60]), t)
    check("  and it does not make this PC closed", not parts.stays(setup(HOMELY)))
    t = parts.leaves(setup(home + HOMELY)); check("everything at home stays at home", parts.stays(setup(home + HOMELY)) and t == parts.leaves(setup(home)), t)
    s = setup(home + '[helper]\nuse="claude"'); t = parts.leaves(s); check("a helper elsewhere, all else at home: said, and no longer closed", not parts.stays(s) and "small jobs goes to Anthropic" in t and "leaves this PC" not in t and "Nothing" not in privacy.leaves(s), t)
    s = setup(home + '[helper]\nuse="local"\nmodel="m"\naddress="http://nas:8080/v1"'); check("another PC of his is named", not parts.stays(s) and "another PC of yours, nas" in parts.leaves(s), parts.leaves(s))
    s = setup('[helper]\nuse="api"\nmodel="m"\nkey="K"\naddress="https://openrouter.ai/api/v1"'); check("a service is named", "small jobs goes to OpenRouter" in parts.leaves(s), parts.leaves(s))
    check("the same service as before: nothing new to tell", parts.leaves(setup('[helper]\nuse="claude"')) == plain)
    s = setup(HOMELY); check("nobody waits for it at the start", parts.reaches(s) == parts.reaches(own)); check("it is told what it runs on", parts.told(s)["helper"] == "small-one, on your own PC" and "small-one" in parts.about(s), parts.told(s))
    s = setup(home + '[helper]\nuse="claude"'); parts.NOW = s; check("what went to it cannot be taken back, and that is said", "Claude" in privacy.Privacy.elsewhere(None))
    was = accounts.env; accounts.env = lambda: dict(ANTHROPIC_API_KEY="x"); check("a Claude helper on a key in Windows costs money: told", accounts.billed(dict(s, addons=dict(use=["draw"])))); accounts.env = was


def sizes():
    for m in (dict(use="local", model="m", context=8192, key=None), dict(use="local", model="m", context=100_000, key=None), dict(use="api", maker="openai", model="m", key="K")):
        os.environ["K"] = "k"; b = brain.OpenBrain("m", "Rules.", "http://127.0.0.1:1/v1", m["key"], context=m.get("context")); check(f"how much fits is known without starting one: {m.get('context')}", brain.holds(m) == (b.long, b.slow), (brain.holds(m), b.long, b.slow))
    check("and Claude's", brain.holds(dict(use="claude")) == (brain.ClaudeBrain.long, brain.ClaudeBrain.slow))
    h = fresh(); r = reader.Reader(h); check("the thinker's look at a window starts no other model", r.room(False) == reader.MOST and not Model.made, Model.made); check("  and it is the same room as with one", r.room() == r.room(False) and len(Model.made) == 1)


def jobs():
    fine = lambda t: t == "small"
    h = fresh(); check("without a helper: the usual model, and the same words", helper.ask(h, "Do it.", fine)["final"] == "usual" and asked("brain") == ["Do it."] and who() == (0, 1, 0), who())
    h = fresh(HOMELY); check("with one: only the helper", helper.ask(h, "Do it.", fine)["final"] == "small" and who() == (1, 0, 0), who())
    h = fresh(HOMELY, helper="rubbish"); check("an answer that is no use: the usual model", helper.ask(h, "Do it.", fine)["final"] == "usual" and who() == (1, 1, 0) and NOTES, who())
    h = fresh(HOMELY, helper=line.Away(("x", "127.0.0.1", 1))); got = [helper.ask(h, "Do it.", fine)["final"] for _ in range(3)]
    check("it does not answer: the usual model, and it is left alone for a while", got == ["usual"] * 3 and who() == (1, 3, 0), who())
    n = fresh(HOMELY, helper=brain.Refused("no"))
    try: helper.ask(n, "Do it.", fine); no = False
    except brain.Refused: no = True
    check("it turned the question down: that is not put to another model", no and who() == (1, 0, 0), who())
    h = fresh(HOMELY, helper=line.Away(("x", "127.0.0.1", 1))); helper.ask(h, "Do it.", fine)
    h.brain("help").rests = 0; ANSWERS["helper"] = "small"; check("  and asked again after that", helper.ask(h, "Do it.", fine)["final"] == "small")
    h = fresh(HOMELY); check("too long for it: whole to the usual one", helper.ask(h, "x" * 30_000, fine)["final"] == "usual" and who() == (0, 1, 0), who())
    h = fresh(HOMELY); helper.ask(h, "One.", fine); parts.NOW = setup(HOMELY.replace("small-one", "other")); helper.ask(h, "Two.", fine); check("another helper chosen: a new conversation", len(Model.made) == 2 and Model.made[0].dead)

    def stopped(m): h.s.worker = threading.current_thread(); hosts.Host.stop(h); return "sma"
    h = fresh(HOMELY, helper=stopped)
    for name, act in (("half an answer", stopped), ("an error", lambda m: stopped(m) and RuntimeError("cut"))):
        ANSWERS["helper"] = act
        try: got = helper.ask(h, "Do it.", fine)
        except pilot.Halt: got = "stopped"
        check(f"he says stop, {name}: nobody else is asked", got == "stopped" and not asked("brain"), got)
    h = fresh(HOMELY); ANSWERS["helper"] = RuntimeError("x")
    try: got = helper.ask(h, "Do it.", fine, wanted=lambda: False)
    except pilot.Halt: got = "stopped"
    check("nobody wants it any more: nobody else is asked", got == "stopped" and not asked("brain"), got)

    said, neat = "I think we we should not pay the 40 dollars um today", "I think we should not pay the 40 dollars today."
    def tidy(h):
        d = dictate.Dictation(F(host=h, log=lambda *a, **k: None))
        d.text, d.on, d.tell = said, True, lambda *a: None
        d.box = F(reads=True, whole=said, here=lambda s: True, fit=str, show=lambda t: True)
        return d.tidy(), d.text
    h = fresh(HOMELY, helper=neat); check("dictation is tidied by the helper", tidy(h) == ("Tidied up", neat) and who() == (1, 0, 0), who())
    h = fresh(HOMELY, helper=neat.replace("40", "45"), brain=neat); check("  one that changes a number is not used", tidy(h) == ("Tidied up", neat) and who() == (1, 1, 0), who())
    h = fresh(brain=neat); check("  without a helper as before", tidy(h) == ("Tidied up", neat) and who() == (0, 1, 0), who())

    tongue.code, was = "de", tongue.code
    def sky(h): return weather.Weather.serve(F(host=h, answer=lambda *a: "It is 12 degrees in Bonn, up to 19."), dict(do="weather"), None)
    h = fresh(HOMELY, helper="In Bonn sind es 12 Grad, bis 19."); check("the weather in his language", sky(h).startswith("In Bonn") and who() == (1, 0, 0), who())
    h = fresh(HOMELY, helper="In Bonn sind es 21 Grad, bis 19.", brain="In Bonn sind es 12 Grad, bis 19."); check("  with another number it is not used", "12 Grad" in sky(h) and who() == (1, 1, 0), who()); tongue.code = was
    lines = [("a", "hi")] * 9; chat = lambda h: onair.Onair.do_chat(F(host=h, open_chat=lambda step: ((True, "x", "", None), lines)), dict(sum=True))
    h = fresh(HOMELY, helper="They say hi."); check("what the live chat is about", chat(h) == "They say hi." and who() == (1, 0, 0), who())


def videos():
    rows = [[0, "hello"], [50, "now the rent"], [250, "the price of a cup"]]; win = F(title="Coffee - YouTube", url="https://www.youtube.com/watch?v=abcdefghijk", tap=None, read=lambda: None)
    def make(*a, **k): h = fresh(*a, **k); v = listen.Listen(h); v.captions = lambda w, every=10: rows; v.seek = lambda *a: None; return v
    v = make(HOMELY, helper="It is about coffee."); check("the short version comes from the helper", v.about(dict(ask="the short version"), win) == "It is about coffee." and who() == (1, 0, 0), who())
    v.about(dict(ask="does he say how much the rent is?"), win); check("  a question about it does not", who() == (1, 1, 0), who())
    v = make(HOMELY, helper="4:10"); step = dict(to="the price"); v.jump(step, win); check("a place in it", step["at"] == "4:09" and who() == (1, 0, 0), (step, who()))
    v = make(HOMELY, helper="7:77", brain="4:10"); step = dict(to="the price"); v.jump(step, win); check("  a time that is nowhere in it is not used", step["at"] == "4:09" and who() == (1, 1, 0), (step, who()))
    v = make(HOMELY, helper="none", brain="4:10"); step = dict(to="the price"); v.jump(step, win); check("  nor is its word that there is nothing", step["at"] == "4:09" and who() == (1, 1, 0), (step, who()))

    v = make(); v.about(dict(ask="how much is the rent?"), win); v.about(dict(ask="and the price?"), win); a = asked("brain")
    check("a second question about the same video does not send all of it again", "now the rent" in a[0] and "now the rent" not in a[1] and "and the price?" in a[1] and a[1].startswith(hosts.SAME), a)
    check("  the first one is sent as before: the transcript, then the question", a[0].startswith("The transcript of a video") and a[0].index("price of a cup") < a[0].index("The video is called"), a[0])
    m = v.host.brain("fast"); m.ask("Something else."); v.about(dict(ask="and now?"), win); check("  also with another job in between", asked("brain")[-1].startswith(hosts.SAME))
    rows.append([300, "a new line"]); v.about(dict(ask="and now?"), win); check("  another text is sent", "a new line" in asked("brain")[-1]); rows.pop()
    m.real.kill(); v.about(dict(ask="and now?"), win); v.about(dict(ask="and now?"), win); check("  a new conversation gets it anew", [t.startswith(hosts.SAME) for t in asked("brain")[-2:]] == [False, True])
    m.real.cut = 1; v.about(dict(ask="and now?"), win); check("  one that was summed up meanwhile, too", not asked("brain")[-1].startswith(hosts.SAME))
    m.real.place, m.real.forgets = 3, lambda n, more: False; m.ask("Q", over="LONG"); m.ask("Q", over="LONG"); m.real.forgets = lambda n, more: True; m.ask("Q", over="LONG")
    check("  and one that has to make room for it", asked("brain")[-3:] == ["LONGQ", hosts.SAME + "Q", "LONGQ"], asked("brain")[-3:])
    ANSWERS["brain"] = RuntimeError("x")
    try: m.ask("Q", over="NEW")
    except RuntimeError: pass
    ANSWERS["brain"] = "usual"; m.ask("Q", over="NEW"); check("  what got no answer was not read", asked("brain")[-1] == "NEWQ")


def pages():
    def page(h, about="sum", text="The lease runs for a year. " * 20, **more):
        r = reader.Reader(h); r.read = lambda *a, **k: got; got = reader.Read("Lease", text, text); [setattr(got, k, v) for k, v in more.items()]; r.pictures = lambda *a: more.get("pics", False); r.picture = lambda w: "PIC"
        r.say = lambda t: h.s.spoken.append(t); r.tell = lambda t, spoken="": setattr(r, "outcome", t); r.serve(dict(do="page", ask="sum this up" if about == "sum" else "how long?", **(dict(about=about) if about else {})), F(blind=False, body=[], at=dict(window_id=0))); return r
    h = fresh(HOMELY, helper="It is a lease. It runs a year."); r = page(h); check("a page is summed up by the helper, the first sentence at once", r.outcome == "It is a lease. It runs a year." and h.s.spoken == ["It is a lease."] and who() == (1, 0, 0), (r.outcome, h.s.spoken, who()))
    r.serve(dict(do="page", ask="how long?"), F(blind=False, body=[], at=dict(window_id=0))); check("  a question after it goes to the usual model, with the page", who() == (1, 1, 0) and "runs for a year" in asked("brain")[0], who())
    h = fresh(HOMELY, helper=reader.NOTHING + " nothing. At all.", brain="It is a lease. It runs a year."); r = page(h); check("  it found nothing: not said, and the usual model reads it", r.outcome == "It is a lease. It runs a year." and h.s.spoken == ["It is a lease."] and who() == (1, 1, 0), (r.outcome, h.s.spoken))
    h = fresh(HOMELY, helper=line.Away(("x", "127.0.0.1", 1)), brain="It is a lease. It runs a year."); r = page(h); r = page(h); check("  it does not answer: the usual model, and it is left alone", r.outcome == "It is a lease. It runs a year." and who() == (1, 2, 0), who())
    h = fresh(HOMELY, helper=brain.Refused("no"))
    try: page(h)
    except brain.Refused: pass
    check("  nor is a page it turned down", who() == (1, 0, 0), who())
    h = fresh(HOMELY, brain="It is a lease. It runs a year."); page(h, text="The lease runs for a year. " * 2000); check("  too long for a model on this PC: the usual one", who() == (0, 1, 0), who())
    h = fresh(brain="It is a lease. It runs a year."); page(h); check("  without a helper as before", who() == (0, 1, 0), who())


if __name__ == "__main__":
    for part in (rules, sizes, jobs, videos, pages): part()
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)
