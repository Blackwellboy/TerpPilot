"""Going through long lists and talks, on lists that exist only in here: with rows of any height, that load more, that are slow, or that listen to nothing but the wheel.
The same in a real window needs an Electron.

    python lab/far_test.py
"""
import random, sys, time
from pathlib import Path
from types import SimpleNamespace as N
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import page
from pilot import Stop
good = bad = 0
TEXT, LINE = 50020, 50007


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class List:
    """Draws only the rows near those that can be seen, lag seconds after it was moved. rows: (words, height)."""
    left, up, wide, tall = 300, 100, 600, 700

    def __init__(self, rows, asks=True, ahead=0, lag=0, more=None, id=1, top=0, stays=True):
        self.rows, self.asks, self.ahead, self.lag, self.more, self.id, self.stays = list(rows), asks, ahead, lag, more, id, stays       # stays: what he sees stays where it is when more is put on top
        self.top, self.drawn, self.at, self.moves, self.lowest, self.dead = min(top, self.most), None, 0, 0, 0, False
        self.lowest = self.top

    @property
    def high(self): return sum(h for _, h in self.rows)
    @property
    def most(self): return max(0, self.high - self.tall)

    def to(self, top):
        if self.dead: return
        self.drawn, self.at, self.moves = self.shown(), time.perf_counter() + self.lag, self.moves + 1
        self.top = max(0, min(self.most, top)); self.lowest = max(self.lowest, self.top)
        if self.top < 1 and self.more and (new := self.more.pop(0)):
            self.rows[:0] = new; self.top += sum(h for _, h in new) * self.stays

    def shown(self):
        if self.drawn is not None and time.perf_counter() < self.at: return self.drawn
        out, y = [], self.up - self.top
        for text, h in self.rows:
            if y + h > self.up - self.ahead and y < self.up + self.tall + self.ahead:
                out += [(LINE, "", (self.left, y, self.left + self.wide, y + h)), (TEXT, text, (self.left + 9, y + 4, self.left + 200, y + 24))]
            y += h
        return out

    # what Windows is asked for
    CurrentAriaRole = "list"
    @property
    def CurrentBoundingRectangle(self): return N(left=self.left, top=self.up, right=self.left + self.wide, bottom=self.up + self.tall)
    def GetRuntimeId(self): return (self.id,)
    def FindAllBuildCache(self, _, rule, cache):
        got = [N(CachedControlType=k, CachedName=n, CachedBoundingRectangle=N(left=b[0], top=round(b[1]), right=b[2], bottom=round(b[3]))) for k, n, b in self.shown()
               if rule is page.client().kinds or b[3] > self.up and b[1] < self.up + self.tall]
        return N(Length=len(got), GetElement=got.__getitem__)
    @property
    def CurrentVerticalViewSize(self): return 100 * self.tall / max(self.tall, self.high)
    @property
    def CurrentVerticalScrollPercent(self): return 100 * self.top / max(1, self.most)
    def BuildUpdatedCache(self, _): return N(GetCachedPropertyValue=lambda n, x={page.DEEP: self.CurrentVerticalScrollPercent, page.SHARE: self.CurrentVerticalViewSize}: x[n])
    def SetScrollPercent(self, _, to): self.to(to / 100 * self.most)


class Wheel(page.Lift):
    def wheel(self, far, wait=2): self.part.to(self.part.top - far)


def lift(list_, window, check=lambda: None):
    box = (list_.left, list_.up, list_.left + list_.wide, list_.up + list_.tall)
    return Wheel(N(inside=lambda p: box, scroller=lambda p: list_ if list_.asks else None, doc=None, at=dict(window_id=window), title="", url=""), list_, check)


def search(list_, words, window, talk=False, wait=60, more=0, check=lambda: None):
    """As Page.find does it. Gives the words found, and every row that came by."""
    l = lift(list_, window, check); came = set()
    for rows in l.all(talk, time.perf_counter() + wait, more, talk):
        came |= {r["label"] for r in rows if r["label"]}
        if hit := next((r["label"] for r in rows if words in r["label"]), None): return hit, came, l
    l.back(); return None, came, l


rnd = random.Random(4); rows = lambda n, high=lambda: 58: [(f"line {i + 1} of the talk", high()) for i in range(n)]
odd = lambda: rnd.choice((24, 40, 58, 90, 180, 400))
for n, (name, make) in enumerate(dict(same=lambda **k: List(rows(150), top=1e9, **k), odd=lambda **k: List(rows(150, odd), top=1e9, **k)).items()):
    for asks in (True, False):
        for ahead, lag in ((0, .03), (180, 0), (2500, .03)):
            w, l = (n, asks, ahead, lag), make(asks=asks, ahead=ahead, lag=lag); was = l.top
            hit, came, x = search(l, "nowhere", w, talk=asks); time.sleep(lag); some = len(came)
            check(f"every row comes by, and it stands where it was: {name} heights, {'asked' if asks else 'by wheel'}, {ahead} points read ahead, {lag} s late", not hit and some == 150 and abs(l.top - was) < 3, (some, l.moves, was, l.top, x.far))
l = List(rows(400), ahead=180, top=1e9); search(l, "nowhere", "steps", True); check("in long steps", l.moves < 31, l.moves)
l = List(rows(60), ahead=9e9, top=1e9); hit, came, _ = search(l, "line 3 ", "whole", True); check("what is there already needs no journey", hit and l.moves == 0, (hit, l.moves))
l = List(rows(60), ahead=9e9); hit, came, x = search(l, "nowhere", "plain"); check("nor does it take one to say that something is not on a page that is all there", not hit and len(came) == 60 and l.moves == 0 and not x.far, (len(came), l.moves, x.far))

# remembered
l = List(rows(400), top=1e9, ahead=180); search(l, "nowhere", "again", True); l.moves = 0
hit, _, _ = search(l, "line 33 ", "again", True); check("a second question about the same talk finds it without looking", hit and l.moves == 0, (hit, l.moves))
hit, _, x = search(l, "also nowhere", "again", True); check("and knows at once what is not there", not hit and l.moves == 0 and not x.far, (l.moves, x.far))
l.rows.append(("a new line", 58)); l.top = l.most; hit, _, _ = search(l, "a new line", "again", True); check("a line that is new is there as well", hit, hit)
l.rows[:] = [(t.replace("talk", "other one"), h) for t, h in l.rows]; hit, _, _ = search(l, "line 33 ", "again", True); check("another talk in the same place is not taken for the old one", hit and "other" in hit and l.moves > 5, (hit, l.moves))
l = List(rows(400), top=1e9, ahead=180); search(l, "nowhere", "old", True); next(iter(page.Known.of("old").trails.values())).when -= 301; l.moves = 0
search(l, "nowhere", "old", True); check("after five minutes it looks again", l.moves > 5, l.moves)

class Window(page.Page):
    fox = False
    """The real Page.find, over lists that exist only in here."""
    def __init__(self, id, *lists, talk=False): self.at, self.title, self.url, self.doc, self.lists, self.is_talk = dict(window_id=id), "", "", None, lists, talk
    def steady(self, **_): self.body = [r for l in self.lists for r in lift(l, "eyes").rows if l.up <= r["at"][1] and r["at"][3] <= l.up + l.tall]; return self
    read = steady
    def parts(self, turned=False): return list(self.lists)
    def inside(self, l): return l.left, l.up, l.left + l.wide, l.up + l.tall
    def scroller(self, l): return l if l.asks else None
    def talk(self, l): return self.is_talk
    def told_of(self, *_): return False


def find(id, words, *lists, talk=False, **more):
    p = Window(id, *lists, talk=talk); hit = p.find(words, **more); return hit and hit["label"], p.far
real, page.Lift = page.Lift, Wheel
for asks in (True, False):
    for name, change in dict(added=lambda l: l.rows.insert(200, ("the parrot", 58)), renamed=lambda l: l.rows.__setitem__(200, ("the parrot", 58)), at_the_end=lambda l: l.rows.append(("the parrot", 58))).items():
        l = List(rows(300), asks=asks, ahead=180); first = find(("new", asks, name), "the parrot", l); change(l); hit = find(("new", asks, name), "the parrot", l)
        check(f"a name that is new since the last search is found: {name}, {'asked' if asks else 'by wheel'}", first == (None, "") and hit[0] == "the parrot", (first, hit))
l = List([(f"line {i} of the talk" + " with pizza" * (i in (50, 200)), 58) for i in range(300)], top=1e9, ahead=180); find("gone", "nowhere", l, talk=True); l.rows[200] = ("message deleted", 58)
hit = find("gone", "pizza", l, talk=True); check("the newest one was deleted meanwhile: the one before it is found", hit[0] == "line 50 of the talk with pizza", hit)
l.rows[50] = ("message deleted", 58); l.top = l.most; hit = find("gone", "pizza", l, talk=True); check("and none any more", hit == (None, "") and abs(l.top - l.most) < 3, (hit, l.top, l.most))
l = List(rows(100), top=1e9, ahead=100); find("late", "nowhere", l, talk=True); l.rows[:0] = [(f"late {i} of the talk", 58) for i in range(50)]; l.top = l.most
hit = find("late", "late 3 of", l, talk=True); check("older messages that came only after its start had been reached are found", hit[0] == "late 3 of the talk", hit)
class Late(List):
    """Its last row turns out to be higher a moment after it is drawn."""
    def to(self, top):
        self.rows[-1] = (self.rows[-1][0], 58 + 50 * (self.top > self.most - 200)); super().to(top); self.due = time.perf_counter() + .03
    def __getattribute__(self, n):
        if n == "CurrentVerticalViewSize" and time.perf_counter() > getattr(self, "due", 9e9) and self.top > self.most - 200: self.rows[-1] = (self.rows[-1][0], 108)
        return super().__getattribute__(n)
l = Late(rows(100), top=1e9, ahead=100); l.rows[-1] = (l.rows[-1][0], 108); l.top = l.most; hit = find("grows", "nowhere", l, talk=True); time.sleep(.1); l.CurrentVerticalViewSize; check("back at the very end, also when the last row grows as it is drawn", hit[0] is None and abs(l.top - l.most) < 3, (hit, l.top, l.most))
class Ticker(List):
    """Never the same twice, and mostly empty."""
    def shown(self): return [(TEXT, f"{time.perf_counter():.2f} o'clock", (self.left + 9, self.up + 4, self.left + 200, self.up + 24))]
l = Ticker(rows(100)); t = time.perf_counter(); find("ticker", "nowhere", l, wait=1); took = time.perf_counter() - t; check("a clock that never stands still does not hold it up for ever", took < 30, took)
page.Lift = real

# a talk that loads more, and one that never ends
older = lambda k: [(f"older {k} number {i} here", 58) for i in range(50)]
for stays in (True, False):
    l = List(rows(100), top=1e9, more=[older(1), older(2), older(3)], stays=stays, ahead=100); hit, came, x = search(l, "nowhere", ("more", stays), True)
    check(f"a talk that loads more at its top is read to its start, stays: {stays}", len(came) == 250 and abs(l.top - l.most) < 3 and not x.far, (len(came), l.top, l.most, x.far))
class Endless(list):
    def pop(self, _): self.n = getattr(self, "n", 0) + 1; return older(self.n)
    def __bool__(self): return True
l = List(rows(100), top=1e9, more=Endless(), ahead=100, lag=.01); t = time.perf_counter(); hit, came, x = search(l, "nowhere", "endless", True, wait=1); took = time.perf_counter() - t
check("one without an end is left when the time is up, says how far it got, and stands where it was", not hit and took < 2 and "older" in x.far and "goes on from there" in x.far and abs(l.top - l.most) < 3, (took, x.far, l.top, l.most))
far = l.more.n; hit, came, x = search(l, f"older {far + 3} number 7 ", "endless", True, wait=3); check("the next search goes on from there", hit and l.more.n < far + 6, (hit, far, l.more.n))
l = List(rows(1000), top=1e9, lag=.05); hit, came, x = search(l, "nowhere", "nearly", True, wait=1, more=60); check("a little longer when that brings it to the end", len(came) == 1000 and not x.far, (len(came), x.far))

l = List(rows(100)); hit, came, x = search(l, "nowhere", "later"); was = x.longer(); l.rows += older(1); check("a list that loaded more after its end had been reached is gone on with", not was and x.longer() and search(l, "older 1 number 49 ", "later")[0], was)

# what it leaves alone
l = List(rows(400), top=6000, ahead=100); hit, came, x = search(l, "nowhere", "unread", True); check("new messages further down in a talk are not brought into view, and that is said", l.lowest <= 6000 and abs(l.top - 6000) < 3 and "mark them as read" in x.far and "line 1 of the talk" in came, (l.lowest, l.top, x.far))
l = List(rows(400), top=6000); hit, came, x = search(l, "nowhere", "both"); check("in any other list both ways are gone", len(came) == 400 and abs(l.top - 6000) < 3 and not x.far, (len(came), l.top, x.far))
l = List(rows(400), top=6000); l.dead = True; hit, came, x = search(l, "nowhere", "dead", wait=1); check("a list that does not move any more is not called empty", x.far, x.far)
turn, Wheel.wheel = Wheel.wheel, lambda self, far, wait=2: setattr(self, "stuck", True)
l = List(rows(400), asks=False); hit, came, x = search(l, "nowhere", "ctrl"); check("nor one that the wheel cannot turn because he holds ctrl", x.far and l.moves == 0, x.far); Wheel.wheel = turn

# stop
for asks in (True, False):
    l = List(rows(4000), top=1e9, asks=asks, lag=.02); stop = time.perf_counter() + .5
    def halted():
        if time.perf_counter() > stop: raise Stop("stopped")
    one = lift(l, ("stop", asks), halted)
    try: list(one.all(True, time.perf_counter() + 9, 0, True)); check("stopped", False)
    except Stop: one.leave(); took = time.perf_counter() - stop; check(f"stop ends it at once, and it goes back, {'asked' if asks else 'by wheel'}", took < .1 and abs(l.top - l.most) < 60, (took, l.top, l.most))
print(f"{good}/{good + bad}"); sys.exit(bad > 0)
