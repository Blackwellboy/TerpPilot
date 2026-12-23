"""The parts that can be swapped: the setup file, and every kind of brain behind the same few methods.

    python lab/parts_test.py                     the rules and the failures, against pretend services on this PC. Costs nothing.
    python lab/parts_test.py live claude,chatgpt the real ones, on the owner's own plans
    python lab/parts_test.py live http://HOST:PORT/v1=MODEL        a real model that runs somewhere at home
"""
import base64, io, json, os, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import brain, chatgpt, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def raises(kind, do):
    try:
        do()
    except kind as e:
        return str(e)
    except Exception as e:
        return f"not the right kind: {e!r}"
    return ""


def setup(text):
    p = Path(tempfile.mkdtemp()) / "setup.toml"
    p.write_text(text, "utf-8")
    return parts.read(p)


def rules():
    own = parts.read("no such file.toml")
    check("without a file it is Terp's own setup", (own["brain"]["use"], own["brain"]["model"], own["thinker"]["model"], own["voice"]["use"], own["ears"]["use"]) == ("claude", "claude-sonnet-5-6", "claude-opus-5-6", "chatgpt", "auto"), own)
    check("and it names no key", "key" not in json.dumps(own), own)
    example = parts.read(Path(parts.HERE).parent / "setup.example.toml")
    check("the example file changes nothing until somebody edits it", example == own, example)
    for text, says in [('[brain]\nuse="gemini"', "can be claude, chatgpt, api, local"), ('[brains]\nuse="claude"', "no part called [brains]"), ('[brain]\nmodle="x"', "no setting called modle"),
                       ('[brain]\nuse="local"', "say which model"), ('[brain]\ncontext="8k"', "a number"), ('[brain]\nuse="api"\nkey="sk-abc"', "that is a key itself"), ("[brain", "cannot be read"), ('[voice]\nuse="local"\n[ears]\nuse="off"', "needs this PC's ears")]:
        got = raises(parts.Wrong, lambda: setup(text))
        check(f"a mistake is told plainly: {says}", says in got and "sk-abc" not in got, got)
    s = setup('[brain]\nuse="local"\nmodel="qwen"\naddress="http://127.0.0.1:1234/v1"')
    check("a local model thinks as well, unless told otherwise", s["thinker"]["use"] == "local" and s["thinker"]["model"] == "qwen" and s["thinker"]["address"].endswith("1234/v1"), s["thinker"])
    s = setup('[brain]\nuse="local"\nmodel="qwen"\neffort="none"'); t = setup('[brain]\nuse="local"\nmodel="qwen"\nextra={temperature=0.7, top_k=20}\n[thinker]\neffort="none"')
    check("a brain that plans without thinking still thinks about hard questions", (s["brain"]["effort"], s["thinker"]["effort"], t["thinker"]["effort"]) == ("none", "", "none"), (s, t))
    check("a local brain is asked for steps, not stories, unless he says otherwise", (s["brain"]["extra"], t["brain"]["extra"]) == (dict(temperature=.3), dict(temperature=.7, top_k=20)), (s, t))
    s = setup('[brain]\nuse="local"\nmodel="qwen"\naddress="http://127.0.0.1:1234/v1"')
    check("it only waits for what it needs", parts.reaches(s) == [("127.0.0.1:1234", "127.0.0.1", 1234), ("ChatGPT", "chatgpt.com", 443)], parts.reaches(s))
    s = setup('[brain]\nuse="local"\nmodel="qwen"\n[thinker]\nuse="claude"\n[voice]\nuse="none"')
    check("a small model plans, Claude thinks", s["thinker"]["model"] == "claude-opus-5-6" and parts.reaches(s)[1:] == [("Claude", "api.anthropic.com", 443)], s)
    s = setup('[brain]\nuse="api"')
    check("a Claude key: the same two models", (s["brain"]["maker"], s["brain"]["key"], s["brain"]["model"], s["thinker"]["model"]) == ("anthropic", "ANTHROPIC_API_KEY", "claude-sonnet-5-6", "claude-opus-5-6"), s)
    s = setup('[brain]\nuse="chatgpt"')
    check("no Claude at all: its background agents are left out", "workers" not in parts.addons(["draw", "workers"], s) and "workers" in parts.addons(["draw", "workers"], own), s)


class Pretend(BaseHTTPRequestHandler):
    """Both protocols, as they are on the wire. What to answer is in `plan`; what came in is in `got`."""
    protocol_version = "HTTP/1.1"
    plan, got = {}, []

    def log_message(self, *_):
        pass

    def handle(self):
        try:
            super().handle()
        except ConnectionError:         # it was stopped in the middle, on purpose
            pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.got.append((self.path, dict(self.headers), body))
        plan = dict(self.plan, status=400) if self.plan.get("picky") and "reasoning_effort" in body else self.plan
        if plan.get("status"):
            out = json.dumps(dict(type="error", error=dict(type=plan.get("kind", "error"), message=plan.get("why", "no")))).encode()
            self.send_response(plan["status"]); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
            return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers()
        self.close_connection = True
        def put(d, name=""):
            self.wfile.write((f"event: {name}\n" if name else "").encode() + b"data: " + (d if isinstance(d, bytes) else json.dumps(d).encode()) + b"\n\n"); self.wfile.flush()
        words = plan.get("say", ["Hel", "lo."])
        if self.path.endswith("/chat/completions"):
            for w in words:
                put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(content=w), finish_reason=None)]))
                time.sleep(plan.get("slow", 0))
            put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta={}, finish_reason=plan.get("end", "stop"))]))
            put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[], usage=dict(prompt_tokens=plan.get("read", 9999), completion_tokens=2, total_tokens=3)))
            return put(b"[DONE]")
        put(dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="m", content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))), "message_start")
        put(dict(type="content_block_start", index=0, content_block=dict(type="thinking", thinking="", signature="")), "content_block_start")
        put(dict(type="content_block_delta", index=0, delta=dict(type="signature_delta", signature="sig")), "content_block_delta")
        put(dict(type="content_block_stop", index=0), "content_block_stop")
        put(dict(type="content_block_start", index=1, content_block=dict(type="text", text="")), "content_block_start")
        for w in words:
            put(dict(type="content_block_delta", index=1, delta=dict(type="text_delta", text=w)), "content_block_delta")
        put(dict(type="content_block_stop", index=1), "content_block_stop")
        put(dict(type="message_delta", delta=dict(stop_reason=plan.get("end", "end_turn"), stop_sequence=None), usage=dict(output_tokens=2)), "message_delta")
        put(dict(type="message_stop"), "message_stop")


def pretend():
    import anthropic
    s = ThreadingHTTPServer(("127.0.0.1", 0), Pretend); threading.Thread(target=s.serve_forever, daemon=True).start()
    at, P = f"http://127.0.0.1:{s.server_port}", Pretend
    local = lambda **k: brain.OpenBrain("qwen", "Rules.", at + "/v1", **k)
    b = local(); heard = []
    r = b.ask("Hi", heard.append)
    check("a local model answers piece by piece", (r["text"], r["final"], heard) == ("Hello.", "Hello.", ["Hel", "lo."]), (r, heard))
    b.ask("Again")
    check("it is one conversation", [m["role"] for m in P.got[-1][2]["messages"]] == ["system", "user", "assistant", "user"], P.got[-1][2])
    check("no key is sent where none is set", P.got[-1][1].get("Authorization") == "Bearer none", P.got[-1][1])
    P.plan.update(say=["<thi", "nk>let me see</thi", "nk>\n\n", "Yes."])
    check("a model's own thinking is not part of the answer", b.ask("Well?")["text"] == "Yes.", b.talk[-1])
    P.plan.clear(); P.plan.update(read=5)
    check("a server that silently drops the rules is noticed", "Give it a longer context" in raises(brain.Down, lambda: local().ask("x" * 4000)))
    P.plan.clear()
    n = len(b.talk); P.plan.update(status=404)
    check("no such model", "has no model called qwen" in raises(brain.Down, lambda: b.ask("Hi")))
    check("and the question does not stay behind", len(b.talk) == n, b.talk[n:])
    P.plan.update(status=401); check("a key that is not accepted", "did not accept the key" in raises(brain.Down, lambda: b.ask("Hi")))
    P.plan.clear(); P.plan.update(end="content_filter"); check("a refusal is a refusal", "qwen turned that one down" == raises(brain.Refused, lambda: b.ask("Hi")))
    P.plan.clear(); P.plan.update(say=[]); check("an empty answer is not a success", "gave no answer" in raises(brain.Down, lambda: b.ask("Hi")))
    P.plan.clear(); b = local(); b.at_once(); b.ask("Draw"); check("a drawing is begun without thinking first", P.got[-1][2].get("reasoning_effort") == "none", P.got[-1][2])
    b = local(effort="high"); b.at_once(); b.ask("Draw"); check("unless the setup says how much", P.got[-1][2].get("reasoning_effort") == "high", P.got[-1][2])
    b = local(); b.at_once(); P.plan.update(picky=True); r = b.ask("Draw"); b.ask("Again"); check("a server that does not know the word is asked without it", r["text"] == "Hello." and "reasoning_effort" not in P.got[-1][2] and len(P.got[-1][2]["messages"]) == 4, P.got[-1][2])
    P.plan.clear(); check("nothing there at all", "Is it running?" in raises(brain.Down, lambda: brain.OpenBrain("qwen", "Rules.", "http://127.0.0.1:9/v1").ask("Hi")))
    b = local(sees=False); b.ask("Look", picture="AAAA"); check("a model without eyes is told so", "cannot see pictures" in P.got[-1][2]["messages"][-1]["content"], P.got[-1][2])
    b = local(); b.ask("Look", picture="AAAA"); check("a model with eyes gets the picture", P.got[-1][2]["messages"][-1]["content"][0]["image_url"]["url"].endswith("AAAA"), P.got[-1][2])
    b = local(context=1000); [b.ask("x" * 900) for _ in range(6)]
    check("a small memory drops the oldest, never the rules", b.talk[0]["content"] == "Rules." and sum(map(b.size, P.got[-1][2]["messages"])) <= 3000 and P.got[-1][2]["messages"][1]["role"] == "user", [m["role"] for m in b.talk])
    P.plan.update(say=["a "] * 200, slow=.05); b = local(); t = threading.Timer(.4, b.kill); t.start(); start = time.time()
    why = raises(Exception, lambda: b.ask("Long")); check("stop ends an answer at once", time.time() - start < 3 and b.gone() and why, (why, time.time() - start)); P.plan.clear()
    P.plan.update(say=["a "] * 200, slow=.05); b = local(); threading.Timer(.4, b.drop).start(); start = time.time(); r = b.ask("Long"); P.plan.clear()
    check("an answer nobody waits for is cut short, and the question stays", time.time() - start < 1.5 and 0 < len(r["text"]) < 60 and not b.gone() and [m["role"] for m in b.talk] == ["system", "user", "assistant"], (time.time() - start, r, b.talk))
    b.drop(); check("and the next answer is whole", b.ask("Next")["text"] == "Hello." and len(P.got[-1][2]["messages"]) == 4, b.talk)
    client = anthropic.Anthropic(api_key="x" * 9, base_url=at, max_retries=0)
    a = brain.AnthropicBrain("claude-sonnet-5-6", "Rules.", client=client); heard = []
    r = a.ask("Hi", heard.append); a.ask("Again", picture="AAAA"); sent = P.got[-1][2]
    check("Claude with a key", r["final"] == "Hello." and heard == ["Hel", "lo."], (r, heard))
    check("what it thought goes back unchanged", [c["type"] for c in sent["messages"][1]["content"]] == ["thinking", "text"] and sent["messages"][1]["content"][0]["signature"] == "sig", sent["messages"][1])
    check("low effort, and the rules are kept ready", sent["output_config"] == dict(effort="low") and sent["system"][0]["cache_control"]["ttl"] == "1h" and "thinking" not in sent and "tools" not in sent, sent)
    P.plan.update(end="refusal"); n = len(a.talk); check("Claude refuses", raises(brain.Refused, lambda: a.ask("Hi")) == "Claude turned that one down" and len(a.talk) == n, len(a.talk) - n)
    P.plan.clear(); P.plan.update(status=401, kind="authentication_error"); check("a wrong Claude key", "did not accept the key" in raises(brain.Down, lambda: a.ask("Hi")))
    P.plan.update(status=400, kind="invalid_request_error", why="Your credit balance is too low"); check("no credit left", "no credit left" in raises(brain.Down, lambda: a.ask("Hi"))); P.plan.clear()
    os.environ.pop("TERP_NO_KEY", None); check("no key set", "There is no key in TERP_NO_KEY" in raises(brain.Down, lambda: brain.AnthropicBrain("m", "r", "TERP_NO_KEY")))


def slips():
    """Local models write almost-JSON. What is meant is clear, and asking again takes them seconds."""
    from pilot import mend
    for wrong, right in [
        ('{"do":"done","expect":["shows":"Mat x5 [Urgent]"],"say":"Priya\'s order is in"}', dict(do="done", expect=[dict(shows="Mat x5 [Urgent]")], say="Priya's order is in")),
        ('{"do":"done","expect":["shows":"A, b","id":14],"say":"ok"}', dict(do="done", expect=[dict(shows="A, b", id=14)], say="ok")),
        ('{"do":"done","expect":["shows":"A", "shows":"B"],"say":"ok"}', dict(do="done", expect=[dict(shows="A"), dict(shows="B")], say="ok")),
        ('{"do":"done","expect":[{"gone":"A"},"shows":"B"],"say":"ok"}', dict(do="done", expect=[dict(gone="A"), dict(shows="B")], say="ok")),
        ('{"do":"set","id":3,"value":"He said \\"hi: there\\""', dict(do="set", id=3, value='He said "hi: there"')),
        ('{"do":"click","id":3}}', dict(do="click", id=3)), ('{"do":"menu","path":["File","New"]}', dict(do="menu", path=["File", "New"]))]:
        try:
            got = json.loads(mend(wrong))
        except ValueError as e:
            got = f"{e}: {mend(wrong)}"
        check(f"a slip in the JSON is put right: {wrong[:44]}", got == right, got)
    from pilot import Steps
    a, b, c = dict(do="click", id=3), dict(do="click", id=7), dict(do="done", say="ok")
    line = lambda *s: "\n".join(json.dumps(x) for x in s)
    for name, wrote, want in [
        ("one step a line", line(a, b, c), [a, b, c]),
        ("words right in front of the first step", "Deleting it: selecting the row, then removing it." + line(a, b, c), [a, b, c]),          # issue 1: click 3 was left out, click 7 deleted
        ("words on lines of their own, and a code block", "Sure, two clicks {like this}.\n```json\n" + line(a, b) + "\n```\n" + line(c) + "\nDone.", [a, b, c]),
        ("two on a line", json.dumps(a) + " " + json.dumps(b) + ", then " + json.dumps(c), [a, b, c]),
        ("one over several lines", json.dumps(a, indent=2) + "\n" + json.dumps(c, indent=2), [a, c]),
        ("a list of them", json.dumps([a, b, c], indent=1), [a, b, c]), ("a list under a name", json.dumps(dict(steps=[a, c])), [a, c]),
        ("a line break inside a value", '{"do":"set","id":3,"value":"two\nlines"}\n' + line(c), [dict(do="set", id=3, value="two\nlines"), c]),
        ("a slip in the middle", line(a) + '\n{"do":"done","expect":["shows":"x"],"say":"ok"}', [a, dict(do="done", expect=[dict(shows="x")], say="ok")]),
        ("a missing bracket at the end", '{"do":"click","id":3\n' + line(c), [a, c]),
        ("no steps at all", "I would rather talk about {it}.", [])]:
        for size in (1, 7, 1000):
            s = Steps(); got = [x for i in range(0, len(wrote), size) for x in s.add(wrote[i:i + size])] + s.end()
            if got != want: break
        check(f"steps are found whole: {name}", got == want, got)
    s = Steps(); got = s.add('Click it {"do": click the row}\n{"do": "click", id: 3}\n' + line(b) + "\n") + s.end()
    check("a step that cannot be read is never left out in silence", got[0]["do"].startswith("unreadable") and got[-1] == b, got)
    check("and nonsense stays nonsense", raises(ValueError, lambda: json.loads(mend('{"do": click the button'))))


def recover():
    """His sign-in changes under a running planner. One new planner, one more try, and only if nothing was done yet."""
    ran, made = [], []
    dead = lambda: Fake(gone=lambda: True, kill=lambda: None, long=10 ** 9)
    check("a new conversation helps against a sign-in that changed", brain.lost(Fake(gone=lambda: False), RuntimeError("API Error: 401 authentication_error")) and brain.lost(dead(), RuntimeError("x")))
    check("but not against a refusal or an empty account", not brain.lost(dead(), brain.Refused("no")) and not brain.lost(dead(), brain.Down("no credit")))
    import pilot
    class Broken:
        long = 10 ** 9
        def __init__(self, first): self.first = first
        def ask(self, text, on_text=None, picture=None):
            if self.first: on_text(self.first)
            raise RuntimeError("401 authentication_error")
    class Hands:
        def call(self, *a, **k): return dict(ok=True, data={}, image=None)
    l = pilot.TerpPilot(Hands(), Broken(""), lambda *a: False)
    window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="")
    r = l.run("do something odd", window)
    check("nothing was done, so it may start over", r["status"] == "error" and r["untouched"] and "signed out" in r["say"], r)
    l.brain = Broken('{"do":"nonsense"}\n'); r = l.run("do something odd", window)
    check("a step was tried, so it may not", r["status"] == "error" and not r["untouched"], r)


def red():
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (64, 64), (220, 20, 20)).save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def live(what):
    for one in what:
        if one in ("claude", "chatgpt"):
            s = setup(f'[brain]\nuse="{one}"')
        else:
            at, model = one.rsplit("=", 1)
            s = setup(f'[brain]\nuse="local"\naddress="{at}"\nmodel="{model}"\nsees=false')
        t = time.perf_counter(); b = brain.make("brain", "You answer in as few words as possible.", setup=s).warm(); print(f"  {one}: ready after {time.perf_counter() - t:.1f} s")
        r = b.ask("My cat is called Biscuit. Reply with ok."); r = b.ask("What is my cat called? One word.")
        check(f"{one} remembers", "biscuit" in r["text"].lower(), r); print("  first word after", r["first"], "ms, all after", r["total"], "ms")
        if s["brain"]["sees"]:
            r = b.ask("Which colour is this picture? One word.", picture=red()); check(f"{one} sees", "red" in r["text"].lower(), r)
        b.kill(); time.sleep(.3); check(f"{one} ends when told", b.gone())
        if brain.searches(setup=s):
            b = brain.make("brain", "Search once, then answer in one short sentence.", web=True, setup=s); r = b.ask("What is the newest stable Python 3 version on python.org right now? Search the web."); b.kill()
            check(f"{one} searches the web", "3.1" in r["final"], r); print("  ", r["final"][:160], r["total"], "ms")


if "live" in sys.argv:
    live(sys.argv[2].split(","))
else:
    rules(); pretend(); slips(); recover()
print(f"{good}/{good + bad}")
sys.exit(bad > 0)
