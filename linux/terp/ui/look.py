"""How TerpPilot looks: its colours, its style sheet, its icons and small widgets, and which display it draws on.

Lime is on or working, amber needs the user, grey is stopped, red went wrong. Nothing else is coloured."""
from __future__ import annotations

import math
import os
import re
import socket
import struct
import time
from pathlib import Path

LIME, AMBER, RED = (.714, 1, .231), (1, .71, .271), (1, .478, .42)
INK, DIM, OFF = (.957, .965, .941), (.651, .675, .624), (.482, .506, .455)
SOLID, DEEP, ON_LIME = (.055, .059, .047), (.036, .04, .03), (.067, .086, .039)
NAME = "terppilot"


# ---- which display ----

def wayland_globals(name: str | None = None, wait: float = 1.0) -> set[str]:
    """What this Wayland display offers, asked on the wire: GTK has to be told which display to use before it opens one."""
    name = name or os.environ.get("WAYLAND_DISPLAY") or ""
    if not name:
        return set()
    at = name if name.startswith("/") else os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid(), name)
    out, data = set(), b""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(wait)
            s.connect(at)
            s.sendall(struct.pack("=III", 1, 12 << 16 | 1, 2) + struct.pack("=III", 1, 12 << 16 | 0, 3))      # get_registry as 2, then sync as 3
            end = time.monotonic() + wait
            while time.monotonic() < end:
                got = s.recv(65536)
                if not got:
                    return out
                data += got
                while len(data) >= 8:
                    who, head = struct.unpack_from("=II", data)
                    size = head >> 16
                    if size < 8 or len(data) < size:
                        break
                    if who == 3:
                        return out
                    if who == 2 and head & 0xffff == 0:
                        n = struct.unpack_from("=I", data, 12)[0]
                        out.add(data[16:16 + max(0, n - 1)].decode("ascii", "replace"))
                    data = data[size:]
    except (OSError, struct.error):
        pass
    return out


def choose() -> str:
    """"layer" on Wayland with layer-shell, else "x11": also on GNOME, where a normal Wayland window can neither stay above, nor stand where it should, nor stay out of the keyboard's way.
    "wayland" is what is left without XWayland: a small normal window."""
    way = bool(os.environ.get("WAYLAND_DISPLAY"))
    if way and os.environ.get("TERPPILOT_UI") != "x11" and "zwlr_layer_shell_v1" in wayland_globals():
        try:
            import gi
            gi.require_version("GtkLayerShell", "0.1")
            return "layer"
        except (ImportError, ValueError):
            pass
    return "x11" if os.environ.get("DISPLAY") else "wayland" if way else ""


KIND = ""


def start() -> str:
    """Gets GTK going, once, on the main thread. Gives the kind of display."""
    global KIND, Gtk, Gdk, GLib, Pango, PangoCairo, cairo
    if KIND:
        return KIND
    kind = choose()
    if not kind:
        raise RuntimeError("there is no desktop to draw on: neither WAYLAND_DISPLAY nor DISPLAY is set")
    os.environ["GDK_BACKEND"] = "x11" if kind == "x11" else "wayland"
    os.environ.pop("GTK_THEME", None)                   # it would beat the style of the settings window
    try:
        import cairo
        import gi
        gi.require_foreign("cairo", "Context")
    except (AttributeError, ImportError, OSError, RuntimeError, TypeError, ValueError) as e:
        raise RuntimeError("GTK needs the Cairo bridge to draw controls. Run terppilot doctor for the packages to install.") from e
    from gi.repository import GLib
    GLib.set_prgname(NAME)                              # before GTK, which starts as it is imported and names its windows after the program
    GLib.set_application_name("TerpPilot")
    if kind == "layer":
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell         # noqa: F401  before GTK
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Gdk, Gtk, Pango, PangoCairo
    Gdk.set_program_class(NAME)
    if not Gtk.init_check([])[0]:
        raise RuntimeError("the desktop did not let TerpPilot open a window")
    KIND = kind
    s = Gtk.Settings.get_default()
    high = "contrast" in (s.get_property("gtk-theme-name") or "").lower()
    s.set_property("gtk-theme-name", "Adwaita")         # only in this program: a base that is the same everywhere
    s.set_property("gtk-application-prefer-dark-theme", True)
    Gtk.Window.set_default_icon_from_file(str(Path(__file__).with_name("terppilot.svg"))) if _icon_ok() else None
    _style(high)
    s.connect("notify::gtk-xft-dpi", lambda *a: _style(high))
    return KIND


def _icon_ok() -> bool:
    from gi.repository import GdkPixbuf
    try:
        GdkPixbuf.Pixbuf.new_from_file_at_size(str(Path(__file__).with_name("terppilot.svg")), 64, 64)
        return True
    except Exception:           # no SVG loader: then without a picture
        return False


ZOOM = 1.0
_sheet = None


def u(n: float) -> int:
    """A length, at the size of text the user has set. (The scale of the screen itself is GTK's business.)"""
    return round(n * ZOOM)


def still() -> bool:
    """The user wants no movement."""
    return not Gtk.Settings.get_default().get_property("gtk-enable-animations")


def _style(high: bool = False) -> None:
    global ZOOM, _sheet
    dpi = Gdk.Screen.get_default().get_resolution()
    ZOOM = max(.75, min(3.0, dpi / 96)) if dpi > 0 else 1.0
    css = CSS.replace("@dim@", "#d6dacf" if high else "#a6ac9f").replace("@hair@", "rgba(255,255,255,.45)" if high else "rgba(255,255,255,.1)")
    css = re.sub(r"(\d+(?:\.\d+)?)px", lambda m: "%gpx" % (float(m[1]) * ZOOM if float(m[1]) > 1.5 else float(m[1])), css)
    fresh = Gtk.CssProvider()
    fresh.load_from_data(css.encode())
    screen = Gdk.Screen.get_default()
    if _sheet:
        Gtk.StyleContext.remove_provider_for_screen(screen, _sheet)
    Gtk.StyleContext.add_provider_for_screen(screen, fresh, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    _sheet = fresh


CSS = """
.terp, .terp * { font-family: "Inter", "Adwaita Sans", "Cantarell", "Noto Sans", "Ubuntu", sans-serif; text-shadow: none; -gtk-icon-shadow: none; }
.terp { color: #f4f6f0; font-size: 15px; background: none; }
.terp label { background: none; color: inherit; }
.terp label.dim, .terp .dim { color: @dim@; }
.terp label.small { font-size: 13px; }
.terp label.lime { color: #b6ff3b; } .terp label.amber { color: #ffb545; } .terp label.red { color: #ff7a6b; }
.terp label.line { font-size: 15px; font-weight: 500; } .terp label.plain { font-weight: 400; }
.terp label.clock { font-size: 13px; color: @dim@; font-feature-settings: "tnum"; }
.terp label selection { background: rgba(182,255,59,.35); color: #fff; }
.terp button { background: rgba(255,255,255,.085); color: #f4f6f0; border: none; border-radius: 999px; box-shadow: none; outline: none; min-height: 34px; min-width: 0; padding: 0 15px; margin: 0; font-size: 13.5px; font-weight: 500; transition: background 120ms ease-out; }
.terp button label { font-size: 13.5px; }
.terp button:hover { background: rgba(255,255,255,.16); }
.terp button:active { background: rgba(255,255,255,.22); }
.terp button:focus, .terp switch:focus, .terp checkbutton:focus { outline: 2px solid rgba(244,246,240,.9); outline-offset: 1px; -gtk-outline-radius: 99px; }
.terp button:disabled { opacity: .42; }
.terp button.main { background: #b6ff3b; color: #11160a; font-weight: 600; } .terp button.main:hover { background: #ccff78; }
.terp button.amber { background: #f2b04a; color: #11160a; font-weight: 600; } .terp button.amber:hover { background: #ffc76e; }
.terp button.tall { min-height: 42px; } .terp button.low { min-height: 30px; padding: 0 13px; }
.terp button.round { background: none; min-width: 34px; min-height: 34px; padding: 0; color: @dim@; } .terp button.round:hover, .terp button.round.on { background: rgba(255,255,255,.08); color: #f4f6f0; }
.terp entry { background: rgba(255,255,255,.045); color: #f4f6f0; caret-color: #b6ff3b; border: 1px solid @hair@; border-radius: 10px; box-shadow: none; outline: none; min-height: 34px; padding: 0 12px; font-size: 14px; }
.terp entry:focus { border-color: rgba(255,255,255,.34); }
.terp entry placeholder { color: @dim@; } .terp entry selection { background: rgba(182,255,59,.35); color: #fff; }
.terp entry.bare { background: none; border: none; padding: 0; font-size: 15px; min-height: 30px; }
.terp .asked { background: rgba(255,255,255,.05); border-radius: 14px; padding: 12px 14px; } .terp .asked label { font-size: 16px; }
.terp .step { font-size: 13px; }
.terp scrolledwindow, .terp viewport { background: none; border: none; }
.terp scrolledwindow undershoot, .terp scrolledwindow overshoot { background: none; border: none; }
.terp scrollbar { background: none; border: none; } .terp scrollbar slider { background: rgba(255,255,255,.22); border: none; border-radius: 99px; min-width: 5px; min-height: 30px; margin: 3px; }
.terp scrollbar slider:hover { background: rgba(255,255,255,.4); }

window.terp.page { background: #0a0a08; } .terp decoration { box-shadow: 0 8px 30px rgba(0,0,0,.45); border-radius: 14px; } window.terp.page { border-radius: 0 0 14px 14px; }
window.terp.page.solid-csd, window.terp.page.tiled, window.terp.page.maximized, window.terp.page.fullscreen { border-radius: 0; } window.terp.page.solid-csd headerbar, window.terp.page.tiled headerbar, window.terp.page.maximized headerbar, window.terp.page.tiled .side, window.terp.page.maximized .side, window.terp.page.solid-csd .side { border-radius: 0; }
window.terp.page.tiled decoration, window.terp.page.maximized decoration { border-radius: 0; } window.terp.page.solid-csd decoration { margin: 0; padding: 3px; border-radius: 0; background: #1d1f1a; box-shadow: none; }
.terp .side { background: #0f100d; border-right: 1px solid rgba(255,255,255,.06); padding: 0 11px 14px 11px; border-radius: 0 0 0 14px; }
.terp headerbar { background: #0a0a08; border: none; box-shadow: none; min-height: 40px; padding: 0 8px; border-radius: 14px 14px 0 0; }
.terp headerbar button.titlebutton { min-width: 28px; min-height: 28px; padding: 0; background: none; color: @dim@; } .terp headerbar button.titlebutton:hover { background: rgba(255,255,255,.1); color: #f4f6f0; }
.terp .brand { font-size: 15px; font-weight: 700; }
.terp button.place { background: none; border-radius: 10px; padding: 0 9px; min-height: 34px; } .terp button.place label { font-size: 14px; font-weight: 400; color: rgba(244,246,240,.8); }
.terp button.place:hover { background: rgba(255,255,255,.045); } .terp button.place.on { background: rgba(255,255,255,.08); } .terp button.place.on label { font-weight: 600; color: #f4f6f0; }
.terp .key { background: rgba(255,255,255,.08); border: 1px solid @hair@; border-radius: 6px; padding: 3px 7px; font-size: 12px; font-weight: 500; }
.terp .key.big { font-size: 24px; padding: 10px 16px; border-radius: 12px; }
.terp .title { font-family: "Inter Display", "Inter", "Adwaita Sans", "Cantarell", "Noto Sans", sans-serif; font-size: 26px; font-weight: 700; } .terp .title.huge { font-size: 38px; } .terp .title.mid { font-size: 28px; } .terp .title.less { font-size: 19px; }
.terp .heading { font-size: 13px; font-weight: 600; color: @dim@; }
.terp .block { background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.07); border-radius: 18px; }
.terp .inline { padding: 13px 18px; } .terp .split { background: rgba(255,255,255,.07); min-height: 1px; margin-left: 18px; } .terp .side .split { margin-left: 8px; margin-right: 8px; }
.terp .name { font-size: 15px; font-weight: 500; } .terp .about { font-size: 13px; color: @dim@; } .terp .talk { font-size: 16px; color: @dim@; }
.terp .about.red { color: #ff7a6b; } .terp .about.off { color: #7b8174; }
.terp .bigentry { background: rgba(255,255,255,.045); border: 1px solid @hair@; border-radius: 99px; padding: 7px 7px 7px 20px; }
.terp button.row { background: none; border-radius: 9px; min-height: 32px; padding: 0 12px; } .terp button.row label { font-size: 14.5px; font-weight: 400; } .terp button.row:hover { background: rgba(255,255,255,.045); } .terp button.row:hover label { color: #b6ff3b; }
.terp button.flat { background: none; border-radius: 17px; padding: 13px 18px; min-height: 0; } .terp button.flat:hover { background: rgba(255,255,255,.03); } .terp button.flat label.name { font-size: 15px; } .terp button.flat label.about { font-size: 13px; font-weight: 400; } .terp button.flat:disabled { opacity: .5; }
.terp switch { background: rgba(255,255,255,.14); border: none; border-radius: 99px; min-width: 44px; min-height: 25px; box-shadow: none; outline: none; color: transparent; font-size: 1px; } .terp switch:checked { background: #b6ff3b; }
.terp switch slider { background: #f4f6f0; border: none; border-radius: 99px; min-width: 18px; min-height: 18px; margin: 3.5px; box-shadow: none; } .terp switch:checked slider { background: #11160a; } .terp switch image { color: transparent; }
.terp combobox button { border-radius: 10px; } .terp combobox arrow { color: @dim@; min-width: 14px; min-height: 14px; }
menu, .menu { background: #191a17; color: #f4f6f0; border: 1px solid rgba(255,255,255,.12); border-radius: 10px; padding: 5px; font-size: 14px; } menuitem { padding: 6px 10px; border-radius: 6px; } menuitem:hover { background: rgba(255,255,255,.1); color: #f4f6f0; }
.terp checkbutton { font-size: 13.5px; } .terp checkbutton check { border: 1.5px solid #7b8174; background: none; border-radius: 5px; min-width: 16px; min-height: 16px; box-shadow: none; } .terp checkbutton check:checked { background: #b6ff3b; border-color: #b6ff3b; color: #11160a; }
tooltip, tooltip * { background: #191a17; color: #f4f6f0; border-radius: 7px; font-size: 13px; }
"""


# ---- drawing ----

def rounded(cr, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0, min(r, w / 2, h / 2))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def _lines(*parts):
    """An icon from strokes on a field of 24 by 24: lists of points, ("o", x, y, r) circles, ("a", x, y, r, from, to) arcs in degrees, ("r", x, y, w, h, radius) boxes."""
    def draw(cr):
        for p in parts:
            cr.new_path()
            if p[0] == "o":
                cr.arc(p[1], p[2], p[3], 0, 2 * math.pi)
            elif p[0] == "a":
                cr.arc(p[1], p[2], p[3], math.radians(p[4]), math.radians(p[5]))
            elif p[0] == "r":
                rounded(cr, *p[1:])
            else:
                for i, q in enumerate(p):
                    (cr.line_to if i else cr.move_to)(*q)
            cr.stroke()
    return draw


ICONS = dict(
    keyboard=_lines(("r", 2.5, 6, 19, 12.5, 2.5), [(6.5, 10), (6.6, 10)], [(10.1, 10), (10.2, 10)], [(13.8, 10), (13.9, 10)], [(17.4, 10), (17.5, 10)], [(8, 14.6), (16, 14.6)]),
    window=_lines(("r", 3, 4.5, 18, 15, 3), [(3, 9.2), (21, 9.2)]),
    speaker=_lines([(4, 9.5), (4, 14.5), (7.2, 14.5), (12, 18.6), (12, 5.4), (7.2, 9.5), (4, 9.5), (4, 11)], ("a", 12.2, 12, 4.2, -45, 45), ("a", 12.2, 12, 8, -45, 45)),
    silent=_lines([(4, 9.5), (4, 14.5), (7.2, 14.5), (12, 18.6), (12, 5.4), (7.2, 9.5), (4, 9.5), (4, 11)], [(16, 9.5), (21, 14.5)], [(21, 9.5), (16, 14.5)]),
    mic=_lines(("r", 9, 3, 6, 11, 3), ("a", 12, 11.2, 6.3, 0, 180), [(12, 17.6), (12, 21)]),
    muted=_lines(("r", 9, 3, 6, 11, 3), ("a", 12, 11.2, 6.3, 0, 180), [(12, 17.6), (12, 21)], [(4, 3.5), (20, 20.5)]),
    stop=_lines(("r", 7.5, 7.5, 9, 9, 1.5), [(9, 9.6), (15, 9.6)], [(9, 12), (15, 12)], [(9, 14.4), (15, 14.4)]),
    up=_lines([(12, 19), (12, 5)], [(6, 11), (12, 5), (18, 11)]),
    home=_lines([(4, 10), (4, 14)], [(8, 7), (8, 17)], [(12, 3.5), (12, 20.5)], [(16, 7), (16, 17)], [(20, 10), (20, 14)]),
    brain=_lines(("o", 12, 12, 3.2), ("o", 4.8, 6.5, 1.8), ("o", 19.2, 6.5, 1.8), ("o", 4.8, 17.5, 1.8), ("o", 19.2, 17.5, 1.8), [(6.3, 7.6), (9.4, 10)], [(17.7, 7.6), (14.6, 10)], [(6.3, 16.4), (9.4, 14)], [(17.7, 16.4), (14.6, 14)]),
    screen=_lines(("r", 2.5, 4, 19, 13, 2.5), [(8.5, 20.5), (15.5, 20.5)], [(12, 17), (12, 20.5)]),
    lock=_lines(("r", 5, 10.5, 14, 10, 2.5), ("a", 12, 8, 4, 180, 360), [(8, 8), (8, 10.5)], [(16, 8), (16, 10.5)]),
    history=_lines(("o", 12, 12, 9), [(12, 7), (12, 12), (15.6, 14)]),
    routines=_lines([(4, 11), (4, 7.5), (19.5, 7.5)], [(16.5, 4.2), (19.8, 7.5), (16.5, 10.8)], [(20, 13), (20, 16.5), (4.5, 16.5)], [(7.5, 13.2), (4.2, 16.5), (7.5, 19.8)]),
    memory=_lines([(6.5, 21), (6.5, 3.5), (17.5, 3.5), (17.5, 21), (12, 16.6), (6.5, 21), (6.5, 19)]),
    health=_lines([(2.5, 12.5), (7, 12.5), (9.8, 5), (14.2, 19), (17, 12.5), (21.5, 12.5)]),
    about=_lines(("o", 12, 12, 9), [(12, 11), (12, 16.5)], [(12, 7.6), (12, 7.7)]),
    check=_lines([(5, 12.8), (10, 17.5), (19, 7)]),
    cross=_lines([(6.5, 6.5), (17.5, 17.5)], [(17.5, 6.5), (6.5, 17.5)]),
    minus=_lines([(6, 12), (18, 12)]),
    plus=_lines([(6, 12), (18, 12)], [(12, 6), (12, 18)]),
    pencil=_lines([(4.5, 19.5), (5.5, 15), (16, 4.5), (19.5, 8), (9, 18.5), (4.5, 19.5), (5, 17.5)]),
    bolt=_lines([(13, 3), (5.5, 13.5), (11.5, 13.5), (10.5, 21), (18.5, 10), (12.5, 10), (13, 3), (11, 6)]),
    down=_lines([(12, 5), (12, 19)], [(6, 13), (12, 19), (18, 13)]),
    dots=_lines(("o", 12, 12, 2.2)),
)


def icon(name: str, size: float = 16, colour: tuple | None = None):
    """A small drawing in the colour of the text around it."""
    a = Gtk.DrawingArea()
    a.name_, a.colour = name, colour
    a.set_size_request(u(size), u(size))
    a.set_valign(Gtk.Align.CENTER)
    a.set_halign(Gtk.Align.CENTER)

    def draw(w, cr):
        c = w.colour or w.get_style_context().get_color(w.get_state_flags())
        cr.set_source_rgba(*c) if w.colour else Gdk.cairo_set_source_rgba(cr, c)
        s = min(w.get_allocated_width(), w.get_allocated_height()) / 24
        cr.translate((w.get_allocated_width() - 24 * s) / 2, (w.get_allocated_height() - 24 * s) / 2)
        cr.scale(s, s)
        cr.set_line_width(2)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        ICONS[w.name_](cr)
    a.connect("draw", draw)
    a.set_no_show_all(False)
    return a


def role(name: str):
    import gi
    gi.require_version("Atk", "1.0")
    from gi.repository import Atk
    return getattr(Atk.Role, name, None)


def named(w, name: str, about: str = "", role=None):
    """What a screen reader calls it."""
    a = w.get_accessible()
    if a:
        a.set_name(name)
        if about:
            a.set_description(about)
        if role is not None:
            a.set_role(role)
    return w


def classes(w, *names):
    for n in names:
        w.get_style_context().add_class(n)
    return w


def label(text: str = "", *css, wrap: bool = False, x: float = 0, select: bool = False, chars: int = 0):
    w = Gtk.Label(label=text, xalign=x)
    classes(w, *css)
    if wrap:
        w.set_line_wrap(True)
        w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        w.set_max_width_chars(chars or 1)
        if not chars:
            w.set_hexpand(True)
    if select:
        w.set_selectable(True)
        w.set_can_focus(False)
    return w


def button(text: str, go=None, *css, name: str = ""):
    b = Gtk.Button(label=text)
    classes(b, *css)
    b.set_valign(Gtk.Align.CENTER)
    if go:
        b.connect("clicked", lambda *_: go())
    if name:
        named(b, name)
    return b


def hinted(e) -> None:
    """GTK 3 takes the hint out of an empty box as soon as the cursor is in it. Here it stays until something is typed."""
    def draw(w, cr):
        if w.has_focus() and not w.get_text() and w.get_placeholder_text():
            lay = w.create_pango_layout(w.get_placeholder_text())
            c = w.get_style_context()
            pad = c.get_padding(c.get_state()).left + c.get_border(c.get_state()).left
            cr.move_to(pad + 1, (w.get_allocated_height() - lay.get_pixel_size()[1]) / 2)
            cr.set_source_rgb(*DIM)
            PangoCairo.show_layout(cr, lay)
        return False
    e.connect_after("draw", draw)


def round_(pic: str, name: str, go, *css, size: float = 16):
    b = Gtk.Button()
    b.pic = icon(pic, size)
    b.add(b.pic)
    classes(b, "round", *css)
    b.set_tooltip_text(name)
    b.set_valign(Gtk.Align.CENTER)
    b.connect("clicked", lambda *_: go())
    return named(b, name)


def switch(on: bool, go, name: str):
    s = Gtk.Switch(active=on)
    s.set_valign(Gtk.Align.CENTER)
    s.connect("notify::active", lambda w, _: go(w.get_active()))
    return named(s, name)


REST = (.24, .5, .86, .5, .24)


class Mark:
    """The five bars. They rest when nobody speaks, move with a voice, and roll while Terp works."""
    def __init__(self, size: float = 26):
        self.size, self.mood, self.talks, self.level, self._to, self._bars, self._tick, self._last = size, "off", False, 0.0, 0.0, list(REST), 0, 0
        self.w = Gtk.DrawingArea()
        self.w.set_size_request(u(size), u(size))
        self.w.set_valign(Gtk.Align.CENTER)
        self.w.connect("draw", self._draw)
        self.w.connect("map", lambda *_: self._go())
        self.w.connect("unmap", lambda *_: self._halt())

    def set(self, mood: str, talks: bool = False) -> None:
        if (mood, talks) != (self.mood, self.talks):
            self.mood, self.talks = mood, talks
            self._go()

    def hear(self, x: float) -> None:
        self._to = max(0.0, min(1.0, x))
        if self.mood == "on":
            self._go()

    def _go(self) -> None:
        self.w.queue_draw()
        if not self._tick and self.w.get_mapped():
            self._tick = GLib.timeout_add(28, self._step)

    def _halt(self) -> None:
        if self._tick:
            GLib.source_remove(self._tick)
            self._tick = 0

    def _want(self, t: float) -> list[float]:
        if still() and (self.talks or self.mood == "working"):
            return [.4] * 5
        if self.talks:
            return [.24 + .3 * abs(math.sin(t * 5.3 + i * 1.7)) + .24 * abs(math.sin(t * 8.1 - i)) for i in range(5)]
        if self.mood == "working":
            return [.36 + .24 * math.sin(t * 4.4 - i * .9) for i in range(5)]
        if self.mood == "on":
            v = self.level ** .7
            return [.17 + .83 * v * k * (.72 + .28 * math.sin(t * 11 + i * 2.1)) for i, k in enumerate((.55, .85, 1, .8, .5))]
        return list(REST)

    def _step(self) -> bool:
        self.level += (self._to - self.level) * (.55 if self._to > self.level else .2)
        self._to *= .93                                     # nobody says "silence": it is what comes without news
        want = self._want(time.monotonic())
        new = [b + (w - b) * .4 for b, w in zip(self._bars, want)]
        if max(abs(a - b) for a, b in zip(new, self._bars)) > .002:
            self._bars = new
            self.w.queue_draw()
        elif not self.talks and self.mood != "working" and self.level < .01:
            self._tick = 0
            return False
        return True

    def _draw(self, w, cr):
        s = min(w.get_allocated_width(), w.get_allocated_height())
        cr.set_source_rgb(*dict(off=OFF, on=LIME, working=LIME, ask=AMBER, broken=RED)[self.mood])
        wide, gap = s * .115, s * .095
        x = (w.get_allocated_width() - 5 * wide - 4 * gap) / 2
        for b in self._bars:
            h = max(s * .15, s * .86 * b)
            rounded(cr, x, (w.get_allocated_height() - h) / 2, wide, h, wide / 2)
            cr.fill()
            x += wide + gap


def as_layer(win, layer: str, space: int = 0) -> None:
    """Puts a window on a layer of its own, above the others and without the keyboard. Layer-shell only."""
    from gi.repository import GtkLayerShell as L
    L.init_for_window(win)
    L.set_namespace(win, NAME)
    L.set_layer(win, getattr(L.Layer, layer))
    L.set_exclusive_zone(win, space)
    L.set_keyboard_mode(win, L.KeyboardMode.NONE)
