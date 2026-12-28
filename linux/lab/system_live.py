"""Tries the PC's own acts on the desktop it runs in: workspaces, overview, dark mode, do not disturb, screen off, sound through PipeWire. Only for the desktops of lab/desks:
    lab/desks/x11.sh xfwm4 -- python lab/system_live.py        (also openbox, sway.sh, gnome.sh, kwin.sh)
Prints one line for each act: what it said, or why it did not."""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services import looks     # noqa: E402
from terp.services.system import System     # noqa: E402

if not (os.environ.get("XDG_RUNTIME_DIR") or "").startswith("/tmp/"):
    sys.exit("This changes things of the desktop. Run it in one of lab/desks.")
try:
    from terp.desktops import pick
    desktop = pick()
except Exception as e:      # noqa: BLE001
    print("no desktop:", type(e).__name__, e)
    desktop = None

s, undo = System(), []
s.keep = undo.append
print("desk:", looks.desk(), "| wayland:", looks.on_wayland(), "| desktop:", getattr(desktop, "name", None))
window = subprocess.Popen([sys.executable, str(Path(__file__).with_name("practice_gtk3.py")), os.environ["XDG_RUNTIME_DIR"] + "/practice.json"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
time.sleep(3)
screen = None
try:
    screen = desktop.current() if desktop else None
except Exception as e:      # noqa: BLE001
    print("no window:", e)
if looks.desk() == "kde":
    s.session.call("org.kde.KWin", "/VirtualDesktopManager", "org.kde.KWin.VirtualDesktopManager.createDesktop", "us", (1, "Second"))
print("window:", getattr(screen, "app", None), getattr(screen, "title", None))
for act, step in (("maximize", {}), ("left half", {}), ("next workspace", {}), ("previous workspace", {}), ("workspace", {"to": 2}), ("workspace", {"to": 1}), ("move to workspace", {"to": 2}), ("show desktop", {}), ("overview", {}), ("dark mode", {}), ("light mode", {}),
                  ("do not disturb on", {}), ("do not disturb off", {}), ("night light on", {}), ("night light off", {}), ("screenshot", {}), ("lock", {}), ("screen off", {}), *[(a, {}) for a in sys.argv[1:]]):
    n, was, at = len(undo), s._frame(screen) if act in ("maximize", "left half") else None, time.monotonic()
    try:
        said = "ok " + repr(s.do(act, dict(step), screen, desktop))
    except Exception as e:      # noqa: BLE001
        said = f"{type(e).__name__}: {e}"
    ms = (time.monotonic() - at) * 1000
    back = ""
    if len(undo) > n:
        try:
            undo[-1]()
            time.sleep(.1)
            back = ", taken back" + ("" if not was else f" to {tuple(s._frame(screen))} from {tuple(was)}")
        except Exception as e:      # noqa: BLE001
            back = f", NOT taken back: {e}"
    print(f"{act} {step or ''}: {said} ({ms:.0f} ms){back}", flush=True)
window.terminate()
s.close()
