"""Files: finding them by name, the trash, room on the disks."""
from __future__ import annotations

import os
import re
import shutil
import stat
import time
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Callable

from ..core import Trouble, quote
from .commands import there, tool

SKIP = {"node_modules", "__pycache__", "venv", "site-packages", "snap", "lost+found"}


def fold(s: str) -> str:
    """Without capitals and accents: "Résumé" is found by "resume"."""
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c))


def split(s: str) -> list[str]:
    return re.findall(r"[^\W_]+", fold(s))


def walk(home: Path, seconds: float, stopped: Callable[[], bool] = lambda: False):
    """Everything below, the nearest first, until the time is over. Hidden things and other disks' insides are left out."""
    end, level = time.monotonic() + seconds, [str(home)]
    while level:
        below = []
        for at in level:
            if time.monotonic() > end or stopped():
                return
            try:
                with os.scandir(at) as all:
                    for e in all:
                        if e.name.startswith("."):
                            continue
                        try:
                            is_dir = e.is_dir(follow_symlinks=False)
                        except OSError:
                            continue
                        yield e.path, e.name, is_dir
                        if is_dir and e.name not in SKIP:
                            below.append(e.path)
            except OSError:
                pass
        level = below


def search(words: list[str], folder: bool, home: Path, seconds: float = 2, stopped: Callable[[], bool] = lambda: False) -> list[str]:
    """Paths whose own name has all of these words in it."""
    hits: dict[str, None] = {}
    def fit(name: str) -> bool:
        n = fold(name)
        return all(w in n for w in words)
    for path, name, is_dir in walk(home, seconds, stopped):
        if (is_dir or not folder) and fit(name):
            hits[path] = None
    # The index knows all of the disk, but not what is new since last night. It does not know that é is e.
    if (locate := there("plocate", "locate")) and all(w.isascii() for w in words):
        try:
            found = tool(locate, "-i", "-b", "-A", "-0", "-l", "5000", "--", *words, wait=3)
        except Trouble:                 # nothing found, or there is no index yet
            found = ""
        head = str(home) + "/"
        for p in found.split("\0"):
            if p.startswith(head) and "/." not in p and not SKIP & set(p[len(head):].split("/")) and p not in hits and fit(os.path.basename(p)) and os.path.lexists(p) and (not folder or os.path.isdir(p)):
                hits[p] = None
    return list(hits)


def ranked(paths: list[str], words: list[str], *, dotted: bool = False) -> tuple[list[str], int, bool]:
    """Best names, count tied at the best positive rank, and whether that rank matches the name."""
    want = " ".join(words)
    loose = re.sub(r"\bfor a ", "for ", want.removeprefix("a "))   # a plan, notes for a trip, but not Vitamin A notes
    def same(p: str) -> int:
        n = os.path.basename(p)
        full, stem = (" ".join(split(x)) for x in (n, os.path.splitext(n)[0]))
        if full == want:
            return 5                                # Plan A.pdf before Plan A.pdf.bak
        if full == loose:
            return 3
        if stem in (want, loose):
            if dotted or os.path.isdir(p):
                return 1                            # neither Plan A.pdf.bak nor the folder Dock.v2 has the exact name
            return 4 if stem == want else 2
        return 0
    def at(p: str) -> float:
        try:
            return os.stat(p).st_mtime
        except OSError:
            return 0
    all = sorted(((same(p), at(p), p) for p in paths), reverse=True)
    top = all[0][0] if all else 0
    return [p for _, _, p in all[:8]], sum(0 < s == top for s, _, _ in all), top >= 2


def find(said: str, kind: str, show: Callable[[str, bool], bool], home: Path | None = None, stopped: Callable[[], bool] = lambda: False) -> str:
    """show(path, inside): shows it in the file manager, or goes into the folder. False if it could not."""
    home = home or Path.home()
    tokens = split(said)
    words = [w for w in tokens if w not in ("the", "my", "file", "files")]
    folder = kind == "folder" or len(words) > 1 and words[-1] in ("folder", "folders")      # "the harbor folder" is a folder called Harbor
    if folder and len(words) > 1 and words != ["folder", "a"]:     # "folder A" may be called just that
        words = [w for w in words if w not in ("folder", "folders")]
    sought = [w for w in words if w != "a"][:6]         # an "a" only tells which of them it is
    if folder and words == ["a"] and tokens in (["a"], ["the", "a", "folder"]):
        sought = ["a"]
    if not sought:
        raise Trouble("say which words are in the name")
    hits = search(sought, folder, home, stopped=stopped)
    if sought == ["a"]:
        hits = [p for p in hits if fold(os.path.basename(p)) == "a"]   # never open an arbitrary folder containing a
    if not hits:
        return f"No {'folder' if folder else 'file'} in the home folder has {' and '.join(sought)} in its name."
    dotted = bool(re.search(r"\w\.\w", said))
    best, tied, exact = ranked(hits[:5000], words, dotted=dotted)
    # A partial hit can still be shown. Don't enter Plan for Plan A even if it is the only hit.
    single = len(hits) == 1 and ("a" not in words[1:] or "a" in split(os.path.basename(best[0])))
    goes = folder and (tied == 1 or single)
    if not exact and (dotted or any(re.fullmatch(r"v?\d+", w) for w in words)):
        goes = False  # Dock may enter Dock.v2, but Dock.v2 must not enter Dock.v20
    shown = show(best[0], goes)
    where = ""
    if shown:
        if goes:
            where = "The first is open in the file manager."
        elif exact:
            where = "The first has exactly that name and is shown in the file manager."
        else:
            where = "The first is shown in the file manager." if tied else "The newest is shown in the file manager."
    return f"Found {len(hits)}. " + (where + " " if where else "") + ", ".join(quote(os.fsencode(p.replace(str(home), "~", 1)).decode("utf-8", "replace")) for p in best)


# ---- the trash, as the freedesktop rules want it ----

def _home_trash() -> Path:
    from gi.repository import GLib
    return Path(GLib.get_user_data_dir()) / "Trash"         # GIO puts things there, too


def mounts() -> list[str]:
    """Disks that a person put in, and other places with files of theirs."""
    out = []
    try:
        lines = os.fsdecode(Path("/proc/self/mounts").read_bytes()).splitlines()
    except OSError:
        return out
    for line in lines:
        dev, at, kind, options, *_ = line.split(" ")
        at = re.sub(r"\\(\d{3})", lambda m: chr(int(m[1], 8)), at)
        if at.startswith(("/media/", "/run/media/", "/mnt/", "/home")) and kind not in ("autofs", "tmpfs", "overlay", "fuse.portal", "fuse.gvfsd-fuse", "nfs", "nfs4", "cifs", "fuse.sshfs") and "ro" not in options.split(","):
            out.append(at)
    return out


def bins() -> list[Path]:
    """Every trash of this user. One that belongs to somebody else, or is a link to elsewhere, is left alone."""
    me, out = os.getuid(), []
    for t in [_home_trash()] + [Path(m) / n for m in mounts() for n in (f".Trash-{me}", f".Trash/{me}")]:
        try:
            s = os.lstat(t)
        except OSError:
            continue
        if stat.S_ISDIR(s.st_mode) and s.st_uid == me and (t.name != str(me) or not t.parent.is_symlink()) and t not in out:
            out.append(t)
    return out


def _inside(t: Path, kind: str) -> list[Path]:
    at = t / kind
    try:
        return [] if at.is_symlink() else list(at.iterdir())
    except OSError:
        return []


def trashed() -> int:
    return sum(len(_inside(t, "files")) for t in bins())


def empty(stopped: Callable[[], bool] = lambda: False) -> int:
    """Deletes what is in the trash. Gives how many things went."""
    n = trashed()
    for t in bins():
        for f in _inside(t, "files"):
            if stopped():
                break
            _delete(f)
            if not os.path.lexists(f):
                (t / "info" / (f.name + ".trashinfo")).unlink(missing_ok=True)
        for i in _inside(t, "info"):
            if not stopped() and i.suffix == ".trashinfo" and not os.path.lexists(t / "files" / i.stem):
                i.unlink(missing_ok=True)
        try:
            (t / "directorysizes").unlink(missing_ok=True)
        except OSError:
            pass
    left = trashed()
    if left:
        raise Trouble(f"{left} of {n} things in the trash could not be deleted")
    return n


def _delete(f: Path) -> None:
    def again(call, path, _):           # a folder without the right to write in it
        try:
            os.chmod(os.path.dirname(path), 0o700)
            if os.path.isdir(path) and not os.path.islink(path):
                os.chmod(path, 0o700)
            if call in (os.open, os.scandir, os.lstat):
                shutil.rmtree(path, ignore_errors=True)
            else:
                call(path)
        except OSError:
            pass
    try:
        if f.is_dir() and not f.is_symlink():
            shutil.rmtree(f, onerror=again)
        else:
            f.unlink()
    except OSError:
        pass


def trash(path: str | Path) -> Callable[[], None]:
    """Gives the way back."""
    from gi.repository import Gio, GLib
    p = Path(os.path.abspath(Path(path).expanduser()))
    if not os.path.lexists(p):
        raise Trouble("that file is not there")
    if p == Path.home() or p in Path.home().parents or os.path.ismount(p):
        raise Trouble("I don't put that in the trash. It is a whole disk or home folder")
    before = {i for t in bins() for i in _inside(t, "info")}
    try:
        Gio.File.new_for_path(str(p)).trash(None)
    except GLib.Error as e:
        if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_SUPPORTED):
            raise Trouble("there is no trash on that disk, so I left the file where it is") from None
        if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.PERMISSION_DENIED):
            raise Trouble("you are not allowed to remove that file") from None
        raise Trouble("that could not be put in the trash") from None
    if os.path.lexists(p):
        raise Trouble("that is still where it was")
    new = [i for t in bins() for i in _inside(t, "info") if i not in before and _origin(i, t) == p]

    def back() -> None:
        if os.path.lexists(p):
            raise Trouble("something else has that name now")
        if len(new) != 1:
            raise Trouble("I did not find it in the trash any more")
        lies = new[0].parent.parent / "files" / new[0].name.removesuffix(".trashinfo")
        try:
            os.rename(lies, p)
            new[0].unlink(missing_ok=True)
        except OSError:
            raise Trouble("it could not be taken out of the trash") from None
    return back


def _origin(info: Path, t: Path) -> Path | None:
    try:
        m = re.search(r"^Path=(.*)$", os.fsdecode(info.read_bytes()), re.M)
    except OSError:
        return None
    if not m:
        return None
    at = os.fsdecode(urllib.parse.unquote_to_bytes(os.fsencode(m[1])))
    top = t.parent if t.name.startswith(".Trash-") else t.parent.parent
    return Path(at) if at.startswith("/") else top / at


def size(n: float) -> str:
    """As the file managers count: a thousand, not 1024."""
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.1f} {unit}" if n < 10 and unit in ("GB", "TB") else f"{n:.0f} {unit}"
        n /= 1000
    return ""


def disk() -> str:
    out, seen = [], set()
    for name, at in [("The disk with your files", str(Path.home()))] + [(os.path.basename(m) or m, m) for m in mounts() if m.startswith(("/media/", "/run/media/", "/mnt/"))]:
        try:
            dev, u = os.stat(at).st_dev, shutil.disk_usage(at)
        except OSError:
            continue
        if dev not in seen and u.total:
            seen.add(dev)
            out.append(f"{name} has {size(u.free)} free of {size(u.total)}.")
    if not out:
        raise Trouble("I can't see how much room there is")
    return " ".join(out[:6])
