"""Chooses what TerpPilot runs on, and writes data/setup.toml. install.cmd starts it; it also works by itself.

    python src/configure.py                                   asks
    python src/configure.py --brain local --voice local       finds the model server on this PC by itself
    python src/configure.py --brain local --address http://my-server:8080/v1 --model NAME
    python src/configure.py --brain api --address https://openrouter.ai/api/v1 --key OPENROUTER_API_KEY --model NAME
    python src/configure.py --servers                         which model servers answer, and what they have

--key takes the NAME of an environment variable, never the key. An older setup.toml is kept as setup.before.toml.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

import parts

SERVERS = (("Ollama", 11434), ("LM Studio", 1234), ("llama.cpp", 8080), ("vLLM", 8000))
ROOM = 32768                    # tokens. The rules alone are about 12,000
PARAKEET = "onnx-asr>=0.13,<0.14"       # runs Parakeet on the ONNX Runtime that faster-whisper brings along
OWN = "terppilot-"              # what the copies that this program makes in Ollama are called


def get(url, send=None, wait=2):
    ask = urllib.request.Request(url, json.dumps(send).encode() if send is not None else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(ask, timeout=wait) as r:
        return json.loads(r.read() or b"{}")


def base(address):
    """What people type, as the address of an OpenAI-style service."""
    address = address if "://" in address else "http://" + address
    return address.rstrip("/") if urlsplit(address).path.strip("/") else address.rstrip("/") + "/v1"


def models(address):
    """The chat models a server has, or None if nothing answers."""
    try:
        got = get(address + "/models")
        return [m["id"] for m in got.get("data") or [] if not re.search(r"(?i)embed|rerank|whisper", m["id"])]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def servers():
    out = []
    for name, port in SERVERS:
        address = f"http://127.0.0.1:{port}/v1"
        have = models(address)
        if have is not None:
            out.append((name, address, have))
    return out


def ollama(address):
    """Is this Ollama? Then its own address, without /v1."""
    root = address.removesuffix("/v1")
    try:
        return root if "version" in get(root + "/api/version") else None
    except (OSError, ValueError):
        return None


def roomy(root, model):
    """Ollama gives a model 4,000 tokens on most cards, and silently cuts off the rest. So the model gets a second name with enough room.
    It shares the files of the first one, and takes no more space."""
    if model.startswith(OWN):
        return model
    name = OWN + re.sub(r"[^a-z0-9._-]+", "-", model.lower().removesuffix(":latest")).strip("-")
    get(root + "/api/create", dict(model=name, **{"from": model}, parameters=dict(num_ctx=ROOM), stream=False), wait=120)
    return name


def can(root, model):
    """What Ollama says about it: vision, thinking, ..."""
    try:
        return get(root + "/api/show", dict(model=model)).get("capabilities") or []
    except (OSError, ValueError):
        return []


def quick(address, model):
    """Should this model plan without thinking first? Only where that was measured to be better: Qwen 3.x of about 27B did all 22 test tasks that way,
    in half the time. Gemma 12B changed the wrong thing in 7 of 22. And only if this server really does it."""
    if not re.search(r"(?i)qwen[-_ .]?3[\W_]?\d?.*?(?<!\d)(?:2[7-9]|3[0-2])b(?!-a\d)", model):
        return False
    try:
        got = get(address + "/chat/completions", dict(model=model, messages=[dict(role="user", content="Reply with the one word: ready")], max_tokens=30, reasoning_effort="none"), wait=180)
        said = got["choices"][0]["message"]
        return "ready" in (said.get("content") or "").lower() and "<think" not in said["content"] and not (said.get("reasoning_content") or said.get("reasoning"))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False


def choose(question, choices, yes, at=0):
    """One of [(value, what to show)]."""
    if yes or len(choices) == 1:
        return choices[at][0]
    print(f"\n    {question}")
    for i, (_, text) in enumerate(choices, 1):
        print(f"      {i}  {text}")
    while True:
        said = input(f"    Number [{at + 1}]: ").strip() or str(at + 1)
        if said.isdigit() and 0 < int(said) <= len(choices):
            return choices[int(said) - 1][0]


def stop(text):
    print(f"\n    {text}")
    raise SystemExit(1)


def local(a):
    """Which model, where. Returns the [brain] table."""
    if a.address:
        address = base(a.address)
        have = models(address)
        if have is None:
            stop(f"Nothing answers at {address}. Start your model server first. docs/LOCAL.md shows how for each one.")
    else:
        found = [s for s in servers() if s[2]]
        if not found:
            stop("No model server with a model in it answers on this PC. Start Ollama, LM Studio, llama.cpp or vLLM with a model first: docs/LOCAL.md shows how.")
        address = choose("Which one?", [(s[1], f"{s[0]}, {len(s[2])} model{'s' * (len(s[2]) != 1)}") for s in found], a.yes)
        have = next(s[2] for s in found if s[1] == address)
    shown = [m for m in have if not m.startswith(OWN)] or have
    if a.model and a.model not in have and a.model + ":latest" not in have:
        stop(f"{address} has no model called {a.model}. It has: {', '.join(shown) or 'none'}")
    if not a.model and a.yes and len(shown) > 1:
        stop(f"There are several models, so say which one with -Model: {', '.join(shown)}")
    if not shown:
        stop(f"{address} answers, but has no model yet.")
    model, look, root = a.model or choose("Which model?", [(m, m) for m in shown], a.yes), [], ollama(address)
    if root:
        look = can(root, model)
        try:
            first, model = model, roomy(root, model)
            if model != first:
                print(f"    Ollama now also has {model}: the same files, with room for {ROOM:,} tokens")
        except (OSError, ValueError) as e:
            print(f"    Ollama could not make room by itself ({str(e)[:80]}). Set its context length to {ROOM} in its settings.")
    out = dict(use="local", address=address, model=model, context=ROOM, sees="vision" in look)
    if quick(address, model):
        out["effort"] = "none"
        print("    It plans without thinking first: with this model that is quicker and was more accurate too. Hard questions still get thought about")
    return out


def api(a):
    key = a.key or (input("\n    Name of the environment variable that holds your key [ANTHROPIC_API_KEY]: ").strip() if not a.yes else "") or "ANTHROPIC_API_KEY"
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{2,60}", key) or key.startswith("sk"):
        stop("That has to be the NAME of an environment variable, such as OPENROUTER_API_KEY. Never put the key itself here.")
    maker = a.maker or ("openai" if a.address or "ANTHROPIC" not in key.upper() else "anthropic")
    out = dict(use="api", maker=maker, key=key)
    if a.address:
        out["address"] = base(a.address)
    if a.model:
        out["model"] = a.model
    elif maker == "openai":
        stop("Say which model as well, with -Model.") if a.yes else out.update(model=input("    Model name: ").strip())
    return out


def write(brain, voice):
    def line(k, v):
        return f"{k} = " + (json.dumps(v, ensure_ascii=False) if isinstance(v, (str, int, bool)) else str(v))
    small = voice == "local"
    text = "\n".join(["# Written by install.cmd. setup.example.toml shows everything that can stand here.", "", "[brain]", *(line(k, v) for k, v in brain.items()), "",
                      "[voice]", line("use", voice), "", *(["[ears]", line("use", "small"), ""] if small else [])])
    parts.FILE.parent.mkdir(parents=True, exist_ok=True)
    new = parts.FILE.with_name("setup.new.toml")
    new.write_text(text, "utf-8")
    try:
        parts.read(new)                         # the program itself has to accept it
    except parts.Wrong as e:
        new.unlink()
        stop(str(e).replace("setup.new.toml", "setup.toml"))
    if parts.FILE.is_file():
        shutil.copyfile(parts.FILE, parts.FILE.with_name("setup.before.toml"))
    os.replace(new, parts.FILE)


def ears(device):
    """Downloads the speech models that the setup needs, and says in the setup which one it is."""
    s = parts.read()
    want = s["ears"]["use"]
    if device == "gpu" and want == "small":                 # only small because no card was known
        parts.FILE.write_text(parts.FILE.read_text("utf-8").replace('[ears]\nuse = "small"', '[ears]\nuse = "auto"'), "utf-8")
        want = "auto"
    names = dict(large=["distil-large-v3"], small=["small.en"], tiny=["tiny.en"], parakeet=["base.en"], off=[]).get(want) or (["distil-large-v3", "base.en"] if device == "gpu" else ["base.en"])
    if want == "off":
        names = []
    if want == "parakeet":                                  # Whisper stays for subtitles, which need a time for every word
        print("    Parakeet, about 0.7 GB", end=" ", flush=True)
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", PARAKEET], check=True)
            import onnx_asr
            from ears import Parakeet
            onnx_asr.load_model(Parakeet.NAME, quantization="int8")
            print("is here")
        except Exception as e:                              # no internet, or the download was refused
            print(f"could not be downloaded ({type(e).__name__}). Whisper is used until this works: run the same command again later")
    from faster_whisper import download_model
    for n in names:
        print(f"    {n}", end=" ", flush=True)
        try:
            download_model(n)
        except Exception as e:
            sys.exit(f"could not be downloaded ({type(e).__name__}). Check the internet connection and run the same command again.")
        print("is here")


def uses():
    s = parts.read()
    out = {s[r]["use"] for r in ("brain", "thinker")} & {"claude", "chatgpt"}
    return out | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set()) | ({"ears"} if s["voice"]["use"] != "none" and s["ears"]["use"] != "off" else set())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in "brain voice model address key maker ears".split():
        p.add_argument("--" + n, default="", choices=dict(brain=["", *parts.BRAINS], voice=["", "chatgpt", "local", "none"], ears=["", "gpu", "cpu"]).get(n))
    for n in ("yes", "uses", "servers"):
        p.add_argument("--" + n, action="store_true")
    a = p.parse_args()
    if a.uses:
        return print(*sorted(uses()))
    if a.ears:
        return ears(a.ears)
    if a.servers:
        return print("\n".join(f"{n}  {at}  {', '.join(have) or 'no models yet'}" for n, at, have in servers()) or "No model server answers on this PC.")
    if a.yes and not a.brain and parts.FILE.is_file():
        return print("    data/setup.toml stays as it is")
    brain = a.brain or choose("Who should do the thinking?", [("claude", "Your Claude plan. Best tested, fastest"), ("chatgpt", "Your ChatGPT plan"),
                              ("local", "A model on your own PC or network"), ("api", "An API key: Anthropic, OpenAI, OpenRouter and others")], a.yes)
    voice = a.voice or choose("How do you want to talk to it?", [("chatgpt", "Live voice, on your ChatGPT plan. Sounds best"), ("local", "On this PC only: Whisper hears you, Windows' own voice answers"),
                              ("none", "Typing only")], a.yes, dict(local=1).get(brain, 0))
    table = local(a) if brain == "local" else api(a) if brain == "api" else dict(use=brain, **(dict(model=a.model) if a.model else {}))
    write(table, voice)
    told = parts.told(parts.read())
    print(f"\n    Brain: {told['brain']}\n    Voice: {told['voice']}\n    Kept in data/setup.toml")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except parts.Wrong as e:
        stop(str(e))
    except (KeyboardInterrupt, EOFError):
        stop("Stopped. Nothing was changed.")
