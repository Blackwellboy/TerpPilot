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


def ranked(paths: list[str], words: list[str]) -> tuple[list[str], int]:
    """What is called exactly that comes first, then the newest: "harbor" is Harbor, not a newer harbor_old. And how many are called exactly that."""
    want = " ".join(words)
    loose = re.sub(r"\ba (?=.)", "", want)          # "notes for a trip" may be Notes for trip, if nothing has the "a" as well. Plan A is not Plan
    def same(p: str) -> float:
        n = os.path.basename(p)
        full, stem = (" ".join(split(x)) for x in (n, os.path.splitext(n)[0]))
        if stem in (want, loose) and stem != full and os.path.isdir(p):
            return .5                               # only a file has an ending: the folder Dock.v2 comes after one that is called Dock
        return 2 if want in (full, stem) else int(loose == stem or re.sub(r"\ba (?=\S+ )", "", want) == full)      # "notes for a trip pdf", but Plan A.pdf is not Plan.pdf
    def at(p: str) -> float:
        try:
            return os.stat(p).st_mtime
        except OSError:
            return 0
    all = sorted(((same(p), at(p), p) for p in paths), reverse=True)
    return [p for _, _, p in all[:8]], sum(0 < s == all[0][0] for s, _, _ in all)


def find(said: str, kind: str, show: Callable[[str, bool], bool], home: Path | None = None, stopped: Callable[[], bool] = lambda: False) -> str:
    """show(path, inside): shows it in the file manager, or goes into the folder. False if it could not."""
    home = home or Path.home()
    words = [w for w in split(re.sub(r"^\s*a\s", "", said, flags=re.I)) if w not in ("the", "my", "file", "files")]
    folder = kind == "folder" or len(words) > 1 and words[-1] in ("folder", "folders")      # "the harbor folder" is a folder called Harbor
    if folder and len(set(words) - {"a"}) > 1:              # but "folder A" may be called just that
        words = [w for w in words if w not in ("folder", "folders")]
    sought = [w for w in words if w != "a"][:6]         # an "a" only tells which of them it is
    if not sought:
        raise Trouble("say which words are in the name")
    hits = search(sought, folder, home, stopped=stopped)
    if not hits:
        return f"No {'folder' if folder else 'file'} in the home folder has {' and '.join(sought)} in its name."
    best, exact = ranked(hits[:5000], words)
    goes = folder and (exact == 1 or len(hits) == 1)            # going into a folder changes nothing. A file is only shown
    shown = show(best[0], goes)
    where = "" if not shown else "The first is open in the file manager." if goes else "The first has exactly that name and is shown in the file manager." if exact else "The newest is shown in the file manager."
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
