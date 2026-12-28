"""Runs the lab's tests where there is no Windows, as far as that goes: for coding agents and people on Linux.

    python lab/elsewhere.py lab/choices_test.py plain     one test, or any script, with what it takes
    python lab/elsewhere.py all                           every test of lab/check.py, four at a time
    python lab/elsewhere.py all part 1/4                  a quarter of them, for whoever has little time for one command
    python lab/elsewhere.py all parts rules               only the tests with these names
    python lab/elsewhere.py all ... against FILE          what is worse than in the scores of an earlier run: --keep FILE writes them

Four things can come of it, and only the first is a pass:

    passed          it ran to its end, and nothing it asked for was missing
    failed          something is wrong, and it did not have to do with Windows
    needs Windows   it asked for something only Windows can do. Such a call raises "needs Windows: user32.X", and it is written down even when the program catches it: a test that went on after that has shown nothing
    timed out

A pass here is a good sign and no more: files, paths and programs are Linux' own. What counts is lab/check.py on Windows, which GitHub runs for every change.
lab/elsewhere/windows.py is what stands in. Exit code: 0 passed, 1 failed or timed out, 77 needs Windows.
"""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parent
TOP, STAND = LAB.parent, LAB / "elsewhere"
PASSED, FAILED, NEEDS, LATE = "passed", "failed", "needs Windows", "timed out"
CODES = {PASSED: 0, FAILED: 1, NEEDS: 77, LATE: 1}
ONLY = re.compile(r"has no attribute '(?:st_file_attributes|st_reparse_tag|winerror)'|name 'WindowsError' is not defined")          # what Python itself has on Windows alone, and what cannot be put into it
LINUX = {          # checks that cannot hold here, looked at one by one. A test in which any other one fails has failed
    "the file a title names": "paths with a drive letter",
    "saved under another name: the new file counts, not the old one": "paths with a drive letter",
    "nor beside a folder that is called like it and more": "paths with \\ in them",
    "I do not know in which folder x works": "paths with a drive letter",
    "a terminal in front: the project it stands in": "paths with a drive letter",
    "the file is held open: he is told, nothing breaks": "files that nobody else can touch while a program has them open",
    **dict.fromkeys(("and for longer: he hears it, and none is lost", "it names the notes when they could not follow", "and the ways it learned", "and for longer: nothing goes over it", "and for longer: the file and Windows' own list stay"),
                    "files that nobody else can touch while a program has them open"),
    "closed: whoever waits is told now": "sockets that wake whoever waits when they are closed",
}
BAD = re.compile(r"\s*(FAIL|BAD|WRONG)\b")


def surroundings(own, said):
    """What the test finds around it: a temp folder, settings and data of its own."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("TERPPILOT_", "ELSEWHERE_"))}
    return {**env, "TEMP": str(own), "TMP": str(own), "TMPDIR": str(own), "HOME": str(own), "TERPPILOT_SETUP": str(own / "none.toml"), "TERPPILOT_DATA": str(own / "data"), "TERPPILOT_LAB": own.parent.name, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": os.pathsep.join(filter(None, (str(STAND), env.get("PYTHONPATH")))), "ELSEWHERE_SAID": str(said), "ELSEWHERE_HOME": str(own)}


def held(text): n = len(re.findall(r"(?m)^\s*(?:PASS|ok|good)\b", text)); return f"{n} check{'s' * (n != 1)} held" if n else "nothing was wrong"


def wrong(text):
    """The checks that did not hold, without what changes from one time to the next."""
    return sorted({re.sub(r"0x[0-9a-f]+|\d+(\.\d+)?", "#", x.strip().partition("   ")[0])[:160] for x in text.splitlines() if BAD.match(x)})


def verdict(code, rows, text):
    """What came of it, and the first reason."""
    needed = [r for r in rows if r[0] == "needs"]; bad = [x.strip() for x in text.splitlines() if BAD.match(x)]
    if needed:
        ended = re.findall(r"needs Windows: ([^'\")\n]+)", text); at = next((r for r in needed if ended and r[1].startswith(ended[-1].strip())), needed[0])          # the one it stopped at says more than one that a thread came by
        then = "" if code == 0 and not bad else next((f"; then {x}" for x in bad if "needs Windows" not in x), "") if ended or bad else "".join(f"; then {x}" for x in text.split("\n")[-2:-1] if x)
        return NEEDS, f"{at[1]} ({at[2]})" + {0: "" if bad else f", and it went on without: {held(text)}", None: ", and then it did not end"}.get(code, "") + then
    perhaps = next((f"{r[1]} ({r[2]})" for r in rows if r[0] == "perhaps"), None)
    if code is None and perhaps and bad: return NEEDS, f"{perhaps}, it seems, and then it did not end: {bad[0]}"
    if code is None: return LATE, (f"{bad[0]}, and it stands " if bad else "") + "at " + next((f"{Path(at).name}:{n}" for at, n in re.findall(r'File "([^"]+)", line (\d+) in', text.rpartition("Current thread")[2]) if str(TOP) in at), "?")
    ends = [x.strip() for x in text.splitlines() if re.match(r"\w[\w.]*(Error|Exception|Exit|Interrupt|Expired|Trouble)\b", x)]; says = bad or (ends[-1:] if code else [])
    known = [next((why for name, why in LINUX.items() if name in x), None) for x in says]
    if says and all(known): return NEEDS, f"{known[0]}: {says[0]}"
    if (code or bad) and (hint := perhaps or (m := ONLY.search(text)) and m[0]): return NEEDS, f"{hint}, it seems: {(bad or text.splitlines()[-1:] or [''])[0]}"
    if code == 0 and not bad: return PASSED, next((x.strip() for x in text.splitlines() if re.match(r"\s*(SKIP|LOOK)\b", x)), "")          # what it left out, by its own words
    return FAILED, (bad or ends[-1:] or text.splitlines()[-1:] or [f"exit {code}"])[0]


def run(words, limit=None, show=False, folder=None):
    """One script: (what came of it, the first reason, seconds, what it printed, what it asked for)."""
    base = Path(tempfile.mkdtemp(prefix="elsewhere-", dir=folder)); own, said, start = base / "temp", base / "said.jsonl", time.perf_counter(); own.mkdir()          # beside its temp folder: a test may empty that
    try:
        with open(base / "printed.txt", "w+b") as printed:
            p = subprocess.Popen([sys.executable, *words], cwd=TOP, env=surroundings(own, said), stdin=None if show else subprocess.DEVNULL, stdout=None if show else printed, stderr=None if show else subprocess.STDOUT, start_new_session=not show)
            try: code = p.wait(limit)
            except subprocess.TimeoutExpired:
                code = None; p.send_signal(signal.SIGUSR1); time.sleep(.3)          # it says on which line it stands
            finally:
                if not show:          # it, and what it left running
                    try: os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    p.wait()
            printed.seek(0); text = printed.read().decode("utf-8", "replace")
        rows = [json.loads(x) for x in said.read_text("utf-8").splitlines()] if said.is_file() else []
        return *verdict(code, rows, text), time.perf_counter() - start, text, rows
    finally: shutil.rmtree(base, ignore_errors=True)


def one(words):
    what, why, seconds, _, rows = run(words, show=True); needed = Counter(r[1] for r in rows if r[0] == "needs"); told = Counter(r[1] for r in rows if r[0] == "told")
    print(f"\n{what}{': ' + why if why and what != PASSED else ''}, after {seconds:.1f} s", file=sys.stderr)
    if needed: print(f"asked Windows for: {', '.join(needed)}", file=sys.stderr)
    if told: print(f"was told of a PC with no window and an empty registry by: {', '.join(told)}", file=sys.stderr)
    return CODES[what]


def main(words):
    if os.name == "nt": print("This is Windows, so nothing has to stand in for it: python lab/check.py"); return 2
    if not words or words[0] in ("-h", "--help"): print(__doc__); return 2
    return one(words) if words[0] != "all" else every(words[1:])


def every(words):
    sys.path.insert(0, str(LAB)); import check
    take = lambda word: words.pop(words.index(word) + 1) if word in words[:-1] else None
    part, against, keep, limit = take("part"), take("against"), take("--keep"), float(take("--limit") or 150); loud = "-v" in words; names = [x for x in words if x not in ("part", "against", "--keep", "--limit", "-v")]
    if unknown := set(names) - set(map(check.name, check.TESTS)): print(f"There is no test called {', '.join(sorted(unknown))}. These are there: {', '.join(map(check.name, check.TESTS))}"); return 2
    picked = [t for t in check.TESTS if not names or check.name(t) in names]
    if part: n, of = map(int, part.split("/")); picked = picked[n - 1::of]
    folder, lock, scores = Path(tempfile.mkdtemp(prefix="elsewhere-all-")), threading.Lock(), {}

    def test(t):
        what, why, seconds, text, rows = run([str(LAB / t.split()[0]), *t.split()[1:]], limit, folder=folder)
        with lock:
            scores[t] = dict(what=what, why=why, wrong=wrong(text), needs=sorted({f"{r[1]} ({r[2]})" for r in rows if r[0] == "needs"})); print(f"{what:14}{t:58.58}{seconds:6.1f} s  {why[:200]}", flush=True)
            if loud and what != PASSED: print("\n".join("      " + x[:400] for x in text.splitlines()[-25:]), flush=True)
    try:
        with ThreadPoolExecutor(int(os.environ.get("CHECK_AT_ONCE") or 4)) as pool: list(pool.map(test, picked))
    finally: shutil.rmtree(folder, ignore_errors=True)
    if keep: Path(keep).write_text(json.dumps({**(json.loads(Path(keep).read_text("utf-8")) if Path(keep).is_file() else {}), **scores}, indent=1), "utf-8")
    n = Counter(x["what"] for x in scores.values()); print(f"\n{len(scores)} tests: " + ", ".join(f"{n[x]} {x}" for x in (PASSED, FAILED, NEEDS, LATE)))
    if went := [t for t, x in scores.items() if "went on without" in x["why"]]: print(f"{len(went)} of those that need Windows ran to their end, and nothing was wrong but that: {', '.join(map(check.name, went))}")
    if not against: return int(bool(n[FAILED] or n[LATE]))
    was, worse = json.loads(Path(against).read_text("utf-8")), []
    for t, x in scores.items():
        if t not in was: continue
        more = [r for r in x["wrong"] if r not in was[t]["wrong"]]
        if was[t]["what"] != x["what"] and (was[t]["what"] == PASSED or x["what"] in (FAILED, LATE)) or more: worse.append(t); print(f"WORSE  {t}: {was[t]['what']} before, {x['what']} now: {'; '.join(more)[:600] or x['why'][:300]}")
    print("nothing is worse than before" if not worse else f"{len(worse)} worse than before"); return int(bool(worse))


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
