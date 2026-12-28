"""Several pages in one browser window: the one he sees is read and pressed, and no other.
    python lab/livetab_test.py                         with stand-ins: tabs behind that all say they are visible, as Brave shows them
    python lab/aside.py lab/livetab_test.py window     a real Chrome: four tabs, a split view, docked developer tools"""
import ctypes, http.server, os, sys, threading, time
from ctypes import wintypes as w
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import native, page
bad = []
def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + (f"   {more}" if not ok else ""), flush=True); ok or bad.append(name)


def standins():
    a = page.client(); doc = lambda name, url, focus=0: Fake(CurrentName=name, GetCurrentPropertyValue=lambda _: url, CurrentHasKeyboardFocus=focus)
    json, mail, mail2, tools = doc("", "https://api.example.com/v1/list.json"), doc("Inbox", "https://mail.example.com/a"), doc("Inbox", "https://mail.example.com/b", 1), doc("DevTools", "devtools://devtools/x")
    new, long = doc("Example Domain", "https://example.com/"), doc("Example Domain and more", "https://example.com/more")
    def shown(title, docs, there=(), kind="Chrome_WidgetWin_1", gone=False):
        """there: the pages that have a visible window of their own; the rest is hidden, as a tab behind should be."""
        many = Fake(Length=0 if gone else len(docs), GetElement=lambda i: docs[i]); root = Fake(CurrentName=title, FindFirst=lambda *_: docs[0] if docs else None, FindAll=lambda *_: many)
        was = page.client, page.panes, native.kind
        page.client = lambda: Fake(document=0, ElementFromHandle=lambda x: Fake(FindFirst=lambda *_: x)); page.panes = lambda _: list(there); native.kind = lambda _: kind
        try: return page.showing(root, 1)
        finally: page.client, page.panes, native.kind = was
    for name, tail in (("Brave", " - Brave"), ("Chrome", " - Google Chrome"), ("Edge with its count", " and 3 more pages - Personal - Microsoft\u200b Edge"), ("a tab that plays", " - Audio playing - Brave")):
        check(f"{name}: a text page behind comes first, his page is taken", shown("Example Domain" + tail, [json, mail, new]) is new)
    check("the browser shows one page window: that one, whatever comes first", shown("Inbox - Brave", [mail, mail2], [mail2]) is mail2)
    check("two tabs with the same name and no page window: the one with the keyboard", shown("Inbox - Brave", [mail, mail2]) is mail2)
    check("the whole name before the beginning of one", shown("Example Domain and more - Brave", [new, long]) is long)
    check("a page without a name: by its address", shown("api.example.com/v1/list.json - Brave", [mail, json]) is json)
    check("docked developer tools are not the page", shown("Example Domain - Google Chrome", [tools, new], [tools, new]) is new)
    check("an app that is no browser: the first one, as before", shown("Some app", [mail, new], [mail, new]) is mail)
    check("one page: that one, also while its title is still the old one", shown("Something else - Brave", [new], [new]) is new); check("none: nothing", shown("Brave", []) is None)
    check("it goes away while it is looked for: nothing, and no crash", shown("Brave", [mail], gone=True) is None)


SITE = """<title>Page {0}</title><h1>This is page {0}</h1><p>{1}</p><button onclick="fetch('/pressed/{0}')">Press me</button><button onclick="fetch('/pressed/{0}')">Only on {0}</button>"""
def window():
    import lab_chrome as lc; from hands import Hands
    u, pressed = ctypes.windll.user32, []
    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.rsplit("/")[-1]
            if "/pressed/" in self.path: pressed.append(name)
            body = b'{"a": 1, "b": [1, 2, 3]}' if name == "json" else SITE.format(name, f"Some words about {name}. " * 20).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json" if name == "json" else "text/html"); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=s.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{s.server_port}/"
    h = Hands("livetab"); h.call("set_agent_cursor_enabled", enabled=False)
    def open_(*flags):
        p, hwnd = lc.start(h, *flags, *(at + x for x in ("json", "two", "three", "four"))); end = time.time() + 20
        while hwnd and len(page.tabs(hwnd)) < 4 and time.time() < end: time.sleep(.3); page.Known.of(hwnd).looked = False
        return p, hwnd
    def select(hwnd, i): page.tabs(hwnd)[i]["el"].GetCurrentPattern(10010).QueryInterface(page.U.IUIAutomationSelectionItemPattern).Select(); time.sleep(1.2)
    def docs(hwnd): return page.client().ElementFromHandle(hwnd).FindAll(4, page.client().document).Length
    def right(what, p, hwnd, name):
        """The address, what is read and what is pressed all belong to this page."""
        x = page.Page(h, p.pid, hwnd).steady(); check(f"{what}: the address of {name}", page.address(hwnd) == at + name, page.address(hwnd)[:80]); check("  and its text", x.url == at + name and ("a" in x.text if name == "json" else f"This is page {name}" in x.text), (x.url[:80], x.text[:200]))
        if name == "json": return
        pressed.clear()
        for label in ("Press me", f"Only on {name}"):
            r = next((r for r in x.rows.values() if r["label"] == label), None); r and x.click(r); time.sleep(.5); x = page.Page(h, p.pid, hwnd).steady()
        check("  and both buttons are pressed there and nowhere else", pressed == [name] * 2, pressed)
    if "old" in sys.argv: page.showing = lambda root, _: root.FindFirst(4, page.client().document)       # the way it was: this must fail
    p, hwnd = open_()
    for i, name in enumerate(("json", "two", "three", "four")): select(hwnd, i); right("four tabs", p, hwnd, name)
    select(hwnd, 1); b = page.tabs(hwnd)[3]["el"].CurrentBoundingRectangle; q = w.POINT((b.left + b.right) // 2, (b.top + b.bottom) // 2); u.ScreenToClient(w.HWND(hwnd), ctypes.byref(q)); spot = q.x & 0xFFFF | q.y << 16
    u.PostMessageW(w.HWND(hwnd), 0x204, 2, spot); u.PostMessageW(w.HWND(hwnd), 0x205, 0, spot); time.sleep(1.5); a, tops = page.client(), []
    def mine(z, _):
        q = w.DWORD(); u.GetWindowThreadProcessId(w.HWND(z), ctypes.byref(q)); q.value == p.pid and z != hwnd and u.IsWindowVisible(w.HWND(z)) and tops.append(z); return True
    u.EnumWindows(native.PROC(mine), 0); hit = None
    for z in tops:
        found = a.ElementFromHandle(z).FindAll(4, a.CreatePropertyCondition(page.KIND, 50011)); hit = hit or next((e for e in (found.GetElement(i) for i in range(found.Length)) if "split view" in (e.CurrentName or "")), None)
    if hit:
        hit.GetCurrentPattern(10000).QueryInterface(page.U.IUIAutomationInvokePattern).Invoke(); time.sleep(2); check("a split view shows two pages at once", docs(hwnd) == 2, docs(hwnd))
        title = native.title(hwnd) if hasattr(native, "title") else a.ElementFromHandle(hwnd).CurrentName; name = "two" if "two" in title else "four"; right("split view", p, hwnd, name)
        for z in page.panes(hwnd):              # he clicks into the other half
            r = w.RECT(); u.GetWindowRect(w.HWND(z), ctypes.byref(r)); page.Page(h, p.pid, hwnd).tap((r.left + r.right) // 2, r.bottom - 40, z); time.sleep(1)
            if name not in a.ElementFromHandle(hwnd).CurrentName: break
        right("split view, the other side", p, hwnd, "four" if name == "two" else "two")
    else: print("LOOK  this Chrome offers no split view in the menu of a tab")
    import psutil; old = psutil.Process(p.pid); old = [old, *old.children(recursive=True)]; p.terminate(); psutil.wait_procs(old, timeout=15)
    fox = os.environ.get("TERPPILOT_BROWSER") == "firefox"; p, hwnd = open_(*[] if fox else ["--auto-open-devtools-for-tabs"]); end = time.time() + 20; name = None
    if fox:                                     # its pages behind are pages as well, so they cannot be counted: it is asked for its tools with the key for them
        select(hwnd, 1); was = docs(hwnd); page.Page(h, p.pid, hwnd).read().chord("ctrl+shift+i")
        while time.time() < end and docs(hwnd) <= was: time.sleep(.3)
        name = "two" if docs(hwnd) > was else "none"; time.sleep(2)
    while time.time() < end and name is None:
        for i, n in enumerate(("json", "two", "three", "four")):
            select(hwnd, i)
            if n != "json" and docs(hwnd) > 1: name = n; break
    check("developer tools are docked beside a page", name not in (None, "none")); name and right("developer tools", p, hwnd, name); p.terminate(); h.close()


window() if "window" in sys.argv else standins()
print(f"{len(bad)} wrong: {bad}" if bad else "livetab: all good"); sys.stdout.flush(); __import__("os")._exit(bool(bad))
