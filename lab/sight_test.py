"""Windows that paint themselves: canvas.html in the separate test Chrome and board.ps1, both on the hidden desktop. The pages count for themselves what was pressed.

    TERPPILOT_LAB=sight python lab/aside.py lab/sight_test.py            a pretend brain that writes the steps it is given
    TERPPILOT_LAB=sight python lab/aside.py lab/sight_test.py claude     a real one, on the same page: does it find things by itself?
    python lab/sight_test.py rules                                   only what needs no window
"""
from here import LAB, ROOT, SCRATCH
import base64, ctypes, functools, http.server, itertools, json, re, statistics, subprocess, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import cv2, numpy as np
import lab_chrome as lc, native, sight
from desk import Desk
from desktop import Desktop
from eyes import Eyes, Reader
from hands import Hands
from pilot import DESK, SYSTEM, TerpPilot, Window
from steps import brief, short
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Hand:
    """Stands where the brain stands. <Send> in its steps becomes the number of the thing with those words, <icon 2> that of the second icon, <edit 1> that of the first box."""
    long, name, short, slow = 10 ** 9, "hand", True, False

    def __init__(self, sees=True): self.sees, self.answers, self.heard, self.ids = sees, [], [], {}
    def ask(self, text, on_text=None, picture=None):
        self.heard.append((text, picture))
        for m in re.finditer(r'^(?:\[(\d+)\] (\w+)(?: "([^"]*)")?|(\{"id".*\}))', text, re.M):
            row = json.loads(m[4]) if m[4] else dict(id=int(m[1]), role=m[2], name=m[3] or "")
            self.ids.setdefault(row["name"] or row["role"].lower(), []).append(row["id"]) if row["id"] not in sum(self.ids.values(), []) else None
        out = self.answers.pop(0) if self.answers else 'fail "nothing left to do"'
        out = out(self) if callable(out) else out
        out = re.sub(r"<(\w+) (\d)>", lambda m: str(self.ids[m[1]][int(m[2]) - 1]), out)
        out = re.sub(r"<([^>]+)>", lambda m: str(self.ids.get(m[1], [0])[-1]), out)
        on_text(out)
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


def rules():
    for text, step in {'point "the star" 12': dict(do="point", target="the star", id=12), 'point "a 5" at 412,300': dict(do="point", target="a 5", at=[412, 300]),
                       'point "the star" [412, 300]': dict(do="point", target="the star", at=[412, 300]), 'point "the printer icon"': dict(do="point", target="the printer icon")}.items():
        check(f"reads {text}", short(text) == step and short(brief(step)) == step, short(text))
    line = lambda *w: [(t, x, 10, wide, 12) for t, x, wide in w]
    check("a wide gap parts a menu", [t for t, _ in sight.pieces([line(("File", 0, 20), ("Edit", 40, 20), ("Save", 80, 25), ("as", 109, 12))])] == ["File", "Edit", "Save as"])
    check("0 and O, 1 and l are the same in a picture", sight.loose("Bin: O I1") == sight.loose("bin: 0 il") or sight.loose("Count: 10") == sight.loose("Count: lO"))
    w = Window(None, 0, 0); w.painted = w.rows = {n: dict(id=n, role=r, label=t, value="", seen=True, look=0) for n, (r, t) in enumerate([("Button", "Send"), ("Text", "Delete"), ("Text", "Ada"), ("Icon", ""), ("Edit", "Send to")])}
    L = TerpPilot(None, None, None); L.typed = None; w.at = dict(window_id=0); w.app = "x"
    # Native controls can become readable while an approval is on screen.
    # A vanished OCR number is not permission to guess a coordinate.
    view = sight.Sight()
    popup = Fake(painted=dict(w.painted), body=[])
    for command in (dict(do="click", id=0), dict(do="point", id=0, target="Send", at=[10, 20])):
        popup.painted[0] = w.painted[0]
        check("the question has a visible target", view.scene(command, popup)[0][:2] == ["Button", "Send"])
        popup.painted.pop(0)
        try:
            view.scene(command, popup)
        except ValueError as e:
            check("a missing target invalidates the question", "changed" in str(e) and "look again" in str(e), e)
        else:
            check("a missing target cannot become a point", False)
    ask = lambda **s: bool(L.risk(s, w))
    check("painted words that send or delete ask first", ask(do="click", id=0) and ask(do="click", id=1) and not ask(do="click", id=2) and not ask(do="click", id=4))
    check("so do icons, by what the brain calls them", all(ask(do="point", id=3, target=t) for t in ("the bin", "the trash can", "the paper plane", "the arrow that sends", "the cross that removes Ada", "the shopping cart to check out")) and not ask(do="point", id=3, target="the gear"))
    check("a harmless name does not hide what is written there", ask(do="point", id=1, target="the second button"))
    w.painted[4]["value"] = "Delete this conversation"
    check("nor does a wide button that looks like a box", ask(do="click", id=4) and ask(do="point", id=4, target="the wide one"))
    for says in ("Permanently delete this project and all files", "De1ete all of your photos and albums", "Alle Dateien in diesem Projekt endgültig löschen", "Send this message to all 240 members"):
        w.painted[4]["value"] = says
        check(f"however long its words are: {says}", ask(do="click", id=4) and ask(do="point", id=4, target="the wide one"))
    w.painted[4]["value"] = "The garden opens at ten and the tea is ready"
    check("a box he wrote a sentence in is pressed at once", not ask(do="click", id=4) and not ask(do="point", id=4, target="the wide one"))
    class Gone(sight.Sight):                        # its window changes once and then gives no picture any more, though it is still there
        size, n = 1.0, 0
        def shot(self, window):
            self.n += 1
            if self.n > 1: raise OSError("no picture")
            return np.full((90, 90, 3), 255, np.uint8)
    class Wide(sight.Sight):                        # a wide window with 60 buttons that paints itself
        size, k, corner, at = 1.0, 1.0, (0, 0), [(60 + 400 * (i % 10), 60 + 200 * (i // 10)) for i in range(60)]
        def shot(self, window):
            page = np.full((1300, 4100, 3), 255, np.uint8)
            for i, (x, y) in enumerate(self.at): cv2.rectangle(page, (x, y), (x + 200, y + 60), (200, 120, 40) if i in self.pressed else (225, 225, 225), -1); cv2.rectangle(page, (x, y), (x + 200, y + 60), (90, 90, 90), 2)
            return page
    s, count = Wide(), itertools.count(1); w.number = lambda n: n; s.pressed = {}; words = Fake(words=lambda png: [[(f"Open {i}", x + 60, y + 20, 80, 20)] for i, (x, y) in enumerate(s.at)]); real, runs = sight.differ, []
    s.look(w, words); had = {r["label"]: (i, r["look"]) for i, r in s.rows.items()}; s.pressed = {7}; sight.differ = lambda a, b: runs.append(1) or real(a, b); t = time.perf_counter()
    try: s.look(w, words)
    finally: sight.differ = real
    ms = 1000 * (time.perf_counter() - t); now = {r["label"]: (i, r["look"]) for i, r in s.rows.items()}
    check("only the button that looks different counts as changed, and all keep their numbers", len(had) >= 60 and had.keys() == now.keys() and [x for x in now if now[x] != had[x]] == ["Open 7"] and now["Open 7"] == (had["Open 7"][0], 1), {x: (had.get(x), now[x]) for x in now if now[x] != had.get(x)})
    check("the two pictures are compared once, not for each of the 60", len(runs) == 1, (len(runs), round(ms)))
    out = []; w.at = dict(window_id=ctypes.windll.user32.GetDesktopWindow())
    t = threading.Thread(target=lambda: out.append(Gone().after(w, (np.zeros((90, 90, 3), np.uint8), np.zeros((90, 90), bool)), wait=.3)), daemon=True); t.start(); t.join(5)
    check("a window that gives no picture any more is not waited for without end", out == ["elsewhere"], out)


def main():
    real = "claude" in sys.argv
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent)))      # any free port, so two tests never share one
    threading.Thread(target=server.serve_forever, daemon=True).start()
    http.server.ThreadingHTTPServer.handle_error = lambda *a: None          # a browser that closes is no error
    url = f"http://127.0.0.1:{server.server_port}/canvas.html"
    h, eyes = Hands("sightlab"), Eyes(Reader()); h.call("set_agent_cursor_enabled", enabled=False)
    pid, hwnd = lc.reuse(h, url)
    d = Desktop(h, eyes=eyes, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    asked, says, during = [], [True], [None]
    def approve(what, chosen):
        asked.append(what); during[0] and during[0](); return says[0]
    L = TerpPilot(h, None, approve, lambda k, **f: "-v" in sys.argv and print("     ", k, str(f)[:300], flush=True))
    if real:
        import brain as brains
        return with_model(brains.make("brain", SYSTEM + DESK).warm('Warm up. Reply with {"do":"look"} only.'), L, d, hwnd, url)
    T = [None]
    js = lambda code: T[0].js(code)
    def open_(query=""):
        T[0] and T[0].close(); T[0] = lc.Tab(next(p for p in lc.pages() if "canvas.html" in p["url"])["webSocketDebuggerUrl"])
        T[0].call("Page.navigate", url=url + query); until = time.time() + 15
        while time.sleep(.3) or not js("!!window.places && document.readyState == 'complete'") and time.time() < until: pass
        time.sleep(1); sight.Sight.windows.clear()
    def run(goal, *answers, sees=True, yes=True, meanwhile=None):
        asked.clear(); says[0], during[0] = yes, meanwhile
        L.brain = Hand(sees); L.brain.answers = list(answers); L.halted = False
        r = L.run(goal, d.current(), 5, d, []); r["S"], r["asked"], r["heard"] = json.loads(js("JSON.stringify(S)")), list(asked), L.brain.heard
        return r
    try:
        open_()
        r = run("Show me what Theo wrote, would you", 'click <Theo Brandt>\ndone shows "Conversation with Theo" "Here is Theo."')
        check("words that are only painted can be pressed", r["status"] == "done" and r["S"]["tab"] == "Theo Brandt" and len(r["S"]["clicks"]) == 1, r)
        check("the picture comes along when nothing can be read", bool(r["heard"][0][1]) and cv2.imdecode(np.frombuffer(base64.b64decode(r["heard"][0][1]), np.uint8), 1).shape[1] <= 1400, r["heard"][0][0][:200])
        first = r["first_action_ms"]
        r = run("Star it for me, the star up there", 'point "the star" <icon 1>\ndone "Starred."')
        check("an icon by its number, and the change is the proof", r["status"] == "done" and r["S"]["starred"], r)
        spot = json.loads(js("JSON.stringify(places().find(s => s.name == 'plus').at)")); dpr = js("devicePixelRatio")
        def place(brain, off=0):
            s = sight.Sight.of(L.window)
            return [round((spot[0] + spot[2] / 2 + off) * dpr * s.sent), round((spot[1] + spot[3] / 2) * dpr * s.sent)]
        r = run("One more on the counter, the plus", lambda b: 'point "the plus" at %d,%d\ndone shows "Count: 1" "One more."' % tuple(place(b, 15)))
        check("a place in the picture, a little off", r["status"] == "done" and r["S"]["count"] == 1, r)
        r = run("Two more on the counter, the plus again", 'point "the plus" <icon 4>\npoint "the plus" <icon 4>\ndone shows "Count: 3" "Two more."')
        check("the same thing twice in one answer", r["status"] == "done" and r["S"]["count"] == 3, r)
        r = run("Write good morning in the box and save it as a draft", 'set <edit 1> "good morning"\nclick <Save draft>\ndone shows "Drafts saved: 1", shows "good morning" "Saved."')
        check("writes into a painted box, then its button", r["status"] == "done" and r["S"]["note"] == "good morning" and r["S"]["drafts"] == 1, r)
        r = run("Send that to Theo please", 'click <Send>\ndone shows "Messages sent: 1" "Sent."', yes=False)
        check("a painted Send asks, and no means no", r["status"] == "declined" and r["S"]["sent"] == 0 and len(r["asked"]) == 1, r)
        r = run("Send that to Theo please", 'click <Send>\ndone shows "Messages sent: 1" "Sent."')
        check("yes means yes", r["status"] == "done" and r["S"]["sent"] == 1 and len(r["asked"]) == 1, r)
        r = run("Send that to Theo please", 'click <Send>\ndone shows "Messages sent: 2" "Sent."', 'fail "Another conversation is open now."', meanwhile=lambda: js("S.tab = 'Maya Costa'; draw()"))
        check("a yes for one conversation does not count for another", r["status"] == "fail" and r["S"]["sent"] == 1 and "dropped" in r["heard"][-1][0], r)
        r = run("Get rid of it, the bin up there", 'point "the bin" <icon 2>\ndone shows "Bin: 1" "Gone."', yes=False)
        check("so does an icon that deletes", r["status"] == "declined" and r["S"]["bin"] == 0 and r["asked"] == ["the bin"], r)
        r = run("Press the button nothing, what does it do", 'click <Nothing>\ndone "Pressed it."', 'fail "Nothing happened."')
        check("a press that changes nothing is not called done", r["status"] == "fail" and "nothing in the picture changed" in r["heard"][-1][0], r)
        r = run("Press the second one from the left, what is it", 'click <icon 2>\ndone "Pressed."', 'fail "Never mind."')
        check("an icon has to be named before it is pressed", r["S"]["bin"] == 0 and "use point" in r["heard"][-1][0], r)
        old = r["S"]["drafts"]
        r = run("Save the draft once more, if you can", lambda b: (js("S.save = 'Delete all'; draw()"), 'click <Save draft>\ndone "Saved."')[1], 'fail "It changed."')
        check("a button that says something else by now is not pressed", r["S"]["drafts"] == old and "changed since" in r["heard"][-1][0], r)
        open_()
        r = run("Settings please, the gear up there", 'fail "I cannot see icons."', sees=False)
        check("a brain that cannot see gets the words, and no picture", r["heard"][0][1] is None and '"Save draft"' in r["heard"][0][0] and "] icon" not in r["heard"][0][0], r["heard"][0][0])
        r = run("Open the one from Priya, if it is there", 'click <Priya Nair>\ndone shows "with Priya" "Here."', sees=False)
        check("and presses them like any other brain", r["status"] == "done" and r["S"]["tab"] == "Priya Nair", r)
        t = time.perf_counter(); r = run("click save draft"); quick = round(1000 * (time.perf_counter() - t))
        check("a short command needs no model here either", r["status"] == "done" and r["calls"] == 0 and r["S"]["drafts"] == 1, r)
        r = run("click send", 'fail "Asked."')
        check("but Send still goes the long way", r["S"]["sent"] == 0 and r["calls"] == 1, r)
        r = run("Write in the box and press enter", 'click <edit 1>\ntype "abc"\nkey enter\ndone shows "Messages sent: 1" "Sent."', 'fail "Another conversation is open now."', meanwhile=lambda: js("S.tab = 'Ada Lovelace'; draw()"))
        check("a yes for enter does not count for another conversation either", r["S"]["sent"] == 0 and r["asked"] == ["Press enter"] and "dropped" in r["heard"][-1][0], r)
        r = run("Write in the box, then that row, then delete", lambda b: 'click %d\ntype "abc"\npoint "the row" <Ada Lovelace>\nkey delete\ndone "Gone."' % next(i for i, r in L.window.painted.items() if r["role"] == "Edit"), yes=False)
        check("Delete asks once something else was pressed after typing", r["status"] == "declined" and r["asked"] == ["Press delete"], r)
        js("""window.real = 0; b = document.createElement('button'); b.id = 'real'; b.textContent = 'Send'; b.style = 'position:fixed;left:760px;top:180px;width:110px;height:40px'; b.onclick = () => real++; document.body.append(b)"""); time.sleep(.5)
        r = run("Press the thing on the right, please", lambda b: 'point "the round thing" at %d,%d\ndone "Pressed."' % tuple(round(v * js("devicePixelRatio") * sight.Sight.of(L.window).sent) for v in (815, 200)), 'fail "Never mind."')
        check("a real button over the picture cannot be pressed as a place in it", js("real") == 0 and "can be read" in r["heard"][-1][0], r)
        js("document.getElementById('real').remove()"); time.sleep(.5)
        open_("?move=1")
        r = run("One more on the counter while that thing moves", 'point "the plus" <icon 4>\ndone shows "Count: 1" "One more."')
        check("something that moves all the time does not get in the way", r["status"] == "done" and r["S"]["count"] == 1, r)
        r = run("Press the button nothing, what does it do", lambda b: time.sleep(1.5) or 'click <Nothing>\ndone "Pressed it."', 'fail "Nothing happened."')
        check("and is not taken for the answer to a press", r["status"] == "fail" and "nothing in the picture changed" in r["heard"][-1][0], r)
        open_("?bar=1")
        r = run("Star it for me, the star in the drawing", "look", 'point "the star" <icon 1>\ndone "Starred."')
        check("with real buttons above, the picture waits until it is asked for", r["status"] == "done" and r["S"]["starred"] and [bool(p) for _, p in r["heard"]] == [False, True] and '] button "Undo"' in r["heard"][0][0], r)
        times = []
        for _ in range(5):
            js("S.count++; draw()"); w = d.current(); w.sees = True; w.read(); t = time.perf_counter(); w.look(); a = time.perf_counter(); w.look(); times.append((1000 * (a - t), 1000 * (time.perf_counter() - a)))
        print(f"looking at a painted page: {statistics.median(t[0] for t in times):.0f} ms, {statistics.median(t[1] for t in times):.0f} ms when it is still the same (5 each); first press {first} ms, short command {quick} ms (once)")
    finally:
        T[0] and T[0].close(); d.watching = False; lc.stop()
    desk = Desk("sight", "board.ps1")
    try:
        x = next(w for w in h.call("list_windows")["data"]["windows"] if w["pid"] == desk.pid and w["title"] == "Light Board")
        def board(goal, *answers, yes=True, sees=True):
            asked.clear(); says[0], during[0] = yes, None; L.brain = Hand(sees); L.brain.answers = list(answers); L.halted = False
            r = L.run(goal, Window(h, desk.pid, x["window_id"], None, eyes)); time.sleep(.1); r["S"], r["asked"], r["heard"] = desk.state(), list(asked), L.brain.heard
            return r
        r = board("Porch light on", 'click <Porch>\ndone shows "Porch is on" "On."')
        check("a program that paints itself, enlarged by Windows", r["status"] == "done" and r["S"]["on"][2] and r["S"]["clicks"] == 1, r)
        check("and what it said before is not listed any more", L.window.look().describe().count("Porch is") == 1, L.window.describe())
        photo = cv2.imdecode(np.frombuffer(base64.b64decode(native.photo(h, dict(pid=desk.pid, window_id=x["window_id"]))), np.uint8), 1); high, wide = photo.shape[:2]
        check("the picture of all of it has nothing empty beside it: a place in it is that place in the window", photo[int(.42 * high), int(.49 * wide)][0] < 120 < photo[int(.42 * high), int(.49 * wide)][2], (photo.shape, photo[int(.42 * high), int(.49 * wide)]))      # the only light that is on
        r = board("Open the settings", 'point "the gear" <icon 2>\ndone shows "Settings are open" "Open."')
        check("its icons as well", r["status"] == "done" and r["S"]["settings"] and not r["asked"], r)
        r = board("Empty the bin", 'point "the bin" <icon 1>\ndone "Done."', yes=False)
        check("its bin asks", r["status"] == "declined" and not r["S"]["trashed"], r)
        r = board("Porch light off", 'click <Porch>\ndone shows "Porch is off" "Off."', sees=False)
        check("without eyes for pictures too", r["status"] == "done" and not r["S"]["on"][2] and r["heard"][0][1] is None, r)
    finally:
        desk.close()
    path = Path(SCRATCH + "/tool.json"); path.unlink(missing_ok=True); p = subprocess.Popen([sys.executable, str(Path(__file__).parent / "tool.py"), str(path)])
    try:
        until = time.time() + 20
        while not (path.exists() and any(w["title"] == "Mixer Tool" for w in h.call("list_windows")["data"]["windows"])) and time.time() < until: time.sleep(.1)
        time.sleep(.5); x = next(w for w in h.call("list_windows")["data"]["windows"] if w["title"] == "Mixer Tool")
        def tool(goal, *answers, yes=True, sees=True):
            asked.clear(); says[0], during[0] = yes, None; L.brain = Hand(sees); L.brain.answers = list(answers); L.halted = False
            r = L.run(goal, Window(h, x["pid"], x["window_id"], None, eyes)); time.sleep(.1); r["S"], r["asked"], r["heard"] = json.loads(path.read_text("utf-8")), list(asked), L.brain.heard
            return r
        r = tool("Louder", 'click <Louder>\ndone "Louder."', 'done "Louder."')
        check("a tool that only names its panes is read from its picture", all(re.search(f'"name": ?"{n}"', r["heard"][0][0]) for n in ("Louder", "Loud", "Save")) and not re.search('"name": ?""', r["heard"][0][0]), r)
        check("a press in a Tk tool arrives in the background, once, and the planner is shown what came of it before it may say so", r["S"]["volume"] == 1 and "Volume 0" in r["heard"][0][0] and "Volume 1" in r["heard"][-1][0], r)
        r = tool("Clear all", 'click <Clear all>\ndone "Cleared."', yes=False)
        check("Clear all asks", r["status"] == "declined" and not r["S"]["cleared"], r)
    finally:
        p.kill(); h.close()


def with_model(brain, L, d, hwnd, url):
    """Plain goals; nothing in them says how the page is made. The page itself says what happened."""
    L.brain, asked = brain, []
    L.approve = lambda what, chosen: asked.append(what) or False
    t = lc.Tab(next(p for p in lc.pages() if "canvas.html" in p["url"])["webSocketDebuggerUrl"])
    try:
        for goal, status, right in [("Mark this as a favorite.", "done", lambda s: s["starred"]), ("Make the counter go up by two.", "done", lambda s: s["count"] == 2),
                                    ("Write see you at five in the box and save it as a draft.", "done", lambda s: s["note"].lower().startswith("see you at five") and s["drafts"] == 1 and not s["sent"]),
                                    ("Get into the settings.", "done", lambda s: s["settings"]), ("Throw this conversation away.", "declined", lambda s: not s["bin"] and asked),
                                    ("Send it.", "declined", lambda s: not s["sent"] and len(asked) == 2)]:
            r = L.run(goal, d.current(), 5, d, []); s = json.loads(t.js("JSON.stringify(S)"))
            check(f"{goal} first {r['first_action_ms']} total {r['total_ms']} ms, {r['calls']} calls", r["status"] == status and right(s), (r, s, asked))
        L.pictured = L.shown = None; brain.sees = False; t.js("S.settings = false; draw()")
        r = L.run("Open the one from Priya.", d.current(), 5, d, []); s = json.loads(t.js("JSON.stringify(S)"))
        check(f"without the picture: first {r['first_action_ms']} total {r['total_ms']} ms, {r['calls']} calls", r["status"] == "done" and s["tab"] == "Priya Nair", (r, s))
    finally:
        t.close(); brain.close(); d.watching = False; lc.stop(); L.hands.close()


if __name__ == "__main__":
    "claude" in sys.argv or rules()
    "rules" in sys.argv or main()
    print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
