"""Why there is no answer, in a sentence for him: what happened, and the one thing to do. It is also read out loud, so there are no codes and no addresses in it.

What a program or a service says about a mistake is only looked at here. It never becomes a part of the sentence, for it can hold anything, a key as well.
The wordings are from Claude Code 2.1, Codex' error.rs, Ollama, llama.cpp, vLLM and the errors of Anthropic, OpenAI and OpenRouter (December 2026). Where none fits, the status counts.
"""
import re
from urllib.parse import urlsplit

HOME = "your model server"
NAMES = {"api.anthropic.com": "Anthropic", "api.openai.com": "OpenAI", "openrouter.ai": "OpenRouter", "api.aimlapi.com": "AI/ML API"}
PROGRAM = dict(Claude="Claude Code", ChatGPT="Codex")           # behind a plan stands a program, and that one can be missing or too old
STATUS = re.compile(r"(?i)(?:api error|unexpected status|last status|httpstatuscode['\"]?|error code|request rejected)\s*:?\s*\(?([45]\d\d)\b")

# The first that fits counts. The status alone comes last
KINDS = [(kind, re.compile("(?i)" + rule)) for kind, rule in (
    ("certificate", r"certificate|cert_|unable_to_verify|\bssl error"),        # a handshake that breaks off says nothing about trust
    ("proxy", r"proxy authentication required|sign in to network or proxy|\b407\b.{0,30}proxy"),
    ("missing", r"codex app is not installed"),
    ("old", r"needs an update|requires a newer version|unknown option|unexpected argument"),
    ("git", r"requires git-bash"),
    ("tools", r"codex still offers tools"),
    ("billed", r"signed in with a key, so"),
    ("extern", r"external api key"),
    ("unfit", r"no endpoints found (?:that support|matching)"),               # the model is there, but not for this
    ("long", r"request too large for|tokens must be reduced"),               # called a rate limit as well, but no waiting helps
    ("rate", r"not your usage limit|rate_limit_exceeded|slow_down|rate.?limit reached|your rate limit\b|retry in [\d.]+ ?s\b"),
    ("credit", r"insufficient[_ ](?:quota|credits)|current quota|quota exceeded|credit[_ ]balance|out of (?:usage )?credits|billing_error|spend[_ ]?(?:limit|cap)|out of usage\b"),
    ("limit", r"you.{1,3}ve (?:hit|reached) your|you have (?:hit|reached) your|out of extra usage|usage.?limit|limit reached"),
    ("region", r"unsupported_country|country, region"),
    ("long", r"context[_ ]?(?:length|window|size)|maximum context|prompt is too long|too many total text bytes|request.too.large|n_keep|input length"),
    ("memory", r"out[- ]of[- ](?:device )?memory|more system memory|malloc failed|failed to allocate|allocation failed|insufficient system resources"),
    ("broken", r"error loading model|(?:failed|unable) to load"),
    ("loading", r"loading model"),
    ("template", r"jinja|chat template"),
    ("model", r"model_?not_?found|issue with the selected model|does not exist or you|not available with the claude|not supported when using codex|\bmodel\b.{0,120}(?:not found|does not exist)"),
    ("out", r"/login|oauth token|authentication_error|invalid api key|failed to authenticate|unauthori[sz]ed|not (?:signed|logged) in|signed out|sign in again|could not be refreshed|token_(?:revoked|expired|invalidated)|invalidated oauth"),
    ("busy", r"overloaded|at capacity|capacity ?(?:is )?unavailable|high demand|server busy|no slots available"),
    ("rate", r"rate_limit_error|rate limit"),
    ("late", r"timed out|timeout|too long to answer"),
    ("gone", r"^\w+ exited|voice service stopped|process has terminated|broken pipe"),
    ("broken", r"internal ?server ?error|\bapi_error\b"),
    ("cut", r"stream disconnected|closed connection|incomplete chunked"))]
MIDWAY = dict(rate_limit_error="rate", overloaded_error="busy", api_error="broken", timeout_error="late")          # in the middle of an answer the number is still that of a good one, and only this says what it was
BY = {401: "out", 402: "credit", 403: "denied", 404: "model", 408: "late", 413: "long", 429: "rate", 503: "busy", 504: "late", 529: "busy"}

MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
WHEN = re.compile(rf"(?i)\b(?:resets|try again) (?:at |on )?((?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]{{0,6}},? )?(?:(?:{MONTHS})[a-z]{{0,6}} \d{{1,2}}(?:st|nd|rd|th)?,? (?:\d{{4}},? )?)?(?:at )?\d{{1,2}}(?::\d\d)? ?(?:am|pm)?)(?![\w:])")


def called(host, port=0):
    """A service by a name that can be said. None of his own addresses is read out to him."""
    if port in (11434, 1234):
        return "Ollama" if port == 11434 else "LM Studio"
    if host in NAMES:
        return NAMES[host]
    return HOME if not host or "." not in host or ":" in host or re.fullmatch(r"[\d.]+", host) or host.endswith((".local", ".lan", ".home", ".internal")) else host.removeprefix("api.")


def at(address):
    """The same for an address as it stands in the setup."""
    u = urlsplit(address or "https://api.openai.com")
    return called(u.hostname or "", u.port)


def chain(e):
    """All that is said about it, also by what lies beneath: a library only says "Connection error."."""
    out, seen = [], set()
    while e is not None and id(e) not in seen and len(seen) < 8:
        seen.add(id(e))
        out.append(f"{type(e).__name__} {e}")
        e = e.__cause__ or e.__context__
    return "\n".join(out)


def network_page(text):
    """A network login page can also say /login. A provider's own login page is not enough."""
    return re.search(r"(?i)<(?:html|!doctype html)\b", text) and re.search(
        r"(?i)\b(?:network authentication required|captive portal|(?:sign|log)[ -]?in to (?:the |your |this )?(?:wi-?fi|network)|(?:wi-?fi|network) (?:sign|log)[ -]?in)\b", text)


def kind(text, status=0, raw=None):
    """Which sort of trouble that is, or "" if nobody knows."""
    text = text[:4000]                          # a server can answer with a whole page
    status = status if status >= 400 else int(next(iter(STATUS.findall(text)), 0))
    if status in (407, 511) or status not in (401, 402, 429) and (network_page(text) or isinstance(raw, str) and network_page(raw[:4000])):
        return "proxy"
    found = next((k for k, rule in KINDS if rule.search(text)), "")
    return found or BY.get(status) or ("broken" if status >= 500 else "")


def when(text):
    """Until when, if it says so. Only a time or a date gets through."""
    m = WHEN.search(text)
    return m[1].strip() if m else ""


def let_in(where):
    """A hotel's page opens in the browser. A company's proxy (407) lets the browser in by itself, so nothing he does there helps: only whoever runs it can, and has to know for which addresses."""
    return f"Your network wants you to sign in first. In a hotel or a cafe, do that in the browser. At work, ask IT to let this PC reach {where} without it."


def of_plan(kind, who, text=""):
    """For what runs on his plan, through Claude Code or Codex. "" if nobody knows better."""
    program, back = PROGRAM[who], when(text)
    part = who == "Claude" and re.search(r"(?i)your (opus|sonnet|haiku|fable)\b", text)
    return dict(
        certificate=f"This PC does not trust the connection to {who}. Check that its date and time are right. If they are, ask whoever runs your network or your virus scanner.",
        proxy=let_in("anthropic.com and claude.ai" if who == "Claude" else "chatgpt.com and openai.com"),
        missing=f"{program} is missing on this PC. Run install.cmd again, then start me.",
        old=f"{program} on this PC is too old. Update it, then start me again.",
        git="Claude Code needs Git for Windows. Install that, then start me again.",
        tools="Codex has tools of its own switched on, and I do not use it like that. Switch them off in Codex, then start me again.",
        billed="Codex is signed in with a key, so this would be billed. Sign in with ChatGPT, then try again.",
        extern="Claude did not accept the key that is kept in Windows. Delete the variable ANTHROPIC_API_KEY to use your plan, then start me again.",
        out=f"{who} is signed out on this PC. Sign in to {program}, then " + ("ask me again." if who == "Claude" else "try again."),
        limit=f"Your {who} plan is used up for now{', for ' + part[1].capitalize() if part else ''}. " + (f"It resets {back}. Ask me again then." if back else "Ask me again later, or choose another brain in the settings."),
        credit=f"Your {who} account has no credit left. Add some, or choose another brain in the settings.",
        region=f"{who} does not work in this country. Choose another brain in the settings.",
        long=f"That was too much at once for {who}. Ask me for a smaller part of it.",
        model=f"Your {who} plan does not have the model I use. Choose another one in the settings.",
        denied=f"{who} does not let this account in. Sign in to {program} with another one, or choose another brain in the settings.",
        rate=f"{who} says that is too much right now. Wait a minute, then ask me again.",
        busy=f"{who} is overloaded right now. Ask me again in a few minutes.",
        broken=f"{who} has a problem of its own right now. Ask me again in a few minutes.",
        late=f"{who} took too long to answer. Ask me once more.",
        gone=f"{program} stopped by itself. Ask me once more, and if it happens again, update it.",
        cut=f"{who} broke off in the middle. Ask me once more.").get(kind, "")


def of_service(kind, who, model="", key="", home=False):
    """For what is asked over HTTP: with a key, or a model of his own."""
    Who = who[:1].upper() + who[1:]
    check = "the server address and chat model" if home else "the model and service"
    unknown = f"{Who} does not take what I send it. Check {check} in Settings under Brain."
    own = dict(
        out="Ollama is signed out on this PC, and this model runs in its cloud. Sign in to Ollama, then ask me again." if who == "Ollama" and not key else f"{Who} did not accept the key. " + (f"Put the right one into {key}, then start me again." if key else "Put its key into a Windows variable, then run install.cmd with -Brain local and -Key with the name of that variable."),
        denied=f"{Who} does not let me in. Look at its own settings, then ask me again.",
        busy=f"{Who} is busy with something else. Ask me again in a minute.",
        broken=f"{Who} could not run {model or 'the model'}. Start it again, then ask me once more.",
        long=f"That was too much at once for {model or 'the model'}. Give it a longer context, 32,000 tokens or more.",
        off=f"{Who} does not answer. Is it running?") if home else dict(
        out=f"{Who} did not accept the key. Put the right one into {key or 'its variable'}, then start me again.",
        denied=f"{Who} does not let this key do that. Look on its website what the key may be used for.",
        busy=f"{Who} is overloaded right now. Ask me again in a few minutes.",
        broken=f"{Who} has a problem of its own right now. Ask me again in a few minutes.",
        long=f"That was too much at once for {model or 'the model'}. Ask me for a smaller part of it.",
        off=f"{Who} cannot be reached. Check the internet, then ask me again.")
    return {**dict(
        certificate=f"This PC does not trust the connection to {who}. Check that its date and time are right" + (", and the certificate of that server." if home else ". If they are, ask whoever runs your network or your virus scanner."),
        proxy=let_in(next((host for host, name in NAMES.items() if name == who), who).removeprefix("api.")),
        credit=f"There is no credit left for this key at {who}. Add some on its website, or choose another brain in the settings.",
        region=f"{Who} does not work in this country. Choose another brain in the settings.",
        memory=f"There is not enough memory for {model or 'the model'}. Close other programs, or choose a smaller model.",
        loading=f"{Who} is still loading {model or 'the model'}. Ask me again in a minute.",
        template=f"{Who} cannot use the chat template of {model or 'the model'}. Choose another model in the settings.",
        model=f"{Who} has no model called {model}. " + ("Check its name against the server's model list in Settings under Brain." if home else "Choose another one in the settings."),
        rate=f"{Who} says that is too much right now. Wait a minute, then ask me again.",
        late=f"{model or Who} took too long to answer. " + ("Use a smaller model, or ask for less at once." if home else "Ask me once more."),
        cut=f"{Who} broke off in the middle. Ask me once more."), **own}.get({"limit": "credit", "extern": "out", "gone": "broken"}.get(kind, kind), unknown)


def note(e, status=0):
    """For the log: what sort of mistake it was. A server's own text may have the key in it, so only names and the number go there."""
    body = getattr(e, "body", None)
    body = body.get("error", body) if isinstance(body, dict) else {}
    names = [str(body.get(k) or "") for k in ("type", "code")] if isinstance(body, dict) else []
    return " ".join([type(e).__name__, *([str(status)] if status else []), *(n for n in names if re.fullmatch(r"[a-z]+(?:_[a-z]+)*|[45]\d\d", n) and len(n) < 50)])


def from_service(e, who, model="", key="", home=False, begun=False):
    """(the sentence, what goes to the log) for what the libraries of Anthropic and OpenAI raise. begun: had the answer begun?"""
    body = getattr(e, "body", None)
    body = body.get("error", body) if isinstance(body, dict) else {}
    code = str(body.get("code") or "") if isinstance(body, dict) else ""
    status = getattr(e, "status_code", 0) or 0
    status = status if status >= 400 else int(code) if re.fullmatch(r"[45]\d\d", code) else 0         # in the middle of an answer the status is 200, and the real one stands in the text
    if status or body:
        # A library may keep the reason only in the body. Keep fields separate:
        # "unavailable_error" and "Loading model" do not mean "error loading model".
        detail = f"{body.get('type') or ''}\n{body.get('message') or ''}" if isinstance(body, dict) else body
        sort = kind(f"{code}\n{detail}\n{e}", status, getattr(e, "body", None)) or ("" if status else "cut")
        sort = MIDWAY.get(body.get("type"), sort) if not status and isinstance(body, dict) else sort
        sort = "credit" if status == 402 else "out" if status == 401 else sort
    else:
        said = chain(e)
        sort = kind(said)
        sort = "cut" if begun and sort != "late" else sort if sort in ("certificate", "proxy") or sort == "late" and "ConnectTimeout" not in said else "off"
    return of_service(sort, who, model, key, home), note(e, status)
