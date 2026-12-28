"""Which rows went into which form, for when a list was cut off in the middle: "40 of these went in earlier, 1 may have".

One line stands on the disk before the button that saves a row is pressed, and one after it with what came of it. If the PC or the program stops in between, the first line is there
alone, and nobody knows: that row "may have" gone in. This only informs, on the card that he answers anyway. No row is ever left out because of it, since a second time can be meant.

What is in a row never stands here: only HMACs of the form and of the row, made with a random key of this PC, and the time. Who has the key as well can still try out whether a row
he guesses is in it, so both files go with "delete everything you have on me". Nothing in here may stop the work: a file that cannot be read or written is one that says nothing.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import zlib
from collections import Counter
from contextlib import suppress
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pc
from pc import Trouble

BOOK, KEY, DAYS = "rows.log", "rows.key", 14
SENT, REFUSED, UNKNOWN = "sent", "refused", "unknown"
LINE = re.compile(r"([0-9a-f]{16}) ([0-9a-f]{32}) ([0-9a-f]{32}) (\d{1,12}) (start|sent|refused|unknown) ([0-9a-f]{8})")       # which press, form, row, time, what, and a sum over it all: half a line is none
PASSING = re.compile(r"(?i)utm_\w+|[gf]bclid|\w*(?:session|token|nonce|csrf)\w*|sid|_|ts?|time(?:stamp)?")         # these are other ones at every visit
lock = threading.Lock()
flat = lambda text: " ".join(str(text or "").split()).casefold()


def where(window, web, fields, button, numbers=True):
    """What tells one form from another: the page or the program, its fields and its button. Not the title of a program, which often says what was typed last.
    numbers: do those in the address count? Not for a form that gets a new one with every save, such as /orders/57/edit."""
    if web:
        try:
            u = urlsplit(window.url)
        except ValueError:                      # an address that is none
            return json.dumps([window.url, sorted(map(flat, fields)), flat(button)])
        path = u.path.rstrip("/")
        site = [u.netloc.casefold(), path if numbers else re.sub(r"\d+", "0", path), sorted(x for x in parse_qsl(u.query, True) if not PASSING.fullmatch(x[0])), u.fragment if "/" in u.fragment else ""]       # "#/orders/new" is a page of its own, "#top" is not
    else:
        site = [flat(getattr(window, "app", ""))]
    return json.dumps([site, sorted(map(flat, fields)), flat(button)])


def row(fields, cells):
    """One row, whatever order its columns have."""
    return json.dumps(sorted((flat(f), flat(c)) for f, c in zip(fields, cells)))


def lines(raw):
    """What can be trusted of the file, oldest first. Half a line at the end, or a damaged one in the middle, is left out, and the others still count."""
    for x in (raw or b"").decode("ascii", "replace").split("\n"):
        if (m := LINE.fullmatch(x)) and f"{zlib.crc32(x[:-9].encode()):08x}" == m[6]:
            yield x, m[1], m[2], m[3], int(m[4]), m[5]


def fresh(at, now):
    """Also gone: what is far in the future, from a clock that was wrong. It would never go."""
    return abs(now - at) < DAYS * 86400


def cut(data, stays):
    """Only the lines whose time may stay. Trouble if the file is held."""
    path = Path(data) / BOOK
    with lock:
        raw = pc.bytes_of(path)
        if not raw:
            return
        left = "".join(x + "\n" for x, _, _, _, at, _ in lines(raw) if stays(at))
        if not left:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                raise Trouble(f"{path.name} cannot be written")
        elif left.encode() != raw:
            pc.keep(path, left.encode())          # as bytes: as text Windows would end the lines its own way, and then none of them counts any more


def tidy(data):
    now = time.time()
    with suppress(Trouble, OSError):            # there is a next time
        cut(data, lambda at: fresh(at, now))


def forget(data, since):
    cut(data, lambda at: at < int(since))       # to the second, so rather one line too many


class Book:
    """The rows of one form. form: from where()."""

    def __init__(self, data, form):
        self.data, self.form = Path(data), form

    def key(self, make=False):
        """The key of this PC. A damaged one is as good as none: what was written with it says nothing any more. One that is held right now is Trouble, and stays."""
        path = self.data / KEY
        key = pc.bytes_of(path)
        if (key is None or len(key) != 32) and make:
            pc.keep(path, key := secrets.token_bytes(32))
        return key if key and len(key) == 32 else None

    @staticmethod
    def mark(key, *what):
        return hmac.new(key, json.dumps(what).encode(), hashlib.sha256).hexdigest()[:32]

    def open(self):
        for left in range(4, -1, -1):
            try:
                return open(self.data / BOOK, "ab+")
            except PermissionError:             # a virus scanner is looking at it
                if not left:
                    raise
                time.sleep(.03)

    def write(self, press, row, what, make=False):
        """One line, on the disk when this comes back. False if it could not be written."""
        try:
            with lock:
                key = self.key(make)
                if key is None:
                    return False
                x = f"{press} {self.mark(key, 'form', self.form)} {self.mark(key, 'row', self.form, row)} {int(time.time())} {what}"
                with self.open() as f:
                    if end := f.seek(0, os.SEEK_END):
                        f.seek(end - 1)
                        x = "\n" * (f.read(1) != b"\n") + x          # after half a line, a new one: else this one would be lost with it
                    f.write(f"{x} {zlib.crc32(x.strip().encode()):08x}\n".encode())
                    f.flush()
                    os.fsync(f.fileno())
            return True
        except (OSError, Trouble):
            return False

    def start(self, row):
        """Right before the press. Gives what end() needs, or nothing if it could not be written."""
        press = secrets.token_hex(8)
        return (press, row) if self.write(press, row, "start", True) else None

    def end(self, press, what):
        """What came of it. Without this line it stays a "may have"."""
        if press:
            self.write(*press, what)

    def look(self, rows):
        """How it is with each of these rows: "sent", "may", or "" for one that is not known. A row that stands twice in the list and went in once is one that did and one that is new."""
        try:
            with lock:
                key, raw = self.key(), pc.bytes_of(self.data / BOOK)
        except (OSError, Trouble):
            key = None
        if key is None:
            return [""] * len(rows)
        form, now, presses = self.mark(key, "form", self.form), time.time(), {}
        for _, press, of, which, at, what in lines(raw):
            if of == form and fresh(at, now) and presses.get(press, ("", ""))[1] != SENT:
                presses[press] = which, what
        count = {SENT: Counter(w for w, what in presses.values() if what == SENT), "may": Counter(w for w, what in presses.values() if what in ("start", UNKNOWN))}
        out = []
        for r in rows:
            which = self.mark(key, "row", self.form, r)
            out.append(next((k for k in (SENT, "may") if count[k][which] > 0), ""))
            if out[-1]:
                count[out[-1]][which] -= 1
        return out


def ranges(numbers):
    """1 to 10, 12"""
    out = []
    for n in numbers:
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in out)


def told(known, of=0):
    """The line for the card about the rows on it, numbered as they are there. of: how many the whole list has, when this is about all of it. Nothing if none of them is known."""
    sent, may = ([n for n, x in enumerate(known, 1) if x == k] for k in (SENT, "may"))
    if not sent and not may:
        return ""
    some = lambda hits: "" if of or len(hits) == len(known) else f" ({ranges(hits)})"
    among = f"of all {of} rows" if of else "of these" if len(known) > 1 else ""
    if not among:
        return "This one went in earlier." if sent else "This one may have gone in earlier: I did not see how it ended."
    if not sent:
        return f"{len(may)} {among} may have gone in earlier{some(may)}: I did not see how it ended."
    return f"{len(sent)} {among} went in earlier{some(sent)}" + (f", {len(may)} may have{some(may)}" if may else "") + "."
