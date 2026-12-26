"""Starting TerpPilot when the user signs in: the entry of the menu once more, in ~/.config/autostart. Every desktop here knows that folder; Sway and Hyprland do not, see hint()."""
from __future__ import annotations

import json
import os
import re
import shlex
from pathlib import Path

from .core import Trouble

NAME = "org.onlyterp.TerpPilot.desktop"
PACKAGED = Path("/usr/share/applications")            # where a .deb or .rpm puts it, for everybody


def _at(var: str, or_: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / or_)


def menu() -> Path:
    own, all_ = _at("XDG_DATA_HOME", ".local/share") / "applications" / NAME, PACKAGED / NAME
    return all_ if all_.is_file() and not own.exists() else own


def file() -> Path:
    return _at("XDG_CONFIG_HOME", ".config") / "autostart" / NAME


def is_on() -> bool:
    try:
        return "X-TerpPilot=yes" in file().read_text("utf-8")
    except OSError:
        return False


def set_on(on: bool) -> None:
    """Raises Trouble if it did not take."""
    at = file()
    try:
        if not on:
            if is_on():                                 # never one that somebody else wrote
                at.unlink()
            return
        if at.exists() and not is_on():
            raise Trouble(f"{at} is there and is not TerpPilot's")
        text = menu().read_text("utf-8")
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text(re.sub(r"(?m)^(Exec=.*?)(?: --quiet)?$", r"\1 --quiet", text), "utf-8")
        at.chmod(0o644)
    except FileNotFoundError:
        raise Trouble("TerpPilot is not in the menu yet. Run ./install.sh --keep in its folder linux/") from None
    except OSError as e:
        raise Trouble(f"that could not be saved: {e.strerror or e}") from None


def hypr_config(part: str) -> Path:
    """Where to put one line by hand, including Omarchy's split Lua files."""
    hypr = _at("XDG_CONFIG_HOME", ".config") / "hypr"
    if (hypr / "hyprland.lua").is_file():
        return hypr / part if (hypr / part).is_file() else hypr / "hyprland.lua"
    return hypr / "hyprland.conf"


def hypr_command(target: Path, action: str, launcher: str = "") -> str | None:
    """A shell command, additionally quoted as a string when embedded in Lua."""
    if not launcher:
        # Both install.sh and the distro packages keep the launcher beside
        # terp/. The compositor's PATH may find a different copy, or none.
        own = Path(__file__).resolve().parent.parent / "terppilot"
        if own.is_symlink() or not own.is_file() or not os.access(own, os.X_OK):
            return None
        launcher = str(own)
    if not launcher.isprintable():
        return None
    command = shlex.join([launcher, action])
    if target.suffix == ".lua":
        return json.dumps(command, ensure_ascii=False)
    # Hyprlang interprets variables and comments before the shell sees quotes.
    return None if any(c in launcher for c in "$#,\\") else command


def hypr_manual(target: Path, action: str) -> str:
    return (f"I couldn't safely generate a command for {target}. "
            "Locate this installation's terppilot launcher and use its absolute path "
            f"with {action}. If the path contains special characters, use a symlink with a simple name.")


def hint() -> str:
    """For desktops that start nothing from that folder."""
    if os.environ.get("SWAYSOCK"):
        return "Sway starts nothing by itself. Add this line to ~/.config/sway/config: exec terppilot --quiet"
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        target = hypr_config("autostart.lua")
        command = hypr_command(target, "--quiet")
        if not command:
            return hypr_manual(target, "--quiet")
        line = f'hl.on("hyprland.start", function() hl.exec_cmd({command}) end)' if target.suffix == ".lua" else f"exec-once = {command}"
        return f"To start TerpPilot at login, add this line to {target}: {line}"
    return ""
