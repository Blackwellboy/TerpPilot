"""Asks git about one repository without letting that repository start anything.

A repository can bring settings of its own, and git runs programs that stand in them: also for a plain "git status". So here:

    core.fsmonitor, hooks              switched off. Settings handed in with a call count for more than the repository's own
    filters (clean, process)           have names nobody knows before, so the settings are read first and every filter found is made empty
    gpg.program                        log never checks signatures
    a missing object git would fetch   never fetched, and no way to reach a server is allowed, also not "ext::" or a folder on this PC
    submodules                         left out: git would start itself in there, with their settings
    pager, diff programs, textconv     no pager, and nothing here shows a diff
    the index                          never written (optional locks off), so no hook about that either
    core.worktree, settings elsewhere  the folder itself is what is looked at. Settings that lead to other files or to the network are not read at all
    links, pointers, alternates        followed here first, step by step and without opening them. One that leads to another PC ends it: only looking there tells it who the user is
    a bare repository in the folder    never taken instead of a damaged .git

Git's own check of who owns the folder (safe.directory) stays on, and nothing here adds an exception to it.
"""
import os
import re
import subprocess
import threading
import time
import unicodedata

WINDOWS = os.name == "nt"
OLDEST = (2, 35, 2)                             # before that, git does not check the owner everywhere
SECONDS, MOST, DRIVERS = 15, 4_000_000, 20_000  # for one call: how long, how many letters back, how many letters of settings to switch off
NOFETCH = (2, 45)                               # before that, git may look at the server's address of a partial copy before it finds out that it must not
ENTRIES, FOLDERS = 300_000, 100_000             # files in one .git, and folders of one project, that are looked through for a way to another PC
ADDRESS = {"url", "pushurl", "insteadof", "pushinsteadof"}      # a server's name may stand there: nothing here goes to it


AWAY = "it leads to another PC, and I stay on this one"


class Cannot(RuntimeError):
    """Why this repository was not looked at, in words for the user."""


def clean(text, n=70):
    """Somebody else's text on one line: no control letters, nothing that turns the writing around, not long."""
    text = " ".join("".join(" " if unicodedata.category(x)[0] == "C" or x in "\u2028\u2029" else "'" if x == '"' else x for x in text[:4000]).split())
    return text if len(text) <= n else text[:n - 1] + "…"


def network(path):
    """Is it on another PC? Only looking at such a path already greets that PC. Two slashes are, but for a drive of this one: \\\\?\\C:\\ or \\\\?\\Volume{...}."""
    path = str(path).replace("/", "\\")
    return bool(re.match(r"\\(?:\\|\?\?)", path)) and not re.match(r"(?i)\\[\\?][?.]\\(?:[a-z]:|volume\{[\w-]+\})(?:\\|$)", path)


def leads(path, most=40):
    """Where a path ends when every link in it is followed, without ever looking at another PC. Raises when it would go there."""
    todo, at = os.path.abspath(path), ""
    while True:
        if network(todo):
            raise Cannot(AWAY)
        at, parts = os.path.splitdrive(todo)[0] + os.sep, [x for x in re.split(r"[\\/]" if WINDOWS else "/", os.path.splitdrive(todo)[1]) if x]
        for n, part in enumerate(parts):
            at = os.path.join(at, part)
            try:
                to = os.readlink(at)
            except (OSError, ValueError):
                continue                        # it is none
            if network(to):
                raise Cannot(AWAY)
            to = re.sub(r"^[\\/]{2}\?[\\/](?=[A-Za-z]:)", "", to)          # Windows writes a junction's way as \\\\?\\C:\\...
            most -= 1
            if most < 0:
                raise Cannot("its links go round in circles")
            todo = os.path.normpath(os.path.join(os.path.dirname(at), to, *parts[n + 1:]))
            break
        else:
            return at


def find():
    """Where git is. Only from the PATH's full folders, never from the folder we happen to be in."""
    name = "git.exe" if WINDOWS else "git"
    places = [p.strip('"') for p in os.environ.get("PATH", "").split(os.pathsep)]
    if WINDOWS:
        places += [os.path.join(os.environ.get(k) or "C:\\Program Files", *more) for k, more in (("ProgramFiles", ("Git", "cmd")), ("LOCALAPPDATA", ("Programs", "Git", "cmd")))]
    return next((os.path.join(p, name) for p in places if os.path.isabs(p) and not network(p) and os.path.isfile(os.path.join(p, name))), None)


def small(path, most=1_000_000):
    """What is in a file of git's, or nothing when there is none."""
    return raw(path, most).decode("utf-8", "replace")


def raw(path, most):
    if not os.path.lexists(path):
        return b""
    if not os.path.isfile(path):                # a pipe would never end
        raise Cannot("its .git folder is damaged")
    with open(path, "rb") as f:
        data = f.read(most + 1)
    if len(data) > most:
        raise Cannot("its settings are too long")
    return data


def real(folder):
    """Where the .git of this folder really is, and the folder that it shares with other worktrees. Both may be the same."""
    at = leads(os.path.join(folder, ".git"))
    if os.path.isfile(at):                      # a worktree or a submodule: the way to the real one stands in it
        to = small(at, 10_000).removeprefix("gitdir:").strip()
        if network(to):
            raise Cannot(AWAY)
        at = leads(os.path.join(folder, to))
    common = small(leads(os.path.join(at, "commondir")), 10_000).strip()
    if network(common):
        raise Cannot(AWAY)
    return at, leads(os.path.join(at, common))


def links(*bases):
    """Any link in there, however deep: git opens refs and objects by name."""
    todo, seen = list(set(bases)), 0
    while todo:
        try:
            with os.scandir(todo.pop()) as inside:
                for x in inside:
                    seen += 1
                    if x.is_symlink():
                        leads(x.path)
                    elif x.is_dir(follow_symlinks=False) and x.name not in ("lfs", "hooks"):
                        todo.append(x.path)
        except OSError:
            continue
        if seen > ENTRIES:
            raise Cannot("its .git folder has more files than I can check")


def alternates(objects, deep=0):
    """Other folders where git looks for objects, and those that these name."""
    if deep > 5:                                # git gives up there as well
        return
    for line in small(leads(os.path.join(objects, "info", "alternates"))).split("\n"):
        line = line.rstrip("\r")
        if not line.strip() or line[0] == "#":
            continue
        if line.lstrip()[0] == '"' and "\\" in line:               # written with codes for letters, which can hide what it says
            raise Cannot("it keeps objects at a place that I cannot make out")
        line = line.strip(' \t"')
        if network(line):
            raise Cannot(AWAY)
        alternates(leads(os.path.join(objects, line)), deep + 1)


def guard(folder, halt=None):
    """Reads what git would follow, before git does. Raises when it leads to the network or to settings that lie elsewhere."""
    at, common = real(folder)
    if not re.match(r"ref:\s*refs/|[0-9a-f]{40}", small(leads(os.path.join(at, "HEAD")), 10_000)) or not all(os.path.isdir(leads(os.path.join(common, x))) for x in ("objects", "refs")):
        raise Cannot("its .git folder is damaged")                  # git would go on and look for another one, in the folder itself or above it
    links(at, common)
    alternates(leads(os.path.join(common, "objects")))
    for base in {at, common}:
        for name in ("config", "config.worktree"):
            text = re.sub(r'\\\r?\n|"', "", small(leads(os.path.join(base, name))))
            if re.search(r"\[\s*include", text, re.I):
                raise Cannot("its settings lead to other files, and I do not follow those")
            if any(m[1].casefold() not in ADDRESS for m in re.finditer(r"([\w-]+)\s*=\s*(?:[\\/]{2}|[\\/]\?\?)", text)) or re.search(r"(?i)refstorage\s*=\s*\w+:", text):
                raise Cannot(AWAY)
    nested(folder, halt, [os.path.join(base, x) for base in {at, common} for x in names(base) if x == "index" or x.startswith("sharedindex.")])


def names(folder):
    try:
        return os.listdir(folder)
    except OSError:
        return []


def nested(folder, halt, indexes):
    """Repositories inside this one: git looks where their .git leads, though it says nothing about them.
    An ignored node_modules is large, and git does not go into it. Only an index that lists a submodule could send it there."""
    lists, seen, todo = any(b"\x00\x00\xe0\x00" in raw(leads(x), 200_000_000) for x in indexes), 0, [(folder, False)]
    while todo:
        here, ignored = todo.pop()
        seen += 1
        if halt is not None and halt.is_set():
            raise Cannot("you said stop")
        if seen > FOLDERS:
            raise Cannot("it has more folders than I can check")
        try:
            with os.scandir(here) as all_:
                inside = {x.name: x for x in all_ if x.name.casefold() == ".git" or x.name == ".gitignore" or x.is_dir(follow_symlinks=False) and not leads_away(x)}
        except OSError:
            continue
        if here != folder and any(x.casefold() == ".git" for x in inside):
            links(*real(here))
        ignored, skip = leaves_out(inside[".gitignore"].path, ignored) if ".gitignore" in inside else (ignored, ignored)
        todo += [(x.path, ignored) for n, x in inside.items() if n.casefold() not in (".git", ".gitignore") and not (skip and not lists and n == "node_modules" and not os.path.lexists(os.path.join(x.path, ".git")))]


def leaves_out(ignore, before):
    """Does this .gitignore leave out node_modules: (in every folder below, in this one)? before: whether one further up did."""
    lines = [x.strip() for x in small(leads(ignore)).splitlines()]
    if any(x[0] == "!" and (not re.fullmatch(r"![\w./-]+", x) or x.rstrip("/").endswith("node_modules")) for x in lines if x):
        return False, False                     # an exception that could bring it back
    all_ = before or bool({"node_modules", "node_modules/"} & set(lines))
    return all_, all_ or bool({"/node_modules", "/node_modules/"} & set(lines))


def leads_away(entry):
    """A link or junction: behind it lies a folder that the user did not name."""
    st = entry.stat(follow_symlinks=False)
    return entry.is_symlink() or getattr(st, "st_reparse_tag", 0) in (0xA000000C, 0xA0000003)


class Git:
    def __init__(self, data):
        self.data, self.halt, self.exe, self.old, self.lazy = str(data), threading.Event(), None, False, False

    def ready(self):
        """Raises when there is no git to work with."""
        self.exe = self.exe if self.exe and os.path.isfile(self.exe) else None
        if self.exe is None:
            self.exe = find()
            if self.exe is None:
                raise RuntimeError("Git is not installed on this PC, so I cannot look at repositories")
            m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", self.run(["--version"], {})[1])
            which = tuple(int(x or 0) for x in m.groups()) if m else (0,)
            self.old, self.lazy = which < OLDEST, which < NOFETCH
        if self.old:
            self.exe = None                     # looked at again next time: they may have updated it
            raise RuntimeError("The Git on this PC is too old to look at repositories safely. Please update it")

    def around(self, folder, more):
        """What git gets to know. Nothing it was told by whoever started TerpPilot, and our settings over the repository's."""
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env |= dict(LC_ALL="C", LANGUAGE="C", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="", SSH_ASKPASS="", GIT_PAGER="cat",
                    GIT_ALLOW_PROTOCOL="none", GIT_NO_LAZY_FETCH="1", GIT_CEILING_DIRECTORIES=os.path.dirname(folder) if folder else "")
        ours = {"core.fsmonitor": "false", "core.hooksPath": os.path.join(self.data, "no-hooks"), "log.showSignature": "false", "status.submoduleSummary": "false",
                "credential.helper": "", "protocol.allow": "never", "safe.bareRepository": "explicit",
                "core.useBuiltinFSMonitor": "false", "core.virtualFilesystem": "", "core.useGvfsHelper": "false"} | more
        env["GIT_CONFIG_COUNT"] = str(len(ours))
        for n, (key, value) in enumerate(ours.items()):
            env[f"GIT_CONFIG_KEY_{n}"], env[f"GIT_CONFIG_VALUE_{n}"] = key, value
        return env

    def run(self, words, more, folder=""):
        """One call. Gives (did it work, what it wrote, was that cut off)."""
        call = [self.exe, "--no-pager", "--no-optional-locks"] + (["-C", folder, "--work-tree", folder] if folder else []) + words
        try:
            p = subprocess.Popen(call, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.data, env=self.around(folder, more),
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), start_new_session=not WINDOWS)
        except (OSError, ValueError):
            raise Cannot("git did not start")
        out, err = bytearray(), bytearray()

        def read(pipe, to, most):
            while len(to) <= most and (part := pipe.read1(65536)):
                to += part
        threads = [threading.Thread(target=read, args=x, daemon=True) for x in ((p.stdout, out, MOST), (p.stderr, err, 20_000))]
        [t.start() for t in threads]
        end = time.monotonic() + SECONDS
        try:
            while p.poll() is None or any(t.is_alive() for t in threads):
                next((t for t in threads if t.is_alive()), threads[0]).join(.02)
                if self.halt.is_set():
                    raise Cannot("you said stop")
                if len(out) > MOST or len(err) > 20_000:
                    break
                if time.monotonic() > end:
                    raise Cannot(f"git took longer than {SECONDS} seconds")
        finally:
            if p.poll() is None:
                self.kill(p)
        if len(out) > MOST:
            return True, out[:MOST].decode("utf-8", "replace"), True
        good = p.returncode == 0
        return good, (out if good else err).decode("utf-8", "replace"), False

    def kill(self, p):
        """With everything it started: git.exe on the PATH is only a small one that starts the real one."""
        try:
            if WINDOWS:
                subprocess.run([os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "taskkill.exe"), "/F", "/T", "/PID", str(p.pid)], timeout=5,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                os.killpg(p.pid, 9)
        except (OSError, subprocess.SubprocessError):
            pass
        p.kill()

    def ask(self, folder, words, more):
        ok, text, cut = self.run(words, more, folder)
        if not ok:
            if "dubious ownership" in text:
                raise Cannot("its folder belongs to somebody else, so Git does not trust it")
            if "not a git repository" in text:
                raise Cannot("its .git folder is damaged")
            line = next((x for x in text.splitlines() if x.startswith(("fatal:", "error:"))), "")
            raise Cannot(f"git says {clean(line.split(':', 1)[1], 100)}" if line else "git gave no answer")
        return text, cut

    def settings(self, folder):
        """What has to be switched off in this one, and the user's own address for its commits."""
        text, cut = self.ask(folder, ["config", "--list", "-z"], {})
        off, email = {}, ""
        for x in text.split("\0"):
            key, _, value = x.partition("\n")
            low = key.casefold()
            if low == "user.email":
                email = value
            if self.lazy and (low == "extensions.partialclone" or low.startswith("remote.") and low.endswith((".promisor", ".partialclonefilter"))):
                raise Cannot("it is a partial copy, and the Git on this PC is too old to look at one without contacting its server. Please update Git")
            if low.startswith("filter.") and low.count(".") > 1:
                name = key[:key.rindex(".")]
                off |= {name + ".clean": "", name + ".smudge": "", name + ".process": "", name + ".required": "false"}
            if low.startswith("hook.") and low.count(".") > 1:              # newer gits have hooks in the settings as well
                off[key[:key.rindex(".")] + ".enabled"] = "false"
        if cut or sum(map(len, off)) > DRIVERS or any("\ufffd" in k for k in off):       # one that is not switched off could run
            raise Cannot("its settings are too odd to look at it safely")
        return off, email

    def state(self, folder):
        """Branch, what is changed, and how far it is from its server's branch as of the last contact."""
        guard(folder, self.halt)
        off, email = self.settings(folder)
        text, cut = self.ask(folder, ["status", "--porcelain=v2", "-z", "--branch", "--show-stash", "--ahead-behind", "--untracked-files=normal", "--ignore-submodules=all"], off)
        s = dict(folder=folder, off=off, email=email, cut=cut, files=[], branch="", first=False, upstream="", ahead=0, behind=0, stash=0, submodules=os.path.lexists(os.path.join(folder, ".gitmodules")))
        parts = iter(text.split("\0")[:-1])     # the last one is empty, or cut off half way
        for x in parts:
            kind, _, rest = x.partition(" ")
            if kind == "#":
                what, _, value = rest.partition(" ")
                if what == "branch.head":
                    s["branch"] = "" if value == "(detached)" else value
                elif what == "branch.oid":
                    s["first"], s["at"] = value == "(initial)", value[:7]
                elif what == "branch.upstream":
                    s["upstream"] = value
                elif what == "branch.ab":
                    s["ahead"], s["behind"] = (abs(int(n)) for n in value.split())
                elif what == "stash":
                    s["stash"] = int(value)
            elif kind == "?":
                s["files"].append(("new", rest))
            elif kind in ("1", "2", "u"):
                xy, path = rest[:2], rest.split(" ", {"1": 7, "2": 8, "u": 9}[kind])[-1]
                if kind == "2":
                    next(parts, "")             # what it was called before
                s["files"].append(("in conflict" if kind == "u" else "deleted" if "D" in xy else "new" if "A" in xy else "renamed" if "R" in xy else "changed", path))
        if s["first"] and s["branch"].casefold() == "(null)":              # what git writes when HEAD names no branch at all
            raise Cannot("its .git folder is damaged")
        s["filtered"] = self.filtered(folder, off, [p for how, p in s["files"] if how == "changed"][:100])
        return s

    def filtered(self, folder, off, paths):
        """How many of them only a filter such as Git LFS could compare. They may look changed and not be."""
        names = {k[7:-6] for k in off if k.startswith("filter.") and k.endswith(".clean")}
        if not names or not paths:
            return 0
        got = self.ask(folder, ["check-attr", "-z", "filter", "--", *paths], off)[0].split("\0")
        return sum(x in names for x in got[2::3])

    def commits(self, s, *which):
        """The newest that fit: [(when, branch, first line)], and whether there are more. which: more words for git log."""
        starts = ["--branches"] + ["HEAD"] * (not s["branch"] and not s["first"])
        text, cut = self.ask(s["folder"], ["log", "-z", "-n", "201", "--no-show-signature", "--no-ext-diff", "--no-textconv", "--no-patch", "--no-color", "--no-decorate", "--no-mailmap", "--encoding=UTF-8",
                                           "--format=%ct%x09%S%x09%s", *starts, *which, "--"], s["off"])
        rows = [x.split("\t", 2) for x in text.split("\0") if x.count("\t") >= 2]
        return [(int(at), ref.removeprefix("refs/heads/"), line) for at, ref, line in rows[:200]], cut or len(rows) > 200

    def remotes(self, s):
        return bool(self.ask(s["folder"], ["for-each-ref", "--count=1", "--format=x", "refs/remotes"], s["off"])[0].strip())
