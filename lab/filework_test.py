"""media.py without ffmpeg and without a recording: which file is meant, which moment, and what lies in a zip. Everything in a folder of its own.

    python lab/filework_test.py
"""
from here import LAB, ROOT, SCRATCH
import os, shutil, sys, threading, time, types, zipfile
from unittest import mock
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import media, pc
RUN, good = Path(SCRATCH) / "filework", []
def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(ok is True); print("PASS" if ok is True else "FAIL", name, why or ("" if ok is True else repr(ok)[:300]), flush=True)
def refuses(f):
    try: return f()
    except pc.Trouble: return True

class Host:
    """What host.py gives, as far as it is needed here."""
    data, said, yes = RUN, "", staticmethod(lambda: True)
    push = log = say = lambda s, *a, **k: None
    def approve(s, *a): return s.yes()
class Files:
    how, places = "", {}
    def __init__(s): s.dirty = set()
    def find(s, *a, names_only=False): return [], 0, []
shutil.rmtree(RUN, ignore_errors=True); (RUN / "obs").mkdir(parents=True)
host = Host(); host.system = types.SimpleNamespace(found=[], fresh=0, files=Files()); host.system.whole = lambda: host.system.found
m = media.Media(host, RUN / "obs"); m.marked = lambda w: ([], None)
def done():
    j = m.jobs[-1]; assert j.over.wait(20), "it did not end"
    return j

# ---- a name in another alphabet
for n, name in enumerate(("Интервью", "会議 2", "Größe", "newest")):
    (RUN / "obs" / f"{name}.mp4").write_text(name, "utf-8"); os.utime(RUN / "obs" / f"{name}.mp4", (time.time() - 900 + n, time.time() - 900 + n))
check("a name in another alphabet is that file, and not his newest recording", lambda: [m.named(x).stem for x in ("Интервью", "会議 2.mp4", "größe")] == ["Интервью", "会議 2", "Größe"])
check("one that is not there is said, and nothing else is taken", lambda: refuses(lambda: m.named("Отчёт")))
check("\"the last video\" still is the newest", lambda: [m.named(x).stem for x in ("the last video", "recording")] == ["newest"] * 2)

for name in ("clip.mp4", "demo.mov", "demo.mp4"): (RUN / "obs" / name).write_text(name)
os.utime(RUN / "obs" / "clip.mp4", (1000, 1000))
host.system.found = [str(RUN / "obs" / "demo.mp4")]
check("two recordings of the same name with different endings stay two when joined", lambda: [p.name for p in m.pick(dict(file=["Demo.MOV", "demo.mp4"]), True)] == ["demo.mov", "demo.mp4"])
check("clip.mp4 names a file, even when another recording is newer", lambda: m.named("clip.mp4").name == "clip.mp4")
check("a named clip cannot fall back to the latest or to another ending", lambda: all(refuses(lambda: m.named(name)) for name in ("clip.mov", "demo.mkv", "my video.mp4")))
check("a number and a name cannot join a clip to itself", lambda: refuses(lambda: m.pick(dict(file=["1", "Demo.MP4"]), True)))
other = RUN / "clip.mp4"; other.write_text("another recording")
host.system.found = [str(other)]
check("the same basename in two folders needs a full path", lambda: refuses(lambda: m.named("clip.mp4")))
check("full paths can distinguish those two recordings", lambda: m.pick(dict(file=[str(other), str(RUN / "obs" / "clip.mp4")]), True) == [other, RUN / "obs" / "clip.mp4"])
alias = RUN / "other.mov"; os.link(other, alias)
check("two hard links cannot join a clip to itself", lambda: refuses(lambda: m.pick(dict(file=[str(other), str(alias)]), True)))
with mock.patch.object(media, "probe", side_effect=AssertionError("already probing")):
    check("a queue cannot start a join whose inputs now coincide", lambda: refuses(lambda: m.edit(types.SimpleNamespace(after=None), {}, [other, alias])))
host.system.found = []
indexed = RUN / "cafe\u0301.mp4"; indexed.write_text("match")
hits = [(str(p), 1, 0) for p in (other, RUN / "obs" / "demo.mov", indexed)]
with mock.patch.object(host.system.files, "find", return_value=(hits, len(hits), [])) as find:
    check("an index result still needs the exact name and ending", lambda: m.named("CAFÉ.mp4") == indexed and refuses(lambda: m.named("clip.mov")))
    check("an explicit file name never asks about document contents", lambda: all(call.kwargs.get("names_only") for call in find.call_args_list))
    find.return_value = hits + [hits[-1]], len(hits) + 1, []
    check("duplicate index entries for one path count once", lambda: m.named("CAFÉ.mp4") == indexed)
    find.return_value = hits, len(hits) + 1, []
    check("a short index list cannot rule out a second exact match", lambda: refuses(lambda: m.named("CAFÉ.mp4")))

# ---- moments the way they are said
check("\"1 minute 30\" is not one minute", lambda: [media.clock(x) for x in ("1 minute 30", "1m30", "1 minute and 30", "1h30", "2 hours 5 minutes 10")] == [90, 90, 90, 5400, 7510] or media.clock("1 minute 30"))
check("\"1:20 min\" is not twenty minutes", lambda: [media.clock(x) for x in ("1:20 min", "1:20s", "1:05:10")] == [80, 80, 3910])
check("\"1:20 h\" is an hour and twenty minutes, and not eighty seconds", lambda: [media.clock(x) for x in ("1:20 h", "1:20 hours", "1:05:10 h")] == [4800, 4800, 3910] or media.clock("1:20 h"))
check("what it says itself it understands", lambda: [media.clock(media.spoken(x)) for x in (45, 80, 600, 7500)] == [45, 80, 600, 7500])
check("and all the others as before", lambda: [media.clock(x, 600) for x in (80, "80", "1:20", "1m20s", "2 minutes", "-30", "-1:20", "-1 minute 30", "end", "2 minutes and 5 seconds", ".5s")] == [80, 80, 80, 80, 120, 570, 520, 510, 600, 125, .5])

# ---- two of the same name in one zip
for x in "ab": (RUN / x / "notes").mkdir(parents=True); (RUN / x / "report.pdf").write_text(x); (RUN / x / "notes" / "one.txt").write_text(x)
def packed(*files):
    host.system.found = [str(RUN / f) for f in files]; m.serve(dict(act="zip", file="all", name="both")); j = done(); shutil.rmtree(RUN / "out", ignore_errors=True)
    with zipfile.ZipFile(j.files[0]) as z: z.extractall(RUN / "out")
    j.files[0].unlink()
    return {p.relative_to(RUN / "out").as_posix(): p.read_text() for p in (RUN / "out").rglob("*") if p.is_file()}
check("two files of the same name from two folders are both there after unpacking", lambda: (lambda x: x == {"report.pdf": "a", "report 2.pdf": "b"} or x)(packed("a/report.pdf", "b/report.pdf")))
check("two folders of the same name as well", lambda: (lambda x: x == {"notes/one.txt": "a", "notes 2/one.txt": "b"} or x)(packed("a/notes", "b/notes")))
check("one folder is as it was", lambda: (lambda x: x == {"a/report.pdf": "a", "a/notes/one.txt": "a"} or x)(packed("a")))

# ---- clips he stopped while it asked
gate = threading.Event(); host.yes = lambda: gate.wait(20) or True; host.said = ""
m.planned = dict(at=time.time(), src=RUN / "gone.mp4", said="", how={}, words=[], keep=[(0, 9)], whole=9, few=False, parts=[(0, 5, "one")], faces={}, busy=set(), made=set())
m.serve(dict(act="clips", go=True)); j = m.jobs[-1]; end = time.time() + 20
while j.state != "needs_you" and time.time() < end: time.sleep(.01)
j.stop(); gate.set(); done()
check("stopped while it asked: the clips can still be made afterwards", lambda: j.state == "stopped" and not m.planned["busy"] and m.waiting()[1] == [1] and m.serve(dict(act="clips", go=True)) == "On it"); done()

# ---- the names it can put back, when the disk is full or the power goes while they are written
m.kept = dict(made=["a.mp4"], renames=[["old", "new"]]); m.keep(); (RUN / "before").unlink(missing_ok=True); os.link(m.book, RUN / "before"); was = m.book.read_bytes(); m.kept["made"].append("b.mp4"); m.keep()
check("the list of what it made and renamed is replaced as a whole, never written over", lambda: (RUN / "before").read_bytes() == was and media.Media(host, RUN / "obs").kept["made"] == ["a.mp4", "b.mp4"])

# ---- sound files put together, and a PC without ffmpeg
def says(f):
    try: return f()
    except pc.Trouble as e: return str(e)
real = media.probe, media.Job.ffmpeg; ran = []; (RUN / "songs").mkdir(); songs = [RUN / "songs" / x for x in ("one.mp3", "two.mp3", "film.mp4")]; [p.write_text("x") for p in songs]; host.system.found = [str(p) for p in songs]
media.probe = lambda p: dict(path=str(p), seconds=5 if "joined" in Path(p).name else 2.5, size=9, video=".mp4" in str(p), sound="mp3", w=0, h=0, fps="0/1", rate=0, even=True, same=[("mp3",)])
def ffmpeg(job, args, *a): ran.append(args); Path(args[-1]).write_text("made")
media.Job.ffmpeg = ffmpeg; m.serve(dict(act="edit", file=["1", "2"])); j = done()
check("two sound files make one, and no picture is looked for in them", lambda: (j.state, [p.name for p in j.files]) == ("done", ["one - joined.mp3"]) and j.result.startswith("The sound is ready") and ":v:0" not in " ".join(ran[0]) or (j.state, j.result, ran))
r = says(lambda: m.serve(dict(act="edit", file=["film", "two"]))); check("a film and a song are not joined: said at once", lambda: "two.mp3 is only sound" in r or r)
media.probe, media.Job.ffmpeg = real; was, os.environ["PATH"] = os.environ["PATH"], str(RUN)
check("no ffmpeg on this PC: it says so", lambda: "needs ffmpeg" in says(lambda: m.serve(dict(act="edit", file="film", speed=2)))); os.environ["PATH"] = was

# ---- what a crash or a power cut left behind in the middle of a video
left, now = RUN / "obs" / ".terp-media-abcd1234", RUN / "obs" / ".terp-media-efgh5678"
for d in (left, now): d.mkdir(); (d / "joined.mp4").write_bytes(b"x" * 99)
for p in (left / "joined.mp4", left): os.utime(p, (time.time() - 2 * 86400,) * 2)          # the recording in it is as old as the folder
some = [RUN / "obs" / f"{n}.mp4" for n in ("Интервью", "Größe")]; inside = []
with mock.patch.object(media, "probe", lambda p: dict(seconds=5, sound=True, video=True)), mock.patch.object(m, "right", lambda *a: dict(seconds=10)), mock.patch.object(m, "plan", lambda *a: ()), \
     mock.patch.object(m, "join", lambda *a: None), mock.patch.object(m, "make", lambda job, e, i, source, tmp: (inside.append((tmp.parent, tmp.is_dir())), ("Ready.", []))[1]):
    m.edit(types.SimpleNamespace(after=None), dict(speed=2), some)
for _ in range(100): time.sleep(.05 * left.exists())          # it may go beside the work
check("the next video takes away what a crash left in his folder, and nothing that is in use or his", lambda: inside == [(RUN / "obs", True)] and not left.exists() and (now / "joined.mp4").exists() and all(p.exists() for p in some) and [p.name for p in (RUN / "obs").glob(".terp*")] == [now.name] or [p.name for p in (RUN / "obs").iterdir()])

# ---- "stop" in the moment in which Windows starts a program for it
import subprocess, workers
started, box = [], []
def starts(line, **more): started.append(subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)); hasattr(started[-1], "_handle") or setattr(started[-1], "_handle", started[-1].pid); m.jobs[-1].stop(); return started[-1]
with mock.patch.object(workers, "bundle", lambda: box), mock.patch.object(workers, "end", lambda b: [p.kill() for p in b]), \
     mock.patch.dict(sys.modules, win32job=types.SimpleNamespace(AssignProcessToJobObject=lambda b, h: b.append(started[-1]))), \
     mock.patch.object(media, "subprocess", types.SimpleNamespace(Popen=starts, DEVNULL=subprocess.DEVNULL, PIPE=subprocess.PIPE)):
    begin = threading.Event(); j = m.job("Cut", lambda job: begin.wait(20) and job.ffmpeg([], 1, "Cutting")); begin.set()
    check("stopped just as its program was being started: that one ends as well", lambda: j.over.wait(5) and j.state == "stopped" and started[-1].wait(5) != 0)
    started[-1].kill()

print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
