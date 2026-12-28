"""Scrolling by an amount, sideways and in one part of a window.

    python lab/scrolls_test.py                            the words, which part is meant, and how far it goes, on stand-ins
    python lab/aside.py lab/scrolls_test.py window        on a practice page in Chrome: where it is, is told by the page itself
"""
from here import LAB, ROOT
import os, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import gaming, host as hosting, pilot, reflex, scrolls, undo
from pc import Trouble
bad, Fake = [], types.SimpleNamespace
PAGE = Fake(at=dict(window_id=1), app="chrome.exe", url="https://example.com"); APP = Fake(at=dict(window_id=2), app="explorer.exe")


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


WANT = {
    "Scroll down three pages.": dict(way="down", pages=3), "scroll 3 pages": dict(way="down", pages=3), "scroll up two screens please": dict(way="up", pages=2), "can you scroll down two more pages": dict(way="down", pages=2),
    "scroll half a page": dict(way="down", pages=.5), "scroll up half a page": dict(way="up", pages=.5), "scroll down a page and a half": dict(way="down", pages=1.5), "scroll up one and a half pages": dict(way="up", pages=1.5),
    "scroll up a lot": dict(way="up", pages=3), "scroll way down": dict(way="down", pages=3), "scroll down a lot further": dict(way="down", pages=3), "scroll down a bit": dict(way="down", bit=True), "scroll a little bit further down": dict(way="down", bit=True),
    "scroll down twice": dict(way="down", pages=2), "page down three times": dict(way="down", pages=3), "page up twice": dict(way="up", pages=2), "go down two pages": dict(way="down", pages=2), "scroll down five lines": dict(way="down", lines=5), "scroll down a few lines": dict(way="down", lines=3),
    "scroll right": dict(way="right"), "scroll to the right": dict(way="right"), "scroll left a bit": dict(way="left", bit=True), "scroll a bit to the left": dict(way="left", bit=True), "scroll sideways": dict(way="right"),
    "scroll all the way right": dict(way="right", far=True), "scroll all the way to the left": dict(way="left", far=True), "scroll to the far right": dict(way="right", far=True),
    "scroll the sidebar down": dict(way="down", part="sidebar"), "scroll down in the side bar": dict(way="down", part="sidebar"), "scroll the list up": dict(way="up", part="list"), "scroll the list on the left down": dict(way="down", part="list", side="left"),
    "scroll the left side": dict(way="down", side="left"), "scroll the right side up": dict(way="up", side="right"), "scroll down on the left": dict(way="down", side="left"), "scroll the right hand side down two pages": dict(way="down", side="right", pages=2),
    "scroll the reading list down": dict(way="down", part="list", name="reading"), "scroll the sidebar to the bottom": dict(way="down", part="sidebar", far=True), "scroll to the top of the list": dict(way="up", part="list", far=True), "scroll the table right": dict(way="right", part="table"),
    "scroll the list down until you see Kim Osei": dict(way="down", part="list", until="kim osei"), "scroll down until it says pricing": dict(way="down", until="pricing"), "scroll the chat up until you see the word invoice": dict(way="up", part="chat", until="invoice")}
# somebody else's, half a sentence, or only talk
ALIKE = ["scroll", "scroll down", "scroll up", "scroll down a page", "scroll to the top", "scroll all the way down", "scroll to the bottom of the page", "keep scrolling", "scroll until I say stop", "scroll down slowly", "scroll down until I tell you to stop", "stop scrolling",
         "scroll down to the", "scroll the", "scroll a", "scroll half", "scroll down three", "scroll down until you see", "scroll down until you see the", "scroll back", "scroll down and up", "scroll left right", "don't scroll down three pages", "why did you scroll down three pages",
         "I scrolled down three pages", "I had to scroll right to see it", "what happens when I scroll right", "scroll through the reasons why", "scroll down to the reviews", "scroll until you see a cat", "scroll down until something interesting comes", "scroll down three pages and read it to me",
         "scroll the left side of the argument", "go right", "go left a bit", "move left three words", "go down three lines", "go down", "page two", "go to page 3", "go back two pages", "turn the page", "left", "right", "a little more", "a bit more", "too far", "back up a bit",
         "back up my files", "again", "more", "the list is long", "three pages", "half a page", "write three pages", "scroll to the comments", "scroll down until you see the comments", "scroll lock", "scroll of truth", "the scroll bar on the right", "go up two floors", "page up", "scroll right to the point"]


def words_alone():
    s = scrolls.Scrolls(Fake(desktop=Fake(front=1))); strip = lambda x: x and {k: v for k, v in x.items() if k not in ("do", "more")}; q = lambda t, w=APP: strip(s.quick(t, w))
    for t, want in WANT.items():
        check(t, q(t) == want, q(t))
    for t in ALIKE: check("left alone: " + t, q(t) is None and q(t, PAGE) is None, q(t))
    check("words on a web page are looked for by surf.py", q("scroll down until you see Pricing", PAGE) is None and q("scroll down until you see Pricing") == dict(way="down", until="pricing"))
    check("a name may go on", s.quick("scroll the list", APP).get("more") and s.quick("scroll the list down until you see Kim", APP).get("more") and s.quick("scroll the list down", APP).get("more") and not s.quick("scroll the list down a bit", APP).get("more"))
    for t in ("scroll down", "scroll up a page", "scroll to the top"): check("a plain one stays with reflex.py: " + t, q(t) is None and reflex.shaped(t))
    # right after a scroll
    was = dict(way="down", part="sidebar", pages=2); after = lambda t, w=PAGE: strip(s.quick(t, w)); s.last = scrolls.Last(1, was, time.time())
    for t, want in {"a little more": dict(way="down", bit=True), "A bit more, please.": dict(way="down", bit=True), "a little further": dict(way="down", bit=True), "more": dict(way="down"), "some more": dict(way="down"), "a lot more": dict(way="down", pages=3), "again": dict(way="down", pages=2),
                    "back up a bit": dict(way="up", bit=True), "back up": dict(way="up", bit=True), "back a little": dict(way="up", bit=True), "go back a bit": dict(way="up", bit=True), "too far": dict(way="up", bit=True), "that's a bit too far": dict(way="up", bit=True), "up a bit": dict(way="up", bit=True),
                    "a little lower": dict(way="down", bit=True), "left a bit": dict(way="left", bit=True), "the other way": dict(way="up", pages=2)}.items(): check("after a scroll: " + t, after(t) == dict(want, part="sidebar"), after(t))
    for t in ("back", "go back", "left", "up", "a little more milk", "a bit more about Kim", "back up my files", "that is too far away", "no more", "again and again", "what more", "two more coffees", "back to work", "stop", "yes", "okay", "a little"): check("after a scroll, left alone: " + t, after(t) is None, after(t))
    check("in another window it means nothing", after("a little more", APP) is None); s.last = scrolls.Last(1, was, time.time() - 99); check("nor much later", after("a little more") is None)
    s.noted("scroll up", dict(steps=[dict(do="scroll", way="up", ms=1)])); check("it goes on from a plain scroll, too", after("a little more") == dict(way="up", bit=True), after("a little more"))
    s.noted("turn it up", dict(steps=[dict(do="pc", act="louder")])); check("after anything else it means nothing", after("a little more") is None)
    s.last = scrolls.Last(1, was, time.time()); s.noted("x", dict(steps=[dict(do="scrolls", way="down")])); check("its own is kept", s.last); s.noted("x", dict(steps=[])); check("and one that went wrong is not", s.last is None)
    check("the app has it, late: what others understand comes first", hosting.ADDONS["scrolls"] == "Scrolls" and list(hosting.ADDONS).index("scrolls") > list(hosting.ADDONS).index("surf"))
    check("it has no step that presses", s.DO == {"scrolls"} and not s.DO & pilot.ACTIONS)
    check("a scroll is no change that could be taken back", undo.QUIET.get("scrolls", 0) is None)


class Ask:
    """What Windows says of a part that scrolls: high and wide are how many screens there are of it."""
    def __init__(self, high=10, wide=1, stuck=False, loads=0): self.v = self.h = 0.0; self.high, self.wide, self.stuck, self.loads, self.sent = high, wide, stuck, loads, []
    CurrentVerticallyScrollable, CurrentHorizontallyScrollable = property(lambda s: s.high > 1), property(lambda s: s.wide > 1)
    CurrentVerticalViewSize, CurrentHorizontalViewSize = property(lambda s: 100 / s.high), property(lambda s: 100 / s.wide)
    CurrentVerticalScrollPercent, CurrentHorizontalScrollPercent = property(lambda s: s.v if s.high > 1 else -1), property(lambda s: s.h if s.wide > 1 else -1)
    def SetScrollPercent(self, h, v):
        self.sent.append((h, v)); assert all(x == -1 or 0 <= x <= 100 for x in (h, v))
        if self.stuck: return
        if h != -1: self.h = float(h)
        if v != -1:
            self.v = float(v)
            if v >= 100 and self.loads: self.loads -= 1; self.v, self.high = 100 * (self.high - 1) / (self.high + 1), self.high + 2
    def Scroll(self, h, v): self.sent.append(("by", h, v))
    down = property(lambda s: s.v / 100 * (s.high - 1))         # in screens
    right = property(lambda s: s.h / 100 * (s.wide - 1))


def part(box, ask=None, kind=50033, called="", doc=False): return scrolls.Part(box, None, ask, kind, called, doc)


class Pane(scrolls.Pane):
    """A window made of stand-ins. lines: what stands on which screen of the first part. slid: how far the wheel moved what cannot be asked."""
    def __init__(self, parts, lines=(), end=5, few=False):
        self.window, self.check, self.hwnd, self.whole, self.page, self.modern, self.painted = Fake(), lambda: None, 1, (0, 0, 1000, 800), None, True, False
        self.all, self.lines, self.end, self.slid, self.wheels, self.few = parts, lines, end, 0.0, [], few
    def parts(self, named): return self.all
    def rows(self, p):
        if self.few: return []
        at = p.ask.down if p.ask else self.slid
        return [(50020, f"row {n}", (0, round(800 * (n / 10 - at)), 100, round(800 * (n / 10 - at)) + 20)) for n in range(int(10 * at), int(10 * at) + 9)] + [(50020, t, (0, round(800 * (y - at)), 100, round(800 * (y - at)) + 20)) for y, t in self.lines if at <= y < at + 1] + [(50020, "Pricing", (0, 5, 100, 25))] * any(t == "Pricing" for _, t in self.lines)
    def wheel(self, p, way, much): self.wheels.append((p.box, way, much)); self.slid = max(0, min(self.end, self.slid + much * (1 if way in ("down", "right") else -1)))


def run(parts, step, window=None, **more):
    """One step from the add-on's own door. Gives what it says, or the trouble, and the stand-in."""
    pane, touched = Pane(parts, **more), []; real, scrolls.Pane = scrolls.Pane, lambda *a: pane; pane.touched = touched
    L = Fake(check=lambda: None, roll=Fake(stop=lambda: touched.append("roll")), touch=lambda r: touched.append(r)); s = scrolls.Scrolls(Fake(terppilot=L, desktop=Fake(front=1)))
    try: back = s.serve(dict(do="scrolls", **step), window or PAGE)
    except (Trouble, pilot.Unsure) as e: back = f"{type(e).__name__}: {e}"
    finally: scrolls.Pane = real
    return back, s.outcome, pane


def moves():
    gaming.wants["games"] = False; near = lambda a, b: abs(a - b) < .01; page = lambda **k: part((0, 0, 1000, 800), Ask(**k), 50030, doc=True)
    p = page(); back, said, _ = run([p], dict(way="down", pages=3)); check("three pages, each a little less than what shows", near(p.ask.down, 2.55) and back is None and said == "Scrolled down.", (p.ask.down, back, said))
    p = page(); run([p], dict(way="down", pages=.5)); check("half a page is half of it", near(p.ask.down, .5), p.ask.down); run([p], dict(way="down", bit=True)); check("a bit", near(p.ask.down, .8), p.ask.down); run([p], dict(way="up", bit=True)); check("and back", near(p.ask.down, .5), p.ask.down)
    p = page(); run([p], dict(way="down", lines=10)); check("ten lines", near(p.ask.down, .25), p.ask.down)
    p = page(high=2); back, *_ = run([p], dict(way="down", pages=5)); check("it ends before that, and says so", p.ask.v == 100 and back == "That is the bottom, after 2 pages.", back); back, *_ = run([p], dict(way="down")); check("at the end it says so", back == "This is already the bottom.", back)
    p = page(high=2, loads=2); back, *_ = run([p], dict(way="down", pages=4)); check("a page that loads more goes on", p.ask.down > 2.5 and back is None, (p.ask.down, back))
    p = page(wide=3); back, said, _ = run([p], dict(way="right")); check("sideways, and not down", near(p.ask.right, .85) and p.ask.v == 0 and said == "Scrolled right.", (p.ask.right, back)); run([p], dict(way="right", far=True)); check("all the way right", p.ask.h == 100); back, *_ = run([p], dict(way="right", far=True)); check("already there", back == "This is already the right edge.", back)
    class Chrome(Ask):             # it takes "leave that way alone" for "to its beginning"
        def SetScrollPercent(self, h, v): super().SetScrollPercent(max(h, 0), max(v, 0))
    p = page(wide=3); p.ask.__class__ = Chrome; p.ask.v = 40.0; run([p], dict(way="right")); one = p.ask.h, p.ask.v; run([p], dict(way="down")); check("in Chrome the other way stays where it is", one[0] > 0 and one[1] == 40 and p.ask.h == one[0] and p.ask.v > 40, (one, p.ask.h, p.ask.v))
    p, table = page(), part((250, 100, 990, 500), Ask(high=1, wide=4), 50036); run([p, table], dict(way="right")); check("sideways takes what goes sideways", table.ask.h > 0 and p.ask.sent == [], table.ask.sent)
    back, _, pane = run([page()], dict(way="right"), few=True); check("nothing goes sideways: it says so and turns nothing", back.startswith("Trouble: nothing here says") and not pane.wheels, back)
    def shell(): return page(), part((0, 60, 220, 800), Ask(), 50033, "Files Explorer"), part((230, 60, 760, 800), Ask(), 50008, "Reading list"), part((780, 60, 1000, 800), Ask(), 50033, "Notes")
    for step, n in ((dict(part="sidebar"), 1), (dict(side="left"), 1), (dict(side="right"), 3), (dict(part="sidebar", side="right"), 3), (dict(part="list"), 2), (dict(part="list", name="reading"), 2), (dict(part="panel", name="notes"), 3), ({}, 0)):
        ps = shell(); back, *_ = run(ps, dict(way="down", **step)); check(f"which part: {step}", [bool(x.ask.v) for x in ps] == [i == n for i in range(4)], ([x.ask.v for x in ps], back))
    back, *_ = run(shell(), dict(way="down", part="list", name="shopping")); check("a name that nothing has: the brain takes a look", back.startswith("Unsure"), back)
    back, *_ = run([page()], dict(way="down", part="table")); check("no table here", back == "Trouble: I see no table here that scrolls", back)
    ps = [page(), part((0, 60, 220, 800), Ask(high=1), 50033, "sidebar")]; back, *_ = run(ps, dict(way="down", part="sidebar")); check("a part that shows all it has", "nothing more to scroll" in back and not ps[0].ask.sent, back)
    ps = [page(high=1), part((0, 60, 220, 800), Ask(), 50033), part((2, 62, 218, 798), None, 50008, "Files")]; run(ps, dict(way="down", part="list")); check("a list in a box: the box scrolls", ps[1].ask.v > 0)
    ps = [page(high=1), part((0, 60, 220, 800), None, 50023, "Files")]; back, said, pane = run(ps, dict(way="down", part="tree", pages=2)); check("a list that cannot be asked gets the wheel, over itself", back is None and [x[0] for x in pane.wheels] == [(0, 60, 220, 800)] * 2 and near(pane.slid, 1.7), (back, pane.wheels))
    back, _, pane = run([page(high=1)], dict(way="down", side="left")); check("nobody tells of a left side: the wheel, over that side", back is None and pane.wheels[0][0] == (0, 0, 200, 800), (back, pane.wheels))
    back, _, pane = run([page(high=1)], dict(way="down", pages=9), end=1); check("the wheel stops where nothing moves any more", back.startswith("That is the bottom") and len(pane.wheels) < 5, (back, len(pane.wheels))); back, *_ = run([page(high=1)], dict(way="up")); check("and cannot go up from the top", back == "It does not scroll any further up.", back)
    back, _, pane = run([page(high=1)], dict(way="down"), few=True); check("nobody can tell whether it moved: it does not say done", back.startswith("Trouble: I turned the wheel"), back)
    p = page(stuck=True); back, _, pane = run([p], dict(way="down")); check("one that says it scrolls and does not when asked gets the wheel", ("by", 2, 3) in p.ask.sent and pane.wheels, p.ask.sent)
    # until
    lines = [(6.3, "Pricing"), (9, "The end")]; p = page(); back, said, pane = run([p], dict(way="down", until="pricing"), lines=lines); check("until it says so, past the bar with the same word that stays", back is None and said == "Found Pricing." and 5.3 < p.ask.down < 6.3 and pane.touched[-1]["at"][1] > 25, (back, said, p.ask.down))
    p = page(); back, *_ = run([p], dict(way="down", until="refunds"), lines=lines); check("not there: said, and back to where he was", "did not see 'refunds', so I went back" in back and p.ask.v == 0, (back, p.ask.v))
    p = page(); back, *_ = run([p], dict(way="down", until="refund"), lines=[(.9, "Refund")]); check("the one that stood there already and only slides is not taken for a new one", "only where we were" in back and p.ask.v == 0, back)
    # who is left alone
    back, *_ = run([page()], dict(way="down"), Fake(at=dict(window_id=1), term=object())); check("a terminal: its program would take the wheel for arrow keys", back.startswith("Unsure"), back)
    real, gaming.closed = gaming.closed, lambda *a, **k: gaming.GAME; p = page(); back, *_ = run([p], dict(way="down")); gaming.closed = real; check("a game or a private window is not touched", gaming.GAME in back and not p.ask.sent, back)
    p = page(); n = []; stop = lambda: n.append(1) or (_ for _ in ()).throw(pilot.Halt()) if len(n) > 1 else n.append(1); pane = Pane([p]); pane.check = stop
    try: pane.many(p, "down", 9); check("stop ends it", False)
    except pilot.Halt: check("stop ends it between two pages", 0 < p.ask.down < 3, p.ask.down)
    check("each scroll ends the one that goes by itself", "roll" in run([page()], dict(way="down"))[2].touched)


def whole_way():
    """Through the program itself: no model, a plain answer, and nothing asked."""
    p, asked = part((0, 0, 1000, 800), Ask(high=2), 50030, doc=True), []; pane = Pane([p]); real, scrolls.Pane = scrolls.Pane, lambda *a: pane
    L = pilot.TerpPilot(None, Fake(ask=lambda *a, **k: 1 / 0), lambda *a, **k: asked.append(a)); desk = Fake(front=1, seen={}, elsewhere=lambda *a, **k: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", rolling=lambda: False)
    s = scrolls.Scrolls(Fake(terppilot=L, desktop=desk)); L.host = Fake(quick=s.quick, owner=lambda do: s if do == "scrolls" else None, stop=lambda *a, **k: None, around=lambda: "", addons={}, draw=None)
    window = Fake(at=dict(window_id=1), app="notepad.exe", title="x", rows={}, body=[], blind=False, read=lambda: window)
    def say(text): r = L.run(text, window, 3, desk, quick=True) or dict(status="to the brain", say=""); s.noted(text, r); return r["status"], r["say"], p.ask.down
    try:
        r = say("scroll half a page"); check("done, in his words", r == ("done", "Scrolled down.", .5), r); r = say("a little more"); check("and a little more", r[0] == "done" and abs(r[2] - .8) < .01, r)
        r = say("scroll down three pages"); check("the end is told", r[:2] == ("done", "That is the bottom, after 1 page."), r); check("nobody was asked anything", not asked, asked)
        real_closed, gaming.closed = gaming.closed, lambda *a, **k: gaming.GAME; r = say("scroll up a lot"); gaming.closed = real_closed; check("in a game: a plain no", r[2] == 1 and "game" in r[1] and "press" in r[1], r)
    finally: scrolls.Pane = real


def wheel():
    """The message itself, with nothing sent."""
    sent, real = [], scrolls.u; pane = Pane([]); pane.modern = True
    scrolls.u = Fake(GetAsyncKeyState=lambda k: 0, GetDpiForWindow=lambda h: 96, WindowFromPoint=Fake(), GetAncestor=Fake(), PostMessageW=lambda h, m, a, b: sent.append((m, a, b)) or 1); scrolls.u.WindowFromPoint = type("F", (), {"__call__": lambda s, p: 1})(); scrolls.u.GetAncestor = type("F", (), {"__call__": lambda s, h, k: 1})()
    try:
        for way, message, sign in (("down", 0x20A, -1), ("up", 0x20A, 1), ("right", 0x20E, 1), ("left", 0x20E, -1)):
            sent.clear(); scrolls.Pane.wheel(pane, part((0, 0, 1000, 800)), way, .5); m, a, b = sent[0]; n = a >> 16; n -= 65536 * (n > 32767); check(f"the wheel goes {way}", (m, n) == (message, sign * round(.5 * (1000 if way in ("left", "right") else 800) * 1.2)) and a & 0xFFFF == 0 and b & 0xFFFF == 500, (hex(m), n))
        pane.rows = lambda p: [(50003, "Size", (400, 300, 600, 500))]; x, y = pane.spot(part((0, 0, 1000, 800))); check("not over a drop-down, which it would change", not (400 <= x <= 600 and 300 <= y <= 500), (x, y))
        pane.rows = lambda p: [(50016, "Amount", (0, 0, 1000, 800))]
        try: pane.spot(part((0, 0, 1000, 800))); check("nowhere else to turn it", False)
        except Trouble: check("nowhere else to turn it: then not at all", True)
        pane.rows = lambda p: []; scrolls.u.PostMessageW = lambda *a: 0
        try: scrolls.Pane.wheel(pane, part((0, 0, 1000, 800)), "down", 1); check("Windows says no", False)
        except Trouble as e: check("Windows says no: it is told", "does not let me" in str(e))
    finally: scrolls.u = real


def window():
    from hands import Hands
    import pages as lab
    h = Hands("scrolls"); site = lab.Site(h); L = Fake(check=lambda: None, roll=Fake(stop=lambda: None), touch=lambda r: None); s = scrolls.Scrolls(Fake(terppilot=L, desktop=Fake(front=site.hwnd)))
    at = lambda: site.js("[document.querySelector('nav').scrollTop, document.querySelector('main').scrollTop, document.querySelector('main').scrollLeft].map(Math.round)")
    def go(text):
        g = site_page(); step = s.quick(text, g); t = time.perf_counter()
        try: back = s.serve(step, g) if step else "nothing"
        except (Trouble, pilot.Unsure) as e: back = f"{type(e).__name__}: {e}"
        time.sleep(.3); return at(), back, s.outcome, round(1000 * (time.perf_counter() - t - .3))
    try:
        g = site.show("scrolls.html"); site_page = lambda: g; high = site.js("document.querySelector('main').clientHeight")
        a = go("scroll down two pages"); check("two pages of the main part", a[0][0] == 0 and 1.4 * high < a[0][1] < 1.9 * high, a); a = go("back up a bit"); check("back up a bit", 1.1 * high < a[0][1] < 1.6 * high, a)
        was = a[0][1]; a = go("scroll the sidebar down"); check("only the sidebar", a[0][0] > 100 and a[0][1] == was, a); b = go("a little more"); check("a little more of the sidebar", b[0][0] > a[0][0] and b[0][1] == was, b)
        a = go("scroll right"); check("sideways", a[0][2] > 100 and abs(a[0][1] - was) < 3, a); right = a[0][2]; b = go("scroll down two pages"); check("down again, and it stays as far to the right", b[0][1] > was + 20 and abs(b[0][2] - right) < 3, b); go("scroll all the way left"); a = go("scroll left"); check("the left edge", a[0][2] == 0 and "already" in str(a[1]), a)
        go("scroll up a lot"); a = go("scroll down until it says pricing"); there = site.js("(() => { const r = document.querySelector('h2').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight })()"); check("until the heading shows", there and "Found" in a[2], a)
        a = go("scroll the sidebar down until you see shelf 100"); check("a row further down", "Found" in a[2], a)
    finally: lab.lc.stop(); h.close()


if __name__ == "__main__":
    window() if sys.argv[1:2] == ["window"] else (words_alone(), moves(), whole_way(), wheel())
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
