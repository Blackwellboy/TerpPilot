"""The history that browsers keep on this PC. Nothing here writes to it, or opens the browser's own file as a database.

A browser holds that file while it runs, and its newest visits may still lie in a second file beside it. So both are copied, the copy is read,
and it is deleted at once. A private window leaves nothing in there."""
import os
import re
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

CHROME, FIREFOX = 11644473600, 0                # seconds from the browser's year nought to 1970. Both count in millionths
KINDS = (("Chrome", "LOCALAPPDATA", "Google/Chrome/User Data", "History"), ("Edge", "LOCALAPPDATA", "Microsoft/Edge/User Data", "History"),
         ("Brave", "LOCALAPPDATA", "BraveSoftware/Brave-Browser/User Data", "History"), ("Firefox", "APPDATA", "Mozilla/Firefox/Profiles", "places.sqlite"))
# "hidden" are frames inside a page and stops on the way to one
ASK = {"History": "select u.url, u.title, max(v.visit_time) from visits v join urls u on u.id = v.url where v.visit_time >= ? and v.visit_time < ? and not u.hidden group by u.id",
       "places.sqlite": "select p.url, p.title, max(v.visit_date) from moz_historyvisits v join moz_places p on p.id = v.place_id where v.visit_date >= ? and v.visit_date < ? and not p.hidden group by p.id"}
COPY = "look-"


def files():
    """(browser, its history), one for every profile."""
    out = []
    for name, base, place, file in KINDS:
        root = Path(os.environ.get(base) or "-") / place
        out += [(name, p) for p in sorted(root.glob(f"*/{file}")) if file != "History" or re.fullmatch(r"Default|Profile \d+", p.parent.name)]
    return out


def sweep(room):
    """Copies that a crash left behind go. Gives whether none is left."""
    for _ in range(20):
        left = list(room.glob(COPY + "*"))
        for p in left:
            shutil.rmtree(p, True)
        if not any(p.exists() for p in left):
            return True
        time.sleep(.1)                          # a virus scanner may be looking at it
    return False


def stamp(path):
    out = []
    for end in ("", "-wal", "-journal"):
        try:
            s = path.with_name(path.name + end).stat()
            out.append((end, s.st_size, s.st_mtime_ns))
        except FileNotFoundError:
            pass
    return out


def copied(path, room):
    """A copy of all that belongs together, taken again when the browser wrote meanwhile."""
    for n in range(4):
        to, was = room / str(n), stamp(path)
        to.mkdir()
        try:
            for end, *_ in was:
                shutil.copyfile(path.with_name(path.name + end), to / (path.name + end))
        except FileNotFoundError:
            continue                            # the second file went away just now
        if stamp(path) == was:
            return to / path.name
        time.sleep(.1)
    raise OSError("it is being written to all the time")


def visits(path, room, since, until):
    """[(address, title, when)] of the pages somebody was on between the two times, each once, with its last visit then."""
    if not sweep(room):
        raise RuntimeError(f"I could not delete my copy of the history in {room.name}, so I look no further")
    zero, tmp = CHROME if path.name == "History" else FIREFOX, Path(tempfile.mkdtemp(prefix=COPY, dir=room))
    try:
        with closing(sqlite3.connect(copied(path, tmp), timeout=1)) as db:
            db.text_factory = lambda raw: raw.decode("utf-8", "replace")
            return [(url or "", title or "", at / 1e6 - zero) for url, title, at in db.execute(ASK[path.name], [int((t + zero) * 1e6) for t in (since, until)])]
    finally:
        if not sweep(room):
            raise RuntimeError(f"I could not delete my copy of the history in {room.name}. Delete the folder whose name begins with {COPY}")
