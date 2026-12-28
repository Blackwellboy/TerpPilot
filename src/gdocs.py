"""Google Sheets and Google Docs in the browser. Both paint their text themselves, so Windows sees the menus and none of the cells or words.

    reading    Google keeps a plain copy of every file at an address of its own: a sheet as an ordinary table, a document as an ordinary page. It is opened
               in a new tab of the same window, read there in one go, and closed again. His own tab, cell and cursor stay as they were
    cells      the box with the cell's name goes to any cell, and the bar beside it holds exactly what is in it. So each cell is read before it is written,
               and read back afterwards
    documents  what was typed is looked for in the plain copy: then Google has saved it

No sign-in, no key, no setting of his is touched, and the clipboard is not used.
"""
import collections
import ctypes as c
import functools
import json
import re
import threading
import time
import unicodedata
from urllib.parse import parse_qsl, urlsplit

import page                                 # first: it decides how COM runs in this program
import comtypes
import effects
import gaming
import gecko
import habits
import undo
from across import BROWSERS, COLUMN, GRID, ITEM, ROW, Across, Table, alike, flat
from cues import JOINS
from listen import whole
from pilot import Halt, Stop
from office import MANY, boxed, called, cut, letters, number
from pc import Declined, Trouble

U, client = page.U, page.client
HOST = "https://docs.google.com"
TITLE = re.compile(r"(?i)[ -]+(?:google (?:sheets|tabellen)|planilhas google|fogli google|hojas de c\u00e1lculo de google)$")       # what a tab with a sheet is called, in the languages of languages.toml
FILE = r"/(?:a/[\w.-]+/|u/\d+/)?(spreadsheets|document)/(?:u/\d+/)?d/(?!e/)[\w-]+(?=/(?:edit|view)\b)"
SPAN = 30066, 30067                         # over how many rows and columns a cell goes
PUT = re.compile(r"(?i)\W*(?:(?:(?:can|could) you|please|okay|ok|just)\W+)*(?:put|enter|type|write) (?P<v>-?[$€£]?-?\d(?:[\d.,]*\d)?%?) (?:in|into)(?: cell)? (?P<at>[a-z]{1,2} ?[1-9]\d{0,4})(?:,? please)?[.!?]?")
WITH = r"-?[$\u20ac\u00a3]? ?(?:\d+|\d{1,3}(?:[.,]\d{3})+)%s\d{1,2}(?: ?[$\u20ac\u00a3%%])?"      # a number with a point in it, or with the comma that much of the world has there
EMPTY = "\ufffc"                            # how the text of a page says that there is something without words, such as an empty cell
SLOW = 8000                                 # cells that may be asked for one by one, half a millisecond each
MOST = 2000                                 # cells that are typed into in one step
PIECE = 5500                                # letters the planner gets at once
QUOTES = str.maketrans("\u2018\u2019\u201c\u201d\u00a0", "''\"\" ")
JOINED = JOINS + "\u31f0-\u31ff\uff66-\uff9f\U00020000-\U000323af"     # also small and half-width kana, and supplementary Han
RUN = re.compile(f"[{JOINED}]+")
DAYS = re.compile(r"(?i)\d{4}-\d\d?-\d\d?|\d\d?([/.-])\d\d?\1\d{2,4}|\d\d?:\d\d(:\d\d)?( ?[ap]m)?|[^\W\d]{3,9}\.? \d\d?(,? \d{4})?|\d\d?\.? [^\W\d]{3,9}( \d{4})?")
KEPT = re.compile(r"(?i)\d+[/.: -]+\d+[\d/.: -]*( ?[ap]m)?")      # a date or a time the way the bar shows it


def named(at):
    return f"{letters(at[1])}{at[0]}"


def says(row):
    return page.clean(row["el"].GetCurrentPropertyValue(page.VALUE))


def title_of(window):
    return habits.title_of(window.at["window_id"])


def words(text):
    return " " + " ".join(re.findall(r"\w+", text.casefold())) + " "


def raw(value):
    """What to type so that the sheet keeps it. The mark in front leaves 0012, +1 555 0100 and very long numbers as they are, and @name opens no list of people."""
    return "'" + value if re.fullmatch(r"0\d+|\+(?=(?:\D*\d){7})[\d ()-]+|\d{16,}|@[\w.-]+", value) else value


def alone(work):
    """One at a time: a question that is thought about while cells are being filled would open its tab in the middle of that."""
    @functools.wraps(work)
    def one(self, *a, **k):
        with self.lock:
            return work(self, *a, **k)
    return one


def money(text):
    return set(re.findall(r"[$\u20ac\u00a3]", text))


def held(want, got):
    """Is that what was put in? The bar shows a formula as it is written, and a date or a time in the sheet's own way."""
    if isinstance(want, undo.Begun) or isinstance(got, undo.Begun):
        return want == got              # no folding case, spaces, line breaks or literal formulas for a partial edit
    if str(want).lstrip().removeprefix("'").startswith("="):
        def formula(text):              # spaces and capitals in quoted text are part of the value
            parts = re.split(r"""("[^"]*"|'[^']*')""", str(text).strip().removeprefix("'"))
            return [part if i % 2 else "".join(part.split()).casefold() for i, part in enumerate(parts)]
        return formula(want) == formula(got)
    want, got = flat(want).removeprefix("'"), flat(got).removeprefix("'")
    if re.fullmatch(r"[-+\d.,$\u20ac\u00a3% ]+", want + got):       # 8,5 is not 85, and 5 dollars are not 5 euros
        if money(want) and money(got) and money(want) != money(got):
            return False
        want, got = (x.replace(".", "").replace(",", ".") if re.search(r",(?!\d{3}(?!\d))", x) else x for x in (want, got))
    if alike(want, got) or want[-1:] == got[-1:] == "%" and alike(want[:-1], got[:-1]):
        return True
    if DAYS.fullmatch(want) and KEPT.fullmatch(got):
        there = [int(x) for x in re.findall(r"\d+", got)]
        return all(int(x) in there or int(x) + (1900 if len(x) == 2 and int(x) > 29 else 2000) in there for x in re.findall(r"\d+", want))
    return False


class Sheet(Table):
    """The sheet that is showing, as Google's plain copy has it. Its rows and columns are called what they are called in the sheet."""
    beyond = ""                             # which rows are not in the list that block() gave, in words

    def __init__(self, home, key, grid, doc):
        self.home, self.key, self.el, self.where, self.name, self.sheet, self.part, self.first = home, key, None, "", "", True, False, 0
        rows, self.cells = self.rows_of(grid, doc), {}
        cols = {c: number(x) for c, x in rows[0].items() if re.fullmatch(r"[A-Z]{1,3}", x)} if rows else {}
        rows = [(int(row[0]), row) for row in rows[1:] if row.get(0, "").isdigit()]      # the thin line under rows that stay in view has no number
        for n, row in rows:
            self.cells.update({(n, cols[c]): dict(text=x) for c, x in row.items() if c in cols and x})
        self.wide, self.high = max(cols.values(), default=-1) + 1, max((n for n, _ in rows), default=0) + 1
        self.heads = [letters(c) for c in range(self.wide)]
        self.cells.update({(0, c): dict(text=x) for c, x in enumerate(self.heads)})

    def rows_of(self, grid, doc):
        """All rows as {column: text}. The text of the whole table comes in a few milliseconds, a line for each cell. Cells with several lines and
        merged ones break that up; the rows with such cells are asked for cell by cell."""
        a, g = client(), grid.GetCurrentPattern(10006).QueryInterface(U.IUIAutomationGridPattern)
        high, wide, lines = g.CurrentRowCount, g.CurrentColumnCount, whole(grid, doc).split("\n")
        ask, cell = a.CreateCacheRequest(), a.CreatePropertyCondition(ITEM, True)
        for p in (page.NAME, ROW, COLUMN, *SPAN):
            ask.AddProperty(p)

        def those(test):
            found = grid.FindAllBuildCache(4, a.CreateAndCondition(cell, test), ask)
            return map(found.GetElement, range(found.Length))
        gone = set()                                            # places that belong to a merged cell beginning elsewhere
        for e in those(a.CreateNotCondition(a.CreateAndCondition(*(a.CreatePropertyCondition(p, 1) for p in SPAN)))):
            r, c, down, right = (e.GetCachedPropertyValue(p) for p in (ROW, COLUMN, *SPAN))
            gone |= {(y, x) for y in range(r, r + down) for x in range(c, c + right)} - {(r, c)}
        if not gone and len(lines) == high * wide:
            return [{c: flat(x) for c, x in enumerate(lines[r * wide:(r + 1) * wide])} for r in range(high)]
        name = {e.GetCachedPropertyValue(ROW): e.CachedName or EMPTY for e in those(a.CreatePropertyCondition(COLUMN, 0))}
        own = lambda r: [c for c in range(wide) if (r, c) not in gone]
        begins = lambda r, i: i == len(lines) if r >= high else lines[i:i + 1] == [name.get(r, EMPTY)]
        out, at, slow = [], 0, 0                                # at: the line this row begins with, or None when that is lost
        for r in range(high):
            cols = own(r)
            if at is not None and begins(r + 1, at + len(cols)):
                out.append(dict(zip(cols, map(flat, lines[at:at + len(cols)]))))
                at += len(cols)
                continue
            slow += wide
            if slow > SLOW:
                self.part = True
                break
            out.append({c: flat(e.CurrentName) for c in cols if (e := g.GetItem(r, c))})
            spots = [i for i in range(at + len(cols), len(lines) + 1) if begins(r + 1, i)] if at is not None else []
            at = next((i for i in spots if r + 2 > high or begins(r + 2, i + len(own(r + 1)))), spots[0] if spots else None)
        return out

    def all(self):
        if self.part:
            raise Trouble(f"only the first {self.high - 1} rows of that sheet can be read")
        return self

    def paper(self, box=None):
        """The rows as lines of text, each with its number."""
        r0, c0, r1, c1 = box or (0, 0, self.high, self.wide - 1)
        cols = range(c0, min(c1, self.wide - 1) + 1)
        rows = [(n, [self.text(n, c) for c in cols]) for n in range(r0 + 1, min(r1 + 1, self.high - 1) + 1)]
        return [" | ".join(["row"] + [letters(c) for c in cols])] + [f"{n} | " + " | ".join(x) for n, x in rows if any(x)]

    def block(self, at=1):
        """The list in this sheet, its headings first, as (row, texts): the one around that row, or the first one. Two empty rows end a list. What stands beyond them is told in beyond."""
        rows, lists, gap = [(n, [self.text(n, c) for c in range(self.wide)]) for n in range(1, self.high)], [[]], 0
        for n, texts in rows:
            gap = 0 if any(texts) else gap + 1
            if gap == 2:
                lists.append([])
            if not gap:
                lists[-1].append((n, texts))
        every, lettered = lists, lambda texts: sum(bool(re.search(r"[^\W\d_]", x)) for x in texts) > 1
        lists = [some[next((i for i, (_, texts) in enumerate(some[:10]) if lettered(texts)), len(some)):] for some in lists]        # what stands above the headings is a title
        lists = [some for some in lists if len(some) > 1]
        one = next((some for some in lists if some[0][0] <= at <= some[-1][0]), lists[0] if lists else [])
        other = sorted({n for some in lists if some is not one for n, _ in some} | {n for some in every for n, _ in some if one and n > one[-1][0]})
        self.beyond = f"The sheet has {len(other)} more row{'s' * (len(other) != 1)}, from row {other[0]} on. Two empty rows end a list, so {'they are' if len(other) > 1 else 'it is'} not in this one" if other else ""
        return one

    # what fill in across.py needs of a table that it writes to
    same = staticmethod(held)

    def reach(self, window, cells=()):
        """It is the one that shows, and these cells are read again, this time the cells themselves."""
        self.home.here(window, self.key)
        if cells:
            self.cells.update({at: dict(text=x) for at, x in self.home.walk(window, cells).items()})
        return self

    def put(self, window, want, kept):
        self.cells.update({at: dict(text=x) for at, x in self.home.write(window, want, {at: self.text(*at) for at in want}, kept).items()})


class Paper:
    """A document, as Google's plain copy has it."""

    def __init__(self, text):
        self.title, *self.lines = [x for x in map(flat, text.split("\n")) if x] or [""]
        self.text = "\n".join(self.lines)


def document_tab(url):
    """An empty name means the default tab. Missing or conflicting values for a named tab are ambiguous."""
    address = urlsplit(url)
    tabs = [v for part in (address.query, address.fragment) for k, v in parse_qsl(part, keep_blank_values=True) if k == "tab"]
    if not tabs:
        return ""
    if len(tabs) == 1 and re.fullmatch(r"[\w.-]+", tabs[0]):
        return tabs[0]
    return None


def joined_count(text):
    """Windows ICU uses the dictionaries for the scripts it encounters, even in a mixed document."""
    problem = Trouble("I could not separate the words in this writing, so I cannot give a word count")
    try:
        icu = c.CDLL("icu.dll", winmode=0x800)       # only the copy in System32
        icu.ubrk_open.restype = c.c_void_p
        icu.ubrk_open.argtypes = [c.c_int, c.c_char_p, c.c_wchar_p, c.c_int32, c.POINTER(c.c_int)]
        for f in (icu.ubrk_next, icu.ubrk_getRuleStatus, icu.ubrk_close):
            f.argtypes = [c.c_void_p]
        icu.ubrk_close.restype = None
    except (OSError, AttributeError):
        raise problem from None
    data, error = c.create_unicode_buffer(text), c.c_int()
    it = icu.ubrk_open(1, b"", data, len(data) - 1, c.byref(error))       # UBRK_WORD, in UTF-16 units
    if not it:
        raise problem
    try:
        if error.value > 0:
            raise problem
        n = 0
        while icu.ubrk_next(it) != -1:
            if icu.ubrk_getRuleStatus(it) >= 100:        # number, letter, kana or ideograph, skipping punctuation
                n += 1
        if not n and any(x.isalnum() for x in text):
            raise problem
        return n
    finally:
        icu.ubrk_close(it)


def word_count(text):
    """Separate only the runs written without spaces. One-word, Ada's and 1,200.50 still count as one each."""
    runs = RUN.findall(text)
    n = 0
    if runs:
        n = joined_count("\n".join(runs))
        text = RUN.sub(" ", text)
    return n + sum(any(c.isalnum() for c in word) for word in text.split())


class Gdocs:
    WHOLE = True                                # quick gets his words as they are: without its marks, -5 would be 5
    DO, PROMPT = {"gsheet", "gdoc"}, ""         # the planner is told in seen, and only while such a page is in front
    SHEET = """The cells are not among the controls. Work in them with these steps only; never click, type or press keys for them:
{"do":"gsheet","read":"all"}   every row of this sheet, or "A1:D40"; then look.
{"do":"gsheet","put":[["Rent",900],["Food","=B2*2"]],"at":"A5"}   values from this cell on, row by row, all in one step. Also a single value. null leaves a cell as it is, "" empties it. Read first when you do not know what stands there.
They are checked here, so end with done and no checks. For a question about the sheet use page."""
    DOC = """Its text is not among the controls:
{"do":"gdoc","read":1}   the first part of it, 2 the next; then look.
{"do":"gdoc","count":"words"}   the word count of the saved text of the current tab; then look.
{"do":"gdoc","find":"bank transfer"}   how often and where those whole words occur in the saved text of the current tab, ignoring capitals. Only reads; then look.
{"do":"gdoc","add":"First paragraph.\\nSecond one.","at":"end"}   new paragraphs at the "end" or the "start". It is checked here, so end with done and no checks. type writes where his cursor is.
For other questions about the text use page."""

    def __init__(self, host):
        self.lock = threading.RLock()
        self.commas = set()                     # the files that write 8,5
        self.host, self.kept, self.last, self.loose = host, {}, "", None       # kept: what was read last in each window; loose: what was typed and not seen yet
        self.wrote = None, 0.0, {}              # the last cells that were filled in: in which sheet, when, what
        self.lags, self.of, self.ended = collections.deque(maxlen=8), None, 0.0          # how late the bar with the text was the last few times, in which sheet, and when the last tour through its cells ended

    def stop(self):                     # the job itself is over then, and each cell asks for that first
        pass

    def close(self):
        self.kept.clear()

    # ---- which file -----------------------------------------------------------
    @staticmethod
    def key(url):
        """(address of the file, "spreadsheets" or "document", which sheet or tab of it), or nothing when it is no such page."""
        m = re.match(re.escape(HOST) + FILE, url or "")
        if m and m[1] == "document":
            tab = document_tab(url)
            return (m[0], m[1], tab) if tab is not None else None
        part = m and (re.search(r"#(?:.*&)?gid=(\d+)", url) or re.search(r"[?&](?:gid|tab)=([\w.-]+)", url))
        return m and (m[0], m[1], part[1] if part else "")

    def fits(self, window, kind=None):
        key = self.key(getattr(window, "url", ""))
        return key if key and (kind is None or key[1] == kind) else None

    def here(self, window, key):
        """That very sheet or document has to be the one that shows: letters would land in whatever is showing instead."""
        try:
            if window is not None and self.key(window.read().url) == key:
                return
        except (Stop, comtypes.COMError):
            pass
        raise Trouble(f"that {'sheet' if key[1] == 'spreadsheets' else 'document'} is not showing in the window you are in; go there first and look again")

    def note(self, key, sheet):
        """How are numbers written in this file? 8.5 is the eighth of May where they write 8,5. Only what its own cells show counts, and only when they agree. A sheet without such numbers says nothing about the file."""
        texts = [x["text"] for x in sheet.cells.values()]
        many = lambda mark: sum(bool(re.fullmatch(WITH % mark, x)) for x in texts)
        if many(r"\."):
            self.commas.discard(key[0])
        elif many(",") > 1:
            self.commas.add(key[0])

    def local(self, key, value):
        return value.replace(".", ",") if key and key[0] in self.commas and re.fullmatch(r"-?\d+\.\d+", value) else value

    # ---- the plain copy --------------------------------------------------------
    def aside(self, window, url, got, wait=12):
        """Open an address in a new tab, wait until got has what it wants from it, and put everything back as it was."""
        hwnd, check = window.at["window_id"], self.host.terppilot.check
        showing = lambda: next((t for t in page.tabs(hwnd) if t["selected"]), None)
        had, was, new = {t["id"] for t in page.tabs(hwnd)}, showing(), None
        if was is None:
            raise Trouble("I can only read all of it in a browser window with tabs")
        undo.until(lambda: not habits.by_hand(hwnd, 400), 2)        # what he types at this moment would go into the new tab
        side = page.Page(window.hands, window.at["pid"], hwnd)
        side.app, side.quit = window.app, lambda: self.host.terppilot.halted
        quiet = [False]

        def look():
            """What there is of it so far. A page that is still being built takes its elements away while they are read."""
            quiet[0] = False
            try:
                return got(side.steady())
            except (comtypes.COMError, ValueError):         # ValueError: there is nothing any more where the table was
                quiet[0] = True
        try:
            side.chord("ctrl+t")
            if not undo.until(lambda: (t := showing()) and t["id"] not in had, 2):
                raise Trouble("the browser did not open another tab")
            new = showing()["id"]
            check()
            side.visit(url)
            end = time.perf_counter() + wait
            while (found := look()) is None:
                check()
                if (showing() or {}).get("id") != new:
                    raise Trouble("another tab was opened meanwhile, so it was not read to the end")
                if side.url.startswith("http") and not side.url.startswith(HOST):
                    raise Trouble("Google wants a sign-in for that first")
                if time.perf_counter() > end + wait * quiet[0]:         # a large sheet is still being built then. Firefox needs twice as long for it as Chrome
                    raise Trouble("the browser does not answer" if quiet[0] else "Google does not give a plain copy of this file. Its owner may have switched that off")
                time.sleep(.04)
            return found
        except (Stop, comtypes.COMError) as e:
            check()                             # he said stop while the address was typed: then that is all
            raise Trouble(str(e) if isinstance(e, Stop) else "the browser does not answer")
        finally:
            if late := new or next((t["id"] for t in page.tabs(hwnd) if t["id"] not in had and t["selected"]), None):
                self.shut(side, late, was["id"])

    def shut(self, side, id, was):
        """Close the tab that was opened here, and never another one. If he went somewhere else meanwhile, he stays there."""
        hwnd = side.at["window_id"]
        find = lambda i: next((t for t in page.tabs(hwnd) if t["id"] == i), None)
        try:
            if (mine := find(id)) is None:
                return
            for wait in (.3, .7, 1, 1):
                side.close_that(id)
                if undo.until(lambda: find(id) is None, wait):
                    break
            back = lambda: (t := find(was)) and t["selected"]
            if mine["selected"] and find(id) is None and find(was) and not undo.until(back, .3):
                side.click(find(was))
                undo.until(back, 2)
            undo.until(lambda: side.steady().url.startswith(HOST), 1)       # what comes next reads his page again, and it needs a moment to describe itself
        except (Stop, comtypes.COMError):       # the window went away
            pass

    @alone
    def whole(self, window, ready=None, still=False):
        """All of the sheet or document that shows. What was read less than a minute ago is taken again while the page looks the same.
        ready: a test for what was just written; the copy is fetched again until it holds. still: nothing on his screen may move now."""
        key, hwnd = self.fits(window), window.at["window_id"]
        old = self.kept.get(hwnd)
        if not ready and old and old[0] == key and time.time() - old[1] < 60 and old[2] == window.glimpse():
            return old[3]
        if still:
            return None
        base, kind, part = key
        if kind == "document":
            self.kept.pop(hwnd, None)             # a failed refresh must not leave the earlier copy in use
        if not ready and self.wrote[0] == key and time.time() - self.wrote[1] < 6:       # Google may not have saved those yet, and what is missing would be put in twice
            ready = lambda t, cells=self.wrote[2]: all(bool(t.text(*at)) == bool(v) for at, v in cells.items())
        url = f"{base}/htmlview" + (f"#gid={part}" if part else "") if kind == "spreadsheets" else f"{base}/mobilebasic" + (f"?tab={part}" if part else "")
        last = again = end = None

        def got(side):
            nonlocal last, again, end
            if not side.doc or side.loading() or "/htmlview" not in side.url and "/mobilebasic" not in side.url:
                last = None
                return None
            if kind == "document":
                saved = urlsplit(side.url)._replace(query="", fragment="").geturl()
                if saved != base + "/mobilebasic" or document_tab(side.url) != part:
                    raise Trouble("Google did not show the saved copy of this document tab")
            text, had = whole(side.doc), last
            last = text
            if text != had or not text.strip(EMPTY + " \n"):        # it is still coming in
                return None
            if kind == "document":
                found = Paper(text)
            else:
                grid = side.doc.FindFirst(4, client().CreatePropertyCondition(GRID, True))
                if not grid or part and not grid.FindFirst(4, client().CreatePropertyCondition(page.AUTO, f"{part}R0")):       # it begins with the first sheet of the file
                    return None
                found = Sheet(self, key, grid, side.doc)
                self.note(key, found)
            now = time.perf_counter()
            if ready and not ready(found) and (end is None or now < end):
                end, again = end or now + 8, again or now + 1
                if now > again:                             # Google saves a moment after the typing
                    again, last = now + 1.5, None
                    side.travel("reload")
                return None
            return found
        with gecko.raised(self.host, window):
            found = self.aside(window, url, got, 20 if ready else 12)
        window.steady()
        if kind == "document" and self.fits(window) != key:
            raise Trouble("the document tab changed while I was reading it")
        if found is not None:
            self.kept[hwnd] = key, time.time(), window.glimpse(), found
        return found

    def opened(self):
        """The sheets that are open in his browsers: (window, tab or None, what the file is called). None: that window has no tabs."""
        out = []
        for x in self.host.desktop.windows():
            if x["app_name"].casefold() in BROWSERS and not gaming.closed(x["window_id"]):          # what he keeps private is not named to anybody
                out += [(x, t, TITLE.sub("", t["label"])) for t in page.tabs(x["window_id"]) if TITLE.search(t["label"])]
        return out

    def rows(self, name=""):
        """The rows of a sheet that is open, its headings first, and what the file is called. A tab that is not showing comes up for that, and then his own one is put back."""
        found = self.opened()
        said = words(name).split()
        hits = [s for s in found if words(s[2]).split() == said] or [s for s in found if set(said) <= set(words(s[2]).split())]
        if len(hits) != 1:
            names = ", ".join(json.dumps(s[2][:60], ensure_ascii=False) for s in (hits or found)[:6])
            raise Trouble(f"{'more than one Google sheet fits that' if hits else 'no Google sheet of that name is open'}: {names}. Ask him which one" if found else "I see no Google sheet that is open")
        x, tab, title = hits[0]
        sheet = self.read_tab(x, tab["id"]).all()
        rows, self.beyond = sheet.block(), sheet.beyond
        return rows, title

    def read_tab(self, x, id):
        """The sheet in this tab of a window, all of it."""
        tab = next((t for t in page.tabs(x["window_id"]) if t["id"] == id), None)
        if tab is None:
            raise Trouble("the tab with the sheet is closed")
        eyes = Across(self.host)

        def whole(window, where):
            if not undo.until(lambda: self.fits(window.read(), "spreadsheets"), 3):
                raise Trouble("that tab shows no Google sheet")
            return self.whole(window)
        eyes.whole = whole
        d = self.host.desktop
        his = next(iter(d.windows()), x)
        behind = his["window_id"] != x["window_id"]
        if behind:                                  # a browser opens no tab in a window that is behind another one
            d.front_of(x)
        try:
            return eyes.glimpse(d.at(x).read(), tab, "")
        finally:
            if behind:
                d.front_of(his)

    def tabs(self, window):
        """What the sheets of this file are called: (the one that shows, the others)."""
        try:
            rows = [(r["label"], (r["el"].CurrentClassName or "").split()) for r in window.body if r["role"] == "Button" and not r.get("win")]
        except comtypes.COMError:               # it is only a help
            return "", []
        mine = [(x, "docs-sheet-active-tab" in c) for x, c in rows if "docs-sheet-tab" in c]
        return next((x for x, on in mine if on), ""), [x for x, on in mine if not on]

    # ---- for the other parts ----------------------------------------------------
    def text(self, window):
        """For questions: (all of it as text, where he is in it, what is missing). Nothing if this is no such page."""
        if not (key := self.fits(window)):
            return None
        got = self.whole(window)
        if key[1] == "document":
            return got.text, "", []
        name, others = self.tabs(window)
        gaps = [f"only the first {got.high - 1} rows"] * got.part + [f"only the sheet {name}, and not {', '.join(others[:6])}"] * bool(name and others)
        return "\n".join([f"Sheet {name}"] * bool(name) + got.paper()), self.marked(window), gaps

    def seen(self, window):
        """What the planner should know when it looks at such a page."""
        if not (key := self.fits(window)):
            return ""
        if key[1] == "document":
            return "\nThis is a Google document. " + self.DOC
        name, others = self.tabs(window)
        say = lambda x: json.dumps(x, ensure_ascii=False)
        return f"\nThis is a Google sheet{', ' + say(name) if name else ''}{f' (others in this file: {say(others[:12])}; click one to work in it)' if others else ''}. {self.marked(window)} {self.SHEET}"

    def marked(self, window):
        try:
            name, bar = self.boxes(window)
            return f"The cursor is in {says(name)}, which has {json.dumps(flat(says(bar))[:200], ensure_ascii=False)} in it." if name and bar else ""
        except comtypes.COMError:
            return ""

    # ---- the cells ---------------------------------------------------------------
    @staticmethod
    def boxes(window):
        """The box with the cell's name, and the bar beside it with what is in the cell. Their names are translated, so they are known by what Google's code calls them and by their place."""
        edits = [r for r in window.body if r["role"] == "Edit"]
        name = next((r for r in edits if r["hint"] == "t-name-box"), None)
        middle = name and (name["at"][1] + name["at"][3]) / 2
        return name, name and next((r for r in edits if r["at"][0] >= name["at"][2] and r["at"][1] < middle < r["at"][3]), None)

    def begin(self, window):
        """Everything there is to know about a sheet while its cells are gone through."""
        key = self.fits(window, "spreadsheets")
        name, bar = self.boxes(window)
        if not key or not name or not bar:
            raise Trouble("the cells cannot be reached. The bar with the formula may be hidden, or a box may lie over the sheet")
        if self.of != key:                      # a big sheet is slower than a small one
            self.of = key
            self.lags.clear()
        return dict(key=key, name=name, bar=bar, cells=None, title=title_of(window), turned=page.turned(window.at["window_id"], window.tabs, window.doc), was=says(name), same=0, calm=time.perf_counter() - self.ended > .5, hasty=[],
                    least=.1 if window.fox else .02)          # Firefox tells most changes at once, and one in twenty two pictures later

    def stay(self, window, on):
        """Is it still the same sheet that shows? If not, not one more key: in a mail or a chat every letter can be a command."""
        def same():
            try:
                return title_of(window) == on["title"] and not on["turned"]() and self.key(window.doc.GetCurrentPropertyValue(page.VALUE)) == on["key"]
            except comtypes.COMError:
                return False
        if not undo.until(same, .3):                # a busy browser says nothing for a moment
            raise Trouble("another tab or sheet was opened meanwhile, so it ends there")

    def check_cell(self, window, on, at):
        # A new chars() call would treat a stop between pieces as an old one.
        # Only the cell edit stops here. Escape and restoring the name box must still work.
        if at is on.get("cells"):
            if self.host.terppilot.halted:
                raise Halt()
            if window.quit():
                raise Stop("he said stop in the middle of the text")

    def hit(self, window, on, keys, at):
        """A key for where the cursor has to be. He can have gone to another tab since the last look, or clicked beside it."""
        def ready():
            self.stay(window, on)
            self.at_it(on, at)
            if keys != "escape":
                self.check_cell(window, on, at)
        window.chord(keys, stay=ready)   # after waiting for him to let go of any modifiers

    @staticmethod
    def that_cell(on, at):
        """All the cells share one box. So for that one it also has to be the right one of them: he can have clicked on another."""
        return at is not on.get("cells") or not on.get("at") or says(on["name"]).split(":")[0] == named(on["at"])

    @staticmethod
    def astray(on, at):
        """What is in the cell that he clicked on meanwhile, so soon after it that he cannot have written it: letters that were on their way already. A busy browser says that a moment later."""
        if on.get("stray") is None:
            undo.until(lambda: str(at.GetCurrentPropertyValue(page.VALUE) or "").strip(), .08, .01)
            time.sleep(.02)
            on["stray"] = str(at.GetCurrentPropertyValue(page.VALUE) or "").strip()
        return on["stray"]

    def at_it(self, on, at):
        """Is the cursor where it has to be?"""
        on["stray"] = None
        if at is on.get("cells") and not self.that_cell(on, at):
            self.astray(on, at)
        if not undo.until(lambda: at.CurrentHasKeyboardFocus and self.that_cell(on, at), .3, .003):
            on["half"] = on.get("half") or at is on.get("cells")    # then he stays there, and is not taken back to where he was before
            raise Trouble("the cursor went somewhere else meanwhile, so it ends there")

    def type(self, window, on, text, at):
        """Letters for where the cursor has to be, and that is looked at before each one: what he clicked meanwhile would get them. The first one can open a box, such as the one that says that a cell is protected,
        and that takes the cursor. So it is waited for until it shows."""
        shown = lambda: str(at.GetCurrentPropertyValue(page.VALUE) or "")

        def there():
            self.stay(window, on)
            self.at_it(on, at)
            self.check_cell(window, on, at)
            on["sent"] = text[:len(on["typed"]) + 1]          # one more goes out now

        def delivered():
            on["typed"] = on["sent"]
            self.check_cell(window, on, at)

        on["sent"] = on["typed"] = ""
        if not text:
            return
        was = shown()
        window.chars(text[:1], True, there, delivered=delivered)
        if not undo.until(lambda: shown() != was or not at.CurrentHasKeyboardFocus, .15 if on.get("echo", True) else .03, .003):
            on["echo"] = False                  # this box does not say what is typed into it
        if text[1:]:
            window.chars(text[1:], True, there, delivered=delivered)
        if on.get("echo", True) and at is on.get("cells") and not undo.until(lambda: flat(text) in flat(shown()) or not self.that_cell(on, at), .3, .003) or not self.that_cell(on, at):
            there()                             # the browser says it late when he clicks on another cell: that one has the rest of it then

    def drop(self, window, on):
        """Give up what is being typed into a cell, so that it has in it again what it had before. No: the cursor is somewhere else by now, and escape would go there. But if he clicked on another cell,
        letters that were on their way already went into that one. If it has the end of what was typed so far in it now and nothing else, then they are taken back there. Anything else in it is his."""
        at, value, sent = on["cells"], lambda: str(on["cells"].GetCurrentPropertyValue(page.VALUE) or "").strip(), on["sent"].strip()
        try:
            self.stay(window, on)
            if at.CurrentHasKeyboardFocus and not self.that_cell(on, at):
                stray = self.astray(on, at)
                undo.until(lambda: sent.endswith(value()), .1, .01)                 # the last of them may still be on its way
                now = value()                   # one letter could be his by now, but not two or more that are just the end of this
                if now and sent.endswith(now) and (now == stray or len(now) > 1) and at.CurrentHasKeyboardFocus:
                    window.chord("escape")
                return False
            self.hit(window, on, "escape", at)
            return True
        except (Trouble, Stop, comtypes.COMError):
            return False

    def go(self, window, on, ref):
        """To a cell or a range, by its name."""
        name = on["name"]

        def arrived():
            """The cells have the cursor again, and not a box that opened because there is no such cell."""
            if on["cells"] is None:
                at = window.doc.FindFirst(4, client().CreatePropertyCondition(page.FOCUS, True))
                if not at or "cell-input" not in (at.CurrentClassName or ""):
                    return False
                on["cells"] = at
            return on["cells"].CurrentHasKeyboardFocus and says(name).split(":")[0] == ref.split(":")[0]

        def back(why):
            self.stay(window, on)
            window.chord("escape")
            raise Trouble(why)
        self.stay(window, on)
        window.tap(*window.point(name))
        if not undo.until(lambda: name["el"].CurrentHasKeyboardFocus, 1.5):
            raise Trouble("the box with the cell's name does not take the cursor")
        self.hit(window, on, "ctrl+a", name["el"])
        self.type(window, on, ref, name["el"])
        if not undo.until(lambda: says(name) == ref, 1, .003):        # any other name would be given to the cells instead
            back("the box with the cell's name did not take it")
        if "gone" in on:                        # leaving the last cell can have led to one beside it. The bar has to have that one's text by now, or it is taken for this one's
            time.sleep(max(0, on.pop("gone") + (2 * max(self.lags) if self.lags else .4) - time.perf_counter()))
        on["before"] = says(on["bar"])
        self.hit(window, on, "enter", name["el"])
        if not undo.until(arrived, 1.5, .003):
            back(f"there is no cell {ref} of its own in this sheet")

    @alone
    def tour(self, window, cells, do, leave=lambda at: ("tab", "down"), again=False):
        """From cell to cell, and in the end back to where he was. leave: the keys that go on from a cell to the right and downwards.
        A key to the cell beside it is three times as fast as going there by name, so it goes along the longer side. again: cells that were read in haste may be read twice."""
        tall = len({r for r, _ in cells}) >= len({c for _, c in cells})
        undo.until(lambda: not habits.by_hand(window.at["window_id"], 400), 2)
        on, out, last = self.begin(window), {}, None
        there = lambda at: says(on["name"]) == named(at) and on["cells"].CurrentHasKeyboardFocus

        def away(at, key):
            """Leave a cell, so that what was typed into it is kept."""
            on["before"] = says(on["bar"])
            self.hit(window, on, key, on["cells"])
            undo.until(lambda: says(on["name"]) != named(at), .3, .003)
            on["gone"] = time.perf_counter()

        def visit(at):
            nonlocal last
            self.host.terppilot.check()
            key = leave(last)[tall] if last and at == (last[0] + tall, last[1] + (not tall)) else ""
            if last:
                away(last, key or "tab")
            if not key or not undo.until(lambda: there(at), .5, .003):
                self.go(window, on, named(at))
            on["at"] = last = at
            out[at] = do(on, at)
        try:
            for at in sorted(cells, key=lambda at: at[::-1] if tall else at):
                visit(at)
            if again and on["hasty"] and (max(self.lags) > .08 if self.lags else undo.until(lambda: says(on["bar"]) != on["before"], .4)):
                on["same"], on["calm"], hasty = -MOST, False, on["hasty"][:]
                for at in hasty:
                    visit(at)
            if last:
                away(last, "tab")
        except comtypes.COMError:
            raise Trouble("the sheet went away meanwhile")
        finally:
            try:
                if last and not on.get("half") and re.fullmatch(r"[A-Z]+\d+(?::[A-Z]+\d+)?", on["was"]):        # to go on from half a word would keep it
                    self.go(window, on, on["was"])
            except (Trouble, Stop, comtypes.COMError):
                pass
            self.ended = time.perf_counter()
        return out

    def shows(self, on, want=None):
        """What the bar says. It follows the cell some 15 ms later, on a slow PC up to a few tenths of a second, so it has to say the same twice. want: what should be there; it gets a little longer then.
        The same as in the cell before can be the cell before. How late the bar is can only be measured where nothing else is still on its way to it. Until then such a cell gets 0.4 seconds.
        After three of them in a row it goes on faster, and tour reads those again if the bar turns out to be later than that."""
        last, since, new, start, late = None, 0, False, time.perf_counter(), max(self.lags, default=0)
        hasty = not late and on["same"] > 2
        wait = min(.4, max(on["least"], 3 * late)) if late else .1 if hasty else .4
        while True:
            if isinstance(want, undo.Begun):
                # The bar pads its text with one final newline. Preserve any
                # line break or space before that, even at the end of a prefix.
                value = on["bar"]["el"].GetCurrentPropertyValue(page.VALUE)
                now = str(value or "").replace("\r\n", "\n").removesuffix("\n")
            else:
                now = says(on["bar"])
            at = time.perf_counter()
            if now != last:
                last, since = now, at
            if now != on["before"] and not new:
                new = True
                if late or on["calm"]:
                    self.lags.append(max(.005, at - start))
                    wait = 0
                else:
                    wait = .4                   # of this cell, or of one before it: when nothing comes any more it is this one's
            if at - since >= .01 * (want is None or not new) and at - start >= wait * (not new or not wait or not late) and (want is None or held(want, now)) or at - start > (.45 if want is None else .5):
                break
            time.sleep(.003)
        on["same"], on["calm"] = 0 if new else on["same"] + 1, new or not hasty
        if hasty and not new:
            on["hasty"].append(on["at"])
        return now

    def walk(self, window, cells, want=None):
        """What is in these cells right now, exactly: {(row, column): text}. want: what should be in them."""
        return self.tour(window, cells, lambda on, at: self.shows(on, want.get(at) if want else None), again=True)

    def write(self, window, want, was, kept):
        """Type these values into the cells and read each one back. was: what is in them as far as anybody knows; a cell with something else in it ends it there.
        kept: gets what was typed, cell by cell."""
        if len(want) > MOST:
            raise Trouble(f"that is more than the {MOST} cells I type into in one go")
        if any(r["hint"] == "docs-access-level-indicator" for r in window.body):
            raise Trouble("this sheet is only there to be read")
        now, key = dict(was), self.fits(window)

        def one(on, at, slow):
            seen = self.shows(on, now[at])
            if not held(now[at], seen):
                raise Trouble(f"{named(at)} has {seen[:60]!r} in it now, so it ends there")
            if "disabled-input" in (on["bar"]["el"].CurrentClassName or ""):
                raise Trouble(f"{named(at)} is locked")
            on["sent"] = on["typed"] = ""
            completed = []
            try:
                if not want[at]:
                    self.hit(window, on, "delete", on["cells"])
                for n, line in enumerate(raw(self.local(key, want[at])).split("\n") if want[at] else ()):
                    if n:
                        self.hit(window, on, "alt+enter", on["cells"])
                        completed.append(on["typed"])   # the line break itself went through
                    self.type(window, on, line, on["cells"])
                if slow and want[at]:                   # a sheet likes to finish a word from the cells above it: take that away again
                    time.sleep(.15)
                    self.hit(window, on, "delete", on["cells"])
            except (Trouble, Stop, Halt) as e:     # to go on to another cell would keep the half of it that is there
                if self.drop(window, on):
                    raise
                # Keep a precise prefix only when we know how many keys went
                # through. A shorter prefix typed later is the user's edit.
                if typed := "\n".join([*completed, on["typed"]]):
                    kept[at] = undo.Begun(typed)
                on["half"] = True
                raise type(e)(f"{e}. A part of it can be in {named(at)} now") from None
            kept[at] = want[at]
            if not want[at]:
                return
            if not self.lags:                           # what was typed has to be in the bar before he goes on, or how late it is cannot be measured
                time.sleep(.4)
                on["calm"] = True
        for slow in (False, True):
            if todo := [at for at in want if not held(want[at], now[at])]:
                self.wrote = self.fits(window), time.time(), want
                self.tour(window, todo, lambda on, at: one(on, at, slow), lambda at: ("tab", "enter" if want[at] else "down"))
                now.update(self.walk(window, todo, want))
                self.wrote = self.wrote[0], time.time(), {at: now[at] for at in want}
        return now

    # ---- the steps ---------------------------------------------------------------
    def serve(self, step, window):
        sheet = step["do"] == "gsheet"
        may = ("read", "put") if sheet else ("read", "add", "count", "find")
        act = [k for k in may if step.get(k) is not None]
        if window is None or not hasattr(window, "tap") or not self.fits(window.read(), "spreadsheets" if sheet else "document"):
            raise Trouble(f"there is no Google {'sheet' if sheet else 'document'} in front")
        if len(act) != 1:
            raise Trouble(f"a {step['do']} step has exactly one of {', '.join(may)}")
        try:
            got = getattr(self, f"{step['do']}_{act[0]}")(window, step)
        except comtypes.COMError:
            raise Trouble("the browser does not answer any more")
        self.last = "Read it" if act[0] in ("read", "find", "count") else got.rstrip(".")
        return got

    def gsheet_read(self, window, step):
        box = None if str(step["read"]).casefold() in ("all", "true", "1") else boxed(step["read"])
        if box and None not in box and (box[2] - box[0] + 1) * (box[3] - box[1] + 1) <= 30:       # a few cells are read where they stand
            now = self.walk(window, [(r + 1, c) for r in range(box[0], box[2] + 1) for c in range(box[1], box[3] + 1)])
            return "\n".join(f"{named(at)}: {flat(x)}" for at, x in sorted(now.items()) if x) or "Nothing is in there."
        t = self.whole(window)
        lines = t.paper(box and (box[0] or 0, box[1] or 0, t.high if box[2] is None else box[2], t.wide if box[3] is None else box[3]))
        out, size = lines[:1], 0
        for line in lines[1:]:
            size += len(line)
            if size > PIECE and len(out) > 1:
                out.append(f'(more rows follow: read "A{line.split(" |")[0]}:{letters(t.wide - 1)}{t.high - 1}" for the next ones)')
                break
            out.append(line[:PIECE])
        if t.part:
            out.append(f"(only the first {t.high - 1} rows could be read)")
        return "\n".join(out) if len(lines) > 1 else "Nothing is in there."

    def gsheet_put(self, window, step):
        at, rows = boxed(step.get("at") or ""), step["put"]
        if at is None or None in at:
            raise Trouble("say from which cell on, such as B5")
        rows = [r if isinstance(r, list) else [r] for r in (rows if isinstance(rows, list) else [rows])]
        plain = lambda v: str(v).upper() if isinstance(v, bool) else str(v).replace("\r", "").replace("\t", " ").strip()
        want = {(at[0] + 1 + y, at[1] + x): plain(v) for y, r in enumerate(rows) for x, v in enumerate(r) if v is not None}
        if not want or len(want) > MOST:
            raise Trouble(f"that is more than the {MOST} cells I type into in one go" if want else "there is nothing to put there")
        if ":" in str(step["at"]) and any(r > at[2] + 1 or c > at[3] for r, c in want):
            raise Trouble(f"those values would go outside {called(at)}, so nothing was changed")
        place = called((min(r for r, _ in want) - 1, min(c for _, c in want), max(r for r, _ in want) - 1, max(c for _, c in want)))
        key, was = self.fits(window), self.walk(window, want)
        new = {c: v for c, v in want.items() if not held(v, was[c])}
        if not new:
            undo.note(self.host, "text", "", undo.gone("That changed nothing, so there is nothing to take back."))
            return f"{place} has that in it already."
        lost, empty = [was[c] for c in new if was[c] and new[c]], [was[c] for c in new if was[c] and not new[c]]
        far = [v for v in new.values() if effects.reaches(v)]
        filled = lambda them: f"{len(them)} filled cell{'s' * (len(them) != 1)} in {place}"
        what = ([effects.reaching(far)] if far else []) + [f"empty {filled(empty)}"] * bool(empty)
        what += [f"replace {filled(lost)}"] * (len(lost) > (0 if what else MANY))        # once he is asked, he hears all of it
        if what:
            if not self.host.approve(undo.big(", and ".join(what)), cut(", ".join(map(flat, far + empty + lost)))):
                raise Declined("the user said no, so nothing was changed")
            self.here(window, key)
            if any(x != was[c] for c, x in self.walk(window, new).items()):
                raise Trouble("it changed while the question was open, so nothing was done")
        kept, now = {}, {}
        undo.note(self.host, "text", f"the cell{'s' * (len(want) > 1)} {place}", lambda: self.unput(window, key, was, kept, now))      # before it begins: stopped halfway, "undo that" still takes back what did go in
        self.kept.pop(window.at["window_id"], None)
        now.update(self.write(window, new, {c: was[c] for c in new}, kept))
        if wrong := [c for c in sorted(new) if not held(new[c], now[c])]:
            raise Trouble(f"{len(wrong)} of {len(new)} cells do not show what was put in: {named(wrong[0])} shows {now[wrong[0]][:60]!r} instead of {new[wrong[0]][:60]!r}")
        return self.sums(window, [c for c in sorted(new) if new[c][:1] == "="]) or f"Filled in {place}."

    def unput(self, window, key, was, kept, now):
        """Undo: what was in the cells comes back, but only where they still have in them what was typed here."""
        try:
            self.here(window, key)
        except Trouble:
            raise undo.Left("That sheet is not showing any more, so its cells stay as they are.")
        partial = {c: x for c, x in kept.items() if isinstance(x, undo.Begun)}
        seen = self.walk(window, kept, partial)
        other = {c for c, x in seen.items() if (was[c] != x if c in partial else not held(was[c], x))}
        mine = {c: was[c] for c in kept if c in other and held(now.get(c, kept[c]), seen[c])}
        if not mine:
            raise undo.Left("You changed those cells since, so I left them.") if other else undo.Gone("Those cells are as they were already.")
        self.kept.pop(window.at["window_id"], None)
        # Keep the exact check when write reads the cell again, just before typing.
        got = self.write(window, mine, {c: partial.get(c, seen[c]) for c in mine}, {})
        if any(not held(v, got[c]) for c, v in mine.items()):
            raise Trouble("not every cell took its old value")
        his = len(other) - len(mine)
        return [f"{his} cell{'s' * (his != 1)} you changed since stay{'s' * (his == 1)}."] if his else []

    def sums(self, window, cells):
        """What came out of the formulas. The bar only shows the formulas themselves, so the plain copy has to say it."""
        if not cells:
            return ""
        try:
            t = self.whole(window, lambda t: all(t.text(*c) and t.text(*c) != "Loading..." for c in cells))
        except Trouble as e:
            return f"The formula is in {named(cells[0])}. I could not read what comes out of it: {e}."
        bad = next((c for c in cells if re.fullmatch(r"#\S{2,}[!?]|#N/\w", t.text(*c))), None)
        if bad:
            how = ". This sheet writes 8,5 for 8.5, so its formulas want ; between their parts, as in =IF(A1>8,5;1;2)" * bool((key := self.fits(window)) and key[0] in self.commas)
            raise Trouble(f"the formula in {named(bad)} gives {t.text(*bad)}{how}")
        if not all(t.text(*c) for c in cells):
            return f"The formula is in {named(cells[0])}, but it shows no result yet."
        return ", ".join(f"{named(c)} is now {t.text(*c)}" for c in cells[:3]) + (f", and {len(cells) - 3} more formulas work" if len(cells) > 3 else "") + "."

    def gdoc_count(self, window, step):
        if step["count"] != "words":
            raise Trouble('count is "words" for the saved text of this tab')
        self.host.private()
        paper = self.whole(window, lambda t: True)       # what he just wrote need not change the way the page looks
        n = word_count(paper.text)
        return f"I counted {n} word{'s' if n != 1 else ''} in the saved text of this tab."

    def gdoc_find(self, window, step):
        want = flat(step["find"]) if isinstance(step["find"], str) else ""
        if not want or len(want) > 200:
            raise Trouble("give the words to look for, at most 200 letters")
        self.host.private()
        # A comma or point between digits is part of the number. A sentence can still end with it.
        left = "" if RUN.match(want[0]) else rf"(?<![^\W{JOINED}])"
        right = "" if RUN.match(want[-1]) else rf"(?![^\W{JOINED}])"
        if want[0].isdecimal():
            left += r"(?<!\d)(?<!\d[.,])"
        if want[-1].isdecimal():
            right += r"(?!\d|[.,]\d)"
        rule = re.compile(left + re.escape(want.translate(QUOTES)) + right, re.I)
        found, out = 0, []
        for n, line in enumerate(self.whole(window, lambda t: True).lines, 1):
            for m in rule.finditer(line.translate(QUOTES)):
                found += 1
                if found <= 8:
                    a, b = max(0, m.start() - 100), m.end() + 100
                    out.append(f"Nonempty line {n}: " + "..." * bool(a) + line[a:b] + "..." * (b < len(line)))
        head = f"{found} match{'es' if found != 1 else ''} in the saved text." + (" Only the first 8 shown." if found > 8 else "")
        return "\n".join([head, *out])

    def gdoc_read(self, window, step):
        self.host.private()
        lines, parts = self.whole(window).lines, [""]
        for line in lines:
            for i in range(0, len(line), PIECE):
                x = line[i:i + PIECE]
                if parts[-1] and len(parts[-1]) + len(x) > PIECE:
                    parts.append("")
                parts[-1] += x + "\n"
        n = int(step["read"]) if str(step["read"]).isdigit() else 1
        if not 0 < n <= len(parts):
            raise Trouble(f"the text has only {len(parts)} parts")
        return parts[n - 1] + f"(part {n} of {len(parts)})" * (len(parts) > 1) if lines else "It is empty."

    @alone
    def gdoc_add(self, window, step):
        parts, where = [x.strip() for x in str(step["add"]).replace("\t", " ").splitlines() if x.strip()], step.get("at") or "end"
        hints, text, atend = {r["hint"] for r in window.body}, "\n".join(parts), where == "end"
        if not words(text).strip() or where not in ("end", "start"):
            raise Trouble('at is "end" or "start"' if words(text).strip() else "there is no text to write")
        if "docs-file-menu" in hints and "docs-insert-menu" not in hints:
            raise Trouble("this document is only there to be read")
        key, on = self.fits(window), dict(title=title_of(window), turned=page.turned(window.at["window_id"], window.tabs, window.doc), key=self.fits(window))
        before = self.whole(window)
        had = words(before.text).count(words(text))
        if self.loose and self.loose[:2] == (key, text) and had > self.loose[2]:      # typed a moment ago, and Google had not saved it yet
            self.loose = None
            return "It is in the document now."
        at, on["echo"] = self.focus(window), False
        self.hit(window, on, "ctrl+end" if atend else "ctrl+home", at)
        time.sleep(.1)
        deed = undo.note(self.host, "text", "the text in the document", undo.gone("I typed into the document. Ctrl+Z there takes it out."))
        self.loose = key, text, had
        for n, part in enumerate(parts):
            self.host.terppilot.check()
            if n or atend and before.lines:
                self.hit(window, on, "enter", at)
            self.type(window, on, part, at)
            if re.search(r"(?:^|\s)@\S", part):              # that can open a list of people, and enter would put the first of them in
                time.sleep(.3)
                self.hit(window, on, "escape", at)
        if not atend and before.lines:
            self.hit(window, on, "enter", at)
        after = self.whole(window, lambda paper: words(paper.text).count(words(text)) > had)
        if words(after.text).count(words(text)) <= had:
            raise Trouble("it was typed, but Google's copy of the document does not have it yet. Do not type it again; look at the document")
        self.loose, same = None, lambda lines: [x.translate(QUOTES) for x in lines]
        plain = all(ord(x) < 0x10000 and unicodedata.category(x) not in ("Mn", "Mc", "Me", "Cf") for x in text)      # of an emoji nobody knows how many presses it takes
        if deed and plain and same(after.lines) == same(before.lines + parts if atend else parts + before.lines):       # letter for letter, so it can be taken out letter for letter
            typed = len(text) + bool(before.lines)
            deed.back = lambda: self.unwrite(window, on, before.lines, after.lines, typed, atend)
        return f"Wrote it at the {where} of the document."

    @staticmethod
    def focus(window):
        """The cursor has to be in the text. The box that takes the letters is out of sight; one that can be seen is the title, a comment or a search."""
        x0, y0, x1, y1 = window.canvas or page.box_of(window.doc)
        window.tap((x0 + x1) // 2, (y0 + y1) // 2)              # also when it seems to be there: after a tab was closed, the keys can still go to the browser itself
        if not undo.until(lambda: window.steady().cursor() is None and window.typing(), 1) or not (at := window.doc.FindFirst(4, client().CreatePropertyCondition(page.FOCUS, True))):
            raise Trouble("the text does not take the cursor")
        return at

    @alone
    def unwrite(self, window, on, before, after, typed, atend):
        try:
            self.here(window, on["key"])
        except Trouble:
            raise undo.Left("That document is not showing any more, so the text stays.")
        self.kept.pop(window.at["window_id"], None)
        if self.whole(window).lines != after:
            raise undo.Left("The document was changed since, so I left it. Ctrl+Z there takes it back step by step.")
        at = self.focus(window)
        self.hit(window, on, "ctrl+end" if atend else "ctrl+home", at)
        time.sleep(.1)
        for _ in range(typed):                  # each one takes a letter, wherever the cursor is
            self.hit(window, on, "backspace" if atend else "delete", at)
        if self.whole(window, lambda paper: paper.lines == before).lines != before:
            raise Trouble("it is not as it was before. Ctrl+Z in the document goes back step by step")

    # ---- what every add-on has -----------------------------------------------------
    def quick(self, text, window):
        """"Put 45 in C7" needs no model."""
        if re.fullmatch(r"(?i)(?:please )?(?:(?:how many words (?:are )?in|count the words in) this (?:document|doc)|what(?:'s| is) the word count)[.?!]?", text.strip()):
            if hasattr(window, "tap") and (self.key(page.address(window.at["window_id"])) or ("", ""))[1] == "document":
                return dict(do="gdoc", count="words", more=True)
        m = PUT.fullmatch(text.strip())
        if not m or not hasattr(window, "tap") or (self.key(page.address(window.at["window_id"])) or ("", ""))[1] != "spreadsheets":
            return None
        return dict(do="gsheet", put=m["v"], at=m["at"].replace(" ", "").upper(), more=True)          # he may not be through: "C7" on its way to "C70"

    def told(self, step):
        return self.last

    def around(self):
        return ""
