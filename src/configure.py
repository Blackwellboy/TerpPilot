"""Chooses what TerpPilot runs on, and writes data/setup.toml. install.cmd starts it; it also works by itself.

    python src/configure.py                                   asks
    python src/configure.py --brain local --voice local       finds the model server on this PC by itself
    python src/configure.py --brain local --address http://my-server:8080/v1 --model NAME
    python src/configure.py --brain local --key LLAMA_API_KEY the same for a server of his own that wants a key
    python src/configure.py --brain api --address https://openrouter.ai/api/v1 --key OPENROUTER_API_KEY --model NAME
    python src/configure.py --servers                         which model servers answer, and what they have
    python src/configure.py --speaker kokoro                  a more natural voice on this PC, or piper. Says what it downloads, and asks first
    python src/configure.py --ears gpu --languages            the speech models, and the one that understands more than English (cpu without an NVIDIA card)

When it asks, what this PC has already comes first: a sign-in, a model server, a key. --yes without --brain never looks: that is always Claude, and the live voice, so
that the same command gives the same setup on every PC.

--key takes the NAME of an environment variable, never the key. What you do not name stays as it was. An older setup.toml is kept as setup.before.toml.
"""
import argparse
import http.client
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import parts
import pc

SERVERS = (("Ollama", 11434), ("LM Studio", 1234), ("llama.cpp", 8080), ("vLLM", 8000), ("KoboldCpp", 5001), ("Jan", 1337))          # Basalt has 8080 by itself, too: see brand()
VARIABLES = {"llama.cpp": "LLAMA_API_KEY", "vLLM": "VLLM_API_KEY", "Basalt": "BASALT_API_KEY", "LM Studio": "LM_API_TOKEN"}         # what to call the variable with the key of a server of his own. The first two read theirs from it themselves
KEYED = {}                      # which variable has the key of which server of his own: only its name, by (scheme, host and port)
ROOM = 32768                    # tokens. The rules alone are about 12,000
BEST = ((23, "qwen3.8:27b-q4_K_M", 18, "the best one measured so far"),          # from so many GB on the card: which one, how many GB to download, what it is like. docs/LOCAL.md says the same
        (12, "gemma4:12b-it-qat", 7.2, "it gets most things right, and you wait for it"))
ALSO_GOOD = (30, "muse-glimmer-1.5:30b", 19, "as good as the best one so far, and the steadiest of those that ran on 32 GB")         # the third one that was measured. Offered beside the others where it fits
SMALL = "holds a small model, but none of those is reliable enough yet"         # from 8 GB on. docs/LOCAL.md says the same
OWN = "terppilot-"              # what the copies that this program makes in Ollama are called
SERVICES = dict(OPENROUTER="https://openrouter.ai/api/v1", GROQ="https://api.groq.com/openai/v1", MISTRAL="https://api.mistral.ai/v1",
                DEEPSEEK="https://api.deepseek.com/v1", GEMINI="https://generativelanguage.googleapis.com/v1beta/openai", AIMLAPI="https://api.aimlapi.com/v1",
                XAI="https://api.grok.com/v1", TRUSTEDROUTER="https://api.trustedrouter.com/v1")      # by the name of the key
WEIGHT = {"distil-large-v3": "1.5 GB", "small.en": "480 MB", "base.en": "145 MB", "tiny.en": "75 MB",
          "large-v3-turbo": "1.6 GB", "small": "480 MB", "tiny": "75 MB"}
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))           # a company's proxy cannot reach this PC itself, nor a server at home
ODD = OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError, http.client.HTTPException          # what asking a server can end in: nobody there, or something else that lives at this address, or it is no address


def door(address):
    """Which server that is, whatever stands behind it."""
    u = urlsplit(address)
    return u.scheme, u.netloc.lower()


def secret(name):
    """What is in this variable, if it can be a key at all: a line break in it would end up in an error message."""
    value = parts.key(name) if name else ""
    return value if re.fullmatch("[!-~]+", value) else ""


def keyed(address, name=""):
    """From now on get() shows this server the key in that variable, or none. Never one that is neither here nor in his own network: there a key costs money, and is for -Brain api."""
    if name and parts.near(address):
        parts.key(name, fresh=True)            # he may have corrected it in Windows after this window was opened
        KEYED[door(address)] = name
    else:
        KEYED.pop(door(address), None)


def get(url, send=None, wait=2):
    ask = urllib.request.Request(url, json.dumps(send).encode() if send is not None else None, {"Content-Type": "application/json"})
    if value := secret(KEYED and KEYED.get(door(url))):
        ask.add_unredirected_header("Authorization", "Bearer " + value)         # a redirect to somewhere else does not take it along
    try:
        with DIRECT.open(ask, timeout=wait) as r:       # only a model server of his own is asked here, and later on its brain goes past every proxy as well
            return json.loads(r.read(1 << 24) or b"{}")
    except http.client.HTTPException as e:      # another program has that port and does not speak HTTP, or only HTTPS. For whoever asks that is the same as nobody there, and it is no OSError by itself
        raise OSError(f"no web server answers there: {e!r}"[:120]) from e


def base(address):
    """What people type, as the address of an OpenAI-style service."""
    address = parts.full(address)
    try:
        urlsplit(address)
    except ValueError:                          # half a pair of [ ]
        address = re.sub(r"[][]", "", address)
    return address.rstrip("/") if urlsplit(address).path.strip("/") else address.rstrip("/") + "/v1"


def model_problem(status, port=None, home=False):
    """Only the HTTP status is safe to show. Even the reason can contain a key. home: is it a server of his own?"""
    if status == 401 and home:
        fix = "It wants a key: put it into a Windows variable, then run install.cmd with -Brain local, -Address for this server and -Key with the name of that variable."
    elif status == 401:
        fix = "It requires authentication. For an API key, run install.cmd with -Brain api, -Address for this server and -Key for the Windows variable name."
    elif status == 403:
        fix = "Check that this PC has permission to list models there."
    elif status in (404, 405, 410):
        fix = "Check the base address, usually ending in /v1. Leave off /models and /chat/completions."
    elif status == 429:
        fix = "Too many requests. Wait a minute, then try again."
    elif 500 <= status < 600:
        fix = "Check the server's status, then try again in a few minutes."
    else:
        fix = "Check the address and that the server supports OpenAI's list of models."
    where = f" on port {port}" if port else ""
    return f"The server{where} answered but could not list its models (HTTP {status}). {fix}"


def private_address(address):
    """A key or login pasted into the model server box must not be tried or repeated."""
    return bool(re.search(r"[?#]|^(?:\w+://)?[^/]*@", address) or
                any(parts.SHAPE.match(s) or len(s) >= 20 and s.startswith(("sk-", "sk_")) for s in re.split(r"[/=&:]", address)))


def models(address, wait=2, *, explicit=False):
    """The chat models a server has, or None if nothing answers."""
    try:
        got = get(address + "/models", wait=wait)
        return [m["id"] for m in got.get("data") or [] if not re.search(r"(?i)embed|rerank|whisper|^koboldcpp/inactive$", m["id"])]
    except urllib.error.HTTPError:
        if explicit:
            raise
        return None
    except ODD:
        return None


class Locked(list):
    """The models of a server that wants a key, as far as it names them without one."""


def wants_key(address, lists=True):
    """Does this server want a key, or another one? lists: it did show its models. Older ones of llama.cpp show them to everybody and turn questions away all the same. Its settings are behind the same lock, and nothing has to be asked of the model."""
    try:
        get(address.removesuffix("/v1") + "/props" if lists else address + "/models")
    except urllib.error.HTTPError as e:
        return e.code == 401
    except ODD:
        pass
    return False


def brand(address, usual=""):
    """What to call the server at this address. Basalt says who it is, also without the key, and has the port of llama.cpp."""
    usual = usual or next((name for name, port in SERVERS if urlsplit(address).port == port), "Your model server")
    if usual in ("Ollama", "LM Studio"):
        return usual
    try:
        return "Basalt" if get(address.removesuffix("/v1") + "/health", wait=.7).get("service") == "basalt" else usual
    except ODD:
        return usual


def found_on(name, port):
    """(what is at this port of this PC, its address, its models: Locked if it wants a key), or nothing."""
    at = f"http://127.0.0.1:{port}/v1"
    try:
        have = models(at, explicit=True)
    except urllib.error.HTTPError as e:
        have = Locked() if e.code == 401 else None
    if have is None:
        return None
    if have and name not in ("Ollama", "LM Studio") and wants_key(at):
        have = Locked(have)
    return brand(at, name), at, have


def servers():
    """All asked at once: Windows takes two seconds to say that nobody is at a port. One that never finishes its answer is left."""
    found, until = {}, time.monotonic() + 6
    threads = [threading.Thread(target=lambda name, port: found.update({port: found_on(name, port)}), args=server, daemon=True) for server in SERVERS]
    [t.start() for t in threads]
    [t.join(max(0, until - time.monotonic())) for t in threads]
    return [one for _, port in SERVERS if (one := found.get(port))]


def ollama(address):
    """Is this Ollama? Then its own address, without /v1."""
    root = address.removesuffix("/v1")
    try:
        return root if "version" in get(root + "/api/version") else None
    except ODD:
        return None


def roomy(root, model):
    """Ollama gives a model 4,000 tokens on most cards, and silently cuts off the rest. So the model gets a second name with enough room.
    It shares the files of the first one, and takes no more space."""
    if model.startswith(OWN):
        return model
    name = OWN + re.sub(r"[^a-z0-9._-]+", "-", model.lower().removesuffix(":latest")).strip("-")
    get(root + "/api/create", dict(model=name, **{"from": model}, parameters=dict(num_ctx=ROOM), stream=False), wait=120)
    return name


def capabilities(reply):
    """A missing or malformed list is not evidence of a text-only model."""
    caps = reply.get("capabilities")
    return caps if isinstance(caps, list) and all(isinstance(c, str) for c in caps) else None


def can(root, model, report_missing=False):
    """What Ollama says about it: vision, thinking, ..."""
    try:
        caps = capabilities(get(root + "/api/show", dict(model=model)))
    except ODD:
        caps = None
    return caps if caps is not None or report_missing else []


def sizes(root):
    """How big Ollama's models are, in GB."""
    try:
        return {m["name"]: m["size"] / 1e9 for m in get(root + "/api/tags")["models"]}
    except ODD:
        return {}


def loaded(address, model):
    """LM Studio lists every model he has, and loads one with the first question, with the room that is set for it there: often far too little. How many tokens this one has now,
    0 if it is not loaded, None if this is not LM Studio, or an older one that does not say."""
    try:
        for m in get(address.removesuffix("/v1") + "/api/v1/models")["models"]:
            its = {i["id"]: int(i["config"]["context_length"]) for i in m["loaded_instances"]}
            if model in its or model == m["key"]:
                return its.get(model) or max(its.values(), default=0)
    except ODD:
        pass
    return None


def room_in(address, model):
    """How many tokens this server gives the model, as llama.cpp, Basalt and vLLM say it. None if it does not say. loaded() is the same for LM Studio."""
    asks = (lambda: get(address.removesuffix("/v1") + "/props")["default_generation_settings"]["n_ctx"],
            lambda: next(m.get("max_model_len") or m.get("context_length") for m in get(address + "/models")["data"] if m["id"] == model))
    for ask in asks:
        try:
            if type(has := ask()) is int and has > 0:
                return has
        except (*ODD, StopIteration):
            pass
    return None


def roomier(name):
    """How to give a model enough room in this server, for the end of a sentence."""
    return {"llama.cpp": f"start llama-server again with --ctx-size {ROOM} --parallel 1", "Basalt": f'set "max-context" to {ROOM} in basalt_config.json and start it again',
            "vLLM": f"start it again with --max-model-len {ROOM}", "KoboldCpp": f"start it again with --contextsize {ROOM}"}.get(name, f"set its context length to {ROOM} and start it again")


def presets(gb):
    """The models that were measured and fit on a card with so much memory, the one to begin with first."""
    return [b for b in (*BEST, ALSO_GOOD) if gb and gb >= b[0]]


def cards():
    """Memory of each NVIDIA card in GB."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=0x08000000)
        return [round(int(mb) / 1024) for mb in r.stdout.split() if mb.isdigit()]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def card():
    """Memory of the biggest NVIDIA card in GB, or 0. others() knows the cards of other makers."""
    return max(cards(), default=0)


def others():
    """AMD's and Intel's graphics as Windows lists them: (name, GB, or None where it does not say). It keeps a card that was taken out, too."""
    import winreg
    out = []
    for i in range(12):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{i:04}") as key:
                name = str(winreg.QueryValueEx(key, "DriverDesc")[0])
                try:
                    size = winreg.QueryValueEx(key, "HardwareInformation.qwMemorySize")[0]
                    gb = round((int.from_bytes(size, "little") if isinstance(size, bytes) else int(size)) / 2 ** 30)
                except (OSError, TypeError, ValueError):
                    gb = None
        except OSError:
            continue
        if re.search(r"(?i)\b(amd|radeon|intel|arc)\b", name) and (name, gb) not in out:
            out.append((name, gb))
    return sorted(out, key=lambda c: -(c[1] or 0))


def largest():
    """Memory of the card that a model at home would use, in GB. NVIDIA's comes first, because the servers use that one. Graphics inside the processor have next to nothing of their own, and do not count."""
    has = card() or max((gb or 0 for _, gb in others()), default=0)
    return has if has > 2 else 0


def quick(address, model):
    """How much this model should think before it plans, if less than usual is better: "none", "low" or "". See parts.less."""
    return parts.less(model, lambda body: get(address + "/chat/completions", body, wait=180))


def choose(question, choices, yes, at=0):
    """One of [(value, what to show)]."""
    if yes or len(choices) == 1:
        return choices[at][0]
    print(f"\n    {question}")
    for i, (_, text) in enumerate(choices, 1):
        print(f"      {i}  {text}")
    while True:
        said = typed(f"    Number [{at + 1}]: ").rstrip(".)") or str(at + 1)
        if said.isdecimal() and 0 < int(said) <= len(choices):
            return choices[int(said) - 1][0]
        if (named := [v for v, _ in choices if isinstance(v, str) and v.lower() == said.lower()]):              # he types claude, or the name of the model
            return named[0]
        print(f"    A number from 1 to {len(choices)}, please. Enter alone takes the one in brackets")


def look(brain=True, wait=6, *, welcome=False):
    """What is on this PC already, everything asked at once, and what has not answered in time is left. Only the names of keys, never what is in them.
    Nothing in here may stop the setup: what could not be found out is not in the answer, and the question is asked without it."""
    found, answers = {}, {}

    def plan(who):
        import accounts                         # not at the top: it needs Windows, and starts Claude Code or Codex
        found[who] = "unknown" if accounts.program(who) else "missing"
        if found[who] == "unknown":
            how = accounts.state(who, plan=True) if welcome and who == "claude" else accounts.state(who)
            alone = dict(brain=dict(use="claude"), thinker=dict(use="claude"), voice=dict(use="none"), addons={})
            found[who] = "key" if who == "claude" and how in ("in", "unknown") and accounts.billed(alone) else how

    def server(name, port):                     # not one after the other: Windows takes two seconds to say that nobody is there
        answers[port] = found_on(name, port)

    def quietly(do, *about):
        try:
            do(*about)
        except Exception:
            pass

    def graphics():
        found.update(card=card())
        if not found["card"] and (more := others()):
            found["other"] = more[0]
    # The picker must be able to tell a removed Windows key from a key
    # inherited by this process. Do not copy keys into its environment.
    present = parts.has if welcome else parts.key
    keys = [k for n in ("ANTHROPIC", "OPENAI", *SERVICES) for k in (f"{n}_API_KEY", *ALSO.get(n, [])) if present(k)] if brain else []
    jobs = [(plan, "chatgpt")] + ([(plan, "claude"), (graphics,), *((server, name, port) for name, port in SERVERS)] if brain else [])
    threads, until = [threading.Thread(target=quietly, args=job, daemon=True) for job in jobs], time.monotonic() + wait
    [t.start() for t in threads]
    [t.join(max(0, until - time.monotonic())) for t in threads]
    return dict(found, keys=keys, servers=[(one[0], one[2]) for _, port in SERVERS if (one := answers.get(port))])


SIGNED = {"in": "Signed in on this PC", "out": "{} is here, and you sign in once", "unknown": "{} is here, but did not say whether you are signed in", "missing": "{} is not here yet: setup offers to install it, and you sign in once"}


def ordered(ranked, now):
    """The likeliest first, so that Enter is right for most people. What he has already comes before all others. ranked: [(how far down, value, what to show)]."""
    return [(value, text + (". This is what you have now" if value == now else "")) for _, value, text in sorted(ranked, key=lambda r: (r[1] != now, r[0]))]


def thinking(found, now=""):
    """The choices for the brain, from what look() found. What works at once comes first, then what needs a sign-in, then what costs per use, then what has to be installed."""
    claude, codex, keys, gb = found.get("claude"), found.get("chatgpt"), found.get("keys", []), found.get("card", 0)
    here = {name: len([m for m in have if not m.startswith(OWN) and not parts.cloud(dict(use="local", model=m))]) for name, have in found.get("servers", [])}
    locked = [name for name, have in found.get("servers", []) if isinstance(have, Locked)]
    full = [f"{name} is running and wants its key" if name in locked else f"{name} is running with {n} model{'s' * (n != 1)}" for name, n in here.items() if n or name in locked]
    runs = ", ".join(full) or (f"{next(iter(here))} is running, but has no model on this PC yet" if here else "No model server is running yet")
    name, size = found.get("other") or ("", 0)              # AMD's or Intel's
    fits = (f"Your {gb} GB card is enough for a good one" if gb >= 23 else f"With your {gb} GB card it works, but slowly" if gb >= BEST[-1][0] else f"Your {gb} GB card {SMALL if gb >= 8 else 'is too small for a good one'}" if gb else "Needs a good graphics card" + (
            "" if "card" not in found else ", and none was found" if not name else f". Yours is {name}{f', {size} GB' if size else ''}, " + (
            "and how quick TerpPilot is on it, nobody has measured" if size is None or size >= BEST[-1][0] else f"and that {SMALL}" if size >= 8 else "and that is too small")))
    how = {"in": 0, "unknown": 2, "out": 3, "key": 4, "missing": 6}
    return ordered([
        (how.get(claude, 6), "claude", "Your Claude plan. Best tested, fastest" + (". But Windows has a key in ANTHROPIC_API_KEY, and Claude Code bills that one, not your plan" if claude == "key" else f". {SIGNED[claude].format('Claude Code')}" if claude in SIGNED else "")),
        (how.get(codex, 6) + .5, "chatgpt", "Your ChatGPT plan" + (". Codex uses an API key now, so you sign in once" if codex == "key" else f". {SIGNED[codex].format('Codex')}" if codex in SIGNED else "")),
        (1 if full and gb >= 12 else 7, "local", f"A model on your own PC or network. {runs}. {fits}"),            # 12 GB: below that nobody has measured one that is good enough, see docs/LOCAL.md
        (5 if keys else 8, "api", (f"An API key, and every request costs. {' and '.join(keys[:2])}{f' and {len(keys) - 2} more' if len(keys) > 2 else ''} {'is' if len(keys) == 1 else 'are'} set on this PC" if keys else
                                   "An API key, and every request costs: Anthropic, OpenAI, OpenRouter and others. None of the usual ones is set on this PC"))], now)


def talking(found, brain, now=""):
    """The choices for the voice. The live one runs on a ChatGPT plan, so without Codex on this PC it comes first only for somebody who has just chosen that plan."""
    codex = found.get("chatgpt")
    needs = f". {SIGNED[codex].format('Codex')}" if codex in SIGNED and (codex == "in" or brain != "chatgpt") else ". Codex uses an API key now, so you sign in once" if codex == "key" and brain != "chatgpt" else ""
    alone = brain == "local" or brain != "chatgpt" and codex in ("missing", "key")
    return ordered([(1, "chatgpt", "Live voice, on your ChatGPT plan. Sounds best" + needs), (0 if alone else 2, "local", "On this PC only: Whisper hears you, Windows' own voice answers. Nothing to sign in to"), (3, "none", "Typing only")], now)


def stop(text):
    print(f"\n    {text}")
    raise SystemExit(1)


# install.ps1 takes the same words for a yes: the setup asks in both, and one person answers
YES, NO = (rf"(?i)\s*(?:{words})\s*[.!]?\s*" for words in ("y|yes|yeah|yep|ok|okay|sure|j|ja|o|oui|s|si|s\u00ed|sim|da|tak", "n|no|nope|nein|non|n\u00e3o|nao|nee|nej|nie"))


def agreed(question, at="n"):
    """Where Enter is a no, everything that is not a yes is one, too. Where it is a yes, a typing mistake must not turn into a no: it asks again."""
    while True:
        said = typed(f"    {question} y or n [{at}]: ") or at
        if re.fullmatch(YES, said):
            return True
        if at == "n" or re.fullmatch(NO, said):
            return False
        print("    Please type y for yes or n for no")


def program(name):
    """Where Ollama or LM Studio is on this PC, or nothing. The PATH of this window does not know yet what was installed a minute ago."""
    exe, usual = {"Ollama": ("ollama", Path(os.environ.get("LOCALAPPDATA") or "none", "Programs/Ollama/ollama.exe")), "LM Studio": ("lms", Path.home() / ".lmstudio/bin/lms.exe")}[name]
    return shutil.which(exe) or (str(usual) if usual.is_file() else "")


def started(exe, wait=30):
    """Starts Ollama the way its own command line does: any command brings up its app when nothing answers. Nothing of ours may hang on to what it writes, because the app keeps that open."""
    try:
        subprocess.run([exe, "list"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=wait, creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        pass
    end, address = time.monotonic() + wait, f"http://127.0.0.1:{dict(SERVERS)['Ollama']}/v1"
    while not (there := models(address) is not None) and time.monotonic() < end:
        time.sleep(.5)
    return there


def pull(root, model):
    """Has Ollama download a model, which goes on by itself where it broke off. What went wrong, or nothing."""
    ask = urllib.request.Request(root + "/api/pull", json.dumps(dict(model=model)).encode(), {"Content-Type": "application/json"})
    here, shown, live = {}, "", sys.stdout.isatty()
    try:
        with DIRECT.open(ask, timeout=900) as r:                # it says nothing for minutes while it checks many gigabytes
            for line in r:
                got = json.loads(line) if line.strip() else {}
                if got.get("error"):
                    return str(got["error"])[:300]
                if got.get("status") == "success":
                    print("\n    It is here")
                    return ""
                if got.get("total"):
                    here[got.get("digest")] = got.get("completed", 0), got["total"]
                done, whole = (sum(x) / 1e9 for x in zip(*here.values())) if here else (0, 0)
                now = "checking what came" if "verifying" in got.get("status", "") else f"{done:.1f} of {whole:.1f} GB" if live else f"{done / whole * 10 // 1 * 10:.0f} percent" if whole else ""
                if now and now != shown:
                    print(f"\r    {model}: {now:<20}" if live else f"    {model}: {now}", end="" if live else "\n", flush=True)
                    shown = now
        return "It broke off"
    except urllib.error.HTTPError as e:
        try:
            return str(json.loads(e.read())["error"])[:300]
        except (OSError, ValueError, KeyError, TypeError):
            return str(e)
    except (OSError, ValueError, AttributeError, http.client.HTTPException) as e:
        return str(e)[:300] or type(e).__name__
    except KeyboardInterrupt:
        print("\n    What came so far stays. The next time it goes on from there")
        raise


def fitting():
    """Which of BEST is for this PC, or None, and what is known about its card."""
    own = cards()
    name, gb = ("", max(own)) if own else next(iter(others()), ("", 0))
    if own:
        text = f"Your NVIDIA card has {gb} GB."
    elif gb:
        text = f"Windows lists this card: {name}, {gb} GB. Ollama can use many of AMD's and Intel's cards, but how quick TerpPilot is on yours, nobody has measured. While it answers, ollama ps should say 100% GPU."
    elif name:
        text = f"Windows lists this card: {name}, " + ("but not how much memory it has." if gb is None else "with next to no memory of its own.")
    else:
        text = "No graphics card was found."
    best = next((b for b in BEST if gb and gb >= b[0]), None)
    if not best:
        text += f" docs/LOCAL.md recommends a model from {BEST[-1][0]} GB on, and none for less." + (" A small one would fit, but those that were measured too often change things you did not ask for." if (gb or 0) >= 8 else "") + (" A Claude or ChatGPT plan needs no card: run install.cmd again for that." if gb is not None else "")
    return best, text


def step(seen, a):
    """No server on this PC has a model yet. What is the one thing to do? If this program can do it, it asks, does it and returns nothing. With --yes it never does: nobody reads how much that is."""
    empty = {name: address for name, address, _ in seen}
    best, about = fitting()
    if "Ollama" in empty:
        if a.model:
            return f"Ollama runs, but it has no model yet. Get yours in a second window: ollama pull {a.model}"
        if not best:
            return f"Ollama runs, but it has no model yet. {about} To get one: ollama pull MODEL, in a second window."
        _, model, size, like = best
        if a.yes:
            return f"Ollama runs, but it has no model yet. {about} docs/LOCAL.md recommends {model}, {size} GB: {like}. To get it: ollama pull {model}"
        fit = presets(max(cards(), default=0) or next(iter(others()), ("", 0))[1])
        if len(fit) > 1:
            print(f"\n    Ollama runs, but it has no model yet. {about}\n    Ollama would download the one you choose from ollama.com. That takes a while, and the setup can have more questions after it: look in again when it is done")
            model = choose("Which model? These were measured with TerpPilot, and they fit your card.", [(name, f"{name}, {gb} GB to download: {how}") for _, name, gb, how in fit] + [("", "None of them now")], False, len(fit))         # many gigabytes never come with Enter alone
        else:
            print(f"\n    Ollama runs, but it has no model yet. {about}\n    docs/LOCAL.md recommends {model}: {like}. Ollama would download {size} GB from ollama.com.\n    That takes a while, and the setup can have more questions after it: look in again when it is done")
            model = model if agreed("Download it now?") else ""
        if model:
            wrong = pull(empty["Ollama"].removesuffix("/v1"), model)
            return wrong and f"That did not work. Ollama says: {wrong}\n    What came so far stays. Press Enter and choose it again, and it goes on from there."
        return "Nothing was downloaded. To get another one: ollama pull MODEL, in a second window. docs/LOCAL.md says what fits."
    if "LM Studio" in empty:
        return f"LM Studio runs, but no model is loaded. Get one in its window, if you have none, then load it in a second PowerShell window: lms load MODEL --context-length {ROOM} --gpu max"
    if empty:
        name, address = next(iter(empty.items()))
        return f"{name} answers at {address}, but it has no model: start it again with one, as docs/LOCAL.md shows."
    if exe := program("Ollama"):
        if a.yes:
            return "Ollama is installed, but it is not running. Start it from the Start menu."
        print("\n    Ollama is installed, but it is not running")
        if not agreed("Start it now?", "y"):
            return "Start Ollama from the Start menu, or another model server: docs/LOCAL.md shows how."
        print("    Starting it. That can take half a minute", flush=True)
        return "" if started(exe) else "Ollama does not answer yet. Open it from the Start menu, and wait until its icon stands beside the clock."
    if program("LM Studio"):
        return f"LM Studio is installed, but its server is off. In a second PowerShell window: lms load MODEL --context-length {ROOM} --gpu max, and then lms server start --port 1234"
    return ("No program for models runs on this PC: start yours, or get Ollama with winget install Ollama.Ollama in a second PowerShell window, or from https://ollama.com/download\n    " + about +
            (f" Then: ollama pull {a.model}" if a.model else f" For that, docs/LOCAL.md recommends {best[1]}, {best[2]} GB to download" + (f": ollama pull {best[1]}" if a.yes else ". I ask about it once Ollama is here.") if best else ""))


class PortProblem(urllib.error.HTTPError):
    """Keep only the port we tried and the status, never the redirect URL, headers or response."""
    def __init__(self, port, status):
        super().__init__("", status, "", {}, None)
        self.port = port


def reach(said):
    """What he typed, as an address, and the models there: None if nothing answers. People know the name of their other PC, not the port, so without one the usual ones are tried."""
    address, refused = base(said), None
    try:
        have = models(address, explicit=True)
    except urllib.error.HTTPError as e:
        have, refused = None, e
    # Another port can serve a different model. If a server required
    # permission or asked us to wait, surface that response as-is.
    if refused and refused.code not in (404, 405, 410):
        raise refused
    if have is None and re.fullmatch(r"[\w.-]+", said):
        problem = None
        for _, port in SERVERS:
            at = base(f"{said}:{port}")
            try:
                more = models(at, explicit=True)
            except urllib.error.HTTPError as e:
                # A different service may own a usual port. Prefer any successful list,
                # then the first actionable reply over a missing path on the PC's home page.
                if problem is None and (e.code in (401, 403, 429) or 500 <= e.code < 600):
                    problem = PortProblem(port, e.code)
                continue
            if more is not None:
                return at, more
        if problem is not None:
            raise problem
    if refused:
        raise refused
    return address, have


def key_text(name, key, address):
    """What to do about the key of a server of his own, in a sentence. A key that he named and that is not there, or is not the right one, or none named yet."""
    if not key:
        again = VARIABLES.get(name, "LOCAL_API_KEY")
        return f"{name} wants a key: put it into a Windows variable called {again}, then run install.cmd again with -Brain local -Address {address} -Key {again}"
    if not parts.key(key):
        return f"{key} is not set on this PC yet: put the key of {name} into that Windows variable, then run this again."
    return f"{name} does not accept the key in {key}: put the right one into that Windows variable, then run this again."


def unlock(a, address):
    """The server wants a key. He says which Windows variable has it, or puts it there now. Only its name is ever kept."""
    old, name = getattr(a, "before", None) or {}, brand(address)
    if not a.key and old.get("key") and old.get("address") == address:
        a.key = old["key"]                      # what he does not name stays
        return
    if a.yes:
        stop(key_text(name, a.key, address))
    back = ", or type back to choose something else" if getattr(a, "back", False) else ""
    if not a.key:
        usual = next((k for k in (VARIABLES.get(name), "LOCAL_API_KEY") if k and parts.has(k)), VARIABLES.get(name, "LOCAL_API_KEY"))
        print(f"\n    {name} wants a key. TerpPilot keeps only the name of the Windows variable that holds it, and shows the key to that server alone")
        said = typed(f"    Name of that variable{back} [{usual}]: ")
    elif not parts.key(a.key):
        print(f"    {a.key} is not set on this PC yet")
        a.key = given(a.key)
        if not parts.key(a.key):
            stop(key_text(name, a.key, address))
        return
    else:
        print(f"\n    {name} does not accept the key in {a.key}")
        said = typed(f"    Press Enter to put the right one there, or type the name of another variable{back}. Ctrl+C stops: ")
        if not said:
            a.key = given(a.key, again=True)
            return
    if back and said.lower() == "back":
        raise Back
    if not a.key and not said:
        a.key = usual
    elif re.fullmatch(NAME, said):
        a.key = said
    else:
        print("    Letters, numbers and _ only, please")


class Back(Exception):
    """He wants to choose something else than a model of his own after all."""


def found_at(a):
    """The address of a server, and its models. While there is none, he hears what is missing, and gets time to do it."""
    while True:
        shut = ""                               # the address of a server that wants a key, or another one
        if a.address and private_address(a.address):
            text = "Enter the model server's base address without a login, key, query or fragment."
        elif a.address and lives(at := placed(a.address)):         # nothing is asked there: OpenRouter would show its list, and then answer nothing without a key
            text = f"{host_of(base(at))} is a service that wants a key, not a model of your own. " + ("Type back, and choose the API key." if getattr(a, "back", False) else "For that, run install.cmd again with -Brain api.")
            a.address = ""
        elif a.address:
            keyed(base(a.address), a.key)
            try:
                address, have = reach(a.address)
            except urllib.error.HTTPError as e:
                port = e.port if isinstance(e, PortProblem) else None
                at = base(f"{a.address}:{port}") if port else base(a.address)
                shut = at if e.code == 401 and parts.near(at) else ""
                text = model_problem(e.code, port)
            else:
                shut = address if have and parts.near(address) and wants_key(address) else ""
                if have and not shut:
                    return address, have
                home = parts.at_home(dict(address=address))
                if have is not None:
                    text = step([("Ollama", address, [])], a) if home and ollama(address) else "The server answers, but it has no model yet. Get or load one there: docs/LOCAL.md shows how."
                else:
                    text = f"No model answers at {urlsplit(address).scheme}://{host_of(address)}. " + ("Start your model server with a model in it: docs/LOCAL.md shows how for each one." if home else
                           "On that PC, check that the server is running. Check the address, port and your connection to that PC.")
        else:
            seen = servers()
            if full := [s for s in seen if s[2] or isinstance(s[2], Locked)]:
                full.sort(key=lambda s: bool(a.key) != isinstance(s[2], Locked))         # with -Key he means the one that wants it
                address = choose("Which one?", [(s[1], f"{s[0]}, wants its key" if isinstance(s[2], Locked) else f"{s[0]}, {len(s[2])} model{'s' * (len(s[2]) != 1)}") for s in full], a.yes)
                have = next(s[2] for s in full if s[1] == address)
                if not isinstance(have, Locked):
                    if a.key:
                        print(f"    That server wants no key, so {a.key} is left out")
                        a.key = ""
                    return address, have
                shut = address
            text = step(seen, a) if not shut else ""
        if shut:
            if not a.key or KEYED.get(door(shut)) == a.key:          # otherwise it has not seen the key yet: that comes first
                unlock(a, shut)
            a.address = shut
            continue
        if not text:
            continue
        if a.yes:
            stop(text)
        print(f"\n    {text}")
        back = getattr(a, "back", False)            # only where the setup asked who should think
        said = typed(f"    Then press Enter, and I look again. {'Type a new address or type here to look on this PC instead.' if a.address else 'Is the model on another PC? Type the address of that one.'}{' Type back to choose something else.' if back else ''} Ctrl+C stops: ")
        if back and said.lower() == "back":
            raise Back
        if said.lower() == "here":
            a.address = ""
        elif said and not re.fullmatch(rf"{YES}|{NO[4:]}|\d+", said):         # a yes or a number is no address: he would never get away from it again
            a.address = said


class Probed(str):
    """An effort selected by setup. A user can deliberately choose the same value."""


def vision_note(role):
    # Older setups wrote sees=false for text models as well as for a refusal.
    return (f"This model supports pictures. Screenshots are still off for [{role}]. "
            f"To allow them, set sees = true under [{role}] in data/setup.toml and restart TerpPilot.")


def local(a, previous=None):
    """Which model, where. previous includes effort only if explicitly set."""
    a.key, a.before = getattr(a, "key", ""), previous
    address, have = found_at(a)
    if a.key and not (parts.key(a.key) and parts.near(address)):
        print(f"    That server wants no key, so {a.key} is left out")
        a.key = ""
    if a.key and address.lower().startswith("http://") and not parts.at_home(dict(address=address)):         # the same as for a gateway of his own, see parts.bare
        print("    Your key, what you ask and the text of your windows travel to that PC without encryption: do that only in your own network")
    shown = [m for m in have if not m.startswith(OWN)] or have
    if a.model and a.model not in have and a.model + ":latest" not in have:
        stop(f"{address} has no model called {a.model}. It has: {', '.join(shown) or 'none'}")
    if not a.model and a.yes and len(shown) > 1:
        stop(f"There are several models, so say which one with -Model: {', '.join(shown)}")
    look, root = None, ollama(address)
    big, mine = sizes(root) if root else {}, cards() if parts.at_home(dict(address=address)) else []
    room = sum(mine)                                            # Ollama spreads a model over all of them when one is too small
    space = f"{room} GB card" if len(mine) < 2 else f"{len(mine)} cards with {room} GB together"
    away = lambda m: parts.cloud(dict(use="local", model=m))
    heavy = lambda m: room and big.get(m, big.get(m + ":latest", 0)) + 2 > room             # 2 GB for what it has to keep in mind
    model = a.model or choose("Which model?", [(m, m + (". Runs in Ollama's cloud, not on this PC" if away(m) else f", {big[m]:.0f} GB" if m in big else "") + (f". Too big for your {space}, so slow" if heavy(m) else "")) for m in shown], a.yes)
    if away(model) and not a.model and (a.yes or len(shown) == 1):          # nobody chose it from a list that says so
        text = f"The only model there is {model}, and it runs in Ollama's cloud, not on this PC: what you ask and the text of your windows go there."
        if a.yes:
            stop(f"{text} If that is what you want, say so with -Model {model}")
        print(f"\n    {text}")
        if not agreed("Use it?"):
            stop("Then get one that runs here: ollama pull MODEL. docs/LOCAL.md says which one fits your card. After that, run install.cmd again.")
    if heavy(model):
        print(f"    {model} does not fit into your {space}, so part of it runs on the processor and every answer takes long. docs/LOCAL.md says what fits")
    if root:
        look = can(root, model, True)
        try:
            first, model = model, roomy(root, model)
            if model != first:
                print(f"    Ollama now also has {model}: the same files, with room for {ROOM:,} tokens")
        except ODD as e:
            print(f"    Ollama could not make room by itself ({str(e)[:80]}). Set its context length to {ROOM} in its settings.")
    elif (has := loaded(address, model)) is not None and has < ROOM:
        it = model if re.fullmatch(r"\w[\w.:/@+-]*", model) else "MODEL"          # the name comes from that server, and he copies this into PowerShell
        print(f"\n    LM Studio {f'gives {model} only {has:,} tokens' if has else f'has not loaded {model} yet, and by itself it may give it too little room'}. TerpPilot needs {ROOM:,}. {'In a second PowerShell window' if parts.at_home(dict(address=address)) else 'On that PC, in PowerShell'}:" +
              (f"\n      lms unload {it}" if has else "") + f"\n      lms load {it} --context-length {ROOM} --gpu max\n    So that it stays that way: My Models in LM Studio, the gear beside the model, Context Length {ROOM}")
        if not a.yes:
            input("    Press Enter when it is loaded, or to go on as it is: ")
    elif has is None and parts.near(address) and (has := room_in(address, model)) and has < ROOM:
        who = brand(address)
        while has is not None and has < ROOM:
            print(f"\n    {who} gives {model} only {has:,} tokens, and TerpPilot needs {ROOM:,}: {roomier(who)}")
            if a.yes:
                break
            input("    Press Enter when that is done, or to go on as it is: ")
            was, has = has, room_in(address, model)
            if has == was:
                break
    out = dict(use="local", address=address, model=model, context=ROOM, **(dict(key=a.key) if a.key else {}))
    same = previous and previous["address"] == address and previous["model"] == model
    if "vision" in (look or []) or (look is None and same and previous.get("sees") is True
                                   and previous.get("extra", {}).get("model", model) == model):
        out["sees"] = True
    if same and "effort" in previous:
        out["effort"] = previous["effort"]
        print(f"    How much it thinks first stays as you set it: {previous['effort'] or 'its usual amount'}")
    elif effort := quick(address, model):
        out["effort"] = Probed(effort)
        print("    It plans without thinking first: with this model that is quicker and was more accurate too. Hard questions still get thought about" if effort == "none" else
              "    It thinks only a little first: with this model that is quicker, and it gets about as much right")
    return out


LABELS = dict(XAI="Grok", ANTHROPIC="Anthropic", OPENAI="OpenAI", OPENROUTER="OpenRouter", MISTRAL="Mistral", DEEPSEEK="DeepSeek", GEMINI="Google Gemini", AIMLAPI="AI/ML API", TRUSTEDROUTER="TrustedRouter")       # where the name of the key does not say it well
ALSO = dict(GEMINI=["GOOGLE_API_KEY"])          # other names that a key of theirs often has
TESTED = r"claude-sonnet-5[.-]6", r"gpt-6\.2-sol"        # docs/MODELS.md. Offered where the service has one of them
CALLED = {"grok": "XAI", "claude": "ANTHROPIC", "chatgpt": "OPENAI", "gpt": "OPENAI", "google": "GEMINI", "open router": "OPENROUTER", "trusted router": "TRUSTEDROUTER"}          # what people type for them
NAME = r"[A-Za-z_][A-Za-z0-9_]{2,60}"


def keyish(text, new=False):
    """Is this a key itself, put where a name belongs? A name that is set in Windows is a name, whatever it looks like, but not a new one: he may have mixed up the two boxes there. Many copy the whole line: NAME=key, or Bearer and the key."""
    if "://" not in text and len(words := re.split(r"[\s=]+", text.strip("\"'; "))) > 1:
        return keyish(words[-1].strip("\"'"), new)
    sure = lambda x: x.startswith(("sk-", "sk_")) or parts.SHAPE.match(x) or re.fullmatch(r"(?=(?:\D*\d){3})[A-Za-z0-9]{24,}|[0-9a-f]{32}\.\w+|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", x)
    looks, mixed = sure(text), re.fullmatch(r"(?=.*[a-z])(?=.*[A-Z])\w{20,}", text)
    if not mixed and not looks:                # an ordinary variable name needs no lookup before the destination is known
        return False
    new = new or bool(re.fullmatch(NAME, text) and re.fullmatch(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+", parts.key(text)))          # what it holds is a name: the two boxes were mixed up before
    mixed = new and mixed and not sure(parts.key(text))
    return bool(mixed or looks and (new or not (re.fullmatch(NAME, text) and parts.key(text))))


def wipe(question, said):
    """Takes what he has just typed off the screen again."""
    if not sys.stdout.isatty():
        return
    if os.name == "nt":                         # an older console has to be told that it can do this
        import ctypes
        k, mode = ctypes.WinDLL("kernel32"), ctypes.c_ulong()
        k.GetStdHandle.restype = ctypes.c_void_p
        out = ctypes.c_void_p(k.GetStdHandle(-11))
        if not k.GetConsoleMode(out, ctypes.byref(mode)) or not k.SetConsoleMode(out, mode.value | 4):
            return
    rows = (len(question.rpartition("\n")[2]) + len(said)) // shutil.get_terminal_size().columns + 1
    print(f"\x1b[{rows}A\x1b[J", end="", flush=True)


def typed(question):
    """His answer. A key that he pastes is not taken, whatever was asked, and does not stay on the screen."""
    while True:
        said = input(question)
        if not keyish(said.strip().strip("\"'")):
            return said.strip()
        wipe(question, said)
        print("    That was a key itself. It is not kept anywhere here: a key goes into Windows only, and I open the right window for that. Answer without it, please")


def service(m):
    """What to call the service of this brain."""
    at = m.get("address", "")
    word = "ANTHROPIC" if m.get("maker") == "anthropic" else next((n for n, a in SERVICES.items() if a == at), "" if at else "OPENAI")
    return LABELS.get(word, word.title()) or urlsplit(at).hostname or at


def far(address):
    """An address out on the internet that was typed without its beginning: a key never goes there unlocked. The ends that guides show with it come off."""
    address = re.sub(r"/(?:chat/completions|completions|responses|models)/*$", "", address.strip())
    host = urlsplit("//" + address).hostname or ""
    return base(address if "://" in address or "." not in host or re.fullmatch(r"[\d.]+", host) else "https://" + address)


def belongs(key):
    """Only a whole, known variable name can choose where a key is sent."""
    name = key.upper()
    return next((n for n in (*SERVICES, "ANTHROPIC", "OPENAI") if name in (f"{n}_API_KEY", f"{n}_API_TOKEN", *ALSO.get(n, ()))), "")


def replacement(key, lived):
    """May a change of key alone keep the service he already chose?"""
    name = key.upper()
    if provider := belongs(re.sub(r"_\d+$", "", name)):
        return provider == lived                # a numbered key can keep its own service, never choose one
    # An unrecognized API key or a marketplace key must not inherit a gateway by accident.
    if "API_KEY" in name or "API_TOKEN" in name or "MARTLLM" in name:
        return False
    if not lived:
        return True                             # his own gateway, his own names, e.g. COMPANY_MISTRAL_KEY
    # Allow neutral rotation names like KEY_FROM_WORK. A new provider-like
    # name such as OTHER_KEY needs an explicit destination.
    return bool(re.fullmatch(r"(?:(?:MY|WORK|PERSONAL|NEW|BACKUP|HOME)_)?KEY(?:_FROM_(?:WORK|HOME))?(?:_\d+)?", name))


def lives(address):
    """The service at this address, or nothing. By its host: people type the rest in many ways."""
    host = urlsplit(base(address)).netloc.lower()
    return next((n for n, at in dict(ANTHROPIC="https://api.anthropic.com", OPENAI="https://api.openai.com", **SERVICES).items() if urlsplit(at).netloc == host), "")


def outside(address):
    """Is this out on the internet, and not on this PC or in a network of his own?"""
    host = urlsplit(address).hostname or ""
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return "." in host and not re.search(r"\.(?:local|lan|home|internal|corp|localhost|test|arpa)$", host)


def locked(address, yes):
    """The address as it goes into the setup. A key in it is not kept, and none goes out over the internet for everybody on the way to read, unless he wants just that."""
    address = far(address)
    u = urlsplit(address)
    if u.query or u.fragment or "@" in u.netloc:
        address = far(f"{u.scheme}://{u.netloc.rpartition('@')[2]}{u.path}")
        print("    Only the address itself was taken. What stood in it besides, such as a key or a password, is not kept")
    if unlocked(address):
        safe = "https" + address[4:]
        if lives(address):
            return safe
        print(f"\n    {address} begins with http, so your key would travel without a lock, and others on the way could read it.")
        if yes:
            print("    If that service has an address with https, set it up again with that one")
        elif agreed("Use https instead?", "y"):
            return safe
    return address


def named(address, question):
    """The name of the variable with the key for this address. What Enter takes speaks of that service: another one's key would go to the wrong place."""
    word = lives(address) or (re.sub(r"[^A-Za-z0-9.-]", "", urlsplit(far(address)).hostname or "").split(".")[-2:] or [""])[0].upper().replace("-", "_")
    usual = f"{word}_API_KEY" if re.fullmatch(r"[A-Z][A-Z0-9_]+", word) else "MY_API_KEY"
    while not re.fullmatch(NAME, name := typed(f"{question} [{usual}]: ") or usual):
        print("    Letters, numbers and _ only, please")
    return name


def short(said):
    """A word alone is no address: Windows would look for a PC of that name, and whichever answers would get the key."""
    return not re.search(r"[.:]|^localhost\b", placed(said))


def placed(said):
    """Where a service that he calls by its name lives. Anything else is an address already."""
    word = CALLED.get(said.lower(), said).lower()
    return next((at for n, at in dict(OPENAI="https://api.openai.com/v1", **SERVICES).items() if word in (n.lower(), LABELS.get(n, n).lower())), said)


def whose(was=None, other=None):
    """Which service his key is from: (the name of the variable, the address or ""). What he has now comes first, then what is set on this PC already."""
    known = [(n, [f"{n}_API_KEY", *ALSO.get(n, [])]) for n in ("ANTHROPIC", "OPENAI", *SERVICES)]
    there = [(n, k) for n, names in known for k in names if parts.key(k)]
    rows = there + [(n, names[0]) for n, names in known if n not in dict(there)]
    now = was and was.get("use") == "api" and (was["key"], was.get("address", ""))
    print("\n    Where is your key from?")
    if now:
        rows.insert(0, now)
        print(f"      1  {service(was)}, with {was['key']}. This is what you have now")
    for i, (n, k) in enumerate(rows, 1):
        if (n, k) != now:
            print(f"      {i}  {LABELS.get(n, n.title())}{f'. {k} is set on this PC' if (n, k) in there else ''}")
    print(f"      {len(rows) + 1}  Another service")
    before = ""
    while True:
        said = typed("    Number, or the name of the variable that holds it [1]: ") or "1"
        if said.isdecimal() and 0 < int(said) <= len(rows):
            if now and said == "1":
                return now
            return rows[int(said) - 1][1], SERVICES.get(rows[int(said) - 1][0], "")
        if said == str(len(rows) + 1):
            while not (address := typed("    Address of the service, such as https://api.example.com/v1: ")) or short(address):
                print("    It needs the address that the service gives for its API. Ctrl+C stops, and nothing is changed")
            address = placed(address)
            if other is not None:
                other.append(address)           # typed in by hand: then he chooses the model as with any other service
            return named(address, "\n    A name for the variable that holds your key"), address
        if row := next((r for r in rows if r != now and CALLED.get(said.lower(), said).lower() in (LABELS.get(r[0], r[0]).lower(), r[0].lower())), None):
            return row[1], SERVICES.get(row[0], "")
        if re.fullmatch(NAME, said) and not re.fullmatch(f"{YES}|{NO[4:]}", said):
            if "_" in said or said == before or parts.key(said):
                return said, ""
            before = said
            print(f"    No variable called {said} is set on this PC. If yours will have that name, type it once more")
            continue
        print(f"    A number from 1 to {len(rows) + 1}, please, or a name such as OPENROUTER_API_KEY, without spaces")


def given(key, again=False):
    """Opens Windows' own window for his variables and waits until the key is in there. Returns the name it has then: he may have called it something else. again: there is one, but a wrong one."""
    if not again and re.fullmatch(NO, typed("    Press Enter, and I open Windows' own window for it. Or type n to do that later: ")):
        print(f"    Later, then: {set_it(key)}")
        return key
    had = parts.key(key) if again else ""
    there = lambda: (now := parts.key(key, fresh=True)) and now != had
    try:
        while True:
            names, window = set(parts.looked_up()), parts.variables()
            if window:
                print(f"    In the upper half: {f'click {key}, then Edit' if again else 'click New'}.{'' if again else f' Name: {key}.'} Value: your key. Then OK, and OK once more. I wait here. Close that window to go on without it")
            else:
                print(f"    That window did not open. {set_it(key)}")
            while window and window.poll() is None and not there():
                time.sleep(.5)
            new = [n for n in parts.looked_up() if n not in names]
            if there():
                print(f"    {key} is there")
                return key
            if any(keyish(n, True) for n in new):
                print("    The key went into the box for the name. Delete that new line there, and put the key under Value")
            elif len(new) == 1 and re.fullmatch(NAME, new[0]) and parts.key(new[0]):
                print(f"    You called it {new[0]}. That is fine, I use that name")
                return new[0]
            said = typed(f"    {key} is {'still the same' if again else 'not there yet'}. Press Enter to look again, or type n to go on without it: ")
            if re.fullmatch(NO, said) or there():
                return key
    except KeyboardInterrupt:
        print()
        return key


def fetched(url, key, maker):
    ask = urllib.request.Request(url, headers={"User-Agent": "TerpPilot"} | ({"anthropic-version": "2023-06-01"} if maker == "anthropic" else {}))       # some services turn Python's own name away
    if key:                                     # a redirect to somewhere else does not take the key along
        ask.add_unredirected_header(*(("x-api-key", key) if maker == "anthropic" else ("Authorization", "Bearer " + key)))
    with urllib.request.build_opener(parts.through()).open(ask, timeout=8) as r:          # the way the brain itself goes
        return json.loads(r.read(1 << 24))


def asked_at(m):
    """Where the service of this brain is asked."""
    parts.check_address(m["maker"], m.get("address"))
    if m["maker"] == "anthropic":
        return (os.environ.get("ANTHROPIC_BASE_URL", "").rstrip("/") or "https://api.anthropic.com") + "/v1"
    return (m.get("address") or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")


def same_api(old, new):
    return old["maker"] == new["maker"] and asked_at(old) == asked_at(new)


def unlocked(address):
    """Would a key travel there for others on the way to read? What is no address at all is for tried() to say."""
    return address.lower().startswith("http://") and bool(host_of(address)) and outside(address)


def host_of(address):
    try:
        return urlsplit(address).netloc.rpartition("@")[2]             # never a name and password that stand in it
    except ValueError:                          # such as half a pair of brackets
        return ""


def tried(m, *, token=None):
    """Do this key and this address work together? Asks only for the list of models, which costs nothing. Returns (the models or None, what is wrong):
    "" nothing, "open" the list is there for everybody, so it says nothing about the key, "key", "address", "silent" nobody answers, "unsure"."""
    at = asked_at(m)
    key, maker = parts.key(m["key"]) if token is None else token, m["maker"]
    if not re.fullmatch("[!-~]+", key):         # a space or a letter that no key has
        return None, "key"
    try:
        got = fetched(at + "/models" + ("?limit=1000" if maker == "anthropic" else ""), key, maker)
        have = list(dict.fromkeys(x["id"] for x in got.get("data") or [] if not re.search(r"(?i)embed|rerank|whisper|moderation|dall-e|tts|image|sora", x["id"])))
        if urlsplit(at).hostname == "openrouter.ai":        # its list is there for everybody
            fetched(at + "/key", key, maker)
        elif maker != "anthropic" and urlsplit(at).hostname != "api.openai.com":
            try:
                fetched(at + "/models", "", maker)
                return have, "open"
            except ODD:
                pass
        return have, ""
    except urllib.error.HTTPError as e:
        try:
            says = e.read(4000).decode("utf-8", "replace")
        except OSError:
            says = ""
        if e.code == 401 and not re.search(r"(?i)scope|permission", says) or e.code in (400, 403) and re.search(r"(?i)valid (?:api|x-api)[ _-]?key|(?:api|x-api)[ _-]?key.{0,40}(?:valid|expired|incorrect)|incorrect api[ _-]?key", says):
            return None, "key"
        return None, "address" if e.code in (404, 405, 410) else "unsure"
    except OSError:
        return None, "silent"
    except ODD:       # something answers, but not a service with models
        return None, "address"


def which(have, name, now=""):
    """Which model. Hundreds are not listed: he types a part of the name. now: the one he has."""
    usual, shown, before = next((m for want in TESTED for m in have if re.search(rf"(?:^|/){want}$", m)), "") if not now else now, have if len(have) <= 15 else [], ""
    print(f"\n    Which model? {name} has {len(have)}." + ("" if shown else " Type a part of its name, and I show what fits") + (f". Enter takes {usual}: that {'is what you have now' if now else 'one was tested'}" if usual else "") if have else "")
    while True:
        for i, m in enumerate(shown, 1):
            print(f"      {i}  {m}")
        said = typed(f"    {'Number or name' if shown else 'Name' if have else f'Model name, as {name} writes it'}{f' [{usual}]' if usual else ''}: ") or usual
        if said.isdecimal() and 0 < int(said) <= len(shown):
            return shown[int(said) - 1]
        if not said or said.isdecimal() and (shown or not have) or not have and re.fullmatch(f"{YES}|{NO[4:]}", said):              # Enter, a number that is not there, or a yes: none of them is a model
            print(f"    A number from 1 to {len(shown)}, please, or a part of the name" if shown else "    Please type a part of the name" if have else
                  f"    It needs the name of a model: {name} lists them on its website, and docs/MODELS.md says which ones were tested. Ctrl+C stops, and nothing is changed")
            continue
        if not have:
            return said
        if exact := next((m for m in have if m == said), None) or next((m for m in have if m.lower() == said.lower()), None):
            return exact
        fits = [m for m in have if all(w in m.lower() for w in said.lower().split())]
        if said == before and len(fits) < 2:                    # typed again, although nothing is called that: he means it. A part that fits several is no name of one
            return fits[0] if fits else said
        shown, before = fits[:15] or shown, said
        print(f"    {len(fits)} fit, these are the first 15. More of the name shows fewer" if len(fits) > 15 else "" if fits else f"    {name} lists none like that. Type it once more to take it all the same")


def carried(a, was, model=""):
    """The same kind of brain, with something else about it: what he did not name stays. But a key belongs to its service, so neither goes along when only the other one is new.
    A server of his own stays for COMPANY_MISTRAL_KEY, but a new GROQ_API_KEY alone belongs to Groq."""
    lived = lives(was["address"]) if was.get("address") else was["maker"].upper()
    if a.maker not in ("", was["maker"]):
        return
    if a.key and a.key.upper() != was["key"].upper():
        if a.address or not replacement(a.key, lived):
            return
    if a.address and not same_api(was, dict(maker=a.maker or "openai", address=far(a.address))):
        return
    a.kept_model = bool(model and not a.model)
    a.address, a.key, a.maker, a.model = a.address or was.get("address", ""), a.key or was["key"], was["maker"], a.model or model


def itself(a, brain):
    """Is what stands behind -Key, -Address or -Model a key? Then nothing goes on with it."""
    for value, what in (a.key, "-Key"), (a.address, "-Address"), (brain != "local" and a.model, "-Model"):
        if value and keyish(value) or what == "-Key" and value and not re.fullmatch(NAME, value):
            stop(f"{what} was given something that looks like a key itself. It was not kept. -Key wants the NAME of an environment variable, such as OPENROUTER_API_KEY.\n"
                 "    PowerShell may have written that line into its history. This shows the file, so that you can delete it there: notepad (Get-PSReadLineOption).HistorySavePath")


def api(a, was=None):
    """Which service, with which key. Returns the [brain] table. was: the one he has now."""
    key, address, other = a.key, a.address, [a.address] if a.address else []
    parts.check_address(a.maker, address)
    if a.maker not in ("", "openai", "anthropic"):
        stop("Choose openai or anthropic for -Maker. Use -Address for a gateway.")
    if address and short(address):
        word = address if re.fullmatch(r"[\w-]+", address) else "NAME"           # with an @ or a / in it there may be a password
        stop(f"What stands behind -Address is no whole address, so your key was not sent there. It looks like https://api.example.com/v1, and http://{word}/v1 for a PC of that name.")
    if not key and address:
        if a.yes and not lives(address):
            stop("Say which key is for that address, with -Key and the NAME of the environment variable that holds it.")
        key = f"{lives(address)}_API_KEY" if a.yes else named(address, "\n    Name of the environment variable that holds your key, never the key itself")
    elif not key:
        key, address = ((a.maker or "anthropic").upper() + "_API_KEY", address) if a.yes else whose(was, other)
    mine = was and address == was.get("address", "") and a.maker in ("", was["maker"]) and (
        key.upper() == was["key"].upper() or a.key and not address and replacement(key, was["maker"].upper()))
    provider = belongs(key)
    if not mine and not address and a.maker == "anthropic" and provider != "ANTHROPIC":
        stop("Use ANTHROPIC_API_KEY for -Maker anthropic. For an OpenAI-compatible gateway, use -Maker openai with -Address and its own -Key.")
    if not mine and not address and provider == "ANTHROPIC" and a.maker == "openai":
        stop(f"{key} and -Maker name different services. Give the intended -Address or leave out -Maker.")
    if a.yes and not mine and not address and not provider:
        stop(f"Say which service {key} is for, with -Address, such as https://api.openai.com/v1. Otherwise it could go to the wrong one.")
    maker = a.maker or (was["maker"] if mine else "openai" if address or provider != "ANTHROPIC" else "anthropic")
    out = dict(use="api", maker=maker, key=key)
    address = address or (SERVICES.get(provider, "") if maker == "openai" and not mine else "")
    if not address and not provider and not a.yes and not mine:
        while not (address := typed("    Address of the service, such as https://api.example.com/v1: ")) or short(address):
            print("    An address, please. Use the service for this key. Ctrl+C stops, and nothing is changed")
        address = placed(address)
    if address:
        parts.check_address(maker, address)
        out["address"] = locked(address, a.yes)
        if to := parts.bare(out):
            print(f"    Careful with {to}: {parts.BARE[0].lower() + parts.BARE[1:]}")
    if not parts.key(key):
        print(f"    {key} is not set on this PC yet. " + (set_it(key) if a.yes else "It is the name under which Windows keeps your key. TerpPilot writes down only that name"))
        if not a.yes:
            key = out["key"] = given(key)
    bare = a.yes and unlocked(asked_at(out))          # nobody has said yes to a key that others can read
    if not out.get("address") and unlocked(asked_at(out)):            # TerpPilot itself would go by that variable, too
        told = f"The variable {maker.upper()}_BASE_URL on this PC sends your key to {host_of(asked_at(out))}, and others on the way could read it."
        if a.yes or not agreed(f"{told} Go on?", "n"):
            stop(f"{told} Nothing was changed. Delete that variable, or give it an address that begins with https, then run this again.")
    have = settled(a, out) if parts.key(key) and not bare else None
    if a.model:
        out["model"] = a.model
        if have and a.model not in have:
            print(f"    {service(out)} does not list a model called {a.model}. If it does not answer later, check that name")
    had = was if was and parts.theirs(was) else {}
    if key.upper() == parts.ROUTED and parts.theirs(out) and not other:
        return routed(a, out, had)
    if maker == "openai" and not a.model:
        stop("Say which model as well, with -Model.") if a.yes else out.update(model=which(have or [], service(out), was["model"] if was and was.get("address") == out.get("address") and was["maker"] == maker else ""))
    if parts.routed(out):
        return routed(a, out, had)
    if parts.theirs(out) and (had.get("sees") is False or parts.routed(had)):          # his no to pictures there, also when the address is written another way now. A yes was for the verified route alone
        print("    Pictures of your windows stay off for it. sees = true in data/setup.toml changes that")
        return dict(out, sees=False)
    return out


def routed(a, out, was):
    """TrustedRouter passes on what it gets, so he hears who gets it before he says yes. Only the name that it keeps to verified companies is offered, and pictures go there only after a yes. was: what he has there now."""
    if a.yes and getattr(a, "kept_model", False) and was and same_api(was, out):
        return out                            # a key change alone leaves the hand-written model and options to kept()
    print(f"\n    What you ask, with the text of your windows, goes to TrustedRouter, and from there to a company that runs the model.\n"
          f"    With {parts.ROUTE} it picks the model for each question, only at companies it has verified: they run it in confidential computing and say that they keep nothing.\n"
          "    If none of them can answer, you get an error. It never goes to another company instead")
    had = was.get("model", "")
    if not out.get("model"):
        out["model"] = parts.ROUTE if had in ("", parts.ROUTE) else choose("Which model?", [(parts.ROUTE, parts.ROUTE), (had, f"{had}, which you have now")], a.yes, 1)
    # A model override is what the API actually used. Neither a different
    # endpoint nor a switch from that override inherits the old permission.
    same = bool(was) and same_api(was, out)
    effective = was.get("extra", {}).get("model", had)
    out["sees"] = same and had == effective == out["model"] and was.get("sees", True)
    if out["model"] == parts.ROUTE and not a.yes:
        print("    Pictures of your windows can go the same way. Before one does, TerpPilot looks in TrustedRouter's list whether a verified company takes pictures. If that does not say yes, it is not sent")
        out["sees"] = agreed("Send pictures as well?", "y" if out["sees"] else "n")
        a.route_opt_in = out["sees"]          # this setup attempt only, never written to the file
    if not out["sees"]:
        print("    Pictures of your windows stay off for it. sees = true in data/setup.toml changes that")
    if same and "model" in was.get("extra", {}):
        out["extra"] = {k: v for k, v in was["extra"].items() if k != "model"}        # it would be sent instead of the one that he has just chosen
    return out


def unseen(brain, thinker, selected=True):
    """The [thinker] beside this [brain], as it is to stand in the file. If he said no to pictures at TrustedRouter, that counts for hard questions there as well. A yes counts only for the verified route."""
    if (selected and thinker and thinker.get("same_api_model") and not thinker.get("use") and not thinker.get("model")
            and brain.get("maker") == "openai" and "model" in thinker.get("extra", {})):
        # An explicitly linked model follows a new selection. A separately
        # configured thinker keeps its own options.
        options = selected_model(dict(brain, extra=thinker["extra"]))
        thinker = dict(thinker, extra=options["extra"])
        if options.get("sees") is False:
            thinker["sees"] = False
    seller = parts.seller_route(brain)
    if not thinker or not (seller or parts.theirs(brain)):
        return thinker
    own = parts.read(said=dict(brain=brain, thinker=thinker))["thinker"]        # it can leave out what it has in common with [brain]
    if seller:
        return dict(thinker, sees=False) if not brain.get("sees") and parts.seller_route(own) else thinker
    no = brain.get("sees") is False or parts.routed(brain) and not parts.routed(own) and "sees" not in thinker
    return dict(thinker, sees=False) if no and parts.theirs(own) else thinker


def settled(a, out):
    """Tries the key and the address, and lets him put right what is wrong. Returns the models, if the service says which it has."""
    while True:
        (have, wrong), name = tried(out), service(out)
        if wrong in ("", "open", "unsure"):
            print(f"    {name} accepts the key" if not wrong else f"    {name} answers. Whether it accepts the key shows with your first request")
            return have
        if wrong == "key":
            print(f"    {name} does not accept the key in {out['key']}")
            if a.yes or not choose("What now?", [(True, "Put another key there. Windows' own window opens"), (False, "Go on with this one")], False):
                return None
            out["key"] = given(out["key"], again=True)
            continue
        print(f"    Nothing answers at {name}. Check the internet connection" + (" and the address" if out.get("address") not in (None, *SERVICES.values()) else "") if wrong == "silent" else
              f"    {out.get('address', name)} answers, but there is no list of models. The address may be wrong")
        if a.yes:
            return None
        said = typed("    Press Enter to try once more, or type n to go on: " if out["maker"] == "anthropic" else
                     "    Type the address again, press Enter to try once more, or type n to go on: ")
        if re.fullmatch(NO, said):
            return None
        if said and not re.fullmatch(YES, said) and short(said):
            print("    That is not a whole address. It looks like https://api.example.com/v1")
        elif said and not re.fullmatch(YES, said):
            parts.check_address(out["maker"], said)
            new = locked(placed(said), a.yes)
            host, kin = host_of(new), belongs(out["key"])
            if host == host_of(asked_at(out)) or kin and lives(new) == kin or agreed(f"Your key in {out['key']} goes to {host} then. Is that the right service?", "n"):       # one wrong letter, and somebody else has the key
                out["address"] = new


def set_it(key):
    return f"Press the Windows key, type environment variables, open 'Edit environment variables for your account', and add one called {key} with your key as its value. TerpPilot sees it by itself then"


def setup_snapshot():
    """Compare the original file, even when the user is repairing invalid TOML."""
    return pc.bytes_of(parts.FILE)


def check_setup(original):
    if setup_snapshot() != original:
        raise pc.Trouble("Your setup changed. Choose it once more.")


def prepare_replace(original, keep):
    """Check inside each save attempt, before changing either file."""
    if original is not ...:
        check_setup(original)
    if keep and parts.FILE.is_file():
        shutil.copyfile(parts.FILE, parts.FILE.with_name("setup.before.toml"))
        if original is not ...:
            check_setup(original)


def loose(original):
    """The lines of a file that cannot be read as TOML, without his notes, even after a Windows editor changed the encoding."""
    data = original.replace(b"\0", b"").removeprefix(b"\xef\xbb\xbf").removeprefix(b"\xff\xfe").removeprefix(b"\xfe\xff")
    return [line for line in data.splitlines() if not line.lstrip().startswith(b"#")]


def refusals(original):
    """A damaged file can restrict pictures, never authorize them or specify a destination."""
    if not original:
        return set()
    try:
        tables = tomllib.loads(original.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        # With no reliable table boundaries an explicit refusal protects both roles.
        # Include dotted keys and inline tables.
        refusal = re.compile(rb"""(?:^|[.,{])\s*['"]?sees['"]?\s*=\s*false\b""")
        if any(refusal.search(line) for line in loose(original)):
            return {"brain", "thinker"}
        return set()
    roles = {r for r in ("brain", "thinker") if isinstance(tables.get(r), dict) and tables[r].get("sees") is False}
    own = tables.get("thinker") or {}
    if "brain" in roles and isinstance(own, dict) and not own.get("use") and "sees" not in own:
        roles.add("thinker")
    return roles


def homely(original):
    """Recover a restriction only. A service name in broken text, even in
    another role's settings, never selects a provider for voice or planning."""
    text = b"\n".join(line.partition(b"#")[0] for line in loose(original)).lower()
    use = set(re.findall(rb"""\buse['"]?\s*=?\s*['"]?(\w+)""", text))
    return "none" if b"none" in use else "local"


def before():
    """What the file says now, word for word. Nothing if there is none, or if it is broken."""
    try:
        parts.read()
        text = parts.FILE.read_text("utf-8-sig")
        had = tomllib.loads(text)
        brain = had.get("brain", {})
        if brain.get("use") == "local" and (effort := brain.get("effort")):
            lines = ("\n" + text).partition("\n[brain]\n")[2].partition("\n[")[0].splitlines()
            if f"effort = {toml(Probed(effort))}" in lines:
                brain["effort"] = Probed(effort)
        return had
    except parts.AddressConflict as e:
        stop(str(e))
    except (parts.Wrong, OSError, ValueError):
        return {}


def toml(v):
    if isinstance(v, Probed):
        return f'{json.dumps(v)}  # install.cmd chose {v}. Remove this comment to keep your choice.'
    if isinstance(v, list):                     # a table can stand in a list as well, as in extra = { plugins = [{ id = "web" }] }
        return "[" + ", ".join(map(toml, v)) + "]"
    return "{ " + ", ".join(f"{json.dumps(k)} = {toml(x)}" for k, x in v.items()) + " }" if isinstance(v, dict) else json.dumps(v, ensure_ascii=False)


def written(tables):
    return "# Written by install.cmd. setup.example.toml shows everything that can stand here.\n" + "".join(
        f"\n[{name}]\n" + "".join(f"{k} = {toml(v)}\n" for k, v in table.items()) for name, table in tables.items() if table)


def write(tables, keep=True, *, original=...):
    """keep: the file as it was becomes setup.before.toml."""
    parts.FILE.parent.mkdir(parents=True, exist_ok=True)
    new = parts.FILE.with_name("setup.new.toml")
    new.write_text(written(tables), "utf-8")
    try:
        parts.read(new)                         # the program itself has to accept it
    except parts.Wrong as e:
        new.unlink()
        stop(str(e).replace("setup.new.toml", "setup.toml"))
    def commit():
        prepare_replace(original, keep)
        os.replace(new, parts.FILE)
    try:
        pc.patient(commit, 5)
    except pc.Trouble as e:
        new.unlink(missing_ok=True)
        stop(str(e))


def ears(device, said, languages=False):
    """Downloads the speech models that the setup needs, and says in the setup which one it is. said: he chose the card or the processor himself. languages: also the one for more than English."""
    original = setup_snapshot()
    had = before()
    own = dict(had.get("ears", {}))
    if device == "gpu" and own.get("use") == "small":       # only small because no card was known
        own["use"] = "auto"
    if said:
        own["device"] = "cpu" if device == "cpu" else "auto"
    if own != had.get("ears", {}):
        write({**had, "ears": own}, not had or parts.FILE.read_text("utf-8-sig") != written(had), original=original)           # setup calls this right after it wrote the file: his older one has to stay in setup.before.toml
    want = parts.read()["ears"]["use"]
    names = dict(large=["distil-large-v3"], small=["small.en"], tiny=["tiny.en"], off=[]).get(want) or (["distil-large-v3", "base.en"] if device == "gpu" else ["base.en"])
    if want == "off":
        names = []
    elif languages:
        names.append(dict(small="small", tiny="tiny").get(want) or ("large-v3-turbo" if device == "gpu" else "small"))
    os.environ.update(HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_VERBOSITY="error", **parts.way_out("huggingface.co"))
    try:
        from faster_whisper import download_model
        for n in names:
            print(f"    {n}, {WEIGHT[n]}", end=" ", flush=True)
            download_model(n)
            print("is here")
    except Exception as e:                      # a library, the network or the disk: he can do the same about all of them
        if isinstance(e, (ImportError, FileNotFoundError)) and not Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32/msvcp140_1.dll").is_file():          # nothing was even asked of the network
            stop("Speech recognition needs Microsoft's Visual C++ runtime, and it is not on this PC. Install https://aka.ms/vs/17/release/vc_redist.x64.exe, then run install.cmd -Keep.")
        if why := parts.unsealed(e):
            stop(f"That did not work: {why}\n    Then run install.cmd -Keep. It goes on where it stopped.")
        stop(f"That did not work: {str(e).strip().splitlines()[0][:200] if str(e).strip() else type(e).__name__}\n    Check the internet connection and run install.cmd -Keep. It goes on where it stopped.")


SPEAKERS = dict(        # package, its licence, its size, where the voice comes from, the voice's licence, its files and how many MB
    kokoro=("kokoro-onnx", "MIT, and it brings espeak-ng and phonemizer, both GPL-3", "about 30 MB with what it needs, and a newer numpy if yours is older than 2.0.2", "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/", "Apache 2.0",
            {"kokoro-v1.0.int8.onnx": 114, "voices-v1.0.bin": 28}),
    piper=("piper-tts", "GPL-3", "35 MB", "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/high/", "public domain",
           {"en_US-ljspeech-high.onnx": 114, "en_US-ljspeech-high.onnx.json": 0}))


def speaker(which, yes):
    """Puts a better voice for "local" on this PC. Nothing is fetched before he has read what it is and said yes."""
    package, terms, size, place, voice_terms, files = SPEAKERS[which]
    room = parts.HERE.parent / "data" / "voices"
    print(f"\n    {which.title()} talks on this PC. No sound and no text leaves it.\n    Package: {package} from pypi.org ({terms}; {size})\n    Voice:   {', '.join(files)} from {place} ({voice_terms}; {sum(files.values())} MB)\n    Goes to: {room}")
    if not yes and not re.fullmatch(YES, input("    Download and install it? y or n [n]: ")):
        stop("Nothing was downloaded.")
    own = parts.HERE.parent / ".venv/Scripts/python.exe"        # TerpPilot's own Python, whichever one runs this
    if subprocess.run([str(own) if own.is_file() else sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", package], env=os.environ | parts.way_out("pypi.org")).returncode:
        stop(f"{package} could not be installed. The lines above say why.")
    room.mkdir(parents=True, exist_ok=True)
    for f in files:
        if not (room / f).is_file():
            print(f"    {f}", end=" ", flush=True)
            part = room / (f + ".part")         # half a file never looks like a whole one
            try:
                with urllib.request.build_opener(parts.through()).open(place + f, timeout=60) as r, open(part, "wb") as out:
                    shutil.copyfileobj(r, out, 1 << 20)
                    if out.tell() != int(r.headers.get("Content-Length") or out.tell()):
                        raise OSError("it broke off")
            except OSError as e:
                part.unlink(missing_ok=True)
                stop(f"could not be downloaded: {parts.unsealed(e) or str(e)[:120] + '.'} Run this again.")
            pc.patient(lambda: os.replace(part, room / f), 30)          # a hundred megabytes, and a virus scanner reads all of it first
            print("is here")
    print("    Start TerpPilot again, and it talks with it" + ("" if parts.read()["voice"]["use"] == "local" else ' once [voice] in data/setup.toml says use = "local"'))


def selected_model(table):
    """An explicit selection wins over an older OpenAI-compatible request override."""
    extra = table.get("extra", {})
    if "model" not in extra or not (table.get("use") == "local" or table.get("maker") == "openai"):
        return table
    selected = dict(table, extra={k: v for k, v in extra.items() if k != "model"})
    if parts.routed(table) != parts.routed(selected):
        selected["sees"] = False               # switching routes never transfers permission
    return selected


def kept(was, now, table):
    """The new [brain] with what he set in the old one by hand. was: as it stood in the file. now: the same with everything filled in. What is known of one model or service says nothing about another."""
    if table["use"] in ("claude", "chatgpt"):
        return {**was, **table}
    alike = same_api(now, table) if table["use"] == "api" else all(now.get(k) == table.get(k) for k in ("address", "model"))
    keep = ("extra",) if table["use"] == "local" else ("effort", "extra")     # local() has already checked effort against this server
    out = {**{k: was[k] for k in ("rules", *(keep if alike else ())) if k in was}, **table}
    if alike and not table.get("model", "").startswith(OWN):          # of its own copies in Ollama this program knows both better
        out.update({k: was[k] for k in ("sees", "context") if k in was and not (k == "sees" and k in table and table["use"] == "api")})        # what he just said about pictures counts
    return out


def uses():
    s = parts.read()
    out = {s[r]["use"] for r in ("brain", "thinker")} & {"claude", "chatgpt"}
    out |= {"home"} if any(s[r]["use"] == "local" and parts.at_home(s[r]) for r in ("brain", "thinker")) else set()             # a model shares this PC's card
    return out | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set()) | ({"ears"} if s["voice"]["use"] != "none" and s["ears"]["use"] != "off" else set())


def unused(a, brain, asks):
    """What he named and this brain has no use for is said, never dropped without a word. asks: he has just chosen the brain from the list, so that goes on."""
    mine = parts.near(base(a.address)) if a.address else not belongs(a.key)          # a key of a known service never goes to a program that he did not name, and none leaves his own network this way
    left = [what for value, what in ((a.address, "-Address"), (a.key, "-Key"), (a.maker, "-Maker")) if value and (brain in ("claude", "chatgpt") or brain == "local" and (what == "-Maker" or what == "-Key" and not mine))]
    if not left:
        return
    text = f"{' and '.join(left)} {'has' if len(left) == 1 else 'have'} no use with {dict(claude='your Claude plan', chatgpt='your ChatGPT plan', local='a model of your own')[brain]}"
    if asks:
        return print(f"    {text}, so that is left out")
    stop(f"{text}. Use it with -Brain api, for a service with a key" + (", or with -Brain local, for a model on your own PC or network." if left == ["-Address"] else "."))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in "brain voice model address key maker ears".split():
        p.add_argument("--" + n, default="", choices=dict(brain=["", *parts.BRAINS], voice=["", "chatgpt", "local", "none"], ears=["", "gpu", "cpu"]).get(n))
    p.add_argument("--speaker", default="", choices=["", *SPEAKERS])
    p.add_argument("--welcome", action="store_true", help="Show the first-install account picker")
    for n in ("yes", "uses", "servers", "device", "languages"):
        p.add_argument("--" + n, action="store_true")
    a = p.parse_args()
    if a.uses:
        return print(*sorted(uses()))
    if a.ears:
        return ears(a.ears, a.device, a.languages)
    if a.speaker:
        return speaker(a.speaker, a.yes)
    if a.servers:
        return print("\n".join(f"{n}  {at}  {'it wants a key' if isinstance(have, Locked) else ', '.join(have) or 'no models yet'}" for n, at, have in servers()) or "No model server answers on this PC.")
    try:
        return setup(a)
    except parts.AddressConflict as e:
        stop(str(e))


def preset(provider):
    """Bind new installer choices to the provider's own endpoint and variable."""
    address = dict(SERVICES, OPENAI="https://api.openai.com/v1", ANTHROPIC="")[provider]
    table = dict(use="api", maker="anthropic" if provider == "ANTHROPIC" else "openai", key=provider + "_API_KEY")
    if address:
        table["address"] = address
    elif asked_at(table) != "https://api.anthropic.com/v1":
        raise ValueError("Custom Anthropic endpoint. Use advanced setup to check it.")
    return table


def display_name(m):
    """Name only a known API endpoint. A variable name alone can point to another service."""
    if m["use"] != "api":
        return ""
    at = asked_at(m)
    known = dict(SERVICES, OPENAI="https://api.openai.com/v1", ANTHROPIC="https://api.anthropic.com/v1")
    return next((LABELS.get(code, code.title()) for code, address in known.items() if at == address), "")


def display_routes(setup):
    """Disambiguate the same model offered through different services on the setup and settings screens."""
    told = parts.told(setup)
    for role in ("brain", "thinker"):
        if name := display_name(setup[role]):
            told[role] += f" ({name})"
    return told


def routes():
    """Say which billing rule was saved, without guessing how Claude Code is signed in."""
    setup = parts.read()
    told = display_routes(setup)
    for role in ("brain", "thinker"):
        model = setup[role]
        if model["use"] == "claude":
            billing = "Claude subscription only" if model.get("plan_only") else "Claude Code settings (may bill a key or use a custom provider)"
            told[role] = f"{parts.called(model['model'])}, {billing}"
    return told


def setup(a):
    original = setup_snapshot()
    if a.brain in ("", "api"):
        parts.check_address(a.maker, a.address)     # before even looking for keys on this PC
    had = before()
    if a.yes and not had and not (a.brain and a.voice):
        parts.read()                           # a broken file cannot tell us what he wanted to keep
    restricted = set() if had else refusals(original)
    was = had.get("brain") or {}
    source, spoke = was.get("use", "claude"), had.get("voice", {}).get("use", "chatgpt")
    more = a.model or a.address or a.key or a.maker         # something else about the brain
    if parts.FILE.is_file() and not (a.brain or a.voice or more) and (had or a.yes):
        told = routes()                     # with a mistake in it, this stops and says which
        if choose("It is set up already.", [(True, f"Leave it as it is: {told['brain']}; hard questions: {told['thinker']}; voice: {told['voice']}"), (False, "Choose again")], a.yes):
            return print("    data/setup.toml stays as it is")
    asked = not a.brain and not (had and (a.voice or more))
    talk = not a.voice and (asked or bool(a.brain) or not had)              # is the voice a question as well?
    first = (getattr(a, "welcome", False) and not (a.yes or had or more or a.voice or a.brain)
             and not parts.FILE.exists() and sys.stdin.isatty())
    if (asked or talk) and not a.yes:
        print("\n    Looking at what is on this PC already. That takes a few seconds", flush=True)
        found = look(asked, welcome=True) if first else look(asked)
    chosen = picked = replies = verify = None
    if first:
        import welcome
        choice = welcome.choose(found)
        if choice is None:
            stop("Setup cancelled. Nothing was saved.")
        if choice != "manual":
            a = argparse.Namespace(**vars(a))
            a.brain, a.model, hard, a.voice, checks = choice
            verify = lambda: welcome.problem(choice[0], choice[3], checks)
            if why := verify():
                stop(why)
            if a.brain in (*SERVICES, "ANTHROPIC", "OPENAI"):
                picked = dict(preset(a.brain), model=a.model)
                chosen = dict(same_api_model=True)    # never pin a second copy of the API route
                a.brain = "api"
            else:
                chosen = dict(use=a.brain, model=hard) if hard and hard != parts.MODELS[a.brain][1] else {}
            if a.voice == "grok":
                a.voice = "local"
                replies = dict(use="local", engine="server", address=SERVICES["XAI"], key="XAI_API_KEY", speaker="eve")
    named = dict(vars(a), back=asked and not a.yes)
    a = argparse.Namespace(**named)
    while True:
        brain = a.brain or (source if not asked else "claude" if a.yes else choose("Who should do the thinking?", thinking(found, source if had else ""), False))
        itself(a, brain)
        a.address = placed(a.address) if brain == "api" else a.address
        unused(a, brain, asked and not a.yes)
        current = parts.read() if had and brain == source else None
        now = current["brain"] if current else None            # the same source: what he does not name about it stays
        if now and brain == "api" and (more or a.yes):
            carried(a, now, was.get("model", ""))
        elif now and brain == "local" and more and not a.brain:
            a.address = a.address or was.get("address", "")
        stays = had and (brain != "local" or source == "local")                 # a model of his own is new: then the voice at home is the likelier one
        voice = a.voice or (spoke if not talk else ("local" if brain == "local" else spoke) if a.yes else choose("How do you want to talk to it?", talking(found, brain, spoke if stays else ""), False))
        same = had and not a.brain and not more and not asked                  # only the voice is new
        try:
            explicit = "effort" in was and not isinstance(was["effort"], Probed)
            previous = now if explicit or not now else {k: v for k, v in now.items() if k != "effort"}
            table = dict(was) if same else local(a, previous) if brain == "local" else (picked or api(a, now)) if brain == "api" else dict(use=brain, **(dict(model=a.model) if a.model else {}))
            break
        except Back:
            a = argparse.Namespace(**named)
    vision = brain == "local" and not same and table.get("sees") is True
    if now and not same:
        table = kept(was, now, table)
    if not same and not getattr(a, "kept_model", False):
        table = selected_model(table)
    if ("brain" in restricted or was.get("sees") is False) and not (getattr(a, "route_opt_in", False) and parts.routed(table)):
        table["sees"] = False
    if not same and (route := parts.seller_route(table)):
        print(f"    What you ask and the text of your windows go to {parts.goes(table)}. {parts.SELLER_WARNING}")
        # --yes chooses a model. Only a separate answer can newly allow pictures.
        allowed = bool(was.get("address")) and was.get("sees") is True and parts.seller_route(now) == route
        if table.get("sees") is not False:
            table["sees"] = allowed if a.yes else agreed("Send pictures of your windows to those sellers too?")
        if not table["sees"]:
            print("    Pictures stay off for this model. To allow them, set sees = true under [brain] in data/setup.toml.")
    hears = had.get("ears") or (dict(use="small") if voice == "local" else {})
    if voice == "local" and hears.get("use") == "off":
        hears = dict(hears, use="small")
    previous = had.get("thinker", {})
    thinker = previous if chosen is None else chosen
    # An inherited route must not carry an old key to the new API.
    moved = now and not same and brain == "api" and not same_api(now, table)
    reset = chosen is None and (brain != source or moved and not previous.get("use"))
    if reset:
        # The link follows the planner even through a non-API setup. No model,
        # key, endpoint or other provider settings should travel with it.
        linked = previous.get("same_api_model") and not previous.get("use")
        thinker = dict(same_api_model=True) if linked else {}
    if "thinker" in restricted or previous.get("sees") is False:
        thinker["sees"] = False
    if verify and brain == "claude":
        # The picker offered a subscription, even if Claude Code is installed later.
        table["plan_only"] = True
        if thinker:
            thinker["plan_only"] = True
    elif current and a.brain == "claude" and not a.yes and sys.stdin.isatty():
        # Only an explicit interactive -Brain claude may relax a saved subscription requirement.
        roles = [name for role, name in (("brain", "planning"), ("thinker", "hard questions")) if current[role].get("plan_only")]
        if roles and agreed(f"Allow Claude Code settings for {' and '.join(roles)}? This may bill a key or use a custom provider. No keeps the Claude subscription requirement."):
            for model in (table, thinker):
                if model.get("plan_only"):
                    model.pop("plan_only")
    if not same:
        thinker = unseen(table, thinker, selected=not getattr(a, "kept_model", False))
    if verify and (why := verify()):
        stop(why)
    if setup_snapshot() != original:
        stop("Your setup changed while I was checking the model. Run setup again.")
    write(dict(had, brain=table, thinker=thinker, voice=replies or dict(dict(had.get("voice", {})) if voice == spoke else {}, use=voice), ears=hears), original=original)
    if vision and table.get("sees") is False:
        print("    " + vision_note("brain"))
    if reset and previous and previous != thinker:
        print("    The thinker now uses the new brain's provider. The old settings are in data/setup.before.toml")
    told = routes()
    print(f"\n    Brain: {told['brain']}\n    Hard questions: {told['thinker']}\n    Voice: {told['voice']}\n    Kept in data/setup.toml")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except parts.Wrong as e:
        stop(str(e))
    except (KeyboardInterrupt, EOFError):
        stop("Stopped. Nothing was changed.")
