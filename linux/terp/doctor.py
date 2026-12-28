"""Is everything here that TerpPilot needs? Every line says PASS, or FIX with what to do. NOTE is only advice.

    terppilot doctor              looks only. Costs nothing, opens nothing, never listens and presses nothing
    terppilot doctor --ask        also asks the chosen model one small question
    terppilot doctor --json       the same for a program: {"ok": ..., "checks": [{"name", "ok", "needed", "detail", "fix"}]}
    terppilot doctor --report     a short text for asking for help: the checks and what kind of PC this is, without names, folders, addresses or keys. It is sent nowhere

Ends with 0 when nothing that is needed is missing, 2 when only a sign-in is, and 1 otherwise. It needs none of the packages it looks for.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent.parent           # linux/
AGAIN = "Run terppilot setup --keep" if str(HERE).startswith("/usr/") else "Run ./install.sh --keep in TerpPilot's folder linux/"          # from a package, or from a copy of the repository
DESKS = {"x11": "X11", "sway": "Sway", "hyprland": "Hyprland", "kwin": "KDE Plasma", "gnome": "GNOME", "wlr": "another Wayland desktop", "plain": "only what the apps tell about themselves"}


def row(name: str, ok: Any, detail: Any = "", fix: str = "", needed: bool = True) -> dict[str, Any]:
    return dict(name=name, ok=bool(ok), needed=needed, detail=" ".join(str(detail).split())[:300], fix="" if ok else fix)


def run(*cmd: str, wait: float = 4) -> str:
    """What a small program prints, or "" for any reason."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=wait, stdin=subprocess.DEVNULL)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def within(seconds: float, do: Callable[[], Any]) -> Any:
    """What do() gives, or TimeoutError. A dead program on the other end holds nothing up."""
    got: list = []

    def go() -> None:
        try:
            got.append((do(), None))
        except BaseException as e:
            got.append((None, e))
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(seconds)
    if not got:
        raise TimeoutError(f"no answer within {seconds:g} s")
    if got[0][1]:
        raise got[0][1]
    return got[0][0]


def wayland() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY"))


def desktop() -> str:
    return os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("XDG_SESSION_DESKTOP") or os.environ.get("DESKTOP_SESSION") or ""


# ---- the bus ----

class Bus:
    """The user's D-Bus, with a time limit on every question."""

    def __init__(self) -> None:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def call(self, to: str, path: str, face: str, method: str, sign: str = "", *args: Any) -> Any:
        r = self.bus.call_sync(to, path, face, method, self.GLib.Variant(f"({sign})", args) if sign else None, None, self.Gio.DBusCallFlags.NONE, 3000, None)
        return r.unpack()

    def get(self, to: str, path: str, face: str, name: str) -> Any:
        return self.call(to, path, "org.freedesktop.DBus.Properties", "Get", "ss", face, name)[0]

    def owner(self, name: str) -> bool:
        return self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", "s", name)[0]


def reason(e: BaseException) -> str:
    return re.sub(r"^\S*?(?:Error|GDBus\.Error:\S+):\s*", "", " ".join((str(e) or type(e).__name__).split()))[:200]


# ---- each one gives rows. One that breaks is a row of its own and stops nothing ----

def system() -> list[dict]:
    v = sys.version_info
    out = [row("Linux", sys.platform.startswith("linux"), distribution(), "This one is only for Linux. For Windows see README.md, for a Mac mac/README.md"),
           row("Python", v >= (3, 10), platform.python_version(), "Python 3.10 or newer is needed. " + AGAIN)]
    if os.geteuid() == 0:
        out.append(row("Runs without root's rights", False, "", "Start it as yourself, without sudo: everything that it opens for you would have all rights too", needed=False))
    return out


def packages() -> list[dict]:
    """The list that install.sh goes by."""
    wants = {"all"} | ({"wayland"} if wayland() else {"x11"}) | ({"speech"} if settings().get("ears") not in ("none", "off") else set())
    if wayland() and not re.search(r"(?i)gnome|kde", desktop()):
        wants.add("wlroots")
    must, nice, have = [], [], manager()
    for when, need, probe, what, *names in listed():
        if when in wants and not there(probe):
            (must if need == "must" else nice).append((what, names[have] if have is not None and names[have] != "-" else probe.partition(":")[2]))
    out = [row("System packages", not must, "; ".join(f"{p} for {w}" for w, p in must), AGAIN + ". It shows the packages and asks first")]
    return out + [row(w[:1].upper() + w[1:], False, f"needs {p}", AGAIN + ", or do without", needed=False) for w, p in nice]


def session() -> list[dict]:
    kind = "Wayland" if wayland() else "X11" if os.environ.get("DISPLAY") else ""
    out = [row("A desktop to work in", kind, f"{desktop() or 'an unknown desktop'} on {kind}" if kind else "", "Start this in your own graphical session: not over SSH, and not in a container")]
    if kind:
        try:
            from . import desktops
            one = within(8, desktops.compositor)
            name = getattr(one, "name", "") or "plain"
            shut = getattr(one, "close", None)
            if shut:
                threading.Thread(target=shut, daemon=True).start()
        except Exception as e:
            return out + [row("Windows can be seen and moved", False, reason(e), AGAIN, needed=False)]
        gnome = wayland() and re.search(r"(?i)gnome", desktop())
        out.append(row("Windows can be seen and moved", one, f"through {DESKS.get(name, name)}" if one else DESKS["plain"], "Switch on TerpPilot's extension: " + AGAIN + ", then sign out and in again" if gnome else
                       "This desktop does not say which windows there are. TerpPilot still reads the one in front, through accessibility", needed=False))
    return out


def extension() -> list[dict]:
    """GNOME on Wayland only."""
    if not (wayland() and re.search(r"(?i)gnome", desktop())):
        return []
    try:
        from .desktops import gnome
        state = within(8, gnome.state)
        return [row("The GNOME extension", state in ("on", "locked"), {"new": "works from the next sign-in"}.get(state, state),
                    {"new": "Sign out and in again", "off": "Open the app Extensions and switch on TerpPilot", "all off": "Open the app Extensions, switch them on at the top, and TerpPilot below"}.get(state, AGAIN + ", then sign out and in again"), needed=False)]
    except Exception as e:
        return [row("The GNOME extension", False, reason(e), AGAIN + ", then sign out and in again", needed=False)]


def reading() -> list[dict]:
    """AT-SPI: in a program of its own, because the library can hang or end the whole program when the desktop is broken."""
    look = """import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi
Atspi.init()
Atspi.set_timeout(800, 800)
d = Atspi.get_desktop(0)
print(d.get_child_count() if d else -1, flush=True)
import os
os._exit(0)"""
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        return []
    said = run(sys.executable, "-I", "-c", look, wait=8)
    out = [row("Controls in windows can be read", said.isdigit(), f"{said} programs answer" if said.isdigit() else "accessibility does not answer", "Install at-spi2-core, then sign out and in again. " + AGAIN)]
    if said.isdigit():
        blocked = [f"{k}={os.environ[k]}" for k in ("GTK_A11Y", "NO_AT_BRIDGE") if (k == "GTK_A11Y" and os.environ.get(k, "").lower() == "none") or (k == "NO_AT_BRIDGE" and os.environ.get(k, "") not in ("", "0"))]
        if blocked:
            out.append(row("Accessibility in the environment", False, ", ".join(blocked) + " turns it off for apps", "Remove that line from ~/.config/environment.d/ or ~/.config/uwsm/env.d/, then sign out and in again", needed=False))
        try:
            on = within(5, lambda: Bus().get("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Status", "IsEnabled"))
            out.append(row("The switch for accessibility", on, "" if on else "TerpPilot asks for it when it runs, but programs that are open already may not notice", "gsettings set org.gnome.desktop.interface toolkit-accessibility true", needed=False))
        except Exception:
            pass                                        # older ones do not say
    return out


def hands() -> list[dict]:
    if not (wayland() or os.environ.get("DISPLAY")):
        return []
    what = "Real keys and the mouse, where a control does not answer"
    try:
        from . import desktops
        from . import hands as h

        def find() -> str:                              # nothing is opened or asked before the first key is needed
            env = desktops.session()
            return h.pick((desktops.order(env) or ["plain"])[0]).name
        name = within(8, find)
        return [row(what, name != "nobody", dict(x11="the X server's own way", portal="the desktop asks you the first time", uinput="a keyboard of its own", gnome="through the extension").get(name, "") if name != "nobody" else "",
                    "Buttons and text boxes in most apps work without. Install the desktop portal for your desktop. Where there is none, ./install.sh --uinput gives TerpPilot a keyboard of its own, and says first what that means", needed=False)]
    except Exception as e:
        return [row(what, False, reason(e), AGAIN, needed=False)]


def hotkey() -> list[dict]:
    try:
        from . import hotkeys
        wish = settings().get("hotkey") or hotkeys.CHOICES[0]
        ways, used = hotkeys.ways(), within(6, hotkeys.used)
        taken = used.get(hotkeys.norm(wish), "")
        return [row("The key to talk", ways and not taken, hotkeys.pretty(wish) + (f" {taken}" if taken else ""), "TerpPilot takes another key by itself and says which. You can choose one in its settings" if taken else
                    hotkeys.advice(), needed=False)] if ways or wayland() or os.environ.get("DISPLAY") else []
    except Exception as e:
        return [row("The key to talk", False, reason(e), AGAIN, needed=False)]


def microphone() -> list[dict]:
    """Only asks which there are. None is opened."""
    if settings().get("ears") in ("none", "off"):
        return []
    try:
        from .voice import mic
        found = within(10, mic.devices)
        first = next((d for d in found if d.default), found[0] if found else None)
        out = [row("Microphone", found, first.title if first else "", "None was found. Plug one in, or a headset, and look at the sound settings. Typing works without", needed=False)]
        if first and within(5, lambda: mic.is_muted("" if first.default else first.name)):
            out.append(row("The mute switch of the microphone", False, first.title, "Unmute it in the sound settings, or with the key on the keyboard", needed=False))
        return out
    except Exception as e:
        return [row("Microphone", False, reason(e), AGAIN, needed=False)]


def recognition(config: dict) -> dict:
    """Use the same choice as the microphone, without loading a model or contacting a server."""
    if config["ears"] == "off":
        return row("Speech recognition", True, "off in your settings: you type")
    from .core import Down
    from .voice import ears, models
    name = "Speech recognition on this PC"
    language = config["language"]
    if config["ears"] == "server":
        if not config["ears_address"]:
            return row("Speech recognition", False, "no server address", "Enter a speech recognition server address, or type instead", needed=False)
        detail = "your speech server is configured but has not been tested"
        if language == "zh":
            detail += ". It must understand Chinese"
        return row("Speech recognition", ears.np is not None, detail, "Install numpy to send speech, or type instead", needed=False)
    try:
        model = ears.local_name(config)
    except Down as e:
        if language == "zh":
            return row(name, False, "no compatible Chinese recognizer selected", str(e), needed=False)
        return row(name, False, "no speech model is here yet", AGAIN + ". It offers to fetch what is missing. Typing works without", needed=False)
    if ears.np is None:
        return row(name, False, "the package numpy is missing", AGAIN + ". Typing works without", needed=False)
    if model.startswith("whisper"):
        # The choice may contain a private folder. Neither look inside nor print it.
        available = importlib.util.find_spec("faster_whisper")
        return row(name, available, "Whisper configured. Local model files not checked" if available else "the package faster-whisper is missing",
                   "Use faster-whisper with a multilingual model already on this PC, a speech server, or type instead", needed=False)
    chosen = models.CATALOG[model]
    if language and language not in chosen.languages:
        return row(name, False, chosen.title + " does not cover the selected language",
                   "Choose a model or speech server that understands your language, or type instead", needed=False)
    if not importlib.util.find_spec("sherpa_onnx"):
        return row(name, False, "the package sherpa-onnx is missing", AGAIN + ". Typing works without", needed=False)
    detail = chosen.title
    if config["ears_model"] and config["ears_model"] != model:
        detail += " (fallback because the selected model is missing)"
    return row(name, True, detail, needed=False)


def speech() -> list[dict]:
    from .wiring import voice_settings
    from .voice import ears, models
    s = settings()
    config = voice_settings(s)
    out = [recognition(config)]
    if config["ears"] != "off" and out[0]["ok"] and ears.Gate().failed:
        out.append(row("Speech detector", False, ears.DETECTOR_FAILURE, ears.DETECTOR_HELP, needed=False))
    if not s.get("speaks", True) or config["voice"] == "off":
        return out
    name = "A voice to answer with"
    if config["voice"] == "server":
        return out + [row(name, True, "your reply server is configured but has not been tested", needed=False)]
    simple = shutil.which("espeak-ng") or shutil.which("espeak") or shutil.which("spd-say")
    voices = []
    if config["voice_name"] not in ("speech-dispatcher", "espeak-ng") and shutil.which("espeak-ng") and importlib.util.find_spec("sherpa_onnx"):
        voices = [models.CATALOG[x].title for x in models.installed("voice") if (config["language"] or "en") in models.CATALOG[x].languages]
    out.append(row(name, voices or simple, ", ".join(voices) or ("the simple one of the system" if simple else ""),
                   "Install espeak-ng or configure a server for spoken replies", needed=False))
    return out


NAMES = {"claude": ("Claude Code", "claude", "https://code.claude.com/docs/en/setup"), "chatgpt": ("Codex", "codex", "https://developers.openai.com/codex/cli")}


def program(name: str) -> str:
    try:
        from .brains.program import find
        return str(find(name) or "")
    except ImportError:
        pass
    own = Path.home() / ".local/bin" / name
    return shutil.which(name) or (str(own) if os.access(own, os.X_OK) else "")


def plan(use: str, ask: bool) -> list[dict]:
    """Finding an executable, running it and verifying a plan are separate checks."""
    from . import brains
    app, exe, page = NAMES[use]
    at = program(exe)
    if not at:
        return [row(app, False, "", f"{AGAIN}, or see {page}")]
    got = brains.login_status(use, at)
    state = brains.login_state(use, got)
    legacy = False
    if use == "claude" and state == "unknown" and got and got[0] in (1, 2):
        # Older Claude Code has auth login/logout but no status command.
        help_ = brains.program.once([at, "auth", "--help"], brains.claude.env(at), 15)
        if help_ and help_[0] == 0:
            commands = set(re.findall(r"\b(?:login|logout|status)\b", help_[1]))
            legacy = commands == {"login", "logout"}
    if got is None or got[0] < 0 or got[0] in (126, 127) or got[0] and state == "unknown" and not legacy:
        return [row(app, False, "The program could not complete its sign-in check.",
                    f"Check that {exe} runs. For an npm install, check Node.js too. Then see {page}")]

    who = "Claude" if use == "claude" else "ChatGPT"
    command = "claude auth login" if use == "claude" else "codex login"
    fix = "Run " + command + ", or press Sign in in TerpPilot's settings"
    detail = "Signed in with a key. Requests may cost extra." if state == "key" else ""
    if state == "unknown":
        detail = "The program does not say whether this plan is signed in."
        if legacy:
            detail += " This version lacks claude auth status."
        fix = f"Update {app}, then run {command} with your {who} plan and retry terppilot doctor"
    out = [row(app, True), row(f"Signed in to {who}", state == "in", detail, fix, needed=state != "unknown")]
    if ask and state == "unknown":
        out.append(row("The brain answers", False, "Test not run. I couldn't verify a plan sign-in, so I sent nothing.", fix + " --ask"))
    return out


def brain(ask: bool = False) -> list[dict]:
    s = settings()
    use = s.get("brain") or "claude"
    if "brain" not in kept():
        return [row("A brain for longer requests", False, "none is chosen yet. Short commands work without", "Choose one in TerpPilot's settings, or run ./install.sh", needed=False)]
    if use == "none":
        return [row("A brain for longer requests", True, "Off. Short commands only.", needed=False)]
    out = []
    if use in NAMES:
        out = plan(use, ask)
    elif use == "server":
        address = s.get("server_address") or ""
        have = models_at(address, s.get("server_key") or "")
        out.append(row("Your model server", have is not None, "it answers" if have is not None else "nothing answers at the configured address", "Start it, or correct the address in TerpPilot's settings"))
        if have:
            want = s.get("server_model") or have[0]
            listed = want in have or want + ":latest" in have
            fix = ""
            if not listed:
                # Google's OpenAI endpoint may list the full resource name far
                # down the catalog. Suggest only that exact ID, never an alias.
                full = "models/" + want
                if (re.fullmatch(r"(?i:https://generativelanguage\.googleapis\.com)(?::443)?/v1(?:beta)?/openai", address.rstrip("/"))
                        and re.fullmatch(r"gemini-[A-Za-z0-9][A-Za-z0-9._-]{0,127}", want) and full in have):
                    fix = f"The server lists {full} with the models/ prefix. Enter that ID in Settings → Brain → Model, press Enter and run Doctor again."
                else:
                    fix = f"The server has: {', '.join(have[:12])}. Choose one in Settings → Brain → Model and press Enter."
            out.append(row("Your model", listed, want, fix))
        elif have is not None:
            out.append(row("Your model", False, "the server has none", "Load one in the server, then try again"))
    if use == "anthropic" or use == "server" and s.get("server_key"):
        key = s.get("anthropic_key" if use == "anthropic" else "server_key") or "ANTHROPIC_API_KEY"
        out.append(row(f"Key in {key}", key_of(key), "", f"Enter it in TerpPilot's settings, which puts it into your desktop's keyring, or set the variable {key} yourself. Never write the key into a chat"))
    if ask and all(r["ok"] for r in out):
        out.append(answer(s))
    return out


def key_of(name: str) -> str:
    """From the environment or the desktop's keyring, "" if it is in neither."""
    try:
        from .brains.keys import key_get
        return within(6, lambda: key_get(name))
    except Exception:
        return ""


class Stay(urllib.request.HTTPRedirectHandler):
    """Python would take the key along to wherever a server sends it."""
    def redirect_request(self, *_: Any) -> None:
        return None


def models_at(address: str, key: str = "") -> list[str] | None:
    """What a server offers, or None if there is none. A key goes only over https, or to this PC."""
    if not re.match(r"https?://", address):
        return None
    near = re.match(r"(?i)https?://(?:localhost|127\.\d+\.\d+\.\d+|\[::1\])(?=[:/]|$)", address)
    held = key_of(key) if key and (near or address.lower().startswith("https://")) else ""
    head = {"Authorization": "Bearer " + held} if held else {}
    try:
        # A model at home is not behind the company's proxy
        way = urllib.request.build_opener(Stay, urllib.request.ProxyHandler({})) if near else urllib.request.build_opener(Stay)
        with way.open(urllib.request.Request(address.rstrip("/") + "/models", headers=head), timeout=3) as r:
            return [str(m.get("id")) for m in json.loads(r.read(4 << 20)).get("data") or [] if isinstance(m, dict)]
    except (OSError, ValueError, AttributeError):
        return None


def answer(s: Any) -> dict:
    one = None
    try:
        from . import brains
        from .wiring import brain_settings
        one = brains.pick(brain_settings(s))
        said = within(120, lambda: one.ask("The word for today is MANGO. Answer with that one word and nothing else."))
        ok = "MANGO" in said.upper()
        return row("The brain answers", ok, "The expected word came back." if ok else "The expected word did not come back.", "Choose another model in TerpPilot's settings")
    except Exception as e:
        # Never quote the exception or provider output in a shareable report.
        if one is not None and s.get("brain") == "chatgpt" and type(e) is brains.codex.ModelIssue:
            if guidance := brains.codex.ModelIssue.guidance.get(e.code):
                return row("The brain answers", False, *guidance)
        return row("The brain answers", False, "The model test failed.", "Check the sign-in or the key, and the model's name")
    finally:
        if one:
            threading.Thread(target=one.close, daemon=True).start()


def tray() -> list[dict]:
    try:
        there_ = within(5, lambda: Bus().owner("org.kde.StatusNotifierWatcher"))
    except Exception:
        return []
    gnome = re.search(r"(?i)gnome", desktop())
    return [row("An icon next to the clock", there_, "", "GNOME shows none without the extension AppIndicator Support. TerpPilot works without it" if gnome else
                "This panel shows no such icons. TerpPilot works without it: the menu entry and the command terppilot open it", needed=False)]


def portals() -> list[dict]:
    """What the desktop lets programs ask for. Only Wayland needs it."""
    if not wayland():
        return []
    try:
        bus = within(5, Bus)
        got = {}
        for name in ("RemoteDesktop", "GlobalShortcuts", "ScreenCast", "Screenshot", "InputCapture"):
            try:
                got[name] = within(4, lambda: bus.get("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal." + name, "version"))
            except Exception:
                pass
    except Exception as e:
        return [row("Desktop portal", False, reason(e), "Install xdg-desktop-portal and the one for your desktop", needed=False)]
    needs = re.search(r"(?i)gnome|kde", desktop())
    return [row("Desktop portal", got and (not needs or "RemoteDesktop" in got), ", ".join(f"{k} {v}" for k, v in got.items()) or "it does not answer", "Install xdg-desktop-portal" + ("-gnome" if needs and "nome" in needs[0].lower() else "-kde" if needs else " and the one for your desktop") + ", then sign out and in again", needed=False)]


def files() -> list[dict]:
    from . import core
    out, wrong = [], []
    for kind in ("data", "config"):
        at = core.folder(kind)
        if at.stat().st_mode & 0o077:
            wrong.append(str(at))
        if not os.access(at, os.W_OK):
            out.append(row("Its folder can be written", False, str(at), f"The folder belongs to somebody else. Take it back: sudo chown -R \"$USER\" {at}"))
    out.append(row("Your notes and settings are closed to other users", not wrong, "", f"chmod 700 {' '.join(wrong)}", needed=False))
    bad = getattr(settings(), "wrong", None) or {}
    out.append(row("Settings", not bad, "; ".join(f"{k}: {v}" for k, v in bad.items()), "Choose these again in TerpPilot's settings. Until then the usual ones count", needed=False))
    return out


CHECKS = (system, packages, session, extension, reading, hands, hotkey, microphone, speech, brain, tray, portals, files)


def check(ask: bool = False, tell: Callable[[dict], None] = lambda r: None) -> list[dict[str, Any]]:
    """All of it, in this order. Several look at once. tell(row) gets each as soon as those before it are known."""
    from concurrent.futures import ThreadPoolExecutor

    def one(do: Callable) -> list[dict]:
        try:
            return do(ask) if do is brain else do()
        except Exception as e:
            if do is brain:
                return [row("Brain", False, "The model check could not run.", "Check the installation and the model in TerpPilot's settings")]
            return [row(do.__name__.capitalize(), False, f"this check broke: {type(e).__name__}, {reason(e)}", AGAIN, needed=False)]
    out = []
    with ThreadPoolExecutor(6) as pool:
        for rows in pool.map(one, CHECKS):
            for r in rows:
                out.append(r)
                tell(r)
    return out


# ---- what the checks go by ----

def settings() -> Any:
    try:
        from .services.store import Settings
        return Settings()
    except Exception:                                   # broken or missing: the usual ones
        return {}


def kept() -> dict:
    """What somebody has chosen, without what is only the default."""
    try:
        from . import core
        return json.loads((core.folder("config") / "settings.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def listed() -> list[list[str]]:
    lines = (HERE / "packages.txt").read_text("utf-8").splitlines()
    return [[x.strip() for x in line.split("|")] for line in lines if line.strip() and not line.startswith("#")]


def there(probe: str) -> bool:
    if probe == "py:cairo":
        try:
            import cairo  # noqa: F401
            import gi
            gi.require_foreign("cairo", "Context")
            return True
        except (AttributeError, ImportError, OSError, RuntimeError, TypeError, ValueError):
            return False
    kind, _, what = probe.partition(":")
    if kind == "cmd":
        return any(shutil.which(x) for x in what.split(","))
    if kind == "gi":
        try:
            import gi
            name, _, version = what.rpartition("-")
            gi.require_version(name, version)
            return True
        except (ImportError, ValueError):
            return False
    try:
        return all(importlib.util.find_spec(x) for x in what.split(","))
    except (ImportError, ValueError):
        return False


def release() -> dict[str, str]:
    try:
        return {k: v.strip().strip("\"'") for k, _, v in (x.partition("=") for x in Path("/etc/os-release").read_text("utf-8", "replace").splitlines()) if k}
    except OSError:
        return {}


def distribution() -> str:
    r = release()
    return r.get("PRETTY_NAME") or r.get("NAME") or "an unknown Linux"


def manager() -> int | None:
    """Which column of packages.txt."""
    r = release()
    like = f"{r.get('ID', '')} {r.get('ID_LIKE', '')}".split()
    for i, names in enumerate(({"debian", "ubuntu"}, {"fedora", "rhel", "centos"}, {"arch", "archlinux"}, {"suse", "opensuse"}, {"alpine", "postmarketos"})):
        if names & set(like):
            return i
    return next((i for i, x in enumerate(("apt-get", "dnf", "pacman", "zypper", "apk")) if shutil.which(x)), None)


# ---- the report ----

KNOWN = r"(?:127\.\d+\.\d+\.\d+|localhost|\[::1\]|github\.com|code\.claude\.com|developers\.openai\.com|openrouter\.ai|api\.openai\.com|api\.anthropic\.com|pypi\.org)"


def clean(text: Any) -> str:
    """Without what is nobody's business: who somebody is, folders, addresses, keys. Rather too much taken out than too little."""
    text = " ".join(str(text).split())
    for name, value in os.environ.items():
        if re.search(r"(?i)key|token|secret|passw", name) and len(value) > 7:
            text = text.replace(value, "<key>")
    text = re.sub(r"(?i)\bbearer\s+\S+|\b(?:sk|pk|gsk|gh[pousr]|github_pat|hf|xox[abpr]|AIza)[-_]?[\w-]{12,}|\beyJ[\w.-]{20,}|\b(?=\w*\d)(?=\w*[a-z])[a-z\d]{24,}\b", "<key>", text)
    text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<e-mail>", text)
    text = re.sub(rf"(?i)\b(https?://)(?!{KNOWN}(?![\w.@-]))[^\s/'\"]+(?:/[^\s'\"]*)?", r"\1<address>", text)
    who = {os.environ.get("USER"), os.environ.get("LOGNAME"), Path.home().name, platform.node(), platform.node().split(".")[0]} - {None, "", "root", "localhost"}
    for name in sorted(who, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "<name>", text, flags=re.I)
    text = re.sub(r"(?<![\w./:~<])(?:~|/(?:home|root|media|mnt|run|tmp|var|opt|srv|data|nix|usr/local)\b)(?:/[^\s'\"<>:;,]*|<name>)*", "<folder>", text)
    text = re.sub(r"(?<![\d.])(?!127\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])", "<address>", text)
    return re.sub(r"(?i)\b[\w-]+\.(?:local|lan|home|internal|corp|fritz\.box|ts\.net)\b|(?<![\w:])(?!::1\b)(?:[\da-f]{0,4}:){3,7}[\da-f]{1,4}(?![\w:])", "<address>", text)


def this_pc() -> list[str]:
    def first(path: str, find: str) -> str:
        try:
            m = re.search(find, Path(path).read_text("utf-8", "replace"), re.M)
            return m[1].strip() if m else ""
        except OSError:
            return ""
    version = (HERE / "VERSION").read_text("utf-8").strip()
    git = run("git", "-C", str(HERE), "rev-parse", "--short", "HEAD") if shutil.which("git") else ""
    ram, cpu = first("/proc/meminfo", r"^MemTotal:\s*(\d+)"), first("/proc/cpuinfo", r"^model name\s*:\s*(.+)")
    cards = [re.sub(r"^\S+ (?:VGA compatible controller|3D controller|Display controller): ", "", x) for x in run("lspci").splitlines() if re.search(r"VGA|3D contr|Display contr", x)]
    shell = run("gnome-shell", "--version") if re.search(r"(?i)gnome", desktop()) else run("plasmashell", "--version") if re.search(r"(?i)kde", desktop()) else ""
    return [f"TerpPilot for Linux {version}{', git ' + git if git else ''}", f"{distribution()}, kernel {platform.release()}, {platform.machine()}",
            f"Desktop: {desktop() or 'unknown'}, {'Wayland' if wayland() else 'X11' if os.environ.get('DISPLAY') else 'none'}{', ' + shell if shell else ''}",
            f"Processor: {cpu or platform.machine()}, {os.cpu_count()} threads", f"Memory: {int(ram or 0) / 2 ** 20:.0f} GB",
            *(f"Graphics: {c}" for c in cards), f"Python {platform.python_version()}"]


def line(r: dict) -> str:
    return f"{'PASS' if r['ok'] else 'FIX ' if r['needed'] else 'NOTE'}  {r['name']}{': ' + r['detail'] if r['detail'] else ''}"


def report(rows: list[dict]) -> str:
    wrong = sum(r["needed"] and not r["ok"] for r in rows)
    return "\n".join([clean(x) for x in this_pc()] + [f"Not right yet: {wrong}" if wrong else "All that it needs is here"] + [clean(line(r)) for r in rows])


# ---- for install.sh ----

def choose(pairs: list[str]) -> int:
    """brain=local model=... as install.sh knows them, into the settings."""
    from .core import Trouble
    from .services.store import Settings
    w = {k: v for k, _, v in (p.partition("=") for p in pairs)}
    use, new = w.get("brain", ""), {}
    if use == "local" or use == "api" and w.get("maker") != "anthropic" and not re.match(r"https://api\.anthropic\.com\b", w.get("address", "")):
        address = w.get("address") or (find_server() if use == "local" else "")
        if use == "local" and not address:
            print("    No model server answers on this PC. Start Ollama, LM Studio, llama.cpp or vLLM, or give its address: --address http://127.0.0.1:11434/v1", file=sys.stderr)
            return 1
        have = models_at(address, w.get("key", "")) or [] if use == "local" else []
        model = w.get("model", "")
        if use == "local" and not model and have:
            model = next((m for m in have if not re.search(r"(?i)embed|rerank|whisper|bge", m)), have[0])
        if model:
            print(f"    Model: {model}")
        new = dict(brain="server", server_address=address, server_model=model, server_key=w.get("key", ""))
    elif use == "api":
        new = dict(brain="anthropic", anthropic_model=w.get("model", ""), anthropic_key=w.get("key") or "ANTHROPIC_API_KEY")
    elif use in NAMES:
        new = {"brain": use, **({f"{use}_model": w["model"]} if w.get("model") else {})}
    elif use == "none":
        new = {"brain": "none"}
    if w.get("voice"):
        new["ears"] = "off" if w["voice"] == "none" else ""
    try:
        if new:
            Settings().set(**new)
        return 0
    except Trouble as e:
        print(f"    {str(e)[:1].upper()}{str(e)[1:]}", file=sys.stderr)
        return 1


SERVERS = ("http://127.0.0.1:11434/v1", "http://127.0.0.1:1234/v1", "http://127.0.0.1:8080/v1", "http://127.0.0.1:8000/v1")          # Ollama, LM Studio, llama.cpp, vLLM


def find_server() -> str:
    return next((a for a in SERVERS if models_at(a)), "")


def wanted() -> list[str]:
    """The speech models that suit this PC and are not here yet."""
    from .wiring import voice_settings
    from .voice import models
    s = settings()
    config = voice_settings(s)
    spoken = config["language"] or (os.environ.get("LC_ALL") or os.environ.get("LANG") or "en")[:2].lower()
    # The catalogue has neither a Chinese recognizer nor a Chinese voice.
    # Whisper uses local files only. Never offer English downloads in their place.
    if config["ears"] == "off" or spoken == "zh":
        return []
    try:
        ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    except (ValueError, OSError):
        ram = 4
    strong = ram > 7 and (os.cpu_count() or 1) >= 4
    names = []
    if config["ears"] == "local":
        many = spoken != "en" and spoken in models.CATALOG["parakeet-many"].languages
        chosen = config["ears_model"]
        model = chosen or ("parakeet-many" if many else "parakeet" if strong else "moonshine-tiny")
        if model in models.choices("ears") and (not config["language"] or spoken in models.CATALOG[model].languages):
            names.append("vad")
            if not many and config["language"] in ("", "en"):
                names.append("stop")
            if chosen or not any(spoken in models.CATALOG[x].languages for x in models.installed("ears")):
                names.append(model)
    if s.get("speaks", True) and config["voice"] == "local":
        voice = {"de": "thorsten", "es": "davefx", "fr": "siwis"}.get(spoken, "kokoro" if strong and (os.cpu_count() or 1) >= 16 else "alba")
        # Only recordings whose makers let everybody use them, also for work.
        if config["voice_name"] in ("", voice) and (not config["language"] or spoken in models.CATALOG[voice].languages):
            if not any(spoken in models.CATALOG[x].languages for x in models.installed("voice")):
                names.append(voice)
    return [n for n in names if not models.have(n)]


def fetch(names: list[str]) -> int:
    from .core import Trouble
    from .voice import models
    for name in names:
        shown = [-1]

        def tell(done: int, all_: int) -> None:
            if done * 100 // all_ != shown[0] and sys.stdout.isatty():
                shown[0] = done * 100 // all_
                print(f"\r    {models.CATALOG[name].title}: {shown[0]} %", end="", flush=True)
        try:
            models.fetch(name, tell)
            print(f"\r    {models.CATALOG[name].title}: done")
        except Trouble as e:
            print(f"\r    {str(e)[:1].upper()}{str(e)[1:]}", file=sys.stderr)
            return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="terppilot doctor", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    p.add_argument("--ask", action="store_true", help="also ask the brain one small question")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--json", action="store_true")
    how.add_argument("--report", action="store_true")
    how.add_argument("--set", nargs="+", help=argparse.SUPPRESS)
    how.add_argument("--login", choices=("on", "off"), help=argparse.SUPPRESS)
    how.add_argument("--extension", choices=("on",), help=argparse.SUPPRESS)
    how.add_argument("--speech", choices=("list", "get"), help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.set:
        return choose(a.set)
    if a.extension:
        from . import core
        from .desktops import gnome
        try:
            gnome.install()
            gnome.enable()
        except core.Trouble as e:
            print(f"    {str(e)[:1].upper()}{str(e)[1:]}", file=sys.stderr)
            return 1
        return 0
    if a.login:
        from . import core, login
        from .services.store import Settings
        try:
            login.set_on(a.login == "on")
            Settings().set(login=a.login == "on")
        except core.Trouble as e:
            print(f"    {str(e)[:1].upper()}{str(e)[1:]}", file=sys.stderr)
            return 1
        if a.login == "on" and login.hint():
            print("    " + login.hint())
        return 0
    if a.speech:
        from .voice import models
        names = wanted()
        if a.speech == "get":
            return fetch(names)
        for n in names:
            print(f"{models.CATALOG[n].title}, {models.CATALOG[n].size / 1e6:.0f} MB{', licence ' + models.CATALOG[n].licence if models.CATALOG[n].licence else ''}")
        return 0

    def tell(r: dict) -> None:
        print("    " + line(r) + (f"\n          {r['fix']}" if r["fix"] else ""), flush=True)
    rows = check(a.ask, (lambda r: None) if a.json or a.report else tell)
    ok = all(r["ok"] for r in rows if r["needed"])
    if a.json:
        print(json.dumps(dict(ok=ok, checks=rows), indent=1, ensure_ascii=False))
    if a.report:
        print(report(rows) + "\n\nLook it over, then copy the lines above and paste them here. Nothing was sent.\nhttps://github.com/OnlyTerp/TerpPilot/issues/new")
    only = all(r["ok"] or r["name"].startswith("Signed in to ") for r in rows if r["needed"])
    return 0 if ok else 2 if only else 1


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)                                      # a thread that still waits for a dead program holds nothing up
