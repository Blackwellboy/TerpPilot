"""Small steps inside TerpPilot: the real session, host and every ability that loads here, with a pretend model. No voice, no window.
    python lab/steps_test.py"""
import os, shutil, subprocess, sys, threading, time
from types import SimpleNamespace as Fake
import soak_test as S                       # first: its stand-ins for the driver, the brain and the internet
import app, extras, parts, reflex, system
check, how, until, ask = S.check, S.how, S.until, S.ask
SHORT = ["Done.", "smaller", "Skip the step.", "skip this step", "What was I doing?", "stop the steps"]
STEPS = "Put one cup in the sink\nFill the sink with warm water\nWash that cup"
r = subprocess.run([sys.executable, str(S.Path(__file__).resolve().parents[1] / "addons/steps/test.py")], capture_output=True, text=True, encoding="utf-8", errors="replace")
check("the add-on's own test", r.returncode == 0, "\n".join((r.stdout + r.stderr).splitlines()[-6:]) if r.returncode else "")

how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["extra"] = "none", "off", ["steps"]
system.Clip = lambda: Fake(now=("nothing", 0), past=[], look=lambda: ("nothing", ""), close=lambda: None)          # loading all abilities must not start a clipboard listener
system.places = lambda: {n: [S.OUT / n] for n in ("downloads", "desktop", "documents", "pictures", "music", "videos", "screenshots")}          # nor look through anybody's folders
s = app.Session(S.push, set(), S.OUT / "data/calls"); steps = s.host.addons.get("steps"); check("the add-on is there", isinstance(steps, extras.Extra), s.host.failed)
s.said = []; s.voice = Fake(say=s.said.append, know=lambda t: None, kind="chatgpt", hush=lambda: None, hang_up=lambda: None, sure=True, close=lambda: None, start=lambda *a: "sdp", lost=lambda e: False); s.state = "live"
s.host.brain = lambda kind="fast", whose=None: Fake(ask=lambda text, *_: dict(text=STEPS), close=lambda: None, drop=lambda: None)          # an add-on has a conversation of its own


def who(text):
    from unittest.mock import patch
    # Don't mistake a probe skipped behind a previous one for a negative answer.
    check("the previous steps probe finished", until(lambda: (id(steps), "quick") not in getattr(s.host, "out", {}), 3), text)
    late = steps.late          # asking who would take each word is not a run of real requests on a busy PC
    original, replies = steps.real.quick, []
    def observe(*args):
        replies.append(original(*args))
        return replies[-1]
    try:
        with patch.object(steps.real, "quick", observe):
            answer = s.host.quick(reflex.gist(text), None)
        if not answer:
            check("steps actually declined this phrase", replies == [None] and (id(steps), "quick") not in s.host.out, text)
        return (answer or {}).get("do")
    finally: steps.late = late


check("with no steps open nobody of the others wants these words either, so none is lost", not any(map(who, SHORT)), {x: who(x) for x in SHORT})


def said(text, want):
    s.said.clear(); r = ask(s, text); check(f'"{text}" is answered out loud', r and r[0] == "done" and until(lambda: any(want in x for x in s.said), 3), (r, s.said))


said("Break this down, I can't start: tidy the kitchen", "Put one cup in the sink"); check("it comes before the other abilities have a say", [who(x) for x in SHORT] == ["steps"] * len(SHORT), {x: who(x) for x in SHORT})
said("What was I doing?", "tidy the kitchen"); said("Done.", "Fill the sink")

# ---- a question of ours is open: "done" is no yes to it, and no step either
at, r = steps.real.plan, []
t = threading.Thread(target=lambda: r.append(s.approve("Send the letter", "")), daemon=True); t.start(); until(lambda: s.pending)
check("while a question waits for his yes none of the words is ours", not any(who(x) == "steps" for x in SHORT), {x: who(x) for x in SHORT})
now = time.perf_counter(); s.here("Done.", now - .5, now); time.sleep(.5); check('"done" said into it is no yes, and the step stays', s.pending and not r and steps.real.plan is at, (r, steps.real.plan)); s.answer(False, "test"); t.join(5)
check("afterwards they are ours again", until(lambda: not s.pending) and r == [False] and who("Done.") == "steps", r)

# ---- out of the logs, and gone with "delete everything"
said("skip the step", "Wash that cup"); logs = "".join(p.read_text("utf-8", "replace") for p in (S.OUT / "data").rglob("*") if p.is_file()); check("no step stands in a file of ours", "tidy the kitchen" in logs and "Wash that cup" not in logs and "Fill the sink" not in logs)
shutil.rmtree(s.host.data / "addons-data"); check("everything deleted, which takes that folder away: the list goes as well", who("Done.") is None and steps.real.plan is None, steps.real.plan)
said("Break this down, I can't start: tidy the kitchen", "Put one cup"); said("stop the steps", "put away"); check("and then the words are free again", not any(map(who, SHORT)))
check("no thread died", not S.died, S.died); s.close(); S.clear_up()
print("FAILED: " + ", ".join(S.failed) if S.failed else "steps: all good", flush=True); os._exit(bool(S.failed))
