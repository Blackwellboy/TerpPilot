"""Shows a file at a line in VS Code or one of its kind. The file may have any name a stranger's repository gave it, so it never goes through a shell."""
import os
import re
import shutil
import subprocess
from pathlib import Path

from .places import CODES, program

HOMES = {"code": "Microsoft VS Code", "cursor": "cursor", "windsurf": "Windsurf", "vscodium": "VSCodium", "code - insiders": "Microsoft VS Code Insiders"}
SAFE = re.compile(r"[\w .:\\/@+~-]+")           # what is only itself to cmd.exe, whether it stands in quotes or not
which, start = shutil.which, subprocess.Popen


def shim(path):
    return path.casefold().endswith((".cmd", ".bat"))


def program_file(key, folder):
    """The editor on this PC, or nothing. code.cmd is only a little script, and Windows runs it with cmd.exe, which reads & and % in a file's name as orders.
    The program itself lies near it and takes the same words, so that is the one to start."""
    _, _, command, exe = CODES[key]
    path = which(command)
    if path and (not os.path.isabs(path) or Path(os.path.realpath(path)).is_relative_to(folder)):
        path = None                             # one that came with the project
    if path and shim(path):
        for up in list(Path(path).parents)[:5]:
            if (up / exe).is_file():
                return str(up / exe)
    for root in () if path else (os.environ.get("LOCALAPPDATA") and Path(os.environ["LOCALAPPDATA"]) / "Programs", os.environ.get("ProgramFiles")):
        if root and (Path(root) / HOMES[key] / exe).is_file():
            return str(Path(root) / HOMES[key] / exe)
    return path


def pick(window, open_now, folder):
    """The editor in front, else one that is open, else one that is there: (its name, its program), or nothing."""
    order = [k for k in (program(window), *open_now) if k in CODES]
    for key in dict.fromkeys([*order, *CODES]):
        if path := program_file(key, folder):
            return CODES[key][0], path
    return None


def show(path, file, line):
    """Asks the editor for it. Raises when the name of the file cannot be handed over safely."""
    where = f"{file}:{line}"
    if not os.path.isabs(file) or any(ord(c) < 32 for c in where) or ":" in os.path.splitdrive(str(file))[1]:
        raise ValueError("its name has a sign in it that I do not hand to a program")
    if shim(path) and not (SAFE.fullmatch(where) and SAFE.fullmatch(path)):
        raise ValueError("its name has a sign in it that I do not hand to a script")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "VSCODE_"))}          # ours is one of its kind as well, and they would listen to that
    extra = dict(creationflags=0x08000000 if shim(path) else 0x00000208) if os.name == "nt" else dict(start_new_session=True)
    return start([path, "--reuse-window", "--goto", where], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, cwd=str(Path(path).parent), **extra)
