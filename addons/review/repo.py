"""Asks Git what changed, and only that. Nothing here writes to a repository, and nothing that a repository says of itself gets started.

A folder can bring settings that name programs: filters, a watcher, a pager, a way to show pictures as text. Looking at a stranger's code must not
run them, so each of them is switched off for every call. What Git needs to know comes as a list of words, never through a shell.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import time

EMPTY = {"sha1": "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "sha256": "6ef19b41225c5369f1c104d45d8d85efa9b057b53b14b4b9b939dd74decc5321"}      # Git's own names for "no files at all"
SAFE = [x for pair in ("core.fsmonitor=false", "core.untrackedCache=false", "core.pager=cat", "core.quotePath=false", "core.longpaths=true", f"core.hooksPath={os.devnull}", "log.showSignature=false",
                       "diff.autoRefreshIndex=false", "diff.noprefix=false", "diff.mnemonicPrefix=false", "submodule.recurse=false", "protocol.allow=never") for x in ("-c", pair)]
DIFF = ["--no-ext-diff", "--no-textconv", "--no-color", "--no-relative", "--ignore-submodules=dirty", "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/", "--full-index", "-U3", "--inter-hunk-context=0", "-M"]
HEADS = "".join(f"*.{x} diff={how}\n" for how, those in dict(python="py pyi", golang="go", java="java", csharp="cs", cpp="c h cc cpp hpp cxx", rust="rs", ruby="rb", php="php", kotlin="kt kts", css="css scss less", bash="sh bash", markdown="md").items() for x in those.split())
MOST, LONGEST = 6_000_000, 20                   # letters of one answer, and seconds to wait for it
squash = lambda x: re.sub(r"[\W_]+", "", str(x).casefold())


class Git:
    """One Git at a time. stop() ends the one that runs."""

    def __init__(self):
        self.now, self.halt, self.lock, self.exe, self.filters = None, False, threading.Lock(), None, {}
        self.heads = ""

    def program(self):
        """Git itself, by its full path. One that lies in the folder we happen to stand in does not count, nor a script that would go through a shell."""
        if not self.exe:
            name = "git.exe" if os.name == "nt" else "git"
            usual = [os.path.join(os.environ.get(v) or "", *more) for v, *more in (("ProgramFiles", "Git", "cmd", name), ("LOCALAPPDATA", "Programs", "Git", "cmd", name))] if os.name == "nt" else []
            found = next((x for x in (shutil.which(name), *usual) if x and os.path.isabs(x) and os.path.isfile(x)), None)
            if not found:
                raise RuntimeError("Git is not installed on this PC, or I can not find it")
            self.exe = [found]
        return self.exe

    def ask(self, folder, *words, most=MOST, bad=None):
        """What Git answers, as bytes, and whether that was cut off. bad: what to give back instead of an error when Git says no."""
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_PAGER="cat", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none", LC_ALL="C", LANGUAGE="C")
        own = dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name == "nt" else dict(start_new_session=True)
        line = [*self.program(), *SAFE, *self.filters.get(folder, []), "-C", folder, *words]
        with self.lock:
            if self.halt:
                raise RuntimeError("Stopped.")
            try:
                p = self.now = subprocess.Popen(line, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, **own)
            except (OSError, ValueError):
                raise RuntimeError("Git did not start") from None
        got, wrong, cut = [], [], threading.Event()

        def read(pipe, into, most):
            size = 0
            try:
                while size < most and (piece := pipe.read1(65536)):
                    into.append(piece)
                    size += len(piece)
                if size >= most and pipe.read(1):
                    cut.set()
                    self.end(p)
            except (OSError, ValueError):
                pass                            # it was ended while we listened
        ears = [threading.Thread(target=read, args=x, daemon=True) for x in ((p.stdout, got, most), (p.stderr, wrong, 100_000))]
        late = time.monotonic() + LONGEST
        for t in ears:
            t.start()
        for t in ears:
            t.join(max(0, late - time.monotonic()))
        slow = any(t.is_alive() for t in ears)
        try:
            p.wait(max(.1, late - time.monotonic()))
        except subprocess.TimeoutExpired:
            slow = True
        if slow:
            self.end(p)
            for t in ears:
                t.join(2)
        with self.lock:
            self.now = None
        for t, pipe in zip(ears, (p.stdout, p.stderr)):
            if not t.is_alive():                # closing one that somebody still reads would wait for him
                pipe.close()
        if self.halt:
            raise RuntimeError("Stopped.")
        if slow:
            raise RuntimeError(f"Git took longer than {LONGEST} seconds, so I gave up")
        if p.returncode and not cut.is_set():
            if bad is not None:
                return bad, False
            why = b"".join(wrong).decode("utf-8", "replace")
            if "dubious ownership" in why:
                raise RuntimeError("Git does not trust that folder, because it belongs to another user of this PC. I left it alone")
            if "not a git repository" in why:
                raise RuntimeError("that folder is not a Git repository")
            raise RuntimeError("Git could not read the changes there")
        return b"".join(got)[:most], cut.is_set()

    def line(self, folder, *words, bad=None):
        got, _ = self.ask(folder, *words, bad=None if bad is None else bad.encode())
        return got.decode("utf-8", "replace").strip()

    def quiet(self, top):
        """Switches off the filters that this repository or the user has set up: each is a program that Git would start for every changed file."""
        got = self.ask(top, "config", "-z", "--name-only", "--get-regexp", r"^(filter\..*|diff\.orderfile|core\.attributesfile)$", bad=b"")[0].decode("utf-8", "replace")
        names, order = {x.rsplit(".", 1)[0] for x in got.split("\0") if x.startswith("filter.")}, any(x.startswith("diff.orderfile") for x in got.split("\0"))
        if len(names) > 40 or any("=" in x or not x.isprintable() for x in names):
            raise RuntimeError("that repository has strange settings that could start programs, so I did not look at its changes")
        self.filters[top] = [x for n in sorted(names) for pair in (f"{n}.clean=", f"{n}.smudge=", f"{n}.process=", f"{n}.required=false") for x in ("-c", pair)]
        if self.heads and "core.attributesfile" not in got.casefold() and not os.path.exists(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"), "git", "attributes")):
            self.filters[top] += ["-c", "core.attributesFile=" + self.heads]       # tells Git how a function begins in each language, unless he has such a file himself
        return ["-O/dev/null"] if order else []

    def end(self, p):
        """This Git and what it started, nothing else."""
        if p.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run([os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe"), "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    os.killpg(p.pid, 9)
            except (OSError, subprocess.SubprocessError):
                pass
            try:
                p.kill()
            except OSError:
                pass

    def stop(self):
        with self.lock:
            self.halt, p = True, self.now
        if p:
            self.end(p)

    # ---- which repository, which versions ------------------------------------------
    def top(self, folder):
        """The repository this folder is in."""
        if not local(folder) or not os.path.isdir(folder):
            raise RuntimeError("I can not find that folder on this PC")
        top = os.path.normpath(self.line(folder, "rev-parse", "--show-toplevel") or folder)
        at = os.path.abspath(folder)
        while not (os.path.isdir(top) and os.path.samefile(at, top)):       # its settings can claim to be about any other folder
            if os.path.dirname(at) == at:
                raise RuntimeError("that repository says its files are somewhere else, so I left it alone")
            at = os.path.dirname(at)
        return top

    def version(self, top, name):
        """The full number of a version said out loud, or "" when there is none. Only names that Git listed are ever handed back to it."""
        said = str(name or "").strip()
        if m := re.fullmatch(r"(?i)head(?:~(\d{0,4})|\^1?)?", said):
            said = "HEAD" + (f"~{m[1] or 1}" if len(said) > 4 else "")
            return self.line(top, "rev-parse", "--verify", "--quiet", said + "^{commit}", bad="")
        if re.fullmatch(r"[0-9a-f]{7,64}", said) and (got := self.line(top, "rev-parse", "--verify", "--quiet", said + "^{commit}", bad="")):
            return got
        full = self.branch(top, said)
        return self.line(top, "rev-parse", "--verify", "--quiet", full + "^{commit}", bad="") if full else ""

    def branch(self, top, said):
        """"Feature slash login" is refs/heads/feature/login. His own branches come before those of a server, and tags last."""
        names = [x for x in self.line(top, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes", "refs/tags", bad="").split("\n") if x]
        want, spoken = said.casefold(), squash(re.sub(r"\b(?:slash|dash|dot|underscore|hyphen)\b", "", said.casefold()))
        near = {x: re.sub(r"^refs/(?:heads|tags|remotes)/", "", x) for x in names}
        for test in (lambda x, short: short == said, lambda x, short: short.casefold() == want, lambda x, short: spoken and squash(short) == spoken,
                     lambda x, short: x.startswith("refs/remotes/") and spoken and squash(short.partition("/")[2]) == spoken):
            fits = [x for x, short in near.items() if test(x, short)]
            if fits:
                return min(fits, key=lambda x: ("refs/heads/", "refs/remotes/", "refs/tags/").index(re.match(r"refs/\w+/", x)[0]))
        return ""

    def empty(self, top):
        return EMPTY.get(self.line(top, "rev-parse", "--show-object-format", bad="sha1"), EMPTY["sha1"])


def local(folder):
    """A full path on a drive of this PC. A path to another PC would hand it his Windows sign-in only for looking, and it can come from a window's title."""
    return isinstance(folder, str) and "\0" not in folder and os.path.isabs(folder) and not re.match(r"[\\/]{2}", folder)


# ---- from what is in front of him to a folder ------------------------------------------
EDITOR = re.compile(r"(?i)\b(?:visual studio|code|cursor|windsurf|vscodium|sublime text|intellij|pycharm|webstorm|phpstorm|rider|goland|clion|rubymine|rustrover|android studio|zed|devenv|pycharm64|idea64|sublime_text)\b")
PROMPTS = [re.compile(p) for p in (r"^(?:\([^()]{1,40}\) ?)?(?:PS )?([A-Za-z]:\\[^<>|\"*?]*)>", r"MINGW\d\d:? ?(/[a-z](?:/[^()\n]*)?|~[^()\n]*?)(?= \(|\s*$)", r"\[([A-Za-z]:\\[^\]<>|\"*?]+)\]", r"(?:^|[\s(])([A-Za-z]:\\[^<>|\"*?()\[\]]+)")]
AWAY = re.compile(r"\[(?:SSH|WSL|Dev Container|Container|Codespaces)\b", re.I)


def paths(text):
    """The folders that a prompt or a title names in full."""
    out = []
    for p in PROMPTS:
        for m in p.finditer(text):
            x = re.split(r" [-\u2013\u2014] ", m[1])[0].strip()
            if x.startswith("~"):
                x = os.path.expanduser("~") + x[1:]
            elif drive := re.match(r"/([a-z])(/.*|)$", x):
                x = f"{drive[1].upper()}:{drive[2] or '/'}"
            if x not in out:
                out.append(x)
    return out


def names(title):
    """The parts of an editor's title, one of which is the folder: "app.py - shop - Visual Studio Code"."""
    parts = [y for x in re.split(r" [-\u2013\u2014|] ", title) for y in (x, *re.findall(r"\(([^()]+)\)", x), re.sub(r"\s*[(\[].*$", "", x))]
    return [x for x in dict.fromkeys(x.strip(" \u25cf\u2022*") for x in parts) if x and not EDITOR.fullmatch(x)]


class Finder:
    """Knows where his repositories lie: from the lists of his editors, from earlier reviews, and from the folders where people keep code."""

    def __init__(self):
        self.seen = -100, None, []
        home, one = os.path.expanduser("~"), os.environ.get("OneDrive") or ""
        docs = [os.path.join(x, y) for x in (home, one) if x for y in ("Documents", "Desktop")]
        self.roots = [os.path.join(home, *x.split("/")) for x in "source/repos repos projects code dev src git github GitHub work workspace Downloads".split()] + docs + [os.path.join(x, "GitHub") for x in docs]
        self.roots += [home] + ([rf"C:\{x}" for x in "dev code projects repos src git work".split()] if os.name == "nt" else [])
        self.editors = [os.path.join(os.environ.get("APPDATA") or os.path.join(home, ".config"), x, "User", "workspaceStorage") for x in ("Code", "Cursor", "Windsurf", "VSCodium", "Code - Insiders")]

    def opened(self):
        """The folders his editors remember, newest first."""
        found = []
        for place in self.editors:
            try:
                rows = sorted(((x.stat().st_mtime, x.path) for x in os.scandir(place) if x.is_dir()), reverse=True)[:300]
            except OSError:
                continue
            for at, path in rows:
                try:
                    with open(os.path.join(path, "workspace.json"), encoding="utf-8", errors="replace") as f:
                        where = json.loads(f.read(20_000)).get("folder") or ""
                except (OSError, ValueError, AttributeError):
                    continue
                if isinstance(where, str) and re.match(r"file:///(?!/)", where):          # not one on a server
                    where = re.sub(r"(?:%[0-9a-fA-F]{2})+", lambda m: bytes.fromhex(m[0].replace("%", "")).decode("utf-8", "replace"), where[7:])
                    where = where[1:] if re.match(r"/[A-Za-z]:", where) else where
                    if local(where):
                        found.append((at, os.path.normpath(where)))
        return [x for _, x in sorted(found, reverse=True)]

    def lying(self):
        """Repositories in the usual places, two folders deep. Looked for once in a while, not for every word of a title."""
        if time.monotonic() - self.seen[0] > 20 or self.seen[1] != self.roots:
            self.seen = time.monotonic(), self.roots, self.search()
        return self.seen[2]

    def search(self, seconds=1.5):
        end, out = time.monotonic() + seconds, []
        for root in self.roots:
            level = [root]
            for deep in range(2 if root != os.path.expanduser("~") else 1):
                below = []
                for x in level:
                    if time.monotonic() > end:
                        return out
                    try:
                        inside = [y.path for y in os.scandir(x) if y.is_dir(follow_symlinks=False) and not y.name.startswith(".")]
                    except OSError:
                        continue
                    here = [y for y in inside if os.path.exists(os.path.join(y, ".git"))]
                    out += here
                    below += [y for y in inside if y not in here]
                level = below
        return out

    def named(self, name, known=(), deep=True):
        """The folders of that name, where it was found first. "App in work" is the one of two that lies in work."""
        whole = str(name)
        for go in ((whole, ""), tuple(whole.rsplit(" in ", 1)) if " in " in whole else None):
            if not go:
                continue
            wants, inside = {squash(go[0]), squash(re.sub(r"(?i)\b(?:slash|dash|dot|underscore|hyphen)\b", "", go[0]))} - {""}, squash(go[1])
            for where in (lambda: known, self.opened, *([self.lying] if deep else [])) if wants else ():
                fits = {}
                for x in where():
                    if squash(os.path.basename(x)) in wants and (not inside or inside == squash(os.path.basename(os.path.dirname(x)))) and os.path.isdir(x):
                        fits.setdefault(os.path.normcase(os.path.realpath(x)), x)
                if fits:
                    return list(fits.values())
        return []
