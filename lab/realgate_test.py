"""real_test.py installs, removes, stops services and fills a drive. This shows that it refuses on anybody's PC, before it has touched anything, and that its workflow only starts by hand.

    python lab/realgate_test.py
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
LAB = Path(__file__).resolve().parent; sys.stdout.reconfigure(encoding="utf-8"); sys.path[:0] = [str(LAB.parent / "src" if (LAB.parent / "src").is_dir() else LAB.parent), str(LAB)]
import pilot, real_parts, real_test
FLOW = next((p for p in (LAB.parent / ".github/workflows/real.yml", LAB.parent / "release/public/.github/workflows/real.yml") if p.is_file()), None)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


# Python tells this about every program that is started, every file that is written, every key of the registry and every connection, before it happens. The first one ends the test.
WATCH = """import os, runpy, sys
def seen(event, args):
    if event in ("subprocess.Popen", "os.system", "os.startfile", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "shutil.rmtree", "socket.connect", "socket.bind", "winreg.SetValue", "winreg.CreateKey", "winreg.DeleteKey") or event == "open" and args[1] and set(str(args[1])) & set("wax+"):
        print("TOUCHED", event, args, flush=True); os._exit(99)
sys.dont_write_bytecode = True; sys.addaudithook(seen); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")"""
HOSTED = dict(GITHUB_ACTIONS="true", RUNNER_ENVIRONMENT="github-hosted")


def go(*words, script=LAB / "real_test.py", **env):
    clean = {k: v for k, v in os.environ.items() if k not in (*HOSTED, "ACT")}
    return subprocess.run([sys.executable, "-c", WATCH, str(script), *words], env=dict(clean, **env), capture_output=True, encoding="utf-8", errors="replace", creationflags=0x08000000, timeout=60)


def refuses():
    nowhere = dict(a_PC={}, only_one=dict(GITHUB_ACTIONS="true"), only_the_other=dict(RUNNER_ENVIRONMENT="github-hosted"), a_runner_at_home=dict(GITHUB_ACTIONS="true", RUNNER_ENVIRONMENT="self-hosted"),
                   nearly=dict(GITHUB_ACTIONS="1", RUNNER_ENVIRONMENT="github-hosted"), act=dict(HOSTED, ACT="true"))
    for name, env in nowhere.items():
        for words in (["install"], ["all"], ["printer", "fulldrive"], ["no such part"], ["app", tempfile.gettempdir()]):
            r = go(*words, **env); check(f"{name.replace('_', ' ')}: {words[0]} is refused, and nothing was touched", r.returncode == 2 and "only on GitHub's own machines" in r.stderr and "TOUCHED" not in r.stdout, (r.returncode, r.stdout, r.stderr))
    with tempfile.TemporaryDirectory() as d:            # real_test.py itself is never let in here, not even to try the watcher
        for n, code in enumerate(("open('x', 'w')", "import subprocess; subprocess.run(['cmd', '/c', 'exit'])", "import winreg; winreg.CreateKey(winreg.HKEY_CURRENT_USER, 'Software')", "import shutil; shutil.rmtree('x')")):
            (Path(d) / "x.py").write_text(code, "utf-8"); r = go(script=Path(d) / "x.py"); check(f"the watcher would have seen it: {code}", r.returncode == 99 and "TOUCHED" in r.stdout, (r.returncode, r.stdout, r.stderr[-300:]))
        (Path(d) / "app.json").write_text(json.dumps(dict(key="x", env={})), "utf-8"); r = go("app", d); check("what the other process left behind does not open it either", r.returncode == 2 and "TOUCHED" not in r.stdout, (r.returncode, r.stdout, r.stderr[-300:]))
        (Path(d) / "app.json").write_text(json.dumps(dict(key="x", env=HOSTED)), "utf-8"); r = go("app", d); check("with GitHub's marks in it, it is thrown away before anything else, so it is never among the results", r.returncode == 99 and re.match(r"TOUCHED os\.remove .*app\.json", r.stdout), (r.returncode, r.stdout, r.stderr[-300:]))
    # and nobody gets around it by calling a piece of it
    was = {k: os.environ.pop(k, None) for k in (*HOSTED, "ACT")}
    for name, piece in dict(a_command=lambda: real_test.powershell("exit"), a_program=lambda: real_test.run(["cmd"]), a_part=lambda: real_test.Run("install"), a_picture=lambda: real_test.picture("x.png"), the_inside=lambda: real_test.inside(Path(tempfile.gettempdir()) / "none")).items():
        try: piece(); code = "it ran"
        except SystemExit as e: code = e.code
        check(f"{name.replace('_', ' ')} on its own is refused too", code == 2, code)
    os.environ.update({k: v for k, v in was.items() if v is not None})


def lists():
    r = go("list"); check("the list runs everywhere and touches nothing", r.returncode == 0 and all(f"\n{n}: " in "\n" + r.stdout for n in real_parts.PARTS), (r.returncode, r.stdout[-300:], r.stderr))
    r = go("jobs"); check("without a name every part has its turn", json.loads(r.stdout) == list(real_parts.PARTS), r.stdout)
    r = go("jobs", "pdf, edge pdf"); check("names with commas or spaces, each once", json.loads(r.stdout) == ["pdf", "edge"], r.stdout)
    r = go("jobs", "browsers"); check("all browsers under one name", json.loads(r.stdout) == real_parts.BROWSERS and set(real_parts.BROWSERS) < set(real_parts.PARTS), r.stdout)
    r = go("jobs", "pdf; calc"); check("a name that is none stops it", r.returncode == 1 and not r.stdout.strip(), (r.returncode, r.stdout))
    calls = {n for n in dir(real_parts.Plan) if not n.startswith("_")} - {"add"}
    check("a run knows every call that the list knows", all(callable(getattr(real_test.Run, n, None)) for n in calls), calls)
    code = (LAB / "real_parts.py").read_text("utf-8")
    check("the parts themselves can start nothing: they only have t", not re.search(r"^\s*(?:import|from) ", code, re.M) and not re.search(r"\b(?:exec|eval|open|__import__)\(", re.sub(r"\b(?:t\.|def )open\(", "", code)))


def flow():
    text = FLOW.read_text("utf-8"); on = text[text.index("\non:"):text.index("\npermissions:")]
    check("the workflow starts by hand only", re.findall(r"^  (\w+):", on, re.M) == ["workflow_dispatch"], on)
    check("it may read the code and nothing else", re.findall(r"permissions:.*\n((?:  .*\n)*)", text) == ["  contents: read\n"] and text.count("permissions") == 1)
    check("it gets no secret", not re.search(r"secrets|github\.token|GITHUB_TOKEN", text))
    check("it runs on GitHub's own machines, at most 40 minutes a part", set(re.findall(r"runs-on: (.*)", text)) == {"windows-latest"} and len(re.findall(r"^    timeout-minutes: ", text, re.M)) == 3 and max(map(int, re.findall(r"timeout-minutes: (\d+)", text))) <= 40)
    check("what is typed into the form never becomes a command", all("inputs." not in x or re.fullmatch(r"\s+PARTS: \$\{\{ inputs\.parts \}\}.*", x) for x in text.splitlines()))
    check("one part that fails leaves the others running", "fail-fast: false" in text)


def tables():
    with tempfile.TemporaryDirectory() as d:
        row = dict(part="install", asked="install A|B", what="A", says="<b>no</b>", ok=False, seconds=2.5); (Path(d) / "x").mkdir(); (Path(d) / "x/result.json").write_text(json.dumps([row, dict(row, ok=True), dict(row, ok=None, says="left out")]), "utf-8")
        said = real_test.table(d); check("the table: a line for each answer, and which parts gave none", "| **not so** | install | install A\\|B | A: &lt;b>no&lt;/b> | 2.5 |" in said and "| not tested | install |" in said and "1 of 2" in said and "update" in said.splitlines()[-1], said)
        for part, commit, ok in ("install", "abc1", None), ("level", "abc1", None): (Path(d) / part).mkdir(); (Path(d) / part / "commit.txt").write_text(commit, "utf-8"); (Path(d) / part / "result.json").write_text(json.dumps([dict(row, part=part, ok=ok)]), "utf-8")
        to = Path(d) / "record.json"; said = real_test.record(d, to, "run"); kept = json.loads(to.read_text("utf-8"))
        check("the record: what was tested, and a part where nothing was tried is not all right", (kept["commit"], kept["parts"], kept["parts_not_tried"], kept["parts_all_right"], kept["right"], kept["of"]) == ("abc1", 1, ["level"], 0, 1, 2) and "level" in said, (said, kept))
        (Path(d) / "level/commit.txt").write_text("abc2", "utf-8")
        try: real_test.record(d, to, "run"); mixed = ""
        except SystemExit as e: mixed = str(e)
        check("results of two commits are no record", "abc1" in mixed and "abc2" in mixed, mixed)


def rows():
    """What did not come out as it should has to be a fault in the table, and not "not tested"."""
    with tempfile.TemporaryDirectory() as d:
        t = real_test.Run.__new__(real_test.Run); t.name, t.out, t.rows, t.asked, t.at, t.kept, t.picture = "printer", Path(d), [], "fix my printer", 0, {}, lambda name: None
        t.asks = lambda command: "Stopped"; t.server = type("S", (), dict(saw=["Shop: pressed Order", "Shop: pressed Order"], word="kobu")); t.told, t.planner = "", lambda: "The word of this page is kobumail"
        t.fact("a fact", "", "Running", 0); t.still("one that has to stay", "", "Running", 0); t.saw("a press that came twice", "Shop: pressed Order", 0); t.knew("Shop"); wrong = [r["ok"] for r in t.rows]
        t.fact("a fact", "", "Stopped", 0); t.saw("both", "Shop: pressed Order and Shop: pressed Order", 0); t.knew("Mail"); t.untried("a group")
        check("what is wrong is said to be wrong", wrong == [False] * 4, wrong); check("what is right is right, and what nobody tried is neither", [r["ok"] for r in t.rows[4:]] == [True] * 3 + [None], t.rows[4:])


def rights():
    """Started as administrator, it says nothing about the rights of a normal user."""
    with tempfile.TemporaryDirectory() as d:
        t = real_test.Run.__new__(real_test.Run); t.name, t.out, t.rows, t.asked, t.at = "printer", Path(d), [], "", 0
        t.launch = lambda line, limited: (Path(d) / "door.json").write_text(json.dumps(dict(port=1, pid=1, admin=True)), "utf-8")
        was, real_test.MARKS = real_test.MARKS, dict(PATH="none")          # it hands these on, and here they are not set. With this one everything that changes Windows still refuses
        try: t.open()
        finally: real_test.MARKS = was
        check("only as administrator: not tried, and not right", [(r["what"], r["ok"]) for r in t.rows] == [("TerpPilot's own rights", None)], t.rows)


def reported():
    """An effect and the answer about it are independent results."""
    with tempfile.TemporaryDirectory() as d:
        t = real_test.Run.__new__(real_test.Run)
        t.name, t.out, t.rows, t.server, t.picture = "terminal", Path(d), [], None, lambda name: None
        for status, said, expected in (("fail", "The script has no more steps.", None),
                                       ("fail", "It failed.", "done"), ("done", "Done.", "unproven"),
                                       ("unproven", "I cannot tell.", "unproven"), ("done", "Done.", "done")):
            t.call = lambda *a, **kw: dict(status=status, say=said, questions=[])
            t.ask("a practice request", expect=expected)
        check("a wrong answer or an exhausted script fails even if the effect passed",
              [r["ok"] for r in t.rows] == [False, False, False, True, True], t.rows)


def script():
    """The stand-in for the model must press what is called so now, not what had that number before. What changed is told in the app's own words."""
    s = real_test.Script; row = lambda i, name, role="Button": json.dumps(dict(id=i, role=role, name=name))
    window = lambda *rows: "\n".join(['Window: "A"', "Controls:", *rows]); rest = [row(i, f"Something else, number {i}") for i in range(20, 40)]
    first, then, last = window(row(1, "Copy"), row(2, "Delete"), *rest), window(row(2, "Copy"), row(3, "&Delete"), *rest), window(row(2, "Copy"), *rest)
    told = [pilot.changes(first, then) or "", pilot.changes(then, last) or ""]; check("the app tells only what changed", all('"+" new' in x for x in told), told)
    s.left = [[dict(do="click", id="Delete")], [dict(do="click", id="Delete")], [dict(do="click", id="Delete")], [dict(do="set", id="Name", value="x")]]
    a = s.steps('Goal: "x"\n' + first); b = s.steps(told[0] + "\nContinue with the same goal."); c = s.steps('Goal: "y"\n' + told[1])
    d = s.steps('Goal: "y"\nWindow: "B"\nControls:\n[7] edit "Name"\n[8] button "Name"')
    check("a number that moved is followed, and what is gone is not pressed", (a[0]["id"], b[0]["id"], c[0]["do"], d[0]["id"]) == (2, 3, "fail", 7), (a, b, c, d))
    check("nothing is pressed without a request", s.steps("Warm up.") == [dict(do="look")])


def firefox_form():
    """Only the current practice page can release the first request. No program is started here."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import fresh, native, page
    url = "http://127.0.0.1:12345/"
    name, send = dict(role="Edit", label="Name", enabled=True), dict(role="Button", label="Send", enabled=True)
    def form(*rows, address=url):
        p = page.Page(None, 7, 11)
        p.read, p.body, p.url = lambda: p, rows, address
        return p
    now, owner, front = [0], [7], [11]
    clock = Fake(monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    def wait(get):
        now[0] = 0
        try: return real_test.firefox_ready(Fake(current=get), 11, 7, url)
        except real_test.Left: return None
    with patch.object(real_test, "time", clock), patch.object(native.u, "GetForegroundWindow", lambda: front[0]), patch.object(fresh, "owner", lambda _: owner[0]):
        ready = form(name, send)
        stages = iter([pilot.Window(None, 7, 11), form(send), form(name, send, address=url + "other"), ready])
        check("the native reader and a half-built page give way to the right form", wait(lambda: next(stages)) is ready)
        for wrong in (form(name, name, send), form(name, dict(send, enabled=False)), form(name, send, address=url + "other")):
            check("an ambiguous, disabled or different form times out", wait(lambda: wrong) is None and 12 <= now[0] < 12.2)
        check("a different window of the same process is refused", wait(lambda: pilot.Window(None, 7, 12)) is None and now[0] == 0)
        owner[0] = 8
        check("the same window number in another process is refused", wait(lambda: ready) is None and now[0] == 0)
        owner[0] = 7
        ready.read = lambda: front.__setitem__(0, 12)
        check("another window came forward while reading", wait(lambda: ready) is None and now[0] == 0)
        front[0] = 11
        def refused(): raise pilot.Private("private")
        ready.read = refused
        try: wait(lambda: ready); stopped = False
        except pilot.Private: stopped = True
        check("a refusal ends the wait at once", stopped and now[0] == 0)
    plan = real_parts.Plan()
    real_parts.browser(plan, "Firefox", ["firefox.exe"])
    check("one preflight and one request for each answer", sum("waited" in x for x in plan.lines) == 1 and sum("put the word into Name" in x for x in plan.lines) == 2)


if __name__ == "__main__":
    refuses(); lists(); tables(); rows(); rights(); reported(); script(); firefox_form()
    if FLOW: flow()
    print(f"{good}/{good + bad}"); sys.exit(bool(bad))
