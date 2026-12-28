"""Which folder the user's project is. The title of an editor says only its name, "user.py - shop - Visual Studio Code", so the editors' own lists of what was opened say where that is.

Titles and terminals only choose among folders on this PC. A place in the network is never touched because of them: asking for it alone would tell somebody there who is asking.
"""
import json
import os
import re
from pathlib import Path

from .match import Names

# program: (what it is called, its folder in AppData, its command, its program file)
CODES = {"code": ("VS Code", "Code", "code", "Code.exe"), "cursor": ("Cursor", "Cursor", "cursor", "Cursor.exe"), "windsurf": ("Windsurf", "Windsurf", "windsurf", "Windsurf.exe"),
         "vscodium": ("VSCodium", "VSCodium", "codium", "VSCodium.exe"), "code - insiders": ("VS Code Insiders", "Code - Insiders", "code-insiders", "Code - Insiders.exe")}
LONG = {"visual studio code": "code", "vs code": "code", "visual studio code - insiders": "code - insiders", "codium": "vscodium"}
OTHERS = re.compile(r"(?:idea|pycharm|webstorm|rider|clion|goland|phpstorm|rubymine|rustrover|datagrip|studio)(?:64)?|devenv|visual studio|microsoft visual studio|notepad\+\+|sublime_text|sublime text|zed|nvim|neovide|gvim|intellij idea.*|pycharm.*")
TERMINALS = {"windowsterminal", "windows terminal", "terminal", "wt", "cmd", "command prompt", "powershell", "windows powershell", "pwsh", "powershell 7", "conhost", "openconsole", "alacritty", "wezterm-gui", "wezterm", "mintty", "git bash", "hyper", "warp"}
AWAY = re.compile(r"\[(?:SSH|WSL|Dev Container|Container|Codespaces)\b[^\]]*\]", re.I)
ROOTS = ("source/repos", "repos", "projects", "code", "dev", "src", "git", "github", "workspace", "documents/github", "documents", "desktop", "")
PATHS = re.compile(r"(?<![\w\\/])(?:[A-Za-z]:[\\/][^<>|?*\"\n\r]*|/(?:[a-z]/)?[^<>|?*\"\n\r:]+|~[\\/][^<>|?*\"\n\r]*)")
home = Path.home


def program(window):
    app = re.sub(r"\.exe$", "", str(getattr(window, "app", "") or "").casefold())
    return LONG.get(app, app)


class Seen:
    """A window as the list of windows knows it: which program, and its title."""
    term = None

    def __init__(self, x):
        self.app, self.title = x.get("app_name"), str(x.get("title") or "")


def edits(window):
    """Is it a program that people write code in?"""
    return bool(window) and (program(window) in CODES or bool(OTHERS.fullmatch(program(window))))


def types(window):
    return bool(window) and program(window) in TERMINALS


def far(path):
    """Is it in the network? Windows takes both kinds of slash for that, also mixed."""
    return str(path)[:2].replace("/", "\\") == "\\\\"


def good(path):
    """The folder, if it can be a project: on this PC, there, and neither a whole drive nor all the user has."""
    text = str(path)
    if not text or far(text) or "\0" in text or not os.path.isabs(text):
        return None
    try:
        path = Path(os.path.realpath(text))
        if far(path) or not path.is_dir() or path == Path(path.anchor) or home().resolve().is_relative_to(path):
            return None
    except (OSError, ValueError, RuntimeError):
        return None
    return path


def unquoted(uri):
    """file:///c%3A/Users/you/shop as a path, or nothing when it is on another PC."""
    if not isinstance(uri, str) or not uri.startswith("file:///"):
        return None
    text = re.sub(rb"%([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), uri[7:].encode()).decode("utf-8", "replace")
    return text[1:] if re.match(r"/[A-Za-z]:", text) else text


def opened():
    """The folders that were open in an editor, the newest first."""
    base, out = os.environ.get("APPDATA") or "", []
    if not base:
        return out
    for _, folder, _, _ in CODES.values():
        try:
            rows = [(p.stat().st_mtime, p) for p in (Path(base) / folder / "User" / "workspaceStorage").glob("*/workspace.json")]
        except OSError:
            continue
        for when, p in sorted(rows, reverse=True)[:300]:
            try:
                said = json.loads(p.read_bytes()[:20_000]) if p.stat().st_size < 20_000 else {}
            except (OSError, ValueError):
                continue
            if isinstance(said, dict) and (path := unquoted(said.get("folder"))):
                out.append((when, path))
    try:
        lists = list((Path(base) / "JetBrains").glob("*/options/recentProjects.xml"))[:30]
    except OSError:
        lists = []
    for p in lists:
        try:
            out += [(p.stat().st_mtime, x.replace("$USER_HOME$", str(home()))) for x in re.findall(r'<entry key="([^"&]{3,400})"', p.read_text("utf-8", "replace")[:500_000])]
        except OSError:
            continue
    return list(dict.fromkeys(path for _, path in sorted(out, key=lambda x: -x[0])))


def around(kept=()):
    """Every folder that may be meant by a name: those named before, those that were open in an editor, and what lies where projects usually lie."""
    out = list(kept) + opened()
    for root in ROOTS:
        try:
            with os.scandir(home() / root) as rows:
                out += [e.path for e, _ in zip((e for e in rows if not e.name.startswith((".", "$")) and e.is_dir()), range(400))]
        except OSError:
            continue
    return list(dict.fromkeys(os.path.normpath(x) for x in out if not far(x)))


def last(path):
    return re.split(r"[\\/]", str(path).rstrip("\\/"))[-1]


def top(path):
    """The project that a folder lies in: where its .git is, or the folder itself."""
    path = good(path)
    if path:
        for up in (path, *path.parents):
            try:
                if (up / ".git").exists():
                    return good(up) or path
            except OSError:
                break
    return path


def in_text(text):
    """A folder that is written out in a title or in front of a cursor."""
    for m in PATHS.finditer(str(text)[:600]):
        x = m[0].strip()
        if x.startswith("~"):
            x = str(home()) + x[1:]
        if os.name == "nt" and (drive := re.match(r"/([a-z])/", x)):       # how Git Bash writes C:\
            x = f"{drive[1]}:/{x[3:]}"
        for cut in [x, *(x[:n.start()] for n in reversed(list(re.finditer(r"[\\/>]| [-–—(] ", x))))][:12]:
            cut = cut.rstrip(" >$#")
            if path := good(cut) or good(os.path.dirname(cut)):
                return top(path)
    return None


def of(window, title, kept=()):
    """The project in this window, or nothing. Raises when it is one that cannot be read from here."""
    title = str(title or "").replace("\u25cf", "").strip()
    if types(window):
        term = getattr(window, "term", None)
        rows, at = list(getattr(term, "lines", None) or []), getattr(term, "at", None)
        line = rows[at] if isinstance(at, int) and 0 <= at < len(rows) else ""
        return in_text(line) or in_text(title)
    if not edits(window):
        return None
    if AWAY.search(title):
        raise RuntimeError("that project is on another computer or in a container, and I can only look at files on this PC")
    if path := in_text(title):
        return path
    parts = [re.sub(r" \((?:workspace|administrator)\)$| \[administrator\]$", "", x.strip(), flags=re.I) for x in re.split(r" [-–—] ", title)]
    names, there = [x for x in parts if x and x.casefold() not in LONG], around(kept)
    for name in reversed(names):                # the file stands in front, the project behind it
        fits = [p for p in map(good, (x for x in there if last(x).casefold() == name.casefold())) if p]
        fits = list(dict.fromkeys(fits))
        if len(fits) > 1:                       # the one that has the file which is open
            fits = [p for p in fits if any((p / x).is_file() for x in names if x != name and not re.search(r"[\\/:]", x))] or fits
        if len(fits) > 1 and last(fits[0].parent) != last(fits[1].parent):
            raise RuntimeError(f"there are {len(fits)} projects called {name}: in {' and in '.join(last(p.parent) for p in fits[:3])}. Tell me which folder you mean")
        if fits:
            return fits[0]
    return None


def called(name, kept=()):
    """The folder somebody names: "terp pilot", or the whole path."""
    name = str(name).strip().strip('"')
    if re.match(r"[A-Za-z]:[\\/]|[~/\\]", name):
        path = good(str(home()) + name[1:] if name[:1] == "~" else name)
        if not path:
            raise RuntimeError("that is no project folder on this PC that I can look through")
        return path
    there = {}
    for x in around(kept):
        there.setdefault(last(x), []).append(x)
    fits = [(sure, p) for sure, n in Names(there).ask(re.sub(r"^(?:the|my) | (?:project|repo|repository|folder)$", "", name.casefold()))[:5] if sure > .75 for p in dict.fromkeys(filter(None, map(good, there[n])))]
    if not fits:
        raise RuntimeError(f"I know no project that sounds like {name[:60]}. Tell me its whole folder once")
    best = [p for sure, p in fits if sure > fits[0][0] - .03]
    if len(best) > 1:
        raise RuntimeError(f"several folders could be meant: {', '.join(f'{last(p)} in {last(p.parent)}' for p in best[:4])}. Tell me the whole folder")
    return best[0]
