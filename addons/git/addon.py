"""Local Git by voice. Looking needs no question. What changes something asks first, with the project, the branch and the count in the question, and looks again after the yes: when it is not what he said yes to any more, nothing happens."""
import os
import re
import time
from dataclasses import dataclass, field

from .names import KEYS, ONES, TENS, branch, count, either, honest, match, number, shown, some, sure, tidy
from .tool import CHANGE, LONG, Git, Halted, Late, code
from .where import Places, dev, native, open_file, same

LOOKS = {"status", "branch", "branches", "log", "who", "stashes", "conflicts", "projects"}
ALSO = dict(changes="status", diff="status", behind="branch", ahead="branch", commits="log", history="log", blame="who", checkout="switch", create="new", unstash="pop", back="pop", restore="discard", sync="pull", uncommit="undo", **{"stash list": "stashes", "undo commit": "undo"})
NEVER = {"force": "I do not force a push. It can wipe out commits that others have put there, and nobody could bring them back from here", "reset": "I do not reset hard. It throws away work that is not committed, for good. I can stash it, which clears the folder as well and can be brought back",
         "clean": "I do not run clean. It deletes files that Git has no copy of", "rebase": "I do not rebase. It rewrites commits, and halfway through it needs your eyes. I can merge", "amend": "I do not rewrite commits. While it is not pushed, I can undo the last one, and then you commit again",
         "": "I do not rewrite history or delete branches. That is safer in your terminal"}
SHARED = re.compile(r"(?i)(?:main|master|trunk|develop|development|dev|stable|prod|production|live|(?:release|hotfix)s?(?:[/_-].*)?)")
SHY = re.compile(r"(?i)\.env(?:\.(?!example$|sample$|template$|dist$|defaults?$).*)?|(?!.*\.(?:example|sample|template)\.).*\.env|.*\.(?:pem|key|pfx|p12|jks|keystore|kdbx|ppk|ovpn|asc)|id_(?:rsa|dsa|ecdsa|ed25519)|\.(?:npmrc|pypirc|netrc|htpasswd|git-credentials|pgpass)|_netrc"
                 r"|(?:.*[._-])?(?:secrets?|credentials?|passwords?|tokens?|service[_-]?account)(?:[._-].*)?\.(?:json|ya?ml|toml|ini|cfg|conf|xml|txt|csv|properties|tfvars)|credentials|secrets?|.*\.tfvars|local\.settings\.json")
BIG, READ, MUCH, NEW = 5_000_000, 5_000_000, 50_000_000, 500      # a big file, as much of one and of all as is looked through for keys, and more new files than that are an accident
OURS = "Discarded with TerpPilot: "
BUSY = dict(MERGE_HEAD="a merge", CHERRY_PICK_HEAD="a cherry-pick", REVERT_HEAD="a revert", **{"rebase-merge": "a rebase", "rebase-apply": "a rebase"})
STALE = "It changed while I asked, so I did nothing. Say it again and I look anew"


@dataclass
class File:
    path: str
    staged: str = "."
    here: str = "."         # M changed, D deleted, A new
    new: bool = False       # Git does not know it yet
    clash: bool = False


@dataclass
class State:
    head: str = ""          # the last commit, "" when there is none yet
    branch: str = ""        # "" when he is on no branch
    upstream: str = ""
    ahead: int = 0
    behind: int = 0
    known: bool = False     # are those two numbers true? Not when the branch is gone over there
    files: list = field(default_factory=list)
    doing: str = ""         # "a merge", when one is not finished
    stamp: tuple = ()       # another one as soon as anything is different

    def clashes(self):
        return [f.path for f in self.files if f.clash]


def feed(paths):
    return b"".join(p.encode("utf-8", "surrogateescape") + b"\0" for p in paths)


def plain(data):
    """A file as text to look for keys in. PowerShell writes UTF-16, with a zero beside every letter."""
    return data.replace(b"\0", b"").decode("utf-8", "replace")


def ago(seconds):
    n, one = next(((int(seconds // s), w) for s, w in ((86400, "day"), (3600, "hour"), (60, "minute")) if seconds >= s), (0, ""))
    return f"{count(n, one)} ago" if n else "just now"


def place(url):
    """Where a remote is, as he knows it, without the password that may stand in it. The server is never cut off and never hidden behind a name that only looks like one."""
    url = re.sub(r"(?<=://)[^/\s?#]+@", "", str(url).strip())        # what stands behind ? or # is no longer the server's name
    m = re.match(r"(?i)(?!file:)[a-z][\w+.-]*://([^/:?#]+)(?::\d+)?/*(.*)", url) or re.match(r"(?i)(?:file:)?[\\/]{2}([^\\/]+)[\\/]+(.*)", url) or re.match(r"(?:[^@/\\:\s]+@)?([^/\\:\s]{2,}):(?!//)(.*)", url)
    bits = [x for x in re.split(r"[/\\]", re.sub(r"[?#].*", "", m[2] if m else url)) if x]
    last = tidy(re.sub(r"\.git$", "", "/".join(bits if len(bits) < 5 else [bits[0], "…", *bits[-2:]]) if m else "/".join(bits[-1:])), 70)
    return f"{last or 'something'} on {shown(m[1])}" + ("" if m[1].isascii() else " (careful, that name has letters that can look like others)") if m else f"the folder {last}"


def why(err, hook=""):
    """What went wrong, in his words. What Git or a server writes is only looked at for what is known, and else told as one short line."""
    for sign, says in ((r"index\.lock|Another git process", "another Git program is at work in this project, or left its lock file behind"),
                       (r"Authentication failed|could not read (?:Username|Password)|terminal prompts disabled|Permission denied \(|Invalid username|returned error: 40[13]|Cannot prompt", "the server wants you to sign in. Do that once in your terminal, then say it again"),
                       (r"Host key verification failed", "that server is not known to this PC yet. Connect to it once in your terminal"), (r"Repository not found|does not appear to be a git repository|returned error: 404", "there is no such repository there, or you may not see it"),
                       (r"Could not resolve host|Failed to connect|Connection (?:refused|reset|timed out|closed)|timed out|unable to access", "the server cannot be reached"),
                       (r"GH006|protected branch|pre-receive hook declined", "the server does not take commits on that branch directly"), (r"GH013|secret", "the server refused it because of one of its rules, such as a key in a commit"),
                       (r"non-fast-forward|fetch first|stale info", "there are commits over there that you do not have. Pull first"), (r"Not possible to fast-forward|Diverging", "both sides have new commits, so it takes a merge"),
                       (r"already (?:checked out|used by worktree)", "that branch is open in another folder already"), (r"gpg failed|failed to sign|signing failed", "it could not be signed with your key"),
                       (r"transport '.*' not allowed", "it uses a kind of connection that I do not start")):
        if re.search(sign, err, re.I) and (hook in ("", "pre-push") or re.search(r"index\\.lock|gpg", sign)):       # a commit asks no server: there it is only what the project's tests print
            return says
    if re.search(r"would be overwritten|already exists, no checkout", err):
        names = [x.strip() for x in re.findall(r"^\t(.+)$", err, re.M)] or [m[1] for m in re.finditer(r"^(.+) already exists, no checkout", err, re.M)]
        return f"your own version of {some(names) if names else 'some files'} would be overwritten. Commit or stash first"
    lines = [tidy(x, 140) for x in err.splitlines() if x.strip() and not re.match(r"hint:|warning: .*(?:LF|CRLF) will be|error: failed to push some refs|Not committing merge|To |Done$", x)]
    said = next((re.sub(r"^(?:error|fatal): ", "", x) for x in lines if re.match(r"(?:error|fatal): ", x)), "")
    if hook and not said:
        return f"the project's own {hook} hook stopped it" + (f". It said: {lines[-1]}" if lines else "")
    return said.rstrip(".") or (lines[-1].rstrip(".") if lines else "Git did not say why")


class Addon:
    DO = {"git"}
    PROMPT = r"""
    Git in a project on this PC: the one in "project", else the one in front, else the last one used. He is told and asked by itself.
    {"do":"git","act":"status"}  what he changed. Also "branch" (which one, ahead or behind), "branches", "stashes", "conflicts", "projects"
    {"do":"git","act":"log","n":5}  the last commits
    {"do":"git","act":"who","file":"app.py"}  who changed it last; without "file" the one in the editor
    {"do":"git","act":"commit","message":"Fix the login"}  everything, or with "staged":true. "include":[".env"] only when he named that file. No message from him: ask for it
    {"do":"git","act":"switch","branch":"feature/login"}  also "merge", and "new" to make one. The branch as he said it
    {"do":"git","act":"stash"}  also "pop" (with "n"), "undo" (the last commit), "fetch", "pull", "push"
    {"do":"git","act":"discard","file":"app.py"}  "pop" with that "file" brings it back
    {"do":"git","act":"add","path":"C:\\dev\\app"}  learns where a project lies
    {"do":"git","act":"never","what":"force push"}  the answer to hard reset, force push, clean, rebase and amend. Never do those another way
    End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.git, self.places, self.lost = host, Git(host.data), Places(host.data), ""        # lost: why the window in front did not say which project

    # ---- which project ------------------------------------------------------------
    def repo(self, step, window, looks):
        """The project that is meant. Asks instead of guessing."""
        said = str(step.get("project") or "").strip()
        if said and re.search(r"[\\/]", said) and native(said):
            return self.take(native(said), "that folder is in no Git project")
        if said:
            got = self.places.named(said)
            if len(got) != 1:               # the one in front settles it, when it is one of them
                try:
                    front = self.front(window, False)
                except RuntimeError:
                    front = None
                if front and (match(said, [os.path.basename(front.top)]) if not got else any(same(p) == same(front.top) for p in got)):
                    return front
            if not got:
                raise RuntimeError(f"I know no project called {tidy(said, 40)}. Say in which folder it is, or open it in your editor")
            return self.take(self.one(got))
        if front := self.front(window, looks):
            return front
        if self.lost and not looks:         # he sees one project and another one would be changed
            raise RuntimeError(self.lost + ". Say which project you mean")
        if last := self.places.there():
            return self.take(last[0])
        raise RuntimeError((self.lost + ". " if self.lost else "") + "Which project? Say its name or its folder, or bring it to the front in your editor")

    def one(self, got):
        if len(got) > 1:
            twice = len({os.path.basename(p) for p in got}) < len(got)
            raise RuntimeError("which project do you mean, " + either([f"{os.path.basename(p)} in {os.path.basename(os.path.dirname(p)) or 'the root'}" if twice else os.path.basename(p) for p in got]) + "?")
        return got[0]

    def front(self, window, easy):
        """The one in the window in front, or None when that window says nothing. easy: for a look the last one used will do, as its name is told."""
        if not window:
            return None
        if not getattr(window, "title", "") and not getattr(window, "term", None) and hasattr(window, "read"):
            try:
                window.read()
            except Exception:               # a private window, a game, one that is gone: then it says nothing
                return None
        kind, value = self.places.front(window) or ("", "")
        if kind == "far":
            if easy:
                raise RuntimeError("the project in front is not on this PC's own disk, and I can only work with those")
            self.lost = "the project in front is not on this PC's own disk"
        elif kind == "path":
            if repo := os.path.isdir(value) and self.git.open(value):
                return self.used(repo)
            self.lost = f"the folder in front, {tidy(os.path.basename(value) or value, 40)}, is in no Git project"
        elif kind in ("name", "maybe"):          # maybe: only one word stands there, a folder or a loose file
            for name in value:
                if got := self.places.named(name, exactly=True):
                    return self.take(self.one(got))
            self.lost = f"I do not know where {tidy(value[0], 40)} lies, which your editor shows"
            if easy and kind == "name":
                raise RuntimeError(self.lost + ". Say its folder once")
        elif getattr(window, "term", None):
            self.lost = "the terminal in front does not say in which folder it is"
        return None

    def take(self, path, no="that folder is in no Git project any more"):
        repo = os.path.isdir(path) and self.git.open(path)
        if not repo:
            raise RuntimeError(no)
        return self.used(repo)

    def used(self, repo):
        self.places.keep(repo.top)
        if not honest(repo.name):
            raise RuntimeError("that project's folder has characters in its name that cannot be seen. I leave it alone")
        if any(os.path.basename(p).casefold() == repo.name.casefold() and same(p) != same(repo.top) for p in self.places.known):
            repo.label = f"{repo.name} in {os.path.basename(os.path.dirname(repo.top)) or 'the root'}"
        return repo

    # ---- looking -----------------------------------------------------------------
    def look(self, repo, *args, **more):
        """The answer to a question that Git must be able to answer."""
        r = self.git.run(repo, *args, **more)
        if r.code:
            raise RuntimeError(why(r.err))
        return r

    def state(self, repo):
        s, rows = State(), iter(self.look(repo, "status", "--porcelain=v2", "-z", "--branch", "--untracked-files=all", "--no-renames", "--ignore-submodules=dirty").parts())
        for row in rows:
            kind, _, rest = row.partition(" ")
            if kind == "#":
                key, _, value = rest.partition(" ")
                if key == "branch.oid":
                    s.head = "" if value == "(initial)" else value
                elif key == "branch.head":
                    s.branch = "" if value == "(detached)" else value
                elif key == "branch.upstream":
                    s.upstream = value
                elif key == "branch.ab":
                    s.ahead, s.behind, s.known = *(abs(int(x)) for x in value.split()), True
            elif kind == "?":
                s.files.append(File(rest, here="A", new=True))
            elif kind in ("1", "2", "u"):
                bits = rest.split(" ", dict(zip("12u", (7, 8, 9)))[kind])
                s.files.append(File(bits[-1], bits[0][0], bits[0][1], clash=kind == "u"))
                kind == "2" and next(rows, None)            # its old name
            s.stamp += () if kind == "#" else (row,)
        s.doing = next((says for x, says in BUSY.items() if os.path.exists(os.path.join(repo.dir, x))), "")
        s.stamp += s.head, s.branch, s.doing, *(self.print(repo, f.path) for f in s.files)
        return s

    def print(self, repo, path):
        try:
            at = os.lstat(os.path.join(repo.top, path))
            return at.st_mtime_ns, at.st_size
        except (OSError, ValueError):
            return None

    def status(self, repo, step, window):
        s = self.state(repo)
        on = f"{repo.name}, " + (f"branch {tidy(s.branch)}" if s.branch else "on no branch")
        if not s.files:
            return f"{on}: nothing has changed since the last commit." if s.head else f"{on}: empty, no commits yet."
        kinds = dict(Changed=[], New=[], Deleted=[], Conflicts=[])
        for f in s.files:
            kinds["Conflicts" if f.clash else "Deleted" if "D" in (f.here, f.staged) and f.here != "M" else "New" if f.new or f.staged == "A" else "Changed"].append(f.path)
        more = ". ".join(f"{k}: {some(v)}" for k, v in kinds.items() if v)
        staged = sum(f.staged != "." and not f.clash for f in s.files)
        return f"{on}: {count(len(s.files), 'file')}. {more}.{self.lines(repo, s)}" + (f" {staged if staged < len(s.files) else 'All'} staged." if staged else "") + (f" {s.doing.capitalize()} is not finished." if s.doing else "")

    def lines(self, repo, s, *paths):
        """How many lines came and went, in what Git already knew."""
        if not s.head:
            return ""
        rows = [x.split("\t")[:2] for x in self.look(repo, "diff", "--numstat", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", "--ignore-submodules=dirty", "HEAD", "--", *paths).parts()]
        more, less = (sum(int(x[n]) for x in rows if len(x) == 2 and x[n].isdigit()) for n in (0, 1))
        return f" {count(more, 'line')} added, {less:,} removed." if more or less else ""

    def branch(self, repo, step, window):
        s = self.state(repo)
        if not s.branch:
            return f"{repo.name} is on no branch, but on a single commit. Make a branch before you commit there."
        begin = f"{repo.name} is on {tidy(s.branch)}"
        if not s.upstream or not s.known:
            return f"{begin}. " + (f"The branch it follows, {tidy(s.upstream)}, is gone." if s.upstream else "It is only on this PC so far." if self.remotes(repo) else "The project has no server.")
        try:
            seen = "as of " + ago(time.time() - os.path.getmtime(os.path.join(repo.dir, "FETCH_HEAD")))
        except OSError:
            seen = "as far as this PC knows"
        there = tidy(s.upstream)
        says = f"{count(s.behind, 'commit')} behind {there}" + (f" and {s.ahead:,} ahead" if s.ahead else "") if s.behind else f"{count(s.ahead, 'commit')} ahead of {there}, not behind" if s.ahead else f"level with {there}"
        return f"{begin}, {says}, {seen}. Say fetch to ask the server now."

    def refs(self, repo):
        """All branches as {name: (full name, commit, when)}, the newest first. Of those on a server only the ones that are not here."""
        rows = [x.split("\0") for x in self.look(repo, "for-each-ref", "--sort=-committerdate", "--format=%(refname)%00%(objectname)%00%(committerdate:relative)", "refs/heads", "refs/remotes").raw.decode("utf-8", "surrogateescape").splitlines()]
        here = {ref[11:]: (ref, sha, when) for ref, sha, when in rows if ref.startswith("refs/heads/") and honest(ref) and ref[11] != "-"}
        there, out = {}, dict(here)
        for ref, sha, when in rows:
            far, _, name = ref[13:].partition("/")
            if ref.startswith("refs/remotes/") and honest(ref) and name and name != "HEAD" and name[0] != "-" and far[0] != "-":
                there.setdefault(name, []).append((f"{far}/{name}", (ref, sha, when)))
        for name, all_ in there.items():
            for full, row in all_:
                name in here or out.setdefault(name if len(all_) == 1 else full, row)
        return out

    def branches(self, repo, step, window):
        now, all_ = self.state(repo).branch, self.refs(repo)
        here = [n for n, (ref, *_) in all_.items() if ref.startswith("refs/heads/")]
        if not here:
            return f"{repo.name} has no branches yet."
        rest = [n for n in here if n != now]
        return f"{repo.name} has {count(len(here), 'branch', 'branches')} here" + (f", you are on {tidy(now)}" if now else "") + "." + (f" The others, newest first: {', '.join(tidy(x, 50) for x in rest[:6])}" + (f" and {len(rest) - 6} more" if len(rest) > 6 else "") + "." if rest else "") + \
            (f" {len(all_) - len(here)} more only on the server." if len(all_) > len(here) else "")

    def log(self, repo, step, window):
        if not self.state(repo).head:
            return f"{repo.name} has no commits yet."
        n = max(1, min(number(step.get("n") or 5) or 5, 20))
        rows = [x.split("\x1f") for x in self.look(repo, "log", f"-n{n}", "-z", "--no-show-signature", "--no-color", "--format=%s%x1f%an%x1f%cr", "HEAD", "--").raw.decode("utf-8", "replace").split("\0") if x]
        lines = [f"{tidy(what) or 'no message'}, by {tidy(who, 40)}, {tidy(when, 30)}." for what, who, when in (r for r in rows if len(r) == 3)]
        return f"{repo.name}: {lines[0]}" if len(lines) == 1 else "\n".join([f"The last {len(lines)} in {repo.name}:", *(f"{n}. {x}" for n, x in enumerate(lines, 1))])

    def files(self, repo):
        return self.look(repo, "ls-files", "-z").parts()

    def pick(self, said, real, what):
        got = match(said, real)
        if not got:
            raise RuntimeError(f"there is no {what} like {tidy(said, 60)}")
        if len(got) > 1:
            raise RuntimeError(f"which {what} do you mean, {either(got)}?")
        return got[0]

    def who(self, repo, step, window):
        said = str(step.get("file") or "").strip() or open_file(window)
        if not said:
            raise RuntimeError("which file? Say its name, or open it in your editor")
        path = self.pick(said, self.files(repo), "file")
        s = self.state(repo)
        got = self.look(repo, "log", "-1", "-z", "--no-show-signature", "--no-color", "--format=%s%x1f%an%x1f%cr", "HEAD", "--", path).raw.decode("utf-8", "replace").strip("\0").split("\x1f") if s.head else []
        mine = any(f.path == path for f in s.files)
        if len(got) != 3:
            return f"{some([path])} was never committed."
        return f"{tidy(got[1], 40)} changed {some([path])} last, {tidy(got[2], 30)}: {tidy(got[0])}." + (" And there are changes in it that are not committed yet." if mine else "")

    def stash_list(self, repo):
        """[(commit, what it says, when)], the newest first."""
        rows = [x.split("\x1f") for x in self.look(repo, "stash", "list", "-z", "--no-show-signature", "--format=%H%x1f%gs%x1f%cr").raw.decode("utf-8", "surrogateescape").split("\0") if x]
        return [(r[0], re.sub(r"^(?:WIP on|On) [^:]+: (?:[0-9a-f]{7,40} )?", "", r[1]), r[2]) for r in rows if len(r) == 3]

    def stashes(self, repo, step, window):
        all_ = self.stash_list(repo)
        if not all_:
            return f"The stash of {repo.name} is empty."
        return "\n".join([f"{count(len(all_), 'entry', 'entries')} in the stash of {repo.name}:", *(f"{n}. {tidy(what)}, {tidy(when, 30)}." for n, (_, what, when) in enumerate(all_[:5], 1)), *([f"And {len(all_) - 5} more."] if len(all_) > 5 else [])])

    def conflicts(self, repo, step, window):
        s = self.state(repo)
        if s.clashes():
            return f"{repo.name} has conflicts in {count(len(s.clashes()), 'file')}: {some(s.clashes(), 5)}." + (f" {s.doing.capitalize()} waits for them." if s.doing else "")
        return f"No conflicts in {repo.name}." + (f" But {s.doing} is not finished." if s.doing else "")

    def projects(self, step):
        all_ = self.places.there()
        return f"I know {count(len(all_), 'project')}, the last one used first: {some(all_, 8)}." if all_ else "I know no projects yet. Say in which folder one is."

    def add(self, step):
        path = native(step.get("path") or "")
        if not path or not os.path.isdir(path):
            raise RuntimeError("there is no such folder on this PC" if path else "I need the whole path of the folder, on one of this PC's own disks")
        if repo := self.git.open(path):
            return f"I know {self.used(repo).name} now."
        inside = self.places.beneath(path, time.monotonic() + 3)
        if not inside:
            raise RuntimeError("that folder is no Git project, and there is none right inside it")
        self.places.keep(folder=path)
        return f"I look in {tidy(os.path.basename(path) or path, 40)} from now on. It has {count(len(inside), 'project')}: {some(inside)}."

    # ---- changing ----------------------------------------------------------------
    def ask(self, what, item=""):
        """All that matters is in the first 200 letters, or it is not asked at all."""
        if len(shown(what)) > 200:
            raise RuntimeError("the names in it are too long to show you all of it in one question. That is safer in your terminal")
        return self.host.approve(what, item)

    def ready(self, repo, merge=False):
        """How it stands, if something can be done with it at all."""
        s = self.state(repo)
        if s.clashes():
            raise RuntimeError(f"there are conflicts in {some(s.clashes())}. Solve them first, or cancel it in your editor")
        if s.doing and not (merge and s.doing == "a merge"):
            raise RuntimeError(f"{s.doing} is not finished in {repo.name}. Finish or cancel it first")
        if not honest(s.branch):
            raise RuntimeError("the branch has characters in its name that cannot be seen. I leave it alone")
        return s

    def still(self, repo, s):
        self.alike(repo)
        if self.state(repo).stamp != s.stamp:
            raise RuntimeError(STALE)

    def alike(self, repo):
        """Would the same hooks and programs run, and the same server be asked, as when he was asked?"""
        if not self.git.alike(repo):
            raise RuntimeError(STALE)

    def on(self, s):
        if not s.branch:
            raise RuntimeError("you are on no branch, only on a single commit. Make a branch first, so that nothing gets lost")
        return s.branch

    def me(self, repo):
        """Commits carry his name, from his own settings. Nobody makes one up."""
        has = lambda *keys: any(self.setting(repo, k) for k in keys)
        if not has("user.name", "author.name") or not has("user.email", "author.email"):
            raise RuntimeError("Git does not know your name and e-mail address yet, and they stand in every commit. Set user.name and user.email once with git config, then say it again")

    def held(self, repo, s, files, staged):
        """What should not go into a commit just like that: {path: why}. By its name, by a key in it that was not there before, or by its size. And how many were not looked through, because it is too much or another program keeps them locked."""
        out, left, blind = {}, MUCH, 0
        for f in files:
            name = re.split(r"[/\\]", f.path.rstrip("/"))[-1]
            if (f.staged if staged else f.here if f.here != "." else f.staged) == "D":
                continue                    # it goes away, and that is good
            if f.path.endswith("/"):
                out[f.path] = "a project of its own"
            elif SHY.fullmatch(name):
                out[f.path] = "looks secret"
            else:
                full = os.path.join(repo.top, f.path)
                try:
                    if staged:
                        size = int(self.git.run(repo, "cat-file", "-s", ":" + f.path).text or 0)
                        data = self.git.run(repo, "cat-file", "blob", ":" + f.path).raw if size <= READ and left > 0 else b""
                    elif not os.path.isfile(full) or os.path.islink(full):
                        continue
                    else:
                        size = os.path.getsize(full)
                        with open(full, "rb") as file:
                            data = file.read(READ) if left > 0 else b""
                except (OSError, ValueError):
                    blind += 1
                    continue
                left -= len(data)
                blind += not data and 0 < size <= BIG
                keys = set(KEYS.findall(plain(data)))
                if keys and s.head and not f.new:
                    keys -= set(KEYS.findall(plain(self.git.run(repo, "cat-file", "blob", "HEAD:" + f.path).raw)))
                if keys:
                    out[f.path] = "has a key in it"
                elif size > BIG:
                    out[f.path] = "is big"
        return out, blind

    def named(self, paths, held):
        """The first two with the reason for each, and how many more there are."""
        return " and ".join([f"{some([p])}, which {held[p]}" for p in paths[:2]] + ([f"{len(paths) - 2} more of that kind"] if len(paths) > 2 else []))

    def commit(self, repo, step, window):
        s, staged = self.ready(repo, merge=True), step.get("staged") is True
        on = self.on(s)
        files = [f for f in s.files if f.staged != "." or not staged]
        if not files:
            raise RuntimeError(f"nothing is staged in {repo.name}, but {count(len(s.files), 'file has', 'files have')} changed" if s.files else f"nothing has changed in {repo.name} since the last commit")
        message = "\n".join(shown(x) for x in str(step.get("message") or "").strip().splitlines()).strip()[:5000]
        if not message:
            raise RuntimeError("what should the message of the commit say?")
        if KEYS.search(message) or re.search(r"://[^/\s:@]*:[^/\s@]+@", message):
            raise RuntimeError("there is a key in that message, or a password in an address, and everybody who gets the project would see it")
        self.me(repo)
        new = [f.path for f in files if f.new]
        if len(new) > NEW:
            top = max({x.split("/")[0] for x in new}, key=lambda d: sum(x.split("/")[0] == d for x in new))
            raise RuntimeError(f"{len(new):,} new files would go in, most of them in {tidy(top, 40)}. That looks like a folder that belongs into .gitignore. If not, stage them yourself and say: commit what is staged")
        held, blind = self.held(repo, s, files, staged)
        also = step.get("include") or []
        wanted = {self.pick(str(x), [f.path for f in files], "changed file") for x in ([also] if isinstance(also, str) else also)}
        left = [p for p in held if p not in wanted]
        risky = [p for p in held if p in wanted]
        goes = [f for f in files if f.path not in left]
        if not goes:
            raise RuntimeError(f"all that would go in is {some(left)}, and that {held[left[0]]}. Name it if it should really go in")
        drop = [f.path for f in files if f.path in left and f.staged != "."]
        if drop and s.doing:
            raise RuntimeError(f"{some(drop)} should not go in, and in the middle of a merge I cannot leave it out. Finish this one in your editor")
        begin = f"Commit {count(len(goes), 'staged file' if staged else 'file')} of {repo.name} to {on}" + (" and finish the merge" if s.doing else "") + ' as "'
        end = '"' + (f". With {self.named(risky, held)}" if risky else "") + (f". Without {self.named(left, held)}" if left else "") + (f". {count(blind, 'file')} not looked through for keys" if blind else "") + code(repo, "commit")
        first, room = tidy(message, 5000), 200 - len(shown(begin)) - len(shown(end))
        cut = first if len(first) <= room else f"{first[:max(0, room - 18)].rstrip()}…\" ({len(first)} letters"
        end = end if cut is first else end.replace('"', ")", 1)
        if cut is not first and room < 40:
            raise RuntimeError("the names in it are too long to show you all of it in one question. That is safer in your terminal")
        names = ", ".join(tidy(f.path, 200) for f in goes) + (f". Left out: {', '.join(tidy(x, 200) for x in left)}" if left else "")
        if not self.ask(begin + cut + end, names if cut is first else f"{first}\n{names}"):
            return "Nothing was committed."
        self.still(repo, s)
        return self.commit_now(repo, s, message, goes, drop, left, staged)

    def commit_now(self, repo, s, message, goes, drop, left, staged):
        was = "" if s.doing else self.look(repo, "write-tree").text        # what is staged now, to put it back if there is no commit
        allowed = {f.path for f in goes}
        try:
            if drop:
                self.look(repo, "reset", "-q", "--pathspec-from-file=-", "--pathspec-file-nul", look=False, feed=feed(drop), wait=CHANGE)
            put = [] if staged else [f.path for f in goes if f.here != "."]
            if put:
                self.look(repo, "add", "-A", "--pathspec-from-file=-", "--pathspec-file-nul", look=False, feed=feed(put), wait=CHANGE)
            into = set(self.look(repo, "diff", "--cached", "--name-only", "--no-renames", "--no-ext-diff", "-z", *(["HEAD"] if s.head else [])).parts())
            if not s.doing and into - allowed:
                raise RuntimeError(STALE)
            r = self.git.run(repo, "commit", "--quiet", "--cleanup=whitespace", "-F", "-", look=False, feed=message.encode(), wait=LONG)
            err = r.err or r.text
        except RuntimeError as e:
            err = e
        now, before, *_ = *self.git.run(repo, "rev-list", "--parents", "-n1", "HEAD", "--", after=True).text.split(), "", ""       # with the one before it
        if now == s.head:
            if was:
                self.git.run(repo, "read-tree", "--reset", was, after=True)
                self.git.run(repo, "update-index", "-q", "--refresh", after=True)
            if isinstance(err, Exception):
                raise RuntimeError("stopped, and nothing was committed" if isinstance(err, Halted) else f"nothing was committed: {err}") from None
            raise RuntimeError(f"nothing was committed: {why(err, next(iter(sorted(repo.hooks & {'pre-commit', 'commit-msg', 'prepare-commit-msg'})), ''))}")
        went = self.git.run(repo, *(["diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", s.head, now] if s.head else ["ls-tree", "-r", "--name-only", "-z", now]), after=True).parts()
        if before != s.head:
            raise RuntimeError("there is a new commit, but it does not stand where I expected it. Look at the last commits")
        other = [x for x in went if x not in allowed]
        return f'Committed {count(len(went), "file")} to {s.branch} in {repo.name}: "{tidy(message)}".' + (f" Left out {some(left)}." if left else "") + (f" The project's hook also put in {some(other)}." if other and not s.doing else "") + (" It is not pushed." if s.upstream or self.remotes(repo) else "")

    def named_branch(self, repo, step, what):
        said = str(step.get("branch") or step.get("name") or "").strip()
        if not said:
            raise RuntimeError(f"which branch {what}?")
        return said

    def new(self, repo, step, window):
        s, name = self.ready(repo), branch(self.named_branch(repo, step, "should I make"))
        if not honest(name) or len(name) > 100 or name.startswith("-") or name.upper() == "HEAD" or self.git.run(repo, "check-ref-format", "refs/heads/" + name).code:
            raise RuntimeError(f"a branch cannot be called {tidy(name, 60)}")
        if there := next((x for x in self.refs(repo) if x.casefold() == name.casefold()), ""):
            raise RuntimeError(f"there is a branch {there} already. I can switch to it")
        files = f". Your {count(len(s.files), 'changed file comes', 'changed files come')} along" if s.files else ""
        if not self.ask(f"Make the branch {sure(name)} in {repo.name} from {s.branch or 'this commit'} and switch to it{files}{code(repo, 'switch')}"):
            return "No branch was made."
        self.still(repo, s)
        return self.moved(repo, s, name, "switch", "--quiet", "--no-overwrite-ignore", "--no-track", "-c", name)

    def switch(self, repo, step, window):
        s, all_ = self.ready(repo), self.refs(repo)
        name = self.pick(self.named_branch(repo, step, "should I switch to"), all_, "branch")
        if name == s.branch:
            return f"You are on {name} already."
        ref, sha, _ = all_[name]
        far = ref.startswith("refs/remotes/")
        short = ref[13:].partition("/")[2] if far else name
        files = f". Your {count(len(s.files), 'changed file comes', 'changed files come')} along" if s.files else ""
        if not self.ask(f"Switch {repo.name} from {s.branch or 'a single commit'} to {sure(short)}" + (f", which is only on {ref[13:].partition('/')[0]} so far" if far else "") + files + code(repo, "switch", True)):
            return f"Still on {s.branch}." if s.branch else "Nothing was switched."
        self.still(repo, s)
        if self.git.run(repo, "rev-parse", "--verify", "--quiet", ref).text != sha:
            raise RuntimeError(STALE)
        return self.moved(repo, s, short, "switch", "--quiet", "--no-overwrite-ignore", *(["--track=direct", "-c", short, ref] if far else ["--no-guess", short]))

    def moved(self, repo, s, name, *args):
        r = self.git.run(repo, *args, look=False, wait=CHANGE)
        if self.git.run(repo, "symbolic-ref", "--quiet", "HEAD").text != "refs/heads/" + name:
            raise RuntimeError(f"still on {s.branch or 'the same commit'}: {why(r.err)}")
        return f"{repo.name} is on {name} now." + (f" But its post-checkout hook had a complaint: {why(r.err, 'post-checkout')}." if r.code else "")

    def stash(self, repo, step, window):
        s, too = self.ready(repo), step.get("new") is True
        mine, new = [f.path for f in s.files if not f.new], [f.path for f in s.files if f.new]
        if not s.head:
            raise RuntimeError("there is no commit yet, so Git cannot stash anything")
        if not mine and not (new and too):
            raise RuntimeError(f"there is nothing to stash in {repo.name}" + (f". Only {count(len(new), 'new file is', 'new files are')} there, and those stay unless you say with the new files" if new else ""))
        message, n = tidy(step.get("message") or "", 60), len(mine) + len(new) * too
        if not self.ask(f"Stash {count(n, 'changed file')} of {repo.name} on {s.branch or 'a single commit'}" + (f' as "{message}"' if message else "") + ". The folder goes back to the last commit until you say pop the stash" + (f". {count(len(new), 'new file stays', 'new files stay')}" if new and not too else "") + code(repo, "stash"), ", ".join(tidy(x, 200) for x in mine + new * too)):
            return "Nothing was stashed."
        self.still(repo, s)
        self.put_away(repo, message, *(["--include-untracked"] if too else []))
        left = [f for f in self.state(repo).files if not f.new or too]
        return f"Stashed {count(n, 'file')} of {repo.name}. Say pop the stash to bring them back." + (f" {some([f.path for f in left])} still differs from the last commit." if left else "")

    def put_away(self, repo, message, *more):
        was = [x[0] for x in self.stash_list(repo)]
        r = self.git.run(repo, "stash", "push", "--quiet", *(["--message=" + message] if message else []), *more, look=False, wait=CHANGE)
        now = [x[0] for x in self.stash_list(repo)]
        if r.code or now[1:] != was or len(now) != len(was) + 1:
            raise RuntimeError(f"it was not stashed: {why(r.err)}" if now == was else "it is in the stash, but Git could not finish. Look at what is in the folder")

    def pop(self, repo, step, window):
        s, all_ = self.ready(repo), self.stash_list(repo)
        if not all_:
            raise RuntimeError(f"the stash of {repo.name} is empty")
        n = 1
        if step.get("file"):
            kept = [what[len(OURS):] for _, what, _ in all_ if what.startswith(OURS)]
            if not kept:
                raise RuntimeError("I have no copy of a file that was taken back here")
            path = self.pick(str(step["file"]), dict.fromkeys(kept), "file that was taken back")
            n = next(i for i, x in enumerate(all_, 1) if x[1] == OURS + path)
        elif step.get("message"):
            what = self.pick(str(step["message"]), dict.fromkeys(tidy(x[1]) for x in all_), "entry in the stash")
            n = next(i for i, x in enumerate(all_, 1) if tidy(x[1]) == what)
        elif step.get("n") is not None:
            n = number(step["n"]) or 0
            if not 1 <= n <= len(all_):
                raise RuntimeError(f"there is no number {tidy(step['n'], 20)} in the stash. It has {count(len(all_), 'entry', 'entries')}")
        sha, what, when = all_[n - 1]
        if what.startswith(OURS):
            return self.back(repo, s, all_, n, what[len(OURS):])
        if not self.ask(f'Put the stash "{tidy(what, 60)}" from {tidy(when, 30)} back into {repo.name} on {s.branch or "a single commit"}' + (f", beside the {count(len(s.files), 'file')} changed now" if s.files else "") + code(repo, "stash")):
            return "It stays in the stash."
        self.still(repo, s)
        if [x[0] for x in self.stash_list(repo)] != [x[0] for x in all_]:
            raise RuntimeError(STALE)
        r = self.git.run(repo, "stash", "pop", "--quiet", f"stash@{{{n - 1}}}", look=False, wait=CHANGE)
        now, gone = self.state(repo), sha not in [x[0] for x in self.stash_list(repo)]
        if now.clashes():
            raise RuntimeError(f"it is back, but with conflicts in {some(now.clashes())}. Solve those. The stash is kept as well")
        if r.code or not gone:
            raise RuntimeError(f"it is still in the stash: {why(r.err)}")
        return f"It is back. {count(len(now.files), 'file differs', 'files differ')} from the last commit now."

    def discard(self, repo, step, window):
        said = str(step.get("file") or "").strip() or open_file(window)
        if not said:
            raise RuntimeError("which file? For all of them say stash my changes, which can be brought back")
        s = self.ready(repo)
        path = self.pick(said, [f.path for f in s.files], "changed file")
        f = next(f for f in s.files if f.path == path)
        if not honest(path):
            raise RuntimeError("that file has characters in its name that cannot be seen. I leave it alone")
        if f.new or f.staged == "A" or not s.head:
            raise RuntimeError(f"{some([path])} is new, so there is no earlier version to go back to. Deleting it is something else")
        name = (path if len(path) <= 60 else "…" + path[-59:]) + sure(path)[len(path):]
        gone = "D" in (f.here, f.staged)
        if gone and os.path.lexists(os.path.join(repo.top, path)):
            raise RuntimeError(f"{some([path])} is taken out of Git, but it still lies in the folder, and your version there would be lost. I leave it alone")
        if gone:
            what = f"Bring back the deleted file {name} in {repo.name}, as it was in the last commit"
        else:
            what = f"Take {name} in {repo.name} back to the last commit.{self.lines(repo, s, path)} A copy goes into the stash; without it this cannot be undone"
        if not self.ask(what + code(repo, "restore" if gone else "stash"), path):
            return f"{some([path])} stays as it is."
        self.still(repo, s)
        if gone:
            r = self.git.run(repo, "restore", "--source=HEAD", "--staged", "--worktree", "--", path, look=False, wait=CHANGE)
            err = why(r.err)
        else:
            self.put_away(repo, OURS + path, "--", path)
            err = "look at it before you go on"
        if any(x.path == path for x in self.state(repo).files):
            raise RuntimeError(f"{some([path])} still differs from the last commit: {err}")
        return f"{some([path])} is back." if gone else f"{some([path])} is as in the last commit. Your version is in the stash: say bring back {some([path])} to get it again."

    def back(self, repo, s, all_, n, path):
        """One file out of a copy that discard has made."""
        sha = all_[n - 1][0]
        if any(f.path == path for f in s.files) or os.path.lexists(os.path.join(repo.top, path)) and path not in self.files(repo):
            raise RuntimeError(f"{some([path])} has new changes, and they would be lost. Commit or discard those first")
        if not honest(path):
            raise RuntimeError("that file has characters in its name that cannot be seen. I leave it alone")
        if not self.ask(f"Bring back your version of {path if len(path) <= 60 else '…' + path[-59:]} in {repo.name}, from {tidy(all_[n - 1][2], 30)}{code(repo, 'restore')}", path):
            return "It stays in the stash."
        self.still(repo, s)
        r = self.git.run(repo, "restore", f"--source={sha}", "--worktree", "--", path, look=False, wait=CHANGE)
        if r.code or self.git.run(repo, "diff", "--quiet", "--no-ext-diff", "--no-textconv", sha, "--", path).code:
            raise RuntimeError(f"it is still in the stash: {why(r.err)}")
        if [x[0] for x in self.stash_list(repo)] == [x[0] for x in all_]:           # else its number is another one now, and it just stays
            self.git.run(repo, "stash", "drop", "--quiet", f"stash@{{{n - 1}}}", look=False)
        return f"Your version of {some([path])} is back."

    def undo(self, repo, step, window):
        s = self.ready(repo)
        on = self.on(s)
        up = self.look(repo, "rev-list", "--parents", "-n1", "HEAD", "--").text.split()[1:] if s.head else []
        if len(up) != 1:
            raise RuntimeError("there is no commit yet" if not s.head else "the last commit is a merge, and I do not take those apart" if up else "that is the very first commit, and I do not take that one away")
        if self.look(repo, "for-each-ref", "--count=1", "--contains=" + s.head, "--format=%(refname)", "refs/remotes").text:
            raise RuntimeError("the last commit is pushed already. Taking it away here would only make a mess for everybody who has it")
        what = tidy(self.look(repo, "log", "-1", "--no-show-signature", "--no-color", "--format=%s", "HEAD", "--").text, 60)
        files = self.look(repo, "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", up[0], s.head).parts()
        if not self.ask(f'Undo the last commit "{what}" on {on} in {repo.name}. What it changed in {count(len(files), "file")} stays, ready to be committed again{code(repo, "undo")}'):
            return "The commit stays."
        self.still(repo, s)
        r = self.git.run(repo, "update-ref", "-m", "reset: undone with TerpPilot", "HEAD", up[0], s.head, look=False)          # only if it is still that commit
        if r.code or self.look(repo, "rev-parse", "HEAD").text != up[0]:
            raise RuntimeError(f"the commit is still there: {why(r.err)}")
        return f'Undone: "{what}". Its {count(len(files), "file is", "files are")} staged, nothing is lost.'

    # ---- with a server --------------------------------------------------------------
    def remotes(self, repo):
        return sorted({m[1] for k in repo.config if (m := re.fullmatch(r"remote\.(\w[\w./-]*)\.(?:push)?url", k))})

    def setting(self, repo, key):
        begin, _, last = key.rpartition(".")
        return repo.config.get(f"{begin}.{last.casefold()}", "").strip()

    def remote(self, repo, on, push=False):
        """(its name, how he knows it)."""
        all_ = self.remotes(repo)
        if not all_:
            raise RuntimeError(f"{repo.name} has no server set up")
        wish = [self.setting(repo, f"branch.{on}.pushRemote"), self.setting(repo, "remote.pushDefault")] * push + [self.setting(repo, f"branch.{on}.remote")]
        wish = next(filter(None, wish), "") or ("origin" if "origin" in all_ else all_[0] if len(all_) == 1 else "")
        if wish not in all_:
            raise RuntimeError(f"{on} follows something that I cannot reach. Do this one in your terminal" if wish else f"there are several servers, {either(all_)}, and {on} follows none of them. Push it once in your terminal")
        urls = self.look(repo, "remote", "get-url", "--all", *(["--push"] if push else []), "--", wish).text.splitlines()
        if not urls or any(re.match(r"[\w+.-]+::", u) for u in urls):
            raise RuntimeError("its server is reached through a program of its own. Do this one in your terminal")
        there = " and ".join(dict.fromkeys(map(place, urls)))
        return wish, there + (" (careful: reached in a way that this project sets)" if repo.detour and " on " in there else "")

    def fetch(self, repo, step, window):
        s = self.state(repo)
        name, where = self.remote(repo, s.branch or "HEAD")
        if not self.ask(f"Ask {where} what is new for {repo.name}. Your files stay as they are{code(repo, 'fetch')}"):
            return "I did not ask the server."
        self.alike(repo)                    # its address stands in the settings, so that is the same as well
        self.get(repo, name, f"+refs/heads/*:refs/remotes/{name}/*")
        return "Asked. " + self.branch(repo, step, window).replace(" Say fetch to ask the server now.", "")

    def get(self, repo, name, spec):
        r = self.git.run(repo, "fetch", "--quiet", "--no-recurse-submodules", "--no-prune", "--", name, spec, look=False, wait=LONG)
        if r.code:
            raise RuntimeError(f"nothing was fetched: {why(r.err)}")

    def pull(self, repo, step, window):
        s = self.ready(repo)
        on = self.on(s)
        there, ref = self.setting(repo, f"branch.{on}.merge"), self.look(repo, "for-each-ref", "--format=%(upstream)", f"refs/heads/{on}").text.split("\n")[0]
        if not there.startswith("refs/heads/") or not ref.startswith("refs/remotes/") or not honest(there):
            raise RuntimeError(f"{on} follows no branch on a server, so there is nothing to pull")
        name, where = self.remote(repo, on)
        far = "" if there[11:] == on else f" from its branch {there[11:]}"
        if not self.ask(f"Pull what is new on {where}{far} into {on} of {repo.name}, only if nothing has to be merged{code(repo, 'merge', True)}"):
            return "Nothing was pulled."
        self.still(repo, s)
        self.get(repo, name, f"+{there}:{ref}")
        now = self.state(repo)
        if now.stamp != s.stamp:
            raise RuntimeError("your files changed while I asked the server, so I left them alone. What is new is fetched")
        sha = self.look(repo, "rev-parse", "--verify", ref).text
        n, mine = (int(self.look(repo, "rev-list", "--count", span, "--").text) for span in (f"{s.head}..{sha}" if s.head else sha, f"{sha}..{s.head}" if s.head else f"{sha}..{sha}"))
        if not n:
            return f"{on} is up to date." + (f" You have {count(mine, 'commit')} to push." if mine else "")
        if mine:
            raise RuntimeError(f"nothing was pulled: both sides have new commits, {n:,} on the server and {mine:,} here, so it takes a merge. Say merge {tidy(ref[13:])}")
        r = self.git.run(repo, "merge", "--quiet", "--ff-only", "--no-overwrite-ignore", "--no-autostash", sha, look=False, wait=CHANGE)
        if self.look(repo, "rev-parse", "HEAD").text != sha:
            raise RuntimeError(f"the new commits are fetched, but your files are as they were: {why(r.err)}")
        files = self.look(repo, "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", s.head, sha).parts() if s.head else self.files(repo)
        return f"Pulled {count(n, 'commit')} into {on}: {count(len(files), 'file')} changed. {some(files)}."

    def push(self, repo, step, window):
        if step.get("force"):
            raise RuntimeError(NEVER["force"])
        s = self.state(repo)
        on = self.on(s)
        if not s.head:
            raise RuntimeError("there is no commit yet, so there is nothing to push")
        if not honest(on):
            raise RuntimeError("the branch has characters in its name that cannot be seen. I leave it alone")
        name, where = self.remote(repo, on, push=True)
        old = self.git.run(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/{name}/{on}").text
        spans = [["HEAD", "--not", f"--remotes={name}"]] if not old else [[f"{old}..HEAD"], [f"HEAD..{old}"]]
        n, *behind = (int(self.look(repo, "rev-list", "--count", *x, "--").text) for x in spans)
        if behind and behind[0]:
            raise RuntimeError(f"there {'is' if behind[0] == 1 else 'are'} {count(behind[0], 'commit')} on the server that you do not have. Pull first")
        if old and not n:
            return f"Everything on {on} is pushed already."
        subjects = [tidy(x) for x in self.look(repo, "log", f"-n{min(n, 50)}", "--no-show-signature", "--no-color", "--format=%s", *spans[0], "--").text.splitlines()] if n else []
        what = f"Push {count(n, 'commit') if n else 'the branch, without new commits,'} of {repo.name} to {sure(on)} at {where}" + ("" if old else ", as a new branch there") + (f". Careful: {on} is a branch that others build on" if SHARED.fullmatch(on) else "") + (". That folder's own hooks run too, if it has any" if "the folder " in where else "") + code(repo, "push")
        if not self.ask(what, "; ".join(subjects)):
            return "Nothing was pushed."
        self.alike(repo)
        now = self.state(repo)
        if (now.head, now.branch) != (s.head, s.branch):
            raise RuntimeError(STALE)
        try:
            r = self.git.run(repo, "push", "--porcelain", "--no-follow-tags", "--recurse-submodules=no", "--", name, f"{s.head}:refs/heads/{on}", look=False, wait=LONG)
        except (Late, Halted) as e:
            raise RuntimeError(f"{'stopped' if isinstance(e, Halted) else e}. Part of it may have arrived, so say fetch before you push again") from None
        if r.code or not re.search(rf"^[ *=]\t\S+:{re.escape('refs/heads/' + on)}\t", r.raw.decode("utf-8", "replace"), re.M):
            raise RuntimeError(f"it was not pushed: {why(r.err + r.text, 'pre-push' if 'pre-push' in repo.hooks else '')}")
        if not s.upstream:
            self.git.run(repo, "branch", "--quiet", f"--set-upstream-to={name}/{on}", on, look=False)        # so that pull and "am I behind" know it from now on
        return f"Pushed {count(n, 'commit')} to {on} at {where}."

    def merge(self, repo, step, window):
        s, all_ = self.ready(repo), self.refs(repo)
        on, said, far = self.on(s), self.named_branch(repo, step, "should I merge into this one"), self.far(repo)
        here = {k: v[0] for k, v in all_.items() if k != on}
        there = said.split()[0].split("/")[0].casefold() in {x.casefold() for x in self.remotes(repo)}         # "origin main" is the one on the server
        real = far if there or not match(said, here) else here
        name = self.pick(said, real, "branch")
        if mine := [f.path for f in s.files if not f.new]:
            raise RuntimeError(f"{some(mine)} {'has' if len(mine) == 1 else 'have'} changes that are not committed. Commit or stash them first, so that the merge can be taken back")
        self.me(repo)
        ref = real[name]
        sha = self.look(repo, "rev-parse", "--verify", ref).text
        n = int(self.look(repo, "rev-list", "--count", f"HEAD..{sha}", "--").text)
        if not n:
            return f"Everything of {name} is in {on} already."
        new = self.look(repo, "diff", "--name-only", "--diff-filter=A", "--no-renames", "--no-ext-diff", "-z", "HEAD", sha).parts()
        known = {x.casefold() for x in self.files(repo)} if new else ()
        if lost := [x for x in new if x.casefold() not in known and os.path.lexists(os.path.join(repo.top, x))]:          # Git asks nobody before it writes over a file that is ignored here
            raise RuntimeError(f"your own version of {some(lost)} would be overwritten. Move it away first")
        if not self.ask(f"Merge {count(n, 'commit')} of {sure(name)} into {on} in {repo.name}. If there are conflicts I take it back{code(repo, 'merge', True)}"):
            return "Nothing was merged."
        self.still(repo, s)
        if self.look(repo, "rev-parse", "--verify", ref).text != sha:
            raise RuntimeError(STALE)
        err, clash = "", []
        try:
            r = self.git.run(repo, "merge", "--quiet", "--no-edit", "--commit", "--no-squash", "--no-overwrite-ignore", "--no-autostash", "-m", f"Merge branch '{name}'" + ("" if SHARED.fullmatch(on) else f" into {on}"), sha, look=False, wait=LONG)
            err = r.err or r.text
        except (Late, Halted) as e:
            err = e
        end = self.end(repo)
        if end.doing or end.clashes():
            clash = end.clashes()
            self.git.run(repo, "merge", "--abort", look=False, wait=CHANGE, after=True)
            end = self.end(repo)
        if end.head == s.head:
            if end.stamp != s.stamp:
                raise RuntimeError("the merge did not work, and taking it back did not work either. Look at it in your editor before you go on")
            if isinstance(err, Halted):
                raise RuntimeError("stopped, and nothing was merged")
            raise RuntimeError("nothing was merged, all is as before: " + (f"there are conflicts in {count(len(clash), 'file')}, {some(clash)}" if clash else str(err) if isinstance(err, Exception) else why(err, next(iter(sorted(repo.hooks & {'pre-merge-commit', 'commit-msg'})), ""))))
        if end.doing or self.git.run(repo, "merge-base", "--is-ancestor", sha, "HEAD", after=True).code:
            raise RuntimeError("something else happened than a merge. Look at the last commits")
        return f"Merged {name} into {on}, {count(n, 'commit')}." + (" It is not pushed." if s.upstream else "")

    def end(self, repo):
        """How it stands afterwards, also when he said stop in the middle."""
        was, self.git.halted = self.git.halted, False
        try:
            return self.state(repo)
        finally:
            self.git.halted = was

    def far(self, repo):
        """{origin/main: ...}: the branches as the servers have them, under their full names."""
        rows = self.look(repo, "for-each-ref", "--format=%(refname)", "refs/remotes").raw.decode("utf-8", "surrogateescape").splitlines()
        return {x[13:]: x for x in rows if honest(x) and not x.endswith("/HEAD") and x[13:14] != "-"}

    def never(self, what):
        what = str(what or "").casefold()
        raise RuntimeError(next((says for key, says in NEVER.items() if key and key in what), NEVER[""]))

    # ---- what TerpPilot calls ---------------------------------------------------------
    def serve(self, step, window):
        act = " ".join(str(step.get("act") or "status").casefold().split())
        act = ALSO.get(act, act)
        self.git.halted, self.lost = False, ""
        if act == "never" or any(k in act for k in NEVER if k):
            return self.never(step.get("what") or act)
        if act in ("projects", "add"):
            return getattr(self, act)(step)
        if act not in LOOKS | {"commit", "new", "switch", "stash", "pop", "undo", "discard", "fetch", "pull", "push", "merge"}:
            raise RuntimeError(f"I cannot do {tidy(act, 30)} with Git")
        repo = self.repo(step, window, act in LOOKS)
        return getattr(self, act)(repo, step, window)

    def quick(self, text, window):
        if re.match(r"(?:run |type )?(?:git|get) (?:status|push|pull|fetch|stash|log|diff|branch)\b", text) and getattr(window, "term", None):
            return None                         # with a terminal in front this is a line for it: the add-on shell writes it there, or the planner does
        if len(text) > 90 or re.search(r"\b(?:and|then|but)\b", text):
            return None
        sure, git = dev(window), re.match(r"git |get (?=status$|log$|pull$|push$|fetch$|stash\b|branch$|branches$)", text)
        if git and (sure or text.startswith("git ")) and (got := PLAIN.get(text[4:])):
            return dict(do="git", **got)
        for rule, need, act in SAID:
            if (sure or not need) and (m := rule.fullmatch(text)):
                more = {k: v for k, v in m.groupdict().items() if v}
                if "n" in more:
                    more["n"] = number(more["n"])
                    if not more["n"]:
                        return None
                if re.match(r"(?:a|an|another|new|other|the|this|that|my|different|previous|last|next|nearest|his|her|their|our|your|where|office|\S+'s)\b", more.get("branch", "")):
                    return None
                return dict(do="git", act=act, **more, **(dict(more=True) if act not in LOOKS else {}))
        return None

    def told(self, step):
        act = ALSO.get(str(step.get("act")), str(step.get("act")))
        return dict(status="Looked at what changed", branch="Looked at the branch", branches="Looked at the branches", log="Looked at the last commits", who="Looked who changed it", stashes="Looked into the stash", conflicts="Looked for conflicts", projects="Looked up your projects", add="Learned where the project is",
                    commit="Git: commit", new="Git: new branch", switch="Git: switch branch", stash="Git: stash", pop="Git: back from the stash", undo="Git: undo the last commit", discard="Git: discard changes", fetch="Git: fetch", pull="Git: pull", push="Git: push", merge="Git: merge").get(act, "Git")

    def stop(self):
        self.git.halt()

    def close(self):
        self.git.halt()


N = rf"(?P<n>\d+|{'|'.join([*list(ONES)[1:], *TENS])})"
SHOW = r"(?:show(?: me)?|read(?: me)?|tell me|give me|list|what (?:is|are|was|were)|what's)"
PLAIN = {k: dict(act=v) | (dict(more=True) if v not in LOOKS else {}) for k, v in {"status": "status", "log": "log", "history": "log", "branch": "branch", "branches": "branches", "stash list": "stashes", "stash": "stash", "stash pop": "pop", "pull": "pull", "push": "push", "fetch": "fetch"}.items()}
SAID = [(re.compile(rule), need, act) for rule, need, act in (          # need: only while an editor or a terminal is in front. Elsewhere these words can mean anything
    (r"(?:what|which) (?:git )?branch (?:am i|are we|is this)(?: on| in)?|(?:what is|what's) (?:my|the|our) current (?:git )?branch", False, "branch"),
    (r"(?:am i|are we) (?:behind|ahead of|up to date with|level with) (?:origin|the remote|github|the server|upstream)", False, "branch"),
    (r"(?:am i|are we) (?:behind|ahead|up to date)", True, "branch"),
    (rf"(?:{SHOW} )?(?:my |the )?(?:last|latest) {N} commits", False, "log"), (rf"{SHOW} (?:my |the )?(?:recent|latest|last) commits", False, "log"),
    (r"(?:do i have|are there|is there) (?:any(?:thing)? )?uncommitted(?: changes| files| work)?|(?:show me|what are) (?:my|the) uncommitted changes|what (?:have i|did i) not commit(?:ted)?(?: yet)?", False, "status"),
    (r"what (?:did i change|have i changed|files did i change|files have i changed|has changed|changed)(?: here| so far| in this project| since the last commit)?|(?:show me|what are) my changes", True, "status"),
    (r"what (?:did i change|have i changed|has changed|changed) since the last commit", False, "status"),
    (r"who (?:last )?(?:changed|edited|touched|modified|worked on) this file(?: last)?", True, "who"),
    (rf"{SHOW} (?:in )?(?:the |my )?git stash(?:es)?", False, "stashes"), (rf"{SHOW} (?:in )?(?:the |my )?stash(?:es)?|is there anything in (?:the|my) stash", True, "stashes"),
    (r"(?:are there |do i have |is there )?any merge conflicts?", False, "conflicts"), (r"(?:are there |do i have |is there )?any conflicts?", True, "conflicts"),
    (rf"{SHOW} (?:my |the )?git branches", False, "branches"), (rf"{SHOW} (?:my |the |all )*branches|what branches (?:are there|do i have)", True, "branches"),
    (r"push (?:my|the|these|our) commits?(?: to (?:origin|github|the server))?", False, "push"), (r"pull (?:the )?(?:latest|newest)(?: changes| commits| code)? from (?:origin|github|the server)", False, "pull"), (r"pull(?: the)? (?:latest|newest)(?: changes| commits| code)?", True, "pull"),
    (r"stash (?:my|the|these|all my|all) changes", False, "stash"), (r"stash (?:this|it|everything)", True, "stash"),
    (r"pop (?:the|my) stash|(?:bring|get|put) back (?:the|my) stash(?:ed changes)?|(?:bring|get|put) (?:the|my) stash(?:ed changes)? back", False, "pop"),
    (r"undo (?:my|the) last commit", False, "undo"),
    (r"(?:switch (?:the )?branch(?:es)? to|change (?:the )?branch to|(?:(?:switch|change|go)(?: over| back)? to|check ?out) (?:the )?(?:git )?branch) (?P<branch>[^ ].*)", True, "switch"), (r"(?:(?:switch|change)(?: over| back)? to|check ?out) (?:the )?(?P<branch>[^ ].*?) branch", True, "switch"),
    (r"(?:switch|go|check ?out)(?: over| back)?(?: to)? (?P<branch>main|master|develop)", True, "switch"))]
