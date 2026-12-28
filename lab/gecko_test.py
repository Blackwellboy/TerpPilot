"""Browsers that are not Chrome or Edge: what they are called, what their windows are made of, and Firefox, which describes itself in its own way.

    python lab/gecko_test.py                        names and window trees, without a window
    python lab/aside.py lab/gecko_test.py window    a stand-in for Firefox (gecko_stand.cs): Windows' own accessibility, real window messages, the real planner
The real browsers are tried by the part "browsers" of lab/real_test.py, on a machine of GitHub's.
"""
import contextlib, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import desktop, dictate, gaming, gecko, pilot, native, page, pickers, privacy, reflex, sent, system, words
bad = []


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:700]), flush=True); ok or bad.append(name)


@contextlib.contextmanager
def quickly(module):
    """These stand-ins change only when asked. Let the waits run on the module's own clock."""
    ahead = 0
    def sleep(seconds):
        nonlocal ahead
        ahead += seconds
    was, module.time = module.time, Fake(sleep=sleep, perf_counter=lambda: time.perf_counter() + ahead)
    try: yield
    finally: module.time = was


# ---- names -----------------------------------------------------------------------
@quickly(system)
def names():
    for tail in (" - Google Chrome", " - Google Chrome for Testing", " - Brave", " - Vivaldi", " - Opera", " - Chromium", " - Personal - Microsoft\u200b Edge", " and 3 more pages - Work - Microsoft\u200b Edge", " \u2014 Mozilla Firefox",
                 " \u2014 Mozilla Firefox Private Browsing", " \u2014 Zen Browser", " \u2014 LibreWolf", " \u2014 Waterfox"):
        check(f"the page's own name is left: {tail}", words.site("Chase - Accounts" + tail) == "Chase - Accounts", words.site("Chase - Accounts" + tail))
    for title in ("How Firefox works", "Opera - Wikipedia", "Song - YouTube", "Brave New World", "Mozilla Firefox", "Notes - Notepad"): check(f"nothing is taken from {title!r}", words.site(title) == title, words.site(title))
    check("the title of a page is not cut for the sake of Edge", words.site("Song - YouTube - Microsoft\u200b Edge") == "Song - YouTube")
    for app in ("firefox.exe", "zen.exe", "librewolf.exe", "chromium.exe", "vivaldi.exe", "opera.exe"): check(f"{app} is a browser, and no game when a video fills the screen", app in reflex.BROWSERS and gaming.TOOLS.fullmatch(app[:-4]))
    for url in ("about:logins", "about:logins?filter=x", "vivaldi://settings/passwords", "opera://settings/passwords", "chrome://password-manager/passwords"): check(f"saved passwords are left alone: {url}", privacy.Names().hides("", "", url) == "a password manager")
    check("a page about logins is none of these", not privacy.Names().hides("", "about:logins explained", "https://example.com/about:logins"))
    for title in ("News \u2014 Mozilla Firefox Private Browsing", "News \u2014 Zen Browser Private Browsing", "News - Google Chrome (Incognito)"): check(f"music opens no tab in {title!r}", sent.WORDS.search(title))
    check("but in a usual one it does", not sent.WORDS.search("Private lessons \u2014 Mozilla Firefox") and not sent.WORDS.search("News - Brave"))
    for open_, want in ((["code", "brave", "chrome"], "brave"), (["firefox"], "firefox"), (["notepad"], "chrome")): check(f"\"my browser\" with {open_} open is {want}", system.meant("my browser", open_) == want)
    S = system.System.__new__(system.System); ran, was = [], (system.tidy.openers, system.starts, system.os.startfile); system.tidy.openers = lambda p: [(n, lambda n=n: ran.append(n)) for n in ("Google Chrome", "Microsoft Edge", "Brave Browser", "Firefox")]
    system.starts = lambda p: False
    try:
        for exe, want in (("firefox.exe", "Firefox"), ("msedge.exe", "Microsoft Edge"), ("brave.exe", "Brave Browser"), ("notepad.exe", "Google Chrome")):
            S.windows = lambda: [(1, 1, exe, "x")]; ran.clear()
            try: S.open("C:/nothing/a.pdf", "my browser")
            except Exception as e: ran.append(repr(e)) if not ran else None
            check(f"a file \"in my browser\" with {exe} open goes to {want}", ran == [want], ran)
    finally: system.tidy.openers, system.starts, system.os.startfile = was
    check("and Chrome said by name is Chrome", system.meant("google chrome", ["brave", "chrome"]) == "chrome")


# ---- did the address come up, in a browser that does not tell its tabs --------------
def filling():
    """What the real one did on 24 December 2026: the parts of a fresh page were named at once, and their places came one after the other within half a second, unannounced."""
    row = lambda i, at: dict(id=i, role="Text", label=f"Line {i}", value="", focused=False, selected=None, at=at)
    here = (0, 0, 9, 9); looks = []
    def reads(steps):
        P, left = page.Page.__new__(page.Page), list(steps); P.at, P.tabs, P.asks, P.doc, P.canvas, P.title, P.url, P.begun, P.blind = dict(window_id=77), [dict(id=1, selected=True)], "", 1, False, "News", "https://n.test/", (0,), False; P.keep = lambda _: None
        def steady(): body = left.pop(0) if len(left) > 1 else left[0]; looks.append(1); P.unplaced = sum(r["at"] == (0, 0, 0, 0) for r in body); P.body = page.tidy(body)
        P.steady = steady; page.Known.of(77).since = time.perf_counter(); return P
    was = page.gecko.ours, page.u.IsWindow, page.native.kind; page.gecko.ours, page.u.IsWindow, page.native.kind = lambda _: True, lambda _: 1, lambda _: "MozillaWindowClass"; page.Known.windows.pop(77, None)
    try:
        nowhere = (0, 0, 0, 0); P = reads([[row(1, nowhere), row(2, nowhere)] + [row(i, here) for i in range(3, 9)], [row(1, nowhere)] + [row(i, here) for i in range(2, 9)], [row(i, here) for i in range(1, 9)]])
        t = time.perf_counter(); P.read(); check("a page that is still being filled: the headline is waited for", [r["id"] for r in P.body] == list(range(1, 9)) and time.perf_counter() - t < .5, [r["id"] for r in P.body])
        P = reads([[row(1, nowhere)] + [row(i, here) for i in range(2, 9)]]); t = time.perf_counter(); P.read(); first = time.perf_counter() - t; t = time.perf_counter(); P.read()
        check("  a part that never gets a place is waited for once, not each time", 1.4 < first < 2.2 and time.perf_counter() - t < .1, (first, time.perf_counter() - t))
    finally: page.gecko.ours, page.u.IsWindow, page.native.kind = was; page.Known.windows.pop(77, None)


def came():
    from urllib.parse import urlsplit
    came, want = desktop.Desktop.came, urlsplit("https://news.example.com/a")
    check("Vivaldi: his site is there now", came(want, "News - Vivaldi", "https://www.example.com/", ("Mail - Vivaldi", "https://mail.test/")))
    check("  another site came up, that is not it", not came(want, "Ads - Vivaldi", "https://ads.test/", ("Mail - Vivaldi", "https://mail.test/")))
    check("  it showed that already, so nothing new came", not came(want, "News - Vivaldi", "https://news.example.com/a", ("News - Vivaldi", "https://news.example.com/a")))
    check("  its page is not told yet", not came(want, "News - Vivaldi", "", ("Mail - Vivaldi", "https://mail.test/")))
    check("an older Firefox: a page with another name came up", came(want, "News \u2014 Mozilla Firefox", None, ("Mail \u2014 Mozilla Firefox", None)) and came(want, "News \u2014 Mozilla Firefox", None, None))
    check("  still the same one, or only an empty window", not came(want, "Mail \u2014 Mozilla Firefox", None, ("Mail \u2014 Mozilla Firefox", None)) and not came(want, "Mozilla Firefox", None, None))

    class Desk(desktop.Desktop):
        """Vivaldi as it shows itself: no tab is told, only the page. go() is the real one."""
        def __init__(self): self.title, self.url, self.front, self.opened = "Mail - Vivaldi", "https://mail.test/", None, []; self.opener = self.open_
        def open_(self, url): self.opened.append(url); self.title, self.url = "News - Vivaldi", url
        def windows(self): return [dict(window_id=7, pid=7, app_name="vivaldi.exe", title=self.title, minimized=False)]
        def front_of(self, x): d = self; m = Fake(url="", body=[1, 2], app="vivaldi.exe", visit=1, failed=False); m.read = lambda: setattr(m, "url", d.url) or m; m.settle = lambda _: m; return m
    was = page.tabs, page.address, page.modern; d = Desk(); page.tabs, page.address, page.modern = lambda _: [], lambda _: d.url, lambda _: True; t = time.perf_counter()
    try: got = d.go("https://news.example.com/a")
    except pilot.Stop as e: got = Fake(url=str(e))
    finally: page.tabs, page.address, page.modern = was
    class Two(Desk):
        """Chrome with tabs, and a site opened as an app beside it, whose title changes in the meantime. The new tab counts, not the app."""
        def windows(self): return [dict(window_id=8, pid=8, app_name="chrome.exe", title="Song two" if self.opened else "Song one", minimized=False), dict(window_id=7, pid=7, app_name="chrome.exe", title=self.title, minimized=False)]
        def front_of(self, x): self.front = x["window_id"]; return Desk.front_of(self, x)
    e, tab = Two(), lambda i: dict(id=i, label="t", selected=True); page.tabs, page.address, page.modern = lambda h: [tab(1)] + [tab(2)] * bool(e.opened) if h == 7 else [], lambda _: "https://music.example.com/", lambda _: True
    try: e.go("https://news.example.com/a")
    except pilot.Stop as x: e.front = str(x)
    finally: page.tabs, page.address, page.modern = was
    check("an app window whose song changes is not taken for the new tab", e.front == 7, e.front)
    check("\"go to\" ends when the page is there, and it was opened once", got.url == "https://news.example.com/a" and len(d.opened) == 1 and time.perf_counter() - t < 3, (got.url, d.opened, time.perf_counter() - t))


# ---- an app made from Chrome that is still drawing itself, such as VS Code ------------
def patience():
    was = native.u.IsWindow, page.u.IsWindow; page.u.IsWindow = lambda _: 1
    def read(times, why):
        P, n, t = page.Page.__new__(page.Page), [], time.perf_counter(); P.at = dict(window_id=5); P.once = lambda: P if len(n) >= times else n.append(1) or (_ for _ in ()).throw(pilot.Stop(why))
        try: return P.steady() is P, len(n), time.perf_counter() - t
        except pilot.Stop: return False, len(n), time.perf_counter() - t
    try:
        gone = f"cannot read the window ({page.GONE})"; got = read(9, gone); check("parts that go away while they are read: it is asked again until it holds still", got[0], got)
        got = read(999, gone); check("  but not for ever", not got[0] and 2 < got[2] < 3.5, got); got = read(999, "cannot read the window (0x80004005)"); check("  and another fault is told soon", not got[0] and got[1] == 4, got)
    finally: page.u.IsWindow = was[1]


def first():
    """Firefox answers only once somebody has asked: the first look at one that has just started must not take it for a program without a description."""
    was = page.client, native.kind, privacy.program, page.u.GetWindowThreadProcessId; n = []
    page.client = lambda: Fake(ElementFromHandle=lambda _: Fake(GetCurrentPropertyValue=lambda p: who if p == gecko.WHO else n.append(1) or ("Gecko" if len(n) > late else "")))
    native.kind, privacy.program, page.u.GetWindowThreadProcessId = lambda _: gecko.KIND, lambda _: name, lambda *_: 1
    try:
        name, late, who = "firefox.exe", 4, "[pid:1,providerId:0x0 Main(parent link):Unidentified Provider (unmanaged:xul.dll)]"; t = time.perf_counter(); check("a Firefox that has just started is waited for", gecko.ours(71) and time.perf_counter() - t < 1, n); check("  and it is known from then on", gecko.ours(71) and len(n) == 5, n)
        late = 10 ** 6; t = time.perf_counter(); old = gecko.ours(72), time.perf_counter() - t; t = time.perf_counter(); check("  one that never says it is waited for once", not old[0] and 1.3 < old[1] < 2.2 and not gecko.ours(72) and time.perf_counter() - t < .1, old)
        late, who = 0, "[pid:1,providerId:0x0 Main:Microsoft: MSAA Proxy (unmanaged:uiautomationcore.dll)]"; check("  nor one for which Windows answers in its place, though it is called the same then", not gecko.ours(74))
        desk = desktop.Desktop.__new__(desktop.Desktop); desk.hands = desk.memory = desk.eyes = None
        target = dict(window_id=74, pid=0, app_name=name)
        before, miss = len(n), gecko.known[74, 0]
        check("  selecting an old Firefox probes once without prolonging the miss", type(desk.at(target)) is pilot.Window and len(n) == before + 1 and gecko.known[74, 0] == miss)
        who = "(unmanaged:xul.dll)"
        check("  passive looks still reuse that miss", not gecko.ours(74) and len(n) == before + 1)
        check("  the provider woke up before the job: use a page at once", isinstance(desk.at(target), page.Page) and gecko.ours(74) and len(n) == before + 2)
        name = "thunderbird.exe"; t = time.perf_counter(); check("  and Thunderbird not at all", not gecko.ours(73) and time.perf_counter() - t < .1)
    finally: (page.client, native.kind, privacy.program, page.u.GetWindowThreadProcessId) = was; gecko.known.clear()


def ways():
    """Back, forward and loading again: Vivaldi does not listen to the message that the others take."""
    was = page.u.PostMessageW; got = []; page.u.PostMessageW = lambda h, m, a, x: got.append((m, x >> 16)) or 1
    try:
        for cls, want in (("tab-wrapper active", ["alt+left", "ctrl+r"]), ("Tab", [(0x319, 1), (0x319, 3)])):
            P = page.Page.__new__(page.Page); got.clear(); P.at, P.tabs, P.url, P.title, P.body, P.asks, P.doc = dict(window_id=5), [dict(el=El(50019, cls=cls))], "https://news.test/", "News", [], "", 1; P.steady = lambda: P; P.stir = P.loading = P.coming = lambda: False
            P.chord = lambda keys: (got.append(keys), setattr(P, "url", "https://mail.test/")); real = page.u.PostMessageW; page.u.PostMessageW = lambda *a: (real(*a), setattr(P, "url", "https://mail.test/")); P.travel("back"); P.travel("reload"); page.u.PostMessageW = real
            check(f"back and loading again where a tab is a {cls.split()[0]!r}", got == want, got)
    finally: page.u.PostMessageW = was


# ---- window trees that are not Chrome's ----------------------------------------------
class Null:
    """What Windows gives when there is no such part: an empty pointer, and that is not None."""
    def __bool__(self): return False
    def __getattr__(self, name): raise ValueError("NULL COM pointer access")


class El:
    """A part of a window, as page.py asks for it."""
    CurrentBoundingRectangle = Fake(left=0, top=0, right=9, bottom=9)
    def __init__(self, kind, name="", kids=(), url="", cls="", id="", off=False):
        self.CurrentControlType, self.CurrentName, self.kids, self.url, self.CurrentClassName, self.id, self.off, self.up, self.CurrentHasKeyboardFocus = kind, name, list(kids), url, cls, id, off, None, False
        for k in kids: k.up = self
    def GetCurrentPropertyValue(self, p): return self.url
    def every(self): return [x for k in self.kids for x in (k, *k.every())]
    def FindAll(self, how, rule): hits = [x for x in (self.kids if how == 2 else self.every()) if rule(x)]; return Fake(Length=len(hits), GetElement=hits.__getitem__)
    def FindFirst(self, how, rule): return next((x for x in self.every() if rule(x)), Null())
    def FindAllBuildCache(self, how, rule, _): return self.FindAll(how, rule)


@quickly(page)
def adding():
    """While he is in another window of the same Firefox no key can be sent, so a box gets its whole text anew. What has a link in it would lose that, and is left alone."""
    walk = Fake(GetFirstChildElement=lambda e: (e.kids + [Null()])[0], GetNextSiblingElement=lambda e: (e.up.kids[e.up.kids.index(e) + 1:] + [Null()])[0] if e.up else Null())
    was = page.gecko.ours, page.client, gecko.elsewhere, gecko.wake; page.gecko.ours, page.client, gecko.wake = lambda _: True, lambda: Fake(RawViewWalker=walk), lambda _: not apart
    text, link = lambda t="Hi Tom": El(50020, t), lambda: El(50005, "this", [El(50020, "this")])
    try:
        for what, apart, kids, had, lines, more, want, *lost in (
                ("a link in it, and the first press is lost", False, [text(), link()], "Hi Tom\nsee this", True, "see you", ["tap", "tap", "ctrl+end", "\nsee you"], 1), ("a link in it, and it never gets the cursor", False, [text(), link()], "Hi Tom\nsee this", True, "see you", ["tap", "tap", "'Message' did not take the cursor, so nothing was typed"], 9),
                ("one line, and it never gets the cursor", False, [text()], "Hi Tom", False, "see you", ["tap", "tap", "anew Hi Tom see you"], 9), ("the same words stood there before, and he changes the beginning", False, [text(), link()], "see you Tom", True, "see you", ["tap", "ctrl+end", "\nsee you", "the box shows 'Dear Tom see you' at its end, not what was typed"], 0, "Dear Tom see you"),
                ("a link in it", False, [text(), link()], "Hi Tom\nsee this", True, "see you", ["tap", "ctrl+end", "\nsee you"]), ("the same, while he is in another window of Firefox", True, [text(), link()], "Hi Tom\nsee this", True, "see you", ["Stop"]),
                ("one line", False, [text()], "Hi Tom", False, "see you", ["tap", "ctrl+end", " see you"]), ("one line, while he is in another window", True, [text()], "Hi Tom", False, "see you", ["anew Hi Tom see you"]),
                ("a letter that counts as two when small and large are the same", False, [text()], "Gro\u00dfe Stra\u00dfe 5", False, "Berlin", ["tap", "ctrl+end", " Berlin"]), ("lines, while he is in another window", True, [text()], "Hi Tom", True, "see you", ["anew Hi Tom\nsee you"]), ("nothing in it, while he is in another window", True, [], "", False, "see you", ["anew see you"])):
            gecko.elsewhere = lambda _: apart; did, now, P = [], [had], page.Page.__new__(page.Page); P.at = dict(window_id=5)
            P.value_of, P.pictures, P.lines, P.reach, P.tap, P.chord, P.set = lambda r: now[-1], lambda r: 0, lambda r: lines, lambda r: (1, 1), lambda *_: did.append("tap"), did.append, lambda r, v: did.append("anew " + v)
            P.put, P.body, P.writes_in, P.took_cursor = P.set, [], lambda: None, lambda *_: did.count("tap") > (lost + [0])[0]
            P.lands, P.cursor_in, P.letters = lambda *_: True, lambda *_: True, lambda r, mine, v, many, *_: (did.append(v), now.append(lost[1] if lost[1:] else now[-1] + v), len(v))[2]
            try: P.add(dict(id=1, role="Edit", label="Message", plain=False, at=(0, 0, 400, 20), el=El(50004, "Message", kids, had)), more)
            except pilot.Stop as e: did.append("Stop" if "another window of Firefox" in str(e) else str(e))
            check(f"words added to a box: {what}", did == want, did)
    finally: page.gecko.ours, page.client, gecko.elsewhere, gecko.wake = was


@quickly(page)
def opened_by_it():
    """A press can open a calendar or a list of places over the box, and Firefox can be slow to say that the box has the cursor. The second press is only for a box that still lies there as it did before."""
    was = page.gecko.ours, gecko.wake; page.gecko.ours = gecko.wake = lambda _: True
    try:
        for what, seen, takes, want in (("nothing lies over it", [True, True], 0, 2), ("the first one opened something over it", [True, False], 0, 1), ("something always lay over it", [False, False], 0, 2), ("a list lay over it, and now it is another one", ["a list", "a calendar"], 0, 1),
                                        ("nothing says what lies there", [None, None], 0, 1), ("it takes the cursor at once", [True, True], 1, 1), ("it takes the cursor at the second", [True, True], 2, 2)):
            P, taps, looks = page.Page.__new__(page.Page), [], iter(seen); P.at, P.body, P.reach, P.writes_in, P.tap = dict(window_id=5), [], lambda r: (1, 1), lambda: None, lambda *_: taps.append(1); P.took_cursor = lambda *_: takes and len(taps) >= takes
            def lands(*_):
                if (x := next(looks)) is None: raise ValueError("nothing there")
                return x
            P.lands = lands; got = P.aim(dict(id=1, el=El(50004, "Day"))); check(f"a box is pressed on, and {what}: {want} press{'es' * (want > 1)}", len(taps) == want and bool(got) == bool(takes), (taps, got))
        for role, want in ((43, 1), (42, 2)):   # what lies there now is as large as the box
            P, taps = page.Page.__new__(page.Page), []; P.at, P.body, P.reach, P.writes_in, P.took_cursor = dict(window_id=5), [], lambda r: (1, 1), lambda: None, lambda *_: False; P.meets = 42
            P.tap = lambda *_: (taps.append(1), setattr(P, "meets", role)); P.lands = lambda *_: True; P.aim(dict(id=1, el=El(50004, "Day"))); check(f"  a {'button' if role == 43 else 'box'} lies in its place now: {want} press{'es' * (want > 1)}", len(taps) == want, taps)
    finally: page.gecko.ours, gecko.wake = was


@quickly(page)
def lost():
    """A press that Firefox lost: the cursor is still in the letter he was writing. Not a word may go in there, whatever box was meant, and wherever the two lie on the screen."""
    was = page.gecko.ours, page.client, gecko.elsewhere, gecko.wake, gecko.active, page.knobs.page_put, page.knobs.mixed, page.field; page.field = lambda _: None
    up = lambda e: e.up; page.client = lambda: Fake(RawViewWalker=Fake(GetParentElement=up), CompareElements=lambda a, b: a is b, CreatePropertyCondition=lambda p, v: lambda e: e.CurrentHasKeyboardFocus)
    page.gecko.ours = gecko.wake = gecko.active = lambda _: True; gecko.elsewhere = lambda _: False; page.knobs.page_put, marked = lambda *_: False, []
    class Box(El):
        def __init__(self, name, n, text, inner=()): super().__init__(50004, name, inner); self.n, self.text, self.CurrentBoundingRectangle, self.CurrentFrameworkId = n, text, Fake(left=0, top=0, right=300, bottom=80), "Gecko"
        def GetRuntimeId(self): return self.n,
        def GetCurrentPattern(self, _): return Fake(QueryInterface=lambda _: Fake(DocumentRange=Fake(Select=lambda: marked.append(1))))
    try:
        for misses, leaves in ((0, False), (1, False), (9, False), (0, True)):
            for links in (False, True):
                for way in ("add", "set", "add while it is written", "set while it is written"):
                    want, draft = Box("Message", 1, "Hi Tom", [inner := Box("inside", 3, "")]), Box("Draft", 2, "Dear Ada"); draft.CurrentHasKeyboardFocus = True; page.knobs.mixed = lambda el: links
                    P = page.Page.__new__(page.Page); P.at, P.options, P.app, P.spaced, P.url, P.title, P.asks, P.doc = dict(window_id=5), {}, "firefox.exe", False, "https://mail.test/", "Mail", "", El(50030, kids=[want, draft]); taps, sent, marked = [], [], []
                    row = lambda e: dict(id=P.known_page.number((e.n,)), role="Edit", label=e.CurrentName, hint="", value=e.text, plain=False, is_password=False, web=True, focused=False, at=(0, 0, 300, 80), el=e); R = row(want); P.body = [R, row(draft)]
                    holder = lambda: next((e for e in (want, inner, draft) if e.CurrentHasKeyboardFocus), None)
                    def tap(*_):
                        taps.append(1)
                        if len(taps) > misses: draft.CurrentHasKeyboardFocus, (want if "written" in way else inner).CurrentHasKeyboardFocus = False, True         # the page gives it to a part of the box
                    def write(v, many, *_, **more):
                        e = holder(); e = want if e is inner else e; e.text = ("" if marked else e.text) + v; marked.clear(); sent.append(e.n)
                        if leaves and len(sent) == 1 + ("add" in way): want.CurrentHasKeyboardFocus = inner.CurrentHasKeyboardFocus = False; draft.CurrentHasKeyboardFocus = True           # he clicks into his letter now
                    P.lands = lambda *_: True
                    P.value_of, P.pictures, P.lines, P.reach, P.point, P.tap, P.chord, P.write, P.put, P.steady, P.stir, P.quit = lambda r: r["el"].text, lambda r: 0, lambda r: True, lambda r: (1, 1), lambda r: (1, 1), tap, lambda k: (sent.append((k, holder().n)), k == "ctrl+a" and marked.append(1)), write, lambda r, v: setattr(r["el"], "text", v), lambda: P, lambda: None, lambda: False
                    said_ = "see you at the bridge tomorrow, and bring the blue kite" if leaves else "see you"; flow = Fake(text=said_, over=True, pieces=lambda _: [said_[:4], said_[4:]], whole=lambda _: said_)
                    if way == "set while it is written": want.text = ""
                    try: P.pour(R, flow, way.startswith("add") or None, False, None) if "written" in way else getattr(P, way)(R, said_); said = ""
                    except pilot.Stop as e: said = str(e)
                    ok = draft.text == "Dear Ada" and 2 not in sent and not any(isinstance(x, tuple) and x[1] == 2 for x in sent) and (want.text == ("Hi Tom\n" if way.startswith("add") else "") + said_ and not said or (misses == 9 or leaves) and links and way.startswith("add") and want.text.startswith("Hi Tom") and said)
                    check(f"{way}{', a link in it' * links}, {'he clicks into his letter meanwhile' if leaves else f'{misses} presses lost'}: nothing in what he was writing", bool(ok), (want.text, draft.text, said, sent))
    finally: page.gecko.ours, page.client, gecko.elsewhere, gecko.wake, gecko.active, page.knobs.page_put, page.knobs.mixed, page.field = was


def pictured():
    """An emoji can become a picture. One that stood there before is not the one that was typed."""
    P = page.Page.__new__(page.Page); r = dict(is_password=False)
    for what, before, after, want in (("one more came", 1, 2, True), ("only the old one is there", 1, 1, False), ("none before", 0, 1, True)): P.pictures = lambda _: after; got = bool(P.took(r, "\U0001F44D", "", True, before)); check(f"a thumb that becomes a picture: {what}", got is want, got)


@quickly(page)
def wanders():
    """All tabs of a window share one address field. He goes to another tab, or clicks into the page, at any moment while an address is typed: no letter, no shortcut, no escape and no enter may go there."""
    was = page.gecko.ours, gecko.elsewhere, page.field, page.turned, page.tabs
    page.gecko.ours, gecko.elsewhere, page.tabs = lambda _: True, lambda _: False, lambda _: []
    whole = ["tap", "ctrl+a", *"a.test", "delete", "enter"]
    class Bar:
        """k: at which look the cursor is gone. A press brings it back."""
        CurrentBoundingRectangle = Fake(left=0, top=0, right=9, bottom=9)
        def __init__(self, k): self.k, self.n, self.has, self.told, self.text = k, 0, False, False, ""
        @property
        def CurrentHasKeyboardFocus(self): self.n += 1; self.has = self.has and self.n != self.k; self.told = self.has; return self.has
        def GetCurrentPropertyValue(self, _): return self.text
    try:
        for how in ("he stays", "he clicks into the page", "he goes to another tab", "he says stop"):
            odd, k, more, after_enter = [], 0, True, False
            while more and k < 60:
                k += 1; did, wrong, looks, asked = [], [], [0], [0]; bar = Bar(k if "page" in how else 0); gone = lambda: looks.__setitem__(0, looks[0] + 1) or "tab" in how and looks[0] >= k; page.field, page.turned = lambda *_: bar, lambda *_: gone
                def do(x, stay=None):
                    stay and stay()
                    if x != "tap" and not bar.told or "tab" in how and looks[0] >= k or "stop" in how and asked[0] > k and x != "escape": wrong.append(x)
                    did.append(x)
                    if x == "tap": bar.has = True
                    elif x == "ctrl+a": bar.text = ""
                    elif len(x) == 1: bar.text += x
                    elif x == "enter": P.url = "https://a.test/"
                def read():
                    if "stop" in how and asked[0] > k: wrong.append("read after stop")
                    return P
                P = page.Page.__new__(page.Page); P.at, P.url, P.title, P.asks, P.body, P.doc = dict(window_id=5), "https://old.test/", "Old", "", [dict(hint="")], None; P.tap, P.chord, P.chars, P.key, P.steady, P.which, P.loading, P.quit = lambda *_, **__: do("tap"), do, do, do, read, lambda: None, lambda: False, lambda: "stop" in how and asked.__setitem__(0, asked[0] + 1) is None and asked[0] > k
                try: P.visit("a.test"); said = None
                except pilot.Stop as e: said = e
                more = how != "he stays" and (bar.n >= k if "page" in how else asked[0] > k if "stop" in how else looks[0] >= k)
                if not more:
                    ok = did == whole and not said
                elif "stop" in how:
                    if "enter" in did:        # already sent when the wait for the page heard stop
                        after_enter = True
                        ok = did == whole and type(said) is pilot.Stop and "said stop while the page was on its way" in str(said)
                    else:
                        ok = type(said) is page.Moved and "said stop" in str(said) and did[-1:] in ([], ["escape"]) and whole[:len(did[:-1])] == did[:-1]
                elif "tab" in how:
                    ok = type(said) is page.Moved and whole[:len(did)] == did
                else:
                    ok = (did[-len(whole):] == whole and not said) or type(said) is page.NoBar and "enter" not in did
                if wrong or not ok: odd.append((how, k, did, wrong, said))
            if "stop" in how:
                check("stop is also checked after enter, before reading the new page", after_enter and not more)
            if "tab" in how:                # both presses are lost, and he goes at one of the looks between
                for at in range(1, 6):
                    taps, looks = [], [0]; bar = Bar(0); page.field, page.turned = lambda *_: bar, lambda *_: lambda: looks.__setitem__(0, looks[0] + 1) or looks[0] >= at; P.tap = lambda *_, **__: taps.append(1); P.has_cursor = lambda el, wait=0: False
                    try: P.visit("a.test"); kind = ""
                    except pilot.Stop as e: kind = type(e).__name__
                    if kind != ("Moved" if at < 5 else "NoBar") or len(taps) != (at > 1) + (at > 3): odd.append(("lost", at, kind, taps))
            if "tab" in how:                # he went before this began, and only the one who asked for it knows that
                P.tap = lambda *_, **__: did.append("tap"); did, page.turned = [], lambda *_: lambda: False
                def still(): raise page.Moved("another tab")
                try: P.visit("a.test", still); kind = ""
                except pilot.Stop as e: kind = type(e).__name__
                if kind != "Moved" or did: odd.append(("before", kind, did))
            check(f"an address in Firefox, {how}" + f", at each of the {k - 1} looks" * (how != "he stays"), not odd and (k > 9 or how == "he stays"), odd[:2])
    finally: page.gecko.ours, gecko.elsewhere, page.field, page.turned, page.tabs = was


def at_once():
    """A text that a box gets all at once. One of one line keeps no new line; one with more lines gets them all, or it is said."""
    for many in (False, True):
        P, got = page.Page.__new__(page.Page), []; P.lines = lambda r: many
        def put(r, text):
            got.append(text)
            if "\n" in text: raise pilot.Stop("it did not take that")
        P.put = put
        try: P.anew({}, "one\ntwo"); why = ""
        except pilot.Stop as e: why = str(e)
        check(f"a box of {'more lines does not take the text: that is said' if many else 'one line gets a text of two: they become one'}", got == ["one\ntwo"] + [] * many + ["one two"] * (not many) and bool(why) == many, (got, why))


def stops():
    """A stop counts from the first moment of what is done, and one from before does not: he may be dictating by now. While an address is typed, it ends there in every browser, and nobody tries it in another way."""
    P, said, seen = page.Page.__new__(page.Page), [False], []; P.quit = lambda: said[0]
    inner = page.from_here(lambda s: seen.append(s.had_stop())); outer = page.from_here(lambda s: (said.__setitem__(0, True), seen.append(s.had_stop()), inner(s))); outer(P); check("he says stop between the press on a box and the first letter: that is a new one, also for the parts of it", seen == [False, False] and P.was_stop is None, seen)
    seen.clear(); outer(P); check("  one from before is an old one", seen == [True, True], seen)
    try: page.from_here(lambda s: 1 / 0)(P)
    except ZeroDivisionError: check("  and if it fails, the next one begins anew", P.was_stop is None)
    was = page.gecko.ours, gecko.elsewhere, page.field, page.turned, gecko.wake; bar = Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=9, bottom=9), CurrentHasKeyboardFocus=True, GetCurrentPropertyValue=lambda _: "a.test")
    try:
        gecko.elsewhere, gecko.wake, page.field, page.turned = lambda _: False, lambda _: True, lambda *_: bar, lambda *_: lambda: False
        for fox in (True, False):
            for where in ("in the middle of it", "while he holds ctrl before enter"):
                P, said, did = page.Page.__new__(page.Page), [False], []; page.gecko.ours = lambda _: fox; P.at, P.url, P.title, P.asks, P.body, P.doc = dict(window_id=5), "https://old.test/", "Old", "", [dict(hint="")], None; P.tap, P.chord, P.which, P.quit = lambda *_, **__: None, did.append, lambda: None, lambda: said[0]
                def chars(x):
                    if where[0] == "i": said[0] = True; raise pilot.Stop("he said stop in the middle of the text")
                def key(x, stay=None):
                    if x == "enter" and stay: said[0] = True; stay()
                    did.append(x)
                P.chars, P.key = chars, key
                try: P.visit("a.test"); kind = ""
                except pilot.Stop as e: kind = type(e).__name__
                check(f"an address in {'Firefox' if fox else 'Chrome'}, he says stop {where}: it is not opened, and not tried in another way", kind == "Moved" and "enter" not in did and did[-1:] == ["escape"], (kind, did))
    finally: page.gecko.ours, gecko.elsewhere, page.field, page.turned, gecko.wake = was


def careful():
    """What Astra found: a button with a picture in it, his tab in the place of the one that is to be closed, a stop between the last letter of a search and its enter, and a box that hands the cursor on with the first letter."""
    was = page.gecko.ours, page.tabs, page.client, page.U.IAccessible, page.gecko.active
    try:
        page.U.IAccessible = None
        def lying(*roles):
            """From the inside out, all as big as the button that lies there."""
            out = None
            for role in reversed(roles): out = Fake(QueryInterface=lambda _, me=[None]: me[0], accLocation=lambda _: (0, 0, 50, 20), accRole=lambda _, r=role: r, accParent=out); out.QueryInterface = lambda _, me=out: me
            return out
        for what, roles, want in (("a picture in a button", (40, 43, 10, 15), True), ("two parts deep", (42, 40, 43, 15), True), ("a picture alone", (40, 10, 15), False), ("text in a paragraph", (41, 83, 15), False)):
            P = page.Page.__new__(page.Page); top = Fake(accHitTest=lambda *_: lying(*roles)); P.felt = (5, 5), top; P.lands((100, 100, 200, 120), 5, 5); check(f"{what}: {'a press there would press the button' if want else 'no button'}", (P.meets in page.PUSHED) is want, P.meets)
        def tap(*a, stay=None):
            if stay: stay()
            taps.append(a)
        P, taps = page.Page.__new__(page.Page), []; P.at, P.tap, P.chord = dict(window_id=5), tap, lambda x: taps.append(x)
        cross = Fake(CurrentClassName="tab-close", CurrentBoundingRectangle=Fake(left=0, top=0, right=9, bottom=9)); el = Fake(FindFirst=lambda *_: None, FindAll=lambda *_: Fake(Length=1, GetElement=lambda _: cross)); page.client = lambda: Fake(CreatePropertyCondition=lambda *_: None)
        for his, want in ((False, 1), (True, 0)):
            taps.clear(); looks = [0]
            def tabs(_): looks[0] += 1; on = 1 if his and looks[0] > 1 else 2; return [dict(id=i, selected=i == on, el=el) for i in (1, 2)]
            page.tabs = tabs; P.close_that(2); check(f"a tab without a button of its own{', and he goes back to his meanwhile: his stays open' * his}", len(taps) == want, taps)
        page.gecko.ours = page.gecko.active = lambda _: True; box, said, did = Fake(CurrentHasKeyboardFocus=True, GetCurrentPropertyValue=lambda _: "tea"), [False], []
        P = page.Page.__new__(page.Page); P.at, P.body, P.quit, P.reach, P.aimed, P.writes_in, P.took_cursor, P.other_tab, P.cursor_in, P.value_of = dict(window_id=5), [], lambda: said[0], lambda r: (1, 1), lambda: None, lambda: box, lambda *_: box, lambda: False, lambda *_: True, lambda r: "tea"
        P.tap, P.chord, P.key = lambda *_: None, lambda x: None, lambda x, stay=None: (stay and stay(), did.append(x)); P.letters = lambda r, mine, text, many: len(text); took = P.seek(dict(id=1, el=box, label="Search"), "tea"); check("a search is sent with enter", took and did == ["enter"], did)
        did.clear(); P.letters = lambda r, mine, text, many: said.__setitem__(0, True) or len(text)
        try: P.seek(dict(id=1, el=box, label="Search"), "tea"); why = ""
        except pilot.Stop as e: why = str(e)
        check("  he says stop after its last letter: it is not sent", "said stop" in why and not did, (why, did))
        for slow in (0, 3):                     # the page puts the cursor into the next box with the first letters, and Firefox tells that a moment later
            P, text, looks = page.Page.__new__(page.Page), [""], [0]; P.quit = lambda: False; P.at = dict(window_id=5)
            def value(_): looks[0] += bool(text[0]); return text[0] if looks[0] > slow else ""
            P.write = lambda bit, *_: text.__setitem__(0, text[0] + bit); sent = P.pieces(page.BITS.findall("one two three four five"), False, lambda: not looks[0] > slow, box=dict(id=1, el=Fake(GetCurrentPropertyValue=value)))
            check(f"a box hands the cursor on with the first letters, and that is told {'later' if slow else 'at once'}: only they went", sent == 8, (sent, text))
    finally: page.gecko.ours, page.tabs, page.client, page.U.IAccessible, page.gecko.active = was


@quickly(page)
def closing():
    """The pin and its grouped twin have the same title. Only their UIA identities tell them apart."""
    was = page.tabs, page.client, gecko.ours, gecko.wake, page.u
    page.client = lambda: Fake(CreatePropertyCondition=lambda *_: None, RawViewWalker=None)
    gecko.ours = gecko.wake = lambda _: True
    page.u = Fake(ScreenToClient=lambda *_: True, GetWindowThreadProcessId=lambda *_: 7)
    try:
        def run(when="", background=False, sound=False, alone=False, implicit=False):
            did, on, open_ = [], [1 if background else 2], [1, 2]
            def move(where):
                if when == where: on[0] = 1
                if when == "last" and where == "rectangle": open_[:] = [2]
                if when == "gone" and where == "down": open_[:] = [1, 3]
                if when == "moved" and where == "down": cross.x = 100
            class Button:
                def __init__(self, name, x): self.CurrentClassName, self.x = name, x
                @property
                def CurrentBoundingRectangle(self):
                    move("rectangle")
                    return Fake(left=self.x, right=self.x + (0 if when == "invoke" else 10), top=0, bottom=10)
                def GetCurrentPattern(self, _):
                    move("invoke")
                    return Fake(QueryInterface=lambda _: Fake(Invoke=lambda: did.append("invoked")))
            mute, cross = Button("toolbarbutton main-button", 10), Button("tab-close-button close-icon", 70)
            buttons = ([mute] if sound else []) + ([] if alone else [cross])
            def all_(*_):
                move("find")
                return Fake(Length=len(buttons), GetElement=buttons.__getitem__)
            def element(i):
                pattern = Fake(QueryInterface=lambda _: Fake(Select=lambda: on.__setitem__(0, i)))
                return Fake(FindFirst=lambda *_: buttons[0] if buttons else None, FindAll=all_,
                            GetCurrentPattern=lambda _: pattern, GetCurrentPropertyValue=lambda _: on[0] == i)
            els = {i: element(i) for i in (1, 2, 3)}
            page.tabs = lambda _: [dict(id=i, label="Ledger", selected=i == on[0], el=els[i], pinned=i == 1, group=i == 2) for i in open_]
            p = page.Page(None, 5, 5)
            p.stir = p.ripe = lambda: None
            p.fold = lambda y: None
            def tell(hwnd, message, keys, spot):
                if message == 0x200: move("down")
                if message == 0x201:
                    did.append((spot & 65535, spot >> 16))
                    if did[-1] == (75, 5) and 2 in open_: open_.remove(2)
            p.tell, p.chord = tell, lambda key, **_: did.append(key)
            try:
                if when == "select":
                    row = page.tabs(5)[1]
                    open_.reverse()
                    p.select(row)
                    return on[0], did
                if background: p.close_that(2)
                elif implicit: p.close_tab()
                else: p.close_tab(only=2)
            except pilot.Stop as e: return str(e), did
            return "", did
        result = run("select", background=True)
        check("select the grouped twin by ID after a reorder", result == (2, []), result)
        for stage in ("find", "rectangle", "down", "last", "invoke"):
            why, did = run(stage)
            check("no stale close after " + stage, bool(why) and not did, (why, did))
            why, did = run(stage, implicit=True)
            check("ordinary close stays with the initial selection after " + stage, bool(why) and not did, (why, did))
        for stage in ("gone", "moved"):
            why, did = run(stage, background=True)
            check("no background press when target " + stage, not did, did)
        for background in (False, True):
            result = run(background=background, sound=True)
            check(f"close the playing twin, background={background}", result == ("", [(75, 5)]), result)
            why, did = run(background=background, sound=True, alone=True)
            check(f"only a sound button, background={background}: no mute", not did and (background or bool(why)), (why, did))
    finally:
        page.tabs, page.client, gecko.ours, gecko.wake, page.u = was


def another():
    """A new box has the cursor after the press. It counts when it came up for the one that was pressed, and not when it is one that opened by itself, such as one for his mail address."""
    was, known = (page.gecko.ours, page.client, gecko.active), page.Page.known_page; page.gecko.ours = gecko.active = lambda _: True; page.client = lambda: Fake(CompareElements=lambda a, b: a is b, RawViewWalker=Fake(GetParentElement=lambda e: None)); here, there = (100, 10, 400, 40), (300, 500, 700, 540)
    box = lambda name, at, off=False: Fake(CurrentName=name.partition("|")[0], CurrentAutomationId=name.partition("|")[2], CurrentIsOffscreen=off, CurrentHasKeyboardFocus=False, CurrentBoundingRectangle=Fake(left=at[0], top=at[1], right=at[2], bottom=at[3]), GetRuntimeId=lambda: (77,))
    try:
        for what, name, off, its, at, want in (
                ("the same one drawn anew, as in Wikipedia", "Encyclopaedia", True, "Encyclopaedia", here, True), ("another one in its place that has no name", "Artikel", True, "", here, True), ("two boxes to search in", "Search", False, "Search the docs", there, True), ("the same, and its name has another word first", "Search", False, "Quick search", there, True), ("a chat with a name like that", "Search", False, "Message Research Team", there, False), ("the same with the word itself", "Search", False, "Message the search team", there, False), ("a box of the same name that took its place elsewhere", "Artikel", True, "Artikel", there, True),
                ("a chat with a team that is called search", "Search", False, "DM #search-team", there, False), ("the same, called in another way", "Search", False, "Reply to Search", there, False), ("the same without a name", "Search", False, "|message-search-team", there, False), ("research", "Search", False, "|research", there, False),
                ("one without a name that is made for searching", "Search", False, "|header-search-input", there, True), ("one that ends with it", "Search", False, "Google Search", there, True),
                ("one for his mail address in the middle", "Artikel", False, "Your e-mail", there, False), ("the same, right over it", "Your name", False, "Your e-mail", here, False), ("the same, and the old one is gone", "Your name", True, "Your e-mail", here, False), ("a name that is half the same", "E-mail", False, "Your e-mail for our news", here, False),
                ("one without a name over it", "Artikel", False, "", here, False), ("the page went on, and this is on the new one", "Artikel", True, "Your e-mail", there, False)):
            P = page.Page.__new__(page.Page); P.at, new = dict(window_id=5), box(its, at); P.writes_in = lambda: new; type(P).known_page = Fake(number=lambda _: 77); r = dict(id=1, label=name, hint="", at=here, el=box(name, here, off))
            check(f"another box has the cursor after the press: {what}: {want}", bool(P.took_cursor(r, None, {1, 2})) is want)
        check("  one that was there before never counts", not P.took_cursor(dict(r, label="Search", el=box("Search", here)), None, {1, 77}))
    finally: page.Page.known_page = known; page.gecko.ours, page.client, gecko.active = was


@quickly(page)
def leaves():
    """He clicks into another box while a longer text is typed or a cell is filled in. Not more than the piece that was on its way gets lost."""
    import across, dictate, mailweb, sight, tunes
    was, kept = (page.gecko.ours, page.client, gecko.active, page.turned, page.field), page.fields; page.fields = type("Never", (dict,), dict(get=lambda *_: None))(); page.turned, page.field = lambda *_: lambda: False, lambda _: None; page.gecko.ours = gecko.active = lambda _: True; page.client = lambda: Fake(CompareElements=lambda a, b: a is b, RawViewWalker=Fake(GetParentElement=lambda e: None)); long = "This is a longer text, so that it is typed in more than one piece. It ends here."
    spot = lambda n, *at: Fake(n=n, text="", CurrentHasKeyboardFocus=False, CurrentBoundingRectangle=Fake(left=at[0], top=at[1], right=at[2], bottom=at[3]))
    def opened(after):
        P = page.Page.__new__(page.Page); mine, his = spot(1, 0, 0, 300, 80), spot(2, 0, 100, 300, 180); mine.CurrentHasKeyboardFocus = True; P.at, P.spaced, P.doc, P.body, P.bits = dict(window_id=5), False, None, [], 0; P.quit, P.point = lambda: False, lambda r: (1, 1)
        def chars(x, sure=False, stay=None):
            P.bits += 1; next(e for e in (mine, his) if e.CurrentHasKeyboardFocus).text += x
            if P.bits == after: mine.CurrentHasKeyboardFocus, his.CurrentHasKeyboardFocus = False, True
        def chord(keys, stay=None):
            if stay:
                stay()
            chars({"shift+enter": "\n"}.get(keys, f"[{keys}]"))
        P.chars, P.chord, P.tap, P.writes_in = chars, chord, lambda *_, **__: None, lambda: next(e for e in (mine, his) if e.CurrentHasKeyboardFocus)
        return P, mine, his
    def said(f):
        try: f(); return ""
        except (pilot.Stop, mailweb.Trouble) as e: return str(e)
    try:
        P, mine, his = opened(0); P.write(long + "\nBye", True); check("a longer text at the cursor, and he stays: all of it", mine.text == long + "\nBye" and P.bits > 3, (mine.text, P.bits))
        P, mine, his = opened(1); why = said(lambda: P.write(long, True)); check("  he goes to another box after the first piece: the rest is not typed", "only a part" in why and mine.text == long[:8] and not his.text, (why, mine.text, his.text))
        P, mine, his = opened(0); P.quit = lambda: P.bits > 1; why = said(lambda: P.write(long, True)); check("  he says stop: it stops between two pieces", "said stop" in why and mine.text == long[:16], (why, mine.text))
        P, mine, his = opened(1); late = "Hi "; why = said(lambda: P.write(late + "@" + "x" * 80, True)); check("  a name of eighty letters: no more than 32 at once either", len(mine.text) <= 35 and not his.text, (why, mine.text, his.text))
        for fox in (True, False):
            page.gecko.ours = lambda _: fox; P, mine, his = opened(2); mine.text = "Dear Tom."; ends = []; box = dict(id=1, role="Edit", label="Message", el=mine)
            def to(e): mine.CurrentHasKeyboardFocus, his.CurrentHasKeyboardFocus = e is mine, e is his
            P.all_of, P.pictures, P.lines, P.elsewhere, P.took = lambda r: r["el"].text, lambda r: 0, lambda r: True, lambda r: False, lambda r, t, now, part=False, less=0: page.same(t, now, part); P.aim = lambda r: to(mine) or (mine if fox else True)
            P.chord = lambda keys: (ends.append(keys), len(ends) == 2 and to(his)) if keys == "ctrl+end" else P.chars("\n")
            why = said(lambda: P.pour(box, Fake(text=long, over=True, pieces=lambda _: iter([long]), whole=lambda _: long), True, False, None))
            check(f"  he goes to another box twice while a text is written, once right after it was gone back to, in {'Firefox' if fox else 'Chrome'}: not one letter there", len(ends) == 2 and not his.text and "only a part" in why and mine.text == "Dear Tom.\n" + long[:8], (why, ends, mine.text, his.text))
        page.gecko.ours = lambda _: True; mails, tab = [], mailweb.page.Moved("you went to another tab")
        W = Fake(url="https://mail.google.com/mail/u/0/#inbox", visit=lambda _: (_ for _ in ()).throw(tab), seek=lambda *a: mails.append(a) or True, body=[dict(web=True, role="Edit")]); W.steady = lambda: W; look, mailweb.mails = mailweb.mails, lambda w: []
        try: why = said(lambda: mailweb.Mailweb.__new__(mailweb.Mailweb).search(W, "from:(Ada)"))
        finally: mailweb.mails = look
        check("he goes to another tab while his mail is searched: the words are not typed there", "another tab" in why and not mails, (why, mails))
        n = []; Way = next(x for x in vars(tunes).values() if isinstance(x, type) and "raised" in vars(x) and "visit" in vars(x)); s = Way.__new__(Way); s.quit, s.raised = lambda: False, lambda p: True
        why = said(lambda: s.visit(Fake(visit=lambda a: n.append(a) or (_ for _ in ()).throw(tab)), "x")); check("  nor is an address for music tried once more", "another tab" in why and len(n) == 1, (why, n))
        P, mine, his = opened(0); keys = []; P.reach, P.aimed, P.took_cursor = lambda r: (1, 1), lambda: None, lambda *_: mine if mine.CurrentHasKeyboardFocus else False; P.key, P.value_of = lambda x, stay=None: keys.append(x), lambda r: mine.text; box = dict(id=1, label="Search", el=mine); P.chord = lambda k: setattr(mine, "text", "")
        check("a long search, and he stays", P.seek(box, long) and keys == ["enter"] and mine.text == long, (keys, mine.text))
        for after in (1, 2, 3):
            P, mine, his = opened(after); keys = []; P.reach, P.aimed, P.took_cursor = lambda r: (1, 1), lambda: None, lambda *_: mine if mine.CurrentHasKeyboardFocus else False; P.key, P.value_of = lambda x, stay=None: keys.append(x), lambda r: mine.text; box = dict(id=1, label="Search", el=mine); P.chord = lambda k: setattr(mine, "text", "")
            why = said(lambda: P.seek(box, long)); check(f"  he goes to another box after piece {after}: it is not typed there, not sent, and not tried again", "another box" in why and not keys and not his.text and mine.text == long[:8 * after], (why, keys, mine.text, his.text))
        field, turned = page.field, page.turned; bar = spot(5, 0, 0, 300, 20); bar.CurrentHasKeyboardFocus = True; there, page.field, page.turned = [], lambda _: bar, lambda *_: lambda: len(there) >= 9
        try: P, mine, his = opened(0); mine.CurrentHasKeyboardFocus = False; P.writes_in, P.chars = lambda: False, there.append; why = said(lambda: P.write(long, False)); check("words for the address field, and he goes to another tab: it stops at that letter", there == list(long[:9]) and "only a part" in why, (why, there))
        finally: page.field, page.turned = field, turned
        for what, after, want in (("he stays", 0, "[ctrl+home]" + long + "\n\n"), ("he goes to another box meanwhile", 2, "[ctrl+home]" + long[:8])):
            P, mine, his = opened(after); M = mailweb.Mailweb.__new__(mailweb.Mailweb); box = dict(id=1, label="Reply", el=mine); M.wait, M.editor = lambda w, f, _: True, lambda w: box; P.steady, P.value_of, P.aim = lambda: P, lambda r: "Yours, Tom", lambda r: mine
            why = said(lambda: M.type(P, long)); check(f"a reply over the signature, {what}", mine.text == want and not his.text and bool(why) == bool(after), (why, mine.text, his.text))
        for what, after, ready, want in (("he stays", 0, False, "Blackcurrant tea[tab]"), ("he goes to another box with the first letter", 1, False, "B"), ("he goes there meanwhile", 2, False, "Blackcurr"), ("the same in the next cell, which is not pressed first", 1, True, "B"), ("right before the tab", 3, False, "Blackcurrant tea")):
            P, mine, his = opened(after); A = across.Across.__new__(across.Across); A.on = mine if ready else None; cell = dict(box=False, el=spot(3, 0, 0, 100, 20)); why = said(lambda: A.write(Fake(sheet=True, name="the table"), P, cell, "Blackcurrant tea", 0, ready, False, lambda going=True: None))
            check(f"a cell of a table on a page, {what}", mine.text == want and not his.text and bool(why) == bool(after), (why, mine.text, his.text))
        def pops(P, mine, his): P.tap = lambda *_, **__: (setattr(mine, "CurrentHasKeyboardFocus", False), setattr(his, "CurrentHasKeyboardFocus", True))
        P, mine, his = opened(0); pops(P, mine, his); A.on = None; why = said(lambda: A.write(Fake(sheet=True, name="the table"), P, cell, "Blackcurrant tea", 0, False, False, lambda going=True: None)); check("  another box takes the cursor with the press: nothing is typed", "did not take the cursor" in why and not mine.text + his.text, (why, mine.text, his.text))
        P, mine, his = opened(0); A.on = mine
        def stops(going=True):
            if going and P.bits > after: raise pilot.Halt()
        for when, after, want in (("in the middle of it", 1, "Blackcurr[escape]"), ("right before the tab that keeps it", 2, "Blackcurrant tea[escape]")):
            P, mine, his = opened(0); A.on = mine; ended = False
            try: A.write(Fake(sheet=True, name="the table"), P, cell, "Blackcurrant tea", 0, True, False, stops)
            except pilot.Halt: ended = True
            check(f"  he says stop {when}: it is given up with escape, so nothing of it stays", ended and mine.text == want, (ended, mine.text))
        S = sight.Sight.__new__(sight.Sight); S.outer = lambda box: box; row = dict(box=(0, 0, 100, 20))
        for what, after, pop, want in (("he stays", 0, False, long), ("he goes to another box meanwhile", 1, False, long[:8]), ("another box takes the cursor with the press", 0, True, "")):
            P, mine, his = opened(after); pop and pops(P, mine, his); r = []; why = said(lambda: r.append(S.press(P, row, long))); check(f"a painted box of a page, {what}", mine.text == want and not his.text and (r == [] if after else r[0]["ok"] != pop), (r, why, mine.text, his.text))
        P, mine, his = opened(0); far = spot(4, -9000, -9000, -8000, -8900); P.doc = spot(5, 0, 0, 900, 900); P.writes_in = lambda: far; check("  a sheet's own box for its letters, far outside: no other box", not P.strays(None, cell["el"])); P.writes_in = lambda: his; check("  and one that he can see is one", P.strays(None, cell["el"]) and not P.strays(his, cell["el"]))
        late = iter([his, his, his]); P.writes_in = lambda: next(late, far); check("  one that Firefox says too late where it is: it is given a moment", not P.strays(None, cell["el"]))
        field = page.field
        for what, then, bar, want in (("then in no box, as a sheet has it", False, False, False), ("then in the address field", False, True, True), ("then nobody can tell", None, False, True)):
            late = iter([his, his]); P.writes_in = lambda: next(late, then); page.field = lambda _: Fake(CurrentHasKeyboardFocus=bar); check(f"  the cursor is in another box, {what}: {'that is somewhere else' if want else 'fine'}", P.strays(None, cell["el"]) is want)
        P.writes_in = lambda: False; page.field = lambda _: Fake(CurrentHasKeyboardFocus=True); check("  it is in the address field from the beginning: that is somewhere else", P.strays(None, cell["el"])); page.field = field
        late, went = iter([his, his]), []; P.writes_in = lambda: next(late, None) or went.append(1) or far; page.turned = lambda *_: lambda: bool(went); check("  he goes to another tab during that moment: a painted box is not written in", not P.near((0, 0, 9, 9))()); page.turned = lambda *_: lambda: False
        # he goes away in a pause between two looks
        for what, tail, sent in (("the words he searches", "", ["enter"]), ("other words", " and more", [])):
            P, mine, his = opened(0); his.GetCurrentPropertyValue = lambda _: his.text; keys, r = [], dict(id=1, label="Search", el=mine); P.reach, P.aimed, P.key, P.chord = lambda r: (1, 1), lambda: None, lambda x, stay=None: keys.append(x), lambda k: None; P.took_cursor = lambda *_: mine if mine.CurrentHasKeyboardFocus else his
            def value(r): his.text, mine.CurrentHasKeyboardFocus, his.CurrentHasKeyboardFocus = "tea" + tail, False, True; return "tea"
            P.value_of = value; why = said(lambda: P.seek(r, "tea")); check(f"another box to search in came up while it was looked whether the words are there, with {what} in it: {'enter' if sent else 'no enter'}", keys == sent and bool(why) != bool(sent), (keys, why))
        gone, tried = [], []; two = Fake(fox=True, staying=lambda: page.Page.staying(Fake(at=dict(window_id=5)))); page.turned = lambda *_: lambda: bool(gone)
        def fails(a, still): tried.append(a); gone.append(1); raise page.NoBar("the address bar did not take the cursor")
        two.visit = fails; why = said(lambda: s.visit(two, "x")); check("an address for music, the field does not take it, and he goes to another tab then: not tried in that one", "another tab" in why and len(tried) == 1, (why, tried))
        for what, away in (("he goes to a chat", True), ("he stays", False)):
            n, inbox, chat = [], "https://mail.google.com/mail/u/0/#inbox", "https://chat.test/"; mails.clear()
            W = Fake(url=inbox, body=[dict(web=True, role="Edit")], seek=lambda *a: mails.append(a) or True, loading=lambda: False, visit=lambda _: (_ for _ in ()).throw(pilot.Stop("no bar")))
            def look_(): n.append(1); W.url = chat if away and len(n) > 1 else inbox; W.body = [dict(web=True, role="Edit", at=W.url)]; return W
            W.steady = look_; look, mailweb.mails = mailweb.mails, lambda w: []; M = mailweb.Mailweb.__new__(mailweb.Mailweb); M.wait = lambda *_: True
            try: why = said(lambda: M.search(W, "from:(Ada)"))
            finally: mailweb.mails = look
            check(f"his mail is searched by the box on the page, and {what} between two looks: only ever in his mail", len(mails) == 1 and mails[0][0]["at"] == inbox, (why, mails))
        mails.clear(); gone.clear(); W = Fake(fox=True, url=inbox, body=[dict(web=True, role="Edit")], seek=lambda *a: mails.append(a) or True, staying=two.staying, visit=lambda *_: (_ for _ in ()).throw(pilot.Stop("no bar"))); W.steady = lambda: gone.append(1) or W; look, mailweb.mails = mailweb.mails, lambda w: []
        try: why = said(lambda: mailweb.Mailweb.__new__(mailweb.Mailweb).search(W, "from:(Ada)"))
        finally: mailweb.mails = look
        check("  he goes to the mail of his other account while the page is read: nothing is typed there", "another tab" in why and not mails, (why, mails))
        for fox in (True, False):
            mails.clear(); gone.clear(); W = Fake(fox=fox, url=inbox, body=[dict(web=True, role="Edit")], seek=lambda *a: mails.append(a) or True, staying=lambda: page.Page.staying(Fake(at=dict(window_id=5))), loading=lambda: False, visit=lambda *_: (_ for _ in ()).throw(pilot.Stop("no bar"))); W.steady = lambda: W
            page.turned = lambda *_: (lambda n: lambda: len(gone) > n)(len(gone)); M = mailweb.Mailweb.__new__(mailweb.Mailweb); look, mailweb.mails = mailweb.mails, lambda w: []
            def comes(*_): gone.append(1); W.url = "https://chat.test/"         # he goes to a chat while the mails are looked for
            M.wait = comes
            try: why = said(lambda: M.look({"from": "Ada", "words": "rent"}, W))
            finally: mailweb.mails = look
            check(f"  no mail is found, and he has gone to a chat meanwhile, in {'Firefox' if fox else 'Chrome'}: the second search is not typed there", len(mails) == 1 and why, (why, mails))
        tried.clear(); gone.clear(); page.turned = lambda *_: (lambda n: lambda: len(gone) > n)(len(gone)); still, side = pilot.staying(two), two; side.url = "https://chat.test/"
        def misses(a, still=None): tried.append(a); gone.append(1); raise pilot.Stop("a letter was missed")
        side.visit = misses; why = said(lambda: [mailweb.Mailweb.visited(side, "https://calendar.google.com/x", still) for _ in range(2)]); check("the address of a new entry for his calendar misses a letter, and he goes to another tab then: not tried in that one", "another tab" in why and len(tried) == 1, (why, tried))
        import listen
        tried.clear(); gone.clear(); L = listen.Listen.__new__(listen.Listen)
        def seek(w_, at, still=None): still = still or pilot.staying(two); tried.append(at); still(); gone.append(1); raise page.comtypes.COMError(0, "", None)
        L.seek, L.video = seek, lambda _: None; film = Fake(fox=True, staying=two.staying, url="https://www.youtube.com/watch?v=abcdefghijk")
        why = said(lambda: L.jump(dict(to="4:10"), film)); check("a moment in a video, the page changes under it, and he goes to another tab then: not tried in that one", "another tab" in why and len(tried) == 2 and len(gone) == 1, (why, tried))
        def found(text, over, fine=None):
            check("  only a time in this transcript can be used", fine and fine("4:10") and not fine("5:00"), over)
            gone.append(1)
            return "4:10"
        gone.clear(); del L.seek; L.script, L.ask = lambda _: "[4:10] the garden", found; film.hover = lambda *_: tried.append("pointer"); tried.clear()
        why = said(lambda: L.jump(dict(to="the garden"), film)); check("  or while the part he means is looked for: nothing is done there", "another tab" in why and not tried, (why, tried))
        B = dictate.Box.__new__(dictate.Box); bars = vars(dictate.Box)["bar"]
        B.hwnd, B.reads, B.session = None, False, Fake(desktop=Fake(front=None))
        P, mine, his = opened(0); did = []
        mine.CurrentIsPassword, P.chars = False, did.append
        B.page, B.el, B.window, B.barred, B.many, B.row, B.left = True, mine, P, True, False, None, lambda: bool(did)
        dictate.Box.bar = classmethod(lambda cls, w: mine)
        try: B.put("(new)"); why = ""
        except (pilot.Stop, dictate.NoBox) as e: why = str(e)
        finally: dictate.Box.bar = bars; del B.left
        check("other words in the address field, and he goes to another tab after the first key: nothing more, though the field is the same one there", did == ["("] and why, (did, why))
        for what, mark, barred, bar, page_, want in (("he goes to the address field", "(new)", False, True, True, []), ("he stays", "(new)", False, False, True, ["(new)"]), ("he goes to another box", "new", False, False, False, []), ("in the address field, and he stays", "new words here", True, True, True, list("new words here")), ("in the address field, and he goes to the page", "new", True, False, True, [])):
            P, mine, his = opened(0); did = []
            mine.CurrentIsPassword, mine.CurrentHasKeyboardFocus, P.chars = False, bar if barred else page_, did.append
            P.writes_in = lambda: mine if page_ else his
            B.el, B.window, B.barred = mine, P, barred
            dictate.Box.bar = classmethod(lambda cls, w: mine if bar else None)
            try: B.put(mark); why = ""
            except (pilot.Stop, dictate.NoBox) as e: why = str(e)
            finally: dictate.Box.bar = bars
            check(f"other words over marked ones, {what}", did == want and bool(why) == (not want), (did, why))
        P, mine, his = opened(0); did = []
        mine.CurrentIsPassword, B.reads, B.el, B.window, B.barred = False, True, mine, P, False
        B.original_prefix, B.writer = "His own words", lambda target, left: did.append
        B.put(long)
        check("a longer dictation keeps its check on each piece", "".join(did) == long and len(did) > 1 and not mine.text, did)
        for move in (False, True):
            did.clear()
            def key(name, stay):
                B.left = lambda: move
                stay()
                did.append(name)
            B.barred, B.left, B.marked, P.key = True, lambda: False, lambda *a: True, key
            try: B.remove(None, "Day"); why = ""
            except dictate.NoBox as e: why = str(e)
            check(f"delete only in the same tab after waiting, changed tabs: {move}", did == ([] if move else ["backspace"]) and bool(why) == move, (did, why))
        P, mine, his = opened(0); bar = spot(5, 0, 0, 300, 20); bar.CurrentHasKeyboardFocus, page.field, did = True, lambda _: bar, []; P.chars = did.append; P.write("a.test/x", False); check("the address field has the cursor, and the page says that its own box has it: letter by letter", did == list("a.test/x"), did)
    finally: (page.gecko.ours, page.client, gecko.active, page.turned, page.field), page.fields = was, kept


def covered():
    """What Firefox suggests under the address field lies in the same window, over the page. A press on a box below would open one of those pages."""
    was = page.gecko.ours, gecko.wake, page.unfolded, page.gecko.elsewhere; page.gecko.ours = gecko.wake = lambda _: True; page.gecko.elsewhere = lambda _: False
    try:
        for what, y, top, closes, want in (("a press on the page", 300, False, True, ["escape", "press"]), ("a press on a line of the list itself", 300, True, True, ["press"]), ("a press on the address field", 20, False, True, ["press"]), ("a list that does not close", 300, False, False, ["escape", "no press"]), ("then Firefox does not say whether it is closed", 300, False, None, ["escape", "no press"]), ("he goes to another tab while it closes", 300, False, "tab", ["escape", "no press"])):
            did, bar = [], Fake(CurrentBoundingRectangle=Fake(bottom=40), CurrentHasKeyboardFocus=True); page.unfolded = lambda _: (None if closes is None else False if closes else bar) if "escape" in did else bar
            P = page.Page.__new__(page.Page); P.at, P.stir, P.key, P.tell = dict(window_id=5), lambda: None, did.append, lambda _, message, *__: message == 0x201 and did.append("press")
            P.tabs = [dict(selected=True, el=Fake(GetCurrentPropertyValue=lambda _: not (closes == "tab" and "escape" in did)))]
            try: P.tap(50, y, pause=0, top=top)
            except pilot.Stop as e: did.append("no press" if re.search("in the way|does not say|another tab", str(e)) else str(e))
            check(f"the list under the address field is open, {what}", did == want, did)
        page.unfolded = lambda _: False
        for what, which in (("while the window is woken", "wake"), ("while a page that has just come takes no press yet", "ripe"), ("not at all", "")):
            did, away = [], []; P = page.Page.__new__(page.Page); P.at, P.stir, P.tell = dict(window_id=5), lambda: None, lambda _, message, *__: message == 0x201 and did.append("press")
            gecko.wake, P.ripe = lambda _: which == "wake" and away.append(1) or True, lambda: which == "ripe" and away.append(1); P.tabs = [dict(selected=True, el=Fake(GetCurrentPropertyValue=lambda _: not away))]
            try: P.tap(50, 300, pause=0); why = ""
            except page.Moved as e: why = str(e)
            check(f"he goes to another tab {what}: {'the press is not for that page' if which else 'it is pressed'}", did == ([] if which else ["press"]) and bool(why) == bool(which), (did, why))
    finally: page.gecko.ours, gecko.wake, page.unfolded, page.gecko.elsewhere = was
    seen, was, field = [], page.fields, page.field; page.fields = {}
    class E:
        def __init__(self, state): self.state = state
        def GetCurrentPropertyValue(self, p):
            if self.state is None: raise page.comtypes.COMError(0, "", None)
            return self.state
    try:
        page.field = lambda h: seen.append(h) or E(1); check("  the field is looked for once", bool(page.unfolded(5) and page.unfolded(5)) and seen == [5], seen)
        page.fields[5] = E(None); check("  and once more when its window is another one by now", bool(page.unfolded(5)) and seen == [5, 5], seen); page.fields[5] = E(0); check("  a closed list is none", page.unfolded(5) is False)
    finally: page.fields, page.field = was, field


def early():
    """Firefox does not say where the cursor was before it was asked for the first time."""
    box, whole = Fake(CurrentControlType=50004), Fake(CurrentControlType=50030); was, sent, on = (gecko.active, native.u.GetWindowThreadProcessId, native.u.SendNotifyMessageW, set(gecko.told), gecko.state), [], [True]; known, line = [None], [5]
    class Window: at, doc = dict(window_id=5), 1; has_it = lambda s: known[0]
    def tells(h, m, way, more): sent.append((m.value if hasattr(m, "value") else m, way.value)); known[0] = box if len(sent) == 4 else known[0]
    gecko.active, native.u.GetWindowThreadProcessId, native.u.SendNotifyMessageW = lambda _: on[0], lambda h, p: setattr(p._obj, "value", 77) or 1, tells; gecko.told.clear(); gecko.state = lambda _: Fake(caret=line[0], active=5)
    try:
        on[0] = False; check("a window that is behind is told nothing: it hears of it when it is woken", not gecko.recall(Window()) and not sent and not gecko.told); on[0] = True
        line[0] = None; check("nor one where he is in no box: a page can close a menu when it hears that he left", not gecko.recall(Window()) and not sent and not gecko.told); line[0] = 5
        def leaves(s): on[0] = False
        going = type("Going", (Window,), dict(has_it=leaves))(); check("he goes to another window of it while that is looked up: that one keeps the keyboard, and it is asked again later", not gecko.recall(going) and not sent and not gecko.told, sent); on[0] = True
        def once(h, m, way, more): tells(h, m, way, more); on[0] = len(sent) < 2
        native.u.SendNotifyMessageW = once; check("  or in the middle of it: this one is not made the active one again", not gecko.recall(Window()) and sent == [(6, 0), (8, 0)] and not gecko.told, sent); native.u.SendNotifyMessageW, on[0] = tells, True; sent.clear()
        known[0] = box; check("nor one that says where its cursor is", not gecko.recall(Window()) and not sent); known[0] = None; check("  and it is not asked again", not gecko.recall(Window()) and not sent); gecko.told.clear()
        check("one that says nothing hears that he left and is back, in that order", gecko.recall(Window()) and sent == [(6, 0), (8, 0), (6, 1), (7, 0)] and known[0] is box, sent)
        known[0] = None; check("  only once: from then on it notes by itself where the cursor is", not gecko.recall(Window()) and len(sent) == 4, sent)
        gecko.told.clear(); sent.clear(); known[0] = whole; check("the page as a whole has it: that can be a box as well, so it hears it, too", gecko.recall(Window()) and len(sent) == 4 and known[0] is box, sent)
        gecko.told.clear(); going = Window(); going.has_it = lambda: (_ for _ in ()).throw(page.comtypes.COMError(0, "", None)); check("a page that is just going: nothing is sent, and it is asked again later", not gecko.recall(going) and len(sent) == 4 and not gecko.told, sent)
    finally: gecko.active, native.u.GetWindowThreadProcessId, native.u.SendNotifyMessageW = was[:3]; gecko.told.clear(); gecko.told.update(was[3]); gecko.state = was[4]


def waited():
    """While it waits for Firefox to answer, he can go to another window of it, or come back to this one."""
    names, made = ("PeekMessageW", "AttachThreadInput", "SetActiveWindow", "GetWindowThreadProcessId", "CreateWindowExW", "DestroyWindow", "GetWindow"), []; was, kept = {n: getattr(native.u, n) for n in names}, (gecko.answers, gecko.front, gecko.state)
    his = [0]; pid = lambda h, p: p and setattr(p._obj, "value", 77 if (h.value if hasattr(h, "value") else h) in (5, 6) else 88) or 1
    fakes = dict(PeekMessageW=lambda *_: 0, AttachThreadInput=lambda *_: 1, SetActiveWindow=lambda h: made.append(h.value if hasattr(h, "value") else h), GetWindowThreadProcessId=pid, CreateWindowExW=lambda *_: 9, DestroyWindow=lambda *_: 1, GetWindow=lambda *_: 0)
    for n, f in fakes.items(): setattr(native.u, n, f)
    try:
        gecko.front = lambda: his[0]
        for where, to, name in ((6, None, "he goes to another window of that Firefox"), (5, None, "he comes back to this one"), (8, 5, "he is in another program")):
            def answers(_): his[0] = where; return True
            his[0], gecko.answers = 8, answers; made.clear(); gecko.give(5, 5); check(f"a window is made the active one, and while Firefox takes its time, {name}: {'it is' if to else 'nothing is activated'}", made == ([to] if to else []), made)
            his[0], gecko.state = 8, lambda _: Fake(active=5); made.clear(); gecko.rest(5); check("  the same when it is given back", made == ([9] if to else []), made)
        gecko.answers = lambda _: False; made.clear(); gecko.give(5, 5); check("one that hangs is left alone", not made, made)
    finally:
        [setattr(native.u, n, f) for n, f in was.items()]; gecko.answers, gecko.front, gecko.state = kept


def last_window():
    """A field can still have its caret when another Firefox window starts taking the keys."""
    P = page.Page.__new__(page.Page)
    P.at = dict(window_id=5)
    was = page.u, page.gecko
    try:
        for where in ("field check", "second field check", "modifier wait"):
            left, attached, checks = [], [], []
            page.u = Fake(GetWindowThreadProcessId=lambda *_: 9, AttachThreadInput=lambda *_: attached.append(True))
            page.gecko = Fake(ours=lambda _: True, wake=lambda _: not left, why=lambda _: "elsewhere")
            def stay():
                checks.append(1)
                if len(checks) == (2 if where == "second field check" else 1):
                    left.append(True)
            def wait(*_):
                if where == "modifier wait":
                    left.append(True)
                return where == "second field check"
            P.let_go = wait
            why = ""
            try:
                with P.held(stay=None if where == "modifier wait" else stay):
                    raise AssertionError("keyboard joined")
            except pilot.Stop as e:
                why = str(e)
            check("switch during " + where + " stops before sharing keys", why == "elsewhere" and not attached, (why, attached, checks))
    finally:
        page.u, page.gecko = was


def lets_go():
    """He lets go of shift, or takes ctrl, while a press waits for Firefox. What is put back is what he holds then."""
    names, sets = ("AttachThreadInput", "GetKeyboardState", "SetKeyboardState", "GetAsyncKeyState", "SendMessageTimeoutW", "GetWindowThreadProcessId"), []; was = {(x, n): getattr(x, n) for x in (page.u, native.u) for n in names}
    P = page.Page.__new__(page.Page); P.at, P.ripe = dict(window_id=5), lambda: None
    try:
        for what, before, after in (("he lets go of shift", {16}, set()), ("he takes ctrl", set(), {17}), ("he goes on holding alt", {18}, {18})):
            down = set(before); sets.clear()
            def takes(*_): down.clear(); down.update(after); return 1
            fakes = dict(AttachThreadInput=lambda *_: 1, GetKeyboardState=lambda s: [s.__setitem__(k, 0x80) for k in down] and 1, SetKeyboardState=lambda s: sets.append(bytes(s)) or 1, GetAsyncKeyState=lambda k: 0x8000 if k in down else 0, SendMessageTimeoutW=takes, GetWindowThreadProcessId=lambda *_: 1)
            for x in (page.u, native.u): [setattr(x, n, f) for n, f in fakes.items()]
            P.tell(5, 0x201, 1, 0); held = [{k for k in native.HANDS if s[k]} for s in sets]; check(f"a press waits for Firefox, and {what}: the press has none of his keys, and he has what he holds by then", held == [set(), after], held)
    finally: [setattr(x, n, f) for (x, n), f in was.items()]


def sleeping():
    """Other windows cover all of it, and the page sleeps: it is woken, for as long as it is worked on."""
    kept, idle, lights, slow = native.lit, gecko.AWAKE, [], [0]; import contextlib, time
    @contextlib.contextmanager
    def lit(): lights.append(time.monotonic()); yield; lights.append(None)
    class Doc: CurrentIsOffscreen = property(lambda s: not (lights and lights[-1] and time.monotonic() - lights[-1] >= slow[0]))
    native.lit, gecko.AWAKE = lit, .4
    try:
        check("a page that shows is left as it is", gecko.rouse(0, Fake(CurrentIsOffscreen=False)) and not lights and not gecko.light[0])
        slow[0] = .15; doc, t = Doc(), time.monotonic(); check("one that sleeps is woken, and that is waited for", gecko.rouse(0, doc) and .15 <= time.monotonic() - t < .6 and not doc.CurrentIsOffscreen)
        for _ in range(6): time.sleep(.15); gecko.rouse(0, doc)
        check("  it stays awake while something is done there, and is woken only once", len(lights) == 1 and not doc.CurrentIsOffscreen, lights)
        time.sleep(1); check("  a while after that it can sleep again", len(lights) == 2 and lights[-1] is None and not gecko.light[0], lights)
        slow[0] = 9; check("one that does not wake up: that is said", not gecko.rouse(0, doc, .1)); time.sleep(1); check("  and it does not go on for ever", not gecko.light[0] and lights[-1] is None)
        n = []; Shy = type("Shy", (), dict(CurrentIsOffscreen=property(lambda s: n.append(1) or len(n) != 2))); check("he goes to another tab right after it woke up: that one is not awake", not gecko.rouse(0, Shy())); time.sleep(.8)
        first, second, was = Fake(n=1), Fake(n=2), (page.showing, page.fox, gecko.rouse, page.behind); shown = iter([first, second]); page.showing, page.fox, gecko.rouse, page.behind = lambda *_: next(shown), lambda _: True, lambda h, doc: doc is second, lambda doc: True
        try: check("  and the page of the tab he is in now is read", page.awake(None, 5) is second)
        finally: page.showing, page.fox, gecko.rouse, page.behind = was
    finally: native.lit, gecko.AWAKE = kept, idle


def keys():
    """Firefox makes the letter of enter, tab, escape and backspace by itself, also when the key is handed over to it. With one beside it, enter sent a form twice."""
    was = page.gecko.ours, page.Page.held, page.u.SendMessageTimeoutW, page.Page.stir, page.u.SendNotifyMessageW, page.u.PostMessageW
    P = page.Page.__new__(page.Page); P.at, P.url, P.body, P.writes_in, P.loading, P.ripe, P.aimed = dict(window_id=5), "", [], lambda: None, lambda: False, lambda: None, lambda: None
    def held(self, held=(), stay=None, minds=()):
        if stay:
            stay()
        return contextlib.nullcontext()
    page.Page.held, page.Page.stir, page.u.SendMessageTimeoutW = held, lambda self: None, lambda h, message, a, b, *_: message and did.append((message, a)) or 1
    page.u.SendNotifyMessageW = page.u.PostMessageW = page.u.SendMessageTimeoutW
    try:
        for whose, own in (("Firefox", True), ("Chrome", False)):
            page.gecko.ours = lambda _: own
            for what, do, code, letter in (("enter", lambda: P.key("enter"), 13, 0 if own else 13), ("shift+enter", lambda: P.chord("shift+enter"), 13, 0 if own else 13), ("tab", lambda: P.key("tab"), 9, 0 if own else 9), ("backspace", lambda: P.key("backspace"), 8, 0 if own else 8),
                                           ("space", lambda: P.key("space"), 32, 32), ("a letter that is a shortcut", lambda: P.chord("j"), 74, 106), ("left", lambda: P.key("left"), 37, 0)):
                did = []; do(); check(f"{whose} gets {what} once", did == [(0x100, code), *[(0x102, letter)] * bool(letter), (0x101, code)], did)
            for action in (lambda check: P.key("backspace", stay=check), lambda check: P.chord("shift+enter", stay=check)):
                did = []
                def moved():
                    raise page.Moved("another box")
                try: action(moved)
                except page.Moved: pass
                check(f"{whose} gets no key if the cursor moves while waiting", not did, did)
        page.gecko.ours, P.quit, P.hears = lambda _: False, lambda: bool(did), lambda: True
        for text, want in (("Dear Ada", [ord("D")]), ("\U0001f375 tea", [0xd83c, 0xdf75])):
            did = []
            try: P.chars(text, True); stopped = False
            except pilot.Stop: stopped = True
            check(f"stop after the first letter of {text!r} in Chrome leaves it whole and nothing more", stopped and did == [(0x102, x) for x in want], did)
        del P.hears
        for key, code in (("enter", 13), ("space", 32)):
            for own in (False, True):
                page.gecko.ours = lambda _: own
                did = []
                def delayed(h, message, a, b, *_):
                    if message:
                        did.append((message, a))
                    return int(not did or did[-1][0] != 0x101)
                page.u.SendMessageTimeoutW = delayed
                from unittest.mock import patch
                with patch.object(page.u, "IsWindow", lambda *_: 1):
                    P.key(key)
                check(f"{key}, Firefox={own}: a late acknowledgement cannot repeat key-up",
                      did == [(0x100, code)] + [(0x102, code)] * (not own or code == 32) + [(0x101, code)], did)
    finally: page.gecko.ours, page.Page.held, page.u.SendMessageTimeoutW, page.Page.stir, page.u.SendNotifyMessageW, page.u.PostMessageW = was


def boxed(text="", high=20, front=True, aria="", keeps=True, mine=True, stays=True, **more):
    """A page with one box, with the real lines(), write() and undo around it. keeps: a shift+enter is a new line in there. mine: a press on it brings the cursor there. stays: he does not go to another box right after it."""
    P, at = page.Page.__new__(page.Page), [text]; P.at, P.body, P.spaced, P.app, P.title, P.did, P.front = dict(window_id=5), [], False, "firefox.exe", "Forum", [], front
    el = Fake(CurrentAriaProperties=aria, GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(DocumentRange=Fake(Select=lambda: at.__setitem__(0, "")))))
    P.row = dict(id=1, role="Edit", label="Message", hint="", value=text, plain=False, is_password=False, at=(0, 0, 400, high), el=el) | more; P.rows = {1: P.row}
    def aimed():
        if not front: raise pilot.Stop("Use set with the number of the box")
    def chars(x, sure=False): aimed(); at[0] += x
    def chord(keys): P.did.append(keys); at[0] += dict([("shift+enter", "\n" if keeps else " "), ("ctrl+v", "1 Mill Lane\nOldtown")]).get(keys, "")
    def put(r, value): P.did.append("anew"); at[0] = value
    P.value_of, P.point, P.tap, P.quit, P.aimed, P.chars, P.chord, P.put, P.cursor, P.read = lambda r: at[0].strip(), lambda r: (1, 1), lambda *_: None, lambda: False, aimed, chars, chord, put, lambda: P.row, lambda: P
    P.writes_in, P.took_cursor, P.cursor_in = lambda: None, lambda *_: mine, lambda *_: stays
    return P


@quickly(page)
def newlines():
    """Firefox does not say whether a box has lines. No line break gets lost where that can be known, and shift+enter sends no form where it cannot."""
    import rewrite, undo
    was, scale, fox, now = (page.gecko.ours, page.u.GetDpiForWindow, page.gecko.wake, page.knobs.mixed), [96], [True], [True]
    page.gecko.ours, page.u.GetDpiForWindow, page.gecko.wake, page.knobs.mixed = lambda _: fox[0], lambda _: scale[0], lambda _: now[0], lambda el: links
    letter, short, links = "Dear Ada,\n\nthe garden is ready.\n- roses\n- tulips\n\nYours, Tom", "Dear Ada, all is ready.", False
    try:
        for what, want, dpi, box in (("a line break in it", True, 96, boxed(letter)), ("a high empty one", True, 96, boxed(high=200)), ("a low empty one", False, 96, boxed(high=40)), ("a high one to search in", False, 96, boxed(high=200, label="Search the forum")),
                                     ("a password", False, 96, boxed(high=200, is_password=True)), ("one line on a screen with large letters", False, 192, boxed(high=120)), ("an editor of the page's own", True, 96, boxed(high=40, plain=True)), ("a drop-down", False, 96, boxed(high=200, role="ComboBox"))):
            scale[0] = dpi; check(f"does it take a new line: {what}: {want}", box.lines(box.row) is want, box.lines(box.row))
        for what, said, want, box in (("a low empty one", 0x200, True, boxed(high=40, web=True)), ("a high one", 0x2000, False, boxed(high=200, web=True)), ("one that has a line break in it", 0x2000, False, boxed(letter, web=True)), ("a high one, and nothing is said", 0, True, boxed(high=200, web=True))):
            box.states = lambda r: said; check(f"  what it tells screen readers comes first: {what}: {want}", box.lines(box.row) is want, box.lines(box.row))
        fox[0], box, high = False, boxed(aria="multiline=true"), boxed(letter, high=200); check("  Chrome says it itself, and nothing is guessed there", box.lines(box.row) and not high.lines(high.row)); fox[0] = True

        def back(box, part, old, want):
            now[0] = box.front
            try: undo.swap(box, box.row, part, old, want, False, want if part else None); return box.value_of(box.row)
            except Exception as e: return f"{type(e).__name__}: {e}"
        for what, box, part, old, want, how in (("all of it", boxed(short), None, letter, letter, "shift+enter"), ("while he is in another window of it", boxed(short, front=False), None, letter, letter, "anew"), ("one line", boxed(short), None, "Dear Ada", "Dear Ada", ""),
                                                ("only my part, while he is in another window of it", boxed("Hi.\n" + short, front=False), short, "", "Hi.\n", "anew")):
            got = back(box, part, old, want); check(f"\"undo that\" in Firefox, {what}: his text with its lines", got == want.strip() and set(box.did) == {how} - {""}, (got, box.did))
        box = boxed(short, mine=False); got = back(box, None, letter, letter); check("  the press on the box is lost: it gets its whole text, and no letter goes to where he was writing", got == letter and box.did == ["anew"], (got, box.did))
        box = boxed(short, stays=False); got = back(box, None, letter, letter); check("  he goes to another box right after the press: nothing is typed and nothing taken away", got.startswith("Held") and "went to another box" in got and not box.did, (got, box.did))
        links = True; box = boxed("Hi.\n" + short, mine=False); got = back(box, short, "", "Hi.\n"); links = False; check("  and one with links is left alone", got.startswith("Held") and "did not take the cursor" in got and not box.did, (got, box.did))
        links = True; box = boxed("Hi.\n" + short, front=False); got = back(box, short, "", "Hi.\n"); links = False; check("  where links would be lost it is left alone, and he is told what to do", got.startswith("Held") and "Go to the one with the text" in got and not box.did, (got, box.did))
        fox[0] = False; got = back(boxed(short), None, letter, letter); check("  the words without their line breaks are not called back", "but not the line breaks" in got, got); fox[0] = True

        now[0], S, copied = True, system.System.__new__(system.System), "1 Mill Lane\nOldtown"
        lost = boxed(high=40, mine=False); S.clip, S.host = Fake(look=lambda: ("text", "Oldtown"), past=[]), Fake(terppilot=Fake(risk=lambda *_: None, past=None))
        lost.rows[1]["web"] = True
        try: S.do_paste(dict(id=1), lost); said = ""
        except Exception as e: said = str(e)
        check("\"paste it into the message\" in Firefox, and the press on it is lost: nothing is pasted", "did not take the cursor" in said and not lost.did and not lost.value_of(lost.row), (said, lost.did))
        for text in ("Oldtown", copied):
            lost = boxed(high=40, stays=False); lost.rows[1]["web"] = True; S.clip = Fake(look=lambda t=text: ("text", t), past=[])
            try: S.do_paste(dict(id=1), lost); said = ""
            except Exception as e: said = str(e)
            check(f"  he goes to another box right after the press: {'typed' if text != copied else 'pasted'} text does not follow him", "another box" in said and not lost.did and not lost.value_of(lost.row), (said, lost.did))
        for what, text, box, did in (("two lines", copied, boxed(high=40), ["ctrl+v"]), ("one line and the end of it", "Oldtown\r\n", boxed(high=40), []), ("two lines, while he is in another window of it", copied, boxed(high=40, front=False), ["Stop"])):
            S.clip, S.host = Fake(look=lambda t=text: ("text", t), past=[]), Fake(terppilot=Fake(risk=lambda *_: None, past=None))
            try: S.do_paste({}, box)
            except pilot.Stop: box.did.append("Stop")
            check(f"\"paste it here\" in Firefox, {what}", box.did == did and (did == ["Stop"] or box.value_of(box.row) == text.strip()), (box.did, box.value_of(box.row)))
        box = rewrite.dictate.Box.__new__(rewrite.dictate.Box)
        box.many, box.page, box.hwnd, box.window, box.el = False, True, None, boxed(), None
        box.row = box.window.row
        M = rewrite.Marked.__new__(rewrite.Marked)
        M.why, M.box = "", box
        got = M.write("- one\n- two")
        check("\"make it a list\" in a low box: not called a box of one line", "cannot tell" in got, got)
        box.row["is_password"] = True
        got = M.write("- one\n- two")
        check("a password box is refused before trying a new line", got == rewrite.PRIVATE, got)
    finally: page.gecko.ours, page.u.GetDpiForWindow, page.gecko.wake, page.knobs.mixed = was


def behind():
    """While he is in another window of the same Firefox no address can be typed. No tab is opened for nothing: the window comes to the front for that long, or he is told why not. Behind another program it stays there."""
    import gdocs, habits, onair, threading
    from contextlib import contextmanager
    was, now, did = (native.u.GetForegroundWindow, gaming.games.at, habits.by_hand, gecko.elsewhere), [6], []; native.u.GetForegroundWindow, gaming.games.at, habits.by_hand = lambda: now[0], lambda h: "Chess" * (h == 8), lambda *_: False
    gecko.elsewhere = lambda h: now[0] in (6, 7) and h != now[0]
    class Desk:
        front, deaf = 6, False
        def windows(self): return [dict(window_id=h, app_name="") for h in (5, 6, 7, 8)]
        def front_of(self, x):
            did.append(f"up {x['window_id']}"); self.front = x["window_id"]
            if self.deaf: raise pilot.Stop("Windows kept another window in front")
            now[0] = x["window_id"]
    O, G = onair.Onair.__new__(onair.Onair), gdocs.Gdocs.__new__(gdocs.Gdocs); fox = Fake(fox=True, at=dict(window_id=5), url=gdocs.HOST + "/spreadsheets/d/abc/edit", doc=None, steady=lambda: None, glimpse=lambda: 1); chrome = Fake(**{**vars(fox), "fox": False})
    @contextmanager
    def aside(window, url):
        did.append("tab"); then()
        try: yield Fake()
        finally: did.append("shut")
    O.looks, O.window, O.aside, O.form, O.note, O.says = None, lambda site: browser, aside, lambda *_: "form", lambda **_: None, lambda *_: ("Title", "Chess"); O.lock = G.lock = threading.RLock(); O.state = dict(site="twitch", name="ada")
    G.wrote, G.fits, G.aside = (None, 0, {}), lambda _: (gdocs.HOST, "document", ""), lambda *_: did.append("tab") or then()
    ok, none = ["up 5", "tab", "shut", "up 6"], []
    try:
        for what, browser, start, live, deaf, then, want, end in (
                ("under another window of it: up, and that one comes back", fox, 6, "", False, lambda: None, ok, 6), ("under a game that others see as well: stays there", fox, 8, "you are live", False, lambda: None, ok[1:3], 8), ("under another window of it while others see his screen: said, and nothing opens", fox, 6, "you are live", False, lambda: None, none, 6),
                ("he went somewhere else meanwhile: he stays there", fox, 6, "", False, lambda: now.__setitem__(0, 7), ok[:3], 7), ("Windows keeps another one in front: no tab", fox, 6, "", True, lambda: None, ["up 5", "up 6"], 6),
                ("it is in front already", fox, 5, "", False, lambda: None, ok[1:3], 5), ("Chrome stays behind, over a game as well", chrome, 8, "you are live", False, lambda: None, ok[1:3], 8)):
            for part, look in (("his stream title", lambda: O.look("twitch")), ("a Google document", lambda: G.whole(browser))):
                now[0], did[:], d, G.kept = start, [], Desk(), {}; d.front, d.deaf = start, deaf; O.host = G.host = Fake(desktop=d, addons=dict(veil=Fake(why=live)))
                try: look(); said = ""
                except onair.Trouble as e: said = str(e)
                wants = [x for x in want if x != "shut" or part != "a Google document"]
                check(f"{part}, Firefox {what}", did == wants and now[0] == end and ("another window of Firefox" in said) == ("tab" not in want) and (d.front == start or end == 7), (did, now, said, d.front))
        now[0], did[:], browser, then = 6, [], fox, lambda: None; O.host = Fake(desktop=Desk(), addons={}, engaged=False, log=lambda *_, **k: None, push=lambda **_: did.append("told")); O.off = Fake(is_set=lambda: False, wait=lambda _: None); O.browsers = lambda: [fox]
        tabs, page.tabs = page.tabs, lambda _: [1]
        try: O.looks = t = threading.Thread(target=O.first_look, args=("twitch",)); t.start(); t.join(5)
        finally: page.tabs = tabs
        check("he goes live while he is in another window of it: nothing comes up and no tab opens, he did not ask for it", not did and not t.is_alive(), did)
    finally: native.u.GetForegroundWindow, gaming.games.at, habits.by_hand, gecko.elsewhere = was


def honest():
    """What Firefox does not tell is not said to him as a fact."""
    was, did = (page.gecko.ours, page.u.PostMessageW), []; page.gecko.ours, page.u.PostMessageW = lambda _: True, lambda *a: did.append("wheel") or 1
    try:
        rows = [dict(id=1, role="Text", label="Ada", focused=True)]; P = page.Page.__new__(page.Page); P.at, P.doc = dict(window_id=5), None; front, gecko.active = gecko.active, lambda _: False
        try: check("behind other windows nobody knows where its cursor is, and that is not the same as nowhere", P.writes_in() is None)
        finally: gecko.active = front
    finally: page.gecko.ours, page.u.PostMessageW = was


def trees():
    rule = lambda p, v: {page.CLASS: lambda e: e.CurrentClassName == v, page.KIND: lambda e: e.CurrentControlType == v, page.AUTO: lambda e: e.id == v}[p]
    a = Fake(CreatePropertyCondition=rule, CreateAndCondition=lambda x, y: lambda e: x(e) and y(e), document=rule(page.KIND, 50030), tab=rule(page.KIND, 50019), edit=rule(page.KIND, 50004), CompareElements=lambda x, y: x is y, wanted=None, ControlViewWalker=Fake(GetParentElement=lambda e: e.up), RawViewWalker=Fake(GetParentElement=lambda e: e.up), CreateTrueCondition=lambda: lambda e: True, raw=None, showing=lambda e: True, visible=lambda e: True)
    doc = lambda name, url, *kids, **k: El(50030, name, kids, url, **k)

    def ask(root, call, fox=False, kind="Chrome_WidgetWin_1"):
        a.ElementFromHandle = lambda _: root; was = page.client, page.panes, native.kind, gecko.ours, page.rows_of, page.frame_of; page.Known.windows.pop(5, None)
        page.client, page.panes, native.kind, gecko.ours, page.frame_of = lambda: a, lambda _: [], lambda _: kind, lambda _: fox, lambda _: (0, 0, 9, 9)
        try: return call(root)
        finally: page.client, page.panes, native.kind, gecko.ours, page.rows_of, page.frame_of = was

    def tabs_of(root):
        page.rows_of = lambda *_: []; page.tabs(5); return page.Known.of(5).strip
    mail, news = doc("Mail", "https://mail.test/"), doc("News", "https://news.test/", El(50019, "Overview", cls="MuiTab-root Tab"), El(50019, "Prices", cls="MuiTab-root Tab"))
    # Vivaldi: its own window is a page with the title of the window, and the page he sees stands in it
    side, frame_ = doc("News", "https://news.test/panel"), doc("Ad", "https://ad.test/"); news.kids.append(frame_); frame_.up = news
    row = El(50018, "Tabs", [El(50019, "News", cls="tab-wrapper active"), El(50019, "Mail", cls="tab-wrapper")], cls="tab-strip"); at = El(50004, "Address", url="https://news.test/", cls="UrlBar-UrlField url", id="urlFieldInput")
    ui = lambda *parts: El(50032, "News - Vivaldi", [doc("News - Vivaldi", page.VIVALDI + "window.html", *parts)]); deck_ = El(50030, "", [El(50030, "", [news], id="17")], id="webview-container")
    check("Vivaldi: the page is taken and not the window around it, nor a page at its side", ask(ui(row, side, deck_), lambda r: page.showing(r, 5)) is news)
    check("Vivaldi: its page is not there yet, so there is none", ask(ui(row), lambda r: page.showing(r, 5)) is None)
    check("Vivaldi: its tabs are the browser's", ask(ui(row, deck_), tabs_of) is row and ask(ui(deck_, row), tabs_of) is row)
    check("Vivaldi: tabs on the page he reads are not", ask(ui(deck_), tabs_of) is None)
    def slow(root):
        """The first look comes before the window has described its tabs."""
        page.rows_of = lambda found, *_: [dict(label=e.CurrentName, selected=False) for e in map(found.GetElement, range(found.Length))]
        kids = root.kids[0].kids; tabs, root.kids[0].kids = kids[0], kids[1:]; one = page.tabs(5); root.kids[0].kids = kids; return one, [t["label"] for t in page.tabs(5)]
    got = ask(ui(row, deck_), slow); check("Vivaldi: tabs that come up a moment later are found by the next look", got == ([], ["News", "Mail"]), got)
    P, gaps = page.Page.__new__(page.Page), []; P.at = dict(window_id=5); P.tap = lambda x, y, hwnd=None, pause=.012: gaps.append((x, y, pause)); P.click(dict(web=False, role="TabItem", selected=True, el=Fake(CurrentBoundingRectangle=Fake(left=100, top=6, right=280, bottom=36), CurrentIsOffscreen=False)))
    check("a tab is pressed without a pause, or a mouse that moves meanwhile drags it out of the window", gaps == [(182, 21, 0)], gaps)
    def read(root):
        """A whole look at the window, as each request takes it."""
        P = page.Page.__new__(page.Page); P.at = dict(window_id=5); P.allow = lambda *_: None; P.now = lambda: 0; P.paints_in = lambda _: False; P.choices, P.painted = lambda: [], {}
        page.rows_of = lambda found, *_: [dict(id=i, role="Button", label=e.CurrentName, value="", focused=False, selected=False, at=(0, 0, 9, 9), el=e) for i, e in enumerate(map(found.GetElement, range(found.Length)))]
        real, page.tidy, page.bubbles = (page.tidy, page.bubbles), lambda rows: rows, lambda _: []
        try: P.once(); return P.url, [r["label"] for r in P.body]
        finally: page.tidy, page.bubbles = real
    note, panel = doc("Note", "https://note.test/", El(50000, "Milk")), doc("Search", "https://search.test/", *[El(50000, f"Hit {i}") for i in range(9)])
    for x in (note, panel): x.CurrentBoundingRectangle = Fake(left=0, top=0, right=9, bottom=9)
    got = ask(ui(row, panel, El(50030, "", [note], id="webview-container")), read); check("Vivaldi: a page with next to nothing on it is not swapped for a panel at its side", got == ("https://note.test/", ["Milk"]), got)
    empty, full = doc("", "https://app.test/"), doc("Board", "https://app.test/board", *[El(50000, f"Card {i}") for i in range(9)])
    for x in (empty, full): x.CurrentBoundingRectangle = Fake(left=0, top=0, right=9, bottom=9)
    got = ask(El(50032, "Board", [empty, full]), read); check("an app that stacks its pages: the one with something on it", got[0] == "https://app.test/board" and len(got[1]) == 9, got)
    fake = El(50004, "Search", cls="UrlBar-UrlField Omnibox"); page_ = doc("News", "https://news.test/", fake)
    check("Vivaldi: its address field, and never a field on a page", ask(ui(deck_, at), lambda r: page.field(5)) is at and ask(ui(El(50030, "", [page_], id="webview-container")), lambda r: page.field(5)) is None)
    for name, cls in (("Opera", "AddressTextfieldView"), ("Brave", "BraveOmniboxViewViews"), ("Chrome", "OmniboxViewViews")):
        el = El(50004, url="https://news.test/", cls=cls); check(f"{name}: its address field", ask(El(50032, "News", [doc("News", "https://news.test/", El(50004, cls=cls)), El(50021, "", [el])]), lambda r: page.field(5)) is el)
    # Opera: the first tab can stand in a group
    corner = El(50019, "GX Corner", cls="TabGx"); bar = El(50018, "", [El(50026, "", [corner], cls="TabGroupViewGx"), El(50019, "News", cls="TabGx")], cls="TabBarGx")
    check("Opera: all of its tabs and not only those of the first group", ask(El(50032, "News", [bar, news2 := doc("News", "https://news.test/")]), tabs_of) is bar)
    check("a browser whose row of tabs is no such part: what they stand in", ask(El(50032, "News", [inner := El(50033, "", [El(50019, "News", cls="Tab")])]), tabs_of) is inner)
    # Opera shows its own list of files before the window of Windows
    def all_files(*kids):
        real, w_ = (pickers.u.EnumWindows, pickers.u.GetWindow, pickers.u.IsWindowVisible), El(50032, "", kids); pickers.u.EnumWindows, pickers.u.GetWindow, pickers.u.IsWindowVisible = lambda f, _: f(9, 0), lambda h, _: 5, lambda _: 1
        try: return ask(w_, lambda _: pickers.all_files(5))
        finally: pickers.u.EnumWindows, pickers.u.GetWindow, pickers.u.IsWindowVisible = real
    tile, gx = El(50026, cls="Tile_tile__x App_showAllTile__+R"), El(50000, "Show all files", cls="GxButton")
    check("Opera: its own list of files leads to all files", all_files(El(50032, cls="EasyFilesViewWebPopup", kids=[El(50026, cls="Tile_tile__x"), tile])) is tile and all_files(El(50033, cls="EasyFilesViewGx", kids=[gx, El(50000, "Close this popup", cls="GxButton")])) is gx)
    check("  and nothing is pressed in another window of Opera's", all_files(El(50033, cls="SomethingGx", kids=[gx])) is None)
    # private windows: each browser says it in its own way
    def shut(app, *kids, name="x"):
        was = privacy.program, page.modern, page.wake, time.sleep; privacy.program, page.modern, page.wake, time.sleep = lambda _: app, lambda _: True, lambda _: None, lambda _: None
        real, native.u.GetWindowThreadProcessId = native.u.GetWindowThreadProcessId, lambda *_: 1
        try: return ask(El(50032, name, kids), lambda r: sent.veiled(5))
        finally: (privacy.program, page.modern, page.wake, time.sleep), native.u.GetWindowThreadProcessId = was, real
    for app, cls, tail, more in (("chrome.exe", "BrowserRootView", " - Google Chrome", " (Incognito)"), ("msedge.exe", "BrowserRootView", " - [InPrivate] - Microsoft\u200b Edge", ""), ("brave.exe", "BraveBrowserRootView", " - Brave", " (Private)"), ("opera.exe", "RootView", " - Opera", " (Private)")):
        check(f"{app}: a usual window is none, a private one is", (more == "" or shut(app, El(50033, "News" + tail, cls=cls)) is False) and shut(app, El(50033, "News" + tail + more, cls=cls)) is True)
    check("Opera: a window that is not known to be a usual one counts as private", shut("opera.exe", El(50033, "Easy Files view", cls="RootView")) and shut("opera.exe"))
    field = lambda *more: doc("News", page.VIVALDI + "window.html", El(50021, "", [El(50026, "", [at], cls="UrlField"), *more], cls="toolbar toolbar-mainbar")); badge = El(50026, cls="UrlBar-PrivateWindowIndicator")
    check("Vivaldi: the badge beside its address field", shut("vivaldi.exe", field()) is False and shut("vivaldi.exe", field(badge)) is True); check("  no field to be seen: it counts as private", shut("vivaldi.exe", doc("News", page.VIVALDI + "window.html")) is True)
    check("  a badge on a page he reads says nothing", shut("vivaldi.exe", field(), El(50032, "", [doc("News", "https://news.test/", El(50026, cls="UrlBar-PrivateWindowIndicator"))])) is False)
    # a tab strip behind the page, as with tabs on the side, and a page with tabs of its own
    side = El(50019, "News", cls="EdgeTab"); pane = El(50018, "", [side]); news2 = doc("News", "https://news.test/", El(50019, "Prices", cls="MuiTab-root Tab"))
    check("tabs on the side: the browser's own are found behind the page", ask(El(50032, "News - Brave", [news2, pane]), tabs_of) is pane)
    news3 = doc("News", "https://news.test/", El(50019, "Prices", cls="MuiTab-root Tab"))
    check("an app window without tabs has none, whatever the page calls its own", ask(El(50032, "News", [news3]), tabs_of) is None)


def real():
    """A window of Firefox as it was read in the real one. It keeps the pages of all its tabs in the window, marks the one in front, and has its own names for things."""
    a = Fake(CreatePropertyCondition=lambda p, v: {page.AUTO: lambda e: e.CurrentAutomationId == v, page.KIND: lambda e: e.CurrentControlType == v, page.CLASS: lambda e: v in e.CurrentClassName}[p], CreateTrueCondition=lambda: lambda e: True, document=lambda e: e.CurrentControlType == 50030,
             tab=lambda e: e.CurrentControlType == 50019, wanted=None, RawViewWalker=Fake(GetParentElement=lambda e: e.up), ControlViewWalker=Fake(GetParentElement=lambda e: e.up), CompareElements=lambda x, y: x is y)
    a.CreateAndCondition = lambda x, y: lambda e: x(e) and y(e)
    class Part(El):
        CurrentFrameworkId, CurrentIsKeyboardFocusable, text = "Gecko", False, False
        def __init__(self, *k, **o): super().__init__(*k, **o); self.CurrentAutomationId = self.id or ""
        def GetCurrentPropertyValue(self, p): return {page.HASTEXT: self.text, gecko.WHO: self.url, page.PICKED: self.off}.get(p, self.url)
        def FindAll(self, how, rule):
            hits = [x for x in (self.kids if how == 2 else ([self] if how == 7 else []) + self.every()) if rule(x)]; return Fake(Length=len(hits), GetElement=hits.__getitem__)
    was = page.client, native.kind, privacy.program, page.frame_of, page.rows_of; kind, app, who = ["MozillaWindowClass"], ["firefox.exe"], ["[pid:1,providerId:0x0 Main(parent link):Unidentified Provider (unmanaged:xul.dll)]"]
    window = Part(50032, "News"); a.ElementFromHandle = lambda _: Fake(GetCurrentPropertyValue=lambda p: who[0] if p == gecko.WHO else "Gecko") if p_only[0] else window; p_only = [True]
    page.client, native.kind, privacy.program, page.frame_of = lambda: a, lambda _: kind[0], lambda _: app[0], lambda _: (0, 0, 9, 9)
    def fresh(): gecko.known.clear(); page.Known.windows.pop(5, None)
    try:
        fresh(); check("Firefox: one that describes itself is worked like a browser", page.fox(5) and page.modern(5) and page.browser(5))
        fresh(); who[0] = "[pid:1,providerId:0x0 Main:Microsoft: MSAA Proxy (unmanaged:uiautomationcore.dll)]"; check("  an older one, or one where that is switched off, like an ordinary program", not page.fox(5) and not page.modern(5) and page.tabs(5) == [])
        who[0] = "(unmanaged:xul.dll)"; later = page.fox(5); gecko.known.update({x: (False, 0) for x in gecko.known}); check("  a no is asked again after a moment, it may have been busy starting", not later and page.fox(5))
        fresh(); app[0] = "thunderbird.exe"; check("  and so are other programs made of the same parts", not page.fox(5)); app[0] = "firefox.exe"; fresh(); page.fox(5); p_only[0] = False
        # the page in front
        frame_ = Part(50030, "Ad", url="https://ad.test/"); news = Part(50030, "News", [box := Part(50004, "Search"), frame_], url="https://news.test/"); mail = Part(50030, "Mail", [Part(50000, "Send")], url="https://mail.test/")
        tools, ask = Part(50030, "Inspector", url=""), Part(50033, "", [Part(50000, "OK")], cls="dialogFrame"); holder = lambda front, *kids: Part(50033, "", kids, cls="browserSidebarContainer" + " deck-selected" * front)
        back, front = holder(False, mail), holder(True, tools, news, ask); deck = Part(50033, "", [back, front], id="tabbrowser-tabpanels"); strip = Part(50018, id="tabbrowser-tabs", kids=[t1 := Part(50019, "Mail", cls="tabbrowser-tab"), t2 := Part(50019, "News", cls="tabbrowser-tab", off=True)])
        window.kids = [strip, deck]; strip.up = deck.up = window
        got = page.in_front(window, 5); check("Firefox: the page in front, though the one behind and the developer tools come first", got[0] is news and page.showing(window, 5) is news, got[0] and got[0].CurrentName)
        check("  a message box of that page, and none of another tab's", got[1] == [ask]); check("  its pages are those of the tab in front, with what is in them", page.pages_in(window, 5) == [news, frame_])
        check("  what stands on a page behind is known to be out of sight", page.behind(mail.kids[0]) and not page.behind(box) and not page.behind(t1))
        front.CurrentClassName = "browserSidebarContainer"; check("  none is in front: no page, and not just any", page.in_front(window, 5) == (None, [])); front.CurrentClassName += " deck-selected"
        # the tabs, and whether he went to another one
        page.rows_of = lambda found, *_: [dict(id=i, label=e.CurrentName, selected=e.off, el=e) for i, e in enumerate(map(found.GetElement, range(found.Length)))]
        check("Firefox: its tabs", [t["label"] for t in page.tabs(5)] == ["Mail", "News"]); gone = page.turned(5); one = gone(); t2.off, t1.off = False, True; check("  he went to another one: known at once, before the title changes", (one, gone()) == (False, True))
        page.Known.windows.pop(5, None); window.kids, V = [deck], page.Page.__new__(page.Page); V.at, V.tabs, V.doc = dict(window_id=5), page.tabs(5), news; gone, stays = page.turned(5), []; stays += [gone(), V.other_tab()]
        front.CurrentClassName, back.CurrentClassName, t1.off, t2.off, window.kids = back.CurrentClassName, front.CurrentClassName, True, False, [strip, deck]; page.Known.windows.pop(5, None)
        check("  a video fills the screen, and there is no row of tabs: it is known all the same when he goes to another one", V.tabs == [] and stays == [False, False] and gone() and V.other_tab(), (len(V.tabs), stays, gone(), V.other_tab()))
        strip.kids, V.tabs, V.doc = [t1, t2], [], None; page.showing(window, 5); stays = [page.turned(5, [], None)(), page.Page.other_tab(V)]; page.Known.of(5).deck, t1.off = None, False; stays += [page.turned(5, [], None)(), page.turned(5)()]; window.kids = []; page.Known.windows.pop(5, None); opening = page.turned(5, [], None); stays.append(opening()); window.kids, t1.off = [strip, deck], True; page.Known.windows.pop(5, None); stays.append(opening())
        check("  it had no row of tabs and no page yet when it was read, or none is chosen: nobody knows, so nothing is typed. The window of the bookmarks has none of both", stays[:5] == [True, True, True, False, False], stays); check("  until it has one: then it was a window that was still opening", stays[5:] == [True], stays)
        page.showing(window, 5); V.tabs, V.doc = [], None; nobodys = page.Page.leaving(V)(), page.Page.other_tab(V); V.tabs = (); shows = page.Page.leaving(V)(), page.Page.other_tab(V); check("  a page that was never read is the one that shows, and one that told nothing when it was read is nobody's", (nobodys, shows) == ((True, True), (False, False)), (nobodys, shows)); V.tabs = []
        # the wheel goes to whatever can be seen at that spot, so it is asked before each turn
        V.doc, seen, turns, real = mail, [5], [], (page.native.at, page.u.PostMessageW); page.native.at = lambda x, y: seen[0]; page.u.PostMessageW = lambda *a: turns.append(a)
        try:
            turn = page.Page.turner(V); turn(3, 4, -120); seen[0] = 9; why = []
            for _ in range(2):
                try: turn(3, 4, -120)
                except page.Stop as e: why.append(str(e))
                seen[0], front.CurrentClassName, back.CurrentClassName = 5, back.CurrentClassName, front.CurrentClassName
        finally: page.native.at, page.u.PostMessageW = real
        import strokes; sent, V.doc, V.tabs = [], mail, []; pen = strokes.Pen(5, gone=page.Page.leaving(V)); real = page.native.at, strokes.u.PostMessageW, strokes.u.GetAsyncKeyState, strokes.gecko.wake; page.native.at, strokes.u.PostMessageW, strokes.u.GetAsyncKeyState, strokes.gecko.wake = lambda x, y: 5, lambda *a: sent.append(a[1]), lambda _: 0, lambda _: True
        try:
            pen.wheel(1, 3, 4); front.CurrentClassName, back.CurrentClassName = back.CurrentClassName, front.CurrentClassName; away = []
            for f in (lambda: pen.wheel(1, 3, 4), lambda: pen.move(3, 4), lambda: pen.press(3, 4), lambda: pen.key("z")):
                try: f()
                except strokes.Trouble as e: away.append("another tab" in str(e))
            pen.send([(0x202, 0, 0)]); front.CurrentClassName, back.CurrentClassName = back.CurrentClassName, front.CurrentClassName; late, strokes.gecko.active = strokes.gecko.active, lambda _: False
            try: pen.key("z"); away.append(False)
            except strokes.Trouble as e: away.append("Firefox" in str(e))
            finally: strokes.gecko.active = late; front.CurrentClassName, back.CurrentClassName = back.CurrentClassName, front.CurrentClassName
        finally: page.native.at, strokes.u.PostMessageW, strokes.u.GetAsyncKeyState, strokes.gecko.wake = real; front.CurrentClassName, back.CurrentClassName = back.CurrentClassName, front.CurrentClassName
        check("  drawing ends as well when he goes to another tab, and what is held down is still let go; nor does a key go to another window of it", sent == [0x20A, 0x202] and away == [True] * 5, (list(map(hex, sent)), away))
        check("  no turn of the wheel goes to a window that came over it, or to another tab", len(turns) == 1 and len(why) == 2 and "lie over" in why[0] and "another tab" in why[1], (len(turns), why)); front.CurrentClassName, back.CurrentClassName = back.CurrentClassName, front.CurrentClassName
        front.CurrentClassName, back.CurrentClassName = back.CurrentClassName, front.CurrentClassName; page.tabs(5)
        new = Part(50018, id="tabbrowser-tabs", kids=[Part(50019, "News", cls="tabbrowser-tab")]); strip.kids, window.kids, new.up = [], [new, deck], window; page.tabs(5); check("  after a full screen video it makes its row of tabs anew: the next look finds it", [t["label"] for t in page.tabs(5)] == ["News"])
        page.rows_of = was[4]
        # what can be written in
        note, head = Part(50026, "Note"), Part(50026, "Reply"); note.CurrentIsKeyboardFocusable = head.CurrentIsKeyboardFocusable = note.text = True; check("Firefox: a box that does not say it is one, and a part that only takes the keyboard", page.editor(note) and not page.editor(head))
        sound = lambda name: Part(50019, "Song", [Part(50000, name, cls="toolbarbutton main-button")]); check("Firefox: a tab that plays something has a button for it", [page.makes_sound(x) for x in (sound("Mute tab"), sound("Unmute tab"), Part(50019, "Song"))] == [True, False, False])
        # a page that has only just come up takes no press
        P, waits = page.Page.__new__(page.Page), []; P.at = dict(window_id=5); nap, page.time = page.time, Fake(sleep=waits.append, perf_counter=lambda: 100.0)
        try:
            for since in (99.99, 99.9, 90): page.Known.of(5).since = since; P.ripe()
        finally: page.time = nap
        check("Firefox: a press waits until the page is old enough to take it", [round(x, 2) for x in waits] == [.14, .05, 0], waits)
    finally: page.client, native.kind, privacy.program, page.frame_of, page.rows_of = was; gecko.known.clear(); page.Known.windows.pop(5, None)
    # labels are boxes in Firefox, and one around its box has in it what he typed there
    row = lambda role, label, at, value="", cls="", **k: dict(dict(role=role, label=label, value=value, at=at, el=Part(50026, label, cls=cls)), **k)
    words_in, page.words_in = page.words_in, lambda el: "Customer"
    try: rows = page.dated([row("Group", "Name", (0, 0, 90, 20)), row("Edit", "Name", (100, 0, 200, 20)), row("Group", "Customer Priya", (0, 30, 300, 50)), row("Edit", "Customer", (100, 28, 200, 54), "Priya"), row("Group", "Orders", (0, 60, 300, 90)), row("Button", "New", (0, 65, 90, 85))])
    finally: page.words_in = words_in
    check("Firefox: the label of a box is text, without what he typed into the box, and a group with a button stays one", [(r["role"], r["label"]) for r in rows] == [("Text", "Name"), ("Edit", "Name"), ("Text", "Customer"), ("Edit", "Customer"), ("Group", "Orders"), ("Button", "New")], rows)
    part_ = lambda n, x, wide: row("Spinner", n, (x, 2, x + wide, 18), cls="datetime-edit-field"); got = page.dated([row("Group", "Due", (0, 0, 200, 20)), part_("Day", 5, 16), part_("Month", 25, 16), part_("Year", 45, 32)])
    check("  the fields of a date are told by what they are and whose", [(r["role"], r["label"], r.get("part")) for r in got] == [("Edit", "Due", None), ("Spinner", "Day Due", "d"), ("Spinner", "Month Due", "m"), ("Spinner", "Year Due", "y")], got)
    cell = lambda n, at, held=False, can=False: dict(row("DataItem", n, at), selected=held, el=Fake(CachedIsKeyboardFocusable=can)); table = lambda **k: [cell("12 13", (0, 0, 60, 20), **k), cell("12", (0, 0, 28, 20)), cell("13", (32, 0, 60, 20), held=True)]
    got = [r["label"] for r in page.dated([row("ListItem", "\u2022 Milk", (20, 0, 90, 20)), row("Text", "\u2022", (0, 0, 20, 20)), row("ListItem", "1. Bread", (20, 30, 90, 50)), row("Text", "1.", (0, 30, 20, 50)), row("Text", "\u2022", (0, 60, 20, 80)), row("Hyperlink", "Eggs", (20, 60, 90, 80))])]
    check("  the dots and numbers in front of a list go, as in Chrome", got == ["Milk", "Bread", "Eggs"], got); got = [[r["label"] for r in page.dated(t)] for t in (table(), table(can=True), table(held=True))]
    check("  and a row that only says again what is in it, unless it can be picked", got == [["12", "13"], ["12 13", "12", "13"], ["12 13", "12", "13"]], got)
    # a box the page does not accept
    def refuses(state, value=""):
        door = {7: Fake(accChild=lambda n: Fake(QueryInterface=lambda _: Fake(accState=lambda _: state)))}; return page.refused(Fake(CurrentFrameworkId="Gecko", GetRuntimeId=lambda: (42, 7, 4, -9), GetCurrentPropertyValue=lambda _: value), door)
    check("Firefox: a box is marked as not valid, but not for being empty from the start", [refuses(0x100000), refuses(0x10100000, "ada"), refuses(0x14100000), refuses(0x14100000, "ada")] == [False, True, False, True])
    # its words come without line ends, and Windows counts an emoji as two letters
    class Range:
        def __init__(self, lines, at=0, all_=True): self.lines, self.at, self.all = lines, at, all_
        def GetEnclosingElement(self): return Fake(CurrentFrameworkId="Gecko")
        def Clone(self): return Range(self.lines)
        def GetText(self, most):
            raw = ("".join(self.lines) if self.all else self.lines[self.at]).encode("utf-16-le"); return raw[:None if most < 0 else 2 * most].decode("utf-16-le", "ignore")
        def MoveEndpointByRange(self, *_): pass
        def ExpandToEnclosingUnit(self, _): self.all = False
        def Move(self, *_): self.at += 1; return self.at < len(self.lines)
    check("Firefox: each paragraph on a line of its own, and the last letter behind an emoji is there", [page.paragraphs(Range(x)) for x in (["Home", "About", "The title"], ["Good \U0001f3ae \u65e5\u672c"], ["\U0001f600\U0001f600", "ok"], ["\ufffc"])] == ["Home\nAbout\nThe title", "Good \U0001f3ae \u65e5\u672c", "\U0001f600\U0001f600\nok", ""])
    import dictate, rewrite
    two = Range(["His own words", "Next line"])
    check("dictation and undo read the same lines in Firefox", dictate.reading(two) == rewrite.entire(two) == "His own words\nNext line")
    # it cannot scroll by so much, only bring a part into view: that one then stands in the middle
    def slid(high, tall, start, to):
        """A page of `high` with a part every `tall`, seen through a window of 1000. Gives how far it is off in the end."""
        at = [start]
        class Row(Part):
            def __init__(self, top): super().__init__(50026); self.top = top
            CachedBoundingRectangle = property(lambda self: Fake(top=self.top - at[0], bottom=self.top + tall - at[0], left=0, right=90))
            def GetCurrentPattern(self, _): return Fake(QueryInterface=lambda _: Fake(ScrollIntoView=lambda: at.__setitem__(0, at[0] if at[0] <= self.top and self.top + tall <= at[0] + 1000 else min(high - 1000, max(0, self.top + tall / 2 - 500)))))
        class Doc(Part):
            CurrentBoundingRectangle = Fake(top=0, bottom=1000, left=0, right=90)
        page_ = page.Slide(Doc(50030, kids=[Row(y) for y in range(0, high - tall + 1, tall)]), Doc(50030)); 
        try: page_.SetScrollPercent(-1, to); return round(abs(at[0] - to / 100 * (high - 1000)))
        except ValueError: return "no"
    real, page.client = page.client, lambda: Fake(CreateTrueCondition=lambda: lambda e: True, glimpse=None)
    try:
        off = {x: slid(*x) for x in ((3000, 100, 0, 50), (3000, 100, 600, 60), (1500, 50, 500, 0), (9000, 300, 4000, 100), (9000, 300, 4000, 0), (20000, 90, 100, 33), (2904, 180, 531, 59.9))}
        short = slid(1500, 100, 0, 40)
    finally: page.client = real
    check("Firefox: a page is scrolled to where it is wanted", all(x < 250 for x in off.values()) and off[9000, 300, 4000, 100] == off[9000, 300, 4000, 0] == 0, off); check("  and it says so when it can only go to the top or the end of it", short == "no", short)


def calls():
    """Firefox has the page of the first tab first, also while he sees another one: the buttons of a call, and the chat of a stream."""
    import meetings, onair
    button = lambda name: Fake(CachedIsEnabled=True, CachedName=name, GetCachedPropertyValue=lambda _: None)
    doc = lambda url, *names: Fake(GetCurrentPropertyValue=lambda _: url, FindFirst=lambda *_: None, FindAllBuildCache=lambda *_: Fake(Length=len(names), GetElement=[button(n) for n in names].__getitem__))
    mail, meet, chat = doc("https://mail.test/", "Compose"), doc("https://meet.google.com/abc", "Turn off microphone (ctrl + d)", "Leave call"), doc("https://www.twitch.tv/popout/ada/chat")
    a = Fake(document=1, wanted=1, RawViewCondition=1, CreateCacheRequest=lambda: Fake(AddProperty=lambda _: None), CreatePropertyCondition=lambda *_: 1, CreatePropertyConditionEx=lambda *_: 1, ElementFromHandle=lambda _: Fake(FindFirst=lambda *_: mail))
    was = page.client, page.showing, meetings.buttons; page.client, page.showing, meetings.buttons = lambda: a, lambda root, h: meet, lambda a: 1
    try:
        call = meetings.Call("Meet", 5, 1, True).look(); check("the buttons of a call are looked for on the page he sees", call.joined, call.parts); page.showing = lambda root, h: chat
        try: got = onair.Onair.seen(5, "twitch")
        except onair.Trouble as e: got = str(e)
        check("and the chat of a stream as well", got == [], got)
    finally: page.client, page.showing, meetings.buttons = was


# ---- the stand-in -------------------------------------------------------------------
NET = Path(os.environ.get("SystemRoot", "C:/Windows"), "Microsoft.NET/Framework64/v4.0.30319")


def window():
    import byname_test
    from hands import Hands
    home = Path(tempfile.mkdtemp(prefix="gecko-")); exe = home / "firefox.exe"
    made = subprocess.run([str(NET / "csc.exe"), "/nologo", "/target:winexe", f"/out:{exe}", f"/lib:{NET / 'WPF'}", "/r:UIAutomationProvider.dll", "/r:UIAutomationTypes.dll", "/r:WindowsBase.dll", str(Path(__file__).with_name("gecko_stand.cs"))], capture_output=True, text=True, creationflags=0x08000000)
    if not exe.exists(): return check("the stand-in was built", False, made.stdout)
    h, started = Hands("gecko"), []; h.call("set_agent_cursor_enabled", enabled=False)

    def start(name, *more):
        p = subprocess.Popen([str(exe), str(home / name), *more]); started.append(p); end = time.time() + 15
        while time.time() < end:
            try: return p, json.loads((home / name).read_text("utf-8"))["window"]
            except (OSError, ValueError): time.sleep(.05)
        raise SystemExit("the stand-in did not start")
    p, hwnd = start("a.json")

    def now(key=None):
        for _ in range(40):
            try: d = json.loads((home / "a.json").read_text("utf-8")); return d if key is None else d[key]
            except (OSError, ValueError): time.sleep(.02)
    try:
        q, over = start("b.json", "private"); native.u.SetForegroundWindow(native.w.HWND(over)); time.sleep(.3)          # another window lies over it, as while he works
        print("in front is", "the other window" if native.u.GetForegroundWindow() == over else "none of the two or the first", flush=True)
        check("it is known as a Firefox that describes itself", gecko.ours(hwnd) and page.modern(hwnd)); D = desktop.Desktop(h, only={p.pid}); D.front = hwnd
        W = D.current(); check("and worked like a page", isinstance(W, page.Page) and W.fox, type(W)); t = time.perf_counter(); W.read(); print(f"      read in {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
        check("which page this is", (W.url, W.title) == ("https://notes.example.com/", "Notes \u2014 Mozilla Firefox"), (W.url, W.title)); check("its text, and not that of a tab behind", "This is Notes" in W.text and "This is Mail" not in W.text and "This is Shop" not in W.text, W.text[:300])
        check("its tabs, the pinned one too", [(t["label"], t["selected"]) for t in W.tabs] == [("Mail", False), ("Notes", True), ("Shop", False)], [(t["label"], t["selected"]) for t in W.tabs])
        check("the numbers are all different", len(W.rows) == len({r["id"] for r in W.rows.values()}) > 10, len(W.rows))
        row = lambda name: next(r for r in W.read().body if r["label"] == name and r["role"] != "Text")

        def job(answer, yes=True, then='done'): return byname_test.job(D.current(), h, answer, yes, D, then)
        id = lambda name: row(name)["id"]
        r, asked, b, said = job(f'set {id("Your name")} "Ada Lovelace"\nset {id("Message")} "see you"\nclick {id("Only Notes")}\ndone')
        d = now(); check("the planner fills two boxes and presses, in the background", d["did"][-1] == "pressed Only Notes" and d["boxes"]["Your name"] == "Ada Lovelace" and native.u.GetForegroundWindow() != hwnd, (r, said, d["did"])); check("  and the other box", d["boxes"]["Message"] == "see you", d["boxes"])
        check("  each once, and nothing was typed blindly", d["did"].count("pressed Only Notes") == 1 and not [x for x in d["did"] if x.startswith(("key", "wheel", "asked"))], d["did"])
        r, asked, b, said = job(f'set {id("Colour")} "blue"\ndone'); check("a drop-down", now("did")[-1] == "chose blue", (r, said, now("did")))
        W = D.current().read()
        try: W.set(row("Shouts"), "quiet"); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("a page that changes what is put in: it does not say done", "'qui'" in wrong, wrong)
        W.add(row("Your name"), "and Charles"); check("something is added behind a text", W.value_of(row("Your name")) == "Ada Lovelace and Charles", W.value_of(row("Your name")))
        W.tap(*W.reach(row("Order"))); r, asked, b, said = job('key "space"\ndone', yes=False); check("the space bar is asked about when it would press a button that is asked about, though the window is behind", asked == ["Order"] and "key 32" not in now("did"), (r, asked, now("did")[-2:]))
        # scrolling: the wheel would go to where his pointer is
        W.scroll("down"); one = now("rolled")[1]; check("scroll goes down most of a screen", 300 < one <= 640 and now("list") == 0, now()["rolled"])
        W.scroll("up"); check("and up again", now("rolled")[1] < one / 3, now("rolled")); W.scroll("bottom"); far = now("rolled")[1]; check("to the end", far > 1500, far)
        try: W.scroll("down"); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("at the end it says so", "bottom" in wrong, wrong); W.scroll("top"); check("to the top, where its first line can be seen", now("rolled")[1] <= 10, now("rolled")); check("the pages behind and the wheel were left alone", now("rolled")[0] == now("rolled")[2] == 0 , now("rolled"))
        W.scroll("down", next(r for r in W.read().body if r["label"] == "Row 2")); check("a list on the page scrolls by itself", now("rolled")[1] <= 10 and now("list") > 100, (now("rolled"), now("list"))); W.read(); check("  and shows what comes next", any(r["label"] == "Row 9" for r in W.body), [r["label"] for r in W.body if "Row" in r["label"]]); W.scroll("top", next(r for r in W.body if r["label"].startswith("Row")))
        hit = W.find("Line 40 of Notes"); check("find brings a line into view", hit and hit["label"] == "Line 40 of Notes" and now("rolled")[1] > 800, (hit and hit["label"], now("rolled"))); W.scroll("top")
        # a question of the page
        n = len(now("did")); r, asked, b, said = job(f'click {id("Ask me")}\nlook', then='fail "stop"'); W = D.current().read(); check("a question over the page is read", "Really delete the whole folder?" in W.asks, W.asks)
        r, asked, b, said = job(f'click {next(r["id"] for r in W.body if r["label"] == "OK")}\ndone', yes=False); check("its OK says what it is about, and a no leaves it", asked and "Really delete" in asked[0] and "answered OK" not in now("did"), (asked, now("did")[n:]))
        r, asked, b, said = job(f'click {next(r["id"] for r in W.read().body if r["label"] == "OK")}\ndone'); check("a yes presses it once", now("did").count("answered OK") == 1 and not D.current().read().asks, (asked, now("did")[n:]))
        # tabs
        r, asked, b, said = job(f'tab {next(t["id"] for t in D.current().read().tabs if t["label"] == "Shop")}\ndone'); W = D.current().read(); check("another tab, and its page", now("tab") == 2 and "This is Shop" in W.text and W.url.endswith("/cart"), (r, said, now("tab"), W.url))
        W.click(row("Order")); check("a button that all pages have is pressed on this one", now("did")[-1] == "pressed Order")
        W.close_tab(); check("closing a tab closes it, and does not press the button for its sound", now("tabs") == 2 and "closed Shop" in now("did") and "muted Shop" not in now("did"), now("did")[-3:])
        # addresses. The window is behind, and still nothing has to come to the front for one
        opened = []; D.opener = lambda url: opened.append(url); at = D.current().read(); want = at.url + "week"
        try: got = D.go(want, False, at)
        except pilot.Stop as e: got = Fake(url=str(e))
        check("an address on the same site goes into the same tab", now("did")[-1] == "went " + want and got.url == want and not opened and now("tabs") == 2, (got.url, opened, now("did")[-2:], now("boxes").get("Search or enter address")))
        real, dictate.focused = dictate.focused, lambda h: h; W = D.current().read(); b = page.field(hwnd).CurrentBoundingRectangle; W.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2); time.sleep(.2)
        check("he can dictate into the address field, and it is known where that goes", dictate.Box.bar(W) and W.typing(), (dictate.Box.bar(W), W.typing()))
        try: D.go(at.url + "blank", False, D.current().read()); W = D.current().read()
        except pilot.Stop as e: W = Fake(url=str(e), body=[])
        check("an empty page stays the page, and the list beside it is not taken for it", W.url.endswith("blank") and not any("Visited" in r["label"] for r in W.body), (W.url, [r["label"] for r in W.body][:9]))
        dictate.focused = real
        privacy.names.list, was = ["example.com"], (privacy.names.list, privacy.names.tests); privacy.names.tests = [("example.com", *privacy.Names.test("example.com"))]
        try: D.current().read(); wrong = ""
        except pilot.Private as e: wrong = str(e)
        finally: privacy.names.list, privacy.names.tests = was
        check("a site he wants left alone is left alone in Firefox, though its title does not say its name", "private" in wrong, wrong)
        check("a private window counts as one, and the other does not", sent.veiled(over) and not sent.veiled(hwnd), (sent.veiled(over), sent.veiled(hwnd)))
    finally:
        for x in started: x.kill(); x.wait()
        h.close(); __import__("shutil").rmtree(home, ignore_errors=True)


if "window" in sys.argv: window()
else: names(); filling(); came(); patience(); first(); ways(); adding(); keys(); opened_by_it(); lost(); pictured(); wanders(); stops(); at_once(); careful(); closing(); another(); leaves(); covered(); early(); waited(); lets_go(); last_window(); sleeping(); newlines(); behind(); honest(); trees(); real(); calls()
print(f"{len(bad)} wrong: {bad}" if bad else "gecko: all good"); sys.stdout.flush(); os._exit(bool(bad))
