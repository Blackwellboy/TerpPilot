"""Make an add-on and check it.

    python kit/kit.py new NAME                 a small working add-on in data/addons/NAME, to change into yours
    python kit/kit.py new NAME --kind acts     the same, for one of these: says (says something, the plain one), keeps (keeps data), site (asks a site), acts (works in a window)
    python kit/kit.py new NAME --like clips    the same, from one of kit/examples. "new clips" takes the example as it is
    python kit/kit.py new NAME --like proofread  one without Python: only an addon.toml that says in words what to do
    python kit/kit.py try NAME flip a coin     what it does with that sentence, and everything it asks TerpPilot for
    python kit/kit.py try NAME sides=6 n=2     the same with a step, as the planner would write it. Your [options.NAME] in data/setup.toml count
    python kit/kit.py check NAME               everything that needs no model
    python kit/kit.py check NAME --live        and the real planner on the sentences in its addon.toml. Counts towards your plan
    python kit/kit.py check NAME --live --reps 3
    python kit/kit.py check all                every one that comes with TerpPilot, one after the other

The last lines are the score card that belongs in the pull request. Ends with 0 only when everything holds.
All of it works on a Mac or Linux PC too. Only the test of an add-on with "windows" or "programs" is left for a Windows PC, and the score card says so,
unless its addon.toml says portable = true, because that test needs nothing of Windows itself.
"""
import argparse
import ast
import importlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")
import nowindows                                                # noqa: F401  before all of TerpPilot: on a Mac or Linux it stands in for Windows
import page                                                     # noqa: F401  first: it decides how COM runs in this program
import extras
import host as hosts
import pilot
import parts
import practice
import recipe
import reflex
import steps

KINDS = dict(says=("says something", ROOT / "kit" / "template"), keeps=("keeps data, and takes back its last change", ROOT / "kit" / "kinds" / "keeps"),
             site=("asks a site on the internet", ROOT / "kit" / "kinds" / "site"), acts=("works in a window, looks whether it took, and can be undone", ROOT / "kit" / "kinds" / "acts"))
EXAMPLES, OWN = ROOT / "kit" / "examples", extras.PLACES
extras.PLACES += (EXAMPLES,)                                    # only here: TerpPilot itself never looks among the examples

# Things people say all day that belong to somebody else. An add-on that takes one of them is in the way.
ORDINARY = """open youtube|scroll down|go back|close this tab|what time is it|turn the volume down to thirty|pause it|click the subscribe button|what does this page say|post this for me
search for lofi hip hop|play the second one|set a timer for ten minutes|undo that|stop|yes|no leave it|full screen|open my downloads|copy that|read this out loud|explain this chart|what is on my screen
send that to sam|delete the second row|remember that my dog is called biscuit|open notepad and write hello|take a screenshot|switch to discord|make it a little bigger|thanks|never mind
next song|pause the music|turn it up|mute discord|paste that|what did i copy|start recording|dark mode|read this page to me|what are my agents doing|cancel the timer|how much battery is left
what does he say in this video|cut the first ten seconds|show me how to do that|draw me a diagram of that|when i say stream mode open obs|bring everything back|like this post|go home""".replace("\n", "|").split("|")


def new(name, like="", kind=""):
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
        better = re.sub(r"\W+", "_", name.casefold()).strip("_0123456789")[:24]
        sys.exit("The name has to be one word in small letters" + (f", such as {better}" if re.fullmatch(r"[a-z][a-z0-9_]{1,23}", better) else "") + ".")
    if re.fullmatch(r"con|prn|aux|nul|(com|lpt)\d", name):
        sys.exit(f"Windows keeps the name {name} for itself. Take another name.")
    if any((p / name).exists() for p in OWN):
        sys.exit(f"There is an add-on called {name} already.")
    if name in hosts.ADDONS or name == "all":
        sys.exit(f"TerpPilot has a part called {name} of its own. Take another name.")
    if name in taken()[0]:                      # its step gets the same name, and then it could not be loaded
        sys.exit(f"TerpPilot has a step called {name} already. Take another name.")
    ready = sorted(p.parent.name for p in EXAMPLES.glob("*/addon.toml"))
    like = like or (name if name in ready else "")
    if like and like not in ready:
        sys.exit(f"There is no example called {like}. There are {', '.join(ready)}.")
    if like and kind:
        sys.exit("Take --kind or --like: an example is of a kind already." if like != name else f"{name} is an example. Take another name, or leave out --kind to get it as it is.")
    if kind and kind not in KINDS:
        sys.exit(f"There is no kind called {kind}. There are {', '.join(KINDS)}.")
    start = EXAMPLES / like if like else KINDS[kind or "says"][1]
    to, old = OWN[-1] / name, "dice" if start.name == "template" else start.name
    shutil.copytree(start, to, ignore=shutil.ignore_patterns("__pycache__"))
    for p in to.rglob("*.*"):
        p.write_text(p.read_text("utf-8").replace(f'"{old}"', f'"{name}"'), "utf-8", newline="\n")
    if recipe.is_one(extras.manifest(to)) and name != like:
        print(f"{to}\n\nAll of it stands in addon.toml: what the user says, and the steps in words. Change those into yours.\n\n    python kit/kit.py try {name}                   what the planner gets to read\n    python kit/kit.py check {name}                 is all well?")
        return
    print(f"{to}\n" + (f"\n    python kit/kit.py check {name}      is all well?\n" if name == like else f"""
It works already. Change addon.toml, test.py and addon.py into yours; kit/GUIDE.md says how.

    python kit/kit.py try {name} words to say      what it does with a sentence
    python kit/kit.py check {name}                 is all well?
""" + ("" if like or kind else "\nThis is the plain kind. If yours does more, delete the folder and take a start that has it:\n\n" + "".join(f"    python kit/kit.py new {name} --kind {k:6} {what}\n" for k, (what, _) in KINDS.items() if k != "says"))))


def attempt(name, words):
    """Run it once by hand. It really does what it does; only TerpPilot around it is pretend, and that says no to every question."""
    said = parts.read().get("options", {}).get(name, {})        # as the user set it
    a, host = practice.load(extras.find(name), **said)
    if a.recipe:
        a.serve(dict(do=name), None)
        print("When the user says something like: " + " | ".join(a.about["say"]) + f"\nthe planner opens this, and works by it. Nothing was done here.\n{a.recipe.page}")
        return True
    if not words:
        sys.exit('try needs a sentence or a step, such as: try dice "flip a coin", or: try dice sides=6')
    host.pretend = None                         # sites are really asked. Nothing is sent, for that needs a yes
    if all(re.match(r"\w+=", x) for x in words):
        step = dict(x.split("=", 1) for x in words)
        for k, v in step.items():
            try:
                step[k] = json.loads(v)
            except ValueError:
                pass                            # plain words
        if "do" not in step and len(a.DO) > 1:
            sys.exit(f"Say which step: do={' or do='.join(sorted(a.DO))}")
        step.setdefault("do", *a.DO)
        if step["do"] not in a.DO:
            sys.exit(f"{step['do']} is not one of its steps. It has {', '.join(sorted(a.DO))}")
    elif re.match(r"(act|do)=", words[0]):       # a step with a loose word in it is no sentence
        sys.exit("A step is only key=value. Put quotes around one with spaces in it, such as: " + f'python kit/kit.py try {name} {words[0]} "due=in two weeks"')
    else:
        host.order = host.said = " ".join(words)
        step = a.quick(host.said if a.WHOLE else reflex.plain(host.said), None)
        if step is None:
            print(f"quick leaves it alone, so the planner decides. Hand in the step it should choose, such as: python kit/kit.py try {name} do={sorted(a.DO)[0]} ...")
            return True
    if a.options:
        print("options    ", json.dumps(dict(a.options), ensure_ascii=False))
    print("step       ", json.dumps(step, ensure_ascii=False))
    t, good = time.perf_counter(), True
    try:
        back = a.serve(step, None)
        print("told       ", back if isinstance(back, str) else "(nothing)" if back is None else f"(nothing: it gave back a {type(back).__name__}, and only a text is told)")
    except Exception as e:
        good = print("went wrong ", e)
    print("the bar    ", a.told(step))
    print("took       ", f"{1000 * (time.perf_counter() - t):.0f} ms")
    for what, seen in (("asked       (answered no here)", [" | ".join(str(c[k]) for k in ("what", "item") if c[k]) for c in host.cards]), ("said aloud ", host.aloud), ("told voice ", host.known), ("showed     ", host.shown), ("pressed     (not done here)", host.steps), ("asked model (nothing answers here)", host.minds), ("fetched    ", [f"{x['site']}: {x['came']}" for x in host.logged if x.get("what") == "fetch"])):
        for x in seen:
            print(what, x)
    if a.around():
        print("planner sees", a.around())
    if kept := sorted(p.name for p in (host.data / "addons-data" / name).glob("*")):
        print("kept       ", ", ".join(kept), "(gone now: each try begins with an empty folder, and the real one is left alone)")
    return good is True


def taken():
    """Every step name that exists without it, and TerpPilot's own parts by their names."""
    own = {n: getattr(importlib.import_module(n), c) for n, c in hosts.ADDONS.items()}
    return pilot.ACTIONS | pilot.MOVES | pilot.HOST | {"look", "done", "ask", "fail", "more"} | {d for a in own.values() for d in a.DO}, own


def optional(folder, has):
    """Which options its code reads that addon.toml does not declare, and which are declared and never read. test.py does not count."""
    odd, read, words, whole = [], set(), set(), False
    for path in sorted(folder.rglob("*.py")):
        if path == folder / "test.py":
            continue
        tree = ast.parse(path.read_text("utf-8-sig"))
        called = lambda n: getattr(n, "attr", getattr(n, "id", ""))
        ours = lambda n: isinstance(n, ast.Attribute) and n.attr == "options" and called(n.value) == "host"
        names = {(type(t), called(t)) for n in ast.walk(tree) if isinstance(n, ast.Assign) and ours(n.value) for t in n.targets if isinstance(t, (ast.Name, ast.Attribute))}
        it = lambda n: ours(n) or isinstance(getattr(n, "ctx", None), ast.Load) and (type(n), called(n)) in names
        seen = set()                            # where it is read by name, or only given another one
        for n in ast.walk(tree):
            at = n.slice if isinstance(n, ast.Subscript) and it(n.value) else n.args[0] if isinstance(n, ast.Call) and n.args and called(n.func) == "get" and it(getattr(n.func, "value", None)) else None
            if isinstance(at, ast.Constant) and isinstance(at.value, str):
                seen.add(id(n.value if isinstance(n, ast.Subscript) else n.func.value))
                read.add(at.value)
                odd += [f"{path.name}:{n.lineno} reads {at.value}, which addon.toml does not declare"] * (at.value not in has)
            elif isinstance(n, ast.Assign) and ours(n.value) and all(isinstance(t, (ast.Name, ast.Attribute)) for t in n.targets):
                seen.add(id(n.value))
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                words.add(n.value)
        whole = whole or any(it(n) and id(n) not in seen for n in ast.walk(tree))
    return odd + [f"{k} is declared and never read" for k in has if k not in read and not (whole and k in words)]       # handed on whole, or read in a loop: then its name stands somewhere


def shadows(folder):
    """Its files that take the name of a part of Python. test.py runs beside them, so there "import random" would get random.py of the add-on."""
    theirs = set(sys.stdlib_module_names) | extras.PLAIN | set(extras.WANTS)
    beside = {p.stem: p.name for p in folder.glob("*.py") if p.name not in ("addon.py", "test.py")} | {p.parent.name: f"{p.parent.name}/" for p in folder.glob("*/__init__.py")}
    return [f"{file} has the name of a part of Python, and test.py would import it instead. Give it another name" for name, file in sorted(beside.items()) if name in theirs]


def leftover(folder):
    """Imports that nothing uses, as lab/check.py counts them, or None when pyflakes is not there. One with a comment on its line is there on purpose."""
    try:
        from pyflakes import checker, messages
    except ImportError:
        return None
    out = []
    for path in sorted(folder.rglob("*.py")):
        text = path.read_text("utf-8-sig")
        lines = text.splitlines()
        out += [f"{path.name}:{x.lineno} {x.message_args[0]}" for x in checker.Checker(ast.parse(text), str(path)).messages if isinstance(x, messages.UnusedImport) and "#" not in lines[x.lineno - 1]]
    return out


def shop():
    """A window as full as a real one, for quick to look at while other people's sentences are said."""
    rows = [x for n in range(1, 41) for x in (dict(role="Hyperlink", label=f"Article {n}"), f"{n},50 €", dict(role="Button", label="Add to cart"))]
    return practice.Window(dict(role="Edit", label="Search", value="shoes"), "3 results", "Total $120.00", *rows, title="Example Shop - Google Chrome")


def check(name, live, reps):
    rows = []

    def row(what, ok, more=""):
        """ok None: it was not tried. That is no mistake of the add-on, but the card does not hold with it either."""
        rows.append((what, ok if ok is None else bool(ok), more))
        print("PASS" if ok else "LOOK" if ok is None else "FAIL", what, more and f"| {more}", flush=True)
        return ok
    try:
        folder = extras.find(name)
        m = extras.manifest(folder)
        row("addon.toml", True, "may: " + (", ".join(m["may"]) or "nothing") + (f" ({', '.join(m['sites'])})" if "sites" in m else ""))
        if recipe.is_one(m):
            return worded(name, folder, m, rows, row, live, reps)
        used, never = extras.needs(folder)
        row("uses nothing that add-ons cannot use", not never, "; ".join(never[:4]))
        more = [f"{p}: {where}" for p, where in used.items() if p not in m["may"]]
        row("asks for everything it uses", not more, "; ".join(more) + (". Do without it, or put it in may in addon.toml. For a file of its own there is host.keep and host.data, without files" * any(x.startswith("files:") for x in more)
                                                                        or ". Do without it, or put it in may in addon.toml") * bool(more))
        idle = [p for p in m["may"] if p not in used and p != "private"]
        code = "".join(p.read_text("utf-8-sig") for p in folder.glob("**/*.py") if p != folder / "test.py").casefold()
        idle += [s for s in m.get("sites", {}) if s not in code]
        row("asks for nothing it does not use", not idle, ", ".join(idle))
        odd = optional(folder, m.get("options", {}))
        hides = shadows(folder)
        if hides:
            row("its files have names of their own", False, "; ".join(hides))
        portable = m.get("portable", False)
        if type(portable) is not bool:
            row("portable is true or false", False, f"it is {portable!r:.40}")
        if odd or m.get("options"):
            row("its options are declared and used", not odd, "; ".join(odd[:4]) or ", ".join(m["options"]))
        if never or more or odd or hides or type(portable) is not bool:
            return card(name, rows, live)
        have, own = taken()
        loads, x = [], None
        for _ in range(2):                      # allow one retry under load and report both timings
            if x is not None:
                x.close()
            t = time.perf_counter()
            x = extras.load(practice.Host(), name, have)
            loads.append(1000 * (time.perf_counter() - t))
            if loads[-1] < 400:
                break
        times = ", ".join(f"{ms:.0f} ms" for ms in loads)
        row("loads", min(loads) < 400, f"{times}, {len(x.PROMPT.split())} words for the planner")
        shown, wrong = set(), "" if '{"do"' in x.PROMPT else 'put each form on a line of its own: {"do":"%s"}' % sorted(x.DO)[0]
        for form in re.findall(r"^\s*(\{\"do\".*?\})(?:\s{2,}|\s*$)", x.PROMPT, re.M):
            try:
                shown.add(json.loads(form)["do"])
            except ValueError as e:
                wrong = f"{form} is not JSON: {e.msg} at letter {e.pos + 1}"
        wrong = wrong or ", ".join(f"{d} is no step" for d in sorted(shown - x.DO - have)) or ", ".join(f"{d} is in DO, but no line shows it" for d in sorted(x.DO - shown))
        row("PROMPT shows its steps as JSON", not wrong, wrong)
        slow, took_over = 0.0, []
        x.quick("hello", None)                  # Python prepares the patterns at the first call
        tries = m.get("try") or []
        views = [None] + [shop()] * ("windows" in m["may"])             # most of the time there is a window, and an add-on that looks at it says more with one
        for said in ORDINARY + [t["say"] for t in tries if not t.get("do")]:
            text = said if x.WHOLE else reflex.plain(said)
            for window in views:
                took3 = []
                for _ in range(3):              # the best of three, because the PC does other things as well
                    t = time.perf_counter()
                    step = x.quick(text, window)
                    took3.append(1000 * (time.perf_counter() - t))
                if step and said not in took_over:
                    took_over.append(said)
                slow = max(slow, min(took3))
        row("quick leaves other people's sentences alone", not took_over, ", ".join(took_over) or "with a window in front and without" * (len(views) > 1))
        row("quick is quick", slow < 2, f"{slow:.2f} ms at most")
        x.close()
        run = [sys.executable, str(folder / "test.py")] if "windows" not in m["may"] or not nowindows.WINDOWS else [sys.executable, str(ROOT / "lab" / "aside.py"), str(folder / "test.py")]
        there = row("has a test.py", (folder / "test.py").is_file())
        away = not nowindows.WINDOWS and {"windows", "programs"} & set(m["may"])
        if there and away and not portable:         # it says what it found out and what not, and never that all is well
            print("LEFT its own test | it uses Windows itself, so this one only counts on a Windows PC")
            rows.append(("its own test", "later", "not run: it needs Windows"))
        elif there:
            r = subprocess.run(run, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, cwd=ROOT)
            here = "not on Windows, as addon.toml says it can" if away else ""
            row("its own test", None if r.returncode == 75 else r.returncode == 0, "another test has the spare clipboard. Run this check again" if r.returncode == 75 else "\n".join((r.stdout + r.stderr).strip().splitlines()[-8:]).strip() if r.returncode else here)
        strange = sorted({str(t["do"]) for t in tries if t.get("do")} - x.DO)
        row("sentences to score it with", sum(bool(t.get("do")) for t in tries) >= 3 and sum(not t.get("do") for t in tries) >= 2 and not strange,
            f"{', '.join(strange)} is not one of its steps" if strange else f"{len(tries)}, at least 3 that are its own and 2 that are not")
        if unused := leftover(folder):          # said and not counted: it hurts nobody, and not every PC can look
            print("NOTE imports that nothing uses |", ", ".join(unused))
        if live and all(ok is not False for _, ok, _ in rows):
            row(*score(x, own, tries, reps))
    except extras.Bad as e:
        row("loads", False, str(e))
    except Exception as e:
        row("runs without a mistake", False, str(e) if type(e) is RuntimeError else extras.place(e, folder))
    return card(name, rows, live)


def worded(name, folder, m, rows, row, live, reps):
    """One without Python. Nothing of it runs here, so this can be asked of somebody else's as well."""
    row("its steps are words, and it has no Python", True, f"{len(m['say'])} sentences, {len(m['steps'])} steps")
    if m.get("options"):
        idle = [k for k in m["options"] if k not in recipe.used(m)]
        row("its options are declared and used", not idle, "; ".join(f"no step has {{{k}}}" for k in idle) or ", ".join(m["options"]))
    have, own = taken()
    x = extras.load(practice.Host(), name, have)
    row("loads", True, f"{len(x.PROMPT.split())} words for the planner, and {len(x.recipe.sheet().split())} when it is meant")
    tries, plain = recipe.tries(m), lambda said: reflex.plain(said)
    others = {plain(s) for s in ORDINARY + [t["say"] for t in tries if not t.get("do")]}
    row("the sentences are not somebody else's", not (same := [s for s in m["say"] if plain(s) in others]), ", ".join(same))
    strange = sorted({str(t["do"]) for t in tries if t.get("do")} - x.DO)
    row("sentences to score it with", sum(bool(t.get("do")) for t in tries) >= 3 and sum(not t.get("do") for t in tries) >= 2 and not strange,
        f"{', '.join(strange)} is not its name" if strange else f"{len(tries)}, at least 3 that are its own (say counts) and 2 that are not ([[try]] with do = \"\")")
    x.close()
    if live and all(ok is not False for _, ok, _ in rows):
        row(*score(x, own, tries, reps))
    return card(name, rows, live)


def everyone():
    """Those that come with TerpPilot, each in a program of its own, so that none can lean on what another one loaded.
    Never one from data/addons: a check runs the add-on and its test, and that one may be a stranger's that nobody has read yet."""
    bad = []
    for name in sorted({p.parent.name for place in (OWN[0], EXAMPLES) for p in place.glob("*/addon.toml")}):
        r = subprocess.run([sys.executable, __file__, "check", "--shipped", "--", name], capture_output=True, text=True, encoding="utf-8", errors="replace")
        wrong = [x for x in r.stdout.split("\n###")[0].splitlines() if not x.startswith("PASS")]
        print("PASS" if not r.returncode else "FAIL", name, *("\n     " + x for x in wrong + r.stderr.splitlines() * bool(r.returncode)), flush=True)
        bad += [name] * bool(r.returncode)
    print(f"\n{', '.join(bad)} did not pass" if bad else "\nall of them hold")
    return not bad


def card(name, rows, live):
    """What belongs in the pull request, and what comes next."""
    good = all(ok for _, ok, _ in rows)
    print(f"\n### {name}\n\n| Check | | |\n|---|---|---|")
    for what, ok, more in rows:
        print(f"| {what} | {'later' if ok == 'later' else 'yes' if ok else '**not tried**' if ok is None else '**no**'} | {' '.join(more.split())[:200].replace('|', '/')} |")
    if not live:
        print("\nNot scored with a real planner yet: add --live.")
    if good and any((p / name).is_dir() for p in OWN):
        on = parts.read()["addons"].get("extra", [])
        if name not in on:
            print(f"\nThe user switches it on, in data/setup.toml (setup.example.toml is the pattern), then starts TerpPilot again:\n\n[addons]\nextra = {json.dumps(on + [name])}")
    return good


def score(x, own, tries, reps):
    """Does the planner choose it when it should, and leave it alone when it should not?"""
    import brain
    system = hosts.instructions({**own, x.name: x})          # by name, as in the program: some lines are only told when the part of that name is there
    right, wrong, total = 0, [], 0
    for _ in range(reps):
        b = brain.make("brain", system).warm('Warm up. Reply with {"do":"look"} only.')
        try:
            for t in tries:
                r = b.ask(f'Goal: {json.dumps(t["say"])}\n\nNo window is open in front.\nOpen windows:\n{{"window": 1, "app": "chrome.exe", "title": "New Tab"}}\nNow: Tuesday, June 09, 2026, 02:10 PM')
                read = steps.Steps()            # as TerpPilot reads it: a short "click 3" is a step too, and one that is badly written is no reason to break off
                step = next(iter(read.add(r["text"]) + read.end()), {})
                ok = step.get("do") == t["do"] if t["do"] else step.get("do") not in x.DO
                right, total = right + ok, total + 1
                if not ok:
                    wrong.append(f'"{t["say"]}" gave {step.get("do")}')
        finally:
            b.kill()
    return f"{parts.told()['brain']} chooses right", not wrong, f"{right}/{total}" + ("; " + "; ".join(dict.fromkeys(wrong)) if wrong else "")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["new", "try", "check"])
    p.add_argument("name")
    p.add_argument("words", nargs="*", help="for try: a sentence, or a step as key=value")
    p.add_argument("--like", default="", help="for new: which example to start from")
    p.add_argument("--kind", default="", choices=list(KINDS), help="for new: what it will do")
    p.add_argument("--live", action="store_true")
    p.add_argument("--reps", type=int, default=1)
    p.add_argument("--shipped", action="store_true", help="for check: never one from data/addons, also if it has the same name")
    a = p.parse_args()
    if a.shipped:
        extras.PLACES = (OWN[0], EXAMPLES)
    try:
        done = new(a.name, a.like, a.kind) if a.do == "new" else attempt(a.name, a.words) if a.do == "try" else everyone() if a.name == "all" else check(a.name, a.live, a.reps)
    except (extras.Bad, parts.Wrong) as e:
        sys.exit(str(e))
    sys.stdout.flush()
    sys.exit(0 if done in (None, True) else 1)
