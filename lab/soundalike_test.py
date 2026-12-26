"""Names that were only misheard: folders and apps found by how they sound. No model, no microphone, nothing is opened.    python lab/soundalike_test.py"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from here import ROOT
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
import page                                    # noqa: F401  before comtypes
import desktop, native, soundalike, system
from pc import Trouble
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


FOLDERS = "Invoices Marigold Quokka Lantern Courtyard Saffron Toowoomba Budget Photos Recipes Garden Music Backups Clients Harbor Holiday Projects Videos Scripts Templates Drafts Reports Fonts".split() + ["Kayak Trips"]
APPS = ["krita", "blender", "discord", "audacity", "inkscape", "davinci resolve", "libreoffice writer", "calculator", "notepad", "firefox", "steam", "zoom", "teams"]
# what Whisper and Parakeet really wrote down for these names, in lab recordings of computer voices
for said, want in dict(inverses="Invoices", invases="Invoices", quaker="Quokka", quakai="Quokka", cortard="Courtyard", tuwoomba="Toowoomba", kylactrips="Kayak Trips", saphron="Saffron").items():
    check(f"{said} is {want}", soundalike.nearest(said, FOLDERS) == want, soundalike.ranked(said, FOLDERS)[:3])
for said, want in {"marry gold": "Marigold", "lan turn": "Lantern"}.items():
    check(f"{said}, in two words, is {want}", soundalike.nearest(said, FOLDERS) == want, soundalike.ranked(said, FOLDERS)[:3])
for said, want in {"creator": "krita", "discard": "discord", "audasty": "audacity", "blinder": "blender", "libra office writer": "libreoffice writer", "tavenchi resolve": "davinci resolve"}.items():
    check(f"{said} is {want}", soundalike.nearest(said, APPS) == want, soundalike.ranked(said, APPS)[:3])
for said in ("taxes", "wedding", "photoshop", "notes", "the", "up", "5", "", "holler", "weather", "passwords", "cooking", "same", "team"):
    check(f"{said!r} is none of them", soundalike.nearest(said, FOLDERS + APPS) is None, soundalike.ranked(said, FOLDERS + APPS)[:3])
check("two that fit about as well are not decided here", soundalike.nearest("mary", ["Marie", "Merry"]) is None and set(soundalike.perhaps("mary", ["Marie", "Merry", "Budget"])) == {"Marie", "Merry"}, soundalike.ranked("mary", ["Marie", "Merry"]))
t = time.perf_counter(); soundalike.nearest("something else", [f"folder number {i}" for i in range(5000)]); check("five thousand folders in under a second", time.perf_counter() - t < 1, time.perf_counter() - t)


# ---- where it is used
system.tidy.index = lambda *a, **k: []            # nothing is asked of Windows' own search
def files(names):
    f = system.Files.__new__(system.Files); f.roots, f.places, f.dirty, f.lock, f.hurry, f.ready = ["C:\\x"], {}, set(), threading.RLock(), threading.Event(), {"C:\\x": threading.Event()}; f.ready["C:\\x"].set()
    f.used, f.reader, f.rest, f.ask, f.stopped = Fake(all=dict, leads=lambda link: None), Fake(look=lambda rows, want, stopped=None: ({}, len(rows))), [], None, False
    f.dirs = {"C:\\x": [(n, "folder", 0, time.time(), time.time()) for n in names] + [("inverse.txt", "txt", 5, time.time(), time.time())]}; return f


asked, opened = [], []
s = system.System.__new__(system.System); s.files, s.open = files(FOLDERS), opened.append
s.host = Fake(said="move the inverses folder to documents", approve=lambda what, item="": asked.append(what) and False)
def folder(words):
    try: s.do_find(dict(words=words, kind="folder", open=True), None); return "opened"
    except Trouble as e: return str(e)
said = folder("inverses"); check("a folder whose name was misheard is a question, and it names it", not opened and "Invoices sounds like it" in said and "Ask whether" in said, (said, opened))
for words in ("london", "marble", "leaders", "guardian"): said = folder(words); check(f"{words} opens no folder that only sounds like it", not opened, (said, opened))
for words, want in {"lan tern": "Lantern", "kayaktrips": "Kayak Trips", "invoice": "Invoices"}.items(): opened.clear(); folder(words); check(f"{words} is {want}, without a question", [x.split("\\")[-1] for x in opened] == [want], opened)
opened[:] = ["one"]; s.do_find(dict(words="inverses", kind="folder"), None); check("it is found, by its real name", s.found[0].endswith("Invoices") and len(opened) == 1, s.found)
try: s.allowed("move", "Move Invoices to Documents"); ok = False
except Trouble: ok = asked == ["Move Invoices to Documents"]
check("a guessed name is never moved without a question, however clear his words were", ok, asked)
asked.clear(); s.do_find(dict(words="invoices", kind="folder"), None); s.allowed("move", "Move Invoices to Documents")
check("a name that was heard right is as before", not asked and s.guess is None, asked)
s.do_find(dict(words="inverse", kind="document"), None)
check("a file is still found by its own name", s.found[0].endswith("inverse.txt"), s.found)
try: s.do_find(dict(words="wedding", kind="folder"), None); said = "found something"
except Trouble as e: said = str(e)
check("nothing like it: it says so", "found no folder" in said and "sound" not in said, said)
s.files = files(["Marie", "Merry"])
try: s.do_find(dict(words="mary", kind="folder", open=True), None); said = "opened something"
except Trouble as e: said = str(e)
check("two like it: it opens neither and names both", "Marie" in said and "Merry" in said and len(opened) == 1, (said, opened))

launched = []; native.launch = launched.append
def pc_with(*apps):
    d = desktop.Desktop.__new__(desktop.Desktop); d.apps = {a: dict(name=a, launch_path=a) for a in apps}; d.only = None; d.installed = d.go_on = lambda: None; d.front_of = lambda x: x["app_name"]
    d.windows = lambda: [dict(window_id=1, app_name=a, title=a) for a in launched]; return d
def app_(name, *apps):
    launched.clear()
    try: return pc_with(*apps).open(name)
    except desktop.Stop as e: return str(e)
for name, want, apps in (("creator", "krita", APPS), ("wood", "word", ["word", "krita"]), ("pint", "paint", ["paint"]), ("click", "clock", ["clock"]), ("audasty", "audacity", APPS)):
    said = app_(name, *apps); check(f"{name}: it does not open {want}, it asks", not launched and want in said and "Ask him" in said, (said, launched))
for name, want in {"spotfy": "spotify", "da vinci resolve": "davinci resolve", "disc cord": "discord"}.items(): app_(name, "spotify", *APPS); check(f"{name} is {want}, without a question", launched == [want], launched)
launched.clear()
for name in ("twitch", "photoshop", "teams"):
    try: pc_with(*[a for a in APPS if a != "teams"], "twist").open(name); ok = False
    except desktop.Stop: ok = not launched
    check(f"{name} is not some other app", ok, launched)

asked.clear(); started, was = [], system.os.startfile; system.os.startfile = started.append; s.windows = lambda: [(1, 1, "a", "Marigold")] if started else []; s.front = lambda *a: None
with __import__("tempfile").TemporaryDirectory() as top:
    (Path(top) / "Marigold").mkdir(); (Path(top) / "Marigold.exe").write_text("")
    system.System.open(s, str(Path(top) / "Marigold")); check("a folder is opened, and is no program to ask about", len(started) == 1 and not asked, (started, asked))
    try: system.System.open(s, str(Path(top) / "Marigold.exe")); ok = False
    except Trouble: ok = asked == ["Run Marigold.exe"] and len(started) == 1
    check("a program is", ok, (started, asked))
system.os.startfile = was
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
