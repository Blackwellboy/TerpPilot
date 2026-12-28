"""What every sentence costs before the brain is asked: nothing may measure this PC, wait or count windows twice for it, and a call where nothing goes on must know that.

    python lab/idle_test.py        the real session with all its add-ons, a stand-in for the driver. No model, no window, no sound
"""
import sys
import threading
import time
from types import SimpleNamespace as Fake
from unittest.mock import patch
import soak_test as soak
from soak_test import app, check, parts
import desktop, native, pc


def current():
    """His ears ask for the window in front, and right after that whoever does the work, twice."""
    asked, there = [], {1: "One", 2: "Two"}
    row = lambda n: dict(window_id=n, pid=5, title=there[n], app_name="order.exe", is_on_screen=n not in small | hidden, minimized=n in small, bounds=dict(width=500), z_index=9 - n)
    d, small = desktop.Desktop(Fake(call=lambda tool, **k: (asked.append(tool), dict(ok=True, data=dict(windows=[row(n) for n in sorted(there)])))[1])), set(); hidden = set()
    d.watching = False; time.sleep(.3)          # its own look at the window in front would change d.front in the middle of this
    was, native.shape, titles, native.titles = native.shape, lambda h: (h in small, h in hidden), native.titles, lambda: [(n, 5, there[n]) for n in sorted(there)]
    kind, desktop.page.modern = desktop.page.modern, lambda h: False
    def at(): n, w = len(asked), d.current(); return w and w.at["window_id"], len(asked) - n
    try:
        d.front = 1; check("the list of windows is asked for once, not once per question", [at(), at()] == [(1, 1), (1, 0)])
        d.front = 2; check("he is in another window: that one, and the list is still right", at() == (2, 0))
        there[3] = "Save changes?"; check("a dialog came up: the list is new", (len(d.windows()), at()) == (3, (2, 0)) and len(asked) == 2, asked)
        there[2] = "Two *"; check("a title changed: the list is new", d.windows()[0]["title"] == "Two *")
        small.add(2); check("he made it small: the list is new", at() == (None, 1)); small.clear(); at()
        hidden.add(2); check("it is only just coming up", at() == (1, 1)); hidden.clear(); check("  and there it is", at() == (2, 1))
        del there[2]; check("it closed: the one behind it", at() == (1, 1)); there[2] = "Two"; at()
        native.titles = lambda: [(n, 5, there[n]) for n in sorted(there, reverse=True)]; check("another one is on top: the list is new", at()[1] == 1)
        d.listed = *d.listed[:2], d.listed[2] - 2.1; check("after two seconds it is new in any case", at()[1] == 1)
        native.titles = lambda: []; d.windows(); check("a window that Windows does not name is never taken from the old list", at()[1] == 1)
        began = []; launch, native.launch = native.launch, began.append
        for only, want in ((None, ["https://example.org/"]), ({5}, [])):        # 2026-12-25: a music test lost its practice browser and opened its searches in the one of the person at this PC
            began.clear(); e = desktop.Desktop(d.hands, only=only); e.watching = False
            for do in (lambda: e.opener("https://example.org/"), lambda: e.folder("downloads"), lambda: e.go("example.org")) if only else (lambda: e.opener("https://example.org/"),):
                try: do()
                except desktop.Stop: pass
            check(f"{'a test starts nothing outside its own windows' if only else 'an address goes to his browser'}", began == want, began)
        native.launch = launch
        there.clear(); check("no window at all", at()[0] is None)
    finally:
        native.shape, native.titles, desktop.page.modern = was, titles, kind


def which():
    """The window a request is carried out in, when what is in front is no window he works in."""
    WORD, SECOND, SMALL, LIST, TRAY, DESK, CHAT = 101, 102, 103, 104, 105, 106, 107        # the list belongs to the second one and has no title
    names = {WORD: "Report", SECOND: "Letter", SMALL: "Small video", CHAT: "Chat"}
    kinds, away, gone, tiny, homes, front = {TRAY: "Shell_TrayWnd", DESK: "Progman"}, set(), set(), set(), {LIST: SECOND}, [WORD, True]
    over = [SMALL, WORD, SECOND]                # from the front to the back; the video stays on top of all
    rows = lambda: [dict(window_id=n, pid=5, title=names[n], app_name="order.exe", is_on_screen=n not in tiny, minimized=n in tiny, bounds=dict(width=500), z_index=len(over) - i) for i, n in enumerate(over) if n not in gone]
    user = Fake(IsWindowVisible=lambda h: getattr(h, "value", h) not in gone, IsIconic=lambda h: getattr(h, "value", h) in tiny, IsWindow=lambda h: getattr(h, "value", h) not in gone, GetWindowLongW=lambda h, _: 8 if h.value == SMALL else 0)
    put = dict(u=user, kind=lambda h: kinds.get(h, "Work"), home=homes.get, shape=lambda h: (h in tiny, h in away), titles=lambda: [(x["window_id"], 5, x["title"]) for x in rows()], elsewhere=lambda h: h in away)
    was, modern, own = {k: getattr(native, k, None) for k in put}, desktop.page.modern, desktop.owner
    d = desktop.Desktop(Fake(call=lambda tool, **k: dict(ok=True, data=dict(windows=rows())))); d.watching = False; time.sleep(.3)
    d.went, d.sent, went_is = Fake(look=lambda: tuple(front)), (None, 0.0), desktop.sent.BOOK.meet
    def goes(h, hand=False, later=9):           # it is in front, and stays there for so many seconds
        front[:] = h, hand; d.look(); d.since -= later; d.sent = d.sent[0], d.sent[1] - later; d.look(); w = d.current(); return w and w.at["window_id"]
    try:
        for k, v in put.items(): setattr(native, k, v)
        desktop.page.modern, desktop.owner, desktop.sent.BOOK.meet = lambda h: False, lambda h: 5, lambda h: None
        check("before he went anywhere: the window in front, and not the small video that stays on top of all", (setattr(d, "front", None), d.current().at["window_id"])[1] == WORD)
        check("he works in the second window of the same program: that one", goes(SECOND, True) == SECOND)
        check("the taskbar has the keyboard: still the window he worked in", (goes(TRAY), d.front) == (SECOND, SECOND), d.front)
        check("so with a click on the bare desktop", (goes(DESK, True), d.front) == (SECOND, SECOND), d.front)
        check("a list without a title, that belongs to his window: that window", goes(LIST) == SECOND)
        goes(SECOND, True); away.add(SECOND); check("he went to another virtual desktop, where nothing has the keyboard: the window that is on this one", goes(DESK) == WORD, d.front)
        away.clear(); goes(SECOND, True); away.add(SECOND); d.begun = d.said = time.monotonic() - 1; check("  and one that is there counts at once, also when he is talking", goes(WORD, later=0) == WORD)
        away.update((WORD, SMALL)); check("nothing is on this desktop: none, and not one that he cannot see", goes(DESK) is None)
        away.clear(); goes(SECOND, True); d.front = WORD; away.add(WORD); check("one that was just opened for him, and is not drawn yet: that one", d.current().at["window_id"] == WORD)
        away.clear(); goes(SMALL, True); names.update({WORD: "Notes", SECOND: "Notes"}); away.add(WORD); d.front_of = d.at; check("two windows of one program, one of them on another desktop: 'open notes' shows the one that is here", d.open("Notes").at["window_id"] == SECOND)
        away.clear(); goes(SECOND, True); gone.add(SECOND); check("his window closed before anything was pressed: the one behind it, not the small video", goes(TRAY) == WORD)
        gone.clear(); goes(SECOND, True); tiny.add(SECOND); check("he made it small with the taskbar: the one that is there now", goes(TRAY) == WORD)
        tiny.clear(); check("he does go to the small video himself: then it is that", goes(SMALL, True) == SMALL)
        d.front = DESK
        import system
        s, real = Fake(host=Fake(desktop=d)), system.u
        system.u = user
        try: got = system.System.pick(s, {}, None)
        except system.Trouble as e: got = str(e)
        finally: system.u = real
        check("only the bare desktop is in front: it is not taken for a window that can be moved", got == "there is no window in front", got)
        gone.add(WORD); got, pc.u = None, user
        try: got = pc.frame("restore", WORD)
        except pc.Trouble as e: got = str(e)
        finally: pc.u = real
        check("a window that closed since he asked does not have its normal size already", got == "that window is closed", got)
    finally:
        for k, v in was.items(): setattr(native, k, v)
        desktop.page.modern, desktop.owner, desktop.sent.BOOK.meet = modern, own, went_is


def pending_probe():
    import door
    old = Fake(quick=lambda *_: "old")
    new = Fake(quick=lambda *_: "new")
    key = (id(old), "quick")
    host = Fake(addons={"old": old, "new": new}, out={key: time.perf_counter()})
    waits, nap = [], time.sleep
    mine = threading.get_ident()
    def traced(seconds):
        if threading.get_ident() == mine:
            waits.append(seconds)
        nap(seconds)
    try:
        time.sleep = traced
        got = door.each(host, "quick", "try this", None, wait=.15, enough=bool)
    finally:
        time.sleep = nap
    check("a late quick match cannot hold up the next command", not waits and got == [("new", "new")] and key in host.out, (got, waits))
    host.out.pop(key)
    got = door.each(host, "quick", "try again", None, wait=.15, enough=bool)
    check("the add-on is tried again once it has finished", got == [("old", "old")], got)


def call():
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["leave_out"] = "none", "off", ["agents"]
    # We call limits at both sides of the deadline. The two-second watcher must not call it between them.
    with patch.object(app.Session, "watch_idle", lambda self: None):
        s = app.Session(soak.push, set(), soak.OUT / "data/calls")
    s.desktop.current = lambda: None; host = s.host
    check("all of its add-ons are there", len(host.addons) > 25 and {"system", "narrate"} <= set(host.addons), len(host.addons))
    odd = {n: got for n, a in host.addons.items() if (got := getattr(a, "busy", bool)()) not in (False, None)}
    check("nothing goes on, and every add-on says so", not odd, odd); check("  and so does the host", host.busy() is False)
    system, slept = sys.modules["system"], []
    was, nap, system.procs = system.procs, time.sleep, lambda: (slept.append("listed the programs"), was())[1]
    mine = threading.get_ident(); time.sleep = lambda n: (threading.get_ident() == mine and slept.append(f"waited {n} s"), nap(n))[1]
    try:
        for text in ("Archive this one.", "Put Ada Lovelace in as the customer.", "Who wrote about the standing mats?", "Say that again.", "Go on."): app.reflex.shaped(app.reflex.gist(text)); host.quick(text, None)
    finally:
        system.procs, time.sleep = was, nap
    check("trying a sentence without a model lists no programs and waits for nothing", not slept, slept)
    s.lastly = "It is raining."; check('"say that again" needs no model', (host.quick("say that again", None) or {}).get("act") == "again")
    soak.seen.clear(); s.written("stop"); check('"stop" with nothing going on says that', "Nothing is running" in soak.texts("note"), soak.seen)
    ends, end, s.end = [], s.end, lambda why: ends.append(why)
    s.moved = s.his = time.time(); s.state, s.idle = "live", app.BRIEF
    for quiet in (app.BRIEF - 10, app.BRIEF + 10): s.moved = s.his = time.time() - quiet; s.limits(); ends.append(quiet)
    check("a call that the start phrase or a held key began closes the microphone after its short limit, and not before", ends == [app.BRIEF - 10, "Nobody spoke, so I hung up.", app.BRIEF + 10], ends)
    s.state, s.idle, s.end = "off", 0, end
    check('"what is my PC doing" is still answered', "processor is at" in host.addons["system"].do_pc(dict(about="cpu"), None))
    return s


class Keys:
    """Windows, but with an Escape key of our own."""
    def __init__(s, u, down): s.u, s.down = u, down
    def __getattr__(s, n): return getattr(s.u, n)
    def GetAsyncKeyState(s, key): return s.down.pop() if key == 0x1B and s.down else 0


def stops(s):
    """"The PC shuts down in ten seconds. Say stop if you changed your mind." No request runs any more then, and it has to work in every way he can say it."""
    system, down, off, was, power = s.host.system, [], [], native.u, s.host.system.power
    def typed(): s.written("stop")
    def heard(): s.over = 0.0; t = time.perf_counter(); s.turn_here("stop", t - .5, t)
    def service(): s.over = 0.0; s.settled("stop", time.perf_counter())
    def escape(): down[:] = [1, 1]; press(); time.sleep(.06); press()
    press, s.escape, s.watch_order = s.escape, lambda: None, lambda tick: None           # the app looks at the key all the time, on a thread of its own, and here only we press it
    s.state = "live"
    native.u, system.power = Keys(was, down), Fake(cancel=lambda: off.append("called off"))
    try:
        for name, way in (("typed", typed), ("by the microphone", heard), ("by the voice service", service), ("Escape twice", escape)):
            system.down = time.time(); off.clear(); soak.seen.clear(); way()
            check(f"stop while the PC is about to shut down, {name}: it stays on", off == ["called off"] and not system.busy() and "Nothing is running" not in soak.texts("note"), (off, soak.texts("note")))
            system.down = time.time() - 20; off.clear(); way(); check("  and long after that there is nothing to call off", off == [], off); system.down = 0
            if way in (typed, escape):          # said aloud it is a word for the dictation, see dictate_test.py
                s.dictation.on = True; way(); check(f"stop while he dictates, {name}: it ends", not s.dictation.on); s.dictation.on = False
        system.down, s.over = time.time(), 0.0; off.clear(); t = time.perf_counter(); s.turn_here("stop", t - .5, t); s.settled("stop", t - .5)
        check("both listeners write the same stop down: one stop, and nothing goes to the brain", off == ["called off"] and s.jobs.empty(), off)
    finally:
        native.u, system.power, s.state = was, power, "off"


current(); which(); pending_probe(); s = call(); stops(s)
print(f"{len(soak.failed)} failed" if soak.failed else "All good."); s.close(); sys.stdout.flush(); app.os._exit(bool(soak.failed))
