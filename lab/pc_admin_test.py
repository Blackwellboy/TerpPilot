"""PCs where not everything is his to do: two people signed in at once, a PC that his company manages, an account without administrator rights.

    python lab/pc_admin_test.py        stand-ins only. Reads this PC and changes nothing on it
"""
from here import SCRATCH            # noqa: F401  a temp folder of its own
import ctypes, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src"), str(ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def free():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


def raised(do):
    try: return do()
    except Exception as e: return e


HOLDS = """import ctypes, sys, zlib
from pathlib import Path
k = ctypes.WinDLL("kernel32"); k.CreateMutexW(None, False, "Global\\\\TerpPilot-%08x" % zlib.crc32(str(Path(sys.argv[1]).resolve()).casefold().encode()))
print("ready", flush=True); sys.stdin.read()"""


def two_people(home):
    """Fast user switching: she is still signed in with her TerpPilot running, and he starts his."""
    import app, callers, system
    class Opened(Exception): pass
    def shell(port, *a, **k): raise Opened(port)
    kept = app.shell, app.SPARE, app.find_window, system.entries
    hers = app.Server(port=free(), logs=home / "her/calls"); hers.run(); spare = free()
    if not hasattr(ctypes.windll.ntdll, "wine_get_version"):            # Wine lists who listens without saying who that is
        check("who listens at a port is known without any rights", callers.holder(hers.port) == os.getpid() and callers.holder(spare) is None, (callers.holder(hers.port), os.getpid()))
    holder, callers.holder = callers.holder, lambda port: os.getpid() if port == hers.port else None
    app.shell, app.SPARE, app.find_window = shell, (spare,), lambda pid=None: None
    # here both run in one process, so the list of processes is asked twice: hers counts as one of another session
    sessions = lambda pid, there: lambda: [NS(pid=pid, c=(0, there)), NS(pid=pid + 1, c=(0, 1))]
    me, app.os = os, NS(**{**{n: getattr(os, n) for n in dir(os) if not n.startswith("__")}, "getpid": lambda: os.getpid() + 1})
    try:
        system.entries = sessions(me.getpid(), 1); check("one of his own session is his", not app.elsewhere(hers.port))
        system.entries = sessions(me.getpid(), 2); check("one of another session is somebody else's", app.elsewhere(hers.port)); check("nobody at that port: nobody's", not app.elsewhere(spare))
        his, t = home / "his", time.time(); server = app.Server(port=hers.port, logs=his / "calls"); r = raised(lambda: app.main(server, his))
        check("she has the usual port: his starts at the next one, at once and not never", isinstance(r, Opened) and r.args == (spare,) and time.time() - t < 6, (r, time.time() - t))
        check("  and other programs of his find it there", (his / "port").is_file() and (his / "port").read_text() == str(spare))
        both = home / "both"; both.mkdir(); p = subprocess.Popen([sys.executable, "-c", HOLDS, str(both)], stdin=subprocess.PIPE, stdout=subprocess.PIPE); p.stdout.readline()
        app.SPARE = (free(),); r = raised(lambda: app.main(app.Server(port=hers.port, logs=both / "calls"), both))
        check("both start it from one folder: it says so, and mixes nothing up", isinstance(r, app.Settled) and "same folder" in str(r) and not (both / "port").exists(), r)
        app.time, now = NS(), [time.monotonic()]; app.time.time = app.time.monotonic = lambda: now[0]; app.time.sleep = lambda s: now.__setitem__(0, now[0] + s)
        (both / "port").write_text("1"); r = raised(lambda: app.main(app.Server(port=free(), logs=both / "calls"), both)); app.time = time
        check("  also when the usual port is free by then, and her note stays", isinstance(r, app.Settled) and "same folder" in str(r) and (both / "port").read_text() == "1", r); (both / "port").unlink()
        p.stdin.close(); p.wait(); check("she has closed hers: the folder is his", not app.taken(both)); check("  and his own is no reason against it", not app.taken(both))
        app.SPARE = (); r = raised(lambda: app.main(app.Server(port=hers.port, logs=home / "third/calls"), home / "third"))
        check("no port is left: that is said, and not that another program has it", isinstance(r, app.Settled) and "too many people" in str(r), r)
    finally: app.os = me; callers.holder = holder; app.shell, app.SPARE, app.find_window, system.entries = kept


def her_port(home):
    """She has her TerpPilot open and his is closed. Whatever sends him a question must not hand it, and his key, to hers."""
    import http.server, io, json, threading
    import app, callers, terppilot
    got = []
    class Hers(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self): got.append((self.path, self.headers["Authorization"], self.rfile.read(int(self.headers["Content-Length"])))); d = b'{"status":"done","behavior":"allow"}'; self.send_response(200); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hers); threading.Thread(target=web.serve_forever, daemon=True).start(); at, me = web.server_port, os.getpid()
    data = home / "keys"; data.mkdir(); [(data / x).write_text("his") for x in ("agents.key", "claude.key")]; (data / "port").write_text(str(at))
    kept = {n: getattr(terppilot, n) for n in ("DATA", "listens", "sessions", "person")}; terppilot.DATA = data; env = os.environ.pop("TERPPILOT_PORT", None); entry = os.environ.pop("CLAUDE_CODE_ENTRYPOINT", None); stdin, stdout = sys.stdin, sys.stdout
    def hook():
        sys.stdin, sys.stdout = NS(buffer=io.BytesIO(json.dumps(dict(tool_input="private")).encode())), io.StringIO()
        try: terppilot.hook(); return sys.stdout.getvalue()
        finally: sys.stdin, sys.stdout = stdin, stdout
    try:
        check("nobody at a port: nobody is named", terppilot.listens(free()) is None); check("in which session everything runs", me in terppilot.sessions() and len(terppilot.sessions()) > 1, terppilot.sessions())
        p = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE); check("who runs a process: he, also in another one of his", terppilot.person(me) and terppilot.person(me) == terppilot.person(p.pid), (terppilot.person(me), terppilot.person(p.pid))); p.stdin.close(); p.wait(); check("a process that is not there: nobody", terppilot.person(0) is None)
        if not hasattr(ctypes.windll.ntdll, "wine_get_version"): check("who listens there, asked of Windows", terppilot.listens(at) == me == callers.holder(at), (terppilot.listens(at), me))
        r = terppilot.ask("look", "x"); check("his own: it is asked", r["status"] == "done" and got.pop()[1] == "Bearer his" and "allow" in hook() and got.pop()[0] == "/hook", r)
        terppilot.listens = lambda port: 7; terppilot.sessions = lambda: {me: 2, 7: 1}; terppilot.person = {me: b"he", 7: None}.get
        r = terppilot.ask("look", "x"); check("hers: neither his key nor his question goes there, and it says why", r["status"] == "off" and "somebody else" in r["say"] and not got, (r, got))
        check("  nor what Claude Code asks, and her program allows nothing", hook() == "" and not got, got)
        terppilot.person = {me: b"he", 7: b"she"}.get; check("  also for an administrator, who may look", not terppilot.mine(at)); terppilot.person = {me: b"he", 7: b"he"}.get; check("another session and still he, as over SSH: his", terppilot.mine(at))
        terppilot.sessions = lambda: {me: 0, 7: 0}; terppilot.person = {me: b"he"}.get; check("both where services run: that alone says nothing", not terppilot.mine(at)); terppilot.sessions = lambda: {me: 1, 7: 1}; check("his session, and Windows does not say who: his", terppilot.mine(at))
        def silent(port): raise OSError("Windows does not say who listens")
        terppilot.listens = silent; r = terppilot.ask("look", "x"); check("Windows does not say it: nothing is sent", r["status"] == "off" and "nothing was sent" in r["say"] and hook() == "" and not got, (r, got))
    finally: [setattr(terppilot, n, v) for n, v in kept.items()]; env and os.environ.update(TERPPILOT_PORT=env); entry and os.environ.update(CLAUDE_CODE_ENTRYPOINT=entry); web.shutdown()
    # the window that a second start shows
    class Users:
        EnumWindows = staticmethod(lambda each, _: [each(h, 0) for h in (11, 22)]); IsWindowVisible = staticmethod(lambda h: 1)
        @staticmethod
        def GetWindowTextW(h, out, n): out.value = "TerpPilot"
        @staticmethod
        def GetClassNameW(h, out, n): out.value = "CabinetWClass" if h.value == 11 else "Chrome_WidgetWin_1"
    real, ctypes.windll.user32 = ctypes.windll.user32, Users
    try: check("a folder called TerpPilot is open in File Explorer: that is not taken for its window", app.find_window() == 22, app.find_window())
    finally: ctypes.windll.user32 = real
    kept, seen = (app.find_window, app.elsewhere, app.another, app.taken, app.SPARE, app.native.u), []
    app.find_window, app.elsewhere, app.another, app.taken, app.SPARE, app.native.u = lambda pid=None: 77, lambda port: True, lambda port: True, lambda data: False, (), NS(SetForegroundWindow=seen.append)
    busy = app.Server(port=free(), logs=home / "busy/calls"); busy.run()
    try: r = raised(lambda: app.main(app.Server(port=busy.port, logs=home / "mine/calls"), home / "mine")); check("somebody else's TerpPilot is never the reason to show a window here and end", isinstance(r, app.Settled) and not seen, (r, seen))
    finally: app.find_window, app.elsewhere, app.another, app.taken, app.SPARE, app.native.u = kept


def ruled_out(home):
    """AppLocker at work, or Smart App Control on a new PC at home: Windows does not let a file of ours run."""
    import doctor, hands, stage
    words, usual = "Dieses Programm wurde durch eine Gruppenrichtlinie geblockt.", ctypes.FormatError        # as a German Windows puts it
    ctypes.FormatError = lambda n=0: {1260: words, 4551: "Diese Datei wurde von einer Richtlinie blockiert."}.get(n) or usual(n); program, library = OSError(None, words, None, 1260), ImportError(f"DLL load failed while importing _core: {words}")
    check("a program that a rule refuses", "a rule on this PC" in stage.refusal(program) and "does not change that" in stage.refusal(program), stage.refusal(program))
    check("  App Control says it with a number of its own", bool(stage.refusal(OSError(None, "", None, 4551))))
    check("  a library, where only Windows' own words tell", stage.refusal(library) == stage.refusal(program), stage.refusal(library))
    check("a file that is gone, no rights, a missing package: none of that is a rule", not any(map(stage.refusal, (FileNotFoundError(2, "gone"), PermissionError(13, "no"), ImportError("No module named 'cv2'"), RuntimeError("")))))
    # the box at the start
    at, box, says = home / "start", ctypes.windll.user32.MessageBoxW, []; at.mkdir(); shutil.copy(ROOT / "src/start.py", at)
    import runpy
    ctypes.windll.user32.MessageBoxW = lambda _, text, *more: says.append(text)
    try:
        for e in (f"ImportError({str(library)!r})", "ImportError('No module named aiohttp')"):
            (at / "app.py").write_text("raise " + e, "utf-8")
            try: runpy.run_path(str(at / "start.py"), run_name="__main__")
            except SystemExit: pass
        had, sys.modules["stage"] = sys.modules["stage"], None          # so an import of it fails
        try: runpy.run_path(str(at / "start.py"), run_name="__main__")
        finally: sys.modules["stage"] = had
    finally: ctypes.windll.user32.MessageBoxW = box
    check("the start says so, and does not send him to install it again", len(says) == 3 and "a rule on this PC" in says[0] and "install.cmd" not in says[0], says)
    check("  where a part is only missing, it still does", "install.cmd" in says[1], says)
    check("  and where stage.py itself is gone it does not end without a word", "install.cmd" in says[2], says)
    # the hands, and the health check
    real, hands.subprocess = hands.subprocess, NS(Popen=lambda *a, **k: raised_(program), PIPE=-1, DEVNULL=-3)
    try:
        h = object.__new__(hands.Hands); h.closed, h.started, h.life, h.cursor, h.session, h.driver = False, -9e9, 0, None, "x", "x"
        check("the driver is refused later on: the same words", str(raised(h.again)) == stage.refusal(program), raised(h.again))
        doctor.rows.clear(); doctor.SHORT, driver, hands.DRIVER = True, hands.DRIVER, Path(__file__); doctor.hands(); hands.DRIVER = driver
        check("the health check names the rule as well", doctor.rows[-1]["fix"] == stage.refusal(program), doctor.rows)
    finally: hands.subprocess = real
    load, doctor.importlib = doctor.importlib, NS(import_module=lambda name: raised_(library)); doctor.packages(); doctor.importlib = load
    ctypes.FormatError = usual; check("  also where it is a library", doctor.rows[-1]["fix"] == stage.refusal(program), doctor.rows[-1])


def raised_(e): raise e


def no_scripts(home):
    """A company PC where only signed scripts may run, by Group Policy: what our command line asks for does not count there."""
    import pc
    real, wrote = pc.subprocess.Popen, dict(signed="player.ps1 : File player.ps1 cannot be loaded.\n    + CategoryInfo          : SecurityError: (:) [], ParentContainsErrorRecordException\n    + FullyQualifiedErrorId : UnauthorizedAccess\n",
                                            locked="New-Object : ...\n    + FullyQualifiedErrorId : CannotCreateTypeConstrainedLang\n   uage,Microsoft.PowerShell.Commands.NewObjectCommand\n", other="    + FullyQualifiedErrorId : TypeNotFound\n", nothing="")
    try:
        for name, want in dict(signed=True, locked=True, other=False, nothing=False).items():
            f = home / f"{name}.py"; f.write_text(f"import sys; sys.stderr.write({wrote[name]!r}); sys.exit(1)", "utf-8")
            pc.subprocess.Popen = lambda cmd, **k: real([sys.executable, str(f)], **k); p = pc.Player(); r = raised(lambda: p.ask("pause"))
            check(f"PowerShell ends, {name}: {'the rule is named' if want else 'as before'}", isinstance(r, pc.Trouble) and str(r) == (p.RULE if want else "Windows' media controls did not answer") and p.quiet(), r)
        def no(*a, **k): raise OSError(None, "blocked", None, 1260)
        f = home / "complains.py"; f.write_text("import sys\nfor x in sys.stdin:\n    sys.stderr.write('something went wrong here\\n' * 8000); sys.stderr.flush(); print('{\"ok\": true}', flush=True)\n")
        pc.subprocess.Popen = lambda cmd, **k: real([sys.executable, str(f)], **k); p = pc.Player(); t = time.time(); r = [raised(lambda: p.ask("now", 4)) for _ in range(3)]; p.close()
        check("PowerShell writes a lot of errors over the days: it goes on answering", not any(isinstance(x, Exception) for x in r) and len(p.wrong) <= 60 and time.time() - t < 8, (r, time.time() - t))
        pc.subprocess.Popen = no; p = pc.Player(); r = raised(lambda: p.ask("pause")); check("PowerShell itself is refused", isinstance(r, pc.Trouble) and str(r) == p.RULE, r)
        check("  and what is playing is just not known", pc.Player().glance() == {})
    finally: pc.subprocess.Popen = real


class Rules:
    """The registry, as far as rules of whoever manages the PC stand in it. All other keys are not there."""
    HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER = 1, 2

    def __init__(self, **says): self.says = says
    def OpenKey(self, root, path, *a): return Key(root, path)
    def QueryValueEx(self, key, name):
        if (root := self.says.get(name)) is None or root[0] != key.root: raise FileNotFoundError(2, name)
        return root[1], 1


class Key:
    def __init__(self, root, path): self.root = root
    def __enter__(self): return self
    def __exit__(self, *a): pass


def switched_off(home):
    """A school PC: no Task Manager, no command prompt, some pages of the settings hidden."""
    import native, system
    ran, code, real = [], [42, 0], (native.winreg, native.c)
    class Shell:
        def __init__(self): self.ShellExecuteW, self.CommandLineToArgvW = self.start, ctypes.WinDLL("shell32").CommandLineToArgvW
        class Start:
            def __call__(self, _, verb, exe, *more): ran.append(exe); ctypes.set_last_error(code[1]); return code[0]
        start = Start()
    native.c = type("C", (), dict(WinDLL=lambda s, *a, **k: Shell(), __getattr__=lambda s, k: getattr(ctypes, k)))()
    try:
        native.winreg = Rules(DisableTaskMgr=(2, 1), DisableCMD=(2, 2), DisableRegistryTools=(2, 0))
        for name in "taskmgr.exe", "cmd.exe":
            r = raised(lambda: native.launch(rf"C:\Windows\System32\{name}")); check(f"{name} is switched off here: not started, and told why", isinstance(r, OSError) and str(r) == native.RULE and not ran, (r, ran))
        r = raised(lambda: native.launch(r"C:\Windows\regedit.exe")); check("a rule that says 0 is none", r is None and len(ran) == 1, (r, ran))
        native.winreg = Rules(); r = raised(lambda: native.launch(r"C:\Windows\System32\taskmgr.exe")); check("without a rule it starts", r is None and len(ran) == 2, (r, ran))
        code[:] = 5, 1223; r = raised(lambda: native.launch(r"C:\Tools\setup.exe")); check("no yes to Windows' own question: said so, and no number", "got no yes" in str(r) and "code" not in str(r), r)
        code[:] = 5, 1260; r = raised(lambda: native.launch(r"C:\Tools\setup.exe")); check("AppLocker refuses the program", str(r) == native.RULE, r)
        code[:] = 2, 2; r = raised(lambda: native.launch(r"C:\Tools\setup.exe")); check("anything else as before", str(r) == "Windows could not start it (code 2)", r)
        for says, page, want in (("hide:display;ms-settings:Bluetooth", "bluetooth", True), ("hide:display", "bluetooth", False), ("ShowOnly:about;display", "display", False), ("showonly:about", "display", True),
                                 ("showonly:about", "", False), ("", "display", False), ("nonsense", "display", False)):
            for root in 1, 2: native.winreg = Rules(SettingsPageVisibility=(root, says)); check(f"settings, {says!r}: {page or 'the first page'} is {'shut' if want else 'open'}", system.closed(page) == want)
        native.winreg = Rules(NoControlPanel=(1, 1)); check("all of the settings are off", system.closed("") and system.closed("display"))
        ran.clear(); s = object.__new__(system.System); r = raised(lambda: s.do_settings(dict(to="display"), None)); check("he asks for them: told, and nothing opened", isinstance(r, system.Trouble) and "a rule on this PC" in str(r) and not ran, (r, ran))
    finally: native.winreg, native.c = real


def no_rights(home):
    """A child's account, or one at work: only somebody else's password makes an administrator."""
    import fixit, fixit_test as t
    check("what this account may do is known", fixit.Pc.borrows() in ("", "asks", "never") and not (fixit.Pc.trusted() and fixit.Pc.borrows()), fixit.Pc.borrows())
    real, fixit.c = fixit.c, None
    def pc_(kind, admin=0):
        def info(token, what, out, *more): out._obj.value = kind; return 1
        fixit.c = type("C", (), dict(WinDLL=lambda s, name, **k: NS(GetTokenInformation=info, IsUserAnAdmin=lambda: admin), __getattr__=lambda s, n: getattr(ctypes, n)))()
        return fixit.Pc.borrows()
    val = fixit.value
    try:
        fixit.value = lambda path, name, *a: 3; check("an administrator who has not said yes yet, and one with all rights", (pc_(3), pc_(2, 1), pc_(1, 1)) == ("", "", ""))
        check("an account without rights: Windows asks for a password", pc_(1) == "asks"); fixit.value = lambda path, name, *a: 0 if name == "ConsentPromptBehaviorUser" else None
        check("  or says no by itself, where a rule wants that", pc_(1) == "never")
    finally: fixit.c, fixit.value = real, val
    off = lambda: t.World(**t.services(Spooler=(False, "automatic")))
    w = off(); w.account = "asks"; r = t.rig(w); out = r.go("My printer is gone!")
    check("before his yes he hears that it takes an administrator's password", len(r.asked) == 1 and "the password of an administrator" in r.asked[0] and "your permission" not in r.asked[0] and "runs again" in out["say"], (r.asked, out))
    w = off(); w.account = "never"; r = t.rig(w); out = r.go("My printer is gone!")
    check("where Windows never asks: no useless question, nothing done, and who can do it", not r.asked and not w.did and "print service is not running" in out["say"] and "Whoever manages it has to do it" in out["say"], (r.asked, w.did, out))
    w = t.World(printers=[t.hp(status=1)]); w.account = "never"; r = t.rig(w); out = r.go("why won't my printer print"); check("what takes no administrator is repaired as always", w.did == ["printer resume"], (w.did, out))


def main():
    home = Path(tempfile.mkdtemp(prefix="admin-"))
    try:
        for part in PARTS: part(home)
    finally: shutil.rmtree(home, ignore_errors=True)
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)


PARTS = [two_people, her_port, ruled_out, switched_off, no_scripts, no_rights]
if __name__ == "__main__": main()
