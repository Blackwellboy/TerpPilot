"""From a name in a stack trace to the file on this PC, and that file in the editor.

What a program prints can name any file, and looking at a network address already tells the other side who asks. So the name is judged before anything is touched,
and only what lies in a project counts that is open in the terminal, or that he opened in his editor himself.
"""
import ctypes
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

NT = os.name == "nt"
CODE = set("""py pyi pyx js jsx mjs cjs ts tsx mts cts vue svelte astro html css scss sass less java kt kts scala groovy gradle cs vb fs go rs c h cc cpp cxx hpp hh hxx ino m mm swift rb erb php pl lua r jl dart ex exs erl hs clj zig
    sql graphql proto json jsonc toml yaml yml xml ini cfg md mdx txt log ps1 psm1 sh bash cmake csproj tf ipynb sol""".split())
ROOTS = (".git", ".hg", "package.json", "pyproject.toml", "setup.py", "requirements.txt", "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "CMakeLists.txt", "Makefile", "composer.json", "Gemfile", ".vscode")
JAVA = ("", "src", "src/main/java", "src/main/kotlin", "src/test/java", "src/test/kotlin", "app/src/main/java", "app/src/main/kotlin")
DEVICE = re.compile(r"(?i)^(?:con|prn|aux|nul|com\d|lpt\d|conin\$|conout\$)(?:\..*)?$")
EDITORS = [("code", "VS Code", "Code.exe", "Microsoft VS Code"), ("cursor", "Cursor", "Cursor.exe", "cursor"), ("windsurf", "Windsurf", "Windsurf.exe", "Windsurf"),
           ("code-insiders", "VS Code Insiders", "Code - Insiders.exe", "Microsoft VS Code Insiders"), ("codium", "VSCodium", "VSCodium.exe", "VSCodium")]
SETTINGS = ("Code", "Cursor", "Windsurf", "Code - Insiders", "VSCodium")
SAFE = re.compile(r"[\w .:\\/+@~$\[\]{}#-]+")               # a .cmd is read by the command line, to which & and % and their kind mean something
unquote = lambda x: re.sub(r"(?:%[0-9A-Fa-f]{2})+", lambda m: bytes.fromhex(m[0].replace("%", "")).decode("utf-8", "replace"), x)


def remote(path):
    """On another PC? Told from the name, and for a letter by what Windows says about the drive, before the file is touched."""
    if re.match(r"^[\\/]{2}", path):
        return True
    return bool(NT and re.match(r"^[A-Za-z]:", path) and ctypes.WinDLL("kernel32").GetDriveTypeW(ctypes.c_wchar_p(path[:2] + "\\")) == 4)


def native(path):
    """/c/dev and WSL's way to write it are C:\\dev, on Windows."""
    m = re.match(r"^(?:/mnt)?/([a-zA-Z])(?=/|$)(.*)", path) if NT else None
    return os.path.normpath(f"{m[1].upper()}:{m[2] or '/'}" if m else os.path.expanduser(path) if re.match(r"^~(?:[\\/]|$)", path) else path)


def named(file):
    """The name without what browsers and bundlers put around it, or nothing when it is no name of a file here."""
    file = re.sub(r"^webpack(?:-internal)?:/+(?:[\w@-]*/)?(?:\([\w-]+\)/)?(?=\./)|^https?://[^/]+/(?:@fs/)?", "", file.strip())
    if m := re.match(r"^file:///?(.*)", file):
        file = unquote(m[1])
        file = file if re.match(r"^[A-Za-z]:", file) else "/" + file.lstrip("/")
    file = re.sub(r"\?[\w=&.%-]*$", "", file)
    rest = file[2:] if re.match(r"^[A-Za-z]:[\\/]", file) else file
    parts = [x for x in re.split(r"[\\/]", rest) if x]
    if not parts or len(file) > 400 or re.match(r"^[\\/]{2}", file) or re.search(r"[\x00-\x1f:*?\"<>|]", rest) or any(DEVICE.match(x) or x != x.rstrip(". ") and x not in (".", "..") for x in parts):
        return ""
    return file if parts[-1].rpartition(".")[2].casefold() in CODE else ""


def real(path):
    return os.path.normcase(os.path.realpath(path))


def under(path, root):
    path, root = real(path), real(root)
    return path != root and path.startswith(root.rstrip("\\/") + os.sep)


def fit(folder):
    """Can this be a project? Not a whole drive, and not all that he has."""
    if not folder or not os.path.isabs(folder) or remote(folder) or not os.path.isdir(folder):
        return False
    home = real(os.path.expanduser("~"))
    return real(folder) != home and not home.startswith(real(folder).rstrip("\\/") + os.sep) and os.path.dirname(real(folder)) != real(folder)


def project(folder):
    """The project that the terminal stands in: the first folder upwards that looks like the top of one."""
    for d in [Path(folder), *Path(folder).parents][:12] if fit(folder) else ():
        if not fit(str(d)):
            break
        if any((d / x).exists() for x in ROOTS):
            return str(d)
    return ""


def opened():
    """The folders he opened in his editor. It keeps a list of them."""
    out, base = [], Path(os.environ.get("APPDATA") or Path.home() / ".config")
    for name in SETTINGS:
        try:
            data = (base / name / "User" / "globalStorage" / "storage.json").read_text("utf-8", errors="replace")
        except OSError:
            continue
        for uri in re.findall(r'"file:///([^"]+)"', data)[:400]:
            path = unquote(uri)
            path = native(path if re.match(r"^[A-Za-z]:", path) else "/" + path)
            if path not in out and not path.endswith(".code-workspace") and fit(path):
                out.append(path)
    return out


def find(spot, folder):
    """(the file, nothing) or (nothing, why not)."""
    file = named(spot.file)
    if not file:
        return "", "that is not a file I would open"
    here = native(folder) if folder else ""
    mine, others = project(here), opened()
    roots = [r for r in (mine, *others) if r]
    isabs = bool(re.match(r"^(?:[A-Za-z]:)?[\\/]|^~", file))
    if isabs:
        path = native(file)
        if remote(path):
            return "", "it lies on another PC"
        if os.path.isabs(path) and any(under(path, r) for r in roots) and os.path.isfile(path):
            return os.path.realpath(path), ""
        inside = re.match(r"^/(?:usr/src/app|app|workspaces?|code|src|srv)/(.+)", file)      # as it is called in a container
        tries = [os.path.join(mine, inside[1])] if inside and mine else []
        if not tries and os.path.isabs(path) and not roots:
            return "", "I do not know that project. Open its folder in your editor once"
    else:
        pack = re.sub(r"^.*//", "", spot.name).split(".")[:-2] if file.endswith((".java", ".kt", ".scala", ".groovy")) and "/" not in file else []
        near = [os.path.join(d, *pack, file) for d in dict.fromkeys(x for x in (here if mine else "", mine) if x)]
        near += [os.path.join(mine, d, *pack, file) for d in JAVA if mine and pack]
        tries = [next((x for x in near if os.path.isfile(x)), "")]
        if not tries[0]:
            tries = [x for r in others if os.path.isfile(x := os.path.join(r, *pack, file))]
    good = {real(x): os.path.realpath(x) for x in tries if x and any(under(x, r) for r in roots) and os.path.isfile(x)}
    if len(good) == 1:
        return next(iter(good.values())), ""
    return "", "several of your projects have a file of that name" if good else "I did not find that file in a project of yours"


def editor(app="", roots=()):
    """(program, its name): the one in front, or else the first that is there. Never one that lies in a project."""
    front = re.sub(r"\.exe$", "", str(app).casefold())
    order = sorted(EDITORS, key=lambda e: re.sub(r"\.exe$", "", e[2].casefold()) != front and e[1].casefold() != front)
    dirs = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and os.path.isabs(d) and not re.match(r"^[\\/]{2}", d)]
    for name, title, exe, home in order:
        for d in dirs:
            for shim in ((name + ".cmd", name + ".exe") if NT else (name,)):
                at = shutil.which(os.path.join(d, shim))
                if not at or any(under(at, r) for r in roots):
                    continue
                up = list(Path(at).parents)
                direct = next((str(p / exe) for p in up[1:5] if at.endswith(".cmd") and (p / exe).is_file()), "")         # the program behind the .cmd takes the same words, and no command line reads them first
                return direct or at, title
        for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles")) if NT else ():
            for sub in ("Programs", ""):
                if base and (at := Path(base, sub, home, exe)).is_file():
                    return str(at), title
    return "", ""


def goto(program, path, line=0, col=0):
    """Hands file and line to the editor. The caller looks whether it came up."""
    if program.casefold().endswith((".cmd", ".bat")) and not SAFE.fullmatch(path):
        raise RuntimeError("the name of that file has signs in it that a command line could take for an order, so I did not open it")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ELECTRON_", "VSCODE_", "NODE_OPTIONS"))}
    at = path + (f":{line}" + f":{col}" * bool(col) if line else "")
    try:
        return subprocess.Popen([program, "--goto", at], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, cwd=os.path.dirname(program), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        raise RuntimeError("the editor did not start")


def lines(path):
    try:
        with open(path, "rb") as f:
            return f.read(20_000_000).count(b"\n") + 1
    except OSError:
        return 0


def up(windows, path, title, over, most=6.0):
    """Does a window of that editor show the file? It is looked at until then, or for so long."""
    end, name = time.monotonic() + most, os.path.basename(path).casefold()
    while True:
        try:
            if any(name in str(x.get("title", "")).casefold() and title.split()[-1].casefold() in (str(x.get("title", "")) + str(x.get("app_name", ""))).casefold() for x in windows()):
                return True
        except Exception:               # no list of windows right now
            pass
        if time.monotonic() > end or over.wait(.25):
            return False
