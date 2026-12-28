"""Small jobs everybody knows: pictures made small enough to send, pictures as JPG or in one PDF, the Recycle Bin emptied, Bluetooth and Wi-Fi.

A picture of his is only ever read: what comes out is a new file beside it. Emptying the bin and switching a radio off always ask.
Nothing to install: Pillow does the work, and what Pillow cannot open, such as the HEIC of a phone, Windows itself reads.
The bin and the radios sit in small classes of their own, so a test can put a stand-in there. Photos sorted by month are in system.py and tidy.py.
"""
import ctypes as c
import io
import os
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bell
import space
import tidy
import undo
from pilot import No, Unsure
from pc import Trouble, barred, patient
from system import KINDS, listed, size, until

MB, SIDE, HANDS, SEEN = 1e6, 2048, 4, 8      # a picture to send: at most this big, and this many dots along its longer side. How many are made at once. How many found files he was told by name
READS = KINDS["picture"] - {"svg", "dng", "nef", "cr2", "arw"}
PAGE = 842                                  # the longer side of a sheet of paper in a PDF, in points
RADIO = dict(bluetooth=(3, "Bluetooth"), wifi=(1, "Wi-Fi"))
LOST = dict(bluetooth="Headphones, mice and keyboards on Bluetooth stop working, and so does the microphone if it is one of them", wifi="Without a cable the PC is offline then, and most of what I do needs the internet")


# ---- pictures -----------------------------------------------------------------
def by_windows(path):
    """A picture that Pillow cannot read, from the readers Windows has. It comes the right way up."""
    from PIL import Image
    guid = lambda s: c.create_string_buffer(uuid.UUID(s).bytes_le, 16)
    try:
        with bell.Visit() as v:
            def new(call, *args):
                p = c.c_void_p()
                v.sure(call(*args, c.byref(p)))
                v.got.append(p)
                return p
            maker = new(c.WinDLL("ole32").CoCreateInstance, guid("cacaf262-9370-4615-a13b-9f5539da4c0a"), None, 1, guid("ec5ec8a9-c395-4314-9c77-54d7a935ff70"))
            decoder = v.get(maker, 3, c.c_wchar_p(str(path)), None, c.c_uint32(0x80000000), c.c_uint32(0))
            frames = c.c_uint32()
            v.call(decoder, 12, c.byref(frames))   # IWICBitmapDecoder.GetFrameCount, before GetFrame(0)
            if frames.value != 1:
                raise Trouble("Windows could not read this as a single picture. I won't leave out pages")
            first = v.get(decoder, 13, c.c_uint32(0))
            plain = new(c.WinDLL("windowscodecs").WICConvertBitmapSource, guid("6fddc324-4e03-4bfe-b185-3d77768dc90d"), first)
            w, h = c.c_uint32(), c.c_uint32()
            v.call(plain, 3, c.byref(w), c.byref(h))
            row = (w.value * 3 + 3) // 4 * 4
            dots = c.create_string_buffer(row * h.value)
            v.call(plain, 7, None, c.c_uint32(row), c.c_uint32(len(dots)), dots)
            im = Image.frombuffer("RGB", (w.value, h.value), dots, "raw", "RGB", row, 1)
    except OSError:
        raise Trouble("Windows cannot open this kind of picture" + ("; its free HEIF and HEVC extensions in the Microsoft Store are for that" if re.search(r"\.hei[cf]$", str(path), re.I) else ""))
    with open(path, "rb") as f:                 # a phone's colors are wider than a screen's, and the note about that lies in the file
        raw = f.read(1 << 20)
    if (at := raw.find(b"colrprof")) > 4:
        im.info["icc_profile"] = raw[at + 8:at - 4 + int.from_bytes(raw[at - 4:at], "big")]
    return im


def opened(path, side=0, single=False):
    """The pages of a picture, upright, in the colors every screen shows, no longer than side. Only a scan has several."""
    from PIL import Image, ImageOps, JpegImagePlugin
    if tidy.away(path):
        raise Trouble("it is only in the cloud; open it once, then it is here")
    windows = False
    try:
        im = Image.open(path, formats=tidy.OPENS)
    except Image.UnidentifiedImageError:
        im, windows = by_windows(path), True
    except Image.DecompressionBombError:        # 200 megapixels, as some phones make them. Read smaller it is no trouble
        if not side or os.path.splitext(path)[1].casefold() not in (".jpg", ".jpeg", ".jfif"):
            raise Trouble("it has too many dots for me")
        im = JpegImagePlugin.JpegImageFile(path)
    with im:
        pages = im.n_frames if im.format == "TIFF" else 1
        if single and pages > 1:
            raise Trouble("it has several pages. I can put them all into one PDF")
        for n in range(pages):
            if n:
                im.seek(n)
            elif side and im.format == "JPEG":
                im.draft("RGB", (side, side))
            one = im if windows else ImageOps.exif_transpose(im)
            if one.mode.startswith("I;16") or one.mode in ("I", "F"):
                one = one.convert("I").point(lambda x: x / 256).convert("L")
            one = one.convert("RGBA" if one.has_transparency_data else "RGB") if one.mode not in ("RGB", "CMYK") else one.copy()
            if one.mode == "RGBA" and one.getextrema()[3][0] == 255:
                one = one.convert("RGB")        # nothing to see through after all
            if side:
                one.thumbnail((side, side), Image.LANCZOS)
            yield colors(one, im.info.get("icc_profile"))


def colors(im, profile):
    """Without the note about its colors, because not every program reads that: they are worked in instead."""
    from PIL import ImageCms
    if profile:
        try:
            was = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            if "srgb" not in ImageCms.getProfileDescription(was).casefold():
                im = ImageCms.profileToProfile(im, was, ImageCms.createProfile("sRGB"), outputMode="RGBA" if im.mode == "RGBA" else "RGB")
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass
    im = im.convert("RGB") if im.mode == "CMYK" else im
    im.info = {}
    return im


def flat(im):
    """On white, for a kind of file that has nothing to see through."""
    from PIL import Image
    if im.mode != "RGBA":
        return im
    sheet = Image.new("RGB", im.size, "white")
    sheet.paste(im, mask=im.getchannel("A"))
    return sheet


def packed(im, kind, **more):
    b = io.BytesIO()
    im.save(b, kind, **{**(dict(quality=85) if kind == "JPEG" else dict(optimize=True)), **more})
    return b.getvalue()


def moves(path):
    """A GIF and the like. A small copy of it would be one still picture."""
    from PIL import Image
    try:
        with Image.open(path, formats=tidy.OPENS) as im:
            return im.format in ("GIF", "WEBP", "PNG", "AVIF") and getattr(im, "n_frames", 1) > 1
    except (*WRONG, Image.DecompressionBombError):
        return False                            # whoever reads it says what is wrong with it


def smaller(path, most=MB, side=SIDE):
    """The same picture in at most so many bytes: (them, the ending). Nothing when that would gain nothing. Where it was taken stays out of it."""
    if moves(path):
        raise Trouble("it moves, and I can only make still pictures smaller")
    im = next(opened(path, side, single=True))
    kind = "PNG" if im.mode == "RGBA" else "JPEG"
    for _ in range(12):
        data = packed(im, kind)
        if len(data) <= most:
            break
        im = im.resize([max(1, round(x * min(.9, (most / len(data)) ** .5))) for x in im.size], 1)
    else:
        raise Trouble(f"it does not get as small as {size(most)}")
    was = os.path.getsize(path)                 # one that was too big is worth every byte that made it fit
    return None if was <= most and len(data) >= was * .95 else (data, ".png" if kind == "PNG" else ".jpg")


NOTES = {0x10e, 0x10f, 0x110, 0x131, 0x132, 0x13b, 0x8298, 0x8769, 0x8825}     # what it shows, the camera, the program, the day, who made it, and the camera's own list and the place


def another(path, kind):
    """The same picture as another kind of file, with all its dots and the camera's notes: (bytes, ending)."""
    from PIL import Image
    im, notes = next(opened(path, single=True)), tidy.exif(path)
    for x in set(notes) - NOTES:                # which way up it was, and how big: it stands upright now. And in a TIFF, where in that file its dots lie, or a whole Photoshop picture
        del notes[x]
    if len(notes.tobytes()) > 65_000:           # more than fits into a JPG
        notes = Image.Exif()
    return (packed(im, "PNG", exif=notes), ".png") if kind == "png" else (packed(flat(im), "JPEG", quality=92, exif=notes), ".jpg")


def pdf(paths, out, stopped=lambda: False):
    """One page for each picture, as big as a sheet of paper. One is written after the other, so a hundred need no more memory than one. Gives how many pages, and [(picture, why it is not in there)]."""
    at, pages, bad = [], [], []

    def add(head, data=None):
        at.append(out.tell())
        out.write(b"%d 0 obj\n" % (len(at) + 2) + head + (b"\nstream\n" + data + b"\nendstream" if data is not None else b"") + b"\nendobj\n")
        return len(at) + 2
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    for path in paths:
        if stopped():
            raise Trouble("stopped, so there is no PDF")
        had = len(pages)
        try:
            for im in opened(path, 2600):       # 220 dots per inch on paper
                if stopped():
                    break
                (w, h), data = im.size, packed(flat(im), "JPEG")
                x, y = (n * PAGE / max(w, h) for n in (w, h))
                picture = add(b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length %d>>" % (w, h, len(data)), data)
                draw = b"%.2f 0 0 %.2f 0 0 cm /P Do" % (x, y)
                text = add(b"<</Length %d>>" % len(draw), draw)
                pages.append(add(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 %.2f %.2f]/Resources<</XObject<</P %d 0 R>>>>/Contents %d 0 R>>" % (x, y, picture, text)))
        except WRONG as e:
            bad.append((path, reason(e) + (f", from page {len(pages) - had + 1} on" if len(pages) > had else "")))
    if stopped():                               # also while reading the last picture
        raise Trouble("stopped, so there is no PDF")
    first = []
    for body in (b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Count %d/Kids[%s]>>" % (len(pages), b" ".join(b"%d 0 R" % p for p in pages))):
        first.append(out.tell())
        out.write(b"%d 0 obj\n" % len(first) + body + b"\nendobj\n")
    table = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(at) + 3) + b"".join(b"%010d 00000 n \n" % x for x in first + at) + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(at) + 3, table))
    return len(pages), bad


WRONG = (OSError, ValueError, SyntaxError, EOFError, Trouble)         # what a damaged picture ends in


def reason(e, doing="read it"):
    if isinstance(e, Trouble):
        return str(e)
    code = getattr(e, "winerror", None) or getattr(e, "errno", None)
    return {32: "another program has it open", 5: f"Windows does not let me {doing}", 13: f"Windows does not let me {doing}", 19: f"Windows does not let me {doing}", 112: "the disk is full", 28: "the disk is full", 2: "it is not there any more"}.get(code, "it is damaged, or no picture" if doing == "read it" else f"Windows said no: {getattr(e, 'strerror', None) or e}")


def in_order(paths):
    """IMG_2 before IMG_10."""
    return sorted(paths, key=lambda p: [(0, int(x), "") if x.isdecimal() else (1, 0, x) for x in re.split(r"(\d+)", os.path.basename(p).casefold()) if x])


# ---- the bin and the radios -----------------------------------------------------
class Bin:
    def look(self):
        """How many things are in it, on all drives, and how many bytes."""
        b = space.Bin(c.sizeof(space.Bin))
        if c.WinDLL("shell32").SHQueryRecycleBinW(None, c.byref(b)):
            raise Trouble("Windows does not say what is in the Recycle Bin")
        return b.things, b.bytes

    def empty(self):
        if bell.LAB:
            raise Trouble("a test never empties a real Recycle Bin")
        c.WinDLL("ole32").CoInitializeEx(None, 2)
        c.WinDLL("shell32").SHEmptyRecycleBinW(None, None, 7)      # no question, no window, no sound: he was asked here


class Radios:
    """Bluetooth and Wi-Fi the way the Windows settings switch them, without administrator rights."""
    STATES = {1: "on", 2: "off", 3: "blocked"}

    @staticmethod
    def number(v, thing, n):
        x = c.c_int32()
        v.call(thing, n, c.byref(x))
        return x.value

    def wait(self, v, job):
        """Windows answers these a moment later."""
        about = v.a(job, "00000036-0000-0000-c000-000000000046")
        if not until(lambda: self.number(v, about, 7), 6, .005) or self.number(v, about, 7) != 1:
            raise OSError("no answer")
        return job

    def visit(self, do):
        """On a thread of its own: a driver that hangs must not hold up the rest."""
        box = []

        def go():
            try:
                with bell.Visit() as v:
                    maker = v.maker("Windows.Devices.Radios.Radio", "5fb6a12e-67cb-46ae-aae9-65919f86eff4")
                    box.append(do(v, maker, v.each(v.get(self.wait(v, v.get(maker, 6)), 8))))
            except (OSError, AttributeError) as e:
                box.append(e)
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(12)
        if not box or isinstance(box[0], Exception):
            raise Trouble("Windows does not answer about its radios")
        return box[0]

    def look(self, kind):
        """on, off, blocked (a switch on the PC, or airplane mode), or nothing when there is none."""
        states = self.visit(lambda v, _, every: [self.number(v, r, 9) for r in every if self.number(v, r, 11) == kind])
        return next((self.STATES[x] for x in (1, 2, 3) if x in states), None)

    def switch(self, kind, on):
        if bell.LAB:
            raise Trouble("a test never switches a real radio")

        def do(v, maker, every):
            return self.number(v, self.wait(v, v.get(maker, 9)), 8) == 1 and \
                all([self.number(v, self.wait(v, v.get(r, 6, c.c_int32(1 if on else 2))), 8) == 1 for r in every if self.number(v, r, 11) == kind])
        if not self.visit(do):
            raise Trouble("Windows does not let programs switch radios here. That is under Settings, Privacy and security, Radios")


# ---- what he says ---------------------------------------------------------------
PIC = r"(?:heic )?(?:photos?|pictures?|pics?|images?|screenshots?|heics?)"
COUNT = r"(?:two|three|four|five|six|seven|eight|nine|ten|\d+)"
THESE = rf"(?:(?:all|both|of|the|my|selected|marked) )*(?:(?:this|that|these|those) )?(?:(?:{COUNT}|selected|marked) )*(?:{PIC}(?: files?)?|heic files?|files|scans?|pages|it|this|that|these|those|them)"
FOR = r"(?: (?:so (?:that )?(?:i|we|it|they) can .+|to (?:e ?mail|send|post|upload|share)\b.*|for (?:(?:an|the|my) )?(?:e ?mail|sending|whatsapp|web|website|internet)\b.*|for))"          # "for the website" comes without its end
MOST = r"(?: (?:under|below|to|to under|less than|smaller than|at most|no more than|max(?:imum)?) (?P<n>\d+(?:(?: point)? \d{1,2})?|one|two|three|four|five|ten|half a) ?(?P<u>mb|megabytes?|megs?|kb|kilobytes?)(?: each)?)"
SMALL = re.compile(rf"(?:(?:make|get) {THESE} (?:(?:a lot|a bit|a little|much) )?(?:smaller|small(?: enough)?|lighter)|(?:shrink|compress|resize|downsize|reduce) (?:the (?:file )?size of )?{THESE}(?: (?:down|in size))?|(?P<to>(?:make|get|bring) {THESE}(?: down)?)){MOST}?{FOR}?")
AS = re.compile(rf"(?:turn|convert|change|make|save|export) {THESE} (?:(?:in ?to|to|as) )?(?:(?:an?|normal|regular) )*(?P<as>j ?pe?gs?|pngs?)(?: files?| pictures?| images?| photos?| format)?{FOR}?")
PDF = re.compile(rf"(?:(?:turn|convert|combine|merge|put|make|join|save|export|bundle) {THESE}(?: together)? (?:(?:in ?to|to|as|in) )?(?:(?:one|a|an|single|the same) )*pdf(?: file| document)?|(?:make|create) (?:(?:one|a|single) )+pdf (?:file |document )?(?:out )?(?:of|from|with) {THESE})(?: (?:called|named|and call it) (?P<name>.+))?")
EMPTY = re.compile(r"(?:empty|clear(?: out)?|clean out) (?:(?:the|my|windows) )*(?:(recycle|recycling) bin|bin|trash(?: can)?|rubbish(?: bin)?)(?: (?:on|of) (?:my|the|this) (?:pc|computer|laptop))?")
R = r"(?:(?:the|my) )?(?P<r>blue ?tooth|wi ?fi|wlan)"
SWITCH = [re.compile(p) for p in (rf"(?:turn|switch) (?P<to>on|off) {R}(?: again)?", rf"(?:(?:turn|switch) )?{R} (?:back )?(?P<to>on|off)(?: again)?", rf"(?P<to>enable|disable|activate|deactivate) {R}")]
ISON = re.compile(rf"is {R} (?:(?:turned|switched) )?(?:on|off|enabled|disabled)")
NAMED = re.compile(rf"([^\\/:*?\"<>|]+\.(?:{'|'.join(sorted(READS, key=len, reverse=True))}))(?!\w|\.\w)", re.I)
WORDS = dict(one=1, two=2, three=3, four=4, five=5, ten=10, **{"half a": .5})


class Chores:
    DO = {"chore"}
    PROMPT = '''{"do":"chore","act":"small"}  marked pictures ("mb":1), "jpg", "pdf"; "empty bin"; "bluetooth", "wifi" ("to":"off")'''

    def __init__(self, host, bin=None, radios=None):
        self.host, self.bin, self.radios, self.halt, self.left = host, bin or Bin(), radios or Radios(), False, 0        # left: how many of what he marked are no pictures

    def serve(self, step, window):
        act = re.sub(r"[\s_-]+", " ", str(step.get("act") or "").casefold()).replace("wi fi", "wifi")
        do = dict(small=self.small, smaller=self.small, jpg=self.kind, jpeg=self.kind, png=self.kind, pdf=self.pdf, bluetooth=self.radio, wifi=self.radio).get(act) or ("bin" in act and self.empty)
        if not do:
            raise Trouble(f"there is no {step.get('act')!r} for chore; there is small, jpg, png, pdf, empty bin, bluetooth and wifi")
        self.halt = False
        text, me = do(step, window, act), self.host.terppilot
        step["aloud"], me.report = True, " ".join(filter(None, (getattr(me, "report", ""), text)))         # these are the numbers, whatever a brain would make of them
        return text

    def stop(self):
        self.halt = True

    close = stop

    def around(self):
        return ""

    def told(self, s):
        act = str(s.get("act") or "").casefold().replace("-", "").replace("wi fi", "wifi")
        if act in RADIO:
            return f"{RADIO[act][1]} {s['to']}" if s.get("to") else f"Looked at {RADIO[act][1]}"
        return "Looked after the Recycle Bin" if "bin" in act else "Made one PDF" if act == "pdf" else "Worked on the pictures"

    # ---- which pictures -----------------------------------------------------------
    def shown(self, window):
        """The picture that is open in the window in front, by the name in its title."""
        m = NAMED.search(getattr(window, "title", "") or "")
        return m[1].strip() if m else ""

    def near(self, window, said):
        """Is there a picture that "it" can be? Only from what is known already, because his ears wait for the answer. said: he names pictures. Those he found a while ago count only then: "make it smaller" in a letter is about the letter."""
        s = self.host.addons.get("system")
        return folders(window) or bool(self.shown(window)) or bool(said and s and s.found and time.time() - s.fresh < 600 and any(map(is_picture, s.found)))

    def files(self, step, window):
        """The pictures it is about: named or numbered ones, those marked in the folder window in front, the one that is open, else those found last."""
        s, media, x, want = self.host.addons.get("system"), self.host.addons.get("media"), step.get("file"), []
        found = s.whole() if s else []
        marked, folder = media.marked(window) if media and folders(window) else ([], None)
        if x not in (None, "", [], "all"):
            for n in map(str, x if isinstance(x, list) else [x]):
                here = folder and os.path.join(folder, n)               # the one he sees there, before one of that name elsewhere
                want.append(here if here and os.path.isfile(here) else found[int(n) - 1] if n.isdecimal() and 0 < int(n) <= len(found) else self.called(n, s))
        elif x != "all" and (marked or folder):
            if len(marked) == 1 and marked[0].is_dir():
                marked, folder = [], marked[0]
            if marked and not any(re.match(r"[a-z]:|\\\\", str(p), re.I) for p in marked):
                raise Trouble("they are on a phone or a camera. Copy them to the PC first")
            want = in_order(map(str, marked))
            if not marked and folder and folder.is_dir() and re.search(r"\b(?:all|these|those|them|folder|everything|photos|pictures|images|pics|scans|pages|files)\b", self.host.said or "", re.I):
                want = in_order(e.path for e in os.scandir(folder) if is_picture(e.name) and e.is_file())
                self.many(want, f"in {folder.name}")
        elif x != "all" and (name := self.shown(window)):
            want = [self.called(name, s, paint=(getattr(window, "app", "") or "").casefold() == "mspaint.exe")]
        if not want and found and (x == "all" or time.time() - s.fresh < 600):
            want = found
            self.many([p for p in want if is_picture(p)], "I found")
        if not want:
            raise Trouble("I do not know which pictures. Mark them in their folder, or say what they are called")
        pictures = [p for p in dict.fromkeys(want) if is_picture(p) and os.path.isfile(p)]
        if not pictures:
            if step.get("act") == "pdf" and any(p.casefold().endswith(".pdf") for p in want):
                raise Trouble("I can put pictures into a PDF, but not join PDF files")
            raise Unsure(f"{listed(os.path.basename(p) for p in want[:3])} {'is' if len(want) == 1 else 'are'} no picture I can work with")        # a letter as a PDF: the brain knows other ways
        self.left = len(set(want)) - len(pictures)
        return pictures

    def many(self, paths, where):
        """More than he can have in mind: then he sees which."""
        if len(paths) > SEEN and not self.host.approve(f"Do that with all {len(paths)} pictures {where}", [os.path.basename(p) for p in paths]):
            raise No("you said no")

    @staticmethod
    def called(name, s, *, paint=False):
        if re.match(r"[a-z]:[\\/]", name, re.I):
            return name
        if not s:
            raise Trouble("mark it in its folder; the part that finds files by name is switched off")
        hits = [p for p, *_ in s.files.find(os.path.splitext(name)[0], "picture")[0]]
        # Only a Paint title can supply this unsaved marker. Never change a literal filename.
        names = (name, name[2:]) if paint and name.startswith("• ") else (name,)
        for candidate in names:
            low = candidate.casefold()
            exact = [p for p in hits if os.path.basename(p).casefold() == low]
            if not exact and not is_picture(candidate):
                exact = [p for p in hits if os.path.splitext(os.path.basename(p))[0].casefold() == low]
            if exact:
                break
        if len(exact) != 1:
            raise Trouble(f"there are {len(exact)} pictures called {name}. Mark the right one in its folder" if exact else f"I found no picture called {name}")
        return exact[0]

    # ---- pictures -------------------------------------------------------------------
    def make(self, paths, work, tag, folder):
        """work(path) gives (bytes, ending), or nothing when there is no need. Up to three new ones lie beside the originals, more get a folder of their own. Gives them, what they were made from, [(picture, why not)] and the folder."""
        base, new, of, bad, taken, made = os.path.dirname(paths[0]), [], [], [], set(), ""
        if len(paths) > 3:
            made = tidy.free(os.path.join(base, folder))

        def one(path):
            try:
                return None if self.halt else work(path)
            except WRONG as e:
                return e
        with ThreadPoolExecutor(HANDS) as pool:
            for path, got in zip(paths, pool.map(one, paths)):
                if got is None:
                    continue
                if isinstance(got, Exception):
                    bad.append((path, reason(got)))
                    continue
                try:
                    if made and not new:
                        os.mkdir(made)
                        undo.folder(self.host, made)
                    to = tidy.free(os.path.join(made or base, Path(path).stem + tag * (not made) + got[1]), taken)
                    write(to, lambda f: f.write(got[0]))
                    try:
                        os.utime(to, (time.time(), os.path.getmtime(path)))     # so it stays where it belongs in a folder sorted by date
                    except OSError:
                        pass                    # the copy is there even if its date cannot be set
                    new.append(to)
                    of.append(path)
                except OSError as e:
                    self.halt = True            # the next one would not fit either
                    if not new:
                        raise Trouble(barred(e, os.path.join(base, "~")) or f"I cannot put a file into {os.path.basename(base) or base}: {reason(e, 'write there')}")
                    bad.append((path, reason(e, "write there")))
        return new, of, bad, os.path.basename(made)

    def ready(self, new, what):
        """They are "it" from now on: open it, show it, attach it. And "undo" takes them away again, after a yes."""
        undo.made(self.host, new, what)
        if s := self.host.addons.get("system"):
            s.every, s.found, s.fresh = list(new), new[:8], time.time()
            s.files.dirty |= {os.path.dirname(p) for p in new}

    def tell(self, paths, new, bad, folder, did, fine=""):
        """What came of it, in one or two sentences."""
        early = self.halt and len(new) + len(bad) < len(paths)
        if not new:
            raise Trouble(f"I could not read {os.path.basename(bad[0][0])}: {bad[0][1]}" if bad else "stopped, and nothing was made")
        text = f"Stopped after {len(new)} of {len(paths)}. " * early + did + (f", in the new folder {folder}" if folder else f": {os.path.basename(new[0])}" if len(new) == 1 else "") + "." + fine
        if bad:
            text += f" I left out {listed([os.path.basename(p) for p, _ in bad[:3]] + [f'{len(bad) - 3} more'] * (len(bad) > 3))}: {bad[0][1]}."
        if self.left:
            text += f" {self.left} of what you marked {'is no picture' if self.left == 1 else 'are no pictures'}."
        return text

    def small(self, step, window, act):
        try:
            most = float(step.get("mb") or 1) * MB
        except (TypeError, ValueError):
            raise Trouble(f"I do not know how big {step.get('mb')!r} is")
        if not most >= 2e4:
            raise Trouble("that is too small for a picture")
        paths = self.files(step, window)
        new, of, bad, folder = self.make(paths, lambda p: None if os.path.getsize(p) <= min(most, 3e5) else smaller(p, most, SIDE if most <= MB else 2 * SIDE), " - small", "Small pictures")
        n = len(paths) - len(new) - len(bad)
        if not new and not bad and not self.halt:
            return f"{'It is' if len(paths) == 1 else 'They are'} small enough already: {size(max(map(os.path.getsize, paths)))}{' at most' * (len(paths) > 1)}."
        if new:
            self.ready(new, "the small picture" + "s" * (len(new) > 1))
        was, now = (sum(map(os.path.getsize, x)) for x in (of, new))
        return self.tell(paths, new, bad, folder, f"{len(new)} smaller picture{'s' * (len(new) != 1)}, {size(was)} became {size(now)}", f" {n} {'was' if n == 1 else 'were'} small enough already." * bool(n and not self.halt))

    def kind(self, step, window, act):
        to = "png" if act == "png" else "jpg"
        paths = self.files(step, window)
        todo = [p for p in paths if not re.search(r"\.png$" if to == "png" else r"\.(?:jpe?g|jfif)$", p, re.I)]
        if not todo:
            return f"{'It is' if len(paths) == 1 else 'They are'} {to.upper()} already."
        new, _, bad, folder = self.make(todo, lambda p: another(p, to), "", f"{to.upper()} pictures")
        if new:
            self.ready(new, f"the {to.upper()} picture" + "s" * (len(new) > 1))
        return self.tell(todo, new, bad, folder, f"{len(new)} picture{'s' * (len(new) != 1)} as {to.upper()}")

    def pdf(self, step, window, act):
        paths = self.files(step, window)
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", re.sub(r"\.pdf$", "", str(step.get("name") or ""), flags=re.I)).strip(" .")[:120]
        name = name or Path(paths[0]).stem + f" and {len(paths) - 1} more" * (len(paths) > 1)
        to = tidy.free(os.path.join(os.path.dirname(paths[0]), name + ".pdf"))

        def fill(f):
            n, bad = pdf(paths, f, lambda: self.halt)
            if not n:
                raise Trouble(f"I could not read {os.path.basename(bad[0][0])}: {bad[0][1]}")
            return n, bad
        try:
            n, bad = write(to, fill)
        except OSError as e:
            raise Trouble(barred(e, to) or f"I cannot put a file into {os.path.basename(os.path.dirname(to)) or to}: {reason(e, 'write there')}")
        self.ready([to], "the PDF")
        return self.tell(paths, [to], bad, "", f"One PDF with {n} page{'s' * (n != 1)}, {size(os.path.getsize(to))}")

    # ---- the bin ----------------------------------------------------------------------
    def empty(self, step, window, act):
        things = lambda n: f"{n} thing{'s' * (n != 1)}"
        n, much = self.bin.look()
        while n:                                # his yes is for these. If more came in while he thought about it, he is asked again
            if not self.host.approve(f"Empty the Recycle Bin: {things(n)}, {size(much)}", "They are gone for good, also for undo"):
                raise No("you said no")
            had, (n, much) = n, self.bin.look()
            if n <= had:
                break
        if not n:
            return "The Recycle Bin is empty already."
        if self.halt:
            raise Trouble("stopped, and the Recycle Bin is as it was")
        t = threading.Thread(target=self.bin.empty, daemon=True)
        t.start()
        t.join(90)                              # a hundred thousand files take their time
        left, _ = self.bin.look()
        if left < n:
            undo.note(self.host, "other", "I emptied the Recycle Bin")
        if left and t.is_alive():
            return f"Windows is still at it: {things(left)} to go."
        if left >= n:
            raise Trouble("Windows did not empty the Recycle Bin")
        return f"{things(n - left)} are gone, but {left} stayed: another program may have {'it' if left == 1 else 'them'} open." if left else f"The Recycle Bin is empty. That freed {size(much)}."

    # ---- radios -----------------------------------------------------------------------
    def radio(self, step, window, act):
        kind, name = RADIO[act]
        to, now = str(step.get("to") or "").casefold(), self.radios.look(kind)
        if now is None:
            raise Trouble(f"this PC has no {name} that Windows can switch")
        if not to:
            return f"{name} is {'off, by a switch or key on the PC or by airplane mode' if now == 'blocked' else now}."
        if to not in ("on", "off"):
            raise Trouble(f"{name} can be on or off")
        if now == to or now == "blocked" and to == "off":
            return f"{name} is {to} already."
        if now == "blocked":
            raise Trouble(f"{name} is blocked by a switch or key on the PC, or by airplane mode, and only you can lift that")
        self.turn(act, to)
        undo.setting(self.host, "setting", name, now, lambda: self.radios.look(kind), lambda was: self.turn(act, was), now=to)
        return f"{name} is {to}."

    def turn(self, act, to):
        """Off always asks: he may be talking to me through it. On asks when he did not say so himself: a page may have put it in."""
        (kind, name), said = RADIO[act], self.host.said or ""
        his = re.search(r"\b(?:on|enable|activate|start)\b", said, re.I) and re.search(r"blue ?tooth" if act == "bluetooth" else r"wi-? ?fi|wlan", said, re.I) or undo.WORDS.search(said)
        if (to == "off" or not his) and not self.host.approve(f"Turn {name} {to}", LOST[act] if to == "off" else ""):
            raise No("you said no")
        self.radios.switch(kind, to == "on")
        if not until(lambda: self.radios.look(kind) == to, 6, .1):
            raise Trouble(f"{name} did not turn {to}")

    # ---- certain words -------------------------------------------------------------------
    def quick(self, text, window):
        t = " ".join(text.split())
        if not t or len(t) > 110:
            return None
        if m := EMPTY.fullmatch(t):             # "the trash" in front of a mail program is that program's own
            return dict(do="chore", act="empty bin") if m[1] or window is None or folders(window) else None
        if m := next(filter(None, (p.fullmatch(t) for p in SWITCH)), None):
            return dict(do="chore", act="bluetooth" if "tooth" in m["r"] else "wifi", to="on" if m["to"] in ("on", "enable", "activate") else "off")
        if m := ISON.fullmatch(t):
            return dict(do="chore", act="bluetooth" if "tooth" in m["r"] else "wifi")
        if not re.search(r"small|light|shrink|compress|size|reduce|pdf|j ?pe?g|png| [mk]b\b|meg|kilo", t) or not self.near(window, re.search(rf"\b{PIC}\b", t)):
            return None
        if (m := SMALL.fullmatch(t)) and (m["n"] or not m["to"]):
            much = m["n"] and (WORDS.get(m["n"]) or float(re.sub(" (?:point )?", ".", m["n"]))) * (.001 if m["u"][0] == "k" else 1)
            return dict(do="chore", act="small", **(dict(mb=much) if much else {}))
        if m := AS.fullmatch(t):
            return dict(do="chore", act="png" if m["as"].startswith("p") else "jpg")
        if m := PDF.fullmatch(t):
            return dict(do="chore", act="pdf", **(dict(name=m["name"]) if m["name"] else {}))
        return None


def folders(window):
    """Is it a folder window?"""
    return getattr(window, "app", "").casefold() == "explorer.exe"


def is_picture(path):
    return os.path.splitext(path)[1][1:].casefold() in READS


def write(to, fill):
    """A new file, whole or not at all, and never over one that is there. Gives what fill gives."""
    part = tidy.free(f"{to}.part")              # one that a crash left behind must not keep this name shut for good
    with open(part, "xb") as f:
        try:
            back = fill(f)
        except BaseException:
            f.close()
            os.remove(part)
            raise
    try:
        patient(lambda: os.rename(part, to))                     # Windows refuses when somebody has taken the name meanwhile
    except OSError:
        os.remove(part)
        raise
    return back
