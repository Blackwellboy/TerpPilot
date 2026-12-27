"""One session, many different things one after the other and never a restart: a form, a date, a menu, dragging, a file window, a long table, a question about the page, a drawing, undo, and a program of Windows in between.
Every part has a test of its own; this one is about what is left over from one part when the next begins.

    TERPPILOT_LAB=day python lab/aside.py lab/day_test.py [rounds]        the whole app without a call. The brain is a script, so nobody is asked for anything
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, re, shutil, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
import accounts, app, brain as brains, lab_chrome as lc, pickers, speech, system
from desk import Desk
ROOT, good, V = Path(SCRATCH + "/day"), [], "-v" in sys.argv; shutil.rmtree(ROOT, True)
ROUNDS = next((int(a) for a in sys.argv[1:] if a.isdigit()), 2)
for p in ("Documents/bench plan.pdf", "Documents/letter.txt", "Desktop/x.txt", "Downloads/y.txt", "Pictures/z.png"): (ROOT / p).parent.mkdir(parents=True, exist_ok=True); (ROOT / p).write_text("practice " + p)


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True); return ok
def until(f, wait=6):
    end = time.time() + wait
    while not (r := f()) and time.time() < end: time.sleep(.02)
    return r


class Script:
    """The planner writes what the test tells it, from the window as it was described; the other minds give one fixed kind of answer."""
    long, short, slow, name, dropped, asking = 10 ** 9, False, False, "script", False, False
    lines, asked, minds = [], [], []                # the same for every session of it, as a new one may come at any time
    def __init__(s, system): s.plans = "⟦" in system or '"do":"look"' in system
    def warm(s, *a): return s
    def ask(s, text, on_text=None, picture=None):
        if s.plans:
            Script.asked.append(text)
            if not Script.lines: raise RuntimeError("the planner was asked once more than expected: " + text[:300])
            now = Script.lines.pop(0); now = now(text) if callable(now) else now
            out = "\n".join(json.dumps(x) for x in now) + "\n"
        else:
            Script.minds.append(text); out = "The spare key is in the blue cabinet, on the second hook."
        V and print("   ", "planner" if s.plans else "mind", len(text), "->", out[:200].replace("\n", " / "), flush=True)
        if on_text: on_text(out)
        return dict(text=out, final=out, first=0, total=1)
    def gone(s): return False
    def drop(s): return False
    def kill(s): pass
    close = kill


class Clip:                                         # never the real one: it is his, also on the hidden desktop
    def __init__(s): s.past, s.now = [], ("nothing", 0)
    def look(s): return ("text", s.past[0]) if s.past else ("nothing", "")
    def text(s, t): s.past.insert(0, t); s.now = "text", len(t)
    def files(s, x): s.got = x
    def close(s): pass


def number(text, name, role=""):
    """The number a control has in what the planner was told."""
    got = re.search(rf'\[(\d+)\] {role or "[a-z ]+"} "{re.escape(name)}', text) or re.search(rf'"id":(\d+),"role":"{role or "[A-Za-z]+"}","name":"{re.escape(name)}', text)
    if not got: raise RuntimeError(f"the planner was not told about {name!r}: {text[:1500]}")
    return int(got[1])


def main():
    brains.make = lambda role, system, web=False, setup=None: Script(system)
    for m in list(sys.modules.values()):            # those who took the name along when they were loaded
        if getattr(m, "__file__", "") and "make" in vars(m) and getattr(m.make, "__module__", "") == "brain": m.make = brains.make
    app.missing = accounts.wanting = lambda: []           # nobody is signed in on a PC of GitHub, and here nobody has to be
    speech.make = lambda on_event, push, want=None: speech.Silent()
    system.Clip = Clip; system.places = lambda: {k: [ROOT / k.capitalize()] for k in ("documents", "desktop", "downloads", "pictures")} | dict(screenshots=[ROOT / "Pictures"])
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent))); threading.Thread(target=web.serve_forever, daemon=True).start()
    only, pushed = set(), []; server = app.Server(port=int(os.environ.get("TERPPILOT_PORT") or lc.port()), only=only, logs=ROOT / "data" / "calls"); server.run(); server.prepare(); s = server.session
    def drain():
        while True:
            m = server.seen.get()[1]; pushed.append(m)
            if m.get("t") == "draw" and m.get("op") == "add":        # the drawing window, which is not open here
                s.host.clicked(dict(t="draw done", screen=m["screen"], seq=m["seq"], n=sum(len(g["parts"]) for g in m["groups"])))
    threading.Thread(target=drain, daemon=True).start()
    said = []; speak = s.speak; s.speak = lambda text: (said.append(text), speak(text))[1]
    d = s.desktop; print("add-ons", *s.host.addons, "| failed", s.host.failed or "none", flush=True)
    desk = Desk("day"); only.add(desk.pid); pid, hwnd = lc.reuse(s.hands, f"http://127.0.0.1:{web.server_port}/day.html"); only.add(pid); d.opener = lc.tab
    d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]            # tests never bring a window to the front
    mine = next(x for x in d.windows() if x["pid"] == desk.pid)["window_id"]
    tab = lc.Tab(next(p for p in lc.pages() if "day.html" in p["url"])["webSocketDebuggerUrl"]); js = tab.js

    def go(text, *turns, yes=None):
        """One request of his. turns: what the planner writes each time it is asked. yes: his answer if he is asked; without one there must be no question."""
        Script.lines[:], Script.asked[:] = turns, []; first = len(pushed)
        def answers():
            if until(lambda: s.pending or done, 40) and s.pending: time.sleep(.2); s.answer(yes is True, "click")
        done = []; t = threading.Thread(target=answers, daemon=True); t.start()
        r = s.errand(text, 60); done.append(1); t.join(); time.sleep(.05)
        r["asked"] = [m["what"] for m in pushed[first:] if m.get("t") == "hold"]; r["left"] = len(Script.lines); Script.lines[:] = []
        V and print("   ", text, "->", r["status"], r["say"], r["asked"], flush=True)
        return r
    ok = lambda *expect: dict(do="done", expect=list(expect), say="Done."); shows = lambda x: dict(shows=x); has = lambda id, value: dict(id=id, value=value)
    state = lambda: js("JSON.stringify([$('name').value,$('due').value,$('size').value,$('note').value])"); parts = lambda: js("[...$('parts').children].map(x=>x.textContent).join()")
    fine = lambda r, asked=0: r["status"] == "done" and len(r["asked"]) == asked
    customer = lambda: next(x.get("value") or "" for x in d.current().read().rows.values() if x["role"] == "Edit" and x["label"].startswith("Customer"))

    try:
        for n in range(1, ROUNDS + 1):
            js("location.reload()"); time.sleep(1.5); d.front = hwnd; say = lambda x: f"{n}. {x}"; fresh = state()
            r = go("fill it in for Ada", lambda t: [dict(do="set", id=number(t, "Customer"), value="Ada Moreau"), dict(do="set", id=number(t, "Due date"), value="2027-02-05"), dict(do="set", id=number(t, "Size"), value="Large"), ok(has(number(t, "Due date"), "2027-02-05"), has(number(t, "Customer"), "Ada Moreau"))])
            check(say("a name, a date and a drop-down"), fine(r) and state() == '["Ada Moreau","2027-02-05","Large",""]', (r, state()))
            r = go("undo that"); check(say("undo takes back all three"), state() == fresh, (r["say"], state(), fresh))
            js("$('due').value='2026-12-30'"); r = go("ready from the third of March at half past two", lambda t: [dict(do="set", id=number(t, "Ready from"), value="2027-03-03 14:30"), ok(has(number(t, "Ready from"), "2027-03-03T14:30"))])
            check(say("a box for a date and a time that was empty"), fine(r) and js("ready.value") == "2027-03-03T14:30", (r, js("ready.value"))); r = go("undo that"); check(say("undo empties it, and leaves the date he has changed himself"), js("ready.value+due.value") == "2026-12-30", (r["say"], js("ready.value+due.value")))
            r = go("due in January", lambda t: [dict(do="set", id=number(t, "Due date"), value="2027-01-08"), ok(has(number(t, "Due date"), "2027-01-08"))]); js("$('due').value='2027-01-09'"); r = go("undo that"); check(say("a date he has changed since is his"), js("due.value") == "2027-01-09" and "changed" in r["say"], (r["say"], js("due.value")))
            r = go("write the note", lambda t: [dict(do="set", id=number(t, "Note"), value="Please pack the lathe first."), ok(has(number(t, "Note"), "Please pack the lathe first."))]); check(say("a note"), fine(r) and "lathe first" in state(), (r, state()))
            r = go("archive it", lambda t: [dict(do="menu", id=number(t, "Actions"), path=["Archive"]), ok(shows("Archive"))]); check(say("a menu on the page"), fine(r) and js("S.did.at(-1)") == "Archive", (r, js("S.did.join()")))
            r = go("delete the order", lambda t: [dict(do="menu", id=number(t, "Actions"), path=["Delete order"]), ok(shows("Delete order"))], yes=False); check(say("deleting from that menu asks, and no is no"), len(r["asked"]) == 1 and js("S.did.at(-1)") == "Archive", (r, js("S.did.join()")))
            check(say("and no menu is left open"), not js("!!document.querySelector('.menu')"))
            was = parts(); r = go("put the lathe last", [dict(do="drag", **{"from": "Lathe", "to": "Workbench"}, edge="after"), dict(do="done", say="Done.")]); check(say("dragging"), fine(r) and parts() == "Vise,Drill press,Workbench,Lathe", (r, parts()))
            r = go("undo that"); check(say("undo of the dragging: back, or it says it cannot"), parts() == was or "Lathe" in r["say"] or "drag" in r["say"].lower(), (r["say"], parts()))
            check(say("and the note is still there"), "lathe first" in state(), (r["say"], state()))
            r = go("attach the bench plan", lambda t: [dict(do="pick", act="file", words="bench plan", **{"with": number(t, "Drawing")}), ok(shows("Attached bench plan.pdf"))]); check(say("a file through the file window"), fine(r) and until(lambda: js("S.files.join()") == "bench plan.pdf", 3), (r, js("S.files.join()")))
            r = go("undo that"); check(say("a file that was chosen: it says what it cannot take back"), r["status"] == "answer" and "lathe first" in state(), (r["say"], state()))
            check(say("and no file window is left"), not pickers.tops(), pickers.tops())
            r = go("order more of the last one", lambda t: [dict(do="scroll", text="Clamp M51"), dict(do="look")], lambda t: [dict(do="look")] if "Clamp M51" not in t else [dict(do="done", say="It is there.")]); check(say("far down in a long table"), fine(r) and js("scrollY") > 500, (r, js("scrollY")))
            before = js("scrollY"); r = go("where is the spare key", [dict(do="page", ask="where is the spare key"), dict(do="done", say="")]); check(say("reading: the answer comes from the end of the page"), "blue cabinet" in r["say"] + " ".join(said[-3:]) and "second hook" in "".join(Script.minds), (r, said[-3:]))
            check(say("and the page stays where he had it"), abs(js("scrollY") - before) < 5, (before, js("scrollY")))
            at = len(pushed); r = go("circle one of the buttons", lambda t: [dict(do="draw", shapes=[dict(k="circle", on="Order more")]), dict(do="done", say="There.")]); drawn = [m for m in pushed[at:] if m.get("t") == "draw" and m.get("op") == "add"]; check(say("a drawing on the page"), r["status"] in ("done", "answer") and drawn, (r, pushed[at:][-4:]))
            d.front = mine; r = go("add an order for Sam", lambda t: [dict(do="click", id=number(t, "New order")), dict(do="look")], lambda t: [dict(do="set", id=number(t, "Customer"), value="Sam Oduya"), ok(has(number(t, "Customer"), "Sam Oduya"))]); check(say("a program of Windows in between"), fine(r) and customer() == "Sam Oduya", (r, customer()))
            r = go("undo that"); check(say("undo there"), customer() == "" and "New order" in r["say"], (r["say"], customer()))
            d.front = hwnd; r = go("send it", [dict(do="scroll", way="top"), dict(do="look")], lambda t: [dict(do="click", id=number(t, "Send order")), ok(shows("Sent 1"))], yes=False); check(say("back on the page: sending asks, and no is no"), len(r["asked"]) == 1 and js("S.sent") == 0, (r, js("S.sent")))
            r = go("then save it", lambda t: [dict(do="click", id=number(t, "Save draft")), ok(shows("Saved 1"))]); check(say("saving does not ask"), fine(r) and js("S.saved") == 1, (r, js("S.saved")))
            r = go("undo that"); check(say("saving cannot be taken back, and it says so"), js("S.saved") == 1 and "Save draft" in r["say"], r["say"])
            read, was = [], type(d.current()).read; type(d.current()).read = lambda w: (read.append(w), was(w))[1]
            try: quick = s.host.shaped("where is the actions button"), s.host.shaped("where is my order"), len(read)
            finally: type(d.current()).read = was
            check(say("while he still speaks nothing is read for that"), quick == (True, False, 0), quick)
            r = go("where is the teapot button", [dict(do="answer", say="There is none.")]); check(say("a button that is not there is a question for the brain"), "There is none" in r["say"] and not r["left"], r)
            r = go("where is the actions button"); check(say("where is that button: it is pointed at"), r["status"] in ("done", "answer") and "not" not in r["say"], r)
        bad = [m for m in pushed if m.get("t") == "note" or m.get("t") == "failed"]; print("notes:", *(str(m)[:200] for m in bad), sep="\n   ")
    finally:
        try: lc.stop()
        finally: desk.close(); web.shutdown()


def watchdog(): print("took too long", flush=True); os._exit(2)
if __name__ == "__main__":
    threading.Timer(560 if os.environ.get("GITHUB_ACTIONS") else 280, watchdog).start(); code = 1
    try: main(); code = not all(good)
    except Exception:
        import traceback; traceback.print_exc()
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(int(code))
