"""Which parts TerpPilot runs on: the brain, the thinker, the voice, the ears and the add-ons.

It is read once, at the start, from data/setup.toml. Without that file everything is as the owner has it: Claude and ChatGPT on his own
plans, no keys. setup.example.toml shows every choice. A key itself never goes in the file, only the name of the variable that holds it.
"""
import http.client
import ipaddress
import math
import os
import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

import silent

HERE = Path(__file__).resolve().parent
FILE = Path(os.environ.get("TERPPILOT_SETUP") or HERE.parent / "data" / "setup.toml")
BRAINS = ("claude", "chatgpt", "api", "local")
MODELS = dict(claude=("claude-sonnet-5-6", "claude-opus-5-6"), chatgpt=("gpt-6.2-sol", "gpt-6.3-astra"), anthropic=("claude-sonnet-5-6", "claude-opus-5-6"))      # who plans, who thinks
MIND = dict(use=str, model=str, effort=str, maker=str, address=str, key=str, context=int, sees=bool, rules=str, extra=dict, plan_only=bool)
FIELDS = dict(brain=MIND, thinker=dict(MIND, same_api_model=bool), spare=MIND, voice=dict(use=str, name=str, engine=str, speed=int, loud=int, address=str, model=str, speaker=str, spare=bool, key=str), ears=dict(use=str, device=str, address=str, model=str, key=str, names_at=str), addons=dict(use=list, leave_out=list, extra=list))
SERVER = ("command", "args", "keys")
CHOICES = {("brain", "rules"): ("auto", "short", "full"), ("brain", "use"): BRAINS, ("thinker", "use"): BRAINS, ("spare", "use"): BRAINS, ("brain", "maker"): ("anthropic", "openai"), ("thinker", "maker"): ("anthropic", "openai"), ("spare", "maker"): ("anthropic", "openai"),
           ("voice", "use"): ("chatgpt", "local", "none"), ("voice", "engine"): ("auto", "windows", "kokoro", "piper", "server"), ("ears", "use"): ("auto", "elevenlabs", "large", "small", "tiny", "server", "off"), ("ears", "device"): ("auto", "gpu", "cpu")}

HELPS = dict(claude="claude-haiku-5-5", anthropic="claude-haiku-5-5")       # the usual model of a [helper], where one is known
FIELDS["helper"] = MIND
CHOICES |= {("helper", k): v for (table, k), v in CHOICES.items() if table == "thinker"}
LENT = "tidying up what you dictate, summing up a page, a document or a video, finding a place in one, the weather in your language, what your live chat is about"      # what a helper does, see helper.py


def version():
    """Which TerpPilot this is. The file VERSION is the one place that says so, and CHANGELOG.md tells what is new in it."""
    for at in HERE, HERE.parent:            # the public version keeps the program in src/, below it
        if (at / "VERSION").is_file():
            return (at / "VERSION").read_text("utf-8").strip()
    return "unknown"


def stopped(e):
    """Did Windows' app control or security software keep a program or a library from starting? That is theirs to decide: it is said, and never worked around.
    225, 226: a scanner took it for a virus. 1260: a rule of whoever manages the PC. 4551: Smart App Control and the like. Python passes on only the words when a library does not load, and those are in Windows' language."""
    import ctypes
    codes = 225, 226, 1260, 4551
    return getattr(e, "winerror", None) in codes or isinstance(e, ImportError) and any(len(x) > 20 and x.rstrip(" .") in str(e) for x in map(ctypes.FormatError, codes))


def trusted():
    """What a connection to the internet is checked against. The libraries behind a key trust only a list of their own. Virus scanners and companies that look into connections sign them anew,
    with a certificate that they put into Windows: what Windows trusts counts as well, as in every browser. Each certificate is checked as strictly as before."""
    import httpx
    trust = httpx.create_ssl_context()
    try:
        trust.load_default_certs()
    except (OSError, ValueError):               # one that is broken in there spoils all of them. Then it is their own list, as before
        pass
    return trust


def unsealed(e, name="the service", own=False):
    """Something answers, but not as `name` would: what to do about that, or "" when it was something else. The words are those of Claude Code, Codex and Python. own: a server of his, with no Wi-Fi page or filter before it."""
    said, seen = "" if isinstance(e, BaseException) else str(e), set()
    while isinstance(e, BaseException) and id(e) not in seen:           # the libraries wrap it several times
        seen.add(id(e))
        said, e = f"{said} {e}", e.__cause__ or e.__context__
    if re.search(r"(?i)certificate:? (?:certificate )?(?:is )?(?:not yet valid|not valid yet|NotValidYet|(?:has )?expired)|CERT_(?:NOT_YET_VALID|HAS_EXPIRED)", said):
        return f"The secure connection to {name} fails. The date or time of this PC may be wrong: look in Windows Settings, Time and language."
    if re.search(r"(?i)self[- ]signed certificate|CERTIFICATE_VERIFY_FAILED|certificate verif|invalid peer certificate|SELF_SIGNED_CERT|UNABLE_TO_(?:GET_ISSUER|VERIFY)|unable to (?:get local issuer|verify the first) certificate|does not match certificate's altnames|hostname mismatch|sign in to network or proxy", said):
        return f"This PC does not trust the certificate of {name}." if own else \
            f"Something else answers in place of {name}. If this Wi-Fi has a sign-in page, sign in there first. If not, Windows does not trust a filter or virus scanner on the way."
    return ""


class Wrong(RuntimeError):
    """The file says something that cannot be. The text is for him."""


class AddressConflict(Wrong):
    """Setup must not discard this file and silently choose another destination."""


def check_address(maker, address):
    if maker == "anthropic" and address:
        raise AddressConflict('Maker "anthropic" does not support a custom address (-Address). '
                              'Use maker "openai" only for a gateway that speaks the OpenAI protocol. '
                              'For Anthropic, remove the address and check ANTHROPIC_BASE_URL.')


def read(path=None, said=None):
    """said: what would be in the file, to find out whether it is right before it is."""
    path = Path(path or FILE)
    try:
        said = tomllib.loads(path.read_text("utf-8-sig")) if said is None else said
    except FileNotFoundError:
        said = {}
    except (OSError, ValueError) as e:
        raise Wrong(f"{path.name} cannot be read: {str(e)[:120]}")
    except RecursionError:
        raise Wrong(f"{path.name} cannot be read: it has too many brackets inside each other")
    for table, fields in said.items():
        if table == "servers":
            servers(fields, path)
            continue
        if table == "options":
            options(fields, path)
            continue
        if table not in FIELDS or not isinstance(fields, dict):
            raise Wrong(f"{path.name}: there is no part called [{table}]. There are {', '.join([*FIELDS, 'servers.NAME', 'options.NAME'])}")
        for name, value in fields.items():
            kind = FIELDS[table].get(name)
            if kind is None:
                raise Wrong(f"{path.name}: [{table}] has no setting called {name}. It has {', '.join(FIELDS[table])}")
            if type(value) is not kind:
                raise Wrong(f"{path.name}: {name} in [{table}] should be {dict(str='text in quotes', int='a number', bool='true or false', list='a list', dict='a table')[kind.__name__]}")
            if table == "addons" and not all(isinstance(x, str) for x in value):
                raise Wrong(f"{path.name}: {name} in [addons] should be a list of names in quotes")
            choices = CHOICES.get((table, name))
            if choices and value not in choices:
                raise Wrong(f"{path.name}: {name} in [{table}] can be {', '.join(choices)}, not {value}")
    out = {t: dict(said.get(t, {})) for t in [*FIELDS, "servers", "options"]}
    out["brain"] = mind(out["brain"], 0, path)
    # The picker offered one API model, even for providers with a stronger default.
    # Resolve it from the current brain. An explicit thinker always wins.
    thinker = out["thinker"]
    if thinker.pop("same_api_model", False) and not thinker.get("use") and out["brain"]["use"] == "api":
        thinker.setdefault("model", out["brain"]["model"])
    out["thinker"] = mind(thinker, 1, path) if thinker.get("use") else thinks(thinker, out["brain"], path)
    out["helper"] = helps(out["helper"], path)
    if out["spare"]:                            # only ever what he wrote there himself: see spare.py
        if not out["spare"].get("use"):
            raise Wrong(f"{path.name}: say what the [spare] is, as use = \"local\", \"claude\", \"chatgpt\" or \"api\"")
        out["spare"] = mind(out["spare"], 0, path)
    out["voice"].setdefault("use", "chatgpt")
    out["ears"].setdefault("use", "auto")
    out["ears"].setdefault("device", "auto")
    if not 50 <= out["voice"].get("speed", 100) <= 300:
        raise Wrong(f"{path.name}: speed in [voice] can be 50 to 300 percent, not {out['voice']['speed']}")
    if not 20 <= out["voice"].get("loud", 100) <= 250:
        raise Wrong(f"{path.name}: loud in [voice] can be 20 to 250 percent, not {out['voice']['loud']}")
    if out["voice"]["use"] == "local" and out["ears"]["use"] == "off":
        raise Wrong(f"{path.name}: the local voice needs this PC's ears, and [ears] is off")
    for table, field in (("ears", "use"), ("voice", "engine")):
        key = out[table].get("key")
        if key is not None and (not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", key) or is_key(key)):
            raise Wrong(f"{path.name}: key in [{table}] is the name of an environment variable, never the key itself")
        if out[table].get(field) == "server" and not web(out[table].get("address", "")):
            raise Wrong(f"{path.name}: say where the speech server for [{table}] is, as address = \"http://other-pc:8000/v1\"")
    return out


def web(address):
    """Could a server be there?"""
    try:
        u = urlsplit(address)
        return u.scheme in ("http", "https") and bool((u.hostname or "").encode("idna")) and (u.port is None or u.port > 0) and u.username is None and not u.query and not u.fragment
    except ValueError:                          # a port or a name that cannot be
        return False


# "hf_token_for_terppilot", "MYCOMPANYOPENROUTERKEY2026": a name says what it is, and has its digits in one place at most. The first word can be how a key begins.
CALLED = re.compile(r"(?i)^(?!sk[-_])(?=(?:[a-z]+[-_])(?:[a-z\d]+[-_])*(?:key|token|secret|api)\d{0,8}(?:[-_]|$)|[a-z\d]*(?:key|token|secret))[a-z_-]*\d{0,8}[a-z_-]*$")


def is_key(text):
    """Is this a key itself, where the name of the variable that holds it belongs? By how the known ones begin, or by a long run of letters and digits. What Windows has a variable of that name for is a name."""
    if text in os.environ or CALLED.search(text):
        return False
    return len(text) >= 20 and "-" in text or bool(re.match(r"sk[-_]|(?:AIza|AQ\.)(?=.{16})|(?:[gprw]sk|pk|xai|hf|gh[pousr]|github_pat|xox[a-z]|glpat|ntn|secret)_?-?(?=.{16})[\w-]*[a-z\d]$", text)
                                           or any(re.search(r"\d", run) and re.search(r"[A-Za-z]", run) for run in re.findall(r"[A-Za-z\d]{20,}", text)))


def servers(said, path):
    """Other people's MCP servers, see servers.py."""
    for name, s in said.items() if isinstance(said, dict) else [("", None)]:
        if not isinstance(s, dict) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,23}", name):
            raise Wrong(f"{path.name}: a server is a part of its own, called [servers.NAME], with NAME in small letters")
        if odd := next((k for k in s if k not in SERVER), None):
            raise Wrong(f"{path.name}: [servers.{name}] has no setting called {odd}. It has {', '.join(SERVER)}")
        if not isinstance(s.get("command"), str) or not s["command"].strip():
            raise Wrong(f"{path.name}: [servers.{name}] does not say its command")
        if any(not isinstance(s.get(k, []), list) or not all(isinstance(x, str) for x in s.get(k, [])) for k in ("args", "keys")):
            raise Wrong(f"{path.name}: args and keys in [servers.{name}] should be lists of texts in quotes")
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", k) or is_key(k) for k in s.get("keys", [])):
            raise Wrong(f"{path.name}: keys in [servers.{name}] are names of environment variables, never a key itself")


SHAPE = re.compile(r"(?:sk|pk|rk|gsk|csk|hf|xai|pplx|nvapi|r8|fw|tgp|gh[pousr]|github_pat|glpat)[-_](?=[\w-]*\d)[\w-]{12,}|AIza[\w-]{20,}|AQ\.[\w-]{12,}|A(?:KIA|SIA)[A-Z\d]{16}|eyJ[\w.-]{16,}")       # how the keys of the known services begin


def as_meant(value):
    """A key as it was meant: many are copied with quotes or the end of the line."""
    return str(value).strip(" \t\r\n\"'\u201c\u201d")


def looked_up(name=""):
    """What Windows itself has in this variable, for him or for the whole PC. Without a name: what his own variables are called."""
    if os.environ.get("TERPPILOT_LAB"):
        # A private lab profile still shares the signed-in user's registry.
        return "" if name else []
    import winreg
    return from_registry(winreg, name)


def from_registry(winreg, name):
    out = []
    for root, at in ((winreg.HKEY_CURRENT_USER, "Environment"), (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, at) as k:
                if name and (found := as_meant(winreg.QueryValueEx(k, name)[0])):
                    return found
                while not name:
                    out.append(winreg.EnumValue(k, len(out))[0])
        except OSError:                         # no such variable, or the end of the list
            pass
        if not name:
            return out
    return ""


def key(name, fresh=False):
    """The key in this variable, or "". A program that runs is not told what he sets in Windows meanwhile, so it is looked up there: nobody has to start anything again.
    fresh: Windows comes first, because he has just put another one there. It is only for the service: it is never shown, written down or logged."""
    had = os.environ.get(name, "")
    value = (fresh or not had.strip()) and looked_up(name) or had
    value = as_meant(value)
    if value and value != had:
        os.environ[name] = value
    return value


def has(name):
    """Is there a key in this variable, here or in Windows by now? Only looked at. key() takes it over into this program, and what it starts from then on has it too: Claude Code would go on at that key's cost."""
    return bool(as_meant(os.environ.get(name, "")) or looked_up(name))


def variables():
    """Windows' own window for his environment variables, where he puts a key in himself. The program behind it, or None."""
    import subprocess
    try:
        return subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "rundll32.exe"), "sysdm.cpl,EditEnvironmentVariables"])
    except OSError:
        return None


def options(said, path):
    """What the user set for add-ons that others wrote. Only its shape: which options there are, the add-on says itself, see options.py."""
    plain = lambda v: isinstance(v, (str, bool, int)) or isinstance(v, float) and math.isfinite(v)
    for name, own in said.items() if isinstance(said, dict) else [("", None)]:
        if not isinstance(own, dict) or not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
            raise Wrong(f"{path.name}: what you set for an add-on is a part of its own, called [options.NAME], with the add-on's name in small letters")
        if odd := next((k for k, v in own.items() if not plain(v) and not (isinstance(v, list) and all(isinstance(x, str) for x in v))), None):
            raise Wrong(f"{path.name}: {odd} in [options.{name}] should be a text in quotes, a number, true or false, or a list of texts in quotes")


def thinks(own, brain, path):
    """Without a [thinker] of its own, the same source as the brain does the hard thinking too, with its stronger model where one is known."""
    source = brain.get("maker") if brain["use"] == "api" else brain["use"]
    same = {k: v for k, v in brain.items() if (k != "model" or source not in MODELS) and (k, v) != ("effort", "none")}       # planning without thinking first is one thing, a hard question another
    if brain["use"] == "local" and own.get("address", brain["address"]) != brain["address"]:
        same.pop("key", None)                  # the key of one server of his is not for another one
    out = mind({**same, **own}, 1, path)
    if "sees" not in own and picture_route(out) != picture_route(brain):
        out["sees"] = False                    # the planner's permission is for its own route only
    return out


def helps(m, path):
    """The [helper], or nothing: only one who writes what it runs on has one."""
    if not m:
        return {}
    if not m.get("use"):
        raise Wrong(f"{path.name}: say what the [helper] runs on, as use = \"local\". It can be {', '.join(BRAINS)}")
    kind = m["use"] if m["use"] != "api" else m.get("maker") or ("openai" if m.get("address") else "anthropic")
    if kind not in HELPS and not m.get("model"):       # its usual model would be the one that plans, and that helps nobody
        raise Wrong(f"{path.name}: say which model the [helper] is, as model = \"...\"")
    return mind({**(dict(model=HELPS[kind]) if kind in HELPS else {}), **m}, 0, path)


def mind(m, at, path):
    """One brain, with everything filled in."""
    use = m.setdefault("use", "claude")
    if m.get("plan_only") and use != "claude":
        raise Wrong(f'{path.name}: plan_only = true requires use = "claude"')
    if use == "api":
        m.setdefault("maker", "openai" if m.get("address") else "anthropic")
        check_address(m["maker"], m.get("address"))
        m.setdefault("key", dict(anthropic="ANTHROPIC_API_KEY", openai="OPENAI_API_KEY")[m["maker"]])
    if use == "local":
        m.setdefault("address", "http://127.0.0.1:11434/v1")            # Ollama; LM Studio has 1234
        m.setdefault("context", 32768)
        m.setdefault("sees", False)
        m["extra"] = {"temperature": .3, **m.get("extra", {})}          # steps, not stories
        if m.get("key") and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", m["key"]) and not is_key(m["key"]):
            raise Wrong(f"{path.name}: key is the name of an environment variable, never the key itself")
    if use in ("api", "local") and m.get("address") and not web(re.sub(r"(?<=://)[^/?#@]*@", "", m["address"])):       # a name and password for a server behind a gate may stand in it. Without http:// in front, the name of the PC is lost, and "None:80 cannot be reached" helps nobody
        raise Wrong(f"{path.name}: {m['address']} is no address of a model. It looks like address = \"http://127.0.0.1:1234/v1\"")
    known = MODELS.get(m.get("maker") if use == "api" else use)
    if known:
        m.setdefault("model", known[at])
    if not m.get("model"):
        raise Wrong(f"{path.name}: say which model to use, as model = \"...\"")
    if is_key(m.get("key", "")):
        raise Wrong(f"{path.name}: that is a key itself. Put it in an environment variable, and only the variable's name here")
    m.setdefault("sees", not seller_route(m))
    m.setdefault("effort", "low" if use != "local" else "")
    return m


NOW = None


def now():
    """The choices in force. They hold until he chooses others on the settings page, see choices.py, or changes the file and starts again."""
    global NOW
    if NOW is None:
        NOW = read()
    return NOW


def shown():
    """For the windows. They have to open when the file is wrong as well, to say so. Nothing is started from this."""
    try:
        return now()
    except Wrong:
        return read(said={})


def called(model):
    """"claude-sonnet-5-6" the way people say it."""
    m = re.fullmatch(r"claude-([a-z]+)-(\d+)(?:-(\d+))?", model)
    if m:
        return f"Claude {m[1].title()} {m[2]}" + (f".{m[3]}" if m[3] else "")
    m = re.fullmatch(r"gpt-([\d.]+)(?:-([a-z]+))?", model)
    return f"GPT {m[1]}" + (f" {m[2].title()}" if m[2] else "") if m else model


def cloud(m):
    """Ollama lists models that run on its own servers beside the ones on this PC, at the same address. Only the name tells them apart."""
    return m["use"] == "local" and bool(re.search(r"(?i)[:-]cloud$", m.get("model", "")))


def here(host):
    return host in ("127.0.0.1", "localhost", "::1")


LESS = ((r"qwen[-_ .]?3[\W_]?\d?.*?(?<!\d)(?:2[7-9]|3[0-2])b(?!-a\d)", "none"),              # Qwen 3.x of about 27B did all 22 test tasks that way, in half the time. Gemma 12B changed the wrong thing in 7 of 22
        (r"glimmer[-_ .]?1[-_ .]5(?!\d)(?!.*?(?<![\da-z.])(?!30b)[\d.]+b(?![a-z]))", "low"),
        (r"qwen[-_ .]?4(?!\d).*?(?<!\d)35b", "low"),
        (r"inkling[-_ .]?2(?!\d).*?mini", "low"))


def light(model):
    """How much this model at home should think before it plans: "none", "low", or "" for its usual amount. Only where less was measured to be quicker and as good, see docs/MODELS.md."""
    return next((effort for how, effort in LESS if re.search(rf"(?i){how}", str(model))), "")


def less(model, ask):
    """The same, once its server has shown that it takes it. ask: sends one question there and gives the answer."""
    if not (effort := light(model)):
        return ""
    try:
        said = ask(dict(model=model, messages=[dict(role="user", content="Reply with the one word: ready")], max_tokens=30 if effort == "none" else 400, reasoning_effort=effort))["choices"][0]["message"]
        text = said.get("content") or ""
        return effort if re.fullmatch(r"ready[.!]?", text.strip(), re.I) and (effort != "none" or not (said.get("reasoning_content") or said.get("reasoning"))) else ""
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError, http.client.HTTPException):
        return ""


def at_home(m):
    """Does this model run on this PC itself, not just on one nearby?"""
    return here(urlsplit(m.get("address", "")).hostname or "")


def beside(host):
    """Is it this PC, or one in his own network, by its number or its name? No proxy is asked for such a one: a company's cannot reach it, and it is nobody's business there."""
    import ipaddress
    host = provider_host(host)
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return "." not in host or host.endswith((".local", ".lan", ".home.arpa"))


def near(address):
    """Is this on this PC or in the home network? By a name without a dot or one that only a network of its own has, or by an address that the internet does not lead to."""
    try:
        host = provider_host(urlsplit(address if "://" in address else "//" + address).hostname)
    except ValueError:
        return False
    try:
        ip = ipaddress.ip_address(host.partition("%")[0])
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10")         # the last ones are Tailscale's
    except ValueError:
        return bool(host) and "." not in host and not re.fullmatch(r"\d+|0x[\da-f]+", host) or bool(re.search(r"\.(?:local|lan|home|internal|intranet|corp|localdomain|home\.arpa|fritz\.box|ts\.net)$", host))


def full(address):
    """An address the way people type it, with how it is reached in front. Out on the internet that is never without encryption by itself."""
    address = address.strip()
    return address if "://" in address else ("http://" if near(address) else "https://") + address


def bare(m):
    """To whom a key, and all that is asked with it, goes without encryption: a service outside the home whose address begins with http://. A gateway at home is his own business."""
    address = redirected(m)[1] or (m.get("address", "") if m.get("maker") != "anthropic" else "") if m["use"] == "api" or m["use"] == "local" and m.get("key") else ""
    return (urlsplit(address).hostname or "") if address.lower().startswith("http://") and not near(address) else ""


BARE = "Your key and all you ask go there without encryption, so anybody on the way can read them. Its address begins with http://: if the service has one with https://, use that."


def stays(setup=None):
    """Is every part on this PC? Then nothing it does may reach out."""
    s = setup or now()
    return not s.get("away") and not any(goes(s[role]) for role in ("brain", "thinker", "helper", "spare") if s.get(role)) and s["voice"]["use"] != "chatgpt" and not any(served(s).values()) and "workers" not in addons(["workers"], s)       # those agents are Claude's, whatever plans here


def served(s):
    """The speech servers that are not on this PC itself, and ElevenLabs: where what he says goes, and where what it answers goes to be spoken. Empty if that stays here."""
    far = lambda table, on: urlsplit(table["address"]).hostname if on and not at_home(table) else ""
    ears = s.get("ears", {})
    return dict(ears="ElevenLabs" if ears.get("use") == "elevenlabs" else far(ears, ears.get("use") == "server"), voice=far(s["voice"], s["voice"]["use"] == "local" and s["voice"].get("engine") == "server"))


def redirected(m):
    """The variable in Windows that sends every program's requests for this service somewhere else, such as a gateway, and that address. Claude Code and the makers' libraries go by it. Mostly there is none."""
    claude = m["use"] == "claude" or m["use"] == "api" and m.get("maker") == "anthropic"
    if not claude and (m["use"] != "api" or m.get("address")):
        return "", ""
    name, usual = ("ANTHROPIC_BASE_URL", "api.anthropic.com") if claude else ("OPENAI_BASE_URL", "api.openai.com")
    address = re.sub(r"[?#].*", "", os.environ.get(name, "").strip())       # whatever hangs on it, the requests go there
    return (name, address) if web(re.sub(r"(?<=//)[^/@]*@", "", address)) and urlsplit(address).hostname != usual else ("", "")


ROUTED, ROUTE = "TRUSTEDROUTER_API_KEY", "trustedrouter/verified"        # the one name at TrustedRouter that the settings offer: it picks a model for each question there, only at companies it has verified, and says no when none of them can take it


def provider_host(host):
    """Recognize the same DNS label with a root dot or keyboard variant."""
    return re.sub(r"[\u3002\uff0e\uff61]", ".", host or "").rstrip(".").lower()


SELLER_WARNING = 'By its own account MartLLM can pass what it gets on to sellers that it has not verified, unless "Verified providers only" is on for your key there.'


def picture_route(m):
    """Consent for a particular relay cannot follow a changed destination."""
    if routed(m):
        return m.get("address") or redirected(m)[1], m.get("key", "").upper(), ROUTE
    return seller_route(m)


def seller_route(m):
    """Which manual marketplace selection would receive pictures, including a Windows redirect."""
    if not m or m.get("use") != "api" or m.get("maker") != "openai":
        return None
    address = m.get("address") or redirected(m)[1]
    if provider_host(urlsplit(address).hostname) == "api.martllm.com":
        return address, m.get("key", "").upper(), m.get("extra", {}).get("model", m.get("model"))


def theirs(m):
    """Does this go to TrustedRouter itself, by the setup or by Windows' variable?"""
    host = urlsplit(m.get("address") or redirected(m)[1]).hostname or ""          # a dot from a Chinese or Japanese keyboard leads there as well
    return m.get("use") == "api" and m.get("maker") == "openai" and provider_host(host) == "api.trustedrouter.com"


def routed(m):
    """Is this that route, at TrustedRouter itself? Whatever stands in `extra` is sent instead of the model."""
    return (m.get("extra") or {}).get("model", m.get("model")) == ROUTE and theirs(m)


def destination(host):
    """The same recipients whether the address was given in setup or in Windows."""
    return {"api.openai.com": "OpenAI", "openrouter.ai": "OpenRouter (openrouter.ai), and through it to whoever runs the model",
            "api.aimlapi.com": "AI/ML API (aimlapi.com), and through it to whoever runs the model",
            "api.trustedrouter.com": "TrustedRouter (trustedrouter.com), and through it to whoever runs the model",
            "api.martllm.com": "MartLLM (martllm.com), and through it to an independent seller who may be able to read it"}.get(provider_host(host), host)


def goes(m):
    """Who gets to see what this model is asked. Nothing if it runs on this PC."""
    by, address = redirected(m)
    if by:
        return f"{destination(urlsplit(address).hostname)}, as {by} in Windows says"
    if cloud(m):
        return "Ollama's cloud"
    if m["use"] == "local":
        host = urlsplit(m["address"]).hostname
        return "" if at_home(m) else f"another PC of yours, {host}" if near(m["address"]) else f"{host}, which is on the internet"
    if m["use"] == "claude" or m.get("maker") == "anthropic":
        return "Anthropic"
    return destination(urlsplit(m.get("address", "")).hostname or "api.openai.com")


def lent(s):
    """What the helper changes about where his text goes, in plain words. Nothing if it changes nothing."""
    m = s.get("helper")
    if not m:
        return ""
    there, usual = goes(m), goes(s["brain"])
    if there:
        return "" if there in (usual, goes(s["thinker"])) else f" The text for small jobs goes to {there}: {LENT}."
    return f" Small jobs are done on this PC, and their text goes to {usual} only when the model here cannot do one or the text is too long for it: {LENT}." if usual else ""


def asked(setup=None):
    """Who gets what the planner is asked, the one for hard questions and the spare included."""
    s = setup or now()
    to, hard, then = goes(s["brain"]), goes(s["thinker"]), goes(s["spare"]) if s.get("spare") else ""
    out = to + (f"{', and to ' if to else ''}{hard} for a hard question" if hard and hard != to else "")
    return out + (f"{', or' if out else 'nobody, or'} to {then} while your spare model stands in" if then and then != to else "")


def leaves(setup=None):
    """What goes out of this PC with these parts, in plain words."""
    s = setup or now()
    to, live = list(dict.fromkeys(x for x in (goes(s["brain"]), goes(s["thinker"])) if x)), s["voice"]["use"] == "chatgpt"
    think, mixed = len(to), bool(to) and not (goes(s["brain"]) and goes(s["thinker"]))          # how many services plan and think; and does one of the two stay here
    claude = goes(dict(use="claude"))          # Anthropic, or the address that stands in Windows' variables
    agents = claude not in to and "workers" in addons(["workers"], s)
    if agents and to:
        to.append(claude + ", for your background agents")
    sky = " If you ask for the weather, the town goes to Open-Meteo.com." if addons(["weather"], s) else ""
    if any(goes(s[r]).startswith("MartLLM ") for r in ("brain", "thinker", "helper", "spare") if s.get(r)):          # a sentence of its own: in the list it would hide who comes behind it. Not offered anywhere, but whoever types the address in has to know
        sky += ' ' + SELLER_WARNING
    sky += " Once a day it asks GitHub for the newest version of TerpPilot, unless you turned that off, and nothing about you goes along." if addons(["renew"], s) and not stays(s) else ""           # see renew.py: with every part here it only looks when he asks
    other = s["addons"].get("extra", [])
    theirs = f" What somebody else's add-on sends is up to its author: {', '.join(other)}." if other else ""
    ran = list(s.get("servers") or {}) if "servers" in addons(["servers"], s) else []
    theirs += f" A server you connected gets what you have it look up or do, and what it sends on is up to its maker: {', '.join(ran)}." if ran else ""
    other, far = other or ran, served(s)
    small = lent(s)
    then = goes(s["spare"]) if s.get("spare") else ""
    turns = f" When {'the model on this PC does' if not think else 'one of your models does' if mixed or think > 1 else 'that does' if len(to) == 1 else 'the model that plans does'} not answer, or its limit is reached, your spare model takes over, and what is asked then goes to {then}." if then and then not in to else ""
    if turns and not to and not live and not small and not agents and not any(far.values()):
        return "As long as the model on this PC answers, " + ("TerpPilot sends nothing you say, and nothing in your windows, out of it." if other else "nothing you say, and nothing in your windows, leaves it.") + turns + " That is what you ask, the text or a picture of the window it is about, passages of your own documents when you ask about those, which windows are open, and what Terp remembers about you. Websites you open and messages you send still go out." + sky + theirs
    if not to and not live and not small and not agents and not any(far.values()):
        return ("TerpPilot sends nothing you say, and nothing in your windows, out of this PC." if other else "Nothing you say, and nothing in your windows, leaves this PC.") + " Websites you open and messages you send still do." + sky + theirs
    asked = "What you ask, the text or a picture of the window it is about, passages of your own documents when you ask about those, which windows are open, and what Terp remembers about you go to " + " and to ".join(to) + "." if to else "Planning and thinking stay on this PC" + (" as long as the model here answers." if turns else ".") + f" What you give your background agents, and the files of their jobs, go to {claude}." * agents
    asked += small
    asked += turns
    asked += "".join(f" Careful with {host}: {BARE[0].lower() + BARE[1:]}" for host in dict.fromkeys(bare(s[role]) for role in ("brain", "thinker", "helper", "spare") if s.get(role)) if host)
    mine = "What you dictate" if s["voice"]["use"] == "none" else "Your voice"
    hears = f" In a call your voice goes to ElevenLabs{', as well' if live else ''}, with up to a hundred short names from the window in front and from Your words in the settings." if s.get("ears", {}).get("use") == "elevenlabs" else \
        f" {mine} goes to your speech server, {far['ears']}{', as well' if live else ''}." if far["ears"] else " Your voice stays on this PC." if s["voice"]["use"] == "local" else ""
    if far["ears"] and s["ears"]["use"] == "server" and s["ears"].get("names_at") == s["ears"]["address"]:
        hears += " In a call short names from the window in front and from Your words go there too."
    says = f" What it says aloud goes to {'that server' if far['voice'] == far['ears'] else 'your speech server, ' + far['voice']}, to be spoken." if far["voice"] else ""
    return asked + (" During a call your voice goes to OpenAI, live from your microphone, with the title of the window in front, what Terp remembers about you and what it answers." if live else "") + hears + says + sky + theirs


def told(setup=None, whose="your"):
    """The parts in plain words: for the settings page, and for the voice when he asks what it runs on."""
    s = setup or now()

    def one(m):
        where = dict(claude=f"on {whose} Claude plan", chatgpt=f"on {whose} ChatGPT plan", api=f"with {whose} own key").get(m["use"]) or (
            "in Ollama's cloud" if cloud(m) else f"on {whose} own PC" if at_home(m) else f"on {whose} own network" if near(m["address"]) else f"at {urlsplit(m['address']).hostname}, on the internet")
        return f"{called(m['model'])}, {where}"
    server = lambda m: f"{whose} speech server, {'on this PC' if at_home(m) else 'on another PC'}" + (f": {m['model']}" if m.get("model") else "")
    return dict(brain=one(s["brain"]), thinker=one(s["thinker"]), **(dict(helper=one(s["helper"])) if s.get("helper") else {}), **(dict(spare=one(s["spare"])) if s.get("spare") else {}),
                voice=dict(chatgpt=f"ChatGPT live voice, on {whose} plan", local=server(s["voice"]) if s["voice"].get("engine") == "server" else f"speech on {whose} own PC", none="off, typing only")[s["voice"]["use"]],
                ears=server(s["ears"]) if s["ears"]["use"] == "server" else dict(auto="the best this PC can run", elevenlabs=f"ElevenLabs Scribe v3 Live, with {whose} own key", large="the large model", small="the small model", tiny="the smallest model", off="off")[s["ears"]["use"]])


def about(setup=None, short=False):
    """For questions about TerpPilot itself. Without it, the planner said it could not confirm that TerpPilot works with local models."""
    t = told(setup, "their")
    if short:
        return (f"\n\nabout: you are TerpPilot (Terp), a free, open source Windows assistant by OnlyTerp. Brain: a Claude or ChatGPT plan, an API key or a local model. "
                f"This copy: {t['brain']}; voice {t['voice']}. More: licence, all it can do.")
    small = f" small text jobs {t['helper']};" if "helper" in t else ""
    return ("\n\nAbout yourself, only for when somebody asks: TerpPilot, called Terp, is a free voice assistant for Windows by OnlyTerp, open source under Apache 2.0, at github.com/OnlyTerp/TerpPilot. "
            "Its brain can be a Claude plan, a ChatGPT plan, any model with an API key, or a local model through Ollama, LM Studio, llama.cpp or vLLM. Its voice can be ChatGPT's, one on the PC itself, or a speech server of their own, which can hear as well. With all of it on the PC, nothing leaves the PC. "
            "It works in apps and browsers in the background, draws on the screen, messages other AI agents and runs its own, and other agents can use it through MCP. It asks before it sends, posts, buys or deletes. "
            f"This copy runs on: planning {t['brain']}; hard thinking {t['thinker']};{small} voice {t['voice']}; speech recognition {t['ears']}." + takes_over(t))


def takes_over(t):
    """The spare, for whoever is told what TerpPilot runs on. t: from told()."""
    return f" When one of the models cannot be reached or its limit is reached, their spare takes over until it answers again: {t['spare']}." if "spare" in t else ""


VOICE = "ChatGPT", "chatgpt.com", 443


def where(m):
    """Where this brain is asked: (what to call it, host, port)."""
    if m["use"] == "chatgpt":
        return VOICE
    if m["use"] == "claude" or m.get("maker") == "anthropic":
        u = urlsplit(redirected(m)[1] or "https://api.anthropic.com")
        return "Claude", u.hostname, u.port or (443 if u.scheme == "https" else 80)
    u = urlsplit(m.get("address") or redirected(m)[1] or "https://api.openai.com")
    port = u.port or (443 if u.scheme == "https" else 80)
    return f"{u.hostname}:{port}" if m["use"] == "local" else u.hostname, u.hostname, port


def reaches(setup=None):
    """Everything outside this program that has to be there. Not the helper: without it the usual model does its jobs, so nobody waits for it. Not the spare: that one is only looked for when it is needed."""
    s = setup or now()
    out = [where(s["brain"]), where(s["thinker"])]
    if s["voice"]["use"] == "chatgpt" and not silent.on:
        out.append(VOICE)
    return list(dict.fromkeys(out))


def nearest(address):
    """The same address, with "localhost" as the one of its two numbers where somebody answers. Windows tries ::1 first and takes two seconds to say that nobody is there, for every new
    connection, and Ollama is only at 127.0.0.1. Nobody at either yet: the usual one."""
    import socket
    try:
        u = urlsplit(address)
        port = u.port or (443 if u.scheme == "https" else 80)
    except ValueError:
        return address
    if u.hostname != "localhost" or u.scheme == "https":        # a certificate is made out to the name
        return address
    for at in "127.0.0.1", "::1":
        try:
            socket.create_connection((at, port), .5).close()
            break
        except OSError:
            at = "127.0.0.1"
    user = u.netloc[:u.netloc.rfind("@") + 1]       # preserve original escaping
    return u._replace(netloc=user + (f"[{at}]" if ":" in at else at) + (f":{u.port}" if u.port is not None else "")).geturl()


SCRIPT, KEPT, RUN = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", {}, 3         # KEPT: what a script said, for a minute; RUN: seconds it gets


def scripted(host, port=443):
    """The proxy for this host on a PC where a script says which one (a PAC file, as many companies have it), or "". Windows fetches and runs the script itself, as it does for a browser.
    At home the company's script cannot be reached, and finding that out takes long, so nobody waits for more than a moment. This PC itself is never asked for through a proxy, whatever the script says."""
    import threading, time, winreg
    if here(host):
        return ""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, SCRIPT)
        try:
            script = str(winreg.QueryValueEx(key, "AutoConfigURL")[0] or "")
        finally:
            key.Close()
    except OSError:
        return ""
    if not script.lower().startswith(("http://", "https://")):
        return ""
    ask = script, host, port
    said, at, t = KEPT.get(ask, ("", 0, None))
    if time.monotonic() - at > 60 or not at:
        def run():
            KEPT[ask] = by_script(script, f"{'https' if port == 443 else 'http'}://{host}{'' if port in (80, 443) else f':{port}'}/"), time.monotonic(), None
        t, at = threading.Thread(target=run, daemon=True), time.monotonic()
        KEPT[ask] = said, at, t
        t.start()
    if t:                       # also for who asks meanwhile: at the start several do at once, and "no proxy" would send them where nobody answers
        t.join(max(0, at + RUN - time.monotonic()))
    return KEPT[ask][0]


def by_script(script, url):
    """Asks Windows (WinHttpGetProxyForUrl). Of several proxies the first one counts."""
    import ctypes
    from ctypes import wintypes as w

    class Options(ctypes.Structure):
        _fields_ = [("flags", w.DWORD), ("detect", w.DWORD), ("script", w.LPCWSTR), ("kept", ctypes.c_void_p), ("zero", w.DWORD), ("logon", w.BOOL)]

    class Info(ctypes.Structure):
        _fields_ = [("kind", w.DWORD), ("proxy", ctypes.c_void_p), ("bypass", ctypes.c_void_p)]
    http, k = ctypes.WinDLL("winhttp"), ctypes.WinDLL("kernel32")
    http.WinHttpOpen.restype, http.WinHttpOpen.argtypes = ctypes.c_void_p, [w.LPCWSTR, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD]
    http.WinHttpGetProxyForUrl.argtypes = [ctypes.c_void_p, w.LPCWSTR, ctypes.POINTER(Options), ctypes.POINTER(Info)]
    http.WinHttpCloseHandle.argtypes = k.GlobalFree.argtypes = [ctypes.c_void_p]
    on, got = http.WinHttpOpen("TerpPilot", 1, None, None, 0), Info()          # 1: straight there, for the script itself
    try:
        if not on or not http.WinHttpGetProxyForUrl(on, url, Options(2, 0, script, None, 0, False), got):          # 2: the script at this address. False: his Windows password is offered to nobody
            return ""
        first = re.split(r"[;\s]+", ctypes.wstring_at(got.proxy).strip())[0] if got.kind == 3 and got.proxy else ""       # 3: there is a proxy. 1: straight there
        return first and (first if "://" in first else "http://" + first)
    finally:
        [k.GlobalFree(p) for p in (got.proxy, got.bypass) if p]
        on and http.WinHttpCloseHandle(on)


def anew():
    """Nobody got through: the scripts are asked again, however short ago that was. The laptop may be in another network by now."""
    for ask, (said, _, t) in list(KEPT.items()):
        KEPT[ask] = said, 0, t


def proxy(host, port=443, kind=""):
    """The proxy on the way to this host, as an address, or "" when it goes straight there: from the variables, from Windows' settings, or from the script that stands in them."""
    import urllib.request
    if beside(host):
        return ""
    way = urllib.request.getproxies().get(kind or ("https" if port == 443 else "http"), "")
    if way:
        return "" if urllib.request.proxy_bypass(host) else way if "://" in way else "http://" + way
    return scripted(host, port)


def through():
    """For urllib's build_opener: every request goes the way that proxy() says, also after it was sent on to another host. By itself urllib does not know the script."""
    import urllib.request

    class Through(urllib.request.ProxyHandler):
        def __init__(self):
            super().__init__(dict(http="", https=""))

        def proxy_open(self, req, _, kind):
            u = urlsplit(req.full_url)
            way = proxy(u.hostname, u.port or (443 if u.scheme == "https" else 80), u.scheme)
            return super().proxy_open(req, way, kind) if way else None
    return Through()


def door(host, port):
    """Where to knock to see whether it is there: at the address itself, or at the proxy that everything has to go through on a company's PC."""
    u = urlsplit(proxy(host, port))
    return (u.hostname, u.port or 80) if u.hostname else (host, port)


def way_out(host="api.anthropic.com"):
    """The proxy that stands in Windows' settings, or that a script names there for this host, as the variables that Claude Code, Codex and others go by. Claude Code does not look into those
    settings, and behind a company's proxy or a VPN program it would reach nobody. The others know the settings, but not the script. Nothing where he set the variables himself, or when that
    proxy does not answer: a VPN that was closed leaves its address behind."""
    import socket, urllib.request
    if os.environ.get("HTTPS_PROXY") or os.environ.get("ALL_PROXY"):
        return {}
    way = urllib.request.getproxies_registry().get("https", "") or scripted(host)
    u = urlsplit(way)
    if u.scheme not in ("http", "https") or not u.hostname or urllib.request.proxy_bypass_registry(host):
        return {}
    try:
        socket.create_connection((u.hostname, u.port or 80), 1).close()
    except (OSError, ValueError):
        return {}
    return dict(HTTPS_PROXY=way, HTTP_PROXY=way, NO_PROXY=os.environ.get("NO_PROXY") or "localhost,127.0.0.1,::1")


def addons(names, setup=None):
    """Which of these add-ons are wanted."""
    s = setup or now()
    only, out = s["addons"].get("use"), s["addons"].get("leave_out", [])
    if "claude" not in (s["brain"]["use"], s["thinker"]["use"], *s.get("away", ())) and not only:         # away: his own choice, while another one stands in, see fallback.py
        out = out + ["workers"]                 # its agents are Claude's own
    if not s.get("servers"):
        out = out + ["servers"]                 # none is connected
    return [n for n in names if (not only or n in only or n == "privacy") and n not in out]
