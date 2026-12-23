"""Nothing of his is lost: copying, moving and renaming, on scratch files only. No model, no windows, nothing in the Recycle Bin.

    python lab/carry_test.py
"""
from here import LAB, ROOT, SCRATCH
import hashlib
import os
import shutil
import sys
import tempfile
import types
from pathlib import Path

sys.path[:0] = [ROOT, LAB]
import system
from pc import Declined, Trouble

bad = 0


def print_of(path):
    """Every byte of a file, or of everything in a folder."""
    path = Path(path)
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return {str(p.relative_to(path)): p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.rglob("*"))} if path.exists() else None


def carrier(yes=True):
    s = system.System.__new__(system.System)
    s.asked, s.found, s.halt = [], [], False
    s.host, s.files = types.SimpleNamespace(approve=lambda what, item="": s.asked.append(what) or yes), types.SimpleNamespace(dirty=set())
    return s


def carried(s, a, b, move=False):
    try:
        s.carry(str(a), str(b), move)
        return "ok"
    except (Trouble, Declined) as e:
        return str(e)


def test(f):
    global bad
    with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
        d, recycled = Path(d), []
        real, system.recycle = system.recycle, lambda p: (recycled.append(p), shutil.rmtree(p) if os.path.isdir(p) else os.remove(p))       # a stand-in: his Recycle Bin is left alone
        try:
            ok = f(d, recycled)
        except Exception as e:
            ok = print("  ", repr(e)[:200])
        finally:
            system.recycle = real
    bad += not ok
    print("PASS" if ok else "FAIL", f.__name__.replace("_", " "))


def things(d):
    (d / "notes.txt").write_bytes(os.urandom(5000))
    (d / "Trip" / "photos").mkdir(parents=True)
    (d / "Trip" / "plan.txt").write_bytes(os.urandom(900))
    (d / "Trip" / "photos" / "one.jpg").write_bytes(os.urandom(3000))


def a_file_into_its_own_folder(d, recycled):
    things(d); f = d / "notes.txt"; was, s = print_of(f), carrier()
    one, two = carried(s, f, d / "notes.txt"), carried(s, f, d / "NOTES.txt")
    return one == two == "ok" and print_of(f) == was == print_of(d / "notes - Copy.txt") == print_of(d / "notes - Copy (2).txt") and not s.asked and not recycled


def a_folder_into_its_own_folder(d, recycled):
    things(d); (d / "v1.2").mkdir(); (d / "v1.2" / "a").write_text("x"); f = d / "Trip"; was, s = print_of(f), carrier()
    said = [carried(s, f, f), carried(s, f, f), carried(s, d / "v1.2", d / "v1.2")]
    return said == ["ok"] * 3 and print_of(f) == was == print_of(d / "Trip - Copy") == print_of(d / "Trip - Copy (2)") and (d / "v1.2 - Copy" / "a").exists() and not s.asked and not recycled


def a_folder_into_itself(d, recycled):
    things(d); f = d / "Trip"; was, s = print_of(f), carrier()
    said = [carried(s, f, f / "photos" / "Trip", m) for m in (False, True)]
    return all("into itself" in x for x in said) and print_of(f) == was and not s.asked


def out_of_a_folder_that_would_be_replaced(d, recycled):
    (d / "Trip" / "Trip").mkdir(parents=True); (d / "Trip" / "Trip" / "plan.txt").write_bytes(b"plan"); (d / "Trip" / "more.txt").write_bytes(b"more"); was, s = print_of(d), carrier()
    said = [carried(s, d / "Trip" / "Trip", d / "Trip", m) for m in (False, True)]
    return "ok" not in said and print_of(d) == was and not recycled and not s.asked


def a_copy_that_is_stopped_halfway(d, recycled):
    (d / "to").mkdir(); f = d / "big.bin"; f.write_bytes(os.urandom(20 << 20)); was, s = print_of(f), carrier()
    class Stopped(type(s)):
        reads = 0
        @property
        def halt(self): self.reads += 1; return self.reads > 1
        @halt.setter
        def halt(self, v): pass
    s.__class__ = Stopped
    said = [carried(s, f, d / "to" / "big.bin")]; s.reads = 0; said.append(carried(s, f, f))
    return all("stopped" in x for x in said) and print_of(f) == was and [p.name for p in d.rglob("*")] == ["big.bin", "to"]


def locked(path):
    """Held open by another program, with nobody else allowed in."""
    k = system.c.WinDLL("kernel32", use_last_error=True); k.CreateFileW.restype = system.w.HANDLE
    h = k.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
    return lambda: k.CloseHandle(system.w.HANDLE(h))


def a_locked_file(d, recycled):
    things(d); (d / "to").mkdir(); f = d / "notes.txt"; was, s = print_of(d), carrier(); free = locked(f)
    try:
        said = [carried(s, f, d / "to" / "notes.txt"), carried(s, f, f), carried(s, f, d / "other.txt", True)]
    finally:
        free()
    return "ok" not in said and print_of(d) == was


def a_folder_with_a_locked_file_in_it(d, recycled):
    things(d); (d / "to").mkdir(); was, s = print_of(d), carrier(); free = locked(d / "Trip" / "photos" / "one.jpg")
    try:
        said = [carried(s, d / "Trip", d / "to" / "Trip"), carried(s, d / "Trip", d / "Trip")]
    finally:
        free()
    return "ok" not in said and print_of(d) == was


def something_that_turns_up_in_the_last_moment(d, recycled):
    """It was not there when he was asked, so it is not ours to clean up."""
    things(d); (d / "to").mkdir(); s, was = carrier(), print_of(d / "notes.txt"); real = os.path.getsize
    def size(p): (d / "to" / "notes.txt").write_bytes(b"his"); (d / "to" / "Trip").mkdir(exist_ok=True); (d / "to" / "Trip" / "own").write_bytes(b"his"); return real(p)
    os.path.getsize = size
    try:
        said = [carried(s, d / "notes.txt", d / "to" / "notes.txt")]; shutil.rmtree(d / "to"); (d / "to").mkdir(); said.append(carried(s, d / "Trip", d / "to" / "Trip"))
    finally:
        os.path.getsize = real
    return "ok" not in said and (d / "to" / "notes.txt").read_bytes() == b"his" == (d / "to" / "Trip" / "own").read_bytes() and print_of(d / "notes.txt") == was


def only_upper_and_lower_case(d, recycled):
    things(d); s, was, tree = carrier(), print_of(d / "notes.txt"), print_of(d / "Trip")
    said = [carried(s, d / "notes.txt", d / "Notes.txt", True), carried(s, d / "Trip", d / "TRIP", True)]
    return said == ["ok"] * 2 and {"Notes.txt", "TRIP"} == set(os.listdir(d)) and print_of(d / "Notes.txt") == was and print_of(d / "TRIP") == tree and not s.asked


def ordinary_ones_still_work(d, recycled):
    things(d); (d / "to").mkdir(); s, was, tree = carrier(), print_of(d / "notes.txt"), print_of(d / "Trip")
    said = [carried(s, d / "notes.txt", d / "to" / "notes.txt"), carried(s, d / "Trip", d / "to" / "Trip"), carried(s, d / "notes.txt", d / "to" / "notes.txt"), carried(s, d / "notes.txt", d / "new.txt", True)]
    no = carried(carrier(False), d / "new.txt", d / "to" / "notes.txt")
    return said == ["ok"] * 4 and print_of(d / "to" / "notes.txt") == was == print_of(d / "new.txt") and print_of(d / "to" / "Trip") == tree == print_of(d / "Trip") and len(s.asked) == len(recycled) == 1 and "left both" in no and not (d / "notes.txt").exists()


TESTS = (a_file_into_its_own_folder, a_folder_into_its_own_folder, a_folder_into_itself, out_of_a_folder_that_would_be_replaced, a_copy_that_is_stopped_halfway, a_locked_file,
         a_folder_with_a_locked_file_in_it, something_that_turns_up_in_the_last_moment, only_upper_and_lower_case, ordinary_ones_still_work)
for t in TESTS:
    test(t)
print(f"{len(TESTS) - bad}/{len(TESTS)}")
sys.exit(bool(bad))
