"""What an agent really did, for the one that takes over and for the one that checks it.

It is read from the agent's folder, from git and from test runs, never from what the agent says about itself. Nothing is changed there.
"""
import hashlib
import json
import os
import re
import subprocess
import time
from collections import Counter
from itertools import islice
from pathlib import Path

import pc

NOWINDOW, EMPTY = 0x08000000, "4b825dc642cb6eb9a060e54bf8d69288fbee4904"        # git's name for a folder with nothing in it
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache"}
FILE = re.compile(r"(?<![\w/\\.:-])(?:[\w.-]+[\\/])*[\w-][\w.-]*\.(?:py|pyw|js|jsx|ts|tsx|mjs|cjs|html|css|scss|json|toml|ya?ml|md|txt|csv|sql|rs|go|java|kt|cs|c|h|cpp|hpp|lua|luau|rb|php|sh|ps1|bat|ini|cfg|xml|svg)\b(?![\\/])")


def git(folder, *what):
    """What git says, or None where there is no git. It never waits for its lock: the agent may be at work in there.
    The folder's own settings can name programs for git to start, and an agent can write them: none of those runs."""
    env = dict({k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none")

    def run(*a):
        try:
            r = subprocess.run(["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}", "-c", "log.showSignature=false", *a], cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=20, creationflags=NOWINDOW)
        except subprocess.TimeoutExpired:
            raise pc.Trouble(f"git took too long in {folder}")
        except OSError:
            return None
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    if what[0] != "diff":
        return run(*what)
    # A diff also starts the filters of the folder, and those of a repository inside it. There is no switch for all of them, so each is emptied by its name.
    off = []
    for key in {k for k in (run("config", "--list", "--name-only", "-z") or "").split("\0") if k.startswith("filter.")}:
        if "=" in key or "\ufffd" in key:           # it could not be named on the command line
            raise pc.Trouble(f"the git settings in {folder} are not safe to use")
        if key.endswith((".clean", ".smudge", ".process", ".required")):
            off += ["-c", f"{key}={'false' if key.endswith('.required') else ''}"]
    return run(*off, "diff", "--ignore-submodules=dirty", "--submodule=short", *what[1:])       # else git starts a second diff inside a submodule, without any of this


def compared(folder, *what):
    """A diff that must work: when git cannot compare, that is not the same as no change."""
    out = git(folder, "diff", *what)
    if out is None:
        raise pc.Trouble(f"git could not compare the files in {Path(folder).name}, so I do not know what changed there")
    return out


def large(folder):
    """The files that git keeps elsewhere (LFS). What it compares for them is a note of three lines, not the file."""
    return set((git(folder, "ls-files", "-z", "--", ":(attr:filter=lfs)") or "").split("\0"))


def home(name, extra, named=""):
    """The folder a chat works in: the one he says, or the one its app has written down for it."""
    import workers
    if not named and not re.match(r"[A-Za-z]:[\\/]", str(extra or "")):
        raise pc.Trouble(f"I do not know in which folder {name} works. Tell me the folder")
    path = workers.place(named or extra)
    try:
        return workers.place(git(path, "rev-parse", "--show-toplevel").strip())
    except (AttributeError, pc.Trouble):            # no git, or all of his own folder is one
        return path


def changes(folder, since):
    """What is different there since then: dict(files={name: how}, before=how many files were changed already, git, base, branch, commits)."""
    folder = Path(folder)
    if git(folder, "rev-parse", "--git-dir") is None:
        return dict(files=touched(folder, since), before=0, git=False, base="", branch="", commits=[])
    names = lambda *a: [x for x in (git(folder, *a) or "").split("\0") if x and not SKIP & set(x.split("/")[:-1])]
    head = (git(folder, "rev-parse", "--verify", "-q", "HEAD") or "").strip()
    base = head and (git(folder, "rev-list", "-1", f"--before={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(since))}", "HEAD") or "").strip() or EMPTY
    diff = "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--relative", "-z"
    kept = set(names(*diff, "--name-only", base, head)) if head and base != head else set()
    new, files, before = set(names(*diff, "--name-only", "--diff-filter=A", base)), {}, 0
    rows = [x.split("\t", 2) for x in compared(folder, *diff[1:], "--numstat", base).split("\0") if x and not SKIP & set(x.split("/")[:-1])] + [["", "", n] for n in names("ls-files", "--others", "--exclude-standard", "-z")]
    if len(rows) > 50_000:
        raise pc.Trouble(f"{folder} has too many changed files to look through")
    held, older = large(folder) if rows else set(), []
    for plus, minus, n in rows:
        path = folder / n
        at = stamp(path) or next((s for p in path.parents if (s := stamp(p))), 0)        # one that is gone: its folder knows when
        if n not in kept and at < since - 2:
            before += 1                             # his, or another agent's, from before this one began
            older += [n] * (not plus or n in new)
        else:
            files[n] = "deleted" if not os.path.lexists(path) else f"new{lines(path)}" if not plus or n in new else f"+{plus} -{minus}" if plus != "-" and n not in held else "changed"
    for n in moved(folder, base, [n for n in files if files[n] == "deleted"], older):
        files[n], before = f"new{lines(folder / n)}", before - 1
    subjects = (git(folder, "log", "-20", "--format=%s", head if base == EMPTY else f"{base}..HEAD") or "").splitlines() if head and base != head else []
    return dict(files=files, before=before, git=True, base=base, branch=(git(folder, "branch", "--show-current") or "").strip(), commits=subjects)


def moved(folder, base, gone, older):
    """A file that is moved keeps its old date. So those of older are found that have what a deleted one had."""
    if not gone or not older:
        return []
    ids = {n: row.split()[2] for x in (git(folder, "ls-tree", "-r", "-z", base) or "").split("\0") if x for row, _, n in [x.partition("\t")]}
    left, ends, out = Counter(ids[n] for n in gone if n in ids), {Path(n).suffix.lower() for n in gone}, []
    for n in islice((n for n in older if Path(n).suffix.lower() in ends), 2000):
        try:
            data = (folder / n).read_bytes() if (folder / n).stat().st_size < 10_000_000 else None
        except OSError:
            continue
        for text in () if data is None else (data, data.replace(b"\r\n", b"\n")):          # git may keep other line endings than Windows
            at = b"blob %d\0" % len(text) + text
            key = next((k for k in (hashlib.sha1(at).hexdigest(), hashlib.sha256(at).hexdigest()) if left[k] > 0), None)
            if key:
                left[key] -= 1
                out.append(n)
                break
    return out


TEST = re.compile(r"(?i)(?:^|/)(?:tests?|specs?|__tests__)/|(?:^|/)(?:test[_-][^/]*|conftest\.py|[^/]*[._-](?:test|tests|spec)\.\w+)$|(?-i:[a-z0-9]Tests?\.\w+$)")


def sums(folder, did):
    """The same changes in numbers: lines added and removed, how many files have no lines to count, how many are not committed, and whether tests are among them."""
    folder, files, plus, minus, blind, seen = Path(folder), did["files"], 0, 0, 0, set()
    diff = "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--relative", "-z"
    held = large(folder) if files else set()
    for row in compared(folder, *diff[1:], "--numstat", did["base"]).split("\0"):
        a, _, rest = row.partition("\t")
        b, _, n = rest.partition("\t")
        if n in files:
            seen.add(n)
            plus, minus, blind = (plus, minus, blind + 1) if a == "-" or n in held else (plus + int(a), minus + int(b), blind)
    for n in files.keys() - seen:               # git does not know these yet
        found = re.search(r"\d+", files[n])
        plus, blind = plus + int(found[0] if found else 0), blind + (not found)
    head = (git(folder, "rev-parse", "--verify", "-q", "HEAD") or "").strip() or EMPTY
    known = set((git(folder, "ls-files", "-z") or "").split("\0"))
    loose = {n for n in (git(folder, *diff, "--name-only", head) or "").split("\0") if n in files} | {n for n in files if n not in known and os.path.lexists(folder / n)}
    return dict(plus=plus, minus=minus, blind=blind, loose=len(loose), tests=any(map(TEST.search, files)))


def told(folder, did, name, since, still=False, others=()):
    """Two sentences for "what did the login one change". others: agents that worked in that folder as well."""
    import workers
    folder, files, n = Path(folder), did["files"], len(did["files"])
    many = lambda k, what: f"{k} {what}{'s' * (k != 1)}"
    lead = f"{name} is still at work: " if still else f"{name}: "
    who = f"{' and '.join(others[:2])} worked in that folder too, so some of it may not be from this one" if others else "somebody else may have changed some of it too"
    if not did["git"]:
        why = f"git cannot read {folder.name}" if any((p / ".git").exists() for p in (folder, *folder.parents)) else f"{folder.name} is not a git repository"
        return f"{lead}{why}, so I only see that {many(n, 'file') if n else 'no file'} {'was' if n < 2 else 'were'} written there since {since}. " + (f"I cannot tell which lines, and {who}." if n else "A deleted file would not show.")
    x = sums(folder, did)
    inner = " I did not look inside its submodules." if (folder / ".gitmodules").exists() else ""
    if not n:
        return f"{lead}git sees no change in {folder.name} since {since}." + (f" {many(did['before'], 'file')} there had changes from before that." if did["before"] else "") + inner
    # A file can have any name, also one that reads like an order, so only plain ones are said.
    size = lambda f: sum(map(int, re.findall(r"\d+", files[f])))
    plain = (Path(f).name for f in sorted(files, key=lambda f: (-size(f), f)) if re.fullmatch(r"[\w.-]{1,40}", Path(f).name) and not workers.private(folder / f))
    top = list(dict.fromkeys(islice(plain, 2)))             # two can have the same name, in two folders
    named = "" if not top else f", {'mostly' if n > len(top) else 'namely'} {' and '.join(top)}"
    lines_ = f"{many(x['plus'], 'line')} added and {x['minus']} removed" + (f", not counting {many(x['blind'], 'file')} without lines" if x["blind"] else "")
    c = len(did["commits"])
    commits = "20 commits or more" if c > 19 else many(c, "commit")
    kept = "nothing is committed" if x["loose"] == n else f"all of it is committed, in {commits}" if not x["loose"] else f"{x['loose']} of the {n} files {'is' if x['loose'] == 1 else 'are'} not committed yet"
    if x["loose"] == n and c:
        kept = f"there {'is' if c == 1 else 'are'} {commits}, but every one of these files has changes that are not committed"
    return (f"{lead}git shows {many(n, 'file')} changed in {folder.name} since {since}{named}, with {lines_}, and {'tests are among them' if x['tests'] else 'no tests among them'}. "
            f"{kept[0].upper()}{kept[1:]}, and {who}.{inner}")


def stamp(path):
    try:
        return path.stat().st_mtime
    except OSError:
        return 0


def lines(path):
    try:
        data = path.read_bytes() if path.stat().st_size < 1_000_000 else b"\0"
    except OSError:
        return ""
    return "" if b"\0" in data else f", {(n := len(data.splitlines()))} line{'s' * (n != 1)}"


def touched(folder, since):
    """The same for a folder without git: which files were written since."""
    out, seen = {}, 0
    for at, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            path, seen = Path(at, f), seen + 1
            try:
                s = path.stat()
            except OSError:
                continue
            if s.st_mtime >= since - 2:
                out[path.relative_to(folder).as_posix()] = "new" + lines(path) if s.st_ctime >= since - 2 else "changed"
        if seen > 50_000:
            raise pc.Trouble(f"{folder} has too many files to look through without git")
    return out


def listed(did, most=12):
    """The changed files, the biggest changes first."""
    size = lambda how: sum(map(int, re.findall(r"\d+", how)))
    rows = sorted(did["files"].items(), key=lambda x: -size(x[1]))
    return "\n".join([f"- {n} ({how})" for n, how in rows[:most]] + ([f"- and {len(rows) - most} more files"] if len(rows) > most else []))


def absent(text, folder, did):
    """An agent can name a file that it never wrote. That is marked, once."""
    if not did["git"]:
        return text
    there = {Path(n).name.lower() for n in [*(git(folder, "ls-files", "-z") or "").split("\0"), *did["files"]] if n}

    def mark(m):
        name = Path(m[0]).name.lower()
        if name in there or (Path(folder) / m[0]).exists():
            return m[0]
        there.add(name)
        return f"{m[0]} (not in the folder)"
    return FILE.sub(mark, text)


# ---- test runs ----------------------------------------------------------------
MISSING = re.compile(r"(?:No module named|Cannot find (?:module|package)) ['\"]([^'\"\n]+)")
COUNT = r"(\d+) (failed|passed|errors?|failures?)"


def tally(text):
    """(how many failed, how many ran, the names of those that failed) from what a test program printed, or None."""
    text = re.sub(r"\x1b\[[\d;]*m", "", str(text))
    last = lambda pattern: next(iter(re.findall(pattern, text, re.M)[-1:]), None)
    named = lambda pattern: list(dict.fromkeys(x.strip() for x in re.findall(pattern, text, re.M)))
    add = lambda line: (sum(int(n) for n, w in re.findall(COUNT, line) if w != "passed"), sum(int(n) for n, _ in re.findall(COUNT, line)))
    if line := last(r"^=*[ \t]*((?:\d+ [a-z]+(?:, )?)+) in [\d.]+s"):                                       # pytest
        return *add(line), [re.split(r"::|/", x)[-1] for x in named(r"^(?:FAILED|ERROR) (.+?)(?: - .*)?$")]
    if ran := last(r"^Ran (\d+) tests? in"):                                                              # unittest
        bad = last(r"^FAILED \((.*)\)") or ""
        return sum(map(int, re.findall(r"(?:failures|errors)=(\d+)", bad))), int(ran), named(r"^(?:FAIL|ERROR): (\S+)")
    if ran := last(r"^\S tests (\d+)$"):                                                              # node --test
        bad = [re.sub(r" \([\d.]+m?s\)$", "", x) for x in named(r"^[ \t]*(?:not ok \d+ - |\u2716 )(.+)")]
        return int(last(r"^\S fail (\d+)$") or 0), int(ran), [x for x in dict.fromkeys(bad) if x != "failing tests:"]
    if line := last(r"^[ \t]*Tests:?\s+((?:\d+ \w+(?:, | \| )?)+)"):                                         # jest, vitest
        return *add(line), named(r"^[ \t]*(?:\u25cf|FAIL .*? >) (.+)")
    if rows := re.findall(r"^test result: \w+\. (\d+) passed; (\d+) failed", text, re.M):                 # cargo
        bad = sum(int(b) for _, b in rows)
        return bad, bad + sum(int(a) for a, _ in rows), named(r"^test (\S+) \.\.\. FAILED")
    return None


def counted(t):
    failed, ran, names = t
    if not ran:
        return "No tests were found."
    if not failed:
        return "All " + f"{ran} tests pass." if ran > 1 else "The one test passes."
    which = " and ".join(names[:3]) if len(names) < 3 else f"{', '.join(names[:2])} and {names[2] if len(names) == 3 else f'{len(names) - 2} more'}"
    return (f"{failed} of {ran} tests fail{'s' * (failed == 1)}" if ran > 1 else "The one test fails") + (f": {which}." if names else ".")


def verdict(runs):
    """What the test runs [(command, exit code, output)] of a checker come to. Only runs on a copy of the project count, and the fullest one of them."""
    runs = [r for r in runs if re.search(r"\bin[\\/]", r[0])]
    got = [(t, code, out) for _, code, out in runs if (t := tally(out)) and t[1]]
    whole = [x for x in got if not MISSING.search(x[2])] or got
    if whole:
        t, code, out = max(whole, key=lambda x: (x[0][1], x[0][0]))
        lost = MISSING.search(out)
        return counted(t) + (f" {lost[1]} is missing there." if t[0] and lost else " But the test program ended with an error." if not t[0] and code else "")
    if lost := next((m for _, _, out in runs if (m := MISSING.search(out))), None):
        return f"The tests could not run: {lost[1]} is missing."
    return "The tests did not finish in time." if any(code is None for _, code, _ in runs) else "No tests ran."


# ---- what a checker gets -------------------------------------------------------
def order(x):
    """The facts for a worker that only checks, fresh from git, and every changed line in a file in its folder."""
    import workers
    folder, about = x.named, x.looks
    if not folder:
        raise pc.Trouble("the folder it was to check is not there any more")
    did = changes(folder, about["since"])
    about["seen"] = {n: stamp(folder / n) for n in did["files"]}         # as long as this holds, its test run does
    if did["git"]:
        names = (git(folder, "diff", "--no-ext-diff", "--no-renames", "--relative", "-z", "--name-only", did["base"]) or "").split("\0")
        hidden = [f":(exclude,literal){n}" for n in names if n and workers.private(folder / n)]          # also those he changed himself, before
        diff = git(folder, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--relative", did["base"], "--", ".", *hidden) or ""
        (x.own / "changes.diff").write_text(diff[:400_000] + "\n(cut off here)" * (len(diff) > 400_000), "utf-8")
    quote = lambda text: json.dumps(text, ensure_ascii=False)
    return f"""You check the finished work of another agent. Change nothing in {folder}: there you can only read.
Changed there since {time.strftime('%A %H:%M', time.localtime(about['since']))}, from {'git' if did['git'] else 'the dates of the files'}:
{listed(did, 60) or '- nothing'}
{f"changes.diff in your folder has the changed lines{'. Files in it that are not on this list were changed before that: leave them out' if did['before'] else ''}. " if did['git'] else ''}Read new files in the folder itself.
What it was asked for, the newest last: {quote(about['asked'])}
What it says it did, a claim and no fact: {quote(about['claim'])}
1. Read the changes. Is it what was asked for? Is something broken, left out, or not what it claims?
2. Run the project's own tests, all of them, on a copy: run with use=[{quote(str(folder))}] and a command that starts with cd "in\\{folder.name}" && ... There is python -m pytest -q, python -m unittest and node --test; no npm. If they need packages, add the project's node_modules folder to use. Never mend the copy, and write no tests of your own in place of missing ones.
At the end `say` is the most important thing you found in the changes, and whether the claim holds. Do not say how many tests pass or fail: that is taken from your run and put in front. In `details` what you found, with file and line.
"""
