"""What he points at while he speaks. The mouse in here is a list of places that is played back; his own is never moved or read.

    python lab/pointat_test.py                                     the words and the arithmetic: no window, no model
    python lab/aside.py lab/pointat_test.py window [seed]          forty-one sentences on a practice page and in a practice window, through the app itself, with a scripted brain
"""
import json, math, os, random, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
LAB = Path(__file__).resolve().parent; SRC = LAB.parent / "src" if (LAB.parent / "src").is_dir() else LAB.parent; sys.path[:0] = [str(SRC), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import page  # noqa: F401                                        # first: it sets up Windows' accessibility
import pointat
from pointat import bare, command, pointers
clock, good = time.perf_counter, []


def check(what, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, "" if ok and more == "" else f"| {more}"[:600], flush=True)


# ---- a hand ----------------------------------------------------------------------------
def hand(stops, rng, pad=False, shake=1.2):
    """The way of a mouse. stops: [(when it arrives, when it leaves, x, y)] in seconds. pad: a touchpad, whose way is cut into strokes with the finger lifted in between.
    shake: how restless it is, in pixels. Gives [(time, x, y)], 125 places a second."""
    out, t, at = [], 0.0, stops[0][2:]
    wander = [0.0, 0.0]
    def put(x, y):
        for i in (0, 1): wander[i] = .9 * wander[i] + rng.gauss(0, shake * .44)
        out.append((t, round(x + wander[0]), round(y + wander[1])))
    for n, (come, go, x, y) in enumerate(stops):
        far = math.dist(at, (x, y)); begins = max(t, come - min(.9, .16 + far / 1900)) if n else 0.0
        while t < begins: put(*at); t += .008
        cuts = [0, 1]
        if pad and far > 200: cuts = [0, .42 + rng.uniform(-.06, .06), 1]
        while t < come:
            p = (t - begins) / max(.01, come - begins); k = next(i for i in range(len(cuts) - 1) if p < (i + 1) / (len(cuts) - 1) or i == len(cuts) - 2); q = p * (len(cuts) - 1) - k
            if len(cuts) > 2: q = min(1, q / .82)
            q = q * q * q * (10 - 15 * q + 6 * q * q); q = cuts[k] + (cuts[k + 1] - cuts[k]) * q; put(at[0] + (x - at[0]) * q, at[1] + (y - at[1]) * q); t += .008
        at = x, y
        while t < go: put(x, y); t += .008
    return out


class Mouse:
    """Plays such a way back by the clock."""
    def __init__(self): self.way, self.zero = [(0.0, 5, 5)], clock()
    def play(self, way): self.way, self.zero = way, clock()
    def __call__(self):
        now, a, b = clock() - self.zero, 0, len(self.way) - 1
        while a < b:
            m = (a + b + 1) // 2
            if self.way[m][0] <= now: a = m
            else: b = m - 1
        return self.way[a][1:]


def said(text, begin=1.0, each=None):
    """When each word is said: about three words a second, longer words longer."""
    out, t = [], begin
    for x in text.split():
        d = each or .13 + .035 * len(x); out.append((x, t, t + d)); t += d + .03
    return out


# ---- the words ---------------------------------------------------------------------------
def timed_references():
    heard = said("remove this link", 1) + said("delete this link", 10)
    got = pointat.matched(bare("remove this link"), heard)
    check("a repeated action heard with a synonym uses the latest pointing", got.get(1) == heard[-2][1:], got)
    heard = said("copy this", 1) + said("um copy that", 10)
    got = pointat.matched(bare("copy this"), heard)
    check("a hesitation before a repeated action does not revive the old target", got.get(1) == heard[-1][1:], got)
    span = pointat.when({0:(1,1.2), 2:(1.5,1.8), 3:(1.9,2)}, 1, 2)
    check("the first missed word of a two-word reference lies after its neighbour", span == (1.2,1.8), span)
    path = [(10 + i*.01, 150 if i <= 33 else 350, 120) for i in range(60)]
    check("moving only after the word does not count as hurrying during it", not pointat.hurry(path, 10, 10.3))
    path = [(round(9.9+i*.03, 2), x, 120) for i, x in enumerate([50]*5+[150]*9+[250]+[350]*7)]
    spots = [(t, x, 120, Fake(leaf=None)) for t,x in [(10.05,150),(10.32,250),(10.35,350)]]
    a, transit, b, lost = pointat.weigh(spots, path, (10,10.3), 10.55, pointat.still)
    ref = Fake(things=["second","first"], weight=[b,a], none=transit+lost)
    if a > b:
        ref.things.reverse()
        ref.weight.reverse()
    check("moving after 'there' cannot select only the next box", pointat.Pointat.sure(None, ref) != ["second"], ref)
    def selected(keys):
        spots = [(at, 0, 0, Fake(top=1, leaf=Fake(key=k), ours=())) for at,k in keys]
        trail = Fake(words=said("delete these three", 1), path=[(1,0,0),(2,0,0)], spots=spots)
        owner = Fake(trail=trail, host=Fake(terppilot=Fake()),
                     meant=lambda s,*args: [Fake(key=s[3].leaf.key, top=1, ours=(), role="Button")])
        cmd = Fake(said=bare("delete these three"), n=3, act="delete")
        return [t.key for t in pointat.Pointat.several(owner, cmd, Fake(refs=[Fake(span=(1.1,1.7))]))]
    got = selected([(1,"A"), (1.45,"D"), (1.59,"B"), (2.19,"D"), (2.33,"B"), (2.68,"C")])
    check("two short visits do not count as a deliberate third selection", got == ["A","B","C"], got)
    got = selected([(1,"A"), (1.45,"D"), (1.59,"B"), (2.19,"D")])
    check("a later sustained visit counts in deliberate order", got == ["A","B","D"], got)


def words_():
    timed_references()
    for text, want in {"copy this": ("copy", "", 0), "Copy this link, please.": ("copy", "link", 0), "can you delete these three": ("delete", "", 3), "put this there": ("put", "", 0), "move this one over here": ("put", "", 0), "delete the one below this": ("delete", "", 0),
                       "open this": ("open", "", 0), "close this": ("close", "", 0), "delete this one": ("delete", "", 0), "Okay, and now copy that heading": ("copy", "heading", 0), "delete both of these": ("delete", "", 2), "make this one a bit bigger": ("bigger", "", 0), "drag this into this box": ("put", "", 0),
                       "What's this?": None, "copy this week": None, "close this tab": None, "close this window": None, "refresh this page": None, "open this in a new tab": None, "copy this and send it to Ada": None, "delete this email from Ada": None, "don't delete this": None, "copy that he is late": None, "delete these when I say so": None, "put this off": None, "open this link in Firefox": None}.items():
        got = command(text); check(f"a sentence: {text}", (got and (got.act, got.noun, got.n)) == want, got and vars(got) if (got and (got.act, got.noun, got.n)) != want else "")
    for text, want in {"what's this": ["this"], "is this one better than that one": ["this", "that"], "put this there": ["this", "there"], "I think that he is right": [], "is there a way": [], "there is a bug": [], "this week is full": [], "here's an idea": [], "what does this one here mean": ["this"], "why is that": ["that"], "explain that heading": ["that"], "I hope that works": [],
                       "go there": ["there"], "are you there": ["there"], "the one next to it": ["it"], "make it louder": [], "that's right": [], "read these two": ["these"]}.items():
        got = [w for _, _, w in pointers(bare(text))]; check(f"which words point: {text}", got == want, got if got != want else "")
    heard = said("put the pear there")          # these ears misheard it; the voice service did not
    got = pointat.matched(bare("put this pear there"), heard); check("a word that was heard as another lies between its neighbours", pointat.when(got, 1, 1) == (heard[0][2], heard[2][1]) and pointat.when(got, 3, 3) == heard[3][1:], got)
    twice = said("copy this", 1) + said("copy this", 9); check("said twice: the last time counts", pointat.when(pointat.matched(["copy", "this"], twice), 1, 1)[0] > 9)


# ---- the arithmetic: made-up things side by side, thousands of hands ------------------------------
def arithmetic(seeds=1500):
    """A row of boxes, 90 wide and 40 apart. The hand comes to one, he says "copy this", it goes on. Which box counts for most?"""
    boxes = [(100 + 130 * n, 300, 190 + 130 * n, 340) for n in range(8)]
    where = lambda x, y: next((n for n, b in enumerate(boxes) if b[0] <= x < b[2] and b[1] <= y < b[3]), None)
    kinds = dict(calm=dict(), restless=dict(shake=7), pad=dict(pad=True), leaves=dict(stay=.05), late=dict(lead=-.3), busy=dict(slow=1.0, on=1), early=dict(lead=.8, stay=0), slow_words=dict(each=.6))
    for kind, how in kinds.items():
        right = wrong = asked = none = 0
        for seed in range(seeds // len(kinds)):
            rng = random.Random(f"{kind} {seed}"); w = said("copy this", 1.0, how.get("each")); n, start, on = rng.sample(range(8), 3); a, b = w[1][1:]
            mid = lambda n: (boxes[n][0] + rng.uniform(12, 78), rng.uniform(306, 334))
            arrive = max(.2, a - how.get("lead", .12) + rng.uniform(-.06, .06)); way = hand([(0, .1, *mid(start)), (arrive, max(arrive, b) + how.get("stay", .35), *mid(n)), (max(arrive, b) + how.get("stay", .35) + .45, 9, *mid(on))], rng, how.get("pad", False), how.get("shake", 1.2))
            until = b + .3; path = [p for p in way[::4] if p[0] <= until + (.3 if kind == "late" else 0)]; until = path[-1][0]; spots, last, free = [], -1, 0
            for p in path:                      # slow: how long Windows takes to say what is there
                if p[0] >= free and ((here := where(p[1], p[2])) != last or how.get("slow")): spots.append((*p, Fake(n=here, leaf=None if here is None else Fake(role="Button", at=boxes[here])))); last = here; free = p[0] + rng.uniform(.03, how.get("slow", .06))
            score = {}
            each = pointat.weigh(spots, path, (a, b), until, pointat.still)
            for s, x in zip(spots, each): score[s[3].n] = score.get(s[3].n, 0) + x
            nothing = score.pop(None, 0) + each[-1]; order = sorted(score.items(), key=lambda x: -x[1]); ref = Fake(things=[k for k, _ in order], weight=[v for _, v in order], none=nothing); got = pointat.Pointat.sure(None, ref)
            right += got == [n]; asked += len(got) > 1; none += not got; wrong += len(got) == 1 and got != [n]
        total = right + wrong + asked + none; check(f"{kind}: {total} hands, {right} right, {asked} asked, {none} left to the brain, {wrong} wrong", wrong <= .004 * total and right > (.4 if kind == "busy" else .75) * total)


# ---- two screens, one at 150 % -------------------------------------------------------------------
def screens():
    """Everything here is in the monitors' own pixels, as Windows gives the mouse and the controls. What has a size of its own grows with the window's screen."""
    P = pointat.Pointat(Fake(live=True, addons={}, terppilot=Fake(), desktop=None), lambda: None); was = pointat.u
    row = lambda n, x: dict(id=n, role="Button", label=f"B{n}", at=(x, 100, x + 50, 130))
    for dpi, left in ((96, 0), (144, 2560)):
        class U:
            def GetDpiForWindow(self, h): return dpi
        pointat.u = U()
        try:
            it = Fake(body=[row(1, left + 100), row(2, left + 220)], tabs=[], tap=1, at=dict(window_id=1), read=lambda: None, recent=lambda: None); near = lambda x: [t.id for t in P.near(it, left + x, 115, lambda r: True)]
            check(f"{dpi} dpi: beside one is that one, in the middle of a gap of 70 pixels it takes the bigger screen to be near both", (near(155), near(185), near(312)) == ([1], [1, 2] if dpi == 144 else [], []), (near(155), near(185), near(312)))
        finally: pointat.u = was


# ---- folders, and our own drawings -----------------------------------------------------------------
class Row:
    """An entry of a folder window, as Windows would describe it."""
    def __init__(self, name, at, role="ListItem"): self.name, self.at, self.role, self.key, self.el, self.can, self.secret, self.value = name, at, role, (role, name), None, True, False, ""


def folders():
    """No real folder window: only what one would say. The files are real, in a folder of this test."""
    import carry, native, shutil
    home = Path(tempfile.mkdtemp(prefix="pointat-", dir=os.environ.get("TERPPILOT_OUT") or None)); (home / "Old").mkdir(); [(home / n).write_text(n, "utf-8") for n in ("offer.txt", "notes.txt", "notes.md")]
    was = native.kind, carry.shows, pointat.fresh, pointat.above; native.kind, carry.shows, pointat.fresh, pointat.above = lambda h: "CabinetWClass", lambda h, name: (str(home), []), lambda t: t, lambda t, most=14: iter([t, Row("", (0, 0, 900, 900), "List")])
    moved, did, clip = [], [], Clip()
    class Files:
        def __init__(self): self.clip, self.found = clip, []
        def do_file(self, step, window): did.append((step["how"], [os.path.basename(self.found[n - 1]) for n in step["n"]])); return ""
        def selected(self, window): return ""
    window = Fake(at=dict(window_id=77), title="Files", app="explorer.exe", rows={}, read=lambda: None); system = Files()
    drag = Fake(filed=lambda paths, to, here: moved.append(([os.path.basename(p) for p in paths], os.path.basename(to)))); other = Fake(at=dict(window_id=5), title="In front", app="a.exe", rows={}, read=lambda: None)
    host = Fake(live=True, addons=dict(system=system, strokes=1), system=system, terppilot=Fake(guest=None, check=lambda: None, touch=lambda r: None), desktop=Fake(known=lambda h: window), log=lambda *a, **k: print("     ", a, k), owner=lambda n: drag)
    try:
        for text, places, want in (("open this", ["offer.txt"], ("open", ["offer.txt"])), ("delete this one", ["offer.txt"], ("delete", ["offer.txt"])), ("copy this file", ["notes.md"], "clip"), ("put this there", ["offer.txt", "Old"], "moved"), ("delete this", ["notes"], None), ("put this there", ["offer.txt", "notes.md"], None)):
            P = pointat.Pointat(host, lambda: None); did.clear(), moved.clear(); clip.text(""); now = clock(); w = [(x, now - 2 + .8 * i, now - 1.7 + .8 * i) for i, x in enumerate(text.split())]
            window.rows = {30 + i: dict(role="ListItem", label=name, frame=dict(x=100 + 200 * i, y=100, w=100, h=40)) for i, name in enumerate(places)}        # as in a real one, where a click would only mark it
            for i, name in enumerate(places):
                a, b = (w[1 if i == 0 else -1])[1:]; at = (100 + 200 * i, 100, 200 + 200 * i, 140)
                P.trail.spots.append((a - .2, at[0] + 20, 120, pointat.Bag(top=77, leaf=Row(name, at), ours=[]))); P.trail.path.extend((a - .2 + k * .03, at[0] + 20 + k % 2 * 5, 120) for k in range(14))
            P.trail.heard(w); there = P.home(text, window); step = P.quick(text, window); step and P.serve(step, window)
            got = did[0] if did else "clip" if clip.now[0] == "files" else "moved" if moved == [(["offer.txt"], "Old")] else None; check(f"a folder window: {text} ({', '.join(places)})" + ("" if want else ": two files with that name, or a place that is none: left alone"), got == want, (got, moved, step))
        P.home("", window); check("files are not switched on: left alone", not pointat.Pointat(Fake(addons={}, live=True), lambda: None).can(pointat.Bag(act="delete", many=False, to=None, what=[pointat.Bag(role="File", ours=None)])))
        # a mouse that was left lying on the other screen, and one that just went there
        def lay(text, places, still=0.0, late=0.0):
            P = pointat.Pointat(host, lambda: None); now = clock() - late; w = [(x, now - 2 + .5 * i, now - 1.7 + .5 * i) for i, x in enumerate(text.split())]; a = w[-1][1]
            for i, (name, top) in enumerate(places): P.trail.spots.append((a - .3 * (len(places) - i), 120 + 200 * i, 120, pointat.Bag(top=top, leaf=Row(name, (100 + 200 * i, 100, 200 + 200 * i, 140)), ours=[])))
            P.trail.path.extend((a - 25 + k * .05, 120 + (0 if k * .05 > 25 - still else k % 2 * 5), 120) for k in range(520)); P.trail.heard(w); return P
        check("the mouse went to another window: his words are about that one", lay("open this", [("offer.txt", 77)]).home("open this", other) is window)
        check("it has been lying there for a while: they are about the window in front", lay("open this", [("offer.txt", 77)], still=15).home("open this", other) is other)
        check("these words are twenty seconds old: nothing is taken from them", lay("open this", [("offer.txt", 77)], late=20).home("open this", other) is other)
        for text, still, ok in (("open this", 6, True), ("open that", 6, False), ("open that", 1, True)):
            P = lay(text, [("offer.txt", 77)], still=still); P.home(text, window); check(f"{text}, the mouse still for {still} s: {'done' if ok else 'left to the brain, he may mean what was just spoken of'}", bool(P.quick(text, window)) == ok)
        # "turn that up" is not for here: no window may be read for it, that would only make it later
        P, was_win = lay("turn that up", [("offer.txt", 5)]), []; P.look = lambda *a: was_win.append(a); check("turn that up: nothing is read or looked up for it", P.home("turn that up", other) is other and not was_win, was_win)
        P = lay("what is this", [("offer.txt", 77)]); check("what is this, in the other window: that one", P.home("what is this", other) is window)
        # the listening side asks as well whether these words are for here. That must not do, ask or use up anything
        import threading
        def aside(f): out = []; t = threading.Thread(target=lambda: out.append(f())); t.start(); t.join(); return out[0]
        P = lay("open this", [("offer.txt", 77)]); seen = aside(lambda: P.quick("open this", window)); check("asked by the listening side: a yes, and nothing is prepared", seen == dict(do="pointed") and P.todo is None and not (P.read and P.read.used), (seen, P.todo))
        P.home("open this", window); check("     and the request itself still works", (step := P.quick("open this", window)) and P.todo and step["act"] == "open", step)
        P = pointat.Pointat(host, lambda: None); P.question = pointat.Bag(plan=pointat.Bag(what=[1]), until=clock() + 9, says=[{"heading"}]); seen = aside(lambda: P.quick("the heading", window)); check("his answer, heard by the listening side: the question is still open for the one who answers it", seen == dict(do="pointed") and P.question, seen)
        # several, but not of one kind or place
        P = lay("delete these two", [("offer.txt", 77), ("notes.md", 77)]); P.trail.spots.clear(); was_meant = P.meant
        for tops, roles, ok in (((1, 1), "TT", True), ((1, 2), "TT", False), ((1, 1), "TF", False), ((1, 2), "FF", True)):
            now = clock(); P.trail.spots.clear(); P.trail.spots.extend((now - 1.5 + .4 * i, 120 + 200 * i, 120, pointat.Bag(top=top, leaf=Row(f"r{i}", (0, 0, 9, 9)), ours=[])) for i, top in enumerate(tops))
            P.meant = lambda s, *a: [pointat.Bag(key=s[3].leaf.key, ours=None, top=s[3].top, role="File" if roles[int(s[3].leaf.name[1])] == "F" else "Button")]
            cmd = command("delete these two"); got = P.several(cmd, Fake(refs=[Fake(span=(now - 1.6, now - 1.3))])); check(f"delete these two, windows {tops}, {roles}: {'both' if ok else 'nothing, one Delete does not fit both'}", len(got) == (2 if ok else 0), len(got))
        P = pointat.Pointat(host, lambda: None)
        try: P.serve(dict(do="pointed", act="delete"), window); ok = False
        except pointat.Trouble: ok = True
        check("the same step written by a model does nothing", ok)
        P.question = pointat.Bag(plan=pointat.Bag(what=[]), until=clock() + 9, says=[{"heading"}]); host.terppilot.guest = "a program"; check("another program does not answer his question", P.quick("the heading", window) is None and P.question); host.terppilot.guest = None
    finally:
        native.kind, carry.shows, pointat.fresh, pointat.above = was; shutil.rmtree(home, ignore_errors=True)


# ---- names that only sound right, and places that are no window ---------------------------------------
LINE, DELETES_IT = (300, 200, 900, 224), (860, 200, 890, 224)
def bit(role, name, at=LINE): return pointat.Bag(el=Fake(GetCurrentPropertyValue=lambda n: 0), key=(role, name), role=role, name=name, at=at, value="", secret=False, can=True)


def on(text, *chain, to=(), rows=(), kind="Notepad", app="notes.exe", tabs=None, shows=("", []), behind="", desk=(), front=True):
    """He says this with the mouse on the first of the chain; the others are the boxes around it. to: the same for "there". rows: what the window has, (number, role, name, box[, value]).
    tabs: it is a page, and these are the browser's own tabs. shows, behind: a folder window, what is in the tab he sees and in the one behind it. desk: the folders of his desktop. front: is any window in front?
    Gives what was done, and what the brain would hear."""
    import carry, native
    was = native.kind, carry.folders, pointat.fresh, pointat.above, pointat.frame, getattr(carry, "shows", None), getattr(carry, "desk", None)
    native.kind, carry.folders, pointat.fresh, pointat.above, pointat.frame, carry.shows, carry.desk = lambda h: "Notepad" if h == 5 else kind, lambda quick=False: [(77, behind, [])] * bool(behind), lambda t: t, lambda t, most=14: iter(to if to and t is to[0] else chain), lambda it: (0, 0, 1900, 1000), lambda h, name: shows, lambda: list(desk)
    did, now, said, mid = [], clock(), text.split(), lambda b: ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)
    window = Fake(at=dict(window_id=77), title="A window", app=app, text="", rows={r[0]: dict(id=r[0], role=r[1], label=r[2], at=r[3], frame=dict(x=r[3][0], y=r[3][1], w=r[3][2] - r[3][0], h=r[3][3] - r[3][1]), value="".join(r[4:]), web=tabs is not None and r[0] not in tabs) for r in rows}); window.read = lambda: window
    if tabs is not None: every = window.rows.values(); window.tap, window.tabs, window.body, window.known_page = 1, [r for r in every if not r["web"]], [r for r in every if r["web"]], Fake(number=lambda key: next((r["id"] for r in every if (r["role"], r["label"]) == key), None))
    system = Fake(selected=lambda w: "", found=[], copied=lambda t: did.append(("copied", t)), clip=Fake(files=lambda paths: did.append(("copied", *paths)))); system.do_file = lambda step, w: did.append((step["how"], *system.found))
    hand = Fake(serve=lambda s, w: did.append((s["act"], s["at"])), filed=lambda paths, to, here: did.append(("put", *paths, to))); L = Fake(guest=None, check=lambda: None, touch=lambda r: None, act=lambda s, w: (did.append((s["do"], s["id"])), setattr(window, "text", "It is gone.")), serve=lambda s, w: did.append((s["do"], s["act"])))
    host = Fake(live=True, s=Fake(ears=None), system=system, terppilot=L, addons=dict(system=system, strokes=1), desktop=Fake(known=lambda h: window if h == 77 and kind not in ("Progman", "WorkerW") else None), log=lambda *a, **k: print("     ", a, k), owner=lambda n: hand)
    P, gap = pointat.Pointat(host, lambda: None), .8 if to else .3; P.show = lambda *a: None; P.trail.words.extend((x, now - .9 - gap * (len(said) - i), now - .65 - gap * (len(said) - i)) for i, x in enumerate(said)); (x, y), goes = mid(chain[0].at), now - 2
    P.trail.path.extend((now - 20 + k * .03, *(mid(to[0].at) if to and now - 20 + k * .03 >= goes else (x - 9 * max(0, min(6, (16.9 - k * .03) / .03)), y))) for k in range(660)); P.trail.spots.append((now - 3, x, y, pointat.Bag(top=77, ours=[], leaf=chain[0])))
    if to: P.trail.spots.append((goes, *mid(to[0].at), pointat.Bag(top=77, ours=[], leaf=to[0])))
    try:
        first = (Fake(at=dict(window_id=5), title="In front", app="a.exe", rows={}, read=lambda: None) if front else None) if kind in ("Progman", "WorkerW") else window
        it = P.home(text, first); step = P.quick(text, it)
        if isinstance(step, dict): P.serve(step, it)
        elif step: did.append((step.kind, step.value["id"]))
        return did, " ".join(P.tell(text, it) or ())
    finally: native.kind, carry.folders, pointat.fresh, pointat.above, pointat.frame, carry.shows, carry.desk = was


def right_one():
    import carry, shutil, system
    home = Path(tempfile.mkdtemp(prefix="pointat-", dir=os.environ.get("TERPPILOT_OUT") or None)); docs, down, desk, all_ = (home / n for n in ("Documents", "Downloads", "Desktop", "Everybody")); [p.mkdir() for p in (docs, down, desk, all_, desk / "Trips", docs / "Trips")]
    good, old = docs / "report.docx", down / "report.docx"; [p.write_text("x", "utf-8") for p in (good, old, desk / "plan.txt", desk / "notes.txt", desk / "notes.md", all_ / "Atlas.lnk")]; good, old = str(good), str(old)
    try:
        # a folder window with two tabs: a file of the same name lies in the one behind
        file, folder = bit("ListItem", "report.docx"), dict(kind="CabinetWClass", app="explorer.exe", rows=[(31, "ListItem", "report.docx", LINE), (32, "Button", "New", (20, 60, 80, 90)), (33, "TreeItem", "Downloads", (10, 300, 200, 324)), (34, "ListItem", "Data (D:)", (300, 400, 500, 440))])
        for text in ("delete this", "copy this", "put this there"):
            there = [bit("ListItem", "Trips", (300, 500, 500, 540))] * text.startswith("put"); got = on(text, file, to=there, behind=str(docs), **folder); check(f"{text}: search results in front, a file of that name in the tab behind: none is taken, and the brain hears which entry it was", got[0] == [] and '"report.docx". Which file' in got[1] and "not certain" in got[1], got)
        got = on("delete this", file, behind=str(docs), shows=("", [old]), **folder); check("     Explorer says where that entry really is: that file", got[0] == [("delete", old)], got)
        got = on("delete this", file, shows=(str(docs), []), **folder); check("     the tab he sees is a folder: the file in it", got[0] == [("delete", good)], got)
        got = on("delete this", file, shows=("", [str(down)]), **folder); check("     a folder in Home, or a drive: not deleted", got[0] == [], got)
        got = on("put this there", file, to=[bit("ListItem", "Downloads", (300, 500, 500, 540))], shows=(str(home), []), **folder); check("     no such file there: nothing is moved", got[0] == [], got)
        class Entries(list): Count = property(len)
        item = lambda name, path: Fake(Name=name, Path=path); real = lambda *x: carry.real(Entries(x), "report"); bin_ = home / "$Recycle.Bin"; bin_.mkdir(); (bin_ / "report.docx").write_text("x")
        got = real(item("Report", old), item("plan", good)), real(item("report", old), item("report.docx", old)); check("     Explorer's list: one of that name counts, also when it stands there twice", got == ([old], [old]), got)
        check("     two of that name, one that is gone, one in the Recycle Bin: none", [real(item("report", old), item("report", good)), real(item("report", str(home / "gone.docx"))), real(item("report", "::{20D04FE0-3AEA-1069-A2D8-08002B30309D}")), real(item("report", str(bin_ / "report.docx")))] == [[]] * 4)
        asked = []; S = system.System.__new__(system.System); S.host, S.found, S.every, S.fresh = Fake(approve=lambda what, *a: asked.append(what), media=None), [good], [good], 0
        try: S.do_file(dict(n=1, how="delete"), None)
        except system.Declined: pass
        check("     the card says from which folder, and without a yes it stays", asked == ["Move report.docx from Documents to the Recycle Bin"] and os.path.exists(good), asked)
        # what opens with one click, what with two, and what is no file
        for text, want in (("open this", ("open", good)), ("select this", ("click", 31)), ("click this", ("click", 31))): got = on(text, file, shows=(str(docs), []), behind=str(docs), **folder); check(f"{text}, on a file: {want[0]}", got[0] == [want], got)
        for name, role, at, want in (("Data (D:)", "ListItem", (300, 400, 500, 440), ("double", 34)), ("Downloads", "TreeItem", (10, 300, 200, 324), ("click", 33)), ("New", "Button", (20, 60, 80, 90), ("click", 32))): got = on("open this", bit(role, name, at), shows=("", []), **folder); check(f"open this, in File Explorer, on {name}: {want[0]}", got[0] == [want], got)
        got = on("delete this", bit("TreeItem", "Downloads", (10, 300, 200, 324)), shows=(str(home), []), **folder); check("delete this, in the folder tree: not the folder of that name in the list beside it", got[0] == [] and 'TreeItem "Downloads"' in got[1], got)
        # his desktop is no window that is read
        icon, bare_, pc = (40, 40, 120, 130), bit("List", "Desktop", (0, 0, 1900, 1000)), dict(kind="Progman", desk=[str(desk), str(all_)])
        for front in (True, False):
            for text, name, want in (("open this", "plan.txt", ("open", str(desk / "plan.txt"))), ("delete this", "plan", ("delete", str(desk / "plan.txt"))), ("copy this", "plan.txt", ("copied", str(desk / "plan.txt"))), ("open this", "Atlas", ("open", str(all_ / "Atlas.lnk"))), ("select this", "plan.txt", None), ("delete this", "notes", None), ("open this", "Recycle Bin", None), ("close this", "plan.txt", None)):
                got = on(text, bit("ListItem", name, icon), front=front, **pc); check(f"the desktop{'' if front else ', no window in front'}: {text}, on {name}{'' if want else ': nothing is done, and the brain hears its name'}", got[0] == [want] * bool(want) and (want or f'"{name}' in got[1] and "on his desktop" in got[1]), got)
        got = on("put this there", bit("ListItem", "plan.txt", icon), to=[bit("ListItem", "Trips", (40, 200, 120, 290))], **pc); check("the desktop: into a folder on it", got[0] == [("put", str(desk / "plan.txt"), str(desk / "Trips"))], got)
        got = on("delete this", bare_, **pc); check("the desktop, beside everything: nothing, and never the folder itself", got[0] == [] and "nothing that has a name" in got[1], got); got = on("delete this", bit("ListItem", "", icon), **pc); check("     nor for an icon without a name", got[0] == [], got)
        # "delete this" on something whose own name has such a word in it
        line, words = bit("Group", ""), "Remove old wallpaper"; page_ = dict(kind="Chrome_WidgetWin_1", app="chrome.exe", tabs=())
        for name, chain, role in ((words, [bit("ListItem", words)], "ListItem"), (words, [bit("Text", words), bit("Hyperlink", words), line], "Hyperlink"), (words, [bit("Hyperlink", words), line], "Hyperlink"), ("Ada Berg Ich bin morgen nicht da 10:30", [bit("ListItem", "Ada Berg Ich bin morgen nicht da 10:30")], "ListItem"), ("Paint the fence", [bit("ListItem", "Paint the fence")], "ListItem")):
            rows = [(8, role, name, LINE), (9, "Button", "Delete", DELETES_IT)]; got = on("delete this", *chain, rows=rows, **page_); check(f"delete this, on {chain[0].role} {name}: the Delete of its line", got[0] == [("click", 9)], got)
            got = on("delete this", *chain, rows=rows[:1], **page_); check("     it has none: nothing is pressed", got[0] == [] and name in got[1], got)
        for name, role, ok in (("Delete order", "Button", True), ("Move to bin", "Button", True), ("Bin", "Button", True), ("Bin dabei", "Button", False), ("Remove from cart", "Hyperlink", True), ("delete", "Hyperlink", True), ("Delete my account", "Hyperlink", False)): got = on("delete this", bit(role, name), rows=[(8, role, name, LINE)], **page_); check(f"delete this, on the {role} {name}: {'pressed' if ok else 'left to the brain'}", got[0] == [("click", 8)] * ok, got)
        # "close this" on a box to share something: the X in it is the site
        box, strip = bit("Group", "", (600, 200, 1000, 500)), bit("Group", "", (610, 290, 990, 360)); sites = [(n, "Button", name, (560 + 60 * n, 300, 610 + 60 * n, 350)) for n, name in enumerate(("WhatsApp", "Facebook", "X", "Email"), 1)]; corner = (960, 210, 990, 240)
        for name, want in (("Close", 9), ("Cancel", 9), ("Schlie\u00dfen", 9), ("", None), ("Log out", None)):
            for at, chain in (("its heading", [bit("Text", "Share", (620, 210, 700, 240)), box]), ("Facebook", [bit("Text", "Facebook", (680, 300, 730, 350)), strip, box]), ("the X of the site", [bit("Button", "X", (740, 300, 790, 350)), strip, box])):
                got = on("close this", *chain, rows=[*sites, (9, "Button", name, corner)], **page_); check(f"close this, on {at} of a box to share, its corner button called {name.encode('ascii', 'replace').decode()!r}: {'that one' if want else 'the brain, and not the site'}", got[0] == [("click", want)] * bool(want), got)
        got = on("close this", bit("Text", "Facebook", (680, 300, 730, 350)), strip, box, rows=sites, kind="Notepad"); check("     in a program that is no browser: nor is all of it closed", got[0] == [], got)
        got = on("close this", bit("Text", "News", (620, 210, 700, 240)), box, rows=[(1, "Edit", "Email address", (620, 300, 900, 330)), (2, "Button", "Sign in with Facebook", (620, 400, 900, 430)), (3, "Button", "X", corner)], **page_); check("     an ordinary box: its X", got[0] == [("click", 3)], got)
        got = on("close this", bit("Text", "News", (620, 210, 700, 240)), box, rows=[(1, "Hyperlink", "X", corner)], **page_); check("     an X that is a link: not pressed", got[0] == [], got)
        got = on("close this", bit("Text", "Reply", (620, 210, 700, 240)), box, rows=[(1, "Edit", "Message", (620, 300, 900, 330), "Dear Ada"), (2, "Button", "Cancel", corner)], **page_); check("     Cancel, and he has written something in that box: the brain", got[0] == [], got)
        # "close this" on a tab
        tab, cross, two = (100, 0, 260, 32), (236, 8, 252, 24), [(4, "TabItem", "budget.txt", (100, 0, 260, 32)), (5, "TabItem", "notes.txt", (260, 0, 420, 32)), (7, "Button", "Close Tab", (396, 8, 412, 24))]
        for how in (dict(), dict(kind="Chrome_WidgetWin_1", app="code.exe", tabs=())):
            for name in ("Close Tab", "Close (Ctrl+F4)", "Tab schlie\u00dfen"): got = on("close this", bit("TabItem", "budget.txt", tab), rows=[*two, (6, "Button", name, cross)], **how); check(f"close this, on a tab of {how.get('app', 'a program')}: its own {name.encode('ascii', 'replace').decode()}", got[0] == [("click", 6)], got)
            got = on("close this", bit("Button", "Close Tab", cross), bit("TabItem", "budget.txt", tab), rows=[*two, (6, "Button", "Close Tab", cross)], **how); check("     and with the mouse right on that", got[0] == [("click", 6)], got)
            got = on("close this", bit("TabItem", "budget.txt", tab), rows=two, **how); check("     it has none: the tab is not clicked, and the brain hears which it was", got[0] == [] and 'TabItem "budget.txt"' in got[1], got)
        got = on("close this", bit("TabItem", "budget.txt", tab), rows=two, **dict(page_, tabs=(4, 5))); check("     a tab of the browser itself is closed as before", got[0] == [("close tab", 4)], got)
    finally: shutil.rmtree(home, ignore_errors=True)


def drawings():
    """"Delete this", "make this one bigger" and "put this there" on something of our own."""
    import scene, undo
    from draw import Draw
    shown, backs = [], []; was, undo.note = undo.note, lambda host, kind, name, back: backs.append(back)
    class Drawn:
        over = Draw.over
        fit = staticmethod(Draw.fit)
        lock = threading.RLock()
        def screens(self): return self.map
        def tell(self): pass
        map = [dict(id=1, x=0, y=0, w=1920, h=1080, scale=1.0), dict(id=2, x=1920, y=0, w=2560, h=1440, scale=1.5)]
        made = [dict(id=n, k="box", screen=screen, dx=0, dy=0, show=True, glue=None, words=words, parts=[dict(k="pane", x=x, y=y, w=200, h=100)]) for n, screen, words, x, y in ((1, 1, "Router", 100, 100), (2, 2, "Server", 100, 100), (3, 2, "Laptop", 900, 600))]
        def shows(self, m): shown.append(m["id"])
        def drop(self, ms): self.made = [m for m in self.made if m not in ms]
    draw = Drawn(); host = Fake(live=True, addons=dict(draw=draw), terppilot=Fake(guest=None, check=lambda: None, touch=lambda r: None), desktop=Fake(allowed=lambda pid: False), log=lambda *a, **k: print("     ", a, k), shell=lambda *a, **k: None)
    window = Fake(at=dict(window_id=1), rows={}); box = lambda n: next(([round(v) for v in scene.box_of_all(m["parts"])] for m in draw.made if m["id"] == n), None)
    try:
        for text, places, n, want in (("make this bigger", [(2020, 150)], 2, [70, 85, 330, 215]), ("make this one smaller", [(150, 150)], 1, [123, 112, 277, 188]), ("put this there", [(2850, 650), (3220, 850)], 3, [1270, 800, 1470, 900]), ("delete this", [(2020, 120)], 2, None), ("close this", [(2020, 120)], 2, None)):
            P = pointat.Pointat(host, lambda: None); now = clock(); before = box(n); w = [(x, now - 2.4 + .8 * i, now - 2.1 + .8 * i) for i, x in enumerate(text.split())]; k = next(i for i, x in enumerate(w) if x[0] == "this")
            for i, (x, y) in enumerate(places): a = w[k if i == 0 else -1][1]; P.trail.path.extend((a - .2 + q * .03, x + q % 2 * 5, y) for q in range(14)); P.trail.spots.append((a - .2, x, y, P.under(x, y)))
            P.trail.heard(w); P.home(text, window); step = P.quick(text, window); end = P.serve(step, window) if step else ""; check(f"our own drawing on screen {1 if n == 1 else 2}: {text}", box(n) == want, (end, box(n)))
            backs.pop()(); check("     and back", box(n) == before, (box(n), before))
        draw.map.append(dict(id=3, x=-2560, y=-280, w=2560, h=1440, scale=1.5))
        gone, up, m = [], [], draw.made[0]
        host.push, host.shell = lambda **d: gone.append((d["screen"], d["ids"])), lambda do, screen: up.append((do, screen))
        one = Fake(ours=m, point=(160, 140))
        P.redraw(Fake(act="put", what=[one], to=Fake(point=(-800, 200))), one)
        check("put this there on the screen to the left, keeping the mouse on the same part", m["screen"] == 3 and box(1) == [1700, 440, 1900, 540] and gone == [(1, [1])] and up == [("show-overlay", 3)], (m["screen"], box(1), gone, up))
        backs.pop()()
        check("undo clears the other screen and puts it back", m["screen"] == 1 and box(1) == [100, 100, 300, 200] and gone[-1:] == [(3, [1])] and up[-1:] == [("show-overlay", 1)], (m["screen"], box(1), gone, up))
        P = pointat.Pointat(host, lambda: None); end = P.redraw(pointat.Bag(act="delete", what=[pointat.Bag(ours=m) for m in list(draw.made)[:2]]), pointat.Bag(ours=draw.made[0])); left = len(draw.made); backs.pop()(); check("two of them at once: both go, and both come back", left == 1 and len(draw.made) == 3, (end, left, len(draw.made)))
        P.redraw(pointat.Bag(act="bigger", what=[pointat.Bag(ours=draw.made[0])]), pointat.Bag(ours=draw.made[0])); draw.made = []; shown.clear()      # he had them all wiped away after that
        try: backs.pop()()
        except undo.Gone: pass
        check("made bigger, wiped away, undo that: it does not come back as one that nothing can take off", not shown, shown)
    finally: undo.note = was


# ---- the watch over the mouse ------------------------------------------------------------------------
def watch():
    looks, on = [], [True]; places = iter(range(10 ** 6))
    def look(x, y):
        looks.append(x)
        if len(looks) == 2: raise OSError("that window has just gone")
        return pointat.Bag(top=None, leaf=None, ours=[])
    t = pointat.Trail(lambda: on[0], lambda: True, look, lambda: (next(places) * 9, 5)); t.begin(); end = clock() + 5
    while len(looks) < 5 and clock() < end: time.sleep(.02)
    alive = t.thread.is_alive(); on[0] = False; t.thread.join(2); check("one look that fails does not end the watch, the end of the call does, and then nothing is kept", alive and len(looks) >= 5 and not t.thread.is_alive() and not t.path and not t.spots, (alive, len(looks), len(t.path)))


# ---- what it costs a sentence that points at nothing ------------------------------------------------
def cost():
    P = pointat.Pointat(Fake(live=True, addons={}, terppilot=Fake(guest=None), log=lambda *a, **k: None, desktop=None), lambda: None); window = Fake(at=dict(window_id=1), hasty=False); lines = ["open YouTube", "scroll down a bit", "set a timer for ten minutes", "turn the volume down", "go back"]
    took = []
    for n in range(100):
        t = clock(); P.home(lines[n % 5], window); P.quick(lines[n % 5], window); took.append(1e6 * (clock() - t))
    check("an ordinary sentence: next to nothing", statistics.median(took) < 60, f"{statistics.median(took):.1f} microseconds, middle of 100")


# ---- the whole way through the program ---------------------------------------------------------------
class Shop:
    """A window as the desktop gives it: nothing in it is read yet. strip: how many tabs it shows once it is."""
    tabs, title, body, tap = (), "Shop", (), 1
    def __init__(self, id, app, strip=0): self.at, self.app, self.strip, self.rows, self.known_page = dict(window_id=id), app, strip, {}, Fake(number=lambda key: 7)
    def recent(self): self.tabs = [dict(id=n, role="TabItem", label=f"T{n}", selected=n == 1) for n in range(1, self.strip + 1)]; self.body = [dict(id=7, role="Button", label="Add", at=(100, 100, 200, 140))]; self.rows = {7: self.body[0]}; return self
    read = recent


def through(text, name="Autumn sale", role="Text", app="notes.exe", strip=0, other=False, begun=20.0, moves=True):
    """His words as the program takes them: home(), Host.quick with its hands, door.step. other: the mouse is on the window behind. begun: so long ago the call began. moves: he moved the mouse there.
    Gives which window it was about, the step, what was done, and what the brain would hear."""
    import door, host as hosts, native
    was = native.kind, pointat.fresh, pointat.above, pointat.frame; native.kind, pointat.fresh, pointat.above, pointat.frame = lambda h: "Chrome_WidgetWin_1", lambda t: t, lambda t, most=14: iter([t]), lambda it: (0, 0, 1900, 1000)
    did, now, said, top = [], clock(), text.split(), 9 if other else 5; done = lambda step, w: did.append((step["do"], step.get("act") or step.get("id"), w.at["window_id"]))
    system = Fake(selected=lambda w: "", copied=lambda t: did.append(("copied", t))); host = Fake(live=True, s=Fake(ears=None), system=system, log=lambda *a, **k: print("     ", a, k), broken=lambda *a: did.append(a), desktop=Fake(known=lambda h: Shop(h, app, strip)), terppilot=Fake(guest=None, check=lambda: None, touch=lambda r: None, serve=done, act=done))
    P = pointat.Pointat(host, lambda: None); host.addons = dict(pointat=P, system=system); P.trail.words.extend((x, now - 1.4 - .3 * (len(said) - i), now - 1.15 - .3 * (len(said) - i)) for i, x in enumerate(said))
    P.trail.path.extend((now - begun + k * .03, 130 - 9 * max(0, min(6, (begun - 2.6 - k * .03) / .03)) * moves, 120) for k in range(int(begun / .03))); P.trail.spots.append((now - 2.5, *P.trail.path[-1][1:], pointat.Bag(top=top, ours=[], leaf=pointat.Bag(el=Fake(GetCurrentPropertyValue=lambda n: 0), key=(1,), role=role, name=name, at=(100, 100, 200, 140), value="", secret=False, can=True))))
    try:
        front = Shop(5, app, strip); window = P.home(text, front); step = hosts.Host.quick(host, text, window)
        if isinstance(step, dict):
            try: door.step(host, P, step, window, lambda: False)
            except Exception as e: did.append(repr(e))
        return window.at["window_id"], step, did, P.tell(text, front)
    finally: native.kind, pointat.fresh, pointat.above, pointat.frame = was


def whole_way():
    import door, reflex
    from host import Host
    got = through("copy this"); check("copy this, the whole way through the parts: it is copied", got[2] == [("copied", "Autumn sale")], got)
    got = through("press this", "Add", "Button"); check("press this, the whole way: a press like any short command, and no part is said to have a fault", getattr(got[1], "kind", "") == "click" and not got[2], got)
    # who asks is told apart through the door as well: the one who does it, and the one who only listens
    P = pointat.Pointat(Fake(addons={}, terppilot=Fake(guest=None), log=lambda *a, **k: None), lambda: None); window = Fake(at=dict(window_id=1), hasty=False); asked, out = [], []; P.ready, P.look, P.trail.moved = lambda *a: (clock() - .5, clock() - .3), lambda *a: asked.append(a), lambda t: 0.0
    ask = lambda: door.each(Fake(addons=dict(pointat=P), log=lambda *a, **k: None), "quick", own=lambda a: ("delete this", window), enough=bool); P.home("delete this", window); asked.clear(); got = ask(); check("his own request, through the door: it is looked up, not only nodded at", len(asked) == 1 and got[-1][1] != dict(do="pointed"), got)
    asked.clear(); t = threading.Thread(target=lambda: out.append(ask())); t.start(); t.join(); check("the listening side, through the door: only a yes, and nothing is looked up", out[0][0][1] == dict(do="pointed") and not asked, out)
    h, told, press = Host.__new__(Host), [], reflex.Reflex("click", dict(id=1, label="Send"), "Send"); h.log, h.broken = lambda *a, **k: None, lambda *a: told.append(a)
    for gives, ok in ((press, True), (("click", 1), False)): h.addons = dict(pointat=Fake(WHOLE=True, quick=lambda text, window: gives)); got = h.quick("open this", None); check("a press comes through the door as it is" if ok else "any other kind of answer is still a fault", (got is press and not told) if ok else (got is None and told), (got, told))
    # "close this"
    for what, app, strip in (("two tabs", "chrome.exe", 2), ("a full screen video hides the tabs", "chrome.exe", 0), ("Firefox", "firefox.exe", 2)): got = through("close this", app=app, strip=strip); check(f"close this, on a page, {what}: the browser is not closed, the brain decides", got[1:3] == (None, []) and "his mouse was on" in got[3][0], got)
    got = through("close this"); check("close this, in another program: its window", got[2] == [("pc", "close", 5)], got)
    for name, role in (("Inbox", "TreeItem"), ("Fix issue 12", "Hyperlink"), ("Dropbox", "Button"), ("Share on X", "Button"), ("1920 \u00d7 1080", "Button"), ("The shop will close early", "ListItem")): got = through("close this", name, role, "mail.exe"); check(f"close this, on {name.encode('ascii', 'replace').decode()}: that is not pressed", got[2] == [("pc", "close", 5)], got)
    for name in ("Close", "X", "Close (Esc)", "Click to close", "Close the message about the parcel"): got = through("close this", name, "Button", "mail.exe"); check(f"close this, on {name}: that is pressed", getattr(got[1], "kind", "") == "click" and not got[2], got)
    # the call is so young that nobody knows how long the mouse has been there
    for text in ("fix the spelling in this", "close this"):
        got = through(text, "Hello", "Button", "word.exe", other=True, begun=5, moves=False); check(f"{text}: the mouse has lain on the other window since before the call: the window in front, and nothing is done", got[0] == 5 and got[2] == [] and "lying there" in got[3][0], got)
        got = through(text, "Hello", "Button", "word.exe", other=True, begun=5); check(f"{text}: he moved it there in this call: that window", got[0] == 9 and got[2] == [("pc", "close", 9)] * (text == "close this") and "lying there" not in got[3][0], got)
    got = through("close this", app="word.exe", begun=5, moves=False); check("close this, in a young call, the mouse lies on the window in front: that one", got[2] == [("pc", "close", 5)], got)


# ---- an earlier sentence, a thing on the way, and a thing that is gone --------------------------------
def mix_ups():
    import door
    # these ears wrote "this" as another word, and it stands in what he said twelve seconds before
    for text, old, new in (("put this there", "put this away", "put the there"), ("open this link", "open this please", "open the link"), ("move this one there", "move this window", "move his one there")):
        first, last = said(old, 2), said(new, 14); got = pointat.matched(bare(text), first + last); check(f"{text}, heard as {new!r} after {old!r}: every word has its time from this sentence", got and min(t[0] for t in got.values()) >= 14, got)
    for text, heard in (("delete this", "delete that"), ("copy that", "copy this"), ("copy these two", "copy those two"), ("put this there", "put that here")):
        got = pointat.matched(bare(text), said(text, 2) + said(heard, 5)); check(f"{text} again, heard as {heard!r}: the last gesture counts", len(got) == len(bare(text)) and min(t[0] for t in got.values()) >= 5, got)
    got = pointat.matched(bare("put this there"), said("put this there", 2) + said("put that", 5) + said("here", 9)); check("two separate sentences are no repeat", got[2][0] < 3, got)
    got = pointat.matched(bare("delete this"), said("delete this", 2) + said("open that", 5)); check("a different request with that in it is no repeat", got[1][0] < 3, got)
    got = pointat.matched(bare("copy this"), said("copy this", 2) + said("um well", 14)); check("nothing of it was heard in the last sentence: the one where it stands", got[1][0] < 3, got)
    got = pointat.matched(bare("delete these three"), said("delete", 2) + [(x, a + .9, b + .9) for x, a, b in said("these three", 2.4)]); check("a breath in the middle of a sentence does not cut it", len(got) == 3, got)
    # several, with the mouse on something else before
    def many(text, ends, *stops):
        P = pointat.Pointat(Fake(live=True, addons={}, terppilot=Fake(check=lambda: None)), lambda: None); b = clock() - ends; w = [(x, b + .3 * i, b + .3 * i + .25) for i, x in enumerate(text.split())]; P.trail.heard(w); last = None
        for k in range(int((ends + 2) / .03)):
            t = b - 2 + .03 * k; name, n = next((name, n) for n, (a, name) in reversed(list(enumerate(stops))) if a <= t - b)
            P.trail.path.append((t, 100 + 30 * n, 100))
            if name != last: P.trail.spots.append((t, 100 + 30 * n, 100, pointat.Bag(top=7, ours=[], leaf=pointat.Bag(key=name)))); last = name
        P.meant = lambda s, *a: [pointat.Bag(key=s[3].leaf.key, ours=None, top=7, role="File")]; cmd = command(text); return "".join(t.key for t in P.several(cmd, Fake(refs=[Fake(span=P.ready(cmd.said, *cmd.what))])))
    way = (-9, "X"), (.35, "A"), (.8, "B"), (1.25, "C")
    check("delete these three, asked before he is at the third: never what the mouse was on before", "X" not in (got := many("delete these three", 1.2, *way)), got); check("     and once his hand rests on the third: those three", (got := many("delete these three", 1.9, *way)) == "ABC", got)
    check("     he left the first late, and the third comes later still: nothing", (got := many("delete these three", 1.5, (-9, "X"), (.52, "A"), (.9, "B"), (4, "C"))) == "", got)
    check("     he was on the first already when he began to speak, and rested there: it counts", (got := many("delete these three", 2.2, (-9, "A"), (.7, "B"), (1.2, "C"))) == "ABC", got)
    check("copy these: not what the mouse was on before, nor what it only passed", (got := many("copy these", 1.6, (-9, "X"), (.1, "A"), (.7, "B"), (.82, "C"), (.94, "D"))) == "AD", got)
    for act, first, next_, want in (("delete", "Delete", "Archive", []), ("close", "Close", "Pin", []), ("delete", "Delete", "Delete", [("click", 8)]), ("open", "Blue", "Green", [("click", 8)])):
        text = f"{act} the one below this"; got = on(text, bit("Button", first), rows=[(7, "Button", first, LINE), (8, "Button", next_, (300, 240, 900, 264))])
        check(f"{text}, {next_} below {first}: no unrelated press", got[0] == want, got)
    # a part of what is written has no Delete of its own
    mail = bit("Text", "see you tomorrow", (700, 300, 900, 320)), bit("Edit", "Message Body", (690, 250, 1190, 600)), bit("Group", "New Message", (690, 200, 1200, 660)); how = dict(kind="Chrome_WidgetWin_1", app="chrome.exe", tabs=(), rows=[(5, "Button", "Discard draft", (1150, 620, 1180, 650))])
    for text in ("delete this word", "delete this sentence", "delete this paragraph", "remove this link", "remove this text"): got = on(text, *mail, **how); check(f"{text}, in a mail he writes: the draft is not discarded, the brain gets it", got[0] == [] and "see you tomorrow" in got[1], got)
    got = on("delete this message", *mail, **how); check("     the message is another matter", got[0] == [("click", 5)], got)
    # "Put this there": while he sees the outline a new box comes before it
    did, was = [], pointat.fresh; P = pointat.Pointat(Fake(terppilot=Fake(act=lambda s, w: did.append((s["id"], s.get("add"))))), lambda: None); P.show = lambda *a: None
    it = Fake(at=dict(window_id=77)); row = lambda name: dict(role="Edit", label=name, at=LINE, value="draft" if name == "Notes" else "")
    to = P.thing(bit("Edit", "Notes"), it, id=7); to.top, to.point = 77, (310, 210)
    try:
        for names, want in ((["Recipient", "Notes"], [(8, True)]), (["Recipient"], [])):
            did.clear(); it.rows = {7: row("Notes")}; P.read = Fake(rows={id(it): [dict(it.rows[7], id=7)]})
            it.read = lambda: setattr(it, "rows", {n: row(x) for n, x in enumerate(names, 7)}) or it; pointat.fresh = lambda t: t if "Notes" in names else None
            try: P.put(Fake(to=to), P.thing(bit("Button", "Blue"), None), it, "Blue")
            except pointat.Trouble: pass
            check(f"put this there, and the boxes are now {names}: only into Notes", did == want, did)
    finally: pointat.fresh = was
    # "Which one?", and before he answers the window changes. The rows of a normal window have only their numbers
    P = pointat.Pointat(Fake(live=True, addons={}, terppilot=Fake(guest=None, check=lambda: None, touch=lambda r: None)), lambda: None); it = Fake(at=dict(window_id=77), title="A window", app="notes.exe", rows={}); it.read = lambda: it; P.win = lambda top, window: it; P.turn = door.me()
    place = lambda n: (100 * n, 100, 100 * n + 80, 130); name = lambda *names: {i: dict(role="Button", label=x, at=place(n)) for i, (x, n) in enumerate(names, 11)}
    for what, now, want in (("nothing changed", (("New", 1), ("Cancel", 2), ("Save", 3)), 13), ("a row was added, so its number is another one's", (("New", 1), ("Open", 5), ("Cancel", 2), ("Save", 3)), 14), ("it moved", (("New", 1), ("Cancel", 2), ("Save", 7)), 13), ("it is gone", (("New", 1), ("Cancel", 2), ("Open", 3)), None), ("a second one of that name came", (("Save", 3), ("Cancel", 2), ("Save", 4)), None)):
        it.rows = name(("New", 1), ("Cancel", 2), ("Save", 3)); things = [P.row(dict(it.rows[n], id=n)) for n in (12, 13)]
        for t in things: t.top, t.point = 77, (0, 0)
        P.ask(pointat.Bag(act="open", verb="press", noun="", many=False, what=things, to=None), it); it.rows = name(*now)
        try: got = P.quick("Save", it); got = got.value["id"], got.value["label"]
        except pointat.Trouble as e: got = str(e)
        check(f"his answer to which one, and {what}: {'that one' if want else 'nothing is pressed'}", got == (want, "Save") if want else "gone meanwhile" in got, got)
    t = pointat.Trail(lambda: True, lambda: True, None); t.heard([("old", clock() - 60, clock() - 59.5)]); t.words.append(("old", clock() - 60, clock() - 59.5)); had = t.words; t.heard([]); check("words that grow old are not taken from under the watch", len(had) == 1 and not t.words, (had, t.words))


# ---- "copy the text under my mouse" ---------------------------------------------------------------------
def written(*rows, high=16):
    """Lines as text recognition gives them, of (words, x, y): ten pixels a letter."""
    return [[(t, x + 10 * len(" ".join(text.split()[:i] + [""] * bool(i))), y, 10 * len(t), high) for i, t in enumerate(text.split())] for text, x, y in rows]


def trouble(f):
    try: return f()
    except pointat.Trouble as e: return f"Trouble: {e}"


def under_mouse():
    import gaming, host as hosts, native, sight, undermouse
    from pointat import beneath
    for text, want in {"copy the text under my mouse": ("copy", "text"), "Copy what I'm pointing at.": ("copy", ""), "copy what I\u2019m pointing at": ("copy", ""), "can you copy the line under my mouse please": ("copy", "line"), "please copy the error message under the pointer": ("copy", "error message"), "copy the text that's under my cursor": ("copy", "text"), "copy the word under the mouse cursor": ("copy", "word"),
                       "read what's under the mouse": ("read", ""), "read me the text I'm hovering over": ("read", "text"), "read the paragraph under my mouse out loud": ("read", "paragraph"), "read out what is under my mouse": ("read", ""), "grab the text under my mouse for me": ("copy", "text")}.items(): check(f"{text}: {want}", beneath(text) == want, beneath(text))
    for text in ("copy the file under my mouse", "copy the link under my mouse", "copy the mouse", "copy the line under the cursor", "copy the paragraph under my cursor", "copy the text under the heading", "copy the text under my name", "copy what I'm saying", "copy what he is pointing at", "read what's under the tree", "read the text under the mouse picture", "read about the mouse", "what is under my mouse", "click what I'm pointing at", "delete the text under my mouse",
                 "don't copy the text under my mouse", "copy the text under my mouse into the mail to Ann", "tell me what I'm pointing at", "make the mouse pointer bigger", "copy this", "read this"): check(f"{text}: not this", beneath(text) is None, beneath(text))
    # the words nearest to the pointer
    near, page_ = undermouse.nearest, written(("Error 0x80070005 while saving", 100, 100), ("The disk is full, so nothing", 100, 122), ("was written to it.", 100, 144), ("Try again later", 100, 220), ("Notes", 700, 100), ("Buy milk", 700, 122))
    for what, args, want in (("a line in a paragraph: all of it", (200, 130), "Error 0x80070005 while saving\nThe disk is full, so nothing\nwas written to it."), ("only this line", (200, 130, "line"), "The disk is full, so nothing"), ("only this word", (145, 130, "word"), "disk"), ("a paragraph further down", (150, 228), "Try again later"), ("the column beside it", (720, 125), "Notes\nBuy milk"), ("a little beside it", (90, 228), "Try again later"), ("far from everything", (500, 400), ""), ("between two lines, one is wanted", (200, 119, "line"), "Trouble: two texts")):
        got = trouble(lambda: near(page_, *args)); check(f"a picture, {what}", got == want or want.startswith("Trouble") and got.startswith(want), got)
    got = trouble(lambda: near(written(("Left one", 100, 100), ("Right one", 220, 100)), 200, 108)); check("exactly between two texts: asked for, not guessed", got.startswith("Trouble: two texts"), got)
    got = near(written(("On the photo", 120, 120), ("Below it", 120, 210)), 300, 190, "", 1.0, (100, 100, 400, 200)); check("a photo: what is written in it, not below it", got == "On the photo", got)
    for what, rows, at in (("before it", (("Password:", 100, 100), ("hunter2", 260, 100)), (280, 108)), ("above it", (("Password", 100, 100), ("hunter2", 104, 126)), (120, 130)), ("dots", (("\u2022\u2022\u2022\u2022\u2022\u2022", 100, 100),), (120, 108)), ("dots read as letters", (("ooooooo", 100, 100),), (120, 108))): got = trouble(lambda: near(written(*rows), *at)); check(f"a painted password, {what}: never", got.startswith("Trouble") and "hunter" not in got, got)
    got = near(written(("Password must have eight letters or more", 100, 100),), 120, 108); check("a sentence about passwords is only a sentence", "eight" in got, got)
    # the whole way: his words, the place, the window
    import numpy as np
    was = native.kind, pointat.fresh, pointat.above, gaming.closed, sight.capture, sight.lines_in, undermouse.hidden, undermouse.u, page.modern
    def go(text, leaf=None, kind="Paint", shut=None, locked=(), rows=(), live=True, mine=False, place=(230, 230), path=(), heard=()):
        """leaf: what Windows knows there. The picture of the window shows page_, and its corner is at 30, 100 on the screen."""
        out, looked = [], []; system = Fake(copied=lambda t: out.append(("copied", t)), selected=lambda w: "", clip=Fake(files=lambda f: out.append(("files", f))))
        native.kind, pointat.fresh, pointat.above, gaming.closed, page.modern = lambda h: kind, lambda t: t, lambda t, most=14: iter([t]), lambda h, url=None, look=False: shut, lambda h: False
        undermouse.hidden, undermouse.u = lambda top: list(locked), Fake(WindowFromPoint=lambda p: 5, GetAncestor=lambda *a: 5)
        sight.capture = lambda window: (looked.append(1), (np.arange(600 * 900 * 3) % 251).astype(np.uint8).reshape(600, 900, 3), (30, 100), 1.0, 1.0)[1:]; sight.lines_in = lambda image, reader, size: page_
        it = Fake(at=dict(window_id=5), app="x.exe", title="X", tabs=(), rows={i: r for i, r in enumerate(rows)}, read=lambda: None)
        h = Fake(live=live, s=Fake(ears=None), system=system, log=lambda *a, **k: print("     ", a, k), broken=lambda *a: out.append(a), quote=lambda t, secret=False: out.append(("quoted", t, secret)), private=lambda: out.append("no log"), desktop=Fake(eyes=1, known=lambda h: it, allowed=lambda pid: not mine), terppilot=Fake(guest=None, check=lambda: None, touch=lambda r: None))
        P = pointat.Pointat(h, lambda: place); h.addons = dict(pointat=P, system=system); P.under = lambda x, y: (out.append(("at", x, y)) if path else None, pointat.Bag(top=None if shut or mine else 5, leaf=leaf, ours=[]))[1]
        P.trail.path.extend(path); P.trail.words.extend(heard); P.trail.spots.extend((t, x, y, None) for t, x, y in path[:1]); window = P.home(text, it); out.clear(); step = hosts.Host.quick(h, text, window)
        return trouble(lambda: P.serve(step, window)) if step else None, out, looked
    say = lambda role, name, **k: pointat.Bag(**{**dict(el=Fake(GetCurrentPropertyValue=lambda n: 0), key=(1,), role=role, name=name, at=(100, 200, 700, 400), value="", secret=False, can=True), **k})
    try:
        full = "Error 0x80070005 while saving\nThe disk is full, so nothing\nwas written to it."
        got = go("copy the text under my mouse"); check("a window that paints itself: the paragraph from its picture", got[1] == [("copied", full)] and got[0].startswith('Copied "Error') and len(got[0]) < 80, got)
        got = go("copy the line under my mouse", say("Pane", "canvas")); check("only the line", got[1] == [("copied", "The disk is full, so nothing")], got)
        got = go("copy what I'm pointing at", say("Image", "A chart of sales", at=(100, 200, 400, 300))); check("a picture: the words in it, not what it is called", got[1] == [("copied", full)], got)
        got = go("copy what I'm pointing at", say("Text", "Autumn sale")); check("words that Windows knows: no picture is read", got[1] == [("copied", "Autumn sale")] and not got[2], got)
        got = go("copy the line under my mouse", say("Edit", "Notes", value="one\ntwo")); check("one line of a long box: from the picture", got[1] == [("copied", "The disk is full, so nothing")], got)
        box = [dict(role="Text", label="The file is in use.", at=(0, 0, 9, 9)), dict(role="Button", label="OK", at=(0, 0, 9, 9))]
        for text, leaf in (("copy what I'm pointing at", say("Window", "Error")), ("copy the error under my mouse", say("Image", ""))): got = go(text, leaf, "#32770", rows=box); check(f"a message box, {text}: what it says, without its buttons", got[1] == [("copied", "The file is in use.")] and not got[2], got)
        got = go("copy what I'm pointing at", say("Window", "Save as"), "#32770", rows=box + [dict(role="Edit", label="Name", at=(0, 0, 9, 9))]); check("a dialog with a field is no message: what is next to the pointer", got[1] == [("copied", full)], got)
        got = go("read what's under the mouse"); check("read: word for word, out of the logs", got[1] == [("quoted", full, True)] and "disk" not in got[0], got)
        got = go("read what's under the mouse", live=False); check("read, typed without a call: it is the answer, and in no log", got[0] == full and got[1] == ["no log"], got)
        for what, more in (("a password box", dict(leaf=say("Edit", "Password", value="", secret=True))), ("a private window", dict(shut="private, so I leave it alone")), ("a password box that only the picture shows", dict(locked=[(200, 220, 400, 250)])), ("our own window", dict(mine=True)), ("dots", dict(leaf=say("Text", "\u2022\u2022\u2022\u2022\u2022\u2022"))), ("no mouse", dict(place=None))):
            for text in ("copy the text under my mouse", "read what's under the mouse"): got = go(text, **more); check(f"{what}, {text.split()[0]}: never", got[0].startswith("Trouble") and not got[1] and not got[2], got)
        got = go("copy the text under my mouse", locked=[(130, 200, 420, 218)]); check("a password box above the paragraph: its words are left out", got[1] == [("copied", "The disk is full, so nothing\nwas written to it.")], got)
        got = go("copy the text under my mouse", say("Text", "sk-ant-api03-" + "Ab1" * 12 + "")); check("a key is copied, and not said", got[0] == "Copied it.", got)
        now = clock(); said_ = [(x, now - 2 + .25 * i, now - 1.8 + .25 * i) for i, x in enumerate("copy the text under my mouse".split())]
        way = [(now - 9 + .03 * k, *((230, 230) if .03 * k < 8.6 else (600, 480))) for k in range(300)]
        got = go("copy the text under my mouse", path=way, heard=said_, place=(600, 480)); check("where the mouse was as he said it, not where it is now", ("at", 230, 230) in got[1] and ("copied", full) in got[1], got)
        got = go("copy the text under my mouse", path=[(now - 25 + .03 * k, 230, 230) for k in range(830)], heard=said_); check("it has not moved for half a minute: he says himself that it counts", ("copied", full) in got[1], got)
        import ears; check("the ears tell when he said these words", all(ears.POINTS.search(x) for x in ("copy the text under my mouse", "copy what I'm pointing at", "read what I'm hovering over")) and not ears.POINTS.search("point nine is next"))
    finally: native.kind, pointat.fresh, pointat.above, gaming.closed, sight.capture, sight.lines_in, undermouse.hidden, undermouse.u, page.modern = was


def changing_target():
    """An accessible button can keep the same object when a list recycles it."""
    import native
    was = native.kind, pointat.above, page.client, pointat.element
    try:
        native.kind = lambda top: "Practice"
        pointat.above = lambda leaf: iter([leaf])
        page.client = lambda: Fake(wanted=None)
        pointat.element = lambda cached: cached
        for change in ("move", "renumber", "recycle", "rename", "role", "password"):
            leaf = bit("Button", "Alpine", (100, 80, 200, 130))
            current = Fake(**vars(leaf))
            leaf.el.BuildUpdatedCache = lambda _: current
            window = Fake(at=dict(window_id=41))
            def read():
                window.rows = {1: dict(role=current.role, label=current.name, at=current.at)}
                return window
            window.read = read
            P = pointat.Pointat(Fake(addons={}, terppilot=Fake(guest=None)), lambda: None)
            def show(*_):
                if change == "renumber":
                    window.read = lambda: window
                    window.rows = {1: dict(role="Button", label="Bay", at=leaf.at), 2: window.rows[1]}
                    current.at = window.rows[2]["at"] = (300, 80, 400, 130)
                elif change == "recycle":
                    current.name = "Cove"
                    read()
            P.show = show
            now = clock()
            P.trail.heard([("click", now - 1.5, now - 1.2), ("this", now - 1.1, now - .8)])
            P.trail.path.extend((now - 2 + i * .03, 150, 100) for i in range(67))
            P.trail.spots.append((now - 2, 150, 100, Fake(top=41, ours=[], leaf=leaf)))
            if change == "move": current.at = (500, 80, 600, 130)
            if change == "rename": current.name = "Cove"
            if change == "role": current.role = "Edit"
            if change == "password": current.secret = True
            P.home("click this", window)
            step = P.quick("click this", window)
            if change in ("move", "renumber"):
                ok = getattr(step, "kind", "") == "click" and step.value["label"] == "Alpine" and step.value["id"] == (2 if change == "renumber" else 1)
            else:
                ok = isinstance(step, pointat.Sure) and step.get("act") == "changed" and P.serve(step, window).endswith("?")
            check(f"pointed button, {change}: follow the same control or ask again", ok, step)
    finally:
        native.kind, pointat.above, page.client, pointat.element = was


def drop_position():
    """Re-read after the stroke. The old point can now belong to a different list."""
    P = pointat.Pointat(Fake(terppilot=Fake(check=lambda: None)), lambda: None)
    source, old, new = (10, 20, 90, 50), (210, 20, 290, 50), (210, 180, 290, 210)
    item = P.thing(bit("Button", "Meadow", source), None)
    target = P.thing(bit("Button", "Archive", old), None, point=(250, 35), top=7)
    window = Fake(at=dict(window_id=7), read=lambda: window)
    was = pointat.fresh, pointat.time
    try:
        ticks = iter(range(1000))
        pointat.time = Fake(perf_counter=lambda: next(ticks))
        for what, spot, cards, ok in (
            ("unchanged", old, [source], False),
            ("at its destination", old, [old], True),
            ("still at the old point", new, [old], False),
            ("followed the destination", new, [new], True),
            ("a missing destination", None, [old], False),
            ("a namesake instead", new, [source, new], False),
            ("destination moved underneath the card", source, [source], False),
        ):
            pointat.fresh = lambda el: bit("Button", "Archive", spot) if spot else None
            window.rows = {i: dict(role="Button", label="Meadow", at=a) for i, a in enumerate(cards)}
            check("put this there, " + what, P.lies(item, target, window) == ok)
    finally:
        pointat.fresh, pointat.time = was


def plain():
    drop_position()
    changing_target()
    under_mouse(); mix_ups(); words_(); arithmetic(); screens(); folders(); right_one(); drawings(); watch(); cost(); whole_way()


# ---- the sentences -------------------------------------------------------------------------------
CASES = [  # name, words, [(which word, where)], how the hand is, what has to come of it
    ("a link", "open this", [(1, "#terms")], {}, dict(log=["terms"])),
    ("a link, and the hand goes on to another", "open this", [(1, "#terms")], dict(on="tr:nth-child(2) a", stay=.12), dict(log=["terms"])),
    ("a card, from its words", "open this one", [(1, ".card:nth-child(2)")], {}, dict(log=["card Rome"])),
    ("a card, restless", "click this", [(1, ".card:nth-child(1)")], dict(shake=6), dict(log=["card Paris"])),
    ("a card, by touchpad", "open that one", [(1, ".card:nth-child(3)")], dict(pad=True), dict(log=["card Oslo"])),
    ("a person in the table", "open this", [(1, "tr:nth-child(3) a")], dict(shake=3), dict(log=["open 13"])),
    ("a button", "press this", [(1, "tr:nth-child(2) button:nth-child(1)")], {}, dict(log=["edit 12"])),
    ("a button, he arrives late", "press this", [(1, "tr:nth-child(4) button:nth-child(1)")], dict(lead=-.28), dict(log=["edit 14"])),
    ("a button, and away at once", "press this", [(1, "tr:nth-child(5) button:nth-child(1)")], dict(on=".card:nth-child(3)", stay=.08), dict(log=["edit 15"])),
    ("the heading", "copy this", [(1, "h2")], {}, dict(clip="Autumn sale")),
    ("the paragraph", "copy this paragraph", [(1, "#about")], dict(shake=4), dict(clip="Everything in the shop costs less until the end of October.")),
    ("an address", "copy this link", [(1, "#terms")], {}, dict(clip="#terms")),
    ("words, and the hand goes on", "copy that", [(1, "h2")], dict(on="#shoes", stay=.15), dict(clip="Autumn sale")),
    ("words, by touchpad", "copy this", [(1, "tr:nth-child(6) td:nth-child(3)")], dict(pad=True), dict(clip="320 euro")),
    ("a far text after scrolling", "copy this", [(1, "#far")], dict(scroll=500), dict(clip="The parcel is at the post office since Monday.")),
    ("a far link after scrolling", "open this link", [(1, "#map")], dict(scroll=500), dict(log=["map"])),
    ("the page is scrolled right after the word", "open this", [(1, "tr:nth-child(4) a")], dict(after=140), dict(log=["open 14"])),
    ("a line, by its words", "delete this one", [(1, "tr:nth-child(3) td:nth-child(1)")], {}, dict(log=["delete 13"], card="13")),
    ("a line, by its button", "delete this", [(1, "tr:nth-child(2) button:nth-child(2)")], dict(shake=3), dict(log=["delete 12"], card="12")),
    ("a line, he says no", "delete this one", [(1, "tr:nth-child(4) td:nth-child(3)")], dict(no=True), dict(log=[], card="14")),
    ("a line, by touchpad, and on", "delete this one", [(1, "tr:nth-child(5) td:nth-child(1)")], dict(pad=True, on="#shoes", stay=.2), dict(log=["delete 15"], card="15")),
    ("three lines", "delete these three", [(1, "tr:nth-child(1) td:nth-child(1)"), (2, "tr:nth-child(3) td:nth-child(1)"), (3, "tr:nth-child(5) td:nth-child(1)")], {}, dict(log=["delete 11", "delete 13", "delete 15"], card="13")),
    ("both, restless", "delete both of these", [(1, "tr:nth-child(2) td:nth-child(3)"), (3, "tr:nth-child(4) td:nth-child(3)")], dict(shake=3), dict(log=["delete 12", "delete 14"], card="14")),
    ("the one below", "delete the one below this", [(4, "tr:nth-child(2) td:nth-child(1)")], {}, dict(log=["delete 13"], card="13")),
    ("the one on the right", "open the one to the right of this", [(7, ".card:nth-child(1)")], {}, dict(log=["card Rome"])),
    ("the one next to it: two are", "open the one next to it", [(5, ".card:nth-child(2)")], {}, dict(ask=("Paris", "Oslo"))),
    ("put this there", "put this there", [(1, "#CallSam"), (2, "#done")], dict(gap=.55), dict(log=["moved to done"])),
    ("the other one, restless", "drag this over there", [(1, "#Payrent"), (3, "#done")], dict(gap=.5, shake=3), dict(log=["moved to done"])),
    ("into the box of another window", "put this there", [(1, "h2"), (2, "@note")], dict(gap=.7), dict(note="Autumn sale")),
    ("between a picture and a heading", "copy this", [(1, "@between")], dict(shake=0), dict(ask=("picture", "heading"))),
    ("words he has marked", "copy this", [(1, "h2")], dict(mark="#far"), dict(clip="The parcel is at the post office since Monday.")),
    ("what is it", "what's this", [(1, "#shoes")], {}, dict(told='"Red shoes"')),
    ("what is it, and the hand is gone", "what's this", [(1, "tr:nth-child(5) td:nth-child(3)")], dict(on="#shoes", stay=.1), dict(told='"280 euro"')),
    ("one or the other", "is this cheaper than that", [(1, "tr:nth-child(1) td:nth-child(3)"), (4, "tr:nth-child(4) td:nth-child(3)")], {}, dict(told='"240 euro"')),
    ("a mouse that only lies on the other window", "what's this", [(1, "@name")], dict(rest=True), dict(front=True)),
    ("a mouse that only lies there", "open this", [(1, "#terms")], dict(rest=True), dict(told='"Terms of the sale"', log=[])),
    ("this week is no place", "copy this week", [(1, "h2")], {}, dict(clip=None, log=[])),
    ("a button in the other window", "press this", [(1, "@print")], {}, dict(did="print")),
    ("its delete button", "delete this", [(1, "@remove")], {}, dict(did="delete order", card="Delete order")),
    ("words in the other window", "copy this", [(1, "@name")], {}, dict(clip="Order 5512 for Lena Horne")),
    ("an entry of its list", "open this one", [(1, "@trip1")], {}, dict(did="opened Porto")),
    ("the other window goes", "close this", [(1, "@name")], {}, dict(did="closed")),
]


class Brain:
    """Writes the same short answer to everything, and keeps what it was told."""
    slow = short = dropped = False; long = 10 ** 9; sees = given = False; cut = 0
    def __init__(self): self.asked, self.lines = [], []
    def warm(self, *a): return self
    def gone(self): return False
    def drop(self): return True
    def close(self): pass
    kill = close
    def ask(self, prompt, on_text=None, picture=None):
        self.asked.append(prompt); text = "\n".join(json.dumps(x) for x in (self.lines or [dict(do="answer", say="It is what it is.")]))
        if on_text: on_text(text + "\n")
        return dict(text=text)


class Clip:
    """A clipboard in memory. The real one is the same on every desktop, so it would be his."""
    def __init__(self): self.past, self.now, self.has = [], ("nothing", 0), ("nothing", "")
    def text(self, text): self.has, self.now, self.past = ("text", text), ("text", len(text)), [text] + [x for x in self.past if x != text]
    def files(self, paths): self.has = self.now = ("files", "\n".join(map(str, paths)))
    def look(self): return self.has
    def close(self): pass


class Room:
    """The whole app on the hidden desktop: its session, the practice page and the practice window. Only the mouse, his ears and the brain are played."""
    def __init__(self, seed):
        import app, parts, system, lab_chrome as lc
        from hands import Hands
        system.Clip = Clip
        self.rng, self.lc, self.home = random.Random(seed), lc, Path(tempfile.mkdtemp(prefix="pointat-", dir=os.environ.get("TERPPILOT_OUT") or None)); parts.NOW = parts.read("none")
        parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"; parts.NOW["addons"].update(use=["pointat", "strokes", "system", "bulk", "draw", "surf"])
        self.brain, self.seen, self.cards, self.yes, self.touched = Brain(), [], [], True, []
        app.Session.new_brain = lambda s, *a, **k: self.brain; app.Session.new_thinker = lambda s, *a, **k: Brain(); app.Session.warm_search = lambda s: None
        self.h = Hands("pointat"); self.h.call("set_agent_cursor_enabled", enabled=False); self.state = self.home / "window.json"; self.window = None
        self.pid, self.hwnd = lc.reuse(self.h, (LAB / "pointat.html").as_uri()); time.sleep(1); self.tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"]); self.mouse = Mouse()
        self.allowed = {self.pid}; self.opens()
        self.s = s = app.Session(lambda **m: self.seen.append(m), self.allowed, self.home / "calls"); s.desktop.front = self.hwnd; s.desktop.watching = False; self.P = s.host.pointat; self.P.trail.where = self.mouse
        def approve(what, item="", many=(), **more):
            self.cards.append(f"{what} {item} {' '.join(map(str, many))} {json.dumps(s.terppilot.card, ensure_ascii=False, default=str)}"); return self.yes
        s.approve = s.host.approve = s.terppilot.approve = approve; touch = s.host.draw.touch; s.host.draw.touch = lambda rect, *a, **k: (self.touched.append((clock(), tuple(rect))), touch(rect, *a, **k))[1]
        s.state = "live"; self.P.began()

    def opens(self):
        from native import u, w
        r = w.RECT(); u.GetWindowRect(w.HWND(self.hwnd), pointat.c.byref(r))
        self.window = subprocess.Popen(["pwsh", "-NoProfile", "-File", str(LAB / "pointat.ps1"), "-State", str(self.state), "-X", str(r.right + 20)], creationflags=0x08000000); self.allowed.add(self.window.pid); end = clock() + 20
        while clock() < end and not self.state.exists(): time.sleep(.1)
        u.SetWindowPos(w.HWND(self.hwnd), w.HWND(1), 0, 0, 0, 0, 0x13); time.sleep(.5)

    js = lambda self, x: self.tab.js(x)
    def form(self):
        for _ in range(40):
            try: return json.loads(self.state.read_text("utf-8-sig"))
            except (OSError, ValueError): time.sleep(.03)

    def place(self, where, inner=.6):
        """A place inside of that thing, not always its middle."""
        if where == "@between": a, b = self.js("where('#shoes')"), self.js("where('h2')"); return (a[0] + a[2] + b[0]) / 2, b[1] + b[3] / 2
        x, y, wd, hd = self.form()["at"][where[1:]] if where[0] == "@" else self.js(f"where({json.dumps(where)})"); wd = min(wd, 260)
        return x + wd * (.5 + inner * self.rng.uniform(-.5, .5)), y + hd * (.5 + inner * self.rng.uniform(-.5, .5))

    def run(self, words, stops, how):
        """He says this and points like that. The words come to the app as they do from the ears here: when he has been quiet for a quarter of a second."""
        s, P = self.s, self.P; self.js(f"again();scrollTo(0,{how.get('scroll', 0)})"); time.sleep(.35); how.get("mark") and self.js(f"getSelection().selectAllChildren(document.querySelector('{how['mark']}'))"); s.host.system.clip.text("nothing yet"); self.brain.asked.clear(); self.cards.clear(); self.touched.clear(); self.yes = not how.get("no")
        P.trail.forget(); P.question = None; begin = 1.1; spoken = said(words, begin)
        if how.get("gap"):                      # between two places he takes his time
            k = stops[1][0]; spoken = [(x, a + how["gap"] * (n >= k), b + how["gap"] * (n >= k)) for n, (x, a, b) in enumerate(spoken)]
        lead, stay, way = how.get("lead", .12), how.get("stay", .3), [(0, .1, *self.place(".card:nth-child(1)" if how.get("scroll") is None else "#far"))]
        if len(stops) > 1 and words.split()[stops[0][0]] in ("these", "of"): spoken = [(x, a + .55 * max(0, n - stops[0][0]), b + .55 * max(0, n - stops[0][0])) for n, (x, a, b) in enumerate(spoken)]
        for n, (k, where) in enumerate(stops):
            a, b = spoken[min(k, len(spoken) - 1)][1:]; a = a + .75 * max(0, k - len(spoken) + 1); come = a - lead + self.rng.uniform(-.05, .05); way.append((come, max(b, come) + (stay if n == len(stops) - 1 else .1), *self.place(where)))
        if how.get("rest"): way = [(0, 1, *way[-1][2:])]
        if how.get("on"): way.append((way[-1][1] + .4, way[-1][1] + 3, *self.place(how["on"])))
        way = hand(way, self.rng, how.get("pad", False), 0 if how.get("rest") else how.get("shake", 1.2)); self.mouse.play(way)
        if how.get("rest"): P.trail.path.extend((clock() - 25 + n / 20, *way[-1][1:]) for n in range(500))
        zero = self.mouse.zero; wait = lambda t: time.sleep(max(0, zero + t - clock())); wait(begin); s.ears.talking = True
        end = spoken[-1][2]; wait(end + .05)
        if how.get("after"): self.js(f"scrollBy(0,{how['after']})")
        wait(end + .25); P.trail.heard([(x, zero + a, zero + b) for x, a, b in spoken]); s.asked = (zero + end, clock()); t = clock(); threading.Timer(.02, lambda: setattr(s.ears, "talking", False)).start()
        r = s.errand(words, 40); shown = next((x for x, _ in self.touched if x >= t), None); time.sleep(.15)
        return r, None if shown is None else 1000 * (shown - t)

    def close(self):
        self.s.state = "off"; self.s.close(); self.window.kill(); self.tab.close(); self.lc.stop()


def cases(seed):
    import shutil
    from native import u
    front, rooms, count, late, wrong = u.GetForegroundWindow(), Room(seed), dict(right=0, wrong=0, asked=0, left=0), [], []
    try:
        s = rooms.s
        for name, words, stops, how, want in CASES:
            was = rooms.form(); had = was["did"] or []; r, ms = rooms.run(words, stops, how); log, clip, form = rooms.js("log"), rooms.s.host.system.clip.look()[1], rooms.form(); did = (form["did"] or [])[len(had):]; told = rooms.brain.asked[0] if rooms.brain.asked else ""; assert isinstance(rooms.s.host.system.clip, Clip)
            lines = " ".join(l for l in told.splitlines() if "his mouse was on" in l or "mouse is on" in l); clip = None if clip == "nothing yet" else clip
            state = "asked" if r["status"] == "ask" else "left" if told else "right"
            acted = bool(log or did or clip or form["note"] != was["note"])
            if "ask" in want: ok = state == "asked" and all(x in r["say"] for x in want["ask"]) and not acted
            elif "front" in want: ok = state == "left" and "Point Room" in told and "in another window" in lines and not acted
            elif "told" in want: ok = want["told"] in lines and not acted
            else: ok = all(dict(log=log == v, clip=clip is None if v is None else clip is not None and clip.endswith(v), note=form["note"] == v, did=did[-1:] == [v], card=any(str(v) in x for x in rooms.cards)).get(k, True) for k, v in want.items())
            bad = not ok and acted; count["wrong" if bad else "asked" if state == "asked" else "left" if state == "left" else "right"] += 1; bad and wrong.append(name)
            if ms is not None and state != "left": late.append(ms)
            check(f"{name}: \"{words}\"" + (f" {ms:.0f} ms" if ms else ""), ok, "" if ok else (r["status"], r["say"], "page", log, "copied", clip, "window", did, form["note"], "cards", rooms.cards, lines, [x["text"] for x in rooms.seen[-6:] if x.get("t") in ("repair", "note")]))
        # the question, and what he answers to it
        for word, answer, end in (("the heading", "the heading", "Autumn sale"), ("something else", "scroll down", None)):
            r, _ = rooms.run("copy this", [(1, "@between")], dict(shake=0)); s.host.system.clip.text("nothing yet"); r = (r, s.errand(answer, 40)); clip = s.host.system.clip.look()[1]; check(f'"The picture or the heading?" {word}', "heading?" in r[0]["say"] and clip == (end or "nothing yet"), (r, clip))
            r = s.errand("the heading", 40); check("and only once", s.host.system.clip.look()[1] == clip, r)
        # an answer that is a press, not a copy: "Paris" after "Paris or Oslo?"
        r, _ = rooms.run("open the one next to it", [(5, ".card:nth-child(2)")], {}); aside = []; t = threading.Thread(target=lambda: aside.append(s.host.awaits("Oslo"))); t.start(); t.join(); r = (r["say"], s.errand("Oslo", 40)); check('"Paris or Oslo?" Oslo is pressed, and what listens knew that it is an answer', aside == [True] and rooms.js("log") == ["card Oslo"] and not rooms.brain.asked, (aside, rooms.js("log"), r))
        # before he answers, new entries come in above and everything moves down
        rooms.run("open the one next to it", [(5, ".card:nth-child(2)")], {}); rooms.js("document.querySelector('.cards').insertAdjacentHTML('beforebegin','<p id=late>'+'<button onclick=\"did(1)\">New</button><br>'.repeat(6)+'</p>')"); time.sleep(.4); r = s.errand("Oslo", 40); check("the page moved before he answered: still Oslo", rooms.js("log") == ["card Oslo"], (rooms.js("log"), r))
        rooms.js("late.remove()"); rooms.run("open the one next to it", [(5, ".card:nth-child(2)")], {}); rooms.js("document.querySelector('.card:nth-child(3)').remove()"); time.sleep(.4); r = s.errand("Oslo", 40); check("it is gone before he answered: nothing is pressed", rooms.js("log") == [], (rooms.js("log"), r)); rooms.js("location.reload()"); time.sleep(1.2)
        # the brain began to read the window in front while he was still talking, and then he pointed into the other one: what it wrote for the first must not be pressed in the second
        rooms.window.kill(); rooms.window.wait(5); rooms.state.unlink(missing_ok=True); rooms.opens(); time.sleep(.5)
        L, front_ = s.terppilot, s.desktop.known(rooms.hwnd); front_.read(); there = s.desktop.known(next(x["window_id"] for x in s.desktop.windows() if x["title"] == "Point Window")); there.read(); bad = next(i for i, r in there.rows.items() if r.get("label") == "Print label")
        rooms.run("what's this", [(1, "@name")], {}); was = len(rooms.form()["did"] or []); answers = [[dict(do="click", id=bad)], [dict(do="answer", say="An order.")]]; ask = rooms.brain.ask
        def writes(prompt, on_text=None, picture=None): rooms.brain.lines = answers.pop(0) if answers else [dict(do="answer", say="An order.")]; return ask(prompt, on_text, picture)
        rooms.brain.ask = writes; r = L.run("what's this", front_, 4, s.desktop, [], head=lambda known: ("what's this", True)); time.sleep(.3); did = (rooms.form()["did"] or [])[was:]; check("read ahead in one window, pointed into the other: the numbers of the first press nothing in the second", did == [] and r["status"] in ("done", "answer"), (did, r)); rooms.brain.ask, rooms.brain.lines = ask, []
        # typed, or said while nobody watched: nothing is taken from the last sentence
        rooms.js("again()"); r = s.errand("open this", 40); check("the same words typed: the brain is asked, and nothing is pressed", r["status"] == "answer" and rooms.js("log") == [], r)
        r, _ = rooms.run("open this", [(1, "#terms")], {}); rooms.js("again()"); r = s.errand("open this", 40); check("and once more by keyboard right after: nothing is pressed", rooms.js("log") == [], r)
        print(f"     {len(CASES)} sentences: {count['right']} done or left alone as they should be, {count['asked']} asked, {count['left']} left to the brain with what the mouse was on, {count['wrong']} wrong presses {wrong}")
        check("no wrong press", not wrong); print(f"     from his words to the outline: {statistics.median(late):.0f} ms, middle of {len(late)}, longest {max(late):.0f} ms")
        check("the window in front stayed", u.GetForegroundWindow() == front)
    finally:
        rooms.close(); shutil.rmtree(rooms.home, ignore_errors=True); shutil.rmtree(rooms.lc.HOME, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["window"]: cases(sys.argv[2] if len(sys.argv) > 2 else "1")
    else: plain()
    print(f"{sum(good)} of {len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)
