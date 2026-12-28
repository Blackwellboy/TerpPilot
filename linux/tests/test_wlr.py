"""Wayland desktops without one: a small server that speaks the protocol, and sockets that answer as Hyprland and sway are documented to."""
import json
import os
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect, Trouble                      # noqa: E402
from terp.desktops import wayland as W                   # noqa: E402
from terp.desktops.hyprland import Hyprland              # noqa: E402
from terp.desktops.sway import Sway, quoted              # noqa: E402
from terp.desktops.wlr import Wlr                        # noqa: E402
from terp.hands import wlr as H                          # noqa: E402


@pytest.fixture
def folder(monkeypatch):
    at = tempfile.mkdtemp()                              # pytest's own paths are too long for a socket
    for v in ("WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK", "DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "XDG_CURRENT_DESKTOP"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("XDG_RUNTIME_DIR", at)
    yield at
    shutil.rmtree(at)


# ---- places ----

def out(name, x, y, w, h, scale, turn=0):
    return W.Output(name, (x, y, round(w / scale), round(h / scale)), (w, h), scale, turn)


def test_one_scale_is_exact():
    p = W.Layout([out("a", 0, 0, 2880, 1800, 1.5), out("b", 1920, 0, 2880, 1800, 1.5)])
    assert [o.place for o in p.outputs] == [Rect(0, 0, 2880, 1800), Rect(2880, 0, 2880, 1800)]
    assert p.real(100, 100, 200, 100) == Rect(150, 150, 300, 150)
    assert p.unreal(Rect(150, 150, 300, 150)) == (100, 100, 200, 100)


def test_several_scales_never_overlap_and_go_both_ways():
    p = W.Layout([out("a", 0, 0, 3840, 2160, 2), out("b", 1920, -100, 1920, 1080, 1), out("c", -1536, 0, 1920, 1080, 1.25)])
    for a in p.outputs:
        assert not any(W.meet(a.place, b.place) for b in p.outputs if a is not b)
        assert p.whole.x == p.whole.y == 0 and p.whole.w >= a.place.x + a.place.w
        for x, y in ((0, 0), (17, 333), (a.place.w - 1, a.place.h - 1)):
            lx, ly = p.logical(a.place.x + x, a.place.y + y)
            assert p.real(lx, ly, .1, .1)[:2] == (a.place.x + x, a.place.y + y)
            assert p.at(a.place.x + x, a.place.y + y) is a


def test_the_mouse_stays_on_a_screen():
    p = W.Layout([out("a", 0, 0, 1920, 1080, 1), out("b", 1920, 0, 3840, 2160, 2)])
    for x, y in ((-50, -50), (99999, 99999), (2500, 100)):
        fx, fy = p.share(x, y)
        assert 0 <= fx < 1 and 0 <= fy < 1
    assert p.share(0, 0) == (.5 / 3840, .5 / 1080)
    assert not p.inside(2500, 100) and p.inside(3840, 0)     # b starts at twice its logical corner


def test_nice_scales():
    assert W.nice(1.49973) == 1.5 and W.nice(1.6667) == pytest.approx(5 / 3, abs=1e-3) and W.nice(2.0) == 2


# ---- pictures ----

def unpack(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", png[16:24])
    at, data = 8, b""
    while at < len(png):
        n = int.from_bytes(png[at:at + 4], "big")
        name, body = png[at + 4:at + 8], png[at + 8:at + 8 + n]
        assert zlib.crc32(name + body) == int.from_bytes(png[at + 8 + n:at + 12 + n], "big")
        data += body if name == b"IDAT" else b""
        at += n + 12
    raw = zlib.decompress(data)
    assert len(raw) == h * (w * 3 + 1)
    return w, h, b"".join(raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)] for y in range(h))


def test_every_format_gives_the_same_colours():
    dots = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (252, 128, 4), (0, 0, 0), (255, 255, 255)]
    packs = {1: lambda r, g, b: struct.pack("<I", 0xff000000 | r << 16 | g << 8 | b), W._XB24: lambda r, g, b: bytes((r, g, b, 9)), W._BG: lambda r, g, b: bytes((r, g, b)), W._RG: lambda r, g, b: bytes((b, g, r)),
             W._XR: lambda r, g, b: struct.pack("<I", 3 << 30 | r << 22 | g << 12 | b << 2), W._XB: lambda r, g, b: struct.pack("<I", 3 << 30 | b << 22 | g << 12 | r << 2)}
    for kind, pack in packs.items():
        rows = [b"".join(pack(*d) for d in dots[y * 3:y * 3 + 3]) + b"\7" * 8 for y in range(2)]      # rows are longer than the picture
        s = W.Shot.read(b"".join(rows), kind, 3, 2, len(rows[0]), 0, False)
        assert bytes(s.rgb) == bytes(v for d in dots for v in d), kind
    with pytest.raises(Trouble):
        W.Shot.read(b"", 77, 1, 1, 4, 0, False)


def test_padded_rows_and_all_output_transforms():
    w, h = 7, 5
    for kind, bits in W._PLACES.items():
        size = 3 if kind in W._THREE else 4
        for extra in (0, 3, 8):
            stride = w * size + extra
            raw = bytearray((i * 73 + 19) % 256 for i in range(stride * h))
            rows = [[int.from_bytes(raw[i:i + size], "little") for i in range(y, y + w * size, size)]
                    for y in range(0, len(raw), stride)]
            for upside in (False, True):
                a = rows[::-1] if upside else rows
                b = list(zip(*a, strict=True))
                mirror = [row[::-1] for row in a]
                clockwise = [row[::-1] for row in b]
                for turn, matrix in enumerate((a, clockwise, mirror[::-1], b[::-1], mirror, b, a[::-1], clockwise[::-1])):
                    expected = bytes((v >> shift) & 255 for row in matrix for v in row for shift in bits)
                    got = W.Shot.read(raw, kind, w, h, stride, turn, upside)
                    assert got == W.Shot(len(matrix[0]), len(matrix), expected)


def test_shot_outlives_its_capture_buffer():
    raw = bytearray([30, 20, 10, 0])
    shot = W.Shot.read(raw, 1, 1, 1, 4, 0, False)
    raw[:] = bytes(4)
    assert shot.rgb == bytes([10, 20, 30])


def test_rejects_incomplete_screen_rows():
    for data, stride in ((bytes(20), 10), (bytes(23), 12)):
        with pytest.raises(Trouble):
            W.Shot.read(data, 1, 3, 2, stride, 0, False)


def test_cut_paste_and_turn():
    s = W.Shot(3, 2, bytearray(v for n in range(6) for v in (n, n, n)))

    def look(s):
        return [bytes(s.rgb[y * s.w * 3:(y + 1) * s.w * 3:3]).hex() for y in range(s.h)]
    assert look(s) == ["000102", "030405"] and look(s.turned(1, 0, 0)) == ["020100", "050403"] and look(s.turned(0, 1, 0)) == ["030405", "000102"]
    assert look(s.turned(0, 0, 1)) == ["0003", "0104", "0205"]
    assert look(s.cut(1, 0, 2, 2)) == ["0102", "0405"]
    c = W.Shot(4, 3, bytearray(36))
    c.paste(s.cut(1, 0, 2, 2), 2, 1)
    assert look(c) == ["00000000", "00000102", "00000405"] and unpack(c.png()) == (4, 3, bytes(c.rgb))


# ---- the protocol, against a server made of the same table ----

class Server:
    """Answers as a compositor would. Everything it was told is in `calls`."""

    def __init__(self, folder, offers, screens=((8, 4, 1, 0, 0),)):
        self.path = f"{folder}/wayland-9"
        self.offers, self.screens, self.calls, self.held = offers, screens, [], []
        self.listen = socket.socket(socket.AF_UNIX)
        self.listen.bind(self.path)
        self.listen.listen()
        os.environ["WAYLAND_DISPLAY"] = self.path
        self.keymaps, self.alive, self.tops = [], True, {}
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while self.alive:
            try:
                self.sock, _ = self.listen.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(self.sock,), daemon=True).start()

    def serve(self, sock):
        things, buf, fds, self.next = {1: "wl_display"}, b"", [], 0xff000000
        self.things, self.where = things, {}
        while self.alive:
            try:
                data, new, _, _ = socket.recv_fds(sock, 65536, 28)
            except OSError:
                return
            if not data:
                return
            buf += data
            fds += new
            while len(buf) >= 8 and len(buf) >= struct.unpack_from("=I", buf, 4)[0] >> 16:
                number, word = struct.unpack_from("=II", buf)
                body, buf = buf[8:word >> 16], buf[word >> 16:]
                name, kinds = W._TABLE[things[number]][0][word & 0xffff]
                args, at = [], 0
                for k in kinds:
                    if k == "h":
                        args.append(fds.pop(0))
                        continue
                    v = struct.unpack_from("=i" if k in "if" else "=I", body, at)[0]
                    at += 4
                    if k in "s":
                        args.append(body[at:at + v - 1].decode())
                        at += v + -v % 4
                        continue
                    if k == "N":
                        kind = body[at:at + v - 1].decode()
                        at += v + -v % 4
                        version, new_id = struct.unpack_from("=II", body, at)
                        things[new_id] = kind
                        args += [kind, version, new_id]
                        continue
                    if k[0] == "n":
                        things[v] = k[2:]
                    args.append(v)
                self.calls.append((things[number], name, *args))
                getattr(self, f"{things[number]}_{name}", lambda *a: None)(number, *args)
                if name in W.ENDS and number < 0xff000000:
                    try:
                        self.send(1, "delete_id", number)
                    except OSError:
                        return

    def packet(self, number, event, *args):
        n, kinds = next((n, k) for n, (e, k) in enumerate(W._TABLE[self.things[number]][1]) if e == event)
        body = b""
        for k, v in zip(kinds, args):
            if k in "sa":
                raw = v.encode() + b"\0" if k == "s" else v
                body += struct.pack("=I", len(raw)) + raw + bytes(-len(raw) % 4)
            elif k != "h":
                body += struct.pack("=i" if k in "if" else "=I", v)
        return struct.pack("=II", number, (len(body) + 8) << 16 | n) + body

    def send(self, number, event, *args, fds=()):
        data = self.packet(number, event, *args)
        socket.send_fds(self.sock, [data], fds) if fds else self.sock.sendall(data)

    def new(self, kind):
        self.next += 1
        self.things[self.next] = kind
        return self.next

    def stop(self):
        self.alive = False
        self.listen.close()

    # what a compositor does
    def wl_display_get_registry(self, me, new):
        for n, (kind, version) in enumerate(self.offers + [("wl_output", 4)] * len(self.screens)):
            self.send(new, "global", n, kind, version)

    def wl_display_sync(self, me, new):
        # A probe may disconnect as soon as it reads done. Flush both events together.
        self.sock.sendall(self.packet(new, "done", 0) + self.packet(me, "delete_id", new))

    def wl_registry_bind(self, me, n, kind, version, new):
        if kind == "wl_output":
            w, h, scale, x, y = self.screens[n - len(self.offers)]
            self.where[new] = self.screens[n - len(self.offers)]
            for e in (("geometry", x, y, 0, 0, 0, "m", "n", 0), ("mode", 0, 1, 1, 0), ("mode", 1, w, h, 60000), ("scale", scale), ("name", f"OUT-{n - len(self.offers)}"), ("done",)):
                self.send(new, *e)
        elif kind == "zwlr_foreign_toplevel_manager_v1":
            self.manager = new
            for title in ("one", "two"):
                self.top(title)
        elif kind == "ext_foreign_toplevel_list_v1":
            t = self.new("ext_foreign_toplevel_handle_v1")
            self.send(new, "toplevel", t)
            for e in (("title", "files"), ("app_id", "com.system76.CosmicFiles"), ("identifier", "x"), ("done",)):
                self.send(t, *e)

    def top(self, title):
        t = self.new("zwlr_foreign_toplevel_handle_v1")
        self.tops[t] = set()
        self.send(self.manager, "toplevel", t)
        self.send(t, "title", title)
        self.send(t, "app_id", "org.App")
        self.state(t)

    def state(self, t):
        self.send(t, "state", b"".join(struct.pack("=I", n) for n in self.tops[t]))
        self.send(t, "done")

    def zwlr_foreign_toplevel_handle_v1_activate(self, me, seat):
        for t in self.tops:
            self.tops[t] -= {2}
            if t == me:
                self.tops[t] |= {2}
            self.state(t)

    def zwlr_foreign_toplevel_handle_v1_set_minimized(self, me):
        self.tops[me] = {1}
        self.state(me)

    def zwlr_foreign_toplevel_handle_v1_unset_minimized(self, me):
        self.tops[me] -= {1}
        self.state(me)

    def zwlr_foreign_toplevel_handle_v1_close(self, me):
        del self.tops[me]
        self.send(me, "closed")

    def zcosmic_toplevel_info_v1_get_cosmic_toplevel(self, me, new, ext):
        self.cosmic = new
        o = next(n for n, k in self.things.items() if k == "wl_output")
        self.send(new, "geometry", o, 1, 2, 3, 2)
        self.send(new, "state", struct.pack("=I", 2))

    def zcosmic_toplevel_manager_v1_set_maximized(self, me, top):
        self.send(top, "state", struct.pack("=II", 0, 2))

    def wl_shm_create_pool(self, me, new, fd, size):
        self.pool = fd

    def wl_shm_pool_create_buffer(self, me, new, at, w, h, stride, kind):
        self.buffer = w, h, stride

    def paint(self, output):
        w, h, stride = self.buffer
        x0 = self.where[output][3]
        os.pwrite(self.pool, b"".join(struct.pack("<I", (x0 + x) << 16 | y) for y in range(h) for x in range(w)), 0)

    def zwlr_screencopy_manager_v1_capture_output(self, me, new, cursor, output):
        self.shown = output
        w, h, *_ = self.where[output]
        self.send(new, "buffer", 1, w, h, w * 4)
        self.send(new, "linux_dmabuf", 1, w, h)
        self.send(new, "buffer_done")

    def zwlr_screencopy_frame_v1_copy(self, me, buffer):
        self.paint(self.shown)
        self.send(me, "flags", 0)
        self.send(me, "ready", 0, 0, 0)

    def ext_output_image_capture_source_manager_v1_create_source(self, me, new, output):
        self.shown = output

    def ext_image_copy_capture_manager_v1_create_session(self, me, new, source, options):
        w, h, *_ = self.where[self.shown]
        for e in (("buffer_size", w, h), ("dmabuf_device", b"12345678"), ("shm_format", 0x99999999), ("shm_format", 1), ("done",)):
            self.send(new, *e)

    def ext_image_copy_capture_frame_v1_capture(self, me):
        self.paint(self.shown)
        self.send(me, "transform", 0)
        self.send(me, "ready")

    def zwp_virtual_keyboard_v1_keymap(self, me, kind, fd, size):
        self.keymaps.append(os.pread(fd, size, 0).decode())
        os.close(fd)


HANDS = [("wl_seat", 7), ("zwp_virtual_keyboard_manager_v1", 1), ("zwlr_virtual_pointer_manager_v1", 2)]
TWO = ((8, 4, 1, 0, 0), (6, 4, 2, 8, 0))


@pytest.fixture
def serve(folder, monkeypatch):
    made = []
    monkeypatch.setenv("WAYLAND_DISPLAY", "none")

    def go(offers, screens=((8, 4, 1, 0, 0),)):
        made.append(Server(folder, offers, screens))
        return made[-1]
    yield go
    for s in made:
        s.stop()


@pytest.mark.parametrize("offers", ([("wl_shm", 1), ("zwlr_screencopy_manager_v1", 3)], [("wl_shm", 1), ("ext_output_image_capture_source_manager_v1", 1), ("ext_image_copy_capture_manager_v1", 1)]))
def test_a_picture_of_two_screens(serve, offers):
    serve(offers, TWO)
    way = W.Wayland()
    assert way.layout().screens() == [("OUT-0", Rect(0, 0, 8, 4), 1), ("OUT-1", Rect(16, 0, 6, 4), 2)]
    w, h, rgb = unpack(way.picture())
    assert (w, h) == (22, 4)
    dot = lambda x, y: tuple(rgb[(y * w + x) * 3:(y * w + x) * 3 + 3])    # noqa: E731
    assert dot(7, 3) == (7, 0, 3) and dot(9, 1) == (0, 0, 0) and dot(16, 2) == (8, 0, 2) and dot(21, 0) == (13, 0, 0)
    assert unpack(way.picture(Rect(17, 1, 2, 2))) == (2, 2, bytes((9, 0, 1, 10, 0, 1, 9, 0, 2, 10, 0, 2)))
    with pytest.raises(Trouble):
        way.picture(Rect(500, 500, 5, 5))
    before = way.next
    for _ in range(5):
        way.picture(Rect(0, 0, 2, 2))
    assert way.next <= before + 2                        # numbers are used again
    way.close()


def test_hands_say_what_the_protocol_wants(serve):
    s = serve(HANDS, TWO)
    assert H.WlrHands.here()
    s.calls.clear()
    h = H.WlrHands()
    h.key("ctrl+shift+s")
    said = [c[2:] if c[1] != "key" else c[3:] for c in s.calls if c[1] in ("key", "modifiers")][1:]
    assert said == [(29, 1), (4, 0, 0, 0), (42, 1), (5, 0, 0, 0), (31, 1), (31, 0), (42, 0), (4, 0, 0, 0), (29, 0), (0, 0, 0, 0)]
    n = len(s.calls)
    h.type("aß!")
    assert "0xdf" in s.keymaps[-1] and not [c for c in s.calls[n:] if c[1] == "key" and c[3] == 42]
    n = len(s.calls)
    h.click(16, 0)                                       # the first pixel of the second screen, which is twice as fine
    at = [c for c in s.calls[n:] if c[1] == "motion_absolute"][-1]
    assert at[3] / at[5] == pytest.approx(8.25 / 11, abs=1e-6) and at[4] / at[6] == pytest.approx(.25 / 4, abs=1e-6)
    assert [c[3:] for c in s.calls[n:] if c[1] == "button"] == [(0x110, 1), (0x110, 0)]

    class Stop(Exception):
        pass

    def stop():
        if any(c[1] == "button" for c in s.calls[n:]):
            raise Stop
    n, h.check = len(s.calls), stop
    with pytest.raises(Stop):
        h.drag([(0, 0), (7, 3)], 5)
    h.check = lambda: None
    h.way.roundtrip()
    assert [c[3:] for c in s.calls[n:] if c[1] == "button"] == [(0x110, 1), (0x110, 0)]      # what went down came up again
    h.close()


def test_hands_come_back_after_the_desktop_was_started_anew(serve):
    s = serve(HANDS)
    h = H.WlrHands()
    h.key("a")
    s.sock.shutdown(socket.SHUT_RDWR)
    time.sleep(.05)
    h.key("b")
    assert [c[3] for c in s.calls if c[1] == "key"] == [30, 30, 48, 48]
    h.close()


def test_a_long_text_is_cut_where_the_keys_run_out():
    text = "".join(chr(0x410 + n % 64) + " a\n" for n in range(300)) + "🎉"
    parts = H.pieces(text)
    assert "".join(p for p, _ in parts) == text and len(parts) > 1
    for part, keys in parts:
        used = [keys[c] for c in set(part)]
        assert len(used) == len(set(used)) and keys["\n"] == 28 and keys.get("a", 30) == 30 and max(used) < 248
    assert H.pieces("") == []


def test_the_keymaps_are_good():
    from ctypes import CDLL, c_char_p, c_int, c_uint32, c_void_p
    try:
        x = CDLL("libxkbcommon.so.0")
    except OSError:
        pytest.skip("no libxkbcommon")
    x.xkb_context_new.restype = x.xkb_keymap_new_from_string.restype = x.xkb_state_new.restype = c_void_p
    x.xkb_keymap_new_from_string.argtypes = [c_void_p, c_char_p, c_int, c_int]
    x.xkb_state_new.argtypes, x.xkb_state_key_get_utf32.argtypes = [c_void_p], [c_void_p, c_uint32]
    ctx = x.xkb_context_new(0)
    from terp.hands import combo
    for part, keys in H.pieces("Grüße, Привет, 日本 👋🏽 ñ € Ω ฿"):
        m = x.xkb_keymap_new_from_string(ctx, H.layout_text({code: (combo.keysym_of_char(c),) for c, code in keys.items()}).encode(), 1, 0)
        assert m
        state = x.xkb_state_new(m)
        assert all(chr(x.xkb_state_key_get_utf32(state, code + 8)) == {"\n": "\r"}.get(c, c) for c, code in keys.items())
    assert x.xkb_keymap_new_from_string(ctx, H.layout_text(H._plain()).encode(), 1, 0)


def test_a_silent_desktop_does_not_hang(serve, monkeypatch):
    s = serve(HANDS)
    way = W.Wayland(patience=.3)
    s.wl_display_sync = lambda *a: None
    t = time.monotonic()
    with pytest.raises(Trouble):
        way.roundtrip()
    assert time.monotonic() - t < 1
    way.close()
    with pytest.raises(W.Lost):
        way.roundtrip()
    monkeypatch.delenv("WAYLAND_DISPLAY")
    with pytest.raises(W.Lost):
        W.Wayland()
    assert not H.WlrHands.here() and not Wlr.here()


def test_a_taskbar_desktop(serve):
    s = serve([("wl_seat", 7), ("zwlr_foreign_toplevel_manager_v1", 3)])
    assert Wlr.here()
    d = Wlr()
    assert {w.title for w in d.windows()} == {"one", "two"}
    one = next(w for w in d.windows() if w.title == "one")
    assert one.bundle == "org.app" and one.frame is None and not one.current
    d.activate(one.handle)
    assert d.windows()[0].title == "one" and d.windows()[0].current
    d.act(one.handle, "minimize")
    w = next(w for w in d.windows() if w.title == "one")
    assert w.minimized and not w.current and d.windows()[-1].title == "one"
    d.act(one.handle, "restore")
    assert d.windows()[0].title == "one"
    for what in ("left half", "other screen", "dance"):
        with pytest.raises(Trouble):
            d.act(one.handle, what)
    d.act(one.handle, "close")
    assert [w.title for w in d.windows()] == ["two"]
    with pytest.raises(Trouble):
        d.activate(one.handle)
    s.top("three")
    assert "three" in {w.title for w in d.windows()}
    s.sock.shutdown(socket.SHUT_RDWR)                    # started anew: it connects again
    time.sleep(.05)
    assert {w.title for w in d.windows()} == {"one", "two"}
    d.close()


def test_cosmic(serve):
    serve([("wl_seat", 7), ("zcosmic_toplevel_info_v1", 3), ("zcosmic_toplevel_manager_v1", 4), ("ext_foreign_toplevel_list_v1", 1)])
    assert Wlr.here()
    d = Wlr()
    (w,) = d.windows()
    assert (w.title, w.bundle, w.current, w.frame) == ("files", "com.system76.cosmicfiles", True, Rect(1, 2, 3, 2))
    d.act(w.handle, "maximize")
    d.close()


# ---- Hyprland ----

class Hypr:
    """As hyprctl's documentation shows it. `lua`: with a configuration in Lua, where the old words are an error."""

    def __init__(self, folder, lua=False):
        self.lua, self.said, self.front = lua, [], "0xaaa"
        space = {"id": 1, "name": "1"}
        self.monitors = [
            {"id": 0, "name": "eDP-1", "width": 2880, "height": 1800, "x": 0, "y": 0, "activeWorkspace": space, "reserved": [0, 30, 0, 0], "scale": 1.5, "transform": 0, "focused": True, "disabled": False},
            {"id": 1, "name": "DP-1", "width": 1920, "height": 1080, "x": 1920, "y": 0, "activeWorkspace": {"id": 2, "name": "web"}, "reserved": [0, 0, 0, 0], "scale": 1.0, "transform": 0, "focused": False, "disabled": False}]
        self.clients = [{"address": a, "mapped": True, "hidden": False, "at": at, "size": size, "workspace": dict(space), "floating": f, "monitor": 0, "class": c, "title": t, "initialClass": c, "pid": p, "fullscreen": 0, "focusHistoryID": h}
                        for a, at, size, f, c, t, p, h in (("0xbbb", [960, 40], [950, 1150], False, "firefox", "News", 12, 1), ("0xaaa", [10, 40], [940, 1150], False, "Kitty", "sh, \"x\"", 11, 0), ("0xccc", [100, 100], [400, 300], True, "terppilot", "Terp", 13, 2))]
        at = f"{folder}/hypr/abc_1"
        os.makedirs(at)
        self.listen = socket.socket(socket.AF_UNIX)
        self.listen.bind(at + "/.socket.sock")
        self.listen.listen()
        os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = "abc_1"
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                s, _ = self.listen.accept()
            except OSError:
                return
            text = s.recv(65536).decode()
            s.sendall((self.answer(text)).encode())
            s.close()

    def answer(self, text):
        if text.startswith("j/"):
            what = text[2:]
            return json.dumps({"version": {"tag": "v0.54"}, "monitors": self.monitors, "clients": self.clients, "activewindow": next((c for c in self.clients if c["address"] == self.front), {})}[what])
        self.said.append(text.removeprefix("dispatch "))
        text = self.said[-1]
        if self.lua != text.startswith("hl.dsp."):
            return "error: expected something else" if self.lua else "Invalid dispatcher"
        c = next(c for c in self.clients if c["address"] in text or "0x" not in text and c["address"] == self.front)      # fullscreenstate means the one in front
        num = lambda k: int(__import__("re").search(k + r" = (-?\d+)", text)[1])          # noqa: E731
        if text.startswith(("focuswindow", "hl.dsp.focus")):
            self.front = c["address"]
        elif text.startswith("setfloating") or "float(" in text and "enable" in text:
            c["floating"] = True
        elif text.startswith("settiled") or "float(" in text:
            c["floating"] = False
        elif text.startswith("resizewindowpixel"):
            c["size"] = [int(v) for v in text.split(",")[0].split()[2:]]
        elif text.startswith("movewindowpixel"):
            c["at"] = [int(v) for v in text.split(",")[0].split()[2:]]
        elif "resize(" in text:
            c["size"] = [num("x"), num("y")]
        elif "move(" in text and "workspace" not in text:
            c["at"] = [num("x"), num("y")]
        elif text.startswith("movetoworkspace"):
            c["workspace"]["name"] = text.split(" ", 1)[1].split(",")[0].removeprefix("name:")
        elif "move(" in text:
            c["workspace"]["name"] = text.split('workspace = "')[1].split('"')[0]
        elif "fullscreen" in text:
            c["fullscreen"] = num("internal") if self.lua else int(text.split()[1])
        elif "close" in text:
            self.clients.remove(c)
        return "ok"


@pytest.mark.parametrize("lua", (False, True))
def test_hyprland(folder, monkeypatch, lua):
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "")
    assert not Hyprland.here()
    s = Hypr(folder, lua)
    assert Hyprland.here()
    d = Hyprland()
    assert d.screens() == [("eDP-1", Rect(0, 0, 2880, 1800), 1.5), ("DP-1", Rect(2880, 0, 1920, 1080), 1.0)]
    ws = d.windows()
    assert [(w.number, w.app, w.current, w.pid) for w in ws] == [(1, "Kitty", True, 11), (2, "firefox", False, 12)]       # Terp's own is left out
    assert ws[0].frame == Rect(15, 60, 1410, 1725) and ws[0].title == 'sh, "x"'
    fox = ws[1].handle
    d.activate(fox)
    assert d.windows()[0].handle or s.front == fox
    d.act(fox, "left half")
    c = s.clients[0]
    assert c["at"] == [0, 30] and c["size"] == [960, 1170] and c["floating"]          # under the bar
    d.act(fox, "restore")
    assert not c["floating"]
    d.move(fox, Rect(150, 300, 1500, 900))
    assert c["at"] == [100, 200] and c["size"] == [1000, 600] and next(w for w in d.windows() if w.handle == fox).frame == Rect(150, 300, 1500, 900)
    d.act(fox, "minimize")
    assert c["workspace"]["name"] == "special:terp" and d.windows()[-1].minimized
    d.activate(fox)
    assert c["workspace"]["name"] == "1" and not any(w.minimized for w in d.windows())
    d.act(fox, "fullscreen")
    assert c["fullscreen"] == 2
    d.act(fox, "leave fullscreen")
    d.act(fox, "maximize")
    assert c["fullscreen"] == 1
    d.act(fox, "restore")
    assert c["fullscreen"] == 0
    d.act(fox, "other screen")
    assert c["workspace"]["name"] == "web" and c["at"][0] >= 1920
    with pytest.raises(Trouble):
        d.act(fox, "dance")
    d.act(fox, "close")
    with pytest.raises(Trouble):
        d.activate(fox)
    assert (d.lua is True) == lua
    s.listen.close()


@pytest.mark.parametrize("floated", (True, False))
def test_hyprland_rejected_change_preserves_restore(monkeypatch, floated):
    # A dispatcher may say "ok" even when a window stays too large or never tiles.
    d = Hyprland("unused")
    c = dict(address="0xabc", floating=True, at=[40, 50], size=[1200, 800])
    d.before["0xabc"] = (floated, (40, 50, 400, 300))
    monkeypatch.setattr(d, "_client", lambda handle: c)
    monkeypatch.setattr(d, "_ask", lambda text: "ok")
    monkeypatch.setattr(d, "_until", lambda handle, check: check(d._client(handle)))
    with pytest.raises(Trouble):
        d.act("0xabc", "restore")
    c["size"] = [400, 300]
    c["floating"] = floated
    d.act("0xabc", "restore")
    assert "0xabc" not in d.before


# ---- sway without sway: only what cannot be seen in lab/wlr_live.py ----

def test_i3_ipc(folder, monkeypatch):
    tree = {"id": 1, "type": "root", "focus": [2], "nodes": [{"id": 2, "type": "output", "name": "o", "focus": [3], "nodes": [
        {"id": 3, "type": "workspace", "name": "1", "rect": dict(x=0, y=0, width=1920, height=1080), "focus": [6, 5], "floating_nodes": [], "nodes": [
            {"id": 5, "type": "con", "pid": None, "window": 77, "name": "xterm", "window_properties": {"class": "XTerm", "instance": "xterm"}, "rect": dict(x=0, y=0, width=960, height=1080), "window_rect": dict(x=2, y=20, width=956, height=1058), "nodes": [], "floating_nodes": []},
            {"id": 6, "type": "con", "focused": True, "pid": 9, "app_id": "foot", "name": None, "rect": dict(x=960, y=0, width=960, height=1080), "window_rect": dict(x=0, y=0, width=0, height=0), "nodes": [], "floating_nodes": []}]}]}]}
    outs = [{"name": "o", "active": True, "primary": True, "rect": dict(x=0, y=0, width=1920, height=1080)}, {"name": "xroot-0", "active": False, "rect": dict(x=0, y=0, width=0, height=0)}]
    said, listen = [], socket.socket(socket.AF_UNIX)
    listen.bind(folder + "/i3.sock")
    listen.listen()

    def run():
        while True:
            try:
                s, _ = listen.accept()
            except OSError:
                return
            while head := s.recv(14):
                n, kind = struct.unpack_from("=II", head, 6)
                text = s.recv(n).decode() if n else ""
                said.append((kind, text))
                raw = json.dumps({0: [{"success": "kill" in text}], 1: [], 3: outs, 4: tree, 7: {"human_readable": "4.23", "loaded_config_file_name": "/home" "/x/.config/i3/config"}}[kind]).encode()
                s.sendall(b"i3-ipc" + struct.pack("=II", len(raw), kind) + raw)
                if text == "bye":
                    break
            s.close()
    threading.Thread(target=run, daemon=True).start()
    assert not Sway.here()
    monkeypatch.setenv("I3SOCK", folder + "/i3.sock")
    assert Sway.here()
    d = Sway()
    assert d.name == "i3" and d.screens() == [("o", Rect(0, 0, 1920, 1080), 1.0)]
    a, b = d.windows()
    assert (a.app, a.current, a.title, a.frame) == ("foot", True, "", Rect(960, 0, 960, 1080)) and (b.app, b.bundle, b.frame) == ("XTerm", "xterm", Rect(2, 20, 956, 1058))
    d.act(b.handle, "close")
    assert said[-1] == (0, "[con_id=5] kill")
    with pytest.raises(Trouble):
        d.act(b.handle, "minimize")
    with pytest.raises(Trouble):
        d.activate(99)
    d.close()
    listen.shutdown(socket.SHUT_RDWR)
    listen.close()
    with pytest.raises(Trouble):
        d.windows()
    assert quoted('a"b\\') == '"a\\"b\\\\"'


def test_a_line_with_emoji_is_pasted_in_chromium(serve, monkeypatch):
    s = serve(HANDS)
    lent = []
    import terp.clipboard
    monkeypatch.setattr(terp.clipboard, "lend", lent.append)
    h = H.WlrHands()
    h.wide = False
    h.type("ä\nhi 🎉")
    assert lent == ["hi 🎉"] and [c[3] for c in s.calls if c[1] == "key" and c[4]][-3:] == [28, 29, 47]      # enter, ctrl+v
    h.wide, n = True, len(s.calls)
    h.type("🎉")
    assert len(lent) == 1 and len([c for c in s.calls[n:] if c[1] == "key"]) == 2
    h.close()
    assert H.chromium("Slack", 0) and H.chromium("google-chrome", 0) and not H.chromium("org.mozilla.firefox", 0) and not H.chromium("foot", os.getpid())


def test_many_threads_on_one_connection(serve):
    serve([("wl_seat", 7), ("zwlr_foreign_toplevel_manager_v1", 3)])
    d, wrong = Wlr(), []

    def work():
        try:
            for _ in range(40):
                assert len(d.windows()) == 2
        except Exception as e:
            wrong.append(e)
    t0, all_ = time.monotonic(), [threading.Thread(target=work) for _ in range(5)]
    [t.start() for t in all_]
    [t.join(10) for t in all_]
    assert not wrong and time.monotonic() - t0 < 5
    d.close()
