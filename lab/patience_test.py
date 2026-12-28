"""What annoyed an impatient person (lab/impatient.py) and must not come back. The real session and planner, with a stand-in for the model.

    python lab/patience_test.py                                              what is said and shown, no window
    TERPPILOT_LAB=patience python lab/aside.py lab/patience_test.py window      the same, then scrolling and switching in a practice window
"""
import os, sys, threading, time
import soak_test as soak
from soak_test import app, ask, check, how, later, until
import draw, pilot, native, pc, reflex, when
from types import SimpleNamespace as Fake
steps = lambda: soak.texts("step"); done = dict(do="done", say="ok")
asked = lambda: [m["what"] for m in soak.got("claude") if not m["what"].startswith("Warm up")][-1]       # another one may start up behind it, and then the last line is not his


def said():
    s = soak.session(); s.desktop.current = lambda: None; pc.media = lambda act: None
    how(steps=[dict(do="pc", act="next"), dict(do="done", say=None)]); r = ask(s, "the one after this please"); check("a brain that has nothing to say: the bar still gets words", r[:2] == ("done", "Done."), r)
    r = ask(s, "remind me in 2 min to drink"); check("a reminder is said as a sentence", r[1] == "Okay, in 2 minutes I'll remind you to drink.", r)
    r = ask(s, "set a timer for 10 minutes for the pasta"); check("a timer as before", r[1] == "Okay, 10 minutes, for the pasta." or r[1] == "Okay, 10 minutes, for pasta.", r)
    how(steps=[dict(do="timer", minutes=20), done]); ask(s, "tell me when the wash is through, that takes twenty"); check("a timer without a name is shown with its length", steps()[-1] == "Set a timer for 20 minutes", steps()[-1:])
    b = when.brief; r = b(dict(do="timer", at="06:30", alarm=True)), b(dict(do="timer", at="18:00", **{"for": "to call"})), b(dict(do="timer", every=60)), b(dict(do="timer", seconds=90)); check("and one for a time on the clock with that time", r == ("Set an alarm for 06:30", "Set a reminder for 18:00", "Set a reminder every 60 minutes", "Set a timer for 1 minute 30 seconds"), r)
    pc.media = lambda act: time.sleep(1); how(steps=[dict(do="pc", act="next"), done]); s.recent = []; r = later(s, "cocoa price 6"); until(lambda: s.terppilot.serving is None and s.active and asked().count("cocoa")); time.sleep(.3); s.stop(); r(20); how()
    talk = s.recent; ask(s, "ok do it after all"); check("what was stopped is known to the next request", [who for who, _ in talk] == ["user", "assistant"] and "Stopped" in talk[1][1] and "Stopped" in asked(), talk)


def away():
    for c in pilot.tongue.ALL:
        pilot.tongue.use(c)
        for host in ("localhost", "example.test"):
            e, tries, shown = app.line.Away(("Zebra", host, 1)), iter((False, True)), []
            e.back = lambda *a: next(tries)
            s = Fake(terppilot=Fake(halted=False), log=lambda *a, **k: None, push=lambda **k: shown.append(k["text"]), speak=lambda text: None)
            check(f"{c}: waiting for {host} and going on in his language", app.Session.wait_for(s, e) and len(shown) == 2 and ("xample.test" in shown[0]) == (host != "localhost") and "model server" not in shown[0] and str(e) not in shown[0] and "I go on" not in shown[0] and "It is back" not in shown[1], shown)
    pilot.tongue.use("en")


def lesson():
    d, stops = draw.Draw.__new__(draw.Draw), []; d.host = Fake(live=False); d.lesson = Fake(stop=lambda: stops.append(1))
    tell = lambda calls, *do: (stops.clear(), d.noted("x", dict(calls=calls, steps=[dict(do=x) for x in do])), len(stops))[2]
    check("a drawn lesson goes on after its own request and after louder", (tell(1, "draw"), tell(0, "pc")) == (0, 0)); check("and ends when something else was asked", tell(1, "answer") == 1 and tell(2) == 1)
    d.host.live = True; check("in a call it is the voice that decides", tell(1, "answer") == 0)


def no():
    L = pilot.TerpPilot(None, None, None); L.steps, L.before = [], 0; his, late = L.sorry(PermissionError("Press Send: hello")), L.sorry(pilot.Unheard("Press Send: hello"))
    check("nobody answered: that is not called his no, and it is named", his[0] == late[0] == "declined" and "Nobody answered" in late[1] and "Press Send" in late[1] and "Nobody" not in his[1], (his, late))
    for c in pilot.tongue.ALL:
        pilot.tongue.use(c)
        status, said = L.sorry(pilot.Unheard("Press Zebra"))
        check(f"{c}: nobody answered, in his language", status == "declined" and "Zebra" in said and "Nobody" not in said and "did not do it" not in said and said != pilot.tongue.say(L.sorry(PermissionError("Press Zebra"))[1]), said)
    pilot.tongue.use("en")
    s, out = soak.session(), []
    for n, how_ in enumerate(("click", "too late")):
        t = threading.Thread(target=lambda: out.append((s.approve("Press Send", "hello"), s.unanswered)), daemon=True); t.start(); until(lambda: s.pending); s.answer(False, how_); t.join(5)
    check("the question itself knows the two apart, and both are no yes", out == [(False, False), (False, True)], out)


def window():
    import bench, knobs
    from desk import Desk
    o = bench.Office(dict(windows=["writer"]), soak.OUT / "office"); b, w = Desk("patience", "controls.ps1"), o.opened[0][2]
    kept = soak.popen; soak.subprocess.Popen = lambda cmd, *a, **k: (soak.real if str(cmd[0]) == str(soak.hands.DRIVER) else kept)(cmd, *a, **k)       # the real driver, on these two windows
    how(); soak.seen.clear(); s = app.Session(soak.push, {b.pid, w.pid}, soak.OUT / "data/calls"); d = s.desktop; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    calls, far = lambda: len(soak.got("claude")), lambda part: round(part.CurrentVerticalScrollPercent, 1)
    try:
        home, text = (until(lambda: next((x["window_id"] for x in d.windows() if x["pid"] == pid), None)) for pid in (b.pid, w.pid)); d.front = text; box = next(i for i, r in d.current().read().rows.items() if r["role"] in ("Edit", "Document"))
        how(steps=[dict(do="set", id=box, value="\n".join(f"line {n}" for n in range(300))), done, done]); ask(s, "write it all down"); how(); page = until(lambda: knobs.scroller(d.current().read())); check("the practice text is long enough to scroll", page)
        s.terppilot.open, was = False, (calls(), far(page)); r = ask(s, "scroll to the top"); r = ask(s, "scroll down") if far(page) == 0 else r; check("scroll down in a normal window: at once, without a model", r[:2] == ("done", "Done: scrolled down.") and calls() == was[0] and 0 < far(page) < 30, (r, was, far(page)))
        ask(s, "scroll to the top"); r = ask(s, "scroll up"); check("at the end it says so", far(page) == 0 and r[0] == "fail" and "any further" in r[1], r)
        how(steps=[dict(do="scroll", to="Down"), done]); r = ask(s, "further on in the text"); check("a brain that writes the way as a place: it is the way", r[:2] == ("done", "ok") and far(page) > 0 and steps()[-1] == "Scrolled down", (r, far(page), steps()[-1:]))
        how(); d.front = home; n = calls(); r = ask(s, "scroll down"); check("a big table that does not say how to scroll it, and a small list beside it: the small one is not taken for it", calls() > n, r)
        rows = d.current().read().rows; one = next(i for i, r in rows.items() if r["role"] == "ListItem" and r["label"].startswith("Person")); part = knobs.scroller(d.current().read(), one); was = far(part)
        how(steps=[dict(do="scroll", way="down", id=one), done]); r = ask(s, "a bit further in the people"); check("the brain names a list: that one moves, and that is proof enough", r[:2] == ("done", "ok") and far(part) > was, (r, was, far(part)))
        d.front = text; how(steps=[dict(do="window", window=d.numbers[home]), done]); ask(s, "the other one"); check("switching to a window says which", steps()[-1] == "Switched to Control Room", steps()[-1:])
        s.terppilot.open, n = False, calls(); r = [(setattr(d, "front", text), ask(s, words), d.front == home) for words in ("control room", "go to the control room")]; check("a window called by its whole title comes up without a model", all(a[0] == "done" and up for _, a, up in r) and calls() == n, r)
        n = calls(); r = ask(s, "control room"); check("the one he is in already: that is about something else, so the brain hears it", calls() > n, r); s.terppilot.open = False
        t = time.perf_counter(); [d.titled("nothing like it") for _ in range(20)]; check("and looking for one costs next to nothing", (ms := 50 * (time.perf_counter() - t)) < 5, f"{ms:.1f} ms")
        kept_, native.titles, d.windows = (native.titles, d.windows), lambda: [(1, 1, "Einkaufsliste für Müller"), (2, 1, "Заметки")], lambda: [dict(window_id=1, app_name="x.exe", title="Einkaufsliste für Müller"), dict(window_id=2, app_name="x.exe", title="Заметки")]
        r = [bool(d.titled(x)) for x in ("einkaufsliste für müller", "заметки", "einkaufsliste f r m ller", "für müller")]; native.titles, d.windows = kept_; check("titles in other alphabets are read letter by letter", r == [True, True, False, False], r)
        d.front = text; two = [dict(role="Button", label="Control Room", id=1), dict(role="Button", label="Control Room", id=2)]; r = [reflex.find("control room", d.current(), lambda: x, d) for x in (two, [])]; check("two buttons of that name in front of him: he may mean those", r[0] is None and r[1] and r[1].kind == "app", r)
        s.terppilot.open = True; how(); r = ask(s, "control room"); check("but not when it can be the answer to a question", calls() > n, r)
    finally: s.close(); b.close(); o.close()


if __name__ == "__main__":
    said(); away(); lesson(); no(); "window" in sys.argv and window()
    check("no thread died", not soak.died, soak.died); print("all good" if not soak.failed else f"{len(soak.failed)} failed: {soak.failed}"); sys.stdout.flush(); os._exit(bool(soak.failed))
