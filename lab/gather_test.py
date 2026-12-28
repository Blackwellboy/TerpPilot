"""The best one on several pages of results: his words, what is compared and said, and the walk from page to page.

    python lab/gather_test.py                                    the plain part: no window, no browser
    python lab/aside.py lab/gather_test.py page                  lab/pages/gather-shop.html in the separate test browser, on an invisible desktop
"""
from here import LAB, ROOT
import re, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import gather, page as pages, pilot, reflex, results, surf, trail
from pc import Trouble
from pilot import Unsure
bad, clock = [], time.perf_counter


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


CHROME = types.SimpleNamespace(tap=1, app="chrome.exe", at=dict(window_id=1))
S = lambda scope, by="price", **more: dict(scope=scope, by=by, **more)
WORKS = {
    "Go through all the pages and find the cheapest.": S("all"), "go through all pages and find me the cheapest one": S("all"), "Can you go through all of the pages and tell me which one is the cheapest?": S("all"),
    "look through every page and find the best rated one": S("all", "rating"), "check all the pages for the cheapest": S("all"), "search all pages for one under 50": S("all", under=50), "scan all the pages for the best rated one under $100": S("all", "rating", under=100),
    "find the cheapest one on all pages": S("all"), "what's the cheapest one across all the pages": S("all"), "find the cheapest with free delivery on all pages": S("all", free=True), "show me the most expensive one on all the pages": S("all", "dear"),
    "check the next three pages for one under 50": S("next", pages=3, under=50), "Check the next 3 pages for one under 50 dollars": S("next", pages=3, under=50, money="dollar"), "look on the next page for a cheaper one": S("next", pages=1, than=True),
    "look at the next few pages and find the cheapest": S("next", pages=3), "check the next couple pages for anything under 20": S("next", pages=2, under=20), "go through the next five pages and find one with free delivery": S("next", pages=5, free=True),
    "find the best rated on the first five pages": S("first", "rating", pages=5), "find the cheapest one on the first twenty pages": S("first", pages=20), "what's the best rated one on the first 3 pages of results": S("first", "rating", pages=3),
    "which is the cheapest flight on the first four pages": S("first", pages=4), "is there a cheaper one on the other pages": S("others", than=True), "Is there anything cheaper on the other pages?": S("others", than=True), "are there any cheaper ones on the other pages": S("others", than=True),
    "see if there's a cheaper one on the next two pages": S("next", pages=2, than=True), "check if there is something cheaper on the next page": S("next", pages=1, than=True), "is there a better rated one on the other pages": S("others", "rating", than=True), "find a cheaper one on the other pages": S("others", than=True),
    "is there one under 50 on the other pages": S("others", under=50), "is there a cheaper one with free delivery on the other pages": S("others", than=True, free=True), "do the other pages have a cheaper one": S("others", than=True), "do the other pages have anything under 30": S("others", under=30),
    "search all the pages for the cheapest one that's not sponsored": S("all", ad=False), "look through all the pages for one with at least 4 stars": S("all", "rating", stars=4), "go through every single page and find the cheapest hotel": S("all"), "is there a faster one on the other pages": S("others", "time", than=True)}
ALONE = """next page|go to the next page|go to page three|go through all the pages|check all the pages|check the next three pages|check the other pages|look at the next page|read the next page|read all the pages|read me the first five pages|summarize all the pages
print the first three pages|print all pages|close all the other pages|delete the other pages|open the first five pages|open the other pages in new tabs|find the cheapest|what's the cheapest one on this page|find the cheapest one here|is there a cheaper one|is there a cheaper one on another site
is there a cheaper one on Amazon|find the best page|what's the best page for lamps|which page is the cheapest one on|go through all the pages and buy the cheapest|go through all the pages and find the cheapest and buy it|find the cheapest one on all pages and open it|find the cheapest one on all pages and add it to my cart
go through all the pages and find the cheapest then order it|check all pages for typos|check all the pages for broken links|check the next three pages for spelling mistakes|look through all the pages for my name|search all the pages for the word lamp|find the word refund on all pages|go through all the pages and count them
go through all the pages and find|go through all the pages and find the|check the next three pages for|check the next three pages for one under|check the next three pages for one|find the best rated on the first|find the cheapest one on|is there a cheaper one on the|is there anything on the other pages|is there more on the other pages
find a red one on all the pages|find the cheapest red one on all the pages|don't go through all the pages and find the cheapest|how many pages are there|how many are on the other pages|page down|go through my tabs and find the cheapest|find the cheapest one in all my tabs|write three pages about the cheapest one|find the cheapest one on the first zero pages
find the cheapest flight to Lisbon|the best rated movies of all time|find the cheapest one but not on all pages|go through all the pages and find the cheapest or the best rated|find the cheapest one under a lot on all pages|go through all the pages and add the cheapest one to my cart|remember the cheapest one on all pages|which of my pages is the best rated""".replace("\n", "|").split("|")


def spoken():
    g = gather.Gather(types.SimpleNamespace())
    ask = lambda said, w=CHROME: g.quick(reflex.plain(reflex.smooth(said)), w)
    for said, want in WORKS.items():
        got = ask(said); check(said, got and {k: v for k, v in got.items() if k not in ("do", "more")} == want and got["do"] == "gather", got)
    for said in ALONE:
        got = ask(said); check(f"left alone: {said}", got is None, got)
    said = "find the cheapest one on all pages"
    check("only in a browser", not any(ask(said, w) for w in (None, types.SimpleNamespace(tap=1, app="Discord.exe"), types.SimpleNamespace(app="chrome.exe"))))
    check("more may come behind it", ask(said).get("more") and "more" not in ask("find the cheapest one under 50 on all pages"))
    others = [trail.Trail(types.SimpleNamespace()), results.Results(None)]
    check("the next page and the best one on this page stay with those that do them", all(ask(x) is None and any(o.quick(reflex.plain(x), CHROME) for o in others) for x in ("next page", "go to page 3", "what's the cheapest one", "best rated under 100")))
    check("and they leave these alone", not [x for x in WORKS for o in others if o.quick(reflex.plain(x), CHROME)])
    t = clock()
    for _ in range(10):
        for said in (*WORKS, *ALONE): g.quick(said, CHROME)
    ms = 100 * (clock() - t) / (len(WORKS) + len(ALONE)); check("listening costs nothing", ms < 1, f"{ms:.2f} ms")
    for step in (dict(scope="everywhere"), dict(pages="some"), dict(pages=0), dict(by="beauty"), dict(than=True, by="dear")):
        try: g.asked(step); check(f"a step that makes no sense: {step}", False)
        except Trouble: check(f"a step that makes no sense: {step}", True)
    check("a brain's step", g.asked(dict(do="gather", pages="3", under="50")) == (dict(act="best", under=50.0, by="price", n=1), "first", 3, False) and g.asked({})[1:3] == ("all", 10) and g.asked(dict(pages=900))[2] == gather.FURTHEST)


# ---- pages made of nothing --------------------------------------------------------------
class Time:
    """A clock that only goes on when somebody waits, or a page loads."""
    now = 100.0
    def tick(self): return self.now
    def sleep(self, s): self.now += s


class Shop:
    """A shop whose pages are lists of (name, price, stars). kind: "address" has ?page=2, "button" changes in place, "words" has only Older and Newer posts."""
    app, tap, asks, blind, text = "chrome.exe", 1, "", False, ""
    at, doc = dict(window_id=7), object()
    def __init__(self, stock, time, first=1, kind="address", instead=None, took=.5):
        self.stock, self.time, self.kind, self.instead, self.took, self.n, self.did, self.when, self.rows, self.host = stock, time, kind, instead or {}, took, first, [], [], {}, "a.example"
    tabs = property(lambda s: [dict(id=1, label="x", selected=True)])
    title = property(lambda s: s.instead.get(s.n, ("Lamps",))[0])
    url = property(lambda s: s.link(s.n) if s.kind != "button" else "https://a.example/lamps")
    def link(self, n): return f"https://{self.instead[n][2] if len(self.instead.get(n, ())) > 2 else 'a.example'}/lamps" + (f"?page={n}" if n > 1 else "")
    def here(self):
        out = []
        def row(kind, label, *at, value="", **more): out.append(dict(dict(id=len(out) + 1, role=kind, label=label, value=value, at=at, enabled=True, selected=None, is_password=False, web=True, el=None), **more))
        row("Hyperlink", "Lamps and more", 10, 10, 130, 30, value="https://a.example/"); row("Hyperlink", "Cart (2)", 200, 10, 260, 30, value="https://a.example/cart")
        if self.n in self.instead and self.instead[self.n][1] is not None:
            for k, (role, label, *more) in enumerate(self.instead[self.n][1]): row(role, label, 300, 100 + 60 * k, 700, 140 + 60 * k, **(more[0] if more else {}))
            return out
        y = 100
        for name, price, stars, *more in self.stock[self.n - 1]:
            if "ad" in more: row("Text", "Sponsored", 400, y + 26, 470, y + 46)
            row("Hyperlink", name, 300, y, 700, y + 24, value="https://a.example/lamp/" + re.sub(r"\W+", "-", name.lower()))
            if price: row("Text", price, 300, y + 26, 380, y + 46)
            if stars: row("Text", f"{stars} out of 5 stars", 300, y + 48, 420, y + 66)
            if "free" in more: row("Text", "Free delivery", 300, y + 68, 420, y + 84)
            y += 110
        last, x, y = len(self.stock), 300, y + 20
        go = lambda n: dict(role="Hyperlink", value=self.link(n)) if self.kind != "button" else dict(role="Button")
        def put(label, n=None):
            nonlocal x
            row("Text", label, x, y, x + 36 + 5 * len(label), y + 30, **(go(n) | dict(n=n) if n else {})); x += 44 + 5 * len(label)
        if self.kind == "words":
            if self.n > 1: put("Newer posts", self.n - 1)
            if self.n < last: put("Older posts", self.n + 1)
            for r in out: r["value"] = r["value"].replace("?page=", "/old-")
            return out
        if self.n > 1: put("Previous", self.n - 1)
        for n in range(1, last + 1):
            if self.kind != "button" or n == 1 or abs(n - self.n) < 2: put(str(n), n if n != self.n else None)
        if self.n < last: put("Next", self.n + 1)
        return out
    def steady(self): self.body = self.here(); self.rows = {r["id"]: r for r in self.body}; return self
    read = steady
    def coming(self): return False
    def click(self, r): self.did.append(r["label"]); self.when.append(self.time.now); self.go(r["n"])
    def go(self, n): self.n = n; self.time.now += self.took
    def visit(self, url): self.did.append("visit"); self.when.append(self.time.now); self.go(int((re.search(r"page=(\d+)", url) or [0, 1])[1]))


def world(stock, **more):
    t = Time(); shop = Shop(stock, t, **more); asked = []
    L = types.SimpleNamespace(window=shop, risk=lambda step, w: L.risky if L.risky and L.risky in w.rows[step["id"]]["label"] else None, touch=lambda *a, **k: None, report="", risky=None, halt=lambda: False)
    def look():
        if L.halt(): raise pilot.Halt()
    L.check = look
    g = gather.Gather(types.SimpleNamespace(terppilot=L, approve=lambda what, chosen=(): asked.append(what), desktop=None)); g.clock, g.sleep = t.tick, t.sleep
    g.turner.whole = lambda page: page.here()
    g.turner.until = lambda page, test, wait: page.steady() and test(page.here())
    return g, shop, L, asked


def does(g, shop, said):
    step = g.quick(reflex.plain(said), shop) if isinstance(said, str) else said
    try: return g.serve(step, shop)
    except (Trouble, pilot.Stop, pilot.Halt) as e: return e


def stock(pages_=5, each=6, **odd):
    """Lamps from $40 up, and what a page has besides: p3=[(name, price, stars)]."""
    return [[(f"{('Copper', 'Glass', 'Birch', 'Steel', 'Paper', 'Linen')[i % 6]} lamp model {n}{i}", f"${40 + 7 * n + 3 * i}.00", f"{3 + (n + i) % 9 / 10:.1f}") for i in range(each)] + odd.get(f"p{n}", []) for n in range(1, pages_ + 1)]


def walking():
    mini, best, ad = [("Tiny night light", "$12.50", "4.0")], [("Brass reading lamp", "$85.00", "4.9")], [("Studio lamp by Norrby", "$44.00", "4.1", "ad")]
    ends = lambda r, *parts: isinstance(r, str) and all(p in r for p in parts)
    all_ = "go through all the pages and find the cheapest"
    for kind in ("address", "button"):
        g, w, L, asked = world(stock(p3=mini), kind=kind); r = does(g, w, all_)
        check(f"{kind}: all five, and he is left on the third", ends(r, "5 pages, 31 things.", "The cheapest is Tiny night light, $12.50", "on page 3", "Page 3 is open now.", "no further pages") and w.n == 3, (r, w.n, w.did))
        check(f"{kind}: at least a second between pages, and nothing but the pager pressed", all(b - a >= 1 for a, b in zip(w.when, w.when[1:])) and all(re.fullmatch(r"Next|Previous|\d+|visit", x) for x in w.did) and not asked, (w.when, w.did))
    g, w, L, _ = world(stock(p3=mini), kind="words"); r = does(g, w, all_); check("pages without numbers", ends(r, "5 pages", "2 pages further on", "That page is open now") and w.n == 3, (r, w.did))
    g, w, L, _ = world([x + ad for x in stock(4)]); r = does(g, w, all_); check("the same advert on every page counts once", ends(r, "4 pages, 25 things."), r)
    check("an advert is called one, and which is the best without it", (lambda r: ends(r, "sponsored", "The best rated that is not an advert is", "on page"))(does(*world([x + [("Studio lamp by Norrby", "$44.00", "5.0", "ad")] for x in stock(3)])[:2], "find the best rated one on all pages")))
    g, w, L, _ = world(stock(8, p7=mini)); r = does(g, w, "check the next three pages for one under 20"); check("three more and no further", ends(r, "4 pages, 24 things. None of them is under $20", "back where you started") and w.n == 1 and w.did.count("Next") == 3, (r, w.did))
    g, w, L, _ = world(stock(8, p7=mini), first=4); r = does(g, w, "check the next three pages for one under 20"); check("from where he is", ends(r, "4 pages, 25 things. 1 is under $20.", "on page 7", "Page 7 is open now") and w.did == ["Next"] * 3, (r, w.did))
    g, w, L, _ = world(stock(8, p2=best, p7=[("Other lamp", "$9.00", "5.0")]), first=6); r = does(g, w, "find the best rated on the first five pages"); check("the first five, though he is on the sixth", ends(r, "5 pages, 31 things.", "Brass reading lamp", "on page 2") and w.n == 2, (r, w.did))
    g, w, L, _ = world(stock(8, p2=best), first=3); r = does(g, w, "find the best rated on the first five pages"); check("the first five from the third: it is counted once", ends(r, "5 pages, 31 things.", "on page 2") and w.n == 2, (r, w.did))
    g, w, L, _ = world(stock(14, p12=mini)); r = does(g, w, all_); check("at most ten, and it says so", ends(r, "10 pages, 60 things.", "There may be more: I stop after 10 pages") and w.n == 1, (r, w.did))
    g, w, L, _ = world(stock(14, p12=mini)); r = does(g, w, "find the cheapest one on the first twelve pages"); check("twelve if he says twelve", ends(r, "12 pages, 73 things.", "on page 12") and w.n == 12, (r, w.did))
    g, w, L, _ = world(stock(30), took=9); r = does(g, w, "find the cheapest one on the first thirty pages"); check("not longer than a minute", ends(r, "it took so long") and w.time.now - 100 < 75, (r, w.time.now))
    cheaper = "is there a cheaper one on the other pages"
    g, w, L, _ = world(stock(4, p3=mini)); r = does(g, w, cheaper); check("a cheaper one", ends(r, "The cheapest is Tiny night light", "on page 3", "Where you started it was Copper lamp model 10, $47") and w.n == 3, r)
    g, w, L, _ = world(stock(4, p2=mini), first=2); r = does(g, w, cheaper); check("none is cheaper than here, also with pages before this one", ends(r, "4 pages, 25 things.", "None is cheaper than Tiny night light", "Page 2 is open now") and w.n == 2, (r, w.did))
    g, w, L, _ = world(stock(1)); r = does(g, w, all_); check("one page, no pager: for the planner, nothing pressed", isinstance(r, Unsure) and not w.did, repr(r))

    wall = [("Text", "Sign in to go on"), ("Edit", "Email"), ("Edit", "Password", dict(is_password=True)), ("Button", "Sign in")]
    robot = [("Text", "Verify you are human"), ("CheckBox", "I'm not a robot")]; gone = [("Text", "404"), ("Text", "Page not found"), ("Text", "The page you are looking for does not exist.")]; server = [("Text", "502 Bad Gateway"), ("Text", "nginx")]
    for what, title, some, word in (("a sign-in", "Sign in", wall, "sign in"), ("a robot check", "Just a moment...", robot, "human"), ("an error page", "404 Not Found", gone, "does not exist"), ("a server that fails", "502 Bad Gateway", server, "problem")):
        g, w, L, _ = world(stock(6, p2=mini), instead={4: (title, some)}); r = does(g, w, all_)
        check(f"{what} ends it, with what there is", ends(r, "3 pages, 19 things.", "Tiny night light", "I did not get further", word, "Page 2 is open now") and w.n == 2 and not set(w.did) - {"Next", "visit", "2"}, (r, w.did))
        g, w, L, _ = world(stock(6), first=4, instead={4: (title, some)}); r = does(g, w, all_); check(f"{what} at once: said, nothing pressed", type(r) is Trouble and word in str(r) and not w.did, repr(r))
    g, w, L, _ = world(stock(6), instead={3: ("Lamps", None, "b.example")}); r = does(g, w, all_); check("another site ends it", (ends(r, "2 pages", "another site") or ends(r, "2 pages", "no way to a further page")) and w.n == 1, r)          # trail.py may refuse the link already
    s = stock(5); s[3] = s[2]; g, w, L, _ = world(s); r = does(g, w, all_); check("a page that shows the same again is not counted", ends(r, "3 pages, 18 things."), r)
    s = stock(5); s[2] = [(n, p.replace("$", "€"), x) for n, p, x in s[2]]; g, w, L, _ = world(s); r = does(g, w, all_); check("another currency is not mixed in", ends(r, "2 pages, 12 things.", "I stopped before page 3"), r)
    s = stock(3); s[0] = [(n, p, "") for n, p, _ in s[0]]; g, w, L, _ = world(s); r = does(g, w, "find the best rated one on all pages"); check("no ratings here: the planner's, before anything is pressed", isinstance(r, Unsure) and not w.did, repr(r))
    s = [[x + (("free",) if i % 2 else ()) for i, x in enumerate(p)] for p in stock(3)]; g, w, L, _ = world(s); r = does(g, w, "find the cheapest with free delivery on all pages"); check("what fits, and what does not say", ends(r, "9 come with free delivery", "1 is cheaper, but does not clearly say"), r)

    s = stock(4); s[3] = [("Copper lamp model 10", "$41.00", "3.1")] + s[3]; g, w, L, _ = world(s); r = does(g, w, all_); check("the same lamp for less further on: the lower price is the answer", ends(r, "4 pages, 24 things.", "The cheapest is Copper lamp model 10, $41", "on page 4", "Page 4 is open now") and w.n == 4, r)
    s = stock(4); s[0] = [(n, p.replace("$", "€"), x) for n, p, x in s[0]]; g, w, L, _ = world(s, first=3); r = does(g, w, all_); check("page one in another currency: he is brought back", type(r) is Trouble and "currency" in str(r).replace("not all of one kind", "currency") and "back where you started" in str(r) and w.n == 3, (repr(r), w.did))
    g, w, L, _ = world(stock(4), first=3, instead={1: ("Sign in", wall)}); r = does(g, w, all_); check("page one is a wall: he is brought back", type(r) is Trouble and "sign in" in str(r).casefold() and "back where you started" in str(r) and w.n == 3, (repr(r), w.did))
    g, w, L, asked = world(stock(4), first=3); L.risky = "1"; r = does(g, w, all_); check("page one needs a yes he does not give: nothing turned, nothing claimed", isinstance(r, Trouble) and "back" not in str(r) and w.n == 3, repr(r))
    # Windows says for a moment that the page is gone, and only a new look finds the next one
    g, w, L, _ = world(stock(3, p2=mini)); gone_ = [0]; look, turned = w.steady, w.go
    def turns(n): turned(n); gone_[0] = 2
    def whole(page):
        if gone_[0] > 1: raise Unsure("the page changed while I read it")
        return page.here()
    def steady():
        if gone_[0]:
            gone_[0] -= 1
            if gone_[0]: raise pilot.Stop("cannot read the window (0x80040201)")
        return look()
    def until(page, test, wait): look(); return test(page.here())
    w.go, w.steady, g.turner.whole, g.turner.until = turns, steady, whole, until; r = does(g, w, all_); check("a page that is gone for a moment is looked at again", ends(r, "3 pages, 19 things.", "on page 2"), (r, w.did))

    for n in (0, 1, 2):
        g, w, L, _ = world(stock(6, p2=mini)); L.halt = lambda: len(w.did) > n; r = does(g, w, all_)
        check(f"stop after {n + 1} turned: no other page, and what there is so far", isinstance(r, pilot.Halt) and len(w.did) == n + 1 and L.report.startswith(f"Stopped. So far: {gather.plural(n + 1, 'page')}, ") and ("Tiny" in L.report) == (n > 0), (repr(r), w.did, L.report))
    g, w, L, asked = world(stock(4)); L.risky = "Next"; r = does(g, w, all_); check("what needs a yes gets the question, and no is no", set(asked) == {"Next"} and not w.did and ends(r, "1 page"), (r, asked))
    g, w, L, _ = world(stock(4)); w.click = lambda r: w.did.append(r["label"]); r = does(g, w, all_); check("a pager that does nothing", ends(r, "1 page, 6 things.", "cannot see that the page changed") and w.did == ["Next"], (r, w.did))
    g, w, L, _ = world(stock(4, p2=mini), kind="button"); real = w.click; w.click = lambda r: real(r) if r["label"] == "Next" else w.did.append(r["label"]); r = does(g, w, all_)
    check("the way back does not work: it says so", ends(r, "on page 2", "could not get back") and "open now" not in r and w.n == 4, (r, w.did))
    g, w, L, _ = world(stock(12, p4=mini), kind="button"); r = does(g, w, all_); check("back to a number that does not show: over page 1", ends(r, "Page 4 is open now") and w.n == 4 and len(w.did) < 9 + 6, (r, w.did))
    check("not the app's own window", type(does(g, types.SimpleNamespace(app="x.exe"), dict(do="gather"))) is Trouble)
    check("few words for the planner", len(gather.Gather.PROMPT.split()) <= 60, len(gather.Gather.PROMPT.split()))


def halves():
    """What results.cards() once made of a page: the picture is one thing, the name with the price another."""
    I = results.Item; url = "https://a.example/lamp/1"
    old, results.cards = results.cards, lambda rows, view=None: [I("a", "Desk lamp", url), I("b", "Desk lamp", url, price=20, low=20, money="$"), I("c", "Wall lamp", "https://a.example/lamp/2"), I("d", "Studio lamp", "https://a.example/aclk?url=/lamp/3", price=9, low=9, money="$")]
    try: got = gather.things([])
    finally: results.cards = old
    check("halves are one thing, one without a price stays, and an advert is one by its address", [(i.name, i.price, i.ad) for i in got] == [("Desk lamp", 20, False), ("Wall lamp", None, False), ("Studio lamp", 9, True)] and got[0].key == "a.example/lamp/1", got)


def in_chrome():
    """The real thing: the practice shop, by its addresses and by its buttons, and with a wall."""
    from hands import Hands
    import pages as lab
    h = Hands("gather"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); asked = []
    L = pilot.TerpPilot(h, None, lambda what, chosen=(): asked.append(what)); g = gather.Gather(types.SimpleNamespace(terppilot=L, approve=L.approve, desktop=types.SimpleNamespace(current=lambda: None), log=lambda *a, **k: None))
    try:
        for more, said, parts, at in (("", "go through all the pages and find the cheapest", ("6 pages, 43 things", "Rusk Night Light Mini, $12.50", "Page 4 is open now"), 4), ("&app=1", "find the best rated on the first five pages", ("5 pages", "Harrow Wall Light Brass", "Page 2 is open now"), 2),
                                      ("&wall=3", "is there one under 20 on the other pages", ("2 pages", "None of them is under $20", "sign in"), 1)):
            w = s.show("gather-shop.html?q=lamp" + more); L.window = w; t = clock(); r = does(g, w, said); check(f"{said} {more}", isinstance(r, str) and all(p in r for p in parts) and s.js("at") == at and not asked, repr(r)); print(f"     {clock() - t:.1f} s")
            check("nothing pressed but the pager", not [x for x in s.did if not x.startswith("page")], s.did)
    finally: s.tab.close(); lab.lc.stop(); h.close()


if __import__("os").environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
if "page" in sys.argv: in_chrome()
else:
    was = surf.seen, trail.undo.went, results.every, pages.box_of
    surf.seen, trail.undo.went, results.every, pages.box_of = (lambda page, row: row["at"]), (lambda *a: None), (lambda page: page.here()), (lambda el: (0, 0, 1280, 3000))
    try:
        for part in (spoken, halves, walking): part()
    finally: surf.seen, trail.undo.went, results.every, pages.box_of = was
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
