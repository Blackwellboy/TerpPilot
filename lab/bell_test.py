"""Timers and Windows' own list of notifications to come. Nothing is shown or heard: the entries lie weeks ahead, belong to a name of the lab's own, and are taken off again.

    python lab/bell_test.py
"""
from here import LAB, ROOT, SCRATCH
import ctypes, json, os, subprocess, sys, threading, time
os.environ.setdefault("TERPPILOT_LAB", "bell")          # this is a lab, however it was started
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
import winreg
import bell, pc

OUT = Path(SCRATCH + "/bell"); OUT.mkdir(parents=True, exist_ok=True); count = [0, 0]; FAR = time.time() + 20 * 86400
def ok(name, good, note=""): count[0] += bool(good); count[1] += 1; print("PASS" if good else "FAIL", f"{name:66}", note)
def lab(kind="timer", data=OUT): return bell.Bell(data, kind, app="OnlyTerp.TerpPilot.Lab", on=True)
def until(test, wait=3.0):
    end = time.time() + wait
    while not test() and time.time() < end: time.sleep(.01)
    return test()


b, other, copy = lab(), lab("plan"), lab(data=OUT / "copy")
try:
    # ---- the list ----------------------------------------------------------
    ok("the app itself is silent in a lab", not bell.Bell(OUT, "timer").on and bell.Bell(OUT, "timer").keep({"x": (FAR, "", "", True)}) is False)
    rows = {"a": (FAR, "Pasta <&> \"tea\" \U0001f35d", "It is time.", True), "b": (FAR + 60, "Oven", "", False)}
    ok("Windows takes them", b.keep(rows) and b.list() == {"a", "b"}, b.trouble)
    t = time.perf_counter(); b.keep(rows); ms = 1000 * (time.perf_counter() - t); ok("again: nothing doubled, and quick", b.list() == {"a", "b"} and ms < 200, f"{ms:.1f} ms")
    other.keep({"c": (FAR, "x", "", False)}); copy.keep({"d": (FAR, "x", "", True)}); b.keep({"b": rows["b"]})
    ok("each keeps to its own", (b.list(), other.list(), copy.list()) == ({"b"}, {"c"}, {"d"}))
    seen = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(Path(bell.__file__).parent)!r}); import bell; print(sorted(bell.Bell({str(OUT)!r}, 'timer', app='OnlyTerp.TerpPilot.Lab', on=True).list()))"], capture_output=True, text=True, creationflags=0x08000000)
    ok("another program sees them, so they outlive this one", seen.stdout.strip() == "['b']", seen.stdout + seen.stderr)
    other.keep({"1-5": (FAR, "x", "", False), "2-5": (FAR, "x", "", False)}); other.keep({"1-6": (FAR, "x", "", False)}, "1-"); ok("only those that begin like this: the others of the kind stay", other.list() == {"1-6", "2-5"}, other.list()); other.keep({"c": (FAR, "x", "", False)})
    ok("one in the past is left out, not an error", b.keep({"b": rows["b"], "old": (time.time() - 5, "x", "", True)}) and b.list() == {"b"})
    ok("what was shown can be asked for", b.shown() == set() and not b.trouble, b.trouble)
    # the name Windows shows, written into a registry file of the lab's own
    hive, key = OUT / f"hive{os.getpid()}", ctypes.c_void_p(); ctypes.WinDLL("advapi32").RegLoadAppKeyW(str(hive), ctypes.byref(key), 0xF003F, 0, 0)
    root = winreg.CreateKey(key.value, "root"); bell.register(root); got = winreg.QueryValueEx(winreg.OpenKey(root, r"Software\Classes\AppUserModelId\OnlyTerp.TerpPilot"), "DisplayName")[0]
    ok("the name it registers", got == "TerpPilot"); winreg.CloseKey(root); winreg.CloseKey(key.value)

    # ---- the timers --------------------------------------------------------
    file = OUT / "timers.json"; file.unlink(missing_ok=True); rang = []; ring = lambda what, late: rang.append((what, late))
    t = pc.Timers(file, ring, b); t.add(1.5, "tea"); t.add(900, "oven"); ok("a timer is on Windows' list as well", until(lambda: len(b.list()) == 2), b.list())
    ok("it rings on time, once", until(lambda: rang, 4) and rang[0][0] == "tea" and rang[0][1] < .2, rang); ok("and is off Windows' list before that would ring", until(lambda: len(b.list()) == 1, 1), b.list())
    t.add(1, "eggs"); t.add(1.02, "rice"); ok("two at nearly the same time", until(lambda: len(rang) == 3), rang); ok("said in plain words", t.said().startswith("Oven rings in 15 minutes, at "), t.said())
    t.cancel("oven"); ok("cancelled: gone from both", until(lambda: not b.list() and json.loads(file.read_text("utf-8")) == [], 15), (b.list(), file.read_text("utf-8")))
    t.add(800, "cake"); until(lambda: len(b.list()) == 1); visit, no = b.visit, [1, 1]; b.visit = lambda do, otherwise: otherwise if threading.current_thread().name == "timers" and no and no.pop() else visit(do, otherwise)
    t.cancel("cake"); ok("Windows is too busy to take it off: asked again", until(lambda: not b.list(), 8) and not no, b.list()); b.visit = visit
    t.add(600, "bread"); until(lambda: len(b.list()) == 1); name = next(iter(b.list())); t.close()
    ok("closed: Windows keeps it", b.list() == {name})
    rang.clear(); t = pc.Timers(file, ring, b); time.sleep(.3); ok("the next start takes it up again, once", b.list() == {name} and not rang and t.describe()[0].startswith("bread")); t.close()

    def late(shown):
        """It was due ten minutes ago, while nothing of this was running."""
        file.write_text(json.dumps([dict(at=(at := time.time() - 600), what="soup")]), "utf-8"); rang.clear()
        class Told(bell.Bell):
            def shown(self): return {pc.Timers.name(dict(at=at))} if shown else set()
        x = pc.Timers(file, ring, Told(OUT, "timer", app="OnlyTerp.TerpPilot.Lab", on=True)); time.sleep(.4); x.close(); return list(rang), json.loads(file.read_text("utf-8"))
    r = late(True); ok("Windows rang meanwhile: not again", r == ([], []), r)
    r = late(False); ok("nobody rang: said now, once", len(r[0]) == 1 and 590 < r[0][0][1] < 620 and r[1] == [], r)
    file.write_text("{broken", "utf-8"); t = pc.Timers(file, ring, b); t.add(500, "x"); ok("a broken file is kept aside", (OUT / "timers.unreadable.json").read_text() == "{broken" and len(json.loads(file.read_text("utf-8"))) == 1); t.close()

    for bad in ("{}", "null", '[{"what": "x"}]', "7"):
        file.write_text(bad, "utf-8"); t = pc.Timers(file, ring, b); t.add(500, "x"); time.sleep(.1); ok(f"a file with something else in it: {bad}", len(t.list) == 1 and t.thread.is_alive()); t.close()
    file.write_text("[]", "utf-8"); t = pc.Timers(file, ring, b); t.add(500, "odd \x0b\ud83c letter"); t.add(600, "good"); ok("a letter Windows does not take spoils nothing", until(lambda: len(b.list()) == 2), b.trouble); t.close()
    rang.clear(); t = pc.Timers(file, lambda what, late: ring(what, late) or 1 / 0, None); t.put([]); t.add(1, "one"); t.add(1.4, "two"); ok("trouble with one ring does not end the others", until(lambda: len(rang) == 2), rang); t.close(); file.unlink(missing_ok=True)

    # ---- what waiting costs ------------------------------------------------
    t = pc.Timers(file, ring, b); time.sleep(.5); a = time.process_time(); time.sleep(10); used = time.process_time() - a; t.close(); ok("ten seconds of waiting", used < .02, f"{1000 * used:.1f} ms of processor time")
finally:
    [x.keep({}) for x in (b, other, copy)]; ok("nothing left on Windows' list", not (b.list() | other.list() | copy.list()))
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
