"""Several screens: which one he means, where a window lands, and drawings that follow when a screen comes or goes. No model.

    python lab/monitors_test.py                                                  over twenty layouts of two to five screens, made up, and hundreds by chance; no window
    TERPPILOT_LAB=monitors python lab/aside.py lab/monitors_test.py windows         real windows on this PC's own screens, on the hidden desktop, through the real session
"""
import base64, copy, itertools, json, random, sys, time, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import draw, monitors, pc, reflex, scene, system, words
Fake = types.SimpleNamespace; bad = []


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if not ok else ""), flush=True); ok or bad.append(name)
def says(f, *a):
    try: return f(*a)
    except (ValueError, IndexError, pc.Trouble) as e: return str(e)


# ---- screens nobody here has: x, y, wide, high, scale. The first one is the main one --------------------------------------
FHD, QHD, UHD, WIDE, TALL, LAPTOP = (1920, 1080, 1.0), (2560, 1440, 1.0), (3840, 2160, 1.5), (3440, 1440, 1.0), (1080, 1920, 1.0), (2880, 1800, 2.0)
LAYOUTS = {                     # name: (screens, {(on, word): the right one, or words of the refusal})
    "a second one on the right": ([(0, 0, *FHD), (1920, 0, *FHD)], {(0, "right"): 1, (0, "left"): 0, (1, "left"): 0, (1, "right"): 1, (0, "other"): 1, (1, "other"): 0, (0, "second"): 1, (1, "second"): 1, (1, "main"): 0, (0, "top"): "above", (0, "middle"): "middle", (0, "third"): "only 2"}),
    "a second one on the left, below zero": ([(0, 0, *UHD), (-3440, 0, *WIDE)], {(0, "left"): 1, (0, "right"): 0, (1, "right"): 0, (0, "over"): 1, (1, "over"): 0, (0, "second"): 1}),
    "one above": ([(0, 0, *QHD), (320, -1080, *FHD)], {(0, "top"): 1, (0, "upper"): 1, (1, "bottom"): 0, (1, "main"): 0, (0, "left"): "left of", (0, "right"): "right of", (0, "other"): 1}),
    "one below": ([(0, 0, *QHD), (300, 1440, *LAPTOP)], {(0, "bottom"): 1, (0, "below"): 1, (1, "top"): 0, (1, "above"): 0, (1, "left"): "left of"}),
    "a tall one on the right, higher up": ([(0, 0, *QHD), (2560, -300, *TALL)], {(0, "right"): 1, (1, "left"): 0, (0, "top"): "above"}),
    "corner to corner": ([(0, 0, *FHD), (1920, 1080, *FHD)], {(0, "right"): 1, (0, "bottom"): 1, (1, "left"): 0, (1, "top"): 0}),
    "a small one at the left, lower": ([(0, 0, *UHD), (-1280, 1400, 1280, 720, 1.25)], {(0, "left"): 1, (1, "right"): 0, (1, "other"): 0}),
    "three in a row, main in the middle": ([(0, 0, *FHD), (-1920, 0, *FHD), (1920, 0, *FHD)], {(0, "left"): 1, (0, "right"): 2, (2, "left"): 1, (1, "right"): 2, (1, "middle"): 0, (2, "center"): 0, (2, "second"): 1, (0, "third"): 2, (1, "next"): 0, (0, "next"): 2, (2, "next"): 1, (0, "previous"): 1}),
    "three in a row, main at the left": ([(0, 0, *UHD), (3840, 200, *QHD), (6400, -200, *TALL)], {(0, "right"): 2, (2, "left"): 0, (0, "middle"): 1, (0, "second"): 1, (0, "third"): 2, (0, "fourth"): "only 3"}),
    "three in a row, main at the right": ([(0, 0, *LAPTOP), (-2560, 0, *QHD), (-5120, 0, *QHD)], {(0, "left"): 2, (2, "right"): 0, (0, "middle"): 1, (0, "second"): 2}),
    "the laptop under two": ([(0, 0, *FHD), (1920, 0, *FHD), (900, 1080, *LAPTOP)], {(0, "right"): 1, (1, "left"): 0, (0, "bottom"): 2, (2, "left"): 0, (2, "right"): 1, (0, "top"): 0, (1, "top"): 1, (0, "middle"): "in the middle"}),
    "the laptop is the main one, two above": ([(0, 0, *LAPTOP), (-1900, -1440, *QHD), (660, -1440, *QHD)], {(0, "left"): 1, (0, "right"): 2, (0, "top"): 2, (1, "bottom"): 0}),
    "one above the other, and a wide one beside": ([(0, 0, *WIDE), (-1920, -540, *FHD), (-1920, 540, *FHD)], {(0, "right"): 0, (1, "right"): 0, (1, "left"): 1, (2, "left"): 2, (1, "bottom"): 2, (2, "top"): 1}),
    "three above each other": ([(0, 0, *QHD), (0, -1440, *QHD), (0, 1440, *QHD)], {(0, "top"): 1, (0, "bottom"): 2, (1, "bottom"): 2, (0, "left"): "left of"}),
    "a high-resolution one far left, counted another way round by Electron": ([(0, 0, 3840, 2160, 2.0), (-1920, 200, *FHD), (-2000, -1800, *LAPTOP)], {(0, "left"): 1, (1, "top"): 2, (2, "right"): 0}),
    "four in a square": ([(0, 0, *FHD), (1920, 0, *FHD), (0, 1080, *FHD), (1920, 1080, *FHD)], {**{(i, w): j for i in range(4) for j, w in enumerate(("top left", "the top right screen", "lower left", "bottom right"))}, (3, "left"): 2, (0, "right"): 1, (0, "bottom"): 2, (0, "fourth"): 3, (0, "screen 5"): "only 4", (0, "vertical"): "none of your screens is vertical"}),
    "four, their edges a little off": ([(0, 0, *QHD), (2560, 7, *QHD), (-9, -1440, *QHD), (2560, -1433, *QHD)], {(0, "top"): 2, (1, "top"): 3, (0, "top right"): 3, (3, "bottom left"): 0, (0, "right"): 1}),
    "an L": ([(0, 0, *QHD), (2560, 0, *FHD), (0, -1440, *QHD)], {(0, "top"): 2, (0, "right"): 1, (2, "bottom"): 0, (0, "top left"): 2, (0, "top right"): "at the top right"}),
    "a laptop below two: its corner is nobody's": ([(0, 0, *FHD), (1920, 0, *FHD), (900, 1080, *LAPTOP)], {(2, "top left"): 0, (2, "top right"): 1, (0, "bottom left"): "at the bottom left"}),
    "five in a row, a tall one at the end": ([(0, 0, *FHD), (-1920, 0, *FHD), (-3840, 0, *FHD), (1920, 0, *FHD), (3840, -400, *TALL)], {(0, "middle"): 0, (0, "left"): 2, (0, "right"): 4, (0, "vertical"): 4, (0, "my portrait monitor"): 4, (0, "horizontal"): "4 of your screens are", (0, "fifth"): 4, (0, "sixth"): "only 5"}),
    "an ultrawide, a tall one, a laptop": ([(0, 0, *WIDE), (3440, -240, *TALL), (300, 1440, *LAPTOP)], {(1, "my ultrawide"): 0, (0, "the vertical one"): 1, (0, "bottom"): 2, (0, "right"): 1}),
    "three above each other, the middle one": ([(0, 0, *QHD), (100, -1440, *QHD), (-100, 1440, *QHD)], {(1, "middle"): 0, (0, "the middle screen"): 0}),
}


def made_up(layout): return [dict(x=x, y=y, w=wide, h=high, scale=k, main=i == 0, name=f"D{i}") for i, (x, y, wide, high, k) in enumerate(layout)]
def box(s): return s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]
def work(s): a = box(s); return a[0], a[1], a[2], a[3] - round(48 * s["scale"])


print(f"--- {len(LAYOUTS)} layouts")
for name, (layout, wanted) in LAYOUTS.items():
    all_ = made_up(layout); boxes = [box(s) for s in all_]
    assert not any(monitors.shared(a, b) for a, b in itertools.combinations(boxes, 2)), name
    got = {k: says(monitors.which, boxes, 0, *k) for k in wanted}
    check(f"{name}: the screen he means", all(v in got[k] if isinstance(v, str) and isinstance(got[k], str) else got[k] == v for k, v in wanted.items()), {k: (got[k], v) for k, v in wanted.items() if got[k] != v and not (isinstance(v, str) and v in str(got[k]))})
    seen, at = [], 0
    for _ in all_: at = monitors.which(boxes, 0, at, "next"); seen.append(at)
    check(f"{name}: next, again and again, comes to every one", sorted(seen) == list(range(len(all_))), seen)
    wrong = []
    for a, b in itertools.permutations(all_, 2):
        A, B, k = work(a), work(b), b["scale"] / a["scale"]; wide, high = A[2] - A[0], A[3] - A[1]; W, H = B[2] - B[0], B[3] - B[1]
        for what, w, want in (("full", A, B), ("left half", (A[0], A[1], A[0] + wide // 2, A[3]), (B[0], B[1], B[0] + W // 2, B[3])), ("bottom right", (A[0] + wide // 2, A[1] + high // 2, A[2], A[3]), (B[0] + W // 2, B[1] + H // 2, B[2], B[3]))):
            r = monitors.land(w, A, B, k); wrong += [] if all(abs(x - y) < 3 for x, y in zip(r, want)) else [(what, r, want)]
        for w in ((A[0] + 200, A[1] + 100, A[0] + 900, A[1] + 600), (A[0] - 400, A[1] + 100, A[0] + 300, A[1] + 500), (A[2] - 200, A[3] - 200, A[2] + 900, A[3] + 700), (A[0] + 20, A[1] + 20, A[2] - 20, A[3] - 20)):       # free, half on each side, over a corner, nearly full
            for fixed in (False, True):
                r = monitors.land(w, A, B, k, fixed); size = [round((w[2] - w[0]) * k), round((w[3] - w[1]) * k)]
                fits = r[0] >= B[0] and r[1] >= B[1] and (r[2] <= B[2] or fixed and size[0] > W) and (r[3] <= B[3] or fixed and size[1] > H)
                right = all(abs(v - (s if fixed else min(s, room))) < 2 for v, s, room in zip((r[2] - r[0], r[3] - r[1]), size, (W, H))); wrong += [] if fits and right and (monitors.on(boxes, r) == all_.index(b) or r[2] > B[2]) else [(w, r, fixed, B)]
    check(f"{name}: a window fits where it lands, from every screen to every other", not wrong, wrong[:3])

print("--- words")
for text, want in {"left": "left", "the right hand screen": "right", "my second monitor": "second", "monitor two": "second", "screen 1": "first", "display 3": "third", "monitor one": "first", "the one above": "top", "the next one": "next", "over to the left": "left", None: "over", "this": "here", "primary": "main", "the laptop": None, "screen 7": None,
                   "screen 5": "fifth", "my 2nd monitor": "second", "DISPLAY2": "second", 2: "second", "the right one of the two": "right", "the one right above": "top", "all the way to the right": "right", "the other screen on the left": "left", "the top left one": "top left", "the portrait monitor": "vertical",
                   # these once came out as the main one, the second, the fourth: a window went where nobody sent it
                   "the big one": None, "the laptop one": None, "the one with chrome on it": None, "the last one": None, "not the main one": None, "my 4k screen": None, "the 2k monitor": None, "the two screens": None, "all three monitors": None, "both screens": None, "screens 1 and 2": None,
                   "the second one from the left": None, "the next one to the left": None, "to the left of the main one": None}.items():
    check(f"{text!r} is {want}", monitors.word(text) == want, monitors.word(text))
for text, want in {"show me on the left one": "left", "explain how a rocket works on my other screen": "other", "draw a cat on monitor two": "second", "draw a chart of the second one": None, "make a diagram on the second one": None, "draw a big arrow on the left": None, "show me how it works on the screen": None,
                   "put this on the left screen and draw a cat on the right screen": None, "draw it on the screen above": "top", "draw it on the top right": None, "draw it on the top left screen": "top left", "draw a cat on the second monitor from the left": None, "draw a dot on the screen on the top right corner": None, "draw a dot on the screen on the left": "left", "draw it on monitor 12": None, "draw it on monitor five": "fifth"}.items():
    check(f"a drawing, {text!r}: {want}", monitors.said(text) == want, monitors.said(text))
desk = Fake(has=lambda n: n == "discord", running=lambda n: n == "discord"); page = Fake(tabs=[], url="", app="x", body=[])
for text, want in {"put this on the other screen": (None, "other"), "move Discord to the screen on the left": ("discord", "left"), "move it to monitor two": (None, "second"), "put this on the top screen": (None, "top"), "put this on my bottom monitor": (None, "bottom"), "move Discord to the screen above": ("discord", "top"), "drag this to the middle screen": (None, "middle"), "put this on the vertical monitor": (None, "vertical"), "move this to the bottom left screen": (None, "bottom left"), "move it to screen five": (None, "fifth")}.items():
    r = reflex.find(text, page, lambda: [], desk); check(f"{text!r}", r and (r.kind, r.value) == ("move", want), r)
for text in ("drag this to the top one", "put it in the middle one", "move Discord to the third one", "send this to the previous one", "move this to the vertical one", "drag this to the bottom left one"): check(f"{text!r} can be about a row or a column: not for the windows", (r := reflex.find(text, page, lambda: [], desk)) is None, r)
for text in ("move this to my big monitor", "put it on the laptop screen", "put this on both screens", "move this to the second screen from the left"): check(f"{text!r}: not by a reflex", (r := reflex.find(text, page, lambda: [], desk)) is None, r)
named = [f"{a}{w} {b}" for a in ("", "the ", "my ") for w in monitors.WHICH.split("|") for b in ("screen", "monitor", "one")] + [f"the {v} {h} screen" for v in ("top", "upper", "bottom", "lower") for h in ("left", "right")] + [f"{b} {c}" for b in ("screen", "monitor", "display") for c in (*monitors.COUNT, *"123456", "number two", "on the left", "to my right", "on the top left", "above", "below", "in the middle")]
check("every way of naming one that the short commands know has a meaning", not (lost := [n for n in named if not monitors.re.fullmatch(monitors.NAME, n) or monitors.word(n) is None]), lost)
one = [(1, None, None, True)]; check("one screen: that is the main one, and there is no other", pc.pick_screen(one, 1, "main") is one[0] and "only one" in str(says(pc.pick_screen, one, 1, "other")))
check("a screen nobody knows is said, not guessed", "do not know which screen" in str(says(monitors.which, [(0, 0, 9, 9), (9, 0, 18, 9)], 0, 0, "laptop")))
S = system.System.__new__(system.System); S.kept, S.host, S.found, S.fresh = dict(done=[], layouts={}), Fake(), [], 0; S.match = lambda n, but=(): n in ("discord", "chrome")
for text, want in {"put discord on the left half of my right monitor": dict(act="snap", to="left", app="discord", screen="right"), "snap this left on the other screen": dict(act="snap", to="left", screen="other"), "put chrome and discord side by side on the second screen": dict(act="arrange", apps=["chrome", "discord"], screen="second"),
                   "take a screenshot of the left screen": dict(act="shot", of="left"), "snap discord right": dict(act="snap", to="right", app="discord"), "put the sound on my second monitor": dict(act="output", to="second monitor")}.items():
    r = S.quick(text, page); check(f"{text!r}", r == dict(do="sys", **want), r)

print("--- saved layouts and undo")
THREE = [(-1920, 0, 0, 1080), (0, 0, 1920, 1080), (1920, 0, 3840, 1080)]; now_ = [THREE[0], (0, 0, 2560, 1440), (2560, 0, 4480, 1080)]
check("a layout: the main one has another size, so its right neighbour moved: two alike do not both go to the left one", (g := [monitors.again(dict(screen=list(b), n=i, main=i == 1), now_, 1) for i, b in enumerate(THREE)]) == [0, 1, 2], g)
L = [box(s) for s in made_up(LAYOUTS["three in a row, main in the middle"][0])]; row = lambda b, n, main=False: dict(screen=list(b), n=n, main=main)
check("a layout: the same screen", monitors.again(row(L[1], 0), L, 0) == 1); check("its screen stands on the other side now", monitors.again(row((-1920, 0, 0, 1080), 0), [(0, 0, 2560, 1440), (2560, 0, 4480, 1080)], 0) == 1)
check("its screen is gone: the main one", monitors.again(row((1920, 0, 3840, 1080), 2), L[:2], 0) == 0); check("main stays main", monitors.again(row((0, 0, 1280, 720), 1, True), L, 0) == 0)
check("two screens became one: what stood on the left one, the second in the list, comes to the only one there is", monitors.again(row((-1920, 0, 0, 1080), 0), [(0, 0, 1920, 1080)], 0) == 0)
check("a layout from the laptop beside the main screen, and only the laptop is left", says(monitors.again, row((-1920, 0, 0, 1080), 0), [(0, 0, 1920, 1080)], 0) == 0)
there = []; was = system.put, system.lift, system.until, system.undo.look, pc.screens, system.u.IsWindow; RECT = lambda b: Fake(left=b[0], top=b[1], right=b[2], bottom=b[3])
system.put, system.lift, system.until, system.undo.look, pc.screens, system.u.IsWindow = lambda h, b, s=None: there.append(tuple(b)), lambda h: None, lambda *a: True, lambda h: (h, "normal", (0, 0, 1, 1), None), lambda: [(1, RECT((0, 0, 1920, 1080)), RECT((0, 0, 1920, 1032)), True)], lambda h: True
system.restore([(1, "normal", (2000, 100, 2900, 700), None), (2, "normal", (-300, 50, 600, 650), None)]); system.put, system.lift, system.until, system.undo.look, pc.screens, system.u.IsWindow = was
check("undo, and the screen is gone: the window comes where he can reach it; one half outside goes back exactly", there == [(-300, 50, 600, 650), (1020, 100, 1920, 700)], there)


# ---- any screens at all: pushed together by chance, as Windows allows it: they touch and never overlap ------------------
def by_chance(r):
    out, many = [(0, 0, *r.choice(KINDS))], r.randint(2, 5)
    for _ in range(100):
        if len(out) == many: break
        (x, y, wide, high, _), (w, h, k) = r.choice(out), r.choice(KINDS); off = r.choice((0, 0, r.randint(-11, 11), r.randint(-900, 900)))
        one = r.choice([(x + wide, y + off), (x - w, y + off), (x + off, y + high), (x + off, y - h)])
        if not any(monitors.shared((*one, one[0] + w, one[1] + h), (a, b, a + c, b + d)) for a, b, c, d, _ in out): out.append((*one, w, h, k))
    return out


print("--- by chance")
KINDS = [FHD, (1920, 1080, 1.25), (1920, 1080, 1.5), QHD, UHD, (3840, 2160, 2.0), WIDE, (5120, 1440, 1.0), TALL, (1440, 2560, 1.5), LAPTOP, (1280, 720, 1.0)]; r = random.Random(7); wrong = {n: [] for n in ("which", "side", "round", "land", "edge", "plug")}; sizes = set()
SAID = [None, "", "left", "right", "top", "bottom", "top left", "top right", "bottom left", "bottom right", "middle", "main", "other", "next", "previous", "over", "this", *monitors.ORDER, "vertical", "landscape", "ultrawide", "my big monitor", "laptop screen", "both screens", 3, "the one"]
for _ in range(600):
    all_ = made_up(by_chance(r)); boxes = [box(s) for s in all_]; every = range(len(all_)); sizes.add(len(all_)); order = r.sample(every, len(all_)); mixed = [boxes[i] for i in order]
    for now, name in itertools.product(every, SAID):
        got = says(monitors.which, boxes, 0, now, name)
        if not (type(got) is int and got in every or type(got) is str and got.startswith(("I do not know which screen", "there ", "none of", *"123456"))): wrong["which"].append((boxes, now, name, got))
        elif type(got) is int:
            b, k, last = boxes[got], name in ("top", "bottom"), name in ("right", "bottom")
            if name in ("left", "right", "top", "bottom") and not any((boxes[o][k + 2] <= b[k] + 12 if last else b[k + 2] <= boxes[o][k] + 12) for o in every if o != got): wrong["side"].append((boxes, now, name, got))
            again_ = says(monitors.which, mixed, order.index(0), order.index(now), name)               # Windows may list them in any order
            if type(again_) is not int or order[again_] != got: wrong["side"].append((boxes, now, name, got, again_, order))
    if any(monitors.which(boxes, 0, monitors.which(boxes, 0, i, "next"), "previous") != i for i in every): wrong["round"].append(boxes)
    a, b = r.sample(every, 2); A, B, k = work(all_[a]), work(all_[b]), all_[b]["scale"] / all_[a]["scale"]; W, H = A[2] - A[0], A[3] - A[1]
    for _ in range(20):
        wide, high = r.randint(120, W), r.randint(80, H); x, y = r.randint(A[0] - wide // 2, A[2] - wide // 2), r.randint(A[1], A[3] - high // 2); w_ = [x, y, x + wide, y + high]
        for i, j in ((0, 2), (1, 3)):
            if (e := r.choice(("low", "high", "both", "", "", ""))): size = w_[j] - w_[i]; w_[i], w_[j] = (A[i], A[i] + size) if e == "low" else (A[j] - size, A[j]) if e == "high" else (A[i], A[j])
        got = monitors.land(w_, A, B, k); fixed = monitors.land(w_, A, B, k, True)
        if not (B[0] <= got[0] < got[2] <= B[2] and B[1] <= got[1] < got[3] <= B[3] and monitors.on(boxes, got) == b and monitors.on(boxes, (*fixed[:2], fixed[0] + 1, fixed[1] + 1)) == b): wrong["land"].append((w_, A, B, k, got, fixed))
        if any(w_[i] == A[i] and got[i] != B[i] or w_[i + 2] == A[i + 2] and got[i + 2] != B[i + 2] for i in (0, 1)): wrong["edge"].append((w_, A, B, k, got))
    named_ = [dict(s, name=f"D{i}") for i, s in enumerate(all_)]; out = r.choice(every); left = [s for s in named_ if s is not named_[out]]; r.shuffle(left); moved_ = [dict(s, x=s["x"] + 50) for s in left]
    gone, back = monitors.same(named_, moved_), monitors.same(moved_, named_)
    if out in gone or any(named_[i]["name"] != moved_[j]["name"] or back[j] != i for i, j in gone.items()) or len(gone) != len(left): wrong["plug"].append(("same", boxes, out))
    rows = [dict(screen=list(v), n=i, main=i == 0) for i, v in enumerate(boxes)]; less = [v for i, v in enumerate(boxes) if i != out or i == 0]
    if [monitors.again(x, boxes, 0) for x in rows] != list(every) or any(not 0 <= (g := monitors.again(x, less, 0)) < len(less) or tuple(x["screen"]) in less and less[g] != tuple(x["screen"]) for x in rows): wrong["plug"].append(("again", boxes, out))
for what, name in dict(which="every word gives a screen or a sentence", side="a side is a side, whatever the order Windows lists them in", round="next and previous undo each other", land="a window lands wholly on its screen", edge="and what was at an edge is at that edge", plug="a plug pulled and put back: every screen is itself again").items(): check(f"600 desks of {min(sizes)} to {max(sizes)} screens: {name}", not wrong[what], wrong[what][:1])


class Desk:
    """One window, the way pc.shift() sees Windows."""
    def __init__(self, all_, at): self.all, self.at, self.full = [(i + 1, RECT(box(s)), RECT(work(s)), i == 0) for i, s in enumerate(all_)], tuple(at), False; self.scales = {i + 1: s["scale"] for i, s in enumerate(all_)}
    def IsZoomed(self, h): return self.full
    def IsIconic(self, h): return False
    def GetWindowLongW(self, h, i): return 0x40000
    def ShowWindowAsync(self, h, how): self.full = how == 3
    def put(self, h, b, s=None): self.at = tuple(b); return 0, 0
    def go(self, where):
        was = pc.u, pc.screens, pc.screen_of, pc.scale_of, pc.covers, system.rect, system.put
        pc.u, pc.screens, pc.scale_of, pc.covers, system.rect, system.put = self, lambda: self.all, lambda s: self.scales[s[0]], lambda h: False, lambda h, *_: self.at, self.put; pc.screen_of = lambda h: self.all[monitors.on([pc.edges(s[1]) for s in self.all], self.at)][0]
        try: pc.shift(1, where)
        finally: pc.u, pc.screens, pc.screen_of, pc.scale_of, pc.covers, system.rect, system.put = was


off = []
for _ in range(400):
    all_ = made_up(by_chance(r)[:2]); A = work(all_[0]); wide, high = r.randint(200, A[2]), r.randint(150, A[3]); x, y = r.choice((0, A[2] - wide, r.randint(0, A[2] - wide))), r.choice((0, A[3] - high, r.randint(0, A[3] - high))); d = Desk(all_, (x, y, x + wide, y + high)); d.full = full = r.random() < .2; start = d.at
    d.go("other"); there = d.at; d.go("other"); off += [] if there != start and d.at == start and d.full == full else [(all_, start, there, d.at)]
check("to the other screen and back: exactly where it was, also what is narrow at an edge or did not fit over there", not off, (len(off), off[:1]))
d = Desk(made_up([(0, 0, *WIDE), (3440, 0, *FHD)]), (0, 0, 700, 1392)); d.go("right"); d.at = (d.at[0] + 300, 100, d.at[0] + 1000, 700); d.go("left"); check("moved by hand over there: it comes back as it is now, not as it was", d.at[2] - d.at[0] == 700 and d.at[0] > 100, d.at)


# ---- drawings, with pages that behave like the ones of the shell ---------------------------------------------------------
class Pages:
    """What the drawing pages have on them, one per screen. As in shell/main.js, a page is loaded anew when its number or scale changed, and then asks for what is on it."""
    def __init__(self, screens): self.all, self.on, self.d, self.said, self.order = screens, {s["name"]: {} for s in screens}, None, "", ""; self.numbers = {s["name"]: s["id"] for s in self.screens()}
    def screens(self): return [dict(s, id=i) for i, s in enumerate(sorted(self.all, key=lambda s: (not s["main"], s["x"], s["y"])))]
    def push(self, **m):
        if m["t"] != "draw" or m.get("screen") is None: return
        name = next((n for n, i in self.numbers.items() if i == m["screen"]), None)
        if name is None: return
        if m["op"] == "add":
            for g in m["groups"]: self.on[name][g["id"]] = copy.deepcopy(g)
            m["seq"] and self.d.clicked(dict(t="draw done", screen=m["screen"], seq=m["seq"], n=sum(len(g["parts"]) for g in m["groups"])))
        elif m["op"] == "gone": [self.on[name].pop(i, None) for i in (list(self.on[name]) if m["ids"] == "*" else m["ids"])]
        elif m["op"] == "move": [self.on[name][i].update(dx=dx, dy=dy, show=show) for i, dx, dy, show in m["moves"] if i in self.on[name]]
    def change(self, screens):
        """Somebody pulls a plug. The pages follow a moment later."""
        old = {s["name"]: (s["id"], s["scale"]) for s in self.screens()}; self.all = screens; now = {s["name"]: (s["id"], s["scale"]) for s in self.screens()}
        self.d.touch((1, 1, 5, 5))              # it notices whenever it draws; the pages are still the old ones
        self.numbers = {n: i for n, (i, _) in now.items()}; anew = [n for n in now if now[n] != old.get(n)]
        self.on = {n: {} if n in anew else self.on[n] for n in now}; self.d.clicked(dict(t="shell up"))
        for n in anew: self.d.clicked(dict(t="draw ready", screen=now[n][0]))
    def boxes(self):
        """Every piece that can be seen, in the pixels of all screens together."""
        out = []
        for s in self.screens():
            for g in self.on[s["name"]].values():
                b = scene.box_of_all(g["parts"]); out.append((s["name"], tuple(round(v + d) for v, d in zip(b, (s["x"] + g["dx"], s["y"] + g["dy"]) * 2))))
        return out
    log = shell = know = lambda self, *a, **k: None
    brain = lambda self, kind: Fake(warm=int)


def pen(layout, window=(100, 100, 900, 700)):
    h = Pages(made_up(layout)); draw.frame = lambda hwnd: tuple(at); at = list(window); h.d = d = draw.Draw(h); draw.Glue.seen = lambda self, rects: True; d.follow = lambda: None; h.window = at; return h, d


def inside(h): return all(b[0] >= a[0] - 1 and b[1] >= a[1] - 1 and b[2] <= a[2] + 1 and b[3] <= a[3] + 1 for n, b in h.boxes() for a in [box(next(s for s in h.all if s["name"] == n))])
BOARD = [dict(k="flow", nodes=[["a", "Browser"], ["b", "Server"]], edges=[["a", "b", "asks"]])]; row_ = lambda i, x, y: dict(id=i, label=f"Save {i}", role="Button", frame=dict(x=x, y=y, w=100, h=40))
def win(*rows): return Fake(at=dict(window_id=1), body=None, rows={r["id"]: r for r in rows})
def ring(b, x, y): return b[0] < x and b[1] < y and b[2] > x + 100 and b[3] > y + 40 and b[2] - b[0] < 260


print("--- drawings")
for name, (layout, _) in LAYOUTS.items():
    all_ = made_up(layout); a, wrong = box(all_[0]), []
    for s in all_[1:]:                          # a window half on each: a button on this side and one on that
        b = box(s); ax, ay, bx, by = (a[0] + a[2]) // 2, (a[1] + a[3]) // 2, (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
        h, d = pen(layout, (min(ax, bx) - 200, min(ay, by) - 200, max(ax, bx) + 300, max(ay, by) + 300)); d.serve(dict(do="draw", shapes=[dict(k="ring", on=1), dict(k="ring", on=2)]), win(row_(1, ax, ay), row_(2, bx, by)))
        got = dict(h.boxes()); wrong += [] if set(got) == {"D0", s["name"]} and ring(got["D0"], ax, ay) and ring(got[s["name"]], bx, by) else [(s["name"], got)]
    check(f"{name}: a window half on each, both rings where their buttons are", not wrong, wrong[:2])
    wrong = []
    for gone in all_:                           # any one of them is unplugged; if it was the main one, another becomes that
        h, d = pen(layout, box(gone)); d.serve(dict(do="draw", shapes=BOARD), win()); full = len(h.boxes()); batch, at = d.batch, d.map[next(s["id"] for s in d.map if s["name"] == gone["name"])]
        left = [dict(s) for s in all_ if s is not gone]; ox, oy = (left[0]["x"], left[0]["y"]) if gone["main"] else (0, 0); left = [dict(s, x=s["x"] - ox, y=s["y"] - oy, main=i == 0) for i, s in enumerate(left)]
        h.change(left); on = {n for n, _ in h.boxes()}; wrong += [] if len(h.boxes()) == full and on == {left[0]["name"]} and inside(h) else [(gone["name"], "after", len(h.boxes()), full, h.boxes()[:2])]
        d.put([dict(id="late", k="text", parts=[dict(k="text", v="x", x=gone["w"] - 30, y=gone["h"] - 30, s=20, w=10, at="start", c="lime", b=400, f="ui", t=0, ms=1)])], at, batch=batch)          # the lesson goes on
        wrong += [] if len(h.boxes()) == full + 1 and {n for n, _ in h.boxes()} == on and inside(h) else [(gone["name"], "goes on", h.boxes()[-1])]
        h.change(all_); wrong += [] if len(h.boxes()) == full + 1 and inside(h) else [(gone["name"], "plugged in again", h.boxes()[:2])]
    check(f"{name}: unplugged in the middle of a drawing, it goes on where he can see it", not wrong, wrong[:2])

def lands(*said, more="", at=(100, 100, 900, 700)):
    """On which of two screens a drawing comes when the planner names none. said: his requests, the last one is this one. more: what he added after the first step."""
    h, d = pen([(0, 0, *FHD), (1920, 0, *FHD)], at); talk = [x for t in said for x in ("user: " + t, "assistant: Here it is.")][:-1]
    h.goal, h.order = f"{said[-1]} {more}".strip(), words.order(said[-1], talk[-8:]); d.serve(dict(do="draw", shapes=BOARD), win())
    return " ".join(sorted({dict(D0="left", D1="right")[n] for n, _ in h.boxes()}))
LEFT, RIGHT, SEEN = "Explain the water cycle with a diagram on the left screen", "Explain the water cycle with a diagram on the right screen", "What is visible on the left screen?"
for said, want in {(LEFT, "Could you do that again on the right screen?"): "right", (RIGHT, "Do it again on my left monitor please"): "left", (SEEN, RIGHT, "Can you do that again?"): "right", (RIGHT, SEEN, "Can you do that again?"): "right", (LEFT, RIGHT, "again"): "right", (RIGHT, LEFT, "again"): "left",
                   (RIGHT, "thanks", "Do it once more"): "right", (RIGHT, "Can you do that again?"): "right", (RIGHT, "Do that again, there is a typo here"): "right", (LEFT, RIGHT, "Do that again on this screen"): "left", (LEFT, RIGHT, "Do it again here"): "left", (LEFT, RIGHT, "Do it again, here"): "left", (LEFT, RIGHT, "Do it again, here is a typo"): "right", (LEFT, RIGHT, "Do it again, here\u2019s the new data"): "right", (RIGHT, "Draw an arrow", "again"): "right", (RIGHT, "Explain how a rocket works with a diagram"): "left", (SEEN, RIGHT): "right"}.items():
    check(f"{' / '.join(said)}: on the {want} one", lands(*said) == want, lands(*said))
check("the other way round, with his window on the right one", lands(RIGHT, "Do that again on the left screen", at=(2100, 100, 2900, 700)) == "left" and lands(LEFT, RIGHT, "Do that again on this screen", at=(2100, 100, 2900, 700)) == "right" and lands(LEFT, "What time is it?", at=(2100, 100, 2900, 700)) == "right")
check("he names it after the first step has run", lands("Use my notes to explain the water cycle with a diagram", more="on the right screen") == "right")
h, d = pen([(0, 0, *FHD), (1920, 0, *FHD)]); d.serve(dict(do="draw", shapes=BOARD, screen="right"), win()); h.goal = "Do that again, but simpler"; h.order = words.order(h.goal, ["user: " + x for x in (RIGHT, "Draw an arrow on the left screen", h.goal)])
check("a change stays where the diagram is, whatever he named before", d.place(dict(change="simpler"), win(), d.batch)["name"] == "D1"); h.goal = h.order = "Make it simpler on the left screen"; check("  but not when he names one now", d.place(dict(change="simpler"), win(), d.batch)["name"] == "D0")
h.goal = h.order = "Make it simpler on this screen"; check("  and this screen is the one his window is on", d.place(dict(change="simpler"), win(), d.batch)["name"] == "D0"); h.goal = h.order = "Make it simpler"
check("  also when the planner says here or this, and without any it stays", [d.place(dict(change="simpler", **more), win(), d.batch)["name"] for more in (dict(screen="here"), dict(screen="this"), {}, dict(screen="right"))] == ["D0", "D0", "D1", "D1"])
check("the most recent drawing may name a display", lands(LEFT, "Draw a diagram on the right display", "again") == "right")
check("an amended destination supersedes the original", lands(LEFT, RIGHT, "again on the left screen", more="actually on the right monitor") == "right" and lands(RIGHT, LEFT, "again on the right screen", more="instead on the left monitor", at=(2100, 100, 2900, 700)) == "left")
check("a negative is no new destination", lands(LEFT, "again on the right screen", more="not on the left screen") == "right")
h, d = pen([(0, 0, *FHD), (1920, 0, *FHD)])
h.order, h.goal = LEFT, LEFT + ", actually on the right screen"
check("a planner still pointing left is stale", d.place(dict(screen="left"), win())["name"] == "D1")
h.goal = LEFT + ", actually on the third screen"
check("a correction to a missing screen never falls back to the old choice", "only 2" in str(says(d.serve, dict(do="draw", shapes=BOARD, screen="left"), win())) and not h.boxes())
h, d = pen([(0, 0, *FHD)])
h.goal = h.order = "Draw a diagram on the second screen"
check("the only screen cannot substitute for a missing second screen", "only 1" in str(says(d.serve, dict(do="draw", shapes=BOARD), win())) and not h.boxes())
h, d = pen([(0, 0, *FHD), (1920, 0, *FHD)])
first = "Draw the water cycle"
h.terppilot = Fake(goal_split=len(first))
h.goal = h.order = first + " on the right screen"
check("when the order grew with the goal, the added destination still wins", d.place(dict(screen="left"), win())["name"] == "D1")
h.goal = h.order = first + " on the third screen"
check("an unavailable added destination cannot reuse the plan", "only 2" in str(says(d.serve, dict(do="draw", shapes=BOARD, screen="left"), win())) and not h.boxes())
first = "Draw it, actually on the right monitor"
h.terppilot.goal_split = len(first)
h.goal = h.order = first + " make it blue"
check("adding a colour keeps the earlier correction", d.place(dict(screen="left"), win())["name"] == "D1")
h, d = pen([(0, 0, *FHD)])
h.goal = h.order = "Draw a diagram on the main screen"
check("a single main screen remains available", d.place({}, win())["name"] == "D0")

three = LAYOUTS["three in a row, main in the middle"][0]


def pointed_moves():
    """A single piece moves by pointing. A later request can still move the drawing as a whole."""
    import pointat

    def split(layout, start, end):
        h, d = pen(layout)
        backs = []
        h.addons, h.terppilot = dict(draw=d), Fake(past=Fake(add=lambda kind, name, back: backs.append(back)))
        d.batch = 1
        a, b = d.map[start], d.map[end]
        d.put([dict(id=str(x), k="box", parts=[dict(k="pane", x=x, y=100, w=100, h=80)]) for x in (100, 400)], a)
        one = Fake(ours=d.made[1], point=(a["x"] + 440, a["y"] + 120))
        to = Fake(point=(b["x"] + 640, b["y"] + 220))
        pointat.Pointat(h).redraw(Fake(act="put", what=[one], to=to), one)
        return h, d, backs.pop()

    for target, screen in (("right", "D2"), ("main", "D0"), ("left", "D1")):
        h, d, undo_point = split(three, 0, 1)
        before = sorted(h.boxes())
        d.serve(dict(do="draw", to=target), None)
        check(f"a split drawing goes to {target} without leaving a copy", len(h.boxes()) == 2 and {n for n, _ in h.boxes()} == {screen} and inside(h), h.boxes())
        d.serve(dict(do="draw", undo=True), None)
        check(f"undo the move to {target}: each piece back on its own screen", sorted(h.boxes()) == before, h.boxes())
        undo_point()
        check("undo the pointing too", sorted(h.boxes()) == [("D0", (100, 100, 200, 180)), ("D0", (400, 100, 500, 180))], h.boxes())

    h, d, _ = split([(0, 0, *FHD), (-2560, 0, *QHD), (1920, 0, *TALL)], 0, 1)
    before = sorted(h.boxes())
    d.serve(dict(do="draw", to="right"), None)
    check("both pieces fit on the portrait monitor", len(h.boxes()) == 2 and {n for n, _ in h.boxes()} == {"D2"} and inside(h), h.boxes())
    d.serve(dict(do="draw", undo=True), None)
    check("each fit is reversed on its own monitor", sorted(h.boxes()) == before, h.boxes())

    h, d, undo_point = split(three, 2, 0)
    h.change([s for s in h.all if s["name"] != "D1"])     # D2 now has number 1
    undo_point()
    check("undo after renumbering finds the original monitor", sorted(h.boxes()) == [("D2", (2020, 100, 2120, 180)), ("D2", (2320, 100, 2420, 180))], h.boxes())
    h, d, undo_point = split([(0, 0, *FHD), (-2560, 0, *QHD), (1920, 0, *FHD)], 1, 2)
    h.change([s for s in h.all if s["name"] != "D1"])     # D2 takes the old number of the unplugged screen
    undo_point()
    check("undo after unplugging fits both pieces to the main screen", sorted(h.boxes()) == [("D0", (75, 75, 150, 135)), ("D0", (300, 75, 375, 135))], h.boxes())
    h, d, _ = split(three, 0, 2)
    d.serve(dict(do="draw", to="left"), None)
    h.change([s for s in h.all if s["name"] != "D1"])
    d.serve(dict(do="draw", undo=True), None)
    check("the batch still comes apart after its destination goes away", sorted(h.boxes()) == [("D0", (100, 100, 200, 180)), ("D2", (2520, 200, 2620, 280))], h.boxes())


pointed_moves()
h, d = pen(three, (-1900, 0, -900, 900)); d.serve(dict(do="draw", shapes=[dict(k="ring", on=1)]), win(row_(1, -1500, 300))); d.serve(dict(do="draw", shapes=[dict(k="box", text="hi", x=800, y=500)]), None)
h.change([dict(s) for s in made_up(three) if s["name"] != "D2"]); check("another screen goes: a ring stays on its button, a box where it was", (g := h.boxes())[0][0] in "D0D1" and any(n == "D1" and ring(b, -1500, 300) for n, b in g) and len(g) == 2, g)
h, d = pen(three); w = win(row_(1, 300, 300)); d.serve(dict(do="draw", shapes=[dict(k="ring", on=1), dict(k="arrow", **{"from": [100, 100], "to": [600, 500], "in": "window"})]), w); old = dict(ring=h.boxes()[0][1], arrow=h.boxes()[1][1])
for m in list(d.made): d.redo(m, [tuple(v + 1920 * (i % 2 == 0) for i, v in enumerate(r)) for r in m["glue"].first])
g = h.boxes(); check("the window goes to the next screen: ring and arrow go with it", {n for n, _ in g} == {"D2"} and ring(g[0][1], 2220, 300) and all(abs(x - y - (1920, 0)[i % 2]) < 2 for i, (x, y) in enumerate(zip(g[1][1], old["arrow"]))), (g, old))

print("--- \"show me on the left one\"")
h, d = pen(three); h.said = h.order = "show me on the left one"; d.serve(dict(do="draw", shapes=BOARD), win()); check("a drawing goes to the screen he names", {n for n, _ in h.boxes()} == {"D1"} and inside(h), h.boxes()); first = sorted(b for _, b in h.boxes())
h.said = h.order = ""; q = d.quick("move the diagram to my right screen", None); check("\"move the diagram to my right screen\"", q == dict(do="draw", to="right"), q); d.serve(q, None); check("it does, as a whole", {n for n, _ in h.boxes()} == {"D2"} and len(h.boxes()) == len(first) and inside(h), h.boxes()); check("and is told so", d.told(q) == "Moved the drawing")
d.serve(dict(do="draw", undo=True), None); check("undo: back where it was, not wiped", sorted(b for _, b in h.boxes()) == first, h.boxes()); d.serve(dict(do="draw", undo=True), None); check("undo once more: gone", not h.boxes(), h.boxes())
check("nothing of ours is up: that is about something of his", d.quick("move the diagram to my right screen", None) is None); d.serve(dict(do="draw", shapes=BOARD), win()); check("\"put it on the left screen\" is about the window", d.quick("put it on the left screen", None) is None); check("\"show it on the left one\" is about the drawing", d.quick("show it on the left one", None) == dict(do="draw", to="left"))
h, d = pen(LAYOUTS["one above"][0]); h.said = h.order = "draw a box on the left screen"; check("there is no left one: said, nothing drawn", "left of" in str(says(d.serve, dict(do="draw", shapes=[dict(k="box", text="x")]), None)) and not h.boxes())
h.said = h.order = "circle save on my left monitor"; d.serve(dict(do="draw", shapes=[dict(k="ring", on=1)]), win(row_(1, 300, 300))); check("but a mark goes where its thing is, whatever he calls that screen", [n for n, _ in h.boxes()] == ["D0"], h.boxes())
h, d = pen(three); at = d.map[0]; d.script = dict(batch=1); d.batch = 1; d.put([dict(id="board", k="board", parts=[scene.Scene(dict(screen=(0, 0, 1920, 1080)), 1, board=True).plate(100, 100, 900, 700)])], at); d.serve(dict(do="draw", to="left"), None)
check("a diagram that was moved is changed where it is, not where his window is", d.place(dict(change="simpler"), win(), 1)["name"] == "D1" and d.place(dict(diagram="x"), win())["name"] == "D0" and d.place(dict(diagram="x", to="right"), win())["name"] == "D2")
d.put([dict(id="t", k="text", parts=[dict(k="text", v="x", x=300, y=300, s=20, w=200, at="start", c="lime", b=400, f="ui", t=0, ms=1)])], at, batch=1); h.change([dict(s, w=1280, h=720) if s["name"] == "D1" else s for s in h.all]); was = d.made[-1]["parts"][0]["x"]; d.trim(1, 20)
check("moved, its screen made smaller, then its board cut to size: it is still around the words", (b := next(m for m in d.made if m["k"] == "board")["parts"][0]) and was - 21 <= b["x"] <= was - 19 and b["w"] < 200 and d.made[-1]["screen"] == 1, (b, was))
h, d = pen(LAYOUTS["a second one on the left, below zero"][0], (-1000, 200, 1000, 1400)); h.said = h.order = "explain this on my left screen"; lit = lambda x: {"k": "ring", "in": "window", "on": [x, 100, 50, 20]}          # a lesson about a window half on each, the board on the left one
h.hands = Fake(call=lambda *a, **k: dict(ok=True, image=base64.b64encode(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + (1000).to_bytes(4, "big") + (600).to_bytes(4, "big") + bytes(40)).decode())); h.say = h.log
h.brain = lambda kind: Fake(warm=int, close=int, ask=lambda ask, feed, picture: feed(json.dumps(dict(say="", draw=[lit(100), lit(700), dict(k="box", text="hi", x=500, y=300)])) + "\n"))
d.serve(dict(do="draw", explain="this", title="This", about="screen"), win()); d.lesson.over.wait(20); g = h.boxes(); rings = [(n, b) for n, b in g if b[2] - b[0] < 260 and b[3] - b[1] < 260 and 300 < b[1] < 480 and (b[0] < -700 < b[2] or b[0] < 450 < b[2])]
check("a lesson: the board on the screen he names, each ring on its thing", d.lesson.over.is_set() and any(n == "D1" and ring(b, -800, 400) for n, b in rings) and any(n == "D0" and ring(b, 400, 400) for n, b in rings) and any(n == "D1" and b[2] - b[0] > 1000 and b[0] < -2000 for n, b in g) and inside(h), g); d.closed = True; d.clear()
p = dict(k="text", v="x", x=10, y=20, s=20, w=30, r=[90, 10, 20], at="start"); check("words that stand askew turn around the same point", scene.moved(p, 2, 5, 7) == dict(p, x=25, y=47, s=40, w=60, r=[90, 25, 47]), scene.moved(p, 2, 5, 7))


# ---- real windows, on the hidden desktop -----------------------------------------------------------------------------------
def windows():
    import subprocess, tempfile
    import soak_test as soak, rightplace_test as right, app, parts
    at = pc.screens(); print("    ", len(at), "screens:", [(pc.edges(s[1]), pc.scale_of(s)) for s in at])
    FORMS = r"""Add-Type -AssemblyName System.Windows.Forms; Add-Type 'using System.Runtime.InteropServices; public class A { [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(System.IntPtr v); }'; [void][A]::SetProcessDpiAwarenessContext([IntPtr](-4))
function F($t, $x, $w, $h) { $f = New-Object Windows.Forms.Form; $f.Text = $t; $f.StartPosition = 'Manual'; $f.SetBounds($x, 200, $w, $h); $f }
$a = F 'Alpha Notes' 300 900 600; $b = F 'Fixed Tool' 500 640 420; $b.FormBorderStyle = 'FixedDialog'; $c = F 'Stubborn Chat' 700 1400 700; $c.MinimumSize = New-Object Drawing.Size 1400, 400
$a, $b, $c | ForEach-Object { $_.Show() }; [Windows.Forms.Application]::Run()"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        (Path(d) / "f.ps1").write_text(FORMS, "utf-8"); p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(d) / "f.ps1")], creationflags=0x08000000)
        try:
            import win32gui, win32process
            def find(title):
                hit = []; win32gui.EnumWindows(lambda h, _: hit.append(h) if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) == title and win32process.GetWindowThreadProcessId(h)[1] == p.pid else None, None) ; return hit[0] if hit else None
            soak.until(lambda: find("Stubborn Chat"), 40); time.sleep(.5); A, B, C = map(find, ("Alpha Notes", "Fixed Tool", "Stubborn Chat")); see = lambda h: system.rect(h, True)
            main = next(s for s in at if s[3]); far = next((s for s in at if not s[3]), None)
            near = lambda h, b: all(abs(x - y) < 5 for x, y in zip(see(h), b)) or print("   at", see(h), "not", b)
            half = lambda s, right_: (lambda a: ((a[0] + a[2]) // 2, a[1], a[2], a[3]) if right_ else (a[0], a[1], (a[0] + a[2]) // 2, a[3]))(pc.edges(s[2]))
            if not far: return print("SKIP this PC has one screen, so nothing can go to another")
            within = lambda h, s: (lambda r, a: r[0] >= a[0] - 1 and r[1] >= a[1] - 1 and r[2] <= a[2] + 1 and r[3] <= a[3] + 1)(see(h), pc.edges(s[2])) or print("   at", see(h), "outside", pc.edges(s[2]))
            soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["draw"]
            def push(**m):
                soak.seen.append(m)
                if m["t"] == "draw" and m.get("op") == "add" and m.get("seq"):
                    s.host.draw.clicked(dict(t="draw done", screen=m["screen"], seq=m["seq"], n=sum(len(g["parts"]) for g in m["groups"])))
            s = app.Session(push, set(), soak.OUT / "data/calls"); sheet = right.Sheet(); sheet.at = dict(pid=p.pid, window_id=A); right.desk(s, sheet); ask = lambda t: soak.ask(s, t)
            start = see(A); r = ask("put this on the other screen"); check("the real session: \"put this on the other screen\"", r[0] == "done" and pc.screen_of(A) == far[0] and within(A, far), (r, see(A)))
            r = ask("undo that"); check("undo that: exactly where it was", r[0] == "done" and near(A, start), (r, see(A), start))
            r = ask("put this on the top screen"); check("a screen he does not have: said, and nothing moved", r[0] != "done" and "above" in r[1] and near(A, start), r)
            added = lambda: [m["screen"] for m in soak.seen if m["t"] == "draw" and m["op"] == "add"]; number = lambda t: next(x["id"] for x in s.host.screens() if (x["x"], x["y"]) == pc.edges(t[1])[:2])
            side = "left" if pc.edges(far[1])[0] < 0 else "right" if pc.edges(far[1])[0] > 0 else "top" if pc.edges(far[1])[1] < 0 else "bottom"
            soak.how(steps=[dict(do="draw", shapes=BOARD), dict(do="done")]); soak.seen.clear(); r = ask(f"put two boxes with an arrow on my {side} monitor"); check("the real planner, a scripted brain: drawn on the monitor he names, not on the one with the window", r[0] == "done" and set(added()) == {number(far)}, (r, added(), number(far)))
            soak.how(); soak.seen.clear(); r = ask("move the drawing to my main screen"); check("\"move the drawing to my main screen\"", r[0] == "done" and set(added()) == {number(main)}, (r, added())); soak.seen.clear(); r = ask("undo that"); check("undo that: back over there", set(added()) == {number(far)} and near(A, start), (r, added(), see(A)))
            system.put(A, half(main, True), main); spoke = []; was, s.state, s.tell, s.done_quietly = s.state, "live", spoke.append, lambda goal, said: spoke.append(None)
            r = ask("put this on my main screen"); check("it is there already: he hears that, for there is nothing to see", r[:2] == ("done", "This window is on that monitor already.") and soak.until(lambda: spoke == ["This window is on that monitor already."], 3), (r, spoke))
            pc.frame("maximize", A); spoke.clear(); r = ask("maximize this window"); check("the same with full size", soak.until(lambda: spoke == ["It is full size already."], 3), (r, spoke)); pc.frame("restore", A); spoke.clear()
            r = ask("maximize this window"); check("  and when it does change, he sees it", soak.until(lambda: spoke == [None], 3) and system.u.IsZoomed(A), (r, spoke)); pc.frame("restore", A); del s.tell, s.done_quietly; s.state = was
            system.put(A, half(main, True), main); pc.shift(A, "other"); check("the right half is the right half over there", near(A, half(far, True))); pc.shift(A, "main"); check("and back", near(A, half(main, True)))
            pc.frame("maximize", A); pc.shift(A, "other"); check("full size stays full size", system.u.IsZoomed(A) and pc.screen_of(A) == far[0]); pc.shift(A, "main"); check("and back", system.u.IsZoomed(A) and pc.screen_of(A) == main[0]); pc.frame("restore", A)
            m, f = pc.edges(main[1]), pc.edges(far[1]); edge = f[2] if f[2] <= m[0] else m[2]; system.put(A, (edge - 700, 300, edge + 300, 800)); a = pc.screen_of(A); pc.shift(A, "other"); check("half on each: it goes wholly to the other one", pc.screen_of(A) != a and within(A, next(x for x in at if x[0] != a)))
            pc.shift(B, "main"); had = see(B); pc.shift(B, "other"); k = pc.scale_of(far) / pc.scale_of(main); check("a window of fixed size keeps it, at the scale over there", within(B, far) and abs((see(B)[2] - see(B)[0]) - k * (had[2] - had[0])) < 30, (had, see(B), k))
            over = system.put(C, (lambda a: (a[2] - 500, a[1], a[2], a[3]))(pc.edges(far[2])), far); check("one that does not go small enough stays on its screen", over[0] > 12 and within(C, far) and pc.screen_of(C) == far[0], over)
            over = system.put(C, (lambda a: (a[2] - 500, a[1], a[2], a[3]))(pc.edges(main[2])), main); check("on the main one too", over[0] > 12 and within(C, main), over)
        finally: p.kill(); soak.how()


if "windows" in sys.argv: windows()
print("FAILED: " + ", ".join(bad) if bad else "monitors: all good"); sys.stdout.flush()
import os; os._exit(bool(bad))
