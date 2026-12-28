"""Hyprland: its socket, as hyprctl uses it. Windows are named by their address. From 0.55 on a configuration in Lua wants dispatchers written in Lua as well:
which of the two is spoken here is found out by the first answer."""
from __future__ import annotations

import json
import os
import re
import socket
import time
from pathlib import Path
from typing import Any

from ..core import Rect, Trouble, WindowInfo
from .wayland import PARTS, Layout, Output, Wayland, nice, ours, part, picture

AWAY = "special:terp"                       # where minimized windows wait


def socket_path() -> str:
    his = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or ""
    if not his or "/" in his:
        return ""
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    for base in (run, "/tmp"):                  # /tmp until 0.40
        p = Path(base) / "hypr" / his / ".socket.sock"
        if p.exists() and p.stat().st_uid == os.getuid():      # everybody may write in /tmp
            return str(p)
    return ""


class Hyprland:
    name = "hyprland"

    def __init__(self, path: str | None = None):
        self.path = path or socket_path()
        if not self.path:
            raise Trouble("Hyprland does not run here")
        self.lua: bool | None = None
        self.way: Wayland | None = None
        self.before: dict[str, tuple[bool, tuple[int, int, int, int]]] = {}     # did it float, and where, before it was moved here
        self.home: dict[str, str] = {}      # the workspace a minimized window came from

    @staticmethod
    def here() -> bool:
        try:
            return bool(Hyprland()._ask("j/version", .5))
        except Trouble:
            return False

    # ---- the socket: one question for each connection ----

    def _ask(self, text: str, patience: float = 2) -> str:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(patience)
            try:
                s.connect(self.path)
                s.sendall(text.encode())
                out, end = bytearray(), time.monotonic() + patience
                while data := s.recv(65536):
                    out += data
                    if time.monotonic() > end:
                        raise TimeoutError
                return out.decode("utf-8", "replace")
            except OSError as e:
                raise Trouble("Hyprland does not answer") from e

    def _json(self, what: str) -> Any:
        try:
            return json.loads(self._ask("j/" + what))
        except ValueError as e:
            raise Trouble("Hyprland said something I don't understand") from e

    def _do(self, *each: tuple[str, str]) -> None:
        """Each as (the dispatcher as it always was, the same in Lua)."""
        for old, lua in each:
            said = ""
            for way in (False, True) if self.lua is None else (self.lua,):
                said = self._ask("dispatch " + (lua if way else old)).strip()
                if said == "ok":
                    self.lua = way
                    break
            else:
                raise Trouble("Hyprland did not do that with the window")

    # ---- reading ----

    def layout(self) -> Layout:
        outs = []
        for m in self._json("monitors"):
            if m.get("disabled") or not m.get("width"):
                continue
            turn, scale = int(m.get("transform") or 0), nice(float(m.get("scale") or 1))
            w, h = (m["height"], m["width"]) if turn & 1 else (m["width"], m["height"])
            outs.append(Output(m["name"], (m["x"], m["y"], round(w / scale), round(h / scale)), (w, h), scale, turn))
        if not outs:
            raise Trouble("no screen is switched on")
        return Layout(outs)

    def _clients(self) -> list[dict]:
        """The one used last first."""
        there = [c for c in self._json("clients") if c.get("mapped", True) and re.fullmatch(r"0x[0-9a-fA-F]+", str(c.get("address")))]
        return sorted(there, key=lambda c: (self._away(c), c.get("focusHistoryID", 1 << 30) if c.get("focusHistoryID", -1) >= 0 else 1 << 30))

    @staticmethod
    def _away(c: dict) -> bool:
        return (c.get("workspace") or {}).get("name") == AWAY

    def _client(self, handle: Any) -> dict:
        for c in self._clients():
            if c["address"] == handle:
                return c
        raise Trouble("that window is not there any more")

    def _front(self) -> str:
        return str((self._json("activewindow") or {}).get("address") or "")

    def windows(self) -> list[WindowInfo]:
        plan, front, out = self.layout(), self._front(), []
        for c in self._clients():
            bundle = str(c.get("class") or c.get("initialClass") or "")
            if ours(c.get("pid") or 0, bundle):
                continue
            i = WindowInfo(len(out) + 1, bundle, str(c.get("title") or ""), c["address"] == front, bundle.lower(), max(0, c.get("pid") or 0), c["address"], plan.real(*c["at"], *c["size"]), self._away(c))
            i.scale = i.frame.w / c["size"][0] if c["size"][0] > 0 else 1.0     # what the program counts as one, in real pixels
            out.append(i)
        return out

    def screens(self) -> list[tuple[str, Rect, float]]:
        return self.layout().screens(next((m["name"] for m in self._json("monitors") if m.get("focused")), ""))

    def picture(self, area: Rect | None = None) -> bytes:
        if not self.way or self.way.dead:
            self.way = Wayland()
        return picture(area, self.way)

    # ---- doing ----

    def _until(self, handle: Any, true: Any, seconds: float = .4) -> bool:
        end = time.monotonic() + seconds
        while True:
            if true(self._client(handle)):
                return True
            if time.monotonic() > end:
                return False
            time.sleep(.015)

    def activate(self, handle: Any) -> None:
        c = self._client(handle)
        if self._away(c):
            self._back(c)
        w = f"address:{handle}"
        self._do((f"focuswindow {w}", f'hl.dsp.focus({{ window = "{w}" }})'))
        if c.get("floating"):
            self._do((f"alterzorder top,{w}", f'hl.dsp.window.alter_zorder({{ mode = "top", window = "{w}" }})'))
        end = time.monotonic() + .5
        while self._front() != handle:
            if time.monotonic() > end:
                raise Trouble("that window does not come to the front")
            time.sleep(.015)

    def _back(self, c: dict) -> None:
        """A minimized window goes to where the user is now."""
        w = f"address:{c['address']}"
        here = next((m.get("activeWorkspace") or {} for m in self._json("monitors") if m.get("focused")), {})
        name = here.get("name") or self.home.get(c["address"]) or "1"
        self._to_space(w, name, True)
        self.home.pop(c["address"], None)

    def _to_space(self, w: str, name: str, along: bool) -> None:
        old = name if re.fullmatch(r"-?\d+|special:.*", name) else f"name:{name}"
        self._do((f"movetoworkspace{'' if along else 'silent'} {old},{w}", f"hl.dsp.window.move({{ workspace = {json.dumps(name, ensure_ascii=False)}, follow = {str(along).lower()}, window = \"{w}\" }})"))

    def _full(self, c: dict, kind: int) -> None:
        """0 not at all, 1 maximized, 2 full screen."""
        now = c.get("fullscreen")
        now = int(now) if isinstance(now, (int, bool)) else 0
        if now == kind:
            return
        w = f"address:{c['address']}"
        lua = f'hl.dsp.window.fullscreen_state({{ internal = {kind}, client = {kind}, action = "set", window = "{w}" }})'
        self._do((f"focuswindow {w}", f'hl.dsp.focus({{ window = "{w}" }})'), (f"fullscreenstate {kind} {kind}", lua))
        if not self._until(c["address"], lambda c: int(c.get("fullscreen") or 0) == kind):
            raise Trouble("that window stays as it is")

    def _free(self, m: dict) -> tuple[float, float, float, float]:
        """The part of a screen without bars, in logical pixels."""
        out = next(o for o in self.layout().outputs if o.name == m["name"])
        x, y, w, h = out.logical
        left, up, right, down = (m.get("reserved") or [0, 0, 0, 0])[:4]
        return x + left, y + up, w - left - right, h - up - down

    def _monitor(self, c: dict, all_: list[dict]) -> dict:
        return next((m for m in all_ if m.get("id") == c.get("monitor")), all_[0])

    def act(self, handle: Any, what: str) -> None:
        c = self._client(handle)
        w = f"address:{handle}"
        if what == "close":
            self._do((f"closewindow {w}", f'hl.dsp.window.close({{ window = "{w}" }})'))
        elif what == "minimize":
            if not self._away(c):
                self._full(c, 0)
                self.home[handle] = str((c.get("workspace") or {}).get("name") or "1")
                self._to_space(w, AWAY, False)
        elif what in ("fullscreen", "full screen", "maximize"):
            if self._away(c):
                self._back(c)
            self._full(c, 1 if what == "maximize" else 2)
        elif what in ("leave fullscreen", "leave full screen"):
            self._full(c, 0)
        elif what == "restore":
            if self._away(c):
                self.activate(handle)
            elif c.get("fullscreen"):
                self._full(c, 0)
            elif handle in self.before:
                floated, at = self.before[handle]
                if floated:
                    self._place(c, at)
                else:
                    self._do((f"settiled {w}", f'hl.dsp.window.float({{ action = "disable", window = "{w}" }})'))
                    if not self._until(handle, lambda c: not c.get("floating", True)):
                        raise Trouble("Hyprland did not tile that window")
                self.before.pop(handle, None)
            else:
                raise Trouble("I did not move that window")
        elif what in PARTS:
            if self._away(c):
                self._back(c)
                c = self._client(handle)
            self._full(c, 0)
            self._keep(c)
            self._place(c, part(self._free(self._monitor(c, self._json("monitors"))), what))
        elif what == "other screen":
            all_ = [m for m in self._json("monitors") if not m.get("disabled")]
            if len(all_) < 2:
                raise Trouble("there is only one screen")
            a = self._monitor(c, all_)
            b = all_[(all_.index(a) + 1) % len(all_)]
            if not c.get("floating"):
                self._to_space(w, str((b.get("activeWorkspace") or {}).get("name") or ""), True)
                return
            (x, y, wide, high), one, two = (*c["at"], *c["size"]), self._free(a), self._free(b)

            def along(at: float, size: float, i: int) -> tuple[int, int]:
                keep = min(size, two[i + 2])
                share = min(1, max(0, (at - one[i]) / (one[i + 2] - size))) if one[i + 2] > size else 0
                return round(two[i] + share * (two[i + 2] - keep)), round(keep)
            (x, wide), (y, high) = along(x, wide, 0), along(y, high, 1)
            self._to_space(w, str((b.get("activeWorkspace") or {}).get("name") or ""), True)
            self._place(c, (x, y, wide, high))
        else:
            raise Trouble(f"I can't do {json.dumps(what, ensure_ascii=False)} with a window")

    def _keep(self, c: dict) -> None:
        self.before.setdefault(c["address"], (bool(c.get("floating")), (*c["at"], *c["size"])))

    def _place(self, c: dict, to: tuple[int, int, int, int]) -> None:
        w, (x, y, wide, high) = f"address:{c['address']}", to
        if not c.get("floating"):
            self._do((f"setfloating {w}", f'hl.dsp.window.float({{ action = "enable", window = "{w}" }})'))
        self._do((f"resizewindowpixel exact {wide} {high},{w}", f'hl.dsp.window.resize({{ x = {wide}, y = {high}, relative = false, window = "{w}" }})'),
                 (f"movewindowpixel exact {x} {y},{w}", f'hl.dsp.window.move({{ x = {x}, y = {y}, relative = false, window = "{w}" }})'))

        def placed(now: dict) -> bool:
            actual = (*now["at"], *now["size"])
            return all(abs(a - b) < 60 for a, b in zip(actual, to, strict=True))

        if not self._until(c["address"], placed):
            raise Trouble("Hyprland did not move or resize that window")

    def move(self, handle: Any, to: Rect) -> None:
        c = self._client(handle)
        if self._away(c):
            self._back(c)
            c = self._client(handle)
        self._full(c, 0)
        self._keep(c)
        self._place(c, self.layout().unreal(Rect(*to)))

    def close(self) -> None:
        if self.way:
            self.way.close()
