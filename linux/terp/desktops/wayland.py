"""A small Wayland client in plain Python: the socket, the registry, calls, events and file descriptors, each with a time limit. On top of it what the
wlroots desktops need: where the screens are, pictures of them, and the clipboard. No Wayland library, no wtype, no grim.

Places. Wayland counts in logical pixels, TerpPilot in real ones. `Layout` turns one into the other: every screen is as large as its real pixels, and starts
at its logical corner times the largest scale of all screens. With one scale everywhere that is exact; with several no screens overlap, there are only gaps.
"""
from __future__ import annotations

import mmap
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import zlib
from typing import Any, Callable, NamedTuple

from ..core import Rect, Trouble

# name: (calls, events), in the order of their numbers. i int, u uint, f fixed, s string, o object, a array, h file descriptor, n:x a new object, N a new one of any kind
PROTOCOLS: dict[str, tuple[str, str]] = {
    "wl_display": ("sync(n:wl_callback) get_registry(n:wl_registry)", "error(ous) delete_id(u)"),
    "wl_registry": ("bind(uN)", "global(usu) global_remove(u)"),
    "wl_callback": ("", "done(u)"),
    "wl_shm": ("create_pool(n:wl_shm_pool,hi)", "format(u)"),
    "wl_shm_pool": ("create_buffer(n:wl_buffer,iiiiu) destroy() resize(i)", ""),
    "wl_buffer": ("destroy()", "release()"),
    "wl_seat": ("get_pointer(n:wl_pointer) get_keyboard(n:wl_keyboard) get_touch(n:wl_touch) release()", "capabilities(u) name(s)"),
    "wl_output": ("release()", "geometry(iiiiissi) mode(uiii) done() scale(i) name(s) description(s)"),
    "zxdg_output_manager_v1": ("destroy() get_xdg_output(n:zxdg_output_v1,o)", ""),
    "zxdg_output_v1": ("destroy()", "logical_position(ii) logical_size(ii) done() name(s) description(s)"),
    "zwp_virtual_keyboard_manager_v1": ("create_virtual_keyboard(o,n:zwp_virtual_keyboard_v1)", ""),
    "zwp_virtual_keyboard_v1": ("keymap(uhu) key(uuu) modifiers(uuuu) destroy()", ""),
    "zwlr_virtual_pointer_manager_v1": ("create_virtual_pointer(o,n:zwlr_virtual_pointer_v1) destroy() create_virtual_pointer_with_output(oo,n:zwlr_virtual_pointer_v1)", ""),
    "zwlr_virtual_pointer_v1": ("motion(uff) motion_absolute(uuuuu) button(uuu) axis(uuf) frame() axis_source(u) axis_stop(uu) axis_discrete(uufi) destroy()", ""),
    "zwlr_foreign_toplevel_manager_v1": ("stop()", "toplevel(n:zwlr_foreign_toplevel_handle_v1) finished()"),
    "zwlr_foreign_toplevel_handle_v1": ("set_maximized() unset_maximized() set_minimized() unset_minimized() activate(o) close() set_rectangle(oiiii) destroy() set_fullscreen(o) unset_fullscreen()",
                                        "title(s) app_id(s) output_enter(o) output_leave(o) state(a) done() closed() parent(o)"),
    "ext_foreign_toplevel_list_v1": ("stop() destroy()", "toplevel(n:ext_foreign_toplevel_handle_v1) finished()"),
    "ext_foreign_toplevel_handle_v1": ("destroy()", "closed() done() title(s) app_id(s) identifier(s)"),
    "zcosmic_toplevel_info_v1": ("stop() get_cosmic_toplevel(n:zcosmic_toplevel_handle_v1,o)", "toplevel(n:zcosmic_toplevel_handle_v1) finished() done()"),
    "zcosmic_toplevel_handle_v1": ("destroy()", "closed() done() title(s) app_id(s) output_enter(o) output_leave(o) workspace_enter(o) workspace_leave(o) state(a) geometry(oiiii) ext_workspace_enter(o) ext_workspace_leave(o)"),
    "zcosmic_toplevel_manager_v1": ("destroy() close(o) activate(oo) set_maximized(o) unset_maximized(o) set_minimized(o) unset_minimized(o) set_fullscreen(oo) unset_fullscreen(o)", "capabilities(a)"),
    "zwlr_screencopy_manager_v1": ("capture_output(n:zwlr_screencopy_frame_v1,io) capture_output_region(n:zwlr_screencopy_frame_v1,ioiiii) destroy()", ""),
    "zwlr_screencopy_frame_v1": ("copy(o) destroy() copy_with_damage(o)", "buffer(uuuu) flags(u) ready(uuu) failed() damage(uuuu) linux_dmabuf(uuu) buffer_done()"),
    "ext_output_image_capture_source_manager_v1": ("create_source(n:ext_image_capture_source_v1,o) destroy()", ""),
    "ext_image_capture_source_v1": ("destroy()", ""),
    "ext_image_copy_capture_manager_v1": ("create_session(n:ext_image_copy_capture_session_v1,ou) create_pointer_cursor_session(n:ext_image_copy_capture_cursor_session_v1,oo) destroy()", ""),
    "ext_image_copy_capture_session_v1": ("create_frame(n:ext_image_copy_capture_frame_v1) destroy()", "buffer_size(uu) shm_format(u) dmabuf_device(a) dmabuf_format(ua) done() stopped()"),
    "ext_image_copy_capture_frame_v1": ("destroy() attach_buffer(o) damage_buffer(iiii) capture()", "transform(u) damage(iiii) presentation_time(uuu) ready() failed(u)"),
    **{f"{p}_data_control_{k}": tuple(t.replace("@", p) for t in v) for p in ("ext", "zwlr") for k, v in {
        "manager_v1": ("create_data_source(n:@_data_control_source_v1) get_data_device(n:@_data_control_device_v1,o) destroy()", ""),
        "device_v1": ("set_selection(o) destroy() set_primary_selection(o)", "data_offer(n:@_data_control_offer_v1) selection(o) finished() primary_selection(o)"),
        "source_v1": ("offer(s) destroy()", "send(sh) cancelled()"),
        "offer_v1": ("receive(sh) destroy()", "offer(s)")}.items()},
}


def _signature(text: str) -> list[tuple[str, tuple[str, ...]]]:
    out = []
    for name, args in re.findall(r"(\w+)\(([^)]*)\)", text):
        kinds: list[str] = []
        for part in filter(None, args.split(",")):
            kinds += [part] if part.startswith("n:") else list(part)
        out.append((name, tuple(kinds)))
    return out


_TABLE = {name: (_signature(calls), _signature(events)) for name, (calls, events) in PROTOCOLS.items()}
_CALLS = {name: {call: (n, kinds) for n, (call, kinds) in enumerate(t[0])} for name, t in _TABLE.items()}
ENDS = {"destroy", "release"}               # the object is gone after these


class Lost(Trouble):
    """The desktop closed the connection, or there is none."""


class Thing:
    """An object of the protocol. thing.name(...) calls it; thing.on = f gets f("event", args...). A call that makes something new returns it."""

    def __init__(self, way: "Wayland", number: int, kind: str, version: int):
        self.way, self.number, self.kind, self.version = way, number, kind, version
        self.on: Callable[..., None] | None = None
        self.dead = False
        self.data: dict[str, Any] = {}

    def __getattr__(self, call: str) -> Callable[..., Any]:
        if call.startswith("__") or call not in _CALLS[self.kind]:
            raise AttributeError(f"{self.kind} has no {call}")
        return lambda *args: self.way.call(self, call, args)

    def __repr__(self) -> str:
        return f"<{self.kind} {self.number}>"


def address() -> str:
    name = os.environ.get("WAYLAND_DISPLAY") or ""
    if not name:
        raise Lost("there is no Wayland desktop here")
    return name if name.startswith("/") else os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", name)


class Wayland:
    """One connection. Any thread may use it. Nothing in here waits longer than `patience` seconds."""

    def __init__(self, path: str | None = None, patience: float = 3):
        self.patience, self.lock = patience, threading.RLock()
        self.things: dict[int, Thing] = {}
        self.free: list[int] = []
        self.next, self.dead = 2, ""
        self.buffer, self.fds = b"", []
        self.waiting, self.following = 0, False
        self.globals: dict[int, tuple[str, int]] = {}
        self.bound: dict[str, Thing] = {}
        self.outputs: dict[int, Thing] = {}
        self.watch_outputs = False
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(patience)
        try:
            self.sock.connect(path or address())
            self.sock.setblocking(False)
        except (OSError, Lost) as e:
            self.sock.close()
            raise e if isinstance(e, Lost) else Lost("the desktop does not answer") from e
        self.display = self.things[1] = Thing(self, 1, "wl_display", 1)
        self.display.on = self._told
        try:
            self.registry = self.display.get_registry()
            self.registry.on = self._global
            self.roundtrip()
        except BaseException:
            self.close()
            raise

    # ---- the wire ----

    def call(self, thing: Thing, name: str, args: tuple = ()) -> Thing | None:
        number, kinds = _CALLS[thing.kind][name]
        with self.lock:
            if self.dead:
                raise Lost(self.dead)
            if thing.dead:
                return None
            body, fds, made, given = bytearray(), [], None, iter(args)
            for k in kinds:
                if k[0] == "n":
                    made = self._new(k[2:], thing.version)
                    body += struct.pack("=I", made.number)
                elif k == "N":
                    kind, version = next(given), next(given)
                    made = self._new(kind, version)
                    raw = kind.encode() + b"\0"
                    body += struct.pack("=I", len(raw)) + raw + bytes(-len(raw) % 4) + struct.pack("=II", version, made.number)
                else:
                    v = next(given)
                    if k == "h":
                        fds.append(v)
                    elif k == "s":
                        raw = v.encode() + b"\0"
                        body += struct.pack("=I", len(raw)) + raw + bytes(-len(raw) % 4)
                    elif k == "a":
                        body += struct.pack("=I", len(v)) + v + bytes(-len(v) % 4)
                    elif k == "o":
                        body += struct.pack("=I", v.number if v else 0)
                    elif k == "f":
                        body += struct.pack("=i", round(v * 256))
                    else:
                        body += struct.pack("=i" if k == "i" else "=I", v if k == "i" else v & 0xffffffff)
            self._send(struct.pack("=II", thing.number, (len(body) + 8) << 16 | number) + body, fds)
            if name in ENDS:
                thing.dead, thing.on = True, None
            return made

    def _new(self, kind: str, version: int) -> Thing:
        number = self.free.pop() if self.free else self.next
        if number == self.next:
            self.next += 1
        self.things[number] = t = Thing(self, number, kind, version)
        return t

    def _send(self, data: bytes, fds: list[int]) -> None:
        end = time.monotonic() + self.patience
        while data:
            try:
                sent = socket.send_fds(self.sock, [data], fds, socket.MSG_NOSIGNAL) if fds else self.sock.send(data, socket.MSG_NOSIGNAL)
                data, fds = data[sent:], []
            except (BlockingIOError, InterruptedError):
                left = end - time.monotonic()
                if left <= 0 or not select.select([], [self.sock], [], left)[1]:
                    self._broke("the desktop does not answer")
            except OSError:
                self._broken_pipe()

    def _broken_pipe(self) -> None:
        try:                                    # what it said last tells why
            self._read()
        except Lost:
            raise
        self._broke("the desktop closed the connection")

    def _broke(self, why: str) -> None:
        self.dead = self.dead or why
        raise Lost(self.dead)

    def _read(self) -> bool:
        """Takes what has come, without waiting."""
        some = False
        while not self.dead:
            try:
                data, fds, _, _ = socket.recv_fds(self.sock, 65536, 28)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                data, fds = b"", []
            self.fds += fds
            if not data:
                self._broke("the desktop closed the connection")
            self.buffer += data
            some = True
            self._dispatch()
        return some

    def _dispatch(self) -> None:
        at, buf = 0, self.buffer
        while len(buf) - at >= 8:
            number, word = struct.unpack_from("=II", buf, at)
            size = word >> 16
            if size < 8:
                self._broke("the desktop sent something that makes no sense")
            if len(buf) - at < size:
                break
            self._event(number, word & 0xffff, buf[at + 8:at + size])
            at += size
        self.buffer = buf[at:]

    def _event(self, number: int, code: int, body: bytes) -> None:
        thing = self.things.get(number)
        if not thing or code >= len(_TABLE[thing.kind][1]):
            return
        name, kinds = _TABLE[thing.kind][1][code]
        args, at = [], 0
        for k in kinds:
            if k == "h":
                args.append(self.fds.pop(0) if self.fds else -1)
                continue
            (v,) = struct.unpack_from("=i" if k in "if" else "=I", body, at)
            at += 4
            if k in "sa":
                raw = body[at:at + v]
                at += v + -v % 4
                v = raw[:-1].decode("utf-8", "replace") if k == "s" else raw
            elif k == "o":
                v = self.things.get(v) if v else None
            elif k == "f":
                v = v / 256
            elif k[0] == "n":
                new = Thing(self, v, k[2:], thing.version)
                new.dead = False
                self.things[v] = v = new
            args.append(v)
        if thing.on:
            thing.on(name, *args)
        else:                                   # nobody wants it: do not keep what came along
            for k, v in zip(kinds, args):
                if k == "h" and v >= 0:
                    os.close(v)

    def _told(self, event: str, *a: Any) -> None:
        if event == "delete_id":
            if self.things.pop(a[0], None):
                self.free.append(a[0])
        else:
            self._broke(f"the desktop refused something ({a[0].kind if a[0] else 'unknown'}, {a[1]}: {a[2][:120]})")

    def wait(self, until: Callable[[], Any], seconds: float | None = None) -> bool:
        """Reads until this is true, or the time is over."""
        end = time.monotonic() + (self.patience if seconds is None else seconds)
        self.waiting += 1
        try:
            while True:
                with self.lock:
                    self._read()
                    if self.dead:
                        raise Lost(self.dead)
                    if until():
                        return True
                left = end - time.monotonic()
                if left <= 0:
                    return False
                select.select([self.sock], [], [], min(left, .05))
        except (ValueError, OSError) as e:
            raise Lost(self.dead or "the connection to the desktop is closed") from e
        finally:
            self.waiting -= 1

    def roundtrip(self, seconds: float | None = None) -> None:
        """Until the desktop has done everything asked of it so far."""
        done: list[int] = []
        self.display.sync().on = lambda *a: done.append(1)
        if not self.wait(lambda: done, seconds):
            raise Trouble("the desktop does not answer in time")

    def follow(self) -> None:
        """Keeps reading in the background: for connections that stay open and are told things."""
        if self.following:
            return
        self.following = True

        def run() -> None:
            while not self.dead:
                try:
                    if self.waiting:
                        time.sleep(.01)
                    elif select.select([self.sock], [], [], .5)[0]:
                        with self.lock:
                            self._read()
                except (Trouble, OSError, ValueError):
                    break
            self.following = False
        threading.Thread(target=run, name="wayland", daemon=True).start()

    def close(self) -> None:
        with self.lock:
            self.dead = self.dead or "the connection to the desktop is closed"
            fds, self.fds = self.fds, []
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
        for fd in fds:
            os.close(fd)

    # ---- what the desktop offers ----

    def _global(self, event: str, *a: Any) -> None:
        if event == "global":
            self.globals[a[0]] = (a[1], a[2])
            if a[1] == "wl_output" and self.watch_outputs:
                self._output(a[0], a[2])
        else:
            kind = self.globals.pop(a[0], ("", 0))[0]
            if o := self.outputs.pop(a[0], None):
                o.on = None
            elif kind in self.bound and kind not in {k for k, _ in self.globals.values()}:
                self.bound.pop(kind)

    def has(self, kind: str) -> bool:
        return any(k == kind for k, _ in list(self.globals.values()))

    def bind(self, kind: str, version: int = 1) -> Thing:
        """The one object of this kind. `version`: the newest one that is understood here."""
        with self.lock:
            if t := self.bound.get(kind):
                return t
            for number, (k, v) in self.globals.items():
                if k == kind:
                    t = self.bound[kind] = self.registry.bind(number, kind, min(v, version))
                    return t
        raise Trouble("this desktop does not offer that to other programs")

    @property
    def seat(self) -> Thing:
        return self.bind("wl_seat", 1)

    # ---- the screens ----

    def _output(self, number: int, version: int) -> None:
        o = self.outputs[number] = self.registry.bind(number, "wl_output", min(version, 4))
        d = o.data
        d.update(name=f"screen {len(self.outputs)}", at=(0, 0), mode=(0, 0), transform=0, whole=1)

        def told(event: str, *a: Any) -> None:
            if event == "geometry":
                d["at"], d["transform"] = (a[0], a[1]), a[7]
            elif event == "mode" and a[0] & 1:
                d["mode"] = a[1], a[2]
            elif event == "scale":
                d["whole"] = a[0]
            elif event == "name":
                d["name"] = a[0]
            elif event == "logical_position":
                d["logical_at"] = a
            elif event == "logical_size":
                d["logical"] = a
        o.on = told
        if self.has("zxdg_output_manager_v1"):
            self.bind("zxdg_output_manager_v1", 3).get_xdg_output(o).on = told

    def layout(self) -> "Layout":
        """The screens as they are now."""
        with self.lock:
            fresh = not self.watch_outputs
            if fresh:
                self.watch_outputs = True
                for n, (k, v) in list(self.globals.items()):
                    if k == "wl_output":
                        self._output(n, v)
        if fresh:
            self.roundtrip()
        with self.lock:
            self._read()
            outs = []
            for o in self.outputs.values():
                d = o.data
                w, h = d["mode"][::-1] if d["transform"] & 1 else d["mode"]
                if w and h:
                    lw, lh = d.get("logical") or (w / d["whole"], h / d["whole"])
                    lx, ly = d.get("logical_at") or d["at"]
                    outs.append(Output(d["name"], (lx, ly, lw, lh), (w, h), nice(w / lw if lw else 1), d["transform"], o))
        if not outs:
            raise Trouble("no screen is switched on")
        return Layout(outs)

    # ---- pictures ----

    def _buffer(self, kind: int, w: int, h: int, stride: int) -> tuple[Thing, mmap.mmap]:
        size = stride * h
        if not 0 < size < 1 << 30:
            raise Trouble("the picture of the screen has an impossible size")
        fd = os.memfd_create("terp", os.MFD_CLOEXEC)
        try:
            os.ftruncate(fd, size)
            mem = mmap.mmap(fd, size)
            pool = self.bind("wl_shm").create_pool(fd, size)
        finally:
            os.close(fd)
        b = pool.create_buffer(0, w, h, stride, kind)
        pool.destroy()
        return b, mem

    def grab(self, out: "Output") -> "Shot":
        """One screen, in its real pixels, turned the way people see it."""
        if self.has("zwlr_screencopy_manager_v1"):
            return self._screencopy(out)
        if self.has("ext_image_copy_capture_manager_v1") and self.has("ext_output_image_capture_source_manager_v1"):
            return self._copy_capture(out)
        raise Trouble("this desktop does not let other programs take pictures")

    def _screencopy(self, out: "Output") -> "Shot":
        frame = self.bind("zwlr_screencopy_manager_v1", 3).capture_output(0, out.thing)
        got: dict[str, Any] = {}
        frame.on = lambda event, *a: got.setdefault(event, a)
        buffer = mem = None
        try:
            if not self.wait(lambda: "failed" in got or "buffer_done" in got or "buffer" in got and frame.version < 3) or "failed" in got or "buffer" not in got:
                raise Trouble("the screen did not give a picture")
            kind, w, h, stride = got["buffer"]
            buffer, mem = self._buffer(kind, w, h, stride)
            frame.copy(buffer)
            if not self.wait(lambda: "ready" in got or "failed" in got) or "failed" in got:
                raise Trouble("the screen did not give a picture")
            return Shot.read(mem, kind, w, h, stride, out.transform, bool(got.get("flags", (0,))[0] & 1))
        finally:
            self._tidy(frame, buffer, mem)

    def _copy_capture(self, out: "Output") -> "Shot":
        source = self.bind("ext_output_image_capture_source_manager_v1").create_source(out.thing)
        session = self.bind("ext_image_copy_capture_manager_v1").create_session(source, 0)
        got: dict[str, Any] = {"kinds": []}
        session.on = lambda event, *a: got["kinds"].append(a[0]) if event == "shm_format" else got.__setitem__(event, a)
        frame = buffer = mem = None
        try:
            if not self.wait(lambda: "done" in got or "stopped" in got) or "buffer_size" not in got:
                raise Trouble("the screen did not give a picture")
            kind = next((k for k in got["kinds"] if k in _PLACES), None)
            if kind is None:
                raise Trouble("the screen gives its picture in a way I don't know")
            w, h = got["buffer_size"]
            stride = w * (3 if kind in _THREE else 4)
            buffer, mem = self._buffer(kind, w, h, stride)
            frame = session.create_frame()
            told: dict[str, Any] = {}
            frame.on = lambda event, *a: told.__setitem__(event, a)
            frame.attach_buffer(buffer)
            frame.damage_buffer(0, 0, w, h)
            frame.capture()
            if not self.wait(lambda: "ready" in told or "failed" in told) or "failed" in told:
                raise Trouble("the screen did not give a picture")
            return Shot.read(mem, kind, w, h, stride, told.get("transform", (out.transform,))[0], False)
        finally:
            self._tidy(frame, session, source, buffer, mem)

    def _tidy(self, *all_: Any) -> None:
        for t in all_:
            if isinstance(t, mmap.mmap):
                t.close()
            elif t and not self.dead:
                t.destroy()

    def picture(self, area: Rect | None = None) -> bytes:
        """A PNG of this place in real pixels, or of all screens."""
        plan = self.layout()
        area = Rect(*area) if area else plan.whole
        parts = [(o, r) for o in plan.outputs if (r := meet(o.place, area))]
        if not parts:
            raise Trouble("that place is on no screen")
        if len(parts) > 1 or parts[0][1] != area:
            canvas = Shot(area.w, area.h, bytearray(area.w * area.h * 3))
            for o, r in parts:
                canvas.paste(self.grab(o).cut(r.x - o.place.x, r.y - o.place.y, r.w, r.h), r.x - area.x, r.y - area.y)
            return canvas.png()
        o, r = parts[0]
        return self.grab(o).cut(r.x - o.place.x, r.y - o.place.y, r.w, r.h).png()


# ---- real and logical pixels ----

def nice(scale: float) -> float:
    """1.4997 is 1.5: scales come in steps of 1/120, and sizes were rounded to whole pixels."""
    for step in (4, 120):
        s = round(scale * step) / step
        if s and abs(s - scale) < .004:
            return s
    return scale


def meet(a: Rect, b: Rect) -> Rect | None:
    x, y = max(a.x, b.x), max(a.y, b.y)
    w, h = min(a.x + a.w, b.x + b.w) - x, min(a.y + a.h, b.y + b.h) - y
    return Rect(x, y, w, h) if w > 0 and h > 0 else None


class Output:
    def __init__(self, name: str, logical: tuple[float, float, float, float], pixels: tuple[int, int], scale: float, transform: int = 0, thing: Any = None):
        self.name, self.logical, self.pixels, self.scale, self.transform, self.thing = name, logical, pixels, scale, transform, thing
        self.place = Rect(0, 0, *pixels)        # Layout says where


class Layout:
    """All screens. Places outside of this file are real pixels, those the desktop wants are logical ones."""

    def __init__(self, outputs: list[Output]):
        self.outputs = sorted(outputs, key=lambda o: (o.logical[1], o.logical[0]))
        self.x0, self.y0 = min(o.logical[0] for o in outputs), min(o.logical[1] for o in outputs)
        self.x1, self.y1 = max(o.logical[0] + o.logical[2] for o in outputs), max(o.logical[1] + o.logical[3] for o in outputs)
        top = max(o.scale for o in outputs)
        for o in outputs:
            o.place = Rect(round((o.logical[0] - self.x0) * top), round((o.logical[1] - self.y0) * top), *o.pixels)

    @property
    def whole(self) -> Rect:
        return Rect(0, 0, max(o.place.x + o.place.w for o in self.outputs), max(o.place.y + o.place.h for o in self.outputs))

    def at(self, x: float, y: float) -> Output:
        """The screen this place is on, or the nearest one."""
        def far(o: Output) -> float:
            p = o.place
            return max(p.x - x, 0, x - p.x - p.w + 1) ** 2 + max(p.y - y, 0, y - p.y - p.h + 1) ** 2
        return min(self.outputs, key=far)

    def named(self, name: str) -> Output | None:
        return next((o for o in self.outputs if o.name == name), None)

    def logical(self, x: float, y: float, middle: bool = False) -> tuple[float, float]:
        """Real to logical. `middle`: of that pixel, which is what a mouse wants."""
        o, half = self.at(x, y), .5 if middle else 0
        lx, ly, lw, lh = o.logical
        return lx + (x + half - o.place.x) * lw / o.place.w, ly + (y + half - o.place.y) * lh / o.place.h

    def share(self, x: int, y: int) -> tuple[float, float]:
        """How far along all screens this pixel is, 0 to 1. It stays on the screens."""
        o = self.at(x, y)
        x, y = min(max(x, o.place.x), o.place.x + o.place.w - 1), min(max(y, o.place.y), o.place.y + o.place.h - 1)
        lx, ly = self.logical(x, y, True)
        return (lx - self.x0) / (self.x1 - self.x0), (ly - self.y0) / (self.y1 - self.y0)

    def inside(self, x: int, y: int) -> bool:
        return any(o.place.holds(x, y) for o in self.outputs)

    def real(self, x: float, y: float, w: float, h: float) -> Rect:
        """A logical place in real pixels, by the screen that shows most of it."""
        def shown(o: Output) -> float:
            a, b, c, d = o.logical
            sx, sy = min(x + w, a + c) - max(x, a), min(y + h, b + d) - max(y, b)
            return sx * sy if sx > 0 and sy > 0 else min(sx, 0) + min(sy, 0)
        o = max(self.outputs, key=shown)
        a, b, c, d = o.logical
        fx, fy = o.place.w / c, o.place.h / d
        left, up = o.place.x + round((x - a) * fx), o.place.y + round((y - b) * fy)
        return Rect(left, up, o.place.x + round((x + w - a) * fx) - left, o.place.y + round((y + h - b) * fy) - up)

    def unreal(self, r: Rect) -> tuple[int, int, int, int]:
        """The same back, in whole logical pixels."""
        o = self.at(*r.middle)
        lx, ly, lw, lh = o.logical
        fx, fy = lw / o.place.w, lh / o.place.h
        return round(lx + (r.x - o.place.x) * fx), round(ly + (r.y - o.place.y) * fy), max(1, round(r.w * fx)), max(1, round(r.h * fy))

    def screens(self, first: str = "") -> list[tuple[str, Rect, float]]:
        return [(o.name, o.place, o.scale) for o in sorted(self.outputs, key=lambda o: o.name != first)]


PARTS = {"left half": (0, 0, 1 / 2, 1), "right half": (1 / 2, 0, 1 / 2, 1), "top half": (0, 0, 1, 1 / 2), "bottom half": (0, 1 / 2, 1, 1 / 2),
         "left third": (0, 0, 1 / 3, 1), "right third": (2 / 3, 0, 1 / 3, 1), "left two thirds": (0, 0, 2 / 3, 1), "right two thirds": (1 / 3, 0, 2 / 3, 1), "maximize": (0, 0, 1, 1)}


def part(area: tuple[float, float, float, float], what: str) -> tuple[int, int, int, int]:
    x, y, w, h = PARTS[what]
    return round(area[0] + area[2] * x), round(area[1] + area[3] * y), round(area[2] * w), round(area[3] * h)


def ours(pid: int, bundle: str) -> bool:
    """Is it a window of TerpPilot itself?"""
    return pid == os.getpid() or re.split(r"[.\s]", bundle.lower())[-1].startswith("terppilot")


# ---- a picture in memory ----

_XR, _XB, _RG, _BG = (int.from_bytes(s, "little") for s in (b"XR30", b"XB30", b"RG24", b"BG24"))
_AR, _AB, _XB24, _AB24 = (int.from_bytes(s, "little") for s in (b"AR30", b"AB30", b"XB24", b"AB24"))
_THREE = {_RG, _BG}
# format: where red, green and blue begin, in bits. Ten bit formats lose their two lowest
_PLACES = {0: (16, 8, 0), 1: (16, 8, 0), _XB24: (0, 8, 16), _AB24: (0, 8, 16), _XR: (22, 12, 2), _AR: (22, 12, 2), _XB: (2, 12, 22), _AB: (2, 12, 22), _RG: (16, 8, 0), _BG: (0, 8, 16)}


class Shot(NamedTuple):
    """Three bytes for each pixel, row after row."""
    w: int
    h: int
    rgb: bytes | bytearray

    @staticmethod
    def read(mem: Any, kind: int, w: int, h: int, stride: int, transform: int, upside: bool) -> "Shot":
        if kind not in _PLACES:
            raise Trouble("the screen gives its picture in a way I don't know")
        size = 3 if kind in _THREE else 4
        if min(w, h) <= 0 or stride < w * size or len(mem) < stride * h:
            raise Trouble("the picture of the screen has an impossible size")
        import numpy as np
        bits = _PLACES[kind]
        if bits[0] % 8:                         # packed ten-bit channels
            pixels = np.ndarray((h, w), "<u4", mem, strides=(stride, size))
        else:
            pixels = np.ndarray((h, w, size), np.uint8, mem, strides=(stride, size, 1))
        # Turn the view before copying any channels, even for padded rows.
        if upside:
            pixels = pixels[::-1]
        turn = transform & 7
        pixels = Shot._turn(pixels, turn in (1, 2, 4, 7), turn in (2, 3, 6, 7), turn & 1)
        h, w = pixels.shape[:2]
        out = bytearray(w * h * 3)
        rgb = np.frombuffer(out, np.uint8).reshape(h, w, 3)
        for channel, bit in enumerate(bits):
            if bit % 8:
                # The low byte after shifting is the channel. Discard the higher bits.
                np.right_shift(pixels, bit, out=rgb[:, :, channel], casting="unsafe")
            else:
                rgb[:, :, channel] = pixels[:, :, bit // 8]
        return Shot(w, h, out)

    def _pixels(self):
        import numpy as np
        return np.frombuffer(self.rgb, np.uint8).reshape(self.h, self.w, 3)

    @staticmethod
    def _turn(pixels: Any, lr: Any, ud: Any, across: Any):
        if across:
            pixels = pixels.swapaxes(0, 1)
        if lr:
            pixels = pixels[:, ::-1]
        if ud:
            pixels = pixels[::-1]
        return pixels

    @staticmethod
    def _packed(pixels: Any) -> Shot:
        h, w = pixels.shape[:2]
        result = Shot(w, h, bytearray(w * h * 3))
        result._pixels()[:] = pixels
        return result

    def turned(self, lr: Any, ud: Any, across: Any) -> "Shot":
        return self._packed(self._turn(self._pixels(), lr, ud, across))

    def cut(self, x: int, y: int, w: int, h: int) -> "Shot":
        if (x, y, w, h) == (0, 0, self.w, self.h):
            return self
        w, h = min(w, self.w - x), min(h, self.h - y)
        if w <= 0 or h <= 0:
            raise Trouble("that place is on no screen")
        return self._packed(self._pixels()[y:y + h, x:x + w])

    def paste(self, other: "Shot", x: int, y: int) -> None:
        self._pixels()[y:y + other.h, x:x + other.w] = other._pixels()

    def png(self) -> bytes:
        def chunk(name: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
        line, view = self.w * 3, memoryview(self.rgb)
        rows = b"".join(x for y in range(self.h) for x in (b"\0", view[y * line:(y + 1) * line]))
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b"")


def picture(area: Rect | None = None, way: Wayland | None = None) -> bytes:
    """A PNG of this place in real pixels, or of everything. Goes to grim when the desktop's own way fails."""
    mine = way is None
    way = way or Wayland()
    try:
        try:
            return way.picture(area)
        except Lost:
            raise
        except Trouble as e:
            if not shutil.which("grim"):
                raise
            return _grim(way, area, e)
    finally:
        if mine:
            way.close()


def _grim(way: Wayland, area: Rect | None, why: Trouble) -> bytes:
    plan = way.layout()
    where = []
    if area:
        o = plan.at(*Rect(*area).middle)
        x, y, w, h = plan.unreal(Rect(*area))
        where = ["-s", str(o.scale), "-g", f"{x},{y} {w}x{h}"]
    try:
        r = subprocess.run(["grim", "-l", "1", *where, "-"], capture_output=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        raise why from None
    if r.returncode or not r.stdout.startswith(b"\x89PNG"):
        raise why
    return r.stdout


# ---- the clipboard ----

TEXT = ("text/plain;charset=utf-8", "text/plain", "UTF8_STRING", "STRING", "TEXT")
_kept: "Kept | None" = None
_keeping = threading.Lock()


def _control(way: Wayland) -> Thing:
    for p in ("ext", "zwlr"):
        if way.has(f"{p}_data_control_manager_v1"):
            return way.bind(f"{p}_data_control_manager_v1", 1)
    raise Trouble("this desktop does not let other programs use the clipboard")


def _drain(fd: int, seconds: float, most: int = 64 << 20) -> bytes:
    out, end = bytearray(), time.monotonic() + seconds
    try:
        while (left := end - time.monotonic()) > 0 and len(out) < most:
            if not select.select([fd], [], [], left)[0]:
                break
            data = os.read(fd, 65536)
            if not data:
                return bytes(out)
            out += data
    finally:
        os.close(fd)
    raise Trouble("the clipboard did not give its content in time")


def clipboard_all(kinds: tuple[str, ...] | None = None, seconds: float = 1.5) -> dict[str, bytes]:
    """What is copied: {kind: content}. `kinds`: the first of these that is there. None: all of them, to put it back later with clipboard_put()."""
    way = Wayland()
    try:
        device = _control(way).get_data_device(way.seat)
        offers: dict[Thing, list[str]] = {}
        chosen: list[Thing | None] = []

        def told(event: str, *a: Any) -> None:
            if event == "data_offer":
                offers[a[0]] = []
                a[0].on = lambda e, kind: offers[a[0]].append(kind)
            elif event == "selection":
                chosen.append(a[0])
        device.on = told
        way.wait(lambda: chosen, seconds)
        offer = chosen[-1] if chosen else None
        if not offer:
            return {}
        there = offers.get(offer, [])
        want = [k for k in kinds if k in there][:1] if kinds else [k for k in there if k not in ("SAVE_TARGETS", "TIMESTAMP", "TARGETS", "MULTIPLE")]
        out = {}
        for kind in want:
            r, w = os.pipe2(os.O_CLOEXEC)
            try:
                offer.receive(kind, w)
            finally:
                os.close(w)
            out[kind] = _drain(r, seconds)
        return out
    finally:
        way.close()


def clipboard_get(seconds: float = 1.5) -> str:
    """The text that is copied, or "" when there is none."""
    try:
        got = clipboard_all(TEXT, seconds)
    except Lost:
        raise
    except Trouble:
        if not shutil.which("wl-paste"):
            raise
        try:
            r = subprocess.run(["wl-paste", "--no-newline", "--type", "text"], capture_output=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            raise Trouble("the clipboard did not give its content in time") from None
        return r.stdout.decode("utf-8", "replace") if not r.returncode else ""
    return next(iter(got.values()), b"").decode("utf-8", "replace")


class Kept:
    """What was copied here. On Wayland the program that copied hands it out itself, each time somebody pastes."""

    def __init__(self, content: dict[str, bytes]):
        self.content, self.given = content, 0
        self.way = way = Wayland()
        try:
            manager = _control(way)
            source = manager.create_data_source()
            for kind in content:
                source.offer(kind)
            source.on = self._told
            self.device = manager.get_data_device(way.seat)
            self.device.set_selection(source)
            way.roundtrip()
        except BaseException:
            way.close()
            raise
        way.follow()

    def _told(self, event: str, *a: Any) -> None:
        if event == "send":
            self.given += 1
            threading.Thread(target=self._give, args=(a[1], self.content.get(a[0], b"")), daemon=True).start()      # whoever reads slowly holds up nobody
        else:                                   # somebody else copied something
            threading.Thread(target=self.way.close, daemon=True).start()

    @staticmethod
    def _give(fd: int, data: bytes) -> None:
        view, end = memoryview(data), time.monotonic() + 10
        try:
            os.set_blocking(fd, False)
            while view and select.select([], [fd], [], max(0, end - time.monotonic()))[1]:
                view = view[os.write(fd, view[:65536]):]
        except OSError:
            pass
        finally:
            os.close(fd)


def clipboard_put(content: dict[str, bytes]) -> Kept:
    """Copies this in several kinds at once. It lasts as long as this program runs. `.given` counts how often it was pasted."""
    global _kept
    with _keeping:
        kept = Kept(content)
        _kept, old = kept, _kept
    if old:
        old.way.close()
    return kept


def clipboard_set(text: str, stay: bool = True, secret: bool = False) -> None:
    """Copies text. `stay`: also after TerpPilot is closed, where wl-copy is installed. `secret`: clipboard histories shall not keep it."""
    if stay and not secret and shutil.which("wl-copy"):
        # wl-copy goes on in the background and would hold a pipe open, so it gets files
        with tempfile.TemporaryFile() as f:
            f.write(text.encode())
            f.seek(0)
            try:
                if subprocess.run(["wl-copy", "--type", TEXT[0]], stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2).returncode == 0:
                    return
            except (OSError, subprocess.TimeoutExpired):
                pass
    raw = text.encode()
    clipboard_put({**dict.fromkeys(TEXT, raw), **({"x-kde-passwordManagerHint": b"secret"} if secret else {})})
