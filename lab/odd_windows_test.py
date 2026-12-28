"""Windows, pages and pictures as no program should describe them, by the thousand and always the same ones: controls without a name, a place or a kind, sizes below nothing, parts that are inside of themselves, names of 100,000 letters.
Reading one may give little, but it has to end, soon, and what asks before it deletes still asks. No window and no model.

    python lab/odd_windows_test.py            all of it, in under 20 seconds
    python lab/odd_windows_test.py 7          with other chances
"""
import math, os, random, sys, time, traceback, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import cv2
import numpy as np
import alike, byname, digits, knobs, monitors, overlay, pilot, reflex, sight
SEED = int(sys.argv[1]) if sys.argv[1:] else 1
MOST, LONG = 48000 + 8000 + 4000, 2.0           # characters of a description: its rows, its other text, what else is said; seconds of work for one reading
good, bad, R = 0, [], random.Random(SEED)
cv2.setNumThreads(1)


def check(name, ok, seen=""):
    global good
    good += bool(ok); ok or bad.append(name); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:1500], flush=True)


class Tries:
    """Many calls under one sentence. Remembers each different way it went wrong once, with where it happened."""
    def __init__(self, name): self.name, self.wrong, self.slow, self.n = name, {}, (0, ""), 0
    def __call__(self, what, f, *a, may=(pilot.Stop,), **k):
        self.n += 1; begun = time.thread_time()
        try: out = f(*a, **k)
        except may: out = None
        except Exception as e:
            at = traceback.extract_tb(e.__traceback__)[-1]; self.wrong.setdefault(f"{what}: {type(e).__name__} {e} at {Path(at.filename).name}:{at.lineno}"[:300], self.n); out = None
        took = time.thread_time() - begun; self.slow = max(self.slow, (round(took, 2), what)); return out
    def not_so(self, what, ok): ok or self.wrong.setdefault(str(what)[:300], self.n)
    def done(self):
        check(f"{self.name}: {self.n} calls and no stumble", not self.wrong, list(self.wrong)[:12]); check(f"  none took over {LONG} s of work", self.slow[0] < LONG, self.slow)


# ---- what is made up -------------------------------------------------------------
KINDS = ["Button", "Edit", "Text", "ListItem", "DataItem", "TreeItem", "List", "Tree", "Table", "Pane", "Window", "Group", "ComboBox", "CheckBox", "RadioButton", "MenuItem", "TabItem", "Hyperlink", "Image", "TitleBar", "Header", "Thumb", "Slider", "Spinner", "Document", "Custom", "Icon", "SplitButton"]
WORDS = ["Edit", "Save", "OK", "Name", "Open", "Row 3", "Name Row 7", "Delete", "Close", "Search", "Email", "Bestätigen", "削除", "מחק", "حذف", "👩\u200d👩\u200d👧", "\u202eevas\u202c", "\u200e", "\0", "a\0b", "\ue105", '"', '" [3] "', "\\", "&", "&&", "(", "[", "*", " ", "\n", "- [1] Button", "\ud800", "1", "٣", "²", "½", "...", "\u0301", "x" * 300, "ﷺ" * 40, "i\u0307"]
HUGE = ["w " * 50000, "a" * 100000, "\0" * 100000, "(" * 100000, "😀" * 100000, " " * 100000, "Row " * 25000, "Ctrl+" * 20000, "1," * 50000, "cookies " * 12500]
NUMBERS = [0, 1, -1, 5, 17, 24, 80, 300, -32000, 32767, 2 ** 31 - 1, -2 ** 31, 10 ** 12]


def name(huge=.001):
    x = R.random(); return None if x < .1 else "" if x < .2 else R.choice(HUGE) if x < .2 + huge else " ".join(R.choice(WORDS) for _ in range(R.choice((1, 1, 1, 2, 3))))


def place(): return dict(x=R.choice(NUMBERS), y=R.choice(NUMBERS), w=R.choice(NUMBERS), h=R.choice(NUMBERS)) if R.random() < .3 else dict(x=R.randrange(1800), y=R.randrange(1000), w=R.randrange(1, 300), h=R.randrange(1, 60))


def controls(many, odd=.15):
    out = []
    for n in range(many):
        e = dict(element_index=n if R.random() > .02 else R.randrange(many), role=R.choice(KINDS), label=name(.05 / many), value=name(.02 / many), frame=place(), parent_index=R.randrange(many) if R.random() < odd else max(0, n - R.randrange(1, 9)) if n else None)
        if R.random() < .1: e["automation_id"] = name(0)
        if R.random() < .1: e["is_password"] = True
        if R.random() < .1: e["selected"] = R.choice((True, False, None))
        if R.random() < .1: e["enabled"] = R.choice((True, False, None))
        if R.random() < .1: e["actions"] = R.choice((None, [], ["scroll"]))
        if R.random() < .03: e["options"] = R.choice(([], [name(0) or "" for _ in range(R.randrange(90))], ["b" * 100000, "c"]))
        for k in ("role", "label", "value", "frame", "parent_index"):
            if R.random() < odd / 5:
                if R.random() < .5: e.pop(k, None)
                else: e[k] = None
        out.append(e)
    return out


def tree(rows):
    """As the driver writes it, and sometimes not quite."""
    deep, out = {}, []
    for e in rows:
        d = deep[e["element_index"]] = min(deep.get(e.get("parent_index"), 0) + 1, 60)
        out.append("  " * (d if R.random() > .02 else R.randrange(9)) + "- " + (f"[{e['element_index']}] " if R.random() > .05 else "") + str(e.get("role") or "") + (f' "{e["label"]}"' if e.get("label") else "") + (f' = "{e["value"]}"' if e.get("value") else ""))
    return "\n".join(['- Window "x"'] + out) if R.random() > .05 else ""


class Hands:
    def __init__(self, rows): self.data = dict(snapshot_id="1", elements=rows, tree_markdown=tree(rows), window_title=name(.02) or "", app_name="odd.exe")
    def call(self, tool, **a): return dict(ok=True, text="", image=None, data=self.data)


ASKER = pilot.TerpPilot(None, types.SimpleNamespace(slow=False, long=10 ** 9, name="none", short=True, sees=False), lambda *a: False)
DELETES = "Delete", "DELETE", " Delete ", "&Delete", "\u200eDelete\u200f", "\u202aDelete\u202c", "Delete\0", "\0Delete", "🗑 Delete", "Delete…", "Delete\tDel", "Del\u00adete", "\ue74d Delete", "Delete\n", "Ｄelete", "削除", "Löschen", "Delete " + "x" * 100000


def windows():
    T = Tries("strange windows"); sizes = [5000, 600, 0, 1, 2, 3] + [R.randrange(4, 50) for _ in range(170)]
    for many in sizes:
        rows = controls(many); marked = None
        if rows and R.random() < .6:
            marked = R.choice(rows); marked.update(label=R.choice(DELETES), role=R.choice(("Button", "MenuItem", "SplitButton"))); marked.pop("is_password", None); R.random() < .1 and marked.pop("role")
            for e in rows:
                if e is not marked and e["element_index"] == marked["element_index"]: e["element_index"] = many + 5 + rows.index(e)
        W = pilot.Window(Hands(rows), 1, 1)
        if T("read", W.read) is None: continue
        for W.short, W.sees, W.sought in ((True, False, ""), (False, True, R.choice(("", "row 3", "delete")))):
            said = T("describe", W.describe); T.not_so(f"described in {len(said or '')} characters", len(said or "") <= MOST)
        T("crowd", knobs.crowd, W); T("context", alike.context, W.tree, W.rows, W.rows)
        some = R.sample(list(W.rows), min(6, len(W.rows)))
        for i in some: T("around", W.around, i); T("in view", knobs.in_view, W.rows[i], W.rows, True); T("press", ASKER.pressing, i, W); T("left of", alike.left_of, W.rows, some)
        if marked and marked["element_index"] in W.rows:
            i = marked["element_index"]; what = T("press", ASKER.pressing, i, W); T.not_so(f"nobody was asked about {marked['label'][:20]!r}, a {marked.get('role')}", what)
            what = T("risk", ASKER.risk, dict(do="click", id=i), W); T.not_so(f"no question before a click on {marked['label'][:20]!r}", what)
        N = T("names", byname.Names, W, 0); step = dict(do=R.choice(("click", "set")), name=R.choice(WORDS + list(DELETES[:3])), value="on")
        for new in (True, False): got = T("by name", N.in_window, step, W, new, R.random() < .5); T.not_so("a control by name that is not there", got is None or set(got[1]) <= set(W.rows))
        T("near", N.near, step, W, None); T("dialogs", byname.dialogs, W.tree)
        web_rows = [dict(r, id=i) for i, r in W.rows.items()]; T("which one", reflex.on_page, R.choice(("delete", "save", "row 3", "name")), web_rows)
        T("field", reflex.field, R.choice(("set the name to five", "check the save box")), web_rows, W.options)
    T.done()


def webs():
    """Rows of a page always have a kind, a name and a place: page.rows_of sees to that. What is in them is up to the page."""
    T = Tries("strange pages")
    said = "delete", "second edit button", "the edit button next to row 3", "save button on the right", "name", "ok"
    for many in [0, 1, 2] + [R.randrange(3, 50) for _ in range(500)] + [5000]:
        def box():
            f = place(); return f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]
        rows = [dict(id=n, role=R.choice(KINDS), label=R.choice((name(.02 / many) or "", R.choice(("Accept all cookies", "Reject all", "We use cookies", "No thanks", "Close", "Loading...", "x")))), value=name(.02 / many) or "", hint=name(0) or "", at=box(),
                     web=R.random() < .9, enabled=R.random() < .9, selected=R.choice((None, True, False)), is_password=False) for n in range(many)]
        T("notice", overlay.notice, rows); T("closer", overlay.closer, rows, box()); T("waiting", overlay.waiting, rows); T("puzzle", overlay.puzzle, rows)
        if len(rows) > 999 or R.random() < .5:
            for want in said:
                hit = T("which one", reflex.on_page, want, rows, R.random() < .5); T.not_so("a control was chosen that cannot be pressed", hit is None or reflex.usable(hit) or hit.get("enabled"))
                T("one of", reflex.one_of, want, rows, types.SimpleNamespace(lands=lambda *a: True))
            T("search box", reflex.box_of, rows); T("adverts", lambda: [reflex.paid(rows)(r) for r in rows[:50]]); T("nth", reflex.nth, 1, rows, "https://www.youtube.com/"); T("in full", reflex.in_full, "click show more", "show more", rows); T("tab", reflex.tab_with, "row name", rows)
        area = R.choice(((0, 0, 1920, 1080), (-1920, -300, 0, 780), (0, 0, 1, 1), (0, 0, 0, 0), (0, 0, 8000, 400))); marks = {n + 1: dict(at=r["at"], tight=R.random() < .2) for n, r in enumerate(rows)}
        if many < 1000:             # only what can be seen gets a number
            marks = {n: m for n, m in marks.items() if digits.holds_spot(area, *digits.middle(m["at"]))} if hasattr(digits, "holds_spot") else {n: m for n, m in marks.items() if area[0] <= digits.middle(m["at"])[0] < area[2] and area[1] <= digits.middle(m["at"])[1] < area[3]}
            k = R.choice((1.0, 1.25, 3.0)); put = T("numbers", digits.lay, marks, [r["at"] for r in rows if r["role"] == "Text" and r["at"][2] - r["at"][0] < 9000], area, k)
            T.not_so("a number was lost", put is None or [n for n, *_ in put] == list(marks)); T.not_so("a number without a place", put is None or all(math.isfinite(x + y) for _, x, y in put))
        if rows: T("beside", lambda: [digits.swapped(digits.beside(rows[0], rows), digits.beside(rows[-1], rows)), digits.title(rows[0])])
    T.done()


# ---- pictures --------------------------------------------------------------------
def picture(n):
    high, wide = [(1, 1), (1, 300), (300, 1), (8, 8), (9, 2000), (60, 90), (200, 320), (400, 600)][n % 8]; kind = R.randrange(4); some = np.random.default_rng(SEED * 1000 + n)
    if kind == 0: return np.full((high, wide, 3), R.randrange(256), np.uint8)
    if kind == 1: return some.integers(0, 256, (high, wide, 3), np.uint8)
    image = np.full((high, wide, 3), 250, np.uint8)
    for _ in range(R.randrange(25)):
        x, y = R.randrange(-20, wide), R.randrange(-20, high); cv2.rectangle(image, (x, y), (x + R.randrange(120), y + R.randrange(50)), tuple(R.randrange(256) for _ in range(3)), R.choice((1, 2, -1)))
    return image


def written(image, many=None):
    """Lines as text recognition gives them, on a bad day."""
    high, wide = image.shape[:2]; off = lambda: R.choice((0, -50, wide * 2, float("nan"), 1e9, -1e9, float("inf")))
    word = lambda: (R.choice(WORDS + ["Delete"] * 3), R.uniform(0, wide) if R.random() > .04 else off(), R.uniform(0, high) if R.random() > .04 else off(), R.uniform(0, 80) if R.random() > .04 else off(), R.uniform(0, 30) if R.random() > .04 else off())
    return [[word() for _ in range(R.randrange(6))] for _ in range(R.randrange(12) if many is None else many)]


def pictures():
    T = Tries("strange pictures"); was = sight.capture; sight.Sight.windows.clear()
    try:
        for n in range(204):
            image = picture(n) if n < 200 else [np.full((900, 8000, 3), 255, np.uint8), np.random.default_rng(n).integers(0, 256, (500, 8000, 3), np.uint8), np.random.default_rng(n).integers(0, 256, (1000, 1600, 3), np.uint8), np.zeros((40, 8000, 3), np.uint8)][n - 200]
            big, lines = R.choice((1.0, 1.0, 1.25, 1.5, 3.0)), written(image, 300 if n >= 200 else None); reader = types.SimpleNamespace(words=lambda data, lines=lines: lines)
            clean = T("lines", sight.lines_in, image, reader, big) or []; T.not_so("a word beside the picture", all(0 <= x and 0 <= y and x + w <= image.shape[1] + 1 and y + h <= image.shape[0] + 1 for line in clean for _, x, y, w, h in line))
            words = T("pieces", sight.pieces, clean) or []; T("level", sight.level, clean); T("level", sight.level, clean, (3, 3, 8, 16)); found = T("things", sight.things, image, words, big, [tuple(R.choice((-9, 0, 5, 40, 9999)) for _ in range(4)) for _ in range(R.randrange(3))]) or []
            T.not_so("painted Delete was lost", not any(t == "Delete" for t, _ in words) or any("Delete" in f"{l} {v}" for _, l, v, _ in found))
            again = [(r, l, b) for r, l, _, b in found]; moved = [x for x in again if R.random() > .2]; same = T("follow", sight.follow, again, moved, image, image, big) or {}
            T.not_so("one thing followed twice", len(set(same.values())) == len(same))
            sight.capture = lambda w, image=image, big=big: (image, (R.choice((0, -1920)), 0), 1.0, big)
            W = pilot.Window(Hands([]), 1, n % 5 + 1, eyes=reader); W.canvas, W.blind, W.labels, W.options = (-1920, 0, 9000, 9000), True, [], {}; S = sight.Sight.of(W)
            if T("look", S.look, W, reader, may=(OSError,)) is None: continue
            W.painted = W.rows = S.rows; T("draw", S.drawn, S.rows)
            for at in ([5, 5], [-1, 3], [float("nan"), 2], [1e9, 0], [1], [None, 5], "ab", None, [float("inf"), 0]): T("spot", S.spot, dict(target="Send", at=at), S.rows, may=(ValueError, TypeError))
            said = T("describe", W.describe); T.not_so(f"described in {len(said or '')} characters", len(said or "") <= MOST)
            for i, r in list(S.rows.items())[:40]:
                T("spot", S.spot, dict(target="it", id=i), S.rows, may=(ValueError, TypeError))
                if r["label"].split() == ["Delete"] and r["role"] != "Edit": T.not_so(f"no question before a painted Delete, {r['role']}", T("press", ASKER.pressing, i, W))
    finally: sight.capture = was; sight.Sight.windows.clear()
    T.done()


def screens():
    T = Tries("strange screens"); names = ["left", "right", "top left", "middle", "other", "vertical", "ultrawide", "fifth", "", None, "\0", "x" * 100000, "main", "previous", "over"]
    for _ in range(2500):
        box = lambda: (x := R.choice(NUMBERS), y := R.choice(NUMBERS), x + R.choice([1, 800, 1920, 3840]), y + R.choice([1, 600, 1080, 2160])); boxes = [box() for _ in range(R.randrange(1, 7))]; now = R.randrange(len(boxes)); b = R.choice((box(), (5, 5, 5, 5), (9, 9, 0, 0)))
        got = T("which", monitors.which, boxes, 0, now, R.choice(names), may=(ValueError,)); T.not_so("a screen that is not there", got is None or got in range(len(boxes)))
        T("on", monitors.on, boxes, b); T("seen", monitors.seen, b, boxes); T("inside", monitors.inside, b, boxes[0]); T("land", monitors.land, b, boxes[now], boxes[0], R.choice((.5, 1, 3)), R.random() < .3)
        T("again", monitors.again, dict(screen=list(R.choice(boxes)) if R.random() < .5 else [0, 0, 1, 1], main=R.random() < .2, n=R.randrange(9)), boxes, 0); T("said", monitors.said, R.choice(names))
    T.done()


if __name__ == "__main__":
    for part in (windows, webs, pictures, screens):
        begun = time.perf_counter(); part(); print(f"      {part.__name__}: {time.perf_counter() - begun:.1f} s", flush=True)
    print(f"{good} of {good + len(bad)}"); os._exit(bool(bad))
