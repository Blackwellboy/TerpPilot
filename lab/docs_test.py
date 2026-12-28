"""The guides: every link leads somewhere, the short commands in them are short commands, the scores agree with their records.
Files, options, settings and keys they name are those of the code, and the replay in docs/demo shows what its records say. No window, no model, no internet.

    python lab/docs_test.py
"""
import importlib.util
import json
import re
import sys
import tomllib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "release" / "public"        # before the export the guides lie in two places, afterwards in one
PLACES = [PUBLIC, ROOT] if PUBLIC.is_dir() else [ROOT]
sys.path[:0] = [str(ROOT / "src" if (ROOT / "src").is_dir() else ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
import hello, parts as setup, reflex, words

MADE = {"requirements.txt", "lab/requirements.txt", "src"}                 # the export writes these
# Written for people who build TerpPilot itself. They do not go out
INSIDE = {"docs/CONTRACT.md", "docs/CAPABILITIES.md"}
bad = []


def find(name):
    """A path as it will be in the public repository."""
    flat = name.removeprefix("src/")
    return next((p for at in PLACES for p in (at / name, at / flat) if p.exists()), None)


def pages():
    names = {p.relative_to(at).as_posix() for at in PLACES for pattern in ("*.md", "docs/*.md", "kit/*.md") for p in at.glob(pattern)}
    return {n: find(n).read_text("utf-8") for n in sorted(names - INSIDE)}


def anchors(text):
    """The names GitHub gives the headings."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", h).strip().lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", text, re.M)}


PAGES = pages()


def headings(name):
    # The platform guides have their own commands and settings. Check their
    # actual headings when we link to them, without treating them as Windows guides.
    if name in ("mac/README.md", "linux/README.md"):
        page = find(name)
        return anchors(page.read_text("utf-8")) if page and page.is_file() else set()
    return anchors(PAGES.get(name, ""))


links = 0
for name, text in PAGES.items():
    plain = re.sub(r"```.*?```", "", text, flags=re.S)
    for to in re.findall(r"\]\(([^)\s]+)\)", plain) + re.findall(r'(?:href|src)="([^"]+)"', plain) + re.findall(r"^\[\w+\]: (\S+)", plain, re.M):
        links += 1
        if re.match(r"https?:", to):
            continue
        path, _, spot = to.partition("#")
        parts = [] if not path else list(Path(name).parent.parts)
        for part in Path(path).parts:
            parts = parts[:-1] if part == ".." else parts + [part]
        there = "/".join(parts) if path else name
        if there not in MADE and not find(there):
            bad.append((name, "links to", to, "which is not there"))
        elif spot and spot not in headings(there):
            bad.append((name, "links to", to, "but there is no such heading"))
    for used in set(re.findall(r"^\[[^]]+\]\[(\w+)\]|\]\[(\w+)\]", plain, re.M)):
        if not re.search(rf"^\[{used[0] or used[1]}\]: ", plain, re.M):
            bad.append((name, "has no address for", used))
    if odd := re.findall(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2014]", text):
        bad.append((name, "has", odd))
    # the form that virus scanners stop may be named, but never stand there to be copied
    if re.search(r"^\s*powershell .*-Command.*\biex\b", text, re.M | re.I):
        bad.append((name, "shows the install line in the form that scanners stop"))


# ---- "at once, without an AI model" has to be true ----
class Page:
    """YouTube's results, or a page like X, with some tabs open."""
    at = dict(window_id=1)
    tabs = [dict(id=20, label="Home / X", selected=True, role="TabItem"), dict(id=21, label="lofi - YouTube", selected=False, role="TabItem")]
    def __init__(self, url, *body):
        self.url, self.body = url, [dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None) for i, (role, label, value) in enumerate(body, 1)]
    def tap(self): pass


class Desktop:
    seen = {}
    def has(self, name): return name in ("discord", "calculator")
    def running(self, name): return dict(window_id=77, id=77) if name in ("discord", "calculator") else None
    def elsewhere(self, pick, here=None): return None


X = Page("https://x.com/home", ("TabItem", "For you", None), ("Hyperlink", "Notifications (3 unread)", None), ("Edit", "Search query", None))
VIDEOS = Page("https://www.youtube.com/results?search_query=lofi", *(("Hyperlink", f"Lofi mix number {i}", f"https://www.youtube.com/watch?v=abcdefgh{i}") for i in range(4)))
FILM = Page("https://www.youtube.com/watch?v=abcdefgh1", ("Button", "Pause (k)", None))


def at_once(said):
    return any(reflex.find(said, page, desktop=Desktop()) for page in (X, VIDEOS, FILM))


table = PAGES["docs/COMMANDS.md"].split("## At once")[1].split("\n## ")[0]
said = [s for row in table.splitlines() if row.startswith("| ") for s in re.findall(r'"([^"]+)"', row.split(" Then ")[0])]
bad += [("docs/COMMANDS.md", repr(s), "is said to work without a model, and does not") for s in said if not at_once(s)]
first = dict(re.findall(r"^(\d+)\. (.+)$", PAGES["docs/FIRST.md"], re.M))                    # "Ten things to say first" says which of them need no model, and how the introduction comes back
quick = re.search(r"No AI model.*\| (\d(?:, \d)*), and the timer in (\d)", PAGES["docs/FIRST.md"])
bad += [("docs/FIRST.md", n, "is said to work without a model, and does not") for n in (quick[1].split(", ") + [quick[2]] if quick else "0") if not (say := re.findall(r'"([^"]+)"', first.get(n, ""))) or not at_once(say[0])]
bad += [("docs/FIRST.md", "does not say", s) for s, rule in (("show me around again", hello.AROUND), ("help", hello.CAN), ("what now?", hello.NEW)) if f'"{s}"' not in PAGES["docs/FIRST.md"] or not rule.fullmatch(s.strip("?"))]
for s, mode in {"Quiet mode.": "hush", "You can talk again": "loud", "Hold on a second.": "hold", "I'm back": "back", "Type everything I say.": "dictate"}.items():
    if s not in PAGES["docs/COMMANDS.md"] or words.mode(s) != mode:
        bad.append(("docs/COMMANDS.md", s, "should be", mode))
bad += [("docs/COMMANDS.md", "speaks of his town, and not of who gets it") for line in PAGES["docs/COMMANDS.md"].splitlines() if "your town" in line and "Open-Meteo" not in line]
bad += [("CHANGELOG.md", "has something to try with the Minecraft teammate, and not that it is off until set up") for line in PAGES["CHANGELOG.md"].splitlines() if "teammate" in line and "Try this" in line and "MINECRAFT.md" not in line]

# ---- what the guide quotes from the bar, somebody looks up word for word ----
code = re.sub(r"\s+", " ", "\n".join(p.read_text("utf-8", "replace") for at in PLACES for d in (at / "src", at) for pattern in ("*.py", "ui/*.html") for p in d.glob(pattern)))
cells = [line.split("|")[1] for line in PAGES["docs/PROBLEMS.md"].split("## When it says why it cannot answer")[1].split("\n## ")[0].splitlines() if line.startswith('| "')]
quoted = [q for cell in cells for q in re.findall(r'"([^"]+)"', cell)]
bad += [("docs/PROBLEMS.md", "quotes", repr(q), "which TerpPilot does not say") for q in quoted if q not in code]
if len(quoted) < 30:
    bad.append(("this check has nothing to look at:", len(quoted)))

# ---- scores stand in two places, and only there ----
scored = {n for n, t in PAGES.items() if re.search(r"\b\d+ of \d+\b", t)}
bad += [(n, "has scores. They belong in README.md and docs/MODELS.md") for n in sorted(scored - {"README.md", "docs/MODELS.md"})]

# ---- every number on the front page can be counted again, and what a stranger asks first stands on top ----
def unproven(line):
    """What is wrong with the numbers in this line of the README, or nothing. "N of M" is counted from the records the line links, and so is how long setup takes."""
    said = [(int(a), int(b)) for a, b in re.findall(r"\b(\d+) of (?:the )?(\d+)\b", line)]
    if not said and not re.search(r"\d(?: to \d+)? (?:minutes|seconds|s\b)", line):
        return ""
    files = [find(x) for x in re.findall(r"\]\((results/[^)\s]+\.json)\)", line)]
    if not files or not all(files):
        return "has no record beside it" if not files else "names a record that is not there"
    kept = [d if isinstance(d, dict) else dict(results=d) for d in (json.loads(f.read_text("utf-8")) for f in files)]
    for d in kept: d["results"] = [r for r in d["results"] if r.get("what") != "TerpPilot's own rights"]          # the first record of real_test.py has it as right that a normal user's rights could not be tried
    rows = [r for d in kept for r in d["results"]]
    minutes = [r["seconds"] / 60 for r in rows if "seconds" in r]
    if minutes:
        shown = [tuple(map(int, x)) for x in re.findall(r"\b(\d+) to (\d+)\b", line)]
        return "" if shown and all(any(a <= m <= b for a, b in shown) for m in minutes) else f"but the record has {min(minutes):.1f} to {max(minutes):.1f}"
    right = sum(bool(r["ok"]) for r in rows), sum(d.get("about", {}).get("tasks", len(d["results"])) for d in kept)        # one that never ran counts as well
    return f"but the record has {right[0]} of {right[1]}" if any(x != right for x in said) else ""


front = PAGES["README.md"].splitlines()
bad += [("README.md", repr(line[:90]), why) for line in front if (why := unproven(line))]
bad += [("README.md", "does not say in its first 40 lines:", x) for x in ("minutes", "GB", "leaves your PC") if x not in "\n".join(front[:40])]
best = json.loads(find("results/2026-12-23-bench-sonnet56-6.json").read_text("utf-8"))["results"]
row = f"| 48 jobs | {sum(bool(r['ok']) for r in best)} of 48 | [record](results/2026-12-23-bench-sonnet56-6.json) |"
for planted in (row.replace("47 of 48", "48 of 48"), row.split("[")[0], row.replace("-6.json", "-9.json")):            # the check itself has to notice
    if unproven(row) or not unproven(planted):
        bad.append(("this check let a wrong number pass:", planted))

# ---- pictures, files, options, settings and keys that the guides name are the ones there are ----
bad += [(n, "has a picture without words for who cannot see it:", tag[:90]) for n, t in PAGES.items() for tag in re.findall(r"<img\b[^>]*>|!\[\s*\]\([^)]*\)", t) if not re.search(r'\balt="[^"]*\w', tag)]
GUIDES = {n: t for n, t in PAGES.items() if n != "CHANGELOG.md"}           # that one tells what was, and may name what is gone
CODE = {n: [line.strip() for block in re.findall(r"```.*?```", t, re.S) for line in block.splitlines()[1:-1]] + re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", "", t, flags=re.S)) for n, t in GUIDES.items()}
block = re.search(r"^param\((.*?)^\)", find("src/install.ps1").read_text("utf-8-sig"), re.S | re.M)[1]
FLAGS = {name: (kind == "switch", [v for v in re.findall(r"'([^']*)'", only) if v]) for only, kind, name in re.findall(r"(?:\[ValidateSet\(([^)]*)\)\])?\[(string|switch)\]\$(\w+)", block)}


def flags(code):
    """What the installer would not take in this line, or in a mere "-Gpu on|off"."""
    given = re.search(r"(?:install\.cmd|^)((?: ?-[A-Z]\w*(?: [^\s-]\S*)?)+)", code)
    for name, value in re.findall(r"-(\w+)(?: ([^\s-]\S*))?", given[1]) if given else []:
        switch, only = FLAGS.get(name, (False, []))
        if name not in FLAGS:
            yield f"-{name}, which src/install.ps1 does not have"
        elif value and (switch or only and set(value.split("|")) - set(only)):
            yield f"-{name} {value}, and src/install.ps1 takes " + (f"nothing after -{name}" if switch else ", ".join(only))


for name, code in CODE.items():
    for line in code:
        line = line.replace("\\", "/")
        for path in re.findall(r"(?<![\w./%-])(?:\./)?((?:src|lab|kit|docs|results|addons|licences)/[\w./-]*\w)", line):
            if not re.search(r"\.\.|\b(NAME|FILE)\b", path) and path not in MADE and not find(path):
                bad.append((name, "names the file", path, "which is not there"))
        for script, rest in re.findall(r"((?:src|lab|kit)/[\w/]+\.py)((?: (?!\S*\.py)[^\s#]+)*)", line):
            source = find(script).read_text("utf-8") if find(script) else ""
            for o in re.findall(r" --([a-z][\w-]*)", rest):              # some are made in a loop: "--" + n, for n in "brain voice".split()
                if source and o != "help" and f'"--{o}"' not in source and not ('"--" + ' in source and re.search(rf'"(?:[a-z]+ )*{o}(?: [a-z]+)*"', source)):
                    bad.append((name, "gives", script, "the option", f"--{o}", "which it does not know"))
        bad += [(name, "tells the installer", wrong) for wrong in flags(line)]


def settings(name, text):
    """Every setting shown, also behind a #: its part, its name, its value, and the other values that the remark beside it offers."""
    part = ""
    for line in text.splitlines():
        line = re.sub(r"^\s*#?\s*", "", line)
        if head := re.match(r"\[([\w.-]+)\]", line):
            part = head[1]
        elif re.match(r"\w+ = (?!.*(?:\[|\"{3}|'{3})$)", line):                # not a list or a text that goes on in the next line
            try:
                (key, value), = tomllib.loads(line).items()
            except ValueError as e:
                bad.append((name, "shows a line that the setup file cannot hold:", repr(line[:90]), e))
                continue
            yield part, key, [value] + (re.findall(r'"(\w+)"', line.partition(" #")[2]) if (part, key) in setup.CHOICES else [])


for name, text in {"setup.example.toml": find("setup.example.toml").read_text("utf-8"), **{n: "\n".join(re.findall(r"```toml\n(.*?)```", t, re.S)) for n, t in GUIDES.items()}}.items():
    for part, key, values in settings(name, text):
        table, _, server = part.partition(".")
        if name == "kit/GUIDE.md" and not server and table != "addons":
            continue                            # that is an addon.toml, which the loader reads: lab/kit_test.py
        server = server.lower() if table == "options" else server               # NAME stands for the add-on's
        beside = dict(command="x") if server else dict(model="x", address="http://127.0.0.1:1/v1") if table in ("brain", "thinker", "voice", "ears") else dict(use="local", model="x") if table in ("spare", "helper") else {}
        for value in values:
            one = {**beside, key: value}
            try:
                setup.read(name, {table: {server: one} if server else one})
            except setup.Wrong as e:
                bad.append((name, "shows a setting that is not taken.", e))

# the keys: what a call, typing and dictating try first, and what they take when that is gone
app, dictate = (find(f"src/{x}.py").read_text("utf-8") for x in ("app", "dictate"))
spoken = re.search(r"some = (\d+) if full else \d+", app)
if not spoken or f"at most the first {spoken[1]} items" not in PAGES["docs/SAFETY.md"]:
    bad.append(("docs/SAFETY.md", "should say how much of a list is read out before a yes, even with Say every step out loud on"))

KEYS = [re.search(rf'\b{x}=hotkey\(.*?"([A-Z])", "([A-Z])"', app) for x in ("name", "write")] + [re.search(r'\bhold="Ctrl\+Alt\+([A-Z])"', app), re.search(r'"Ctrl\+Alt\+[A-Z]", "Ctrl\+Alt\+([A-Z])"\)', dictate)]
if not all(KEYS):
    bad.append(("this check no longer finds the keys in src/app.py and src/dictate.py",))
else:
    call, call2, write, write2, hold, hold2 = (key for k in KEYS for key in k.groups())
    bad += [("docs/COMMANDS.md", "should say", repr(s), "as the code has it") for s in (f"| **Ctrl+Alt+{call}** | Starts a call", f"| **Ctrl+Alt+{write}** | Type instead", f"| Hold **Ctrl+Alt+{hold}** | Speak",
            f"Ctrl+Alt+{call2} for a call", f"Ctrl+Alt+{write2} to type", f"Ctrl+Alt+{hold2} to dictate") if s not in PAGES["docs/COMMANDS.md"]]
    bad += [(n, "names the key", f"Ctrl+Alt+{k}", "which TerpPilot does not use") for n, t in GUIDES.items() for k in sorted(set(re.findall(r"Ctrl ?\+ ?Alt ?\+ ?([A-Z])\b", t)) - {call, call2, write, write2, hold, hold2})]

# ---- the replay in docs/demo is made from the records ----
def drifted(page):
    """Why the page is not what docs/demo/make.py makes of the records today, or nothing."""
    try:
        demo.check(page)
    except (SystemExit, Exception) as e:            # it stops with a sentence; a record it no longer understands gives an error
        return str(e) if isinstance(e, SystemExit) else f"docs/demo/make.py broke off: {e!r}"
    return ""


if find("docs/demo/make.py"):
    demo, keep = importlib.util.module_from_spec(spec := importlib.util.spec_from_file_location("demo_make", find("docs/demo/make.py"))), sys.dont_write_bytecode
    sys.dont_write_bytecode = True                  # leaves no __pycache__ in docs/
    spec.loader.exec_module(demo)
    sys.dont_write_bytecode, demo.place = keep, lambda file: find(file) or ROOT / file
    replay = find("docs/demo/index.html").read_text("utf-8")
    if why := drifted(replay):
        bad.append(("docs/demo/index.html", why))
    elif not drifted(re.sub(r'"end":(\d+)', '"end":1', replay, count=1)):        # the check itself has to notice
        bad.append(("this check let a replay pass that is not in the records",))

for b in bad:
    print("WRONG", *b)
print(f"{len(PAGES)} pages, {links} links, {len(said)} short commands: {'all right' if not bad else f'{len(bad)} wrong'}"); sys.exit(bool(bad))
