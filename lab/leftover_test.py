"""system.py: what must not stay behind, such as folders that have gone. No window, no model, nothing of this PC: the disk and the devices are made up.

    python lab/leftover_test.py
"""
import ntpath, sys, threading, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import pc, system, undo
Fake = types.SimpleNamespace; bad = []
def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if not ok else ""), flush=True); ok or bad.append(name)
def like(module, **other): return Fake(**{**{n: getattr(module, n) for n in dir(module) if not n.startswith("__")}, **other})

print("--- a folder is renamed, moved or thrown away: Windows tells only of the folder it was in")
top, disk = r"C:\Pictures", {r"C:\Pictures": ["Trip", "Work"], r"C:\Pictures\Trip": ["harbor.jpg", "Day 2"], r"C:\Pictures\Trip\Day 2": ["boat.jpg"], r"C:\Pictures\Work": ["desk.jpg"]}
shut, real = set(), system.os; system.os = Fake(path=like(ntpath, isdir=lambda p: p in disk))
F = system.Files.__new__(system.Files); F.places, F.dirs, F.dirty, F.limit, F.lock, F.hurry, F.halt, F.rest, F.stopped, F.roots, F.blind = {}, {}, set(), 40_000, threading.RLock(), threading.Event(), False, {}, False, [top], {}
F.scan = lambda d, only=None: [] if d in shut else [(n, "folder" if f"{d}\\{n}" in disk else "jpg", 5, 1e9, 1e9) for n in disk.get(d, [])]
def knows(*changed): F.dirty.update(changed); F.fresh(); return sorted(f"{d}\\{r[0]}"[len(top) + 1:] for d, rows in F.dirs.items() for r in rows if r[1] != "folder")
F.hurry.set(); F.walk(top, top); check("all of it is known", knows() == [r"Trip\Day 2\boat.jpg", r"Trip\harbor.jpg", r"Work\desk.jpg"], knows())
disk[top] = ["Lisbon", "Work"]; disk[r"C:\Pictures\Lisbon"], disk[r"C:\Pictures\Lisbon\Day 2"] = disk.pop(r"C:\Pictures\Trip"), disk.pop(r"C:\Pictures\Trip\Day 2")
got = knows(top); check("renamed: its files are found once, where they are now", got == [r"Lisbon\Day 2\boat.jpg", r"Lisbon\harbor.jpg", r"Work\desk.jpg"], got)
shut.add(top); got = knows(top); check("a folder that cannot be read just now: what is in the folders below is still known", len(got) == 3, got); shut.clear(); knows(top)
disk[top] = ["Work"]; del disk[r"C:\Pictures\Lisbon"], disk[r"C:\Pictures\Lisbon\Day 2"]
got = knows(top + "\\*"); check("thrown away, and too much happened at once to tell of each: gone here as well", got == [r"Work\desk.jpg"], got); system.os = real

opened = []; s = system.System.__new__(system.System); s.host, s.files, s.open = Fake(), Fake(how=""), opened.append
def open_one(want, kind, *names):
    s.host.said = "open " + want
    s.files.find = lambda *a: ([(n, 5, 1e9) for n in names], len(names), [])
    s.do_find(dict(words=want, kind=kind, open=True), None)
open_one("invoice 42", "pdf", "Invoice 142.pdf"); open_one("invoice 42", "pdf", "Invoice 142.pdf", "Invoice 42.pdf")
check("open only the invoice with his number", opened == ["Invoice 42.pdf"], opened)
opened.clear(); open_one("invoice 42", "pdf", "Invoice 42 of 2026-03-05.pdf"); check("a date behind the number does no harm", opened == ["Invoice 42 of 2026-03-05.pdf"], opened)
opened.clear(); open_one("lecture 4", "video", "Lecture.mp4"); open_one("lecture 4", "video", "Lecture.mp4", "Lecture 4.mp4")
check("the 4 in mp4 does not count as the lecture number", opened == ["Lecture 4.mp4"], opened)
for want, wrong, right in (("version 2.2", "Version 2.3.pdf", "Version 2.2.pdf"), ("invoice 42", "Invoice No 142, issue 42.pdf", "Invoice No. 42.pdf"), ("order B13", "Order C13.pdf", "Order B13.pdf")):
    opened.clear(); open_one(want, "pdf", wrong); open_one(want, "pdf", wrong, right)
    check(f"open {want} only when its whole number fits", opened == [right], opened)

print("--- undo for another microphone")
class Sound:
    now = ["speakers", "desk"]
    def all(s, flow=0): return [(i, n, i == s.now[flow]) for i, n in ([("speakers", "Speakers"), ("phones", "Headphones")], [("desk", "Desk mic"), ("webcam", "Webcam mic")])[flow]]
    def use(s, i): s.now = [i, s.now[1]] if i in ("speakers", "phones") else [s.now[0], i]
def back():
    try: notes[-1][1]()
    except (undo.Left, undo.Gone) as e: return str(e)
S = system.System.__new__(system.System); S.host, S.sound = Fake(), Sound(); notes, real = [], undo.note; undo.note = lambda host, kind, said, back=None, **more: notes.append((said, back))
S.do_mic(dict(to="webcam"), None); check("the other microphone, and it is called that", S.sound.now == ["speakers", "webcam"] and "microphone" in notes[-1][0], (S.sound.now, notes))
why = back(); check("undo: the one before hears him again", S.sound.now == ["speakers", "desk"], why)
S.do_mic(dict(to="webcam"), None); S.sound.use("desk"); S.sound.use("phones"); why = back(); check("he went back himself: nothing to undo, whatever plays the sound", S.sound.now == ["phones", "desk"] and "already" in str(why), why)
S.do_output(dict(to="speakers"), None); why = back(); check("where the sound plays goes back as before", S.sound.now == ["phones", "desk"], why); undo.note = real

print("--- the brightness of a screen: what Windows opened for it is given back")
class Screen:                       # stands in for dxva2.dll
    level, made, open_, wrong = 50, 0, set(), []
    def GetNumberOfPhysicalMonitorsFromHMONITOR(s, h, n): n._obj.value = 2
    def GetPhysicalMonitorsFromHMONITOR(s, h, n, every):
        for x in every: Screen.made += 1; x.h = s.made; s.open_.add(s.made)
    def GetMonitorBrightness(s, h, low, now, high): s.used(h); now._obj.value, high._obj.value = s.level, 100; return 1
    def SetMonitorBrightness(s, h, v): s.used(h); Screen.level = v; return 1
    def DestroyPhysicalMonitor(s, h): s.used(h); s.open_.discard(h.value); return 1
    def used(s, h): h.value in s.open_ or s.wrong.append(h.value)
real = system.c, pc.screens, undo.note; system.c, pc.screens, undo.note = like(system.c, WinDLL=lambda name: Screen()), lambda: [(1,)], lambda host, kind, said, back=None, **more: notes.append((said, back))
S.do_brightness(dict(to=80), None); check("it is set", Screen.level == 80); back(); check("and undone", Screen.level == 50)
check("nothing stays open, and nothing was used after it was given back", Screen.made and not Screen.open_ and not Screen.wrong, (Screen.made, Screen.open_, Screen.wrong)); system.c, pc.screens, undo.note = real

print(f"{len(bad)} failed: {'; '.join(bad)}" if bad else "all good"); import os; os._exit(bool(bad))
