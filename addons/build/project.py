"""Which folder is meant, and with what command its tests, build, lint and type check run. This only looks: nothing in here starts a program.

What stands in a project is somebody else's text. A name out of it goes into a command only when it is made of plain letters, a program is never
taken out of the project unless that is the point of it (its own Python, its gradlew), and all of it stands in the question the user is asked."""
import fnmatch
import hashlib
import json
import os
import re
import shutil
import time
import tomllib
from dataclasses import dataclass

WINDOWS = os.name == "nt"
MARKS = ("package.json", "pyproject.toml", "setup.py", "setup.cfg", "pytest.ini", "tox.ini", "requirements.txt", "Cargo.toml", "go.mod", "*.sln", "*.slnx", "*.csproj", "*.fsproj", "gradlew", "gradlew.bat", "build.gradle", "build.gradle.kts",
         "settings.gradle", "settings.gradle.kts", "mvnw", "mvnw.cmd", "pom.xml", "makefile", "gnumakefile", "justfile", ".justfile", "cmakelists.txt", ".git")
SKIP = {"node_modules", "target", "dist", "build", "out", "bin", "obj", "venv", "env", "vendor", "site-packages", "coverage"}
PLACES = ("", "source/repos", "repos", "projects", "code", "dev", "src", "git", "github", "work", "workspace", "Desktop", "Documents", "Documents/GitHub", "Documents/Projects", "Documents/Code", "OneDrive/Documents", "OneDrive/Desktop",
          "PycharmProjects", "IdeaProjects", "WebstormProjects", "RiderProjects", "CLionProjects", "RustroverProjects", "go/src")
SAFE = re.compile(r"[\w@./\\:=+,#~*-]+", re.A)          # all that may go to a .cmd or .bat: there cmd.exe reads the line once more, and & or % would be a command of their own
NEVER = re.compile(r"(?i)deploy|publish|release|upload|migrat|(?<![a-z])(?:push|seed|clean|reset|drop|delete|install|start|serve|watch|dev)(?![a-z])")       # scripts that do more than check
KINDS = dict(test=("test", "tests", "test:run", "test:ci", "test:unit", "unit"), build=("build", "compile"), lint=("lint", "lint:check", "eslint", "check:lint"),
             types=("typecheck", "type-check", "types", "check-types", "types:check", "check:types", "tsc", "typescript"))
SAID = dict(test="tests", build="build", lint="lint check", types="type check")
BETWEEN = re.compile(r"(?i)^(?!\s*[#;]).*\b(?:script-?shell|node-?options|yarn-?path|shell|preload)\b.*[=: ]")          # settings that put a program of the project before or around the script
SETTINGS = dict(npm=(".npmrc",), pnpm=(".npmrc", "pnpm-workspace.yaml"), yarn=(".yarnrc.yml", ".yarnrc", ".npmrc"), bun=("bunfig.toml", ".npmrc"))
STEERS = re.compile(r"-?include\b|sinclude\b|import\b|mod\b|set\s+(?:windows-)?(?:shell|script)|(?:(?:export|override|private)\s+)*(?:SHELL|\.SHELLFLAGS|\.RECIPEPREFIX|MAKEFLAGS|\.DEFAULT_GOAL)\s*[:?+!]*=|\$[({](?:eval|call|foreach|shell)\b|[^#]*=\s*\$[({]shell\b|[\w-]+\s*!=")         # lines of a Makefile or justfile that count for every target
WATCHES = re.compile(r"--watch(?!(?:All)?[= ]false)(?:All)?(?![\w-])|\b(?:tsc|webpack|rollup|mocha|ava)\b[^&|;]*\s-c?w(?![\w-])|\b(?:run|pnpm|yarn|bun) [\w:.-]*\bwatch\b|\b(?:vitest|cargo) watch\b|\b(?:nodemon|chokidar|ptw|pytest-watch)\b")          # what never ends
STARTS = re.compile(r"(?<![\w/.-])(npm-run-all2?|npm|npx|pnpm|yarn|bun|node(?= --run)|run-[sp]|concurrently|wireit|turbo|nx|lerna)(?![\w./-])([^&|;\n]*)")          # what starts other scripts of the project
squash = lambda x: re.sub(r"[\W_]+", "", str(x).casefold())


@dataclass(frozen=True)
class Command:
    """What would run. shown: as he would type it. behind: what that starts, from the project's own files. prints: those files as they were when it was read."""
    root: str
    kind: str
    argv: tuple
    shown: str
    tool: str
    behind: str = ""
    prints: tuple = ()


# ---- the folder -----------------------------------------------------------------
def listed(folder):
    try:
        with os.scandir(folder) as all_:
            return [e.name for e, _ in zip(all_, range(5000))]
    except OSError:
        return []


def marked(folder):
    names = [n.casefold() for n in listed(folder)]
    return any(fnmatch.fnmatchcase(n, mark.casefold()) for mark in MARKS for n in (names if "*" in mark else [n for n in names if n == mark.casefold()]))


def local(path):
    """A folder of this PC. Asking for one on another computer already says hello to it, with the user's name, so a window's title must not make that happen."""
    path = str(path)
    return bool(path) and not path.startswith(("\\\\", "//")) and os.path.isabs(path) and not re.search(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", path) and (not WINDOWS or bool(re.match(r"[A-Za-z]:[\\/]", path)))


def upwards(path):
    """The project that a folder or file is in: the nearest folder above it that looks like one. Never the home folder or a whole drive."""
    if not local(path):
        return ""
    at, home = os.path.normpath(path), os.path.normcase(os.path.expanduser("~"))
    at = at if os.path.isdir(at) else os.path.dirname(at)
    for _ in range(12):
        up = os.path.dirname(at)
        if up == at or os.path.normcase(at) == home:
            return ""
        if os.path.isdir(at) and marked(at):
            return at
        at = up
    return ""


def paths(text):
    """Folders and files that are written out in a title or a prompt."""
    text = re.sub(r"(?<![\w/])/([a-zA-Z])/(?=\S)", lambda m: f"{m[1].upper()}:/", text) if WINDOWS else text           # Git Bash: /c/code
    out = re.findall(r"(?<![\w])[A-Za-z]:[\\/][^<>|\"?*\t\n]*", text) if WINDOWS else re.findall(r"(?<![\w:/.~])/[^<>|\"?*\t\n:]*", text)
    out += [os.path.join(os.path.expanduser("~"), x) for x in re.findall(r"(?:^|[\s:])~[\\/]([^<>|\"?*\t\n:$]+)", text)]
    return [x.strip(" ]>)$%#") for x in out]


REMOTE = re.compile(r"\[(?:SSH|WSL|Dev Container|Container|Codespaces)\b[^\]]*\]", re.I)


def prompt(term):
    """The folder in the prompt that waits for him now, or nothing. One further up may be of a shell he has left behind: after "wsl" it is still the one of Windows."""
    rows = list(getattr(term, "lines", []))
    rows = rows[:getattr(term, "at", len(rows)) + 1]
    now = str(getattr(term, "before", "") or "") or (rows[-1] if rows else "")
    there = lambda x: re.match(r"^(?:\(.{1,40}\) )?(?:PS )?((?:[A-Za-z]:[\\/]|/|~)[^>$#%❯➜]*)[>$#%❯➜](.*)$", x)
    if m := there(now):
        return m[1]
    if re.match(r"\s*[$❯λ%>](?: |$)", now):      # the lower half of a prompt of two rows. The upper one has no command behind it
        return next((m[1] for x in reversed(rows[-3:-1]) if (m := there(x)) and not m[2].strip()), None)
    return None


def shows(title, term=None):
    """The project that a window shows, as (folder, names that could be one). Titles are only a hint: the folder stands in the question."""
    if REMOTE.search(title):
        raise RuntimeError("that window works on another computer or in a container, and I can only run things on this PC")
    parts = [x.strip(" ●*•") for x in re.split(r"\s+[-–—|]\s+", title)]
    lines = [title, *parts]
    if term is not None:                        # the last prompt counts, not what stood there before
        if (at := prompt(term)) is not None:
            lines = [at] + lines
    for x in lines:
        for path in paths(x):
            if root := upwards(path):
                return root, []
    names = [re.sub(r"\s*\((?:Workspace|Administrator)\)$|\s*\[[^\]]*\]$", "", x).strip() for x in parts]
    return "", [n for n in names if 1 < len(n) <= 80 and squash(n)]


def named(names, known, home=""):
    """Folders of one of these names, where people keep their projects. known: those that he used here before."""
    want = {squash(n) for n in names} - {""}
    out = [p for p in known if squash(os.path.basename(p)) in want and os.path.isdir(p)]
    if out or not want:
        return out
    home = home or os.path.expanduser("~")
    places = [os.path.normpath(os.path.join(home, p)) for p in PLACES] + [os.path.dirname(p) for p in known]
    if WINDOWS:
        places += [f"{d}:\\{p}" for d in "CD" for p in ("code", "dev", "projects", "src", "repos", "git", "work")]
    for place in dict.fromkeys(places):
        out += [p for n in listed(place) if squash(n) in want and os.path.isdir(p := os.path.join(place, n)) and marked(p)]
    seen = {}
    for p in out:
        seen.setdefault(os.path.normcase(os.path.realpath(p)), p)
    return list(seen.values())


# ---- programs and files ---------------------------------------------------------
def inside(path, root):
    path, root = (os.path.normcase(os.path.realpath(x)) for x in (path, root))
    return path == root or path.startswith(root.rstrip("\\/") + os.sep)


def which(name, root):
    """A program of this PC, by its whole path. Never one that lies in the project under the same name."""
    way = os.pathsep.join(p for p in os.environ.get("PATH", "").split(os.pathsep) if p and os.path.isabs(p) and not inside(p, root))
    found = shutil.which(name, path=way)
    return found if found and os.path.isabs(found) and not inside(os.path.dirname(found), root) else ""


SHIMS = dict(npm=("npm/bin/npm-cli.js",), pnpm=("pnpm/bin/pnpm.cjs", "pnpm/bin/pnpm.mjs", "corepack/dist/pnpm.js"), yarn=("yarn/bin/yarn.js", "corepack/dist/yarn.js"))


def program(name, root):
    """How to start it, as the beginning of a command. npm is a .cmd on Windows, so what is behind it is started with node, and cmd.exe has no part in it."""
    found = which(name, root)
    if not found:
        raise RuntimeError(f"{name} is not installed, or Windows does not find it" if WINDOWS else f"{name} is not installed")
    if found.casefold().endswith((".cmd", ".bat")) and name in SHIMS:
        real = next((p for s in SHIMS[name] if os.path.isfile(p := os.path.normpath(os.path.join(os.path.dirname(found), "node_modules", s)))), "")
        node = which("node", root)
        if real and node.casefold().endswith(".exe"):
            return [node, real]
    return [found]


def text(root, name, most=2_000_000):
    try:
        with open(os.path.join(root, name), "rb") as f:
            data = f.read(most + 1)
    except OSError:
        return ""
    if len(data) > most:
        raise RuntimeError(f"{name} is too big to be read")
    return data.decode("utf-8-sig", "replace")


def prints(root, names):
    out = []
    for name in names:
        try:
            with open(os.path.join(root, name), "rb") as f:
                out.append((name, hashlib.file_digest(f, "sha256").hexdigest()))
        except OSError:
            out.append((name, ""))
    return tuple(out)


def checked(argv, root):
    """The last look at a command before anybody sees it."""
    if any(re.search(r"[\x00-\x1f\x7f]", a) for a in argv) or not os.path.isabs(argv[0]):
        raise RuntimeError("there is something strange in that command, so I leave it alone")
    if argv[0].casefold().endswith((".cmd", ".bat")) and (not all(SAFE.fullmatch(a) for a in argv[1:]) or re.search(r"[&|<>^%!\"]", argv[0] + root)):
        raise RuntimeError("that command has signs in it that Windows would take for another command, so I leave it alone")
    return tuple(argv)


# ---- the words of the user ------------------------------------------------------
FILLER = {"the", "a", "my", "our", "test", "tests", "file", "module", "class", "package", "folder", "component", "code", "stuff", "part", "only", "just", "and", "or", "not", "true", "false", "none"}


def wanted(said):
    """"the user login module", "test underscore parser dot py": the words that name what is to be tested. Only letters and digits come through."""
    said = re.sub(r"\b(?:underscore|dash|hyphen|slash)\b", " ", str(said).casefold())
    said = re.sub(r"(?: dot |\.)(?:py|js|ts|jsx|tsx|j s|t s|rs|go|java|cs|c|cpp|kt)\b", " ", said)
    said = re.sub(r"\b(?:dot|spec)\b", " ", said)
    words = [w for w in re.findall(r"[a-z0-9]+", said) if w not in FILLER]
    if not words or len(words) > 6:
        raise RuntimeError("I did not get which tests you mean. Say the name of the file or of the part")
    return words


def test_files(root, words, most=20):
    """Test files with that name. It looks at names only, not longer than two seconds."""
    want, out, end, seen = "".join(words), [], time.monotonic() + 2, 0
    apart = lambda f: f" {re.sub(r'[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])', ' ', f).casefold()} "
    for at, folders, files in os.walk(root):
        folders[:] = [d for d in folders if d.casefold() not in SKIP and not d.startswith(".")]
        seen += len(files)
        out += [os.path.relpath(os.path.join(at, f), root) for f in files if re.search(r"(?i)test|spec", f) and want in squash(re.sub(r"(?i)[._-]?(?:tests?|spec)(?=[._-]|$)|\.\w+$", "", f))]
        if seen > 40000 or time.monotonic() > end or len(out) >= most:
            break
    whole = [f for f in out if f" {' '.join(words)} " in apart(os.path.basename(f))]          # "ok" is ok.test.js, and not broken.test.js
    return sorted(whole or out)[:most]


# ---- the commands ---------------------------------------------------------------
def quoted(args):
    return " ".join(f'"{a}"' if re.search(r"[^\w@./\\:=+,#~*-]", a) or not a else a for a in args)


class Looked:
    """One project, looked at once. words: only the tests of that name. failed: only the ones that went wrong last time."""

    def __init__(self, root, words=(), failed=None, last=""):
        self.root, self.words, self.failed, self.last = root, list(words), failed, last
        self.names = listed(root)
        self.low = {n.casefold(): n for n in self.names}

    def has(self, *names):
        return next((self.low[n.casefold()] for n in names if n.casefold() in self.low), "")

    def like(self, *patterns):
        return next((n for p in patterns for n in sorted(self.names) if fnmatch.fnmatch(n.casefold(), p)), "")

    def make(self, kind, start, args, tool, behind="", watch=(), shown=""):
        """start: the name of a program of this PC, or the beginning of the command if it is one of the project's own."""
        start, shown = (program(start, self.root), start) if isinstance(start, str) else (start, shown)
        watch = tuple(dict.fromkeys(w for w in watch if w))
        return Command(self.root, kind, checked([*start, *args], self.root), f"{shown} {quoted(args)}".strip(), tool, behind, prints(self.root, watch))

    def again(self, rule, most=40):
        """What failed last time, as the tool calls it. Those are names from the project's output, so each has to look like a name."""
        ids = list(dict.fromkeys(i for i in self.failed or [] if i))
        if not ids:
            raise RuntimeError("I do not know which tests failed. Let me run all of them first")
        if len(ids) > most or not all(re.fullmatch(rule, i, re.A) and not i.startswith("-") for i in ids):
            raise RuntimeError("I cannot pick those tests one by one. Let me run all of them")
        return ids

    def adds(self, name):
        """What a tool takes out of a file of the project as if it had been typed: goals and switches."""
        return " ".join(x.strip() for x in text(self.root, name).splitlines() if x.strip() and not x.lstrip().startswith("#"))

    def whole(self, what):
        if self.words or self.failed is not None:
            raise RuntimeError(f"with {what} I can only run all the tests, not some of them")

    # ---- JavaScript -------------------------------------------------------
    def scripts(self):
        if not self.has("package.json"):
            return {}
        try:
            data = json.loads(text(self.root, "package.json"))
        except (ValueError, RecursionError):
            raise RuntimeError("package.json cannot be read: it is not valid JSON")
        got = data.get("scripts") if isinstance(data, dict) else None
        self.pinned = str(data.get("packageManager") or "") if isinstance(data, dict) else ""
        return {k: v for k, v in got.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(got, dict) else {}

    def manager(self):
        """npm, pnpm, yarn or bun: the lock file says it, in a workspace the one further up."""
        at = self.root
        if m := re.match(r"(npm|pnpm|yarn|bun)@", self.pinned):
            return m[1]
        for _ in range(4):
            names = set(listed(at))
            for lock, who in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"), ("package-lock.json", "npm")):
                if lock in names:
                    return who
            if ".git" in names or os.path.dirname(at) == at:
                break
            at = os.path.dirname(at)
        return "npm"

    def between(self, who):
        """The settings files that the package manager reads here, and the lines in them that start another program than the script says."""
        at, files, lines = self.root, [], []
        for _ in range(4):
            names = set(listed(at))
            for name in SETTINGS[who]:
                if name in names:
                    files.append(os.path.relpath(os.path.join(at, name), self.root))
                    lines += [f"{name}: {x.strip()}" for x in text(at, name).splitlines() if BETWEEN.match(x)]
            if ".git" in names or os.path.dirname(at) == at:
                break
            at = os.path.dirname(at)
        return files, lines

    def narrowed_js(self, body):
        """What to add to a test script so that it runs only some tests."""
        if not self.words and self.failed is None:
            return []
        end = re.split(r"&&|\|\||;|\|", body)[-1]
        tool = next((t for t, rule in (("vitest", r"\bvitest\b"), ("jest", r"\bjest\b|\breact-scripts test\b|\bcraco test\b"), ("mocha", r"\bmocha\b")) if re.search(rule, end)), "")
        if not tool or self.failed is not None and tool == "mocha":
            self.whole("this test script")
        if self.failed is not None:
            self.failed = [re.sub(r"^(?:\./+)+", "", i) for i in self.failed]           # before it is checked: "./-u" would become an option
            return self.again(r"[\w@./\\+-]+")
        if tool == "mocha":
            return ["--grep", self.words[0]] if len(self.words) == 1 else self.whole("more than one word and mocha")
        files = [f.replace("\\", "/") for f in test_files(self.root, self.words)]
        files = [f for f in files if re.fullmatch(r"[\w@./+-]+", f, re.A) and not f.startswith("-")]
        if not files:
            raise RuntimeError(f"I found no test file for {' '.join(self.words)}")
        return files

    def js(self, kind, name=""):
        scripts = self.scripts()
        usable = {k: v for k, v in scripts.items() if v.strip() and "no test specified" not in v}
        if name:
            fits = [k for k in usable if squash(k) == squash(name)] or [k for k in usable if squash(k) == squash(kind + name)] or [k for k in usable if squash(name) in squash(k)]
            fits = [k for k in fits if not NEVER.search(k)]
            if not fits:
                raise RuntimeError(f"package.json has no script for {' '.join(str(name).split())[:40]} that only checks or builds")
            if len(fits) > 1 and squash(fits[0]) not in (squash(name), squash(kind + name)):
                raise RuntimeError(f"there are several: {', '.join(fits[:5])}. Say which one")
            key = fits[0]
            if WATCHES.search(usable[key]):
                raise RuntimeError(f"the script {key} keeps watching and never ends, so I did not start it")
        else:
            fits = [k for k in KINDS[kind] if k in usable]
            quiet = [k for k in fits if not WATCHES.search(usable[k])]
            if fits and not quiet:
                raise RuntimeError(f"the script {fits[0]} keeps watching and never ends, so I did not start it")
            key = next(iter(quiet), "")
        if key:
            if not re.fullmatch(r"[\w][\w:./-]*", key, re.A):
                raise RuntimeError("that script has a strange name, so I leave it alone")
            who = self.manager()
            more = self.narrowed_js(usable[key]) if kind == "test" else []
            files, lines = self.between(who)
            body = "; ".join([*lines, *self.called(key, scripts)])
            return self.make(kind, who, ["run", key, *(["--"] if more and who == "npm" else []), *more], who, body, ["package.json", *files], who)
        for want, start, args, marks in (("lint", "eslint/bin/eslint.js", ["."], ("eslint.config.*", ".eslintrc*")), ("types", "typescript/bin/tsc", ["--noEmit"], ("tsconfig.json",))):
            tool = os.path.join("node_modules", *start.split("/"))
            if kind == want and self.like(*marks) and os.path.isfile(os.path.join(self.root, tool)):
                said = start.split("/")[-1].removesuffix(".js")
                return self.make(kind, "node", [tool, *args], said, watch=[tool, self.like(*marks)])
        return None

    @staticmethod
    def called(key, scripts):
        """This script, and all that it starts of the others, each with what stands in it. What cannot be shown is said."""
        out, notes, todo = {}, [], [key]
        while todo:
            now = todo.pop(0)
            if now in out:
                continue
            out[now] = scripts[now]
            todo += [p + now for p in ("pre", "post") if p + now in scripts]
            for starts, rest in STARTS.findall(scripts[now]):
                words = [w.strip("'\"").removeprefix("npm:") for w in rest.split()]
                fits = [k for w in words for k in scripts if fnmatch.fnmatchcase(k, w) or w in ("t", "tst") and k == "test"]
                todo += fits
                if re.search(r"(?:^|\s)(?:-C|-w|-F|-r|--prefix|--cwd|--dir|--filter|--recursive|--workspaces?|workspaces?)(?![\w-])", rest):
                    notes.append("it also runs a script of another folder, which I do not show")
                elif not fits and (m := re.match(r"\s+(?:run|run-script)\s+(?:-\S+\s+)*([^\s-]\S*)", rest)) and starts != "bun":        # bun runs files that way
                    notes.append(f"it also runs {m[1]}, which I do not show")
        return [*(f"{k}: {v}" for k, v in out.items()), *dict.fromkeys(notes)]

    # ---- Python -----------------------------------------------------------
    def python(self, kind):
        parts = {n: text(self.root, n) for n in ("pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini", "requirements.txt", "requirements-dev.txt", "dev-requirements.txt") if self.has(n)}
        tests = next((d for d in ("tests", "test") if self.has(d) and any(re.fullmatch(r"test\w*\.py|\w+_test\.py|conftest\.py", f) for f in listed(os.path.join(self.root, d)))), "")
        if not (parts or tests or self.has("setup.py", "conftest.py") or self.like("test_*.py", "*_test.py")):
            return None
        try:
            tools = tomllib.loads(parts.get("pyproject.toml", "")).get("tool") or {}
        except (ValueError, RecursionError):
            tools = {}
        own, packages = "", []
        for d in (".venv", "venv", "env"):
            path = os.path.join(self.root, d, "Scripts" if WINDOWS else "bin", "python.exe" if WINDOWS else "python")
            if self.has(d) and os.path.isfile(path):
                lib = os.path.join(self.root, d, "Lib" if WINDOWS else "lib")
                own, packages = path, listed(os.path.join(lib, "site-packages")) if WINDOWS else [n for v in listed(lib) for n in listed(os.path.join(lib, v, "site-packages"))]
                break
        shown = os.path.join(*own.split(os.sep)[-3:]) if own else ""
        watch = [*parts, "conftest.py", *([os.path.relpath(own, self.root), os.path.join(own.split(os.sep)[-3], "pyvenv.cfg")] if own else [])]
        packed = [who for who, lock in (("uv", "uv.lock"), ("poetry", "poetry.lock")) if self.has(lock) and which(who, self.root)]

        def tool(name, args, module=""):
            """The project's own one first, then the one its package manager gives, then the one on this PC."""
            if (module or name) in packages:
                return self.make(kind, [own], ["-m", module or name, *args], name, watch=watch, shown=shown)
            first = "it first installs the packages of this project that are missing, then runs the project's own code"
            if packed:
                return self.make(kind, packed[0], ["run", name, *args], name, first if packed[0] == "uv" else "", watch=[*watch, packed[0] + ".lock"])
            return self.make(kind, name, args, name, first if name == "tox" else "", watch=watch) if which(name, self.root) else None

        if kind == "test":
            says = "pytest" in tools or self.has("pytest.ini", "conftest.py") or any("pytest" in t for t in parts.values()) or tests and self.has(tests) and "conftest.py" in listed(os.path.join(self.root, tests))
            some = ["-k", " and ".join(self.words)] if self.words else ["--lf", "--lfnf=none"] if self.failed is not None else []
            made = tool("pytest", ["-q", *some])
            if made:
                return made
            if says:
                raise RuntimeError("this project is tested with pytest, and I cannot find pytest in it or on this PC")
            if self.has("tox.ini") and which("tox", self.root) and not some:
                return tool("tox", [])
            start = [own] if own else "py" if WINDOWS and which("py", self.root) else "python" if WINDOWS or which("python", self.root) else "python3"
            if self.failed is not None:
                args = ["-m", "unittest", *self.again(r"[A-Za-z_][\w.]*")]
            else:
                alike = ["_".join(self.words), "".join(w.capitalize() for w in self.words)] if self.words else []
                args = ["-m", "unittest", "discover", *(["-s", tests, "-t", "."] if tests and "__init__.py" in listed(os.path.join(self.root, tests)) else ["-s", tests] if tests else []), *[x for a in alike for x in ("-k", a)]]
            return self.make(kind, start, args, "unittest", watch=watch, shown=shown)
        if kind == "lint":
            if "ruff" in tools or self.has("ruff.toml", ".ruff.toml") or "ruff" in packages:
                return tool("ruff", ["check", "--output-format=concise", "."])
            if "flake8" in packages or self.has(".flake8"):
                return tool("flake8", [])
        if kind == "types":
            if "mypy" in tools or self.has("mypy.ini", ".mypy.ini") or "mypy" in packages:
                return tool("mypy", [] if isinstance(tools.get("mypy"), dict) and "files" in tools["mypy"] else ["."])
            if "pyright" in tools or self.has("pyrightconfig.json"):
                return tool("pyright", [])
        return None

    # ---- the others -------------------------------------------------------
    def cargo(self, kind):
        if not self.has("Cargo.toml"):
            return None
        if kind == "test" and self.failed is not None:
            args = ["test", "--", "--exact", *self.again(r"[A-Za-z_][\w:]*")]
        else:
            args = dict(test=["test", *(["_".join(self.words)] if self.words else [])], build=["build"], lint=["clippy"], types=["check"])[kind]
        return self.make(kind, "cargo", args, "cargo", watch=["Cargo.toml", "build.rs", self.has("rust-toolchain", "rust-toolchain.toml")])

    def go(self, kind):
        if not self.has("go.mod"):
            return None
        some = ["-run", f"^({'|'.join(self.again(r'[A-Za-z_][A-Za-z0-9_]*'))})$"] if kind == "test" and self.failed is not None else ["-run", "(?i)" + "_?".join(self.words)] if self.words else []
        return self.make(kind, "go", dict(test=["test", *some, "./..."], build=["build", "./..."], lint=["vet", "./..."], types=["vet", "./..."])[kind], "go", watch=["go.mod", "go.work"])

    def dotnet(self, kind):
        file = self.like("*.sln", "*.slnx", "*.csproj", "*.fsproj")
        if not file:
            return None
        some = ["--filter", "|".join(f"FullyQualifiedName={i}" for i in self.again(r"[A-Za-z_][\w.]*"))] if kind == "test" and self.failed is not None else ["--filter", f"FullyQualifiedName~{''.join(self.words)}"] if self.words else []
        more = self.adds("Directory.Build.rsp")
        return self.make(kind, "dotnet", dict(test=["test", *some], build=["build"], lint=["format", "--verify-no-changes"], types=["build"])[kind], "dotnet", f"{kind}, with what stands in Directory.Build.rsp: {more}" if more else "", watch=[file, "Directory.Build.rsp", "global.json", "Directory.Build.props", "Directory.Build.targets"])

    def wrapped(self, name):
        """gradlew and mvnw belong to the project on purpose: they fetch the right version of the tool."""
        file = self.has(name + (".bat" if name == "gradlew" else ".cmd")) if WINDOWS else self.has(name)
        if not file:
            return None, ""
        path = os.path.join(self.root, file)
        return ([path] if WINDOWS or os.access(path, os.X_OK) else ["/bin/sh", path]), file

    def gradle(self, kind):
        if not self.has("gradlew", "gradlew.bat", "build.gradle", "build.gradle.kts") or kind in ("lint", "types"):
            return None
        some = [x for i in self.again(r"[A-Za-z_][\w.$]*", 20) for x in ("--tests", i)] if kind == "test" and self.failed is not None else ["--tests", f"*.*{''.join(w.capitalize() for w in self.words)}*"] if self.words else []
        start, file = self.wrapped("gradlew")
        return self.make(kind, start or "gradle", [kind, *some, "--console=plain"], "gradle", watch=[file, "gradle/wrapper/gradle-wrapper.properties", "gradle/wrapper/gradle-wrapper.jar", self.has("build.gradle", "build.gradle.kts"), self.has("settings.gradle", "settings.gradle.kts")], shown=file)

    def maven(self, kind):
        if not self.has("pom.xml") or kind in ("lint", "types"):
            return None
        some = [f"-Dtest={','.join(self.again(r'[A-Za-z_][A-Za-z0-9_]*#[A-Za-z_][A-Za-z0-9_]*', 20))}"] if kind == "test" and self.failed is not None else [f"-Dtest=*{''.join(w.capitalize() for w in self.words)}*"] if self.words else []
        start, file = self.wrapped("mvnw")
        more, goal = self.adds(".mvn/maven.config"), dict(test="test", build="package")[kind]
        return self.make(kind, start or "mvn", ["-B", goal, *some], "maven", f"{goal}, with what stands in maven.config: {more}" if more else "", watch=[file, ".mvn/wrapper/maven-wrapper.properties", ".mvn/jvm.config", ".mvn/maven.config", "pom.xml"], shown=file)

    def recipe(self, body, goal, tool):
        """All that a Makefile or justfile says about one target: every line it runs, the same of all it needs, and the settings that count for all."""
        if tool == "make" and re.search(r"^\s*\.RECIPEPREFIX", body, re.M):
            return body                             # its lines cannot be told apart by how they begin
        steers, blocks, at = [], [], None       # blocks: (targets, what stands behind the colon, its first row and its lines)
        for row in re.sub(r"\\\n\s*", " ", body).split("\n"):
            inner = row.startswith("\t") or tool == "just" and row.startswith(" ")
            row = row.strip()
            if not row or row.startswith("#") and not inner:
                continue
            if inner:
                at and at[2].append(row)
            elif STEERS.match(row):
                steers.append(row)
            elif not re.match(r"(?:ifn?eq|ifn?def|else|endif)\b", row):       # a recipe goes on behind these
                m = re.match(r"([^:=]+?)\s*::?(?!=)(.*)", row)
                at = (m[1].split() if tool == "make" else m[1].lstrip("@").split()[:1], m[2], [row]) if m else None
                at and blocks.append(at)
        fits = lambda t, want: t == want or tool == "make" and ("%" in t and "$" not in t and fnmatch.fnmatchcase(want, re.sub(r"([\[?*])", r"[\1]", t).replace("%", "*")))
        out, todo, seen, notes = [], [goal], {goal}, []
        while todo:                             # what it needs, and the targets that its lines call, run as well
            now = todo.pop(0)
            for block in blocks:
                if block in out or not any(fits(t, now) or tool == "make" and "$" in t and "%" not in t for t in block[0]):         # only make knows which target $(NAME) is, so it is shown
                    continue
                out.append(block)
                calls = [c for x in block[2][1:] for c in re.findall(r"(?:\$[({]MAKE[)}]|\bg?make\b|\bjust\b)([^;&|]*)", x)]
                notes += ["it also runs a target of another folder, which I do not show"] * any(re.search(r"(?:^|\s)(?:-C|-f|--directory|--file|--justfile)\b", c) for c in calls)
                notes += [f"it also needs {x}, and I do not know what that stands for" for x in re.findall(r"\$[({][^)}]*[)}]", block[1])] if tool == "make" else []
                for want in re.findall(r"[\w./-]+", " ".join([block[1], *calls])):
                    if want not in seen and any(fits(t, want) for b in blocks for t in b[0]):
                        seen.add(want)
                        todo.append(want)
        return "; ".join([*steers, *(x for b in out for x in b[2]), *dict.fromkeys(notes)])

    def recipes(self, kind, name=""):
        """just and make: whatever has a target of that name."""
        for file, tool, rule in ((self.has("justfile", ".justfile"), "just", r"^@?([A-Za-z_][\w-]*)(?: [^:\n]*)?:(?!=)"), (self.has("GNUmakefile", "Makefile", "makefile"), "make", r"^([A-Za-z0-9][\w./-]*(?: [\w./-]+)*) ?::?(?!=)")):
            if not file:
                continue
            body = text(self.root, file).replace("\r\n", "\n")
            there = [t for m in re.finditer(rule, body, re.M) for t in m[1].split() if re.fullmatch(r"[A-Za-z_][\w-]*", t, re.A)]
            want = [t for t in there if squash(t) == squash(name) and not NEVER.search(t)] if name else [t for k in KINDS[kind] for t in there if t == k]
            if not want and not (tool == "make" and kind == "build" and there and not name):
                continue
            self.whole(tool)
            goal = want[0] if want else ""
            if not goal:                            # plain make takes the target it is told to, or the first one
                m = re.search(r"^\s*\.DEFAULT_GOAL\s*[:?]*=\s*(\S+)", body, re.M) or re.search(r"^ *(?!\.[A-Z])([^\s:#=%]+)(?: [^:=\n#%]*)?::?(?!=)", body, re.M)
                goal = m[1] if m else there[0]
                if "$" in goal:
                    raise RuntimeError("this Makefile works out for itself what plain make does, so I did not start it. Say which target builds it")
                if NEVER.search(goal):
                    raise RuntimeError(f"plain make would {' '.join(goal.split())[:40]} in this project, so I did not start it. Say which target builds it")
            does = self.recipe(body, goal, tool)
            if WATCHES.search(does):
                raise RuntimeError(f"{tool} {' '.join(goal.split())[:40]} keeps watching and never ends, so I did not start it")
            return self.make(kind, tool, want[:1], tool, does, [file])
        return None

    def cmake(self, kind):
        if not self.has("CMakeLists.txt") or kind in ("lint", "types"):
            return None
        made = next((d for d in (self.has("build"), *sorted(n for n in self.names if re.fullmatch(r"(?:cmake-)?build[\w-]*|out", n, re.A))) if d and "CMakeCache.txt" in listed(os.path.join(self.root, d))), "")
        if not made:
            raise RuntimeError("this CMake project has not been set up yet. Run cmake for it once, then I can build it")
        watch = ["CMakeLists.txt", os.path.join(made, "CMakeCache.txt"), os.path.join(made, "CTestTestfile.cmake")]
        if kind == "build":
            return self.make(kind, "cmake", ["--build", made], "cmake", watch=watch)
        some = ["--rerun-failed"] if self.failed is not None else ["-R", ".*".join(f"[{w[0].upper()}{w[0]}]{w[1:]}" if w[0].isalpha() else w for w in self.words)] if self.words else []
        return self.make(kind, "ctest", ["--test-dir", made, "--output-on-failure", *some], "ctest", watch=watch)

    def find(self, kind, name="", tool=""):
        """The command for it. The language's own tool comes first, because its output says the most. tool: the one he named."""
        ways = dict(js=lambda: self.js(kind, name), python=lambda: self.python(kind), cargo=lambda: self.cargo(kind), go=lambda: self.go(kind), dotnet=lambda: self.dotnet(kind),
                    gradle=lambda: self.gradle(kind), maven=lambda: self.maven(kind), recipes=lambda: self.recipes(kind, name), cmake=lambda: self.cmake(kind))
        order = ["js", "recipes"] if name else list(ways)
        if tool:
            t = squash(tool)
            order = next((k for names, k in (("npm pnpm yarn bun jest vitest mocha eslint tsc typescript node", "js"), ("pytest unittest tox python ruff flake8 mypy pyright", "python"), ("cargo rust clippy", "cargo"), ("go golang", "go"),
                                             ("dotnet net csharp", "dotnet"), ("gradle", "gradle"), ("maven mvn", "maven"), ("make just", "recipes"), ("cmake ctest", "cmake")) if t in names.split()), "")
            if not order:
                raise RuntimeError(f"I do not know how to use {str(tool)[:30]} for that")
            order = [order]
        if name and not self.has("package.json"):
            order = ["recipes"]
        trouble = None
        for way in order:
            try:
                if made := ways[way]():
                    return made
            except RuntimeError as e:           # perhaps the project has another way
                trouble = trouble or e
        if trouble:
            raise trouble
        raise RuntimeError(f"I found no {'way to run the tests' if kind == 'test' else SAID[kind]}{' called ' + str(name)[:30] if name else ''} in {os.path.basename(self.root)}")
