import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble  # noqa: E402
from terp.hands import combo as c  # noqa: E402


@pytest.mark.parametrize("text, mods, key", [
    ("ctrl+s", ("ctrl",), "s"), ("Ctrl + Shift + S", ("ctrl", "shift"), "s"), ("shift+ctrl+s", ("ctrl", "shift"), "s"), ("super", (), "super"), ("Win", (), "super"), ("ctrl+shift", ("ctrl",), "shift"),
    ("page down", (), "pagedown"), ("ctrl+Page_Up", ("ctrl",), "pageup"), ("Return", (), "enter"), ("alt+left", ("alt",), "left"), ("alt+f4", ("alt",), "f4"), ("ctrl++", ("ctrl",), "+"), ("ctrl + +", ("ctrl",), "+"), ("+", (), "+"),
    ("ctrl+-", ("ctrl",), "-"), ("ctrl-c", ("ctrl",), "c"), ("ctrl-shift-t", ("ctrl", "shift"), "t"), ("ctrl--", ("ctrl",), "-"), ("ctrl shift page down", ("ctrl", "shift"), "pagedown"), ("volume up", (), "volumeup"), ("play/pause", (), "playpause"),
    ("XF86AudioNext", (), "nexttrack"), ("XF86AudioRaiseVolume", (), "volumeup"), ("Super_L", (), "super"), ("ISO_Left_Tab", (), "ISO_Left_Tab"), ("ctrl+?", ("ctrl",), "?"), ("ctrl+plus", ("ctrl",), "+"), ("arrow up", (), "up"), ("Down Arrow", (), "down"),
    ("ctrl+ö", ("ctrl",), "ö"), ("altgr+q", ("altgr",), "q"), ("print screen", (), "print"), ("KP_Enter", (), "kpenter"), ("numpad 5", (), "kp5"), ("super+1", ("super",), "1"), ("-", (), "-"), ("escape key", (), "escape"), ("delete", (), "delete"), ("next", (), "pagedown"),
    ("shift+l", ("shift",), "l"), ("r", (), "r"), ("control+alt+delete", ("ctrl", "alt"), "delete"), ("ctrl+,", ("ctrl",), ","), (" ctrl + space ", ("ctrl",), "space")])
def test_parse(text, mods, key):
    assert c.parse(text) == (mods, key)


@pytest.mark.parametrize("bad", ["", "  ", "ctrl+", "foo", "ctrl+foo", "a+b", "ctrl+a+b", "ctrl+rm -rf"])
def test_parse_no(bad):
    with pytest.raises(Trouble):
        c.parse(bad)


def test_keys():
    assert c.keys("w + shift") == ["shift", "w"]
    assert c.keys("w, a") == ["w", "a"]
    assert c.keys("space") == ["space"]
    assert c.keys("up left") == ["up", "left"]


def test_numbers():
    e = pytest.importorskip("evdev").ecodes
    for name, code in dict(enter=e.KEY_ENTER, pagedown=e.KEY_PAGEDOWN, f1=e.KEY_F1, f10=e.KEY_F10, f11=e.KEY_F11, f12=e.KEY_F12, f13=e.KEY_F13, f24=e.KEY_F24, super=e.KEY_LEFTMETA, altgr=e.KEY_RIGHTALT, a=e.KEY_A, z=e.KEY_Z, q=e.KEY_Q, kp0=e.KEY_KP0, kp7=e.KEY_KP7, kp5=e.KEY_KP5,
                           kp1=e.KEY_KP1, menu=e.KEY_COMPOSE, micmute=e.KEY_MICMUTE, nexttrack=e.KEY_NEXTSONG, previoustrack=e.KEY_PREVIOUSSONG, playpause=e.KEY_PLAYPAUSE, brightnessup=e.KEY_BRIGHTNESSUP, brightnessdown=e.KEY_BRIGHTNESSDOWN, volumeup=e.KEY_VOLUMEUP, mute=e.KEY_MUTE,
                           print=e.KEY_SYSRQ, pause=e.KEY_PAUSE, search=e.KEY_SEARCH, reload=e.KEY_REFRESH, homepage=e.KEY_HOMEPAGE, calculator=e.KEY_CALC, mail=e.KEY_MAIL, eject=e.KEY_EJECTCD, fastforward=e.KEY_FASTFORWARD, rewind=e.KEY_REWIND, record=e.KEY_RECORD, files=e.KEY_FILE).items():
        assert c.keycode(name) == code, name
    assert c.keycode("?") == e.KEY_SLASH and c.shifted("?") and not c.shifted("/")
    assert c.keycode("`") == e.KEY_GRAVE and c.keycode("\\") == e.KEY_BACKSLASH and c.keycode("=") == e.KEY_EQUAL and c.keycode("'") == e.KEY_APOSTROPHE


def test_keysyms():
    if not (l := c._xkb()):
        pytest.skip("no libxkbcommon")
    own = dict(space="space", enter="Return", backspace="BackSpace", pageup="Prior", pagedown="Next", print="Print", capslock="Caps_Lock", numlock="Num_Lock", scrolllock="Scroll_Lock", mute="XF86AudioMute", micmute="XF86AudioMicMute", playpause="XF86AudioPlay", mediapause="XF86AudioPause", mediastop="XF86AudioStop",
               nexttrack="XF86AudioNext", previoustrack="XF86AudioPrev", volumeup="XF86AudioRaiseVolume", volumedown="XF86AudioLowerVolume", brightnessup="XF86MonBrightnessUp", brightnessdown="XF86MonBrightnessDown", keyboardlightup="XF86KbdBrightnessUp", keyboardlightdown="XF86KbdBrightnessDown",
               rewind="XF86AudioRewind", fastforward="XF86AudioForward", record="XF86AudioRecord", eject="XF86Eject", browserback="XF86Back", browserforward="XF86Forward", reload="XF86Reload", homepage="XF86HomePage", search="XF86Search", favorites="XF86Favorites", calculator="XF86Calculator", mail="XF86Mail",
               files="XF86Explorer", sleep="XF86Sleep", wakeup="XF86WakeUp", power="XF86PowerOff", kpadd="KP_Add", kpsubtract="KP_Subtract", kpmultiply="KP_Multiply", kpdivide="KP_Divide", kpdecimal="KP_Decimal", kpenter="KP_Enter")
    for n in c.KEYS:
        x = own.get(n) or (f"KP_{n[2:]}" if n.startswith("kp") else n[:1].upper() + n[1:])
        assert l.xkb_keysym_from_name(x.encode(), 0) == c.keysym(n), n
    assert [c.keysym(m) for m in c.MODS] == [l.xkb_keysym_from_name(x, 0) for x in (b"Control_L", b"Alt_L", b"ISO_Level3_Shift", b"Shift_L", b"Super_L")]
    assert c.keysym_of_char("ä") == 0xe4 and c.keysym_of_char("€") == 0x20ac and c.keysym_of_char("ж") == 0x6d6 and c.keysym_of_char("🙂") == 0x0101f642 and c.keysym_of_char("\n") == 0xff0d


def test_written():
    assert c.written("shift+ctrl+s") == "Ctrl+Shift+S"
