"""The mouse by voice: the words, where a move leads, the glide and its stop, and that a press is weighed. No window is opened and no real mouse is moved.

    python lab/pointer_test.py
"""
from here import LAB, ROOT
import os, sys, threading, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import digits, glide, host as hosting, pilot, pointer, reflex
from pc import Trouble
bad, Fake = [], types.SimpleNamespace
ONE = [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1.0, main=True)]
TWO = ONE + [dict(id=1, x=1920, y=200, w=2560, h=1440, scale=1.5, main=False)]


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more if not ok else "", flush=True)
    bad.append(what) if not ok else None


def until(test, wait=2.0):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end: time.sleep(.002)
    return ok


class Hand:
    """A mouse without Windows. at: where it is. windows: what lies on the glass, in front first: (window, owner, box)."""
    def __init__(self, at=(500, 500), screens=ONE, windows=()):
        self.at, self.screens, self.windows, self.puts, self.pressed, self.stuck, self.menu = at, screens, list(windows), [], [], False, None
    def where(self): return self.at
    def put(self, x, y):
        s = glide.screen_at(self.screens, x, y)
        if not self.stuck: self.at = round(min(max(x, s["x"]), s["x"] + s["w"] - 1)), round(min(max(y, s["y"]), s["y"] + s["h"] - 1))
        self.puts.append((time.perf_counter(), self.at)); return self.at
    def over(self, x, y): return next(((h, o) for h, o, b in self.windows if b[0] <= x < b[2] and b[1] <= y < b[3]), (None, None))
    def entry(self, x, y): return self.menu
    def click(self, button="left"): self.pressed.append((button, self.at))


def the_words():
    q = lambda t, **k: pointer.said(reflex.plain(t), **k) or {}
    act = lambda t, **k: q(t, **k).get("act")
    for t, want in {"Move the mouse left.": [((-1, 0), "")], "move the mouse up a little": [((0, -1), "a little")], "move the mouse a little bit to the right": [((1, 0), "a little bit")], "mouse up a little": [((0, -1), "a little")],
                    "Move the mouse right 200": [((1, 0), "200")], "move my mouse pointer two hundred pixels down": [((0, 1), "two hundred pixels")], "can you move the mouse to the left a bit please": [((-1, 0), "a bit")],
                    "nudge the pointer up and to the left": [((-1, -1), "")], "move the mouse left 100 and up 50": [((-1, 0), "100"), ((0, -1), "50")], "mouse left a lot": [((-1, 0), "a lot")], "move the mouse down half a screen": [((0, 1), "half a screen")]}.items():
        check(t, act(t) == "move" and q(t)["path"] == want, q(t))
    for t, want in {"mouse left": (-1, 0), "Mouse down.": (0, 1), "pointer up": (0, -1), "keep moving the mouse right": (1, 0), "move the mouse left until I say stop": (-1, 0), "mouse up and left": (-1, -1), "mouse to the right": (1, 0), "keep the mouse going down": (0, 1)}.items():
        check(f"goes on: {t}", act(t) == "glide" and q(t)["way"] == want, q(t))
    for t, want in {"move the mouse to the top right corner": [1, 0], "move the mouse to the middle": [.5, .5], "put the mouse in the middle of the screen": [.5, .5], "mouse to the bottom left": [0, 1], "move the mouse to the left edge": [0, None], "move the mouse to the top": [None, 0], "move the mouse to the top middle": [.5, 0]}.items():
        check(t, act(t) == "place" and q(t)["at"] == want and q(t)["of"] == "screen", q(t))
    check("of the window", q("move the mouse to the center of the window").get("of") == "window")
    for t, want in {"move the mouse to the other screen": "other", "move the mouse to screen two": 2, "mouse to the second monitor": 2, "move the mouse to the left screen": "left", "move the mouse to the main screen": "main"}.items(): check(t, q(t).get("screen") == want, q(t))
    check("a move and a click", (q("move the mouse to the middle and click").get("then"), q("move the mouse up a little and then double click").get("then")) == ("left", "double"))
    for t in ("where is the mouse", "Where's my mouse?", "what is under the mouse", "find the mouse pointer", "what is the mouse on"): check(t, act(t) == "where", q(t))
    for t, how in {"click here": "left", "double click here": "double", "right click here": "right", "mouse click": "left", "click where the mouse is": "left", "press the right mouse button": "right", "drag from here": None, "start dragging here": None}.items():
        check(f"at any time: {t}", (act(t), q(t).get("how")) == (("press", how) if how else ("drag", None)), q(t))
    warm = dict(warm=True)
    for t, how in {"click": "left", "Double click.": "double", "right click": "right", "middle click": "middle", "left click": "left", "click it": "left"}.items():
        check(f"only after the mouse was moved: {t}", not q(t) and (act(t, **warm), q(t, **warm).get("how")) == ("press", how), (q(t), q(t, **warm)))
    for t in ("up a little", "right 200", "a little to the left", "a bit more", "further"): check(f"only after the mouse was moved: {t}", not q(t) and act(t, **warm) in ("move", "more"), (q(t), q(t, **warm)))
    for t in ("drop it here", "drop it", "let go", "release"): check(f"only while he drags: {t}", not q(t) and not q(t, **warm) and act(t, dragging=True) == "drop", q(t))
    on = dict(gliding=True, warm=True)
    for t, want in {"faster": "pace", "a bit slower": "pace", "other way": "turn", "the other way": "turn", "down": "glide", "go right": "glide", "now up": "glide", "down and left": "glide", "stop": "stop", "that's good": "stop", "click": "press"}.items():
        check(f"while it glides: {t}", act(t, **on) == want and "more" not in q(t, **on), q(t, **on))
    for t in ("down", "faster", "slower", "other way", "left", "stop", "right", "right there"): check(f"else not: {t}", not q(t) and not q(t, **warm), (q(t), q(t, **warm)))
    for t in ("I moved the mouse to the left", "don't move the mouse left", "the mouse is on the left", "my mouse is broken", "move the mouse pad to the left", "buy a mouse", "bigger mouse pointer", "make the mouse faster", "mouse settings", "where is the mouse I ordered",
              "where is the cursor", "move the cursor left", "move left three words", "move the window to the left", "move the mouse left or right", "move the mouse left and right", "move the mouse to the kitchen", "move the mouse to Save", "right", "left", "up", "click Save", "click the red button", "click 14",
              "double click the report", "I clicked here", "drag this here", "drag that right here", "click here to win", "don't click here", "should I click here", "drag 5 to 12", "drag the file to the bin", "drop it here please and tell Sam", "drop the price a little", "scroll down a little", "turn it up a little", "go to the top", "go to the middle",
              "mouse left a mess", "a mouse up the wall", "the pointer to the left is wrong", "what is on the screen", "more milk", "back"):
        check(f"left alone: {t}", not q(t) and not q(t, **warm), (q(t), q(t, **warm)))
    for t in ("left behind", "go right ahead", "down the road", "faster than light", "click Save", "up to you", "slower internet"): check(f"also while it glides: {t}", not q(t, **on), q(t, **on))
    check("it waits for the rest of a sentence", q("move the mouse left").get("more") and q("click", **warm).get("more") and q("mouse left").get("more"))
    check("how far", [pointer.much(x) for x in ("", "a little", "a lot", "200", "two hundred", "fifty pixels", "two inches", "half the screen", "two", "a tiny bit")] == [100, 25, 400, 200, 200, 50, 192, "half", None, 25], [pointer.much(x) for x in ("", "a little", "a lot", "200", "two hundred", "fifty pixels", "two inches", "half the screen", "two", "a tiny bit")])
    check("as far on a monitor with larger letters", pointer.much("200", 1.5) == 300)


def the_places():
    g = lambda *a: tuple(round(v) for v in glide.travel(*a))
    check("a move", g(ONE, 500, 500, -100, 0) == (400, 500)); check("the edge", g(ONE, 50, 500, -100, 0) == (0, 500) and g(ONE, 1900, 1070, 100, 100) == (1919, 1079))
    check("over to the next monitor", g(TWO, 1900, 500, 100, 0) == (2000, 500)); check("not where there is none beside it", g(TWO, 1900, 100, 100, 0) == (1919, 100))
    check("back again", g(TWO, 2000, 500, -300, 0) == (1700, 500)); check("the second is lower: no way back at its bottom", g(TWO, 2000, 1500, -300, 0) == (1920, 1500)); check("as far as the last one goes", g(TWO, 100, 500, 9999, 0) == (4479, 500))
    left = [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1), dict(id=1, x=-1280, y=0, w=1280, h=1024, scale=1), dict(id=2, x=-2560, y=0, w=1280, h=1024, scale=1)]
    check("three in a row, with places below zero", g(left, 100, 500, -9999, 0) == (-2560, 500)); check("from nowhere onto the nearest", g(ONE, -500, 5000, 10, 0) == (10, 1079))
    check("a corner, not quite in it", glide.spot_in((0, 0, 1920, 1080), (1, 0), 5, 5, 10) == (1909, 10)); check("an edge keeps the height", glide.spot_in((0, 0, 1920, 1080), (0, None), 700, 333, 10) == (10, 333)); check("the middle", glide.spot_in((100, 100, 300, 200), (.5, .5), 0, 0, 10) == (200, 150))
    n = lambda *a: glide.screen_named(TWO, *a)["id"]
    check("which screen", (n("other", 5, 5), n("other", 3000, 500), n("left", 3000, 500), n("right", 5, 5), n(2, 5, 5), n("main", 3000, 500)) == (1, 0, 0, 1, 1, 0))
    for which, scr in ((3, TWO), ("other", ONE)):
        try: glide.screen_named(scr, which, 5, 5); check(f"no such screen: {which}", False)
        except Trouble as e: check(f"no such screen: {which}", "only" in str(e))
    w = glide.whereabouts
    check("where it is", (w(ONE, 10, 10), w(ONE, 960, 540), w(ONE, 960, 1070), w(TWO, 4400, 300)) == ("at the top left of the screen", "in the middle of the screen", "at the bottom of the screen", "at the top right of the right screen"), (w(ONE, 10, 10), w(TWO, 4400, 300)))


def the_glide():
    m, why = Hand(), []
    go = lambda way=(-1, 0), screens=ONE: (setattr(m, "screens", screens), glide.Glide(m, screens, way, why.append))[1]
    x = go(); time.sleep(.4); at = m.at; check("it glides left and only left", 20 < 500 - at[0] < 110 and at[1] == 500, at)
    t = time.perf_counter(); check("stop", glide.let_go() and not glide.on()); ms = 1000 * (time.perf_counter() - t); at = m.at; time.sleep(.1); check("within a tenth of a second, and it stays there", ms < 100 and m.at == at and m.puts[-1][0] < t + .1, ms); check("nothing left to stop", not glide.let_go()); check("nobody is told about his own stop", not why)
    x = go(); slow = x.pace; x.change("faster"); check("faster", x.pace > slow); [x.change("slower") for _ in range(20)]; check("never slower than something", x.pace == glide.SLOWEST); [x.change("faster") for _ in range(20)]; check("nor faster", x.pace == glide.FASTEST); glide.let_go()
    m.at = 500, 500; x = go(); time.sleep(.1); x.way = 0, 1; before = m.at; time.sleep(.2); check("down, without standing still", glide.on() and m.at[1] > before[1]); glide.let_go()
    x = go(); time.sleep(.1); m.at = m.at[0] + 30, m.at[1]; check("a hand on the mouse ends it", until(lambda: not glide.on(), .5) and "yours" in why[-1], why); at = m.at; time.sleep(.05); check("and it is left where the hand put it", m.at == at)
    m.at = 900, 500; x = go()
    def slowly():
        for _ in range(60):
            if not glide.on(): return True
            m.at = m.at[0], m.at[1] + 1; time.sleep(.012)
    check("a slow hand too", slowly())
    m.at = 1800, 500; x = go((1, 0), TWO); x.pace = 1600; time.sleep(.3); check("over to the next monitor", m.at[0] > 1950, m.at); glide.let_go()
    waits, glide.WAITS, why[:] = glide.WAITS, .3, []; m.at = 20, 500; x = go(); x.pace = 1600; check("it stands at the edge", until(lambda: m.at[0] == 0)); x.way = 1, 0; time.sleep(.1); check("and there the other way still counts", m.at[0] > 0 and glide.on()); x.way = -1, 0
    check("after a while it is over, and he is told", until(lambda: not glide.on(), 3) and "edge" in why[-1], why); glide.WAITS = waits
    long, glide.LONGEST = glide.LONGEST, .1; go(); check("not for ever", until(lambda: not glide.on(), 1)); glide.LONGEST = long
    a = go(); b = go((1, 0)); check("only ever one", a.end.is_set() and glide.on() and glide.now is b); glide.let_go()
    m.stuck = True; m.at = 500, 500; x = go(); time.sleep(.15); check("a program that holds the mouse is no hand", glide.on()); glide.let_go(); m.stuck = False
    from app import Session
    ends = lambda text, **s: Session.ends(Fake(**{**dict(terppilot=Fake(roll=Fake(on=False)), pending=None, active=None, his_part=lambda: "", routine=lambda: False), **s}), text)
    check("the app: nothing glides, these words are not spent", not ends("stop")); go(); check("the app: stop ends the glide at once", ends("stop") and ends("that's good") and ends("wait"))
    check("the app: a question comes first, and in a job stop means all of it", not ends("stop", pending=dict(yes=None)) and not ends("stop", active="a job")); glide.let_go()
    go(); nothing = lambda *a, **k: None; call = Fake(state="live", desktop=Fake(eager=True), host=Fake(), pending=None, no_head=nothing, dictation=Fake(on=False), held=0.0, voice=Fake(hang_up=nothing), ears=Fake(feed=nothing), instead=None, log=nothing, push=nothing, shut=nothing)
    call.showing, call.speech_cut, call.wake = threading.Lock(), 0, None
    call.drop_speech = types.MethodType(Session.drop_speech, call)
    Session.finish(call, "The connection dropped", kept=True)
    check("the app: a call that broke off ends the glide, for nobody hears his stop any more", not glide.on() and call.speech_cut == 1)
    glide.let_go()


# ---- the add-on, with a window that is made up
def row(i, role, label, at, **more): return dict(dict(id=i, role=role, label=label, value=None, web=True, enabled=True, selected=None, focused=False, hint="", at=at), **more)
class Shop:
    """A page as strokes.py and digits.py know it."""
    url, title, app, painted, tabs, doc, blind, labels, text, canvas, options = "https://example.com", "Shop", "chrome.exe", None, [], 1, False, [], "", None, {}
    def __init__(self, rows, hwnd=7): self.at, self.body = dict(window_id=hwnd, pid=1), rows
    rows = property(lambda s: {r["id"]: r for r in s.body if r["role"] != "Text"})
    def tap(self): pass
    def steady(self): return self
    read = steady
    def look(self): return self
    def around(self, id): return "", False
    def his(self, r): return False


def the_presses():
    page_ = Shop([row(1, "Button", "Save", (100, 100, 200, 130)), row(2, "Button", "Delete account", (100, 200, 200, 230)), row(3, "Text", "Pay now", (100, 300, 200, 330)), row(4, "Text", "Nice weather today", (100, 400, 300, 430)), row(5, "Edit", "Search", (100, 500, 400, 530)), row(6, "Button", "Old", (100, 600, 200, 630), enabled=False)])
    other, asked, did, notes, yes = Shop([row(1, "Button", "Send", (1100, 100, 1200, 130))], 8), [], [], [], [True]
    m = Hand((150, 115), ONE, [(7, None, (0, 0, 1000, 1000)), (8, None, (1000, 0, 1900, 1000))])
    L = pilot.TerpPilot.__new__(pilot.TerpPilot); L.__dict__.update(guest=None, typed=None, spoken="", order="", goal="", halted=False, window=page_, warned=set(), agreed=set(), filled={}, memory=None, looked={}, steps=[], card={}, host=None)
    L.check = lambda: None; L.past = Fake(add=lambda *a, **k: None); L.beyond = lambda *a: None

    def act(step, window, *a):                  # what TerpPilot.act does with a click: weigh, ask, press
        what = L.risk(step, window) or step.get("careful")
        if what:
            asked.append(what)
            if not yes[0]: raise PermissionError(what)
        did.append((window.at["window_id"], window.rows[step["id"]]["label"]))
    L.act, L.serve, L.pressed, L.honest = act, lambda step, window: did.append(step), None, lambda: None
    class Pen:
        def press(self, x, y, *a): did.append(("spot", x, y))
    class Strokes:
        halt = False
        def ask(self, what, item=""): asked.append(what); return yes[0]
        def gate(self, window, at, how): return at, None, Pen()
        def unchanged(self, window, focus=False): return lambda: False
    front = []
    h = Fake(terppilot=L, addons=dict(strokes=Strokes()), screens=lambda: ONE, push=lambda **k: notes.append(k), log=lambda *a, **k: None, draw=Fake(touch=lambda *a, **k: None), said="",
             desktop=Fake(front=7, known=lambda n: {7: page_, 8: other}.get(n), front_of=lambda x: (front.append(x["window_id"]), {7: page_, 8: other}[x["window_id"]])[1]))
    P = pointer.Pointer(h, m); P.eye.sight = lambda s, first=False: found[0]
    kept = pointer.frame, digits.frame, digits.native.inside; pointer.frame = digits.frame = lambda hwnd: (0, 0, 1000, 1000) if hwnd == 7 else (1000, 0, 1900, 1000)
    for state, suffix in ((True, ", ticked"), (False, ", not ticked"), (None, "")):
        found = [Shop([row(1, "CheckBox", "All rows", (100, 100, 200, 130), selected=state)])]
        said = P.describe(found[0], 150, 115)
        check(f"the tick box state is {state}", said == "the tick box All rows" + suffix, said)
    found[0].body[0].pop("selected")
    found[0].body[0]["enabled"] = False
    said = P.describe(found[0], 150, 115)
    check("a missing tick state does not hide a disabled control", said == "the tick box All rows, which is greyed out", said)
    found = [page_]
    def sight(s, first=False):
        x = {7: page_, 8: other}[s.hwnd]; return Fake(rows=x.rows, body=x.body, url="", title="", options={}, his=lambda r: False, steady=lambda: x, recent=lambda: x)
    P.eye.sight = sight
    P.eye.do = lambda s, r, look, step, window, n=0: (L.act(dict(do="click", id=r["id"]), window), setattr(P.eye, "outcome", f"Pressed {r['label']}."))[0]

    def go(text, window=page_, at=None):
        if at: m.at = at
        asked.clear(), did.clear(); step = P.quick(text, window)
        if not step: return "nothing"
        try: return P.serve(step, window) or P.outcome
        except Exception as e: return e
    check("a bare click before anything was moved is not ours", go("click") == "nothing")
    r = go("where is the mouse"); check("where: what lies under it", r == "The mouse is at the top left of the screen, on the button Save, in Shop.", r); check("nothing was pressed by that", not did and not asked)
    r = go("click"); check("and then click", did == [(7, "Save")] and r == "Pressed Save." and not asked, (r, did))
    yes[0] = False; r = go("click", at=(150, 215)); check("a risky button asks, and a no presses nothing", len(asked) == 1 and "Delete" in asked[0] and not did and isinstance(r, pilot.No), (r, asked, did))
    r = go("click", at=(150, 315)); check("so does plain text that a page uses as a button", len(asked) == 1 and "Pay now" in asked[0] and not did and isinstance(r, pilot.No), (r, asked, did))
    r = go("click", at=(700, 700)); check("a spot without words asks", len(asked) == 1 and "no words" in asked[0] and not did, (r, asked)); r = go("double click", at=(700, 700)); check("a double click there too", len(asked) == 1 and not did, (r, asked, did)); yes[0] = True
    r = go("click", at=(150, 315)); check("after a yes it is pressed right there", did == [("spot", 150, 315)], (r, did))
    r = go("click", at=(150, 415)); check("ordinary text asks nothing", did == [("spot", 150, 415)] and not asked, (r, asked)); r = go("click", at=(333, 515)); check("in a box exactly where the mouse is", did == [("spot", 333, 515)] and not asked, (r, asked, did))
    r = go("click", at=(150, 615)); check("greyed out is said", "greyed out" in str(r) and not did, r)
    r = go("double click", at=(150, 115)); check("a double click goes through the hand that asks", did == [dict(do="drag", act="double", at=1)], did); r = go("right click", at=(150, 415)); check("a right click at a point", did and did[0]["act"] == "right" and did[0]["at"] == [150, 415], did)
    yes[0] = False; r = go("click", at=(1150, 115)); check("another window: its own button is weighed, and it comes to the front", front == [8] and asked and "Send" in asked[0] and not did and L.window is other, (r, asked, did, front)); yes[0] = True
    # a menu that is open takes only the real mouse, after the same question
    h.approve = lambda what, item="": (asked.append(what), yes[0])[1]
    m.menu = "Copy"; r = go("click", at=(150, 115)); check("an entry of an open menu", m.pressed == [("left", (150, 115))] and not asked and r == "Pressed Copy.", (r, asked, m.pressed)); m.pressed.clear()
    m.menu, yes[0] = "Delete", False; r = go("click"); check("a risky one asks, and a no presses nothing", len(asked) == 1 and "Delete" in asked[0] and not m.pressed, (r, asked)); m.menu = ""; r = go("click"); check("so does one without words", len(asked) == 1 and not m.pressed, (r, asked)); yes[0] = True
    m.menu = "Delete"; h.approve = lambda what, item="": (setattr(m, "menu", "Copy"), True)[1]; r = go("click"); check("another entry there by the time of his yes: nothing is pressed", isinstance(r, Trouble) and not m.pressed, r); m.menu = None
    m.windows.insert(0, (9, 7, (100, 400, 300, 430))); r = go("click", at=(150, 415)); check("a place in something that popped up gets no press meant for the window under it", isinstance(r, Trouble) and not did, (r, did)); m.windows.pop(0)
    r = go("click", at=(1950, 1050)); check("no window there", isinstance(r, Trouble) and not did, r)
    shut = pointer.gaming.closed; pointer.gaming.closed = lambda *a, **k: pointer.gaming.GAME; r = go("click here", at=(150, 115)); w = go("where is the mouse"); check("never in a game, and nothing of it is read", "game" in str(r) and not did and "Save" not in w, (r, w)); pointer.gaming.closed = shut
    # dragging
    check("drop it is only his after drag from here", go("drop it here") == "nothing"); r = go("drag from here", at=(150, 415)); check("drag from here", "Nice weather today" in str(r) and not did, r); check("the brain knows", "Nice weather" in P.around())
    r = go("mouse left"); time.sleep(.05); check("a glide meanwhile", glide.on() and P.busy()); go("stop"); check("whose stop leaves the drag alone", not glide.on() and P.dragging())
    r = go("drop it here", at=(600, 700)); check("one drag, all at once, through the hand that asks", did == [{"do": "drag", "from": [150, 415], "to": [600, 700]}] and not P.dragging(), (r, did))
    go("drag from here", at=(150, 415)); page_.body[3]["label"] = "Something else"; r = go("drop it here", at=(600, 700)); check("what lay there changed: nothing is dragged", isinstance(r, Trouble) and not did, r)
    go("drag from here", at=(150, 415)); r = go("drop it here", at=(1150, 115)); check("into another window: said, not done", isinstance(r, Trouble) and not did, r)
    go("drag from here", at=(150, 415)); P.stop(); check("stop forgets the drag", not P.dragging())
    tried = []
    def first_no(step, window):
        tried.append(step)
        if not step.get("real"): raise pilot.Stop("nothing on the page moved. Some pages only listen to a real mouse")
    L.serve = first_no; go("drag from here", at=(150, 415)); go("drop it here", at=(600, 700)); check("a page that only listens to the real mouse: a second try, which asks for it", [bool(x.get("real")) for x in tried] == [False, True], tried); L.serve = lambda step, window: did.append(step)
    # a normal window: the mouse itself opens the menu, after the same questions
    order = []; h.addons["strokes"].gate = lambda window, at, how: order.append("weighed") or (at, None, Pen()); m.click = lambda button="left": order.append("pressed " + button)
    classic = Fake(at=dict(window_id=7, pid=1), rows={3: dict(role="Button", label="Save", frame=dict(x=100, y=100, w=100, h=30))}, app="calc.exe", title="Calc", painted=None, read=lambda: None); m.at = 150, 115; P.other(classic, 150, 115, "right"); check("a normal window: weighed first, then the right button", order == ["weighed", "pressed right"], order)
    order.clear(); classic.app = "WindowsTerminal.exe"
    try: P.other(classic, 150, 115, "right"); check("not in a terminal", False)
    except Trouble as e: check("not in a terminal", not order and "terminal" in str(e))
    # what has no name: a double or middle click and a drop say so, and strokes.py asks
    page_.body.append(row(7, "Button", "", (100, 700, 200, 730)))
    for how in ("double", "middle"): r = go(f"{how} click here", at=(150, 715)); check(f"a {how} click on a button without a name asks", did and "without a name" in did[0].get("careful", ""), did)
    r = go("double click here", at=(150, 115)); check("  on one with a name it leaves that to its name", did and "careful" not in did[0], did)
    go("drag from here", at=(150, 415)); r = go("drop it here", at=(150, 715)); check("so does a drop on one", did and "without a name" in did[0].get("careful", ""), (r, did))
    page_.body.pop(); page_.blind = True; go("drag from here", at=(150, 415)); r = go("drop it here", at=(600, 700)); check("and on a spot in a picture without words", did and "no words" in did[0].get("careful", ""), (r, did)); page_.blind = False
    # somebody who also clicks by resting the mouse
    told = []; h.addons["dwell"] = Fake(settle=lambda: told.append(m.at)); go("move the mouse right 200", at=(500, 500)); check("a resting mouse hears that a word has moved it", told == [(700, 500)], told); del h.addons["dwell"]
    # moving
    r = go("move the mouse right 200", at=(500, 500)); check("moved", m.at == (700, 500) and r == "Moved the mouse right.", (r, m.at)); go("a bit more"); check("a bit more", m.at == (725, 500), m.at); go("move the mouse to the top right corner"); check("the corner", m.at == (1909, 10), m.at)
    r = go("move the mouse to the middle of the window"); check("the middle of the window", m.at in ((500, 500), (499, 500), (500, 499)), m.at); r = go("move the mouse up half a screen", at=(500, 900)); check("half a screen", m.at == (500, 360), m.at)
    r = go("move the mouse left", at=(0, 500)); check("the edge is said", "edge" in str(r), r); r = go("move the mouse right 50 and click", at=(100, 115)); check("a move and a click", did == [(7, "Save")], (r, did, m.at))
    m.stuck = True; r = go("move the mouse left", at=(500, 500)); check("done is only said when it moved", isinstance(r, Trouble), r); m.stuck = False
    go("mouse right", at=(500, 500)); go("faster"); check("faster", glide.now.pace > glide.PACE); check("right there is no way to the right", P.quick("Right there.", page_) == dict(do="pointer", act="stop")); go("other way"); check("the other way", glide.now.way == (-1, 0)); r = go("click", at=None); check("a click ends the glide first", not glide.on())
    L.halted = True; go("mouse right", at=(500, 500)); check("stop just as it began", not glide.on()); L.halted = False
    go("mouse right", at=(500, 500)); P.close(); check("the end", not glide.on()); P.spoken -= 99; check("much later a bare click is not ours again", go("click") == "nothing")
    pointer.frame, digits.frame, digits.native.inside = kept


def the_app():
    names = list(hosting.ADDONS); check("the numbers come first, then the mouse", names[:2] == ["digits", "pointer"] and hosting.ADDONS["pointer"] == "Pointer", names[:3])


if __name__ == "__main__":
    for f in (the_words, the_places, the_glide, the_presses, the_app): f()
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
