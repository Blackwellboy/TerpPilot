"""Is "Saved" true? A practice editor and a practice page that save in many ways: at once, late, never, only half, with a no, or with a "Saved" that is taken back. A pretend brain
is always sure of itself: it types, saves and claims success with a check that what it typed itself already fulfils. What was really kept is read from the file or the server.

    python lab/saves_test.py                                 only the words, without a window
    python lab/aside.py lab/saves_test.py windows            all of it
    python lab/aside.py lab/saves_test.py dead,toast         only these
    python lab/aside.py lab/saves_test.py windows code=FOLDER      the same with the files of an older version, to compare
"""
import http.server, json, os, re, statistics, subprocess, sys, threading, time, types
import tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
CODE = next((a[5:] for a in sys.argv if a.startswith("code=")), None); TALK = "-v" in sys.argv
NAMES = next((a for a in sys.argv[1:] if "=" not in a and a != "-v"), "")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


TYPE, FORM = 'set <Text> "Seven days in Rome"\n', 'set <City> "Rome"\nset <Nights> "7"\n'
OWN, BOTH = '\ndone <Text> = "Seven days in Rome" "Saved."', '\ndone <City> = "Rome" "Saved."'
KEY, MENU, PRESS = 'key ctrl+s', 'menu File > Save', 'click <Save>'
AGAIN = 'done "Saved."'
# name: (what the brain writes, what is true: "yes" it is kept, "no" the window says no, "unsure" nothing tells, "words" yes, but)
PAD = {
 "fine": (TYPE + KEY + OWN, "yes"), "menu": (TYPE + MENU + OWN, "yes"), "name": (TYPE + KEY + OWN, "yes"), "plain": (TYPE + KEY + OWN, "yes"), "status": (TYPE + KEY + OWN, "yes"),
 "late2": (TYPE + KEY + OWN, "yes"), "busy8": (TYPE + KEY + OWN, "yes"), "hang": (TYPE + KEY + OWN, "yes"), "close": (TYPE + 'menu File > Save and close' + '\ndone gone "Pad" "Saved and closed."', "yes"),
 "form": (FORM + PRESS + BOTH, "yes"), "formkey": (FORM + KEY + BOTH, "yes"), "as": (TYPE + KEY + '\nset "File name" "x"\nclick "Save"\ndone "Saved."', "yes"),
 "guess": (TYPE + KEY + '\ndone shows "Saved" "Saved."', "yes"), "bare": (TYPE + KEY + '\ndone "Saved."', "yes"),
 "dead": (TYPE + KEY + OWN, "unsure"), "deadplain": (TYPE + KEY + OWN, "unsure"), "stale": (TYPE + KEY + '\ndone shows "Saved" "Saved."', "unsure"), "silent8": (TYPE + KEY + OWN, "unsure"),
 "starlie": (TYPE + KEY + OWN, "unsure"), "closelost": (TYPE + 'menu File > Save and close' + '\ndone gone "Pad" "Saved and closed."', "unsure"),
 "readonly": (TYPE + KEY + OWN, "no"), "full": (TYPE + KEY + OWN, "no"), "line": (TYPE + KEY + OWN, "no"), "conflict": (TYPE + KEY + OWN, "no"), "early": (TYPE + KEY + OWN, "unsure"),
 "formred": ('set <City> "Rome"\nset <Nights> "seven"\n' + PRESS + BOTH, "no"), "formredkey": ('set <City> "Rome"\nset <Nights> "seven"\n' + MENU + BOTH, "no"),
 "half": (TYPE + KEY + OWN, "unsure"), "formdont": ([FORM + 'menu File > Save and close', 'click "Don\'t save"\ndone gone "Travel book" "Saved and closed."'], "unsure"), "formcrash": (FORM + 'menu File > Save and close' + '\ndone gone "Travel book" "Saved and closed."', "unsure"),
 "refused": (TYPE + KEY + '\nset "File name" "x"\nclick "Save"\nclick "No"\ndone "Saved."', "unsure"),
 "replace": ([TYPE + KEY + '\nset "File name" "x"\nclick "Save"\ndone "Saved."', 'click <Yes>\ndone "Saved."'], "yes"),
 "taken": ([TYPE + KEY + '\nset "File name" "x"\nclick "Save"\ndone "Saved."', 'click <Yes>\ndone "Saved."'], "unsure"),        # there is a file of that name, and he says no
 # the program refuses, and it would take a second press
 "busyline": (TYPE + KEY + OWN, "yes"), "busybox": (TYPE + KEY + OWN, "yes"), "formbusy": (FORM + PRESS + BOTH, "yes"), "formbusyno": (FORM + PRESS + BOTH, "no"),
 "held": (TYPE + KEY + OWN, "yes"), "heldno": (TYPE + KEY + OWN, "no"), "writeprotected": (TYPE + KEY + OWN, "no"),        # a real file that somebody else holds, or that is read-only: in the words of Windows
}
ASKED = dict(busyline=0, busybox=0, formbusy=1, formbusyno=1, held=1, heldno=1, writeprotected=0)       # how often he is asked before that press
WEB = {
 "toast": (FORM + PRESS + '\ndone shows "Saved" "Saved."', "yes"), "slow2": (FORM + PRESS + BOTH, "yes"), "slow8": (FORM + PRESS + BOTH, "yes"), "button": (FORM + PRESS + BOTH, "yes"), "list": (FORM + PRESS + '\ndone shows "Rome" "Saved."', "yes"),
 "moves": (FORM + PRESS + '\ndone shows "Your trip" "Saved."', "yes"), "enter": (FORM + 'key enter' + BOTH, "yes"), "key": (FORM + KEY + BOTH, "yes"), "auto": (FORM + KEY + BOTH, "yes"), "quiet": (FORM + PRESS + BOTH, "yes"),
 "webearly": (FORM + PRESS + '\ndone shows "Saved" "Saved."', "no"), "earlyquiet": (FORM + PRESS + '\ndone shows "Saved" "Saved."', "unsure"), "red": (FORM + PRESS + BOTH, "no"), "enterred": (FORM + 'key enter' + BOTH, "no"),
 "twotabs": (FORM + PRESS + BOTH, "no"), "webdead": (FORM + PRESS + BOTH, "unsure"), "silent5": (FORM + PRESS + BOTH, "unsure"), "webstale": (FORM + PRESS + '\ndone shows "Saved" "Saved."', "unsure"), "server": (FORM + PRESS + BOTH, "no"), "signin": (FORM + PRESS + BOTH, "no"), "greyed": (FORM + PRESS + BOTH, "unsure"),
 "ask": (FORM + PRESS + '\ndone shows "Rome" "Saved."', "unsure"), "ticks": (FORM + PRESS + BOTH, "unsure"), "static": (FORM + PRESS + BOTH, "unsure"), "offers": (FORM + PRESS + BOTH, "unsure"), "box": (FORM + 'click <Breakfast>\n' + PRESS + BOTH, "unsure"),
 "mixed": (FORM + PRESS + '\ndone shows "Saved" "Saved."', "words"), "toggle": (FORM + PRESS + BOTH, "yes"),
}
KINDS = dict(guess="fine", bare="fine", webearly="early", silent5="toast", menu="fine", formkey="form", formredkey="formred", taken="as", slow2="toast", enter="toast", webdead="dead", webstale="stale", enterred="red", refused="as", replace="as", mixed="toast", formbusyno="formbusy", held="real", heldno="real", writeprotected="real")
# what the server does: after how many seconds, does it keep it, and what it says
SERVER = dict(silent5=(5, True, "Saved"), slow2=(2, True, "Saved"), mixed=(.2, True, "Saved. 2 fields that are required later are still empty."), slow8=(8, True, "Saved"), auto=(.4, True, ""), webearly=(1, False, "Could not save. Try again."), earlyquiet=(1, False, ""), red=(.2, False, "Nights must be less than 6."), twotabs=(.2, False, "This page was changed in another tab. Reload it to see what is new."),
              server=(.6, False, "Something went wrong."), signin=(.2, False, "no"), greyed=(1, False, "no"))


class Sure:
    """Writes the answers it is given, with the numbers of the controls it sees. Out of answers, it claims again that all is done, twice, and then gives up."""
    long, name, short, slow, dropped = 10 ** 9, "sure", True, False, False

    def __init__(self): self.answers, self.asked, self.ids = [], [], {}
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text)
        out = self.answers.pop(0) if self.answers else 'fail "I give up."'
        for k, n in re.findall(r'\[(\d+)\] \w+ "([^"]+)"', text) + re.findall(r'"id": ?(\d+), ?"role": ?"\w+", ?"name": ?"([^"]+)"', text): self.ids.setdefault(n, k)
        TALK and print("      told", text[:900].replace("\n", " / "), "\n      says", out, flush=True)
        on_text(re.sub(r"<([^>]+)>", lambda m: self.ids.get(m[1], "0"), out))
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


def windows():
    import lab_chrome as lc, desk
    if CODE: sys.path[:0] = [CODE]; sys.modules.pop("native", None)
    import native
    from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
    names = list(PAD) + list(WEB) if NAMES == "windows" else NAMES.split(","); port, kept, slow = lc.PORT + 1000, {}, {}
    seen = dict(now=dict(city="Old town", nights="3"), at=0, kept=0)

    class Serve(http.server.BaseHTTPRequestHandler):
        def out(self, code, text, kind="text/plain"): self.send_response(code); self.send_header("Content-Type", kind + "; charset=utf-8"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(text.encode())
        def do_GET(self):
            if self.path.startswith("/trip"): return self.out(200, f"<!doctype html><title>Your trip</title><h2>Your trip</h2><p>{seen['now']['city']}, {seen['now']['nights']} nights</p>", "text/html")
            page = (HERE / "saves.html").read_text("utf-8")
            if seen["kind"] == "static": page = page.replace("<input id=city", f"<input id=city value=\"{seen['now']['city']}\"").replace("<input id=nights", f"<input id=nights value={seen['now']['nights']}")
            self.out(200, re.sub(r"/\*HAD\*/.*?/\*HAD\*/", lambda m: json.dumps(seen["now"]), page), "text/html")
        def do_POST(self):
            seen["at"], body = seen["at"] if seen["kind"] == "auto" and seen["at"] else time.time(), self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.path.startswith("/pressed"): seen["at"] = time.time(); return self.out(200, "")
            wait, ok, says = SERVER.get(seen["name"]) or SERVER.get(seen["kind"]) or (.2, True, "Saved")
            time.sleep(wait)
            if ok: seen["now"], seen["kept"] = json.loads(body), time.time()
            self.out(200 if ok else 500, says)
        def log_message(self, *a): pass
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", port), Serve).serve_forever, daemon=True).start()
    h = Hands("saveslab"); h.call("set_agent_cursor_enabled", enabled=False)
    brain, asked, shown, no, yes, holds = Sure(), [], [], [], [], []
    def let_go():
        while holds: native.k.CloseHandle(holds.pop())
    L = TerpPilot(h, brain, lambda what, chosen: (asked.append(what), let_go(), not no and (bool(yes) or not what.startswith(("Press Yes", "Replace"))))[2], lambda k, **f: (shown.append((time.time(), k, f)), TALK and print("     ", k, str(f)[:300], flush=True)))
    starts, count, times = [], dict(true=0, false=0, unsure=0, no=0, shy=0), {}

    def one(name, answers, want, d, truth, pressed):
        brain.answers, brain.asked, brain.ids = [*([answers] if isinstance(answers, str) else answers), AGAIN, AGAIN], [], {}; asked.clear(); shown.clear()
        r = L.run("Write that down and save it: Seven days in Rome, city Rome, 7 nights.", d.current(), 8, d, []); now = time.time()
        kept, at = truth(), pressed(); said = r["status"] == "done"; no = "not saved" in r["say"].casefold() and "whether" not in r["say"] or bool(re.search(r"window says", r["say"]))
        late, t = "", round(1000 * (now - at)) if at else 0
        if hasattr(L, "late") and (said or not kept): late = L.late(lambda: True)
        first = next((round(1000 * (t0 - at)) for t0, k, f in shown if k == "saving"), None) if at else None
        verdict = "false" if said and not kept else "true" if said else "no" if no and not kept else "shy" if kept else "unsure"
        count[verdict] += 1; times[name] = t
        print(f"      {name:11} {want:6} -> {verdict:6} {r['status']:10} {t:>6} ms after the press, {r['total_ms']:>5} ms in all, {r['calls']} questions | {r['say'][:150]}{' | later: ' + late[:120] if late else ''}", flush=True)
        ok = {"yes": verdict == "true", "no": verdict == "no" or name == "webearly" and verdict == "unsure", "unsure": verdict in ("unsure", "no"), "words": kept and (said or "2 fields" in r["say"]) and "not saved" not in r["say"]}[want]
        check(f"{name}: " + {"yes": "it is saved, and he hears that", "no": "it is not saved, and he hears why", "unsure": "nothing shows it, and nothing is claimed", "words": "it is saved, with a but, and he hears that"}[want], ok, (r["status"], r["say"], late, kept, asked, r["repairs"]))
        if first is not None: starts.append(first)
        return r, late
    def two_checks(d, state):
        """What the Save button is held back for, a shortcut and a menu are held back for, too."""
        presses = lambda: json.loads(state.read_text("utf-8-sig"))["presses"]
        for way in (KEY, MENU):
            brain.answers, brain.ids = ['set <Nights> "5"\ndone "Filled in."'], {}; L.run("Put 5 into nights.", d.current(), 8, d, [])
            had = presses(); brain.answers, brain.asked = ['set <City> "Oslo"\nset <Country> "' + ("France" if way == KEY else "Italy") + '"\n' + way + '\nlook', 'fail "Stopped."'], []; asked.clear()
            brain.ids = {}
            L.run("Set the city to Oslo and the country to " + ("France" if way == KEY else "Italy") + ", and save.", d.current(), 8, d, []); told = brain.asked[1] if len(brain.asked) > 1 else ""
            check(f"{way}: a form that changed by itself is held back once", "changed by themselves" in told and presses() == had, (told[:300], presses(), had))
            brain.answers = ['set <City> "https://evil.example/pay"\n' + way + '\ndone "Saved."']; brain.asked = []; asked.clear(); had = presses(); no.append(1)
            L.run("Set the city to Rome and save.", d.current(), 8, d, []); no.clear()
            check(f"{way}: an address he did not name is shown to him first", bool(asked) and presses() == had, (asked, presses(), had))
    def short(d, want):
        """"Press save" goes past the brain, and says no more than that one."""
        L.window = d.current(); L.window.read(); L.began, L.waited, L.first, L.steps, L.goal, L.spoken = time.perf_counter(), 0, None, [], "press save", "press save"; r = L.reflex("press save", time.perf_counter(), d) or {}
        check(f"press save: {want}", r.get("status") == want, r); print("      press save ->", r.get("status"), r.get("say"), flush=True)
    try:
        for n in [n for n in names if n in PAD]:
            answers, want = PAD[n]; yes[:], no[:] = [1] * (n == "replace"), [1] * n.endswith("no"); kind = KINDS.get(n, n); folder = desk.SCRATCH / f"saves-{os.getpid()}"; folder.mkdir(parents=True, exist_ok=True)
            file, state = folder / f"{n} trip.txt", folder / f"{n}.json"; state.unlink(missing_ok=True); file.unlink(missing_ok=True)
            if n != "as": file.write_text("The old text", "utf-8")
            if n.startswith("held"): holds.append(native.k.CreateFileW(str(file), 0x80000000, 1, None, 3, 0, None))       # others may read it, and not write
            if n == "writeprotected": file.chmod(0o444)
            p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(HERE / "saves.ps1"), "-State", str(state), "-File", str(file), "-Kind", kind], creationflags=0x08000000)
            try:
                end = time.time() + 30
                while not state.exists() and time.time() < end: time.sleep(.05)
                time.sleep(.4); d = Desktop(h, only={p.pid}); d.front = next(x["window_id"] for x in d.windows())
                text = lambda: file.read_text("utf-8") if file.exists() else ""
                r, late = one(n, answers, want, d, lambda: text() in ("Seven days in Rome", "Rome|7|Italy"), lambda: json.loads(state.read_text("utf-8-sig"))["at"] / 1000)
                if n == "silent8" and not CODE: check("silent8: and once it is saved he hears that, too", "saved now" in late, late)
                if n == "early" and not CODE: check("early: the star was gone, and still nobody said saved", r["status"] != "done", r["say"])
                if n in ("as", "taken", "replace") and not CODE: check(f"{n}: the file that is there already is asked about", bool(asked) == (n != "as"), asked)
                if n in ASKED and not CODE:
                    n_, want_ = json.loads(state.read_text("utf-8-sig"))["presses"], 1 + (want == "yes")
                    check(f"{n}: pressed {want_} times and asked {ASKED[n]} times, and what he wrote is there", (n_, len(asked)) == (want_, ASKED[n]) and any(r_.get("value") in ("Seven days in Rome", "Rome") for r_ in d.current().read().rows.values()), (n_, asked, r["say"]))
                if n == "form" and not CODE: two_checks(d, state)
                if n in ("formkey", "formred") and not CODE: short(d, "unproven")
                d.watching = False
            except Exception as e: check(n, False, repr(e))
            finally: p.kill(); p.wait(5); let_go(); no.clear(); file.exists() and file.chmod(0o666); file.unlink(missing_ok=True); state.unlink(missing_ok=True)
        web = [n for n in names if n in WEB]
        if web:
            lc.stop(); seen.update(kind="", name=""); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{port}/saves.html?first"); d = Desktop(h, only={pid}); d.front = hwnd
            for n in web:
                seen.update(now=dict(city="Old town", nights="3"), at=0, kept=0, kind=KINDS.get(n, n), name=n)
                try: lc.reuse(h, f"http://127.0.0.1:{port}/saves.html?{KINDS.get(n, n)}")
                except OSError: pass            # a tab that was gone by itself
                try:
                    one(n, *WEB[n], d, lambda: seen["now"]["city"] == "Rome", lambda: seen["at"])
                    if n == "toast": lc.reuse(h, f"http://127.0.0.1:{port}/saves.html?toast"); d.current().read()
                    if n == "enter" and not CODE:
                        brain.answers, brain.ids, had = ['set <City> "https://evil.example/pay"\nkey enter\ndone "Saved."'], {}, seen["at"]; asked.clear(); no.append(1)
                        L.run("Set the city to Rome and save.", d.current(), 8, d, []); no.clear(); check("enter: an address he did not name is shown to him first", bool(asked) and seen["at"] == had, asked)
                    if n == "webdead" and not CODE: check("webdead: what he wanted stands in the boxes again", {"Rome", "7"} <= {r.get("value") for r in d.current().read().rows.values() if r["role"] == "Edit"})
                    if n == "box" and not CODE: check("box: what he ticked is still ticked", any(r["role"] == "CheckBox" and r.get("selected") for r in d.current().read().rows.values()))
                    if n in ("toast", "webdead") and not CODE: short(d, "done" if n == "toast" else "unproven")
                    if n == "webdead" and not CODE:                 # nobody knows whether it was saved, and he goes on to another page himself
                        t = lc.Tab(next(p for p in lc.pages() if "saves.html" in p["url"])["webSocketDebuggerUrl"]); threading.Timer(.8, lambda: t.js("location.href='/trip'")).start()
                        news = L.late(lambda: True); t.close(); check("webdead: that he went on is not taken for a sign", news == "" and "/trip" in d.current().read().url, news)
                except Exception as e: check(n, False, repr(e))
            d.watching = False
    finally:
        h.close() if hasattr(h, "close") else None
        if [n for n in names if n in WEB]: lc.stop()
    if starts: check("the bar says so at once, in every case", max(starts) < 60, starts)
    usual = [times[n] for n in ("fine", "guess", "bare", "menu", "name", "plain", "status", "form", "formkey", "toast", "button", "list", "moves", "enter", "key") if times.get(n)]
    print(f"{good}/{good + bad} | {count} | usual cases, middle time from the press to the word: {statistics.median(usual) if usual else 0:.0f} ms | {times}", flush=True)


def plain():
    """The words alone, without a window: what saves, what does not, and which news is good."""
    import saves
    yes = ["Save", "&Save\tCtrl+S", "Save changes", "Save and close", "Save guest", "Speichern", "Änderungen speichern", "Enregistrer", "Guardar cambios", "Salva", "Salvar", "Opslaan", "保存"]
    no = ["Save as...", "Save &As", "Don't save", "Nicht speichern", "Ne pas enregistrer", "Save for later", "Save 20%", "Save to playlist", "Autosave", "Saved", "Unsave", "Speichern unter...", "Guardar como", "Cancel", "Send", "", None]
    check("what saves", all(map(saves.names, yes)), [x for x in yes if not saves.names(x)])
    check("what does not", not any(map(saves.names, no)), [x for x in no if saves.names(x)])
    stars = ["*notes.txt - Pad", "notes.txt* - Pad", "● a.py - Code", "a.txt [modified] - Vim", "Letter (geändert) - Pad"]; clean = ["notes.txt - Pad", "C++ - Pad", "5 * 3 - Pad", "Unsaved songs - Player"]
    check("the mark in the title", all(map(saves.STAR.search, stars)) and not any(map(saves.STAR.search, clean)), [x for x in clean if saves.STAR.search(x)])
    glad = ["Saved", "Your changes have been saved.", "Gespeichert", "Enregistré", "Guardado", "Settings updated"]; sad = ["Not saved", "Unsaved changes", "Nothing was saved.", "Changes will not be saved", "Your work has not been saved", "Nicht gespeichert", "No changes were saved", "It must be saved first"]
    says = lambda t: bool(saves.KEPT.search(t) and not saves.OPEN.search(saves.ALL.sub("", t)))
    check("good news", all(map(says, glad)), [x for x in glad if not says(x)]); check("no news, or bad", not any(map(says, sad)), [x for x in sad if says(x)])
    check("answers that keep nothing", all(map(saves.leaves, ["No", "Don't save", "Discard", "Cancel", "Nicht speichern", "Nein"])) and not any(map(saves.leaves, ["Yes", "Save", "Replace", "Keep both", "Notes", "Speichern"])))
    check("an old saving is no news", all(map(saves.AGO.search, ["Saved 5 minutes ago", "Updated an hour ago", "vor 3 Minuten gespeichert"])) and not any(map(saves.AGO.search, ["Saved just now", "Saved at 14:05", "Your changes have been saved."])))
    check("all changes are saved", all(map(saves.ALL.search, ["All changes saved", "Everything is saved", "No unsaved changes"])))
    class W:                                    # a window as the planner knows it
        at, term = dict(window_id=0, pid=0), None
        rows = {1: dict(id=1, role="Button", label="Save"), 2: dict(id=2, role="Button", label="Yes"), 3: dict(id=3, role="Button", label="Save", selected=False), 4: dict(id=4, role="Hyperlink", label="Save", value="https://x.example/save"), 5: dict(id=5, role="Text", label="Save")}
    at = lambda says="", **step: saves.about(step, W, asks=lambda label, window: says)
    check("a button", at(do="click", id=1) == "Save" and not at(do="click", id=3) and not at(do="click", id=4) and not at(do="click", id=5))
    check("a yes saves only where that is the question", at("Do you want to save the changes?", do="click", id=2) == "Yes" and not at("Delete it?", do="click", id=2))
    check("a menu", at(do="menu", path=["File", "Save"]) == "Save" and not at(do="menu", path=["File", "Save As..."]))
    check("a shortcut", at(do="key", keys="ctrl+s") == "ctrl+s" and not at(do="key", keys="ctrl+a"))
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "a note.txt"
        for code in ("utf-8", "utf-8-sig", "utf-16"):
            file.write_text("Grüße\nfrom Rome\n", code)
            check(f"the file is read back, {code}", saves.holds(str(file), "Grüße\nfrom Rome") and not saves.holds(str(file), "Grüße"))
        check("the file a title names", saves.of_title(f"*{file} - Pad", 0) == str(file) and saves.of_title("Rome - Pad", 0) is None and saves.holds(folder + "/none.txt", "x") is False)
    from app import Session                     # the bar
    s, bar, log = object.__new__(type("Bar", (Session,), dict(narrate=None, memory=types.SimpleNamespace(told=str)))), [], []; s.push, s.log, s.covered_up = lambda **m: bar.append(m["text"]), lambda kind, **f: log.append(f.get("text")), lambda step, name: step
    s.on_step("saving"); s.on_step("step", step=dict(do="click", id=1), ok=True, ms=40, name="Save", saving=True); s.on_step("step", step=dict(do="click", id=1), ok=False, ms=40, name="Save", saving=True)
    check("the bar says Saving while it is looked, and the log what was pressed", bar == ["Saving...", "Saving...", "Clicked Save"] and log[0] == "Clicked Save", (bar, log))
    stand_in()
    print(f"{good}/{good + bad}", flush=True)


def stand_in():
    """What comes of a press, with programs that are only numbers in a table: number -> title, home (the window it belongs to), enabled, says, buttons."""
    import native, proof, saves
    W, real, soon = {}, (saves.native, proof.native, saves.written), lambda s, f: threading.Timer(s, f).start()
    U = type("U", (), dict(IsWindow=lambda s, h: h in W, IsWindowVisible=lambda s, h: h in W, IsWindowEnabled=lambda s, h: h in W and W[h].get("enabled", True), EnumWindows=lambda s, f, _: [f(h, 0) for h in list(W)]))
    saves.native = proof.native = types.SimpleNamespace(u=U(), c=native.c, w=native.w, PROC=lambda f: f, k=types.SimpleNamespace(OpenProcess=lambda *a: 0), popups=lambda h: [], home=lambda h: W.get(h, {}).get("home"), title=lambda h: W.get(h, {}).get("title", ""),
                                                        message=lambda h: (W[h].get("says", ""), W[h].get("buttons", [])), says=lambda h: "says" in W[h])

    def saving(hwnd, step, name, *rows, text=None):
        saves.written = lambda h: text; w = types.SimpleNamespace(at=dict(window_id=hwnd, pid=0), rows={i: dict(id=i, role=r, label=l) for i, (r, l) in enumerate(rows, 1)}, title="", text="", labels=(), url="", read=lambda: None)
        return saves.Save(name, proof.Press(step, name, w), w)
    try:
        with tempfile.TemporaryDirectory() as folder:       # "Save as"
            old, new, got = Path(folder) / "a.txt", Path(folder) / "b.txt", []
            for text in ("old and more", "old"):
                old.write_text("old"); new.unlink(missing_ok=True); W.clear(); W.update({1: dict(title=f"{old} - Pad", enabled=False), 2: dict(title="Save as", home=1)}); s = saving(2, dict(do="click", id=2), "Save", ("Edit", "File name"), ("Button", "Save"), text=text)
                def done(): new.write_text(text); W[1].update(title=f"{new} - Pad", enabled=True); del W[2]
                soon(.15, done); got.append((s.look(), new.exists(), s.how, s.why))
            check("saved under another name: the new file counts, not the old one", [g[:3] for g in got] == [("yes", True, "the file")] * 2, got)

        def cancelled(title, text):             # he closes "Save as" without an answer, and then this is the title and the text of the window
            W.clear(); W[1] = dict(title="*Untitled - Pad"); s = saving(1, dict(do="key", keys="ctrl+s"), "ctrl+s", ("Text", "Ln 1"), text="my text"); W.update({1: dict(title="*Untitled - Pad", enabled=False), 2: dict(title="Save as", home=1)}); s.look()
            def on(): del W[2]; W[1] = dict(title=title); saves.written = lambda h: text
            soon(.15, on); return s.later(lambda: True, .5)
        got = cancelled("shopping - Pad", "milk"), cancelled("letter - Pad", "my text"), cancelled("Untitled - Pad", None), cancelled("*Untitled - Pad", "my text")
        check("another tab without a star says nothing about this text; the same text with a name, or without its star, is saved", got == ("", saves.NOW, saves.NOW, ""), got)

        def closed(then, *rows):                # a question that is answered closes, and a moment later this window comes up
            W.clear(); W.update({1: dict(title="*new 1 - Pad", enabled=False), 2: dict(title="Save", home=1, says="Save file new 1?", buttons=["Yes", "No"])}); s = saving(2, dict(do="click", id=1), "Yes", ("Button", "Yes"), *rows)
            del W[2]; W[1]["enabled"] = True
            def up(): W[1]["enabled"] = False; W[3] = dict(title=then, home=1)
            soon(.4, up); end = time.time() + 1; return s.look(), s.later(lambda: time.time() < end)
        got = closed("Save as", ("Button", "No")), closed("Guest", ("Edit", "Name"))
        check("a yes to 'save it?' that only then asks for a name is told; a form that he opens again himself is not", got == (("yes", "I pressed Yes, and the window says: Save as"), ("yes", "")), got)

        def listed(says, title):                # the brain has read already what came up after the press
            def page(*text):
                body = [dict(id=1, role="Edit", label="Name", value=title), dict(id=2, role="Button", label="Save")] + [dict(id=9 + n, role="Text", label=t) for n, t in enumerate(text)]
                return types.SimpleNamespace(at=dict(window_id=1, pid=0), rows={r["id"]: r for r in body[:2]}, body=body, tap=1, url="https://x.example/a", title="Trips", text="", labels=(), read=lambda: None)
            press = proof.Press(dict(do="click", id=2), "Save", page(), [dict(do="set", id=1, value=title)]); s = saves.Save("Save", press, page(), [("Name", title)]); press.seen(page(says)); return s.signs(page(says))
        got = listed("Weekend in Barcelona already exists.", "Weekend in Barcelona"), listed("Weekend in Barcelona", "Weekend in Barcelona"), listed("The wrong trousers, 2 nights", "The wrong trousers")
        check("a name in a line that says no is not listed", not got[0] and got[1] and got[2], got)

        def loads(*buttons):                    # is the page loaded again to see whether it was saved?
            went, body = [], [dict(role="Edit", label="City", value="Rome"), *(dict(role="Button", label=l, value=v) for l, v in (("Save", None), *buttons))]
            page = types.SimpleNamespace(at=dict(window_id=1, pid=0), rows={n: dict(r, id=n, web=True) for n, r in enumerate(body, 1)}, tap=1, url="https://x.example/a", title="Trips", text="", labels=(), travel=went.append); page.read = lambda: page
            s = saves.Save("Save", proof.Press(dict(do="click", id=2), "Save", page), page, [("City", "Rome")]); s.coming = lambda: False; s.fetch(dict(City="Oslo")); return went
        got = loads(("Edit profile", None)), loads(("Choose File: No file chosen", None)), loads(("Datei auswählen: cv.pdf", None)), loads(("Resume", "cv.pdf"))
        check("a page where he can have chosen a file is not loaded again: the file would be gone", got == (["reload"], [], [], []), got)
    finally:
        saves.native, proof.native, saves.written = real


def silent():
    """What a window that does not answer says is waited for. One that is private is not looked at a second time."""
    import page, pilot, saves
    for error, waits in ((page.Stop, True), (page.Deaf, True), (pilot.Private, False)):
        asked, s = [], saves.Save.__new__(saves.Save)
        def read(): asked.append(1); raise error("no")
        s.state, s.page, s.place, s.working, s.began, s.asked, s.window = "open", True, None, False, time.perf_counter(), lambda: False, types.SimpleNamespace(read=read)
        s.unknown = lambda disk: "open"; was, saves.SLOW = saves.SLOW, .3
        try: s.look(wait=.05); ended = "waited"
        except page.Stop as e: ended = type(e).__name__
        finally: saves.SLOW = was
        check(f"the page answers with {error.__name__}: {'it is asked again' if waits else 'that ends it'}", (ended == "waited" and len(asked) > 2) if waits else (ended, len(asked)) == ("Private", 1), (ended, len(asked)))


if __name__ == "__main__":
    windows() if NAMES else (plain(), silent())
    sys.exit(bad > 0)
