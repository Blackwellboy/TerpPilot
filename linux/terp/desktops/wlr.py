"""Every other Wayland desktop that lets a taskbar see its windows: labwc, river, Wayfire, niri and COSMIC. It can bring a window to the front, minimize,
maximize and close it. Where a window stands is only known on COSMIC, and nobody but the user can move one."""
from __future__ import annotations

import json
import os
import struct
import threading
from typing import Any

from ..core import Rect, Trouble, WindowInfo
from .wayland import Layout, Lost, Thing, Wayland, ours, picture

WLR, COSMIC = "zwlr_foreign_toplevel_manager_v1", "zcosmic_toplevel_info_v1"
STATES = ("maximized", "minimized", "activated", "fullscreen")


class Wlr:
    name = "wlr"

    def __init__(self, path: str | None = None):
        self.path, self.way, self.lock = path, None, threading.RLock()
        self.manager: Any = None
        self.tops: dict[int, dict[str, Any]] = {}       # number: what is known of it. The numbers are never used again
        self.count = self.turn = 0
        self.name = (os.environ.get("XDG_CURRENT_DESKTOP") or "wlr").split(":")[-1].lower() or "wlr"
        self._open()

    @staticmethod
    def here() -> bool:
        try:
            way = Wayland(patience=1)
        except Trouble:
            return False
        try:
            return way.has(WLR) or way.has(COSMIC) and way.has("zcosmic_toplevel_manager_v1") and way.has("ext_foreign_toplevel_list_v1")
        finally:
            way.close()

    def _open(self) -> Wayland:
        with self.lock:
            if self.way and not self.way.dead:
                return self.way
            self.tops.clear()
            self.way = way = Wayland(self.path)
            way.layout()
            self.cosmic = not way.has(WLR)
            if not self.cosmic:
                self.manager = way.bind(WLR, 3)
                self.manager.on = lambda event, *a: self._new(a[0]) if event == "toplevel" else None
            elif way.has(COSMIC) and way.has("zcosmic_toplevel_manager_v1"):
                info = way.bind(COSMIC, 2)
                self.manager = way.bind("zcosmic_toplevel_manager_v1", 1)

                def listed(event: str, *a: Any) -> None:
                    if event == "toplevel":
                        top = self._new(a[0])
                        top["control"] = c = info.get_cosmic_toplevel(a[0])
                        c.on = lambda e, *b: self._told(top, e, *b)
                way.bind("ext_foreign_toplevel_list_v1", 1).on = listed
            else:
                way.close()
                raise Trouble("this desktop does not tell other programs about its windows")
            way.roundtrip()                     # the list, then what is in it
            way.roundtrip()
            way.follow()                        # it goes on telling, and who is in front when is worth knowing
            return way

    def _new(self, thing: Thing) -> dict[str, Any]:
        self.count += 1
        top = self.tops[self.count] = {"number": self.count, "thing": thing, "control": thing, "title": "", "app": "", "states": frozenset(), "used": 0, "at": None, "parent": None}
        thing.on = lambda event, *a: self._told(top, event, *a)
        return top

    def _told(self, top: dict[str, Any], event: str, *a: Any) -> None:
        if event in ("title", "app_id"):
            top["title" if event == "title" else "app"] = a[0]
        elif event == "state":
            s = {STATES[n] for (n,) in struct.iter_unpack("=I", a[0][:len(a[0]) // 4 * 4]) if n < len(STATES)}
            if "activated" in s and "activated" not in top["states"]:
                self.turn += 1
                top["used"] = self.turn
            top["states"] = frozenset(s)
        elif event == "parent":
            top["parent"] = a[0]
        elif event == "geometry":
            top["at"] = a
        elif event == "closed":
            self.tops.pop(top["number"], None)
            for t in {top["thing"], top["control"]}:
                t.destroy()

    def _now(self) -> list[dict[str, Any]]:
        """All windows, the one used last first."""
        way = self._open()
        try:
            way.roundtrip()
        except Lost:                            # the desktop was started anew
            self._open()
        with self.way.lock:
            return sorted(self.tops.values(), key=lambda t: ("activated" not in t["states"], "minimized" in t["states"], -t["used"], -t["number"]))

    def _top(self, handle: Any) -> dict[str, Any]:
        self._now()
        if not (t := self.tops.get(handle)):
            raise Trouble("that window is not there any more")
        return t

    def layout(self) -> Layout:
        return self._open().layout()

    def _frame(self, top: dict[str, Any]) -> Rect | None:
        if not top["at"] or not top["at"][0]:
            return None
        o, x, y, w, h = top["at"]
        plan = self.layout()
        out = next((q for q in plan.outputs if q.thing is o), None)
        return plan.real(out.logical[0] + x, out.logical[1] + y, w, h) if out and w and h else None      # COSMIC counts from the corner of that screen

    def windows(self) -> list[WindowInfo]:
        out = []
        for t in self._now():
            if not (t["app"] or t["title"]) or ours(0, t["app"]):
                continue
            out.append(WindowInfo(len(out) + 1, t["app"], t["title"], "activated" in t["states"], t["app"].lower(), 0, t["number"], self._frame(t), "minimized" in t["states"]))
        return out

    def screens(self) -> list[tuple[str, Rect, float]]:
        return self.layout().screens()

    def picture(self, area: Rect | None = None) -> bytes:
        return picture(area, self._open())

    def _call(self, top: dict[str, Any], what: str, *more: Any) -> None:
        if self.cosmic:
            getattr(self.manager, what)(top["control"], *more)
        else:
            getattr(top["thing"], what)(*more)
        self.way.roundtrip()

    def _until(self, top: dict[str, Any], true: Any, why: str) -> None:
        if not self.way.wait(lambda: top["number"] not in self.tops or true(top["states"]), .8):
            raise Trouble(why)

    def activate(self, handle: Any) -> None:
        t = self._top(handle)
        if "minimized" in t["states"]:
            self._call(t, "unset_minimized")
        self._call(t, "activate", self.way.seat)
        self._until(t, lambda s: "activated" in s, "that window does not come to the front")

    def act(self, handle: Any, what: str) -> None:
        t = self._top(handle)
        s = t["states"]
        if what == "close":
            self._call(t, "close")
        elif what == "minimize":
            self._call(t, "set_minimized")
            self._until(t, lambda s: "minimized" in s, "this desktop does not minimize windows")
        elif what == "maximize":
            if "minimized" in s:
                self.activate(handle)
            self._call(t, "set_maximized")
            self._until(t, lambda s: "maximized" in s, "that window cannot be maximized")
        elif what == "restore":
            if "minimized" in s:
                self.activate(handle)
            elif "fullscreen" in s:
                self._call(t, "unset_fullscreen")
            elif "maximized" in s:
                self._call(t, "unset_maximized")
                self._until(t, lambda s: "maximized" not in s, "that window stays as it is")
            else:
                raise Trouble("that window is neither minimized nor maximized")
        elif what in ("fullscreen", "full screen", "leave fullscreen", "leave full screen"):
            if not self.cosmic and t["thing"].version < 2:
                raise Trouble("this desktop does not let other programs do that")
            if what.startswith("leave"):
                self._call(t, "unset_fullscreen")
                self._until(t, lambda s: "fullscreen" not in s, "that window stays in full screen")
            else:
                self._call(t, "set_fullscreen", None)
                self._until(t, lambda s: "fullscreen" in s, "that window cannot go full screen")
        elif what.endswith((" half", " third", " two thirds")) or what == "other screen":
            raise Trouble("this desktop does not let other programs move windows")
        else:
            raise Trouble(f"I can't do {json.dumps(what, ensure_ascii=False)} with a window")

    def move(self, handle: Any, to: Rect) -> None:
        raise Trouble("this desktop does not let other programs move windows")

    def close(self) -> None:
        if self.way:
            self.way.close()
