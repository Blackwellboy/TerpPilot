"""Around a click: which of several lookalikes is meant, is it still the right one, and did anything come of it.

    python lab/click_test.py        pretend windows and a pretend model. Nothing real is opened or pressed
"""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, checks, native, page, pilot
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def thing(role, label, x=0, y=0, w=80, h=20, **more):
    return dict(role=role, label=label, frame=dict(x=x, y=y, w=w, h=h), **more)


class Win(pilot.Window):
    """An ordinary window. What is on it is a list that a press may change, and like in a real one the numbers are only places in that list."""
    def __init__(self, things, texts=()):
        super().__init__(None, 1, 7); self.things, self.texts, self.app, self.title, self.reads = things, list(texts), "x.exe", "Orders", 0
    def read(self):
        self.reads += 1; self.snapshot = f"s{self.reads}"
        self.rows = {i: dict(t) for i, t in enumerate(self.things)}
        self.order = [(i, t["label"]) for i, t in enumerate(self.things)]; self.labels = list(self.texts); self.options = {}; self.menus = []
        self.text = "\n".join([str(t["label"]) + "\n" + str(t.get("value") or "") for t in self.things] + self.labels); self.blind = False
        return self


class Web(page.Page):
    """A web page. There a control keeps its number for as long as it is there."""
    settle_for = .1
    def __init__(self, things, url="https://shop.example/"):
        pilot.Window.__init__(self, None, 1, 8); self.things, self.url, self.title, self.app, self.pressed, self.press, self.tabs, self.typed = things, url, "Shop", "chrome.exe", [], lambda t: None, [], []
    def steady(self):
        self.body = [dict(dict(id=t.get("n", n + 1), value="", plain=False, enabled=True, is_password=False, focused=False, selected=None, hint="", web=True, el=None), **{k: v for k, v in t.items() if k != "frame"},
                          at=(t["frame"]["x"], t["frame"]["y"], t["frame"]["x"] + t["frame"]["w"], t["frame"]["y"] + t["frame"]["h"])) for n, t in enumerate(self.things)]
        self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; self.options, self.snapshot, self.blind = {}, True, False
        self.labels = [r["label"] for r in self.body if r["role"] == "Text"]; self.text = "\n".join(r["label"] + "\n" + str(r["value"]) for r in self.body)
        return self
    read = once = steady
    def point(self, r): a = r["at"]; return (a[0] + a[2]) // 2, (a[1] + a[3]) // 2
    def tap(self, x, y):
        t = next(t for t in reversed(self.things) if t["role"] != "Text" and t["frame"]["x"] <= x <= t["frame"]["x"] + t["frame"]["w"] and t["frame"]["y"] <= y <= t["frame"]["y"] + t["frame"]["h"])
        self.pressed.append(t["label"]); self.press(t)
    def value_of(self, r): return next((t.get("value") or "" for t in self.things if t["label"] == r["label"]), "")


def go(goal, window, *answers, given=None, press=lambda window, row: None, yes=True, talk=(), turns=8, after=None, before=None):
    """One request. answers: what the model writes, turn by turn. Gives how it ended, the names that were pressed, what the model was told and what he was asked."""
    told, asked, pressed = [], [], []
    class Brain:
        long, name, slow = 10 ** 9, "b", False
        def drop(b): return True
        def ask(b, text, on_text=None, picture=None):
            told.append(text)
            for s in answers[min(len(told), len(answers)) - 1]: on_text(json.dumps(s) + "\n")
            return dict(final="", text="")
    def call(tool, element_token="", value=None, **k):
        if element_token:
            snapshot, i = element_token.split(":")
            if snapshot != window.snapshot: return dict(ok=False, ms=1, data={}, image=None, text="that token is out of date")
            t = window.things[int(i)]
            if value is not None: t["value"] = value
            else: pressed.append(t["label"] + ("@" + str(t["n"]) if "n" in t else "")); out = press(window, t); return out or dict(ok=True, ms=1, data={}, image=None, text="")
        elif tool in ("press_key", "hotkey"): pressed.append(k.get("key") or "+".join(k["keys"])); out = press(window, dict(label=pressed[-1], role="key")); return out or dict(ok=True, ms=1, data={}, image=None, text="")
        return dict(ok=True, ms=1, data={}, image=None, text="")
    one = pilot.TerpPilot(Fake(call=call), given or Brain(), lambda what, chosen: asked.append(what) or yes)
    one.touch = lambda *a, **k: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""
    if before: one.last, one.presses = before.one.last, before.one.presses
    if given: one.guest = Fake(now=None, risk=lambda *a: None, barred=lambda s: None)
    if hasattr(window, "tap"): window.press = lambda t: press(window, t)
    r = one.run(goal, window, turns, Fake(describe=lambda w: "", current=lambda: None), talk, after=after)
    return Fake(r=r, status=r["status"], say=r["say"], pressed=window.pressed if hasattr(window, "tap") else pressed, told=told, asked=asked, one=one)


click = lambda i, **more: dict(do="click", id=i, **more)
done = lambda *shows, say="Done.": dict(do="done", expect=[dict(shows=s) for s in shows], say=say)
gone = lambda text: dict(do="done", expect=[dict(gone=text)], say="Done.")


def orders(n=3, web=False):
    """Rows such as: Order 1 | 5 mats | Delete."""
    out = []
    for k in range(n):
        out += [thing("Text" if web else "ListItem", f"Order {k + 1}", 0, 30 * k), thing("Text" if web else "ListItem", f"{k + 5} mats", 120, 30 * k), thing("Button", "Delete", 400, 30 * k, n=k + 1 if not web else 100 + k)]
    return out


def lookalikes():
    w = Win(orders()).read(); names = checks.which(w)
    check("each Delete says what is beside it", [names[i] for i in (2, 5, 8)] == ['beside "Order 1, 5 mats"', 'beside "Order 2, 6 mats"', 'beside "Order 3, 7 mats"'], names)
    check("and the model reads that", '"which": "beside \\"Order 2, 6 mats\\""' in w.describe(), w.describe())
    check("names that are there once stay as they were", "which" not in Win([thing("Button", "Save")]).read().describe())
    p = Web(orders(web=True)).read(); check("on a page as well", '[101] button "Delete" (beside "Order 2, 6 mats")' in p.describe(), p.describe())
    posts = Web([x for k, who in enumerate(("Priya went hiking", "Ada baked bread")) for x in (thing("Text", who, 0, 200 * k, 500, 100), thing("Button", "Like", 0, 200 * k + 110, n=k + 50), thing("Button", "Share", 100, 200 * k + 110, n=k + 60))]).read()
    check("a button under a post belongs to that post, and not to the button next to it", checks.which(posts)[51] == 'beside "Ada baked bread"', checks.which(posts))
    cards = Web([x for k, who in enumerate(("Lamp", "Mat", "Vase")) for x in (thing("Text", who, 220 * k, 0, 200), thing("Text", f"{k + 2} euros", 220 * k, 40, 200), thing("Button", "Add to cart", 220 * k, 80, 200, n=k + 50))]).read()
    check("cards next to each other keep their own words", ["Lamp" in checks.which(cards)[50] or "2 euros" in checks.which(cards)[50], "3 euros" in checks.which(cards)[51]] == [True, True], checks.which(cards))
    panel = Win([thing("Pane", "All orders", 0, 0, 500, 200)] + orders()).read(); check("a panel around all of them is not what tells them apart", "All orders" not in str(checks.which(panel)), checks.which(panel))
    inside = Win([x for k in range(2) for x in (dict(role="DataItem", label=f"Row {k}"), dict(role="Button", label="Open", parent_index=2 * k))]).read()
    check("without places on the screen, the row it is in tells", checks.which(inside) == {1: 'beside "Row 0"', 3: 'beside "Row 1"'}, checks.which(inside))
    flat = Win([dict(role="Button", label="Open"), dict(role="Button", label="Open")]).read(); flat.order = [(None, "Ada"), (0, "Open"), (None, "Max"), (1, "Open")]
    check("and without rows either, what was read just before it", checks.which(flat) == {0: 'beside "Ada"', 1: 'beside "Max"'}, checks.which(flat))
    flat.order, flat.apart = [], (None,); check("with nothing to go by they are counted", checks.which(flat) == {0: "1 of 2", 1: "2 of 2"}, checks.which(flat))
    link = lambda v: thing("Hyperlink", "Lamp", value=v); check("two links to the same place are one thing", not checks.which(Win([link("/a"), link("/a")]).read()) and checks.which(Win([link("/a"), link("/b")]).read()))
    import time; big = Win([x for k in range(400) for x in (thing("ListItem", f"Order {k}", 0, 30 * k), thing("Button", "Delete" if k % 9 else "Open", 300, 30 * k))]).read(); t = time.process_time(); checks.which(big); t = time.process_time() - t
    check("a long window does not hold it up", t < .6, t)
    busy = Win([x for k in range(500) for x in (thing("ListItem", f"Order {k}", 0, 30 * k), thing("ListItem", f"Lamp {k % 12}", 100, 30 * k), thing("ListItem", f"Shelf {k % 90}", 200, 30 * k), thing("Button", f"Move {k % 40}", 300, 30 * k))]).read(); t = time.process_time(); checks.which(busy); t = time.process_time() - t
    check("nor does one full of repeated names", t < .8, t)


def or_ask():
    def drop(window, t): k = window.things.index(t); del window.things[k - 2:k + 1]
    r = go("delete order 2", Win(orders()), [click(5), gone("Order 2")], press=drop)
    check("his words say which one, so nothing extra is asked", r.status == "done" and r.pressed == ["Delete@2"], (r.r, r.pressed))
    check("and the question before the yes names it", r.asked == ['Delete, beside "Order 2, 6 mats"'], r.asked)
    r = go("delete order two's entry", Win(orders()), [click(5), gone("Order 2")], press=drop); check("a number said as a word counts", r.pressed == ["Delete@2"], r.r)
    for web in (False, True):
        r = go("delete the order", Web(orders(web=True)) if web else Win(orders()), [click(101 if web else 5), gone("Order 2")], press=drop)
        check(f"nothing says which one: it asks, and presses nothing{' (page)' * web}", r.status == "ask" and not r.pressed and not r.asked and all(f"Order {n}" in r.say for n in (1, 2, 3)), (r.r, r.pressed))
    r = go("the second one", Win(orders()), [click(5), gone("Order 2")], press=drop, talk=["delete the order", "assistant: " + r.say]); check("his answer settles it", r.pressed == ["Delete@2"], r.r)
    r = go("order 3", Win(orders()), [click(8), gone("Order 3")], press=drop, talk=["delete the order"]); check("by name as well", r.pressed == ["Delete@3"], r.r)
    r = go("delete order 2", Win(orders()), [click(8), gone("Order 2")], [click(5), gone("Order 2")], press=drop)
    check("the wrong row is caught before the click, and put right", r.status == "done" and r.pressed == ["Delete@2"] and "number 5" in r.told[1], (r.r, r.pressed, r.told[1:]))
    r = go("delete order 2", Win(orders()), [click(8)], press=drop); check("if it insists on the wrong row, he is asked", r.status == "ask" and not r.pressed, (r.r, r.pressed))
    r = go("delete all orders", Win(orders()), [click(2), dict(do="look")], [click(2), dict(do="look")], [click(2), gone("Order")], press=drop); check("all of them means all of them", len(r.pressed) == 3 and r.status == "done", (r.r, r.pressed))
    twice = lambda label: Win([thing("ListItem", "Top part", 0, 0), thing("Button", label, 200, 0, n=1), thing("ListItem", "Lower part", 0, 90), thing("Button", label, 200, 90, n=2)])
    more = lambda window, t: window.texts.append("Page 2")
    r = go("show me what comes after this page", twice("Next"), [click(1), done("Page 2")], press=more); check("Next above and below a list: no question", r.status == "done" and r.pressed == ["Next@1"], r.r)
    r = go("click the button that adds", twice("Add"), [click(1), done("Page 2")], press=more); check("but two different Adds are a question", r.status == "ask" and "Top part" in r.say, r.r)
    r = go("make a new order for a lamp", Win([thing("Edit", "Item", 0, 0, value=""), thing("Button", "Add", 200, 0, n=1), thing("Edit", "Note", 0, 90, value=""), thing("Button", "Add", 200, 90, n=2)]), [dict(do="set", id=0, value="Lamp"), click(1), done("Page 2")], press=more)
    check("the button beside the box it just filled in is the one", r.status == "done" and r.pressed == ["Add@1"], r.r)


def by_place():
    """ "The last one": a model miscounts in a long list, and once one is gone, another one is the last."""
    def files(names): return [x for k, name in enumerate(names) for x in (thing("ListItem", name, 0, 30 * k), thing("Button", "Delete", 400, 30 * k, n=name))]
    def drop(w, t): k = w.things.index(t); del w.things[k - 1:k + 1]
    names = [f"Invoice {n}" for n in range(1, 19)] + ["Scan 7", "Scan 17"]
    r = go("delete the last one", Win(files(names)), [click(37), gone("Scan 7")], [click(39), gone("Scan 17")], press=drop)
    check("the last one of twenty is counted by the program", r.pressed == ["Delete@Scan 17"] and r.status == "done" and "number 39" in r.told[0], (r.r, r.pressed, r.told[0][:200]))
    r = go("delete the last one", Win(files(names)), [click(39), gone("Invoice")], [click(37), gone("Scan 7")], press=drop)
    check("and once it is gone, the next last one stays", r.pressed == ["Delete@Scan 17"] and len(r.asked) == 1, (r.r, r.pressed, r.asked))
    r = go("delete Scan 7 and Scan 17", Win(files(names)), [click(37), dict(do="look")], [click(37), gone("Scan 17")], press=drop); check("two that he named both go", r.pressed == ["Delete@Scan 7", "Delete@Scan 17"], (r.r, r.pressed))
    for said, want in (("delete the fourth one", "Invoice 4"), ("delete the 2nd entry", "Invoice 2"), ("delete the top one", "Invoice 1"), ("remove the second to last one", "Scan 7"), ("delete the one below Scan 7", "Scan 17"), ("delete the entry right above invoice 12", "Invoice 11"), ("delete the one after invoice 1", "Invoice 2")):
        w = Win(files(names)).read(); found = [w.things[i]["n"] for i in checks.placed(w, said)]; check(f"{said}: {want}", found == [want], found)
    for said in ("delete invoice 4", "delete the last invoice from May", "delete the one below invoice 99", "delete the thirtieth one", "delete the one above invoice 1"):
        w = Win(files(names)).read(); found = [w.things[i]["n"] for i in checks.placed(w, said)]; check(f"{said}: not counted", not found or said.startswith("delete the last invoice"), found)
    grid = Win([thing("Button", "Delete", 100 * (k % 3), 30 * (k // 3), n=k) for k in range(9)]).read(); check("in a grid nobody can say which is the third", not checks.placed(grid, "delete the third one"))
    alike = ["Pine soap", "Pine soap refill", "Budget draft", "Old budget draft", "Rosa Lind", "Rosa Lindt"]; at = lambda name: 2 * alike.index(name) + 1
    for said, want in (("delete pine soap", "Pine soap"), ("delete the budget draft", "Budget draft"), ("delete old budget draft", "Old budget draft"), ("delete Rosa Lind", "Rosa Lind")):
        r = go(said, Win(files(alike)), [click(at(want)), gone("x")], press=drop); check(f"{said}: he said all of its name, so only the yes is asked", r.pressed[:1] == [f"Delete@{want}"] and r.asked[:1] == [f'Delete, beside "{want}"'], (r.r, r.pressed, r.asked))
    r = go("delete the pine one", Win(files(alike)), [click(1)], press=drop); check("half of a name that fits two is still a question", r.status == "ask" and not r.pressed, r.r)
    w = Win([dict(t, label="Follow") if t["role"] == "Button" else t for t in files(alike)]); r = go("follow Rosa Lind", w, [click(9)]); check("names that sound the same are a question where nothing else is asked", r.status == "ask" and not r.pressed, r.r)
    w = Win(files(alike)); read = w.read
    def titled(): read(); w.title = "My list"; w.order = [(None, "My list")] + w.order; [t.pop("frame", None) for t in w.rows.values()]; return w
    w.read = titled; w.read(); w.rows = {i: r for i, r in w.rows.items() if r["role"] == "Button"}; w.apart = (None,); check("the title of the window is not the name of the first one", "My list" not in checks.which(w)[1], checks.which(w))
    say = lambda w, t, extra=0: (drop(w, t), w.texts.append(f"Delete: {t['n']}"))
    r = go("delete Scan 7", Win(files(names)), [click(37), gone("Scan 7")], press=lambda w, t: say(w, t) and None); check("a line that names what was removed does not mean that it is still there", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
    r = go("delete Scan 7", Win(files(names)), [click(37), gone("Scan 7")], [dict(do="fail", say="It is still there.")], press=lambda w, t: w.texts.append("Delete: Scan 7")); check("and if the entry is still there, it is not gone", r.status == "fail", r.r)
    r = go("delete Scan 7", Win(files(names)), [click(37), gone("Invoice 3")], [dict(do="fail", say="x")], press=lambda w, t: say(w, t) and None); check("nor does it speak for another one", r.status == "fail" and "Scan 7" in r.told[1] and "is gone from the list" in r.told[1], (r.r, r.told[1:]))
    r = go("delete Scan 7", Win(files(names)), [click(37), done("19 files")], [gone("Scan 7")], press=lambda w, t: say(w, t) and None); check("it still counts when the first check was a wrong one", r.status == "done" and len(r.told) == 2, (r.r, r.told[1:]))


def he_changes_his_mind():
    drop = lambda w, t: w.things.__delitem__(slice(w.things.index(t) - 2, w.things.index(t) + 1))
    after = lambda *goals: dict(goals=list(goals), steps=[], waiting=[])
    r = go("no wait, order 3", Win(orders()), [click(8), gone("Order 3")], press=drop, after=after("delete order 2")); check("what he said last goes first", r.pressed == ["Delete@3"] and r.status == "done", (r.r, r.pressed))
    r = go("no wait, order 3", Win(orders()), [click(5)], [click(8), gone("Order 3")], press=drop, after=after("delete order 2")); check("the one from before is not a second fit", r.pressed == ["Delete@3"] and r.asked == ['Delete, beside "Order 3, 7 mats"'], (r.asked, r.pressed))
    r = go("not order 2, order 3", Win(orders()), [click(8), gone("Order 3")], press=drop, after=after("delete order 2")); check("nor is the one he says it is not", r.pressed == ["Delete@3"], (r.r, r.pressed))
    r = go("no, not that one", Win(orders()), [click(5)], press=drop, after=after("delete order 2")); check("he only says which one not: he is asked", r.status == "ask" and not r.pressed, (r.r, r.pressed))
    def form(): return Win([thing("ListItem", "Ada", 0, 0), thing("Edit", "Amount", 100, 0, value="3"), thing("Button", "Save", 200, 0, n=1), thing("ListItem", "Max", 0, 40), thing("Edit", "Amount", 100, 40, value="2"), thing("Button", "Save", 200, 40, n=2)])
    r = go("no wait, make it 5", form(), [dict(do="set", id=1, value="5"), click(2), done("Stored")], press=lambda w, t: w.texts.append("Stored"), after=after("change Ada's amount to 4")); check("a correction of something else leaves the name he gave before", r.pressed == ["Save@1"] and r.status == "done", (r.r, r.pressed))
    look, fail = dict(do="look"), dict(do="fail", say="I cannot tell."); checks.SOON, checks.LATE = .15, .3
    w = Win([thing("Button", "Send"), thing("Edit", "To", 0, 40, value="")]); a = go("send it to Ada", w, [click(0), look], [fail])
    r = go("no wait, to Max", w, [click(0), look], [fail], after=after("send it to Ada"), before=a); check("what may have gone out does not go out again after a correction", not r.pressed and not r.asked, (r.r, r.pressed))
    r = go("no wait, send it again", w, [click(0), look], [fail], after=after("send it to Ada"), before=a); check("unless he says so", r.pressed == ["Send"] and r.asked == ["Send"], (r.r, r.pressed))
    w = Win([thing("Button", "Send"), thing("Edit", "To", 0, 40, value="")]); sent = lambda w, t: w.things.append(thing("ListItem", f"Sent {len(w.things)}", 0, 900 + len(w.things)))
    a = go("send it to Ada", w, [click(0), done("Sent 2")], press=sent); r = go("no wait, to Max", w, [click(0), done("Sent 3")], press=sent, after=after("send it to Ada"), before=a); check("one that clearly went out does not hold up the next", a.pressed == ["Send"] and r.pressed == ["Send"] and r.asked == ["Send"] and r.status == "done", (a.r, r.r, r.pressed))


def everyday():
    """What people really ask for, on pages and in windows full of repeated names. A question that a person would not ask is counted."""
    ok = lambda w, t: w.things.append(thing("ListItem", "It worked", 0, 9000, n=999))
    def table(button, names, web=True, role="Button"):
        kind = "Text" if web else "ListItem"
        rows = [x for k, cells in enumerate(names) for x in [thing(kind, c, 160 * j, 30 * k, 150) for j, c in enumerate(cells)] + [thing(role, button, 700, 30 * k, n=100 + k, **(dict(value=f"/{k}") if role == "Hyperlink" else {}))]]
        return (Web if web else Win)(rows)
    def stack(button, texts, role="Button"): return Web([x for k, text in enumerate(texts) for x in (thing("Text", text, 0, 200 * k, 600, 100), thing(role, button, 0, 200 * k + 110, n=100 + k, **(dict(value=f"/{k}") if role == "Hyperlink" else {})))])
    def at(w, k): return 100 + k if hasattr(w, "tap") else [i for i, t in enumerate(w.things) if t.get("n") == 100 + k][0]
    people, mail = [("Ada Reed", "Leeds", "Editor"), ("Max Holm", "York", "Viewer"), ("Priya Nair", "Bath", "Editor"), ("Sam Okoro", "Hull", "Owner")], [("City Bank", "Your statement", "Mon"), ("Garden Shop", "20% off tools", "Mon"), ("Lena", "Dinner on Friday?", "Sun"), ("Vehicle insurance", "Renewal", "Sat")]
    posts = ["Priya: we walked up the hill today", "Max: does anybody have a spare bike?", "Lena: new recipe for lentil soup"]
    fine = [("change Ada's role to viewer", table("Edit", people), 0), ("edit Max Holm", table("Edit", people, False), 1), ("edit the person from Bath", table("Edit", people), 2), ("edit the last person", table("Edit", people), 3), ("change the owner's city", table("Edit", people, False), 3),
            ("open the article about bees", stack("Read more", ["Bees are back in town", "Rain on Sunday", "A new bridge"], "Hyperlink"), 0), ("read the weather story", stack("Read more", ["Bees are back", "Rain on Sunday", "A new bridge"], "Hyperlink"), 1), ("open the first article", stack("Read more", ["Bees", "Rain", "Bridge"], "Hyperlink"), 0),
            ("close the cookie message", stack("Close", ["We use cookies", "Join our newsletter"]), 0), ("get rid of the popup", stack("Close", ["Join our newsletter", "Chat with us"]), 0), ("look for garden chairs", stack("Search", ["Shop", "Help pages"]), 0), ("go to the next page", stack("Next", ["Results 1 to 10", "Page 1 of 7"]), 1),
            ("like Priya's post", stack("Like", posts), 0), ("like the one about the soup", stack("Like", posts), 2), ("reply to Max that he can have mine", stack("Reply", posts), 1), ("follow Lena", table("Follow", people + [("Lena Vogt", "Ely", "Viewer")]), 4),
            ("add the blue lamp to my cart", stack("Add to cart", ["Blue lamp, 20 euros", "Red lamp, 20 euros", "Blue mat, 9 euros"]), 0), ("put two mats in the basket", stack("Add to cart", ["Blue lamp, 20 euros", "Garden mat, 9 euros"]), 1), ("buy the cheapest one", stack("Buy now", ["Lamp, 20 euros", "Mat, 9 euros"]), 1),
            ("archive the mail from the bank", table("Archive", mail), 0), ("delete the garden shop mail", table("Delete", mail, False), 1), ("delete the mail about my car", table("Delete", mail), 3), ("answer Lena about dinner", table("Reply", mail), 2), ("archive the dinner invitation", table("Archive", mail), 2), ("delete all of these mails", table("Delete", mail), 0),
            ("turn on dark mode", table("Turn on", [("Dark mode",), ("Notifications",), ("Location",)], False), 0), ("switch off notifications", table("Change", [("Dark mode",), ("Notifications",), ("Location",)]), 1), ("play some music", table("Play", [("Night drive", "Kavi"), ("Slow rain", "Noor")]), 0), ("play slow rain", table("Play", [("Night drive", "Kavi"), ("Slow rain", "Noor")]), 1),
            ("show me the details of the second order", table("Details", [("Order 11", "Lamp"), ("Order 12", "Mat")]), 1), ("cancel order 12", table("Cancel order", [("Order 11", "Lamp"), ("Order 12", "Mat")]), 1), ("download the march invoice", table("Download", [("Invoice", "February"), ("Invoice", "March"), ("Invoice", "April")]), 1), ("download the newest invoice", table("Download", [("Invoice", "February"), ("Invoice", "March")]), 1),
            ("rename the notes file", table("Rename", [("notes.txt", "2 KB"), ("budget.xlsx", "9 KB")], False), 0), ("edit the tooth doctor appointment", table("Edit", [("Dentist", "9:00"), ("Team lunch", "12:00")]), 0), ("mark the milk as bought", table("Done", [("Milk",), ("Bread",), ("Eggs",)], False), 0), ("remove Sam from the group", table("Remove", people), 3), ("join the 3 o'clock meeting", table("Join", [("Stand-up", "9:00"), ("Review", "3:00")]), 1),
            ("connect to the home wifi", table("Connect", [("Home", "Secured"), ("Cafe", "Open")], False), 0), ("update the browser", table("Update", [("Chrome", "Browser"), ("Slack", "Chat")], False), 0)]
    unclear = [("edit the person", table("Edit", people), 1), ("delete the mail", table("Delete", mail), 1), ("like the post", stack("Like", posts), 1), ("add the lamp to my cart", stack("Add to cart", ["Blue lamp", "Red lamp", "Garden mat"]), 1), ("download the invoice", table("Download", [("Invoice", "February"), ("Invoice", "March")]), 1),
               ("remove the editor", table("Remove", people), 0), ("edit it", table("Edit", people, False), 2), ("reply", stack("Reply", posts), 0)]
    needless, other = [], []
    for goal, w, k in fine:
        r = go(goal, w, [click(at(w, k)), done("It worked")], press=ok)
        if r.status == "ask": needless.append(goal)
        elif len(r.pressed) != 1 or r.status != "done": other.append((goal, r.r, r.pressed))
    missed = [(goal, r.r["status"]) for goal, w, k in unclear if (r := go(goal, w, [click(at(w, k)), done("It worked")], press=ok)).status != "ask" and not r.asked]
    print(f"     asked without need in {len(needless)} of {len(fine)} everyday requests: {needless}. Did not ask in {len(missed)} of {len(unclear)} unclear ones: {missed}")
    check("few needless questions, and none of the clear requests fails", len(needless) <= len(fine) // 20 and not other, (needless, other))
    check("an unclear request is still a question", not missed, missed)


def still_the_one():
    save, wipe, note = thing("Button", "Save", 0, 0), thing("Button", "Delete account", 90, 0), thing("ListItem", "New message", 0, 50)
    saved = lambda window, t: window.texts.append("Saved" if t["label"] == "Save" else "Wiped")
    class Moves(Win):                       # something is put in front of everything between the model's look and the click
        def __init__(w, *a, when=2): super().__init__(*a); w.when = when
        def read(w):
            if w.reads + 1 == w.when: w.things.insert(0, dict(note))
            return super().read()
    r = go("save it", Moves([wipe, save]), [click(1, name="Save"), done("Saved")], press=saved); check("a row came in before the click: it follows the button", r.pressed == ["Save"] and r.status == "done", (r.r, r.pressed))
    r = go("delete the account", Moves([save, wipe]), [click(1), done("Wiped")], press=saved); check("he is asked about the button that is then pressed", r.asked == r.pressed == ["Delete account"], (r.asked, r.pressed))
    for when in (3, 4, 5):
        r = go("delete the account", Moves([save, wipe, thing("Button", "Send", 200, 0)], when=when), [click(1), done("Wiped")], [click(2), done("Wiped")], press=saved); check(f"nor does it matter when that happens ({when})", r.pressed == ["Delete account"] and set(r.asked) == {"Delete account"}, (r.asked, r.pressed))
    rows = orders(); r = go("delete order 2", Moves(rows), [click(5), gone("Order 2")], press=lambda w, t: w.things.__delitem__(slice(w.things.index(t) - 2, w.things.index(t) + 1))); check("one of several is followed by what is beside it", r.pressed == ["Delete@2"], (r.r, r.pressed))
    class Goes(Moves):                      # his row is gone, and another one with the same button has its number
        def read(w):
            if w.reads + 1 == w.when: del w.things[3:6]
            return Win.read(w)
    r = go("delete order 2", Goes(orders()), [click(5)], [dict(do="fail", say="It is gone.")]); check("the row is gone: the one that took its place is left alone", not r.pressed and not r.asked, (r.r, r.pressed))
    r = go("delete order 2", Goes(orders(2)), [click(5)], [dict(do="fail", say="It is gone.")]); check("also if only one is left of that name", not r.pressed and not r.asked, (r.r, r.pressed))
    r = go("save it", Win([save, wipe]), [click(1, name="Save")], [click(0, name="Save"), done("Saved")], press=saved); check("the right name with the wrong number is caught", r.pressed == ["Save"] and "which is number 0" in r.told[1], (r.r, r.pressed, r.told[1:]))
    r = go("do not save it", Win([thing("Button", "Don't save"), wipe]), [click(0, name="Save")], [dict(do="fail", say="No.")]); check("Save is not Don't save", not r.pressed, r.pressed)
    was = lambda label, *more: {0: ("Button", label, None), **{n + 1: ("Button", x, None) for n, x in enumerate(more)}}
    fine = [("Save", "Save (Ctrl+S)"), ("save", "Save"), ("Save order", "Save"), ("Add", "Add..."), ("the Send button", "Send"), ("Zoom in", "Zoom In")]
    wrong = [("Save", "Save as", "Save"), ("Subscribe", "Unsubscribe"), ("Allow", "Block"), ("Enable", "Disable"), ("Accept all", "Reject everything"), ("Mute", "Unmute")]
    seen = [(a, b) for a, b in fine if checks.misnamed(dict(id=0, name=a), was(b))], [x for x in wrong if not checks.misnamed(dict(id=0, name=x[0]), was(*x[1:]))]
    check("a name may be shortened, but not be another one", seen == ([], []), seen)
    r = go("save it", Win([dict(save, enabled=False), wipe]), [click(0)], [dict(do="fail", say="No.")]); check("a grey button is not pressed", not r.pressed and "disabled" in r.told[1], r.told[1:])
    r = go("open the inbox", Moves([thing("Button", "Inbox (3)", 0, 0)], when=99), [click(0), done("Saved")], press=lambda w, t: w.texts.append("Saved")); w = Win([thing("Button", "Inbox (4)")]).read()
    check("a count that moved on is still the same button", checks.follow(0, {0: ("Button", "Inbox (3)", None)}, w) == 0)
    try: moved = checks.follow(0, {0: ("ListItem", "Order 2", None)}, Win([thing("ListItem", "Order 3")]).read())
    except LookupError: moved = None
    check("but order 3 is not order 2", moved is None, moved)
    filled = Win([thing("Edit", "Ada", 0, 0, value="Ada"), save]).read(); check("a box named after what is in it is still that box", checks.follow(0, {0: ("Edit", "", None), 1: ("Button", "Save", None)}, filled) == 0)
    r = go("fill in the second box", Moves([thing("Edit", "", 0, 0, value="", n=1), thing("Edit", "", 0, 40, value="", n=2)]), [dict(do="set", id=1, value="hi")], [dict(do="fail", say="No.")]); check("a box without a name is not guessed at after something came in", not r.r["steps"] and "Look at it again" in r.told[1], (r.r, r.told[1:]))


def nothing_over_it():
    real, page.lies_over = page.lies_over, lambda hwnd, row: "Please wait" if row["label"] == "Save" else None
    try:
        r = go("save it", Win([thing("Button", "Save"), thing("Button", "Help", 90)]), [click(0), dict(do="look")], [dict(do="fail", say="A notice is in the way.")]); check("a button in an ordinary window that lies under something is not pressed, and it says what is in the way", not r.pressed and "Please wait" in r.told[1] and r.status == "fail", (r.r, r.told[1:]))
        r = go("open the help", Win([thing("Button", "Save"), thing("Button", "Help", 90)]), [click(1), dict(do="look")], [dict(do="fail", say="x")]); check("one that is free is", r.pressed == ["Help"], r.pressed)
    finally: page.lies_over = real
    check("a window that is not there keeps nothing back", page.lies_over(7, thing("Button", "Save")) is None)
    items = [thing("Button", "Buy", 100, 100, n=1), thing("Edit", "Search", 0, 0, n=2)]
    r = go("press buy", Web(items + [thing("ListItem", "lamp shade", 50, 90, 300, 60, n=3)]), [click(1)], [dict(do="fail", say="No.")]); check("a list lies over it: not pressed", not r.pressed and "lies over 'Buy'" in r.told[1], (r.pressed, r.told[1:]))
    r = go("press buy", Web([thing("ListItem", "Lamp, 5 euros", 50, 90, 300, 60, n=3)] + items), [click(1), done("Bought")], press=lambda w, t: w.things.append(thing("Text", "Bought", 0, 300, n=9))); check("the row it is in does not lie over it", r.pressed == ["Buy"], (r.r, r.pressed))
    r = go("press buy", Web(items + [thing("Text", "Nice lamp", 50, 60, n=3)]), [click(1), done("Bought")], press=lambda w, t: w.things.append(thing("Text", "Bought", 0, 300, n=9))); check("nothing does: pressed", r.pressed == ["Buy"] and r.status == "done", r.r)


def what_came_of_it():
    """The dangerous ones: whatever the model writes, a send, a purchase or a delete that may have worked goes out once."""
    checks.SOON, checks.LATE = .15, .3
    look, fail = dict(do="look"), dict(do="fail", say="I cannot tell.")
    desk = lambda: Win([thing("Edit", "Message", 0, 0, value=""), thing("Button", "Send", 0, 40), thing("Button", "Refresh", 90, 40), thing("Button", "Mute", 180, 40, selected=False), thing("ListItem", "Ada", 0, 90, selected=True)])
    site = lambda: Web([dict(t, n=k) for k, t in enumerate(desk().things)])
    for where, make in (("window", desk), ("page", site)):
        for name in ("Send", "Pay now", "Delete order", "Place order", "Add to cart", "Mute"):
            w = make(); i = 3 if name == "Mute" else 1; w.things[i]["label"] = name
            r = go("do it", w, *[[click(i), click(i), look]] * 6); check(f"{name} shows nothing, and is pressed once ({where})", r.pressed == [name] and len(r.asked) <= 1 and r.status != "done", (r.r, r.pressed, r.asked))
        r = go("send it", make(), [click(1), dict(do="set", id=0, value="again")], [click(2), look], [fail]); w = "again" in str(r.r["steps"])
        check(f"the steps behind a press that did nothing wait ({where})", not w and 'pressed "Send" and nothing changed' in r.told[1] and "steps after it did not run" in r.told[1], (r.r, r.told[1:]))
        r = go("reload it", make(), [click(2), look], [click(2), look], [click(2), look], [fail]); check(f"a harmless one may be tried once more, not for ever ({where})", r.pressed == ["Refresh"] * 2, r.pressed)
        late = lambda w, t: __import__("threading").Timer(.08, lambda: w.things.append(thing("ListItem", "Sent", 0, 130, n=99))).start()
        r = go("send it", make(), [click(1), done("Sent")], press=late); check(f"what comes a moment later counts ({where})", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
        n = [0]
        def item(w, t): n[0] += 1; w.things.append(thing("ListItem", f"Row {n[0]}", 0, 130 + 20 * n[0], n=99 + n[0]))
        r = go("send it two times", make(), [click(1), click(1), done("Row 2")], press=item); check(f"when it shows, the second one that he asked for goes out ({where})", r.pressed == ["Send"] * 2 and r.asked and r.status == "done", (r.r, r.pressed))
        r = go("I sent it?", make(), [click(1), dict(do="answer", say="It is sent.")], [fail]); check(f"it cannot say that it worked when nothing shows ({where})", r.status == "fail" and r.pressed == ["Send"], r.r)
    enter = dict(do="key", keys="enter")
    r = go("send it", desk(), [dict(do="set", id=0, value="hi"), enter, look], [click(1), look], [enter, look], [fail]); check("enter seemed to do nothing: the Send button is not pressed as well", r.pressed == ["enter"] and len(r.asked) == 1, (r.pressed, r.asked))
    r = go("send it", desk(), [click(1), look], [enter, look], [fail]); check("nor the other way round", r.pressed == ["Send"], r.pressed)
    lost = lambda w, t: dict(ok=False, ms=1, data={}, image=None, text="timed out")
    r = go("send it", desk(), *[[click(1), look]] * 4, press=lost); check("no answer from the driver is not a no: still once", r.pressed == ["Send"] and "I pressed \"Send\" once" in r.say, (r.r, r.pressed))
    r = go("send it", desk(), [click(1), look], [click(1), look], [fail], press=lambda w, t: dict(ok=False, ms=1, data=dict(effect="refused"), image=None, text="refused")); check("a press that the driver refused may be tried again", r.pressed == ["Send"] * 2, r.pressed)
    w = Web([thing("Button", "Send", 0, 0, n=1), thing("ListItem", "hint", 0, 0, 300, 90, n=2)])
    r = go("send it", w, [click(1), look], [click(1), look], [fail]); check("one that never got as far as the button does not count as pressed", not r.pressed and len(r.asked) == 2, (r.pressed, r.asked))
    r = go("take Ada", desk(), [click(4), dict(do="set", id=0, value="hi"), dict(do="done", expect=[dict(id=0, value="hi")], say="ok")]); check("a row that was selected already has nothing to show, and nothing waits for it", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
    r = go("write to them", desk(), [click(0), dict(do="set", id=0, value="hi"), dict(do="done", expect=[dict(id=0, value="hi")], say="ok")]); check("nor does a click into a box", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
    real, native.around, seen = native.around, lambda *a: tuple(seen), [1]
    try: r = go("copy it", Win([thing("Button", "Copy"), thing("Edit", "Note", 0, 40, value="")]), [click(0), dict(do="set", id=1, value="hi"), dict(do="done", expect=[dict(id=1, value="hi")], say="ok")], press=lambda w, t: seen.append(2))
    finally: native.around = real
    check("something copied or a window that opened counts as well", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
    import outside
    def agent(*steps):
        w = desk(); w.read(); return go("", w, given=(b := outside.Given(list(steps), {i: pilot.wording(r) for i, r in w.rows.items()}, None), setattr(b, "window", lambda: w))[0])
    r = agent(click(2), dict(do="set", id=0, value="hi")); check("another program is told that its press did nothing, and where its steps ended", r.status == "fail" and "nothing changed" in r.say and len(r.r["steps"]) == 1, r.r)
    r = agent(dict(do="set", id=0, value="hi"), click(2)); check("if that was its last step, the view tells", r.status == "answer" and len(r.r["steps"]) == 2, r.r)
    keys, note = dict(do="key", keys="ctrl+s"), lambda *more: Win([thing("Edit", "Note", 0, 0, value="milk"), *more]); say = dict(do="done", expect=[dict(id=0, value="milk")], say="Saved.")
    for name, step in (("Ctrl+S", keys), ("the Save menu", dict(do="menu", path=["File", "Save"]))):
        r = go("save it", note(), [step, say], [say]); check(f"{name} did not get there: it does not say that it is saved", r.status == "unproven" and "nothing shows that it was saved" in r.say and "Saved." not in r.say and "Save button or menu" in r.told[1], (r.r, r.told[1:]))
    r = go("save it", note(), [keys, say], [say], press=lambda w, t: dict(ok=False, ms=1, data=dict(effect="refused"), image=None, text="the window is not in front")); check("keys that the window refused are no save either", r.status == "unproven" and "not in front" in r.told[1], (r.r, r.told[1:]))
    kept = lambda w, t: w.texts.append("Saved at 9:41")
    r = go("save it", note(), [keys, done("Saved at")], press=kept); check("Ctrl+S that shows is a save", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
    r = go("save it", note(thing("Button", "Save", 0, 40)), [keys, say], [click(1), done("Saved at")], press=lambda w, t: kept(w, t) if t["label"] == "Save" else None); check("it takes the Save button instead", r.pressed[-1] == "Save" and r.status == "done", (r.r, r.pressed))
    r = go("copy it", note(), [dict(do="key", keys="ctrl+c"), dict(do="done", expect=[dict(id=0, value="milk")], say="ok")], [dict(do="fail", say="x")]); check("other keys are as quiet as before", not any("saved" in x for x in r.told[1:]), r.told[1:])
    class Stops(Win):
        def read(w):
            if w.reads > 3 and w.one: w.one[0].halted = True
            return super().read()
    w = Stops(desk().things); w.one = []; checks.LATE = 9; import threading, time; real = pilot.TerpPilot.press
    pilot.TerpPilot.press = lambda self, *a: (w.one.append(self), real(self, *a))[1]; t = time.perf_counter()
    try: r = go("send it", w, [click(1), look], [click(1), look])
    finally: pilot.TerpPilot.press = real
    check("stop also ends the waiting", r.status == "stopped" and time.perf_counter() - t < 2, (r.r, time.perf_counter() - t))


def too_much_to_list():
    many = lambda: [thing("Button", f"Product number {k} with quite a long name to fill the list", 0, 30 * k) for k in range(1200)] + [thing("Button", "Export report", 0, 40000)]
    saved = lambda w, t: w.things.append(thing("Text", "Exported", 0, 50000))
    for where, make in (("window", lambda: Win(many())), ("page", lambda: Web([dict(t, n=k) for k, t in enumerate(many())]))):
        r = go("export the report", make(), [click(1200, name="Export report"), done("Exported")], press=saved)
        check(f"the button he names is listed, however far down ({where})", "Export report" in r.told[0] and "are not listed here" in r.told[0] and len(r.told[0]) < 40000 and r.status == "done", (r.r, len(r.told[0])))
        r = go("make a file of it", make(), [dict(do="look", **{"for": "export"})], [click(1200), done("Exported")], press=saved)
        check(f"and the model can look for one ({where})", "Export report" not in r.told[0] and "Export report" in r.told[1] and r.status == "done", (r.r, len(r.told)))
    lines = [f"[{k}] button \"Thing {k}\"" for k in range(100)]
    check("a window that fits is listed as it is", pilot.fit(lines, 10 ** 6, "thing 99", "lines") is lines)
    cut = pilot.fit(lines, 600, "thing 99 please", "lines"); check("the order stays, and it says where some are left out", cut[0] == lines[0] and cut[-1] == lines[99] and "not listed" in cut[-2] and sum(map(len, cut)) <= 600, cut)
    check("words that fit everything do not push out the start", pilot.fit(lines, 600, "thing", "lines")[0] == lines[0])
    w, asked = Win([thing("Button", "Save")]), []
    class Hands:
        def call(self, tool, **k): asked.append(k); return dict(ok=True, ms=1, image=None, text="", data=dict(snapshot_id="s", truncated=True, window_title="T", app_name="x.exe", elements=[dict(thing("Button", "Save"), element_index=0)], tree_markdown='- [0] Button "Save"\n  - Text "Ada"'))
    real, native.options = native.options, lambda *a: {}
    try: w = pilot.Window(Hands(), 1, 7).read()
    finally: native.options = real
    check("the driver is asked for more than its usual 250 controls, and says when there was more", asked[0].get("max_elements", 0) > 1000 and w.cut and "more in this window" in w.describe() and w.order == [(0, "Save"), (None, "Ada")] and w.labels == ["Ada"], (asked, w.order, w.labels))


lookalikes(); or_ask(); by_place(); he_changes_his_mind(); everyday(); still_the_one(); nothing_over_it(); what_came_of_it(); too_much_to_list()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
