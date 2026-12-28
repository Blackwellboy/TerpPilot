"""system.py and tidy.py on PCs that are set up differently: a laptop's own screen, no microphone, two sound outputs, folders on another drive or a server, Windows in German, files that are in use.

    python lab/everypc_test.py          stand-ins for the hardware, files only in a folder of its own. Opens nothing, changes nothing on this PC
"""
from here import LAB, ROOT, SCRATCH
import contextlib, errno, os, queue, shutil, stat, sys, tempfile, threading, time, zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, pc, system, tidy, undo
page.client = lambda: None              # COM is not needed for what is a stand-in here
good = []


def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, why, "" if ok or why else repr(ok)[:300], flush=True)


def said(f):
    """What it says when it cannot do it."""
    try: f()
    except pc.Trouble as e: return str(e)
    return "it did not refuse"


@contextlib.contextmanager
def instead(*many):
    """(where, name, stand-in), and everything as it was afterwards."""
    was = [(a, n, a.__dict__.get(n, instead)) for a, n, _ in many]
    for a, n, x in many: setattr(a, n, x)
    try: yield
    finally:
        for a, n, x in was: delattr(a, n) if x is instead else setattr(a, n, x)


class Host:
    said, hands = "", None
    def __init__(s): s.asked, s.terppilot = [], Fake(past=undo.Past())
    def approve(s, what, item=""): s.asked.append(what); return True


HOME = Path(tempfile.mkdtemp(prefix="everypc-")); A, B = HOME / "one", HOME / "two"; A.mkdir(); B.mkdir()
def mine(**more):
    """The part itself, without its threads."""
    s = object.__new__(system.System)
    s.store_lock = threading.RLock()
    s.__dict__.update(dict(host=Host(), clip=Fake(image=lambda im: None), sound=system.Sound(), files=Fake(dirty=set(), places=dict(screenshots=[HOME / "shots"])), halt=False, found=[], every=[], fresh=0, layouts=[], kept=dict(layouts={}, done=[]), home=None), **more)
    return s


# ---- the screen of a laptop ----------------------------------------------------
import win32com.client
class Panel:
    """What Windows tells of the built-in screen, and how it is set there."""
    def __init__(s, now=40, levels=range(101)): s.now, s.levels = now, list(levels)
    def ExecQuery(s, sql):
        return [Fake(CurrentBrightness=s.now, Level=tuple(s.levels), Levels=len(s.levels), InstanceName="P1")] if "Methods" not in sql else [Fake(InstanceName="P1", Methods_=Fake(Item=lambda n: Fake(InParameters=Fake(SpawnInstance_=s.blank))), ExecMethod_=s.set)]
    def blank(s):
        them = dict(Timeout=Fake(Value=None), Brightness=Fake(Value=None)); return Fake(Properties_=Fake(Item=them.__getitem__), them=them)
    def set(s, name, given): v = given.them["Brightness"].Value; s.now = v if name == "WmiSetBrightness" and v in s.levels and given.them["Timeout"].Value == 0 else s.now
def bright(panel, to, **more):
    def ask(where):
        if panel is None: raise OSError("not supported")           # as on a PC without such a screen
        return panel
    s = mine(**more)
    with instead((win32com.client, "GetObject", ask), (pc, "screens", lambda: [])): return s.do_brightness(dict(to=to), None)
p = Panel(); check("a laptop's own screen gets the brightness he says", lambda: bright(p, "70") is None and p.now == 70)
check("  and tells how bright it is", lambda: bright(p, "") == "Your screens are at 70 percent.")
p0 = Panel(); check("  zero is a brightness and no question", lambda: bright(p0, 0) is None and p0.now == 0)
p2 = Panel(40, range(0, 101, 10)); check("  one with only eleven steps takes the nearest, and that counts as done", lambda: bright(p2, "57") is None and p2.now == 60)
check("no such screen: he hears why, as before", lambda: "DDC/CI" in said(lambda: bright(None, "50")) and "laptop" in said(lambda: bright(None, "50")))
s = mine(); looks = iter([[(50, 100, lambda v: None)]]); s.lamps = lambda: next(looks, [])
check("a screen that does not answer afterwards has not taken it", lambda: "did not take" in said(lambda: s.do_brightness(dict(to="80"), None)))

# ---- the size and speed of a screen, and one that is not there -----------------
class Shows:
    """What Windows lists for the screens, and which of them was set."""
    HOW = system.Display.HOW
    def __init__(s, now, *speeds): s.now, s.every, s.which = (3840, 2160, now), {(3840, 2160, x) for x in (now, *speeds)} | {(1280, 720, 60)}, set()
    def name(s, h): return h
    def modes(s, h): return s.now, s.every
    def set(s, h, m, keep=True): s.now = m; s.which.add(h); return True
at = lambda x, wide=3840, high=2160: Fake(left=x, top=0, right=x + wide, bottom=high)
ONE, TWO = [(1, at(0), at(0), True)], [(1, at(0), at(0), True), (2, at(3840), at(3840), False)]
def display(d, to, screens=ONE, window=None, **more):
    """The screens that were set, or what it said instead."""
    with instead((pc, "screens", lambda: screens), (pc, "screen_of", lambda id: 2)):
        try: return mine(display=d).do_display(dict(to=to, **more), window) or d.which
        except pc.Trouble as e: return str(e)
def speed(to, *offered, now=120): d = Shows(now, *offered); r = display(d, to); return d.now[2] if d.which else r
for name in ("second", "other", "left", 2, "over there", "my other ultrawide", "my second portrait display", "second ultrawide monitor", "monitor 7", 7, "the 7th", "the seventh screen", "the left vertical one"): check(f"one screen left, and he means the {name}: that one stays as it is", lambda: display(Shows(60, 144), "144 hz", screen=name) == "there is only one screen")
for name in ("main", "this", "first", 1, "my monitor", "ultrawide", "", "my 4k monitor", "my 27 inch monitor", "the 144 hz display", "my main ultrawide", "the big one", "Dell U2720Q", "both screens"): check(f"  but {name!r} can be the only one", lambda: display(Shows(60, 144), "144 hz", screen=name) == {1})
check("  and with two of them the second is the second", lambda: display(Shows(60, 144), "144 hz", TWO, screen="second") == {2} and display(Shows(60, 144), "144 hz", TWO) == {1})
check("no screen at all, or the window's has just gone: he hears that", lambda: "connected" in display(Shows(60, 144), "144 hz", []) and "connected" in display(Shows(60, 144), "144 hz", window=Fake(at=dict(window_id=5))))
check("59.94 Hz is not 94", lambda: [speed(x, 59, 60, 94) for x in ("59.94 hz", "59,94 Hz", "59.94hertz", "4k at 59.94 hz")] == [59] * 4 and speed("59.94 hz", 60, 94) == 60)
check("  nor is 60.00 what it was before", lambda: [speed(x, 60) for x in ("60.00 hz", "4k 60.0 hz", "60 hz")] == [60] * 3 and speed("120.00 hz", 60) == "It is like that already.")
check("  143.98 is 144 where that is listed, else 143", lambda: speed("143.98 hz", 98, 143, 144) == 144 and speed("143.98 hz", 98, 143) == 143 and speed("119.88 hz", 88, 119) == 119 and speed("23.976 hz", 23, 24, 76) == 23)
check("  and none near it is still none", lambda: "60 and 120 hertz" in speed("75.5 hz", 60) and speed("1280 x 720,60hz") == 60)
for absent in ("another monitor", "monitor seven", "screen number ten", "the eleventh screen", "screen 0", 0):
    check(f"  {absent!r} cannot select the only screen", lambda: display(Shows(60, 144), "144 hz", screen=absent) == "there is only one screen")
check("  zero is not a request to switch screens", lambda: "do not know which screen" in display(Shows(60, 144), "144 hz", TWO, screen=0))
check("  a fractional rate never selects just the digits after the point", lambda: all(speed(x, 94) == "at that size this screen can do 94 and 120 hertz" for x in ("9.94 Hz", "1000.94 Hz", "5,94 Hz")))
check("  the full rate can also be offered", lambda: speed("1000.94 Hz", 94, 1000) == 1000)

# ---- sleep ---------------------------------------------------------------------
def sleeps(s3=0, s1=0, connected=0, tells=1):
    """What happens on a PC that can do this much: (the answer, what was done)."""
    did, real = [], system.c.WinDLL
    def able(at):
        if tells: at = system.c.cast(at, system.c.POINTER(system.c.c_ubyte)); at[3], at[5], at[20] = s1, s3, connected
        return tells
    lib = Fake(GetPwrCapabilities=able, SetSuspendState=lambda *a: did.append("suspend"))
    timer = lambda wait, f, args=(): Fake(start=lambda: f(*args))
    power = system.Power(); power.dark = lambda: did.append("screen off") or True
    with instead((system.c, "WinDLL", lambda n, *a, **k: lib if n == "powrprof" else real(n, *a, **k)), (system.threading, "Timer", timer)): return bool(power.sleep()), did
check("a PC with the old kind of sleep is put to sleep", lambda: sleeps(s3=1) == (True, ["suspend"]))
check("a newer laptop only knows standby, which begins when its screen goes off", lambda: sleeps(connected=1) == (True, ["screen off"]))
check("one that cannot sleep at all: that is said, and not that it goes to sleep", lambda: "cannot sleep" in said(sleeps))
check("Windows does not tell what it can: tried all the same", lambda: sleeps(tells=0) == (True, ["suspend"]))

# ---- files between drives, and files in use --------------------------------------
def other_drive(a, b): raise OSError(errno.EXDEV, "The system cannot move the file to a different disk drive")
def carried(a, b, **more):
    did = []; s = mine(**more); a.write_bytes(b"x" * 500)
    with instead((system.os, "rename", other_drive)): s.carry(str(a), str(b), True, did)
    return did
check("Documents is a link to another drive: a file is moved there all the same", lambda: carried(A / "lease.pdf", B / "lease.pdf") == [["move", str(A / "lease.pdf"), str(B / "lease.pdf")]] and (B / "lease.pdf").stat().st_size == 500 and not (A / "lease.pdf").exists())
def held():
    """It could be copied and not taken away: another program has it open."""
    a, b = A / "held.pdf", B / "held.pdf"
    a.write_bytes(b"x" * 500)
    with system.copy_handle(str(a)) as h:
        assert h
        return said(lambda: carried(a, b)), a.exists(), b.exists()
check("the old one is open in another program: he hears that there are two now", lambda: (lambda t, a, b: "still there" in t and "copied" in t and a and b)(*held()))
def shielded():
    """Write-protected, as files from a CD or a camera are: Windows refuses to delete them, and renames them without a word."""
    a, b = A / "shield.jpg", B / "shield.jpg"
    a.write_bytes(b"x" * 500)
    os.chmod(a, stat.S_IREAD)
    with instead((system.os, "rename", other_drive)): mine().carry(str(a), str(b), True, [])
    return b.exists() and not a.exists() and not os.stat(b).st_mode & stat.S_IWRITE
check("a write-protected file moves to another drive too, and stays write-protected", shielded)

def gone_home(why="held", readonly=False, by="book"):
    """A file that went to another drive goes back, and it can be copied but not taken away there. Gives (is the first one there, is the one at home, was it a refusal, may it still be written to)."""
    d = Path(tempfile.mkdtemp(dir=HOME)); (d / "far").mkdir(); a, b = d / "a.pdf", d / "far" / "a.pdf"; b.write_bytes(b"x" * 50); readonly and os.chmod(b, stat.S_IREAD)
    retire = system.left_behind
    def in_use(path, *args):
        if why == "gone":
            b.unlink()
            return retire(path, *args)
        with system.copy_handle(str(b)) as h:
            assert h
            return retire(path, *args)
    def rename(x, y):
        if str(x) != str(y): other_drive(x, y)
    s = mine(host=Fake(said="undo that", hands=None, approve=lambda *a: True, terppilot=Fake(past=undo.Past())), save=lambda: None); s.host.addons = {}
    with instead((system, "left_behind", in_use), (system.os, "rename", rename)):
        if by == "book": lost = s.returned(dict(id=1, at=0, what="moved", made=[], did=[["move", str(a), str(b)]]))[0]
        else:
            undo.files(s.host, [(a, b)], "a.pdf")
            try: lost = s.host.terppilot.past.done[-1].back()
            except undo.Left as e: lost = str(e)
    out = b.exists(), a.exists(), bool(lost), b.exists() and bool(os.stat(b).st_mode & stat.S_IWRITE)
    for x in (a, b): x.exists() and os.chmod(x, stat.S_IWRITE)
    return out
check("it goes back from another drive, and a program holds it there: there is one of it afterwards, so the next try can work", lambda: [gone_home(by=x) for x in ("book", "agent")] == [(True, False, True, True)] * 2)
check("  a write-protected one too, and it keeps that", lambda: [gone_home(readonly=True, by=x) for x in ("book", "agent")] == [(True, False, True, False)] * 2)
check("  somebody took the first one away meanwhile: the copy is all there is, and stays", lambda: [gone_home("gone", by=x) for x in ("book", "agent")] == [(False, True, False, False)] * 2)


def dragged_back(change):
    """Move, stop and reload the journal. Neither the drive nor the Recycle Bin is real."""
    import json
    folder = change.startswith("folder")
    a, b = (r"C:\Inbox\Photos", r"C:\Archive\Photos") if folder else (r"C:\in\photo.png", r"C:\out\photo.png")
    original = b"directory" if folder else (b"photo", 10, 20)
    files, restored, attempts = {a: original, b: b"old"}, [], []
    receipt, payload = "$I000001.png", "$R000001.png"
    inbox, archive = os.path.dirname(a), os.path.dirname(b)
    other = ["bin", os.path.join(archive, "other.png"), "$I000002.png"]
    parents, size = {inbox: b"source", archive: b"target"}, 10
    tree = {"summer": b"nested", r"summer\beach.jpg": (b"beach", 1, 2)}
    scans = []
    drive = Fake(GetDriveTypeW=lambda root: 3)
    def opened(p, **kw):
        stamp = parents.get(p, files.get(p))
        for root in (a, b):
            if p.startswith(root + "\\"):
                stamp = tree[p[len(root) + 1:]]
        return contextlib.nullcontext(Fake(path=p, stamp=stamp, moving=kw.get("removing")))

    def scan(p):
        root = a if a in files else b
        assert p in (root, root + r"\summer")   # never descend into a link
        if change == "folder scan" and p == b + r"\summer":
            scans.append(p)
            if len(scans) == 3:                 # during the last check, after listing Photos
                tree["new.jpg"] = (b"new", 1, 2)
        names = [Fake(name=os.path.basename(x)) for x in tree if os.path.dirname(x) == p[len(root) + 1:]]
        return contextlib.nullcontext(names)

    s = object.__new__(system.System)
    s.store_lock = threading.RLock()
    s.host, s.files, s.kept, s.home, s.found, s.halt = Fake(), Fake(dirty=set()), dict(done=[]), None, [], False

    @contextlib.contextmanager
    def replace(host, src, dest, did, stop):
        assert (src, dest) == (a, b)
        files.pop(b)
        yield original
        did.append(["bin", b, receipt])

    def rename(src, dest):
        if src == b:
            attempts.append(src)
            if change == "bin parent":
                s.halt = True
            if change in ("folder late", "folder late conflict") and len(attempts) == 1:
                tree[r"summer\new.jpg"] = (b"new", 1, 2)
            if change in ("sharing", "stop", "folder retry", "parent retry") and len(attempts) == 1:
                if change == "stop":
                    s.halt = True
                elif change == "parent retry":
                    parents[inbox] = b"reused"
                elif change == "folder retry":
                    tree[r"summer\new.jpg"] = (b"new", 1, 2)
                else:
                    files[b] = (b"another", 10, 20)
                raise PermissionError("temporarily open")
        assert dest not in files
        stamp = files.pop(src)
        files[dest] = stamp if isinstance(stamp, bytes) else (*stamp[:2], stamp[2] + 1)

    def by_handle(h, dest):
        assert h.moving and h.stamp == files[h.path]
        if dest in files:
            raise FileExistsError()
        rename(h.path, dest)
        if change == "folder late conflict" and dest == a:
            files[b] = b"new occupant"
        h.path = dest
        h.stamp = files[dest]

    def binned(path, note):
        if [path, note] == other[1:]:
            if change == "bin mixed":
                raise PermissionError("the second receipt is in use")
            return note
        assert path == b and note == receipt
        if change == "bin busy":
            raise PermissionError("receipt in use")
        return None if change in ("bin receipt", "bin offline", "bin uncertain", "bin mixed") else note

    def stat_entry(path):
        if path == "C:\\":
            if change == "bin offline":
                raise FileNotFoundError("drive disconnected")
            return Fake()
        assert os.path.dirname(path) == r"C:\mock-bin" and os.path.basename(path) in (receipt, payload)
        if change == "bin denied":
            raise PermissionError("unreadable")
        if change in ("bin receipt", "bin offline", "bin mixed") or change == "bin payload" and os.path.basename(path) == payload:
            raise FileNotFoundError("removed")
        return Fake()

    def unbin(path, note):
        if note is None or change in ("bin payload", "bin denied"):
            return False
        restored.append((path, note))
        assert path not in files
        files[path] = b"old"
        return True

    path = Fake(**vars(os.path))
    path.exists = path.lexists = files.__contains__
    path.realpath, path.getsize, path.isdir = str, lambda p: 10, lambda p: folder
    disk = Fake(path=path, sep=os.sep, scandir=scan, lstat=stat_entry, stat=stat_entry)
    if change == "legacy":
        disk.rename, disk.makedirs = rename, lambda *a, **k: None
    with instead((system, "os", disk), (system, "copy_identity", lambda p, **kw: files.get(p)),
                 (system, "k", drive), (system, "copy_handle", opened), (system, "copy_stamp", lambda h, **kw: h.stamp),
                 (system, "drag_size", lambda h: size), (system, "drag_rename", by_handle),
                 (system, "replacing", replace), (system, "really_at", str), (system, "binned", binned), (system, "unbin", unbin),
                 (system, "bin_folder", lambda drive: r"C:\mock-bin"), (undo, "his_order", lambda *a: None)):
        step = {}
        try:
            with s.noting(step, "moved", verify_moves=change != "legacy") as did:
                s.carry(a, b, True, did)
                raise pc.Trouble("stopped")
        except pc.Trouble as e:
            assert str(e) == "stopped"
        s.kept = json.loads(json.dumps(s.kept))
        one, landed = s.kept["done"][0], files[b]
        rows = [["bin", b, receipt], ["move", a, b]]
        assert step["book"] == one["id"] and one["did"] == rows
        if change == "legacy":
            assert "move_ids" not in one
        elif change == "bin parent":
            assert s.returned(one) == ([], [], 1) and one["did"] == rows[:1] and not restored
            parents[archive] = b"reused"
            assert s.returned(one)[0] == [b] and s.held and not restored and one["did"] == rows[:1]
            parents[archive] = b"target"
            return s.returned(one) == ([], [], 1) and not s.kept["done"] and restored == [(b, receipt)]
        elif change in ("bin receipt", "bin payload"):
            if change == "bin payload":
                why = s.do_put_back(step, None)
                assert "Put back 1 file." in why
            else:
                why, = s.undone(one, ["photo.png"], Fake())
            assert "old photo.png" in why and "Recycle Bin" in why
            assert not s.held and not one["did"] and not s.kept["done"]
            return files[a][:2] == original[:2] and b not in files and attempts == [b] and not restored
        elif change == "bin mixed":
            one["did"].insert(0, other)
            one["move_ids"][other[1]] = dict(parents=one["move_ids"][b]["parents"])
            try:
                s.undone(one, ["photo.png", "other.png"])
            except undo.Held as e:
                assert "old photo.png" in str(e) and "other.png" in str(e)
            else:
                return False
            assert one["did"] == [other] and s.kept["done"] == [one] and not restored
            change = "retry"
            return not s.undone(one, ["other.png"]) and not s.kept["done"] and attempts == [b] and restored == [tuple(other[1:])]
        elif change in ("bin busy", "bin denied", "bin offline", "bin uncertain"):
            try:
                s.undone(one, ["photo.png"], Fake())
            except undo.Held:
                pass
            else:
                return False
            assert one["did"] == rows[:1] and s.kept["done"] == [one] and not restored
            change = "retry"
            return not s.undone(one, ["photo.png"]) and not s.kept["done"] and attempts == [b] and restored == [(b, receipt)]
        elif change != "folder unchanged":
            key = one["move_ids"][b]
            before, locations = tree.copy(), parents.copy()
            if change == "missing":
                del files[b]
            elif change == "receipt":
                one["move_ids"].clear()
            elif change == "folder old receipt":
                one["move_ids"][b] = original.hex()
            elif change == "old receipt":
                one["move_ids"][b] = system.move_key(landed)
            elif change in ("parent", "folder parent"):
                parents[inbox] = b"reused"
            elif change in ("landing parent", "folder landing parent"):
                parents[archive] = b"reused"
            elif change == "retimed":
                files[b] = (b"photo", 10, 99)
            elif change == "size":
                size = 42
            elif change in ("folder added", "folder nested"):
                tree["new.jpg" if change == "folder added" else r"summer\new.jpg"] = (b"new", 1, 2)
            elif change == "folder replacement":
                tree[r"summer\beach.jpg"] = (b"different", 1, 2)
            elif change == "folder link":
                tree["junction"] = None
            elif change == "folder remote":
                drive.GetDriveTypeW = lambda root: 4
            elif change == "folder too large":
                tree.update({f"{i}.jpg": (b"file", 1, 2) for i in range(4097)})
            elif change not in ("sharing", "stop", "folder retry", "folder scan", "parent retry", "folder late", "folder late conflict"):
                files[b] = {"folder": b"another", "replaced": (b"another", 10, 20), "edited": (b"photo", 11, 20), "unreadable": None}[change]
            lost, why, count = s.returned(one)
            if change == "folder late conflict":
                return (len(lost) == count == 2 and s.held and one["did"] == rows and not restored
                        and files == {a: landed, b: b"new occupant"} and "Check both folders" in why[0])
            if change == "folder late":
                assert files == {b: landed} and tree[r"summer\new.jpg"] == (b"new", 1, 2)
            assert len(lost) == count == (1 if change == "stop" else 2) and s.held and one["did"] == rows and a not in files and not restored
            assert len(attempts) == int(change in ("sharing", "stop", "folder retry", "parent retry", "folder late"))
            parents, size = locations, 10
            tree, drive.GetDriveTypeW = before, lambda root: 3
            files[b], one["move_ids"][b] = landed, key
        return (s.returned(one) == ([], [], 2) and not s.kept["done"] and restored == [(b, receipt)]
                and files[b] == b"old" and (files[a] == original if folder else files[a][:2] == original[:2]))


for change in ("replaced", "edited", "retimed", "size", "folder", "missing", "unreadable", "receipt",
               "old receipt", "sharing", "stop", "parent", "landing parent", "parent retry"):
    check(f"undo a drag after restart: {change} blocks the move and the bin until retry", lambda: dragged_back(change))
check("a move saved before drag identities still goes back", lambda: dragged_back("legacy"))
check("Stop between Undo and the bin: wait for the original parent before restoring", lambda: dragged_back("bin parent"))
for change in ("receipt", "payload"):
    check(f"Undo a replacement after the bin was emptied: report the missing {change} once", lambda: dragged_back("bin " + change))
check("a lost photo and a busy one in one drag: retry only the busy entry", lambda: dragged_back("bin mixed"))
for change in ("busy", "denied", "offline", "uncertain"):
    check(f"Undo retries only the old photo when its bin entry is {change}", lambda: dragged_back("bin " + change))
check("a dragged folder with the same children goes back", lambda: dragged_back("folder unchanged"))
check("a child arrives during the rename: put the folder back for retry", lambda: dragged_back("folder late"))
check("a child arrives and another folder takes its place: keep both and report it", lambda: dragged_back("folder late conflict"))
for change in ("added", "nested", "replacement", "retry", "scan", "link", "remote", "too large", "old receipt", "parent", "landing parent"):
    check(f"undo leaves a changed or unverifiable folder and its bin receipt alone: {change}", lambda: dragged_back("folder " + change))


def dragged_forward(change):
    """Windows refuses the first rename after replacement approval. The
    second attempt still belongs to the approved source, not just its name."""
    a, b = r"C:\in\photo.png", r"C:\out\photo.png"
    approved, old = (b"photo", 10, 20), (b"old", 7, 8)
    after = {"same": approved, "replaced": (b"other", 10, 20), "edited": (b"photo", 11, 21)}[change]
    files, attempts, recycled, step = {a: approved, b: old}, [], {}, {}
    s = object.__new__(system.System)
    s.store_lock = threading.RLock()
    s.host, s.files, s.kept, s.home, s.found, s.halt = Host(), Fake(dirty=set()), dict(done=[]), None, [], False

    def recycle(path, notes):
        assert path == b and files[a] == approved and len(s.host.asked) == 1
        recycled["receipt"] = files.pop(path)
        notes[path] = "receipt"

    def restore(path, note):
        assert path == b and path not in files
        files[path] = recycled.pop(note)
        return True

    parents = {os.path.dirname(a): b"source", os.path.dirname(b): b"target"}
    def opened(p, **kw):
        return contextlib.nullcontext(Fake(path=p, stamp=parents.get(p, files.get(p)), moving=kw.get("removing")))

    def rename(h, dest):
        assert h.moving and h.stamp == files[a] and (h.path, dest) == (a, b) and b not in files
        attempts.append(files[a])
        if len(attempts) == 1:
            files[a] = after
            raise PermissionError("temporarily open")
        stamp = files.pop(a)
        h.stamp = files[b] = (*stamp[:2], stamp[2] + 1)  # rename changes ChangeTime

    path = Fake(**vars(os.path))
    path.exists = path.lexists = files.__contains__
    path.realpath, path.getsize, path.isdir = str, lambda p: 10, lambda p: False
    disk = Fake(path=path, sep=os.sep)
    with instead((system, "os", disk), (system, "copy_handle", opened), (system, "k", Fake(GetDriveTypeW=lambda root: 3)),
                 (system, "drag_size", lambda h: 10), (system, "drag_rename", rename),
                 (system, "copy_stamp", lambda h, **kw: h.stamp), (undo, "file_digest", lambda p, stopped: files[p][0]),
                 (system, "bin_takes", lambda paths: None), (system, "recycle", recycle),
                 (system, "binned", lambda p, note: note), (system, "unbin", restore)):
        try:
            with s.noting(step, "moved", verify_moves=True) as did:
                s.carry(a, b, True, did)
        except pc.Trouble:
            return (change != "same" and attempts == [approved] and files == {a: after, b: old}
                    and not recycled and not s.kept["done"] and "book" not in step)
        return (change == "same" and attempts == [approved, approved] and a not in files and files[b][:2] == approved[:2]
                and recycled == {"receipt": old} and did == [["bin", b, "receipt"], ["move", a, b]]
                and s.kept["done"][0]["move_ids"][b] == dict(item=system.move_key(files[b]), size=10,
                                                            parents=[b"target".hex(), b"source".hex()]))


for change in ("replaced", "edited", "same"):
    check(f"retry a drag after approval: {change} source", lambda: dragged_forward(change))


def grows(far):
    """A log that a program goes on writing to while it is moved."""
    a, b, real = A / "app.log", B / "app.log", os.rename; b.exists() and b.unlink(); a.write_bytes(b"x" * 50); did = []
    pour = system.poured
    def more(x, y, stopped):
        a.write_bytes(a.read_bytes() + b"more")
        return pour(x, y, stopped)
    def rename(x, y): other_drive(x, y) if far else real(x, y); b.write_bytes(b.read_bytes() + b"more")
    with instead((system.os, "rename", rename), (system, "poured", more)): return said(lambda: mine().carry(str(a), str(b), True, did)), a.exists(), b.exists(), len(did)
check("a log that grew while it moved has moved, and can be put back", lambda: grows(False) == ("it did not refuse", False, True, 1))
check("  to another drive: a copy that is not the same goes away again", lambda: (lambda t, *x: "did not arrive" in t and x == (True, False, 0))(*grows(True)))
def contested_move(change):
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b = root / "old.txt", root / "new.txt"
    a.write_bytes(b"mine")
    pour, s, did = system.poured, mine(), []
    def interrupt(x, y, stopped):
        stamp = pour(x, y, stopped)
        if change == "missing": return None
        if change == "stop": s.halt = True
        if change == "source":
            old = a.stat(); a.write_bytes(b"edit")
            # Same length, later write time, even if Windows has not ticked since the first write.
            os.utime(a, ns=(old.st_atime_ns, old.st_mtime_ns + 2_000_000_000))
        return stamp
    with instead((system.os, "rename", other_drive), (system, "poured", interrupt)):
        report = said(lambda: s.carry(str(a), str(b), True, did))
    if did or report == "it did not refuse": return False
    if change == "missing": return a.read_bytes() == b"mine" and b.read_bytes() == b"mine"
    if change == "source": return "original changed" in report and a.read_bytes() == b"edit" and b.read_bytes() == b"mine"
    return a.read_bytes() == b"mine" and not b.exists()
check("another drive without a copy receipt keeps the original", lambda: contested_move("missing"))
check("an edit to the original before the move finishes stays", lambda: contested_move("source"))
check("Stop before removing the original cancels a move across drives", lambda: contested_move("stop"))

def locked_move(change):
    """A real pair of scratch files. Simulate a filesystem whose clock hasn't ticked."""
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b = root / "old.txt", root / "new.txt"
    data = b"x" * (512 * 1024) + b"mine"
    edit = data[:-4] + b"edit"
    if "grow" in change: edit = data + b"added"
    a.write_bytes(data)
    named = "stream" in change
    side = lambda p: Path(str(p) + ":fixture")
    if named: side(a).write_bytes(b"mine")
    s, did, called, reads = mine(), [], [], []
    pour, info, read = system.poured, system.k.GetFileInformationByHandleEx, system.k.ReadFile
    def fixed_clock(h, kind, out, length):
        if change == "unknown streams" and kind == 7:
            return False
        ok = info(h, kind, out, length)
        if ok and kind == 0:
            out._obj[2] = out._obj[3] = 133750000000000000
        return ok
    def interrupt(x, y, stopped):
        receipt = pour(x, y, stopped)
        if named:
            if "source" in change: side(a).write_bytes(b"edit")
            if "copy" in change: side(b).write_bytes(b"edit")
        else:
            if "source" in change: a.write_bytes(edit)
            if "copy" in change: b.write_bytes(edit)
        if "cancel" in change: s.halt = True
        return receipt
    def reading(*args):
        reads.append(True)
        if change == "unreadable": return False
        if change == "mid-read" and len(reads) == 2: s.halt = True
        return read(*args)
    def refuse_delete(*args):
        called.append(True)
        return False
    with instead((system.os, "rename", other_drive), (system, "poured", interrupt),
                 (system.k, "GetFileInformationByHandleEx", fixed_clock), (system.k, "ReadFile", reading)):
        if change in ("equal", "equal streams", "mid-read"):
            reason = said(lambda: s.carry(str(a), str(b), True, did))
        else:
            with instead((system.k, "SetFileInformationByHandle", refuse_delete)):
                reason = said(lambda: s.carry(str(a), str(b), True, did))
    if change in ("equal", "equal streams"):
        return (not a.exists() and b.read_bytes() == data and len(did) == 1 and len(reads) >= 4
                and (not named or side(b).read_bytes() == b"mine"))
    if change == "mid-read":
        return "stopped" in reason and not did and a.read_bytes() == data and not b.exists() and len(reads) >= 6
    if named:
        return (not did and not called and reason != "it did not refuse"
                and a.read_bytes() == b.read_bytes() == data
                and side(a).read_bytes() == (b"edit" if "source" in change else b"mine")
                and side(b).read_bytes() == (b"edit" if "copy" in change else b"mine"))
    return (not did and not called and (reads or "grow" in change) and reason != "it did not refuse"
            and a.read_bytes() == (edit if "source" in change else data)
            and b.read_bytes() == (edit if "copy" in change else data))


for instant in ("source", "copy", "cancel source", "cancel copy", "unreadable", "equal", "mid-read",
                "grow copy", "cancel grow copy", "stream source", "cancel stream copy", "equal streams", "unknown streams"):
    check(f"across drives with identical timestamps, compare both files before deletion ({instant})",
          lambda: locked_move(instant))


def read_again():
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b = root / "old.txt", root / "new.txt"
    a.write_bytes(b"mine"); b.write_bytes(b"mine")
    with system.copy_handle(a, stable=True) as source, system.copy_handle(b, stable=True) as target:
        return (system.same_contents(source, target, lambda: False)
                and system.same_contents(source, target, lambda: False))
check("a retry rewinds both locked files", read_again)


def source_test(change, tag=0):
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b = root / "old.txt", root / "new.txt"
    a.write_bytes(b"mine")
    real, retire = system.k.GetFileInformationByHandleEx, system.left_behind
    s, did, original, on_source = mine(), [], None, False
    def tagged(h, kind, out, length):
        nonlocal original, on_source
        good = real(h, kind, out, length)
        if kind == 18:
            original = original or bytes(out._obj)
            on_source = bytes(out._obj) == original
        if kind == 0 and on_source:
            out._obj[4] |= 0x400
            if change == "online": out._obj[4] |= 0x400000
        if kind == 9:
            out._obj[1] = tag
            return True
        return good
    def replace(path, *args):
        newer = root / "replacement"
        newer.write_bytes(b"edit")
        os.replace(newer, path)
        return retire(path, *args)
    extra = (system, "left_behind", replace) if change == "swap" else (system.k, "GetFileInformationByHandleEx", tagged)
    with instead((system.os, "rename", other_drive), extra):
        why = said(lambda: s.carry(str(a), str(b), True, did))
    if change == "swap": return not did and a.read_bytes() == b"edit" and b.read_bytes() == b"mine"
    if change == "local": return len(did) == 1 and not a.exists() and b.read_bytes() == b"mine" and original is not None
    return not did and a.read_bytes() == b"mine" and not b.exists() and "original" in why
check("the original is replaced just before removal: the edit stays", lambda: source_test("swap"))
check("a downloaded cloud document can move between drives", lambda: source_test("local", 0x9000001A))
check("an online-only cloud document creates no duplicate", lambda: source_test("online", 0x9000301A))
check("no move through a symlink or an unknown reparse tag", lambda: all(source_test("other", tag) for tag in (0xA000000C, 0x8000001A)))

def stopped_after_copy(change):
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b = root / "old.txt", root / "new.txt"
    s, did, pour = mine(), [], system.poured
    a.write_bytes(b"mine")
    def interrupt(x, y, stop):
        receipt = pour(x, y, stop)
        if change == "gone": a.unlink()
        if change == "replaced":
            new = root / "replacement"
            new.write_bytes(b"edit")
            os.replace(new, a)
        s.halt = True
        return receipt
    lock = system.copy_handle(str(a)) if change == "held" else contextlib.nullcontext(True)
    with lock as h, instead((system.os, "rename", other_drive), (system, "poured", interrupt)):
        assert h
        why = said(lambda: s.carry(str(a), str(b), True, did))
    if did or "stopped" not in why: return False
    if change == "held": return a.read_bytes() == b"mine" and not b.exists()
    return b.read_bytes() == b"mine" and (not a.exists() if change == "gone" else a.read_bytes() == b"edit")
check("Stop after copying a file open in a viewer leaves only the original", lambda: stopped_after_copy("held"))
check("Stop with a missing original never deletes the last copy", lambda: stopped_after_copy("gone"))
check("Stop after a different file takes the name preserves both", lambda: stopped_after_copy("replaced"))

def replaced_file(change, same_clock=False):
    """Only the two scratch files can move here. No contact with the real Recycle Bin."""
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b, saved = root / "source.txt", root / "destination.txt", root / "in the bin"
    a.write_bytes(b"mine"); b.write_bytes(b"kept")
    s, did, bin_calls, real = mine(), [], [], system.move_identity
    info, digest, agreed = system.k.GetFileInformationByHandleEx, undo.file_digest, []
    def contents(path, stopped):
        if path == str(b) and agreed:
            if change == "unreadable": raise OSError("the file is busy")
            if change == "reading": s.halt = True
        return digest(path, stopped)
    def fixed_clock(h, kind, out, length):
        ok = info(h, kind, out, length)
        if same_clock and ok and kind == 0:
            out._obj[2] = out._obj[3] = 133750000000000000
        return ok
    def identity(path):
        if change == "offline" and path == str(a): raise pc.Trouble("cannot verify the original")
        return real(path)
    def approve(*args):
        agreed.append(True)
        if change == "stop": s.halt = True
        if change in ("edit", "source"):
            target = b if change == "edit" else a
            was = target.stat()
            target.write_bytes(b"edit")
            if same_clock:
                os.utime(target, ns=(was.st_atime_ns, was.st_mtime_ns))
        return True
    def recycle(path, notes):
        assert path == str(b)
        bin_calls.append(path); notes[path] = "this receipt"
        os.replace(b, saved)
        if change == "binned": s.halt = True
    def fail(x, y, stop):
        assert change != "binned"
        if change == "arrival": b.write_bytes(b"new!")
        raise pc.Trouble("copy failed")
    def unbin(path, note):
        assert path == str(b) and note == "this receipt" and not b.exists()
        os.replace(saved, b)
        return True
    s.host.approve = approve
    with instead((system.k, "GetFileInformationByHandleEx", fixed_clock), (undo, "file_digest", contents),
                 (system, "move_identity", identity), (system, "bin_takes", lambda paths: None),
                 (system, "recycle", recycle), (system, "binned", lambda path, name: name),
                 (system, "unbin", unbin), (system.os, "rename", other_drive), (system, "poured", fail)):
        why = said(lambda: s.carry(str(a), str(b), True, did))
    if why == "it did not refuse" or a.read_bytes() != (b"edit" if change == "source" else b"mine"): return False
    if change in ("reading", "unreadable") and not agreed: return False
    if change == "reading" and ("stopped" not in why or not s.halt): return False
    if change == "arrival":
        return saved.read_bytes() == b"kept" and b.read_bytes() == b"new!" and did == [["bin", str(b), "this receipt"]]
    return not did and not saved.exists() and len(bin_calls) == int(change in ("failure", "binned")) and b.read_bytes() == (b"edit" if change == "edit" else b"kept")
check("an offline source never sends an approved destination to the bin", lambda: replaced_file("offline"))
check("Stop during approval leaves both files alone", lambda: replaced_file("stop"))
check("edits to either file during approval cancel replacement", lambda: all(replaced_file(x) for x in ("edit", "source")))
check("same size and dates cannot hide a change to the file to replace", lambda: replaced_file("edit", same_clock=True))
check("same size and dates cannot hide a change to the incoming file", lambda: replaced_file("source", same_clock=True))
check("Stop or a read failure during revalidation leaves both files alone", lambda: all(replaced_file(x) for x in ("reading", "unreadable")))
check("a failed move restores only the receipt for this replacement", lambda: replaced_file("failure"))
check("Stop during recycling restores the destination without creating a copy", lambda: replaced_file("binned"))
check("nothing is restored over a new arrival", lambda: replaced_file("arrival"))

def cloud_destination(change, move):
    root = Path(tempfile.mkdtemp(dir=HOME))
    a, b, saved = root / "incoming", root / "old", root / "saved"
    a.write_bytes(b"new"); b.write_bytes(b"old")
    real, existing = system.k.GetFileInformationByHandleEx, system.copy_identity(str(b))[0]
    dest, s, did, copies = False, mine(), [], {}
    def tagged(h, kind, out, length):
        nonlocal dest
        ok = real(h, kind, out, length)
        if kind == 18: dest = bytes(out._obj) == existing
        if dest and kind == 0:
            out._obj[4] |= 0x400
            if change == "remote" or change == "evicted" and s.host.asked:
                out._obj[4] |= 0x400000
        if dest and kind == 9:
            out._obj[1] = 0xA000000C if change == "link" else 0x9000401A
            return True
        return ok
    def recycle(path, notes):
        assert path == str(b)
        os.replace(b, saved)
        notes[path] = "old file"
    with instead((system.k, "GetFileInformationByHandleEx", tagged), (system, "bin_takes", lambda paths: None),
                 (system, "recycle", recycle), (undo, "recycled", lambda *args, **kwargs: None)):
        assert system.copy_identity(str(b)) is None   # cleanup must never follow a reparse point
        why = said(lambda: s.carry(str(a), str(b), move, did, copies))
    if change == "local":
        return len(s.host.asked) == 1 and b.read_bytes() == b"new" and saved.read_bytes() == b"old" and a.exists() != move and (len(did) == 2 if move else str(b) in copies)
    return (why != "it did not refuse" and len(s.host.asked) == int(change == "evicted") and not did and not copies
            and b.read_bytes() == b"old" and a.read_bytes() == b"new" and not saved.exists())
check("a downloaded cloud file can be replaced after approval", lambda: all(cloud_destination("local", move) for move in (False, True)))
check("an online-only file or a symlink is never replaced", lambda: all(cloud_destination(mode, True) for mode in ("remote", "link")))
check("the file went online-only during approval: leave it alone", lambda: cloud_destination("evicted", False))

def contested_folder():
    a, b = A / "Album", B / "Album"
    a.mkdir()
    (a / "photo.jpg").write_bytes(b"original")
    s, scan, attempts = mine(), os.scandir, []
    def sync(path):
        if path == str(a):
            b.mkdir()
            (b / "cover.jpg").write_bytes(b"new")
            s.halt = True
        return scan(path)
    with instead((system.os, "scandir", sync), (system, "cleared", lambda p: attempts.append(p) or False)):
        reason = said(lambda: s.carry(str(a), str(b), False, new={}))
    return "stopped" in reason and not attempts and (b / "cover.jpg").read_bytes() == b"new" and not (b / "photo.jpg").exists()
check("Stop during the first scan cannot claim a folder the sync client just created", contested_folder)

def partial_folder(how):
    a, b = A / how, B / how
    a.mkdir()
    for name in ("a.txt", "b.txt"):
        (a / name).write_bytes(b"mine")
        if how == "readonly":
            os.chmod(a / name, stat.S_IREAD)
    pour, first, s = system.poured, [], mine()
    def interrupt(x, y, stopped):
        if not first:
            first.append(Path(y))
            done = pour(x, y, stopped)
            if how == "unverified":
                s.halt = True
                return None
            if how == "early":
                arrival = B / "immediate"
                arrival.write_bytes(b"kept")
                os.replace(arrival, y)
                s.halt = True
            return done
        if how == "incoming":
            (b / "cover.jpg").write_bytes(b"new")
        if how == "replaced":
            old = first[0].stat()
            arrival = B / "arrival"
            arrival.write_bytes(b"kept")
            os.utime(arrival, ns=(old.st_atime_ns, old.st_mtime_ns))
            os.replace(arrival, first[0])
        if how == "edited":
            old = first[0].stat()
            first[0].write_bytes(b"kept")
            os.utime(first[0], ns=(old.st_atime_ns, old.st_mtime_ns))
        s.halt = True
        return pour(x, y, stopped)
    with instead((system, "poured", interrupt)):
        reason = said(lambda: s.carry(str(a), str(b), False, new={}))
    if "stopped" not in reason or not first or len(list(a.iterdir())) != 2:
        return False
    if how == "incoming":
        return (b / "cover.jpg").read_bytes() == b"new" and not first[0].exists()
    if how == "unverified":
        return first[0].read_bytes() == b"mine"
    if how in ("replaced", "edited", "early"):
        return first[0].read_bytes() == b"kept"
    return not b.exists()
check("a half copy loses only its own files, not a new arrival", lambda: partial_folder("incoming"))
check("no receipt from the Windows copy handle means no deletion", lambda: partial_folder("unverified"))
check("a sync replacement before the copy helper returns stays", lambda: partial_folder("early"))
check("an identically dated replacement in a half copy stays", lambda: partial_folder("replaced"))
check("an edit in place with a restored date in a half copy stays", lambda: partial_folder("edited"))
check("a half copy with a read-only file can still be removed", lambda: partial_folder("readonly"))

def folder_far():
    a, b = HOME / "Tax", HOME / "far Tax"; a.mkdir(); (a / "x.pdf").write_text("x"); s = mine()
    with instead((system.os, "rename", other_drive), (system, "round_and_round", lambda *a: None)): t = said(lambda: s.carry(str(a), str(b), True, []))
    return "copied the folder" in t and [d.said for d in s.host.terppilot.past.done]
check("a folder is copied to another drive and stays here as well: undo that is about this copy, and not about something older", lambda: folder_far() == ["Put the copy in the Recycle Bin."])

# ---- his folders ------------------------------------------------------------------
def offline():
    """Documents lie on the server of his office, and he is at home."""
    server, real, there = str(HOME / "server" / "Documents"), os.stat, HOME / "me"; (there / "Downloads").mkdir(parents=True)
    def ask(p, *a, **k):
        if str(p) == server: raise OSError(errno.EINVAL, "The network location cannot be reached", server, 1231)
        return real(p, *a, **k)
    class Key:
        def __enter__(s): return s
        def __exit__(s, *a): pass
    def value(key, name):
        if name == "Personal": return server, 1
        raise FileNotFoundError(name)
    with instead((system.winreg, "OpenKey", lambda *a, **k: Key()), (system.winreg, "QueryValueEx", value), (os, "stat", ask), (Path, "home", staticmethod(lambda: there))): return system.places()
check("Documents on a server that cannot be reached: the other folders are there all the same", lambda: (lambda x: x["documents"] == [] and [p.name for p in x["downloads"]] == ["Downloads"])(offline()))

def shown(path, title, calls):
    """Which window it takes for the folder, when File Explorer opens one with this title."""
    s, front = mine(), []; s.windows, s.front = lambda: [(7, 1, "explorer.exe", title)], front.append
    def info(p, a, out, n, flags): calls.append(p); system.c.cast(out, system.c.POINTER(system.Shown))[0].name = "Dokumente"; return 1
    lib = Fake(ILCreateFromPathW=lambda p: 5, SHOpenFolderAndSelectItems=lambda *a: 0, ILFree=lambda p: None, SHGetFileInfoW=info)
    class Slot: pass
    make = Slot(); make.__class__.__call__ = lambda s_, p: 5; lib.ILCreateFromPathW = make
    with instead((system, "shell", lib), (system.native, "kind", lambda h: "CabinetWClass"), (system, "until", lambda f, *a: f())): s.show(path)
    return front
check("Windows in German calls the folder Dokumente: its window is known by that name", lambda: shown(str(B / "Documents" / "lease.pdf"), "Dokumente \u2013 Explorer", []) == [7])
check("  and by its own name", lambda: shown(str(B / "Taxes" / "lease.pdf"), "Taxes", []) == [7])

def twice():
    """The same file two times in Downloads, and a program holds the first."""
    d = HOME / "dl"; d.mkdir(); old = time.time() - 9000
    for n in ("a.pdf", "a (1).pdf", "b.png"): (d / n).write_bytes(b"x" * 90); os.utime(d / n, (old, old))
    held = []
    def reading(path, *args, **kwargs):
        if Path(path) == d / "a.pdf":
            held.append(path)
            raise PermissionError(13, "in use")
        return open(path, *args, **kwargs)
    class Entry:                    # what Windows says of a file, on any PC
        def __init__(s, e): s.e, s.name, s.path = e, e.name, e.path
        def stat(s, follow_symlinks=True): return Fake(st_file_attributes=0, st_size=90, st_mtime=old, st_ctime=old)
        def __getattr__(s, n): return getattr(s.e, n)
    scan = os.scandir
    with instead((tidy, "away", lambda p: False), (tidy.os, "scandir", lambda p: [Entry(e) for e in scan(p)])):
        with patch.object(tidy, "open", reading, create=True):
            result = tidy.plan(str(d), system.KINDS)
        assert held, "the comparison did not try to read the locked file"
        moves, out = tidy.plan(str(d), system.KINDS)
        assert len(moves) == 2 and out == [(str(d / "a (1).pdf"), "the same file twice")], (moves, out)
        return result
check("one file in Downloads is held by a program: the folder is tidied, and nothing it could not compare is thrown away", lambda: (lambda moves, out: len(moves) == 3 and not out)(*twice()))

# ---- sound -------------------------------------------------------------------------
from comtypes import COMError
from pycaw.utils import AudioUtilities
class Session:
    def __init__(s, pid): s.pid = pid
    def QueryInterface(s, kind): return Fake(GetProcessId=lambda: s.pid) if "Control" in kind.__name__ else s.pid * 10
class Out:
    """One sound output, and the programs that play there."""
    def __init__(s, id, *pids): s.id, s.pids = id, pids
    def GetId(s): return s.id
    def Activate(s, *a):
        if s.pids == (0,): raise COMError(-2004287484, "the device was just unplugged", None)
        return s
    def QueryInterface(s, kind): return s
    def GetSessionEnumerator(s): return Fake(GetCount=lambda: len(s.pids), GetSession=lambda i: Session(s.pids[i]))
def outs(default, *many):
    def main(*a):
        if default is None: raise COMError(-2147023728, "Element not found", None)
        return next(x for x in many if x.id == default)
    them = Fake(GetDefaultAudioEndpoint=main, EnumAudioEndpoints=lambda *a: Fake(GetCount=lambda: len(many), Item=lambda i: many[i]))
    with instead((AudioUtilities, "GetDeviceEnumerator", staticmethod(lambda: them)), (AudioUtilities, "GetAllSessions", staticmethod(lambda: [Fake(ProcessId=p, SimpleAudioVolume=p * 10) for p in main().pids]))): return system.Sound().apps()
import pycaw.api.audiopolicy as policy, pycaw.api.audioclient as client
for where, name in ((policy, "IAudioSessionControl2"), (policy, "IAudioSessionManager2"), (client, "ISimpleAudioVolume")): getattr(getattr(where, name), "_iid_", None) or setattr(getattr(where, name), "_iid_", name)
check("Discord plays on the headset and the rest on the speakers: both are found, the usual output first", lambda: outs("b", Out("a", 11), Out("b", 22, 33)) == [(22, 220), (33, 330), (11, 110)])
check("  one output was just unplugged: the others still are", lambda: outs("b", Out("a", 0), Out("b", 22)) == [(22, 220)])
check("  nothing to play on at all", lambda: outs(None) == [])
def mute():
    looked = set()
    def nomic(*args):
        looked.add(args)
        raise COMError(-2147023728, "Element not found", (None,) * 5)
    devices = Fake(GetDefaultAudioEndpoint=nomic)
    with instead((AudioUtilities, "GetDeviceEnumerator", staticmethod(lambda: devices)), (AudioUtilities, "GetMicrophone", staticmethod(nomic))):
        message = said(lambda: mine().do_mic({}, None))
    check("  Windows has no input for any of its three roles", lambda: looked == {(1, 0), (1, 1), (1, 2)})
    return message
check("a PC without a microphone: that is what he hears", lambda: "no microphone" in mute())

# ---- drives and pictures --------------------------------------------------------------
def drives():
    """C, and D that is locked by BitLocker."""
    def usage(d):
        if d[0] == "D": raise OSError(errno.EINVAL, "This drive is locked by BitLocker Drive Encryption")
        return Fake(free=50 << 30, total=100 << 30)
    s = mine(pulse=Fake(answer=lambda *a: None))
    with instead((system, "k", Fake(GetLogicalDrives=lambda: 0b1100, GetDriveTypeW=lambda d: 3)), (system.shutil, "disk_usage", usage)): return s.do_pc(dict(about="disk"), None)
check("one of his drives is locked: the free space of the others is told", lambda: drives() == "Free space: 50 GB of 100 GB on C. I cannot look into D.")

def shot(times=1, clip=None, folder=None):
    from PIL import Image
    s = mine(clip=Fake(image=clip or (lambda im: None)), windows=lambda: []); r = Fake(left=0, top=0, right=60, bottom=40); out = []
    if folder: s.files.places["screenshots"] = [folder]
    with instead((pc, "screens", lambda: [(1, r, r, True)]), (system, "picture", lambda *a, **k: Image.effect_noise((60, 40), 50).convert("RGB")), (system.time, "strftime", lambda *a: "2026-12-21 23-10-00")):
        for _ in range(times): out.append(s.do_shot({}, None)); out.append(s.found[0] if s.found else "")
    return out
check("two pictures in the same second are two files", lambda: (lambda x: x[1] != x[3] and os.path.exists(x[1]) and os.path.exists(x[3]))(shot(2)))
def held_clip(im): raise pc.Trouble("another program is holding the clipboard")
check("another program holds the clipboard: the picture is saved, and he hears that it is not copied", lambda: (lambda x: "clipboard" in x[0] and os.path.exists(x[1]))(shot(clip=held_clip)))
(HOME / "file").write_text("x")
check("Windows guards the folder against programs: the picture is copied, and he hears that it is not saved", lambda: (lambda x: "copied" in x[0] and "not save" in x[0])(shot(folder=HOME / "file" / "no")))

# ---- zips ---------------------------------------------------------------------------------
def packed(name, inside="a.txt"):
    p = HOME / name; zipfile.ZipFile(p, "w").writestr(inside, "hello"); return str(p)
z = packed("Invoice .zip"); check("a zip with a space before its ending gets a folder without one, as Windows keeps no such name", lambda: (lambda to, n: os.path.basename(to) == "Invoice" and n == 1)(*tidy.unzip(z)))
def cannot(e):
    def extract(s, *a): raise e
    z = packed(f"{len(good)}.zip")
    with instead((zipfile.ZipFile, "extract", extract)): return said(lambda: tidy.unzip(z))
check("a path in it is too long for Windows: not called damaged", lambda: "too long" in cannot(FileNotFoundError(errno.ENOENT, "No such file", "x" * 270)) and "damaged" not in cannot(FileNotFoundError(errno.ENOENT, "No such file", "x" * 270)))
check("  the disk is full", lambda: "room" in cannot(OSError(errno.ENOSPC, "No space left on device")))
check("  a virus scanner keeps it from being written", lambda: "damaged" not in cannot(PermissionError(13, "Access is denied")) and "ccess is denied" in cannot(PermissionError(13, "Access is denied")))
check("  one that is damaged is still called that", lambda: "damaged" in cannot(zipfile.BadZipFile("bad")))

# ---- what is found, and opened ----------------------------------------------------------------
import pywintypes, win32file
def rows(d, only=None): return [(e.name, "folder" if e.is_dir() else os.path.splitext(e.name)[1][1:], 5, time.time(), time.time()) for e in os.scandir(d)]
def silent():
    """A folder on a server that never says when something in it has changed."""
    d = HOME / "nas"; (d / "in").mkdir(parents=True); (d / "old.pdf").write_text("x")
    def refuse(*a): raise pywintypes.error(1, "CreateFile", "Incorrect function.")
    with instead((win32file, "CreateFile", refuse), (system.Files, "scan", staticmethod(rows))):
        f = system.Files(dict(documents=[d]), wait=0, used=HOME / "recent"); f.ready[str(d)].wait(5); time.sleep(.1)
        (d / "in" / "new.pdf").write_text("x"); got = {r[0] for _, some in f.all()[0] for r in some}; f.close()
    return got
check("a server that does not tell what changed is looked at again: a new file is found", lambda: silent() == {"in", "old.pdf", "new.pdf"})

def out_of_reach():
    """He left the office, and Windows takes its time to say that the server cannot be reached."""
    d = HOME / "nas2"; d.mkdir(); (d / "old.pdf").write_text("x"); slow = [0]
    def refuse(*a): raise pywintypes.error(1, "CreateFile", "Incorrect function.")
    def scan(p, only=None): time.sleep(slow[0]); return rows(p)
    with instead((win32file, "CreateFile", refuse), (system.Files, "scan", staticmethod(scan))):
        f = system.Files(dict(documents=[d]), wait=0, used=HOME / "recent"); f.ready[str(d)].wait(5); time.sleep(.1); slow[0] = 6
        t = time.perf_counter(); got = [r[0] for _, some in f.all()[0] for r in some]; f.all(); f.close(); return time.perf_counter() - t < 4 and got == ["old.pdf"]
check("  one that is out of reach by now does not hold up a search", out_of_reach)

def far_away():
    """Three folders on a server with a slow line. (how long he waits for a file that is known, whether a new one at the top is found, and one deep down)."""
    roots = [HOME / f"far{n}" for n in range(3)]; lag = [0]
    for r in roots:
        for n in range(40): (r / f"in{n:02}").mkdir(parents=True)
    (roots[0] / "invoice.png").write_text("x")
    def refuse(*a): raise pywintypes.error(1, "CreateFile", "Incorrect function.")
    def quiet(f): [t.join(9) for t in getattr(f, "rounds", ())]
    def slow(d, only=None): time.sleep(lag[0]); return rows(d, only)
    with instead((win32file, "CreateFile", refuse), (system.Files, "scan", staticmethod(slow)), (tidy, "index", lambda *a: [])):
        f = system.Files(dict(documents=[roots[0]], downloads=[roots[1]], pictures=[roots[2]]), wait=0, used=HOME / "recent"); [f.ready[str(r)].wait(5) for r in roots]; time.sleep(.1); lag[0] = .01
        look = lambda what: [os.path.basename(p) for p, *_ in f.find(what)[0]]
        t = time.perf_counter(); known = look("invoice"); took = time.perf_counter() - t; quiet(f)
        (roots[2] / "ticket.png").write_text("x"); f.blind.update(dict.fromkeys(f.blind, 0)); top = look("ticket"); quiet(f)
        (roots[2] / "in39" / "passport.png").write_text("x"); f.blind.update(dict.fromkeys(f.blind, 0)); lag[0] = .003; deep = look("passport"); f.close()
    return took, known, top, deep
far = far_away()
check("  on a slow line he does not wait for all of it when the file is known", lambda: far[1] == ["invoice.png"] and far[0] < .9 or print(far))
check("  and a new file is found there, at the top and deep down", lambda: far[2:] == (["ticket.png"], ["passport.png"]) or print(far))

def named_markdown():
    """Use the same quick command and service as a typed request, without starting the file index."""
    import across
    docs = Path(tempfile.mkdtemp(dir=HOME))
    vault = docs / "Work"
    for sub in ("Projects", ".obsidian", "Archive"):
        (vault / sub).mkdir(parents=True)
    (vault / "Projects" / "Roadmap 42.md").write_text("private text")
    (vault / "Roadmap 142.md").write_text("Roadmap 42")
    (vault / "Unrelated.md").write_text("Budget")
    (vault / ".obsidian" / "Budget.md").write_text("hidden")
    (docs / "Budget.md").write_text("outside")
    (docs / "Work Vault").mkdir()
    (docs / "Work Vault" / "Ledger.md").write_text("another vault")
    files = object.__new__(system.Files)
    files.places, files.dirs, files.halt = {"documents": [docs]}, {str(vault): []}, False
    files.rest, files.dirty, files.ready = {}, set(), {}
    files.lock = contextlib.nullcontext()
    s = mine(files=files)
    other = across.Across(Fake())             # a filename must never need a desktop or a matching window
    def ask(goal):
        s.host.terppilot.goal, s.host.said = goal, goal + " user: earlier request"
        assert not other.note_question(goal, None) and other.beside(goal, Fake()) == ("", {})
        step = s.quick(system.reflex.plain(goal), None)
        assert step == dict(do="sys", act="find", kind="markdown note")
        return s.serve(step, None)
    with patch.object(tidy, "index", side_effect=AssertionError), patch.object(tidy.Reader, "look", side_effect=AssertionError), \
            patch.object(s, "open", side_effect=AssertionError), patch("builtins.open", side_effect=AssertionError), \
            patch.object(Path, "open", side_effect=AssertionError):
        hit = ask('Find my Obsidian note named "Roadmap 42" in my Work vault.')
        assert r"Projects\Roadmap 42.md" in hit and "142" not in hit and "private text" not in hit
        assert ask("Search my Work vault for Roadmap 42.") == hit
        for polite in ("Search in my Obsidian Work vault for Roadmap 42", "Can you search in my Obsidian Work vault for Roadmap 42?", "Hey Terp, could you search in my Obsidian Work vault for Roadmap 42, please?"):
            assert across.file_note(polite), polite            # it is about a file, so it is not asked which open note is meant
        assert not across.file_note("Can you use my shopping list from the Obsidian vault?")
        assert ask('Search my Work vault for "Roadmap 42".') == hit
        assert ask('Search my Work vault for Roadmap 42.md') == hit
        files.dirs[str(docs / "Work Vault")] = []
        assert "Ledger.md" in ask('Search my "Work Vault" vault for Ledger')
        assert "found no" in ask('Search my Work vault for "Budget"')
        assert "found no" in ask('Search my Work vault for "Obsidian note"')
        files.dirs[str(docs / "Second" / "Work")] = []
        with patch.object(os, "scandir", side_effect=AssertionError):
            assert "more than one folder" in said(lambda: ask('Search my Work vault for "Roadmap 42"'))
        assert ask("Find the Markdown note Roadmap 42 in Documents/Work.") == r"Found Projects\Roadmap 42.md in Documents/Work."
        del files.dirs[str(docs / "Second" / "Work")]
        assert ask('Search my Work vault for "Roadmap 42"') == hit
        assert s.serve(dict(do="sys", act="find", kind="md", words="Budget", open=True), None) == hit
        assert "Ledger.md" in ask("Find the Markdown note Ledger in Documents/Work Vault")
        assert "found no" in ask("Find the Markdown note called Budget in Documents/Work")
        assert not s.found and not s.every
        assert "one local folder" in said(lambda: ask("Find my Markdown note Budget in Documents/Work/.."))
        assert "one local folder" in said(lambda: ask("Find my Markdown note Budget in Documents//outside"))
        assert "one local folder" in said(lambda: ask("Find my Markdown note Budget in Documents/Work/.obsidian"))
        s.host.said = ""
        assert "Ask for" in said(lambda: s.serve(dict(do="sys", act="find", kind="markdown note", open=True), None))
    (vault / "Archive" / "Roadmap 42.markdown").write_text("another")
    # The test runner keeps TEMP below .check-*, deliberately invalid as a
    # spoken scope. Map just the absolute fixture name to the real test files.
    absolute = Path(vault.anchor) / "Local Documents" / "Work"
    with patch.object(system, "Path", lambda p: vault if Path(p) == absolute else Path(p)):
        both = ask(f'Find my Markdown note "Roadmap 42" in "{absolute}"')
    assert "2 notes" in both and "Archive" in both and "Projects" in both and not s.found
    files.stopped = True
    return "Stopped" in said(lambda: files.markdown("Budget", "Work"))
check("an explicitly named Markdown note stays local, scoped and filename-only", named_markdown)

def local_vault_only():
    """No existence probe on a mapped drive or past a junction, even when a folder is queued."""
    files = object.__new__(system.Files)
    files.lock, files.halt, files.stopped = contextlib.nullcontext(), False, False
    files.rest, files.dirty, files.ready = {}, set(), {}
    drive = Path("Z:/")
    files.places = {"documents": [drive / "Docs"]}
    files.dirs = {str(drive / name): [] for name in ("Work", "Work Folder")}
    name = system.named_note('Find the Markdown note "Budget" in "Work Folder"')
    def blocked(path):
        return "one local folder" in said(lambda: files.markdown("Budget", path))
    with patch.object(system, "k", Fake(GetDriveTypeW=lambda root: 4)), patch.object(os.path, "isdir", side_effect=AssertionError), \
            patch.object(os, "lstat", side_effect=AssertionError), patch.object(os, "scandir", side_effect=AssertionError):
        assert all(blocked(path) for path in (r"\\host\Docs", str(drive / "Remote"), "Documents/Work", "Work", "Z:relative"))
    with patch.object(system, "k", Fake(GetDriveTypeW=lambda root: 3)), patch.object(os, "lstat", return_value=Fake(st_file_attributes=0)) as inspect, \
            patch.object(os, "scandir") as scan:
        assert files.markdown(*name) == []
        scan.assert_called_once_with(drive / "Work Folder")
        inspect.reset_mock()
        inspect.return_value = Fake(st_file_attributes=0x410)
        assert blocked("Documents/Private")
        inspect.assert_called_once_with(drive / "Docs")
        scan.assert_called_once()
        inspect.side_effect = [Fake(st_file_attributes=n) for n in (0, 0, 0x410)]
        scan.return_value.__enter__.return_value = [Fake(name="Archive", path=str(drive / "Work" / "Archive"), stat=lambda **k: Fake(st_file_attributes=0), is_dir=lambda **k: True)]
        assert blocked("Work") and scan.call_count == 2
        files.dirs = {str(i): [] for i in range(20_001)}
        assert "smaller folder" in said(lambda: files.markdown("Budget", "Unknown"))
    return True
check("a vault lookup checks drive, ancestor, queued links and exact folder names", local_vault_only)

def incomplete_vault():
    """No link traversal, downloads or definite answers from partial folder trees."""
    files = object.__new__(system.Files)
    files.lock, files.halt, files.stopped = contextlib.nullcontext(), False, False
    docs = Path("C:/Documents")
    work = docs / "Work"
    files.places, files.dirs = {"documents": [docs]}, {str(docs): [], str(work): []}
    files.rest, files.dirty, files.ready = {}, set(), {}
    def find(where="Work"):
        return files.markdown("Budget", where)
    def entry(name, flags=0):
        def inspect(*, follow_symlinks):
            assert not follow_symlinks
            return Fake(st_file_attributes=flags)
        return Fake(name=name, path=str(work / name), stat=inspect, is_dir=lambda **kw: False, is_file=lambda **kw: True)
    with patch.object(system, "k", Fake(GetDriveTypeW=lambda root: 3)), \
            patch.object(os, "lstat", return_value=Fake(st_file_attributes=0)) as inspect, \
            patch.object(os, "scandir") as scan:
        files.dirs[str(work / "Documents")] = []
        assert "more than one folder" in said(lambda: find("Documents"))
        del files.dirs[str(work / "Documents")]
        for field, uncertain in (("rest", {"root": ["Other/Work"]}), ("dirty", {"root"}),
                                 ("ready", {"root": Fake(is_set=lambda: False)})):
            with patch.object(files, field, uncertain):
                assert "full path" in said(find)
        scan.assert_not_called()
        inspect.assert_not_called()
        visible = entry("Budget.md")
        files.rest = {"root": ["Other/Work"]}
        scan.return_value.__enter__.return_value = [visible, entry("Unrelated.png", 0x401400)]
        assert find("Documents/Work") == ["Budget.md"]
        files.rest.clear()
        for entries in ([entry("Budget.md", 0x1000)], [visible, entry("Archive", 0x401410)],
                        [entry("Archive", 0x410)], [entry("Budget.markdown", 0x40000), visible]):
            scan.reset_mock()
            scan.return_value.__enter__.return_value = entries
            assert "could not check the whole vault" in said(find)
            scan.assert_called_once_with(work)
        def stop(path):
            files.stopped = path == work
            return Fake(st_file_attributes=0)
        scan.reset_mock()
        inspect.side_effect = stop
        assert "Stopped" in said(find)
        scan.assert_not_called()
    return True
check("a short folder list or a skipped cloud subtree cannot prove a vault result", incomplete_vault)

def moved_away(reuse=False):
    """He moves a folder, and then takes it away, in a place with more in it than the first look round gets to."""
    d, waits, told = HOME / ("reuse" if reuse else "many"), threading.Semaphore(0), queue.Queue()
    for n in ("A", "B/Archive", "C"): (d / n).mkdir(parents=True)
    for n in range(30): (d / "A" / f"note{n}.txt").write_text("x")
    (d / "B/Archive/trellis.txt").write_text("x")
    def changes(*a): waits.release(); return told.get()
    with instead((win32file, "CreateFile", lambda *a: 0), (win32file, "ReadDirectoryChangesW", changes), (tidy, "index", lambda *a: [])):
        f = system.Files(dict(documents=[d]), wait=0, used=HOME / "recent", limit=20); f.ready[str(d)].wait(5); waits.acquire(timeout=5)
        look = lambda: [os.path.relpath(p, d) for p, *_ in f.find("trellis")[0]]
        got = [look()]
        for a, b, says in ((d / "B/Archive", d / "C/Archive", [(2, r"B\Archive"), (1, r"C\Archive")]), (d / "C/Archive", HOME / "taken away", [(2, r"C\Archive")])):
            os.rename(a, b)
            if reuse:
                a.mkdir()
                (a / "tamarind.txt").write_text("y")
                says.append((1, r"B\Archive"))
            told.put(says); waits.acquire(timeout=5); got += [look(), look()]
            if reuse:
                got.append([os.path.relpath(p, d) for p, *_ in f.find("tamarind")[0]])
                break
        f.close(); told.put([]); return got
moved = moved_away()
check("behind the limit of the first look round, a file in a folder that was moved is found once", lambda: moved[:3] == [[r"B\Archive\trellis.txt"], *[[r"C\Archive\trellis.txt"]] * 2] or print(moved))
check("  and not any more when the folder is gone", lambda: moved[3:] == [[], []] or print(moved))
reused = moved_away(reuse=True)
check("  reusing the old folder name before searching does not reuse its contents", lambda: reused == moved[:3] + [[r"B\Archive\tamarind.txt"]] or print(reused))

def refresh_vault():
    """Saving a file elsewhere must not strand a working vault search."""
    files = object.__new__(system.Files)
    files.lock, files.halt, files.stopped = contextlib.nullcontext(), False, False
    docs, downloads = Path("C:/Documents"), Path("D:/folder/Downloads")
    work, changed = docs / "Work", str(downloads)
    files.places, files.dirs = {"documents": [docs], "downloads": [downloads]}, {str(work): [], changed: []}
    files.rest, files.dirty = {}, set()
    files.ready = {str(p): Fake(is_set=lambda: True) for p in (docs, downloads)}
    def find():
        return files.markdown("Budget", "Work")
    def entry(name, flags=0):
        def inspect(*, follow_symlinks):
            assert not follow_symlinks
            return Fake(st_file_attributes=flags, st_size=9, st_ctime=1, st_mtime=2)
        return Fake(name=name, stat=inspect, path=str(work / name), is_dir=lambda **kw: False, is_file=lambda **kw: True)
    saved = entry("Saved.txt")
    sub = downloads / "Sub"
    rows, sub_rows, visits = [saved], [], []
    def listing(path):
        visits.append(path)
        assert path in (work, downloads, sub)
        return contextlib.nullcontext(rows if path == downloads else sub_rows if path == sub else [entry("Budget.md")])
    with patch.object(system, "k", Fake(GetDriveTypeW=lambda root: 3)), patch.object(os, "scandir", listing), \
            patch.object(os, "lstat", return_value=Fake(st_file_attributes=0)) as inspect, \
            patch.object(files, "fresh", side_effect=AssertionError), patch("builtins.open", side_effect=AssertionError):
        assert find() == ["Budget.md"]
        files.dirty.add(changed)
        assert find() == find() == ["Budget.md"] and not files.dirty
        assert files.dirs[changed] == [("Saved.txt", "txt", 9, 1, 2)]
        assert visits == [work, downloads, work, work]
        files.dirty.add(changed)
        visits.clear()
        inspect.reset_mock()
        with patch.object(system.k, "GetDriveTypeW", return_value=4):
            assert "full path" in said(find) and files.dirty
        inspect.assert_not_called()
        inspect.return_value = Fake(st_file_attributes=0x410)
        assert "full path" in said(find) and files.dirty
        inspect.assert_called_once_with(downloads.parent)
        inspect.return_value = Fake(st_file_attributes=0)
        with patch.object(os, "scandir", side_effect=PermissionError):
            assert "full path" in said(find) and files.dirty
        assert not visits
        for rows in ([entry("Work", 0x10)], [entry("Cloud", 0x401410)], [saved] * 2049):
            assert "full path" in said(find) and files.dirty
        assert visits == [downloads] * 3 and files.dirs[changed] == [("Saved.txt", "txt", 9, 1, 2)]
        def interrupt():
            yield saved
            files.stopped = True
        rows = interrupt()
        assert "Stopped" in said(find) and files.dirty
        files.stopped = False
        def another_change():
            yield saved
            files.dirty.add(changed)
        rows = another_change()
        assert "full path" in said(find) and files.dirty
        rows = [saved]
        assert find() == ["Budget.md"] and not files.dirty
        # Creating a file in a subfolder updates that subfolder's mtime in its parent,
        # and NTFS may flush that parent update only when the subfolder is scanned.
        def folder(name, ctime=1, mtime=2):
            return Fake(name=name, stat=lambda *, follow_symlinks: Fake(st_file_attributes=0x10, st_size=0, st_ctime=ctime, st_mtime=mtime), path=str(downloads / name), is_dir=lambda **kw: True, is_file=lambda **kw: False)
        files.dirs[changed], files.dirs[str(sub)] = [("Sub", "folder", 0, 1, 2)], []
        def flushed():
            yield saved
            files.dirty.add(changed)
        sub_rows, rows = flushed(), [folder("Sub", 1, 9)]
        files.dirty.add(str(sub))
        assert find() == ["Budget.md"] and not files.dirty
        files.dirty.add(changed)
        rows = [folder("Sub", 8, 9)]            # a replaced folder keeps a different creation time
        assert "full path" in said(find) and files.dirty
        # The folder that lies deepest is looked at first, because that look changes the date of the one above it.
        class TopFirst(set):
            def __iter__(self): return iter(sorted(set.__iter__(self), key=len))
        files.dirs[changed], files.dirs[str(sub)] = [("Sub", "folder", 0, 1, 2)], []
        files.dirty, sub_rows, rows = TopFirst((changed, str(sub))), [saved], [folder("Sub", 1, 9)]
        visits.clear()
        assert find() == ["Budget.md"] and visits.index(sub) < visits.index(downloads), visits
        # A replacement can retain the old creation time. A removal or rename
        # of the indexed folder must still prevent a short-name lookup.
        import win32file
        files.handles, files.blind = [], {}
        for action, name in ((2, "Sub"), (4, "Sub"), (4, r"Sub\draft.tmp")):
            files.dirty.clear()
            def replaced(*args):
                files.halt = True
                return [(action, name), (1, "Sub"), (1, r"Sub\Saved.txt")]
            with patch.object(win32file, "CreateFile", return_value=1), patch.object(win32file, "ReadDirectoryChangesW", replaced):
                files.watch(changed)
            files.halt = False
            if name == "Sub":
                assert "full path" in said(find) and files.dirty
            else:
                assert find() == ["Budget.md"] and not files.dirty
        class Backlog(set):
            def __iter__(self):
                for i, d in enumerate(super().__iter__()):
                    assert i < 5, "read the whole notification backlog"
                    yield d
        files.dirty = Backlog(str(i) for i in range(100))
        visits.clear()
        assert "full path" in said(find) and not visits and len(files.dirty) == 100
    return True
check("a small local file change refreshes a short vault name without following links or losing changes", refresh_vault)

def watched_changes():
    """Obsidian writes its own files in .obsidian all the time. Nothing in there is ever looked through, so it says nothing about the notes."""
    import win32file
    files = object.__new__(system.Files)
    files.handles, files.dirty, files.blind, files.halt = [], set(), {}, False
    told = iter(([(3, r"Work\.obsidian\workspace.json"), (3, r"Code\.git\refs\main"), (3, r"Work\Projects\Plan.md")], [(1, ".hidden.md"), (3, r"Work\.trash")], []))
    def changes(*a):
        got = next(told)
        files.halt = not got
        return got
    with patch.object(win32file, "CreateFile", return_value=1), patch.object(win32file, "ReadDirectoryChangesW", changes):
        files.watch(r"C:\Docs")
    assert files.dirty == {r"C:\Docs\Work\Projects", r"C:\Docs", r"C:\Docs\Work", r"C:\Docs\*"}, files.dirty
    return True
check("a change in a folder that starts with a dot does not count, one beside it does", watched_changes)

def folder_of(name):
    f = object.__new__(system.Files); f.places, f.dirs = {}, {}
    with instead((system.os.path, "isdir", lambda p: str(p).casefold() == "d:\\")): return [str(x).upper() for x in f.where(name)]
check("his D drive, however it is said", lambda: all(folder_of(x) == [str(Path("D:\\"))] for x in ("D:", "D drive", "my D: drive", "drive D", "d:\\")))
check("  a drive that is not there, and a letter alone, are no folder", lambda: all("do not know a folder" in said(lambda: folder_of(x)) for x in ("E:", "D", "drive")))

def local_filenames():
    """A computer search still works with no planner, without sending terms anywhere or reading files."""
    import host, pilot, threading
    from unittest.mock import Mock
    unavailable = Mock(side_effect=AssertionError("no model or external action"))
    job = pilot.TerpPilot(None, Fake(ask=unavailable), unavailable)
    job.host = owner = object.__new__(host.Host)
    owner.s = Fake(terppilot=job)
    files = object.__new__(system.Files)
    files.lock, files.dirty, files.rest, files.ready, files.halt = threading.RLock(), set(), {}, {}, False
    rows = [(n, "xlsx", 300, 1, 1) for n in ("Budget 42.xlsx", "Budget 142.xlsx", ".Budget 42.xlsx", "Private.xlsx")]
    files.dirs = {str(HOME / "Accounts"): rows + [("Budget 42", "folder", 0, 1, 1)]}
    app = mine(host=owner, files=files, found=["stale"], every=["stale"])
    owner.addons = {"system": app}
    def ask(text, act="filenames"):
        r = job.run(text, None, desktop=Fake(), talk=("user: previous request",))
        assert r["status"] == "done" and r["calls"] == 0 and len(r["steps"]) == 1 and r["steps"][0]["act"] == act
        assert "budget" not in str(r["steps"]).casefold()
        return r["say"]
    with patch.object(files, "find", unavailable), patch.object(files, "fresh", unavailable), patch.object(app, "open", unavailable), \
            patch.object(tidy, "index", unavailable), patch.object(tidy.Reader, "look", unavailable), patch.object(os, "scandir", unavailable):
        hit = ask("Search my computer for Budget 42.xlsx.")
        assert hit.count("Budget") == 1 and "Budget 42.xlsx in Accounts" in hit and not app.found and not app.every
        assert "Budget 42.xlsx in Accounts" in ask("Okay. Search my computer for Budget.xlsx.")
        assert "Budget 42.xlsx in Accounts" in ask('Thanks. Look for "Budget 42.xlsx" on my computer.')
        assert "off the web" in ask('Search my computer for "Budget" on Google')
        assert "off the web" in ask('Search all of my files for "Budget" on YouTube')
        assert "off the web" in ask('Search for "Budget" on my computer on Google')
        assert "off the web" in ask('Search through my downloads for "Budget" on Google')
        with patch.object(files, "filenames", unavailable):
            with patch.object(files, "markdown", return_value=["Roadmap 42.md"]) as lookup:
                assert "Roadmap 42.md" in ask('Search my Work vault for "Roadmap 42"', "find")
                lookup.assert_called_once_with("Roadmap 42", "Work")
                for polite, want in (("Can you search my Work vault for Roadmap 42?", ("Roadmap 42", "Work")),
                                     ("Hey Terp, search my Work vault for Roadmap 42, please.", ("Roadmap 42", "Work")),
                                     ("Can you find my Obsidian note Roadmap 42 in Work?", ("Roadmap 42", "Work")),
                                     ("Search my Work vault for v2.0", ("v2.0", "Work")),
                                     ("Search my Work vault for v2.0.md", ("v2.0.md", "Work")),
                                     ("Search my Work.2026 vault for Q1.2026", ("Q1.2026", "Work.2026"))):
                    lookup.reset_mock()
                    assert "Roadmap 42.md" in ask(polite, "find")
                    lookup.assert_called_once_with(*want)
                lookup.reset_mock()
                app.found, app.every = ["previous"], ["previous"]
                for request in ('Search my Obsidian vault for "Budget"', 'Can you search my Obsidian vault for "Budget"?',
                                'Search my vault for Budget', 'Search my Work or Home vault for Budget',
                                'Search my Work vault for "../Budget"', 'Search my Work vault for "Budget" via example.com',
                                'Search my Work vault for Budget on Bing'):
                    assert "one local folder" in ask(request, "find")
                    assert not app.found and not app.every
                for blocked in ("Do not. Search my Work vault for Roadmap 42",
                                "If I call. Search my Work vault for Roadmap 42",
                                'Type "Search my Work vault for Roadmap 42"',
                                "Search my Work vault for Budget. Open Notepad.",
                                "Search my Work vault for a..b"):
                    assert system.named_note(blocked) is None
                assert "off the web" in ask('Search my Work vault for "Budget" on Google')
                lookup.assert_not_called()
            assert "off the web" in ask('Okay. Search my computer for "Budget 42.xlsx" on Google.')
            for request in ('Search my Documents folder for "Budget" on Google', 'Search for "Budget" in my Downloads folder on YouTube',
                            'Search my Obsidian vault for "Budget" on Google', 'Search my local files for "Budget" on Google'):
                assert "off the web" in ask(request)
        assert "Budget 42.xlsx" in ask('Search for "Budget 42.xlsx" on my computer')
        assert "No matching filename" in ask('Search my computer for "Budget on Google"')
        # Simulate only the first action. The real splitter, quick service
        # and cached search must agree on the second clause.
        run_piece, pieces = job.reflex, []
        def first(piece, *args):
            pieces.append(piece)
            if piece == "Open Notepad":
                return dict(status="done", quick=True)
            assert piece.startswith("search ")
            return run_piece(piece, *args)
        with patch.object(job, "reflex", first):
            assert "Budget 42.xlsx in Accounts" in ask("Open Notepad and then search my computer for Budget.xlsx")
            assert pieces == ["Open Notepad", "search my computer for Budget.xlsx"]
            with patch.object(files, "filenames", unavailable):
                assert "off the web" in ask('Open Notepad and then search my computer for "Budget" on Google')
        backup = ("Budget 42.xlsx.bak", "bak", 300, 1, 1)
        quoted_stem = ('Search my PC for "Budget 42".xlsx, please.', 'Look for "Budget 42".xlsx on my computer.')
        with patch.object(files, "dirs", {"Accounts": [backup]}):
            for request in quoted_stem:
                assert "No matching filename" in ask(request)
            assert "No matching filename" in ask('Search for "Budget 42.xlsx" on my computer')
            assert "No matching filename" in ask("Search my PC for Budget 42.xlsx.")
            assert "No matching filename" in ask("Search my PC for Budget 42.xlsx, please.")
            assert "Budget 42.xlsx.bak" in ask("Search my files for Budget 42")
        with patch.object(files, "dirs", {"Accounts": [backup, rows[0]]}):
            for request in quoted_stem:
                hit = ask(request)
                assert "Budget 42.xlsx in Accounts" in hit and ".bak" not in hit
            hit = ask('Search my computer for "Budget 42.XLSX"')
            assert "Budget 42.xlsx in Accounts" in hit and ".bak" not in hit
        for version in ("v2.0", "v2.0-beta", "v1.2.3rc1", "v1.2.3alpha2", "v2.0b3",
                        "v1.2post1", "9.9p2", "v1.3preview1", "v1.2rev3"):
            with patch.object(files, "dirs", {"Accounts": [(f"Budget {version}.xlsx", "xlsx", 300, 1, 1)]}):
                assert f"Budget {version}.xlsx" in ask(f'Search my computer for "Budget {version}"')
        for name in ("Budget 42.7z", "Clip 42.3gp", "Clip 42.3g2", "Budget (42).xlsx", "Budget v2.0-beta.xlsx"):
            with patch.object(files, "dirs", {"Accounts": [(name + ".bak", "bak", 300, 1, 1)]}):
                assert "No matching filename" in ask(f'Search my computer for "{name}"')
                assert "No matching filename" in ask(f"Search my computer for {name}")
        for title in ("Invoice.pdf, original PDF", "Poster.jpg revised JPG"):
            actual = title + ".zip"
            with patch.object(files, "dirs", {"Accounts": [(actual, "zip", 300, 1, 1)]}):
                assert actual in ask(f'Search my computer for "{title}"')
                assert actual in ask(f'Search my computer for {title}')
                assert actual in ask(f'Look for {title} on my computer')
        with patch.object(files, "filenames", unavailable):
            clause = "search my computer for Private"
            job.goal = job.spoken = "Open Notepad and then " + clause
            step = owner.quick(clause, None)
            assert "Ask to search" in said(lambda: app.serve(dict(step, words="Private"), None))
            job.goal = job.spoken = 'Type "' + clause + '"'
            assert "Ask to search" in said(lambda: app.serve(step, None))
            for prefix in ("Do not. ", "If I call. ", "The message says. "):
                job.goal = job.spoken = prefix + clause
                assert "Ask to search" in said(lambda: app.serve(step, None))
            job.goal = "Open Notepad and then " + clause
            job.spoken = "Open Notepad user: " + job.goal
            assert "Ask to search" in said(lambda: app.serve(step, None))
        assert not system.reflex.local_files('"Search my computer for Budget"')
        assert not system.reflex.local_files('Search for "music on my computer" on Google')
        files.dirty.add("changed")
        miss = ask("Search my PC for the lease")
        assert "File Explorer" in miss and "incomplete" in miss
        files.dirty.clear()
        files.dirs = {"Desktop": rows[:1] * 6}
        limited = ask("Search my files for Budget")
        assert limited.count("Budget") == 5 and "incomplete" in limited
        files.dirs = {"Desktop": rows[-1:] * 50_000 + rows[:1]}
        assert files.filenames("budget") == ([], True)
        files.stopped = True
        assert "Stopped" in said(lambda: files.filenames("budget"))
        job.spoken = ""
        assert "Ask to search" in said(lambda: app.serve(dict(do="sys", act="filenames", words="Private"), None))
        unavailable.assert_not_called()
    return True
check("search my computer stays local and bounded with the planner offline", local_filenames)

def again(title, name="Taxes", program="explorer.exe", app=None):
    """He opens what is open already. Windows brings its window up again, and there is no new one."""
    s, front = mine(), []; s.windows, s.front = lambda: [(7, 1, program, title), (8, 1, "notes.exe", "Notes")], front.append; "." in name or (HOME / name).mkdir(exist_ok=True)
    with instead((os, "startfile", lambda p: None), (system, "starts", lambda p: False), (system, "until", lambda f, *a: f()), (system.u, "IsWindow", lambda h: 1), (tidy, "openers", lambda p: [("Word", lambda: None)])): return s.open(str(HOME / name), app), front
check("opening what is open already: its window counts, and he does not hear that nothing came up", lambda: again("Taxes \u2013 File Explorer") == (None, [7]))
check("  no window with its name: he hears that, as before", lambda: "no window" in again("Music")[0])
check("  a document too, with or without its ending", lambda: all(again(t, "report.docx", "WINWORD.EXE") == (None, [7]) for t in ("report.docx - Word", "report - Word", "*report \u2013 Word")))
check("  its app is slow, and another window only has that word in its title: that one is not taken for it", lambda: all("no window" in (again(t, "report.docx", p)[0] or "") for t, p in
      (("Weekly report - Slack", "slack.exe"), ("Report - Google Docs - Google Chrome", "chrome.exe"), ("Report - Q3 numbers - Word", "WINWORD.EXE"), ("report", "explorer.exe"), ("My report.docx.bak", "x.exe"))[:4]))
check("  nor the window of the app he did not want", lambda: "no window" in (again("report.docx - WordPad", "report.docx", "wordpad.exe", "Word")[0] or ""))

# ---- names ---------------------------------------------------------------------------------------
def renamed(busy, times):
    """A virus scanner looks at a file for a moment, right after it got its first new name."""
    d = Path(tempfile.mkdtemp(dir=HOME)); real, left = os.rename, [times]
    for n in "ab": (d / f"{n}.txt").write_text(n)
    def rename(a, b):
        if os.path.basename(b) == busy and left[0]:
            left[0] -= 1; e = PermissionError(13, "in use"); e.winerror = 32; raise e
        return real(a, b)
    with instead((os, "rename", rename)): out = said(lambda: tidy.rename([(str(d / "a.txt"), str(d / "1.txt")), (str(d / "b.txt"), str(d / "2.txt"))]))
    return out, sorted(os.listdir(d))
check("many names at once, and a scanner holds one for a moment: it is tried again", lambda: renamed("2.txt", 2) == ("it did not refuse", ["1.txt", "2.txt"]))
check("  for good: nothing is renamed", lambda: (lambda t, x: "renamed nothing" in t and x == ["a.txt", "b.txt"])(*renamed("2.txt", 10**6)))
def halfway(back=False):
    """The second name does not work, and then a program holds the first file, so that it cannot get its old name again. Later it lets go."""
    d = Path(tempfile.mkdtemp(dir=HOME)); real, n = os.rename, [0]; pairs = [(str(d / f"{x}.txt"), str(d / f"{i}.txt")) for i, x in enumerate("abc")]
    for x, _ in pairs: Path(x).write_text(os.path.basename(x)[0])
    def rename(a, b):
        n[0] += 1
        if os.path.basename(b) == "c.txt" or n[0] > 5 and os.path.basename(b) == "2.txt": e = PermissionError(13, "in use"); e.winerror = 32; raise e
        return real(a, b)
    s = mine(save=lambda: None); s.host.said = "undo that"
    with instead((os, "rename", rename)): t = said(lambda: s.rename({}, pairs))
    first = sorted(os.listdir(d)); lost = s.returned(s.kept["done"][-1])[0] if s.kept["done"] else "nothing written down"
    return t, first, lost, {x: (d / x).read_text() for x in os.listdir(d)}
check("many names at once, and one cannot even get its old name back: the others do, he hears which, and undo that finds it later", lambda: (lambda t, first, lost, now: "c.txt is called" in t and {"a.txt", "b.txt"} < set(first) and not lost and now == {"a.txt": "a", "b.txt": "b", "c.txt": "c"})(*halfway()))
def scanned():
    a, b, real, left = A / "fresh.pdf", B / "fresh.pdf", os.rename, [2]; a.write_text("x")
    def rename(x, y):
        if left[0]: left[0] -= 1; raise PermissionError(13, "in use")
        return real(x, y)
    with instead((os, "rename", rename)): mine().carry(str(a), str(b), True, [])
    return b.exists() and not a.exists()
check("one file that is just being scanned moves all the same", scanned)

# ---- virtual desktops, and outputs with names in other scripts ---------------------------------------
def desks(kept):
    """What it makes of the registry: {the end of a key: its values}."""
    class Key:
        def __init__(s, values): s.values = values
        def __enter__(s): return s
        def __exit__(s, *a): pass
    def open_(root, path, *a):
        if (at := next((x for x in kept if path.endswith(x)), None)) is None: raise FileNotFoundError(2, "no such key")
        return Key(kept[at])
    def value(key, name):
        if name not in key.values: raise FileNotFoundError(2, "no such value")
        return key.values[name], 3
    with instead((system.winreg, "OpenKey", open_), (system.winreg, "QueryValueEx", value)): return system.System.spaces()
one, two = b"1" * 16, b"2" * 16
check("a PC on which nobody ever made a second desktop has one, and a new one can be made", lambda: desks({}) == (0, 1) and desks({r"Explorer\VirtualDesktops": {}}) == (0, 1))
check("Windows 11: the second of two is showing", lambda: desks({r"Explorer\VirtualDesktops": dict(VirtualDesktopIDs=one + two, CurrentVirtualDesktop=two)}) == (1, 2))
check("Windows 10 writes down elsewhere which one is showing", lambda: desks({r"Explorer\VirtualDesktops": dict(VirtualDesktopIDs=one + two), r"\VirtualDesktops": dict(CurrentVirtualDesktop=two)}) == (1, 2))
def switched(to, *names):
    now = ["0"]; s = mine(sound=Fake(all=lambda flow=0: [(str(i), n, str(i) == now[0]) for i, n in enumerate(names)], use=lambda id: now.__setitem__(0, id)))
    return s.do_output(dict(to=to), None), int(now[0])
def missing_output(to, *names):
    used = []
    sound = Fake(all=lambda flow=0: [(str(i), n, not i) for i, n in enumerate(names)], use=used.append)
    try:
        mine(sound=sound).do_output(dict(to=to), None)
    except pc.Trouble:
        return not used
    return False

for request, neighbor in (("Studio 2.2", "Studio 2.3"), ("Studio 42", "Studio 142"),
                          ("Studio 2.2", "Studio 22"), ("Studio 2.12", "Studio 21.2"),
                          ("Studio 2.3", "Studio 3.2"), ("Studio 2.2", "Studio 2.2.1")):
    check("missing output version " + request, lambda: missing_output(request, "Other", neighbor))

for speaker, other in (("\u4f1a\u8b70", "\u4f1a\u793e"), ("\u041c\u0438\u0440", "\u0414\u043e\u043c"), ("\u30d8\u30c3\u30c9\u30db\u30f3", "\u30b9\u30d4\u30fc\u30ab\u30fc"), ("\u0646\u0648\u0631", "\u0642\u0645\u0631")):
    check("missing device despite shared USB: " + speaker, lambda: missing_output(speaker + " USB", "Other", other + " USB"))
    check("no base model for a missing edition: " + speaker, lambda: missing_output(speaker + " Pro", other, speaker))
    check("prefer the exact device: " + speaker, lambda: switched(speaker, speaker + " Pro", speaker) == (None, 1))
    check("a duplicated name needs clarification: " + speaker, lambda: missing_output(speaker, other, speaker, speaker))

check("an output with a Japanese name is taken by it", lambda: switched("\u30d8\u30c3\u30c9\u30db\u30f3", "\u30b9\u30d4\u30fc\u30ab\u30fc (Realtek)", "\u30d8\u30c3\u30c9\u30db\u30f3 (Arctis)") == (None, 1))
check("  a German one too, and an English one as before", lambda: switched("Kopfh\u00f6rer", "Lautsprecher (Realtek)", "Kopfh\u00f6rer (Arctis)") == (None, 1) and switched("headphones", "Speakers (Realtek)", "Headphones (Arctis)") == (None, 1))

# ---- a whole drive as his Documents ------------------------------------------------------------------
import ntpath, papers, privacy
D = chr(68) + ":\\"
def whole_drive():
    """He pointed Documents at the drive itself. That is all of the drive, folders too."""
    f = object.__new__(system.Files); at, row = time.time(), lambda name, ext: (name, ext, 5, time.time(), time.time())
    f.__dict__.update(places=dict(documents=[Fake(__str__=0)]), roots=[D], dirs={D: [row("Taxes", "folder"), row("a.pdf", "pdf")], D + "Taxes": [row("lease.pdf", "pdf")]}, ready={D: Fake(wait=lambda s: True)}, lock=contextlib.nullcontext(),
                      hurry=Fake(set=lambda: None), rest={}, used=Fake(all=dict, leads=lambda p: None), days={}, dirty=set(), blind={}, ask=lambda q: [], stopped=False)
    f.where = lambda name: [D]
    return [os.path.basename(p.replace("\\", "/")) for p, *_ in f.find("lease", "pdf")[0] + f.find("lease", "pdf", "documents")[0]]
check("Documents are a whole drive: what lies in its folders is found", lambda: whole_drive() == ["lease.pdf"] * 2)
def kept_out(path):
    s = Fake(host=Fake(system=Fake(files=Fake(roots=[D]))))
    with instead((privacy, "names", Fake(all=lambda: [])), (papers, "os", Fake(path=ntpath))): return bool(papers.Papers.secret(s, D + path))
check("  and a folder called after passwords is left alone there too, however deep", lambda: kept_out("Passwords\\old\\bank\\x.pdf") and not kept_out("Taxes\\old\\bank\\x.pdf"))
def rename_blank():
    d = Path(tempfile.mkdtemp(dir=HOME)); f = d / "report.pdf"; f.write_text("x")
    s = mine(save=lambda: None); s.host.said = "rename report to something"
    for bad in ("", ".", "..", ".pdf", "..pdf"):
        s.found = [str(f)]
        got = said(lambda: s.do_file(dict(n=1, how="rename", to=bad), None))
        assert "cannot be a file name" in got and f.exists(), f"accepted {bad!r}: {got!r} {os.listdir(d)}"
    return True
def rename_reserved():
    d = Path(tempfile.mkdtemp(dir=HOME)); f = d / "report.pdf"; f.write_text("x")
    s = mine(save=lambda: None); s.host.said = "rename report to something"
    for bad in ("con", "NUL", "com1", "lpt9", "con.2025", "con .pdf"):
        s.found = [str(f)]
        got = said(lambda: s.do_file(dict(n=1, how="rename", to=bad), None))
        assert "cannot be a file name" in got and f.exists(), f"single accepted {bad!r}: {got!r}"
    for bad in ("con", "NUL", "con.2025", "lpt1.log", "aux .2026"):
        got = said(lambda: tidy.names([str(f)], swap=("report", bad)))
        assert "cannot be a file name" in got, f"tidy.names swap accepted {bad!r}: {got!r}"
    for bad in ("con.{n}", "con.2025"):
        got = said(lambda: tidy.names([str(f)], bad))
        assert "cannot be a file name" in got, f"tidy.names pattern accepted {bad!r}: {got!r}"
    assert tidy.names([str(f)], swap=("report", "console")) and tidy.names([str(f)], swap=("report", "com10"))
    return True
def rename_folder_dot():
    d = Path(tempfile.mkdtemp(dir=HOME)); folder = d / "Draft"; folder.mkdir(); (folder / "a.txt").write_text("a")
    s = mine(save=lambda: None); s.found, s.host.said = [str(folder)], "rename draft to v2"
    s.do_file(dict(n=1, how="rename", to="v2."), None)
    assert os.path.basename(s.found[0]) == "v2" and (d / "v2").is_dir(), f"folder trailing dot: {s.found}"
    assert not s.returned(s.kept["done"][-1])[0] and folder.is_dir(), f"folder undo failed: {os.listdir(d)}"
    return True
def rename_asks():
    d = Path(tempfile.mkdtemp(dir=HOME)); f = d / "report.pdf"; f.write_text("x"); folder = d / "Draft"; folder.mkdir()
    s = mine(save=lambda: None)
    s.host.approve = lambda what, item="": (s.host.asked.append(what), False)[1]
    for path, order, target, must_ask in (
        (f, "rename a report to plan b", "plan a", True),
        (f, "rename a report to plan b", "plan report", True),
        (f, "rename a report to plan b", "plan b b", True),
        (f, "rename report to the new plan", "plan the new", True),
        (f, "rename report to C++", "C#", True),
        (f, "rename report to plan", ".plan", True),
        (f, "I want to rename report to plan", "plan", False),
        (f, "rename report to 計算機", "計算", True),
        (f, "rename report to 計算機", "計算機", False),
        (f, "call it rent instead", "rent", False),
        (f, "rename report to plan a.pdf", "plan_a", False),
        (f, "rename report to C++", "C++", False),
        (f, "rename report to plan a", "plan_b", True),
        (f, "rename report to plan", "plans", True),
        (f, "rename report to plan", "planet", True),
        (f, "rename report to a", "b", True),
        (folder, "rename draft to v2.0", "v2.1", True),
        (f, "rename report to plan a", "plan_a", False),
        (f, "rename report to plan", "plan", False),
        (f, "rename report to draft two", "draft 2", False),
        (folder, "rename draft to v2.0", "v2.0", False),
    ):
        s.found, s.host.said, s.host.asked = [str(path)], order, []
        got = said(lambda: s.do_file(dict(n=1, how="rename", to=target), None))
        assert bool(s.host.asked) == must_ask, f"order={order!r} target={target!r} asked={s.host.asked} got={got}"
        if not must_ask:
            assert not s.returned(s.kept["done"][-1])[0], f"undo failed for {target!r}"
        assert path.exists(), f"{path.name} missing after {target!r}"
    return True
def rename_asks_after_earlier_talk():
    """The running program keeps his earlier requests behind the current one. A name from one of those is not what he says now."""
    d = Path(tempfile.mkdtemp(dir=HOME)); f = d / "report.pdf"; f.write_text("x")
    s = mine(save=lambda: None)
    s.host.approve = lambda what, item="": (s.host.asked.append(what), False)[1]
    for before, order, target, must_ask in (
        ("Rename the draft to plan b", "Rename the report to plan a", "plan b", True),
        ("Open a new tab", "Rename the report to plan b", "plan a", True),
        ("Set a timer for 3 minutes", "Rename the report to version 2", "version 3", True),
        ("Rename the draft to plan b", "Rename the report to plan a", "plan a", False),
        ("Set a timer for 3 minutes", "Rename the report to version 2", "version 2", False),
    ):
        s.found, s.host.order, s.host.said, s.host.asked = [str(f)], order, f"{order} user: {order} user: {before}", []
        got = said(lambda: s.do_file(dict(n=1, how="rename", to=target), None))
        assert bool(s.host.asked) == must_ask, f"before={before!r} order={order!r} target={target!r} asked={s.host.asked} got={got}"
        if not must_ask:
            assert not s.returned(s.kept["done"][-1])[0], f"undo failed for {target!r}"
        assert f.exists(), f"{f.name} missing after {target!r}"
    return True
check("single-file rename refuses empty and dot-only names", rename_blank)
check("single-file and batch rename refuse Windows device names", rename_reserved)
check("folder rename strips trailing dots to match Windows and undo", rename_folder_dot)
check("rename confirmation catches short, prefix and dotted-folder differences", rename_asks)
check("a name from an earlier request is not the one he says now", rename_asks_after_earlier_talk)
def zips_what_he_marked():
    """He opened the folder a minute ago, marked a file and says "zip these": the marked one goes in, not the whole folder."""
    import media, words
    d = Path(tempfile.mkdtemp(dir=HOME)); [(d / n).write_text(n) for n in ("a.txt", "b.txt", "private.txt")]
    def zipped(order, *before):
        talk, m = [*before, "user: " + order], media.Media.__new__(media.Media); m.lock, m.kept, m.keep, made = threading.RLock(), dict(made=[]), lambda: None, []
        m.host = Host(); m.host.order, m.host.said = words.order(order, talk), order + " " + " ".join(t for t in talk if t.startswith("user:"))
        m.marked = lambda window: ([d / "a.txt"], d); m.job = lambda name, work: made.extend(work(Fake(check=lambda: None, note=lambda *a: None))[1])
        m.do_zip({}, None)
        with zipfile.ZipFile(made[0]) as z: got = len(z.namelist())
        made[0].unlink(); return got
    return zipped("zip these") == 1 and zipped("zip this folder") == 3 and zipped("zip these", "user: open the downloads folder", "assistant: Done.") == 1
check("the marked files are zipped, not the folder he spoke of before", zips_what_he_marked)

print(f"{sum(good)}/{len(good)}"); shutil.rmtree(HOME, True); sys.stdout.flush(); os._exit(0 if all(good) else 1)
