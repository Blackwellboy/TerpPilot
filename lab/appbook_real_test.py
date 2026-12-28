"""appbook.py with nothing pretended but the book: its shortcuts and addresses, through the real pilot, in a real Chrome and in a practice program. No model, no internet.
lab/appbook_test.py asks what the files say and mean; here it counts what the page and the program say that they got.

    python lab/aside.py lab/appbook_real_test.py [page|place|program]
"""
from here import LAB, ROOT
import functools, os, sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page  # noqa: F401  first, it decides how COM runs
import appbook, aside, native, pc
from chords_test import Desk, check
from controls_test import Bench, Quiet, good
from desktop import Desktop
from pilot import Stop, Window
only = sys.argv[1:] or ["page", "place", "program"]

# One that listens to two shortcuts and hears every key. What it does is seen on it; what it heard is only told to the test.
HTML = """<!doctype html><meta charset=utf-8><title>Practice notes</title><style>body{font:18px system-ui;padding:30px}input{font:inherit;width:300px}</style>
<h1>Practice notes</h1><p>Water the ferns on Friday.</p><p><input id=note aria-label="Note" value="hello"></p><p id=out>Nothing is open.</p>
<script>window.did = []; window.wrote = []; const does = {'ctrl+k': 'The search is open.', 'ctrl+shift+e': 'The side bar is open.'};
addEventListener('keydown', e => { if (['Control', 'Shift', 'Alt'].includes(e.key)) return;
  const keys = (e.ctrlKey ? 'ctrl+' : '') + (e.altKey ? 'alt+' : '') + (e.shiftKey ? 'shift+' : '') + e.code.replace(/^(Key|Digit)/, '').toLowerCase(); did.push(keys);
  if (does[keys]) { e.preventDefault(); document.getElementById('out').textContent = does[keys]; } });
for (const x of ['keypress', 'input']) addEventListener(x, e => wrote.push(x + ' ' + (e.key || e.data)));</script>"""
OTHER = "<!doctype html><meta charset=utf-8><title>Practice orders</title><h1>Orders</h1><p>Two blue mugs.</p>"
IGNORED = "ctrl+shift+8"         # neither the page nor Chrome has a use for it
DO = [dict(say=["open the search"], keys="ctrl+k", told="Opened the search"), dict(say=["toggle the side bar"], keys="ctrl+shift+e", told="Switched the side bar", toggle=True), dict(say=["jump to the attic"], keys=IGNORED, told="Went to the attic")]


def booked(b, desktop, *apps):
    """The real Appbook over the real pilot of a Bench, with a book of this test's own."""
    book = appbook.Appbook(Fake(asked="", log=lambda *a, **k: None, terppilot=b.L, desktop=desktop)); book.book = appbook.Book(list(apps)); return book


def say(book, text, window):
    """His words, and then the step they mean: (the step, why it was not done)."""
    book.host.asked = text; step = book.quick(text, window)
    if not step: return None, "the book does not know that here"
    try: book.serve(step, window)
    except (pc.Trouble, Stop) as e: return step, str(e)
    return step, ""


def wait(test, most=3):
    end = time.perf_counter() + most
    while not (ok := test()) and time.perf_counter() < end: time.sleep(.05)
    return ok


def web(h):
    import pages as lab

    class Own(lab.Files):
        def do_GET(self):
            if (path := self.path.partition("?")[0]) not in ("/book.html", "/orders.html"): return super().do_GET()
            data = (HTML if path == "/book.html" else OTHER).encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    lab.server.RequestHandlerClass = functools.partial(Own, directory=LAB + "/pages")
    s = lab.Site(h); h.front = 0            # the browser came to the front when it opened, and that is not the question here
    AT = lab.AT.replace("http://", "https://")          # the book takes nothing else. The practice site has no certificate, so the last step to the browser takes the s off again
    app = dict(name="Practice notes", says=["practice notes"], site=["127.0.0.1"], do=DO, place=[dict(say=["orders"], url=AT + "orders.html")], find=[dict(say=["orders"], url=AT + "orders.html?q={}")])
    program = dict(name="Practice program", exe=["practice.exe"], do=DO[:1])
    here = lambda: s.js("[document.getElementById('out').textContent, note.value, did, wrote]")

    def fresh(cursor=False):
        """The page anew, with the cursor in its box or nowhere on it, put there with a click as he does it."""
        g = s.show("book.html"); r = next(r for r in g.body if (r["role"] == "Edit" and r["label"] == "Note") == cursor and (cursor or "ferns" in r["label"]))
        g.tap(*g.point(r)); ok = wait(lambda: s.js("document.activeElement.id === 'note'") is cursor); time.sleep(.2); g.read(); return g, ok

    try:
        d = Desktop(h, only={s.pid}); d.front = s.hwnd; opened = []; d.opener = lambda url: (opened.append(url), lab.lc.tab(url)); real = d.go; d.go = lambda url, *a, **k: real(url.replace("https://", "http://"), *a, **k)
        if "page" in only:
            for cursor, where in ((False, "on the page"), (True, "with the cursor in a text box")):
                for text, keys, shows in (("Open the search", "ctrl+k", "The search is open."), ("Toggle the side bar", "ctrl+shift+e", "The side bar is open.")):
                    g, ok = fresh(cursor); check(f"{where}: ready", ok, s.js("document.activeElement.outerHTML")); b = Bench(h, g, here); step, why = say(booked(b, d, app), text, g); out, note, did, wrote = here()
                    check(f"{where}: {keys} arrives once, and the page does what it is for", step and step["keys"] == keys and did == [keys] and out == shows, (step, why, here()))
                    check("  the change is noticed, and nothing was asked", why == "" and shows in g.text and not b.asked, (why, b.asked, g.text[:300]))
                    check("  nothing is typed", note == "hello" and wrote == [], (note, wrote))
                g, ok = fresh(cursor); b = Bench(h, g, here); t = time.perf_counter(); step, why = say(booked(b, d, app), "Jump to the attic", g); took = time.perf_counter() - t; out, note, did, wrote = here()
                check(f"{where}: one that the page ignores did arrive", ok and did == [IGNORED], (ok, here())); check("  and it is told that nothing changed, not that it worked", "nothing changed" in why and IGNORED in why, (step, why))
                check("  soon", took < 6, f"{took:.1f} s"); check("  and nothing is typed", out == "Nothing is open." and note == "hello" and wrote == [], here())
            g, _ = fresh(); g.app = "practice.exe"; b = Bench(h, g, here); step, why = say(booked(b, d, app, program), "Open the search", g)        # Slack, Discord and VS Code are such a window with a name of their own
            check("a program that is made like a browser: found by its name, and ctrl+k arrives", step and not why and here()[2] == ["ctrl+k"] and here()[0] == "The search is open.", (step, why, here()))
            check("  and what only its site has is not pressed there", say(booked(b, d, app, program), "Toggle the side bar", g)[0] is None and here()[2] == ["ctrl+k"], here())
        if "place" in only:
            for text, end in (("Open my practice notes orders", "/orders.html"), ("Search practice notes orders for blue mugs", "/orders.html?q=blue+mugs")):
                g, _ = fresh(); s.js("window.mark = 1"); tabs = sorted(x["id"] for x in lab.lc.pages()); b = Bench(h, g, here); step, why = say(booked(b, d, app), text, g)
                at = lambda: s.js("location.pathname + location.search")            # asked in the very tab that was in front
                check(f"{text}: that page comes in the tab that is in front", step and not why and wait(lambda: at() == end), (step, why, at()))
                now = sorted(x["id"] for x in lab.lc.pages()); check("  in no other one", now == tabs and opened == [] and s.js("window.mark") is None, (len(tabs), len(now), opened)); check("  and it is the window that is worked in now", b.L.window is g and g.read().url.endswith(end), g.url)
        check(f"the browser was not asked to come to the front ({h.front} times)", h.front == 0)
    finally: s.tab.close(); lab.lc.stop()


def program(h):
    """A classic program with a table of shortcuts. It only says on its output what it did, so its title shows that here, as a program does that has something to show."""
    d = Desk("editor"); w = Window(h, d.p.pid, d.hwnd); w.read(); b = Bench(h, w, d.state); shows = [True]; over = threading.Event(); h.front = 0

    def title():
        n = 0
        while not over.wait(.03):
            if len(d.said) > n: n = len(d.said); shows[0] and native.u.SetWindowTextW(native.w.HWND(d.hwnd), f"{d.said[-1]} - Practice")
    threading.Thread(target=title, daemon=True).start()
    try:
        book = booked(b, None, dict(name="Practice editor", exe=[w.app.casefold()], do=[dict(say=["make a new folder"], keys="ctrl+shift+n", told="Made a folder"), dict(say=["jump to a line"], keys="ctrl+g", told="Opened Go to"), dict(say=["jump to the attic"], keys="ctrl+j", told="Went to the attic")]))
        for text, keys, what in (("Make a new folder", "ctrl+shift+n", "New folder"), ("Jump to a line", "ctrl+g", "Go to")):
            n = len(d.said); step, why = say(book, text, w); wait(lambda: len(d.said) > n, 1)
            check(f"in a normal program: {keys} arrives once, and the change is noticed", step and not why and d.said[n:] == [what], (w.app, step, why, d.state())); check("  nothing is typed or asked", d.text() == "hello" and not b.asked, (d.text(), b.asked))
        n = len(d.said); step, why = say(book, "Jump to the attic", w); check("one that it does not know: nothing happens, and that is told", step and "nothing changed" in why and len(d.said) == n and d.text() == "hello", (step, why, d.state()))
        shows[0] = False; n = len(d.said); step, why = say(book, "Make a new folder", w); check("one that is done and shows nothing is not called done either", "nothing changed" in why and d.said[n:] == ["New folder"], (step, why, d.state()))
        check(f"the program was not asked to come to the front ({h.front} times)", h.front == 0)
    finally: over.set(); d.close()


if __name__ == "__main__":
    aside.unseen(); h = Quiet("appbook"); h.call("set_agent_cursor_enabled", enabled=False)
    try:
        for wanted, do in ((("page", "place"), web), (("program",), program)):
            if set(wanted) & set(only):
                try: do(h)
                except Exception as e: import traceback; traceback.print_exc(); check(f"{do.__name__} went to its end", False, repr(e))
    finally: h.close()
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(not good or not all(good))
