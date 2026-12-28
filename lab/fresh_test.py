"""Reading a long page once and not again: what is given back without reading must be what a new reading would find.

    python lab/aside.py lab/fresh_test.py            on practice pages in a browser of its own
    python lab/aside.py lab/fresh_test.py deaf       the same with nobody listening for changes: this has to fail
    python lab/fresh_test.py plain                   without a window: the listener and what is kept, with Windows' announcements made up
"""
import collections, functools, http.server, os, random, subprocess, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, page
from fresh import Changes, changes
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot, Stop

good = []
def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)
quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a): pass                # the browser hangs up when it is closed
says = lambda P: [(r["id"], r["role"], r["label"], r["value"], r["enabled"], r["selected"], r["focused"]) for r in P.body]
places = lambda P: [r["at"] for r in P.body]

# what a page can do by itself, on the list page
LI, NAV = "document.querySelectorAll('li')", "document.querySelector('nav')"
CHANGES = {
 "a text changes": "tick()", "a tick appears": f"{LI}[1].querySelector('input').checked=true", "a box fills": f"{NAV}.querySelector('input').value='abc'",
 "a button goes grey": f"{LI}[2].querySelectorAll('button')[0].disabled=true", "a name changes": f"{LI}[2].querySelector('input').setAttribute('aria-label','other')",
 "a line goes": f"{LI}[2].style.display='none'", "a link hides": f"{LI}[5].querySelector('a').style.visibility='hidden'", "it scrolls a little": "scrollTo(0,40)",
 "it scrolls far": "scrollTo(0,9000)", "and back": "scrollTo(0,0)", "the cursor moves": f"{LI}[7].querySelector('a').focus()",
 "a button appears": "document.querySelector('ul').prepend(Object.assign(document.createElement('button'),{textContent:'New one'}))",
 "everything moves down": "document.body.style.paddingTop='60px'", "bigger letters": "document.body.style.fontSize='19px'",
 "a pop-up comes": "var d=document.createElement('div');d.style='position:fixed;top:100px;right:0;width:200px;height:100px;overflow:auto;background:#fff';d.innerHTML=Array.from({length:30},(_,i)=>`<p><button>In ${i}</button></p>`).join('');document.body.append(d)",
 "it scrolls inside": "d.scrollTop=300", "the pop-up goes": "d.remove()",
 "a page in the page": "var f=document.createElement('iframe');f.srcdoc='<button>In frame</button>';f.style='position:fixed;top:0;right:0;width:200px;height:80px';document.body.append(f)",
 "that one changes": "f.contentDocument.querySelector('button').textContent='Changed in frame'",
 "a choice": f"var s=document.createElement('select');s.innerHTML='<option>one<option>two';{NAV}.append(s)", "chosen": "s.selectedIndex=1",
 "pressed": f"{NAV}.querySelector('button').setAttribute('aria-pressed','true')",
 "an editor": f"var e=document.createElement('div');e.contentEditable=true;e.textContent='hello';{NAV}.append(e)", "typed into": "e.textContent='hello you'",
 "cut off": "document.querySelector('ul').style.cssText='height:300px;overflow:hidden'",
}


def covered(h, at):
    """Our usual test browser stays awake behind other windows. Let this one sleep, as on his PC."""
    import native
    real = subprocess.Popen
    def start(args, *a, **kw):
        if args[0] == lc.CH:
            args = [x.replace("CalculateNativeWinOcclusion,", "") for x in args] + ["--enable-features=CalculateNativeWinOcclusion", "--disable-gpu"]
        return real(args, *a, **kw)
    subprocess.Popen = start
    try: pid, hwnd = lc.reuse(h, at + "?kind=list&n=30")
    finally: subprocess.Popen = real
    tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
    P = page.Page(None, pid, hwnd).read(); row = next(r for r in P.body if r["label"] == "Go")
    # Cover the actual Chrome window with a normal window, including its edges.
    r = native.w.RECT()
    if not native.u.GetWindowRect(hwnd, native.c.byref(r)): raise native.c.WinError(native.c.get_last_error())
    # WS_MAXIMIZE would discard the requested bounds and clip the cover to
    # the work area. The browser can extend past it on a small runner.
    cover = native.u.CreateWindowExW(0, "STATIC", "Cover", 0x10CF0000, r.left - 32, r.top - 32, r.right - r.left + 64, r.bottom - r.top + 64, None, None, None, None)
    if not cover: raise native.c.WinError(native.c.get_last_error())
    try:
        def bounds(handle):
            box = native.w.RECT()
            if not native.u.GetWindowRect(native.w.HWND(handle), native.c.byref(box)):
                raise native.c.WinError(native.c.get_last_error())
            return box.left, box.top, box.right, box.bottom
        def behind():
            x, y, right, bottom = bounds(hwnd)
            a, b, c, d = bounds(cover)
            return (a <= x < right <= c and b <= y < bottom <= d
                    and not native.u.IsIconic(native.w.HWND(hwnd)) and native.covered(hwnd))
        if not native.u.SetWindowPos(native.w.HWND(cover), None, r.left - 32, r.top - 32,
                                     r.right - r.left + 64, r.bottom - r.top + 64, 0x40):
            raise native.c.WinError(native.c.get_last_error())
        # Chrome reports occlusion asynchronously. The button must change while the page sleeps.
        end = time.monotonic() + 6
        while not (behind() and tab.js("document.hidden")):
            if time.monotonic() >= end:
                check("Chrome went to sleep behind the cover", False,
                      (bounds(hwnd), bounds(cover), behind(), tab.js("document.visibilityState")))
                return
            time.sleep(.05)
        hidden = tab.js("var b=document.querySelector('nav button');b.textContent='Send now';window.hits=0;b.onclick=()=>window.hits++;document.hidden"); time.sleep(.4)
        L = TerpPilot(h, None, lambda *a: False); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
        try: L.act(dict(do="click", id=row["id"]), P); got = "pressed"
        except (Stop, PermissionError) as e: got = str(e)
        time.sleep(.3); hits = tab.js("window.hits")
        check("Chrome behind another window: Go turned into Send now, so nothing was pressed", hidden and "Send now" in got and hits == 0 and behind(), (hidden, got, hits))
    finally:
        native.u.DestroyWindow(native.w.HWND(cover)); tab.close()


def main():
    if "deaf" in sys.argv:
        changes.mark = lambda hwnd: (1, 1, 1, 1)
    # Windows hands announcements over one by one; none may still be on its way when the count is given
    p = subprocess.Popen([sys.executable, "-c", "import ctypes as c,sys;u=c.windll.user32;h=u.CreateWindowExW(0,'STATIC','a',0,0,0,9,9,None,None,None,None);print(h,flush=True)\n"
                          "import threading\nm=c.create_string_buffer(64)\nfor line in sys.stdin:\n [u.SetWindowTextW(h,str(i)) for i in range(int(line))]\n print('ok',flush=True)\n"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    hwnd, ear, off = int(p.stdout.readline()), Changes(), []
    # this little window does not answer while it waits for its next line, so ask the listener itself and not the window
    import fresh
    real, fresh.u.SendMessageTimeoutW = fresh.u.SendMessageTimeoutW, lambda *a: 1
    ear.mark(hwnd)
    for n in (1, 7, 400, 1, 2500):
        was = ear.mark(hwnd); p.stdin.write(f"{n}\n"); p.stdin.flush(); p.stdout.readline(); off.append((n, ear.mark(hwnd)[2] - was[2]))
    fresh.u.SendMessageTimeoutW = real; p.kill()
    check("every announcement is counted by the time it is asked for", all(a <= b for a, b in off), off)

    server = Server(("127.0.0.1", 0), functools.partial(quiet, directory=str(ROOT / "lab"))); threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}/big.html"
    h = Hands("freshlab"); h.call("set_agent_cursor_enabled", enabled=False); d = None
    try:
        if os.environ.get("TERPPILOT_BROWSER") != "firefox":
            covered(h, at)
            if "covered" in sys.argv: sys.exit(not all(good))
        pid, hwnd = lc.reuse(h, at + "?kind=article&n=100")
        P, a = page.Page(None, pid, hwnd), page.client(); P.read()
        # the quicker question finds the same, in the same order
        for kind, n in (("article", 1500), ("list", 1000), ("table", 1000), ("form", 40)):
            lc.reuse(h, f"{at}?kind={kind}&n={n}"); time.sleep(1); P.read(); known, ms = page.Known.of(hwnd), []
            def timed(what):
                x = []
                for _ in range(5):
                    t = time.perf_counter(); found = page.tidy(page.rows_of(P.doc.FindAllBuildCache(4, what, a.wanted), known, True)); x.append(1000 * (time.perf_counter() - t))
                return [{k: v for k, v in r.items() if k != "el"} for r in found], sorted(x)[2]
            (old, was), (new, now) = timed(a.visible), timed(a.showing)
            check(f"{kind} {n}: the same {len(new)} rows, {was:.0f} ms before, {now:.0f} ms now", old == new and len(new) > 40, (len(old), len(new)))
            check("   the far link that floats over the page is in it", any("Floats over" in r["label"] for r in new))
            time.sleep(1.3); P.read(); t = time.perf_counter(); first = says(P); P.recent(); ms = 1000 * (time.perf_counter() - t)
            check(f"   and again without reading: {ms:.1f} ms", says(P) == first and (ms < 25 or "deaf" in sys.argv), ms)

        lc.reuse(h, at + "?kind=list&n=800"); time.sleep(1.5); P.read(); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        for name, js in CHANGES.items():
            time.sleep(.2); P.read(); was = says(P), places(P); tab.js(js + ";0"); time.sleep(.7)
            quick = page.Page(None, pid, hwnd).recent(); full = page.Page(None, pid, hwnd).read()
            check(name, says(quick) == says(full) and places(quick) == places(full) and (says(full), places(full)) != was,
                  "nothing changed at all" if (says(full), places(full)) == was else [x for x in zip(says(quick), says(full)) if x[0] != x[1]][:2])

        reads = []; real = page.Page.once
        page.Page.once = lambda self: (reads.append(1), real(self))[1]
        many = lambda do: (reads.clear(), do(), len(reads))[-1]
        time.sleep(1.4); P.read()
        check("nothing happened: not read again", many(P.recent) == 0)
        P.hover(); check("something was done here: read again", many(P.recent) == 1)
        time.sleep(.5); check("and still read again half a second later", many(P.recent) == 1)
        time.sleep(1.4); P.read(); time.sleep(4.2); check("never for longer than four seconds", many(P.recent) == 1)

        # a reading that must not be used: one that ended while something was being done, and one that is wrong about the button
        P.read(); known = page.Known.of(hwnd); was = known.last; P.stir(); known.last = was
        check("a reading from before something was done is never given back", not P.still(4))
        tab.close(); lc.reuse(h, at + "?kind=list&n=100"); time.sleep(1.5); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        for now_, js in (("Next", "Next"), ("Send", "Send now")):
            tab.js(f"b=document.querySelector('nav button');b.textContent='Next';window.hits=0;b.onclick=()=>window.hits++;0"); time.sleep(1.4); P.read(); row = next(r for r in P.body if r["label"] == "Next")
            begun, mark, place, done, was = known.last; tab.js(f"b.textContent='{js}';0"); time.sleep(.4); now = time.perf_counter()
            P.stir = lambda: None; known.stirred, known.last = 0, (now, changes.mark(hwnd), place, now, was)          # as if nothing had been announced
            L = TerpPilot(h, None, lambda *a: False); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
            try: L.act(dict(do="click", id=row["id"]), P); got = "pressed"
            except (Stop, PermissionError) as e: got = str(e)
            del P.stir; time.sleep(.6); hits = tab.js("window.hits")
            check(f"the button {'still says' if now_ == 'Next' else 'turned into'} {js}: {got}", (got == "pressed") == (now_ == "Next") and hits == (now_ == "Next"), (got, hits))

        # while he talks, and not when he does not
        d = Desktop(h, only={pid}); d.front, d.front_of, d.apps, talks = hwnd, lambda x: d.at(x), {}, [False]; d.talking = lambda: talks[0]; d.eager = True
        time.sleep(1.5); check("quiet: nothing is read", many(lambda: time.sleep(5)) == 0, len(reads))
        talks[0] = True; got = many(lambda: time.sleep(6)); check("he talks: read now and then, not all the time", 1 <= got <= 4, got)
        talks[0] = False; check("and it is there when he is done", many(d.current().recent) == 0)
        tab.js("window.x=setInterval(tick,60);0"); time.sleep(4); talks[0] = True; got = many(lambda: time.sleep(4)); talks[0] = False
        check("a page that never rests is left alone meanwhile", got <= 1, got)
        tab.js("clearInterval(window.x);0"); tab.close()
    finally:
        if d: d.watching = False
        lc.stop(); h.close()
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))


# ---- without a window: Windows' part is played here ------------------------------------------------
class Made:
    """The part of user32 that fresh.py uses. Announcements are handed over while the listener takes its messages, as Windows does it."""
    def __init__(self):
        self.new, self.line, self.hooks, self.next = threading.Condition(), collections.deque(), {}, 100
        self.up, self.owned, self.pid, self.box = {}, {}, collections.defaultdict(lambda: 7), {}         # part: its window; window: whose it is; window: its program; window: where it is
        self.emptied = self.asked = lambda: None            # what happens just then: when the line has just been emptied; while a window is asked for a sign of life
    def says(self, hwnd, thing=0, event=0x800E):
        with self.new: self.line.append((self.pid[self.up.get(hwnd, hwnd)], event, hwnd, thing)); self.new.notify_all()
    def MsgWaitForMultipleObjectsEx(self, n, handles, ms, what, how):
        with self.new: self.line or self.new.wait(ms / 1000)
    def PostThreadMessageW(self, *a):
        with self.new: self.line.append(None); self.new.notify_all()
    def PeekMessageW(self, m, hwnd, a, b, take):
        if not take: return 0
        self.emptied()
        with self.new: got, _ = list(self.line), self.line.clear()
        for x in filter(None, got):
            for hook, (pid, call) in list(self.hooks.items()):
                if pid == x[0]: call(hook, x[1], x[2], x[3], 0, 0, 0)
        return len(got) > 0
    def SetWinEventHook(self, a, b, module, call, pid, thread, how): self.next += 1; self.hooks[self.next] = pid, call; return self.next
    def UnhookWinEvent(self, hook): self.hooks.pop(hook, None)
    def GetAncestor(self, hwnd, how): return self.up.get(hwnd, hwnd)
    def GetWindow(self, hwnd, how): return self.owned.get(hwnd) if how == 4 else None
    def GetWindowThreadProcessId(self, hwnd, to): to._obj.value = self.pid[hwnd]; return 1
    def SendMessageTimeoutW(self, *a): self.asked(); return 1
    def GetWindowRect(self, hwnd, to): to._obj.left, to._obj.top, to._obj.right, to._obj.bottom = self.box.get(getattr(hwnd, "value", hwnd), (0, 0, 9, 9))


def plain():
    import fresh, pilot, digits
    made = fresh.u = Made(); fresh.changes = page.changes = digits.changes = C = fresh.Changes(); real = pilot.native.kind; pilot.native.kind = lambda hwnd: "#32770"
    shows = {"text": "one"}
    class Seen(fresh.Fresh):
        """A window whose text stands in shows. meanwhile: what happens in the middle of reading it."""
        kept, blind, canvas, keeps, meanwhile = ["text"], False, None, type("Mine", (fresh.Kept,), dict(windows={})), staticmethod(lambda: None)
        def __init__(self, hwnd=1): self.at, self.rows, self.reads = dict(window_id=hwnd), {}, 0
        def read(self): self.reads += 1; begun = self.now(); self.text = shows["text"]; self.meanwhile(); self.keep(begun); return self
    def later(do, hwnd=1, was=None):
        """Read long after anything was done here, then something happens. Is it read again?"""
        w = Seen(hwnd); w.read(); do(); return w.recent().reads == 2
    C.mark(1)
    check("nothing happened: not read again", not later(lambda: None))
    check("the window, a part of it: read again", later(lambda: made.says(1)) and (made.up.update({11: 1}), later(lambda: made.says(11)))[1])
    check("only the mouse pointer: not read again", not later(lambda: made.says(1, -9)))
    check("another window of the same program: not read again", not later(lambda: made.says(2)))
    made.owned[3] = 1; made.up[31] = 3; made.owned[4] = 3
    check("a small window that belongs to it, such as a browser's question or a dialog", all(later(lambda: made.says(h)) for h in (3, 31, 4)), [later(lambda: made.says(h)) for h in (3, 31, 4)])
    check("and what belongs to that one is not quiet for the window either", (time.sleep(.2), made.says(4), C.mark(1), 0 < C.quiet(1) < .15)[-1])
    check("a part that is gone by now can have been anywhere", later(lambda: (made.up.update({12: 0}), made.says(12))))
    check("it moved, and it went away and came back at the same place", later(lambda: made.box.update({1: (5, 5, 14, 14)})) and later(lambda: made.says(1, 0, 0x16)))
    def other(): made.pid[1] = 8
    check("another program's window with the same number", later(other)); made.pid[1] = 7
    w = Seen(); w.meanwhile = lambda: made.says(1); w.read(); w.meanwhile = lambda: None; check("something changed while it was being read: read again", w.recent().reads == 2, w.reads)
    w = Seen(); w.read(); made.asked = w.stir; got = w.still(4); made.asked = lambda: None; check("something is done to it while it is asked whether it changed: read again", not got)
    w = Seen(); w.meanwhile = w.stir; w.read(); check("something was done to it while it was being read: not kept", not w.still(4))

    # the question comes in the moment in which the listener has just taken what there was
    took = []
    for _ in range(5):
        time.sleep(.03); asks, done = threading.Event(), []
        def ask(): t = time.perf_counter(); done.append((C.mark(1), time.perf_counter() - t))
        def emptied():
            made.emptied = lambda: None; t = threading.Thread(target=ask); t.start(); n = time.perf_counter() + 1
            while not made.line and time.perf_counter() < n: time.sleep(.001)
            asks.set(); took.append(t)
        made.emptied = emptied; made.says(2); asks.wait(2); took[-1].join(); took[-1] = done[0]
    check("a question that comes while the listener is just emptying its line is answered at once", all(m and s < .3 for m, s in took), took)

    # many readers, and a window that changes all the time: nobody gets what was there before he asked
    stop, wrong, asked, again = time.perf_counter() + 1.5, [], [], []; shows["text"] = 0
    def changes_():
        while time.perf_counter() < stop:
            shows["text"] += 1; made.says(random.choice((1, 11, 3, 31))); shows["told"] = shows["text"]; time.sleep(random.random() * .004)
    def reads():
        while time.perf_counter() < stop:
            w, was = Seen(), shows.get("told", 0); w.recent(); asked.append(1); again.append(w.reads)
            if w.text < was: wrong.append((was, w.text))
    crowd = [threading.Thread(target=x) for x in (changes_, reads, reads, reads)]; [t.start() for t in crowd]; [t.join() for t in crowd]
    check(f"asked {len(asked)} times by three at once while it changes, read {sum(again)} times: never what was there before", asked and not wrong and sum(again) < len(asked), wrong[:5])

    # what uses it
    dialog = dict(snapshot_id="s", window_title="Files", app_name="x.exe", tree_markdown='- Window "Files"\n  - Text "Delete 40 files for good?"\n  - [0] Button "OK"', elements=[dict(element_index=0, role="Button", label="OK", frame=None)])
    hands = type("H", (), dict(call=lambda s, tool, **a: dict(ok=True, data=dialog, text="")))(); pilot.Window(hands, 7, 5).read(); w = pilot.Window(hands, 7, 5); held = w.still(4)
    check("a dialog that was read ahead: the question beside its OK is known as well", held and "Delete 40 files" in w.around(0)[0], (held, w.around(0)))
    P = page.Page(None, 7, 6); looks = []; P.coming, P.body, P.title, P.url = lambda: False, [1, 2, 3], "t", "u"; made.SendMessageTimeoutW = lambda *a: 0
    def look(): now = time.perf_counter(); looks.append(now); time.sleep(.03); page.Known.of(6).last = (now, None, fresh.frame_of(6), time.perf_counter(), dict(rows={}))        # nothing about it is wrong but that the window did not say whether it changes
    look(); looks.clear(); P.read, P.holds_still = look, lambda was: True; begun = time.perf_counter(); P.settle(2); took = time.perf_counter() - begun
    check("a window that cannot tell whether it changed is looked at until three looks agree, and what it said before never counts", len(looks) >= 3 and looks[-1] - looks[0] > .2 and .3 < took < 1.5, (len(looks), round(took, 2))); del made.SendMessageTimeoutW
    S = object.__new__(digits.Seen); S.at, S.rows, S.frame = dict(window_id=6), {1: 1}, lambda: None; S.still = lambda old: (made.says(6), True)[1]; S.steady = lambda: "read"; modern, page.modern = page.modern, lambda hwnd: True
    S.first(); check("numbers over a page: what changed while the kept reading was taken over is not missed", S.recent() == "read"); page.modern = modern
    pilot.native.kind = real
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))


if __name__ == "__main__":
    plain() if "plain" in sys.argv else main()
