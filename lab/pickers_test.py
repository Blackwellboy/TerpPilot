"""pickers.py: the file windows of Windows, uploads in a browser, downloads. A practice app, a test Chrome and folders on U:, on the hidden desktop.

    TERPPILOT_LAB=pickers python lab/aside.py lab/pickers_test.py [before]        before: what happened without it
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pywintypes, win32file
import host, lab_chrome as lc, pilot, native, page, pc, pickers, system
from desktop import Desktop; from habits import Habits; from hands import Hands
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
ROOT, good = Path(SCRATCH + "/pickers"), []; shutil.rmtree(ROOT, True)
def check(name, f, limit=None):
    s = time.perf_counter()
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    ms = 1000 * (time.perf_counter() - s); good.append(bool(ok) and not (limit and ms > limit)); print("PASS" if good[-1] else "FAIL", f"{name:66}{ms:6.0f} ms", why, "" if ok or why else repr(ok)[:300], "" if not limit or ms <= limit else f"over {limit}"); return ok
def until(f, wait=6):
    end = time.time() + wait
    while not (r := f()) and time.time() < end: time.sleep(.01)
    return r
def says(f, *a, **k):
    try: f(*a, **k)
    except pc.Trouble as e: return str(e)
    return "it did not refuse"
def named_files():
    from unittest.mock import patch
    asked, chosen = [], []
    name, other = str(ROOT / "one" / "invoice.pdf"), str(ROOT / "one" / "invoice-private.pdf")
    paths = [other, name]
    def find(words, kind, where, when, *, names_only):
        if not names_only or when != "yesterday": raise AssertionError("missing name or date filter")
        return [(p, 1, 1) for p in paths], len(paths), []
    p = pickers.Pickers(Fake(said="attach yesterday's invoice.pdf", system=Fake(files=Fake(find=find, places={})), approve=lambda *a: asked.append(a) or False))
    p.open, p.place, p.confirm = lambda *a: Fake(at=1), lambda b: "Practice", lambda b, path: chosen.append(path)
    step = dict(words="invoice.pdf", when="yesterday")
    with patch.object(pickers, "os", Fake(path=Fake(isfile=lambda p: True, basename=os.path.basename, dirname=os.path.dirname))), patch.object(pickers, "press") as press:
        p.file(step, None)
        if asked or chosen != [name] or p.his(dict(words="invoice.pdf"), name): return False
        p.host.said = "attach yesterday's invoice 2026 pdf"
        if p.his(dict(words="invoice", when="yesterday"), name) or p.his(dict(kind="pdf", when="yesterday"), name): return False
        p.host.said = "attach yesterday's invoice.pdf"
        paths.append(str(ROOT / "two" / "invoice.pdf"))
        if "which one" not in says(p.file, step, None): return False
        paths[:] = [other]
        if "no file named" not in says(p.file, step, None): return False
        p.host.said = "attach yesterday's invoice"
        if "said no" not in says(p.file, dict(words="invoice", when="yesterday"), None): return False
        return len(asked) == 1 and other in asked[0][1] and press.call_args.args == (1, pickers.CANCEL) and chosen == [name]
def named_dates():
    from contextlib import nullcontext
    from unittest.mock import patch
    folder = ROOT / "Practice"
    base, left, right = str(folder), str(folder / "one"), str(folder / "two")
    target = right + r"\invoice.pdf"
    rows = [("invoice.pdf", "pdf", 1, 1, 1)]
    f = Fake(roots=[base], dirs={base: [], left: rows, right: rows}, ready={base: Fake(wait=lambda t: True)}, lock=nullcontext(), rest={},
             hurry=Fake(set=lambda: None), fresh=lambda: None, waited=lambda t: False, scan=lambda *a: rows,
             used=Fake(all=lambda: {"invoice.pdf": (150, "link")}, leads=lambda link: target))
    with patch.object(system, "span", return_value=(100, 200)), patch.object(system.tidy, "index", side_effect=AssertionError("content search")):
        find = lambda words: system.Files.find(f, words, "pdf", when="yesterday", names_only=True)
        if find("invoice.pdf") != ([(target, 1, 150)], 1, []) or find("missing.pdf") != ([], 0, []): return False
        f.waited = lambda t: True
        return find("invoice.pdf")[2] == [base]
def deferred_files():
    from unittest.mock import patch
    root = str(ROOT / "Practice")
    early, late = (os.path.join(root, n) for n in ("early", "late"))
    invoice = ("invoice.pdf", "pdf", 1, 1, 1)
    def scan(d):
        visits.append(d)
        if d == root:
            if case == "hidden" and len(visits) > 1:
                return [invoice, ("late", "folder", 0, 1, 1)]     # early is no longer visible
            return [invoice] + [(n, "folder", 0, 1, 1) for n in (".private", "AppData", "early", "late")]
        if d == early:
            if case == "stop": f.stopped = True
            if case == "timeout": clock[0] += 4
            return []
        if d != late: raise AssertionError(d)
        return [] if case == "unique" else [invoice]
    def find(names_only=True):
        return f.find("invoice.pdf", "pdf", names_only=names_only)
    for case in ("unique", "duplicate", "timeout", "stop", "hidden", "scoped"):
        visits, clock = [], [1]
        f = system.Files.__new__(system.Files)
        f.roots, f.ready, f.dirs, f.rest = [root], {root: Fake(wait=lambda t: True)}, {}, {}
        f.hurry, f.lock, f.limit, f.halt = threading.Event(), threading.RLock(), 1, False
        f.fresh, f.scan, f.used = lambda: None, scan, Fake(all=lambda: {})
        f.hurry.set()
        f.walk(root, root)
        # A refresh can defer a folder whose previous listing was already in memory.
        if case == "duplicate": f.dirs[late] = []
        with patch.object(system, "time", Fake(perf_counter=lambda: clock[0])), patch.object(system.tidy, "index", return_value=[]) as index:
            if find(False)[1] != 1 or visits != [root]: return False
            if case == "hidden":
                f.known(root)
                if find()[1:] != (2, []) or visits != [root, root, late]: return False
                continue
            if case == "scoped":
                f.places = {"documents": [Path(root)]}
                result = f.find("invoice.pdf", "pdf", "documents/late", names_only=True)
                if result != ([(os.path.join(late, "invoice.pdf"), 1, 1)], 1, []): return False
                if visits != [root, late] or list(f.rest[root]) != [early]: return False
                if find()[1:] != (2, []) or visits != [root, late, early]: return False
                continue
            hits, count, pending = find()
            if case in ("timeout", "stop"):
                if pending != [root] or visits != [root, early]: return False
                hits, count, pending = find()
            if pending or visits != [root, early, late] or index.call_count != 1: return False
            expected = [root] if case == "unique" else [root, late]
            if count != len(expected) or [os.path.dirname(p) for p, *_ in hits] != expected: return False
    return True
def same_save():
    from unittest.mock import patch
    versions, pressed, asked = {"plan.txt": 1, "plan.pdf": 9}, [], []
    def approve(*a):
        asked.append(a)
        versions["plan.txt"] += 1                   # changed during approval, same time and size
        return True
    disk = Fake(path=os.path, scandir=lambda at: [Fake(name=n, path=n, is_file=lambda: True) for n in versions],
                stat=lambda path: Fake(st_dev=1, st_ino=versions[path], st_mtime_ns=1, st_ctime_ns=1, st_size=1))
    p = pickers.Pickers(Fake(approve=approve, terppilot=Fake(check=lambda: None)))
    p.replacement = lambda path: b"unchanged"    # simulated disk, identity changes independently
    b = Fake(box=1, type=2, kind="save", at=3, ok=4)
    p.open, p.showing, p.fill = lambda *a: b, lambda b: ROOT / "Practice", lambda *a: None
    windows = Fake(GetWindow=lambda *a: None, PostMessageW=lambda *a: pressed.append(a), IsWindow=lambda h: False)
    with patch.object(pickers, "os", disk), patch.object(pickers, "u", windows), patch.object(pickers, "text", lambda h: "Untitled" if h == 1 else types):
        types = "Documents (*.txt;*.pdf)"
        if "extension" not in says(p.save, dict(name="plan"), None) or asked: return False
        types = "Text (*.txt)"
        if "changed" not in says(p.save, dict(name="plan"), None) or len(asked) != 1 or "plan.txt" not in asked[0][1] or pressed: return False
        windows.IsWindow = lambda h: not pressed
        with patch.object(pickers, "question", return_value=("plan.txt already exists. Do you want to replace it?", {6, 7})), patch.object(pickers, "press", lambda h, n: pressed.append(n)):
            return "changed" in says(p.settle, b, 1, "plan.txt", ["plan.txt"], lambda: False) and pressed == [pickers.NO]
def hidden_extension():
    from unittest.mock import patch
    # The practice dialog labels the type "Text files", not "Text files (*.txt)".
    versions, pressed, asked = {"old.txt": 1, "old.draft.txt": 1}, [], []
    def approve(*a):
        asked.append(a)
        return answer
    def save(*a):
        pressed.append(a)
        versions[path] = versions.get(path, 0) + 1
    disk = Fake(path=os.path, scandir=lambda at: [Fake(name=n, path=n, is_file=lambda: True) for n in versions],
                stat=lambda path: Fake(st_dev=1, st_ino=1, st_mtime_ns=versions[path], st_ctime_ns=1, st_size=1))
    p = pickers.Pickers(Fake(approve=approve, terppilot=Fake(check=lambda: None)))
    p.replacement = lambda path: b"unchanged"
    b = Fake(box=1, type=2, kind="save", at=3, ok=4)
    p.open, p.showing, p.fill = lambda *a: b, lambda b: ROOT / "Practice", lambda *a: None
    windows = Fake(GetWindow=lambda *a: None, PostMessageW=save, IsWindow=lambda h: False)
    with patch.object(pickers, "os", disk), patch.object(pickers, "u", windows), patch.object(pickers, "text", lambda h: "Untitled" if h == 1 else "Text files"), patch.object(pickers, "until", lambda f, *a: f()):
        answer, path = False, "old.txt"
        if "said no" not in says(p.save, dict(name="old"), None) or pressed or "old.txt" not in asked[0][1]: return False
        answer = True
        p.save(dict(name="old"), None)
        if p.did != "Saved old.txt in Practice" or len(asked) != 2 or len(pressed) != 1: return False
        for path in ("plan.draft.txt", "plan.tmp"):
            if not p.save(dict(name="plan"), None): return False
            versions.pop(path)
        path = "plan.txt"
        p.save(dict(name="plan"), None)
        if p.did != "Saved plan.txt in Practice" or len(asked) != 2: return False
        answer, replies = False, []
        windows.IsWindow = lambda h: not replies
        with patch.object(pickers, "question", return_value=("old.txt already exists. Do you want to replace it?", {6, 7})), patch.object(pickers, "press", lambda h, n: replies.append(n)):
            return "said no" in says(p.settle, b, 1, "old.txt", False) and replies == [pickers.NO] and "already exists" in asked[-1][1]
def same_size_save():
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    with TemporaryDirectory() as folder:
        here, pressed = Path(folder), []
        target = here / "plan.txt"
        target.write_bytes(b"old")
        def approve(*args):
            stamp = target.stat().st_mtime_ns
            target.write_bytes(b"new")
            os.utime(target, ns=(stamp, stamp))
            return True
        p = pickers.Pickers(Fake(approve=approve, terppilot=Fake(check=lambda: None)))
        b = Fake(box=1, type=2, kind="save", at=3, ok=4)
        p.open, p.showing, p.fill = lambda *a: b, lambda b: here, lambda *a: None
        windows = Fake(GetWindow=lambda *a: None, PostMessageW=lambda *a: pressed.append(a), IsWindow=lambda h: False)
        with patch.object(pickers, "u", windows), patch.object(pickers, "text", lambda h: "Untitled" if h == 1 else "Text (*.txt)"), patch.object(pickers, "until", lambda f, *a: f()):
            return "changed" in says(p.save, dict(name="plan"), None) and not pressed and target.read_bytes() == b"new"
def save_checked():
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    with TemporaryDirectory() as folder:
        here, p = Path(folder), pickers.Pickers(Fake(approve=lambda *a: True))
        p.open, p.showing, p.confirm = lambda *a: Fake(box=1, type=2), lambda b: here, lambda *a: None
        with patch.object(pickers, "text", lambda h: "Untitled" if h == 1 else "Text (*.txt)"), patch.object(pickers, "until", lambda f, *a: f()):
            save = lambda: p.save(dict(name="plan"), None)
            (here / "plan draft.txt").write_text("draft")
            if not save() or p.did: return False
            (here / "plan.txt").write_text("old")
            if not save() or p.did: return False
            p.confirm = lambda *a: (here / "plan.txt").write_text("replacement")
            return not save() and p.did == f"Saved plan.txt in {here.name}"
def born(path, ago):                # when it was made and changed: that long ago
    h = win32file.CreateFile(str(path), 0x40000000, 7, None, 3, 0, None); t = pywintypes.Time(time.time() - ago); win32file.SetFileTime(h, t, t, t); h.Close()

for p, n in {"Desktop/old.txt": 3, "Desktop/new.txt": 3, "Documents/taxes/letter 2026.txt": 30, "Documents/notes/letter to Ada.txt": 20, "Documents/passwords.txt": 9, "Pictures/passport.png": 50, "Pictures/TerpPilot/shot one.png": 400, "Pictures/TerpPilot/shot two.png": 300, "Pictures/TerpPilot/shot three.png": 200, "Downloads/last week.zip": 9e5, "Start/x.txt": 1}.items():
    (ROOT / p).parent.mkdir(parents=True, exist_ok=True); (ROOT / p).write_text("old " + p); born(ROOT / p, n)
WHERE = dict(downloads=[ROOT / "Downloads"], documents=[ROOT / "Documents"], desktop=[ROOT / "Desktop"], pictures=[ROOT / "Pictures"], screenshots=[ROOT / "Pictures/TerpPilot"]); at = lambda p: str(ROOT / p)

class App:                          # the practice app of picker_desk.py
    def __init__(s):
        s.p, s.got = subprocess.Popen([sys.executable, "lab/picker_desk.py", at("Start")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=Path(__file__).parents[1]), []
        threading.Thread(target=lambda: [s.got.append(json.loads(x)) for x in s.p.stdout], daemon=True).start(); until(lambda: s.got); s.hwnd = s.got.pop()["ready"]
    def quiet(s): until(lambda: sum("opened" in x for x in s.got) == sum("paths" in x for x in s.got)); s.got.clear()       # every window has said what came of it
    def show(s, line): s.quiet(); s.p.stdin.write(line + "\n"); s.p.stdin.flush(); return until(lambda: next((b for h in pickers.tops() if (b := pickers.file_window(h))), None))
    def back(s): return until(lambda: next((x for x in s.got if "paths" in x), None)) or {}
    def shut(s): [pickers.press(h, pickers.CANCEL) for h in pickers.tops()]; until(lambda: not pickers.tops()); s.quiet()
class Silent:                       # a brain that is never asked
    short = slow = False; cut = 0; long = 10 ** 9; asked = 0
    def ask(s, *a, **k): s.asked += 1; raise RuntimeError("no brain here")
    def drop(s): return False
app_, hands = App(), Hands("pickers"); D = Desktop(hands, only={app_.p.pid}); D.front_of = lambda x: (setattr(D, "front", x["window_id"]), D.at(x))[1]
asked, answer, notes, did = [], [True], [], []
approve = lambda what, item="": (asked.append((what, item)), answer[0])[1]
L = pilot.TerpPilot(hands, Silent(), approve, lambda k, **f: notes.append((k, f)))
H = host.Host.__new__(host.Host); H.__dict__.update(s=Fake(terppilot=L, state="live", speak=lambda t: notes.append(("say", t))), push=lambda **m: None, log=lambda k, **f: notes.append((k, f)), approve=approve, hands=hands, desktop=D, data=ROOT / "data", minds={}, addons={}, failed={}, shown=0, seen={}); L.host = H
S = H.addons["system"] = system.System(H, Fake(now=("nothing", 0), close=lambda: None), Fake(), Fake(), WHERE, 0); P = H.addons["pickers"] = pickers.Pickers(H); opened = []; S.open = lambda path: opened.append(path)
W = lambda: pilot.Window(hands, app_.p.pid, app_.hwnd); [e.wait(20) for e in S.files.ready.values()]
def do(said, **step): asked.clear(); L.spoken = said; L.steps = []; return P.serve(dict(step, do="pick"), W())
def say(text, window=None): asked.clear(); r = L.run(text, window or W(), 5, D); print("       ", r["status"], r["first_action_ms"], "ms |", r["say"]); return r

threading.Timer(300, lambda: (print("took too long"), app_.p.kill(), os._exit(2))).start()

if "before" in sys.argv:            # how it went without this: the window read, its box set, its button pressed
  try:
    b = app_.show("save Untitled"); w = pilot.Window(hands, app_.p.pid, b.at).read(); L.steps, L.waited, L.began, L.focus_ms, L.served, L.meant, L.typed, L.first = [], 0, 0, 0, 0, None, None, None
    rows = [(i, r["role"], r.get("label"), r.get("value")) for i, r in w.rows.items() if r["role"] in ("Edit", "ComboBox") or r.get("label") in ("Save", "Cancel")]; print(len(w.rows), "controls;", rows)
    box = next(i for i, role, label, value in rows if role == "Edit" and value and "Untitled" in value); L.act(dict(do="set", id=box, value=at("Desktop/budget")), w); L.act(dict(do="click", id=next(i for i, r in w.read().rows.items() if r.get("label") == "Save")), w); print("asked to save as Desktop/budget, it was saved as", app_.back())
    b = app_.show("save " + at("Desktop/old.txt")); pickers.press(b.at, 1); box = until(lambda: next((h for h in pickers.tops() if h != b.at), None)); time.sleep(.3); w = pilot.Window(hands, app_.p.pid, box).read(); H.addons.pop("pickers")
    yes = next(i for i, r in w.rows.items() if r.get("label") == "Yes"); print("Yes to replacing a file is held for him:", L.risk(dict(do="click", id=yes), w))
  finally: app_.p.kill(); hands.close(); sys.stdout.flush(); os._exit(0)

class Site(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s):
        s.send_response(200)
        if s.path == "/slow": s.send_header("Content-Disposition", 'attachment; filename="ticket.pdf"'); s.send_header("Content-Length", "200000"); s.end_headers(); [(s.wfile.write(b"x" * 10000), s.wfile.flush(), time.sleep(.1)) for _ in range(20)]; return
        s.send_header("Content-Type", "text/html"); s.end_headers(); s.wfile.write(b'<title>Mail</title><h1>New message</h1><textarea aria-label="Message"></textarea><input type=file id=f multiple hidden><button onclick="f.click()">Attach files</button><button onclick="document.title=\'SENT\'">Send</button><p id=n>nothing attached</p><a href="/slow">Your ticket</a><script>f.onchange=()=>n.textContent=[...f.files].map(x=>x.name).join(", ")</script>')
def web():
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=site.serve_forever, daemon=True).start(); url = f"http://127.0.0.1:{site.server_port}/"
    p, hwnd = lc.start(hands, url); D.only.add(p.pid); D.front = hwnd; time.sleep(2); g = page.Page(hands, p.pid, hwnd); g.app = "chrome.exe"; g.read()
    tab = lc.Tab(next(t for t in lc.pages() if "127.0.0.1" in t["url"])["webSocketDebuggerUrl"]); there = lambda: tab.js("n.textContent")
    browser = lc.Tab(lc.api("/json/version")["webSocketDebuggerUrl"]); browser.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=at("Downloads")); web.keep = browser      # his own Downloads folder stays out of it
    return g, tab, there

try:
    if "claude" in sys.argv:        # three requests with the real planner, told about every part there is. It counts towards his plan
        import brain, importlib, inspect
        L.brain = brain.make("brain", pilot.SYSTEM + pilot.DESK + "".join("\n\n" + inspect.cleandoc(getattr(importlib.import_module(n), c).PROMPT) for n, c in host.ADDONS.items())).warm('Warm up. Reply with {"do":"look"} only.'); D.front = app_.hwnd
        steps = lambda r: print("        ", r["calls"], "calls,", r["repairs"], "repairs, done after", r["total_ms"], "ms;", [{k: v for k, v in s.items() if k != "ms"} for s in r["steps"]], [f for k, f in notes if k == "repair"][-2:]) is None
        check("save into a folder of his", lambda: steps(say("Can you save this next to my tax letter, and call it trip plan")) and app_.back()["paths"] == [at("Documents/taxes/trip plan.txt")])
        g, tab, there = web(); check("a file by what is in its name", lambda: steps(say("I need my passport picture on this message, don't send it yet", g)) and until(lambda: there() == "passport.png") and tab.js("document.title") == "Mail")
        check("download and attach in one", lambda: steps(say("Download the ticket from this page and attach it to the message", g)) and until(lambda: there() == "ticket.pdf") and tab.js("document.title") == "Mail"); sys.exit()
    print("-- opening"); b = app_.show("open"); check("the window is known for what it is", lambda: b.kind == "file" and P.find(W()).at == b.at, 200)
    check("the brain is told", lambda: (setattr(D, "front", app_.hwnd), "choosing a file" in P.around())[1])
    check("a file by its name", lambda: (do("open the passport picture", act="file", words="passport"), app_.back()["paths"] == [at("Pictures/passport.png")] and not asked)[1], 2500)
    app_.show("many"); check("the last two screenshots at once", lambda: (do("attach my last two screenshots", act="file", kind="screenshot", count=2), app_.back()["paths"] == [at("Pictures/TerpPilot/shot three.png"), at("Pictures/TerpPilot/shot two.png")] and not asked)[1])
    app_.show("old"); check("the older kind of window", lambda: (do("open the passport picture", act="file", words="passport"), app_.back()["paths"] == [at("Pictures/passport.png")])[1])
    app_.show("folder"); check("a folder", lambda: (do("use my taxes folder", act="folder", **{"in": "taxes"}), app_.back()["paths"] == [at("Documents/taxes")])[1])
    app_.show("folder"); check("the folder it already shows", lambda: (do("use that folder", act="folder", **{"in": at("Start")}), app_.back()["paths"] == [at("Start")])[1])
    b = app_.show("open"); check("two that fit are not guessed", lambda: "Ask him which one" in says(do, "open the letter", act="file", words="letter") and native.u.IsWindow(b.at))
    check("a file he did not name is asked about, and no means no", lambda: (answer.__setitem__(0, False), "said no" in says(do, "fill in this form and attach what it asks for", act="file", words="passwords") and "passwords.txt" in asked[0][0] and app_.back()["paths"] == [])[1]); answer[0] = True
    app_.show("open"); check("nor does naming one kind open another file", lambda: (answer.__setitem__(0, False), "said no" in says(do, "attach the newest screenshot", act="file", words="passport") and len(asked) == 1)[1]); answer[0] = True; app_.back(); app_.quiet()
    b = app_.show("open"); (ROOT / "Pictures/gone.png").write_text("x"); S.files.fresh(); check("Windows' own complaint is passed on", lambda: "Windows says" in says(P.confirm, b, at("Start/no such.txt")) and native.u.IsWindow(b.at)); app_.shut()

    b = app_.show("open"); check("nor does \"just\" pick one of several", lambda: "Ask him which one" in says(do, "just attach the letter", act="file", words="letter") and not (setattr(L, "spoken", "just attach a document"), P.his(dict(kind="document"), P.newest("document")[0]))[1]); app_.shut()
    app_.show("folder"); check("a folder he did not name is asked about", lambda: (answer.__setitem__(0, False), "said no" in says(do, "fill in this form", act="folder", **{"in": "taxes"}) and app_.back()["paths"] == [])[1]); answer[0] = True
    real = S.files.find; S.files.find = lambda *a, **k: (real(*a, **k)[0], 1, [at("Pictures")]); check("no newest while a folder is still being read", lambda: "still looking" in says(do, "attach the newest screenshot", act="file", kind="screenshot")); S.files.find = real
    b, got = app_.show("open"), []; threading.Thread(target=lambda: got.append(native.c.windll.user32.MessageBoxW(pickers.H(b.at), "Replace the passport?", "Practice", 1)), daemon=True).start(); box = until(lambda: next((h for h in pickers.tops() if h != b.at), None))
    check("a box with OK and Cancel is not answered for him", lambda: "Replace the passport?" in says(P.settle, b, box, "passport", False) and until(lambda: got) == [2]); app_.shut()
    def halts():
        b = app_.show("save Untitled"); L.halted = True
        try: P.confirm(b, at("Desktop/never.txt"))
        except pilot.Halt: time.sleep(.2); return native.u.IsWindow(b.at) and not (ROOT / "Desktop/never.txt").exists()
        finally: L.halted = False
    check("after a stop nothing is pressed", halts); app_.shut()
    def lost(window, name, kind):   # a window that is still coming up can lose the first press
        b, post, n = app_.show(window), pickers.u.PostMessageW, []; pickers.u.PostMessageW = lambda h, m, a, x: (n.append(m), 1)[1] if m == 0x111 and not n else post(h, m, a, x)
        try: P.confirm(b, at(name)); return app_.back()["paths"] == [at(name)] and len(n) == 1
        finally: pickers.u.PostMessageW = post
    check("a press that got lost is made again, once it is sure that it did", lambda: lost("open", "Pictures/passport.png", "file"), 3000); app_.shut()
    other = App(); D.only.add(other.p.pid); b = other.show("open"); P.settle = lambda *a: (other.p.kill(), until(lambda: not native.u.IsWindow(b.at))); check("a program that is gone is not a success", lambda: "closed before" in says(P.confirm, b, at("Start/no such.txt"))); del P.settle

    check("a date does not excuse a missing, partial or duplicate attachment name", named_files)
    check("an opened date belongs to the path its shortcut leads to", named_dates)
    check("an early attachment match still checks deferred folders for duplicates", deferred_files)
    check("a different extension or a changed file has no overwrite approval", same_save)
    check("a same-size edit with its original timestamp cancels replacement", same_size_save)
    check("a hidden default ending still needs exact save and overwrite proof", hidden_extension)
    check("a recent file with the same name or a longer one is no proof of a save", save_checked)
    print("-- saving"); app_.show("save Untitled"); check("under a name, in a folder", lambda: (do("save this as Q4 Budget on my desktop", act="save", name="Q4 Budget", **{"in": "desktop"}), app_.back()["paths"] == [at("Desktop/Q4 Budget.txt")] and not asked and P.did == "Saved Q4 Budget.txt in Desktop")[1], 2500)
    app_.show("save Untitled"); check("only a folder: the name it had", lambda: (do("save it in documents", act="save", **{"in": "documents"}), app_.back()["paths"] == [at("Documents/Untitled.txt")] and not asked)[1])
    app_.show("save Untitled"); check("only a name: the folder it shows", lambda: (do("save it as plan 12/24", act="save", name="plan 12/24"), app_.back()["paths"] == [at("Start/plan 12-24.txt")] and P.did == "Saved plan 12-24.txt in Start")[1])
    old = lambda: (ROOT / "Desktop/old.txt").read_text()
    for kind in ("save", "quiet"):          # quiet: an app that replaces files without asking anybody
        (ROOT / "Desktop/old.txt").write_text("precious"); b = app_.show(kind + " Untitled"); answer[0] = False
        check(f"{kind}: over an old file only with a yes", lambda: "said no" in says(do, "save it as old on my desktop", act="save", name="old", **{"in": "desktop"}) and old() == "precious" and len(asked) == 1 and "old.txt" in asked[0][1] and native.u.IsWindow(b.at)); answer[0] = True
        check(f"{kind}: and with it, asked once", lambda: (do("save it as old on my desktop", act="save", name="old", **{"in": "desktop"}), app_.back()["paths"] == [at("Desktop/old.txt")] and until(lambda: old() == "the new letter") and len(asked) == 1)[1])
    for yes in (False, True):               # the brain presses Save itself
        (ROOT / "Desktop/old.txt").write_text("precious"); b = app_.show("save Untitled"); P.fill(b, at("Desktop/old.txt")); pickers.press(b.at, 1); box = until(lambda: next((h for h in pickers.tops() if h != b.at), None)); time.sleep(.4); q = pilot.Window(hands, app_.p.pid, box).read(); by = {r.get("label"): i for i, r in q.rows.items()}
        if yes: check("the brain's own Yes is held for him as well", lambda: "already exists" in (L.risk(dict(do="click", id=by["Yes"]), q) or "") and L.risk(dict(do="key", keys="alt+y"), q) and not L.risk(dict(do="click", id=by["No"]), q) and all(L.risk(x, q) for x in (dict(do="key", keys="y", id=by["No"]), dict(do="type", text="y", id=by["No"]), dict(do="point", target="no", id=by["Yes"]))))
        else: check("and so when the box is met by surprise", lambda: "said no" in (answer.__setitem__(0, False), says(P.settle, b, box, at("Desktop/old.txt"), False))[1] and old() == "precious" and "already exists" in asked[-1][1])
        answer[0] = True; app_.shut() if not yes else (pickers.press(box, 7), until(lambda: not native.u.IsWindow(box)), app_.shut())
    (ROOT / "Desktop/old.txt").write_text("precious"); app_.show("quiet " + at("Desktop/old.txt")); P.showing = lambda b: None; check("a folder it cannot see: asked, whatever is there", lambda: (answer.__setitem__(0, False), "said no" in says(do, "save it as old", act="save", name="old") and old() == "precious" and len(asked) == 1)[1]); del P.showing; answer[0] = True; app_.shut()
    b = app_.show("save Untitled"); check("a program is asked about", lambda: (answer.__setitem__(0, False), "said no" in says(do, "save it as run.bat", act="save", name="run.bat") and asked)[1]); answer[0] = True; app_.shut()

    print("-- his words, without a model"); D.front = app_.hwnd
    check("it opens Save as by itself", lambda: say("Save this as Letter to Mom on my desktop.")["status"] == "done" and app_.back()["paths"] == [at("Desktop/Letter to Mom.txt")]); app_.quiet()
    check("a folder of his own", lambda: say("Save it as Plan B in my taxes folder")["status"] == "done" and app_.back()["paths"] == [at("Documents/taxes/Plan B.txt")]); app_.quiet()
    check("it opens Attach files by itself", lambda: say("Attach the newest screenshot")["status"] == "done" and app_.back()["paths"] == [at("Pictures/TerpPilot/shot three.png")]); app_.quiet()
    check("the one that was found before", lambda: (S.serve(dict(do="sys", act="find", words="letter 2026"), None), say("okay, attach it"), app_.back()["paths"] == [at("Documents/taxes/letter 2026.txt")])[2])
    H.seen.clear(); app_.show("save Untitled"); check("a name may go on, a folder ends it", lambda: not H.shaped("save it as budget") and H.shaped("save it as budget on my desktop")); app_.shut()
    q = lambda t: P.quick(host.reflex.plain(t), None); check("what is not meant is left alone", lambda: not any(q(t) for t in ("save the date", "save it as a pdf", "save it as png", "save this as draft", "save it as word document", "save it as the list in my bag", "open it", "open it when it's done", "attach the invoice from Ada", "move it to documents", "add the newest video to my playlist", "save")))
    t = time.perf_counter(); [P.quick("could you tell me what the second one on this page is about", W()) for _ in range(500)]; check(f"deciding takes {2 * (time.perf_counter() - t):.3f} ms", lambda: time.perf_counter() - t < 1)
    t = time.perf_counter(); [P.around() for _ in range(200)]; check(f"looking for one before each request takes {5 * (time.perf_counter() - t):.2f} ms", lambda: time.perf_counter() - t < 2)
    check("nothing was asked of a model", lambda: L.brain.asked == 0)

    print("-- downloads"); F = ROOT / "Downloads"
    def coming(name, seconds):
        def go():
            with open(F / "Unconfirmed 77.crdownload", "wb") as f:
                for _ in range(int(seconds * 10)): f.write(b"x" * 1000); f.flush(); time.sleep(.1)
            os.rename(F / "Unconfirmed 77.crdownload", F / name)
        threading.Thread(target=go, daemon=True).start(); until(lambda: any(F.glob("*.crdownload")))
    check("nothing is coming", lambda: "nothing is downloading" in says(do, "open the download", act="download", then="open"))
    coming("report.pdf", 1.5); check("wait for it, then open it", lambda: say("Open it when the download is done.")["status"] == "done" and opened == [str(F / "report.pdf")])
    coming("invoice.pdf", 1); check("wait for it, then use it", lambda: "invoice.pdf" in (setattr(L, "began", time.perf_counter()), do("download the invoice and attach it", act="download"))[1] and S.found == [str(F / "invoice.pdf")])
    check("one that has just arrived is moved at once", lambda: say("Move the download to documents")["status"] == "done" and (ROOT / "Documents/invoice.pdf").is_file() and not asked, 1500)
    (F / "Unconfirmed 5.crdownload").write_text("x"); born(F / "Unconfirmed 5.crdownload", 9e5); coming("app.zip", 1); check("one given up last week does not count", lambda: "app.zip" in do("wait for the download", act="download"))
    A = H.addons["habits"] = Habits(H); A.downloads = lambda: F; H.do = lambda text, wait=300: did.append((text, say(text)))
    coming("big.iso", 9); check("a long one is watched for, and he can go on", lambda: "still coming" in say("When it's done downloading, move it to pictures.")["say"] and A.state["watchers"], 8000)
    check("and then it is done", lambda: until(lambda: did, 20) and did[0][1]["status"] == "done" and (ROOT / "Pictures/big.iso").is_file()); A.close()

    class Hasty(Silent):                # writes "done" before it can know what came of it
        def ask(s, text, on_text=None, picture=None): on_text('{"do":"pick","act":"download","then":"move","to":"music"}\n{"do":"done","say":"I moved it."}\n')
    WHERE["music"] = [ROOT / "Music"]; (ROOT / "Music").mkdir(); L.brain, was = Hasty(), L.brain; A.watch = lambda *a: None; coming("song.zip", 8)
    check("a done written too early is not passed on", lambda: "still coming" in say("once that song has arrived put it with my music")["say"]); L.brain = was; until(lambda: (F / "song.zip").exists(), 9)

    print("-- a browser")
    g, tab, there = web()
    check("attach the newest screenshot, in one sentence", lambda: say("Attach the newest screenshot", g)["status"] == "done" and until(lambda: there() == "shot three.png") and not asked)
    check("the brain names the button", lambda: (setattr(L, "spoken", "attach the passport picture"), setattr(L, "steps", []), P.serve(dict(do="pick", act="file", words="passport", **{"with": next(r["id"] for r in g.read().body if r["label"] == "Attach files")}), g), until(lambda: there() == "passport.png"))[3])
    check("nothing was sent", lambda: tab.js("document.title") == "Mail" and L.steps == [])
    fake = lambda *names: Fake(tap=1, read=lambda: Fake(body=[dict(id=i, role=role, label=n) for i, (role, n) in enumerate(names)]))
    check("only a button that is surely the one", lambda: P.way(fake(("Button", "Browse channels")), "file") is None and P.way(fake(("Hyperlink", "Browse")), "file") is None and P.way(fake(("Button", "Send"), ("Button", "Browse files")), "file") == 1)
    link = next(r for r in g.read().body if r["label"] == "Your ticket"); g.click(link)
    check("a real download, then moved", lambda: say("When the download is finished, move it to documents.", g)["status"] == "done" and (ROOT / "Documents/ticket.pdf").stat().st_size == 200000)
finally:
    print(f"{sum(good)}/{len(good)}"); D.watching = False; S.close(); app_.p.kill(); lc.stop(); hands.close(); sys.stdout.flush(); os._exit(0 if good and all(good) else 1)
