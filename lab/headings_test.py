"""A page by its structure: what is understood and what is left alone, what is said, and what is pressed.

    python lab/headings_test.py        no window, no model: a made-up page behind the real add-on, and a made-up window behind the real hands. The real page is in headings_real_test.py
"""
from here import LAB, ROOT, SCRATCH
import os, sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import native, headings, pilot, plain, tongue
from pc import Trouble
bad = []
native.u.IsWindow = lambda h: True              # the windows below are only made up, and they are there all the time


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:700], flush=True)
    bad.append(what) if not ok else None


class Web:
    """What quick() may know of a page without reading it."""
    at, title, url, tabs, app, hasty, canvas = dict(window_id=1), "Lamp shop - Google Chrome", "https://shop.example/", [], "chrome.exe", True, None
    def tap(self): pass


class App:
    at, title, app, rows = dict(window_id=2), "Order Desk", "orders.exe", {}


def item(kind, name, level=0, value="", off=False, top=100, enabled=True, role="", id=None): return dict(kind=kind, id=(id or f"{kind}:{name}:{value}",), name=name, level=level, value=value, enabled=enabled, off=off, at=(0, top, 100, top + 20), role=role, el=None)


class Table:                        # stands in for the grid that Windows gives
    def __init__(self, rows): self.rows, self.CurrentRowCount, self.CurrentColumnCount = rows, len(rows), len(rows[0])
    def GetItem(self, r, c): return self.rows[r][c] is not None and Fake(CurrentName=self.rows[r][c])


def grid(rows, tops):
    class Stand(headings.Grid):
        def tops(self): return tops
    el = Fake(GetCurrentPattern=lambda n: Fake(QueryInterface=lambda i: Table(rows)))
    return Stand(el)


LAMPS = [["Name", "Price", "In stock"], ["Desk lamp", "19", "4"], ["Floor lamp", "49", ""], ["Night light", "7", "120"], ["Lantern", "23", "1"], ["Torch", "9", "33"]]


class Shop:
    """The page: what is on it, in its order. The view is 0 to 1000."""
    def __init__(self):
        self.key, self.depth, self.shown, self.pressed = ("https://shop.example/", (1,)), 0.0, [], []
        self.items = [item("part", "navigation", role="navigation"), item("link", "Home", value="/"), item("link", "Basket", value="/basket"),
                      item("part", "main part", role="main"), item("heading", "Lamp shop", 1), item("link", "Sale", value="/sale"), item("heading", "Pricing", 2, top=600), item("table", "Lamps", top=700),
                      item("heading", "Shipping costs", 3, off=True, top=1500), item("link", "Where we ship", value="/ship", off=True, top=1600), item("button", "Work out", off=True, top=1650), item("button", "Send order", off=True, top=1690), item("button", "", off=True, top=1691), item("button", "Print", off=True, top=1700, enabled=False),
                      item("heading", "Contact and help", 2, off=True, top=2500)] + [item("link", f"Branch {n}", value=f"/b{n}", off=True, top=2500 + n) for n in range(1, 11)] + [item("part", "foot of the page", role="contentinfo", off=True, top=2900)]
        self.words = {"Pricing": "Pricing\nAll prices are in pounds. Tax is in them.\nLamps\n" + " ".join(f"This is sentence number {n} about what a lamp costs and why." for n in range(20)), "Shipping costs": "Shipping costs\nFree over fifty pounds.", "Contact and help": "Contact\nand help\nWrite to us."}


class Tree(headings.Tree):
    """The page above in the place of Windows' answers. All that decides is the real one."""
    page = None
    def __init__(self, window):
        p = self.page
        self.window, self.hwnd, self.web, self.doc, self.key, self.items, self.view = window, window.at["window_id"], hasattr(window, "tap"), hasattr(window, "tap") or None, p.key, [dict(x) for x in p.items], (0, 0, 800, 1000)
        if not self.web: window.read(); self.key, self.items = ("", ()), self.controls(window)
    def depth(self): return self.page.depth
    def text(self, a, b=None): return self.page.words.get(self.items[a]["name"], self.items[a]["name"])
    def grid(self, item): return grid(LAMPS, LAMPS[0])
    def link_in(self, item): return next((x for x in self.items if x["value"] == "/sale"), None) if item["name"] == "Lamp shop" else None
    def show(self, x):
        if self.web and x["off"]:           # the page slides until it stands at the top
            by = x["at"][1]
            for y in self.page.items: y["at"] = (0, y["at"][1] - by, 100, y["at"][3] - by); y["off"] = not 0 <= y["at"][1] < 1000
        self.page.shown.append(x["name"]); return True


def add_on(page=None):
    Tree.page = page or Shop(); quiet = []
    o = headings.Outline(Fake(terppilot=Fake(guest=None, check=lambda: None, halted=False), private=lambda: quiet.append(1), quiet=quiet)); o.TREE = Tree; return o


def ask(o, text, window=None):
    """As the host does it: understood, done, and noted down. Gives what he hears."""
    window = window or Web(); window.stir = lambda: None; step = o.quick(text, window)
    if not step: return None
    try: said = o.serve(step, window)
    except headings.Unsure as e: said = f"(the planner: {e})"
    except (Trouble, pilot.Stop) as e: said = f"(refused: {e})"
    o.told(step); o.noted(text, dict(steps=[step], status="done")); return said


def understood():
    page = Shop()
    page.items = [item("heading", "Section 1.1.2 Requirements", 3, top=140),
                  item("heading", "Section 1.2.1 Network", 3, top=240),
                  item("heading", "Section 1.2 Pricing", 2, top=340)]
    got = ask(add_on(page), "go to section 1.2")
    check("match a complete section number", got.startswith("Section 1.2 Pricing."), got)
    check("no partial or reordered section number", all(headings.find(page.items, n) is None for n in ("2.1", "2.1.2", "1.2.2")))
    check("a section can still be found by title or whole number", headings.find(page.items, "network") == 1 and headings.find(page.items, "1.1.2") == 0)
    page = Shop(); page.items = [item("heading", "Section 1.2 2027 Budget", 2, top=140), item("heading", "Section 1.2.1 Network", 3, top=240)]
    check("a year right after the section number is part of its title", headings.find(page.items, "1.2") == 0 and headings.find(page.items, "1.2 budget") == 0)
    o = add_on(); q = lambda t, w=None: (lambda s: s and (s["act"], s.get("kind") or s.get("name") or s.get("way") or s.get("part") or s.get("nth") or None))(o.quick(t, w or Web()))
    for t in ("Read the headings.", "list the headings", "what headings are there?", "Can you read me the headings please", "How many headings are there?", "what are the headings on this page"): check(t, q(t) == ("list", "heading"), q(t))
    for t, k in {"List the links.": "link", "What links are here?": "link", "What buttons are there?": "button", "which buttons do you see": "button", "list the tables": "table", "what landmarks are there": "part", "list the parts of the page": "part"}.items(): check(t, q(t) == ("list", k), q(t))
    check("the links in this section", o.quick("list the links in this section", Web()).get("here") is True)
    for t, k in {"Next heading.": "heading", "go to the next heading": "heading", "next section": "section", "next link": "link", "next table": "table", "skip this section": "section"}.items(): check(t, q(t) == ("move", k) and o.quick(t, Web())["way"] == "next", q(t))
    for t in ("Previous heading", "go back a heading", "back one heading"): check(t, q(t) == ("move", "heading") and o.quick(t, Web())["way"] == "previous", q(t))
    check("next heading level two", o.quick("next heading level two", Web())["level"] == 2 and o.quick("next level 3 heading", Web())["level"] == 3)
    for t, n in {"Go to the heading Pricing.": "pricing", "go to the pricing heading": "pricing", "jump to the shipping costs section": "shipping costs", "take me to the section about contact and help": "contact and help"}.items(): check(t, q(t) == ("go", n), q(t))
    for t in ("Read this section.", "read the section", "what does this section say", "read me this section please"): check(t, q(t) == ("section", None), q(t))
    check("read the pricing section", q("read the pricing section") == ("section", "pricing"))
    check("read the next section goes there first", o.quick("read the next section", Web()).get("read") is True)
    for t in ("What does the table say?", "read the table", "read me this table", "what's in the table"): check(t, q(t) == ("table", None), q(t))
    check("the second table", q("what does the second table say") == ("table", "second") and q("read the last table") == ("table", "last"))
    for t, n in {"Read column Price": "price", "read the price column": "price", "what does the in stock column say": "in stock", "read column two": "2", "read the first column": "first"}.items(): check(t, q(t) == ("column", n), q(t))
    for t in ("Where am I?", "where am I on this page", "how far down am I", "which heading am I under"): check(t, q(t) == ("where", None), q(t))
    for t, k in {"go to the main part": "main", "skip to the main content": "main", "jump to the footer": "contentinfo"}.items(): check(t, q(t) == ("part", k), q(t))
    for t in ("more", "the next ones", "open the third one", "click the second one", "number three", "open 3", "next one", "open it", "next row", "row two", "next button"): check(f"nothing was read out yet: {t}", q(t) is None, q(t))
    talk = ("read this email", "read the heading out of that book to my son", "the headings are too large", "write a heading", "add a heading called Pricing", "make this a heading", "delete the next heading", "what does the table cost", "book a table", "list the links I sent to Ada", "send the links", "copy the links", "open the links",
            "next", "next song", "next page", "next tab", "next week", "next one", "next slide", "previous", "go to the next", "where am I going", "where am I meeting Ada", "where are we", "where was I", "what buttons should I press", "the third one was better", "one more", "no more", "more or less", "more volume", "I want more", "more headings would be nice",
            "row the boat", "column", "read the column by Ada Lovelace about the war in the paper", "click the button", "press the next button", "go to the shop", "go to section", "go to the pricing section and read the first line", "read the pricing section and send it to Ada", "go to the next section of the video and play it", "read the table and tell me which is cheapest",
            "what table is ours", "main part", "the main part of the plan", "tell me about the headings", "are the headings right", "section", "heading", "skip to the good part", "go to this section", "go to my section", "go down to the comment section")
    for t in talk: check(f"left alone: {t}", q(t) is None, q(t))
    check("in a normal window: its buttons, but no rows and no sections", q("what buttons are there", App()) == ("list", "button") and q("read the table", App()) is q("read this section", App()) is q("where am i", App()) is None)
    check("no window, no answer", o.quick("read the headings", None) is None)
    o.host.terppilot.guest = 1; check("another program does not walk about in his page", q("read the headings") is None); o.host.terppilot.guest = None
    tongue.use("de"); check("what it answers is English, so in another language the planner does it", q("next heading") is None); tongue.use("en")
    check("only on his own word", "Only the user" in fails(lambda: o.serve(dict(do="headings", act="wipe"), Web())))
    check("every step has a line for the bar", all(o.told(dict(act=a, kind="link", way="next", name="x")) for a in "list more move go part section table row column where pick it".split()))


def large():
    """A large screen: the second heading is near the top as well."""
    o = add_on(); p = Tree.page; next(x for x in p.items if x["name"] == "Pricing")["at"] = (0, 200, 100, 220)
    check("at the top of the page he is at its first heading", "under Lamp shop, heading 1 of 4" in (s := ask(o, "where am I")), s)
    p.depth = 3.0; check("a little further down at the second one", "under Pricing" in (s := ask(o, "where am I")), s)


def fails(do):
    try: return f"no error, but {do()!r}"
    except Exception as e: return str(e)


def moving():
    o = add_on(); p = Tree.page; a = lambda t: ask(o, t)
    check("the headings", a("read the headings") == "4 headings here. 1: Lamp shop. 2: Pricing. 3: Shipping costs. 4: Contact and help.", o.talk and a("read the headings"))
    check("and what is read out stays out of the logs", o.host.quiet)
    check("where he is before he moves", (s := a("where am I")) == "Lamp shop. You are under Lamp shop, heading 1 of 4. This is the top of the page.", s)
    check("the first one that shows", (s := a("next heading")) == "Lamp shop. Heading 1 of 4, level 1.", s)
    check("then the next", a("next heading").startswith("Pricing.") and a("next heading") == "Shipping costs. Heading 3 of 4, level 3.")
    check("the next one of the same", (s := a("next one")).startswith("Contact and help."), s)
    check("after the last", a("next heading") == "There is no heading after this one.")
    check("and back", a("previous heading").startswith("Shipping costs."))
    check("a section is as large as the one he is in, or larger", (s := a("previous section")).startswith("Pricing.") and (s := a("next section")).startswith("Contact and help."), s)
    check("by its level", a("first heading").startswith("Lamp shop") and a("next heading level three").startswith("Shipping") and a("next heading level 6") == "There are no headings of level 6 here.")
    a("first heading"); check("a section by its level as well", (s := a("next level 3 section")).startswith("Shipping costs.") and (s := a("previous level 1 section")).startswith("Lamp shop.") and (s := a("read the next level 3 section")) == "Shipping costs. Free over fifty pounds.", s)
    check("by name", a("go to the heading pricing").startswith("Pricing.") and a("go to the heading shipping").startswith("Shipping costs.") and a("go to the heading contact help").startswith("Contact and help."))
    check("as the ears wrote it", (s := a("go to the heading prising")).startswith("Pricing."), s)
    check("the very first one by name", a("go to the heading lamp shop").startswith("Lamp shop."))
    check("a name that is none", (s := a("go to the heading careers")).startswith("No heading here is called careers"), s)
    check("a section that is no heading is for the planner", a("go to the careers section").startswith("(the planner"))
    a("go to the heading Contact and help"); p.depth = 80.0
    check("where he is now", (s := a("where am I")) == "Lamp shop. You are under Contact and help, heading 4 of 4. About 80 percent down the page.", s)
    check("links from there", (s := a("next link")) == "Branch 1. Link 5 of 14.", s)
    check("and which heading that is under", (s := a("where am I")).startswith("Lamp shop. You are at the link Branch 1, under Contact and help."), s)
    check("the heading of a link is the one before it", (s := a("previous heading")).startswith("Contact and help."), s)
    for x in p.items: x["at"] = (0, x["at"][1] + 2500, 100, x["at"][3] + 2500); x["off"] = not 0 <= x["at"][1] < 1000
    p.items[7]["off"] = p.items[6]["off"] = False
    o = add_on(); p = Tree.page; a = lambda t: ask(o, t); a("next heading")
    for x in p.items: x["at"] = (0, x["at"][1] - 1550, 100, x["at"][3] - 1550); x["off"] = not 0 <= x["at"][1] < 1000
    p.depth = 55.0
    check("he scrolled by himself: what is on the screen counts", (s := a("where am I")).startswith("Lamp shop. You are under Shipping costs"), s)
    check("and next is after that", (s := a("next heading")).startswith("Contact and help."), s)
    p.key = ("https://shop.example/basket", (2,)); check("another page: the place is gone", o.places[1]["id"] and a("where am I") and o.places[1]["id"] is None)
    check("the main part", (s := a("skip to the main content")) == "Main part. It begins with Lamp shop.", s)
    p.items = [x for x in p.items if x["kind"] != "heading"]; check("a page without headings", a("next heading") == "There are no headings here." and a("read the headings") == "There are no headings here." and "has no headings" in a("read this section"))
    o.forget(); check("forget it", not o.places and not o.talk)


def lists():
    o = add_on(); p = Tree.page; a = lambda t, w=None: ask(o, t, w)
    check("the links, those of the main part first", (s := a("list the links")) == "14 links here. 1: Sale. 2: Where we ship. 3: Branch 1. 4: Branch 2. 5: Branch 3. 6: Branch 4. 8 more.", s)
    check("the brain knows what he heard", '2 "Where we ship"' in o.around() and "not your ids" in o.around(), o.around())
    check("more", (s := a("more")) == "1: Branch 5. 2: Branch 6. 3: Branch 7. 4: Branch 8. 5: Branch 9. 6: Branch 10. 2 more.", s)
    check("the next ones", (s := a("the next ones")) == "1: Home. 2: Basket. That was the last.", s)
    check("nothing after that", a("more") == "That was all of it." and a("previous ones").startswith("1: Branch 5."))
    check("he asked for something else in between: more is not about this any more", (o.noted("open youtube", dict(steps=[dict(do="go")])), a("more"))[1] is None and o.around() == "")
    a("list the links"); o.noted("say that again", dict(steps=[dict(do="narrate", act="again")])); check("but hearing it again is nothing else", a("more").startswith("1: Branch 5"))
    for t in ("no more", "more volume", "the first one is mine", "open the third one and send it", "next song", "the rest of the week", "open it in Paint", "read it to Ada"): check(f"right after a list, and still left alone: {t}", o.quick(t, Web()) is None, o.quick(t, Web()))
    o.when -= 999; check("nor is it after two minutes", a("more") is None)
    check("the buttons", (s := a("what buttons are there")) == "3 buttons here. 1: Work out. 2: Send order. 3: Print, greyed out. And 1 without a name.", s)
    check("nothing by a number that was not read out", a("open number five") == "I read out only 3, so there is no number 5.")
    check("a word for another kind is not one of these", a("open the second link") is None)
    a("go to the heading shipping costs"); check("the links in this section", (s := a("list the links in this section")) == "1 link under Shipping costs. Where we ship.", s)
    check("no table here", (setattr(p, "items", [x for x in p.items if x["kind"] != "table"]), a("list the tables"))[1] == "There are no tables here." and a("read the table").startswith("(the planner"))
    p.items = []; w = Web(); w.canvas = (0, 0, 9, 9); check("a page that paints itself is for the planner", a("read the headings", w).startswith("(the planner"))


def reading():
    o = add_on(); a = lambda t: ask(o, t); a("go to the heading pricing"); s = a("read this section")
    check("a section begins with its name, and does not say it twice", s.startswith("Pricing. All prices are in pounds. Tax is in them. Lamps. This is sentence number 0") and s.endswith("Say more for the rest.") and len(s) < 500, s)
    m = a("more"); check("more goes on where it stopped", m.startswith("This is sentence number") and m.split(".")[0] not in s, m)
    check("and back is all he heard before that, no more and no less", (b := a("previous ones")) == s and a("more") == m, b)
    for _ in range(9): m = a("more")
    check("to the end", m == "That was all of it.", m)
    check("a section by its name", a("read the shipping costs section") == "Shipping costs. Free over fifty pounds.")
    check("and the one after it", (s := a("read the next section")) == "Contact and help. Write to us.", s)
    s = a("what does the table say"); check("a table", s == "Lamps: 5 rows and 3 columns, Name, Price, In stock. Row 1. Name: Desk lamp; Price: 19; In stock: 4. Row 2. Name: Floor lamp; Price: 49. Row 3. Name: Night light; Price: 7; In stock: 120. 2 more rows.", s)
    check("the next row", a("next row") == "Row 4. Name: Lantern; Price: 23; In stock: 1." and a("next row").startswith("Row 5.") and a("next row") == "That was the last row.")
    check("and back, and by its number", a("previous row").startswith("Row 4.") and a("read row two").startswith("Row 2.") and a("row nine") == "The table has only 5 rows.")
    check("a column", (s := a("read column price")) == "Price, 5 rows. 19. 49. 7. 23. 9." and a("read the in stock column") == "In stock, 5 rows. 4. empty. 120. 1. 33.", s)
    check("a column by its number, and one that is none", a("read column two").startswith("Price,") and (s := a("read column weight")) == "No column is called weight. There are Name, Price, In stock.", s)
    a("read the table"); check("more of a table", (s := a("more")).startswith("Row 4.") and s.endswith("That was the last."), s)
    check("a table that is not there", "only one table" in a("read the third table"))
    g = grid([["Ada", "1"], ["Bo", "2"], ["Cy", "3"]], []); check("a table without headings", g.rows == 3 and g.says(0) == "Row 1. Ada; 1." and g.column("price") is None and g.column("2") == 1)
    g = grid([["Name", "Age"], ["Bo", "2"]], []); check("one that does not say so, and he does", g.column("age") == 1 and g.rows == 1 and g.says(0) == "Row 1. Name: Bo; Age: 2.")
    g = grid([[f"c{n}" for n in range(30)], ["x" * 50] * 30], []); check("a very wide row is cut", len(g.says(1)) < 420 and "more columns" in g.says(1), g.says(1))
    check("no longer than one can listen to", max(map(len, headings.pieces("word " * 500))) <= 1.5 * headings.SAID + 1)


def numbered_buttons():
    from unittest.mock import patch
    with (patch.object(native, "press", return_value=False), patch.object(native, "kind", return_value=""),
          patch.object(native, "popups", return_value=[]), patch.object(pilot.handover, "above", return_value=False),
          patch.object(pilot.held, "let_go", return_value=None)):
        check_numbered_buttons()


def check_numbered_buttons():
    """The second Open is the one read out, also after the final outline."""
    for phase in ("answer", "recapture", "highlight"):
        for change in ("unchanged", "move", "renumber", "destination", "url", "href", "hint", "automation", "runtime", "owner", "window", "process", "replace", "disabled", "stop"):
            did, touched = [], []
            window = pilot.Window(None, 1, 7)
            window.title, window.app, window.options, window.labels = "Desk", "desk.exe", {}, ["Ready"]
            def button(i, name):
                return dict(id=i, role="Button", label="Open", enabled=True, hint=name, value="/" + name,
                            automation_id="show" + name, runtime_id=[7, i], win=7, at=(10, 40*i, 90, 40*i+20))
            rows = {1: button(1, "Lake"), 2: button(2, "Bay")}
            def change_target():
                row = rows[2]
                if change == "move": row["at"] = (15, 110, 95, 130)
                elif change == "renumber":
                    rows[3] = dict(row, id=3)
                    rows[2] = button(2, "Cove")
                elif change == "destination": row["value"] = "/Cove"
                elif change in ("url", "href"): row[change] = "/Cove"
                elif change == "hint": row["hint"] = "Cove"
                elif change == "automation": row["automation_id"] = "showCove"
                elif change == "runtime": row["runtime_id"][1] = 8
                elif change == "owner": row["win"] = 8
                elif change == "window": window.at["window_id"] = 9
                elif change == "process": window.at["pid"] = 3
                elif change == "replace": rows[2] = button(2, "Cove")
                elif change == "disabled": row["enabled"] = False
                elif change == "stop": L.halted = True
            reads = 0
            def read():
                nonlocal reads
                reads += 1
                if phase == "recapture" and reads == 3: change_target()
                window.rows, window.snapshot = dict(rows), str(reads)
                window.text = "\n".join([r["label"] for r in rows.values()] + window.labels)
                return window
            def outline(row, **how):
                touched.append(row["label"])
                if phase == "highlight": change_target()
            class Hands:
                def call(self, what, **k):
                    if what == "click":
                        at = int(k["element_token"].split(":")[1])
                        did.append((at, rows[at]["value"], rows[at]["hint"], rows[at]["win"], k["pid"]))
                        window.title = "Opened"
                    return dict(ok=True, ms=1, text="", data={})
            window.hands, window.read = Hands(), read
            L = pilot.TerpPilot(window.hands, Fake(ask=None), lambda *a: True)
            L.window, L.waited, L.touch = window, 0, outline
            L.host = Fake(quick=lambda *a: None, owner=lambda do: None, draw=None, s=None)
            o = add_on()
            o.host = Fake(terppilot=L, private=lambda: None)
            text = L.goal = L.spoken = L.order = "press the second one"
            listed = ask(o, "list the buttons", window)
            if phase == "answer": change_target()
            try: result = ask(o, text, window)
            except pilot.Halt: result = "halted"
            success = change in ("unchanged", "move") or change == "renumber" and phase != "highlight"
            expected = 3 if change == "renumber" else 2
            if success:
                correct = did == [(expected, "/Bay", "Bay", 7, 1)] and result.startswith("Pressed Open")
            elif change == "window" and phase == "answer":
                correct = not did and result is None     # no active list in the other window
            elif change == "stop":
                correct = not did and result == "halted"
            else:
                correct = not did and (result.startswith("(refused") or "greyed out" in result)
            check(f"second Open · {phase} · {change}", listed == "2 buttons here. 1: Open. 2: Open." and
                  (phase != "highlight" or touched) and correct, (listed, result, did, touched))


def pressing():
    """Which one is pressed, and that nothing goes round TerpPilot.act. A page is played by its rows, a normal window by the real hands."""
    acted = []
    class Page(Web):
        known_page = Fake(number=lambda key: key[0])
        def __init__(self): self.rows, self.labels, self.title = {}, [], "Lamp shop"
        def read(self): self.rows = {x["id"][0]: dict(role=dict(link="Hyperlink", button="Button").get(x["kind"], "Text"), label=x["name"], at=x["at"], web=True) for x in Tree.page.items if not x["off"]}; return self
        steady = read
        def coming(self): return False
    def act(step, window): acted.append((step["do"], window.rows[step["id"]]["label"])); window.title = "Another page"
    o = add_on(); p = Tree.page; o.host.terppilot = Fake(guest=None, check=lambda: None, halted=False, pressed=None, act=act, honest=lambda: ""); w = Page(); a = lambda t: (acted.clear(), ask(o, t, w))[1]
    a("list the links"); s = a("open the second one"); check("the second one, also when it is further down", acted == [("click", "Where we ship")] and s == "Pressed Where we ship. Now Another page.", (acted, s))
    for t in ("click the third one", "number three", "open 3", "open the third link", "press number three"): w.title = "Lamp shop"; a(t); check(f"{t}", acted == [("click", "Branch 1")], acted)
    a("click the last one"); check("the last one of those he heard", acted == [("click", "Branch 4")], acted)
    s = a("show me the first one"); check("only show it", not acted and s.startswith("Sale. Link"), s)
    a("list the links"); next(x for x in p.items if x["name"] == "Sale")["name"] = "Sold out"; s = a("open the first one"); check("it says something else by now: not pressed", not acted and s.startswith("(refused: that one is not what it was"), (acted, s))
    print("     ", plain.failed(Trouble(s[10:-1])))
    a("list the links"); next(x for x in p.items if x["name"] == "Branch 1")["value"] = "/elsewhere"; s = a("open the third one"); check("it leads somewhere else by now: not pressed", not acted and "(refused" in s, (acted, s))
    a("list the links"); x = next(x for x in p.items if x["name"] == "Branch 2"); x["id"] = ("new",); a("open the fourth one"); check("drawn anew and the same: pressed", acted == [("click", "Branch 2")], acted)
    a("list the links"); p.items.append(dict(x, id=("twin",))); x["id"] = ("newer",); s = a("open the fourth one"); check("drawn anew, and there are two like it: not pressed", not acted and "(refused" in s, (acted, s)); p.items.pop()
    a("list the links"); p.key = ("https://shop.example/other", (9,)); s = a("open the first one"); check("another page: not pressed", not acted and "say list the links again" in s, (acted, s))
    s = a("what buttons are there"); s = a("press the third one"); check("greyed out", not acted and "greyed out" in s, s)
    a("read the headings"); s = a("open the first one"); check("a heading that is a link is opened by it", acted == [("click", "Sold out")], (acted, s))
    a("read the headings"); s = a("open the second one"); check("one that is none is gone to", not acted and s.startswith("Pricing.") and "It is no link" in s, s)
    a("read the headings"); check("read one of them", a("read the third one").startswith("Shipping costs. Free over") and not acted)
    a("next link"); s = a("open it"); check("open it", acted == [("click", "Where we ship")], (acted, s))
    w.title = "Lamp shop"; x = next(x for x in p.items if x["name"] == "Where we ship"); a("go to the heading shipping costs"); a("next link"); x["name"] = "Delete my account"; s = a("open it"); check("open it, and it says something else by now: not pressed", not acted and "(refused: that is not what I read out" in s, (acted, s)); x["name"] = "Where we ship"
    a("list the links"); a("open 0"); a("number zero"); check("there is no number 0, and it is not the last one", not acted, acted)
    w.title = "Another page"; o.host.terppilot.act = lambda step, window: acted.append(step["do"]); a("list the links"); s = a("open the second one"); check("nothing came of it, and that is said", "nothing in the window changed" in s, s)
    o.host.terppilot.act = lambda step, window: (_ for _ in ()).throw(PermissionError("Send order")); a("list the buttons")
    try: o.serve(o.quick("press the second one", w), w); check("his no ends it", False)
    except pilot.No as e: check("his no ends it", "Send order" in str(e))

    # a normal window, the real TerpPilot.act, and hands that only write down
    window = pilot.Window(None, 1, 7); window.title, window.app, window.options, window.snapshot, window.labels, did, asked, yes = "Order Desk", "orders.exe", {}, "s", ["Ready"], [], [], [False]
    row = lambda role, label, **k: dict(role=role, label=label, enabled=True, **k)
    window.rows = {1: row("Edit", "Customer", value="Maya"), 2: row("Button", "Refresh"), 3: row("Button", "Delete order"), 4: row("Button", "Close"), 5: row("Button", "Send"), 6: row("Hyperlink", "Help")}
    window.read = lambda: (setattr(window, "text", "\n".join(r["label"] for r in window.rows.values()) + "\n".join(window.labels)), window)[1]; window.read()
    class Hands:
        def call(self, what, **k):
            if what == "click": did.append(window.rows[int(str(k["element_token"]).split(":")[1])]["label"]); window.labels[0] = f"{len(did)} done"
            return dict(ok=True, ms=1, text="", data={})
    window.hands = Hands(); L = pilot.TerpPilot(window.hands, Fake(ask=None), lambda what, chosen=(): (asked.append(what), yes[0])[1]); L.window, L.waited = window, 0
    o = add_on(); L.host = Fake(quick=lambda *a: None, owner=lambda do: None, draw=None, s=None); o.host = Fake(terppilot=L, private=lambda: None)
    s = ask(o, "what buttons are there", window); check("the buttons of a normal window, without its own", s == "3 buttons here. 1: Refresh. 2: Delete order. 3: Send.", s)
    def press(text):
        did.clear(); asked.clear(); L.goal = L.spoken = L.order = text; L.pressed = None; ask(o, "what buttons are there", window)
        try: return o.serve(o.quick(text, window), window)
        except pilot.No as e: return f"no: {e}"
    s = press("press the first one"); check("a harmless one is pressed", did == ["Refresh"] and not asked, (did, asked, s))
    for text, name in (("press the second one", "Delete order"), ("press the third one", "Send"), ("click number two", "Delete order")):
        yes[0] = False; s = press(text); check(f"{name} asks, and a no presses nothing", asked and name in asked[0] and not did and s.startswith("no: "), (did, asked, s))
    yes[0] = True; s = press("press the third one"); check("and is pressed after a yes", did == ["Send"] and len(asked) == 1, (did, asked, s))
    ask(o, "what buttons are there", window); window.rows[2] = row("Button", "Remove all"); did.clear(); s = ask(o, "press the first one", window); check("a button that says something else by now", not did and "(refused" in s, s)
    L.halted = True; check("stop ends it before anything is pressed", fails(lambda: (ask(o, "what buttons are there", window), o.serve(o.quick("press the third one", window), window))) == "" and not did)


def pieces():
    e = lambda **k: Fake(GetCachedPropertyValue=lambda p: k.get("props", {}).get(p), CachedBoundingRectangle=Fake(left=1, top=2, right=3, bottom=4), CachedControlType=k["kind"], CachedName=k.get("name", ""), CachedIsEnabled=True); it = headings.Tree.item
    R, H, M, L, D = headings.ROLE, headings.HEADING, headings.MARKS, headings.LAND, headings.LANDED
    check("a heading by the page's own word", (x := it(e(kind=50020, name="Pricing", props={R: "heading", M: "level=3;readonly=true", H: 80050})))["kind"] == "heading" and x["level"] == 3, x)
    check("a heading by Windows' word", (x := it(e(kind=50020, name="Display", props={H: 80052})))["level"] == 2 and x["kind"] == "heading", x)
    check("plain text is none of it", it(e(kind=50020, name="Hello", props={H: 80050})) is None and it(e(kind=50020, props={R: "heading"})) is None)
    check("the large parts", [it(e(kind=50026, name=n, props={L: l, R: r, D: r}))["name"] for n, l, r in (("", 80002, "main"), ("Site", 80003, "navigation"), ("", 80000, "contentinfo"), ("Basket", 80000, "region"))] == ["main part", "navigation (Site)", "foot of the page", "Basket"])
    check("where a page ends and another begins", headings.re.sub(r"#[^/]*$", "", "https://a.b/c#pricing") == "https://a.b/c" and headings.re.sub(r"#[^/]*$", "", "https://a.b/#inbox/1") == "https://a.b/#inbox/1")
    check("the name of a heading over two lines", headings.words_after("Contact\nand help\nWrite", "Contact and help") == "Write" and headings.words_after("Other", "Contact") == "Other" and headings.words_after("Contact", "Contact") == "")


if __name__ == "__main__":
    for part in (understood, moving, large, lists, reading, pressing, numbered_buttons, pieces): part()
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
