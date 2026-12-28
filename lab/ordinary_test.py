"""The most ordinary requests, typed into the whole app, with a real browser and practice windows and no model: how long until the bar says what is being done,
until it is done, and until it is over. The limits are wide, because the PC may be full; the table is what to look at.

    TERPPILOT_LAB=ordinary python lab/aside.py lab/ordinary_test.py [times] [part of a request ...]
"""
import functools, http.server, json, os, shutil, statistics as st, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent)]
import soak_test as soak
from soak_test import app, check, how, until
import lab_chrome as lc, native, page, pc, reflex
from desk import Desk
HONEST = {"click save": "unproven"}          # that window only says "Save" then, and TerpPilot does not take that for "saved"
TIMES = next((int(x) for x in sys.argv[1:] if x.isdigit()), 1); ONLY = [x for x in sys.argv[1:] if not x.isdigit()]
MENU = "".join(f"<a href='/{x.lower()}'>{x}</a> " for x in ("Home", "Notifications", "Settings", "Bookmarks"))
FEED = "".join(f"<article><h3>Note {n}</h3><p>Some words about the garden, part {n}. The shipping of seeds takes {n} days.</p><button>Like {n}</button></article>" for n in range(60))
NAMES = {"x.localhost": "{} / X", "youtube.localhost": "{} - YouTube", "gmail.localhost": "{} - Gmail", "reddit.localhost": "{} : r/all", "wiki.localhost": "{} - Notes of mine"}

# a site of the other kind: the address changes at once, and what was there before stays for another second
SLOWLY = "<script>document.forms[0].onsubmit=()=>{history.pushState(0,'','/results?q=lofi');setTimeout(()=>{document.title='Results - YouTube';document.querySelector('nav').innerHTML='<a href=/found>Found</a>'},1000);return false}</script>"


class Site(http.server.BaseHTTPRequestHandler):
    """Five sites with the names people say. Nothing of this leaves the PC."""
    gone, asked = False, []
    def do_GET(self):
        Site.asked.append(self.path)
        if Site.gone: return self.connection.close()
        host, at = self.headers["Host"].split(":")[0], self.path.partition("?")[0].strip("/").capitalize() or "Home"
        body = f"<!doctype html><meta charset=utf-8><title>{NAMES.get(host, '{}').format(at)}</title><style>body{{font:18px system-ui}}article{{padding:14px}}</style><nav>{MENU}</nav><form action=/results><input name=q aria-label=Search></form><h1>{at}</h1><button>Quiet</button>{FEED}{SLOWLY if at == 'Slowly' else ''}".encode()
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass


def start():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); server.handle_error = lambda *a: None; threading.Thread(target=server.serve_forever, daemon=True).start()
    url = lambda host, path="": f"http://{host}.localhost:{server.server_port}/{path}"
    reflex.HOMES.update({n: url(h, "home") for n, h in dict(twitter="x", x="x", youtube="youtube", gmail="gmail", reddit="reddit", wikipedia="wiki").items()})
    reflex.ENGINES.update(twitter=url("x", "results?q="), x=url("x", "results?q="), youtube=url("youtube", "results?q="))
    pc.media, pc.sound = lambda act: None, lambda act, to=None: None          # the sound of this PC is his
    return url


class Laps:
    """Where the time goes: each part's own time, without what it asked of the others."""
    def __init__(self):
        import desktop, host, knobs, pilot, surf, undo
        self.ms, self.open = {}, threading.local()
        for owner, names in ((desktop.Desktop, "windows go tab open front_of current elsewhere has opener"), (page.Page, "read steady glance visit arrived settle scroll seek travel close_tab"), (page, "tabs"),
                             (knobs, "scroller scroll"), (reflex, "find"), (app.Session, "carry_out"), (pilot.TerpPilot, "act aim retrace"), (pilot.Window, "read"), (undo, "went finished about before after"), (surf.Surf, "level"), (soak.hands.Hands, "call"), (host.Host, "quick serve")):
            for name in names.split():
                if name in vars(owner): setattr(owner, name, self.timed(f"{owner.__name__.split('.')[-1]}.{name}", getattr(owner, name)))

    def timed(self, name, do):
        @functools.wraps(do)
        def run(*a, **k):
            stack = self.open.__dict__.setdefault("stack", []); stack.append(0); t = time.perf_counter()
            try: return do(*a, **k)
            finally:
                took = time.perf_counter() - t; self.ms[name] = self.ms.get(name, 0) + took - stack.pop()
                if stack: stack[-1] += took
        return run

    def told(self):
        out = sorted(((round(1000 * v), k) for k, v in self.ms.items() if v > .02), reverse=True)[:5]; self.ms.clear(); return " ".join(f"{k} {v}" for v, k in out)


class Table:
    def __init__(self):
        self.url, kept = start(), soak.popen
        soak.subprocess.Popen = lambda cmd, *a, **k: (soak.real if str(cmd[0]) == str(soak.hands.DRIVER) else kept)(cmd, *a, **k)      # the real driver
        self.room = Desk("ordinary", "controls.ps1")
        self.long = soak.real(["pwsh", "-NoProfile", "-STA", "-File", str(Path(__file__).with_name("long_window.ps1")), "-Kind", "list"], creationflags=0x08000000)
        self.marks, self.laps = [], Laps() if os.environ.get("WHERE") else None
        def push(**m): self.marks.append((time.perf_counter(), m))
        how(); soak.parts.NOW = soak.parts.read("none"); now = soak.parts.NOW; now["voice"]["use"] = "none"; now["ears"]["use"] = "off"
        self.pids = {self.room.pid, self.long.pid}
        self.s = app.Session(push, self.pids, soak.OUT / "data/calls"); self.d = self.s.desktop
        print("add-ons", len(self.s.host.addons), self.s.host.failed)
        self.tabs = [self.url("x", "home"), self.url("youtube", "home"), self.url("gmail", "inbox")]
        p, self.web = lc.start(self.s.hands, *self.tabs); self.pids.add(p.pid)
        self.d.opener = lambda address: lc.tab(address, False)          # his own browser is never asked
        self.d.open = self.only(self.d.open)
        until(lambda: len(self.windows()) >= 3); time.sleep(2)

    def only(self, was):
        def open_(name):
            if not (self.d.running(name) or self.d.titled(name)): raise RuntimeError("tests open nothing of his: " + name)
            return was(name)
        return open_

    def windows(self): return {x["pid"]: x["window_id"] for x in self.d.windows()}

    def front(self, what):
        """In front for the app, and on top as well: Chrome sleeps in a window that is all covered."""
        self.d.front = self.web if what == "web" else self.windows()[(self.room.pid if what == "room" else self.long.pid)]
        native.c.windll.user32.SetWindowPos(self.d.front, 0, 0, 0, 0, 0, 0x13)

    def after(self):
        """The id of the tab behind the one that is showing."""
        tabs = self.d.current().read().tabs; return tabs[(next(i for i, t in enumerate(tabs) if t["selected"]) + 1) % len(tabs)]["id"]

    def tab(self, host, path=None):
        """That site in front, on that page, standing still at its top."""
        self.front("web"); p = self.d.current().read()
        for t in p.tabs:
            if NAMES[f"{host}.localhost"].format("") in " " + t["label"]:
                if not t["selected"]: p.click(t)
                break
        until(lambda: f"//{host}." in p.steady().url, 3)
        if path is not None and not p.url.endswith("/" + path): p.visit(self.url(host, path))
        p.settle(1.5)
        try: p.scroll("top")
        except page.Stop: pass                  # it is there already
        return p

    def ask(self, text):
        """(ms to the first word about what is being done, to the act, to the end; what came of it)"""
        calls, self.marks = len(soak.got("claude")), []; self.laps and self.laps.ms.clear(); t = time.perf_counter(); r = self.s.errand(text, 40); end = time.perf_counter() - t
        until(lambda: any(m["t"] == "result" for _, m in self.marks), 3)
        said = [(a - t, m) for a, m in self.marks if m["t"] in ("step", "result", "thinking", "note", "ring")]
        shown = sorted([0] + [a for a, m in said])
        gap = max(b - a for a, b in zip(shown, shown[1:] + [end]))
        return dict(sign=round(1000 * said[0][0]) if said else None, act=r.get("first_action_ms"), end=round(1000 * end), quiet=round(1000 * gap), status=r["status"], say=r.get("say"), calls=len(soak.got("claude")) - calls,
                    where=self.laps.told() if self.laps else "", words=[m.get("text") for _, m in said])

    def close(self):
        self.s.close(); self.room.close(); self.long.kill(); lc.stop(); time.sleep(.5); shutil.rmtree(lc.HOME, ignore_errors=True)


def rows(x):
    """What is asked, how it has to look before, and what has to be true afterwards."""
    at = lambda: x.d.at(next(w for w in x.d.windows() if w["window_id"] == x.web)).steady()
    far = lambda: page.depth(at().doc)
    front = lambda pid: x.d.front == x.windows().get(pid)
    import knobs
    down = lambda what: (x.front(what), knobs.scroller(x.d.current().read()))[1]
    def small(): x.front("room"); native.c.windll.user32.ShowWindow(x.d.front, 9)
    def low(what): p = down(what); p and p.SetScrollPercent(-1, 50); time.sleep(.2)
    return [
        ("scroll down", lambda: x.tab("x", "home"), lambda: far() > 0),
        ("scroll to the bottom", lambda: x.tab("x", "home"), lambda: far() > 99),
        ("scroll back to the top", lambda: x.tab("x", "home").scroll("bottom"), lambda: far() < 1),
        ("go to YouTube", lambda: x.tab("x", "home"), lambda: "//youtube." in at().url),
        ("go to twitter", lambda: x.tab("x", "notifications"), lambda: "//x." in at().url),
        ("go to wikipedia", lambda: (x.tab("x", "home"), x.tab("wiki") if any("Notes" in t["label"] for t in at().tabs) else at().visit(x.url("wiki", "home")))[0], lambda: "//wiki." in at().url),
        ("next tab", lambda: (x.tab("x", "home"), setattr(x, "next", x.after())), lambda: any(t["selected"] and t["id"] == x.next for t in at().tabs)),
        ("go home", lambda: x.tab("youtube", "settings"), lambda: at().url.endswith("/home")),
        ("open settings", lambda: x.tab("youtube", "settings"), lambda: at().url.endswith("/settings")),
        ("go to notifications", lambda: x.tab("youtube", "home"), lambda: at().url.endswith("/notifications")),
        ("click quiet", lambda: x.tab("youtube", "home"), lambda: True),
        ("go back", lambda: (x.tab("youtube", "home"), at().visit(x.url("youtube", "bookmarks"))), lambda: at().url.endswith("/home")),
        ("refresh the page", lambda: x.tab("youtube", "home"), lambda: at().url.endswith("/home")),
        ("search for lofi", lambda: x.tab("youtube", "home"), lambda: "q=lofi" in at().url),
        ("search twitter for lofi", lambda: x.tab("youtube", "home"), lambda: "//x." in at().url and "q=lofi" in at().url),
        ("scroll to note 40", lambda: x.tab("x", "home"), lambda: far() > 30),
        ("zoom in", lambda: x.tab("x", "home"), lambda: True),
        ("zoom out", lambda: x.tab("x", "home"), lambda: True),
        ("open reddit", lambda: x.tab("x", "home"), lambda: "//reddit." in at().url),
        ("close this tab", lambda: x.tab("reddit"), lambda: not any("r/all" in t["label"] for t in at().tabs)),
        ("scroll down ", lambda: low("list"), lambda: down("list").CurrentVerticalScrollPercent > 50),
        ("scroll up", lambda: low("list"), lambda: down("list").CurrentVerticalScrollPercent < 50),
        ("go to the control room", lambda: x.front("list"), lambda: front(x.room.pid)),
        ("click save", lambda: x.front("room"), lambda: "Save" in x.room.state()["did"]),
        ("maximize", small, lambda: native.c.windll.user32.IsZoomed(x.d.front)),
        ("volume to 30", lambda: x.front("room"), lambda: True),
        ("pause the music", lambda: x.front("room"), lambda: True),
        ("set a timer for ten minutes", lambda: x.front("room"), lambda: True)]


def main():
    x = Table(); out = {}
    try:
        todo = [r for r in rows(x) if not ONLY or any(o in r[0] for o in ONLY)]
        for n in range(TIMES):
            for text, before, right in todo:
                try: before()
                except Exception as e: print("     not ready:", text, repr(e)[:200])
                time.sleep(.6); r = x.ask(text)
                try: r["right"] = bool(until(right, 1.5))
                except Exception as e: r["right"] = False; print("     not seen:", text, repr(e)[:200])
                print("    ", text, r["sign"], r["act"], r["end"], r["status"], r["say"], r["where"], flush=True)
                out.setdefault(text.strip() + (" (window)" if text[-1] == " " else ""), []).append(r)
            print("round", n + 1, "of", TIMES, flush=True)
        mid = lambda rs, k: round(st.median(v)) if (v := [r[k] for r in rs if r[k] is not None]) else None
        print(f"\n{'':32}{'word':>7}{'act':>7}{'end':>7}{'quiet':>7}   right")
        for text, rs in out.items():
            print(f"{text:32}{mid(rs, 'sign')!s:>7}{mid(rs, 'act')!s:>7}{mid(rs, 'end')!s:>7}{mid(rs, 'quiet')!s:>7}   {sum(r['right'] and r['status'] == HONEST.get(text, 'done') and not r['calls'] for r in rs)}/{len(rs)}  {rs[-1]['status']} {rs[-1]['calls'] or ''} {rs[-1]['say']!r} {rs[-1]['words']}"[:260], *(f"\n{'':34}{r['where']}" for r in rs[-1:] if r["where"]))
        for text, rs in out.items():
            check(text, all(r["right"] and r["status"] == HONEST.get(text, "done") and not r["calls"] for r in rs) and mid(rs, "sign") <= 2000 * soak.SLOW and mid(rs, "end") <= 5000 * soak.SLOW, [(r["right"], r["status"], r["sign"], r["end"]) for r in rs])
        if os.environ.get("KEEP"): Path(os.environ["KEEP"]).write_text(json.dumps(out), "utf-8")
        if not ONLY:
            check("nothing is at work now", not x.s.host.busy(), [n for n, a in x.s.host.addons.items() if getattr(a, "busy", bool)()])       # one add-on that always says yes: every request waited for its answer, and "say that again" went to the model
            p = x.tab("x", "home"); [native.c.windll.user32.SetWindowPos(native.w.HWND(h), native.w.HWND(1), 0, 0, 0, 0, 0x13) for h, _, name in native.titles() if h != p.at["window_id"]]        # what the wheel turns is what can be seen there, and "maximize" has laid a window over all of it
            r = x.ask("start scrolling"); on = x.s.terppilot.roll.on; x.marks = []; x.s.written("stop"); check("a typed stop ends the scrolling", on and until(lambda: not x.s.terppilot.roll.on, 3) and not any("Nothing" in str(m.get("text")) for _, m in x.marks), (r["say"], [m for _, m in x.marks]))
            x.s.written("stop"); check("and once more: there is nothing to stop", any(m.get("text") == "Nothing is running" for _, m in x.marks), [m for _, m in x.marks])
            x.tab("youtube", "results?q=seeds"); Site.asked.clear(); r = x.ask("search for seeds"); check("the same search again loads its page once", r["status"] == "done" and sum("results" in a for a in Site.asked) == 1, (r["say"], r["end"], Site.asked))
            p = x.tab("youtube", "slowly"); r = x.ask("search for lofi"); check("what was there before is not taken for the results", r["status"] == "done" and r["end"] >= 1000 and p.steady().links()[0].endswith("/found"), (r["say"], r["end"], p.links()[:2]))
            x.tab("wiki"); Site.gone = True; r = x.ask("go to wikipedia"); Site.gone = False; check("a page that does not come any more is not said to be open", r["status"] != "done" and "Opening wikipedia" in r["words"], (r["say"], r["words"], r["end"]))
    finally: x.close()


if __name__ == "__main__":
    main(); sys.stdout.flush(); os._exit(bool(soak.failed))
