"""The bar on GNOME: python lab/ui_gnome.py FOLDER, inside a gnome-shell that was started with --unsafe-mode --headless. Who has the keyboard is asked from the shell."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dbus             # noqa: E402

shell = dbus.SessionBus().get_object("org.gnome.Shell", "/org/gnome/Shell")
to = Path(sys.argv[1])
to.mkdir(parents=True, exist_ok=True)


def ask(js):
    ok, v = shell.Eval(js, dbus_interface="org.gnome.Shell", timeout=10)
    return str(v)


def shot(name):
    o = dbus.SessionBus().get_object("org.gnome.Shell.Screenshot", "/org/gnome/Shell/Screenshot")
    o.Screenshot(False, False, str(to / f"{name}.png"), dbus_interface="org.gnome.Shell.Screenshot", timeout=20)


APP = "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk; w=Gtk.Window(title='notes'); w.set_default_size(700,500); w.add(Gtk.Entry(valign=1)); w.show_all(); Gtk.main()"
app = subprocess.Popen([sys.executable, "-c", APP], env={**os.environ, "GDK_BACKEND": "wayland"})
from terp.ui import Ui          # noqa: E402

ui, bad = Ui({}), []


def focus():
    time.sleep(.7)
    return ask("global.display.focus_window ? global.display.focus_window.get_title() : ''").strip('"')


def check(what, ok, more=""):
    print("ok  " if ok else "BAD ", what, more, flush=True)
    ok or bad.append(what)


def play():
    try:
        time.sleep(2.5)
        print(ui.kind, ask("JSON.stringify(global.get_window_actors().map(a => [a.meta_window.get_title(), a.meta_window.get_layer(), a.meta_window.get_window_type()]))"))
        check("the app has the keyboard", focus() == "notes", focus())
        for name, go in dict(listening=lambda: ui.show("listening", text="Open the notes"), asks=lambda: ui.ask("Send: “Hi, we'll be closed on Monday.”", print), done=lambda: ui.show("done", text="Done.", took=.4), marks=lambda: (ui.mark((300, 200, 160, 40), "Save"), ui.numbers([(100 + 90 * i, 500, 60, 30) for i in range(5)]))).items():
            go()
            f = focus()
            check(f"{name}: it keeps it", f == "notes", f)
            shot(name)
        print(ask("JSON.stringify(global.get_window_actors().map(a => { let r = a.meta_window.get_frame_rect(); return [a.meta_window.get_title(), a.meta_window.get_layer(), a.meta_window.above, r.x, r.y, r.width, r.height]; }))"))
        ui.show("typing")
        f = focus()
        check("typing: the bar has it", f == "TerpPilot", f)
        shot("typing")
        ui.show("hidden")
        f = focus()
        check("afterwards the app has it again", f == "notes", f)
        ui.open_settings("brain")
        f = focus()
        check("the window opens in front", f == "TerpPilot", f)
        time.sleep(.5)
        shot("settings")
    finally:
        ui.quit()


threading.Thread(target=play, daemon=True).start()
ui.run()
app.kill()
sys.exit(bool(bad))
