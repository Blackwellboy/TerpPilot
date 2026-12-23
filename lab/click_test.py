"""Around a click: which of several lookalikes is meant, and is it still the right one.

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


def go(goal, window, *answers, press=lambda window, row: None, yes=True, talk=(), turns=8):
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
        elif tool in ("press_key", "hotkey"): pressed.append(k.get("key") or "+".join(k["keys"])); press(window, dict(label=pressed[-1], role="key"))
        return dict(ok=True, ms=1, data={}, image=None, text="")
    one = pilot.TerpPilot(Fake(call=call), Brain(), lambda what, chosen: asked.append(what) or yes)
    one.touch = lambda *a, **k: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""
    if hasattr(window, "tap"): window.press = lambda t: press(window, t)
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
    flat.order = []; check("with nothing to go by they are counted", checks.which(flat) == {0: "1 of 2", 1: "2 of 2"}, checks.which(flat))
    link = lambda v: thing("Hyperlink", "Lamp", value=v); check("two links to the same place are one thing", not checks.which(Win([link("/a"), link("/a")]).read()) and checks.which(Win([link("/a"), link("/b")]).read()))
    import time; big = Win([x for k in range(400) for x in (thing("ListItem", f"Order {k}", 0, 30 * k), thing("Button", "Delete" if k % 9 else "Open", 300, 30 * k))]).read(); t = time.perf_counter(); checks.which(big); t = time.perf_counter() - t
    check("a long window does not hold it up", t < .3, t)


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
    items = [thing("Button", "Buy", 100, 100, n=1), thing("Edit", "Search", 0, 0, n=2)]
    r = go("press buy", Web(items + [thing("ListItem", "lamp shade", 50, 90, 300, 60, n=3)]), [click(1)], [dict(do="fail", say="No.")]); check("a list lies over it: not pressed", not r.pressed and "lies over 'Buy'" in r.told[1], (r.pressed, r.told[1:]))
    r = go("press buy", Web([thing("ListItem", "Lamp, 5 euros", 50, 90, 300, 60, n=3)] + items), [click(1), done("Bought")], press=lambda w, t: w.things.append(thing("Text", "Bought", 0, 300, n=9))); check("the row it is in does not lie over it", r.pressed == ["Buy"], (r.r, r.pressed))
    r = go("press buy", Web(items + [thing("Text", "Nice lamp", 50, 60, n=3)]), [click(1), done("Bought")], press=lambda w, t: w.things.append(thing("Text", "Bought", 0, 300, n=9))); check("nothing does: pressed", r.pressed == ["Buy"] and r.status == "done", r.r)


lookalikes(); or_ask(); still_the_one(); nothing_over_it()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
