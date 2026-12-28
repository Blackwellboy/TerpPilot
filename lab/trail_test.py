"""The next page of results, the next result and back to the list: his words, the page's own pager, the list, and what is really done with them.

    python lab/trail_test.py                                     the plain part: no window, no browser. The rows are those of lab/pages/trail-*.html
    python lab/aside.py lab/trail_test.py page                   the same pages in the separate test browser, on an invisible desktop
"""
from here import LAB, ROOT
import sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, reflex, sent, surf, trail
from pc import Trouble
bad, clock = [], time.perf_counter


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


# What these practice pages gave as rows: role (L link, B button, T text), label, box, address, and 0 at the end for what is greyed out. "~" is the search page itself.
SNAP = {}
SNAP["search"] = [
    ("L","Findly",24,13,64,30,"https://findly.example/"), ("Edit","Search",80,12,265,33,"kettle"), ("B","Search",265,12,297,33), ("T","🔍",273,15,289,30), ("L","All",24,33,40,50,"~?q=kettle"),
    ("L","Images",56,33,104,50,"~?q=kettle&tbm=isch"), ("L","News",120,33,158,50,"~?q=kettle&tbm=nws"), ("L","Shopping",174,33,237,50,"~?q=kettle&tbm=shop"), ("T","About 1,240,000 results",253,33,410,50),
    ("L","copperpot.example Copperpot: The best kettles of the year (21)",150,89,770,134,"https://copperpot.example/kettles/30"), ("B","About this result",150,138,179,159), ("T","⋮",158,141,171,156),
    ("T","Boils a litre in three minutes. Read what people say about i",150,173,738,207), ("L","Caring for your kettle",170,221,310,238,"https://copperpot.example/kettles/30/care"),
    ("L","Shops near you",328,221,431,238,"https://copperpot.example/kettles/30/shops"), ("L","Spare parts",449,221,526,238,"https://copperpot.example/kettles/30/spare"),
    ("L","teahouse.example Teahouse: Stovetop kettles that whistle (22)",150,264,770,309,"https://teahouse.example/kettles/31"), ("B","About this result",150,313,179,334), ("T","⋮",158,316,171,331),
    ("T","Boils a litre in three minutes. Read what people say about i",150,348,738,382), ("L","boilfast.example Boilfast: How to descale a kettle (23)",150,408,770,453,"https://boilfast.example/kettles/32"),
    ("B","About this result",150,457,179,478), ("T","⋮",158,460,171,475), ("T","Boils a litre in three minutes. Read what people say about i",150,492,738,526),
    ("L","kitchenry.example Kitchenry: Glass kettles compared (24)",150,552,770,597,"https://kitchenry.example/kettles/33"), ("B","About this result",150,601,179,622), ("T","⋮",158,604,171,619),
    ("T","Boils a litre in three minutes. Read what people say about i",150,636,738,670), ("L","steamandco.example Steamandco: A kettle for one (25)",150,696,770,741,"https://steamandco.example/kettles/34"),
    ("B","About this result",150,745,179,766), ("T","⋮",158,748,171,763), ("T","Boils a litre in three minutes. Read what people say about i",150,780,738,814),
    ("L","homewares.example Homewares: The best kettles of the year (26)",150,840,770,885,"https://homewares.example/kettles/35"), ("B","About this result",150,889,179,910), ("T","⋮",158,892,171,907),
    ("T","Boils a litre in three minutes. Read what people say about i",150,924,738,958), ("L","greyheron.example Greyheron: Stovetop kettles that whistle (27)",150,984,770,1029,"https://greyheron.example/kettles/36"),
    ("B","About this result",150,1033,179,1054), ("T","⋮",158,1036,171,1051), ("T","Boils a litre in three minutes. Read what people say about i",150,1068,738,1102),
    ("L","quietwater.example Quietwater: How to descale a kettle (28)",150,1128,770,1173,"https://quietwater.example/kettles/37"), ("B","About this result",150,1177,179,1198), ("T","⋮",158,1180,171,1195),
    ("T","Boils a litre in three minutes. Read what people say about i",150,1212,738,1246), ("L","potluck.example Potluck: Glass kettles compared (29)",150,1272,770,1317,"https://potluck.example/kettles/38"),
    ("B","About this result",150,1321,179,1342), ("T","⋮",158,1324,171,1339), ("T","Boils a litre in three minutes. Read what people say about i",150,1356,738,1390),
    ("L","oldmill.example Oldmill: A kettle for one (30)",150,1416,770,1461,"https://oldmill.example/kettles/39"), ("B","About this result",150,1465,179,1486), ("T","⋮",158,1468,171,1483),
    ("T","Boils a litre in three minutes. Read what people say about i",150,1500,738,1534), ("T","Kettle",853,120,1153,145), ("T","Kettle",853,120,913,145), ("T","A kettle is a vessel for boiling water, known since",853,163,1137,197),
    ("L","the bronze age",892,180,992,197,"https://history.example/bronze"), ("T","and used in",992,180,1076,197), ("L","tea making",1076,180,1149,197,"https://tea.example/"), ("T",".",1149,180,1153,197), ("B","Next",853,211,873,232),
    ("T","›",861,214,865,229), ("B","Previous",873,211,894,232), ("T","‹",881,214,886,229), ("L","Previous",150,1564,231,1597,"~?q=kettle&start=10"), ("L","Page 1",231,1564,261,1597,"~?q=kettle&start=0"),
    ("L","Page 2",261,1564,293,1597,"~?q=kettle&start=10"), ("T","3",305,1572,314,1589), ("L","Page 4",326,1564,359,1597,"~?q=kettle&start=30"), ("L","Next",359,1564,414,1597,"~?q=kettle&start=30"),
    ("L","About",12,1659,46,1674,"https://findly.example/about"), ("L","Privacy",70,1659,112,1674,"https://findly.example/privacy"), ("L","Terms",136,1659,171,1674,"https://findly.example/terms"),
    ("L","Help with searching",195,1659,308,1674,"https://findly.example/help/search"), ("L","Help with accounts",332,1659,440,1674,"https://findly.example/help/account"),
    ("L","Help with adverts",464,1659,564,1674,"https://findly.example/help/ads"),
]
SNAP["shop"] = [
    ("L","Lichterei",10,10,71,29,"https://lichterei.example/"), ("L","Angebote",85,10,154,29,"https://lichterei.example/sale"), ("L","Lampen",168,10,225,29,"https://lichterei.example/lampen"),
    ("L","Mein Konto",239,10,319,29,"https://lichterei.example/konto"), ("L","Warenkorb (2)",333,10,434,29,"https://lichterei.example/warenkorb"), ("T","Das könnte Ihnen gefallen",21,70,1259,97),
    ("T","Das könnte Ihnen gefallen",21,70,305,97), ("B","Zurück",25,151,45,172), ("T","‹",33,154,37,169), ("L","Kerzen und mehr für drinnen",81,81,281,119,"https://lichterei.example/tipp/kerzen-und-mehr"),
    ("L","Lichterketten für den Garten",341,81,541,100,"https://lichterei.example/tipp/lichterketten"), ("L","Leuchtmittel in warmem Licht",601,81,801,119,"https://lichterei.example/tipp/leuchtmittel"), ("B","Weiter",1235,151,1255,172),
    ("T","›",1243,154,1247,169), ("B","Slide 1",581,385,597,391), ("B","Slide 2",581,385,597,391), ("B","Slide 3",581,385,597,391), ("T","Marke",10,420,56,439), ("CheckBox","Glimm",14,442,27,455), ("CheckBox","Nordlicht",14,462,27,475),
    ("B","Mehr anzeigen",10,479,114,500), ("L","",220,302,440,422,"https://lichterei.example/produkt/stehlampe-birke-100"), ("L","Stehlampe Birke Modell 10",220,422,407,441,"https://lichterei.example/produkt/stehlampe-birke-100"),
    ("T","1.109,00 €",220,441,291,460), ("T","1.499,00 €",295,441,370,460), ("B","In den Warenkorb",220,460,341,481), ("L","",460,302,680,422,"https://lichterei.example/produkt/tischlampe-fjord-101"),
    ("L","Tischlampe Fjord Modell 11",460,422,650,441,"https://lichterei.example/produkt/tischlampe-fjord-101"), ("T","1.119,00 €",460,441,527,460), ("T","1.499,00 €",532,441,607,460), ("B","In den Warenkorb",460,460,581,481),
    ("L","",700,302,920,422,"https://lichterei.example/produkt/wandleuchte-halbmond-102"), ("T","Anzeige",700,425,748,440),
    ("L","Wandleuchte Halbmond Modell 12",700,441,869,479,"https://lichterei.example/produkt/wandleuchte-halbmond-102"), ("T","1.129,00 €",700,479,770,498), ("T","1.499,00 €",775,479,850,498), ("B","In den Warenkorb",700,498,821,519),
    ("L","",940,302,1160,422,"https://lichterei.example/produkt/pendelleuchte-glocke-103"), ("L","Pendelleuchte Glocke Modell 13",940,422,1146,460,"https://lichterei.example/produkt/pendelleuchte-glocke-103"),
    ("T","1.139,00 €",940,460,1010,479), ("T","1.499,00 €",1015,460,1090,479), ("B","In den Warenkorb",940,479,1061,500), ("L","",220,539,440,659,"https://lichterei.example/produkt/leselampe-kranich-104"),
    ("L","Leselampe Kranich Modell 14",220,659,427,678,"https://lichterei.example/produkt/leselampe-kranich-104"), ("T","1.149,00 €",220,678,291,697), ("T","1.499,00 €",295,678,371,697), ("B","In den Warenkorb",220,697,341,718),
    ("L","",460,539,680,659,"https://lichterei.example/produkt/deckenlampe-wolke-105"), ("L","Deckenlampe Wolke Modell 15",460,659,676,678,"https://lichterei.example/produkt/deckenlampe-wolke-105"), ("T","1.159,00 €",460,678,530,697),
    ("T","1.499,00 €",535,678,610,697), ("B","In den Warenkorb",460,697,581,718), ("L","",700,539,920,659,"https://lichterei.example/produkt/nachtlicht-igel-106"),
    ("L","Nachtlicht Igel Modell 16",700,659,873,678,"https://lichterei.example/produkt/nachtlicht-igel-106"), ("T","1.169,00 €",700,678,771,697), ("T","1.499,00 €",775,678,850,697), ("B","In den Warenkorb",700,697,821,718),
    ("L","",940,539,1160,659,"https://lichterei.example/produkt/klemmleuchte-specht-107"), ("L","Klemmleuchte Specht Modell 17",940,659,1147,697,"https://lichterei.example/produkt/klemmleuchte-specht-107"),
    ("T","1.179,00 €",940,697,1010,716), ("T","1.499,00 €",1014,697,1089,716), ("B","In den Warenkorb",940,716,1061,737), ("B","",460,767,498,805,"",0), ("B","1",502,767,540,805,"",0), ("B","2",544,767,582,805),
    ("B","3",586,767,624,805), ("T","…",628,767,641,786), ("B","9",670,767,708,805), ("B","",712,767,750,805),
]
SNAP["recipes"] = [
    ("T","Recettes du marché",240,21,1040,60), ("T","Recettes du marché",240,21,550,60), ("T","Un carnet de cuisine.",240,82,405,102), ("T","Il fait bon au marché, et les courges sont là...",405,82,743,102),
    ("B","Voir plus",748,83,815,104), ("T","Saison",240,123,293,143), ("B","Automne",301,124,371,145), ("B","Hiver",379,124,426,145), ("B","Plus de filtres",434,124,530,145),
    ("L","Soupe de courge au gingembre, version 1",240,173,721,202,"https://recettes.example/recettes/1-soupe-de-courge-au-gingembre"), ("T","Pour quatre personnes, en 21 minutes.",240,218,530,238),
    ("L","Tarte aux poireaux et au lard, version 2",240,262,693,291,"https://recettes.example/recettes/2-tarte-aux-poireaux-et-au-lard"), ("T","Pour quatre personnes, en 22 minutes.",240,307,533,327),
    ("L","Gratin de blettes du jardin, version 3",240,351,662,380,"https://recettes.example/recettes/3-gratin-de-blettes-du-jardin"), ("T","Pour quatre personnes, en 23 minutes.",240,396,533,416),
    ("L","Poires rôties au miel, version 4",240,440,598,469,"https://recettes.example/recettes/4-poires-r%C3%B4ties-au-miel"), ("T","Pour quatre personnes, en 24 minutes.",240,485,534,505),
    ("L","Salade tiède de lentilles, version 5",240,529,638,558,"https://recettes.example/recettes/5-salade-ti%C3%A8de-de-lentilles"), ("T","Pour quatre personnes, en 25 minutes.",240,574,533,594), ("B","Voir plus",240,619,307,640),
    ("T","Commentaires",240,656,350,676), ("T","Très bon !",240,692,315,712), ("B","Charger plus de commentaires",240,729,438,750),
]
SNAP["checkout"] = [
    ("T","Address",57,20,119,40), ("T","Delivery",189,20,251,40), ("T","Payment",321,20,387,40), ("T","Street",20,40,70,60), ("Edit","Street",70,41,255,62), ("T","Town",255,40,300,60), ("Edit","Town",300,41,485,62),
    ("B","Back",20,79,66,100), ("B","Next",70,79,114,100), ("T","Delivery day",20,119,1120,142), ("T","Delivery day",20,119,134,142), ("B","‹",20,161,40,182), ("T","December 2026",45,160,171,180), ("B","›",175,161,196,182),
    ("B","1",21,183,61,217), ("B","2",63,183,103,217), ("B","3",105,183,145,217), ("B","4",147,183,187,217), ("B","5",189,183,229,217), ("B","6",231,183,271,217), ("B","7",273,183,313,217), ("B","8",21,219,61,253),
    ("B","9",63,219,103,253), ("B","10",105,219,145,253), ("B","11",147,219,187,253), ("B","12",189,219,229,253), ("B","13",231,219,271,253), ("B","14",273,219,313,253), ("B","15",21,255,61,289), ("B","16",63,255,103,289),
    ("B","17",105,255,145,289), ("B","18",147,255,187,289), ("B","19",189,255,229,289), ("B","20",231,255,271,289), ("B","21",273,255,313,289), ("B","22",21,291,61,325), ("B","23",63,291,103,325), ("B","24",105,291,145,325),
    ("B","25",147,291,187,325), ("B","26",189,291,229,325), ("B","27",231,291,271,325), ("B","28",273,291,313,325), ("B","29",21,327,61,361), ("B","30",63,327,103,361), ("B","31",105,327,145,361), ("B","Previous page",20,402,36,408),
    ("L","Warm bulb",100,402,182,422,"https://lampworks.example/p/bulb-1"), ("L","Cold bulb",320,402,392,422,"https://lampworks.example/p/bulb-2"), ("B","Next page",1020,402,1036,408), ("T","Size",20,498,57,518), ("B","6",57,499,80,520),
    ("B","7",80,499,103,520), ("B","8",103,499,127,520), ("B","9",127,499,150,520), ("T","Rate us",20,536,81,556), ("B","Rate 1",81,537,104,558), ("B","Rate 2",104,537,127,558), ("B","Rate 3",127,537,151,558),
    ("T","Next:",20,574,64,594), ("L","How to change a bulb",64,574,229,594,"https://lampworks.example/blog/next"),
]

HOME = "https://findly.example/trail-search.html"
ROLE = dict(L="Hyperlink", B="Button", T="Text")


def rows(some):
    out = []
    for n, (role, label, *rest) in enumerate(some):
        at, more = tuple(rest[:4]), rest[4:]
        out.append(dict(id=n + 1, role=ROLE.get(role, role), label=label, value=next((x.replace("~", HOME, 1) for x in more if isinstance(x, str)), ""), at=at, enabled=0 not in more, selected=None, is_password=False, web=True, el=None))
    return out


def row_of(*some, y=900, x=100, wide=36):
    """A few things beside each other: "1", ("2", address), ("Next",) for a button, None for one without a name."""
    out = []
    for s in some:
        role, label, value = ("T", s, "") if isinstance(s, str) else ("B", "", "") if s is None else ("L", *s) if len(s) == 2 else ("B", s[0], "")
        w = max(wide, 8 * len(label))
        out.append((role, label, x, y, x + w, y + 30, value)); x += w + 6
    return out


def spoken():
    t = trail.Trail(types.SimpleNamespace()); page = types.SimpleNamespace(tap=1, app="chrome.exe", at=dict(window_id=1)); t.lists = {(1, 5): trail.List("https://a.example/s", [("A", "https://b.example/1")] * 3)}
    does = {"next page": ("next", None), "Next page, please.": ("next", None), "Go to the next page": ("next", None), "can you go to the next page": ("next", None), "show me the next page of results": ("next", None), "okay next page": ("next", None),
            "previous page": ("previous", None), "go to the previous page of results": ("previous", None), "Go to page 3": ("page", 3), "page two": ("page", 2), "go to page twenty five": ("page", 25), "open page number 4": ("page", 4), "take me to the second page": ("page", 2),
            "go to page three of the results": ("page", 3), "go to the first page": ("page", 1), "load more": ("more", None), "Load more results": ("more", None), "show more results": ("more", None), "show me some more products": ("more", None), "more results": ("more", None), "load some more": ("more", None),
            "next result": ("next result", None), "Go to the next result": ("next result", None), "the next one in the list": ("next result", None), "open the next result please": ("next result", None), "show me the next item on the list": ("next result", None), "previous result": ("previous result", None), "go to the previous one in the list": ("previous result", None),
            "back to the results": ("results", None), "Go back to the search results": ("results", None), "take me back to the results": ("results", None), "back to the list of results": ("results", None),
            "open the first three in new tabs": ("open", 3), "Open the first 5 results in new tabs": ("open", 5), "open the top three results": ("open", 3), "open the first two links in separate tabs": ("open", 2), "open the first four of them in new tabs": ("open", 4),
            "N\u00e4chste Seite": ("next", None), "Page suivante": ("next", None), "P\u00e1gina siguiente": ("next", None), "Pr\u00f3xima p\u00e1gina": ("next", None), "Pagina successiva": ("next", None)}
    for said, (act, n) in does.items():
        r = t.quick(reflex.plain(said), page) or {}; check(said, (r.get("act"), r.get("n")) == (act, n) and r.get("do") == "trail", "" if r.get("act") == act else str(r))
    alone = ("next", "next one", "find the next one", "next video", "next song", "next tab", "next match", "next track", "go back", "back", "go back a page", "go back to the last page", "last page", "go to the last page", "previous one", "previous tab", "next slide", "next chapter", "next month",
             "next week", "next step", "next page and read it to me", "go to the next page and open the first one", "tell me what is on the next page", "what page is this", "how many pages are there", "page", "go to page", "open a new page", "go to the home page", "go to the page about lamps",
             "go to my page", "page down", "page up", "go to page half", "turn the page around", "load more comments", "show more", "show me more", "show more comments", "see more replies", "load more RAM", "tell me more", "more", "more coffee", "show me more about this", "load the page",
             "load more results and sort them by price", "results", "what are the results", "search results for lamps", "back to the store", "back to the video", "go back to the results of the election", "open the first one", "open the first one in a new tab", "open the first result", "open three new tabs",
             "open the first three", "open the first three chapters", "open the first three files", "close the first three tabs", "open the first three emails in new tabs", "open the last three in new tabs", "delete the first three results", "buy the next one on the list", "add the next one to the list",
             "next result of the match", "print page 3", "go to page 3 of the PDF", "read page two", "open page two of the contract", "the next page of my book", "don't go to the next page", "save the next page", "next page of the form")
    for said in alone:
        r = t.quick(reflex.plain(said), page); check(f"left alone: {said}", r is None, str(r or ""))
    quiet = lambda said, w=page: t.quick(said, w) is None
    check("not in another app, and not without a window", quiet("next page", types.SimpleNamespace(tap=1, app="Discord.exe", at=dict(window_id=1))) and quiet("next page", None) and quiet("next page", types.SimpleNamespace(app="Excel.exe")))
    other = types.SimpleNamespace(tap=1, app="chrome.exe", at=dict(window_id=2)); check("no list was seen in this window: the planner's", all(quiet(x, other) for x in ("next result", "back to the results")) and not quiet("next page", other))
    t.lists[1, 5].when -= 2 * trail.KEEP; check("an old list is forgotten", quiet("next result"))
    check("what may go on is waited for", t.quick("go to page twenty", page)["more"] and t.quick("load more", page)["more"] and "more" not in t.quick("next page", page))
    begun = clock()
    for _ in range(200): t.quick("go to the previous one in the shopping list of results that", page); t.quick("open the first three of those in their own tabs", page)
    took = 1000 * (clock() - begun) / 400; check("listening costs nothing", took < .5, f"{took:.3f} ms")


def addresses():
    s = trail.same_place
    check("the same place", s("https://www.a.example/x/?utm_source=n&b=2&a=1#top") == s("http://a.example/x?a=1&b=2") and s("https://a.example/x?p=2") != s("https://a.example/x?p=3") and s("https://a.example/#/one") != s("https://a.example/#/two"))
    check("what may be opened", trail.opens("https://a.example/x") and not any(map(trail.opens, ("javascript:alert(1)", "file:///c:/x", "https://me:pw@a.example/", "", None, "https://a.example/a b", "mailto:a@b.example"))))
    make = trail.counting({2: "https://a.example/s?q=7&start=10", 3: "https://a.example/s?q=7&start=20"}); check("addresses that count results", make(1).endswith("q=7&start=0") and make(12).endswith("start=110"))
    make = trail.counting({1: "https://a.example/blog", 2: "https://a.example/blog/page/2/", 3: "https://a.example/blog/page/3/"}); check("addresses that count pages", make(9) == "https://a.example/blog/page/9/")
    for x in ("list/7/delete", "cart/add?id=1", "?add-to-cart=22", "item/1?action=delete", "unsubscribe?u=77", "go?to=https%3A%2F%2Fa.example%2Funsubscribe%3Fu%3D7", "logout", "r?next=/account/signout", "r?next=/cart/add?id=4", "vote?id=3&how=up", "basket/remove/3", "go?to=http://[x"): check(f"does something: {x}", trail.deeds("https://a.example/" + x))
    for x in ("kettle/7", "news/how-to-delete-your-account", "s?q=delete+account", "cart", "url?q=https%3A%2F%2Fb.example%2Fkettles", "devotees?x=1", "p/7?ref=/lamps"): check(f"only shows something: {x}", not trail.deeds("https://a.example/" + x))
    check("no rule, no address", trail.counting({1: "https://a.example/kettle-19", 2: "https://a.example/lamp-22", 3: "https://a.example/pan-7"}) is None and trail.counting({2: "https://a.example/s?page=2"}) is None)
    p = lambda a, b: trail.paged("https://a.example/" + a, "https://a.example/" + b)
    check("a numbered address of the same list", p("s?q=x&page=2", "s?q=x") == ("page", 2, 1) and p("s?q=x&start=20", "s?q=x&start=10") == ("start", 20, 10) and p("blog/page/3", "blog/page/2") == ("/page", 3, 2) and p("news?p=2", "news")[1:] == (2, 1))
    check("and one that is not", p("s?q=y&page=2", "s?q=x") is None and p("other?page=2", "s") is None and p("s?color=2", "s") is None and trail.paged("https://b.example/s?page=2", "https://a.example/s") is None)


def pagers():
    A = "https://a.example/s?q=x"
    look = lambda some, here=A: trail.pager(rows(some), here)
    says = lambda r: r and (r["label"] or "(icon)")
    p = trail.pager(rows(SNAP["search"]), HOME + "?q=kettle&start=20"); check("a search page", (p.now, says(p.next), says(p.previous), sorted(p.numbers)) == (3, "Next", "Previous", [1, 2, 3, 4]) and p.next["value"].endswith("start=30"))
    p = trail.pager(rows(SNAP["shop"]), "https://lichterei.example/trail-shop.html"); check("a shop with buttons and icons that nobody named, and not its carousel", (p.now, says(p.next), p.previous, p.off) == (1, "2", None, {"previous"}))
    check("a checkout with a calendar, sizes, stars and a carousel has none", trail.pager(rows(SNAP["checkout"]), "https://lampworks.example/checkout") is None and trail.pager(rows(SNAP["checkout"]), "https://lampworks.example/lamps") is None)
    check("recipes have none", trail.pager(rows(SNAP["recipes"]), "https://recettes.example/") is None)
    numbered = lambda now, last, *more: [str(n) if n == now else (str(n), A + f"&page={n}") for n in range(1, last + 1)] + list(more)
    p = look(row_of(*numbered(5, 5))); check("the last page", p.now == 5 and p.next is None and p.last == 5 and says(p.previous) == "4")
    p = look(row_of(*numbered(3, 5, "\u2026"))); check("numbers alone", says(p.next) == "4" and p.last is None and p.make(40).endswith("page=40"))
    p = look(row_of(("\u00ab", A + "&page=1"), ("\u2039", A + "&page=2"), *numbered(3, 5), ("\u203a", A + "&page=4"), ("\u00bb", A + "&page=9"))); check("the arrow beside the numbers, not the one to the very end", (says(p.next), says(p.previous)) == ("\u203a", "\u2039"))
    p = look(row_of(("Page 1", A), ("Page 2, current page", A + "&page=2"), ("Page 3", A + "&page=3"), ("Go to next page", A + "&page=3")), A + "&page=2"); check("names that say it all", (p.now, says(p.next)) == (2, "Go to next page"))
    p = look(row_of(("1", A + "&page=1"), ("2", A + "&page=2"), ("3", A + "&page=3"), ("Go to next page, page 2", A + "&page=2"))); check("the first page, whose own address has no number", (p.now, says(p.next)) == (1, "Go to next page, page 2"))
    for word, back in (("Older posts", "Newer posts"), ("N\u00e4chste Seite \u203a", "\u2039 Vorherige Seite"), ("Page suivante", "Page pr\u00e9c\u00e9dente"), ("P\u00e1gina siguiente", "P\u00e1gina anterior"), ("Pagina successiva", "Pagina precedente"), ("Pr\u00f3xima p\u00e1gina", "P\u00e1gina anterior"), ("Next page \u2192", "\u2190 Previous page")):
        p = look(row_of((back, "https://a.example/s/old-1"), (word, "https://a.example/s/old-3"))); check(f"{word} and {back}", p and (says(p.next), says(p.previous)) == (word, back))
    for word in ("Next", "Weiter", "Suivant", "Siguiente", "Avanti", "Pr\u00f3ximo", "More", "\u203a", "next \u00bb"):
        p = look(row_of((word, A + "&page=2"))); check(f"{word}, with an address that counts", p and says(p.next) == word)
        check(f"{word} on a button or to somewhere: not certain", look(row_of((word,))) is None and look(row_of((word, "https://a.example/news/lamps-are-back"))) is None)
    p = look(row_of("Page 2 of 9", ("Previous",), ("Next",))); check("page 2 of 9", (p.now, p.last, says(p.next)) == (2, 9, "Next"))
    p = look(row_of("21\u201340 of 312", ("\u2039",), ("\u203a",))); check("21 to 40 of 312", (says(p.next), says(p.previous)) == ("\u203a", "\u2039"))
    p = look(row_of("Page 9 of 9", ("Previous",)) + [("B", "Next", 400, 900, 440, 930, 0)]); check("a greyed out next", p.next is None and p.off == {"next"} and p.last == 9)
    p = look(row_of(*numbered(2, 4, ("Next", A + "&page=3")), y=100) + row_of(*numbered(2, 4, ("Next", A + "&page=3")), y=3000)); check("the same one at the top and at the end", says(p.next) == "Next" and p.now == 2)
    check("a carousel that calls its arrows Next page", look([("B", "Previous page", 0, 300, 40, 400), ("B", "Next page", 1200, 300, 1240, 400)]) is None)
    check("a step of a form", look(row_of(("Back",), ("Next",)), "https://a.example/checkout/address") is None and look(row_of("Page 2 of 5", ("Back",), ("Next",)), "https://a.example/survey/12") is None)
    form = [("RadioButton", x, 100, 400 + 40 * n, 130, 420 + 40 * n) for n, x in enumerate(("Very happy", "Not happy"))]; check("the next page of a form with questions", all(look(form + row_of(*x)) is None for x in ((("Next page",),), ("Page 2 of 5", ("Next",)), ("1", ("2",), ("3",), ("Next",)))))
    boxes = [("CheckBox", x, 20, 100 + 30 * n, 40, 120 + 30 * n) for n, x in enumerate(("Copper", "Glass", "Steel"))]; check("but not of a list with filters", says(look(boxes + [("L", f"A copper kettle that whistles, number {n}", 300, 100 + 90 * n, 700, 130 + 90 * n, f"https://a.example/kettle/{n}") for n in range(5)] + row_of(("Next page",))).next) == "Next page")
    one = [("Edit", "What is your name?", 100, 300, 400, 330)]; ways = (row_of(("Next page",)), row_of("Page 2 of 5", ("Back",), ("Next",)), row_of("1", ("2",), ("3",), ("Next",)))
    check("one question is a form, too", all(look(x + w, "https://a.example/f/ab12") is None for w in ways for x in (one, [("Edit", "Password", 100, 300, 400, 330)], [("Spinner", "Nights", 100, 300, 400, 330)], [("T", "How many of you are coming?", 100, 850, 400, 880)])))
    check("the pages of an order", all(look([("T", x, 100, 100, 400, 130), ("T", "Lamp, $310.00", 100, 200, 400, 230)] + w, "https://a.example/f") is None for w in ways for x in ("Review your order", "Step 2 of 3: Delivery", "Schritt 2 von 3")) and look(ways[1], "https://a.example/order/77") is None)
    check("an advert called Next page", all(look(row_of(("Next page", x))) is None for x in ("https://ads.example/click?x=1", "https://ad.doubleclick.net/clk?x=1", "https://a.example/aclk?x=1")) and look(row_of("1", ("2", A + "&page=2"), ("3", A + "&page=3"), ("Next", "https://ads.example/c"))).next["label"] == "2")
    check("an address that puts something in the basket", look(row_of("1", ("2", "https://a.example/cart/add?id=2"), ("3", "https://a.example/cart/add?id=3"), ("Next", "https://a.example/cart/add?id=2")), "https://a.example/cart/add") is None)
    check("a narrow carousel", look([("B", "Previous page", 100, 300, 130, 400), ("L", "A copper kettle", 140, 300, 470, 400, "https://a.example/p/1"), ("B", "Next page", 480, 300, 510, 400)]) is None)
    check("photo 1 of 5", look(row_of("1 / 5", ("\u203a",))) is None and look(row_of("Photo 1 of 5", ("Next",))) is None)
    check("a calendar", look(row_of(("\u2039",), "December 2026", ("\u203a",), y=300) + sum((row_of(*((str(w * 7 + d),) for d in range(1, 8)), y=340 + 40 * w) for w in range(4)), [])) is None)
    check("slides, stars and questions", all(look(row_of((f"{x} 1",), *((str(n),) for n in range(1, 6)), ("Next",))) is None for x in ("Slide", "Rate", "Question")))
    check("the next article", look(row_of(("Next: how to change a bulb", "https://a.example/blog/bulb"), ("Next article", "https://a.example/blog/2"))) is None)


def lists():
    names = lambda some, here: [r["label"] for r in trail.results(rows(some), here)]
    got = names(SNAP["search"], HOME + "?q=kettle&start=20"); check("ten results in their order, without their small links, the menu, the box at the side or the foot of the page", len(got) == 10 and "Copperpot" in got[0] and "Oldmill" in got[-1] and not any("Spare" in x for x in got), str([x[:12] for x in got]))
    got = names(SNAP["shop"], "https://lichterei.example/trail-shop.html"); check("lamps in a grid, without the paid one and without the carousel", len(got) == 7 and got[0].startswith("Stehlampe") and not any("Wandleuchte" in x or "Kerzen" in x for x in got), str(got[:3]))
    got = names(SNAP["recipes"], "https://recettes.example/"); check("five recipes", len(got) == 5 and got[1].startswith("Tarte"))
    check("a checkout has no list", names(SNAP["checkout"], "https://lampworks.example/checkout") == [])
    text = [("L", w, x, y, x + 9 * len(w), y + 20, f"https://a.example/wiki/{w}") for w, x, y in (("Copper kettle", 210, 100), ("Bronze age", 480, 122), ("Boiling water", 90, 166), ("Tea ceremony", 333, 210), ("Stoneware", 612, 254))]
    check("links in the middle of sentences are no list", names(text, "https://a.example/wiki/Kettle") == [])
    menu = [("L", w, 20, 100 + 24 * n, 20 + 8 * len(w), 120 + 24 * n, f"https://a.example/help/{n}") for n, w in enumerate(("Shipping", "Returns", "Contact us", "Payment", "Our shops"))]
    story = [("L", f"A long story about lamp number {n} and its owner", 300, 100 + 90 * n, 700, 130 + 90 * n, f"https://a.example/story/{n}") for n in range(6)]
    check("stories, and not the menu", names(menu + story, "https://a.example/") == [r[1] for r in story])
    check("an advert by its address, and by the word over it", names([("T", "Sponsored", 300, 275, 360, 288), *story[:4], ("L", "A long story that somebody paid for, lamps", 300, 460, 700, 490, "https://a.example/aclk?x=1"), *story[5:]], "https://a.example/") == [story[n][1] for n in (0, 1, 3, 5)])
    two = [(r[0], r[1].replace("long", "other") + "s", 760, *r[3:5][:1], 1160, r[5], r[6].replace("story", "video")) for r in story]
    check("two lists of the same weight: nobody can tell", names(story + two, "https://a.example/") == [])
    dear = [x for n, r in enumerate(story) for x in (r, ("L", "4.5 out of 5 stars, by 212 people who bought it", 300, 132 + 90 * n, 380, 150 + 90 * n, r[6] + "#reviews"), ("L", "$1,299.99", 300, 152 + 90 * n, 380, 170 + 90 * n, r[6]))]
    check("not called by their stars or their price", names(dear, "https://a.example/") == [r[1] for r in story])
    tube = [("L", x, 300, 100 + 60 * n, 600, 130 + 60 * n, f"https://www.youtube.com/watch?v=abcdef{n // 2}") for n, x in enumerate(("12:30", "Kettle review by Marlo", "3:10", "Why kettles whistle", "9:59", "Boiling water at home"))]
    check("videos by their names", names(tube, "https://www.youtube.com/results?search_query=kettle") == [tube[n][1] for n in (1, 3, 5)])


def loading():
    get = lambda some, here="https://a.example/s": (lambda r: (trail.loads(r, trail.results(r, here)) or {}).get("label"))(rows(some))
    r = trail.loads(rows(SNAP["recipes"]), trail.results(rows(SNAP["recipes"]), "https://recettes.example/")); check("the one under the list, not the one in the text nor the one for comments", r["label"] == "Voir plus" and r["at"][1] > 600)
    check("a filter's show more is none", trail.loads(rows(SNAP["shop"]), trail.results(rows(SNAP["shop"]), "https://lichterei.example/")) is None)
    for word in ("Load more", "Show more results", "Load more (24)", "LOAD 20 MORE", "Mehr laden", "Weitere Produkte anzeigen", "Charger plus", "Voir plus de r\u00e9sultats", "Cargar m\u00e1s", "Mostrar m\u00e1s resultados", "Carica altri", "Mostra altri prodotti", "Carregar mais", "Ver mais resultados"): check(word, get(row_of((word,))) == word)
    for word in ("Load more comments", "Show more", "See more", "Mehr anzeigen", "Show more filters", "Learn more", "More details", "Download more RAM", "Load more credit", "Load more money"): check(f"alone it is none: {word}", get(row_of((word,))) is None)
    check("nor one that leads to somebody else", trail.loads(rows(row_of(("More results", "https://ads.example/x"))), (), "https://a.example/s") is None and trail.loads(rows(row_of(("More results", "https://a.example/s?p=2"))), (), "https://a.example/s"))
    a, b = trail.signs(rows(SNAP["recipes"])), trail.signs(rows(SNAP["recipes"] + [("L", f"Another good soup, number {n}", 0, 0, 90, 20, f"https://recettes.example/{n}") for n in range(5)]))
    check("more, other, and the same", trail.grown(a, b) and not trail.grown(a, a) and not trail.turned(a, a) and not trail.turned(a, a | {("It is 12:31 now, still open", "")}) and trail.turned(a, trail.signs(rows(SNAP["shop"]))) and not trail.grown(a, trail.signs(rows(SNAP["shop"]))))


# ---- what is done, on a browser made of nothing ----------------------------------------
def hostile():
    R = lambda n, role, label, value="": dict(id=n, role=role, label=label, value=value, enabled=True, is_password=False, focused=False, selected=None, hint="", at=(20, 40 * n, 320, 40 * n + 30))
    t = time.perf_counter(); p = trail.pager([R(n, "Button", "Next page") for n in range(20000)], "https://a.example/s"); t = time.perf_counter() - t; check("20,000 times Next: none is the page's own, and it is seen at once", p is None and t < 4, f"{t:.2f} s")
    asked, clicked = [], []

    class Turns:                                # a page that puts something else there while the question is open
        rows = {1: R(1, "Button", "Next")}
        def steady(self): return self
        def click(self, r): clicked.append(r["label"])
    w = Turns(); t = trail.Trail(types.SimpleNamespace(terppilot=types.SimpleNamespace(check=lambda: None, touch=lambda r: None, risk=lambda step, page: "Press Next"), approve=lambda what: asked.append(what) or w.rows.update({1: R(1, "Button", "Pay now")}) or True))
    was, surf.seen = surf.seen, lambda page, row: row["at"]
    try: t.press(w, w.rows[1]); r = ""
    except Trouble as e: r = str(e)
    finally: surf.seen = was
    check("his yes is only for what stood there", asked and not clicked and "changed" in r, (r, clicked))


class Web:
    """Addresses and their rows, tabs with a history, and what was pressed."""
    app, tap, asks, blind, text, title = "chrome.exe", 1, "", False, "", "x"
    def __init__(self, sites, first): self.sites, self.all, self.now, self.did, self.at, self.doc, self.rows = sites, {1: [first]}, 1, [], dict(window_id=7), object(), {}
    url = property(lambda s: s.all[s.now][-1]); tabs = property(lambda s: [dict(id=n, label=str(n), selected=n == s.now) for n in s.all])
    def here(self): return rows(self.sites.get(self.url) or [("T", "A page about " + self.url, 0, 0, 400, 20)])
    def steady(self): self.body = self.here(); self.rows = {r["id"]: r for r in self.body}; return self
    read = steady
    def coming(self): return False
    def click(self, r):
        self.did.append(r["label"])
        if r["value"] and not r["value"].endswith("#dead"): self.all[self.now].append(r["value"])
    def visit(self, url): self.did.append(url); self.all[self.now].append(MOVED.get(url, url))
    def travel(self, way):
        if len(self.all[self.now]) < 2: raise pilot.Stop("there is no page to go back to")
        self.did.append(way); self.all[self.now].pop()


MOVED = {}


def doing():
    A = "https://a.example/s?q=x"
    story = lambda k: [("L", f"A long story about lamp {k}{n} and its owner", 300, 100 + 90 * n, 700, 130 + 90 * n, f"https://b{k}{n}.example/story") for n in range(5)]
    sites = {A: story(1) + row_of("1", ("2", A + "&page=2"), ("3", A + "&page=3"), ("Next", A + "&page=2")), A + "&page=2": story(2) + row_of(("1", A), "2", ("3", A + "&page=3"), ("Next", A + "&page=3")), A + "&page=3": story(3) + row_of(("1", A), ("2", A + "&page=2"), "3"),
             "https://dead.example/s": story(4) + row_of("1", ("2", "https://dead.example/s?page=2#dead"), ("3", "https://dead.example/s?page=3#dead"))}
    asked, opened, halt, risky, veil, broken = [], [], [False], [None], [False], [""]

    def world(first):
        w = Web(sites, first)
        L = types.SimpleNamespace(window=w, risk=lambda step, win: risky[0] if risky[0] and risky[0] in win.rows[step["id"]]["label"] else None, touch=lambda *a, **k: None, past=None, host=None)
        def go(url, stay=True, current=None):
            if broken[0] and broken[0] in url: w.all[max(w.all) + 1] = [url]; w.now = max(w.all); raise pilot.Stop("did not load")
            opened.append((url, current)); w.all[max(w.all) + 1] = [url]; w.now = max(w.all); return w
        def tab(number, id, current=None, stay=True): w.now = id; return w
        def stop():
            if halt[0] is True or halt[0] and halt[0] <= len(opened): raise pilot.Halt()
        L.check = stop
        t = trail.Trail(types.SimpleNamespace(terppilot=L, approve=lambda what, chosen=(): asked.append(what), desktop=types.SimpleNamespace(go=go, tab=tab))); t.whole = lambda page: page.here(); opened.clear(); asked.clear(); return t, w

    def does(t, w, act, **more):
        try: t.serve(dict(do="trail", act=act, **more), w); return t.outcome
        except (Trouble, pilot.Stop, pilot.Halt) as e: return e
    was = surf.seen, sent.veiled, trail.undo.went; surf.seen, sent.veiled, trail.undo.went = (lambda page, row: row["at"]), (lambda hwnd: veil[0]), (lambda *a: None)
    try:
        t, w = world(A); r = does(t, w, "next"); check("next page", w.url == A + "&page=2" and r == "Page 2.", repr(r))
        r = does(t, w, "page", n=3); check("page 3", w.url == A + "&page=3" and r == "Page 3, the last one.", repr(r))
        r = does(t, w, "next"); check("there is no fourth", type(r) is Trouble and "last page" in str(r) and w.url == A + "&page=3", repr(r)); r = does(t, w, "page", n=8); check("nor an eighth", type(r) is Trouble and "only 3" in str(r), repr(r))
        r = does(t, w, "page", n="1"); check("page 1", w.url == A and r.startswith("Page 1"), repr(r)); r = does(t, w, "previous"); check("nothing before it", "first page" in str(r), repr(r))
        r = does(t, w, "page", n=1); check("he is there already", "already" in str(r) and w.did[-1] != "again", repr(r))
        t, w = world(A); t.until = lambda page, test, wait: test(page.here()); r = does(t, w, "more"); check("more, where there are pages, is the next page", w.url.endswith("page=2"), repr(r))
        t, w = world("https://dead.example/s"); t.until = lambda page, test, wait: test(page.here()); r = does(t, w, "next"); check("a press that changes nothing is no success", type(r) is Trouble and "cannot see" in str(r), repr(r))
        t, w = world("https://c.example/article"); r = does(t, w, "next"); check("no pager: the planner's", isinstance(r, pilot.Unsure) and not w.did, repr(r))
        t, w = world(A); risky[0] = "Next"; r = does(t, w, "next"); check("what needs a yes gets the question, and no is no", asked == ["Next"] and type(r) is Trouble and w.url == A, repr(r)); risky[0] = None
        t, w = world(A); halt[0] = True; r = does(t, w, "next"); check("stop", isinstance(r, pilot.Halt) and w.url == A); halt[0] = False

        t, w = world(A); t.look(w); check("the list is remembered", len(t.lists) == 1 and len(t.lists[7, 1].items) == 5)
        w.visit("https://b11.example/story"); t.look(w); r = does(t, w, "next result"); check("the next result", w.url == "https://b12.example/story" and r.startswith("Result 3 of 5: A long story"), repr(r))
        r = does(t, w, "previous result"); r = does(t, w, "previous result"); check("two back", w.url == "https://b10.example/story", repr(r)); r = does(t, w, "previous result"); check("nothing before the first", type(r) is Trouble and "first of the 5" in str(r), repr(r))
        r = does(t, w, "results"); check("back to the results", w.url == A and r == "Back at the results." and w.did[-1] == A, repr(r)); r = does(t, w, "next result"); check("and on from where he was", w.url == "https://b11.example/story", repr(r))
        w.all[1] = [A, "https://b14.example/story"]; r = does(t, w, "next result"); check("nothing after the last", type(r) is Trouble and "last of the 5" in str(r), repr(r))
        t, w = world(A); t.look(w); w.visit("https://b13.example/story"); r = does(t, w, "results"); check("one step back, as his own back button does it", w.did[-1] == "back" and w.url == A, repr(r))
        w.visit("https://elsewhere.example/"); r = does(t, w, "next result"); check("a page that is none of them: the planner's", isinstance(r, pilot.Unsure) and w.url == "https://elsewhere.example/", repr(r))
        t, w = world(A); t.look(w); MOVED["https://b11.example/story"] = "https://b11.example/en/home"; w.visit("https://b11.example/story"); t.look(w, "A long story about lamp 11 and its owner"); r = does(t, w, "next result"); check("also when its link led on to another address", w.url == "https://b12.example/story", repr(r)); MOVED.clear()
        t, w = world(A); t.look(w); w.all[2] = ["https://b12.example/story"]; w.now = 2; r = does(t, w, "next result"); check("a result in a tab of its own goes on there", w.now == 2 and w.url == "https://b13.example/story", repr(r)); r = does(t, w, "results"); check("and back is the tab with the list", w.now == 1 and w.url == A, repr(r))
        t, w = world(A); veil[0] = True; t.look(w); check("nothing is remembered of a private window", not t.lists); r = does(t, w, "open", n=3); check("and nothing opened out of it", type(r) is Trouble and not opened, repr(r)); veil[0] = False

        t, w = world(A); r = does(t, w, "open", n=3); check("the first three", [u for u, _ in opened] == [f"https://b1{n}.example/story" for n in range(3)] and all(x is None for _, x in opened) and r.startswith("Opened 3 in new tabs") and w.now == 1, repr(r))
        r = does(t, w, "open", n=9); check("fewer than he wants", "only 5 here" in r, repr(r)); t, w = world(A); r = does(t, w, "open", n=11); check("never more than ten", type(r) is Trouble and not opened, repr(r))
        t, w = world(A); look, click, gone = w.steady, w.click, [0]
        def pressed(r): click(r); gone[0] = 2
        def steady():
            if gone[0]: gone[0] -= 1; raise pilot.Stop("cannot read the window (0x80131505)")
            return look()
        w.click, w.steady = pressed, steady; r = does(t, w, "next"); check("nothing to read between two pages is no failure", w.url.endswith("page=2") and r == "Page 2.", repr(r))
        t, w = world(A); risky[0] = "lamp 11"; r = does(t, w, "open", n=2); check("a link that would need a yes is left out", [u for u, _ in opened] == ["https://b10.example/story", "https://b12.example/story"] and not asked, repr(r)); risky[0] = None
        t, w = world(A); halt[0] = 2; r = does(t, w, "open", n=5); check("stop in the middle", isinstance(r, pilot.Halt) and len(opened) == 2 and w.now == 1); halt[0] = False; broken[0] = "b11"
        t, w = world(A); r = does(t, w, "open", n=4); check("one that does not load is said", "1 did not load" in r and r.startswith("Opened 3") and w.now == 1, repr(r)); broken[0] = ""
        cart = "https://a.example/sale"; sites[cart] = [("L", f"A copper kettle that whistles, number {n}", 300, 100 + 90 * n, 700, 130 + 90 * n, "https://a.example/" + ("cart/add?id=1" if n == 1 else f"kettle/{n}")) for n in range(5)]
        trail_results, trail.results = trail.results, lambda some, here: [r for r in some if r["role"] == "Hyperlink"]
        try: t, w = world(cart); r = does(t, w, "open", n=5); check("one that would go into the basket is left out, and that is said", len(opened) == 4 and not any("cart" in u for u, _ in opened) and "left out 1" in r and "only" not in r, repr(r)); t.look(w); check("and is not walked to later", not any("cart" in u for x in t.lists.values() for _, u in x.items))
        finally: trail.results = trail_results
        t, w = world(A); t.look(w); t.lists = {(7, None): x for x in t.lists.values()}; t.place = lambda page: (7, None); w.visit("https://mail.example/draft"); r = does(t, w, "results"); check("tabs that cannot be told apart: his page stays", isinstance(r, pilot.Unsure) and w.url == "https://mail.example/draft", repr(r))
        t, w = world("https://c.example/article"); r = does(t, w, "open", n=3); check("no list: the planner's", isinstance(r, pilot.Unsure) and not opened, repr(r))
    finally: surf.seen, sent.veiled, trail.undo.went = was


def in_chrome(only):
    """The real thing, with TerpPilot's own run and no model."""
    from hands import Hands
    import pages as lab
    h = Hands("trail"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); asked = []

    def approve(what, chosen=()): asked.append(what); return False
    L = pilot.TerpPilot(h, types.SimpleNamespace(drop=lambda: True), approve); web = None
    host = types.SimpleNamespace(terppilot=L, approve=approve, draw=types.SimpleNamespace(touch=lambda at, **k: None, untouch=lambda: None), log=lambda *a, **k: None)
    web = trail.Trail(host); host.quick = lambda said, w: web.quick(reflex.plain(said), w); host.owner = lambda do: web if do == "trail" else None; L.host = host
    host.desktop = desk = types.SimpleNamespace(seen={}, elsewhere=lambda pick, here=None: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", current=lambda: None, rolling=lambda: False)

    def go(goal, g):
        asked.clear(); t = clock(); r = L.run(goal, g, 5, desk, quick=True) or dict(status="to the brain", say="", steps=[]); r["s"] = clock() - t; return r
    see = lambda r, more="": f"{r['status']} in {1000 * r['s']:.0f} ms: {r['say'][:110]} {more}"

    def search():
        g = s.show("trail-search.html?q=kettle"); r = go("next page", g); check("next page, in Chrome", r["status"] == "done" and "start=10" in s.js("location.search"), see(r))
        r = go("go to page 4", g); check("page 4", "start=30" in s.js("location.search"), see(r)); r = go("next page", g); check("the last one", r["status"] == "fail" and "last page" in r["say"], see(r))
        web.look(g); check("ten results are remembered", [len(x.items) for x in web.lists.values()] == [10], str({k: len(x.items) for k, x in web.lists.items()}))

    def shop():
        g = s.show("trail-shop.html"); r = go("next page", g); check("a pager of buttons without names", s.did == ["page 2"], see(r, s.did)); r = go("previous page", g); check("and back", s.did == ["page 2", "page 1"], see(r, s.did))

    def more():
        g = s.show("trail-more.html"); r = go("load more", g); check("load more", s.did == ["more"] and r["status"] == "done", see(r, s.did))

    def none():
        g = s.show("trail-not.html"); r = go("next page", g); check("a checkout: nothing is pressed", s.did == [] and r["status"] == "to the brain", see(r, s.did))
    parts = dict(search=search, shop=shop, more=more, none=none)
    try:
        for name in only or parts:
            print("--", name)
            try: parts[name]()
            except Exception as e: import traceback; traceback.print_exc(limit=-2); bad.append(f"{name}: {e!r}")
    finally: s.tab.close(); lab.lc.stop(); h.close()


if __import__("os").environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
if "page" in sys.argv: in_chrome(sys.argv[sys.argv.index("page") + 1:])
else:
    for part in (spoken, addresses, pagers, lists, loading, hostile, doing): part()
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
