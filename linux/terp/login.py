"""Starting TerpPilot when the user signs in: the entry of the menu once more, in ~/.config/autostart. Every desktop here knows that folder; Sway and Hyprland do not, see hint()."""
from __future__ import annotations

import ctypes
import errno
import json
import os
import re
import shlex
import stat
import sys
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from .core import Trouble

NAME = "org.onlyterp.TerpPilot.desktop"
PACKAGED = Path("/usr/share/applications")            # where a .deb or .rpm puts it, for everybody
_DIR_FD = os.open in os.supports_dir_fd


def _at(var: str, or_: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / or_)


def menu() -> Path:
    own, all_ = _at("XDG_DATA_HOME", ".local/share") / "applications" / NAME, PACKAGED / NAME
    # Even a dangling local override takes precedence over the package.
    with _pin(own) as local:
        if local and local.info() is not None:
            return own
    with _pin(all_, packaged=True) as system:
        return all_ if system and system.info() is not None else own


def file() -> Path:
    return _at("XDG_CONFIG_HOME", ".config") / "autostart" / NAME


@dataclass
class _Location:
    path: Path
    fd: int | None
    link: os.stat_result
    folder: os.stat_result
    allow_backup: bool

    @property
    def name(self):
        return self.path.name if self.fd is not None else self.path

    def check(self) -> None:
        """A directory link may point into dotfiles, but cannot change mid-operation."""
        link = self.path.parent.lstat()
        folder = self.path.parent.stat()
        if (not os.path.samestat(self.link, link) or not os.path.samestat(self.folder, folder)
                or (stat.S_ISLNK(link.st_mode) and self.link.st_ctime_ns != link.st_ctime_ns)
                or link.st_uid != self.folder.st_uid or folder.st_uid != self.folder.st_uid
                or (os.name == "posix" and folder.st_mode & stat.S_IWOTH)):
            raise Trouble(f"{self.path.parent} changed or is not safe to use")

    def info(self) -> os.stat_result | None:
        self.check()
        try:
            return os.stat(self.name, dir_fd=self.fd, follow_symlinks=False)
        except FileNotFoundError:
            return None

    def regular(self, info: os.stat_result) -> bool:
        return (stat.S_ISREG(info.st_mode) and (info.st_nlink == 1 or self.allow_backup and info.st_nlink > 1)
                and info.st_uid == self.folder.st_uid and (os.name != "posix" or not info.st_mode & stat.S_IWOTH))

    def verify(self, before) -> None:
        now = self.info()
        if (not now or not self.regular(now) or not os.path.samestat(before, now)
                or before.st_nlink != now.st_nlink or before.st_ctime_ns != now.st_ctime_ns):
            raise Trouble(f"{self.path} changed and was left alone")


@contextmanager
def _pin(at: Path, *, packaged=False, allow_backup=False):
    """Bind all filename operations to one verified directory descriptor."""
    try:
        link = at.parent.lstat()
    except FileNotFoundError:
        yield None
        return
    folder = at.parent.stat()
    if hasattr(os, "geteuid") and folder.st_uid != os.geteuid() and not (packaged and folder.st_uid == 0):
        raise Trouble(f"{at.parent} belongs to another user")
    fd = None
    if _DIR_FD:
        fd = os.open(at.parent.resolve(strict=True), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    elif stat.S_ISLNK(link.st_mode):
        raise Trouble(f"Cannot safely use the link at {at.parent}")
    try:
        if fd is not None and not os.path.samestat(folder, os.fstat(fd)):
            raise Trouble(f"{at.parent} changed and was left alone")
        pinned = _Location(at, fd, link, folder, allow_backup)
        pinned.check()
        yield pinned
    finally:
        if fd is not None:
            os.close(fd)


def _open_entry(at: _Location, flags: int) -> int:
    at.check()
    if at.fd is not None:
        flags |= os.O_NOFOLLOW | os.O_NONBLOCK
    return os.open(at.name, flags, 0o644, dir_fd=at.fd)


def _entry(at: _Location | None) -> tuple[os.stat_result, str] | None:
    """Only a regular, enabled desktop entry with the installer's exact mark."""
    if not at or not (info := at.info()) or not at.regular(info):
        return None
    try:
        with os.fdopen(_open_entry(at, os.O_RDONLY), encoding="utf-8") as entry:
            opened = os.fstat(entry.fileno())
            if not at.regular(opened) or not os.path.samestat(info, opened):
                return None
            text = entry.read()
            at.verify(info)
    except (FileNotFoundError, UnicodeError):
        return None
    lines = text.split("\n")
    if ("X-TerpPilot=yes" not in lines or "Hidden=true" in lines or "X-GNOME-Autostart-enabled=false" in lines
            or not re.search(r"(?m)^Exec=\S", text)):
        return None
    return info, text


def is_on() -> bool:
    try:
        with _pin(file(), allow_backup=True) as dest:
            return _entry(dest) is not None
    except (OSError, Trouble):
        return False


def _publish(dest: _Location, text: str, origin: _Location, source: os.stat_result) -> None:
    """Prepare a complete entry, then publish it only if the name is still free."""
    pending = replace(dest, path=dest.path.with_name(".terppilot-" + os.urandom(12).hex()))
    fd = _open_entry(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    created = os.fstat(fd)
    moved = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            pending.verify(created)
            out.write(text)
            out.flush()
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o644)   # install.sh uses umask 077
            ready = os.fstat(fd)
        origin.verify(source)
        pending.verify(ready)
        try:
            os.link(pending.name, dest.name, src_dir_fd=dest.fd, dst_dir_fd=dest.fd, follow_symlinks=False)
        except OSError as exc:
            # Linux can report EPERM for a filesystem without hard links (e.g. VFAT).
            if sys.platform != "linux" or dest.fd is None or exc.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS):
                raise
            try:
                rename = ctypes.CDLL(None, use_errno=True).renameat2
            except AttributeError:
                raise OSError(errno.ENOSYS, "renameat2 is unavailable") from None
            rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
            rename.restype = ctypes.c_int
            origin.verify(source)
            pending.verify(ready)
            if rename(dest.fd, os.fsencode(pending.name), dest.fd, os.fsencode(dest.name), 1):  # RENAME_NOREPLACE
                error = ctypes.get_errno()
                raise OSError(error, os.strerror(error))
            moved = True
    finally:
        # The directory link might have moved. Clean only the exact file
        # created in the pinned directory, never a replacement at its name.
        if not moved:
            try:
                now = os.stat(pending.name, dir_fd=dest.fd, follow_symlinks=False)
                if os.path.samestat(created, now):
                    os.unlink(pending.name, dir_fd=dest.fd)
            except FileNotFoundError:
                pass


def set_on(on: bool) -> None:
    """Raises Trouble if it did not take."""
    at = file()
    try:
        with ExitStack() as stack:
            # Backups do not prevent launch. Only reading or unlinking this
            # one name is safe when another name refers to the same inode.
            dest = stack.enter_context(_pin(at, allow_backup=not on))
            old = _entry(dest)
            if not on:
                if old:
                    dest.verify(old[0])
                    os.unlink(dest.name, dir_fd=dest.fd)
                return
            path = menu()
            origin = stack.enter_context(_pin(path, packaged=path.parent == PACKAGED))
            source = _entry(origin)
            if not source:
                raise Trouble("TerpPilot is not in the menu yet. Run ./install.sh --keep in its folder linux/")
            if dest is None:
                at.parent.mkdir(parents=True)
                dest = stack.enter_context(_pin(at))
            if dest is None or (not old and dest.info() is not None):
                raise Trouble(f"{at} is there and is not an enabled TerpPilot entry")
            text = re.sub(r"(?m)^(Exec=.*?)(?: --quiet)?$", r"\1 --quiet", source[1])
            origin.verify(source[0])
            if not old:
                return _publish(dest, text, origin, source[0])
            # Never truncate on open. Check both the opened entry and its name.
            out = stack.enter_context(os.fdopen(_open_entry(dest, os.O_RDWR), "r+", encoding="utf-8"))
            opened = os.fstat(out.fileno())
            if not dest.regular(opened) or not os.path.samestat(opened, old[0]) or out.read() != old[1]:
                raise Trouble(f"{at} changed and was left alone")
            out.seek(0)
            origin.verify(source[0])
            dest.verify(old[0])
            out.write(text)
            out.truncate()
    except UnicodeError:
        raise Trouble(f"{at} changed and was left alone") from None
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
