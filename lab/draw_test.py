"""Pictures of drawings, over pages like his, without touching a screen: overlay.html in a Chrome that has no window.

    python lab/draw_test.py look [name ...]         the set pieces, on light and dark pages, 1080p and 4K, into the temp folder, terppilot-lab/draw/shots
"""
from here import LAB, ROOT, SCRATCH
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ROOT)
import scene                                                            # noqa: E402

OUT = Path(SCRATCH + "/draw")
SHOTS = OUT / "shots"
UI = Path(ROOT + "/ui/overlay.html")
PAGE = """<!doctype html><meta charset=utf-8><style>
body{margin:0;font:16px/1.62 "Segoe UI",sans-serif;background:%(bg)s;color:%(fg)s}header{height:60px;border-bottom:1px solid %(line)s;display:flex;align-items:center;gap:28px;padding:0 36px;font-weight:600}
header span:last-of-type{margin-left:auto}button{font:600 15px "Segoe UI";padding:10px 20px;border-radius:20px;border:0;background:%(btn)s;color:%(btnfg)s}main{display:grid;grid-template-columns:1fr 360px;gap:56px;max-width:1500px;margin:44px auto;padding:0 36px}
h1{font-size:40px;line-height:1.15;margin:0 0 14px}.meta{color:%(dim)s;margin-bottom:22px}aside div{border:1px solid %(line)s;border-radius:12px;padding:16px;margin-bottom:16px}.pic{height:220px;border-radius:12px;background:%(pic)s;margin:20px 0}
</style><header><b>The Daily Orbit</b><span>Science</span><span>Markets</span><span>Culture</span><span style="opacity:.7">Search</span><button id=sub>Subscribe</button></header>
<main><article><h1 id=h>How a telescope the size of a bus unfolded itself in space</h1><div class=meta>By Priya Raman, 9 minute read</div>
<p>The mirror is six and a half metres across, too wide for any rocket, so engineers cut it into eighteen hexagons and folded it like a drop leaf table. <span id=s1>Each segment can be moved in steps ten thousand times thinner than a human hair.</span> That is how eighteen mirrors come to act as one.</p>
<div class=pic></div><p>Behind the mirror sits a shield of five thin layers, each as large as a tennis court. The side that faces the sun reaches 85 degrees, the other side stays below minus 230. <span id=s2>Nothing cools the camera except the shade.</span></p>
<p>It took two weeks to unfold, with more than three hundred steps that each had to work the first time. The team had practised the sequence for years, and still nobody slept much.</p><p>Since then the telescope has looked at galaxies whose light left them more than thirteen billion years ago, and at the air of planets around other stars.</p></article>
<aside><div><b id=side>Most read</b><br>Why the night sky is dark<br>The clock that loses a second in 30 billion years<br>What a black hole sounds like</div><div><b>Newsletter</b><br>One good story, every Sunday.<br><br><button id=join>Join free</button></div></aside></main>"""
LOOKS = dict(light=dict(bg="#fff", fg="#1b1d1a", line="#e4e6e1", btn="#111", btnfg="#fff", dim="#777", pic="linear-gradient(120deg,#d9e4ee,#f3e9dc)"),
             dark=dict(bg="#0f1115", fg="#e4e6ea", line="#2a2e35", btn="#e8eaee", btnfg="#111", dim="#8b909a", pic="linear-gradient(120deg,#1d2733,#33271d)"))
FLOW = dict(k="flow", nodes=[["you", "You type a web address"], ["dns", "DNS finds the number"], ["srv", "Server"], ["db", "Database"], ["page", "Page appears"]],
            edges=[["you", "dns", "name"], ["dns", "srv", "request"], ["srv", "db", "looks up"], ["db", "srv"], ["srv", "page", "HTML"]])
SET = dict(
    ring=[dict(k="ring", on="#sub", text="Press this one")],
    # what guide.py puts on the screen: a step, one near the edge with a long line, one that asks for care, one he cannot find, and the way to scroll
    guide=[dict(k="ring", on="#join", tone="lime"), dict(k="point", on="#join", tone="lime", text="Click Join free"), dict(k="badge", on="#join", tone="lime", n=2)],
    guideedge=[dict(k="ring", on="#sub", tone="lime"), dict(k="point", on="#sub", tone="lime", text="Click Subscribe at the top right, then wait for the small window to open"), dict(k="badge", on="#sub", tone="lime", n=12)],
    guidecare=[dict(k="ring", on="#join", tone="amber"), dict(k="point", on="#join", tone="amber", text="This deletes it for good. Press Join free."), dict(k="badge", on="#join", tone="amber", n=3)],
    guidelost=[dict(k="spot", on="#join"), dict(k="ring", on="#join", tone="lime"), dict(k="point", on="#join", tone="lime", text="Click Join free, in the box called Newsletter"), dict(k="badge", on="#join", tone="lime", n=2)],
    guidescroll=[dict(k="point", on=[500, 880], way="down", text="scroll down")],
    marks=[dict(k="underline", on="#s1"), dict(k="mark", on="#s2"), dict(k="ring", on="#join"), dict(k="badge", on="#h", n=1), dict(k="point", on="#side", text="Start here"), dict(k="cross", on=[380, 520]), dict(k="tick", on="#sub")],
    spot=[dict(k="spot", on="#join", text="One good story a week. This is the only button that matters here.")],
    flow=[FLOW],
    flowdown=[dict(FLOW, way="down", x=600, y=60, w=360, h=860)],
    bars=[dict(k="chart", type="bar", title="Hours of deep work this week", data=[["Mon", 4], ["Tue", 6.5], ["Wed", 3], ["Thu", 7.5], ["Fri", 5], ["Sat", 1.5], ["Sun", 2]])],
    line=[dict(k="chart", type="line", title="Followers", data=[["Jan", 1200], ["Feb", 1900], ["Mar", 2400], ["Apr", 5200], ["May", 9100], ["Jun", 12800]], x=60, y=80, w=420, h=420),
          dict(k="chart", type="pie", title="Where the day goes", data=[["Sleep", 8], ["Building", 9], ["Stream", 4], ["Everything else", 3]], x=530, y=80, w=420, h=420),
          dict(k="chart", type="candle", title="Four hour candles", data=[["9", 10, 14, 9, 13], ["10", 13, 15, 11, 12], ["11", 12, 18, 12, 17], ["12", 17, 19, 13, 14], ["13", 14, 16, 8, 9], ["14", 9, 13, 7, 12.5]], x=60, y=560, w=420, h=400),
          dict(k="math", tex=r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}^{-1} = \frac{1}{ad-bc}\begin{pmatrix} d & -b \\ -c & a \end{pmatrix}", x=530, y=640, w=420, h=200)],
    formula=[dict(k="math", tex=r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}", x=100, y=220, w=800, h=200), dict(k="math", tex=r"\text{Attention}(Q,K,V) = \text{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V", x=100, y=440, w=800, h=200),
             dict(k="math", tex=r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6} \qquad \int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}", x=100, y=660, w=800, h=160)],
    shapes=[dict(k="box", id="a", x=120, y=160, w=170, h=120, text="A plain box"), dict(k="ellipse", id="b", x=400, y=150, w=170, h=150, text="An ellipse", tone="blue"), dict(k="diamond", id="c", x=690, y=130, w=190, h=190, text="Is it on?", tone="amber"),
            dict(k="cylinder", id="d", x=140, y=560, w=140, h=210, text="Store"), dict(k="cloud", id="e", x=380, y=560, w=220, h=200, text="The cloud", tone="violet"), dict(k="note", id="f", x=720, y=560, w=150, h=190, text="Do not forget this"),
            {"k": "arrow", "from": "a", "to": "b", "text": "goes to"}, {"k": "arrow", "from": "b", "to": "c"}, {"k": "arrow", "from": "c", "to": "f", "text": "yes"}, {"k": "arrow", "from": "c", "to": "e", "dash": True, "text": "no"}, {"k": "arrow", "from": "a", "to": "d", "bend": 40}],
    words=[dict(k="text", text="live at nine", size="fill"), dict(k="arrow", **{"from": [550, 850], "to": [970, 640]}), dict(k="arrow", weight="bold", **{"from": [450, 850], "to": [60, 640]})],
    huge=[dict(k="text", text="we are back in five minutes, get some water", size="fill")],
    notes=[dict(k="chart", type="candle", x=100, y=60, w=300, h=700, id="c", data=[["", 100, 114, 96, 110]]), dict(k="text", x=180, y=800, text="One day", size="l", id="t"), dict(k="text", by=[250, 770], side="right", text="Low 96"), dict(k="text", by="c", side="right", text="Close 110"), dict(k="box", id="b", x=600, y=200, w=200, h=120, text="Box"), dict(k="text", by="b", side="below", text="under it"), dict(k="text", by=[700, 400], text="and this")],
    doodle=[dict(k="path", d="M50 88 C10 60 0 38 12 20 C24 4 44 10 50 28 C56 10 76 4 88 20 C100 38 90 60 50 88 Z", x=380, y=250, w=240, h=420, tone="red", fill=True), {"k": "free", "points": [[120, 700], [160, 640], [210, 730], [260, 650], [310, 720]]}],
)


class Glass:
    """overlay.html over a page, in a browser without a window."""

    def __init__(self, look="light", w=1920, h=1080, scale=1.0):
        from playwright.sync_api import sync_playwright
        self.w, self.h, self.scale = w, h, scale
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(channel="chrome", headless=True)
        self.page = self.b.new_page(viewport=dict(width=round(w / scale), height=round(h / scale)), device_scale_factor=scale)
        self.page.on("pageerror", lambda e: print("PAGE ERROR", e))
        self.page.set_content(PAGE % LOOKS[look] + "<iframe id=ov style='position:fixed;inset:0;width:100vw;height:100vh;border:0'></iframe>")
        self.page.evaluate("([h, s]) => { const f = document.querySelector('#ov'); f.srcdoc = h.replace('location.search', JSON.stringify('?screen=0&scale=' + s)); return new Promise(r => f.onload = r) }", [UI.read_text("utf-8"), scale])
        self.rects = lambda q: [tuple(v * scale for v in r) for r in self.page.evaluate("q => [...document.querySelector(q).getClientRects()].map(r => [r.left, r.top, r.right, r.bottom])", q)]
        self.avoid = [r for q in ("h1", "p", ".meta", "aside div", "header") for r in [tuple(v * scale for v in x) for x in self.page.evaluate("q => [...document.querySelectorAll(q)].map(e => { const r = document.createRange(); r.selectNodeContents(e); const b = r.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom] })", q)]]

    def show(self, groups, still=True, step=110):
        for n, g in enumerate(groups):
            g.setdefault("at", 0 if still else step * n)
        self.page.evaluate("m => document.querySelector('#ov').contentWindow.eval('take')(m)", dict(t="draw", op="add", screen=0, seq=1, still=still, groups=groups))

    def shot(self, name):
        SHOTS.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(SHOTS / f"{name}.png"))

    def close(self):
        self.b.close()
        self.p.stop()


def board(shapes, w, h, scale):
    """What draw.py does with shapes that need a plate: one behind them, as big as they are."""
    s = scene.Scene(dict(screen=(0, 0, w, h)), scale, board=True)
    groups = s.place(shapes)
    x0, y0, x1, y1 = scene.box_of_all([p for g in groups for p in g["parts"]])
    pad = 40 * scale
    return [dict(id="plate", under=True, parts=[s.plate(x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)])] + groups


def look(names):
    for size, (w, h, scale) in dict(hd=(1920, 1080, 1.0), uhd=(3840, 2160, 1.5)).items():
        for tone in ("light", "dark"):
            g = Glass(tone, w, h, scale)
            for name, shapes in SET.items():
                if names and name not in names and f"{name}-{tone}-{size}" not in names:
                    continue
                if scene.wants_board(shapes):
                    groups = board(shapes, w, h, scale)
                else:
                    groups = [dict(x, bare=True) for x in scene.Scene(dict(screen=(0, 0, w, h)), scale).place(shapes, g.rects, g.avoid)]
                g.page.evaluate("() => { const w = document.querySelector('#ov').contentWindow; w.eval('groups.clear(); root.replaceChildren()') }")
                g.show(groups)
                g.shot(f"{name}-{tone}-{size}")
            g.close()


class Stand:
    """A small host: serves overlay.html and its socket the way app.py does, and shows it in a browser without a window."""

    def __init__(self, screen, hands=None, voice=True):
        import asyncio
        import threading
        from host import Mind
        self.minds, self.hands, self.pushed, self.logs, self.spoken, self.voice, self.draw = {}, hands, [], [], [], voice, None
        self.all, self.Mind, self.sockets, self.loop = [dict(screen, id=0, main=True)], Mind, set(), asyncio.new_event_loop()
        up = threading.Event()
        threading.Thread(target=lambda: (asyncio.set_event_loop(self.loop), self.loop.run_until_complete(self.serve(up)), self.loop.run_forever()), daemon=True).start()
        up.wait()

    async def serve(self, up):
        from aiohttp import web, WSMsgType

        async def live(r):
            ws = web.WebSocketResponse()
            await ws.prepare(r)
            self.sockets.add(ws)
            async for m in ws:
                if m.type == WSMsgType.TEXT:
                    d = json.loads(m.data)
                    self.logs.append((time.perf_counter(), d))
                    self.draw.clicked(d)
            self.sockets.discard(ws)
            return ws
        app = web.Application()
        app.add_routes([web.get("/overlay", lambda r: web.Response(text=UI.read_text("utf-8"), content_type="text/html")), web.get("/live", live)])
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        up.set()

    def open(self):
        from playwright.sync_api import sync_playwright
        s = self.all[0]
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(channel="chrome", headless=True)
        self.page = self.b.new_page(viewport=dict(width=round(s["w"] / s["scale"]), height=round(s["h"] / s["scale"])), device_scale_factor=s["scale"])
        self.page.on("pageerror", lambda e: print("PAGE ERROR", e))
        self.page.goto(f"http://127.0.0.1:{self.port}/overlay?k=x&screen=0&scale={s['scale']}")
        end = time.time() + 5
        while not any(d["t"] == "draw ready" for _, d in self.logs) and time.time() < end:
            self.page.wait_for_timeout(20)

    def behind(self, png, x=0, y=0, w=None):
        """A picture under the glass, at its place on the monitor."""
        k = self.all[0]["scale"]
        self.page.evaluate("([p, x, y, w]) => { document.body.style.cssText = `background:#2b2d31 url(data:image/png;base64,${p}) no-repeat ${x}px ${y}px / ${w}px auto` }", [png, x / k, y / k, (w or self.all[0]["w"]) / k])

    def shot(self, name):
        SHOTS.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(SHOTS / f"{name}.png"))

    # ---- what draw.py may ask of a host
    def push(self, **m):
        import asyncio
        self.pushed.append((time.perf_counter(), m))

        async def go():
            for ws in list(self.sockets):
                await ws.send_json(m)
        asyncio.run_coroutine_threadsafe(go(), self.loop)

    def say(self, text, exact=False):
        """A voice at a normal pace: its words come in a running text, as the live voice's do."""
        import threading
        self.spoken.append((time.perf_counter(), text))
        if self.voice:
            def talk():
                time.sleep(.4)
                words = text.split()
                for n in range(1, len(words) + 1):
                    self.draw.heard(" ".join(words[:n]))
                    time.sleep(1 / 2.9)
            threading.Thread(target=talk, daemon=True).start()

    def brain(self, kind):
        if kind not in self.minds:
            self.minds[kind] = self.Mind(dict(fast="brain", deep="thinker")[kind])
        return self.minds[kind]

    know = lambda self, text: None
    log = lambda self, kind, **d: print("log", kind, d)
    screens = lambda self: self.all
    shell = lambda self, do, **d: self.pushed.append((time.perf_counter(), dict(d, t="shell", do=do)))
    approve = lambda self, *a: False

    def close(self):
        self.draw.close()
        for m in self.minds.values():
            m.close()
        self.b.close()
        self.p.stop()


def explain(topics, w=1920, h=1080, scale=1.0, tone="light"):
    """Whole lessons by the real model, at the pace of a voice. A picture near the end of each beat, and the times that matter."""
    import base64
    from draw import Draw
    g = Glass(tone, w, h, scale)
    under = base64.b64encode(g.page.screenshot()).decode()
    g.close()
    host = Stand(dict(x=0, y=0, w=w, h=h, scale=scale))
    host.draw = d = Draw(host)
    host.open()
    host.behind(under)
    host.brain("deep").warm()
    raw = OUT / "lessons"
    raw.mkdir(exist_ok=True)
    for topic in topics:
        name = "-".join(topic.split()[:5])
        host.pushed.clear()
        host.spoken.clear()
        t = time.perf_counter()
        d.serve(dict(do="draw", picture=topic[8:]) if topic.startswith("picture ") else dict(do="draw", explain=topic), None)
        up, beats = time.perf_counter() - t, 0
        while not d.lesson.over.is_set():
            host.page.wait_for_timeout(100)
        host.page.wait_for_timeout(900)
        host.shot(f"lesson-{name}-{tone}-{h}")
        (raw / f"{name}.json").write_text(json.dumps(d.lesson.beats, indent=1), "utf-8")
        print(f"{topic!r}: board {1000 * up:.0f} ms, first shape {d.lesson.first} ms, first word {1000 * (host.spoken[0][0] - t) if host.spoken else 0:.0f} ms, {len(d.lesson.beats)} beats, {time.perf_counter() - t:.0f} s")
        for b in d.lesson.beats:
            print("   ", len(b["shapes"]), b["say"])
        d.clear()
        host.page.wait_for_timeout(400)
    host.close()


def touch():
    """The outline around what is about to be pressed: how fast it is there, how it looks, and that it is no drawing."""
    import base64
    from draw import Draw
    glass = Glass("light")
    under = base64.b64encode(glass.page.screenshot()).decode()
    sub, side = glass.rects("#sub")[0], glass.rects("#join")[0]
    glass.close()
    host = Stand(dict(x=0, y=0, w=1920, h=1080, scale=1.0))
    host.draw = d = Draw(host)
    host.open()
    host.behind(under)
    g = host.page
    g.evaluate("""() => { window.log = []; const real = touch; touch = m => { real(m); const t = performance.now(); log.push(["in", t]); requestAnimationFrame(() => requestAnimationFrame(() => log.push(["painted", performance.now() - t])));
        finger.firstChild.addEventListener("animationend", () => log.push(["over", performance.now() - t])); } }""")
    for _ in range(3):
        d.touch(sub)
        g.wait_for_timeout(700)
    print("one at a time", g.evaluate("log"))
    times = []
    for _ in range(300):
        t = time.perf_counter()
        d.touch(sub)
        times.append(1000 * (time.perf_counter() - t))
    print(f"caller waits {sorted(times)[150]:.3f} ms, worst {max(times):.2f} ms")
    g.wait_for_timeout(700)
    print(g.evaluate("log.slice(-2)"), "left", g.evaluate("finger.childElementCount"), "drawings", len(d.made), "busy", d.busy(), "around", repr(d.around()))
    d.touch(sub)
    g.wait_for_timeout(60)
    host.shot("touch-once")
    d.touch(side, hold=True)
    g.wait_for_timeout(60)
    host.logs.clear()
    g.wait_for_timeout(900)
    d.clear()
    g.wait_for_timeout(300)
    print("held through a clear", g.evaluate("finger.childElementCount") == 1, "told empty", any(x["t"] == "draw empty" for _, x in host.logs))
    host.shot("touch-hold")
    import math
    for n in range(75):                         # a pointer for work in the background, 60 a second, as strokes.py sends it
        a = n / 75 * 2 * math.pi
        host.push(t="draw", k="cursor", x=960 + 260 * math.cos(a), y=560 + 160 * math.sin(a), down=True)
        g.wait_for_timeout(16)
        if n == 40:
            host.shot("touch-pointer")
            g.set_viewport_size(dict(width=1900, height=1060))
            g.set_viewport_size(dict(width=1920, height=1080))
    g.wait_for_timeout(90)
    at = g.evaluate("(() => { const m = pointer.getCTM(), f = getComputedStyle(pointer).transform; return [f, pointer.className.baseVal] })()")
    host.push(t="draw", k="cursor", x=1220, y=560, down=False)
    g.wait_for_timeout(60)
    mid = g.evaluate("Number(getComputedStyle(pointer).opacity)")
    g.wait_for_timeout(420)
    print("pointer ended at", at, "opacity 60 ms after the end", round(mid, 2), "gone", g.evaluate("pointer === null"), "hold still there", g.evaluate("finger.childElementCount") == 1, "drawings", len(d.made))
    host.push(t="draw", k="cursor", x=-500, y=300, down=True)
    g.wait_for_timeout(60)
    print("a point on another monitor shows nothing here", g.evaluate("pointer === null"))
    d.untouch()
    g.wait_for_timeout(2800)
    print("gone after untouch", g.evaluate("finger.childElementCount") == 0, "told empty", any(x["t"] == "draw empty" for _, x in host.logs))
    short = 0
    for at in ((0, 0, 20, 20), (1900, 1060, 1920, 1080), (-30, 500, 40, 530), (0, 0, 1920, 1080)):
        d.touch(at, hold=True)
        g.wait_for_timeout(60)
        whole = g.evaluate("[...finger.querySelectorAll('rect')].slice(-2).every(e => { const v = k => +e.getAttribute(k), b = v('stroke-width') / 2; return v('x') >= b && v('y') >= b && v('x') + v('width') + b <= 1920 && v('y') + v('height') + b <= 1080 })"); print("four sides on the screen", at, whole); short += not whole
    d.untouch()
    for bad in (None, (1, 2), (5, 5, 5, 5), ("a", 1, 2, 3)):
        d.touch(bad)
    host.close()
    if short: sys.exit("FAILED: a side of the outline is off the screen")


def room():
    """Drawings keep out of each other's way: a picture beside a lesson that is still told, and the lesson leaves when it is over."""
    import base64
    from draw import Draw
    glass = Glass("light")
    under = base64.b64encode(glass.page.screenshot()).decode()
    glass.close()
    host = Stand(dict(x=0, y=0, w=1920, h=1080, scale=1.0))
    host.draw = d = Draw(host)
    host.open()
    host.behind(under)
    box = lambda: scene.box_of_all([p for m in d.made if m["batch"] == d.art.batch for p in m["parts"]])

    def until(done, much=60):
        end = time.time() + much
        while not done() and time.time() < end:
            host.page.wait_for_timeout(50)
    d.serve(dict(do="draw", explain="how tides work"), None)
    until(lambda: len(d.lesson.beats) > 1)
    d.serve(dict(do="draw", picture="a cat"), None)
    until(lambda: d.art.over.is_set())
    host.page.wait_for_timeout(700)
    host.shot("room-beside")
    board = next(scene.box_of_all(m["parts"]) for m in d.made if m["k"] == "board")
    print("lesson goes on", not d.lesson.over.is_set(), "board", [round(v) for v in board], "cat", [round(v) for v in box()], "covers", round(scene.overlap(box(), board)), repr(d.around()))
    d.lesson.stop()
    d.serve(dict(do="draw", shapes=[dict(k="arrow", weight="bold", **{"from": [450, 550], "to": [960, 50]})]), None)
    host.page.wait_for_timeout(700)
    host.shot("room-after")
    print("lesson has left", not any(m["k"] == "board" for m in d.made), "cat still there", any(m["batch"] == d.art.batch for m in d.made))
    first = box()
    d.serve(dict(do="draw", picture="a dog"), None)
    until(lambda: d.art.over.is_set())
    d.serve(dict(do="draw", shapes=[dict(k="text", text="best friends", size="xl")]), None)
    host.page.wait_for_timeout(900)
    host.shot("room-two")
    print("dog", [round(v) for v in box()], "covers the cat", round(scene.overlap(box(), first)))
    host.close()


def plan():
    """What the real planner makes of ten ways to ask, with every add-on's lines in front of it."""
    import importlib
    import inspect
    import host as hosting
    import pilot
    from brain import DEFAULT, ClaudeBrain
    rules = ""
    for name, c in hosting.ADDONS.items():
        try:
            rules += "\n\n" + inspect.cleandoc(getattr(importlib.import_module(name), c).PROMPT)
        except Exception as e:
            print("without", name, repr(e)[:80])
    b = ClaudeBrain(DEFAULT, pilot.SYSTEM + pilot.DESK + rules)
    view = """Window: "How a telescope the size of a bus unfolded itself in space - The Daily Orbit"
Address: "https://dailyorbit.example/science/telescope"
Visible part, top to bottom:
[11] hyperlink "Science"
[12] hyperlink "Markets"
[14] button "Subscribe"
"How a telescope the size of a bus unfolded itself in space" "By Priya Raman, 9 minute read" "The mirror is six and a half metres across, too wide for any rocket."
[21] hyperlink "Why the night sky is dark"
[22] hyperlink "The clock that loses a second in 30 billion years"
[23] hyperlink "What a black hole sounds like"
[30] button "Join free\""""
    for ask, want in (("draw a big arrow pointing to the top right corner", '"bold"'), ("write live at nine in big letters across the screen", '"fill"'), ("circle the subscribe button", "ring"), ("draw a cat", "picture"), ("draw a house here", "picture"), ('write "live at 9" big on the screen', "text"),
                      ("underline the headline", "underline"), ("explain how a candlestick chart works, draw it", "explain"), ("show me how a jet engine works with a drawing", "explain"), ("cross out the second one in that list of links", "cross"),
                      ("draw a line under the author's name", "underline"), ("explain this page to me with a drawing", "screen"), ("get rid of the drawing", "clear"), ("make a diagram of client, server and database", "flow")):
        got = b.ask(f"Goal: {json.dumps(ask)}\n\n{view}")
        line = got["text"].strip().splitlines()[0]
        print("ok  " if want in line else "FAIL", f"{got['first']} ms", ask, "->", got["text"].strip().replace("\n", " | ")[:330])
    b.close()


def live():
    """The real thing on a real browser window, on the hidden desktop: finds, sticks, hides, clears. The page's own numbers are the truth."""
    import ctypes
    sys.path.insert(0, LAB)
    import lab_chrome as L
    import host as hosting
    import page as pages
    from draw import Draw, frame
    from hands import Hands
    H = Hands("draw-lab")
    file = OUT / "article.html"; OUT.mkdir(parents=True, exist_ok=True)
    file.write_text(PAGE % LOOKS["light"] + "<p id=end style='margin:900px 36px 1400px'>The very last line stands far below the fold.</p>", "utf-8")
    pid, hwnd = L.reuse(H, file.as_uri())
    u = ctypes.windll.user32
    u.SetWindowPos(L.w.HWND(hwnd), None, 40, 20, 1700, 1100, 0x10)
    time.sleep(1)
    import concurrent.futures
    side = concurrent.futures.ThreadPoolExecutor(1)             # playwright already runs a loop on this thread
    real = side.submit(L.Tab, next(t for t in L.pages() if "article" in t["url"])["webSocketDebuggerUrl"]).result()
    tab = type("Tab", (), dict(js=staticmethod(lambda x: side.submit(real.js, x).result())))
    win = pages.Page(H, pid, hwnd).read()
    r = frame(hwnd)
    screen = next(s for s in hosting.screens() if s["x"] <= (r[0] + r[2]) / 2 < s["x"] + s["w"] and s["y"] <= (r[1] + r[3]) / 2 < s["y"] + s["h"])
    print("screen", screen, "window", r)
    host = Stand(screen, H)
    host.draw = d = Draw(host)
    host.open()
    ok, dpr = [], tab.js("devicePixelRatio")

    def check(name, good, note=""):
        ok.append(bool(good))
        print("ok  " if good else "FAIL", name, note)

    origin = {}

    def truth(q):
        """Where the page itself says it is, on the monitor."""
        o = origin.setdefault("at", win.doc.CurrentBoundingRectangle)       # once: while the page scrolls Chrome sometimes gives the whole document instead of what is seen of it
        return [(o.left + a * dpr - screen["x"], o.top + b * dpr - screen["y"], o.left + x * dpr - screen["x"], o.top + y * dpr - screen["y"]) for a, b, x, y in tab.js("[...document.querySelector(%r).getClientRects()].map(r => [r.left, r.top, r.right, r.bottom])" % q)]

    def serve(step):
        t = time.perf_counter()
        d.serve(step, win)
        return 1000 * (time.perf_counter() - t)

    def under():
        x0, y0, x1, y1 = frame(hwnd)
        shot = H.call("get_window_state", pid=pid, window_id=hwnd, include_accessibility_tree=False, max_image_dimension=0)
        host.behind(shot["image"], x0 - screen["x"], y0 - screen["y"], x1 - x0)

    def goes(what, wait=1.5):
        end = time.perf_counter() + wait
        t = time.perf_counter()
        while not what() and time.perf_counter() < end:
            host.page.wait_for_timeout(5)
        return 1000 * (time.perf_counter() - t)
    near = lambda a, b, far=4: all(abs(p - q) <= far for p, q in zip(a, b))
    tab.js("scrollTo(0, 0)")
    serve(dict(do="draw", shapes=[dict(k="ring", on=[500, 500])]))
    d.clear()
    host.page.wait_for_timeout(300)

    sub = next(i for i, x in win.rows.items() if x["label"] == "Subscribe")
    ms = serve(dict(do="draw", shapes=[dict(k="ring", on=sub, text="Press this one")]))
    m = d.made[-1]
    check("ring by number", near([v - o for v, o in zip(m["glue"].first[0], (screen["x"], screen["y"]) * 2)], truth("#sub")[0]), f"{ms:.0f} ms from serve to inked, off by {[round(a - b - o) for a, b, o in zip(m['glue'].first[0], truth('#sub')[0], (screen['x'], screen['y']) * 2)]}")
    ms = serve(dict(do="draw", shapes=[dict(k="underline", on="Each segment can be moved in steps ten thousand times thinner than a human hair.")]))
    m = d.made[-1]
    want = truth("#s1")
    check("underline a sentence, line by line", len(m["glue"].first) == len(want) and all(abs(a[0] - screen["x"] - b[0]) < 5 and abs(a[2] - screen["x"] - b[2]) < 5 for a, b in zip(m["glue"].first, want)), f"{ms:.0f} ms, {[[round(v) for v in r] for r in want]} got {[[round(v) for v in r] for r in m['glue'].first]}")
    serve(dict(do="draw", shapes=[dict(k="mark", on="nothing cools the camera except the shade"), dict(k="point", on="Most read", text="Start here"), dict(k="badge", on="Join free", n=1)]))
    host.page.wait_for_timeout(700)
    under()
    host.shot("live-marks")
    was = d.made[1]["dy"]
    t = time.perf_counter()                     # marking the shade made the page scroll down; now back up, to where both the sentence and the button can be seen
    tab.js("scrollTo(0, 180)")
    ms = goes(lambda: d.made[1]["dy"] != was)
    off = lambda n, q: abs(d.made[n]["glue"].first[0][1] + d.made[n]["dy"] - screen["y"] - truth(q)[0][1])
    goes(lambda: off(1, "#s1") < 3 and d.made[-1]["show"] and off(-1, "#join") < 3)
    check("a mark scrolls with its words", off(1, "#s1") < 3, f"first move after {ms:.0f} ms, {off(1, '#s1'):.1f} px off")
    b, j = scene.box_of_all(d.made[-1]["parts"]), truth("#join")[0]
    check("a mark made while its button was out of sight", d.made[-1]["show"] and abs((b[1] + b[3]) / 2 + d.made[-1]["dy"] - j[1]) < 30 and abs((b[0] + b[2]) / 2 + d.made[-1]["dx"] - j[0]) < 30, f"{[round(v) for v in b]} {d.made[-1]['dx']} {d.made[-1]['dy']} button {[round(v) for v in j]}")
    host.page.wait_for_timeout(150)
    under()
    host.shot("live-scrolled")
    tab.js("scrollTo(0, 1200)")
    goes(lambda: not d.made[1]["show"])
    check("hidden when it is scrolled away", not d.made[1]["show"])
    tab.js("scrollTo(0, 0)")
    goes(lambda: d.made[1]["show"] and d.made[1]["dy"] == 0)
    check("and back again", d.made[1]["show"] and abs(d.made[1]["dy"]) < 2)
    x = d.made[0]["dx"]
    u.SetWindowPos(L.w.HWND(hwnd), None, 90, 50, 0, 0, 0x11)
    goes(lambda: d.made[0]["dx"] != x)
    host.page.wait_for_timeout(200)
    check("moves with the window", d.made[0]["dx"] == 50 and d.made[0]["dy"] == 30, f"{d.made[0]['dx']}, {d.made[0]['dy']}")
    win.read()
    n = len(d.made)
    q = d.quick("circle join free", win)
    check("quick: circle join free", q and q["shapes"][0]["k"] == "ring", q)
    check("quick leaves what it does not know", d.quick("circle the thing next to the picture", win) is None and d.quick("open the drawing app", win) is None and d.quick("undo", win) == dict(do="draw", undo=True))
    t = time.perf_counter()
    for _ in range(200):
        d.quick("circle the subscribe button please", win)
    print(f"     quick takes {(time.perf_counter() - t) * 5:.2f} ms")
    serve(q)
    check("undo takes only the last", (serve(d.quick("undo that", win)), len(d.made))[1] == n)
    serve(dict(do="draw", tone="amber"))
    check("recoloured", all(p["c"] == "amber" for m in d.made[-3:] for p in m["parts"] if p["k"] in ("ink", "fill")), [(m["k"], m["batch"], {p.get("c") for p in m["parts"]}) for m in d.made])
    try:
        serve(dict(do="draw", shapes=[dict(k="ring", on="a button that is not there")]))
        check("says so when it is not there", False)
    except Exception as e:
        check("says so when it is not there", "cannot find" in str(e), e)
    t = time.perf_counter()
    tab.js("location.href = 'about:blank'")
    goes(lambda: not d.made, 3)
    check("another page: its marks go", not d.made, f"{1000 * (time.perf_counter() - t):.0f} ms")
    goes(lambda: any(x["t"] == "draw empty" for _, x in host.logs[-3:]))
    check("tells when it is empty", any(x["t"] == "draw empty" for _, x in host.logs[-3:]))
    goes(lambda: d.follower is None and host.page.evaluate("ticking") == 0)
    check("nothing keeps running", d.follower is None and host.page.evaluate("ticking") == 0, (d.follower, host.page.evaluate("ticking")))
    if "lesson" in sys.argv:
        tab.js("location.href = %r" % file.as_uri())
        time.sleep(1.5)
        win = pages.Page(H, pid, hwnd).read()
        host.brain("deep").warm()
        t = time.perf_counter()
        d.serve(dict(do="draw", explain="what this article says about how the telescope stays cold and how the mirror works", about="screen"), win)
        while not d.lesson.over.is_set():
            host.page.wait_for_timeout(100)
        host.page.wait_for_timeout(800)
        under()
        host.shot("live-lesson")
        print("lesson about the window: first shape", d.lesson.first, "ms;", json.dumps(d.lesson.beats)[:3000])
        d.clear()
        d.serve(dict(do="draw", explain="how tides work"), win)
        goes(lambda: d.lesson.first, 15)
        t = time.perf_counter()
        d.stop()
        goes(lambda: not host.page.evaluate("root.childElementCount"), 2)
        check("stopped in the middle of a lesson", not d.made and not d.busy(), f"screen empty after {1000 * (time.perf_counter() - t):.0f} ms")
        time.sleep(1)
        check("and nothing more comes", not d.made and not host.page.evaluate("root.childElementCount"))
        d.serve(dict(do="draw", explain="how tides work"), win)
        goes(lambda: d.lesson.first, 20)
        check("the next one starts", d.lesson.first, f"{d.lesson.first} ms")
        d.clear()
    host.close()
    H.close()
    L.stop()
    print(f"{sum(ok)} of {len(ok)}")
    sys.exit(ok.count(False))


if __name__ == "__main__":
    what, t = sys.argv[1] if len(sys.argv) > 1 else "live", time.time()
    if what == "look":
        look(sys.argv[2:])
    elif what == "explain":
        explain(sys.argv[2:])
    elif what == "live":
        live()
    elif what == "plan":
        plan()
    elif what == "touch":
        touch()
    elif what == "room":
        room()
    print(f"{time.time() - t:.1f} s, pictures in {SHOTS}")
