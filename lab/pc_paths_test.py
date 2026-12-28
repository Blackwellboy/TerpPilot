"""Folders and drives as they are on other PCs: Documents that are a whole drive or a server's share, a user folder moved by a link, moved screenshots, names in other alphabets.

    python lab/pc_paths_test.py

Everything happens in a temporary folder. No model, no network, no window, and nothing on the PC changes.
"""
import contextlib, os, sys, tempfile, time, types, winreg, zipfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent / "src")]
import _winapi

good = total = 0


def check(name, ok, seen=""):
    global good, total
    total, good = total + 1, good + bool(ok)
    print(("ok    " if ok else "FAIL  ") + name + (f": {seen}" if not ok else ""), flush=True)


@contextlib.contextmanager
def put(thing, **new):
    """Stand-ins, for a moment."""
    had = {n: getattr(thing, n) for n in new}
    for n, x in new.items():
        setattr(thing, n, x)
    try:
        yield
    finally:
        for n, x in had.items():
            setattr(thing, n, x)


def drives():
    """Documents that are a drive of their own, or the share of a server."""
    import system
    old, rows = time.time() - 9e4, {}
    for root in ("D:\\", "\\\\server\\bob$\\"):
        rows |= {root: [("tax.pdf", "pdf", 10, old, old), ("Bills", "folder", 0, old, old)], root + "Bills": [("rent.pdf", "pdf", 10, old, old)]}
    with put(system.Files, scan=staticmethod(lambda d, only=None: rows.get(d, [])), watch=lambda self, root: None), put(system.tidy, index=lambda *a, **k: []):
        for root, called in (("D:\\", "a drive"), ("\\\\server\\bob$", "a share")):
            files = system.Files(dict(documents=[Path(root)]), wait=0, used="nowhere")
            files.used.all = dict
            hits = [os.path.basename(p) for p, *_ in files.find("rent", "pdf", "documents")[0]] + [os.path.basename(p) for p, *_ in files.find("tax")[0]]
            check(f"files are found when Documents is {called}", hits == ["rent.pdf", "tax.pdf"], hits)
            rows[str(Path(root))].append(("new.pdf", "pdf", 5, old, old))
            files.dirty.add(str(Path(root)))
            check(f"and a new one is seen there, {called}", files.find("new", "pdf")[1] == 1, files.dirs)
            files.close()
    check("a folder is not in one that only begins like it", system.under("D:\\folder\\a", "D:\\folder") and system.under("D:\\folder", "D:\\folder") and not system.under("D:\\folder2", "D:\\folder"))


def linked(tmp):
    """His user folder lies on another drive, and where Windows looks for it is a link."""
    there, link = tmp / "other drive/Bob", tmp / "Users Bob"
    (there / "AppData/Roaming").mkdir(parents=True)
    (there / "Stuff").mkdir()
    (there / "package.json").write_text("{}")
    (tmp / "dots").mkdir()
    real = os.path.realpath
    try:
        _winapi.CreateJunction(str(there), str(link))
        _winapi.CreateJunction(str(tmp / "dots"), str(there / ".aws"))
    except OSError:                             # a disk without links: then it is only told that they are there
        def fake(p, *, strict=False, had=os.path.realpath):
            p = had(p)
            for a, b in ((link, there), (there / ".aws", tmp / "dots")):
                p = str(b) + p[len(str(a)):] if system_under(p, str(a)) else p
            return p
        real = fake
    with put(os.path, realpath=real):
        his(there, link)


def system_under(p, folder):
    return (os.path.normcase(p) + "\\").startswith(os.path.normcase(folder) + "\\")


def his(there, link):
    import tidy
    with put(Path, home=classmethod(lambda cls: link)):
        check("his whole user folder is not tidied, also when it is a link", (tidy.off_limits(link) or "").startswith("Windows"), tidy.off_limits(link))
        check("a folder in there is, and what lies beside it makes it no project", not tidy.off_limits(link / "Stuff"), tidy.off_limits(link / "Stuff"))
        had = os.environ["APPDATA"]
        os.environ["APPDATA"] = str(link / "AppData/Roaming")
        try:
            check("what programs keep there is Windows' own", tidy.windows_own(link / "AppData/Roaming"))
        finally:
            os.environ["APPDATA"] = had
        import workers
    check("an agent never reads his app data through the link", workers.private(workers.real(str(link / "AppData/Roaming/x.txt"))), workers.PRIVATE[0])
    check("nor what one link in there leads to", workers.private(workers.real(str(link / ".aws/config"))))
    check("but his own files, yes", not workers.private(workers.real(str(link / "Stuff/x.txt"))))
    check("and its own folder is where it really writes", workers.inside(workers.real(str(link / "TerpPilot/job/a.txt")), workers.WORK), workers.WORK)


def moved(tmp):
    """Where Windows says that pictures of the screen and recordings go."""
    import system
    for x in ("Home/Pictures", "OneDrive/Images/Captures d'écran", "OneDrive/Images/Screenshots", "Films/OBS"):
        (tmp / x).mkdir(parents=True)
    said = {"My Pictures": tmp / "OneDrive/Images", "My Video": tmp / "Films", "{B7BEDE81-DF94-4682-A7D8-57A52620B86F}": tmp / "OneDrive/Images/Captures d'écran"}

    def value(key, name):
        if name not in said:
            raise FileNotFoundError(name)
        return str(said[name]), 2
    real = types.SimpleNamespace(**{n: getattr(winreg, n) for n in dir(winreg) if not n.startswith("__")})
    real.QueryValueEx = value
    with put(Path, home=classmethod(lambda cls: tmp / "Home")), put(system, winreg=real):
        at = system.places()
        check("screenshots are looked for where Windows puts them", tmp / "OneDrive/Images/Captures d'écran" in at["screenshots"], at["screenshots"])
        check("new ones still go into the folder of TerpPilot", at["screenshots"][0] == tmp / "OneDrive/Images/TerpPilot", at["screenshots"])
        check("recordings are found in Videos that were moved", at.get("recordings") == [tmp / "Films/OBS"], at.get("recordings"))
        del said["{B7BEDE81-DF94-4682-A7D8-57A52620B86F}"]
        at = system.places()["screenshots"]
        check("without a word from Windows it is the usual one", at[0].name == "TerpPilot" and tmp / "OneDrive/Images/Screenshots" in at, at)


def carried(tmp):
    """From a folder that is a link to another drive, with the same letter in front."""
    import system
    a, b, real = tmp / "from/report.txt", tmp / "to/report.txt", os.rename
    a.parent.mkdir(), b.parent.mkdir(), a.write_text("the text")

    def rename(x, y):
        if str(x).startswith(str(a.parent)):
            raise OSError(18, "The system cannot move the file to a different disk drive", str(x), 17, str(y))
        real(x, y)
    me = types.SimpleNamespace(halt=False, found=[str(a)], every=[], files=types.SimpleNamespace(dirty=set()), whole=lambda: [])
    did, why = [], ""
    with put(os, rename=rename):
        try:
            system.System.carry(me, str(a), str(b), True, did)
        except Exception as e:
            why = repr(e)
    check("a file moves over a link to another drive", not why and b.is_file() and b.read_text() == "the text" and not a.exists() and did, why or did)


def alphabets(tmp):
    import media
    names = [tmp / x for x in ("отпуск.mp4", "Übung.mp4", "newest.mp4", "cafe\u0301 tour.mp4")]
    for p in names:
        p.write_bytes(b"x")
    me = types.SimpleNamespace(found=[], kept=dict(made=[]), recordings=lambda: names[2::-1] + names[3:], system=None)
    for said, want in (("отпуск", names[0]), ("the Übung video", names[1]), ("the last video", names[2]), ("the caf\u00e9 video", names[3])):
        got = media.Media.named(me, said)
        check(f"{ascii(said)} is the right video", got == want, ascii(got.name))


def zips(tmp):
    import tidy
    path = tmp / "deep.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("a" * 240 + ".txt", "a")

    def too_long(*a, **k):
        raise FileNotFoundError(2, "No such file or directory")
    for broken, word in ((too_long, "too long"), (lambda *a, **k: (_ for _ in ()).throw(zipfile.BadZipFile("bad")), "damaged")):
        with put(zipfile.ZipFile, extract=broken):
            try:
                said = str(tidy.unzip(str(path)))
            except tidy.Trouble as e:
                said = str(e)
        check(f"a zip that cannot be unpacked says why: {word}", word in said, said)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp = Path(os.path.realpath(tmp))
    for n, test in enumerate((linked, moved, carried, alphabets, zips)):         # linked comes first: workers.py looks where the user folder is when it is loaded
        (at := tmp / str(n)).mkdir()
        try:
            test(at)
        except Exception as e:
            check(test.__name__, False, repr(e))
    try:
        drives()
    except Exception as e:
        check("drives", False, repr(e))
print(f"{good}/{total}")
sys.exit(good != total)
