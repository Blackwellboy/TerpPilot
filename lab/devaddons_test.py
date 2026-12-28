"""The add-ons for people who write code, as kit/kit.py checks them, and all of them side by side: no sentence may belong to two. On Windows, without a model.

    python lab/devaddons_test.py              all of them, one after the other
    python lab/devaddons_test.py git terminal    only these
    python lab/devaddons_test.py together     only whether they get along
"""
from here import ROOT
import re, subprocess, sys, time, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
TOP = Path(ROOT).parent if Path(ROOT).name == "src" else Path(ROOT)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# Who takes what, with this in front. Nobody before the colon: it belongs to TerpPilot's own abilities or needs the planner. What is said is what speech recognition writes.
ROUTES = {
    "nothing": """git: undo the last commit|stash my changes|show me the last five commits|which branch am i on
build: run the tests|run the tests again|run the tests for the parser|build the project|run the linter
hub: open pull request 42|merge the pull request|is the build green|why did the checks fail|rerun the failed checks
ports: kill port 3000|what is running on port 3000|go to localhost 5173|is the dev server running
codefind: where is parse config defined|open the parse config function
terminal: what does git reset dash dash hard do
: undo that|go back|next|next error|next change|stop the build|what failed|open the second one|close the editor|open the terminal|skip|pull|push it|is it done|go to line 42|did the tests pass|run it again|merge it""",
    "an editor": """editor: go to line 42|line forty two|go to the definition|next error|go to the next error|delete this line|comment this out|find all references|stop debugging|search all files for fetch user|save all
git: what did i change|switch to main|who changed this file|git status
codefind: open main dot py|open the file main dot py|go to user service dot py|open the user service file
build: build it|run the tests
snippets: create a class called user with name and email|import path from pathlib
: close the editor|close this tab|undo that|delete that|open the file|open the terminal|go to the top|npm test|format my essay|add a comment|find my keys""",
    "a terminal": """terminal: npm run dev|run npm install express|git commit dash m fix the login|get push|get branch|cargo test|cd dot dot|which shell is this
build: run the tests|lint this
git: what changed|check out main
: cd into source|cd back|go to line 42|clear that|stop it|next error|run a mile|what went wrong""",
    "a browser": """hub: approve pull request 42
: what changed|what is this error|open the second one|next|go back|switch to main|save all|build it|pull the latest news|import my photos|open main dot py|what went wrong|print this page|collapse this""",
    "a terminal with an error": """trace: what went wrong|where did it crash|read me the error|take me to the error|why did it fail
: open the second one|what is new|fix it""",
    # and these while the tests ran and failed, a review is open and code was found a moment ago
    "nothing, later": """build: what failed|which tests failed|read me the first error|what is the next error|did the tests pass
review: next change|previous change|skip this file
codefind: open the second one|number two
hub: is the build green
: next|skip|next one|again|open the last one|what is left|stop the tests""",
    "an editor, later": """editor: next error
build: what is the next error
review: go to the next change""",
    "a terminal, later": """codefind: open the second one
: number two|the first one""",
    "a browser, later": """: open the second one|the first one|next|open number three"""}
DEVELOPERS = "code snippets editor git review codefind build terminal pair hub trace ports".split()
picked, bad = sys.argv[1:] or [*DEVELOPERS, "together"], 0


def check(name, ok, seen=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[:6000], flush=True)


def window(app, title, term=None):
    return Fake(app=app, title=title, term=term, rows={}, labels=[], text="", at=dict(pid=1, window_id=1), painted={}, options={}, url="", read=lambda: None)


def together():
    """Every sentence of every one of them, in front of each kind of window. Two may not take the same one: which is first would then be luck."""
    sys.path[:0] = [str(TOP / "kit"), str(TOP / "src")]
    import extras, practice, reflex, terminal
    import words as words_
    folders = {n: TOP / "addons" / n for n in DEVELOPERS}
    all_ = {n: extras.Extra(practice.Host(), f) for n, f in folders.items()}
    steps = [d for a in all_.values() for d in a.DO]
    check("both put the clipboard back in the same way", (folders["code"] / "clipboard.py").read_bytes() == (folders["snippets"] / "clipboard.py").read_bytes(), "clipboard.py of code and of snippets differ")
    check("each has step names of its own", len(steps) == len(set(steps)), steps)
    said = [(n, t["say"], t.get("do", "")) for n, f in folders.items() for t in tomllib.loads((f / "addon.toml").read_text("utf-8")).get("try", [])]
    said += [("code", x, "code") for x in ("type code if x equals five colon", "camel case user name", "snake case load config")]
    said += [("git", x, "git") for x in ("what did i change", "which branch am i on")] + [("build", x, "build") for x in ("run the tests", "run only the failed ones", "what failed")] + [("trace", x, "trace") for x in ("what went wrong", "where did it crash")]
    said += [("terminal", x, "terminal") for x in ("git status", "npm run dev", "git push", "npm test")]        # without a terminal in front the two of Git are for the add-on git
    said += [("review", "walk me through my changes", "review"), ("hub", "why did the checks fail", "hub")]
    fronts = {"nothing": None, "an editor": window("Code.exe", "app.py - shop - Visual Studio Code"), "a terminal": window("WindowsTerminal.exe", "PowerShell", terminal.Shown("PS C:\\work\\shop> ")), "a browser": window("chrome.exe", "Inbox - Google Chrome")}
    for front, w in fronts.items():
        for owner, words, do in said:
            takers, owner = [], "git" if words.startswith("git ") and front != "a terminal" else owner
            do = do and owner
            for n, a in all_.items():
                try:
                    step = a.quick(words if a.WHOLE else reflex.plain(words), w)
                except RuntimeError as e:
                    check(f"{n} hears {words!r} with {front} in front", False, e)
                    continue
                if step:
                    takers.append(n)
            check(f"{front}: {words}", len(takers) < 2 and (not takers or do != owner or takers == [owner]), f"{owner} means {do or 'nobody of its own'}, and {', '.join(takers)} took it")
    fronts["a terminal with an error"] = window("WindowsTerminal.exe", "PowerShell", terminal.Shown("PS C:\\work\\shop> python app.py\nTraceback (most recent call last):\n  File \"C:\\work\\shop\\app.py\", line 12, in <module>\n    main()\nKeyError: 'user'\nPS C:\\work\\shop> "))
    first = lambda said: words_.is_stop(said) or sys.platform == "win32" and __import__("undo").asked(reflex.plain(said))        # these two are asked before any add-on
    for front, table in ROUTES.items():
        if later := front.endswith(", later"):
            build, review, found = (all_[n].real for n in ("build", "review", "codefind"))
            build.latest = Fake(good=False, at=time.monotonic()); build.done = {("C:\\work\\shop", "test"): build.latest}
            review.at, found.hits, found.when = dict(top="C:\\work\\shop", spec={}, n=0, heard=[], skipped=[], ids=["a", "b"], used=time.time()), ["a", "b", "c"], time.monotonic()
        for owner, _, said in (x.partition(":") for x in table.split("\n")):
            for one in said.strip().split("|"):
                if later:
                    found.when = time.monotonic()       # each sentence comes right after the list: other talk ends "the second one"
                takers = [n for n, a in all_.items() if a.quick(one if a.WHOLE else reflex.plain(one), fronts[front.removesuffix(", later")])]
                check(f"{front}: {one!r} is for {owner or 'none of them'}", takers == [owner] * bool(owner) and not (owner and first(one)), takers)
    # what the guide and the front page tell people to say, for the add-on that stands beside it
    guide = re.findall(r'^\d\. "([^"]+)".*\(`(\w+)`\)', (TOP / "docs" / "CODING.md").read_text("utf-8"), re.M) + [("Go to line forty two.", "editor"), ("Run the tests.", "build"), ("What did I change?", "git")]
    check("the guide has its first sentences", len(guide) > 8, guide)
    for one, owner in guide:
        takers = [n for n, a in all_.items() if a.quick(one if a.WHOLE else reflex.plain(one), fronts["an editor"])]
        check(f"the guide: {one}", takers == [owner] or not takers and owner == "review", takers)       # a review is begun by the planner
    print(sum(len(a.PROMPT.split()) for a in all_.values()), "words for the planner, if somebody has all of them on")
    for a in all_.values():
        a.close()


for name in picked:
    if name == "together":
        together()
        continue
    r = subprocess.run([sys.executable, str(TOP / "kit" / "kit.py"), "check", name], cwd=TOP, capture_output=True, text=True, encoding="utf-8", errors="replace")
    rows = [x for x in r.stdout.splitlines() if x.startswith("FAIL") or re.match(r"\s*\d+ failed: ", x)]          # the second tells which, also when it passes the next time
    if any("its own test" in x for x in rows):          # kit.py tells only the end of it
        own = subprocess.run([sys.executable, *([str(TOP / "lab" / "aside.py")] if "windows" in tomllib.loads((TOP / "addons" / name / "addon.toml").read_text("utf-8"))["may"] else []), str(TOP / "addons" / name / "test.py")],
                             cwd=TOP, capture_output=True, text=True, encoding="utf-8", errors="replace")
        rows += [x for x in own.stdout.splitlines() if x.lstrip().startswith("FAIL")][:40] + own.stderr.splitlines()[-25:]
    check(name, r.returncode == 0)
    if r.returncode:
        print("\n".join("FAIL  " + x.strip() for x in rows or (r.stdout + r.stderr).splitlines()[-25:]))
sys.exit(1 if bad else 0)
