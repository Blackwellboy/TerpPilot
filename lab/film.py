"""Films the real program at work, in its real windows on a hidden desktop. Nothing is sped up and no result is put there by hand: only the waiting before the first sentence is cut off.

    python lab/aside.py lab/film.py rest claim numbers form both       one clip each, into out/clips; how long everything took by the clock goes into clips.json beside them
    python lab/film.py small rest                                      a finished clip as a moving picture of less than 4 MB, for the front page

How the picture is made: Windows only puts the desktop on the monitor together that somebody sees. A picture of a hidden one stays black. So every window is asked for its own picture, up to 30 times a
second, and these are laid over each other in the order they really stand in, on a wallpaper of our own (Recorder). Shadows and round corners are what Windows would have added, and are drawn again here.
Such a picture does not say where one can look through a window. The bar and the drawing are see-through, so for the film their empty ground is painted in one loud colour (KEY), and that is taken out again.

What is not real: there is no person. His sentences come in the way typed ones do (page.asks), and stand under the picture for as long as saying them would take. Where the clip shows him typing or
pressing, a hand of the test does it with posted keys and presses. The shop and everybody in it are invented (film.html).
"""
from here import LAB, ROOT, SCRATCH
import ctypes as c, functools, http.server, json, os, shutil, struct, subprocess, sys, threading, time
from ctypes import wintypes as w
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
OUT, WIDE, HIGH, RATE = Path(os.environ.get("TERPPILOT_OUT") or SCRATCH) / "clips", 1920, 1080, 30
KEY = "#ff00ff"
u, g, dwm = c.WinDLL("user32"), c.WinDLL("gdi32"), c.WinDLL("dwmapi")


# ---- the camera: a program of its own, so that the app and the film do not wait for each other ------------------------
def hidden():
    """Only on a desktop of its own. On the usual one, the windows of whoever sits there would be in the film."""
    name = c.create_unicode_buffer(80); u.GetThreadDesktop.restype = c.c_void_p
    if not u.GetUserObjectInformationW(c.c_void_p(u.GetThreadDesktop(c.windll.kernel32.GetCurrentThreadId())), 2, name, 160, None) or name.value == "Default": sys.exit("Films only on the hidden desktop: python lab/aside.py lab/film.py ...")


def screen():
    """The middle of the main screen in the shape of the film: x, y, width, height."""
    W, H = u.GetSystemMetrics(0), u.GetSystemMetrics(1); wide = min(W, H * WIDE // HIGH); high = wide * HIGH // WIDE
    return (W - wide) // 2, H - high, wide, high


class Lens(threading.Thread):
    """Takes the picture of one window again and again, already as big as it is in the film. shot: left, top, picture, how often it was another one."""
    def __init__(self, hwnd, clear): super().__init__(daemon=True); self.hwnd, self.clear, self.shot, self.taken, self.kind = hwnd, clear, None, 0, c.create_unicode_buffer(80); u.GetClassNameW(w.HWND(hwnd), self.kind, 80); self.start()
    def run(self):
        import cv2, numpy as np
        for f in (u.GetDC, g.CreateCompatibleDC, g.CreateDIBSection, g.SelectObject): f.restype = c.c_void_p
        size, mem, bmp, bits, h, last, moved = None, None, None, c.c_void_p(), w.HWND(self.hwnd), None, 0; dc = u.GetDC(None); X, Y, W0, _ = screen(); k = WIDE / W0
        while u.IsWindow(h):
            t = time.perf_counter(); r, f = w.RECT(), w.RECT(); u.GetWindowRect(h, c.byref(r)); W, H = r.right - r.left, r.bottom - r.top
            if self.clear or dwm.DwmGetWindowAttribute(h, 9, c.byref(f), 16): f = r           # without the invisible edge that Windows puts round a window for the mouse
            if W < 2 or H < 2 or not u.IsWindowVisible(h): time.sleep(.05); continue
            if size != (W, H):
                if mem: g.DeleteDC(c.c_void_p(mem)); g.DeleteObject(c.c_void_p(bmp))
                head = (c.c_char * 40).from_buffer_copy(struct.pack("<IiiHHIIiiII", 40, W, -H, 1, 32, 0, 0, 0, 0, 0, 0))
                mem = g.CreateCompatibleDC(c.c_void_p(dc)); bmp = g.CreateDIBSection(c.c_void_p(dc), head, 0, c.byref(bits), None, 0); g.SelectObject(c.c_void_p(mem), c.c_void_p(bmp)); size = W, H
            if u.PrintWindow(h, c.c_void_p(mem), 2):
                x0, y0, x1, y1 = (round((v - o) * k) for v, o in ((f.left, X), (f.top, Y), (f.right, X), (f.bottom, Y)))
                im = np.ctypeslib.as_array(c.cast(bits, c.POINTER(c.c_ubyte)), (H, W, 4))[f.top - r.top:f.bottom - r.top, f.left - r.left:f.right - r.left]
                im = cv2.resize(im, (max(1, x1 - x0), max(1, y1 - y0)), interpolation=cv2.INTER_AREA) if k != 1 else im.copy(); self.taken += 1
                if self.clear:                      # how much of KEY there is, is how much one looks through. Exact for black, grey, lime, amber and red, which is all that the bar has
                    if tuple(im[0, 0, :3]) != (255, 0, 255): time.sleep(.02); continue                 # not painted yet
                    glass = cv2.subtract(cv2.min(im[..., 0], im[..., 2]), im[..., 1]); im = cv2.merge([cv2.subtract(im[..., 0], glass), im[..., 1], cv2.subtract(im[..., 2], glass), 255 - glass])
                if last is None or last[:2] != (x0, y0) or last[2].shape != im.shape or cv2.norm(last[2], im, cv2.NORM_INF): last = x0, y0, im, self.taken; self.shot, moved = last, t
            time.sleep(max(.002, 1 / (RATE if t - moved < 1 else RATE / 2) - time.perf_counter() + t))          # where nothing moves, half as many do


def windows(shell):
    """Every window that can be seen, the lowest first, and whether one looks through it."""
    out = []
    def see(h, _):
        gone, pid, r = w.DWORD(), w.DWORD(), w.RECT(); dwm.DwmGetWindowAttribute(w.HWND(h), 14, c.byref(gone), 4); u.GetWindowRect(w.HWND(h), c.byref(r))
        if u.IsWindowVisible(w.HWND(h)) and not u.IsIconic(w.HWND(h)) and not gone.value and r.right - r.left > 4 and r.bottom - r.top > 4:
            u.GetWindowThreadProcessId(w.HWND(h), c.byref(pid)); glass = bool(u.GetWindowLongW(w.HWND(h), -20) & 0x20)            # the mouse goes through it
            if pid.value in shell or not glass: out.append((h, pid.value in shell))         # any other pane of glass belongs to the driver: its pointer, which the app keeps switched off
        return True
    P = c.WINFUNCTYPE(w.BOOL, c.c_void_p, c.c_void_p)(see); u.EnumDesktopWindows(None, P, 0)
    return out[::-1]


def wallpaper(W, H):
    import numpy as np
    y, x = np.mgrid[0:H, 0:W].astype("float32"); a = (x / W * .55 + y / H * .45)[..., None]; grain = np.random.default_rng(1).integers(-1, 2, (H, W, 1))         # without the grain a slow change of colour shows stripes
    return np.clip(np.array([72, 74, 52]) * (1 - a) + np.array([38, 34, 24]) * a + grain, 0, 255).astype("uint8")


def camera(file, shell):
    """Films until its input is closed. Writes how many pictures it took of each window, because a full PC gives fewer than were asked for."""
    hidden(); import cv2, numpy as np
    u.SetProcessDpiAwarenessContext(c.c_void_p(-4)); X, Y, W0, H0 = screen(); W, H, R, M = WIDE, HIGH, 8, 40; ground, lenses, ends, soft = wallpaper(W, H), {}, threading.Event(), {}
    threading.Thread(target=lambda: (sys.stdin.read(), ends.set()), daemon=True).start()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(RATE), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv444p", file], stdin=subprocess.PIPE, creationflags=0x08000000)
    three = lambda a: cv2.merge([a] * 3)

    def round_off(wide, high):
        """Its shadow, and where its round corners let the wallpaper through."""
        s, q = np.zeros((high + 2 * M, wide + 2 * M), "float32"), np.zeros((high, wide), "uint8"); s[M:M + high, M:M + wide] = 1; s = cv2.GaussianBlur(s, (0, 0), 13) * .38
        cv2.rectangle(q, (R, 0), (wide - R - 1, high), 255, -1); cv2.rectangle(q, (0, R), (wide, high - R - 1), 255, -1)
        for x in (R, wide - R - 1):
            for y in (R, high - R - 1): cv2.circle(q, (x, y), R, 255, -1, cv2.LINE_AA)
        return three((255 * (1 - s)).astype("uint8")), three(q) if min(wide, high) > 200 else None          # an opened list is square

    def lay(on, shot, clear):
        x, y, im, _ = shot; high, wide = im.shape[:2]; l, t, r, b = max(0, x), max(0, y), min(W, x + wide), min(H, y + high)
        if r <= l or b <= t: return
        part = im[t - y:b - y, l - x:r - x]
        if clear:                                   # the bar and the drawing lie on glass
            l1, t1, wide, high = cv2.boundingRect(part[..., 3])
            if wide: part = part[t1:t1 + high, l1:l1 + wide]; under = on[t + t1:t + t1 + high, l + l1:l + l1 + wide]; under[:] = cv2.add(part[..., :3], cv2.multiply(under, three(255 - part[..., 3]), scale=1 / 255))
            return
        if (wide, high) not in soft: soft[wide, high] = round_off(wide, high)
        dark, whole = soft[wide, high]; x0, y0 = x - M, y - M + 6; sl, st, sr, sb = max(0, x0), max(0, y0), min(W, x0 + wide + 2 * M), min(H, y0 + high + 2 * M)
        under = on[st:sb, sl:sr]; under[:] = cv2.multiply(under, dark[st - y0:sb - y0, sl - x0:sr - x0], scale=1 / 255); under = on[t:b, l:r]; part = part[..., :3]
        if whole is None: under[:] = part
        else: a = whole[t - y:b - y, l - x:r - x]; under[:] = cv2.add(cv2.multiply(part, a, scale=1 / 255), cv2.multiply(under, 255 - a, scale=1 / 255))

    n, new, begun, order, looked, before, was, raw, came = 0, 0, None, [], 0, {}, None, b"", time.perf_counter()
    while not ends.is_set():
        now = time.perf_counter()
        if now - looked > .1:
            order, looked = windows(shell), now
            for h, clear in order: h in lenses or lenses.__setitem__(h, Lens(h, clear))
        if begun is None:
            if not all(lenses[h].shot for h, _ in order) and now - came < 5: time.sleep(.05); continue
            begun = time.perf_counter(); before = {h: x.taken for h, x in lenses.items()}; print(json.dumps(dict(begun=time.time())), flush=True)
        stand = [(h, clear, lenses[h].shot) for h, clear in order if lenses[h].shot]; now = [(h, s[:2], s[3]) for h, _, s in stand]
        if now != was:
            on = ground.copy(); was = now; new += 1
            for _, clear, shot in stand: lay(on, shot, clear)
            raw = on.tobytes()
        while True:                                 # the clock says how many pictures there have to be; a late one stands twice
            ff.stdin.write(raw); n += 1
            if begun + n / RATE > time.perf_counter(): break
        time.sleep(max(0, begun + n / RATE - time.perf_counter()))
    ff.stdin.close(); ff.wait(); took = time.perf_counter() - begun
    print(json.dumps(dict(seconds=round(took, 2), pictures=n, different=new, each={f"{x.kind.value} {h}": round((x.taken - before.get(h, 0)) / took, 1) for h, x in lenses.items()}, screen=[W0, H0])), flush=True); os._exit(0)


class Recorder:
    def __init__(self, file, shell):
        self.p = subprocess.Popen([sys.executable, __file__, "camera", str(file), ",".join(map(str, shell))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.begun = json.loads(self.p.stdout.readline())["begun"]
    def stop(self): self.p.stdin.close(); return json.loads(self.p.stdout.readline())


# ---- the set ---------------------------------------------------------------------------------------------------
def until(test, wait=20, every=.03):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(every)
    return r


class Set:
    """The running app, its practice windows, and the hand that stands in for him."""
    def __init__(self, server):
        import lab_chrome as lc
        import bar_test, rest_test
        self.server, self.s, self.lc, self.bar, self.rest = server, server.session, lc, bar_test, rest_test; self.d = self.s.desktop; self.d.watching = False; self.wins = {}
        quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
        site = type("Site", (http.server.ThreadingHTTPServer,), dict(handle_error=lambda *a: None))(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent))); threading.Thread(target=site.serve_forever, daemon=True).start(); self.at = f"http://127.0.0.1:{site.server_port}/film.html?what="
        self.raised = []; self.d.front_of = lambda x: (self.raised.append(x["window_id"]), self.up(x["window_id"]), self.d.at(x))[2]; self.s.host.teach.keys = rest_test.Hand; rest_test.Hand(); self.X, self.Y, self.W, self.H = screen(); self.cues, self.marks = [], []
    def window(self, name, box, url=None):
        """A window with one page. box: left, top, right, bottom in parts of the picture."""
        url = url or self.at + name; q = self.d.only
        if not self.wins: self.pid, h = self.lc.reuse(self.d.hands, url); q.add(self.pid); h = h or until(lambda: next((x["window_id"] for x in self.d.windows()), None), 20)
        else:
            subprocess.Popen([self.lc.CH, "--user-data-dir=" + self.lc.PROFILE, "--new-window", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            h = until(lambda: next((x["window_id"] for x in self.d.windows() if x["window_id"] not in self.wins.values()), None), 20)
        if not h: raise RuntimeError(f"the window for {name} did not open")
        l, t, r, b = box; self.wins[name] = h; u.MoveWindow(w.HWND(h), self.X + round(l * self.W), self.Y + round(t * self.H), round((r - l) * self.W), round((b - t) * self.H), True); time.sleep(1); return h
    def up(self, hwnd): self.d.front = hwnd; u.SetWindowPos(w.HWND(hwnd), w.HWND(0), 0, 0, 0, 0, 0x13)
    def js(self, name, code):
        tab = self.lc.Tab(next(p for p in self.lc.pages() if p["url"].endswith("what=" + name))["webSocketDebuggerUrl"])
        try: return tab.js(code)
        finally: tab.close()
    def hand(self, name): return self.rest.Person(self.d.hands, self.d, self.wins[name])
    def mark(self, what): self.marks.append((time.time(), what)); print(f"      {what}", flush=True)
    def say(self, text, answer=None):
        """His sentence: it stands under the picture while it is being said, and comes in when it is over. Gives a function that waits for what came of it."""
        long = max(.9, .34 * len(text.split())); self.cues.append([time.time(), time.time() + long + .7, text]); time.sleep(long); self.mark(f"said: {text}")
        if answer is not None: self.click("yes" if answer else "no"); return
        n = len(self.told); self.server.asks(dict(t="type", text=text))
        return lambda wait=30: (until(lambda: len(self.told) > n, wait), self.told[n] if len(self.told) > n else dict(status="nothing came", text=""))[1]
    def click(self, id):
        """A real press on the button in the bar, through the window's own input."""
        js = lambda x: self.bar.ask(self.server, window="capsule", js=x); x, y = js(f"(()=>{{const n=$('{id}').getBoundingClientRect();return [n.x+n.width/2,n.y+n.height/2]}})()"); self.bar.press(self.server, "capsule", x, y)
    def begin(self, name):
        """All windows stand. From here on it is filmed."""
        push = self.server.push; self.told, self.cards = [], []
        def heard(**m):
            m.get("t") == "result" and (self.told.append(m), self.mark(f"{m['status']}: {m['text']}")); m.get("t") == "hold" and (self.cards.append(m), self.mark("asks: " + str(m.get("what"))[:160])); m.get("t") == "step" and self.mark("step: " + m["text"]); return push(**m)
        self.server.push = self.s.push = heard; self.push = push; self.name = name; self.raw = OUT / f"{name}-raw.mkv"
        import psutil
        for x in ["capsule"] + [f"overlay {o['screen']}" for o in self.server.windows["overlays"]]: self.bar.ask(self.server, window=x, js=f"document.documentElement.style.background='{KEY}';1")
        shell = {p.pid for p in psutil.Process().children(recursive=True) if "electron" in p.name().lower()}; self.film = Recorder(self.raw, shell); time.sleep(1)
    def end(self, ok, more=""):
        time.sleep(1.8); rate = self.film.stop(); self.server.push = self.s.push = self.push; cut = max(0, self.cues[0][0] - self.film.begun - .6); start = self.film.begun + cut; T = lambda t: max(0, t - start)
        stamp = lambda s: f"0:{int(s // 60):02}:{s % 60:05.2f}"
        (OUT / f"{self.name}.ass").write_text("[Script Info]\nPlayResX: 1920\nPlayResY: 1080\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV\n"
            "Style: his,Segoe UI Semibold,33,&H00FFFFFF,&H70000000,&H70000000,0,1,1.2,0.8,2,60,60,14\n[Events]\nFormat: Layer,Start,End,Style,Text\n" + "".join(f"Dialogue: 0,{stamp(T(a))},{stamp(T(b))},his,{t}\n" for a, b, t in self.cues), "utf-8")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{cut:.2f}", "-i", self.raw.name, "-vf", f"ass={self.name}.ass", "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{self.name}.mp4"], cwd=OUT, check=True, creationflags=0x08000000)
        row = dict(ok=bool(ok), checked=more, seconds=round(rate["seconds"] - cut, 1), said=[t for _, _, t in self.cues], clock=[[round(T(t), 2), x] for t, x in self.marks], filmed=rate); file = OUT / "clips.json"; all_ = json.loads(file.read_text("utf-8")) if file.exists() else {}
        all_[self.name] = row; file.write_text(json.dumps(all_, indent=1, ensure_ascii=False), "utf-8"); os.environ.get("KEEP") or self.raw.unlink(); (OUT / f"{self.name}.ass").unlink(); print(("PASS " if ok else "FAIL ") + self.name, more, rate, flush=True); return ok


def small(name, most=4_000_000):
    """The clip as a moving picture that GitHub shows by itself on the front page: as wide and as smooth as fits. In real speed, like the clip."""
    for wide, fps in ((1280, 12), (1080, 12), (1080, 10), (960, 10), (860, 10), (860, 8)):
        out = OUT / f"{name}.gif"; subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{name}.mp4", "-filter_complex", f"fps={fps},scale={wide}:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", out.name], cwd=OUT, check=True, creationflags=0x08000000)
        if out.stat().st_size < most: break
    print(f"{out}: {wide} wide, {fps} pictures a second, {out.stat().st_size / 1e6:.1f} MB")


NOTE = """What these clips are

The real app on a desktop of its own, at real speed. Only the waiting before the first sentence is cut off. No sound.
Windows does not put a desktop together that nobody looks at. So each picture is made of the pictures of all windows, where they stand and in their order, before a plain wallpaper. Their shadows and round corners are drawn again, and the subtitles are added. Nothing else is.
The sentences came in as text, after the time it takes to say them. The words that are typed into a form or a letter by hand come from a test's hand. The shops, people and numbers are invented.
"""


def listing():
    """clips.txt: what is said in each clip, and when what happened, by the clock."""
    rows = json.loads((OUT / "clips.json").read_text("utf-8")); (OUT / "clips.txt").write_text(NOTE + "".join(
        f"\n{name}.mp4, {r['seconds']} s" + "".join(f"\n  {t:5.1f} s  {x}" for t, x in r["clock"]) + "\n" for name, r in rows.items() if r["ok"]), "utf-8")


# ---- the five clips ------------------------------------------------------------------------------------------------
def rest(set_):
    """He puts one order into another company's form, and says that the others are its job."""
    set_.window("orders", (.02, .035, .47, .80)); form = set_.window("parcel", (.49, .035, .98, .86)); set_.up(form); him = set_.hand("parcel"); him.sight.read(); set_.begin("rest")
    set_.say("I'll do the first one, you do the rest.")(); set_.hand("orders").look()
    him.fill(Order="FO-2041", City="Lyon", First_name="Maya", Last_name="Ortiz", Items="3"); him.press("Save shipment"); time.sleep(.4)
    r = set_.say("Okay, now you do the rest."); until(lambda: set_.cards); time.sleep(1.6); set_.say("Yes.", True); r = r(); time.sleep(.5)
    got, want = set_.js("parcel", "took()"), set_.js("orders", "orders"); return set_.end([[x["Order"], x["First name"] + " " + x["Last name"], x["City"], x["Items"]] for x in got] == [x[:4] for x in want], f"{len(got)} of {len(want)} orders are in the form: {r['text']}")


def claim(set_):
    set_.up(set_.window("claim", (.22, .08, .78, .78))); set_.begin("claim"); set_.js("claim", "location.reload()"); r = set_.say("Press Claim the moment it appears.")(); got = set_.js("claim", "took()")
    return set_.end(len(got) == 1 and got[0][1], f"pressed {got[0][0] if got else '?'} ms after it was there, by the page's own clock: {r['text']}")


def numbers(set_):
    """The buttons of this editor show no names. The numbers are read from what the add-on drew, as he would read them."""
    set_.up(set_.window("photo", (.13, .035, .87, .84))); set_.begin("numbers"); set_.say("Show numbers.")(); time.sleep(.7); shown = set_.s.host.addons["digits"].shown
    where = lambda sel: set_.js("photo", f"(()=>{{const r=document.querySelector('{sel}').getBoundingClientRect(),k=devicePixelRatio;return [(screenX+(outerWidth-innerWidth)/2+r.x+r.width/2)*k,(screenY+outerHeight-innerHeight+r.y+r.height/2)*k]}})()")
    def number(sel): x, y = where(sel); return min(shown.marks, key=lambda n: abs((shown.marks[n]["at"][0] + shown.marks[n]["at"][2]) / 2 - x) + abs((shown.marks[n]["at"][1] + shown.marks[n]["at"][3]) / 2 - y))
    ns = [number(q) for q in ("[data-k=grey]", "[data-k=frame]", "main input", "#keep")]
    for text in (f"Click {ns[0]}.", f"Click {ns[1]}.", f"Type Old coast into {ns[2]}.", f"Click {ns[3]}."): set_.say(text)(); time.sleep(.5)
    got = set_.js("photo", "took()"); return set_.end(got == ["grey", "frame", "saved Old coast"], str(got))


def form(set_):
    import pdf_pages, pdfpage
    home = OUT / "forms"; shutil.rmtree(home, ignore_errors=True); home.mkdir(parents=True); p = home / "Rental application.pdf"; p.write_bytes(pdf_pages.rental()); box = (.10, .03, .90, .87); set_.up(set_.window("form", box, "--app=" + p.as_uri()))          # a window without an address bar: a path of this PC is nobody's business
    set_.s.host.system.open = lambda path, app=None: threading.Thread(target=set_.window, args=("filled", box, "--app=" + Path(path).as_uri())).start()           # Windows opens a PDF in the browser as well; here it has to be the test's own
    set_.begin("form"); r = set_.say("Fill this in. I'm Ada Moreau, born March 4th 1990, and I have a cat.")(); until(lambda: "filled" in set_.wins, 8); time.sleep(3); copy = home / "Rental application (filled).pdf"
    was = p.read_bytes(); f, after = pdfpage.Form(was), pdfpage.Form(copy.read_bytes()); got = {b.label: v for n, b in enumerate(f.blanks, 1) if (v := after.reads(n, f))}; return set_.end("ADA MOREAU" in got.values(), json.dumps(got, ensure_ascii=False) + " | " + r["text"])


def both(set_):
    """He goes on writing in front. The two forms behind are filled in and saved meanwhile.
    Fails today, and rightly: the windows of one Chrome share one keyboard, so the first press behind takes it from the letter in front."""
    set_.window("stock", (.50, .03, .98, .46)); set_.window("team", (.50, .48, .98, .91)); set_.up(set_.window("letter", (.02, .03, .48, .72))); him = set_.hand("letter"); him.press("Letter", "Edit"); on, text = threading.Event(), "Dear Nora,\n\nthe garden made it through the frost after all. The first tulips are out, and the blackbird is back on the shed roof as if he had never been away.\n\nCome by on Sunday if you like. There will be soup, and far too much rhubarb cake.\n\nLove, Ada"
    typed = []
    def write():
        for ch in text:
            if on.is_set(): break
            him.sight.key("enter") if ch == "\n" else him.sight.chars(ch); typed.append(ch); time.sleep(.055)
    set_.begin("both"); t = threading.Thread(target=write); t.start(); r = set_.say("Set basil to 40 in the stock, and add a shift for Lena on Friday from 9 to 1.")(); time.sleep(1.2); on.set(); t.join()
    stock, team, letter = set_.js("stock", "took()"), set_.js("team", "took()"), set_.js("letter", "took()"); return set_.end(stock and stock[-1]["Basil"] == "40" and team and team[-1]["Name"] == "Lena" and letter == "".join(typed) and not set_.raised, json.dumps([stock, team, letter == "".join(typed), len(set_.raised), r["text"]], ensure_ascii=False))


SCENES = dict(rest=rest, claim=claim, numbers=numbers, form=form, both=both); ADDONS = dict(rest=["rest", "teach", "bulk", "across", "habits"], claim=["surf", "habits", "react"], numbers=["digits", "draw", "teach"], form=["pdfform", "system", "reader", "draw"], both=["draw", "bulk", "across", "habits"])


def one(name):
    """Every clip has an app of its own, that has just been started."""
    import app, app_test, parts
    home = OUT / f"data-{name}"; shutil.rmtree(home, ignore_errors=True); home.mkdir(parents=True); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"; parts.NOW["addons"].update(use=sorted({"teach", *ADDONS[name]}))
    server = app.Server(port=app_test.port(47660), only={0}, logs=home / "calls"); server.result = 1; app.os._exit = lambda code: sys.exit(server.result)
    def ready(server):
        try: until(lambda: getattr(server, "windows", None), 15); time.sleep(1.5); server.result = int(not SCENES[name](Set(server)))
        except Exception: import traceback; traceback.print_exc()
        finally:
            import lab_chrome; lab_chrome.stop(); shutil.rmtree(lab_chrome.HOME, ignore_errors=True); server.closed.set()
    try: app.main(server, home, ("--test",), ready)
    finally: shutil.rmtree(home, ignore_errors=True)


def scene(name):
    """Films one clip in a process of its own. Nothing of it is left running or lying about, also when it hangs."""
    p = subprocess.Popen([sys.executable, __file__, "one", name])
    try: return p.wait(300)
    except subprocess.TimeoutExpired:
        import psutil
        print(f"FAIL {name}: not over after 300 s", flush=True); me = psutil.Process(p.pid)
        for q in me.children(recursive=True) + [me]:
            try: q.kill()
            except psutil.Error: pass
        return 1
    finally:
        def gone():
            try: os.environ.get("KEEP") or (OUT / f"{name}-raw.mkv").unlink(missing_ok=True); return True
            except OSError: return False         # the camera is still closing it
        until(gone, 10); [shutil.rmtree(OUT / x, ignore_errors=True) for x in (f"data-{name}", "forms")]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["camera"]: camera(sys.argv[2], {int(x) for x in sys.argv[3].split(",") if x})
    elif sys.argv[1:2] == ["one"]: hidden(); one(sys.argv[2])
    elif sys.argv[1:2] == ["small"]: [small(n) for n in sys.argv[2:]]
    else:
        hidden(); OUT.mkdir(parents=True, exist_ok=True); wrong = [n for n in sys.argv[1:] or SCENES if scene(n)]
        (OUT / "clips.json").exists() and listing(); print("FAILED: " + ", ".join(wrong) if wrong else "film: all clips made"); sys.exit(bool(wrong))
