"""A page of results without a model: what belongs together, what it costs, and what he meant.

    python lab/results_test.py                         the words and the rows alone, no window
    python lab/aside.py lab/results_test.py page       in Chrome, on the practice pages; with EDGE=1 in Edge
"""
from here import LAB, ROOT
import sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, results as R
from pc import Trouble
from pilot import Unsure
from results_rows import MORE, PAGES, ROLES
import bigsites_rows
bad, clock = [], time.perf_counter


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more if not ok else "", flush=True)
    bad.append(what) if not ok else None


def rows(name):
    return [dict(id=n, role=ROLES[r], at=(a, b, c, d), label=label, value=v[0] if v else "", enabled=True, selected=None, web=True, el=None) for n, (r, a, b, c, d, label, *v) in enumerate((PAGES | MORE)[name])]


def raised(kind, do):
    try: do()
    except kind as e: return str(e) or "yes"
    except Exception: return ""
    return ""


ALL = {n: R.cards(rows(n), ()) for n in PAGES}
by = lambda name, key: next((i for i in ALL[name] or [] if i.name.startswith(key)), None)


def money():
    one = lambda text: [(p["value"], p["money"], p["kind"], p["per"]) for p in R.prices(text)]
    for raw, want in (("$1\u202f299.99", 1299.99), ("$1\u00a0299.99", 1299.99), ("$5 200 tablets", 5)):
        line = R.pieces([dict(role="Text", at=(0, 0, 100, 20), label=raw)])[0][0]
        got = R.prices(line)
        check(f"a price on a card, {raw!r}", len(got) == 1 and got[0]["value"] == want, got)
    for raw, want in (("$1\u202f299.99", 1299.99), ("$1\u00a0299.99", 1299.99), ("$\u202f1\u202f299.99", 1299.99), ("$5 200 tablets", 5)):
        grid = []
        for n, (title, price) in enumerate((("Blue kettle", raw), ("Green kettle", "$22"), ("Red kettle", "$34"))):
            y = 50 + 120 * n
            grid.append(dict(id=2*n, role="Hyperlink", label=title, value=f"https://example.invalid/item/{n}", at=(30, y, 240, y + 20)))
            grid.append(dict(id=2*n+1, role="Text", label=price, value="", at=(30, y + 32, 240, y + 52)))
        found = R.cards(grid, ())
        check(f"compare actual cards with {raw!r}", found and found[0].price == want and R.pick(found, "price")[0].price == min(22, want) and grid[1]["label"] == raw, found)
    label = dict(role="Hyperlink", label="Gift card $1\u202f299.99", value="https://example.invalid/gift", at=(0, 0, 100, 20))
    item = R.read_card([label, dict(role="Text", label="$2 shipping", value="", at=(0, 40, 100, 60))], label)[0]
    check("the amount in its name is not the selling price", item.price is None, item.price)
    for text in ("45K USD 99 reviews", "45K USD 4 bedrooms"):
        got = one(text)
        check(f"counts after a suffix currency are not prices: {text!r}",
              len(got) == 1 and got[0][:2] == (45000, "$"), got)
    for text, want in {"$1,299.99": (1299.99, "$"), "1.299,99 €": (1299.99, "€"), "£20.50": (20.5, "£"), "1 299 €": (1299, "€"), "€ 1.299": (1299, "€"), "199,- €": (199, "€"), "US $12.00": (12, "$"), "CHF 1’250.50": (1250.5, "CHF"), "249 kr": (249, "kr"), "₹1,499": (1499, "₹"), "$60K": (60000, "$"), "C$15": (15, "C$"),
                       "AU $30": (30, "A$"), "49 zł": (49, "zł"), "$0.99": (.99, "$"), "EUR 12,50": (12.5, "€")}.items():
        got = one(text); check(f"a price: {text}", len(got) == 1 and got[0][:2] == want, got)
    for text, kind in {"Was: $20.00": "old", "UVP 899,00 €": "old", "statt 30 €": "old", "RRP £45": "old", "List Price: $9": "old", "$4.16/count": "unit", "2,50 € / 100 g": "unit", "£1.20 per litre": "unit", "1 kg = 3,99 €": "unit", "$5.99 delivery": "post", "+ 6,90 € Versand": "post", "Shipping: $4": "post", "Save $5": "aside", "$10 off": "aside",
                       "orders over $35": "aside", "or 4 payments of $8.00": "aside", "$14": "now", "Now $14": "now", "+ $20 taxes": "aside", "Coupon: $3": "aside"}.items():
        got = one(text); check(f"{kind}: {text}", bool(got) and got[0][2] == kind, got)
    for text, per in {"$129 per night": "night", "$25 an hour": "hour", "£34,000 a year": "year", "$9.99/mo": "month", "80 € pro Nacht": "night", "$40 per person": "person", "$12": ""}.items():
        got = one(text); check(f"for what: {text}", got[0][3] == per, got)
    p = R.prices("$10 - $24.99"); check("a range is one price", len(p) == 1 and (p[0]["value"], p[0]["upto"]) == (10, 24.99), p)
    for text in ("10,500 reviews", "1,234 reviews", "5,000 ratings", "12.345 Bewertungen", "10% off\n120 reviews", "50% off\n120 reviews"):
        check(f"no rating in {text!r}", R.rated(text)[0] is None, R.rated(text))
    for text, want in (("8.7 Excellent, 1,234 reviews", (8.7, 10, 1234)), ("9\nExcellent\n321 reviews", (9, 10, 321))):
        check(f"standalone rating in {text!r}", R.rated(text) == want, R.rated(text))
    check("numbers that are no price", not one("4.5 out of 5") and not one("2 beds · May 1 – 4") and not one("1,234 reviews"))
    for text, want in {"4.5 out of 5 stars\n1,234 ratings": (4.5, 5, 1234), "4,7 von 5 Sternen\n(1.204)": (4.7, 5, 1204), "★ 4.92\n(120)": (4.92, 5, 120), "4.6 (2.1K)": (4.6, 5, 2100), "Scored 8.7\nExcellent\n312 reviews": (8.7, 10, 312), "4.1/5": (4.1, 5, None), "Rated 4.5 out of 5\n(88)": (4.5, 5, 88),
                       "5-star hotel": (None, 5, None), "4 stars & up": (None, 5, None), "Pack of 5 (12)": (None, 5, None), "24/7 support": (None, 5, None), "10/10/2026": (None, 5, None)}.items():
        check(f"a rating: {text!r}", R.rated(text) == want, R.rated(text))
    for text, want in (("4.5 out of 5\n$29.99", (4.5, 5)), ("4,8 sur 5\r\n€14", (4.8, 5)), ("8/10\n£20", (8, 10)),
                       ("4/5  $20", (None, 5)), ("4/5\t%", (None, 5)), ("4/5/2026", (None, 5)), ("4/5 0", (None, 5))):
        check(f"rating and next line: {text!r}", R.rated(text)[:2] == want, R.rated(text))


def keys():
    h = R.home
    check("one thing has one key", len({h("https://www.shop.example/Blue-Kettle/dp/B0123/ref=sr_1_3?qid=1&sr=8-3"), h("https://shop.example/dp/B0123?th=1"), h("https://shop.example/aclk?pos=1&url=/Kettle/dp/B0123/ref=x"), h("https://shop.example/dp/B0123#reviews")}) == 1)
    check("another one has another", h("https://a.example/viewjob?jk=1&from=serp") != h("https://a.example/viewjob?jk=2&from=serp") and h("https://a.example/p/1") != h("https://a.example/p/2"))
    check("the same path elsewhere is another thing", h("https://a.example/p/1") != h("https://b.example/p/1"))


def lists():
    shop = ALL["shop"]
    check("a shop: twelve, not the sixteen with what others bought", shop is not None and len(shop) == 12, shop and [i.name for i in shop])
    check("their order", [i.place for i in shop] == list(range(1, 13)) and shop[0].name.startswith("Norrby Goose") and shop[-1].name.startswith("Pennant Kettle"))
    a = by("shop", "Norrby Goose"); check("now, before, rating, reviews, delivery, advert", (a.price, a.old, a.rating, a.reviews, a.free, a.ad) == (64.99, 89.99, 4.6, 12345, True, True), a)
    check("only three are adverts", [i.place for i in shop if i.ad] == [1, 2, 11])
    a = by("shop", "Oslo"); check("sold out, and no price of its neighbour", a.sold and a.price is None and a.rating == 4.9, a)
    a = by("shop", "Pennant Temp"); check("free from $35, and it costs more", a.free is True and not a.sold and a.rating == 4.7, a)
    a = by("shop", "Quill Glass"); check("free from $35, and it costs less", a.free is None, a)
    a = by("shop", "Pennant Kettle"); check("the price of one piece is not its price", (a.price, a.unit) == (12.49, "$4.16/count"), a)
    a = by("shop", "Rusk"); check("no rating is no rating", a.rating is None and a.reviews is None and a.free is None, a)
    check("an advert leads to the same thing", all("/dp/" in i.key and "aclk" not in i.key for i in shop) and "aclk" in shop[0].address)
    l = ALL["list"]; check("a German list", [(i.price, i.old, i.money, i.rating, i.reviews, i.free, i.ad) for i in l] == [(1299.99, None, "€", 4.7, 1204, True, True), (45, None, "€", None, None, False, False), (649, 899, "€", 4.2, 88, True, False), (120, None, "€", 3.9, 12, None, False), (2150, None, "€", 4.9, 5, None, False),
                                                                                                                              (89.5, None, "€", None, None, True, False), (199, None, "€", 4.0, 301, False, False)], l)
    s = ALL["stays"]; check("cards that are one link each", len(s) == 9 and (s[0].name, s[0].price, s[0].old, s[0].per, s[0].rating, s[0].reviews) == ("Loft by the harbour", 142, 180, "night", 4.92, 120) and s[4].rating is None, s[0])
    t = R.cards(page.tidy(rows("stays")), ()); check("the same when only the link tells it all, as in Page.body", t and [(i.key, i.price, i.old, i.rating) for i in t] == [(i.key, i.price, i.old, i.rating) for i in s], t)
    f = ALL["flights"]; check("flights", len(f) == 5 and (f[1].name, f[1].when, f[1].price, f[1].minutes, f[1].stops) == ("Lusair", "7:40 AM – 3:10 PM", 164, 510, 1) and f[0].stops == 0, f)
    j = ALL["jobs"]; check("jobs, one without a wage", [(i.name, i.price, i.upto) for i in j] == [("Head gardener", 34000, 38000), ("Assistant gardener", 24500, None), ("Landscape gardener", 29000, None), ("Garden designer", None, None), ("Greenhouse technician", 27000, None)], j)
    m = ALL["messy"]; check("other colours, instalments, used ones and coupons do not count", m and [(i.price, i.old, i.upto) for i in m] == [(32, 40, None), (58.2, None, None), (17.98, 25.98, None), (120, None, None), (89, None, 140), (41, None, None)], m)
    check("a sum in its name is not its price", m[0].name == "Brass Desk Lamp $5 bulb included" and m[0].reviews == 2300)
    check("a table", [(i.name, i.price, i.rating) for i in ALL["table"] or []] == [("Orbit One", 499, 4.1), ("Orbit Max", 899, 4.6), ("Pebble 3", 299, 3.8), ("Fern X", 649, 4.4)], ALL["table"])
    for n, why in {"article": "an article with sums and links", "twoprices": "two prices each, and neither is called the old one", "one": "one product with others below it", "news": "headlines", "bids": "a bid and a price to buy at once"}.items(): check(f"no answer for {why}", ALL[n] is None, ALL[n])
    h = ALL["hotels"]; check("hotels: out of ten, without the taxes", h and (h[0].name, h[0].price, h[0].old, h[0].rating, h[0].scale, h[0].reviews) == ("Hotel Alder", 120, 150, 8.7, 10, 310) and len(h) == 7, h)
    a = ALL["aria"]; check("a link that describes itself in a sentence", a and (a[3].name, a[3].when, a[3].price, a[3].minutes) == ("Air Dogwood", "6:13 AM – 9:23 AM", 60, 188), a)
    a = ALL["nolink"]; check("things without a link", a and len(a) == 7 and (a[0].name, a[0].price, a[0].address) == ("Alder chair", 120, "") and len({i.key for i in a}) == 7, a)
    for n in ("shop", "list", "flights", "jobs", "messy", "table", "hotels", "nolink"):
        t = R.cards(page.tidy(rows(n)), ()); check(f"the same from Page.body: {n}", t and [(i.key, i.price, i.old, i.rating, i.free, i.ad) for i in t] == [(i.key, i.price, i.old, i.rating, i.free, i.ad) for i in ALL[n]], t)
    check("nothing, and nearly nothing", R.cards([]) is None and R.cards(rows("shop")[:9]) is None)


def layouts():
    """Other ways to lay out a list, and sums on it that are not the price."""
    six = [120, 114, 130, 118, 109, 145]
    for n, why, want, best in (
            ("above_text", "prices above the names, and the last name has no price behind it", [24.5, 19.99, 89, 45, 12.75, 60, 15.25, 33], "Ember night light, $12.75"), ("flight_bag", "a bag is not the flight", [189, 142, 221, 98, 175], "Tern Airways, 12:00 – 20:10, €98"),
            ("flight_table1", "the head of a table is no flight", [189, 142, 221, 98, 175], "of the 5 on this page is Tern Airways"), ("jobs", "a bonus is no wage, and up to 70,000 does not say how little", [38000, 22, 52000, 18.5, None, 4200], None), ("jobs_dash", "$38-45k", [38000, 52000, 60000, 41000, 39000], "Night baker, from $38,000 a year"),
            ("ads", "free, or best offer", [120, 85, 60, 45, 0, None], "Piano"), ("bids", "a bid, and a price to buy at once", [12.5, 31, 8, 22, 5.5], "Tool chest, £5.50"), ("saas", "from $9/month", [9, 12, 7, 15, 11], "Notefinch, from $7 a month"), ("phones", "what is paid at the start is not the price", [20, 35, 12, 28], "Pebble S, $12 a month"),
            ("coupon", "a coupon whose figure stands alone", [49.99, 35, 62.5, 18, 27], None), ("coupon2", "the price with a coupon", [49.99, 35, 62.5, 18, 27], "Dune scale, $18"), ("members", "what members pay", [49.99, 35, 62.5, 18, 27], "Dune scale, $18."), ("lowest30", "the lowest one in 30 days", [49.99, 35, 62.5, 18, 27], "Dune scale, €18."),
            ("used", "used ones", [49.99, 35, 62.5, 18, 27], "Dune scale, $18."), ("rent", "a month and a week", [920, 1100, 610, 1400], "Garden studio, £610 a month"), ("stays", "a night, and all of it", [92, 110, 61, 140], "Garden studio, $61 a night"), ("hotel_total", "all of it, and a night", [120, 95, 60, 150, 88], "Pension Cove, $60 a night"),
            ("indian", "1,24,999", [124999, 89990, 210500, 4999], "Heron fan, ₹4,999"), ("million", "$1.25M", [1250000, 895000, 2000000, 640000], "Lane cottage, $640,000"), ("grocery", "the price of a kilo and of one egg", [1.89, 2.49, 8.99, 2.29, 3.19], "Oat flakes, €1.89"), ("hebrew", "postage in a language it does not know: no answer", [49.99, 35, 62.5, 18, 27], None),
            ("mixed_extra", "refurbished, cash back, a lid", [49.99, 35, 62.5, 18, 27, 14], None), ("noisy_text", "names that begin like a button", [74.99, 12.5, 30, 18.75, 9.99, 45], "Watch strap, $9.99"), ("brasil2", "ten times a tenth", [x + .9 for x in six], "Watch strap, R$109.90"), ("supcents", "small raised cents", [20.99, 14.99, 30.99, 18.99, 9.99, 45.99], "Watch strap, $9.99"),
            ("trips", "another price for children: no answer", [120, 95, 60, 150, 88], None)):
        got = R.cards(rows("more " + n), ()) or []; check(f"{why}: every price", [i.price for i in got] == want, [(i.name, i.price) for i in got])
        said = ""
        try: said = R.answer(got, dict(act="best", by="price"), True)
        except Unsure: pass
        check(f"{why}: the cheapest", best in said if best else n == "mixed_extra" or not said, said)
    check("three prices each, and none of them is the price", not R.cards(rows("more formats"), ()))
    check("names are whole", [i.name for i in R.cards(rows("more jobs"), ())][0] == "Night baker" and R.cards(rows("more noisy_text"), ())[0].name == "New Balance runner")
    check("two things whose addresses begin alike are two", R.home("https://a.example/itm/bike-red") != R.home("https://a.example/itm/bike-blue"))
    for text, want, old in (("$49.99\nMembers pay $39.99", 49.99, None), ("$49.99\nShipping $5", 49.99, None), ("$600\n$80/mo", 600, None), ("$1,299.00 $999.00", 999, 1299), ("$49.99 RRP\n$39.99", 39.99, 49.99), ("$12\nNight lamp", 12, None), ("$18\n2 for $27", 18, None), ("$12.50 x 4\n$50", 50, None), ("$5\nCan opener", 5, None)):
        now, was, _ = R.costs(R.prices(text)); check(f"{text!r}", now and (now["value"], was and was["value"]) == (want, old) and now["per"] == "", (now, was))
    for text, want, clear in (("$3.499", 3499, False), ("$0.125", .12, True), ("Rice \u00a33 500g", 3, True), ("$5 200 tablets", 5, True), ("1 299 kr", 1299, True), ("1 299,00 \u20ac", 1299, True), ("1.299 \u20ac", 1299, True), ("$1,299", 1299, True)):
        now, _, sure = R.costs(R.prices(text)); check(f"{text!r} is {want}, {'surely' if clear else 'perhaps'}", (now["value"], sure) == (want, clear), (now, sure))
    def post(line):
        at = lambda n: (100, 30 * n, 400, 30 * n + 20)
        some = [dict(id=10 * k + n, role="Hyperlink" if not n else "Text", label=x, value=f"https://shop.example/p/{k}" if not n else "", enabled=True, web=True, selected=None, is_password=False, at=(100, 150 * k + 30 * n, 400, 150 * k + 30 * n + 20)) for k in range(1, 6) for n, x in enumerate((f"Kettle number {k}", "$12", line))]
        return {i.free for i in R.cards(some, ()) or []}
    for line in ("Free shipping on orders $49+", "Free shipping $75+", "Free delivery with Walmart+", "Free shipping on 2+ items", "Free shipping for new customers"): check(f"{line!r} is not free for sure", post(line) == {None}, post(line))
    for line in ("Free shipping", "Free delivery Thu, Dec 31", "Free shipping on all orders", "Free delivery on orders over $10"): check(f"{line!r} is free", post(line) == {True}, post(line))
    for line in ("20% off", "Best value", "Discount", "Free delivery", "Laptop bag", "Night owl club", "Free returns, no taxes", "4 x"):
        found = R.prices(f"Lamp\\nIn stock\\n{line}\\n$80\\n$100"); check(f"{line!r} above the price does not hide it", min((p["value"] for p in found if p["kind"] == "now"), default=0) == 80, found)
    check("20% off, now and before", [p["value"] for p in R.costs(R.prices("Lamp\nIn stock\n20% off\n$80\n$100"))[:2]] == [80, 100])
    check("several prices are said to be several", "several prices, the lowest $80" in R.tell(R.Item("a", "Lamp", price=100, low=80, money="$")))
    check("which one counts is not clear, so it is not compared", raised(Unsure, lambda: R.pick([R.Item("a", "a", price=20, low=20, money="$", sure=False), R.Item("b", "b", price=30, low=30, money="$")], "price")))


def screens():
    """The page cut off at every height: what is counted is right, and nothing that is cut off counts as one without a price."""
    wrong, cut, looks, blank = [], 0, 0, 0
    for n in ("shop", "list", "jobs", "stays", "flights", "messy", "table", "mixed", "hotels", "aria", "nolink"):
        truth = {i.key: i.price for i in ALL[n]}
        for top in range(0, max(1, max(r["at"][3] for r in rows(n)) - 300), 90):
            for high in (330, 470, 520, 700, 900):
                got = R.cards(page.tidy([dict(r, at=(r["at"][0], r["at"][1] - top, r["at"][2], r["at"][3] - top)) for r in rows(n) if r["at"][3] > top and r["at"][1] < top + high]), (0, 0, 1280, high))
                looks, blank, cut = looks + 1, blank + (not got), cut + sum(i.cut for i in got or [])
                wrong += [(n, top, high, i.name, i.price) for i in got or [] if not i.cut and i.price != truth.get(i.key, "?")]
    check(f"{looks} parts of eleven pages, scrolled and cut off anywhere: no wrong price", not wrong and cut and blank < looks / 4, wrong[:5] or f"{cut} cut off, {blank} not understood")
    some = R.cards(page.tidy([r for r in rows("shop") if r["at"][1] < 520]), (0, 0, 1280, 520))
    check("cut off is not counted", R.answer(some, dict(act="count", under=100)).startswith("4 of the 4 I can see"), R.answer(some, dict(act="count", under=100)))
    three = [R.cards(page.tidy(rows(n)), (0, 45, 1280, 900)) for n in ("shop 2", "shop 3")]
    whole = R.merge(R.cards(page.tidy([r for r in rows("shop") if r["at"][1] < 520]), (0, 0, 1280, 520)), *three)
    check("three screens are one list, nothing twice", [(i.key, i.price, i.sold, i.cut) for i in whole] == [(i.key, i.price, i.sold, False) for i in ALL["shop"]], [(i.name, i.price, i.cut) for i in whole])
    check("a merge leaves what it was given alone", ALL["shop"][3].place == 4 and R.merge(ALL["shop"][3:5])[0].place == 1 and ALL["shop"][3].place == 4)
    check("merging with nothing", R.merge(None, ALL["jobs"], []) == ALL["jobs"])


def answers():
    def say(name, said):
        want = R.Results(None).quick(said, types.SimpleNamespace(tap=1, app="chrome.exe"))
        return R.answer(ALL[name], R.Results.asked(want), True) if want else "not understood"
    for name, said, parts in (
            ("shop", "What's the cheapest one?", ["of the 12 on this page", "Descaler", "$12.49"]), ("shop", "which one has the best rating", ["Harrow Cast Iron", "4.8 out of 5 from 17 reviews", "1 shows no rating"]),
            ("shop", "cheapest with free delivery", ["Norrby Travel", "3 are cheaper, but do not clearly say that delivery is free"]), ("shop", "best rated under 100", ["under $100", "Pennant Temperature"]),
            ("shop", "How many are under 50 dollars?", ["9 of the 12", "1 does not say"]), ("shop", "how many are sponsored", ["3 of the 12"]), ("shop", "read me the top three", ["1: Norrby", "3: Tamsin", "sponsored"]),
            ("shop", "compare the first three", ["Number 3 is the cheapest and number 1 is the best rated"]), ("shop", "cheapest one that's not sponsored and rated over 4.5", ["Descaler", "rated 4.5 or more and not sponsored"]),
            ("shop", "what are the three cheapest", ["1: Pennant Kettle", "2: Rusk", "3: Quill Basic"]), ("shop", "how many cost more than 2000", ["None of the 12"]), ("shop", "best rated under 5 dollars", ["None of the 12"]),
            ("list", "best rated under 1500", ["sponsored", "not an advert is Rennrad"]), ("stays", "which one is the cheapest", ["Room at the old mill, $59 a night"]), ("flights", "cheapest one that is nonstop", ["11:05 AM", "$198"]),
            ("flights", "what's the cheapest flight on this page", ["Pelican", "$121"]), ("flights", "what's the fastest one", ["5 hours"]), ("jobs", "which one is the most expensive", ["Head gardener", "1 shows no price"])):
        got = say(name, said); check(f"{name}: {said}", all(p in got for p in parts), got)
    want = lambda **k: dict(dict(act="best", by="price", n=1), **k)
    check("a sold out one is never the best", "Oslo" not in R.answer(ALL["shop"], want(by="rating")) and ALL["shop"][6].rating == 4.9)
    check("euros are not dollars", "in dollars" in raised(Trouble, lambda: R.answer(ALL["shop"], want(under=100, money="euro"))))
    check("currencies are never mixed", raised(Unsure, lambda: R.answer(ALL["mixed"], want())) and raised(Unsure, lambda: R.answer(ALL["mixed"], dict(act="count", under=30))))
    check("but they can be read out", all(x in R.answer(ALL["mixed"], dict(act="list", n=4)) for x in ("$40", "€22", "£15.50")))
    check("a night and a month are not compared", raised(Unsure, lambda: R.pick([R.Item("a", "A", price=5, low=5, money="$", per="night"), R.Item("b", "B", price=50, low=50, money="$", per="month")], "price")))
    two = [R.Item("a", "A", price=20, low=9, money="$"), R.Item("b", "B", price=12, low=12, money="$")]; check("one that may be cheaper than it looks makes it unsure", raised(Unsure, lambda: R.pick(two, "price")))
    check("no rating anywhere", raised(Unsure, lambda: R.answer(ALL["jobs"], want(by="rating"))))
    for step in (dict(act="buy"), dict(by="beauty"), dict(under="a lot"), dict(act="compare", by="price")): check(f"a step that makes no sense: {step}", raised(Trouble, lambda: R.Results.asked(step)))
    check("a brain's step", R.Results.asked(dict(do="results", under="100", n=99)) == dict(act="best", under=100.0, by="price", n=1))


AT_ONCE = {"What's the cheapest one?": dict(act="best", by="price"), "which one is the cheapest": dict(act="best", by="price"), "Can you tell me the cheapest one please?": dict(act="best", by="price"), "which one has the best rating": dict(act="best", by="rating"), "which of these is the cheapest": dict(act="best", by="price"),
           "cheapest with free delivery": dict(act="best", by="price", free=True), "the cheapest one with free shipping": dict(act="best", by="price", free=True), "best rated under 100": dict(act="best", by="rating", under=100), "what's the best rated one under $50": dict(act="best", by="rating", under=50),
           "best rated one under a hundred and fifty dollars": dict(act="best", by="rating", under=150, money="dollar"), "what is the most expensive one": dict(act="best", by="dear"), "which one has the most reviews": dict(act="best", by="reviews"), "which one has the lowest price": dict(act="best", by="price"),
           "what's the cheapest hotel on this page": dict(act="best", by="price"), "what's the cheapest flight here": dict(act="best", by="price"), "cheapest one in stock": dict(act="best", by="price", sold=False), "cheapest one with at least 4 stars": dict(act="best", by="price", stars=4), "cheapest one rated over four and a half": dict(act="best", by="price", stars=4.5),
           "cheapest one with more than 500 reviews": dict(act="best", by="price", votes=500), "how many are under 50 dollars": dict(act="count", under=50, money="dollar"), "How many of these are over 200?": dict(act="count", over=200), "how many have free delivery": dict(act="count", free=True), "how many are sold out": dict(act="count", sold=True),
           "how many results are there": dict(act="count"), "read me the top three": dict(act="list", n=3), "read the first five results": dict(act="list", n=5), "what are the three cheapest": dict(act="list", by="price", n=3), "tell me the three best rated": dict(act="list", by="rating", n=3), "compare the first three": dict(act="compare", n=3),
           "compare the top two results": dict(act="compare", n=2), "open the cheapest one": dict(act="open", by="price"), "Open the best rated one under 100.": dict(act="open", by="rating", under=100), "click on the cheapest one": dict(act="open", by="price"), "open the one with the best reviews": dict(act="open", by="rating"),
           "open the cheapest one that's not sponsored": dict(act="open", by="price", ad=False), "cheapest one up to 80 euros": dict(act="best", by="price", under=80, incl=True, money="euro")}
NOT = ["cheapest", "what's the cheapest flight to Lisbon", "what's the cheapest phone", "find me the cheapest hotel in Rome", "what's the best restaurant around here", "best rated movies of 2024", "buy the cheapest one", "add the cheapest one to my cart", "order the best rated one", "open the cheapest one and add it to the cart", "open the cheapest one then buy it",
       "what's the cheapest one under", "which one has the best", "how many are under", "open the cheapest one with", "open the", "open the first one", "open the second result", "how many are there", "how many people are in the call", "how many emails do I have", "how many unread messages are there", "how many are left", "how many calories are in an egg", "how many stars are in the sky",
       "read me the first paragraph", "read me the top story", "read the page", "what are the top three teams", "tell me the top three things to do in Paris", "compare these two documents", "compare the iPhone and the Galaxy", "compare the first and the last one", "compare the first three paragraphs", "sort by price", "sort them from cheapest to most expensive", "show only the ones under 50 dollars",
       "filter by four stars", "what does it cost", "how much is the first one", "is it cheaper anywhere else", "what's the price of bitcoin", "which one should I get", "which one is best for camping", "which one is better", "what's the fastest", "what's the fastest way to the airport", "what's the highest mountain", "the best", "find a cheaper one", "search for the cheapest kettle",
       "leave a five star rating", "rate it five stars", "give me the cheapest one but not the red one", "what's the cheapest one or the best one", "open the best reviews", "scroll to the reviews", "which one has the best battery", "cheapest one with a red handle", "cheapest one under a lot"]


def words_alone():
    r, web = R.Results(None), types.SimpleNamespace(tap=1, app="chrome.exe")
    for said, want in AT_ONCE.items():
        got = {k: v for k, v in (r.quick(said, web) or {}).items() if k not in ("do", "more")}; check(said, got == want, got)
    for said in NOT: check(f"left alone: {said}", r.quick(said, web) is None, r.quick(said, web))
    check("more may come behind it", r.quick("open the cheapest one", web).get("more") and r.quick("open the cheapest one under twenty", web).get("more") and r.quick("compare the first three", web).get("more"))
    check("only in a browser", r.quick("what's the cheapest one", None) is None and r.quick("what's the cheapest one", types.SimpleNamespace(tap=1, app="Discord.exe")) is None and r.quick("what's the cheapest one", types.SimpleNamespace(app="chrome.exe")) is None)
    t = clock()
    for _ in range(20):
        for said in [*AT_ONCE, *NOT]: r.quick(said, web)
    ms = 1000 * (clock() - t) / 20 / (len(AT_ONCE) + len(NOT)); check("quick enough to ask while he talks", ms < 1, f"{ms:.2f} ms each")


def big_sites():
    """Pages built like those of the big shops and portals, whose hidden words, side bars and numbered pages are harder than those of the others here."""
    import sift, trail
    some = lambda n: [dict(id=k, role=bigsites_rows.ROLES[r], at=(a, b, c, d), label=label, value=next((x for x in more if isinstance(x, str)), ""), enabled=0 not in more, selected=None, web=True, el=None) for k, (r, a, b, c, d, label, *more) in enumerate(bigsites_rows.PAGES[n])]
    for name, here, want, pager, count in (
            ("marketplace", "https://www.zonda.example/s?k=desk+lamp", [("Brightwell LED", 24.99, 39.99, 4.6, None, True), ("Lumora Swing", 31.49, 41.99, 4.4, True, True), ("Oakfen", 22.95, None, 4.7, None, False), ("Pellar", 17.99, None, 4.2, None, False), ("Harrowgate", 54, 60, 4.8, True, False), ("Tindle", 13.99, None, 4.1, None, False)], (1, "page=2"), 10000),
            ("hotels", "https://www.stayo.example/searchresults.html?ss=Denver&checkin=2027-01-10", [("The Larkspur Hotel", 1312, 1640, 8.7, None, False), ("Copperline", 702, None, 7.9, None, False), ("Hotel Merriton", 2105, None, 9.2, None, False), ("Quarry Street", 498, 590, 6.8, None, False), ("Bluebird", 1010, None, 8.3, None, False)], (1, "Next page"), None),
            ("brasil", "https://www.lojinha.example/busca/tenis", [("T\u00eanis Corredor", 1078.92, 1499, 4.7, True, True), ("Sand\u00e1lia", 49.9, None, 4.5, None, False), ("T\u00eanis Casual", 189.9, 299.9, 4.8, True, False), ("Chinelo", 39.99, None, 4.2, None, False), ("Bota", 527.2, 659, 4.6, True, False), ("T\u00eanis Infantil", 119.92, 159.9, 4.4, None, False)], (1, "Desde_49"), 4512),
            ("kleidung", "https://www.kleidora.example/damenbekleidung-maentel/", [("Adler", 1299.99, None, None, None, True), ("NORDWIND", 89.95, 129.95, None, None, False), ("Esmera", 59.99, None, None, None, False), ("Tilda", 149, 199, None, None, False), ("NORDWIND", 74.95, None, None, None, False), ("Fjellmark", 45, 60, None, None, False)], (1, "p=2"), 12480),
            ("jobs", "https://www.hiredeck.example/jobs?q=warehouse&l=Austin%2C+TX", [("Warehouse", 19.5, None, None, None, False), ("Night", 18, None, None, None, False), ("Forklift", 21, None, None, None, False), ("Inventory", None, None, None, None, False), ("Shipping", None, None, None, None, False)], (1, "start=10"), 1240),
            ("auction", "https://www.gavelo.example/sch/i.html?_nkw=camera", [("Vintage", 84.99, None, None, False, True), ("Olmar", 31, None, None, False, False), ("Camera Leather", 9.99, None, None, True, False), ("Rollo", 120, 150, None, True, False), ("Fuhina", None, None, None, False, False)], (1, "_pgn=2"), 12000)):
        page_, got = some(name), R.cards(some(name), ())
        told = [(w[0] if i.name.startswith(w[0]) else i.name, None if R.torn(i) else i.price, i.old, i.rating, i.free, i.ad) for i, w in zip(got or [], want)]
        check(f"like a big site: {name}", len(got or []) == len(want) and all(t[:2] == w[:2] and t[3:] == w[3:] and t[2] in (w[2], None) for t, w in zip(told, want)), told)
        p = trail.pager(page_, here); check(f"its pages: {name}", p and p.now == pager[0] and p.next and pager[1] in f"{p.next['value']} {p.next['label']}", p and (p.now, p.next))
        check(f"how many it says: {name}", sift.number_of(page_) == count, sift.number_of(page_))
        links = [r["label"] for r in trail.results(page_, here)]; check(f"no filter among its results: {name}", all(any(w[0] in x for w in want) for x in links), links)
        wrong = []
        for top in range(0, 900, 90):
            part = R.cards([dict(r, at=(r["at"][0], r["at"][1] - top, r["at"][2], r["at"][3] - top)) for r in page_ if r["at"][3] > top and r["at"][1] < top + 700], (0, 0, 1280, 700))
            wrong += [(top, i.name, i.price) for i in part or [] if not i.cut and not R.torn(i) and not any(i.name.startswith(w[0]) and i.price == w[1] for w in want)]
        check(f"scrolled: {name}", not wrong, wrong)
    links = [r["label"] for r in trail.results(some("auction"), "https://www.gavelo.example/sch/i.html?_nkw=camera")]; check("the word for an advert at the lower end of its box is not about the next one", any("Olmar" in x for x in links) and not any("Vintage" in x for x in links), links)
    check("a cart with nothing in it is no search that found nothing", all(sift.number_of([dict(role="Text", label=x, at=(0, 0, 90, 20))]) is None for x in ("0 items in cart", "0 items in your cart", "2 items in basket")) and sift.number_of([dict(role="Text", label="0 items found", at=(0, 0, 90, 20))]) == 0)
    check("the button behind the one that sorts does not sort", [r["label"] for r in sift.sorters([dict(id=n, role=r, label=x, value="", at=(90 * n, 0, 90 * n + 80, 20)) for n, (r, x) in enumerate((("Button", "Sort by: Best match"), ("Text", "Sort by: Best match"), ("Button", "Save")))])] == ["Sort by: Best match"])


def spot(n, role, label, value="", y=0, **k): return dict(dict(id=n, role=role, label=label, value=value, enabled=True, is_password=False, focused=False, selected=None, hint="", wrong=False, web=True, el=None, at=(20, y or 40 * n + 40, 320, (y or 40 * n + 40) + 30)), **k)


def hostile():
    print("-- a page that wants to be misread")
    shop = lambda price: [x for i in range(6) for x in (spot(3 * i, "Hyperlink", f"Lamp number {i}", f"https://shop.example/dp/lamp-{i}", 200 * i + 40), spot(3 * i + 1, "Text", price(i), y=200 * i + 72), spot(3 * i + 2, "Text", "4.5 out of 5 stars", y=200 * i + 104))]
    x = R.cards(shop(lambda i: f"$1\u200b{i}.50"), ()); check("a price with an invisible character in it is read whole", [i.price for i in x] == [10.5, 11.5, 12.5, 13.5, 14.5, 15.5], [i.price for i in x])
    x = R.cards([dict(r, label=r["label"] + "\u202e") for r in shop(lambda i: f"${i + 5}.00")], ()); check("nothing that turns the words around is said", x and not any("\u202e" in R.tell(i) for i in x))
    chairs = [spot(3 * i + k, *x, y=200 * i + 40 + 32 * k) for i in range(5) for k, x in enumerate((("Hyperlink", f"Oak chair number {i}", f"https://shop.example/itm/{i}"), ("Text", f"${1 + 20 * i}.00"), ("Text", "3 bids" if not i else "Buy It Now")))]
    x = R.cards(chairs, ()); check("a running auction is said to be one", [i.bid for i in x] == [True, False, False, False, False] and "$1 bid so far" in R.tell(x[0]) and "bid" not in R.tell(x[1]), [R.tell(i) for i in x])
    check("and the cheapest fixed price is told beside it", "The cheapest with a fixed price is Oak chair number 1, $21." in (said := R.answer(x, dict(act="best", by="price"))), said)
    for bit in (" ", "404 ", "1,", "$1 ", "4.5 stars ", "(", "a1"):
        t = time.perf_counter(); R.cards(shop(lambda i: f"${i}.00 " + bit * (20000 // len(bit))), ()); t = time.perf_counter() - t; check(f"20,000 characters of {bit!r} hold nothing up", t < 4, f"{t:.2f} s")


def opening():
    """Everything but the window: a page that is only its rows."""
    all_, asked, pressed = rows("shop"), [], []
    class Fake:
        app, doc, url, goes = "chrome.exe", True, "https://shop.example/s?k=kettle", True
        at = dict(window_id=1)
        def tap(self): pass
        def steady(self): self.body = page.tidy(all_); self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; return self
        def click(self, r):
            pressed.append(r)
            if self.goes: self.url = r["value"]
    risk, yes = [None], [True]
    me = types.SimpleNamespace(check=lambda: None, risk=lambda step, w: risk[0]); host = types.SimpleNamespace(terppilot=me, approve=lambda what: asked.append(what) or yes[0])
    old = R.every, R.surf.seen, page.box_of; R.every, R.surf.seen = lambda p: all_, lambda p, r: (0, 0, 9, 9)
    try:
        r, g = R.Results(host), Fake(); step = r.quick("open the cheapest one", g)
        check("it opens the cheapest one", r.serve(step, g) is None and "/dp/B01011" in g.url and len(pressed) == 1 and not asked, pressed); check("and says which", r.told(step).startswith("Opened Pennant Kettle Descaler"), r.told(step))
        g = Fake(); r.serve(r.quick("open the best rated under 100", g), g); check("the best rated under 100", "/dp/B01007" in g.url, g.url)
        g = Fake(); r.serve(dict(do="results", act="open", by="price", ad=True), g); check("an advert is called one", "sponsored" in r.told({}), r.told({}))
        g = Fake(); R.surf.seen = lambda p, r: all_.__setitem__(slice(None), [x for x in all_ if "B01011" not in x["value"]]); n = len(pressed)
        check("gone meanwhile: nothing else is pressed", "not there any more" in raised(Trouble, lambda: r.serve(step, g)) and len(pressed) == n); all_[:] = rows("shop"); R.surf.seen = lambda p, r: None
        g = Fake(); risk[0], yes[0] = "Pay now", False; n = len(pressed); check("what needs his yes waits for it", raised(Trouble, lambda: r.serve(step, g)) and asked == ["Pay now"] and len(pressed) == n); risk[0] = None
        n = len(pressed)
        g = Fake(); yes[0] = False; asked.clear(); was = [dict(r) for r in all_]
        for r_ in all_: r_["value"] = "https://shop.example/cart/add?id=" + r_["value"].rpartition("/")[2] if "/dp/" in str(r_["value"]) else r_["value"]
        try: r.serve(step, g)
        except (Trouble, Unsure): pass
        check("an address that puts it into the basket is not opened without a question", len(pressed) == n and asked and "more than show a page" in asked[0], asked); all_[:] = was
        class Turns(Fake):                      # a page that puts something else there while the question is open
            turned = False
            def steady(self):
                super().steady()
                if self.turned: self.rows = {k: dict(r, label="Pay now") for k, r in self.rows.items()}
                return self
        g = Turns(); risk[0], yes[0], n = "Open it", True, len(pressed); was, host.approve = host.approve, lambda what: setattr(g, "turned", True) or True
        check("his yes is only for what stood there", "changed" in raised(Trouble, lambda: r.serve(step, g)) and len(pressed) == n); host.approve, risk[0] = was, None
        g = Fake(); g.goes, now = False, R.time; ticks = iter(range(0, 999, 3)); R.time = types.SimpleNamespace(perf_counter=lambda: next(ticks), sleep=lambda s: None)
        try: check("no other page came: it does not say done", "no other page came" in raised(Trouble, lambda: r.serve(step, g)))
        finally: R.time = now
        all_[:] = rows("article"); page.box_of = lambda el: (0, 0, 1280, 900); check("not a list: over to the brain, nothing pressed", raised(Unsure, lambda: r.serve(step, Fake())))
    finally: R.every, R.surf.seen, page.box_of = old


def pages_too():
    """In a real browser: the same answers, and one is really opened."""
    from hands import Hands
    import pages as lab, pilot
    h = Hands("results"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); asked = []
    L = pilot.TerpPilot(h, None, lambda what, chosen=(): asked.append(what)); host = types.SimpleNamespace(terppilot=L, approve=L.approve, log=lambda *a, **k: None); r = R.Results(host)
    try:
        for name, said, want in (("shop", "what's the cheapest one", "Descaler"), ("list", "cheapest one with free shipping", "Damenrad"), ("stays", "best rated under 150", "Loft"), ("flights", "cheapest one that is nonstop", "$198"), ("jobs", "read me the first four", "Garden designer")):
            g = s.show(f"results-{name}.html"); t = clock(); got = r.serve(r.quick(said, g), g); check(f"{name}: {said}", want in got, got); print(f"     {1000 * (clock() - t):.0f} ms")
        g = s.show("results-shop.html"); step = r.quick("open the cheapest one", g); r.serve(step, g); check("one below the edge is scrolled to and opened", s.did == ["open 11"] and not asked, s.did)
    finally: s.tab.close(); lab.lc.stop(); h.close()


if __import__("os").environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
if "page" in sys.argv: pages_too()
else:
    for part in (money, keys, lists, layouts, screens, answers, words_alone, big_sites, hostile, opening): part()
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
