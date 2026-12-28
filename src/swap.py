"""Puts a new version in the place of this one, and takes it back by itself if the new one does not come up. renew.py gets the new version, checks it and tries it; this is only the switch.

All of it is in .update, beside src: new/ holds the files that change, old/ what stood there before, plan.json what is to be done and how far it is, and a copy of this file does it.
One file after the other is replaced, each in one step, so there is never a moment without something to start. Whatever was cut off (the power, a crash) is settled at the next start,
before anything of the program is loaded: start.py asks settle(). Then either all of the old version is there or all of the new one.

    ready -> switching -> trying -> done        the new one said in time that it is up
                      \\--------\\-> back        and here all files are as before

The next version reads the plan that this one wrote, so its words stay as they are. Only what comes with Python is used here: the program's own packages may be what is broken.
"""
import contextlib
import ctypes
import hashlib
import json
import msvcrt
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

HIDE = 0x08000000               # no console window
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateFileW.restype = k.OpenProcess.restype = ctypes.c_void_p
k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
k.CloseHandle.argtypes, k.WaitForSingleObject.argtypes = [ctypes.c_void_p], [ctypes.c_void_p, ctypes.c_uint32]
k.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4


class Held(Exception):
    """Another program holds a file open."""


class Changed(Held):
    """A user's replacement must stay put, with both update copies available."""


def full(e):
    return isinstance(e, OSError) and (e.errno == 28 or getattr(e, "winerror", 0) in (39, 112))


# ---- the plan --------------------------------------------------------------
def write(path, text):
    """Whole or not at all, also when the power goes. On a full disk the room that was put aside for this is used."""
    room, left = path.with_name("room"), 20
    for last in not room.exists(), True:
        part, mine = path.with_name(f"{path.name}.{os.urandom(8).hex()}.part"), False
        try:
            with open(part, "x", encoding="utf-8") as f:
                mine = True
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            while True:
                try:
                    os.replace(part, path)
                    mine = False
                    return
                except PermissionError:             # a virus scanner or the program itself reads the old one just now
                    if not left:
                        raise
                    left -= 1
                    time.sleep(.1)
        except OSError as e:
            if last or not full(e):
                raise
            room.unlink()
        finally:
            if mine:                               # never unlink a concurrent writer's part
                with contextlib.suppress(OSError):
                    part.unlink()


def usable(plan):
    """A damaged primary must not hide a usable spare. In particular, fresh files have no original to restore."""
    if not isinstance(plan, dict):
        return False
    state = plan.get("state")
    if state not in ("ready", "switching", "trying", "done", "back"):
        return False
    if state == "ready" and type(plan.get("pid")) is not int:
        return False
    if state == "back" and not isinstance(plan.get("why"), str):
        return False
    if state == "done" and not isinstance(plan.get("note"), str):
        return False
    groups = ("files", "gone", "fresh")
    for group in groups:
        if not isinstance(plan.get(group), list):
            return False
        for name in plan[group]:
            if not isinstance(name, str) or not name or "\\" in name or ":" in name or any(x in ("", ".", "..") for x in name.split("/")):
                return False
    files, gone, fresh = plan["files"], plan["gone"], plan["fresh"]
    if len(set(fresh)) != len(fresh) or not set(fresh) <= set(files) or len({f.casefold() for f in files + gone}) != len(files) + len(gone):
        return False
    if (files or gone or state not in ("ready", "back")) and not (isinstance(plan.get("to"), str) and plan["to"]):
        return False

    def digest(value):
        return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)

    # Older versions wrote no hashes, then just "before". New switches also record the original bytes and each installed file.
    current = any(k in plan for k in ("bytes", "installed", "checkout"))
    for key in ("before", "bytes"):
        if key not in plan and not current:
            continue
        hashes = plan.get(key)
        if not isinstance(hashes, dict) or set(hashes) != set(files + gone):
            return False
        if {f for f, h in hashes.items() if h is None} != set(fresh) or any(h is not None and not digest(h) for h in hashes.values()):
            return False
    if plan.get("checkout") and (not isinstance(plan["checkout"], list) or len(plan["checkout"]) != 2 or not all(isinstance(x, str) for x in plan["checkout"])):
        return False
    if "retired" in plan and "installed" not in plan:
        return False
    if state == "ready" and "installed" in plan:
        return False
    if "installed" in plan or current and state in ("switching", "trying", "done"):
        for key, names in (("installed", files), ("retired", gone)):
            if key == "retired" and key not in plan:   # earlier switchers did not record these identities
                continue
            stamps = plan.get(key)
            if not isinstance(stamps, dict) or set(stamps) != set(names):
                return False
            for f, s in stamps.items():
                if not isinstance(s, list) or len(s) != 4 or not all(type(n) is int for n in s[:3]) or not digest(s[3]):
                    return False
                if key == "retired" and s[3] != plan["bytes"][f]:
                    return False
    return True


def read(home):
    for name in ("plan.json", "spare.json"):
        try:
            plan = json.loads((home / name).read_text("utf-8"))
            if usable(plan):
                return plan
        except (OSError, ValueError, RecursionError):
            continue
    return None


def mark(home, plan, **new):
    plan.update(new)
    text = json.dumps(plan, indent=1)
    write(home / "plan.json", text)
    write(home / "spare.json", text)             # before the first file moves, two copies say how to put it back


@contextlib.contextmanager
def lock(home, wait=0):
    """True for the one who may touch the files now. Windows lets go of it when that program ends, however it ends."""
    f, mine, end = open(home / "lock", "a+b"), False, time.time() + wait
    try:
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                mine = True
            except OSError:
                if time.time() < end:
                    time.sleep(.1)
                    continue
            break
        yield mine
    finally:
        f.close()


def busy(home):
    with lock(home) as mine:
        return not mine


# ---- files -----------------------------------------------------------------
def same(data):
    """What two copies of a file have to agree in. Git may have changed how lines end."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def held(path):
    """Would Windows refuse to replace this file right now?"""
    h = k.CreateFileW(str(path), 0x00010000, 7, None, 3, 0x02000000, None)          # asks for the right to delete it, and shares everything
    if h in (None, ctypes.c_void_p(-1).value):
        return ctypes.get_last_error() in (32, 33)
    k.CloseHandle(h)
    return False


def twin(old, new):
    """The same file under a second name, which takes no room. Where the disk cannot do that, a copy."""
    new.parent.mkdir(parents=True, exist_ok=True)
    new.unlink(missing_ok=True)
    try:
        os.link(old, new)
    except OSError:
        shutil.copyfile(old, new)


def patient(do, path, wait=10):
    """A virus scanner or an editor holds a file for a moment. After that it is said which one it is."""
    end = time.time() + wait
    while True:
        try:
            return do()
        except PermissionError:
            if time.time() > end:
                raise Held(f"{path.name} is open in another program")
            with contextlib.suppress(OSError):
                os.chmod(path, 0o666)           # or it is only marked read-only
            time.sleep(.25)


def stamp(path):
    """A path can have a new owner even when the bytes are identical."""
    try:
        with path.open("rb") as f:
            info = os.fstat(f.fileno())
            return [info.st_dev, info.st_ino, info.st_mtime_ns, hashlib.file_digest(f, "sha256").hexdigest()]
    except FileNotFoundError:
        return None


def unchanged(at, expected):
    if stamp(at) != expected:
        raise Changed(f"{at.name} changed while I was waiting")


def retired(root, path):
    """Examine a retired file without following a link or junction on either side of the move."""
    here = root
    for name in path.relative_to(root).parts:
        here /= name
        try:
            info = here.lstat()
        except FileNotFoundError:
            return None
        kind = stat.S_ISREG if here == path else stat.S_ISDIR
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or not kind(info.st_mode):
            raise Changed(f"{here} is a link or the wrong kind of file. Move it aside and start TerpPilot again")
    return info


def put(new, path, check, fresh=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    for old in (path.parent / "__pycache__").glob(path.stem + ".*.pyc") if path.suffix == ".py" else ():
        with contextlib.suppress(OSError):
            old.unlink()
    def move():
        check()                                 # also on each retry after a sharing violation
        if fresh:
            os.rename(new, path)                # Windows refuses to overwrite a new arrival
        else:
            os.replace(new, path)
    patient(move, path)


def checkout(root, plan, finishing=False):
    """Never reset another branch or a newly staged change while recording a release."""
    expected = plan.get("checkout")
    if not expected:                              # a release archive, or an earlier plan
        return False
    def git(*args):
        return subprocess.run([plan["git"], "-C", str(root), *args], capture_output=True, stdin=subprocess.DEVNULL,
                              creationflags=HIDE, check=True, timeout=30).stdout.decode("utf-8", "replace").splitlines()
    try:
        actual = git("rev-parse", "HEAD", "--symbolic-full-name", "HEAD")
        if finishing and actual == [plan["commit"], expected[1]]:
            return True                          # a crash between the reset and the receipt
        if actual != expected:
            raise Held("the Git checkout changed during the update")
        git("diff", "--cached", "--quiet", "HEAD", "--")
    except (OSError, subprocess.SubprocessError, IndexError) as e:
        raise Held("the Git checkout changed or could not be checked") from e
    return False


def forth(home, plan):
    """Back up files to be replaced. Retire the others in a single move to old/."""
    root, before, installed = home.parent, {}, {}
    for f in plan["files"] + plan["gone"]:
        at = root / f
        before[f] = stamp(at)
        if f in plan.get("before", {}) and (same(at.read_bytes()) if before[f] else None) != plan["before"][f]:
            raise Held(f"{at.name} changed while I was waiting")
        if f in plan.get("bytes", {}) and (before[f][-1] if before[f] else None) != plan["bytes"][f]:
            raise Held(f"{at.name} changed while I was waiting")
        if f not in plan["fresh"]:
            if held(at):
                raise Held(f"{at.name} is open in another program")
            if f not in plan["gone"]:
                twin(at, home / "old" / f)
    for f in plan["files"]:
        installed[f] = stamp(home / "new" / f)
        if not installed[f]:
            raise Held(f"{Path(f).name} is missing from the update")
    checkout(root, plan)
    mark(home, plan, state="switching", installed=installed, retired={f: before[f] for f in plan["gone"]})
    for f in plan["files"]:
        at = root / f
        put(home / "new" / f, at, lambda: unchanged(at, before[f]), f in plan["fresh"])
    for f in plan["gone"]:
        at, was = root / f, home / "old" / f
        retired(root, was)
        was.parent.mkdir(parents=True, exist_ok=True)
        def retire():
            retired(root, at)
            retired(root, was)
            unchanged(at, before[f])
            os.rename(at, was)                  # old/ exists for this file only once the path is vacant
        patient(retire, at)


def back(home, plan, why):
    """Files still in new/ never moved. Only reverse a move that we can account for."""
    root = home.parent

    def check_original(path, name):
        # A consumed backup proves nothing by itself. Only the original contents
        # at the destination distinguish a completed restore from a lost copy.
        if retired(root, path) is None:
            raise Changed(f"the original for {name} is missing. Check .update/old/{name}")
        if "bytes" in plan:
            intact = hashlib.sha256(path.read_bytes()).hexdigest() == plan["bytes"][name]
        else:
            intact = "before" in plan and same(path.read_bytes()) == plan["before"][name]
        if not intact:
            raise Changed(f"I cannot verify the original for {name}. Check .update/old/{name}")

    if plan["state"] == "trying":
        # A late "up" after timeout must not commit a half-restored installation on the next start.
        mark(home, plan, state="switching")
    if plan["state"] != "ready":
        for f in plan["files"]:
            was, at, staged = home / "old" / f, root / f, home / "new" / f
            expected = plan.get("installed", {}).get(f)
            waiting = retired(root, staged)
            if waiting is not None:
                if expected is not None:
                    unchanged(staged, expected)
                    current = retired(root, at)
                    if current is not None and os.path.samestat(waiting, current):
                        raise Changed(f"{at.name} is still installed and also in .update/new")
                continue                        # never installed, or already moved back
            if f not in plan["fresh"] and retired(root, was) is None:
                check_original(at, f)
                continue                        # a previous recovery already restored this file
            if expected is None:
                raise Changed(f"I cannot verify who last changed {at.name}")
            if f in plan["fresh"]:
                if at.exists():
                    # Move back to its vacant staging slot. A repeated recovery sees it there.
                    patient(lambda: (unchanged(at, expected), os.rename(at, staged)), at)
            else:
                def restore():
                    check_original(was, f)
                    unchanged(at, expected)
                put(was, at, restore)
        for f in plan["gone"]:
            was, at = home / "old" / f, root / f
            old, current = retired(root, was), retired(root, at)
            if old is None:
                if current is None:
                    raise Changed(f"both {f} and its recovery copy .update/old/{f} are missing")
                continue                        # never retired, or already put back
            def original():
                if "retired" in plan and stamp(was) != plan["retired"][f]:
                    raise Changed(f"the recovery copy .update/old/{f} has changed")
            conflict = f"another file now occupies {f}. Move it aside and start TerpPilot again to finish undoing the update"
            if current:
                if old.st_ino and os.path.samestat(old, current):
                    original()
                    continue                    # an earlier switcher made hard links before removing files
                raise Changed(conflict)
            def vacant():
                if retired(root, at) is not None:
                    raise Changed(conflict)
                retired(root, was)
                original()
            try:
                put(was, at, vacant, fresh=True)
            except FileExistsError as e:        # a new arrival between the check and the Windows rename
                raise Changed(conflict) from e
    mark(home, plan, state="back", why=why)


def finish(home, plan):
    """The new one is up. Nothing in here may bring the old one back, and what did not get done is done at the next start."""
    if not any(k in plan for k in ("files", "gone", "fresh")):         # Git receipt only, no file moves
        plan.update(files=[], gone=[], fresh=[], before={}, bytes={}, installed={})
    note, told, moved = plan.get("note") or "", not plan.get("commit"), False
    with contextlib.suppress(OSError, subprocess.SubprocessError):          # git is gone or hangs: that is not tried twice
        for again in range(20 * (not told)):        # a git clone: git is told that this is the release now. Its files are that already. Another git program can be at work there for a moment
            try:
                if checkout(home.parent, plan, finishing=True):
                    told = True
                    break
            except Held:
                moved = True
                break
            told = not subprocess.run([plan["git"], "-C", str(home.parent), "reset", "--quiet", plan["commit"]], capture_output=True, stdin=subprocess.DEVNULL, creationflags=HIDE, timeout=60).returncode
            if told:
                break
            time.sleep(.25)
    if moved:
        note += " I left Git alone because its checkout changed or I could not check it. Run git status before updating again."
    elif not told:
        note += f" Git could not be told and takes the new files for changes of your own. Before the next update, run this in my folder: git reset {plan['commit'][:10]}."
    with contextlib.suppress(OSError):
        mark(home, plan, state="done", note=note)


# ---- who asks --------------------------------------------------------------
def up(home, version):
    """The program says that it is up, and which one it is. Nothing happens if nobody waits for that."""
    if (read(home) or {}).get("state") == "trying":
        write(home / "up", version)


def came(home, plan):
    with contextlib.suppress(OSError):
        return (home / "up").read_text("utf-8").strip() == plan["to"]
    return False


def settle(home):
    """Before anything of the program is loaded. True: start it. False: a switch is going on this minute, and that one starts it."""
    plan = read(home)
    if not home.is_dir() or plan and plan["state"] in ("done", "back"):
        return True
    with lock(home) as mine:
        plan = read(home)
        if not mine:
            if plan and plan["state"] == "trying":
                # A second click must not take the trial's place and report success for it.
                return os.environ.get("TERPPILOT_TRYING") == "1"
            return bool(plan) and plan["state"] in ("done", "back")
        if not plan:
            if (home / "old").exists():
                raise Changed("the update plan is damaged")
            return True
        if plan["state"] == "trying" and came(home, plan):
            finish(home, plan)
        elif plan["state"] not in ("done", "back"):
            back(home, plan, "it was cut off")
    return True


def begin(plan, root, **env):
    return subprocess.Popen(plan["start"], cwd=root, env=dict(os.environ, **env), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=0x00000200)


def born(pid):
    """When this program was started, in Windows' own count. 0 if it is gone."""
    h, at = k.OpenProcess(0x1000, False, pid), [ctypes.c_ulonglong() for _ in range(4)]
    if not h:
        return 0
    try:
        return at[0].value if k.GetProcessTimes(h, *map(ctypes.byref, at)) else 0
    finally:
        k.CloseHandle(h)


def ended(pid, wait):
    h = k.OpenProcess(0x00100000, False, pid)
    if not h:
        return True
    try:
        return k.WaitForSingleObject(h, int(wait * 1000)) == 0
    finally:
        k.CloseHandle(h)


def run(home):
    """The switch itself, in a program of its own. The one that is to be replaced ends once this one is there and it has finished what he is at."""
    root, why = home.parent, ""
    with lock(home, 10) as mine:
        plan = read(home)
        if not mine or not plan or plan["state"] != "ready":
            return
        # Windows gives the number of a program that has ended to the next one, and that may run for hours
        if plan.get("born", 0) in (0, born(plan["pid"])) and not ended(plan["pid"], 700):         # longer than leave() in renew.py takes. It goes on running, so nothing is changed and nothing started
            return back(home, plan, "I did not close in time")
        try:
            forth(home, plan)
            (home / "up").unlink(missing_ok=True)
            mark(home, plan, state="trying")
            p, end = begin(plan, root, TERPPILOT_TRYING="1"), time.time() + plan["wait"]
            while not came(home, plan) and p.poll() is None and time.time() < end:
                time.sleep(.1)
            if came(home, plan):
                return finish(home, plan)
            why = f"it did not come up within {plan['wait']} seconds" if p.poll() is None else "it ended right after its start"
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=HIDE)
        except Exception as e:                  # whatever it is: the old one is what works
            why = str(e) if isinstance(e, Held) else "the disk is full" if full(e) else f"the files could not be replaced ({type(e).__name__})"
        with contextlib.suppress(Exception):    # what does not work now is tried again by the start below, and that one can say so
            back(home, plan, why)
    begin(plan, root)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    if sys.argv[1:] == ["settle"]:              # update.cmd, before it does the same in its own way
        with contextlib.suppress(Exception):
            sys.exit(0 if settle(here) else 1)
        sys.exit(1)
    run(here)
