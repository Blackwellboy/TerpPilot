"""Why there is no answer: does he hear what happened and what to do, whoever failed and however it was put? Costs nothing, asks nobody: the services are pretended on this PC.

    python lab/whynot_test.py
"""
import json, queue, re, ssl, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import anthropic, httpx2, openai
import brain, busy, chatgpt, line, sent, voice, whynot
busy.SHORT = busy.LOAD = 0           # what is said is tried here. How long it waits before that is busy_test's
good = bad = 0
SECRET = "sk-" + "never0read0this0out0loud"
MARK = "Zebra"                      # stands in every text of a server. It may never come through


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok: print("FAIL", name, f"| {seen!r}"[:400], flush=True)


def speakable(name, said, codes=True):
    """No code, no address, no key, nothing of theirs, and it says what to do."""
    check(f"{name}: can be read out", not re.search(r"https?:|/v1|\d+\.\d+\.\d+|:\d{4,}|[{}<>]|Error|" + MARK, said) and SECRET not in said and not re.search(r"\b[45]\d\d\b", said), said)
    check(f"{name}: short, and what to do", len(said) <= 190 and said.count(". ") >= 1 and said[-1] in ".?", said)


# ---- on a plan: what Claude Code and Codex say. asked: who was asked ------------------------
def codex(info, message): return str(dict(message=message + " " + MARK, codexErrorInfo=info, additionalDetails=None))
PLANS = [
    ("ChatGPT", "You've reached your rate limit. Try again shortly.", "Wait a minute"),
    ("Claude", "Not logged in \u00b7 Please run /login", "Claude is signed out on this PC. Sign in to Claude Code, then ask me again."),
    ("Claude", "Login expired \u00b7 Please run /login", "Claude is signed out"), ("Claude", "OAuth token revoked \u00b7 Please run /login", "Claude is signed out"),
    ("Claude", "Failed to authenticate. API Error: 401 " + MARK, "Claude is signed out"), ("Claude", "API Error: 401 " + MARK, "Claude is signed out"),        # it said ChatGPT here
    ("Claude", "Invalid API key \u00b7 Fix external API key", "Delete the variable ANTHROPIC_API_KEY"),
    ("Claude", "You've hit your limit \u00b7 resets 5pm (Europe/Oslo)", "Your Claude plan is used up for now. It resets 5pm. Ask me again then."),
    ("Claude", "You've hit your Opus limit \u00b7 resets Dec 27, 3:30pm (Europe/Oslo)", "Your Claude plan is used up for now, for Opus. It resets Dec 27, 3:30pm."),
    ("Claude", "You've hit your session limit", "Ask me again later, or choose another brain"), ("Claude", "You've hit your limit \u00b7 resets " + MARK, "Ask me again later"),
    ("Claude", "You've hit your monthly spend limit \u00b7 /usage-credits to raise it", "no credit left"), ("Claude", "Credit balance too low \u00b7 Add funds: https://example.com/billing", "no credit left"),
    ("Claude", "Your org is out of usage \u00b7 add funds to continue", "no credit left"),
    ("Claude", "Server is temporarily limiting requests (not your usage limit)", "Claude says that is too much right now. Wait a minute"),          # it said "usage limit)." here
    ("Claude", "API Error: Request rejected (429) " + MARK, "Wait a minute"), ("Claude", "API Error: 429 " + MARK, "Wait a minute"),
    ("Claude", "API Error: Repeated 529 Overloaded errors", "Claude is overloaded right now"), ("Claude", 'API Error: 529 {"type":"error","error":{"type":"overloaded_error"}}', "overloaded"),
    ("Claude", "API Error: 500 " + MARK, "problem of its own"), ("Claude", "Request timed out. Check your internet connection and proxy settings", "took too long"),
    ("Claude", "Prompt is too long", "smaller part"), ("Claude", "There's an issue with the selected model (x). It may not exist or you may not have access to it.", "does not have the model I use"),
    ("Claude", "Claude Opus is not available with the Claude Pro plan. " + MARK, "does not have the model I use"),
    ("Claude", "It looks like your version of Claude Code (2.1.1) needs an update.", "Claude Code on this PC is too old. Update it"), ("Claude", "claude exited: error: unknown option '--effort'", "too old"),
    ("Claude", "Unable to connect to API: SSL certificate verification failed (X)", "Windows does not trust a filter or virus scanner on the way"), ("Claude", "Unable to connect to API: sign in to network or proxy. " + MARK, "has a sign-in page, sign in there first"),
    ("Claude", "claude exited: " + MARK, "Claude Code stopped by itself. Ask me once more"),
    ("ChatGPT", codex("unauthorized", "Your access token could not be refreshed."), chatgpt.OUT), ("ChatGPT", chatgpt.OUT, chatgpt.OUT), ("ChatGPT", codex(dict(httpConnectionFailed=dict(httpStatusCode=401)), "unexpected status 401 Unauthorized:"), chatgpt.OUT),
    ("ChatGPT", codex("usageLimitExceeded", "You\u2019ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 3:45 PM."), "Your ChatGPT plan is used up for now. It resets 3:45 PM."),
    ("ChatGPT", codex("usageLimitExceeded", "You\u2019ve hit your usage limit. Try again at Dec 27th, 2026 3:45 PM."), "It resets Dec 27th, 2026 3:45 PM."),
    ("ChatGPT", codex("usageLimitExceeded", "Your workspace is out of credits. Add credits to continue."), "no credit left"),
    ("ChatGPT", codex("serverOverloaded", "Selected model is at capacity. Please try a different model."), "ChatGPT is overloaded"), ("ChatGPT", codex("contextWindowExceeded", "x"), "smaller part"),
    ("ChatGPT", codex("modelNotFound", "x"), "Your ChatGPT plan does not have the model"), ("ChatGPT", codex("internalServerError", "We\u2019re currently experiencing high demand"), "overloaded"),
    ("ChatGPT", codex(dict(responseTooManyFailedAttempts=dict(httpStatusCode=429)), "exceeded retry limit, last status: 429 Too Many Requests"), "Wait a minute"),
    ("ChatGPT", codex(dict(httpConnectionFailed=dict(httpStatusCode=403)), "unexpected status 403 Forbidden:"), "does not let this account in"),
    ("ChatGPT", codex(dict(responseStreamDisconnected=dict(httpStatusCode=None)), "stream disconnected before completion:"), "broke off in the middle"),
    ("Claude", "API Error: Rate limit reached", "Wait a minute"), ("Claude", "Unable to connect to API (UNABLE_TO_VERIFY_LEAF_SIGNATURE)", "Windows does not trust a filter"),
    ("ChatGPT", codex(None, "stream disconnected before completion: tls handshake eof"), "broke off in the middle"), ("ChatGPT", codex("policyCapacityUnavailable", "x"), "ChatGPT is overloaded"),
    ("ChatGPT", "the codex app is not installed", "Codex is missing on this PC. Run install.cmd again"), ("ChatGPT", chatgpt.BILLED, chatgpt.BILLED), ("ChatGPT", "codex exited", "Codex stopped by itself"),
    ("ChatGPT", "Codex still offers tools to its own agent: a, b", "Switch them off in Codex")]
for who, text, want in PLANS:
    e = RuntimeError(text); e.asked = who; said = brain.plainly(e); name = f"{who}: {text[:60]}"
    check(name, want in said, said)
    speakable(name, said)
    check(f"{name}: nobody else is blamed", ("ChatGPT" if who == "Claude" else "Claude") not in said, said)
    if "SSL" in text: check("a certificate is nothing to wait for", line.STAYS.search(text))
e = RuntimeError("KeyError 'x' " + MARK); check("what nobody knows stays what it was", brain.plainly(e) == "My brain stopped working on that. Ask me once more.", brain.plainly(e))
check("ask once more, only where that can help", not [t for w, t, _ in PLANS for e in [RuntimeError(t)] if "once more" in brain.plainly(e) and not re.search(r"exited|disconnected|timed out", t)])


# ---- over HTTP: the libraries themselves, against a service that fails in every way ---------------
class Service(BaseHTTPRequestHandler):
    protocol_version, plan = "HTTP/1.1", {}

    def log_message(self, *_): pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); p, chat = self.plan, self.path.endswith("/chat/completions")
        if p["status"] != 200 or "after" not in p:
            out = p["raw"].encode() if "raw" in p else json.dumps(p["body"]).encode()
            self.send_response(p["status"]); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); return self.wfile.write(out)
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers(); self.close_connection = True
        def put(d, name=""):
            out = (f"event: {name}\n" if name else "").encode() + b"data: " + json.dumps(d).encode() + b"\n\n"; self.wfile.write(b"%x\r\n" % len(out) + out + b"\r\n"); self.wfile.flush()
        if chat: put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(content="Hel"), finish_reason=None)]))
        else: put(dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="m", content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))), "message_start")
        if p["after"]: put(p["after"], "" if chat else "error")            # and without that the line just ends


server = ThreadingHTTPServer(("127.0.0.1", 0), Service); threading.Thread(target=server.serve_forever, daemon=True).start(); AT = f"http://127.0.0.1:{server.server_port}"
def says(message, **more): return dict(error=dict(message=f"{message} {MARK} {SECRET}", **more))
def claude(kind, message="", **more): return dict(type="error", error=dict(type=kind, message=f"{message} {MARK} {SECRET}", **more))
CLAUDE = [(401, claude("authentication_error", "invalid x-api-key"), "Anthropic did not accept the key. Put the right one into MY_KEY"), (402, claude("billing_error"), "no credit left"), (403, claude("permission_error"), "does not let this key"),
          (404, claude("not_found_error", "model: m"), "Anthropic has no model called m."), (413, claude("request_too_large"), "smaller part"), (400, claude("invalid_request_error", "prompt is too long: 9 tokens > 8 maximum"), "smaller part"),
          (400, claude("invalid_request_error", "Your credit balance is too low"), "no credit left"), (400, claude("invalid_request_error"), "does not take what I send"), (429, claude("rate_limit_error"), "Wait a minute"),
          (429, claude("rate_limit_error", "You have reached your API usage limits:", details=dict(error_code="enforced_spend_limit_reached")), "no credit left"),
          (500, claude("api_error"), "problem of its own"), (504, claude("timeout_error"), "took too long"), (529, claude("overloaded_error"), "Anthropic is overloaded")]
OPEN = [(401, says("Incorrect API key provided:", code="invalid_api_key"), "Example.com did not accept the key. Put the right one into MY_KEY"), (402, says("Insufficient credits", code=402), "no credit left"), (403, says("no", code="unsupported_country_region_territory"), "does not work in this country"),
        (403, says("flagged", code=403), "does not let this key"), (404, says("The model does not exist", code="model_not_found"), "has no model called m."), (400, says("too many", code="context_length_exceeded"), "smaller part"), (408, says("no"), "took too long"),
        (429, says("Rate limit reached", code="rate_limit_exceeded"), "Wait a minute"), (429, says("You exceeded your current quota, please check your plan", code="insufficient_quota"), "no credit left"), (429, says("x", code="credit_balance_exhausted"), "no credit left"),
        (429, says("x", code="project_spend_limit_exceeded"), "no credit left"), (500, says("x"), "problem of its own"), (502, says("x", code=502), "problem of its own"), (503, says("x", code="server_is_overloaded"), "overloaded"), (400, says("x"), "does not take what I send"),
        (429, says("Rate limit reached for requests"), "Wait a minute"), (429, says("Request too large for m on tokens per min (TPM): Limit 3, Requested 4.", code="rate_limit_exceeded"), "smaller part"), (413, says("Request too large for model m", code="rate_limit_exceeded"), "smaller part"),
        (429, says("You exceeded your current quota. Please retry in 28.1s."), "Wait a minute"), (404, says("No endpoints found that support image input", code=404), "does not take what I send")]
LOCAL = [(404, says('model "m" not found, try pulling it first'), "has no model called m. Check its name"), (500, says("model requires more system memory (9 GiB) than is available (4 GiB)"), "not enough memory for m"),
         (401, says("Unauthorized. No model loaded."), "did not accept the key"), (429, says("No model loaded."), "Wait a minute"),
         (500, says("llama-server process has terminated: CUDA error: out of memory"), "not enough memory"), (503, says("server busy, please try again.  maximum pending requests exceeded"), "busy with something else"),
         (503, says("Loading model", type="unavailable_error", code=503), "still loading m"), (400, says("request (9 tokens) exceeds the available context size (8 tokens)", type="exceed_context_size_error", code=400), "longer context"),
         (400, says("This model's maximum context length is 8 tokens."), "longer context"), (400, says("Cannot truncate prompt with n_keep >= n_ctx"), "longer context"), (400, says("Error rendering prompt with jinja template:"), "cannot use the chat template"),
         (404, says("The model `m` does not exist.", code=404), "has no model called m."), (401, says("Unauthorized"), "did not accept the key"), (500, says("x"), "could not run m"),
         (500, says("error loading model: unknown model architecture"), "could not run m"), (400, says("Error loading model. (Exit code: 18)"), "could not run m"), (404, says("Failed to load model. Error: Model loading was stopped due to insufficient system resources."), "not enough memory")]


def wrong(b):
    try: b.ask("Hi")
    except brain.Down as e: return str(e), getattr(e, "why", "") + repr(e)
    except Exception as e: return f"not for him: {e!r}", ""
    return "no mistake at all", ""


def paid(): b = brain.OpenBrain("m", "Rules.", "https://api.example.com/v1", "MY_KEY", client=openai.OpenAI(base_url=AT + "/v1", api_key=SECRET, max_retries=0)); return b
def own(): return brain.OpenBrain("m", "Rules.", AT + "/v1", client=openai.OpenAI(base_url=AT + "/v1", api_key="none", max_retries=0))
def maker(): return brain.AnthropicBrain("m", "Rules.", "MY_KEY", client=anthropic.Anthropic(api_key=SECRET, base_url=AT, max_retries=0))
for who, make, table in (("Anthropic", maker, CLAUDE), ("a service", paid, OPEN), ("at home", own, LOCAL)):
    for status, body, want in table:
        Service.plan = dict(status=status, body=body); said, log = wrong(make()); name = f"{who} {status} {json.dumps(body)[:70]}"
        check(name, want in said, said); speakable(name, said); check(f"{name}: the log has the status and no key", str(status) in log and SECRET not in log and MARK not in log, log)
    for status in (400, 401, 403, 404, 429, 500, 503): Service.plan = dict(status=status, raw=f"<html>{MARK}</html>"); speakable(f"{who} {status}, a page instead", wrong(make())[0])
    after = claude("overloaded_error", "Overloaded") if make is maker else dict(says("Provider is overloaded", code=503), choices=[])
    Service.plan = dict(status=200, after=after); said, log = wrong(make()); check(f"{who}: overloaded in the middle of an answer", ("busy" if make is own else "overloaded") in said and SECRET not in log, (said, log)); speakable(f"{who}, in the middle", said)
    Service.plan = dict(status=200, after=None); said = wrong(make())[0]; check(f"{who}: the line breaks in the middle", "broke off in the middle" in said, said)

# nobody there, a certificate nobody trusts, a proxy that wants a name
for status, reason, want in ((400, "Model m is not loaded", "is not loaded"), (429, "Rate limit reached", "Wait a minute"),
                             (429, "You exceeded your current quota", "no credit left"), (400, "out of memory", "not enough memory")):
    e = RuntimeError("request failed")
    e.status_code, e.body = status, says(reason)
    problem = brain.broke(e, "LM Studio", "m", "", True)
    check(f"reason only in the response body: {reason}", want in str(problem) and SECRET not in problem.why and MARK not in problem.why, problem)
    speakable(reason, str(problem))

page = f'<html><title>{MARK} guest Wi-Fi</title><form action="/login">Sign in to the network</form></html>'
for status, body, want in ((511, "", "network wants you"), (407, "", "network wants you"), (403, page, "network wants you"),
                           (401, page, "did not accept"), (402, page, "no credit"), (429, page, "Wait a minute"), (403, "<html>Sign in</html>", "does not let")):
    e = RuntimeError("request failed")
    e.status_code, e.body = status, body
    problem = brain.broke(e, "OpenAI")
    check(f"network or provider: {status} {want}", want in str(problem) and MARK not in problem.why, problem)
    speakable("network or provider", str(problem))
check("the hotel login is not the plan's", "in the browser" in brain.plainly(RuntimeError("API Error: 511 " + page)))

request = httpx2.Request("POST", AT)
def under(e):
    try: raise openai.APIConnectionError(request=request) from e
    except openai.APIConnectionError as x: return x
for e, want in ((httpx2.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"), "does not trust the connection"), (httpx2.ProxyError("407 Proxy Authentication Required"), "network wants you to sign in"),
                (httpx2.ConnectError("[Errno 11001] getaddrinfo failed"), "cannot be reached. Check the internet"), (httpx2.ConnectTimeout("timed out"), "cannot be reached"), (ssl.SSLError(1, "[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred"), "cannot be reached"), (httpx2.ReadTimeout("timed out"), "took too long")):
    said = whynot.from_service(under(e), "OpenAI", "m", "K")[0]; check(f"beneath: {e}", want in said, said); speakable(f"beneath: {e}", said)
for said, where in ((whynot.of_plan("proxy", "Claude"), "reach anthropic.com and claude.ai"), (whynot.of_plan("proxy", "ChatGPT"), "reach chatgpt.com and openai.com"), (whynot.of_service("proxy", "OpenRouter"), "reach openrouter.ai"), (whynot.of_service("proxy", "OpenAI"), "reach openai.com"), (whynot.of_service("proxy", "example.com"), "reach example.com")):
    check(f"a company's proxy: who can help, and for which address: {where}", "ask IT" in said and where in said, said); speakable(f"a proxy: {where}", said)
check("nothing runs at home", wrong(brain.OpenBrain("m", "Rules.", "http://127.0.0.1:9/v1"))[0] == "Your model server does not answer. Is it running?", wrong(brain.OpenBrain("m", "Rules.", "http://127.0.0.1:9/v1"))[0])

# ---- names, waiting, and who is asked -----------------------------------------------
for address, want in (("http://127.0.0.1:11434/v1", "Ollama"), ("http://localhost:1234/v1", "LM Studio"), ("http://192.0.2.7:8000/v1", whynot.HOME), ("http://tower:8080/v1", whynot.HOME), ("https://openrouter.ai/api/v1", "OpenRouter"), (None, "OpenAI"), ("https://api.example.com/v1", "example.com")):
    check(f"called by a name: {address}", whynot.at(address) == want, whynot.at(address))
check("waiting for one at home", str(line.Away(("127.0.0.1:11434", "127.0.0.1", 11434))) == "Nothing answers at Ollama.", line.Away(("x", "127.0.0.1", 11434)))
check("and for a plan", str(line.Away(("Claude", "api.anthropic.com", 443))) == "Claude cannot be reached.")
real, line.reaches = line.reaches, lambda *a, **k: True
def through(text, who="Claude"):
    def ask(*a): raise RuntimeError(text)
    try: line.guard(Fake(ask=ask, kill=lambda: None), (who, "api.anthropic.com", 443)).ask("Hi")
    except Exception as e: return e
check("a certificate that ran out: the clock is named, and it is asked again once the way is good", isinstance(e := through("Unable to connect to API: SSL certificate has expired"), line.Away) and "date or time of this PC" in str(e), e)
for text in ("(SELF_SIGNED_CERT_IN_CHAIN)", "(UNABLE_TO_VERIFY_LEAF_SIGNATURE)"): check(f"something else answers, as in a hotel: {text}", isinstance(e := through("Unable to connect to API " + text), line.Away) and "sign-in page" in str(e), e)
check("a broken line still is", isinstance(through("Unable to connect to API (ConnectionRefused)"), line.Away))
check("whoever was asked is named", brain.plainly(through("API Error: 401", "ChatGPT")).startswith("ChatGPT") and brain.plainly(through("API Error: 401")).startswith("Claude")); line.reaches = real
check("for a report: out of credit ran out, a long question did not", sent.wrong(brain.Down(whynot.of_service("credit", "OpenAI"))) == "It ran out" == sent.wrong(brain.Down(whynot.of_service("rate", "OpenAI"))) != sent.wrong(brain.Down(whynot.of_service("long", "OpenAI"))))

check("nor is a network that wants a sign-in", sent.wrong(brain.Down(whynot.of_service("proxy", "OpenAI"))) == "It broke off" and sent.wrong(RuntimeError("Not signed in")) == "It is signed out")
check("Ollama without a key: its cloud wants him to sign in", whynot.of_service("out", "Ollama", "m", home=True).startswith("Ollama is signed out on this PC") and "the key" in whynot.of_service("out", "Ollama", "m", "K", home=True))
def told(info):
    b = object.__new__(brain.CodexBrain); vars(b).update(sides=(s := brain.Side(1),), several=False, news=threading.Condition(), effort="low", number=1)
    def rpc(*a): s.news.append(dict(method="turn/completed", params=dict(turn=dict(status="failed", error=dict(message="x", codexErrorInfo=info))))); return {}
    b.rpc = rpc
    try: b.answer("Hi", None, None)
    except Exception as e: return e
check("a full service is no refusal", not isinstance(e := told("policyCapacityUnavailable"), brain.Refused) and "overloaded" in brain.plainly(e), e)
check("a refusal still is one", all(isinstance(told(x), brain.Refused) for x in ("cyberPolicy", "safetyBlocked")))

# ---- the live voice --------------------------------------------------------------
for text, want in (("thread/realtime/start: unexpected status 429 Too Many Requests", "voice is used up"), ("thread/realtime/start: You\u2019ve hit your usage limit. Try again at 3:45 PM.", "It is back 3:45 PM"), ("the codex app is not installed", "Codex is missing. Choose another voice"),
                   ("account/read: no answer", "The voice did not start. Press Talk"), ("the voice service did not answer", "The voice did not start"), ("the voice is not connected", "not ready yet"), ("the voice service stopped", "The voice did not start. Press Talk"),
                   ("thread/realtime/start: " + MARK, "The voice did not start. Press Talk"), ("thread/start: unexpected status 503 Service Unavailable", "Press Talk again in a few minutes"), (chatgpt.BILLED, "each call costs"),
                   ("initialize: " + MARK, "The voice did not start. Press Talk"), ("thread/realtime/error: " + MARK, "The voice did not start. Press Talk"), ("thread/realtime/start: unexpected status 403 Forbidden", "choose another voice"), ("thread/realtime/start: Your workspace is out of credits", "choose another voice")):
    said = voice.plainly(RuntimeError(text)); check(f"voice: {text}", want in said, said); speakable(f"voice: {text}", said.removesuffix(".") + ".")         # on the bar those with a button beside them end without one
v = object.__new__(voice.Voice); vars(v).update(thread="t", answers=(a := queue.Queue()), about="", rpc=lambda *_: a.put(("error", MARK)))
try: v.start("sdp"); e = None
except RuntimeError as x: e = x
check("voice: what the service says about a failed call is not read out", MARK not in voice.plainly(e) and MARK in str(e), e)
own_ = "This PC's own ears could not start. Type to me instead."; check("voice: our own words pass", voice.plainly(RuntimeError(own_)) == own_)

# ---- the guide answers what he really hears, word for word -------------------------------
source = "".join((Path(__file__).resolve().parents[1] / "src" / n).read_text("utf-8") for n in ("whynot.py", "brain.py", "line.py", "voice.py", "chatgpt.py", "app.py", "start.py", "ui/capsule.html"))
heard = [x for k in {k for k, _ in whynot.KINDS} | {*whynot.BY.values(), "off", ""} for x in (*(whynot.of_plan(k, w) for w in whynot.PROGRAM), *(whynot.of_service(k, w, "m", key, home) for w, key, home in (("OpenAI", "K", False), ("Ollama", "", True))))]
page = (Path(__file__).resolve().parents[1] / "docs/PROBLEMS.md").read_text("utf-8").split("## When it says why", 1)[1].split("\n## ", 1)[0]
quoted = [q for row in page.splitlines() if row.startswith('| "') for q in re.findall(r'"([^"]+)"', row.split(" | ")[0])]
check("the guide has them", len(quoted) > 25, quoted)
for q in quoted: check(f"the guide quotes what is said: {q}", any(q in x for x in heard) or q in source, q)
for x in heard: check(f"the guide has an answer to: {x}", not x or any(q in x for q in quoted) or re.search("git for windows|billed|switched on|this country|does not let|busy with|could not run", x, re.I), x)

print(f"{good}/{good + bad}")
sys.exit(bad > 0)
