"""The hard controls, without a model: the steps a model would write, run on a practice window (controls.ps1), one with Windows' own menus, and a page (controls.html).
What counts is what each of them says about itself afterwards, and that the window in front was never asked to change.

    python lab/aside.py lab/controls_test.py [asks|window|old|page]
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, page, undo
from desk import Desk; from hands import Hands; from pilot import TerpPilot, Stop, Window
from steps import short
from pilot import Halt
from types import SimpleNamespace as Fake

good, only = [], sys.argv[1:] or ["asks", "window", "old", "page"]


class Quiet(Hands):
    """The driver, counting how often a window was asked to come to the front."""
    front = 0
    def call(self, tool, **a):
        self.front += tool in ("bring_to_front", "invoke_menu")
        try: return super().call(tool, **a)
        except (OSError, RuntimeError): print("driver gone:", self.p.poll(), tool, a); raise


class Bench:
    def __init__(self, hands, window, state):
        self.hands, self.w, self.state, self.asked, self.yes = hands, window, state, [], True
        self.L = TerpPilot(hands, type("Brain", (), dict(short=True))(), lambda what, chosen: (self.asked.append(what), self.yes)[1])
        self.L.steps, self.L.waited, self.L.first, self.L.focus_ms, self.L.began, self.L.served, self.L.told = [], 0.0, None, 0.0, time.perf_counter(), 0, []

    def id(self, role, name):
        rows = self.w.body if hasattr(self.w, "body") and self.w.body else [dict(r, id=i) for i, r in self.w.rows.items()]
        hits = [r["id"] for r in rows if r["role"] == role and (r.get("label") or "").startswith(name)]
        if not hits: raise KeyError(f"no {role} {name!r} is told")
        return hits[0]

    def do(self, name, step, right=None, refuses=None, wait=1.2, asks=None):
        """step: as a model writes it, with {Role:Name} for a control's number. right: what must be true of the state afterwards. refuses: what the refusal must say."""
        self.asked.clear(); why = ""; t = time.perf_counter()
        try:
            self.w.read()
            while "{" in step:
                a, _, rest = step.partition("{"); it, _, b = rest.partition("}"); step = a + str(self.id(*it.split(":"))) + b
            read = time.perf_counter(); self.L.act(short(step), self.w)
        except (Stop, KeyError, PermissionError, ValueError) as e: why = f"{type(e).__name__}: {e}"
        ms, end = 1000 * (time.perf_counter() - t), time.perf_counter() + wait
        took = lambda: right is None or bool(right(self.state()))
        while not (ok := took()) and time.perf_counter() < end: time.sleep(.03)
        ok = ok and (refuses.casefold() in why.casefold() and bool(why) if refuses is not None else not why) and (asks is None or bool(self.asked) == asks)
        good.append(ok); print("PASS" if ok else "FAIL", f"{name:44}{ms:6.0f} ms with reading", ("| " + why[:230]) if why and not ok else "", "" if ok else {k: v for k, v in self.state().items() if k not in ("cells",)}, flush=True)

    def stopped(self, name, step, open_, gone):
        """He says stop while the step runs, as soon as open_ is true."""
        was, hit = self.L.check, False
        def check():
            if open_(): raise Halt()
        self.L.check = check
        try: self.do("", step)
        except Halt: hit = True
        finally: self.L.check = was
        time.sleep(.3); self.w.read(); ok = hit and gone(self.w); good.append(ok); print("PASS" if ok else "FAIL", name, "" if hit else "| it was over before the stop", flush=True)

    def tells(self, name, test):
        end = time.perf_counter() + .8              # what a key press does is seen a moment later on a busy PC
        while not (ok := bool(test(self.w.read()))) and time.perf_counter() < end: time.sleep(.05)
        good.append(ok); print("PASS" if ok else "FAIL", name, flush=True)


def popup():
    """A command in place of a submenu must not run, even if its name fits."""
    from unittest.mock import patch
    sent = []
    w = Fake(at=dict(window_id=1, pid=1), snapshot=1, hands=Fake(call=lambda *a, **k: dict(ok=True)))
    item = Fake(CurrentName="Archive", CurrentIsEnabled=True)
    for kind in (knobs.POPUP, "Menu"):
        u = Fake(IsWindowEnabled=lambda h: True, IsWindowVisible=lambda h: False, GetMenuState=lambda *a: 0x80, PostMessageW=lambda h, m, key, b: sent.append(key) or True)
        def ticked(*args):
            nonlocal stopped, command
            if change == "stop": stopped = True
            if change == "replace": item.CurrentName, command = "Delete", 8
            return False
        def check():
            if stopped: raise PermissionError
        with patch.multiple(knobs, u=u, native=Fake(kind=lambda h: kind), java=lambda h: None, tops=lambda pid: next(shown),
                            entries=lambda m: [(label, True, None, command)], send=lambda *a: 3, uia=lambda: [Fake(ElementFromHandle=lambda h: item)],
                            elements=lambda *a: [item], opener=lambda el: None, ticked=ticked, invoke=lambda el: sent.append(knobs.ENTER)):
            for change, label, path in (("submenu", "Archive", ["Archive", "This month"]), ("stop", "Archive", ["Archive"]),
                                        ("replace", "Archive", ["Archive"]), ("ordinary", "Archive", ["Archive"]),
                                        ("prefix", "Delete", ["Dele"]), ("prefix", "Delete", ["Del"]), ("ordinary", "Delete", ["Delete"])):
                stopped, command, item.CurrentName = False, 7, label
                sent.clear(); shown = iter([[], [2]])
                try: done = knobs.menu(w, path, dict(role="ListItem", element_index=1), check) == []
                except (ValueError, PermissionError) as e:
                    if change == "prefix" and "is not in this menu" not in str(e): raise
                    done = False
                ok = (done, sent) == ((True, [knobs.ENTER]) if change == "ordinary" else (False, []))
                good.append(ok); print("PASS" if ok else "FAIL", kind, change, path, sent)


def asks():
    """What has to be asked about first, without a window."""
    popup()
    L = TerpPilot(None, type("Brain", (), dict(short=True))(), None)
    def risk(step, role="ListItem", label="notes.txt", page=False, app="x.exe"):
        w = Fake(rows={5: dict(role=role, label=label)}, app=app, at=dict(window_id=0, pid=0), url="", blind=False)
        if page: w.tap, w.read, w.cursor = 1, lambda: w, lambda: None
        try: return L.risk(short(step), w)
        except Stop as e: return str(e)         # not done at all is as good as asked: a right click in a terminal can paste
    combo, tree = dict(role="ComboBox", label="Plan", page=True), dict(role="TreeItem", page=True)
    for step, ask, how in (("menu 5: Delete", True, {}), ("menu 5: Rename", False, {}), ("menu 5: D&elete", True, {}), ("menu File > D&elete it", True, {}), ("menu 5: Clear  all", True, {}), ("menu File > Export", False, {}),
                           ("menu 5: Paste", True, dict(app="WindowsTerminal.exe")), ("menu Edit > Paste", True, dict(app="WindowsTerminal.exe")),       # what is pasted there can run
                           ('set 5 "Team"', False, combo), ('set 5 "D&elete account"', True, combo), ('set 5 "Delete everything in this whole account"', True, combo), ('set 5 "please do not send it to anybody before May"', False, combo),
                           ('set 5 "open"', True, dict(tree, label="Send now")), ('set 5 "open"', False, dict(tree, label="Projects"))):
        ok = bool(risk(step, **how)) == ask; good.append(ok); print("PASS" if ok else "FAIL", f"{'asks' if ask else 'does not ask'}: {step}", how or "")
    for text, want in (("March third", dict(m=3, d=3)), ("March twenty-first", dict(m=3, d=21)), ("March 3 at noon", dict(m=3, d=3, h=12, mi=0)), ("3 PM on January 5", dict(m=1, d=5, h=3, pm=1)), ("March 3 at 5", None), ("5 o'clock on March 3", None), ("March 3, half past 2", None)):
        try: got = knobs.wish(text)             # all of it or nothing: the 5 of "at 5" was once the year 2005
        except ValueError: got = None
        good.append(got == want); print("PASS" if got == want else "FAIL", f"a date in words: {text}", "" if got == want else got)
    from outside import Outside
    for step in ("menu 5: Always allow", 'set 5 "Always allow"', 'set 5 "Al&low"'):
        ok = bool(Outside.risk(Fake(shown=Outside.shown), short(step), Fake(rows={5: dict(role="ComboBox", label="Access")}, app="", url=""))); good.append(ok); print("PASS" if ok else "FAIL", "another program is held back:", step)
    slider()


def slider():
    """A page rounds a tap to the nearest ten, but does not say how big its steps are."""
    from unittest.mock import patch
    q = Fake(CurrentMinimum=0, CurrentMaximum=100, CurrentSmallChange=0, SetValue=lambda value: None)
    r = dict(role="Slider", el=Fake(CurrentHasKeyboardFocus=True, CurrentBoundingRectangle=Fake(left=0, right=101, top=0, bottom=10)))
    def key(k, stay=None):
        if stay: stay()
        keys.append(k)
        q.CurrentValue += 10 if k == "right" else -10
        if change == "focus": r["el"].CurrentHasKeyboardFocus = False
    p = Fake(point=lambda r: None, tap=lambda x, y: setattr(q, "CurrentValue", 10 * round(x / 10)), key=key,
             quit=lambda: bool(keys) and change == "stop", had_stop=lambda: False)
    with patch.multiple(knobs, pattern=lambda *a: q, uia=lambda: (None, Fake(IUIAutomationRangeValuePattern=None)), until=lambda test, wait: test(), time=Fake(sleep=lambda s: None)):
        change, keys = "", []
        for value in ("48%", "50%", "52%"):
            q.CurrentValue = 0
            try: ok = knobs.page_put(p, r, value) and q.CurrentValue == 50
            except ValueError: ok = False
            good.append(ok); print("PASS" if ok else "FAIL", "nearest step to", value, q.CurrentValue)
        for change in ("stop", "focus"):
            q.CurrentValue, keys = 0, []
            try: knobs.page_put(p, r, "48%"); ok = False
            except ValueError: ok = keys == ["left"]
            good.append(ok); print("PASS" if ok else "FAIL", "no second arrow after", change, keys)
        q.CurrentValue, keys = 0, []
        p.point = lambda r: setattr(q, "CurrentValue", 50)
        p.tap = lambda *a: keys.append("tap")
        ok = knobs.page_put(p, r, "50%") and not keys
        good.append(ok); print("PASS" if ok else "FAIL", "a slow SetValue needs no tap", keys)


def windows(hands, old=False):
    os.environ["CONTROLS_OLD"] = "1" if old else ""
    d = Desk("old" if old else "controls", "controls.ps1")
    try:
        hwnd = next(x["window_id"] for x in hands.call("list_windows")["data"]["windows"] if x["pid"] == d.pid and x["title"] == "Control Room")
        w = Window(hands, d.pid, hwnd); b = Bench(hands, w, d.state); last = lambda what: lambda s: s["did"][-1:] == [what]
        t = time.perf_counter(); w.read(); print(f"     {'old menus' if old else 'window'}: read in {1000 * (time.perf_counter() - t):.0f} ms, {len(w.rows)} controls, {len(w.describe())} characters")
        if old:
            b.tells("the menu bar is told without opening it", lambda w: '["File", "Export", "As PDF"]' in w.describe())
            b.do("menu bar, submenu", "menu File > Export > As PDF", last("File > Export > As PDF"))
            b.do("an entry with three dots", "menu File > Close all", last("File > Close all"))
            b.do("a grey entry is not chosen", "menu File > Export > As CSV", last("File > Close all"), refuses="greyed out")
            b.do("an entry with a check mark", "menu File > Ruler", last("File > Ruler"))
            b.do("the menu alone tells which are on", "menu File", lambda s: b.L.told[-1:] == ["In that menu: New, Export, Close all, Ruler"]); b.do("the other way round", "menu File > Ruler", last("File > Ruler"))
            b.do("an entry that is not there: says what is", "menu File > Print", refuses="Close all")
            b.do("right-click menu", "menu {ListItem:photo}: Open", lambda s: s["did"][-1:] == ["Open"] and s["file"] == "photo.png")
            b.do("right-click menu, submenu", "menu {ListItem:notes}: Move to > Archive", lambda s: s["did"][-1:] == ["Move to > Archive"] and s["file"] == "notes.txt")
            b.do("right-click menu, a grey entry", "menu {ListItem:notes}: Rename", last("Move to > Archive"), refuses="greyed out")
            b.yes = False; b.do("deleting from it asks first", "menu {ListItem:notes}: Delete", last("Move to > Archive"), refuses="Delete: notes.txt", asks=True)
            b.yes = True; b.do("and is done after a yes", "menu {ListItem:notes}: Delete", last("Delete"), asks=True)
            b.stopped("stop while its menu is open: it closes", "menu {ListItem:notes}: Move to > Archive", lambda: [h for h in knobs.tops(d.pid) if knobs.native.kind(h) == knobs.POPUP], lambda w: not [h for h in knobs.tops(d.pid) if knobs.native.kind(h) == knobs.POPUP] and d.state()["did"][-1] == "Delete")
            knobs.u.EnableWindow(hwnd, False); b.do("nothing is chosen behind a dialog that is open", "menu File > New", last("Delete"), refuses="dialog", wait=.4); knobs.u.EnableWindow(hwnd, True)
            before = list(d.state()["did"])
            unchanged = lambda s: s["did"] == before and before.count("Delete") == 1
            b.do("a neutral prefix cannot pick Delete", "menu {ListItem:notes}: Dele", unchanged, refuses="is not in this menu", asks=False)
            b.do("Del means Share in Danish and cannot pick Delete", "menu {ListItem:notes}: Del",
                 lambda s: unchanged(s) and b.asked == ["Del: notes.txt"], refuses="is not in this menu", asks=True)
            return
        b.tells("what comes after a long table is told", lambda w: any(r["role"] == "TabItem" and r["label"] == "Shipping" for r in w.rows.values()))
        b.do("menu, submenu", "menu File > Export > As PDF", last("File > Export > As PDF"))
        b.do("menu, three deep", "menu File > Export > More formats > As XML", last("File > Export > More formats > As XML"))
        b.do("an entry with a check mark", "menu View > Ruler", last("View > Ruler"))
        b.do("the menu alone tells which are on", "menu View", lambda s: b.L.told[-1:] == ["In that menu: Compact, Wide, Ruler (on)"]); b.do("the other way round", "menu View > Ruler", last("View > Ruler"))
        b.do("menu title alone", "menu File"); b.tells("and what is in it is told from then on", lambda w: '["File", "Close all"]' in w.describe() and not [r for r in w.rows.values() if r["label"] == "Close all"])
        b.do("right-click menu", "menu {ListItem:photo}: Rename", lambda s: s["did"][-1:] == ["Rename"] and s["file"] == "photo.png")
        b.do("right-click menu, submenu", "menu {ListItem:notes}: Move to > Archive", lambda s: s["did"][-1:] == ["Move to > Archive"] and s["file"] == "notes.txt")
        b.do("an entry that is not there: says what is", "menu {ListItem:notes}: Print", refuses="Move to"); b.tells("and the menu is closed again", lambda w: not [r for r in w.rows.values() if r["label"] == "Rename"])
        b.yes = False; b.do("deleting from it asks first", "menu {ListItem:notes}: Delete", last("Move to > Archive"), refuses="Delete: notes.txt", asks=True); b.yes = True
        b.do("split button, its arrow", "menu {Button:Save}: Save as draft", lambda s: s["did"][-1:] == ["Save > Save as draft"] and "Save" not in s["did"])
        b.do("drop-down, far down a long list", 'set {ComboBox:Country} "Portugal"', lambda s: s["country"] == "Portugal")
        b.do("drop-down that also takes text", 'set {ComboBox:City} "Paris"', lambda s: s["city"] == "Paris")
        b.do("date", 'set {ComboBox:Due} "2027-01-15"', lambda s: s["due"] == "2027-01-15")
        b.do("date in words, from the 31st to a short month", 'set {ComboBox:Due} "January 31, 2027"', lambda s: s["due"] == "2027-01-31")
        b.do("  ", 'set {ComboBox:Due} "28 Feb 2028"', lambda s: s["due"] == "2028-02-28")
        b.do("no date at all", 'set {ComboBox:Due} "soon"', lambda s: s["due"] == "2028-02-28", refuses="not a date")
        b.do("time", 'set {ComboBox:Start} "2:30 PM"', lambda s: s["start"] == "14:30")
        b.do("number box, and nothing is sent by its Enter", 'set {Edit:Copies} "42"', lambda s: s["copies"] == 42 and "Send" not in s["did"])
        b.do("number box, more than it takes", 'set {Edit:Copies} "900"', refuses="500")
        b.do("slider in its own units", 'set {Slider:Volume} "150"', lambda s: s["volume"] == 150)
        b.do("slider in percent", 'set {Slider:Volume} "25%"', lambda s: s["volume"] == 50)
        b.do("slider that goes below nothing", 'set {Slider:Balance} "-5"', lambda s: s["balance"] == -5); b.tells("and is told as it is", lambda w: any(r.get("value") == "-5" and r.get("range") == [-10, 10] for r in w.rows.values()))
        b.do("date, two digits for the year", 'set {ComboBox:Due} "1/15/27"', lambda s: s["due"] == "2027-01-15"); b.do("a day that does not exist", 'set {ComboBox:Due} "30 Feb 2027"', lambda s: s["due"] == "2027-01-15", refuses="not a date")
        b.do("half a date", 'set {ComboBox:Due} "tomorrow at 3"', lambda s: s["due"] == "2027-01-15", refuses="not a date")
        b.do("a box that steps through words", 'set {Edit:Grade} "Best"', lambda s: s["grade"] == "Best")
        b.do("check list", "click {CheckBox:Receipt}", lambda s: s["extras"] == ["Receipt"])
        b.do("tree, open", 'set {TreeItem:Projects} "open"', lambda s: "Projects" in s["open"])
        b.do("tree, pick what came up", "click {TreeItem:2026}", lambda s: s["folder"] == "Projects\\2026")
        b.do("tree, close", 'set {TreeItem:Projects} "closed"', lambda s: "Projects" not in s["open"])
        b.do("table, text", 'set {DataItem:Price Row 2} "99"', lambda s: s["cells"]["2"][1] == "99")
        b.do("table, the box that opens in a cell", "click {DataItem:Price Row 1}"); b.do("  what goes into it is kept, without an enter", 'set {Edit:Editing} "77"', lambda s: s["cells"]["1"][1] == "77", asks=False)
        was = d.state()["cells"]; b.L.past.begin(); b.do("  the same in another row", "click {DataItem:Price Row 2}"); b.do("  its box is given a price", 'set {Edit:Editing} "55"', lambda s: s["cells"]["2"][1] == "55", asks=False)
        b.do("  a row that says the same is opened", "click {DataItem:Price Row 1}"); b.do("  and has it too", 'set {Edit:Editing} "55"', lambda s: s["cells"]["1"][1] == "55"); b.L.past.done = b.L.past.done[:-2]; w.read(); told = undo.take(b.L, dict(do="undo"))
        b.tells("  undo that: the price of the row it was written into, and not of the one that is open now", lambda w: d.state()["cells"]["2"] == was["2"] and d.state()["cells"]["1"][1] == "55" or print("    ", told, d.state()["cells"], was))
        b.do("table, tick", "click {CheckBox:Ready Row 2}", lambda s: s["cells"]["2"][2])
        b.do("table, drop-down", 'set {ComboBox:Size Row 2} "L"', lambda s: s["cells"]["2"][3] == "L")
        b.do("tab that does not fit", "click {TabItem:Shipping}", lambda s: s["page"] == "Shipping")
        b.do("table, a row far down", 'scroll "Webcam 54"'); b.tells("is told now", lambda w: "Webcam 54" in w.describe())
        b.do("long list", 'scroll "Person 312"'); b.do("and picked", "click {ListItem:Person 312}", lambda s: s["person"] == 312)
        b.do("not there at all", 'scroll "Person 9999"', refuses="did not see")
        many = len(knobs.tops(d.pid)); b.stopped("stop while a menu is open: it closes", "menu File > Export > As PDF", lambda: len(knobs.tops(d.pid)) > many, lambda w: not [r for r in w.rows.values() if r["label"] == "Export"] and "As PDF" not in d.state()["did"][-1])
        d.p.kill(); d.p.wait(5); w.read = lambda: w; b.state = dict; b.do("the program is gone", "menu File > Close all", refuses=" ")
    finally:
        d.close()


def web(hands):
    import lab_chrome as lc
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=LAB)); threading.Thread(target=s.serve_forever, daemon=True).start()
    p, hwnd = lc.start(hands, f"http://127.0.0.1:{s.server_address[1]}/controls.html"); time.sleep(2.5); hands.front = 0
    try:
        w = page.Page(hands, p.pid, hwnd); w.app = "chrome.exe"
        tab = lc.Tab(next(x for x in lc.pages() if "controls" in x["url"])["webSocketDebuggerUrl"]); state = lambda: json.loads(tab.js("JSON.stringify(S)"))
        b = Bench(hands, w, state); last = lambda what: lambda s: s["did"][-1:] == [what]
        b.do("page: the browser's own drop-down", 'set {ComboBox:Country} "Portugal"', lambda s: s["country"] == "Portugal")
        b.do("page: an option it does not have", 'set {ComboBox:Country} "Narnia"', lambda s: s["country"] == "Portugal", refuses="Albania")
        b.yes = False; b.do("page: an option that deletes would ask", 'set {ComboBox:Plan} "Delete account"', lambda s: s["plan"] == "Free", refuses="Delete account: Plan", asks=True); b.yes = True
        b.do("page: nor is it picked by a part of its name", 'set {ComboBox:Plan} "account"', lambda s: s["plan"] == "Free", refuses="whole name", asks=False)
        b.do("page: drop-down with suggestions", 'set {ComboBox:City} "Paris"', lambda s: s["city"] == "Paris")
        b.do("page: drop-down the page has made", 'set {ComboBox:Plan} "Team"', lambda s: s["plan"] == "Team")
        t = time.perf_counter(); b.do("page: a search box is only typed into", 'set {ComboBox:Search} "lamps"', lambda s: s["search"] == "lamps" and "went off to lamps" not in s["did"]); ok = time.perf_counter() - t < .6; good.append(ok); print("PASS" if ok else "FAIL", "page: and nobody waits for its suggestions")
        b.do("page: and Enter searches, without a question", "key enter", last("searched lamps"), asks=False)
        b.do("page: date", 'set {Edit:Due} "2027-01-15"', lambda s: s["due"] == "2027-01-15")
        b.do("page: date in words", 'set {Edit:Due} "March 3, 2027"', lambda s: s["due"] == "2027-03-03")
        knobs.months(); day = "2027-04-03" if knobs.months.day_first else "2027-03-04"; ninth = day[:8] + "09"        # 3/4 is read the way this PC writes dates
        b.do("page: date, two digits for the year", 'set {Edit:Due} "3/4/27"', lambda s: s["due"] == day); b.do("page: a day that does not exist", 'set {Edit:Due} "30 Feb 2027"', lambda s: s["due"] == day, refuses="not a date")
        b.do("page: one field of it", 'set {Spinner:Day Due} "9"', lambda s: s["due"] == ninth)
        b.do("page: time", 'set {Spinner:Hours Start} "14:30"', lambda s: s["start"] == "14:30")
        b.do("page: date and time", 'set {Edit:Meeting} "2027-02-01T16:45"', lambda s: s["meet"] == "2027-02-01T16:45")
        b.tells("page: and both say so when they are read", lambda w: {ninth, "2027-02-01T16:45"} <= {r["value"] for r in w.rows.values() if r["role"] == "Edit"})
        b.tells("page: a month is read, though its field says December", lambda w: "2026-12" in [r["value"] for r in w.rows.values()]); b.do("page: month", 'set {Edit:Month} "2027-03"', lambda s: s["mon"] == "2027-03")
        b.do("page: midnight", 'set {Edit:Meeting} "2027-02-01T00:00"', lambda s: s["meet"] == "2027-02-01T00:00"); b.tells("page: which is not an empty field", lambda w: "2027-02-01T00:00" in [r["value"] for r in w.rows.values()])
        b.do("page: one field emptied, the others stay", 'set {Spinner:Day Due} ""', lambda s: s["due"] == ""); b.do("page: and filled again", 'set {Spinner:Day Due} "9"', lambda s: s["due"] == ninth)
        b.do("page: number box", 'set {Spinner:Copies} "42"', lambda s: s["copies"] == "42")
        b.do("page: slider", 'set {Slider:Volume} "150"', lambda s: s["volume"] == "150")
        b.do("page: slider the page has drawn", 'set {Slider:Warmth} "3500"', lambda s: s["warmth"] == 3500)
        b.do("page: menu behind a button", "menu {Button:File}: Export > As PDF", last("File > Export > As PDF"))
        b.do("page: arrow of a split button", "menu {Button:More save}: Save as draft", lambda s: s["did"][-1:] == ["Save > Save as draft"] and "Save" not in s["did"])
        b.do("page: an entry that has its shortcut behind its name", "menu {ListItem:photo}: Pin", last("photo.png: Pin (Ctrl+Shift+P)"))
        b.do("page: its own right-click menu", "menu {ListItem:photo}: Move to > Archive", last("photo.png: Move to > Archive"))
        b.do("page: an entry that is not there", "menu {ListItem:photo}: Print", refuses="Rename"); b.tells("page: and the menu is closed again", lambda w: not [r for r in w.body if r["role"] == "MenuItem"])
        had = knobs.tops(p.pid); b.do("page: the browser's own menu, an entry it does not have", "menu {Button:Save}: Nonsense", refuses="in this menu"); time.sleep(.3); b.tells("page: and it is closed again", lambda w: knobs.tops(p.pid) == had)
        b.stopped("page: stop while its menu is open: it closes", "menu {ListItem:photo}: Move to > Inbox", lambda: any(r["role"] == "MenuItem" for r in w.body), lambda w: not [r for r in w.body if r["role"] == "MenuItem"] and "Inbox" not in str(state()["did"]))
        b.yes = False; b.do("page: deleting from it asks first", "menu {ListItem:photo}: Delete", last("photo.png: Move to > Archive"), refuses="Delete: photo.png", asks=True); b.yes = True
        b.do("page: a press that brings up a bubble", "click {Button:What is}", last("info"))
        b.do("page: the button the bubble lies on", "click {Button:Apply}", last("applied"))
        b.do("page: tree, open", 'set {TreeItem:Projects} "open"', lambda s: "Projects" in s["open"])
        b.do("page: tree, deeper", 'set {TreeItem:2026} "open"', lambda s: "2026" in s["open"])
        b.do("page: the open item itself, not one in it", "click {TreeItem:Projects}", lambda s: s["folder"] == "Projects")
        b.do("page: tree, close", 'set {TreeItem:Projects} "closed"', lambda s: "Projects" not in s["open"])
        b.do("page: tab that does not fit", "click {TabItem:Shipping}", lambda s: s["page"] == "Shipping")
        b.do("page: a list that loads as it is scrolled", 'scroll "Person 93"', lambda s: s["loaded"] >= 100); b.do("page: and picked", "click {Button:Person 93}", lambda s: s["person"] == "Person 93")
        b.do("page: plain scrolling reaches the list", "scroll down")
        b.do("page: not there at all", 'scroll "Person 9999"', refuses="did not see")
        tab.close()
    finally:
        lc.stop()


if __name__ == "__main__":
    h = Quiet("controls"); h.call("set_agent_cursor_enabled", enabled=False)
    try:
        if "asks" in only: asks()
        for name, do in (("window", windows), ("old", lambda h: windows(h, True)), ("page", web)):
            if name in only:
                do(h); good.append(h.front == 0); print("PASS" if h.front == 0 else "FAIL", f"{name}: no window was asked to come to the front ({h.front} times)"); h.front = 0
    finally:
        h.close()
    print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
