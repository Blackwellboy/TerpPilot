"""Names that were only misheard: folders and apps found by how they sound. No model, no microphone, nothing is opened.    python lab/soundalike_test.py"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import desktop, native, soundalike, system
from pc import Declined, Trouble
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
def files(names):
    f = system.Files.__new__(system.Files); f.roots, f.places, f.dirty, f.lock, f.hurry, f.ready = ["C:\\x"], {}, set(), threading.RLock(), threading.Event(), {"C:\\x": threading.Event()}; f.ready["C:\\x"].set()
    f.dirs = {"C:\\x": [(n, "folder", 0, time.time(), time.time()) for n in names] + [("inverse.txt", "txt", 5, time.time(), time.time())]}; return f


asked, opened = [], []
s = system.System.__new__(system.System); s.files, s.open = files(FOLDERS), opened.append
s.host = Fake(said="move the inverses folder to documents", approve=lambda what, item="": asked.append(what) and False)
s.do_find(dict(words="inverses", kind="folder", open=True), None)
check("the folder opens, though its name was misheard", opened[0].endswith("Invoices"), opened)
try: s.allowed("move", "Move Invoices to Documents"); ok = False
except Declined: ok = asked == ["Move Invoices to Documents"]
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
    d = desktop.Desktop.__new__(desktop.Desktop); d.apps = {a: dict(name=a, launch_path=a) for a in apps}; d.installed = d.go_on = lambda: None; d.front_of = lambda x: x["app_name"]
    d.windows = lambda: [dict(window_id=1, app_name=a, title=a) for a in launched]; return d
check("an app opens, though its name was misheard", pc_with(*APPS).open("creator") == "krita" and launched == ["krita"], launched)
launched.clear()
for name in ("twitch", "photoshop", "teams"):
    try: pc_with(*[a for a in APPS if a != "teams"], "twist").open(name); ok = False
    except desktop.Stop: ok = not launched
    check(f"{name} is not some other app", ok, launched)
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
