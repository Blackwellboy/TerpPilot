"""Beside security software: files that a scanner holds for a moment, folders that Windows guards, parts that were taken away, connections that are opened on the way.

    python lab/pc_av_test.py        no model, no network, no window. Nothing on the PC is changed, and nobody is ever told to switch protection off
"""
import base64, ctypes, os, re, ssl, sys, tempfile, threading, time, types
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import brain, chores, configure, doctor, fixit, hands, media, parts, pc, pilot, plain, stage, tidy, voice             # noqa: E401
good, total, ROOT = 0, 0, Path(tempfile.mkdtemp(prefix="av-"))
KEPT, KEPT_SAID = [], []


def check(name, ok, seen=""):
    global good, total
    total += 1; good += bool(ok); print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        {seen!r}"[:600]), flush=True)


def failed(do):
    """What it says when it does not work, or None."""
    try: do()
    except Exception as e: return f"{type(e).__name__}: {e}"


def scanned(path, seconds=.6):
    """A scanner reads the file, and lets nobody rename it meanwhile."""
    f = open(path, "rb"); KEPT.append(threading.Timer(seconds, f.close)); KEPT[-1].start()


def locked(path):
    """Held by a program that lets others read it and nothing else."""
    k = ctypes.WinDLL("kernel32"); k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(str(path), 0x80000000, 1, None, 3, 0, None); return lambda: k.CloseHandle(ctypes.c_void_p(h))


def put(name, text="old"):
    p = ROOT / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, "utf-8"); return p


def rename_wait():
    """The real handle below proves the collision. Here the clock proves how long we retry."""
    for release in (.65, float("inf")):
        now, attempts, files = 0, [], {"a.txt": "a", "b.txt": "b"}
        def advance(seconds):
            nonlocal now
            now += seconds
        def rename(a, b):
            if b == "2.txt":
                attempts.append(now)
                if len(attempts) > 100: raise AssertionError("rename did not stop")
                if now <= release:
                    busy = PermissionError(13, "in use")
                    busy.winerror = 32
                    raise busy
            files[b] = files.pop(a)
        clock = types.SimpleNamespace(monotonic=lambda: now, sleep=advance)
        disk = types.SimpleNamespace(path=os.path, getpid=os.getpid, rename=rename)
        with mock.patch.object(pc, "time", clock), mock.patch.object(tidy, "os", disk):
            said = failed(lambda: tidy.rename([("a.txt", "1.txt"), ("b.txt", "2.txt")]))
        if release == .65:
            check("a scanner holds the second file through 0.65 seconds: both names and contents survive",
                  said is None and len(attempts) > 2 and .65 < now <= 1.1 and files == {"1.txt": "a", "2.txt": "b"}, (said, attempts, files))
        else:
            check("a scanner never lets go: stop after a second and restore both originals",
                  said and "renamed nothing" in said and 1 <= now <= 1.1 and files == {"a.txt": "a", "b.txt": "b"}, (said, attempts, files))


def held():
    p = put("settings.json"); scanned(p)
    check("a scanner holds a settings file for more than half a second: the new one is written all the same", failed(lambda: pc.keep(p, "new")) is None and p.read_text() == "new", p.read_text())
    p = put("mine.json"); f = open(p, "rb"); t = time.time(); said = failed(lambda: pc.keep(p, "new")); f.close()
    check("  held for good: said within seconds, and the old one is whole", said and "mine.json cannot be written" in said and time.time() - t < 4 and p.read_text() == "old", said)
    with mock.patch.object(parts, "FILE", put("data/setup.toml", '[brain]\nuse = "claude"\n')):
        scanned(parts.FILE); said = failed(lambda: configure.write(dict(brain=dict(use="chatgpt"))))
        check("setup.toml is held while install.cmd writes it: the choice is there afterwards", said is None and "chatgpt" in parts.FILE.read_text("utf-8"), said)
    a, b = put("clips/~1 Match.mp4", "video"), ROOT / "clips/Match.mp4"
    m = media.Media.__new__(media.Media); m.lock, m.kept, m.book = threading.RLock(), dict(made=[], renames=[]), ROOT / "media.json"
    scanned(a, 1.5); said = failed(lambda: m.done((a, b), "ready")); check("a scanner reads the finished video: it gets its name a moment later, and is not thrown away", said is None and b.exists(), said)
    a, b = put("clips/~3 Long.mp4", "video"), ROOT / "clips/Long.mp4"; scanned(a, 1.5); one = threading.Thread(target=lambda: m.done((a, b), "ready")); one.start(); time.sleep(.2); t = time.time()
    with m.lock: t = time.time() - t
    one.join(); check("  and meanwhile the next video can be asked for", t < .5 and b.exists(), t)
    a, b, m.book = put("clips/~2 Cup.mp4", "video"), ROOT / "clips/Cup.mp4", put("media2.json", "{}"); free = locked(m.book)
    said = failed(lambda: m.done((a, b), "ready")); free(); check("  the list of videos cannot be written: the video still counts as made", said is None and b.exists(), said)
    one, two, real, n = put("trip/a.txt", "a"), put("trip/b.txt", "b"), os.rename, []
    conflicts, readers = [], []
    def rename(x, y):
        try:
            real(x, y)
        except PermissionError as e:
            if len(n) >= 2 and x == n[1] and Path(y) == ROOT / "trip/2.txt":
                conflicts.append(e.winerror)
                if readers: readers.pop().close()
            raise
        n.append(y)
        # Keep the new name open until the rename actually collides.
        if len(n) == 2: readers.append(open(y, "rb"))
    with mock.patch.object(os, "rename", rename): said = failed(lambda: tidy.rename([(str(one), str(ROOT / "trip/1.txt")), (str(two), str(ROOT / "trip/2.txt"))]))
    for reader in readers: reader.close()
    names = sorted(os.listdir(ROOT / "trip"))
    check("two files get new names, and a scanner looks at one in between: both are renamed, none is left with a name of ours",
          said is None and names == ["1.txt", "2.txt"] and 32 in conflicts
          and [(ROOT / "trip" / name).read_text() for name in names] == ["a", "b"], (said, names, conflicts))
    to = ROOT / "small.jpg"; said = failed(lambda: chores.write(str(to), lambda f: (f.write(b"x"), scanned(f"{to}.part")))); check("a small picture that a scanner reads gets its name", said is None and to.exists(), said)
    at = put("menus.json"); w = types.SimpleNamespace(at=dict(window_id=0), known=lambda: None, menus=[], memory=ROOT, file=lambda: at); free = locked(at)
    said = failed(lambda: pilot.Window.keep_paths(w, [["File", "Open"]])); free(); check("what a menu holds cannot be written down: the step goes on", said is None, said)


ROOT_OF_SCANNER = ( # a certificate made for this test, whose key is gone
        "MIIBqzCCAVGgAwIBAgIUcGunX/ZdK5jZIXWbrHkRo4AOwRswCgYIKoZIzj0EAwIwIjEgMB4GA1UEAwwXU2Nhbm5lciBSb290IGZvciBhIHRlc3QwIBcNMjYxMjI1MDYxNjQwWhgPMjEyNjEyMDEwNj"
        "E2NDBaMCIxIDAeBgNVBAMMF1NjYW5uZXIgUm9vdCBmb3IgYSB0ZXN0MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEcOoFAtzTX9Ds15PzCoyfXtxmcdeeFEpXwE4s/iMLRDrgU3UzUSAZ8QSS1A42"
        "UONHYQ+j2WAq/9XzFz27ETAeR6NjMGEwHQYDVR0OBBYEFFCQRsvzhSZ+NnwQL8YO3q9DF0pwMB8GA1UdIwQYMBaAFFCQRsvzhSZ+NnwQL8YO3q9DF0pwMA8GA1UdEwEB/wQFMAMBAf8wDgYDVR0PAQ"
        "H/BAQDAgIEMAoGCCqGSM49BAMCA0gAMEUCIEkgm9oJ8xsdd8oPguVBtqbvZ3z+hqerJp3a8aPpFcTMAiEA5BgKkyzKeGkvS7e+rzSMB2O+fm6Fn60mcoN13BhluN8=")
GUARD = "Controlled folder access"
WEAKER = re.compile(r"(?i)exclu|white ?list|allow ?list|\ballow\b|exception|(?:switch|turn)(?:ed)? (?:it |them |this )?off|disable|anyway")


def guarded():
    there, no, gone = Path.home() / "Documents", PermissionError(13, "Permission denied"), FileNotFoundError(2, "No such file or directory")
    there.is_dir() or (there := Path.home())
    new = there / "never-made-by-this-test.txt"
    with mock.patch.object(pc, "guarding", lambda: True):
        for e in no, gone:
            said = pc.barred(e, new); check(f"Windows guards the folder ({e.strerror}): said, with the name of the setting", GUARD in said and "Ransomware protection" in said and there.name in said and not WEAKER.search(said), said)
        told = plain.failed(pc.Trouble(said)); check("  and he hears all of it", "Ransomware protection." in told and "..." not in told, told)
        check("a file that another program has open is not blamed on it", pc.barred(OSError(13, "in use", None, 32), new) == "")
        check("a folder that is not there is not, either", pc.barred(gone, there / "no such folder" / "x.txt") == "")
        check("nor what is denied outside his own folders", pc.barred(no, Path(os.environ.get("SystemRoot", r"C:\Windows")) / "x.txt") == "")
        with mock.patch.object(Path, "mkdir", side_effect=gone): said = failed(lambda: pc.keep(ROOT / "s.json", "x"))
        check("a file of ours that it stops says so", GUARD in said, said)
        z = ROOT / "holiday.zip"
        import zipfile
        with zipfile.ZipFile(z, "w") as f: f.writestr("a.txt", "a")
        with mock.patch.object(zipfile.ZipFile, "extract", side_effect=gone): said = failed(lambda: tidy.unzip(str(z)))
        check("a whole zip in a guarded folder is not called damaged", GUARD in said and "damaged" not in said, said)
        j = types.SimpleNamespace(start=None, check=lambda: None, note=None)
        def start(line, stderr, **more): stderr.write(b"Error opening output file: No such file or directory"); return types.SimpleNamespace(stdout=[], wait=lambda: 1)
        j.start = start
        with mock.patch.object(Path, "home", lambda: ROOT): said = failed(lambda: media.Job.ffmpeg(j, ["-i", "x", str(ROOT / "y.mp4")], 1, "Cutting"))       # the folder for this test can be on another drive than his own ones
        check("a video that cannot be put there says why, and not that something broke", said.startswith("Trouble") and GUARD in said, said)
    with mock.patch.object(pc, "guarding", lambda: False):
        check("where Windows guards nothing, nothing is said about it", pc.barred(no, new) == "")
    import winreg
    for values, on in ({"SOFTWARE\\Microsoft": 1}, True), ({"SOFTWARE\\Microsoft": 2}, False), ({"SOFTWARE\\Microsoft": 0}, False), ({}, False), ({"SOFTWARE\\Policies": 0, "SOFTWARE\\Microsoft": 1}, False), ({"SOFTWARE\\Policies": 1, "SOFTWARE\\Microsoft": 0}, True):
        def key(root, path):
            got = next((v for k, v in values.items() if path.startswith(k + "\\")), None)
            if got is None: raise FileNotFoundError(2, "no key")
            k = mock.MagicMock(); k.__enter__.return_value = got; return k
        with mock.patch.object(winreg, "OpenKey", key), mock.patch.object(winreg, "QueryValueEx", lambda k, n: (k, 4)): check(f"the setting is read as it stands: {values}", pc.guarding() is on, pc.guarding())


def advice():
    """What a person reads where the network does not answer, and in all other places that name security software."""
    text = Path(fixit.__file__).read_text("utf-8"); line = next(x for x in text.splitlines() if "names are found, but pages do not load" in x)
    check("pages do not load: he is not told to switch a virus scanner off", "virus scanner" in line and not WEAKER.search(line), line)


def taken():
    rows = lambda do: (doctor.rows.clear(), do(), list(doctor.rows))[2]; doctor.SHORT, doctor.ARGS = True, types.SimpleNamespace(patience=1)
    said = hands.Ready("test", ROOT / "gone/cua-driver.exe").call("click")["text"]; check("Cua Driver was taken away: he hears its name and what to do", "is not on this PC" in said and "install.cmd -Keep" in said and "WinError" not in said, said)
    virus, policy = OSError(22, "contains a virus", None, 225), OSError(22, "blocked by policy", None, 4551)
    for e in virus, policy:
        with mock.patch.object(hands.subprocess, "Popen", side_effect=e):
            said = hands.Ready("test", sys.executable).call("click")["text"]; check(f"Cua Driver is stopped ({e.winerror}): said who did it, and nothing about getting round it", ("security software" if e is virus else "a rule on this PC") in said and not WEAKER.search(said), said)
            with mock.patch.object(hands, "DRIVER", put("cua-driver.exe")): last = rows(doctor.hands)[-1]
            check("  the health check says the same", not last["ok"] and "does not work around" in last["fix"] and not WEAKER.search(last["fix"]), last)
            stage.AWAKE.clear()
            with mock.patch.object(stage, "ELECTRON", put("electron.exe")): got = []; said = failed(lambda: got.append(stage.shell(1, "key", ROOT / "shell.json")))
            check("  the window is stopped: that is told, and it does not go round it by opening in Edge", said is not None and got == [], (said, got))
    with mock.patch.object(ctypes, "FormatError", lambda n: {4551: "Eine Anwendungssteuerungsrichtlinie hat diese Datei blockiert."}.get(n, "<no description>")):
        real, words = doctor.importlib.import_module, "DLL load failed while importing cv2: Eine Anwendungssteuerungsrichtlinie hat diese Datei blockiert."
        def load(name):
            if name == "parts": return real(name)
            if name == "cv2": raise ImportError(words)
        with mock.patch.object(doctor.importlib, "import_module", load), mock.patch.object(doctor, "HERE", ROOT / "nowhere/src"): last = rows(doctor.packages)[-1]
        check("Smart App Control stops a library, on a German Windows: said so", "cv2" in last["seen"] and "does not work around" in last["fix"], last)
        check("a library that is only missing is something else", not parts.stopped(ModuleNotFoundError("No module named 'cv2'")))
    with mock.patch.dict(os.environ, TERPPILOT_DATA=str(ROOT / "data")):
        with mock.patch.object(pc, "guarding", lambda: False): got = rows(doctor.room); check("nothing guards the folders: no line about it, and nothing is left behind", got == [] and not (ROOT / "data/doctor.tmp").exists(), got)
        with mock.patch.object(pc, "guarding", lambda: True): got = rows(doctor.room); check("Controlled folder access is on: a note and no fault", len(got) == 1 and not got[0]["needed"] and GUARD in got[0]["seen"] and not WEAKER.search(got[0]["fix"]), got)
        with mock.patch.object(pc, "guarding", lambda: True), mock.patch.object(Path, "write_text", side_effect=FileNotFoundError(2, "No such file or directory")):
            got = rows(doctor.room)[0]; check("TerpPilot itself lies in a guarded folder: settings would be lost, so that is a fault", got["needed"] and GUARD in got["seen"] and "Move the whole TerpPilot folder" in got["fix"], got)


def sealed():
    der, real = base64.b64decode(ROOT_OF_SCANNER), ssl.enum_certificates
    knows = lambda b: {x[0][1] for c in b.client._client._transport._pool._ssl_context.get_ca_certs() for x in c["subject"] if x[0][0] == "commonName"}
    with mock.patch.object(ssl, "enum_certificates", lambda store: [(der, "x509_asn", True)] * (store == "ROOT") + list(real(store))), mock.patch.dict(os.environ, A_KEY="x"):
        for name, b in ("OpenAI's", brain.OpenBrain("m", "r", None, "A_KEY")), ("a server's nearby", brain.OpenBrain("m", "r", "https://models.lan/v1")), ("Anthropic's", brain.AnthropicBrain("m", "r", "A_KEY")):
            way = b.client._client._transport._pool._ssl_context; had = knows(b)
            check(f"{name} connection goes by what Windows trusts, and by the usual list", "Scanner Root for a test" in had and len(had) > 90, len(had))
            check("  and is checked as strictly as before", way.verify_mode == ssl.CERT_REQUIRED and way.check_hostname)
    def wrapped(text):
        try:
            try: raise ssl.SSLCertVerificationError(1, text)
            except ssl.SSLError as e: raise RuntimeError("Connection error.") from e
        except RuntimeError as e: return e
    unknown = wrapped("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1006)")
    for name, e in ("an API key", unknown), ("Claude Code", RuntimeError("API Error: Unable to connect to API: Self-signed certificate detected")), ("Claude Code again", RuntimeError("Unable to connect to API (UNABLE_TO_GET_ISSUER_CERT_LOCALLY)")):
        said = brain.plainly(e); check(f"{name}, and a scanner in between: said what it is", "Something else answers" in said and not WEAKER.search(said) and "Ask me once more" not in said, said)
    said = voice.plainly(RuntimeError("error sending request for url (https://chatgpt.com/x): invalid peer certificate: UnknownIssuer")); check("the voice says it as well", "Something else answers" in said, said)
    said = parts.unsealed(wrapped("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate is not yet valid (_ssl.c:1006)")); check("the clock of the PC is wrong: he is sent to the clock", "date or time" in said, said)
    said = parts.unsealed(unknown, "models.lan", own=True); check("a server of his own is named", said == "This PC does not trust the certificate of models.lan.", said)
    check("other trouble is not blamed on it", not any(parts.unsealed(x) for x in (RuntimeError("Connection error."), TimeoutError(), "the certificate of attendance is attached")))
    with mock.patch.object(brain.parts, "read", lambda *a: dict(ears=dict(use="small"))), mock.patch.dict(sys.modules, faster_whisper=types.SimpleNamespace(download_model=mock.Mock(side_effect=unknown))), mock.patch.object(configure, "before", dict), mock.patch.object(configure, "stop", lambda t: KEPT_SAID.append(t)):
        configure.ears("cpu", False); check("a speech model cannot be fetched because of it: said, and not that the internet is gone", "Something else answers" in KEPT_SAID[0] and "run install.cmd -Keep" in KEPT_SAID[0], KEPT_SAID)


if __name__ == "__main__":
    for part in [rename_wait, held, guarded, advice, taken, sealed]:
        try: part()
        except Exception as e: check(f"{part.__name__} runs to its end", False, repr(e))
    [t.join() for t in KEPT]
    print(f"\n{good}/{total}")
    os._exit(good != total)
