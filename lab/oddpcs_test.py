"""PCs that are not like the one this was made on: another user name, a proxy, moved folders, a taken port, a mouse for the left hand.

    python lab/oddpcs_test.py                      what can be held against stand-ins. Changes nothing on this PC
    python lab/aside.py lab/oddpcs_test.py app     the whole app, copied to such a PC: a folder with umlauts, spaces, brackets and &, a user folder like that, no Edge,
                                                   no graphics card for its window, a proxy that is gone, and its port kept by Windows. A real order in a practice window has to come out right
    python lab/aside.py lab/oddpcs_test.py edge    a window that ends in the middle of a button, as it comes with another size or enlargement. Needs Chrome
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src" if (HERE.parent / "src").is_dir() else HERE.parent
ROOT = Path.cwd() if "inside" in sys.argv else SRC          # the copy on the odd PC, or the project
sys.path[:0] = [str(ROOT), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def free():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


def kept(app):
    """A port that Windows keeps, as it does for Hyper-V. One that is really kept on this PC, or else the same answer from Windows for a free one."""
    for low, high in re.findall(r"^ +([0-9]+) +([0-9]+)", subprocess.run(["netsh", "int", "ipv4", "show", "excludedportrange", "protocol=tcp"], capture_output=True, text=True, errors="replace").stdout, re.M):
        for port in {int(low), int(high)}:
            with socket.socket() as s:
                try: s.bind(("127.0.0.1", port))
                except PermissionError: return port
                except OSError: pass
    port, run = free(), app.Server.run
    def refused(self):
        if self.port == port: raise PermissionError(13, "access denied")
        return run(self)
    app.Server.run = refused; return port


class Service(http.server.BaseHTTPRequestHandler):
    """A model server at home. As a model it does one order in the Order Desk."""
    protocol_version, asked = "HTTP/1.1", []
    def log_message(self, *a): pass
    def answer(self, d):
        d = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    def do_GET(self): Service.asked.append(self.path); self.answer(dict(data=[dict(id="script", meta=dict(n_params=70e9))]))
    def do_POST(self):
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]; text = text if isinstance(text, str) else text[-1]["text"]
        rows = {r["name"]: r["id"] for r in map(json.loads, re.findall(r'^\{"id":.*\}$', text, re.M))}; at = lambda name: next((i for x, i in rows.items() if x.startswith(name)), 0)
        steps = [dict(do="click", id=at("Priya Nair")), dict(do="set", id=at("Quantity"), value="5"), dict(do="click", id=at("Save order")), dict(do="done", expect=[dict(shows="x5")], say="Five.")] if "Goal: " in text else [dict(do="look")]
        part = lambda delta, why=None: b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=0, model="script", choices=[dict(index=0, delta=delta, finish_reason=why)])).encode() + b"\n\n"
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        self.wfile.write(part(dict(role="assistant", content="\n".join(map(json.dumps, steps)) + "\n")) + part({}, "stop") + b"data: [DONE]\n\n")


def service():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service); threading.Thread(target=s.serve_forever, daemon=True).start(); return s, f"http://127.0.0.1:{s.server_port}/v1"


# ---- against stand-ins ----------------------------------------------------------------
def rules():
    """Every part of this puts back what it changed, and nothing on the PC itself is touched."""
    import urllib.request as web, winreg
    from types import SimpleNamespace as Fake
    PROXIES = ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NO_PROXY")
    was = {n: os.environ.pop(n, None) for n in PROXIES}
    home = Path(tempfile.mkdtemp(prefix="odd-")); os.environ["TERPPILOT_SETUP"] = str(home / "none.toml")
    import parts, accounts, brain, choices, small, system, strokes, terppilot
    try:
        # Windows' own proxy setting, as company PCs and VPN programs fill it in. Read by the real reader, from a registry that is made up
        says, real = {}, (winreg.OpenKey, winreg.QueryValueEx)
        def value(key, name):
            if name not in says: raise FileNotFoundError(name)
            return says[name], 1
        winreg.OpenKey, winreg.QueryValueEx = lambda *a, **k: Fake(Close=lambda: None), value
        door = socket.create_server(("127.0.0.1", 0)); at = f"127.0.0.1:{door.getsockname()[1]}"
        check("no proxy: Claude Code is told nothing", parts.way_out() == {}, parts.way_out())
        want = dict(HTTPS_PROXY=f"http://{at}", HTTP_PROXY=f"http://{at}", NO_PROXY="localhost,127.0.0.1,::1")
        says.update(ProxyEnable=1, ProxyServer=at, ProxyOverride="<local>"); check("a proxy in Windows' settings: it is told, and this PC itself stays direct", parts.way_out() == want, parts.way_out())
        says.update(ProxyServer=f"http={at};https={at}"); check("  one for each kind", parts.way_out() == want, parts.way_out())
        began, popen = [], subprocess.Popen
        class Began(Exception): pass
        def begin(line, **more): began.append(more.get("env") or {}); raise Began
        accounts_program, accounts.program, subprocess.Popen = accounts.program, lambda who: sys.executable, begin
        try:
            for start in (lambda: brain.ClaudeBrain("claude-x", "You plan."), lambda: accounts.start("claude")):
                try: start()
                except Began: pass
        finally: accounts.program, subprocess.Popen = accounts_program, popen
        check("  the planner's Claude Code and its sign-in both start with it, and keep the rest", len(began) == 2 and all(e.get("HTTPS_PROXY") == want["HTTPS_PROXY"] and "PATH" in {k.upper() for k in e} for e in began), [e.get("HTTPS_PROXY") for e in began])
        check("  and TerpPilot's own variables stay as they were", not any(n in os.environ for n in PROXIES))
        os.environ["HTTPS_PROXY"] = "http://his.example:1"; check("one that he set himself is left to him", parts.way_out() == {}, parts.way_out()); del os.environ["HTTPS_PROXY"]
        says.update(ProxyOverride="*.anthropic.com;<local>"); check("Anthropic is excepted from it: straight there", parts.way_out() == {}, parts.way_out())
        door.close(); says.update(ProxyOverride="<local>"); check("the VPN was closed and its address is still there: not told", parts.way_out() == {}, parts.way_out())
        says.update(ProxyServer="socks=" + at); check("a kind of proxy that Claude Code does not know: not told", parts.way_out() == {}, parts.way_out())
        # a company's script names the proxy, and nothing else in Windows' settings says that there is one
        door = socket.create_server(("127.0.0.1", 0)); at = f"127.0.0.1:{door.getsockname()[1]}"; want = {**want, "HTTPS_PROXY": f"http://{at}", "HTTP_PROXY": f"http://{at}"}; ran, run = [], parts.by_script
        says.clear(); says.update(AutoConfigURL="http://wpad.example/proxy.pac"); parts.by_script = lambda script, url: ran.append(url[8:-1]) or f"http://{at}"
        check("a script names the proxy: it is told", parts.way_out() == want, parts.way_out()); check("  and there it is looked whether Claude can be reached", parts.door("api.anthropic.com", 443) == ("127.0.0.1", int(at.split(":")[1])), parts.door("api.anthropic.com", 443))
        check("  the script runs once for each name, not at every look", ran == ["api.anthropic.com"], ran); began.clear(); accounts.program, subprocess.Popen = lambda who: sys.executable, begin
        import chatgpt
        try:
            for start in (chatgpt.app_server, lambda: accounts.start("chatgpt")):
                try: start()
                except Began: pass
        finally: accounts.program, subprocess.Popen = accounts_program, popen
        check("  Codex and its sign-in start with it too, asked for ChatGPT's own address", len(began) == 2 and all(e.get("HTTPS_PROXY") == want["HTTPS_PROXY"] for e in began) and ran == ["api.anthropic.com", "chatgpt.com"], ([e.get("HTTPS_PROXY") for e in began], ran))
        used = [brain.ways(f"https://{host}/v1") for host in ("openrouter.ai", "api.anthropic.com")]
        check("  and so does a service with a key", used == [f"http://{at}"] * 2 and ran[2:] == ["openrouter.ai"], (used, ran))
        parts.KEPT.clear(); parts.by_script = lambda *a: ""; check("  it says to go straight there: nothing is told", parts.way_out() == {} and parts.door("api.anthropic.com", 443) == ("api.anthropic.com", 443))
        parts.KEPT.clear(); parts.by_script = lambda *a: time.sleep(5); t = time.time(); check("  a script that does not come holds nothing up", parts.way_out() == {} and time.time() - t < 4, time.time() - t); parts.KEPT.clear(); parts.by_script = run; door.close()
        class Script(http.server.BaseHTTPRequestHandler):
            def do_GET(self): body = b'function FindProxyForURL(url, host) { return host == "api.anthropic.com" ? "PROXY proxy.example:3128; PROXY two.example:8080" : "DIRECT"; }'; self.send_response(200); self.send_header("Content-Type", "application/x-ns-proxy-autoconfig"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def log_message(self, *a): pass
        web_ = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Script); threading.Thread(target=web_.serve_forever, daemon=True).start(); script = f"http://127.0.0.1:{web_.server_port}/proxy.pac"
        got = [parts.by_script(script, f"https://{host}/") for host in ("api.anthropic.com", "elsewhere.example")]; web_.shutdown(); check("Windows itself runs such a script", got == ["http://proxy.example:3128", ""], got)
        winreg.OpenKey, winreg.QueryValueEx = real

        # a model at home, on a PC whose way out leads nowhere
        os.environ.update(HTTPS_PROXY="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9"); server, address = service(); small.KNOWN.clear()
        check("a model server on this PC is asked how big its model is, past the proxy", small.size(address, "script") == 70, (small.KNOWN, Service.asked))
        check("  and for its models", choices.models(address) == ["script"], choices.models(address))
        used, opener = [], web.build_opener
        class Stop_(OSError): pass
        def build(*ways): used.append(any(isinstance(x, web.ProxyHandler) and not x.proxies for x in ways)); raise Stop_
        web.build_opener = build
        for do in (lambda: small.get("http://192.168.7.7:8080/v1/models"), lambda: choices.get("http://192.168.7.7:8080/v1/models"), lambda: choices.get("https://openrouter.ai/api/v1/models", key="PATH")):
            try: do()
            except Stop_: pass
        web.build_opener = opener; check("  one on another PC at home too, and a service on the internet through it", used == [True, True, False], used); server.shutdown()

        # pictures that OneDrive moved
        cloud, plain = home / "OneDrive - Müller & Söhne/Bilder", home / "Pictures"; cloud.mkdir(parents=True)
        path_home = Path.home; says.clear(); says["My Pictures"] = str(cloud)
        class Key:
            def __enter__(self): return self
            def __exit__(self, *a): pass
        winreg.OpenKey, winreg.QueryValueEx = lambda *a, **k: Key(), value; Path.home = staticmethod(lambda: home)
        try:
            check("OneDrive has moved the pictures: screenshots go there", system.places()["screenshots"][0] == cloud / "TerpPilot", system.places()["screenshots"])
            (plain / "TerpPilot").mkdir(parents=True); check("  and older ones in the first place are still found", system.places()["screenshots"][:2] == [cloud / "TerpPilot", plain / "TerpPilot"], system.places()["screenshots"])
            says.clear(); check("nothing moved: as before, and not named twice", system.places()["screenshots"] == [plain / "TerpPilot", plain / "Screenshots"], system.places()["screenshots"])
        finally: winreg.OpenKey, winreg.QueryValueEx = real; Path.home = path_home

        # Windows in another alphabet: names without one of our letters were all the same name, or none
        import desktop, native, pickers, undo
        S = system.System.__new__(system.System); S.windows = lambda: [(1, 1, "notepad.exe", "Безымянный — Блокнот"), (2, 2, "CalculatorApp.exe", "Калькулятор"), (3, 3, "chrome.exe", "天気 - Google Chrome")]
        got = [(S.match(n) or [None])[0] for n in ("Блокнот", "калькулятор", "天気", "chrome", "Музыка")]; check("another alphabet: a window is found by its name", got == [1, 2, None, 3, None], got)
        used, setting, undo.setting = [], undo.setting, lambda *a, **k: None; S.host = Fake(); S.sound = Fake(all=lambda flow=0: [("a", "Динамики (Realtek Audio)", not used), ("b", "Наушники (Arctis)", bool(used))], use=used.append)
        try: S.do_output(dict(to="Наушники"), None)
        finally: undo.setting = setting
        check("  the sound goes to the headphones he named", used == ["b"], used)
        for n in ("новый отчёт.docx", "отчёт 2023.docx", "отчёт.docx"): (home / n).write_text("x")
        def chosen(*names):
            class P(pickers.Pickers): files = Fake(found=[]); __init__ = lambda s: None; newest = lambda s, *a: [str(home / n) for n in names]
            p = P(); p.host = Fake(said="attach отчёт")
            try: return [Path(x).name for x in p.which(dict(words="отчёт"))]
            except system.Trouble: return "asks"
        check("  of two files that only have his word in their names none is taken: he is asked", chosen("новый отчёт.docx", "отчёт 2023.docx") == "asks", chosen("новый отчёт.docx", "отчёт 2023.docx"))
        check("  the one that is called just that is", chosen("новый отчёт.docx", "отчёт 2023.docx", "отчёт.docx") == ["отчёт.docx"], chosen("новый отчёт.docx", "отчёт 2023.docx", "отчёт.docx"))
        D, titles, native.titles = desktop.Desktop.__new__(desktop.Desktop), native.titles, lambda: []; D.listed, D.apps, D.front, D.front_of = ([], [], 0.0), None, None, lambda x: x["title"]
        D.hands = Fake(call=lambda *a: dict(ok=True, data=dict(apps=[dict(name=n, launch_path=n) for n in ("Калькулятор", "Блокнот", "メモ帳", "Paint")])))
        def begin(name):
            D.windows = lambda age=2: []; D.start = lambda path: setattr(D, "windows", lambda age=2: [dict(window_id=5, app_name="x.exe", title="Без имени — " + path)])
            try: return D.open(name)
            except desktop.Stop as e: return str(e)
        try: got = [begin(n) for n in ("Блокнот", "калькулятор", "メモ帳", "paint", "Музыка")]; check("  an app with such a name is started, and only the one he named", [x.rpartition(" ")[2] for x in got[:4]] == ["Блокнот", "Калькулятор", "メモ帳", "Paint"] and "no installed app" in got[4] and D.has("Блокнот") and not D.has("Музыка"), got)
        finally: native.titles = titles

        # what a command of an agent prints: dir writes the letters of the old console, Python writes UTF-8
        import codecs, workers
        os.name == "nt" or codecs.register(lambda name: codecs.lookup("cp850") if name == "oem" else None)
        old, (out, into), real_k, real_end = "Angebot Müller.docx".encode("oem", "replace"), os.pipe(), workers.k, workers.end
        os.write(into, old + "\r\nGrüße, 東京\r\n".encode()); os.close(into)
        workers.k, workers.end = Fake(WaitForSingleObject=lambda *a: 0, GetExitCodeProcess=lambda *a: 1, CloseHandle=lambda *a: 1), lambda job: None
        try: got = workers.follow(out, Fake(process=1, thread=2), None, 5)
        finally: workers.k, workers.end = real_k, real_end
        check("an agent's dir and its Python: both can be read, umlauts too", got == (0, old.decode("oem") + "\r\nGrüße, 東京\r\n"), got)

        # a box with arrows that writes 1250 as this PC writes it
        import knobs
        names = ("java", "own", "uia", "send", "text_of", "local", "u"); real_knobs = {n: getattr(knobs, n) for n in names}; box = {}
        spinner = Fake(ElementFromHandle=lambda h: Fake(CurrentControlType=knobs.SPINNER)); page_ = Fake(at={}, snapshot=1, hands=Fake(call=lambda *a, **k: dict(ok=True)))
        for n, f in dict(java=lambda h: False, own=lambda w, r, kind: 7 if kind == "edit" else None, uia=lambda: [spinner], send=lambda *a: 0, text_of=lambda h: box["text"], local=lambda what: box["mark"] if what == 0xF else "", u=Fake(GetParent=lambda h: 8)).items(): setattr(knobs, n, f)
        def turned(text, mark, value):
            box.update(text=text, mark=mark); page_.at = dict(window_id=1)
            try: return knobs.put(page_, dict(role="Edit", element_index=1), value)
            except ValueError as e: return str(e)
        try: got = [turned(*x) for x in (("1.250", ".", "1250"), ("1.250,50", ".", "1250,50"), ("1\u202f250", "\u202f", "1250"), ("1,250", ",", "1250"), ("1.5", ".", "1.5"), ("1.300", ".", "1250"))]
        finally: [setattr(knobs, n, f) for n, f in real_knobs.items()]
        check("a number box that shows 1250 as 1.250 has taken it, and one that shows 1.300 has not", got[:5] == [True] * 5 and "1.300" in str(got[5]), got)

        # the mouse
        pressed, mouse = [], strokes.u
        for swapped in 0, 1:
            strokes.u = Fake(GetSystemMetrics=lambda n: swapped if n == 23 else 0, mouse_event=lambda flag, *a: pressed.append(flag))
            for name in "left", "right", "middle": strokes.Layer.button(name, True); strokes.Layer.button(name, False)
        strokes.u = mouse; check("a mouse for the left hand: the main button stays the main button", pressed == [2, 4, 8, 16, 32, 64, 8, 16, 2, 4, 32, 64], pressed)

        # the port
        import app
        class Opened(Exception): pass
        def shell(port, *a, **k): raise Opened(port)
        real_shell, app.shell, usual, spare = app.shell, shell, kept(app), free(); app.SPARE = (spare,); data = home / "data"; t = time.time()
        server = app.Server(port=usual, logs=data / "calls")
        try: app.main(server, data)
        except Opened as e: check("Windows keeps the port: it takes the next one, without a wait", e.args == (spare,) and server.port == spare and time.time() - t < 6, (e.args, spare, time.time() - t))
        os.environ.pop("TERPPILOT_PORT", None); terppilot.DATA = data; check("  and other programs find it there", terppilot.port() == spare, terppilot.port())
        seen, find, real_u = [], app.find_window, app.native.u; app.find_window = lambda pid=None: 77; app.native.u = Fake(SetForegroundWindow=lambda h: seen.append(h.value), GetWindowLongW=lambda *a: 0)
        try: app.main(app.Server(port=free(), logs=data / "calls"), data); check("started again meanwhile: the one that runs is shown, and there is no second", seen == [77], seen)
        except Opened as e: check("started again meanwhile: the one that runs is shown, and there is no second", False, e.args)
        finally: app.find_window, app.native.u = find, real_u
        server.loop.call_soon_threadsafe(server.loop.stop); usual = free(); server = app.Server(port=usual, logs=data / "calls")
        try: app.main(server, data)
        except Opened as e: check("the usual one is free again: that one, and nothing left written down", e.args == (usual,) and not (data / "port").exists() and terppilot.port() == 47615, (e.args, usual, terppilot.port()))
        (data / "port").write_text("not a number"); check("a broken note about it: the usual one", terppilot.port() == 47615); app.shell = real_shell
    finally:
        for n, v in was.items(): os.environ.pop(n, None); v is None or os.environ.update({n: v})
        shutil.rmtree(home, ignore_errors=True)


# ---- the whole app on such a PC ---------------------------------------------------------
def odd():
    """Makes the PC and starts this file on it."""
    import stage
    top = Path(SCRATCH) / f"odd-{os.getpid()}"; home = top / "Jörg Weiß & Łukasz"; root = home / "Meine Programme [neu]" / "Terp Pilot"; local = home / "AppData/Local"
    try:
        shutil.copytree(SRC, root, ignore=shutil.ignore_patterns("lab", "release", "results", "data", "node_modules", ".*", "__pycache__", "*.pyc", "odd-*"))
        shutil.copytree(Path(os.environ["LOCALAPPDATA"]) / "Programs/Cua/cua-driver/bin", local / "Programs/Cua/cua-driver/bin")
        for d in ("Temp", "../Roaming", "../../empty"): (local / d).resolve().mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not re.match("PYTHON|CLAUDE|CODEX|ANTHROPIC|OPENAI|NO_PROXY|TERPPILOT_(?:PORT|DATA)", k.upper())}
        env.update(USERPROFILE=str(home), HOMEDRIVE=home.drive, HOMEPATH=str(home)[2:], USERNAME="Jörg Weiß", LOCALAPPDATA=str(local), APPDATA=str(home / "AppData/Roaming"), TEMP=str(local / "Temp"), TMP=str(local / "Temp"), TERPPILOT_ELECTRON=str(stage.ELECTRON),
                   TERPPILOT_SETUP=str(root / "data/setup.toml"), HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9", ProgramFiles=str(home / "empty"), **{"ProgramFiles(x86)": str(home / "empty")})
        return subprocess.run([sys.executable, "-u", str(HERE / "oddpcs_test.py"), "inside"], env=env, cwd=root, timeout=300).returncode
    finally:
        for _ in range(20):                     # its windows let go of their files a moment after they are gone
            shutil.rmtree(top, ignore_errors=True)
            if not top.exists(): break
            time.sleep(.5)


def inside():
    server, address = service(); DATA = ROOT / "data"; DATA.mkdir()
    (DATA / "setup.toml").write_text(f'[brain]\nuse = "local"\naddress = "{address}"\nmodel = "script"\n[voice]\nuse = "none"\n', "utf-8"); (DATA / "settings.json").write_text('{"agents": true}', "utf-8")
    import app, callers, outside
    from desk import Desk
    outside.key(DATA, True); outside.trust(DATA, callers.of(os.getpid()))         # this test starts terppilot.py, so it is the program that somebody would have to let in
    app.SPARE = (free(),); one = app.Server(port=kept(app), logs=DATA / "calls")

    def ready(s):
        try:
            check("it is the copy that runs, and its driver too", Path(app.__file__).parent == ROOT and "Łukasz" in str(app.Hands.__init__.__defaults__[-1]), app.__file__)
            check("it opened, with every add-on", not s.session.host.failed and len(s.session.host.addons) > 20 and s.windows["capsule"], s.session.host.failed)
            import app_test
            app_test.OUT = ROOT / "data"; im = app_test.picture(s.windows["capsule"], "bar").convert("RGB")
            check("its bar is drawn, without a graphics card", len(im.getcolors(1 << 24)) > 20, im.size)
            desk = Desk("odd"); s.session.host.system.os_open = s.session.desktop.open = None
            try:
                r = s.session.errand("five mats for Priya", 60); orders = desk.state()["orders"]
                check("an order is carried out in the window", r.get("status") == "done" and [o["qty"] for o in orders if o["customer"] == "Priya Nair"] == [5], (r, orders))
                r = subprocess.run([sys.executable, str(ROOT / "terppilot.py"), "look", "--window", "Order Desk"], capture_output=True, encoding="utf-8", timeout=60)
                check("another program reaches it, although it is not at its usual port", s.port == app.SPARE[0] and r.returncode == 0 and "Priya Nair" in r.stdout, (s.port, app.SPARE, r))
            finally: desk.close()
            wrong = [m for _, m in list(s.seen.queue) if m.get("t") in ("broken", "shell trouble", "shell crash")]; check("and nothing was broken on the way", not wrong, wrong)
        except Exception as e:
            import traceback; traceback.print_exc(); check("it went through", False, repr(e))
        s.closed.set()
    app.os._exit = lambda code: sys.exit(bool(bad) or good < 6)
    app.main(one, DATA, ("--test", "--disable-gpu"), ready)


# ---- a page in a window of any height ------------------------------------------------------
def edge():
    import bulk_test, lab_chrome
    T = bulk_test.Lab()
    try:
        for name, css in ("the page can be moved", "position:absolute;left:40px;height:40px;top:%dpx"), ("it stays where it is", "position:fixed;left:40px;height:40px;top:%dpx"):
            T.open("orders"); T.js("(()=>{const b=make('button',{onclick:()=>say('sent')},'Send it all');b.style.cssText='" + css + "'.replace('%d',innerHeight-12);document.body.append(b)})()"); time.sleep(.5)
            T.run("press it", dict(do="click", id=T.id("Send it all"))); time.sleep(.3)
            check(f"12 pixels of a button are in sight, {name}: it is pressed, once", T.log == ["sent"], (T.log, T.r))
        # the hand that drags and double-clicks asks by place, and bringing something in moves the places
        import strokes; T.host.log = lambda *a, **k: None; T.L.guest = None; hand = strokes.Strokes(T.host)
        def put(**tops):
            T.open("orders"); T.js("(()=>{S.log.length=0;for(const [n,top] of Object.entries(" + json.dumps(tops) + ")){const b=make('button',{ondblclick:()=>say('double '+n),onpointerdown:()=>say('down '+n),onpointerup:()=>say('up '+n)},n.replace('_',' '));b.style.cssText=`position:absolute;left:40px;width:220px;height:40px;touch-action:none;top:${innerHeight+top}px`;document.body.append(b)}})()"); time.sleep(.5); T.w.steady(); T.asked.clear()
        def do(**step):
            try: return hand.serve(dict(step, do="drag"), T.w)
            except strokes.Trouble as e: return str(e)
        put(Delete_everything=-12); T.yes = False; r = do(act="double", at=T.id("Delete everything")); time.sleep(.3)
        check("a double click on one that has to be brought in first: he is asked, and no is no", len(T.asked) == 1 and T.log == [], (T.asked, T.log, r))
        put(Delete_everything=-70, Far_below=1500); T.js("(()=>{const b=make('button',{},'We value you');b.style.cssText='position:fixed;left:0;bottom:0;width:100%;height:110px;background:#ddd;z-index:9';document.body.append(b)})()"); time.sleep(.3); T.w.steady()
        T.yes = False; r = do(act="double", at=T.id("Delete everything")); time.sleep(.3)
        check("  also when a bar lies over it", len(T.asked) == 1 and T.log == [], (T.asked, T.log, r))
        put(Card=-300, Pile=-12); r = do(**{"from": T.id("Card"), "to": T.id("Pile")}); time.sleep(.3)
        check("dragged to a place that has to be brought in first: it is picked up where it is by then", T.log == ["down Card", "up Pile"], (T.log, T.asked, r))
        put(Card=-300, Delete_forever=-12); T.yes = False; r = do(**{"from": T.id("Card"), "to": T.id("Delete forever")}); time.sleep(.3)
        check("  and what is dropped on such a button is asked about", len(T.asked) == 1 and T.log == [], (T.asked, T.log, r))
    finally: T.d.watching = False; lab_chrome.stop(); T.h.close()
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)


if __name__ == "__main__":
    if "edge" in sys.argv: edge()
    if "app" in sys.argv: sys.exit(odd())
    if "inside" in sys.argv: inside()
    rules(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
