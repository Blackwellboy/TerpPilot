"""Get an add-on that somebody else wrote, or hand out yours.

    python kit/share.py list                   those there are, which are on, and what each may do
    python kit/share.py read FOLDER|ZIP|LINK   what it is, what it may do and where it does that, and what nobody read. Changes nothing
    python kit/share.py get FOLDER|ZIP|LINK    the same, then asks, then puts it in data/addons. It stays off until the user switches it on
    python kit/share.py pack NAME              makes NAME-VERSION.zip in this folder, to hand out. The same files always give the same zip
    python kit/share.py remove NAME            asks, then moves it out of data/addons, to where it can be brought back from

LINK is a repository on GitHub, a folder in one (https://github.com/OWNER/REPO/tree/BRANCH/FOLDER), or an https link to a zip.
get --yes does not ask, for scripts. What `read` finds wrong is refused all the same.

Nothing of an add-on is ever run or imported here. Its code is only read, by the same two functions that TerpPilot has for it, and whatever comes
from outside is taken for hostile until it has been looked at: it is unpacked beside data/addons and moved there only when everything holds.
Ends with 0 only when it did what was asked.
"""
import argparse
import base64
import contextlib
import hashlib
import http.client
import io
import ipaddress
import os
import re
import socket
import ssl
import shutil
import stat
import sys
import tempfile
import textwrap
import time
import tomllib
import unicodedata
import urllib.request
import warnings
import zipfile
import zlib
from pathlib import Path
from types import SimpleNamespace as Parcel
from urllib.parse import quote, unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import nowindows                                                # noqa: F401  before all of TerpPilot: on a Mac or Linux it stands in for Windows
ME = r".venv\Scripts\python kit\share.py" if os.name == "nt" else "python kit/share.py"       # what the user types
try:
    import page                                                 # noqa: F401  first: it decides how COM runs in this program
    import extras
    import host as hosts
    import options
    import parts
    import recipe
except ModuleNotFoundError as e:
    sys.exit(f"No: {e.name} is missing. This needs TerpPilot's own Python. In the TerpPilot folder, type: {ME} list")

Bad = extras.Bad
SHIPPED, OWN = extras.PLACES
MB = 1 << 20
DOWNLOAD, LISTED, INDEX = 60 * MB, 20000, 4 * MB            # what comes in at all: a whole repository, of which the add-on is one folder
FILES, TOTAL, CODE, RATIO, DEPTH, LONG = 500, 20 * MB, MB, 100, 8, 150      # the add-on itself
PATIENCE, HOPS = 300, 5
SHOWN = 30                                                      # lines of one kind. More would push what matters off the screen
WORST = "programs files network windows brain sites words speak show private".split()       # what can do the most harm stands first
SETTINGS = "TerpPilot's settings (the icon next to the clock, then Open, or say \"open your settings\")"
BLANK = set("\u115f\u1160\u2800\u3164\uffa0")                   # letters that nobody sees
ALPHABETS = {"LATIN", "CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "FULLWIDTH", "MATHEMATICAL"}      # with letters that look like those of another one
LEFT_OUT = {"__pycache__", ".git"}                              # TerpPilot never loads these and does not watch them for changes, so they do not come along
RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$|clock\$)$")
ARCHIVES = tuple(".zip .7z .rar .tar .gz .tgz .bz2 .xz .zst .cab .iso .img .vhd .vhdx .whl .egg .jar .pyz .pyzw .nupkg .msix .appx".split())
PACKED = (b"PK\3\4", b"Rar!", b"7z\xbc\xaf\x27\x1c", b"\x1f\x8b", b"BZh", b"\xfd7zXZ", b"MSCF")      # how those begin, whatever they are called
PROGRAMS = tuple(".exe .dll .com .scr .msi .msp .sys .cpl .ocx .ps1 .psm1 .psd1 .bat .cmd .vbs .vbe .js .mjs .cjs .jse .wsf .wsh .hta .sh .lnk .url .reg .inf .node .wasm .cs .ahk .so .dylib "
                 ".pif .chm .msc .scf .application .appref-ms .settingcontent-ms .jnlp .pl .rb .php .docm .xlsm .xlam .xll .pptm .iqy".split())
RUNS = (b"MZ", b"#!", b"\x7fELF", b"L\0\0\0\1\x14\2\0")       # a program, a script or a shortcut, whatever it is called


# ---- what is shown ---------------------------------------------------------------
def clean(text, most=300):
    """A text from outside, on one line. What could move the cursor, color the window or turn the writing around is not in it any more."""
    text = " ".join("".join(c if c.isprintable() and c not in BLANK else " " for c in str(text)).split())
    return text if len(text) <= most else text[:most] + "..."


def tell(text="", theirs=False):
    """The only way to the screen. One call is one line, whatever is in it. theirs: a text from outside is in it, and when it is too long for the
    window the rest is set in, or it could pass for a line of ours."""
    text = "".join(c if c.isprintable() else " " for c in text)
    if theirs and sys.stdout.isatty():
        text = "\n".join(textwrap.wrap(text, max(shutil.get_terminal_size().columns - 1, 20), subsequent_indent=" " * 6, break_long_words=False, break_on_hyphens=False))
    print(text, flush=True)


def some(lines):
    for line in lines[:SHOWN]:
        tell("  " + line, True)
    if len(lines) > SHOWN:
        tell(f"  and {len(lines) - SHOWN} more")


def mixed(text):
    """A word in it that is written in two alphabets, as somebody does who wants it to look like another word."""
    return next((w for w in re.findall(r"\w+", text) if len({unicodedata.name(c, "").split(" ")[0] for c in w if c.isalpha()} & ALPHABETS) > 1), "")


def size(n):
    return f"{n} bytes" if n < 1024 else f"{n / 1024:.0f} KB" if n < MB else f"{n / MB:.1f} MB"


def many(n, what):
    return f"{n} {what}{'' if n == 1 else 's'}"


# ---- names and files from outside --------------------------------------------------
def proper(name):
    """Could a file of this name do harm, or be another one, on some PC? Then the whole add-on is refused."""
    def no(why):
        raise Bad(f"the file name \"{clean(name, 120)}\" {why}")
    if "\\" in name:
        no("has a backslash in it")
    if name.startswith("/") or re.match(r"[A-Za-z]:", name):
        no("is a place on the PC and not in the add-on")
    if len(name) > LONG or name.count("/") >= DEPTH:
        no("is too long or lies too deep")
    for part in name.split("/"):
        if part in ("", ".", ".."):
            no("leads out of its folder" if part == ".." else "is not a proper path")
        if not part.isprintable() or BLANK & set(part) or re.search(r'[<>:"|?*]', part):
            no("has a character that file names cannot have")
        if part[-1] in ". " or part[0] == " ":
            no("begins or ends with a space or a dot, which Windows drops")
        if RESERVED.match(part.split(".")[0].rstrip()):
            no("belongs to Windows")
        if re.search(r"~\d", part):
            no("looks like the short form of another name")
    return name


def distinct(names):
    """To Windows A.py and a.py are one file."""
    seen = {}
    for name in names:
        steps = name.split("/")
        for n in range(1, len(steps) + 1):
            path, what = "/".join(steps[:n]), "file" if n == len(steps) else "folder"
            was = seen.setdefault(unicodedata.normalize("NFC", path).casefold(), (path, what))
            if was != (path, what):
                raise Bad(f"\"{clean(was[0], 120)}\" and \"{clean(path, 120)}\" would be the same file on Windows")
    if len(set(names)) != len(names):
        raise Bad("it holds two files of the same name")


def from_zip(blob, github=False):
    """What is in it, as [(name, size, packed, open)]. Nothing is unpacked yet."""
    end = blob.rfind(b"PK\x05\x06", max(0, len(blob) - 65557))
    if end < 0 or len(blob) < end + 22:
        raise Bad("that is not a zip")
    if int.from_bytes(blob[end + 12:end + 16], "little") > INDEX or blob[max(0, end - 20):end].startswith(b"PK\x06\x07"):
        raise Bad("the zip lists far more files than an add-on has")
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except (zipfile.BadZipFile, ValueError, OSError, NotImplementedError) as e:
        raise Bad(f"the zip is damaged: {clean(e, 100)}")
    if len(z.infolist()) > LISTED:
        raise Bad("the zip lists far more files than an add-on has")
    out = []
    for i in z.infolist():
        name, kind = i.orig_filename, stat.S_IFMT(i.external_attr >> 16)        # orig: as it stands there. Python itself turns \ into / on Windows, and cuts at a zero
        if name != i.filename and not github:
            proper(name)
            raise Bad(f"the zip gives one file two names: \"{clean(name, 100)}\" and \"{clean(i.filename, 100)}\"")
        if not github:
            proper(name.removesuffix("/"))
        if name.endswith("/"):
            continue
        out.append(Parcel(name=name, size=i.file_size, packed=i.compress_size, open=lambda i=i: z.open(i),
                          odd="is a link to another place" if kind == stat.S_IFLNK else "is no ordinary file" if kind not in (0, stat.S_IFREG) else
                          "is locked with a password" if i.flag_bits & 1 else "is packed in an unusual way" if i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) else ""))
    said = z.comment.decode("ascii", "replace")
    return out, said if github and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", said) else ""       # GitHub writes the commit there


def from_folder(top):
    out, dropped = [], []

    def walk(folder, before):
        for x in sorted(os.scandir(folder), key=lambda x: x.name):
            s, name = x.stat(follow_symlinks=False), before + x.name
            link = stat.S_ISLNK(s.st_mode) or getattr(s, "st_reparse_tag", 0) in (0xA0000003, 0xA000000C)       # on Windows a folder can be a link in two ways
            if x.name.casefold() in LEFT_OUT:
                dropped.append(name)
            elif stat.S_ISDIR(s.st_mode) and not link:
                walk(x.path, name + "/")
            else:
                out.append(Parcel(name=name, size=s.st_size, packed=s.st_size, open=lambda p=x.path: open(p, "rb"), odd="is a link to another place" if link else "" if stat.S_ISREG(s.st_mode) else "is no ordinary file"))
            if len(out) > LISTED:
                raise Bad("that folder holds far more files than an add-on has")
    walk(top, "")
    return out, dropped


def choose(entries, at=""):
    """Only the add-on's own folder. at: where the link says that is."""
    tops = [e.name.rpartition("/")[0] for e in entries if e.name.rpartition("/")[2].casefold() == "addon.toml" and (not at or f"{e.name}/".startswith(at + "/"))]
    if not tops:
        raise Bad("there is no addon.toml in it, so it is not an add-on" if not at else "there is no add-on in that folder")
    if len(tops) > 1:
        raise Bad(f"it holds {len(tops)} files called addon.toml, and an add-on has one. They are in {', '.join(clean(t, 60) or 'the top folder' for t in tops[:6])}. Name the folder of the one you want")
    before, mine, dropped = tops[0] + "/" if tops[0] else "", [], set()
    for e in entries:
        if e.name.startswith(before):
            name = e.name[len(before):]
            skip = next((i for i, part in enumerate(name.split("/")) if part.casefold() in LEFT_OUT), None)
            if skip is None:
                mine.append(Parcel(**{**vars(e), "name": name}))
            else:
                dropped.add("/".join(name.split("/")[:skip + 1]))
    return mine, sorted(dropped), len(entries) - sum(e.name.startswith(before) for e in entries)


def begins(path, how):
    with open(path, "rb") as f:
        return f.read(8).startswith(how)


def unpack(mine, to):
    """Writes them, and counts what really comes out: what a zip says about its sizes is only a claim."""
    for e in mine:
        proper(e.name)
        if e.odd:
            raise Bad(f"\"{clean(e.name, 120)}\" {e.odd}")
        if e.name.casefold().endswith(ARCHIVES):
            raise Bad(f"\"{clean(e.name, 120)}\" is an archive, and nobody sees what is in it. An add-on has to bring its files as they are")
    if len(mine) > FILES:
        raise Bad(f"it has {len(mine)} files, and {FILES} is the most")
    distinct([e.name for e in mine])
    total, packed = 0, 0
    for e in mine:
        path, before = to / e.name, total
        path.parent.mkdir(parents=True, exist_ok=True)
        packed += e.packed
        try:
            with warnings.catch_warnings(action="error", category=UserWarning), e.open() as f, open(path, "xb") as out:       # newer Pythons warn of files that lie on top of each other in the zip
                while piece := f.read(1 << 16):
                    total += len(piece)
                    if total > TOTAL:
                        raise Bad(f"it is larger than {size(TOTAL)}, which is the most")
                    if total > MB and total > RATIO * max(packed, 1):
                        raise Bad("it unpacks to more than a hundred times its size, as a zip does that is meant to fill a disk")
                    out.write(piece)
        except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError, UserWarning) as e2:
            raise e2 if isinstance(e2, Bad) else Bad(f"the zip is damaged at \"{clean(e.name, 100)}\": {clean(e2, 80)}")
        if total - before != e.size:
            raise Bad(f"\"{clean(e.name, 120)}\" is not as large as it is said to be")
        if zipfile.is_zipfile(path) or begins(path, PACKED):
            raise Bad(f"\"{clean(e.name, 120)}\" is an archive, whatever it is called, and nobody sees what is in it")
        if e.name.casefold().endswith(".py") and path.stat().st_size > CODE:
            raise Bad(f"\"{clean(e.name, 120)}\" is larger than {size(CODE)}. Nobody reads that much Python")
        if e.name.casefold() == "addon.toml" and path.stat().st_size > CODE >> 4:
            raise Bad(f"its addon.toml is larger than {size(CODE >> 4)}")


# ---- from the internet ---------------------------------------------------------------
def public(name, far=False):
    """The addresses of a server out there. One in the user's own network is never asked. far: a proxy looks the name up as well."""
    no = Bad(f"{clean(name, 80)} is on this PC or in your own network, and add-ons are only fetched from the internet")
    host = name.casefold().rstrip(".")
    if not re.search(r"[.:]", host) or host.endswith((".local", ".localhost", ".internal", ".lan", ".home.arpa")):
        raise no
    try:
        found = list(dict.fromkeys(x[4][0] for x in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    except (OSError, UnicodeError):
        if far:
            return []
        raise Bad(f"{clean(name, 80)} cannot be found. Is this PC online?")
    for x in found:
        ip = ipaddress.ip_address(x.split("%")[0])
        inner = [ip]
        if ip.version == 6:                     # an old address can sit in a new one
            inner += [i for i in (ip.sixtofour, *(ip.teredo or ())) if i]
            if ip in ipaddress.ip_network("64:ff9b::/96"):
                inner.append(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
            elif ip not in ipaddress.ip_network("2000::/3"):        # all of the internet is in there
                raise no
        if any(not i.is_global or i.is_multicast for i in inner):
            raise no
    return found


class Line(http.client.HTTPSConnection):
    """To the very addresses that were looked at, so that the name cannot lead somewhere else a moment later."""

    def __init__(self, host, port, found):
        self.found, self.safe = found, ssl.create_default_context()
        super().__init__(host, port, timeout=20, context=self.safe)

    def connect(self):
        for ip in self.found:
            try:
                raw = socket.create_connection((ip, self.port), self.timeout)
                break
            except OSError:
                if ip == self.found[-1]:
                    raise
        self.sock = self.safe.wrap_socket(raw, server_hostname=self.host)


def reach(host, port):
    way = "" if urllib.request.proxy_bypass(host) else urllib.request.getproxies().get("https", "")
    found = public(host, bool(way))
    if not way:
        return Line(host, port, found)
    p = urlsplit(way if "://" in way else "http://" + way)
    line = http.client.HTTPSConnection(p.hostname, p.port or 8080, timeout=20, context=ssl.create_default_context())
    line.set_tunnel(host, port, {"Proxy-Authorization": "Basic " + base64.b64encode(f"{unquote(p.username)}:{unquote(p.password or '')}".encode()).decode()} if p.username else None)
    return line


def fetch(url):
    """The bytes behind an https link."""
    until = time.monotonic() + PATIENCE
    for hop in range(HOPS + 1):
        try:
            u = urlsplit(url)
            port = u.port or 443
        except ValueError:
            raise Bad("that is not a proper link")
        if u.scheme != "https":
            raise Bad("it has to be an https link" if not hop else "the link leads on to an address that is not https, so nothing was fetched")
        if not u.hostname or u.username is not None or u.password is not None:
            raise Bad("that is not a proper link: leave out the name or password in it" if u.hostname else "that is not a proper link")
        line = None
        try:
            line = reach(u.hostname, port)
            line.request("GET", quote(u.path or "/", safe="/%:@!$&'()*+,;=~") + (f"?{quote(u.query, safe='/%:@!$&()*+,;=~?')}" if u.query else ""), headers={"User-Agent": "TerpPilot", "Accept-Encoding": "identity"})
            r = line.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                url = urljoin(url, r.headers.get("Location") or "")
                continue
            if r.status != 200:
                raise Bad(f"{clean(u.hostname, 80)} answered {r.status}" + (": there is nothing at that link, or it is private" if r.status in (401, 403, 404) else ""))
            blob, told = bytearray(), r.length
            while (told is None or len(blob) < told) and (piece := r.read1(1 << 16)):      # what has come so far. To wait for a full piece, a slow server could hold on to us for days
                blob += piece
                if len(blob) > DOWNLOAD:
                    raise Bad(f"the download is larger than {size(DOWNLOAD)}, which is the most")
                if time.monotonic() > until:
                    raise Bad("the download took too long")
            if told and len(blob) < told:       # it said how much would come, and less came
                raise Bad("the download was cut off")
            return bytes(blob)
        except ssl.SSLCertVerificationError:
            raise Bad(f"{clean(u.hostname, 80)} could not prove who it is, so nothing was fetched")
        except (OSError, ValueError, http.client.HTTPException) as e:
            raise Bad(f"{clean(u.hostname, 80)} could not be reached: {clean(e, 100) or type(e).__name__}")
        finally:
            line and line.close()
    raise Bad("the link leads from one address to the next and never arrives")


def github(link):
    """(owner, repository, branch or commit, folder) of such a link, or nothing when it is another one."""
    u = urlsplit(link)
    way = [unquote(x) for x in u.path.split("/") if x]
    if u.scheme != "https" or u.hostname not in ("github.com", "www.github.com") or len(way) < 2:
        return None
    if len(way) > 2 and way[2] == "blob":
        raise Bad("that is a link to one file. Open the folder on GitHub and take the link from there")
    if len(way) > 2 and (way[2] != "tree" or len(way) < 4):
        return None
    owner, repo, ref, at = way[0], way[1].removesuffix(".git"), way[3] if len(way) > 3 else "HEAD", "/".join(way[4:])
    if not all(re.fullmatch(r"[\w.-]+", x, re.A) and x.strip(".") for x in (owner, repo, ref)):
        raise Bad("that is not a proper link to GitHub")
    return owner, repo, ref, at and proper(at)


# ---- looking at one -------------------------------------------------------------------
@contextlib.contextmanager
def looked_at(what, beside=None):
    """Everything there is to know about it, with its files in a folder that is gone again afterwards, unless somebody took them out."""
    where, commit, seal, dropped = [], "", "", []
    if re.match(r"(?i)[a-z][a-z0-9+.-]+://", what):
        if hub := github(what):
            owner, repo, ref, at = hub
            try:
                entries, commit = from_zip(fetch(f"https://codeload.github.com/{owner}/{repo}/zip/{ref}"), True)
            except Bad as e:
                raise Bad(f"{e}. If the branch has a / in its name, take the link of the commit instead") if "/tree/" in what and "404" in str(e) else e
            for e in entries:                   # all of it lies in one folder, called after the repository
                e.name = e.name.partition("/")[2]
            entries = [e for e in entries if e.name]
            where += [f"GitHub, {owner}/{repo}" + (f", folder {at}" if at else "")]
            where += [f"commit {commit}", f"to read it there: https://github.com/{owner}/{repo}/tree/{commit}" + (f"/{quote(at)}" if at else "")] if commit else ["GitHub did not say which commit this is"]
        else:
            blob, at = fetch(what), ""
            entries, _ = from_zip(blob)
            seal, where = hashlib.sha256(blob).hexdigest(), [f"a zip from {clean(urlsplit(what).hostname, 80)}"]
    else:
        path, at = Path(what), ""
        if path.is_dir():
            entries, dropped = from_folder(path)
            where = [f"the folder {path}"]
        elif path.is_file():
            if path.stat().st_size > DOWNLOAD:
                raise Bad(f"that file is larger than {size(DOWNLOAD)}, which is the most")
            blob = path.read_bytes()
            entries, _ = from_zip(blob)
            seal, where = hashlib.sha256(blob).hexdigest(), [f"the file {path}"]
        else:
            raise Bad(f"there is no folder or file {clean(what)}" + (". A link has to begin with https://" if re.match(r"(www\.)?[\w-]+\.\w+/", what) else ""))
    mine, more, outside = choose(entries, at)
    if beside:
        beside.mkdir(parents=True, exist_ok=True)
        for left in beside.glob(".coming-*"):       # from one that was cut off, by a power failure say. Not from one that is at it now
            if time.time() - left.lstat().st_mtime > 86400:
                shutil.rmtree(left, ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix=".coming-", dir=beside, ignore_cleanup_errors=True) as temp:
        folder = Path(temp) / "add-on"
        folder.mkdir()
        unpack(mine, folder)
        p = inspect(folder)
        p.where, p.commit, p.seal, p.dropped, p.outside = where, commit, seal, more or dropped, outside
        yield p


def inspect(folder):
    """Reads the unpacked files the way TerpPilot will. Nothing of it runs."""
    try:
        name = tomllib.loads((folder / "addon.toml").read_text("utf-8-sig")).get("name")
        if isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
            folder = folder.rename(folder.with_name(proper(name)))
    except (OSError, ValueError, RecursionError):
        pass                                    # manifest says it better
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")     # Python would print lines of the add-on as they are
            m = extras.manifest(folder)
            prints = extras.prints(folder)
            used, never = extras.needs(folder, prints)
    except (RecursionError, MemoryError, TypeError) as e:
        raise Bad(f"its files are written in a way that cannot be read ({type(e).__name__})")
    wrong = [*never] + [f"it can {extras.MAY[k][0]} ({k}: {at}), and its addon.toml does not say so" for k, at in used.items() if k not in m["may"]]
    wrong += [f"{x.relative_to(folder).as_posix()} is Python with a name that is not in plain letters, so it can look like another file" for x in sorted(folder.rglob("*")) if x.suffix.casefold() == ".py" and not x.relative_to(folder).as_posix().isascii()]
    if not recipe.is_one(m) and not (folder / "addon.py").is_file():
        wrong.append("it has no addon.py")
    files = {x.relative_to(folder).as_posix(): x.stat().st_size for x in sorted(folder.rglob("*")) if x.is_file()}
    unread = [f for f in files if not f.casefold().endswith(".py") and f != "addon.toml" or f == "test.py"]
    runs = {f: "" if f.casefold().endswith(PROGRAMS) else ", a program or script, whatever it is called" for f in unread if f.casefold().endswith(PROGRAMS) or f != "test.py" and begins(folder / f, RUNS)}
    return Parcel(folder=folder, name=m["name"], about=m, used=used, wrong=wrong, files=files, unread=unread, runs=runs, prints=prints)


def clash(name):
    """Why it cannot have that name here."""
    return [f"TerpPilot has a part called {name} of its own"] if name in hosts.ADDONS or name == "all" else [f"an add-on called {name} comes with TerpPilot"] if (SHIPPED / name).exists() else []


def asks(m):
    """What it may do, {permission: in words}, with what can do the most harm first. The sites by their names."""
    return dict(sorted(((k, clean(says, 4000)) for k, says in zip(m["may"], extras.may(m))), key=lambda x: WORST.index(x[0]) if x[0] in WORST else -1))


def describe(p, wrong):
    """First what is wrong and what it may do, then what nobody read, then the rest."""
    m = p.about
    tell(f"{p.name} {clean(m['version'], 40)}", True)
    tell(f"It says it is by {clean(m['author'], 80)}. Anybody can write that.", True)
    tell(f"In its own words: {clean(m['about'], 600)}", True)
    for what in ("author", "about"):
        if odd := mixed(m[what]):
            tell(f"CAREFUL: \"{clean(odd, 60)}\" is written with letters of two alphabets, so it may not be the word it looks like.", True)
    if turned := [f for f in p.files if f.casefold().endswith(".py") and re.search("[\u202a-\u202e\u2066-\u2069]", (p.folder / f).read_text("utf-8", "replace"))]:
        tell(f"CAREFUL: {clean(', '.join(turned))} has hidden signs in it that turn the writing around, so an editor may show other code than the one that runs.", True)
    tell()
    if wrong:
        tell("WRONG, so TerpPilot does not take it:")
        some([clean(w) for w in wrong])
        tell()
    if m["may"]:
        tell("When it is on, it may:")
        for k, says in asks(m).items():
            tell(f"  {says} ({k})" + (f": {clean(p.used[k], 160)}" if k in p.used else "" if k == "private" or recipe.is_one(m) else ": nothing in its Python shows what for"), True)
            if k == "programs":
                tell("      With that it can do nearly everything on this PC that you can.")
    else:
        tell("It asks for nothing: it can look at each sentence you say to TerpPilot, answer, and ask you things.")
    if recipe.is_one(m):
        tell()
        tell("It has no Python, only words for your AI model. That does this when you say something like")
        some([f"{clean(x)}" for x in m["say"]])
        tell("and what needs your yes still asks for it:")
        some([clean(x, 600) for x in recipe.lines(m)])
    if p.runs:
        tell()
        tell(f"PROGRAMS OR SCRIPTS beside it, {len(p.runs)}, which were NOT read. Look at them yourself, or leave it alone:")
        some([f"{f}, {size(p.files[f])}{why}" for f, why in p.runs.items()])
    if calm := [f for f in p.unread if f not in p.runs]:
        tell()
        tell("Not read either, because it is not Python that TerpPilot loads:")
        some([f"{f}, {size(p.files[f])}" + (" (runs only if you check the add-on with kit.py)" if f == "test.py" else "") for f in calm])
    if m.get("options"):
        tell()
        tell("What you can set once it is on, and what it is until then:")
        some([f"{k}: {clean(options.shown(o['is']), 100)}. {clean(o['about'], 120)}" + (f" (one of {clean(', '.join(map(options.shown, o['one_of'])), 200)})" if "one_of" in o else "") for k, o in m["options"].items()])
    tell()
    for at, line in enumerate(p.where):
        tell(("From " if not at else "     ") + clean(line, 400), True)
    if p.seal:
        tell(f"sha256 of the zip: {p.seal}")
    tell(f"{many(len(p.files), 'file')}, {size(sum(p.files.values()))}")
    if p.dropped:
        tell(f"Left out: {clean(', '.join(p.dropped))}", True)
    if p.outside:
        tell(f"Left out: {many(p.outside, 'file')} beside the add-on's folder")
    tell()
    tell(f"{many(len(wrong), 'thing')} wrong with it, see above." if wrong else "Nothing wrong was found. That is no proof that it is harmless: read its files, or ask somebody you trust to.")
    return not wrong


# ---- what the settings say --------------------------------------------------------------
def listed(name):
    """Does the user's setup say it is on?"""
    return name in parts.read()["addons"].get("extra", [])


def sure(question):
    print(question + " Type yes: ", end="", flush=True)
    try:
        return input().strip().casefold() == "yes"
    except EOFError:
        tell()
        return False


def move(a, b):
    """The whole folder or nothing. A virus scanner may be looking at it, so it gets some tries."""
    if os.path.lexists(b):
        raise Bad(f"{b} is there already")
    b.parent.mkdir(parents=True, exist_ok=True)
    for left in range(9, -1, -1):
        try:
            return os.rename(a, b)
        except PermissionError:
            if not left:
                raise Bad(f"{a.name} cannot be moved, because another program is using it. Close that, or TerpPilot, and try again")
            time.sleep(.1)


def away(name):
    """Where one that goes is kept."""
    base = OWN.parent / "addons-removed" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}"
    return next(p for n in range(1000) if not os.path.lexists(p := base.with_name(base.name + (f"-{n}" if n else ""))))


# ---- the five ------------------------------------------------------------------------------
def those():
    found = [(place, f.parent) for place in (SHIPPED, OWN) for f in sorted(place.glob("*/addon.toml"))]
    on = parts.read()["addons"].get("extra", [])
    for place, folder in found:
        try:
            m = extras.manifest(folder)
            why = extras.changed(OWN.parent, folder.name, extras.prints(folder)) if folder.name in on else ""
        except (Bad, TypeError, RecursionError) as e:
            tell(f"{clean(folder.name, 60)}: cannot be used. {clean(e)}", True)
            continue
        state = "off" if folder.name not in on else f"does not run: {clean(why, 160)}" if why else "on"
        tell(f"{folder.name} {clean(m['version'], 40)}, {state}. {clean(m['about'], 160)} By {clean(m['author'], 80)}" + (", comes with TerpPilot" if place == SHIPPED else ""), True)
        tell("    " + (f"It may {', '.join(asks(m).values())}" if m["may"] else "It asks for nothing"), True)
    for name in on:
        if name not in {f.name for _, f in found}:
            tell(f"{clean(name, 60)}: data/setup.toml says it is on, and it is not there")
    if not found:
        tell("There are none.")
    tell()
    tell(f"On and off: {SETTINGS}, under Add-ons.")
    return True


def read(what):
    with looked_at(what) as p:
        here = Path(what).resolve() == (SHIPPED / p.name).resolve()       # the one that comes with TerpPilot itself
        good = describe(p, p.wrong + ([] if here else clash(p.name)))
    if good and not here:
        tell(f"Nothing was changed. To get it, type: {ME} get \"{what}\"")
    return good


def state(there):
    """What lies there now, to see later whether it still does. None: nothing."""
    try:
        return extras.prints(there) if os.path.lexists(there) else None
    except (Bad, OSError):
        return "something that cannot be read"


def compare(p, there):
    """An older or newer one is there. What is different, as far as it can be known? False: nothing."""
    try:
        was = extras.prints(there)
    except Bad:
        was = {}
    if was == p.prints:
        return False
    try:
        m = extras.manifest(there)
    except (Bad, TypeError, RecursionError):
        m = {}
    tell(f"You have {p.name} already, version {clean(m.get('version', 'unknown'), 40)}. This one is {clean(p.about['version'], 40)}.", True)
    if m and m["author"] != p.about["author"]:
        tell(f"ANOTHER AUTHOR: yours is by {clean(m['author'], 80)}, this one by {clean(p.about['author'], 80)}.", True)
    more = [says for k, says in asks(p.about).items() if k not in m.get("may", []) or k == "sites" and p.about["sites"] != m["sites"]]
    if m and more:
        tell(f"NEW: it also wants to {', '.join(more)}.", True)
    diff = [(f, "new" if f not in was else "gone" if f not in p.prints else "changed") for f in sorted({*was, *p.prints}) if was.get(f) != p.prints.get(f)]
    for f, how in diff[:40]:
        tell(f"  {how:8}{clean(f, 160)}", True)
    if len(diff) > 40:
        tell(f"  and {len(diff) - 40} more")
    tell()
    return True


def get(what, yes=False):
    with looked_at(what, OWN) as p:
        if not describe(p, p.wrong + clash(p.name)):
            tell("So it was not taken. Nothing was changed.")
            return False
        there, data = OWN / p.name, OWN.parent / "addons-data" / p.name
        was = state(there)
        old = was is not None
        if old and not compare(p, there):
            tell(f"You have exactly this {p.name} already. Nothing was changed.")
            return True
        if listed(p.name) and not extras.changed(OWN.parent, p.name, p.prints):        # then it would run at the next start, and nobody switched this one on
            tell(f"{p.name} still counts as switched on from before, so this one would run without being asked about.")
            tell(f"Switch it off in TerpPilot's settings first, or take {p.name} out of extra in data/setup.toml. Nothing was changed.")
            return False
        if data.is_dir() and not old:
            tell(f"An add-on called {p.name} was here before, and this one gets what that one kept. If it is another one, move this folder away first: {data}")
        if not yes and not sure(f"Put it in {there}? It stays off until you switch it on." + (f" The one you have goes to {OWN.parent / 'addons-removed'}." if old else "")):
            tell("Nothing was changed.")
            return False
        if state(there) != was:
            raise Bad(f"{there} changed in the meantime, so it was left as it is. Start again")
        kept, came = away(p.name) if old else None, False
        try:
            old and move(there, kept)
            move(p.folder, there)
            came = True
            if extras.prints(there) != p.prints:
                raise Bad("what arrived is not what was read. Did a virus scanner take a file out?")
        except BaseException:
            if came:                            # also when it could not be read back at all
                try:
                    move(there, p.folder)
                except (Bad, OSError):
                    tell(f"The new {p.name} could not be taken out again. It is in {there}, and it is not known to be whole.")
                    kept and tell(f"The one you had is in {kept}.")
            if kept and os.path.lexists(kept) and not os.path.lexists(there):
                try:
                    move(kept, there)
                except (Bad, OSError):
                    tell(f"The {p.name} you had could not be put back. It is in {kept}.")
            raise
    tell(f"{p.name} is in {there}.")
    if kept:
        tell(f"The one you had is in {kept}.")
    tell(f"It is off{', also if the old one was on' if old else ''}. To switch it on{' again' if old else ''}:")
    tell(f"  1. Open {SETTINGS}")
    tell(f"  2. Under Add-ons, switch on {p.name}. It says once more what it may do, and asks you.")
    tell(f"To get rid of it: {ME} remove {p.name}")
    return True


def pack(name):
    folder = next((place / name for place in (OWN, SHIPPED) if re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name) and (place / name / "addon.toml").is_file()), None)
    if not folder:
        raise Bad(f"there is no add-on called {clean(name, 60)}")
    if Path.cwd().is_relative_to(folder.resolve()):
        raise Bad("go to another folder first: the zip would end up in the add-on itself")
    entries, dropped = from_folder(folder)
    own = [e for e in entries if e.name.split("/")[0].casefold() != "data"]         # what it kept while it was tried out is nobody else's business
    dropped += ["data"] * (len(own) < len(entries))
    mine, _, _ = choose(own)
    out = io.BytesIO()
    with tempfile.TemporaryDirectory(prefix="share-") as temp:
        to = Path(temp) / "add-on"
        to.mkdir()
        unpack(mine, to)
        p = inspect(to)
        if p.wrong:
            tell("WRONG:")
            some([clean(w) for w in p.wrong])
            tell("No zip was made.")
            return False
        if p.name != name:
            raise Bad(f"addon.toml says name = \"{clean(p.name)}\". It has to be the folder's name")
        version = p.about["version"]
        if not re.fullmatch(r"[0-9A-Za-z]([\w.+-]{0,28}[\w+-])?", version, re.A):
            raise Bad(f"the version \"{clean(version, 60)}\" cannot be part of a file name. Take one such as 1.0")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:       # not squeezed: that comes out differently from one Python to the next
            for f in sorted(p.files):
                i = zipfile.ZipInfo(f"{name}/{f}", (1980, 1, 1, 0, 0, 0))
                i.create_system, i.external_attr = 3, (stat.S_IFREG | 0o644) << 16
                z.writestr(i, (p.folder / f).read_bytes())
    blob, path = out.getvalue(), Path.cwd() / f"{name}-{version}.zip"
    try:
        with open(path, "xb") as f:
            f.write(blob)
    except FileExistsError:
        if not path.is_file() or path.read_bytes() != blob:
            raise Bad(f"{path.name} is here already and holds something else. Raise the version in addon.toml, or move that file away")
    with looked_at(str(path)) as again:         # as the one who gets it will see it
        if again.prints != p.prints or again.wrong:
            raise Bad(f"{path.name} does not hold what it should. Do not hand it out")
    tell(f"{path}, {size(len(blob))}. In it:")
    for f, n in p.files.items():
        tell(f"  {f}, {size(n)}")
    if dropped:
        tell(f"Left out: {clean(', '.join(sorted(dropped)))}")
    tell()
    tell(f"sha256: {hashlib.sha256(blob).hexdigest()}")
    tell("Tell people that number as well, somewhere else than beside the zip. They see it when they read or get it.")
    tell("Is there nothing in these files that is only yours, such as a key, a name or a folder of your PC?")
    if clash(name) and folder.parent != SHIPPED:
        tell(f"Nobody can use it under this name, though: {clash(name)[0]}.")
    tell(f"This only read the code. python kit/kit.py check {name} also runs its test.")
    return True


def remove(name):
    folder = OWN / name
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name) or not os.path.lexists(folder):
        raise Bad(f"{name} comes with TerpPilot. Switch it off in the settings instead" if clash(name) else f"there is no add-on called {clean(name, 60)} in data/addons")
    if listed(name):
        raise Bad(f"{name} is switched on. Switch it off in TerpPilot's settings first, or take it out of extra in data/setup.toml")
    to, data = away(name), OWN.parent / "addons-data" / name
    if not sure(f"Take {name} out of data/addons? It is kept in {to.parent}."):
        tell("Nothing was changed.")
        return False
    move(folder, to)
    if os.path.lexists(folder) or not os.path.lexists(to):
        raise Bad(f"{name} is still there")
    tell(f"{name} is out of the way, in {to}. Delete that folder when you are sure.")
    tell(f"To have it back: {ME} get \"{to}\"")
    tell(f"What it kept for itself stays, in {data}." if data.is_dir() else "It had kept nothing in data/addons-data.")
    return True


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = p.add_subparsers(dest="do", required=True, metavar="list|read|get|pack|remove")
    does.add_parser("list")
    for do, what in (("read", "what"), ("get", "what"), ("pack", "name"), ("remove", "name")):
        q = does.add_parser(do)
        q.add_argument("what", metavar="FOLDER|ZIP|LINK" if what == "what" else "NAME")
        do == "get" and q.add_argument("--yes", action="store_true", help="do not ask. What is wrong is refused all the same")
    a = p.parse_args(argv)
    if a.do != "list":
        a.what = a.what.strip(' "')             # Windows leaves a quote behind when a path in quotes ends with a backslash
    try:
        return 0 if (those() if a.do == "list" else get(a.what, a.yes) if a.do == "get" else dict(read=read, pack=pack, remove=remove)[a.do](a.what)) else 1
    except (Bad, parts.Wrong) as e:
        tell(f"No: {clean(e, 600)}", True)
    except OSError as e:
        tell("No: " + (f"{clean(e.filename, 300)}: " if e.filename else "") + clean(e.strerror or e, 200))
    except KeyboardInterrupt:
        tell("Stopped.")
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
