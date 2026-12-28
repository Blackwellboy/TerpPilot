"""What a resting mouse reads before it presses or drops, from real windows: a question of Windows' own, a page in a browser, a folder window. Nothing is pressed, and the pointer stays where it is. The rest is in dwell_test.py.

    python lab/aside.py lab/dwell_real_test.py
"""
from here import LAB, ROOT, SCRATCH
import os, subprocess, sys, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import carry, dwell, native, page
import pages as lab
from hands import Hands
bad, hand = [], dwell.Hand()
d = dwell.Dwell(types.SimpleNamespace(s=types.SimpleNamespace(own=())), hand)


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


def until(f, wait=15):
    end = time.time() + wait
    while not (r := f()) and time.time() < end: time.sleep(.2)
    return r


def middle(hwnd, name):
    """Where the control of this name is, once it is there."""
    def look():
        a = page.client()
        try: el = a.ElementFromHandle(hwnd).FindFirst(4, a.CreatePropertyCondition(page.NAME, name))
        except page.comtypes.COMError: return None
        if not el: return None
        b = el.CurrentBoundingRectangle; at = (b.left + b.right) // 2, (b.top + b.bottom) // 2
        return at if b.right > b.left and (hand.window(at) or (0,))[0] == hwnd else None
    return until(look)


def window(title, sort=""): return until(lambda: next((h for h, _, t in native.titles() if title in t and native.kind(h).startswith(sort)), None))


SURE = "Are you sure you want to permanently delete this file?"
for text, name in ((SURE, "Yes"), ("The file was copied. Open it now?", "Yes")):
    p = subprocess.Popen([sys.executable, "-c", f"import ctypes; ctypes.windll.user32.MessageBoxW(None, {text!r}, 'Rest test', 0x40024)"])
    try:
        h = window("Rest test", "#32770"); at = h and middle(h, name); what = at and d.risky(at, "left")
        check(f"{name!r} under {text!r}: {'asks' if text == SURE else 'no question'}", at and (SURE in what if text == SURE else not what), (h, at, what, at and (hand.says(at), hand.around(at, name))))
        check("  a right click does not ask", at and not d.risky(at, "right"))
    finally: p.kill(); p.wait()

h = Hands("dwellreal"); h.call("set_agent_cursor_enabled", enabled=False); site = lab.Site(h)
try:
    g = site.show("outline.html"); top = g.at["window_id"]
    site.js("document.body.innerHTML = `<div style='padding:20px'><div id=zone role=group style='width:400px;height:120px;border:1px solid'>Drop to send</div><ul><li>Photos</li></ul><p>All your files are here for you.</p>"
            f"<div role=dialog aria-label='Delete file'><p>{SURE}</p><button>OK</button></div></div>`; scrollTo(0, 0)"); time.sleep(1)
    at = middle(top, "Drop to send"); check("a place on a page that says it sends asks before a drop", at and d.risky(at, "drop") == 'Drop that on "Drop to send"', (at, at and hand.lies(at)))
    at = middle(top, "Photos"); check("  another one does not", at and not d.risky(at, "drop"), (at, at and hand.lies(at)))
    at = middle(top, "OK"); check("OK in a dialog of a page that deletes asks", at and SURE in d.risky(at, "left"), (at, at and hand.around(at, "OK")))
finally: lab.lc.stop(); h.close()

folder = Path(SCRATCH) / "rest here"; folder.mkdir(exist_ok=True); (folder / "setup.cmd").write_text("rem"); (folder / "letter.txt").write_text("hello")
subprocess.Popen(["explorer.exe", str(folder)]); h = window("rest here", "CabinetWClass")
if not h: print("SKIP this PC opens no folder window here")
else:
    was = carry.shows           # on a desktop without a taskbar Windows does not say which folder a window shows. There the test says it, and what lies under the mouse is still read from the window
    if not was(h, "")[0]: print("this desktop does not tell the folder: the test does"); check("  unknown, so even a letter asks", (at := middle(h, "letter") or middle(h, "letter.txt")) and d.risky(at, "double") == "Open letter", at); carry.shows = lambda top, name: (str(folder), []) if top == h else ("", [])
    try:
        for name in ("setup", "letter"):
            at = middle(h, name + (".cmd" if name == "setup" else ".txt")) or middle(h, name); what = at and d.risky(at, "double")
            check(f"a double click on {name}: {'asks' if name == 'setup' else 'no question'}", at and (what.startswith("Run setup") if name == "setup" else not what), (at, what, at and hand.lies(at)))
    finally: carry.shows = was; native.u.PostMessageW(native.w.HWND(h), 0x10, 0, 0)
print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
