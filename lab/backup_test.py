"""backup.py, copies.py, scheduler.py: backups by Windows' own scheduler. Practice folders, and a folder of its own in the scheduler that is gone afterwards. No window, no model, no sound.

    python lab/backup_test.py [part ...]      parts: words called files verify halves plan kept windows app closed wake
"""
import ctypes, datetime as dt, hashlib, json, os, random, shutil, stat, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ["TERPPILOT_LAB"] = f"{os.environ.get('TERPPILOT_LAB') or 'lab'} backup {os.getpid()}"          # two runs at once never see each other's tasks
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import backup, copies, host, pilot, pc, reflex, scheduler, undo
from pc import Trouble
backup.Backup.is_there = lambda s: True          # or it depends on somebody who moves the mouse
backup.places = dict                             # or on where this PC has its folders

OUT, good, PARTS = Path(os.path.realpath(tempfile.mkdtemp(prefix="backup-", dir=os.environ.get("TERPPILOT_OUT") or None))), [], set(sys.argv[1:])
def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" and not ok else ""), flush=True); good.append(bool(ok))
def until(test, wait=30):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.05)
    return r
def refuses(f, says, kind=Trouble):
    try: f()
    except kind as e: return says in str(e) or print("   it said:", e)
def put(path, data=b"x", age=86400): path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data); t = time.time() - age; os.utime(path, (t, t)); return path
def tree(top): return {str(p.relative_to(top)): hashlib.md5(p.read_bytes()).hexdigest() for p in Path(top).rglob("*") if p.is_file()}
def plan(src, to, **more): return dict(dict(id=1, what="Documents", where=str(to), root=str(to), below="", drive=[(copies.volume(str(to)) or [0])[0], ""], bell=False, days=[6], at="19:00", **{"from": [[str(src), "Documents"]]}), **more)


class Host(host.Host):
    """The real way from his words to the step. He answers only here."""
    def __init__(s, data, places):
        s.L = Fake(past=undo.Past(), report="", check=lambda: None); s.yes, s.cards, s.spoke, s.notes, s.said_, s.addons, s.failed, s.seen, s.data, s.meanwhile = True, [], [], [], "", {}, {}, {}, Path(data), None; s.data.mkdir(parents=True, exist_ok=True)
        s.desktop = Fake(only=set(), numbers={}, front=None)
        def where(name):
            if name.casefold() in places: return places[name.casefold()]
            if os.path.isdir(name): return [Path(name)]
            raise Trouble(f"I do not know a folder {name!r}")
        s.addons["system"] = Fake(files=Fake(places=places, where=where), PROMPT="", DO=set(), quick=lambda t, w: None, around=lambda: "", stop=lambda: None, close=lambda: None, save=lambda: None, clip=Fake(past=[]), pulse=Fake(forget=lambda t: None), found=[], every=[], kept=dict(layouts={}, done=[]))
    terppilot, said, engaged = property(lambda s: s.L), property(lambda s: s.said_), False
    def approve(s, what, item="", many=()): s.cards.append((what, item)); s.meanwhile and s.meanwhile(); return s.yes
    def say(s, text, exact=False): s.spoke.append(text)
    def push(s, **m): s.notes.append(m)
    def log(s, *a, **k): print("     log", a, k) if a[0] == "note" else None
    def bell(s, kind): return None
    def ask(s, said, **step):
        s.said_, s.L.report = said, ""; step = step and dict(step, do="backup") or s.quick(said, None); assert step and step["do"] == "backup", (said, step)
        return s.addons["backup"].serve(step, None)
    def back(s): d = s.L.past.done[-1]; s.L.past.drop(d); return d.back()


class List:
    """Windows' scheduler, written down."""
    def __init__(s): s.rows, s.ran, s.broken = {}, [], ""
    def put(s, id, text):
        if s.broken == "put": raise OSError("Windows' scheduler said 0x80070005")
        s.rows[str(id)] = dict(on=True, next=dt.datetime.now() + dt.timedelta(1), last=None, running=False, trouble="", text=text)
    def list(s): return {} if s.broken == "forgets" else dict(s.rows)
    def drop(s, id): s.rows.pop(str(id), None)
    def run(s, id): s.ran.append(str(id)); return str(id) in s.rows


def rig(name, windows=None, start=True):
    top = OUT / name; places = {n: [top / n.capitalize()] for n in ("documents", "pictures", "recordings", "desktop")}; [p[0].mkdir(parents=True, exist_ok=True) for p in places.values()]; (top / "drive").mkdir(exist_ok=True)
    h = Host(top / "data", places); b = h.addons["backup"] = backup.Backup(h, windows or List(), wait=0 if start else 9999); return h, b, top


def words():
    h, b, top = rig("words", start=False); at = lambda t, *d: dict(at=t, days=list(d)); sun, every = [6], range(7); tomorrow = (dt.date.today() + dt.timedelta(1)).isoformat()
    SAID = {"Back up my Documents to the external drive every Sunday at 8 pm.": dict(what="my documents", to="the external drive", **at("20:00", 6)), "Please back up my pictures to U: every night": dict(what="my pictures", to="u", **at("22:00", *every)),
            "every Friday back up my documents and pictures to drive E": dict(what="my documents and pictures", to="drive e", **at("19:00", 4)), "copy new recordings to U: every evening": dict(what="new recordings", to="u", **at("19:00", *every)),
            "backup my photos to the usb stick weekly": dict(what="my photos", to="the usb stick", **at("19:00", *sun)), "back up everything to E on weekdays at half past six": dict(what="everything", to="e", **at("18:30", 0, 1, 2, 3, 4)),
            "back up my documents to the external drive tomorrow at 9": dict(what="my documents", to="the external drive", at="09:00", on=tomorrow), "Back up my documents to the external drive": dict(what="my documents", to="the external drive"),
            "make a backup of my desktop every monday and thursday at 18:00": dict(what="my desktop", **at("18:00", 0, 3)),
            "Back up my documents to the external drive every week on Friday": dict(what="my documents", to="the external drive", **at("19:00", 4)), "back up my documents to E once a week on friday at 8 pm": dict(what="my documents", to="e", **at("20:00", 4)), "every week on fridays back up my documents": dict(what="my documents", **at("19:00", 4)),
            "back up my documents once a week every friday": dict(what="my documents", **at("19:00", 4)), "back up my documents weekly friday and sunday": dict(what="my documents", **at("19:00", 4, 6)), "back up my documents weekly at 8 pm": dict(what="my documents", **at("20:00", 6)), "what backups do I have?": dict(act="list"), "did my backup work?": dict(act="list"), "list my scheduled jobs": dict(act="list", jobs=True)}
    if dt.datetime.now().hour < 4: SAID.pop("back up my documents to the external drive tomorrow at 9")         # after midnight nobody knows which day he means, so that goes to the brain
    got = {x: h.quick(x, None) for x in SAID}; bad = {x: got[x] for x, want in SAID.items() if got[x] != dict(want, do="backup")}; check(f"{len(SAID)} ways to ask are understood without a model", not bad, bad)
    OTHER = ["back up", "back up a little", "go back up", "back it up", "back up the video", "back up this document", "copy my pictures to E", "copy this", "copy that to my notes every time", "stop that job", "cancel my backup", "run it now", "what's scheduled", "back up my documents every hour to e", "scroll back up", "back up this page", "stop backing up", "is my inbox full", "copy the address to the form", "back up my documents to Dropbox every sunday", r"back up C:\Work to E:\folder every sunday"]
    bad = {x: s for x in OTHER if (s := h.quick(x, None))}; check("what is something else, or needs a brain, stays that", not bad, bad)
    t = time.perf_counter(); [b.quick(reflex.plain(x), None) for x in [*SAID, *OTHER] * 20]; ms = 1000 * (time.perf_counter() - t) / 20 / len([*SAID, *OTHER]); check("under 1 ms per request", ms < 1, ms); print(f"     {ms:.2f} ms")
    h.said_ = "sichere bitte jeden Sonntag meine Dokumente, als Backup"; more = b.around(); h.said_ = "open Hacker News"; check("the brain hears more about the step only when it is about that", "external drive" in more and b.around() == "", more)


def r_(i): return 1000 + 997 * i


def rounded_edits():
    """A plausible rounded timestamp can also be a real edit of the same size."""
    src, to = OUT / "rounded/src", OUT / "rounded/to"
    to.mkdir(parents=True)
    a, b = put(src / "report.txt", b"old"), to / "Documents/report.txt"
    p = plan(src, to)
    for offset in (0, 2, 3600, .005):
        stamp = 1730000000
        put(b, b"old")
        os.utime(b, (stamp, stamp))
        a.write_bytes(b"old")
        os.utime(a, (stamp + offset, stamp + offset))
        check(f"rounded {offset}s, equal bytes stay", copies.run(p)["same"] == 1)
        a.write_bytes(b"new")
        os.utime(a, (stamp + offset, stamp + offset))
        r = copies.run(p)
        check(f"rounded {offset}s, an edit keeps both versions", r["changed"] == 1 and b.read_bytes() == b"new" and (to / copies.EARLIER / "Documents/report.txt").read_bytes() == b"old", r)
    b.write_bytes(b"his")
    os.utime(b, (stamp + 2, stamp + 2))
    r = copies.run(p)
    check("rounded time on a newer, edited copy is reported", r["newer"] == 1 and b.read_bytes() == b"his", r)
    os.utime(b, (stamp, stamp))
    k = ctypes.windll.kernel32
    k.CreateFileW.restype = ctypes.c_void_p
    held = k.CreateFileW(str(a), 0x80000000, 0, None, 3, 0, None)
    assert held not in (None, ctypes.c_void_p(-1).value)
    try:
        r = copies.run(p)
    finally:
        k.CloseHandle(ctypes.c_void_p(held))
    check("a rounded time cannot hide a locked original", r["missing"] == 1 and not r["same"] and b.read_bytes() == b"his", r)

    # A backup tool or editor may preserve the exact write time, even past the first block.
    data = b"x" * (1 << 20)
    for path, last in ((a, b"1"), (b, b"0")):
        path.write_bytes(data + last)
        os.utime(path, (stamp, stamp))
    r = copies.run(p)
    check("same timestamp, different last byte", r["changed"] == 1 and b.read_bytes() == data + b"1" and copies.compare(str(a), str(b), lambda: None) == "match", r)
    held = k.CreateFileW(str(a), 0x80000000, 0, None, 3, 0, None)
    assert held not in (None, ctypes.c_void_p(-1).value)
    try:
        r = copies.run(p)
    finally:
        k.CloseHandle(ctypes.c_void_p(held))
    check("same timestamp, locked original is not a match", r["missing"] == 1 and not r["same"], r)

    real = copies.k.CopyFileExW
    def edited(*args):
        ok = real(*args)
        b.write_bytes(b"his")
        os.utime(b, (stamp + 10, stamp + 10))
        return ok
    a.write_bytes(b"new")
    os.utime(a, (stamp, stamp))
    copies.k.CopyFileExW = edited
    try:
        r = copies.run(p)
    finally:
        copies.k.CopyFileExW = real
    check("a newer edit during staging is left and reported", r["newer"] == 1 and not r["same"] and r["stayed"] == [str(a)] and b.read_bytes() == b"his" and not (to / copies.part(p)).exists(), r)


def files():
    rounded_edits()
    src, to = OUT / "f/src", OUT / "f/to"; to.mkdir(parents=True); r = random.Random(3)
    for i in range(200): put(src / f"{('a', 'b/c', 'Übung 数')[i % 3]}/file {i}.bin", r.randbytes(5000 + i))
    deep = src / "/".join(["a long folder name " * 3] * 6); os.makedirs(copies.long(str(deep))); open(copies.long(str(deep / "deep.txt")), "wb").write(b"deep"); open(copies.long(str(src)) + "\\ends in a dot.", "wb").write(b"dot")
    put(src / "locked.txt", b"locked"); put(src / "ro.txt", b"one").chmod(stat.S_IREAD); put(src / "desktop.ini"); put(src / "~$letter.docx"); subprocess.run(["cmd", "/c", "mklink", "/J", str(src / "loop"), str(src)], capture_output=True, creationflags=0x08000000)
    put(to / "Documents/his own.txt", b"his", 0); put(to / "other.txt", b"other"); cloud = put(src / "cloud.txt", b"far away"); ctypes.windll.kernel32.SetFileAttributesW(str(cloud), 0x1000)
    held = ctypes.windll.kernel32; held.CreateFileW.restype = ctypes.c_void_p; h = held.CreateFileW(str(src / "locked.txt"), 0xC0000000, 0, None, 3, 0, None); p = plan(src, to); got = copies.run(p); held.CloseHandle(ctypes.c_void_p(h))
    count = 200 + 3; same = lambda: all((to / "Documents" / x).read_bytes() == (src / x).read_bytes() for i in range(200) for x in [f"{('a', 'b/c', 'Übung 数')[i % 3]}/file {i}.bin"])
    check("every file is there byte for byte, also with a long path, other letters and a dot at the end", got["new"] == count and same() and open(copies.long(str(to / "Documents" / deep.relative_to(src) / "deep.txt")), "rb").read() == b"deep" and os.path.exists(copies.long(str(to / "Documents")) + "\\ends in a dot."), got)
    check("one that is open, and one that is only in the cloud: said, not hidden", got["missing"] == 1 and got["left"][0][0].endswith("locked.txt") and "has it open" in got["left"][0][1] and got["cloud"] == 1, got)
    check("a link in a circle and the marks of other programs are left out", not (to / "Documents/loop").exists() and not (to / "Documents/~$letter.docx").exists() and not (to / copies.part(p)).exists())
    ctypes.windll.kernel32.SetFileAttributesW(str(cloud), 0x80); again = copies.run(p); check("the second run copies only what was missing", (again["new"], again["changed"], again["same"], again["missing"]) == (2, 0, count, 0), again)
    (src / "a/file 0.bin").write_bytes(b"new text"); (src / "ro.txt").chmod(stat.S_IWRITE); put(src / "ro.txt", b"two!", 50).chmod(stat.S_IREAD); (src / "a/file 3.bin").unlink(); put(to / "Documents/a/file 6.bin", b"he worked on the copy", -60); was = tree(to); got = copies.run(p); now = tree(to)
    check("changed files are brought up to date, and the version before is kept", got["changed"] == 2 and (to / "Documents/a/file 0.bin").read_bytes() == b"new text" and now[os.path.join(copies.EARLIER, "Documents", "a", "file 0.bin")] == was["Documents\\a\\file 0.bin"] and (to / copies.EARLIER / "Documents/ro.txt").read_bytes() == b"one", got)
    check("nothing is ever deleted there: his own files, the copy of a deleted one, and a copy he worked on", got["newer"] == 1 and all(now[x] == was[x] for x in ("Documents\\his own.txt", "other.txt", "Documents\\a\\file 3.bin", "Documents\\a\\file 6.bin")) and not set(was.values()) - set(now.values()), set(was) - set(now))
    (src / "ro.txt").chmod(stat.S_IWRITE); put(src / "ro.txt", b"three", 20); put(to / copies.part(p), b"half a file from a run that broke off").chmod(stat.S_IREAD); got = copies.run(p); check("read-only copies and a left-over half file are no obstacle", got["changed"] == 1 and got["missing"] == 0 and (to / "Documents/ro.txt").read_bytes() == b"three" and not (to / copies.part(p)).exists(), got)
    a, b = put(src / "hour.txt", b"one"), to / "Documents/hour.txt"; copies.run(p); a.write_bytes(b"two"); os.utime(a, (t := int(time.time()) - 86401 | 1, t)); os.utime(b, (t - 3600, t - 3600)); got = copies.run(p); check("changed exactly an hour later, with the same size: still brought up to date", b.read_bytes() == b"two", got)
    os.utime(a, (t + .6, t + .6)); os.utime(b, (t, t)); got = copies.run(p); check("a drive that keeps whole seconds: not copied again each time", got["changed"] == 0, got); os.utime(a, (t + .1, t + .1)); os.utime(b, (t + .1, t + .1))
    a.write_bytes(b"six"); os.utime(a, (t + .5, t + .5)); got = copies.run(p); check("an edit half a second later with the same size still goes into the backup", b.read_bytes() == b"six" and (to / copies.EARLIER / "Documents/hour.txt").read_bytes() == b"two", got)
    b.write_bytes(b"ten"); os.utime(b, (t + .75, t + .75)); got = copies.run(p); check("the same quick edit on the copy stays there and is said", b.read_bytes() == b"ten" and str(a) in got["stayed"], got)
    b.write_bytes(b"ten more"); os.utime(b, (t + .8, t + .8)); got = copies.run(p)
    check("a quick edit that changed the size is kept too", b.read_bytes() == b"ten more" and str(a) in got["stayed"], got)
    n = tree(to); check("another drive with the same letter gets nothing", refuses(lambda: copies.run(plan(src, to, drive=[12345, "Elements"], where="Elements (E:)")), "Elements (E:) was not connected", copies.Away) and tree(to) == n)
    check("a folder that is gone is not made anew somewhere", refuses(lambda: copies.run(plan(src, to / "gone")), "was not there", copies.Away) and not (to / "gone").exists()); check("and the folder to back up that is gone is said", refuses(lambda: copies.run(plan(OUT / "nowhere", to)), "folder to back up was not there", copies.Away))
    real, copies.shutil = copies.shutil, Fake(disk_usage=lambda d: Fake(free=1000)); got = copies.run(p); copies.shutil = real; check("a full drive is no trouble while there is nothing to copy", got["new"] == got["changed"] == 0, got)
    put(src / "big.bin", bytes(9000)); real, copies.shutil = copies.shutil, Fake(disk_usage=lambda d: Fake(free=(64 << 20) + 5000)); full = refuses(lambda: copies.run(p), "not enough room", copies.Away); copies.shutil = real; check("too little room: said before anything is copied", full and not (to / "Documents/big.bin").exists())
    real, seen = copies.copy, []
    def fails(*a): seen.append(a); raise ctypes.WinError(112)
    put(src / "big 2.bin", bytes(9000)); copies.copy = fails; full = refuses(lambda: copies.run(p), "was full after 0 of 2 files", copies.Away); copies.copy = real; check("full in the middle: it ends there, and says how far it came", full and len(seen) == 1, seen)
    f = OUT / "f/7.json"; f.write_text(json.dumps(plan(src, to / "gone")), "utf-8"); code = copies.main(str(f)); r = json.loads((OUT / "f/7.result.json").read_text("utf-8")); check("a run that failed writes down why", code == 2 and r["ended"] and "was not there" in r["trouble"], r)
    stay = ctypes.windll.kernel32.SetThreadExecutionState; stay(0x80000000); copies.main(str(f)); was = stay(0x80000000) & 0xFFFFFFFF; check("the PC does not go to sleep while it copies", was == 0x80000001, hex(was))
    far = put(OUT / "cloud/src/a.txt").parent; (OUT / "cloud/to").mkdir(); ctypes.windll.kernel32.SetFileAttributesW(str(far / "a.txt"), 0x1000); check("nothing but files that are only in the cloud: that is no good backup", refuses(lambda: copies.run(plan(far, OUT / "cloud/to")), "only in the cloud", copies.Away))
    two = {"from": [[str(far), "Documents"], [str(OUT / "nowhere"), "Pictures"]]}; got = copies.run(plan(far, OUT / "cloud/to", **two)); check("and with a folder that is gone as well, both are said", got["cloud"] == 1 and got["missing"] == 1 and "was not there" in got["left"][0][1], got)
    one, away, films = (put(OUT / "links" / x).parent for x in ("src/a.txt", "D/b.txt", "Films/c.txt")); (OUT / "links/to").mkdir(); two = {"from": [[str(one), "Documents"], [str(films), "Films"]]}; LINKS = {"Work": away, "My Music": away, "loop": one, "Films": films}
    for name, where in LINKS.items(): subprocess.run(["cmd", "/c", "mklink", "/J", str(one / name), str(where)], capture_output=True, creationflags=0x08000000)
    ctypes.windll.kernel32.SetFileAttributesW(str(one / "My Music"), 6); got = copies.run(plan(one, OUT / "links/to", **two)); said = backup.Backup.words(dict(what="Documents"), dict(got, began=time.time())); real = os.path.realpath
    def broken(path, *, strict=False):
        if not strict and os.path.basename(path) in LINKS:
            raise ctypes.WinError(1231)
        return real(path, strict=strict)
    os.path.realpath = broken
    try:
        off = copies.run(plan(one, OUT / "links/to", **two))
    finally:
        os.path.realpath = real
        for x in LINKS:
            os.rmdir(one / x)
    check("a link to another place: left out, and said. Not Windows' own ones, nor one to what is copied anyway", got["links"] == 1 and got["new"] == 2 and "1 link in it leads somewhere else" in said, (got, said)); check("a link into a network that is not there does not end the backup", off["same"] == 2 and off["missing"] == 0, off)
    one = OUT / "f/at once"; (one / "to").mkdir(parents=True); want = {f"{n}/{i}.bin": put(one / n / f"{i}.bin", bytes([k]) * r_(i)).read_bytes() for k, n in enumerate(("Documents", "Pictures")) for i in range(150)}         # two plans, due at the same hour for the same drive
    for k, n in enumerate(("Documents", "Pictures")): (one / f"{k}.json").write_text(json.dumps(plan(one / n, one / "to", id=k + 1, **{"from": [[str(one / n), n]]})), "utf-8")
    ran = [subprocess.Popen([sys.executable, copies.__file__, str(one / f"{k}.json")]) for k in (0, 1)]; codes = [x.wait(60) for x in ran]; got = {x: (one / "to" / x).read_bytes() if (one / "to" / x).is_file() else None for x in want}
    check("two backups at the same moment to one drive: every file whole, and its own", codes == [0, 0] and got == want, (codes, sum(got[x] != want[x] for x in want)))


def named_destination():
    h, b, top = rig("named-destination", start=False)
    src, archive = top / "Pictures", top / "Pictures Archive"
    put(src / "photo.jpg"); put(archive / "own/Pictures/photo.jpg")
    def pictures(id, dest):
        return plan(src, dest, id=id, what="Pictures", below="own", **{"from": [[str(src), "Pictures"]]})
    b.plans["1"] = pictures(1, archive)
    ask = lambda: h.ask("Verify backup of Pictures to Pictures Archive")
    check("Pictures in both the source and destination is one source", ask() == "I found 1 match. Nothing was changed.")
    check("a source alias works without renaming the destination", h.ask("Verify backup of Photos to Pictures Archive") == "I found 1 match. Nothing was changed.")
    for said in ("Verify backup of Pictures to Archive", "Verify backup of Pictures to Archive Pictures", "Verify backup of Pictures Archive to Pictures Archive",
                 "Verify backup of Pictures and Pictures to Pictures Archive", "Verify backup of Pictures and Photos to Pictures Archive",
                 "Verify backup of Documents to Pictures Archive", "Run the Pictures backup to Pictures Archive 2 now"):
        check(said + " does not fit", refuses(lambda: h.ask(said), "which", pilot.Unsure) and not b.tasks.ran)
    other = top / "copies/Pictures/Archive"; other.mkdir(parents=True)
    b.plans["2"] = pictures(2, other)
    check("a parent named Pictures does not turn Archive into Pictures Archive", ask() == "I found 1 match. Nothing was changed." and "1 missing" in h.ask("Verify my Pictures backup to Archive"))
    check("a separate destination field narrows the same selection", b.pick(dict(what="pictures", to=str(archive))) == [b.plans["1"]])
    check("conflicting destinations have no match", refuses(lambda: b.pick(dict(what="pictures to Pictures Archive", to=str(other))), "which"))
    check("stopping by destination preserves that restriction", b.pick(h.quick("Stop all Pictures backups to Pictures Archive", None)) == [b.plans["1"]])
    check("without a destination the two backups still need a choice", refuses(lambda: h.ask("Check my Pictures backup"), "which", pilot.Unsure))
    ready, vault = top / "Ready to Ship", top / "Vault"
    put(ready / "letter.txt"); put(vault / "own/Ready to Ship/letter.txt")
    b.plans["3"] = plan(ready, vault, id=3, what=ready.name, below="own", **{"from": [[str(ready), ready.name]]})
    for said in ("Verify backup of Ready to Ship", "Verify backup of Ready to Ship to Vault", "Verify the Ready to Ship backup to Vault"):
        check(said + " keeps the source name whole", h.ask(said) == "I found 1 match. Nothing was changed.")
    check("a complete source name cannot override a wrong destination", refuses(lambda: h.ask("Verify backup of Ready to Ship to Archive"), "which", pilot.Unsure))
    b.plans["4"] = plan(top / "Ready", top / "Ship", id=4, what="Ready", **{"from": [[str(top / "Ready"), "Ready"]]})
    check("a name that is also a source and destination needs a choice", refuses(lambda: h.ask("Verify backup of Ready to Ship"), "which", pilot.Unsure))


def verify():
    named_destination()
    h, b, top = rig("verify", start=False); src, to = top / "Documents", top / "drive/own/Documents"
    ask = lambda: h.ask("Check my documents backup")
    check("there is no plan to check", "No backup" in ask())
    b.plans["1"] = plan(src, top / "drive", below="own")
    check("an empty folder is not proof of a match", "no original files" in ask())
    put(src / "same")
    check("no copy folder yet: a missing file, not a failed check", "1 missing" in ask())
    put(to / "same"); check("all match", ask() == "I found 1 match. Nothing was changed.")
    put(to / "only here"); put(to.parent / copies.EARLIER / "Documents/old"); put(to.parent / "Pictures/unrelated")
    said = ask()
    check("only this plan's current copies are checked, including a file whose original is gone", "1 match" in said and "1 only on the backup" in said, said)
    real, compare, direct = copies.look, copies.compare, copies.direct
    try:
        copies.look = lambda path: real(str(src / "same")) if path == str(to / "same") else real(path)
        said = ask()
        check("a hard link to the original is not an independent copy", "1 linked instead of copied" in said and "0 matches" in said, said)
        copies.look = lambda path: Fake(st_reparse_tag=copies.LINKS[0]) if path == str(to) else real(path)
        said = ask()
        check("the backup folder was replaced by a junction: do not follow it", "1 link skipped" in said and "0 matches" in said, said)
        read = []
        def compared(*args):
            result = compare(*args)
            read.append(result)
            return result
        copies.compare = compared
        for parent in (top / "drive", top):
            copies.look = lambda path: Fake(st_reparse_tag=copies.LINKS[0]) if path == str(parent) else real(path)
            said = ask()
            check("a junction higher up: neither side is read through it", "1 link skipped" in said and "0 matches" in said and not read, said)
        copies.look = real
        def denied(folder):
            if folder == str(to): raise PermissionError()
            return direct(folder)
        copies.direct = denied
        said = ask()
        check("the destination cannot be resolved: no comparison", "1 unreadable" in said and "0 matches" in said and not read, said)
        copies.direct = direct
        copies.look = lambda path: Fake(st_reparse_tag=copies.LINKS[0]) if read and path == str(top / "drive") else real(path)
        said = ask()
        check("the root changes after reading: discard provisional matches", read == ["match"] and "0 matches" in said and "1 link skipped" in said, said)
    finally:
        copies.look, copies.compare, copies.direct = real, compare, direct
    a, z = put(src / "sub/one", bytes(1 << 20) + b"a"), put(to / "sub/one", bytes(1 << 20) + b"b"); os.utime(z, ns=(a.stat().st_atime_ns, a.stat().st_mtime_ns))
    put(src / "missing"); put(src / "new"); put(to / "new", b"y", 0)
    for name in ("busy", "cloud"): put(src / name); put(to / name)
    ctypes.windll.kernel32.SetFileAttributesW(str(to / "cloud"), 0x1000)
    before, opened = tree(top), []
    def reading(path, mode):
        assert mode == "rb" and not path.endswith("cloud")
        if path.endswith("busy"): raise PermissionError()
        opened.append(path); return open(path, mode)
    copies.open = reading
    try:
        said = ask()
        check("same size and time, different last byte, and what could not be checked", all(x in said for x in ("1 match", "1 different", "1 missing", "1 newer", "1 unreadable", "1 only in the cloud")), said)
        check("no changes or scheduled runs", tree(top) == before and not b.tasks.ran and not h.cards)
        opened.clear(); blocks = []
        def changing():
            if opened and opened[-1].endswith("one"):
                blocks.append(1)
                if len(blocks) == 2: os.utime(a)
        h.L.check = changing; said = ask(); check("an original changes while it is read", "1 changed during" in said, said)
        opened.clear(); blocks.clear()
        def stop():
            if opened and opened[-1].endswith("one"):
                blocks.append(1)
                if len(blocks) == 2: raise pilot.Halt()
        h.L.check = stop; check("Stop interrupts the comparison", refuses(ask, "", pilot.Halt) and not h.L.report)
    finally: del copies.open
    h.L.check = lambda: None
    from unittest.mock import patch
    put(src / "sub/deep/another"); put(src / "submarine/another")
    scan = os.scandir
    def blocked(path):
        if os.path.normpath(path) == copies.long(str(denied)):
            raise PermissionError("cannot list this folder")
        return scan(path)
    with patch.object(copies.os, "scandir", blocked):
        denied = to / "sub"
        said = ask()
        check("a denied copy folder hides its descendants, not missing siblings with similar names", "1 unreadable" in said and "2 missing" in said and "1 different" not in said and "2 matches" in said, said)
        denied = to
        said = ask()
        check("no listing of the copy: no claims of missing files or matches", "1 unreadable" in said and "0 matches" in said and "missing" not in said, said)
    (top / "drive").rename(top / "away")
    check("an unplugged drive is not a match", "not connected" in ask() and not (top / "drive").exists())


def two_documents():
    h, b, top = rig("two-documents", start=False)
    docs = h.addons["system"].files.places["documents"]
    cloud = top / "OneDrive/Documents"; cloud.mkdir(parents=True); docs.insert(0, cloud)
    try:
        said = h.ask("back up my documents", what="documents", to=str(top / "drive"), days="daily")
        p = b.plans["1"]
        check("Windows has two Documents folders: two separate copies in one plan", p["from"] == [[str(cloud), "Documents"], [str(top / "Documents"), "Documents 2"]] and "Say run it now" in said, p)
        b.noted("back up my documents", dict(steps=[dict(do="backup"), dict(do="done")]))
        check("run it now follows that offer", "has started" in h.ask("Run it now") and b.tasks.ran == ["1"])
        for said in ("check my documents backup", "verify the documents and documents 2 backup"):
            check(said, "no original files" in h.ask(said))
        old = h.quick("Run it now", None)
        h.ask("run the documents backup now"); h.ask("run the documents and documents 2 backup now")
        check("both names run only that plan", b.tasks.ran == ["1"] * 3)
        check("the second label alone is not both folders", refuses(lambda: h.ask("run the documents 2 backup now"), "which", pilot.Unsure) and len(b.tasks.ran) == 3)
        docs.pop()
        check("a namesake outside the registered folders is not silently included", refuses(lambda: h.ask("check my documents backup"), "which", pilot.Unsure))
        docs.append(top / "Documents")
        stick = top / "stick"; stick.mkdir()
        h.ask("a second copy", what="documents", to=str(stick), days="daily")
        check("a destination distinguishes the plans", b.pick(dict(what="documents to stick")) == [b.plans["2"]])
        for said in ("check my documents backup", "run the documents and documents 2 backup now", "stop backing up my documents"):
            check(said + " needs a choice between two destinations", refuses(lambda: h.ask(said), "which", pilot.Unsure) and len(b.tasks.ran) == 3 and len(b.tasks.rows) == 2)
        h.ask("change the second schedule", what="documents", to=str(stick), days=["fri"])
        b.noted("open notes", dict(steps=[dict(do="sys")]))
        check("run it now is not about a backup after another request", not h.quick("Run it now", None))
        check("a pending run it now cannot follow a different request", old and refuses(lambda: b.serve(old, None), "which backup", pilot.Unsure) and len(b.tasks.ran) == 3)
    finally:
        b.close()


def named_drives():
    """Only made-up volumes. No drive is opened or scheduled."""
    from unittest.mock import patch
    h, b, top = rig("named-drives", start=False)
    def add(id, letter, number, label):
        b.tasks.put(id, "")
        b.plans[str(id)] = dict(id=id, root=letter + ":\\", below="", where=f"{label} ({letter}:)", drive=[number, label], what="Documents",
                                days=[6], at="19:00", **{"from": [[str(top / "Documents"), "Documents"]]})
    add(1, "E", 101, "My Passport"); add(2, "F", 202, "Passport")
    mounted = {"E": (101, "My Passport"), "F": (202, "Passport")}
    def volume(root):
        return mounted.get(root[0])
    def outside():
        return [(k, v[1]) for k, v in mounted.items()]
    stop = "Stop my Documents backup to the external drive"
    try:
        with patch.object(backup, "outside", outside), patch.object(copies, "volume", volume), patch.object(backup, "letters", lambda: list(mounted)):
            h.ask("Run the Documents backup to My Passport now"); h.ask("Run the Documents backup to Passport now")
            check("My is part of this volume label", b.tasks.ran == ["1", "2"], b.tasks.ran)
            with patch.object(backup, "os", Fake(path=Fake(isdir=lambda path: path in ("E:\\", "F:\\")))):
                check("the same label sets up a backup on the same drive", b.target("My Passport")[0] == "E:\\")
                with patch.object(copies, "volume", side_effect=[mounted["E"], mounted["F"], (303, "My Passport")]):
                    check("the drive was swapped between matching the label and reading it back", refuses(lambda: b.target("My Passport"), "drive changed"))
                mounted["F"] = (202, "My Passport")
                check("two mounted drives with that name need a letter", refuses(lambda: b.target("My Passport"), "more than one"))
            add(2, "F", 202, "My Passport")
            check("two plans with that label need a choice", refuses(lambda: h.ask("Run the Documents backup to My Passport now"), "which", pilot.Unsure) and b.tasks.ran == ["1", "2"])
            check("its letter identifies the mounted volume with that label", b.pick(dict(what="documents", to="drive f")) == [b.plans["2"]])
            add(1, "E", 101, "Backup Drive"); add(2, "F", 202, "Passport")
            mounted.clear(); mounted["F"] = (202, "Passport")
            h.ask("Run the Documents backup to my Backup Drive now")
            check("the other drive is the only one plugged in, but its plan was not requested", b.tasks.ran == ["1", "2", "1"], b.tasks.ran)
            add(1, "E", 101, "Elements"); add(2, "F", 202, "Passport")
            for drives in ({}, {"E": (303, "Elements")}, {"E": (0, "Elements")}, {"E": (101, "Elements"), "F": (202, "Passport")}):
                mounted.clear(); mounted.update(drives)
                check("no unique connected external volume: no card or stop", refuses(lambda: h.ask(stop), "which", pilot.Unsure) and not h.cards and len(b.tasks.rows) == 2, drives)
            mounted.pop("F")
            h.meanwhile = lambda: mounted.update(E=(303, "Elements"))
            check("a new volume took its letter during the question", refuses(lambda: h.ask(stop), "which", pilot.Unsure) and len(h.cards) == 1 and len(b.tasks.rows) == 2)
            h.meanwhile = None
            mounted.clear(); mounted["G"] = (101, "Elements")
            check("only the original external drive, even at another letter", b.pick(h.quick("Stop all backups to the external drive", None)) == [b.plans["1"]])
            h.ask(stop)
            check("only Elements was shown and stopped", "Elements (E:)" in h.cards[-1][0] and "Passport" not in h.cards[-1][0] and list(b.tasks.rows) == ["2"], h.cards)
            add(3, "E", 101, "Elements"); add(4, "E", 101, "Elements")
            for key, name in (("3", "Docs"), ("4", "Photos")):
                folder = str(Path(b.plans[key]["root"]) / name)
                b.plans[key].update(root=folder, where=folder)
            b.plans["4"].update(what="Pictures", **{"from": [[str(top / "Pictures"), "Pictures"]]})
            mounted.clear(); mounted.update(E=(101, "Elements"), F=(202, "Passport"))
            bulk = "Stop all backups to drive E"
            check("one drive with several folders still needs 'all'", refuses(lambda: b.pick(dict(to="drive E")), "which"))
            h.meanwhile = lambda: mounted.update(E=(303, "Elements"))
            check("a different drive during the bulk confirmation keeps both schedules", refuses(lambda: h.ask(bulk), "which", pilot.Unsure) and len(b.tasks.rows) == 3)
            h.meanwhile = None
            mounted["E"] = (101, "Elements")
            h.ask(bulk)
            check("both folders on that drive alone appear on the card and leave the schedule",
                  list(b.tasks.rows) == ["2"] and all(f in h.cards[-1][0] for f in ("Docs", "Photos")) and "Passport" not in h.cards[-1][0], h.cards[-1])
    finally:
        b.close()


def plans():
    named_drives()
    two_documents()
    h, b, top = rig("Pictures/plan", start=False); W = b.tasks; docs, to = str(top / "Documents"), str(top / "drive"); put(top / "Documents/a.txt"); step = dict(what="documents", to=to, days=["sun"], at="20:00")
    h.yes = False; no = refuses(lambda: h.ask("back up my documents", **step), "said no", pilot.No); what, item = h.cards[-1]
    check("the question says what, where to and when, and a no sets nothing up", no and what == f"Back up Documents to {to}, every Sunday at 8 PM" and to in item and "Nothing you have there is deleted" in item and "while TerpPilot is closed" in item and "same disk" in item and not W.rows and not list(top.rglob("*.json")), (what, item)); h.yes = True
    said = h.ask("back up my documents", **step); text = W.rows["1"]["text"]; check("a yes: it is on Windows' list, and he hears since when", "Done. Documents will be backed up every Sunday at 8 PM, the first time tomorrow" in said and "<Sunday/>" in text and "T20:00:00" in text and "copies.py" in text and "<StartWhenAvailable>true" in text and b.plans["1"]["from"] == [[docs, "Documents"]], (said, text))
    said = h.ask("back up my documents", **dict(step, days=["fri"])); check("the same with another day takes its place, and the question says so", "Until now it was every Sunday at 8 PM" in h.cards[-1][1] and len(W.rows) == 1 and "<Friday/>" in W.rows["1"]["text"], h.cards[-1]); h.back(); check("undo brings the old day back", "<Sunday/>" in W.rows["1"]["text"] and b.plans["1"]["days"] == [6])
    check("a backup of Documents under Pictures does not run when he asks for Pictures", refuses(lambda: h.ask("run the pictures backup now"), "which one", pilot.Unsure) and not W.ran)
    h.ask("and pictures", what="pictures", to=to, days="daily"); check("which one? is asked", refuses(lambda: h.ask("Stop my backup"), "which one", pilot.Unsure)); said = h.ask("What backups do I have?"); check("all of them are listed", "Documents to" in said and "Pictures to" in said and "every day at 7 PM" in said, said)
    n = len(h.cards); h.yes = False; h.ask("stop backing up my pictures"); check("stopping one asks, and a no keeps it", len(h.cards) == n + 1 and len(W.rows) == 2 and "Stop backing up Pictures" in h.cards[-1][0], h.cards[-1]); h.yes = True; h.ask("stop backing up my pictures"); check("a yes takes it off Windows' list", list(W.rows) == ["1"] and list(b.plans) == ["1"]); h.back(); check("and undo puts it back", set(W.rows) == {"1", "2"})
    h.ask("back up my desktop tomorrow", what="desktop", to=to, on=(dt.date.today() + dt.timedelta(1)).isoformat(), at="17:00"); late = next(p for p in b.plans.values() if p.get("on")); h.ask("stop it", act="drop", what="desktop"); n = len(W.rows); late["on"] = (dt.date.today() - dt.timedelta(1)).isoformat()
    try: h.back(); why = "it says backed up as before"
    except undo.Left as e: why = str(e)
    check("undo of stopping a backup whose time is over by now: he hears that it does not run", "is over" in why and len(W.rows) == n, (why, W.rows.keys()))
    twin = put(top / "Work/Documents/a.txt", b"work").parent; h.ask("and these", what=str(twin), to=to, days="daily"); check("two folders of one name, from two plans, do not end up in one, and the question says which is meant", b.plans[max(b.plans)]["from"] == [[str(twin), "Documents 2"]] and f"From {twin}" in h.cards[-1][1] and "From " not in h.cards[0][1], (b.plans, h.cards[-1])); b.drop(dict(what="work"))
    n = len(h.cards); h.ask("run the documents backup now"); h.ask("back up my documents"); check("one that is set up runs at once when he says so", W.ran == ["1", "1"] and len(h.cards) == n, W.ran)
    check("stop all my backups", (h.ask("stop all my backups"), not W.rows and not b.plans)[1])
    for broken in ("put", "forgets"): W.broken = broken; check(f"Windows does not take it ({broken}): said, and nothing half is left", refuses(lambda: h.ask("back up my documents", **step), "scheduler") and not b.plans and not list((top / "data/backups").glob("*.json")))
    W.broken = ""; W.rows.clear(); n = len(h.cards)
    for says, more in (("in one another", dict(to=docs + "\\in it")), ("in one another", dict(what=[to], to=str(top))), ("no folder", dict(to=str(top / "nowhere"))), ("belongs to Windows", dict(to=os.environ["SystemRoot"])), ("more than a backup of files", dict(what="C:\\")), ("days of the week", dict(every=60, at=None, days=None)), ("days of the week", dict(days=["someday"])), ("already over", dict(days=None, on="2020-01-01")), ("not a date", dict(days=None, on="soon")), ("a time, such as", dict(at="25:00")), ("do not know a folder", dict(what="taxes"))):
        if more.get("to") == docs + "\\in it": (Path(docs) / "in it").mkdir()
        check(f"refused before he is asked: {says}", refuses(lambda: h.ask("back up my documents", **dict(step, **more)), says))
    check("and none of these asked him", len(h.cards) == n); real, backup.outside = backup.outside, lambda: []; check("no external drive: he is told to plug it in", refuses(lambda: h.ask("back up my documents to the external drive every sunday"), "no external drive. Plug it in"))
    backup.outside = lambda: [("E", "Elements"), ("F", "")]; check("two of them: which one", refuses(lambda: h.ask("back up my documents to the external drive every sunday"), "Elements (E:) and one without a name (F:)")); backup.outside = real; check("the drives of this PC are read without rights", isinstance(backup.outside(), list) and backup.disk(os.environ["SystemDrive"][0]) and b.target("c drive")[1][0])
    # what he hears
    h.ask("back up my documents", **step); p = b.plans["1"]; res = top / "data/backups/1.result.json"; now = time.time(); row = dict(began=now - 5, new=0, changed=0, same=3, newer=0, cloud=0, bytes=0, left=[], missing=0, ended=now - 4)
    def run(windows=False, **r): h.spoke.clear(); h.notes.clear(); copies.write(res, r) if r else None; b.look(windows); b.look(windows); return h.spoke
    check("one that worked is a quiet note, once", run(**dict(row, new=212, bytes=5 << 20)) == [] and len(h.notes) == 1 and "copied 212 files, 5 MB" in h.notes[0]["text"], h.notes)
    s = run(**dict(row, ended=now - 3, trouble="Elements (E:) was not connected")); check("one that failed is said aloud, once, with the last good one", len(s) == 1 and "did not work: Elements (E:) was not connected. The last good one was today" in s[0], s)
    h.ask("back up my documents", **dict(step, days=["fri"])); h.spoke.clear(); b.look(); check("he changes only the day: the old failure is not told again", not h.spoke and b.plans["1"]["days"] == [4], h.spoke); p = b.plans["1"]
    s = run(**dict(row, ended=now - 2, new=3, missing=4, left=[["C:\\x\\a.pst", "another program has it open"]] * 4)); check("half of one too, with which files and why", len(s) == 1 and "but 4 files could not be copied: a.pst, another program has it open; a.pst" in s[0] and "and 2 more" in s[0], s)
    s = run(**dict(began=now - 900, pid=os.getpid())); check("one that broke off, although its number belongs to another program by now", len(s) == 1 and "broke off" in s[0], s); W.rows["1"]["last"] = dt.datetime.now() + dt.timedelta(minutes=-2); p["made"] = now - 9000; W.rows["1"]["trouble"] = "the program for it is gone"
    s = run(True); check("Windows started it and nothing came of it: said, once", len(s) == 1 and "nothing came of it: the program for it is gone" in s[0], s); W.rows["1"]["on"] = False; s = run(True); check("somebody switched it off in Windows' scheduler", len(s) == 1 and "switched off in Windows' scheduler" in s[0], s)
    W.rows.clear(); check("and the list says it as well", "gone from Windows' scheduler" in h.ask("what backups do I have")); (top / "data/backups/9.json").write_text("{", "utf-8"); h2 = Host(top / "data", {}); b2 = backup.Backup(h2, W, wait=9999); check("a damaged plan does not take the others with it", list(b2.plans) == ["1"], b2.plans)
    n = len(b.plans); h.ask("once", what="pictures", to=to); h.ask("once more", what="pictures", to=to); check("one that did not work the first time is not listed twice", len(b.plans) == n + 1, b.plans)
    b.forget(); check("delete everything: the plans go from Windows' list", not W.rows and not b.plans)
    h, b, top = rig("letters", start=False); to = str(top / "drive"); step = dict(what="documents", to=to, days=["sun"]); b.target = lambda name: (to, [101, "Home"], "Home"); h.ask("every Sunday", **step)
    b.target = lambda name: (to, [202, "Work"], "Work"); h.ask("and to Work every Friday", **dict(step, days=["fri"]))
    check("a second drive under the same letter leaves the first one's plan alone", [p["drive"][0] for p in b.plans.values()] == [101, 202] and "<Sunday/>" in b.tasks.rows["1"]["text"])
    b.plans["1"]["root"] = ("M" if to[0] != "M" else "N") + to[1:]; b.target = lambda name: (to, [101, "Home"], "Home"); h.ask("Home on Monday instead", **dict(step, days=["mon"]))
    check("the same drive under another letter: still one plan for it", len(b.tasks.rows) == 2 and "<Monday/>" in b.tasks.rows["1"]["text"] and "<Friday/>" in b.tasks.rows["2"]["text"])
    h, b, top = rig("names", start=False); to = top / "drive"; ran = lambda b, top: (time.sleep(.05), copies.main(str(top / "data/backups/1.json")), b.look())
    for x, age in (("Oak", 100), ("Elm", 5000)): h.ask("back up these", what=str(put(top / x / "Invoices/1.txt", x.encode(), age).parent), to=str(to)); ran(b, top)
    own = next(to.glob("Backup of *"), to); got = {str(p.relative_to(own)): p.read_bytes() for p in to.rglob("*.txt")}; check("two folders of one name, the second when the first backup is long over: still not in one", not b.plans and got == {"Invoices\\1.txt": b"Oak", "Invoices 2\\1.txt": b"Elm"}, (got, h.spoke))
    # what lies there and is not of this program: another PC's copies, or an old laptop's files
    h, b, top = rig("theirs", start=False); to, docs = top / "drive", put(top / "Documents/budget.txt", b"mine", 5000).parent; own = f"Backup of {backup.platform.node() or 'this PC'}" + f" ({os.environ.get('USERNAME')})" * bool(os.environ.get("USERNAME")); step = dict(what="documents", to=str(to), days="daily")
    old = [put(to / x, b"theirs", 9e5) for x in ("Documents/budget.txt", f"{own}/Documents/budget.txt", f"{own}/{copies.EARLIER}/Documents 2/budget.txt")]; was = tree(to); h.ask("back up my documents", **step); ran(b, top); put(docs / "budget.txt", b"mine, new", 50); ran(b, top); now = tree(to)
    check("files of that name that lie there already are neither moved nor written over, also after two runs", all(now[x] == y for x, y in was.items()) and (to / own / "Documents 3/budget.txt").read_bytes() == b"mine, new" and (to / own / copies.EARLIER / "Documents 3/budget.txt").read_bytes() == b"mine", now)
    h.ask("back up my documents", **dict(step, days=["fri"])); check("the same with another day goes on in its own copies", b.plans["1"]["from"] == [[str(docs), "Documents 3"]] and len(b.plans) == 1, b.plans); h.ask("stop all my backups"); h.ask("back up my documents", **step); check("and so does one that he had stopped", b.plans["1"]["from"] == [[str(docs), "Documents 3"]], b.plans)
    two = top / "stick"; put(two / own / "Documents 3/budget.txt", b"theirs"); h.ask("and on the stick", **dict(step, to=str(two))); check("a folder it knows from another drive: there it looks as well", b.plans["2"]["from"] == [[str(docs), "Documents"]], b.plans)
    b.plans["1"].update(below="", **{"from": [[str(docs), "Documents"]]}); h.ask("back up my documents", **dict(step, days=["sun"])); check("a plan from before, without a folder of its own there, stays with its copies", (b.plans["1"]["below"], b.plans["1"]["from"], b.plans["1"]["days"]) == ("", [[str(docs), "Documents"]], [6]), b.plans)
    h, b, top = rig("missed", start=False); h.ask("once", what="documents", to=str(top / "drive")); p = b.plans["1"]; p["made"] = time.time() - 300; b.save(p); b.close()
    b.tasks.rows["1"].update(last=dt.datetime.fromtimestamp(int(p["made"])), trouble="the program for it is gone")
    h, b, top = rig("missed", b.tasks, start=False); b.look(True); b.look(True)
    check("the very first start came to nothing: said once after a restart", len(h.spoke) == 1 and "program for it is gone" in h.spoke[0] and not b.plans["1"].get("asked"), h.spoke)
    check("and he can ask why", "program for it is gone" in h.ask("Did my backup work?"))
    h, b, top = rig("ahead", start=False); put(top / "Documents/a.txt"); h.ask("back up my documents", what="documents", to=str(top / "drive"), on=(dt.date.today() + dt.timedelta(3)).isoformat(), at="20:00"); h.ask("run the backup now", act="now", what=""); ran(b, top)
    check("one for a later day still stands on Windows' list after it ran now as well", list(b.plans) == list(b.tasks.rows) == ["1"], (b.plans, h.spoke)); [p.update(on=dt.date.today().isoformat(), at="00:00") for p in b.plans.values()]; ran(b, top); check("and it goes when its day is over", not b.plans and not b.tasks.rows, b.plans)
    h, b, top = rig("call", start=False); kept = []; h.addons["meetings"] = Fake(hold=lambda text, exact=False, of=None: kept.append(text) or text); b.tell("The backup of Documents did not work.", True); check("in his video call it is written and kept, not said", len(kept) == 1 and not h.spoke, (kept, h.spoke))
    h, b, top = rig("away", start=False); off = []; h.ask("back up my documents", what="documents", to=str(top / "drive"), days="daily"); b.bell = Fake(keep=lambda *a: off.append(a)); h.s = Fake(state="live", mode=""); copies.write(top / "data/backups/1.result.json", dict(began=time.time() - 5, ended=time.time(), trouble="the drive was full")); b.is_there = lambda: False; b.look()
    check("nobody there: it is not told to an empty room, and Windows' notification stays", not h.spoke and not off, h.spoke); b.is_there = lambda: True; b.look(); b.look(); check("he is back: told, once, and in a call Windows need not say it", len(h.spoke) == 1 and off == [({}, "1-")], (h.spoke, off))
    h, b, top = rig("nobody", start=False); asked = []; b.look, b.wait, b.stir = asked.append, 0, Fake(wait=lambda s: b.over.set(), clear=lambda: None, set=lambda: None)
    for here in (False, True): b.is_there = lambda: here; b.over.clear(); b.loop()
    check("what Windows' list has to tell waits for him, too", asked == [False, True], asked)
    h, b, top = rig("network", start=False); real, copies.look = copies.look, lambda path: None; nas = r"\\nas\home\backup"; b.target = lambda to: (nas, [1, ""], nas); h.ask("back up my documents", what="documents", to=nas, days="daily"); check("a folder in the network: each PC has one of its own in it", b.plans["1"]["below"].startswith("Backup of ") and "Backup of " in h.cards[-1][1], h.cards[-1])
    mine, was = b.plans["1"]["below"], os.environ.get("USERNAME"); os.environ["USERNAME"] = "Mara"
    h, b, top = rig("network2", start=False); b.target = lambda to: (nas, [1, ""], nas); h.ask("back up my documents", what="documents", to=nas, days="daily"); copies.look = real; os.environ.pop("USERNAME"); os.environ.update({"USERNAME": was} if was else {})
    check("and so has each person on one PC: their Documents do not end up in one", b.plans["1"]["below"] != mine and "(Mara)" in b.plans["1"]["below"], (mine, b.plans["1"]["below"]))
    h, b, top = rig("choosing", start=False); to = str(top / "drive"); h.ask("both", what=["documents", "pictures"], to=to, days="daily")
    check("back up my documents: not the pictures as well", refuses(lambda: h.ask("back up my documents"), "which", pilot.Unsure) and not b.tasks.ran, b.tasks.ran)
    for said in ("run the documents backup now", "start the backup of my documents", "check my documents backup", "stop backing up my documents"):
        check(f"{said}: never silently choose a plan with more folders", refuses(lambda: h.ask(said), "which", pilot.Unsure) and not b.tasks.ran and list(b.tasks.rows) == ["1"], b.tasks.ran)
    h.ask("just documents", what="documents", to=to, days=["fri"]); h.ask("back up my documents"); check("the plan for just these folders runs", b.tasks.ran == ["2"], b.tasks.ran)
    h.ask("run the documents backup now"); h.ask("run the documents and pictures backup now")
    check("both phrasings select exactly the sources named", b.tasks.ran == ["2", "2", "1"], b.tasks.ran)
    check("verify chooses the same exact plan", "no original files" in h.ask("verify my documents backup"))
    stick = top / "stick"; stick.mkdir(); h.ask("also to the stick", what="documents", to=str(stick), days=["sun"])
    for said in ("back up my documents", "run the documents backup now", "check my documents backup"):
        check(f"{said}: two plans for just these folders: which one?", refuses(lambda: h.ask(said), "which", pilot.Unsure) and b.tasks.ran == ["2", "2", "1"], b.tasks.ran)
    h.ask("stop all my documents backups")
    check("all with a folder name stops only its exact plans", list(b.tasks.rows) == ["1"], b.tasks.rows)
    office = put(top / "Office/report.txt").parent
    h.ask("both", what=[str(office), "documents"], to=to, days="daily")
    check("a custom name alone cannot start a broader plan either", refuses(lambda: h.ask("run the office backup now"), "which", pilot.Unsure))
    h.ask("run the office and documents backup now")
    check("a custom and a known folder together name their own plan", b.tasks.ran[-1] == "2", b.tasks.ran)




def called():
    """Folders with "and" in their name, as a brain gives them."""
    top = OUT / "called"; at = {x: [put(top / x / "a.txt").parent] for x in ("research and development", "photos and videos", "pictures", "videos", "documents")}; b = backup.Backup.__new__(backup.Backup); b.host = Host(top / "data", at)
    got = lambda what: [os.path.basename(p) for p in b.folders(what)]
    check("a folder whose name has an \"and\" in it is one folder, and that one", got("Research and Development") == ["research and development"] and got("Photos and Videos") == ["photos and videos"], got("Photos and Videos"))
    check("two folders are still two", got("documents and pictures") == ["documents", "pictures"] and got("Documents, videos and pictures") == ["documents", "videos", "pictures"])


def halves():
    """A copy that does not get to its place leaves nothing behind. Runs also where there is no Windows, with a stand-in for its copying."""
    top = OUT / "halves"; src, to, half = put(top / "src/film.mkv", b"film" * 500), top / "to", "unfinished 1.terppilot"; put(to / "Documents/film.mkv", b"old", 86420); was = copies.long, copies.k
    if os.name != "nt": copies.long, copies.k = lambda p: p, Fake(CopyFileExW=lambda a, b, *_: bool(shutil.copy2(a, b)), CreateMutexW=lambda *a: 1, WaitForSingleObject=lambda *a: 0, ReleaseMutex=lambda h: 1, CloseHandle=lambda h: 1)
    def copied(name): copies.copy(str(src), str(to / name), str(to), os.path.normpath(name), half)         # with Windows' own strokes, as a backup hands them over: long paths take no others
    real_move, real_install = copies.os.replace, copies.install
    def scanned(end):
        def move(a, b):
            if str(a).endswith(end): raise PermissionError(13, "a virus scanner is looking at it")
            real_move(a, b)
        if end == half:
            def block_install(a, b):
                if str(a).endswith(end):
                    raise PermissionError(13, "a virus scanner is looking at it")
                real_install(a, b)
            copies.install = block_install
        else:
            copies.os.replace = move
    scanned("film.mkv")
    try: said = refuses(lambda: copied("Documents/film.mkv"), "virus scanner", OSError)
    finally: copies.os.replace = real_move
    check("the old one cannot be moved out of the way: no half file stays there", said and (to / "Documents/film.mkv").read_bytes() == b"old" and not (to / half).exists(), os.listdir(to))
    real = copies.k; copies.k = Fake(**{x: getattr(real, x) for x in ("CreateMutexW", "WaitForSingleObject", "ReleaseMutex", "CloseHandle")}, CopyFileExW=lambda a, b, *_: real.CopyFileExW(a, b, *_) and src.open("ab").write(b"more"))
    check("a recording that is still being written: nor here", refuses(lambda: copied("Documents/new.mkv"), "being written", OSError) and not (to / "Documents/new.mkv").exists() and not (to / half).exists(), os.listdir(to))
    copies.k = real; copied("Documents/new.mkv"); check("and when it is done, it is copied", (to / "Documents/new.mkv").read_bytes() == src.read_bytes())
    scanned(half)
    try: said = refuses(lambda: copied("Documents/film.mkv"), "virus scanner", OSError)
    finally: copies.install = real_install
    film = to / "Documents/film.mkv"; check("the new copy cannot take its place: the one from before is back in it", said and film.is_file() and film.read_bytes() == b"old" and not (to / half).exists(), sorted(tree(to)))
    for rollback in (False, True):
        name = f"Documents/race-{rollback}.mkv"
        target = put(to / name, b"earlier", 86420)
        def arrive(a, b):
            if rollback and str(a).endswith(half):
                raise PermissionError(13, "a virus scanner is looking at it")
            target.write_bytes(b"just saved")
            real_install(a, b)
        copies.install = arrive
        try:
            failed = refuses(lambda: copied(name), "", OSError)
        finally:
            copies.install = real_install
        check(f"a new file stays put during {'rollback' if rollback else 'installation'}",
              failed and target.read_bytes() == b"just saved" and (to / copies.EARLIER / name).read_bytes() == b"earlier" and not (to / half).exists())
    copies.long, copies.k = was


def kept():
    """What must not get lost: the version before, a plan, and what he has to hear."""
    import bell
    ran = lambda b, top, id=1: (time.sleep(.05), copies.main(str(top / f"data/backups/{id}.json")), b.look())
    far = lambda path: ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x1000)
    # two backups with a folder in common, at the same moment
    one = OUT / "shared"; (one / "to").mkdir(parents=True); docs, old = one / "Documents", one / "to" / copies.EARLIER / "Documents"; put(one / "Pictures/p.bin"); two = plan(docs, one / "to", id=2, **{"from": [[str(docs), "Documents"], [str(one / "Pictures"), "Pictures"]]})
    for i in range(150): put(docs / f"{i}.txt", b"one" * r_(i), 90000)
    copies.run(two); [put(docs / f"{i}.txt", b"second" * r_(i), 9000) for i in range(150)]
    for p in (plan(docs, one / "to"), two): (one / f"{p['id']}.json").write_text(json.dumps(p), "utf-8")
    procs = [subprocess.Popen([sys.executable, copies.__file__, str(one / f"{i}.json")]) for i in (1, 2)]; codes = [x.wait(60) for x in procs]; there = sum((old / f"{i}.txt").is_file() and (old / f"{i}.txt").read_bytes() == b"one" * r_(i) for i in range(150))
    check("two backups with a folder in common, at the same moment: the version before is the real one, of every file", codes == [0, 0] and there == 150 and tree(docs) == tree(one / "to/Documents") and not list((one / "to").glob("unfinished*")), (codes, there))
    put(docs / "0.txt", b"the third", 900); real = copies.k.CopyFileExW
    def meanwhile(*a): copies.k.CopyFileExW = real; copies.run(plan(docs, one / "to")); return real(*a)
    copies.k.CopyFileExW = meanwhile; got = copies.run(two); copies.k.CopyFileExW = real; check("the other one was quicker: nothing is put there twice, and it counts as there", (got["changed"], got["same"], got["missing"]) == (0, 151, 0) and (old / "0.txt").read_bytes() == b"second" * r_(0) and (one / "to/Documents/0.txt").read_bytes() == b"the third" and not list((one / "to").glob("unfinished*")), got)
    # once only, done while he is away
    h, b, top = rig("bed", start=False); put(top / "Documents/a.txt"); step = dict(what="documents", to=str(top / "drive")); here = [False]; b.is_there = lambda: here[0]; h.ask("back up my documents", **step); ran(b, top); said = h.ask("Did my backup work?")
    check("once, and nobody is there when it is done: it waits for him, and he can ask", not h.spoke and not h.notes and "copied 1 file" in said and list(b.plans) == ["1"], (h.spoke, h.notes, said)); wait, b.stir, b.wait = [], Fake(wait=lambda s: wait.append(s) or b.over.set(), clear=lambda: None, set=lambda: None), 0; b.loop(); b.over.clear(); b.stir = threading.Event(); check("and nothing looks every second until then", wait == [20], wait)
    said = h.ask("back up my documents", **step); b.look(); check("the same again before he knew: he hears of the first now, and the new one runs on", "copied 1 file" in said and "has started" in said and list(b.plans) == list(b.tasks.rows) == ["1"] and not h.spoke, (said, b.plans))
    ran(b, top); here[0] = True; b.look(); b.look(); check("he is back: told, once, and the plan is gone", len(h.spoke) == 1 and "found nothing new" in h.spoke[0] and not b.plans and not b.tasks.rows, h.spoke)
    said = [h.ask(x) for x in ("Did my backup work?", "Did the backup finish?", "When was my last backup?")]; check("and he can still ask how it went", all("The backup of Documents today" in x and "Nothing is set up to run again" in x for x in said), said)
    h.ask("and pictures", what="pictures", to=str(top / "drive"), days="daily"); check("also beside another one, for two days", "The backup of Documents today" in h.ask("Did my backup work?")); d = json.loads((top / "data/backups/once").read_text("utf-8")); d["run"]["ended"] -= 3 * 86400; copies.write(top / "data/backups/once", d); check("and then no more", "The backup of Documents" not in h.ask("Did my backup work?"))
    # most of it is only in the cloud
    h, b, top = rig("onedrive", start=False); [far(put(top / f"Documents/{i}.txt")) for i in range(40)]; put(top / "Documents/here.txt"); rows, was, bell.Bell = [], bell.Bell, lambda data, kind: Fake(keep=lambda *a: rows.append(a)); h.ask("back up my documents", **dict(step, to=str(top / "drive"), days="daily")); p = b.plans["1"]; p["bell"] = True; b.save(p); b.is_there = lambda: False; ran(b, top)
    check("most files are only in the cloud, and nobody is there: it waits, and Windows shows it", not h.notes and not h.spoke and len(rows) == 1 and next(iter(rows[0][0].values()))[1] == "The backup of Documents left out 40 files" and rows[0][1] == "1-", (h.notes, rows)); b.is_there = lambda: True; b.look(); b.look()
    check("he is back: said aloud, once, and that was no good one", len(h.spoke) == 1 and "40 files are only in the cloud" in h.spoke[0] and "good" not in p, (h.spoke, p)); ran(b, top); far(put(top / "Documents/41.txt")); ran(b, top); check("the same the next day, or one more: a quiet note", len(h.spoke) == 1 and len(h.notes) == 2 and len(rows) == 1, (h.spoke, rows))
    [far(put(top / f"Documents/new {i}.txt")) for i in range(20)]; ran(b, top); check("many more: said again", len(h.spoke) == 2 and "61 files" in h.spoke[1] and len(rows) == 2, h.spoke); [put(top / f"Pictures/{i}.txt") for i in range(5)]; far(put(top / "Pictures/far.txt")); h.ask("and pictures", what="pictures", to=str(top / "drive"), days="daily"); ran(b, top, 2); check("a few of many: said once, and still a good one", len(h.spoke) == 3 and "1 file is only in the cloud" in h.spoke[2] and b.plans["2"].get("good"), h.spoke); bell.Bell = was
    # an older file takes the name of one that is backed up
    h, b, top = rig("older", start=False); put(top / "Documents/report.txt", b"draft", 100); put(top / "Documents/b.txt"); rows, was, bell.Bell = [], bell.Bell, lambda data, kind: Fake(keep=lambda *a: rows.append(a)); h.ask("back up my documents", what="documents", to=str(top / "drive"), days="daily"); p = b.plans["1"]; p["bell"] = True; b.save(p); ran(b, top); good, quiet = p["good"], len(h.spoke)
    put(top / "Documents/report.txt", b"signed final", 9e5); ran(b, top); ran(b, top)
    check("its copy is newer and stays: said aloud with its name, once, also by Windows, and that was no good one", quiet == 0 and len(h.spoke) == 1 and "1 copy is newer than the file here and stayed: report.txt." in h.spoke[0] and p["good"] == good and len(rows) == 1 and next(iter(rows[0][0].values()))[1:3] == ("The backup of Documents left out 1 file", "The copy there is newer, so it stayed."), (h.spoke, p, rows)); bell.Bell = was
    # a file that is a folder now, and the other way round
    one = OUT / "turned"; (one / "to").mkdir(parents=True); docs, there, p = one / "Documents", one / "to/Documents", plan(one / "Documents", one / "to"); put(docs / "x", b"file"); copies.run(p); (docs / "x").unlink(); put(docs / "x/y", b"in", 500); got = copies.run(p); put(docs / "x/y", b"in it", 50); more = copies.run(p); early = tree(one / "to" / copies.EARLIER)
    check("a file that is a folder now: what is in it is backed up, and the old file and the version before are kept", (got["new"], got["missing"], more["changed"], more["missing"]) == (1, 0, 1, 0) and (there / "x/y").read_bytes() == b"in it" and early == {str(Path("Documents/x 2")): hashlib.md5(b"file").hexdigest(), str(Path("Documents/x/y")): hashlib.md5(b"in").hexdigest()} and not list((one / "to").glob("unfinished*")), (got, more, early))
    # OneDrive has taken his documents over
    h, b, top = rig("moved", start=False); docs, new = top / "Documents", top / "OneDrive/Documents"; put(docs / "a.txt"); step = dict(what="documents", to=str(top / "drive"), days=["sun"]); h.ask("back up my documents", **step); ran(b, top); p = b.plans["1"]; good = p["good"]; check("the plan knows that these are his documents", p["usual"] == {str(docs): "documents"} and not h.spoke, p)
    new.mkdir(parents=True); os.replace(docs / "a.txt", new / "a.txt"); put(docs / "desktop.ini"); ran(b, top); check("an empty folder is not called nothing new, and it is no good backup", "found no files in it" in h.notes[-1]["text"] and p["good"] == good and not h.spoke, h.notes); backup.places = lambda: dict(documents=[new, docs]); ran(b, top); b.look(True)
    check("Windows has them in another place: he is told where, once", len(h.spoke) == 1 and f"Windows has your Documents in {new.parent} now" in h.spoke[0] and p["good"] == good, h.spoke); h.ask("back up my documents", **step); check("he sets it up again: the new place is in it, and it is still one backup", len(b.plans) == len(b.tasks.rows) == 1 and [f for f, _ in b.plans["1"]["from"]] == [str(new), str(docs)] and "Until now it was every Sunday" in h.cards[-1][1], (b.plans, h.cards[-1]))
    b.look(True); check("and then all is well", len(h.spoke) == 1, h.spoke); backup.places = lambda: dict(documents=[docs]); q = dict(b.plans["1"], **{"from": [[str(new), "Documents"]]}); check("OneDrive gives them back: noticed as well", b.moved(q) == {"documents": str(docs)}, b.moved(q)); check("a drive that is not plugged in has not moved anything", not b.moved(dict(q, usual={next(f"{x}:" for x in "QXYZJKLMN" if not os.path.exists(f"{x}:\\")) + "\\Documents": "documents"}))); backup.places = dict
    res = top / "data/backups/1.result.json"; res.write_text("[1]"); b.look()
    check("a damaged result does not stop reports or spoil the plan", not b.came(b.plans["1"]) and "Documents to" in h.ask("What backups do I have?"))
    # without a call nobody says it
    h, b, top = rig("no call", start=False); off = []; res = top / "data/backups/1.result.json"; h.ask("back up my documents", what="documents", to=str(top / "drive"), days="daily"); b.bell = Fake(keep=lambda *a: off.append(a)); row = dict(began=time.time() - 5, ended=time.time() - 3, trouble="the drive was full"); copies.write(res, row); b.look()
    check("no call is open: Windows' notification stays", len(h.spoke) == 1 and not off, off); h.s = Fake(state="live", mode="hold"); copies.write(res, dict(row, ended=time.time() - 2)); b.look(); check("nor while it only listens", len(h.spoke) == 2 and not off, off); h.s = Fake(state="idle", mode="")
    copies.write(res, dict(began=time.time() - 900, pid=os.getpid())); b.look(); check("it broke off, so nobody has told Windows: it does now", len(off) == 1 and off[0][1] == "1-" and "broke off" in next(iter(off[0][0].values()))[2], off)
    # a plan that cannot be read
    h, b, top = rig("unread", start=False); W, to, file = b.tasks, str(top / "drive"), top / "data/backups/1.json"; h.ask("back up my documents", what="documents", to=to, days="daily"); real, order, swaps = os.fsync, [], os.replace; os.fsync = lambda n: order.append("disk") or real(n); os.replace = lambda *a: order.append("name") or swaps(*a); b.save(b.plans["1"]); os.fsync, os.replace = real, swaps; check("a plan is on the disk before it takes the place of the old one", order == ["disk", "name"], order)
    k = ctypes.windll.kernel32; k.CreateFileW.restype = ctypes.c_void_p; held = k.CreateFileW(str(file), 0x80000000, 0, None, 3, 0, None); h2 = Host(top / "data", {"pictures": [top / "Pictures"]}); b2 = h2.addons["backup"] = backup.Backup(h2, W, wait=9999); said = h2.ask("What backups do I have?"); h2.ask("and pictures", what="pictures", to=to, days="daily"); k.CloseHandle(ctypes.c_void_p(held))
    check("another program holds it at the start: not taken for none, and a new one does not get its number", "cannot be read right now" in said and "No backup" not in said and list(b2.plans) == ["2"] and set(W.rows) == {"1", "2"}, (said, b2.plans)); b2.look(); check("and it is there at the next look", set(b2.plans) == {"1", "2"} and not b2.unread and not h2.spoke, (b2.plans, h2.spoke))
    file.with_name("3.json").write_text("[1]"); h4 = Host(top / "data", {}); b4 = backup.Backup(h4, W, wait=9999); said = b4.list({}); b4.close()
    check("a list in place of a plan: he hears which backups still run", "is damaged" in said and "Documents" in said and "Pictures" in said and set(W.rows) == {"1", "2"}, said)
    for broken in (dict(at="18:70"), dict(at="7 pm"), dict(at=None), dict(days=[7]), dict(days=["sun"]), dict(days=3), dict(days=None, on="2031-02-29"),
                   dict(days=[-1]), dict(days=[True]), dict(days=[5.0, 6.0]), dict(days=[]), dict(days={}), dict(on="2031-02-29"),
                   dict(days=None, on=20310229), dict(days=None, on="2032-02-29", at=1200), dict(days=None, on="2032-02-29", at="18:40+02:00")):
        file.with_name("3.json").write_text(json.dumps(dict(json.loads(file.read_bytes()), id=3, what="Letters", days=[5, 6], at="18:40") | broken)); W.rows["3"] = dict(W.rows["1"]); h4 = Host(top / "data", {}); b4 = h4.addons["backup"] = backup.Backup(h4, W, wait=9999)
        try: said = h4.ask("What backups do I have?")
        except Exception as e: said = repr(e)
        b4.close(); check(f"a time that does not exist hides no other backup, and he hears of it: {broken}", "is damaged" in said and "Documents to" in said and "Pictures to" in said and "Letters" not in said and set(W.rows) == {"1", "2"} and not file.with_name("3.json").exists(), said)
    original = file.read_bytes()
    from unittest.mock import patch
    # A reused plan number can be damaged twice in the same clock tick.
    repeat = file.with_name("3.json")
    before = set(file.parent.glob("3.unreadable.*.json"))
    damaged = [b'{"days":[true]}', b'{"on":"2031-02-29"}']
    with patch.object(backup.time, "time_ns", return_value=12345):
        for raw in damaged:
            repeat.write_bytes(raw)
            check("put aside a reused number even at the same time", b2.aside("3", raw))
    saved = set(file.parent.glob("3.unreadable.*.json")) - before
    check("both recovery copies survived", sorted(p.read_bytes() for p in saved) == sorted(damaged))
    file.write_bytes(b"{")
    h4 = Host(top / "data", {}); b4 = backup.Backup(h4, W, wait=9999)
    try:
        with patch.object(Path, "rename", side_effect=PermissionError("held")):
            said = b4.list({})
        check("no recovery file, no removal", "kept" in said and file.read_bytes() == b"{" and "1" in W.rows and "1" in b4.unread, said)
        b4.fetch()
        legacy = dict(json.loads(original), days=None, on=20320229, at="12:40")
        file.write_text(json.dumps(legacy), "utf-8")
        check("a valid numeric date repaired between fetch and report survives", not b4.spoiled() and b4.plans["1"] == legacy and "1" in W.rows and file.exists())
    finally:
        b4.close()
    file.write_bytes(b"[" * 1200 + b"]" * 1200)
    h4 = Host(top / "data", {}); b4 = backup.Backup(h4, W, wait=9999)
    try:
        check("a damaged nested plan leaves the other visible", set(b4.plans) == {"2"} and b4.unread.get("1"))
        file.write_bytes(original)
        said = b4.list({})
        check("a repair before the first report survives", "Documents to" in said and "Pictures to" in said and not b4.unread
              and set(W.rows) == {"1", "2"} and file.read_bytes() == original, said)
    finally:
        b4.close()
    file.with_name("3.json").write_bytes(file.read_bytes())
    h5 = Host(top / "data", {}); b5 = backup.Backup(h5, W, wait=9999); said = b5.list({}); b5.close()
    check("a plan with another backup's number cannot replace or stop that backup", "is damaged" in said and set(b5.plans) == set(W.rows) == {"1", "2"}, said)
    file.write_bytes(bytes(399)); (top / "data/backups/2.json").write_bytes(b""); h3 = Host(top / "data", {}); b3 = h3.addons["backup"] = backup.Backup(h3, W, wait=9999); check("damaged after a power cut: somebody looks after it", b3.thread and b3.thread.is_alive() and set(b3.unread) == {"1", "2"}); b3.look(); b3.look()
    check("he is told, once, and Windows lets go of them", len(h3.spoke) == 1 and "2 of your backups are damaged" in h3.spoke[0] and not W.rows and not list(file.parent.glob("[12].json")), (h3.spoke, W.rows)); check("and then there is none", "No backup is set up" in h3.ask("What backups do I have?")); [x.close() for x in (b, b2, b3)]
    check("damaged plans kept for recovery", all(any(p.read_bytes() == raw for p in file.parent.glob(f"{i}.unreadable.*.json")) for i, raw in ((1, bytes(399)), (2, b""))))


def windows():
    """The whole way with Windows' real scheduler: set up, run by Windows, found again at the next start."""
    r = random.Random(5); W = scheduler.Tasks(OUT / "windows/data", "Backup"); h, b, top = rig("windows", W); to = top / "drive"; [put(top / f"Documents/{'sub/' * (i % 3)}{i}.bin", r.randbytes(20_000)) for i in range(300)]
    try:
        said = h.ask("back up my documents every sunday", what="documents", to=str(to), days=["sun"], at="20:00"); its = to / b.plans["1"]["below"] / "Documents"; put(its / "planted.txt", b"his"); row = W.list().get("1"); check("it stands in Windows' scheduler, for the next Sunday at eight", row and row["on"] and row["next"].weekday() == 6 and row["next"].hour == 20 and "the first time" in said, (said, row))
        t = time.time(); print("    ", h.ask("run it now")); s = until(lambda: h.spoke); took = time.time() - t; check("Windows runs it, and he hears when it is done", s and "copied 300 files, 6 MB" in s[0], s); print(f"     told after {took:.1f} s")
        a, z = tree(top / "Documents"), tree(its); check("all 300 are there by hash, and the planted file is still there", all(z.get(x) == v for x, v in a.items()) and (its / "planted.txt").read_bytes() == b"his", len(z))
        b.close(); to.rename(top / "unplugged"); W.run(1); res = top / "data/backups/1.result.json"; bad = until(lambda: json.loads(res.read_text("utf-8")).get("trouble")); check("with the program closed and the drive gone it still runs, and writes down why it failed", bad and "was not there" in bad, bad)
        h2 = Host(top / "data", {}); b2 = h2.addons["backup"] = backup.Backup(h2, W, wait=0); s = until(lambda: h2.spoke); check("the next start tells it, with the last good one", s and "did not work" in s[0] and "The last good one was today" in s[0], s); time.sleep(.2); b2.close()
        h3 = Host(top / "data", {}); b3 = h3.addons["backup"] = backup.Backup(h3, W, wait=0); time.sleep(.5); check("and the one after that does not say it again", not h3.spoke, h3.spoke); (top / "unplugged").rename(to)
        said = h3.ask("When was my last backup?"); check("he can ask", "did not work" in said and "The next one is" in said, said); h3.ask("cancel my backup"); check("cancelled by voice: gone from Windows' scheduler, the copies stay", not W.list() and len(tree(its)) == 301); b3.close()
        h4 = Host(top / "data", {"documents": [top / "Documents"]}); b4 = h4.addons["backup"] = backup.Backup(h4, W, wait=0); put(top / "Documents/late.txt", b"late"); h4.ask("back up my documents", what="documents", to=str(to)); s = until(lambda: h4.spoke); check("once, now: the question says so, it runs, and leaves nothing behind", "once, now" in h4.cards[-1][0] and s and "copied 1 file" in s[0] and until(lambda: not W.list(), 5) is True and not b4.plans, (h4.cards, s)); b4.close()
    finally: [W.drop(i) for i in list(W.list())]
    code = subprocess.run(["schtasks", "/query", "/tn", "\\" + W.folder + "\\"], capture_output=True, creationflags=0x08000000).returncode; check("nothing of this test is left in the scheduler, not even the folder", code != 0, code)


def app_():
    """The app itself: his words, the planner with a scripted brain, the card, his click, Windows, the answer."""
    import soak_test as S
    S.how(); S.parts.NOW = S.parts.read("none"); S.parts.NOW["voice"]["use"], S.parts.NOW["ears"]["use"], S.parts.NOW["addons"]["use"] = "none", "off", ["backup"]; top = OUT / "app"; docs, to = top / "Documents", top / "drive"; put(docs / "a.txt", b"a"); to.mkdir()
    s = S.app.Session(S.push, set(), OUT / "app/data/calls"); s.desktop.current = lambda: None; b = s.host.addons.get("backup")
    try:
        check("the app loads it", isinstance(b, backup.Backup), s.host.failed); s.host.addons["system"] = Host(top / "x", {"documents": [docs]}).addons["system"]; step = [dict(do="backup", what="documents", to=str(to), days=["sun"], at="20:00"), dict(do="done", say="All backed up.")]
        for yes in (False, True):
            S.how(steps=step); S.seen.clear(); r = S.later(s, "Keep a safe copy of my papers over there, once a week"); card = S.until(lambda: next((m for m in S.seen if m["t"] == "hold"), None)); check("the card names what, where and when, and nothing is set up yet", card and card["what"] == f"Back up Documents to {to}, every Sunday at 8 PM" and str(to) in card["item"] and not b.tasks.list(), card)
            s.answer(yes, "click"); r = r(20); check("yes: he hears what Windows has, not what the brain expected" if yes else "no: nothing", r and (r[1].startswith("Done. Documents will be backed up every Sunday at 8 PM") and list(b.tasks.list()) == ["1"] if yes else not b.tasks.list() and "backed up" not in r[1]), r)
        S.how(); r = S.ask(s, "What backups do I have?"); check("the list, without a model", r[1].startswith("Documents to ") and "The first one is" in r[1], r)
        r = S.ask(s, "run the backup now"); t = S.until(lambda: next((m["text"] for m in S.seen if m["t"] == "saying" and "copied" in m.get("text", "")), None), 30); check("run now, by Windows, and told", "has started" in r[1] and t and "copied 1 file" in t and next(to.glob("Backup of */Documents/a.txt")).read_bytes() == b"a", (r, t))
        S.seen.clear(); r = S.later(s, "stop my backup"); S.until(lambda: any(m["t"] == "hold" for m in S.seen)); s.answer(True, "click"); r = r(20); check("stop my backup: asked, and gone", r and r[1].startswith("Done. No more backups") and not b.tasks.list(), r)
        r = S.later(s, "undo that")(20); check("undo that: back in Windows' scheduler", list(b.tasks.list()) == ["1"] and "as before" in r[1], r)
        S.seen.clear(); r = S.later(s, "Delete everything you have on me"); card = S.until(lambda: next((m for m in S.seen if m["t"] == "hold"), None)); s.answer(True, "click"); r = r(20); check("delete everything: the question names the backups, and they stop", card and "backups" in card["item"] and r and r[1].startswith("Done") and not b.tasks.list() and not list((OUT / "app/data").rglob("backups/*")) and any(to.glob("Backup of */Documents/a.txt")), (card, r))
    finally: [b.tasks.drop(i) for i in list(b.tasks.list())]; s.close(); shutil.rmtree(S.OUT, ignore_errors=True)


def closed():
    """Something planned "even when you're closed": Windows starts the program shortly before."""
    import habits, socket
    there = OUT / "installed"; there.mkdir(); free = socket.create_server(("127.0.0.1", 0)); port = free.getsockname()[1]; free.close(); source = Path(scheduler.__file__).read_text("utf-8")         # a copy, with a port nothing listens on, that has a program of its own to start
    (there / "scheduler.py").write_text(source.replace("PORT = Path(__file__).resolve().parent, 47615", f"PORT = Path(__file__).resolve().parent, {port}"), "utf-8"); (there / "start.py").write_text("open('started', 'a').write('1')", "utf-8"); scheduler.__file__, was = str(there / "scheduler.py"), scheduler.__file__
    h = Host(OUT / "closed", {}); x = habits.Habits(h); W, S = x.starter, lambda: x.state["schedules"]; day = dict(act="schedule", request="open my calendar", at="09:00", days="weekdays")
    def ask(said, **step): h.said_ = said; return x.serve(dict(do="habit", **step), None)
    xml = lambda id: subprocess.run(["schtasks", "/query", "/xml", "/tn", f"\\{W.folder}\\{W.name(id)}"], capture_output=True, text=True, creationflags=0x08000000).stdout
    try:
        ask("every weekday at nine open my calendar", **day); time.sleep(.3); check("without those words Windows' scheduler hears of nothing, and nobody is asked", not W.list() and not h.cards)
        SAYS = "every weekday at nine open my calendar, even when you're closed"; h.yes = False; check("a no: nothing changes", refuses(lambda: ask(SAYS, **day), "nothing is scheduled", pilot.No) and not W.list() and len(S()) == 1 and "every weekday" not in h.spoke, h.cards)
        h.yes = True; said = ask(SAYS, **day); what, item = h.cards[-1]; id = str(S()[0]["id"]); row = W.list().get(id); text = xml(id)
        check("a yes that names what and when", "start TerpPilot by itself" in what and "weekdays at 9:00 AM" in what and item == "open my calendar" and "Windows starts me two minutes before" in said, (what, item, said))
        check("one task, two minutes early, Monday to Friday, in place of the one from before", len(S()) == 1 and list(W.list()) == [id] and (row["next"].hour, row["next"].minute) == (8, 58) and "<Monday" in text and "<Friday" in text and "<Saturday" not in text and "scheduler.py" in text and "wake" in text, text)
        W.run(id); check("Windows starts the program", until((there / "started").exists) and (there / "started").read_text() == "1")
        check("the same twice is said", refuses(lambda: ask(SAYS, **day), "already scheduled")); check("every ten minutes is refused", refuses(lambda: ask("every ten minutes check my mail even if you are closed", act="schedule", request="check my mail", every=10), "time of day only") and len(W.list()) == 1)
        ask("on mondays at midnight open the news even if you are closed", act="schedule", request="open the news", at="00:01", days=["mon"]); two = str(S()[1]["id"]); check("a minute past midnight on Monday is Sunday, 23:59", W.list()[two]["next"].weekday() == 6 and W.list()[two]["next"].minute == 59, W.list()[two])
        ask("cancel the scheduled news", act="unschedule", what="open the news"); check("off the schedule: off Windows' list", until(lambda: list(W.list()) == [id], 5), W.list()); h.back(); check("and undo puts it back", until(lambda: set(W.list()) == {id, two}, 5), W.list())
        script = next(p for p in (scheduler.HERE / "release/public/src/remove.ps1", scheduler.HERE / "remove.ps1") if p.is_file()).read_text("utf-8-sig"); part = script[script.index("try {                           # backups"):script.index("} catch {}                      # there is none") + 10].replace("TerpPilot", W.folder)
        remove = lambda root: subprocess.run(["powershell", "-NoProfile", "-Command", "function Note($t) { $t }; $Root = '" + str(root) + "'; " + part], capture_output=True, text=True, creationflags=0x08000000).stdout
        b = scheduler.Tasks(OUT / "removed", "Backup"); b.put(1, scheduler.xml([scheduler.quiet(), str(OUT / "removed & gone/src/copies.py"), "1.json"], "practice")); out = remove(OUT / "removed & gone"); check("remove.cmd takes the tasks of its own copy off, and no other", "Off Windows' schedule: Backup 1" in out and not b.list() and set(W.list()) == {id, two}, out)
        x.starter.put(99, scheduler.xml([scheduler.quiet(), str(there / "scheduler.py"), "wake"], "left over", [6], dt.datetime.now() + dt.timedelta(1))); x.close(); time.sleep(.3); check("closed: they stay there", set(W.list()) == {id, two, "99"}); x = habits.Habits(h); time.sleep(.5); check("the next start finds them and leaves them, but one for something he took off before goes", set(W.list()) == {id, two}, W.list())
        with x.lock: x.state.update(schedules=[])
        pc.k.SetEvent(x.wake); check("everything deleted: Windows has none of them", until(lambda: not W.list(), 5), W.list())
    finally: scheduler.__file__ = was; x.close(); time.sleep(.3); [W.drop(i) for i in list(W.list())]


def wake():
    import http.server
    started, here = [], http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("H", (http.server.BaseHTTPRequestHandler,), dict(do_GET=lambda s: (s.send_response(200), s.end_headers()), log_message=lambda *a: None))); threading.Thread(target=here.serve_forever, daemon=True).start()
    check("TerpPilot runs already: nothing is started and nothing comes to the front", scheduler.wake(here.server_port, lambda *a, **k: started.append(a)) is False and not started); port = here.server_port; here.shutdown(); here.server_close()
    check("it does not run: it is started, once", scheduler.wake(port, lambda *a, **k: started.append(a[0])) is True and len(started) == 1 and started[0][1].endswith(("app.py", "start.py")), started)
    half, was = put(OUT / "half/.venv/unfinished"), scheduler.HERE; scheduler.HERE = OUT / "half/src"; check("its packages are being replaced: it is not started in the middle of that", scheduler.wake(port, lambda *a, **k: started.append(a[0])) is False and len(started) == 1, started); half.unlink(); check("and afterwards it is", scheduler.wake(port, lambda *a, **k: started.append(a[0])) is True and len(started) == 2, started); scheduler.HERE = was


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") and not PARTS: PARTS = {"words", "called", "files", "verify", "halves", "plan", "kept", "wake"}; print("left out: windows app closed   nobody is signed in there, and Windows runs these only for somebody who is")
    try:
        for name, part in dict(words=words, called=called, files=files, verify=verify, halves=halves, plan=plans, kept=kept, windows=windows, app=app_, closed=closed, wake=wake).items():
            if not PARTS or name in PARTS: part()
    finally:
        (OUT / "f/src/loop").exists() and os.rmdir(OUT / "f/src/loop")          # only the link
        shutil.rmtree(copies.long(str(OUT)), onerror=lambda f, path, e: (os.chmod(path, stat.S_IWRITE), f(path)))
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not (good and all(good)))
