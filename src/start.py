"""Starts TerpPilot. It has no console, so what goes wrong before the app itself is up has to be said in a box."""
import ctypes
import os
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPAIRED = os.environ.pop("TERPPILOT_REPAIRED", "")         # start.cmd says so. What is started from here does not need to know


def box(text, sign, ask=0):
    """Without a sound for somebody who has switched to silent, see silent.py. That file may be the broken one, so this looks by itself. The question mark is the sign Windows has no sound for."""
    try:
        sign = 0x20 if '"silent": true' in (Path(os.environ.get("TERPPILOT_DATA") or HERE.parent / "data") / "settings.json").read_text("utf-8-sig") else sign
    except (OSError, ValueError):
        pass
    return ctypes.windll.user32.MessageBoxW(None, text, "TerpPilot", sign | ask)


def sorry(text, repair=True, torn=False):
    """Says why it did not start, and repairs it right there if he says yes: in a window of its own, where he sees what is done and is asked before anything new comes.
    torn: an update broke off, so some files are of one version and some of another. install.cmd only brings the parts around them; update.cmd brings the files. get.ps1 leaves "half" while it copies them."""
    how = [r".\start.cmd", "-Repair"]
    if repair and (torn or (HERE.parent / ".update/half").exists()):
        text += f"\n\nAn update of TerpPilot broke off half way. Finish it now? That runs update.cmd in {HERE.parent}. It needs the internet and keeps your settings."
        how = [r".\update.cmd"]
    elif repair and REPAIRED:                     # just now. The same once more would bring him here again
        text, repair = text + f"\n\nThe repair did not help. To see what is wrong and what to do, open a terminal in {HERE.parent} and run: .venv\\Scripts\\python src\\doctor.py", False
    elif repair:
        text += f"\n\nRepair it now? That runs install.cmd in {HERE.parent}. It puts back what is missing, keeps your settings and starts TerpPilot again."
    if box(text, 0x10, 4 if repair else 0) == 6 and repair:
        # by its bare name: a folder can have an & or a % in its own, and cmd reads those its own way
        subprocess.Popen([os.environ.get("COMSPEC") or "cmd.exe", "/d", "/c", *how], cwd=HERE.parent, creationflags=0x10)
        os._exit(1)                             # at once: the repair does not begin while this one still runs


if __name__ == "__main__":
    for name in "PYTHONHOME", "PYTHONPATH":      # another Python's. The icon starts this one with -E, which makes it blind to them; the helpers it starts are not
        os.environ.pop(name, None)
    sys.modules["start"] = sys.modules[__name__]        # app.py takes sorry() from there, and it has to be this one, which knows about the repair
    os.chdir(HERE.parent)                       # as the icon does. start.cmd may be called from a folder full of downloads, and Python looks there first for claude, codex or winget
    plan = HERE.parent / ".update/plan.json"    # a new version was being put in place. If that was cut off, all files go back first, see swap.py
    # Even if both journals went missing, never run a mixed installation
    # while its only originals are still in the recovery folder.
    torn = any(plan.with_name(name).exists() for name in ("plan.json", "spare.json", "old"))
    half = plan.with_name("half")
    if half.exists() and not os.environ.get("TERPPILOT_TRYING"):       # mixed files may well start, and then go wrong somewhere else. If he says no, he can still work with it
        try:
            import _winapi
            _winapi.CloseHandle(_winapi.CreateFile(str(half), 0xC0000000, 7, 0, 3, 0, 0))         # get.ps1 holds it as long as it copies. With 7 it can delete it meanwhile, which open() would not let it
            sorry("Some files of TerpPilot are of one version and some of another.", torn=True)
        except PermissionError:
            box("TerpPilot is being updated this minute. Wait until that window says that it is done, and start TerpPilot then.", 0x40)
            sys.exit(1)
        except FileNotFoundError:               # done just now
            pass
    try:
        goes = not torn or runpy.run_path(str(plan.with_name("swap.py")))["settle"](plan.parent)
        torn = False
        if goes:
            runpy.run_path(str(HERE / "app.py"), run_name="__main__")
    except Exception as e:                      # a part is missing or broken. Later trouble the app shows by itself
        if os.environ.get("TERPPILOT_TRYING"):  # and a new version that does not start is taken back
            sys.exit(1)
        if type(e).__name__ == "Changed":
            box(f"TerpPilot could not undo an interrupted update because {e}. I left the file and the recovery copies in {plan.parent} alone. Back up your edits before repairing the installation.", 0x30)
            sys.exit(1)
        if type(e).__name__ == "Held":
            box(f"An update of TerpPilot was cut off, and {e}. Close that program, or restart the PC, and start TerpPilot again. Then all is as it was before the update.", 0x30)
            sys.exit(1)
        try:
            import stage                        # nothing but Python's own in it. It can be the very part that is missing
            ruled = stage.refusal(e)
        except Exception:
            ruled = ""
        if ruled:
            box(f"TerpPilot could not start. {ruled}", 0x10)
            sys.exit(1)
        sorry(f"TerpPilot could not start: {str(e)[:300]}", torn=torn)
