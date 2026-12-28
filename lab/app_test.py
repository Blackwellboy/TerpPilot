"""The whole app with its real windows, on the hidden desktop: capsule, drawing windows, panel, typed requests. No microphone, no call.
    TERPPILOT_LAB=app python lab/aside.py lab/app_test.py"""
from here import LAB, ROOT, SCRATCH
import ctypes, json, os, re, sys, time, zlib
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import app
from ctypes import wintypes as w
from PIL import Image
OUT = Path(SCRATCH + "/app-test"); OUT.mkdir(parents=True, exist_ok=True)


def port(usual):
    """Two lanes on one PC must not meet on one port, so each has numbers of its own, from the whole of its name."""
    return 45000 + zlib.crc32(os.environ["TERPPILOT_LAB"].encode()) % 2000 + usual % 100 if os.environ.get("TERPPILOT_LAB") else usual


def picture(hwnd, name):
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap): f.restype = ctypes.c_void_p
    r = w.RECT(); u.GetWindowRect(w.HWND(hwnd), ctypes.byref(r)); W, H = r.right - r.left, r.bottom - r.top
    dc = u.GetDC(None); mem = g.CreateCompatibleDC(ctypes.c_void_p(dc)); bmp = g.CreateCompatibleBitmap(ctypes.c_void_p(dc), W, H)
    g.SelectObject(ctypes.c_void_p(mem), ctypes.c_void_p(bmp)); u.PrintWindow(w.HWND(hwnd), ctypes.c_void_p(mem), 2)
    head = (ctypes.c_char * 40)(); ctypes.memmove(head, __import__("struct").pack("<IiiHHIIiiII", 40, W, -H, 1, 32, 0, 0, 0, 0, 0, 0), 40)
    buf = (ctypes.c_char * (W * H * 4))(); g.GetDIBits(ctypes.c_void_p(mem), ctypes.c_void_p(bmp), 0, H, buf, head, 0)
    im = Image.frombuffer("RGBA", (W, H), buf, "raw", "BGRA", 0, 1); im.save(OUT / f"{name}.png"); return im


def ready(server):
    code, faults = 1, []
    try:
        t = time.time()
        print("add-ons", list(server.session.host.addons), "failed", server.session.host.failed)
        while not getattr(server, "windows", None) and time.time() - t < 10: time.sleep(.05)
        win = server.windows; print("windows", json.dumps(win)[:600])
        time.sleep(1); im = picture(win["capsule"], "capsule"); print("capsule", im.size, "shown", im.getbbox())
        server.push(t="shell", do="open-panel", page="history"); time.sleep(2.5)
        print("roles", sorted(server.others.values())); im = picture(server.windows.get("panel") or 0, "panel") if server.windows.get("panel") else None; print("panel", im and im.size)
        no = lambda name: (_ for _ in ()).throw(RuntimeError(f"tests do not open {name}"))
        server.session.desktop.open = no; server.session.host.system.os_open = no           # his real Chrome and Discord are not on this desktop: opening them would open them on his
        if os.environ.get("PAGE"):              # with a page in front, in the test Chrome
            sys.path[:0] = [str(Path(__file__).parent / "voice")]
            import calls
            browser = calls.Browser(server, calls.WEB.get(os.environ["PAGE"], os.environ["PAGE"])); time.sleep(2)
            print("page", server.session.desktop.current().read().title[:60])
        asks = sys.argv[1:] or ["what is two plus two"]
        for i, ask in enumerate(asks):
            ask, _, rest = ask.partition("|"); t = time.perf_counter()
            r = server.session.errand(ask, 90); took = time.perf_counter() - t
            print(f"ASK {ask!r}: {r.get('status')} {took:.1f}s calls {r.get('calls')} | {str(r.get('say'))[:260]} | {[{k: v for k, v in x.items() if k not in ('shapes',)} for x in r.get('steps') or []] if isinstance(r.get('steps'), list) else r.get('steps')}"[:900])
            for n in [float(x) for x in rest.split(",") if x] or [.6]:
                time.sleep(n); picture(win["capsule"], f"{i}-capsule"); picture(win["overlays"][0]["hwnd"], f"{i}-overlay-{n}"); os.environ.get("PAGE") and picture(browser.d.front, f"{i}-page-{n}")
        while not server.seen.empty():
            at, m = server.seen.get()
            if m.get("t") in ("note", "failed", "broken", "shell trouble", "shell crash", "saying"): print("  ", str(m)[:260])
            if m.get("t") in ("failed", "broken", "shell crash") or re.search("has a fault|could not start|does not answer", str(m.get("text"))): faults.append(m)
        if faults:                              # which mistake it was stands only in the log
            for f in (OUT / "data" / "calls").glob("*.jsonl"): print(*[x[:400] for x in f.read_text("utf-8", "replace").splitlines() if re.search(r"Error\(|Exception\(", x)][-6:], sep="\n")
        code = int(bool(faults)); print("FAIL" if faults else "PASS", "no part has a fault", faults or "")
    except Exception:
        import traceback; traceback.print_exc()
    server.result = code; server.closed.set()


if __name__ == "__main__":
    import accounts, shutil; shutil.rmtree(OUT / "data", ignore_errors=True)
    NOBODY = bool(os.environ.get("NOBODY") or app.missing() or accounts.wanting())
    if NOBODY:                                  # as on a PC of GitHub: it would wait for a sign-in, as it should. A stand-in answers there
        import brain
        class Stand(type("Any", (), {k: lambda self, *a: False for k in ("gone", "drop", "kill", "close")})):
            long, short, slow, name, dropped, asking = 10 ** 9, False, False, "stand-in", False, False
            def warm(self, *a): return self
            def ask(self, text, on_text=None, picture=None):
                out = '{"do":"done","say":"Two plus two is four."}\n'; on_text and on_text(out); return dict(text=out, final=out, first=0, total=1)
        print("no brain is signed in here: a stand-in answers"); app.missing = accounts.wanting = lambda: []; old, brain.make = brain.make, lambda *a, **k: Stand()
        for m in list(sys.modules.values()):
            if getattr(m, "__file__", "") and vars(m).get("make") is old: m.make = brain.make
    server = app.Server(port=port(47640), only=lambda *_: True if False else None, logs=OUT / "data" / "calls") if False else app.Server(port=port(47640), logs=OUT / "data" / "calls")
    app.os._exit = lambda code: sys.exit(getattr(server, "result", 1))
    app.main(server, OUT / "data", ("--test",), ready)
