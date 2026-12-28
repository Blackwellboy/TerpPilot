"""I do the first one, you do the rest: he copies one row of a table into a form by hand, and the other rows go in the same way. No model is asked.

    look    from "I'll do the first one" on it sees what teach.py sees, and the tables in the windows he is in
    learn   which row that was, and which column went into which field. Only what code repeats exactly counts: the same words, other capitals, a number or
            a date written another way, a part of a name, two columns in one field. Where two columns fit it asks, and what stands in no column is named
    do      every row that is left stands on a card first. After his yes bulk.py fills them in, saves them and looks whether each one was taken

A row that was sent off is never sent again: after a stop "go on" means the ones that are left, and they are on a card again.
"""
import datetime
import difflib
import functools
import re
import threading
import time
from collections import namedtuple
from types import SimpleNamespace as Plan
from urllib.parse import urlsplit

import across
import bulk
import course
import gaming
import gdocs
import knobs
import pilot
import reflex
import page
import teach
from across import alike, flat
from guide import Sight
from habits import key, short
from pc import Trouble

THE_REST = r"(?:the (?:rest|others|other (?:ones|rows)|remaining (?:ones|rows)|ones that are left)(?: of (?:them|these|those|it|the (?:rows|list|table)))?|all the (?:rest|others))"
ONE = r"(?:the |this )?(?:first|one)(?: (?:one|row|of (?:them|these|those)))?"
YOU = rf"(?:(?:and |then |now |so )*you (?:can |could |should )?(?:then |now )?(?:do|finish|take|fill in|enter|handle) {THE_REST})"
START = re.compile(rf"(?:watch (?:me|how i) (?:do|fill in|enter|copy) {ONE}|let me show you {ONE})(?: {YOU})?|(?:i'll|i will|let me|i'm going to|i) (?:just )?(?:do|fill in|enter|copy) {ONE} {YOU}")
EVERY = r"(?:for |with )(?:everybody|everyone|every (?:person|name|row|one|line)|each (?:person|name|row|one|line)|all (?:of them|the (?:people|names|rows|others)|rows|others))(?: else)?(?: (?:(?:in|on|from|of) )?(?:that|the|this|my) (?:google |other )?(?:sheet|spreadsheet|list|table))?"
GO = re.compile(rf"(?:i (?:did|have done) {ONE} )?(?:(?:and|then|now|so|okay) )*(?:you )?(?:can |could )?(?:now )?(?:(?:do|finish|take|fill in|enter|handle|go on with|continue with|carry on with) {THE_REST}|do (?:this|that|it|the same(?: thing)?) {EVERY})(?: (?:now|for me|please|like that|like this|the same way|too))*")
ABOVE = re.compile(r"(?:and |also |now |you |do |take )*the (?:ones?|rows?) above(?: (?:it|too|as well|that))*")
TURN = re.compile(r"(?:now )?(?:it's )?your turn(?: now)?|(?:you )?take (?:it|over)(?: from here)?|that(?:'s| is| was) (?:one|the first(?: one)?)")
ON = re.compile(r"(?:go on|continue|carry on|keep going)(?: with (?:it|them|that))?")
TOTAL = re.compile(r"(?i)\W*(?:(?:grand |sub-?)?totals?|sum|summe|(?:ins)?gesamt(?:summe)?|zwischensumme|totale|somme|suma|soma)\b")
YES, NO = bulk.YES, bulk.NO
PUSH = {"Button", "SplitButton", "Hyperlink", "MenuItem", "TabItem"}
CHOSEN = {"ComboBox", "RadioButton"}
CARD, FRESH, CHAT = 60, 600, 120        # rows on one card; seconds that what is left can still be asked for; and that "you do the rest" can be about what the brain just did
SHOW = "do one, save it, and say: you do the rest"

name_of = lambda text: flat(re.sub(r"\(.*?\)|[*:]", "", text or "")).casefold()
quoted = lambda text: f'"{short(text, 40)}"'
cap = lambda text: text[:1].upper() + text[1:]


@functools.lru_cache(20_000)
def bare(text):
    return "".join(re.findall(r"[^\W_]", text.casefold()))


class Sure(dict):
    """A step made of his own words, not one the brain wrote."""


class Ask(Exception):
    """Two things fit. He says which."""

    def __init__(self, what, text, options):
        super().__init__(text)
        self.what, self.options = what, options


# ---- how a value was written ---------------------------------------------------
Way = namedtuple("Way", "cols rank kind make")          # make: from a whole row to what goes into the field, or None where that cannot be done exactly
FIGURE = re.compile(r"(\D*)(\d(?:[\d.,'\u2019 \u00a0\u202f]*\d)?)(\D*)")
unit = lambda text: re.sub(r"[\d.,'\u2019\s()+\u2212-]", "", text)          # what else stands there: kg, TP, $


@functools.lru_cache(20_000)
def number(text, mark):
    """(is it below zero, the digits before the mark, the digits behind it), or None. mark: what stands before the cents."""
    m = FIGURE.fullmatch(text)
    if not m:
        return None
    before, _, cents = m[2].rpartition(mark) if m[2].count(mark) == 1 else (m[2], "", "")
    if re.search(r"(?:^|\W)[.,]$", m[1]):    # .75 is no 75
        if m[1][-1] != mark or not m[2].isdigit():
            return None
        before, cents = "0", m[2]
    if not re.fullmatch(r"\d+|\d{1,3}(?:([^\d])\d{3})(?:\1\d{3})*", before) or not re.fullmatch(r"\d*", cents):
        return None
    minus = re.search(r"(?:^|[^\w\s]|\s)[-\u2212]\W*$", m[1]) or m[1].endswith("(") and m[3].startswith(")") or m[3][:1] in ("-", "\u2212")
    return bool(minus), re.sub(r"\D", "", before), cents


@functools.lru_cache(200)
def marks(column):
    """Which mark this column can have before the cents. 1.234 alone can be both; next to 5.50 it cannot."""
    some = [x for x in column if number(x, ".") or number(x, ",")]
    return [mark for mark in ".," if all(number(x, mark) for x in some)] if not any(re.match(r"0\d", number(x, ".")[1]) for x in some if number(x, ".")) else []        # 0042 is no number but a name


def amount(n, places, group, mark):
    """That number, written like his. What he left away has to be zero: digits are not cut off."""
    minus, before, cents = n
    if places is None:
        cents = cents if cents.strip("0") else ""
    elif places == "short":                 # 1.50 is 1.5, so 2.00 is 2
        cents = cents.rstrip("0")
    elif len(cents.rstrip("0")) > places:
        return None
    else:
        cents = cents.rstrip("0").ljust(places, "0")
    return "-" * minus + f"{int(before):,}".replace(",", group) + (mark + cents if cents else "")


def style(typed, n, mark):
    """How he wrote it: digits behind the mark, what stands between thousands, and the mark."""
    for sign in (mark, "," if mark == "." else "."):
        for group in ("", ",", ".", "'", " "):
            places = len(typed) - typed.rfind(sign) - 1 if sign in typed else None
            for some in ("short", places) if places and places < len(n[2]) else (places,):
                if group != sign and amount(n, some, group, sign) == typed:
                    return some, group, sign


CLOCK = r"(?:[T ]\d{1,2}:\d\d\S*(?: ?[AaPp]\.?[Mm]\.?)?)?"
DATES = [f.replace("D", d).replace("M", m) for f in "{Y}-{M}-{D} {D}.{M}.{Y} {D}/{M}/{Y} {M}/{D}/{Y} {D}-{M}-{Y} {M}-{D}-{Y} {Y}/{M}/{D} {Y}{M}{D} {D}.{M}.{y} {D}/{M}/{y} {M}/{D}/{y}".split() for d, m in ("DM", "dm")] + \
        ["{D} {b} {Y}", "{d} {b} {Y}", "{D} {B} {Y}", "{d} {B} {Y}", "{b} {d}, {Y}", "{B} {d}, {Y}", "{D}-{b}-{Y}"]
MONTHS = "January February March April May June July August September October November December".split()


@functools.lru_cache(5_000)
def days(text):
    """The days this can mean, by the order it is read in. 3/4/2026 is one day here and another one there."""
    out, year = {}, lambda y: int(y) + 2000 * (len(y) == 2)
    if m := re.fullmatch(r"(\d{4})([-/.])(\d{1,2})\2(\d{1,2})" + CLOCK, text):
        out = dict(ymd=(int(m[1]), int(m[3]), int(m[4])))
    elif m := re.fullmatch(r"(\d{1,2})([-/.])(\d{1,2})\2(\d{4}|\d\d)" + CLOCK, text):
        out = dict(dmy=(year(m[4]), int(m[3]), int(m[1])), **{} if m[2] == "." else dict(mdy=(year(m[4]), int(m[1]), int(m[3]))))
    elif m := re.fullmatch(r"(?:[^\W\d]+\.?,? )?(\d{1,2})(?:st|nd|rd|th|\.)?[ -]([^\W\d]+)\.?,?[ -](\d{4}|\d\d)" + CLOCK, text):
        out = dict(words=(year(m[3]), knobs.months().get(m[2].casefold(), 0), int(m[1])))
    elif m := re.fullmatch(r"(?:[^\W\d]+\.?, )?([^\W\d]+)\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4}|\d\d)" + CLOCK, text):
        out = dict(words=(year(m[3]), knobs.months().get(m[1].casefold(), 0), int(m[2])))
    for order, day in list(out.items()):
        try:
            out[order] = datetime.date(*day)
        except ValueError:
            del out[order]
    if not re.search(r"\d{4}", text):       # 85 is 1985 in every sheet and 2085 in none, but a lease can end in 35. So both, and what he typed tells
        out = {**{f"{order} near": day.replace(year=day.year - 100 * (day.year > 2029)) for order, day in out.items()}, **out}
    return out


def dated(day, form):
    return form.format(Y=f"{day.year:04}", y=f"{day.year % 100:02}", M=f"{day.month:02}", D=f"{day.day:02}", m=day.month, d=day.day, b=MONTHS[day.month - 1][:3], B=MONTHS[day.month - 1])


def person(text):
    """A first and a last name. "Mary Ann Smith" keeps both of the first ones, "Ludwig van Beethoven" his van."""
    if text.count(", ") == 1:
        last, first = text.split(", ")
        return first, last
    some = text.split()
    cut = next((n for n in range(1, len(some)) if some[n][0].islower()), len(some) - 1)
    return (" ".join(some[:cut]), " ".join(some[cut:])) if len(some) > 1 else None


PIECES = [lambda p: p[0], lambda p: p[1], " ".join, lambda p: ", ".join(p[::-1])]
CLEAN = [lambda t: re.sub(r"^[\W_]+|[\W_]+$", "", t), lambda t: re.sub(r"[^\d+]", "", t), lambda t: re.sub(r"\D", "", t), lambda t: re.sub(r"[\W_]", "", t)]


def alone(typed, cell, column, role):
    """How this one cell can have become what he typed: [(how far from the same, what kind of change, how to do it to another cell)]."""
    if typed == cell or role in CHOSEN and typed.casefold() == cell.casefold():
        return [(0, "same", str)]
    if role in CHOSEN:
        return []
    if typed.casefold() == cell.casefold():
        return [(1, "case", f) for f in (str.upper, str.lower, str.title, str.capitalize) if f(cell) == typed][:1]
    found, t = [], FIGURE.fullmatch(typed)
    for mark in marks(column) if t and (number(cell, ".") or number(cell, ",")) else ():
        if not (n := number(cell, mark)):
            continue
        how, before, after = style(typed, n, mark), "", ""
        if not how and t and len(bare(t[1] + t[3])) < 4 and (how := style(t[2], (False, *n[1:]), mark)):       # he wrote the $ or the kg himself
            before, after = t[1], t[3]

        def make(x, mark=mark, how=how, before=before, after=after):
            x_ = number(x, mark)
            text = amount(x_, *how) if x_ and unit(x) in ("", unit(cell)) else None      # 300 g is not 300 where he took the 5 out of 5 kg
            return None if text is None or before + after and x_[0] else before + text + after
        if how and make(cell) == typed:
            found.append((3 if before + after else 2, f"number {mark}", make))
    kinds = {}
    for order, day in days(cell).items():
        for form in DATES:                  # with or without a 0 in front: the first way that fits
            if dated(day, form) == typed:
                kinds.setdefault(f"date {order} {form.replace('D', 'd').replace('M', 'm')}", lambda x, order=order, form=form: (day := days(x).get(order) or days(x).get(order.removesuffix(" near"))) and dated(day, form))
    found += [(2, kind, f) for kind, f in kinds.items()]
    if found:
        return found
    cents = marks(column) and re.search(r"[.,]\d", cell) and (number(cell, ".") or number(cell, ","))        # 7.55 without its point is 755
    if f := next((f for f in CLEAN[:1 if cents else None] if f(cell) == typed), None):
        return [(2, "clean", f)]
    if f := next((f for f in PIECES if person(cell) and f(person(cell)) == typed), None):
        return [(2, "name", lambda x: f(person(x)) if person(x) else None)]
    if cell.startswith(typed) and not cell[len(typed)].isalnum():               # "Ortiz, Berlin office": what stands before the comma
        return [(3, "part", lambda x, sep=cell[len(typed)]: x.partition(sep)[0] if sep in x else None)]
    if cell.endswith(typed) and not cell[-len(typed) - 1].isalnum():
        return [(3, "part", lambda x, sep=cell[-len(typed) - 1]: x.rpartition(sep)[2] if sep in x else None)]
    return []


def ways(typed, row, columns, role=""):
    """Every way in which this row can have become what he typed."""
    def one(c, make):
        return lambda r: make(r[c]) if r[c] else ""
    out = [Way((c,), rank, kind, one(c, make)) for c, cell in enumerate(row) if cell for rank, kind, make in alone(typed, cell, columns[c], role)] if typed else []
    if out or role in CHOSEN:
        return out
    for sep in (" ", ", "):
        out += [Way((a, b), 4, "both", lambda r, a=a, b=b, sep=sep: r[a] + sep + r[b] if r[a] and r[b] else None)
                for a, x in enumerate(row) for b, y in enumerate(row) if a != b and x and y and len(typed) == len(x) + len(sep) + len(y) and typed == x + sep + y]
    if not out:                             # "Order 1042 for Ada": the cells that stand in it as words of their own
        parts = {}
        for c in sorted(range(len(row)), key=lambda c: -len(row[c])):
            if len(row[c]) > 2:
                parts.setdefault(row[c], []).append(c)
        rule = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, parts)) + r")(?!\w)") if parts else None
        used = set(rule.findall(typed)) if rule else ()
        for turn in range(max((len(parts[x]) for x in used), default=0)):       # the same word in two columns: one way for each
            at = {x: parts[x][min(turn, len(parts[x]) - 1)] for x in used}
            out.append(Way(tuple(sorted(at.values())), 5, "inside", lambda r, at=at: rule.sub(lambda m: r[at[m[0]]], typed) if all(r[c] for c in at.values()) else None))
    return out


class Book:
    """A table he may have copied from: its headings and its rows."""

    def __init__(self, table, title, seen=None):
        self.table, self.title, self.seen, self.beyond = table, title, seen, ""          # beyond: what a Google sheet has besides this list; seen: the rows it had before he typed anything, for a table that stands next to the form
        self.fill()

    def fill(self):
        t = self.table
        if isinstance(t, gdocs.Sheet):      # its list can begin further down, under a title
            (_, self.heads), *every = t.block() or [(0, [])]
            self.spare, self.part, self.rows, self.beyond = None, t.part, [r for _, r in every], t.beyond
            self.columns = list(zip(*self.rows)) or [()] * len(self.heads)
            return
        every = [[t.text(t.row(n), c) for c in range(t.wide)] for n in t.rows]
        self.heads, self.spare, self.part = list(t.heads), None, t.part
        if t.lettered and every:            # a sheet: what its columns are called stands in the first row
            self.heads, every = every[0], every[1:]
        elif not t.first:                   # its first row passes for the headings, and may be none
            self.spare = self.heads
        self.rows = [r for r in every if any(r)]
        self.columns = list(zip(*self.rows)) or [()] * len(self.heads)

    def head(self, c):
        return self.heads[c] or f"column {c + 1}"

    def headless(self):
        self.heads, self.rows, self.spare = [f"column {n}" for n in range(1, len(self.heads) + 1)], [self.spare] + self.rows, None
        self.columns = list(zip(*self.rows))

    def row(self, n):
        return self.spare if n < 0 else self.rows[n]

    def fits(self, shown):
        """How many of the values he typed stand in one row, and which rows have that many: (number, [row])."""
        digits = lambda x: "".join(sorted(re.findall(r"\d", x)))
        want, rough, best = [(bare(text), digits(text)) for text, _ in shown], [], (0, [])
        for n in range(-bool(self.spare), len(self.rows)):
            r = self.row(n)
            if self.seen is not None and tuple(r) not in self.seen:
                continue                    # it came up only when he had saved: that is the form's own list
            have = [(bare(x), digits(x)) for x in r if x]
            rough.append((-sum(any(b and x and (b in x or x in b) or d and d == y for x, y in have) for b, d in want), n))
        rough = sorted(x for x in rough if x[0] and x[0] <= min(rough)[0] + 1)[:300]       # a date in other words does not count here, so the one after the best as well
        for _, n in rough:
            got = sum(any(w.rank < 5 for w in ways(text, self.row(n), self.columns, role)) for text, role in shown)
            best = (got, [n]) if got > best[0] else (got, best[1] + [n]) if got and got == best[0] else best
        return best


# ---- what he does ----------------------------------------------------------------
tab_of = lambda sight: next((t["id"] for t in sight.tabs if t["selected"]), None)


class Look(teach.Watch):
    """teach.py's eyes. These also keep the tables he sees, and how the form was."""
    rows = True

    def __init__(self, host, keys):
        self.outset = {}                        # what each list of a form showed when he had not touched it yet: that very one, on that very page
        self.books, self.forms, self.sheets = {}, {}, {}        # sheets: the Google sheets he was in. They are read when he is done, because a tab opens for that
        super().__init__(host, keys)

    def see(self):
        while self.on:
            t, hwnd = time.perf_counter(), self.front()
            if hwnd and (sight := self.read(hwnd)):
                try:
                    self.keep(hwnd, sight)
                except (page.comtypes.COMError, ValueError, AttributeError):         # it is changing right now
                    pass
            time.sleep(max(.3, 2 * (time.perf_counter() - t)))

    def keep(self, hwnd, sight):
        if gaming.closed(hwnd):
            return
        spot = hwnd, tab_of(sight)
        if (gdocs.Gdocs.key(sight.url) or ("", ""))[1] == "spreadsheets":
            self.sheets[spot] = sight.title
            return
        if any(r["role"] in bulk.FIELDS for r in sight.body):
            self.forms[spot] = sight.body
            count = {}
            for r in sight.body:
                if r["role"] == "ComboBox":
                    name, twin = flat(r["label"])[:99], teach.flat(r["label"])        # teach.py counts without numbers: "Size 1" and "Size 2" are two of one name
                    count[twin] = count.get(twin, -1) + 1
                    self.outset.setdefault((spot, teach.address(sight.url), name, r["hint"], count[twin]), flat(r.get("value")))
        at = (*spot, teach.address(sight.url))
        old, begun = self.books.get(at), any(d["do"] == "set" for d in self.steps)
        if old and time.time() - old["at"] < 3:
            return
        found = across.tables(sight, sight.title)
        seen = old["seen"] if old and begun else {tuple(r) for t in found for b in [Book(t, "")] for r in b.rows + [b.spare or []]}
        self.books[at] = dict(at=time.time(), title=sight.title, tables=found, seen=seen)

    def about(self, row, hwnd):
        d = super().about(row, hwnd)
        return dict(d, tab=tab_of(self.snap[hwnd]) if hwnd in self.snap else None)


class called(str):
    """What the button he pressed is called. It keeps which one it was: the one that opens a form and the one that saves it can both be "Add"."""

    def __new__(cls, d):
        self = str.__new__(cls, d["name"] if d["do"] != "key" else "Enter")
        self.d = d
        return self


field = lambda d: "the choice" if d["role"] == "RadioButton" else d["name"] or (d["near"] or [d["auto"] or "the box"])[0]


class Filler(bulk.Bulk):
    """bulk.py's way of filling in a form, for the fields and buttons he showed."""
    DO, PROMPT, last, swift, look = set(), "", None, True, (0, [])

    numbers = False                             # it goes on in forms whose address is a new one after every save, see place()

    def __init__(self, host, window, plan):
        super().__init__(host)
        self.terppilot, self.window, self.web, self.plan, self.silent = host.terppilot, window, hasattr(window, "tap"), plan, False

    def place(self):                        # the form may have another address after every save. It has to stay on that site and in that tab
        return (urlsplit(self.window.url).netloc, [t["id"] for t in self.window.tabs if t["selected"]]) if self.web else super().place()

    def whole(self):
        if time.perf_counter() - self.look[0] < .1:
            return self.look[1]             # nothing was pressed or typed since
        rows = super().whole()
        for r in () if self.web else rows:  # the way teach.py knows a control
            f = r.get("frame") or dict(x=0, y=0, w=0, h=0)
            r.update(at=(f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]), hint=r.get("automation_id") or "")
        self.look = time.perf_counter(), rows
        return rows

    def now(self, row, rows=None):
        if "d" not in row:
            return super().now(row, rows)
        rows = self.whole() if rows is None else rows
        if row["role"] == "RadioButton":
            hits = [r for r in rows if r["role"] == "RadioButton" and (row["want"] is None or flat(r["label"]).casefold() == flat(row["want"]).casefold())]
            hit = hits[0] if len(hits) == 1 or hits and row["want"] is None else None
        else:
            try:
                hit = teach.find(row["d"], rows)
            except Trouble:
                hit = None
        return hit and dict(hit, d=row["d"], want=row["want"])

    def held(self, row):
        return str((self.window.value_of(row) if self.web else row.get("value")) or "")

    def holds(self, row, value):
        if value is None:                   # a choice that his row says nothing about stays as the form has it
            return True
        if row["role"] == "RadioButton":
            return bool(row["el"].GetCurrentPropertyValue(page.PICKED)) if self.web else bool(row.get("selected"))
        return super().holds(row, value)

    def swiftly(self, here, cells):
        """Empty boxes in sight, one right after the other, without the pauses that page.set makes for editors. What does not stand there to the letter at once is left to page.set, and so is everything after that."""
        w = self.window
        for row, value in zip(here, cells):
            if not value or row["role"] != "Edit" or self.held(row) or not any(r["id"] == row["id"] for r in w.body) or w.his(row) or self.over(row):
                continue
            w.rows[row["id"]] = row
            if self.terppilot.risk(dict(do="set", id=row["id"], value=value), w):
                continue
            self.terppilot.check()
            self.look = 0, []
            w.tap(*w.point(row), pause=0)     # whether the box has the cursor is looked at next
            for done in (lambda: row["el"].CurrentHasKeyboardFocus, lambda: self.held(row) == value):
                end = time.perf_counter() + .3
                while not done():
                    if time.perf_counter() > end:
                        self.swift = False
                        return
                    time.sleep(.004)
                if not self.held(row):
                    try:
                        w.write(value, False, still=lambda: w.cursor_in(row, None)) if getattr(w, "fox", False) else w.chars(value)          # there he can have gone to another box
                    except pilot.Stop:
                        self.swift = False
                        return

    def put(self, row, value, item=None):
        self.look = 0, []
        if row["role"] != "RadioButton":
            return super().put(row, value, item)
        self.tap(row)
        end = time.perf_counter() + 1
        while not self.holds(self.now(row) or row, value):
            if time.perf_counter() > end:
                raise pilot.Stop(f"{value!r} could not be chosen")
            time.sleep(.03)

    def buttons(self, label):
        """The very button he pressed: by its name, and by what stands next to it where there are two."""
        d = label.d
        if d["do"] == "key":
            return [dict(role="Key", label=label, id=0, d=d)]
        try:
            row = teach.find(d, self.whole())
        except Trouble:
            return []
        return [row] if row and row.get("enabled") is not False and bulk.flat(row["label"]) == bulk.flat(label) else []

    def bring(self, row, box=None):
        if row["role"] == "Key":
            return self.seen()
        return super().bring(row, box)

    def tap(self, row, before_press=None):
        self.look = 0, []
        if row["role"] != "Key":
            return super().tap(row, before_press)
        box = self.now(dict(row["d"], d=row["d"], want=None))
        if not box:
            raise pilot.Stop("the box to press Enter in is not there")
        super().tap(box)
        time.sleep(.05)
        self.terppilot.check()
        w = self.window
        self.look = 0, []
        rows = self.whole()
        current = self.now(box, rows)
        if not current or current.get("enabled") is False or self.web and current["id"] != box["id"]:
            raise pilot.Stop("the box changed before I could press Enter")
        if getattr(w, "fox", False) and not w.took_cursor(box, None, {r["id"] for r in w.body}):         # enter would send what he is writing somewhere else
            raise pilot.Stop("the box to press Enter in did not take the cursor")
        if before_press:
            before_press(rows, None)
        self.window.key("enter")

    def fill(self, step):
        plan, where = self.plan, [(dict(role=f.d["role"], label=f.d["name"], d=f.d, want=None), None) for f in self.plan.fields]
        labels = [called(d) for d in plan.first + plan.then]
        items = [dict(row=dict(label=labels[-1]), n=n, cells=cells, parts=tuple(x for f, x in zip(plan.fields, cells) if x and f.way) or ("(empty)",)) for n, cells in plan.items]
        self.total, self.where, self.wrong = len(items), self.place(), 0
        self.booked(items, where, labels[-len(plan.then):])
        self.notes = [f"{plan.out} {'was' if plan.out == 1 else 'were'} left out, as the card said."] if plan.out else []
        self.notes += [Rest.besides(plan).strip()] * bool(Rest.besides(plan))
        for at in range(0, len(items), CARD):
            group = items[at:at + CARD]
            some = [f"Rows {at + 1} to {at + len(group)} of {len(items)}. I ask again before the next ones"] * (len(items) > CARD)
            self.ask_all("Press " + ", then ".join(f'"{pilot.whole(x, 200)}"' for x in labels) + (f" for each of these {len(group)} rows" if len(group) > 1 else " for this row"), group, labels, some + self.earlier(items, at) + plan.notes + [plan.head])
            for x in group:
                self.ahead(self.called(x))
                before, why = len(self.pressed), "stopped"
                try:
                    why = self.enter(x, where, [called(d) for d in plan.then])
                except pilot.Stop as e:
                    why = str(e)[:100]
                finally:
                    if not why or len(self.pressed) > before:           # it was sent off, whatever came of it: never a second time
                        plan.items = [i for i in plan.items if i[0] != x["n"]]
                if self.ended(self.called(x, 30), why, 3):
                    return

    def report(self, stopped=""):
        text = super().report(stopped)
        return re.sub(r"^Done", "Sent off", text) + " The form showed no sign of taking them, so have a look." if self.silent else text

    def line(self, item):
        return pilot.whole(", ".join(x or "-" for f, x in zip(self.plan.fields, item["cells"]) if f.way), 400) if "cells" in item else bulk.Bulk.line(item)

    def enter(self, item, where, then):
        rows = [dict(row, want=x) for (row, _), x in zip(where, item["cells"])]
        for d in () if self.plan.open else self.plan.first:
            self.first(item, called(d))
        start = time.perf_counter()
        while True:                         # a page that comes up takes its time, and one that stays may still show the last row
            there = self.whole()
            here = [self.now(r, there) for r in rows]
            old = self.plan.first and self.last and time.perf_counter() - start < .6 and all(here) and all(self.shows(r, x) for r, x in zip(here, self.last))
            if all(here) and not old and not self.moved(self.where):        # on a busy PC the address and the tabs come later than what the page shows
                break
            if time.perf_counter() - start > 8:
                raise Trouble("another page is showing now, so I stopped" if all(here) and not old else "the form did not come up")
            self.terppilot.check()
            time.sleep(.04)
        end = time.perf_counter() + 1
        while name := self.leftover(rows, item["cells"]):       # some forms go back to their own choice only a moment later
            if time.perf_counter() > end:
                self.plan.open = bool(self.plan.first)          # nothing was typed, so the next row can go into this one
                raise pilot.Stop(f"it has nothing for {name[:30]}, and the form still shows a choice of another row")
            self.terppilot.check()
            time.sleep(.04)
        self.plan.chose = [old | {x} if x else old for x, old in zip(item["cells"], self.plan.chose)]        # it can break off halfway: then either one can stand there
        if self.web and self.swift:
            self.swiftly(here, item["cells"])
        self.plan.open, self.last = False, item["cells"]
        why = super().enter(item, [(r, None) for r in rows], then)
        self.plan.chose = [{x} if x else old for x, old in zip(item["cells"], self.plan.chose)]
        return why

    def leftover(self, rows, cells):
        """A choice that this row says nothing about, and the form shows what was chosen for another one: it would be saved with that. Gives the name of the field, or nothing."""
        there = self.whole()
        return next((f.name for f, r, x, old, own in zip(self.plan.fields, rows, cells, self.plan.chose, self.plan.own) if x is None and any(flat(c) != own and (now := self.now(dict(r, want=c), there)) and self.holds(now, c) for c in old)), None)

    def first(self, item, label):
        """What he pressed before he typed. Without it some programs write over the row before."""
        end = time.perf_counter() + 4
        while not (hits := self.buttons(label)) or self.moved(self.where):
            if time.perf_counter() > end:
                raise Trouble("another page is showing now, so I stopped" if hits else f"there is no {label!r} to press any more")
            self.terppilot.check()
            time.sleep(.04)
        self.gate(item, hits[0])
        if self.moved(self.where):
            raise Trouble("another page is showing now, so I stopped")
        if self.web:
            self.bring(hits[0])
        self.tap(hits[0])

    def saved(self, here, item, before):
        if self.plan.stays:                 # and many a button is off as long as nothing new stands in the form: that is no slow server
            self.slow = 3
        why = super().saved(here, item, before)
        if why == bulk.SILENT and self.plan.stays:         # it keeps what was typed, so nothing tells
            self.silent, why = True, None
        return why


class Rest:
    WHOLE = True                        # keep his punctuation until quick checks it
    DO = {"rest"}
    PROMPT = ""                             # around() says it, and only while he shows one

    def __init__(self, host):
        self.filler, self.host, self.plan, self.open, self.kept, self.fixed, self.warned, self.other, self.mine, self.served, self.line = None, host, None, None, None, {}, 0, 0.0, False, False, ""
        # plan: what is left to do; open: what it asked him; kept: what he showed before it stopped watching; fixed: his answers; other: when he last asked for something else

    # ---- the host's side -------------------------------------------------------
    teach = property(lambda self: getattr(self.host, "teach", None))

    def quick(self, text, window=None):
        t = self.teach
        if t is None or course.tentative(text):
            return None
        said = key(reflex.plain(text))
        step = lambda act, **more: Sure(do="rest", act=act, aloud=True, **more)
        looking = bool(t.watch and t.watch.rows)
        if self.asked() and (n := self.answer(said)) is not None:
            return step("pick", n=n)
        if GO.fullmatch(said):
            if re.search(r"\bdo (?:this|that|it|the same)\b", said) and not (t.watch or t.draft or self.seen()):       # it can be about anything he just had done
                return None
            if t.watch or t.draft or self.seen() or self.left() or self.through() or re.match(r"(?:now |so |okay |and |then )*(?:you|i) ", said) and time.time() - self.other > CHAT:
                return step("go")
        elif looking and (teach.DONE.fullmatch(said) and not re.search(r"\b(?:stop|end)\b", said) or TURN.fullmatch(said)) or self.mine and self.left() and ON.fullmatch(said):
            return step("go")
        elif self.mine and self.left() and self.plan.above and ABOVE.fullmatch(said):
            return step("go", above=True)
        elif START.fullmatch(said) and (looking or not t.watch):
            return step("show")
        return None

    asked = lambda self: self.open if self.open and time.time() - self.open.at < CHAT else None
    seen = lambda self: self.kept if self.kept and time.time() - self.kept.at < FRESH else None
    left = lambda self: self.plan if self.plan and (self.plan.items or self.plan.above) and time.time() - self.plan.at < FRESH else None

    through = lambda self: bool(self.plan) and not self.left() and time.time() - self.plan.at < CHAT

    def answer(self, said):
        """Which of the things it asked about he means, or nothing."""
        said = re.sub(r"^(?:(?:it's|its|it is|from|take|use|the|i mean|um|uh|column|number|option) )+|(?: (?:one|column|please))+$", "", said)
        order = {"first": 0, "1": 0, "one": 0, "1st": 0, "second": 1, "2": 1, "two": 1, "2nd": 1, "third": 2, "3": 2, "three": 2, "3rd": 2, "fourth": 3, "4": 3, "four": 3, "4th": 3, "last": len(self.open.options) - 1}
        names = [key(x).split() for x in self.open.options]
        if order.get(said, 9) < len(names) and [said] not in names and any(said in x for x in names) and said not in names[order[said]]:
            return None                     # "Last name or First name?" - "the last one": that can be either
        hits = [n for n, x in enumerate(names) if said.split() == x] or ([order[said]] if order.get(said, 9) < len(names) else []) or [n for n, x in enumerate(names) if said and set(said.split()) <= set(x)]
        return hits[0] if len(hits) == 1 else None

    def around(self):
        t = self.teach
        if self.asked():
            return f'You asked him: {self.open.text} When he says which: {{"do":"rest","act":"pick","n":0}}, counted from 0'
        if t and t.watch and t.watch.rows:
            return 'He does one row of a table by hand, so that you do the others. When he is done with it: {"do":"rest","act":"go"}'
        return ""

    def told(self, step):
        return self.line

    def noted(self, goal, r):
        self.mine, self.served = self.served or r.get("status") == "stopped" and self.mine, False
        if not self.mine:
            self.open, self.other = None, time.time()

    def stop(self):                         # the eyes are teach.py's, and it closes them
        self.open = None

    def close(self):
        pass

    def lasting(self):
        return self.filler.lasting() if self.filler else ""

    def serve(self, step, window=None):
        self.filler, act = None, step.get("act")
        if act not in ("show", "pick", "go"):
            raise Trouble(f"{act!r} is not something I can do with the rows")
        self.host.private()                 # what stands in the rows is his business, not the log's
        self.mine = self.served = True          # also when it goes wrong halfway: "go on" is about this then
        plan = None
        try:
            if act == "show":
                text = self.show(step)
            else:
                if act == "pick":
                    self.pick(step.get("n"))
                plan, text = self.ready(bool(step.get("above")), isinstance(step, Sure))
        except Ask as e:
            self.open, text = Plan(what=e.what, options=e.options, text=str(e), at=time.time()), str(e)
        except Trouble as e:                # nothing was touched yet, and he can put it right
            text = cap(str(e).rstrip(".")) + "." * (str(e)[-1:] != "?")
        if plan:
            text = self.run(plan)
        self.line = self.host.terppilot.report = text
        return text

    # ---- one after the other --------------------------------------------------------
    def show(self, step):
        t = self.teach
        if not isinstance(step, Sure):
            raise Trouble("he did not ask for this himself")
        if t.watch:
            return f"I am watching already: {SHOW}."
        self.plan = self.open = self.kept = t.draft = None
        self.fixed, self.warned = {}, 0
        t.watch = Look(self.host, t.keys())
        threading.Thread(target=t.mind, args=(t.watch,), daemon=True).start()
        self.host.push(t="teach", do="on", text="Watching you", end="you do the rest")
        return f"Okay, I'm watching: {SHOW}."

    def over(self, watch, steps):
        """It stopped watching without him asking for the rest: he said stop, or did nothing for a while."""
        self.kept = Plan(steps=steps, watch=watch, at=time.time()) if any(d["do"] == "set" for d in steps) else None
        return "I stopped watching." + " What you did is kept for ten minutes: say, you do the rest." * bool(self.kept)

    def pick(self, n):
        if not self.asked() or not isinstance(n, int) or not 0 <= n < len(self.open.options):
            raise Trouble("there is nothing to choose from right now")
        self.fixed[self.open.what], self.open = self.open.options[n], None

    def ready(self, above=False, himself=False):
        """(what there is to do, None), or (None, what he should hear). himself: these are his own words, and only those begin the watching."""
        t, watch = self.teach, None
        if t.watch:
            watch, end = t.watch, time.time() + 1
            while watch.box and time.time() < end:          # what he typed last counts as soon as he is done with the box, and he is done with it now
                time.sleep(.02)
            watch.leave()
            watch.settle(True)
            steps = watch.steps
        elif self.seen():
            watch, steps = self.kept.watch, self.kept.steps
        elif t.draft:
            steps = t.draft["steps"]
        elif self.left():
            steps = None
        elif self.through():
            return None, "All rows of that list are done." + self.besides(self.plan)
        elif not himself:
            raise Trouble("he has not shown how one is done")
        else:
            return None, "I did not see how you did it. " + self.show(Sure()).replace("Okay, I'm watching", "I'm watching now")
        if steps is not None:
            self.plan = self.learn([dict(d) for d in steps], watch)
            if t.watch:
                t.end()
            self.fixed, self.warned, self.kept, t.draft = {}, 0, None, None
        plan = self.plan
        if above:
            plan.items, plan.above, plan.notes = plan.above + plan.items, [], [x for x in plan.notes if x != plan.over]
        if not plan.items:
            return None, "There is no row left below that one." + f" There {'are' if len(plan.above) > 1 else 'is'} {len(plan.above)} above it: say, the ones above too." * bool(plan.above) + self.besides(plan)
        return plan, None

    def run(self, plan):
        L, filler = self.host.terppilot, None
        plan.at = time.time()
        try:
            filler = self.filler = Filler(self.host, self.form(plan.spot, plan.site), plan)
            filler.serve(dict(rows=True), filler.window)
            return L.report
        except pilot.No:
            return L.report or "Okay, nothing was entered."
        except pilot.Halt:
            if L.report and plan.items:
                L.report += f" {self.many(plan)} left. Say go on, and I ask again."
            raise
        except Trouble as e:
            half = f". {filler.half} was sent off, but I did not see it through" if filler and filler.half else ""
            raise Trouble(str(e).rstrip(".") + half + (f". {self.many(plan)} left: say go on when it is all right again" if filler and filler.pressed and plan.items else ""))
        finally:
            plan.at = time.time()

    besides = staticmethod(lambda plan: f" {plan.beyond}." if getattr(plan, "beyond", "") else "")
    many = staticmethod(lambda plan: f"{len(plan.items)} {'are' if len(plan.items) > 1 else 'is'}")

    def form(self, spot, site=""):
        """The window with the form, its tab in front. site: where he filled it in."""
        desk, (hwnd, tab) = self.host.desktop, spot
        x = next((x for x in desk.windows() if x["window_id"] == hwnd), None)
        if not x or x["minimized"]:
            raise Trouble(f"the window with the form is {'minimised' if x else 'closed'}. Open it and say it again")
        if tab is not None:
            there = next((t for t in page.tabs(hwnd) if t["id"] == tab), None)
            if not there:
                raise Trouble("the tab with the form is closed")
            if not there["selected"]:
                desk.tab(desk.numbers[hwnd], tab, behind=True)
        window = desk.at(x).read()
        if site and urlsplit(window.url).netloc != site:
            raise Trouble("another site is showing where the form was. Go back to the form and say it again")
        return window

    # ---- learning ---------------------------------------------------------------------
    def learn(self, steps, watch):
        """What he did, as something that can be done to the other rows."""
        spot, rounds, first, then, opened, odd, notes = self.shown(steps)
        shelf, more = self.shelf(watch, spot)
        book, at = self.which(rounds, shelf, more)
        if lost := [x for x in odd if not any(bare(x) in bare(y) for y in book.rows[at[0]] if y)]:
            raise Trouble(f"you also picked {quoted(lost[0])} in a list, and I cannot repeat that for every row yet")
        above, rest = book.rows[:min(at)], [r for n, r in enumerate(book.rows) if n > min(at) and n not in at]
        fields = []
        for k in dict.fromkeys(k for r in rounds for k in r):
            d = next(r[k] for r in reversed(rounds) if k in r)
            said = [r[k]["said"] if k in r else "" if d["role"] in ("Edit", "Spinner") else None for r in rounds]
            fields.append(Plan(d=d, name=field(d), way=self.column(d, said, book, at, rest + above), said=d["said"], used=any(said)))
        site = next(urlsplit(d.get("url", "")).netloc for d in reversed(steps) if d["do"] == "set")
        filler = Filler(self.host, self.form(spot, site), Plan(first=first, then=then))
        rows = filler.whole()
        notes += [f"Always the same: {', '.join(f.name + ' ' + (f.said if f.d['role'] == 'CheckBox' else quoted(f.said)) for f in fields if not f.way)}"] * any(not f.way for f in fields)
        notes += self.untouched(fields, watch and getattr(watch, "forms", {}).get(spot) or [], filler, rows, book, at, rest + above)
        there = [filler.now(dict(role=f.d["role"], d=f.d, want=None), rows) for f in fields]
        while first and all(there) and not filler.buttons(called(first[0])):
            first = first[1:]               # a notice he closed, or his way to the form: not part of every row
        if not first and not all(there):
            raise Trouble("the form is not there any more, and I did not see what opens it. Open it and say it again")
        typed = [(r, f.said) for r, f in zip(there, fields) if r and f.said and f.d["role"] == "Edit"]
        stays = not first and bool(typed) and all(flat(filler.held(r)) == said for r, said in typed)
        kept = {n for n, f in enumerate(fields) if f.way and f.d["role"] in CHOSEN and f.said and (r := filler.now(dict(role=f.d["role"], d=f.d, want=f.said), rows)) and filler.holds(r, f.said)}        # it empties its boxes, and what he chose stays chosen
        if stays and self.warned != len(steps):
            self.warned = len(steps)        # typing over it could change the one he just saved. If he says it again and pressed nothing, that form is like that
            raise Trouble("the form still shows the one you saved. If a button starts a new one, press it. Then say it again")
        notes += ["The form does not empty itself, so I type over what is in it"] * stays
        began, idle = getattr(watch, "outset", {}), {}        # idle: what a row gets that has nothing for this choice. He chose what the form begins with, or left it, so nobody can see whether a choice stays: that one, chosen anew
        for n, f in enumerate(fields):
            if f.way and f.d["role"] in CHOSEN and there[n] and not stays and (not f.said or n in kept and f.said == began.get((spot, teach.address(f.d.get("url") or ""), flat(f.d["name"])[:99], f.d["auto"], f.d["nth"]))):
                idle[n] = f.said or flat(filler.held(there[n]))
        over = f"Not in this list: the {len(above)} above it" if len(above) > 1 else "Not in this list: the one above it"
        plan = Plan(spot=spot, site=site, fields=fields, first=first, then=then, open=opened, stays=stays, items=[], above=[], out=0, at=time.time(), over=over, beyond=book.beyond,
                    chose=[{f.said} if f.said and f.d["role"] in CHOSEN else set() for f in fields],        # chose: for each list to choose from, what the form can still show of the rows before
                    own=[flat(filler.held(there[n])) if f.said and f.d["role"] == "ComboBox" and there[n] and n not in kept else None for n, f in enumerate(fields)])        # own: what it goes back to by itself, seen after his row. That is no other row's
        taken = lambda row: [(f.way.make(row) or "") if f.way.make(row) != "" else idle.get(n, "") for n, f in enumerate(fields) if f.way and f.d["role"] != "CheckBox"]        # as it would be sent
        in_it = self.already(shelf, spot, book, [taken(book.rows[n]) for n in at], list(map(taken, above + rest)))
        out, doubt = [], []
        for n, row in enumerate(above + rest):
            cells = [f.way.make(row) if f.way else f.said for f in fields]
            why = self.unfit(row, fields, cells, range(len(fields)) if stays else kept - set(idle)) or in_it(taken(row))
            if not any(x for f, x in zip(fields, cells) if f.way):
                continue
            cells = [x or idle.get(n) or x for n, x in enumerate(cells)]
            if why:
                out += [f"{short(next(filter(None, row)), 30)} {why}"] * (n >= len(above))
                continue
            doubt += [f"{f.name} {quoted(x)}" for f, x in zip(fields, cells) if f.way and f.way.kind == "name" and len(row[f.way.cols[0]].split()) > 2 and len(rounds) == 1]
            (plan.items if n >= len(above) else plan.above).append((n, [None if not x and f.d["role"] in CHOSEN else x for f, x in zip(fields, cells)]))
        plan.out = len(out)
        notes += [f"Left out: {'; '.join(out[:8])}" + f"; and {len(out) - 8} more" * (len(out) > 8)] * bool(out)
        notes += [f"Look at the names with three words: {', '.join(doubt[:6])}"] * bool(doubt)
        plan.notes = notes + [over] * bool(plan.above) + [book.beyond] * bool(book.beyond)
        plan.head = ", ".join(f.name + (f" from {' and '.join(map(book.head, f.way.cols))}" if [name_of(book.heads[c]) for c in f.way.cols] != [name_of(f.name)] else "") for f in fields if f.way) + ":"
        return plan

    @staticmethod
    def unfit(row, fields, cells, kept):
        """Why this row cannot go in the way his did, or nothing. kept: the fields that still show the row before, by their number."""
        for n, (f, x) in enumerate(zip(fields, cells)):
            if x is None:
                return f"({quoted(', '.join(row[c] for c in f.way.cols))} does not fit {f.name})"
            if not x and f.way and f.d["role"] in CHOSEN and n in kept:
                return f"(nothing for {f.name})"
        if TOTAL.match(next(filter(None, row), "")) and any(not x and f.way and f.used for f, x in zip(fields, cells)):
            return "is no row of its own"

    @staticmethod
    def already(shelf, spot, book, his, others):
        """Is a row in the list that stands next to the form? What that list shows of a row, his own one there tells. Each entry stands for one row.
        Gives what to ask about each row: that gives why it is left out, or nothing."""
        near = [s for s in shelf if s.spot == spot and s.book.rows != book.rows]
        there = [" | ".join(r).casefold() for s in near if s.at == max(x.at for x in near) for r in s.book.rows]
        shows = lambda x, line: x.casefold() in line and bool(re.search(rf"(?<!\w){re.escape(x.casefold())}(?!\w)", line))
        mine = max(there, key=lambda line: sum(bool(x) and shows(x, line) for x in his[0]), default="")
        used = [i for i, x in enumerate(his[0]) if x and shows(x, mine)]
        if not used or len(used) == 1 and len({r[used[0]] for r in his + others}) < len(his + others):
            return lambda values: ""        # nothing there tells one row from another

        def one(values):
            own = [i for i in used if values[i]]        # an empty cell can show there as anything: the form has put its own choice in, or a line
            hits = [line for line in there if own and all(shows(values[i], line) for i in own)]
            if own != used:                 # one that is another row's to the last cell is not this one
                hits = [line for line in hits if not any(all(r[i] and shows(r[i], line) for i in used) for r in his + others)]
            if hits and (own == used or sum(all(r[i] == values[i] for i in own) for r in his + others) == 1):
                there.remove(hits[0])
                return "is in the form's own list already"
            return "may be in the form's own list already" if hits else ""
        for r in his:
            one(r)
        return one

    @staticmethod
    def shown(steps):
        """His steps in the form: (where it is, what he typed in each round, what he pressed before, what after, is the next one open already, what he picked in lists, what to say about it)."""
        spot_of, one_way = lambda d: (d.get("hwnd"), d.get("tab")), "and I cannot repeat that for every row yet. Use a button if there is one"
        sets = [d for d in steps if d["do"] == "set"]
        if not sets:
            raise Trouble(f"I have not seen you fill in anything yet: {SHOW}")
        spot, rounds, gaps, after, odd = spot_of(sets[-1]), [], [], [], []
        for d in steps:
            if spot_of(d) != spot or d["do"] == "go":
                continue
            d = dict(d, side=d["side"] if d["of"] > 1 else [])
            if d["do"] == "yours":
                raise Trouble(f"{field(d)} is yours to fill in every time, so I cannot do the others")
            if d.get("add"):
                raise Trouble(f"you wrote behind what was in {field(d)} already, and I cannot repeat that")
            if d["do"] == "set" or d["do"] == "click" and d["role"] in ("CheckBox", "RadioButton"):
                if not rounds or after:
                    rounds, gaps, after = rounds + [{}], gaps + [after], []
                k = (d["role"], d["name"], d["auto"], d["nth"]) if d["role"] != "RadioButton" else "choice"
                if k == "choice" and k in rounds[-1]:
                    raise Trouble("you pressed two of the round buttons, and I cannot tell which belong together")
                rounds[-1][k] = dict(d, said=flat(d["text"] if d["do"] == "set" else d["name"] if k == "choice" else "yes" if d["on"] else "no"))
            elif d["do"] == "menu" or d["role"] == "MenuItem" and not page.modern(spot[0]):
                raise Trouble(f"you used a menu, {one_way}")
            elif d["do"] == "key" and not (d["keys"] == "enter" and d["role"] and page.modern(spot[0])):
                raise Trouble(f"you pressed {'+'.join(map(cap, d['keys'].split('+')))}, {one_way}")
            elif d["do"] == "key" or d["role"] in PUSH:
                if not called(d):
                    raise Trouble(f"you pressed a button without a name, {one_way}")
                after.append(d)
            else:
                odd.append(d["name"])
        if not after:
            raise Trouble("I have not seen how you save it. Save it, and say it again")
        if any(not set(r) & set(rounds[0]) for r in rounds[1:]):
            raise Trouble(f"you pressed {quoted(called(gaps[1][0]))} halfway through. A form with several pages is too much for me yet")
        names, first, opened = lambda some: [called(d) for d in some], gaps[0], False
        if len(rounds) > 1 and names(gaps[-1])[:len(after)] == names(after):
            first = gaps[-1][len(after):]
        elif first and len(after) > len(first) and names(after)[-len(first):] == names(first):
            after, opened = after[:-len(first)], True               # he opened it for the next one already
        aside = [field(d) for d in sets if spot_of(d) != spot]
        return spot, rounds, first, after, opened, odd, [f"I do not repeat what you typed in {', '.join(aside[:3])}, in another window"] * bool(aside)

    def shelf(self, watch, form):
        """Every table that is open: in the windows that show, and in the tabs he was in. And the Google sheets he was not in: reading one opens a tab, so that waits until it is needed."""
        kept, out, seen = dict(getattr(watch, "books", {})), [], lambda at: kept[at]["seen"] if at in kept and at[:2] == form else None
        open_ = {x["window_id"]: x for x in self.host.desktop.windows() if not x["minimized"]}
        sheets, g, more = getattr(watch, "sheets", {}), self.host.addons.get("gdocs"), {}
        sheet = lambda sight: g and g.fits(sight, "spreadsheets")
        for hwnd, x in list(open_.items())[:10]:
            self.host.terppilot.check()
            try:
                if gaming.closed(hwnd) or watch and watch.closed(hwnd):
                    continue
                sight = Sight(self.host.hands, hwnd, x["app_name"]).once()
                at = hwnd, tab_of(sight), teach.address(sight.url)
                out += [Plan(spot=at[:2], been=at in kept, at=time.time(), book=Book(t, sight.title, seen(at))) for t in across.tables(sight, sight.title, across.MANY if at in kept else across.SOME)]
                kept.pop(at, None)
                if sheet(sight) and at[:2] not in sheets:
                    more[at[:2]] = sight.title
            except (pilot.Stop, page.comtypes.COMError, ValueError, AttributeError):        # it cannot be read right now, or he keeps it private
                continue
        out += self.sheets(sheets, True) if g else []
        return out + [Plan(spot=at[:2], been=True, at=was["at"], book=Book(t, was["title"], seen(at))) for at, was in kept.items() for t in was["tables"]], more

    def sheets(self, spots, been):
        """The Google sheets in these tabs: {(window, tab): title}."""
        out, open_ = [], {x["window_id"]: x for x in self.host.desktop.windows() if not x["minimized"]}
        for spot, title in spots.items():
            self.host.terppilot.check()
            try:
                if not gaming.closed(spot[0]):
                    out.append(Plan(spot=spot, been=been, at=time.time(), book=Book(self.host.addons["gdocs"].read_tab(open_[spot[0]], spot[1]).all(), gdocs.TITLE.sub("", title))))
            except (Trouble, KeyError, pilot.Stop, page.comtypes.COMError) as e:         # closed since, or Google gives no copy of it
                self.host.log("note", text=f"rest: a Google sheet was not read: {type(e).__name__}")
        self.host.terppilot.check()                # a stop while one was read
        return out

    def which(self, rounds, shelf, more=()):
        """The table, and the row of each round. more: the Google sheets that are looked into when no table has all of it."""
        shown = [[(d["said"], d["role"]) for d in r.values() if d["role"] != "CheckBox" and d["said"]] for r in rounds]
        cut = [s.book for s in shelf if s.book.part and s.been]
        while True:
            found = [(sum(n for n, _ in got), s.been, s.book, [rows for _, rows in got]) for s in shelf for got in [[s.book.fits(x) for x in shown]]]
            top = max((f[0] for f in found if all(f[3])), default=0)
            if top == sum(map(len, shown)):
                break
            if more:
                shelf += self.sheets(more, False)
                more = ()
                continue
            if not cut:
                break
            for book in cut:                # his row can stand further down in a long list than was read so far
                self.host.terppilot.check()
                try:
                    book.table.all()
                    book.fill()
                except Trouble:             # it is not showing any more, and that is said below
                    pass
            cut = []
        found = [f for f in found if f[0] == top and all(f[3])] if top else []
        found = [f for f in found if f[1]] or found
        if 2 * top < sum(map(len, shown)) or not top:
            rows = [found[0][2].row(r[0]) for r in found[0][3]] if found else [[]] * len(shown)
            if half := next((s.book for s in shelf if s.book.part and s.been), None):
                raise Trouble(f"I only saw the beginning of {quoted(half.title)}. Go to it, and say it again")
            lost = [t for x, row in zip(shown, rows) for t, _ in x if not any(bare(t) in bare(y) for y in row if y)]
            raise Trouble(f"I cannot find {' or '.join(map(quoted, lost[:3])) or 'that row'} in a table that I can read. Go to the list once, then say it again")
        books = []
        for f in found:                     # the same list in two windows is one list
            if not any(f[2].rows == b[2].rows for b in books):
                books.append(f)
        names = [f"{short(b[2].title, 40)}: {short(', '.join(filter(None, b[2].heads)), 60)}" for b in books][:4]
        _, _, book, rows = books[self.ask("table", f"What you typed stands in {len(books)} tables: {'; '.join(names)}. Which one is it, the first or the second?", names) if len(books) > 1 else 0]
        if book.part:
            try:
                book.table.all()
            except Trouble:
                raise Trouble(f"I only saw the beginning of {quoted(book.title)}. Go to it, and say it again")
            book.fill()
            rows = [book.fits(x)[1] for x in shown]
        if any(-1 in r for r in rows):
            book.headless()
            rows = [[n + 1 for n in r] for r in rows]
        at = []
        for i, r in enumerate(rows):
            r = [n for n in r if n not in at] or r
            some = [n for m, n in enumerate(r) if book.rows[n] not in [book.rows[x] for x in r[:m]]][:4]
            names = [short(", ".join(filter(None, book.rows[n])), 60) for n in some]
            at.append(some[self.ask(f"row {i}", f"More than one row fits what you typed: {'; '.join(names)}. Which one was it, the first or the second?", names) if len(some) > 1 else 0])
        return book, at

    def ask(self, what, text, options):
        """The number of his answer, or the question."""
        if self.fixed.get(what) in options:
            return options.index(self.fixed[what])
        raise Ask(what, text, options)

    def column(self, d, said, book, at, others):
        """Where the value of a field comes from, or None if what he typed stands in no column."""
        name, role = field(d), d["role"]
        box, one = (role, name, d["auto"], d["nth"]), f"{name} number {d['nth'] + 1}" if d["of"] > 1 and d["name"] and role != "RadioButton" else name        # a form can have two that are called City, and his answer is about one of them
        if role == "CheckBox":
            return self.ticked(d["name"], said, book, at)
        i = next((i for i, x in enumerate(said) if x), 0)
        fits = lambda got, x: x is None or got == x or role in CHOSEN and got is not None and got.casefold() == x.casefold()
        found = [w for w in ways(said[i], book.rows[at[i]], book.columns, role) if all(fits(w.make(book.rows[n]), x) for n, x in zip(at, said))]
        found = [w for w in found if w.rank == min(x.rank for x in found)]
        fails = [sum(w.make(r) is None for r in others) for w in found]
        found = [w for w, n in zip(found, fails) if n == min(m for x, m in zip(found, fails) if x.cols == w.cols)]        # 25/12 can only be read one way, so the whole column is
        if not found:
            if len(set(said) - {None}) > 1:
                raise Trouble(f"I cannot tell where {quoted(said[-1])} in {name} comes from. It is in no column of that row")
            cells = book.rows[at[0]]
            near = [c for c, x in enumerate(cells) if role not in CHOSEN and min(len(x), len(said[0])) > 3 and (difflib.SequenceMatcher(None, x.casefold(), said[0].casefold()).ratio() >= .75 or bare(said[0]) in bare(x))]
            if near:
                head, always = book.head(near[0]), "always " + said[0]
                if self.ask(box, f"You typed {quoted(said[0])} in {one}, and the list says {quoted(cells[near[0]])}. Should I take {head} as the list has it, or is it always {quoted(said[0])}?", [head, always]) == 0:
                    return Way((near[0],), 0, "same", lambda r, c=near[0]: r[c])
            return None
        apart, seen = [], []
        for w in found:                     # two ways that come to the same for every row are one
            gives = [w.make(r) for r in others]
            if gives not in seen:
                apart, seen = apart + [w], seen + [gives]
        exact = [w for w in apart if [name_of(book.heads[c]) for c in w.cols] == [name_of(name)]]
        if len(exact) == 1 or len(apart) == 1:
            return (exact or apart)[0]
        if len({w.cols for w in apart}) == 1:       # one column, read in two ways
            row = next(r for r in others if len({w.make(r) for w in apart}) > 1)
            gives = list(dict.fromkeys(str(w.make(row) or "left out") for w in apart))
            n = self.ask(box, f"{one}: where the list says {quoted(row[apart[0].cols[0]])}, should it be {' or '.join(map(quoted, gives))}? The first or the second?", gives)
            return next(w for w in apart if str(w.make(row) or "left out") == gives[n])
        names = [" and ".join(map(book.head, w.cols)) for w in apart]
        return apart[self.ask(box, f"{one} was {quoted(said[i])}, and that stands under {' and under '.join(names[:4])}. Which one is it?", names)]

    @staticmethod
    def ticked(name, said, book, at):
        """A box to tick follows a column only if that is called the same and says yes or no."""
        c = [c for c, h in enumerate(book.heads) if name_of(h) == name_of(name)]
        tick = lambda r: "yes" if r[c[0]].casefold() in YES else "no" if r[c[0]].casefold() in NO else None
        return Way((c[0],), 0, "tick", tick) if len(c) == 1 and all(tick(book.rows[n]) == x for n, x in zip(at, said) if x) else None

    def untouched(self, fields, was, filler, rows, book, at, others):
        """Fields he left alone because they said the right thing already: Priority was Normal, and so it was in his row. In the next one it may not be. Gives what is to be said."""
        used, quiet = {(f.d["role"], f.d["name"]) for f in fields}, []
        now = [r for r in rows if r["role"] in bulk.FIELDS]
        for r in now or [r for r in was if r["role"] in bulk.FIELDS]:
            name = name_of(r["label"] or r["hint"])
            c = [c for c, h in enumerate(book.heads) if name and name_of(h) == name]
            if (r["role"], r["label"]) in used or len(c) != 1 or r.get("enabled") is False or r.get("is_password"):
                continue
            c, tick = c[0], r["role"] == "CheckBox"
            cell, have = book.rows[at[-1]][c], ("yes" if r.get("selected") else "no") if tick else flat(filler.held(r) if now else r.get("value"))
            way = self.ticked(r["label"], [have], book, at[-1:]) if tick else Way((c,), 0, "same", lambda x, c=c: x[c]) if have.casefold() == cell.casefold() or have and alike(have, cell) else None
            if way and any(x[c] != cell for x in others):
                around = rows if now else was
                same = [x["id"] for x in around if x["role"] == r["role"] and teach.flat(x["label"]) == teach.flat(r["label"])]
                d = dict(do="set", role=r["role"], name=r["label"], auto=r["hint"], near=teach.near(r, around), side=[], nth=same.index(r["id"]), of=len(same), asks=False)
                fields.append(Plan(d=d, name=r["label"], way=way, said="", used=bool(cell)))
                used.add((r["role"], r["label"]))
            elif not way and cell:
                quiet.append(r["label"])
        return [f"Left as it is, because you left it: {', '.join(quiet)}"] * bool(quiet)
