"""Several buttons that say the same: is the right one pressed, and does the question say which one it is? Pretend windows and a pretend model. Nothing real is opened or pressed.

    python lab/oneof_test.py
"""
from here import ROOT
import json, sys
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import page, pilot                                                  # page first, as in app.py
import oneof, native
real, good = native.u, []
native.u = type("User", (), dict(__getattr__=lambda me, n: (lambda h: True) if n in ("IsWindow", "IsWindowVisible") else getattr(real, n)))()        # the pretend windows are there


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
        pilot.Window.__init__(self, None, 1, 8); self.things, self.url, self.title, self.app, self.pressed, self.pushed, self.tabs, self.typed = things, url, "Shop", "chrome.exe", [], lambda t: None, [], []
    def steady(self):
        self.body = [dict(dict(id=t.get("n", n + 1), value="", plain=False, enabled=True, is_password=False, focused=False, selected=None, hint="", web=True, el=None), **{k: v for k, v in t.items() if k != "frame"},
                          at=(t["frame"]["x"], t["frame"]["y"], t["frame"]["x"] + t["frame"]["w"], t["frame"]["y"] + t["frame"]["h"])) for n, t in enumerate(self.things)]
        self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; self.options, self.snapshot, self.blind = {}, True, False
        self.labels = [r["label"] for r in self.body if r["role"] == "Text"]; self.text = "\n".join(r["label"] + "\n" + str(r["value"]) for r in self.body)
        return self
    read = once = steady
    def named(self, r): return r["label"]
    def reach(self, r): return self.point(r)
    def whose(self, id, alone=True): return self.around(id)[0]
    def around(self, id): return "", False
    def point(self, r): a = r["at"]; return (a[0] + a[2]) // 2, (a[1] + a[3]) // 2
    def tap(self, x, y, win=None):
        t = next(t for t in reversed(self.things) if t["role"] != "Text" and t["frame"]["x"] <= x <= t["frame"]["x"] + t["frame"]["w"] and t["frame"]["y"] <= y <= t["frame"]["y"] + t["frame"]["h"])
        self.pressed.append(t["label"]); self.pushed(t)
    def value_of(self, r): return next((t.get("value") or "" for t in self.things if t["label"] == r["label"]), "")


def go(goal, window, *answers, given=None, press=lambda window, row: None, yes=True, talk=(), turns=8):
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
    one = pilot.TerpPilot(Fake(call=call), given or Brain(), lambda what, chosen: asked.append(what + "".join(f", {x}" for x in chosen or [])) or yes)
    one.touch = lambda *a, **k: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""
    if given: one.guest = Fake(now=None, risk=lambda *a: None, barred=lambda s: None)
    if hasattr(window, "tap"): window.pushed = lambda t: press(window, t)
    r = one.run(goal, window, turns, Fake(describe=lambda w: "", current=lambda: None), talk)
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
    w = Win(orders()).read(); names = oneof.which(w)
    check("each Delete says what is beside it", [names[i] for i in (2, 5, 8)] == ['beside "Order 1, 5 mats"', 'beside "Order 2, 6 mats"', 'beside "Order 3, 7 mats"'], names)
    check("and the model reads that", '"which":"beside \\"Order 2, 6 mats\\""' in w.describe(), w.describe())
    check("names that are there once stay as they were", "which" not in Win([thing("Button", "Save")]).read().describe())
    p = Web(orders(web=True)).read(); check("on a page as well", '[101] button "Delete" (beside "Order 2, 6 mats")' in p.describe(), p.describe())
    posts = Web([x for k, who in enumerate(("Priya went hiking", "Ada baked bread")) for x in (thing("Text", who, 0, 200 * k, 500, 100), thing("Button", "Like", 0, 200 * k + 110, n=k + 50), thing("Button", "Share", 100, 200 * k + 110, n=k + 60))]).read()
    check("a button under a post belongs to that post, and not to the button next to it", oneof.which(posts)[51] == 'beside "Ada baked bread"', oneof.which(posts))
    cards = Web([x for k, who in enumerate(("Lamp", "Mat", "Vase")) for x in (thing("Text", who, 220 * k, 0, 200), thing("Text", f"{k + 2} euros", 220 * k, 40, 200), thing("Button", "Add to cart", 220 * k, 80, 200, n=k + 50))]).read()
    check("cards next to each other keep their own words", ["Lamp" in oneof.which(cards)[50] or "2 euros" in oneof.which(cards)[50], "3 euros" in oneof.which(cards)[51]] == [True, True], oneof.which(cards))
    panel = Win([thing("Pane", "All orders", 0, 0, 500, 200)] + orders()).read(); check("a panel around all of them is not what tells them apart", "All orders" not in str(oneof.which(panel)), oneof.which(panel))
    inside = Win([x for k in range(2) for x in (dict(role="DataItem", label=f"Row {k}"), dict(role="Button", label="Open", parent_index=2 * k))]).read()
    check("without places on the screen, the row it is in tells", oneof.which(inside) == {1: 'beside "Row 0"', 3: 'beside "Row 1"'}, oneof.which(inside))
    flat = Win([dict(role="Button", label="Open"), dict(role="Button", label="Open")]).read(); flat.order = [(None, "Ada"), (0, "Open"), (None, "Max"), (1, "Open")]
    check("and without rows either, what was read just before it", oneof.which(flat) == {0: 'beside "Ada"', 1: 'beside "Max"'}, oneof.which(flat))
    flat.order, flat.twins_told = [], (None,); check("with nothing to go by they are counted", oneof.which(flat) == {0: "1 of 2", 1: "2 of 2"}, oneof.which(flat))
    link = lambda v: thing("Hyperlink", "Lamp", value=v); check("two links to the same place are one thing", not oneof.which(Win([link("/a"), link("/a")]).read()) and oneof.which(Win([link("/a"), link("/b")]).read()))
    import time; big = Win([x for k in range(400) for x in (thing("ListItem", f"Order {k}", 0, 30 * k), thing("Button", "Delete" if k % 9 else "Open", 300, 30 * k))]).read(); t = time.process_time(); oneof.which(big); t = time.process_time() - t
    check("a long window does not hold it up", t < .6, t)
    busy = Win([x for k in range(500) for x in (thing("ListItem", f"Order {k}", 0, 30 * k), thing("ListItem", f"Lamp {k % 12}", 100, 30 * k), thing("ListItem", f"Shelf {k % 90}", 200, 30 * k), thing("Button", f"Move {k % 40}", 300, 30 * k))]).read(); t = time.process_time(); oneof.which(busy); t = time.process_time() - t
    check("nor does one full of repeated names", t < .8, t)


def or_ask():
    def drop(window, t): k = window.things.index(t); del window.things[k - 2:k + 1]
    r = go("delete order 2", Win(orders()), [click(5), gone("Order 2")], press=drop)
    check("his words say which one, so nothing extra is asked", r.status == "done" and r.pressed == ["Delete@2"], (r.r, r.pressed))
    check("and the question before the yes names it", r.asked == ['Delete, Order 2, 6 mats'], r.asked)
    r = go("delete order two's entry", Win(orders()), [click(5), gone("Order 2")], press=drop); check("a number said as a word counts", r.pressed == ["Delete@2"], r.r)
    for web in (False, True):
        r = go("delete the order", Web(orders(web=True)) if web else Win(orders()), [click(101 if web else 5), gone("Order 2")], press=drop)
        check(f"nothing says which one: it asks, and presses nothing{' (page)' * web}", r.status == "ask" and not r.pressed and not r.asked and all(f"Order {n}" in r.say for n in (1, 2, 3)), (r.r, r.pressed))
    r = go("the second one", Win(orders()), [click(5), gone("Order 2")], press=drop, talk=["user: delete the order", "assistant: " + r.say]); check("his answer settles it", r.pressed == ["Delete@2"], r.r)
    r = go("order 3", Win(orders()), [click(8), gone("Order 3")], press=drop, talk=["user: delete the order"]); check("by name as well", r.pressed == ["Delete@3"], r.r)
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


def cards():
    """A shop, and mails whose sender stands over the subject: the nearest text is the price or the subject, and he says the name."""
    goods, shop = [("Blue mug", 8.5), ("White mug", 7.5), ("Beeswax candle", 12), ("Wool blanket", 49), ("Watering can", 18), ("Tea towel", 6)], [thing("Text", "Hearth & Shelf", 20, 0), thing("Text", "Sort by", 20, 40)]
    for k, (name, price) in enumerate(goods):
        x, y = 20 + 260 * (k % 4), 90 + 200 * (k // 4)
        shop += [thing("Text", name, x, y, 120, 24), thing("Text", f"€{price:.2f}", x, y + 42, 50), thing("Button", "Add to cart", x, y + 80, 90, 24, n=100 + k), thing("Button", "Save for later", x, y + 108, 110, 24, n=200 + k)]
    names = [("Pine soap", 0), ("Pine soap refill", 1), ("Pine cleaner", 2)]; plain = [thing("Text", "My list", 20, 0, 400), thing("Text", "Some entries", 20, 40, 400)] + [x for name, k in names for x in (thing("Text", name, 20, 90 + 40 * k), thing("Button", "Edit", 200, 90 + 40 * k, 50, 24, n=400 + k))]
    r = go("edit pine soap", Web(plain), [click(400), dict(do="look")], [dict(do="done", say="Done.")]); check("the heading over a short list is no part of its first entry", oneof.which(Web(plain).read())[400] == 'beside "Pine soap"' and len(r.pressed) == 1 and "do you mean" not in r.say, (r.r, r.pressed))
    names = oneof.which(Web(shop).read())
    check("a card is called by its name", names[102] == 'beside "Beeswax candle, €12.00"' and "Wool blanket" in names[203] and "Sort by" not in names[100], names)
    for said, i in (("Put a white mug in the cart.", 101), ("save the wool blanket for later", 203), ("Put the tea towel in the cart", 105)):
        r = go(said, Web(shop), [click(i), dict(do="look")], [dict(do="done", say="Done.")]); check(f"{said!r}: no question", len(r.pressed) == 1 and not r.asked and r.status != "ask" and "do you mean" not in r.say, (r.r, r.pressed, r.told[1:]))
    r = go("save the wool blanket for later", Web(shop), [click(202), dict(do="look")], [click(203), dict(do="look")], [dict(do="done", say="Done.")]); check("and the wrong card is still noticed", len(r.pressed) == 1 and "fit number 203 better" in r.told[1], (r.r, r.pressed, r.told[1:]))
    r = go("put one in the cart", Web(shop), [click(101)]); check("no name at all is still a question", not r.pressed and "Which" in r.say, (r.r, r.pressed))
    mails, inbox = [("Jonas Weber", "Minutes of the garden meeting"), ("Amira Said", "Keys for the community room"), ("Town library", "Your book is due"), ("Amir Said", "Bicycle parade")], [thing("Text", "Inbox", 20, 10, 100, 30)]
    for k, (who, what) in enumerate(mails):
        inbox += [thing("Text", who, 32, 70 + 120 * k), thing("Text", what, 32, 104 + 120 * k, 200), thing("Button", "Star", 32, 140 + 120 * k, 50, 24, n=300 + k)]
    r = go("Star the message from Amira.", Web(inbox), [click(301), dict(do="look")], [dict(do="done", say="Done.")]); check("a mail is known by its sender", len(r.pressed) == 1 and "do you mean" not in r.say, (r.r, r.pressed))


def by_place():
    """ "The last one": a model miscounts in a long list, and once one is gone, another one is the last."""
    def files(names): return [x for k, name in enumerate(names) for x in (thing("ListItem", name, 0, 30 * k), thing("Button", "Delete", 400, 30 * k, n=name))]
    def drop(w, t): k = w.things.index(t); del w.things[k - 1:k + 1]
    r = go("lösch die letzte", Win(files(["One", "Two", "Three"])), [click(5), gone("Three")], press=drop); check("a place said in another language is no reason to ask", r.pressed == ["Delete@Three"] and r.status == "done", (r.r, r.pressed))
    names = [f"Invoice {n}" for n in range(1, 19)] + ["Scan 7", "Scan 17"]
    r = go("delete the last one", Win(files(names)), [click(37), gone("Scan 7")], [click(39), gone("Scan 17")], press=drop)
    check("the last one of twenty is counted by the program", r.pressed == ["Delete@Scan 17"] and r.status == "done" and "number 39" in r.told[0], (r.r, r.pressed, r.told[0][:200]))
    r = go("delete the last one", Win(files(names)), [click(39), gone("Invoice")], [click(37), gone("Scan 7")], press=drop)
    check("and once it is gone, the next last one stays", r.pressed == ["Delete@Scan 17"] and len(r.asked) == 1, (r.r, r.pressed, r.asked))
    r = go("delete Scan 7 and Scan 17", Win(files(names)), [click(37), dict(do="look")], [click(37), gone("Scan 17")], press=drop); check("two that he named both go", r.pressed == ["Delete@Scan 7", "Delete@Scan 17"], (r.r, r.pressed))
    for said, want in (("delete the fourth one", "Invoice 4"), ("delete the 2nd entry", "Invoice 2"), ("delete the top one", "Invoice 1"), ("remove the second to last one", "Scan 7"), ("delete the one below Scan 7", "Scan 17"), ("delete the entry right above invoice 12", "Invoice 11"), ("delete the one after invoice 1", "Invoice 2")):
        w = Win(files(names)).read(); found = [w.things[i]["n"] for i in oneof.placed(w, said)]; check(f"{said}: {want}", found == [want], found)
    for said in ("delete invoice 4", "delete the last invoice from May", "delete the one below invoice 99", "delete the thirtieth one", "delete the one above invoice 1"):
        w = Win(files(names)).read(); found = [w.things[i]["n"] for i in oneof.placed(w, said)]; check(f"{said}: not counted", not found or said.startswith("delete the last invoice"), found)
    grid = Win([thing("Button", "Delete", 100 * (k % 3), 30 * (k // 3), n=k) for k in range(9)]).read(); check("in a grid nobody can say which is the third", not oneof.placed(grid, "delete the third one"))
    near = ["Pine soap", "Pine soap refill", "Budget draft", "Old budget draft", "Rosa Lind", "Rosa Lindt"]; at = lambda name: 2 * near.index(name) + 1
    for said, want in (("delete pine soap", "Pine soap"), ("delete the budget draft", "Budget draft"), ("delete old budget draft", "Old budget draft"), ("delete Rosa Lind", "Rosa Lind")):
        r = go(said, Win(files(near)), [click(at(want)), gone("x")], press=drop); check(f"{said}: he said all of its name, so only the yes is asked", r.pressed[:1] == [f"Delete@{want}"] and r.asked[:1] == [f'Delete, {want}'], (r.r, r.pressed, r.asked))
    r = go("delete the pine one", Win(files(near)), [click(1)], press=drop); check("half of a name that fits two is still a question", r.status == "ask" and not r.pressed, r.r)
    w = Win([dict(t, label="Follow") if t["role"] == "Button" else t for t in files(near)]); r = go("follow Rosa Lind", w, [click(9)]); check("names that sound the same are a question where nothing else is asked", r.status == "ask" and not r.pressed, r.r)
    w = Win(files(near)); read = w.read
    def titled(): read(); w.title = "My list"; w.order = [(None, "My list")] + w.order; [t.pop("frame", None) for t in w.rows.values()]; return w
    w.read = titled; w.read(); w.rows = {i: r for i, r in w.rows.items() if r["role"] == "Button"}; w.twins_told = (None,); check("the title of the window is not the name of the first one", "My list" not in oneof.which(w)[1], oneof.which(w))
    say = lambda w, t, extra=0: (drop(w, t), w.texts.append(f"Delete: {t['n']}"))
    r = go("delete Scan 7", Win(files(names)), [click(37), gone("Scan 7")], press=lambda w, t: say(w, t) and None); check("a line that names what was removed does not mean that it is still there", r.status == "done" and len(r.told) == 1, (r.r, r.told[1:]))
    r = go("delete Scan 7", Win(files(names)), [click(37), gone("Scan 7")], [dict(do="fail", say="It is still there.")], press=lambda w, t: w.texts.append("Delete: Scan 7")); check("and if the entry is still there, it is not gone", r.status == "fail", r.r)
    r = go("delete Scan 7", Win(files(names)), [click(37), gone("Invoice 3")], [dict(do="fail", say="x")], press=lambda w, t: say(w, t) and None); check("nor does it speak for another one", r.status == "fail" and "Scan 7" in r.told[1] and "is gone from the list" in r.told[1], (r.r, r.told[1:]))
    r = go("delete Scan 7", Win(files(names)), [click(37), done("19 files")], [gone("Scan 7")], press=lambda w, t: say(w, t) and None); check("it still counts when the first check was a wrong one", r.status == "done" and len(r.told) == 2, (r.r, r.told[1:]))


def what_comes_up():
    """ "Really delete it?" on a page has a Delete of its own, while the list behind it still shows all of its own."""
    def press(w, t):
        if t["n"] == 500: del w.things[-2:]; del w.things[3:6]
        else: w.things += [thing("Text", "Really delete it?", 100, 900, 300), thing("Button", "Delete", 100, 940, n=500)]
    r = go("delete order 2", Web(orders(web=True)), [click(101), dict(do="look")], [click(500), gone("Order 2")], press=press)
    check("the question that comes up on a page is part of the same thing", len(r.pressed) == 2 and len(r.asked) == 2 and r.status == "done", (r.r, r.pressed, r.asked, r.told[1:]))
    r = go("delete order 2", Web(orders(web=True)), [click(101), click(102), gone("Order 2")], [dict(do="fail", say="x")], press=lambda w, t: w.things.__delitem__(slice(w.things.index(t) - 2, w.things.index(t) + 1)))
    check("another entry is not", len(r.pressed) == 1 and len(r.asked) == 1 and "asked for one only" in r.told[1], (r.r, r.pressed, r.asked))
    both = lambda w, t: w.things.__delitem__(slice(w.things.index(t) - 2, w.things.index(t) + 1))
    r = go("delete order 1 and order 2", Win(orders()), [click(2), click(5), gone("Order 2")], press=both); check("two in one answer: the second is found again after the numbers moved", r.pressed == ["Delete@1", "Delete@2"], (r.r, r.pressed, r.told[1:]))


def he_changes_his_mind():
    drop = lambda w, t: w.things.__delitem__(slice(w.things.index(t) - 2, w.things.index(t) + 1))
    r = go("no wait, order 3", Win(orders()), [click(8), gone("Order 3")], press=drop, talk=["user: delete order 2"]); check("what he said last goes first", r.pressed == ["Delete@3"] and r.status == "done", (r.r, r.pressed))
    r = go("no wait, order 3", Win(orders()), [click(5)], [click(8), gone("Order 3")], press=drop, talk=["user: delete order 2"]); check("the one from before is not a second fit", r.pressed == ["Delete@3"] and r.asked == ['Delete, Order 3, 7 mats'], (r.asked, r.pressed))
    r = go("not order 2, order 3", Win(orders()), [click(8), gone("Order 3")], press=drop, talk=["user: delete order 2"]); check("nor is the one he says it is not", r.pressed == ["Delete@3"], (r.r, r.pressed))
    r = go("no, not that one", Win(orders()), [click(5)], press=drop, talk=["user: delete order 2"]); check("he only says which one not: he is asked", r.status == "ask" and not r.pressed, (r.r, r.pressed))
    def form(): return Win([thing("ListItem", "Ada", 0, 0), thing("Edit", "Amount", 100, 0, value="3"), thing("Button", "Save", 200, 0, n=1), thing("ListItem", "Max", 0, 40), thing("Edit", "Amount", 100, 40, value="2"), thing("Button", "Save", 200, 40, n=2)])
    r = go("no wait, make it 5", form(), [dict(do="set", id=1, value="5"), click(2), done("Stored")], press=lambda w, t: w.texts.append("Stored"), talk=["user: change Ada's amount to 4"]); check("a correction of something else leaves the name he gave before", r.pressed == ["Save@1"] and r.status == "done", (r.r, r.pressed))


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


if __name__ == "__main__":
    for f in (lookalikes, cards, or_ask, by_place, what_comes_up, he_changes_his_mind, everyday):
        try:
            f()
        except Exception as e:
            import traceback
            check(f.__name__, False, traceback.format_exc()[-600:])
    print(f"{sum(good)} of {len(good)}")
    sys.exit(not all(good))
