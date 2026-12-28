"""Spoken counts and made-up tables: whatever is called out, a number never lands in the wrong row.

    python lab/countdeep_test.py

Numbers in words, in figures and as the voice says them back come out as the same number, amounts with a decimal comma and with a point are read as what they are,
and hundreds of small made-up counts (names that look alike, corrections, rows that move, doubts, taking back) are compared with what was really said.
Then across.py: which cell each value of a copied column goes to, worked out a second time in a plain way.
Everything is made up from a fixed seed. No window, no microphone, no model, and nothing is written to disk.
"""
from here import LAB, ROOT
import random, sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import across, count, pc, undo
good, rnd = [], random.Random(20261)


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def none(name, wrong):
    """A property over many made-up cases: wrong holds the ones that broke it."""
    wrong = list(wrong); check(name, not wrong, (len(wrong), wrong[:5]))


def refuses(says, f):
    try: f()
    except pc.Trouble as e: return says in str(e)
    return False


# ---- numbers --------------------------------------------------------------------------
SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def say(n, link=" and ", dash="-"):
    """A number in words, worked out without count.py."""
    if n < 20: return SMALL[n]
    if n < 100: return TENS[n // 10] + (dash + SMALL[n % 10] if n % 10 else "")
    size, word = (1000, " thousand") if n >= 1000 else (100, " hundred")
    rest = n % size
    return say(n // size, link, dash) + word + ((link if rest < 100 else " ") + say(rest, link, dash) if rest else "")


def number(text): t = count.tokens(text); return count.number(t, 0), len(t)


def numbers():
    some = [*range(0, 1100), *rnd.sample(range(1100, 1_000_000), 600)]
    for name, how in (("with 'and' and hyphens", say), ("without them", lambda n: say(n, " ", " ")), ("in figures", str), ("in figures with commas", lambda n: f"{n:,}")):
        none(f"every number {name} is that number, to its last word", ((how(n), number(how(n))) for n in some if number(how(n)) != ((n, len(count.tokens(how(n)))), len(count.tokens(how(n))))))
    none("a hundred, eleven hundred, a dozen and halves", ((t, number(t)) for t, want in {"a hundred": 100, "a hundred and one": 101, "a thousand and one": 1001, "eleven hundred": 1100, "nineteen hundred and five": 1905, "twenty-five hundred": 2500,
         "a dozen": 12, "half a dozen": 6, "ten dozen": 120, "dozen": 12, "twelve and a half": 12.5, "zero point zero five": .05, "three point one four": 3.14, "a hundred and twenty point five": 120.5, "100 thousand": 100000, "22nd": 22}.items() if number(t)[0] != (want, number(t)[1])))
    none("what is no number is none", (t for t in ("hundred", "thousand", "point five", "a", "a mug", "and", "3b", "12a", "won", "tent", "sixty-ish"[5:], "tenner") if count.tokens(t) and number(t)[0]))
    R = count.Rows([(0, "Napkins", []), (1, "Forks", [])]); one = lambda t: [(" ".join(x.name), x.value, bool(x.add), bool(x.fix)) for x in count.heard_as(t, R)]
    none("as the voice says a number back, so it is understood again", ((n, count.told(n)) for n in [*range(0, 1000), 1013, 1040, 2919, 14014] if one(f"Napkins, {count.told(n)}.") != [("napkins", n, False, False)]))
    told = {}; [told.setdefault(count.told(n), []).append(n) for n in range(3000)]; none("and no two numbers are said the same way", (x for x in told.values() if len(x) > 1))
    none("nor the pairs that sound alike: fourteen and forty never as whole words", (n for n in range(13, 1000) if (n % 100 in range(13, 20) or n % 100 in range(30, 100, 10)) and set(count.told(n).split()) - set(SMALL[:10])))
    none("two numbers and no word which: both are kept, and none is chosen", ((a, b, one(f"Napkins {a}, {b}")) for a, b in (rnd.sample(range(10, 1000), 2) for _ in range(150)) if one(f"Napkins {a}, {b}") != [("napkins", [a, b], False, False)]))
    none("two short ones with a pause between them are no fifty-six, and without it they are", ((a, b) for a in range(2, 10) for b in range(1, 10) if a != b for pause in (1, 0)
         if one(f"Napkins {SMALL[a]}{',' * pause} {SMALL[b]}") != [("napkins", [a, b] if pause and count.told(10 * a + b) != f"{SMALL[a]} {SMALL[b]}" else 10 * a + b, False, False)]))
    none("the last correction counts, however he puts it", ((t, one(t)) for a, b, c in (rnd.sample(range(0, 400), 3) for _ in range(40)) for no in ("no", "sorry", "wait", "make that", "i mean", "actually", "scratch that")
         for t, want in ((f"Napkins, {say(a)}, {no}, {say(b)}", b), (f"Napkins {a}, {no} {b}, no, {c}", c)) if one(t) != [("napkins", want, False, False)]))
    none("'sixteen, not six' and 'not six, sixteen'", ((t, one(t)) for a, b in (rnd.sample(range(1, 200), 2) for _ in range(60)) for t in (f"Napkins {say(a)}, not {say(b)}", f"Napkins, not {b}, {a}") if one(t) != [("napkins", a, False, False)]))
    none("counting along ends at the last one", (n for n in range(3, 20) if one("Napkins " + ", ".join(SMALL[1:n + 1])) != [("napkins", n, False, False)]))
    check("so many more is no count of its own", [one(t) for t in ("Napkins two more", "Napkins another twelve", "Napkins plus 5", "two more napkins")] == [[("napkins", 2, True, False)], [("napkins", 12, True, False)], [("napkins", 5, True, False)], [("napkins", 2, True, False)]], one("two more napkins"))
    def survives(t):
        try: count.heard_as(t, R); count.heard_as(t, R, True); return True
        except Exception as e: return print("   ", repr(e))
    bits = ["Napkins", "forks", "five", "6", "no", "not", "and", "a", "half", "dozen", "hundred", "thousand", "point", ",", ".", "more", "none", "3b", "½", "٣", "²", "\u2019", "i mean", "ß", "\u200b", "🙂", "-", "1,200", "7.", "make that", "to", "\ud800"]
    none("any heap of such words is taken without a fault", (t for t in ("", " ", ",", "\0", *(" ".join(rnd.choices(bits, k=rnd.randint(1, 9))) for _ in range(1500))) if not survives(t)))


# ---- what stands in a cell ----------------------------------------------------------------
def shown(v, mark, group, places):
    text = f"{abs(v):,.{places}f}" if group else f"{abs(v):.{places}f}"
    return "-" * (v < 0) + text.translate(str.maketrans(",.", ".,")) if mark == "," else "-" * (v < 0) + text


def cells():
    some = [round(rnd.uniform(-1, 1) * 10 ** rnd.randint(0, 6), 2) for _ in range(1200)] + [0, 1, 999, 1000, 1000.5, -1000, .05, .5, 1e6]
    for mark, other in (".,", ",."):
        none(f"amounts with {mark!r} before the cents, thousands apart or not, are read as they are", ((v, g, t) for v in some for g in (0, 1) if count.reads(t := shown(v, mark, g, 2), mark) != {float(v)}))
        none(f"and what is written with {mark!r} reads the same again", ((v, count.written(v, mark)) for v in some if count.reads(count.written(v, mark), mark) != {float(v)} or other in count.written(v, mark)))
        none(f"with cents nobody has to be told which style that is ({mark!r})", (t for v in some if count.reads(t := shown(v, mark, 1, 2)) != {float(v)}))
        none(f"a list tells its style by one cell that can only be that ({mark!r})", (x for _ in range(300) if count.marks_of(x := rnd.sample([shown(1000 * rnd.randint(1, 99) + rnd.randint(0, 999), other, 1, 0), shown(rnd.randint(1, 9999) / 100 + .001, mark, 1, 2), "", "Absent", str(rnd.randint(1, 999))], 5)) != mark))
    none("three figures behind one mark can be two numbers, but never behind a nought", (a for a in range(1, 1000) if count.reads(f"{a}.250") != {a * 1000 + 250., a + .25} or count.reads(f"{a},250") != {a * 1000 + 250., a + .25} or count.reads(f"0.{a:03}") != {a / 1000} or count.reads(f"0,{a:03}") != {a / 1000}))
    none("what is no amount is none", (t for t in ("", "-", ".", ",", "5 kg", "1.2.3", "1,234,56", "12%", "Absent", "3a", "1e5", "2026-01-05", "10:30", "²", "--5", "5-") if count.reads(t) or count.amount(t) is not None))
    check("money and thin spaces do not hide it", all(count.reads(t) == {want} for t, want in (("$1,234.50", 1234.5), ("€ 5,50", 5.5), ("£3", 3.), ("1 234,5", 1234.5), ("1\u202f234,5", 1234.5), ("1'234.50", 1234.5), ("1\u2019234.50", 1234.5))))
    none("the same number is the same in both styles, and a tenth or ten times of it is not", ((v, m) for v in some if v for m in ".," if not count.same(count.written(v, m), shown(v, m, 1, 2), m) or count.same(count.written(v, m), shown(v * 10, m, 1, 2), m) or count.same(shown(v, m, 0, 2), shown(v * 100, m, 0, 0), m)))
    check("numbers with noughts in front, words and empty cells", not count.same("0012", "12") and count.same("0012", "0012") and not count.same("Absent", "") and not count.same("0", "") and not count.same("", "0") and count.same("absent", "Absent") and count.same("5", "5.00"))


# ---- whole counts ------------------------------------------------------------------------
class Paper:
    """A list in memory."""
    def __init__(self, host, window): self.rows, self.heads, self.wrote = window.rows, window.heads, []
    def load(self): return list(self.heads), [(i, list(r)) for i, r in enumerate(self.rows)], [False] * (len(self.heads) - 1) + [True]
    def again(self): pass
    def now(self, r):
        if r >= len(self.rows): raise pc.Trouble("gone")
        return list(self.rows[r])
    def write(self, r, c, text): self.rows[r][c] = text; self.wrote.append(self.rows[r][0]); return text


class Mouth:
    def __init__(self): self.said, self.saying = [], []
    def say(self, text): self.said.append(text)
    def hush(self): pass
    def go_on(self): pass


class Still:
    """Its own thread is not needed: each phrase is handed over here."""
    def __init__(self, **k): pass
    def start(self): pass


count.Grid, count.gaming.closed, count.access.reads = Paper, lambda h: None, lambda: False
count.threading = Fake(RLock=count.threading.RLock, Thread=Still)
faults = []


def begin(rows, heads=("Item", "Counted")):
    s = Fake(state="live", alone=True, mouth=None, mode="", moved=0, stilled=0.0, no_ears=lambda: None, ears=Fake(names=None, whole=True, longest=1, peak=.1, apart=None), voice=Mouth(), set_mode=lambda *a: None)
    s.terppilot = Fake(risk=lambda step, w: None, past=undo.Past(), check=lambda: None); s.terppilot.past.begin()
    c = count.Count(Fake(s=s, push=lambda **m: None, log=lambda *a, **k: faults.append((a, k)), said="", addons={}, terppilot=s.terppilot))
    c.serve(dict(do="count"), Fake(at=dict(window_id=0), rows=rows, heads=list(heads))); return c


def tell(c, *lines):
    n = len(c.voice.said)
    for text in lines:
        if c.asking: c.asking.at = 0
        c.take(text, time.perf_counter())
    return " ".join(c.voice.said[n:])


def full(rows): return {r[0]: r[-1] for r in rows if r[-1]}


NAMES = dict(plain="Blue mugs|Red mugs|Blue jugs|Tea towels|Napkins|Forks|Steak knives|Water jugs|Milk jugs|Whisks|Cooling racks|Door handles", numbered="|".join(f"Room {i}" for i in range(1, 26)),
             sizes="Screws 3 mm|Screws 5 mm|Screws 8 mm|Screws 12 mm|Bolts 3 mm|Bolts 5 mm|Bolts 12 mm|Bolts 20 cm|Nuts", people="Maya Ortiz|Leo Brandt|Lea Brandt|Dan Cole|Don Cole|Anna Meyer|Tim Kirk|Tom Church|Zoë Müller",
             inside="Three-ring binders|Ring binders|Two-door cabinet|2 ply paper|3 ply paper|Four-way valve|Valve|10 inch pan|12 inch pan|Tray 100|Tray 1000|Tray 1", letters="Plan A|Plan B|Class 3a|Class 3b|Vitamin C|Vitamin D|A4 paper|A5 paper|Phase one|Phase two")
HOW = (str, say, lambda n: say(n, " "), lambda n: f"{n:,}", count.told)


def counts():
    for kind, names in NAMES.items():
        names, wrong, missing, spoken = names.split("|"), [], [], 0
        for _ in range(30):
            pick = rnd.sample(names, rnd.randint(4, min(12, len(names)))); rows = [[x, ""] for x in pick]; c = begin(rows)
            want = {x: rnd.choice((rnd.randint(0, 30), rnd.randint(31, 1500))) for x in rnd.sample(pick, 4)}
            lines = [f"{rnd.choice((x, x.lower(), x.upper()))}{rnd.choice((', ', ' ', '. '))}{rnd.choice(HOW)(v)}." for x, v in want.items()]
            if rnd.random() < .3: lines = [" ".join(lines)]
            for text in lines:
                tell(c, text); rnd.random() < .3 and rnd.shuffle(rows)               # somebody sorts the list between two lines
            got = full(rows); spoken += len(want); wrong += [(lines, x, v) for x, v in got.items() if str(want.get(x)) != v]; missing += [(lines, x) for x in want if x not in got]
            if set(got) - set(want) or len({d.row.label for d in c.done}) != len(got): wrong.append((lines, got, "done"))
            c.stop(); [d.back() for job in c.host.terppilot.past.jobs() for d in job]
            full(rows) and wrong.append((lines, full(rows), "undo"))
        none(f"{kind}: {spoken} counts, none in another row, none another number, and undo leaves nothing", wrong)
        check(f"{kind}: and what is said by its whole name is in", len(missing) <= (.12 * spoken if kind == "inside" else 0), missing[:4])       # "Three-ring binders" with ring binders in the list is asked about


def corrections():
    """Names that look nothing like each other, and many ways to change his mind. A second list is kept in the plainest way."""
    wrong, names = [], "Mugs|Napkins|Towels|Forks|Saucers|Candles|Buckets".split("|")
    for _ in range(100):
        rows, sheet, last, log, steps = [[x, ""] for x in names], {}, None, [], []; c = begin(rows)
        for _ in range(8):
            what, x, v = rnd.choice("say say say fix move back more again next".split()), rnd.choice(names), rnd.randint(1, 900)
            free = [n for n in names if n not in sheet]
            def goes(name, n): steps.append((name, sheet.get(name))); sheet[name] = n; return name
            def back(): name, was = steps.pop(); sheet.pop(name) if was is None else sheet.update({name: was})
            if what == "fix" and last: line, sheet[last] = f"No, {rnd.choice(HOW)(v)}", v
            elif what == "move" and last and x in free: line = f"No, {x} {say(v)}"; back(); last = goes(x, v)
            elif what == "more" and last: line = f"{last} {say(v)} more"; goes(last, sheet[last] + v)
            elif what == "back" and last: line = "Undo that"; back(); last = None
            elif what == "again" and last: line = f"{last}, {sheet[last]}"
            elif what == "next" and last:
                x = next((n for n in names[names.index(last) + 1:] if n not in sheet), None)
                if not x: continue
                line = rnd.choice(HOW)(v); last = goes(x, v)
            elif free: x = rnd.choice(free); line = f"{x}, {rnd.choice(HOW)(v)}"; last = goes(x, v)
            else: continue
            tell(c, line); log.append(line)
            if full(rows) != {n: str(v) for n, v in sheet.items()}: wrong.append((log, full(rows), sheet)); break
            if last is None and rnd.random() < .5: break
        c.stop(); state, done = (c.list, c.rows, c.body, c.heads, c.names, c.col, c.marks), list(c.done); left = c.undo(state, done)
        if left or full(rows): wrong.append((log, "undo", left, full(rows)))
    none("100 counts with corrections, more of the same, numbers alone and taking back: each cell as in a second list, and undo takes all of it out", wrong)


def doubts():
    wrong = []
    for _ in range(60):
        rows = [[x, ""] for x in rnd.sample("Screws 5 mm|Screws 8 mm|Blue mugs|Red mugs|Water jugs|Milk jugs|Napkins".split("|"), 7)]; c = begin(rows); v, w = rnd.sample(range(2, 500), 2)
        word = rnd.choice(("Screws", "Mugs", "Jugs")); fits = [r[0] for r in rows if word.lower() in r[0].lower()]
        tell(c, f"{word}, {say(v)}", f"Garden hoses, {w}", f"Napkins {w}, {v}" if min(v, w) > 9 else f"Napkins {w + 10}, {v + 10}")
        if full(rows) or len(c.doubts) != 3: wrong.append(("written before he was asked", word, full(rows), [d.kind for d in c.doubts]))
        nth = rnd.randint(0, 1); tell(c, "done", ("the first one", "the second one")[nth], "skip", str(w))
        if full(rows) != {fits[nth]: str(v), "Napkins": str(w)} or c.on: wrong.append((word, v, w, full(rows), c.voice.said[-1]))
    none("a name that two rows have, one that no row has, and two numbers: nothing is written until he says which", wrong)
    wrong = []
    for had in ("8", "Absent", "1,5", "12.50", "?"):
        for text, ok in (("no", 0), ("skip", 0), ("yes", 1)):
            rows = [["Mugs", had], ["Napkins", ""], ["Forks", ""]]; c = begin(rows); tell(c, "Mugs, 31", "Napkins, 4"); quiet = rows[0][1] == had; tell(c, "done", text)
            if not quiet or rows != [["Mugs", "31" if ok else had], ["Napkins", "4"], ["Forks", ""]]: wrong.append((had, text, quiet, rows))
    none("a cell with something in it keeps it until he says yes", wrong)
    wrong = []
    for old in (3, 10, 47, 300):
        for by in (1, 4, 6, 40):
            rows = [["Mugs", str(old), ""], ["Forks", "5", ""]]; c = begin(rows, ("Item", "Last count", "Counted")); tell(c, f"Mugs, {say(old * by)}"); absurd = old * by > max(5 * old, 10)
            if bool(rows[0][2]) == absurd or absurd != ([d.kind for d in c.doubts] == ["big"]): wrong.append((old, by, rows))
            c.stop()
    none("far more than the last time is asked about, and nothing else", wrong)
    wrong = []
    for mark in ".,":
        for _ in range(40):
            a, b, n = round(rnd.randint(3000, 99999) / 100 + .01, 2), rnd.randint(20, 99) + .5, rnd.randint(1, 90); rows = [["Mugs", shown(a, mark, 1, 2)], ["Napkins", shown(b, mark, 0, 1)], ["Forks", shown(3.25, mark, 0, 2)]]; c = begin(rows)
            tell(c, "yes", f"Mugs {say(n)} more", f"Napkins {say(n)} point five")
            if count.reads(rows[0][1], mark) != {round(a + n, 2)} or rows[1][1] != f"{n}{mark}5" or c.doubts or rows[2][1] != shown(3.25, mark, 0, 2): wrong.append((a, b, n, mark, rows))
            c.stop()
    none("counting over a list with cents: added up and written in the style of that list", wrong)
    rows = [["Mugs", ""], ["Napkins", ""], ["Total", "0"], ["Grand total", ""], ["", ""]]; c = begin(rows); tell(c, "5", "6", "7", "Total, eight"); check("a total and an empty row are no rows to count into", rows[2:] == [["Total", "0"], ["Grand total", ""], ["", ""]] and full(rows[:2]) == {"Mugs": "5", "Napkins": "6"}, rows); c.stop()
    rows = [["Mugs", ""], ["Napkins", ""], ["Forks", ""]]; c = begin(rows); tell(c, "Napkins, 5"); rows[1][0] = "Straws"; tell(c, "No, six"); check("a row that has another name by now is left alone", rows == [["Mugs", ""], ["Straws", "5"], ["Forks", ""]], rows); c.stop()
    check("and nothing went wrong unseen in all of these counts", not faults, faults[:3])


def names():
    wrong = []
    for kind, some in NAMES.items():
        R = count.Rows([(i, x, []) for i, x in enumerate(some.split("|"))])
        for x in R.all:
            for said in (x.label, x.label.upper(), x.label.lower() + "s", "the " + x.label, x.short):
                hits, sure = R.find(count.tokens(said))
                if x not in hits or sure and len(hits) == 1 and hits[0] is not x: wrong.append((said, [h.label for h in hits], sure))
        if any(b and R.beside(b) is None for b in map(R.beside, R.all)): wrong.append((kind, "beside"))
        before = R.all; again = count.Rows([(i + 7, x.label, []) for i, x in enumerate(reversed(before))], before)
        if {id(x) for x in again.all} != {id(x) for x in before} or [x.r for x in again.all] != list(range(7, 7 + len(before))): wrong.append((kind, "moved"))
        wrong += [("short", x.short, x.label) for x in R.all if sum(y.label.split()[:len(x.short.split())] == x.short.split() for y in R.all) != 1 and x.short != x.label]
    none("each row is found by its own name, however it is written, and never taken for a neighbour", wrong)
    R = count.Rows([(0, "Dan", []), (1, "Don", []), (2, "Kim", [])]); check("a name is told from the one beside it, both ways", [R.beside(x) and R.beside(x).label for x in R.all] == ["Don", "Dan", None])
    check("no name and strange names find nothing for certain", all(not R.one(count.tokens(t)) for t in ("", "...", "Garden hose", "🙂", "12")))


# ---- a column from one table into another -------------------------------------------------
def table(name, heads, body, apart=False, sheet=False):
    """apart: the heading is no row of its own. sheet: the columns are called A, B, C, and the names stand in row 1."""
    t, grid = object.__new__(across.Table), body if apart else [heads, *body]
    t.el, t.where, t.name, t.sheet, t.part = None, "a window", name, True, False
    if sheet: grid, apart = [heads, *body], True
    t.cells = {(r, c): dict(text=x) for r, row in enumerate(grid) for c, x in enumerate(row)}; t.high, t.wide = len(grid), len(heads)
    t.heads, t.first = ([chr(65 + c) for c in range(len(heads))] if sheet else list(heads)), int(apart); return t


def tables():
    a, wrong = across.Across(None), []
    for _ in range(400):
        look, there = [rnd.choice(({}, dict(apart=True), dict(sheet=True))) for _ in "ab"]; n, had, room = rnd.randint(1, 7), rnd.randint(0, 3), rnd.randint(7, 9)
        body = [[f"TP-{100 + i}", rnd.choice(("", "x y", "5,50")), str(rnd.randint(1, 99))] for i in range(n)]; keys = [r[0] for r in body] + ["TP-1"]; rnd.shuffle(keys)
        s, d = table("t1", ["Order", "Note", "Price"], body, **look), table("t2", ["Sum", "Number", "Remark"], [["1", "old", ""]] * had + [["", "", ""]] * room, **there); a.tables = dict(t1=s, t2=d)
        head = 0 if there.get("apart") else 1; low = head + had                 # the first empty line, as the cells are counted
        def goes(step): return a.plan(dict({"from": "t1", "to": "t2", "cols": {"Order": "Number", "Price": "Sum"}}, **step), d)
        full = {(low + i, c): r[k] for i, r in enumerate(body) for k, c in ((0, 1), (2, 0))}
        if goes({}) != full: wrong.append(("all", look, there, goes({}), full))
        shift, down = int(bool(look.get("sheet"))), int(bool(there.get("sheet"))); only = sorted(rnd.sample(range(n), rnd.randint(1, n)))
        if goes(dict(only=[i + 1 + shift for i in only], row=had + 2 + down)) != {(low + 1 + i, c): body[j][k] for i, j in enumerate(only) for k, c in ((0, 1), (2, 0))}: wrong.append(("only", look, there, only))
        if a.plan(dict(cols=["Remark", "Number"], rows=[["a  b", 7], ["c\nd", None]]), d) != {(low, 2): "a b", (low, 1): "7", (low + 1, 2): "c d", (low + 1, 1): ""}: wrong.append(("rows", there))
        d = a.tables["t2"] = table("t2", ["Number", "Sum"], [[k.lower() if rnd.random() < .3 else k, ""] for k in keys], **there); want = {(head + i, 1): r[2] for i, k in enumerate(keys) for r in body if r[0] == k}
        if a.plan({"from": "t1", "cols": {"Price": "Sum"}, "by": {"Order": "Number"}}, d) != want: wrong.append(("by", look, there))
        if s.last([0]) != n + shift or s.describe().count("\n") != n + shift: wrong.append(("last", look, s.last([0]), n))
    none("400 made-up pairs of tables: each value goes beside its own number, below what is there, whatever kind of heading they have", wrong)
    s = table("t1", ["Order", "Price"], [["A", "1"], ["A", "2"], ["B", "3"], ["B", "3"]]); d = table("t2", ["Number", "Sum", "Sum left"], [["B", "", ""], ["b", "", ""], ["C", "", ""]]); a.tables = dict(t1=s, t2=d); go = lambda **k: a.plan({"from": "t1", "cols": {"Price": "Sum"}, **k}, d)
    check("by order number: two columns cannot go into one even under different names", refuses("the same one", lambda: go(cols={"Price": "Sum", "Order": "sum"}, by={"Order": "Number"})))
    check("the same number twice with one value is fine", go(by={"Order": "Number"}) == {(1, 1): "3", (2, 1): "3"}, go(by={"Order": "Number"})); d.cells[3, 0]["text"] = "A"
    check("with two values nobody guesses", refuses("more than once", lambda: go(by={"Order": "Number"})))
    check("no row in common, a row that is not there, two columns into one, a row too short, a table nobody read", refuses("no row has", lambda: go(by={"Price": "Number"})) and refuses("only 4 rows", lambda: go(only=[5])) and refuses("only 4 rows", lambda: go(only=[0])) and refuses("the same one", lambda: go(cols={"Price": "Sum", "Order": "Sum"}))
          and refuses("one value for each", lambda: a.plan(dict(cols=["Number", "Sum"], rows=[["x"]]), d)) and refuses("no table", lambda: a.plan({"from": "t9", "cols": {}}, d)) and refuses("nothing in", lambda: a.plan(dict(cols=["Number"], rows=[]), d)) and refuses("which column", lambda: go(cols=["Price"])))
    check("a column by its name first, by a part of it only when one fits", d.column(" sum ") == 1 and d.column("left") == 2 and d.column("NUMBER") == 0 and refuses("no one column", lambda: d.column("su")) and refuses("no one column", lambda: d.column("Weight")) and refuses("no one column", lambda: d.column("")))
    big = table("t1", ["Order", "Note"], [[f"TP-{i}", "n" * 300] for i in range(200)]); text = big.describe(2000); check("a long table is cut with a word about it, and each cell too", len(text) < 3000 and "are not listed, but fill takes them too" in text and "n" * 121 not in text, len(text))
    none("the same value, however a sheet writes it", ((v, x) for v in [0, 1, 12, 1200, 1234.5, .5, -3, -1200.25] + [rnd.randint(1, 10 ** 7) / 4 for _ in range(300)] for x in (f"{v:,.2f}", f"${v:,.2f}", f" {v} ", f"{v:,.3f}") if not across.alike(str(v), x) or across.alike(str(v), f"{v + 1:,.2f}") or across.alike(str(v), f"{v}%")))
    check("noughts in front are part of it, and nothing is not nought", not across.alike("0012", "12") and not across.alike("007", "7") and across.alike("0012", "0012") and not across.alike("0", "") and not across.alike("", "0") and not across.alike("TP-1", "TP-10") and across.alike("a\n b\ufffc", "A b") and across.alike("0.5", ".5"))
    check("what a sheet would work out is seen", all(map(across.FORMULA.match, ("=1+1", "=HYPERLINK(1)", "+SUM(A1)", "@SUM(A1)", "-cmd|x(1)"))) and not any(map(across.FORMULA.match, ("-5", "+49 151", "a=b", "@name", "TP-1", "(5)"))))
    for heads in (["ID", "QT"], ["ID", "CC"], ["S", "M"], ["A", "O"][::-1], ["ID"], ["", "ID"]):
        for apart in (False, True):
            wide = [["Pencil", "2"], ["Pen", "7"], ["Ink", "9"]]; body = [r[:len(heads)] for r in wide]; s = table("t1", heads, body, apart=apart); d = table("t2", ["Item", "Quantity"][:len(heads)], [["", ""]] * 4)
            a.tables = dict(t1=s, t2=d); named = {h: x for h, x in zip(heads, d.heads) if h}; got = a.plan({"from": "t1", "to": "t2", "cols": named}, d); want = {(1 + i, c): r[c] for i, r in enumerate(body) for c, h in enumerate(heads) if h}
            check(f"short headings in capitals are no column letters, and the first row goes along: {heads}{', a row of their own' * apart}", got == want, got)
    d = table("t2", ["ID", "QT"], [["", ""]] * 4); check("nor is the first row of such a table left empty", a.plan(dict(cols=["ID"], rows=[["7"]]), d) == {(1, 0): "7"}, a.plan(dict(cols=["ID"], rows=[["7"]]), d))
    for heads in (["A", "B"], ["", "A", "B"], ["A", "C"], ["C", "D"], ["Z", "AA"]):
        s = table("t1", heads, [["", "Item", "Sum"][-len(heads):], ["", "Pen", "7"][-len(heads):]], apart=True); a.tables = dict(t1=s); d = table("t2", ["Item", "Quantity"], [["", ""]] * 4)
        got = a.plan({"from": "t1", "cols": {"Item": "Item", "Sum": "Quantity"}}, d); check(f"column letters are still seen, and the names in the first row are no values: {heads}", s.lettered and got == {(1, 0): "Pen", (1, 1): "7"}, got)
    s = table("t1", ["Item", "Sum"], [["Pen", "7"], ["Ink", "9"]]); a.tables = dict(t1=s); d = table("t2", ["Item", "Quantity"], [["Pen", ""], ["Ink", ""]]); go = lambda **k: a.plan({"from": "t1", "cols": {"Sum": "Quantity"}, **k}, d)
    check("an empty choice of rows is not all of them", refuses("names no row", lambda: go(only=[])) and refuses("names no row", lambda: go(only=[], by={"Item": "Item"})) and list(go(only=None).values()) == list(go().values()) == ["7", "9"] and list(go(only=[2]).values()) == ["9"])
    check("a row number cannot be split into digits or rounded down", all(refuses("row numbers", lambda: go(only=x)) for x in ("12", [1.9], [True], {"1": 2})) and list(go(only=["2"]).values()) == ["9"])
    s = table("t1", ["Item", "Sum"], [["Item", "35"], ["Pen", "2,50"]])
    d = table("t2", ["Item", ""], [["Pen", ""], ["Ink", ""]], sheet=True)
    a.tables = dict(t1=s)
    match = lambda **k: a.plan({"from": "t1", "cols": {"Sum": "B"}, "by": {"Item": "Item"}, **k}, d)
    check("a value equal to a sheet heading does not match the header row", match() == {(1, 1): "2,50"} and refuses("no row has", lambda: match(only=[1])))
    for heads in (["A", "ID"], ["ID", "IE"], ["A", "B"]):
        for apart in (False, True):
            s = table("t1", heads, [["Pen", "2,50"], ["Ink", "9"]], apart=apart)
            s.sheet = False
            d = table("t2", ["Item", "Quantity"], [["", ""]] * 2)
            a.tables = dict(t1=s)
            got = a.plan({"from": "t1", "cols": dict(zip(heads, d.heads))}, d)
            check(f"an ordinary table keeps the first value even under {heads}, apart={apart}", got == {(1, 0): "Pen", (1, 1): "2,50", (2, 0): "Ink", (2, 1): "9"}, got)


if __name__ == "__main__":
    began = time.perf_counter()
    for part in (numbers, cells, names, counts, corrections, doubts, tables):
        at = time.perf_counter(); part(); print(f"      {part.__name__}: {time.perf_counter() - at:.1f} s")
    print(f"{sum(good)} of {len(good)} in {time.perf_counter() - began:.1f} s"); sys.exit(not all(good))
