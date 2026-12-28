"""system.py: windows, clipboard, files, screenshots, OBS, sound, power.

    TERPPILOT_LAB=system python lab/aside.py lab/system_test.py     on the hidden desktop: own windows, own Chrome, a folder on U:, stand-ins for hardware
    python lab/system_test.py real                               only reads the real PC, and prints counts and times

The clipboard is one per window station, so on the hidden desktop it would still be his. Its test runs in a window station of its own.
"""
from here import LAB, ROOT, SCRATCH
import collections, ctypes as c, datetime as dt, os, re, shutil, subprocess, sys, threading, time, types
from ctypes import wintypes as w
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import system, native, pc
from system import u, k
ROOT, good, slow = Path(SCRATCH + "/system"), [], []
def check(name, f, limit=None):
    s = time.perf_counter()
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    ms = 1000 * (time.perf_counter() - s); good.append(bool(ok))
    if limit and ms > limit: slow.append(name)
    print("PASS" if ok else "FAIL", f"{name:52}{ms:7.0f} ms", why, "" if ok or why else repr(ok)[:200]); return ok
def refuses(f, *a, says=""):
    try: f(*a)
    except pc.Trouble as e: return says in str(e) or print("   it said:", e)
    print("   it did not refuse")
def end(): print(f"{sum(good)}/{len(good)}", "over the limit: " + ", ".join(slow) if slow else ""); sys.stdout.flush(); os._exit(0 if all(good) else 1)

# ---- a clipboard of its own ---------------------------------------------------
def station():
    n = w.DWORD(); b = c.create_unicode_buffer(200); u.GetProcessWindowStation.restype = w.HANDLE
    u.GetUserObjectInformationW(w.HANDLE(u.GetProcessWindowStation()), 2, b, 400, c.byref(n)); return b.value
if "clip" in sys.argv:              # makes the station, then starts the real test inside it
    import aside, msvcrt
    u.CreateWindowStationW.restype = u.CreateDesktopW.restype = w.HANDLE; u.CreateDesktopW.argtypes = [w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p]
    aside.alone(2.4)            # Windows gives one user one spare station, so two of these tests at once would share a clipboard. lab/check.py ends every test after 170 s
    st = u.CreateWindowStationW(None, 0, 0x37F, None); assert st and u.SetProcessWindowStation(w.HANDLE(st)) and station() != "WinSta0"
    assert u.CreateDesktopW("d", None, None, 0, 0x10000000, None)
    s, p = aside.Startup(), aside.Made(); s.cb, s.desktop, s.flags = c.sizeof(s), station() + "\\d", 0x100
    hs = [msvcrt.get_osfhandle(f.fileno()) for f in (sys.stdin, sys.stdout, sys.stderr)]; [k.SetHandleInformation(w.HANDLE(x), 1, 1) for x in hs]; s.i, s.o, s.e = hs
    line = c.create_unicode_buffer(subprocess.list2cmdline([sys.executable, "-u", __file__, "inner"]))
    assert k.CreateProcessW(None, line, None, None, True, 0x08000000, None, None, c.byref(s), c.byref(p))
    k.WaitForSingleObject(w.HANDLE(p.process), 60000); code = w.DWORD(); k.GetExitCodeProcess(w.HANDLE(p.process), c.byref(code)); os._exit(code.value)
if "inner" in sys.argv:
    if station() == "WinSta0": print("FAIL this is his own clipboard; nothing was touched"); os._exit(1)
    from PIL import Image
    C = system.Clip(); C.up.wait(2); print("     clipboard station:", station())
    noticed, note = [], C.note; C.note = lambda: (lambda n: (note(), noticed.append(n)))(u.GetClipboardSequenceNumber())
    def other(*formats):            # another program copies something
        with C.lock:
            C.open(); u.EmptyClipboard()
            for kind, data in formats:
                h = k.GlobalAlloc(2, len(data)); c.memmove(k.GlobalLock(h), data, len(data)); k.GlobalUnlock(h); u.SetClipboardData(kind, h)
            u.CloseClipboard()
        n, end_ = u.GetClipboardSequenceNumber(), time.time() + 6       # until it was noticed, however busy the PC is
        while max(noticed, default=0) < n and time.time() < end_: time.sleep(.01)
    T = lambda s: (13, s.encode("utf-16-le") + b"\0\0"); reg = u.RegisterClipboardFormatW
    check("copy a text and read it back", lambda: C.text("Grüße 👋\nline two") is None and C.look() == ("text", "Grüße 👋\nline two"), 50)
    check("what other programs copy is remembered", lambda: (other(T("first")), other(T("second")), list(C.past)[:3])[2] == ["second", "first", "Grüße 👋\nline two"])
    check("the same text twice counts once, newest first", lambda: (other(T("first")), list(C.past)[:2])[1] == ["first", "second"])
    check("a password manager's text is never read", lambda: (other(T("hunter2"), (reg("ExcludeClipboardContentFromMonitorProcessing"), b"\0")), C.look() == ("private", "") and "hunter2" not in C.past and C.now == ("private", 0))[1])
    check("nor one kept out of the clipboard history", lambda: (other(T("hunter3"), (reg("CanIncludeInClipboardHistory"), bytes(4))), C.look()[0] == "private" and "hunter3" not in C.past)[1])
    check("but one that allows it is read", lambda: (other(T("fine"), (reg("CanIncludeInClipboardHistory"), b"\1\0\0\0")), C.look() == ("text", "fine"))[1])
    big = Image.effect_noise((3840, 2160), 60).convert("RGB")
    check("a 4K picture", lambda: C.image(big) is None and C.look()[0] == "picture", 300)
    check("files", lambda: C.files(["C:/a b.txt", "C:/c.txt"]) is None and C.look() == ("files", "C:/a b.txt\nC:/c.txt"), 50)
    check("20 are kept", lambda: ([other(T(f"n{i}")) for i in range(25)], len(C.past) == 20 and C.past[0] == "n24")[1])
    C.close(); end()

class Clip:                         # a stand-in clipboard
    def __init__(s): s.past, s.now, s.kind = collections.deque(maxlen=20), ("nothing", 0), "nothing"; s.im = s.got = None
    def look(s): return s.kind, s.past[0] if s.kind == "text" else "secret.txt" if s.kind == "files" else ""
    def text(s, t): s.kind = "text"; s.past.appendleft(t)
    def image(s, im): s.kind, s.im = "picture", im
    def files(s, x): s.kind, s.got = "files", x
    def close(s): pass
class Volume:
    def __init__(s, v=.5): s.v, s.m = v, 0
    def GetMute(s): return s.m
    def SetMute(s, m, _): s.m = int(m)
    def GetMasterVolume(s): return s.v
    def SetMasterVolume(s, v, _): s.v = v
class Sound:
    def __init__(s): s.now, s.v, s.m = "a", Volume(), Volume()
    def all(s, flow=0): return [(i, n, i == s.now) for i, n in (("a", "Speakers (Realtek Audio)"), ("b", "Headphones (Arctis Nova Pro)"))]
    def use(s, i): s.now = i
    def apps(s): return [(os.getpid(), s.v)]
    def mic(s): return s.m
class Power:
    def __init__(s): s.did = []
    def __getattr__(s, n): return lambda *a: s.did.append((n, *a)) or True
class Host:
    def __init__(s, pids=(), hands=None):
        s.said, s.yes, s.asked, s.spoke, s.hands = "", True, [], [], hands; s.desktop = types.SimpleNamespace(only=set(pids), numbers={}, front=None, open=s.no); s.desktop.allowed = lambda p: p in s.desktop.only
        import pilot; s.terppilot = pilot.TerpPilot(None, None, None)
    def no(s, name): raise RuntimeError("not installed")
    def approve(s, what, item=""): s.asked.append(what); return s.yes
    def say(s, t): s.spoke.append(t)

if "real" in sys.argv:              # reads only
    H = Host(); H.desktop.allowed = lambda p: True
    t = time.perf_counter(); S = system.System(H, Clip(), wait=0); print(f"     built in {1000 * (time.perf_counter() - t):.0f} ms"); do = lambda act, **a: S.serve(dict(a, do="sys", act=act), None); S.sound.all()
    for about in "cpu memory gpu disk network battery uptime all".split():
        out = []; check("pc " + about, lambda: out.append(do("pc", about=about)) is None and out[0], 300)
        print("    ", re.sub(r"[A-Za-z.]*[A-Z][\w.]*(?: [\w.]+)? (?=with)", "<app> ", re.sub(r"busiest with .*", "busiest with <app>.", out[0])) if out else "")
    check("open windows", lambda: print("    ", len(S.windows())) is None, 50)
    check("sound devices", lambda: print("     plays", len(S.sound.all(0)), "records", len(S.sound.all(1)), "in use", sum(x[2] for x in S.sound.all(0))) is None, 100)
    check("apps with sound", lambda: print("    ", len(S.sound.apps())) is None, 100); check("microphone read", lambda: do("mic").startswith("Your microphone is"), 100)
    check("virtual desktops", lambda: print("     showing, how many:", S.spaces()) is None, 20)
    d = system.Display(); check("Windows would set the screens as they are (only asked)", lambda: all(d.set(s[0], d.modes(s[0])[0], True) for s in pc.screens()) and d.join(d.joined(), True), 500)
    check("screens that take a brightness", lambda: print("    ", len(S.lamps())) is None, 300)
    b = S.button("recordButton")
    if not b: print("SKIP OBS is not open")
    else: check("OBS record button is found", lambda: b and re.match("(Start|Stop) Rec", b.CurrentName), 300)
    for s in pc.screens(): r = s[1]; check(f"picture of a {r.right - r.left}x{r.bottom - r.top} screen, in memory only", lambda: system.picture(box=(r.left, r.top, r.right, r.bottom)).size == (r.right - r.left, r.bottom - r.top), 300)
    t = time.perf_counter(); [e.wait(60) for e in S.files.ready.values()]
    print("     files known:", sum(map(len, S.files.dirs.values())), "in", len(S.files.dirs), f"folders after {time.perf_counter() - t:.1f} s")
    check("find last night's recording", lambda: print("    ", S.files.find(kind="video", where="recordings", when="last night")[1], "found") is None, 100)
    check("find pdfs from this month", lambda: print("    ", S.files.find(kind="pdf", when="this month")[1], "found") is None, 300)
    check("find by a word everywhere", lambda: print("    ", S.files.find("invoice")[1], "found") is None, 300)
    t = time.process_time(); time.sleep(5); print(f"     idle: {(time.process_time() - t) / 5:.2%} of one core with {threading.active_count()} threads")
    S.close(); end()

# ---- everything else, on the hidden desktop -----------------------------------
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py, or with: real")
before = u.GetClipboardSequenceNumber()
r = subprocess.run([sys.executable, "-u", __file__, "clip"], capture_output=True, encoding="utf-8", timeout=200); print(r.stdout, r.stderr[-800:]); good.append(r.returncode == 0)
print("     his own clipboard was not touched by this:", before == u.GetClipboardSequenceNumber())

now = dt.datetime(2026, 12, 22, 4, 40); T = lambda *a: dt.datetime(2026, 12, *a).timestamp(); inside = lambda when, *a, at=now: (lambda s: s[0] <= T(*a) <= s[1])(system.span(when, at))
check("times, at 4:40 in the morning", lambda: inside("last night", 22, 2) and inside("today", 21, 22) and inside("yesterday", 21, 15) and not inside("last night", 21, 9) and inside("sunday", 20, 12) and inside("2 days ago", 20, 9) and inside("last week", 16, 1))
check("times, in the afternoon", lambda: (lambda n: inside("last night", 21, 23, at=n) and not inside("last night", 22, 13, at=n) and not inside("today", 21, 23, at=n) and inside("last 3 hours", 22, 14, at=n))(dt.datetime(2026, 12, 22, 16)))
check("February 29 is the last one there was, also in a year without one", lambda: [dt.datetime.fromtimestamp(system.span(t, dt.datetime(y, 7, 1, 12))[0]).strftime("%Y-%m-%d") for y, t in ((2026, "february 29"), (2027, "last february 29"), (2028, "29 feb"))] == ["2024-02-29", "2024-02-29", "2028-02-29"])
check("and there is no February 31, nor a 29th in 2023", lambda: refuses(system.span, "february 31") and refuses(system.span, "february 29 2023"))
check("a time nobody understands", lambda: refuses(system.span, "the before times"))

D = ROOT / "files"; shutil.rmtree(D, True)
for p in ("Downloads/Tax Report 2026.pdf", "Downloads/InvoiceAcme.pdf", "Downloads/setup.exe", "Documents/taxes/notes.txt", "Documents/node_modules/x/report.pdf", "obs/2026-12-21 23-10-00.mp4", "obs/old.mp4", "Pictures/cat.png"):
    (D / p).parent.mkdir(parents=True, exist_ok=True); (D / p).write_bytes(b"x" * 5000)
os.utime(D / "obs/old.mp4", (1, 1)); os.utime(D / "obs/2026-12-21 23-10-00.mp4", (time.time() + 1,) * 2)
FILES = dict(downloads=[D / "Downloads"], documents=[D / "Documents"], pictures=[D / "Pictures"], recordings=[D / "obs"], videos=[D / "obs"], screenshots=[D / "Pictures/TerpPilot"])
FORMS = r'''Add-Type -AssemblyName System.Windows.Forms; [Windows.Forms.Application]::EnableVisualStyles()
Add-Type 'using System.Runtime.InteropServices; public class A { [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(System.IntPtr v); }'; [void][A]::SetProcessDpiAwarenessContext([IntPtr](-4))
function F($t, $x, $y, $w, $h) { $f = New-Object Windows.Forms.Form; $f.Text = $t; $f.StartPosition = 'Manual'; $f.SetBounds($x, $y, $w, $h); $f }
$a = F 'Alpha Notes' 200 150 900 600; $b = F 'Beta Chat' 400 250 1000 700; $c = F 'Gamma Player' 100 100 700 500; $o = F 'OBS 32 - test' 300 300 500 300
$t = New-Object Windows.Forms.TextBox; $t.Multiline = $true; $t.Dock = 'Fill'; $t.Name = 'note'; $t.Text = "Hello brave new world`r`nsecond line"; $a.Controls.Add($t); $a.Add_Shown({ $t.Select(6, 9) })
$c.BackColor = 'OrangeRed'; $b.MinimumSize = New-Object Drawing.Size 2600, 400
$r = New-Object Windows.Forms.Button; $r.Name = 'recordButton'; $r.Text = 'Start Recording'; $r.SetBounds(10, 10, 200, 40); $p = New-Object Windows.Forms.Button; $p.Name = 'pauseRecordButton'; $p.Text = 'Pause Recording'; $p.SetBounds(10, 60, 200, 40); $p.Visible = $false
$r.Add_Click({ if ($r.Text -eq 'Start Recording') { $r.Text = 'Stop Recording'; $p.Visible = $true } else { [IO.File]::WriteAllText('OBSDIR\new take.mp4', 'video'); $r.Text = 'Start Recording'; $p.Visible = $false } })
$p.Add_Click({ $p.Text = if ($p.Text -eq 'Pause Recording') { 'Unpause Recording' } else { 'Pause Recording' } }); $o.Controls.Add($r); $o.Controls.Add($p)
$a, $b, $c, $o | ForEach-Object { $_.Show() }; [Windows.Forms.Application]::Run()'''.replace("OBSDIR", str(D / "obs"))
(ROOT / "forms.ps1").write_text(FORMS, "utf-8"); forms = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "forms.ps1")], creationflags=0x08000000)
from hands import Hands
hands = Hands("systemlab"); H = Host([forms.pid], hands); S = system.System(H, Clip(), Sound(), Power(), FILES, wait=0, used=ROOT / "recent"); S.obs = ("powershell.exe", "")
W = lambda name: next((x[0] for x in S.windows() if x[3].startswith(name)), None); system.until(lambda: len(S.windows()) >= 4, 20, .1); time.sleep(.6)
at = lambda h: types.SimpleNamespace(at=dict(window_id=h, pid=forms.pid), rows={}, app="powershell.exe"); do = lambda act, window=None, **a: S.serve(dict(a, do="sys", act=act), window)
A, B, G, O = map(W, ("Alpha", "Beta", "Gamma", "OBS")); screen = next(x for x in pc.screens() if x[0] == pc.screen_of(A)); area = (lambda r: (r.left, r.top, r.right, r.bottom))(screen[2]); mid = (area[0] + area[2]) // 2
near = lambda h, box: all(abs(a - b) < 4 for a, b in zip(system.rect(h, True), box)) or print("   it is at", system.rect(h, True), "not", box)
print("     test windows:", len(S.windows()), "screen", area)
try:
    start = [system.rect(h, True) for h in (A, G, O)]
    check("snap left", lambda: do("snap", at(A), to="left") is None and near(A, (area[0], area[1], mid, area[3])), 100)
    check("snap by name, to a corner", lambda: do("snap", app="gamma player", to="top right") is None and near(G, (mid, area[1], area[2], (area[1] + area[3]) // 2)), 100)
    check("a third", lambda: do("snap", app="Gamma Player", to="middle third") is None and near(G, (area[0] + round((area[2] - area[0]) / 3), area[1], area[0] + round(2 * (area[2] - area[0]) / 3), area[3])), 100)
    check("centre keeps its size", lambda: do("snap", at(G), to="centre") is None and abs(sum(system.rect(G, True)[::2]) / 2 - (area[0] + area[2]) / 2) < 4, 100)
    check("undo, one step", lambda: do("undo") is None and near(G, (area[0] + round((area[2] - area[0]) / 3), area[1], area[0] + round(2 * (area[2] - area[0]) / 3), area[3])), 300)
    check("side by side", lambda: do("arrange", apps=["Alpha Notes", "Gamma Player"]) is None and near(A, (area[0], area[1], mid, area[3])) and near(G, (mid, area[1], area[2], area[3])), 200)
    far = next((x for x in pc.screens() if x[0] != screen[0]), None)
    if far:
        f = far[2]; check("on the other screen", lambda: do("snap", at(G), to="right", screen="other") is None and near(G, ((f.left + f.right) // 2, f.top, f.right, f.bottom)), 300)
        check("side by side again, from two screens", lambda: do("arrange", apps=["Alpha Notes", "Gamma Player"]) is None and near(A, (area[0], area[1], mid, area[3])) and near(G, (mid, area[1], area[2], area[3])), 500)
    check("a window that will not shrink is said", lambda: "smaller" in (do("arrange", apps=["Beta Chat", "Gamma Player"]) or ""), 1500)
    check("arrange what is not open", lambda: refuses(do, "arrange", None) and refuses(lambda: do("arrange", apps=["Alpha Notes", "Photoshop"]), says="Photoshop"))
    check("a nonsense place", lambda: refuses(lambda: do("snap", at(A), to="upside down")))
    pc.frame("maximize", A); u.ShowWindowAsync(O, 7); time.sleep(.3)
    check("clear the desktop", lambda: do("desktop") is None and all(u.IsIconic(h) for h in (A, B, G, O)), 300)
    check("bring everything back, as it was", lambda: do("undo") is None and u.IsZoomed(A) and u.IsIconic(O) and not u.IsIconic(G) and near(G, (mid, area[1], area[2], area[3])), 700)
    u.ShowWindowAsync(O, 4); time.sleep(.3)
    while S.layouts: do("undo")
    check("all the way back to the start", lambda: near(A, start[0]) and near(G, start[1]) and near(O, start[2])); check("nothing left to undo", lambda: refuses(do, "undo"))
    check("on top, and not", lambda: do("top", at(A), to="on") is None and bool(u.GetWindowLongW(A, -20) & 8) and do("top", at(A), to="off") is None and not u.GetWindowLongW(A, -20) & 8, 100)
    H.desktop.only = {1}; check("windows of others are not his to move", lambda: not S.windows() and refuses(lambda: do("snap", app="Alpha Notes", to="left"))); H.desktop.only = {forms.pid}
    H.desktop.numbers = {A: 3}; check("a window by its number", lambda: do("snap", window=None, to="right", **{}) if False else S.pick(dict(window=3), None)[0] == A)

    seen = [(0, 2)]; S.spaces = lambda: seen[0]; S.keys = lambda *k_: seen.__setitem__(0, (1, 2))
    check("next virtual desktop (stand-in keys)", lambda: do("space", to="next") is None and seen[0][0] == 1 and refuses(lambda: do("space", to="next")))

    check("screenshot of a covered window", lambda: do("shot", at(G), of="window") is None and Path(S.found[0]).exists() and S.clip.im.getpixel((300, 300))[0] > 200 and "Powershell" in S.found[0], 300)
    check("a part of it", lambda: do("shot", at(G), of=[250, 250, 500, 500]) is None and abs(S.clip.im.size[0] - 350) < 12, 300)

    check("record", lambda: do("record", to="start") is None and "already" in do("record", to="start"), 600); check("pause and resume", lambda: do("record", to="pause") is None and do("record", to="resume") is None, 500)
    check("stop says which file", lambda: "new take.mp4" in (do("record", to="stop") or "") and S.found[0].endswith("new take.mp4"), 500); check("pause when nothing records", lambda: refuses(lambda: do("record", to="pause"), says="not recording"))
    S.obs = ("nothing.exe", ""); check("OBS closed", lambda: refuses(lambda: do("record", to="start"), says="not open"))
    class Rec:                      # the record button as OBS writes it (data/obs-studio/locale), with what it says while it stops
        def __init__(s, words, on): s.words, s.on, s.busy = words, on, 0
        def GetCurrentPattern(s, n): return s
        QueryInterface = GetCurrentPattern
        def Invoke(s): s.on = not s.on; s.busy = 0 if s.on else 4
        @property
        def CurrentName(s): s.busy -= s.busy > 0; return s.words[2 if s.busy else s.on]
    def rec(words, on, to):
        b = Rec(words, on)
        pause = types.SimpleNamespace(CurrentName="Pause Recording", GetCurrentPropertyValue=lambda n: False)
        S.button = lambda n: b if n == "recordButton" else pause
        said = do("record", to=to)
        return b.on, said if on == (to == "start") else None, b.busy
    for words in (("Start Recording", "Stop Recording", "Stopping Recording..."), ("Aufnahme starten", "Aufnahme beenden", "Aufnahme wird beendet \u2026"), ("Iniciar Grabación", "Detener Grabación", "Deteniendo Grabación..."), ("Démarrer l'enregistrement", "Arrêter l'enregistrement", "Arrêt de l'enregistrement..."),
                  ("Iniciar gravação", "Interromper gravação", "Interrompendo gravação..."), ("Iniciar gravação", "Parar gravação", "A parar gravação..."), ("Avvia la registrazione", "Termina la registrazione", "Arresto della registrazione...")):
        check("record, " + words[1], lambda: rec(words, True, "stop") == (False, None, 0) and rec(words, False, "start") == (True, None, 0) and rec(words, True, "start") == (True, "It is already recording.", 0) and rec(words, False, "stop") == (False, "It is not recording.", 0))
    del S.button

    note = at(A); check("the selected text of a normal app", lambda: do("read", note) == "brave new", 100); check("copy it", lambda: do("copy", note) is None and S.clip.past[0] == "brave new", 100)
    check("read it out loud", lambda: do("read", note, aloud=True) is None and H.spoke == ["brave new"]); check("nothing selected", lambda: refuses(lambda: do("copy", at(G)), says="nothing is selected"))

    # files
    check("find by kind and word", lambda: "Tax Report 2026.pdf" in do("find", words="tax report", kind="pdf") and len(S.found) == 1, 100); check("a word inside a joined name", lambda: "InvoiceAcme" in do("find", words="acme invoice"), 50)
    check("the last recording", lambda: do("find", kind="recording", when="today").startswith("Found 3") and "new take" in S.found[0], 50); check("node_modules is left out", lambda: do("find", words="report") and len(S.found) == 1, 50)
    check("a word in the folder's name", lambda: "notes.txt" in do("find", words="taxes notes", **{"in": "documents"}), 50); check("nothing there", lambda: refuses(lambda: do("find", words="zebra"), says="found no"))
    (D / "Downloads/Fresh one.pdf").write_bytes(b"1"); (D / "Downloads/sub").mkdir(); (D / "Downloads/sub/deep.pdf").write_bytes(b"1"); time.sleep(.15)
    check("a file that has just arrived", lambda: "Fresh one" in do("find", words="fresh") and "deep.pdf" in do("find", words="deep"), 50)
    H.said, H.yes = "what do you think", False; do("find", words="fresh")
    check("rename without his order asks, and no means no", lambda: refuses(lambda: do("file", how="rename", to="New name")) and H.asked == ["Rename Fresh one.pdf to New name.pdf"] and (D / "Downloads/Fresh one.pdf").exists())
    H.asked, H.said = [], "rename that to New name"; check("rename with his order does not ask", lambda: do("file", how="rename", to="New name") is None and not H.asked and (D / "Downloads/New name.pdf").exists() and S.found[0].endswith("New name.pdf"), 100)
    H.said = "move it to my documents"; check("move", lambda: do("file", how="move", to="documents") is None and (D / "Documents/New name.pdf").exists() and not (D / "Downloads/New name.pdf").exists(), 100)
    H.said = "move it to documents/2026"; check("move into a new folder", lambda: do("file", how="move", to="documents/2026") is None and not H.asked and (D / "Documents/2026/New name.pdf").exists(), 100); check("and it is found there", lambda: "in 2026" in do("find", words="new name"), 50)
    check("a name that is a path is refused", lambda: refuses(lambda: do("file", how="rename", to="..\\up")) and refuses(lambda: do("file", how="rename", to="a:b"))); check("a folder nobody knows", lambda: refuses(lambda: do("file", how="move", to="attic")))
    check("copy to a folder", lambda: do("file", how="copy", to="pictures") is None and (D / "Pictures/New name.pdf").exists() and (D / "Documents/2026/New name.pdf").exists(), 100)
    kept, down, mine = (S.found, S.every), D / "Downloads", lambda *names: all((D / "Downloads" / n).read_bytes() == b"mine" for n in names) and len(list((D / "Downloads").glob("lease*"))) + len(list((D / "Downloads").glob("Site*"))) == len(names)
    (down / "lease.txt").write_bytes(b"mine"); (down / "Site v1.2").mkdir(); (down / "Site v1.2/a.txt").write_bytes(b"mine"); subprocess.run(["cmd", "/c", "mklink", "/J", str(D / "linked"), str(down)], capture_output=True, creationflags=0x08000000)
    def again(*paths): H.asked = []; S.found = S.every = [str(p) for p in paths]; return do("file", n="all", how="copy", to="downloads") is None and not H.asked
    check("a copy into the folder it lies in: the first stays, the copy gets a name of its own, a folder too", lambda: again(down / "lease.txt", down / "Site v1.2") and mine("lease.txt", "lease (2).txt", "Site v1.2/a.txt", "Site v1.2 (2)/a.txt"))
    check("also when the folder is said in another way", lambda: again(D / "linked/lease.txt", D / "linked/Site v1.2") and again(str(down / "lease.txt").upper()) and mine("lease.txt", "lease (2).txt", "lease (3).txt", "lease (4).txt", "Site v1.2/a.txt", "Site v1.2 (2)/a.txt", "Site v1.2 (3)/a.txt"))
    check("moved to where it is already: it stays, and nothing is asked", lambda: [S.carry(str(D / "linked" / n), str(down / n), True) for n in ("lease.txt", "Site v1.2")] == [None, None] and not H.asked and mine("lease.txt", "lease (2).txt", "lease (3).txt", "lease (4).txt", "Site v1.2/a.txt", "Site v1.2 (2)/a.txt", "Site v1.2 (3)/a.txt"))
    def late(p):
        if str(p) == str(down / name): (theirs.mkdir(), (theirs / "x").write_bytes(b"theirs")) if os.path.isdir(p) else theirs.write_bytes(b"theirs")
        return was(p)
    was = os.path.getsize
    for name, child in (("lease.txt", "."), ("Site v1.2", "x")):
        theirs = D / "Pictures" / name; os.path.getsize = late; check(f"somebody else takes the name in that moment: theirs stays, {name}", lambda: refuses(lambda: S.carry(str(down / name), str(theirs), False), says="exists") and (theirs / child).read_bytes() == b"theirs"); os.path.getsize = was
    os.makedirs(down / "Harbor/plans/Harbor"); (down / "Harbor/a.txt").write_text("a"); (down / "Harbor/plans/Harbor/b.txt").write_text("b"); asked = len(H.asked)
    for move in (False, True): check(f"a folder into a folder of its own: said, and nothing happens, move={move}", lambda: refuses(lambda: S.carry(str(down / "Harbor"), str(down / "Harbor/plans/deep/Harbor"), move), says="inside Harbor itself") and not (down / "Harbor/plans/deep").exists() and (down / "Harbor/a.txt").exists())
    for move in (False, True): check(f"a folder in the place of the one it lies in: both stay, move={move}", lambda: refuses(lambda: S.carry(str(down / "Harbor/plans/Harbor"), str(down / "Harbor"), move), says="left both") and (down / "Harbor/plans/Harbor/b.txt").exists() and len(H.asked) == asked)
    check("beside itself it still gets a name of its own", lambda: S.carry(str(down / "Harbor"), str(down / "Harbor"), False) or len([x for x in down.iterdir() if x.name.startswith("Harbor")]) == 2)
    ring = down / "Ring"; os.makedirs(ring / "in"); [(ring / x).write_text(x) for x in ("a.txt", "b.txt", "in/c.txt")]; [subprocess.run(["cmd", "/c", "mklink", "/J", str(x), str(to)], capture_output=True, creationflags=0x08000000) for x, to in ((ring / "in/back", ring), (ring / "away", D / "Pictures"))]
    check("a folder with a link back to itself, and one to where the copy goes: copied once, and it ends", lambda: S.carry(str(ring), str(D / "Pictures/Ring"), False) or sorted(str(x.relative_to(D / "Pictures/Ring")) for x in (D / "Pictures/Ring").rglob("*.txt") if "away" not in x.parts) == ["a.txt", "b.txt", "in\\c.txt"] and not (D / "Pictures/Ring/in/back").exists() and not (D / "Pictures/Ring/away/Ring").exists(), 2000)
    pours, seen = system.poured, []
    def then_stop(x, y, stopped): seen.append(1); S.halt = len(seen) > 1; return pours(x, y, stopped)
    os.chmod(ring / "a.txt", 0o444)         # as in every git repository: Windows deletes such a file only when the mark is off
    system.poured = then_stop; check("a stop while a folder is copied: it ends there, and the half copy goes, also a read-only file in it", lambda: refuses(lambda: S.carry(str(ring), str(D / "Pictures/Ring 2"), False), says="stopped") and len(seen) == 2 and not (D / "Pictures/Ring 2").exists() and (ring / "a.txt").exists()); S.halt = False; seen.clear(); keeps = []
    def pulled(x, y, stopped):
        seen.append(1)
        if len(seen) < 2: return pours(x, y, stopped)
        os.rename(ring, down / "Gone"); raise OSError(22, "the device is gone")
    system.poured = pulled; check("the stick is pulled out halfway: the half copy goes as well", lambda: refuses(lambda: S.carry(str(ring), str(D / "Pictures/Ring 5"), False), says="could not be copied") and not (D / "Pictures/Ring 5").exists()); os.rename(down / "Gone", ring); system.poured = pours; seen.clear()
    def grabs(x, y, stopped): pours(x, y, stopped); keeps or keeps.append(c.windll.kernel32.CreateFileW(str(y), 0x80000000, 1, None, 3, 0, None)); seen.append(1); raise pc.Trouble("stopped; the original is untouched")
    c.windll.kernel32.CreateFileW.restype = w.HANDLE; system.poured = grabs; check("and what another program does not let go of is said, not called gone", lambda: refuses(lambda: S.carry(str(ring), str(D / "Pictures/Ring 6"), False), says="untouched. Part of the copy is still in Ring 6") and (D / "Pictures/Ring 6/a.txt").exists()); c.windll.kernel32.CloseHandle(w.HANDLE(keeps[0])); os.chmod(ring / "a.txt", 0o666); system.cleared(str(D / "Pictures/Ring 6"))
    def rival(x, y, stopped): Path(y).write_text("theirs"); raise pc.Trouble("stopped; the original is untouched")
    system.poured = rival; check("a stop in the moment somebody else takes the name of a file: theirs stays", lambda: refuses(lambda: S.carry(str(ring / "b.txt"), str(D / "Pictures/rival.txt"), False), says="stopped") and (D / "Pictures/rival.txt").read_text() == "theirs"); (D / "Pictures/rival.txt").unlink(); system.poured = pours
    looks = os.lstat
    def blind(path, *a, **k):
        if os.path.basename(str(path)) == "in": raise PermissionError(13, "no")
        return looks(path, *a, **k)
    os.lstat = blind; leave = system.round_and_round(str(ring), str(D / "Pictures/Ring 7")); check("a folder that does not say what it is: its turn comes all the same", lambda: leave(str(ring), ["a.txt", "in"]) == [] and "c.txt" not in leave(str(ring / "in"), ["c.txt"])); os.lstat = looks
    shut = c.windll.kernel32.CreateFileW(str(ring / "b.txt"), 0x80000000, 0, None, 3, 0, None); check("one file in it is held by another program: its name is said, and no half copy stays", lambda: refuses(lambda: S.carry(str(ring), str(D / "Pictures/Ring 3"), False), says="b.txt could not be copied, so I took") and not (D / "Pictures/Ring 3").exists()); c.windll.kernel32.CloseHandle(shut)
    S.halt = True; check("the stop of an earlier task does not hold up what has a stop of its own, such as dragging", lambda: S.carry(str(ring), str(D / "Pictures/Ring 4"), False, stopped=lambda: False) or (D / "Pictures/Ring 4/in/c.txt").exists()); S.halt = False
    (ring / "b.txt:from").write_text("the internet"); os.utime(ring / "b.txt", (1.7e9, 1.7e9)); there = lambda p: (p.parent / (p.name + ":from")).read_text() == "the internet" and abs(p.stat().st_mtime - 1.7e9) < 3
    check("what hangs on a file comes along, and its date: a file, and one in a folder", lambda: [S.carry(str(ring / "b.txt"), str(D / "Pictures/b.txt"), False), S.carry(str(ring), str(D / "Pictures/Ring 5"), False)] == [None, None] and there(D / "Pictures/b.txt") and there(D / "Pictures/Ring 5/b.txt"))
    with open(ring / "big.bin", "wb") as f: f.truncate(400 << 20)
    asked_ = []; check("a stop in the middle of one big file: it ends there, and nothing is left of it", lambda: refuses(lambda: S.carry(str(ring / "big.bin"), str(D / "Pictures/big.bin"), False, stopped=lambda: asked_.append(1) or len(asked_) > 5), says="stopped") and 5 < len(asked_) < 12 and not (D / "Pictures/big.bin").exists() and (ring / "big.bin").stat().st_size == 400 << 20); (ring / "big.bin").unlink()
    only = D / "only.txt"; only.write_text("mine"); os.chmod(only, 0o444); there_ = D / "Pictures/only.txt"
    check("a read-only file moves to another drive, and keeps the mark", lambda: S.carry(str(only), "\\\\?\\" + str(there_), True) or not only.exists() and there_.read_text() == "mine" and not os.access(there_, os.W_OK)); os.chmod(there_, 0o666)
    only.write_text("mine"); there_.unlink(); held_ = open(only)
    check("one that is in use: the copy is there, and he hears that the old one is, too", lambda: refuses(lambda: S.carry(str(only), "\\\\?\\" + str(there_), True), says="still there") and only.exists() and there_.read_text() == "mine"); held_.close()
    S.halt = True; check("a stop halfway takes away the half copy and nothing else", lambda: refuses(lambda: S.carry(str(down / "lease.txt"), str(D / "Pictures/half.txt"), False), says="stopped") and not (D / "Pictures/half.txt").exists() and (down / "lease.txt").exists()); S.halt = False
    os.rmdir(D / "linked"); [shutil.rmtree(p) if p.is_dir() else p.unlink() for x in ("lease*", "Site*") for d in (down, D / "Pictures") for p in d.glob(x)]; S.found, S.every = kept
    H.asked = []; check("replacing asks, and no keeps both", lambda: refuses(lambda: do("file", how="copy", to="pictures"), says="already exists") and H.asked == ["Replace New name.pdf in Pictures"])
    check("copy the file itself", lambda: do("file", how="copy") is None and S.clip.got == [str(D / "Documents/2026/New name.pdf")])
    check("delete, and no", lambda: refuses(lambda: do("file", how="delete")) and (D / "Documents/2026/New name.pdf").exists())
    H.yes = True; check("delete, and yes: it is in the Recycle Bin", lambda: do("file", how="delete") is None and not (D / "Documents/2026/New name.pdf").exists() and system.binned(str(D / "Documents/2026/New name.pdf")), 1500)
    check("a file that is gone", lambda: refuses(lambda: do("file", how="open"), says="not there")); os.startfile = lambda p: ran.append(p) or u.SetWindowTextW(w.HWND(G), Path(p).stem + " - Reader"); ran = []
    check("open the newest pdf (stand-in opener)", lambda: "Opened" in do("find", kind="pdf", open=True) and len(ran) == 1); H.yes, H.asked = False, []
    check("a program asks before it runs", lambda: do("find", kind="app") and refuses(lambda: do("file", how="open")) and H.asked == ["Run setup.exe"] and len(ran) == 1)

    # sound, power, theme: stand-ins only
    H.yes = True; me = system.program(os.getpid()); S.found = []
    check("switch the sound", lambda: do("output", to="headphones") is None and S.sound.now == "b" and "Realtek" in do("output") and refuses(lambda: do("output", to="fridge"), says="Arctis")); check("switch to the other one", lambda: do("output", to="other one") is None and S.sound.now == "a")
    check("one app's volume", lambda: do("app", app=me, to=30) is None and S.sound.v.v == .3 and do("app", app=me, to="quieter") is None and S.sound.v.v < .25 and do("app", app=me, to="mute") is None and S.sound.v.m == 1, 300)
    check("an app without sound", lambda: refuses(lambda: do("app", app="Discord", to=30), says="not making any sound")); check("microphone", lambda: "cannot hear you" in do("mic", to="mute") and S.sound.m.m == 1 and "muted" in do("mic") and do("mic", to="unmute") is None and S.sound.m.m == 0)
    lamp = [50]; S.lamps = lambda: [(lamp[0], 100, lambda v: lamp.__setitem__(0, v))]; check("brightness", lambda: do("brightness", to="down") is None and lamp == [30] and do("brightness", to=80) is None and lamp == [80]); S.lamps = lambda: []; check("no screen takes one, and a laptop is told about its own", lambda: refuses(lambda: do("brightness", to=50), says="DDC/CI") and refuses(lambda: do("brightness", to=50), says="laptop"))
    system.LOOKS = "Software\\TerpPilotTest-" + os.environ.get("TERPPILOT_LAB", ""); import winreg; winreg.CloseKey(winreg.CreateKey(winreg.HKEY_CURRENT_USER, system.LOOKS)); real = system.u.SendMessageTimeoutW; system.u.SendMessageTimeoutW = lambda *a: 0
    check("dark and light (a scratch key)", lambda: do("theme", to="light") is None and do("theme", to="dark") is None); time.sleep(.1); system.u.SendMessageTimeoutW = real; winreg.DeleteKey(winreg.HKEY_CURRENT_USER, system.LOOKS)
    H.yes, H.asked = False, []; check("restart asks, and no means no", lambda: refuses(lambda: do("power", to="restart")) and H.asked == ["Restart the PC"] and not S.power.did)
    H.yes = True; check("shut down with a yes", lambda: "ten seconds" in do("power", to="shut down") and S.power.did == [("down", False)] and do("power", to="cancel") is None); check("stop, while it is about to go down", lambda: S.stop() is None and S.power.did[-1] == ("cancel",)); check("lock does not ask", lambda: do("power", to="lock") is None and S.power.did[-1] == ("lock",) and len(H.asked) == 2 and S.stop() is None and S.power.did[-1] == ("lock",))
    S.down = time.time(); on = S.busy(); S.stop(); check("at work only while the PC is about to go down: every request asks for this", lambda: on is True and S.busy() is False)
    went, shell = [], native.c.windll.shell32; real, shell.ShellExecuteW = shell.ShellExecuteW, lambda *a: went.append(a[2]) or 33
    try: native.launch("https://example.com/"); no = ""
    except OSError as e: no = str(e)
    finally: shell.ShellExecuteW = real
    check("no test opens a page in his own browser", lambda: "a test wanted" in no and not went)
    went = []; native.launch = lambda x: went.append(x); S.windows, old = (lambda: [(G, 1, "ApplicationFrameHost.exe", "Settings")]), S.windows
    check("settings pages", lambda: do("settings", to="bluetooth settings") is None and do("settings", to="default apps") is None and went == ["ms-settings:bluetooth", "ms-settings:defaultapps"] and refuses(lambda: do("settings", to="toaster"))); S.windows = old
    def setpage(title, owner):      # the frame of a Store app, and whose window is in it
        class U:
            def IsIconic(s, h): return 0
            def EnumChildWindows(s, h, f, n): f(8, 0); f(7, 0); return 1
            def GetWindowThreadProcessId(s, h, at): at._obj.value = h; return 1
        had = system.u, system.program, S.front; system.u, system.program, S.front = U(), lambda pid: owner if pid == 7 else "ApplicationFrameHost.exe", lambda h: None; S.windows = lambda: [(5, 1, "ApplicationFrameHost.exe", title)]
        try: return do("settings", to="bluetooth")
        finally: system.u, system.program, S.front = had; S.windows = old
    check("settings pages on a Windows that is not in English", lambda: setpage("Einstellungen", "SystemSettings.exe") is None and setpage("Paramètres", "SystemSettings.exe") is None)
    check("and another Store app is not taken for them", lambda: refuses(lambda: setpage("Rechner", "CalculatorApp.exe"), says="did not come up"))
    check("an act that does not exist", lambda: refuses(lambda: do("fly")))

    # force close, on the test's own program
    second = subprocess.Popen(["powershell", "-NoProfile", "-Command", "Add-Type -AssemblyName System.Windows.Forms; $f = New-Object Windows.Forms.Form; $f.Text = 'Stuck thing'; $f.Add_Shown({ Start-Sleep 60 }); [Windows.Forms.Application]::Run($f)"], creationflags=0x08000000)
    H.desktop.only |= {second.pid}; system.until(lambda: W("Stuck"), 15, .1); H.yes = False; check("force close, and no", lambda: refuses(lambda: do("force close", app="Stuck thing")) and second.poll() is None)
    H.yes = True; check("force close, and yes", lambda: do("force close", app="Stuck thing") is None and second.wait(3) is not None, 1000)

    def frozen(app, ghosts=False):  # Discord hangs, and Chrome was started by a link in it. All stand-ins: nothing real is ended. ghosts: Windows shows its own pictures of all that hang
        names, real = {901: "", 902: "Discord.exe", 903: "chrome.exe", 904: "WINWORD.EXE", 905: "Discord.exe"}, {11: (902, "general - Discord"), 21: (903, "Tax form - Google Chrome"), 31: (904, "Letter - Word")}
        shown = {h - ghosts: (901 if ghosts else pid, title) for h, (pid, title) in real.items()} | {41: (901, "Nameless")}; owner = {h: x[0] for h, x in (real | shown).items()}; gone = []
        class U:
            def __getattr__(s, n): return getattr(u, n)
            def IsWindowVisible(s, h): return h in shown
            def GetWindowTextW(s, h, b, n): b.value = shown[h][1]; return 1
            def GetWindowLongW(s, h, n): return 0
            def IsHungAppWindow(s, h): return h in real
            def HungWindowFromGhostWindow(s, h): return h + 1
            def GetWindowThreadProcessId(s, h, at): at._obj.value = owner[h]; return 1
            def EnumWindows(s, f, n): [f(h, 0) for h in owner]; return 1
            def IsWindow(s, h): return names[owner[h]] not in gone
        class K:
            def OpenProcess(s, a, b, pid): return 0 if pid == 901 else pid
            def TerminateProcess(s, x, n): gone.append(names[x])
            def CloseHandle(s, x): pass
        put = dict(u=U(), k=K(), program=lambda pid: names[pid], procs=lambda: [(p, n or "dwm.exe", 0, 0, 902 if p in (903, 905) else 1) for p, n in names.items()], dwm=types.SimpleNamespace(DwmGetWindowAttribute=lambda *a: 0))
        had, more, only = {x: getattr(system, x) for x in put}, (system.pulse.u, native.kind, native.titles), H.desktop.only; H.desktop.only = set(names); S.exes.clear(); H.asked, H.yes = [], True
        for x, v in put.items(): setattr(system, x, v)
        system.pulse.u, native.kind, native.titles = put["u"], lambda h: "Ghost" if ghosts and h in shown and h != 41 else "x", lambda: [(h, *x) for h, x in shown.items()]
        try: do("force close", app=app); return H.asked, gone
        except pc.Trouble as e: return H.asked, gone, str(e)
        finally:
            for x, v in had.items(): setattr(system, x, v)
            system.pulse.u, native.kind, native.titles = more; H.desktop.only = only; S.exes.clear()
    two = (["Force Discord to close"], ["Discord.exe", "Discord.exe"]); check("force close takes its helpers along, and leaves a browser alone that a link in it started", lambda: frozen("Discord") == two)
    check("one so frozen that Windows shows its own picture of it, and the browser too", lambda: frozen("Discord", True) == two and frozen("Word", True) == (["Force Word to close"], ["WINWORD.EXE"]))
    check("what has no name to ask about is not ended", lambda: frozen("Nameless") == ([], [], "I do not end that; Windows needs it"))

    # browser: selection, copy, paste
    import lab_chrome as lc, page
    (ROOT / "page.html").write_text('''<title>paste lab</title><p id=p>The quick brown fox jumps.</p><input id=i aria-label="Name"><textarea id=t aria-label="Note" rows=4></textarea><input id=c aria-label="Terminal input"><input id=s type=password aria-label="Secret" value=zzz>
''', "utf-8")
    pid, hwnd = lc.reuse(hands, "file:///" + SCRATCH + "/system/page.html"); H.desktop.only |= {pid}; P = page.Page(hands, pid, hwnd); P.app = "chrome.exe"; time.sleep(1); P.read(); box = lambda n: next(r for r in P.read().body if r["label"] == n)
    lc.Tab(next(t["webSocketDebuggerUrl"] for t in lc.pages() if "system/page.html" in t["url"])).js("getSelection().setBaseAndExtent(p.firstChild,4,p.firstChild,19)"); time.sleep(.3)
    check("the selected text of a web page", lambda: do("read", P) == "quick brown fox", 150); check("copy it", lambda: do("copy", P) is None and S.clip.past[0] == "quick brown fox", 150)
    S.clip.text("older words"); S.clip.text("line one\nline two"); P.tap(*P.point(box("Name"))); time.sleep(.3)
    check("paste into the box with the cursor", lambda: do("paste", P, n=2) is None and P.value_of(box("Name")) == "older words", 400)
    check("paste two lines into a chosen box", lambda: do("paste", P, id=box("Note")["id"]) is None and P.value_of(box("Note")).splitlines() == ["line one", "line two"], 600)
    check("a password box is not read", lambda: refuses(lambda: do("copy", P, id=box("Secret")["id"]), says="password")); check("nothing that old", lambda: refuses(lambda: do("paste", P, n=19)))
    H.yes, H.asked = False, []; check("a terminal box asks first, without showing the text in the log", lambda: refuses(lambda: do("paste", P, id=box("Terminal input")["id"])) and H.asked == ["Paste the copied text, 2 lines, into Terminal input"] and not P.value_of(box("Terminal input")))
    item = []; ask, H.approve = H.approve, lambda what, it="": (item.append(it), ask(what, it))[1]
    def turned(what, it=""): item.append(it); S.clip.text("rm -rf x"); return True
    note = lambda: P.value_of(box("Terminal input")); H.yes = True; S.clip.text("echo one; \u200becho two\n")
    check("a yes types what he saw into it, without what he could not see", lambda: do("paste", P, id=box("Terminal input")["id"]) is None and note() == "echo one; echo two" and item == ["echo one; echo two\n"], 1500)
    H.approve = turned; check("not when something else was copied meanwhile", lambda: refuses(lambda: do("paste", P, id=box("Terminal input")["id"]), says="changed while he was asked") and note() == "echo one; echo two", 1500); H.approve = ask; S.clip.text("line one\nline two")
    check("what is copied is not told while the log would keep it", lambda: do("clipboard") == "A text of 4 words is copied."); H.private = lambda: H.asked.append("private"); check("and told when the host can leave it out", lambda: "line two" in do("clipboard") and H.asked[-1] == "private")
    lc.stop()
finally:
    S.close(); forms.kill(); hands.close(); import lab_chrome as lc; lc.stop()
    import win32api, win32security as sec          # take the test's own file out of his Recycle Bin again
    me = sec.ConvertSidToStringSid(sec.GetTokenInformation(sec.OpenProcessToken(win32api.GetCurrentProcess(), 8), sec.TokenUser)[0])
    for e in Path(f"U:/$Recycle.Bin/{me}").glob("$I*"):
        try:
            if str(D).casefold() in e.read_bytes()[28:].decode("utf-16-le", "replace").casefold(): e.with_name("$R" + e.name[2:]).unlink(True); e.unlink()
        except OSError: pass
end()
