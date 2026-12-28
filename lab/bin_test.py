"""Deleting never goes past the Recycle Bin: not when it is switched off for the drive, not when it is too small, and what is linked to another drive goes into the bin of that one.

    python lab/bin_test.py          with settings of its own beside those of Windows. Nothing goes into your Recycle Bin
On GitHub's machines it switches the real one off and on as well, and looks where the files end up.
"""
from here import LAB, ROOT, SCRATCH
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import system       # noqa: E402
from pc import Trouble          # noqa: E402

k, REAL, TEST = system.k, system.BIN, "Software\\TerpPilotBinTest"
AT, bad = Path(system.really_at(Path(SCRATCH + "/bin"))), []


def check(what, good, more=""):
    print("PASS" if good else "FAIL", what, "" if good else str(more)[:400], flush=True)
    bad.extend([what] * (not good))


def file(name, much=100, at=AT):
    (at / name).parent.mkdir(parents=True, exist_ok=True); (at / name).write_bytes(b"x" * much)
    return str(at / name)


def key(drive):
    buf = system.c.create_unicode_buffer(64); k.GetVolumeNameForVolumeMountPointW(drive + "\\", buf, 64)
    return f"{system.BIN}\\Volume\\{buf.value[10:].strip(chr(92))}"


def put(where, **values):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, where) as h:
        for n, v in values.items():
            winreg.SetValueEx(h, n, 0, winreg.REG_DWORD, v)


def drop(where):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, where) as h:
            inside = [winreg.EnumKey(h, i) for i in range(winreg.QueryInfoKey(h)[0])]
        for x in inside:
            drop(f"{where}\\{x}")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, where)
    except OSError:
        pass


def refused(*paths):
    """What it says when it does not delete. None: it did, or something of these is gone."""
    try:
        system.recycle(*paths)
    except Trouble as e:
        return str(e) if all(map(os.path.exists, paths)) else None


def pretended():
    class Never:                    # Windows is not asked at all
        def __getattr__(self, name): raise AssertionError(f"Windows was asked: {name}")
    drive, shell = os.path.splitdrive(AT)[0], system.shell
    drop(TEST); system.BIN, system.BIN_POLICY, system.shell = TEST, TEST + "\\Policy", Never()
    try:
        one, two = file("one.txt"), file("two.txt"); big, small = file("big.bin", 1_500_000), [file(f"some/{i}.bin", 600_000) for i in range(2)]
        check("nothing is set: it goes in", system.past_bin([one]) == "")
        put(key(drive), NukeOnDelete=0, MaxCapacity=1); check("on, and it fits", system.past_bin([one, two]) == "")
        said = refused(big); check("too big for it: refused, and it says how much fits", said and "only takes 1" in said and "I left it" in said, said)
        said = refused(str(AT / "some")); check("  a folder that is too big altogether", said and "only takes" in said and os.path.exists(small[0]), said)
        link = AT / "small" / "over there"; link.parent.mkdir(exist_ok=True); subprocess.run(["cmd", "/c", "mklink", "/j", str(link), str(AT / "some")], check=True, stdout=subprocess.DEVNULL)
        check("  a small folder with a link to it: only the link goes", system.past_bin([str(link.parent)]) == "" and system.past_bin([str(link)]) == "", system.past_bin([str(link.parent)])); os.rmdir(link)
        said = refused(*small); check("  two that are too big together", said and "I left them" in said, said)
        put(key(drive), NukeOnDelete=1, MaxCapacity=1000); said = refused(one, two); check("switched off for this drive: refused, and it says where to switch it on", said and "switched off for " + drive.upper() in said and "Properties" in said, said)
        put(key(drive), NukeOnDelete=0); put(TEST + "\\Policy", NoRecycleFiles=1); said = refused(one); check("switched off for the whole PC", said and "on this PC" in said, said)
    finally:
        system.BIN, system.BIN_POLICY, system.shell = REAL, REAL.replace("Explorer\\BitBucket", "Policies\\Explorer"), shell; drop(TEST)


def names():
    at = "Z:" + "\\papers\\"
    check("a short name after its file has gone", all(system.short_for(at + a, at + b) == ok for a, b, ok in (("QUARTE~1.TXT", "Quarterly report.txt", True), ("QUARTE~1.TXT", "one.txt", False), ("quarterly report.txt", "quarterly report 2.txt", False), ("MY9B1C~1.DOC", "My long letter.docx", True))) and not system.short_for("Z:" + "\\other\\QUARTE~1.TXT", at + "Quarterly report.txt"))
    check("a drive that is not there", system.really_at(none := "Q:" + "\\no\\such.txt") == none, system.really_at(none))
    at = AT / "a folder with a long name"; f = file("a letter to my landlord.txt", at=at); buf = system.c.create_unicode_buffer(500)
    if not k.GetShortPathNameW(f, buf, 500) or "~" not in buf.value:
        return print("    this drive has no short names, so that was not tried")
    short = buf.value; check("LANDLO~1.TXT is the letter to the landlord", system.really_at(short) == f, (short, system.really_at(short)))
    folder = os.path.dirname(short); os.remove(f); check("  also after it has gone", system.really_at(folder + "\\gone.txt") == str(at / "gone.txt"), system.really_at(folder + "\\gone.txt"))


def really():
    """The Recycle Bin of a machine that nobody uses, switched off and on."""
    def way(what, path):
        """in: it is in the bin, and comes back. left: refused, and still there. GONE: the one that must not be"""
        notes = {}
        try:
            system.recycle(path, notes=notes); note = system.binned(path, notes[path])
            return "in" if note and system.unbin(path, note) and os.path.exists(path) else "GONE"
        except Trouble as e:
            return "left" if os.path.exists(path) else f"GONE: {e}"
    NAME = "\\TerpPilot bin test"
    for drive in ("C:", "D:"):
        at = Path(drive + NAME); one, big, was = file("one.txt", at=at), file("big.bin", 3_000_000, at), key(drive)
        got = way("on", one); check(f"{drive} in, and back again", got == "in", got)
        buf = system.c.create_unicode_buffer(500); k.GetShortPathNameW(one, buf, 500); got = way("short", buf.value); check(f"{drive} said with the short name {buf.value}", got == "in", got)
        long = file("Quarterly report.txt", at=at); k.GetShortPathNameW(long, buf, 500); got = way("short itself", buf.value); check(f"{drive}   and {os.path.basename(buf.value)} comes back with its whole name", got == "in" and "Quarterly report.txt" in os.listdir(at), (got, os.listdir(at)))
        put(was, NukeOnDelete=1, MaxCapacity=1000); got = way("off", one); check(f"{drive} switched off: left where it is", got == "left", got)
        put(was, NukeOnDelete=0, MaxCapacity=2); got = way("small", big); check(f"{drive} too big: left where it is", got == "left", got); got = way("fits", one); check(f"{drive}   and what fits still goes in", got == "in", got)
        put(was, NukeOnDelete=0, MaxCapacity=1000)
    there = "D:" + NAME; subprocess.run(["subst", "X:", there], check=True)
    try: got = way("subst", "X:" + "\\one.txt"); check("a letter that is only a folder: in, and back", got == "in", got)
    finally: subprocess.run(["subst", "X:", "/d"])
    file("one.txt", at=Path(there)); link = "C:" + NAME + "\\over there"; subprocess.run(f'mklink /j "{link}" "{there}"', shell=True, check=True, stdout=subprocess.DEVNULL)
    try:
        got = way("linked", link + "\\one.txt"); check("a folder that is really on the other drive: in, and back", got == "in", got)
        put(key("D:"), NukeOnDelete=1); got = way("linked, off there", link + "\\one.txt"); check("  the bin of that drive switched off: left where it is", got == "left", got)
        put(key("D:"), NukeOnDelete=0); put(key("C:"), NukeOnDelete=1); got = way("linked, off here", link + "\\one.txt"); check("  the one of this drive switched off: that does not matter", got == "in", got)
    finally:
        put(key("D:"), NukeOnDelete=0); put(key("C:"), NukeOnDelete=0)
    got = way("the link itself", link); check("  and the link itself: only the link goes", got == "in" and os.path.exists(there + "\\one.txt"), got); os.path.lexists(link) and os.rmdir(link)


shutil.rmtree(AT, True); AT.mkdir(parents=True); start = time.time()
pretended(); names()
if os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted":
    really()
shutil.rmtree(AT, True)
print("all good" if not bad else f"{len(bad)} bad", f"after {time.time() - start:.1f} s"); sys.exit(bool(bad))
