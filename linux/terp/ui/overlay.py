"""What Terp shows on top of everything: a pointer of its own, an outline around what it presses, rings around what was asked for, and numbers. Clicks go straight through it."""
from __future__ import annotations

import math
import os
import threading
import time

from ..core import Rect
from ..numbers import place
from . import look
from .look import u


class Overlay:
    def __init__(self, host):
        self.plan = self.last = None
        self.host, self.panes, self.key, self.touched, self.rings, self.badges, self.pointer = host, [], "", None, [], [], None
        self.running, self.counting, self.carried = 0, 0, None

    # ---- windows, one for each screen, only while there is something to see ----

    def _ready(self) -> None:
        d = look.Gdk.Display.get_default()
        ms = [d.get_monitor(i) for i in range(d.get_n_monitors())]
        geo = [m.get_geometry() for m in ms]
        key = repr([(g.x, g.y, g.width, g.height, m.get_scale_factor()) for m, g in zip(ms, geo)])
        if key != self.key:
            self._close()
            self.key, self.plan = key, self._measure()
            self.panes = [(self._pane(m, g), g) for m, g in zip(ms, geo)]
        fresh = False
        for w, _ in self.panes:
            if not w.get_visible():
                w.show()
                self._through(w)
                fresh = True
        if fresh and look.KIND == "wayland":
            threading.Thread(target=self._find, args=(self.panes,), daemon=True, name="terp-marks").start()

    def _pane(self, m, g):
        G = look.Gtk
        w = G.Window(type=G.WindowType.TOPLEVEL if look.KIND != "x11" else G.WindowType.POPUP)
        w.set_title("TerpPilot marks")
        w.set_app_paintable(True)
        w.set_accept_focus(False)
        w.set_focus_on_map(False)
        w.set_decorated(False)
        w.set_skip_taskbar_hint(True)
        w.set_default_size(g.width, g.height)
        s = w.get_screen()
        w.glass = look.KIND != "x11" or s.is_composited()
        v = s.get_rgba_visual()
        if v and w.glass:
            w.set_visual(v)
        if look.KIND == "layer":
            from gi.repository import GtkLayerShell as L
            look.as_layer(w, "OVERLAY", -1)
            L.set_monitor(w, m)
            for e in (L.Edge.TOP, L.Edge.BOTTOM, L.Edge.LEFT, L.Edge.RIGHT):
                L.set_anchor(w, e, True)
        else:
            w.set_type_hint(look.Gdk.WindowTypeHint.NOTIFICATION)
            w.set_keep_above(True)
            w.move(g.x, g.y)
            w.resize(g.width, g.height)
        a = w.get_accessible()
        if a:
            a.set_name("TerpPilot marks")
        w.off = (0, 0)
        w.connect("draw", self._draw, g)
        w.connect("realize", lambda *_: self._through(w))
        return w

    @staticmethod
    def _through(w) -> None:
        gw = w.get_window()
        if gw:
            gw.input_shape_combine_region(look.cairo.Region(), 0, 0)
            gw.set_pass_through(True)

    def _find(self, panes: list) -> None:
        """A normal Wayland window does not know where it stands, and GNOME puts it below its panel. TerpPilot's extension tells."""
        try:
            from ..desktops.gnome import door
            for _ in range(20):
                at = [w["frame"] for w in door.json("List") if w["pid"] == os.getpid() and w["title"] == "TerpPilot marks" and w["frame"][2] > 1]
                if len(at) >= len(panes):
                    break
                time.sleep(.03)
        except Exception:                               # another desktop, or without the extension: then as well as it can be
            return

        def put() -> bool:
            for w, g in panes:
                near = [f for f in at if g.x <= f[0] + f[2] / 2 < g.x + g.width and g.y <= f[1] + f[3] / 2 < g.y + g.height]
                if near:
                    w.off = (near[0][0] - g.x, near[0][1] - g.y)
                    w.queue_draw()
            return False
        look.GLib.idle_add(put)

    def _close(self) -> None:
        for w, _ in self.panes:
            w.destroy()
        self.panes, self.key = [], ""

    def close(self) -> None:
        self._close()

    def _place(self, r):
        """A place as the program gives it, in real pixels, on GTK's own scale."""
        if self.plan:
            r = Rect(*(round(v) for v in r))
            x, y = self.plan.logical(*r[:2]) if self.plan.at(*r[:2]) is self.plan.at(*r.middle) else self.plan.unreal(r)[:2]
            o = self.plan.at(*r.middle)
            k = o.logical[2] / o.place.w
            return x, y, r.w * k, r.h * k
        s = 1
        if look.KIND == "x11":
            m = look.Gdk.Display.get_default().get_monitor(0)
            s = m.get_scale_factor() if m else 1
        return r[0] / s, r[1] / s, r[2] / s, r[3] / s

    @staticmethod
    def _measure():
        """Which screen shows what at which scale. GTK 3 rounds 1.5 up to 2, so Wayland is asked itself."""
        if look.KIND != "layer":
            return None
        try:
            from ..desktops.wayland import Wayland
            way = Wayland(patience=.5)
            try:
                return way.layout()
            finally:
                way.close()
        except Exception:
            return None

    # ---- what can be shown ----

    def touch(self, r, amber: bool = False) -> None:
        if not r or r[2] <= 1 or not self.host.get("pointer", True):
            return
        self._ready()
        r, now = self._place(r), time.monotonic()
        self.touched = dict(rect=r, amber=amber, at=now, end=None if amber else now + 1.1)
        to = (r[0] + r[2] / 2, r[1] + r[3] / 2)
        was = self._point(now) if self.pointer else to
        self.pointer = dict(a=was, b=to, at=now, end=now + (60 if amber else 2.5))
        self._run()

    def release(self) -> None:
        if self.touched and self.touched["amber"]:
            self.touched["end"] = time.monotonic()
            if self.pointer:
                self.pointer["end"] = time.monotonic() + .8
            self._run()

    def mark(self, r, text: str = "") -> None:
        if not r or r[2] <= 1:
            return
        self._ready()
        now = time.monotonic()
        self.rings.append(dict(rect=self._place(r), text=text, at=now, end=now + 9))
        self._run()

    def unmark(self) -> None:
        for r in self.rings:
            r["end"] = min(r["end"], time.monotonic())
        self._run()

    def numbers(self, frames: list) -> None:
        now = time.monotonic()
        frames = list(frames)
        if any(frames):
            self._ready()                               # knows the scale
        rects = [Rect(*map(round, self._place(r))) if r else None for r in frames]
        areas = [g for _, g in self.panes]
        self.badges = []
        for g in areas:                                 # each screen by itself: none may stand half on the next one
            here = [r if r and g.x <= r.middle[0] < g.x + g.width and g.y <= r.middle[1] < g.y + g.height else None for r in rects]
            self.badges += [dict(n=i, rect=at) for i, at in enumerate(place(here, Rect(g.x + 2, g.y + 2, g.width - 4, g.height - 4), u(1)), 1) if at]
        self.counting = now
        self.until = now + min(60, 15 + len(self.badges) / 2)
        self._run()

    def clear(self) -> None:
        now = time.monotonic()
        self.badges = []
        for r in self.rings + ([self.touched] if self.touched else []) + ([self.pointer] if self.pointer else []):
            r["end"] = min(r["end"] or now, now)
        self._run()

    def carry(self, picture, x: float, y: float) -> None:
        """The bar, while it is dragged. The picture is given once."""
        self._ready()
        self.carried = (picture or self.carried and self.carried[0], x, y)
        for w, _ in self.panes:
            w.queue_draw()

    def drop(self) -> bool:
        self.carried = None
        for w, _ in self.panes:
            w.queue_draw()
        look.GLib.timeout_add(60, self._tidy)
        return False

    # ---- moving and drawing ----

    def _run(self) -> None:
        if self.panes and not self.running:
            self.running = look.GLib.timeout_add(16, self._step)
            self._step()

    def _step(self) -> bool:
        now, fade = time.monotonic(), .3
        self.rings = [r for r in self.rings if now < r["end"] + fade]
        if self.touched and self.touched["end"] and now > self.touched["end"] + fade:
            self.touched = None
        if self.pointer and now > self.pointer["end"] + fade:
            self.pointer = None
        if self.badges and now > self.until:
            self.badges = []
        # Draw on while something moves. Then only wake up for the next change.
        things = self.rings + [t for t in (self.touched, self.pointer) if t]
        busy = any(now - t["at"] < .75 or t["end"] and now > t["end"] - .03 for t in things) or bool(self.badges) and now - self.counting < .3
        seen = (busy, len(things), len(self.badges), self.counting)
        if busy or seen != self.last:
            for w, g in self.panes:
                if not w.glass:
                    self._shape(w, g)
                w.queue_draw()
        self.last = seen
        if not (self.rings or self.touched or self.pointer or self.badges):
            self.running = 0
            look.GLib.timeout_add(60, self._tidy)
            return False
        self.running = look.GLib.timeout_add(16 if busy else 60, self._step)
        return False

    def _tidy(self) -> bool:
        if not self.running and not self.carried:
            self._close()                               # as large as the screens, so not kept
        return False

    @staticmethod
    def _seen(t: dict, now: float, into: float = .14) -> float:
        a = 1.0 if look.still() else min(1.0, (now - t["at"]) / into)
        return a if not t["end"] or now < t["end"] else max(0.0, a * (1 - (now - t["end"]) / .3))

    def _point(self, now: float) -> tuple:
        p = self.pointer
        k = 1.0 if look.still() else min(1.0, (now - p["at"]) / .26)
        k = 1 - (1 - k) ** 3
        return p["a"][0] + (p["b"][0] - p["a"][0]) * k, p["a"][1] + (p["b"][1] - p["a"][1]) * k

    def _shape(self, w, g) -> None:
        """Without a compositor nothing is see-through: the window is cut down to what is drawn."""
        gw, c = w.get_window(), look.cairo
        if not gw:
            return
        s = c.ImageSurface(c.FORMAT_ARGB32, g.width, g.height)
        self._paint(c.Context(s), g, True)
        s.flush()
        gw.shape_combine_region(look.Gdk.cairo_region_create_from_surface(s), 0, 0)
        self._through(w)

    def _draw(self, w, cr, g) -> bool:
        cr.set_operator(look.cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(look.cairo.OPERATOR_OVER)
        cr.translate(-w.off[0], -w.off[1])
        self._paint(cr, g, not w.glass)
        return True

    def _paint(self, cr, g, hard: bool = False) -> None:
        now = time.monotonic()
        cr.save()
        cr.translate(-g.x, -g.y)
        if self.touched:
            self._outline(cr, self.touched, now, hard)
        for r in self.rings:
            self._ring(cr, r, now, hard, g)
        for b in self.badges:
            x, y, w, h = b["rect"]
            if g.x <= x + w / 2 < g.x + g.width and g.y <= y + h / 2 < g.y + g.height:
                self._badge(cr, b, g, 1.0 if look.still() else min(1.0, (now - self.counting) / .15), hard)
        if self.pointer:
            self._arrow(cr, now, hard)
        if self.carried and self.carried[0]:
            cr.set_source_surface(self.carried[0], round(self.carried[1]), round(self.carried[2]))
            cr.paint()
        cr.restore()

    def _outline(self, cr, t, now, hard) -> None:
        x, y, w, h = t["rect"]
        a, tone = self._seen(t, now), look.AMBER if t["amber"] else look.LIME
        grow = 0 if look.still() else (1 - min(1, (now - t["at"]) / .2)) ** 2 * .06
        x, y, w, h = x - 5 - w * grow, y - 5 - h * grow, w + 10 + 2 * w * grow, h + 10 + 2 * h * grow
        r = min(12, h / 2.4)
        if not hard:
            for i in range(6):
                look.rounded(cr, x - i, y - i, w + 2 * i, h + 2 * i, r + i)
                cr.set_line_width(4)
                cr.set_source_rgba(*tone, .07 * a)
                cr.stroke()
            look.rounded(cr, x, y, w, h, r)
            cr.set_source_rgba(*tone, .1 * a)
            cr.fill()
            look.rounded(cr, x, y, w, h, r)             # a dark line under it, for windows that are bright themselves
            cr.set_line_width(4.5)
            cr.set_source_rgba(*look.SOLID, .35 * a)
            cr.stroke()
        look.rounded(cr, x + 1.25, y + 1.25, w - 2.5, h - 2.5, r)
        cr.set_line_width(2.5)
        cr.set_source_rgba(*tone, a)
        cr.stroke()

    def _ring(self, cr, t, now, hard, g) -> None:
        """As a hand draws it: not quite round, and the end runs past the beginning."""
        x, y, w, h = t["rect"]
        dx, dy = max(14, w * .12), max(12, h * .3)
        cx, cy, rw, rh = x + w / 2, y + h / 2, w / 2 + dx, h / 2 + dy
        a, k = self._seen(t, now, .05), 1.0 if look.still() else min(1.0, (now - t["at"]) / .55)
        k = k * k * (3 - 2 * k)
        cr.new_path()
        for i in range(int(110 * k) + 1):
            v = -2.2 + i / 100 * 2 * math.pi
            drift = 1 + .035 * math.sin(v * 2 + .6) + .05 * i / 110
            cr.line_to(cx + rw * drift * math.cos(v), cy + rh * drift * math.sin(v))
        cr.set_line_cap(look.cairo.LINE_CAP_ROUND)
        cr.set_line_join(look.cairo.LINE_JOIN_ROUND)
        cr.set_line_width(7.5)
        cr.set_source_rgba(*look.SOLID, .5 * a)
        cr.stroke_preserve()
        cr.set_line_width(4.5)
        cr.set_source_rgba(*look.LIME, a)
        cr.stroke()
        if t["text"] and k > .6 and g.x <= cx < g.x + g.width and g.y <= cy < g.y + g.height:         # not once more at the edge of the other screen
            lay = self._text(cr, t["text"][:80], 13, 600)
            tw, th = lay.get_pixel_size()
            pw, ph = tw + u(20), th + u(10)
            px = max(g.x + 6, min(g.x + g.width - pw - 6, cx - pw / 2))
            py = cy + rh * 1.08 + 8
            if py + ph > g.y + g.height - 6:
                py = max(g.y + 6, cy - rh * 1.08 - 8 - ph)
            look.rounded(cr, px, py, pw, ph, ph / 2)
            cr.set_source_rgba(*look.SOLID, a if hard else .94 * a)
            cr.fill_preserve()
            cr.set_line_width(1)
            cr.set_source_rgba(1, 1, 1, .16 * a)
            cr.stroke()
            cr.move_to(px + u(10), py + u(5))
            cr.set_source_rgba(*look.INK, a)
            look.PangoCairo.show_layout(cr, lay)

    def _text(self, cr, text: str, size: float, weight: int):
        lay = look.PangoCairo.create_layout(cr)
        f = look.Pango.FontDescription.from_string("Inter, Adwaita Sans, Cantarell, Noto Sans, Sans")
        f.set_absolute_size(u(size) * look.Pango.SCALE)
        f.set_weight(look.Pango.Weight(weight))
        lay.set_font_description(f)
        lay.set_text(text, -1)
        return lay

    def _badge(self, cr, b, g, a, hard) -> None:
        x, y, bw, bh = b["rect"]
        lay = self._text(cr, str(b["n"]), 13, 700)
        tw, th = lay.get_pixel_size()
        cx, cy = x + bw / 2, y + bh / 2
        if not hard:
            look.rounded(cr, cx - bw / 2 - 1, cy - bh / 2 + .5, bw + 2, bh + 2, u(7) + 1)
            cr.set_source_rgba(0, 0, 0, .3 * a)
            cr.fill()
        look.rounded(cr, cx - bw / 2, cy - bh / 2, bw, bh, u(7))
        cr.set_source_rgba(*look.LIME, a)
        cr.fill_preserve()
        cr.set_line_width(1.5)
        cr.set_source_rgba(*look.SOLID, a)
        cr.stroke()
        cr.move_to(cx - tw / 2, cy - th / 2)
        look.PangoCairo.show_layout(cr, lay)

    def _arrow(self, cr, now, hard) -> None:
        x, y = self._point(now)
        p, a = self.pointer, self._seen(self.pointer, now, .05)
        t = now - p["at"]
        s = 1.0 if look.still() or not .16 < t < .5 else 1 - .18 * math.sin((t - .16) / .34 * math.pi)
        w, h = u(21) * s, u(25) * s

        def shape(dx=0.0, dy=0.0):
            cr.move_to(x + dx, y + dy)
            cr.line_to(x + dx + w * .98, y + dy + h * .6)
            cr.line_to(x + dx + w * .5, y + dy + h * .67)
            cr.line_to(x + dx + w * .2, y + dy + h)
            cr.close_path()
        cr.set_line_join(look.cairo.LINE_JOIN_ROUND)
        if not hard:
            for i in range(4):
                shape(0, 3)
                cr.set_line_width(2 + 2.5 * i)
                cr.set_source_rgba(0, 0, 0, .09 * a)
                cr.stroke()
        shape()
        cr.set_source_rgba(*look.LIME, a)
        cr.fill_preserve()
        cr.set_line_width(1.8)
        cr.set_source_rgba(*look.SOLID, a)
        cr.stroke()
