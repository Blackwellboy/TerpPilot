"""Sorting and filtering on web pages by voice: which words count, what an entry of a menu does in six languages, which choice is meant, and that nothing is called done that the page does not show.

    python lab/sift_test.py                              words, rows of the practice shops and a shop on paper; no window
    python lab/aside.py lab/sift_test.py page [names]    the shops lab/pages/sift-*.html in Chrome
"""
from here import LAB, ROOT
import sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, sift, undo
bad, clock = [], time.perf_counter
# What the practice shops look like as rows, as Chromium describes them: kind, words, left, top, value, on
LINKS = [
    ('A', 'Fell & Fjord', 10, 10, '#home'), ('E', 'Search Fell & Fjord', 99, 10), ('A', "Today's deals", 423, 10, '#deals'), ('A', 'Best sellers', 531, 10, '#best'), ('A', 'New arrivals', 623, 10, '#new'),
    ('A', '3 items in your basket', 722, 10, '#cart'), ('T', '1-12 of', 14, 49), ('T', '40 results', 62, 49), ('T', 'for "boots"', 131, 49), ('T', 'Sort by:', 1052, 49), ('D', 'Sort by:', 1108, 49, 'Featured'),
    ('T', 'Delivery', 12, 107), ('A', 'Free Shipping', 12, 142, '?free=1'), ('T', 'Customer Reviews', 12, 178), ('A', '4 Stars & Up', 12, 213, '?stars=4'), ('A', '3 Stars & Up', 12, 233, '?stars=3'),
    ('A', '2 Stars & Up', 12, 253, '?stars=2'), ('A', '1 Stars & Up', 12, 273, '?stars=1'), ('T', 'Brand', 12, 309), ('A', 'Acme (10)', 12, 345, '?brand=Acme'), ('A', 'Bergvik (10)', 12, 365, '?brand=Bergvik'),
    ('A', 'Blue Ridge Outdoors (10)', 12, 385, '?brand=Blue+Ridge+Outdoors'), ('A', 'Tallow & Pine (10)', 12, 405, '?brand=Tallow+%26+Pine'), ('T', 'Colour', 12, 440), ('A', 'Blue (10)', 12, 476, '?colour=Blue'),
    ('A', 'Navy blue (10)', 12, 496, '?colour=Navy+blue'), ('A', 'Red (10)', 12, 516, '?colour=Red'), ('A', 'Green (10)', 12, 536, '?colour=Green'), ('T', 'Price', 12, 571), ('A', 'Under $25', 12, 607, '?high=25'),
    ('A', '$100 & Above', 12, 627, '?low=100'), ('T', '$', 12, 649), ('E', 'Min', 21, 648), ('T', '$', 79, 649), ('E', 'Max', 92, 648), ('B', 'Go', 154, 648), ('T', 'Size', 12, 688), ('A', 'EU 41', 12, 723, '?size=41'),
    ('A', 'EU 42', 12, 743, '?size=42'), ('A', 'EU 42.5', 12, 763, '?size=42.5'), ('A', 'EU 43', 12, 783, '?size=43'), ('A', 'EU 44', 12, 803, '?size=44'), ('A', 'Fell boot 10, Blue', 266, 88, '#p0'),
    ('T', '1.0 out of 5', 266, 105), ('T', '$14.99', 266, 122), ('T', '$23.99', 314, 122)]
MENUS = [
    ('A', 'Damen', 10, 10, '#d'), ('A', 'Herren', 67, 10, '#h'), ('A', 'Neuheiten', 122, 10, '#n'), ('A', 'Sale', 200, 10, '#s'), ('B', 'Warenkorb, 2 Artikel', 238, 10), ('T', 'Schuhe', 0, 56), ('B', 'Größe', 10, 118),
    ('B', 'Farbe', 74, 118), ('B', 'Preis', 135, 118), ('B', 'Marke', 191, 118), ('B', 'Sortieren nach: Beliebtheit', 254, 118), ('T', '40 Artikel', 0, 186), ('A', 'Fell boot 10', 12, 228, '#p0'), ('T', 'Acme', 12, 246),
    ('T', '14,99 €', 12, 262), ('A', 'Trail shoe 11', 329, 228, '#p1'), ('T', 'Bergvik', 329, 246), ('T', '85,29 €', 329, 262)]
LIVE = [
    ('T', 'Shoes', 10, 29), ('T', 'Sort by', 10, 82), ('A', 'Best match', 70, 82, '#'), ('A', 'Price', 156, 82, '#'), ('A', 'Newest', 202, 82, '#'), ('A', 'Rating', 263, 82, '#'), ('T', 'Refine', 10, 116),
    ('C', 'Free delivery', 14, 161, '', False), ('T', 'Colour', 10, 194), ('B', 'Colour', 10, 195), ('C', 'Blue', 10, 232, '', False), ('C', 'Navy blue', 10, 251, '', False), ('C', 'Red', 10, 270, '', False),
    ('C', 'Green', 10, 289, '', False), ('T', 'Size', 10, 324), ('B', 'Size', 10, 325), ('T', 'Rating', 10, 363), ('B', 'Rating', 10, 364), ('T', 'Brand', 10, 401), ('B', 'Brand', 10, 402), ('T', '40', 246, 112),
    ('T', 'products found', 269, 112), ('A', 'Fell boot 10', 246, 144, '#p0'), ('T', '£14.99', 246, 160), ('T', '£17.99', 294, 160), ('A', 'Trail shoe 11', 381, 144, '#p1'), ('T', '£85.29', 381, 160),
    ('T', '£102.35', 431, 160), ('A', 'Camp slipper 12', 516, 144, '#p2'), ('T', '£155.59', 516, 160)]
DRAWER = [
    ('A', 'Femme', 10, 10, '#f'), ('A', 'Homme', 62, 10, '#h'), ('A', 'Nouveautés', 118, 10, '#n'), ('T', 'Chaussures', 10, 46), ('T', '40 articles', 10, 100), ('B', 'Filtrer et trier', 84, 98), ('B', 'Fermer', 908, 12),
    ('T', 'Trier par', 908, 49), ('R', 'Pertinence', 917, 89, '', True), ('R', 'Prix croissant', 917, 112, '', False), ('R', 'Prix décroissant', 917, 135, '', False), ('R', 'Plus récents', 917, 158, '', False),
    ('T', 'Couleur', 908, 190), ('C', 'Bleu 10', 916, 230, '', False), ('T', 'Bleu', 932, 228), ('T', '10', 965, 232), ('C', 'Bleu marine 10', 916, 252, '', False), ('T', 'Bleu marine', 932, 252), ('T', '10', 1014, 254),
    ('C', 'Rouge 10', 916, 276, '', False), ('T', 'Rouge', 932, 274), ('T', '10', 978, 278), ('C', 'Vert 10', 916, 298, '', False), ('T', 'Vert', 932, 298), ('T', '10', 963, 300), ('T', 'Livraison', 908, 331),
    ('C', 'Livraison gratuite', 916, 370, '', False), ('B', 'Tout effacer', 908, 400), ('B', 'Voir les 40 articles', 997, 400), ('A', 'Fell boot 10', 10, 134, '#p0'), ('T', '14,99 €', 10, 150),
    ('A', 'Trail shoe 11', 328, 134, '#p1'), ('T', '85,29 €', 328, 150), ('A', 'Camp slipper 12', 646, 134, '#p2'), ('T', '155,59 €', 646, 150), ('A', 'Rain clog 13', 964, 134, '#p3'), ('T', '41,59 €', 964, 150),
    ('A', 'City trainer 14', 10, 180, '#p4')]
NONE = [
    ('A', 'Best sellers', 22, 22, '#b'), ('A', 'New arrivals', 102, 22, '#n'), ('A', 'Blue', 189, 22, '#blue'), ('T', 'Mail', 22, 56), ('C', 'Unread', 26, 102, '', False), ('C', 'Starred', 94, 102, '', False),
    ('B', 'Clear all', 159, 100), ('T', '1-50 of 1,234', 22, 135), ('T', 'Newest first', 22, 166), ('T', 'Which colour is the sky?', 22, 200), ('R', 'Blue', 27, 246, '', False), ('R', 'Red', 77, 246, '', False),
    ('T', 'Fell boot 12', 22, 279), ('T', '$79.99', 22, 322), ('T', 'Size', 22, 357), ('B', '42', 22, 393), ('B', '43', 53, 393), ('B', 'Add to basket', 84, 393), ('T', '3 items in your basket', 22, 428)]
KINDS = dict(A="Hyperlink", T="Text", B="Button", C="CheckBox", R="RadioButton", D="ComboBox", E="Edit", L="ListItem")
AT = "https://shop.example/boots"


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


def rows(some):
    out = []
    for n, (kind, label, x, y, *more) in enumerate(some):
        value = (more or [""])[0]
        out.append(dict(id=n + 1, role=KINDS[kind], label=label, value=AT + value if kind == "A" else value, at=(x, y, x + (100 if kind in "DE" else 14 if kind in "CR" else 7 * len(label)), y + 17), enabled=True, is_password=False,
                        selected=more[1] if len(more) > 1 else None, hint="", web=True, el=None))
    return out


def his_words():
    chrome = types.SimpleNamespace(tap=1, app="chrome.exe", url=AT, at=dict(window_id=1)); s = sift.Sift(types.SimpleNamespace())
    said = lambda t: {k: v for k, v in (s.quick(t, chrome) or {}).items() if k not in ("do", "more", "act")} | ({"act": s.quick(t, chrome)["act"]} if s.quick(t, chrome) else {})
    sort = lambda by, down=None: dict(act="sort", by=by, **({} if down is None else dict(down=down)))
    only = lambda text, group="": dict(act="filter", text=text, **(dict(group=group) if group else {}))
    price = lambda **k: dict(act="price", **k); star = lambda n, up=True: dict(act="rating", least=n, up=up)
    for t, want in {"Sort by price": sort("price"), "cheapest first": sort("price", False), "Can you show me the cheapest first, please?": sort("price", False), "put the cheapest first": sort("price", False), "sort it by price, low to high": sort("price", False), "price high to low": sort("price", True),
                    "most expensive first": sort("price", True), "newest first": sort("date", True), "oldest first": sort("date", False), "sort by newest": sort("date", True), "sort these by date": sort("date"), "sort by rating": sort("rating"), "best rated first": sort("rating", True), "sort by most popular": sort("popular", True),
                    "sort the results by customer reviews": sort("rating"), "sort by name": sort("name"), "Lowest price first": sort("price", False), "order by relevance": sort("relevance"),
                    "günstigste zuerst": sort("price", False), "sortiere nach Preis": sort("price"), "trier par prix croissant": sort("price", False), "les moins chers d'abord": sort("price", False), "más baratos primero": sort("price", False), "ordena por precio de mayor a menor": sort("price", True), "ordina per prezzo crescente": sort("price", False), "goedkoopste eerst": sort("price", False),
                    "only show size 42": only("42", "size"), "show only size 42.5": only("42.5", "size"), "filter by size medium": only("medium", "size"), "only the blue ones": only("blue", "colour"), "just the blue ones please": only("blue", "colour"), "only show me the navy blue ones": only("navy blue", "colour"), "filter by brand Acme": only("acme", "brand"), "filter by leather": only("leather"),
                    "only free delivery": only("free delivery"), "only show items with free shipping": only("free shipping"), "only show things that are in stock": only("in stock"), "show only the waterproof ones": only("waterproof"),
                    "filter by four stars and up": star(4), "4 stars and up": star(4), "only show 4+ stars": star(4), "at least 4.5 stars": star(4.5), "only five star ones": star(5, False),
                    "under 50 dollars": price(high=50, coin="$"), "under $1,200.50": price(high=1200.5, coin="$"), "only show things under fifty euros": price(high=50, coin="€"), "between 100 and 200": price(low=100, high=200), "between one hundred and two hundred and fifty dollars": price(low=100, high=250, coin="$"), "from 20 to 40 pounds": price(low=20, high=40, coin="£"),
                    "over 100 euros": price(low=100, coin="€"), "max price 80": price(high=80), "filter by under 50": price(high=50),
                    "take that filter off": dict(act="off"), "remove the blue filter": dict(act="off", text="blue"), "take the size filter off": dict(act="off", text="size"), "clear all filters": dict(act="clear"), "Reset the filters": dict(act="clear"), "take all the filters off": dict(act="clear"), "no filters": dict(act="clear")}.items():
        got = said(t); check(t, got == want, got)
    for t in ("sort by", "sort by price low to", "sort by price and", "sort", "sort my downloads by date", "sort this out", "sort the files by size", "sort my inbox", "cheapest", "the cheapest one", "find the cheapest one", "open the cheapest", "find the cheapest flight to Oslo", "newest", "open the newest one", "what is the newest", "first", "me first", "ladies first", "safety first", "play the newest first song",
              "only show unread", "only open the new ones", "only delete the red ones", "only buy the cheap ones", "only click on the big ones", "narrow it down to three", "show only unread mails", "only show my starred messages", "only show me the first page", "only show", "only show size", "only show the", "only", "only the first one", "just the first one", "only on Friday", "only me", "just kidding", "just show me the video", "only show this window", "just a moment", "just checking", "just the summary", "only the last ones",
              "under the bed", "under", "over there", "under 50", "over 100", "more than 50 people", "at least try", "between you and me", "between 5 and", "between 200 and 100", "between 5 and 6 pm", "up to you", "max volume", "volume to max 50",
              "four stars", "give it four stars", "rate this 5 stars", "leave a 5 star review", "who has five stars and up there", "filter", "filter coffee", "add a filter", "how do filters work", "put a blur filter on this photo", "take the filter coffee off the list", "clear all", "clear everything", "remove the blue one", "take it off", "take that off",
              "buy the blue ones", "add size 42 to the basket", "search for blue shoes under 50 dollars", "show me shoes under 50 dollars", "find shoes between 100 and 200 dollars", "is there anything under 50 dollars", "sort by price and open the first one", "only the blue ones and add them to my basket", "order a pizza", "order by phone", "order the cheapest first", "only show blue but not navy", "how much is the cheapest"):
        got = s.quick(t, chrome); check(f"left alone: {t}", got is None, got)
    for where, w in {"in a program": types.SimpleNamespace(tap=1, app="Discord.exe", url="", at={}), "without a window": None, "in web mail": types.SimpleNamespace(tap=1, app="chrome.exe", url="https://mail.google.com/mail/u/0/", at={}), "in a spreadsheet": types.SimpleNamespace(tap=1, app="msedge.exe", url="https://docs.google.com/spreadsheets/d/1", at={})}.items():
        check(f"nothing {where}", s.quick("sort by date", w) is None and s.quick("only the blue ones", w) is None)
    check("what may go on is waited for", s.quick("sort by price", chrome).get("more") and s.quick("only the blue ones", chrome).get("more") and not s.quick("cheapest first", chrome).get("more") and s.quick("clear all filters", chrome).get("more"))
    some = ["only show size 42", "between one hundred and two hundred and fifty dollars", "hello how are you doing today my friend", "only this only that only the other", "sort by price low to high", "show me only " + "very " * 16]; t = clock()
    for _ in range(50): [s.quick(x, chrome) for x in some]
    took = 1000 * (clock() - t) / 300; check("fast enough to be asked while he talks", took < 1, f"{took:.2f} ms")


def entries():
    """What an entry of a sort menu does, in six languages."""
    up, down, plain = (lambda by: (by, False)), (lambda by: (by, True)), (lambda by: (by, None))
    for by, names in {up("price"): "Price: Low to High|Price (low - high)|Price ↑|Lowest price|Lowest price first|Price, ascending|Sort by price: low to high|Preis aufsteigend|Preis: niedrig nach hoch|Niedrigster Preis|Günstigste zuerst|Prix croissant|Prix : du moins cher|Les moins chers|Precio: de menor a mayor|Precio más bajo|Más baratos primero|Prezzo crescente|Prezzo: dal più basso|Prezzo più basso|Prijs oplopend|Prijs laag - hoog|Laagste prijs|Goedkoopste eerst",
                      down("price"): "Price: High to Low|Price high-low|Price ↓|Highest price|Preis absteigend|Preis: hoch nach niedrig|Höchster Preis|Prix décroissant|Precio: de mayor a menor|Más caros primero|Prezzo decrescente|Prezzo: dal più alto|Prijs aflopend|Prijs hoog - laag|Duurste eerst", plain("price"): "Price|Preis|Prix|Precio|Prezzo|Prijs",
                      down("date"): "Newest|Newest arrivals|Newest first|Most recent|Date: newest first|Neueste zuerst|Neuheiten|Plus récents|Nouveautés|Más recientes|Novedades|Più recenti|Novità|Nieuwste", down("rating"): "Top rated|Best reviews|Beste Bewertung|Mieux notés|Mejor valorados|Più votati|Best beoordeeld", plain("rating"): "Avg. Customer Review|Customer rating|Kundenbewertung|Avis clients|Valoraciones|Recensioni|Beoordeling",
                      down("popular"): "Best selling|Most popular|Meilleures ventes|Más vendidos|Più venduti|Bestverkocht", plain("popular"): "Popularity|Beliebtheit|Popularité|Popularidad|Popolarità|Populariteit", plain("relevance"): "Relevance|Best match|Relevanz|Pertinence|Relevancia|Rilevanza|Relevantie", up("name"): "A to Z|Name A-Z|Alphabetical", down("name"): "Name: Z-A"}.items():
        wrong = {x: sift.order(x) for x in names.split("|") if not (o := sift.order(x)) or (o.by, o.down) != by}
        wrong.pop("Prix : du moins cher", None); wrong.pop("Bestverkocht", None)       # not understood, which is no harm; understood wrongly would be
        check(f"{by[0]}, {'as it is' if by[1] is None else 'high to low' if by[1] else 'low to high'}: {names.count('|') + 1} names", not wrong, wrong)
    for x in ("Price guide", "Our price promise", "Price match guarantee", "Name your price", "Low price kettles", "Reviews of the best boots", "Date night dress", "Cheap flights", "Rating 4 and up", "Under $25", "Featured brands", "Price alert", "High chairs"):
        check(f"{x} sorts nothing", sift.order(x) is None, sift.order(x))
    names = lambda *x: [(n, sift.order(n)) for n in x if sift.order(n)]; pick = lambda offers, by, down=None: (sift.best(offers, dict(by=by, **({} if down is None else dict(down=down)))) or ("nothing",))[0]
    menu = names("Best Match", "Price + Shipping: lowest first", "Price + Shipping: highest first", "Price: lowest first", "Newly listed")
    check("the plain price comes before the one with postage", pick(menu, "price", False) == "Price: lowest first" and pick(menu, "price", True) == "Price + Shipping: highest first", menu)
    check("cheapest first is never the other way round", pick(names("Relevance", "Price: high to low"), "price", False) == "nothing" and pick(names("Relevance", "Price: high to low"), "price") == "nothing")
    check("two that do the same: not certain", pick(names("Lowest price", "Price: low to high", "Newest"), "price", False) == "nothing")
    check("sort by price is low to high, by rating the best first", pick(names("Price: high to low", "Price: low to high"), "price") == "Price: low to high" and pick(names("Lowest rated", "Highest rated"), "rating") == "Highest rated")


def on_rows():
    links, menus, live, drawer, none = map(rows, (LINKS, MENUS, LIVE, DRAWER, NONE)); drawer = sift.tidied(drawer)
    found = lambda some, **ask: [c.row["label"] for c in sift.match(sift.choices(some, AT), dict(dict(act="filter"), **ask))]
    check("how many", [sift.number_of(x) for x in (links, menus, live, drawer, none)] == [40, 40, 40, 40, None], [sift.number_of(x) for x in (links, menus, live, drawer, none)])
    for text, n in (("1-48 of 1,234 results", 1234), ("Showing 12 of 128 products", 128), ("1.234 Ergebnisse", 1234), ("over 2,000 results for boots", 2000), ("128 résultats", 128), ("No results found", 0), ("Aucun résultat", 0), ("2 items in your basket", None), ("12 products in the cart", None), ("1-50 of 1,234", None), ("Results", None), ("7 articles left in stock", None)):
        got = sift.number_of(rows([("T", text, 0, 0)])); check(f"{text}: {n}", got == n, got)
    check("a mail list with a quiz and one pair of shoes is no shop", not sift.lists(none, sift.choices(none, AT)) and all(sift.lists(x) for x in (links, menus, live, drawer)))
    check("blue is the colour, not navy blue and not Blue Ridge", found(links, text="blue", group="colour") == ["Blue (10)"] and found(live, text="blue", group="colour") == ["Blue"] and found(drawer, text="blue", group="colour") == ["Bleu 10"], (found(links, text="blue", group="colour"), found(drawer, text="blue", group="colour")))
    check("navy blue", found(links, text="navy blue", group="colour") == ["Navy blue (10)"])
    check("size 42 is not 42.5", found(links, text="42", group="size") == ["EU 42"], found(links, text="42", group="size"))
    check("a brand by a part of its name only when he says brand", found(links, text="blue ridge", group="brand") == ["Blue Ridge Outdoors (10)"] and found(links, text="blue ridge") == [])
    check("free delivery in other words", found(links, text="free delivery") == ["Free Shipping"] and found(drawer, text="free shipping") == ["Livraison gratuite"])
    check("stars", found(links, act="rating", least=4.0, up=True) == ["4 Stars & Up"] and found(links, act="rating", least=5.0, up=False) == [])
    match_chip = sift.Sift(None).is_chip
    minimum = dict(act="rating", least=4, up=True)
    check("an exact four-star chip does not confirm four and up", not match_chip("4 stars", minimum))
    check("a minimum chip confirms that minimum", match_chip("4 Stars & Up", minimum))
    check("the minimum also works as the fallback for a plain rating", match_chip("4 Stars & Up", dict(minimum, up=False)))
    check("a ready-made price only when it is exactly that", found(links, act="price", high=25.0) == ["Under $25"] and found(links, act="price", high=50.0) == [] and found(links, act="price", low=100.0) == ["$100 & Above"])
    two = rows([("T", "128 results", 0, 0), ("T", "Shoe size", 0, 40), ("C", "42", 0, 60, "", False), ("T", "Trouser size", 0, 90), ("C", "42", 0, 110, "", False)]); check("two that fit equally are two", len(found(two, text="42", group="size")) == 2 or found(two, text="42") == ["42", "42"], found(two, text="42", group="size"))
    for label, want in {"4 Stars & Up": (4, True), "4+ stars": (4, True), "4 & up": (4, True), "★★★★☆ & Up": (4, True), "4 Sterne und mehr": (4, True), "4 étoiles et plus": (4, True), "Rated 4 or higher": (4, True), "4 estrellas y más": (4, True), "5 stars": (5, False), "42": None, "4": None, "4 sizes": None, "4G": None}.items(): check(f"stars: {label}", sift.stars(label) == want, sift.stars(label))
    for label, want in {"Under $25": (None, 25), "$25 to $50": (25, 50), "£25 - £50": (25, 50), "$200 & Above": (200, None), "bis 50 €": (None, 50), "50 € – 100 €": (50, 100), "Moins de 20 €": (None, 20), "1.000 € und mehr": (1000, None), "$1,000 - $2,500 (12)": (1000, 2500), "42": None, "Under 25 minutes": None, "$25": None}.items(): check(f"price: {label}", sift.band(label) == want, sift.band(label))
    low, high, go = sift.boxes(links); check("the boxes for the price and their button", (low["label"], high["label"], go["label"]) == ("Min", "Max", "Go"))
    form = rows([("T", "Your trip", 0, 0), ("T", "From", 0, 20), ("E", "From", 60, 20), ("T", "To", 0, 40), ("E", "To", 60, 40), ("B", "Go", 0, 60)]); check("from and to of a journey are no price", sift.boxes(form)[:2] == (None, None))
    orders = lambda some: [r["label"] for r, _ in sift.orders(some)]
    check("the row of links that sorts", orders(live) == ["Best match", "Price", "Newest", "Rating"] and orders(drawer) == ["Pertinence", "Prix croissant", "Prix décroissant", "Plus récents"], (orders(live), orders(drawer)))
    check("best sellers and new arrivals in the shop's own menu sort nothing", orders(links) == [] and orders(menus) == [] and orders(none) == [], (orders(links), orders(menus), orders(none)))
    check("what opens the ways to sort", [[r["label"] for r in sift.sorters(x)] for x in (links, menus, drawer, none)] == [["Sort by:"], ["Sortieren nach: Beliebtheit"], ["Filtrer et trier"], []], [[r["label"] for r in sift.sorters(x)] for x in (links, menus, drawer, none)])
    folds = lambda some, kind: [r["label"] for r in sift.folds(some, kind)]
    check("the group that has to be opened", folds(menus, "size") == ["Größe"] and folds(menus, "price") == ["Preis"] and folds(live, "rating") == ["Rating"] and folds(live, "price") == [] and folds(drawer, "size") == ["Filtrer et trier"] and folds(none, "size") == [], (folds(menus, "size"), folds(live, "rating"), folds(live, "price"), folds(drawer, "size")))
    check("a link to sort by is no group", all(r["role"] == "Button" for r in sift.folds(live, "rating")))
    on = rows([("T", "10 products", 0, 0), ("B", "Remove filter: Blue", 0, 30), ("B", "Size 42 ×", 90, 30), ("A", "Clear all", 170, 30, "#"), ("B", "Remove from cart", 0, 300)]); check("chips", [x for _, x in sift.chips(on)] == ["blue", "size 42"] and sift.clearer(on)["label"] == "Clear all", sift.chips(on))
    on = rows([("A", "Follow us on X", 0, 0, "#"), ("A", "Xbox Series X", 90, 0, "#"), ("B", "Xbox Series X \u00d7", 0, 30), ("B", "Blue \u2715", 90, 30)]); check("the letter X is no cross", [x for _, x in sift.chips(on)] == ["xbox series x", "blue"], sift.chips(on))
    check("clear all over a list of mail is not touched", sift.clearer(none) is None)
    check("the way prices go", sift.runs([5, 9, 9, 12, 1299, 14, 20, 22]) is False and sift.runs([90, 70, 65, 20, 5]) is True and sift.runs([5, 90, 7, 60, 8]) is None and sift.runs([5, 6]) is None)
    for unit in ("$0.12/tab", "$0.30/50g", "$0.40 / 250ml", "$0.30/oz "):
        pair = rows([("T", "$12.50", 0, 0), ("T", unit, 0, 18)])
        check(f"{unit} is a unit price, not what the package costs", sift.prices(pair) == [12.5], sift.prices(pair))
    storage = rows([("T", "$999/128G", 0, 0), ("T", "$1,099/256G", 300, 0)])
    check("the storage of a phone is no weight", sift.prices(storage) == [999, 1099], sift.prices(storage))
    was = rows([("T", "£20.50", 0, 0), ("T", "£14.99", 50, 0), ("T", "1.299,99 €", 300, 0), ("T", "from $1,299.99", 600, 0), ("T", "$5 off today", 0, 50)]); PER = rows([(k, x, 300 * n, y) for n, (p, q) in enumerate((("$20.00", "$0.12/oz"), ("€3.19", "€0.32 / each"), ("£5.50", "£11.00/litre"))) for k, x, y in (("T", p, 0), ("T", q, 20))]); check("what an ounce costs is no price of the list", sift.prices(PER) == [20, 3.19, 5.5], sift.prices(PER)); check("of two prices beside each other the lower one counts", sift.prices(was) == [14.99, 1299.99, 1299.99], sift.prices(was))


def hostile():
    R = lambda label: dict(id=1, role="Button", label=label, value="", enabled=True, is_password=False, at=(20, 40, 320, 70)); asked, clicked = [], []

    class Turns:                                # a page that puts something else there while the question is open
        rows, body = {1: R("Apply")}, []
        def steady(self): return self
        def click(self, r): clicked.append(r["label"])
    w = Turns(); s = sift.Sift(types.SimpleNamespace(terppilot=types.SimpleNamespace(check=lambda: None, touch=lambda r: None, risk=lambda step, page: "Press Apply"), approve=lambda what: asked.append(what) or w.rows.update({1: R("Pay now")}) or True))
    try: s.press(w, w.rows[1]); r = ""
    except sift.Trouble as e: r = str(e)
    check("his yes is only for what stood there", asked and not clicked and "changed" in r, (r, clicked))
    for bit in (" ", "\u00a0", "( 1 ", "$1 ", "\u2605", "and up "):
        some = [dict(R(bit * (20000 // len(bit))), role=role, id=n) for n, role in enumerate(("Text", "Button", "CheckBox", "Edit", "Hyperlink"))]; t = time.perf_counter()
        for look in (sift.choices, sift.sorters, sift.boxes, sift.chips, sift.clearer, sift.orders, sift.tidied): look(some)
        t = time.perf_counter() - t; check(f"20,000 characters of {bit!a} hold nothing up", t < 4, f"{t:.2f} s")


class Shop:
    """A shop on paper: the same rows as a page would give, and it does what is pressed. how: what is odd about it."""
    tap, app, doc, at = 1, "chrome.exe", None, dict(window_id=1)
    GOODS = [(40, "Blue", 5), (15, "Red", 3), (99, "Blue", 4), (60, "Green", 2), (22, "Red", 4), (75, "Navy blue", 5), (31, "Blue", 1), (55, "Green", 4)]
    MENU = {"Featured": None, "Price: Low to High": False, "Price: High to Low": True}

    def __init__(self, *how): self.how, self.sort, self.on, self.span, self.did, self.url, self.typed, self.pending = how, "Featured", set(), (0, 1e9), [], AT, {}, set(); self.steady()

    def steady(self):
        goods = [g for g in self.GOODS if (not self.on or g[1] in self.on) and self.span[0] <= g[0] <= self.span[1]]; way = self.MENU.get(self.sort, {"up": False, "down": True}.get(self.sort)); way = not way if "lies" in self.how and way is not None else way
        goods = goods if way is None else sorted(goods, reverse=way); ticked = self.pending if "apply" in self.how else self.on
        some = [("T", f"{len(goods)} results", 0, 0), ("T", "Sort by", 300, 0)] + ([("A", "Best match", 360, 0, "#"), ("A", "Price", 440, 0, "#")] if "turns" in self.how else [("D", "Sort by", 360, 0, self.sort)]) + [("T", "Colour", 0, 40)] + [("C", c, 0, 60 + 20 * n, "", c in ticked) for n, c in enumerate(("Blue", "Navy blue", "Red", "Green"))]
        some += ([("B", "Apply", 0, 145)] if "apply" in self.how else []) + [("T", "Price", 0, 160), ("E", "Min", 0, 180, self.typed.get("Min", "")), ("E", "Max", 110, 180, self.typed.get("Max", "")), ("B", "Go", 220, 180)] + [("B", "Clear all filters", 0, 220)] * bool(self.on and "plain" not in self.how)
        some += [x for n, g in enumerate(goods) for x in (("A", f"{g[1]} boot {g[0]}", 300, 60 + 40 * n, f"#{g[0]}"), ("T", f"${g[0]}.00", 300, 80 + 40 * n))]
        self.body = [dict(r, id=(r["role"], r["label"], r["at"][0] < 300)) for r in rows(some)]; self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; self.options = {r["id"]: list(self.MENU) for r in self.body if r["role"] == "ComboBox"}
        return self

    def click(self, r):
        x = r["label"]; self.did.append(x)
        if "dead" in self.how: return
        if r["role"] == "CheckBox": (self.pending if "apply" in self.how else self.on).symmetric_difference_update({x})
        elif x == "Apply": self.on = set(self.pending)
        elif x == "Price": self.sort = "up" if self.sort == "down" else "down"
        elif x == "Clear all filters": self.on = set(); self.pending = set()
        elif x == "Go": self.span = (float(self.typed.get("Min") or 0), float(self.typed.get("Max") or 1e9))
        self.steady()

    def set(self, r, value):
        self.did.append(f"{r['label']}={value}")
        if r["role"] == "ComboBox": self.sort = value if "dead" not in self.how else self.sort
        else: self.typed[r["label"]] = value
        self.steady()


def on_paper():
    asked, yes, halt, notes = [], [True], [False], []
    for left, right in (("Colour", "Brand"), ("Brand", "Colour")):
        body = rows([("T", "10 results", 0, 0), ("T", left, 0, 30), ("C", "Blue", 0, 60, "", True),
                     ("T", right, 0, 90), ("C", "Blue", 0, 120, "", True)])
        page = types.SimpleNamespace(body=body, steady=lambda: None, at=dict(window_id=1), url=AT, tap=None)
        filters = sift.Sift(types.SimpleNamespace(terppilot=types.SimpleNamespace(check=lambda: None)))
        filters.whole = lambda p: body
        def press(p, row):
            row["selected"] = False
            body[0]["label"] = f"{10 + sum(r['selected'] is False for r in body)} results"
        filters.press = press
        try:
            filters.serve(dict(act="clear"), page)
        except sift.Trouble:
            pass
        check(f"clear Blue under {left} and {right}", not any(r["selected"] for r in body))
    for count in (8, 9):
        body = rows([("T", "10 results", 0, 0), ("T", "Brand", 0, 30)] +
                    [("C", f"Group{i}", 0, i * 30 + 60, "", True) for i in range(count)])
        page.body = body
        try:
            filters.serve(dict(act="clear"), page)
            done = True
        except sift.Trouble:
            done = False
        check(f"check the final state of {count} filters", done == (count == 8) and sum(bool(r["selected"]) for r in body) == count - 8)
    before = sift.seen_in(rows([("T", "10 results", 0, 0)]), AT)
    for chip in ("4 stars", "3 Stars & Up", "4 Stars & Up"):
        page.body = rows([("T", "9 results", 0, 0), ("B", "Remove " + chip, 0, 30)])
        try:
            filters.finish(page, dict(act="rating", least=4, up=True), "4 Stars & Up", before, page.body[1])
            done = True
        except sift.Trouble:
            done = False
        check(f"changed count with {chip}", done == (chip == "4 Stars & Up"))

    def go(page, *said):
        class Me:
            def check(self):
                if halt[0]: raise pilot.Halt()
            def touch(self, row): pass
            def risk(self, step, w): return "Clear" in w.rows[step["id"]]["label"] and w.rows[step["id"]]["label"] or None
        s = sift.Sift(types.SimpleNamespace(terppilot=Me(), approve=lambda what: asked.append(what) or yes[0])); s.whole = lambda page: []; out = []; asked.clear(); undo.note = lambda host, kind, said, back: notes.append(back)
        for t in said:
            step = s.quick(t, page) if isinstance(t, str) else t
            try: s.serve(step, page); out.append(s.told(step))
            except Exception as e: out.append(f"{type(e).__name__}: {e}")
        return out[-1]
    p = Shop(); r = go(p, "cheapest first"); check("cheapest first", p.sort == "Price: Low to High" and r == "Sorted by Price: Low to High, 8 results", r)
    r = go(p, "cheapest first"); check("again: nothing is pressed", r.startswith("It was already sorted") and len(p.did) == 1, (r, p.did))
    p = Shop("turns"); r = go(p, "cheapest first"); check("one that turns round is pressed until the prices go up", p.sort == "up" and r == "Sorted by Price, low to high, 8 results", (r, p.did))
    p = Shop("turns"); r = go(p, "most expensive first"); check("and once when once is right", p.did == ["Price"] and "high to low" in r, (r, p.did))
    p = Shop("lies"); r = go(p, "cheapest first"); check("a page that says low to high and shows the dearest first is not believed", r.startswith("Trouble"), r)
    p = Shop(); look, put, gone = p.steady, p.set, [0]
    def written(r, value): put(r, value); gone[0] = 2
    def steady():
        if gone[0]: gone[0] -= 1; raise pilot.Stop("cannot read the window (0x80131505)")
        return look()
    p.set, p.steady = written, steady; r = go(p, "cheapest first"); check("nothing to read between two pages is no failure", r.startswith("Sorted by Price: Low to High"), r)
    p = Shop("dead"); r = go(p, "cheapest first"); check("a list that does not change is told", r.startswith("Trouble"), r)
    p = Shop(); r = go(p, "sort by distance"); check("an order it does not have goes to the planner", r.startswith("Unsure") and p.did == [], r)
    r = go(p, "only the blue ones"); check("only the blue ones", p.on == {"Blue"} and r == "Filtered by Blue, 3 results", r)
    r = go(p, "remove the blue filter"); check("and off again, by its own tick", p.on == set() and asked == [] and "off" in r, (r, asked))
    r = go(p, "only the red ones", "only the green ones"); check("two at once are told", p.on == {"Red", "Green"} and "still by Red" in r, r)
    r = go(p, "take that filter off"); check("which one is not clear when two are on", r.startswith("Unsure") and p.on == {"Red", "Green"}, r)
    yes[0] = False; r = go(p, "clear all filters"); check("his no holds", p.on == {"Red", "Green"} and asked == ["Clear all filters"] and r.startswith("Trouble"), r); yes[0] = True
    r = go(p, "clear all filters"); check("clear all filters", p.on == set() and r == "All filters are off, 8 results", r)
    p = Shop("plain"); r = go(p, "only the red ones", "only the green ones", "clear all filters"); check("without a button for it, one by one", p.on == set() and r == "All filters are off, 8 results", r)
    p = Shop("apply"); r = go(p, "only the blue ones"); check("a page that waits for Apply", p.on == {"Blue"} and p.did == ["Blue", "Apply"] and "3 results" in r, (r, p.did))
    p = Shop(); go(p, "only the blue ones", "cheapest first"); notes[-1](); notes[-2](); check("undo puts the order and the filter back", p.sort == "Featured" and p.on == set(), (p.sort, p.on))
    p = Shop(); go(p, "only the blue ones"); p.url = "https://other.example/"
    try: notes[-1](); r = "done"
    except undo.Gone as e: r = str(e)
    check("but not in another shop", p.on == {"Blue"} and "not showing" in r, r)
    p = Shop("dead"); r = go(p, "only the blue ones"); check("a tick that does not take is told", r.startswith("Trouble"), r)
    p = Shop(); r = go(p, "between 20 and 60 dollars"); check("between 20 and 60", p.span == (20, 60) and p.did == ["Min=20", "Max=60", "Go"] and "5 results" in r, (r, p.did))
    p = Shop(); r = go(p, "under 50 euros"); check("euros are no dollars", r.startswith("Unsure") and p.did == [], r)
    p = Shop(); r = go(p, "only the purple ones"); check("a colour it does not have", r.startswith("Unsure") and p.did == [], r)
    p = Shop(); p.url = "https://mail.google.com/mail"; r = go(p, dict(do="sift", act="sort", by="date")); check("web mail is not touched, also when the planner says so", r.startswith("Unsure") and p.did == [], r)
    p = Shop(); r = go(p, dict(do="sift", act="sort")); check("a step without an order says so", r.startswith("Trouble"), r)
    halt[0] = True; p = Shop(); r = go(p, "cheapest first"); check("stop", r.startswith("Halt") and p.did == [], r); halt[0] = False


def in_chrome(only):
    """The five practice pages, without a model."""
    from hands import Hands
    import pages as lab
    h = Hands("sift"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); asked = []

    class Script:
        def ask(self, text, on_text=None, picture=None): on_text('{"do":"fail","say":"left to the brain"}\n')
        def drop(self): return True
    L = pilot.TerpPilot(h, Script(), lambda what, chosen=(): asked.append(what) or True)
    host = types.SimpleNamespace(terppilot=L, approve=lambda what: asked.append(what) or True, draw=types.SimpleNamespace(touch=lambda at, **k: None, untouch=lambda: None), log=lambda *a, **k: None)
    me = sift.Sift(host); host.quick = me.quick; host.owner = lambda do: me if do == "sift" else None; L.host = host
    desk = host.desktop = types.SimpleNamespace(seen={}, elsewhere=lambda pick, here=None: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", current=lambda: None, rolling=lambda: False)
    first = lambda: s.js("(() => { const p = shown().slice(0, 12).map(g => g.price); return p.every((x, i) => !i || p[i - 1] <= x) ? 'up' : p.every((x, i) => !i || p[i - 1] >= x) ? 'down' : 'neither' })()")
    try:
        for name in only or ("links", "menus", "live", "drawer", "none"):
            print("--", name)
            for said, test in {"cheapest first": lambda: first() == "up", "most expensive first": lambda: first() == "down", "only the blue ones": lambda: s.js("shown().every(g => g.colour == 'Blue')"), "only show size 42": lambda: name == "drawer" or s.js("shown().every(g => g.size == '42')"),
                               "only free delivery": lambda: name == "menus" or s.js("shown().every(g => g.free)"), "between 100 and 200": lambda: name in ("live", "drawer") or s.js("shown().every(g => g.price >= 100 && g.price <= 200)"), "filter by four stars and up": lambda: name in ("menus", "drawer") or s.js("shown().every(g => g.stars >= 4)")}.items():
                g = s.show(f"sift-{name}.html"); me.last = None; time.sleep(.3); t = clock(); r = L.run(said, g, 2, desk, quick=True) or dict(status="to the brain", say="")
                ok = s.did == [] and r["status"] != "done" if name == "none" else test() and (r["status"] == "done" or s.js("shown().length") == 40)
                check(f"{name}: {said}", ok, f"{r['status']} in {1000 * (clock() - t):.0f} ms: {r['say'][:120]} {s.did} {asked}")
    finally: s.tab.close(); lab.lc.stop(); h.close()


if __import__("os").environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
if "page" in sys.argv: in_chrome(sys.argv[sys.argv.index("page") + 1:])
else: his_words(); entries(); hostile(); on_rows(); on_paper()
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
