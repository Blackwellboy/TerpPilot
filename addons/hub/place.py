"""Which repository, pull request and branch the user has in front of them. It only reads: no program is started in a folder, because a repository's own settings can start others."""
import calendar
import os
import re
import time
from pathlib import Path

OWNER, NAME = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", r"[A-Za-z0-9._-]{1,100}"
BROWSER = re.compile(r"(?i)chrome|edge|firefox|brave|opera|vivaldi|\barc\b|zen")
EDITOR = re.compile(r" - (?:Visual Studio Code(?: - Insiders)?|VSCodium|Cursor|Windsurf)$")
KEEPS = ("Code", "Code - Insiders", "VSCodium", "Cursor", "Windsurf")         # where each of them writes down which folders it had open
SITE = set("about apps codespaces collections contact customer-stories enterprise explore features issues login logout marketplace new notifications organizations orgs pricing pulls search security sessions settings signup site sponsors stars topics trending users".split())
FOLDER = r"[A-Za-z]:[\\/][^<>:\"|?*\x00-\x1f]*|~?/[^<>:\"|?*\x00-\x1f]*|~"


def named(text):
    """"owner/name" when it is one and nothing else, or ""."""
    m = re.fullmatch(rf"({OWNER})/({NAME}?)(?:\.git)?", str(text or "").strip())
    return f"{m[1]}/{m[2]}" if m and m[2].strip(".") and m[1].casefold() not in SITE else ""


def branch(text):
    """A branch by its name. What could pass for an option, a path out of a folder or two lines is none."""
    text = str(text or "")
    return text if re.fullmatch(r"\w[\w./+#@=,-]{0,199}", text) and not re.search(r"\.\.|//|@\{|[./]$|\.lock$", text) else ""


def address(url):
    """(repository, "pr" or "issue" or "", number) of an address on github.com."""
    m = re.match(rf"https://github\.com/({OWNER}/{NAME})(?:/(pull|issues)/(\d{{1,9}})(?![\w-]))?(?=[/?#]|$)", str(url or ""))
    repo = named(m[1]) if m else ""
    return (repo, dict(pull="pr", issues="issue").get(m[2], ""), int(m[3] or 0)) if repo else ("", "", 0)


def remote(url):
    """The repository of a git address, whichever way it is written. A name or token in front of the @ is dropped."""
    m = re.fullmatch(rf"(?:(?:https?|ssh|git)://(?:[^/@\s]*@)?(?:www\.|ssh\.)?github\.com(?::\d+)?/|(?:[\w-]+@)?github\.com:/?)({OWNER}/{NAME}?)(?:\.git)?/?", str(url or "").strip(), re.I)
    return named(m[1]) if m else ""


def small(path, most=300_000):
    try:
        with open(path, "rb") as f:
            return f.read(most).decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""


def near(path):
    """Only on this PC's own drives: looking at a network address would send the user's sign-in there."""
    text = str(path)
    return bool(text) and not text.startswith(("\\\\", "//", "\\/", "/\\"))


def project(folder):
    """What the folder's own files say: dict(repo, branch, sha, folder), or {}."""
    if not near(folder):
        return {}
    try:
        folder = Path(folder)
        top = next((p for p in [folder, *folder.parents][:25] if (p / ".git").exists()), None)
    except (OSError, ValueError):
        return {}
    if not top:
        return {}
    git = common = top / ".git"
    if git.is_file():                           # a second working copy keeps its things elsewhere
        to = small(git, 5000).strip().removeprefix("gitdir:").strip().split("\n")[0]
        if not to or not near(to):
            return {}
        git = common = top / to
        if (more := small(git / "commondir", 5000).strip()) and near(more):
            common = git / more
    remotes, at = {}, None
    for line in small(common / "config").splitlines():
        line = line.strip()
        if line.startswith("["):
            at = m[1] if (m := re.fullmatch(r'\[remote "([^"]+)"\].*', line)) else None
        elif at and (m := re.match(r"url\s*=\s*(\S+)", line)) and (repo := remote(m[1])):
            remotes.setdefault(at, repo)
    repo = remotes.get("origin") or (list(remotes.values()) + [""])[0]
    head = re.fullmatch(r"ref: refs/heads/(.+)", small(git / "HEAD", 2000).strip())
    on = branch(head[1]) if head else ""
    sha = ""
    if on:
        sha = small(common / "refs" / "heads" / on, 100).strip()
        sha = sha or next((x.split(" ")[0] for x in small(common / "packed-refs", 5_000_000).splitlines() if x.endswith(" refs/heads/" + on)), "")
    return dict(repo=repo, branch=on, sha=sha if re.fullmatch(r"[0-9a-f]{40,64}", sha) else "", folder=str(top))


def folder(text):
    """A folder as a prompt or a title writes it."""
    text = text.strip().rstrip("$#").strip()
    if os.name == "nt" and (m := re.match(r"/([a-zA-Z])(?=/|$)", text)):       # Git Bash
        text = f"{m[1]}:\\{text[3:]}"
    return os.path.expanduser(text) if re.match(r"~(?:[\\/]|$)", text) else text


def terminal(window):
    """The folder a terminal is in, by its prompt or else its title."""
    term, title = getattr(window, "term", None), str(getattr(window, "title", "") or "")
    now = str(getattr(term, "before", "") or "")
    above = [str(x) for x in getattr(term, "lines", None) or []][:getattr(term, "at", 0)][-1:] if term and re.match(r"\s*(?:[$❯λ%>](?: |$)|$)", now) else []
    above = [x for x in above if not re.search(r"[>$#]\s*\S", x)]        # a row with a command may be of a shell he has left behind: after "wsl" it still names the folder of Windows
    for text in (now, *above):
        if m := re.match(rf"\s*(?:\([^()]*\) ?)*(?:PS )?({FOLDER})>", text) or re.match(r"\s*(?:\([^()]*\) ?)*\S+@\S+ (?:MINGW\w*|MSYS|UCRT\w*|CLANG\w*) ([~/][^<>:\"|?*\x00-\x1f]*?)(?: \([^()]*\))?$", text):
            return folder(m[1])
    m = re.match(rf"(?:MINGW\w*:|MSYS:)?({FOLDER})$", title)
    return folder(m[1]) if m and term else ""


def decoded(uri):
    """The folder in "file:///c%3A/code/thing"."""
    m = re.match(r"file://(/[^/].*)", str(uri or ""))
    if not m:
        return ""
    raw = re.sub(rb"%([0-9a-fA-F]{2})", lambda x: bytes([int(x[1], 16)]), m[1].encode("utf-8")).decode("utf-8", "replace")
    return raw[1:] if re.match(r"/[A-Za-z]:", raw) else raw


def opened(names, base=None):
    """The folder of one of these names that VS Code or a relative had open last."""
    base, found = Path(base or os.environ.get("APPDATA") or Path.home() / ".config"), []
    for app in KEEPS:
        try:
            for x in os.scandir(base / app / "User" / "workspaceStorage"):
                found.append((x.stat().st_mtime, x.path))
        except OSError:
            continue
    want, best = {n.casefold(): i for i, n in enumerate(names)}, None
    for _, path in sorted(found, reverse=True)[:400]:
        m = re.search(r'"folder"\s*:\s*"([^"\\]+)"', small(os.path.join(path, "workspace.json"), 5000))
        there = decoded(m[1]) if m else ""
        rank = want.get(re.split(r"[\\/]", there.rstrip("\\/"))[-1].casefold()) if there else None
        if rank is not None and (best is None or rank < best[0]):
            best = rank, there
    return best[1] if best else ""


def look(window, base=None):
    """dict(repo, kind, n, branch, sha, folder) of the window in front, as far as it says so."""
    out = dict(repo="", kind="", n=0, branch="", sha="", folder="")
    if window is None:
        return out
    title, url = str(window.title or ""), str(getattr(window, "url", "") or "")
    if url:
        repo, kind, n = address(url)
        return out | dict(repo=repo, kind=kind, n=n)
    if BROWSER.search(str(getattr(window, "app", "") or "")):         # its address was not read. GitHub writes this at the end, behind what somebody called it
        m = re.search(rf"· (Pull Request|Issue) #(\d{{1,9}}) · ({OWNER}/{NAME})(?: [-\u2013\u2014] [\w \u200b]+)?$", title)
        return out | dict(repo=named(m[3]), kind="pr" if m[1] == "Pull Request" else "issue", n=int(m[2])) if m and named(m[3]) else out
    there = terminal(window)
    if not there and EDITOR.search(title):
        there = opened([x.strip() for x in reversed(EDITOR.sub("", title).split(" - "))], base)
    return out | project(there) if there else out


def ago(stamp, now=None):
    """"2026-01-02T03:04:05Z" as "3 hours ago"."""
    try:
        s = max(0, (now or time.time()) - calendar.timegm(time.strptime(str(stamp)[:19], "%Y-%m-%dT%H:%M:%S")))
    except ValueError:
        return ""
    for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= size:
            return f"{int(s // size)} {word}{'s' * (s >= 2 * size)} ago"
    return "just now"
