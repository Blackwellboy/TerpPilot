"""A model server that is busy, restarts, loads its model or is set up a little wrong: a pretend one on this PC says what the real ones say. Costs nothing, opens nothing.

    python lab/busy_test.py [part ...]        parts: busy drop loading wrong room odd claude goes_on awake
"""
import email.utils, json, re, sys, threading, time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import brain, busy, line, pilot
good, TOLD = [], []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


class Server(BaseHTTPRequestHandler):
    """`plan` is a list: what to do with one question after the other. When it is empty, it answers as a healthy one does."""
    protocol_version, plan, got, models, pings = "HTTP/1.1", [], [], None, []

    def log_message(self, *_): pass
    def handle(self):
        try: super().handle()
        except OSError: pass

    def reply(self, status, said, head=()):
        out = said.encode() if isinstance(said, str) else json.dumps(said).encode()
        self.send_response(status); self.send_header("Content-Type", "text/plain" if isinstance(said, str) else "application/json"); [self.send_header(*h) for h in dict(head).items()]
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

    def do_GET(self):
        self.pings.append(self.path); self.reply(200, dict(models=self.models)) if self.models is not None else self.reply(404, "404 page not found")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/generate": self.pings.append(body); [m.update(expires_at=soon(300)) for m in self.models]; return self.reply(200, dict(done=True, done_reason="load"))
        self.got.append(body); plan = self.plan.pop(0) if self.plan else {}
        if plan.get("status"): return self.reply(plan["status"], plan.get("said", dict(error=dict(message="no"))), plan.get("head", {}))
        if plan.get("hang up"): self.close_connection = True; return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        def raw(b): self.wfile.write(f"{len(b):x}\r\n".encode() + b + b"\r\n"); self.wfile.flush()
        def put(d, name=""): raw((f"event: {name}\n" if name else "").encode() + b"data: " + (d if isinstance(d, str) else json.dumps(d)).encode() + b"\n\n")
        said = plan.get("say", ["Hel", "lo."])
        if self.path.endswith("/messages"):
            put(dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="m", content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=5, output_tokens=1))), "message_start")
            put(dict(type="content_block_start", index=0, content_block=dict(type="text", text="")), "content_block_start")
            for w in said: put(dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=w)), "content_block_delta")
            if plan.get("breaks"): time.sleep(.1); self.close_connection = True; return
            put(dict(type="content_block_stop", index=0), "content_block_stop"); put(dict(type="message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=2)), "message_delta")
            put(dict(type="message_stop"), "message_stop")
        else:
            piece = lambda **k: dict(dict(id="1", object="chat.completion.chunk", created=1, model="m"), **k)
            for w in said: put(piece(choices=[dict(index=0, delta=dict(content=w), finish_reason=None)]))
            if plan.get("breaks"): time.sleep(.1); self.close_connection = True; return
            for d in plan.get("then", ()): put(piece(**d) if "error" not in d else d)
            if plan.get("fails"): put(dict(error=plan["fails"]))
            put(piece(choices=[dict(index=0, delta={}, finish_reason="stop")]))
            usage = plan.get("usage", dict(prompt_tokens=9999, completion_tokens=2, total_tokens=3))
            if usage is not None: put(piece(choices=plan.get("choices", []), usage=usage))
            put("[DONE]")
        raw(b"") if not plan.get("breaks") else None


server = ThreadingHTTPServer(("127.0.0.1", 0), Server); threading.Thread(target=server.serve_forever, daemon=True).start()
ROOT, S, AT = f"http://127.0.0.1:{server.server_port}", Server, "Your model server"
soon = lambda s: (datetime.now(timezone.utc) + timedelta(seconds=s)).isoformat()
busy.tell = lambda text, aloud=False: TOLD.append(text)
import os; os.environ["TERP_PRACTICE"] = "practice"
def local(system="Rules.", **k): return brain.OpenBrain("qwen", system, ROOT + "/v1", **k)
def claude():
    b = brain.AnthropicBrain("claude-sonnet-5-6", "Rules.", "TERP_PRACTICE"); b.client = b.client.with_options(base_url=ROOT); return b


def ask(b, *plan, text="Hi"):
    """How one question goes: the answer or what he is told, how long it took, how often the server was asked, and what was said on the bar."""
    S.plan[:], n, start = plan, len(S.got), time.perf_counter(); TOLD.clear(); heard = []
    try: r = b.ask(text, heard.append)["text"]
    except Exception as e: r = str(e) if isinstance(e, (line.Down, brain.Refused)) else repr(e)
    S.plan.clear(); return Fake(say=r, s=time.perf_counter() - start, n=len(S.got) - n, told=list(TOLD), heard="".join(heard))


def after(s, status=429, said=None): return dict(status=status, said=said or dict(error=dict(message="slow down")), head={"Retry-After": str(s)})


def busy_(make=local, where=AT, much="that is too much right now"):
    b = make(); r = ask(b, dict(status=429)); check("too much, and no word on how long: one short wait, and once more", r.say == "Hello." and r.n == 2 and 1.8 < r.s < 4, r)
    check("  he is told that it waits", r.told == [f"{where} is busy. I ask again in 2 seconds."], r.told)
    r = ask(b, after(1, 503)); check("a short wait is as long as the server says", r.say == "Hello." and .9 < r.s < 1.8, r)
    r = ask(b, after(0)); check("  or none", r.say == "Hello." and r.s < .8 and not r.told, r)
    r = ask(b, after(40)); check("a long one is told instead of waited for", r.n == 1 and r.s < 1 and much in r.say and r.say.endswith("Ask me again in 40 seconds."), r)
    r = ask(b, after(email.utils.format_datetime(datetime.now(timezone.utc) + timedelta(minutes=9, seconds=30), usegmt=True))); check("  also when it is a time on the clock", r.n == 1 and "about 10 minutes" in r.say, r)
    r = ask(b, after(1), after(1)); check("after the second time it is told", r.n == 2 and much in r.say and "seconds" not in r.say, r)
    r = ask(b, dict(status=503), dict(status=503)); check("the same for one that is overloaded", r.n == 2 and re.search("overloaded right now|busy with something else", r.say), r)
    r = ask(b, dict(status=500)); check("a hiccup costs half a second and no word", r.say == "Hello." and r.s < 1.2 and not r.told, r)
    r = ask(b, dict([("hang up", 1)])); check("a connection that died while nobody used it as well", r.say == "Hello." and r.s < 1.2 and r.n == 2, r)
    talk = len(b.talk); threading.Timer(.4, b.drop).start(); r = ask(b, after(6)); check("stop ends the wait at once, and nothing more is asked", r.s < .9 and r.n == 1 and r.heard == "", r)
    check("  the question stays only where the pilot was told so", len(b.talk) - talk == (2 if b.keeps else 0), b.talk[talk:]); r = ask(b); check("  and the next one is answered", r.say == "Hello.", r)
    threading.Timer(.4, b.kill).start(); r = ask(b, after(6)); check("ending it does too", r.s < .9 and r.n == 1 and b.gone(), r)


def quota():
    r = ask(local(key="TERP_PRACTICE"), dict(status=429, said=dict(error=dict(message="You exceeded your current quota, please check your plan and billing details.", code="insufficient_quota"))))
    check("no credit left is not a matter of waiting", r.n == 1 and "no credit left" in r.say, r)


    minute = "You exceeded your current quota, please check your plan and billing details. Quota exceeded for metric: free_tier_requests, limit: 15. Please retry in 36.7s."
    r = ask(local(key="TERP_PRACTICE"), *[dict(status=429, said=dict(error=dict(message=minute)))] * 2); check("  but Gemini's limit for a minute is, though it begins with the same words", "says that is too much right now" in r.say, r)
    r = ask(local(), after(10 ** 300)); check("a wait without end is not read out digit by digit", r.n == 1 and r.say.endswith("Ask me again in more than two days."), r)
    zone = busy.hint(Fake(response=Fake(headers={"retry-after": email.utils.format_datetime(datetime.now(timezone(timedelta(hours=9))).astimezone(timezone.utc).replace(tzinfo=None) + timedelta(seconds=600))}))); check("a time without a zone is UTC, wherever this PC is", 590 < zone <= 600, zone)


def drop():
    b = local(); n = len(b.talk); r = ask(b, dict(say=["click 3\n"], breaks=True)); check("it breaks off in the middle of an answer: never asked again by itself", r.n == 1 and r.heard == "click 3\n" and "broke off in the middle" in r.say, r)
    check("  the question does not stay, and the brain is still good", len(b.talk) == n and not b.gone() and ask(b).say == "Hello.", b.talk)
    where = (AT, "127.0.0.1", server.server_port); g = line.guard(local(), where); S.plan[:] = [dict(say=["click 3\n"], breaks=True)]
    try: g.ask("Hi"); e = None
    except Exception as x: e = x
    check("  the request may go on with it, because something answers there", isinstance(e, line.Away) and e.back(1), e)
    r = ask(b, dict(say=["click 3\n"], fails=dict(message="the model runner has unexpectedly stopped"))); check("a server that says in the middle that it cannot go on", r.n == 1 and "broke off in the middle" in r.say, r)


def loading():
    said = dict(error=dict(code=503, message="Loading model", type="unavailable_error"))
    r = ask(local(), *[dict(status=503, said=said)] * 3); check("llama.cpp loads its model: it is waited for, and said once", r.say == "Hello." and r.n == 4 and r.told == [f"{AT} is still loading the model. I go on when it is ready."], r)
    was, busy.LOAD = busy.LOAD, 1.5; r = ask(local(), *[dict(status=503, said=said)] * 9); busy.LOAD = was; check("  not for ever", "is still loading qwen" in r.say and r.s < 4, r)
    r = ask(local(), dict(say=[], fails=dict(message="Error loading model: the file is damaged"))); check("  nor is one that failed to load asked for again and again", r.n == 1 and r.s < 1, r)
    b = local(); b.form = dict(type="json_object"); r = ask(b, dict(status=503, said=said)); check("  and the form of a step has nothing to do with it", r.say == "Hello." and "response_format" in S.got[-1], S.got[-1])
    check("Ollama says nothing while it loads: five minutes are allowed", local().client.timeout.read == 300 and local(key="TERP_PRACTICE").client.timeout.read == 180)


def wrong():
    none = dict(error=dict(message="No models loaded. Please load a model in the developer page or use the 'lms load' command.", code="model_not_found"))
    for status in (400, 404):
        b = local(); b.at_once(); r = ask(b, dict(status=status, said=none)); check(f"LM Studio without a model says so ({status}), and nothing else is tried", r.n == 1 and r.say == f"{AT} has no model loaded. Load qwen there, then ask me again." and "reasoning_effort" in b.more, r)
    r = ask(local(), dict(status=404, said="404 page not found")); check("an address without /v1 is not a missing model", "no model is asked at that address" in r.say and "has no model" not in r.say, r)
    r = ask(local(), dict(status=404, said=dict(error=dict(message='model "qwen" not found, try pulling it first')))); check("a missing model still is", r.say == f"{AT} has no model called qwen. Check its name against the server's model list in Settings under Brain.", r)
    for status, reason in ((400, dict(message="Model qwen is not currently loaded")), (503, dict(code="model_not_loaded"))):
        r = ask(local(), dict(status=status, said=dict(error=reason)))
        check("the server answers but this model needs loading", r.n == 1 and r.say == f"{AT} answers, but qwen is not loaded. Load it there, then ask me again.", r)
    r = ask(local(), dict(status=400, said=dict(error="Unexpected endpoint or method. (POST /chat/completions)")))
    check("the server is there but the route is wrong", r.n == 1 and "Check the address" in r.say and "another model" not in r.say, r)
    r = ask(local(), dict(status=500, said=dict(error=dict(message="model requires more system memory (21.4 GiB) than is available (9.8 GiB)")))); check("a model that is too large for the card", r.n == 1 and "not enough memory for qwen" in r.say, r)
    r = ask(local(), dict(status=400), dict(status=400)); check("a rejected request alone does not prove the model is missing", r.n == 1 and r.say == f"{AT} does not take what I send it. Check the server address and chat model in Settings under Brain.", r)


def room():
    full = dict(status=400, said=dict(error=dict(code=400, message="the request exceeds the available context size, try increasing it", type="exceed_context_size_error", n_ctx=4096)))
    r = ask(local(), full); check("the first question is too long already", r.n == 1 and "longer context" in r.say, r)
    b = local(); [ask(b, text="x" * 500) for _ in range(4)]; r = ask(b, full); check("a talk that is too long is shortened, and asked again", r.say == "Hello." and r.n == 2 and len(S.got[-1]["messages"]) < len(S.got[-2]["messages"]) and S.got[-1]["messages"][0]["role"] == "system", r)
    b = local("⟦a¦b⟧"); [ask(b, text="x" * 500) for _ in range(4)]; cut = b.room; r = ask(b, full); check("one that was told only what changed in a window has to be told all of it", r.n == 1 and b.room < cut and "longer context" in r.say, r)
    g = line.guard(b, (AT, "127.0.0.1", server.server_port)); S.plan[:] = [full]; e = None
    try: g.ask("x")
    except Exception as x: e = x
    check("  so the pilot begins that question anew", isinstance(e, line.Away), e); S.plan.clear()
    size = lambda t: brain.OpenBrain.size(dict(content=t)); check("Japanese, Chinese, Korean, Hindi and Thai take three times the room", [size(t) for t in ("東京に行く", "窗口", "안녕", "नमस्ते", "สวัสดี")] == [15, 6, 6, 18, 18], [size(t) for t in ("東京に行く", "窗口", "안녕", "नमस्ते", "สวัสดี")])
    check("  everything else what it did", [size(t) for t in ("Grüße", "Привет", "→ café 😀", "")] == [5, 6, 8, 0])
    b = local(context=1000); [ask(b, text="東" * 400) for _ in range(6)]; check("  so a talk in Japanese stays within the context", sum(len(m["content"]) for m in S.got[-1]["messages"]) < 1000, len(S.got[-1]["messages"]))
    check("  and what will be forgotten is known before", b.forgets(b.place - 1, b.weigh("東" * 900)) and not b.forgets(b.place - 1, 900), b.place)
    use = lambda n, old=None: dict(usage=dict(prompt_tokens=n, completion_tokens=1, total_tokens=n, **(dict(prompt_tokens_details=dict(cached_tokens=old)) if old is not None else {})))
    r = ask(local(), use(300), text="x" * 9000); check("a server that drops the beginning is noticed", "only read a part" in r.say, r)
    r = ask(local(), use(1000), text="東" * 6000); check("  in Japanese too, where it takes fewer characters", "only read a part" in r.say, r)
    r = ask(local(), use(300, 1900), text="x" * 9000); check("  not one that counts what it still knew by itself", r.say == "Hello.", r)
    b = local(); S.plan[:] = [use(500)]; r = b.ask("What is this? " + "x" * 1500, None, "AAAA"); check("  nor one that needs few tokens for a picture", r["text"] == "Hello.", r)


def odd():
    for name, plan in (("no usage at all", dict(usage=None)), ("usage with nothing in it", dict(usage={})), ("usage of nulls", dict(usage=dict(prompt_tokens=None, completion_tokens=None, total_tokens=None, prompt_tokens_details=dict(cached_tokens=None)))),
                       ("choices that are null", dict(choices=None)), ("a piece without choices, and one without anything new", dict(then=[{}, dict(choices=[dict(index=0, finish_reason=None)]), dict(choices=[dict(index=0, delta=None, finish_reason=None)])]))):
        b, counted = local(), []; b.spent = lambda *a, **k: counted.append(a); r = ask(b, plan); check(f"{name}: the answer counts", r.say == "Hello." and r.n == 1 and all(type(x) is int for c in counted for x in c), (r, counted))
    b = local(); r = ask(b, dict(status=400, said=dict(error=dict(message="Unrecognized request argument supplied: stream_options")))); ask(b); check("a server that does not know the word for counting is asked without it from then on", r.say == "Hello." and r.n == 2 and "stream_options" not in S.got[-1], r)
    b = local(extra=dict(temperature=.3)); ask(b); check("a healthy server is asked exactly what it always was", S.got[-1] == dict(model="qwen", messages=[dict(role="system", content="Rules."), dict(role="user", content="Hi")], stream=True, stream_options=dict(include_usage=True), temperature=.3), S.got[-1])


def claude_():
    busy_(claude, "Anthropic")
    b = claude(); r = ask(b, dict(status=529)); check("Claude is overloaded for a moment", r.say == "Hello." and r.n == 2, r)
    r = ask(b, dict(say=["click 3\n"], breaks=True)); check("Claude breaks off in the middle", r.n == 1 and "broke off in the middle" in r.say and len(b.talk) == 2, (r, b.talk))


class Form:
    """A small window with two boxes to tick."""
    def __init__(s): s.on, s.clicks = [False, False], []
    def call(s, what, **k):
        ok = dict(ok=True, ms=1, text="", data={}, image=None)
        if what == "get_window_state": return dict(ok, data=dict(snapshot_id="s", tree_markdown="", window_title="Sign-up", app_name="form.exe", elements=[dict(role="CheckBox", label=n, selected=s.on[i], element_index=i, enabled=True) for i, n in enumerate(("Lunch", "Dinner"))]))
        if what == "click": i = int(k["element_token"].split(":")[1]); s.clicks.append(i); s.on[i] = not s.on[i]
        return ok


def goes_on():
    """The whole way: the server dies after the first step was run, and the request is finished without running that step twice."""
    for name, make in (("a model at home", local), ("Claude with a key", claude)):
        f, b = Form(), line.guard(make(), (AT, "127.0.0.1", server.server_port)); l = pilot.TerpPilot(f, b, lambda *a: False); l.mend = lambda e, b=b: b if isinstance(e, line.Away) and e.back(2) else None
        S.plan[:] = [dict(say=['{"do":"click","id":0}\n'] if make is local else ["click 0\n"], breaks=True), dict(say=['{"do":"click","id":1}\n{"do":"done","expect":[{"id":1,"selected":true}],"say":"Both."}\n'] if make is local else ['click 1\ndone 1 selected "Both."\n'])]
        n = len(S.got); r = l.run("Tick lunch and dinner.", pilot.Window(f, 1, 1), 8); S.plan.clear(); last = json.dumps(S.got[-1]["messages"][-1])
        check(f"{name} breaks off after a step: the request goes on, and no step runs twice", f.clicks == [0, 1] and r["status"] == "done", (f.clicks, r, last[-500:])); check("  it was told what ran already", "Steps that already ran" in last and len(S.got) - n == 2, (len(S.got) - n, last[-500:]))


def awake():
    was, busy.AHEAD = busy.AHEAD, .4; busy.OTHER.clear(); busy.USED.clear(); busy.HELD.clear(); S.models = [dict(name="qwen:latest", expires_at=soon(6))]; S.pings.clear(); pinged = lambda: [p for p in S.pings if isinstance(p, dict)]
    def until(test, s=8):
        end = time.time() + s
        while not test() and time.time() < end: time.sleep(.03)
        return test()
    b = local(); ask(b); check("Ollama would unload it soon: it is asked not to, with no word to read and no time of ours", until(pinged) and pinged()[0] == dict(model="qwen", stream=False), S.pings)
    S.models[:] = []; n = len(pinged()); check("one that is gone is left alone, never loaded again", until(lambda: not busy.USED) and len(pinged()) == n, (busy.USED, pinged()))
    S.models[:] = [dict(name="qwen:latest", expires_at=soon(5))]; S.pings.clear(); busy.spare = lambda: False; ask(b); time.sleep(1.5); check("in a game it is not held", not pinged() and S.pings, S.pings); busy.spare = lambda: True
    S.pings.clear(); keep, busy.KEEP = busy.KEEP, 0; check("nor when nobody has asked for a while", until(lambda: not busy.USED) and not pinged(), S.pings); busy.KEEP = keep
    ask(b); b.kill(); check("nor for a talk that is over", not busy.USED, busy.USED); time.sleep(.6)
    S.models[:] = [dict(name="qwen:latest", expires_at="2318-01-01T00:00:00.123456789+01:00")]; S.pings.clear(); ask(local()); time.sleep(1.2); check("one that he keeps for good himself needs nothing", not pinged() and S.pings, S.pings)
    busy.USED.clear(); time.sleep(2); S.models = None; S.pings.clear(); c = local(); ask(c); until(lambda: S.pings); time.sleep(.2); ask(c); time.sleep(.8); check("a server that is no Ollama is asked about it once", S.pings == ["/api/ps"], S.pings)
    busy.OTHER.clear(); busy.USED.clear(); b = local(); b = brain.made(dict(use="local", model="qwen", address=str(b.client.base_url), effort="", context=32768, sees=False), "x", False); b.ask("Hello?"); check("one made from the setup, as in the app, answers and is held as well", b.home is True and busy.USED, busy.USED); b.kill(); check("and let go", not busy.USED, busy.USED)
    busy.OTHER.clear(); held = lambda: {t for t in threading.enumerate() if t.name.endswith("(hold)")}; had = held(); [(busy.awake(ROOT, "x"), busy.let_go(ROOT, "x")) for _ in range(9)]; busy.awake(ROOT, "x"); check("many short talks with one model leave one thread, not one each", len(held() - had) == 1, held() - had); until(lambda: not busy.HELD)
    class Elsewhere(Server):
        def do_GET(self): self.reply(302, "", dict(Location=ROOT + "/elsewhere"))
    other = ThreadingHTTPServer(("127.0.0.1", 0), Elsewhere); threading.Thread(target=other.serve_forever, daemon=True).start(); S.pings.clear(); at = f"http://127.0.0.1:{other.server_port}"
    check("one that sends it on to another address is not followed", busy.left(at, "qwen") is None and not S.pings and at in busy.OTHER, S.pings)
    made = brain.make("brain", "Rules.", setup=dict(brain=dict(use="local", model="qwen", address=ROOT + "/v1", effort="", sees=True))); S.models = []; busy.OTHER.clear(); busy.USED.clear(); r = ask(made); check("a model at home as the setup makes it answers, and is looked after", r.say == "Hello." and (ROOT, "qwen") in busy.USED, (r, busy.USED)); made.kill(); S.models = None
    busy.OTHER.clear(); S.pings.clear(); ask(local(key="TERP_PRACTICE")); check("a service with a key never", not busy.USED); busy.AHEAD = was


PARTS = dict(busy=lambda: (busy_(), quota()), drop=drop, loading=loading, wrong=wrong, room=room, odd=odd, claude=claude_, goes_on=goes_on, awake=awake)
for name in sys.argv[1:] or PARTS:
    print("==", name)
    try: PARTS[name]()
    except Exception as e: check(f"{name} ran", False, e)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(good.count(False) > 0)
