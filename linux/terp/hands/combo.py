"""How keys are written, for everybody who presses them. Needs nothing but Python; with libxkbcommon there it knows more names.

    parse("Ctrl + Shift + S")   -> Combo(mods=("ctrl", "shift"), key="s")       mods in the order ctrl, alt, altgr, shift, super
    parse("super")              -> Combo((), "super")                           a modifier alone is a key
    parse("page down")          -> Combo((), "pagedown")                        "volume up", "play/pause", "ctrl++" and "ctrl-c" work too
    keys("w + shift")           -> ["shift", "w"]                               for hold(): several keys that stay down, modifiers first
    keysym("pagedown")          -> 0xff56                                       X11 keysym, as portals, X11 and virtual-keyboard keymaps want it
    keycode("pagedown")         -> 109                                          evdev code (KEY_PAGEDOWN). An X11 keycode is this plus 8
    keysym_of_char("ä")         -> 0xe4                                         "\\n" gives Return, "\\t" Tab
    shifted("?")                -> True                                         on a US keyboard this needs shift: keycode("?") is that of "/"
    written(combo)              -> "Ctrl+Shift+S"                               for people

Every name is one of these: a single character ("a", "?", "ö"), a word of KEYS, a modifier of MODS, or the exact xkb name of a keysym ("XF86AudioPlay").
keycode() says where the key is on a US keyboard. Letters sit elsewhere on others: to be right there too, use keymap.py. Unknown names raise Trouble.
"""
from __future__ import annotations

import ctypes
import re
from functools import lru_cache
from typing import NamedTuple

from ..core import Trouble, quote

# name: (keysym, evdev code)
MODS = {"ctrl": (0xffe3, 29), "alt": (0xffe9, 56), "altgr": (0xfe03, 100), "shift": (0xffe1, 42), "super": (0xffeb, 125)}
KEYS = {
    "enter": (0xff0d, 28), "tab": (0xff09, 15), "space": (0x20, 57), "backspace": (0xff08, 14), "delete": (0xffff, 111), "escape": (0xff1b, 1), "insert": (0xff63, 110),
    "left": (0xff51, 105), "up": (0xff52, 103), "right": (0xff53, 106), "down": (0xff54, 108), "home": (0xff50, 102), "end": (0xff57, 107), "pageup": (0xff55, 104), "pagedown": (0xff56, 109),
    "print": (0xff61, 99), "pause": (0xff13, 119), "menu": (0xff67, 127), "capslock": (0xffe5, 58), "numlock": (0xff7f, 69), "scrolllock": (0xff14, 70),
    **{f"f{n}": (0xffbd + n, 58 + n if n < 11 else 76 + n if n < 13 else 170 + n) for n in range(1, 25)},
    **{f"kp{n}": (0xffb0 + n, c) for n, c in enumerate((82, 79, 80, 81, 75, 76, 77, 71, 72, 73))},
    "kpenter": (0xff8d, 96), "kpadd": (0xffab, 78), "kpsubtract": (0xffad, 74), "kpmultiply": (0xffaa, 55), "kpdivide": (0xffaf, 98), "kpdecimal": (0xffae, 83),
    "volumeup": (0x1008ff13, 115), "volumedown": (0x1008ff11, 114), "mute": (0x1008ff12, 113), "micmute": (0x1008ffb2, 248),
    "playpause": (0x1008ff14, 164), "mediapause": (0x1008ff31, 201), "mediastop": (0x1008ff15, 166), "nexttrack": (0x1008ff17, 163), "previoustrack": (0x1008ff16, 165),
    "rewind": (0x1008ff3e, 168), "fastforward": (0x1008ff97, 208), "record": (0x1008ff1c, 167), "eject": (0x1008ff2c, 161),
    "brightnessup": (0x1008ff02, 225), "brightnessdown": (0x1008ff03, 224), "keyboardlightup": (0x1008ff05, 230), "keyboardlightdown": (0x1008ff06, 229),
    "browserback": (0x1008ff26, 158), "browserforward": (0x1008ff27, 159), "reload": (0x1008ff73, 173), "homepage": (0x1008ff18, 172), "search": (0x1008ff1b, 217),
    "favorites": (0x1008ff30, 156), "calculator": (0x1008ff1d, 140), "mail": (0x1008ff19, 155), "files": (0x1008ff5d, 144),
    "sleep": (0x1008ff2f, 142), "wakeup": (0x1008ff2b, 143), "power": (0x1008ff2a, 116),
}
SAME = {
    "control": "ctrl", "strg": "ctrl", "ctl": "ctrl", "⌃": "ctrl", "lctrl": "ctrl", "leftctrl": "ctrl", "leftcontrol": "ctrl", "controll": "ctrl", "rctrl": "ctrl", "rightctrl": "ctrl", "rightcontrol": "ctrl",
    "option": "alt", "opt": "alt", "⌥": "alt", "lalt": "alt", "leftalt": "alt", "ralt": "altgr", "rightalt": "altgr", "altgraph": "altgr", "level3": "altgr",
    "⇧": "shift", "umschalt": "shift", "lshift": "shift", "leftshift": "shift", "rshift": "shift", "rightshift": "shift",
    "meta": "super", "win": "super", "windows": "super", "cmd": "super", "command": "super", "⌘": "super", "mod4": "super", "logo": "super", "lsuper": "super", "leftsuper": "super", "rightsuper": "super", "superl": "super", "windowskey": "super", "superkey": "super",
    "return": "enter", "↩": "enter", "eingabe": "enter", "spacebar": "space", "leertaste": "space", "esc": "escape", "del": "delete", "forwarddelete": "delete", "entf": "delete", "⌦": "delete", "bksp": "backspace", "⌫": "backspace", "ins": "insert",
    "⇥": "tab", "←": "left", "→": "right", "↑": "up", "↓": "down", **{a: w for w in ("left", "right", "up", "down") for a in ("arrow" + w, w + "arrow")},
    "pgup": "pageup", "pgdn": "pagedown", "pgdown": "pagedown", "pagedn": "pagedown", "prior": "pageup", "next": "pagedown",
    "printscreen": "print", "prtsc": "print", "prtscn": "print", "prtscr": "print", "printscrn": "print", "sysrq": "print", "break": "pause", "pausebreak": "pause", "caps": "capslock", "contextmenu": "menu", "apps": "menu", "application": "menu",
    "volup": "volumeup", "audioraisevolume": "volumeup", "louder": "volumeup", "voldown": "volumedown", "audiolowervolume": "volumedown", "quieter": "volumedown", "volumemute": "mute", "audiomute": "mute", "mutemic": "micmute", "microphonemute": "micmute", "audiomicmute": "micmute",
    "play": "playpause", "play/pause": "playpause", "mediaplaypause": "playpause", "mediaplay": "playpause", "audioplay": "playpause", "audiopause": "mediapause", "audiostop": "mediastop", "stopmedia": "mediastop",
    "medianext": "nexttrack", "medianexttrack": "nexttrack", "nextsong": "nexttrack", "audionext": "nexttrack", "mediaprevious": "previoustrack", "mediaprev": "previoustrack", "mediaprevioustrack": "previoustrack", "previoussong": "previoustrack", "prevtrack": "previoustrack", "audioprev": "previoustrack",
    "monbrightnessup": "brightnessup", "monbrightnessdown": "brightnessdown", "back": "browserback", "forward": "browserforward", "refresh": "reload", "browserrefresh": "reload", "browserhome": "homepage",
    "numpadenter": "kpenter", "numpadplus": "kpadd", "numpadadd": "kpadd", "numpadminus": "kpsubtract", "numpadsubtract": "kpsubtract", "numpadmultiply": "kpmultiply", "numpaddivide": "kpdivide", "numpaddecimal": "kpdecimal", **{f"numpad{n}": f"kp{n}" for n in range(10)},
    "plus": "+", "minus": "-", "dash": "-", "hyphen": "-", "equal": "=", "equals": "=", "comma": ",", "period": ".", "dot": ".", "fullstop": ".", "slash": "/", "forwardslash": "/", "backslash": "\\", "semicolon": ";", "colon": ":", "apostrophe": "'", "singlequote": "'", "quote": '"', "doublequote": '"',
    "grave": "`", "backtick": "`", "backquote": "`", "tilde": "~", "bracketleft": "[", "leftbracket": "[", "openbracket": "[", "bracketright": "]", "rightbracket": "]", "closebracket": "]", "braceleft": "{", "braceright": "}", "parenleft": "(", "parenright": ")",
    "exclam": "!", "exclamationmark": "!", "at": "@", "numbersign": "#", "hash": "#", "dollar": "$", "percent": "%", "asciicircum": "^", "caret": "^", "ampersand": "&", "asterisk": "*", "star": "*", "underscore": "_", "bar": "|", "pipe": "|", "question": "?", "questionmark": "?", "less": "<", "greater": ">",
}
# where the characters are on a US keyboard
_ROWS = ((2, "1234567890-=", "!@#$%^&*()_+"), (16, "qwertyuiop[]", "QWERTYUIOP{}"), (30, "asdfghjkl;'`", 'ASDFGHJKL:"~'), (43, "\\zxcvbnm,./", "|ZXCVBNM<>?"))
_US = {c: (at + n, bool(s)) for at, plain, held in _ROWS for s, row in enumerate((plain, held)) for n, c in enumerate(row)}
_US.update({" ": (57, False), "\t": (15, False), "\n": (28, False), "\r": (28, False)})
_ORDER = {m: n for n, m in enumerate(MODS)}


class Combo(NamedTuple):
    mods: tuple[str, ...]
    key: str


@lru_cache(None)
def _xkb():
    try:
        l = ctypes.CDLL("libxkbcommon.so.0")
        l.xkb_keysym_from_name.argtypes, l.xkb_keysym_from_name.restype = [ctypes.c_char_p, ctypes.c_int], ctypes.c_uint32
        l.xkb_utf32_to_keysym.argtypes, l.xkb_utf32_to_keysym.restype = [ctypes.c_uint32], ctypes.c_uint32
        return l
    except (OSError, AttributeError):
        return None                         # xkb_utf32_to_keysym came with 1.0


def _name(part: str) -> str | None:
    """The one name of a key, or None."""
    if len(part) == 1:
        low = part.lower()
        return SAME.get(part) or (low if len(low) == 1 else part)
    low = re.sub(r"[\s_]", "", part.lower())
    if low.replace("-", "") in MODS and "-" in low:
        return None                         # "ctrl--" is ctrl and minus
    for w in (low, low.replace("-", ""), re.sub(r"^(xf86|kp(?=\d))", "", low), re.sub(r"key$", "", low), re.sub(r"[lr]$", "", low)):
        w = SAME.get(w, w)
        if w in MODS or w in KEYS or len(w) == 1 and w != low:
            return w
    exact = part.strip()
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{1,40}", exact) and (l := _xkb()) and l.xkb_keysym_from_name(exact.encode(), 0):
        return exact
    return None


@lru_cache(512)
def _split(text: str) -> tuple[str, ...]:
    """The names in it, in the order they are written. Raises Trouble."""
    t = text.strip()
    if not t:
        raise Trouble("no key was named")
    if whole := _name(t):
        return (whole,)
    plus = r"\+\s*\+\s*$"                       # "ctrl++" and "ctrl + +" end with the plus key
    last = ("+",) if re.search(plus, t) else ()
    parts = [p.strip() for p in re.split(r"\+", re.sub(plus, "", t) if last else t)]
    if len(parts) == 1 and not last:            # "ctrl-c", "ctrl shift s", "alt left"
        parts = [re.sub(r"(?<=\w)-(?=.)", " ", t)]
    out: list[str] = []
    for p in parts:
        if n := _name(p):
            out.append(n)
            continue
        words = re.split(r"[\s,]+", p)          # "shift page down+a", "w a"
        while words:
            for n in range(min(3, len(words)), 0, -1):
                if k := _name(" ".join(words[:n])):
                    out.append(k)
                    words = words[n:]
                    break
            else:
                raise Trouble(f"there is no key called {quote(words[0] or text)}")
    return tuple(out) + last


def parse(combo: str) -> Combo:
    """One key with what is held beside it. Raises Trouble when a name is unknown or there is more than one key."""
    names = list(dict.fromkeys(_split(combo)))
    rest = [n for n in names if n not in MODS]
    if len(rest) > 1:
        raise Trouble(f"{quote(combo.strip())} has more than one key in it")
    mods = [n for n in names if n in MODS]
    key = rest[0] if rest else mods.pop()       # modifiers alone: the last one is the key
    return Combo(tuple(sorted(mods, key=_ORDER.get)), key)


def keys(text: str) -> list[str]:
    """Several keys that are held together, modifiers first: for hold()."""
    names = list(dict.fromkeys(_split(text)))
    if len(names) > 6:
        raise Trouble("that is too many keys at once")
    return sorted(names, key=lambda n: _ORDER.get(n, 9))


def keysym_of_char(ch: str) -> int:
    """The keysym that types this character. Keyboards of other scripts often have the older numbers, and libxkbcommon knows them."""
    if ch in "\r\n":
        return 0xff0d
    if ch == "\t":
        return 0xff09
    n = ord(ch)
    if 0x20 <= n < 0x7f or 0xa0 <= n < 0x100 or n == 0x20ac:           # the euro: older libraries give a number that no keyboard has
        return n
    return (l.xkb_utf32_to_keysym(n) if (l := _xkb()) else 0) or 0x01000000 | n


def _known(name: str) -> str:
    n = _name(name)
    if n is None:
        raise Trouble(f"there is no key called {quote(name)}")
    return n


def keysym(name: str) -> int:
    n = _known(name)
    if n in MODS or n in KEYS:
        return (MODS.get(n) or KEYS[n])[0]
    return keysym_of_char(n) if len(n) == 1 else _xkb().xkb_keysym_from_name(n.encode(), 0)


def activates(text: str) -> bool:
    """Space or Enter, including modifiers, keypad keys and XKB aliases."""
    try:
        return any(keysym(k) in (0x20, 0xff80, 0xff0d, 0xff8d, 0xff0a, 0xfe34) for k in keys(text))
    except Trouble:
        return True  # an unfamiliar spelling is no proof it is safe on a mixed box


def keycode(name: str) -> int:
    """The evdev code, as it is on a US keyboard for letters and signs."""
    n = _known(name)
    if n in MODS or n in KEYS:
        return (MODS.get(n) or KEYS[n])[1]
    if n in _US:
        return _US[n][0]
    raise Trouble(f"the keyboard has no key {quote(name)}")


def shifted(name: str) -> bool:
    """Does a US keyboard need shift for it?"""
    return _US.get(name, (0, False))[1]


def written(combo: str | Combo) -> str:
    """Ctrl+Shift+S, as people read it."""
    c = parse(combo) if isinstance(combo, str) else combo
    look = {"altgr": "AltGr", "pageup": "Page Up", "pagedown": "Page Down", "volumeup": "Volume Up", "volumedown": "Volume Down", "playpause": "Play/Pause", "nexttrack": "Next Track", "previoustrack": "Previous Track"}
    return "+".join(look.get(n) or (n.upper() if len(n) == 1 else n[:1].upper() + n[1:]) for n in (*c.mods, c.key))
