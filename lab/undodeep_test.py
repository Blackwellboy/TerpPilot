"""Files, put back after anything: what "undo that" and "undo everything" leave behind on the disk, and what deeds.py says was changed in a folder.

    python lab/undodeep_test.py

It proves, over many made up rows of moves, renames, swaps, copies, replacements and deletions (always the same ones):
  - undone one by one or all at once, every byte, name, folder and date of a file is as it was before;
  - whatever he did himself in between, nothing that was in a file is lost, his new files stay where he put them, and if not all came back he hears it;
  - an undo that fails halfway, or that he says no to, says so, loses nothing, and where a second try is offered it does the rest.
Everything is in a temporary folder. The Recycle Bin is one of its own in there, with notes in Windows' own form: his is never touched.
"""
from here import ROOT
import contextlib, errno, os, random, shutil, struct, sys, tempfile, time, types
from pathlib import Path
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import deeds, system, tidy, undo

TOP, good = Path(tempfile.mkdtemp(prefix="undodeep-")).resolve(), []
D, BIN = TOP / "files", TOP / "bin"; BIN.mkdir()
NAMES = ["plan.txt", "Größe.md", "写真.png", "two  spaces.txt", "no ending", "a.b.c.tar.gz", "Ünï ☕.txt", "100%.csv", "it's.txt", "(1).txt", "[x].log", "данные.json", "UPPER.TXT", "e\u0301 apart.txt"]
OLD = 1_500_000_000 * 10**9                       # dates long ago, so one that was written anew is seen


def check(name, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(more)[:700]}", flush=True)


# ---- a bin of its own -----------------------------------------------------------
serial = [0]
def recycle(*paths, notes=None):
    """As Windows does it: the thing becomes $R..., and $I... beside it says where it was."""
    for p in paths:
        serial[0] += 1; name = f"{serial[0]:06}.x"; at = system.really_at(p)
        os.rename(p, BIN / ("$R" + name)); (BIN / ("$I" + name)).write_bytes(struct.pack("<QQQI", 2, 0, 0, len(at) + 1) + (at + "\0").encode("utf-16-le"))
        if notes is not None: notes[p] = "$I" + name
system.recycle, system.bin_folder, system.past_bin = recycle, lambda drive: str(BIN), lambda paths: ""
system.shell, system.pulse = types.SimpleNamespace(SHUpdateRecycleBinIcon=lambda: None), types.SimpleNamespace(Pulse=lambda s: None, Download=system.pulse.Download)


def walk(top):
    """Everything in there: [(path, is it a folder, date)]. By the lists of the folders, because asking for each file by itself takes long."""
    out = []
    for e in os.scandir(top):
        out.append((Path(e.path), e.is_dir(), e.stat().st_mtime_ns)); e.is_dir() and out.extend(walk(e.path))
    return out


# ---- a world with files, and what is done in it ---------------------------------
class World:
    def __init__(s, seed):
        s.r = random.Random(seed); s.n = 0; s.yes = True; s.asked = []; s.copies = set()
        for p in (D, BIN): shutil.rmtree(p, True); p.mkdir()
        s.me = types.SimpleNamespace(past=undo.Past(), check=lambda: None, goal="undo that")
        s.host = types.SimpleNamespace(terppilot=s.me, said="undo that", order="", approve=s.approve, addons={})
        s.sys = s.host.addons["system"] = system.System(s.host, object(), object(), object(), dict(nowhere=[D]), wait=0, display=object())        # nobody watches the folder
        for f in ("one", "two", "two/deep", "Ordner ü"): (D / f).mkdir()
        for name in s.r.sample(NAMES, 9): s.write(s.r.choice(s.folders()) / name)
    def approve(s, what, item=""): s.asked.append(what); return s.yes
    def folders(s): return [D] + sorted(p for p, folder, _ in walk(D) if folder and not s.copied(p))
    def files(s): return sorted(p for p, folder, _ in walk(D) if not folder and not s.copied(p.parent))
    def copied(s, p): return any(q in s.copies for q in (p, *p.parents))
    def write(s, p, text=None):
        s.n += 1; p.write_bytes(b"%d:" % s.n + s.r.randbytes(s.r.choice((0, 1, 40, 5000))) if text is None else text)
        t = OLD + s.n * 1_234_567_800; os.utime(p, ns=(t, t)); return p.read_bytes()
    def begin(s): s.me.past.begin()
    def undo(s, **step): return undo.take(s.me, dict(do="undo", **step))
    def to(s, p, folder):                       # a free name there
        return Path(tidy.free(str(folder / p.name)))

    # what an agent does, noted by undo.files, folder, recycled and made
    def agent_moves(s):
        folder = s.r.choice(s.folders())
        if s.r.random() < .5:
            folder = folder / f"new {s.n} é"; s.n += 1; folder.mkdir(); undo.folder(s.host, folder)
        done = []
        for a in s.r.sample(s.files(), s.r.randint(1, 4)):
            b = s.to(a, folder); os.rename(a, b); done.append((a, b))
        undo.files(s.host, done, f"{len(done)} files that tidy moved", *["Put back what tidy moved"] * s.r.randint(0, 1))
    def agent_chain(s):                         # b makes room, then a takes its name
        a, b = s.r.sample(s.files(), 2); c = b.with_name(f"~{s.n}"); s.n += 1
        os.rename(b, c); os.rename(a, b); undo.files(s.host, [(b, c), (a, b)], "2 files")
    def agent_case(s):
        a = s.r.choice(s.files()); b = a.with_name(a.name.swapcase()); os.rename(a, b); undo.files(s.host, [(a, b)], a.name)
    def agent_moves_folder(s):
        a = s.r.choice(s.folders()[1:]); b = a.with_name(f"moved {s.n}"); s.n += 1; os.rename(a, b); undo.files(s.host, [(a, b)], a.name)
    def agent_deletes(s):
        gone = s.r.sample(s.files(), s.r.randint(1, 3)); system.recycle(*map(str, gone)); undo.recycled(s.host, gone)
    def agent_writes(s):
        new = [s.r.choice(s.folders()) / f"made {s.n} {i}.txt" for i in range(s.r.randint(1, 3))]; [s.write(p) for p in new]; undo.made(s.host, new, "the new files")
    # the same by his own words, through the files part of system.py
    def own(s, paths, **step): s.sys.found = [str(p) for p in paths]; s.sys.every = []; s.sys.do_file(dict(n=list(range(1, len(paths) + 1)), **step), None)
    def rename(s): s.own([s.r.choice(s.files())], how="rename", to=f"called {s.n} ß"); s.n += 1
    def rename_many(s): s.own(s.r.sample(s.files(), 3), how="rename", to=f"row {s.n} {{n}}"); s.n += 1
    def swap(s):
        a, b = map(str, s.r.sample(s.files(), 2)); s.sys.rename({}, [(a, b), (b, a)])
    def delete(s): s.own(s.r.sample(s.files() + s.folders()[2:3], 1), how="delete")
    def copy(s):
        a = s.r.choice(s.files() + s.folders()[1:]); b = s.to(a, D); s.copies.add(b); s.sys.carry(str(a), str(b), False)
    def move(s, over=False):
        a, folder = s.r.choice(s.files()), s.r.choice(s.folders()); b = folder / a.name
        if over: b = s.r.choice([p for p in s.files() if p != a])           # another file goes to the bin for it
        elif b.exists(): return
        with s.sys.noting({}, "moved") as did: s.sys.carry(str(a), str(b), True, did)
    def replace(s): s.move(True)
    def copy_over(s):
        a, b = s.r.sample(s.files(), 2); s.sys.carry(str(a), str(b), False)

    def act(s, n):
        for _ in range(n): s.begin(); s.r.choice(s.ACTS)(s)
    ACTS = [agent_moves, agent_chain, agent_case, agent_moves_folder, agent_deletes, agent_writes, rename, rename_many, swap, delete, copy, move, replace, copy_over]


def seen():
    """Everything there: names as they are written, bytes, and the date of each file."""
    return {p.relative_to(D).as_posix(): "folder" if folder else (p.read_bytes(), at) for p, folder, at in walk(D)}
def inside(*tops): return [p.read_bytes() for top in tops for p, folder, _ in walk(top) if not folder and not p.name.startswith("$I")]
def differ(a, b): return {k: (str(a.get(k))[:60], str(b.get(k))[:60]) for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def all_back():
    wrong = []
    for seed in range(12):
        w = World(seed); before = seen(); w.act(w.r.randint(3, 9)); between = seen(); r = w.undo(n="all")
        if seen() != before or not r[0] or between == before or w.undo() is not None: wrong.append((seed, differ(before, seen()), r))
    check("12 rows of things done to files, undo everything: every byte, name, folder and date as before", not wrong, wrong[:1])
def one_by_one():
    wrong = []
    for seed in range(100, 104):
        w = World(seed); steps = [seen()]
        while len(steps) < 8:
            w.act(1)
            if w.me.past.done and len(w.me.past.jobs()) == len(steps): steps.append(seen())
        for n in range(6, -1, -1):
            r = w.undo()
            if seen() != steps[n]: wrong.append((seed, n, differ(steps[n], seen()), r)); break
    check("4 rows undone one request at a time: after each one it is exactly as before that one", not wrong, wrong[:1])
def few():
    w = World(7); steps = [seen()]
    for act in (World.agent_moves, World.rename, World.delete, World.agent_deletes): w.begin(); act(w); steps.append(seen())
    r = w.undo(n=3); check("the last three of four: exactly those", r[0] and seen() == steps[1], r)
def kept_dates():
    w = World(8); p = w.files()[0]; rows = []
    for ns in (OLD, 946_684_800 * 10**9, 4_102_444_800 * 10**9 + 100, 1_700_000_000_123_456_700):
        os.utime(p, ns=(ns, ns)); was = p.stat().st_mtime_ns; w.begin(); system.recycle(str(p)); undo.recycled(w.host, [p]); w.undo(); rows.append(p.stat().st_mtime_ns == was)
    check("dates from 2000 to 2100 and parts of a second come back out of the bin", all(rows), rows)


# ---- he worked on in between ----------------------------------------------------
def his_hand(w, before):
    """Something he does himself after it. Gives {path: bytes} of new files of his."""
    now = [p for p in w.files() if p.relative_to(D).as_posix() not in before] or w.files()         # best of all what I had in my hands
    kind = w.r.choice(("new", "new", "edit", "delete", "rename", "in"))
    gone = [D / k for k, v in before.items() if v != "folder" and not (D / k).exists() and (D / k).parent.is_dir()]
    if kind == "new" and gone: p = w.r.choice(gone); return {p: w.write(p)}
    if kind == "in": p = w.r.choice(w.folders()) / f"his own {w.n}.txt"; return {p: w.write(p)}
    if kind == "edit": w.write(w.r.choice(now))
    elif kind == "rename" and now: p = w.r.choice(now); os.rename(p, p.with_name(f"his name {w.n}")); w.n += 1
    elif kind == "delete" and now: system.recycle(str(w.r.choice(now)))
    return {}
def meddled():
    lost, moved, silent, some = [], [], [], 0
    for seed in range(200, 220):
        w = World(seed); before = seen()
        w.ACTS = [a for a in World.ACTS if a not in (World.agent_moves_folder,)]            # a folder that goes back takes his new file along, and that is right
        w.act(w.r.randint(1, 5)); after, his = seen(), {}
        for _ in range(w.r.randint(1, 3)): his |= his_hand(w, before)
        had, his = sorted(inside(D, BIN)), {p: b for p, b in his.items() if p.is_file() and p.read_bytes() == b}
        r, has = w.undo(n="all"), sorted(inside(D, BIN))
        if had != has: lost.append((seed, len(had), len(has), r))
        if bad := [str(p) for p, b in his.items() if not p.is_file() or p.read_bytes() != b]: moved.append((seed, bad, r))
        away = sorted(before.keys() - seen().keys() - after.keys())       # what I moved and he did not get back. What only he touched is his own doing
        some += bool(away)
        if away and (r is None or r[0] or not r[1].strip()): silent.append((seed, away, r))
    check("20 rows with his own changes in between: nothing that was in a file is lost", not lost, lost[:2])
    check("  a new file of his stays where he put it, with what is in it", not moved, moved[:2])
    check(f"  and if something did not come back ({some} times), it is said", not silent and some > 3, silent[:2])
def in_the_way():
    w = World(1); a, b = w.files()[:2]; to = D / "one/away 1", D / "one/away 2"; old = a.read_bytes(), b.read_bytes()
    w.begin(); os.rename(a, to[0]); os.rename(b, to[1]); undo.files(w.host, [(a, to[0]), (b, to[1])], "2 files"); mine = w.write(a); r = w.undo()
    check("one of two has a new file in its place: that stays, the other goes back, and it names it", a.read_bytes() == mine and to[0].read_bytes() == old[0] and b.read_bytes() == old[1] and not r[0] and a.name in r[1] and "another" in r[1], r)
    w = World(2); a, b = w.files()[:2]; old = a.read_bytes(), b.read_bytes(); w.begin(); system.recycle(str(a), str(b)); undo.recycled(w.host, [a, b]); mine = w.write(a); r = w.undo()
    check("  the same out of the bin, where the old one still is", a.read_bytes() == mine and old[0] in inside(BIN) and b.read_bytes() == old[1] and not r[0] and "still in the Recycle Bin" in r[1], r)
    w = World(3); a = w.files()[0]; old = a.read_bytes(); w.begin(); system.recycle(str(a)); undo.recycled(w.host, [a]); w.write(a, b"his second one"); system.recycle(str(a)); r = w.undo()
    check("he deleted a later file of the same name himself: the one from then comes back, not his", r[0] and a.read_bytes() == old and b"his second one" in inside(BIN), r)
    w = World(4); a = w.files()[0]; b = D / "one/away"; w.begin(); os.rename(a, b); undo.files(w.host, [(a, b)], a.name); os.rename(b, a); was = seen(); r = w.undo()
    check("he put it back himself: nothing happens and nothing is claimed", seen() == was and "already" in r[1] and "Put back" not in r[1], r)
    w = World(5); a = w.files()[0]; b = D / "one/away"; w.begin(); os.rename(a, b); undo.files(w.host, [(a, b)], a.name); os.remove(b); r = w.undo()
    check("it is nowhere any more: said, by its name now", not r[0] and "away is not in one any more" in r[1], r)
    w = World(6); f = D / "new folder"; w.begin(); f.mkdir(); undo.folder(w.host, f); w.write(f / "his.txt"); w.undo()
    check("a folder made for it stays if something of his is in it", (f / "his.txt").exists())
def new_ones():
    for name, change in dict(longer=lambda p: w.write(p, b"longer than it was before"), same_size=lambda p: p.write_bytes(p.read_bytes()[::-1]), only_the_date=lambda p: os.utime(p, ns=(OLD, OLD))).items():
        w = World(9); p = [D / "one/new 1.txt", D / "one/new 2.txt"]; [w.write(x) for x in p]; w.begin(); undo.made(w.host, p, "the copies"); change(p[0]); had = p[0].read_bytes(); r = w.undo()
        check(f"two new files, one changed since ({name}): only the other goes to the bin, and he hears it", p[0].exists() and p[0].read_bytes() == had and not p[1].exists() and not r[0] and "You changed new 1.txt since" in r[1] and w.asked == ["Move new 2.txt to the Recycle Bin"], (r, w.asked))
    w = World(9); f = D / "copied"; (f / "deep").mkdir(parents=True); p = f / "deep/a.txt"; w.write(p, b"one"); w.begin(); undo.made(w.host, f, "the copy"); w.write(p, b"two"); r = w.undo()
    check("a new folder with a file in it saved again, just as long: it stays", p.exists() and p.read_bytes() == b"two" and not r[0] and "You changed copied since" in r[1] and not w.asked, r)
    w = World(9); p = D / "one/new.txt"; w.write(p); w.begin(); undo.made(w.host, p, "the copy"); data = p.read_bytes(); w.undo()
    check("a new file that goes is kept in the bin", not p.exists() and data in inside(BIN))
    w = World(9); a, b = D / "notes.txt", D / "other.txt"; w.write(a); w.write(b); w.begin(); undo.made(w.host, [a, b], "the copies")
    w.host.approve = lambda *args: bool(w.write(a, b"his edit")); r = w.undo()
    check("he saves one while the question is up: only the other goes", a.exists() and a.read_bytes() == b"his edit" and not b.exists() and not r[0] and "notes.txt" in r[1], r)
    for nested in (False, True):
        w = World(9); f = D / "copy"; p = f / "deep/note.txt" if nested else f
        p.parent.mkdir(parents=True, exist_ok=True); w.write(p, b"one"); stamp = p.stat().st_mtime_ns
        w.begin(); undo.made(w.host, f, "the copy")
        def replace(*args):
            other = D / "replacement.txt"
            w.write(other, b"two"); os.utime(other, ns=(stamp, stamp)); os.replace(other, p)
            return True
        w.host.approve = replace; r = w.undo()
        check(f"same size and date but a different file during approval (nested={nested}): it stays", p.exists() and p.read_bytes() == b"two" and p.stat().st_mtime_ns == stamp and not r[0] and "You changed copy since" in r[1] and not inside(BIN), r)
    w = World(9); f = D / "copy"; p = f / "empty"; p.mkdir(parents=True); w.begin(); undo.made(w.host, f, "the copy")
    def replace_folder(*args):
        os.rename(p, D / "previous"); p.mkdir()
        return True
    w.host.approve = replace_folder; r = w.undo()
    check("a replacement empty folder inside the copy while the question was up stays", p.is_dir() and not r[0] and not inside(BIN), r)
    w = World(9); a = w.write(D / "loose.txt") and D / "loose.txt"; f = D / "copied"; f.mkdir(); w.write(f / "a.txt"); os.utime(f, ns=(OLD, OLD)); before = seen()
    w.begin(); undo.made(w.host, f, "the copy"); w.begin(); os.rename(a, f / a.name); undo.files(w.host, [(a, f / a.name)], a.name); r = w.undo(n="all")
    check("a file that I moved into the new folder, undo everything: both go back, and nobody says that he changed it", r[0] and not f.exists() and seen() == {k: v for k, v in before.items() if not k.startswith("copied")}, r)
    for name, change in dict(new=lambda: w.write(f / "his.txt"), renamed=lambda: os.rename(f / "a.txt", f / "b.txt"), deleted=lambda: os.remove(f / "a.txt"), a_folder=lambda: (f / "his").mkdir()).items():
        w = World(9); f = D / "copied"; f.mkdir(); w.write(f / "a.txt"); w.begin(); undo.made(w.host, f, "the copy"); change(); was = seen(); r = w.undo()
        check(f"  but what he did in it himself still counts ({name}): it stays", seen() == was and not r[0] and "You changed copied since" in r[1] and not w.asked, r)
    w = World(9); f = D / "copied"; f.mkdir(); w.begin(); undo.made(w.host, f, "the copy"); os.rename(f, D / "kept"); f.mkdir(); r = w.undo()
    check("the new folder was empty and is called something else now, and his own empty one has its name: his stays", f.is_dir() and (D / "kept").is_dir() and not r[0] and not w.asked, r)


# ---- it does not work, or not all of it -------------------------------------------
@contextlib.contextmanager
def stuck(*names):
    """Windows does not let go of these."""
    real = os.rename
    def rename(a, b, **k):
        if {os.path.basename(a), os.path.basename(b)} & set(names): raise PermissionError(13, "held", str(a), 32)
        return real(a, b, **k)
    os.rename, was = rename, system.patient; system.patient = lambda do, wait=0: was(do, -1)
    try: yield
    finally: os.rename, system.patient = real, was
def halfway():
    w = World(20); before = seen(); three = w.files()[:3]; w.begin(); system.recycle(*map(str, three)); undo.recycled(w.host, three)
    with stuck(three[1].name, "$R" + [n for n in os.listdir(BIN) if n.startswith("$I") and system.origin(BIN / n) == str(three[1])][0][2:]): r = w.undo()
    mid = [p.exists() for p in three]; again = w.undo()
    check("one of three cannot leave the bin: the other two come, and he hears which and how many", mid == [True, False, True] and not r[0] and "Put back 2 of 3" in r[1] and three[1].name in r[1], (mid, r))
    check("  undo that once more brings the last one", again and again[0] and seen() == before and not w.me.past.done, again)
    w = World(21); before = seen(); three = [p for p in w.files()][:3]; w.sys.kept["done"].clear(); w.begin(); w.own(three, how="delete"); names_ = {system.origin(BIN / n): "$R" + n[2:] for n in os.listdir(BIN) if n.startswith("$I")}
    with stuck(names_[str(three[0])]): r = w.undo()
    check("the same for what he deleted by voice: it says which one stays", [p.exists() for p in three] == [False, True, True] and not r[0] and three[0].name in r[1] and "still in the Recycle Bin" in r[1], r)
    w = World(22); two = D / "gone"; two.mkdir(); a, b = two / "a.txt", D / "b.txt"; w.write(a); w.write(b); to = D / "one/a.txt", D / "one/b.txt"
    w.begin(); os.rename(a, to[0]); os.rename(b, to[1]); undo.files(w.host, [(a, to[0]), (b, to[1])], "2 files"); two.rmdir(); w.write(two, b"his file, where the folder was"); old = to[0].read_bytes(); r = w.undo()
    check("a file of his is where the folder was: it stays, so does the moved one, the other goes back", two.read_bytes() == b"his file, where the folder was" and to[0].read_bytes() == old and b.exists() and not r[0] and "a.txt stays in one" in r[1], r)
    w = World(23); two = D / "gone"; two.mkdir(); a, b = two / "a.txt", D / "one/a.txt"; w.write(a); w.begin(); os.rename(a, b); undo.files(w.host, [(a, b)], "a.txt"); two.rmdir(); r = w.undo()
    check("its folder is gone since: it is made again", r == (True, "Put back a.txt.") and a.exists(), r)
def no():
    for name, act in dict(moves=World.agent_chain, deletes=World.agent_deletes, own_delete=World.delete, own_rename=World.rename).items():
        w = World(30); before = seen(); w.begin(); act(w); was = seen(); w.host.said, w.me.goal = "what is the weather", ""; w.yes, w.asked[:] = False, []; r = w.undo(); left = seen() == was and not r[0] and "said no" in r[1] and len(w.asked) >= 1
        w.yes = True; w.undo(); check(f"he did not ask for it and says no ({name}): nothing moves; and with a yes later it all goes back", left and seen() == before, (r, w.asked, differ(before, seen())))
    for name in ("moved", "copied"):
        w = World(33); before = seen(); a = w.files()[0]; f = D / "made for it"; w.begin(); f.mkdir(); undo.folder(w.host, f)
        if name == "moved": os.rename(a, f / a.name); undo.files(w.host, [(a, f / a.name)], a.name)
        else: shutil.copy2(a, f); undo.made(w.host, f / a.name, "the copy")
        w.host.said, w.me.goal = "what is the weather", ""; w.yes = False; was = seen(); r = w.undo(); stays = seen() == was and r == (False, "You said no, so I left it."); w.yes = True; r = w.undo()
        check(f"no at first and yes later: the folder made for what was {name} goes too", stays and r[0] and seen() == before and not w.me.past.done, (stays, r, differ(before, seen())))
def retained_original():
    """A sharing error must not turn an existing file into a new one on retry."""
    import threading
    from unittest.mock import patch
    import workers
    own = TOP / "retry"
    own.mkdir()
    original = TOP / "report.txt"
    original.write_bytes(b"first")
    agent = types.SimpleNamespace(own=own, kept={}, changed=[], saving=threading.Lock(), save=lambda: None)
    with patch.object(shutil, "copy2", side_effect=PermissionError("in use")):
        try:
            workers.Worker.keep(agent, original)
        except PermissionError:
            pass
    check("a failed backup is not recorded as a newly created file", original not in agent.kept and not agent.changed)
    workers.Worker.keep(agent, original)
    original.write_bytes(b"later")
    workers.Worker.keep(agent, original)
    saved = agent.kept.get(original)
    check("retry keeps the first original exactly once", saved and saved.read_bytes() == b"first" and agent.changed == [original])
    new = TOP / "new.txt"
    workers.Worker.keep(agent, new)
    check("a missing file still needs no original", agent.kept[new] is None and agent.changed == [original, new])


def agent_held():
    """A file that is open in another program, and an agent is to move it."""
    import pc, workers
    w = World(34); own = TOP / "own"; own.mkdir(); f = D / "half"; f.mkdir(); w.write(f / "a.txt"); w.write(f / "z.txt"); a, b = [p for p in w.files() if p.parent != f][:2]; to = D / "away"; to.mkdir()
    agent = types.SimpleNamespace(own=own, looks=False, named=None, name="Tidy", changed=[], mine=lambda p: True, deed=dict, once=lambda s: None, team=types.SimpleNamespace(host=w.host)); w.begin(); was = seen()
    def move(*paths):
        try: return workers.Worker.do_move(agent, [{"from": str(p), "to": str(to / p.name)} for p in paths])
        except (OSError, pc.Trouble) as e: return e
    with open(a, "rb"): r = move(a)
    check("an agent moves a file that is open: it stays, and there is no second one", isinstance(r, Exception) and seen() == was and not w.me.past.done, (r, differ(was, seen())))
    with open(f / "z.txt", "rb"): r = move(f)
    check("  a folder with an open file in it: whole, in one place", ((f if isinstance(r, Exception) else to / "half") / "z.txt").exists() and (isinstance(r, Exception) or w.undo()[0]) and seen() == was, (r, differ(was, seen())))        # Windows refuses it, wine does not
    with open(b, "rb"): r = move(a, b)
    check("  the second of two is open: the first is moved, and undo brings it back", isinstance(r, Exception) and (to / a.name).exists() and not (to / b.name).exists() and w.undo()[0] and seen() == was, (r, differ(was, seen())))
    real = os.rename
    def far(x, y, **k):
        if str(x) != str(y): raise OSError(errno.EXDEV, "another drive", str(x), 17)           # onto itself it goes, as on Windows, unless it is open
        return real(x, y)
    os.rename = far
    try:
        with open(a, "rb"): r = move(a)
        check("  to another drive, where it has to be copied: no second one either", isinstance(r, Exception) and seen() == was, (r, differ(was, seen())))
        r = move(a, f); check("  and what is not open arrives there", r == "Moved 2, checked." and (to / a.name).exists() and (to / "half/z.txt").exists() and not a.exists() and not f.exists(), r)
    finally: os.rename = real
def ages():
    w = World(31); before = seen(); w.begin(); w.agent_deletes(); was = seen(); d = w.me.past.done[0]; d.at -= 700; none = w.undo(); same = seen() == was
    check("after eleven minutes 'undo that' is not about files any more, but 'put the files back' is", none is None and same and w.undo(what="files")[0] and seen() == before)
    w = World(31); w.begin(); w.agent_deletes(); w.me.past.done[0].at -= 86_500; check("  and the day after neither", w.undo(what="files") is None)
def found_again():
    w = World(32); a, b = w.files()[:2]; to = D / "one/away é"; w.begin(); os.rename(a, to); undo.files(w.host, [(a, to)], a.name); w.sys.found = [str(to), str(b)]; w.sys.files.dirty.clear(); w.undo()
    check("the list of files he was shown follows, and both folders are looked through again", w.sys.found == [str(a), str(b)] and {str(a.parent), str(to.parent)} <= set(map(str, w.sys.files.dirty)), w.sys.found)


# ---- deeds.py: what was changed in a folder ---------------------------------------
def folder_facts():
    real, deeds.git = deeds.git, lambda *a: None            # lab/check.py keeps its temp folder inside the project, and this is about a folder without git
    try: plain_folder()
    finally: deeds.git = real


def plain_folder():
    r, F, now = random.Random(5), TOP / "work", int(time.time()); F.mkdir(); wrong = []; want = {}
    for i in range(45):
        p = F.joinpath(*r.sample(["src", "ü ö", ".git", "node_modules", "docs", "__pycache__", "venv"], r.randint(0, 2)), f"{i} {r.choice(NAMES)}"); p.parent.mkdir(parents=True, exist_ok=True)
        n = r.choice((0, 1, 2, 30)); p.write_bytes(b"x\n" * n if i % 5 else b"a\0b\n"); t = now + r.choice((-90_000, -5000, 5000, 90_000)); os.utime(p, (t, t))
        want[p.relative_to(F).as_posix()] = t, n if i % 5 else None, bool(deeds.SKIP & set(p.relative_to(F).parts[:-1]))
    for since in (now - 50_000, now - 2000, now + 2000, now + 50_000, now + 200_000):
        lines = lambda n: "" if n is None else f", {n} line{'s' * (n != 1)}"
        expect = {k: "new" + lines(n) if (F / k).stat().st_ctime >= since - 2 else "changed" for k, (t, n, skip) in want.items() if t >= since and not skip}; did = deeds.changes(F, since)
        if did != dict(files=expect, before=0, git=False, base="", branch="", commits=[]): wrong.append((since - now, differ(expect, did["files"])))
    check("a folder without git: what was written since, new or changed, how many lines, and not what tools keep there", not wrong, wrong[:1])
    edge = TOP / "edge"; edge.mkdir(); (edge / "in").write_text("x"); (edge / "out").write_text("x"); os.utime(edge / "in", (now + 8, now + 8)); os.utime(edge / "out", (now + 7, now + 7))
    check("  two seconds of doubt, and no more", set(deeds.touched(edge, now + 10)) == {"in"})
    wrong = []
    for data, want_ in ((b"", ", 0 lines"), (b"a", ", 1 line"), (b"a\n", ", 1 line"), (b"a\r\nb", ", 2 lines"), (b"\xff\xfe\n\n", ", 2 lines"), (b"a\0", ""), (b"\n" * 999_999, ", 999999 lines"), (b"\n" * 1_000_000, "")):
        (edge / "in").write_bytes(data); got = deeds.lines(edge / "in"); got == want_ or wrong.append((data[:9], got))
    check("lines are counted, and what is no text or too big is not", not wrong and deeds.lines(edge / "none") == "" and deeds.stamp(edge / "none") == 0, wrong)
def git_facts():
    F, now, real = TOP / "repo", int(time.time()), deeds.git; (F / "a b").mkdir(parents=True); (F / "node_modules").mkdir()
    for name, at in {"a b/tab\tname.py": 0, "old.txt": -9000, "写真.png": 0, "new ü.txt": 0, "node_modules/x.js": 0, "added.py": 0, "kept.py": -9000}.items():
        try: (F / name).write_bytes(b"1\n2\n3\n")
        except OSError: continue                # Windows has no tab in a name
        os.utime(F / name, (now + at,) * 2)
    said = {("rev-parse", "--git-dir"): ".git\n", ("rev-parse", "--verify"): "head\n", ("rev-list",): "base\n", ("ls-files",): "new ü.txt\0node_modules/x.js\0", ("branch",): "work\n", ("log",): "One\nTwo\n",
            "--name-only": "kept.py\0", "--diff-filter=A": "added.py\0", "--numstat": "3\t1\ta b/gone.py\0" "2\t0\told.txt\0" "-\t-\t写真.png\0" "3\t0\tadded.py\0" "5\t6\tkept.py\0"}
    deeds.git = lambda folder, *a: next((v for k, v in said.items() if isinstance(k, tuple) and a[:len(k)] == k), None) or next(v for k, v in reversed(said.items()) if k in a)
    try: did = deeds.changes(F, now - 60)
    finally: deeds.git = real
    want = {"a b/gone.py": "deleted", "写真.png": "changed", "added.py": "new, 3 lines", "kept.py": "+5 -6", "new ü.txt": "new, 3 lines"}
    check("from git: deleted, changed, new, committed since, and what was changed before counts apart", did == dict(files=want, before=1, git=True, base="base", branch="work", commits=["One", "Two"]), did)
def told_facts():
    files = {f"f{i}.py": how for i, how in enumerate(["+1 -1", "new, 900 lines", "deleted", "+40 -60", "changed"] + ["+2 -1"] * 10)}; got = deeds.listed(dict(files=files)).splitlines()
    check("the biggest changes first, and how many more there are", got[:2] == ["- f1.py (new, 900 lines)", "- f3.py (+40 -60)"] and len(got) == 13 and got[-1] == "- and 3 more files" and "more" not in deeds.listed(dict(files=files), 15) and deeds.listed(dict(files={})) == "", got)
    F = TOP / "said"; (F / "src").mkdir(parents=True); (F / "src/real.py").write_text(""); did = dict(git=True, files={"lib/Listed.ts": "new"})
    text = "I wrote src/real.py, listed.ts and made_up.py; made_up.py works. See https://example.com/page.html, v1.2, src\\ghost.md."
    check("a file that is nowhere is marked, once, and links and numbers are left alone", deeds.absent(text, F, did) == text.replace("made_up.py;", "made_up.py (not in the folder);").replace("ghost.md", "ghost.md (not in the folder)"), deeds.absent(text, F, did))
    check("  without git nothing is marked", deeds.absent(text, F, dict(git=False, files={})) == text)


try:
    for part in (all_back, one_by_one, few, kept_dates, meddled, in_the_way, new_ones, halfway, no, retained_original, agent_held, ages, found_again, folder_facts, git_facts, told_facts):
        try: part()
        except Exception as e:
            import traceback; traceback.print_exc(); check(part.__name__, False, repr(e))
finally: shutil.rmtree(TOP, True)
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
