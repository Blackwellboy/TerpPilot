"""Everything that can be checked without a model, a sign-in, a microphone, a graphics card or a window. This is also what GitHub runs for every change.

    python lab/check.py               all of it, in under three minutes
    python lab/check.py quick         only reads the files: a few seconds
    python lab/check.py parts rules   only the tests with these names

Your own settings, history and temp folder are left alone, and nothing is opened, played or sent. A test that needs a Chrome is left out where there is none.
"""
import ast, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parent
TOP = LAB.parent
SRC = TOP / "src" if (TOP / "src").is_dir() else TOP
HIDE, CI = 0x08000000, bool(os.environ.get("GITHUB_ACTIONS"))
CHROME = any(Path(os.environ.get(v) or "none", "Google/Chrome/Application/chrome.exe").is_file() for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))

# The slowest first. Several run at once, so each has to keep to files of its own under the temp folder it is given.
TESTS = ["envelope_test.py", "soak_test.py net brain limit disk files sleep call lock ears over", "voice/rules.py talk", "voice/rules.py paint", "injection_test.py", "doors_test.py", "choices_test.py", "asks_test.py", "ends_test.py", "privacy_test.py", "tongue_test.py", "longtalk_test.py", "aloud_test.py", "bench_test.py", "listen_test.py plain", "rest_test.py words", "sheet_test.py startup", "habits_test.py words routines schedules files", "meetings_test.py", "agents_test.py", "deeds_test.py", "head_test.py", "pauses_test.py", "parts_test.py", "first_test.py",
         "tunes_test.py plain", "diffs_test.py",
         "instant_test.py", "narrate_test.py",
         "pulse_test.py plain",
         "interrupt_test.py", "told_test.py",
         "system_test.py clip", "fixit_test.py", "obs_test.py", "forget_test.py", "undo_test.py plain", "memory_test.py", "small_test.py", "outside_test.py rules", "waits_test.py", "rightplace_test.py", "workers_test.py gate", "pins_test.py", "tweaks_test.py", "kit_test.py", "agenda_test.py", "servers_test.py", "commands_test.py", "hello_test.py", "weather_test.py", "lists_test.py", "count_test.py", "alarms_test.py", "space_test.py",
         "going_test.py", "picture_test.py", "marks_test.py", "docs_test.py", "chords_test.py words", "papers_test.py", "check_test.py", "release_test.py", "dictate_test.py", "styles_test.py", "rewrite_test.py", "planner_test.py", "likely_test.py", "bell_test.py", "programs_test.py", "redpen_test.py", "skills_test.py", "gaming_test.py", "handover_test.py", "panel_test.py"]
STRICT = {"envelope", "waits", "rules", "asks", "ends", "injection", "doors", "privacy", "outside", "servers", "workers", "tongue", "skills"}            # who may do what, and what needs a yes: these get no second try
TESTS.append("wake_test.py")
TESTS.append("harms_test.py")
TESTS.append("icsdeep_test.py"); TESTS.append("stepsdeep_test.py"); TESTS.append("whendeep_test.py"); TESTS.append("users_route_test.py"); TESTS.append("users_timers_test.py"); TESTS.append("users_dictate_test.py")
TESTS.insert(9, "terminal_test.py"); STRICT.add("terminal")
TESTS.insert(9, "mailweb_test.py words")
TESTS.insert(9, "browsers_test.py"); STRICT.add("browsers")
TESTS.insert(9, "livetab_test.py"); STRICT.add("livetab")          # with "window" it opens a real Chrome
TESTS.insert(9, "sent_test.py"); STRICT.add("sent")
TESTS[9:9] = ["driver_test.py", "bin_test.py", "letters_test.py"]; STRICT |= {"driver", "bin", "letters"}          # what the hands are told when the driver under them has changed, and that nothing is deleted past the Recycle Bin
ELSEWHERE = {"diagram": "excalidraw.com in a Chrome", "draw": "Chrome and Cua Driver", "ears": "the speech model and clips from lab/voice/say.ps1", "flow": "Chrome and Cua Driver", "follow": "Chrome and a hidden desktop", "guide": "Claude Code, Chrome and Cua Driver", "guide_words": "Chrome, and a PC that is not busy",
             "media": "ffmpeg", "strokes": "excalidraw.com in a Chrome", "app": "a hidden desktop", "bar": "a hidden desktop", "panel_look": "a hidden desktop", "film": "a hidden desktop", "asks_real": "Chrome and a hidden desktop", "envelope_real": "Chrome and a hidden desktop", "yes": "Chrome and a hidden desktop", "tidy": "a hidden desktop",
             "across": "Chrome and a hidden desktop", "alarm_bar": "a hidden desktop", "gdocs": "Chrome and a hidden desktop", "bulk": "Chrome and a hidden desktop", "carry": "Chrome and a hidden desktop", "enter": "Chrome and a hidden desktop", "controls": "a hidden desktop", "electron": "Electron", "fresh": "Chrome and a hidden desktop",
             "long": "Chrome and a hidden desktop", "pickers": "Chrome and a hidden desktop", "proof": "Chrome and a hidden desktop", "reader": "Chrome and a hidden desktop", "right": "Chrome and a hidden desktop", "sight": "Chrome and a hidden desktop", "surf": "Chrome and a hidden desktop",
             "teach": "Chrome and a hidden desktop", "type": "a hidden desktop", "mouth": "a hidden desktop, the speech model and clips from lab/voice/say.ps1", "call": "a hidden desktop, the speech model and clips from lab/voice/say.ps1", "office": "a hidden desktop", "names": "the speech model", "turns": "two minutes of its own",
             "undo": "Chrome and a hidden desktop", "day": "Chrome and a hidden desktop",
             "install": "PowerShell and three minutes; the installer has a workflow of its own"}

TESTS.append("deck_test.py plain"); ELSEWHERE["deck"] = "Chrome and a hidden desktop"
ELSEWHERE["board"] = "excalidraw.com in a Chrome"
TESTS.insert(8, "speakers_test.py plain")
TESTS.append("spoken_test.py")
TESTS.insert(7, "inbox_test.py"); STRICT.add("inbox")
TESTS.insert(8, "hearsay_test.py"); STRICT.add("hearsay"); ELSEWHERE["hearsay_real"] = "the speech model, two Windows voices and a hidden desktop"
TESTS.insert(12, "chores_test.py"); STRICT.add("chores")
TESTS.insert(20, "java_test.py plain"); ELSEWHERE["tk"] = "a hidden desktop"

TESTS.append("start_test.py")
TESTS.insert(8, "mate_test.py"); TESTS.append("patience_test.py")          # not in the list above: every lane writes there
TESTS.append("react_test.py"); STRICT.add("react")

TESTS.append("held_test.py plain")
TESTS.append("realgate_test.py"); STRICT.add("realgate"); ELSEWHERE["real"] = "a Windows that is thrown away afterwards; it has a workflow of its own"
ELSEWHERE["mailweb"] = "Chrome and a hidden desktop"
PRIVATE = {"a path on somebody's PC": r"(?<![A-Za-z\\])[ABD-Zabd-z]:[\\/]{1,2}(?=\w)(?!folder)|(?i:[\\/]Users[\\/]+(?!Public\b|you\b|name\b)\w)|/home/\w|/mnt/\w",
           "a key": r"sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,}|hf_[A-Za-z0-9]{20,}|eyJ[\w-]{15,}\.[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE",
           "somebody's e-mail address": r"[\w.+-]+@(?!example\.|x\.com|users\.noreply|[\w.-]+\.(?:example|test|invalid)\b)[\w-]+\.[a-z]{2,}"}
TESTS.insert(8, "callers_test.py"); STRICT.add("callers")
TEXT = {".py", ".md", ".toml", ".json", ".js", ".cjs", ".mjs", ".html", ".css", ".ps1", ".cmd", ".yml", ".txt", ".svg", ".java", ""}
TESTS.append("gamefeed_test.py")
TESTS.insert(12, "oddpcs_test.py")
TESTS.insert(12, "breath_test.py"); ELSEWHERE["lastword"] = "the speech model, four of Windows' voices and two minutes of its own"
ELSEWHERE["card"] = "Chrome and a hidden desktop"
TESTS.insert(8, "access_test.py"); STRICT.add("access"); ELSEWHERE["screenreader"] = "a hidden desktop"
MISTAKES = "UndefinedName UndefinedLocal UndefinedExport ImportStarUsage DuplicateArgument IfTuple AssertTuple IsLiteral MultiValueRepeatedKeyLiteral RaiseNotImplemented ReturnOutsideFunction".split()
TESTS.append("meter_test.py")
TESTS.append("users_yes_test.py"); STRICT.add("users_yes")

TESTS.insert(3, "attacker_test.py"); STRICT.add("attacker"); ELSEWHERE["attacker_real"] = "Chrome and a hidden desktop"

TESTS.insert(20, "form_test.py")
TESTS.insert(20, "pdfform_test.py"); STRICT.add("pdfform")
TESTS.append("local_test.py")
ELSEWHERE["paint"] = "Paint itself, which only Windows 11 has; GitHub opens it there when the drawing has changed"
ELSEWHERE["explorer"] = "a File Explorer window; GitHub runs it as a step of its own"
TESTS.insert(21, "monitors_test.py")


TESTS.append("questions_test.py")       # a yes that comes too soon
TESTS.insert(1, "nearby_test.py")          # with "window" it clicks through the settings page in a Chrome
TESTS.append("alike_test.py"); ELSEWHERE["cover"] = "a hidden desktop"
TESTS.append("soundalike_test.py")


def name(test): return re.sub(r"_test$", "", Path(test.split()[0]).stem)


TESTS.insert(20, "onair_test.py words")


TESTS.append("ways_test.py")
TESTS.append("player_test.py"); ELSEWHERE["pill"] = ELSEWHERE["front"] = ELSEWHERE["boxes"] = "a hidden desktop"


def files(top=TOP):
    """What belongs to the project: what Git knows or would take, so nobody's data/ or .venv/ is looked at."""
    git = shutil.which("git") if (top / ".git").exists() else None
    r = git and subprocess.run([git, "-C", str(top), "ls-files", "-coz", "--exclude-standard"], capture_output=True, encoding="utf-8", creationflags=HIDE)
    if r and r.stdout: found = [top / x for x in r.stdout.split("\0") if x]
    else:               # no Git, or it refuses, as in a folder that belongs to somebody else: nothing read must not look like nothing wrong
        found = [p for p in top.rglob("*") if not {"data", ".venv", "node_modules", "__pycache__", ".git", "seen"} & set(p.relative_to(top).parts) and not p.name.startswith(".check-")]
    return sorted(p for p in set(found) if p.is_file())


TESTS.append("byname_test.py"); STRICT.add("byname")
TESTS.append("lesson_test.py"); STRICT.add("lesson")          # its page, desk and whole parts need Chrome and a hidden desktop
TESTS.append("ours_test.py"); STRICT.add("ours")


# ---- what is found by reading ----------------------------------------------------
def lint(path, text):
    """Only what is certainly wrong. An import that is there for its effect, or for another file, says so in a comment on its line."""
    from pyflakes import checker, messages as m
    try: tree = ast.parse(text)
    except SyntaxError as e: return [(e.lineno or 0, f"does not compile: {e.msg}")]
    lines, out = text.splitlines(), []
    for x in checker.Checker(tree, str(path)).messages:
        said = x.message % x.message_args
        if isinstance(x, m.UnusedImport):
            if "#" in lines[x.lineno - 1] or x.message_args[0].startswith("here.") or "agent_connect" in path.parts: continue         # the last one is taken over whole from a project of its own
        elif isinstance(x, m.RedefinedWhileUnused):         # two functions of one name: the first can never run
            if not re.match(r"\s*(async )?def |\s*class ", lines[x.message_args[1] - 1]): continue
        elif type(x).__name__ not in MISTAKES: continue
        out.append((x.lineno, said))
    had = {}            # two branches that each needed a name: after the merge the second takes the place of the first everywhere, and nothing says so
    for x in tree.body:
        for name in {n.id for t in getattr(x, "targets", []) for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id.isupper() and len(n.id) > 1}:
            if name in had and not any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(x.value)): out.append((x.lineno, f"'{name}' is already something else since line {had[name]}"))
            had.setdefault(name, x.lineno)
    for c in [x for x in ast.walk(tree) if isinstance(x, ast.ClassDef)]:                 # self.name = ... takes the place of a method of that name, and calling it breaks only when it comes to that
        methods = {x.name for x in c.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and not x.decorator_list}
        out += [(x.lineno, f"self.{x.attr} is a method of {c.name}, and this puts something else there") for x in ast.walk(c)
                if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name) and x.value.id == "self" and x.attr in methods]
    return out


def private(path, text, public=True):
    """What must not be in a public repository. Says where and what kind, never the thing itself: a log is public too."""
    if not public or path.name == "LICENSE" or "licences" in path.parts: return []
    return [(n, kind) for n, line in enumerate(text.splitlines(), 1) for kind, r in PRIVATE.items() if re.search(r, line)]


def scripts(path, text):
    """The JavaScript in a file: (first line, ending, code)."""
    if path.suffix != ".html": return [(1, path.suffix, text)]
    return [(text[:x.start(2)].count("\n") + 1, ".mjs" if "module" in x[1] else ".js", x[2]) for x in re.finditer(r"<script\b([^>]*)>(.*?)</script>", text, re.S | re.I)
            if x[2].strip() and "src=" not in x[1] and not re.search(r"type=[\"']?(?!module|text/javascript)", x[1])]


TESTS.append("digits_test.py")


def javascript(job):
    """Node reads it and runs nothing. One slip here is an empty window for everybody."""
    (first, kind, code), at = job
    at = at.with_suffix(kind); at.write_text(code, "utf-8")
    r = subprocess.run(["node", "--check", str(at)], capture_output=True, encoding="utf-8", errors="replace", creationflags=HIDE)
    if not r.returncode: return None
    line = re.search(r":(\d+)\n", r.stderr); why = re.search(r"^\w*Error: .*", r.stderr, re.M)
    return first + int(line[1]) - 1 if line else first, "does not compile: " + (why[0] if why else r.stderr[-200:])


POWERSHELL = r"""foreach ($f in $input) { $bad = $null; [void][Management.Automation.Language.Parser]::ParseFile($f, [ref]$null, [ref]$bad)
foreach ($b in $bad) { "$f|$($b.Extent.StartLineNumber)|$($b.Message -replace '\s+', ' ')" } }"""


def read(paths, tmp, top=TOP, public=SRC != TOP):
    """Every mistake in these files: (file, line, what)."""
    bad, js, ps = [], [], []
    for p in paths:
        if p.suffix not in TEXT: continue
        try: text = p.read_text("utf-8-sig")
        except UnicodeDecodeError: bad.append((p, 0, "is not UTF-8")); continue
        got = private(p.relative_to(top), text, public)
        if p.suffix == ".py": got += lint(p, text)
        if p.suffix in (".json", ".toml"):
            try: (json if p.suffix == ".json" else tomllib).loads(text)
            except ValueError as e: got.append((0, f"cannot be read: {e}"))
        if p.suffix in (".js", ".cjs", ".mjs", ".html"): js += [(p, x) for x in scripts(p, text)]
        if p.suffix == ".ps1": ps.append(str(p))
        bad += [(p, *x) for x in got]
    if js and shutil.which("node"):
        with ThreadPoolExecutor(8) as pool:
            found = pool.map(javascript, [(x, tmp / f"js{n}") for n, (_, x) in enumerate(js)])
            bad += [(p, *x) for (p, _), x in zip(js, found) if x]
    elif js: print("LOOK  no Node.js here, so the windows' JavaScript was not read")
    if ps:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", POWERSHELL], input="\n".join(ps), capture_output=True, encoding="utf-8", errors="replace", creationflags=HIDE)
        rows = [x.split("|", 2) for x in r.stdout.splitlines() if x.count("|") > 1]
        bad += [(Path(f), int(n), "does not compile: " + why) for f, n, why in rows]
        if r.returncode or r.stderr.strip(): bad.append((Path(ps[0]), 0, "PowerShell could not look at the scripts: " + r.stderr.strip()[:300]))
    return bad


# ---- the tests ---------------------------------------------------------------------
GOING = set()
TESTS.append("oneword_test.py")
TESTS += ["launch_test.py", "sight_test.py rules", "strokes_test.py rules"]
TESTS.append("idle_test.py")
TESTS += ["been_test.py", "scribe_test.py", "truth_test.py"]


def end(p): subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=HIDE); p.wait()


def run(test, tmp, limit=170):
    """One test in a temp folder of its own: (exit code, seconds, what it printed)."""
    own = Path(tempfile.mkdtemp(prefix=name(test) + "-", dir=tmp)); env = {k: v for k, v in os.environ.items() if not k.startswith(("TERPPILOT_", "TERPPILOT_"))}
    env.update(TEMP=str(own), TMP=str(own), TERPPILOT_SETUP=str(own / "none.toml"), TERPPILOT_DATA=str(own / "data"), PYTHONUTF8="1", PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
    # One that hangs says where: Python loads this file by itself, and shortly before the time is up it prints the line every thread stands on
    (own / "late").mkdir(); (own / "late/sitecustomize.py").write_text(f"import contextlib, faulthandler\nwith contextlib.suppress(Exception): faulthandler.dump_traceback_later({max(limit - 5, 1)})\n", "utf-8")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(own / "late"), env.get("PYTHONPATH"))))
    start = time.perf_counter()
    with open(own / "said.txt", "w+b") as said:
        p = subprocess.Popen([sys.executable, str(LAB / test.split()[0]), *test.split()[1:]], cwd=TOP, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, creationflags=HIDE); GOING.add(p)
        try: code = p.wait(limit)
        except subprocess.TimeoutExpired: end(p); code = f"not done after {limit} s"
        except KeyboardInterrupt: end(p); raise
        finally: GOING.discard(p)
        said.seek(0); return code, time.perf_counter() - start, said.read().decode("utf-8", "replace")


def failures(text):
    """The lines that say what went wrong, or the end of it when it broke off."""
    rows = [x for x in text.splitlines() if re.match(r"\s*(FAIL|BAD|WRONG)\b", x)]
    return "\n".join("      " + x[:500] for x in rows or (text[text.index("Timeout ("):].splitlines()[:160] if "Timeout (" in text else text.splitlines()[-25:]))


def say(good, test, seconds, more=""):
    print(f"{'PASS' if good else 'FAIL'}  {test:58}{seconds:6.1f} s{more}", flush=True)


def tests(picked, tmp):
    """Runs them side by side. One that fails because the PC was busy passes when it is alone; one that found a mistake does not. Both are told."""
    lock, stopped, again, bad = threading.Lock(), threading.Event(), [], []
    def one(test):
        code, seconds, text = run(test, tmp)
        if stopped.is_set(): return
        with lock:
            if code == 0: return say(True, test, seconds)
            if name(test) in STRICT: bad.append(test); say(False, test, seconds, f"   exit {code}"); print(failures(text), flush=True)
            else: again.append((test, code, text)); print(f"      {test} did not pass and gets a second try, alone", flush=True)
    with ThreadPoolExecutor(int(os.environ.get("CHECK_AT_ONCE") or min(4, os.cpu_count() or 2))) as pool:
        jobs = [pool.submit(one, t) for t in picked]
        try:
            while not all(j.done() for j in jobs): time.sleep(.05)         # Ctrl+C gets through here, and not while Windows waits for a thread
        except KeyboardInterrupt:
            stopped.set(); pool.shutdown(wait=False, cancel_futures=True)
            for p in list(GOING): end(p)
            raise
        for j in jobs: j.result()
    for test, code, text in again:
        second, seconds, more = run(test, tmp)
        say(second == 0, test, seconds, "   at the second try. The first said:" if second == 0 else f"   exit {second}, twice"); print(failures(text if second == 0 else more), flush=True)
        if second: bad.append(test)
        elif CI: print(f"::warning title=Not steady::{test} passed only at the second try")
    return bad


def main(words):
    start, quick = time.perf_counter(), words == ["quick"]
    unknown = set(words) - {"quick"} - {name(t) for t in TESTS}
    if unknown or quick != ("quick" in words): print(f"There is no test called {', '.join(sorted(unknown)) or 'quick beside others'}. These run here: {', '.join(map(name, TESTS))}"); return 2
    if missing := [m for m in ("pyflakes", "aiohttp", "playwright") if not importlib.util.find_spec(m)]:
        print(f"{', '.join(missing)} is missing. Once: {sys.executable} -m pip install -r lab/requirements.txt"); return 2
    tmp = Path(tempfile.mkdtemp(prefix=".check-", dir=TOP)); (tmp / ".gitignore").write_text("*\n", "utf-8"); bad, failed = [], []      # next to the project: workers.py keeps out of AppData, where the usual one is
    try:
        if quick or not words:
            paths = files(); bad = read(paths, tmp); say(not bad, f"{len(paths)} files read", time.perf_counter() - start)
            for p, line, what in bad:
                at = p.relative_to(TOP).as_posix(); print(f"      {at}:{line}  {what}")
                if CI: print(f"::error file={at},line={max(line, 1)}::{what}")
            for n in sorted({p.name[:-8] for p in LAB.glob("*_test.py")} - set(map(name, TESTS)) - set(ELSEWHERE)): print(f"LOOK  nothing runs lab/{n}_test.py. Put it on one of the two lists in lab/check.py")
        if not quick:
            subprocess.run([sys.executable, "-c", "import comtypes.client as c; c.GetModule('UIAutomationCore.dll')"], capture_output=True, creationflags=HIDE)      # written once per PC; two tests that write it at once spoil it
            picked = [t for t in TESTS if not words or name(t) in words]
            if not CHROME and "sheet_test.py startup" in picked: picked.remove("sheet_test.py startup"); print("LOOK  no Chrome here, so lab/sheet_test.py was left out")
            if not shutil.which("node") and "mate_test.py" in picked: picked.remove("mate_test.py"); print("LOOK  no Node.js here, so lab/mate_test.py was left out")
            if CI and "bell_test.py" in picked: picked.remove("bell_test.py"); print("LOOK  nobody has tried yet whether Windows keeps timers for programs on GitHub's machines, so lab/bell_test.py was left out")
            failed = tests(picked, tmp)
    except KeyboardInterrupt: print("stopped"); return 130
    finally:
        for _ in range(20):         # a program that is just ending may still hold a file
            shutil.rmtree(tmp, ignore_errors=True)
            if not tmp.exists(): break
            time.sleep(.25)
    print(f"{'all good' if not bad and not failed else f'{len(bad)} mistakes in the files, {len(failed)} tests failed: ' + ', '.join(map(name, failed))}, after {time.perf_counter() - start:.0f} s", flush=True)
    return int(bool(bad or failed))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
