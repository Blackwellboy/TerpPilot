"""Tries apps and windows for real, on a virtual screen of its own: python lab/desktop_live.py [x11|plain|sway|labwc|kwin] [picture.png]

The desktops come from lab/desks. Nothing of the user's own is touched.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent.parent))
bad = 0


def tried(what: str, do, slow: float = 0):
    global bad
    t = time.perf_counter()
    try:
        got, ok = do(), True
    except Exception as e:
        got, ok = f"{type(e).__name__}: {e}", False
    ms = (time.perf_counter() - t) * 1000
    ok = ok and got is not False
    bad += not ok
    shown = got if isinstance(got, (str, int, list, tuple)) or got is None else f"{type(got).__name__} {getattr(got, 'app', '')!r} {getattr(got, 'title', '')!r} rows {len(getattr(got, 'rows', []))}"
    print(f"{'ok  ' if ok else 'BAD '} {ms:7.0f} ms  {what}: {str(shown)[:200]}", flush=True)
    return got if ok else None


def fails(do, words: str):
    """It has to say no, with these words."""
    from terp.core import Trouble
    try:
        do()
    except Trouble as e:
        return str(e) if words in str(e) else False
    return False


def web(desk) -> None:
    """A real browser with a page of our own, if one is installed."""
    import http.server
    import threading
    program = next((p for p in ("google-chrome-stable", "google-chrome", "chromium", "firefox") if shutil.which(p)), None)
    if not program:
        return print("skip the web: no browser here")
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            words = f"<title>Page {self.path}</title><h1>Hello from {self.path}</h1><p>Some words</p><a href=/x>A link</a><button>Press me</button>".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(words)
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
    at.mkdir(parents=True, exist_ok=True)
    more = "" if program == "firefox" else f" --no-sandbox --no-first-run --no-default-browser-check --no-proxy-server --password-store=basic --disable-gpu --disable-background-networking --user-data-dir={at.parent}/web"
    (at / "google-chrome.desktop").write_text(f"[Desktop Entry]\nType=Application\nName=Google Chrome\nExec={program}{more} %U\nCategories=Network;WebBrowser;\nMimeType=text/html;x-scheme-handler/https;x-scheme-handler/http;\n")
    url = f"http://127.0.0.1:{server.server_port}/"
    def shows(s, words):
        end = time.monotonic() + 5
        while not any(words in r.label + r.value for r in s.rows) and time.monotonic() < end:
            time.sleep(.2)
            s.read()
        return any(words in r.label + r.value for r in s.rows) and s
    s = tried("a page, in a browser that has to be started", lambda: desk.go(url + "one"))
    tried("its words can be read", lambda: shows(s, "Hello from /one"))
    tried("a second page in the same browser", lambda: shows(desk.go(url + "two", s), "Hello from /two"))
    tried("and still one window of it", lambda: len([w for w in desk.windows() if "Chrome" in w.app]) == 1)
    tried("the browser", lambda: desk.open("the browser").is_browser)
    tried("quit chrome", lambda: desk.quit("chrome") or not desk.is_running("chrome"))


def inside(kind: str, png: str) -> int:
    """Runs in the session that `outside` made."""
    from terp.desktops import BlindScreen, LinuxDesktop, pick, session
    if kind == "sway" and not os.environ.get("DISPLAY"):                # Xwayland's name is only told to what the window manager starts itself
        at = Path(os.environ["XDG_RUNTIME_DIR"]) / "x"
        subprocess.run(["swaymsg", "exec", f"echo $DISPLAY > {at}"], stdout=subprocess.DEVNULL, timeout=5)
        time.sleep(.5)
        os.environ["DISPLAY"] = at.read_text().strip()
    if kind == "plain":
        import terp.hands
        desk = LinuxDesktop(None, hands=terp.hands.pick("plain"))
    else:
        desk = pick()
    print("session:", {k: v for k, v in session().items()}, " desktop:", desk.name, " hands:", getattr(desk.hands, "name", None), flush=True)
    if kind != "plain" and desk.name == "plain":
        print("BAD  no compositor class fits")
        return 1
    def read(s):
        s.read()
        return s
    try:
        tried("windows of an empty desktop", desk.windows)
        tried("nothing in front", lambda: desk.current() is None)
        calc = tried("open the calculator", lambda: desk.open("the calculator"))
        tried("read it", lambda: read(calc))
        tried("it is in front", lambda: desk.current().app == calc.app)
        tried("and running", lambda: desk.is_running("calculator") and not desk.is_running("kate"))
        gedit = tried("open g edit", lambda: desk.open("g edit"))
        tried("read it", lambda: read(gedit))
        tried("open the calculator again: no second one", lambda: desk.open("calculator").key == calc.key and len(desk.windows()) == 2)
        tried("the same screen for the same window", lambda: desk.current() is desk.current())
        kate = tried("open Cate", lambda: desk.open("Cate"))
        if kate:
            tried("read it", lambda: read(kate))
        xterm = tried("open x term, which tells nothing", lambda: desk.open("x term"))
        tried("so it is blind", lambda: isinstance(xterm, BlindScreen))
        if xterm and desk.hands:
            mark = Path(tempfile.mkdtemp()) / "typed"
            tried("typing there", lambda: (xterm.type(f"echo it works > {mark}"), xterm.key_press("enter"), time.sleep(.5), mark.read_text().strip())[-1] == "it works")
        tried("four windows", lambda: [(w.number, w.app, w.title, w.current) for w in desk.windows()])
        back = tried("view the calculator by its number", lambda: desk.view(next(w.number for w in desk.windows() if w.app == "Calculator")))
        tried("now it is in front", lambda: desk.current().key == back.key)
        tried("a picture of it", lambda: (lambda p: (len(p[0]), tuple(p[1])))(desk.picture(back)))
        tried("a picture of everything", lambda: (Path(png).write_bytes(desk.picture()[0]), png)[-1])
        tried("a folder", lambda: desk.open("downloads"))
        tried("no such app", lambda: fails(lambda: desk.open("flying carpet"), "no installed app is called"))
        tried("no command", lambda: fails(lambda: desk.open("xterm -e /bin/sh"), ""))
        tried("no file as an address", lambda: fails(lambda: desk.go("file:///etc/passwd"), "not a web address"))
        if kind != "plain":
            web(desk)
            desk.open("kate")
        for _ in range(3):
            t = time.perf_counter()
            desk.current()
            print(f"          current() {(time.perf_counter() - t) * 1000:.1f} ms")
        t = time.perf_counter()
        desk.has("the calculator")
        print(f"          has() {(time.perf_counter() - t) * 1000:.1f} ms")
        for n in ("calculator", "gedit", "xterm"):
            tried(f"quit {n}", lambda: desk.quit(n) or not desk.is_running(n))
        tried("quit what is not open", lambda: fails(lambda: desk.quit("calculator"), "is not open"))
        tried("the rest", lambda: [(w.app, w.title) for w in desk.windows()])
        time.sleep(.5)
        zombies = [p for p in subprocess.run(["ps", "--ppid", str(os.getpid()), "-o", "stat=,comm="], capture_output=True, text=True, timeout=5).stdout.splitlines() if p.startswith("Z")]
        tried("no zombies", lambda: "none" if not zombies else [print("     ", zombies), False][1])
    except KeyboardInterrupt:
        pass
    print("all good" if not bad else f"{bad} went wrong", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--inside"]:
        (Path.home() / "Downloads").mkdir(exist_ok=True)
        sys.exit(inside(a[1], a[2]))
    kind = a[0] if a else "x11"
    png = str(Path(a[1] if len(a) > 1 else tempfile.gettempdir() + f"/terp-desktop-{kind}.png").resolve())
    sys.exit(subprocess.run(["bash", str(HERE.parent / "desks" / f"{'x11' if kind == 'plain' else kind}.sh"), *(["openbox", "--"] if kind in ("x11", "plain") else []), sys.executable, str(HERE), "--inside", kind, png], timeout=200, env={**os.environ, "XWAYLAND": "enable"}).returncode)
