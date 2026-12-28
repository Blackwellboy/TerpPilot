"""Going somewhere in a browser: slow connections, addresses that lead back, other languages, tabs that come late or slide away.

    python lab/onway_test.py        with stand-ins for the browser. No window, and nothing is opened
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import desktop, page, pilot, undo
bad, real = [], time.perf_counter


def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:500]), flush=True); ok or bad.append(name)


class Clock:
    """Time that goes by only where something waits for it."""
    def __init__(self): self.t = 1000.0
    def perf_counter(self): self.t += .001; return self.t
    monotonic = perf_counter
    def sleep(self, s): self.t += s
    def __getattr__(self, name): return getattr(time, name)


def said(does):
    try: return does()
    except pilot.Stop as e: return "Stop: " + str(e)
    except ValueError as e: return "ValueError: " + str(e)


# what Chrome's own reload button says while a page loads, and at rest (chrome/app/resources, IDS_TOOLTIP_STOP and IDS_TOOLTIP_RELOAD)
BUTTON = """Stop loading this page|Reload this page
Seite nicht weiter laden|Diese Seite neu laden
Laden dieser Seite abbrechen|Aktualisieren
Interrumpir la carga de esta página|Volver a cargar esta página
Arrêter le chargement de cette page|Actualiser cette page
Interrompi il caricamento della pagina|Ricarica questa pagina
Parar de carregar esta página|Recarregar esta página
Stoppen met het laden van deze pagina|Deze pagina opnieuw laden
Zatrzymaj ładowanie strony|Odśwież stronę
Přerušit načítání této stránky|Načíst tuto stránku znovu
Zastaviť otváranie tejto stránky|Obnoviť túto stránku
Stop indlæsning af denne side|Genindlæs denne side
Stopp innlasting av denne siden|Last inn denne siden på nytt
Sluta ladda den här sidan|Läs in sidan igen
Pysäytä tämän sivun lataus|Lataa tämä sivu uudelleen
Bu sayfayı yüklemeyi durdur|Bu sayfayı yeniden yükleyin
Остановить загрузку этой страницы|Обновить эту страницу
Припинити завантаження цієї сторінки|Перезавантажити цю сторінку
Oprește încărcarea acestei pagini|Reîncarcă această pagină
Oldal betöltésének leállítása|Az oldal újratöltése
Διακοπή φόρτωσης αυτής της σελίδας|Επαναφόρτωση αυτής της σελίδας
このページの読み込みを停止します|ページを再読み込み
해당 페이지 로드 중지|페이지 새로고침
停止加载此页|重新加载此页
停止載入此網頁|重新載入網頁
وقف تحميل هذه الصفحة|إعادة تحميل هذه الصفحة
Dừng tải trang này|Tải lại trang này
Berhenti membuka halaman ini|Muat ulang halaman ini
इस पेज को लोड करना रोकें|यह पेज फिर से लोड करें
หยุดโหลดหน้านี้|โหลดหน้านี้ใหม่
Спира зареждането на тази страница|Зарежда повторно тази страница
Atura la càrrega d'aquesta pàgina|Torna a carregar aquesta pàgina
Peata selle lehekülje laadimine|Laadi see lehekülg uuesti
توقف بارگیری این صفحه|بار کردن مجدد این صفحه
Ihinto ang pagkarga sa pahinang ito|I-reload ang page na ito
Prekini učitavanje ove stranice|Ponovno učitaj ovu stranicu
Nutraukti šio puslapio įkėlimą|Įkelti iš naujo šį puslapį
Pārtraukt šīs lapas ielādi|Pārlādēt šo lapu
Ustavite nalaganje te strani|Ponovno naložite to stran
Прекините учитавање ове странице|Поново учитајте ову страницу"""


def loading():
    wrong = []
    for line in BUTTON.splitlines():
        P = page.Page.__new__(page.Page); P.at, P.tabs = dict(window_id=81), [1]
        for text, want in zip(line.split("|"), (True, False)):
            page.Known.of(81).reload = Fake(GetCurrentPropertyValue=lambda _: text)
            if P.loading() is not want: wrong.append(text)
    page.Known.windows.pop(81, None); check("a page on its way is known by the browser's own button, in his language", not wrong, wrong)


def visited(url, plot, at="https://www.example.com/", title="Example", doc=1, quit=None):
    """visit() for real. plot: what the page does, as (seconds after enter, what changes)."""
    now, P, box = Clock(), page.Page.__new__(page.Page), [""]
    P.at, P.url, P.title, P.asks, P.doc, P.busy, P.no, went = dict(window_id=82), at, title, "", 1, False, doc, []
    plot = list(plot); P.steady = lambda: [(vars(P).update(plot.pop(0)[1])) for _ in range(len(plot)) if went and now.t - went[0] >= plot[0][0]] and P or P
    P.which, P.loading = lambda: P.no, lambda: P.busy
    P.tap = P.chord = lambda *a, **k: None; P.chars = lambda text, sure=False: box.__setitem__(0, text)
    P.key = lambda k, *_, **__: k == "enter" and (went.append(now.t), box.__setitem__(0, at.split("//")[-1]))
    if quit: P.quit = lambda: bool(went) and now.t - went[0] > quit
    was, had = (page.time, page.field), page.tabs; page.tabs = lambda *a, **k: []; page.time, page.field = now, lambda *_: Fake(CurrentBoundingRectangle=Fake(left=0, right=9, top=0, bottom=9), GetCurrentPropertyValue=lambda _: box[0])
    fox, page.Page.fox = page.Page.fox, False
    try: got = said(lambda: P.visit(url)); return got, round(now.t - went[0], 1), P
    finally: (page.time, page.field), page.Page.fox, page.tabs = was, fox, had


def addresses():
    for url in ("https://example.com", "https://EXAMPLE.com/", "https://www.example.com:443/"):
        got, took, _ = visited(url, [(.2, dict(busy=True)), (1, dict(busy=False))], doc=None); check(f"{url} is the page he was on: it came, and that is seen", got is True and took < 3, (got, took))
    got, took, _ = visited("https://münchen.example/", [(.2, dict(busy=True)), (1, dict(busy=False))], at="https://xn--mnchen-3ya.example/", doc=None); check("so is an address with an umlaut", got is True and took < 3, (got, took))
    got, took, _ = visited("https://other.example/", [(.2, dict(busy=True)), (1, dict(busy=False))], doc=None); check("but another site that did not come is not taken for it", str(got).startswith("Stop"), (got, took))
    got, took, P = visited("https://www.example.com/b", [(.1, dict(busy=True)), (2, dict(title="(1) Example")), (6, dict(url="https://www.example.com/b", title="B", busy=False))]); check("the old page counts its news up in its title while the next is on its way: that is no arrival", P.title == "B" and 6 <= took < 7, (got, took, P.title))
    got, took, P = visited("https://www.example.com/#b", [(.3, dict(title="B"))]); check("a page that only takes another name has arrived", got is None and took < 1, (got, took))
    lost = "chrome-error://chromewebdata/"
    got, took, P = visited("https://www.example.com/", [(.1, dict(busy=True)), (3, dict(url="https://www.example.com/", title="Example", no=2, busy=False))], at=lost, title="www.example.com"); check("tried again after an error page: the error of before is not the answer", got is None and P.url.startswith("https"), (got, took))
    got, took, P = visited("https://www.example.com/", [(.1, dict(busy=True)), (3, dict(no=2, busy=False))], at=lost, title="www.example.com"); check("  the same error once more is", "did not load" in str(got) and 3 <= took < 4, (got, took))
    got, took, P = visited("https://www.example.com/", [(.1, dict(busy=True)), (3, dict(busy=False))], at=lost, title="www.example.com", doc=None); check("  also where the page has no number", "did not load" in str(got) and 3 <= took < 4, (got, took))
    got, took, P = visited("https://www.example.com/b", [(.1, dict(busy=True)), (2, dict(url=lost))]); check("a page that does not load is said soon", "did not load" in str(got) and took < 3, (got, took))
    got, took, P = visited("https://www.example.com/b", [(.1, dict(busy=True))], quit=2); check("stop is heard while a slow page is on its way", took < 2.5, (got, took))
    got, took, P = visited("https://www.example.com/b", [(.1, dict(busy=True)), (20, dict(url="https://www.example.com/b", busy=False))]); check("a slow page gets its time", got is None and 20 <= took < 21, (got, took))
    s = desktop.site; check("sites are told apart by their name, however it is written", s("www.münchen.de") == s("xn--mnchen-3ya.de") and s("straße.de") == s("xn--strae-oqa.de") and s("münchen.de") != s("munchen.de") and s("xn--") == "xn--" and s("www.bbc.co.uk") == "bbc.co.uk" and s("::1") != s(None), (s("xn--mnchen-3ya.de"), s("xn--strae-oqa.de")))


class Desk(desktop.Desktop):
    """One Chrome window. go() and tab() are the real ones."""
    def starting(self, since): return False      # only the simulated browser, no other process to look for
    def __init__(self, now, tabs=("Mail",), late=False, plot=(), sizes=2, url="https://mail.example/"):
        self.now, self.names, self.late, self.plot, self.opened, self.front, self.numbers, self.pressed, self.at_, self.quit = now, list(tabs), late, list(plot), [], None, {7: 1}, [], now.t, None
        self.on, self.url, self.busy, self.body, self.opener, self.told = 0, url, False, [1] * sizes, self.start, 0
    def start(self, url): self.opened.append(url); self.at_ = self.now.t
    def step(self):
        while self.opened and self.plot and self.now.t - self.at_ >= self.plot[0][0]: vars(self).update(self.plot.pop(0)[1])
    def windows(self): self.step(); return [dict(window_id=7, pid=7, app_name="chrome.exe", title=self.names[self.on] + " - Google Chrome", minimized=False)]
    def tabs(self, h):
        self.step(); self.told += 1
        return [] if self.told <= self.late else [dict(id=i + 1, label=x, selected=i == self.on) for i, x in enumerate(self.names)]
    def at(self, x):
        m = Fake(url="", title="", body=[], app="chrome.exe", visit=1, at=dict(window_id=7), quit=lambda: False)
        def read(): self.step(); m.url, m.title, m.body = self.url, self.names[self.on], self.body; return m
        m.read, m.settle, m.click, m.loading, m.tabs = read, lambda *_: m, lambda t: self.pressed.append(t), lambda: self.busy, [1]
        return m
    def front_of(self, x): self.front = 7; return self.at(x)


def went(to="https://news.example/a", current=None, stay=True, **how):
    now = Clock(); d = Desk(now, **how); d.quit = lambda: False; was = page.tabs, page.address, page.modern, desktop.time, page.time
    page.tabs, page.address, page.modern, desktop.time, page.time = d.tabs, lambda _: d.url, lambda _: True, now, now
    try: got = said(lambda: d.go(to, stay, current)); return got, round(now.t - 1000, 1), d
    finally: page.tabs, page.address, page.modern, desktop.time, page.time = was


def travelled(plot, ways=(True, False), quit=None, way="back"):
    """travel() for real, on a page with a clock on it that always changes. ways: can Chrome's own buttons for back and forward be pressed; none if they are not known."""
    now, P, sent, n = Clock(), page.Page.__new__(page.Page), [], [0]; plot = list(plot)
    P.at, P.url, P.title, P.asks, P.doc, P.tabs, P.busy = dict(window_id=84), "https://a.example/", "A", "", 1, [dict(el=Fake(CurrentClassName="Tab"))], False
    def steady():
        n[0] += 1; P.body = [dict(id=n[0], role="Text", label=str(n[0]), at=(0, 0, 9, 9))]
        while sent and plot and now.t - sent[0] >= plot[0][0]: vars(P).update(plot.pop(0)[1])
        return P
    P.steady, P.stir, P.loading = steady, lambda: None, lambda: P.busy
    if quit: P.quit = lambda: bool(sent) and now.t - sent[0] > quit
    found = [Fake(CurrentIsEnabled=x) for x in ways or ()]; bar = Fake(FindAll=lambda how, rule: Fake(Length=len(found), GetElement=found.__getitem__) if how == 2 and rule == (page.CLASS, "BackForwardButton") else 1 / 0)
    was = page.time, page.client, page.u.PostMessageW, page.gecko.ours; k = page.Known.of(84); k.reload = Fake()
    page.time, page.gecko.ours, page.u.PostMessageW = now, lambda _: False, lambda *a: sent.append(now.t) or 1
    page.client = lambda: Fake(ControlViewWalker=Fake(GetParentElement=lambda el: bar if el is k.reload else None), CreatePropertyCondition=lambda *a: a)
    t = now.t
    try: got = said(lambda: P.travel(way)); return got, round(now.t - t, 1), P, len(sent)
    finally: page.time, page.client, page.u.PostMessageW, page.gecko.ours = was; page.Known.windows.pop(84, None)


def back():
    there = dict(url="https://b.example/", title="B", busy=False)
    got, took, P, n = travelled([], (False, False)); check("nothing to go back to on a page that changes by itself: that is said, and not that it went", "no page to go back" in str(got) and took < 1 and n == 0, (got, took, n))
    got, took, P, n = travelled([], (True, False), way="forward"); check("  nor forward", "no page to go forward" in str(got) and n == 0, (got, took, n))
    got, took, P, n = travelled([(.2, there)]); check("back where there is a page", got is None and n == 1, (got, took, n))
    for ways in ((), (False,)): got, took, P, n = travelled([(.2, there)], ways); check(f"a browser that shows {len(ways)} such buttons is asked all the same", got is None and n == 1, (got, took, n))
    got, took, P, n = travelled([], (False, False), way="reload"); check("loading again needs no page before it", got is None and n == 1, (got, took, n))


def back_slowly():
    """The same with a page that stands still until the next one comes."""
    real = page.Page.travel
    def still(self, way): go = self.steady; self.steady = lambda: (go(), setattr(self, "body", []))[0]; return real(self, way)
    page.Page.travel = still
    try:
        got, took, P, n = travelled([(.2, dict(busy=True)), (15, dict(url="https://b.example/", busy=False))]); check("back on a slow connection: it is waited for", got is None and 15 <= took < 16 and n == 1, (got, took, n))
        got, took, P, n = travelled([(.2, dict(busy=True))]); check("  what does not come is slow, and not a page that is not there", "too long" in str(got), (got, took))
        got, took, P, n = travelled([(.2, dict(busy=True))], quit=3); check("  stop is heard", "said stop" in str(got) and took < 4, (got, took))
        got, took, P, n = travelled([], ()); check("nothing comes at all: there was no page", "no page to go back" in str(got) and took < 3, (got, took))
    finally: page.Page.travel = real


def new_tabs():
    new = lambda url="https://news.example/a", **k: dict(names=["Mail", "News"], on=1, url=url, **k)
    got, took, d = went(plot=[(.4, new())]); check("a new tab", getattr(got, "url", "") == "https://news.example/a" and took < 2, (got, took))
    got, took, d = went(late=1, plot=[(1.5, new())]); check("a browser that tells its tabs a moment late: the page he was on is not taken for the new one", getattr(got, "url", "") == "https://news.example/a", (got, took))
    got, took, d = went(late=3, plot=[(.05, new())]); check("  nor is a new one missed that is there by then", getattr(got, "url", "") == "https://news.example/a" and took < 2, (got, took))
    got, took, d = went(plot=[(.4, new("", busy=True)), (18, dict(url="https://news.example/a", busy=False))]); check("a slow connection: it is waited for as long as the browser is loading", getattr(got, "url", "") == "https://news.example/a" and 18 <= took < 19, (got, took))
    got, took, d = went(plot=[(.4, new("", busy=True))]); check("  but not for ever", "too long" in str(got) and took < 30, (got, took))
    got, took, d = went(plot=[(.4, new("chrome-error://chromewebdata/"))]); check("a page that does not load is said at once", "did not load" in str(got) and took < 2, (got, took))
    got, took, d = went(sizes=1, plot=[(.4, new())]); check("a page with one line on it is a page", getattr(got, "url", "") == "https://news.example/a" and took < 6, (got, took))
    t = []; cur = Fake(quit=lambda: len(t) > 60 or t.append(1)); got, took, d = went(current=cur, plot=[(.4, new("", busy=True))]); check("stop is heard while the new tab loads", took < 8 and str(got).startswith("Stop"), (got, took))
    for url, want in (("https://shop.example/search?q=red shoes", "https://shop.example/search?q=red%20shoes"), ('https://shop.example/search?q="red shoes"&size=9', "https://shop.example/search?q=%22red%20shoes%22&size=9"), ("shop.example/away?to=https://news.example/a", "https://shop.example/away?to=https://news.example/a"), ("https://shop.example/a%20b", "https://shop.example/a%20b"), (" https://shop.example/a ", "https://shop.example/a"), ("localhost:3000/a", "https://localhost:3000/a")):
        got, took, d = went(url, plot=[(.4, new())]); check(f"opened: {url}", d.opened == [want], (d.opened, got))
    for url in ("https://ada@shop.example/", "https://red shoes/", "file:///C:/a.txt", "javascript://shop.example/%0aalert(1)", "https://shop.example\\.news.example/", 'https://shop.example"x/', "https://[shop]/", "", "ftp://shop.example/"):
        got, took, d = went(url); check(f"not opened: {url!r}", d.opened == [] and str(got).startswith("Stop"), (d.opened, got))


def led_elsewhere():
    """Vivaldi tells no tabs, so a new page is known by its address. Many an address leads to another site."""
    def ask(plot, front=7, **k):
        real, desktop.native = desktop.native, Fake(u=Fake(GetForegroundWindow=lambda: front))
        try: return went("https://gmail.example/", late=10 ** 6, plot=plot, **k)
        finally: desktop.native = real
    to = lambda url: [(.8, dict(names=["Mail", "Sign in"], on=1, url=url))]
    got, took, d = ask(to("https://accounts.sign.example.org/")); check("Vivaldi: an address that leads to another site has arrived there, and is no failure", getattr(got, "url", "").endswith("example.org/") and took < 7 and len(d.opened) == 1, (got, took))
    got, took, d = ask(to("https://gmail.example/inbox")); check("  the site itself is there at once", getattr(got, "url", "").endswith("inbox") and took < 2, (got, took))
    got, took, d = ask([(.8, dict(names=["(1) Mail"]))]); check("  the old page with another name is none", "did not open" in str(got), (got, took))
    got, took, d = ask([(.8, dict(url="https://mail.example/"))], url=""); check("  nor is it one whose address was only not told before", "did not open" in str(got), (got, took))
    got, took, d = ask(to("https://accounts.sign.example.org/"), front=9); check("  nor is one that changed behind another window", "did not open" in str(got), (got, took))


def one_tab():
    now, was = Clock(), (page.tabs, desktop.time, page.modern)
    def show(d, id, click):
        """The tab is asked for by its number."""
        at = d.at
        def made(x): m = at(x); m.click = lambda t: click(d, t); m.select = lambda t: (d.pressed.append("select"), setattr(d, "on", t["id"] - 1)); return m
        d.at = made; t = now.t; page.tabs, desktop.time, page.modern = d.tabs, now, lambda _: True
        try: return said(lambda: d.tab(1, id)), round(now.t - t, 1), d
        finally: page.tabs, desktop.time, page.modern = was
    names = ("Mail", "News", "Weather")
    got, took, d = show(Desk(now, names), 3, lambda d, t: setattr(d, "on", t["id"] - 1)); check("a tab comes up", d.on == 2 and d.pressed == [], got)
    got, took, d = show(Desk(now, names), 3, lambda d, t: setattr(d, "on", 1)); check("the row of tabs slid under the press, and its neighbour came up: the right one is chosen by name after that", d.on == 2 and not isinstance(got, str) and took < 2, (got, took, d.pressed))
    def late(d, t): now.t += .6; d.on = t["id"] - 1
    got, took, d = show(Desk(now, names), 3, late); check("  not where it came", d.pressed == [], d.pressed)
    got, took, d = show(Desk(now, names), 9, late); check("a tab that is not there is said", "no tab 9" in str(got), got)


def strips():
    """The row of tabs is remembered. A browser may build it anew: after full screen, or with tabs at the side."""
    class Gone:
        def FindAllBuildCache(self, *_): raise page.comtypes.COMError(-2147220991, "gone", (None,) * 5)
    row, tab = Fake(FindAllBuildCache=lambda *_: "found"), Fake(); a = Fake(tab=0, wanted=0, document=0, ElementFromHandle=lambda _: Fake(FindFirst=lambda *_: tab))
    names = "client frame_of rows_of drawn row_of".split(); was = [getattr(page, x) for x in names] + [page.gecko.ours]; k = page.Known.of(83); k.strip, k.looked = Gone(), True
    page.client, page.frame_of, page.rows_of, page.drawn, page.row_of, page.gecko.ours = lambda: a, lambda _: 1, lambda *_: [dict(label="Mail", selected=False)], lambda *_: False, lambda *_: row, lambda _: False
    try: got = page.tabs(83); check("a row of tabs that was built anew is found at once, and not none", [t["label"] for t in got] == ["Mail"], got)
    finally: [setattr(page, x, y) for x, y in zip(names, was)]; page.gecko.ours = was[-1]; page.Known.windows.pop(83, None)


def folders():
    """shell:Downloads: Explorer opens a window, a tab, or brings up the one that shows it already."""
    def ask(plot, front=5, title="Letters", takes=99):
        now, d = Clock(), desktop.Desktop.__new__(desktop.Desktop); d.only = None; wins, up, t = {5: title, 6: "Photos"}, [front], []
        def rows(age=2):
            if t and now.t - t[0] > plot[0]: wins.update(plot[1]); up[0] = plot[2]
            return [dict(window_id=h, pid=1, app_name="explorer.exe", title=x) for h, x in wins.items()]
        d.windows, d.front_of = rows, lambda x: x["window_id"]; was = desktop.time, desktop.native
        desktop.time, desktop.native = now, Fake(launch=lambda _: t.append(now.t), u=Fake(GetForegroundWindow=lambda: up[0]), titles=lambda: [(h, 1, x) for h, x in wins.items()], shape=lambda h: (0, 0, 9, 9, False, False)); d.listed = None, 0; d.quit = bool
        try: return said(lambda: d.folder("downloads")), now.t - t[0]
        finally: desktop.time, desktop.native = was
    got = ask((1.2, {9: "Downloads"}, 9)); check("a folder opens while another one is in front: the new window is taken, not the one he was in", got[0] == 9, got)
    got = ask((.6, {5: "Descargas"}, 5)); check("  as a new tab of that window", got[0] == 5 and .5 < got[1] < 1.5, got)
    got = ask((.4, {}, 6)); check("  or the other window that shows it already", got[0] == 6 and got[1] < 1.5, got)
    got = ask((9, {}, 5), title="Downloads - File Explorer"); check("  it is the one in front", got[0] == 5 and got[1] < .5, got)
    got = ask((9, {}, 5), title="Descargas"); check("  also when that has another name in his language", got[0] == 5 and got[1] < 4, got)
    was, desktop.Desktop.called = desktop.Desktop.called, staticmethod(lambda name: {name, "descargas"})
    try: got = ask((9, {}, 5), title="Descargas \u2013 Explorador de archivos"); check("  and at once when Windows tells that name", got[0] == 5 and got[1] < .5, got)
    finally: desktop.Desktop.called = staticmethod(was)
    got = ask((9, {}, 77), front=77); check("  and when none comes up, that is said", "did not open" in str(got[0]), got)


def undone():
    """Another video, or other search results, is another page too, and only what stands behind the question mark tells it."""
    def ask(was, now, later=None, tab=1):
        past, here = [], Fake(at=dict(window_id=5), tabs=[dict(id=tab, selected=True)], url=now, trips=[]); here.read = lambda: here; here.travel = here.trips.append
        undo.went(Fake(window=here, past=Fake(add=lambda kind, say, back: past.append(back))), Fake(current=lambda: here), undo.spot(Fake(at=dict(window_id=5), tabs=[dict(id=1, selected=True)], url=was)))
        here.url = later or now
        try: past and past[0]()
        except undo.Left as e: return "left"
        return here.trips
    at = "https://www.youtube.com/watch?v="; check("from one video to the next in the same tab: undo leads back", ask(at + "A", at + "B") == ["back"], ask(at + "A", at + "B"))
    check("  also when the site has added something to its address since", ask(at + "A", at + "B", at + "B&t=9") == ["back"]); check("  and he went elsewhere himself: it stays", ask(at + "A", at + "B", "https://www.youtube.com/feed") == "left"); check("  and he put on a third video since: it stays too, that is not the one he was brought to", ask(at + "A", at + "B", at + "C") == "left", ask(at + "A", at + "B", at + "C")); check("  the same page is no trip", ask(at + "A", at + "A") == [])


loading(); undone(); folders(); addresses(); back(); back_slowly(); new_tabs(); led_elsewhere(); one_tab(); strips()
print(f"onway: {bad or 'all good'}"); sys.exit(bool(bad))
