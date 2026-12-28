"""What a power cut leaves of a video job: its working folder goes when the next one starts, and nothing else beside his recordings does. No ffmpeg, no window.

    python lab/media_left_test.py
"""
import os, stat, sys, tempfile, threading, time, types
from pathlib import Path
from unittest import mock
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import media
HOME = Path(tempfile.mkdtemp(prefix="media-left-")); OBS, TEMP, AWAY = HOME / "obs", HOME / "temp", HOME / "away"
for f in (OBS, TEMP, AWAY): f.mkdir()
tempfile.tempdir = str(TEMP)                # the real temp folder is not looked at
DAY, bad = 86400, []


def check(name, ok, seen=""): print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True); ok or bad.append(name)
def until(ok, wait=20):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.01)
    return bool(ok())
def aged(path, days): os.utime(path, (time.time() - days * DAY,) * 2)
def room(name, *files, at=OBS, days=3):
    """A working folder with these files in it, all of this age."""
    d = at / name; d.mkdir()
    for f in files: (d / f).write_text("x"); aged(d / f, days)
    aged(d, days); return d
def whole(d, *files): return d.is_dir() and sorted(os.listdir(d)) == sorted(files)
def stays(name, d, *files):
    media.leftovers(OBS); check(name, whole(d, *files), os.listdir(d) if d.is_dir() else "gone")


def goes():
    ours = [room(".terp-media-abcd_123", "list.txt", "joined.mp4", "graph.txt", "s.ass"), room(".terp-media-one_file", "graph.txt"), room(".terp-media-onlysoun", "list.txt", "joined.mp3"),
            room(".terp-media-intemp_1", "s.ass", at=TEMP), room("terp-media-intemp_2", "graph.txt", "s.ass", at=TEMP), room(".terp-media-justover", "joined.mp4", days=1.01)]
    media.leftovers(OBS)
    check("old working folders go, in both places", not any(d.exists() for d in ours), [d.name for d in ours if d.exists()])


def names():
    for n in ("terp-media-abcd1234", ".terp-media-abcd123", ".terp-media-abcd12345", ".terp-media-ABCD1234", ".terp-media-abcd-123", ".terp-media-", "x.terp-media-abcd1234", ".terp-media-abcd1234 copy", "My edits"):
        stays(f"another name stays: {n}", room(n, "joined.mp4"), "joined.mp4")
    stays("in the temp folder too", room("terp-media-abcd12345", "joined.mp4", at=TEMP), "joined.mp4")
    f = OBS / ".terp-media-afile_01"; f.write_text("x"); aged(f, 3)
    loose = [OBS / n for n in ("~a1b2c3 demo.mp4", "joined.mp4", "list.txt", "demo.mp4")]
    for x in loose: x.write_text("x"); aged(x, 30)
    media.leftovers(OBS)
    check("a file with such a name stays", f.is_file()); check("~ files and his recordings stay", all(x.is_file() for x in loose))


def contents():
    stays("one file more, and all of it stays", room(".terp-media-foreign1", "joined.mp4", "holiday.mp4"), "joined.mp4", "holiday.mp4")
    stays("a name in capitals is not ours", room(".terp-media-capital1", "Joined.mp4"), "Joined.mp4")
    d = room(".terp-media-folder_1", "joined.mp4"); (d / "s.ass").mkdir(); aged(d / "s.ass", 3)
    stays("a folder in it, even with a name of ours", d, "joined.mp4", "s.ass")
    stays("an empty one stays", room(".terp-media-empty_01"))


def ages():
    stays("not yet a day old", room(".terp-media-young_01", "joined.mp4", days=.98), "joined.mp4")
    d = room(".terp-media-newest_1", "joined.mp4", "list.txt"); aged(d / "list.txt", .1)
    stays("the newest file counts, not the oldest", d, "joined.mp4", "list.txt")
    stays("a time in the future", room(".terp-media-future_1", "joined.mp4", days=-5), "joined.mp4")


def links():
    (AWAY / "joined.mp4").write_text("x"); aged(AWAY / "joined.mp4", 3)
    for n, way in ((".terp-media-junction", "junction"), (".terp-media-symlink1", "symlink")):
        try:
            if way == "junction":
                import _winapi; _winapi.CreateJunction(str(AWAY), str(OBS / n))
            else: os.symlink(AWAY, OBS / n, target_is_directory=True)
            if not os.lstat(OBS / n).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT: raise OSError("this system does not show it as a link")
        except OSError as e: print(f"     no real {way} here: {e!r}"); continue
        media.leftovers(OBS)
        check(f"a {way} stays, and so does what it leads to", os.path.lexists(OBS / n) and (AWAY / "joined.mp4").is_file())
    # the same with stand-ins, for a PC that may not make links
    look = os.lstat
    def marked(path, *a, **k):
        s = look(path, *a, **k)
        return types.SimpleNamespace(st_mode=s.st_mode, st_mtime=s.st_mtime, st_file_attributes=s.st_file_attributes | stat.FILE_ATTRIBUTE_REPARSE_POINT) if str(path).endswith(which) else s
    d = room(".terp-media-linked_1", "joined.mp4", "s.ass")
    for which in ("linked_1", "s.ass"):
        with mock.patch.object(os, "lstat", marked): stays(f"marked as a link: {which}", d, "joined.mp4", "s.ass")
    media.leftovers(OBS); check("and without the mark it goes", not d.exists())


def busy():
    d = room(".terp-media-running1", "joined.mp4"); media.RUNNING.add(d.name)
    stays("the folder of a running job stays, however old", d, "joined.mp4")
    media.RUNNING.discard(d.name); media.leftovers(OBS); check("and goes once that job is over", not d.exists())
    d = room(".terp-media-inuse_01", "joined.mp4", "list.txt"); f = open(d / "joined.mp4", "rb")
    try: stays("a video that another program has open: all of it stays", d, "joined.mp4", "list.txt")
    finally: f.close()


def errors():
    media.leftovers(HOME / "not there"); check("no such folder is no error", True)
    d, e = room(".terp-media-locked_1", "joined.mp4"), room(".terp-media-locked_2", "joined.mp4"); drop = os.unlink
    def no(path, *a, **k):
        if "locked_1" in str(path): raise PermissionError(5, "no")
        return drop(path, *a, **k)
    with mock.patch.object(os, "unlink", no): media.leftovers(OBS)
    check("one that cannot be removed does not keep the next", d.exists() and not e.exists())


def jobs():
    """A real edit and a real run of clips, with stand-ins for what needs ffmpeg."""
    host = types.SimpleNamespace(data=HOME, log=lambda *a, **k: None); m, seen = media.Media(host, OBS), {}
    info = dict(seconds=10, sound="aac", video=True, w=1920, h=1080)
    def make(job, e, i, *rest): tmp = rest[4]; seen.update(tmp=tmp, there=tmp.is_dir(), kept=tmp.name in media.RUNNING); return "Your video is ready.", []
    job, a, b = types.SimpleNamespace(after=None, files=[], lead="", note=lambda *a: None), OBS / "a.mp4", OBS / "b.mp4"
    for f in (a, b): f.write_text("x")
    go, slow = threading.Event(), media.leftovers
    def late(*x): go.wait(20); slow(*x)
    plan = dict(src=a, how={}, parts=[(0, 5, "one")], keep=[(0, 10)], whole=10, words=[], faces={}, busy={1}, made=set())
    for what, run, where, form in (("an edit", lambda: m.edit(job, {"small": True}, [a]), TEMP, ".terp-media-"), ("a join", lambda: m.edit(job, {"small": True}, [a, b]), OBS, ".terp-media-"), ("a clip", lambda: m.cut(job, plan, [1]), TEMP, "terp-media-")):
        go.clear(); seen.clear()
        old = [room(f".terp-media-job_{len(what):04}", "joined.mp4"), room(f"terp-media-job_{len(what):04}", "s.ass", at=TEMP)]
        with mock.patch.multiple(media, probe=lambda p: dict(info), leftovers=late), mock.patch.multiple(m, make=make, join=lambda *a: None, right=lambda *a: dict(info)):
            run()
        tmp = seen["tmp"]
        check(f"{what}: works in its own folder, known as running", seen["there"] and seen["kept"] and tmp.parent == where and tmp.name.startswith(form) and len(tmp.name) == len(form) + 8, seen)
        check(f"{what}: that folder is gone and forgotten after it", not tmp.exists() and not media.RUNNING, media.RUNNING)
        check(f"{what}: it did not wait for the cleaning", all(d.exists() for d in old))
        go.set(); check(f"{what}: which then removes the old ones", until(lambda: not any(d.exists() for d in old)))
    with mock.patch.object(media, "probe", side_effect=RuntimeError("no video")):
        was = set(os.listdir(TEMP))
        try: m.edit(job, {"small": True}, [a])
        except RuntimeError: pass
        check("a video that cannot be read leaves no folder", set(os.listdir(TEMP)) == was and not media.RUNNING)
    with mock.patch.multiple(media, probe=lambda p: dict(info), leftovers=lambda *a: None), mock.patch.object(m, "make", side_effect=RuntimeError("ffmpeg")):
        try: m.edit(job, {"small": True}, [a])
        except RuntimeError: pass
        check("nor does an edit that fails", not media.RUNNING and set(os.listdir(TEMP)) == was)


for f in (goes, names, contents, ages, links, busy, errors, jobs): f()
tempfile.tempdir = None
media.shutil.rmtree(HOME, ignore_errors=True)
print(f"{len(bad)} failed" + (": " + "; ".join(bad) if bad else "")); sys.exit(bool(bad))
