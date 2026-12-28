"""tidy.py by itself: what it plans for a folder and how it names things. Files of its own in a temporary folder; no window, no model. What system.py does with it is in tidy_test.py.

    python lab/order_test.py
"""
import builtins, os, shutil, sys, tempfile, time, zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import system, tidy

OUT, good, OLD = Path(os.path.realpath(tempfile.mkdtemp(prefix="order-"))), [], time.time() - 9 * 86400
def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("ok   " if ok else "FAIL ", name, why, flush=True)
def put(name, data=b"x" * 100, when=OLD): p = OUT / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data); os.utime(p, (when, when)); return p
class Row:                          # one line of a folder. The day a file was made cannot be set everywhere, so here it is the day it was changed
    def __init__(s, e): t = e.stat(); s.name, s.path, s.is_dir, s.is_file, s.is_symlink = e.name, e.path, e.is_dir, e.is_file, e.is_symlink; s.stat = lambda **k: Fake(st_file_attributes=0, st_size=t.st_size, st_mtime=t.st_mtime, st_ctime=t.st_mtime)
def plan(folder, **more):
    real, away = os.scandir, tidy.away; os.scandir, tidy.away = lambda d: [Row(e) for e in real(d)], lambda p: False
    try: return tidy.plan(str(OUT / folder), system.KINDS, **more)
    finally: os.scandir, tidy.away = real, away


def unreadable():
    for n in ("bill.pdf", "bill (1).pdf", "cat.png", "cat (1).png"): put("mess/" + n)
    real = builtins.open
    def shut(path, *a, **k):
        if str(path).endswith("bill (1).pdf"): raise PermissionError(13, "in use", str(path))
        return real(path, *a, **k)
    builtins.open = shut
    try: moves, out = plan("mess")
    finally: builtins.open = real
    return {os.path.basename(a) for a, _ in moves} == {"bill.pdf", "bill (1).pdf", "cat.png"} and [os.path.basename(p) for p, _ in out] == ["cat (1).png"]
check("one file that nobody can read does not stop the whole folder, and is not called a copy", unreadable)


def before_1970():
    grandma, cat = put("old/grandma.jpg", when=-149_000_000), put("old/cat.jpg", when=1_720_000_000); real = time.localtime
    def windows(t=None):            # as Windows answers
        if t is not None and t < -43200: raise OSError(22, "Invalid argument")
        return real(t)
    time.localtime = windows
    try: moves, names = plan("old", by="month", photos=True)[0], tidy.names([str(grandma), str(cat)], "{date} {name}")
    finally: time.localtime = real
    return sorted(os.path.basename(os.path.dirname(b)) for _, b in moves) == ["1965-04", "2024-07"] and os.path.basename(names[0][1]) in ("1965-04-11 grandma.jpg", "1965-04-12 grandma.jpg", "1965-04-13 grandma.jpg")
check("a scanned photo with a date before 1970: sorted by month and renamed like the others", before_1970)


def namesakes():
    """scan.pdf from two folders into a third: the second must not take the place of the first."""
    one, two, other, to = put("twins/a/scan.pdf", b"one"), put("twins/b/Scan.pdf", b"two"), put("twins/b/other.pdf"), OUT / "twins/to"; to.mkdir()
    asked, seen = [], []; s = system.System.__new__(system.System); s.fresh, s.newer, s.home, s.kept, s.halt = 0, lambda: None, None, dict(done=[]), False
    s.host = Fake(said="move them to my documents", order="move them to my documents", approve=lambda what, item="": asked.append(what) or True); s.files = Fake(dirty=set(), places=dict(documents=[to]), where=lambda name: [to])
    s.save, real, system.recycle = lambda: None, system.recycle, lambda *p, **k: seen.append(p)           # nothing of this may ever reach his bin
    try:
        for how in ("move", "copy"):
            s.found = s.every = [str(one), str(other), str(two)]
            try: s.do_file(dict(n="all", how=how, to="documents"), None)
            except system.Trouble as e: seen.append(str(e))
        s.found = s.every = [str(one), str(other)]; s.do_file(dict(n="all", how="move", to="documents"), None)
        street = [str(put("twins/a/Straße.pdf")), str(put("twins/b/Strasse.pdf"))]; s.found = s.every = street; s.do_file(dict(n="all", how="copy", to="documents"), None)        # for Windows these are two names
    finally: system.recycle = real
    return len(seen) == 2 and all("2 of them are called scan.pdf" in x for x in seen) and not asked and two.read_bytes() == b"two" and sorted(os.listdir(to)) == ["Strasse.pdf", "Straße.pdf", "other.pdf", "scan.pdf"] and (to / "scan.pdf").read_bytes() == b"one"
check("two files of the same name for one folder: said before anything moves, and neither takes the place of the other", namesakes)


def edited():
    p = put("packs/draft/notes.txt", b"one")
    with zipfile.ZipFile(OUT / "packs/draft.zip", "w") as z: z.writestr("draft/notes.txt", b"one")
    os.utime(OUT / "packs/draft.zip", (OLD, OLD)); same = plan("packs")[1]; p.write_bytes(b"two")
    return len(same) == 1 and not plan("packs")[1]
check("the same number of letters after an edit: the zip still has the only original", edited)


def dotted():
    with zipfile.ZipFile(OUT / "release-1.2.zip", "w") as z: z.writestr("a.txt", "a")
    return [os.path.basename(tidy.unzip(str(OUT / "release-1.2.zip"))[0]) for _ in range(2)] == ["release-1.2", "release-1.2 (2)"]
check("a zip with a dot in its name, unpacked a second time: the number comes behind the whole name", dotted)


def one_of_them():
    """What he hears when it was a single one: no "1 files"."""
    import media, obs, workers
    with zipfile.ZipFile(OUT / "single.zip", "w") as z: z.writestr("a.txt", "a")
    s = system.System.__new__(system.System); s.found, s.fresh, s.files, s.newer = [str(OUT / "single.zip")], 0, Fake(dirty=set()), lambda: None
    zipped = s.do_file(dict(how="unzip"), None)
    m = media.Media.__new__(media.Media); m.swap = lambda *a: None; m.keep = lambda: None; m.kept = dict(renames=[[(str(OUT / "old.mp4"), str(put("new.mp4")))], [(str(OUT / "old.mp4"), str(put("new.mp4"))), (str(OUT / "b.mp4"), str(OUT / "not there.mp4"))]])
    named = [m.do_undo({}, None) for _ in range(2)]
    seen = []; o = obs.Obs.__new__(obs.Obs); o.key, o.wire, o.scenes, o.host = lambda: (4455, ""), lambda: None, lambda w: (["Scene"], "Scene"), Fake(push=lambda **d: seen.append(d["say"])); o.clicked(dict(do="look"))
    agent = workers.Worker.words(Fake(), "mcp__pc__move", dict(moves=[["a", "b"]]))
    got = [zipped, *named, *seen, agent]; print("    ", got)
    return got == ["Unpacked 1 file into single.", "One file has its old name back; 1 is gone", "One file has its old name back", "Connected. 1 scene", "Moving 1 file"]
check("one file, one scene, one name: told as one", one_of_them)

def only_in_the_cloud():
    """OneDrive has "freed up space" on his desktop: those files are sorted like the others, and put back, without being fetched."""
    import ctypes
    folder = OUT / "Desktop"; far = [put("Desktop/IMG_20240712.jpg"), put("Desktop/plan.pdf")]; put("Desktop/here.txt"); real, limits = os.scandir, tidy.off_limits
    s = system.System.__new__(system.System); s.home, s.kept, s.found, s.every, s.halt, s.host = None, dict(done=[]), [], [], False, Fake(said="tidy my desktop", approve=lambda *a: True)
    s.files, s.save = Fake(dirty=set(), places=dict(desktop=[folder]), where=lambda name: [folder]), lambda: None
    def cloud(p, how): ctypes.windll.kernel32.SetFileAttributesW(str(p), how)
    for p in far: cloud(p, 0x1000)
    os.scandir, tidy.off_limits = lambda d: [Row(e) for e in real(d)] if Path(d) == folder else real(d), lambda *a: None         # check.py puts this folder inside the project, and a project is not tidied
    try: said = s.do_tidy({"in": "desktop"}, None)
    finally: os.scandir, tidy.off_limits = real, limits
    if "stayed" in said: return print("     it said:", said)
    sorted_ = sorted(str(p.relative_to(folder)) for p in folder.rglob("*.*")); back = s.do_put_back({}, None)
    def later(change):              # what happens to one of them while the question stands there
        p = put("Desktop/late.pdf", b"one"); cloud(p, 0x1000); os.utime(p, (OLD, OLD)); before = tidy.file_mark(p, far=True), tidy.file_mark(p, far=True); time.sleep(.02); change(p)
        return before[0] and before[0] == before[1] != tidy.file_mark(p, far=True)
    def swapped(p): p.unlink(); put("Desktop/late.pdf", b"two"); cloud(p, 0x1000)
    def inside(p): put("Desktop/late.pdf", b"two"); cloud(p, 0x1000)               # the same file, size and date, and other words in it
    if not (later(swapped) and later(inside) and later(lambda p: cloud(p, 0x80))): return print("     a change was not seen")
    return "3 files sorted" in said and sorted_ == ["Documents\\here.txt", "Documents\\plan.pdf", "Pictures\\IMG_20240712.jpg"] and back == "Put back 3 files." and all(p.exists() for p in far) and not any(map(tidy.file_mark, far))
check("files that are only in the cloud are sorted after his yes, and nothing of them goes to the bin", only_in_the_cloud)

def suffix_reserved():
    """A suggested copy name is not allowed to take another selection's exact name."""
    to = OUT / "suffix/to"
    first, second = put("suffix/to/scan.pdf", b"first"), put("suffix/b/Scan (2).pdf", b"second")
    asked, recycled = [], []
    s = system.System.__new__(system.System)
    s.fresh, s.home, s.kept, s.halt, s.save = 0, None, dict(done=[]), False, lambda: None
    s.host = Fake(said="copy them to documents", order="copy them to documents", approve=lambda *a: asked.append(a) or False)
    s.files = Fake(dirty=set(), places=dict(documents=[to]), where=lambda name: [to])
    s.found = s.every = [str(first), str(second)]
    original, system.recycle = system.recycle, lambda *p, **k: recycled.append(p)
    try:
        s.do_file(dict(n=[1, 2, 2], how="copy", to="documents"), None)
    finally:
        system.recycle = original
    return not asked and not recycled and first.read_bytes() == (to / "scan (3).pdf").read_bytes() == b"first" and second.read_bytes() == (to / second.name).read_bytes() == b"second"
check("a repeated selection transfers once and the generated name leaves explicit names free", suffix_reserved)


def sorted_namesake():
    """Another file in the sorted location must stay there. The original can still be put back later."""
    import json
    folder = OUT / "sorted"
    a = put("sorted/report.pdf", b"first")
    s = system.System.__new__(system.System)
    s.home, s.kept, s.found, s.every, s.halt, s.save = None, dict(done=[]), [], [], False, lambda: None
    s.host = Fake(said="tidy my documents", approve=lambda *a: True)
    s.files = Fake(dirty=set(), places=dict(documents=[folder]), where=lambda name: [folder])
    real, limits = os.scandir, tidy.off_limits
    os.scandir, tidy.off_limits = lambda d: [Row(e) for e in real(d)] if Path(d) == folder else real(d), lambda *a: None
    try:
        s.do_tidy({"in": "documents", "bin": False}, None)
    finally:
        os.scandir, tidy.off_limits = real, limits
    s.kept = json.loads(json.dumps(s.kept))
    b, parked = folder / "Documents/report.pdf", folder / "original.pdf"
    b.rename(parked)
    put("sorted/Documents/report.pdf", b"other")
    try:
        s.do_put_back({}, None)
    except system.Trouble:
        pass
    if a.exists() or not b.exists() or b.read_bytes() != b"other":
        return False
    b.rename(folder / "other.pdf")
    parked.rename(b)
    return s.do_put_back({}, None) == "Put back 1 file." and a.read_bytes() == b"first"
check("undo after sorting ignores the namesake and still knows the original on retry", sorted_namesake)

shutil.rmtree(OUT, True); print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
