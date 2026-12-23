"""Drop-downs in web pages: the browser's own, and the ones that pages build themselves. A closed one shows no entries.

    python lab/drop_test.py        a pretend page. Nothing real is opened or pressed
"""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import page, pilot
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


class Many(list):
    Length = property(len)
    GetElement = list.__getitem__


class Fold:
    CurrentExpandCollapseState = property(lambda self: int(self.shop.open))
    def __init__(self, shop): self.shop = shop
    def Expand(self): self.shop.unfold()
    def Collapse(self): self.shop.open = False


class Shop(page.Page):
    """One drop-down. own: it is the browser's, so its entries are parts of it; otherwise they turn up elsewhere in the page. deaf: a press on an entry does nothing."""
    def __init__(self, names, shows, own=True, deaf=False, grey=(), typed=False):
        pilot.Window.__init__(self, None, 1, 8); self.tabs, self.url, self.title, self.app, self.doc = [], "https://shop.example/", "Shop", "chrome.exe", None
        self.names, self.shows_, self.own, self.deaf, self.grey, self.open, self.opened, self.pressed = names, shows, own, deaf, grey, False, 0, []
        fold = Fold(self)
        self.el = Fake(FindAllBuildCache=lambda *a: Many(self.entry(n) for n in names) if own and self.open else Many(),
                       GetCurrentPattern=lambda n: Fake(QueryInterface=lambda i: fold) if n == 10005 else typed and n == 10014)
        self.read()
    def unfold(self):
        self.open = True; self.opened += 1
    def entry(self, name):
        return Fake(CachedName=name, CachedIsEnabled=name not in self.grey, GetCurrentPattern=lambda n: Fake(QueryInterface=lambda i: Fake(Select=lambda: self.take(name))))
    def take(self, name):
        self.pressed.append(name)
        if not self.deaf: self.shows_ = name
        if not self.own: self.open = False
    def read(self):
        row = lambda i, role, label, el=None: dict(id=i, role=role, label=label, value="", plain=False, enabled=label not in self.grey, is_password=False, focused=False, selected=None, hint="", at=(0, i, 9, i + 1), web=True, el=el)
        self.body = [dict(row(3, "ComboBox", "Size", self.el), value=self.shows_)] + ([row(10 + n, "ListItem", x) for n, x in enumerate(self.names)] if self.open and not self.own else [])
        self.rows, self.options, self.labels, self.text = {r["id"]: r for r in self.body}, {}, [], ""; return self
    def value_of(self, r): return self.shows_
    def point(self, r): return 5, r["at"][1]
    def tap(self, x, y): self.take(self.names[y - 10])
    def try_(self, value):
        try: self.set(self.rows[3], value); return ""
        except pilot.Stop as e: return str(e)


def main():
    page.client = lambda: Fake(option=None, wanted=None)
    names = ["Small", "Large", "Extra large"]
    for own, kind in ((True, "the browser's own"), (False, "one that the page made")):
        s = Shop(names, "Small", own); said = s.try_("large"); check(f"a closed drop-down is opened, and the entry is chosen ({kind})", not said and s.shows_ == "Large" and s.pressed == ["Large"], (said, s.shows_))
        check(f"and it is closed afterwards ({kind})", not s.open)
        s = Shop(names, "Small", own); said = s.try_("Tiny"); check(f"what is not in it is not chosen, and the entries are told ({kind})", not s.pressed and "'Extra large'" in said and not s.open, said)
        s = Shop(names, "Small", own, deaf=True); said = s.try_("Large"); check(f"an entry that is not taken over is not called chosen ({kind})", "shows 'small'" in said, said)
        s = Shop(names, "Extra large", own, deaf=True); said = s.try_("Large"); check(f"also when the old one has the same word in it ({kind})", "shows 'extra large'" in said, said)
        s = Shop(names, "Small", own, grey=["Large"]); said = s.try_("Large"); check(f"a greyed out one is told ({kind})", not s.pressed and "greyed out" in said, said)
        s = Shop(["Red", "Red"], "Blue", own); said = s.try_("Red"); check(f"of two with one name none is taken ({kind})", not s.pressed and "2 times" in said, said)
    check("the model is told that a closed one can be set", "closed: set chooses" in Shop(names, "Small").describe())
    s = Shop(names, "Small", typed=True); s.tap = lambda *a: s.pressed.append("typing"); s.write = lambda text, many, r: setattr(s, "shows_", text); s.try_("Oslo"); check("a box that one can type into is typed into", s.pressed == ["typing"] and not s.opened, (s.pressed, s.opened))

    asked = []; one = pilot.TerpPilot(None, None, lambda what, chosen: asked.append(what)); s = Shop(["Rename", "Delete"], "Actions"); one.goal = one.spoken = "delete it"; one.last, one.presses, one.steps, one.waited = None, [], [], 0.0
    try: one.act(dict(do="set", id=3, value="Delete"), s)
    except PermissionError: pass
    check("an entry that deletes asks first, and the question says which", asked == ['Choose "Delete" in Size'] and not s.pressed, (asked, s.pressed))
    check("one that does no harm does not ask", one.risk(dict(do="set", id=3, value="Rename"), s) is None)


main()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
