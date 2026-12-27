"""Java programs are read and pressed through Java's own bridge, while the mouse and the window in front stay as they are. java_window.java writes down itself what was done in it.

    python lab/java_test.py plain                                    what needs no window and no Java
    TERPPILOT_LAB=java python lab/aside.py lab/java_test.py             a JDK, a scripted brain, the real planner and driver, on the hidden desktop
"""
import ctypes as c, json, os, shutil, subprocess, sys, tempfile, threading, time, traceback, types
from pathlib import Path
LAB = Path(__file__).resolve().parent; sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import handover, jab, java, native
from native import u, w
good, ON = [], "-Djavax.accessibility.assistive_technologies=com.sun.java.accessibility.AccessBridge"


def check(name, ok, seen=""):
    seen = (seen.get("status"), seen.get("say"), seen["S"], seen["asked"], seen["heard"][-1][0][:500]) if isinstance(seen, dict) and "heard" in seen else seen
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:1500]}", flush=True)
def until(f, wait=3):
    end = time.time() + wait
    while not (ok := f()) and time.time() < end: time.sleep(.02)
    return ok
def error(f, *a):
    try: return f"no error: {f(*a)!r}"
    except (ValueError, RuntimeError, PermissionError) as e: return str(e)


# ---- without a window ---------------------------------------------------------
class Host:
    def __init__(self, yes): self.yes, self.asked = yes, []
    def approve(self, what, chosen="", **_): self.asked.append((what, chosen)); return self.yes


def plain(folder):
    java.HOME = folder; f = folder / ".accessibility.properties"
    java.switch(False); check("off already: no file comes from that", not f.exists())
    java.switch(True); check("on: one line, and nothing else", f.read_text("latin-1") == java.LINE + "\n" and java.listed())
    f.write_text("# mine, f\u00fcr mich\r\nassistive_technologies = org.example.Reader\r\nscreen_magnifier_present=true\r\n", "latin-1"); java.switch(True); text = f.read_text("latin-1")
    check("another helper that is named there stays, and so does the rest", "# mine, f\u00fcr mich\n" in text and "screen_magnifier_present=true" in text and f"org.example.Reader,{java.BRIDGE}" in text and java.listed(), text)
    java.switch(True); check("twice is once", f.read_text("latin-1") == text); java.switch(False)
    check("off again leaves the others", not java.listed() and "=org.example.Reader\n" in f.read_text("latin-1") and "# mine" in f.read_text("latin-1"), f.read_text("latin-1"))
    f.write_text(f"#assistive_technologies={java.BRIDGE}\n", "latin-1"); check("a line that is only a remark does not count", not java.listed()); f.unlink()
    for text, on in {"Switch Java's bridge off": False, "turn on the java bridge, please": None, "turn the Java access bridge on": True, "Please switch Java\u2019s bridge off again.": False, "switch the bridge off": None, "is java's bridge on": None}.items():
        for host in (Host(True),):
            step = java.Java(host).quick(text, None); check(f"understands {text!r}", (step or {}).get("on") is on or on is None and (step is None or step["on"] is True), step)
    a = java.Java(no := Host(False)); step = a.quick("switch java's bridge on", None)
    check("no means no", "Switch" in error(a.serve, step, None) and not java.listed() and len(no.asked) == 1, no.asked)
    check("only his own words do it, not a step from a model", "only the user" in error(java.Java(yes := Host(True)).serve, dict(do="java", on=True), None) and not yes.asked and not java.listed())
    a = java.Java(yes); a.serve(step, None); check("yes switches it on and says so", java.listed() and "on, for every" in a.told(step) and "refuse to start" in yes.asked[0][1], (yes.asked, a.told(step)))
    a.serve(step, None); check("on already: no second question", len(yes.asked) == 1 and "already" in a.told(step)); java.switch(False)

    class Slow(java.Program):                   # a helper that answers when it is told to
        def __init__(self): self.pid, self.lock, self.p, self.n, self.open, self.asks, self.given = 0, threading.RLock(), None, 0, 0, None, []
        def start(self):
            me = self
            class In:
                def write(self, x): me.given.append(json.loads(x))
                def flush(self): pass
            class P: stdin = In(); poll = lambda self: None
            self.p, self.lines, self.open = P(), java.queue.Queue(), 0
    p, java.SLOW, tops, java.dialogs = Slow(), .1, java.dialogs, lambda pid: []
    p.p or p.start(); check("no answer to a press: nobody knows", "nobody knows whether" in error(lambda: p.ask("click", "java1:1", wait=.1, press="the press")))
    check("and the same press is not given to it once more", java.HUNG == error(lambda: p.ask("click", "java1:1", wait=.1, press="the press")) and len(p.given) == 1, p.given)
    p.lines.put(dict(n=1, back=None)); threading.Timer(.03, lambda: p.lines.put(dict(n=2, back=[7]))).start()
    check("the late answer is not taken for the next one", p.ask("read", [1], wait=.5) == [7] and len(p.given) == 2, p.given)
    threading.Timer(.03, lambda: p.lines.put(None)).start(); check("the helper ends in the middle", java.HUNG == error(lambda: p.ask("read", [1], wait=.5)) and p.p is None)
    ready, java.ready = java.ready, lambda hwnd: p; p.p or p.start(); p.open, p.menus = 1, (0, 0, [])
    check("a program too busy to tell its menus: a shortcut is not taken for a harmless one", java.HUNG in error(java.says, 1, "ctrl+d", True) and java.says(2, "ctrl+d") is None)
    p.menus = 3, time.monotonic(), [[["File", "Print"], False, "ctrl+d"], [["File", "Delete"], True, "ctrl+d"]]; check("of two entries with the same keys, the one that works", java.says(3, "ctrl+d") == ["File", "Delete"])
    p.menus = 3, time.monotonic(), [[["File", "Print"], True, "ctrl+p"], [["Run", "Stop"], True, "ctrl+p"], [["Bar", "Print"], True, "ctrl+q"], [["File", "Print"], True, "ctrl+q"]]
    check("two that both work: not to be told apart, so none is pressed", "any of these here: File > Print, Run > Stop" in error(java.says, 3, "ctrl+p"), error(java.says, 3, "ctrl+p")); check("the same entry twice is no question", java.says(3, "ctrl+q") == ["Bar", "Print"])
    java.dialogs, java.SLOW, java.ready = tops, 1.0, ready
    turn = handover.WORDS["java"]; check("a question of the program is his turn", turn.startswith("Your turn: this program asks"))


class Swing:
    """Java's bridge without Java: a window as (kind, name, x, y, wide, high, more), answered as AccessBridge.java answers. more: about, states, kids, text, value, bindings, rows of cells, marked."""
    def __init__(self, top, real=None, dpi=96):
        self.top, self.out, self.given, self.n, self.real, self.dpi = top, {}, [], 100, real, dpi
    def hold(self, x): self.n += 1; self.out[self.n] = x; return self.n
    def more(self, ac): return (*self.out[ac], {})[6]
    def kids(self, ac): m = self.more(ac); return [cell for r in m["rows"] for cell in r] if "rows" in m else m.get("kids", [])
    isJavaWindow = lambda self, hwnd: 1
    def getAccessibleContextFromHWND(self, hwnd, vm, ac): vm._obj.value, ac._obj.value = 1, self.hold(self.top); return 1
    def getAccessibleContextInfo(self, vm, ac, i):
        (kind, name, x, y, wide, high), m, i = self.out[ac][:6], self.more(ac), i._obj
        i.name, i.about, i.role_en, i.states_en, i.kids, i.x, i.y, i.wide, i.high = name, m.get("about", ""), kind, m.get("states", "enabled,visible,showing"), len(self.kids(ac)), x, y, wide, high; return 1
    def getAccessibleChildFromContext(self, vm, ac, n): return self.hold(self.kids(ac)[n])
    def releaseJavaObject(self, vm, ac): self.given.append(ac); del self.out[ac]
    def getAccessibleTableInfo(self, vm, ac, t): t._obj.rows, t._obj.cols = len(self.more(ac)["rows"]), len(self.more(ac)["rows"][0]); return 1
    def isAccessibleChildSelectedFromContext(self, vm, ac, n): m = self.more(ac); return n // len(m["rows"][0]) in m.get("marked", ())
    def getAccessibleKeyBindings(self, vm, ac, k):
        k._obj.n = len(all_ := self.more(ac).get("bindings", []))
        for i, (letter, held) in enumerate(all_): k._obj.all[i].letter, k._obj.all[i].held = letter, held
        return 1
    def getCurrentAccessibleValueFromContext(self, vm, ac, b, n): b.value = self.more(ac).get("value", ""); return 1
    getMinimumAccessibleValueFromContext = getMaximumAccessibleValueFromContext = getCurrentAccessibleValueFromContext

    def bridge(self):
        b, me = jab.Bridge.__new__(jab.Bridge), self; b.d, b.vm, b.held, b.old, b.things, b.n, b.box, b.asking, b.told, b.fit, b.big = self, 1, [], [], {}, 1, None, None, 0, None, 1
        class User:
            def GetWindowRect(self, hwnd, r): r._obj.left, r._obj.top, r._obj.right, r._obj.bottom = me.real or (me.top[2], me.top[3], me.top[2] + me.top[4], me.top[3] + me.top[5]); return 1
            def GetDpiForWindow(self, hwnd): return me.dpi
        jab.u = User(); return b


def reads():
    """jab.py: what is made of what Java's bridge says. Its answers here are those that the bridge's own code gave for real Swing windows."""
    kept, raw = jab.u, jab.Thing.raw; jab.Thing.raw = lambda self, most: (jab.coded(self.b.d.more(self.ac).get("text", "")), 0)
    frame = lambda *kids, wide=800, high=600, **m: ("frame", "Shop", 0, 0, wide, high, dict(m, kids=kids)); by = lambda d, role: [r["label"] for r in d["elements"] if r["role"] == role]
    writes, label = "enabled,editable,visible,showing", lambda text, x, y, wide, high=16: ("label", text, x, y, wide, high)
    for name, want in {"<html><b>Save</b></html>": "Save", "<html><u>S</u>ave &amp; close</html>": "Save & close", "<html>Two<br>lines</html>": "Two lines", "<HTML><p>a</p><p>b</p>": "a b", "<html>5&nbsp;&lt; 6 &euro;": "5 < 6 \u20ac",
                       "<html><head><style>b {color: red}</style></head><b>Go</b></html>": "Go", "<html><!-- old > name -->New": "New", "<html>Long name <font col": "Long name", "a < b > c &amp; d": "a < b > c &amp; d"}.items():
        check(f"the name {name[:44]!r} is read as it is seen", jab.plain(name) == want, jab.plain(name))
    d = Swing(frame(label("Name:", 10, 100, 40), ("text", "", 300, 98, 150, 20, dict(states=writes)), label("Address of the customer (optional):", 10, 130, 280), ("text", "", 300, 128, 150, 20, dict(states=writes)),
                    label("Ready", 10, 160, 40), ("text", "", 600, 158, 150, 20, dict(states=writes)))).bridge().read([1])
    check("a short label in a form belongs to its field, although it ends far before it", by(d, "Edit")[:2] == ["Name", "Address of the customer (optional)"], by(d, "Edit"))
    check("and words far away that stand in no such column belong to none", by(d, "Edit")[2] == "", by(d, "Edit"))
    d = Swing(frame(label("Nothing yet", 10, 100, 780), *(("combo box", "", x, 120, 60, 20) for x in (10, 100, 300)))).bridge().read([1])
    check("a label as wide as the window does not name all that is below it", by(d, "ComboBox") == ["Nothing yet", "", ""], by(d, "ComboBox"))
    d = Swing(frame(label("Code", 10, 100, 40), ("password text", "", 60, 100, 90, 20, dict(about="At least eight letters")), ("text", "", 500, 300, 90, 20, dict(about="Where it goes", states=writes)), ("text", "", 500, 400, 90, 20, dict(about="text/html", states=writes)))).bridge().read([1])
    check("a field has the name beside it before its tool tip, and never the kind of its text", by(d, "Edit") == ["Code", "Where it goes", ""], by(d, "Edit"))
    part = lambda title, y: ("panel", title, 0, y, 300, 60, dict(kids=[label("Street", 10, y + 20, 40), ("text", "", 60, y + 20, 90, 20, dict(states=writes)), ("radio button", "Yes", 160, y + 20, 40, 20), ("push button", "OK", 220, y + 20, 40, 20)]))
    d = Swing(frame(part("Billing", 0), part("Shipping", 100), label("City", 10, 300, 40), ("text", "", 60, 300, 90, 20, dict(states=writes)))).bridge().read([1])
    check("two that are called the same have the title of their part, the others do not", by(d, "Edit") == ["Billing: Street", "Shipping: Street", "City"] and by(d, "RadioButton") == ["Billing: Yes", "Shipping: Yes"], d["elements"])
    check("a button keeps its words, by which it is judged, and the titles are told", by(d, "Button") == ["OK", "OK"] and all(f'- Text "{t}"' in d["tree_markdown"] for t in ("Billing", "Shipping")), d["tree_markdown"])
    cells = lambda n, paid: [("label", f"Row {n}", -1, -1, -1, -1), ("check box", "", -1, -1, -1, -1, dict(states="enabled,visible" + ",checked" * paid)), ("label", str(n), -1, -1, -1, -1)]
    d = Swing(frame(("table", "", 0, 0, 300, 48, dict(rows=[cells(1, True), cells(2, False), cells(3, True)], marked=[1])))).bridge().read([1])
    check("a column of boxes to tick is read", by(d, "DataItem") == ["Row 1, checked, 1", "Row 2, not checked, 2", "Row 3, checked, 3"], by(d, "DataItem"))
    check("the marked row of a table is told", [r["selected"] for r in d["elements"] if r["role"] == "DataItem"] == [None, True, None], d["elements"])
    d = Swing(frame(("table", "", 0, 0, 300, 960, dict(rows=[cells(n, True) for n in range(60)])))).bridge().read([1])
    check("a table that slides in no frame is not empty", 35 < len(by(d, "DataItem")) < 50 and "more rows of this table" in d["tree_markdown"], len(by(d, "DataItem")))
    lists = ("popup menu", "", 0, 0, 0, 0, dict(kids=[("list", "", 0, 0, 0, 0, dict(kids=[("list item", "Red", 0, 0, 0, 0, dict(states="enabled,selected")), ("list item", "Green", 0, 0, 0, 0)]))]))
    field = ("panel", "", 0, 0, 0, 0, dict(kids=[("text", "", 0, 0, 0, 0, dict(text="Monday"))]))
    d = Swing(frame(("combo box", "", 0, 0, 90, 20, dict(kids=[lists, ("text", "", 0, 0, 80, 20, dict(text="Blue"))])), ("combo box", "", 0, 50, 90, 20, dict(kids=[lists])), ("spinbox", "", 0, 100, 90, 20, dict(kids=[field])), ("spinbox", "", 0, 150, 90, 20, dict(kids=[field], value="7")))).bridge().read([1])
    check("what was written into a drop-down counts, not what was chosen before; a counter of days has its day", [r["value"] for r in d["elements"]] == ["Blue", "Red", "Monday", "7"], [r["value"] for r in d["elements"]])

    small = frame(("push button", "Save", 110, 60, 80, 20)); small = ("frame", "Shop", 100, 40, 800, 600, small[6]); at = lambda s: tuple(s.bridge().read([1])["elements"][0]["frame"].values())
    check("150 %, and Java's bridge does not know of it", at(Swing(small, (150, 60, 1350, 960), 144)) == (165, 90, 120, 30), at(Swing(small, (150, 60, 1350, 960), 144)))
    check("one that does know, and a screen that is not enlarged", at(Swing(small, dpi=144)) == at(Swing(small)) == (110, 60, 80, 20), at(Swing(small, dpi=144)))
    check("a frame that is another shape is no scaling", at(Swing(small, (100, 40, 1300, 700))) == (110, 60, 80, 20), at(Swing(small, (100, 40, 1300, 700))))
    d = Swing(frame(label("Name", 10, 100, 40), ("text", "", 135, 100, 150, 20, dict(states=writes))), dpi=192).bridge().read([1]); check("on an enlarged screen a label may stand further away", by(d, "Edit") == ["Name"], by(d, "Edit"))

    s = Swing(("menu bar", "", 0, 0, 0, 0)); b = s.bridge(); keys = lambda *all_: b.keys(types.SimpleNamespace(ac=s.hold(("menu item", "x", 0, 0, 0, 0, dict(bindings=all_)))))
    for want, *all_ in (("ctrl+s", ("S", 2)), ("ctrl+,", (",", 2)), ("f5", ("\x05", 256)), ("ctrl+delete", ("\x7f", 512 | 2)), ("alt+up", ("&", 512 | 8)), ("shift+insert", ("\x9b", 512 | 1)), ("", ("\x7f", 512)), ("ctrl+enter", ("\n", 2)),
                        ("ctrl+plus", ("\u0209", 2)), ("", ("a", 2)), ("", ("K", 2 | 4)), ("ctrl+o", ("O", 8), ("O", 2)), ("", ("O", 8))):
        check(f"the keys {all_} of a menu entry", keys(*all_) == want, keys(*all_))

    s = Swing(frame(*(("text", "", 0, 40 * n, 90, 20, dict(states=writes, kids=[])) for n in range(3)))); b = s.bridge()
    for n in range(3):
        d = b.read([1]); old, b.old = b.old, []; b.free(old); b.click(d["elements"][n]["element_token"])
    for _ in range(2): b.read([1]); old, b.old = b.old, []; b.free(old)
    check("everything is given back to Java, but for the last reading and the field that was used last", len(s.out) == 5 and len(set(s.given)) == len(s.given) and b.box.ac in s.out, (len(s.out), len(s.given)))
    jab.u, jab.Thing.raw = kept, raw


# ---- with one -------------------------------------------------------------------
def jdk():
    """A Java with a compiler and its bridge."""
    roots = [Path(os.environ.get("JAVA_HOME") or "none"), Path(shutil.which("java") or "none/none/none").parent.parent, *(x for v in ("ProgramFiles", "LOCALAPPDATA") for x in Path(os.environ.get(v) or "none").glob("*/jdk*"))]
    return next((x / "bin/java.exe" for x in roots if (x / "bin/windowsaccessbridge-64.dll").is_file() and (x / "bin/javac.exe").is_file()), None)


class Shop:
    """One practice window."""
    def __init__(self, exe, folder, *how, on=True, more=()):
        self.file = folder / f"java-{time.time_ns()}.json"
        title = "Java Übungsfenster" if "-Duser.language=de" in more else "Java Practice"
        self.p = subprocess.Popen([str(exe), f"-Dpractice.title={title}", "-XX:-UsePerfData", f"-Duser.home={folder}", *[ON] * on, *more, str(LAB / "java_window.java"), str(self.file), *how], creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.hwnd = until(lambda: self.file.exists() and next((h for h, q, t in native.titles() if t == title and q == self.p.pid), None) or self.p.poll() is not None, 40)
        time.sleep(.6)
    def state(self): return json.loads(self.file.read_text("utf-8"))
    def close(self): self.p.kill(); self.p.wait(5)


def windows(exe, folder):
    from desktop import Desktop
    from hands import Hands
    from pilot import TerpPilot, Window
    from sight_test import Hand
    h, asked, says = Hands("javalab"), [], [True]; h.call("set_agent_cursor_enabled", enabled=False); java.HOME = folder
    L = TerpPilot(h, None, lambda what, chosen="": asked.append((what, chosen)) or says[0], lambda k, **f: "-v" in sys.argv and print("     ", k, str(f)[:300], flush=True))
    def run(s, goal, *answers, yes=True):
        asked.clear(); says[0] = yes; L.brain = Hand(True); L.brain.answers = list(answers); L.halted = False
        r = L.run(goal, Window(h, s.p.pid, s.hwnd)); time.sleep(.15); r["S"], r["asked"], r["heard"] = s.state(), list(asked), L.brain.heard
        return r
    where = lambda: ((lambda p: (u.GetCursorPos(c.byref(p)), p.x, p.y)[1:])(w.POINT()), u.GetForegroundWindow())
    look = lambda s: Window(h, s.p.pid, s.hwnd).read()
    num = lambda name: next(i for i, e in L.window.rows.items() if e["label"].startswith(name))
    row = lambda v, role, name: next(e for e in v.rows.values() if (e["role"], e["label"]) == (role, name))
    before = where()

    def off(s):
        r = run(s, "Louder", 'click 1\ndone "Louder."', yes=False)
        check("bridge off: he is asked, and no changes nothing", r["status"] == "declined" and len(r["asked"]) == 1 and "Java's bridge" in r["asked"][0][0] and not java.listed() and "volume" not in r["S"], r)
        r = run(s, "Louder", 'click 1\ndone "Louder."'); check("yes: it is on for the next start, and he is told so", r["status"] == "ask" and "open it again" in r["say"] and java.listed() and "volume" not in r["S"], r)
        r = run(s, "Louder", 'click 1\ndone "Louder."'); check("not asked again before that", r["status"] == "ask" and not r["asked"], r)
        r = h.call("type_text", pid=s.p.pid, window_id=s.hwnd, text="abc"); check("typing there is no success any more", not r["ok"] and "bridge is off" in r["text"], r)

    def works(s):
        t = time.perf_counter(); v = look(s); first = 1000 * (time.perf_counter() - t); took = []
        for _ in range(7): t = time.perf_counter(); v = look(s); took.append(1000 * (time.perf_counter() - t))
        print(f"first look {first:.0f} ms, then {sorted(took)[3]:.0f} ms (middle of 7), {len(v.rows)} rows")
        check("a field has its name, before it or above it", all(any(e["role"] == "Edit" and e["label"] == n for e in v.rows.values()) for n in ("Name", "City", "Code", "Note")), v.describe())
        r = row(v, "Edit", "Code"); check("the password is not read", r["is_password"] and "s3cret" not in v.describe() + v.text + v.tree and "s3cret" not in str(h.call("get_window_state", **v.at)), r)
        check("nor written, by any way", "himself" in h.call("set_value", **v.at, element_token=row(look(s), "Edit", "Code")["element_token"], value="x")["text"])
        check("and what is on the other page is not told", "Only here" not in v.describe() and "Wait" not in v.describe())
        r = run(s, "Louder, loud, large, by courier, level 70, name it, add a note, take the twelfth fruit and Cleo, and save all", 'click <Louder>\nclick <Loud>\nclick <Large>\nset <combobox 1> "Courier"\nset <Level> "70"\nset <Name> "Bässe Ω 日本"\n'
                'set <Note> "one\\ntwo"\nclick <Fruit 12>\nclick <Cleo, 32, Basel>\nset <2026> "open"\nmenu File > Save all\nclick <Save>\ndone shows "note one" "Done."')
        want = dict(volume=1, loud=True, size="large", way="Courier", level=70, name="Bässe Ω 日本", note="one\ntwo", fruit="Fruit 12", person="Cleo", saves=1)
        check("ten steps and more, as the program itself wrote them down", r["status"] == "done" and {k: r["S"].get(k) for k in want} == want and not r["asked"], (want, r["S"], r["say"], r["heard"][-1][0][:300]))
        r = run(s, "Take May", 'click <May>\ndone shows "branch May" "Done."'); check("a branch that was opened", r["S"].get("branch") == "May", r)
        for goal, step, key in (("Delete that order", "click <Delete order>", "deleted"), ("Delete everything", 'menu File > Delete everything', "wiped"), ("Press control d", "key ctrl+d", "wiped")):
            r = run(s, goal, step + '\ndone "Gone."', yes=False); check(f"{step}: asks, and no means no", r["status"] == "declined" and len(r["asked"]) == 1 and "Delete" in r["asked"][0][0] and key not in r["S"], r)
        r = run(s, "Delete that order", 'click <Delete order>\ndone shows "deleted 1" "Gone."'); check("a yes does it once", r["S"].get("deleted") == 1 and len(r["asked"]) == 1, r)
        r = run(s, "Save all", 'key ctrl+s\ndone shows "saves 2" "Saved."'); check("a shortcut of its menu, without the keyboard", r["status"] == "done" and r["S"]["saves"] == 2 and not r["asked"], r)
        v = look(s); two = [e["element_token"] for e in v.rows.values() if e["label"] == "Remove"]; h.call("click", **v.at, element_token=two[1]); time.sleep(.1); check("the second of two with the same name", s.state()["removed"] == "second", s.state())
        v = look(s); t = row(v, "Button", "Next")["element_token"]; a, b = (h.call("click", **v.at, element_token=t) for _ in range(2)); check("a button that changed its words is not pressed a second time", a["ok"] and "now says 'Send order'" in b["text"] and s.state()["next"] == 1, (a, b))
        check("nor one that is greyed out", "disabled" in h.call("click", **v.at, element_token=row(look(s), "Button", "Not now")["element_token"])["text"] and "greyed out" in error(java.menu, s.hwnd, ["File", "Print"]))
        check("a menu tells what is in it, and does not guess", java.menu(s.hwnd, ["File", "Export"]) == [["File", "Export", "As a table"], ["File", "Export", "As text"]] and "is not in this menu" in error(java.menu, s.hwnd, ["File", "Sav"]))
        r = run(s, "Write it at the end and save it", 'click <Name>\nkey end\ntype "!?"\nkey backspace\nclick <Save>\ndone shows "note" "Saved."'); check("typing at the cursor, and a key", r["S"].get("name") == "Bässe Ω 日本!", r)
        a = h.call("press_key", **v.at, key="enter"); check("enter in a field: it says that it cannot", not a["ok"] and "enter cannot be pressed" in a["text"], a)
        a = h.call("set_value", **v.at, element_token=row(look(s), "Edit", "Note")["element_token"], value="x" * 1200); check("too long for the bridge: it says so and changes nothing", "at most" in a["text"] and row(look(s), "Edit", "Note")["value"] == "one\ntwo", a)
        for role, name, value, key, got in (("Slider", "Level", "50%", "level", 50), ("Spinner", "Count", "12", "count", 12), ("Slider", "Level", "300", "level", 50), ("ComboBox", "", "Train", "way", "Courier")):
            v = look(s); a = h.call("set_value", **v.at, element_token=row(v, role, name)["element_token"], value=value); time.sleep(.1); check(f"{name or 'the drop-down'} to {value}", s.state()[key] == got and a["ok"] == (value in ("50%", "12")), (a, s.state()))
        r = run(s, "What is on the other page", 'click <History>\nlook', lambda b: f'click {num("Only here")}\ndone shows "here 1" "Done."'); check("another page of it", r["S"].get("here") == 1, r); run(s, "Back", 'click <Order>\ndone "Back."')
        over = subprocess.Popen([sys.executable, str(LAB / "tk_window.py"), str(folder / "cover.json"), "cover", "1500x1100+0+0"], creationflags=0x08000000); until(lambda: (folder / "cover.json").exists(), 15); time.sleep(.5)
        r = run(s, "Louder", 'click <Louder>\ndone shows "volume 2" "Louder."'); check("behind another window as well", r["S"]["volume"] == 2, r); over.kill()
        # a dialog that comes up from a press: Java answers nobody until he has answered it
        r = run(s, "Move it to May", 'click <Ask me>\ndone "Moved."'); turn = r.get("turn"); check("the program asks something: his turn", r["status"] == "fail" and r["say"].startswith("Your turn: this program asks") and turn and turn.kind == "java" and turn.state() == "there", r)
        check("until then it says why nothing goes", "until he has answered" in h.call("get_window_state", **v.at)["text"])
        box = next((x for x in java.dialogs(s.p.pid)), 0); u.PostMessageW(w.HWND(box), 0x10, 0, 0)        # he closes it
        check("he closed it: it goes on", until(lambda: turn.state() == "clear") and s.state()["answer"] == "no" and look(s).rows, s.state())
        a = time.perf_counter(); v = look(s); r = h.call("click", **v.at, element_token=row(v, "Button", "Hang")["element_token"]); b = time.perf_counter(); x = h.call("get_window_state", **v.at); d = time.perf_counter()
        check(f"a program that hangs: given up after {b - a:.1f} s and {d - b:.1f} s, and nobody says it worked", "nobody knows whether" in r["text"] and java.HUNG in x["text"] and b - a < 1.8 and d - b < 1.3, (r, x))
        check("it is back later, pressed once", until(lambda: h.call("get_window_state", **v.at)["ok"], 9) and until(lambda: s.state()["hangs"] == 0), s.state())
        check("no helper is left when the program ends", (p := java.program(s.hwnd).p) and (s.close() or until(lambda: p.poll() is not None)))

    def long(s):
        until(lambda: java.dialogs(s.p.pid)); warm = lambda: Desktop.warm(types.SimpleNamespace(warmed=None, eyes=None), s.hwnd)
        closed, java.gaming.closed = java.gaming.closed, lambda *a, **b: "private"; warm(); java.gaming.closed = closed; check("a window he keeps private is not asked about ahead either", java.program(s.hwnd).p is None); warm(); asks = java.program(s.hwnd).p
        t = time.perf_counter(); v = look(s); print(f"first look when it was in front before: {1000 * (time.perf_counter() - t):.0f} ms"); check("what asks it runs before he does", asks and asks.poll() is None)
        check("a question that was open already is read with the window", {"Yes", "No"} <= {e["label"] for e in v.rows.values()} and "Really move the order to May?" in v.text, v.describe()[-600:])
        a = h.call("click", **v.at, element_token=row(v, "Button", "Louder")["element_token"]); check("nothing behind it is pressed", "has to be answered first" in a["text"] and "volume" not in s.state(), a)
        r = run(s, "Yes, move it", 'click <Yes>\ndone "Moved."'); check("and answered", until(lambda: s.state().get("answer") == "yes"), r)
        took = []
        for _ in range(5): t = time.perf_counter(); v = look(s); took.append(1000 * (time.perf_counter() - t))
        print(f"with a table of 5000 rows a look takes {sorted(took)[2]:.0f} ms (middle of 5), {len(v.rows)} rows"); check("a long table is told in part, and that is said", len(v.rows) < 260 and "more rows of this table" in v.describe())
        t = time.perf_counter(); r = run(s, "Take person 4321", 'scroll to "Person 4321"\nlook', lambda b: f'click {num("Person 4321")}\ndone shows "person" "Done."'); check(f"a row far below, {time.perf_counter() - t:.1f} s", r["S"].get("person") == "Person 4321", r)
        one = lambda: next(e["label"] for e in look(s).rows.values() if e["role"] == "DataItem")
        a = one(); r = run(s, "Up in the table", 'scroll up\ndone "Up."', 'done "Up."'); b = one(); check("the wheel, without the mouse", a != b and int(a.split()[1].strip(",")) - int(b.split()[1].strip(",")) in range(9, 40), (a, b))
        r = h.call("scroll", **v.at, direction="up", amount=50); check("to the top", one().startswith("Ada"), one()); r = h.call("scroll", **v.at, direction="up", amount=1); check("at the end it says so", not r["ok"] and "any further" in r["text"], r)

    def big(s):                                 # a German Java as well: there the action of a menu entry is not called click
        until(lambda: s.state().get("big")); t = time.perf_counter(); v = look(s); print(f"1,500 buttons and 2,000 menu entries: first look {time.perf_counter() - t:.1f} s, {len(v.rows)} rows")
        check("a window too big to be read in time is read as far as it goes, and that is said", "too big to be read" in v.text and row(v, "Edit", "Name")["value"] == "a😀bc", v.text[-300:])
        r = run(s, "Take that entry", 'menu M30 > Entry 30 7\ndone shows "entry 30 7" "Done."'); check("one of 2,000 menu entries", r["status"] == "done" and r["S"].get("entry") == "30 7", r)
        r = run(s, "Write at the end", 'click <Name>\nkey end\ntype "Z😀"\nclick <Save>\ndone "Done."'); check("what stood there with an emoji in it stays as it was", r["S"].get("name") == "a😀bcZ😀", r)
        v = look(s); h.call("click", **v.at, element_token=next(e["element_token"] for e in v.rows.values() if str(e["value"]).startswith("0123"))); a = h.call("type_text", **v.at, text="new"); r = run(s, "Save", 'click <Save>\ndone "Saved."')
        check("a part of a long text is marked: nothing behind it gets lost", "Nothing was changed" in a["text"] and r["S"]["note"] == "0123456789" * 500, (a, len(r["S"]["note"])))
        r = run(s, "Open a file", 'click <Open file>\ndone "Open."'); turn = r.get("turn"); check("Windows' own window for a file is his turn as well", turn and turn.kind == "java" and turn.state() == "there", r)
        for x in java.dialogs(s.p.pid): u.PostMessageW(w.HWND(x), 0x10, 0, 0)
        check("and then it goes on", until(lambda: turn and turn.state() == "clear", 5) and until(lambda: s.state().get("file") == "null") and look(s).rows, s.state().get("file"))

    for part, how in ((off, dict(on=False)), (works, dict(on=False)), (long, {}), (big, dict(more=["-Duser.language=de"]))):            # in the second one only the line in the file switches it on
        java.switch(part is works); s = Shop(exe, folder, *("5000", "ask") * (part is long), *("5", "big") * (part is big), **how)
        try: part(s)
        except Exception: check(part.__name__ + " went through", False, traceback.format_exc()[-1500:])
        finally: s.close()
    java.switch(True); s = Shop(exe, folder, on=False, more=("--limit-modules", "java.desktop,jdk.compiler"))          # the line in the file is still there
    said = s.p.stderr.read(4000).decode("utf-8", "replace") if s.p.poll() is not None else "it runs"; s.close(); print("a cut-down Java with that line:", " ".join(said.split())[:160])
    java.switch(False); check("switched off again", not java.listed())
    check("the mouse and the window in front are as before", where() == before, (before, where())); h.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as x:
        plain(Path(x)); reads()
        if "plain" not in sys.argv:
            if exe := jdk(): windows(exe, Path(x))
            else: print("no JDK here, so no window was tried")
        java.close()
    print(f"{sum(good)} good, {len(good) - sum(good)} bad"); sys.exit(not all(good))
