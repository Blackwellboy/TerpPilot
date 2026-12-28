"""The table itself: a CSV that Excel opens, and that the user may change by hand. Lines that are not touched here stay byte for byte as they are.

Its lines are taken apart here and not by Python's csv, because each has to be kept as it was written, and because of what a cut off quote does there.
"""
import locale
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from . import said

HEAD = ["Date", "Amount", "Currency", "What", "Category"]
BOM = b"\xef\xbb\xbf"
START = "=+-@＝＋－＠"               # Excel takes a cell that begins so for a formula and works it out
HELD = "the expense table is open in another program, such as Excel, or it is write-protected. Close it there, then say it again. Nothing was changed"
# Where people write 12,50, Excel wants semicolons between the cells and shows everything in one column otherwise
COMMA = re.compile(r"(?i)(?:de|fr|es|it|pt|nl|pl|ru|uk|sv|da|nb|nn|no|fi|cs|sk|sl|hr|hu|ro|bg|el|tr)(?:[_-](?!mx|ch|us)|$)|"
                   r"(?:german|french|spanish|italian|portuguese|dutch|polish|russian|ukrainian|swedish|danish|norwegian|finnish|czech|slovak|slovenian|croatian|hungarian|romanian|bulgarian|greek|turkish)(?!.*(?:mexico|switzerland|united states))")

DATED = re.compile(r"\"?\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b")             # an entry of its own begins so


@dataclass(frozen=True)
class Entry:
    on: date
    amount: Decimal
    currency: str
    what: str
    category: str


def separator():
    return ";" if COMMA.match(locale.getlocale()[0] or "") else ","


def tidy(text, most=80):
    """One line without characters that nobody sees, and nothing in it that a spreadsheet could take for a formula, whichever way it cuts the line."""
    text = "".join(c if unicodedata.category(c)[0] != "C" else " " if c in "\t\r\n" else "" for c in str(text or ""))
    text = re.sub(r"\s*[;|]\s*", ", ", text.replace('"', "'"))
    text = re.sub(rf"([,'])[\s{re.escape(START)}]+", r"\1 ", text)
    return " ".join(text.split()).lstrip("' ")[:most].strip()


def cell(text, sep):
    """A text as a cell. One that begins like a formula gets the mark in front that makes it a text for Excel."""
    text = "'" + text if text[:1] and text[0] in START else text
    return '"' + text.replace('"', '""') + '"' if any(c in text for c in f'{sep}"') else text


def read_cell(raw):
    text = raw[1:-1].replace('""', '"') if len(raw) > 1 and raw[0] == raw[-1] == '"' else raw
    text = " ".join(text.replace("\u00a0", " ").split())
    return text[1:] if len(text) > 1 and text[0] == "'" and text[1] in START else text


def cut(line, sep):
    """The cells of a line as they are written, quotes and all, and whether a quote in it is still open."""
    if '"' not in line:
        return line.split(sep), False
    out, start, inside, fresh = [], 0, False, True
    for i, c in enumerate(line):
        if c == '"' and (inside or fresh):
            inside, fresh = not inside, inside                  # "" in a quote closes it and opens it again
        elif c == sep and not inside:
            out.append(line[start:i])
            start, fresh = i + 1, True
        elif not inside:
            fresh = False
    return out + [line[start:]], inside


class Table:
    def __init__(self, host):
        self.keep = host.keep
        self.path = host.data / "spending.csv"
        self.lock = host.data / ".~lock.spending.csv#"           # LibreOffice leaves this beside a file it has open, and would write over ours

    # ---- reading ---------------------------------------------------------------
    def load(self, today):
        """Reads it all. entries: {line: Entry}. bad: the numbers of the lines that make no sense, as Excel counts them."""
        try:
            self.raw = self.path.read_bytes()
        except FileNotFoundError:
            self.raw = b""
        except PermissionError:
            raise RuntimeError(HELD)
        except OSError as e:
            raise RuntimeError(f"the expense table cannot be read: {e.strerror or 'the disk does not answer'}")
        self.entries, self.places, self.bad, self.lines, self.code, self.torn = {}, {}, [], [], "utf-8", None
        body = self.raw.removeprefix(BOM)
        if not body.strip():
            self.sep, self.end = separator(), "\r\n"
            self.columns, self.width = {name: n for n, name in enumerate(HEAD)}, len(HEAD)
            return self
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text, self.code = body.decode("cp1252"), "cp1252"          # what an older Excel saves
            except UnicodeDecodeError:
                raise RuntimeError("the expense table is saved in a way I cannot read. In Excel, save it as CSV UTF-8. I left it as it is")
        if text.isascii() and not self.raw.startswith(BOM):
            self.code = "cp1252"                # Excel saved it without the mark for UTF-8, and would show such letters wrong
        self.end = "\r\n" if "\r\n" in text else "\n"
        self.lines = re.findall(r"[^\n]*\n|[^\n]+", text)
        first = 1 if re.match(r"sep=.\r?$", self.lines[0].rstrip("\n")) else 0
        top = self.lines[first] if len(self.lines) > first else ""
        for self.sep in ",;\t":
            names = [read_cell(x).casefold() for x in cut(top.rstrip("\r\n"), self.sep)[0]]
            if all(x.casefold() in names for x in HEAD):
                break
        else:
            raise RuntimeError(f"the first line of the expense table no longer says {', '.join(HEAD)}, so I left it as it is. Put that line back and say it again")
        self.columns, self.width = {x: names.index(x.casefold()) for x in HEAD}, len(names)
        self.point = "," if self.sep == ";" else "."
        rows, at, row = {}, first + 1, 1 + first
        while at < len(self.lines):
            line, n = self.lines[at], 1
            cells, open_ = cut(line.rstrip("\r\n"), self.sep)
            while open_ and at + n < len(self.lines) and n < 20 and not DATED.match(self.lines[at + n]):         # a cell with a line break in it, made by hand
                line += self.lines[at + n]
                n += 1
                cells, open_ = cut(line.rstrip("\r\n"), self.sep)
            row += 1
            if open_:                           # a quote that never ends: what follows would be swallowed, and so would a new line
                self.torn, n = self.torn or row, 1
                self.bad.append(row)
            elif any(read_cell(x) for x in cells):
                if len(cells) < self.width and line.endswith("\n") and all(self.columns[x] < len(cells) - (x == "Amount") for x in HEAD[:4]):
                    cells += [""] * (self.width - len(cells))       # Excel leaves empty cells at the end away. A sum at the very end may be a cut off one
                rows[at] = (row, n, cells)
            at += n
        self.dates = {at: read_cell(c[self.columns["Date"]]) for at, (_, _, c) in rows.items() if len(c) > self.columns["Date"]}
        order = self.order(self.dates.values(), today)
        for at, (row, n, cells) in rows.items():
            entry = self.entry(cells, order)
            if entry:
                self.entries[at], self.places[at] = entry, (n, cells)
            else:
                self.bad.append(row)
        self.bad.sort()
        return self

    def order(self, dates, today):
        """Excel writes 2026-12-03 back as 12/3/2026 or 3/12/2026, as is usual where he lives. Which one, the whole column says: every day has to exist and none lies ahead."""
        got = [m.groups() for x in dates if (m := re.match(r"(\d\d?)([/-])(\d\d?)[/-](\d{4}|\d\d)\b", x))]
        fits = [way for way in ("dmy", "mdy") if all((d := made(a, b, y, way)) and d <= today for a, _, b, y in got)]
        return fits[0] if len(fits) == 1 else ""

    def entry(self, cells, order):
        """What a line says, or None when it is no complete one. A sum that was cut off is worse than none."""
        after = self.columns["Amount"] + 1
        if len(cells) < self.width or any(read_cell(x) for x in cells[self.width:]) and re.fullmatch(r"\s*\d{1,3}\s*", cells[after]):
            return None                         # too short, or "12,50" typed without quotes, which would be told as 12
        on, amount, currency, what, category = (read_cell(cells[self.columns[x]]) for x in HEAD)
        on = re.sub(r" 0?0:00(?::00)?$", "", on)
        if m := re.fullmatch(r"(\d{4})[-/.](\d\d?)[-/.](\d\d?)", on):
            on = made(m[3], m[2], m[1], "dmy")
        elif m := re.fullmatch(r"(\d\d?)([./-])(\d\d?)[./-](\d{4}|\d\d)", on):
            one, two = made(m[1], m[3], m[4], "dmy"), made(m[1], m[3], m[4], "mdy")
            on = one if m[2] == "." or order == "dmy" or one == two else two if order == "mdy" else None
        else:
            on = None
        m = re.fullmatch(r"(-?)\s*([^\d\s.,-]{0,3})\s*(-?[\d.,'\s]*\d)\s*([^\d\s.,]{0,3})", amount)
        number = m and said.number(m[1] + m[3].strip(), self.point)
        code = said.currency(currency or (m and (m[2] or m[4])) or "")
        if on is None or number is None or code is None or currency and m and (m[2] or m[4]) and said.currency(m[2] or m[4]) != code:
            return None
        return Entry(on, number, code, what, category)

    # ---- writing -----------------------------------------------------------------
    def row(self, entry, cells=None, was=None):
        """An entry as a line. With the cells it had: only what is different is written anew, so the user's own columns stay."""
        cells = list(cells or [""] * self.width)
        amount = f"{entry.amount:.2f}" if entry.currency not in said.WHOLE or entry.amount % 1 else f"{entry.amount:.0f}"
        amount = amount.replace(".", ",") if self.sep == ";" else amount
        for name, field, text in (("Date", "on", entry.on.isoformat()), ("Amount", "amount", amount), ("Currency", "currency", entry.currency), ("What", "what", entry.what), ("Category", "category", entry.category)):
            if was is None or getattr(entry, field) != getattr(was, field) or name == "Amount" and entry.currency != was.currency:
                cells[self.columns[name]] = cell(text, self.sep)
                if name == "Amount" and entry.currency:             # "$5.00" was both
                    cells[self.columns["Currency"]] = entry.currency
        return self.sep.join(cells)

    def settled(self, at, entry, today):
        """The lines whose day could be two days once this one is gone, with that day written out. 22/12/2026 may be the only line that tells what 3/12/2026 is."""
        left = {i: x for i, x in self.dates.items() if i != at} | ({at: entry.on.isoformat() if entry.on != self.entries[at].on else self.dates[at]} if entry else {})
        if self.order(left.values(), today) == self.order(self.dates.values(), today):
            return {}
        out = {}
        for i, e in self.entries.items():
            if i != at and re.match(r"\d\d?[/-]", self.dates[i]):
                n, cells = self.places[i]
                whole = "".join(self.lines[i:i + n])
                cells = [e.on.isoformat() if k == self.columns["Date"] else x for k, x in enumerate(cells)]
                out[i] = [self.sep.join(cells) + whole[len(whole.rstrip("\r\n")):]] + [""] * (n - 1)
        return out

    def coded(self, text):
        try:
            return text.encode(self.code)
        except UnicodeEncodeError:
            if "".join(self.lines).isascii():
                return text.encode()            # nothing in it yet that it could clash with
            raise RuntimeError("the expense table is saved in an old form that has no letters for that. In Excel, save it as CSV UTF-8, then say it again. Nothing was changed")

    def free(self):
        if self.torn:
            raise RuntimeError(f"line {self.torn} of the expense table has a quotation mark that never ends, and a new line would be swallowed by it. Mend that line first. Nothing was changed")
        if self.lock.exists():
            raise RuntimeError("the expense table is open in LibreOffice, which would write over what I add. Close it there, then say it again. Nothing was changed")

    def add(self, entry, today):
        """Puts a line under the others and reads it again. What was there is not written anew, so nothing can happen to it."""
        self.free()
        new = self.coded(self.end * bool(self.lines and not self.lines[-1].endswith("\n")) + self.row(entry) + self.end)
        if not self.lines:
            new = (b"" if self.raw else BOM) + (self.sep.join(HEAD) + self.end).encode() + new
        size = len(self.raw)
        try:
            with self.path.open("ab", buffering=0) as f:
                if f.tell() != size:
                    raise RuntimeError("the expense table changed at this very moment. Nothing was noted; say it again")
                try:
                    done = f.write(new) == len(new)
                except OSError:
                    done = False
                if not done:
                    f.truncate(size)            # half a line would be a wrong sum later
                    raise RuntimeError("the disk is full or does not answer, so nothing was noted")
        except PermissionError:
            raise RuntimeError(HELD)
        except OSError as e:
            raise RuntimeError(f"the expense table cannot be written: {e.strerror or 'the disk does not answer'}. Nothing was noted")
        before = self.raw
        self.load(today)
        last = max(self.entries, default=None)
        if self.raw != before + new or last is None or self.entries[last] != entry:
            raise RuntimeError("I wrote it down, but it does not stand there as you said it. Look at the last line of the expense table")
        return self.entries[last]

    def swap(self, at, entry, today):
        """Puts another entry in the place of a line, or takes the line out when entry is None. The old table stays until the new one is complete."""
        self.free()
        was, (n, cells), want = self.entries[at], self.places[at], [e for i, e in sorted(self.entries.items()) if i != at or entry]
        last = self.lines[at + n - 1]
        tail = last[len(last.rstrip("\r\n")):]
        lines = list(self.lines)
        for i, new in self.settled(at, entry, today).items():
            lines[i:i + len(new)] = new
        lines[at:at + n] = [self.row(entry, cells, was) + tail] if entry else []
        whole = BOM * self.raw.startswith(BOM) + self.coded("".join(lines))
        if entry:
            want[sorted(self.entries).index(at)] = entry
        self.put(whole, today)
        if [e for _, e in sorted(self.entries.items())] != want:
            raise RuntimeError("the expense table does not say what I wrote. Look at it before you go on")

    def back(self, whole, today):
        """Makes it again what it was, byte for byte."""
        self.free()
        self.put(whole, today)

    def put(self, whole, today):
        """All of the table, or nothing, and read again."""
        try:
            now = self.path.read_bytes() if self.raw or self.path.exists() else b""
        except OSError:
            raise RuntimeError(HELD)
        if now != self.raw:
            raise RuntimeError("the expense table was changed by somebody else meanwhile, so I left it alone. Say it again")
        try:
            self.keep(self.path, whole)
        except RuntimeError as e:
            raise RuntimeError(f"{e}. If the table is open in another program, such as Excel, close it there, then say it again. Nothing was changed")
        self.load(today)
        if self.raw != whole:
            raise RuntimeError("the expense table does not say what I wrote. Look at it before you go on")

    def usual(self, among=None):
        """The currency he uses most, the newest of them when there are two."""
        used = [e.currency for _, e in sorted(self.entries.items(), reverse=True) if among is None or e.currency in among]
        return Counter(used).most_common(1)[0][0] if used else None


def made(a, b, year, way):
    try:
        d, m = (int(a), int(b)) if way == "dmy" else (int(b), int(a))
        return date(int(year) + 2000 * (int(year) < 100), m, d)
    except ValueError:
        return None
