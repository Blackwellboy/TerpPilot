"""Pictures of everything the user sees, on the desktop this runs on: python lab/ui_shots.py FOLDER [words of the names]. The desktop has to be a virtual one."""
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect          # noqa: E402
from terp.ui import Ui              # noqa: E402

to = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ui-shots")
only = sys.argv[2:]
to.mkdir(parents=True, exist_ok=True)
now = time.time()
SETTINGS = dict(brain="claude", spots={}, private=["Slack"])
DATA = dict(
    brains=[dict(id="claude", signed=True), dict(id="chatgpt", missing="Needs Codex from OpenAI, signed in."), dict(id="server"), dict(id="anthropic")],
    history=[dict(at=now - 300, goal="Turn the volume to 30", say="Volume 30", status="done", ms=40, used_model=False, steps=["Volume 30"]),
             dict(at=now - 900, goal="Add an order for Dana, two wall clocks, high priority", say="I added a high-priority order for Dana for two wall clocks.", status="done", ms=4900, used_model=True, steps=["Wrote “Dana” in Customer", "Chose “Wall clock” in Item", "Pressed Add order"]),
             dict(at=now - 1800, goal="Send the note to the warehouse", say="Okay, I left it. Nothing was sent.", status="declined", ms=2300, used_model=True, steps=[]),
             dict(at=now - 90000, goal="Click subscribe", say="I could not confirm that it worked. Please check the window.", status="unproven", ms=6100, used_model=True, steps=["Pressed Subscribe"])],
    routines=[dict(name="stream mode", goals=["open OBS", "mute the sound", "turn on dark mode"]), dict(name="good night", goals=["pause the music", "lock the screen"])],
    notes=["Mom's birthday is on the 4th of May", "The warehouse is warehouse@example.com"],
    private=[dict(name="Slack", about="The app and its site"), dict(name="chase.com", about="This site"), dict(name="Payroll", about="Every window and page with this in its name")],
    health=[dict(name="Buttons and text of your apps", ok=True, needed=True, about="Reads the window in front and presses its buttons."), dict(name="Keys and mouse", ok=False, needed=False, about="For games, drawings and apps without readable buttons.", fix="Your desktop asks you once whether TerpPilot may control it.", act="Allow"), dict(name="Microphone", ok=False, needed=True, about="No microphone was found.", fix="Plug one in, or choose another one under Voice. Until then you can type.")],
    voices=[dict(id="", title="Best one here"), dict(id="amy", title="Amy")], mics=[dict(id="", title="As the desktop says")], ears=[dict(id="", title="Whisper small")], key=dict(anthropic=False, server=False), about=dict(version="0.1.0", desktop="Sway", hands="wlr"))


def kwin(at: str) -> bool:
    """KWin has a way of its own. It wants KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1 in KWin's environment."""
    import cairo
    import dbus
    r, w = os.pipe()
    got = bytearray()

    def read():
        while b := os.read(r, 1 << 16):
            got.extend(b)
    t = threading.Thread(target=read)
    t.start()
    try:
        o = dbus.Interface(dbus.SessionBus().get_object("org.kde.KWin", "/org/kde/KWin/ScreenShot2"), "org.kde.KWin.ScreenShot2")
        m = o.CaptureActiveScreen(dbus.Dictionary({"native-resolution": True}, signature="sv"), dbus.types.UnixFd(w), timeout=10)
    except dbus.DBusException as e:
        print(e)
        return False
    finally:
        os.close(w)
        t.join(10)
    cairo.ImageSurface.create_for_data(got, cairo.FORMAT_ARGB32, int(m["width"]), int(m["height"]), int(m["stride"])).write_to_png(at)
    return True


def grab(name: str) -> None:
    at = str(to / f"{name}.png")
    if os.environ.get("KWIN_SCREENSHOT_NO_PERMISSION_CHECKS") and kwin(at):
        return
    if ui.kind != "x11" and shutil.which("grim"):
        r = subprocess.run(["grim", at], timeout=20)
        if r.returncode == 0:
            return
    if os.environ.get("DISPLAY"):
        subprocess.run(["import", "-window", "root", at], timeout=20)


def scene(name, *steps, wait=.8):
    if only and not any(o in name for o in only):
        return
    for s in steps:
        s()
        time.sleep(.12)
    time.sleep(wait)
    grab(name)
    print(name, ui.shown, flush=True)
    ui.clear()
    time.sleep(.3)


def play():
    time.sleep(1)
    try:
        long = "Send this mail to all@example.com: " + "“Dear all, the office will be closed on Monday, and the warehouse stays open until noon. Please plan your orders. ” " * 8
        def loud():
            for i in range(20):
                ui.level(.3 + .6 * (i % 3) / 2)
                time.sleep(.03)
        near = lambda: ui._soon(ui._bar._enter, None, None)
        scene("listening-small", lambda: ui.show("listening"), loud, wait=.05)
        scene("listening-near", lambda: ui.show("listening"), near)
        scene("listening", lambda: ui.show("listening"), lambda: ui.words("Add an order for Dana, two wall clocks, high priority, and then tell me how many there are"), loud, wait=.05)
        scene("listening-long", lambda: ui.show("listening"), lambda: ui.words("Add an order for Dana, two wall clocks, high priority, and then tell me how many there are, and when that is done write to the warehouse that it is on its way"), loud, wait=.05)
        scene("working", lambda: ui.show("working", goal="Add an order for Dana"), lambda: ui.step("Chose “Wall clock” in Item"), lambda: ui.step("Wrote “Dana” in Customer"), wait=2.3)
        scene("working-near", lambda: ui.show("working", goal="Add an order for Dana"), lambda: ui.step("Opened Orders"), lambda: ui.step("Chose “Wall clock” in Item"), lambda: ui.step("Pressed Add", False), lambda: ui.step("Wrote “Dana” in Customer"), near, wait=2.3)
        scene("asks", lambda: ui.show("listening"), lambda: ui.ask("Send: “Hi, we'll be closed on Monday, December 28.”", lambda y: None))
        scene("asks-long", lambda: ui.ask(long, lambda y: None))
        scene("done", lambda: ui.show("done", text="I added a high-priority order for Dana for two wall clocks.", took=4.9))
        scene("done-undo", lambda: ui.show("done", text="Archived it", took=.3, undo=True))
        scene("typing", lambda: ui.show("typing"))
        scene("typing-text", lambda: ui.show("typing", text="Reply to Dana that it is on its way"))
        scene("trouble", lambda: ui.show("trouble", text="I can't hear you. No microphone was found.", fix="Fix it", page="health"))
        scene("idle", lambda: ui.show("idle"))
        scene("marks", lambda: ui.show("done", text="It is this one.", took=.8), lambda: ui.mark(Rect(300, 200, 160, 40), "Save as draft"), lambda: ui.touch(Rect(700, 300, 120, 36)), wait=.7)
        scene("numbers", lambda: ui.numbers([Rect(200 + 150 * (i % 4), 140 + 60 * (i // 4), 110, 32) for i in range(12)]), lambda: ui.show("listening"))
        for page in "home brain voice screen private history routines memory health about welcome".split():
            scene("page-" + page, lambda: ui.open_settings(page), wait=1)
        def at(step):
            ui._window.step = step
            ui._window.draw()
        for i in (1, 2, 3):
            scene(f"guide-{i + 1}", lambda: ui.open_settings("welcome"), lambda: ui._soon(at, i), wait=1)
        SETTINGS["brain"] = "server"
        scene("own-model", lambda: ui.open_settings("brain"), wait=1)
        ui._soon(at, 2)
        scene("own-model-guide", lambda: ui.open_settings("welcome"), wait=1)
        scene("routine-edit", lambda: ui.open_settings("routines"), lambda: ui._soon(ui._window._edit, DATA["routines"][0]), wait=1)
        scene("shortcut-new", lambda: ui.open_settings("screen"), lambda: ui._soon(ui._window._listen_for_keys, None), wait=1)
        scene("clear-history", lambda: ui.open_settings("history"), lambda: ui._soon(ui._window._clear_history), wait=1)
    finally:
        ui.quit()


ui = Ui(SETTINGS, lambda what: DATA.get(what), lambda what, **more: "")
threading.Thread(target=play, daemon=True).start()
ui.run()
