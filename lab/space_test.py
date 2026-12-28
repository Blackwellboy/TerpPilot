"""space.py: what fills the disk, what is there twice, what starts with Windows. Practice folders, a practice registry in a file, no window, no model.

    python lab/space_test.py            everything
    python lab/space_test.py real C [end]    only looks: how far a count of a real drive gets in 6 seconds, and with end what it takes in all. No names are printed
    python lab/space_test.py plan       the real planner with the full prompt: which step does it take?
"""
import ctypes, hashlib, os, random, shutil, subprocess, sys, tempfile, threading, time, types, winreg, zipfile
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import pywintypes, win32file
import host, pilot, pc, reflex, space, system, undo

if sys.argv[1:2] == ["real"]:
    root = sys.argv[2][0] + ":\\"; used = shutil.disk_usage(root).used; late = []
    def tick():
        while True: t = time.perf_counter(); time.sleep(.002); late.append(time.perf_counter() - t - .002)
    threading.Thread(target=tick, daemon=True).start(); t = time.perf_counter(); n = space.Count(root); done = n.wait(6); t = time.perf_counter() - t; top = n.top(); n.halt = sys.argv[3:] != ["end"]; late.sort()
    print(f"{t:.1f} s: {n.root.size / 2**30:.0f} of {used / 2**30:.0f} GB counted, {'all' if done else 'not all'}; the first five places explain {sum(x for _, x in top) / 2**30:.0f} GB; another thread waited {1000 * late[int(len(late) * .99)]:.1f} ms at most in 99 of 100 cases, {1000 * late[-1]:.0f} ms once")
    if not n.halt:
        import psutil; n.calm = True; t = time.perf_counter(); done = n.wait(240); print(f"{time.perf_counter() - t:.0f} s more, with pauses: {n.root.size / 2**30:.0f} GB, {'all' if done else 'not all'}; {len({p for p, _ in top} & {p for p, _ in n.top()})} of the first five were right after 6 s; the program holds {psutil.Process().memory_info().rss / 2**20:.0f} MB")
    sys.stdout.flush(); os._exit(0)

if sys.argv[1:] == ["plan"]:
    import importlib, inspect, json, steps; from brain import ClaudeBrain, DEFAULT
    b = ClaudeBrain(DEFAULT, steps.wording(pilot.SYSTEM + pilot.DESK, False) + "".join("\n\n" + inspect.cleandoc(getattr(importlib.import_module(n), k).PROMPT) for n, k in host.ADDONS.items()) + "\n\nWhich step fits:\n" + "\n".join("- " + x for _, x in host.FITS)); b.ask("Warm up. Reply with the word ok only."); right = 0
    view = 'Window: "Notes"\n[3] button "New note"\n[4] edit "Note"\nOpen windows:\n{"window": 1, "app": "Notes.exe", "title": "Notes", "current": true}\nStarts with Windows: Discord, Steam, Epic Games Launcher; switched off: Zoom'
    ASKS = [("Ugh, Windows keeps telling me I have no room left, what is hogging everything?", dict(act="full")), ("I think I have loads of the same photos lying around, can you sort that out?", dict(act="copies")), ("Booting this thing takes ages, what is to blame?", dict(act="startup")), ("I never use the Epic launcher, make it not come up every time I start the PC", dict(act="startup", to="off")),
            ("Can you make a bit of room on this laptop?", dict(act="free")), ("Neither Discord nor Steam should start by themselves any more", dict(act="startup", to="off")), ("Tidy up my downloads folder", None), ("How much memory is Chrome using?", None)]
    for said, want in ASKS:
        r = b.ask(f"Goal: {json.dumps(said)}\n\n{view}"); mine = [json.loads(x) for x in r["text"].splitlines() if x.startswith('{"do":"space"')]
        ok = not mine if want is None else len(mine) >= 1 and all(mine[0].get(k) == v for k, v in want.items()); right += ok; print("ok   " if ok else "BAD  ", said, "->", " ".join(r["text"].split())[:220], flush=True)
    b.close(); print(f"{right}/{len(ASKS)}"); sys.stdout.flush(); os._exit(right < len(ASKS))

failed, ROOT = [], Path(os.path.realpath(tempfile.mkdtemp(prefix="space-", dir=os.environ.get("TERPPILOT_OUT") or ("appdata" in tempfile.gettempdir().casefold() and Path(__file__).resolve().parents[1]) or None))); D = ROOT / "home"
os.environ.update(USERPROFILE=str(D), LOCALAPPDATA=str(D / "AppData/Local"), APPDATA=str(D / "AppData/Roaming"))         # his home is in here, and programs keep out of AppData, so this is not in there
def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" and not ok else ""), flush=True); ok or failed.append(name)
def refuses(f, says):
    try: f()
    except (pc.Trouble, pilot.No, pilot.Unsure) as e: return type(e).__name__ if says in str(e) else print("   it said:", e)
def put(path, data, age=86400):
    p = D / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data); made = pywintypes.Time(time.time() - age)
    h = win32file.CreateFile(str(p), 0x100, 7, None, 3, 0, None); win32file.SetFileTime(h, made, made, made); h.close(); return p
def tree(): return {str(p.relative_to(D)): hashlib.md5(p.read_bytes()).hexdigest() for p in D.rglob("*") if p.is_file()}
class Quiet:
    past, now = [], ("nothing", 0)
    def __getattr__(s, n): return lambda *a: None
class Host(host.Host):              # the real way from his words to the step, and he answers only here
    def __init__(s, data): s.terppilot_ = types.SimpleNamespace(past=undo.Past(), report="", check=lambda: None); s.said_, s.yes, s.cards, s.spoke, s.addons, s.failed, s.data, s.seen, s.meanwhile = "", True, [], [], {}, {}, Path(data), {}, None; s.desktop = types.SimpleNamespace(only=set(), numbers={}, front=None, allowed=lambda p: True)
    terppilot, said, live = property(lambda s: s.terppilot_), property(lambda s: s.said_), True
    def approve(s, what, item="", many=()): s.cards.append((what, item, list(many))); s.meanwhile and s.meanwhile(); return s.yes
    def say(s, text, exact=False): s.spoke.append(text)
    def log(s, *a, **k): print("     log", a, k)

# a registry of our own, in a file: nothing of his is read or written
adv, hive = ctypes.WinDLL("advapi32"), ctypes.c_void_p()
assert not adv.RegLoadAppKeyW(str(ROOT / "hive"), ctypes.byref(hive), 0xF003F, 0, 0); REG = hive.value
for key in ("user", "machine"): winreg.CreateKey(REG, key)
USER, MACHINE = (winreg.OpenKey(REG, x, 0, winreg.KEY_ALL_ACCESS) for x in ("user", "machine"))
def reg(root, key, name, value, kind=winreg.REG_SZ):
    with winreg.CreateKey(root, key) as x: winreg.SetValueEx(x, name, 0, kind, value)
def dump(root, key=""):
    with winreg.OpenKey(root, key) as x: a, b, _ = winreg.QueryInfoKey(x); vals = [winreg.EnumValue(x, i) for i in range(b)]; kids = [winreg.EnumKey(x, i) for i in range(a)]
    return key, vals, [dump(root, f"{key}\\{n}".strip("\\")) for n in kids]
def sweep():                        # takes the test's own files out of the Recycle Bin again, and only those
    for path, note in system.bin_notes(ROOT.drive, 5000).items():
        if path.startswith(str(ROOT).casefold() + "\\"): note.with_name("$R" + note.name[2:]).unlink(True); note.unlink(True)

FOLDERS = ("downloads", "documents", "pictures", "videos", "desktop"); PLACES = {n: [D / n.capitalize()] for n in FOLDERS}; [p[0].mkdir(parents=True) for p in PLACES.values()]
startup = [ROOT / "start mine", ROOT / "start all"]; [p.mkdir() for p in startup]
H = Host(ROOT / "data"); H.data.mkdir(); S = H.addons["space"] = space.Space(H, space.Startup(USER, MACHINE, startup)); F = H.addons["system"] = system.System(H, Quiet(), Quiet(), Quiet(), PLACES, wait=0, used=ROOT / "recent"); [e.wait(20) for e in F.files.ready.values()]
def ask(said): H.said_, H.terppilot.report = said, ""; step = H.quick(said, None); assert step and step["do"] == "space", (said, step); return S.serve(step, None), step
def back(): d = H.terppilot.past.done[-1]; H.terppilot.past.drop(d); H.said_ = "undo that"; return d.back()

def edited_twins():
    from unittest.mock import patch
    for n in (900, 200_000):
        twins = space.Twins()
        a, b = ROOT / f"copy-{n}.png", ROOT / f"keep-{n}.png"
        for path in (a, b):
            path.write_bytes(b"x" * n)
            twins.mark(path, n > twins.ENDS)
        times = {path: path.stat() for path in (a, b)}
        if not twins.same(a, b):
            return False
        for changed in ((a,), (b,), (a, b)):
            for path in changed:
                with path.open("r+b") as f:
                    f.seek(n // 2)
                    f.write(b"y")
                os.utime(path, ns=(times[path].st_atime_ns, times[path].st_mtime_ns))
            if twins.same(a, b):
                return False
            for path in changed:
                path.write_bytes(b"x" * n)
                os.utime(path, ns=(times[path].st_atime_ns, times[path].st_mtime_ns))
            if not twins.same(a, b):
                return False
        with patch.object(undo, "file_digest", side_effect=OSError("read failed")):
            if twins.same(a, b):
                return False
        twins.halt = True
        if twins.same(a, b):
            return False
    return True

try:
    check("even with the same size and dates, an edit to either copy or both keeps them out of the bin", edited_twins())
    # ---- his words -------------------------------------------------------------
    WORDS = {"My disk is full": dict(act="full"), "My C drive is almost full.": {"act": "full", "in": "c drive"}, "I'm running out of space": dict(act="full"), "what's eating my space?": dict(act="full"), "What is taking up all my disk space?": dict(act="full"),
             "what's taking up so much space in my downloads folder": {"act": "full", "in": "downloads"}, "what takes up the most space on my PC?": dict(act="full"), "what's eating my disk": dict(act="full"), "show me the biggest files in videos": {"act": "full", "in": "videos"}, "where did all my storage go?": dict(act="full"),
             "free up some space": dict(act="free"), "Find duplicate pictures.": dict(act="copies", kind="picture"), "do I have any duplicate photos in my downloads?": {"act": "copies", "kind": "photo", "in": "downloads"}, "delete the duplicate files": dict(act="copies"), "which files do I have twice?": dict(act="copies"),
             "What slows down the start?": dict(act="startup"), "why does my PC take so long to start?": dict(act="startup"), "why does my computer take forever to boot up": dict(act="startup"), "what starts with Windows?": dict(act="startup"), "which programs open automatically": dict(act="startup"),
             "stop Discord from opening when I turn on my PC": dict(act="startup", app="discord", to="off"), "disable Steam at startup": dict(act="startup", app="steam", to="off"), "don't let Epic Games Launcher start with windows": dict(act="startup", app="epic games launcher", to="off"), "let discord start with windows again": dict(act="startup", app="discord", to="on")}
    got = {x: H.quick(x, None) for x in WORDS}; bad = {x: got[x] for x, want in WORDS.items() if got[x] != dict(want, do="space")}; check(f"{len(WORDS)} ways to ask are understood without a model", not bad, bad)
    OTHER = ["what's eating my memory", "how much space do I have left", "remove duplicates", "remove the duplicate rows", "clean up my downloads", "open startup settings", "is my inbox full", "what's this page about", "my drive", "stop it from opening automatically", "stop the video", "make this full", "go full screen", "turn off the lights at login", "find my last download", "what's using my cpu", "delete the file", "press space"]
    bad = [x for x in OTHER if (H.quick(x, None) or {}).get("do") == "space" and x != "turn off the lights at login"]; check("and what is something else stays that", not bad, bad)
    t = time.perf_counter(); [S.quick(reflex.plain(x), None) for x in OTHER * 20]; ms = 1000 * (time.perf_counter() - t) / len(OTHER) / 20; check("under 1 ms per request", ms < 1, ms)

    # ---- twice: the scout's test. 500 files, 40 planted copies in 10 groups, 3 near misses ------
    r = random.Random(7); one = lambda i, n=0: r.randbytes(n or 3000 + i)
    for i in range(447): put(f"{('Pictures/Rome', 'Pictures/Übung 数', 'Downloads', 'Documents', 'Desktop')[i % 5]}/pic {i}.jpg", one(i))
    first = [one(0, 200_000 + g if g % 2 else 900 + g) for g in range(10)]
    for g, data in enumerate(first):
        put(f"Pictures/Trip/first {g}.png", data, 90 * 86400)
        for n in range(4): put((f"Pictures/Trip/first {g} ({n + 1}).png", f"Downloads/IMG_{g}.png", f"Desktop/new/写真 {g}.PNG", f"Documents/a{g}/first {g}.png")[n], data, 86400 * (n + 1))
    big = bytearray(one(0, 400_000)); put("Pictures/near a.jpg", bytes(big)); big[200_000] ^= 1; put("Pictures/near b.jpg", bytes(big)); big[200_000] ^= 1; big[5] ^= 1; put("Pictures/near c.jpg", bytes(big))
    check("500 files are there", len(tree()) == 500, len(tree())); was = tree()
    H.yes = False; said, _ = ask("Find duplicate pictures."); what, _, many = H.cards[-1]
    check("40 of 40 copies, no near miss, and he sees every one before his yes", "I found 40 copies" in said and len(many) == 40 and "40 copies" in what and "one of each stays" in what and not any("near" in x for x in many), (said, what, len(many)))
    check("a no changes nothing", tree() == was and "left everything" in said)
    H.yes = True; said, step = ask("find duplicate pictures"); now = tree()
    check("a yes: exactly those 40 are gone, the first ones stay", len(now) == 460 and all(f"Pictures\\Trip\\first {g}.png" in now for g in range(10)) and "Done: 40 files in the Recycle Bin" in said, (len(now), said))
    check("they are in the Recycle Bin, and he is told that this frees nothing yet", len([p for p in system.bin_notes(ROOT.drive, 5000) if p.startswith(str(D).casefold())]) == 40 and "once you empty the bin" in said)
    real, gone = Path.read_bytes, []
    def vanishes(p):                        # another program takes one note out between the look into the bin and the reading
        if p.name.startswith("$I") and not gone: gone.append(p); raise FileNotFoundError(str(p))
        return real(p)
    Path.read_bytes = vanishes; left = [p for p in system.bin_notes(ROOT.drive, 5000) if p.startswith(str(D).casefold())]; Path.read_bytes = real
    check("one that leaves the bin at this moment hides none of the others", len(left) >= 39 and gone, len(left))
    first_, second_ = {}, {}; twice = put("Documents/twice.txt", b"the draft"); system.recycle(str(twice), notes=first_); put("Documents/twice.txt", b"the good one"); then_ = time.time()
    with F.noting({}, "deleted") as did: system.recycle(str(twice), notes=second_); did.append(["bin", str(twice), second_[str(twice)]])
    H.terppilot.past.drop(H.terppilot.past.done[-1])
    row_ = F.kept["done"][-1]; which = system.binned(str(twice), second_[str(twice)]); check("two from one place in the bin: each has a note of its own", first_ and second_ and first_ != second_ and which and which.name == second_[str(twice)], (first_, second_))
    def held(p):                            # the newer one's note is open in another program
        if p == which: raise PermissionError(13, "in use", str(p))
        return real(p)
    Path.read_bytes = held; x_ = system.binned(str(twice)); y_ = F.returned(row_); Path.read_bytes = real
    check("while the newer one is held, the older does not come back instead of it", x_ is None and y_[0] == [str(twice)] and not twice.exists() and "still in the Recycle Bin" in y_[1][0], (x_, y_))
    thing = which.with_name("$R" + which.name[2:]); aside = [p.with_name("x" + p.name) for p in (which, thing)]; os.rename(which, aside[0]); os.rename(thing, aside[1])
    y_ = F.returned(row_); check("the newer one is gone from the bin: the draft does not come back instead of it", y_[0] == [str(twice)] and not twice.exists(), y_)
    legacy = dict(row_, at=then_ + 100, did=[["bin", str(twice)]]); y_ = F.returned(legacy); check("written down by an earlier version, without its note: one that lay there before is not it", y_[0] == [str(twice)] and not twice.exists(), y_)
    os.rename(aside[0], which); os.rename(aside[1], thing); y_ = F.returned(row_); check("there again: it is the good one that comes back", not y_[0] and twice.read_bytes() == b"the good one", y_); twice.unlink()
    three = [put(f"Documents/held {i}.txt", b"%d" % i) for i in range(3)]; system.recycle(*map(str, three)); mine_, H.terppilot.past = H.terppilot.past, undo.Past(); undo.recycled(H, three); shut, move = [str(three[1])], os.rename
    def holds(a, b):                        # one of the three stays open in another program
        if str(b) in shut: raise PermissionError(13, "in use", str(a))
        return move(a, b)
    me_, os.rename = types.SimpleNamespace(past=H.terppilot.past, check=lambda: None), holds; a_ = undo.take(me_, {}); there_ = [p.exists() for p in three]; shut.clear(); b_ = undo.take(me_, {}); os.rename, H.terppilot.past = move, mine_
    check("one of three is held: the others are back, and undo once more brings that one", there_ == [True, False, True] and not a_[0] and "2 of 3" in a_[1] and "held 1.txt is still in the Recycle Bin" in a_[1] and b_[0] and all(p.exists() for p in three), (a_, there_, b_))
    for p in three: p.unlink(True)
    which = system.binned(str(twice), first_[str(twice)]); check("and the draft is still in there", which is not None)
    seen_, move = [], os.rename
    def moment(do, *a):                     # File Explorer or a virus scanner looks into it for a moment
        if str(which.name)[2:] in str(a[0]) and len(seen_) < 6: seen_.append(a); raise PermissionError(13, "in use", str(a[0]))
        return do(*a)
    Path.read_bytes, os.rename = lambda p: (len(seen_) < 3 and moment(real, p)) or real(p), lambda *a: moment(move, *a); y_ = F.returned(dict(row_, did=[["bin", str(twice), which.name]])); Path.read_bytes, os.rename = real, move
    check("one that is held only for a moment comes back all the same", not y_[0] and len(seen_) == 6 and twice.read_bytes() == b"the draft", (y_, len(seen_))); twice.unlink(True)
    which.with_name("$R" + which.name[2:]).unlink(True); which.unlink(True)
    check("the words are told as they are, by voice as well", H.terppilot.report == said and step["aloud"] and step.get("book"))
    back(); check("one undo: 40 of 40 are back, byte for byte", tree() == was)
    check("the second look says there is nothing", (ask("find duplicate pictures"), "none is there twice" in ask("find duplicate pictures")[0])[1]); back(); check("and that comes back as well", tree() == was)
    def edit(): put("Downloads/IMG_1.png", b"he drew on it"); (D / "Pictures/Trip/first 2.png").unlink(); H.held = open(D / "Downloads/IMG_3.png", "rb")
    H.meanwhile = edit; said, _ = ask("find duplicate pictures"); H.held.close(); H.meanwhile = None; now = tree()
    check("what he changed, moved or has open while the question stood stays", (D / "Downloads/IMG_1.png").read_bytes() == b"he drew on it" and all(x in now for x in (r"Downloads\IMG_2.png", r"Downloads\IMG_3.png", r"Pictures\Trip\first 2 (1).png")) and "34 files" in said and "6 files stayed" in said, said)
    back(); check("undo brings the rest back", len(tree()) == 499)
    put("Pictures/Backup 2024/first 0.png", first[0]); put("Documents/site/package.json", b"{}"); put("Documents/site/logo.png", first[0]); os.link(D / "Pictures/Trip/first 0.png", D / "Pictures/linked.png"); put("Pictures/just now.png", first[0], 0)
    ask("find duplicate pictures"); lines = "\n".join(H.cards[-1][2]); check("a backup, a project, a second name of one file and one that just came in are left alone", not any(x in lines for x in ("Backup 2024", "in site", "linked.png", "just now.png")) and lines.count("the same as") >= 30, lines[-300:]); back()
    n = len(H.cards); check("a drive or a project is refused", refuses(lambda: S.serve({"do": "space", "act": "copies", "in": ROOT.drive[0] + " drive"}, None), "Windows and your programs") and refuses(lambda: S.serve({"do": "space", "act": "copies", "in": str(D / "Documents/site")}, None), "a project") and len(H.cards) == n)
    H.said_ = "do any of my videos exist twice"; check("a brain's step takes the kind from his own words", "video in" in S.serve(dict(do="space", act="copies"), None) or "0 videos in" in H.terppilot.report, H.terppilot.report)
    H.said_ = ""; real = put("Pictures/Album/only one.png", one(0, 70_001), 9e6); other = ROOT / "moved"; subprocess.run(["cmd", "/c", "mklink", "/J", str(other), str(D / "Pictures/Album")], capture_output=True, creationflags=0x08000000); PLACES["videos"].append(other); F.files.roots.append(str(other))
    n = len(H.cards); S.serve(dict(do="space", act="copies", kind="picture"), None); check("one file that two folders lead to is no copy of itself", (other / real.name).exists() and "only one" not in "\n".join(H.cards[-1][2]) and len(H.cards) > n, H.cards[-1][2]); back(); PLACES["videos"].pop(); F.files.roots.pop(); os.rmdir(other)
    (D / "Documents/.git").mkdir(); ask("find duplicate pictures"); lines = "\n".join(H.cards[-1][2]); check("Documents that are a project are left out, the rest is looked at", "the same as" in lines and "in a1," not in lines, lines[-300:]); back(); (D / "Documents/.git").rmdir()
    old = put("Downloads/tool setup.msi", one(0, 5000), 60 * 86400)
    H.yes = False; said, _ = ask("free up some space"); check("free up space: copies and old installers in one plan", any("tool setup.msi" in x and "an old installer" in x for x in H.cards[-1][2]) and any("the same as" in x for x in H.cards[-1][2]) and "one of each" not in H.cards[-1][0], H.cards[-1][0]); H.yes = True
    archive = D / "Downloads/ForCleanup/contract.zip"
    archive.parent.mkdir()
    with zipfile.ZipFile(archive, "w") as z: z.writestr("terms.txt", b"before")
    put("Downloads/ForCleanup/contract.zip", archive.read_bytes())
    terms = put("Downloads/ForCleanup/contract/terms.txt", b"before")
    F.files.places["downloads"].append(archive.parent)
    H.meanwhile = lambda: terms.write_bytes(b"edited")
    try:
        result = refuses(lambda: S.serve({"do": "space", "act": "free", "in": str(archive.parent)}, None), "nothing was moved")
        check("free space keeps the original when the extracted text changes during approval", result and any("contract.zip" in line and "already unpacked" in line for line in H.cards[-1][2]) and archive.exists() and terms.read_bytes() == b"edited", result)
    finally:
        H.meanwhile = None
        F.files.places["downloads"].pop()
        archive.unlink(missing_ok=True); terms.unlink(); terms.parent.rmdir(); archive.parent.rmdir()
    for i in range(700): put(f"Pictures/many/{'long name ' * 8}{i} (1).png", first[1])
    ask("find duplicate pictures"); long = "\n".join(H.cards[-1][2]); check("a list too long for the card: the yes is only for what is on it", len(long) <= 28000 and "can go after these" in H.terppilot.report, (len(long), H.terppilot.report)); back(); shutil.rmtree(D / "Pictures/many")

    # ---- the disk. All of it stays far under 200 MB: a full drive stops everybody who works on this PC ------
    space.BIG = 1 << 20; put("Videos/Captures/film.mkv", b"\1" * (12 << 20)); put("Videos/clip.mp4", b"\1" * (6 << 20)); put("Documents/notes/a.txt", b"x" * 9000); sparse = D / "Documents/image.vhdx"
    h = win32file.CreateFile(str(sparse), 0x40000000, 0, None, 2, 0, None); win32file.DeviceIoControl(h, 0x900C4, None, 0); win32file.SetFilePointer(h, 4096, 0); win32file.SetEndOfFile(h); h.close()
    if win32file.GetFileAttributes(str(sparse)) & 0x200:            # only once it is certain that it takes no room
        h = win32file.CreateFile(str(sparse), 0x40000000, 0, None, 3, 0, None); win32file.SetFilePointer(h, 100 << 20, 0); win32file.SetEndOfFile(h); h.close()
    takes = win32file.GetCompressedFileSize(str(sparse)); check("the practice image is 100 MB of nothing", takes < 1 << 20 and sparse.stat().st_size == 100 << 20, (takes, sparse.stat().st_size))
    real = sum(p.stat().st_size for p in D.rglob("*") if p.is_file() and p.suffix != ".vhdx" and p.name != "linked.png")
    os.link(D / "Videos/clip.mp4", D / "Desktop/clip again.mp4"); subprocess.run(["cmd", "/c", "mklink", "/J", str(D / "Desktop/loop"), str(D)], capture_output=True, creationflags=0x08000000); loop = (D / "Desktop/loop").exists()
    c = space.Count(str(D)); c.wait(20); loop and os.rmdir(D / "Desktop/loop"); sparse.unlink()
    check("sizes: a link in a circle, two names of one file and an empty disk image are counted right", loop and .9 * real <= c.root.size < real * 1.03 + 2e6, (real, c.root.size))
    said, _ = ask("what's taking up space in my videos"); check("a folder: what is in it, and his biggest files with numbers", "Videos holds 18 MB" in said and "Captures in Videos with 12 MB" in said and "1. film.mkv with 12 MB" in said, said)
    from unittest.mock import patch
    candidate = D / "Videos/Captures/film.mkv"
    inventory = space.Count(str(D), hands=0)
    with patch.dict(os.environ, {"ProgramFiles": str(D / "Programs")}), patch.object(space, "rows", return_value=[(f"clip {i}.mp4", space.BIG * 2, 0, False) for i in range(321)]):
        inventory.read(str(D / "Programs"), inventory.root, None)
    with patch.object(space, "rows", return_value=[(candidate.name, space.BIG, 0, False)]):
        inventory.read(str(candidate.parent), inventory.root, None)
        check("program files count toward usage without evicting his biggest video", inventory.root.size == 643 * space.BIG and inventory.files() == [(space.BIG, str(candidate))])
    space.BIG, S.count = 1 << 12, None; put("Videos/holiday.mp4", b"\1" * 8192); [put(f"Videos/{x}", b"\1" * 12288) for i in range(160) for x in (f"game/part {i}.pak", f"steamapps/common/scene {i}.mp4")]
    said, _ = ask("show me the biggest files in my videos"); check("hundreds of bigger ones of a game do not hide his", "3. holiday.mp4 with 8 KB" in said, said); shutil.rmtree(D / "Videos/game"); shutil.rmtree(D / "Videos/steamapps"); (D / "Videos/holiday.mp4").unlink(); space.BIG, S.count = 1 << 20, None
    H.yes = False; n = len(H.cards); check('"delete the first one" means that file, and asks', refuses(lambda: F.serve(dict(do="sys", act="file", n=1, how="delete"), None), "said no") and H.cards[n][1] == ["film.mkv"], H.cards[n:]); H.yes = True
    check("how a folder is called", [space.called(x, r"C:\Users\you") for x in (r"C:\Users\you\Videos\Captures", r"C:\Users\you\AppData\Local\Docker\wsl", r"C:\Users\you\AppData\Local\Packages\5319275A.WhatsAppDesktop_cv1g", r"C:\Windows", r"C:\$Recycle.Bin", "D:" + r"\Games")] == ["Captures in Videos", "the data of Docker", "the data of Whats App Desktop", "Windows itself", "the Recycle Bin", "Games"])
    check("a drive that is not there", refuses(lambda: S.serve({"do": "space", "act": "full", "in": "b drive"}, None), "no drive B") or os.path.isdir("B:\\"))
    slow, rows = threading.Event(), space.rows      # a very full disk: it answers in time, says how far it is, and tells the rest only when it is news
    space.rows = lambda p, room: (slow.wait(20) if "Captures" in p else None, rows(p, room))[1]; S.patience, S.count = .3, None
    t = time.perf_counter(); said, _ = ask("what's taking up space in my videos"); took = time.perf_counter() - t; check("not done in time: an answer all the same, and it says so", took < 2 and "so far" in said and not H.spoke, (took, said)); slow.set(); end = time.time() + 5
    while not H.spoke and time.time() < end: time.sleep(.02)
    [time.sleep(.02) for _ in range(100) if any(t.name.endswith("(later)") for t in threading.enumerate())]; check("and what it finds later is told once", len(H.spoke) == 1 and "Captures in Videos with 12 MB" in H.spoke[0], H.spoke)
    slow.clear(); S.count, S.patience = None, 9; threading.Timer(.3, lambda: (H.stop(), slow.set())).start(); t = time.perf_counter(); said, _ = ask("what's taking up space in my videos"); check("stop ends it", "Stopped" in said and time.perf_counter() - t < 3, said); space.rows = rows
    u = types.SimpleNamespace(total=1000 << 30, used=950 << 30, free=50 << 30); real_use, space.shutil = space.shutil, types.SimpleNamespace(disk_usage=lambda d: u); c = space.Count(str(D)); c.wait(20); c.root.name = "Q:\\"; bins, space.in_bin = space.in_bin, lambda r: 14 << 30; said, half = S.sizes(c, True), S.sizes(c, False); space.shutil, space.in_bin = real_use, bins
    check("a drive: how full it is, the bin, and what nobody may look into", all(x in said for x in ("Q is 95 percent full, with 50 GB of 1.0 TB free", "Recycle Bin still holds 14 GB", "not allowed to look")), said); check("and before all of it is counted it says that first", "of the 950 GB in use so far" in half and half.index("in use so far") < half.index("The most so far is in") and "not allowed" not in half, half)

    # ---- what starts with Windows ---------------------------------------------------
    exe = sys.executable; app = ROOT / "Lark"; app.mkdir(); shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "ping.exe"), app / "Lark.exe")
    reg(USER, space.RUN, "com.squirrel.Lark.Lark", f'"{app}\\Update.exe" --processStart Lark.exe'); reg(USER, space.RUN, "微信", r"C:\none\wx.exe -auto"); reg(USER, space.RUN, "Night Light Tool", r"%SystemRoot%\none.exe", winreg.REG_EXPAND_SZ); reg(USER, space.RUN, "Night Owl", r"C:\none\owl.exe")
    reg(USER, space.SWITCH + "Run", "Night Owl", bytes.fromhex("030000006dc82dbb0e7ddc01"), winreg.REG_BINARY); reg(MACHINE, space.RUN, "Guard", r"C:\none\guard.exe"); reg(USER, space.STORE + r"\SpotifyAB.SpotifyMusic_zpd\Task", "State", 2, winreg.REG_DWORD); (startup[0] / "My Script.cmd").write_text("rem")
    p = subprocess.Popen([str(app / "Lark.exe"), "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=0x08000000); time.sleep(.5); reg0 = dump(REG); LARK = S.starts.items()[0]["name"]
    said, _ = ask("what slows down the start?"); check("the list: on and off, the Store, the folder, and what each holds in memory", "6 programs start with Windows" in said and f"{LARK} with " in said and all(x in said for x in ("微信", "Night Light Tool", "Guard", "Spotify Music", "My Script")) and "Owl" not in said and dump(REG) == reg0, said)
    check("the planner knows the names", "switched off: Night Owl" in S.around()); p.kill()
    H.yes = False; check("a no leaves the switch, and a brain that asked for it tries nothing else", ask("stop lark from starting with windows")[0] == "Okay, I left it." and refuses(lambda: S.serve(dict(do="space", act="startup", app="lark", to="off"), None), "said no") and len(H.cards[-1:]) == 1 and dump(REG) == reg0); H.yes = True
    n = len(H.cards); check("what is not on the list by his words alone goes to a brain", refuses(lambda: ask("stop videos from opening automatically"), "not on the list") == "Unsure" and refuses(lambda: S.serve(dict(do="space", act="startup", app="videos", to="off"), None), "not on the list") == "Trouble" and len(H.cards) == n)
    said, _ = ask("stop lark from starting with windows"); check("off, the way the Task Manager writes it, and asked before", (S.starts.read(S.list[0]) or b"\0")[0] == 3 and f"Stop {LARK} from starting" in H.cards[-1][0] and "Done" in said and not next(x for x in S.starts.items() if x["name"] == LARK)["on"], said)
    back(); check("undo: the registry is as it was", dump(REG) == reg0)
    S.serve(dict(do="space", act="startup", app=["微信", "My Script"], to="off"), None); check("two at once under one yes, in any alphabet", [x["name"] for x in S.starts.items() if not x["on"]] == ["微信", "Night Owl", "My Script"]); back(); check("and undo takes the list it made away again", dump(REG) == reg0)
    ask("let night owl start with windows again"); check("on again", next(x for x in S.starts.items() if x["name"] == "Night Owl")["on"]); back(); check("and back to off, with its old date", dump(REG) == reg0)
    n = len(H.cards); check("no guess between two names, no name that is not there, none that needs an administrator", refuses(lambda: S.switch(["night"], False), "could be") and refuses(lambda: S.switch(["Skype"], False), "not on the list") and refuses(lambda: S.switch(["Guard"], False), "administrator") and refuses(lambda: S.switch(["spotify"], False), "Microsoft Store") and len(H.cards) == n and dump(REG) == reg0)
    reg(USER, space.RUN, "Lark Helper", str(app / "Lark.exe")); two = sorted(x["name"] for x in S.starts.items() if x["name"].startswith(LARK)); S.serve(dict(do="space", act="startup"), None)
    check("two that call themselves the same are told apart", len(set(two)) == 2 and refuses(lambda: S.switch([LARK], False), "could be") and refuses(lambda: S.switch(["lark"], False), "could be"), two)
    with winreg.OpenKey(USER, space.RUN, 0, winreg.KEY_ALL_ACCESS) as x: winreg.DeleteValue(x, "Lark Helper")
    ask("stop lark from starting with windows"); S.starts.write(S.list[0], b"\2" + bytes(11))
    try: back(); check("what he switched himself since stays", False)
    except undo.Left: check("what he switched himself since stays", S.starts.read(S.list[0])[0] == 2)

    # ---- through the real planner, with a scripted brain ---------------------------------
    class Brain:
        long, name, short, slow, asking, dropped = 10 ** 9, "b", False, False, False, False
        def __init__(s, *answers): s.answers, s.asked = list(answers), []
        def ask(s, text, on_text=None, picture=None): s.asked.append(text); on_text(s.answers.pop(0) + "\n"); return dict(final="", text="")
        def drop(s): return True
        def gone(s): return False
    Fake = types.SimpleNamespace; notes = Fake(at=dict(window_id=1, pid=1), rows={1: dict(role="Edit", label="Note", selected=False)}, text="Note", title="Notes", app="x.exe", options={}, blind=False, snapshot=1, describe=lambda: "Notes", holds=lambda c: False); notes.read = lambda: notes
    desk = Fake(describe=lambda w: "", current=lambda: notes, view=lambda n, show=False: notes, has=lambda name: False, running=lambda name: None, elsewhere=lambda *a: None, seen={}); windows, pilot.native.u = pilot.native.u, Fake(IsWindow=lambda h: True)
    def job(goal, *answers): l = H.terppilot_ = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(*answers), lambda *a: False); l.host, H.said_ = H, goal; return l, l.run(goal, notes, 8, desk)
    l, r = job("What's taking up space in my videos?"); check("asked out loud: numbers without a model, and the voice says them", not l.brain.asked and r["status"] == "done" and "film.mkv" in r["say"] and any(x.get("aloud") for x in r["steps"]), r)
    was = tree(); l, r = job("get rid of whatever photos I have more than one of", '{"do":"space","act":"copies"}\n{"do":"done","say":"All 99 copies are deleted."}'); gone = len(was) - len(tree())
    check("a brain's step: he is asked, and hears what was counted, not what the brain expected", gone > 30 and f"{gone} files in the Recycle Bin" in r["say"] and "99" not in r["say"] and "40 copies" not in r["say"], (gone, r["say"]))
    r = l.run("undo that", notes, 8, desk); check('"undo that" brings them back', tree() == was, r["say"])
    l, r = job("neither lark nor my script should start by itself", '{"do":"space","act":"startup","app":"Lark","to":"off"}\n{"do":"space","act":"startup","app":"My Script","to":"off"}\n{"do":"done","say":"Fine."}'); check("two steps in one request: he hears both", f"{LARK} will not" in r["say"] and "My Script will not" in r["say"], r["say"]); l.run("undo that", notes, 8, desk)
    H.yes = False; l, r = job("stop lark from starting with windows"); check("a no is told as a no", r["say"] == "Okay, I left it.", r)
    l, r = job("lark should not be there when I switch the PC on", '{"do":"space","act":"startup","app":"Lark","to":"off"}\n{"do":"done","say":"Done."}'); check("and to a brain it is the end", r["status"] == "declined" and r["say"] == "Okay, I left it as it was.", r); H.yes = True
    l, r = job("stop videos from opening automatically", '{"do":"answer","say":"That is a setting of this page."}'); check("a request that only sounds like it reaches the brain", len(l.brain.asked) == 1 and "this page" in r["say"], (l.brain.asked, r))

    # ---- through the app itself: its queue, its card, his yes, his stop. Only the folders and the registry are ours ------
    pilot.native.u = windows; import soak_test as soak
    system.places, space.Startup = lambda: PLACES, lambda: S.starts; soak.how(); soak.parts.NOW = n = soak.parts.read("none"); n["voice"]["use"], n["ears"]["use"], n["addons"]["use"] = "none", "off", ["space", "system"]
    A = soak.app.Session(soak.push, set(), soak.OUT / "data/calls"); check("both parts are in the app", {"space", "system"} <= set(A.host.addons), A.host.failed); was = tree(); cards = lambda: [m for m in soak.seen if m["t"] == "hold"]
    go = lambda text, act=None: (r := soak.later(A, text), act and soak.until(lambda: A.pending) and act(), r(40))[-1]
    r = go("Find duplicate pictures.", lambda: A.answer(False, "click")); check("the app: a list on the card, and a no moves nothing", len(cards()) == 1 and cards()[0]["many"] and cards()[0]["item"].count("the same as") > 30 and "left everything" in r[1] and tree() == was, (r, cards()))
    r = go("Find duplicate pictures.", A.stop); check("the app: stop while it asks moves nothing", r[0] == "stopped" and tree() == was, r)
    r = go("Find duplicate pictures.", lambda: A.answer(True, "click")); check("the app: a yes", "in the Recycle Bin" in r[1] and len(tree()) < len(was) - 30, r); r = go("undo that"); check("the app: undo that", tree() == was, (r, list(tree().items() ^ was.items())[:6]))
    soak.how(steps=[dict(do="space", act="startup", app="Lark", to="off"), dict(do="answer", say="Lark is switched off.")]); now = dump(REG); r = go("Lark has no business being there in the morning", lambda: A.answer(False, "click")); check("the app, through the planner: his no holds, and it is not told as done", r[0] == "declined" and "switched off" not in r[1] and dump(REG) == now, r)
    n = len(cards()); r = go("what is taking up space in my videos"); check("the app: numbers, and no question", r[0] == "done" and "film.mkv" in r[1] and len(cards()) == n, r); A.close()
except Exception:
    import traceback; traceback.print_exc(); failed.append("it broke off")
finally:
    S.close(); F.close(); sweep(); [winreg.CloseKey(x) for x in (USER, MACHINE)]; adv.RegCloseKey(hive); os.path.isdir(D / "Desktop/loop") and os.rmdir(D / "Desktop/loop"); shutil.rmtree(ROOT, True)
    if "soak_test" in sys.modules: soak.clear_up(); shutil.rmtree(soak.OUT, True)
print(f"{len(failed)} failed: {'; '.join(failed)}" if failed else "all good"); sys.stdout.flush(); os._exit(bool(failed))
