"""Between two answers of the brain: how long it waits before the next question, and that nothing is ever done for a page that is gone.

    python lab/aside.py lab/round_test.py [TIMES]          on practice pages in a browser of its own; every case so many times, 3 if nothing is said
    python lab/aside.py lab/round_test.py hasty            without the look at the page before an answer counts: this has to fail

The goal needs the second page. Next leads there after a while, and a brain that is still shown the first page presses Next again and is one too far.
"""
import functools, http.server, os, re, statistics as st, sys, threading, time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, page
from desktop import Desktop; from hands import Hands; from pilot import TerpPilot

good = []
def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)


class Site(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith("/slow"):           # a server that takes its time
            q = parse_qs(urlsplit(self.path).query); time.sleep(int(q["d"][0]) / 1000)
            self.send_response(302); self.send_header("Location", f"/round.html?kind={q['kind'][0]}&d={q['d'][0]}&at={q['at'][0]}"); self.end_headers()
        else: super().do_GET()
class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a): pass


class Brain:
    """Answers after so many seconds, from what it was told last."""
    long, name, short, slow, dropped = 10 ** 9, "script", False, False, False
    def __init__(self, thinks): self.thinks, self.asked, self.ids, self.page, self.told = thinks, [], {}, 0, []
    def gone(self): return False
    def close(self): pass
    def drop(self): self.dropped = True; return True
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(time.perf_counter()); self.told.append(text); self.dropped = False
        for i, name in re.findall(r'(\d+)\D{1,40}?"(Next|Take the first one)"', text): self.ids[name] = i
        self.page = max([int(n) for n in re.findall(r"Order (\d)\d\d\d", text)] or [self.page])
        end = time.perf_counter() + self.thinks
        while time.perf_counter() < end and not self.dropped: time.sleep(.005)
        if self.dropped: return dict(text="", first=0, total=1)
        out = '{"do":"click","id":%s}\n{"do":"look"}\n' % self.ids["Next"] if self.page < 2 and not (self.gives_up and len(self.asked) > 1) else '{"do":"answer","say":"That button does nothing."}\n' if self.page < 2 else \
            '{"do":"click","id":%s}\n{"do":"done","expect":[{"shows":"Taken"}],"say":"Taken."}\n' % self.ids["Take the first one"]
        on_text(out); return dict(text=out, first=0, total=1)


def main():
    times = next((int(a) for a in sys.argv[1:] if a.isdigit()), 3); hasty = "hasty" in sys.argv
    if hasty: page.Page.outdated = lambda *a: False
    server = Server(("127.0.0.1", 0), functools.partial(Site, directory=str(ROOT / "lab"))); threading.Thread(target=server.serve_forever, daemon=True).start()
    at, h, d = f"http://127.0.0.1:{server.server_port}/round.html", Hands("roundlab"), None
    h.call("set_agent_cursor_enabled", enabled=False)
    try:
        pid, hwnd = lc.reuse(h, at); d = Desktop(h, only={pid}); d.front_of = lambda x: d.at(x); d.front = hwnd
        tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        def run(query, thinks, gives_up=False, brain=Brain):
            tab.call("Page.navigate", url=at + "?" + query); time.sleep(1.6)
            L = TerpPilot(h, brain(thinks), lambda *a: True); L.brain.gives_up = gives_up; pressed = []; act = L.act
            L.act = lambda *a: (act(*a), pressed.append(time.perf_counter()))[0]
            r = L.run("Take the first order on the second page", d.current(), 6, d)
            asked = [t for t in L.brain.asked if pressed and t > pressed[0]]; time.sleep(.2)
            return r, tab.js("log.join()") or "", 1000 * (asked[0] - pressed[0]) if asked else None, L
        for name, kind, ms, thinks in (("changes at once", "silent", 0, 0), ("changes a moment later", "silent", 150, 0), ("changes late, without a sign", "silent", 600, 0), ("the same, and the brain takes its time", "silent", 600, .8),
                                       ("very late, while the brain is thinking", "silent", 900, 1), ("half of it at once, half later", "halves", 600, .8), ("says that it is loading", "loading", 2000, 0),
                                       ("another page", "leaves", 0, 0), ("another page, a moment later", "leaves", 150, 0), ("another page, late", "leaves", 600, 0), ("another page, very late", "leaves", 2000, 0)):
            got = [run(f"kind={kind}&d={ms}", thinks) for _ in range(times)]
            want = "took 2000" if kind == "leaves" else "next,took 2000"
            check(f"{name} ({ms} ms): asked again after {st.median(g[2] for g in got if g[2]):.0f} ms", all(g[1] == want and g[0]["status"] == "done" for g in got), [(g[1], g[0]["status"], g[0]["say"], g[3].clock) for g in got if g[1] != want or g[0]["status"] != "done"][:2])
        got = [run("kind=nothing", 0, True) for _ in range(times)]
        gap = st.median(g[2] for g in got); check(f"a page where nothing happens: asked again after {gap:.0f} ms", gap < 480 and all(g[1] == "next" and len(g[3].brain.asked) == 2 for g in got), [(g[1], g[2], len(g[3].brain.asked)) for g in got])
        for live in ("clock", "60"):
            got = [run(f"kind=silent&d=0&live={live}", .8) for _ in range(times)]
            gap = st.median(g[2] for g in got); check(f"{'a clock that goes on' if live == 'clock' else 'a page that never rests'}: asked again after {gap:.0f} ms, and only once", gap < 1500 and all(g[1] == "next,took 2000" and len(g[3].brain.asked) == 2 for g in got), [(g[1], g[2], len(g[3].brain.asked)) for g in got])
        class Thanks(Brain):
            def ask(self, text, on_text=None, picture=None):
                out = '{"do":"click","id":%s}\n{"do":"done","expect":[{"shows":"Thank you"}],"say":"Done."}\n' % re.search(r'(\d+)\D{1,40}?"Next"', text)[1]; self.asked.append(0); on_text(out); return dict(text=out, first=0, total=1)
        got = [run(f"kind=thanks&d=100&n={n}", 0, brain=Thanks) for n in range(times)]; took = max(g[0]["total_ms"] for g in got)
        check(f"a page that only says thank you is believed: {took:.0f} ms at most", took < 1800 and all(g[0]["status"] == "done" and len(g[3].brain.asked) == 1 for g in got), [g[0] for g in got][:1])
        r, log, gap, L = run("kind=silent&d=900", 1); parts = L.clock
        check("an answer that came too late is told, and costs no turn", r["calls"] == 2 and any("page changed while you were answering" in t for t in L.brain.told), (r["calls"], L.brain.told[1:]))
        check("the stopwatch adds up", len(parts) == 3 and abs(sum(sum(p.values()) for p in parts) - r["total_ms"]) < 60 and all({"wait", "settle", "read", "places", "first"} <= set(p) for p in parts[1:]), (r["total_ms"], parts))
        class Forgets(Brain):                       # a paid key: half an answer cannot stay in the conversation, so the question goes with it
            def drop(self): super().drop(); return False
            def ask(self, text, on_text=None, picture=None):
                if self.asked: return super().ask(text, on_text, picture)
                return super().ask(text, lambda out: on_text(out.splitlines()[0] + '\n{"do":"juggle"}\n'), picture)
        r, log, gap, L = run("kind=silent&d=900", 1, brain=Forgets); told = L.brain.told
        check("a brain that lost the question with its answer gets all of it again", log == "next,took 2000" and len(told) == 3 and all("juggle" in t for t in told[1:]) and "The window now:" in told[2], (log, [t[:300] for t in told[1:]]))
        class Small(Brain):                         # a model at home looks first although it has just been shown the window, and goes on in the same answer
            careful = True
            def ask(self, text, on_text=None, picture=None): return super().ask(text, (lambda out: on_text('{"do":"look"}\n' + out)) if self.asked else on_text, picture)
        r, log, gap, L = run("kind=silent&d=900", 1, brain=Small)
        check("what stands behind a look in the same answer is no exception", log == "next,took 2000", (log, r["status"], r["say"], L.brain.told[1:]))
        tab.close()
    finally:
        if d: d.watching = False
        lc.stop(); h.close()
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))


if __name__ == "__main__":
    main()
