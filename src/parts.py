"""Which parts TerpPilot runs on: the brain, the thinker, the voice, the ears and the add-ons.

It is read once, at the start, from data/setup.toml. Without that file everything is as the owner has it: Claude and ChatGPT on his own
plans, no keys. setup.example.toml shows every choice. A key itself never goes in the file, only the name of the variable that holds it.
"""
import os
import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
FILE = Path(os.environ.get("TERPPILOT_SETUP") or HERE.parent / "data" / "setup.toml")
BRAINS = ("claude", "chatgpt", "api", "local")
MODELS = dict(claude=("claude-sonnet-5-6", "claude-opus-5-6"), chatgpt=("gpt-6.2-sol", "gpt-6.3-astra"), anthropic=("claude-sonnet-5-6", "claude-opus-5-6"))      # who plans, who thinks
MIND = dict(use=str, model=str, effort=str, maker=str, address=str, key=str, context=int, sees=bool, extra=dict)
FIELDS = dict(brain=MIND, thinker=MIND, voice=dict(use=str, name=str), ears=dict(use=str, device=str), pointer=dict(use=str, address=str, model=str, key=str, extra=dict), addons=dict(use=list, leave_out=list, extra=list))
CHOICES = {("brain", "use"): BRAINS, ("thinker", "use"): BRAINS, ("brain", "maker"): ("anthropic", "openai"), ("thinker", "maker"): ("anthropic", "openai"),
           ("voice", "use"): ("chatgpt", "local", "none"), ("ears", "use"): ("auto", "large", "small", "tiny", "parakeet", "off"), ("ears", "device"): ("auto", "gpu", "cpu"), ("pointer", "use"): ("auto", "off")}


class Wrong(RuntimeError):
    """The file says something that cannot be. The text is for him."""


def read(path=None):
    path = Path(path or FILE)
    try:
        said = tomllib.loads(path.read_text("utf-8-sig"))
    except FileNotFoundError:
        said = {}
    except (OSError, ValueError) as e:
        raise Wrong(f"{path.name} cannot be read: {str(e)[:120]}")
    for table, fields in said.items():
        if table not in FIELDS or not isinstance(fields, dict):
            raise Wrong(f"{path.name}: there is no part called [{table}]. There are {', '.join(FIELDS)}")
        for name, value in fields.items():
            kind = FIELDS[table].get(name)
            if kind is None:
                raise Wrong(f"{path.name}: [{table}] has no setting called {name}. It has {', '.join(FIELDS[table])}")
            if type(value) is not kind:
                raise Wrong(f"{path.name}: {name} in [{table}] should be {dict(str='text in quotes', int='a number', bool='true or false', list='a list', dict='a table')[kind.__name__]}")
            choices = CHOICES.get((table, name))
            if choices and value not in choices:
                raise Wrong(f"{path.name}: {name} in [{table}] can be {', '.join(choices)}, not {value}")
    out = {t: dict(said.get(t, {})) for t in FIELDS}
    out["brain"] = mind(out["brain"], 0, path)
    out["thinker"] = mind(out["thinker"], 1, path) if out["thinker"].get("use") else thinks(out["thinker"], out["brain"], path)
    out["pointer"] = points(out["pointer"], out["brain"], path)
    out["voice"].setdefault("use", "chatgpt")
    out["ears"].setdefault("use", "auto")
    out["ears"].setdefault("device", "auto")
    if out["voice"]["use"] == "local" and out["ears"]["use"] == "off":
        raise Wrong(f"{path.name}: the local voice needs this PC's ears, and [ears] is off")
    return out


def points(own, brain, path):
    """Who finds things by their picture. A local brain that sees does it itself; anything else only when it is named here, because it is sent pictures of his windows."""
    if own.get("use") == "off":
        return None
    if own.get("address"):
        if not own.get("model"):
            raise Wrong(f"{path.name}: say in [pointer] which model to use, as model = \"...\"")
        if own.get("key", "").startswith(("sk-", "sk_")):
            raise Wrong(f"{path.name}: that is a key itself. Put it in an environment variable, and only the variable's name here")
        return {k: own[k] for k in ("address", "model", "key", "extra") if k in own}
    return {k: brain[k] for k in ("address", "model", "extra") if k in brain} if brain["use"] == "local" and brain["sees"] else None


def thinks(own, brain, path):
    """Without a [thinker] of its own, the same source as the brain does the hard thinking too, with its stronger model where one is known."""
    source = brain.get("maker") if brain["use"] == "api" else brain["use"]
    same = {k: v for k, v in brain.items() if (k != "model" or source not in MODELS) and (k, v) != ("effort", "none")}       # planning without thinking first is one thing, a hard question another
    return mind({**same, **own}, 1, path)


def mind(m, at, path):
    """One brain, with everything filled in."""
    use = m.setdefault("use", "claude")
    if use == "api":
        m.setdefault("maker", "openai" if m.get("address") else "anthropic")
        m.setdefault("key", dict(anthropic="ANTHROPIC_API_KEY", openai="OPENAI_API_KEY")[m["maker"]])
    if use == "local":
        m.setdefault("address", "http://127.0.0.1:11434/v1")            # Ollama; LM Studio has 1234
        m.setdefault("context", 32768)
        m.setdefault("sees", False)
        m["extra"] = {"temperature": .3, **m.get("extra", {})}          # steps, not stories
    known = MODELS.get(m.get("maker") if use == "api" else use)
    if known:
        m.setdefault("model", known[at])
    if not m.get("model"):
        raise Wrong(f"{path.name}: say which model to use, as model = \"...\"")
    if use == "api" and m["key"].startswith(("sk-", "sk_")):
        raise Wrong(f"{path.name}: that is a key itself. Put it in an environment variable, and only the variable's name here")
    m.setdefault("sees", True)
    m.setdefault("effort", "low" if use != "local" else "")
    return m


NOW = None


def now():
    """The choices in force. They hold until TerpPilot starts again."""
    global NOW
    if NOW is None:
        NOW = read()
    return NOW


def called(model):
    """"claude-sonnet-5-6" the way people say it."""
    m = re.fullmatch(r"claude-([a-z]+)-(\d+)(?:-(\d+))?", model)
    if m:
        return f"Claude {m[1].title()} {m[2]}" + (f".{m[3]}" if m[3] else "")
    m = re.fullmatch(r"gpt-([\d.]+)(?:-([a-z]+))?", model)
    return f"GPT {m[1]}" + (f" {m[2].title()}" if m[2] else "") if m else model


def at_home(m):
    """Does this model run on this PC itself, not just on one nearby?"""
    return (urlsplit(m.get("address", "")).hostname or "") in ("127.0.0.1", "localhost", "::1")


def told(setup=None, whose="your"):
    """The parts in plain words: for the settings page, and for the voice when he asks what it runs on."""
    s = setup or now()

    def one(m):
        where = dict(claude=f"on {whose} Claude plan", chatgpt=f"on {whose} ChatGPT plan", api=f"with {whose} own key").get(m["use"]) or (
            f"on {whose} own PC" if at_home(m) else f"on {whose} own network")
        return f"{called(m['model'])}, {where}"
    return dict(brain=one(s["brain"]), thinker=one(s["thinker"]),
                voice=dict(chatgpt=f"ChatGPT live voice, on {whose} plan", local=f"speech on {whose} own PC", none="off, typing only")[s["voice"]["use"]],
                ears=dict(auto="the best this PC can run", large="the large model", small="the small model", tiny="the smallest model", parakeet="Parakeet, on the processor", off="off")[s["ears"]["use"]])


def about(setup=None):
    """For questions about TerpPilot itself. Without it, the planner said it could not confirm that TerpPilot works with local models."""
    t = told(setup, "their")
    return ("\n\nAbout yourself, only for when somebody asks: TerpPilot, called Terp, is a free voice assistant for Windows by OnlyTerp, open source under Apache 2.0, at github.com/OnlyTerp/TerpPilot. "
            "Its brain can be a Claude plan, a ChatGPT plan, any model with an API key, or a local model through Ollama, LM Studio, llama.cpp or vLLM. Its voice can be ChatGPT's or one on the PC itself. With both local, nothing leaves the PC. "
            "It works in apps and browsers in the background, draws on the screen, messages other AI agents and runs its own, and other agents can use it through MCP. It asks before it sends, posts, buys or deletes. "
            f"This copy runs on: planning {t['brain']}; hard thinking {t['thinker']}; voice {t['voice']}.")


def reaches(setup=None):
    """Everything outside this program that has to be there: (what to call it, host, port)."""
    s, out = setup or now(), []
    for m in (s["brain"], s["thinker"]):
        if m["use"] == "chatgpt":
            out.append(("ChatGPT", "chatgpt.com", 443))
        elif m["use"] == "claude" or m.get("maker") == "anthropic":
            out.append(("Claude", "api.anthropic.com", 443))
        else:
            u = urlsplit(m.get("address") or "https://api.openai.com")
            port = u.port or (443 if u.scheme == "https" else 80)
            out.append((f"{u.hostname}:{port}" if m["use"] == "local" else u.hostname, u.hostname, port))
    if s["voice"]["use"] == "chatgpt":
        out.append(("ChatGPT", "chatgpt.com", 443))
    return list(dict.fromkeys(out))


def addons(names, setup=None):
    """Which of these add-ons are wanted."""
    s = setup or now()
    only, out = s["addons"].get("use"), s["addons"].get("leave_out", [])
    if "claude" not in (s["brain"]["use"], s["thinker"]["use"]) and not only:
        out = out + ["workers"]                 # its agents are Claude's own
    return [n for n in names if (not only or n in only) and n not in out]
