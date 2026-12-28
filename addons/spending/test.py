"""The add-on's own test: sentences, the table as Excel and people leave it, and everything that must not happen to somebody's list."""
import csv
import errno
import io
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

import pc                                       # what host.keep writes with

a, host = load(__file__)
real, said, table = a.real, a.module.said, sys.modules["addon_spending.table"]
real.today = lambda: date(2026, 12, 23)         # a Wednesday
table.separator = lambda: ","
file = real.table.path
TOP = "Date,Amount,Currency,What,Category\r\n"


def do(act, **step):
    return a.serve(dict(do="spending", act=act, **step), None)


def put(text, code="utf-8-sig"):
    file.write_bytes(text if isinstance(text, bytes) else text.encode(code))
    real.last = None


def rows():
    return list(csv.reader(io.StringIO(file.read_bytes().decode("utf-8-sig"), newline="")))


def fails(says, act, **step):
    """It does not work, says why, and the table is byte for byte what it was."""
    was = file.read_bytes() if file.exists() else None
    try:
        out = do(act, **step)
    except RuntimeError as e:
        assert says in str(e) and "mistake in it" not in str(e), e
    else:
        raise SystemExit(f"{act} {step} should not have worked: {out}")
    assert (file.read_bytes() if file.exists() else None) == was, "it said no and changed the table"
    assert not list(file.parent.glob("*.new")), "it left something lying about"


# ---- sentences -------------------------------------------------------------------
q = lambda text: a.quick(text, None)
add = lambda amount, what, **more: dict(do="spending", act="add", amount=amount, what=what, **more)
OURS = {
    "I spent 12.50 on lunch.": add("12.50", "lunch"), "Hey Terp, I spent $1,250 on rent, please": add("1250", "rent", currency="$"), "I just spent 12,50 € on lunch": add("12.50", "lunch", currency="€"),
    "forty dollars for gas yesterday": add("40", "gas", currency="dollars", when="yesterday"), "I paid two hundred and fifty euros for a hotel on Monday": add("250", "hotel", currency="euros", when="on monday"),
    "Yesterday I spent 8 on coffee": add("8", "coffee", when="yesterday"), "Log an expense: 9 pounds for a bus ticket": None, "log an expense of 9 pounds for coffee": add("9", "coffee", currency="pounds"),
    "How much did I spend on food this month?": dict(do="spending", act="sum", what="food", period="this month"), "how much have I spent this week on coffee": dict(do="spending", act="sum", what="coffee", period="this week"),
    "What was my biggest expense this week?": dict(do="spending", act="biggest", period="this week"), "undo the last expense": dict(do="spending", act="remove"), "What was my last expense?": dict(do="spending", act="list", n=1)}
for text, step in OURS.items():
    assert q(text) == step, (text, q(text))
for text in """i spent 12 on|i spent two hours on lunch|i spent 20 minutes on the bus|i spent 1.250 on rent|i spent twelve fifty on lunch|i spent 12 on lunch and 5 on coffee|i spent 12.50 on lunch?|did i spend 12 on lunch
i spent 40 on ramen|i spent 12 on lunch last week|i spent 12 on the lunch|forty dollars for gas|forty for gas yesterday|send sam forty dollars for gas yesterday|how much did i spend|how much did i spend on this|how much did i spend on claude today
how much does lunch cost|what is my biggest problem this week|undo|undo that|undo the last change|delete the last row|delete the last expense column|that was 15 not 50|show me my email|add lunch to my shopping list|add up the expenses in this sheet|total the amount column
count my expenses out loud|take a note: i spent 12 on lunch|i should not have spent 12 on lunch|remind me that i spent 12 on lunch|i spent -5 on lunch|i spent 0 on lunch|search for lunch|i paid 12 for not lunch""".replace("\n", "|").split("|"):
    assert q(text) is None, (text, q(text))

# ---- amounts and days ------------------------------------------------------------
D = Decimal
for text, point, n in (("12.50", ".", D("12.50")), ("12,5", ".", D("12.5")), ("1,250", ".", D(1250)), ("1.250", ".", None), ("1.250", ",", D(1250)), ("1,250", ",", None), ("1.250,50", ".", D("1250.50")), ("1,250,000.99", ".", D("1250000.99")), ("1,25,0", ".", None),
                       ("12.505", ".", None), ("-5", ".", D(-5)), ("1e5", ".", None), ("nan", ".", None), ("", ".", None), ("12.", ".", None), ("²", ".", None), ("٣", ".", None)):
    assert said.number(text, point) == n and not isinstance(said.number(text, point), float), (text, point, said.number(text, point))
assert [said.counted(x) for x in ("forty five", "two hundred and fifty", "three thousand two hundred", "twelve fifty", "five twenty", "hundred")] == [45, 250, 3200, None, None, None]
now = date(2026, 12, 23)
for text, d in (("on Monday", (2026, 12, 21)), ("last wednesday", (2026, 12, 16)), ("wednesday", (2026, 12, 23)), ("friday", (2026, 12, 18)), ("the 24th", (2026, 11, 24)), ("the 31st", (2026, 10, 31)), ("29 february", (2024, 2, 29)), ("December 3rd, 2025", (2025, 12, 3)), ("two days ago", (2026, 12, 21))):
    assert said.day(text, now) == date(*d), (text, said.day(text, now))
for text, since, until in (("last month", (2026, 11, 1), (2026, 11, 30)), ("this week", (2026, 12, 21), (2026, 12, 23)), ("last week", (2026, 12, 14), (2026, 12, 20)), ("february 2024", (2024, 2, 1), (2024, 2, 29)), ("last 7 days", (2026, 12, 17), (2026, 12, 23)), ("since monday", (2026, 12, 21), (2026, 12, 23)),
                           ("2026-03-01 to 2026-03-14", (2026, 3, 1), (2026, 3, 14))):
    assert said.span(text, now)[:2] == (date(*since), date(*until)), (text, said.span(text, now))
assert said.span("last month", date(2027, 1, 31))[:2] == (date(2026, 12, 1), date(2026, 12, 31))

# ---- noting, and what a sum covers --------------------------------------------------
assert "Nothing is noted" in do("sum") and not file.exists(), "asking made a file"
assert do("add", amount="12.50", what="lunch") == "Noted: 12.50 for lunch, today."
assert file.read_bytes() == b"\xef\xbb\xbfDate,Amount,Currency,What,Category\r\n2026-12-23,12.50,,lunch,food\r\n", file.read_bytes()
put(TOP)
assert do("add", amount="forty dollars", what="gas", when="yesterday") == "Noted: $40 for gas, yesterday."
assert do("add", amount=12.5, what="Lunch") == "Noted: $12.50 for Lunch, today.", "nothing said is the currency used most"
do("add", amount="0.10", what="snack"); do("add", amount="0.20", what="snack")
do("add", amount="8", currency="euros", what="café, 2 people", when="2026-12-01", category="food")
do("add", amount="99", what="dinner", when="2026-11-30")
assert do("sum", what="food", period="this month") == "$12.80, and €8 for food since 1 December, from 4 expenses. I do not add different currencies together.", do("sum", what="food", period="this month")
assert do("sum", what="snacks") == "$0.30 for snacks today, from 2 expenses.", do("sum", what="snacks")
assert do("sum", period="last month") == "$99 from 1 November to 30 November, from 1 expense."
assert do("sum") .startswith("$151.80, and €8 since 30 November, the first one noted, from 6 expenses."), do("sum")
assert do("biggest", period="this week") == "$40 for gas, yesterday. That is the biggest since Monday 21 December."
both = do("biggest", period="this month")
assert "$40 for gas" in both and "€8 for café" in both and "do not compare" in both, both
assert "Nothing is noted for rent since 1 December." == do("sum", what="rent", period="this month")
assert do("list", n=1) == "$99 for dinner, 30 November.\nAnd 5 more since 30 November, the first one noted.", do("list", n=1)
assert rows()[5] == ["2026-12-01", "8.00", "EUR", "café, 2 people", "food"] and len(rows()) == 7
assert not host.asked, "noting and asking need no yes"

# ---- what is not an expense --------------------------------------------------------
fails("not sure which amount", "add", amount="1.250", what="rent")
fails("not sure which amount", "add", amount="twelve fifty", what="lunch")
for amount in (0, "-5", "10000000", "nan", float("inf"), "99999999999999999999999"):
    fails("", "add", amount=amount, what="lunch")
for amount in (None, True, "", [5], {}):
    fails("tell me the amount", "add", amount=amount, what="lunch")
fails("what it was for", "add", amount="5", what=" \u200b\n")
fails("card or account number", "add", amount="5", what="4111 1111 1111 1111")
fails("do not know the currency", "add", amount="5", what="lunch", currency="doubloons")
fails("not come yet", "add", amount="5", what="lunch", when="2026-12-24")
fails("which day", "add", amount="5", what="lunch", when="last week")
fails("no such day", "add", amount="5", what="lunch", when="2026-02-30")
fails("which day", "sum", period="when it rained")
fails("cannot do", "pay", amount="5")
fails("cannot do", "load")

# ---- a sentence that is a formula ------------------------------------------------------
for evil in ("=1+1", "+cmd|' /C calc'!A0", "-2+3", "@SUM(A1:A9)", "\t=1+1", "'=1+1", '"=1+1"', '",=1+1', "lunch;=1+1", "lunch,=1+1", "lunch\r\n=1+1", "lunch\t=1+1", "＝1+1", "a\n2026-12-01,5,USD,x,y", "x ; ' = 1", "a,'=1"):
    for sep in ",;":
        put(TOP.replace(",", sep))
        do("add", amount="5", what=evil, category=evil)
        text = file.read_bytes().decode("utf-8-sig")
        assert len(re.findall(r"\n", text)) == 2, (evil, text)
        for cut in ",;\t":                      # Excel elsewhere cuts at another sign than the one it was written with
            for row in csv.reader(io.StringIO(text, newline=""), delimiter=cut):
                assert not any(x.strip().strip("\"'")[:1] in "=+-@＝＋－＠" and not x.startswith("'") for x in row if x.strip().strip("\"'")), (evil, row)

# ---- as Excel and people leave it ------------------------------------------------------
put("Date;Amount;Currency;What;Category\r\n23.12.2026;1.250,50;EUR;Miete;home\r\n22.12.2026;12,5;;Kaffee;food\r\n", "cp1252")
assert do("sum", what="rent") .startswith("Nothing") and "€1,250.50 for home" in do("sum", what="home")
do("add", amount="3.20", what="Brötchen", currency="EUR")
assert file.read_bytes().endswith("2026-12-23;3,20;EUR;Brötchen;\r\n".encode("cp1252")), "it did not go on the way the file is written"
fails("CSV UTF-8", "add", amount="3", what="寿司")
put(TOP + "12/3/2026,5.00,USD,lunch,food\r\n12/22/2026,7.00,USD,lunch,food\r\n")
assert "$5 for lunch, 3 December" in do("list") and "$12" in do("sum")
put(TOP + "3/12/2026,5.00,USD,lunch,food\r\n22/12/2026,7.00,USD,lunch,food\r\n")
assert "$5 for lunch, 3 December" in do("list")
put(TOP + "3/2/2026,5.00,USD,lunch,food\r\n4/4/2026,7.00,USD,lunch,food\r\n")
assert do("sum").startswith("$7 since 4 April") and "could not read line 2 " in do("sum"), "a day that can be two days was guessed"
put(TOP + "2026-12-22,$5.00,,lunch,\r\nTotal,5.00,,,\r\n,,,,\r\n2026-12-23,lots,USD,shoes,clothes\r\n2026-12-23,4,USD,thing,\r\n2027-01-05,9,USD,lunch,food\r\n")
got = do("sum", what="food", period="this month")
assert got.startswith("$5 for food") and "lines 3, 5 of the table" in got and "1 more expense without a category is not in it" in got and "1 expense dated later than today is not in it" in got, got
put("sep=,\r\nWhat,Note,Amount,Currency,Date,Category\r\nlunch,\"with \"\"Al\"\", inside\",50.00,USD,2026-12-22,food\r\n")
host.yes = True
do("change", was="50", amount="15")
assert file.read_bytes().endswith(b'\r\nlunch,"with ""Al"", inside",15.00,USD,2026-12-22,food\r\n'), "the user's own column was touched"
do("add", amount="6", what="tea")
assert rows()[-1] == ["tea", "", "6.00", "USD", "2026-12-23", "food"]
put(TOP + '2026-12-22,5.00,USD,"lunch\r\nwith cake",food\r\n2026-12-22,7.00,USD,tea,food')     # a line break in a cell, and no end to the last line
do("add", amount="6", what="tea")
assert len(rows()) == 4 and "$18" in do("sum") and rows()[1][3] == "lunch\r\nwith cake"
host.yes = False

# ---- cut off, damaged, held by another program ---------------------------------------------
put(TOP + "2026-12-22,5.00,USD,lunch,food\r\n2026-12-23,1")            # it was 12.50
got = do("sum")
assert got.startswith("$5 ") and "line 3" in got, got
do("add", amount="2", what="tea")
assert "$7 " in do("sum") and file.read_bytes().endswith(b"2026-12-23,1\r\n2026-12-23,2.00,USD,tea,food\r\n")
put(TOP + '2026-12-22,5.00,USD,"milk, br\r\n2026-12-22,7.00,USD,"eggs, x",food\r\n')
assert do("sum").startswith("$7 ") and "line 2 " in do("sum")
fails("line 2 of the expense table has a quotation mark", "add", amount="5", what="lunch")
for broken in (b"Date,Amo", b"\0" * 200, b"\xff\xfeD\0a\0t\0e\0", b"hello\r\nworld\r\n", TOP.encode()[:-12]):
    put(broken)
    fails("I left it as it is", "add", amount="5", what="lunch")
    fails("", "sum")
put(b"")
do("add", amount="5", what="lunch")
assert rows()[0][0] == "Date" and len(rows()) == 2

opened, moved = Path.open, Path.replace


def held(self, mode="r", *more, **else_):
    if self.name == "spending.csv" and ("a" in mode or "w" in mode):
        raise PermissionError(13, "held")
    return opened(self, mode, *more, **else_)


def fixed(self, to):
    raise PermissionError(13, "held")


host.yes = True
Path.open, Path.replace = held, fixed
try:
    fails("open in another program, such as Excel", "add", amount="7", what="tea")
    fails("open in another program, such as Excel", "remove")
    fails("open in another program, such as Excel", "change", amount="7")
    assert "$5" in do("sum") or "5 today" in do("sum"), "it can still be read"
finally:
    Path.open, Path.replace = opened, moved


class Full:
    """A disk that is full after a few letters."""

    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.f.close()

    def __getattr__(self, what):
        return getattr(self.f, what)

    def write(self, data):
        self.f.write(data[:9])
        raise OSError(errno.ENOSPC, "full")


Path.open = lambda self, mode="r", *more, **else_: Full(opened(self, mode, *more, **else_)) if "a" in mode else opened(self, mode, *more, **else_)
try:
    fails("disk is full", "add", amount="7", what="tea")
finally:
    Path.open = opened


class Half(io.FileIO):
    def write(self, data):
        super().write(data[:9])
        raise OSError(errno.ENOSPC, "full")


pc.open = lambda path, mode: Half(path, mode)
try:
    fails("disk is full", "remove")
finally:
    del pc.open
real.table.lock.write_text("x")
fails("LibreOffice", "add", amount="7", what="tea")
real.table.lock.unlink()

# written, but something else stands there afterwards: then it is not told as noted
write, table.Table.row = table.Table.row, lambda self, e, *more: write(self, table.Entry(e.on, e.amount * 10, e.currency, e.what, e.category), *more)
try:
    do("add", amount="7", what="tea")
    raise SystemExit("it said noted, and another sum stands there")
except RuntimeError as e:
    assert "does not stand there" in str(e), e
finally:
    table.Table.row = write

# ---- taking back and changing: with a yes only, and only what was shown ------------------------
put(TOP + "2026-12-20,50.00,USD,shoes,clothes\r\n2026-12-22,50.00,USD,lunch,food\r\n2026-12-23,4.00,USD,tea,food\r\n")
was, host.yes = file.read_bytes(), False
host.asked.clear()
assert do("remove") == "It is still there." and do("change", was="50", amount="15") == "It is as it was." and file.read_bytes() == was
assert host.asked == ["Remove from your expenses: $4 for tea, 23 December 2026", "Change the expense $50 for lunch, 22 December 2026, to $15 for lunch, 22 December 2026"], host.asked
fails("no expense like that", "remove", find="rent")
fails("no expense like that", "change", was="51", amount="15")
fails("what it should be", "change", find="tea")
host.yes = True
assert do("change", find="shoes", amount="55", currency="euros", when="yesterday") == "Changed. It says now: €55 for shoes, yesterday."
assert do("remove", find="lunch") == "Removed: $50 for lunch, yesterday."
assert file.read_bytes().decode("utf-8-sig") == TOP + "2026-12-22,55.00,EUR,shoes,clothes\r\n2026-12-23,4.00,USD,tea,food\r\n"

approve = type(host).approve


def meanwhile(self, what, item="", who=""):
    with open(file, "ab") as f:
        f.write(b"2026-12-23,9.00,USD,cake,food\r\n")
    return True


type(host).approve = meanwhile                  # the user edits it while the question is open
try:
    do("remove")
    raise SystemExit("it changed a table that is another one by now")
except RuntimeError as e:
    assert "changed while I asked" in str(e) and len(rows()) == 4, e
type(host).approve = approve

# "undo that" goes through TerpPilot, which asks after each step how that one is taken back
back = lambda act, **step: (do(act, **step), a.way_back(dict(step, do="spending", act=act)))[1]
odd = TOP + "2026-12-20,50.00,USD,shoes,clothes\r\nmy own line\r\n2026-12-22,50.00,USD,lunch,food"
put(odd)
was = file.read_bytes()
one, host.yes = back("add", amount="7", what="tea"), False
assert not back("sum") and not back("remove") and not back("change", find="shoes", amount="5"), "looking, or a no, is nothing to take back"
host.asked.clear()
fails("you said no", "back", mark=one["mark"])
assert host.asked == ["Remove from your expenses: $7 for tea, 23 December 2026"], host.asked
host.yes = True
two, three = back("change", find="shoes", amount="55"), back("remove", find="lunch")
fails("changed since", "back", mark=one["mark"])
host.asked.clear()
assert "Took that back. 3 expenses are noted." in a.serve(three, None) and not host.asked and not a.way_back(three)
fails("changed since", "back", mark=three["mark"])
a.serve(two, None)
assert host.asked == ["Change the expense $55 for shoes, 20 December 2026, back to $50 for shoes, 20 December 2026"], host.asked
a.serve(one, None)
assert file.read_bytes() == was, "not every byte is as it was"
one = back("add", amount="7", what="tea")
with open(file, "ab") as f:
    f.write(b"2026-12-23,9.00,USD,cake,food\r\n")
fails("changed since", "back", mark=one["mark"])
fails("cannot do", "back")
type(host).approve = meanwhile
one = back("add", amount="7", what="tea")
try:
    a.serve(one, None)
    raise SystemExit("it threw away what the user wrote while the question was open")
except RuntimeError as e:
    assert "changed while I asked" in str(e) and rows()[-1][3] == "cake", e
type(host).approve = approve

# "that was 15 not 50" only straight after the 50
put(TOP)
do("add", amount="50", what="lunch")
assert q("No, that was 15, not 50.") == dict(do="spending", act="change", was="50", amount="15") and q("that was 15 not 60") is None
assert a.serve(q("that was 15 not 50"), None) == "Changed. It says now: 15 for lunch, today." and q("that was 15 not 50") is None
do("add", amount="50", what="lunch")
real.at -= 10_000
assert q("that was 15 not 50") is None, "long after it, this can be about anything"
do("remove"); do("remove")
fails("no expense is noted yet", "remove")
# ---- what a second look found ------------------------------------------------------
put(TOP + "2026-12-20,$5.00,,tea,food\r\n")
assert do("change", find="tea", amount="9") == "Changed. It says now: $9 for tea, Sunday 20 December." and rows()[1] == ["2026-12-20", "9.00", "USD", "tea", "food"], "the currency beside the sum got lost"
for gone in (dict(find="shoes"), dict(find="hat")):         # only the shoes tell that 12/3 is 3 December
    put(TOP + "12/3/2026,5,USD,tea,food\r\n12/22/2026,7,USD,shoes,clothes\r\n11/2/2026,1,USD,hat,clothes")
    was = file.read_bytes()
    assert do("remove", **gone).startswith("Removed: ") and "$5 for tea, 3 December." in do("list") and "could not read" not in do("sum"), do("list")
    assert (b"\r\n12/3/2026,5," in file.read_bytes()) == (gone["find"] == "hat"), "it wrote a line anew without need"
put(TOP + "12/3/2026,5,USD,tea,food\r\n12/22/2026,7,USD,shoes,clothes\r\n")
assert do("change", find="shoes", when="today").startswith("Changed.") and "$5 for tea, 3 December." in do("list")
put(TOP + "2026-12-20,5.00,USD,ramen\r\n2026-12-20,1")
assert do("sum").startswith("$5 ") and "line 3 " in do("sum"), "Excel leaves the empty cells at the end away"
assert do("change", find="ramen", category="food").startswith("Changed.") and rows()[1][4] == "food"
put("What,Date,Currency,Amount,Category\r\ntea,2026-12-20,USD,12\r\nramen,2026-12-20,USD,3,50,food\r\n")
assert "Nothing is noted" in do("sum") and "lines 2, 3 " in do("sum"), "half a sum was counted"
put(TOP + "2026-12-30,5.00,USD,tea,food\r\n")
assert do("sum") == "$5 dated later than today, from 1 expense.", do("sum")
do("add", amount="2", what="cake")
assert do("sum") == "$7 today, from 2 expenses. 1 of them is dated later than today.", do("sum")
put(TOP + "2026-06-05,5.00,USD,tea,food\r\n2026-11-05,6.00,USD,tea,food\r\n")
assert do("sum", period="since june") == "$11 since 1 June, from 2 expenses." and do("sum", period="in june").startswith("$5 from 1 June to 30 June"), "since June is not June"
fails("no expense like that", "remove", find="???")
fails("not sure which", "add", amount="a dollar twenty", what="tea")
fails("money that came back", "add", amount="-5", what="tea")
put(TOP + "2026-12-01,5.00,CAD,tea,food\r\n")
assert do("add", amount="5$", what="tea") == "Noted: 5 CAD for tea, today." and do("add", amount="5", currency="US dollars", what="tea") == "Noted: $5 for tea, today."
assert said.currency("Canadian dollars") == "CAD" and said.currency("british pounds") == "GBP" and said.currency("british dollars") is None and said.currency("canadian pounds") is None
for text in ("I spent two on games", "I spent 5 on lunch yesterday", "I spent 20 on making dinner", "I spent 20 on eating lunch"):      # hours, or minutes
    assert q(text) is None, text
assert q("I spent 5$ on lunch") == add("5", "lunch", currency="$") and q("I paid 5 for lunch") == add("5", "lunch") and q("how much did I spend since March")["period"] == "since march"
assert not (host.aloud or host.shown or host.known or host.steps or host.logged), "it kept something elsewhere"
assert table.COMMA.match("de_DE") and table.COMMA.match("German_Germany") and not any(table.COMMA.match(x) for x in ("en_US", "de_CH", "Spanish_Mexico", "English_United States", "es_MX", "C"))
print("ok")
