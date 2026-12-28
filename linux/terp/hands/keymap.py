"""Where the letters are on the keyboard that is in use now, through libxkbcommon and ctypes.

    k = Keymap.now()                    the keyboard of this desktop. Raises Trouble without libxkbcommon
    k = Keymap(text) / Keymap.named("de", "nodeadkeys")
    k.find(0xe4)  -> (evdev code, (evdev codes of the modifiers it needs)) or None
    k.typed("ê")  -> the same for a character, as one or more presses: a dead key and its letter. [] when this keyboard cannot type it
    k.code("a")   -> the key for "ctrl+a", also on a keyboard of another script
"""
from __future__ import annotations

import array
import ctypes as C
import mmap
import os
import re
import socket
import struct
import subprocess
import time
import unicodedata

from ..core import Rect, Trouble, quote
from . import combo

_DEAD = {0x300: 0xfe50, 0x301: 0xfe51, 0x302: 0xfe52, 0x303: 0xfe53, 0x304: 0xfe54, 0x306: 0xfe55, 0x307: 0xfe56, 0x308: 0xfe57, 0x30a: 0xfe58, 0x30b: 0xfe59, 0x30c: 0xfe5a, 0x327: 0xfe5b, 0x328: 0xfe5c}
_ALONE = {"^": 0xfe52, "`": 0xfe50, "~": 0xfe53, "´": 0xfe51, "¨": 0xfe57}           # the dead key and then space
_SHIFTS = {0xffe1: "shift", 0xffe2: "shift", 0xfe03: "altgr", 0xfe11: "level5"}


class _Names(C.Structure):
    _fields_ = [(n, C.c_char_p) for n in ("rules", "model", "layout", "variant", "options")]


_lib = None


def lib():
    global _lib
    if _lib is None:
        try:
            l = C.CDLL("libxkbcommon.so.0")
        except OSError:
            raise Trouble("typing needs libxkbcommon, which is not installed") from None
        p, u, i = C.c_void_p, C.c_uint32, C.c_int
        for name, gives, takes in (("xkb_context_new", p, [i]), ("xkb_keymap_new_from_names", p, [p, C.POINTER(_Names), i]), ("xkb_keymap_new_from_string", p, [p, C.c_char_p, i, i]), ("xkb_keymap_unref", None, [p]), ("xkb_context_unref", None, [p]),
                                   ("xkb_keymap_min_keycode", u, [p]), ("xkb_keymap_max_keycode", u, [p]), ("xkb_keymap_num_layouts", u, [p]), ("xkb_keymap_num_layouts_for_key", u, [p, u]), ("xkb_keymap_num_levels_for_key", u, [p, u, u]),
                                   ("xkb_keymap_key_get_syms_by_level", i, [p, u, u, u, C.POINTER(C.POINTER(u))]), ("xkb_state_new", p, [p]), ("xkb_state_unref", None, [p]), ("xkb_state_update_key", i, [p, u, i]), ("xkb_state_update_mask", i, [p, u, u, u, u, u, u]),
                                   ("xkb_state_key_get_one_sym", u, [p, u]), ("xkb_keymap_layout_get_name", C.c_char_p, [p, u]), ("xkb_keymap_get_as_string", p, [p, i])):
            f = getattr(l, name)
            f.restype, f.argtypes = gives, takes
        _lib = l
    return _lib


class Keymap:
    def __init__(self, text: str | bytes = "", names: tuple[str, str, str, str] | None = None, group: int = 0):
        """`text`: a whole xkb keymap. `names`: layout, variant, model, options. `group`: which of its layouts is on now."""
        l = lib()
        cx = l.xkb_context_new(1 << 2)                      # no environment: only what is given here counts
        if text:
            map_ = l.xkb_keymap_new_from_string(cx, text if isinstance(text, bytes) else text.encode(), 1, 0)
        else:
            layout, variant, model, options = (*(names or ("us",)), "", "", "", "")[:4]
            map_ = l.xkb_keymap_new_from_names(cx, C.byref(_Names(b"evdev", (model or "pc105").encode(), layout.encode(), variant.encode(), options.encode())), 0)
        l.xkb_context_unref(cx)
        if not map_:
            raise Trouble("the keyboard layout could not be read")
        self._map, self.groups = map_, l.xkb_keymap_num_layouts(map_)
        self.names = [(l.xkb_keymap_layout_get_name(map_, g) or b"").decode("utf-8", "replace") for g in range(self.groups)]
        self._made: dict[int, tuple[dict, dict]] = {}
        self.group = 0
        self.sure = True                    # False: the user has several layouts, and nobody says which one is on. Then text is better pasted
        self._own = self.groups             # how many of them the user chose
        self._looked: float | None = None   # when it was looked which one is on. None: nobody has to look
        self.use(group)

    def __del__(self):
        if getattr(self, "_map", None):
            _lib.xkb_keymap_unref(self._map)
            self._map = None

    @classmethod
    def named(cls, layout: str, variant: str = "", model: str = "", options: str = "", group: int = 0) -> "Keymap":
        return cls(names=(layout, variant, model, options), group=group)

    @classmethod
    def now(cls) -> "Keymap":
        """The one that is in use: as the Wayland desktop tells it, else as the settings say."""
        layout, variant, model, options = _settings()
        text = ask_wayland()[0]
        k = cls(text) if text else cls(names=(layout, variant, model, options))
        return k.watch(layout.count(",") + 1)

    def watch(self, count: int | None = None) -> "Keymap":
        """From here on look() asks the desktop which layout is on. `count`: how many the user has. The keymap may hold one more that nobody chose."""
        self._own = min(self.groups, count or _settings()[0].count(",") + 1)
        if self._own > 1:
            self._looked = -99
            self.look()
        return self

    def look(self) -> None:
        """Before typing: has the user switched the layout?"""
        if self._looked is None or time.monotonic() - self._looked < 1.5:
            return
        self._looked = time.monotonic()
        group = _active()
        self.sure = group is not None
        self.use(group or 0)

    def use(self, group: int) -> None:
        self.group = group if 0 <= group < max(1, self.groups) else 0
        if self.group not in self._made:
            self._made[self.group] = self._read(self.group)
        self._at, self.mods = self._made[self.group]

    def _read(self, group: int) -> tuple[dict, dict]:
        l, m = _lib, self._map
        plain: list[tuple[int, int, int]] = []              # level, keycode, keysym
        shifts: dict[str, int] = {}
        low, high = l.xkb_keymap_min_keycode(m), min(l.xkb_keymap_max_keycode(m), 255 + 8)
        got = C.POINTER(C.c_uint32)()
        for key in range(max(9, low), high + 1):
            n = l.xkb_keymap_num_layouts_for_key(m, key)
            if not n:
                continue
            g = group if group < n else group % n
            for level in range(l.xkb_keymap_num_levels_for_key(m, key, g)):
                if l.xkb_keymap_key_get_syms_by_level(m, key, g, level, C.byref(got)) != 1:
                    continue
                sym = got[0]
                if level == 0 and sym in _SHIFTS and (_SHIFTS[sym] not in shifts or key == 108):      # the real AltGr rather than the one that no keyboard has
                    shifts[_SHIFTS[sym]] = key
                plain.append((level, key, sym))
        at: dict[int, tuple[int, tuple[int, ...]]] = {}
        # Which modifiers a level takes is tried out, not worked out: a layout may do that as it likes.
        ways = [w for w in ((), ("shift",), ("altgr",), ("altgr", "shift"), ("level5",), ("level5", "shift")) if all(x in shifts for x in w)]
        wanted = {key for _, key, _ in plain}
        for way in ways:
            s = l.xkb_state_new(m)
            l.xkb_state_update_mask(s, 0, 0, 0, 0, 0, group)
            for x in way:
                l.xkb_state_update_key(s, shifts[x], 1)
            for key in sorted(wanted):
                sym = l.xkb_state_key_get_one_sym(s, key)
                if sym and sym not in at and not (0xffaa <= sym <= 0xffb9 and way):
                    at[sym] = (key - 8, tuple(shifts[x] - 8 for x in way))
            l.xkb_state_unref(s)
        return at, {n: k - 8 for n, k in shifts.items()}

    def find(self, sym: int) -> tuple[int, tuple[int, ...]] | None:
        if hit := self._at.get(sym):
            return hit
        if sym >= 0x01000100:                               # some layouts have the character, some the older number
            return self._at.get(combo.keysym_of_char(chr(sym & 0xffffff))) if sym & 0xffffff <= 0x10ffff else None
        return None

    def typed(self, ch: str) -> list[tuple[int, tuple[int, ...]]]:
        if hit := self.find(combo.keysym_of_char(ch)) or self.find(0x01000000 | ord(ch)):
            return [hit]
        apart = unicodedata.normalize("NFD", ch)
        parts = (_DEAD.get(ord(apart[1])), combo.keysym_of_char(apart[0])) if len(apart) == 2 else (_ALONE[ch], 0x20) if ch in _ALONE else ()
        both = [self.find(s) if s else None for s in parts]
        return both if both and all(both) else []

    def code(self, name: str) -> int:
        """The evdev code of a key in a combo. On a Russian keyboard "c" is where the American one has it, as apps expect."""
        if name in combo.MODS:
            return self.mods.get(name) or combo.keycode(name)
        if name in combo.KEYS:
            return combo.keycode(name)
        sym = combo.keysym(name)
        if self.sure and (hit := self.find(sym)):
            return hit[0]
        places = []
        for g in range(self.groups):                        # another of the user's layouts has it
            if g not in self._made:
                self._made[g] = self._read(g)
            if (g < self._own or not places) and (hit := self._made[g][0].get(sym)):
                places.append(hit[0])
        if not self.sure and len(set(places)) > 1:          # Ctrl+A on an American keyboard is Ctrl+Q on a French one
            raise Trouble(f"I can't tell which keyboard layout is on, and {quote(name)} has another place on each. Switch the layout once, or keep only one")
        return places[0] if places else combo.keycode(name)

    def needs(self, name: str) -> tuple[int, ...]:
        """The modifiers a key takes by itself: shift for "?" on a US keyboard."""
        if len(name) != 1:
            return ()
        hit = self.find(combo.keysym(name))
        return hit[1] if hit else (combo.keycode("shift"),) if combo.shifted(name) else ()


# ---- which keyboard is it? ----

def _run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=2, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _pairs(key: str) -> list[str]:
    return [v for k, v in re.findall(r"\('(\w+)', '([^']+)'\)", _run("gsettings", "get", "org.gnome.desktop.input-sources", key)) if k == "xkb"]


def _like_gnome() -> bool:
    return any(d in os.environ.get("XDG_CURRENT_DESKTOP", "").lower() for d in ("gnome", "unity", "cinnamon", "budgie", "pantheon"))


def _active() -> int | None:
    """Which of the user's layouts is on, or None when the desktop does not say."""
    if _like_gnome():
        all_ = _pairs("sources")            # the one that was used last comes first in the other list. GNOME only keeps that list while IBus runs
        if now := [all_.index(v) for v in _pairs("mru-sources")[:1] if v in all_]:
            return now[0]
        try:                                # IBus runs and nothing was ever switched: the first
            from .portal import Bus
            return 0 if Bus.get().call("org.freedesktop.DBus", "NameHasOwner", "(s)", ("org.freedesktop.IBus",), timeout=1, path="/org/freedesktop/DBus", name="org.freedesktop.DBus")[0] else None
        except Trouble:
            return None
    if "kde" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
        try:
            from .portal import Bus
            return int(Bus.get().call("org.kde.KeyboardLayouts", "getLayout", "()", (), timeout=1, path="/Layouts", name="org.kde.keyboard")[0])
        except (Trouble, ValueError, TypeError):
            return None
    return None


def _settings() -> tuple[str, str, str, str]:
    """layout, variant, model and options, from wherever this desktop keeps it."""
    if _like_gnome() and (all_ := _pairs("sources")):
        split = [(v.split("+") + [""])[:2] for v in all_]
        return ",".join(a for a, _ in split), ",".join(b for _, b in split), "", ""
    if "kde" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
        try:
            text = open(os.path.expanduser(os.path.join(os.environ.get("XDG_CONFIG_HOME") or "~/.config", "kxkbrc")), encoding="utf-8", errors="replace").read()
            f = {k: v.strip() for k, v in re.findall(r"^(\w+)=(.*)$", text, re.M)}
            if f.get("LayoutList") and f.get("Use", "true") == "true":
                return f["LayoutList"], f.get("VariantList", ""), f.get("Model", ""), f.get("Options", "")
        except OSError:
            pass
    e = os.environ
    if e.get("XKB_DEFAULT_LAYOUT"):
        return e["XKB_DEFAULT_LAYOUT"], e.get("XKB_DEFAULT_VARIANT", ""), e.get("XKB_DEFAULT_MODEL", ""), e.get("XKB_DEFAULT_OPTIONS", "")
    if e.get("DISPLAY") and not e.get("WAYLAND_DISPLAY"):
        f = dict(re.findall(r"^(\w+):\s*(\S+)", _run("setxkbmap", "-query"), re.M))
        if f.get("layout"):
            return f["layout"], f.get("variant", ""), f.get("model", ""), f.get("options", "")
    for path, pattern in (("/etc/X11/xorg.conf.d/00-keyboard.conf", r'Option\s+"Xkb(\w+)"\s+"([^"]*)"'), ("/etc/default/keyboard", r'^XKB(\w+)="?([^"\n]*)"?'), ("/etc/vconsole.conf", r'^XKB(\w+)="?([^"\n]*)"?')):
        try:
            f = {k.lower(): v for k, v in re.findall(pattern, open(path, encoding="utf-8", errors="replace").read(), re.M)}
        except OSError:
            continue
        if f.get("layout"):
            return f["layout"], f.get("variant", ""), f.get("model", ""), f.get("options", "")
    return "us", "", "", ""


def ask_wayland(timeout: float = 1.0) -> tuple[bytes, list[tuple[Rect, float]]]:
    """The keymap of the first seat, and the screens with their places and scales in the desktop's own units. Opens nothing on the screen. (b"", []) without Wayland."""
    name = os.environ.get("WAYLAND_DISPLAY")
    if not name:
        return b"", []
    at = name if name.startswith("/") else os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), name)
    fds: list[int] = []
    text, buf, end = b"", b"", time.monotonic() + timeout
    outs: dict[int, dict] = {}
    kinds = {1: "display", 2: "registry", 3: "sync"}
    last = [3]

    def send(obj: int, op: int, *args) -> None:
        body = b""
        for a in args:
            if isinstance(a, str):
                raw = a.encode() + b"\0"
                body += struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)
            else:
                body += struct.pack("=I", a)
        s.sendall(struct.pack("=II", obj, (len(body) + 8) << 16 | op) + body)

    def new(kind: str) -> int:
        last[0] += 1
        kinds[last[0]] = kind
        return last[0]

    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.settimeout(timeout)
        s.connect(at)
        send(1, 1, 2)                   # get_registry
        send(1, 0, 3)                   # sync
        seen: list[tuple[int, str, int]] = []
        rounds = 0
        while rounds < 3:
            s.settimeout(max(.01, end - time.monotonic()))
            data, more, _, _ = s.recvmsg(65536, socket.CMSG_SPACE(28 * 4))
            if not data:
                break
            for level, kind, raw in more:
                if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                    got = array.array("i")
                    got.frombytes(raw[:len(raw) - len(raw) % 4])
                    fds += got
            buf += data
            while len(buf) >= 8:
                obj, word = struct.unpack_from("=II", buf)
                size, op = word >> 16, word & 0xffff
                if size < 8:
                    return b"", []
                if len(buf) < size:
                    break
                body, buf = buf[8:size], buf[size:]
                kind = kinds.get(obj)
                if kind == "display" and op == 0:
                    return b"", []
                if kind == "registry" and op == 0:
                    n, long = struct.unpack_from("=II", body)
                    seen.append((n, body[8:8 + long - 1].decode(), struct.unpack_from("=I", body, 8 + long + (-long % 4))[0]))
                elif kind == "keyboard" and op == 0 and fds:
                    size = struct.unpack_from("=I", body, 4)[0]
                    if struct.unpack_from("=I", body)[0] == 1 and 0 < size < 1 << 22:
                        with mmap.mmap(fds[0], size, mmap.MAP_PRIVATE, mmap.PROT_READ) as m:
                            text = m[:].rstrip(b"\0")
                elif kind == "seat" and op == 0 and struct.unpack_from("=I", body)[0] & 2 and "keyboard" not in kinds.values():      # to ask without one is an error
                    send(obj, 1, new("keyboard"))
                elif kind == "output":
                    o = outs[obj]
                    if op == 0:
                        o["at"] = struct.unpack_from("=ii", body)
                    elif op == 1 and struct.unpack_from("=I", body)[0] & 1:
                        o["real"] = struct.unpack_from("=ii", body, 4)
                    elif op == 3:
                        o["scale"] = struct.unpack_from("=i", body)[0]
                elif isinstance(kind, tuple):
                    if op in (0, 1):
                        outs[kind[1]]["at" if op == 0 else "size"] = struct.unpack_from("=ii", body)
                elif obj == 3 or kind == "sync":
                    rounds += 1
                    if rounds == 1:
                        for n, what, v in seen:
                            if what == "wl_seat" and "seat" not in kinds.values():
                                send(2, 0, n, what, 1, new("seat"))
                            elif what == "wl_output":
                                send(2, 0, n, what, min(v, 2), out := new("output"))
                                outs[out] = {}
                        for n, what, v in seen:
                            if what == "zxdg_output_manager_v1":
                                send(2, 0, n, what, 1, manager := new("manager"))
                                for out in outs:
                                    send(manager, 1, new(("xdg", out)), out)
                    if rounds < 3:
                        send(1, 0, new("sync"))
    except (OSError, ValueError, struct.error, UnicodeDecodeError):
        pass
    finally:
        s.close()
        for f in fds:
            os.close(f)
    screens = []
    for o in outs.values():
        real, size = o.get("real"), o.get("size")
        if size or real:
            w, h = size or (real[0] // o.get("scale", 1), real[1] // o.get("scale", 1))
            screens.append((Rect(*o.get("at", (0, 0)), w, h), real[0] / w if real and size and (real[0] > real[1]) == (w > h) else float(o.get("scale", 1))))
    return text, screens
