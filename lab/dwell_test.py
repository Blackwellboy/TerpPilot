"""A resting mouse that clicks by itself: his words, made-up ways of a pointer, and what is never pressed.

    python lab/dwell_test.py            touches nothing: the pointer, the windows and the buttons are made up
"""
from here import LAB, ROOT, SCRATCH
import ctypes, math, random, sys, threading, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, dwell, gaming, host as hosting, privacy, undo
from pc import Trouble
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


PAGE = (1, 11)
button = lambda name="Save", at=(80, 80, 160, 120), window=PAGE: window + ((42, 7), 50000, at, name)


def walk(points, look=lambda at, t: button(), hold=1.5, k=1.0, rest=None, start=100.0):
    """Fifty looks a second. points: where it is at a time, or None when it is over. Gives when it clicked, and where."""
    r, out, n = rest or dwell.Rest(hold), [], 0
    r.k = k
    while (at := points(n * .02)) is not None:
        if r.feed(start + n * .02, at, lambda p: look(p, n * .02)):
            out.append((round(n * .02, 2), at)); r.leave(at)
        n += 1
    return out


def sums():
    still = lambda t: (100, 100) if t < 10 else None
    got = walk(still); check("a pointer that lies there clicks once, and never again", len(got) == 1 and 1.5 <= got[0][0] <= 1.75, got)
    got = walk(still, hold=3); check("after as long as he said", len(got) == 1 and 3 <= got[0][0] <= 3.25, got)
    dice = random.Random(4); shake = lambda t: (100 + dice.randint(-9, 9), 100 + dice.randint(-9, 9)) if t < 8 else None
    check("a hand that trembles clicks once as well", len(walk(shake)) == 1)
    wave = lambda t: (100 + 9 * math.sin(30 * t), 100) if t < 8 else None; check("  a steady tremor too", len(walk(wave)) == 1)
    wide = lambda t: (100 + 18 * math.sin(30 * t), 100) if t < 8 else None
    check("shaking wider than that is no rest", not walk(wide)); check("  but on a monitor at 200 percent it is the same hand", len(walk(wide, k=2)) == 1)
    check("a slow drift is no rest", not walk(lambda t: (100 + 20 * t, 100) if t < 10 else None))
    check("passing by, with short stops, clicks nothing", not walk(lambda t: (100 + 200 * int(t), 100) if t < 8 else None))
    seen = []; walk(lambda t: (100 + 400 * t, 100) if t < 3 else None, lambda at, t: seen.append(at) or button()); check("  and what it passes is not even looked at", not seen, len(seen))
    spike = lambda t: None if t > 8 else (900, 900) if 3 < t < 3.05 else (100, 100); check("one wrong reading of the tracker is no leaving", len(walk(spike)) == 1, walk(spike))
    edge = lambda t: None if t > 8 else (100, 100) if t < 3 else (122, 100); check("a small slip after the click is none either", len(walk(edge)) == 1)
    again = lambda t: None if t > 9 else (100, 100) if t < 3 or t > 4 else (300, 300); check("really gone and back again: a second click", len(walk(again)) == 2, walk(again))
    r = dwell.Rest(); walk(lambda t: (100, 100) if t < 1.2 else None, rest=r); got = walk(lambda t: (100, 100) if t < .5 else None, rest=r, start=160.0); check("a minute that nobody saw does not count as rest", not got, got)

    # what lies there changes
    late = lambda at, t: button("Pay now" if t > 1.2 else "Save"); got = walk(still, late); check("the button says something else: the rest starts over", len(got) == 1 and got[0][0] >= 2.7, got)
    slid = lambda at, t: button(at=(80, 80 - 30 * (t > 1.2), 160, 120)); got = walk(still, slid); check("  the same when it moved", len(got) == 1 and got[0][0] >= 2.7, got)
    other = lambda at, t: PAGE + ((42, 7 + (t > 1.2)), 50000, (80, 80, 160, 120), "Save"); got = walk(still, other); check("  or when it is another one of the same name", len(got) == 1 and got[0][0] >= 2.7, got)
    last = lambda at, t: button("Pay now" if t > 1.57 else "Save"); got = walk(still, last); check("  also in the last moment", got and got[0][0] >= 3, got)
    check("one that never keeps still is never pressed", not walk(still, lambda at, t: button(f"{t:.1f} seconds")))
    pop = lambda at, t: button("Allow", window=(2, 22) if t > 1.2 else PAGE); check("another window comes up under it: no click before the pointer has left", not walk(still, pop))
    away = lambda t: None if t > 9 else (100, 100) if t < 3 or t > 4 else (300, 300); check("  and then as usual", len(walk(away, pop)) == 1, walk(away, pop))
    check("where nothing may be pressed there is no click", not walk(still, lambda at, t: None))
    gone = lambda at, t: None if t < 1 else button(); check("  and what was under our own window does not get one when that goes away", not walk(still, gone))


class Hand:
    barred = False

    def __init__(self): self.at, self.there, self.done, self.down, self.his, self.works = (100, 100), button(), [], False, False, True
    def where(self): return self.at
    def window(self, at): return self.there and self.there[:2]
    def look(self, at): return self.there
    def held(self, ours=False): return self.his or self.down and not ours
    def holds(self): return self.down
    def press(self, kind, at=None): self.done.append(kind); self.down = self.works and kind == "drag"; return self.works
    words, under, asks = (), (), ("", False)
    def says(self, at): return list(self.words)
    def lies(self, at): return self.under if self.under is None else list(self.under)
    def around(self, at, own): return self.asks
    def put(self, at): self.at = at; return True
    def drop(self, at=None): self.done.append("drop"); self.at = at or self.at; self.down = False; return True
    def back(self, hwnd, near, k=1.0, began=None): self.home = began; self.done.append(("back", hwnd, near)); self.down = self.down and not self.works; return self.works


def rig():
    """The part with a made-up hand and clock. No thread: the test itself says when it looks."""
    sent = []; s = types.SimpleNamespace(active=None, own={1})
    h = types.SimpleNamespace(s=s, terppilot=types.SimpleNamespace(guest=None), waiting=False, push=lambda **k: sent.append(k), shell=lambda do, **k: sent.append(dict(k, t="shell", do=do)), log=lambda *a, **k: sent.append(("log", a, k)),
                              screens=lambda: [dict(id=0, x=0, y=0, w=1000, h=1000, scale=1.0), dict(id=1, x=1000, y=0, w=2000, h=2000, scale=2.0)])
    d = dwell.Dwell(h, Hand()); d.why, d.now, d.sent = "", 100.0, sent; d.away = lambda: d.why; d.watch = lambda me: None

    def go(seconds, at=None):
        d.hand.at = at or d.hand.at
        for _ in range(round(seconds * 50)): d.now += .02; d.turn(d.on, d.now)
        return d.hand.done
    d.go = go; d.said = lambda text, **k: d.serve(d.quick(text, None), None)
    return d


def part():
    d = rig(); check("off by default", not d.on and not d.quick("stop clicking", None))
    try: d.serve(dict(do="dwell", act="on"), None); check("what a model wrote does not switch it on", False)
    except Trouble: check("what a model wrote does not switch it on", not d.on)
    d.host.terppilot.guest = object()
    try: d.said("click when I rest the mouse"); check("nor does another program", False)
    except Trouble: check("nor does another program", not d.on)
    check("the planner is told nothing of it", dwell.Dwell.PROMPT == "" and hosting.ADDONS["dwell"] == "Dwell")
    d = rig(); said = d.said("Click when I rest the mouse for one second."); check("his words do, and he hears how to end it", d.on and "one second" in said and "stop clicking by itself" in said, said)
    d.go(3, (500, 500)); check("it clicks where he rests", d.hand.done == ["left"], d.hand.done)
    rings = [x for x in d.sent if x.get("op") == "dwell"]; check("a ring fills first and flashes at the click", [bool(x["ms"]) for x in rings] == [True, False] and rings[-1]["done"] and 800 < rings[0]["ms"] <= 1000 and (rings[0]["x"], rings[0]["y"]) == (500, 500), rings)
    d.sent.clear(); d.go(.6, (1500, 300)); rings = [x for x in d.sent if x.get("op") == "dwell"]; check("  on the monitor it is on, in its own pixels", rings and rings[0]["screen"] == 1 and rings[0]["x"] == 500, rings)
    d.go(.1, (1900, 300)); check("  and it goes when he goes on", d.sent[-1]["ms"] == 0 and not d.sent[-1]["done"], d.sent[-1])

    for word, kind in (("Next one is a right click", "right"), ("the next one's a double-click", "double")):
        d = rig(); d.said("click when I rest the mouse"); d.said(word); d.go(3, (300, 300)); d.go(3, (500, 500)); check(f"{word}: once, then as usual", d.hand.done == [kind, "left"], d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.said("next one is a drag"); d.go(3, (300, 300)); check("a drag: the first rest picks it up", d.hand.done == ["drag"] and d.hand.down); d.go(3, (600, 600)); check("  the second one drops it", d.hand.done == ["drag", "drop"] and not d.drag)
    d.go(3, (300, 300)); check("  and then it clicks as usual", d.hand.done[-1] == "left")
    def dragging():
        d = rig(); d.said("click when I rest the mouse"); d.said("next one is a drag"); d.go(3, (300, 300)); d.go(.2, (600, 600)); return d
    d = dragging(); d.stop(); check("a stop in the middle lets go without dropping", d.hand.done == ["drag", ("back", 1, False)] and not d.on and not d.drag, d.hand.done)
    d = dragging(); d.said("cancel the drag"); check("  so does cancel the drag, and it stays on", d.hand.done[-1][0] == "back" and d.on and not d.drag)
    d = dragging(); d.why = "locked"; d.hand.works = False; d.go(1); check("behind the lock screen it cannot be let go", d.hand.down and d.drag); d.why, d.hand.works = "", True; d.go(1); check("  so that is done right afterwards", not d.hand.down and not d.drag and "drop" not in d.hand.done)
    d = dragging(); d.go(1); d.hand.down = False; d.go(3); check("he pressed the button himself: the drag is over", not d.drag and "drop" not in d.hand.done, d.hand.done)
    d = dragging()
    for n in range(130): d.go(1, (600 + 100 * (n % 2), 600))
    check("a drag that nobody ends is given up", not d.drag and not d.hand.down, d.hand.done)

    d = rig(); d.said("click when I rest the mouse"); d.go(1, (300, 300)); d.stop(); check("a stop switches it off, and he is told", not d.on and d.sent[-1]["t"] == "note" and not d.hand.done, d.sent[-1])
    d = rig(); d.said("click when I rest the mouse"); d.go(1, (300, 300)); me, d.on = d.on, None; d.click(me, (300, 300), d.now); check("  no press comes after it, not even one that was on its way", not d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.why = "a game"; d.go(4, (300, 300)); d.why = ""; d.go(4); check("a game in front or the lock screen: it waits, and what the pointer lies on then is not pressed", not d.hand.done, d.hand.done); d.go(3, (500, 500)); check("  afterwards it goes on", d.hand.done == ["left"])
    d = rig(); d.said("click when I rest the mouse"); d.hand.at = None; d.go(3); d.go(3, (0, 0)); check("nobody knows where the pointer is: nothing", not d.hand.done or d.hand.done == ["left"])
    d = rig(); d.why = "a game fills the screen"; check("he hears that it waits", "a game fills" in d.said("click when I rest the mouse"))

    d = rig(); d.said("click when I rest the mouse"); d.host.s.active = "open the mail"; d.go(4, (300, 300)); d.host.s.active = None; d.go(4); check("a request may have moved the pointer: nothing during it, and nothing where it lies afterwards", not d.hand.done, d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.host.waiting = True; d.go(4, (300, 300)); check("while a question of ours is open nothing is clicked", not d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.go(1, (300, 300)); d.host.s.active = "next one is a right click"; d.said("next one is a right click"); d.go(.3); d.host.s.active = None; d.go(3); check("words about the next click itself cost no new aim", d.hand.done == ["right"], d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.go(1, (300, 300)); d.settle(); d.go(4); check("somebody else moved the pointer and says so: no click there", not d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.go(1.4, (300, 300)); d.settle(); d.click(d.on, (300, 300), d.now); check("  not even one that was on its way", not d.hand.done); d.go(.1); d.go(3, (500, 500)); check("  and once he has aimed himself it clicks again", d.hand.done == ["left"], d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); moving, dwell.glide.moving = dwell.glide.moving, lambda: True
    try:
        for n in range(40): d.go(.1, (300 + 2 * n, 300))
        d.go(3); check("while a word makes the pointer glide nothing is clicked, however slow it is", not d.hand.done, d.hand.done); dwell.glide.moving = lambda: False; d.go(4, (460, 300)); check("  nor where it stops", not d.hand.done, d.hand.done); d.go(3, (700, 300)); check("  afterwards it goes on", d.hand.done == ["left"], d.hand.done)
    finally: dwell.glide.moving = moving
    d = rig(); d.host.live = True; d.said("click when I rest the mouse"); d.go(1, (300, 300)); d.host.live = False; d.go(3); check("the call is over, also when it only broke off: it is off, and he is told", not d.on and not d.hand.done and any(x.get("t") == "note" for x in d.sent if isinstance(x, dict)), (d.on, d.hand.done))
    d = rig(); d.host.live = True; d.said("click when I rest the mouse"); d.said("next one is a drag"); d.go(3, (300, 300)); d.go(.2, (600, 600)); d.host.live = False; d.go(.1); check("  what it was dragging is let go, not dropped", not d.hand.down and "drop" not in d.hand.done, d.hand.done)
    d = rig(); d.host.live = False; d.said("click when I rest the mouse"); d.go(3, (300, 300)); check("switched on by typing, without a call, it stays", d.on and d.hand.done == ["left"], d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.hand.his = True; d.go(3, (300, 300)); d.hand.his = False; d.go(3); check("he holds a button himself: nothing in between, and no second click", not d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); d.hand.there = None; d.go(4, (300, 300)); check("our own windows are never pressed", not d.hand.done and not [x for x in d.sent if x.get("op") == "dwell"])
    d = rig(); d.said("click when I rest the mouse"); d.go(1, (300, 300)); d.hand.window = lambda at: (2, 22); d.go(2); check("another window in the very last moment: not pressed", not d.hand.done)
    d = rig(); d.said("click when I rest the mouse"); check("longer and shorter", "2 seconds" in d.said("rest a bit longer") and "1.5" in d.said("rest shorter")); d.said("rest for 60 seconds") ; check("never longer than makes sense", d.rest.hold == dwell.MOST)
    d.said("rest for half a second"); d.said("click sooner"); check("  nor shorter", d.rest.hold == dwell.LEAST); check("off, and off already", "not click any more" in d.said("stop clicking by itself") and "already" in d.said("stop clicking by itself"))
    def risky(words, yes=True, meanwhile=lambda d: None, kind=None):
        d = rig(); asked = []; d.hand.words = words; d.host.approve = lambda what, chosen="": asked.append(what) or meanwhile(d) or yes; d.said("click when I rest the mouse"); d.said(kind) if kind else None; d.go(2, (300, 300))
        for t in threading.enumerate():
            if t is not threading.current_thread() and getattr(t, "_target", None) == d.asked: t.join(5)
        for n in range(200):
            if not d.asking: break
            time.sleep(.01)
        return d, asked
    d, asked = risky(["Send"]); check("a button that sends asks first, and a yes presses it", d.hand.done == ["left"] and len(asked) == 1 and "Send" in asked[0], (d.hand.done, asked)); d.go(3); check("  once", d.hand.done == ["left"] and len(asked) == 1)
    d, asked = risky(["icon", "Delete account"], yes=False); check("  a no presses nothing", not d.hand.done and "Delete account" in asked[0], (d.hand.done, asked)); d.go(4); check("  and it does not ask again before the pointer has left", len(asked) == 1 and not d.hand.done, asked)
    d, asked = risky(["Send"], meanwhile=lambda d: setattr(d.hand, "at", (900, 900))); check("  the pointer went to the card for his yes: back to where he rested", d.hand.done == ["left"] and d.hand.at == (300, 300), d.hand.done)
    d, asked = risky(["Send"], meanwhile=lambda d: setattr(d.hand, "there", button("Pay now"))); check("  something else is there after the yes: nothing", not d.hand.done and any("changed" in x.get("text", "") for x in d.sent), (d.hand.done, d.sent[-1]))
    d, asked = risky(["Send"], meanwhile=lambda d: d.stop()); check("  a stop while it asks: nothing", not d.hand.done, d.hand.done)
    d, asked = risky(["Delete"], kind="next one is a double click"); check("  a double click asks too", d.hand.done == ["double"] and len(asked) == 1, (d.hand.done, asked))
    d, asked = risky(["Delete"], kind="next one is a right click"); check("  a right click only brings up a menu", d.hand.done == ["right"] and not asked, (d.hand.done, asked))
    d, asked = risky(["Save", "Next"]); check("  ordinary words do not ask", d.hand.done == ["left"] and not asked, (d.hand.done, asked))
    d, asked = risky(["Yes"]); check("  nor does a Yes with nothing about it", d.hand.done == ["left"] and not asked, (d.hand.done, asked))
    Hand.asks = "Delete File\nAre you sure you want to permanently delete this file?", True
    for kind in (None, "next one is a double click"):
        d, asked = risky(["Yes"], yes=False, kind=kind); check("a Yes under a question about deleting asks, and says which", not d.hand.done and "permanently delete this file" in asked[0], (d.hand.done, asked))
    d, asked = risky(["Yes"]); check("  and his yes presses it", d.hand.done == ["left"] and len(asked) == 1, (d.hand.done, asked)); Hand.asks = "", False
    for name, want in (("setup.ps1", "Run setup.ps1"), ("letter.txt", "")):
        Hand.under = [("ListItem", name)]; d, asked = risky([], yes=False, kind="next one is a double click"); check(f"a double click on {name}: {want or 'no question'}", (asked, d.hand.done) == (([want], []) if want else ([], ["double"])), (asked, d.hand.done))
        d, asked = risky([]); check("  one click only picks it", d.hand.done == ["left"] and not asked, asked)
    Hand.under = ()

    def dropped(under, yes=True, meanwhile=lambda d: None):
        d = dragging(); asked = []; d.hand.under = under; d.host.approve = lambda what, chosen="": asked.append((what, "drop" in d.hand.done)) or meanwhile(d) or yes; d.go(1.8, (600, 600))
        for t in threading.enumerate():
            if t is not threading.current_thread() and getattr(t, "_target", None) == d.asked: t.join(5)
        d.go(.2); return d, asked
    for name in ("Recycle Bin", "Drop to send", "Drop your files here to send them to Kim"):
        d, asked = dropped([("ListItem", name)]); check(f"a drop on {name!r} asks first, and a yes drops it", asked == [(f'Drop that on "{name}"', False)] and d.hand.done == ["drag", "drop"] and not d.drag, (asked, d.hand.done))
        d, asked = dropped([("ListItem", name)], yes=False); check("  a no puts it back", len(asked) == 1 and d.hand.done[-1][0] == "back" and d.hand.home == (300, 300) and "drop" not in d.hand.done and not d.drag, (asked, d.hand.done))
    d, asked = dropped([("ListItem", "Photos")]); check("a drop on a folder does not ask", not asked and d.hand.done == ["drag", "drop"], (asked, d.hand.done))
    d, asked = dropped(None, yes=False); check("where it cannot be read it asks", len(asked) == 1 and "drop" not in d.hand.done, (asked, d.hand.done))
    d, asked = dropped([("ListItem", "Recycle Bin")], meanwhile=lambda d: setattr(d.hand, "under", [("ListItem", "Send")])); check("something else lies there after the yes: back", "drop" not in d.hand.done and not d.drag, d.hand.done)
    d, asked = dropped([("ListItem", "Recycle Bin")], meanwhile=lambda d: (setattr(d.hand, "down", False), d.go(1))); check("he let go himself while it asked: nothing more", "drop" not in d.hand.done and not d.drag, d.hand.done)
    Hand.put = lambda self, at: setattr(self, "at", (900, 900)) or True
    d, asked = dropped([("ListItem", "Recycle Bin")]); check("a tracker takes the pointer away again after the yes: back", len(asked) == 1 and "drop" not in d.hand.done and not d.drag, d.hand.done); Hand.put = lambda self, at: setattr(self, "at", at) or True
    Hand.asks = "Delete it?\nThe password is Tulip 4 garden.", True; d, asked = risky(["Yes"], yes=False); check("a password in the dialog is not in the question", len(asked) == 1 and "Tulip" not in asked[0] and "Delete it?" in asked[0], asked); Hand.asks = "", False
    d, asked = dropped([("ListItem", "Recycle Bin")], meanwhile=lambda d: d.stop()); check("a stop while it asks: back", "drop" not in d.hand.done and not d.drag, d.hand.done)
    d = dragging(); d.host.s.active = "open the mail"; d.go(2); check("a request runs in the middle of a drag: let go, not dropped", d.hand.done[-1][0] == "back" and not d.drag and "drop" not in d.hand.done, d.hand.done)
    d = rig(); check("the time alone does not switch it on", "off now" in d.said("rest for two seconds") and not d.on and d.rest.hold == 2)


def words_():
    d = rig(); q = lambda text: d.quick(text, None) or {}
    for t in ("Click when I rest the mouse.", "please click when I rest the mouse", "click for me whenever the pointer stops", "click by itself when I stop moving the mouse", "click where I hold the mouse still", "start clicking by itself", "turn on dwell clicking", "turn dwell click on", "click when the cursor is resting"):
        check(t, q(t).get("act") == "on", q(t)); check("  and it is known as his own words", isinstance(d.quick(t, None), privacy.Sure))
    for t in ("Stop clicking by itself.", "stop clicking on its own", "stop clicking when I rest the mouse", "don't click when I rest the mouse", "turn off dwell clicking", "stop dwell clicking", "disable dwell clicking"): check(t, q(t).get("act") == "off", q(t))
    for t, n in {"Rest for two seconds.": 2, "rest for 1.5 seconds": 1.5, "rest for one and a half seconds": 1.5, "rest for a second and a half": 1.5, "rest for half a second": .5, "make the rest three seconds": 3, "wait two seconds before you click": 2, "rest for one point five seconds": 1.5,
                 "click when I rest the mouse for two seconds": 2, "click when the mouse stops for one second": 1, "click when I rest for two seconds": 2}.items(): check(t, q(t).get("for") == n, q(t))
    inside = ("stop clicking", "next one is a right click", "make the next click a double click", "next one is a drag", "rest longer", "wait longer before you click", "cancel the drag", "put it back", "click faster")
    for t in inside: check(f"only while it is on: {t}", not q(t))
    d.on = object(); d.drag = ((0, 0), 1, 0)
    for t in inside: check(f"  then it is known: {t}", bool(q(t)))
    check("the next one as usual again", q("next one is a normal click") == dict(do="dwell", act="next", kind="left"), q("next one is a normal click"))
    for t in ("click", "click here", "click save", "right click", "double click next", "right click the next one", "click next", "drag", "drag next", "drag it here", "drop it here", "next one", "the next one is right", "the next one is better", "next one is a", "rest", "do the rest", "you do the rest", "click the rest", "take a rest",
              "rest for two minutes", "rest for", "wait two seconds", "wait longer", "wait longer before you answer", "click when it is ready", "click it when it appears", "click when I", "click when I rest", "click when the mouse", "when I rest the mouse", "the mouse stops", "I rest the mouse", "stop", "stop the music", "stop clicking that button",
              "why does it click when I rest the mouse", "it clicks when I rest the mouse and I hate that", "tell Sam to click when I rest the mouse", "write click when I rest the mouse in the note", "don't click", "don't click send", "do not click that", "start clicking", "start clicking on ads", "turn on the mouse", "turn on clicks", "move the mouse left", "grid", "show numbers",
              "bigger mouse pointer", "undo", "put it back in the list", "cancel", "never mind", "set a timer for two seconds", "make it two seconds", "click on two seconds"):
        check(f"nothing: {t}", not q(t), q(t))


def windows():
    ctypes.sizeof(ctypes.c_long) == 4 and check("the shape Windows wants an input in", ctypes.sizeof(dwell.Event) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28) and dwell.Event.of.offset == ctypes.sizeof(ctypes.c_void_p), ctypes.sizeof(dwell.Event))
    h = dwell.Hand(lambda: {77}); out = []; h.send = lambda events: out.append([(e.kind, e.of.key.key, e.of.key.flags) if e.kind else (e.kind, e.of.mouse.flags, e.of.mouse.y) for e in events]) or True
    was = h.main; one = lambda f, *a: (out.clear(), f(*a), out[0])[2]
    for main, left, right in ((1, (2, 4), (8, 16)), (2, (8, 16), (2, 4))):
        h.main = lambda: main; flags = lambda kind: [e[1] for e in one(h.press, kind)]
        check(f"the buttons{' of a mouse for the left hand' * (main == 2)}", flags("left") == [*left] and flags("right") == [*right] and flags("double") == [*left] * 2 and flags("drag") == [left[0]] and [e[1] for e in one(h.drop)] == [left[1]])
    h.main = lambda: 1; h.carries = lambda hwnd: False; check("letting go far from where it began: only the button", one(h.back, 5, False) == [(0, 4, 0)], out)
    h.carries = lambda hwnd: True; check("  escape first while something is carried", one(h.back, 5, False) == [(1, 27, 0), (1, 27, 2), (0, 4, 0)], out)
    h.carries = lambda hwnd: False; check("  and right where it began it goes off first, or it would be a click", one(h.back, 5, True, 2.0) == [(0, 1, 120), (1, 27, 0), (1, 27, 2), (0, 4, 0)], out)

    # what may be pressed at all
    pid = [5]; h.window = lambda at: (9, 99); h.control = lambda at, named=True: ("named" if named else "bare",); u, dwell.u = dwell.u, types.SimpleNamespace(GetWindowThreadProcessId=lambda w, p: setattr(p._obj, "value", pid[0]))
    above, shut = dwell.handover.above, gaming.closed; dwell.handover.above = lambda p: p == 6; gaming.closed = lambda hwnd, *a, **k: closed; closed = None
    try:
        check("an ordinary window", h.look((1, 1)) == (9, 99, "named"), h.look((1, 1)))
        pid[0] = 77; check("our own windows: never", h.look((1, 1)) is None and not h.barred); pid[0] = dwell.os.getpid(); check("  also those of this program itself", h.look((1, 1)) is None)
        pid[0] = 6; check("one with more rights: no, and he is told", h.look((1, 1)) is None and h.barred); pid[0] = 5
        closed = gaming.GAME; check("a game: never", h.look((1, 1)) is None and not h.barred); closed = "private"; check("a private window: he may click, and nothing it says is read", h.look((1, 1)) == (9, 99, "bare"))
    finally: dwell.u, dwell.handover.above, gaming.closed = u, above, shut


def around():
    check("undo does not count the switch", undo.QUIET["dwell"] is None)
    s = types.SimpleNamespace(host=types.SimpleNamespace(addons=dict(dwell=types.SimpleNamespace(on=None)))); rests = app.Session.dwelling
    check("a plain stop finds nothing to end while it is off", not rests(s)); s.host.addons["dwell"].on = object(); check("  and ends it while it is on", rests(s)); check("  without the part there is nothing", not rests(types.SimpleNamespace(host=types.SimpleNamespace())))
    s = types.SimpleNamespace(standing=None, active=None, pending=None, chess_report="", part=lambda: "", his_part=lambda: False, terppilot=types.SimpleNamespace(roll=types.SimpleNamespace(on=False)), host=types.SimpleNamespace(addons={}), waiting=lambda: False, jobs=types.SimpleNamespace(empty=lambda: True), followed=lambda: False, routine=lambda: False, summing=lambda: False, dwelling=lambda: True)
    check("  so stop is taken for one", app.Session.running(s, "stop") and not app.Session.running(s, "stop the music"))
    s.dwelling = lambda: False
    check("  with no click or other work there is nothing to stop", not app.Session.running(s, "stop"))
    s.standing = object()
    check("  a standing order still takes a stop when clicking is off", app.Session.running(s, "stop"))


def buttons():
    """What the real hand would send. Nothing is sent."""
    hand, sent = dwell.Hand(), []; hand.send = lambda events: sent.append([("key", e.of.key.key, e.of.key.flags) if e.kind else ("mouse", e.of.mouse.flags, e.of.mouse.x, e.of.mouse.y) for e in events]) or True
    x, y, wide, high = (dwell.u.GetSystemMetrics(n) for n in (76, 77, 78, 79)); lands = lambda e: (x + e[2] * wide // 65536, y + e[3] * high // 65536)
    check("a place on the screen is met to the point", all(lands(("mouse", 0, e.of.mouse.x, e.of.mouse.y)) == p for p in ((x, y), (x + 7, y + 13), (x + wide - 1, y + high - 1), (x + wide // 3, y + high // 2)) for e in [hand.to(p)]))
    for kind, n in (("left", 3), ("right", 3), ("double", 5), ("drag", 2)):
        hand.press(kind, (300, 200)); check(f"after a yes it goes to the place itself: {kind}", len(sent) == 1 and lands(sent[0][0]) == (300, 200) and len(sent[0]) == n, sent); sent.clear()
    hand.drop((300, 200)); check("a drop goes to the place and lets go there, in one go", len(sent) == 1 and lands(sent[0][0]) == (300, 200) and len(sent[0]) == 2, sent); sent.clear()
    for carried in (False, True):
        hand.carries = lambda hwnd: carried; hand.back(1, False, 1.0, (300, 200)); events = sent.pop()
        check(f"put back, {'Windows carries it' if carried else 'the page does it itself'}: {'Escape, then it lets go' if carried else 'back to where it began, Escape, and only then it lets go'}", (lands(events[0]) == (300, 260) if not carried else events[0][:2] == ("key", 27)) and [e[1] for e in events if e[0] == "key"] == [27, 27] and events[-1][0] == "mouse" and events[-1][1] in (4, 16), events)


if __name__ == "__main__":
    sums(); words_(); part(); windows(); around(); buttons()
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); sys.exit(bool(bad))
