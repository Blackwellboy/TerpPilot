"""The apps of this PC: which are there, which one somebody means, starting one, and which one a window belongs to.

    apps = Apps()
    apps.find("vs code")            an App, or None. Raises Ambiguous (a Trouble) where two fit equally well
    apps.start(app)                 starts it, apart from this program. Gives a Started
    apps.browse("https://…")        opens an address, in the user's browser or in the one that is given
    apps.folder("downloads")        a Path, or None
    apps.owner(pid, "firefox")      the App a window belongs to

Names come from people and models, so nothing here ever runs one: a name can only pick an app that is installed, and an address is http, https or mailto.
"""
from __future__ import annotations

import difflib
import functools
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, quote as escape, unquote, urlencode, urlsplit, urlunsplit

from .core import Trouble, cut, flat


class Ambiguous(Trouble):
    """Two apps fit equally well. The text asks which one."""
    def __init__(self, apps: list["App"]):
        self.apps = apps
        names = [a.name if sum(b.name == a.name for b in apps) == 1 else f"{a.name} ({a.id})" for a in apps[:4]]
        super().__init__(f"more than one app fits: {', '.join(names[:-1])} and {names[-1]}. Say which one")


@dataclass(eq=False)
class App:
    id: str                             # "org.mozilla.firefox", without .desktop, as it is written
    name: str                           # in the user's language
    path: str = ""
    exec: list[str] = field(default_factory=list)
    names: tuple[str, ...] = ()         # what it is called, folded: its names in the user's language and in English
    kinds: tuple[str, ...] = ()         # what sort of thing it says it is: "web browser"
    keywords: frozenset = frozenset()
    categories: frozenset = frozenset()
    mimes: frozenset = frozenset()
    wmclass: str = ""
    icon: str = ""
    hidden: bool = False                # not in the menus: found for a window, never for a name
    dbus: bool = False
    terminal: bool = False
    workdir: str = ""
    no_display_only: bool = False       # absent from menus, but allowed on this desktop

    @property
    def program(self) -> str:
        """The program it runs: "gnome-calculator". For a Flatpak it is the id, for a script the script."""
        return program(self.exec)

    @property
    def is_browser(self) -> bool:
        return "WebBrowser" in self.categories or bool({"x-scheme-handler/https", "x-scheme-handler/http"} & self.mimes) and "text/html" in self.mimes

    @property
    def slow(self) -> bool:
        """The first start of these can take long."""
        return "/snap" in self.path or "flatpak" in self.path

    def __repr__(self) -> str:
        return f"App({self.id})"


# ---- words ----

@functools.lru_cache(4096)
def fold(text: str) -> str:
    """Fold Latin accents, retaining letters and vowel marks in other scripts."""
    t = unicodedata.normalize("NFKD", text).replace("ß", "ss").replace("++", " plus plus ").replace("+", " plus ").replace("&", " and ").replace("’", "").replace("'", "")
    if t.isascii():
        return " ".join(re.sub(r"[\W_]+", " ", t.casefold()).split())
    chars = []
    keep_marks = False
    for c in t:
        kind = unicodedata.category(c)[0]
        if kind == "M":
            if keep_marks:
                chars.append(c)
        else:
            keep_marks = kind == "L" and not unicodedata.name(c, "").startswith("LATIN ")
            chars.append(c if kind in "LN" else " ")
    return " ".join(unicodedata.normalize("NFC", "".join(chars).casefold()).split())


def alike(a: str, b: str, least: float) -> bool:
    """Are they that much the same? Most pairs are settled by their length or their letters."""
    m = difflib.SequenceMatcher(None, a, b, False)
    return m.real_quick_ratio() >= least and m.quick_ratio() >= least and m.ratio() >= least


@functools.lru_cache(4096)
def sound(text: str) -> str:
    """Roughly how it sounds, so that "cate" is Kate and "no till us" is Nautilus."""
    t = text.replace(" ", "")
    for a, b in (("ph", "f"), ("ck", "k"), ("sch", "s"), ("sh", "s"), ("th", "t"), ("wh", "w"), ("gh", "g"), ("qu", "kw"), ("x", "ks"), ("ce", "se"), ("ci", "si"), ("cy", "si"), ("c", "k"), ("q", "k"), ("z", "s"), ("v", "f"), ("j", "g"), ("y", "i")):
        t = t.replace(a, b)
    t = re.sub(r"(.)\1+", r"\1", t)
    return t[:1] + re.sub(r"[aeiou]+", "a", t[1:]).rstrip("a") if t else ""


NICKNAMES: dict[str, tuple[str, ...]] = {          # the first of them that is installed
    "vs code": ("visual studio code", "code", "code oss", "vscodium", "codium"), "vscode": ("visual studio code", "code", "code oss", "vscodium", "codium"),
    "code": ("visual studio code", "code oss", "vscodium"), "visual studio": ("visual studio code", "code oss", "vscodium"),
    "chrome": ("google chrome", "chromium", "chromium web browser"), "google chrome": ("google chrome",), "edge": ("microsoft edge",), "brave": ("brave web browser", "brave"),
    "firefox": ("firefox", "firefox web browser", "firefox esr", "mozilla firefox"), "tor": ("tor browser",),
    "word": ("microsoft word", "libreoffice writer", "onlyoffice"), "excel": ("microsoft excel", "libreoffice calc", "onlyoffice"), "powerpoint": ("microsoft powerpoint", "libreoffice impress", "onlyoffice"),
    "writer": ("libreoffice writer",), "calc": ("libreoffice calc",), "impress": ("libreoffice impress",), "libre": ("libreoffice",), "open office": ("libreoffice", "openoffice"),
    "teams": ("microsoft teams", "teams for linux"), "outlook": ("microsoft outlook",), "zoom": ("zoom workplace", "zoom"), "whatsapp": ("whatsapp", "zapzap", "whatsapp for linux"),
    "gimp": ("gimp", "gnu image manipulation program"), "photoshop": ("adobe photoshop",), "vlc": ("vlc media player",), "obs": ("obs studio",), "steam": ("steam",), "signal": ("signal", "signal desktop"),
    "telegram": ("telegram", "telegram desktop"), "sublime": ("sublime text",), "android studio": ("android studio",), "pycharm": ("pycharm", "pycharm community edition", "pycharm professional edition"),
    "intellij": ("intellij idea", "intellij idea community edition", "intellij idea ultimate edition"), "tweaks": ("tweaks", "gnome tweaks"), "nautilus": ("files",), "thunar": ("thunar file manager", "thunar"),
}
_TIGHT = {k.replace(" ", ""): v for k, v in NICKNAMES.items()}
_VENDORS = {"google", "microsoft", "gnome", "kde", "omarchy", "mozilla", "adobe", "system", "web", "new", "open", "the", "my", "app", "apps", "a", "an", "linux", "ubuntu", "x", "text", "file", "media", "viewer", "editor", "manager", "player", "client", "desktop", "studio", "community", "world", "edition"}

# What people call by its job. Words; the kind of file or address whose default app it is; categories; and which one belongs to which desktop
@dataclass(frozen=True)
class Role:
    said: tuple[str, ...]
    mime: str = ""
    categories: tuple[str, ...] = ()
    home: tuple[tuple[str, tuple[str, ...]], ...] = ()


def _home(**k: str) -> tuple:
    return tuple((d, tuple(v.split())) for d, v in k.items())


ROLES: dict[str, Role] = {
    "browser": Role(("browser", "web browser", "internet", "internet browser", "default browser", "the web"), "x-scheme-handler/https", ("WebBrowser",)),
    "files": Role(("files", "file manager", "file browser", "file explorer", "explorer", "windows explorer", "finder", "folders", "my files"), "inode/directory", ("FileManager",),
                  _home(gnome="org.gnome.Nautilus", kde="org.kde.dolphin", xfce="thunar", cinnamon="nemo", mate="caja-browser caja", lxqt="pcmanfm-qt", lxde="pcmanfm", pantheon="io.elementary.files", cosmic="com.system76.CosmicFiles")),
    "terminal": Role(("terminal", "console", "command line", "command prompt", "shell", "terminal emulator", "the shell"), "x-scheme-handler/terminal", ("TerminalEmulator",),
                     _home(gnome="org.gnome.Ptyxis org.gnome.Console org.gnome.Terminal", kde="org.kde.konsole", xfce="xfce4-terminal", cinnamon="org.gnome.Terminal", mate="mate-terminal", lxqt="qterminal", lxde="lxterminal", pantheon="io.elementary.terminal",
                           cosmic="com.system76.CosmicTerm", sway="foot org.codeberg.dnkl.foot", hyprland="kitty")),
    "settings": Role(("settings", "system settings", "control panel", "preferences", "system preferences", "control center", "computer settings", "pc settings"), "", ("Settings",),
                     _home(gnome="org.gnome.Settings gnome-control-center", kde="systemsettings org.kde.systemsettings", xfce="xfce-settings-manager", cinnamon="cinnamon-settings", mate="matecc", lxqt="lxqt-config", pantheon="io.elementary.settings io.elementary.switchboard", cosmic="com.system76.CosmicSettings", budgie="org.buddiesofbudgie.BudgieControlCenter")),
    "calculator": Role(("calculator", "calc app", "pocket calculator"), "", ("Calculator",), _home(gnome="org.gnome.Calculator", kde="org.kde.kcalc org.kde.kalk", xfce="org.gnome.Calculator", cinnamon="org.gnome.Calculator", mate="mate-calc", lxqt="qalculate-qt", pantheon="io.elementary.calculator")),
    "text editor": Role(("text editor", "editor", "notepad", "plain text editor"), "text/plain", ("TextEditor",),
                        _home(gnome="org.gnome.TextEditor org.gnome.gedit", kde="org.kde.kate org.kde.kwrite", xfce="org.xfce.mousepad", cinnamon="xed org.x.editor", mate="pluma", lxqt="featherpad", pantheon="io.elementary.code")),
    "mail": Role(("mail", "email", "e mail", "emails", "mail app", "email client", "inbox"), "x-scheme-handler/mailto", ("Email",)),
    "calendar": Role(("calendar", "calender"), "text/calendar", ("Calendar",), _home(gnome="org.gnome.Calendar", kde="org.kde.merkuro.calendar org.kde.korganizer")),
    "music": Role(("music", "music player", "audio player"), "audio/mpeg", ("Music",), _home(gnome="org.gnome.Rhythmbox3 org.gnome.Music org.gnome.Decibels", kde="org.kde.elisa")),
    "video player": Role(("video player", "videos app", "movie player", "media player"), "video/mp4", ("Player",), _home(gnome="org.gnome.Showtime org.gnome.Totem", kde="org.kde.haruna org.kde.dragonplayer")),
    "photos": Role(("photos", "image viewer", "picture viewer", "photo viewer", "photo app"), "image/jpeg", ("Viewer", "Photography"), _home(gnome="org.gnome.Loupe org.gnome.eog", kde="org.kde.gwenview")),
    "store": Role(("software", "app store", "software store", "software center", "software centre", "store", "software manager"), "x-scheme-handler/appstream", ("PackageManager",),
                  _home(gnome="snap-store_snap-store snap-store_ubuntu-software org.gnome.Software", kde="org.kde.discover", cinnamon="mintinstall", pantheon="io.elementary.appcenter", cosmic="com.system76.CosmicStore")),
    "task manager": Role(("task manager", "system monitor", "activity monitor", "resource monitor", "process manager"), "", ("Monitor",),
                         _home(gnome="org.gnome.SystemMonitor gnome-system-monitor net.nokyan.Resources", kde="org.kde.plasma-systemmonitor", xfce="xfce4-taskmanager", mate="mate-system-monitor", cinnamon="org.gnome.SystemMonitor gnome-system-monitor", lxqt="qps")),
    "camera": Role(("camera", "webcam"), "", (), _home(gnome="org.gnome.Snapshot org.gnome.Cheese", kde="org.kde.kamoso")),
    "pdf reader": Role(("pdf reader", "pdf viewer", "document viewer"), "application/pdf", (), _home(gnome="org.gnome.Papers org.gnome.Evince", kde="org.kde.okular")),
}
_SAID = {w: r for r in ROLES.values() for w in r.said}
# Omarchy uses Hyprland's XDG lists. These are its shortcut targets, not a separate XDG desktop.
_OMARCHY = {ROLES["task manager"]: "btop", ROLES["music"]: "cliamp", ROLES["calculator"]: "omacalc",
            ROLES["files"]: "folio", ROLES["text editor"]: "omarchy-launch-editor", ROLES["browser"]: "omarchy-browser",
            ROLES["terminal"]: "omarchy-terminal", ROLES["photos"]: "omaview", ROLES["video player"]: "omaview"}


FOLDERS = {"desktop": "DESKTOP", "downloads": "DOWNLOAD", "download": "DOWNLOAD", "documents": "DOCUMENTS", "document": "DOCUMENTS", "pictures": "PICTURES", "music folder": "MUSIC", "videos": "VIDEOS", "movies": "VIDEOS",
           "templates": "TEMPLATES", "public": "PUBLICSHARE"}
_DEFAULTS = dict(DESKTOP="Desktop", DOWNLOAD="Downloads", DOCUMENTS="Documents", PICTURES="Pictures", MUSIC="Music", VIDEOS="Videos", TEMPLATES="Templates", PUBLICSHARE="Public")


def plain(name: str) -> str:
    """ "the Firefox app" is "firefox"."""
    w = re.sub(r"^(?:(?:the|my|a|an|this|that|up) )+(?=\S)", "", fold(name))
    return re.sub(r"(?<=\S) (?:app|apps|application|program|window|please)$", "", w)


# ---- .desktop files ----

def unescape(s: str) -> str:
    return re.sub(r"\\([sntr\\;])", lambda m: {"s": " ", "n": "\n", "t": "\t", "r": "\r"}.get(m[1], m[1]), s)


def split_exec(line: str) -> list[str]:
    """The words of an Exec line by the rules of the Desktop Entry Specification. Never a shell."""
    out: list[str] = []
    word, quoted, begun, i = "", False, False, 0
    while i < len(line):
        c = line[i]
        if quoted:
            if c == "\\" and i + 1 < len(line) and line[i + 1] in '"`$\\':
                word += line[i + 1]
                i += 1
            elif c == '"':
                quoted = False
            else:
                word += c
        elif c == '"':
            quoted = begun = True
        elif c in " \t\n":
            if begun or word:
                out.append(word)
            word, begun = "", False
        elif c == "\\" and i + 1 < len(line):
            word += line[i + 1]
            i += 1
        else:
            word += c
        i += 1
    if quoted:
        return []
    return out + [word] if begun or word else out


_WRAPPERS = {"env", "sh", "bash", "python", "python3", "perl", "java", "electron", "wine", "flatpak", "snap", "gjs", "gjs-console", "pkexec", "nice", "bwrap", "node", "ruby", "mono", "steam"}


def _bare(argv: list[str]) -> list[str]:
    """Without `env A=b` in front."""
    a = list(argv)
    if a and os.path.basename(a[0]) == "env":
        a = a[1:]
        while a and ("=" in a[0] or a[0].startswith("-")):
            a = a[1:]
    return a


def program(argv: list[str]) -> str:
    a = _bare(argv)
    if not a:
        return ""
    base = os.path.basename(a[0])
    if base == "flatpak":
        return next((x for x in a[2:] if not x.startswith("-")), "")
    if base in _WRAPPERS or re.fullmatch(r"python[\d.]*", base):
        rest = [x for x in a[1:] if not x.startswith(("-", "%"))]
        return os.path.basename(rest[0]) if rest else base
    return base


def _languages() -> list[str]:
    said = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    out: list[str] = []
    for one in ([] if said.split(".")[0] in ("", "C", "POSIX") else os.environ.get("LANGUAGE", "").split(":") + [said]):
        m = re.fullmatch(r"([A-Za-z]+)(?:_([A-Za-z]+))?(?:\.[^@]*)?(?:@(.+))?", one)
        if m:
            lang, land, mod = m.groups()
            for k in (f"{lang}_{land}@{mod}" if land and mod else "", f"{lang}_{land}" if land else "", f"{lang}@{mod}" if mod else "", lang):
                if k and k not in out:
                    out.append(k)
    return out


_WANTED = {"Type", "Name", "GenericName", "Exec", "TryExec", "Keywords", "Categories", "MimeType", "StartupWMClass", "Icon", "NoDisplay", "Hidden", "OnlyShowIn", "NotShowIn", "DBusActivatable", "Terminal", "Path", "X-GNOME-FullName", "X-Flatpak", "X-SnapInstanceName"}


def read_entry(path: str) -> dict[str, str]:
    """The first group of a .desktop file, only the keys that matter. Translations stay apart: "Name[de]"."""
    out: dict[str, str] = {}
    try:
        if os.path.getsize(path) > 1_000_000:
            return {}
        with open(path, encoding="utf-8", errors="replace") as f:
            inside = False
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    if inside:
                        break
                    inside = line == "[Desktop Entry]"
                elif inside and "=" in line and line[0] != "#":
                    k, v = line.split("=", 1)
                    k = k.rstrip()
                    if k.split("[", 1)[0] in _WANTED:
                        out.setdefault(k, v.strip())
    except OSError:
        return {}
    return out


def _dirs() -> list[str]:
    """Where .desktop files are, the most important place first. Some of these are missing in XDG_DATA_DIRS when a program was started by systemd."""
    home, user = str(Path.home()), os.environ.get("USER") or Path.home().name
    data = os.environ.get("XDG_DATA_HOME") or f"{home}/.local/share"
    out = [data, *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]
    if not os.environ.get("TERPPILOT_APPS_ONLY"):          # for tests: nothing but the two above
        out += [f"{data}/flatpak/exports/share", "/var/lib/flatpak/exports/share", f"{home}/.nix-profile/share", f"{home}/.local/state/nix/profile/share", f"/etc/profiles/per-user/{user}/share", "/nix/var/nix/profiles/default/share",
                "/run/current-system/sw/share", "/var/lib/snapd/desktop", "/usr/local/share", "/usr/share"]
    seen: dict[str, None] = {}
    for d in out:
        if d.startswith("/"):
            seen.setdefault(d.rstrip("/") + "/applications")
    return list(seen)


def desktops() -> list[str]:
    """XDG_CURRENT_DESKTOP in small letters: ["ubuntu", "gnome"]."""
    return [d.lower() for d in (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("XDG_SESSION_DESKTOP") or "").split(":") if d]


def _omarchy() -> bool:
    return bool(os.environ.get("OMARCHY_PATH")) and "hyprland" in desktops()


def _browser_program() -> str:
    """For a launcher, accept a program name or absolute path, never a command template."""
    first = os.environ.get("BROWSER", "").partition(":")[0]
    return os.path.basename(first) if re.fullmatch(r"(?:/(?:[\w.+-]+/)*)?[\w.+-]+", first) else ""


# ---- addresses ----

def address(url: str) -> str | None:
    """An address that may be opened, or None. Only http, https and mailto: a page or a model must not open files or start programs through this."""
    u = url.strip()
    if not u or len(u) > 8000 or re.search(r"[\s\x00-\x1f\x7f\"<>|^`\\]", u):
        return None
    if re.match(r"(?i)mailto:", u):
        to, _, ask = u[7:].partition("?")
        if not re.fullmatch(r"[^/?#]*", to) or re.search(r"[\x00-\x1f]", unquote(to)):
            return None
        keep = [(k, v) for k, v in parse_qsl(ask) if k.lower() in ("to", "cc", "bcc", "subject", "body") and (k.lower() == "body" or not re.search(r"[\r\n]", v))]        # some mail programs would attach a file
        return "mailto:" + escape(unquote(to), safe="@,+") + ("?" + urlencode(keep, quote_via=escape) if keep else "")
    if not re.match(r"(?i)https?://", u):
        if re.match(r"(?i)[a-z][a-z0-9+.-]*:(?!\d+(?:[/?#]|$))", u) or u.startswith(("/", "-", ".", "~")):
            return None
        u = "https://" + u
    try:
        p = urlsplit(u)
        host, _ = p.hostname, p.port
    except ValueError:
        return None
    if not host or p.username is not None or p.password is not None or "@" in p.netloc or host.startswith("-") or not re.fullmatch(r"[\w.:%-]+", host):
        return None
    return urlunsplit((p.scheme.lower(), p.netloc, p.path, p.query, p.fragment))


# ---- starting ----

# Chromium and what is built on it list nothing of a page unless they are told to before they start.
_CHROMIUM = re.compile(r"(?i)(?:^|[./_-])(?:google-chrome|chrome|chromium|brave|microsoft-edge|msedge|vivaldi|opera|thorium)", re.A)
_ELECTRON = re.compile(r"(?i)(?:^|[./_-])(?:code|code-oss|codium|vscodium|slack|discord|signal|obsidian|element|spotify|teams-for-linux|cursor|1password)(?:$|[-_.])", re.A)
_OURS = ("LD_PRELOAD", "VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH", "PYTHONUNBUFFERED", "PYTHONDONTWRITEBYTECODE", "GDK_BACKEND", "QT_QPA_PLATFORM", "GTK_A11Y", "NO_AT_BRIDGE", "GSK_RENDERER", "INVOCATION_ID", "JOURNAL_STREAM", "NOTIFY_SOCKET", "MAINPID", "LISTEN_PID", "LISTEN_FDS")
_SERVICE = frozenset(("INVOCATION_ID", "JOURNAL_STREAM", "NOTIFY_SOCKET", "MAINPID", "LISTEN_PID", "LISTEN_FDS", "NO_AT_BRIDGE", "VIRTUAL_ENV"))


def _environment(token: str = "") -> dict[str, str]:
    """Ours, without what was set for TerpPilot alone."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("TERPPILOT_") and k not in ("XDG_ACTIVATION_TOKEN", "DESKTOP_STARTUP_ID")}
    try:
        began = dict(x.split("=", 1) for x in Path("/proc/self/environ").read_bytes().decode(errors="replace").split("\0") if "=" in x)
    except OSError:
        began = {}
    for k in _OURS:
        env.pop(k, None)
        if k in began and k not in _SERVICE and not (k == "LD_PRELOAD" and "layer-shell" in began[k]):
            env[k] = began[k]
    venv = os.environ.get("VIRTUAL_ENV")
    if venv:
        env["PATH"] = ":".join(p for p in env.get("PATH", "").split(":") if not p.startswith(venv))
    env.update(ACCESSIBILITY_ENABLED="1", QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1", GNOME_ACCESSIBILITY="1")          # otherwise some apps list nothing
    if token:
        env["XDG_ACTIVATION_TOKEN"] = env["DESKTOP_STARTUP_ID"] = token
    return env


def _bus():
    """The session bus, or None. Never starts one."""
    if not (os.environ.get("DBUS_SESSION_BUS_ADDRESS") or os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/nowhere", "bus"))):
        return None
    try:
        from gi.repository import Gio
        return Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except Exception:
        return None


class Started:
    """What became of a start. An app that was there already hands over and ends at once, with 0."""
    def __init__(self, app: App, process: subprocess.Popen | None = None):
        self.app, self.process, self.pid, self.at = app, process, process.pid if process else 0, time.monotonic()
        if process:
            threading.Thread(target=process.wait, daemon=True, name="terp-app").start()        # so that it leaves no zombie

    @property
    def failed(self) -> bool:
        return bool(self.process and self.process.returncode)


def _apart(pid: int, app: App) -> None:
    """A scope of its own, as GNOME and KDE do it: otherwise systemd would end the app together with TerpPilot."""
    bus = _bus()
    if not bus or not os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/nowhere", "systemd/private")):
        return
    try:
        from gi.repository import Gio, GLib
        name = "app-terppilot-" + "".join(c if c.isalnum() or c in "._" else "\\x%02x" % ord(c) for c in app.id if ord(c) < 128) + f"-{pid}.scope"
        props = [("PIDs", GLib.Variant("au", [pid])), ("Description", GLib.Variant("s", app.name)), ("Slice", GLib.Variant("s", "app.slice")), ("CollectMode", GLib.Variant("s", "inactive-or-failed"))]
        bus.call("org.freedesktop.systemd1", "/org/freedesktop/systemd1", "org.freedesktop.systemd1.Manager", "StartTransientUnit", GLib.Variant("(ssa(sv)a(sa(sv)))", (name, "fail", props, [])), None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, None)
    except Exception:
        pass


@functools.lru_cache(200)
def _is_qt5(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            return b"libQt5" in f.read(20_000_000)
    except OSError:
        return False


def _draws_pages(argv: list[str]) -> bool:
    """Is it made with Electron? Such a program has the files of Chromium beside it, whatever its name is."""
    at = shutil.which((_bare(argv) or [""])[0])
    if not at:
        return False
    home = os.path.dirname(os.path.realpath(at))
    return any(os.path.exists(os.path.join(home, f)) for f in ("chrome_100_percent.pak", "resources/app.asar", "resources/default_app.asar"))


def _spawn(argv: list[str], app: App, token: str = "") -> Started:
    env = _environment(token)
    if _bare(argv) and _is_qt5(os.path.realpath(shutil.which(_bare(argv)[0]) or "/")):
        # A Qt 5 app tells nothing about itself on Wayland. As an X11 app it does. Qt 6 is fine.
        if env.get("WAYLAND_DISPLAY") and env.get("DISPLAY") and "QT_QPA_PLATFORM" not in env:
            env["QT_QPA_PLATFORM"] = "xcb;wayland"
    cwd = app.workdir if app.workdir and os.path.isdir(app.workdir) else str(Path.home())
    try:
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True, env=env, cwd=cwd if os.path.isdir(cwd) else "/")
    except (OSError, ValueError) as e:
        raise Trouble(f"{app.name} could not be started: {cut(getattr(e, 'strerror', None) or 'its program does not run', 120)}") from None
    _apart(p.pid, app)
    return Started(app, p)


def _expand(app: App, uris: list[str]) -> list[str]:
    """The Exec line with its % codes filled in. Every address is one word, whatever stands in it."""
    files = [unquote(urlsplit(u).path) if u.startswith("file://") else u for u in uris]
    out: list[str] = []
    used = False
    for w in app.exec:
        if w in ("%U", "%F"):
            out += uris if w == "%U" else files
            used = True
        elif w == "%i":
            out += ["--icon", app.icon] if app.icon else []
        elif w in ("%u", "%f"):
            out += (uris if w == "%u" else files)[:1]
            used = True
        elif "%" in w:
            def fill(m):
                nonlocal used
                c = m[1]
                used = used or c in "uf"
                return {"%": "%", "c": app.name, "k": app.path, "u": (uris or [""])[0], "f": (files or [""])[0]}.get(c, "")
            out.append(re.sub(r"%(.)", fill, w))
        else:
            out.append(w)
    return out if used else out + uris


# ---- all of them ----

class Apps:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._files: dict[str, tuple[tuple, App | None, bool]] = {}         # path: what it looked like, what it holds, and whether it takes the app away
        self._stamp: tuple = ()
        self._scanned = 0.0
        self._all: dict[str, App] = {}                                      # by id, in small letters
        self._classes: dict[str, App] = {}
        self._programs: dict[str, list[App]] = {}
        self._folders: list[str] = []
        self._found: dict[tuple, App | Ambiguous | None] = {}
        self._heard: dict[str, list[App]] = {}
        self._learned: dict[str, str] = {}                                  # what a window calls itself, and the id of its app
        self._pids: dict[tuple, App | None] = {}
        self.running = lambda: []                                           # the desktop gives the apps that have a window

    # -- looking --

    def _look(self) -> tuple:
        """Every folder and when it changed. Some twenty stat calls, so this is done before each question."""
        out: list = [os.environ.get(k) for k in ("LANG", "LC_ALL", "LC_MESSAGES", "LANGUAGE", "XDG_CURRENT_DESKTOP", "XDG_DATA_HOME", "XDG_DATA_DIRS", "PATH", "HOME")]
        for d in dict.fromkeys(_dirs() + self._folders):
            try:
                out.append((d, os.stat(d).st_mtime_ns, os.path.realpath(d) if d.startswith(("/nix", "/run", "/etc")) or "nix" in d else ""))
            except OSError:
                pass
        return tuple(out)

    def refresh(self, force: bool = False) -> None:
        with self._lock:
            now = self._look()
            if not force and now == self._stamp and time.monotonic() - self._scanned < 300:
                return
            if now[:9] != self._stamp[:9]:
                self._files.clear()                                         # another language or another desktop
            langs, here, folders, seen = _languages(), desktops(), [], {}
            which = functools.lru_cache(None)(lambda p: os.access(p, os.X_OK) if p.startswith("/") else shutil.which(p) is not None)
            files: dict[str, tuple[tuple, App | None, bool]] = {}
            for top in _dirs():
                for at, inner, names in os.walk(top, followlinks=True):
                    if at[len(top):].count("/") >= 3:
                        inner[:] = []
                    folders.append(at)
                    for n in sorted(names):
                        if not n.endswith(".desktop"):
                            continue
                        path = f"{at}/{n}"
                        key = path[len(top) + 1:-8].replace("/", "-")
                        if key.lower() in seen:
                            continue                                        # one that is nearer to the user wins
                        try:
                            st = os.stat(path)
                        except OSError:
                            continue
                        mark = (st.st_mtime_ns, st.st_size, st.st_ino)
                        old = self._files.get(path)
                        files[path] = old if old and old[0] == mark and (old[1] or old[2]) else (mark, *self._read(path, key, langs, here, which))
                        if files[path][1] or files[path][2]:
                            seen[key.lower()] = files[path][1]
            self._files, self._folders = files, folders
            self._all = {k: a for k, a in seen.items() if a}
            self._classes, self._programs = {}, {}
            for a in sorted(self._all.values(), key=lambda a: (a.hidden, len(a.exec))):
                if a.wmclass:
                    self._classes.setdefault(a.wmclass.lower(), a)
                if a.program and a.program not in _WRAPPERS:
                    self._programs.setdefault(a.program.lower(), []).append(a)
            self._found.clear()
            self._heard.clear()
            self._pids.clear()
            self._stamp, self._scanned = self._look(), time.monotonic()
            if time.time_ns() - max((x[1] for x in self._stamp[9:]), default=0) < 20_000_000:
                self._stamp = self._stamp[:9]                                 # the clock of files goes in steps: what comes right after this could bear the same time

    @staticmethod
    def _read(path: str, key: str, langs: list[str], here: list[str], which) -> tuple[App | None, bool]:
        e = read_entry(path)
        on = lambda k: e.get(k, "").lower() == "true"
        if on("Hidden"):
            return None, True                                               # taken away on purpose: one of the same name further down stays away, too
        if e.get("Type") != "Application" or not e.get("Name"):
            return None, False
        argv = split_exec(unescape(e.get("Exec", "")))
        first = _bare(argv)
        gone = bool(e.get("TryExec")) and not which(unescape(e["TryExec"])) or bool(first) and not which(first[0])
        if gone or not argv and not on("DBusActivatable"):
            return None, False
        own = lambda k: next((unescape(e[f"{k}[{x}]"]) for x in langs if e.get(f"{k}[{x}]")), unescape(e.get(k, "")))
        listed = lambda v: [x for x in v.split(";") if x.strip()]
        only, never = {x.lower() for x in listed(e.get("OnlyShowIn", ""))}, {x.lower() for x in listed(e.get("NotShowIn", ""))}
        excluded = bool(only and not only.intersection(here) or never.intersection(here))
        both = lambda k: tuple(dict.fromkeys(x for x in (fold(own(k)), fold(unescape(e.get(k, "")))) if x))
        return App(id=key, name=flat(own("Name")), path=path, exec=argv, names=tuple(dict.fromkeys(both("Name") + both("X-GNOME-FullName"))), kinds=both("GenericName"),
                   keywords=frozenset(fold(k) for k in listed(own("Keywords")) + listed(e.get("Keywords", ""))) - {""}, categories=frozenset(listed(e.get("Categories", ""))), mimes=frozenset(listed(e.get("MimeType", ""))),
                   wmclass=e.get("StartupWMClass", ""), icon=e.get("Icon", ""), hidden=on("NoDisplay") or excluded, no_display_only=on("NoDisplay") and not excluded,
                   dbus=on("DBusActivatable"), terminal=on("Terminal"), workdir=unescape(e.get("Path", ""))), False

    def all(self, hidden: bool = False) -> list[App]:
        self.refresh()
        return [a for a in self._all.values() if hidden or not a.hidden]

    def names(self) -> list[str]:
        """For the ears."""
        return list(dict.fromkeys(a.name for a in self.all()))

    def get(self, id: str) -> App | None:
        self.refresh()
        return self._all.get(id.lower().removesuffix(".desktop"))

    # -- which one is meant --

    def find(self, name: str, loose: bool = True) -> App | None:
        """The app somebody means. `loose` also takes a word it only has among its keywords, such as "spreadsheet"."""
        if not name or len(name) > 100 or "/" in name or "://" in name:
            return None
        self.refresh()
        up = _Up(self.running)
        key = (name, loose, self._defaults_stamp())
        with self._lock:
            got = self._found.get(key, self)
        if got is self:
            try:
                got = self._find(plain(name), up, loose)
            except Ambiguous as e:
                got = e
            if not up.asked:                                                # what depends on the open windows is found out anew each time
                with self._lock:
                    if len(self._found) > 500:
                        self._found.clear()
                    self._found[key] = got
        if isinstance(got, Ambiguous):
            raise Ambiguous(got.apps)
        return got

    def _find(self, want: str, up: "_Up", loose: bool) -> App | None:
        if not want:
            return None
        shown = self.all()
        if _SAID.get(want) is ROLES["browser"] and _omarchy():
            # A launcher called "Browser" must not outrank the browser it forwards to.
            shown = [a for a in shown if a.id != "omarchy-browser"]
        # Spaces inside words are optional, but 2.2 and 22 are distinct versions.
        numbers = re.findall(r"\d+", want)

        def compact(value: str) -> str:
            if not numbers or " " not in value:
                return value.replace(" ", "")
            return re.sub(r"(?<!\d) | (?!\d)", "", value)

        tight = compact(want)
        def exact(w: str) -> list[App]:
            t = compact(w)
            return [a for a in shown if any(n == w or compact(n) == t for n in a.names)]
        # by its name, by what people call it, by its program, by its job
        if got := exact(want):
            return self._one(got, up)
        for other in NICKNAMES.get(want) or _TIGHT.get(tight, ()):
            if got := exact(other):
                return self._one(got, up)
        if want in ("libreoffice", "libre office") and (a := self._all.get("libreoffice-startcenter")):
            return a
        if got := [a for a in shown if tight in (compact(fold(a.program)), compact(_tail(a)), compact(fold(a.id)))]:
            plainest = [a for a in got if len(a.exec) == min(len(b.exec) for b in got)]
            return self._one(plainest, up)
        if want in ("activity", "music tui") and _omarchy():
            app = self.get("btop" if want == "activity" else "cliamp")
            if app and not app.hidden:
                return app
            if want == "activity" and shutil.which("btop"):
                monitors = [a for a in shown if "activity monitor" in a.names and len(a.exec) == 2
                            and os.path.basename(a.exec[0]) == "omarchy-launch-tui" and a.exec[1] == "btop"]
                if len(monitors) > 1:
                    raise Ambiguous(monitors)
                if monitors:
                    return monitors[0]
            return None
        if role := _SAID.get(want):
            if got := self.role(role, up):
                return got
        if got := [a for a in shown if want in a.kinds]:
            return self._one(got, up)
        if role or want in _VENDORS or len(tight) < 3:
            return None
        # Never substitute a different numeric edition by prefix, word set or sound.
        if numbers:
            shown = [a for a in shown if any(re.findall(r"\d+", n) == numbers for n in a.names)]
        # by a part of its name, in whole words
        ends = [a for a in shown if any(n.startswith(want + " ") or n.endswith(" " + want) for n in a.names)]
        if ends:
            return self._one(ends, up)
        words = set(want.split())
        if len(words) > 1 and (got := [a for a in shown if any(words <= set((n + " " + " ".join(a.kinds)).split()) for n in a.names)]):
            return self._one(got, up)
        # Don't mistake an explicit longer name for a typo in a shorter one.
        # Exact names, aliases, programs and roles have already had their turn.
        if any(want.startswith(n + " ") for a in shown for n in (*a.names, _tail(a)) if n):
            return None
        if numbers:
            return None
        # The phonetic and prefix heuristics below are for Latin spellings.
        # A different final character may be the only distinction between two apps.
        if not want.isascii() and any(c.isalpha() and not unicodedata.name(c, '').startswith('LATIN ') for c in want):
            return None
        close = self._misheard(want, shown)
        if close:
            try:
                return self._one(close, up)
            except Ambiguous:
                return None
        # "B Brows": half heard. It counts for an app that is open
        half = {a.id: a for a in up if any(_half(want, n) for n in a.names)}
        if len(half) == 1:
            return next(iter(half.values()))
        if loose and len(tight) > 3 and (got := [a for a in shown if want in a.keywords or want.endswith("s") and want[:-1] in a.keywords]):
            return self._one(got, up)
        return None

    def _misheard(self, want: str, shown: list[App]) -> list[App]:
        """The apps whose name is nearly this, or sounds like it."""
        with self._lock:
            if want in self._heard:
                return self._heard[want]
        close, tight = [], want.replace(" ", "")
        for a in shown:
            for n in (*a.names, _tail(a)):
                b = n.replace(" ", "")
                if min(len(b), len(tight)) > 3 and b[0] == tight[0] and abs(len(b) - len(tight)) <= .4 * max(len(b), len(tight)) and (alike(n, want, .84) or alike(b, tight, .84)):
                    close.append(a)
                    break
        if not close:
            s = sound(want)
            close = [a for a in shown if len(s) > 2 and any(sound(n) == s and min(len(n), len(want)) > 3 and alike(n.replace(" ", ""), tight, .5) for n in (*a.names, _tail(a)))]
        with self._lock:
            if len(self._heard) > 500:
                self._heard.clear()
            self._heard[want] = close
        return close

    def _one(self, fits: list[App], up: "_Up") -> App:
        """The only one that fits, or the only one of them that is open, or the one that belongs to this desktop. Otherwise it has to be asked."""
        fits = list({a.id: a for a in fits}.values())
        if len(fits) > 1:
            kept: list[App] = []
            for a in fits:                                                  # the same app from two shops: the first place wins, unless the other one is open
                twin = next((i for i, b in enumerate(kept) if _same(a, b)), None)
                if twin is None:
                    kept.append(a)
                elif a in up and kept[twin] not in up:
                    kept[twin] = a
            fits = kept
        if len(fits) > 1:
            opened = [a for a in fits if a in up]
            if len(opened) == 1:
                return opened[0]
            ours = [i.lower() for r in ROLES.values() for d, ids in r.home if d in desktops() for i in ids]
            mine = [a for a in fits if a.id.lower() in ours]
            if len(mine) == 1:
                return mine[0]
            raise Ambiguous(fits)
        return fits[0]

    def role(self, role: Role | str, up: "_Up | None" = None) -> App | None:
        """The app for a job: the user's default first, then the one of this desktop, then the only one there is."""
        r = ROLES[role] if isinstance(role, str) else role
        if r is ROLES["terminal"] and (a := self._terminal()):
            return a
        omarchy = _omarchy()
        if omarchy and r is ROLES["browser"]:
            if a := self._preferred_browser(launcher=True):
                return a
        elif r.mime and (a := self.default(r.mime)):
            # The configured text/plain handler may be deliberately absent from the menu.
            if (omarchy and r is ROLES["text editor"] and a.no_display_only and a.id == _OMARCHY[r]
                    and "TextEditor" in a.categories and a.exec and os.path.basename(a.exec[0]) == a.id):
                return a
            if not (omarchy and a.hidden):
                # General media players such as VLC often omit the Music category.
                if omarchy and r is ROLES["music"] and "Player" in a.categories and (r.mime in a.mimes or {"Audio", "AudioVideo"} & a.categories):
                    return a
                if r is ROLES["browser"] or not r.categories or set(r.categories) & a.categories or r.mime == "inode/directory" and "FileManager" in a.categories or a.id.lower() in (i.lower() for _, ids in r.home for i in ids):
                    return a
        if omarchy and (target := _OMARCHY.get(r)) and (a := self.get(target)) and not a.hidden:
            return a
        for d in desktops():
            for i in dict(r.home).get(d, ()):
                if a := self.get(i):
                    return a
        known = [a for _, ids in r.home for i in ids if (a := self.get(i)) and not a.hidden]
        if r is ROLES["settings"]:
            fits = known                                                    # hundreds of small panels are in that category
        else:
            fits = [a for a in self.all() if set(r.categories) & a.categories and not re.search(r"(?i)client$|-server$", a.id)] or known
        return self._one(fits, up or _Up(self.running)) if fits else None

    def _terminal(self) -> App | None:
        config = os.environ.get("XDG_CONFIG_HOME") or f"{Path.home()}/.config"
        for n in [f"{d}-xdg-terminals.list" for d in desktops()] + ["xdg-terminals.list"]:
            for line in _lines(f"{config}/{n}"):
                if not line.startswith(("#", "-", "/")) and (a := self.get(line.split(":")[0].strip())):
                    return a
        if "kde" in desktops():
            for line in _lines(f"{config}/kdeglobals"):
                if line.startswith("TerminalService=") and (a := self.get(line.split("=", 1)[1])):
                    return a
        chosen = os.path.basename(os.path.realpath("/etc/alternatives/x-terminal-emulator")).lower()          # Debian and Ubuntu
        if not any(self.get(i) for d in desktops() for i in dict(ROLES["terminal"].home).get(d, ())):
            return self._ran(chosen)
        return None

    # -- defaults --

    def _lists(self) -> list[str]:
        home = os.environ.get("XDG_CONFIG_HOME") or f"{Path.home()}/.config"
        config = [home, *(os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":")]
        return [f"{d}/{n}" for d in config + _dirs() for n in [f"{x}-mimeapps.list" for x in desktops()] + ["mimeapps.list"]] + [f"{d}/defaults.list" for d in _dirs()]

    def _defaults_stamp(self) -> tuple:
        """The user's own list. The others only change together with the folders."""
        home = os.environ.get("XDG_CONFIG_HOME") or f"{Path.home()}/.config"
        out: list = [_browser_program() if _omarchy() else None]
        for n in [f"{x}-{file}" for x in desktops() for file in ("mimeapps.list", "xdg-terminals.list")] + ["mimeapps.list", "xdg-terminals.list", "kdeglobals"]:
            try:
                out.append(os.stat(f"{home}/{n}").st_mtime_ns)
            except OSError:
                out.append(0)
        return tuple(out)

    def default(self, mime: str) -> App | None:
        """What the user chose to open this with, or None if nobody ever chose."""
        self.refresh()
        return self._default_in(mime, self._lists())

    def _default_in(self, mime: str, paths: list[str]) -> App | None:
        for path in paths:
            group = ""
            for line in _lines(path):
                if line.startswith("["):
                    group = line
                elif group == "[Default Applications]" and line.partition("=")[0].strip() == mime:
                    for i in line.partition("=")[2].split(";"):
                        if i.strip() and (a := self.get(i.strip())):
                            return a
        return None

    def _preferred_browser(self, *, launcher: bool) -> App | None:
        for m in ("x-scheme-handler/https", "x-scheme-handler/http", "text/html"):
            a = self.default(m)
            if launcher and a and a.id == "omarchy-browser":
                # Hyprland's URL proxy can hide the user's own choice in mimeapps.list.
                home = os.environ.get("XDG_CONFIG_HOME") or f"{Path.home()}/.config"
                a = self._default_in(m, [f"{home}/mimeapps.list"])
                if not a or a.id == "omarchy-browser" or not a.is_browser:
                    continue
            if a and not (launcher and a.hidden) and (m != "text/html" or a.is_browser):
                return a
        if launcher:
            program = _browser_program()
            fits = [a for a in self._programs.get(program.lower(), ()) if not a.hidden and a.is_browser and a.program == program]
            return fits[0] if len(fits) == 1 else None
        said = os.path.basename((os.environ.get("BROWSER") or "").split(":")[0].split(" ")[0])
        if said and (got := self._programs.get(said.lower())):
            return got[0]
        return None

    def browser(self) -> App | None:
        """The user's browser. If none was chosen: the one that is open, or the only one. With several of them it says so."""
        if a := self._preferred_browser(launcher=False):
            return a
        fits = [a for a in self.all() if a.is_browser]
        return self._one(fits, _Up(self.running)) if fits else None

    # -- folders --

    def places(self) -> dict[str, Path]:
        """What people call the folders in their home: in English, and as the folder is really called."""
        home = Path.home()
        at = {k: home / v for k, v in _DEFAULTS.items()}
        for line in _lines((os.environ.get("XDG_CONFIG_HOME") or f"{home}/.config") + "/user-dirs.dirs"):
            if m := re.fullmatch(r'XDG_(\w+)_DIR="(\$HOME)?/?(.*?)/?"', line):
                at[m[1]] = home / m[3] if m[2] else Path("/" + m[3])
        out = {n: at[k] for n, k in FOLDERS.items() if k in at and at[k] != home}
        for k, p in at.items():
            if p != home:
                out.setdefault(fold(p.name) if k != "MUSIC" else fold(p.name) + " folder", p)
        return {**out, "home": home, "home folder": home}

    def folder(self, name: str) -> Path | None:
        """A folder of the user by its name. "Projects folder" also finds ~/Projects, but only when it is called a folder."""
        w, said = fold(name), re.search(r"\b(?:folder|directory)$", fold(name))
        w = re.sub(r"^(?:(?:the|my) )+", "", w)
        short = re.sub(r"^folder | (?:folder|directory)$", "", w)
        places = self.places()
        got = places.get(w) or places.get(short + " folder" if short == "music" and said else short)
        if got is None and (said or w.startswith("folder ")):
            try:
                fits = [Path(e.path) for e in os.scandir(Path.home()) if not e.name.startswith(".") and e.is_dir() and fold(e.name).replace(" ", "") == short.replace(" ", "")]
            except OSError:
                fits = []
            got = fits[0] if len(fits) == 1 else None
        return got if got and got.is_dir() else None

    # -- starting --

    @staticmethod
    def _launch_key(app: App | None) -> tuple | None:
        if app is None:
            return None
        return (app.id, app.name, app.path, tuple(app.exec), app.icon, app.hidden,
                app.no_display_only, app.dbus, app.terminal, app.workdir)

    def launch_identity(self, name: str) -> tuple | None:
        """Capture the target before a step may wait for confirmation."""
        return self._launch_key(self.find(name)) if not self.folder(name) else None

    def _check_launch(self, app: App) -> None:
        live = self.get(app.id)
        # Directory timestamps miss in-place edits. Read only the selected entry again.
        if live and live.path:
            def available(program):
                return os.access(program, os.X_OK) if program.startswith("/") else shutil.which(program) is not None

            live, _ = self._read(live.path, live.id, _languages(), desktops(), available)
        if self._launch_key(live) != self._launch_key(app):
            with self._lock:
                self._stamp = ()  # Let a fresh request see an edited file, even if its timestamp was restored.
            raise Trouble(f"{app.name} could not be started: the installed app changed. Please ask again.")

    def start(self, app: App, token: str = "") -> Started:
        self._check_launch(app)
        return self._start(app, [], token)

    def show(self, folder: Path, token: str = "") -> Started:
        """Opens a folder that `folder` gave, in the file manager."""
        if not folder.is_dir():
            raise Trouble("that folder is not there")
        app = self.role("files")
        if not app:
            raise Trouble("there is no file manager")
        return self._start(app, [folder.resolve().as_uri()], token)

    def browse(self, url: str, app: App | None = None, token: str = "") -> Started:
        """Opens an address in that browser, or in the user's. A mailto address goes to the mail program."""
        good = address(url)
        if not good:
            raise Trouble("that is not a web address I can open")
        if good.startswith("mailto:"):
            app = self.default("x-scheme-handler/mailto") or self.role("mail")
        app = app or self.browser()
        if not app:
            raise Trouble("there is no mail program" if good.startswith("mailto:") else "there is no browser")
        return self._start(app, [good], token)

    def _start(self, app: App, uris: list[str], token: str) -> Started:
        if app.terminal:
            return _spawn(self._in_terminal(_expand(app, uris)), app, token)
        if app.dbus and re.fullmatch(r"[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*)+", app.id):
            if self._activate(app, uris, token):
                return Started(app)
            if not uris:  # D-Bus can take seconds before falling back to Exec.
                self._check_launch(app)
        if not app.exec:
            raise Trouble(f"{app.name} could not be started")
        argv = _expand(app, uris)
        if _CHROMIUM.search(app.program) or _ELECTRON.search(app.program) or _CHROMIUM.search(app.id) or _ELECTRON.search(app.id) or _draws_pages(argv):
            at = len(argv) - len(_bare(argv)) + 1               # right behind the program: what comes after the folder of an Electron app is for the app
            if "@@u" not in argv:
                argv[at if os.path.basename(argv[at - 1]) not in _WRAPPERS - {"electron"} else len(argv) - len(uris):0] = ["--force-renderer-accessibility"]
            elif "@@u" in argv:
                argv.insert(argv.index("@@u"), "--force-renderer-accessibility")
        return _spawn(argv, app, token)

    @staticmethod
    def _activate(app: App, uris: list[str], token: str) -> bool:
        """Asks the app itself over D-Bus. False: it has to be started the other way. That is better for one that does not run yet: the bus may not know which screen there is."""
        bus = _bus()
        if not bus:
            return False
        from gi.repository import Gio, GLib
        if app.exec:
            try:
                if not bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (app.id,)), None, Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]:
                    return False
            except GLib.Error:
                return False
        data = {"desktop-startup-id": GLib.Variant("s", token), "activation-token": GLib.Variant("s", token)} if token else {}
        args = GLib.Variant("(asa{sv})", (uris, data)) if uris else GLib.Variant("(a{sv})", (data,))
        gate, bad = threading.Event(), []
        def ask():
            try:
                bus.call_sync(app.id, "/" + app.id.replace(".", "/").replace("-", "_"), "org.freedesktop.Application", "Open" if uris else "Activate", args, None, Gio.DBusCallFlags.NONE, 20000, None)
            except GLib.Error as e:
                bad.append(e)
            gate.set()
        threading.Thread(target=ask, daemon=True, name="terp-activate").start()
        if not gate.wait(3):
            return True                                                     # it is on its way. Starting it once more could give two
        if not bad:
            return True
        e = bad[0]
        return e.matches(Gio.dbus_error_quark(), Gio.DBusError.NO_REPLY) or e.matches(Gio.dbus_error_quark(), Gio.DBusError.TIMEOUT) or e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT)

    def _in_terminal(self, argv: list[str]) -> list[str]:
        if at := shutil.which("xdg-terminal-exec"):
            return [at, *argv]
        try:
            term = self.role("terminal")
        except Ambiguous as e:
            term = e.apps[0]
        if not term or not term.exec:
            raise Trouble("this one needs a terminal, and there is none")
        lead = [w for w in term.exec if not w.startswith("%")]
        how = {"gnome-terminal": ["--"], "ptyxis": ["--"], "kgx": ["--"], "foot": [], "footclient": [], "kitty": [], "wezterm": ["start", "--"], "xfce4-terminal": ["-x"], "mate-terminal": ["-x"]}.get(term.program, ["-e"])
        return [*lead, *how, *argv]

    # -- windows --

    def unique_owner(self, bundle: str) -> App | None:
        """Only an installed identity, never owner()'s learned names or tie-breakers."""
        n = bundle.lower().removesuffix(".desktop")
        if not n:
            return None
        self.refresh()
        with self._lock:
            # _classes only keeps its first hit. A second declaration, even a
            # hidden one, makes this window ambiguous.
            owner = None
            for a in self._all.values():
                key = a.id.lower()
                if n in (key, key.rsplit(".", 1)[-1], a.wmclass.lower()) or key == n.replace(" ", "-"):
                    if owner:
                        return None
                    owner = a
            programs = self._programs.get(n, ())
            if not owner:
                if len(programs) != 1:
                    return None
                owner = programs[0]

            argv = _bare(owner.exec)
            program_name = os.path.basename(argv[0]) if argv else ""
            fields = ("%u", "%U", "%f", "%F")
            main = program_name == n and all(arg in fields for arg in argv[1:])
            for other in programs:
                if other is owner:
                    continue
                # Only KDE's module shortcuts identify the same settings app.
                # Other hidden modes (e.g. a terminal profile) can own this window.
                if not (main and n == "systemsettings" == owner.id.lower() and not owner.hidden
                        and other.hidden and not other.wmclass and re.fullmatch(r"kcm_[A-Za-z0-9][A-Za-z0-9_-]*", other.id)
                        and other.exec == [argv[0], other.id]):
                    return None

            # Steam is both a native client and a wrapper for games. Only the
            # client itself can identify its window by the wrapper's name.
            if any(arg == "-applaunch" or arg.lower().startswith("steam://") for arg in argv):
                return None
            if n in _WRAPPERS or re.fullmatch(r"python[\d.]*", n) or program_name == "steam":
                if not (main and n == "steam" and owner.id.lower() == owner.wmclass.lower() == n):
                    return None
            return owner

    def owner(self, pid: int = 0, *names: str) -> App | None:
        """The app a window belongs to: by its app id or its class, whatever is known, and by its process."""
        self.refresh()
        said = [n.lower().removesuffix(".desktop") for n in names if n]
        key = (pid, _born(pid) if pid else 0, *said)
        with self._lock:
            if key in self._pids:
                return self._pids[key]
        got = next((a for n in said if (a := self._called(n))), None) or next((a for n in said if (a := self._all.get(self._learned.get(n, "")))), None) or (self._of_process(pid) if pid > 1 else None)
        with self._lock:
            if len(self._pids) > 1000:
                self._pids.clear()
            self._pids[key] = got
        return got

    def learn(self, name: str, app: App) -> None:
        """This app was started and its window calls itself something that no .desktop file knows."""
        n = name.lower().removesuffix(".desktop")
        if n and n not in _WRAPPERS and not self._called(n):
            with self._lock:
                self._learned[n] = app.id.lower()
                self._pids.clear()

    def _called(self, n: str) -> App | None:
        if a := self._classes.get(n) or self._all.get(n) or self._all.get(n.replace(" ", "-")):
            return a
        tails = [a for i, a in self._all.items() if i.rsplit(".", 1)[-1] == n and "." in i]
        if len(tails) == 1:
            return tails[0]
        return self._ran(n)

    def _ran(self, n: str) -> App | None:
        """By the program. LibreOffice's parts share one, so then only the plainest counts, if there is a plainest."""
        got = self._programs.get(n) or []
        shown = [a for a in got if not a.hidden] or got
        least = [a for a in shown if len(a.exec) == len(shown[0].exec)] if shown else []
        return shown[0] if len(least) == 1 or shown and all(_same(a, shown[0]) for a in least) else None

    def _of_process(self, pid: int) -> App | None:
        def text(p: str) -> str:
            try:
                return Path(f"/proc/{pid}/{p}").read_bytes()[:20000].decode(errors="replace")
            except OSError:
                return ""
        if m := re.search(r"^name=(.+)$", text("root/.flatpak-info"), re.M):
            if a := self._all.get(m[1].strip().lower()):
                return a
        group = text("cgroup")
        if m := re.search(r"/snap\.([\w-]+)\.([\w-]+?)[.-][0-9a-f-]*\.?(?:scope|service)", group):
            if a := self._all.get(f"{m[1]}_{m[2]}".lower()):
                return a
        if m := re.search(r"/app-(.+?)(?:-\d+|@[^/]*)?\.(?:scope|service)\s*$", group.strip()):
            name = re.sub(r"\\x([0-9a-f]{2})", lambda x: chr(int(x[1], 16)), m[1]).lower()
            for n in (name, name.partition("-")[2]):
                if n and (a := self._all.get(n)) and not (a.categories & {"TerminalEmulator"} and a.program != os.path.basename(text("cmdline").split("\0")[0])):         # what was typed in a terminal is not the terminal
                    return a
        argv = [x for x in text("cmdline").split("\0") if x]
        try:
            exe = os.path.basename(os.readlink(f"/proc/{pid}/exe")).removesuffix(" (deleted)")
        except OSError:
            exe = ""
        for n in dict.fromkeys(x.lower() for x in (program(argv), exe, exe.removesuffix("-bin").removesuffix(".bin")) if x):
            if n not in _WRAPPERS and (a := self._ran(n) or self._all.get(n)):
                return a
        return None


class _Up:
    """The apps that have a window. Asking the window manager takes time, so it is asked only when that decides something."""
    def __init__(self, ask):
        self._ask, self._got, self.asked = ask, [], False

    def __iter__(self):
        if not self.asked:
            self.asked, self._got = True, [a for a in self._ask() if a]
        return iter(self._got)

    def __contains__(self, a) -> bool:
        return any(a is b for b in self)


def _half(said: str, name: str) -> bool:
    """Is each word the beginning of the word there?"""
    a, b = said.split(), name.split()
    return len(a) > 1 and len(a) == len(b) and len(said) > 4 and all(y.startswith(x) for x, y in zip(a, b))


def _tail(a: App) -> str:
    """The last word of its id: "nautilus"."""
    return fold(a.id.rsplit(".", 1)[-1])


def _same(a: App, b: App) -> bool:
    """One app that is installed twice, such as Firefox as a package and as a Flatpak."""
    if a.names[:1] != b.names[:1]:
        return False
    t = lambda x: {x.id.lower(), x.id.rsplit(".", 1)[-1].lower(), x.id.rsplit("_", 1)[-1].lower(), x.program.lower(), x.program.rsplit(".", 1)[-1].lower()} - _WRAPPERS - {""}
    return bool(t(a) & t(b))


def _born(pid: int) -> str:
    """When a process began, so that a number that is used again is not mistaken for the old one."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(errors="replace").rpartition(")")[2].split()[19]
    except (OSError, IndexError):
        return ""


def _lines(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return [x.strip() for x in f.read(1_000_000).splitlines() if x.strip()]
    except OSError:
        return []
