"""A button that nobody could press by hand, because a notice or a dialog lies over it, is not pressed by its number either. A real window on the hidden desktop, no model.

    python lab/aside.py lab/cover_test.py
"""
from here import LAB, ROOT, SCRATCH
import os, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, pilot                                                  # page first, as in app.py
from desktop import Desktop
from hands import Hands

bad, mine, LOG = [], set(), Path(SCRATCH + "/cover.log")


def check(what, ok, more=""):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else f" | {more}"[:400]), flush=True)
    ok or bad.append(what)


def main():
    LOG.parent.mkdir(parents=True, exist_ok=True); LOG.write_text("")
    h = Hands("cover"); d = Desktop(h, only=mine)
    p = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", str(Path(LAB) / "cover.ps1"), str(LOG)], creationflags=0x08000000); mine.add(p.pid)

    def press(name):
        window, me = d.current().read(), pilot.TerpPilot(h, None, lambda *a: True)
        me.window, me.touch, me.served, said = window, lambda *a, **k: None, 0, ""
        try:
            me.act(dict(do="click", id=next(i for i, r in window.rows.items() if r.get("label") == name)), window)
        except pilot.Stop as e:
            said = str(e)
        time.sleep(.25); did = LOG.read_text().split("\n")[:-1]; LOG.write_text("")
        return did, said
    try:
        end, found = time.time() + 20, []
        while not found and time.time() < end:
            time.sleep(.1); found = [x for x in d.windows() if x["title"] == "Cover"]
        d.front = here = found[0]["window_id"]; time.sleep(.6)
        for name in ("Free", "Tick", "Row 0", "Row 9"):             # Row 9 is scrolled out of sight, and that is no reason
            r = press(name); check(f"{name} is pressed", r[0] == [name], r)
        r = press("Under"); check("one under a notice is not, and it says what is in the way", not r[0] and "Please wait" in r[1], r)
        r = press("Dialog"); check("this one opens a dialog", r[0] == ["Dialog"], r); time.sleep(.5); d.front = here
        r = press("Free"); check("while that waits for an answer, nothing behind it is pressed", not r[0] and "Save changes?" in r[1], r); d.front = here
        r = press("Keep"); check("but the button in that dialog is", r[0] == ["Keep"], r); time.sleep(.4); d.front = here
        r = press("Free"); check("and then the one behind it again", r[0] == ["Free"], r)
    finally:
        p.kill(); h.close()
    print("all right" if not bad else f"{len(bad)} wrong"); sys.stdout.flush(); os._exit(bool(bad))


if __name__ == "__main__":
    main()
