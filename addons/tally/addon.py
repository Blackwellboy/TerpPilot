"""Adds up, averages and compares the numbers that stand in the window in front. It reads and never presses anything.

The working is done here and exactly, no model does any of it. What an answer leaves out or cannot know is part of the answer: a total is not added to
what it is the total of, currencies are never mixed, and only what shows in the window was seen.

    figures.py   which numbers a text has, and what each of them is
    cells()      the window as pieces of text from top to bottom, each with its place where Windows tells it
    columns()    pieces that stand under each other with nothing between them: a table, and not a page full of products
"""
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from decimal import Decimal, InvalidOperation

from .figures import CUR, MONEY, NUM, TOTAL, Figure, currency, figures, settle, value

WANTS = {"sum", "average", "min", "max", "count"}
MOST, LONG = 4000, 1500                         # pieces of text, and letters of each, that are looked at
CHROME = {"TabItem", "TitleBar", "MenuBar", "MenuItem", "ScrollBar", "Thumb", "Slider", "ProgressBar", "Image", "Icon", "StatusBar"}
BOXES = {"Edit", "ComboBox", "Spinner"}         # what the user can type in, such as a filter "up to 50"
SHEETS = re.compile(r"(?i)\bgoogle sheets\b|- excel\b|\bmicrosoft excel\b|\blibreoffice calc\b|\bopenoffice calc\b")
SHEETAPPS = {"excel.exe", "soffice.exe", "soffice.bin"}
FREE = re.compile(r"(?i)\W*(?:free|gratis|kostenlos|gratuit)\W*")
NOISE = re.compile(r"(?i)\b(?:delivery|shipping|stars?|ratings?|reviews?|in stock|sponsored|bestseller|per (?:night|month|week|day)|save|was|coupon|vat|tax|versand|lieferung|auf lager)\b")
ACCOUNT = re.compile(r"(?i)\b(?:balance|saldo|kontostand|solde)\b")
CODE = re.compile(r"(?i)\W*(?:(?:order|invoice|item|customer|account|article|bestell|rechnungs?|artikel|kunden)?[ -]?(?:no|nr|number|nummer|id|code)|order|invoice|sku|ref(?:erence)?|year|jahr|zip|plz|postcode|phone|#)\W*")
STRANGE = re.compile(r"(?:\b(?:AED|SAR|QAR|KWD|BHD|OMR|JOD|EGP|ZAR|THB|VND|IDR|MYR|PHP|TWD|RON|BGN|ISK|ARS|CLP|COP|PEN|NGN|KES|PKR|BDT|LKR|BTC|ETH)|[฿₫₱₦₿៛₸₾]) ?\d|\d ?(?:(?:AED|SAR|QAR|KWD|BHD|OMR|JOD|EGP|ZAR|THB|VND|IDR|MYR|PHP|TWD|RON|BGN|ISK|ARS|CLP|COP|PEN|NGN|KES|PKR|BDT|LKR|BTC|ETH)\b|[฿₫₱₦₿៛₸₾])")
SIDES = [re.compile(rf"(?i)\W*(?:{x})\W*") for x in (r"debits?|money out|paid out|withdrawals?|soll|belastung|ausgaben|débit|expenses", r"credits?|money in|paid in|deposits?|haben|gutschrift|einnahmen|crédit|income")]
CENTS = re.compile(r"(?i)(?<![\w.,])\d{1,2} ?(?:¢|cents?\b|ct\b|p\b)")
AMOUNT = re.compile(r"(?i)\b(?:qty|quantity|menge|anzahl|pcs|units)\b")
KINDS = dict(price="money", cost="money", amount="money", money="money", payment="money", expense="money", rating="rating", star="rating", score="rating", review="rating",
             percent="percent", percentage="percent", number="plain", figure="plain", value="plain")
SPOKEN = dict(euro="EUR", eur="EUR", dollar="USD", usd="USD", buck="USD", pound="GBP", gbp="GBP", quid="GBP", franc="CHF", yen="JPY", rupee="INR")
LEFT = dict(total=("total", "totals"), balance=("balance", "balances"), old=("old price", "old prices"), saving=("saving", "savings"), refund=("refund, which can be plus or minus", "refunds, which can be plus or minus"), limit=("price limit", "price limits"), range=("end of a range", "ends of ranges"),
            unit=("unit price", "unit prices"), held=("tax that is already in the prices", "taxes that are already in the prices"), bracket=("number in brackets, which can mean minus", "numbers in brackets, which can mean minus"),
            twice=("price written twice", "prices written twice"), button=("price that a button repeats", "prices that buttons repeat"), box=("number in a box to type in", "numbers in boxes to type in"),
            sending=("delivery cost", "delivery costs"), tax=("tax", "taxes"), minus=("amount below zero", "amounts below zero"), code=("number that only names something, such as an order", "numbers that only name something, such as an order"), apart=("one outside the columns", "others outside the columns"))

# ---- what the user says. It comes with its signs and capitals, because "$50" and "1,200.50" do not survive being cut to plain words
SOFT = re.compile(r"^(?:(?:hey|ok|okay|so|and|now|please|just|terp|can you|could you|would you|will you|tell me)\b[\s,]*)+|[\s,]*(?:\bplease\b|\bfor me\b|\bthanks\b|[.?!,])[\s.?!,]*$")
PLACE = r"(?: (?:here|(?:on|in) (?:this|the) (?:page|window|list|table|site|cart|basket|tab|shop|invoice|receipt|bill)))"
THING = r"(?P<of>prices|costs|amounts|numbers|figures|percentages)"
ADD = re.compile(rf"(?:add up|total up|sum up|total) (?:all )?(?:of )?(?:the |these |those )?{THING}{PLACE}?|add (?:all )?(?:of )?(?:the |these |those )?(?P<of2>prices|costs|amounts|numbers|figures|percentages){PLACE}? (?:up|together){PLACE}?|"
                 rf"what do (?:all )?(?:of )?(?:these|those|the prices|these prices|those prices)(?: all)? (?:come to|add up to)(?: (?:all )?together| altogether| in total)?{PLACE}?")
MEAN = re.compile(rf"(?:what is|what's|whats) the average (?:(?:of (?:all )?(?:the|these|those) (?P<of>ratings|prices|scores|percentages)){PLACE}?|(?P<of2>rating|price|score){PLACE})")
END = re.compile(rf"(?:which(?: one)?{PLACE} is|what is|what's|whats|which one is) the (?P<way>cheapest|most expensive|dearest)(?: one)?(?P<here>{PLACE})?")
AMONG = re.compile(rf"how many (?:(?:of )?(?:these|those|the prices|these prices|those prices)|prices)(?: here)? (?:are |cost )?(?P<way>over|above|more than|under|below|less than|at least|at most) (?P<n>(?:{CUR})? ?\d[\d.,]*(?: ?(?:{CUR}|(?i:pounds?|bucks)))?){PLACE}?")


def told(x, kind, exact=True):
    """A number the way it is said back: "1,234.50 euros", "4.3 out of 5"."""
    places = max(0, -x.normalize().as_tuple().exponent)
    if not exact:
        x, places = round(x, 2), 2
    if kind[0] == "money" and kind[1] not in ("JPY", "KRW", "HUF") and places < 2 and x != x.to_integral_value():
        places = 2
    text = f"{x:,.{places}f}"
    text = text if kind[0] == "money" and x != x.to_integral_value() or "." not in text else text.rstrip("0").rstrip(".")
    text = "0" if text == "-0" else text
    if kind[0] == "money":
        return f"{text} {MONEY[kind[1]][abs(x) != 1]}"
    return text + (f" out of {kind[1]}" if kind[0] == "rating" and kind[1] else " percent" if kind[0] == "percent" else f" {kind[1]}" if kind[0] == "unit" else "")


def many(n, kind, below=False):
    """below: some are under zero, so they are no prices."""
    if below and kind[0] == "money":
        return f"{n} amount{'s' * (n != 1)}"
    name = dict(money=("price", "prices"), rating=("rating", "ratings"), percent=("percentage", "percentages")).get(kind[0], ("number", "numbers"))[n != 1]
    return f"{n} {name}"


def these(kind):
    return f" in {MONEY[kind[1]][1]}" if kind[0] == "money" else f" in {kind[1]}" if kind[0] == "unit" else f" out of {kind[1]}" if kind[0] == "rating" and kind[1] else ""


def short(text):
    """Words of a page inside our own sentence: one line, no quotation marks of its own, not long."""
    text = " ".join(re.sub(r'["\u201c\u201d\u201e\ufffc\u200b]', "", str(text)).split()).strip(" :-,.|\u2013\u2022(")
    return text if len(text) <= 60 else text[:57].rsplit(" ", 1)[0] + "..."


def limit(x):
    """The 50 in "over 50", however the planner writes it: (Decimal, currency or nothing)."""
    if x is None or isinstance(x, bool):
        return None, None
    found = NUM.search(str(x))
    got = found and value(found[0]) if isinstance(x, str) else (Decimal(str(x)), None, "") if isinstance(x, (int, float)) else None
    if not got or not got[0].is_finite():
        raise RuntimeError("I did not get the number to compare with")
    if got[1] is not None:
        raise RuntimeError(f"{found[0]} can be read in two ways. Say it without the comma or the dot")
    return -got[0] if isinstance(x, str) and re.match(r"\s*-", x) else got[0], unit(x) if isinstance(x, str) else None


def unit(text):
    """The currency somebody names: "euros", "$", "GBP"."""
    text = str(text or "").strip()
    word = re.sub(r"[^a-z]", "", text.casefold()).removesuffix("s")
    return text.upper() if text.upper() in MONEY else SPOKEN.get(word) or currency(text)


# ---- the window -----------------------------------------------------------------
class Cell:
    """A piece of text in the window. at: left, top, right, bottom, or nothing."""

    def __init__(self, text, role="Text", at=None, name="", seen=False):
        self.text, self.role, self.at, self.name, self.seen = " ".join(text.split()), role, at if at and at[2] > at[0] and at[3] > at[1] else None, name, seen
        self.words = bool(re.search(r"[^\W\d_]{2}", re.sub(CUR, " ", self.text)))

    def level(self, other):
        """Do the two stand on one line?"""
        a, b = self.at, other.at
        return bool(a and b) and min(a[3], b[3]) - max(a[1], b[1]) > .5 * min(a[3] - a[1], b[3] - b[1])

    def over(self, other):
        """Does one stand above the other, as in a column?"""
        a, b = self.at, other.at
        return bool(a and b) and min(a[2], b[2]) - max(a[0], b[0]) > .3 * min(a[2] - a[0], b[2] - b[0])


def cells(window):
    """The window as Cells, and how many pieces were too many. A page has all of it in .body, and in .text everything twice, so that one comes last."""
    rows = list(getattr(window, "body", None) or [])
    if not rows:
        rows = list((getattr(window, "rows", None) or {}).values()) + [str(x) for x in getattr(window, "labels", None) or []]
    if not rows:
        rows = str(getattr(window, "text", "") or "").splitlines()
    else:
        had = {r.get("id") for r in rows if isinstance(r, dict)}
        rows += [r for r in (getattr(window, "painted", None) or {}).values() if r.get("id") not in had]
    out = []
    for r in rows[:MOST]:
        if isinstance(r, str):
            out.append(Cell(r[:LONG]))
            continue
        role, label, put, f = r.get("role") or "Text", str(r.get("label") or ""), str(r.get("value") or ""), r.get("frame")
        if role in CHROME or r.get("is_password") or r.get("win"):
            continue
        at = tuple(r["at"]) if r.get("at") else (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None
        given = put and (role in BOXES or role in ("DataItem", "Text") or r.get("seen"))        # the value of a link is its address
        out.append(Cell((put if given else label)[:LONG], role, at, label if given and label != put else "", bool(r.get("seen"))))
    return join([x for x in out if x.text]), max(0, len(rows) - MOST)


def join(all_):
    """A shop writes $, 29 and 99 as three pieces of text. They are one price when they touch."""
    out = []
    sign, digits = re.compile(CUR), re.compile(r"\d[\d.,]*")
    for x in all_:
        old = out[-1] if out else None
        beside = old and (not (old.at and x.at) or old.level(x) and x.at[0] - old.at[2] < 1.5 * (old.at[3] - old.at[1]))
        touch = old and old.at and x.at and -3 <= x.at[0] - old.at[2] <= 3 and x.at[1] < old.at[3] and old.at[1] < x.at[3]
        if beside and (sign.fullmatch(old.text) and digits.fullmatch(x.text) or digits.fullmatch(old.text) and sign.fullmatch(x.text)):
            text = f"{old.text} {x.text}"
        elif touch and re.fullmatch(rf"{CUR} ?\d+", old.text) and re.fullmatch(r"[.,]?\d\d", x.text):
            text = old.text + (x.text if x.text[0] in ".," else "." + x.text)
        elif touch and re.fullmatch(rf"{CUR} ?\d+", old.text) and x.text in (".", ","):
            continue
        else:
            out.append(x)
            continue
        box = (min(old.at[0], x.at[0]), min(old.at[1], x.at[1]), max(old.at[2], x.at[2]), max(old.at[3], x.at[3])) if old.at and x.at else None
        out[-1] = Cell(text, old.role, box, old.name or x.name, old.seen or x.seen)
    return out


def names(y):
    """Can this be what a thing is called, and not its price, its stars or its delivery?"""
    return y.words and y.role != "Button" and not NOISE.search(y.text) and not any(x.kind[0] in ("money", "rating", "percent") for x in figures(y.text))


def named(i, all_):
    """What a number without words of its own belongs to: what stands on its line to the left, else the nearest above or below, else what came before it."""
    x = all_[i]
    if not x.at:
        return next((y.text for y in reversed(all_[max(0, i - 8):i]) if names(y)), "")
    near = [y for y in all_[max(0, i - 40):i + 40] if y.at and y is not x and names(y)]
    if row := [y for y in near if x.level(y) and y.at[2] <= x.at[0] + 3]:
        return min(row, key=lambda y: y.at[0]).text
    stack = [y for y in near if x.over(y) and not x.level(y)]
    far = lambda y: x.at[1] - y.at[3] if y.at[1] < x.at[1] else 1.2 * (y.at[1] - x.at[3])
    return min(stack, key=far).text if stack else ""


def beside(i, all_, listed):
    """The words in front of a lone number, or right on top of it, when they are a text of their own. listed: it stands in a column, and what is on top of that is about all of it."""
    x = all_[i]
    old = all_[i - 1] if i else None
    if x.at:
        left = [y for y in all_[max(0, i - 40):i + 10] if y is not x and y.words and x.level(y) and y.at[2] <= x.at[0] + 3]
        old = max(left, key=lambda y: y.at[2]) if left else old if old and not listed and x.over(old) and 0 <= x.at[1] - old.at[3] + 3 < 1.5 * (x.at[3] - x.at[1]) else None
    return old.text if old and old.words and len(old.text) < 60 else ""


class Column:
    def __init__(self, first):
        self.all, self.head = [first], ""


def columns(lone, all_):
    """lone: (number, its cell) for every cell that holds nothing but a number. Gives the columns with two or more of them, with what stands on top."""
    cols, words = [], sorted((y for y in all_ if y.words and y.at), key=lambda y: y.at[1])
    tops = [y.at[1] for y in words]
    for x, cell in sorted((t for t in lone if t[1].at), key=lambda t: (t[1].at[1], t[1].at[0])):
        col = next((c for c in cols if c.all[-1][1].over(cell) and not c.all[-1][1].level(cell)), None)
        between = col and [y for y in words[bisect_left(tops, col.all[-1][1].at[3] - 2):bisect_right(tops, cell.at[1])] if y.over(cell) and y.at[3] <= cell.at[1] + 2 and not TOTAL.search(y.text)]
        if col and not between:
            col.all.append((x, cell))
        else:
            cols.insert(0, Column((x, cell)))
    cols = sorted((c for c in cols if len(c.all) > 1), key=lambda c: c.all[0][1].at[0])
    for c in cols:
        top = c.all[0][1]
        above = [y for y in words[:bisect_right(tops, top.at[1])] if y.over(top) and y.at[3] <= top.at[1] + 2 and top.at[1] - y.at[3] < 4 * (top.at[3] - top.at[1])]
        c.head = short(max(above, key=lambda y: y.at[3]).text) if above else ""
    return cols


class Seen:
    """All numbers of one look at the window."""

    def __init__(self, window):
        self.cells, self.more = cells(window)
        self.all, lone = [], []
        for i, cell in enumerate(self.cells):
            for x in figures(cell.text):
                x.line, x.at, x.why = i, cell.at, x.why or ("box" if cell.role in BOXES else "")
                self.all.append(x)
                x.lone and cell.role not in BOXES and lone.append((x, cell))
        settle(self.all)
        self.columns = columns(lone, self.cells)
        inside = {id(x) for c in self.columns for x, _ in c.all}
        for c in self.columns:                  # "Price (EUR)" on top says what the bare numbers below it are
            code = currency(c.head)
            for x, _ in c.all:
                if x.kind[0] == "plain" and code:
                    x.kind = "money", code
                elif x.kind[0] == "plain" and re.search(r"(?i)\b(?:rating|score|bewertung)\b", c.head):
                    x.kind = "rating", 0
        for x, cell in lone:
            words = cell.name or beside(x.line, self.cells, id(x) in inside)
            if not words:
                continue
            sign = f" {x.kind[1]}" if x.kind[0] == "money" and not currency(x.said) else ""
            again = figures(f"{words}: {x.said}{sign}")[-1:]          # read once more, as if both were one text
            if again and again[0].value == abs(x.value) and (again[0].kind == x.kind or again[0].why == "total"):
                x.why, x.also = x.why or again[0].why, x.also | again[0].also
        real = Counter((x.kind, x.value) for x in self.all if self.cells[x.line].role != "Button")
        for x in self.all:
            if self.cells[x.line].role == "Button" and real[x.kind, x.value] and not x.why:
                x.why = "button"
        self.twins(lone)
        rated = {x.kind[1] for x in self.all if x.kind[0] == "rating" and x.kind[1]}
        for i, cell in enumerate(self.cells):   # "4/5" could be a date, but not beside "4.5/5"
            m = re.fullmatch(r"(\d+) ?/ ?(\d+)", cell.text)
            if m and int(m[2]) in rated and int(m[1]) <= int(m[2]):
                self.all = [x for x in self.all if x.line != i] + [Figure(Decimal(m[1]), ("rating", int(m[2])), cell.text, lone=True, at=cell.at, line=i)]
        self.all.sort(key=lambda x: x.line)
        scales = {x.kind[1] for x in self.all if x.kind[0] == "rating" and x.kind[1]}
        for x in self.all:                      # "4.5 stars" beside "4 out of 5"
            if x.kind == ("rating", 0) and len(scales) == 1 and abs(x.value) <= max(scales):
                x.kind = "rating", max(scales)

    def twins(self, lone):
        """A link says "Mug €10" in one piece, and then its parts stand there once more: "Mug", "€10"."""
        first = {}
        for x in self.all:
            first.setdefault((x.line, x.kind, x.value), x)
        for x, cell in lone:
            for i in range(x.line - 1, max(-1, x.line - 7), -1):
                old = self.cells[i]
                if old.words and cell.text in old.text and (i, x.kind, x.value) in first and not first[i, x.kind, x.value].why:
                    x.why = x.why or "twice"
                if old.text not in self.cells[max(0, x.line - 6)].text and not any(old.text in up.text for up in self.cells[max(0, i - 6):i]):
                    break

    def label(self, x):
        cell = self.cells[x.line]
        own = re.sub(rf"(?:{CUR})? ?{re.escape(NUM.search(x.said)[0])} ?(?:{CUR})?", " ", cell.text) if cell.words else ""
        return short(own if re.search(r"[^\W\d_]{2}", own) else cell.name or named(x.line, self.cells))

    def pick(self, of, code):
        """The numbers that are meant: [(name of the column or "", kind, them)], and those that stand elsewhere."""
        of = str(of or "").strip()
        word = of.casefold().split(" ")[-1].removesuffix("s") if of else ""
        want = KINDS.get(word) or ("unit" if of in {x.kind[1] for x in self.all if x.kind[0] == "unit"} else "")
        cols = [c for c in self.columns if of and c.head and of.casefold() == c.head.casefold()] or \
               ([c for c in self.columns if re.search(rf"(?i)\b{re.escape(word)}s?\b", c.head)] if word and not want else [])
        if of and not want and not cols:
            raise RuntimeError(f"I see no numbers called {short(of)} in this window")
        if cols:
            return self.split(cols[:1], [k for k in dict.fromkeys(x.kind for x, _ in cols[0].all) if not code or k == ("money", code)]), []
        for c in self.columns:                  # what was left in the account each time. That is nothing to add up
            for x, _ in c.all if ACCOUNT.search(c.head) or CODE.fullmatch(c.head) else ():
                x.why = x.why or ("balance" if ACCOUNT.search(c.head) else "code" if x.kind[0] == "plain" else "")
        real = [x for x in self.all if x.kind[0] != "plain" or x.lone or x.why == "total"]            # a bare number inside a sentence is not one of a list
        if want:
            real = [x for x in real if x.kind[0] == want and (want != "unit" or x.kind[1] == of)] or (real if want == "plain" else [])
        if want in ("", "plain"):
            have = {x.kind[0] for x in real if not x.why}
            if code or not want and "money" in have:
                real = [x for x in real if x.kind[0] == "money"]
            elif len(have) > 1:
                raise RuntimeError(f"I see {' and '.join(sorted(dict(rating='ratings', percent='percentages', unit='numbers with a unit', plain='bare numbers', money='prices')[k] for k in have))} here. Say which of them you mean")
        ids, kinds = {id(x) for x in real}, list(dict.fromkeys(x.kind for x in real))
        cols = [c for c in self.columns if sum(id(x) in ids and not x.why for x, _ in c.all) > 1]
        if any(sum(any(a.level(b) for _, b in cols[0].all[:40]) for _, a in c.all[:40]) > 1 for c in cols[1:]):            # a table with several columns of money: price, and price times how many. Each by itself
            inside = {id(x) for c in cols for x, _ in c.all}
            apart = [x for x in real if id(x) not in inside]
            if any(c.head for c in cols) or not any(not x.why for x in apart):              # else a page of products, each with its old price beside the new one
                return self.split(cols, kinds), apart
        return [("", k, [x for x in real if x.kind == k]) for k in kinds], []

    def sides(self, used):
        """Raises when money in and money out both stand here without a sign: one sum of them would be wrong, whatever is said beside it."""
        marked = {"DR", "CR"} <= set().union(*(x.also for x in used)) or any("CR" in x.also and x.kind[1] == "INR" for x in used)       # "₹1.2 Cr" can be crores
        if marked or len(used) > 1 and all(x.value >= 0 for x in used) and all(any(side.fullmatch(c.text) for c in self.cells) for side in SIDES):
            raise RuntimeError("Some amounts here are marked Dr or Cr, and I am not sure how to count those, so I give no sum" if marked else
                               "Money in and money out both stand here without a minus, and I am not sure which is which, so I give no sum. Name one of the columns and I add that up")

    def doubts(self, used):
        """What makes a sum of these too large, and cannot be told from the numbers."""
        runs = []                               # prices with nothing between them
        for x in used:
            if x.lone and x.kind[0] == "money":
                if runs and runs[-1][-1].line + 1 == x.line:
                    runs[-1].append(x)
                else:
                    runs.append([x])
        pairs = sum(len(run) > 1 for run in runs)
        if pairs and len(runs) > 1 and max(map(len, runs)) < 4:
            yield f"In {pairs} place{'s' * (pairs > 1)} several prices stand together, such as an old and a new one, and I counted each."
        if len(used) > 2 and used[-1].kind[0] == "money" and used[-1].value == used[0].value - sum(x.value for x in used[1:-1]) > 0 and used[-1].value not in {x.value for x in used[:-1]}:
            yield "The last one is exactly the first less the others. If it is what is left over, there is nothing to add up here."
        lines = [x.line for x in used if not x.lone]
        same = sum(b - a == 1 and self.cells[a].text == self.cells[b].text for a, b in zip(lines, lines[1:]))
        if same:
            yield f"{same} {'line stands' if same == 1 else 'lines stand'} there twice in the same words, and I counted both."
        if len(used) > 2 and any(x.lone for x in used) and not any(c.at for c in self.cells):
            yield "Windows did not tell me where things stand, so if this is a table, its columns are mixed up."

    def split(self, cols, kinds):
        return [(c.head or f"column {n}", k, got) for n, c in enumerate(cols, 1) for k in kinds if (got := [x for x, _ in c.all if x.kind == k])]


class Addon:
    DO, WHOLE = {"tally"}, True
    PROMPT = """
    Exact sums over the numbers that show in this window, worked out without you. Never add, average or count them yourself:
    {"do":"tally","want":"sum","of":"prices"}      want: sum, average, min, max, count. of: prices, ratings, percent, numbers, a unit such as "kg", or the name of a column.
    {"do":"tally","want":"count","of":"prices","over":50,"in":"euros"}      also "under", "least" (50 or more), "most" (50 or less). "in" is a currency.
    The answer is told to the user by itself, with what was left out: repeat no number, end with done. It sees only what shows, and two looks overlap: never scroll and add two answers.
    In Excel, Calc or Google Sheets use the steps for cells instead. One number that is written there already, such as the total of an invoice, or something further down: use page.
    """

    def __init__(self, host):
        self.host = host

    # ---- the answer -----------------------------------------------------------------
    def serve(self, step, window):
        want = str(step.get("want") or "sum").casefold()
        if want not in WANTS:
            raise RuntimeError("I can give a sum, an average, the lowest, the highest or a count")
        if window is None:
            raise RuntimeError("no window is open in front")
        rules, code = [], unit(step.get("in"))
        if step.get("in") and not code:
            raise RuntimeError(f"I do not know the currency {short(step['in'])}")
        for key in ("over", "least", "under", "most"):
            n, own = limit(step.get(key))
            if n is not None:
                rules.append((key, n))
                code = code or own
        if self.sheet(window):                  # known before a large file is read
            raise RuntimeError("this is a spreadsheet, and only some of its rows show, so that has to be worked out in the sheet itself")
        window.read()
        if self.sheet(window):
            raise RuntimeError("this is a spreadsheet, and only some of its rows show, so that has to be worked out in the sheet itself")
        seen, painted = Seen(window), bool(getattr(window, "blind", False) or getattr(window, "canvas", None))
        if painted and not any(x.kind[0] != "plain" or x.lone for x in seen.all) and hasattr(window, "look"):
            window.look()                       # it paints itself, so its picture is read
            seen = Seen(window)
        groups, apart = seen.pick(step.get("of"), code)
        if code:
            others = Counter(k for _, k, got in groups for x in got if k != ("money", code) and not x.why)
            groups = [g for g in groups if g[1] == ("money", code)]
        good = [g for g in groups if any(not x.why for x in g[2])] or groups
        gone, groups = Counter(x.why for g in groups if g not in good for x in g[2] if x.why in ("balance", "code")), good
        if not groups:
            here = f" There are only {' and '.join(f'{n}{these(k)}' for k, n in others.items())}, and I do not convert." if code and others else ""
            raise RuntimeError(f"I see no {'prices' + these(('money', code)) if code else str(step.get('of') or 'numbers')} in what shows of this window." + here)
        if want in ("sum", "average") and not any(h for h, _, _ in groups):
            seen.sides([x for _, _, got in groups for x in got if not x.why])
        left, notes, used, lines = Counter(apart=sum(not x.why for x in apart), **gone), [], [], []
        for head, kind, got in groups[:6]:
            line, own = self.work(seen, want, kind, got, rules, left, notes)
            lines.append(f"{short(head)}: {line}" if head else line)
            used += own
        named_ = any(h for h, _, _ in groups)
        out = [("Several columns, so each by itself. " if named_ and len({h for h, _, _ in groups}) > 1 else "") + " ".join(lines)]
        if len(groups) > 6:
            out.append(f"There are {len(groups) - 6} more columns or currencies that I did not go into.")
        if not named_ and len({k for _, k, _ in groups}) > 1:
            out.append("I do not mix different currencies." if groups[0][1][0] == "money" else "I do not mix different units.")
        if code and others:
            out.append(f"Not counted: {' and '.join(f'{n}{these(k)}' for k, n in others.items())}.")
        return " ".join(out + self.honest(want, seen, used, left, notes, painted))

    def sheet(self, window):
        return str(getattr(window, "app", "")).casefold() in SHEETAPPS or bool(SHEETS.search(str(getattr(window, "title", ""))))

    def work(self, seen, want, kind, got, rules, left, notes):
        """One group of numbers of one kind: (the sentence, the numbers it is made from)."""
        keep, gone = [x for x in got if not x.why], [x for x in got if x.why]
        if want != "sum" and kind[0] == "money":            # delivery and tax are parts of a sum, and no price to compare
            for name in ("sending", "tax"):
                off = [x for x in keep if name in x.also]
                left[name] += len(off)
                keep = [x for x in keep if name not in x.also]
            off = [x for x in keep if x.value < 0]
            if want in ("min", "max") and 0 < 2 * len(off) < len(keep):           # a discount or two. A bank's list is another thing
                left["minus"] += len(off)
                keep = [x for x in keep if x.value >= 0]
        if not keep and (each := [x for x in gone if x.why == "unit"]):
            keep, gone = each, [x for x in gone if x.why != "unit"]
            notes.append("These are all prices per unit, such as a litre or a kilo.")
        totals = [x for x in gone if x.why == "total"]
        left.update(x.why for x in gone if x.why != "total" or want != "sum")
        if not keep:
            raise RuntimeError(f"I see no single {many(2, kind)[2:]} to work with, only " + ", ".join(f"{LEFT[x.why][0]} {told(x.value, kind)}" for x in gone[:3])) if gone else RuntimeError("I see nothing to work with")
        rest = sum(x.value for x in keep[:-1])
        if len(keep) > 2 and kind[0] != "rating" and not totals and keep[-1].value == rest > 0:          # nobody calls it a total, but it is exactly that
            if kind[0] == "money" and (len(keep) > 3 or rest % 1):
                gone.append(keep.pop())
                notes.append(f"The last one, {told(rest, kind)}, is exactly the others together, so I took it for their total and left it out. With it, it would be {told(2 * rest, kind)}." if want == "sum" else
                             f"The last one, {told(rest, kind)}, is exactly the others together, so I took it for their total and left it out.")
            elif want == "sum":                 # 1, 2 and 3 can be chance
                notes.append(f"The last one is exactly the others together. If it is their total, the answer is {told(rest, kind)}.")
        elif want == "sum" and kind[0] == "money" and not totals:       # what was paid, and then the change of 0.00
            for n in range(2, len(keep) - 1):
                if keep[n].value == (rest := sum(x.value for x in keep[:n])) > 0:
                    notes.append(f"One of them, {told(rest, kind)}, is exactly those before it together. If it is their total, it is counted twice.")
                    break
        if want == "sum" and totals and (tax := sum(x.value for x in keep if "tax" in x.also)) and sum(x.value for x in keep) - tax == totals[-1].value:
            keep = [x for x in keep if "tax" not in x.also]
            notes.append(f"The tax of {told(tax, kind)} is in the prices already, so I left it out.")
        n, below = len(keep), any(x.value < 0 for x in keep)
        if want == "sum":
            all_ = sum(x.value for x in keep)
            line = f"There is only one: {told(all_, kind)}." if n == 1 else f"{many(n, kind, below)}, {told(all_, kind)} together."
            if totals:
                last = totals[-1]
                same = "the same" if last.value == all_ else "not the same, so something is missing from what I see, or counted that does not belong"
                notes.append(f"The page has a total of its own, {told(last.value, kind)}, which I left out. It is {same}." if len(totals) == 1 else
                             f"I left out {len(totals)} totals that stand there. The last one says {told(last.value, kind)}, which is {same}.")
            notes += seen.doubts(keep)
            for name, says in (("sending", "for delivery"), ("tax", "for tax")):
                if part := [x for x in keep if name in x.also]:
                    notes.append(f"In that is {told(sum(x.value for x in part), kind)} {says}.")
        elif want == "average":
            mean = sum(x.value for x in keep) / n
            exact = mean == round(mean, 2)
            line = f"The average of {many(n, kind, below)} is {'' if exact else 'about '}{told(mean, kind, exact)}." if n > 1 else f"There is only one: {told(mean, kind)}."
            if kind[0] == "rating" and n > 1:
                notes.append("Each rating counts the same, however many people gave it.")
        elif want in ("min", "max"):
            best = (min if want == "min" else max)(x.value for x in keep)
            who = list(dict.fromkeys(filter(None, (seen.label(x) for x in keep if x.value == best))))
            line = f"The {'cheapest' if want == 'min' and kind[0] == 'money' and not below else 'lowest' if want == 'min' else 'highest'} of {many(n, kind, below)} is {told(best, kind)}" if n > 1 else f"There is only one: {told(best, kind)}"
            ties = sum(x.value == best for x in keep)
            line += (f", {ties} times" if ties > 1 else "") + (", next to " + " and ".join(f'"{x}"' for x in who[:3]) if who else "") + "."
            if want == "min" and kind[0] == "money" and (free := sum(bool(FREE.fullmatch(c.text)) for c in seen.cells)):
                notes.append(f"{free} {'says' if free == 1 else 'say'} free, which I did not count.")
        else:
            tests = dict(over=lambda v, k: v > k, least=lambda v, k: v >= k, under=lambda v, k: v < k, most=lambda v, k: v <= k)
            says = dict(over="over", least="at least", under="under", most="at most")
            fit = [x for x in keep if all(tests[key](x.value, k) for key, k in rules)]
            line = f"{len(fit) or 'None'} of {many(n, kind)}{these(kind)} {'is' if len(fit) == 1 else 'are'} " + " and ".join(f"{says[key]} {told(k, kind)}" for key, k in rules) + "." if rules else f"{many(n, kind)}{these(kind)}."
            for key, k in rules:
                if key in ("over", "under") and (even := sum(x.value == k for x in keep)):
                    notes.append(f"{even} {'is' if even == 1 else 'are'} exactly {told(k, kind)} and not counted.")
        return line, keep

    def honest(self, want, seen, used, left, notes, painted):
        """What the user has to know to trust the number, or not to."""
        out = list(dict.fromkeys(notes))
        off = [f"{n} {LEFT[k][n > 1]}" if k != "apart" or n > 1 else LEFT[k][0] for k, n in left.items() if n]
        if off:
            out.append(f"Left out: {', '.join(off[:-1]) + ' and ' * (len(off) > 1) + off[-1]}.")
        if two := [x for x in used if x.other is not None]:
            x = two[0]
            out.append(f"Not certain: {x.said} can be {told(x.value, x.kind)} or {told(x.other, x.kind)}. I took the first" + (f", and the same way for {len(two) - 1} more." if len(two) > 1 else "."))
        rows = Counter(x.line for x in used if x.kind[0] == "money")
        if (twice := sum(n > 1 for n in rows.values())) and want != "count":
            out.append(f"{twice} {'line has' if twice == 1 else 'lines have'} more than one price, and I counted each.")
        for name, says in (("rough", "shortened, as in 1.2K, so this is only about right"), ("from", "a price that only starts there")):
            if n := sum(name in x.also for x in used):
                out.append(f"{n} of them {'is' if n == 1 else 'are'} {says}.")
        if want == "sum" and (any("times" in x.also for x in used) or used and used[0].kind[0] == "money" and any(AMOUNT.search(c.head) for c in seen.columns)):
            out.append("There are quantities beside prices, and I did not multiply by them.")
        if any(x.kind[0] == "money" for x in used) and (cents := sum(bool(CENTS.search(c.text)) and not any(x.kind[0] == "money" for x in figures(c.text)) for c in seen.cells)):
            out.append(f"{cents} {'stands' if cents == 1 else 'stand'} there in cents or pence, which I did not count.")
        if want != "count" and any(x.kind[0] == "money" for x in used) and (odd := sum(bool(STRANGE.search(c.text)) for c in seen.cells)):
            out.append(f"{odd} {'is' if odd == 1 else 'are'} in a currency that I do not know, and not counted.")
        every = Counter(x.every for x in used)
        if len(every) > 1:
            out.append("Some are " + " and some ".join(f"per {k}" if k else "for once" for k in every) + ", and I took them all as they stand.")
        if any(seen.cells[x.line].seen for x in used):
            out.append("I read that from the picture of the window, so a digit can be wrong.")
        elif painted:
            out.append("A part of this window is a picture, and I did not read what stands in it.")
        if seen.more:
            out.append(f"It was too much, so I looked at the first {MOST} pieces of text only.")
        return out + ["I saw only what shows in the window now."]

    # ---- the user's words -------------------------------------------------------------
    def quick(self, text, window):
        """Only when they say that it is about what stands here. "Which one is the cheapest?" can be about the talk before it, so that is for the planner."""
        if window is None or len(text) > 120 or self.sheet(window):
            return None
        text, had = " ".join(text.replace("\u2019", "'").split()), None
        while text != had:
            had, text = text, SOFT.sub("", text[:1].lower() + text[1:])
        if m := ADD.fullmatch(text):
            return dict(do="tally", want="sum", of=m["of"] or m["of2"] or "prices")
        if m := MEAN.fullmatch(text):
            return dict(do="tally", want="average", of=(m["of"] or m["of2"]).removesuffix("s") + "s")
        if (m := END.fullmatch(text)) and re.search(PLACE, text):
            return dict(do="tally", want="min" if m["way"] == "cheapest" else "max", of="prices")
        if m := AMONG.fullmatch(text):
            try:
                n, code = limit(m["n"])
            except (RuntimeError, InvalidOperation):
                return None                     # 1.234 can be two numbers
            key = {"over": "over", "above": "over", "more than": "over", "at least": "least", "at most": "most"}.get(m["way"], "under")
            if code:                            # "how many of these are over 50" can be about people
                return {"do": "tally", "want": "count", "of": "prices", key: float(n) if n % 1 else int(n), "in": code}
        return None

    def way_back(self, step):
        """It only looks, so "undo that" is about what was done before it."""
        return {}

    def told(self, step):
        return dict(sum="Added up what shows", average="Worked out the average", min="Looked for the lowest", max="Looked for the highest", count="Counted what shows").get(step.get("want") or "sum", "Looked at the numbers")
