"""Which project is meant: the named one, the one in the window in front, or the last one. What stands in a title or a prompt is only a hint: a folder counts when it is really there."""
import json
import os
import re
import time

from .names import match, squash

EDITOR = re.compile(r"^(?P<rest>.*?)\s[-—–]\s(?:Visual Studio Code(?: - Insiders)?|VSCodium(?: - Insiders)?|Code - OSS|Cursor|Windsurf)(?: \[[^\]]+\])?$", re.S)
JETS = re.compile(r"(?i)pycharm|intellij|\bidea|webstorm|phpstorm|rider|goland|clion|rubymine|rustrover|android studio|studio64|devenv|visual studio(?! code)")
FAR = re.compile(r"\[(?:WSL|SSH|Dev Container|Container|Codespaces|Tunnel)\b[^\]]*\]", re.I)
PROMPTS = [re.compile(x) for x in (r"^(?:\([^)]*\) ?)*PS (?P<p>(?:[A-Za-z]:\\|~)[^<>|\"?*]*)>", r"^(?:\([^)]*\) ?)*(?P<p>[A-Za-z]:\\[^<>|\"?*:]*)>", r"^\S+@\S+ (?:MINGW|UCRT|CLANG|MSYS)\w* (?P<p>[~/].*?)(?: \([^()]*\))?\s*$")]
REMOTE = re.compile(r"^(?:\([^)]*\) ?)*[\w.-]+@[\w.-]+:[~/][^$#]*[$#]")
SIGN = re.compile(r"\s*(?:[$❯λ%>](?: |$)|$)")               # the lower half of a prompt of two rows. "➜  api" is none: that names a folder nobody can find
LIKELY = "source/repos repos projects code dev src git work workspace Documents/GitHub Documents/projects Documents Desktop".split() + [""]
STORES = "Code", "Code - Insiders", "Cursor", "Windsurf", "VSCodium"


def prompt(line):
    """The folder in a prompt, "" when that is on another PC or in WSL, None when it is no prompt."""
    for rule in PROMPTS:
        if m := rule.match(line):
            return m["p"].strip()
    return "" if REMOTE.match(line) else None


def here(term):
    """The folder in the prompt that waits for him now, as prompt() gives it. What stands further up may be of a shell that he has left behind: after "wsl" the last prompt that can be read is still the one of Windows."""
    rows = list(map(str, term.lines[:getattr(term, "at", len(term.lines)) + 1]))
    now = str(getattr(term, "before", "") or "") or (rows[-1] if rows else "")
    if (path := prompt(now)) is not None or not SIGN.match(now) or not now.strip():
        return path
    for row in reversed(rows[-3:-1]):           # the upper half of a prompt has no command behind it
        if (path := prompt(row)) is not None:
            return None if re.search(r"[>$#]\s*\S", row) else path
    return None


def native(path):
    """A folder as this PC writes it, or "" for one that is not on it. Nothing over the network: only asking for such a folder signs him in there."""
    path = os.path.expanduser(str(path).strip().strip('"'))
    if os.name == "nt" and (m := re.match(r"/([A-Za-z])(?:/|$)", path)):
        path = f"{m[1].upper()}:\\{path[3:]}"
    return "" if re.match(r"[\\/]{2}", path) or "\0" in path or not os.path.isabs(path) else os.path.normpath(path)


same = lambda path: os.path.normcase(os.path.normpath(path))


class Places:
    def __init__(self, data):
        self.file, self.home, self.now = data / "projects.json", os.path.expanduser("~"), time.time
        self.apps = os.environ.get("APPDATA") or os.path.join(self.home, ".config")
        self.roots = [d + x for d in ("C:\\", "D:\\") for x in ("dev", "code", "src", "projects", "repos", "git", "work")] if os.name == "nt" else []
        try:
            kept = json.loads(self.file.read_text("utf-8"))
            self.known = {str(k): float(v) for k, v in kept["projects"].items()}
            self.folders = [str(x) for x in kept["folders"]]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.known, self.folders = {}, []

    def keep(self, project="", folder=""):
        """Written down as the last one used, or as a folder where projects lie."""
        if project:
            self.known = {k: v for k, v in self.known.items() if same(k) != same(project)} | {project: self.now()}
            self.known = dict(sorted(self.known.items(), key=lambda x: -x[1])[:200])
        if folder and same(folder) not in map(same, self.folders):
            self.folders.append(folder)
        new = self.file.with_suffix(".new")
        new.write_text(json.dumps(dict(projects=self.known, folders=self.folders), ensure_ascii=False, indent=1), "utf-8")
        new.replace(self.file)

    def there(self):
        """The known ones that are still there, the last one used first."""
        return [k for k, _ in sorted(self.known.items(), key=lambda x: -x[1]) if os.path.exists(os.path.join(k, ".git"))]

    def beneath(self, folder, end):
        """The projects that lie in this folder."""
        out = []
        try:
            with os.scandir(folder) as all_:
                for n, e in enumerate(all_):
                    if n > 500 or time.monotonic() > end:
                        break
                    if e.is_dir() and os.path.exists(os.path.join(e.path, ".git")):
                        out.append(os.path.normpath(e.path))
        except OSError:
            pass
        return out

    def opened(self):
        """What the editors have had open, from their own lists. The title only says a folder's name; these say where it is."""
        rows = []
        for app in STORES:
            try:
                with os.scandir(os.path.join(self.apps, app, "User", "workspaceStorage")) as all_:
                    rows += [(e.stat().st_mtime, os.path.join(e.path, "workspace.json")) for e in all_]
            except OSError:
                pass
        for _, file in sorted(rows, reverse=True)[:200]:
            try:
                with open(file, encoding="utf-8") as f:
                    link = json.loads(f.read(20_000)).get("folder") or ""
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(link, str) and link.startswith("file:///"):
                path = re.sub(rb"%([0-9A-Fa-f]{2})", lambda m: bytes([int(m[1], 16)]), link[7:].encode()).decode("utf-8", "replace")
                if path := native(path[1:] if re.match(r"/[A-Za-z]:", path) else path):
                    yield path

    def all(self):
        """Every project that can be found without searching the disk. {path}, the known ones first."""
        end, out = time.monotonic() + 3, {same(p): p for p in self.there()}
        for path in self.opened():
            if time.monotonic() < end and os.path.exists(os.path.join(path, ".git")):
                out.setdefault(same(path), path)
        for folder in dict.fromkeys([*self.folders, *(os.path.dirname(p) for p in out.values()), *(os.path.join(self.home, *x.split("/")) for x in LIKELY), *self.roots]):
            for path in self.beneath(folder, end):
                out.setdefault(same(path), path)
        return list(out.values())

    def named(self, name, exactly=False):
        """The projects that this name can mean."""
        got = {}
        for path in self.all():
            got.setdefault(os.path.basename(path), []).append(path)
        if exactly:                         # from a title: written, so it does not have to be guessed
            return got.get(name) or [p for k, v in got.items() if k.casefold() == name.casefold() for p in v]
        return [p for k in match(name, got) for p in got[k]]

    def front(self, window):
        """What the window in front says: (kind, value). "path" a folder, "name" the names it may have, "far" for one that is not on this PC, None for nothing."""
        title, term = str(getattr(window, "title", "") or ""), getattr(window, "term", None)
        if term:
            path = here(term)
            return None if path is None else ("path", native(path)) if native(path) else ("far", "")
        if m := EDITOR.match(title):
            if FAR.search(m["rest"]):
                return "far", ""
            bits = re.split(r"\s[-—–]\s", re.sub(r"^[●*•]\s*", "", m["rest"]))
            bits = [re.sub(r" \((?:Workspace|Administrator)\)$", "", b).strip() for b in bits]
            last = range(len(bits) > 1, len(bits))       # the first is the file, unless nothing else is there
            return "name" if len(bits) > 1 else "maybe", [" - ".join(bits[n:to]) for to in (len(bits), len(bits) - 1) for n in reversed(last) if n < to]
        if JETS.search(f"{getattr(window, 'app', '') or ''} {title}") and title:
            if m := re.search(r"\[((?:[A-Za-z]:\\|~|/)[^\]]+)\]", title):
                return "path", native(m[1])
            return "name", [re.split(r"\s[-—–]\s", title)[0].strip()]
        return None


def open_file(window):
    """The file an editor shows, from its title."""
    m = EDITOR.match(str(getattr(window, "title", "") or ""))
    first = re.split(r"\s[-—–]\s", re.sub(r"^[●*•]\s*", "", m["rest"])) if m else []
    return first[0].strip() if len(first) > 1 and squash(first[0]) else ""


def dev(window):
    """Is this a window in which "what did I change" can only mean the code?"""
    return bool(window) and (bool(getattr(window, "term", None)) or bool(EDITOR.match(str(getattr(window, "title", "") or ""))) or bool(JETS.search(str(getattr(window, "app", "") or ""))))
