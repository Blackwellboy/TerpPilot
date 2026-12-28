"""Rows that went into a form before a crash: the card says so, and never more or less than what is known. In a folder of its own, with a form in memory.

    python lab/rowbook_test.py
"""
from here import LAB, ROOT
import os, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB, os.path.join(ROOT, "src")]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


import bulk, privacy, rowbook, sent
from pilot import TerpPilot
new = lambda: Path(tempfile.mkdtemp(prefix="rowbook-"))
HEADS = ("Name", "Email")
ROWS = [(f"Person {i}", f"p{i}@secret.example") for i in range(1, 46)]


class Died(BaseException):
    """The PC goes off: nothing in the program gets to run after it."""


class Form:
    app = title = "Members"; blind, painted, text, options = False, None, "", {}
    def __init__(s, dies=0, mute=(), refuses=(), heads=HEADS, before=None): s.heads, s.now, s.saved, s.at, s.snapshot, s.dies, s.mute, s.refuses, s.said, s.before = heads, dict.fromkeys(heads, ""), [], dict(window_id=0), 0, dies, mute, refuses, "", before; s.read()
    def read(s): s.labels, s.rows = [s.said] if s.said else [], {i: dict(role="Edit", label=k, value=v) for i, (k, v) in enumerate(s.now.items(), 1)} | {9: dict(role="Button", label="Register", value=None)}; return s
    def call(s, what, element_token, value=None, **at):
        if what == "set_value": s.now[s.rows[int(element_token.split(":")[1])]["label"]] = value; return dict(ok=True, text="")
        if s.before: s.before()
        one = tuple(s.now.values())
        if one[0] in s.refuses: s.said = f"{one[0]} is invalid"; return dict(ok=True, text="")
        s.saved.append(one)
        if len(s.saved) == s.dies: raise Died
        if one[0] not in s.mute: s.now, s.said = dict.fromkeys(s.heads, ""), ""
        return dict(ok=True, text="")


def fill(data, rows, form=None, yes=True, heads=HEADS):
    """A new start of the program every time: nothing is known but what is on the disk."""
    form, asked, L = form or Form(heads=heads), [], object.__new__(TerpPilot)
    vars(L).update(guest=None, host=None, brain=Fake(knows=""), spoken="", order="", goal="", steps=[], warned=set(), out=["", ""], lately=[], waited=0, began=1, first=0, report="", draft=None, check=lambda: None)
    host = Fake(terppilot=L, hands=Fake(call=form.call), push=lambda **m: None, approve=lambda what, item="", many=(): (asked.append(list(many)), yes)[1], private=lambda: None, shown=0, addons={}, said="", system=None, data=data)
    try: said = bulk.Bulk(host).serve(dict(do="each", rows=[list(heads), *map(list, rows)], then=[9]), form)
    except Died: said = "died"
    except Exception as e: said = f"{type(e).__name__}: {e}"
    return form.saved, [" ".join(x for x in many if "earlier" in x) for many in asked], said


# ---- the whole way: a list, a crash, and the same list again
d = new(); r = fill(d, ROWS); check("nothing is known yet: the cards say nothing, and all go in", r[0] == ROWS and r[1] == ["", ""], r)
r = fill(d, ROWS); check("the same list again: the cards say it, and it still goes in, since that can be meant", r[0] == ROWS and r[1] == ["45 of all 45 rows went in earlier. 30 of these went in earlier.", "15 of these went in earlier."], r)
d = new(); r = fill(d, ROWS, Form(dies=41)); check("(it stops while row 41 is sent)", len(r[0]) == 41 and r[2] == "died", r)
r = fill(d, ROWS); check("after that: 40 went in, 1 may have, and which ones", r[1] == ["40 of all 45 rows went in earlier, 1 may have. 30 of these went in earlier.", "10 of these went in earlier (1 to 10), 1 may have (11)."] and r[0] == ROWS, r)
d = new(); fill(d, ROWS[:3], Form(dies=1)); r = fill(d, ROWS[:1], yes=False); check("a single one that nobody saw through", r[1] == ["This one may have gone in earlier: I did not see how it ended."] and r[0] == [], r)
seen, d = [], new(); fill(d, ROWS[:2], Form(before=lambda: seen.append([x[5] for x in rowbook.lines((d / rowbook.BOOK).read_bytes())])))
check("the first line is on the disk before the press, the second one after it", seen == [["start"], ["start", "sent", "start"]], seen)
d = new(); r = fill(d, ROWS[:4], Form(refuses=("Person 2",), mute=("Person 4",))); again = fill(d, ROWS[:4], yes=False)
check("a row the form refused did not go in, and one it did not react to may have", again[1] == ["2 of these went in earlier (1, 3), 1 may have (4)."], (r, again, [x[5] for x in rowbook.lines((d / rowbook.BOOK).read_bytes())]))
r = fill(d, ROWS[:4], yes=False, heads=("Name", "Phone")); check("a form with other fields is another one", r[1] == [""], r)

# ---- cut off after every single byte
d = new(); form, rows = rowbook.where(Fake(app="Members"), False, HEADS, "Save"), [rowbook.row(HEADS, x) for x in ROWS[:6]]
b, ends, raw = rowbook.Book(d, form), [], lambda: (d / rowbook.BOOK).read_bytes()
for n, x in enumerate(rows[:5]):
    p = b.start(x); start = len(raw()); b.end(p, rowbook.SENT if n != 2 else rowbook.UNKNOWN); ends.append((start, len(raw())))
whole, wrong = raw(), []
for n in range(len(whole) + 1):
    (d / rowbook.BOOK).write_bytes(whole[:n]); got = b.look(rows)
    want = ["sent" if n >= over - 1 and i != 2 else "may" if n >= start - 1 else "" for i, (start, over) in enumerate(ends)] + [""]        # - 1: the line is whole without its end of line
    b.end(b.start(rows[5]), rowbook.SENT)               # and it goes on after that
    if got != want or b.look(rows) != want[:5] + ["sent"]: wrong.append((n, got, want, b.look(rows)))
check(f"cut after each of its {len(whole)} bytes: what was sent is never new, what only began is only a may-have, and the next line is not lost", not wrong and ends, wrong[:2])
wrong = []
for n in range(len(whole)):
    (d / rowbook.BOOK).write_bytes(whole[:n] + bytes([whole[n] ^ 1]) + whole[n + 1:]); got = b.look(rows); hurt = next(i for i, (_, over) in enumerate(ends) if n < over)
    if any(x != ("may" if i == 2 else "sent") for i, x in enumerate(got[:5]) if i not in (hurt, hurt + 1)) or got[5]: wrong.append((n, got))
check("one damaged byte anywhere touches only the lines it is in", not wrong, wrong[:2])
(d / rowbook.BOOK).write_bytes(os.urandom(5000)); check("only rubbish in it: it says nothing", b.look(rows) == [""] * 6, b.look(rows))
(d / rowbook.BOOK).write_bytes(whole)

# ---- what is the same, and what is not
web = lambda url, fields=HEADS, button="Save": rowbook.where(Fake(url=url), True, fields, button)
one = web("https://x.example/new?event=12"); check("two forms do not mix", len({one, web("https://x.example/new?event=13"), web("https://y.example/new?event=12"), web("https://x.example/new?event=12", ("Name",)), web("https://x.example/new?event=12", button="Send"), web("https://x.example/new?event=12#/b")}) == 6)
check("and what changes at every visit does not make it another one", one == web("https://x.example/new/?utm_source=a&event=12&sessionid=8#top", HEADS[::-1], " save"))
check("the same rows in another form are new", rowbook.Book(d, one).look(rows) == [""] * 6 and b.look(rows)[0] == "sent")
check("an address that is none stops nothing", web("http://[x"))
check("a row that stands twice and went in once: one did, one is new", b.look([rows[0], rows[0]]) == ["sent", ""], b.look([rows[0], rows[0]]))
q = b.start(rows[2]); b.end(q, rowbook.SENT); check("one that may have, and then did", b.look(rows)[2] == "sent")
text = b"".join(p.read_bytes() for p in d.iterdir()).lower(); check("nothing of a row or a form stands in the files", not [w for w in (b"person", b"secret", b"example", b"members", b"email", b"save") if w in text], text[:300])
other = new(); (other / rowbook.BOOK).write_bytes(whole); rowbook.Book(other, form).start(rows[0]); check("with another key the same row looks different", rowbook.Book(other, form).look(rows) == ["may"] + [""] * 5)

at = lambda n, **more: rowbook.where(Fake(url=f"https://x.example/orders/{n}/edit"), True, HEADS, "Save", **more)
check("a form that gets a new number with every save is still that form, where numbers do not count", at(57, numbers=False) == at(58, numbers=False) and at(57) != at(58))

# ---- the same row twice, and the step once more
import rest
from collections import Counter
check("that is so for \"you do the rest\", and not for a list", rest.Filler.numbers is False and bulk.Bulk.numbers is True)
def twice():
    """The form breaks off after the first of two rows that are the same. In the same request the list comes once more."""
    L, form = object.__new__(TerpPilot), Form(); stop = [1]
    vars(L).update(guest=None, host=None, brain=Fake(knows=""), spoken="", order="", goal="", steps=[], warned=set(), out=["", ""], lately=[], waited=0, began=1, first=0, report="", draft=None, check=lambda: None)
    part = bulk.Bulk(Fake(terppilot=L, hands=Fake(call=form.call), push=lambda **m: None, approve=lambda *a, **k: True, private=lambda: None, shown=0, addons={}, said="", system=None, data=new()))
    real, part.enter = part.enter, lambda *a: real(*a) if not form.saved or not stop else (_ for _ in ()).throw(bulk.Trouble("the form is not there any more"))
    step = dict(do="each", rows=[list(HEADS), ["Coffee", "3.50"], ["Coffee", "3.50"], ["Train", "20"]], then=[9])
    try: part.serve(step, form)
    except Exception: pass
    first = len(form.saved); stop.clear(); part.serve(step, form); return first, Counter(form.saved)
r = twice(); check("two rows that are the same both go in, also when the list is given once more", r == (1, Counter({("Coffee", "3.50"): 2, ("Train", "20"): 1})), r)

# ---- files that cannot be used
d = new(); (d / rowbook.BOOK).mkdir(); r = fill(d, ROWS[:3]); check("a file that cannot be written: the work goes on, and nothing is claimed", r[0] == ROWS[:3] and r[1] == [""] and "all 3" in r[2], r)
d = new(); (d / rowbook.KEY).mkdir(); r = fill(d, ROWS[:3]); check("nor a key that cannot be", r[0] == ROWS[:3] and "all 3" in r[2] and not (d / rowbook.BOOK).exists(), r)
d = new(); (d / rowbook.KEY).write_bytes(b"short"); fill(d, ROWS[:2]); r = fill(d, ROWS[:2], yes=False); check("a damaged key is made anew", r[1] == ["2 of these went in earlier."], r)
d, here = new(), sent.BOOK.here; sent.BOOK.here = lambda *a: True; r = fill(d, ROWS[:2]); sent.BOOK.here = here; check("at a private window nothing is written", r[0] == ROWS[:2] and not list(d.iterdir()), list(d.iterdir()))

# ---- how it goes away
d, now, real = new(), time.time(), time.time; b = rowbook.Book(d, form)
for days, x in ((15, rows[0]), (13, rows[1]), (0, rows[2])): rowbook.time.time = lambda: now - days * 86400; b.end(b.start(x), rowbook.SENT)
rowbook.time.time = real; check("after two weeks a row is not told about any more", b.look(rows) == ["", "sent", "sent", "", "", ""], b.look(rows))
rowbook.tidy(d); check("and its lines are gone from the file", len(list(rowbook.lines((d / rowbook.BOOK).read_bytes()))) == 4)
rowbook.forget(d, now - 600); check("'forget the last ten minutes' takes the newest", b.look(rows) == ["", "sent", "", "", "", ""], b.look(rows))
rowbook.forget(d, 0); check("forgetting all of it leaves no file", not (d / rowbook.BOOK).exists())
check("'delete everything' takes both files", {n for n, _, goes in privacy.FILES if goes} >= {rowbook.BOOK, rowbook.KEY})
print(f"\n{good} passed, {bad} failed"); sys.exit(bad > 0)
