"""Sway, and i3 on X11: their IPC, spoken straight over the socket. Windows are named by their con_id."""
from __future__ import annotations

import glob
import json
import os
import socket
import struct
import threading
import time
from typing import Any

from ..core import Rect, Trouble, WindowInfo
from .wayland import PARTS, Layout, Output, Wayland, ours, part, picture

MAGIC = b"i3-ipc"
RUN, WORKSPACES, OUTPUTS, TREE, VERSION = 0, 1, 3, 4, 7
TURNS = {"normal": 0, "90": 1, "180": 2, "270": 3, "flipped": 4, "flipped-90": 5, "flipped-180": 6, "flipped-270": 7}


def sockets() -> list[str]:
    """Where it may listen: what the session says, then what lies around after a restart."""
    out = [p for v in ("SWAYSOCK", "I3SOCK") if (p := os.environ.get(v))]
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if os.environ.get("WAYLAND_DISPLAY") or "sway" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
        out += sorted(glob.glob(f"{glob.escape(run)}/sway-ipc.*.sock"), reverse=True)
    if os.environ.get("DISPLAY") and "i3" in os.environ.get("XDG_CURRENT_DESKTOP", os.environ.get("DESKTOP_SESSION", "")).lower():
        out += sorted(glob.glob(f"{glob.escape(run)}/i3/ipc-socket.*"), reverse=True)
    return list(dict.fromkeys(out))


class Ipc:
    """One question, one answer. The connection stays open, and is made again when sway was restarted."""

    def __init__(self, path: str | None = None, patience: float = 2):
        self.path, self.patience, self.sock, self.lock = path, patience, None, threading.Lock()

    def _connect(self) -> None:
        for p in [self.path] if self.path else sockets():
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(self.patience)
            try:
                s.connect(p)
                self.sock = s
                return
            except OSError:
                s.close()
        raise Trouble("sway does not answer")

    def ask(self, kind: int, text: str = "") -> Any:
        with self.lock:
            for again in (True, False):
                fresh = self.sock is None
                sent = False
                try:
                    if fresh:
                        self._connect()
                    raw = text.encode()
                    self.sock.sendall(MAGIC + struct.pack("=II", len(raw), kind) + raw)
                    sent = True
                    head = self._take(14)
                    size, _ = struct.unpack_from("=II", head, 6)
                    if head[:6] != MAGIC or size > 64 << 20:
                        raise OSError("not i3")
                    return json.loads(self._take(size))
                except (OSError, ValueError) as e:
                    self.close()
                    # an old connection that is gone is made again, but nothing is done twice after it was heard
                    if fresh or not again or isinstance(e, TimeoutError) or sent and kind == RUN and not isinstance(e, ConnectionError):
                        raise Trouble("sway does not answer") from e
        raise Trouble("sway does not answer")

    def _take(self, n: int) -> bytes:
        out = bytearray()
        while len(out) < n:
            data = self.sock.recv(n - len(out))
            if not data:
                raise ConnectionResetError
            out += data
        return bytes(out)

    def close(self) -> None:
        if self.sock:
            self.sock.close()
        self.sock = None


def quoted(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Sway:
    name = "sway"

    def __init__(self, path: str | None = None):
        self.ipc = Ipc(path)
        v = self.ipc.ask(VERSION)
        self.name = "sway" if v.get("variant") == "sway" or "sway" in str(v.get("human_readable", "")).lower() and "i3" not in str(v.get("loaded_config_file_name", "")) else "i3"
        self.way: Wayland | None = None
        self.x: Any = None                  # the X server, for i3
        self.before: dict[int, Rect | None] = {}        # what a window was before it was moved here. None: it was tiled

    @staticmethod
    def here() -> bool:
        if not sockets():
            return False
        ipc = Ipc(patience=.5)
        try:
            return isinstance(ipc.ask(VERSION), dict)
        except Trouble:
            return False
        finally:
            ipc.close()

    # ---- reading ----

    def layout(self) -> Layout:
        outs = []
        for o in self.ipc.ask(OUTPUTS):
            r, mode, turn = o["rect"], o.get("current_mode") or {}, TURNS.get(o.get("transform") or "normal", 0)
            if not o.get("active") or not r["width"]:
                continue
            w, h = (mode.get("width") or r["width"]), (mode.get("height") or r["height"])
            if turn & 1:
                w, h = h, w
            outs.append(Output(o["name"], (r["x"], r["y"], r["width"], r["height"]), (w, h), float(o.get("scale") or 1), turn))
        if not outs:
            raise Trouble("no screen is switched on")
        return Layout(outs)

    def _nodes(self) -> list[tuple[dict, dict]]:
        """(window, its workspace), the one used last first."""
        out: list[tuple[dict, dict]] = []

        def walk(n: dict, space: dict) -> None:
            if n.get("type") == "dockarea":     # i3's own bar
                return
            if n.get("type") == "workspace":
                space = n
            below = n.get("nodes", []) + n.get("floating_nodes", [])
            if not below and n.get("type") in ("con", "floating_con") and (n.get("pid") or n.get("window")):
                out.append((n, space))
            order = {id_: i for i, id_ in enumerate(n.get("focus", []))}
            for c in sorted(below, key=lambda c: order.get(c["id"], 1 << 30)):
                walk(c, space)
        walk(self.ipc.ask(TREE), {})
        return sorted(out, key=lambda p: (not p[0].get("focused"), p[1].get("name") == "__i3_scratch"))

    def _node(self, handle: Any) -> tuple[dict, dict]:
        for n, space in self._nodes():
            if n["id"] == handle:
                return n, space
        raise Trouble("that window is not there any more")

    @staticmethod
    def _inside(n: dict) -> tuple[int, int, int, int]:
        """What the program draws, without borders and the title bar."""
        r, w = n["rect"], n.get("window_rect") or {}
        if w.get("width") and w.get("height"):
            return r["x"] + w["x"], r["y"] + w["y"], w["width"], w["height"]
        return r["x"], r["y"], r["width"], r["height"]

    def windows(self) -> list[WindowInfo]:
        plan, out = self.layout(), []
        for n, space in self._nodes():
            p = n.get("window_properties") or {}
            bundle = (n.get("app_id") or p.get("class") or p.get("instance") or "").lower()
            pid = n.get("pid") or self._pid(n)
            if ours(pid, bundle):
                continue
            hidden = space.get("name") == "__i3_scratch"
            place = self._inside(n)
            i = WindowInfo(len(out) + 1, n.get("app_id") or p.get("class") or "", n.get("name") or "", bool(n.get("focused")), bundle, pid, n["id"], plan.real(*place), hidden)
            i.scale = i.frame.w / place[2] if place[2] > 0 else 1.0     # what the program counts as one, in real pixels
            out.append(i)
        return out

    def _pid(self, n: dict) -> int:
        """i3 does not say it, but the X server does."""
        if self.name != "i3" or not n.get("window"):
            return 0
        try:
            from .x11 import X11
            self.x = self.x or X11()
            return self.x._pid(self.x._d.create_resource_object("window", n["window"]))
        except Exception:
            return 0

    def screens(self) -> list[tuple[str, Rect, float]]:
        outs = [o for o in self.ipc.ask(OUTPUTS) if o.get("active")]
        first = next((o["name"] for o in outs if o.get("primary")), None) or next((o["name"] for o in outs if o.get("focused")), "")
        return self.layout().screens(first)

    def picture(self, area: Rect | None = None) -> bytes:
        if self.name == "i3":
            from .x11 import X11
            self.x = self.x or X11()
            return self.x.picture(area)
        if not self.way or self.way.dead:
            self.way = Wayland()
        return picture(area, self.way)

    # ---- doing ----

    def _run(self, handle: Any, *what: str) -> None:
        for r in self.ipc.ask(RUN, "; ".join(f"[con_id={int(handle)}] {w}" for w in what)):
            if not r.get("success"):
                raise Trouble("sway did not do that with the window")

    def _until(self, handle: Any, true: Any, seconds: float = .4) -> bool:
        end = time.monotonic() + seconds
        while True:
            if true(*self._node(handle)):
                return True
            if time.monotonic() > end:
                return False
            time.sleep(.01)

    def activate(self, handle: Any) -> None:
        n, space = self._node(handle)
        if space.get("name") == "__i3_scratch":
            self._show(handle)
        self._run(handle, "focus")
        if not self._until(handle, lambda n, _: n.get("focused")):
            raise Trouble("that window does not come to the front")

    def _show(self, handle: Any) -> None:
        """Out of the scratchpad, and back among the tiles if it came from there."""
        self._run(handle, "scratchpad show")
        if self.before.get(handle, 0) is None:
            self._run(handle, "floating disable")
            self.before.pop(handle, None)

    @staticmethod
    def _floats(n: dict) -> bool:
        return n.get("type") == "floating_con" or str(n.get("floating", "")).endswith("_on")

    def _keep(self, n: dict) -> None:
        """How it was before the first move, for "restore"."""
        if n["id"] not in self.before:
            self.before[n["id"]] = Rect(*self._inside(n)) if self._floats(n) else None

    def act(self, handle: Any, what: str) -> None:
        n, space = self._node(handle)
        hidden = space.get("name") == "__i3_scratch"
        if what == "close":
            self._run(handle, "kill")
        elif what == "minimize":
            if not hidden:
                if n.get("fullscreen_mode"):
                    self._run(handle, "fullscreen disable")
                if not self._floats(n):
                    self.before[handle] = None
                self._run(handle, "move scratchpad")
        elif what in ("fullscreen", "full screen"):
            if hidden:
                self._show(handle)
            self._run(handle, "fullscreen enable")
            if not self._until(handle, lambda n, _: n.get("fullscreen_mode")):
                raise Trouble("that window cannot go full screen")
        elif what in ("leave fullscreen", "leave full screen"):
            self._run(handle, "fullscreen disable")
        elif what == "restore":
            if hidden:
                self._show(handle)
            elif n.get("fullscreen_mode"):
                self._run(handle, "fullscreen disable")
            elif handle in self.before:
                if old := self.before.pop(handle):
                    self._place(handle, tuple(old), False)
                else:
                    self._run(handle, "floating disable")
            else:
                raise Trouble("I did not move that window")
        elif what in PARTS:
            if hidden:
                self._show(handle)
                n, space = self._node(handle)
            if n.get("fullscreen_mode"):
                self._run(handle, "fullscreen disable")
            r = space.get("rect") or {}
            if not r.get("width"):
                raise Trouble("sway does not say how large the screen is")
            area = r["x"], r["y"], r["width"], r["height"]
            if what == "maximize" and not self._floats(n) and len(space.get("nodes", [])) == 1 and space["nodes"][0]["id"] == handle:
                return                          # alone among the tiles, it has all the room already
            self._keep(n)
            self._place(handle, part(area, what), True)
        elif what == "other screen":
            all_ = [o.name for o in self.layout().outputs]
            if len(all_) < 2:
                raise Trouble("there is only one screen")
            here = next((w["output"] for w in self.ipc.ask(WORKSPACES) if w["name"] == space.get("name")), "")
            self._run(handle, f"move container to output {quoted(all_[(all_.index(here) + 1) % len(all_)] if here in all_ else all_[0])}")
            self._run(handle, "focus")
            m, there = self._node(handle)
            a, b = space.get("rect") or {}, there.get("rect") or {}
            if self._floats(m) and a.get("width") and b.get("width"):       # as far from the edges as before, and never over them
                (x, y, w, h), out = self._outside(n), []
                for at, size, k, long in ((x, w, "x", "width"), (y, h, "y", "height")):
                    keep = min(size, b[long])
                    share = min(1, max(0, (at - a[k]) / (a[long] - size))) if a[long] > size else 0
                    out.append((round(b[k] + share * (b[long] - keep)), keep))
                self._place(handle, (out[0][0], out[1][0], out[0][1], out[1][1]), True)
        else:
            raise Trouble(f"I can't do {json.dumps(what, ensure_ascii=False)} with a window")

    def _outside(self, n: dict) -> tuple[int, int, int, int]:
        """With its borders and the title bar."""
        r, up = n["rect"], (n.get("deco_rect") or {}).get("height") or 0
        top = min(r["y"], self._inside(n)[1] - up) if up and self.name != "i3" else r["y"]      # sway counts the title bar in or out, depending on its version
        return r["x"], top, r["width"], r["y"] + r["height"] - top

    def _place(self, handle: Any, to: tuple[int, ...], whole: bool) -> None:
        """Lets it float at a logical place. `whole`: with its borders and title bar, otherwise what is inside of them."""
        now = self._outside if whole else self._inside
        n, _ = self._node(handle)
        if not self._floats(n):
            self._run(handle, "floating enable")
            n, _ = self._node(handle)
        out, is_, off = self._outside(n), now(n), (0, 0, 0, 0)
        for _ in range(3):
            # sway wants to hear the outside, so the borders are put on. What is still wrong afterwards is put right
            x, y, w, h = (a + b - c + d for a, b, c, d in zip(to, out, is_, off))
            self._run(handle, f"resize set width {max(1, w)} px height {max(1, h)} px", f"move absolute position {x} px {y} px")
            # a program answers a new size when it gets to it, and may give another one than it was asked for
            if self._until(handle, lambda n, _: now(n) == tuple(to), .15):
                time.sleep(.03)
            n, _ = self._node(handle)
            wrong = [a - b for a, b in zip(to, now(n))]
            if not any(wrong):
                return
            off = [a + b for a, b in zip(off, wrong)]
        if abs(wrong[0]) > 60 or abs(wrong[1]) > 60:
            raise Trouble("sway did not move that window")

    def move(self, handle: Any, to: Rect) -> None:
        n, space = self._node(handle)
        if space.get("name") == "__i3_scratch":
            self._show(handle)
            n, _ = self._node(handle)
        if n.get("fullscreen_mode"):
            self._run(handle, "fullscreen disable")
        self._keep(n)
        self._place(handle, self.layout().unreal(Rect(*to)), False)

    def close(self) -> None:
        self.ipc.close()
        if self.way:
            self.way.close()
