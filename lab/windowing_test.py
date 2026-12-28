"""Windows by voice: which are open, going to one, its size and place, the taskbar, and closing.

    python lab/windowing_test.py                               the words, and what is done with stand-in windows
    python lab/aside.py lab/windowing_test.py window           on real practice windows on a hidden desktop
"""
from here import LAB, ROOT, SCRATCH
import os, subprocess, sys, tempfile, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import gaming, native, page, pc, privacy, reflex, system, undo, windowing, host as hosting
from pc import Trouble
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more if not ok else "", flush=True)
    bad.append(what) if not ok else None


def fails(do, says=""):
    try: do(); return False
    except Trouble as e: return says in str(e)


class Me:
    guest, waited, halted = None, 0.0, False
    def __init__(s): s.past, s.checks, s.stop = undo.Past(), 0, 10 ** 9
    def check(s):
        s.checks += 1
        if s.checks > s.stop: raise RuntimeError("stopped")


class Desktop:
    seen = {}
    def __init__(s): s.rows, s.front, s.shut, s.refuse = [], None, set(), False
    def windows(s): s.rows.sort(key=lambda x: x["minimized"]); return list(s.rows)
    def front_of(s, x):
        if s.refuse: raise windowing.Stop("Windows kept another window in front of Signal.exe")
        x["minimized"] = False; s.rows.remove(x); s.rows.insert(0, x); s.front = x["window_id"]
    def allowed(s, pid): return True
    def private(s, h): return h in s.shut


class Host:
    said = ""
    def __init__(s): s.terppilot, s.desktop, s.addons, s.yes, s.asked = Me(), Desktop(), {}, True, []
    def approve(s, what, item="", many=()): s.asked.append((what, item, list(many))); return s.yes


def words_alone():
    h = Host(); d = windowing.Windowing(h); at = types.SimpleNamespace(at=dict(window_id=1, pid=1)); q = lambda t, win=at: d.quick(reflex.plain(t), win) or {}
    native.titles = lambda: [(1, 1, "a"), (2, 2, "b")]; system.program = lambda pid: {1: "chrome.exe", 2: "WINWORD.EXE"}[pid]
    for t, act in {"What windows are open?": "list", "which windows do I have open": "list", "list the open windows": "list", "read me the windows": "list", "show all windows": "list", "how many windows are open": "list", "what apps are running": "list",
                   "switch window": "last", "Go back to the last window.": "last", "the last window": "last", "previous window": "last", "switch to the other window": "last", "next window": "next", "can you go to the next window please": "next",
                   "restore the window": "restore", "bring the window back": "restore", "unmaximize this window": "restore", "open the start menu": "start", "start menu": "start", "close the start menu": "start",
                   "what's on the taskbar": "taskbar", "read the taskbar": "taskbar", "what's in the tray": "tray", "what is in the system tray": "tray", "close this window": "close", "close the window": "close", "close window": "close",
                   "close all the browser windows": "close all", "close all browser windows": "close all", "close all the Word windows": "close all", "close all of the Chrome windows": "close all", "close all the other windows": "close all", "close the other windows": "close all", "close every window": "close all"}.items(): check(t, q(t).get("act") == act, q(t))
    for t, (act, to, how) in {"make the window bigger": ("size", "bigger", None), "make the window a bit wider": ("size", "wider", "little"), "make this window smaller": ("size", "smaller", None), "make the window much smaller": ("size", "smaller", "lot"), "make the window taller a little bit": ("size", "taller", "little"),
                              "shrink the window": ("size", "smaller", None), "widen the window a bit": ("size", "wider", "little"), "move the window left a bit": ("move", "left", "little"), "move the window a bit to the right": ("move", "right", "little"), "nudge the window up": ("move", "up", None), "move the window down a lot": ("move", "down", "lot")}.items():
        s = q(t); check(t, (s.get("act"), s.get("to"), s.get("much")) == (act, to, how) and bool(s.get("more")) == (how is None), s)
    # talk, half sentences and what others answer
    for t in ("window", "windows", "the window", "what windows are", "what windows", "I closed all the windows because it was cold", "is the window open", "open the window", "close the windows in the kitchen", "what are windows", "Windows is open source", "switch windows to dark mode", "the next window of time is Friday",
              "next", "last", "the last window seat on the plane", "make it bigger", "make the text bigger", "make the window", "move the window", "move the mouse left a bit", "move it left a bit", "start", "click start", "the start menu is broken", "click the start button", "close all tabs", "close this tab", "close it", "close", "close all pop up windows", "close all the Photoshop windows",
              "what's on the menu", "what's in the train", "restore the file", "restore my windows backup", "bring it back", "the second one", "go to the second one", "the second window", "window two", "close the second one", "more", "the rest", "what else", "tell me more", "a bigger window", "show me the money", "we should close the window of opportunity",
              "go to the last tab", "minimize the window", "maximize the window", "don't close the window"): check(f"left alone: {t}", not q(t), q(t))
    for t, act in {"Could you minimize the current window?": "minimize", "maximise the active window": "maximize", "minimise the active window": "minimize", "maximize the current window": "maximize"}.items():
        hit = reflex.find(t, at); check(t, not q(t) and hit and (hit.kind, hit.value) == ("pc", act), hit)
    for t in ("maximize the current window in Chrome", "minimize the active window in the browser", "maximize the active window on this page"):
        check(t, not q(t) and not reflex.find(t, at))
    for t in ("minimize the other window", "maximize the current window in ten minutes", "maximize the current window of opportunity"): check(t, not reflex.find(t, at))
    for t in ("show desktop", "minimize everything", "hide all windows", "bring them back", "bring everything back", "restore the windows"):
        check(f"stays with system.py: {t}", any(p.fullmatch(reflex.plain(t)) for p, _ in system.CERTAIN) and not q(t), q(t))
    check("snapping stays there too", bool(system.SNAP.fullmatch("move the window left")) and list(hosting.ADDONS).index("windowing") > list(hosting.ADDONS).index("system"))
    check("another way to say it goes there", not q("bring back all the windows")); h.addons["system"] = 1; check("when it is on", q("bring back all the windows") == dict(do="sys", act="undo")); h.addons.clear()
    d.told_, d.at, d.here = [(1, 1), (2, 2)], time.time(), 1
    for t, n in {"go to the second one": 2, "switch to the first one": 1, "the second window": 2, "window two": 2, "open window 2": 2, "go to number 2": 2}.items(): check(f"after a list: {t}", (q(t).get("act"), q(t).get("n")) == ("to", n), q(t))
    check("after a list: close the second one", (q("close the second one").get("act"), q("close window two").get("n")) == ("close", 2)); check("after a list: more", q("more").get("act") == q("the rest").get("act") == "more")
    for t in ("the second one", "second", "number two", "two", "open the second result", "I want more", "more milk"): check(f"after a list, left alone: {t}", not q(t), q(t))
    far = types.SimpleNamespace(at=dict(window_id=9, pid=1)); check("in another window by now, the second one is something else", not q("open the second one", far) and not q("close the second one", far) and q("go to the second window", far).get("n") == 2)
    d.at -= 99; check("and after a while", not q("go to the second one") and not q("window two") and not q("more"))
    h.terppilot.guest = 1; check("another program is told nothing of it", not q("what windows are open") and not q("close this window") and fails(lambda: d.serve(dict(do="windowing", act="list"), at), "only the user"))


def sums():
    area = (0, 0, 1600, 800); g = windowing.grown
    check("bigger, around its middle", g((400, 200, 1200, 600), area, "bigger", 1 / 8) == (300, 150, 1300, 650), g((400, 200, 1200, 600), area, "bigger", 1 / 8))
    check("wider at the edge stays on the screen", g((0, 200, 800, 600), area, "wider", 1 / 8) == (0, 200, 1000, 600)); check("narrower", g((0, 0, 1600, 800), area, "narrower", 1 / 8) == (100, 0, 1500, 800))
    check("nothing is left to grow", g(area, area, "bigger", 1 / 4) == area); check("larger than the screen never shrinks by growing", g((-100, 0, 1700, 800), area, "wider", 1 / 8) == (-100, 0, 1700, 800))
    b = (0, 0, 800, 800)
    for _ in range(30): b = g(b, area, "smaller", 1 / 8)
    check("smaller has an end", b[2] - b[0] == 240 and b[3] - b[1] == 120, b); check("left and right on a second screen", g((-1500, 100, -700, 500), (-1600, 0, 0, 800), "wider", 1 / 8) == (-1600, 100, -600, 500))
    m = windowing.moved
    check("left", m((400, 200, 1200, 600), area, "left", 1 / 16) == (300, 200, 1100, 600)); check("up to the edge", m((40, 200, 840, 600), area, "left", 1 / 8) == (0, 200, 800, 600) and m((900, 0, 1580, 600), area, "right", 1 / 8) == (920, 0, 1600, 600))
    check("no further", m((0, 0, 800, 800), area, "up", 1 / 8) == (0, 0, 800, 800) == m((0, 0, 800, 800), area, "down", 1 / 8)); check("half off the screen is not pulled back", m((-50, 0, 700, 600), area, "left", 1 / 8) == (-50, 0, 700, 600))
    c = windowing.calls
    for app, title, want in (("chrome.exe", "(3) Inbox - Gmail - Google Chrome", ("Chrome", "Inbox - Gmail")), ("msedge.exe", "News and 3 more pages - Personal - Microsoft\u200b Edge", ("Edge", "News")), ("WINWORD.EXE", "Budget.docx - Word", ("Word", "Budget.docx")), ("EXCEL.EXE", "Excel", ("Excel", "")),
                             ("Code.exe", "app.py - site - Visual Studio Code", ("Visual Studio Code", "app.py - site")), ("ApplicationFrameHost.exe", "Bluetooth - Settings", ("Settings", "Bluetooth")), ("ApplicationFrameHost.exe", "Calculator", ("Calculator", "")), ("explorer.exe", "Downloads", ("File Explorer", "Downloads")), ("firefox.exe", "Weather \u2014 Mozilla Firefox", ("Firefox", "Weather"))):
        check(f"called: {title}", c(app, title) == want, c(app, title))
    for said, want in {"Google Chrome - 2 running windows": "Google Chrome", "Inbox - Outlook - 1 running window": "Outlook", "File Explorer pinned": "File Explorer", "Microsoft Edge - 1 running window pinned": "Microsoft Edge", "Editor - 1 ge\u00f6ffnetes Fenster": "Editor", "Discord": "Discord"}.items(): check(f"on the taskbar: {said}", windowing.buttons(said) == want, windowing.buttons(said))


def stand_ins():
    """Everything Windows would do is done to a few rows here."""
    h = Host(); d = windowing.Windowing(h); rows, desk = {}, h.desktop; do = lambda act, win=None, **more: d.serve(dict(more, do="windowing", act=act), win)
    asks, stuck, names = {}, set(), privacy.names
    def row(n, app, title, small=False, **more): rows[n] = dict(window_id=n, pid=100 + n, app_name=app, title=title, minimized=small, box=(100, 100, 900, 700), full=False, sizes=0x40000, **more); return rows[n]
    def fill(*some): desk.rows = list(some); desk.front = some[0]["window_id"] if some else None
    front = lambda: next((types.SimpleNamespace(at=dict(window_id=x["window_id"], pid=x["pid"]), app=x["app_name"]) for x in desk.rows if not x["minimized"]), None)
    A, B, C, D, E, F = row(1, "chrome.exe", "Inbox - Gmail - Google Chrome"), row(2, "WINWORD.EXE", "Budget.docx - Word"), row(3, "explorer.exe", "Downloads"), row(4, "Bitwarden.exe", "Vault of Kim"), row(5, "chrome.exe", "Gifts - Google Chrome (Incognito)"), row(6, "notepad.exe", "todo.txt - Notepad", True)
    names.shut = lambda n, url=None: "Bitwarden" if rows[n]["app_name"].startswith("Bitw") else None; names.hides = lambda app="", title="", url="": "Signal" if "Signal" in app + title else None; names.all = lambda: ["shop.example"] if desk.shut else []
    native.popups = lambda n: asks.get(n, []); native.home = lambda n: next((a for a, b in asks.items() if n in b), 0); native.covered = lambda n: False; page.tabs = lambda n: rows[n].get("tabs", [])
    def shut(act, n):
        if act == "restore": rows[n]["full"] = False; return
        if asks.get(n): raise Trouble("it asks something first: 'Save changes to Budget.docx?'")
        if n in stuck: raise Trouble("the window is still open; it may be asking something first")
        desk.rows.remove(rows[n])
    pc.frame = shut; gaming.closed = lambda n, *a: gaming.GAME if rows[n].get("game") else None
    system.u = types.SimpleNamespace(IsWindow=lambda n: any(x["window_id"] == n for x in desk.rows), IsIconic=lambda n: rows[n]["minimized"], IsZoomed=lambda n: rows[n]["full"], GetWindowLongW=lambda n, k: rows[n]["sizes"])
    undo.there = system.u.IsWindow; undo.look = lambda n: (n, "small" if rows[n]["minimized"] else "full" if rows[n]["full"] else "normal", rows[n]["box"], rows[n]["box"])
    made = []; undo.windows = lambda host, was, then=None, **more: made.append(was)
    # telling
    fill(A, B, C, D, E, F); said = do("list", front())
    check("front first, with numbers", said.startswith("6 windows are open. 1, Chrome: Inbox - Gmail, in front. 2, Word: Budget.docx. 3, File Explorer: Downloads."), said)
    check("a private one has no name", "4, a private window. 5, a private window." in said and "Vault" not in said and "Kim" not in said and "Bitwarden" not in said and "Gifts" not in said and "Incognito" not in said, said)
    check("the rest is asked for", said.endswith("Say more for the last one.") and do("more") == "6, Notepad: todo.txt, minimised." and do("more") == "That was all.", said)
    desk.shut = {1}; said = do("list", front()); check("a site on his private list is found by its address", "1, a private window, in front." in said and "Gmail" not in said, said); desk.shut = set()
    # going
    do("list", front()); check("the second one", do("to", front(), n=2) == "Word: Budget.docx." and desk.front == 2); check("the numbers stay those of the list", do("to", front(), n=1).startswith("Chrome") and desk.front == 1)
    check("a private one is brought up without a name", do("to", front(), n=4) == "A private window." and desk.front == 4); desk.refuse = True; check("nor when it fails", fails(lambda: do("to", front(), n=4), "did not come to the front")); desk.refuse = False
    check("a number that was not there", fails(lambda: do("to", front(), n=9), "only 6 windows")); fill(A, C, F); do("list", front()); fill(A, F); check("one that is closed by now", fails(lambda: do("to", front(), n=2), "closed by now"))
    F["pid"] = 7; check("its number belongs to another program by now", fails(lambda: do("to", front(), n=3), "closed by now")); F["pid"] = 106
    fill(A, B, C, F); check("last window goes to and fro", do("last", front()).startswith("Word") and do("last", front()).startswith("Chrome"))
    fill(A, B, C, F); check("next window goes round, and leaves the small one small", [do("next", front()).split(":")[0] for _ in range(4)] == ["Word", "File Explorer", "Chrome", "Word"] and F["minimized"]); check("then back to the last one", do("last", front()).startswith("Chrome"))
    fill(A); check("only one window", fails(lambda: do("last", front()), "no other window")); F["minimized"] = True; fill(A, F); check("a small one, when there is nothing else", do("next", front()) == "Notepad: todo.txt." and not F["minimized"])
    G = row(7, "WINWORD.EXE", "Save As"); asks[2] = [7]; fill(A, G, B); check("one that waits for its box is passed over for the box", do("last", front()).startswith("Word: Save As") and do("last", front()).startswith("Chrome")); asks.clear()
    # size and place
    area = types.SimpleNamespace(left=0, top=0, right=1600, bottom=800); pc.screens = lambda: [(1, area, area, True)]; pc.screen_of = lambda n: 1; pc.covers = lambda n: bool(rows[n].get("covers")); system.rect = lambda n, seen=False: rows[n]["box"]
    def put(n, box, screen=None):
        least = rows[n].get("least", 0); rows[n].update(full=False, box=(box[0], box[1], max(box[2], box[0] + least), box[3])); return max(0, least - box[2] + box[0]), 0
    system.put = put; fill(A); made.clear(); check("wider", do("size", front(), to="wider") is None and A["box"] == (0, 100, 1000, 700) and len(made) == 1 and d.told(dict(act="size", to="wider")) == "Made the window wider", A["box"])
    check("left at the edge says so, and nothing is noted", fails(lambda: do("move", front(), to="left"), "left edge") and len(made) == 1); check("right a bit", do("move", front(), to="right", much="little") is None and A["box"][0] == 100 and len(made) == 2)
    A["least"] = 1000; was = A["box"]; check("one that does not go smaller stays where it is", fails(lambda: do("size", front(), to="narrower"), "any smaller") and A["box"] == was, A["box"]); A["least"] = 0
    A.update(full=True, box=(0, 0, 1600, 800)); check("one that fills the screen", fails(lambda: do("size", front(), to="bigger"), "as large") and fails(lambda: do("move", front(), to="left"), "restore") and do("size", front(), to="smaller") is None and not A["full"] and A["box"] == (100, 50, 1500, 750), A["box"])
    A["covers"] = 1; check("full screen is left alone", fails(lambda: do("size", front(), to="smaller"), "full screen")); A["covers"] = 0; A["sizes"] = 0; check("a size of its own", fails(lambda: do("size", front(), to="smaller"), "cannot be changed")); A["sizes"] = 0x40000
    check("no window", fails(lambda: do("size", None, to="bigger"), "no window"))
    s = types.SimpleNamespace(layouts=[], keep=lambda: s.layouts.append([undo.look(1)])); h.addons["system"] = s; do("move", front(), to="right"); check("with system.py it is one of its layouts too, so bring them back works", len(s.layouts) == 1 and made[-1] is s.layouts[0])
    A["least"] = 5000; A["box"] = (0, 0, 5000, 700); check("and none when nothing changed", fails(lambda: do("size", front(), to="narrower")) and len(s.layouts) == 1); A["least"] = 0; h.addons.clear()
    A["full"] = True; check("restore one that fills the screen", do("restore", front()) is None and not A["full"]); F["minimized"] = True; fill(A, F); check("else the small one comes back", do("restore", front()) == "Notepad: todo.txt." and fails(lambda: do("restore", front()), "normal size already"))
    # the Start menu
    up, pressed = [False], []; d.started = lambda: up[0]; d.press = lambda *k: (pressed.append(k), up.__setitem__(0, not up[0]))
    check("Start opens once", do("start", to="open") is None and do("start", to="open") is None and pressed == [(0x5B,)] and "open already" in d.told(dict(act="start", to="open"))); check("and closes", do("start", to="close") is None and not up[0] and len(pressed) == 2)
    d.press = lambda *k: None; until, system.until = system.until, lambda test, *a: test(); check("done only when seen", fails(lambda: do("start", to="open"), "did not open")); system.until = until
    d.bar = lambda: (["Google Chrome - 2 running windows", "Signal - 1 running window", "File Explorer pinned", ""], ["Discord", "Signal, 3 unread", "Discord"])
    check("the taskbar", do("taskbar") == "On the taskbar: Google Chrome. File Explorer. 1 private one.", do("taskbar")); check("the tray", do("tray") == "In the tray: Discord. 1 private one.", do("tray"))
    # closing
    past = h.terppilot.past; fill(B, A); check("close one: no question, as ever", do("close", front()) == "Closed Word: Budget.docx." and not h.asked and "does not come back" in past.done[-1].said and past.done[-1].back is None)
    A["tabs"] = [0] * 12; h.yes = False; check("a browser with twelve tabs asks, and a no is a no", fails(lambda: do("close", front()), "said no") and A in desk.rows and "12 tabs" in h.asked[-1][0]); h.yes = True; check("a yes closes it", do("close", front()).startswith("Closed Chrome"))
    asks[2] = [7]; fill(B); check("unsaved work: it says what the program asks", fails(lambda: do("close", front()), "Save changes") and B in desk.rows)
    asks[4] = [7]; fill(D); check("a private one says only that it asks", fails(lambda: do("close", front()), "it asks something first")); asks.clear(); check("its name stays out of the note too", do("close", front()) == "Closed a private window." and "Vault" not in past.done[-1].said + do.__name__)
    A["tabs"] = []; H = row(8, "msedge.exe", "News - Microsoft Edge"); fill(A, B, H, E); h.asked.clear(); h.yes = False; check("many: always asked, each on the card", fails(lambda: do("close all", front(), of="browser"), "said no") and len(desk.rows) == 4 and h.asked[0][0] == "Close 3 browser windows" and h.asked[0][2] == ["Chrome: Inbox - Gmail", "Edge: News", "a private window"], h.asked)
    h.yes = True; check("many: a yes closes those and nothing else", do("close all", front(), of="browser") == "Closed 3 windows." and desk.rows == [B]); check("none open", fails(lambda: do("close all", front(), of="browser"), "no browser window"))
    fill(A, B, H); asks[2] = [7]; said = do("close all", front(), of=""); check("one that asks stays, is told and comes up", said.startswith("Closed 2 windows. Word: Budget.docx stays open: it asks something first") and desk.rows == [B] and desk.front == 2, said); asks.clear()
    fill(A, B, H); check("the others", do("close all", front(), of="other") == "Closed 2 windows." and desk.rows == [A]); A["game"] = 1; fill(A, B); check("a game is left alone", "left the game open" in do("close all", None, of="") and desk.rows == [A]); check("only a game", fails(lambda: do("close all", None, of=""), "game")); A["game"] = 0
    fill(A, B, H); h.terppilot.checks, h.terppilot.stop = 0, 3
    try: do("close all", front(), of=""); check("stop in the middle", False)
    except RuntimeError: check("stop in the middle keeps the rest open, and what is gone is written down", len(desk.rows) == 2 and "I closed 1 window," in past.done[-1].said, past.done[-1].said)
    h.terppilot.stop = 10 ** 9; fill(A, B); check("by the name of the program", do("close all", front(), of="word") == "Closed 1 window." and desk.rows == [A])


FORMS = r'''Add-Type -AssemblyName System.Windows.Forms
function F($t, $x, $y) { $f = New-Object Windows.Forms.Form; $f.Text = $t; $f.StartPosition = 'Manual'; $f.SetBounds($x, $y, 700, 500); $f }
$a = F 'Alpha Notes' 200 100; $b = F 'Beta Chat' 300 150; $c = F 'Gamma Unsaved' 400 200
$c.Add_FormClosing({ if ([Windows.Forms.MessageBox]::Show($c, 'Save it?', 'Gamma', 'YesNoCancel') -eq 'Cancel') { $_.Cancel = $true } })
$a, $b, $c | ForEach-Object { $_.Show() }; [Windows.Forms.Application]::Run()'''


def windows_too():
    if not os.environ.get("TERPPILOT_LAB"): return check("run this through lab/aside.py", False)
    from desktop import Desktop as Real
    from hands import Hands
    folder = Path(tempfile.mkdtemp(dir=SCRATCH)); (folder / "forms.ps1").write_text(FORMS, "utf-8")
    p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(folder / "forms.ps1")], creationflags=0x08000000)
    h, hands = Host(), Hands("windowinglab"); h.hands, h.desktop = hands, Real(hands, only={p.pid}); d = windowing.Windowing(h); do = lambda act, **more: d.serve(dict(more, do="windowing", act=act), h.desktop.current())
    try:
        check("three windows came up", system.until(lambda: len(h.desktop.windows()) == 3, 30, .2)); said = do("list"); check("they are told", all(x in said for x in ("Alpha Notes", "Beta Chat", "Gamma Unsaved")) and said.startswith("3 windows"), said)
        a = next(n for n, x in enumerate(h.desktop.windows(), 1) if x["title"] == "Alpha Notes"); do("to", n=a); box = lambda: system.rect(h.desktop.front, True); check("the one with that number is in front", native.title(h.desktop.front) == "Alpha Notes")
        was = box(); do("size", to="wider"); now = box(); check("wider", now[2] - now[0] > was[2] - was[0] + 20 and now[1::2] == was[1::2], (was, now)); me = types.SimpleNamespace(past=h.terppilot.past, check=lambda: None); undo.take(me, {}); check("and undone", windowing.near(box(), was, 4), (was, box()))
        was = box(); do("move", to="right", much="little"); check("right a bit", box()[0] > was[0] + 20 and abs((box()[2] - box()[0]) - (was[2] - was[0])) < 4, (was, box()))
        check("next window is another one", "Alpha" not in do("next")); check("and the last one is Alpha", "Alpha" in do("last")); check("closed", "Alpha Notes" in do("close") and system.until(lambda: len(h.desktop.windows()) == 2, 3, .1))
        said = do("close all", of=""); check("the one that asks stays", said.startswith("Closed 1 window.") and "Save it?" in said, said)
    finally:
        h.desktop.watching = False; p.kill(); hands.close() if hasattr(hands, "close") else None


if "window" in sys.argv: windows_too()
else: words_alone(); sums(); stand_ins()
print(f"\n{len(bad)} failed" if bad else "\nall good"); sys.stdout.flush(); os._exit(bool(bad))
