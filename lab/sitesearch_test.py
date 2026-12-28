"""Searching the site he is on: what counts as that, which box is the site's own, and when it is said to be done. Practice pages only.

    python lab/sitesearch_test.py                       the words, the boxes and a pretended page, no window
    python lab/aside.py lab/sitesearch_test.py page     in Chrome, on the practice pages; each page's own script says what really happened
"""
from here import LAB, ROOT
import sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, reflex, sitesearch as ss, undo
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


SAYS = {"search this site for red shoes": "red shoes", "Find red shoes on this site.": "red shoes", "search here for a charger": "charger", "Look up return policy on this website": "return policy", "Hey, can you search this website for C++ books, please?": "C++ books",
        "Search this site for R&B vinyl.": "R&B vinyl", "Search this shop for USB-C 65 W charger": "USB-C 65 W charger", "find me a phone case on this site": "phone case", "Search for Dr. Martens on this website": "Dr. Martens", "search this site for Apocalypse Now": "Apocalypse Now",
        "search this site for The Beatles": "The Beatles", "use this site's search to find lamps": "lamps", 'Search the site for "how do I return it"': "how do I return it", "search this site for how to return a parcel": "how to return a parcel", "search this site for salt and pepper mills": "salt and pepper mills",
        "search this site for 1984": "1984", "search for a charger on here": "charger", "look on this site for a rain jacket": "rain jacket", "Okay so look for winter boots on this site for me": "winter boots", "Search across the whole website for AT&T": "AT&T", "Do a search on this site for candles": "candles",
        "search up wool socks on this website": "wool socks", "Search this forum for battery life": "battery life", "find wool blankets in this shop please": "wool blankets", "search this online store for size 9 boots": "size 9 boots", "Could you look for garden gloves on this website, thanks": "garden gloves",
        "search the website for gifts for him": "gifts for him", "search the search box on this site for tea": None, "search this wiki for black holes": "black holes", "Search on this site for $SOL": "$SOL", "search this site for caf\u00e9 cr\u00e8me": "caf\u00e9 cr\u00e8me", "search this blog for sourdough": "sourdough"}
NOT = ["search for red shoes", "search the web for red shoes", "find red shoes on this page", "search this page for refund", "find red shoes", "find my orders on this site", "find the checkout button on this site", "find the cheapest laptop on this site", "look up the phone number on this website", "search this site",
       "search this site for", "search this site for the", "search this site for a", "search this site for it", "search this site for something", "is there a charger on this site", "does this site have red shoes", "what is this site for", "find out who owns this website", "find information about returns on this site",
       "search this site for red shoes and open the first one", "search this site for red shoes and sort by price", "search this site for shoes under 50 dollars", "search this site for shoes, no wait, boots", "search google for red shoes on this site", "search my mail for the shop", "search for a good shoe shop",
       "search for the best pizza place near here", "look here for a second", "go to this site for red shoes", "I already searched this site for red shoes", "don't search this site for shoes", "he said to search this site for shoes", "look for a job in this town", "find milk at the store", "look up when the store closes",
       "look for bugs on this site", "search for restaurants near here", "search this site for what they charge for shipping", "build a site for red shoes", "find a file on my desktop here", "search this chat for the shop address", "search youtube for shop tours", "look for typos on this website",
       "search this site for red shoes. Then tell me the price", "write a blog post for the shop", "search this folder for the site map", "look up the weather here", "find the login on this site", "find the newest arrivals on this site", "search my tabs for the shop", "search reddit for this website", "who made this website",
       "search the store for milk", "find what this blog says about tea", "search for this website", "look for the store on this street", "find out", "search", "here", "search this site for my order number", "find broken links on this website", "find the settings pages on this site", "look for the email addresses on this website"]


def words_alone():
    page = types.SimpleNamespace(tap=1, app="chrome.exe", at=dict(window_id=1)); s = ss.Sitesearch(types.SimpleNamespace())
    for said, want in SAYS.items():
        r = s.quick(said, page); check(said, (r or {}).get("text") == want and (r is None or r["do"] in s.DO and r["more"]), str(r))
    for said in NOT:
        r = s.quick(said, page); check(f"left alone: {said}", r is None, str(r))
    check("nothing outside a browser", s.quick("search this site for tea", types.SimpleNamespace(tap=1, app="Discord.exe")) is None and s.quick("search this site for tea", None) is None)
    t = time.perf_counter()
    for said in [*SAYS, *NOT] * 5: s.quick(said, page)
    each = 1000 * (time.perf_counter() - t) / (5 * len([*SAYS, *NOT])); check("quick enough to be asked all the time", each < 1, f"{each:.2f} ms")


N = iter(range(10 ** 6))
def R(role, label, x=20, y=40, wide=200, tall=36, **k): return dict(dict(id=next(N), role=role, label=label, value="", hint="", enabled=True, is_password=False, focused=False, selected=None, web=True, at=(x, y, x + wide, y + tall)), **k)
FOOT = [R("Text", "Imprint", y=880, tall=20)]


def boxes():
    one = lambda label, hint="", more=(), y=40, role="Edit": ss.site_box([R(role, label, 300, y, 400, hint=hint), *more, *FOOT])
    for label in ("Search", "Search products, brands and more", "Search Willow & Peg", "What are you looking for?", "Suche", "Wonach suchst du?", "Produkte suchen", "Rechercher un produit", "Que cherchez-vous ?", "Buscar", "\u00bfQu\u00e9 est\u00e1s buscando?", "Cerca nel sito", "Cosa stai cercando?",
                  "Pesquisar", "O que voc\u00ea procura?", "Zoeken", "Search this forum", "Search jobs, keywords, companies", "Search mail", "Search query", "Search or jump to..."):
        check(f"the site's box: {label}", bool(one(label).box))
    for label in ("Email address", "Sign up to our newsletter to find out more", "Your e-mail to search offers", "Where to?", "Enter your ZIP code", "Find a store", "Search by city or ZIP code", "Search in this chat", "Search this conversation", "Message #search-team", "Ask or search anything", "Send a message or search",
                  "Filter by name", "Filter products", "Search reviews", "Search brands", "Search within results", "Quantity", "Ort oder PLZ suchen", "Rechercher une ville", "Buscar por ciudad", "Cerca de m\u00ed", "Cerca per citt\u00e0", "Search countries", "Promo code", "Search emojis"):
        check(f"not the site's box: {label}", one(label).box is None, str(one(label)))
    check("told by what its maker called it", one("", "site-search-input").box and one("Type here", "twotabsearchtextbox").box and one("", "q").box and not one("", "newsletter-search").box and not one("", "research-topic").box and not one("", "store-search-city").box)
    go = [R("Button", "Search", 710)]
    for label, hint in (("Your query", "query"), ("How can we help?", "query"), ("First name", "search_first_name"), ("Order number", ""), ("Phone number", ""), ("Date of birth", "search-dob"), ("Gift card number", "q"), ("Job title", "s"), ("Type a command or search...", ""), ("Search or run a command", ""), ("", "chat-query"), ("", "message-s"), ("Write a message", "q")):
        check(f"not his words in there: {label or hint}", one(label, hint, go).box is None, str(one(label, hint, go)))
    check("a box that only says to type", all(one(x, "search").box for x in ("Type here", "Enter keywords", "Enter text")))
    check("the one behind a magnifier says nothing about itself", ss.nameless(R("Edit", "")) and ss.nameless(R("Edit", "Type here")) and not any(ss.nameless(R("Edit", a, hint=b)) for a, b in (("Write to us", ""), ("Type a message", ""), ("Your name", ""), ("", "chat-input"), ("", "newsletter-email"), ("", "shipping_address"), ("", "table-filter"))))
    check("told by the button behind it", one("", more=[R("Button", "Search", 710)]).box and not one("", more=[R("Button", "Subscribe", 710)]).box and not one("", more=[R("Button", "Voice search", 710)]).box)
    check("a form for a journey is none", not ss.site_box([R("Edit", "", 20), R("Edit", "", 240), R("Button", "Search", 450), *FOOT]).box)
    scope, box, go = R("ComboBox", "Select the department you want to search in", 100, wide=90, value="All departments"), R("ComboBox", "Search Willow & Peg", 200, wide=400), R("Button", "Search", 610, wide=40)
    check("the list of departments beside it is left alone", ss.site_box([scope, box, go, *FOOT], {scope["id"]}).box is box and ss.beside([scope, box, go], box) is go)
    head, foot = R("Edit", "Search", 300), R("Edit", "Search", 300, 700)
    check("the one in the head, not the one at the foot", ss.site_box([head, foot, *FOOT]).box is head)
    check("two in the head cannot be told apart", ss.site_box([head, R("Edit", "Search", 800), *FOOT]) == (None, True))
    letter = R("Edit", "Your email", 300, 700); check("beside a newsletter", ss.site_box([letter, head, *FOOT]).box is head and ss.site_box([letter, *FOOT]) == (None, False))
    cells = [R("DataItem", x, 20 + 120 * n, 340, 110) for n, x in enumerate(("Name", "Age", "Office", "Start"))]
    check("over a table it only sifts the table", ss.site_box([R("Edit", "Search:", 300, 290), *cells, *FOOT]) == (None, True) and ss.site_box([head, *cells, *FOOT]).box is head)
    check("not one that is switched off, a password or no part of the page", not any(ss.site_box([R("Edit", "Search", **k), *FOOT]).box for k in (dict(enabled=False), dict(is_password=True), dict(web=False))))
    up = lambda *rows: ss.opener([*rows, *FOOT])
    for label in ("Search", "Open search", "Suche \u00f6ffnen", "Search (Ctrl+K)", "Search docs", "Rechercher", "Abrir b\u00fasqueda", "\U0001f50d", "Lupe", "Toggle search bar", "Search or jump to\u2026"): check(f"brings the box up: {label}", bool(up(R("Button", label))))
    for label in ("Search history", "Voice search", "Advanced search", "Search results", "Search flights", "Clear search", "Find a store", "Find out more", "Research", "Job search", "Menu", "Search by image"): check(f"does not: {label}", not up(R("Button", label)))
    check("not the button of another form", not up(R("Edit", "Where to?", 20), R("Button", "Search", 230))); check("nor one far down", not up(R("Text", "Top", y=0), R("Button", "Search", y=700)))
    check("a link and its button in one place are one", up(R("Hyperlink", "Search"), b := R("Button", "Search", 24)) is b); check("two places are none", not up(R("Button", "Search", 20), R("Button", "Search", 700)))


def addresses():
    at = "https://www.willow.example/"; link = lambda url, label="Boots": [R("Hyperlink", label, value=url)]
    for url, want in (("https://www.willow.example/search?lang=en&q=boots", "https://www.willow.example/search?q="), ("https://www.willow.example/s?k=boots", "https://www.willow.example/s?k="), ("https://www.willow.example/search/boots", "https://www.willow.example/search/"),
                      ("https://other.example/search?q=boots", None), ("https://www.willow.example/p?s=12", None), ("https://www.willow.example/list?text=hat", None), ("https://www.willow.example/search?q=", None), ("https://www.willow.example/logout?q=boots", None), ("javascript:search('q=boots')", None)):
        check(f"seen in a link: {url}", ss.pattern(link(url), at) == want, str(ss.pattern(link(url), at)))
    for url in ("https://willow.example/send?text=boots", "https://willow.example/ask?q=boots", "https://willow.example/posts/new?s=boots", "https://me:pw@willow.example/s?q=boots", "https://willow.example:8443/s?q=boots", "http://willow.example/s?q=boots"):
        check(f"no way to search: {url}", ss.pattern([R("Hyperlink", "Boots", value=url)], "https://willow.example/") is None)
    check("seen in its own address", ss.pattern([], "https://willow.example/find?query=old+hat") == "https://willow.example/find?query=")
    check("his words go in as they are", ss.filled_in("https://a.example/s?q=", "C++ & R&B 50%") == "https://a.example/s?q=C%2B%2B+%26+R%26B+50%25" and ss.filled_in("https://a.example/search/", "a/b c") == "https://a.example/search/a%2Fb%20c")
    check("sites it knows", ss.known("https://en.wikipedia.org/wiki/Tea") == "https://en.wikipedia.org/w/index.php?search=" and ss.known("https://www.youtube.com/watch?v=1") == reflex.ENGINES["youtube"] and ss.known("https://mail.google.com/mail/") is None and ss.known("https://notyoutube.com/") is None)
    check("only what others can see is offered to a web search", ss.public("https://www.willow.example/a") == "willow.example" and not any(map(ss.public, ("http://localhost/", "http://127.0.0.1:8000/", "http://192.168.1.4/", "https://wiki.corp/", "https://intranet/", "https://willow.example:8443/", "file:///c:/a.html", "", "http://[::1]/"))))


def outcomes():
    was = ss.before("https://w.example/", "Willow", [R("Text", "Autumn"), R("Text", "No results yet")]); T = lambda label, x=20, **k: R("Text", label, x, **k)
    land = lambda url=was.url, title=was.title, rows=(), text="red shoes": ss.landed(text, url, title, list(rows), was)
    for url in ("https://w.example/s?q=red+shoes", "https://w.example/search/red-shoes", "https://w.example/#/find?term=Red%20Shoes", "https://w.example/#q=red%20shoes", "https://w.example/s?q=red+shoes+&page=1"): check(f"his words are in {url}", land(url))
    check("C++ and R&B as well", land("https://w.example/s?q=C%2B%2B", text="C++") and land("https://w.example/s?q=R%26B", text="R&B") and not land("https://w.example/s?q=C", text="C++"))
    check("sent on to the shop's own page", land("https://w.example/shoes/red", "Red shoes for women - Willow") and land("https://w.example/c/7", "Shoes, red | Willow") and not land("https://w.example/gifts", "Gift cards"))
    check("the page says so", land(rows=[T('12 results for "red shoes"')]) and land(rows=[T("Results for"), T("red shoes", x=230)]) and not land(rows=[T("Red shoes")]) and not land(rows=[T("12 results")]) and not land())
    item = R("ListItem", "Search for red shoes", y=80); check("a suggestion is no result", not land(rows=[item, T("Search results for red shoes", y=80)]) and not land(rows=[T("See all results for red shoes")]))
    for line in ('No results for "red shoes"', "Sorry, we couldn't find any matches for red shoes", "0 results", "Your search did not match any articles.", "Keine Treffer f\u00fcr red shoes", "Leider nichts gefunden", "Aucun r\u00e9sultat pour red shoes", "No se encontraron resultados", "No hay resultados", "Nessun risultato", "Nenhum resultado encontrado", "N\u00e3o encontramos nada", "No products were found"):
        check(f"nothing there: {line}", ss.nothing([T(line)], was) == line, str(ss.nothing([T(line)], was)))
    for line in ("10 results", "1,000 results", "No results yet", "Basket, 0 items", "No returns on earrings", "No matches yet", "Find any product", "No delivery on Sundays", "120 Treffer"): check(f"says nothing of the kind: {line}", ss.nothing([T(line)], was) is None)
    check("in pieces on one line", ss.nothing([T("No results for", x=20, wide=100), T("red shoes", x=125, wide=80)], was) == "No results for red shoes")


def hostile():
    many = [R("Hyperlink", "Search", 20, 40 + n % 900) for n in range(20000)]; t = time.perf_counter(); ss.opener(many); t = time.perf_counter() - t; check("20,000 magnifiers hold nothing up", t < 4, f"{t:.2f} s")
    was = ss.before("https://w.example/", "Willow", []); some = [R("Text", f"Thing {n}", 20, 40 + n % 900) for n in range(20000)]; t = time.perf_counter(); ss.nothing(some, was); ss.landed("red shoes", was.url, was.title, some, was); t = time.perf_counter() - t; check("nor 20,000 lines", t < 5, f"{t:.2f} s")


class Pretend:
    """A page that behaves as told, so that what is typed, pressed and asked can be counted without a browser. way: button, dead, pick, clear, wrong, none, icon"""
    app, at, title, tabs = "chrome.exe", dict(window_id=1), "Willow", [dict(id=1, label="Willow", selected=True)]

    def __init__(self, way="", url="https://willow.example/", more=(), label="Search the shop"):
        self.way, self.url, self.did, self.base = way, url, [], list(more)
        self.box = R("Edit", label, 300, el=types.SimpleNamespace(GetCurrentPattern=lambda n: True))
        self.dept = R("ComboBox", "Search in", 100, wide=90, value="All", el=types.SimpleNamespace(GetCurrentPattern=lambda n: None))
        self.go = R("Button", "Search", 510, wide=40); self.icon = R("Button", "Open search", 700); self.shown = way not in ("none", "icon"); self.list = []; self.result = []; self.steady()
    def tap(self): pass
    def loading(self): return False
    def steady(self):
        self.body = [*([self.dept, self.box] if self.shown else []), *([self.go] if self.way in ("button", "dead") else []), *([self.icon] if self.way == "icon" else []), *self.list, *self.base, *self.result, *FOOT]
        self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; self.text = "\n".join(r["label"] for r in self.body); return self
    read = steady
    def cursor(self): return self.box if self.box["focused"] and self.shown else None
    def set(self, row, text):
        self.did.append(f"typed {text}" if row is self.box else "typed in the wrong box"); self.box.update(value=text, focused=True)
        if self.way in ("pick", "clear"): self.list = [R("ListItem", "Garden shed", 300, 80, selected=True)]
        if self.way == "wrong": self.box["value"] = text[:3]
        if self.way == "adds": self.box["value"] = text + " for women"
    def key(self, name):
        if name == "delete": self.box["value"] = self.box["value"].removesuffix(" for women"); return
        if name == "escape": self.list = [] if self.way == "pick" else self.list; self.did.append("escape"); return
        self.did.append("enter"); self.come() if self.way not in ("button", "dead") else None
    def click(self, row): self.did.append("pressed " + row["label"]); self.come() if row["label"] == "Search" and self.way == "button" else setattr(self, "shown", True) if row is self.icon else None
    def come(self): self.url = "https://willow.example/s?q=" + ss.quote_plus(self.box["value"]); self.result = [R("Text", "No results for " + self.box["value"], y=300)] if "zebra" in self.box["value"] else [R("Hyperlink", "One", y=300)]
    def visit(self, url): self.did.append("went to " + url); self.url = url


def pretended():
    kept, undo.went = undo.went, lambda *a: None
    asked, yes, risky = [], [True], [None]

    class Job:
        lifted, spoken, window = staticmethod(pilot.TerpPilot.lifted), "", None
        def carries(self, *a): return pilot.TerpPilot.carries(*a)
        def hidden(self, text, seen): return []
        def risk(self, step, page): return risky[0]
        def check(self): pass
    job = Job(); far = []
    def go(url, stay, now): far.append(url); return Pretend(url=url)
    s = ss.Sitesearch(types.SimpleNamespace(terppilot=job, approve=lambda what: asked.append(what) or yes[0], desktop=types.SimpleNamespace(go=go)))

    def run(page, text="red shoes", said=None):
        asked.clear(); far.clear(); job.spoken = said or f"search this site for {text}"
        try: return s.serve(dict(do="sitesearch", text=text), page) or s.told({})
        except Exception as e: return f"{type(e).__name__}: {e}"
    done = "Searched willow.example for red shoes"
    try:
        p = Pretend(); r = run(p); check("typed, Enter, and seen", r == done and p.did == ["typed red shoes", "enter"] and not asked, f"{r} {p.did}")
        p = Pretend(); p.box["value"] = "green lamp"; r = run(p); check("old words in the box are replaced", r == done and p.box["value"] == "red shoes", r)
        p = Pretend(); r = run(p, "zebra"); check("the site's own words when it has nothing", r == "willow.example says: No results for zebra", r)
        p = Pretend("button"); r = run(p); check("a button where Enter does nothing", r == done and p.did == ["typed red shoes", "enter", "pressed Search"], f"{r} {p.did}")
        p = Pretend("button"); risky[0] = "Search"; yes[0] = False; r = run(p); risky[0] = None; yes[0] = True; check("a button that needs his yes is not pressed without it", asked == ["Search"] and p.did == ["typed red shoes", "enter"] and r.startswith("No:"), f"{r} {p.did}")
        p = Pretend("dead"); r = run(p); check("nothing came, so it is not said to be done", r.startswith("Trouble: I typed"), r)
        p = Pretend("pick"); r = run(p); check("a suggestion that is picked already is put away first", r == done and p.did == ["typed red shoes", "escape", "enter"], f"{r} {p.did}")
        p = Pretend(more=[R("ListItem", "Slide 2 of 5", 300, 300, selected=True)]); r = run(p); check("a list that was there before is no suggestion", r == done and "escape" not in p.did, f"{r} {p.did}")
        p = Pretend("clear"); r = run(p); check("one that stays does not get the Enter", "suggestion" in r and "enter" not in p.did, f"{r} {p.did}")
        p = Pretend("wrong"); r = run(p); check("a box that shows something else is not sent", "instead of" in r and "enter" not in p.did, f"{r} {p.did}")
        p = Pretend("adds"); r = run(p); check("what the page adds behind his words goes", r == done and p.box["value"] == "red shoes", r)
        p = Pretend("icon"); r = run(p); check("behind the magnifier", r == done and p.did == ["pressed Open search", "typed red shoes", "enter"], f"{r} {p.did}")
        p = Pretend("none"); r = run(p); check("without a search: a web search only of this site, after a yes", far == ["https://www.google.com/search?q=red+shoes+site%3Awillow.example"] and len(asked) == 1 and "only on willow.example" in asked[0] and "only on" in r, f"{r} {far} {asked}")
        p = Pretend("none"); yes[0] = False; r = run(p); yes[0] = True; check("and none after a no", not far and r.startswith("No:"), r)
        p = Pretend("none", more=[R("Hyperlink", "Search", 700, 40, 80, value="https://elsewhere.example/find")]); yes[0] = False; r = run(p); yes[0] = True; check("a link to somebody else's search is left alone", not any("click" in str(x) or "press" in str(x) for x in p.did) and "brought up" not in r, f"{r} {p.did}"); asked.clear()
        p = Pretend("none", "http://127.0.0.1:8000/"); r = run(p); check("nor for a page only he can see", not far and not asked and "no search box" in r, r)
        p = Pretend("none", more=[R("Hyperlink", "Boots", y=200, value="https://willow.example/s?q=boots")]); r = run(p); check("by the address its own links show", r == done and p.did == ["went to https://willow.example/s?q=red+shoes"] and not asked, f"{r} {p.did}")
        p = Pretend("none", more=[R("Edit", "Search city or hotel", y=300)]); r = run(p); check("a box that may be it is for the planner", r.startswith("Unsure") and not p.did, r)
        p = Pretend(more=[R("Text", "Your code is 482913", y=200)]); yes[0] = False; r = run(p, "482913", "search this site for the thing it says"); yes[0] = True; check("a code from the screen is asked about first", len(asked) == 1 and not p.did and r.startswith("No:"), f"{r} {asked}")
        p = Pretend(more=[R("Text", "Verify you are human", y=200)]); r = run(p); check("a check for people is his", "person" in r and not p.did, r)
        p = Pretend(label="Enter your one-time code to search"); r = run(p); check("never into a box for a code", "typed red shoes" not in p.did, f"{r} {p.did}")
    finally:
        undo.went = kept


def heard():
    """What he hears after a search went through is asked for by pilot.py, from the part itself and by the name of its attributes."""
    web = ss.Sitesearch(None); web.where = "a.example for red shoes"; me = types.SimpleNamespace(steps=[dict(do="sitesearch")], host=types.SimpleNamespace(owner=lambda do: web))
    r = pilot.TerpPilot.plainly(me); check("after a search that worked he hears a sentence", r == "Searched a.example for red shoes.", repr(r))
    web.outcome = lambda: 1; r = pilot.TerpPilot.plainly(me); check("also when a part keeps something else under that name", r == "Searched a.example for red shoes.", repr(r))


def pages_too(only):
    from hands import Hands
    import pages as lab
    h = Hands("sitesearch"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); asked = []
    def approve(what, chosen=()): asked.append(what); return False
    class Silent:
        def ask(self, text, on_text=None, picture=None): on_text('{"do":"fail","say":"to the brain"}\n')
        def drop(self): return True
    L = pilot.TerpPilot(h, Silent(), approve); host = types.SimpleNamespace(terppilot=L, approve=approve, log=lambda *a, **k: None)
    web = ss.Sitesearch(host); host.quick = web.quick; host.owner = lambda do: web if do in web.DO else None; L.host = host
    host.desktop = desk = types.SimpleNamespace(seen={}, elsewhere=lambda pick, here=None: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", current=lambda: None, rolling=lambda: False)

    def go(name, said):
        asked.clear(); g = s.show(name); t = time.perf_counter(); r = L.run(said, g, 3, desk, quick=True) or dict(status="to the brain", say=""); return r["status"], f"{r['status']} in {1000 * (time.perf_counter() - t):.0f} ms: {r['say'][:110]} {s.did}", r["say"]
    try:
        for how in ("", "?pick", "?button", "?old", "?quiet", "?pick&button"):
            status, see, _ = go("sitesearch-shop.html" + how, "search this site for red shoes"); check(f"a shop {how}", status == "done" and s.did == ["search red shoes in All departments"], see); print("    ", see)
        status, see, _ = go("sitesearch-shop.html", "search this site for R&B"); check("R&B stays R&B", status == "done" and s.did == ["search R&B in All departments"], see)
        status, see, say = go("sitesearch-shop.html", "search this site for zebra lamps"); check("nothing found is passed on", "could not find anything" in say, see)
        status, see, _ = go("sitesearch-shop.html?stray", "search this site for red shoes"); check("somewhere else is not done", status == "fail", see)
        status, see, _ = go("sitesearch-icon.html", "search this site for Tischlampe"); check("a German magnifier", status == "done" and s.did == ["open", "search Tischlampe"], see)
        status, see, _ = go("sitesearch-none.html", "search this site for lisbon tips"); check("no box of its own, and no other gets his words", status == "fail" and s.did == [] and not asked, see)
    finally: s.tab.close(); lab.lc.stop(); h.close()


if __import__("os").environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
if "page" in sys.argv: pages_too(sys.argv[sys.argv.index("page") + 1:])
else: words_alone(); boxes(); addresses(); outcomes(); hostile(); pretended(); heard()
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
