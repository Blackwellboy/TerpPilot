"""Do things land where they are dropped, also on a page that is behind? A page with the ways real pages do it (drops.html): the browser's own drag and drop, lists in the way of dnd-kit,
SortableJS and react-beautiful-dnd, long lists that scroll, a map, sliders. And a practice window that files are dropped on (drops.ps1). Each time the page itself is asked where the thing is.

    python lab/aside.py lab/drops_test.py             each way once, some on a page that is behind
    python lab/aside.py lab/drops_test.py 50          so many drags in a row, one way after the other. "50 behind": on a page that stops for a quarter of a second again and again
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from strokes_test import check, bad, lab, run
from carry_test import host
HERE, OUT = Path(__file__).resolve().parent, Path(SCRATCH + "/drops"); OUT.mkdir(parents=True, exist_ok=True)
NAMES = dict(kit="Alpha Bravo Charlie Delta Echo".split(), sort="Anna Bert Cleo Dora Emil".split(), rbd="Red Green Blue White Black".split(), rows=[f"Row {i}" for i in range(101, 141)], lines=[f"Line {i}" for i in range(201, 241)])


def goes(box, what, to, edge):
    """This step, and the order that has to come of it."""
    want = [x for x in NAMES[box] if x != what]; want.insert(want.index(to) + (edge == "after"), what)
    return {"from": what, "to": to, "edge": edge}, lambda js: js(f"order('{box}')") == want


near = lambda js, x, want, off: abs(js(f"parseFloat({x})") - want) < off
WAYS = {"a card to the other column": ({"from": "Film the intro", "to": "Pick a song"}, lambda js: "Film the intro" in js("order('doing')")),
        "a list like dnd-kit, down": goes("kit", "Alpha", "Delta", "after"), "and up": goes("kit", "Echo", "Bravo", "before"),
        "a list like SortableJS, down": goes("sort", "Anna", "Dora", "after"), "and up ": goes("sort", "Emil", "Bert", "before"),
        "a list like react-beautiful-dnd, down": goes("rbd", "Red", "White", "after"), "and up  ": goes("rbd", "Black", "Green", "before"),
        "a row of a long list": goes("rows", "Row 102", "Row 106", "after"), "one that scrolls by itself at the edge": goes("lines", "Line 202", "Line 206", "after"),
        "to a row far out of sight": goes("rows", "Row 102", "Row 125", "after"), "the same with pointer events": goes("lines", "Line 202", "Line 225", "after"),
        "a pin on the map": ({"from": "Van", "to": "Harbour"}, lambda js: near(js, "pin.style.left", 316, 16) and near(js, "pin.style.top", 200, 6)),
        "by so much": ({"from": "Van", "by": [100, 60]}, lambda js: near(js, "pin.style.left", 60 + js("outerWidth") * .1, 6)),
        "a slider": (dict(id="Loudness", slide=70), lambda js: near(js, "range.value", 140, 5)), "a slider of the page's own": (dict(id="Warmth", slide=40), lambda js: near(js, "at", 40, 2.5))}


def page(many=0, behind=False):
    import lab_chrome as lc, strokes
    from hands import Hands
    from pc import Trouble

    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write((HERE / "drops.html").read_bytes())
        def log_message(self, *a): pass
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=site.serve_forever, daemon=True).start()
    h = Hands("drops"); h.call("set_agent_cursor_enabled", enabled=False)
    H = host(); S = strokes.Strokes(H)
    try:
        g, tab = lab(f"http://127.0.0.1:{site.server_port}/", h); js = lambda x: json.loads(tab.js(f"JSON.stringify({x})") or "null")
        for _ in range(60):             # a busy PC: Chrome says what is on a page when it gets to it
            if any(r["label"] == "Takes nothing" for r in g.read().body): break
            time.sleep(.2)

        def drag(what, step, right, says=None, before="0"):
            """right: is it so on the page? says: what he has to be told, else nothing."""
            js("(behind(0),fresh(),mood='',once=0,1)"); tab.js("new Promise(f=>requestAnimationFrame(()=>requestAnimationFrame(f)))"); time.sleep(.3)      # what it looked like before must be gone, also for who reads it
            js(f"({before},1)"); time.sleep(.2); g.read(); r, ms, _ = run(S, dict(step, do="drag"), g)
            end = time.time() + 1
            while not (ok := bool(right(js))) and time.time() < end: time.sleep(.05)
            check(what, ok and (r is None if says is None else says in str(r)), f"{ms} ms | {r}" + ("" if ok else f" | {js('log')}")); return ms
        if many:
            ways = [w for w in WAYS if "slider" not in w]; took = sorted(drag(f"{n + 1}: {(way := ways[n % len(ways)]).strip()}", *WAYS[way], before="behind(250,120)" if behind else "0") for n in range(many))
            print(f"INFO {many - len(bad)} of {many} landed, {took[len(took) // 2]} ms in the middle, {took[-1]} at most"); return
        for way, (step, right) in WAYS.items(): drag(way, step, right)
        for way in ("a card to the other column", "and up", "and up  ", "to a row far out of sight"): drag("a page that is behind: " + way.strip(), *WAYS[way], before="once=600")
        still = lambda box: lambda js: js(f"order('{box}')") == NAMES[box]
        for way in ("a row of a long list", "a pin on the map", "one that scrolls by itself at the edge"):
            step, right = WAYS[way]; drag("the page itself is scrolled, and stays so: " + way, step, lambda js: right(js) and js("scrollY == startY && Math.abs(startY - 90) < 1"), before="document.body.style.height='3000px',scrollTo(0,90),window.startY=scrollY"); js("(document.body.style.height='',scrollTo(0,0),1)")
        drag("somewhere else, and only the place was named", {"from": "Alpha", "to": "Bravo"}, lambda js: js("order('kit')").index("Alpha") == 4, "somewhere else on the page", "mood='wrong'")
        drag("a page that puts it somewhere else: he is told where", {"from": "Alpha", "to": "Charlie", "edge": "after"}, lambda js: js("order('kit')").index("Alpha") == 4, "it is now after 'Echo'", "mood='wrong'")
        drag("a page that puts it back: never said to have moved", {"from": "Alpha", "to": "Charlie", "edge": "after"}, still("kit"), "nothing on the page", "mood='back'")
        drag("a place that takes nothing", {"from": "Film the intro", "to": "Takes nothing"}, lambda js: "Film the intro" in js("order('todo')"), "does not take it")
        drag("the same on a page that is behind", {"from": "Film the intro", "to": "Takes nothing"}, lambda js: "Film the intro" in js("order('todo')"), "does not take it", "once=600")
        js("(rows.querySelectorAll('div')[24].textContent='Delete everything',1)"); time.sleep(.3); drag("out of sight and it would have to be asked about: not done", {"from": "Row 102", "to": "Delete everything"}, lambda js: js("order('rows')")[1] == "Row 102", "too far apart", "rows.querySelectorAll('div')[24].textContent='Delete everything'")
        drag("nor with another button", {"from": "Line 202", "to": "Line 225", "button": "right"}, still("lines"), "too far apart")
        going = S.going
        def stops():
            if js("lines.scrollTop>300"): raise Trouble("you said stop")
        S.going = stops; drag("stopped when the list has scrolled already: all stands as before", {"from": "Line 202", "to": "Line 225", "edge": "after"}, lambda js: still("lines")(js) and js("lines.scrollTop<50"), "you said stop"); S.going = going
        once, tries = S.once, []
        S.once = lambda *a: tries.append(1) or ((None, True) if len(tries) < 2 else once(*a)); drag("broken off by the browser at once: picked up again", *WAYS["a list like dnd-kit, down"])
        check("nothing was asked", not H.asked, str(H.asked))
        H.yes = True; tries.clear(); drag("but never a second time on one yes", {"from": "Row 102", "to": "Delete everything"}, lambda js: js("order('rows')")[1] == "Row 102", "nothing on the page", "rows.querySelectorAll('div')[3].textContent='Delete everything'")
        check("asked once, tried once", len(H.asked) == len(tries) == 1, f"{H.asked} {len(tries)}"); H.asked.clear(); tries.clear()
        def slid(*a): tries.append(1); js("(rows.prepend(rows.lastElementChild),1)"); return None, True
        S.once = slid; drag("nor when another row lies there by now", {"from": "Row 105", "to": "Row 107", "edge": "after"}, lambda js: js("order('rows')")[0] == "Row 140", "it is now after 'Row 104'")
        check("and it was not touched again", len(tries) == 1, str(len(tries))); S.once = once
        H.yes, one = True, OUT / "a note.txt"; one.write_text("hello from a file", "utf-8"); H.system.found = [str(one)]
        for name, before in (("a file onto the page", "0"), ("and onto one that is behind", "behind(700,100)")): drag(name, {"file": 1, "to": "Drop files here"}, lambda js: js("got") == [["a note.txt", "hello from a file"]], before=before); js("(behind(0),1)")
        through(js, g)
    finally:
        lc.stop(); h.close(); site.shutdown()


def through(js, g):
    """The way through the app itself: his words, the planner with steps that are written down here, the drag, and what the planner hears of it."""
    import soak_test as soak
    soak.how(); soak.parts.NOW = soak.parts.read("none"); now = soak.parts.NOW; now["voice"]["use"], now["ears"]["use"], now["addons"]["use"] = "none", "off", ["strokes"]
    s = soak.app.Session(soak.push, {g.at["pid"]}, soak.OUT / "data/calls")
    here = [dict(window_id=g.at["window_id"], pid=g.at["pid"], app_name="chrome.exe", title="Drops practice", is_on_screen=True, minimized=False, z_index=1, bounds=dict(width=900, height=700))]
    steps = lambda step, say: soak.how(windows=here, steps=[dict(step, do="drag"), dict(do="done", say=say)])
    try:
        js("(fresh(),mood='',once=600,1)"); steps({"from": "Film the intro", "to": "Doing"}, "The film card is under Doing."); r = soak.ask(s, "put the film card under doing")
        check("the app: a card on a page that is behind", r[0] == "done" and "Film the intro" in js("order('doing')"), str(r))
        js("(fresh(),mood='wrong',once=0,1)"); time.sleep(1); n = len(soak.got("claude")); steps({"from": "Alpha", "to": "Charlie", "edge": "after"}, "Alpha is after Charlie."); r = soak.ask(s, "put alpha after charlie")
        check("the app: it went somewhere else: the planner reads that before its word counts", any("it is now after" in m["what"] for m in soak.got("claude")[n:]), str(r))
    finally:
        s.close()


def window():
    import strokes
    from desk import Desk
    from hands import Hands
    from pilot import Window
    h, d = Hands("drops"), Desk("drops", "drops.ps1"); H = host(); S = strokes.Strokes(H); H.yes, one = True, OUT / "a note.txt"; one.write_text("hello", "utf-8"); H.system.found = [str(one)]
    try:
        win = Window(h, d.pid, next(x["window_id"] for x in h.call("list_windows")["data"]["windows"] if x["pid"] == d.pid and x["title"] == "Drop Room")); win.read()
        for what, to, box in (("a file onto a program", "Attachments", "new"), ("and onto one of the old kind", "Old shelf", "old")):
            r, ms, _ = run(S, {"do": "drag", "file": 1, "to": to}, win); end = time.time() + 2
            while d.state()[box] != ["a note.txt"] and time.time() < end: time.sleep(.05)
            check(what, r is None and d.state()[box] == ["a note.txt"], f"{ms} ms | {r}")
        was = d.state(); r, ms, _ = run(S, {"do": "drag", "file": 1, "to": "Takes nothing"}, win); check("a part of it that takes none", "does not take files" in str(r) and d.state() == was, str(r))
    finally:
        d.close(); h.close()


if __name__ == "__main__":
    many = next((int(x) for x in sys.argv[1:] if x.isdigit()), 0)
    if not many: window()
    page(many, "behind" in sys.argv)
    print("FAILED: " + ", ".join(bad) if bad else "all good"); sys.exit(bool(bad))
