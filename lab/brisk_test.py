"""What listening costs while he talks: every part is asked about every half sentence, many times a second.

    python lab/brisk_test.py          the hands-free parts with stand-in windows: nothing on the screen, no model
"""
from here import LAB, ROOT
import sys, tempfile, threading, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import subprocess
import retouch, barsize, digits, dwell, ease, keys, knobs, menuing, headings, pointer, reflex, scrolls, spelling, tongue, unhurried, windowing, words
Fake, bad = types.SimpleNamespace, []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:700], flush=True)
    bad.append(what) if not ok else None


class Window:
    """Whoever reads it while he is still talking makes his ears wait."""
    at, url, title, app, hasty, rows, labels = dict(window_id=1, pid=1), "", "Letter", "notepad.exe", True, {}, []
    def read(self): raise AssertionError("the window was read while he was talking")
    recent = read


host = Fake(data=tempfile.mkdtemp(), s=Fake(state="live", mode="", saying="", lastly=""), terppilot=Fake(guest=None, open=False), desktop=Fake(current=lambda: None, front=None, allowed=lambda pid: True), addons={}, live=True, said="", asked="",
            log=lambda *a, **k: None, push=lambda *a, **k: None, screens=lambda: [])
before = threading.active_count()
parts = {m.__name__: getattr(m, name)(host) for m, name in ((digits, "Digits"), (pointer, "Pointer"), (barsize, "Barsize"), (ease, "Ease"), (dwell, "Dwell"), (spelling, "Spelling"), (scrolls, "Scrolls"), (retouch, "Amend"), (headings, "Outline"), (keys, "Keys"), (menuing, "Menuing"), (windowing, "Windowing"), (unhurried, "Unhurried"))}
check("nothing runs in the background for a part that he has not switched on", threading.active_count() == before, [t.name for t in threading.enumerate()])


def ask(name, text):
    return parts[name].quick(text if getattr(parts[name], "WHOLE", False) else reflex.plain(text), Window())


# ---- once for all of them ---------------------------------------------------------
reflex.bared.cache_clear()
for name in parts:
    ask(name, "and then we went to the lake with everybody from work")
check("the same words are looked through once, not by every part again", reflex.bared.cache_info().misses < 3, reflex.bared.cache_info())
was = tongue.code
try:
    tongue.code = "en"; english = reflex.plain("scroll, um, down")
    tongue.code = "de"; german = reflex.plain("scroll, um, down")
finally:
    tongue.code = was
check("and again after he has changed his language", english == "scroll down" and "um" in german, (english, german))

# ---- nobody holds it up -----------------------------------------------------------
LONG = dict(letters="a, " * 300, words="to, " * 150, thanks="thanks, " * 150, much="much " + "too " * 150, ways="move the mouse " + "left a little and " * 60, moves="the mouse " + "a " * 400, put="put " * 250, dots="... " * 250, gaps=" " * 1000,
            half="terp " * 200, talk="so I was thinking about the trip next month and whether we should book it now " * 14, zoom="zoom 1 " * 150, first="the first three " * 60, menu="open " + "its " * 250 + "menu", bar="make the bar bigger " * 50)


def slowest(f, text):
    """The best of three, so that a busy PC does not count."""
    took = []
    for k in range(3):
        words.steadied.cache_clear(); reflex.bared.cache_clear()
        began = time.perf_counter(); f(text); took.append(time.perf_counter() - began)
    return min(took)


for name in parts:
    worst = max((slowest(lambda t: ask(name, t), text), kind) for kind, text in LONG.items())
    check(f"{name}: a listener that repeats itself for a thousand letters costs it no quarter of a second", worst[0] < .25, worst)
for f in (words.steadied, words.is_stop, words.has_order, words.mode, words.is_goodbye):
    worst = max((slowest(f, text), kind) for kind, text in LONG.items())
    check(f"words.{f.__name__}: the same", worst[0] < .25, worst)
check("a stutter that goes on for long is still one", words.steadied("s, " * 45 + "scroll down") == "scroll down" and words.steadied("open " * 12 + "YouTube") == "open YouTube", (words.steadied("s, " * 45 + "scroll down"), words.steadied("open " * 12 + "YouTube")))
glide = pointer.on
pointer.on = lambda: True
try:
    check("a stop is heard while the mouse glides, and a long talk is no way to go", (ask("pointer", "stop") or {}).get("act") == "stop" and not ask("pointer", LONG["ways"]))
finally:
    pointer.on = glide

# ---- while he talks, no window is asked -------------------------------------------
kept, u = (knobs.commands, knobs.entries, menuing.u, menuing.gaming.closed), menuing.u
calls = []
try:
    knobs.commands = lambda *a, **k: calls.append("all of it") or [["File", "New"]]
    knobs.entries = lambda menu: calls.append("the bar") or [("&File", True, 5, 0), ("&Edit", True, 6, 0)]
    menuing.u, menuing.gaming.closed = Fake(GetMenu=lambda h: 3), lambda *a, **k: None
    hit, miss = ask("menuing", "open the file menu"), ask("menuing", "open the lunch menu")
    check("a menu bar is only glanced at while he talks, not gone through to the last entry", (hit or {}).get("name") == "file" and not miss and set(calls) == {"the bar"}, (hit, miss, calls))
    calls.clear(); later = Window(); later.hasty = False; later.rows = {1: dict(role="Edit", label="Text")}
    hit = parts["menuing"].quick("open the file menu", later)
    check("and read as always when he is done", (hit or {}).get("name") == "file" and calls == ["all of it"], (hit, calls))
finally:
    knobs.commands, knobs.entries, menuing.u, menuing.gaming.closed = kept

took = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = [sys.argv[1]]; import page, retouch; print('rewrite' in sys.modules)", ROOT], capture_output=True, text=True, stdin=subprocess.DEVNULL)
check("what only writes over text is not loaded at the start", took.stdout.strip() == "False", took.stdout + took.stderr[-300:])
print("\n" + (f"{len(bad)} of them failed: {bad}" if bad else "all of them passed"))
sys.exit(1 if bad else 0)
