"""The parts that can be swapped: the setup file, and every kind of brain behind the same few methods.

    python lab/parts_test.py                     the rules and the failures, against pretend services on this PC. Costs nothing.
    python lab/parts_test.py live claude,chatgpt the real ones, on the owner's own plans
    python lab/parts_test.py live http://HOST:PORT/v1=MODEL        a real model that runs somewhere at home
"""
import base64, io, json, os, re, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import brain, parts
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
    check("AI/ML API is named by its own host, and only that one", [parts.goes(dict(use="api", maker="openai", address=a)) for a in ("https://api.aimlapi.com/v1", "https://api.aimlapi.com.example.test/v1", "https://openrouter.ai/api/v1")]
          == ["AI/ML API (aimlapi.com), and through it to whoever runs the model", "api.aimlapi.com.example.test", "OpenRouter (openrouter.ai), and through it to whoever runs the model"], 0)
    mart = dict(use="api", maker="openai", address="https://api.martllm.com/v1")
    for dot in ("\u3002", "\uff0e", "\uff61"):
        domain = "api.martllm.com".replace(".", dot)
        check("non-ASCII DNS separators keep public services remote", not parts.near(domain) and not parts.beside(domain)
              and parts.full(domain).startswith("https://") and parts.bare(dict(mart, address="http://" + domain)) == domain, domain)
        check("a local suffix stays local", parts.near("studio" + dot + "lan") and parts.beside("studio" + dot + "lan"))
    two = parts.leaves({**own, "brain": {**own["brain"], **mart}, "thinker": {**own["thinker"], "use": "claude"}})
    check("MartLLM's address, typed in by hand: who may read it, who else gets it, and that sellers can be unverified", "independent seller who may be able to read it and to Anthropic." in two and "has not verified" in two
          and parts.goes({**mart, "address": "https://api.martllm.com.example.test/v1"}) == "api.martllm.com.example.test" and "MartLLM" not in parts.leaves(own), two)
    for host in ("API.MARTLLM.COM.", "api\u3002martllm\uff0ecom\uff61"):
        manual = dict(mart, address=f"https://{host}:443/v1")
        notice = parts.leaves({**own, "brain": manual})
        check("equivalent gateway names keep the seller warning: " + host,
              "independent seller" in notice and "has not verified" in notice, notice)
    example = parts.read(Path(parts.HERE).parent / "setup.example.toml")
    check("the example file changes nothing until somebody edits it", example == own, example)
    for text, says in [('[brain]\nuse="gemini"', "can be claude, chatgpt, api, local"), ('[brains]\nuse="claude"', "no part called [brains]"), ('[brain]\nmodle="x"', "no setting called modle"),
                       ('[brain]\nuse="local"', "say which model"), ('[brain]\ncontext="8k"', "a number"), ('[brain]\nuse="api"\nkey="sk-abc"', "that is a key itself"), ("[brain", "cannot be read"), ('[brain]\nuse="local"\nmodel="x"\naddress="localhost:11434/v1"', "localhost:11434/v1 is no address of a model"), ('[brain]\nuse="local"\nmodel="x"\naddress="http://localhost:114x4/v1"', "is no address of a model"), ('[voice]\nuse="local"\n[ears]\nuse="off"', "needs this PC's ears")]:
        got = raises(parts.Wrong, lambda: setup(text))
        check(f"a mistake is told plainly: {says}", says in got and "sk-abc" not in got, got)
    names = {"low": "glimmer_1_5|muse-glimmer-1.5-30b|Muse-Glimmer-1.5-30B-Heretic-NVFP4|terppilot-muse-glimmer-1.5-30b|glimmer1.5:30b|qwen4-35b-a3b|Qwen/Qwen4-35B-A3B-Instruct|qwen4:35b|inkling-2-mini-26b|Inkling2-Mini-NVFP4",
             "none": "qwen3.8-27b|qwen3:32b|Qwen_3.6-27B-Q4", "": "gemma-12b|glimmer-1.5-7b|glimmer-15b|glimmer-2|qwen4-9b|qwen4-235b|qwen40-35b|qwen3.5-35b-a3b|qwen3-4b|inkling-2-27b|inkling-20-mini|mistral-5-nano|"}
    odd = [(m, parts.light(m)) for want, ms in names.items() for m in ms.split("|") if parts.light(m) != want]; check("how much a model thinks first: less only for those that were measured with it", not odd, odd)
    ask = lambda got: (lambda body: sent.append(body) or (got if not isinstance(got, Exception) else (_ for _ in ()).throw(got))); says = lambda text, **more: dict(choices=[dict(message=dict(content=text, **more))]); sent = []
    for model, got, want in (("glimmer-1.5", says("Ready", reasoning_content="one word"), "low"), ("glimmer-1.5", says("Ready."), "low"), ("glimmer-1.5", says("<think>ready</think>Ready"), ""), ("glimmer-1.5", says(None, reasoning_content="ready"), ""), ("glimmer-1.5", OSError("400"), ""), ("glimmer-1.5", dict(choices=5), ""),
                             ("glimmer-1.5", says("not ready"), ""), ("glimmer-1.5", says("already"), ""),
                             ("qwen3.8-27b", says("Ready"), "none"), ("qwen3.8-27b", says("Ready", reasoning_content="one word"), ""), ("gemma-12b", says("Ready"), "")):
        check(f"  and only if its server takes it: {model}, {str(got)[:70]}", parts.less(model, ask(got)) == want, parts.less(model, ask(got)))
    check("  one that was never measured is not even asked", {b["model"] for b in sent} == {"glimmer-1.5", "qwen3.8-27b"} and {b["reasoning_effort"] for b in sent} == {"none", "low"}, sent)
    body = "aB3dE5fG7hJ9" * 3
    for one in ("gs" + "k_" + body, "xa" + "i-" + body, "AI" + "za" + body, "h" + "f_" + body, "gh" + "p_" + body, body[:32], "0123456789abcdef" * 2, "secret_" + body, "github" + "_pat_" + body[:22] + "_" + body):
        got = raises(parts.Wrong, lambda: setup(f'[brain]\nuse="api"\nmaker="openai"\nmodel="m"\nkey="{one}"')), raises(parts.Wrong, lambda: setup(f'[servers.shop]\ncommand="x"\nkeys=["{one}"]'))
        check(f"a key where its name belongs, {one[:4]}: refused, and not repeated", "that is a key itself" in got[0] and "never a key itself" in got[1] and one[4:16] not in str(got), got)
    check("  nor one with a - in it, of a maker nobody here knows", all(map(parts.is_key, ("nv" + "api-" + "Ab_d3-" * 8, "tg" + "p_v1_" + "aB3dE5f-hJ9_" * 3, "sk-" + "or-v1-" + "key"))))
    names = ["GROQ_API_KEY", "HF_TOKEN", "hf_token", "gsk_key", "MISTRAL_API_KEY_2", "my_company_openrouter_key_2026", "OPENAI_API_KEY_FOR_TERPPILOT", "SKYNET_KEY", "hf_token_for_terppilot", "secret_openrouter_api_key", "xai_api_key_for_terppilot", "MYCOMPANYOPENROUTERKEY2026", "MyCompanyOpenRouterKey2026", "TEAM42OPENAIAPIKEYPROD", "my-company-openrouter-key"]
    check("names of variables stay names", not any(map(parts.is_key, names)), [n for n in names if parts.is_key(n)])
    os.environ["Q" + "7W8E9R0T" * 3] = "x"; check("  also an odd one, when Windows has it", not parts.is_key("Q" + "7W8E9R0T" * 3)); del os.environ["Q" + "7W8E9R0T" * 3]
    gate = "http://me:word@nas:11434/v1"; check("a server behind a gate, with a name and password in its address, still counts", raises(parts.Wrong, lambda: setup(f'[brain]\nuse="local"\nmodel="x"\naddress="{gate}"')) in (None, ""))
    s = setup('[brain]\nuse="local"\nmodel="qwen"\naddress="http://127.0.0.1:1234/v1"')
    check("a local model thinks as well, unless told otherwise", s["thinker"]["use"] == "local" and s["thinker"]["model"] == "qwen" and s["thinker"]["address"].endswith("1234/v1"), s["thinker"])
    s = setup('[brain]\nuse="local"\nmodel="qwen"\neffort="none"'); t = setup('[brain]\nuse="local"\nmodel="qwen"\nextra={temperature=0.7, top_k=20}\n[thinker]\neffort="none"')
    check("a brain that plans without thinking still thinks about hard questions", (s["brain"]["effort"], s["thinker"]["effort"], t["thinker"]["effort"]) == ("none", "", "none"), (s, t))
    check("a local brain is asked for steps, not stories, unless he says otherwise", (s["brain"]["extra"], t["brain"]["extra"]) == (dict(temperature=.3), dict(temperature=.7, top_k=20)), (s, t))
    s = setup('[brain]\nuse="local"\nmodel="qwen"\naddress="http://127.0.0.1:1234/v1"')
    check("it only waits for what it needs", parts.reaches(s) == [("127.0.0.1:1234", "127.0.0.1", 1234), ("ChatGPT", "chatgpt.com", 443)], parts.reaches(s))
    s = setup('[brain]\nuse="local"\nmodel="qwen"\n[thinker]\nuse="claude"\n[voice]\nuse="none"')
    check("a small model plans, Claude thinks", s["thinker"]["model"] == "claude-opus-5-6" and parts.reaches(s)[1:] == [("Claude", "api.anthropic.com", 443)], s)
    home = ["other-pc:8080", "localhost:1234", "127.0.0.1:8000/v1", "192.168.1.20:4000", "[fd00::12]:8080", "[::1]:8080", "nas.local", "gateway.lan:4000", "den.fritz.box:80", "100.101.102.103:8080", "3dprinter:80", "decade-pc:1"]
    out_there = ["openrouter.ai/api/v1", "api.example.com", "8.8.8.8:80", "[2606:4700::1111]:443", "192.168.1.20.example.com", "local.example.com", "nas.local.example.com", "134744072", "0x08080808", "me@api.example.com"]
    check("an address without http or https: plain only at home", [parts.full(a) for a in home + out_there] == ["http://" + a for a in home] + ["https://" + a for a in out_there], [parts.full(a) for a in home + out_there])
    check("  and one that says which stays so", [parts.full(a) for a in ("http://api.example.com", " https://nas.local ")] == ["http://api.example.com", "https://nas.local"], 0)
    keyed = lambda at, use="api": setup(f'[brain]\nuse="{use}"\nmodel="m"\naddress="{at}"')
    told = [("without encryption" in parts.leaves(keyed(*a))) for a in (("http://api.example.com/v1",), ("HTTP://8.8.8.8/v1",), ("https://api.example.com/v1",), ("http://192.168.1.20:4000/v1",), ("http://gateway.lan/v1",), ("http://api.example.com/v1", "local"))]
    check("a key that goes over the internet in the clear: said, once, and a gateway at home is left alone", told == [True, True, False, False, False, False] and parts.leaves(keyed("http://api.example.com/v1")).count("Careful with api.example.com: your key") == 1, told)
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
        words = [] if plan.pop("empty_once", False) else plan.get("say", ["Hel", "lo."])
        if self.path.endswith("/chat/completions"):
            for w in words:
                put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(content=w), finish_reason=None)]))
                time.sleep(plan.get("slow", 0))
                if plan.get("breaks"):
                    return put(dict(error=plan["breaks"]))
            if plan.get("formless") and "response_format" in body:
                return put(dict(error=dict(message="Invalid grammar")), "error")
            put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta={}, finish_reason=plan.get("end", "stop"))]))
            put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[], usage=dict(prompt_tokens=plan.get("read", 9999), completion_tokens=2, total_tokens=3)))
            return put(b"[DONE]")
        put(dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="m", content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))), "message_start")
        if plan.get("nothing"):
            put(dict(type="message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=2)), "message_delta")
            return put(dict(type="message_stop"), "message_stop")
        put(dict(type="content_block_start", index=0, content_block=dict(type="thinking", thinking="", signature="")), "content_block_start")
        put(dict(type="content_block_delta", index=0, delta=dict(type="signature_delta", signature="sig")), "content_block_delta")
        put(dict(type="content_block_stop", index=0), "content_block_stop")
        if "blank" in plan:                     # it thought, and then said nothing
            put(dict(type="content_block_start", index=1, content_block=dict(type="text", text="")), "content_block_start")
            put(dict(type="content_block_delta", index=1, delta=dict(type="text_delta", text=plan["blank"])), "content_block_delta")
            put(dict(type="content_block_stop", index=1), "content_block_stop")
            put(dict(type="message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=2)), "message_delta")
            return put(dict(type="message_stop"), "message_stop")
        put(dict(type="content_block_start", index=1, content_block=dict(type="text", text="")), "content_block_start")
        for w in words:
            put(dict(type="content_block_delta", index=1, delta=dict(type="text_delta", text=w)), "content_block_delta")
            if plan.get("breaks"):
                return put(dict(type="error", error=dict(type=plan["breaks"], message="Overloaded")), "error")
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
    c = local(); P.plan.update(read=300); why = raises(brain.Down, lambda: [c.ask("What is this?", picture="AAAA") for _ in range(4)])
    check("a picture that is only a few tokens to this model is not taken for rules that were dropped", not why and len(c.talk) == 9, (why, len(c.talk)))
    P.plan.update(read=5); check("and with a picture dropped rules are still noticed", "Give it a longer context" in raises(brain.Down, lambda: local().ask("x" * 4000, picture="AAAA"))); P.plan.clear()
    n = len(b.talk); P.plan.update(status=404)
    check("no such model", "has no model called qwen" in raises(brain.Down, lambda: b.ask("Hi")))
    check("and the question does not stay behind", len(b.talk) == n, b.talk[n:])
    P.plan.update(status=401); check("a key that is not accepted", "did not accept the key" in raises(brain.Down, lambda: b.ask("Hi")))
    P.plan.clear(); P.plan.update(end="content_filter"); check("a refusal is a refusal", "qwen turned that one down" == raises(brain.Refused, lambda: b.ask("Hi")))
    P.plan.clear(); P.plan.update(say=[]); check("an empty answer is not a success", "gave no answer" in raises(brain.Down, lambda: b.ask("Hi")))
    for code, why in ((429, "too much right now"), (502, "could not run qwen")):
        P.plan.clear(); P.plan.update(breaks=dict(code=code, message="Provider returned error 0x55")); b = local(); said = raises(brain.Down, lambda: b.ask("Hi"))
        check(f"an answer that ends in a mistake after its 200: {code}", why in said and "0x55" not in said and len(b.talk) == 1, (said, b.talk))
    P.plan.clear(); P.plan.update(breaks=dict(code=502, message="read ECONNRESET")); check("a line that broke further on is still seen as one", "ECONNRESET" in raises(Exception, lambda: local().ask("Hi")))
    P.plan.clear(); P.plan.update(say=[], formless=True); b = local(); b.form = dict(type="json_object"); n = len(P.got); why = raises(brain.Down, lambda: b.ask("Hi"))
    check("a server that says no to the form after its 200 is asked without it", b.form is None and ["response_format" in x[2] for x in P.got[n:]] == [True, False, False] and "gave no answer" in why and len(b.talk) == 1, (b.form, P.got[n:], why))
    P.plan.clear(); P.plan.update(empty_once=True); n = len(P.got); heard = []; r = b.ask("Retry", heard.append)
    check("one empty turn at home, then one answer and one pair in the conversation", len(P.got) == n + 2 and r["text"] == "Hello." and heard == ["Hel", "lo."] and len(b.talk) == 3, (P.got[n:], heard, b.talk))
    P.plan.update(say=[], end="length"); n = len(P.got); why = raises(brain.Down, lambda: b.ask("Long"))
    check("no retry when the model ran out of room", len(P.got) == n + 1 and "ran out of room" in why and len(b.talk) == 3, (P.got[n:], why))
    P.plan.clear(); b = local(); b.at_once(); b.ask("Draw"); check("a drawing is begun without thinking first", P.got[-1][2].get("reasoning_effort") == "none", P.got[-1][2])
    b = local(effort="high"); b.at_once(); b.ask("Draw"); check("unless the setup says how much", P.got[-1][2].get("reasoning_effort") == "high", P.got[-1][2])
    b = local(); b.at_once(); P.plan.update(picky=True); r = b.ask("Draw"); b.ask("Again"); check("a server that does not know the word is asked without it", r["text"] == "Hello." and "reasoning_effort" not in P.got[-1][2] and len(P.got[-1][2]["messages"]) == 4, P.got[-1][2])
    import openai
    m = parts.read(said=dict(brain=dict(use="api", key="GROQ_API_KEY", address=at + "/v1", model="llama")))["brain"]; n = len(P.got); words = lambda: [d.get("reasoning_effort") for _, _, d in P.got[n:]]
    paid = lambda: brain.OpenBrain(m["model"], "Rules.", m["address"], m["key"], m["effort"], client=openai.OpenAI(base_url=m["address"], api_key="x", max_retries=0))
    b = paid(); why = raises(brain.Down, lambda: [b.ask("Hi"), b.ask("Again")]); check("nor is a service with a key asked with it more than once", not why and words() == ["low", None, None], (why, words()))
    P.plan.clear(); n = len(P.got); b = paid(); b.ask("Hi"); b.ask("Again"); check("one that knows the word gets it every time", words() == ["low", "low"], words())
    P.plan.clear(); check("nothing there at all", "Is it running?" in raises(brain.Down, lambda: brain.OpenBrain("qwen", "Rules.", "http://127.0.0.1:9/v1").ask("Hi")))
    b = local(sees=False); b.ask("Look", picture="AAAA"); check("a model without eyes is told so", "cannot see pictures" in P.got[-1][2]["messages"][-1]["content"], P.got[-1][2])
    b = local(); b.ask("Look", picture="AAAA"); check("a model with eyes gets the picture", P.got[-1][2]["messages"][-1]["content"][0]["image_url"]["url"].endswith("AAAA"), P.got[-1][2])
    b = local(context=1000); [b.ask("x" * 900) for _ in range(6)]
    check("a small memory drops the oldest, never the rules", b.talk[0]["content"] == "Rules." and sum(map(b.size, P.got[-1][2]["messages"])) <= 3000 and P.got[-1][2]["messages"][1]["role"] == "user", [m["role"] for m in b.talk])
    P.plan.update(say=["a "] * 200, slow=.05); b = local(); t = threading.Timer(.4, b.kill); t.start(); start = time.time()
    why = raises(Exception, lambda: b.ask("Long")); check("stop ends an answer at once", time.time() - start < 3 and b.gone() and why, (why, time.time() - start)); P.plan.clear()
    P.plan.update(say=["a "] * 200, slow=.05); b = local(); threading.Timer(.4, b.drop).start(); start = time.time(); r = b.ask("Long"); P.plan.clear()
    check("an answer nobody waits for is cut short, and the question stays", time.time() - start < 1.5 and 0 < len(r["text"]) < 60 and not b.gone() and [m["role"] for m in b.talk] == ["system", "user", "assistant"], (time.time() - start, r, b.talk))
    P.plan.update(say=["click 3\n"] + ["MANGO is the word. "] * 5000); c = local(); start = time.time(); why = raises(brain.Down, lambda: c.ask("Loop"))
    check("a model that goes in circles is stopped", "repeating itself" in why and time.time() - start < 3 and len(c.talk) == 1, (why, time.time() - start))
    ends = '{"do":"done","say":"Yes."}\n{"do":"look"}\n'; P.plan.update(say=['{"do":"click","id":3}\n'] + [ends] * 500); d = local(); d.plans = True
    check("one that repeats its ending has answered: up to the first of them", d.ask("Loop")["text"].splitlines() == ['{"do":"click","id":3}', '{"do":"done","say":"Yes."}'] and len(d.talk) == 3, d.talk[1:])
    P.plan.update(say=["a", "b"] * 100, slow=.05); c.most = .5; check("and one that takes for ever", "too long" in raises(brain.Down, lambda: c.ask("Long"))); P.plan.clear()
    check("rows of a table or a list are not circles", not brain.circles("\n".join(f"click {i}" for i in range(200))) and not brain.circles("-" * 900))
    b.drop(); check("and the next answer is whole", b.ask("Next")["text"] == "Hello." and len(P.got[-1][2]["messages"]) == 4, b.talk)
    client = anthropic.Anthropic(api_key="x" * 9, base_url=at, max_retries=0)
    a = brain.AnthropicBrain("claude-sonnet-5-6", "Rules.", client=client); heard = []
    r = a.ask("Hi", heard.append); a.ask("Again", picture="AAAA"); sent = P.got[-1][2]
    check("Claude with a key", r["final"] == "Hello." and heard == ["Hel", "lo."], (r, heard))
    check("what it thought goes back unchanged", [c["type"] for c in sent["messages"][1]["content"]] == ["thinking", "text"] and sent["messages"][1]["content"][0]["signature"] == "sig", sent["messages"][1])
    check("low effort, and the rules are kept ready", sent["output_config"] == dict(effort="low") and sent["system"][0]["cache_control"]["ttl"] == "1h" and "thinking" not in sent and "tools" not in sent, sent)
    before = list(a.talk); P.plan.update(nothing=True); r = raises(brain.Down, lambda: a.ask("Hi"))
    check("an empty Claude turn keeps neither the question nor a made-up answer", a.talk == before, a.talk[len(before):])
    P.plan.clear(); a.ask("Again"); sent = P.got[-1][2]["messages"]
    check("Claude ends without a word: no empty answer goes back, which the service would refuse from then on", "gave no answer" in r and all(m["content"] and all(c.get("text", "x") for c in m["content"]) for m in sent), sent)
    for blank in ("\n\n",):
        P.plan.update(blank=blank); a.ask("Hi"); P.plan.clear(); a.ask("Again"); back = P.got[-1][2]["messages"][-2]["content"]
        check(f"Claude thinks and then says {blank!r}: the thought goes back with a word behind it, else the service refuses", [c["type"] for c in back] == ["thinking", "text"] and back[0]["signature"] == "sig" and back[1]["text"].strip(), back)
    P.plan.update(end="refusal"); n = len(a.talk); check("Claude refuses", raises(brain.Refused, lambda: a.ask("Hi")) == "Claude turned that one down" and len(a.talk) == n, len(a.talk) - n)
    P.plan.clear(); P.plan.update(status=401, kind="authentication_error"); check("a wrong Claude key", "did not accept the key" in raises(brain.Down, lambda: a.ask("Hi")))
    P.plan.update(status=400, kind="invalid_request_error", why="Your credit balance is too low"); check("no credit left", "no credit left" in raises(brain.Down, lambda: a.ask("Hi"))); P.plan.clear()
    P.plan.update(breaks="overloaded_error"); n, app = len(a.talk), (Path(brain.__file__).with_name("app.py")).read_text("utf-8")
    busy = re.compile(re.search(r're\.search\(r"(\S.*?)", str\(broke\.get\("brain"\)\)\)', app)[1])          # a new version that meets this at its start is not taken back for it
    why = raises(brain.Down, lambda: a.ask("Hi")); check("Claude is overloaded in the middle of an answer: that is what he hears, and not a number that means all is well", "is overloaded" in why and busy.search(why) and len(a.talk) == n, why)
    P.plan.update(breaks="api_error"); why = raises(brain.Down, lambda: a.ask("Hi")); check("or it breaks there", "problem of its own" in why and busy.search(why), why)
    P.plan.update(breaks="rate_limit_error"); why = raises(brain.Down, lambda: a.ask("Hi")); check("or that was too much for the key", "too much right now" in why, why); P.plan.clear()
    os.environ.pop("TERP_NO_KEY", None); check("no key set", "There is no key in TERP_NO_KEY" in raises(brain.Down, lambda: brain.AnthropicBrain("m", "r", "TERP_NO_KEY")))


def variables():
    """What other programs' setups leave in Windows' variables: where requests go because of it is said, and OpenAI's own numbers go to nobody else."""
    s = ThreadingHTTPServer(("127.0.0.1", 0), Pretend); threading.Thread(target=s.serve_forever, daemon=True).start()
    at, names = f"http://127.0.0.1:{s.server_port}", ("OPENAI_BASE_URL", "ANTHROPIC_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID", "OPENAI_API_KEY", "TERP_OTHER_KEY")
    had = {k: os.environ.pop(k, None) for k in names}; mine = lambda **m: parts.mind(m, 0, parts.FILE); lower = lambda h: {k.lower(): v for k, v in h.items()}
    openai_, claude, plan, other = lambda: mine(use="api", maker="openai", model="m"), lambda: mine(use="api"), lambda: mine(use="claude"), lambda: mine(use="api", model="m", address=at + "/v1", key="TERP_OTHER_KEY")
    try:
        check("without such a variable: the usual names", [parts.goes(f()) for f in (openai_, claude, plan)] == ["OpenAI", "Anthropic", "Anthropic"] and [parts.where(f())[1:] for f in (openai_, plan)] == [("api.openai.com", 443), ("api.anthropic.com", 443)], 0)
        os.environ.update(OPENAI_BASE_URL="https://api.openai.com/v1", ANTHROPIC_BASE_URL="https://api.anthropic.com"); check("  nor with the usual address in it", [parts.goes(f()) for f in (openai_, claude, plan)] == ["OpenAI", "Anthropic", "Anthropic"], 0)
        os.environ.update(OPENAI_BASE_URL="http://one.example.com:81/v1", ANTHROPIC_BASE_URL="https://two.example.com")
        told = [parts.goes(f()) for f in (openai_, claude, plan)]; check("an address in Windows' variables: that one is named", told == ["one.example.com, as OPENAI_BASE_URL in Windows says"] + ["two.example.com, as ANTHROPIC_BASE_URL in Windows says"] * 2, told)
        text = parts.leaves(setup("")); check("  on the settings page too, and nobody else", "two.example.com" in text and "Anthropic," not in text and "to Anthropic" not in text, text)
        check("  and it is looked for there", [parts.where(f())[1:] for f in (openai_, plan)] == [("one.example.com", 81), ("two.example.com", 443)], 0)
        check("  with a warning when a key goes there in the clear", [parts.bare(f()) for f in (openai_, claude, plan)] == ["one.example.com", "", ""], 0)
        os.environ["ANTHROPIC_BASE_URL"] = "https://two.example.com/v1?team=1"; check("  whatever hangs on that address", parts.goes(plan()).startswith("two.example.com,"), parts.goes(plan()))
        check("  an address in the setup, a model at home and ChatGPT's plan have nothing to do with it", [parts.redirected(m) for m in (other(), mine(use="local", model="m"), mine(use="chatgpt"))] == [("", "")] * 3, 0)
        os.environ.update(OPENAI_BASE_URL="https://API.MARTLLM.COM/v1?team=hidden", ANTHROPIC_BASE_URL="https://api.martllm.com")
        for f, name in ((openai_, "OPENAI_BASE_URL"), (claude, "ANTHROPIC_BASE_URL"), (plan, "ANTHROPIC_BASE_URL")):
            told = parts.goes(f())
            check(f"  {name} names the independent seller too", "independent seller" in told and name in told and "hidden" not in told, told)
        home = mine(use="local", model="m")
        for role in ("brain", "thinker", "helper", "spare"):
            s_ = dict(setup(""), brain=home, thinker=home, voice=dict(use="none"), addons=dict(use=[]))
            s_[role] = openai_()
            text = parts.leaves(s_)
            check(f"  a seller reached through Windows as {role} gets the same warning", "independent seller" in text and "has not verified" in text and "Verified providers only" in text, text)
        os.environ["OPENAI_BASE_URL"] = "https://api.martllm.com.example.test/v1"
        check("  a longer host is somebody else", parts.goes(openai_()) == "api.martllm.com.example.test, as OPENAI_BASE_URL in Windows says", parts.goes(openai_()))
        check("  an explicit gateway is still the only destination", parts.goes(other()) == "127.0.0.1", parts.goes(other()))
        os.environ.update(OPENAI_ORG_ID="org-1", OPENAI_PROJECT_ID="proj-1", OPENAI_API_KEY="k", TERP_OTHER_KEY="k", OPENAI_BASE_URL=at + "/v1")
        for name, m, want in ("another service", other(), None), ("a model at home", mine(use="local", model="m", address=at + "/v1"), None), ("OpenAI, wherever that is", openai_(), "org-1"):
            brain.made(m, "Rules.", False).ask("Hi"); h = lower(Pretend.got[-1][1]); check(f"  the numbers of his OpenAI account: {name}", (h.get("openai-organization"), h.get("openai-project")) == (want, want and "proj-1"), h)
    finally:
        s.shutdown()
        os.environ["OPENAI_ORG_ID"] = "org-1"; kept = [brain.made(mine(use="api", maker="openai", model="m", key="TERP_OTHER_KEY", address=a), "Rules.", False).client.organization for a in ("https://eu.api.openai.com/v1", "https://api.openai.com:443/v1", "https://api.openai.com.example.com/v1", "https://notapi.openai.com.example.com/v1")] if os.environ.get("TERP_OTHER_KEY") else []
        check("  OpenAI's own addresses for a region get them, one that only looks alike does not", kept == ["org-1", "org-1", None, None], kept)
        for k in names: os.environ.pop(k, None)
        os.environ.update({k: v for k, v in had.items() if v is not None})


def marked():
    """Codex's config.toml as Windows' own editors save it, with a byte order mark in front."""
    import chatgpt
    was, chatgpt.HOME = chatgpt.HOME, Path(tempfile.mkdtemp())
    rpc = lambda method, params: dict(data=[dict(hooks=[], errors=[])])
    try:
        (chatgpt.HOME / "config.toml").write_text('[mcp_servers.files]\ncommand = "x"\n', "utf-8-sig")
        got = []; why = raises(ValueError, lambda: got.extend(chatgpt.servers()))
        check("Codex's settings with a mark in front, as Notepad saves them, are read", got == ["files"], why or got)
        check("and do not count as hooks of his own", not chatgpt.hooked(rpc, "t"))
    finally:
        chatgpt.HOME = was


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
        ("braces that came double", line(a) + '\n{"do":"done","expect":{{"shows":"x"}}}\n', [a, dict(do='unreadable {"do":"done","expect":{{"shows":"x"}}}')]),
        ("no steps at all", "I would rather talk about {it}.", [])]:
        for size in (1, 7, 1000):
            s = Steps(); got = [x for i in range(0, len(wrote), size) for x in s.add(wrote[i:i + size])] + s.end()
            if got != want: break
        check(f"steps are found whole: {name}", got == want, got)
    s = Steps(); got = s.add('Click it {"do": click the row}\n{"do": "click", id: 3}\n' + line(b) + "\n") + s.end()
    check("a step that cannot be read is never left out in silence", got[0]["do"].startswith("unreadable") and got[-1] == b, got)
    short_ones(Steps)
    check("and nonsense stays nonsense", raises(ValueError, lambda: json.loads(mend('{"do": click the button'))))


def short_ones(Steps):
    """`click 5` is four tokens, {"do":"click","id":5} is ten. Both are read, and what is not quite either is never left out in silence."""
    from steps import brief
    want = [dict(do="click", id=5), dict(do="set", id=8, value='Ada "the first" Lovelace'), dict(do="set", id=9, value="a\nb", add=True), dict(do="menu", path=["File", "Save as..."]),
            dict(do="key", keys="ctrl+shift+s"), dict(do="scroll", way="down"), dict(do="scroll", way="up", id=12), dict(do="scroll", to="release \"notes\""), dict(do="type", text="click 7"), dict(do="point", target="the red dot"), dict(do="look"),
            dict(do="pc", act="volume", to=30), dict(do="timer", minutes=10, **{"for": "pasta"}), dict(do="tab", window=2, id=14, say="Here."), dict(do="tab", id=3), dict(do="go", url="https://x.com/a b", say="Here."),
            dict(do="open", app="Spotify"), dict(do="window", window=2, say="Here."), dict(do="ask", say="Which one, 5 or 6?"), dict(do="fail", say="No."), dict(do="answer", say='It says "done".'), dict(do="think", needs="web"),
            dict(do="done", expect=[dict(shows="Ada, 2"), dict(gone="Bo"), dict(id=13, selected=True), dict(id=4, selected=False), dict(id=8, value="x"), dict(changed=5), dict(address="/watch")], say="Added."),
            dict(do="done", expect=[], say="Ok."), dict(do="done", expect=[]), dict(do="done", expect=[dict(shows="A", id=14)], say="ok")]
    wrote = "\n".join(map(brief, want))
    for size in (1, 5, 10000):
        s = Steps(); got = [x for i in range(0, len(wrote), size) for x in s.add(wrote[i:i + size])] + s.end()
        if got != want: break
    check("short steps come back as they were written", got == want, [(g, x) for g, x in zip(got, want) if g != x][:2])
    check("and most of them are short", sum(line[0] == "{" for line in wrote.split("\n")) == 2, wrote)
    a, b, c = dict(do="click", id=3), dict(do="set", id=8, value="Ada"), dict(do="done", expect=[dict(shows="Ada")], say="ok")
    for name, wrote, want in [
        ("mixed with JSON", 'click 3\n{"do":"set","id":8,"value":"Ada"}\ndone shows "Ada" "ok"', [a, b, c]), ("in a code block, with words", 'Sure.\n```\nclick 3\nset 8 "Ada"\ndone shows "Ada" say "ok"\n```\nThat is all.', [a, b, c]),
        ("written a little differently", 'click [3]\nset 8 = Ada\ndone [{"shows":"Ada"}] "ok"', [a, b, c]), ("a line break inside the quotes", 'set 8 "one\ntwo"\nclick 3', [dict(do="set", id=8, value="one\ntwo"), a]),
        ("a click in a text", 'type "one\nclick 3\ntwo"\nclick 3', [dict(do="type", text="one\nclick 3\ntwo"), a]),
        ("a comma too many behind the last check", 'click 3\nset 8 "Ada"\ndone shows "Ada",\n', [a, b, dict(do="done", expect=[dict(shows="Ada")])]),
        ("words that only look like a step", "Click the button, then look around.\nDone with that.\nclick 3", [a])]:
        for size in (1, 7, 1000):
            s = Steps(); got = [x for i in range(0, len(wrote), size) for x in s.add(wrote[i:i + size])] + s.end()
            if got != want: break
        check(f"short steps: {name}", got == want, got)
    for wrong in ("click the row", 'set 8 "Ada', "set the name to Ada", "key all of them", "done and dusted", "done and", 'click 3 and 4'):
        s = Steps(); got = s.add(wrong + "\n" + "click 7\n") + s.end()
        check(f"not a step, and said so: {wrong}", got and str(got[0]["do"]).startswith("unreadable"), got)
    def read(wrote):
        """What is understood, if it is the same in pieces of every size."""
        every = []
        for size in (1000, 1, 2, 7):
            s = Steps(); every.append([x for i in range(0, len(wrote), size) for x in s.add(wrote[i:i + size])] + s.end())
        return every[0] if every.count(every[0]) == 4 else every
    put, press, many = lambda t: dict(do="set", id=8, value=t), dict(do="click", id=3), "word " * 14
    for wrote, want in [("click 3.", press), ('set 8 "Ada";', put("Ada")), ("look.", dict(do="look")), ("done.", dict(do="done", expect=[])), ('done shows "Ada",', dict(do="done", expect=[dict(shows="Ada")])), ("look\r", dict(do="look")),
                        ('answer: "It is three."', dict(do="answer", say="It is three.")), ('set: 8 "Ada"', put("Ada")), ('set 8, "Ada"', put("Ada")), ('set "City", "Rome"', dict(do="set", name="City", value="Rome")), ("set 8 'it's me'", put("it's me")), ("set 8 „Ada“", put("Ada")),
                        ("menu File → Save as...", dict(do="menu", path=["File", "Save as..."])), ('menu ["File","Save"]', dict(do="menu", path=["File", "Save"])), ("key ctrl + s", dict(do="key", keys="ctrl+s")), ("key ctrl+.", dict(do="key", keys="ctrl+.")),
                        ("scroll to bottom", dict(do="scroll", way="bottom")), ('think "web"', dict(do="think", needs="web")), ("go to https://a.com/b", dict(do="go", url="https://a.com/b")), ('go https://a.com "Here."', dict(do="go", url="https://a.com", say="Here.")),
                        ('done "Saved." shows "Ada"', dict(do="done", expect=[dict(shows="Ada")], say="Saved.")), ('done 8 = 5 "ok"', dict(do="done", expect=[dict(id=8, value="5")], say="ok"))]:
        got = read("click 7\n" + wrote + "\nclick 9\n"); check(f"almost the short form: {wrote!r}", got == [dict(do="click", id=7), want, dict(do="click", id=9)], got)
    for text, wrote in [('He said "hi" to me', 'set 8 "He said "hi" to me"'), (many + 'he said "hi" and (see "notes") left', f'set 8 "{many}he said "hi" and (see "notes") left"'), (many + 'he said "hi" now', '{"do":"set","id":8,"value":"' + many + 'he said "hi" now"}'),
                        (r"C:\new\test\bob.txt", r'set 8 "C:\new\test\bob.txt"'), (r"C:\new\test\bob.txt", r'{"do":"set","id":8,"value":"C:\new\test\bob.txt"}'), (r"C:\new\test", r'set 8 "C:\\new\\test"'), (r"C:\Work\bob", r'{"do":"set","id":8,"value":"C:\Work\bob"}'),
                        (r"\\server\share\new", r'set 8 "\\server\share\new"'), ("C:\\Work\\bob\\new" + "\\test" * 12, 'set 8 "C:\\Work\\bob\\new' + "\\test" * 12 + '"'), ("Q" ":\nWho? \\d", 'set 8 "Q' r':\nWho? \d"'), (many + "a ", f'set 8 "{many}a "')]:
        got = read(wrote + "\nclick 3\n"); got = [dict(x, value=str(x["value"])) if "value" in x else x for x in got]; check(f"the whole text, as it was meant: {wrote[-44:]!r}", got == [put(text), press], got)
    for wrong in ('set 8 "a" "b"', 'done "a" "b"', "done and", "click 3, click 7", "click 3 and 4.", "menu [5]"):
        got = read(wrong + "\nclick 7\n"); check(f"still no step, and said so: {wrong}", str(got[0].get("do")).startswith("unreadable"), got)
    got = read('click 3\n{"do":"click","id":1'); check("an answer that broke off in a number: nobody knows whether it was 1 or 12", got[0] == press and len(got) == 2 and str(got[1]["do"]).startswith("unreadable"), got)
    for text, wrote in [("- add milk\n- look at the sea\nopen the door", 'set 8 "- add milk\n- look at the sea\nopen the door"'), (many + "\n- add milk\nlook at the sea\nend", f'set 8 "{many}\n- add milk\nlook at the sea\nend"'), (many + '\n\n"Hi" is all', f'set 8 "{many}\\n\\n"Hi" is all"'),
                        (r"\bmat\b\d+", r'set 8 "\bmat\b\d+"'), (r"\frac{a}{b} \beta", r'{"do":"set","id":8,"value":"\frac{a}{b} \\beta"}'), ("D" ":\nNext", 'set 8 "D' r':\nNext"'), ("\\\\" + "n", r'set 8 "\\\\n"')]:
        got = read(wrote + "\nclick 3\n"); got = [dict(x, value=str(x["value"])) if "value" in x else x for x in got] if isinstance(got[0], dict) else got; check(f"nothing in a text is taken for a step or a sign: {wrote[-44:]!r}", got == [put(text), press], got)
    from steps import Flow
    for wrote in (f'set 8 "{many}a 6" pipe"', '{"do":"set","id":8,"value":"' + many + 'a 6" pipe"}'):
        s = Steps(); got = s.add(wrote[:-12]); flow = got[0]["value"]; s.add(wrote[-12:]); s.add("\nclick 3\n"); s.end()
        check(f"a text that stops at a quote in the middle is not passed off as all of it: {wrote[-12:]}", isinstance(flow, Flow) and "stopped at a quote" in raises(ValueError, flow.whole), got)
    for name, wrote in (("spread out", dict(indent=1)), ("half spread out", None)):
        want = dict(do="done", expect=[dict(shows="Ada"), dict(gone="Bo")], say="ok"); wrote = json.dumps(want, **wrote) if wrote else '{"do":"done","expect":[\n {"shows":"Ada"},\n {"gone":"Bo"}\n],"say":"ok"}'
        got = read(wrote + "\nclick 3\n"); check(f"every check of a step counts that is {name} over lines", got == [want, press], got)
    got = read('{\n"do":"click",\n"id":3\n{\n"do":"click",\n"id":7\n}'); check("a bracket that is missing there costs no step", got == [press, dict(do="click", id=7)], got)
    s = Steps(); check("half a number is not a number yet", s.add("click 1") == [] and s.add("2\n") == [dict(do="click", id=12)])
    s = Steps(); check("a whole object runs before the line is over", s.add('{"do":"click","id":3}') == [a] and s.add("\n") + s.end() == [])
    b = brain.OpenBrain("m", "rules", "http://127.0.0.1:9/v1"); b.talk += [dict(role="user", content="q"), dict(role="assistant", content='Sure! {"do":"click", "id":3}')]; b.wrote("click 3")
    check("it only ever sees its answers written properly", b.talk[-1]["content"] == "click 3" and b.talk[-2]["content"] == "q")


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
    class Writes:
        long = 10 ** 9
        def __init__(self, *said): self.said = list(said)
        def ask(self, text, on_text=None, picture=None): on_text(self.said.pop(0) + "\n"); return {}
    window.holds = lambda x: False; l.brain = Writes('done shows "Saved",', 'fail "enough"'); r = l.run("do something odd", window); check("a comma too many at the end of an answer is not a brain that broke", r["status"] != "error", r)
    window.holds = lambda x: isinstance(x, dict) and "Saved" in str(x.get("shows"))
    for name, wrote, want, say in [("a number", dict(do="answer", say=42), "answer", "42"), ("two sentences in a list", dict(do="ask", say=["Which?", "A or B?"]), "ask", "Which? A or B?"), ("nothing", dict(do="answer", say=None), "answer", ""),
                                   ("a check that is only true", dict(do="done", expect=True, say="ok"), "fail", "enough"), ("a control in brackets", dict(do="click", id=[3]), "fail", "enough"), ("two controls", dict(do="click", id=[3, 4]), "fail", "enough")]:
        l.brain = Writes(json.dumps(wrote), 'fail "enough"')
        try: r = l.run("do something odd", window, 5, Fake(describe=lambda w: "", known=lambda h: None))
        except Exception as e: r = dict(status=repr(e), say="")
        check(f"another form than asked for ends no request: {name}", (r["status"], r["say"]) == (want, say), r)
    from steps import proper
    for wrote, want in ((dict(shows="Saved"), [dict(shows="Saved")]), ("Saved", ["Saved"]), (True, []), ([dict(id=[3], value="x"), 5], [dict(id=3, value="x")])): got = proper(dict(do="done", expect=wrote)); check(f"checks written as {wrote}", got["expect"] == want, got)
    check("[3] is 3, as the window writes it, and an add-on's own step stays as it is", proper(dict(do="click", id=[3])) == dict(do="click", id=3) and proper(dict(do="agent", say=[1], id=[2])) == dict(do="agent", say=[1], id=[2]))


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
    rules(); marked(); pretend(); variables(); slips(); recover()
# ---- a menu in a window that Windows does not let come to the front -------
def menus(path, layers, fails=()):
    """layers: what can be read before each press. Gives what was pressed, and whether it went well."""
    import types, pilot as L
    pressed, depth = [], [0]
    class Win:
        at, snapshot, rows = dict(pid=1, window_id=1), "s", {}
        def read(w):
            w.rows = {n: dict(role=x[0], label=x[1], enabled=len(x) < 3) for n, x in enumerate(layers[min(depth[0], len(layers) - 1)])}; return w
    win = Win()
    def call(what, element_token=None, **k):
        pressed.append(win.rows[int(element_token.split(":")[1])]["label"]); depth[0] += 1; return dict(ok=pressed[-1] not in fails, ms=1, data={}, text="")
    me = types.SimpleNamespace(hands=types.SimpleNamespace(call=call)); return pressed, bool(L.TerpPilot.menu_by_name(me, win, path))
M, B = "MenuItem", "Button"
for name, got, want in (
        ("one entry after the other", menus(["File", "Export"], [[(M, "File"), (M, "Edit")], [(M, "File"), (M, "Export..."), (M, "Exit")]]), (["File", "Export..."], True)),
        ("two of the same name: neither", menus(["File"], [[(M, "File"), (M, "File")]]), ([], False)),
        ("something like it is not it", menus(["File", "Export"], [[(M, "File")], [(M, "Export and delete"), (M, "Import")]]), (["File"], False)),
        ("a button of that name is no menu", menus(["Delete"], [[(B, "Delete")]]), ([], False)),
        ("what is greyed out stays unpressed", menus(["Edit"], [[(M, "Edit", "grey")]]), ([], False)),
        ("it stops at the first that fails", menus(["File", "Export"], [[(M, "File")], [(M, "Export")]], fails=("File",)), (["File"], False))):
    check(f"menu by name: {name}", got == want, got)

# ---- a model at home reads ahead for the planner only, a service for every part -------
import brain as _b
class _Asked(_b.OpenBrain):
    def __init__(s, slow): s.rules, s.slow, s.asked = "x" * 9000, slow, []
    def ask(s, text, *a, **k): s.asked.append(text); return dict(text="ok", final="ok")
for slow, ask, want in ((True, None, 0), (True, "Warm up. Reply with the step look only.", 1), (False, None, 1)):
    one = _Asked(slow); back = one.warm(ask) if ask else one.warm()
    check(f"read ahead: {'at home' if slow else 'service'}, {'planner' if ask else 'another part'}", len(one.asked) == want and back is one, one.asked)

print(f"{good}/{good + bad}")
sys.exit(bad > 0)
