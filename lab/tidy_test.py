"""tidy.py and what system.py does with it: finding by content and use, a folder put in order, many names, zips, open with, layouts, the display.

    TERPPILOT_LAB=tidy python lab/aside.py lab/tidy_test.py      on the hidden desktop: practice files and windows only, stand-ins for his apps and screens
    ... lab/tidy_test.py big                                  the same questions to a practice disk of 120,000 files, with times
    python lab/tidy_test.py plan                              the real planner with the full prompt: which step does it take?
"""
from here import LAB, ROOT, SCRATCH
import hashlib, json, os, shutil, subprocess, sys, time, types, zipfile
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pc, reflex, system, tidy, undo
from system import u
ROOT, good, slow = Path(SCRATCH + "/tidy"), [], []
if "plan" in sys.argv:
    import importlib, inspect, re, host; from pilot import SYSTEM, DESK; from brain import ClaudeBrain, DEFAULT
    prompt = SYSTEM + DESK + "".join("\n\n" + inspect.cleandoc(getattr(importlib.import_module(n), k).PROMPT) for n, k in host.ADDONS.items()) + "\n\nWhich step fits:\n" + "\n".join("- " + x for _, x in host.FITS)
    view = 'Window: "Notes"\n[3] button "New note"\n[4] edit "Note"\nOpen windows:\n{"window": 1, "app": "Notes.exe", "title": "Notes", "current": true}\n{"window": 2, "app": "Discord.exe", "title": "#general - Discord"}\nSaved window layouts: streaming, work'
    files = view + "\nFound files: 1. IMG_2.jpg; 2. IMG_7.jpg; 3. IMG_9.jpg; and 40 more"
    asks = [("My downloads folder is a total mess, can you sort that out for me?", view, dict(act="tidy")), ("Tidy up my desktop but don't throw anything away", view, dict(act="tidy", bin=False)), ("Where's that document about the apartment lease I had open yesterday?", view, dict(act="find", when="yesterday")),
            ("Rename all of these to Rome trip with a number", files, '(?=.*"rename")(?=.*"all")(?=.*"Rome)'), ("Take the IMG underscore out of the names of all those files", files, dict(act="file", how="rename", swap=["IMG_", ""])), ("Open the first one in Photoshop", files, {"act": "file", "with": "Photoshop"}),
            ("Get everything into place for streaming, the windows I mean", view, dict(act="layout", name="streaming")), ("Remember where all my windows are, call it editing", view, dict(act="layout", name="editing", to="save")), ("Set this monitor to 144 hertz", view, dict(act="display")), ("Put those files back where they were before you cleaned up", view, dict(act="put back")),
            ("Sort my documents folder by client", view, None), ("Zip up my downloads folder", view, None)]
    b = ClaudeBrain(DEFAULT, prompt); b.ask("Warm up. Reply with the word ok only."); print("prompt", len(prompt.split()), "words; system's part", len(system.System.PROMPT.split()))
    for ask, now, want in asks:
        r = b.ask(f"Goal: {json.dumps(ask)}\n\n{now}"); steps = [json.loads(x) for x in r["text"].splitlines() if x.strip().startswith("{")]; mine = [s for s in steps if s["do"] == "sys"]
        good.append(not mine if want is None else bool(re.search(want, r["text"])) if isinstance(want, str) else len(mine) == 1 and all(mine[0].get(k) == v for k, v in want.items())); print("ok  " if good[-1] else "BAD ", f"{r['total']:5} ms ", ask, "->", " ".join(r["text"].split())[:260])
    b.close(); print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
def check(name, f, limit=None):
    s = time.perf_counter()
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    ms = 1000 * (time.perf_counter() - s); good.append(bool(ok))
    if limit and ms > limit: slow.append(name)
    print("PASS" if ok else "FAIL", f"{name:62}{ms:7.0f} ms", why, "" if ok or why else repr(ok)[:300]); return ok
def refuses(f, says=""):
    try: f()
    except pc.Trouble as e: return says in str(e) or print("   it said:", e)
    print("   it did not refuse")
class Host:                         # says what he said, and answers for him only here
    def __init__(s, data, hands=None):
        s.said, s.yes, s.asked, s.hands, s.data, s.terppilot = "", True, [], hands, Path(data), types.SimpleNamespace(past=undo.Past()); s.desktop = types.SimpleNamespace(only=set(), numbers={}, front=None, open=s.none); s.desktop.allowed = lambda p: p in s.desktop.only
    def none(s, name): raise RuntimeError("not installed")
    def approve(s, what, item=""): s.asked.append((what, item)); return s.yes
class Quiet:                        # no clipboard, no sound, no power
    past, now = [], ("nothing", 0)
    def __getattr__(s, n): return lambda *a: None
class Screen:
    HOW = system.Display.HOW
    def __init__(s): s.how, s.now, s.did = "extend", (3840, 2160, 60), []
    def joined(s): return s.how
    def join(s, how): s.how = how; return True
    def modes(s, h): return s.now, {(3840, 2160, 60), (3840, 2160, 120), (1920, 1080, 60), (1920, 1080, 144)}
    def set(s, h, m, keep=True): s.now, s.kept = m, m if keep else getattr(s, "kept", s.now); return True
    def name(s, h): return str(h)

shutil.rmtree(ROOT, True); D = ROOT / "home"; (ROOT / "data").mkdir(parents=True); [(D / x).mkdir(parents=True) for x in ("Downloads", "Documents", "Pictures", "Videos")]; OLD = time.time() - 90 * 86400
def put(path, data=b"x" * 100, age=3600):
    p = D / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data); os.utime(p, (time.time() - age,) * 2); return p
def aged(p, when):                  # a file made long ago; Windows keeps that apart from when it was changed
    import pywintypes, win32file
    h = win32file.CreateFile(str(p), 0x100, 7, None, 3, 0, None); t = pywintypes.Time(when); win32file.SetFileTime(h, t, t, t); h.close(); return p
def pdf(text):
    s = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode(); out, at = b"%PDF-1.4\n", []
    for i, o in enumerate((b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>", b"<</Length %d>>stream\n" % len(s) + s + b"\nendstream", b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"), 1): at.append(len(out)); out += b"%d 0 obj" % i + o + b"endobj\n"
    return out + b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(out)
def office(path, name, text):
    p = D / path; p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, "w") as z: z.writestr(name, f"<x>{text}</x>")
    return p
def tree(folder): return {str(p.relative_to(folder)): hashlib.md5(p.read_bytes()).hexdigest() if p.is_file() else "folder" for p in Path(folder).rglob("*")}
def link(name, to, when):           # what Windows leaves behind when he opens a file
    import pythoncom, page; from win32com.shell import shell; page.client()
    s = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, 1, shell.IID_IShellLink); s.SetPath(str(to)); p = ROOT / "recent" / (name + ".lnk"); p.parent.mkdir(exist_ok=True)
    s.QueryInterface(pythoncom.IID_IPersistFile).Save(str(p), 0); os.utime(p, (when, when))
PLACES = lambda: {n: [D / n.capitalize()] for n in ("downloads", "documents", "pictures", "videos")}
def make(places=None, **k): s = system.System(H, Quiet(), Quiet(), Quiet(), places or PLACES(), wait=0, display=Screen(), used=ROOT / "recent", **k); [e.wait(20) for e in s.files.ready.values()]; return s
do = lambda act, **a: S.serve(dict(a, do="sys", act=act), None)
def back(step):                     # what "undo that" does with it
    if step.get("book"): return S.serve(dict(do="sys", act="put back", book=step["book"]), None)
    d = H.terppilot.past.done[-1]; H.terppilot.past.drop(d); return d.back() or None     # or what he moved himself since, and so stays
def quick(said): return S.quick(reflex.plain(said), None)
def sweep():                        # takes the test's own files out of his Recycle Bin again, and only those
    for path, note in system.bin_notes("U:", 5000).items():
        if path.startswith(str(ROOT).casefold() + "\\"): note.with_name("$R" + note.name[2:]).unlink(True); note.unlink(True)

if "big" in sys.argv:
    t = time.perf_counter(); n = 0
    for a in range(60):
        for b in range(20):
            (d := D / f"Documents/area {a}/part {b}").mkdir(parents=True)
            for i in range(100): (d / f"note {a}-{b}-{i}.txt").touch(); n += 1
    put("Documents/area 59/part 19/zebra plan.txt", "stripes and hooves"); put("Documents/deep tale.txt", "about a walrus"); print(f"     {n} files made in {time.perf_counter() - t:.0f} s")
    H = Host(ROOT / "data"); S = system.System(H, Quiet(), Quiet(), Quiet(), PLACES(), wait=0, display=Screen(), used=ROOT / "recent"); t = time.perf_counter()
    try:
        check("a name, while the first look round is still going", lambda: "zebra" in do("find", words="zebra"))
        [e.wait(90) for e in S.files.ready.values()]; print(f"     the first look round took {time.perf_counter() - t:.1f} s; known: {sum(map(len, S.files.dirs.values()))}, folders left: {sum(map(len, S.files.rest.values()))}")
        for i in range(4):
            if check("a name far down, again", lambda: "zebra" in do("find", words="zebra")): break
        check("and once more", lambda: "zebra" in do("find", words="zebra"), 1000); check("what is in a file, among all of them", lambda: "deep tale" in do("find", words="walrus"), 3000)
        check("a folder that is in none of the usual ones", lambda: (S.files.places.clear(), "zebra" in do("find", words="zebra", **{"in": str(D / "Documents/area 59")}))[1], 1600)
    finally: S.close(); shutil.rmtree(D, True)
    print(f"{sum(good)}/{len(good)}", "over the limit: " + ", ".join(slow) if slow else ""); sys.stdout.flush(); os._exit(0 if all(good) else 1)

# ---- finding --------------------------------------------------------------------
put("Documents/scan0042.pdf", pdf("Rental agreement for the blue house, ending in March")); office("Documents/Untitled 3.docx", "word/document.xml", "<w:t>Seating plan for the wed</w:t><w:t>ding dinner</w:t>"); put("Documents/todo.txt", "buy eggs\nGrüße an Jörg")
office("Documents/numbers.xlsx", "xl/sharedStrings.xml", "<si><t>Marathon training</t></si>"); put("Documents/wedding invoice.txt", "nothing here"); put("Documents/broken.pdf", b"%PDF-1.4 rubbish"); put("Documents/broken.docx", b"PK rubbish"); put("Documents/page.html", "<style>p{color:walnut}</style><p>Sourdough &amp; butter</p>")
far = ROOT / "elsewhere/engine sketch.txt"; far.parent.mkdir(); far.write_text("pistons"); aged(far, OLD); link("engine sketch.txt", far, time.time() - 86400); aged(put("Documents/tax letter.txt", "tax office"), OLD); link("tax letter.txt", D / "Documents/tax letter.txt", time.time() - 600); link("gone.txt", ROOT / "gone.txt", time.time())
H = Host(ROOT / "data"); S = make()
check("a PDF, by what is in it", lambda: "scan0042.pdf" in do("find", words="rental agreement") and "(By what is in it.)" in do("find", words="rental agreement") and len(S.found) == 1, 400)
check("a Word file, a word in two pieces", lambda: "Untitled 3" in do("find", words="seating plan", kind="document"), 200)
check("a spreadsheet, and a page without its style sheet", lambda: "numbers.xlsx" in do("find", words="marathon") and "page.html" in do("find", words="sourdough butter") and refuses(lambda: do("find", words="walnut")), 200)
check("words with accents", lambda: "todo.txt" in do("find", words="Grüße Jörg"), 100)
check("a fitting name is enough", lambda: do("find", words="wedding") and [os.path.basename(p) for p in S.found] == ["wedding invoice.txt"], 60)
H.said = "find the document about the wedding"; check("but \"about\" looks into the files as well, the name still first", lambda: do("find", words="wedding") and [os.path.basename(p) for p in S.found] == ["wedding invoice.txt", "Untitled 3.docx"], 100)
H.said = "find the wedding file what do you think about the weather"; check("an \"about\" from earlier talk does not count", lambda: do("find", words="wedding") and len(S.found) == 1); H.said = ""
check("a word that is in no file", lambda: refuses(lambda: do("find", words="hippopotamus"), "found no"))
check("a guess is told, not opened", lambda: "Not all" in do("find", words="wedding invoice zeppelin", open=True)); check("most of the words are in the name", lambda: "Not all of your words" in do("find", words="wedding invoice zeppelin"))
check("what he opened today, though it is old", lambda: "tax letter" in do("find", words="tax", when="last hour") and refuses(lambda: do("find", words="numbers tax", when="last month")), 60)
check("and one he opened that lies somewhere else", lambda: do("find", words="engine", when="last 3 days") and S.found == [str(far)], 60)
asked = []; S.files.ask = lambda sql: asked.append(sql) or [str(D / "Documents/todo.txt"), str(D / "not there.txt")]
check("the Windows index is asked first (stand-in), and what is gone is left out", lambda: do("find", words="o'eggs; DROP", kind="document", **{"in": "documents"}) and S.found == [str(D / "Documents/todo.txt")] and "DROP" not in asked[0] and "o'" not in asked[0] and f"SCOPE='file:{D.drive}/" in asked[0] and '"eggs*"' in asked[0] and "'.docx'" in asked[0]); print("    ", asked[0][:330])
S.files.ask = lambda sql: [str(D / "Documents/todo.txt")]; check("a file that only mentions it does not come along when a name fits", lambda: do("find", words="invoice") and [os.path.basename(p) for p in S.found] == ["wedding invoice.txt"])
S.files.ask = lambda sql: 1 / 0; check("an index that breaks is not missed", lambda: "todo.txt" in do("find", words="eggs"), 100); S.files.ask = None

# ---- a folder put in order ------------------------------------------------------
def mess():
    shutil.rmtree(D / "Downloads", True); jpg = os.urandom(5000)
    for n in ("beach.jpg", "cat.png", "clip.mp4", "song.mp3", "report.pdf", "sheet.xlsx", "thing.xyz", "app portable.exe"): put("Downloads/" + n, os.urandom(300))
    put("Downloads/holiday.jpg", jpg); put("Downloads/holiday (1).jpg", jpg); put("Downloads/letter.txt", "one"); put("Downloads/letter (1).txt", "two"); aged(put("Downloads/Zoom Setup.exe"), OLD); put("Downloads/new installer.exe")
    put("Downloads/film.mkv.crdownload"); put("Downloads/site.url"); put("Downloads/images/old.jpg"); put("Downloads/mine/keep.txt", "his own folder"); put("Downloads/images/cat.png", "another cat")
    with zipfile.ZipFile(D / "Downloads/pack.zip", "w") as z: z.writestr("a.txt", "aaa"); z.writestr("pack/b.txt", "bb")
    os.utime(D / "Downloads/pack.zip", (time.time() - 7000,) * 2); put("Downloads/pack/a.txt", "aaa"); put("Downloads/pack/b.txt", "bb"); put("Downloads/half.zip", (D / "Downloads/pack.zip").read_bytes()); put("Downloads/half/a.txt", "aaa")
    for p in (D / "Downloads").iterdir():
        if p.is_file(): aged(p, OLD if "Zoom" in p.name else time.time() - 7000)
mess(); before = tree(D / "Downloads"); time.sleep(.2)
check("\"clean up my downloads\" needs no model", lambda: quick("Clean up my downloads.") == dict(do="sys", act="tidy", **{"in": "downloads"}) and quick("can you organize my downloads folder by month please") == dict(do="sys", act="tidy", by="month", **{"in": "downloads"}) and quick("clean up this paragraph") is None and quick("sort my downloads by project") is None)
H.yes = False; check("the plan comes first, and no leaves every file where it is", lambda: refuses(lambda: do("tidy", **{"in": "downloads"}), "said no") and tree(D / "Downloads") == before and len(H.asked) == 1); print("    ", *H.asked[-1], sep="\n       ")
H.yes, step = True, dict(do="sys", act="tidy", **{"in": "downloads"}); out = []; check("yes: sorted", lambda: out.append(S.serve(step, None)) is None and step["book"] == 1, 1500); print("    ", *out)
now = tree(D / "Downloads"); has = lambda *x: all(y in now for y in x) or print("   missing", [y for y in x if y not in now], sorted(now))
check("everything by kind, in the folder that was there", lambda: has("images\\beach.jpg", "images\\cat (2).png", "images\\cat.png", "Videos\\clip.mp4", "Music\\song.mp3", "Documents\\report.pdf", "Documents\\sheet.xlsx", "Documents\\letter.txt", "Documents\\letter (1).txt", "Other\\thing.xyz", "Programs\\app portable.exe", "Programs\\new installer.exe", "Zips\\half.zip"))
check("into the bin: the second copy, the old installer, the unpacked zip", lambda: all(system.binned(str(D / "Downloads" / n)) for n in ("holiday (1).jpg", "Zoom Setup.exe", "pack.zip")) and "images\\holiday.jpg" in now)
check("his own folders and a running download are as they were", lambda: has("mine\\keep.txt", "film.mkv.crdownload", "site.url", "pack\\a.txt") and len(now) + 3 == len(before) + 6)      # 3 in the bin, 6 new folders
check("a second time there is nothing to do, and nothing to undo", lambda: (lambda s: "tidy already" in S.serve(s, None) and not s.get("book"))(dict(do="sys", act="tidy", **{"in": "downloads"})))
check("undo: every file back, the bin too, the new folders gone", lambda: "Put back" in back(step) and tree(D / "Downloads") == before, 1500); check("and only once", lambda: refuses(lambda: back(step)))
S.close(); S = make(); do("tidy", **{"in": "downloads", "bin": False}); check("without the bin", lambda: "Recycle" not in H.asked[-1][0] and "Zoom Setup.exe" in {p.name for p in (D / "Downloads/Programs").iterdir()})
S.close(); S = make(); check("put back after a restart, in his words", lambda: quick("put the old names back") is quick("undo the renaming") is None and quick("put my downloads back how they were") == quick("undo the cleanup") == quick("put everything back") == dict(do="sys", act="put back") and do("put back") and tree(D / "Downloads") == before)
def edited_during_approval():
    step = dict(do="sys", act="tidy", **{"in": "downloads"})
    def edit(*args):
        put("Downloads/pack/a.txt", "new")
        put("Downloads/holiday.jpg", "changed")
        return True
    S.host.approve = edit
    try: answer = S.serve(step, None)
    finally: del S.host.approve
    kept = all((D / "Downloads" / name).exists() for name in ("pack.zip", "holiday (1).jpg"))
    original = D / "Downloads/holiday.jpg"
    kept = kept and original.is_file() and original.read_text() == "changed" and not (D / "Downloads/images/holiday.jpg").exists()
    back(step)
    mess()
    return kept and "3 files stayed" in answer
check("an edit during approval keeps the original photo, its duplicate and the changed extraction's zip", edited_during_approval)
def swapped_during_tidy():
    folder = D / "batch"
    first, directory, taken, last = [aged(put("batch/" + n + ".txt", "old"), OLD) for n in "abcd"]
    target = folder / "Documents"
    step = dict(do="sys", act="tidy", bin=False, **{"in": str(folder)})
    def edit(*args):
        directory.unlink()
        put("batch/b.txt/keep.txt", "mine")
        put("batch/Documents/c.txt", "taken")
        return True
    real = os.rename
    def rename(a, b):
        real(a, b)
        if Path(a) == first:                    # after approval and the recovery plan, before d's turn
            replacement = put("batch/new.txt", "new")
            os.utime(replacement, ns=(last.stat().st_mtime_ns,) * 2)
            os.replace(replacement, last)       # same size and timestamp, different file
    S.host.approve, os.rename = edit, rename
    try: answer = S.serve(step, None)
    finally:
        os.rename = real
        del S.host.approve
    def stayed():
        return ((directory / "keep.txt").read_text() == "mine" and last.read_text() == "new" and taken.read_text() == "old"
                and (target / taken.name).read_text() == "taken" and not (target / directory.name).exists() and not (target / last.name).exists())
    good = "1 file sorted" in answer and "3 files stayed" in answer and not first.exists() and (target / first.name).read_text() == "old" and stayed()
    return "Put back 1" in back(step) and good and first.read_text() == "old" and stayed()
check("only the unchanged file moves and undoes, leaving a directory, a taken name and a mid-sort replacement alone", swapped_during_tidy)
def only_move_changed():
    source = aged(put("single/a.txt", "old"), OLD)
    step = dict(do="sys", act="tidy", bin=False, **{"in": str(source.parent)})
    S.host.approve = lambda *args: bool(put("single/a.txt", "edited"))
    try: stopped = refuses(lambda: S.serve(step, None), "changed")
    finally: del S.host.approve
    return stopped and "book" not in step and source.read_text() == "edited" and not (source.parent / "Documents").exists()
check("when the only move is stale, no new folder or undo is left behind", only_move_changed)
f = open(D / "Downloads/report.pdf", "rb"); step = dict(do="sys", act="tidy", **{"in": "downloads"}); check("a file that is open elsewhere stays, and is told", lambda: "1 file stayed" in S.serve(step, None) and (D / "Downloads/report.pdf").exists()); f.close()
put("Downloads/beach.jpg", "a new one"); check("undo never writes over a new file", lambda: "but not beach.jpg" in back(step) and (D / "Downloads/beach.jpg").read_text() == "a new one" and (D / "Downloads/images/beach.jpg").exists())
mess(); real, S.host.approve = os.rename, lambda *a: True; n = []; os.rename = lambda a, b: (n.append(a), len(n) == 4 and S.stop(), real(a, b))[2]; step = dict(do="sys", act="tidy", **{"in": "downloads"})
check("stop halfway", lambda: S.serve(step, None).startswith("Stopped") and len(n) == 4); os.rename = real; del S.host.approve; check("and what was moved goes back", lambda: "Put back 4" in back(step) and {p.name for p in (D / "Downloads").iterdir()} == {k for k in before if "\\" not in k})
check("by month", lambda: (do("tidy", by="month", **{"in": "downloads"}), (D / "Downloads" / time.strftime("%Y-%m", time.localtime(OLD)) / "Zoom Setup.exe").exists() or system.binned(str(D / "Downloads/Zoom Setup.exe")))[1])
mess(); was = tree(D / "Downloads"); n = []; os.rename = lambda a, b: (n.append(a), len(n) == 4 and (shutil.copy(ROOT / "data/system.json", ROOT / "then.json"), S.stop()), real(a, b))[2]; do("tidy", **{"in": "downloads"}); os.rename = real; shutil.copy(ROOT / "then.json", ROOT / "data/system.json"); S.close(); S = make()
check("the PC goes off halfway: put back knows what was under way", lambda: "Put back 4" in do("put back") and tree(D / "Downloads") == was and refuses(lambda: S.serve(dict(do="sys", act="put back", book=99), None), "nothing of mine"))
do("tidy", **{"in": "downloads"}); put("Documents/loose.txt", "1"); time.sleep(.2); do("find", words="loose"); H.said = "move it"; do("file", to="pictures", how="move"); H.said = ""; check("\"undo the cleanup\" means the cleanup, not the move after it", lambda: S.serve(quick("undo the cleanup"), None) and tree(D / "Downloads") == was and (D / "Pictures/loose.txt").exists() and quick("put my documents back") is None)
do("put back"); put("Downloads/package.json", "{}"); check("a package.json among his downloads makes them no project", lambda: tidy.off_limits(D / "Downloads") and "sorted" in do("tidy", **{"in": "downloads"})); do("put back")
(D / "Documents/code/.git").mkdir(parents=True); (D / "Documents/code/src").mkdir(); check("nor a folder inside a project", lambda: refuses(lambda: do("tidy", **{"in": str(D / "Documents/code/src")}), "project")); check("not a project, a drive, Windows or his whole home", lambda: refuses(lambda: do("tidy", **{"in": str(D / "Documents/code")}), "project") and all(tidy.off_limits(x) for x in ("U:/", "C:/Windows", "C:/Program Files", Path.home())))
shutil.rmtree(D / "Downloads"); (D / "Downloads").mkdir(); [aged(put(f"Downloads/{i}.{e}", str(i)), OLD) for i in range(500) for e in ("jpg", "pdf", "txt", "zip")]; step = dict(do="sys", act="tidy", **{"in": "downloads"})
check("2,000 files", lambda: "2000 files sorted" in S.serve(step, None), 3000); check("and back", lambda: "2000" in back(step), 5000); shutil.rmtree(D / "Downloads"); (D / "Downloads").mkdir()

# ---- names, moves, the bin ------------------------------------------------------
for i, n in enumerate(("IMG_7.jpg", "IMG_2.jpg", "IMG_9.jpg")): aged(put("Pictures/" + n, n), OLD + i * 86400)
time.sleep(.2); names = lambda: sorted(p.name for p in (D / "Pictures").iterdir()); do("find", kind="picture"); H.asked = []; H.said = "rename them all to trip"
step = dict(do="sys", act="file", n="all", how="rename", to="Trip {nn}"); check("many names, by when they were made, asked with an example", lambda: S.serve(step, None) and names() == ["Trip 01.jpg", "Trip 02.jpg", "Trip 03.jpg"] and (D / "Pictures/Trip 01.jpg").read_text() == "IMG_7.jpg" and "becomes" in H.asked[0][1] and S.found[0].count("Trip"), 300)
check("undo gives the old names", lambda: back(step) and names() == ["IMG_2.jpg", "IMG_7.jpg", "IMG_9.jpg"])
do("find", kind="picture"); step = dict(do="sys", act="file", n="all", how="rename", to="IMG_{n}"); S.serve(step, None); do("find", kind="picture"); [os.utime(p, (OLD - int(p.stem[4:]) * 86400,) * 2) for p in (D / "Pictures").iterdir()]; mid = {p.name: p.read_text() for p in (D / "Pictures").iterdir()}; again = dict(step)
check("the first becomes the last and the last the first, and undo turns them round again", lambda: S.serve(again, None) and {p.name: p.read_text() for p in (D / "Pictures").iterdir()} != mid and "Put back 2" in back(again) and {p.name: p.read_text() for p in (D / "Pictures").iterdir()} == mid and back(step)); [aged(D / "Pictures" / n, OLD + i * 86400) for i, n in enumerate(("IMG_7.jpg", "IMG_2.jpg", "IMG_9.jpg"))]
do("find", kind="picture"); step = dict(do="sys", act="file", n="all", how="rename", swap=["IMG_", "Rome "]); check("one part of the names", lambda: S.serve(step, None) and names() == ["Rome 2.jpg", "Rome 7.jpg", "Rome 9.jpg"]); do("find", kind="picture")
check("the day, and a name that does not count up", lambda: do("file", n="all", how="rename", to="{date} {name}") and names()[0].startswith(time.strftime("%Y-%m-%d", time.localtime(OLD))) and do("put back"))
was = names(); do("find", kind="picture"); check("two with the same name: nothing at all happens", lambda: refuses(lambda: do("file", n="all", how="rename", swap=["2", "7"]), "already is") and names() == was)
H.yes = False; check("no means no", lambda: refuses(lambda: do("file", n="all", how="rename", to="X {n}")) and names() == was); H.yes = True
for i in range(20): put(f"Pictures/more/shot {i}.png", str(i))
time.sleep(.2); H.said, H.asked = "move all of them to my documents", []; do("find", words="shot", kind="picture"); check("20 found, 8 are named, all of them count", lambda: len(S.found) == 8 and "and 12 more" in S.around())
step = dict(do="sys", act="file", n="all", how="move", to="documents/shots"); check("more than he has seen: asked, though he said move", lambda: S.serve(step, None) is None and H.asked[0][0].startswith("Move 20") and len(list((D / "Documents/shots").iterdir())) == 20); check("undo the move", lambda: "20" in back(step) and not (D / "Documents/shots").exists() and len(list((D / "Pictures/more").iterdir())) == 20)
do("find", words="shot", kind="picture"); real, n = S.carry, []; S.carry = lambda *a: (real(*a), n.append(1), len(n) == 3 and S.stop()); step = dict(do="sys", act="file", n="all", how="move", to="documents/shots"); check("stop in the middle of a move, and put back what had moved", lambda: refuses(lambda: S.serve(step, None), "stopped. 3 of 20") and len(list((D / "Documents/shots").iterdir())) == 3); S.carry = real; check("put back", lambda: "Put back 3" in do("put back") and len(list((D / "Pictures/more").iterdir())) == 20)
do("find", words="shot", kind="picture"); H.yes, H.said = False, "copy all of them"; check("20 copies are asked about as well", lambda: refuses(lambda: do("file", n="all", how="copy", to="documents/shots"), "said no") and H.asked[-1][0].startswith("Copy 20") and not (D / "Documents/shots").exists()); H.yes = True
do("find", words="shot 3", kind="picture"); step = dict(do="sys", act="file", n=1, how="delete"); check("delete, and undo brings it back", lambda: S.serve(step, None) is None and not (D / "Pictures/more/shot 3.png").exists() and back(step) == "Put back 1 file." and (D / "Pictures/more/shot 3.png").read_text() == "3", 1500)
put("Documents/shot 3.png", "was here"); do("find", words="shot 3", kind="picture", **{"in": "pictures"}); step = dict(do="sys", act="file", n=1, how="move", to="documents"); check("undo of a move that replaced something brings both back", lambda: S.serve(step, None) is None and (D / "Documents/shot 3.png").read_text() == "3" and back(step) and (D / "Documents/shot 3.png").read_text() == "was here" and (D / "Pictures/more/shot 3.png").exists())
check("open and copy leave nothing to undo", lambda: (lambda n: do("find", words="todo") is None or H.terppilot.past.count == n)(H.terppilot.past.count))

# ---- zips -----------------------------------------------------------------------
def zipped(name, files):
    with zipfile.ZipFile(D / "Documents" / name, "w") as z: [z.writestr(*f) for f in files]
    time.sleep(.15); do("find", words=Path(name).stem, kind="zip")
zipped("trip.zip", [("a.txt", "a"), ("sub/b.txt", "b")]); check("unpack beside it", lambda: do("file", how="unzip") == "Unpacked 2 files into trip." and (D / "Documents/trip/sub/b.txt").read_text() == "b" and S.found == [str(D / "Documents/trip")], 300)
zipped("net.zip", [("tool.exe", "x"), ("sub/read me.txt", "y")]); (D / "Documents/net.zip:Zone.Identifier").write_text("[ZoneTransfer]\nZoneId=3\n"); check("one from the internet: all that comes out of it has Windows' mark for that, too", lambda: do("file", how="unzip") and [(D / f"Documents/net/{n}:Zone.Identifier").read_text() for n in ("tool.exe", "sub/read me.txt")] == ["[ZoneTransfer]\nZoneId=3\n"] * 2 and not os.path.exists(D / "Documents/trip/a.txt:Zone.Identifier"))
name = "n" * (252 - len(str(D / "Documents/far")) - 1); zipped("far.zip", [(name, "x")]); (D / "Documents/far.zip:Zone.Identifier").write_text("[ZoneTransfer]\nZoneId=3\n"); check("one whose file only just fits: it is unpacked, and has the mark", lambda: do("file", how="unzip") and open("\\\\?\\" + str(D / "Documents/far" / name) + ":Zone.Identifier").read() == "[ZoneTransfer]\nZoneId=3\n")
zipped("trip.zip", [("a.txt", "new")]); check("a folder that is there is not touched", lambda: "trip (2)" in do("file", how="unzip") and (D / "Documents/trip/a.txt").read_text() == "a")
zipped("own.zip", [("own/x.txt", "x")]); check("one that brings its own folder", lambda: do("file", how="unzip") and (D / "Documents/own/x.txt").exists() and not (D / "Documents/own/own").exists())
zipped("evil.zip", [("ok.txt", "x"), ("../../out.txt", "x")]); check("one that wants out of its folder is left packed", lambda: refuses(lambda: do("file", how="unzip"), "somewhere else") and not (D / "Documents/evil").exists() and not (D / "out.txt").exists())
put("Documents/bad.zip", b"PK\3\4" + b"x" * 90); time.sleep(.15); do("find", words="bad", kind="zip"); check("a damaged one", lambda: refuses(lambda: do("file", how="unzip")) and not (D / "Documents/bad").exists())
zipped("list.zip", [("a.txt", "a"), ("b.txt", "b")]); whole = (D / "Documents/list.zip").read_bytes(); at = whole.index(b"PK\1\2"); put("Documents/list.zip", whole[:at] + b"XX" + whole[at + 2:]); check("one whose list of what is in it is damaged, while its end is whole", lambda: refuses(lambda: do("file", how="unzip"), "damaged") and not (D / "Documents/list").exists())

# ---- open with ------------------------------------------------------------------
offered = tidy.openers(str(D / "Documents/todo.txt")); print("     Windows offers", len(offered), "apps for a text file")
check("Windows says which apps can open it", lambda: len(offered) >= 1 and all(n for n, _ in offered), 100); do("find", words="todo", kind="document"); check("an app that cannot is said", lambda: refuses(lambda: do("file", how="open", **{"with": "Microwave"}), offered[0][0]))
import ctypes, pythoncom; held = tidy.parcel(str(D / "Documents/todo.txt")); check("the file is handed over as Windows does it", lambda: str(D / "Documents/todo.txt").encode("utf-16-le") in pythoncom.ObjectFromAddress(ctypes.cast(held, ctypes.c_void_p).value, pythoncom.IID_IDataObject).GetData((15, None, 1, -1, 1)).data)
went, real = [], tidy.openers; tidy.openers = lambda p: [("Paint", lambda: went.append("paint")), ("Visual Studio Code", lambda: went.append("code"))]; system.until, wait = lambda t, *a: False, system.until
check("a name in another alphabet is not just any app", lambda: refuses(lambda: do("file", how="open", **{"with": "Блокнот"}), "does not offer") and not went); check("open with (stand-in app)", lambda: do("file", how="open", **{"with": "paint"}) and do("file", how="open", **{"with": "VS Code"}) and went == ["paint", "code"]); H.yes = False; put("Documents/run me.ps1", "exit"); time.sleep(.15); do("find", words="run me", kind="ps1"); check("a script still asks first", lambda: refuses(lambda: do("file", how="open", **{"with": "paint"}), "said no") and len(went) == 2)
H.yes, tidy.openers, system.until = True, real, wait

# ---- the display: a stand-in, and the real one only asked ------------------------
s = S.display; step = dict(do="sys", act="display", to="1080p"); check("a size, and back", lambda: S.serve(step, None) is None and s.now == (1920, 1080, 60) and back(step) is None and s.now == (3840, 2160, 60))
H.yes, s.kept = False, s.now; step = dict(do="sys", act="display", to="1080p"); check("without a yes the screen goes back by itself", lambda: refuses(lambda: S.serve(step, None), "as it was") and s.now == s.kept == (3840, 2160, 60) and refuses(lambda: do("display", to="second only")) and s.how == "extend"); H.yes = True
check("a speed", lambda: do("display", to="120 Hz") is None and s.now == (3840, 2160, 120)); check("what it cannot do", lambda: refuses(lambda: do("display", to="144 hz"), "60 and 120") and refuses(lambda: do("display", to="1234x777"), "1920 by 1080") and refuses(lambda: do("display", to="purple")))
step = dict(do="sys", act="display", to="duplicate"); check("duplicate, and back", lambda: S.serve(step, None) is None and s.how == "duplicate" and back(step) is None and s.how == "extend" and "already" in do("display", to="extend"))
R = system.Display(); main = next(x for x in pc.screens() if x[3])[0]; check("the real screen, only read", lambda: (lambda n, every: n in every and len(every) > 3)(*R.modes(main)) and R.joined() in R.HOW, 500)
S.sound = types.SimpleNamespace(now="a", all=lambda flow=0: [(i, n, i == S.sound.now) for i, n in ((("a", "Microphone (Blue Yeti)"), ("b", "Headset (Arctis)")) if flow else (("x", "Speakers"),))], use=lambda i: setattr(S.sound, "now", i)); check("which microphone", lambda: do("mic", to="Arctis mic") is None and S.sound.now == "b" and refuses(lambda: do("mic", to="toaster"), "Blue Yeti"))

# ---- layouts, with real windows --------------------------------------------------
FORMS = r'''Add-Type -AssemblyName System.Windows.Forms; Add-Type 'using System.Runtime.InteropServices; public class A { [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(System.IntPtr v); }'; [void][A]::SetProcessDpiAwarenessContext([IntPtr](-4))
$i = 0; foreach ($t in $args) { $f = New-Object Windows.Forms.Form; $f.Text = $t; $f.StartPosition = 'Manual'; $f.SetBounds(200 + 150 * $i, 150 + 90 * $i, 900, 600); $f.Show(); $i++ }; [Windows.Forms.Application]::Run()'''
(ROOT / "forms.ps1").write_text(FORMS, "utf-8"); kids = []
def forms(*titles): p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "forms.ps1"), *titles], creationflags=0x08000000); kids.append(p); H.desktop.only.add(p.pid); return p
from hands import Hands
H.hands = hands = Hands("tidylab"); W = lambda n: next((x[0] for x in S.windows() if x[3].startswith(n)), None); near = lambda a, b: all(abs(x - y) < 5 for x, y in zip(a, b)) or print("   at", a, "not", b)
try:
    one, two = forms("Chat window", "Studio view", "Notes page"), None; system.until(lambda: len(S.windows()) >= 3, 25, .1); time.sleep(.5); at = pc.screens(); print("    ", len(at), "screens")
    A, B, C = map(W, ("Chat", "Studio", "Notes")); do("snap", app="Chat window", to="left third"); do("snap", app="Studio view", to="right two thirds", **(dict(screen="other") if len(at) > 1 else {})); pc.frame("maximize", C); time.sleep(.3)
    if len(at) > 1: pc.shift(C, "main"); time.sleep(.3)
    system.lift(B); system.lift(A); time.sleep(.3); home = {h: (system.rect(h, True), bool(u.IsZoomed(h)), pc.screen_of(h)) for h in (A, B, C)}; order = [x[0] for x in S.windows()]
    check("\"save this layout as my streaming setup\"", lambda: quick("this is my streaming setup") is None and quick("Save this layout as my streaming setup") == quick("save this as my streaming setup") == dict(do="sys", act="layout", name="streaming", to="save") and "Saved streaming" in do("layout", name="streaming", to="save"), 200)
    do("snap", app="Chat window", to="centre"); do("snap", app="Notes page", to="bottom right"); u.ShowWindowAsync(B, 7); time.sleep(.4); messy = system.rect(A, True), system.rect(C, True)
    step = dict(do="sys", act="layout", name="streaming", to="use"); same = lambda: all((near(system.rect(h, True), r) or z) and bool(u.IsZoomed(h)) == z and pc.screen_of(h) == s for h, (r, z, s) in home.items())
    check("\"my streaming setup\" puts all of it back, on every screen", lambda: quick("my streaming setup") == quick("switch to the streaming layout") == step and S.serve(dict(step), None) is None and same(), 1500); check("the front one in front, the lowest lowest", lambda: [x[0] for x in S.windows()] == order or print("   order", [x[3] for x in S.windows()], "was", order, dict(zip("ABC", (A, B, C)))))
    check("undo: as it was before", lambda: back(step) is None and u.IsIconic(B) and not u.IsZoomed(C) and near(system.rect(C, True), messy[1]) and near(system.rect(A, True), messy[0]), 1500)
    check("it is still known after a restart", lambda: json.loads((ROOT / "data/system.json").read_text("utf-8"))["layouts"]["streaming"][0]["screen"] and "Saved window layouts: streaming" in S.around()); check("words that name no layout are left alone", lambda: quick("my gaming setup") is None and quick("open windows settings")["act"] == "settings" and quick("streaming") is None)
    rows = S.kept["layouts"]["streaming"]; keep = json.dumps(rows); [r.update(screen=[9999, 0, 19999, 1000], n=7) for r in rows if not r["main"]]; check("a screen that is unplugged: onto the main one", lambda: do("layout", name="my streaming setup") is None and pc.screen_of(B) == next(s[0] for s in at if s[3]), 1500); S.kept["layouts"]["streaming"] = json.loads(keep)
    one.kill(); system.until(lambda: not S.windows(), 5); opened = []
    def start(name): opened.append(name); forms("Notes page", "Studio view", "Chat window"); system.until(lambda: len(S.windows()) >= 3, 25, .1)
    H.desktop.open = start; check("apps that are closed are opened first", lambda: do("layout", name="streaming") is None and opened == ["Powershell"] and near(system.rect(W("Chat"), True), home[A][0]) and u.IsZoomed(W("Notes")) and pc.screen_of(W("Studio")) == home[B][2])
    kids[-1].kill(); system.until(lambda: not S.windows(), 5); H.desktop.open = H.none; check("one that cannot be opened is said", lambda: refuses(lambda: do("layout", name="streaming"), "could not open Powershell")); forms("Chat window"); system.until(lambda: W("Chat"), 20, .1); time.sleep(.3)
    check("and with some of them", lambda: "without Powershell" in do("layout", name="streaming")); H.yes = False; check("replacing or forgetting one asks", lambda: refuses(lambda: do("layout", name="streaming", to="save")) and refuses(lambda: do("layout", name="streaming", to="forget")) and len(S.kept["layouts"]["streaming"]) == 3); H.yes = True; check("forget it", lambda: do("layout", name="streaming", to="forget") is None and refuses(lambda: do("layout", name="streaming"), "no layout"))
finally:
    S.close(); [p.kill() for p in kids]; hands.close(); sweep()
print(f"{sum(good)}/{len(good)}", "over the limit: " + ", ".join(slow) if slow else ""); sys.stdout.flush(); os._exit(0 if all(good) else 1)
