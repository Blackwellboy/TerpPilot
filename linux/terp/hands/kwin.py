"""Real keys and the real mouse under KWin, through its own protocol org_kde_kwin_fake_input, as KDE Connect does.

Nothing asks the user each time, unlike the portal. KWin gives it only to a program whose desktop file asks for it: see desktop_entry() in
desktops/kwin.py. Without that file here() is False, and the portal is there. KWin takes key codes, so this knows the layout that is on now.
"""
from __future__ import annotations

import os
import time

from ..core import Trouble
from ..desktops import wayland
from .base import KeyHands
from .keymap import Keymap

FAKE = "org_kde_kwin_fake_input"
CALLS = ("authenticate(ss) pointer_motion(ff) button(uu) axis(uf) touch_down(uff) touch_motion(uff) touch_up(u) touch_cancel() touch_frame() pointer_motion_absolute(ff) keyboard_key(uu) destroy() keyboard_keysym(uu)", "")
wayland._TABLE.setdefault(FAKE, tuple(map(wayland._signature, CALLS)))
wayland._CALLS.setdefault(FAKE, {name: (n, kinds) for n, (name, kinds) in enumerate(wayland._TABLE[FAKE][0])})
STEP = 15                                   # what one click of a wheel is in KWin


class FakeInputHands(KeyHands):
    name = "kwin"

    @staticmethod
    def here() -> bool:
        """Does KWin offer it to this very program?"""
        if not os.environ.get("WAYLAND_DISPLAY"):
            return False
        try:
            way = wayland.Wayland(patience=1)
        except Trouble:
            return False
        try:
            return any(k == FAKE and v >= 4 for k, v in way.globals.values())
        finally:
            way.close()

    def __init__(self) -> None:
        super().__init__()
        self._link: wayland.Wayland | None = None
        self._fake = None
        self._seen = 0.0
        self.place = self._place

    def _open(self) -> None:
        if self._link and not self._link.dead:
            try:
                self._link.wait(lambda: True, 0)         # hears of screens that changed, or that KWin is gone
                return
            except Trouble:
                pass
        if self._link:
            self._link.close()
        self._link = way = wayland.Wayland()
        try:
            if not way.has(FAKE):
                raise Trouble("KWin does not let TerpPilot use the mouse and the keys, because its desktop file is missing. Running install.sh again puts it back")
            self._fake = way.bind(FAKE, 4)              # 5 only adds destroy, and closing the connection does the same
            if self._fake.version < 4:
                raise Trouble("this KWin is too old for real keys")
            self._fake.authenticate("TerpPilot", "to do what you asked for in your apps")
            way.roundtrip()
        except BaseException:
            way.close()
            self._link = None
            raise

    def _keys(self) -> Keymap | None:
        """The layouts can be changed in System Settings, and the user can switch between them at any time."""
        if self._map is None or time.monotonic() - self._seen > 60:
            try:
                self._map = Keymap.now()
            except Trouble:
                return self._map
            self._seen = time.monotonic()
        if self._map.groups > 1:
            self._map.use(_layout())
        return self._map

    def _sent(self) -> None:
        self._link.wait(lambda: True, 0)                 # raises when KWin is gone

    def _code(self, code: int, down: bool) -> None:
        self._fake.keyboard_key(code, int(down))

    def _button(self, code: int, down: bool) -> None:
        self._fake.button(code, int(down))
        self._sent()

    def _move(self, x: float, y: float) -> None:
        self._fake.pointer_motion_absolute(x, y)

    def _wheel(self, dx: int, dy: int) -> None:
        if dy:
            self._fake.axis(0, dy * STEP)
        if dx:
            self._fake.axis(1, dx * STEP)

    def _place(self, x: float, y: float) -> tuple[float, float]:
        return self._link.layout().logical(x, y, True)

    def _settle(self) -> None:
        self._link.roundtrip()                          # it has been done when this comes back, and not only been sent

    def key(self, text: str) -> None:
        super().key(text)
        self._settle()

    def type(self, text: str) -> None:
        super().type(text)
        self._settle()

    def click(self, x: int, y: int, how: str = "", seconds: float | None = None) -> None:
        super().click(x, y, how, seconds)
        self._settle()

    def drag(self, path: list[tuple[int, int]], seconds: float = .4) -> None:
        super().drag(path, seconds)
        self._settle()

    def wheel(self, x: int | None, y: int | None, way: str, clicks: int = 3) -> None:
        super().wheel(x, y, way, clicks)
        self._settle()

    def close(self) -> None:
        with self._lock:
            if self._link:
                try:
                    super().close()                     # Plasma 5 leaves a key down that nobody lets go of
                except Trouble:
                    pass
                self._link.close()
                self._link = self._fake = None


def _layout() -> int:
    """Which of the user's keyboard layouts is on."""
    try:
        from .portal import Bus
        return int(Bus.get().call("org.kde.KeyboardLayouts", "getLayout", "()", (), timeout=.5, path="/Layouts", name="org.kde.keyboard")[0])
    except (Trouble, ValueError, TypeError, IndexError):       # no D-Bus, or an answer that is none
        return 0
