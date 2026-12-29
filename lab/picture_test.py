"""What a diagram must never do, checked with a ruler on every script in lab/diagrams. No screen, no model.
    python lab/picture_test.py"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import diagram, script, sheet
bad = []


def check(name, ok, more=""):
    print(("PASS " if ok else "FAIL ") + name, more); ok or bad.append(name)


def deep(a, b):
    return min(min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1]))


words = lambda p: [" ".join(t["rows"]) for t in p.parts if t["k"] == "text"]
for f in sorted((Path(__file__).parent / "diagrams").glob("*.txt")):
    text = f.read_text("utf-8"); p = diagram.make(text); a, b, c, d = sheet.around(diagram.excalidraw(p, "d", True))
    boxes = [n.box for n in p.top.all() if n.kind in ("card", "data", "node", "who") and n.w]
    over = [(p.words[i], q) for i in range(len(p.words)) for q in p.words[i + 1:] if deep(p.words[i], q) > 9]          # rows have a little air above and below their letters
    on = [(x, y) for i, x in enumerate(boxes) for y in boxes[i + 1:] if deep(x, y) > 0]
    letters = min(t["size"] for t in p.parts if t["k"] == "text" and t["size"] > 15) * min(1505 / (c - a), 860 / (d - b), 1.75)
    lost = len(script.read(text)[1]) - sum(1 for e in p.arrows if e["a"] in p.by)
    check(f.stem, not over and not on and letters > 13 and lost <= 0, f"smallest letters {letters:.1f}" + (f", words on words {over[:2]}" if over else "") + (f", boxes on boxes {on[:1]}" if on else "") + (f", {lost} arrows lost" if lost > 0 else ""))
    last, steady = {}, True                     # while it is still being written, a thing keeps its place in the order: only then can it glide
    for i in [i + 1 for i, ch in enumerate(text) if ch == "\n"]:
        if now := script.so_far(text[:i]):
            have = {}
            for t in diagram.make(now).parts:
                if 1 <= t["stage"] < 90 and t["k"] == "text": have.setdefault(t["stage"], " ".join(t["rows"]))
            steady, last = steady and all(have.get(s) == v for s, v in last.items()), have
    check(f"{f.stem} grows in order", steady)

make = lambda *rows: diagram.make("\n".join(rows))
p = make("title T", "row", "  icon sun amber: Sun", "  card blue sparkles blue big: Short waves", "  card red red: Long waves", "sun -> blue, red", "callout blue: look here")
check("things called like a colour keep their arrows and remarks", len(p.arrows) == 2 and "look here" in " ".join(words(p)) and p.by["blue"].icon == "sparkles")
p = make("row", "  card a: One", "  card b: Two", "callout nobody: what is this")
check("a remark on something that is not there is left out", "what is this" not in " ".join(words(p)))
top = script.read("chart: Money\n  Rent 1400\n  Saving 400 lime\n  Weight 80 kg *")[0].kids[0].kids
check("a colour is no unit, kg is", [(k.words[1], k.tone) for k in top] == [("", None), ("", "lime"), ("kg", None)], [k.words for k in top])
p = make("chart line: People", "  1800 1", "  1900 2", "  1950 3")
at = {t["rows"][0]: round(t["x"] + t["w"] / 2) for t in p.parts if t["k"] == "text" and len(t["rows"][0]) == 4}
check("years keep their distance", 1.6 < (at["1900"] - at["1800"]) / (at["1950"] - at["1900"]) < 2.4, at)
f = diagram.formula("x^2 - 2x")
check("formulas are worked out", f and f(3) == 3 and diagram.formula("sin(x)")(0) == 0)
check("also the way they are written by hand", diagram.formula("x sin(x)")(0) == 0 and abs(diagram.formula("log10(x)")(1000) - 3) < 1e-9)
for text, x, want in (("1e-3*x", 2, .002), ("2E-2x", 5, .1), ("1.5e3x", 2, 3000), ("2e^x", 0, 2), ("2e*x", 1, 5.43656), ("2 e - 3", 0, 2.43656)):
    f = diagram.formula(text)
    check(f"numbers with an exponent, and e by itself: {text}", f and f(x) is not None and abs(f(x) - want) < 1e-4, f and f(x))
def curves(expr, head):
    """The curves of a graph as (first, last) point, and whether its name stands beside it."""
    p = make(f"graph {head}: Example", f"  fn blue: {expr} | The curve")
    return [(q["points"][0], q["points"][-1]) for q in p.parts if q["k"] == "line" and q["stroke"] == ("blue", 4)], "The curve" in words(p)
for expr, head in (("sqrt(x-4)", "4 8"), ("sqrt(x-4)", "0 10"), ("log(x-10)", "11 20"), ("sqrt(x-2020)", "2020 2030"), ("1e-3x", "0 2")):
    got, named = curves(expr, head)
    check(f"{expr} from {head.replace(' ', ' to ')} is drawn, and goes up", len(got) == 1 and got[0][1][1] < got[0][0][1] and named, (got, named))
for expr, head in (("sqrt(x-9)", "0 4"), ("sqrt(x-5)", "0 5"), ("hello", "0 4"), ("sin", "0 4")):
    check(f"{expr} from {head.replace(' ', ' to ')} has no curve, and no name without one", curves(expr, head) == ([], False), curves(expr, head))
p = make("graph 0 40: Savings | years | dollars", "  fn lime: 10000000000*1.07^x | 7 % a year")
check("a graph of very large numbers is drawn, and they can be read", "100B" in words(p) and "7 % a year" in words(p), words(p))
p = make("chart line: Speed", "  1.2.3 5", "  1.3.0 7", "  2.0.0 9")
check("version numbers are no years", "1.2.3" in words(p) and "9" in words(p))
p = make("chart: Profit", *(f"  Product number {n} {v}" for n, v in enumerate((-400, 100, 300, 250, 50, 20))))
bars = [(round(q["x"]), round(q["x"] + q["w"])) for q in p.parts if q["k"] == "rect" and q.get("fill")]
check("a loss goes the other way than a profit, as far as it is large", len(bars) == 6 and all(bars[0][1] == a for a, _ in bars[1:]) and abs((bars[0][1] - bars[0][0]) / (bars[2][1] - bars[2][0]) - 4 / 3) < .03, bars)
check("and nothing else is run", not any(diagram.formula(v) for v in ("__import__('os').getcwd()", "x.real", "(lambda: x)()", "open('a')", "[x][0]", "x if x else 1")))
check("huge powers cannot hang it", diagram.formula("9^9^9^9^x") is None or diagram.formula("9^9^9^9^x")(3) is None)
rows = lambda *lines: [k.words[0] for k in script.read("chart: Money\n  " + "\n  ".join(lines))[0].kids[0].kids if k.kind == "value"]
check("a chart: numbers as other countries write them, and a version is no number", rows("A 1.234.567", "B 1,234,567", "C 3,5 %", "D 1,234", "E 1.234,50", "F $1,234.50", "G 0.75", "H -2,5", "I 1.2.3", "J 12.", "K 1,00,000", "L 0,125") == [1234567, 1234567, 3.5, 1234, 1234.5, 1234.5, .75, -2.5, 12, 100000, .125],
      rows("A 1.234.567", "B 1,234,567", "C 3,5 %", "D 1,234", "E 1.234,50", "F $1,234.50", "G 0.75", "H -2,5", "J 12.", "K 1,00,000"))
check("a half written form waits", script.so_far("title T\nrow\n  card a: One\n  chart: How much\n    May 3\n") == "title T\nrow\n  card a: One" and "row" not in script.so_far("title T\nrow\n  ca"))
import scene
def within(p, x, y):
    return sum((b > y) != (d > y) and x < a + (c - a) * (y - b) / (d - b) for (a, b), (c, d) in zip(p, p[1:] + p[:1])) % 2


for form in ("M{x} 100 a50 50 0 0 1 0 100 h200 v-100 Z", "M {x} 100 A 50 50 0 0 1 {x} 200 L {right} 200 L {right} 100 Z"):
    wrong = []                                  # a block with half a circle cut out of its left side, wherever it stands
    for x in range(0, 400, 7):
        d = form.format(x=x, right=x + 200)
        there = [list(zip(q["p"][0][::2], q["p"][0][1::2])) for q in scene.Scene(dict(screen=(0, 0, 1000, 1000))).place([dict(k="path", d=d, fill=True)])[0]["parts"] if q["k"] == "fill"]
        if len(there) != 1 or within(there[0], x + 25, 150) or not within(there[0], x + 100, 150):
            wrong.append(x)
    check("what an arc cuts out of a filled shape stays empty: " + form[:12], not wrong, wrong)
split = [x for x in range(0, 400, 7) if len([q for q in make("art: Thing", f"  path fill blue: M{x} 100 a50 50 0 0 1 0 100 h100 v-100 Z").parts if q["k"] == "line" and q.get("fill")]) != 1]
check("and in a diagram it is one piece as well", not split, split)
torn = [name for name, d in script.stock("logos").items() if len(scene.svg(d)) > len(re.findall("[Mm]", d))]
check("no logo comes out in more pieces than it was drawn in", not torn, f"{len(torn)} do: {torn[:9]}" if torn else "")
filled = lambda name: sum(q["k"] == "line" and bool(q.get("fill")) for q in make(f"icon {name} blue: Thing").parts)
check("the round parts of an icon are filled alike", (filled("chart-network"), filled("fast-forward")) == (3, 2), (filled("chart-network"), filled("fast-forward")))


def painted(name):
    elements = diagram.excalidraw(make(f"icon {name} blue: Thing"), "d", True)
    return sum(bool(q["area"]) for e in elements if e["type"] == "line" for q in sheet.strokes(e, 0, 0, 1))


check("the fills reach the overlay, while open arrows stay open",
      (painted("chart-network"), painted("fast-forward"), painted("repeat")) == (3, 2, 0))


def bars_of(data, **more):
    """A chart of scene.py as the box around it, and its words with where they stand."""
    g = scene.Scene(dict(screen=(0, 0, 1920, 1080)), 1.0, board=True).place([dict(k="chart", type="bar", data=data, **more)])[0]
    return g["box"], {p["v"]: scene.box_of(p) for p in g["parts"] if p["k"] == "text"}


def values_of(data, kind="bar"):
    return scene.Scene(dict(screen=(0, 0, 1920, 1080)), 1.0, board=True).place([dict(k="chart", type=kind, data=data)])


for kind in ("bar", "line", "pie"):
    numbers = values_of([["First", 3.5], ["Next", 10.5]], kind)
    check(f"{kind}: decimal commas draw the same shapes and labels", numbers and values_of([["First", "3,5 %"], ["Next", "10,5%"]], kind) == numbers)
check("a comma and a negative sign survive a chart", values_of([["A", "-3,5"], ["B", "0,125"]]) == values_of([["A", -3.5], ["B", .125]]))
check("grouping and decimal places survive a chart", {"1,500", "1,234.5"} <= set(bars_of([["A", "1,500"], ["B", "1.234,5"]])[1]))
check("a list is not a chart value", values_of([["A", "3,5,6"], ["B", 8]]) == values_of([["B", 8]]))


for data in ([["Mon", -50], ["Tue", -48]], [["Mon", -5]], [["Mon", 4], ["Tue", -3]]):
    b, w = bars_of(data)
    check(f"bars with losses {[v for _, v in data]} stay on the screen, no number on a name", b[1] >= 0 and b[3] <= 1080 and not any(deep(w[str(v)], w[n]) > 0 for n, v in data), (b, w))
check("40% in a chart is 40", {"40", "60"} <= set(bars_of([["Rent", "40%"], ["Food", "60 %"]])[1]), bars_of([["Rent", "40%"], ["Food", "60 %"]])[1])
top = script.read("chart: People\n  Berlin 3.700.000\n  Paris 2.100.000,5\n  Counted 12.5.2024\n  Rome 2,800,000\n  Oslo $1.5")[0].kids[0].kids
check("3.700.000 is a number, a date is none, and neither stops the picture", [(k.title, k.words[0]) for k in top] == [("Berlin", 3700000), ("Paris", 2100000.5), ("Rome", 2800000), ("Oslo", 1.5)], [(k.title, k.words) for k in top])
p = make("title Firm", "timeline", "  at 2019: Founded", "  2021: Grew", "  card end: Sold")
check("a timeline also takes what is written without its at", {"2019", "2021", "Founded", "Grew", "Sold"} <= set(words(p)) and "end" not in words(p), words(p))
p = make("title Pack", "steps", "  card a: Make a list", "  yes: Passport", "  no: Knife", "  item: Shoes")
arrows = [(e["a"], e["b"]) for e in p.arrows]
check("a yes, a no or an item can be a step, with its arrows", {"Make a list", "Passport", "Knife", "Shoes"} <= set(words(p)) and len(set(arrows)) == 3 and all(a and b and a != b for a, b in arrows), (words(p), arrows))
def empty(form):
    try: return len(make(form).parts)
    except Exception as e: return repr(e)
got = {form: empty(form) for form in ("cycle", "layers", "sequence", "versus", "row", "steps", "grid")}
check("a form with nothing in it is an empty picture", got == dict.fromkeys(got, 0), got)

one = diagram.excalidraw(make("chart line: One", "  A 5"), "d", True)
check("one reading has a dot and labels, but no one-point line",
      all(len(e["points"]) >= 2 for e in one if "points" in e)
      and sum(e["type"] == "ellipse" for e in one) == 1
      and {"One", "A", "5"} <= {e["text"] for e in one if e["type"] == "text"})
two = diagram.excalidraw(make("chart line: Two", "  A 5", "  B 10"), "d", True)
check("two readings still have an axis, a shaded area and a curve", sum(e["type"] == "line" for e in two) == 3)
print("all good" if not bad else f"{len(bad)} wrong: {bad}")
sys.exit(bool(bad))
