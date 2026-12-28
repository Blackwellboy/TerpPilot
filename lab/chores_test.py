"""chores.py, and what system.py and tidy.py do with photos: smaller, JPG, one PDF, by month, "last summer", the Recycle Bin, Bluetooth and Wi-Fi.

    python lab/chores_test.py        practice pictures in a temp folder, stand-ins for the bin and the radios. No window, no model

The real bin is never emptied and no real radio is switched: chores.py itself refuses that while TERPPILOT_LAB is set, and it is set here.
"""
import asyncio, hashlib, json, os, shutil, struct, sys, tempfile, time, types
from datetime import datetime as day
from pathlib import Path
os.environ.setdefault("TERPPILOT_LAB", "chores")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw
import chores, host, pilot, pc, reflex, system, tidy, undo
ROOT = Path(tempfile.mkdtemp(prefix="chores-")); D, failed = ROOT / "home", []; P = D / "Pictures"


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)
def refuses(f, says=""):
    try: f()
    except (pc.Trouble, pilot.No) as e: return says in str(e) or print("   it said:", e)
class Bin:
    def __init__(s): s.n, s.bytes, s.emptied, s.keeps = 0, 0, 0, 0
    def look(s): return s.n, s.bytes
    def empty(s): s.emptied += 1; s.n = s.keeps
class Radios:
    def __init__(s): s.now, s.stuck = {3: "off", 1: "on"}, False
    def look(s, kind): return s.now.get(kind)
    def switch(s, kind, on): s.stuck or s.now.update({kind: "on" if on else "off"})
class Host(host.Host):
    def __init__(s, data): s.data, s.addons, s.said_, s.yes, s.cards, s.meanwhile, s.failed = Path(data), {}, "", True, [], None, {}; s.terppilot_ = types.SimpleNamespace(past=undo.Past(), report=""); s.log = lambda *a, **k: None; s.desktop = types.SimpleNamespace(only=set())
    terppilot, said, order = property(lambda s: s.terppilot_), property(lambda s: s.said_), property(lambda s: s.said_)
    def approve(s, what, item="", who="", many=()): s.cards.append((what, item)); s.meanwhile and s.meanwhile(); return s.yes
class Quiet:
    past, now = [], ("nothing", 0)
    def __getattr__(s, n): return lambda *a: None
class Media:                        # what is marked in the folder window in front
    DO, PROMPT = set(), ""
    def __init__(s): s.at = [], None
    def marked(s, window): return s.at
    def quick(s, *a): return None
def win(title="Pictures", app="explorer.exe"): return types.SimpleNamespace(app=app, title=title, at=dict(window_id=1))
def picture(path, size=(400, 300), when=None, turn=1, age=0):
    """Red at the top left, so that it can be seen which way up it is."""
    p = D / path; p.parent.mkdir(parents=True, exist_ok=True); im = Image.new("RGB", size, "white"); ImageDraw.Draw(im).rectangle((0, 0, size[0] // 4, size[1] // 4), fill="red"); notes = Image.Exif()
    if turn > 1: notes[0x112] = turn
    if when: notes.get_ifd(0x8769)[0x9003] = when
    im.save(p, exif=notes); t = time.time() - age; os.utime(p, (t, t)); return p
def seen(p):
    with Image.open(p) as im: im.load(); return im
def tree(): return {str(p.relative_to(D)): hashlib.md5(p.read_bytes()).hexdigest() for p in D.rglob("*") if p.is_file()}
def red(im, x, y): r, g, b = im.convert("RGB").getpixel((x, y)); return r > 200 and g < 70 and b < 70
def fresh(): F.files.dirty |= {str(p) for p in D.rglob("*") if p.is_dir()}
def clear(): shutil.rmtree(P); P.mkdir(); F.found, F.every = [], []; fresh()
def sweep():                        # takes the test's own files out of the Recycle Bin again, and only those
    for path, note in system.bin_notes(ROOT.drive, 5000).items():
        if path.startswith(str(ROOT).casefold() + "\\"): note.with_name("$R" + note.name[2:]).unlink(True); note.unlink(True)
def heic():
    """A HEIC of our own, 640 x 480 and red at the top left, made by Windows. Nothing where it cannot."""
    try:
        import winrt.windows.graphics.imaging as g; from winrt.windows.storage.streams import DataReader, InMemoryRandomAccessStream
        im = Image.new("RGBA", (640, 480), "white"); ImageDraw.Draw(im).rectangle((0, 0, 160, 120), fill="red")
        async def go():
            s = InMemoryRandomAccessStream(); e = await g.BitmapEncoder.create_async(g.BitmapEncoder.heif_encoder_id, s); e.set_pixel_data(g.BitmapPixelFormat.RGBA8, g.BitmapAlphaMode.IGNORE, 640, 480, 96, 96, im.tobytes()); await e.flush_async()
            r = DataReader(s.get_input_stream_at(0)); await r.load_async(s.size); b = bytearray(s.size); r.read_bytes(b); return bytes(b)
        return asyncio.run(go())
    except (ImportError, OSError): return None
def turned(b, angle):
    """The same with the note a phone writes into it when it was held sideways."""
    b = bytearray(b); at = lambda name: b.index(name) - 4; put = lambda i, more: b.__setitem__(slice(i, i + 4), struct.pack(">I", struct.unpack(">I", b[i:i + 4])[0] + more))
    meta, iloc, iprp, ipco, ipma = map(at, (b"meta", b"iloc", b"iprp", b"ipco", b"ipma")); [put(iloc + 22 + 14 * i, 10) for i in range(struct.unpack(">H", b[iloc + 14:iloc + 16])[0])]
    put(meta, 10); put(iprp, 10); put(ipco, 9); put(ipma, 1); b[ipma + 18] += 1; b[ipma + 22:ipma + 22] = b"\x84"; b[ipma:ipma] = b"\0\0\0\x09irot" + bytes([angle]); return bytes(b)


PLACES = {n: [D / n.capitalize()] for n in ("downloads", "documents", "pictures", "videos", "desktop")}; [p[0].mkdir(parents=True) for p in PLACES.values()]
H = Host(ROOT / "data"); H.data.mkdir(); M = H.addons["media"] = Media(); B, W = Bin(), Radios(); C = H.addons["chores"] = chores.Chores(H, B, W)
F = H.addons["system"] = system.System(H, Quiet(), Quiet(), Quiet(), PLACES, wait=0, used=ROOT / "recent"); [e.wait(20) for e in F.files.ready.values()]
def do(said, window=None, **step):
    H.said_, H.terppilot.report, H.cards = said, "", []; step = step and dict(step, do="chore") or H.quick(said, window); assert step, said
    return {"chore": C, "sys": F}[step["do"]].serve(step, window)
def mark(*names): M.at = [P / n for n in names], P; return win()
def back(): d = H.terppilot.past.done[-1]; H.said_ = "undo that"; r = d.back(); H.terppilot.past.drop(d); return r

home, Path.home = Path.home, lambda: ROOT / "me"          # lab/check.py puts its temp folder inside the project, and nothing in a project is tidied. The look upwards ends at his own folder
try:
    # ---- his words ----------------------------------------------------------------------------------------------------------
    folder, sheet = win(), win("Budget - Excel", "excel.exe")
    WORDS = {"Make this picture smaller.": dict(act="small"), "make this picture smaller so I can email it": dict(act="small"), "Can you make these photos small enough to send?": dict(act="small"), "shrink these photos": dict(act="small"), "resize this photo": dict(act="small"),
             "compress these three images to 500 KB": dict(act="small", mb=.5), "make it smaller than 2 megabytes": dict(act="small", mb=2), "make this photo smaller than 1.5 MB": dict(act="small", mb=1.5), "get these under one megabyte each": dict(act="small", mb=1), "reduce the size of this picture for the website": dict(act="small"),
             "turn these photos into one PDF": dict(act="pdf"), "combine these pictures into a pdf": dict(act="pdf"), "make a PDF out of these scans called tax receipts": dict(act="pdf", name="tax receipts"), "Put all of these pictures together in one pdf": dict(act="pdf"), "merge these into a single PDF": dict(act="pdf"),
             "convert these HEIC files to JPG": dict(act="jpg"), "turn this into a jpeg": dict(act="jpg"), "save this picture as a PNG": dict(act="png"),
             "Empty the recycle bin.": dict(act="empty bin"), "Can you empty the trash?": dict(act="empty bin"), "clear out the recycling bin": dict(act="empty bin"),
             "Turn on Bluetooth.": dict(act="bluetooth", to="on"), "turn Bluetooth off": dict(act="bluetooth", to="off"), "Bluetooth on": dict(act="bluetooth", to="on"), "switch the wifi back on": dict(act="wifi", to="on"), "disable Wi-Fi": dict(act="wifi", to="off"), "Is Bluetooth on?": dict(act="bluetooth")}
    got = {x: H.quick(x, folder) for x in WORDS}; bad = {x: got[x] for x, w in WORDS.items() if got[x] != dict(w, do="chore")}; check(f"{len(WORDS)} ways to say it need no model", not bad, bad)
    SORT = {"Put my photos into folders by month": "pictures", "sort my photos by month": "pictures", "sort the photos in my downloads into folders by month": "downloads", "organize these photos by month": "this", "sort the pictures in this folder by month": "this", "put my photos in separate folders for each month": "pictures", "put all my photos in folders by date": "pictures"}
    bad = {x: H.quick(x, folder) for x, w in SORT.items() if H.quick(x, folder) != {"do": "sys", "act": "tidy", "kind": "photo", "by": "month", "in": w}}; check("photos by month as well", not bad, bad)
    INSIDE = ["make this smaller", "make the text smaller", "make this picture smaller", "shrink it", "turn this into a pdf", "save this as a pdf", "convert it to jpg", "resize this", "make it under 200 words", "empty the trash", "empty the bin", "organize these photos by month"]        # with a spreadsheet in front they mean something in there
    ELSE = ["make this window smaller", "empty my cart", "empty the trash in Gmail", "turn on the lights", "turn off bluetooth on my phone", "is bluetooth safe", "is the wifi slow", "why is my wifi off", "open bluetooth settings", "make this folder smaller", "make this a pdf and send it to Sam", "get these photos", "make it", "make the picture brighter",
            "put these photos in my documents", "sort by date", "sort my downloads by project", "delete these photos", "send these photos to Sam", "turn it off", "turn this off", "make this paragraph shorter", "clear the list", "don't empty the recycle bin", "what is in the recycle bin"]
    hit = lambda x, w: (s := H.quick(x, w)) and (s["do"] == "chore" or s.get("kind") == "photo"); bad = [x for x in INSIDE if hit(x, sheet)] + [x for x in ELSE if hit(x, folder)]; check(f"{len(INSIDE) + len(ELSE)} others stay what they are", not bad, bad)
    check("the trash without a window is the PC's, the recycle bin always", H.quick("empty the trash", None) and H.quick("empty the recycle bin", sheet))
    check("a picture that is open counts as this one, a text file does not", H.quick("make this smaller", win("IMG_2041.HEIC - Photos", "photos.exe")) == dict(do="chore", act="small") and not H.quick("make this smaller", win("notes.png.txt - Editor", "editor.exe")))
    F.found, F.fresh = [str(P / "beach.jpg")], time.time(); check("a photo he found a minute ago is meant when he says photo, not when he says it in a letter", H.quick("make this photo smaller", sheet) == dict(do="chore", act="small") and not hit("make it smaller", sheet) and not hit("turn this into a pdf", sheet)); F.found = []
    lines = [reflex.plain(x) for x in [*WORDS, *ELSE]]; t = time.perf_counter(); [C.quick(x, folder) for x in lines * 20]; ms = 1000 * (time.perf_counter() - t) / 20 / len(lines); check("under 1 ms for each", ms < 1, f"{ms:.3f}")

    # ---- what a picture may be: what is in the file counts, not its ending ------------------------------------------------------
    import pdfform; (ROOT / "kinds").mkdir(); odd, plain, given, others = [], [], [], ["JPEG2000", "PPM", "PCX", "TGA", "SGI", "ICO", "DDS"]; away, tidy.away = tidy.away, lambda p: False; windows, chores.by_windows = chores.by_windows, lambda p: given.append(Path(p).stem) or Image.new("RGB", (9, 9))
    for kind in [*others, *tidy.OPENS]: Image.new("RGB", (64, 48), "red").save(ROOT / "kinds" / f"{kind}.png", kind)
    def kept_out(f):
        try: f()
        except (Image.UnidentifiedImageError, pc.Trouble) as e: return "UnidentifiedImageError" in f"{type(e).__name__} {e}"
    for kind in others: p = ROOT / "kinds" / f"{kind}.png"; next(chores.opened(p)); chores.moves(p) or kept_out(lambda: tidy.exif(p)) and kept_out(lambda: pdfform.ink(p)) or odd.append(kind)
    for kind in tidy.OPENS: p = ROOT / "kinds" / f"{kind}.png"; next(chores.opened(p)).size == (64, 48) and not kept_out(lambda: pdfform.ink(p)) and not kept_out(lambda: tidy.exif(p)) or plain.append(kind)
    chores.by_windows, tidy.away = windows, away; check("a rare kind of picture behind an everyday name is not opened by Pillow: at most by Windows", given == others and not odd, (given, odd)); check("the everyday kinds open as before", not plain, plain)

    # ---- which time he means: against a fixed day, a Wednesday -----------------------------------------------------------------
    now, d = day(2026, 12, 23, 15, 0), lambda *a: day(*a).timestamp(); south, system.south = system.south, lambda: False
    TIMES = {"last summer": (d(2026, 6, 1), d(2026, 9, 1)), "summer 2023": (d(2023, 6, 1), d(2023, 9, 1)), "the summer of 2023": (d(2023, 6, 1), d(2023, 9, 1)), "this summer": (d(2026, 6, 1), d(2026, 9, 1)), "last winter": (d(2025, 12, 1), d(2026, 3, 1)), "spring": (d(2026, 3, 1), d(2026, 6, 1)), "last fall": (d(2026, 9, 1), d(2026, 12, 1)),
             "July": (d(2026, 7, 1), d(2026, 8, 1)), "last July": (d(2026, 7, 1), d(2026, 8, 1)), "in July 2024": (d(2024, 7, 1), d(2024, 8, 1)), "last December": (d(2025, 12, 1), d(2026, 1, 1)), "sept 2025": (d(2025, 9, 1), d(2025, 10, 1)), "march last year": (d(2025, 3, 1), d(2025, 4, 1)),
             "2024": (d(2024, 1, 1), d(2025, 1, 1)), "last year": (d(2025, 1, 1), d(2026, 1, 1)), "two years ago": (d(2024, 1, 1), d(2025, 1, 1)), "June to August 2023": (d(2023, 6, 1), d(2023, 9, 1)), "between November and February": (d(2025, 11, 1), d(2026, 3, 1)), "2024-07": (d(2024, 7, 1), d(2024, 8, 1)), "last month": (d(2026, 11, 1), d(2026, 12, 1))}
    INSIDE_OF = {"last weekend": day(2026, 12, 19, 12), "Christmas": day(2025, 12, 25, 12), "last Christmas": day(2025, 12, 24, 20), "Halloween": day(2026, 10, 31, 20), "New Year's Eve": day(2025, 12, 31, 22), "Easter": day(2026, 4, 5, 12), "Easter 2024": day(2024, 3, 31, 12), "Thanksgiving": day(2026, 11, 26, 18),
                 "the 4th of July": day(2026, 7, 4, 20), "July 4, 2023": day(2023, 7, 4, 20), "since October": day(2026, 10, 2), "yesterday": day(2026, 12, 22, 12), "last week": day(2026, 12, 16), "before 2020": day(2018, 5, 5), "2024-07-04": day(2024, 7, 4, 9)}
    SHORT = {"since October", "before 2020"}; got = {}
    for x in [*TIMES, *INSIDE_OF]:
        try: got[x] = system.span(x, now)
        except pc.Trouble as e: got[x] = str(e)
    bad = {x: got[x] if isinstance(got[x], str) else [str(day.fromtimestamp(v)) for v in got[x]] for x in got if isinstance(got[x], str) or x in TIMES and got[x] != TIMES[x] or x in INSIDE_OF and not (got[x][0] <= INSIDE_OF[x].timestamp() < got[x][1] and (x in SHORT or got[x][1] - got[x][0] < 9 * 86400))}
    check(f"{len(got)} times he can name", not bad, bad); check("on a Sunday, last weekend is the one before", system.span("last weekend", day(2026, 12, 20, 12))[0] == d(2026, 12, 12))
    system.south = lambda: True; check("south of the equator summer is in January", system.span("last summer", now) == (d(2025, 12, 1), d(2026, 3, 1))); system.south = south
    check("what is no time is said", all(refuses(lambda: system.span(x, now)) for x in ("the party", "maybe", "February 31", "summer sale")))

    # ---- photos by the day they were taken: another day than the one they were copied on ---------------------------------------
    y = day.now().year - 1; summer = f"{y}:07:12 18:30:00"; old = time.time() - 400 * 86400; old_month = time.strftime("%Y-%m", time.localtime(old)); week = time.strftime("%Y-%m", time.localtime(time.time() - 3 * 86400))
    picture("Pictures/beach.jpg", when=summer, age=9000); picture("Pictures/beach (1).jpg", when=summer, age=9000); picture("Pictures/IMG_20190305_1200.jpg", age=9000); picture("Pictures/old one.png", age=400 * 86400); picture("Pictures/no date.jpg", when="0000:00:00 00:00:00", age=3 * 86400)
    for n in ("beach.MOV", "beach.docx", "letter.pdf"): (P / n).write_bytes(b"clip"); os.utime(P / n, (time.time() - 9000,) * 2)
    check("the camera's note, the name, and neither", tidy.taken(P / "beach.jpg") == d(y, 7, 12, 18, 30) and day.fromtimestamp(tidy.taken(P / "IMG_20190305_1200.jpg")).date() == day(2019, 3, 5).date() and tidy.taken(P / "no date.jpg") is None and tidy.taken("IMG_12345678.jpg") is None and tidy.taken("scan 2024-02-31.jpg") is None)
    fresh(); hits = lambda when: sorted(os.path.basename(p) for p, *_ in F.files.find("", "photo", when=when)[0]); south, system.south = system.south, lambda: False; got = hits(f"summer {y}"); system.south = south; check("photos of a summer: by when they were taken, not by when they were copied", got == ["beach (1).jpg", "beach.jpg"], got)
    got = hits(str(day.now().year)); check("and not among those of this year", "beach.jpg" not in got, got); got = hits("today") + hits("yesterday"); check("what was saved just now is still found by that", "beach.jpg" in got, got)
    time.sleep(5.1)                 # what came in a moment ago may still be arriving
    was = tree(); H.yes = False; check("by month: he sees the plan, and a no leaves everything", refuses(lambda: do("Put my photos into folders by month"), "said no") and tree() == was and len(H.cards) == 1 and "6 files" in H.cards[0][0] and f"{y}-07" in H.cards[0][1] and "2019-03" in H.cards[0][1], H.cards)
    H.yes = True; r = do("Put my photos into folders by month"); names = set(tree()); want = {f"{y}-07\\beach.jpg", f"{y}-07\\beach (1).jpg", f"{y}-07\\beach.MOV", "beach.docx", "2019-03\\IMG_20190305_1200.jpg", "letter.pdf", f"{old_month}\\old one.png", f"{week}\\no date.jpg"}
    check("each in its month, the clip of a live photo with it, no copy thrown away, other files untouched", names == {f"Pictures\\{x}" for x in want} and sorted(tree().values()) == sorted(was.values()), (r, sorted(names))); back(); check("undo: every photo where it was", tree() == was and not [p for p in P.iterdir() if p.is_dir()])
    from PIL import PngImagePlugin as png; whole, n = png.PngImageFile.load, []; png.PngImageFile.load = lambda s: (n.append(1), whole(s))[1]; tidy.taken(P / "old one.png"); png.PngImageFile.load = whole; check("a screenshot is not unpacked to look for its day", not n)
    most, Image.MAX_IMAGE_PIXELS = Image.MAX_IMAGE_PIXELS, 40_000; got = tidy.taken(P / "beach.jpg"); Image.MAX_IMAGE_PIXELS = most; check("the day of a photo with 200 megapixels", got == d(y, 7, 12, 18, 30))
    M.at = [P / "beach (1).jpg"], P; do("organize these photos by month", folder); check("only the marked one", set(was) - set(tree()) == {"Pictures\\beach (1).jpg"}); back(); M.at = [], None; check("no folder to be seen: asked which", refuses(lambda: do("organize these photos by month", folder), "which folder"))

    # ---- smaller ------------------------------------------------------------------------------------------------------------
    clear(); noise = Image.merge("RGB", [Image.effect_noise((4000, 3000), 60) for _ in range(3)]); ImageDraw.Draw(noise).rectangle((0, 0, 900, 700), fill="red"); notes = Image.Exif(); notes[0x112] = 6; notes.get_ifd(0x8825)[1] = "N"; big = P / "IMG_1.jpg"; noise.save(big, quality=94, exif=notes)
    was = tree(); mb = big.stat().st_size / 1e6; w = mark("IMG_1.jpg"); times = []
    for _ in range(5): t = time.perf_counter(); chores.smaller(str(big)); times.append(time.perf_counter() - t)
    r = do("make this picture smaller so I can email it", w); out = P / "IMG_1 - small.jpg"; im = seen(out); check(f"{mb:.0f} MB become under 1 MB, upright, beside the old one", mb > 11 and out.stat().st_size < 1e6 and im.height > im.width and red(im, im.width - 9, 9) and "1 smaller picture" in r and "IMG_1 - small.jpg" in r and not H.cards, (r, im.size)); check("in under 1.5 s, also on a busy PC", sorted(times)[2] < 1.5, f"middle of 5: {sorted(times)[2]:.2f} s")
    check("the old one is as it was, byte for byte, and where it was taken stays out of the new one", {k: v for k, v in tree().items() if k in was} == was and not im.getexif()); check("it is what \"open it\" means now, and the numbers are told", F.found == [str(out)] and H.terppilot.report == r)
    r = do("make this picture smaller", w); two = P / "IMG_1 - small (2).jpg"; check("a second time: another name, nothing written over", two.exists() and "(2)" in r, r); H.yes = False; H.cards = []
    try: back(); check("undo asks before the new one goes", False)
    except (PermissionError, pc.Trouble) as e: check("undo asks before the new one goes", two.exists() and "Recycle Bin" in H.cards[0][0], (e, H.cards))
    H.yes = True; back(); check("and with a yes it goes, alone", set(tree()) == {*was, "Pictures\\IMG_1 - small.jpg"})
    r = do("compress it to 200 KB", mark("IMG_1.jpg")); check("a size he names", Path(F.found[0]).stat().st_size <= 2e5, r); fresh(); r = do("make it smaller", win("IMG_1.jpg (4000 x 3000) - Viewer", "viewer.exe")); check("the one that is open in a viewer", os.path.basename(F.found[0]).startswith("IMG_1 - small") and "1 smaller" in r, r)
    near = P / "near.jpg"; again = lambda: chores.packed(next(chores.opened(str(near), chores.SIDE)), "JPEG"); noise.resize((1400, 1100)).save(near, quality=85); near.write_bytes(again()); least = len(again()); n, most = least * 102 // 100, least * 101 // 100; near.write_bytes(near.read_bytes().ljust(n, b"\0"))
    r = do("compress it", mark("near.jpg"), act="small", mb=most / 1e6); check("a little too big: what comes out is only a little smaller, but it fits, so it is kept", least < most < n == near.stat().st_size and "1 smaller picture" in r and Path(F.found[0]).stat().st_size <= most, (n, least, r)); r = do("make it smaller", mark("near.jpg")); check("one that fits already is not made again for that little", n > 3e5 and "small enough already" in r, r)
    clear(); photos = lambda name: win(name + " - Photos", "photos.exe"); picture("Pictures/•logo.jpg"); fresh(); r = do("convert this to png", photos("•logo.jpg")); check("the one that is open has a dot in front of its name", "•logo.png" in r, r)
    picture("Pictures/logo.jpg"); fresh(); r = [do("convert this to png", photos(x)) for x in ("•logo.jpg", "logo.jpg")]; check("beside one without the dot: each is the one in the title", "•logo" in r[0] and "•" not in r[1], r)
    (P / "•logo.jpg").unlink(); fresh(); r = do("convert this to png", win("• logo.jpg - Paint", "mspaint.exe")); check("the dot of a program that says it is not saved is no part of the name", "logo (2).png" in r, r)
    was = tree()
    for missing in ("•logo.jpg", "• logo.jpg"):
        check("a missing literal never selects its namesake: " + missing, refuses(lambda: do("convert it", None, act="png", file=missing), "no picture called") and tree() == was)
        check("a Photos title is the name: " + missing, refuses(lambda: do("convert this to png", photos(missing)), "no picture called") and tree() == was)
    picture("Pictures/•logo.jpg.png"); fresh()
    check("an explicit ending does not match the stem of another picture", refuses(lambda: C.files(dict(file="•logo.jpg"), None), "no picture called"))
    clear(); picture("Pictures/tiny.jpg"); r = do("make this picture smaller", mark("tiny.jpg")); check("one that is small already is left alone, and he hears that", "small enough already" in r and len(tree()) == 1, r)
    glass = Image.effect_noise((1500, 1200), 60).convert("RGBA"); glass.putalpha(Image.linear_gradient("L").resize((1500, 1200))); glass.save(P / "logo.png"); r = do("make this smaller", mark("logo.png")); im = seen(F.found[0]); check("what can be seen through stays that", im.format == "PNG" and im.mode == "RGBA" and Path(F.found[0]).stat().st_size < 1e6, (r, im.mode))
    clear(); dots = noise.resize((1600, 1200)); lots = [f"IMG_{i}.jpg" for i in range(12)]; [dots.save(P / n, quality=95) for n in lots]; (P / "fake.jpg").write_bytes(b"not a picture" * 40_000); (P / "cut.jpg").write_bytes((P / "IMG_3.jpg").read_bytes()[:400_000]); (P / "note.txt").write_text("x"); was = tree()
    r = do("make these photos small enough to send", mark(*lots, "fake.jpg", "cut.jpg", "note.txt")); new = sorted(p.name for p in (P / "Small pictures").iterdir()); check("twelve: a folder of their own, the same names, and what cannot be read or is no picture is said", new == sorted(lots) and all(x in r for x in ("12 smaller pictures", "fake.jpg", "cut.jpg", "1 of what you marked is no picture")) and {k: v for k, v in tree().items() if k in was} == was and not H.cards, r)
    back(); back(); check("undo: the folder goes as well", tree() == was and not (P / "Small pictures").exists())
    M.at = [], P; H.yes = False; check("nothing marked: the whole folder, after he saw how many", refuses(lambda: do("make these photos smaller", win()), "said no") and "all 14 pictures" in H.cards[0][0] and tree() == was, H.cards); H.yes = True; F.found = F.every = []; check("one picture is not the whole folder", refuses(lambda: do("make this picture smaller", win()), "which pictures"))
    slow, n = chores.smaller, []; chores.smaller = lambda *a: (n.append(1), len(n) == 3 and C.stop(), slow(*a))[-1]; r = do("shrink these photos", mark(*lots)); chores.smaller = slow; check("stop: what is finished stays, the rest is not begun, and he hears how many", r.startswith("Stopped after ") and 1 <= len(F.every) < 9, r); back(); back(); check("and that can be undone", tree() == was)
    M.at = [Path("::{phone}/IMG_1.jpg")], None; check("on a phone: copy them first", refuses(lambda: do("make these photos smaller", win()), "phone")); picture("Downloads/IMG_1.jpg"); fresh(); check("a name that two have is not guessed", refuses(lambda: do("make IMG_1 smaller", None, act="small", file="IMG_1.jpg"), "2 pictures called")); M.at = [], D / "Downloads"; r = do("make IMG_1 smaller", win(), act="small", file="IMG_1.jpg"); check("but the one in the folder in front is meant", "small enough already" in r, r); (D / "Downloads/IMG_1.jpg").unlink()
    keep, chores.write = chores.write, lambda *a: (_ for _ in ()).throw(PermissionError(13, "no")); check("a folder that takes nothing", refuses(lambda: do("make this picture smaller", mark("IMG_1.jpg")), "does not let me write there") and tree() == was); chores.write = keep; H.terppilot.past.done[-1:] and None
    try: chores.write(str(P / "note.txt"), lambda f: f.write(b"mine")); no = False
    except OSError: no = True
    check("a name taken in the last moment is not written over, and no half file stays", no and tree() == was); held = open(P / "IMG_2.jpg", "rb+"); r = do("make this picture smaller", mark("IMG_2.jpg")); held.close(); check("one that is open elsewhere is only read", "1 smaller" in r, r)

    # ---- other kinds, as phones make them -----------------------------------------------------------------------------------
    clear(); picture("Pictures/a.webp", when=summer, turn=6); r = do("turn this into a jpg", mark("a.webp")); im = seen(P / "a.jpg"); check("a JPG with the day it was taken, upright", im.size == (300, 400) and red(im, 290, 9) and im.getexif().get_ifd(0x8769).get(0x9003) == summer and 0x112 not in im.getexif() and "a.jpg" in r, (r, im.size)); check("one that is a JPG already", "already" in do("convert this to jpg", mark("a.jpg")))
    Image.new("I;16", (300, 200), 65535).save(P / "deep.png"); do("convert this to jpg", mark("deep.png")); Image.new("CMYK", (90, 90), (0, 255, 255, 0)).save(P / "print.tif"); do("convert this to jpg", mark("print.tif")); check("16 bits a dot, and the colors of a printer", seen(P / "deep.jpg").convert("L").getpixel((9, 9)) > 240 and red(seen(P / "print.jpg"), 9, 9))
    from unittest.mock import patch
    with patch.object(os, "utime", side_effect=PermissionError(13, "no")): r = do("convert this to png", mark("print.tif"))
    check("when the date cannot be set the new picture still counts", "1 picture as PNG" in r and Path(F.found[0]) == P / "print.png" and seen(F.found[0]).size == (90, 90), r)
    from PIL import TiffImagePlugin as tiff; more = tiff.ImageFileDirectory_v2(); more[0x10f] = "Leica"; more[37724] = b"layers" * 50_000; more.tagtype[37724] = 7; Image.new("RGB", (300, 200), "red").save(P / "layers.tif", tiffinfo=more); r = do("convert this to jpg", mark("layers.tif")); got = seen(P / "layers.jpg").getexif(); check("a Photoshop TIFF: its layers and addresses do not go into the JPG, the camera does", got.get(0x10f) == "Leica" and set(got) <= chores.NOTES, (r, dict(got)))
    [Image.effect_noise((900, 700), 90).save(P / "moves.gif", save_all=True, append_images=[Image.effect_noise((900, 700), 90)])]; n = tree(); check("one that moves does not quietly become a still picture", refuses(lambda: do("make this picture smaller", mark("moves.gif")), "it moves") and tree() == n)
    raw = heic()
    if not raw: print("skip  this PC cannot make a HEIC, so none is read here")
    else:
        for n in (0, 1, 3): (P / f"phone{n}.heic").write_bytes(turned(raw, n))
        r = do("convert these HEIC files to JPG", mark("phone0.heic", "phone1.heic", "phone3.heic")); a, b, e = (seen(P / f"phone{n}.jpg") for n in (0, 1, 3)); check("HEIC, read by Windows: held in three ways, the red corner goes along", a.size == (640, 480) and red(a, 9, 9) and b.size == e.size == (480, 640) and red(b, 9, 630) and red(e, 470, 9), (r, a.size, b.size, e.size))
        notes = Image.Exif(); notes.get_ifd(0x8769)[0x9003] = summer; (P / "noted.heic").write_bytes(raw + b"Exif\0\0" + notes.tobytes().removeprefix(b"Exif\0\0")); check("the day in a HEIC", tidy.taken(P / "noted.heic") == d(y, 7, 12, 18, 30))
    (P / "bad.heic").write_bytes(b"\0\0\0\x18ftypheic" + b"x" * 900); check("a broken HEIC is said, and nothing is left behind", refuses(lambda: do("convert this to jpg", mark("bad.heic")), "I could not read bad.heic") and not (P / "bad.jpg").exists())

    # ---- one PDF ------------------------------------------------------------------------------------------------------------
    clear(); scans = [f"scan {i}.jpg" for i in range(1, 11)]; [picture(f"Pictures/{n}", (300 + 10 * i, 400), turn=6 if i == 2 else 1) for i, n in enumerate(scans)]; was = tree(); r = do("make a PDF out of these scans called tax receipts", mark(*reversed(scans))); out = P / "tax receipts.pdf"; raw = out.read_bytes()
    check("ten pictures are ten pages, scan 2 before scan 10, under his name", "One PDF with 10 pages" in r and raw.count(b"/Type/Page/") == 10 and [int(x.split(b"/")[0]) for x in raw.split(b"/Width ")[1:]] == [400 if i == 2 else 300 + 10 * i for i in range(10)], r)
    at = int(raw.rsplit(b"startxref\n", 1)[1].split()[0]); rows = raw[at:].split(b"\n")[3:35]; check("every address in it is right", raw[at:at + 4] == b"xref" and all(len(x) == 19 and raw[int(x[:10]):].startswith(b"%d 0 obj" % i) for i, x in enumerate(rows, 1)))
    left = P / "after a crash.pdf.part"; left.write_bytes(b"%PDF half"); r = do("make a PDF out of these scans called after a crash", mark("scan 1.jpg")); check("half a PDF that a crash left does not stop the next one", (P / "after a crash.pdf").read_bytes().endswith(b"%%EOF\n") and left.read_bytes() == b"%PDF half" and len(list(P.glob("*.part"))) == 1, r); back(); left.unlink()
    try: import pypdf
    except ImportError: print("skip  no pypdf here to read it with")
    else: p = pypdf.PdfReader(out, strict=True); one = p.pages[2].images[0].image; check("another program reads it: ten pages, the turned one upright", len(p.pages) == 10 and one.size == (400, 320) and red(one, 390, 9) and float(p.pages[0].mediabox.height) == 842)
    check("the pictures are as they were", {k: v for k, v in tree().items() if k in was} == was); back(); check("undo", tree() == was)
    Image.new("1", (500, 700), 1).save(P / "two pages.tiff", save_all=True, append_images=[Image.new("L", (700, 500), 90)]); (P / "fake.png").write_bytes(b"x" * 99); r = do("turn these into one pdf", mark("two pages.tiff", "fake.png", "scan 1.jpg")); check("a scan with two pages gives both, and what cannot be read is named", "with 3 pages" in r and "fake.png" in r and Path(F.found[0]).name == "fake and 2 more.pdf", r)
    n = tree(); check("a scan stays whole: no copy with just its first page", all(refuses(lambda: do(words, mark("two pages.tiff")), "pages") for words in ("convert this to jpg", "convert this to png", "compress this to 20 kb")) and tree() == n)
    # Force the Windows decoder on synthetic files. It returns just frame
    # zero unless the decoder is asked how many pages there are first.
    with patch.object(Image, "open", side_effect=Image.UnidentifiedImageError):
        scan = P / "two pages.tiff"
        check("Windows fallback cannot flatten a scan", all(refuses(f, "pages") for f in (
            lambda: chores.another(scan, "jpg"), lambda: chores.smaller(scan), lambda: list(chores.opened(scan)))) and tree() == n)
        check("Windows fallback can still read one page", next(chores.opened(P / "scan 1.jpg", single=True)).size == (300, 400))
    n = tree(); check("only a broken one: no file is left", refuses(lambda: do("turn this into a pdf", mark("fake.png")), "I could not read") and tree() == n); (P / "x.pdf").write_bytes(b"%PDF"); n = tree(); check("PDFs are not joined, and he hears that", refuses(lambda: do("combine these into one pdf", mark("x.pdf")), "not join PDF"))
    (P / "letter.docx").write_bytes(b"PK")
    try: do("turn this into a pdf", mark("letter.docx")); got = None
    except pilot.Unsure as e: got = str(e)
    check("a letter that is marked is left to the brain", got and "letter.docx is no picture" in got, got); n = tree()
    look = chores.opened; chores.opened = lambda *a: (C.stop(), look(*a))[1]; check("stopped halfway: no half PDF", refuses(lambda: do("turn these into one pdf", mark(*scans)), "stopped") and tree() == n); chores.opened = look
    n = tree(); look = chores.opened; chores.opened = lambda *a: (C.stop(), look(*a))[1]; check("stop in the last scan: no PDF", refuses(lambda: do("turn this into a pdf", mark("two pages.tiff")), "stopped") and tree() == n); chores.opened = look

    # ---- the bin ------------------------------------------------------------------------------------------------------------
    B.n, B.bytes, H.yes = 214, 3_400_000_000, False; check("the bin: how many and how much, and a no leaves it", refuses(lambda: do("Empty the recycle bin."), "said no") and "214 things" in H.cards[0][0] and system.size(B.bytes) in H.cards[0][0] and "for good" in H.cards[0][1] and not B.emptied, H.cards); H.yes = True
    H.meanwhile = lambda: len(H.cards) == 1 and setattr(B, "n", 215); r = do("empty the recycle bin"); H.meanwhile = None; check("something more came in while he thought: asked again with the new number", ["214" in H.cards[0][0], "215" in H.cards[1][0], len(H.cards)] == [True, True, 2] and B.emptied == 1 and "is empty" in r, (H.cards, r))
    check("empty already: no question", "already" in do("empty the recycle bin") and not H.cards and B.emptied == 1); B.n = 9; B.keeps = 2; r = do("empty the recycle bin"); check("what stayed is said", "7 things are gone, but 2 stayed" in r, r); B.n = B.keeps = 5; check("nothing went: said as that", refuses(lambda: do("empty the recycle bin"), "did not empty"))
    n = B.emptied; H.meanwhile = C.stop; check("stop while it asks: nothing goes", refuses(lambda: do("empty the recycle bin"), "stopped") and B.emptied == n); H.meanwhile = None; H.yes = False; check("a brain that asks for it needs his yes as well", refuses(lambda: do("clean up", act="empty bin"), "said no") and B.emptied == n and H.cards); H.yes = True
    check("the real ones refuse in a test", refuses(chores.Bin().empty, "a test never") and refuses(lambda: chores.Radios().switch(3, True), "a test never"))
    check("the real one counts, and says it in whole numbers", (lambda x: len(x) == 2 and all(isinstance(n, int) for n in x))(chores.Bin().look()))          # it only asks Windows how many things there are

    # ---- radios -------------------------------------------------------------------------------------------------------------
    r = do("turn on Bluetooth"); check("Bluetooth on, without a question, read back", r == "Bluetooth is on." and W.now[3] == "on" and not H.cards); H.yes = False; check("off asks, and says what is lost", refuses(lambda: do("turn Bluetooth off"), "said no") and W.now[3] == "on" and "microphone" in H.cards[0][1]); H.yes = True; check("a yes", do("turn Bluetooth off") == "Bluetooth is off." and W.now[3] == "off"); back(); check("undo: on again", W.now[3] == "on")
    check("on already", "already" in do("bluetooth on")); check("is it on", do("is the wifi on") == "Wi-Fi is on." and do("is bluetooth off") == "Bluetooth is on."); H.yes = False; check("Wi-Fi off asks", refuses(lambda: do("turn off the wifi"), "said no") and "offline" in H.cards[0][1] and W.now[1] == "on")
    W.now[3] = "off"; check("on asks too when it was not his idea", refuses(lambda: do("what does this page say", act="bluetooth", to="on"), "said no") and W.now[3] == "off"); check("nor by a sentence that only names it", refuses(lambda: do("what does this page say about bluetooth", act="bluetooth", to="on"), "said no") and W.now[3] == "off"); H.yes = True; until, chores.until = chores.until, lambda f, *a: f(); W.stuck = True; check("one that does not change is told as that", refuses(lambda: do("turn on bluetooth"), "did not turn on")); W.stuck = False; chores.until = until
    W.now[3] = "blocked"; check("airplane mode", refuses(lambda: do("turn on bluetooth"), "airplane mode")); del W.now[3]; check("none in this PC", refuses(lambda: do("turn on bluetooth"), "has no Bluetooth"))

    # ---- through the app itself: its queue, its card, his yes. Only the folders, the bin and the radios are ours --------------
    F.close(); Path.home = home; import soak_test as soak; system.places = lambda: PLACES; chores.Bin, chores.Radios = lambda: B, lambda: W; real = pilot.native.u; pilot.native.u = type("Desk", (), dict(__getattr__=lambda s, name: getattr(real, name), GetForegroundWindow=staticmethod(lambda: 0)))()
    soak.how(); soak.parts.NOW = n = soak.parts.read("none"); n["voice"]["use"], n["ears"]["use"], n["addons"]["use"] = "none", "off", ["chores", "system"]; W.now[3] = "off"; B.n, B.keeps, had = 7, 0, B.emptied
    A = soak.app.Session(soak.push, set(), soak.OUT / "data/calls"); check("it is in the app", {"chores", "system"} <= set(A.host.addons), A.host.failed); cards = lambda: [m for m in soak.seen if m["t"] == "hold"]
    go = lambda text, act=None: (r := soak.later(A, text), act and soak.until(lambda: A.pending) and act(), r(40))[-1]
    r = go("Empty the recycle bin.", lambda: A.answer(False, "click")); check("the app: a card with the count, and a no", len(cards()) == 1 and "7 things" in json.dumps(cards()[0]) and B.emptied == had and r[:2] == ("declined", "Okay, I left it as it was."), (r, cards())); r = go("Empty the recycle bin.", A.stop); check("the app: stop while it asks", B.emptied == had and r[0] == "stopped", r)
    r = go("Empty the recycle bin.", lambda: A.answer(True, "click")); check("the app: a yes empties it once, and he hears what came of it", B.emptied == had + 1 and r[0] == "done" and "is empty" in r[1], r); r = go("undo that"); check("the app: undo says that this cannot come back", B.emptied == had + 1 and "Recycle Bin" in r[1], r)
    n = len(cards()); r = go("Turn on Bluetooth."); check("the app: Bluetooth on", r[:2] == ("done", "Bluetooth is on.") and W.now[3] == "on" and len(cards()) == n, r); r = go("undo that", lambda: A.answer(True, "click")); check("the app: undone, and that asks because it is off", W.now[3] == "off" and len(cards()) == n + 1, r)
    B.n = 4; soak.how(steps=[dict(do="chore", act="empty bin"), dict(do="answer", say="I emptied it, 99 things are gone.")]); r = go("I would love it if nothing thrown away was left on here", lambda: A.answer(False, "click")); check("the app, through the planner: his no holds, and it is not told as done", B.emptied == had + 1 and r[0] == "declined" and "99" not in r[1], r)
    soak.how(steps=[dict(do="chore", act="pdf", file="scan 1"), dict(do="done", say="Your PDF has 99 pages.")]); r = go("I need the page called scan 1 as something the tax office takes"); check("the app, through the planner: one PDF, told by its real number", (P / "scan 1.pdf").exists() and "1 page" in r[1] and "99" not in r[1], r); A.close()
except Exception:
    import traceback; traceback.print_exc(); failed.append("it broke off")
finally:
    F.close(); sweep(); shutil.rmtree(ROOT, True)
    if "soak_test" in sys.modules: soak.clear_up(); shutil.rmtree(soak.OUT, True)
print(f"{len(failed)} failed: {'; '.join(failed)}" if failed else "all good"); sys.stdout.flush(); os._exit(bool(failed))
