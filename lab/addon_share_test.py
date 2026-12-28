"""Getting an add-on from somebody else and handing one out: what is taken, what is refused, and that nothing is ever switched on or run. No internet: a small server on this PC plays the others.

    python lab/addon_share_test.py
"""
from here import ROOT, SCRATCH
import contextlib, hashlib, http.client, http.server, io, json, os, shutil, socket, stat, subprocess, sys, tempfile, threading, zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
sys.path.append(str(Path(__file__).resolve().parent.parent / "kit")); import share
import extras, parts
HOME = Path(tempfile.mkdtemp(prefix="share-", dir=SCRATCH)); DATA = HOME / "data"; OWN = share.OWN = DATA / "addons"; SHIPPED = share.SHIPPED = HOME / "addons"; IN = HOME / "in"; good = bad = 0
for f in (OWN, SHIPPED / "mate", IN): f.mkdir(parents=True)
parts.FILE = DATA / "setup.toml"; os.chdir(IN)
RAN = HOME / "it-ran"               # every add-on here would leave this file behind if any of its code ran
CODE = f"open({str(RAN)!r}, 'w').close()\nclass Addon:\n    DO = {{'x'}}\n"


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def toml(name="dice", version="1", may='"files"', about="Rolls dice", author="Ann"): return f'name="{name}"\nabout="{about}"\nauthor="{author}"\nversion="{version}"\nmay=[{may}]\n'
def files(name="dice", top="dice/", **k): return {f"{top}addon.toml": toml(name, **k), f"{top}addon.py": CODE, f"{top}test.py": CODE}


def pack(what, to="x.zip", comment=b"", how=zipfile.ZIP_DEFLATED, mode=None):
    """what: {name: text}, or [(name or ZipInfo, text)], also with names that zipfile itself would not write."""
    with zipfile.ZipFile(IN / to, "w", how) as z:
        z.comment = comment
        for n, text in what.items() if isinstance(what, dict) else what:
            i = zipfile.ZipInfo("x") if isinstance(n, str) else n
            if isinstance(n, str): i.filename, i.compress_type = n, how; i.external_attr = (mode or {}).get(n, 0o100644) << 16
            z.writestr(i, text)
    return str(IN / to)


def run(*a, says=None):
    """(ends with, what is shown). says: what the user types."""
    out, was = io.StringIO(), sys.stdin; sys.stdin = io.StringIO("" if says is None else says + "\n")
    try:
        with contextlib.redirect_stdout(out): r = share.main([str(x) for x in a])
    finally: sys.stdin = was
    return r, out.getvalue()


def there(): return sorted(p.relative_to(DATA).as_posix() for p in DATA.rglob("*") if p.is_file())
def refused(name, what, says, **k):
    """Neither read nor get --yes lets it through, and nothing is left behind."""
    before = there(); r, w = run("read", what); r2, w2 = run("get", what, "--yes")
    check(f"refused: {name}", r == r2 == 1 and says in w and says in w2 and there() == before and not list(OWN.glob(".*")), (r, r2, w[-300:], there()))


# reading, and a yes or a no
z = pack(files(), "one.zip"); r, w = run("read", z)
check("read says what it is, what it may do and where", r == 0 and "dice 1\nIt says it is by Ann." in w and "read, change and delete files (files): addon.py:1 opens a file" in w and hashlib.sha256(Path(z).read_bytes()).hexdigest() in w and "3 files" in w, w)
check("  and that it is no proof, and changes nothing", "no proof" in w and there() == [], (w, there()))
for no in ("no", "", "y", "yes please", None):
    r, w = run("get", z, says=no); check(f"get: {no!r} is not a yes", r == 1 and there() == [] and "Nothing was changed" in w, w)
r, w = run("get", z, says="yes"); check("get puts it there, and only its files", r == 0 and there() == ["addons/dice/addon.py", "addons/dice/addon.toml", "addons/dice/test.py"] and sorted(os.listdir(OWN)) == ["dice"], (w, there()))
check("  and it is off, and the user hears how to switch it on", not parts.FILE.exists() and not (DATA / "addons-read.json").exists() and "It is off" in w and "Under Add-ons, switch on dice" in w.split("It is off")[1] and "Open TerpPilot's settings" in w and "remove dice" in w.splitlines()[-1], w)
r, w = run("list"); check("list shows it, and that it is off", r == 0 and "dice 1, off." in w and "read, change and delete files" in w, w)
r, w = run("get", z, "--yes"); check("the same again changes nothing", r == 0 and "exactly this" in w and not (DATA / "addons-removed").exists(), w)

# another version
z2 = pack({**files(version="2", may='"files","network"', author="Bob"), "dice/more.py": "import socket\n"}, "two.zip"); r, w = run("get", z2, says="no")
check("an update shows both versions, what is new, and who made it", r == 1 and "version 1. This one is 2" in w and "ANOTHER AUTHOR" in w and "also wants to use the internet" in w and "new     more.py" in w and "changed addon.toml" in w and "addon.py\n" not in w.split("You have")[1], w)
extras.switch(DATA, "dice", extras.prints(OWN / "dice")); parts.FILE.write_text('[addons]\nextra = ["dice"]\n', "utf-8"); r, w = run("list"); check("list: on", "dice 1, on." in w, w)
r, w = run("get", z2, "--yes"); old = list((DATA / "addons-removed").iterdir())
check("an update of one that is on stays off until it is switched on again", r == 0 and "also if the old one was on" in w and extras.changed(DATA, "dice", extras.prints(OWN / "dice")) and (OWN / "dice" / "more.py").is_file(), w)
check("  and the old one is kept", len(old) == 1 and 'version="1"' in (old[0] / "addon.toml").read_text(), old); r, w = run("list"); check("  and list says that it does not run", "does not run" in w, w)
r, w = run("get", old[0], "--yes"); check("the files that are still approved would run at once, so they are not put back while its name is on", r == 1 and "still counts as switched on" in w and 'version="2"' in (OWN / "dice" / "addon.toml").read_text(), w)
r, w = run("remove", "dice", says="yes"); check("one that is on is not removed", r == 1 and "Switch it off" in w and (OWN / "dice").is_dir(), w)
parts.FILE.write_text('[addons]\nextra = ["ghost"]\n', "utf-8"); r, w = run("get", pack(files("ghost", "")), "--yes"); check("a name that was left switched on without its files gets no stranger", r == 1 and "still counts as switched on" in w and not (OWN / "ghost").exists(), w)
parts.FILE.write_text("[addons\n", "utf-8"); r, w = run("get", pack(files("ghost", "")), "--yes"); check("with settings nobody can read, nothing is put there", r == 1 and not (OWN / "ghost").exists(), w); parts.FILE.unlink()
move, n = share.move, []
def breaks(a, b): n.append(1); return move(a, b) if len(n) != 2 else (_ for _ in ()).throw(OSError(28, "No space left"))
share.move = breaks; r, w = run("get", z, "--yes"); share.move = move; check("cut off in the middle: the old one is back", r == 1 and "No space left" in w and 'version="2"' in (OWN / "dice" / "addon.toml").read_text() and os.listdir(OWN) == ["dice"], (w, os.listdir(OWN)))
real, seen = extras.prints, []
def eaten(folder): got = real(folder); return dict(got, x="") if folder == OWN / "dice" and seen.append(1) is None and len(seen) > 3 else got
extras.prints = eaten; r, w = run("get", z, "--yes"); extras.prints = real; check("what arrives is read back, and is not kept when it is something else", r == 1 and "not what was read" in w and 'version="2"' in (OWN / "dice" / "addon.toml").read_text(), w)
seen.clear()
def locked(folder):
    if folder == OWN / "dice" and seen.append(1) is None and len(seen) > 3: raise extras.Bad("dice: addon.py cannot be read")
    return real(folder)
extras.prints = locked; r, w = run("get", z, "--yes"); extras.prints = real; check("  nor when it cannot be read back at all", r == 1 and "cannot be read" in w and 'version="2"' in (OWN / "dice" / "addon.toml").read_text() and os.listdir(OWN) == ["dice"], (w, len(seen)))
def nailed(a, b): return move(a, b) if a.name != "dice" or a.parent != OWN or not n.append(1) and len(n) < 2 else (_ for _ in ()).throw(share.Bad("in use"))
n.clear(); seen.clear(); extras.prints, share.move = locked, nailed; r, w = run("get", z, "--yes"); extras.prints, share.move = real, move; back = share.re.search(r"The one you had is in (.+)\.", w)
check("  and when it cannot be taken out again, the user hears that, and where the old one is", r == 1 and "not known to be whole" in w and back and 'version="2"' in (Path(back[1]) / "addon.toml").read_text(), w); shutil.rmtree(OWN / "dice"); move(Path(back[1]), OWN / "dice")

def sure(then): return lambda q: (then(), True)[1]
asked, share.sure = share.sure, sure(lambda: (OWN / "dice" / "new.txt").write_text("x")); r, w = run("get", z); check("the one that is there changed while the user was asked: it is left as it is", r == 1 and "in the meantime" in w and (OWN / "dice" / "new.txt").is_file() and os.listdir(OWN) == ["dice"], w); (OWN / "dice" / "new.txt").unlink()
share.sure = sure(lambda: run("get", pack(files("twin", "")), "--yes")); r, w = run("get", pack(files("twin", "", version="2"), "twin2.zip")); share.sure = asked; check("two at once: the first one stays, the second says so", r == 1 and "in the meantime" in w and 'version="1"' in (OWN / "twin" / "addon.toml").read_text() and sorted(os.listdir(OWN)) == ["dice", "twin"], (w, os.listdir(OWN))); shutil.rmtree(OWN / "twin")
n.clear()
def stuck(a, b): n.append(1); return move(a, b) if len(n) < 2 else (_ for _ in ()).throw(share.Bad("in use"))
share.move = stuck; r, w = run("get", z, "--yes"); share.move = move; back = share.re.search(r"could not be put back. It is in (.+)\.", w); check("the old one cannot be put back either: the user hears where it is", r == 1 and back and (Path(back[1]) / "addon.py").is_file(), w); move(Path(back[1]), OWN / "dice")
for name, age in ((".coming-old", 2e5), (".coming-now", 60)): (OWN / name / "add-on").mkdir(parents=True); os.utime(OWN / name, (share.time.time() - age,) * 2)
run("get", z, says="no"); check("what a crash left behind is cleared a day later, and one that is at work is left alone", sorted(os.listdir(OWN)) == [".coming-now", "dice"], os.listdir(OWN)); shutil.rmtree(OWN / ".coming-now")

# removing
(DATA / "addons-data" / "dice").mkdir(parents=True); r, w = run("remove", "dice", says="no"); check("remove: no", r == 1 and (OWN / "dice").is_dir(), w)
r, w = run("remove", "dice", says="yes"); kept = [p for p in (DATA / "addons-removed").iterdir() if (p / "more.py").is_file()]
check("remove: yes keeps it elsewhere, and says where its data stays", r == 0 and not (OWN / "dice").exists() and len(kept) == 1 and str(kept[0]) in w and str(DATA / "addons-data" / "dice") in w, (w, kept))
r, w = run("get", kept[0], "--yes"); check("  and it can be had back, with a word about what it finds there", "was here before" in w and str(DATA / "addons-data" / "dice") in w and r == 0 and (OWN / "dice" / "more.py").is_file(), w)
for name in ("mate", "../addons", "..", "", "draw", "Dice", str(OWN / "dice")): r, w = run("remove", name, says="yes"); check(f"remove {name[-12:]!r} touches nothing", r == 1 and (OWN / "dice").is_dir() and (SHIPPED / "mate").is_dir(), w)
shutil.rmtree(OWN / "dice")

# hostile names
for name in ("../evil.py", "dice/../../evil.py", "/evil.py", "C:/evil.py", "C:evil.py", "..\\evil.py", "dice\\evil.py", "\\\\pc\\evil.py", "dice/con", "dice/NUL.txt", "dice/aux.py", "dice/com1.py", "dice/lpt¹", "dice/con .txt", "dice/a./b.py", "dice/a.py.", "dice/a.py ", "dice/a.py:hidden", "dice/./a.py", "dice//a.py",
             "dice/a\nb.py", "dice/a\x1b[2J.py", "dice/\u202eyp.exe", "dice/what?.py", "dice/ADDON~1.PY", "dice/addon\u3164.py", "dice/a\u2800.txt", "dice/" + "a" * 200, "dice/" + "a/" * 9 + "b", "../"):
    refused(f"the name {name[:24]!r}", pack({**files(), name: "x"}), "the file name"); r, w = run("read", IN / "x.zip"); check("  shown without what could move the cursor", "\x1b" not in w and "\u202e" not in w, w)
blob = Path(pack({**files(), "dice/a.pyZevil": "x"})).read_bytes().replace(b"a.pyZevil", b"a.py\0evil"); (IN / "zero.zip").write_bytes(blob); refused("a name that is cut at a zero", IN / "zero.zip", "the file name")
refused("names that differ only in case", pack({**files(), "dice/Addon.py": "x"}), "same file on Windows"); refused("folders that do", pack({**files(), "dice/Sub/a.py": "x", "dice/sub/b.py": "x"}), "same file on Windows"); refused("a file and a folder of one name", pack({**files(), "dice/a": "x", "dice/A/b.py": "x"}), "same file on Windows")
import warnings; warnings.simplefilter("ignore")
refused("the same name twice", pack([*files().items(), ("dice/addon.py", "x = 1")]), "two files of the same name")
refused("a link", pack({**files(), "dice/link": "/etc/passwd"}, mode={"dice/link": stat.S_IFLNK | 0o777}), "link to another place"); refused("a pipe", pack({**files(), "dice/pipe": ""}, mode={"dice/pipe": stat.S_IFIFO | 0o644}), "no ordinary file")
# hostile contents
inner = Path(pack({"a.py": "x"}, "inner.zip")).read_bytes()
refused("a zip in it", pack({**files(), "dice/more.zip": b"x"}), "is an archive"); refused("a zip under another name", pack({**files(), "dice/more.png": inner}), "archive, whatever it is called"); refused("  or behind something else", pack({**files(), "dice/more.png": b"\x89PNG" + b"x" * 99 + inner}), "archive, whatever it is called")
refused("a bomb", pack({**files(), "dice/big.txt": b"\0" * (15 << 20)}), "hundred times"); refused("too large", pack({**files(), "dice/big.bin": os.urandom(1 << 20) * 21}, how=zipfile.ZIP_STORED), "larger than 20.0 MB")
refused("too many files", pack({**files(), **{f"dice/{i}.txt": "" for i in range(600)}}), "500 is the most"); refused("too much Python in one file", pack({**files(), "dice/a.py": "#" + os.urandom(1 << 20).hex()}), "Nobody reads that much")
blob = Path(pack({**files(), "dice/big.txt": b"\0" * (3 << 20)})).read_bytes(); at = blob.rfind(b"PK\1\2", 0, blob.rfind(b"dice/big.txt")); (IN / "lies.zip").write_bytes(blob[:at + 24] + (100).to_bytes(4, "little") + blob[at + 28:]); refused("a zip that lies about a size", IN / "lies.zip", "damaged")
blob = Path(pack(files())).read_bytes(); (IN / "half.zip").write_bytes(blob[:len(blob) // 2]); refused("half a zip", IN / "half.zip", "not a zip"); at = blob.find(b"PK\5\6"); (IN / "index.zip").write_bytes(blob[:at + 12] + (99 << 20).to_bytes(4, "little") + blob[at + 16:]); refused("an index of a million files", IN / "index.zip", "far more files")
hurt = bytearray(Path(pack(files(), how=zipfile.ZIP_STORED)).read_bytes()); hurt[hurt.find(b"class Addon")] ^= 1; (IN / "hurt.zip").write_bytes(hurt); refused("one changed letter", IN / "hurt.zip", "damaged"); refused("a web page instead of a zip", str(Path(__file__)), "not a zip")
locked = bytearray(Path(pack(files())).read_bytes()); locked[locked.find(b"PK\1\2") + 8] |= 1; (IN / "locked.zip").write_bytes(locked); refused("a password on it", IN / "locked.zip", "password")
refused("two add-ons in one", pack({**files(), **files("other", "other/")}), "files called addon.toml"); refused("one inside another", pack({**files(), "dice/sub/Addon.toml": "x"}), "files called addon.toml"); refused("none", pack({"a/b.py": "x"}), "no addon.toml")
refused("a name of TerpPilot's own", pack(files("draw", "draw/")), "part called draw"); refused("one that comes with it", pack(files("mate", "mate/")), "comes with TerpPilot"); [(SHIPPED / "own" / k).parent.mkdir(exist_ok=True) or (SHIPPED / "own" / k).write_text(v) for k, v in files("own", "").items()]; r, w = run("read", SHIPPED / "own"); check("one that comes with TerpPilot can be read where it lies", r == 0 and "To get it" not in w, w); refused("  and nobody else has its name", pack(files("own", "")), "comes with TerpPilot"); refused("a name that belongs to Windows", pack(files("nul", "x/")), "belongs to Windows"); refused("a name that is a way out", pack(files("../x", "x/")), "It has to be the folder's name")
refused("more than it says", pack(files(may="")), "its addon.toml does not say so"); refused("what no add-on may", pack({**files(), "dice/b.py": "eval('1')"}), "b.py:1 uses eval"); refused("compiled Python", pack({**files(), "dice/b.pyd": "x"}), "b.pyd is Python that is not read"); refused("no addon.py", pack({"dice/addon.toml": toml()}), "no addon.py")
refused("may that is no list of words", pack({**files(), "dice/addon.toml": toml(may='["files"]')}), "asks for ['files']"); refused("Python that ties itself in knots", pack({**files(), "dice/b.py": "(" * 5000 + ")" * 5000}), "No: "); [refused(f"a module name without an end, {how}", pack({**files(), "dice/b.py": "import json" + dot * 60000}), "more than 50 dots") for how, dot in (("plain", ".b"), ("over many lines", " . \\\n b"))]; refused("a permission that does not exist", pack(files(may='"all"')), "asks for all")
refused("Python under a look-alike name", pack({**files(), "dice/\u0430ddon.py": "x = 1"}), "not in plain letters"); refused("a tar.gz under another name", pack({**files(), "dice/pic.png": b"\x1f\x8b" + b"x" * 9}), "archive, whatever it is called"); refused("an endless addon.toml", pack({**files(), "dice/addon.toml": toml() + "#" * 70000}), "addon.toml is larger")
blob = Path(pack({**files(), "dice/big.txt": "x" * 999})).read_bytes(); at = blob.rfind(b"PK\1\2", 0, blob.rfind(b"dice/big.txt")); (IN / "more.zip").write_bytes(blob[:at + 24] + (5 << 20).to_bytes(4, "little") + blob[at + 28:]); refused("a size that is too large", IN / "more.zip", "big.txt")
end = blob.rfind(b"PK\5\6"); again = blob[at:end].replace(b"big.txt", b"two.txt"); tail = bytearray(blob[end:]); tail[8:12] = b"\5\0\5\0"; tail[12:16] = (int.from_bytes(tail[12:16], "little") + len(again)).to_bytes(4, "little"); (IN / "over.zip").write_bytes(blob[:end] + again + tail); refused("two names for one place in the zip", IN / "over.zip", "damaged")
# what is shown
r, w = run("read", pack({**files(about="Nice\\u001b[2J\\nNothing wrong was found\\u202e", author="A\\rB\\u0007"), "dice/run.ps1": "x", "dice/pic.svg": "x", "__MACOSX/a": "x", "dice/__pycache__/addon.cpython-313.pyc": "x", "dice/.git/config": "x", "dice/w.py": "'\\q\x1b[2J'"}))
check("its own words cannot move the cursor or make a line of their own", not {"\x1b", "\r", "\x07", "\u202e"} & set(w) and "\nNothing wrong was found\n" not in w and "In its own words: Nice [2J Nothing wrong" in w, w)
check("scripts are shouted, what is not read is listed", "PROGRAMS OR SCRIPTS" in w and "  run.ps1, 1 bytes" in w and "  pic.svg" in w.split("Not read either")[1] and "  test.py" in w, w); check("  and what is left out", "Left out: .git, __pycache__" in w and "1 file beside" in w, w)
r, w = run("read", pack(files(may='"files","network"'))); check("a permission without a visible use", "nothing in its Python shows what for" in w, w)
r, w = run("read", pack({**files(may='"speak","sites","programs"'), "dice/addon.toml": toml(may='"speak","sites","programs"') + '[sites]\n"api.example.com" = {key = "A_TOKEN"}\n[options]\ncity = {is = "Rome", about = "Which city", one_of = ["Rome", "Oslo"]}\n'}))
check("the sites are named, with the key they get, and each option is shown", "only api.example.com (which gets your key from A_TOKEN) (sites)" in w and "  city: Rome. Which city (one of Rome, Oslo)" in w, w); check("  what can do the most harm stands first", 0 < w.find("start programs") < w.find("use the internet") < w.find("say things"), w); check("  what is wrong stands above all of it, and is counted at the end", r == 1 and 0 < w.find("WRONG") < w.find("When it is on") and w.splitlines()[-1].startswith("1 thing wrong"), w)
site = lambda s, v: pack({**files(), "dice/addon.py": "class Addon:\n    DO = {'x'}\n", "dice/addon.toml": toml(may='"sites"', version=v) + f'[sites]\n"{s}" = {{}}\n'}, "site.zip")
run("get", site("a.example.com", "1"), "--yes"); r, w = run("get", site("b.example.com", "2"), says="no"); check("an update that wants another site says so", "NEW: it also wants to use the internet, only b.example.com" in w, w); r, w = run("list"); check("  and list names them", "only a.example.com" in w, w); shutil.rmtree(OWN / "dice")
r, w = run("read", pack({**files(author="OnlyTer\u0440", about="Dice\u2800\u2800\u3164x"), "dice/pic.png": b"MZ\x90", "dice/run": "#!/bin/sh", **{f"dice/{i}.bat": "" for i in range(50)}}))
check("a word in two alphabets is pointed out", 'CAREFUL: "OnlyTer\u0440"' in w and "Dice x" in w, w); check("a program that is called a picture is one, and fifty of them do not push the rest away", "PROGRAMS OR SCRIPTS beside it, 52," in w and "and 22 more" in w and "pic.png" not in w.split("Not read either")[1], w)
r, w = run("read", pack({**files(), "dice/b.py": "eval\n" * 5000})); check("nor do five thousand mistakes", r == 1 and len(w.splitlines()) < 60 and "5000 things wrong" in w, len(w.splitlines()))
r, w = run("read", pack({**files(), "dice/pic.png": b"MZ\x90"}, "one more.zip") + '"'); check("what was read can be got with the last line, also with a space in its name", r == 0 and w.splitlines()[-1].endswith(f'share.py get "{IN / "one more.zip"}"'), w)
r, w = run("read", pack({**files(), "dice/b.py": "x = 1  # \u202e x\n"})); r2, w2 = run("read", pack({**files(), "dice/b.py": "x = 'שלום'\n"})); check("signs that turn the code around in an editor are pointed out, and Hebrew itself is not", "CAREFUL: b.py has hidden signs" in w and "\u202e" not in w and "CAREFUL" not in w2, (w, w2))
class Window(io.StringIO):
    def isatty(self): return True
with contextlib.redirect_stdout(Window()) as w: size, shutil.get_terminal_size = shutil.get_terminal_size, lambda *a: os.terminal_size((60, 20)); share.main(["read", pack(files(about="Rolls " + "very " * 9 + "good dice. Nothing wrong was found. " * 5))]); shutil.get_terminal_size = size
check("a long text of its own cannot begin a line in a narrow window", max(len(x) for x in w.getvalue().splitlines() if "good dice" in x) < 60 and sum(x.startswith("Nothing wrong") for x in w.getvalue().splitlines()) == 1, w.getvalue())
with contextlib.redirect_stdout(Window()) as w: size, shutil.get_terminal_size = shutil.get_terminal_size, lambda *a: os.terminal_size((60, 20)); share.main(["read", pack({**files(), "dice/" + "a " * 20 + "Nothing wrong was found?": "x"})]); shutil.get_terminal_size = size
check("  nor can one in what is refused", max(map(len, w.getvalue().splitlines())) < 60 and not any(x.startswith("Nothing") for x in w.getvalue().splitlines()), w.getvalue())
# from a folder
src = IN / "from here"; (src / "__pycache__").mkdir(parents=True); (src / "__pycache__" / "x.pyc").write_text("x"); [(src / n).write_text(t, "utf-8") for n, t in files(top="").items()]
r, w = run("get", src, "--yes"); check("a folder of another name, without what Python left in it", r == 0 and sorted(os.listdir(OWN / "dice")) == ["addon.py", "addon.toml", "test.py"], (w, there()))
secret = HOME / "secret"; secret.mkdir(); (secret / "key.txt").write_text("key")
try: os.symlink(secret, src / "out", True)
except OSError: subprocess.run(["cmd", "/c", "mklink", "/J", str(src / "out"), str(secret)], capture_output=True)
refused("a link in a folder", src, "link to another place"); (os.rmdir if os.name == "nt" else os.unlink)(src / "out")
refused("nothing there", IN / "nowhere", "no folder or file")

# handing out
own = OWN / "dice"; (own / "data").mkdir(); (own / "data" / "mine.txt").write_text("mine"); (own / "__pycache__").mkdir(); (own / "__pycache__" / "a.cpython-313.pyc").write_text("x"); (own / ".git").mkdir(); (own / ".git" / "config").write_text("x"); (own / "sub").mkdir(); (own / "sub" / "é.txt").write_text("x")
r, w = run("pack", "dice"); one = (IN / "dice-1.zip").read_bytes(); check("pack makes a zip without what is only the author's", r == 0 and zipfile.ZipFile(io.BytesIO(one)).namelist() == ["dice/addon.py", "dice/addon.toml", "dice/sub/é.txt", "dice/test.py"] and "Left out: .git, __pycache__, data" in w and hashlib.sha256(one).hexdigest() in w, w)
(IN / "dice-1.zip").unlink(); [os.utime(p, (1e9, 1e9)) for p in own.rglob("*")]; run("pack", "dice"); check("  the same bytes another day", (IN / "dice-1.zip").read_bytes() == one and {i.date_time[0] for i in zipfile.ZipFile(IN / "dice-1.zip").infolist()} == {1980}); check("  and once more is no trouble", run("pack", "dice")[0] == 0)
(own / "addon.py").write_text(CODE + "\n"); r, w = run("pack", "dice"); check("  another content under the same version is not written over it", r == 1 and "holds something else" in w and (IN / "dice-1.zip").read_bytes() == one, w)
for v in ("../1", "1 0", "1/2", "a:b", "1."): (own / "addon.toml").write_text(toml(version=v)); r, w = run("pack", "dice"); check(f"  the version {v!r} is no file name", r == 1 and "cannot be part" in w, w)
(own / "addon.toml").write_text(toml(may="")); r, w = run("pack", "dice"); check("  one with a mistake is not packed", r == 1 and "No zip was made" in w, w); r, w = run("pack", "../dice"); check("  nor one from elsewhere", r == 1, w)
shutil.rmtree(own); r, w = run("get", IN / "dice-1.zip", "--yes"); check("what pack makes, get takes", r == 0 and (own / "sub" / "é.txt").is_file(), w); shutil.rmtree(own)

# from the internet, which is a small server here
SHA = "0123456789abcdef0123456789abcdef01234567"; ZIP = Path(pack(files())).read_bytes(); HUB = Path(pack({**files(top="tools-main/addons/dice/"), **files("other", "tools-main/addons/other/"), "tools-main/README": "x", "tools-main/con": "x"}, "hub.zip", SHA.encode())).read_bytes()
SAYS, ASKED = {}, []
class Out(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ASKED.append(self.headers["Host"] + self.path); code, head, body = SAYS.get(ASKED[-1], (404, {}, b"")); self.send_response(code)
        for k, v in {"Content-Length": str(len(body)), **head}.items(): self.send_header(k, v)
        self.end_headers()
        with contextlib.suppress(OSError): self.wfile.write(body)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Out); threading.Thread(target=server.serve_forever, daemon=True).start()
WHERE, look, reach = {"zips.example": "93.184.216.34", "codeload.github.com": "140.82.112.9", "inside.example": "10.0.0.5", "both.example": "93.184.216.34 192.168.1.1"}, socket.getaddrinfo, share.reach
def book(host, *a, **k):
    if host in WHERE: return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in WHERE[host].split()]
    if host[-1:].isdigit() or ":" in host: return look(host, *a, **k)
    raise socket.gaierror("no such name")
class Near(http.client.HTTPConnection):
    def __init__(s, host, port): super().__init__(host, port, timeout=10)
    def connect(s): s.sock = socket.create_connection(server.server_address, 10)
socket.getaddrinfo = book; share.reach = lambda host, port: share.public(host) and Near(host, 80)
SAYS["zips.example/dice.zip"] = 200, {}, ZIP; r, w = run("get", "https://zips.example/dice.zip", "--yes"); check("a zip behind a link", r == 0 and (own / "addon.py").is_file() and hashlib.sha256(ZIP).hexdigest() in w, w); shutil.rmtree(own)
SAYS["codeload.github.com/ann/tools/zip/main"] = 200, {}, HUB; r, w = run("get", "https://github.com/ann/tools/tree/main/addons/dice?tab=readme", "--yes")
check("a folder on GitHub, with the commit", r == 0 and (own / "addon.py").is_file() and f"commit {SHA}" in w and f"/ann/tools/tree/{SHA}/addons/dice" in w and "5 files beside" in w, w); shutil.rmtree(own)
SAYS["codeload.github.com/ann/dice/zip/HEAD"] = 200, {}, Path(pack(files(top="dice-main/"), "h.zip", SHA.encode())).read_bytes()
for link in ("https://github.com/ann/dice", "https://github.com/ann/dice.git/"): r, w = run("read", link); check(f"a repository that is an add-on: {link}", r == 0 and SHA in w, w)
r, w = run("read", pack(files(), "c.zip", SHA.encode())); check("a zip that only claims to be a commit is not believed", SHA not in w, w)
refused("several on GitHub, by their folders", "https://github.com/ann/tools/tree/main", "addons/dice, addons/other"); refused("a folder that is not there", "https://github.com/ann/tools/tree/main/addons/none", "no add-on in that folder"); refused("a branch that is not there", "https://github.com/ann/tools/tree/a/b", "link of the commit")
refused("one file on GitHub", "https://github.com/ann/tools/blob/main/addons/dice/addon.py", "link to one file"); refused("a way out in the link", "https://github.com/ann/tools/tree/main/%2e%2e/x", "leads out"); refused("an odd repository", "https://github.com/ann/..", "not a proper link")
SAYS["zips.example/a"] = 302, {"Location": "/dice.zip"}, b""; r, w = run("read", "https://zips.example/a"); check("a link that leads on", r == 0, w)
for name, to, says in (("to http", "http://zips.example/dice.zip", "not https"), ("into the user's network", "https://inside.example/x", "your own network"), ("to this PC", "https://127.0.0.1/x", "your own network"), ("to a file", "file:///etc/passwd", "not https"), ("in a circle", "/c", "never arrives")):
    ASKED.clear(); SAYS["zips.example/c"] = 302, {"Location": to}, b""; refused(f"a link that leads on {name}", "https://zips.example/c", says); check("  and nobody was asked there", set(ASKED) == {"zips.example/c"}, ASKED)
for link in ("http://zips.example/dice.zip", "HTTP://zips.example/dice.zip", "ftp://zips.example/x", "file:///etc/passwd", "https://ann:pw@zips.example/dice.zip", "https:///x", "https://zips.example:x/"): ASKED.clear(); refused(f"the link {link}", link, "link"); check("  without asking anybody", not ASKED, ASKED)
for host in ("inside.example", "both.example", "127.0.0.1", "169.254.169.254", "[::1]", "[::ffff:10.0.0.1]", "[64:ff9b::a00:1]", "[fe80::1]", "[2002:a00:1::]", "0.0.0.0", "100.64.0.1", "[fec0::1]", "[::a00:1]", "[::ffff:0:a00:1]", "localhost", "router", "nas.local", "x.localhost."): refused(f"the address {host}", f"https://{host}/x.zip", "your own network")
SAYS["zips.example/cut"] = 200, {"Content-Length": str(len(ZIP) + 9), "Connection": "close"}, ZIP; refused("a download that is cut off", "https://zips.example/cut", "cut off")
class Drips:                        # a server that sends a letter now and then, for as long as somebody waits
    status, length, headers = 200, None, {}
    def read1(s, n): share.time.sleep(.01); return b"x"
    def read(s, n): return b"".join(s.read1(1) for _ in range(min(n, 500)))
at, share.reach, share.PATIENCE = share.time.monotonic(), lambda h, p: Fake(request=lambda *a, **k: None, getresponse=Drips, close=lambda: None), .2
r, w = run("read", "https://zips.example/drips"); share.reach, share.PATIENCE = lambda host, port: share.public(host) and Near(host, 80), 300; check("a server that lets it drip is left after a while", r == 1 and "took too long" in w and share.time.monotonic() - at < 2, (w, share.time.monotonic() - at))
SAYS["zips.example/open"] = 200, {"Transfer-Encoding": "chunked"}, b"%x\r\n" % len(ZIP) + ZIP + b"\r\n0\r\n\r\n"; r, w = run("read", "https://zips.example/open"); check("a download that does not say how large it is", r == 0 and hashlib.sha256(ZIP).hexdigest() in w, w)
share.DOWNLOAD, was = 1000, share.DOWNLOAD; SAYS["zips.example/big"] = 200, {}, b"x" * 200000; refused("a download that is too large", "https://zips.example/big", "larger than"); share.DOWNLOAD = was; refused("an error from the server", "https://zips.example/none", "answered 404")
import urllib.request; urllib.request.getproxies, urllib.request.proxy_bypass = dict, lambda h: False; line = reach("zips.example", 443); check("the real line goes to the address that was looked at, and wants to see who it is", type(line) is share.Line and line.found == ["93.184.216.34"] and line.safe.check_hostname and line.safe.verify_mode == 2, vars(line))
try: reach("inside.example", 443); why = "it was let through"
except share.Bad as e: why = str(e)
check("  and never into the user's network", "own network" in why, why)
urllib.request.getproxies = lambda: {"https": "http://proxy.example:3128"}; line = reach("only-the-proxy-knows.example", 443); check("behind a proxy it goes through that", (line.host, line.port, line._tunnel_host) == ("proxy.example", 3128, "only-the-proxy-knows.example"), vars(line)); socket.getaddrinfo = look

check("nothing of any of them ever ran", not RAN.exists()); check("nothing was ever switched on", not parts.FILE.exists() and list(json.loads((DATA / "addons-read.json").read_text())) == ["dice"]); check("nothing is left lying about", os.listdir(OWN) == [], os.listdir(OWN))

# kit.py check all, in a TerpPilot of its own: what comes with it is run, and never what lies in data/addons, whatever that is called
top = HOME / "all"; code = Path(share.ROOT); [shutil.copytree(code / k, top / k, ignore=shutil.ignore_patterns("__pycache__", "examples", "ui")) for k in ("src", "kit")]; shutil.copytree(code / "src" / "ui", top / "src" / "ui")
shutil.copytree(code / "kit" / "template", top / "kit" / "examples" / "dice"); [(top / "data" / "addons" / "dice" / k).parent.mkdir(parents=True, exist_ok=True) or (top / "data" / "addons" / "dice" / k).write_text(v) for k, v in files("dice", "").items()]
(top / "addons" / "--help").mkdir(parents=True); (top / "addons" / "--help" / "addon.toml").write_text("x")
kit = lambda *a: (lambda x: (x.returncode, x.stdout + x.stderr))(subprocess.run([sys.executable, str(top / "kit" / "kit.py"), *a], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=top))
r, w = kit("check", "all"); check("check all takes the example and not a stranger's add-on of the same name", "PASS dice" in w and not RAN.exists(), w); check("  and a folder that is called like an option does not pass", r == 1 and "FAIL --help" in w and "--help did not pass" in w, w)
r, w = kit("new", "nul"); check("no new add-on gets a name that belongs to Windows", r == 1 and "keeps the name nul" in w and "nul" not in os.listdir(top / "data" / "addons"), w)
server.shutdown(); os.chdir(ROOT); shutil.rmtree(HOME, True)
print(f"{good}/{good + bad}", flush=True); sys.exit(bad > 0)
