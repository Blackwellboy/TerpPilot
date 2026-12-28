"""git.exe itself: found once, started without a shell, a window or a question of its own, and ended with everything it started.

A repository can name programs in its own settings, and Git starts them even when somebody only looks. So a look goes with all of those switched off.
Only what he said yes to runs with the project's hooks and settings, as it would in his terminal."""
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field

if os.name == "nt":
    import ctypes as c
    from ctypes import wintypes as w
    k = c.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w.HANDLE, [c.c_void_p, w.LPCWSTR]
    k.AssignProcessToJobObject.argtypes, k.TerminateJobObject.argtypes, k.CloseHandle.argtypes = [w.HANDLE, w.HANDLE], [w.HANDLE, w.UINT], [w.HANDLE]

LOOK, CHANGE, LONG = 20, 120, 600           # seconds. Long is for what waits for a server or for the project's own tests
MOST = 40_000_000                           # letters of an answer
KEEP = {"GIT_CEILING_DIRECTORIES", "GIT_SSH", "GIT_SSH_COMMAND", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM"}     # of what is set for Git around us. The rest could lead it to another repository
ALWAYS = {"core.fsmonitor": "false", "safe.bareRepository": "explicit", "core.quotePath": "false", "color.ui": "false", "gc.auto": "0", "maintenance.auto": "false", "submodule.recurse": "false", "fetch.recurseSubmodules": "false",
          "push.recurseSubmodules": "no", "push.followTags": "false", "log.showSignature": "false", "merge.autoStash": "false", "user.useConfigOnly": "true", "core.pager": ""}
STARTS = re.compile(r"(?is)(?:filter\..*\.(?:clean|smudge|process)|merge\..*\.driver|core\.(?:sshcommand|askpass|gitproxy|alternaterefscommand)|credential\.(?:.*\.)?helper|gpg\.(?:.*\.)?(?:program|defaultkeycommand)|remote\..*\.(?:uploadpack|receivepack|vcs)|hook\..*\.command)")
RUN = dict(commit={"pre-commit", "prepare-commit-msg", "commit-msg", "post-commit"}, switch={"post-checkout"}, merge={"pre-merge-commit", "prepare-commit-msg", "commit-msg", "post-merge"}, push={"pre-push"}, restore={"post-checkout"})
DETOUR = re.compile(r"(?i)(?:http\.(?:.*\.)?(?:proxy|sslverify|sslcainfo|sslcapath|curloptresolve)|remote\..*\.proxy)", re.S)       # with these somebody else can sit in between, and his password goes there
EVER = {"post-index-change", "reference-transaction"}


class Late(RuntimeError):
    """It took too long and was ended."""


class Halted(RuntimeError):
    """He said stop."""


@dataclass
class Repo:
    top: str
    dir: str = ""
    hooks: set = field(default_factory=set)
    starts: bool = False                    # do its own settings name programs?
    quiet: dict = field(default_factory=dict)       # what switches those off
    label: str = ""
    detour: bool = False                    # do its own settings change how a server is reached?
    config: dict = field(default_factory=dict)      # all settings that count here, his own too. Each start of Git takes a moment on Windows, so they are read once
    runs: set = field(default_factory=set)          # the same hooks and programs exactly, to see whether one came or changed while he was asked
    lies: str = ""                          # the folder with the hooks
    link: tuple = ()                        # what .git is, to see whether it still is the same one

    @property
    def name(self):
        return self.label or os.path.basename(self.top.rstrip("/\\")) or self.top


@dataclass
class Answer:
    code: int
    raw: bytes
    err: str

    @property
    def text(self):
        return self.raw.decode("utf-8", "replace").strip()

    def parts(self):
        """Names, exactly as they are, also those that are not proper text."""
        return [x.decode("utf-8", "surrogateescape") for x in self.raw.split(b"\0") if x]


class Git:
    def __init__(self, home):
        self.home, self.path, self.lock, self.running, self.halted = str(home), None, threading.Lock(), set(), False

    def program(self):
        """Where git.exe lies. Only folders with a full path count, and only the program itself: never one that lies in the folder we are in, never a .cmd that a shell would read."""
        if self.path is None:
            name, more = ("git.exe", [os.path.join(os.environ.get(v) or "", *rest) for v, *rest in (("ProgramFiles", "Git", "cmd"), ("LOCALAPPDATA", "Programs", "Git", "cmd"))]) if os.name == "nt" else ("git", [])
            found = next((p for d in (x.strip('"') for x in [*os.get_exec_path(), *more]) if os.path.isabs(d) and os.path.isfile(p := os.path.join(d, name)) and os.access(p, os.X_OK)), None)
            if not found:
                raise RuntimeError("Git is not installed on this PC, or not where programs are looked for. git-scm.com has it")
            self.path = found
            v = re.search(r"(\d+)\.(\d+)", self.run("", "version").text)
            if not v or (int(v[1]), int(v[2])) < (2, 36):
                self.path = None
                raise RuntimeError("this Git is too old to be used safely here. It has to be 2.36 or newer")
        return self.path

    def around(self, repo, look):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in KEEP}
        env |= dict(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", SSH_ASKPASS_REQUIRE="never", GIT_EDITOR=":", GIT_SEQUENCE_EDITOR=":", GIT_MERGE_AUTOEDIT="no", LANGUAGE="en",
                    NoDefaultCurrentDirectoryInExePath="1", GIT_ALLOW_PROTOCOL="none" if look else "file:git:http:https:ssh")
        put = dict(ALWAYS)
        if look:
            env |= dict(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
            put |= {"core.hooksPath": os.path.join(self.home, "no-hooks"), **(repo.quiet if isinstance(repo, Repo) else {})}
        for n, (k, v) in enumerate(put.items()):            # not with -c: that ends a name at its first "=", and a hostile one has one in it
            env |= {f"GIT_CONFIG_KEY_{n}": k, f"GIT_CONFIG_VALUE_{n}": v}
        return env | dict(GIT_CONFIG_COUNT=str(len(put)))

    def run(self, repo, *args, look=True, feed=None, wait=LOOK, after=False):
        """One command. look: nothing of the project's own runs with it. after: puts things in order, so it runs although he said stop."""
        top = repo.top if isinstance(repo, Repo) else repo
        command = [self.path or self.program(), "--no-pager", *(["-C", top] if top else []), *args]
        alone = dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name == "nt" else dict(start_new_session=True)
        # a name with a star in it is that name. Only where names are given: "stash" with the new files cannot work with it, and leaves them lying there
        with self.lock:
            if self.halted and not after:
                raise Halted("stopped")
            try:
                p = subprocess.Popen(command, cwd=self.home, env=self.around(repo, look) | (dict(GIT_LITERAL_PATHSPECS="1") if "--" in args or "--pathspec-from-file=-" in args else {}), stdin=subprocess.DEVNULL if feed is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **alone)
            except (OSError, ValueError) as e:
                raise RuntimeError(f"Git could not be started: {getattr(e, 'strerror', None) or 'a name with a character it cannot take'}") from None
            p.job = self.fence(p) if os.name == "nt" and not look else None
            self.running.add(p)
        out, end = ([], []), time.monotonic() + wait
        readers = [threading.Thread(target=self.read, args=(p, f, x), daemon=True) for f, x in ((p.stdout, out[0]), (p.stderr, out[1]))]
        feed is not None and readers.append(threading.Thread(target=self.write, args=(p, feed), daemon=True))
        for t in readers:
            t.start()
        try:
            while p.poll() is None and time.monotonic() < end and (after or not self.halted):
                try:
                    p.wait(.1)
                except subprocess.TimeoutExpired:
                    pass
            late = p.poll() is None
            if late:
                self.kill(p)
        finally:
            with self.lock:
                self.running.discard(p)
                if p.job:
                    k.CloseHandle(p.job)            # that ends nothing. What a hook leaves running on purpose goes on
                    p.job = None
        for t in readers:
            t.join(2)                       # something it left running may still hold the pipe. Nobody waits for that
        if self.halted and not after:
            raise Halted("stopped")
        if late:
            raise Late(f"Git was not done after {wait} seconds, so I ended it")
        got = b"".join(out[0])
        if len(got) > MOST:
            raise RuntimeError("Git had more to say than I can read")
        return Answer(p.returncode, got, b"".join(out[1]).decode("utf-8", "replace"))

    def read(self, p, pipe, to):
        size = 0
        try:
            while data := pipe.read1(65536):
                size += len(data)
                if size - len(data) <= MOST:
                    to.append(data)
        except (OSError, ValueError):
            pass

    def write(self, p, feed):
        try:
            p.stdin.write(feed)
            p.stdin.close()
        except (OSError, ValueError):
            pass                            # it ended before it had read all of it, and says why itself

    def fence(self, p):
        """A job of Windows around it and all it starts. The shell of Git for Windows, which runs the hooks, leaves its children without a parent, so taskkill alone does not find them."""
        job = k.CreateJobObjectW(None, None)
        if job and not k.AssignProcessToJobObject(job, int(p._handle)):
            k.CloseHandle(job)
            return None
        return job

    def kill(self, p):
        """It and everything it started: hooks, ssh, a sign-in helper."""
        with self.lock:
            p.job and k.TerminateJobObject(p.job, 1)
        try:
            if os.name == "nt":
                subprocess.run([os.path.join(os.environ.get("SystemRoot") or "C:\\Windows", "System32", "taskkill.exe"), "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
            else:
                os.killpg(p.pid, 9)
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            p.kill()
            p.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            pass

    def halt(self):
        with self.lock:
            self.halted, now = True, list(self.running)
        for p in now:
            self.kill(p)

    def open(self, folder):
        """The repository this folder is in, with what it would start by itself. None when it is in none."""
        folder = os.path.abspath(folder)
        r = self.run(folder, "rev-parse", "--show-toplevel", "--absolute-git-dir", "--git-path", "hooks", look=False)          # starts nothing, and a look would not see the hooks
        if r.code:
            if "dubious ownership" in r.err:
                raise RuntimeError("Git does not trust that folder, because it belongs to another Windows user. Whether to trust it is yours to decide, in your terminal")
            if "not a git repository" in r.err or "must be run in a work tree" in r.err or "cannot change to" in r.err or "bare" in r.err:
                return None
            raise RuntimeError("Git cannot read that folder")
        rows = r.raw.decode("utf-8", "surrogateescape").replace("\r\n", "\n").rstrip("\n").split("\n")
        if len(rows) != 3:
            raise RuntimeError("that folder has a line break in its name. I leave it alone")
        repo = Repo(os.path.normpath(rows[0]), os.path.normpath(rows[1]), lies=os.path.join(folder, rows[2]))
        try:
            real = os.path.normcase(os.path.realpath(repo.top))
            if os.path.commonpath([os.path.normcase(os.path.realpath(folder)), real]) != real or not os.path.exists(os.path.join(repo.top, ".git")):
                raise ValueError
        except ValueError:                  # its settings lead somewhere else on the disk
            raise RuntimeError("that repository says its files are in another folder. I leave it alone") from None
        return self.learn(repo)

    def alike(self, repo):
        """Is it still the same project with the same settings, hooks and programs as when he was asked?"""
        try:
            new = self.learn(Repo(repo.top, repo.dir, lies=repo.lies))
        except OSError:
            return False
        return (new.link, new.config, new.runs) == (repo.link, repo.config, repo.runs)

    def learn(self, repo):
        """What it would start by itself, and all its settings."""
        at = os.lstat(os.path.join(repo.top, ".git"))
        repo.link = at.st_dev, at.st_ino, at.st_mode, at.st_mode & 0o170000 != 0o040000 and at.st_mtime_ns        # a folder changes all the time, a file that names one does not
        try:
            with os.scandir(repo.lies) as all_:
                for e in all_:
                    if not e.name.endswith(".sample") and e.is_file() and (os.name == "nt" or os.access(e.path, os.X_OK)):
                        repo.hooks.add(re.sub(r"\.(?:exe|EXE)$", "", e.name))
                        at = os.stat(e.path)
                        repo.runs.add((e.name, at.st_mtime_ns, at.st_size))
        except OSError:
            pass                            # it has no such folder
        r = self.run(repo.top, "config", "--list", "-z", "--show-scope")
        if r.code:
            raise RuntimeError("Git cannot read the settings of that project")
        rows = r.raw.decode("utf-8", "surrogateescape").split("\0")
        for scope, row in zip(rows[::2], rows[1::2]):
            key, _, value = row.partition("\n")
            repo.config[key] = value                # the last one counts, as with Git
            if scope in ("local", "worktree") and DETOUR.fullmatch(key):
                repo.detour = True
                repo.runs.add(row)
            if scope in ("local", "worktree") and STARTS.fullmatch(key):
                repo.starts = True
                repo.runs.add(row)
                begin, _, last = key.rpartition(".")
                if key.startswith("hook."):
                    repo.hooks.add(begin[5:])
                    repo.quiet[begin + ".enabled"] = "false"
                else:
                    repo.quiet[key] = ""
                if key.startswith("filter."):
                    repo.quiet[begin + ".required"] = "false"
        return repo


def within(path, folder):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(folder)]) == os.path.realpath(folder)
    except ValueError:                          # another drive
        return False


def code(repo, what, brings=False):
    """What of the project's own runs along with this, for the question. brings: other files come with it, and where the hooks lie among the project's files, so do hooks. Git runs those right away."""
    if brings and repo.lies and within(repo.lies, repo.top) and not within(repo.lies, repo.dir):
        return code(repo, what) + ". It can also run code that comes along with it"
    hooks = sorted(repo.hooks & (RUN.get(what, set()) | EVER))
    return (f". This runs the project's own code: its {hooks[0]} hook" + (f" and {len(hooks) - 1} more" if len(hooks) > 1 else "") + (" and programs in its settings" if repo.starts else "") if hooks else
            ". This may run programs that the project's own settings name" if repo.starts else "")
