"""Names for icons in painted windows: src/glyphs.py, on two icon sets it was not built from (Heroicons and Gravity UI, both MIT), 24 pixels large, in glyphs_test.npz.

    python lab/glyphs_test.py            no model, no window, no sound
    python lab/glyphs_test.py names      and every wrong name, one by one
"""
import collections, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import cv2, numpy as np
import glyphs
good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


ASKED = ("close menu settings search plus minus back forward up down home bin edit save download upload print play pause stop next previous volume muted microphone camera star heart bell user mail "
         "attach link copy refresh undo redo more filter calendar lock eye folder send share").split()
LOOKS = [((20, 20, 20), (255, 255, 255)), ((240, 240, 240), (32, 32, 32)), ((255, 255, 255), (200, 90, 0)), ((40, 40, 200), (245, 245, 245)), ((150, 150, 150), (250, 250, 250))]      # ink and ground, blue green red


def cell(ink, size=24, look=0, corner=(20, 20), page=None):
    """The icon somewhere on a page: (picture, box as sight.things() cuts it)."""
    ink = cv2.resize(ink, (size, size), interpolation=cv2.INTER_AREA if size < 24 else cv2.INTER_CUBIC)[..., None].clip(0, 1)
    fg, bg = np.float32(LOOKS[look % len(LOOKS)])
    page = np.full((size + 40, size + 40, 3), bg, np.float32) if page is None else page.astype(np.float32)
    x, y = corner; part = page[y:y + size, x:x + size]; part += (fg - part) * ink
    ys, xs = np.nonzero(ink[..., 0].max(1) > .2)[0], np.nonzero(ink[..., 0].max(0) > .2)[0]
    return page.astype(np.uint8), (x + int(xs[0]) - 2, y + int(ys[0]) - 2, x + int(xs[-1]) + 3, y + int(ys[-1]) + 3)


def icons():
    """[(picture 0 to 1, set and name, what it has to be called, what else would be right)]. "-": none of ours. "?": in a circle, or two names fit."""
    with np.load(ROOT / "lab/glyphs_test.npz") as z: packed, rows = z["pictures"], str(z["icons"]).split("\n")
    ink = np.stack([packed >> 4, packed & 15], -1).reshape(len(packed), 24, 24) / np.float32(15)
    return [(a, f"{r[0]}:{r[1]}", r[2], set(filter(None, "".join(r[3:]).split(",")))) for a, r in zip(ink, (x.split() for x in rows))]


ALL = icons(); known = glyphs.nets()[0]
one = lambda name: next(a for a, n, *_ in ALL if n == name)
check("it knows every icon that was asked for", sorted(known[1:]) == sorted(ASKED), set(ASKED) ^ set(known[1:]))
check("the file is small", (ROOT / "src/glyphs.npz").stat().st_size < 200_000)

# ---- how often it is right
right = wrong = ours = others = named = 0; bad = collections.defaultdict(list)
for k, (a, name, want, fits) in enumerate(ALL):
    for size in ((16, 20, 24, 32) if want not in "-?" else (24,)):
        got = glyphs.named(*cell(a, size, k + size)); wide = got and got not in fits and got != want
        if want not in ("-", "?") and want not in glyphs.SILENT: ours += 1; right += got == want; wrong += bool(wide)
        elif want == "-": others += 1; named += bool(got)
        if wide: bad[got].append(name)
print(f"      {ours} pictures of icons on the list: {right / ours:.1%} named, {wrong} wrongly. {others} icons that are not on it: {named} got a name ({named / others:.2%}). Of all names {right / max(1, right + wrong + named):.1%} right")
if "names" in sys.argv: print("\n".join(f"      {k}: {' '.join(sorted(set(v)))}" for k, v in sorted(bad.items())))
check("at least 97 of 100 names are right, with more than five strangers to each icon it knows", right / max(1, right + wrong + named) >= .97, dict(bad))
check("no icon on the list gets the name of another", wrong / ours <= .003, dict(bad))
check("a stranger gets a name less than once in a hundred times", others > 1000 and named / others < .01, dict(bad))
check("more than half of the icons on the list are named", right / ours > .5, right / ours)

# ---- the ways in which it may not fail
seen = {glyphs.named(*cell(one("heroicons:magnifying-glass"), 24, n)) for n in range(len(LOOKS))}
check("any colour, dark or light", seen == {"search"}, seen)
grey, box = cell(one("heroicons:magnifying-glass")); check("a grey picture, or one with a fourth channel", {glyphs.named(grey[..., 0], box), glyphs.named(np.dstack([grey, grey[..., :1]]), box)} == {"search"})
page, a = cell(one("heroicons:chevron-left"), 24, 0, (20, 20), np.full((80, 120, 3), 255)); check("one arrow alone is \"back\"", glyphs.named(page, a) == "back", glyphs.named(page, a))
page, b = cell(one("heroicons:chevron-right"), 24, 0, (33, 20), page); check("but half of \"< >\" is not", not glyphs.named(page, a) and not glyphs.named(page, b), (glyphs.named(page, a), glyphs.named(page, b)))
flat = np.full((60, 60, 3), 200, np.uint8); check("nothing there, too small, or outside of the picture", not any(glyphs.named(flat, b) for b in ((10, 10, 40, 40), (10, 10, 12, 12), (55, 55, 90, 90), (-30, -30, -5, -5), (70, 70, 99, 99), (30, 30, 10, 10))))
noise = np.random.default_rng(1).integers(0, 256, (300, 40, 40, 3)).astype(np.uint8); said = [x for p in noise if (x := glyphs.named(p, (4, 4, 36, 36)))]; check("noise has no name", not said, said)
letters = []
for t in "ABDEGHKMNPQRSWZabdeghkmnqrsz2345679&%?":
    page = np.full((60, 60, 3), 255, np.uint8); cv2.putText(page, t, (18, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2, cv2.LINE_AA); ys, xs = np.nonzero(page[..., 0] < 128)
    if x := glyphs.named(page, (int(xs.min()) - 2, int(ys.min()) - 2, int(xs.max()) + 3, int(ys.max()) + 3)): letters.append((t, x))
check("nor has a letter that nobody could read", not letters, letters)
box = np.full((60, 60, 3), 255, np.uint8); cv2.rectangle(box, (20, 20), (36, 36), (0, 0, 0), 1); full = box.copy(); full[20:37, 20:37] = 0; tri = np.full((60, 60, 3), 255, np.uint8); cv2.fillPoly(tri, [np.int32([(20, 18), (20, 42), (40, 30)])], (0, 0, 0))
check("a tick box is not \"stop\", and the triangle of a tree is not \"play\"", not any(glyphs.named(p, b) for p, b in ((box, (18, 18, 39, 39)), (full, (18, 18, 39, 39)), (tri, (18, 16, 43, 45)))))

# ---- what depends on the names
import sight        # noqa: E402
check("what throws away, sends or shares asks first by its name", all(sight.RISKY.search(x) for x in ("bin", "send", "share")) and not any(sight.RISKY.search(x) for x in ("search", "menu", "back", "volume")))
page, b = cell(one("heroicons:trash"), 24); glyphs.named(page, b); took = []
for _ in range(200): t = time.perf_counter(); glyphs.named(page, b); took.append(1000 * (time.perf_counter() - t))
print(f"      {np.median(took):.2f} ms for one icon"); check("quick enough for sixty in one look", np.median(took) < 5, np.median(took))
print(f"\n{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
