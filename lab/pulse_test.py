"""What the PC is doing: jobs, downloads, errors, what is stuck, how busy it is. Made-up programs, and folders, processes and boxes of its own.

    python lab/pulse_test.py plain                        no window; nothing of this PC is read but what the test itself started
    TERPPILOT_LAB=pulse python lab/aside.py lab/pulse_test.py     on the hidden desktop: real message boxes, a window that hangs, a real download in a Chrome
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, privacy, pulse, reflex, system
OUT, good = Path(tempfile.mkdtemp(prefix="pulse-", dir=os.environ.get("TERPPILOT_OUT") or None)), []
DOWN = OUT / "Downloads"; DOWN.mkdir(); GONE = "import time; time.sleep(600)"
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)
def until(test, wait=10):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.05)
    return r
def end(): shutil.rmtree(OUT, True); print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))
privacy.names = privacy.Names(OUT / "private.txt")


class Fake2:
    """user32 with some of its functions replaced."""
    def __init__(self, real, **new): self.real = real; self.__dict__.update(new)
    def __getattr__(self, name): return getattr(self.real, name)


class Pc:
    """A System with made-up windows, and only the folder of this test."""
    def __init__(self, windows=(), card=None): self.files, self.host, self.rows, self.graphic, self.found, self.fresh = Fake(places=dict(downloads=[DOWN])), Fake(live=True), list(windows), card, [], 0
    def windows(self): return self.rows
    def card(self): return self.graphic


def made(before, after, windows=(), card=None, disk=((0, 0), (0, 0)), crashes=(), loud=(), mic=(), cam=()):
    """The picture of a PC with these programs: {number: (name, cores used, gigabytes, minutes since it began, MB a second)}. The looks are a quarter of a second apart, whatever the test takes."""
    p, clock, n = pulse.Pulse.__new__(pulse.Pulse), int((time.time() + 11644473600) * 1e7), [0]
    p.s, p.boxes = Pc(windows, card), Fake(all=list, close=lambda: None, lock=threading.Lock(), past=[])
    def programs():
        n[0] += 1; t = time.perf_counter() - start; busy = sum(x[1] for x in after.values())
        return {0: ("Idle", int((pulse.CORES - busy) * t * 1e7), 0, 0, 0)} | {pid: (name, int(cores * t * 1e7), int(gb * 2**30), int(clock - age * 6e8), int(mb * t * 2**20)) for pid, (name, cores, gb, age, mb) in after.items()}
    start = time.perf_counter(); p.programs, p.drives, p.net = programs, lambda: {"C": (int((time.perf_counter() - start) * 1e7), int((time.perf_counter() - start) * 1e7 * (1 - before)))}, lambda: dict(a=(0, 0))
    p.crashes, p.loud, p.listening = lambda minutes=30: list(crashes), lambda: set(loud), lambda what: list(mic if what == "microphone" else cam)
    return p


def download_pick():
    """A new answer replaces the whole file list. No windows or files are touched."""
    from unittest.mock import patch
    pc, p = system.System.__new__(system.System), pulse.Pulse.__new__(pulse.Pulse)
    pc.kept, pc.windows, p.s = dict(done=[], layouts={}), lambda: [], pc
    at, opened, asked = time.time(), [], []
    file = Fake(st_size=100, st_mtime=at, st_ctime=at)
    files = Fake(path=Fake(basename=os.path.basename, splitext=os.path.splitext, exists=lambda path: True), stat=lambda path: file, startfile=opened.append)
    p.downloads = lambda: ([], [(name, 100, at)])
    pick = lambda: pc.quick("open it", None)
    def blocked(step):
        try: pc.do_file(step, None)
        except system.Trouble: return not opened and not pc.found and not pc.every and not pc.fresh
        return False
    with patch("habits.written_to", return_value=False) as writing, patch.object(system, "os", files), patch.object(system, "starts", return_value=True), patch.object(system, "until", return_value=False):
        def approve(*args):
            asked.append(args)
            writing.return_value = len(asked) == 1      # the browser resumes during the first question
            return True
        pc.host = Fake(approve=approve)
        name = "first.exe"
        pc.every = [name, "old.exe"]
        p.download(); step = pick()
        check("a finished download replaces even a longer list starting with it", step and pc.whole() == [name], pc.whole())
        name = "second.exe"; writing.return_value = True
        s = p.download()
        check("the next download is busy: neither open it nor the prior pick opens the previous file", "still being written" in s and not pick() and blocked(step) and not asked, s)
        writing.return_value = False; p.download(); step = pick()
        writing.return_value = True
        check("the same download resumed before open it", blocked(step) and not asked)
        writing.return_value = False; p.download()
        check("writing resumed during the Run question: even yes does not open it", blocked(pick()) and len(asked) == 1, asked)
        writing.return_value = False; p.download()
        file.st_size += 1
        check("changed since the last answer: ask about the download again", blocked(pick()) and len(asked) == 1)
        file.st_size = 100; p.download(); pc.do_file(pick(), None)
        check("a fresh unchanged download opens once with its own yes", opened == [name] and len(asked) == 2, (opened, asked))
        opened.clear(); name = "page.pdf"; p.download()
        with patch.object(system, "starts", return_value=False):
            pc.windows = lambda: setattr(writing, "return_value", True) or []
            check("a document can resume writing just before it opens too", blocked(pick()) and len(asked) == 2, asked)


def plain():
    # ---- what is understood
    for about, says in dict(
            doing="What is my PC doing?|What's my computer doing right now?|What is running on my PC?|Is my PC busy?|What's keeping my computer so busy?", drive="Why is my disk at 100 percent?|What's hammering my drive?",
            download="Is that download done?|Is my download done yet?|Did the download finish?|How far is the download?|How's my download going?|Is anything downloading?|What's downloading right now?|Are my downloads done?", job="Is the render done yet?|How far is the copy?|How's the build going?|Is my export still running?",
            error="What was that error?|What did that error say?|What was that error message?|What did that popup say?|What just crashed?|Did something just crash?|Why did Blender crash?", stuck="Is anything stuck?|What's frozen?|Which app is not responding?", sound="Where is that sound coming from?|What's making that noise?",
            mic="What's using my microphone?|Is anything listening to my mic?", camera="Is my camera on?|Who is using my webcam?", traffic="What's using my internet?|What is eating all my bandwidth?").items():
        for text in says.split("|"): check(f"{text} is about {about}", (pulse.asked(reflex.plain(text)) or {}).get("about") == about, (reflex.plain(text), pulse.asked(reflex.plain(text))))
    for text in ("Tell me when the download is done.", "Open the download.", "What is this error?", "Is the build done and did the tests pass?", "Is my microphone on?", "What's using my disk?", "What is playing?", "Is it done?", "Download the file.", "Why is this page slow?", "Is my dinner done?", "Mute that sound.", "Copy it.", "What is running late?", "Why is my PC so slow?"):
        check(f"{text} is not for here", pulse.asked(reflex.plain(text)) is None, pulse.asked(reflex.plain(text)))
    t = time.perf_counter(); [pulse.asked("what do you think about the weather up there in the north") for _ in range(200)]; ms = 5 * (time.perf_counter() - t); check("any other sentence costs under a millisecond", ms < 1, ms)

    # ---- how long the battery lasts and the PC has been on: no "1 hours and 0 minutes"
    import psutil
    pc, was, k = system.System.__new__(system.System), getattr(psutil, "sensors_battery", None), system.k; pc.host, pc.pulse = Fake(), Fake(answer=lambda *a: None)
    try:
        for left, want in ((3900, "1 hour 5 minutes"), (3600, "1 hour"), (2400, "40 minutes"), (30, "1 minute"), (7320, "2 hours 2 minutes")):
            psutil.sensors_battery = lambda: Fake(percent=41, power_plugged=False, secsleft=left); said = pc.do_pc(dict(about="battery"), None); check(f"the battery lasts {want}", said == f"The battery is at 41 percent, good for about {want}.", said)
        for on, want in ((0, "1 minute"), (61, "1 hour 1 minute"), (2880, "2 days"), (2945, "2 days and 1 hour"), (4500, "3 days and 3 hours")):
            system.k = Fake(GetTickCount64=type("Ticks", (), dict(__call__=lambda self: on * 60000))()); said = pc.do_pc(dict(about="uptime"), None); check(f"the PC has been on for {want}", said == f"The PC has been on for {want}.", said)
    finally: psutil.sensors_battery, system.k = was, k

    # ---- one sentence about a made-up PC
    calm = {4: ("System", .1, .1, 900, 0), 10: ("chrome.exe", .2, 3, 300, 0)}
    s = made(0, calm).doing(); check("nothing going on", s.startswith("Nothing big is running: the processor at "), s)
    work = {**calm, 20: ("ffmpeg.exe", pulse.CORES / 2, 1, 12, 0), 21: ("cl.exe", 1, .1, .2, 0), 22: ("ninja.exe", .2, .1, 4, 0), 30: ("Spotify.exe", 0, .2, 90, 0), 31: ("Discord.exe", 0, .2, 90, 0)}
    s = made(0, work, loud=[30], mic=[r"C:\x\Discord.exe", r"C:\x\Gone.exe"]).doing()
    check("jobs with their time, one for a whole build, sound and microphone, in one sentence", all(x in s for x in ("converting video with Ffmpeg for 12 minutes", "building a program with Cl for 4 minutes", "sound from Spotify", "letting Discord use the microphone", "mostly Ffmpeg")) and "Gone" not in s and s.count(". ") == 0, s)
    app = [(1, 40, "blender.exe", "Blender"), (2, 41, "HandBrake.exe", "HandBrake 37.4% done"), (3, 10, "chrome.exe", "50% off everything")]
    open_ = {**calm, 40: ("blender.exe", 0.3, 1, 600, 0), 41: ("HandBrake.exe", 3, 1, 600, 0)}
    p = made(0, open_, app); j = p.jobs(p.load(), p.windows()); check("an open program that rests is no job, one with a percentage is, a web page is not", j == [("converting video", "HandBrake.exe", 37, None)], j)
    open_[40] = ("blender.exe", 8, 1, 600, 0); p = made(0, open_, app[:1]); check("an open program that works hard: busy, and not since when", p.job("render", True) == "Blender is still busy. It does not show how far it is.", p.job("render", True))
    check("how far a job is", made(0, open_, app[1:]).job("export", True) == "HandBrake is still converting video, 37 percent done.", made(0, open_, app[1:]).job("export", True))
    p = made(0, open_, [app[1], (4, 41, "HandBrake.exe", "HandBrake 76% done")])
    first = p.job("export", True); p.s.rows.reverse(); second = p.job("export", True)
    check("two jobs in one app: the percentage follows the window in front", "37 percent" in first and "76 percent" in second, (first, second))
    try: made(0, calm).job("render", True); no = ""
    except pilot.Unsure as e: no = str(e)
    check("no render: the planner looks at the window", no); check("and when the planner asks, it gets words", "no render" in made(0, calm).job("render", False))

    zoom = {**calm, 42: ("Photoshop.exe", 2, 1, 600, 0), 43: ("photo.exe", 2, 1, 600, 0), 44: ("Setup.exe", 2, 1, 1, 0)}
    p = made(0, zoom, [(1, 42, "Photoshop.exe", "plum.psd @ 66.7% (RGB/8)"), (2, 43, "photo.exe", "plum.afphoto (75.2%)"), (3, 44, "Setup.exe", "(45%) Installing")]); j = p.jobs(p.load(), p.windows()); check("how big a picture is shown is not how far it is", j == [("busy", "Setup.exe", 45, None)], j)

    # ---- what holds the PC back
    s = made(1, {**calm, 20: ("backup.exe", .5, 1, 9, 300)}).drive(); check("a drive, and who reads and writes the most", s.startswith("Drive C has no pause, and Backup reads and writes the most, "), s)
    s = made(.2, calm).drive(); check("a drive that rests", re.match(r"No drive has much to do right now: C is busy (?:19|2\d) percent of the time\.$", s), s)
    s = made(1, calm, card=(99, 70, 1, 2, [("Game", 95)])).held(); check("for the repairs: the drive and the graphics card", s == [("drive", "Drive C has no pause."), ("card", "The graphics card is at 99 percent, busiest with Game.")], s)
    s = made(.2, calm, card=(40, 70, 1, 2, [])).held(); check("and nothing when there is nothing", s == [], s)

    # ---- private programs are left out, and nothing false is said for it
    privacy.names.add("Vault"); secret = {**calm, 50: ("vault.exe", pulse.CORES * .9, 9, 9, 500), 51: ("KeePass.exe", 1, 1, 1, 0)}
    p = made(1, secret, [(5, 50, "vault.exe", "Vault 40%"), (6, 10, "chrome.exe", "Vault - Google Chrome")], loud=[50], mic=[r"C:\x\vault.exe"], cam=[r"C:\x\vault.exe"], crashes=[(time.time() - 60, "vault.exe", "crashed")])
    every = " ".join([p.doing(), p.drive(), str(p.held()), p.sound(), p.using("microphone"), p.using("camera"), p.job("render", False), p.error("", False), p.stuck(), str(p.windows())]); check("a private program is named nowhere", not re.search("(?i)vault|keepass", every), every)
    check("and no other program gets the blame for it", p.drive().startswith("Drive C has no pause, and an app you want left alone reads and writes the most, ") and "mostly an app you want left alone" in p.doing(), (p.drive(), p.doing()))
    note = pulse.Boxes(); note.past = [(time.time(), "other.exe", "Oh", "Vault could not start"), (time.time(), "other.exe", "Oh", "It failed")]; got = [x[3] for x in note.all()]; note.close(); check("nor a message that names it", "It failed" in got and not any("Vault" in x for x in got), got)
    kind = pulse.native.kind; pulse.native.kind = lambda h: "Ghost" if h == 7 else kind(h); pulse.u = Fake2(pulse.u, HungWindowFromGhostWindow=lambda h: 9, GetWindowThreadProcessId=lambda h, at: setattr(at._obj, "value", os.getpid()))
    s = made(0, calm, [(7, 4, "dwm.exe", "Plum (Not Responding)")]).stuck(); v = made(0, calm, [(7, 4, "dwm.exe", "Vault (Not Responding)")]).stuck(); pulse.u, pulse.native.kind = pulse.u.real, kind
    check("the picture Windows shows of a window that hangs counts as its program, not as the desktop", s == "Python is not responding.", s); check("and a private one has no name", v == "An app you want left alone is not responding.", v)
    check("but the camera is not said to be off", p.using("camera") == "An app you want left alone is using the camera.", p.using("camera"))
    (DOWN / "Vault papers.pdf").write_bytes(b"x" * 100); check("nor a file with its name", "nothing new" in p.download(), p.download()); (DOWN / "Vault papers.pdf").unlink()
    long = DOWN / ("monthly report " * 4 + "Vault.pdf.crdownload"); long.write_bytes(b"x" * 100)
    s = p.download(); long.unlink(); check("a private name beyond the part it would say still hides the download", "nothing new" in s, s)
    check("camera and microphone when nobody has them", made(0, calm, mic=["Old_8wekyb3d8bbwe"]).using("mic") == "Nothing is using the mic right now.")
    check("an app from the Store is found by its program", made(0, {**calm, 60: ("ms-teams.exe", 0, 1, 1, 0)}, cam=["MSTeams_8wekyb3d8bbwe"]).using("webcam") == "Ms-teams is using the camera.", made(0, {**calm, 60: ("ms-teams.exe", 0, 1, 1, 0)}, cam=["MSTeams_8wekyb3d8bbwe"]).using("webcam"))

    # ---- Windows' own log
    at = '<Event><System><Provider Name="Application {}"/><TimeCreated SystemTime="2026-12-22T10:00:00.123Z"/></System><EventData>{}</EventData></Event>'
    x = pulse.crash(at.format("Error", '<Data Name="AppName">blender.exe</Data><Data Name="AppVersion">4</Data><Data Name="AppTimeStamp">1</Data><Data Name="ModuleName">nvoglv64.dll</Data>')); check("a crash, and in which part", x and x[1:] == ("blender.exe", "crashed in nvoglv64.dll"), x)
    x = pulse.crash(at.format("Hang", "<Data>a.exe</Data><Data>1</Data><Data>2</Data><Data>01dc</Data>")); check("one that hung", x and x[1:] == ("a.exe", "stopped responding and was closed"), x)
    p = made(0, calm, crashes=[(time.time() - 200, "blender.exe", "crashed in nvoglv64.dll"), (time.time() - 900, "other.exe", "crashed")]); check("the last one is told", p.error("", True) == "Blender crashed in nvoglv64.dll 3 minutes ago.", p.error("", True))
    p.crashes = lambda minutes=30: [(time.time() - 1200, "old.exe", "crashed")]
    try: p.error("", True); no = ""
    except pilot.Unsure as e: no = str(e)
    check("one from twenty minutes ago is not that error: the planner looks", no); check("and is told when the planner asks", p.error("", False) == "Old crashed 20 minutes ago.", p.error("", False))
    p.crashes = lambda minutes=30: [(time.time() - 900, "other.exe", "crashed")]
    p.crashes = lambda minutes=30: [(time.time() - 100, "other.exe", "crashed")]; x = pulse.asked("why did it crash"); check("why did it crash: the last one", p.error(x["which"], True) == "Other crashed 2 minutes ago.", x)
    p.crashes = lambda minutes=30: [(time.time() - 900, "other.exe", "crashed")]
    check("or the one he names", p.error("other", True) == "Other crashed 15 minutes ago.", p.error("other", True))

    # Some downloads go straight to their final name.
    download_pick()
    from unittest.mock import patch
    f = DOWN / "movie.mp4"; f.write_bytes(b"x" * 100)
    with patch("habits.written_to", return_value=True):
        s = p.download(); check("a file still open for writing is not done or ready to open", "still being written" in s and not p.s.found, (s, p.s.found))
    s = p.download(); f.unlink(); check("once closed it can be opened", "movie.mp4 is done" in s and p.s.found == [str(f)], (s, p.s.found))

    # ---- the real thing, with a process and a folder of its own
    burn = subprocess.Popen([getattr(sys, "_base_executable", sys.executable), "-c", "while 1: pass"], creationflags=0x08000000)         # in a .venv, python.exe only starts another one
    pulse.JOBS["python"] = "rendering"; q = made(0, {}); mine = os.getpid()
    q.programs = lambda: {pid: x for pid, x in pulse.Pulse.programs().items() if pid in (0, burn.pid, mine)}; q.drives, q.net = pulse.drives, pulse.net
    try:
        x = until(lambda: (lambda g: g["who"].get("python.exe", {}).get("cpu", 0) > 15 and g)(q.load(.4))); check("a real process at work is seen, and this program under its own name", x and "TerpPilot" in x["who"] and x["who"]["python.exe"]["pids"] == {burn.pid}, x)
        check("the drives and the whole load are real numbers", x and 0 < x["cpu"] <= 100 and x["disk"] and all(0 <= v <= 100 for v in x["disk"].values()), x and (x["cpu"], len(x["disk"])))
        j = q.job("render", True); check("and is a job with its time", re.match(r"Python is still rendering, for \d+ seconds? now\.", j), j)
    finally: burn.kill(); pulse.JOBS.pop("python")
    downloads(made(0, calm)); app_()


def downloads(p):
    check("nothing there", p.download().startswith("Nothing is downloading"), p.download())
    old = DOWN / "movie.mkv.crdownload"; old.write_bytes(b"x" * 1000); os.utime(old, (time.time() - 9000,) * 2); check("one he gave up long ago does not count", p.download().startswith("Nothing is downloading"), p.download())
    half, on = DOWN / "big set.zip.crdownload", threading.Event()
    def fetch():
        with open(half, "wb") as f:
            while not on.is_set(): f.write(b"x" * 200_000); f.flush(); time.sleep(.02)
    t = threading.Thread(target=fetch); t.start(); until(half.exists)
    time.sleep(.2); s = p.download(); check("a download that runs, with its size and speed", re.match(r"Still downloading: big set\.zip, [\d.]+ [KM]B so far at [\d.]+ [KM]B a second\.$", s), s); d = p.doing(); check("the whole picture knows it as well", "downloading big set.zip, " in d, d)
    with open(DOWN / "Unconfirmed 1234.crdownload", "wb") as f:
        f.write(b"x" * 5000); f.flush(); s = p.download(); check("two at once, one without a name yet", "big set.zip" in s and "a file, 5 KB so far" in s, s)
    (DOWN / "Unconfirmed 1234.crdownload").unlink(); on.set(); t.join()
    os.utime(half, (time.time() - 50,) * 2); s = p.download(); check("one that stands still", re.match(r"It stands still: big set\.zip, .* so far and nothing new for \d+ seconds\.$", s), s)
    half.rename(DOWN / "big set.zip"); s = p.download(); check("done, and it is the file he means next", re.match(r"big set\.zip is done, [\d.]+ [KM]B, \d+ (?:second|minute)s? ago\.$", s) and [Path(x).name for x in p.s.found] == ["big set.zip"] and time.time() - p.s.fresh < 5, (s, p.s.found))
    k, f = pulse.k, DOWN / "years old.txt"; f.write_text("edited today"); h = k.CreateFileW(str(f), 0x100, 7, None, 3, 0, None); k.SetFileTime(pulse.c.c_void_p(h), pulse.c.byref(pulse.c.c_longlong(int((time.time() - 9e7 + 11644473600) * 1e7))), None, None); k.CloseHandle(h)
    check("an old file that was worked on is no new download", "big set.zip is done" in p.download() and "years old" not in str(p.downloads()), p.downloads()); f.unlink()
    [(DOWN / f"old {i}.txt").write_bytes(b"x") for i in range(1500)]; t = time.perf_counter(); s = p.download(); ms = 1000 * (time.perf_counter() - t); check("1,500 files in the folder", re.match(r"old \d+\.txt is done|big set", s) and ms < 3000, (s, ms)); print(f"     {ms:.0f} ms for 1,500 files")
    p.s.files.places = dict(downloads=[OUT / "not there"]); check("no such folder", p.download().startswith("Nothing is downloading"), p.download()); p.s.files.places = dict(downloads=[DOWN])
    check("Firefox' names are put right", p.called("x/big.Xy12aB_3.zip.part", (".part",)) == "big.zip" and p.called("x/setup.exe.part", (".part",)) == "setup.exe")
    [f.unlink() for f in DOWN.iterdir()]


def app_():
    """The app itself: his words, the call, its log and the planner, with stand-ins for the driver and the model."""
    import accounts, app, hands, native, parts, pc
    how, real, seen = OUT / "mode.json", subprocess.Popen, []; how.write_text("{}")
    def popen(cmd, *a, **k):
        kind = {"fake-claude": "claude", str(hands.DRIVER): "driver"}.get(str(cmd[0])) if isinstance(cmd, list) else None
        return real([sys.executable, str(Path(__file__).with_name("standin.py")), kind, str(how)], *a, **{**k, "cwd": os.getcwd()}) if kind else real(cmd, *a, **k)
    subprocess.Popen, accounts.program = popen, lambda who: "fake-claude"; pc.playing, pc.volume, native.locked = lambda: {}, lambda: None, lambda: False
    system.places, system.Clip, system.Sound = lambda: dict(downloads=[DOWN]), lambda: Fake(now=("", 0), past=[], close=lambda: None), Fake
    pulse.box = lambda h: None; p = made(0, {4: ("System", .1, .1, 900, 0)}, crashes=[]); pulse.Pulse.programs, pulse.Pulse.crashes, pulse.Pulse.windows = staticmethod(p.programs), staticmethod(lambda minutes=30: []), lambda self: []
    parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["system"]
    s = app.Session(lambda **m: seen.append(m), set(), OUT / "data/calls")
    asked = lambda: [m["what"] for l in (open(f"{how}.log", encoding="utf-8") if Path(f"{how}.log").exists() else ()) if (m := json.loads(l))["kind"] == "claude" and "Warm up" not in m["what"]]
    log = lambda: "".join(f.read_text("utf-8") for f in (OUT / "data/calls").glob("*.jsonl"))
    try:
        check("the add-on is up", "system" in s.host.addons, s.host.failed); (DOWN / "plum tart.zip").write_bytes(b"x" * 4000); n = len(asked())
        t = time.perf_counter(); r = s.errand("Is that download done?", 30); ms = 1000 * (time.perf_counter() - t)
        check("asked in the app: answered", r["say"].startswith("plum tart.zip is done, 4 KB, "), r); check("without the model", len(asked()) == n and r["calls"] == 0, asked()[n:]); print(f"     {ms:.0f} ms from the sentence to the answer")
        check("it is said, not only shown", any(x.get("aloud") for x in r["steps"]), r["steps"]); check("no name of a file in the log", log() and "plum" not in log(), log()[-600:])
        r = s.errand("What was that error?", 30); check("no error known: the planner looks at the window", len(asked()) == n + 1 and r["say"] == "Fine.", (r, len(asked()) - n))
        now = s.host.system.pulse; now.boxes.past = [(time.time() - 60, "tool.exe", "Tool", "Disk quota exceeded"), (time.time() - 3, "plum.exe", "Oh", "It failed")]
        r = s.errand("What was that error?", 30); check("one that came up: told at once", len(asked()) == n + 1 and r["say"] == "Plum said: Oh. It failed.", r)
        s.host.privacy = None; now.forget(time.time() - 30); check("what he has it forget is gone, what was before stays", [x[1] for x in now.boxes.past] == ["tool.exe"], now.boxes.past)
        how.write_text(json.dumps(dict(steps=[dict(do="sys", act="pc", about="download"), dict(do="look")]))); s.errand("Check whether my zip has arrived and then tell me about it in a poem.", 20);
        check("the planner can ask for it too, and gets the sentence", any("plum tart.zip is done" in x for x in asked()[n + 1:]), asked()[-1][-500:]); check("and the log still has no name", "plum" not in log(), [x for x in log().splitlines() if "plum" in x][:2])
    finally: s.stop(); [x.close() for x in (s.host, s.hands, s.terppilot.brain)]


FORMS = r'''Add-Type -AssemblyName System.Windows.Forms; [Windows.Forms.Application]::EnableVisualStyles()
Add-Type @"
using System; using System.Runtime.InteropServices;
public class T {
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct Ctx { public int size, flags; public string source; public ushort arch, lang; public string dir; public IntPtr id; public string app; public IntPtr module; }
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr CreateActCtx(ref Ctx c);
  [DllImport("kernel32.dll")] static extern bool ActivateActCtx(IntPtr c, out IntPtr cookie);
  [DllImport("kernel32.dll")] public static extern void Sleep(int ms);
  [DllImport("comctl32.dll", CharSet = CharSet.Unicode)] static extern int TaskDialog(IntPtr o, IntPtr i, string t, string m, string c, int b, IntPtr k, out int p);
  public static int Box(string t, string m, string c) {      // the newer kind of box is only there for programs that say they know it, and PowerShell does not
    var x = new Ctx { flags = 8, source = Environment.SystemDirectory + "\\shell32.dll", id = (IntPtr)124 }; x.size = Marshal.SizeOf(x); IntPtr k; int p;
    ActivateActCtx(CreateActCtx(ref x), out k); return TaskDialog(IntPtr.Zero, IntPtr.Zero, t, m, c, 1, (IntPtr)65534, out p); } }
"@
$f = New-Object Windows.Forms.Form; $f.Text = 'Pack job 45%'; $f.SetBounds(50, 50, 400, 300); $f.Show()
while ($true) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 30
  if (Test-Path 'DIR\go.txt') { $w = Get-Content 'DIR\go.txt'; Remove-Item 'DIR\go.txt'
    switch ($w) { 'error' { [void][Windows.Forms.MessageBox]::Show("The file plan.txt could not be saved.`nThe disk is write-protected.", 'Save', 0, 16) }
      'ask' { [void][Windows.Forms.MessageBox]::Show('Keep the draft for Maya?', 'Close', 4, 32) }
      'new' { [void][T]::Box('Uploader', 'Upload failed', 'The server at files.example did not answer.') }
      'hang' { [T]::Sleep(60000) } } } }'''


def desk():
    """Real boxes, a real window that hangs and a real download."""
    import http.server, lab_chrome, native
    from hands import Hands
    (OUT / "forms.ps1").write_text(FORMS.replace("DIR", str(OUT)), "utf-8")
    form = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(OUT / "forms.ps1")], creationflags=0x08000000); hands = Hands("pulselab"); own = {form.pid}
    s = system.System(Fake(said="", live=False, desktop=Fake(allowed=lambda pid: pid in own), private=lambda: None), Fake(now=("", 0), past=[], close=lambda: None), Fake(), Fake(), dict(downloads=[DOWN]), wait=0); p = s.pulse; p.crashes = lambda minutes=30: []
    box = lambda: next((h for h, pid, _ in native.titles() if pid == form.pid and native.kind(h) == "#32770"), None); post = lambda h, m, a=0: pulse.u.PostMessageW(pulse.w.HWND(h), m, a, 0)
    def tell(what): (OUT / "go.tmp").write_text(what); (OUT / "go.tmp").rename(OUT / "go.txt")
    def shows(what): tell(what); h = until(box, 15); time.sleep(.5); return h
    def away(h): [post(h, 0x111, n) for n in (1, 2, 7)]; until(lambda: not box())        # OK, Cancel, No
    try:
        check("the practice window is up", until(lambda: any("45%" in x[3] for x in s.windows()), 40)); check("nothing went wrong yet", p.error("", False).startswith("No program"), p.error("", False))
        away(shows("error")); check("an error box that is gone again", not box() and p.error("", True) == "Powershell said: Save. The file plan.txt could not be saved. The disk is write-protected.", p.boxes.past)
        away(shows("new")); check("one of the newer sort", not box() and p.error("", True) == "Powershell said: Uploader. Upload failed The server at files.example did not answer.", p.boxes.past)
        n = len(p.boxes.past); away(shows("ask")); check("a question is not kept", len(p.boxes.past) == n == 2, p.boxes.past)
        late = pulse.Boxes(); h = shows("error"); late.past.clear(); check("one that was there first is found while it is open", [x[3][:12] for x in late.all()] == ["The file pla"], late.past); late.close(); away(h)
        p.forget(); privacy.names.add("Uploader"); away(shows("new")); check("nor one of a private app", not p.boxes.past, p.boxes.past); privacy.names.drop("Uploader")
        check("nothing is stuck", p.stuck().startswith("Nothing is stuck"), p.stuck())
        tell("hang"); t = time.time(); until(lambda: [post(x[0], 0x201) for x in s.windows()] and p.hung(), 25); check("a window that hangs is named", p.stuck() == "Powershell is not responding.", p.stuck()); print(f"     Windows knew after {time.time() - t:.0f} s")
        a = p.held(); check("and is the first thing said when he asks why it is slow", a[:1] == [("hung", "Powershell is not responding.")], a)

        # a real download: 40 MB in four seconds and more, from this very PC
        class Web(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                self.send_response(200); big = "big" in self.path; self.send_header("Content-Type", "application/zip" if big else "text/html")
                if big: self.send_header("Content-Length", str(40 << 20)); self.send_header("Content-Disposition", 'attachment; filename="sample set.zip"')
                self.end_headers()
                try:
                    for _ in range(80 if big else 1): self.wfile.write(b"\x07" * (512 << 10) if big else b"<title>Practice</title>hello"); time.sleep(.05 if big else 0)
                except OSError: pass
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); web.handle_error = lambda *a: None; threading.Thread(target=web.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{web.server_port}/"
        chrome, _ = lab_chrome.start(hands, at)
        try:
            tab = lab_chrome.Tab(until(lambda: next((x for x in lab_chrome.pages() if x["url"].startswith(at)), None))["webSocketDebuggerUrl"])
            tab.call("Page.setDownloadBehavior", behavior="allow", downloadPath=str(DOWN)); tab.call("Runtime.evaluate", expression=f"location.href='{at}big'")
            until(lambda: list(DOWN.glob("*.crdownload"))); time.sleep(1); x = p.download(); check("Chrome downloads", re.match(r"Still downloading: (?:a file|sample set\.zip), [\d.]+ [KM]B so far at [\d.]+ [KM]B a second\.$", x), x)
            until(lambda: not list(DOWN.glob("*.crdownload")) and list(DOWN.glob("*.zip")), 40); x = p.download(); check("and is done", re.match(r"sample set\.zip is done, 40 MB, \d+ seconds? ago\.$", x), x)
        finally: chrome.kill(); lab_chrome.stop(); web.shutdown()
    finally: form.kill(); s.close(); hands.close(); time.sleep(1); shutil.rmtree(lab_chrome.HOME, True)


if "plain" in sys.argv: plain()
elif os.environ.get("TERPPILOT_LAB"): desk()
else: sys.exit("run this through lab/aside.py, or with: plain")
end()
