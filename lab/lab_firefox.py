"""A separate Firefox with its own empty profile, for the tests that were written for lab_chrome.py. They do not have to know:

    TERPPILOT_BROWSER=firefox python lab/aside.py lab/quick.py

The page's true state is asked through Firefox's remote protocol (WebDriver BiDi). What Chrome answers on its debugging port, such as the list of its pages, is answered here."""
import contextlib, http.server, json, os, queue, subprocess, threading, time
from pathlib import Path
from ctypes import wintypes as w
import lab_chrome as lc
import native
CH = next((p for p in (os.path.join(os.environ.get(x) or "C:\\", "Mozilla Firefox", "firefox.exe") for x in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")) if os.path.isfile(p)), "firefox.exe")
PROFILE = str(lc.HOME / "firefox")
BEHIND = os.environ.get("TERPPILOT_BEHIND")
PREFS = {"browser.shell.checkDefaultBrowser": False, "browser.aboutwelcome.enabled": False, "browser.startup.homepage_override.mstone": "ignore", "trailhead.firstrun.didSeeAboutWelcome": True, "termsofuse.bypassNotification": True,
         "browser.preonboarding.enabled": False, "browser.sessionstore.resume_from_crash": False, "datareporting.policy.dataSubmissionEnabled": False, "datareporting.healthreport.uploadEnabled": False, "toolkit.telemetry.reportingpolicy.firstRun": False,
         "app.update.auto": False, "app.normandy.enabled": False, "browser.safebrowsing.malware.enabled": False, "browser.safebrowsing.phishing.enabled": False, "media.volume_scale": "0.0", "remote.prefs.recommended": False, "browser.link.open_newwindow.disabled_in_fullscreen": False,
         "browser.tabs.warnOnClose": False, "toolkit.winRegisterApplicationRestart": False, "browser.translations.automaticallyPopup": False, "signon.rememberSignons": False, "toolkit.startup.max_resumed_crashes": -1, "browser.search.suggest.enabled": False, "browser.urlbar.trending.featureGate": False, "browser.urlbar.quicksuggest.enabled": False, **json.loads(os.environ.get("TERPPILOT_FIREFOX_PREFS") or "{}")}


CLASS = isinstance(subprocess.Popen, type)              # soak_test.py puts a function there, so that nothing of a pretended app starts, and keeps the real one


class Popen(subprocess.Popen if CLASS else __import__("soak_test").real):
    """A test that starts one more window by itself does it with Chrome's words. Firefox does not know them and would open his own profile instead of the empty one."""
    def __init__(self, a, *k, **o):
        if isinstance(a, list) and a[0] == CH and "-profile" not in a:
            how = "-private-window" if "--incognito" in a else "-new-window" if any(x.startswith(("--app=", "--new-window")) for x in a[1:]) else "-new-tab"
            a = [CH, "-profile", PROFILE, how, *(x.removeprefix("--app=") for x in a[1:] if x.startswith("--app=") or not x.startswith("-"))]
        super().__init__(a, *k, **o)


if CLASS:
    subprocess.Popen = Popen


class Line:
    """The one conversation with Firefox that it allows at a time. Any thread may ask."""

    def __init__(self, port):
        import asyncio
        self.loop, self.n, self.wait = asyncio.new_event_loop(), 0, {}
        up = threading.Event(); self.fault = None

        async def go():
            import aiohttp
            async with aiohttp.ClientSession() as s:
                for left in range(300, -1, -1):         # the window is there before the port is
                    try: self.ws = await s.ws_connect(f"ws://127.0.0.1:{port}/session", max_msg_size=0, heartbeat=None); break
                    except (aiohttp.ClientError, OSError) as e:
                        if not left: self.fault = e; return up.set()
                        await asyncio.sleep(.1)
                up.set()
                async for m in self.ws:
                    d = json.loads(m.data)
                    if (q := self.wait.pop(d.get("id"), None)): q.put(d)
        threading.Thread(target=lambda: (asyncio.set_event_loop(self.loop), self.loop.run_until_complete(go())), daemon=True).start()
        up.wait(60)
        if self.fault: raise self.fault
        self.ask("session.new", capabilities=dict(alwaysMatch=dict(unhandledPromptBehavior=dict(default="ignore"))))       # or it answers what a page asks before anybody has seen it

    def ask(self, method, **p):
        import asyncio
        self.n += 1; n, q = self.n, queue.Queue(); self.wait[n] = q
        asyncio.run_coroutine_threadsafe(self.ws.send_json(dict(id=n, method=method, params=p)), self.loop)
        d = q.get(timeout=20)
        if d.get("type") == "error": raise RuntimeError(f"{method}: {d.get('error')} {d.get('message', '')[:300]}")
        return d["result"]


def plain(v):
    """What a script gave, from the way the protocol writes it."""
    kind, x = v.get("type"), v.get("value")
    if kind in ("array", "set", "nodelist", "htmlcollection"): return [plain(i) for i in x or ()]
    if kind in ("object", "map"): return {(k if isinstance(k, str) else plain(k)): plain(i) for k, i in x or ()}
    if kind == "number": return dict(NaN=None, Infinity=None).get(x, 0) if isinstance(x, str) else x
    return x if kind in ("string", "boolean", "bigint", "date") else {} if kind == "node" else None


line = None


def top():
    """Every tab. One that is changing to another process has no number for a moment."""
    for _ in range(20):
        found = line.ask("browsingContext.getTree", maxDepth=0)["contexts"]
        if all(t["context"] for t in found): break
        time.sleep(.05)
    return [t for t in found if t["context"]]


class Tab:
    """Read the truth from a page. Takes what pages() gives as its address, and speaks as much of Chrome's language as the tests use."""
    def __init__(s, at): s.at = at
    def js(s, x, shown=False):
        x = x.replace("location.reload()", "location.reload(true)")         # Firefox keeps what was typed when a page is loaded again, unless it is told not to
        r = line.ask("script.evaluate", expression=x, target=dict(context=s.at), awaitPromise=True, userActivation=shown, serializationOptions=dict(maxObjectDepth=12))
        return None if r["type"] == "exception" else plain(r["result"])
    def call(s, method, **p):
        if method == "Runtime.evaluate": return dict(result=dict(result=dict(value=s.js(p["expression"], bool(p.get("userGesture"))))))
        if method == "Page.navigate": return dict(result=line.ask("browsingContext.navigate", context=s.at, url=p["url"], wait="none"))
        if method == "Page.reload": return dict(result=line.ask("browsingContext.reload", context=s.at, wait="none"))
        if method == "Page.bringToFront": return dict(result=line.ask("browsingContext.activate", context=s.at))
        if method == "Page.captureScreenshot": return dict(result=line.ask("browsingContext.captureScreenshot", context=s.at))
        if method == "Page.addScriptToEvaluateOnNewDocument": return dict(result=dict(identifier=line.ask("script.addPreloadScript", functionDeclaration="()=>{" + p["source"] + "}", contexts=[s.at])["script"]))
        if method == "Page.removeScriptToEvaluateOnNewDocument": return dict(result=line.ask("script.removePreloadScript", script=p["identifier"]))
        if method == "Browser.setDownloadBehavior": return dict(result=line.ask("browser.setDownloadBehavior", downloadBehavior=dict(type="allowed", destinationFolder=p["downloadPath"])))
        if method == "Emulation.setDeviceMetricsOverride": return dict(result=line.ask("browsingContext.setViewport", context=s.at, viewport=dict(width=p["width"], height=p["height"])))
        if method == "Browser.getWindowForTarget": return dict(result=dict(windowId=next(w["clientWindow"] for w in line.ask("browser.getClientWindows")["clientWindows"] if w["clientWindow"] == next(t.get("clientWindow") for t in top() if t["context"] == s.at))))
        if method == "Browser.setWindowBounds": return dict(result=line.ask("browser.setClientWindowState", clientWindow=p["windowId"], state=p["bounds"]["windowState"]))
        raise NotImplementedError(method)
    def url(s): return next((t["url"] for t in top() if t["context"] == s.at), "")
    def close(s): pass


def pages():
    out = []
    for t in top():
        try: name = Tab(t["context"]).js("document.title")
        except RuntimeError: name = ""
        out.append(dict(type="page", id=t["context"], url=t["url"], title=name or "", webSocketDebuggerUrl=t["context"]))
    return out


def fresh(kind, **how):
    """One more tab or window, empty. On a busy PC Firefox can say that it is gone already although it is there, with a new number for its page. So it is looked for, and asked for once more only if there is none."""
    before, why = {t["context"] for t in top()}, ""
    for _ in range(4):
        try: return line.ask("browsingContext.create", type=kind, **how)["context"]
        except RuntimeError as e: why = str(e)
        end = time.time() + 5
        while time.time() < end:
            if new := next((t["context"] for t in top() if t["context"] not in before), None): return new
            time.sleep(.1)
    raise RuntimeError(f"Firefox opened no other {kind}: {why}")


def go(at, url):
    """Its number can change once more while it goes there."""
    known = {t["context"] for t in top()} - {at}
    for left in range(20, -1, -1):
        try: line.ask("browsingContext.navigate", context=at, url=url, wait="none"); return at
        except RuntimeError:
            if not left: raise
            time.sleep(.1); at = next((t["context"] for t in top() if t["context"] not in known), at)


def tab(url, background=True): return go(fresh("tab", background=background), url)


def window(url):
    """One more window of the same browser."""
    return go(fresh("window"), url)


def api(path, method="GET"):
    what, _, rest = path.removeprefix("/json").strip("/").partition("/")
    if what.startswith("new"): at = tab(path.partition("?")[2], False); return next(t for t in pages() if t["id"] == at)
    if what == "close": return line.ask("browsingContext.close", context=rest)
    if what == "activate": return line.ask("browsingContext.activate", context=rest)
    return dict(Browser="Firefox", webSocketDebuggerUrl="") if what == "version" else pages()


class Answers(http.server.BaseHTTPRequestHandler):
    """Chrome's debugging port, for tests that ask it themselves."""
    def do_GET(s):
        try: body, code = json.dumps(api(s.path)).encode(), 200
        except Exception as e: body, code = repr(e).encode(), 500
        s.send_response(code); s.send_header("Content-Length", str(len(body))); s.end_headers(); s.wfile.write(body)
    do_PUT = do_GET
    def log_message(s, *a): pass


def start(hands, *urls):
    lc.aside.unseen()
    global line
    import psutil
    for p in psutil.process_iter(["name", "cmdline"]):          # one from an earlier test, on a desktop that is gone
        if p.info["name"] == "firefox.exe" and (PROFILE in (p.info["cmdline"] or []) or again(p)): shut(p)
    Path(PROFILE).mkdir(parents=True, exist_ok=True)
    Path(PROFILE, "user.js").write_text("\n".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});" for k, v in PREFS.items()), "utf-8")
    ask = lc.port(); before = lc.u.GetForegroundWindow()
    si = subprocess.STARTUPINFO(); si.dwFlags = 1; si.wShowWindow = 4
    subprocess.Popen([CH, "-profile", PROFILE, "-new-instance", f"--remote-debugging-port={ask}", *urls], startupinfo=si, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end, h = time.time() + 30, None
    while time.time() < end and not h:
        found = []
        lc.u.EnumWindows(native.PROC(lambda x, _: found.append(x) or True), 0)
        for x in found:
            z = w.DWORD(); native.u.GetWindowThreadProcessId(x, native.c.byref(z))
            if native.kind(x) == "MozillaWindowClass" and lc.u.IsWindowVisible(w.HWND(x)) and ours(z.value): h, pid = x, z.value; break
        time.sleep(.05)
    if not h: raise RuntimeError("Firefox showed no window")
    k = lc.u.GetDpiForSystem() / 96             # as large as the test Chrome
    lc.u.SetWindowPos(w.HWND(h), w.HWND(1), *(round(v * k) for v in (60, 60, 1400, 1000)), 0x10)
    line = Line(ask)
    if not getattr(start, "web", None) or start.web.server_port != lc.PORT:
        start.web = http.server.ThreadingHTTPServer(("127.0.0.1", lc.PORT), Answers); threading.Thread(target=start.web.serve_forever, daemon=True).start()
    json.dump(dict(pid=pid, hwnd=h), open(lc.HOME / "lab.json", "w"))
    end = time.time() + 10
    while time.time() < end and any(t["url"] in ("about:blank", "about:home", "about:newtab") for t in top() or [dict(url="about:blank")]): time.sleep(.1)
    wake(h)
    if BEHIND: threading.Thread(target=away, args=(pid,), daemon=True).start(); time.sleep(.6)
    print("lab firefox", pid, h, f"keyboard back: {lc.u.GetForegroundWindow() == before}")
    return psutil.Process(pid), h


def away(pid):
    """On a hidden desktop every window that comes up is the active one. With TERPPILOT_BEHIND=1 it is as if he worked in another program all the time: what nobody touches for a moment is put to rest."""
    import gecko
    gecko.IDLE = float(BEHIND) / 2
    def look(x, _):
        z = w.DWORD(); native.u.GetWindowThreadProcessId(x, native.c.byref(z))
        if z.value == pid and native.kind(x) == "MozillaWindowClass" and x not in gecko.woken and not gecko.state(x).capture: gecko.rest(x)
        return True
    while True:
        with contextlib.suppress(OSError), gecko.door: lc.u.EnumWindows(native.PROC(look), 0)
        time.sleep(.15)


def wake(h):
    """TerpPilot looks at a window as soon as it is in front (Desktop.warm). Firefox only follows where the cursor is from the first such look on, so a test has one too."""
    import page
    try: page.Page(None, 0, h, None).read()
    except Exception as e: print("not looked at yet:", repr(e)[:120])


def ours(pid):
    """Firefox starts itself once more, so the window is not that of the process that was started."""
    import psutil
    try: return PROFILE in psutil.Process(pid).cmdline()
    except psutil.Error: return False


def again(p):
    """One that Firefox started again by itself. That one does not say with which profile."""
    import psutil
    try: return PROFILE in p.environ().values()
    except psutil.Error: return False


def shut(p):
    import psutil
    try: all_ = p.children(recursive=True) + [p]
    except psutil.Error: return
    for q in all_:
        try: q.kill()
        except psutil.Error: pass
    psutil.wait_procs(all_, 10)
