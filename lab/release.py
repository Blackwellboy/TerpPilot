"""The releases of TerpPilot. Nothing goes out before you have seen what it is and typed yes.

    python lab/release.py                 the one command, for the owner: checks, shows what would go out, asks, sends the tag, waits until GitHub has tried
                                          and published it, looks at what is there, and only then brings main up to it
    python lab/release.py check           only the checks. They need no internet
    python lab/release.py make FOLDER     the ZIP, its checksum and the notes, from the commit that is checked out. GitHub does this, see .github/workflows/release.yml

The next one: put its number into VERSION, write its part at the top of CHANGELOG.md, commit both on main, and run the first line instead of pushing.
Stopped halfway, or no internet? Run it again: it goes on where it was, and nothing goes out twice.
"""
import hashlib, http.client, io, re, subprocess, sys, time, urllib.request, zipfile, zlib
from pathlib import Path

TOP = Path(__file__).resolve().parents[1]
REPO = "https://github.com/OnlyTerp/TerpPilot"
NUMBER = r"\d+\.\d+\.\d+"
HYPE = r"(?i)\b(leverag\w*|seamless\w*|blazing\w*|revolution\w*|supercharg\w*|game.chang\w*|cutting.edge|effortless\w*|unleash\w*|robust\w*|world.class)\b"
MEASURED = r"\b\d+ of \d+\b|\b\d+(?:\.\d+)? ?(?:%|percent|ms|milliseconds?|x\b|times (?:faster|quicker))"
WHOLE = {"VERSION", "CHANGELOG.md", "README.md", "LICENSE", "get.ps1", "install.cmd", "start.cmd", "update.cmd", "requirements.txt", "src/app.py", "src/install.ps1", "src/doctor.py", "src/start.py", "src/swap.py", "src/shell/package.json",
         "src/agent_connect/bridges/omp.ts", "src/agent_connect/bridges/tern/plugin.toml", "src/agent_connect/bridges/tern/window.luau"}


def notes_of(text):
    """The parts of CHANGELOG.md: [(version, what stands under it)], newest first."""
    cut = re.split(r"(?m)^## (.+)\n", text)
    return [(cut[i].strip(), cut[i + 1].strip()) for i in range(1, len(cut), 2)]


def problems(version, text):
    """Why these notes cannot go out. It has to be something that a person who only wants to use it reads with profit."""
    bad, parts = [], notes_of(text)
    if not re.fullmatch(NUMBER, version): bad.append(f"VERSION says {version!r}. It has to be three numbers, such as 0.2.0")
    if not parts or parts[0][0] != version: bad.append(f"VERSION says {version}, and the top of CHANGELOG.md is about {parts[0][0] if parts else 'nothing'}")
    numbers = [tuple(map(int, v.split("."))) for v, _ in parts if re.fullmatch(NUMBER, v)]
    if len(numbers) != len(parts) or numbers != sorted(set(numbers), reverse=True): bad.append("the headings of CHANGELOG.md have to be versions, each one once, the newest at the top")
    for v, body in parts:
        under = {h.strip(): t for h, t in re.findall(r"(?ms)^### ([^\n]+)\n(.*?)(?=^### |\Z)", body)}
        if not re.search(r"(?m)^- ", under.get("Known gaps", "")): bad.append(f"{v}: 'Known gaps' is missing. There always are some")
        if not {"New", "Fixed"} & set(under): bad.append(f"{v}: neither 'New' nor 'Fixed'")
        for line in re.findall(r"(?m)^- .+", under.get("New", "")):
            if not re.match(r'- \*\*[^*]+\*\*.*\bTry this: "[^"]+"', line): bad.append(f"{v}: under New, each line has a **title** and ends with something to say or do, Try this: \"...\". This one does not: {line[:60]}")
        for line in body.splitlines():
            if m := re.search(HYPE, line): bad.append(f"{v}: {m[0]!r} says nothing. Say what it does")
            if m := re.search(r"@@|\bTODO\b|\bTBD\b", line): bad.append(f"{v}: {m[0]} is still to be filled in")
            if (m := re.search(MEASURED, re.sub(r'"[^"]*"', "", line))) and "](" not in line: bad.append(f"{v}: {m[0]!r} was measured, so it needs a link to where that stands")
    return bad


def git(*a, top=TOP, ok=True):
    r = subprocess.run(["git", "-C", str(top), *a], capture_output=True)
    if ok and r.returncode: raise SystemExit(f"git {' '.join(a)}\n{r.stderr.decode('utf-8', 'replace').strip()}")
    return r if not ok else r.stdout


def ready(top):
    """The version and its notes, out of the commit itself: what lies in the folder and was not committed would not go out."""
    if changed := git("status", "--porcelain", "--untracked-files=no", top=top).decode().strip(): raise SystemExit(f"Commit first. These are changed:\n{changed}")
    version, text = git("show", "HEAD:VERSION", top=top).decode("utf-8").strip(), git("show", "HEAD:CHANGELOG.md", top=top).decode("utf-8")
    if bad := problems(version, text): raise SystemExit("Not fit to go out:\n  " + "\n  ".join(bad))
    return version, notes_of(text)[0][1]


def packed(top, at="HEAD"):
    """The ZIP of a commit. autocrlf: the files as they are committed, whatever this PC does to them."""
    return git("-c", "core.autocrlf=false", "archive", "--format=zip", "--prefix=TerpPilot/", at, top=top)


def inside(data):
    """What is in a ZIP: [(name, its SHA-256)]. The ZIP itself can differ from PC to PC, the files in it cannot."""
    with zipfile.ZipFile(io.BytesIO(data)) as z: return sorted((i.filename, hashlib.sha256(z.read(i)).hexdigest()) for i in z.infolist())


def make(top, out):
    """What a release consists of. The folder inside the ZIP is always called TerpPilot: get.ps1 counts on that, and on the names of the files."""
    version, notes = ready(top); out = Path(out); out.mkdir(parents=True, exist_ok=True); name = f"TerpPilot-{version}.zip"
    data = packed(top)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if missing := {f"TerpPilot/{n}" for n in WHOLE} - set(z.namelist()): raise SystemExit(f"Not in the ZIP: {', '.join(sorted(missing))}")
    (out / name).write_bytes(data)
    (out / "SHA256SUMS.txt").write_bytes(f"{hashlib.sha256(data).hexdigest()} *{name}\n".encode())
    notes = re.sub(r"\]\((?!https?:|#)([^)]+)\)", rf"]({REPO}/blob/v{version}/\1)", notes)          # on the release page they start somewhere else
    (out / "notes.md").write_bytes((f"**Update:** say \"update yourself\" (from 0.5.0 on), or close TerpPilot and run `update.cmd`. Your settings and history stay. **New here?** The line on the [front page]({REPO}#readme) sets it up, "
                                    f"or take `{name}` below, extract it and run `install.cmd`.\n\n{notes}\n").encode("utf-8"))
    return version, out / name


def fetch(url):
    """What is there, or None: nothing yet, or no internet at the moment. It is asked again anyway."""
    try:
        with urllib.request.urlopen(url, timeout=60) as r: return r.read()
    except (OSError, http.client.HTTPException): return None


def published(version, repo, top, commit):
    """Is it out, whole and right, and exactly this commit? Read back from where everybody gets it."""
    at = f"{repo}/releases/download/v{version}"
    if not (sums := fetch(f"{at}/SHA256SUMS.txt")) or not (data := fetch(f"{at}/TerpPilot-{version}.zip")): return False
    if sums.decode().split() != [hashlib.sha256(data).hexdigest(), f"*TerpPilot-{version}.zip"]: raise SystemExit(f"v{version} is out, but its ZIP and its checksum do not belong together, so get.ps1 refuses it. main was not changed. Look at {repo}/releases")
    try: theirs = inside(data)
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError, EOFError): theirs = []
    if theirs != (ours := inside(packed(top, commit))):
        other = sorted({n for n, _ in set(theirs) ^ set(ours)})[:5]
        raise SystemExit(f"v{version} is out, but its ZIP is not what this commit holds: {', '.join(other)}. main was not changed. Do not install it. Look at {repo}/releases, and at who can get into the project")
    return True


def publish(top=TOP, repo=REPO, ask=input, wait=60, most=90):
    version, notes = ready(top); tag, mine = f"v{version}", git("rev-parse", "HEAD", top=top).decode().strip()
    if (on := git("branch", "--show-current", top=top).decode().strip()) != "main": raise SystemExit(f"This is the branch {on or 'of nothing'}. Releases are made from main")
    if git("cat-file", "-e", "HEAD:.github/workflows/release.yml", top=top, ok=False).returncode: raise SystemExit(".github/workflows/release.yml is not in this commit, so GitHub would not make the release")
    git("fetch", "--quiet", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main", top=top)
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD", top=top, ok=False).returncode: raise SystemExit("main on GitHub has commits that are not in here. Bring them in first: git pull --rebase")
    there = dict(reversed(x.split("\t")) for x in git("ls-remote", "--tags", "origin", top=top).decode().splitlines())
    sent = there.get(f"refs/tags/{tag}^{{}}") or there.get(f"refs/tags/{tag}")
    if sent and sent != mine: raise SystemExit(f"{tag} went out already, from another commit. A release is never changed: put the next number into VERSION and at the top of CHANGELOG.md")
    if not sent:
        old = [tuple(map(int, m[1].split("."))) for t in there if (m := re.fullmatch(rf"refs/tags/v({NUMBER})", t))]
        if old and tuple(map(int, version.split("."))) < max(old): raise SystemExit(f"v{'.'.join(map(str, max(old)))} is out already, and {tag} would be older")
        print(f"\n{tag}, commit {mine[:9]}: {git('log', '-1', '--format=%s', top=top).decode('utf-8').strip()}\nNot on GitHub yet: {git('rev-list', '--count', 'origin/main..HEAD', top=top).decode().strip()} commits\n\n{notes}\n")
        try: said = ask(f"Publish this as {tag}, for everybody? Type yes: ")
        except EOFError: said = ""
        if said.strip().lower() != "yes": raise SystemExit("Nothing went out.")
        if git("rev-parse", "-q", "--verify", f"refs/tags/{tag}", top=top, ok=False).returncode: git("tag", "-a", tag, "-m", f"TerpPilot {version}", top=top)
        if git("rev-parse", f"{tag}^{{commit}}", top=top).decode().strip() != mine: raise SystemExit(f"There is a tag {tag} in this folder, on another commit. It never went out. Take it away: git tag -d {tag}. Then run this again")
        git("push", "--quiet", "origin", f"refs/tags/{tag}", top=top)
    # main last: get.ps1 comes from there, and it must not look for a release that is not there yet
    if out := published(version, repo, top, mine): print("It is published already.")
    else: print(f"GitHub runs the tests and sets it up on a clean Windows now, and publishes it only if both go well: {repo}/actions\nThat can take half an hour. Ctrl+C is fine: run this again later and it goes on from here.", flush=True)
    end = time.monotonic() + most * 60
    while not out:
        if time.monotonic() >= end:
            raise SystemExit(f"Not published yet, and main was not changed. Look at {repo}/actions. A hiccup: 'Re-run failed jobs' there, then run this again. "
                             f"A real mistake: git push --delete origin {tag}; git tag -d {tag}; repair it, commit, and run this again.")
        time.sleep(wait); out = published(version, repo, top, mine)
    git("push", "--quiet", "origin", f"{mine}:refs/heads/main", top=top)
    print(f"{tag} is out: {repo}/releases/tag/{tag}")


def main(words):
    if words[:1] == ["make"] and len(words) == 2: print("made", make(TOP, words[1])[1])
    elif words == ["check"]:
        at = TOP / "release/public/CHANGELOG.md"            # before the export
        bad = problems((TOP / "VERSION").read_text("utf-8").strip(), (at if at.is_file() else TOP / "CHANGELOG.md").read_text("utf-8"))
        print("\n".join(f"WRONG {b}" for b in bad) or "VERSION and CHANGELOG.md are fit to go out"); return int(bool(bad))
    elif not words: publish()
    else: print(__doc__); return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try: sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt: sys.exit("Stopped. Run it again to go on.")
