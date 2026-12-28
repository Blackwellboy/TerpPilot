"""Where a press on a page goes: made-up pages of boxes in boxes, whose real owner of every pixel is known. No browser, no window, nothing is pressed.

    python lab/pressing_test.py             the hard layouts, and 3000 pages by chance
    python lab/pressing_test.py 20000 7     so many pages, from another start
"""
from here import LAB, ROOT
import collections, random, sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page
from pilot import Stop
good = bad = 0
SEEN = (0, 100, 1000, 800)                              # the page on the screen. Above it are the tabs and the address
KINDS = dict(Document=(50030, 15), Hyperlink=(50005, 30), Button=(50000, 43), CheckBox=(50002, 44), Text=(50020, 41), Group=(50026, 20), Image=(50006, 40), ComboBox=(50003, 46), Edit=(50004, 42))


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Box:
    """One thing on the page, as UI Automation and the older interface show it. parts: where it really is, when that is less than its whole box."""
    scroll = 0

    def __init__(self, role, name="", at=SEEN, *kids, parts=None, stuck=False, stays=False, to=""):
        self.to, self.role, self.name, self.box, self.kids, self.parts, self.stuck, self.stays, self.up = to, role, name, at, kids, parts or [at], stuck, stays, None
        for k in kids: k.up = self

    def all(self): return [self] + [x for k in self.kids for x in k.all()]
    def top(self): return self.up.top() if self.up else self
    def fixed(self): return self.stuck or bool(self.up and self.up.fixed())
    def moved(self, b): d = 0 if self.fixed() or not self.up else self.top().scroll; return b[0], b[1] - d, b[2], b[3] - d
    def has(self, x, y): return any(l <= x < r and t <= y < b for l, t, r, b in map(self.moved, self.parts))
    at = property(lambda s: s.moved(s.box))
    # UI Automation
    CurrentBoundingRectangle = property(lambda s: Fake(**dict(zip(("left", "top", "right", "bottom"), s.at))))
    CurrentControlType = property(lambda s: KINDS[s.role][0])
    CurrentName, CurrentIsOffscreen = property(lambda s: s.name), False
    CurrentVerticalViewSize = property(lambda s: 100 * 700 / 2100)
    CurrentVerticalScrollPercent = property(lambda s: s.scroll / 14)
    def GetCurrentPattern(self, n): return None if n == 10017 and self.stays else self
    def QueryInterface(self, _): return self
    def SetScrollPercent(self, _, to): self.scroll = 14 * to
    def ScrollIntoView(self):
        root, (_, t, _, b) = self.top(), self.at
        if not self.fixed(): root.scroll = max(0, min(1400, root.scroll + (t - 100 if t < 100 else max(0, b - 800))))
    def RangeFromChild(self, el): return Fake(GetBoundingRectangles=lambda: [n for l, t, r, b in map(el.moved, el.parts) for n in (l, t, r - l, b - t)])
    # the older interface
    def accHitTest(self, x, y):
        if not (SEEN[0] <= x < SEEN[2] and SEEN[1] <= y < SEEN[3]): return None
        return next((n for n in reversed(self.all()) if n is not self and n.has(x, y)), None) or 0      # what is written later lies on top. 0: only the page itself
    def accLocation(self, _): l, t, r, b = self.at; return l, t, r - l, b - t
    def accRole(self, _): return KINDS[self.role][1]
    def accName(self, _): return self.name
    def accValue(self, _): return self.to
    accParent = property(lambda s: s.up)


class Sight(page.Page):
    """The real Page over such a page."""
    known_page = property(lambda s: Fake(view=1))
    def __init__(self, doc):
        self.at, self.doc, self.url, self.tabs, self.painted, self.moves = dict(window_id=1, pid=1), doc, "https://example.com", (), {}, 0
        self.body = [dict(id=n, role=b.role, label=b.name, value=b.to, at=b.at, web=True, el=b, enabled=True, focused=False, selected=None, hint="") for n, b in enumerate(doc.all()[1:], 1)]
        self.rows = {r["id"]: r for r in self.body}
    def guess(self, x, y): return self.doc
    def loading(self): return False
    def hover(self, *a): self.moves += 1


page.client = lambda: Fake(RawViewWalker=Fake(GetParentElement=lambda b: b.up))
page.knobs.clear_view = lambda *a: False
page.native.zoom = lambda *a: 1
page.time = Fake(sleep=lambda s: None, perf_counter=page.time.perf_counter)


def press(doc, target):
    """What gets the press that is meant for the target: a thing, None for the bare page, "outside", or why it was not pressed."""
    try:
        x, y = Sight(doc).reach(next(r for r in Sight(doc).body if r["el"] is target))
    except Stop as e:
        return str(e)
    hit = doc.accHitTest(x, y)
    if hit is None: return "outside"
    while hit and hit.role in ("Text", "Image"): hit = hit.up       # words and pictures hand it on to what they stand in
    return hit or None


def layouts():
    B, page_ = Box, lambda *kids, scroll=0: (lambda d: setattr(d, "scroll", scroll) or d)(Box("Document", "Shop", SEEN, *kids))
    def on(name, want, target, *others, **k):
        got = press(page_(*others, **k), target)
        check(name, got is target if want == "pressed" else isinstance(got, str) and got != "outside", got if isinstance(got, str) or not got else (got.role, got.name))
    save = B("Button", "Save for later", (150, 220, 350, 280)); card = B("Hyperlink", "Red shoes", (100, 200, 400, 300), save)
    on("a card that is a link, with a button in its middle: the link is pressed beside the button", "pressed", card, card)
    on("and the button in it on the button", "pressed", save, card)
    chat = B("Button", "Chat with us", (200, 230, 300, 270), stuck=True); tile = B("Hyperlink", "Blue shoes", (100, 200, 400, 300))
    on("a small button that floats over the middle of a larger link", "pressed", tile, tile, chat)
    ad = B("Group", "", (200, 230, 300, 270), B("Text", "New: gift cards", (205, 235, 295, 265)), stuck=True)
    on("a small box with words that floats there", "pressed", tile, tile, ad)
    small = B("Button", "Next", (500, 400, 530, 430)); over = B("Button", "Buy now", (490, 390, 540, 440), stuck=True)
    on("another button over the whole of a small one is no decoration of it: nothing is pressed if the page cannot move", "stopped", small, small, over)
    far = B("Button", "Next", (500, 800, 530, 830)); on("and if it can, the small one is brought out from under it", "pressed", far, far, over, scroll=400)
    tick = B("CheckBox", "I agree", (500, 400, 513, 413))
    paint = B("Group", "", (498, 398, 515, 415)); got = press(page_(tick, paint), tick); check("the drawn part of a tick box may lie over it", got is paint, got)
    link = B("Hyperlink", "Delete", (100, 200, 400, 300))
    for rim in (0, 2, 8):
        lid = B("Button", "Archive all", (100 + rim, 200 + rim, 400 - rim, 300 - rim), stuck=True); got = press(page_(link, lid), link)
        check(f"another button over all of a link but {rim} points around it: nothing is pressed, and it says what lies there", isinstance(got, str) and "'Archive all'" in got, got)
    plain = B("Group", "", (106, 206, 394, 294), stuck=True); on("nor through a thing without a name", "stopped", link, link, plain)
    far = B("Hyperlink", "Delete", (100, 900, 400, 1000)); lid = B("Button", "Chat", (102, 702, 398, 798), stuck=True); on("where the page can move, it is brought out from under it", "pressed", far, far, lid, scroll=200)
    twin = B("Hyperlink", "News", (110, 210, 390, 290)); outer = B("Hyperlink", "News", (100, 200, 400, 300), twin)
    got = press(page_(outer), outer); check("the same link twice, one in the other: the inner one is as good", got is twin, got)
    for name, to, want in (("to the same address", "https://example.com/red", True), ("to another address", "https://example.com/blue", False), ("that stays on the page", "https://example.com#", False)):
        under = B("Hyperlink", "Red shoes", (110, 210, 290, 240), to="https://example.com#" if to.endswith("#") else "https://example.com/red"); above = B("Hyperlink", "Red shoes, 49 euros", (100, 200, 300, 250), to=to)
        got = press(page_(under, above), under); check(f"a link of another name over the whole of a link, {name}: {'as good' if want else 'not pressed'}", got is above if want else isinstance(got, str) and got != "outside", got)
    box = B("Edit", "City", (110, 210, 290, 240)); combo = B("ComboBox", "City", (100, 200, 330, 250), box, B("Button", "Open", (295, 210, 325, 240)))
    got = press(page_(combo), combo); check("a list with a box in it takes the press in the box", got is box, got)
    text = lambda: B("Text", "Words before the link and words after it", (100, 200, 700, 240))
    link = B("Hyperlink", "the terms of sale", (100, 200, 700, 240), parts=[(600, 200, 700, 220), (100, 220, 160, 240)])
    on("a link over two lines", "pressed", link, text(), link)
    link = B("Hyperlink", "the terms of sale", (100, 200, 700, 240), parts=[(600, 200, 700, 220), (100, 220, 160, 240)]); link.RangeFromChild = None
    d = page_(link); d.RangeFromChild = lambda el: Fake(GetBoundingRectangles=lambda: ()); got = press(d, link); check("on a bare page, when the browser does not tell its lines", got is link, got)
    link = B("Hyperlink", "the terms of sale and return", (100, 200, 700, 260), parts=[(600, 200, 700, 220), (100, 220, 700, 240), (100, 240, 160, 260)], stays=True)
    on("a link whose first line is above the edge of the page", "pressed", link, link, scroll=115)
    foot = B("Group", "", (0, 740, 1000, 800), stuck=True); row = B("Hyperlink", "Order 17", (100, 690, 900, 890)); on("a line under a bar at the foot of the page, cut by the edge", "pressed", row, row, foot)
    head = B("Group", "", (0, 100, 1000, 240), stuck=True); row = B("Hyperlink", "Order 18", (100, 300, 900, 520)); on("a line under a bar at the head, cut by the edge", "pressed", row, row, head, scroll=290)
    gone = B("Button", "Pay", (100, 300, 200, 340), stays=True); on("something wholly above the page that cannot be brought in: no press on the tabs there", "stopped", gone, gone, scroll=600)
    cut = B("Button", "Pay", (100, 300, 200, 340), stays=True); on("two points of it still show", "pressed", cut, cut, scroll=238)
    one = B("Button", "Pixel", (100, 300, 101, 301)); on("one point large", "pressed", one, one)
    area = B("Hyperlink", "Norway", (100, 200, 400, 500), parts=[(100, 200, 180, 500), (180, 420, 400, 500)]); on("a corner-shaped part of a picture with links", "pressed", area, B("Image", "Map", (50, 150, 600, 600)), area)
    veil = B("Group", "", SEEN, B("Text", "The price has changed", (400, 400, 600, 440)), stuck=True); buy = B("Button", "Buy", (100, 200, 200, 240)); on("a clear layer over the whole page", "stopped", buy, buy, veil)


def scene(rnd):
    """Links, cards with buttons in them, links over two lines, bars at the edges and small things that float."""
    spot = lambda w, h, l=0, t=100, r=1000, b=2200: (lambda x, y: (x, y, x + w, y + h))(rnd.randint(l, max(l, r - w)), rnd.randint(t, max(t, b - h)))
    kids, n = [], iter(range(1, 999))
    for top in range(110, 2100, 170):
        for left in rnd.sample((20, 350, 680), rnd.randint(1, 3)):
            kind = rnd.random(); at = left, top, left + rnd.randint(20, 300), top + rnd.randint(14, 160); wide, high = at[2] - at[0], at[3] - at[1]
            if kind < .45:                              # a card
                own = [Box("Button", f"Button {next(n)}", spot(rnd.randint(9, max(10, wide * 2 // 3)), rnd.randint(9, max(10, high * 2 // 3)), *at)) for _ in range(rnd.randint(0, 2))] if wide > 40 and high > 40 else []
                kids.append(Box(rnd.choice(("Hyperlink", "Group")), f"Card {next(n)}", at, Box("Text", "words", spot(wide // 2 + 1, high // 2 + 1, *at)), *own))
            elif kind < .7 and wide > 60:               # over two lines
                cut = rnd.randint(at[0] + 20, at[2] - 20); end = rnd.randint(at[0] + 15, cut)
                kids += [Box("Text", "a whole paragraph", (at[0], top, at[2], top + 40)), Box("Hyperlink", f"Link {next(n)}", (at[0], top, at[2], top + 40), parts=[(cut, top, at[2], top + 20), (at[0], top + 20, end, top + 40)])]
            else:
                kids.append(Box("Button", f"Button {next(n)}", at, stays=rnd.random() < .1))
    if rnd.random() < .5: kids.append(Box("Group", "", (0, 100, 1000, 100 + rnd.randint(30, 120)), stuck=True))
    if rnd.random() < .5: kids.append(Box("Group", "", (0, 800 - rnd.randint(30, 120), 1000, 800), stuck=True))
    for _ in range(rnd.randint(0, 3)): kids.append(Box(rnd.choice(("Button", "Hyperlink", "Group")), f"Float {next(n)}", spot(rnd.randint(20, 200), rnd.randint(20, 80), b=800), stuck=True))
    doc = Box("Document", "Page", SEEN, *kids); doc.scroll = rnd.randint(0, 1400)
    return doc


def chance(many, start):
    rnd, came = random.Random(start), collections.Counter()
    for _ in range(many):
        doc = scene(rnd)
        there = [b for b in doc.all() if b.role in ("Hyperlink", "Button") and b.at[1] < 800 and b.at[3] > 100]       # what is listed: some of it is in view
        if not there: continue
        target = rnd.choice(there); was = doc.scroll
        pixels = any(owner(doc, target, x, y) for x in range(int(target.at[0]) + 1, int(target.at[2]), 3) for y in range(max(100, int(target.at[1]) + 1), min(800, int(target.at[3])), 3))
        got = press(doc, target); doc.scroll = was
        came["right" if got is target else "outside the page" if got == "outside" else ("stopped, but some of it was free" if pixels else "stopped, all of it covered") if isinstance(got, str)
             else "another control" if got and got.role in ("Hyperlink", "Button") else "something that is no control"] += 1
    wrong = came["another control"] + came["outside the page"]
    print("    ", dict(came.most_common()))
    return wrong, came


def owner(doc, target, x, y):
    hit = doc.accHitTest(x, y)
    while hit and hit.role in ("Text", "Image"): hit = hit.up
    return hit is target


if __name__ == "__main__":
    layouts()
    many, start = (int(x) for x in (sys.argv[1:] + ["3000", "1"][len(sys.argv) - 1:])[:2])
    wrong, came = chance(many, start)
    check(f"{many} pages by chance: no press goes to another control or outside the page", not wrong, f"{wrong} did")
    print(f"{good} passed, {bad} failed")
    sys.exit(bool(bad))
