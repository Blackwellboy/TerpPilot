"""A keyboard and a mouse of its own, made by the kernel: works on every desktop, also where nothing else does.

It needs the right to write to /dev/uinput. packaging/60-terppilot-uinput.rules gives it to whoever sits at the PC. That right is a large one: every
program of that user can then type and click, so this is only used where the desktop has no better way, and the installer asks before it puts the rule there.
Needs no package: the few ioctls are written out here.
"""
from __future__ import annotations

import errno
import fcntl
import os
import struct
import time
from typing import Callable

from ..core import Rect, Trouble
from .base import KeyHands
from .keymap import ask_wayland

DEVICE = "/dev/uinput"
EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
SPAN = 65535                                # the pad of the mouse is this wide and high, and lies over the whole desktop


def _iow(nr: int, size: int) -> int:
    return 1 << 30 | size << 16 | ord("U") << 8 | nr


CREATE, DESTROY, SETUP, ABS_SETUP, SET_EV, SET_KEY, SET_REL, SET_ABS, SET_PROP = ord("U") << 8 | 1, ord("U") << 8 | 2, _iow(3, 92), _iow(4, 28), _iow(100, 4), _iow(101, 4), _iow(102, 4), _iow(103, 4), _iow(110, 4)


class _Device:
    def __init__(self, name: str, product: int, keys, rels=(), abses=()):
        try:
            self.fd = os.open(DEVICE, os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as e:
            raise Trouble("this PC has no uinput, which I need for the mouse and the keyboard here" if e.errno in (errno.ENOENT, errno.ENODEV) else
                          "I am not allowed to use the mouse and the keyboard on this desktop. ./install.sh --uinput gives me the right to") from None
        try:
            for kind, call, all_ in ((EV_KEY, SET_KEY, keys), (EV_REL, SET_REL, rels), (EV_ABS, SET_ABS, abses)):
                if all_:
                    fcntl.ioctl(self.fd, SET_EV, kind)
                    for c in all_:
                        fcntl.ioctl(self.fd, call, c)
            for a in abses:
                fcntl.ioctl(self.fd, ABS_SETUP, struct.pack("=H2x6i", a, 0, 0, SPAN, 0, 0, 0))
            fcntl.ioctl(self.fd, SETUP, struct.pack("=4H80sI", 6, 0x7465, product, 1, name.encode(), 0))        # 6: a virtual bus
            fcntl.ioctl(self.fd, CREATE)
        except OSError:
            os.close(self.fd)
            raise Trouble("the virtual mouse and keyboard could not be made") from None

    def send(self, *events: tuple[int, int, int]) -> None:
        """All of them at once, then "that was it"."""
        try:
            os.write(self.fd, b"".join(struct.pack("@llHHi", 0, 0, *e) for e in (*events, (EV_SYN, 0, 0))))
        except OSError:
            raise Trouble("the virtual mouse and keyboard are gone") from None

    def close(self) -> None:
        try:
            fcntl.ioctl(self.fd, DESTROY)
        except OSError:
            pass
        os.close(self.fd)


class UinputHands(KeyHands):
    name = "uinput"

    def __init__(self):
        super().__init__()
        self.desktop: Callable[[], Rect | None] = _whole        # all screens together, in the units of `place`
        self._keyboard: _Device | None = None
        self._mouse: _Device | None = None
        self._all: tuple[float, Rect | None] = (-99, None)

    @staticmethod
    def here() -> bool:
        return os.access(DEVICE, os.W_OK)

    def _open(self) -> None:
        if self._keyboard:
            return
        self._keyboard = _Device("TerpPilot keyboard", 1, [c for c in range(1, 249) if c != 84] + [84])
        try:
            self._mouse = _Device("TerpPilot mouse", 2, (0x110, 0x111, 0x112), (8, 6), (0, 1))       # like the tablet of a virtual PC, which every desktop takes for a mouse
        except Trouble:
            self._keyboard.close()
            self._keyboard = None
            raise
        time.sleep(.5)                      # the desktop has to see them first


    def _code(self, code: int, down: bool) -> None:
        self._keyboard.send((EV_KEY, code, int(down)))

    def _button(self, code: int, down: bool) -> None:
        self._mouse.send((EV_KEY, code, int(down)))

    def _wheel(self, dx: int, dy: int) -> None:
        self._mouse.send((EV_REL, 8, -dy) if dy else (EV_REL, 6, dx))

    def _move(self, x: float, y: float) -> None:
        if time.monotonic() - self._all[0] > 5:
            self._all = time.monotonic(), self.desktop()
        all_ = self._all[1]
        if not all_ or not all_.w or not all_.h:
            raise Trouble("I don't know how large the screen is, so I can't point at places")
        if not all_.holds(x, y):
            raise Trouble("that place is outside the screen")
        self._mouse.send((EV_ABS, 0, round((x - all_.x + .5) * SPAN / all_.w)), (EV_ABS, 1, round((y - all_.y + .5) * SPAN / all_.h)))

    def close(self) -> None:
        super().close()
        with self._lock:
            for d in (self._keyboard, self._mouse):
                if d:
                    d.close()
            self._keyboard = self._mouse = None


def _whole() -> Rect | None:
    all_ = [r for r, _ in ask_wayland()[1]]
    if not all_ and os.environ.get("DISPLAY"):
        try:
            from Xlib import display
            d = display.Display()
            s = d.screen()
            all_ = [Rect(0, 0, s.width_in_pixels, s.height_in_pixels)]
            d.close()
        except Exception:                   # no python-xlib, or no X11
            pass
    if not all_:
        return None
    x, y = min(r.x for r in all_), min(r.y for r in all_)
    return Rect(x, y, max(r.x + r.w for r in all_) - x, max(r.y + r.h for r in all_) - y)
