"""The Minecraft teammate inside TerpPilot: the real session, host, planner and add-on, with a scripted brain and the made-up practice world. No game, no voice, no window.
    python lab/mate_test.py         needs Node.js"""
import os, subprocess, sys, threading, time
from types import SimpleNamespace as Fake
import soak_test as S                       # first: its stand-ins for the driver, the brain and the internet
import app, extras, pace, parts, words
check, how, until, ask, later, seen, texts = S.check, S.how, S.until, S.ask, S.later, S.seen, S.texts
JOB = [dict(do="answer", say="The report is done.")]


def session():
    how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"], parts.NOW["addons"]["extra"] = "none", "off", ["none"], ["mate"]
    seen.clear(); s = app.Session(S.push, set(), S.OUT / "data/calls"); check("the add-on is there", isinstance(s.host.addons.get("mate"), extras.Extra), s.host.failed)
    s.said = []; s.voice = Fake(say=s.said.append, know=lambda t: None, kind="chatgpt", hush=lambda: None, hang_up=lambda: None, sure=True, close=lambda: None, start=lambda *a: "sdp", lost=lambda e: False); return s


def busy(s, words_="write the report"):
    """A job on the PC that lasts until free() is called: the brain cannot be reached so long."""
    how(claude="offline"); r = later(s, words_); until(lambda: s.active == words_); time.sleep(.2); return r
def free(): how(steps=JOB)
def goal(): return (link.goal or {}).get("do", "")
def heard(s, text): S.time.sleep(.01); s.on_voice("heard", dict(text=text, final=False)); s.on_voice("heard", dict(text=text, final=True))
def here(s, text): t = time.perf_counter(); s.here(text, t - .5, t)
def send(act="follow", **step): mate.serve(dict(do="mate", act=act, world="practice", **step), None); until(mate.there)


def alone(name, *cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000); check(name, r.returncode == 0, "\n".join((r.stdout + r.stderr).strip().splitlines()[-12:]) if r.returncode else "")


# ---- the body by itself, and the add-on by itself
folder = extras.find("mate"); alone("its reflexes, its plan, a hundred made-up worlds", "node", "--test", str(folder / "body" / "body.test.js")); alone("building in made-up worlds", "node", "--test", str(folder / "body" / "build.test.js")); alone("its first evening in made-up worlds", "node", "--test", str(folder / "body" / "evening.test.js")); alone("its own test", sys.executable, str(folder / "test.py"))
s = session(); mate = s.host.addons["mate"]; link = mate.real.link; link.command += ["--seed", "3", "--speed", "20"]
# ---- through the planner
how(steps=[dict(do="mate", act="get", what="wood", n=2), dict(do="done")]); r = ask(s, "my teammate should get two wood"); check("without the word practice nothing starts, and he hears why", link.out is None and any("does not know your Minecraft world yet" in m["what"] for m in S.got("claude")), r)
how(steps=[dict(do="mate", act="get", what="iron", n=10), dict(do="done")]); r = ask(s, "Get ten iron"); check("the sentence of the front page goes to the planner, and its step to the teammate", link.out is None and sum("does not know your Minecraft world yet" in m["what"] for m in S.got("claude")) == 2, r)
how(steps=[dict(do="mate", act="get", what="wood", n=2, world="practice"), dict(do="done")]); r = ask(s, "have my teammate in the practice world get two wood"); check("the planner's step starts it and comes back at once", r[0] == "done" and "Getting two wood in the practice world" in r[1], r)
check("it does it, and he hears so", until(lambda: any(x.startswith("Got two wood") for x in s.said), 20) and mate.real.has("wood") >= 2, s.said); how(steps=JOB); ask(s, "what is new"); check("the planner is told about it with the next request", "Minecraft teammate, in a made-up practice world" in S.got("claude")[-1]["what"])
seen.clear(); r = ask(s, "how is it going"); check("how is it going: no brain needed", r[0] == "done" and "Standing still" in r[1], r)

# ---- stop
s.state = "live"; send(); check("following keeps it busy", mate.busy() and s.host.busy()); here(s, "stop"); check("stop with only the teammate at work stops the teammate", not mate.busy() and until(lambda: s.said[-1:] == ["Standing still."]), s.said[-3:])
for way in ("here", "service"):
    send(); r = busy(s); here(s, "stop") if way == "here" else (heard(s, "stop"))
    r = r(10); check(f"stop with a job on the PC ends that job only ({way})", r and r[0] == "stopped" and goal() == "follow", (r, goal()))
    heard(s, "stop") if way == "here" else here(s, "stop"); time.sleep(.5); check("  and the same word heard a second time does not end the teammate as well", goal() == "follow", goal())
    here(s, "stop"); check("  but saying it again does", until(lambda: not goal(), 1), goal()); heard(s, "stop"); time.sleep(.4)
for text in ("stop, everybody", "Stop everything.", "okay stop all of you", "Stop! Stop everybody!"):
    send(); r = busy(s); here(s, text); r = r(10); check(f'"{text}" ends both', r and r[0] == "stopped" and not goal(), (r, goal()))
send("stay"); r = busy(s); s.said.clear(); here(s, "stop"); r = r(10); time.sleep(.4); check("one that only stands there has nothing to say about a stop", r and r[0] == "stopped" and goal() == "stay" and "Standing still." not in s.said, (r, goal(), s.said))
send(); r = busy(s); here(s, "stop everybody and scroll down"); r = r(10); check("both end, and what he wants instead comes next", r and r[0] == "stopped" and until(lambda: not goal(), 1), (r, goal())); until(lambda: not s.active and s.jobs.empty(), 10)
send(); r = busy(s); s.written("stop"); r = r(10); check("typed: the job only", r and r[0] == "stopped" and goal() == "follow", (r, goal())); s.written("stop"); check("typed once more: the teammate", not goal())
check("words that are no stop", not any(words.is_stop(x) or words.stops_all(x) for x in ("stop everybody from leaving", "everybody", "stop the music", "tell everyone to stop")))
r = []
def halt(): send(); r or r.append(busy(s)); t = time.perf_counter(); link.send("halt"); until(lambda: not link.asked); return 1000 * (time.perf_counter() - t)
quick, lag = pace.within(100, halt); check("a halt reaches the body in under 100 ms while a job runs on the PC", quick, f"{max(lag):.0f} ms at most of {len(lag)}"); s.stop(everybody=True)

# ---- what is certain is done beside the job. A creeper can come by in the practice world at any time, and it warns him then: "A creeper, I am running!"
def own(s, text): s.piece = (text, time.perf_counter()); s.turn_over(*s.piece, s.epoch)
for way, say in (("here", here), ("service", lambda s, t: (heard(s, t), s.on_voice("handoff", dict(id="x", text=t, talk=[], at=0)))), ("typed", lambda s, t: s.written(t)), ("this PC's own ears", own)):
    send(); r = busy(s); s.said.clear(); s.handed, s.piece = [], ("", 0.0); n = s.jobs.qsize(); t = time.perf_counter(); say(s, "Wait there."); ok = until(lambda: goal() == "stay", 2); took = 1000 * (time.perf_counter() - t)
    check(f"wait there, while a job runs ({way}): at once, and the job goes on", ok and s.active == "write the report" and s.jobs.qsize() == n and until(lambda: [x for x in s.said if "creeper" not in x] == ["Waiting here."], 1), (goal(), s.active, s.said, s.jobs.qsize()))
    at = link.id; way == "typed" and check("  typed words are not taken for spoken ones", s.handed != ["wait", "there"], s.handed)
    if way == "here": heard(s, "Wait there."); s.on_voice("handoff", dict(id="y", text="Wait there.", talk=[], at=0))
    if way == "service": s.here("Wait there.", time.perf_counter() - 3, s.covered - .5)
    time.sleep(.3); check("  once, although both ears heard it", link.id == at and s.jobs.qsize() == n, (link.id - at, s.jobs.qsize())); free(); r = r(30); check("  and the job ends as it should", r and r[1] == "The report is done.", r)
send(); r = busy(s); n = s.jobs.qsize(); now = time.perf_counter(); s.claims("write the report", now); s.handed = ["write", "the", "report"]; s.going = Fake(text="write the report", added="", ended=now, begun=True, hold=0, again=(0.0, 0.0))
here(s, "Wait there."); check("said right behind the order, which the voice service has not written down yet: for the teammate, and no part of the order", until(lambda: goal() == "stay", 2) and not s.going.added, (goal(), s.going.added))
heard(s, "Write the report. Wait there."); s.on_voice("handoff", dict(id="z", text="Write the report.", talk=[], at=0)); time.sleep(.3); check("  and the order does not run again when the service comes with it", s.jobs.qsize() == n and s.active == "write the report", (s.jobs.qsize(), s.active))
s.going = Fake(text="write the report and", added="", ended=time.perf_counter(), begun=True, hold=0, again=(0.0, 0.0)); at = link.id; check('  "and ... come back" is the rest of the order', not s.beside("come back") and link.id == at); s.going = None; free(); r(30)
send(); r = busy(s); at = link.id; here(s, "scroll down"); time.sleep(.2); check("what is not the teammate's waits its turn as always", link.id == at and s.active == "write the report")
s.pending = dict(put=None, heard=None, done=threading.Event(), yes=None, what="Send it", item="", job=True); at = link.id; r2 = s.beside("wait there"); check('an open question: "wait there" could be the answer, so it is no order to the teammate', words.verdict("wait there") is False and not r2, r2)
s.said.clear(); s.pending["done"].clear(); s.beside("come back"); time.sleep(.3); check("  and nothing is said into the question, nor is it answered", not s.said and not s.pending["done"].is_set() and s.pending["yes"] is None, (s.said, s.pending)); s.pending = None; free(); r(30)
mate.real.link.leave(3); r = busy(s); check("nobody there: these words are ordinary ones again", not s.beside("come back") and not s.beside("wait there")); free(); r(30)

# ---- it builds: he sees the corners, changes his mind, says yes, and changes it again. The question is his, whatever he says into it
mate.real.link.leave(3); link.command[link.command.index("--speed") + 1] = "8"; s.pending = None; s.said.clear(); seen.clear(); s.state = "live"
holds = lambda: [m for m in seen if m["t"] == "hold"]; laid = lambda: mate.real.link.state.get("bag", {}).get("dirt", 0)
how(steps=[dict(do="mate", act="build", parts=[dict(box=[0, 0, 0, 5, 3, 5], of="dirt")], world="practice"), dict(do="done")]); r = ask(s, "build a block six by six and four high over there in the practice world")
check("a building from the planner's boxes: it starts and comes back at once", r[0] == "done" and goal() == "build", r)
check("over a hundred blocks: a question, with how many", until(lambda: s.pending, 40) and "144 blocks" in holds()[-1]["what"] and s.pending["who"] == "The add-on mate", (holds(), s.said)); at = link.id
here(s, "one higher"); check('"one higher" into the question: no yes. That question is over, and the next one is about the higher one', until(lambda: len(holds()) == 2 and s.pending, 20) and "180 blocks" in holds()[-1]["what"] and link.id == at and goal() == "build", (holds(), s.said))
p = s.pending; here(s, "how is it going"); time.sleep(.3); check("  other words leave the question open", s.pending is p and not p["done"].is_set())
time.sleep(p["reads"] + .2); s.clicked(True); check("  yes: it builds", until(lambda: not s.pending, 3) and until(lambda: any("dirt short" in x for x in s.said), 10) and goal() == "build", (goal(), link.state.get("job"), s.said))
s.said.clear(); how(steps=JOB); here(s, "Not there!"); check('"not there" while it builds: it stops laying and asks where', until(lambda: any("over there" in x for x in s.said), 10) and goal() == "build" and mate.real.paused, (s.said, goal(), mate.real.paused))
here(s, "over there"); check('"over there": it goes on there', until(lambda: not mate.real.paused, 5) and goal() == "build" and link.id == at, (goal(), mate.real.paused)); here(s, "stop"); check('"stop" ends the building as everything else', until(lambda: not goal(), 5), goal())
s.said.clear(); how(steps=[dict(do="mate", act="build", parts=[dict(box=[0, 0, 0, 5, 3, 5], of="dirt")]), dict(do="done")]); ask(s, "build a block over there"); until(lambda: s.pending, 40); time.sleep(1); s.clicked(False)
check("no: it leaves it, and says so", until(lambda: "All right, I leave it." in s.said, 30) and not goal(), (s.said, goal())); mate.real.link.leave(3); link.command[link.command.index("--speed") + 1] = "20"

# ---- how long a call stays open
sleep = time.sleep; s.end = lambda why="", call=None: ended.append(why); ended = []; s.follow_account = lambda: None
def silent(his, moved): ended.clear(); s.state = "live"; s.his, s.moved = time.time() - his, time.time() - moved; until(lambda: ended, 5); return ended[:1]
check("three minutes of silence end a call, as always", silent(200, 200) == ["Nobody spoke for three minutes, so I hung up."], ended)
send("stay"); check("with a teammate there it stays open", silent(6000, 6000) == [], ended); check("two hours at most, also when the teammate reported a moment ago", silent(7300, 5) == ["Nobody spoke for two hours, so I hung up."], ended)
seen.clear(); s.his = 0; s.on_voice("said", dict(text="Got two wood.", final=True)); check("what is said to him is not him", s.his == 0); s.on_voice("heard", dict(text="nice", final=False)); check("what he says is", s.his > 0)
check("and nothing tells the bar that the call is over, so the microphone sign stays", not [m for m in seen if m["t"] == "ended"] and s.state == "live")
mate.real.link.leave(3); check("it is gone: three minutes again", silent(200, 200) == ["Nobody spoke for three minutes, so I hung up."], ended)

# ---- hanging up, and closing the program
send(); s.stop(quiet=True); check("the call is over: the teammate stands still", not goal()); send(); p = link.thread; t = time.time(); s.close(); p.join(3); check("the program closes: the body is gone within two seconds", not p.is_alive() and time.time() - t < 6, round(time.time() - t, 1))
def line(p):
    try: return p.cmdline()
    except S.psutil.Error: return []            # it ended while it was looked at
bad = [x for x in map(line, S.psutil.Process().children(recursive=True)) if "main.js" in " ".join(x)]; check("no body is left over", not bad, bad); check("no thread died", not S.died, S.died)
for p in S.psutil.Process().children(recursive=True):
    try: p.kill()
    except S.psutil.Error: pass
print("FAILED: " + ", ".join(S.failed) if S.failed else "mate: all good", flush=True); os._exit(bool(S.failed))
