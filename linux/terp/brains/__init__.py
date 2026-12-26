"""Brains: whoever writes the steps and does the thinking. All of them are core.Brain: text in, text out, no tools, no way to act.

The settings, as a dict:

    {"brain":   {"use": "claude" | "chatgpt" | "local" | "api",
                 "model": "",          ChatGPT: choose from the signed-in account. Local: the one that is loaded, or the first. Otherwise see MODELS.
                 "address": "",        local: "http://127.0.0.1:11434/v1" is the default. api: "" is Anthropic, else an OpenAI-style address ending in /v1
                 "key": "ENV_NAME",    the NAME of an environment variable, or of a key in the desktop's keyring: see keys.py. Never the key itself
                 "effort": "low",      optional
                 "thinks": False,      optional, local: may it think before it writes steps?
                 "sees": None,         optional, local: does it take pictures? None: the server is asked
                 "context": 32768},    optional, local: how many tokens the server gives it
     "thinker": {...}}                 the same. Empty or left out: the same source as the brain, with its stronger model

    pick(settings, role, web=False, rules=None)    a brain, right away. Nothing is started and nobody is asked before warm() or the first question
    discover()                                     the model servers that run on this PC
    models(address, key="")                        (the address that worked, what is there), for "Find models". Raises Down
    status()                                       what is installed and signed in
    sign_in(who)                                   "claude" or "chatgpt": opens the program's own sign-in in the browser and waits for it
    leaves(settings)                               who gets to see what a brain is asked, in plain words
    keys.key_get, key_set, key_drop, key_where     keys in the keyring

Every brain also has `short` (it writes its steps in short lines, not as JSON) and `used` (tokens of the last answer: read, cached, wrote).
warm() can take seconds with a model on this PC, so it belongs in a thread. It raises Down when the brain cannot be used, with the reason.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor

from .. import core
from . import claude, codex, keys, program, web as net
from .claude import ClaudeBrain
from .codex import CodexBrain
from .keys import key_drop, key_get, key_set, key_where
from .program import Refused
from .web import AnthropicBrain, OpenBrain, models

MODELS = dict(claude=("claude-sonnet-5-6", "claude-opus-5-6"), chatgpt=(codex.BEST["planner"], codex.BEST["thinker"]), anthropic=("claude-sonnet-5-6", "claude-opus-5-6"))        # who plans, who thinks
OLLAMA = "http://127.0.0.1:11434/v1"
ROLES = ("planner", "thinker")
__all__ = ["AnthropicBrain", "ClaudeBrain", "CodexBrain", "OpenBrain", "Refused", "discover", "key_drop", "key_get", "key_set", "key_where", "models", "pick", "status"]


def mind(settings: dict | None, role: str = "planner") -> dict:
    """The settings of one brain, with everything filled in."""
    settings = settings or {}
    brain, own = ({k: v for k, v in (settings.get(r) or {}).items() if v not in (None, "")} for r in ("brain", "thinker"))
    m = dict(brain)
    if role == "thinker":
        same = own.get("use", brain.get("use", "claude")) == brain.get("use", "claude") and own.get("address", brain.get("address")) == brain.get("address")
        if same:                                                # its own model where one is known, else the brain's
            m = {k: v for k, v in brain.items() if k not in ("effort", "thinks") and not (k == "model" and _maker(brain) in MODELS)} | own
        else:
            m = own
    use = m.setdefault("use", "claude")
    if use not in ("claude", "chatgpt", "local", "api"):
        raise core.Down("The settings name a brain that does not exist. Choose one under Settings, Brain.")
    if use == "local":
        m.setdefault("address", OLLAMA)
        m.setdefault("thinks", role == "thinker")
    if use == "api":
        if not m.get("address") and m.get("key") == "OPENAI_API_KEY":
            m["address"] = "https://api.openai.com/v1"
        m.setdefault("key", "ANTHROPIC_API_KEY" if _maker(m) == "anthropic" else "OPENROUTER_API_KEY" if net.host_of(m["address"]).endswith("openrouter.ai") else "OPENAI_API_KEY")
    if use == "chatgpt":
        m.setdefault("model", "")  # Best available is resolved after Codex verifies the account.
    elif known := MODELS.get(_maker(m)):
        m.setdefault("model", known[role == "thinker"])
    return m


def _maker(m: dict) -> str:
    use = m.get("use", "claude")
    if use != "api":
        return use
    host = net.host_of(m.get("address") or net.ANTHROPIC)
    return "anthropic" if host == "api.anthropic.com" else "openai"


def _rules(role: str, kind: str) -> str:
    from .. import prompts
    return prompts.THINKER if role == "thinker" else prompts.SMALL if kind == "local" else prompts.PLANNER if kind == "openai" else prompts.PLANNER_BRIEF


def pick(settings: dict | None, role: str = "planner", web: bool = False, rules: str | None = None) -> core.Brain:
    """A brain for this role. web: it may search the web, if this kind can: see searches(). rules: what it is told, or None for prompts.py. Raises Down if the settings make no sense."""
    if role not in ROLES:
        raise ValueError(role)
    m = mind(settings, role)
    kind = _maker(m)
    rules = _rules(role, kind) if rules is None else rules
    effort = str(m.get("effort") or "")
    if kind == "claude":
        return ClaudeBrain(m["model"], rules, effort, web)
    if kind == "chatgpt":
        return CodexBrain(m["model"], rules, effort, web, role)
    name = m.get("key") or ""
    if name:
        keys.named(name)
    key = (lambda: key_get(name)) if name else ""
    if kind == "anthropic":
        return AnthropicBrain(m["model"], rules, key, effort, web, m.get("address") or net.ANTHROPIC)
    if kind == "openai" and not m.get("model"):
        raise core.Down("Say which model to use under Settings, Brain.")
    return OpenBrain(m["address"], m.get("model") or "", rules, key, effort, bool(m.get("thinks")), m.get("sees"), int(m.get("context") or 0), kind == "local")


def searches(settings: dict | None, role: str = "planner") -> bool:
    """Can this kind look things up on the web by itself?"""
    return _maker(mind(settings, role)) in MODELS


def leaves(settings: dict | None, role: str = "planner") -> str:
    """Who gets to see what this brain is asked. "" if it stays on this PC."""
    m = mind(settings, role)
    kind, host = _maker(m), net.host_of(m.get("address") or "")
    if kind in ("claude", "anthropic"):
        return "Anthropic"
    if kind == "chatgpt" or host == "api.openai.com":
        return "OpenAI"
    if net.away(m.get("model") or ""):
        return "Ollama's cloud"
    if net.is_here(m["address"]):
        return ""
    if net.is_home(m["address"]):
        return f"another computer of yours, {host}"
    return "OpenRouter, and through it whoever runs the model" if host.endswith("openrouter.ai") else host


def discover(seconds: float = 1.0) -> list[dict]:
    """The model servers that answer on this PC: [{"name": "Ollama", "address": "http://127.0.0.1:11434/v1", "models": [{"id", "sees", "loaded", "context"}]}]."""
    def look(port: int) -> dict | None:
        try:
            at, found = models(f"http://127.0.0.1:{port}/v1", "", seconds)
        except core.Down as e:
            return dict(name=net.PROGRAMS[port], address=f"http://127.0.0.1:{port}/v1", models=[], key=True) if "wants a key" in str(e) else None
        return dict(name=net.PROGRAMS[port], address=at, models=found)
    with ThreadPoolExecutor(len(net.PROGRAMS)) as pool:
        return [x for x in pool.map(look, net.PROGRAMS) if x]


# ---- the sign-ins that are borrowed. No password, code or key passes through here ----

_WHO = dict(claude=("claude", ["auth", "status"], ["auth", "login"], claude.env), chatgpt=("codex", ["login", "status"], ["login"], codex.env))


def state(who: str) -> str:
    """in, out, key (signed in with a key, so each use is billed), missing, or unknown when the program itself does not say."""
    exe = program.find(_WHO[who][0])
    if not exe:
        return "missing"
    return login_state(who, login_status(who, exe))


def login_status(who: str, exe: str) -> tuple[int, str] | None:
    """Check the selected installation with its own Node and the same environment as a request."""
    _, check, _, env = _WHO[who]
    return program.once([exe, *check], env(exe), 15)


def login_state(who: str, got: tuple[int, str] | None) -> str:
    if got is None:
        return "unknown"
    code, said = got
    if who == "claude":
        try:
            o = json.loads(said[said.index("{"):said.rindex("}") + 1])
        except ValueError:
            return "unknown"
        if o.get("loggedIn") is False:
            return "out"
        if code != 0 or o.get("loggedIn") is not True:
            return "unknown"
        method = str(o.get("authMethod") or "").casefold()
        if re.search(r"api.?key|console", method):
            return "key"
        return "in" if method in ("claude.ai", "claude_ai") else "unknown"
    if re.search(r"\b(?:not logged in|not signed in|logged out|signed out)\b", said, re.I):
        return "out"
    if code:
        return "unknown"
    if re.search(r"\b(?:logged|signed) in (?:with|using) (?:an? )?api.?key\b", said, re.I):
        return "key"
    return "in" if re.search(r"(?im)^\s*(?:logged|signed) in (?:with|using) chatgpt\b", said) else "unknown"


def sign_in(who: str, seconds: float = 300) -> bool:
    """The program's own sign-in, which opens the browser. Waits until it is done there. Is somebody signed in now?"""
    name, _, start, env = _WHO[who]
    exe = program.find(name)
    if not exe:
        raise core.Down(claude.MISSING if who == "claude" else codex.MISSING)
    program.once([exe, *start], env(exe), seconds)
    return state(who) == "in"


_SAY = {
    "claude": dict(missing=claude.MISSING, out="Claude Code is installed, but signed out.", key="Claude Code is signed in with a key or a Console account, so each use is billed.", unknown="Claude Code did not say whether it is signed in."),
    "chatgpt": dict(missing=codex.MISSING, out="Codex is installed, but signed out.", key="Codex is signed in with a key, so each use would be billed. Sign in with ChatGPT.", unknown="Codex did not say whether it is signed in."),
}


def status(settings: dict | None = None) -> dict:
    """For the doctor and the settings, in about a second:
    {"claude": {"installed", "path", "state", "ok", "say"}, "chatgpt": {...}, "local": discover(), "keyring": bool, "key": {"name", "where"} of the chosen brain, or None}"""
    def one(who: str) -> dict:
        s = state(who)
        return dict(installed=s != "missing", path=program.find(_WHO[who][0]) or "", state=s, ok=s == "in", say=_SAY[who].get(s, "Signed in."))
    with ThreadPoolExecutor(3) as pool:
        c, g, l = pool.submit(one, "claude"), pool.submit(one, "chatgpt"), pool.submit(discover)
        out = dict(claude=c.result(), chatgpt=g.result(), local=l.result(), keyring=bool(program.find("secret-tool")), key=None)
    try:
        name = mind(settings).get("key") if settings else ""
        out["key"] = dict(name=keys.named(name), where=key_where(name)) if name else None
    except core.Down:
        pass
    return out
