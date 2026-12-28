"""The add-on for Home Assistant: its own test against a pretend server, and that it leaves other people's sentences alone once it knows a house.
    python lab/home_addon_test.py"""
import re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "kit"))
from practice import load
import reflex
bad = 0
def check(what, ok, more=""):
    global bad; bad += not ok; print("ok  " if ok else "BAD ", what, "" if ok else more)


r = subprocess.run([sys.executable, str(ROOT / "addons" / "home" / "test.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=80); check("its own test", r.returncode == 0, "\n".join((r.stdout + r.stderr).splitlines()[-8:]))
a, host = load(ROOT / "addons/home"); Thing = a.module.Thing
a.real.known = [Thing(dict(entity_id=id, state="on", attributes=dict(friendly_name=name)), room) for id, name, room in (("light.a", "Office lights", "Office"), ("light.b", "Bed lamp", "Bedroom"), ("light.c", "Screen", "Office"), ("switch.d", "Music", ""), ("cover.e", "Window", ""), ("media_player.f", "Spotify", ""))]
kit = (ROOT / "kit/kit.py").read_text("utf-8"); ordinary = re.search(r'ORDINARY = """(.*?)"""', kit, re.S)[1].replace("\n", "|").split("|")
near = "turn off the music|turn it off|turn on night light|turn off the night light|turn on the light theme|switch to the light theme|turn off the screen|turn off bluetooth|turn off the lights on the page|close the window|lock the pc|turn off the light mode|turn on captions|turn off the office lights at ten|turn off the office lights in the video".split("|")
took = [x for x in ordinary + near if a.quick(reflex.plain(x), None)]; check(f"{len(ordinary + near)} sentences of others stay theirs", len(ordinary) > 50 and not took, took)
for said, act in (("Turn off the office lights", "off"), ("please turn the bed lamp on", "on")): check(said, (a.quick(reflex.plain(said), None) or {}).get("act") == act, a.quick(reflex.plain(said), None))
sys.exit(bool(bad))
