"""Browsers made from Chrome that build their window in their own way: Brave, Opera and Vivaldi. The page he sees, the tabs, the address field, and which windows are private.

    python lab/browsers_test.py         the trees of their windows as they were read in the real browsers, without a window
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import native, page, pickers, pilot, privacy, reflex, sent
bad = []


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:700]), flush=True); ok or bad.append(name)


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


class Null:
    """What Windows gives when there is no such part: an empty pointer, and that is not None."""
    def __bool__(self): return False
    def __getattr__(self, name): raise ValueError("NULL COM pointer access")


class El:
    """A part of a window, as page.py asks for it."""
    def __init__(self, kind, name="", kids=(), url="", cls="", id="", off=False):
        self.CurrentControlType, self.CurrentName, self.kids, self.url, self.CurrentClassName, self.id, self.off, self.up, self.CurrentHasKeyboardFocus = kind, name, list(kids), url, cls, id, off, None, False
        for k in kids: k.up = self
    def GetCurrentPropertyValue(self, p): return self.url
    def every(self): return [x for k in self.kids for x in (k, *k.every())]
    def FindAll(self, how, rule): hits = [x for x in (self.kids if how == 2 else self.every()) if rule(x)]; return Fake(Length=len(hits), GetElement=hits.__getitem__)
    def FindFirst(self, how, rule): return next((x for x in self.every() if rule(x)), Null())
    def FindAllBuildCache(self, how, rule, _): return self.FindAll(how, rule)


def trees():
    rule = lambda p, v: {page.CLASS: lambda e: e.CurrentClassName == v, page.KIND: lambda e: e.CurrentControlType == v, page.AUTO: lambda e: e.id == v}[p]
    a = Fake(CreatePropertyCondition=rule, CreateAndCondition=lambda x, y: lambda e: x(e) and y(e), document=rule(page.KIND, 50030), tab=rule(page.KIND, 50019), edit=rule(page.KIND, 50004), CompareElements=lambda x, y: x is y, wanted=None, ControlViewWalker=Fake(GetParentElement=lambda e: e.up), RawViewWalker=Fake(GetParentElement=lambda e: e.up), CreateTrueCondition=lambda: lambda e: True, raw=None, showing=lambda e: True, visible=lambda e: True)
    doc = lambda name, url, *kids, **k: El(50030, name, kids, url, **k)

    def ask(root, call):
        a.ElementFromHandle = lambda _: root; was = page.client, page.panes, native.kind, page.rows_of, page.frame_of; page.Known.windows.pop(5, None)
        page.client, page.panes, native.kind, page.frame_of = lambda: a, lambda _: [], lambda _: "Chrome_WidgetWin_1", lambda _: (0, 0, 9, 9)
        try: return call(root)
        finally: page.client, page.panes, native.kind, page.rows_of, page.frame_of = was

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
    # Two browser windows are waiting for files. One of them has just come to the front.
    p = pickers.Pickers(Fake(desktop=Fake(front=9, allowed=lambda pid: True)))
    was = pickers.u, pickers.tops, pickers.file_window
    pickers.u = Fake(GetWindow=lambda h, _: {9: 6, 8: 5}.get(h), IsWindowEnabled=lambda h: True, GetWindowThreadProcessId=lambda *_: 1)
    pickers.tops, pickers.file_window = lambda: [9, 8], lambda h: h
    try: check("an upload goes only to its own window", p.find(Fake(at=dict(window_id=5))) == 8 and p.find(Fake(at=dict(window_id=7))) is None and p.find(None) == 9)
    finally: pickers.u, pickers.tops, pickers.file_window = was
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
    got = [x for x in ("News - Thorium (Incognito)", "News - Thorium (anonym)", "News - Comet (incógnito)", "News - Thorium (Navigation privée)", "News - Thorium (In incognito)", "News - Thorium (Modo anônimo)", "News - Thorium (Navegação anónima)") if not shut("thorium.exe", El(50033, x, cls="BrowserRootView"))]
    check("a browser made from Chrome that nobody listed: its private window is one", not got, got)
    got = [x for x in ("News - Thorium", "News - Thorium - Work (Berlin)", "What is incognito? - Thorium", "") if shut("thorium.exe", El(50033, x, cls="BrowserRootView"))] + [x for x in ("Notes (private) - Slack", "Plan (Incognito)") if shut("slack.exe", El(50033, x, cls="RootView"))] + [1] * bool(shut("slack.exe"))
    check("  its usual one is none, nor is an app that is no browser", not got, got)
    import outside; was = native.kind, sent.BOOK.shut; native.kind, sent.BOOK.shut = {5: "Chrome_WidgetWin_1", 6: "MozillaWindowClass", 7: "Notepad"}.get, lambda _: True
    try: got = [outside.Outside.secret(h, "thorium.exe", "News") for h in (5, 6, 7)]
    finally: native.kind, sent.BOOK.shut = was
    check("  and other agents do not get to see it", got == [True, True, False], got)
    # Firefox says it in the title, as Mozilla's own translations put it. The Czech one is there for a Firefox and for a browser made from it
    def fox(title):
        was = native.title; native.title = lambda _: title; sent.BOOK.veiled[5] = False            # a window that had another title when it was new
        def look(_): native.kind = lambda _: "MozillaWindowClass"; return sent.veiled(5), sent.BOOK.shut(5)
        real, native.u.GetWindowThreadProcessId = native.u.GetWindowThreadProcessId, lambda *_: 1
        try: return ask(El(50032, title), look)
        finally: native.title, native.u.GetWindowThreadProcessId = was, real; sent.BOOK.veiled.pop(5, None)
    says = ("Navegação privada do Mozilla Firefox", "Mozilla Firefox — navegação privativa", "Mozilla Firefox Navegación privada", "Navigation privée de Mozilla Firefox", "Mozilla Firefox Privater Modus", "Mozilla Firefox Navigazione anonima", "Mozilla Firefox — tryb prywatny", "Приватный просмотр Mozilla Firefox",
            "Приватний перегляд Firefox Developer Edition", "Mozilla Firefox — Yksityinen selaus", "Ιδιωτική περιήγηση Mozilla Firefox", "Anonymní prohlížení Mozilly Firefox", "Anonymní prohlížení — LibreWolf", "Meramban Privat Zen Browser", "Mozilla Firefox - приватно прегледање", "Mozilla Firefox プライベートブラウジング")
    got = [t for x in says for t in (x, "News — " + x) if fox(t) != (True, True)]; check("Firefox: a private window is one in every language", not got, got)
    got = [x for x in ("News — Mozilla Firefox", "Mozilla Firefox", "Download Mozilla Firefox — free — Mozilla Firefox", "How to browse with Firefox - a guide — Firefox Nightly", "News — Zen Browser", "News — Ablaze Floorp", "News — LibreWolf", "Mozilla Firefox - Mozilla Thunderbird", "Library") if fox(x) != (False, False)]; check("  and a usual one is none", not got, got)
    # a tab strip behind the page, as with tabs on the side, and a page with tabs of its own
    side = El(50019, "News", cls="EdgeTab"); pane = El(50018, "", [side]); news2 = doc("News", "https://news.test/", El(50019, "Prices", cls="MuiTab-root Tab"))
    check("tabs on the side: the browser's own are found behind the page", ask(El(50032, "News - Brave", [news2, pane]), tabs_of) is pane)
    news3 = doc("News", "https://news.test/", El(50019, "Prices", cls="MuiTab-root Tab"))
    check("an app window without tabs has none, whatever the page calls its own", ask(El(50032, "News", [news3]), tabs_of) is None)


def says():
    """What a browser writes behind the name of a tab, in the languages this program speaks. The words are those of Chromium's own translations."""
    b = "\u00a0"; song = "Mi canción: uno - YouTube"
    loud = [song + x for x in (" - Audio playing", " – Audiowiedergabe", ": reproducción de audio", f"{b}–{b}Lecture audio", " - Riproduzione audio in corso", " - Reprodução de áudio", " – áudio em reprodução", f" – Audiowiedergabe{b}– Teil der Gruppe Musik")]
    still = [song + x for x in ("", " – stummgeschaltet", ": audio silenciado", f"{b}–{b}Son coupé", " - Audio disattivato", " - Áudio desativado", f"{b}– Teil der Gruppe Musik", ": parte del grupo Música", " – Fait partie du groupe Musique", " - Parte del gruppo Musica", ": parte do grupo Música", f"{b}– angepinnt", ": fijado", " - Épinglée", " (fixada)",
             " - Video playing in picture-in-picture mode", " - Memory usage - 90 MB", f" - Pinned - High memory usage - 1.2{b}GB", f" – Vidéo diffusée en mode{b}PIP", " - Inactive tab", f" - Inactive tab - 135{b}MB freed up", f"{b}– Inaktiver Tab{b}– 84{b}MB freigegeben", f"{b}– Hohe Arbeitsspeichernutzung{b}– 1,2{b}GB", " - Desktop content shared", f"{b}: autorisation demandée, appuyez sur F6 pour répondre")]
    got = [x for x in loud + still if page.tab_name(x) != song] + [x for x in ("Guia inativa em " + song, f"Uso de memoria de {song}: 90{b}MB") if page.tab_name(x) != song]; check("a tab is called what its page is called, whatever the browser adds in his language", not got, got)
    got = [x for x in loud if not page.sounds(x)], [x for x in still if page.sounds(x)]; check("  and which one makes sound is known in each of them", got == ([], []), got)
    got = [x for x in ("Android: uso de memoria en apps - Google", "Kurs: Audiowiedergabe in Python - YouTube", "News: Audio", "Contenido compartido: reglas del grupo", "Mein Teil: Gruppe", "") if page.tab_name(x) != x or page.sounds(x)]; check("  a page that only talks of such things keeps its name", not got, got)
    pages = "Python - Memory usage - Profiling guide", "Python - Memory usage - Benchmark report", "Redis - Memory usage", "Redis - High memory usage - 3 fixes"
    got = [x for x in pages for more in ("", " - Audio playing", " - Memory usage - 90 MB") if page.tab_name(x + more) != x]; check("  so does one about memory usage, which has no size behind it", not got, got)
    got = reflex.tab_with("benchmark report", [dict(label=page.tab_name(x), selected=False) for x in pages]); check("  and it is found by the end of its title", got and got["label"] == pages[1], got)
    import surf
    def level(name): return surf.Surf.level(None, Fake(at=dict(window_id=5), fox=False))
    def sized(cls):
        """What a window says whose sign for the size has this class."""
        rule = lambda p, v: (lambda e: e.CurrentClassName == v) if p == page.CLASS else lambda e: v in e.CurrentName
        root = El(50032, "News", [El(50000, "Battery: 80%", cls="Other"), El(50000, "Zoom: 125%", cls=cls)]); was = page.client
        page.client = lambda: Fake(ElementFromHandle=lambda _: root, CreatePropertyCondition=rule, CreatePropertyConditionEx=lambda p, v, _: rule(p, v), CreateAndCondition=lambda x, y: lambda e: x(e) and y(e), CreateOrCondition=lambda x, y: lambda e: x(e) or y(e))
        try: return level("")
        finally: page.client = was
    got = sized("PageActionView"), sized("ZoomView"), sized("Other"); check("the size is found in a newer and in an older Chromium", got == (125, 125, None), got)
    keys = []; V = Fake(doc=1, fox=False, vivaldi=True, chord=keys.append, at=dict(window_id=5)); S = surf.Surf.__new__(surf.Surf); S.host, S.level, S.notch = None, lambda _: None, lambda *_: keys.append("wheel")
    try: said = S.zoom(V, "normal")
    except Exception as e: said = str(e)
    check("Vivaldi does not tell its size: nobody says that it is at 100 percent, and nothing is turned", "Vivaldi does not say" in str(said) and not keys, (said, keys))
    was = page.client; got = {}
    try:
        for name in ("Zoom: 110%", f"Zoom: 110{b}%", "Zoom : 110\u202f%", "Yakınlaştırma: %110", ""):
            page.client = lambda: Fake(ElementFromHandle=lambda _: Fake(FindFirst=lambda *_: name and Fake(CurrentName=name)), CreateAndCondition=lambda *_: 0, CreateOrCondition=lambda *_: 0, CreatePropertyConditionEx=lambda *_: 0, CreatePropertyCondition=lambda *_: 0); got[name] = level(name)
    finally: page.client = was
    check("how far a page is zoomed is read however his language writes percent", list(got.values()) == [110, 110, 110, 110, None], got)


def shuts():
    """Closing a tab that has no button for it."""
    def close(*buttons, fox=False, stays=False):
        P, did = page.Page.__new__(page.Page), []; P.at, P.tabs = dict(window_id=5), []
        rows = [dict(id=1, label="Mail", selected=True, el=El(50019, "Mail", buttons, cls="Tab")), dict(id=2, label="News", selected=False, el=El(50019, "News", cls="Tab"))]
        P.__class__ = type("Shown", (page.Page,), dict(fox=fox))
        def press(*args, stay=None):
            if stay: stay()
            did.append(args[0] if len(args) == 1 else args)
        P.chord = P.tap = press
        was = page.client, page.tabs; page.client = lambda: Fake(CreatePropertyCondition=lambda *_: lambda e: e.CurrentControlType == 50000); page.tabs = lambda _: rows if stays or not did else rows[1:]
        try: P.close_tab(); return did, None
        except pilot.Stop as e: return did, str(e)
        finally: page.client, page.tabs = was
    x = El(50000, "Close", cls="TabCloseButton"); x.CurrentBoundingRectangle = Fake(left=10, top=10, right=20, bottom=20)
    got = close(x); check("a tab is closed with its own button", got == ([(15, 15)], None), got)
    got = close(); check("a pinned tab has none: it is closed the way a keyboard does it", got == (["ctrl+w"], None), got)
    loud = El(50000, "Mute tab", cls="AlertIndicatorButton"); loud.CurrentBoundingRectangle = x.CurrentBoundingRectangle
    got = close(loud); check("  and if it plays, the button for its sound is not taken for that", got == (["ctrl+w"], None), got)
    got = close(stays=True); check("  once, and nobody says that it is closed while it is still there", got[0] == ["ctrl+w"] and "still open" in str(got[1]), got)
    got = close(fox=True); check("  a Firefox behind others does not take that", got[0] == [] and got[1], got)


patience()
trees()
says()
shuts()
print(f"browsers: {bad or 'all good'}")
sys.exit(bool(bad))
