"""Tables that are only a picture: are their rows and columns found, and is he told which cells may be wrong? See src/tablepic.py.

    python lab/tablepic_test.py             the rules, without a browser
    python lab/tablepic_test.py bench       random tables drawn by a browser, at 100, 125, 150 and 200 %: how many cells are right. The words come from the page, so text recognition is not measured
    python lab/tablepic_test.py bench show  and what was wrong
"""
from here import LAB, ROOT          # noqa: F401
import html, random, sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import cv2, numpy as np
import across, tablepic
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


# ---- random tables ------------------------------------------------------------
NOUNS = "Steel bolt,Copper wire,Desk lamp,Oak shelf,Paper A4,Blue ink,Garden hose,Wall paint,Door hinge,Water pump,Air filter,Hand saw,Tape,Glue,Rope".split(",")
LONG = ["Stainless steel bracket for the outer frame", "Replacement cartridge with a longer nozzle", "Waterproof cover in two parts", "Set of six drill bits for hard wood"]


def made(rng, ruled):
    """(html of a table, its cells, was it drawn with lines)."""
    kinds = ["name"] + rng.sample(["price", "count", "date", "code", "word", "long", "percent"], rng.randint(2, 5))
    heads = dict(name="Item", price="Unit price", count="Qty", date="Date", code="Order no.", word="Status", long="Description", percent="Share")
    value = dict(name=lambda: rng.choice(NOUNS), price=lambda: f"{rng.choice(['', '', '-'])}{rng.randint(1, 9999):,}.{rng.randint(0, 99):02}", count=lambda: str(rng.randint(1, 400)), date=lambda: f"{rng.randint(1, 28):02}.{rng.randint(1, 12):02}.2024",
                 code=lambda: f"{rng.choice('ABK')}-{rng.randint(1000, 9999)}", word=lambda: rng.choice(["open", "paid", "on hold", "sent back"]), long=lambda: rng.choice(LONG + ["Small box", "Spare part"]), percent=lambda: f"{rng.randint(1, 99)}.{rng.randint(0, 9)}%")
    rows = [[heads[k] for k in kinds]] + [["" if c and rng.random() < .1 else value[k]() for c, k in enumerate(kinds)] for _ in range(rng.randint(3, 9))]
    pad, side, size = rng.randint(3, 9), rng.randint(9, 20), rng.choice([12, 13, 14, 16])
    line = dict(full="border:1px solid " + rng.choice(["#999", "#ccc", "#222"]), rows="border-bottom:1px solid #ccc", none="")[ruled]
    right = {c for c, k in enumerate(kinds) if k in ("price", "count", "percent")}
    cell = lambda r, c, t: f"<td style='padding:{pad}px {side}px;{line};text-align:{'right' if c in right else 'left'};{'font-weight:600;' if not r else ''}{'max-width:150px;' if kinds[c] == 'long' else 'white-space:nowrap;'}'>{html.escape(t)}</td>"
    align, head = rng.choice(["top", "middle"]), rng.choice(["", "background:#eef1f5"])
    return (f"<table style='border-collapse:collapse;font:{size}px {rng.choice(['Arial', 'DejaVu Sans', 'Liberation Serif'])};vertical-align:{align};margin:0 0 34px'>"
            + "".join(f"<tr style='vertical-align:{align};{head if not r else ''}'>" + "".join(cell(r, c, t) for c, t in enumerate(row)) + "</tr>" for r, row in enumerate(rows)) + "</table>"), rows


def right(want, got):
    """How many cells of one are the same in the other, row for row and column for column."""
    return sum(got[r][c] == t for r, row in enumerate(want) if r < len(got) for c, t in enumerate(row) if c < len(got[r]))


def bench(show=False, pages=12, scales=(1.0, 1.25, 1.5, 2.0), seed=7, kinds=("full", "rows", "none")):
    from playwright.sync_api import sync_playwright
    from views_bench import BARE, TRUTH, tight
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:                       # on a PC with a Chrome of its own
            browser = p.chromium.launch(channel="chrome")
        for kind in kinds:
            for scale in scales:
                page, rng = browser.new_context(viewport=dict(width=1000, height=900), device_scale_factor=scale).new_page(), random.Random(seed)
                cells = ok = tables = whole = extra = told = 0
                for n in range(pages):
                    two = [made(rng, kind) for _ in range(rng.choice([1, 1, 2]))]
                    dark = rng.random() < .3
                    page.set_content(f"<body style='margin:24px;{'background:#1e1e1e;color:#ddd' if dark else ''}'>" + "".join(f"<h3 style='font:600 18px Arial;margin:0 0 12px'>Orders of week {n + i}</h3>{t}" for i, (t, _) in enumerate(two)) + "<p style='font:14px Arial'>All prices are without tax and may change at any time.</p>")
                    if dark:
                        page.add_style_tag(content="tr{background:none!important}")
                    photo = lambda: cv2.imdecode(np.frombuffer(page.screenshot(), np.uint8), 1)
                    truth, image = page.evaluate(TRUTH), photo()
                    page.add_style_tag(content=BARE)
                    bare = photo()
                    lines = [tight(image, bare, [(t, *(v * scale for v in at)) for t, *at in line]) for line in truth["lines"]]
                    found = tablepic.find([q for q in lines if q], image, scale)
                    extra += max(0, len(found) - len(two))
                    for _, want in two:
                        best = max(found, key=lambda f: right(want, f.rows), default=None)
                        hit = right(want, best.rows) if best else 0
                        same = best is not None and best.rows == want
                        cells, ok, tables, whole = cells + len(want) * len(want[0]), ok + hit, tables + 1, whole + same
                        told += len(best.doubts) if best else 0
                        if show and not same:
                            print(kind, scale, n, "\n  want", want, "\n  got ", best and best.rows)
                        if show and same and best.doubts:
                            print(kind, scale, n, "doubts", [(best.rows[r][c], why) for r, c, why in best.doubts][:4])
                print(f"{dict(full='all lines', rows='lines under rows', none='no lines')[kind]:17} {scale:4g}  cells {ok / cells:6.1%} of {cells}  whole tables {whole} of {tables}  extra tables {extra}  cells named as doubtful {told}", flush=True)
        browser.close()


if __name__ == "__main__" and "bench" in sys.argv:
    bench("show" in sys.argv)
    sys.exit()


def put(rows, xs, right=(), high=24, tall=10, top=40, wide=6):
    """Words where a table would have them: xs are the left edges of the columns, or the right ones."""
    out = []
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            parts = text.split()
            x = xs[c] - (sum(len(p) * wide for p in parts) + 4 * (len(parts) - 1) if c in right else 0)
            line = []
            for p in parts:
                line.append((p, x, top + r * high, len(p) * wide, tall))
                x += len(p) * wide + 4
            if line:
                out.append(line)
    return out


def rules():
    first = lambda *a: (tablepic.find(*a) or [Fake(rows=[], doubts=[], ruled=None, text=str)])[0]
    rows = [["Item", "Order no", "Price"], ["Bolt", "A-1", "1,204.50"], ["Desk lamp", "", "17.25"], ["Rope", "B-22", ""], ["Glue", "C-3", "3.10"]]
    t = first(put(rows, [40, 160, 340], {2}))
    check("a table without lines comes out cell for cell, with its empty cells", t.rows == rows, t.rows)
    check("its text has tabs between the cells, and an empty cell keeps its place", t.text().split("\r\n")[2:4] == ["Desk lamp\t\t17.25", "Rope\tB-22\t"], t.text())
    check("nothing is doubted where nothing is odd", t.doubts == [], t.doubts)
    t = first([[("Orders", 40, 8, 60, 16), ("of", 106, 8, 16, 16), ("May", 128, 8, 40, 16)]] + put(rows, [40, 160, 340], {2}))
    check("a heading above is no row", t.rows == rows, t.rows)
    wrapped = put([["Bolt"], ["Lamp"], ["Rope"]], [40], high=44) + put([["12"], ["7"], ["31"]], [400], {0}, high=44) + put([["long name that"], ["short"], ["another one that"]], [160], high=44) + put([["goes on"], [""], ["is long"]], [160], high=44, top=54)
    t = first(wrapped)
    check("a cell in two lines is one cell", t.rows == [["Bolt", "long name that goes on", "12"], ["Lamp", "short", "7"], ["Rope", "another one that is long", "31"]], t.rows)
    two = tablepic.find(put(rows, [40, 160, 340], {2}) + put([["Name", "Age"], ["Ada", "36"], ["Bob", "41"]], [40, 300], top=300))
    check("two tables below each other stay two", [f.rows[0] for f in two] == [rows[0], ["Name", "Age"]], [f.rows for f in two])
    odd = [["Item", "Sum"], ["a", "12.50"], ["b", "1O.20"], ["c", "1720"], ["d", "8.75"], ["e", "3.40"], ["f", "9.10"], ["g", "4 .10"], ["h", "6.15"], ["i", "7.25"], ["j", "5.35"], ["k", "2.05"], ["l", "1.95"]]
    t = first(put(odd, [40, 240], {1}))
    check("a letter in a number, a lost point and a gap are named, and none of them is changed", {r for r, c, _ in t.doubts} == {2, 3, 7} and t.rows == odd, (t.doubts, t.rows))
    said = tablepic.report(t)
    check("he hears which cells, without what stands in them: a model may read this answer later", "row 3, column 2 (" in said and not any(x in said for x in ("1O.20", "1720", "4 .10", "Sum")) and "12 rows" not in said and "13 rows and 2 columns" in said, said)
    image = np.full((200, 420, 3), 255, np.uint8)
    some = [q for q in put(rows, [40, 160, 340], {2})]
    for q in some:
        for _, x, y, w, h in q:
            cv2.rectangle(image, (x, y), (x + w - 1, y + h - 1), (30, 30, 30), -1)
    check("a picture with nothing else in it adds no doubt", first(some, image).doubts == [], first(some, image).doubts)
    cv2.rectangle(image, (330, 40 + 3 * 24), (338, 40 + 3 * 24 + 9), (30, 30, 30), -1)
    t = first(some, image)
    check("ink in a cell where no word was read is named", [(r, c) for r, c, _ in t.doubts] == [(3, 2)], t.doubts)
    cv2.rectangle(image, (278, 40 + 24 + 4), (283, 40 + 24 + 5), (30, 30, 30), -1)
    t = first(some, image)
    check("so is a minus that was not read", (1, 2) in [(r, c) for r, c, _ in t.doubts], t.doubts)
    grid = np.full((160, 420, 3), 255, np.uint8)
    for y in (30, 55, 80, 105):
        cv2.line(grid, (30, y), (350, y), (150, 150, 150), 1)
    for x in (30, 150, 350):
        cv2.line(grid, (x, 55 if x == 150 else 30), (x, 105), (150, 150, 150), 1)
    words = put([["Over both"], ["Bolt", "12"], ["", "7"]], [40, 160], high=25, top=38)
    t = first(words, grid)
    check("with lines around the cells, one over two columns keeps its place", t.ruled and t.rows == [["Over both", ""], ["Bolt", "12"], ["", "7"]], (t.ruled, t.rows))
    check("a sentence or a menu is no table", tablepic.find(put([["All of this is one sentence that goes on"], ["and here is its second line"]], [40])) == [] and tablepic.find([[("File", 10, 5, 24, 10), ("Edit", 60, 5, 24, 10), ("View", 110, 5, 24, 10), ("Help", 160, 5, 24, 10)]]) == [])

    # ---- "copy this table"
    copied, asked, yes = [], [], [True]
    host = Fake(system=Fake(copied=copied.append), approve=lambda what, chosen: asked.append(what) or yes[0])
    a, eyes = across.Across(host), Fake(lines=put(rows, [40, 160, 340], {2}), read=None, size=1.0, lock=__import__("threading").RLock())
    def win(canvas=(0, 0, 500, 400), blind=False, **more):
        """As every new request finds it: what is a picture in it is only known once it was read."""
        w = Fake(canvas=None, blind=False, seen=0, sight=eyes, **more)
        def read(): w.canvas, w.blind, w.seen = canvas, blind, w.seen + 1; return w
        w.read = w.look = read; return w
    real, grids, plain, lift = across.tables, [], put([["Only a line"]], [40]), dict(do="lift"); across.tables = lambda *b, **k: grids
    check("copy this table is known where the window is a picture, also before anybody has read it", [a.quick(x, win()) for x in ("copy this table", "Copy the second table to the clipboard.")] == [lift, dict(lift, nth="second")] and a.quick("copy this table", win(None, True)) == lift)
    check("and left to the brain everywhere else", a.quick("copy this table", win(None)) is None and a.quick("copy this table", None) is None)
    w = win(); check("no window is read for another sentence", a.quick("copy this table into the budget sheet", w) is None and a.quick("copy this", w) is None and not w.seen)
    w = win(hasty=True); check("nor while he may still go on", a.quick("copy this table", w) is None and not w.seen)
    grids.append("a real one"); check("a page with a large picture and a table of real cells is left to the brain", a.quick("copy this table", win()) is None); grids.clear()
    host.gdocs = Fake(fits=lambda w: "spreadsheets"); check("so is a Google sheet, which is painted", a.quick("copy this table", win()) is None); host.gdocs = None
    eyes.lines, was = plain, eyes.lines; check("and a picture without a table: the request goes on to the brain", a.quick("copy this table", win()) is None); eyes.lines = was
    def shut(): raise across.page.Private("private")
    w = win(); w.read = shut; check("nothing of a private window is told", a.quick("copy this table", w) is None)
    across.tables = real; w = win()
    said = a.serve(dict(do="lift"), w)
    check("it is copied with tabs, and he hears how much", copied == ["\r\n".join("\t".join(r) for r in rows)] and "5 rows and 3 columns" in said, (copied, said))
    copied.clear(); one = eyes.lines
    eyes.lines = one + put([["Name", "Age"], ["Ada", "36"], ["Bob", "41"]], [40, 300], top=300)
    said = a.serve(dict(do="lift"), w)
    check("with two tables nothing is copied before he says which", not copied and "2 tables" in said and "copy the first table" in said, (copied, said))
    a.serve(dict(do="lift", nth="second"), w)
    check("and then it is that one", copied and copied[0].startswith("Name\tAge"), copied)
    copied.clear(); yes[0] = False
    eyes.lines = put([["Name", "Link"], ["Ada", '=HYPERLINK("http://x.example")'], ["Bob", "none"]], [40, 200])
    try:
        a.serve(dict(do="lift"), w); no = False
    except across.Declined:
        no = True
    check("a formula in the picture is only copied after his yes", no and asked and not copied, (asked, copied))
    eyes.lines = put([["Only a line"]], [40])
    try:
        a.serve(dict(do="lift"), w); no = False
    except across.Trouble as e:
        no = "no table" in str(e)
    check("no table: he is told, and the clipboard stays as it was", no and not copied, copied)


if __name__ == "__main__":
    rules()
    print(f"{good} good, {bad} bad")
    sys.exit(bool(bad))
