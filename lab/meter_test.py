"""What was used: the numbers must be exactly those of the service. Stand-ins only: no model, no window, no sound.

    python lab/meter_test.py [part ...]         parts: claude codex api plans file call agents words
    TERPPILOT_LAB=meter python lab/aside.py lab/meter_test.py window       the whole app and its real Usage page, on the hidden desktop
"""
import json, os, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
if len(sys.argv) == 3 and sys.argv[1] == "--stand-in":
    # Claude Code, Codex or a background agent, as far as they are needed here. The tokens come from a list, so what the sum has to be is known.
    say, kind, n, of = lambda **m: (sys.stdout.write(json.dumps(m) + "\n"), sys.stdout.flush()), sys.argv[2], 0, {}
    usage = lambda n: (dict(input_tokens=100 + n, cache_creation_input_tokens=10, cache_read_input_tokens=1000 * n, output_tokens=1), dict(input_tokens=100 + n, cache_creation_input_tokens=10, cache_read_input_tokens=1000 * n, output_tokens=7 * n))
    event = lambda **e: say(type="stream_event", event=e)
    def step(n, name="Read"):                   # one turn of an agent: it reads the same file again
        event(type="message_start", message=dict(usage=usage(n)[0])); event(type="content_block_start", content_block=dict(type="tool_use", name=name))
        say(type="assistant", message=dict(content=[dict(type="tool_use", id=f"t{n}", name=name, input=dict(file_path="notes.txt"))]))
        event(type="message_delta", usage=usage(n)[1]); say(type="user", message=dict(content=[dict(type="tool_result", tool_use_id=f"t{n}", content=f"line {n} of the notes")]))
    for line in sys.stdin:
        m = json.loads(line)
        if kind == "claude":
            n += 1; event(type="message_start", message=dict(usage=usage(n)[0])); event(type="content_block_delta", delta=dict(type="text_delta", text="fine")); event(type="message_delta", delta=dict(stop_reason="end_turn"), usage=usage(n)[1])
            event(type="message_stop"); time.sleep(.3); say(type="rate_limit_event", rate_limit_info=dict(status="allowed", unifiedWindows=dict(seven_day=dict(utilization=.1 + n / 100, resetsAt=time.time() + 86400))))
            say(type="result", is_error=False, result="fine")
        elif kind == "codex" and "id" in m:
            say(id=m["id"], result={"mcpServerStatus/list": dict(data=[]), "account/read": dict(account=dict(type="chatgpt")), "thread/start": dict(thread=dict(id=f"t{m['id']}")), "account/rateLimits/read": dict(rateLimits=dict(primary=dict(usedPercent=41, windowDurationMins=300, resetsAt=time.time() + 60)))}.get(m["method"], {}))
            if m["method"] == "turn/start":
                at = m["params"]["threadId"]; n = of[at] = of.get(at, 0) + 1; say(method="item/completed", params=dict(threadId=at, item=dict(type="agentMessage", id="a", text="fine", phase="final_answer"))); time.sleep(.3)
                say(method="thread/tokenUsage/updated", params=dict(threadId=at, tokenUsage=dict(total=dict(inputTokens=500 * n, cachedInputTokens=300 * n, outputTokens=9 * n))))
                say(method="account/rateLimits/updated", params=dict(rateLimits=dict(primary=dict(usedPercent=23, windowDurationMins=10080, resetsAt=time.time() + 86400)))); say(method="turn/completed", params=dict(threadId=at, turn=dict(id="u", status="completed")))
        elif kind.startswith("agent"):
            if m["type"] == "control_request": say(type="control_response", response=dict(request_id=m["request_id"]))
            else:
                say(type="command_lifecycle", state="started", command_uuid=m["uuid"])
                if "Job:" in m["message"]["content"][0]["text"]:
                    loops = "in circles" in m["message"]["content"][0]["text"]
                    def work(loops=loops):
                        for i in range(1, 500 if loops else 4): step(i); time.sleep(.05)
                        say(type="assistant", message=dict(content=[dict(type="text", text="All read.")])); say(type="result", is_error=False, result="")
                    threading.Thread(target=work, daemon=True).start()
                elif "finish tool" in m["message"]["content"][0]["text"]: say(type="result", is_error=False, result="")
    os._exit(0)

OUT = Path(tempfile.mkdtemp(prefix="meter-", dir=os.environ.get("TERPPILOT_OUT") or None)); os.environ["TERPPILOT_SETUP"] = str(OUT / "setup.toml")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, app, brain, chatgpt, extras, hands, meter, parts, reflex, workers
failed, real = [], subprocess.Popen; os.environ["OPENAI_API_KEY"] = "practice"          # the service is a stand-in on this PC
if not hands.DRIVER.is_file(): app.Hands = lambda *_: type("NoHands", (), dict(__getattr__=lambda s, n: lambda *a, **k: dict(ok=True, data=dict(windows=[], apps=[]), text="")))()          # a new PC (GitHub's) has no driver yet, and nothing is pressed here


def popen(cmd, *a, **k):
    kind = str(cmd[0]).removeprefix("fake-") if isinstance(cmd, list) and str(cmd[0]).startswith("fake-") else ""
    return real([sys.executable, __file__, "--stand-in", "agent" if kind == "claude" and "--mcp-config" in cmd else kind], *a, **{**k, "cwd": os.getcwd()}) if kind else real(cmd, *a, **k)


subprocess.Popen = popen; accounts.program = lambda who: "fake-" + dict(claude="claude", chatgpt="codex")[who]
chatgpt.shutil = Fake(which=lambda n: "fake-codex"); chatgpt.servers = lambda: []
chatgpt.planner_overrides = lambda *a: ([], frozenset())


def check(name, ok, seen=""): print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   | {seen!r}"[:700]), flush=True); ok or failed.append(name)
def until(test, wait=10):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.02)
    return r
def book(name="data"): meter.book = b = meter.Book(); (OUT / name).mkdir(exist_ok=True); b.open(OUT / name); b.begin(); return b
def add(b, n=1): return [b.turn("X") for _ in range(n)]
def setup(text):
    import tomllib
    parts.NOW = parts.read(said=tomllib.loads(text)); return parts.NOW


def claude():
    b = book(); m = dict(use="claude", model="claude-sonnet-5-6", effort="low"); c = meter.watch(brain.ClaudeBrain(m["model"], "RULES", "low"), m); took = []
    for i in range(10):
        t = time.perf_counter(); c.ask(f"Goal: \"question {i}\"\nWindow: \"Mail - Anna\"\nHello."); took.append(time.perf_counter() - t); time.sleep(.35)
    read, old, wrote = sum(110 + n + 1000 * n for n in range(1, 11)), sum(1000 * n for n in range(1, 11)), sum(7 * n for n in range(1, 11))
    check("ten questions to Claude: the sum is exactly what it said, the last one included", until(lambda: b.now.by.get("Claude") == [10, read, old, wrote]), (b.now.by, [10, read, old, wrote]))
    check("no answer waited for the numbers, which come 0.3 s later", max(took[1:]) < .25, took)
    check("how much of the plan is used, as Claude says it", b.current()[:1] and b.current()[0]["used"] == 20 and b.current()[0]["what"] == "this week", b.current())
    c.drop()


def codex():
    b = book(); m = dict(use="chatgpt", model="gpt-6.2-sol", effort="low"); c = meter.watch(brain.CodexBrain(m["model"], "RULES", "low"), m)
    for i in range(10): c.ask(f"question {i}")
    check("ten questions to ChatGPT: the sum is exactly what it said", until(lambda: b.now.by.get("ChatGPT") == [10, 5000, 3000, 90]), b.now.by)
    check("its plan as well", b.current() and b.current()[0]["used"] == 23 and b.current()[0]["who"] == "ChatGPT", b.current())
    c.ask("one more"); t = threading.Thread(target=c.ask, args=("given up",)); t.start(); time.sleep(.1); early = c.late; c.drop(); check("a stop while the tokens of the answer before are still being read counts for the question that waits", early and c.unwanted == c.number == 12, (early, c.unwanted, c.number)); t.join(5); check("and the count goes on right", until(lambda: b.now.by.get("ChatGPT") == [12, 6000, 3600, 108]), b.now.by); c.kill()


GOT, USED, WAY = [], [], ["{\"do\":\"answer\",\"say\":\"Fine.\"}"]
class Proxy(BaseHTTPRequestHandler):
    """The service, which counts for itself."""
    def log_message(self, *_): pass
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b'{"data":[{"id":"far"}]}')
    def do_POST(self):
        got = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); GOT.append(got); n = len(GOT); USED.append((sum(len(str(m["content"])) + 6000 * isinstance(m["content"], list) for m in got["messages"]) // 4 + n, n, 2 * n)); self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for x in (dict(choices=[dict(index=0, delta=dict(content=WAY[0]), finish_reason="stop")]), dict(choices=[], usage=dict(prompt_tokens=USED[n - 1][0], completion_tokens=2 * n, total_tokens=0, prompt_tokens_details=dict(cached_tokens=n)))):
            self.wfile.write(f"data: {json.dumps(dict(id='x', object='chat.completion.chunk', created=1, model='far', **x))}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


server = ThreadingHTTPServer(("127.0.0.1", 0), Proxy); threading.Thread(target=server.serve_forever, daemon=True).start(); FAR = f"http://127.0.0.1:{server.server_port}/v1"
# With "api" an address counts as somewhere else, with "local" as this PC, wherever it is. That is how both can be had here
AWAY = f'[brain]\nuse="api"\naddress="{FAR}"\nmodel="far"\n[voice]\nuse="none"\n[ears]\nuse="off"\n[addons]\nuse=["privacy","meter"]\n'; HOME = AWAY.replace('"api"', '"local"')


def session(text, name="data"):
    setup(text); PUSHED.clear(); s = app.Session(lambda **m: PUSHED.append(m), None, OUT / name / "calls"); return s
PUSHED = []


def api():
    book("api"); setup(AWAY); b = meter.book; GOT.clear(); USED.clear(); c = brain.make("brain", "RULES")
    for i in range(30): c.ask(f"question {i}", picture="iVBORw0KGgo=" if i % 3 == 0 else None)
    check("30 questions with an API key, a third with a picture: the sum is that of the service", len(GOT) == 30 and list(b.now.by.values()) == [[30, *map(sum, zip(*USED))]], (b.now.told(), len(GOT)))
    s = session(AWAY, "api"); n, was = len(GOT), sum(x[0] for x in b.now.by.values()); r = s.errand("what does it say in the middle of this window", 30); check("a real request counts each question that went out", r["say"] == "Fine." and len(GOT) > n and sum(x[0] for x in b.now.by.values()) - was == len(GOT) - n, (r, b.now.told(), len(GOT) - n)); s.close()
    book("home"); setup(HOME); c = brain.make("brain", "RULES"); [c.ask("hello") for _ in range(3)]; u = meter.book.look()
    check("everything on this PC: three questions, and no tokens of a plan in what it says", u["call"]["by"]["This PC"][0] == 3 and "3 questions" in meter.book.aloud() and "tokens" not in meter.book.aloud(), (u, meter.book.aloud()))


def plans():
    b = book("plans"); again = time.time() + 5000; b.codex([dict(limitId="codex", primary=dict(usedPercent=79, windowDurationMins=300, resetsAt=again), secondary=None)]); quiet = b.near()
    said = []
    for n in (80, 85, 90, 96, 97, 100): b.codex([dict(limitId="codex", primary=dict(usedPercent=n, windowDurationMins=300, resetsAt=again + n % 2))]); said.append(b.near())
    check("a word when the end comes near: at 80 and at 95 percent, once each", not quiet and [bool(x) for x in said] == [True, False, False, True, False, False] and said[0] == "Your ChatGPT plan is 80% used for these 5 hours", (quiet, said))
    b.claude(dict(unifiedWindows=dict(five_hour=dict(utilization=.99, resetsAt=time.time() - 5)))); check("a limit that has started again is not told any more", not any(p["who"] == "Claude" for p in b.current()), b.current())
    for odd in ({}, dict(unifiedWindows=[1]), dict(unifiedWindows=dict(five_hour=None)), dict(rateLimitType=3, utilization="x")): b.claude(odd)
    b.codex([dict(primary="x")]); b.codex(None); check("numbers in a form nobody knows break nothing", b.look()["plans"], b.plans)


def file():
    b = book("file"); b.live(); e = add(b, 50); [b.spent(x, 100 + i, i, 3) for i, x in enumerate(e)]; time.sleep(.2); b.stop(); b.save(); was = b.today().told()
    check("50 questions: the sum of today is the sum of what was sent", was["by"]["X"] == [50, sum(100 + i for i in range(50)), sum(range(50)), 150], was)
    text = (OUT / "file/usage.json").read_text(); check("the file has numbers only", list(json.loads(text).values()) == [was], text)
    b = meter.Book(); b.open(OUT / "file"); check("after a restart today goes on from there", b.today().by == was["by"], b.today().told()); add(b); check("and counts on", b.today().by["X"][0] == 51 and b.now.by["X"][0] == 1)
    old = {meter.day(time.time() - 86400 * d): dict(call=60, by=dict(X=[1, 1, 0, 1])) for d in range(12)}; (OUT / "file/usage.json").write_text(json.dumps(old)); b.open(OUT / "file"); check("seven days are counted, older ones go", b.week().call == 420, b.week().told())
    b.days = {meter.day(time.time() - 86400 * 7 * d): meter.Count(dict(call=60, by=dict(X=[1, 1, 0, 1]))) for d in range(6)}; week = b.look()["week"]; b.dirty = True; b.save()
    check("used once a week and never closed: this week is this week, not the last seven days it was used", week["call"] == 60 and len(json.loads((OUT / "file/usage.json").read_text())) == 1, week)
    for bad in ("", "[1]", '{"2099-01-01": 3}', '{"2099-01-01": {"call": 1, "by": {"X": [1]}}}'):
        (OUT / "file/usage.json").write_text(bad); b = meter.Book(); b.open(OUT / "file"); add(b); check(f"a damaged file is no trouble: {bad[:28]!r}", b.today().by["X"][0] == 1 and b.aloud())
    b.live(); b.forget(); u = b.look(); check("delete everything: nothing is left, and nothing breaks", not u["week"]["by"] and u["week"]["call"] < 1 and u["live"], u)
    import pc
    b = book("erased"); add(b); b.save(); add(b)
    writing, erased, keep = threading.Event(), threading.Event(), pc.keep
    def slow(path, text):
        writing.set(); erased.wait(.5); keep(path, text)
    pc.keep = slow
    try:
        t = threading.Thread(target=b.save); t.start(); started = writing.wait(2)
        b.forget(); b.path.unlink(missing_ok=True); erased.set(); t.join(2)
        check("a save already under way cannot bring the numbers back after deletion", started and not t.is_alive() and not b.path.exists())
    finally: pc.keep = keep
    clock = meter.time = Clock()              # its thread looks every half minute, and then the lid is closed for a night
    try:
        b = book("asleep"); b.live()
        for _ in range(8): clock.on += 30; b.save(30)
        clock.on += 8 * 3600; b.stop(); n = b.today().call; check("a call of four minutes, and then the PC sleeps for eight hours: that is no call of eight hours", 239 < n < 305, n)
    finally: meter.time = time
    for nonsense, want in (('{"silence": "soon"}', 3), ('{"silence": true}', 3), ('{"silence": 0}', 1), ('[]', 3), ('{"silence": 5}', 5)): (OUT / "file/settings.json").write_text(nonsense); check(f"the limit from {nonsense}", meter.limit(OUT / "file", "silence") == want, meter.limit(OUT / "file", "silence"))


class Clock:
    """The time of the session, so that ten minutes take none. The thread that looks after it would take such a jump for a sleep, so it is off here: head_test.py has it."""
    def __init__(self): self.on = 0.0
    def __getattr__(self, name): return getattr(time, name)
    def time(self): return time.time() + self.on
    def monotonic(self): return time.monotonic() + self.on
    def perf_counter(self): return time.perf_counter() + self.on


def call():
    d = OUT / "call"; d.mkdir(exist_ok=True); (d / "settings.json").write_text(json.dumps(dict(silence=10))); app.Session.watch_idle = lambda self: None; s = session(AWAY, "call"); clock = app.time = Clock(); s.follow_account = lambda: None
    def live(): s.state, s.moved, s.counted, s.warned, s.pending = "live", clock.time(), clock.monotonic(), None, None; s.call += 1; PUSHED.clear()
    def tv(minutes, ask_at=None):               # a television that talks all the time, a sentence every ten seconds
        begun = clock.on
        while clock.on - begun < 60 * minutes and s.state == "live":
            clock.on += 10; s.on_voice("heard", dict(text="and now the weather", final=False))
            if ask_at and clock.on - begun == 60 * ask_at: s.errand_ = s.on_voice("said", dict(text="It is nine.", final=True))
            s.limits()
        return (clock.on - begun) / 60
    ended = lambda: next((m["why"] for m in PUSHED if m["t"] == "ended"), "")
    try:
        live(); n = tv(30); check("a television talks on, and nobody asks anything: the call ends on time", 10 <= n <= 10.5 and ended() == "Nobody asked me anything for 10 minutes, so I hung up.", (n, ended()))
        live(); n = tv(30, 9); check("somebody asks at minute 9: it counts from there", 19 <= n <= 19.5, n)
        (d / "settings.json").write_text("{}"); live(); clock.on += 170; s.moved = clock.time(); clock.on += 175; s.limits(); up = s.state; clock.on += 10; s.limits(); check("the usual three minutes: a word at 2:50 keeps it open, and then it closes by 3:05", up == "live" and s.state == "idle", (up, s.state))
        live(); clock.on += 181; s.wrote = clock.perf_counter() - 1; s.limits(); up = s.state; clock.on += 10; s.limits(); check("he is in the middle of a sentence just then: a few seconds more, not for ever", up == "live" and s.state == "idle", (up, s.state))
        (d / "settings.json").write_text(json.dumps(dict(longest=30, silence=60))); s.speak = lambda *_: None
        for yes in (True, False):
            live(); clock.on += 25 * 60; s.limits(); near = [m["text"] for m in PUSHED if m["t"] == "note"]; clock.on += 6 * 60; s.limits(); until(lambda: s.pending); card = next((m for m in PUSHED if m["t"] == "hold"), {}); s.limits(); s.answer(yes, "click"); until(lambda: not s.pending); time.sleep(.2)
            check(f"30 minutes are up: it says so before, asks once, and a {'yes goes on' if yes else 'no ends the call'}", len(near) == 1 and card.get("what") == "Go on with this call" and (s.state == "live") == yes and sum(m["t"] == "hold" for m in PUSHED) == 1, (near, card, s.state))
            if yes: clock.on += 29 * 60; s.moved = clock.time(); s.limits(); time.sleep(.1); a = s.pending; clock.on += 2 * 60; s.limits(); check("and asks again after another 30", not a and until(lambda: s.pending), a); s.answer(False, "click"); until(lambda: s.state == "idle")
        live(); clock.on += 31 * 60; s.limits(); until(lambda: s.pending); first = s.pending; s.wants_else("open my mail") and s.answer(False, "later"); again = until(lambda: s.pending and s.pending is not first and s.pending); up = s.state; s.end(); gone = until(lambda: not s.pending, 3)
        check("he asks for something else meanwhile: that comes first, the question is put again, and it goes away with the call", first and first["done"].is_set() and again and up == "live" and gone and s.state == "idle", (again, up, gone))
        live(); (d / "settings.json").write_text(json.dumps(dict(silence=3))); s.his = clock.time(); s.host.addons["mate"] = type("Mate", (extras.Extra,), dict(__init__=lambda x: None, there=lambda x: True, busy=lambda x: False, stop=lambda x, *a: None))(); clock.on += 3600; s.limits(); up = s.state; clock.on += 3700; s.limits(); s.host.addons.pop("mate")
        check("a teammate in a game keeps the call for two hours, as before", up == "live" and s.state == "idle" and ended() == "Nobody spoke for two hours, so I hung up.", (up, s.state, ended()))
        live(); s.active = "a long job"; clock.on += 3 * 3600; s.limits(); check("never in the middle of a job", s.state == "live" and not s.pending); s.active = None
        live(); s.host.addons["handover"] = s.host.handover = Fake(turn=Fake(goal="book it")); clock.on += 300; s.limits(); up = s.state; s.host.handover.turn = None; s.limits(); s.host.addons.pop("handover"); check("nor while he signs in for a request that waits for him", up == "live" and s.state == "idle", (up, s.state))
        # a call drops and the first try to call again fails. He presses Talk an hour later, or a minute later
        (d / "settings.json").write_text(json.dumps(dict(longest=30, silence=60))); was, s.alone, s.voice = (s.alone, s.voice), False, Fake(hang_up=lambda: None, lost=lambda e: False, kind="chatgpt", hush=lambda: None)
        def rings(*a): raise RuntimeError("nobody answers")
        for later, same in ((3600, False), (60, True)):
            s.goes_on = False; s.voice.start = lambda *a: "sdp"; s.start("v=0", None); first = s.counted; clock.on += 25 * 60; s.moved = clock.time(); s.finish("dropped", kept=True); s.voice.start = rings
            try: s.start("v=0", None)
            except RuntimeError: pass
            clock.on += later; s.voice.start = lambda *a: "sdp"; s.start("v=0", None); PUSHED.clear(); gone = clock.monotonic() - s.counted; s.limits(); time.sleep(.1); check(f"a call after one that dropped {later // 60} minutes ago: {'the same one' if same else 'a new one, and its time starts at zero'}", (s.counted == first) == same and not s.pending, (round(gone), PUSHED)); s.end()
        s.alone, s.voice = was
        (d / "settings.json").write_text("{}"); s.state = "idle"
    finally: app.time = time
    # what he says, through the real session. The brain would answer "Fine."
    n = len(GOT); r = s.errand("how much have I used today", 20); check("\"how much have I used\": an answer without a model", r["say"].startswith("Today: ") and "question" in r["say"] and len(GOT) == n, (r, len(GOT) - n))
    r = s.errand("show me what you sent to the cloud", 20); check("\"show me what you sent\": the page Last request opens", any(m["t"] == "shell" and m.get("page") == "last" for m in PUSHED) and len(GOT) == n and "Earlier" in r["say"], r)
    r = s.errand("hang up after five minutes of silence", 20); m = next((m for m in PUSHED if m["t"] == "limit"), {}); check("\"hang up after five minutes of silence\"", (m.get("what"), m.get("to")) == ("silence", 5) and "5 minutes" in r["say"] and len(GOT) == n, (r, m))
    srv = app.Server(port=47000 + os.getpid() % 500, logs=d / "calls"); srv.push(**m); check("and it is kept", meter.limit(d, "silence") == 5, (d / "settings.json").read_text())
    srv.set(quiet=False); check("no other switch in the settings has the name of a limit", meter.limit(d, "silence") == 5 and srv.settings["quiet"] is False and all(type(srv.settings[k]) is int for k in meter.LIMITS), srv.settings); s.close()
    import asyncio
    class Window:                               # one of the two that are connected
        def __init__(self): self.got = []
        async def send_json(self, m): self.got.append(m["t"])
    panel, srv.socket = Window(), Window(); srv.others = {panel: "panel"}; [asyncio.run(srv.send(dict(t=t))) for t in ("meter", "note")]
    check("the numbers go to the panel and not to the bar", panel.got == ["meter", "note"] and srv.socket.got == ["note"], (panel.got, srv.socket.got))


def agents():
    """The scripted agent reads the same file over and over. Its team, its Claude Code pipe and its end are the real code."""
    d = OUT / "agents"; d.mkdir(exist_ok=True); workers.WORK = d / "work"; workers.Workers.ready = lambda team: team.tools.set(); workers.Claude.__init__.__globals__["bundle"] = workers.bundle; b = book("agents"); told = []
    host = Fake(data=d, said="read the notes", push=lambda **m: None, say=told.append, know=lambda t: None, approve=lambda *a: False, log=lambda *a, **k: None, session=None)
    for steps, ask, name in ((5, "in circles", "loop"), (None, "in circles", "free"), (5, "a short one", "short")):
        (d / "settings.json").write_text(json.dumps(dict(agent_steps=steps) if steps else {})); team = workers.Workers(host); told.clear(); n = b.now.by.get("Claude", [0])[0]; team.serve(dict(do="work", act="start", name=name, ask=f"Read the notes {ask}"), None)
        until(lambda: team.all, 5); x = team.all[-1]; begun = until(lambda: x.steps, 20) and time.time()
        if name == "loop":
            until(lambda: x.state not in workers.BUSY and told, 10); check("a limit of 5 steps: it ends after exactly 5, and says so", x.state == "failed" and x.steps == 5 and "stopped at its limit of 5 steps" in x.result and any("limit of 5 steps" in t for t in told), (x.state, x.steps, x.result, told)); check("within ten seconds", time.time() - begun < 10, time.time() - begun)
            check("its program is gone", until(lambda: not x.claude), x.claude); say = team.used(); check("\"how much have my agents used\"", (team.quick("how much have my agents used") or {}).get("act") == "used" and "loop" in say and "5 steps" in say and "tokens" in say and "$" not in say, say)
            check("its tokens are those of its turns", x.tokens == sum(110 + i + 1000 * i + 7 * i for i in range(1, x.steps + 1)) or x.tokens == sum(110 + i + 1000 * i + 7 * i for i in range(1, x.steps + 1)) + 110 + 6 + 6000 + 1, x.tokens)
        elif name == "free": time.sleep(2.5); check("failure control: without that setting it goes on past 5", x.state in workers.BUSY and x.steps > 5 and x.most == dict(minutes=60, steps=300), (x.state, x.steps, x.most)); x.stop()
        else: until(lambda: x.state not in workers.BUSY, 10); check("one that stays below the limit ends as always", x.state == "done" and x.steps == 3, (x.state, x.steps, x.result))
        team.close()
    team = workers.Workers(host); x = workers.Worker(team, "slow", "x"); x.state, x.begun = "working", time.time(); was, meter.limit = meter.limit, lambda data, name: .02; x.fail = lambda why: told.append(why); team.watch(x); time.sleep(1.6); meter.limit = was
    check("the minutes end it as well", "limit of 0.02 minutes" in told[-1], told[-2:]); team.close()


def words():
    q = lambda text: meter.Meter(Fake()).quick(reflex.plain(text), None)
    for text, act in (("How much have I used today?", "used"), ("how long is this call", "used"), ("how much of my plan is left", "used"), ("How much of my Claude plan is left?", "used"), ("What exactly did you send to the cloud?", None), ("Show me exactly what you sent to Anthropic in this call", "last"), ("open the usage page", "usage"), ("Open your settings.", "settings"), ("show me TerpPilot's settings", "settings"),
                      ("ask me again after thirty minutes of a call", ("longest", 30)), ("limit calls to an hour", ("longest", 60)), ("remove the limit on calls", ("longest", 0)), ("don't limit my calls", ("longest", 0)), ("stop listening after two minutes of quiet", ("silence", 2)), ("limit my agents to 20 minutes", ("agent_minutes", 20)), ("limit agents to 100 steps", ("agent_steps", 100))):
        r = q(text) or {}; got = (r["what"], r["to"]) if r.get("act") == "limit" else r.get("page") or r.get("act"); check(f"{text!r}", got == act, r)
    for text in ("open the settings", "open my settings", "open the bluetooth settings", "show me what you sent", "how much have I used my bike", "how much is my plan at Vodafone", "what did you send to Anna", "show me what Anna sent", "hang up", "how long is this video", "limit the volume to 20", "how much disk space have I used", "send my usage report to Sam", "remind me after two minutes of calling Sam to hang up", "hang up after five seconds of quiet", "how much have I spent today", "what went out", "remind me after ten minutes of the call"):
        check(f"not for it: {text!r}", q(text) is None, q(text))


def window():
    """The page itself, in the real shell: the numbers, the line at the bottom, the limits, the way to what was sent, and the word in the bar."""
    import bar_test
    shots = Path(os.environ.get("METER_SHOTS") or OUT); shots.mkdir(parents=True, exist_ok=True)
    (OUT / "setup.toml").write_text(AWAY.replace('["privacy","meter"]', '["privacy","meter","hello"]'), "utf-8"); parts.NOW = None; app.DATA = OUT / "win"; srv = app.Server(port=47655, logs=OUT / "win" / "calls")

    def ready(srv):
        js = lambda code, at="panel": bar_test.ask(srv, window=at, js=code); shot = lambda name: (time.sleep(.3), bar_test.ask(srv, window="panel", picture=str(shots / f"{name}.png"))); text = lambda: js("$('main').innerText")
        try:
            until(lambda: getattr(srv, "windows", None), 40); s = srv.session; GOT.clear(); USED.clear(); meter.book.begin(); meter.book.live()
            for q in ("say who you are", "what is two and two"): s.errand(q, 30)
            n = len(GOT)
            meter.book.codex([dict(limitId="codex", primary=dict(usedPercent=41, windowDurationMins=300, resetsAt=time.time() + 5000), secondary=dict(usedPercent=84, windowDurationMins=10080, resetsAt=time.time() + 86400 * 3))])
            r = s.errand("show me my usage", 20); check("he says it, and the page opens", until(lambda: "panel" in srv.others.values(), 20) and until(lambda: "Last 7 days" in (text() or "")), r); shot("usage")
            foot = until(lambda: js("$('foot').textContent"), 5); check("the line at the bottom", foot.startswith("This call: ") and f"{n} questions" in foot and "tokens" in foot, foot)
            check("the plan that is nearly used up is amber, the other is not", js("[...document.querySelectorAll('.plan')].map(e=>e.classList.contains('near')).join()") == "false,true", text())
            said = until(lambda: next((m["text"] for _, m in list(srv.seen.queue) if m.get("t") == "note" and "plan is" in m["text"]), ""), 8); check("and the bar said a word about it, once", said == "Your ChatGPT plan is 84% used for this week", said)
            r = s.errand("show me what you sent to the cloud", 20); check("and from there to what was sent, word for word", until(lambda: js("location.hash") == "#last" and "Last request" in (text() or ""), 8), (r, js("location.hash"))); earlier = lambda: js("[...document.querySelectorAll('button')].find(b=>b.textContent==='Earlier').click();1")
            for shown in ("show me what you sent", "show me my usage"): until(lambda: shown in (text() or ""), 8); earlier()
            check("two back is the question before those, with what the model was sent", until(lambda: "what is two and two" in (text() or "") and "It was sent" in text(), 8), text()); shot("last")
            js("location.hash='settings';1"); until(lambda: "Limits" in text()); js("(()=>{const e=[...document.querySelectorAll('[data-k]')].find(e=>e.dataset.k==='limit silence');e.value='10';e.onchange();return 1})()"); check("a limit chosen in the settings is in force", until(lambda: meter.limit(OUT / "win", "silence") == 10, 5)); js("[...document.querySelectorAll('h2')].find(e=>e.textContent==='Limits').scrollIntoView({block:'center'});1"); shot("limits")
            for page in ("settings", "usage"): js(f"location.hash='{page}';1"); time.sleep(.4); check(f"nothing sticks out on the page {page}", js("$('main').scrollWidth<=$('main').clientWidth"), page)
            trouble = [m for _, m in list(srv.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", not trouble, trouble)
        except Exception: import traceback; traceback.print_exc(); check("window ran", False)
        print(f"FAILED: {', '.join(failed)}" if failed else "window: all good", flush=True); srv.closed.set()
    def stuck():                                # it says why it did not start, instead of waiting for ever
        until(lambda: any(m.get("t") == "broken" for _, m in list(srv.seen.queue)) or srv.session, 60); why = [m for _, m in list(srv.seen.queue) if m.get("t") == "broken"]
        if why or not srv.session: check("it started", False, why); srv.closed.set()
    threading.Thread(target=stuck, daemon=True).start()
    app.os._exit = lambda code: sys.exit(bool(failed)); app.main(srv, OUT / "win", ("--test",), ready)


ALL = dict(claude=claude, codex=codex, api=api, plans=plans, file=file, call=call, agents=agents, words=words)
if __name__ == "__main__":
    if sys.argv[1:] == ["window"]: window()
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True)
        try: ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
    import psutil, shutil
    for p in psutil.Process().children(recursive=True):
        try: p.kill()
        except psutil.NoSuchProcess: pass
    shutil.rmtree(OUT, ignore_errors=True); print(f"FAILED: {', '.join(failed)}" if failed else "meter: all good", flush=True); os._exit(bool(failed))
