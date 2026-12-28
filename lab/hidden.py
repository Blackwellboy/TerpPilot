"""The tests that open windows, one after the other, each on a Windows desktop that nobody sees. lab/check.py leaves them out, see ELSEWHERE there.

    python lab/hidden.py                  which ones there are, and what each needs
    python lab/hidden.py carry drops      these two. One that fails gets a second try
    python lab/hidden.py looks            pictures of the bar in every state, for eyes: it checks nothing
    python lab/hidden.py jobs [name ...]  shared out over the machines, for .github/workflows/windows.yml

On your own PC nothing of it shows up, but it takes the better part of an hour and the PC is slower meanwhile. GitHub does it on machines of its own.
"""
import json, os, re, subprocess, sys, time

import check

SITES = {"diagram", "board", "strokes"}                 # these open excalidraw.com: a site that others may change at any time
THERE = {k for k, needs in check.ELSEWHERE.items() if ("hidden desktop" in needs or "Cua Driver" in needs) and not any(x in needs for x in ("speech", "voices", "Electron", "ffmpeg", "Claude", "clips")) and (check.LAB / f"{k}_test.py").is_file()} | SITES
LONG = {"chat": 8, "flow": 3, "drops": 3, "ordinary": 3, "teach": 3, "screenreader": 3, "bar": 3, "undo": 3, "day": 3, "digits": 3, "carry": 2, "card": 2, "sight": 2, "reader": 2, "guide": 2, "controls": 2, "deck": 2, "strokes": 2}          # minutes, about. The others take one
THERE.add("session_stop")          # the windowed session in sent_test.py, in addition to its ordinary checks
REAL = {"retouch": "boxes", "scrolls": "window", "windowing": "window", "digits": "window"}          # these try the words alone unless they are told to open windows
MACHINES, LIMIT = 12, 600
LOOKS = {"session_stop": ["sent_test.py", "session"],
         "session_chess": ["sent_test.py", "chess"],   # optional, a full game and a second one interrupted by Stop
         "looks": ["bar_looks.py", "1.5"],             # only when asked for
         "dictate": ["dictate_test.py", "edits"]}      # the boxes, without the speech model


def jobs(names):
    """[names, names, ...]: about the same time for each machine."""
    share = [[0, []] for _ in range(min(MACHINES, len(names)))]
    for n in sorted(names, key=lambda n: (-LONG.get(n, 1), n)):
        least = min(share, key=lambda s: s[0]); least[0] += LONG.get(n, 1); least[1].append(n)
    return [" ".join(s[1]) for s in share]


GITHUB = os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
TEMP = os.path.realpath(GITHUB and os.environ.get("RUNNER_TEMP") or os.environ.get("TEMP") or ".")          # GitHub's own is inside AppData, which is never tidied, and said with a short name, RUNNER~1


def about():
    """What it runs on: a small screen, a slow PC or another driver explains many a FAIL."""
    import ctypes
    sys.path[:0] = [str(check.SRC)]; import hands; u = ctypes.windll.user32
    if GITHUB: u.SystemParametersInfoW(0x1043, 0, 1, 2)         # Windows Server moves nothing smoothly. A PC at home does, and so the bar grows and shrinks another way
    try: h = hands.Hands("hidden"); h.close(); driver = h.version
    except OSError: driver = "none"
    return f"Cua Driver {driver}, screen {u.GetSystemMetrics(0)} x {u.GetSystemMetrics(1)}, {os.cpu_count()} processors, Python {sys.version.split()[0]}"


def once(name):
    """(is it good, the lines that say what is not, seconds)"""
    start = time.time()
    env = dict(os.environ, TERPPILOT_LAB="hidden", TEMP=TEMP, TMP=TEMP, PYTHONUNBUFFERED="1", LAB_STUCK="420")
    if name == "firefox":
        env["TERPPILOT_BROWSER"] = "firefox"        # also for aside.py, so it tracks the right test profile
    p = subprocess.Popen([sys.executable, str(check.LAB / "aside.py"), *[str(check.LAB / x) if x.endswith(".py") else x for x in LOOKS.get(name, [f"{name}_test.py"])], *REAL.get(name, "").split()], cwd=check.TOP, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    try:
        said, good = p.communicate(timeout=LIMIT)[0], p.returncode == 0
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); said, good = p.communicate()[0] + f"\nFAIL it was not over after {LIMIT} seconds", False
    lines = [x for x in said.splitlines() if x.strip()]
    if name == "firefox" and good:
        # A missing browser selection used to exit successfully after printing a usage hint.
        summary = next((line for line in lines if re.fullmatch(r"firefox: [1-9]\d* good, all of them", line.strip())), None)
        if not summary:
            return False, ["Firefox did not report any successful checks", *lines[-3:]], round(time.time() - start)
        print(summary, flush=True)
    bad = [x for x in lines if x.lstrip().startswith(("FAIL", "WRONG", "Traceback")) or "Error: " in x]
    stuck = [x for x in lines if x.startswith("  File ") and str(check.TOP.name) in x][-12:] if any("most recent call first" in x for x in lines) else []           # after four minutes: where it stood then
    return good, [] if good else bad[:12] + stuck + ["..."] + lines[-6:], round(time.time() - start)


def main(words):
    if words[:1] == ["jobs"]:
        print(json.dumps(jobs(words[1:] or sorted(THERE)))); return 0
    if not words:
        for n in sorted(THERE): print(f"{n:16}{'Chrome, Electron and a hidden desktop' if n == 'session_stop' else check.ELSEWHERE[n]}")
        return 0
    if odd := [n for n in words if n not in THERE and n not in LOOKS]:
        print(f"There is no {', '.join(odd)} here. These there are: {', '.join(sorted(THERE))}"); return 2
    failed, rows = [], []; print(about(), flush=True)
    for n in words:
        good, said, took = once(n); again = ""
        if not good:
            print(f"      {n}, first try:", *said, sep="\n      ", flush=True); good, said, took = once(n); again = " at the second try" if good else ""
        print(f"{'PASS' if good else 'FAIL'}  {n}{again}  {took} s", *([] if good else said), sep="\n      ", flush=True); rows.append(f"| {n} | {'good' + again if good else 'FAILED'} | {took} s |")
        if not good: failed.append(n)
    if at := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(at, "a", encoding="utf-8") as f: f.write("\n".join(["| test | | |", "|---|---|---|", *rows]) + "\n")
    print("failed: " + ", ".join(failed) if failed else "all good"); return int(bool(failed))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
