"""His files by what they are about and when he used them, a folder put in order, many names at once, zips, and opening with another app.

system.py talks and asks. This part only reads, plans, and does what was already agreed on.
"""
import collections
import contextlib
import ctypes as c
import datetime as dt
import errno
import stat
import html
import os
import re
import shutil
import time
import zipfile
import zlib
from ctypes import wintypes as w
from pathlib import Path

import copies
import page
from pc import Trouble, barred, patient

P = c.c_void_p
PLAIN = set("txt md csv tsv json log srt vtt html htm rtf xml ini cfg toml yaml yml tex py js ts lua css ps1 bat sql c h cpp cs java go rs".split())
PACKED = {"docx": r"word/(?:document|header\d*|footnotes)\.xml", "pptx": r"ppt/slides/slide\d+\.xml", "xlsx": r"xl/(?:sharedStrings|worksheets/sheet\d+)\.xml", "odt": r"content\.xml", "ods": r"content\.xml", "odp": r"content\.xml"}
WINDOWS = {"pdf": ("{6C337B26-3E38-4F98-813B-FBA18BAB64F5}", "{b824b49d-22ac-4161-ac8a-9916e8fa3f7f}", 3), "doc": ("{f07f3920-7b8c-11cf-9be8-00aa004b9986}", "{00000109-0000-0000-C000-000000000046}", 5),
           "rtf": ("{e2403e98-663b-4df6-b234-687789db8560}", "{00000109-0000-0000-C000-000000000046}", 5)}         # read by a part of Windows itself: which one, how it takes a file, and where that is in its table
READS = PLAIN | set(PACKED) | set(WINDOWS)
SMALL = set("the a an my that this file files called named about i of for with where it was is in on and or from to me we our something some thing".split())
FOLDERS = {"picture": ("Pictures", "images", "photos"), "video": ("Videos", "movies", "clips"), "audio": ("Music", "audio", "sounds"), "document": ("Documents", "docs"), "pdf": ("Documents", "docs"),
           "spreadsheet": ("Documents", "docs"), "presentation": ("Documents", "docs"), "archive": ("Zips", "archives", "zip files"), "app": ("Programs", "installers", "apps", "software"), "": ("Other", "misc")}
LEAVE = {"desktop.ini", "thumbs.db"}
HALF = {"crdownload", "part", "partial", "download", "opdownload", "tmp", "!ut", "lnk", "url"}       # still on its way, or a shortcut that has its place
PROJECT = {".git", ".svn", "package.json", "pyproject.toml", "node_modules", "cargo.toml", "cmakelists.txt"}
SETUP = re.compile(r"set-?up|install", re.I)
AGAIN = re.compile(r"^(.+?)(?: ?\(\d{1,3}\)| - copy(?: \(\d+\))?)$", re.I)
MONTH = 30 * 86400
OPENS = "PNG", "JPEG", "WEBP", "GIF", "BMP", "TIFF", "AVIF"       # what Pillow may take a picture for. What is in the file counts, not its ending, and the rare kinds it also knows are of no use here
SHOTS = set("jpg jpeg jfif heic heif tif tiff webp png avif dng nef cr2 arw".split())           # pictures that may say when they were taken
CAMERA = re.compile(rb"Exif\0\0(?:II\*\0|MM\0\*)")
BESIDE = set("jpg jpeg jfif heic heif mov mp4 aae thm xmp raf rw2 orf cr3 dng nef cr2 arw".split())     # what a camera or phone puts beside a photo under the same name
NAMED = re.compile(r"(?<!\d)((?:19[89]|20\d)\d)([-_.]?)(0[1-9]|1[0-2])\2(0[1-9]|[12]\d|3[01])(?!\d)")


def wanted(words):
    """The words of a search that say something. Also those with accents, and other alphabets."""
    all_ = [x for x in re.findall(r"[^\W_]+", str(words or "").casefold())]
    return [x for x in all_ if x not in SMALL] or all_


# ---- what is in a file --------------------------------------------------------
class Stat(c.Structure):
    _fields_ = [("id", w.ULONG), ("brk", c.c_int), ("flags", c.c_int), ("loc", w.ULONG), ("set", c.c_byte * 16), ("kind", w.ULONG), ("prop", P), ("source", w.ULONG), ("start", w.ULONG), ("length", w.ULONG)]


def pages(path, most):
    """What a PDF says, page by page, also the empty ones. An old Word file or RTF is one long page. From the readers that are part of Windows, no package needed."""
    page.client()
    guid, filter_, flags = lambda s: c.byref(page.comtypes.GUID(s)), page.comtypes.GUID("{89BCB740-6119-101A-BCB7-00DD010655AF}"), w.ULONG()
    ask = lambda p, i, *a: c.WINFUNCTYPE(c.c_long, P, *[P if isinstance(x, (P, int, type(None))) else type(x) for x in a])(c.cast(c.cast(p, c.POINTER(P))[0], c.POINTER(P))[i])(p, *a) & 0xFFFFFFFF
    open_, out, n, stat, b, kind = [], [], 0, Stat(), c.create_unicode_buffer(4096), os.path.splitext(path)[1][1:].casefold()
    which, way, load = WINDOWS[kind]
    try:
        stream, reader, words = P(), P(), P()
        c.OleDLL("shlwapi").SHCreateStreamOnFileEx(w.LPCWSTR(path), 0x40, 0, False, None, c.byref(stream))
        open_.append(stream)
        c.OleDLL("ole32").CoCreateInstance(guid(which), None, 1, guid(way), c.byref(reader))
        open_.append(reader)
        if ask(reader, load, stream, *[w.DWORD(0)] * (kind == "pdf")) or ask(reader, 0, c.addressof(filter_), c.addressof(words)):
            return []
        open_.append(words)
        if ask(words, 3, w.ULONG(63), w.ULONG(0), None, c.addressof(flags)):
            return []
        while n < most and not ask(words, 4, c.addressof(stat)):
            if stat.flags & 1:
                out.append("")
            while stat.flags & 1 and n < most:
                size = w.ULONG(4095)
                code = ask(words, 5, c.addressof(size), c.addressof(b))
                if code not in (0, 0x41709):
                    break
                out[-1] += b[:size.value]
                n += size.value
                if code:                        # that was the last of this piece
                    break
    finally:
        for x in reversed(open_):
            ask(x, 2)
    return out


def away(path):
    """Is this file only in the cloud? Reading it would fetch all of it first."""
    return bool(os.stat(path).st_file_attributes & 0x401000)


def inside(path, most=60_000):
    """The words in a file, without case: the first forty pages or so. Nothing when it cannot be read."""
    ext = os.path.splitext(path)[1][1:].casefold()
    try:
        if away(path):
            return ""
        if ext in WINDOWS:
            return " ".join(pages(path, most)).casefold()
        if ext in PACKED:
            with zipfile.ZipFile(path) as z:
                raw = b" ".join(z.open(n).read(most * 8) for n in sorted(z.namelist(), key=len)[:400] if re.fullmatch(PACKED[ext], n))[:most * 12].decode("utf-8", "replace")
        else:
            with open(path, "rb") as f:
                raw = f.read(most * 2)
            raw = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")
        if ext in PACKED or ext in ("html", "htm", "xml"):
            raw = html.unescape(re.sub(r"<(?:script|style)\b.*?</(?:script|style)>|</?(?:w:r|w:t|a:r|a:t|w:rPr|w:proofErr)\b[^>]*>", "", raw, flags=re.S | re.I))      # Word cuts a word in two when half of it was corrected
            raw = re.sub(r"<[^>]+>", " ", raw)
        return raw[:most].casefold()
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, zipfile.zlib.error):
        return ""


class Reader:
    """Looks for words in files for as long as he can be made to wait. What was read once is kept."""

    def __init__(self, most=3000):
        self.known, self.most = collections.OrderedDict(), most

    def words(self, path, stamp):
        if self.known.get(path, (None,))[0] != stamp:
            self.known[path] = stamp, inside(path, 20_000)
            while len(self.known) > self.most:
                self.known.popitem(last=False)
        return self.known[path][1]

    def look(self, rows, want, seconds=2.5, stopped=lambda: False):
        """rows: [(path, bytes, time)], the newest first. Gives ({path: how many of the words are in it}, how many files it got to)."""
        end, hits, need, n = time.perf_counter() + seconds, {}, max(1, round(len(want) * .7)), 0
        want = [x[:-1] if len(x) > 4 and x.endswith("s") else x for x in want]           # "invoices" is also in a file that says invoice
        for path, size, t in rows:
            if time.perf_counter() > end or stopped():
                break
            n += 1
            text, name = self.words(path, (size, t)), os.path.basename(path).casefold()
            if any(x in text for x in want) and (have := sum(x in text or x in name for x in want)) >= need:
                hits[path] = have
        return hits, n


# ---- what Windows knows already -----------------------------------------------
def running(name):
    """Is this Windows service on?"""
    a = c.WinDLL("advapi32")
    a.OpenSCManagerW.restype = a.OpenServiceW.restype = P
    many, one, state = P(a.OpenSCManagerW(None, None, 1)), P(), (w.DWORD * 7)()
    if many:
        one = P(a.OpenServiceW(many, w.LPCWSTR(name), 4))
    ok = bool(one) and bool(a.QueryServiceStatus(one, state)) and state[1] == 4
    for x in (one, many):
        x and a.CloseServiceHandle(x)
    return ok


def query(want, ends, roots, span=None, most=200):
    """The question to the Windows index. Only letters, digits and his own folders ever get into it."""
    utc = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    parts = ["(" + " OR ".join(f"SCOPE='file:{r}'" for r in (str(r).replace(chr(92), "/").replace("'", "''") for r in roots)) + ")"]
    parts += [f"(CONTAINS(System.FileName, '\"{x}*\"') OR CONTAINS(*, '\"{x}*\"'))" for x in want]
    if ends:
        parts.append("(" + " OR ".join(f"System.FileExtension = '.{e}'" for e in sorted(ends) if re.fullmatch(r"\w+", e)) + ")")
    if span:
        parts.append("(" + " OR ".join(f"({x} >= '{utc(span[0])}' AND {x} <= '{utc(span[1])}')" for x in ("System.DateModified", "System.DateCreated")) + ")")
    return f"SELECT TOP {most} System.ItemPathDisplay FROM SystemIndex WHERE {' AND '.join(parts)} ORDER BY System.DateModified DESC"


def ask_windows(sql):
    page.client()
    link = page.comtypes.client.CreateObject("ADODB.Connection", dynamic=True)
    link.CommandTimeout = 2
    link.Open("Provider=Search.CollatorDSO;Extended Properties='Application=Windows';")
    try:
        rows, out = link.Execute(sql), []
        rows = rows[0] if isinstance(rows, (tuple, list)) else rows
        while not rows.EOF:
            out.append(rows.Fields.Item(0).Value)
            rows.MoveNext()
        return out
    finally:
        link.Close()


def index(want, ends, roots, span=None, ask=None):
    """What Windows' own search index has: [(path, bytes, time)], from names and contents, on a disk of any size at once. Empty when it is off, or does not cover these folders."""
    if not want or not ask and not running("WSearch"):
        return []
    try:
        paths = (ask or ask_windows)(query(want, ends, roots, span))
    except Exception:                           # it is only a faster way; the slower one is still there
        return []
    out = []
    for p in paths:
        try:
            s = os.stat(p)
            if os.path.isfile(p):
                out.append((os.path.normpath(p), s.st_size, max(s.st_mtime, s.st_ctime)))
        except (OSError, TypeError):
            pass
    return out


class Used:
    """When he last opened what. Windows keeps a shortcut for each file he opens, also for those far from the usual folders."""

    def __init__(self, folder=None):
        self.folder = Path(folder or Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Recent")

    def all(self):
        """{file name without case: (when, its shortcut)}"""
        try:
            return {e.name[:-4].casefold(): (e.stat().st_mtime, e.path) for e in os.scandir(self.folder) if e.name.casefold().endswith(".lnk")}
        except OSError:
            return {}

    @staticmethod
    def leads(link):
        """The file a shortcut stands for, if it is still there. Never one on the network: asking for that can take half a minute."""
        import pythoncom
        import pywintypes
        from win32com.shell import shell
        page.client()
        try:
            s = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, 1, shell.IID_IShellLink)
            s.QueryInterface(pythoncom.IID_IPersistFile).Load(link)
            path = s.GetPath(4)[0]
        except pywintypes.com_error:
            return None
        return path if path and re.match(r"[a-z]:", path, re.I) and c.WinDLL("kernel32").GetDriveTypeW(path[:3]) in (2, 3) and os.path.exists(path) else None


# ---- a folder put in order ----------------------------------------------------
def windows_own(folder):
    """Is this a drive itself, or a place where Windows and the programs live?"""
    folder = Path(os.path.realpath(folder))
    return folder.parent == folder or any(folder.is_relative_to(os.path.realpath(os.environ[x])) for x in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA", "LOCALAPPDATA") if os.environ.get(x))


def off_limits(folder, usual=()):
    """Why this folder is not one to tidy, or nothing. usual: his Downloads and the like. A package.json lies in there by chance."""
    folder, home = Path(os.path.realpath(folder)), Path(os.path.realpath(Path.home()))         # his user folder can be a link to another drive
    if folder == home or windows_own(folder):
        return "Windows and your programs live there"
    for d in (folder, *folder.parents):         # a folder somewhere inside a project belongs to it as well
        if d.parent == d or home.is_relative_to(d):
            break
        if any((d / x).exists() for x in ({".git", ".svn"} if d in usual else PROJECT)):
            return "that is a project, and its files have to stay where they are"


def exif(path):
    """What the camera wrote into a picture. A HEIC from a phone holds the same notes somewhere in the middle."""
    from PIL import Image, JpegImagePlugin
    if os.path.splitext(path)[1].casefold() in (".heic", ".heif"):
        with open(path, "rb") as f:
            m, notes = CAMERA.search(f.read(50_000_000)), Image.Exif()
            if m:
                f.seek(m.start())
                notes.load(f.read(65_536))
            return notes
    try:
        im = Image.open(path, formats=OPENS)
    except Image.DecompressionBombError:        # 200 megapixels, as some phones make them. Here nothing of the picture itself is read
        im = JpegImagePlugin.JpegImageFile(path)
    with im:
        if im.format == "PNG":                  # Pillow would unpack all of it to look for notes at its end, and a folder of screenshots would take minutes
            notes = Image.Exif()
            notes.load(im.info.get("exif", b""))
            return notes
        return im.getexif()


def taken(path):
    """When a photo was taken: by the camera's own note, else by the day in its name (IMG_20240712, Screenshot 2024-07-12). None when neither says so.
    The date of the file is often only the day it was copied."""
    try:
        notes = {} if away(path) else exif(path).get_ifd(0x8769)
    except Exception:                           # not a picture after all, a damaged one, or one Pillow does not know
        notes = {}
    for note in (notes.get(0x9003), notes.get(0x9004)):
        try:
            t = dt.datetime.strptime(str(note).strip("\0 ")[:19], "%Y:%m:%d %H:%M:%S").timestamp()
            if 0 < t < time.time() + 86400:     # a camera whose clock was never set says 1970, or 0000
                return t
        except (ValueError, OSError):
            pass
    if m := NAMED.search(os.path.basename(path)):
        try:
            t = dt.datetime(int(m[1]), int(m[3]), int(m[4]), 12).timestamp()
            return t if t < time.time() + 86400 else None
        except ValueError:                      # 2024-02-31 is a number and not a day
            pass
    return None


def unpacked(path, end=float("inf")):
    """Is everything in this zip already in the folder beside it?"""
    beside = os.path.abspath(os.path.splitext(path)[0])
    if not path.casefold().endswith(".zip") or not os.path.isdir(beside):
        return False
    try:
        with zipfile.ZipFile(path) as z:
            every = [x for x in z.infolist() if not x.is_dir()]
        top = os.path.basename(beside) + "/"
        def same(p, x):
            if time.perf_counter() >= end or not Path(os.path.realpath(p)).is_relative_to(beside) or not os.path.isfile(p) or os.path.getsize(p) != x.file_size or away(p):
                return False
            crc = 0                             # the zip has this already. The same length alone says nothing after an edit
            with open(p, "rb") as f:
                while piece := f.read(1 << 20):
                    if time.perf_counter() >= end:
                        return False
                    crc = zlib.crc32(piece, crc)
            return crc == x.CRC
        return bool(every) and all(not Path(x.filename).anchor and ".." not in Path(x.filename).parts and any(same(os.path.join(beside, n), x) for n in {x.filename, x.filename.removeprefix(top)}) for x in every)
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def dated(t, how):
    """A day in numbers. Python cannot ask Windows about one before 1970, and an old photo that was scanned can have the date it was taken."""
    return time.strftime(how, time.localtime(t)) if t >= 0 else (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t - time.timezone)).strftime(how)


def alike(a, b, end=float("inf")):
    """Read both files again even if an edit kept their sizes and timestamps."""
    try:
        with open(a, "rb") as left, open(b, "rb") as right:
            while time.perf_counter() < end:
                chunk = left.read(1 << 20)
                if chunk != right.read(1 << 20):
                    return False
                if not chunk:
                    return True
    except OSError:
        pass
    return False


def noted(path):
    """When Windows last wrote down any change to this file, also one that kept its size and its date. Asking does not fetch a file from the cloud."""
    k, times = c.WinDLL("kernel32"), (c.c_longlong * 5)()
    k.CreateFileW.restype, k.CreateFileW.argtypes = P, [w.LPCWSTR, w.DWORD, w.DWORD, P, w.DWORD, w.DWORD, P]
    h = k.CreateFileW(copies.long(os.path.abspath(path)), 0x80, 7, None, 3, 0x02200000, None)        # its attributes, and of a link the link itself
    if h == P(-1).value:
        return 0
    try:
        return times[3] if k.GetFileInformationByHandleEx(P(h), 0, c.byref(times), c.sizeof(times)) else 0
    finally:
        k.CloseHandle(P(h))


def file_mark(path, far=False):
    """Identify the file that was offered for cleanup, including a replacement at the same path.
    far: also one that is only in the cloud. It moves without being fetched, and has to be untouched in every way since then. What goes into the bin has to be here, so that it can be read first."""
    try:
        s = os.stat(path, follow_symlinks=False)
        kind = getattr(s, "st_file_attributes", 0)
        if stat.S_ISREG(s.st_mode) and not kind & 0x400:
            mark = s.st_size, s.st_mtime_ns, s.st_dev, s.st_ino
            if not kind & 0x401000:
                return mark
            if far and (when := noted(path)):
                return *mark, when
    except OSError:
        pass


def still_spare(path, why, before, end):
    """The approval can sit for minutes. Check the original and the copy that will stay."""
    if before is None or before != file_mark(path):
        return False
    if why == "already unpacked":
        return unpacked(path, end) and before == file_mark(path)
    if why == "the same file twice":
        stem, ext = os.path.splitext(os.path.basename(path))
        if not (m := AGAIN.match(stem)):
            return False
        other = os.path.join(os.path.dirname(path), m[1] + ext)
        kept = file_mark(other)
        return kept is not None and kept[0] == before[0] and alike(path, other, end) and kept == file_mark(other) and before == file_mark(path)
    return why == "an old installer"



def plan(folder, kinds, by="kind", bin=True, now=None, only=None, photos=False, stopped=lambda: False):
    """What putting this folder in order would do: ([(from, to)], [(what for the Recycle Bin, why)]). Only what lies right in it: his own folders stay as they are.
    Into the bin goes only what he has twice or can get again: the same file a second time, an unpacked zip, an installer from more than a month ago.
    only: just these files. photos: just pictures, and what a camera puts beside one under the same name (the clip of a live photo, a raw file)."""
    now, moves, out, spoken, end = now or time.time(), [], [], set(), time.perf_counter() + 3
    every = [e for e in os.scandir(folder) if not e.stat(follow_symlinks=False).st_file_attributes & 6 and not e.is_symlink()]
    there = {e.name.casefold(): e.name for e in every if e.is_dir()}
    files = {e.name.casefold(): e for e in every if e.is_file() and e.name.casefold() not in LEAVE and not e.name.startswith((".", "~"))}
    if only is not None:
        files = {low: e for low, e in files.items() if os.path.normcase(e.path) in only}
    if photos:
        stems = {os.path.splitext(low)[0] for low in files if os.path.splitext(low)[1][1:] in kinds["picture"]}
        files = {low: e for low, e in files.items() if (x := os.path.splitext(low))[1][1:] in kinds["picture"] or x[0] in stems and x[1][1:] in BESIDE}
    days = {}                                   # the clip goes where its photo goes
    for low, e in sorted(files.items(), key=lambda x: (os.path.splitext(x[0])[1][1:] not in SHOTS, x[0])):
        if stopped():
            break
        stem, ext = os.path.splitext(e.name)
        ext, s = ext[1:].casefold(), e.stat()
        if ext in HALF or now - max(s.st_mtime, s.st_ctime) < (5 if photos else 120):        # it may still be arriving. Photos just copied from a phone are what he means
            continue
        first = bin and not away(e.path) and (m := AGAIN.match(stem)) and files.get((m[1] + "." + ext if ext else m[1]).casefold())
        if first and first.stat().st_size == s.st_size < 5e8 and time.perf_counter() < end and not away(first.path) and alike(first.path, e.path, end):
            out.append((e.path, "the same file twice"))
            continue
        kind = next((k for k in FOLDERS if k and ext in kinds.get(k, ())), "")
        if bin and kind == "app" and (ext != "exe" or SETUP.search(stem)) and now - max(s.st_mtime, s.st_ctime) > MONTH:
            out.append((e.path, "an old installer"))
            continue
        if bin and kind == "archive" and not away(e.path) and time.perf_counter() < end and unpacked(e.path, end):
            out.append((e.path, "already unpacked"))
            continue
        day = s.st_mtime
        if by == "month" and (ext in SHOTS or stem.casefold() in days):
            day = ext in SHOTS and taken(e.path) or days.get(stem.casefold()) or min(s.st_mtime, s.st_ctime)
            days.setdefault(stem.casefold(), day)
        name, *same = FOLDERS[kind] if by != "month" else (dated(day, "%Y-%m"),)
        name = next((there[x] for x in (name.casefold(), *same) if x in there), name)
        moves.append((e.path, free(os.path.join(folder, name, e.name), spoken)))
    return moves, out


def free(path, taken=(), folder=False):
    """This name, or the next one nobody has: report (2).pdf. Nothing is ever replaced. folder: what comes behind a dot in its name is no ending."""
    stem, ext = (path, "") if folder else os.path.splitext(path)
    n = 1
    while os.path.normcase(path) in taken or os.path.lexists(path):
        n += 1
        path = f"{stem} ({n}){ext}"
    if isinstance(taken, set):
        taken.add(os.path.normcase(path))
    return path


def counted(names):
    """"Pictures 40, Documents 12", the most first."""
    return ", ".join(f"{name} {n}" for name, n in collections.Counter(names).most_common())


def reserved(name):
    """Windows device names, also before a dot or trailing spaces: con, nul, con.2025, com1."""
    return bool(re.fullmatch(r"(?i)con|prn|aux|nul|(?:com|lpt)[0-9]", name.partition(".")[0].rstrip()))


# ---- many names at once -------------------------------------------------------
def names(paths, to="", swap=None):
    """[(old path, new path)] for a pattern: "Trip {n}", "{date} {name}", or swap=("IMG_", "Trip "). The ending stays."""
    if not swap and not re.search(r"\{\w+\}", to):
        to += " {n}"
    if swap:
        order = paths
        if not swap[0]:
            raise Trouble("which part of the names should change?")
    else:                                       # numbers go by when the files were made
        order = sorted(paths, key=lambda p: (min(os.path.getctime(p), os.path.getmtime(p)), p.casefold()))
    out = []
    for i, p in enumerate(order, 1):
        folder, name = os.path.split(p)
        stem, ext = (name, "") if os.path.isdir(p) else os.path.splitext(name)
        if swap:
            new = re.sub(re.escape(swap[0]), lambda m: str(swap[1]), stem, flags=re.I)
        else:
            day = dated(min(os.path.getctime(p), os.path.getmtime(p)), "%Y-%m-%d")
            new = re.sub(r"\{(n+|name|date)\}", lambda m: str(i).zfill(len(m[1])) if m[1][0] == "n" and m[1] != "name" else stem if m[1] == "name" else day, to)
        new = new.strip().rstrip(". ")
        if not new or re.search(r'[<>:"/\\|?*\x00-\x1f{}]', new) or reserved(new):
            raise Trouble(f"{new!r} cannot be a file name")
        if new + ext != name:
            out.append((p, os.path.join(folder, new + ext)))
    if not out:
        raise Trouble("that changes none of the names")
    low, old = [os.path.normcase(b) for _, b in out], {os.path.normcase(a) for a, _ in out}
    if len(set(low)) < len(low):
        raise Trouble("two of them would get the same name, so I renamed nothing")
    if x := next((b for _, b in out if os.path.exists(b) and os.path.normcase(b) not in old), None):
        raise Trouble(f"there already is a {os.path.basename(x)} there, so I renamed nothing")
    return out


def again(a, b, wait=1.0):
    """A new name, tried for a moment: a virus scanner looks at a file just after it got one, and Windows says then that it is in use."""
    return patient(lambda: os.rename(a, b), wait)


def rename(pairs):
    """All or none. Through names nobody has, because 1 may have to become 2."""
    between, done, left = [(a, os.path.join(os.path.dirname(a), f"~{os.getpid()}-{i}{os.path.splitext(a)[1]}"), b) for i, (a, b) in enumerate(pairs)], [], {}
    try:
        for step in (0, 1):
            for row in between:
                again(row[step], row[step + 1])
                done.append((row, step))
    except OSError as e:
        for row, step in reversed(done):
            try:
                row[0] in left or again(row[step + 1], row[step])
            except OSError:                     # held just now: the others get their old names all the same
                left[row[0]] = row[step + 1]
        if left:
            a, b = next(iter(left.items()))
            no = Trouble(f"another program held some of them halfway: {os.path.basename(a)} is called {os.path.basename(b)} now" + f", and {len(left) - 1} more have a wrong name" * (len(left) > 1) + ". Close it there and say undo that")
            no.left = list(left.items())        # whoever asked for it can put these back later
            raise no
        raise Trouble("one of them is open in another program, so I renamed nothing" if e.winerror == 32 else f"Windows said no, so I renamed nothing: {e.strerror}")


# ---- zips ---------------------------------------------------------------------
def unzip(path, stopped=lambda: False):
    """Into a new folder of the same name beside it. Everything has to land inside that folder, and has to fit on the disk."""
    if not zipfile.is_zipfile(path):
        raise Trouble("I can only unpack zip files")
    broken = "the zip is damaged, or packed in a way I cannot read"
    try:
        z = zipfile.ZipFile(path)
    except (NotImplementedError, zipfile.BadZipFile, ValueError):       # its list of what is in it is broken: the end of the file, all that is looked at above, can still be whole
        raise Trouble(broken)
    with z:
        every, to = z.infolist(), free(os.path.splitext(path)[0].rstrip(" ."), folder=True)        # Windows keeps no folder that ends like that
        if any(x.flag_bits & 1 for x in every):
            raise Trouble("it needs a password, and that is for you to type")
        if len(every) > 200_000 or shutil.disk_usage(os.path.dirname(path)).free < sum(x.file_size for x in every) + 1e9:
            raise Trouble("there is not enough room for what is in it")
        tops = {x.filename.split("/")[0] for x in every}
        if tops == {os.path.basename(to)} and all("/" in x.filename for x in every):
            into = os.path.dirname(path)        # it brings its folder along
        else:
            into = to
        inside_ = os.path.realpath(to) + os.sep
        for x in every:
            if not (os.path.realpath(os.path.join(into, x.filename)) + os.sep).startswith(inside_):
                raise Trouble("a file in it wants to go somewhere else on your PC, so I left it packed")
        mark = b""                              # Windows' mark that it came from the internet: what was in it did as well, and a program in there still has to get the usual warning
        with contextlib.suppress(OSError), open(path + ":Zone.Identifier", "rb") as f:
            mark = f.read(1 << 16)
        try:
            for x in every:
                if stopped():
                    raise Trouble("stopped")
                out = z.extract(x, into)
                if mark and not x.is_dir():
                    with open(copies.long(os.path.abspath(out)) + ":Zone.Identifier", "wb") as f:         # the mark makes the path longer, and for a file that just fits it would be too long
                        f.write(mark)
        except (OSError, RuntimeError, NotImplementedError, EOFError, zipfile.BadZipFile, zipfile.zlib.error, Trouble) as e:
            shutil.rmtree(to, True)             # only what this very call has made
            if isinstance(e, OSError):          # the zip itself may be fine
                if why := barred(e, to):
                    raise Trouble(why)
                if getattr(e, "winerror", 0) == 206 or len(str(e.filename or "")) >= 248 or isinstance(e, FileNotFoundError) and len(os.path.join(into, x.filename)) > 247:         # Windows ends at 260 characters unless that is switched off, and a company's OneDrive is long already
                    raise Trouble("a name in it is too long for Windows in this folder. Move the zip to a folder with a short path and say it again")
                raise Trouble("there is not enough room for what is in it" if e.errno == errno.ENOSPC else f"Windows did not let me write what is in it: {e.strerror or e}")
            raise e if isinstance(e, Trouble) else Trouble(broken)
    return to, sum(not x.is_dir() for x in every)


# ---- open with ----------------------------------------------------------------
def parcel(path):
    """The file the way Windows hands it from one program to another."""
    from comtypes import GUID, IUnknown
    page.client()
    item, data = c.POINTER(IUnknown)(), c.POINTER(IUnknown)()
    c.OleDLL("shell32").SHCreateItemFromParsingName(w.LPCWSTR(path), None, c.byref(GUID("{43826D1E-E718-42EE-BC55-A1E261C37BFE}")), c.byref(item))
    bind = c.WINFUNCTYPE(c.c_long, P, P, P, P)(3, "BindToHandler")
    if bind(item, None, c.byref(GUID("{B8C0BD9F-ED24-455C-83E6-D5390C4FE8C4}")), c.byref(GUID("{0000010E-0000-0000-C000-000000000046}")), c.byref(data)):
        raise Trouble("Windows does not hand that file over")
    return data


def openers(path):
    """The apps Windows offers for this kind of file under "Open with": [(name, start it with the file)]."""
    from comtypes import COMMETHOD, COMError, GUID, HRESULT, IUnknown

    class One(IUnknown):
        _iid_ = GUID("{F04061AC-1659-4A3F-A954-775AA57FC083}")
        _methods_ = [COMMETHOD([], HRESULT, "GetName", (["out"], c.POINTER(P), "x")), COMMETHOD([], HRESULT, "GetUIName", (["out"], c.POINTER(P), "x")),
                     COMMETHOD([], HRESULT, "GetIconLocation", (["in"], P, "a"), (["in"], P, "b")), COMMETHOD([], HRESULT, "IsRecommended"), COMMETHOD([], HRESULT, "MakeDefault", (["in"], w.LPCWSTR, "a")),
                     COMMETHOD([], HRESULT, "Invoke", (["in"], c.POINTER(IUnknown), "what"))]

    class Many(IUnknown):
        _iid_ = GUID("{973810AE-9599-4B88-9E4D-6EE98C9552DA}")
        _methods_ = [COMMETHOD([], HRESULT, "Next", (["in"], w.ULONG, "n"), (["in"], P, "out"), (["in"], P, "got"))]
    page.client()
    shell, free_, found, out = c.OleDLL("shell32"), c.WinDLL("ole32").CoTaskMemFree, c.POINTER(Many)(), []
    free_.argtypes = [P]
    try:
        shell.SHAssocEnumHandlers(w.LPCWSTR(os.path.splitext(path)[1]), 0, c.byref(found))
    except OSError:
        return []
    while True:
        one, got = c.POINTER(One)(), w.ULONG()
        try:
            found.Next(1, c.addressof(one), c.addressof(got))
        except COMError:
            break
        if not got.value:
            break
        try:
            name = one.GetUIName()
            out.append((c.wstring_at(name), lambda app=one: app.Invoke(parcel(path))))
            free_(name)
        except COMError:
            pass
    return out
