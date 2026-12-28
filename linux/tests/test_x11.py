"""The X11 parts. What needs a window manager is in lab/x11_live.py; here an empty X server of its own is enough, and without one these tests are skipped."""
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("Xlib")
from terp.core import Halt, Rect, Trouble  # noqa: E402
from terp.desktops import x11 as desk  # noqa: E402
from terp.hands import x11 as hands  # noqa: E402


@pytest.fixture(scope="module")
def server():
    if not shutil.which("Xvfb"):
        pytest.skip("no Xvfb")
    r, w = os.pipe()
    p = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "640x480x24", "-nolisten", "tcp", "-noreset"], pass_fds=(w,), stderr=subprocess.DEVNULL)
    os.close(w)
    with open(r) as told:                           # the whole line: Xvfb gives up when nobody is there for the end of it
        number = told.readline().strip()
    if not number:
        pytest.skip("Xvfb does not start")
    old = {k: os.environ.pop(k, None) for k in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE", "XAUTHORITY")}
    os.environ["DISPLAY"] = ":" + number
    yield p
    os.environ.pop("DISPLAY")
    os.environ.update({k: v for k, v in old.items() if v is not None})
    p.terminate()
    p.wait(5)


@pytest.fixture
def x(server):
    x = desk.X11()
    yield x
    x.close()


@pytest.fixture
def h(server):
    h = hands.X11Hands()
    yield h
    h.close()


def open_window(x, title, at=(50, 60, 200, 100), **props):
    """A window as a window manager would list it. There is none here, so the test does that part."""
    from Xlib import X, Xatom
    w = x._root.create_window(*at, 0, X.CopyFromParent, background_pixel=0xff8000, event_mask=X.KeyPressMask | X.KeyReleaseMask | X.ButtonPressMask | X.ButtonReleaseMask)
    w.set_wm_name(title)
    w.set_wm_class(title.lower(), title.capitalize())
    for name, (kind, v) in props.items():
        w.change_property(x._atom(name), kind, 32, v)
    w.change_property(x._atom("WM_STATE"), x._atom("WM_STATE"), 32, [1, 0])
    if not hasattr(x._d, "res_query_client_ids"):                      # python-xlib before 0.31 cannot ask the server whose window it is
        w.change_property(x._atom("_NET_WM_PID"), Xatom.CARDINAL, 32, [os.getpid()])
    w.map()
    x._d.sync()
    x._root.change_property(x._atom("_NET_CLIENT_LIST_STACKING"), Xatom.WINDOW, 32, (x._get(x._root, "_NET_CLIENT_LIST_STACKING") or []) + [w.id])
    return w


@pytest.fixture
def clean(x):
    yield
    for name in ("_NET_CLIENT_LIST_STACKING", "_NET_ACTIVE_WINDOW", "RESOURCE_MANAGER", "_NET_WORKAREA"):
        x._root.delete_property(x._atom(name))
    x._d.sync()


def test_png():
    p = desk.png(2, 2, bytes(range(12)))
    assert p[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", p[16:24]) == (2, 2)
    n = struct.unpack(">I", p[33:37])[0]
    assert zlib.decompress(p[41:41 + n]) == b"\0" + bytes(range(6)) + b"\0" + bytes(range(6, 12))


def test_xsettings():
    raw = struct.pack("<B3xII", 0, 1, 3)
    raw += struct.pack("<BxH", 0, 3) + b"A/B\0" + struct.pack("<Ii", 0, 2) + struct.pack("<BxH", 1, 2) + b"Na\0\0" + struct.pack("<II", 0, 5) + b"Adwa!\0\0\0" + struct.pack("<BxH", 2, 1) + b"C\0\0\0" + struct.pack("<I4H", 0, 1, 2, 3, 4)
    assert desk._xsettings(raw) == {"A/B": 2, "Na": "Adwa!"}


@pytest.mark.parametrize("sym, char", [(0x61, "a"), (0xe9, "é"), (0x0100_0416, "Ж"), (0x0101_f600, "😀"), (0, ""), (0xff0d, ""), (0xfe52, ""), (0xffb1, "")])
def test_char(sym, char):
    assert hands._char(sym) == char


def test_not_here(monkeypatch):
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert not desk.X11.here() and not hands.X11Hands.here()
    monkeypatch.delenv("WAYLAND_DISPLAY")
    monkeypatch.setenv("DISPLAY", ":987")
    assert not desk.X11.here() and not hands.X11Hands.here()
    with pytest.raises(Trouble):
        desk.X11()


def test_connecting_leaves_stdout_alone(server):
    from concurrent.futures import ThreadPoolExecutor
    before = sys.stdout
    with ThreadPoolExecutor(8) as pool:
        for d in pool.map(lambda _: desk.connect(), range(40)):
            d.close()
            assert sys.stdout is before
    assert sys.stdout is before


def test_windows(x, clean):
    from Xlib import Xatom
    assert desk.X11.here() and hands.X11Hands.here()
    a, b = open_window(x, "Back"), open_window(x, "Front")
    open_window(x, "Panel", _NET_WM_WINDOW_TYPE=(Xatom.ATOM, [x._atom("_NET_WM_WINDOW_TYPE_DOCK")]))
    open_window(x, "Hint", _NET_WM_STATE=(Xatom.ATOM, [x._atom("_NET_WM_STATE_SKIP_TASKBAR")]))
    small = open_window(x, "Small", _NET_WM_STATE=(Xatom.ATOM, [x._atom("_NET_WM_STATE_HIDDEN")]))
    x._root.change_property(x._atom("_NET_ACTIVE_WINDOW"), Xatom.WINDOW, 32, [b.id])
    x.own = set()                           # these are windows of this very program
    ws = x.windows()
    assert [(w.number, w.title, w.app, w.bundle, w.current, w.minimized) for w in ws] == [(1, "Front", "Front", "front", True, False), (2, "Back", "Back", "back", False, False), (3, "Small", "Small", "small", False, True)]
    assert ws[0].frame == (50, 60, 200, 100) and ws[1].handle == a.id
    assert x.at(60, 70) and x.at(400, 400) is None
    x.own = {os.getpid()}
    assert x.windows() == []
    small.destroy()
    x._d.sync()
    x.own = set()
    assert len(x.windows()) == 2
    with pytest.raises(Trouble, match="gone"):
        x.activate(small.id)


def test_a_window_number_that_is_used_again(x, clean):
    from Xlib import Xatom
    w = open_window(x, "first", _NET_WM_PID=(Xatom.CARDINAL, [os.getpid()]))
    x._pid = lambda w: x._first(w, "_NET_WM_PID") or 0
    x.own = set()
    assert x.windows()[0].pid == os.getpid()
    w.set_wm_class("second", "Second")
    w.change_property(x._atom("_NET_WM_PID"), Xatom.CARDINAL, 32, [os.getppid()])
    x._d.sync()
    now = x.windows()[0]
    assert (now.app, now.pid) == ("Second", os.getppid())
    x._who[w.id] = ("First", "first", 999_999_999), *x._who[w.id][1:]       # the same program again, that tells no process: the old one has ended
    assert x.windows()[0].pid == os.getppid()


def test_the_one_in_front_was_just_closed(x, clean):
    from Xlib import Xatom
    w, old = open_window(x, "stays"), open_window(x, "goes")
    x._root.change_property(x._atom("_NET_ACTIVE_WINDOW"), Xatom.WINDOW, 32, [old.id])
    old.destroy()
    x._d.sync()
    with pytest.raises(Trouble, match="Stays does not come to the front"):      # there is no window manager here. But it is not gone
        x.activate(w.id)


def test_shadow_is_not_the_window(x, clean):
    from Xlib import Xatom
    w = open_window(x, "Shadow", _GTK_FRAME_EXTENTS=(Xatom.CARDINAL, [10, 10, 5, 15]))
    assert x._frame(w) == (60, 65, 180, 80)
    w = open_window(x, "Framed", _NET_FRAME_EXTENTS=(Xatom.CARDINAL, [2, 2, 20, 2]))
    assert x._frame(w) == (48, 40, 204, 122)


def test_screens_and_picture(x, clean):
    from Xlib import Xatom
    assert [(r, s) for _, r, s in x.screens()] == [((0, 0, 640, 480), 1.0)]
    x._root.change_property(x._atom("RESOURCE_MANAGER"), Xatom.STRING, 8, b"*color: 1\nXft.dpi:\t192\n")
    assert x.screens()[0][2] == 2.0
    x._root.change_property(x._atom("_NET_WORKAREA"), Xatom.CARDINAL, 32, [0, 30, 640, 450])
    assert x._free(Rect(0, 0, 640, 480)) == (0, 30, 640, 450)
    open_window(x, "Colour")
    time.sleep(.05)
    p = x.picture(Rect(60, 70, 3, 2))
    assert zlib.decompress(p[41:41 + struct.unpack(">I", p[33:37])[0]]) == (b"\0" + b"\xff\x80\x00" * 3) * 2
    assert struct.unpack(">II", x.picture()[16:24]) == (640, 480)
    assert struct.unpack(">II", x.picture(Rect(600, 400, 500, 500))[16:24]) == (40, 80)
    with pytest.raises(Trouble):
        x.picture(Rect(700, 0, 10, 10))


def test_who_does_nothing_is_told(x, clean):
    """No window manager here, so nothing that is asked for happens. That must not pass for done."""
    w = open_window(x, "Deaf")
    for what in ("minimize", "maximize", "fullscreen", "explode", "restore"):
        with pytest.raises(Trouble):
            x.act(w.id, what)


def test_keys_come_up_again(h):
    h.key("ctrl+shift+a")
    h.hold("w", .06)
    assert h._down == [] and not any(h._d.query_keymap())
    end = time.monotonic() + .1

    def check():
        if time.monotonic() > end:
            raise Halt()
    h.check = check
    with pytest.raises(Halt):
        h.hold("shift+w", 5)
    h.check = lambda: None
    assert h._down == [] and not any(h._d.query_keymap())
    h.drag([(1, 1), (30, 40)], .1)
    p = h._root.query_pointer()
    assert (p.root_x, p.root_y) == (30, 40) and not p.mask & 0x1f00


@pytest.mark.parametrize("bad", [lambda h: h.key("ctrl+banana"), lambda h: h.click(1, 1, "sideways"), lambda h: h.drag([(1, 1)]), lambda h: h.wheel(1, 1, "in")])
def test_nonsense(h, bad):
    with pytest.raises(Trouble):
        bad(h)


def test_borrowed_keys_are_given_back(h):
    def keys():
        return [k for row in h._d.get_keyboard_mapping(8, 248) for k in row if k]
    before = keys()
    h.type("漢é")
    assert 0x01006f22 in keys()
    h.type("漢字かな")
    sent, change, codes = [], h._d.change_keyboard_mapping, sorted(h._lent)
    h._d.change_keyboard_mapping = lambda first, rows: (sent.append(len(rows)), change(first, rows))
    h._give_back()
    assert keys() == before and not h._lent
    assert sum(sent) == len(codes) and len(sent) == 1 + sum(b != a + 1 for a, b in zip(codes, codes[1:]))      # neighbours together: window managers read everything again after each


def test_hotkey_that_is_taken(server):
    got = []
    k = desk.X11Hotkeys({"ctrl+alt+l": got.append})
    with pytest.raises(Trouble, match="Ctrl\\+Alt\\+L is already taken"):
        desk.X11Hotkeys({"ctrl+alt+l": got.append})
    h = hands.X11Hands()
    try:
        h.key("ctrl+alt+l")
        end = time.time() + 2
        while len(got) < 2 and time.time() < end:
            time.sleep(.01)
        assert got == [True, False]
    finally:
        h.close(), k.close()
    desk.X11Hotkeys({"ctrl+alt+l": got.append}).close()
