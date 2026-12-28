"""undo.py: what "undo that" puts back, what it leaves alone, and what it says about the rest.

    python lab/undo_test.py plain                                 the words and the files, no window
    TERPPILOT_LAB=undoing python lab/aside.py lab/undo_test.py       the same, then a practice app and a practice page on the hidden desktop

Nothing here is his: files in a folder of its own, a stand-in for the sound, the clipboard and the settings. The brain is a script.
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, shutil, sys, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import host, memory, native, pc, reflex, system, undo
from pilot import TerpPilot
ROOT, good = Path(SCRATCH + "/undo"), []


def check(name, f):
    t = time.perf_counter()
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("PASS" if ok else "FAIL", f"{name:66}{1000 * (time.perf_counter() - t):6.0f} ms", why, "" if ok or why else "| it said: " + str(said[-1:])[:260], flush=True); return ok


class Script:                       # the brain: it writes what the test tells it
    def __init__(s): s.lines, s.asked = [], 0
    def ask(s, prompt, on_text=None, picture=None):
        s.asked += 1
        if not s.lines: raise RuntimeError("the model was needed")
        now = s.lines.pop(0)
        if callable(now[0]): return now[0](on_text)
        text = "\n".join(json.dumps(x) for x in now) + "\n"; on_text(text); return text
    def drop(s): return False


class Clip:
    def __init__(s): s.past, s.now = [], ("nothing", 0)
    def look(s): return ("text", s.past[0]) if s.past else ("nothing", "")
    def text(s, t): s.past.insert(0, t); s.now = "text", len(t)
    def files(s, x): s.got = x
    def close(s): pass
class Volume:
    def __init__(s): s.v, s.m = .5, 0
    def GetMute(s): return s.m
    def SetMute(s, m, _): s.m = int(m)
    def GetMasterVolume(s): return s.v
    def SetMasterVolume(s, v, _): s.v = v
class Sound:
    def __init__(s): s.now, s.v, s.m = "a", Volume(), Volume()
    def all(s, flow=0): return [(i, n, i == s.now) for i, n in (("a", "Speakers"), ("b", "Headphones"))]
    def use(s, i): s.now = i
    def apps(s): return [(os.getpid(), s.v)]
    def mic(s): return s.m


shutil.rmtree(ROOT, True); D = ROOT / "files"
for p in ("Downloads/report.pdf", "Downloads/photo.png", "Downloads/song.mp3", "Documents/keep.txt"):
    (D / p).parent.mkdir(parents=True, exist_ok=True); (D / p).write_text(p)
FILES = dict(downloads=[D / "Downloads"], documents=[D / "Documents"], pictures=[D / "Pictures"], screenshots=[D / "Pictures"], recordings=[D / "obs"])
said, asked, answer, his = [], [], [True], [20, False]
pc.volume = lambda: tuple(his); 
def sound(act, to=None): his[:] = [his[0] if to is None else int(to), act == "mute"] if act in ("mute", "unmute", "volume") else [his[0] + dict(louder=10, quieter=-10)[act], False]
pc.sound = sound


class Session:                      # what the host needs of the app
    push = staticmethod(lambda **m: None); log = staticmethod(lambda *a, **k: None); hands = None; state = "live"; hush = False
    data = ROOT / "data"; speak = staticmethod(lambda t: None)
    def approve(s, what, item=""): asked.append(what); return answer[0]
    def __init__(s, hands=None, desktop=None):
        import app
        s.hands, s.desktop = hands, desktop or types.SimpleNamespace(current=lambda: None, numbers={}, front=None, windows=lambda: [], describe=lambda w=None: "", allowed=lambda p: False, open=None, seen={}, rolling=lambda: False)
        s.notes, s.timers = pc.Notes(ROOT / "memory.md"), pc.Timers(ROOT / "timers.json", lambda *a: None)
        s.terppilot = TerpPilot(hands, Script(), s.approve, lambda k, **f: k == "repair" and print("      repair:", f["why"][:200]))
        s.host = s.terppilot.host = host.Host(s); s.sys = s.host.addons["system"] = system.System(s.host, Clip(), Sound(), object(), FILES, wait=0)
        s.host.addons["memory"] = s.terppilot.memory = memory.Memory(s.host)
        real = app.Session; mine = types.SimpleNamespace(terppilot=s.terppilot, notes=s.notes, timers=s.timers, data=s.data)
        s.terppilot.services = {do: lambda a, w, f=f: f(mine, a, w) for do, f in dict(pc=real.pc, timer=real.timer, feedback=real.feedback).items()}
    def go(s, text, *turns):        # one request; turns: what the brain writes, one list of steps for each time it is asked
        s.terppilot.brain.lines = [list(t) for t in turns]; r = s.terppilot.run(text, s.desktop.current(), 8, s.desktop); said.append(r["say"] + " " * bool(r.get("why")) + str(r.get("why") or "")); time.sleep(.05); return r
    def steps(s, *steps): return s.go("a request of his", [*steps, dict(do="done", say="ok")], [dict(do="done", say="ok")])


# ---- without a window ----------------------------------------------------------
def names(): return sorted(str(p.relative_to(D)).replace("\\", "/") for p in D.rglob("*") if p.is_file())
S = Session(); go = S.go; start = names(); sysdo = lambda **a: dict(a, do="sys")
def files(order, *steps): S.sys.found = [str(D / "Downloads" / n) for n in ("photo.png", "report.pdf", "song.mp3")]; S.sys.fresh = time.time(); return S.go(order, [*steps, dict(do="done", say="ok")])

check("move a file, undo that", lambda: files("move that to my documents", sysdo(act="file", n=1, how="move", to="documents"))["status"] == "done" and "Documents/photo.png" in names() and go("undo that")["status"] == "done" and names() == start)
check("rename a file, undo that", lambda: files("rename that to cat", sysdo(act="file", n=1, how="rename", to="cat")) and "Downloads/cat.png" in names() and go("undo that") and names() == start)
check("three files into a new folder: all of them, and the folder goes", lambda: files("move them all to documents slash trip", sysdo(act="file", n="all", how="move", to="documents/trip")) and "Documents/trip/song.mp3" in names() and go("put it back") and names() == start and not (D / "Documents/trip").exists())
def his_file():
    files("move that to my documents", sysdo(act="file", n=1, how="move", to="documents")); (D / "Downloads/photo.png").write_text("a new one of his"); r = go("undo that")
    ok = (D / "Downloads/photo.png").read_text() == "a new one of his" and (D / "Documents/photo.png").exists() and "photo.png" in r["say"]; os.remove(D / "Downloads/photo.png"); os.rename(D / "Documents/photo.png", D / "Downloads/photo.png"); return ok
check("another file has that name now: neither is touched, and he hears it", his_file)
def his_move():
    files("move that to my documents", sysdo(act="file", n=1, how="move", to="documents")); os.rename(D / "Documents/photo.png", D / "Downloads/photo.png"); r = go("undo that"); return names() == start and "back" not in r["say"].split(".")[0].replace("back already", "")
check("he put it back himself: nothing happens, and nothing is claimed", his_move)
S.terppilot.past = undo.Past()
check("delete a file, undo that: out of the Recycle Bin again", lambda: files("delete that", sysdo(act="file", n=1, how="delete")) and "Downloads/photo.png" not in names() and go("undo that") and names() == start and (D / "Downloads/photo.png").read_text() == "Downloads/photo.png")
def taken():                    # while the bin is looked through, somebody takes something else out of it
    files("delete that", sysdo(act="file", n=1, how="delete")); real, once = Path.read_bytes, [1]; other = ROOT / "other.txt"; other.write_text("x"); system.recycle(str(other)); note = system.binned(str(other))
    def read(p):
        if p == note and once: once.clear(); raise FileNotFoundError(p)
        return real(p)
    Path.read_bytes = read
    try: r = go("undo that"); found = system.bin_notes(str(ROOT)[:2], 5000); return names() == start and not once and str(other).casefold() not in found or print("     ", r["say"])
    finally: Path.read_bytes = real; note.with_name("$R" + note.name[2:]).unlink(); note.unlink()
check("also when something else is taken out of the bin at that moment", taken)
def many():
    lot = [ROOT / "lot" / f"{i}.txt" for i in range(130)]; lot[0].parent.mkdir(exist_ok=True); [p.write_text(p.name) for p in lot]; system.recycle(*map(str, lot)); undo.recycled(S.host, lot); r = go("undo that"); here = sum(p.exists() for p in lot); return here == 130 or print("     ", here, r["say"][:200])
check("130 files that an agent deleted come back, all of them", many)
def switched_off():                    # then Windows would destroy it without a word
    real, system.past_bin = system.past_bin, lambda paths: "the Recycle Bin is switched off for C:"; asked.clear()
    try: r = files("delete that", sysdo(act="file", n=1, how="delete")); return names() == start and not asked or print("     ", asked, r)
    finally: system.past_bin = real
check("the bin is switched off: it stays, and nobody is asked for a yes that would mean for good", switched_off)
def copied():
    files("copy that to my documents", sysdo(act="file", n=1, how="copy", to="documents")); asked.clear(); answer[0] = False; go("undo that"); kept = (D / "Documents/photo.png").exists() and len(asked) == 1
    answer[0] = True; os.path.exists(D / "Documents/photo.png") and os.remove(D / "Documents/photo.png"); return kept
check("taking back a copy means deleting it, so that asks, and no means no", copied)
S.terppilot.past = undo.Past()

def looked():
    """Only asked about a form, a menu or its own size: "undo that" still means what was done before."""
    past, me = undo.Past(), type("Me", (), dict(host=type("Host", (), dict(addons={}, owner=staticmethod(lambda do: None))))); me.past = past; past.add("text", "the text", lambda: None)
    for do, act in dict(field="empty", menuing="look", barsize="tell", patience="how", headings="list", scrolls="").items(): undo.after(me, dict(do=do, act=act), None, (past.count, None))
    return [d.said for d in past.done] == ["the text"]
check("what was only looked at does not stand in front of what was done", looked)
check("volume, undo that", lambda: go("volume to 60") and his[0] == 60 and go("undo that") and his == [20, False])
def his_volume(): go("volume to 60"); his[0] = 35; r = go("undo that"); ok = his[0] == 35 and "volume" in r["say"]; his[0] = 20; return ok
check("he turned it himself since: it stays, and he hears why", his_volume)
S.terppilot.past = undo.Past()
look = {}; system.LOOKS = "Software\\TerpPilotUndoTest-" + os.environ.get("TERPPILOT_LAB", "")          # one for each lane that tests
import winreg; winreg.CloseKey(winreg.CreateKey(winreg.HKEY_CURRENT_USER, system.LOOKS)); tell = system.u.SendMessageTimeoutW; system.u.SendMessageTimeoutW = lambda *a: 0
def dark(): 
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, system.LOOKS) as k: return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
check("dark mode, undo that", lambda: go("light mode") and go("dark mode") and dark() and go("undo that") and not dark())
def twice(): go("dark mode"); go("dark mode"); go("undo that"); return dark()
check("it was dark already: undo does not turn it light", twice)
time.sleep(.1); system.u.SendMessageTimeoutW = tell; winreg.DeleteKey(winreg.HKEY_CURRENT_USER, system.LOOKS); S.terppilot.past = undo.Past()
lamp = [50]; S.sys.lamps = lambda: [(lamp[0], 100, lambda v: lamp.__setitem__(0, v))]
check("brightness and where the sound plays", lambda: go("brightness to 80") and lamp == [80] and go("undo that") and lamp == [50] and S.steps(sysdo(act="output", to="headphones")) and S.sys.sound.now == "b" and go("undo that") and S.sys.sound.now == "a")
check("the clipboard gets back what was copied before", lambda: (S.sys.clip.text("first"), S.steps(sysdo(act="copy", text="second")), go("undo that"))[2] and S.sys.clip.past[0] == "first")
def note(): S.notes.add("Has a dog"); S.go("has a dog, remember it", [dict(do="remember", note="Has a  dog"), dict(do="done", say="ok")]); go("undo that"); had = S.notes.all(); S.go("likes tea, remember it", [dict(do="remember", note="Likes tea"), dict(do="done", say="ok")]); new = S.notes.all(); go("undo that"); return had == ["Has a dog"] == S.notes.all() and new == ["Has a dog", "Likes tea"]
check("a note it knew already is not forgotten by undo", note)
def timers(): S.timers.add(900, "Oven"); S.steps(dict(do="timer", minutes=5, **{"for": "Oven"})); go("undo that"); left = [round(t["at"] - time.time(), -2) for t in S.timers.list]; S.steps(dict(do="timer", cancel="Oven")); gone = not S.timers.list; go("undo that"); return left == [900] and gone and len(S.timers.list) == 1
check("two timers with one name: the right one goes, and a cancelled one comes back", timers)
S.terppilot.past = undo.Past()
def three(): go("volume to 60"); go("brightness to 80"); files("move that to my documents", sysdo(act="file", n=1, how="move", to="documents")); r = go("undo the last two things"); mid = his[0] == 60 and lamp == [50] and names() == start; go("undo that"); return mid and his[0] == 20
check("the last two things, and then one more", three)
def started(): go("volume to 60"); go("brightness to 80"); go("volume to 70"); go("put it back how it was before you started"); return his[0] == 20 and lamp == [50]
check("how it was before you started", started)
check("then there is nothing left, and it says so", lambda: "nothing" in go("undo everything")["say"].lower())
def only_sound(): go("volume to 60"); go("brightness to 80"); go("undo the volume"); ok = his[0] == 20 and lamp == [80]; go("undo that"); return ok and lamp == [50]
check("undo the volume, not what came after it", only_sound)
S.terppilot.past = undo.Past()
def routine(): S.host.addons["habits"] = types.SimpleNamespace(busy=lambda: True, runs=1, DO=(), quick=lambda *a: None); go("volume to 60"); go("brightness to 80"); S.host.addons["habits"].busy = lambda: False; go("undo that"); del S.host.addons["habits"]; return his[0] == 20 and lamp == [50]
check("a routine goes back as one thing", routine)
def agent():
    P, to = S.terppilot.past, D / "Documents/song.mp3"; P.begin(); order, busy = P.job, [True]; os.rename(D / "Downloads/song.mp3", to); undo.files(S.host, [(D / "Downloads/song.mp3", to)], "1 file that tidy moved", "Put back 1 file that tidy moved", job=order, waits=lambda: busy[0])
    r = go("put the files back"); early = to.exists() and "still working" in r["say"]; busy[0] = False; go("volume to 60"); go("undo that"); first = his[0] == 20 and to.exists(); asked.clear(); go("undo that"); return early and first and asked == ["Put back 1 file that tidy moved"] and names() == start
check("what an agent moved: not while it works, after his newer request, and it asks", agent)
def still_open(far):
    """The file is open in another program. Here the refusal is played, as Windows gives it, so that it is the same everywhere. far: its old place is on another drive."""
    P, was, to, rename, unlink = S.terppilot.past, D / "Downloads/song.mp3", D / "Documents/song.mp3", os.rename, os.unlink; P.begin(); os.rename(was, to); undo.files(S.host, [(was, to)], "1 file that Codex moved", "Put it back")
    def shut(real):
        def do(path, *a, **k):
            if real is rename and far and os.path.normcase(path) == os.path.normcase(to) != os.path.normcase(a[0]): raise OSError(18, "another drive")
            if os.path.normcase(path) == os.path.normcase(to): e = PermissionError(13, "in use"); e.winerror = 32; raise e
            return real(path, *a, **k)
        return do
    os.rename, os.unlink = shut(rename), shut(unlink)
    try: r = go("undo that")
    finally: os.rename, os.unlink = rename, unlink
    ok = "open in another program" in r["say"] and to.exists() and not was.exists(); go("undo that"); return ok and names() == start
check("a moved file that is open: no second copy of it, and once closed it goes back", lambda: still_open(False))
check("the same, from another drive", lambda: still_open(True))
def read_only():
    """From another drive, and marked read-only: Windows removes no such file. That is played as well, so that it is the same everywhere."""
    P, was, to, real = S.terppilot.past, D / "Downloads/song.mp3", D / "Documents/song.mp3", (os.rename, os.unlink, os.remove); P.begin(); os.rename(was, to); os.chmod(to, 0o444); undo.files(S.host, [(was, to)], "1 file that Codex moved", "Put it back")
    def far(a, b, *more, **k):
        if str(a) != str(b): raise OSError(18, "another drive")         # onto itself it goes, as on Windows
    def marked(do):
        def gone(path, *a, **k):
            if os.path.exists(path) and not os.stat(path).st_mode & 0o200: raise PermissionError(13, "Access is denied")
            return do(path, *a, **k)
        return gone
    os.rename, os.unlink, os.remove = far, *map(marked, real[1:])
    try: go("undo that")
    finally: os.rename, os.unlink, os.remove = real
    ok = was.exists() and not to.exists() and not was.stat().st_mode & 0o200; [os.chmod(x, 0o666) for x in (was, to) if x.exists()]
    if to.exists(): os.remove(to)
    return ok and names() == start
check("a read-only file from another drive: it goes back, once, and is still read-only", read_only)
def silent(): S.terppilot.past = undo.Past(); go("volume to 60"); r = S.steps(sysdo(act="file", n=9, how="open")); S.steps(dict(do="pc", act="pause")); r = go("undo that"); return his[0] == 60 and r["say"]
pc.media = lambda act: played.append(act); pc.playing = lambda: dict(playing=not played or played[-1] == "play"); played = []
check("pause, undo that: it plays on, and nothing older is touched", lambda: silent() and played == ["pause", "play"])
his[:] = [20, False]; S.terppilot.past = undo.Past()
class Record:                       # the record button of OBS
    CurrentName = "Start Recording"
    GetCurrentPattern = QueryInterface = lambda s, *_: s
    def Invoke(s): s.CurrentName = "Start Recording" if s.CurrentName.startswith("Stop") else "Stop Recording"
def recording():
    b = Record(); S.sys.button = lambda name: b; on = lambda: b.CurrentName.startswith("Stop"); places, S.sys.files.places = S.sys.files.places, {}; b.Invoke(); S.steps(sysdo(act="record", to="start")); go("undo that"); his_own = on()
    fresh(); b.Invoke(); S.steps(sysdo(act="record", to="start")); began = on(); go("undo that"); ended = not on(); fresh(); b.Invoke(); S.steps(sysdo(act="record", to="stop")); r = go("undo that"); S.sys.files.places = places; return his_own and began and ended and not on() and "Took back" not in r["say"] or print("   ", his_own, began, ended, on())
fresh = lambda: setattr(S.terppilot, "past", undo.Past())
check("recording: his own goes on, mine ends, and undo never starts one", recording); fresh()
def held():
    tries = []; S.terppilot.past.begin()
    def back():
        tries.append(1)
        if len(tries) == 1: raise PermissionError(13, "Permission denied", "form.pdf")      # as Windows does while Acrobat shows it
    undo.note(S.host, "files", "Took back the last change in form.pdf.", back); r = go("undo that"); told = "Windows did not let me" in r["say"] and "You said no" not in r["say"]; r = go("undo that"); return told and len(tries) == 2 or print("   ", told, tries, r["say"])
check("the file is held by another program: not taken for his no, and once closed it goes back", held); fresh()
def twice():
    S.timers.put([]); wake = dict(do="timer", at="07:00", alarm=True); S.steps(wake); fresh(); S.steps(wake); r = go("undo that"); stays = len(S.timers.list) == 1 and "Cancelled" not in r["say"]
    fresh(); S.timers.put([]); S.steps(wake); go("undo that"); return stays and not S.timers.list or print("   ", stays, r["say"], S.timers.list)
check("an alarm that was set already, asked for once more, undo that: it still rings", twice); fresh()
def unasked(): files("move that to my documents", sysdo(act="file", n=1, how="move", to="documents")); asked.clear(); answer[0] = False; S.go("i am back, what is on", [dict(do="undo"), dict(do="done", say="ok")], [dict(do="done", say="ok")]); ok = "Documents/photo.png" in names() and len(asked) == 1; answer[0] = True; go("undo that"); return ok and names() == start
check("files go back without a question only if he said so", unasked); fresh()
SAYS = {"undo that": {}, "no, undo that please": {}, "put it back": {}, "undo the last three": dict(n=3), "undo the last 3 things": dict(n=3), "undo your last two steps": dict(n=2), "take back the last couple of things": dict(n=2), "undo everything": dict(n="all"), "undo everything you did": dict(n="all"),
        "put everything back how it was before you started": dict(n="all"), "put it back the way it was before you started": dict(n="all"), "go back to how it was before you started": dict(n="all"), "undo the text": dict(what="text"), "put the files back": dict(what="files"), "undo the move": dict(what="files window"), "put the window back": dict(what="window")}
NOT = ["undo my last commit", "undo the follow", "go back three pages", "put the milk back", "how do i undo in photoshop", "undo the last three commits in git", "undo the paint job", "is there an undo button", "take that back to the store"]
check("what he can say", lambda: all((got := undo.asked(reflex.plain(t))) is not None and {k: v for k, v in got.items() if k != "do"} == want or print("   ", t, got) for t, want in SAYS.items()))
check("and what is about something else", lambda: all(undo.asked(reflex.plain(t)) is None or print("   ", t) for t in NOT))

def his_tab():
    p = undo.Past(); p.begin(); p.add("files", "photo.png", lambda: None); what = lambda: undo.asked(reflex.plain("Bring back the tab I just closed")).get("what"); none = p.jobs(what())
    me = types.SimpleNamespace(past=p, check=lambda: None, goal="Bring back the tab I just closed"); written = undo.take(me, dict(do="undo")); kept = len(p.done)         # and the brain that is asked then can only write "undo"
    tabs = [1, 2]; w = types.SimpleNamespace(tabs=[dict(id=1), dict(id=2)], at=dict(window_id=1)); w.glance = lambda: types.SimpleNamespace(tabs=[dict(id=x) for x in tabs]); w.chord = lambda keys: tabs.append(3); tabs.remove(2); p.begin(); undo.on_pc(me, "close tab", w, {1, 2})
    return not none and written is None and kept == 1 and undo.take(me, dict(do="undo")) == (True, "Put back the tab I closed.") and tabs == [1, 3] and [d.said for d in p.done] == ["photo.png"] or print("    ", none, written, kept, tabs, p.done)
check("he closed a tab himself: nothing else goes back for it, and one that I closed still does", his_tab)
def twins(first="", second="his other note", more=0, put=None, now=None, typed="hello world", add=False):
    acts, w = [], types.SimpleNamespace(rows={n: dict(role="Edit", label="", value=v) for n, v in ((1, first), (2, second))}, at=dict(window_id=1), app="own.exe"); w.read = lambda: w
    me, was = types.SimpleNamespace(past=undo.Past(), check=lambda: None, act=lambda step, window: acts.append((step["id"], step["value"]))), (undo.there, undo.native); me.past.begin(); undo.there, undo.native = lambda h: True, types.SimpleNamespace(kind=lambda h: "Own")
    try:
        step = dict(do="set", id=1, value=put, add=add) if put else dict(do="type", text=typed)
        done = undo.about(me, step, w, w.rows[1] if put else None)
        w.rows[1]["value"] = first + " " + put if add else put or first + typed
        done(step)
        if now is not None: w.rows[1]["value"] = now
        if more: w.rows[3] = dict(role="Edit", label="", value="")
        return acts, undo.take(me, dict(do="undo"))
    finally: undo.there, undo.native = was
check("he changed 12 to 123: undo does not turn it into 53", lambda: not (got := twins("5", put="12", now="123"))[0] and "left it" in got[1][1] or print("    ", got))
check("a number left alone goes back, and words he added stay", lambda: twins("5", put="12")[0] == [(1, "5")] and twins("red", put="blue", now="blue lamp")[0] == [(1, "red lamp")])
def left_alone(put, now):
    acts, result = twins("old", put=put, now=now)
    return not acts and not result[0] and "left it" in result[1] or print("    ", put, now, acts, result)
check("a changed amount, also with units or a currency, stays", lambda: all(left_alone("12", x) for x in ("123 kg", "12.50 kg", "$12", "12%")))
def amounts():
    for tail in (".50", ",50", ",500.00", "\u202f500", " 500", "٫٥٠", "%"):
        for what in (dict(first="USD 5", put="USD 12", now="USD 12" + tail),
                     dict(first="Cost: ", typed="12", now="Cost: 12" + tail),
                     dict(first="Cost:", put="12", add=True, now="Cost: 12" + tail)):
            acts, result = twins(**what)
            if acts or result[0] or "left it" not in result[1]:
                print("   ", what, acts, result)
                return False
    return (not twins("Cost: ", typed="12", now="Cost: 5.12")[0]
            and twins("Cost: ", typed="12")[0] == [(1, "Cost: ")]
            and twins("USD 5", put="USD 12", now="USD 12, please")[0] == [(1, "USD 5, please")]
            and twins("USD 5", put="USD 12", now="USD 12. Thanks.")[0] == [(1, "USD 5. Thanks.")])
check("undo leaves amounts edited inside a sentence intact, including decimals and grouping", amounts)
check("the word is part of his own word now: leave it alone", lambda: all(left_alone("blue", x) for x in ("blueberry", "skyblue", "sky-blue", "blue's", "blue_1")))
check("a whole word between his own words goes back", lambda: twins("red", put="blue", now="a blue lamp!")[0] == [(1, "a red lamp!")] and twins("red", put="blue", now="blue, please")[0] == [(1, "red, please")])
check("typing can finish a word, but a word he extended again stays", lambda: twins("pre")[0] == [(1, "pre")] and not twins("pre", now="prehello worlds")[0])
check("app: two boxes without a name: the text of the other one does not come into this one", lambda: all(twins(a, b) == ([(1, a)], (True, "Put back the text in the box.")) or print("    ", a, b, twins(a, b)) for a, b in (("", "his other note"), ("", ""), ("my list. ", ""), ("my list. ", "his other note"))))
check("  and with one more of them since, it leaves it and says so", lambda: twins(more=1)[0] == [] and "several boxes" in twins(more=1)[1][1])
def interrupted(later, stream=True, failed=False, replacement=None):
    """A stop can skip the normal callback. The old value and what landed are known before the next request."""
    row = dict(id=1, role="Edit", label="Note", value="old")
    w = types.SimpleNamespace(at=dict(window_id=1), app="own.exe", rows={1: row}); w.read = lambda: w
    acts, was = [], (undo.there, undo.native)
    me = types.SimpleNamespace(past=undo.Past(), check=lambda: None, act=lambda step, window: acts.append(step["value"]))
    me.past.begin(); undo.there, undo.native = lambda h: True, types.SimpleNamespace(kind=lambda h: "Own")
    try:
        value = types.SimpleNamespace(text="abcdefghi") if stream else "abcdefghi"
        if replacement:
            old, selection, written, intended = replacement
            row["value"] = old
            w.marked = lambda box: selection
            done = undo.about(me, dict(do="type", text=types.SimpleNamespace(text=intended)), w, row)
            row["value"] = written
        else:
            done = undo.about(me, dict(do="set", id=1, value=value), w, row)
            row["value"] = "abcdef"
        if failed: done(None)
        undo.finished(me)
        row["value"] = later
        return acts, undo.take(me, dict(do="undo"))
    finally: undo.there, undo.native = was
def stopped_replacement():
    old = "Before the original long passage after."
    selection = ("the original long passage", " after.")
    shown, intended = "Before Replacement so far after.", "Replacement so far and some more"
    def acts(now=shown, picked=selection, landed=shown, failed=False):
        return interrupted(now, failed=failed, replacement=(old, picked, landed, intended))[0]
    return (acts() == [old] and acts(failed=True) == [old] and not acts(shown + " more")
            and not acts(picked=None) and not acts(picked=("wrong", " after."))
            and not acts(landed="Before His edit after.") and not acts(landed="Before Replacement so far later."))
check("a streamed replacement shorter than the selection goes back only while its exact result remains", stopped_replacement)
for stream, failed in ((True, False), (True, True), (False, True)):
    check(f"interrupted text goes back as it landed (stream={stream}, failed={failed})", lambda: interrupted("abcdef", stream, failed)[0] == ["old"])
    check("  a shorter or longer prefix he wrote afterwards stays", lambda: all(not acts and not result[0] and "left it" in result[1] for acts, result in
          (interrupted(text, stream, failed) for text in ("abc", "abcdefgh", "abcdef "))))

def table(change, step=dict(do="set", id=99, value="14"), items=("Honey", "Tea", "Rice"), at=0, end=""):
    """A box is open in the cell In stock of one row and gets 14. Then change(rows, open) does something, and he says undo that."""
    lines, acts, w = [[x, shelf, n] for x, shelf, n in zip(items, ("C2", "B1", "D1"), ("17", "14", "31"))], [], types.SimpleNamespace(at=dict(window_id=1), app="own.exe")
    def draw(box=None):
        w.rows = {i: dict(role="Header", label=h) for i, h in enumerate(("Item", "Shelf", "In stock"))} | {10 * (n + 1) + i: dict(role="DataItem", label=f"{h} Row {n + 1}{end}", value=line[i]) for n, line in enumerate(lines) for i, h in enumerate(("Item", "Shelf", "In stock"))}
        if box is not None: w.rows[99] = dict(role="Edit", label="Editing Control", value=lines[box][2], parent_index=10 * (box + 1) + 2)
    w.read = lambda: w; draw(at)
    me, was = types.SimpleNamespace(past=undo.Past(), check=lambda: None, act=lambda step, window: acts.append((w.rows[w.rows[step["id"]].get("parent_index", step["id"])]["label"], step["value"]))), (undo.there, undo.native); me.past.begin(); undo.there, undo.native = lambda h: True, types.SimpleNamespace(kind=lambda h: "Own")
    try:
        done = undo.about(me, dict(step), w, None if step["do"] == "type" else w.rows[99]); lines[at][2] = "14"; draw(at); done(dict(step)); change(lines, draw)
        return acts, undo.take(me, dict(do="undo"))[1]
    finally: undo.there, undo.native = was
one, typed = ("In stock Row 1", "17"), dict(do="type", text="14")
def sorts(lines, draw): lines.sort(key=lambda x: x[0], reverse=True); draw()
def corrected(lines, draw): lines[0][2] = "13"; draw()
for name, change, want, how in (
        ("he corrected 14 to 13 by hand", corrected, None, {}),
        ("the box is closed since", lambda lines, draw: draw(), one, {}), ("the box is open in another row by now, which says 14 as well", lambda lines, draw: draw(1), one, {}), ("the table has been sorted: the row is found by its name", sorts, ("In stock Row 3", "17"), {}),
        ("sorted, and the program says behind each cell whether it is", sorts, ("In stock Row 3, Not sorted.", "17"), dict(end=", Not sorted.")), ("two rows of that name: the one with the same shelf", sorts, ("In stock Row 2", "17"), dict(items=("Honey", "Tea", "Honey"))), ("the row is gone", lambda lines, draw: (lines.pop(0), draw()), None, {}),
        ("typed into the box, which is still open", lambda lines, draw: draw(0), one, dict(step=typed)), ("typed, and the box is open in another row that says the same", lambda lines, draw: draw(1), None, dict(step=typed))):
    check(f"the cell of a table, {name}", lambda: (got := table(change, **how))[0] == ([want] if want else []) and (bool(want) or "left it" in got[1]) or print("    ", got))
def worked_in(change):
    p, q = ROOT / f"copy {change.__name__}", []; (p / "sub").mkdir(parents=True); (p / "sub" / "draft.txt").write_text("one"); me = types.SimpleNamespace(past=undo.Past(), check=lambda: None); me.past.begin(); it = types.SimpleNamespace(terppilot=me, approve=lambda *a: q.append(a) and False)
    undo.made(it, p, "the copy"); undo.take(me, dict(do="undo")); same = len(q); change(p / "sub"); r = undo.take(me, dict(do="undo")); return same == 1 and len(q) == 1 and "changed" in r[1] or print("    ", same, q, r)
def saved_in(sub): (sub / "draft.txt").write_text("one and an hour of work")
def renamed(sub): os.rename(sub / "draft.txt", sub / "final.txt")
def added_in(sub): (sub / "new.txt").write_text("")
check("a copied folder he has worked in since: left alone, and he hears why", lambda: all([worked_in(x) for x in (saved_in, renamed, added_in)]))

def edited_copy():
    from unittest.mock import patch
    folder = ROOT / "edited copy"
    folder.mkdir()
    p = folder / "draft.txt"
    def approve(*args):
        old = p.stat()
        p.write_bytes(b"two")
        os.utime(p, ns=(old.st_atime_ns, old.st_mtime_ns))
        return True
    with patch.object(system, "bin_takes"), patch.object(system, "recycle") as recycle:
        for target in (p, folder):
            p.write_bytes(b"one")
            me = types.SimpleNamespace(past=undo.Past(), check=lambda: None)
            me.past.begin()
            undo.made(types.SimpleNamespace(terppilot=me, approve=approve), target, "the copy")
            ok, said = undo.take(me, dict(do="undo"))
            if ok or "changed" not in said or recycle.called or p.read_bytes() != b"two":
                return False
    return True
check("an edit during approval with the same length and date protects the copy and its folder", edited_copy)

def stopped_copies():
    from unittest.mock import patch
    source, dest = ROOT / "batch", ROOT / "batch copies"
    source.mkdir(); dest.mkdir()
    folder = source / "album"
    (folder / "empty").mkdir(parents=True)
    (folder / "photo.txt").write_bytes(b"one")
    for name in ("edited", "unreadable", "finished", "later"):
        (source / name).write_bytes(b"one")
    me = types.SimpleNamespace(past=undo.Past(), check=lambda: None, halted=False)
    me.past.begin()
    part = system.System.__new__(system.System)
    part.host = types.SimpleNamespace(terppilot=me, approve=lambda *args: True)
    part.files = types.SimpleNamespace(where=lambda _: [dest], places={"documents": [dest]}, dirty=set())
    part.found = [str(source / x) for x in ("album", "edited", "unreadable", "finished", "later")]
    part.every, part.fresh, part.kept, part.down = [], 0, dict(done=[]), 0
    digest, pour = undo.file_digest, system.poured
    def read(path, stopped):
        if Path(path) == source / "unreadable":
            raise OSError("no evidence")
        return digest(path, stopped)
    def interrupt(a, b, stopped):
        result = pour(a, b, stopped)
        if Path(a) == source / "finished":
            me.halted = True
            part.stop()
            p = dest / "edited"
            old = p.stat()
            p.write_bytes(b"two")
            os.utime(p, ns=(old.st_atime_ns, old.st_mtime_ns))
        return result
    with patch.object(system, "poured", interrupt), patch.object(undo, "file_digest", read):
        try:
            part.do_file(dict(n="all", how="copy", to="documents"), None)
            return False
        except pc.Trouble as e:
            if "stopped" not in str(e) or (dest / "later").exists():
                return False
    me.halted = False
    with patch.object(system, "bin_takes"), patch.object(system, "recycle") as recycle:
        undo.take(me, dict(do="undo"))
        recycle.assert_called_once_with(str(dest / "album"), str(dest / "finished"))
    return (dest / "edited").read_bytes() == b"two" and (dest / "unreadable").exists()
check("Stop keeps completed copies undoable without claiming edits or unreadable content", stopped_copies)

def after_undo(*backs):             # one request for each of these, the newest last, and then he says undo that as often as there are words
    me = types.SimpleNamespace(past=undo.Past(), check=lambda: None, goal="undo that")
    for said_, back in backs: me.past.begin(); me.past.add("files", said_, back)
    return me
def held_pdf():                     # Acrobat has the form open, so Windows refuses to write it
    shut, older = [True], []
    def back():
        if shut: raise PermissionError(13, "Permission denied", str(ROOT / "form.pdf"))
    me = after_undo(("the file before", lambda: older.append(1)), ("Took back the last change in form.pdf.", back)); a = undo.take(me, dict(do="undo")); b = undo.take(me, dict(do="undo")); shut.clear(); c = undo.take(me, dict(do="undo"))
    return not a[0] and "said no" not in a[1] and "form.pdf" in a[1] and not b[0] and not older and c == (True, "Took back the last change in form.pdf.") or print("    ", a, b, c, older)
check("Windows refuses because a program has the file open: that is not his no, and once more tries it again", held_pdf)
def locked(name, f):                # what Windows does with a file that a program has open: neither a new address nor deleting
    real = {x: getattr(os, x) for x in ("rename", "unlink", "remove")}
    def no(x):
        def do(p, *more, **k):
            if os.path.basename(str(p)) == name: e = PermissionError(13, "in use", str(p)); e.winerror = 32; raise e
            return real[x](p, *more, **k)
        return do
    for x in real: setattr(os, x, no(x))
    try: return f()
    finally: [setattr(os, x, y) for x, y in real.items()]
def open_one(theirs):
    base = ROOT / f"open {theirs}"; shutil.rmtree(base, True); A, B = base / "a", base / "b"; [p.mkdir(parents=True) for p in (A, B)]; [(B / f"{n}.txt").write_text(n) for n in ("one", "two")]; S.terppilot.past = P = undo.Past(); older = []
    P.begin(); P.add("files", "something older", lambda: older.append(1)); P.begin(); pairs = [(str(A / f"{n}.txt"), str(B / f"{n}.txt")) for n in ("one", "two")]
    if theirs: undo.files(S.host, pairs, "2 files that tidy moved", "Put back 2 files that tidy moved")
    else:
        with S.sys.noting({}, "moved") as did: did += [["move", *x] for x in pairs]
    names_ = lambda: sorted(p.parent.name + "/" + p.name for p in base.rglob("*.txt"))
    r = locked("two.txt", lambda: go("undo that")); half = names_(); again = locked("two.txt", lambda: go("undo that")); q = go("undo that")
    return half == ["a/one.txt", "b/two.txt"] and "two.txt" in r["say"] and "one.txt and two.txt" not in r["say"] and not older and names_() == ["a/one.txt", "a/two.txt"] or print("    ", half, names_(), older, r["say"], "|", again["say"], "|", q["say"])
check("one of the files is open in a program: no second copy of it, nothing older goes back, and once more brings it", lambda: all([open_one(False), open_one(True)]))
S.terppilot.past = undo.Past()
def far():                          # the same between two drives, where moving is copying and then deleting
    base = ROOT / "far"; shutil.rmtree(base, True); base.mkdir(parents=True); a, b, real = str(base / "two.txt"), str(base / "other drive.txt"), os.path.splitdrive; Path(a).write_text("two")
    os.path.splitdrive = lambda p: ("X:", "") if p == b else real(p); S.terppilot.past.busy = True
    try:
        with system.copy_handle(a) as handle:
            assert handle           # Windows now denies deleting the actual source handle
            S.sys.carry(a, b, True)
        why = ""
    except pc.Trouble as e: why = str(e)
    finally: os.path.splitdrive, S.terppilot.past.busy = real, False
    return "open" in why and os.path.exists(a) and not os.path.exists(b) or print("    ", why, os.listdir(base))
check("  and back to another drive there is no second copy either", far)
def held_copy():                    # taking back a copy that is open in a program
    p, me, older, real, shut, mine = ROOT / "copy of it.txt", None, [], (system.recycle, system.bin_takes), [True], []; p.write_text("x"); me = after_undo(("something older", lambda: older.append(1))); me.past.begin(); it = types.SimpleNamespace(terppilot=me, approve=lambda *a: True)
    def recycle(*paths):
        if shut: raise pc.Trouble("Windows did not move it to the Recycle Bin")
        [os.remove(x) for x in paths]
    system.recycle, system.bin_takes = recycle, lambda paths: None
    try: undo.made(it, p, "the copy"); a = undo.take(me, dict(do="undo")); shut.clear(); b = undo.take(me, dict(do="undo"))
    finally: system.recycle, system.bin_takes = real
    return not a[0] and "copy of it.txt" in a[1] and b == (True, "Put the copy in the Recycle Bin.") and not p.exists() and not older or print("    ", a, b, older)
check("a copy that is open in a program: once more is still about that copy", held_copy)
def partly():                       # he deleted one of the three since
    files("move them all to my documents", sysdo(act="file", n="all", how="move", to="documents")); os.remove(D / "Documents/song.mp3"); r = go("undo that"); (D / "Downloads/song.mp3").write_text("Downloads/song.mp3")
    return names() == start and r["say"].startswith("Put back photo.png and report.pdf. song.mp3 is not in Documents") or print("    ", r["say"])
check("one of three is gone since: he hears which two came back, and not that all did", partly)
S.terppilot.past = undo.Past()
def windows_since(shut, moved=()):  # three windows were moved. Then some are closed, and he moved others
    at, was_ = {h: (h, "normal", (0, 0, 500, 500), None) for h in (1, 2, 3)}, (undo.there, undo.look, undo.native, pc.screen_at, system.restore); me = types.SimpleNamespace(past=undo.Past(), check=lambda: None); me.past.begin(); it = types.SimpleNamespace(terppilot=me)
    def title(h, text, n): text.value = f"Own {getattr(h, 'value', h)}"
    undo.there, undo.look, pc.screen_at = lambda h: h in at, at.get, lambda box: (1,); undo.native = types.SimpleNamespace(c=native.c, w=native.w, u=types.SimpleNamespace(GetWindowTextW=title)); system.restore = lambda some: at.update({x[0]: x for x in some})
    try:
        old = list(at.values()); at.update({h: (h, "normal", (900, 0, 1400, 500), None) for h in at}); undo.windows(it, old); [at.pop(h) for h in shut]; at.update({h: (h, "normal", (50, 300, 400, 900), None) for h in moved}); return undo.take(me, dict(do="undo"))
    finally: undo.there, undo.look, undo.native, pc.screen_at, system.restore = was_
check("windows closed since: he hears that, and never that they are as they were", lambda: all((got := windows_since(*how)) == want or print("    ", how, got) for how, want in (
    (((),), (True, "Put back 3 windows.")), (((2,),), (False, "Put back 2 windows. Own 2 is closed by now.")), (((1, 2, 3),), (False, "3 windows are closed by now.")), (((1, 2), (3,)), (False, "You moved Own 3 since, so I left it. 2 windows are closed by now.")), (((1, 2),), (False, "Put back Own 3. 2 windows are closed by now.")))))
def long_one():                     # one request that took twelve minutes, and one from an hour ago
    back, me, now = [], after_undo(), time.time()
    steps = (1, 3600), (2, 720), (2, 400), (2, 5)
    for job, ago in steps: me.past.job = job; me.past.add("text", f"step {ago}", lambda ago=ago: back.append(ago))
    for d, (_, ago) in zip(me.past.done, steps): d.at = now - ago
    me.past.expire()
    preview = me.past.preview()
    if preview != dict(text="Undo can try to restore text.", until=now - 5 + undo.AGE) or back:
        return print("    ", preview, back)
    r = undo.take(me, dict(do="undo")); return back == [5, 400, 720] and undo.take(me, dict(do="undo")) is None or print("    ", back, r)
check("a request that took twelve minutes goes back whole, and one from an hour ago does not", long_one)
def preview_gap():
    p, now, ran = undo.Past(), time.time(), []
    p.begin()
    for kind in ("sound", "text", "agent", "files"):
        p.add(kind, "private", lambda: ran.append("back"), **(dict(waits=lambda: ran.append("asked")) if kind == "agent" else {}))
    for d, ago in zip(p.done, (1400, 720, 400, 5)):
        d.at = now - ago
    p.expire()
    preview = p.preview()
    return not ran and preview == dict(text="Undo can try to restore files. Time has run out for sound. I am unsure about agent work and text.", until=now - 5 + undo.AGE) or print("    ", preview, ran)
check("History skips a real gap and never asks a waiting agent to decide what it shows", preview_gap)
def the_undo(said_):                # the brain is asked then, and it can only write "undo"
    me, back = after_undo(("something older", lambda: back.append(1)), ("the last one", lambda: None)), []; undo.take(me, dict(do="undo")); me.goal = said_; r = undo.take(me, dict(do="undo")); return r is None and not back or print("    ", said_, r)
check("undo the undo: nothing older goes back for it", lambda: all([the_undo(x) for x in ("undo the undo", "No, undo that undo please", "undo your last undo", "put back what you just undid", "take back the undo")]))
# Undo on the bar: only for the result it stands beside, once, and by the way his own words go
def button():
    import app, queue
    for change, want in (
            (lambda p: p.add("files", "a.txt", lambda: None), True), (lambda p: None, False), (lambda p: p.add("click", "I pressed Send"), False), (lambda p: p.add("went", "Went back to where you were.", lambda: None), False), (lambda p: p.add("page", "Went back to the page before.", lambda: None), False),
            (lambda p: p.add("setting", "", undo.gone("It was like that already.")), False), (lambda p: (p.add("text", "the text", lambda: None), p.add("click", "I pressed Send")), False), (lambda p: (p.add("files", "a.txt", lambda: None), p.add("click", "I pressed Send")), True), (lambda p: p.add("files", "a.txt", lambda: None, waits=lambda: True), False)):
        p = undo.Past(); p.begin(); p.add("files", "older", lambda: None); p.begin(); change(p)
        if p.offer(p.job) is not want: return print("    ", want, [(d.kind, d.said) for d in p.done])
    p = undo.Past(); p.begin(); first = p.job; p.add("files", "a.txt", lambda: None); wrote, sent, between = [], [], []
    s = types.SimpleNamespace(host=types.SimpleNamespace(terppilot=types.SimpleNamespace(past=p)), lane=threading.RLock(), jobs=queue.Queue(), active=None, pending=None, mode="", offered=None, push=lambda **m: sent.append(m))
    s.written = lambda text, still: ([f() for f in between], still() and wrote.append(text)); offers, click = lambda *a: app.Session.offers(s, *a), lambda n: app.Session.unwanted(s, n)
    out = [offers(0) == dict(undo=first), offers(0, True) == dict(undo=first, theirs=True), offers(first) == {}, offers(None) == {}]
    offers(0); click(first + 5); click(None); click(True); out.append(wrote == [])
    offers(0); click(first); click(first); out.append(wrote == ["undo that"] and not sent)
    offers(0); s.active = "something else"; click(first); s.active = None; click(first); out.append(len(wrote) == 1)
    s.mode = "count"; out.append(offers(0) == {}); s.mode = ""
    offers(0); between.append(lambda: (p.begin(), p.add("files", "b.txt", lambda: None))); click(first); out.append(len(wrote) == 1 and "nothing back" in sent[-1]["text"])
    return all(out) or print("    ", out, wrote, sent)
check("Undo on the bar: offered only for what this request left, taken once, and never for something else", button)
def only_folder():
    """An older request, then one that only made a folder, and by now there is something in it: he hears that, and the older one stays as it is."""
    NS, older, p = types.SimpleNamespace, [], undo.Past(); top = Path(SCRATCH) / "only-folder"; shutil.rmtree(top, ignore_errors=True); top.mkdir(parents=True); (top / "his.txt").write_text("x")
    p.begin(); p.add("files", "older.txt", lambda: older.append(1)); p.begin(); undo.folder(NS(terppilot=NS(past=p)), str(top))
    r = undo.take(NS(past=p, goal="undo that", check=lambda: None), dict(do="undo")); return not older and r and "something in it" in r[1] and top.is_dir()
check("a request that only made a folder, and the folder is full by now: nothing older goes back for it", only_folder)
def carried(): go("volume to 60"); P = S.terppilot.past; n = P.job; there = P.offer(n); go("undo that"); return there and P.job != n and not P.offer(n) and not P.offer(P.job) and his[0] == 20
fresh(); his[:] = [20, False]; check("  after a request there is something, after undo that there is not", carried); fresh()

if "plain" in sys.argv:
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)

# ---- a practice app and a practice page ----------------------------------------
if not os.environ.get("TERPPILOT_LAB"): sys.exit("the rest runs through lab/aside.py")
import lab_chrome as lc
from desk import Desk; from hands import Hands; from desktop import Desktop
h = Hands("undolab"); h.call("set_agent_cursor_enabled", enabled=False); desk = Desk("undo"); chrome, hwnd = lc.start(h, (Path(__file__).parent / "undo.html").as_uri()); time.sleep(2)
d = Desktop(h, only={desk.pid, chrome.pid}); d.opener = lc.tab; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
S = Session(h, d); go = S.go; mine = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid); d.front = mine
W = lambda: d.current().read(); at = lambda name, role=None: next(i for i, r in W().rows.items() if r.get("label") == name and r["role"] not in ("Text", role)); val = lambda name: next(r.get("value") or "" for r in W().rows.values() if r.get("label") == name and r["role"] != "Text")
def hand(do, name, **k):              # he does it himself
    w = W(); i = next(i for i, r in w.rows.items() if r.get("label") == name and r["role"] != "Text"); r = h.call(do, **w.at, element_token=f"{w.snapshot}:{i}", **k); assert r["ok"], r["text"]
by_hand = lambda name, value: hand("set_value", name, value=value); there = lambda box: system.until(lambda: all(abs(a - b) < 4 for a, b in zip(rect(), box)), 1)
fresh = lambda: setattr(S.terppilot, "past", undo.Past())
try:
    ids = {n: at(n) for n in ("Customer", "Item", "Quantity", "Notes")}; put = lambda name, value, **m: dict(do="set", id=ids[name], value=value, **m)
    check("app: three fields in one request all go back", lambda: S.steps(put("Customer", "Ada"), put("Item", "Lamp"), put("Notes", "blue")) and val("Notes") == "blue" and go("undo that") and [val(n) for n in ("Customer", "Item", "Notes")] == ["", "", ""])
    fresh(); check("app: add to what is there, and take only that back", lambda: S.steps(put("Notes", "his own")) and S.steps(put("Notes", "and mine", add=True)) and val("Notes") == "his own and mine" and go("undo that") and val("Notes") == "his own")
    by_hand("Notes", "")
    def edited(): S.steps(put("Notes", "blue one")); by_hand("Notes", "my own words, much longer"); r = go("undo that"); ok = val("Notes") == "my own words, much longer" and "Notes" in r["say"]; by_hand("Notes", ""); return ok
    fresh(); check("app: he wrote something else there since: it stays", edited)
    def added(): S.steps(put("Notes", "blue one")); by_hand("Notes", "blue one and call him first"); go("undo that"); ok = val("Notes").strip() == "and call him first"; by_hand("Notes", ""); return ok
    fresh(); check("app: he wrote on after it: only my part goes", added)
    def exact(his, mine, then=None):
        by_hand("Notes", his); S.steps(put("Notes", mine, add=True)); full = val("Notes"); then and by_hand("Notes", then[0]); go("undo that"); ok = full == his + " " + mine and val("Notes") == (then[1] if then else his) or print("   ", len(full), repr(full[-60:]), "|", repr(val("Notes")[-60:])); by_hand("Notes", ""); return ok
    fresh(); check("app: the spaces in his own text stay as they are", lambda: exact("a    b  c", "mine") and exact("a    b", "mine", ("a    b mine and c", "a    b and c")))
    fresh(); check("app: the same word was there before me", lambda: exact("ok then", "ok"))
    fresh(); check("app: added to a text of 9000 letters, and nothing of it is lost", lambda: exact("word " * 1799 + "last", "mine"))
    def moved():                    # one more row above, so every number is another one
        S.steps(put("Customer", "Ada")); hand("click", "Maya Ortiz - Desk lamp x2 [Normal]"); hand("click", "Duplicate"); time.sleep(.3); print("      Customer was", ids["Customer"], "and is", at("Customer"))
        by_hand("Customer", "Ada"); item = val("Item"); go("undo that"); return val("Customer") == "" and val("Item") == item and val("Quantity") == "2"
    fresh(); check("app: the controls have other numbers now: still the right field", moved)
    ids = {n: at(n) for n in ids}; fresh()
    check("app: a tick, undo that", lambda: S.steps(dict(do="click", id=at("Gift wrap"))) and next(r for r in W().rows.values() if r.get("label") == "Gift wrap")["selected"] and go("undo that") and not next(r for r in W().rows.values() if r.get("label") == "Gift wrap")["selected"])
    def saved(): go("volume to 60"); S.steps(dict(do="click", id=at("New order"))); r = go("undo that"); ok = his[0] == 60 and "New order" in r["say"] and "cannot be taken back" in r["say"]; his[0] = 20; return ok
    fresh(); check("app: a button that is no switch: says so, and touches nothing older", saved)

    rect = lambda: system.rect(mine, True); was = rect(); fresh()
    check("window: snap it, undo that", lambda: S.steps(sysdo(act="snap", to="left")) and rect() != was and go("undo that") and system.until(lambda: all(abs(a - b) < 4 for a, b in zip(rect(), was)), 1))
    def dragged(): S.steps(sysdo(act="snap", to="left")); native.u.SetWindowPos(native.w.HWND(mine), None, 500, 300, 900, 700, 0x14); time.sleep(.2); here = rect(); r = go("undo that"); ok = rect() == here and "moved" in r["say"]; system.put(mine, was); return ok
    def both(): S.steps(sysdo(act="snap", to="left"), dict(do="click", id=at("New order"))); r = go("undo that"); return there(was) and "New order" in r["say"]
    fresh(); check("window: a press that stays does not keep the window where I put it", both)
    fresh(); check("window: he moved it himself since: it stays, and he hears why", dragged)
    fresh(); check("window: maximize, undo that", lambda: go("maximize") and native.u.IsZoomed(native.w.HWND(mine)) and go("undo that") and system.until(lambda: all(abs(a - b) < 4 for a, b in zip(rect(), was)), 1))
    def layouts(): go("maximize"); S.steps(sysdo(act="desktop")); S.steps(sysdo(act="snap", app="Order Desk", to="right")); go("undo the last three things"); return there(was) or print("   ", rect(), was)
    fresh(); check("window: three layouts back in one go", layouts)

    native.u.ShowWindow(native.w.HWND(hwnd), 4); d.front = hwnd; T = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"]); js = T.js; time.sleep(.5)
    def slot(name): return next(r["id"] for r in d.current().read().body if name in r["label"] and r["role"] != "Text")
    fresh(); check("page: two fields and a tick in one request", lambda: S.steps(dict(do="set", id=slot("Full name"), value="Ada"), dict(do="set", id=slot("City"), value="Porto"), dict(do="click", id=slot("Newsletter"))) and js("$('name').value+city.value+news.checked") == "AdaPortotrue" and go("undo that") and js("$('name').value+city.value+news.checked") == "Lisbonfalse")
    def dictated(): js("note.value='Dear Sam, ';note.focus();note.setSelectionRange(10,10)"); time.sleep(.2); S.steps(dict(do="type", text="see you on Monday")); wrote = js("note.value"); go("undo that"); return wrote == "Dear Sam, see you on Monday" and js("note.value").strip() == "Dear Sam," or print("   ", wrote, "|", js("note.value"))
    fresh(); check("page: text typed at the cursor", dictated)
    def cut_off():                  # "stop" while a long text is being written
        text = json.dumps(dict(do="set", id=slot("Note"), value=" ".join(f"word{n}" for n in range(200))))
        def slow(on_text):
            [(on_text(text[i:i + 6]), time.sleep(.01)) for i in range(0, 700, 6)]; S.terppilot.halted = True; return text
        js("$('note').value=''"); time.sleep(.2); S.go("write something long", [slow]); time.sleep(.3); some = js("$('note').value"); r = go("undo that"); return 20 < len(some) and "word3" in some and js("$('note').value") == "" or print("   ", len(some), some[:60], "|", js("$('note').value")[:60])
    fresh(); check("page: stop in the middle of writing, undo that", cut_off)
    def on_their_way():             # a busy page shows the last letters a moment later
        real, seen = undo.full, []
        undo.full = lambda w, row: (seen.append(1), real(w, row))[1][:-8 if len(seen) == 2 else None]
        try: return cut_off() and len(seen) > 2
        finally: undo.full = real
    fresh(); check("page: the last letters come after the stop: they go, too", on_their_way)
    def cut_early():                # stopped after a few letters, and his own text begins with the same ones
        text = json.dumps(dict(do="set", id=slot("Note"), value="Dear Samuel, " + "word " * 90, add=True)); at_ = text.index("Dear") + 6
        def slow(on_text): on_text(text[:at_]); time.sleep(.6); S.terppilot.halted = True; return text
        js("$('note').value='Dear Samantha, hello'"); time.sleep(.2); S.go("write something long", [slow]); time.sleep(.3); some = js("$('note').value"); go("undo that"); now = js("$('note').value"); return now.startswith("Dear Samantha, hello") and len(now) <= len(some) or print("   ", some, "|", now)
    fresh(); check("page: stopped after a few letters: his own words are not taken for mine", cut_early)
    def again(): js("$('note').value='ok then'"); time.sleep(.2); S.steps(dict(do="set", id=slot("Note"), value="ok", add=True)); some = js("$('note').value"); go("undo that"); return len(some) == 10 and js("$('note').value") == "ok then" or print("   ", repr(some), "|", repr(js("$('note').value")))
    fresh(); check("page: the same word was there before me", again)
    def late(): js("$('note').value='his words'"); time.sleep(.2); S.steps(dict(do="set", id=slot("Note"), value="mine", add=True)); fresh(); S.go("erase that", [dict(do="answer", say="Which part?")]); return js("$('note').value").startswith("his words")
    fresh(); check("page: erase that, with words of his in the box: they stay", late)
    def changed(): js("phone.value='99'"); time.sleep(.2); back = []; [(S.steps(dict(do="set", id=slot("Phone"), value=v)), back.append(js("phone.value")), go("undo that"), back.append(js("phone.value"))) for v in ("12-34-56", "none")]; return back == ["1234", "99", "", "99"] or print("   ", back)
    fresh(); check("page: a box that made something else of my text gets his back", changed)
    def marked(): js("$('note').value='Meet me on Friday at nine';$('note').focus();$('note').setSelectionRange(11,17)"); time.sleep(.2); S.steps(dict(do="type", text="Monday")); some = js("$('note').value"); go("undo that"); return some == "Meet me on Monday at nine" and js("$('note').value") == "Meet me on Friday at nine" or print("   ", some, "|", js("$('note').value"))
    fresh(); check("page: typed over what he had marked: that comes back", marked)
    def went_on(): js("note.value='';note.focus()"); time.sleep(.2); S.steps(dict(do="type", text="see you on Monday")); js("note.value+=', bring the keys'"); time.sleep(.2); go("undo that"); return js("note.value").strip() == ", bring the keys"
    fresh(); check("page: he typed on: only my part goes", went_on)
    def rich():
        js("$('doc').innerHTML='<p><b>Bold start.</b> '+'word '.repeat(1400)+'</p><p>The end.</p>'"); time.sleep(.3); n = js("$('doc').innerText.trim().length"); S.steps(dict(do="set", id=slot("Document"), value="And this.", add=True)); more = js("$('doc').innerText.includes('And this.')")
        go("undo that"); return more and js("$('doc').innerText.trim().length") == n and js("!!document.querySelector('#doc b')") or print("   ", more, n, js("$('doc').innerText.trim().length"), js("!!document.querySelector('#doc b')"))
    fresh(); check("page: added to a long document: nothing else is lost, bold stays", rich)
    def replaced(): js("$('doc').innerHTML='<p>'+'word '.repeat(1400)+'</p>'"); time.sleep(.3); n = js("$('doc').innerText.trim().length"); S.steps(dict(do="set", id=slot("Document"), value="Short.")); short = js("$('doc').innerText.trim()"); go("undo that"); return short == "Short." and js("$('doc').innerText.trim().length") == n or print("   ", short[:40], n, js("$('doc').innerText.trim().length"))
    fresh(); check("page: a long document replaced: all of it comes back", replaced)
    fresh(); check("page: a drop-down and a choice of two", lambda: S.steps(dict(do="set", id=slot("Size"), value="Large"), dict(do="click", id=slot("Pro plan"))) and js("size.value+pro.checked") == "Largetrue" and go("undo that") and js("size.value+basic.checked") == "Smalltrue")
    fresh(); check("page: a like, undo that", lambda: go("click like this") and js("S.likes") == 1 and go("undo that") and js("S.likes") == 0)
    def once(): S.steps(dict(do="click", id=slot("Save draft"))); r = go("undo that"); return js("S.saves") == 1 and "Save draft" in r["say"]
    fresh(); check("page: a button that did something is not pressed again", once)
    def sent():
        js("city.value='Lisbon'"); S.steps(dict(do="set", id=slot("City"), value="Porto")); S.steps(dict(do="set", id=slot("Note"), value="hello"), dict(do="click", id=slot("Send"))); r = go("undo that")
        ok = js("S.sent.length") == 1 and js("city.value") == "Porto" and "Send" in r["say"] and "cannot be taken back" in r["say"]; r = go("undo the last two things"); return ok and js("city.value") == "Lisbon" and "Send" in r["say"]
    fresh(); check("page: what was sent stays sent, and is not passed over in silence", sent)
    fresh(); check("page: a link, undo that", lambda: go("click page two") and js("location.hash") == "#two" and go("undo that") and system.until(lambda: js("location.hash") == "", 2))
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=LAB)); threading.Thread(target=site.serve_forever, daemon=True).start()
    def tabs(): S.go("open the other one", [dict(do="go", url=f"http://127.0.0.1:{site.server_port}/quick.html", say="Here it is.")]); there = len(lc.pages()) == 2; r = go("undo that"); return there and "Undo lab" in d.current().read().title or print("   ", there, d.current().read().title)
    fresh(); check("page: it went to another tab, undo that goes back", tabs)
    fresh(); js("city.value='Lisbon'"); check("by the brain: undo with a number, and the answer is what really happened", lambda: S.steps(dict(do="set", id=slot("City"), value="Porto")) and "City" in S.go("hmm I would rather have the old one again", [dict(do="undo", n=1), dict(do="done", say="All sorted.")])["say"] and js("city.value") == "Lisbon")
    T.close()
finally:
    d.watching = False; desk.close(); lc.stop(); h.close()
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)
