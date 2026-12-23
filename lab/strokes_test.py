"""Dragging and drawing in apps, for real, against a practice page and excalidraw.com in the separate test Chrome.

    TERPPILOT_LAB=strokes python lab/aside.py lab/strokes_test.py

What uses the clipboard runs on a window station of its own, because all desktops of a station share one clipboard and that one is his.
There Windows draws nothing, so the board's picture comes from the page's debugging port instead of from the window.
"""
from here import LAB, ROOT, SCRATCH
import base64, ctypes as c, io, json, math, os, subprocess, sys, threading, time
from pathlib import Path
from ctypes import wintypes as w
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(SCRATCH + "/strokes"); BEST = OUT / "best"; BEST.mkdir(parents=True, exist_ok=True)
PAGE = """<!doctype html><title>Strokes practice</title><style>body{font:16px sans-serif;margin:20px;user-select:text}li,.d{width:220px;padding:10px;margin:4px;background:#dde;list-style:none;user-select:none;touch-action:none}
#track{width:300px;height:12px;background:#ccd;position:relative;margin:24px 0}#thumb{width:20px;height:20px;background:#36c;position:absolute;top:-4px;left:0;touch-action:none}#pad{border:1px solid #999;touch-action:none}#col{position:absolute;left:420px;top:20px}#zone{width:220px;height:60px;border:2px dashed #888}</style>
<p id=text>The quick brown fox jumps over the lazy dog near the river bank.</p>
<label>Loudness <input id=range type=range min=0 max=200 value=20 style="width:300px" aria-label="Loudness"></label>
<div id=track><div id=thumb role=slider tabindex=0 aria-label="Warmth" aria-valuemin=0 aria-valuemax=50 aria-valuenow=0></div></div>
<ul id=list style="padding:0"><li role=button>Alpha<li role=button>Bravo<li role=button>Charlie<li role=button>Delta</ul>
<div class=d draggable=true id=drag5 role=button>Old style card</div><div id=zone role=button aria-label="Drop zone">Drop zone</div>
<div id=col><canvas id=pad width=640 height=420></canvas><br><button id=btn>Press me twice</button><p id=ev></p></div>
<script>window.log=[];window.board={x:0,y:0,pts:[],keys:[]};const $=i=>document.getElementById(i);
thumb.onpointerdown=e=>{thumb.setPointerCapture(e.pointerId);thumb.o=e.clientX-thumb.offsetLeft;thumb.on=1};thumb.onpointermove=e=>{if(!thumb.on)return;let x=Math.max(0,Math.min(280,e.clientX-thumb.o));thumb.style.left=x+'px';thumb.setAttribute('aria-valuenow',Math.round(x/280*50))};thumb.onpointerup=()=>thumb.on=0;
let held=null;list.onpointerdown=e=>{held=e.target.closest('li');list.setPointerCapture(e.pointerId)};list.onpointermove=e=>{if(!held)return;for(const li of list.children){if(li===held)continue;const r=li.getBoundingClientRect();if(e.clientY>r.top&&e.clientY<r.bottom){const after=e.clientY>r.top+r.height/2;list.insertBefore(held,after?li.nextSibling:li);break}}};list.onpointerup=()=>held=null;
drag5.ondragstart=e=>{log.push('dragstart');e.dataTransfer.setData('text','card')};drag5.ondragend=()=>log.push('dragend');zone.ondragover=e=>e.preventDefault();zone.ondrop=e=>{e.preventDefault();log.push('drop')};
const cx=pad.getContext('2d');let on=0,sp=0;addEventListener('keydown',e=>{if(e.code=='Space'){sp=1;e.preventDefault()}});addEventListener('keyup',e=>{if(e.code=='Space')sp=0});
pad.onpointerdown=e=>{pad.setPointerCapture(e.pointerId);on=e.button==1||sp?2:1;board.keys.push([e.shiftKey,e.ctrlKey,e.altKey,e.button]);cx.beginPath();cx.moveTo(e.offsetX,e.offsetY);board.pts.push([])};pad.onpointermove=e=>{if(on==2){board.x+=e.movementX;board.y+=e.movementY;cx.fillStyle='#fc6';cx.fillRect(Math.random()*600,Math.random()*400,20,20)}else if(on==1){for(const q of e.getCoalescedEvents()){board.pts.at(-1).push([q.offsetX,q.offsetY]);cx.lineTo(q.offsetX,q.offsetY)}cx.stroke()}};pad.onpointerup=()=>on=0;pad.onauxclick=e=>e.preventDefault();
btn.ondblclick=()=>log.push('double');btn.oncontextmenu=e=>{e.preventDefault();log.push('menu')};btn.onmouseenter=()=>log.push('hover');</script>"""
FLOW = dict(k="flow", nodes=[["a", "Browser"], ["b", "Server"], ["c", "Database", "blue"], ["d", "Cache", "amber"], ["e", "Queue"], ["f", "Worker", "violet"]],
            edges=[["a", "b", "asks"], ["b", "c", "reads"], ["b", "d", "checks"], ["b", "e", "adds"], ["e", "f", "feeds"], ["f", "c", "writes"]])
WAVE = dict(k="free", tone="white", points=[[60, 700], [120, 500], [200, 420], [280, 500], [330, 640], [400, 700], [470, 560], [540, 420], [620, 500], [660, 660], [740, 690], [800, 560], [860, 430], [930, 500], [960, 640]])
DECIDE = [dict(k="box", id="x", x=100, y=200, w=220, h=120, text="Idea", tone="amber"), dict(k="diamond", id="y", x=440, y=160, w=240, h=220, text="Good?"), dict(k="ellipse", id="z", x=780, y=200, w=200, h=130, text="Ship it", tone="lime"),
          {"k": "arrow", "from": "x", "to": "y"}, {"k": "arrow", "from": "y", "to": "z", "text": "yes"}, dict(k="text", x=380, y=40, text="How we decide", size="l")]
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


class Host:
    goal, said, asked, seen, notes = "", "", [], [], []
    def push(self, t, **d): self.seen.append((time.perf_counter(), t, d))
    def log(self, kind, **d): self.notes.append(d); print("   note:", d)
    def approve(self, what, item=""): self.asked.append(what); return False


def lab(url, hands=None):
    """The test Chrome with this page. On a station without a screen its window never counts as visible, so it is found by its size."""
    import lab_chrome as lc, native, page
    from native import u
    if hands:
        p, hwnd = lc.start(hands, url)
        time.sleep(3)
    else:
        p, hwnd = subprocess.Popen([lc.CH, "--user-data-dir=" + lc.PROFILE, f"--remote-debugging-port={lc.PORT}", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--mute-audio", "--window-position=60,60",
                                    "--window-size=1400,1000", "--hide-crash-restore-bubble", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), None
        end = time.time() + 20
        while time.time() < end and not hwnd:
            time.sleep(.5)
            found = []

            def visit(x, _):
                z, r = w.DWORD(), w.RECT()
                u.GetWindowThreadProcessId(x, c.byref(z)); u.GetWindowRect(x, c.byref(r))
                if z.value == p.pid and native.kind(x) == "Chrome_WidgetWin_1" and r.bottom - r.top > 700: found.append(x)
                return True
            u.EnumWindows(native.PROC(visit), 0)
            hwnd = found[0] if found else None
        json.dump(dict(pid=p.pid, hwnd=hwnd), open(lc.HOME / "lab.json", "w"))
        time.sleep(4)
    for left in range(80):
        try: tab = lc.Tab(next(x for x in lc.pages() if url.split("/")[2] in x["url"])["webSocketDebuggerUrl"]); break
        except (OSError, StopIteration): time.sleep(.5)
    if "excalidraw" in url:             # what an earlier run left on the board
        tab.js("localStorage.clear()"); tab.call("Page.reload"); time.sleep(4)
    g = page.Page(hands, p.pid, hwnd); g.app = "chrome.exe"; g.read()
    return g, tab


def truth(tab):
    time.sleep(.6)              # it saves itself half a second after a change
    return [e for e in json.loads(tab.js("localStorage.getItem('excalidraw')") or "[]") if not e.get("isDeleted")]


def shot(tab, path):
    Path(path).write_bytes(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))


def run(S, step, g):
    from pc import Trouble
    t = time.perf_counter()
    first = len(S.host.seen)
    try: r = S.serve(step, g)
    except Trouble as e: r = f"Trouble: {e}"
    began = next((s[0] for s in S.host.seen[first:]), t) - t
    return r, round(1000 * (time.perf_counter() - t)), round(1000 * began)


# ---- on the hidden desktop: the practice page, and the board as Windows shows it
def desktop():
    import http.server, strokes, lab_chrome as lc
    from hands import Hands
    from native import u

    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
        def log_message(self, *a): pass
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 47746), Serve).serve_forever, daemon=True).start()
    h = Hands("strokes"); h.call("set_agent_cursor_enabled", enabled=False)
    S, real = strokes.Strokes(Host()), []
    for name in ("move", "button"): setattr(strokes.Layer, name, staticmethod(lambda *a: real.append(a)))      # the only two ways to his mouse; Windows does not say on this desktop where it is
    try:
        g, tab = lab("http://127.0.0.1:47746/", h)
        js = lambda x: json.loads(tab.js(f"JSON.stringify({x})"))
        front = u.GetForegroundWindow()
        r, ms, began = run(S, {"do": "drag", "id": "Loudness", "slide": 70}, g); check("a plain slider to 70 percent", r is None and js("+range.value") in range(136, 145), f"{js('+range.value')} of 200, {ms} ms, moving after {began} | {r}")
        r, ms, _ = run(S, {"do": "drag", "id": "Loudness", "slide": 0}, g); check("and to nothing", r is None and js("+range.value") == 0, f"{js('+range.value')}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "id": "Warmth", "slide": 40}, g); check("a home-made slider to 40 percent", abs(js("+thumb.getAttribute('aria-valuenow')") - 20) <= 1, f"{js('thumb.getAttribute(`aria-valuenow`)')} of 50, {ms} ms | {r}")
        order = lambda: js("[...list.children].map(x=>x.textContent.trim())")
        r, ms, _ = run(S, {"do": "drag", "from": "Alpha", "to": "Charlie", "edge": "after"}, g); check("a list put in another order", order() == ["Bravo", "Charlie", "Alpha", "Delta"], f"{order()}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "from": "Delta", "to": "Bravo", "edge": "before"}, g); check("and upwards", order() == ["Delta", "Bravo", "Charlie", "Alpha"], f"{order()}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "select": "brown fox jumps"}, g); check("text marked", js("getSelection().toString()") == "brown fox jumps", f"{js('getSelection().toString()')!r}, {ms} ms | {r}")
        b = js("(()=>{const r=pad.getBoundingClientRect();return [r.left,r.top,r.width,r.height,devicePixelRatio]})()"); d = g.doc.CurrentBoundingRectangle; R = w.RECT(); c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(g.at["window_id"]), 9, c.byref(R), 16)
        at = lambda x, y: [1000 * (d.left + (b[0] + x) * b[4] - R.left) / (R.right - R.left), 1000 * (d.top + (b[1] + y) * b[4] - R.top) / (R.bottom - R.top)]
        ring = [at(320 + 120 * math.cos(a / 9), 210 + 120 * math.sin(a / 9)) for a in range(58)]
        r, ms, _ = run(S, {"do": "drag", "points": ring}, g); p = js("board.pts.at(-1)"); off = max((abs(math.dist(q, (320, 210)) - 120) for q in p), default=99)
        check("a circle drawn freehand", r is None and len(p) > 40 and off < 3, f"{len(p)} points, at most {off:.1f} off the line, {ms} ms | {r}"); shot(tab, OUT / "page.png")
        r, ms, _ = run(S, {"do": "drag", "points": [at(100, 100), at(200, 160)], "button": "middle"}, g); check("a canvas pulled with the wheel button", [round(v) for v in js("[board.x,board.y]")] == [100, 60] or abs(js("board.x")) > 60, f"{js('[board.x,board.y,board.keys.at(-1)]')}, {ms} ms | {r}")
        was = js("board.x"); r, ms, _ = run(S, {"do": "drag", "points": [at(300, 100), at(200, 100)], "hold": "space"}, g); check("and with space held", js("board.x") - was < -60, f"{js('board.x')}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "points": [at(20, 380), at(120, 400)], "hold": ["shift"]}, g); check("shift held", js("board.keys.at(-1)") == [True, False, False, 0], f"{js('board.keys.at(-1)')} | {r}")
        plain = S.pen
        def held(g): p = plain(g); p.stuck = True; return p             # only the way around a held ctrl; that Windows reports one cannot be staged here
        S.pen = held; r, ms, _ = run(S, {"do": "drag", "points": [at(20, 300), at(120, 330)]}, g); S.pen = plain
        check("the way around a held ctrl draws the same line", r is None and js("board.keys.at(-1)") == [False, False, False, 0] and len(js("board.pts.at(-1)")) > 5, f"{len(js('board.pts.at(-1)'))} points, {ms} ms | {r}")
        for act, word in (("double", "double"), ("right", "menu"), ("hover", "hover")):
            js("log.length=0"); r, ms, _ = run(S, {"do": "drag", "act": act, "at": "Press me twice"}, g); time.sleep(.1); check(act, r is None and word in js("log"), f"{js('log')}, {ms} ms | {r}")
        js("log.length=0"); r, ms, _ = run(S, {"do": "drag", "from": "Old style card", "to": "Drop zone"}, g); time.sleep(.5); print("INFO an old style (HTML5) drag with messages:", js("log"), f"{ms} ms | {r}")
        cursor = [s for s in S.host.seen if s[1] == "draw"]; gaps = [b_[0] - a_[0] for a_, b_ in zip(cursor, cursor[1:])]
        check("the second pointer is shown, at most 60 a second", len(cursor) > 50 and sorted(gaps)[len(gaps) // 10] > .012 and all(set(s[2]) == {"k", "x", "y", "down"} for s in cursor), f"{len(cursor)} messages, last {cursor[-1][2]}")
        check("his mouse was never asked for, and the window in front stayed", u.GetForegroundWindow() == front and not real)
        tab.close(); lc.stop(); time.sleep(1)
        g, tab = lab("https://excalidraw.com/", h)
        front = u.GetForegroundWindow()
        x = strokes.Excalidraw(g, S.pen(g)); a = x.area; 
        for n in range(3): x.tool("r"); x.pen.stroke([(a[0] + 60 + 560 * n, a[1] + 200), (a[0] + 460 + 560 * n, a[1] + 700)], 120)
        x.pen.key("escape"); old = truth(tab)
        t = time.perf_counter(); image, _ = strokes.picture(g.at["window_id"]); one = time.perf_counter() - t; t = time.perf_counter(); strokes.empty(image, (300, 200)); print(f"INFO looking takes {1000 * one:.0f} ms, finding room {1000 * (time.perf_counter() - t):.0f} ms")
        q = S.quick("move to a blank area", g); check("he says: move to a blank area", q == {"do": "drag", "act": "pan", "way": "blank"}, str(q))
        r, ms, began = run(S, q, g); view = tab.js("new Promise(f=>setTimeout(()=>f(localStorage.getItem('excalidraw-state')),700))"); s = json.loads(view); e = max(old, key=lambda q: q['x'])
        check("the board is moved until it is empty there", r is None and e["x"] + e["width"] + s["scrollX"] < 420 and len(truth(tab)) == 3, f"{ms} ms, moving after {began}; the box now ends at {e['x'] + e['width'] + s['scrollX']:.0f} of 1386 | {r}"); shot(tab, OUT / "blank.png")
        for said, key, ok in (("zoom out", "zoom", lambda a_, b_: b_ < a_), ("zoom in", "zoom", lambda a_, b_: b_ > a_)):
            z = json.loads(tab.js("localStorage.getItem('excalidraw-state')"))["zoom"]["value"]; r, ms, _ = run(S, S.quick(said, g), g); time.sleep(.7); z2 = json.loads(tab.js("localStorage.getItem('excalidraw-state')"))["zoom"]["value"]; check(said, ok(z, z2), f"{z:.2f} to {z2:.2f}, {ms} ms | {r}")
        x = strokes.Excalidraw(g, S.pen(g)); a = x.area; x.tool("o"); x.pen.stroke([(a[0] + 500, a[1] + 300), (a[0] + 700, a[1] + 500)], 150); n = len(truth(tab)); g.read(); r, ms, _ = run(S, S.quick("undo that", g), g); check("undo that", n == 4 and len(truth(tab)) == 3, f"{n} then {len(truth(tab))}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "act": "zoom", "way": "fit"}, g); check("fit it on the screen", r is None, f"{ms} ms | {r}")
        check("again: his mouse never asked for, the window in front stayed", u.GetForegroundWindow() == front and not real)
    finally:
        lc.stop(); h.close()


# ---- on a station of its own: whole drawings and the clipboard
def station():
    import numpy as np, strokes, lab_chrome as lc
    from PIL import Image
    from native import u
    held = strokes.Clip(); held.kept = []; html = u.RegisterClipboardFormatW("HTML Format"); dib = bytes((c.c_uint32 * 10)(40, 2, 2, 1 | 24 << 16)) + bytes(range(16))
    mine = [(13, "his own words\0".encode("utf-16-le")), (html, b"<b>his own words</b>\0"), (8, dib), (u.RegisterClipboardFormatW("Some App"), bytes(range(256)) * 400)]

    def on_it():
        with strokes.Clip() as x: return {n: bytes(d) for n, d in x.kept if isinstance(d, bytes)}
    held.fill(mine); before = on_it()
    with strokes.Clip() as x: x.put("something else"); inside = x.text()
    check("the clipboard comes back: text, web text, picture, an app's own data", inside == "something else" and on_it() == before and all(before[n][:len(d)] == d for n, d in mine), f"{sorted(before)}")
    with strokes.Clip() as x: x.put("something else"); strokes.Clip().put("he copied this meanwhile")
    check("what he copies meanwhile stays", held.text() == "he copied this meanwhile"); held.fill(mine); before = on_it()
    ours = '{"type":"excalidraw/clipboard","elements":[]}'
    def slow(after, text): return lambda: threading.Timer(after, lambda: strokes.Clip.fill(held, [(13, (text + "\0").encode("utf-16-le"))])).start()
    with strokes.Clip() as clip: got = clip.copied(slow(.6, ours), .2)
    time.sleep(.2); early = on_it() == before; time.sleep(.6); check("an answer that comes after we are done does not stay on his clipboard", got is None and early and on_it() == before)
    with strokes.Clip() as clip: clip.copied(slow(.5, ours), .1)
    with strokes.Clip() as clip: got = clip.copied(slow(.05, ours + " "), .5)
    time.sleep(.9); check("nor when the next drawing has begun by then", got == ours + " " and on_it() == before, f"{got!r}")
    with strokes.Clip() as clip: clip.copied(slow(.7, ours), .1)
    time.sleep(.2); slow(0, "he copied this meanwhile")(); time.sleep(.2); check("and what he copies while we wait stays", held.text() == "he copied this meanwhile"); time.sleep(.7); held.fill(mine); before = on_it()
    try:
        g, tab = lab("https://excalidraw.com/")

        def look(hwnd):
            im = np.array(Image.open(io.BytesIO(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))).convert("RGB"))[:, :, ::-1]
            b, R = g.doc.CurrentBoundingRectangle, w.RECT(); u.GetWindowRect(hwnd, c.byref(R)); y, x_ = b.top - R.top, b.left - R.left
            full = np.zeros((R.bottom - R.top, R.right - R.left, 3), np.uint8); full[y:y + im.shape[0], x_:x_ + im.shape[1]] = im[:full.shape[0] - y, :full.shape[1] - x_]; return full, (R.left, R.top)
        strokes.picture = look
        S = strokes.Strokes(Host())

        parts, had = [], set()

        def part(e):                    # the rectangle each drawing takes up
            new = [q for q in e if q["id"] not in had]; had.update(q["id"] for q in e)
            parts.append((min(q["x"] for q in new), min(q["y"] for q in new), max(q["x"] + q["width"] for q in new), max(q["y"] + q["height"] for q in new)))

        def drawn(e): return {q["id"]: q for q in e}, {q["containerId"]: q["originalText"] for q in e if q["type"] == "text" and q.get("containerId")}
        r, ms, began = run(S, {"do": "sketch", "scene": [FLOW]}, g); e = truth(tab); part(e); by, said = drawn(e); shot(tab, BEST / "1-six-boxes-by-hand.png")
        links = {(said.get(q["startBinding"]["elementId"]), said.get(q["endBinding"]["elementId"]), said.get(q["id"])) for q in e if q["type"] == "arrow" and q["startBinding"] and q["endBinding"]}; names = dict(map(lambda n: (n[0], n[1]), FLOW["nodes"]))
        fills = {said[q["id"]]: q["backgroundColor"] for q in e if q["type"] == "rectangle"}
        check("six boxes and six arrows, by hand, tied and labelled", r is None and links == {(names[a], names[b], t) for a, b, t in FLOW["edges"]} and len(e) == 24 and not S.host.notes, f"{ms} ms, first move after {began}, {len(e)} things | {r}")
        check("in under five seconds", ms < 5000, f"{ms} ms"); check("in the right colours", fills == dict(Browser="#b2f2bb", Server="transparent", Database="#a5d8ff", Cache="#ffec99", Queue="transparent", Worker="#d0bfff"), str(fills))
        check("the clipboard is his again", on_it() == before); first = {q["id"]: (q["x"], q["y"], q["version"]) for q in e}
        r, ms, _ = run(S, {"do": "sketch", "scene": [WAVE]}, g); e = truth(tab); part(e); line = next((q for q in e if q["type"] == "freedraw"), None); check("a freehand line", r is None and line and len(line["points"]) > 40, f"{len(line['points']) if line else 0} points, {ms} ms | {r}"); shot(tab, BEST / "2-freehand.png")
        r, ms, _ = run(S, {"do": "sketch", "scene": DECIDE}, g); e = truth(tab); part(e); shot(tab, BEST / "3-decision.png"); check("a decision, with a diamond, an ellipse and a title", r is None and {q["type"] for q in e} >= {"diamond", "ellipse", "text"}, f"{ms} ms | {r}")
        r, ms, _ = run(S, {"do": "sketch", "scene": [FLOW], "way": "paste"}, g); e = truth(tab); part(e); check("the six boxes in one go", r is None and sum(q["type"] == "arrow" for q in e) == 14, f"{ms} ms | {r}")
        chart = [dict(k="chart", type="bar", title="Sales", data=[["Mon", 4], ["Tue", 7], ["Wed", 5], ["Thu", 9]])]; r, ms, _ = run(S, {"do": "sketch", "scene": chart}, g); check("a chart", r is None, f"{ms} ms | {r}"); shot(tab, OUT / "chart.png")
        e = truth(tab); part(e); write, lost = strokes.Excalidraw.label, []
        def skip(self, text): lost.append(text) if not lost else write(self, text)          # a busy moment swallows the first label
        strokes.Excalidraw.label = skip; n = len(e); r, ms, _ = run(S, {"do": "sketch", "scene": DECIDE[:5]}, g); strokes.Excalidraw.label = write; e = truth(tab); part(e)
        check("a label got lost: only that drawing is taken away and done again", r is None and lost and S.host.notes and len(e) == n + 9, f"{len(e) - n} new things, {ms} ms | {r}"); now = {q["id"]: (q["x"], q["y"], q["version"]) for q in e}; check("nothing that was there has changed", all(now.get(i) == v for i, v in first.items()))
        over = [(n, m) for n, p in enumerate(parts) for m, q in enumerate(parts[:n]) if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]]
        check("and no drawing lies on top of another", len(parts) == 6 and not over, str(over))
        run(S, {"do": "drag", "act": "zoom", "way": "fit"}, g); time.sleep(.8); shot(tab, BEST / "4-whole-board.png")
        check("the clipboard is still his", on_it() == before)
        for what, view in (("the last drawing goes, all of it, although the board was moved", None), ("and the one before it", None)):
            was = {q["id"]: (q["x"], q["y"]) for q in truth(tab)}; gone = S.mine[-1][1]; r, ms, _ = run(S, {"do": "drag", "act": "undo", "mine": True}, g); here = {q["id"]: (q["x"], q["y"]) for q in truth(tab)}
            check(what, r is None and here == {i: v for i, v in was.items() if i not in gone} and gone, f"{len(was)} to {len(here)}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "sketch", "scene": [FLOW]}, g); was = truth(tab); r, ms, _ = run(S, {"do": "drag", "act": "undo", "mine": True}, g); check("straight after drawing", r is None and len(was) - len(truth(tab)) == 24, f"{ms} ms | {r}"); check("and the clipboard is his, still", on_it() == before)
        S.halt = False; threading.Timer(.9, S.stop).start(); r, ms, _ = run(S, {"do": "sketch", "scene": [FLOW]}, g); check("stop stops it", "stop" in str(r) and ms < 1500, f"{ms} ms | {r}"); check("and the clipboard is his", on_it() == before)
    finally:
        lc.stop()


def rules():
    """What needs no window: his own mouse, faked; what is said; and the layout."""
    import strokes
    from pc import Trouble

    class Fake:
        def __init__(self, grab=None): self.at, self.did, self.n, self.grab = (50, 60), [], 0, grab
        def where(self): return self.at
        def move(self, x, y): self.n += 1; self.at = (x, y); self.did.append(("move", x, y))
        def button(self, name, down): self.did.append((name, down))
        def wait(self, s):
            if self.grab and self.n == self.grab: self.at = (900, 900)
    f = Fake(); strokes.Real(f).stroke([(100, 100), (300, 200)]); check("his mouse, borrowed: pressed once, let go once, put back", f.did.count(("left", True)) == 1 and f.did[-2:] == [("left", False), ("move", 50, 60)] and ("move", 300, 200) in f.did)
    f, why = Fake(20), ""
    try: strokes.Real(f).stroke([(100, 100), (300, 200)])
    except Trouble as e: why = str(e)
    check("he moves it: let go at once and left where he has it", why and f.did[-1] == ("left", False) and f.at == (900, 900) and f.n == 20, why)
    f = Fake(1); why = ""
    try: strokes.Real(f).stroke([(100, 100), (300, 200)])
    except Trouble as e: why = str(e)
    check("he moves it before the press: nothing is pressed", why and ("left", True) not in f.did)
    f = Fake(); why = ""
    def stop(): raise Trouble("you said stop")
    try: strokes.Real(f).stroke([(100, 100), (300, 200)], going=stop)
    except Trouble as e: why = str(e)
    check("stop: let go and put back", f.did[-2:] == [("left", False), ("move", 50, 60)] and why)
    S, W = strokes.Strokes(Host()), type("P", (), dict(url="https://excalidraw.com/", tap=1, rows={}, body=[], at=dict(window_id=0)))()
    for said, ok in (("use my mouse to drag it", 1), ("take my mouse and draw a circle", 1), ("my mouse is broken", 0), ("click the mouse settings", 0)): check(f"may it take his mouse: {said}", bool(strokes.MINE.search(said)) == bool(ok))
    for said, want in (("move to a blank area", "pan"), ("go to an empty spot on the board", "pan"), ("find a blank space", "pan"), ("zoom out a bit", "zoom"), ("zoom in", "zoom"), ("undo that", "undo"), ("redo", "redo"), ("undo the follow", None), ("zoom in on the problem with me", None), ("draw a box", None), ("move to the next tab", None)):
        q = S.quick(said, W); check(f"said: {said}", (q or {}).get("act") == want, str(q))
    W.url = "https://x.com/home"; check("only on a canvas", S.quick("undo that", W) is None)
    t = time.perf_counter(); [S.quick("could you write something nice about the way the river moves to a blank page", W) for _ in range(1000)]; check("deciding is quick", time.perf_counter() - t < 1, f"{1000 * (time.perf_counter() - t):.0f} microseconds each")
    for name, scene in dict(loop=[dict(k="flow", nodes=[["a", "Plan"], ["b", "Do"], ["c", "Check"], ["d", "Act"]], edges=[["a", "b"], ["b", "c"], ["c", "d"], ["d", "a", "again"]])], down=[dict(FLOW, way="down")], both=[dict(k="flow", nodes=["Me", "You"], edges=[["Me", "You", "hi"], ["You", "Me", "hello"]])]).items():
        items = strokes.plan(scene, 1150, 680); boxes = [i["box"] for i in items if i["k"] == "box"]; through = 0
        for i in items:
            if i["k"] == "link":
                for p, q in zip(i["points"], i["points"][1:]): through += any(o[0] < p[0] + (q[0] - p[0]) * n / 40 < o[2] and o[1] < p[1] + (q[1] - p[1]) * n / 40 < o[3] for o in boxes for n in range(41))
        check(f"no arrow runs through a box: {name}", not through and len({i['points'][0] + i['points'][-1] for i in items if i['k'] == 'link'}) == sum(i['k'] == 'link' for i in items))


def apart(*more, file=None):
    """Start the second half on a window station of its own, with a clipboard of its own."""
    import aside
    k, u, s, p = aside.k, aside.u, aside.Startup(), aside.Made()
    u.CreateWindowStationW.restype = u.GetProcessWindowStation.restype = u.CreateDesktopW.restype = w.HANDLE; u.SetProcessWindowStation.argtypes = [w.HANDLE]
    u.CreateWindowStationW.argtypes, u.CreateDesktopW.argtypes, u.GetUserObjectInformationW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p], [w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p], [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p]
    old, new, name = u.GetProcessWindowStation(), u.CreateWindowStationW(None, 0, 0x2037F, None), c.create_unicode_buffer(200)
    u.GetUserObjectInformationW(new, 2, name, 400, None); u.SetProcessWindowStation(new); u.CreateDesktopW("Desk", None, None, 0, 0x10000000, None); u.SetProcessWindowStation(old)
    s.cb, s.desktop, log = c.sizeof(s), name.value + "\\Desk", OUT / "station.log"
    os.environ["TERPPILOT_LAB"] = "strokest"
    subprocess.run([sys.executable, "-c", "import sys, time; sys.path[:0] = " + repr(sys.path[:2]) + "; import aside; aside.sweep(); time.sleep(1.5)"])       # a test Chrome that is still on its way out
    if not k.CreateProcessW(None, c.create_unicode_buffer(subprocess.list2cmdline([sys.executable, "-u", file or __file__, "station", str(log), *more])), None, None, False, 0x08000000, None, None, c.byref(s), c.byref(p)): sys.exit(f"no station: {c.get_last_error()}")
    k.WaitForSingleObject(p.process, 180000); code = w.DWORD(); k.GetExitCodeProcess(p.process, c.byref(code)); print(log.read_text("utf-8")); return code.value


if __name__ == "__main__":
    if sys.argv[1:2] == ["station"]:
        sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1)
        __import__("native").ahead()            # as the app does
        try: station()
        except BaseException: __import__("traceback").print_exc(); bad.append("it broke")
        os._exit(bool(bad))
    part = sys.argv[1:] or ["rules", "desktop", "drawings"]
    if "rules" in part: rules()
    if "desktop" in part: desktop()
    if "drawings" in part and apart(): bad.append("drawings")
    print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
