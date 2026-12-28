"""The window that lab/wlr_live.py works in: a text box, and coloured squares that write down what the mouse does. python wlr_window.py 3|4 STATE.json TITLE"""
import json
import os
import sys

import gi

GTK4 = sys.argv[1] == "4"
for name in ("Gtk", "Gdk"):
    gi.require_version(name, "4.0" if GTK4 else "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

SQUARES = {"red": (1, 0, 0), "green": (0, 1, 0), "blue": (0, 0, 1), "yellow": (1, 1, 0)}
log = []


def spots(w, h):
    return {"red": (10, 10), "green": (w - 26, 10), "blue": (10, h - 26), "yellow": (w - 26, h - 26)}


def hit(x, y):
    for name, (a, b) in spots(area.get_allocated_width(), area.get_allocated_height()).items():
        if a <= x < a + 16 and b <= y < b + 16:
            return name
    return ""


def note(what, x=0, y=0, **more):
    log.append(dict(what=what, on=hit(x, y), x=x, y=y, **more))
    save()


def save(*_):
    b = box.get_buffer()
    with open(sys.argv[2] + ".new", "w") as f:
        json.dump(dict(text=b.get_text(b.get_start_iter(), b.get_end_iter(), True), log=log), f)
    os.replace(sys.argv[2] + ".new", sys.argv[2])


def draw(_, c, *size):
    w, h = area.get_allocated_width(), area.get_allocated_height()
    c.set_source_rgb(1, 1, 1)
    c.paint()
    for name, (x, y) in spots(w, h).items():
        c.set_source_rgb(*SQUARES[name])
        c.rectangle(x, y, 16, 16)
        c.fill()


def fill(window):
    global box, area
    inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    box, area = Gtk.TextView(), Gtk.DrawingArea()
    frame = Gtk.ScrolledWindow()
    frame.set_size_request(-1, 120)
    box.set_wrap_mode(Gtk.WrapMode.CHAR)
    area.set_vexpand(True)
    area.set_hexpand(True)
    box.get_buffer().connect("changed", save)
    if GTK4:
        frame.set_child(box)
        inside.append(frame)
        inside.append(area)
        window.set_child(inside)
        area.set_draw_func(lambda a, c, w, h: draw(a, c))
        click = Gtk.GestureClick(button=0)
        click.connect("pressed", lambda g, n, x, y: note("down", x, y, button=g.get_current_button(), n=n))
        click.connect("released", lambda g, n, x, y: note("up", x, y, button=g.get_current_button(), n=n))
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.BOTH_AXES)
        wheel.connect("scroll", lambda c, dx, dy: note("wheel", dx=dx, dy=dy))
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda c, v, code, s: note("key", key=Gdk.keyval_name(v), state=int(s) & 0x400000d))
        window.add_controller(keys)
        area.add_controller(click)
        area.add_controller(wheel)
        window.present()
    else:
        frame.add(box)
        inside.pack_start(frame, False, False, 0)
        inside.pack_start(area, True, True, 0)
        window.add(inside)
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
        area.connect("draw", draw)
        counts = {Gdk.EventType.BUTTON_PRESS: 1, Gdk.EventType._2BUTTON_PRESS: 2, Gdk.EventType._3BUTTON_PRESS: 3}
        area.connect("button-press-event", lambda a, e: note("down", e.x, e.y, button=e.button, n=counts[e.type]))
        area.connect("button-release-event", lambda a, e: note("up", e.x, e.y, button=e.button, n=1))
        area.connect("scroll-event", lambda a, e: note("wheel", dx=e.get_scroll_deltas()[1], dy=e.get_scroll_deltas()[2]))
        window.connect("key-press-event", lambda a, e: note("key", key=Gdk.keyval_name(e.keyval), state=int(e.state) & 0x400000d))
        window.show_all()
    box.grab_focus()
    save()


app = Gtk.Application(application_id="org.terp.lab" + sys.argv[1], flags=Gio.ApplicationFlags.NON_UNIQUE)


def start(a):
    w = Gtk.ApplicationWindow(application=a, title=sys.argv[3])
    w.set_default_size(500, 400)
    fill(w)


app.connect("activate", start)
GLib.timeout_add_seconds(120, app.quit)
app.run()
